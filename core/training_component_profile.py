"""One current SDXL model-layout and complete CLIP byte-BPE admission profile.

Read-only contained inspection, never a loader. Complete IDs, merge closure and
embedding capacity do not establish a learned model's vocabulary alignment.
"""
from __future__ import annotations

from dataclasses import asdict
import os
from pathlib import Path
from uuid import uuid4

from . import training_local_components as components
from . import training_model_layout as layout
from . import training_selected_tokenizers as selected
from . import training_tokenizer_files as files
from .training_tokenizer_contract import byte_alphabet, BOS, EOS, WIDTH
from .training_preflight import PreflightReply
from .training_process import TrainingProcessError, _bytes, _sha


PROFILE = 'sdxl-complete-clip-component-profile-v1'
VOCABULARY_SIZE = 49408
MERGES = VOCABULARY_SIZE - 512 - 2
STATES = {'not_checked', 'matched', 'invalid_layout', 'unsupported_vocabulary',
          'unsupported_merges', 'unsupported_tokenizer_configuration', 'unsupported_tokenizer_special_ids'}
MEASUREMENTS = {'vocabulary_size': VOCABULARY_SIZE, 'merges': MERGES,
                'context': WIDTH, 'embedding_rows': VOCABULARY_SIZE}
FALSE_FLAGS = ('model_compatibility_verified', 'model_weights_loaded',
               'offline_execution_verified', 'runtime_code_verified', 'execution_ready')


def empty_row(status='not_checked'):
    if status not in STATES:
        raise ValueError('component_profile_state_invalid')
    return {'status': status, **{key: 0 for key in MEASUREMENTS}}


def inspect_tokenizer(blobs, role):
    """Inspect exact bytes supplied by the shared stable component reader.

    Match the effective 48,894-merge CLIP loader window, with no ignored rows,
    missing byte symbols, unreachable merge operands or out-of-table IDs.
    Ordinary IDs may vary; their learned meaning remains unverified.
    """
    if type(role) is not int or role not in (1, 2):
        raise ValueError('component_profile_role_invalid')
    try:
        files.layout(blobs)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return empty_row('invalid_layout')
    try:
        selected.configuration(blobs)
    except ValueError as exc:
        reason = str(exc)
        return empty_row(reason if reason in STATES else 'unsupported_tokenizer_configuration')
    vocab = files.strict_json(blobs['vocab.json'])
    alphabet = set(byte_alphabet().values())
    initial = alphabet | {symbol + '</w>' for symbol in alphabet}
    specials = {'<|startoftext|>', '<|endoftext|>'}
    if (len(vocab) != VOCABULARY_SIZE or set(vocab.values()) != set(range(VOCABULARY_SIZE))
            or not initial | specials <= vocab.keys()):
        return empty_row('unsupported_vocabulary')
    rows = blobs['merges.txt'].decode('utf-8').splitlines()
    if len(rows) != MERGES + 1 or rows[0] != '#version: 0.2':
        return empty_row('unsupported_merges')
    available = set(initial)
    for row in rows[1:]:
        operands = row.split()
        if len(operands) != 2:
            return empty_row('unsupported_merges')
        left, right = operands
        result = left + right
        if left not in available or right not in available or result not in vocab or result in available:
            return empty_row('unsupported_merges')
        available.add(result)
    if available | specials != vocab.keys() or (vocab['<|startoftext|>'], vocab['<|endoftext|>']) != (BOS, EOS):
        return empty_row('unsupported_vocabulary')
    return {'status': 'matched', **MEASUREMENTS}


def profile_report(model_check, tokenizers):
    matched = model_check['model_layout_verified'] is True and all(
        row['status'] == 'matched' for row in tokenizers.values())
    return {'schema_version': 1, 'kind': 'sdxl_adapter_component_profile', 'profile': PROFILE,
            'status': 'component_profile_checked' if matched else 'held',
            'model_layout_check': model_check, 'tokenizers': tokenizers,
            'component_profile_verified': matched, **{name: False for name in FALSE_FLAGS}}


def validate_report(value, selection, expected_binding):
    if type(value) is not dict or type(value.get('tokenizers')) is not dict or set(value['tokenizers']) != {'tokenizer_1', 'tokenizer_2'}:
        raise ValueError('component_profile_report_invalid')
    checked = layout.validate_report(value.get('model_layout_check'), selection, expected_binding)
    for role, row in value['tokenizers'].items():
        if type(row) is not dict or type(row.get('status')) is not str or row['status'] not in STATES:
            raise ValueError('component_profile_row_invalid')
        if checked['component_check']['components'][role]['status'] != 'identity_checked':
            expected = empty_row()
        elif row['status'] == 'matched':
            expected = {'status': 'matched', **MEASUREMENTS}
        elif row['status'] != 'not_checked':
            expected = empty_row(row['status'])
        else:
            raise ValueError('component_profile_observation_missing')
        if _bytes(row) != _bytes(expected):
            raise ValueError('component_profile_measurements_invalid')
    if _bytes(value) != _bytes(profile_report(checked, value['tokenizers'])):
        raise ValueError('component_profile_authority_changed')
    return value


def inspect_component_profile(selection, *, expected_binding, progress=None):
    captured = {}
    def observe(role, blobs):
        captured[role] = inspect_tokenizer(blobs, int(role[-1]))
    model_check = layout.inspect_model_layout(selection, expected_binding=expected_binding,
        progress=progress, tokenizer_observer=observe)
    tokenizers = {role: captured.get(role, empty_row())
        if model_check['component_check']['components'][role]['status'] == 'identity_checked' else empty_row()
        for role in ('tokenizer_1', 'tokenizer_2')}
    return validate_report(profile_report(model_check, tokenizers), selection, expected_binding)


class ComponentProfileReply(PreflightReply):
    bytes_message = 'Checking selected model and tokenizer prerequisites'

    def decode(self, value, plan):
        return (validate_report(value, components.LocalComponentSelection.from_dict(self.request['selection']),
                                self.request['expected_binding']),)


class ContainedComponentProfileService(components.ContainedLocalComponentService):
    def check_profile(self, selection, root, jobs, *, expected_binding, should_cancel=None, progress=None, timeout_seconds=300):
        selection.validate()
        if type(expected_binding) is not str or not components.SHA.fullmatch(expected_binding):
            raise ValueError('Bind reviewed component identities before admission.')
        root = components._path(str(Path(os.path.abspath(root))))
        if any(root.is_relative_to(path) for path in selection.roots()):
            raise TrainingProcessError('Keep admission work outside selected component locations.')
        request = {'schema_version': 1, 'nonce': uuid4().hex, 'operation': 'component_profile',
                   'selection': asdict(selection), 'expected_binding': expected_binding}
        report, receipt = self._run(request, root, jobs, worker=components.WORKER,
            extra_code=(Path(__file__), Path(components.__file__), Path(layout.__file__), layout.CATALOG),
            reply_type=ComponentProfileReply, should_cancel=should_cancel, progress=progress, timeout_seconds=timeout_seconds)
        return {**report, 'preflight_receipt_sha256': _sha(_bytes(receipt))}
