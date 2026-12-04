"""Full pinned SDXL safetensors shape checks inside existing component authority.

Structure is not weight validity, encoder pairing, offline loading or quality.
Selected tensor names/metadata remain ephemeral and never enter public reports.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from . import training_model_contract as contract
from . import training_local_components as components
from .model_resource_registry import _json
from .training_process import TrainingProcessError, _bytes, _sha, _read
from .training_preflight import PreflightReply

CATALOG = Path(__file__).resolve().parents[1] / 'tools/training_sdxl_layout.json'
CATALOG_SHA256 = '3d8df5797c4fe2cde8efcd18fe4402ff2375b22a459733c5d631b0271d390c59'
EXPECTED_COUNTS = {'base': 2513, 'vae': 248}
STATES = {'not_checked', 'not_selected', 'matched', 'mismatch'}
COUNTS = ('expected', 'actual', 'missing', 'unexpected', 'shape_mismatch', 'dtype_mismatch')


def read_catalog():
    raw = _read(CATALOG, limit=contract.MAX_CATALOG)
    if _sha(raw) != CATALOG_SHA256:
        raise ValueError('The pinned model layout catalog changed.')
    value = contract.validate_catalog(_json(raw))
    if contract.canonical(value) != raw:
        raise ValueError('The model layout catalog is not canonical.')
    return value


def empty_row(status='not_checked'):
    return {'status': status, 'header_sha256': '', **{key: 0 for key in COUNTS}}


def analyze_header(raw, role, catalog):
    """Called only after the shared inspector validates shape/offset coverage."""
    if role not in {'base', 'vae'}:
        raise ValueError('Unknown model layout role.')
    expected = catalog['tensors']
    if role == 'vae':
        prefix = contract.PREFIXES[3]
        expected = {name[len(prefix):]: shape for name, shape in expected.items() if name.startswith(prefix)}
    tensors = {name: value for name, value in _json(raw).items() if name != '__metadata__'}
    matching = expected.keys() & tensors.keys()
    counts = {'expected': len(expected), 'actual': len(tensors),
        'missing': len(expected.keys() - tensors.keys()), 'unexpected': len(tensors.keys() - expected.keys()),
        'shape_mismatch': sum(tensors[name]['shape'] != expected[name] for name in matching),
        'dtype_mismatch': sum(row['dtype'] not in {'F16', 'BF16', 'F32'} for row in tensors.values())}
    return {'status': 'mismatch' if any(counts[key] for key in COUNTS[2:]) else 'matched',
            'header_sha256': hashlib.sha256(raw).hexdigest(), **counts}


def layout_report(component_check, selection, layouts):
    matched = component_check['status'] == 'inputs_checked' and layouts['base']['status'] == 'matched' and layouts['vae']['status'] == ('matched' if selection.vae else 'not_selected')
    return {'schema_version': 1, 'kind': 'sdxl_local_model_layout_check', 'profile': contract.PROFILE,
        'catalog_sha256': CATALOG_SHA256, 'registry_revision': selection.registry_revision,
        'status': 'layout_checked' if matched else 'held', 'component_check': component_check,
        'layouts': layouts, 'model_layout_verified': matched,
        'model_compatibility_verified': False, 'offline_execution_verified': False,
        'model_weights_loaded': False, 'execution_ready': False}


def validate_report(value, selection, expected):
    if type(value) is not dict or type(value.get('layouts')) is not dict or set(value['layouts']) != {'base', 'vae'}:
        raise ValueError('Invalid model layout report.')
    check = components.validate_report(value.get('component_check'), selection, expected)
    for role, row in value['layouts'].items():
        if type(row) is not dict or set(row) != set(empty_row()) or row['status'] not in STATES:
            raise ValueError('Invalid model layout row.')
        if role == 'vae' and selection.vae is None:
            if row != empty_row('not_selected'):
                raise ValueError('An unselected VAE cannot claim a layout.')
            continue
        if check['components'][role]['status'] != 'identity_checked':
            if row != empty_row():
                raise ValueError('An unverified resource cannot claim a layout.')
            continue
        if row['status'] not in {'matched', 'mismatch'} or type(row['header_sha256']) is not str or not components.SHA.fullmatch(row['header_sha256']) or any(type(row[key]) is not int or not 0 <= row[key] <= 100000 for key in COUNTS):
            raise ValueError('Invalid checked layout counts.')
        if row['expected'] != EXPECTED_COUNTS[role] or row['expected'] - row['missing'] != row['actual'] - row['unexpected'] or row['missing'] > row['expected'] or row['unexpected'] > row['actual'] or row['shape_mismatch'] > row['actual'] - row['unexpected'] or row['dtype_mismatch'] > row['actual']:
            raise ValueError('Inconsistent model layout counts.')
        if (row['status'] == 'matched') != (not any(row[key] for key in COUNTS[2:])):
            raise ValueError('Invalid model layout success.')
    if _bytes(value) != _bytes(layout_report(check, selection, value['layouts'])):
        raise ValueError('Model layout authority changed.')
    return value


def inspect_model_layout(selection, *, expected_binding, progress=None, tokenizer_observer=None):
    if type(expected_binding) is not str or not components.SHA.fullmatch(expected_binding):
        raise ValueError('Bind a reviewed component identity before layout checks.')
    catalog = read_catalog()
    captured = {}
    def observe(role, raw):
        captured[role] = analyze_header(raw, role, catalog)
    check = components.inspect_local_components(selection, expected_binding=expected_binding,
        progress=progress, model_observer=observe, tokenizer_observer=tokenizer_observer)
    layouts = {role: (captured[role] if check['components'][role]['status'] == 'identity_checked' else
        empty_row('not_selected' if role == 'vae' and selection.vae is None else 'not_checked')) for role in ('base', 'vae')}
    return validate_report(layout_report(check, selection, layouts), selection, expected_binding)


class LayoutReply(PreflightReply):
    bytes_message = 'Verifying selected model structure and identity'

    def decode(self, value, plan):
        return (validate_report(value, components.LocalComponentSelection.from_dict(self.request['selection']),
                                self.request['expected_binding']),)


class ContainedModelLayoutService(components.ContainedLocalComponentService):
    def check_layout(self, selection, root, jobs, *, expected_binding, should_cancel=None, progress=None, timeout_seconds=300):
        selection.validate()
        if type(expected_binding) is not str or not components.SHA.fullmatch(expected_binding):
            raise ValueError('Bind a reviewed component identity before layout checks.')
        root = components._path(str(Path(os.path.abspath(root))))
        if any(root.is_relative_to(path) for path in selection.roots()):
            raise TrainingProcessError('Keep model layout work outside selected component locations.')
        request = {'schema_version': 1, 'nonce': uuid4().hex, 'operation': 'model_layout',
                   'selection': asdict(selection), 'expected_binding': expected_binding}
        report, receipt = self._run(request, root, jobs, worker=components.WORKER,
            extra_code=(Path(__file__), Path(components.__file__),
                Path(__file__).with_name('model_resource_registry.py'), CATALOG),
            reply_type=LayoutReply, should_cancel=should_cancel, progress=progress, timeout_seconds=timeout_seconds)
        return {**report, 'preflight_receipt_sha256': _sha(_bytes(receipt))}
