from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from core import training_model_contract as contract
from core import training_model_layout as layout
from core import training_local_components as components
from core import model_resource_registry as registry
from core.background_jobs import BackgroundJobManager
from core.training_process import TrainingProcessError, TrainingRunJournal
from test_model_resource_registry import model_file
from test_training_local_components import selection


def header(catalog, role='base', dtype='F16'):
    tensors = catalog['tensors']
    if role == 'vae':
        prefix = contract.PREFIXES[3]
        tensors = {key[len(prefix):]: shape for key, shape in tensors.items() if key.startswith(prefix)}
    result, cursor = {'__metadata__': {'private': 'synthetic private evidence'}}, 0
    for name, shape in tensors.items():
        end = cursor + math.prod(shape) * registry._DTYPE_BYTES[dtype]
        result[name] = {'dtype': dtype, 'shape': list(shape), 'data_offsets': [cursor, end]}
        cursor = end
    raw = contract.canonical(result)
    registry._header(raw, cursor)  # Header validation only; no huge model file.
    return raw


@pytest.mark.parametrize('role', ('base', 'vae'))
@pytest.mark.parametrize('dtype', ('F16', 'BF16', 'F32'))
def test_complete_pinned_layout_matches_without_metadata_or_tensor_names_in_report(role, dtype):
    catalog = layout.read_catalog()
    assert hashlib.sha256(layout.CATALOG.read_bytes()).hexdigest() == layout.CATALOG_SHA256
    assert len(catalog['tensors']) == 2513
    raw = header(catalog, role, dtype)
    report = layout.analyze_header(raw, role, catalog)
    assert report['status'] == 'matched'
    assert report['expected'] == report['actual'] == layout.EXPECTED_COUNTS[role]
    assert b'synthetic private' not in contract.canonical(report)
    assert b'diffusion_model' not in contract.canonical(report)
    assert report['header_sha256'] == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize('fault', ('missing', 'extra', 'shape', 'dtype', 'inpainting', 'encoder', 'vae_prefix', 'position_ids'))
def test_layout_mismatch_is_explicit_and_does_not_prune_or_guess(fault):
    catalog = layout.read_catalog()
    role = 'vae' if fault == 'vae_prefix' else 'base'
    value = json.loads(header(catalog, role))
    first = next(key for key in value if key != '__metadata__')
    if fault == 'missing': del value[first]
    elif fault == 'extra': value['synthetic.private.unrecognized'] = deepcopy(value[first])
    elif fault == 'shape': value[first]['shape'] = [123]
    elif fault == 'dtype': value[first]['dtype'] = 'I16'
    elif fault == 'inpainting': value[contract.PREFIXES[0] + 'input_blocks.0.0.weight']['shape'][1] = 9
    elif fault == 'encoder': value[contract.PREFIXES[2] + 'token_embedding.weight']['shape'][1] = 768
    elif fault == 'position_ids': value[contract.PREFIXES[1] + 'text_model.embeddings.position_ids'] = {'shape': [1, 77], 'dtype': 'I64'}
    else: value = {contract.PREFIXES[3] + key: item for key, item in value.items() if key != '__metadata__'}
    cursor = 0
    for name, row in value.items():
        if name == '__metadata__': continue
        end = cursor + math.prod(row['shape']) * registry._DTYPE_BYTES[row['dtype']]
        row['data_offsets'] = [cursor, end]
        cursor = end
    registry._header(contract.canonical(value), cursor)
    before = deepcopy(value)
    report = layout.analyze_header(contract.canonical(value), role, catalog)
    assert report['status'] == 'mismatch' and any(report[key] for key in layout.COUNTS[2:])
    assert before == value
    assert b'synthetic.private.unrecognized' not in contract.canonical(report)


def test_header_observer_shares_the_validated_handle_and_is_not_stored(tmp_path, monkeypatch):
    path = model_file(tmp_path / 'generated.safetensors')
    opened, observations = [], []
    real_open = os.open
    def tracked(path, *args, **kwargs):
        opened.append(Path(path))
        return real_open(path, *args, **kwargs)
    monkeypatch.setattr(os, 'open', tracked)
    inspected = registry.inspect_model_resource(path, header_observer=observations.append)
    assert opened == [path] and len(observations) == 1
    assert hashlib.sha256(observations[0]).hexdigest() == inspected.container['header_sha256']
    assert set(inspected.stored_identity()) == {'resource_id', 'size', 'container'}
    path.write_bytes(b'not a valid generated model')
    with pytest.raises(registry.ModelResourceError):
        registry.inspect_model_resource(path, header_observer=lambda raw: pytest.fail('Invalid header reached observer'))


def test_tentative_header_analysis_does_not_survive_mutation_during_hash(selection, monkeypatch):
    expected = components.inspect_local_components(selection)['binding_sha256']
    original = layout.analyze_header
    def changed(raw, role, catalog):
        result = original(raw, role, catalog)
        with Path(selection.base.path).open('ab') as handle:
            handle.write(b'changed fixture')
        return result
    monkeypatch.setattr(layout, 'analyze_header', changed)
    report = layout.inspect_model_layout(selection, expected_binding=expected)
    assert report['status'] == 'held' and report['layouts']['base'] == layout.empty_row()
    assert not report['model_layout_verified']


@pytest.mark.parametrize('fault', ('none', 'registry', 'model', 'expected'))
def test_component_authority_and_structure_remain_distinct_on_small_generated_files(selection, fault):
    expected = components.inspect_local_components(selection)['binding_sha256']
    if fault == 'registry': selection = replace(selection, registry_revision='0' * 64)
    elif fault == 'model': model_file(Path(selection.base.path), payload=b'\4\3\2\1')
    elif fault == 'expected': expected = '0' * 64
    report = layout.inspect_model_layout(selection, expected_binding=expected)
    assert report['status'] == 'held' and not report['model_layout_verified']
    assert not report['model_weights_loaded'] and not report['execution_ready']
    assert report['layouts']['vae'] == layout.empty_row('not_selected')
    if fault == 'none':
        assert report['component_check']['status'] == 'inputs_checked'
        assert report['layouts']['base']['status'] == 'mismatch'
        assert report['layouts']['base']['missing'] == 2513
    elif fault in {'registry', 'model'}:
        assert report['layouts']['base'] == layout.empty_row()


@pytest.mark.parametrize('fault', ('type', 'count', 'fingerprint', 'catalog', 'revision', 'vae', 'authority', 'extra', 'identity'))
def test_tampered_layout_report_cannot_gain_authority(selection, fault):
    expected = components.inspect_local_components(selection)['binding_sha256']
    report = layout.inspect_model_layout(selection, expected_binding=expected)
    if fault == 'type': report['layouts']['base']['actual'] = True
    elif fault == 'count': report['layouts']['base']['expected'] = 1
    elif fault == 'fingerprint': report['layouts']['base']['header_sha256'] = 'bad'
    elif fault == 'catalog': report['catalog_sha256'] = '0' * 64
    elif fault == 'revision': report['registry_revision'] = '0' * 64
    elif fault == 'vae': report['layouts']['vae'] = report['layouts']['base']
    elif fault == 'authority': report['model_layout_verified'] = True
    elif fault == 'extra': report['private'] = 'synthetic private marker'
    else: report['component_check']['components']['base']['identity'] = 'sha256:' + '0' * 64
    with pytest.raises(ValueError): layout.validate_report(report, selection, expected)


@pytest.mark.skipif(os.name != 'nt', reason='Windows contained profile helper')
def test_contained_layout_controller_never_reads_selected_data_and_reports_held_layout(selection, tmp_path, monkeypatch):
    expected = components.inspect_local_components(selection)['binding_sha256']
    root = tmp_path / 'owned control'
    root.mkdir()
    original_open, original_stat = Path.open, Path.stat
    def guard(function):
        def checked(path, *args, **kwargs):
            assert not any(path.is_relative_to(folder) for folder in selection.roots()), 'Controller touched selected data'
            return function(path, *args, **kwargs)
        return checked
    jobs = BackgroundJobManager()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(Path, 'open', guard(original_open))
            patch.setattr(Path, 'stat', guard(original_stat))
            report = layout.ContainedModelLayoutService().check_layout(selection, root, jobs, expected_binding=expected)
        assert report['status'] == 'held' and report['layouts']['base']['status'] == 'mismatch'
        assert not jobs.active()
    finally:
        jobs.shutdown()
    for path in root.rglob('*'):
        if path.is_file():
            raw = path.read_bytes()
            assert b'synthetic-private-marker' not in raw
            assert all(str(folder).encode() not in raw for folder in selection.roots())


@pytest.mark.skipif(os.name != 'nt', reason='Windows contained helper')
@pytest.mark.parametrize('action', ('cancel', 'deadline'))
def test_layout_stall_stops_before_releasing_capacity(selection, tmp_path, monkeypatch, action):
    expected = components.inspect_local_components(selection)['binding_sha256']
    root = tmp_path / 'owned control'
    root.mkdir()
    ready = tmp_path / 'ready'
    worker = tmp_path / 'generated-layout-stall.py'
    worker.write_text('import runpy,importlib,time\nfrom pathlib import Path\n' +
        f'w=runpy.run_path({str(components.WORKER)!r})\n' +
        "m=importlib.import_module(w['package'].__name__+'.training_model_layout')\n" +
        f'def stalled(*a,**k):\n    Path({str(ready)!r}).write_text("ready")\n    time.sleep(120)\n' +
        "m.inspect_model_layout=stalled\nraise SystemExit(w['main']())\n", encoding='utf-8')
    monkeypatch.setattr(components, 'WORKER', worker)
    jobs, stop, errors = BackgroundJobManager(), threading.Event(), []
    service = layout.ContainedModelLayoutService()
    def run():
        try: service.check_layout(selection, root, jobs, expected_binding=expected,
            should_cancel=stop.is_set, timeout_seconds=2 if action == 'deadline' else 30)
        except TrainingProcessError as exc: errors.append(type(exc))
    thread = threading.Thread(target=run, daemon=True)
    try:
        thread.start()
        began = time.monotonic()
        while not ready.exists() and time.monotonic() - began < 8: time.sleep(.01)
        assert ready.exists()
        if action == 'cancel': stop.set()
        thread.join(6)
        assert not thread.is_alive() and errors and not jobs.active()
        run = next(root.glob('preflight-*'))
        rows, _ = TrainingRunJournal(run).read()
        assert rows[-1]['details']['tree_stopped']
        assert not (run / 'preflight-result.json').exists()
    finally:
        stop.set()
        jobs.shutdown()


def test_local_component_cli_can_request_layout_without_application_imports(selection, tmp_path):
    expected = components.inspect_local_components(selection)['binding_sha256']
    root = tmp_path / 'control'
    root.mkdir()
    report = tmp_path / 'report.json'
    result = subprocess.run([sys.executable, '-I', '-S', '-B', str(layout.CATALOG.parents[1] / 'tools/qualify_local_components.py'),
        '--registry', selection.registry, '--registry-revision', selection.registry_revision,
        '--base-id', selection.base.resource_id, '--base-file', selection.base.path,
        '--tokenizer-1', selection.tokenizer_1, '--tokenizer-2', selection.tokenizer_2,
        '--expected-binding', expected, '--model-layout', '--work-root', str(root), '--report', str(report)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    assert result.returncode == 2
    value = json.loads(report.read_bytes())
    assert value['status'] == 'held' and value['component_check']['status'] == 'inputs_checked'
    assert value['layouts']['base']['status'] == 'mismatch' and not value['execution_ready']
