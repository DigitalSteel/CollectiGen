from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_tokenizer_contract as contract
from core.training_process import TrainingProcessError
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_local_components import _layout


@pytest.mark.parametrize('limit', (75, 150, 225))
def test_empty_full_and_truncated_windows_have_exact_encoder_markers(limit):
    bos, eos = 49406, 49407
    empty1 = contract.expected_chunks(1, [], limit)
    empty2 = contract.expected_chunks(2, [], limit)
    assert empty1 == [[bos] + [eos] * 76] * (limit // 75)
    assert empty2 == [[bos, eos] + [0] * 75] * (limit // 75)
    full = [bos] + [196] * 75 + [eos]
    for role in (1, 2):
        assert contract.expected_chunks(role, [196] * limit, limit) == [full] * (limit // 75)
        assert contract.expected_chunks(role, [196] * (limit + 1), limit) == [full] * (limit // 75)


def test_second_encoder_keeps_partial_and_empty_window_padding_separate():
    bos, eos = 49406, 49407
    assert contract.expected_chunks(2, [196] * 76, 225) == [
        [bos] + [196] * 75 + [eos],
        [bos, 196, eos] + [0] * 74,
        [bos, eos] + [0] * 75,
    ]
    assert contract.expected_chunks(1, [196] * 76, 225) == [
        [bos] + [196] * 75 + [eos],
        [bos, 196] + [eos] * 75,
        [bos] + [eos] * 76,
    ]


def test_generated_vocabularies_reuse_component_identity_and_detect_role_swap():
    identities = []
    for role in (1, 2):
        blobs = contract.fixture_files(role)
        _layout(blobs)
        assert set(blobs) == set(contract.FILES)
        identities.append(contract.fixture_identity(blobs))
        vocab = json.loads(blobs['vocab.json'])
        assert vocab['a</w>'] == 196 + (role - 1) * 1000
        assert vocab['<|startoftext|>'] == 49406 and vocab['<|endoftext|>'] == 49407
        assert len(vocab) == 515
        assert set(contract.byte_alphabet()) == set(range(256))
        assert len(set(contract.byte_alphabet().values())) == 256
    assert identities[0] != identities[1]
    assert contract.expected_payload(1, ('café',)) == [199, 195, 205, 391, 340]


@pytest.mark.parametrize('fault', ('scope', 'schema', 'identity', 'role', 'cases', 'shape',
                                  'count', 'hash', 'extra', 'authority'))
def test_plausible_or_promoted_evidence_is_rejected(fault):
    report = deepcopy(contract.expected_report())
    if fault == 'scope': report['scope'] = 'selected_components'
    if fault == 'schema': report['schema_version'] = True
    if fault == 'identity': report['fixtures'][0]['identity'] = report['fixtures'][1]['identity']
    if fault == 'role': report['checks'][0]['role'] = 2
    if fault == 'cases': report['checks'][0]['cases'].pop()
    if fault == 'shape': report['checks'][0]['shape'][1] += 1
    if fault == 'count': report['checks'][0]['cases'][-1]['truncated_tokens'] -= 1
    if fault == 'hash': report['checks'][0]['cases'][0]['output_sha256'] = 'a' * 64
    if fault == 'extra': report['private_caption'] = 'synthetic private marker'
    if fault == 'authority': report['selected_components_verified'] = True
    with pytest.raises(ValueError, match='tokenizer_evidence_invalid'):
        contract.validate_report(report)


def test_aggregate_is_bounded_and_has_no_caption_or_token_arrays():
    report = contract.validate_report(contract.expected_report())
    raw = contract.canonical(report)
    assert len(raw) < 20000
    assert len(report['checks']) == 6
    assert sum(len(row['cases']) for row in report['checks']) == 84
    assert 'café'.encode('utf-8') not in raw and b':49406' not in raw
    assert not report['execution_ready'] and not report['offline_execution_verified']


def doubles(fault):
    instances = []
    class Tokenizer:
        def __init__(self, **kwargs):
            assert set(kwargs) == {'vocab_file', 'merges_file', 'model_max_length',
                                    'bos_token', 'eos_token', 'unk_token', 'pad_token'}
            self.folder = Path(kwargs['vocab_file']).parent
            self.role = int(self.folder.name)
            self.bos_token_id, self.eos_token_id = 49406, 49407
            self.pad_token_id, self.model_max_length = 49407, 77
            if fault == 'specials': self.bos_token_id = 3
            instances.append(self)

        def encode(self, caption, **kwargs):
            assert kwargs == {'add_special_tokens': False, 'truncation': False}
            pieces = next(pieces for _, text, pieces in contract.cases() if text == caption)
            payload = contract.expected_payload(self.role, pieces)
            return payload + [3] if fault == 'payload' else payload

    class Strategy:
        def __init__(self, *args, **kwargs):
            pytest.fail('Remote-capable strategy constructor was called')

        def tokenize(self, captions):
            tensors = []
            limit = self.max_length - 2
            assert self.tokenizer1.pad_token_id == 49407 and self.tokenizer2.pad_token_id == 0
            for role in (1, 2):
                values = [contract.expected_chunks(role, contract.expected_payload(role, pieces), limit)
                          for _, _, pieces in contract.cases()]
                if fault == 'ids': values[0][0][-1] = 3
                if fault == 'float': values[0][0][0] = float(values[0][0][0])
                shape = [len(captions), limit // 75, 77 if fault != 'shape' else 76]
                def convert(values=values):
                    if fault == 'shape': pytest.fail('Converted a tensor before bounding its shape')
                    return values
                tensors.append(SimpleNamespace(shape=shape, tolist=convert))
            if fault == 'mutation': (instances[0].folder / 'merges.txt').write_bytes(b'changed')
            if fault == 'swapped': tensors.reverse()
            if fault == 'list': return tensors
            return tuple(tensors[:1]) if fault == 'roles' else tuple(tensors)
    return Tokenizer, Strategy


@pytest.mark.parametrize('fault', ('success', 'specials', 'payload', 'ids', 'float', 'shape', 'mutation', 'swapped', 'roles', 'list'))
def test_generated_only_loader_rejects_semantic_and_fixture_drift(tmp_path, fault):
    tokenizer, strategy = doubles(fault)
    if fault == 'success':
        assert contract.probe_generated_tokenizers(tokenizer, strategy, tmp_path) == contract.expected_report()
    else:
        with pytest.raises(ValueError, match='tokenizer_'):
            contract.probe_generated_tokenizers(tokenizer, strategy, tmp_path)


@pytest.mark.parametrize('kwargs', ({}, {'prepare': True}, {'prepare': True, 'synthetic_tokenizers': 1}))
def test_synthetic_mode_requires_explicit_parser_and_full_inventory_before_io(tmp_path, monkeypatch, kwargs):
    service = ContainedRuntimeQualificationService()
    monkeypatch.setattr(service, '_run', lambda *a, **k: pytest.fail('Started an unauthorized probe'))
    selection = {'synthetic_tokenizers': True, **kwargs}
    with pytest.raises(TrainingProcessError, match='generated tokenizer'):
        service.preflight(tmp_path / 'source', tmp_path / 'env', tmp_path / 'work', None, **selection)
