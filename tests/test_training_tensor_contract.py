"""Generated-only file identity, decoder oracle and experiment scope checks."""
from copy import deepcopy
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from types import SimpleNamespace

import pytest

from core import training_tensor_contract as contract
from core.model_resource_registry import _header
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError


def test_fixtures_are_small_independent_safe_containers():
    payloads = {'F16': '0080003c00c00038004400c8003c00c0',
                'BF16': '0080803f00c0003f804000c1803f00c0',
                'F32': '000000800000803f000000c00000003f00008040000000c10000803f000000c0'}
    for dtype in contract.DTYPES:
        raw = contract.fixture(dtype)
        size = int.from_bytes(raw[:8], 'little')
        _header(raw[8:8 + size], len(raw) - size - 8)
        assert raw[8 + size:].hex() == payloads[dtype]
        assert len(raw) < contract.MAX_FILE
        assert contract.fixtures()[dtype.lower()] == raw
    assert len(set(contract.filenames())) == 8


@pytest.mark.parametrize('fault', ('missing', 'identity', 'oversized', 'directory'))
def test_snapshot_holds_before_decoder(tmp_path, fault):
    path = tmp_path / 'generated.safetensors'
    raw = contract.fixture('F32')
    if fault == 'directory':
        path.mkdir()
    elif fault != 'missing':
        path.write_bytes(raw if fault == 'identity' else b'x' * (contract.MAX_FILE + 1))
    def decode(_):
        pytest.fail('Decoder must not run for unavailable or unverified bytes')
    with pytest.raises((ValueError, OSError)):
        contract.load_snapshot(path, '0' * 64, decode)


def test_snapshot_rechecks_source_after_native_decode(tmp_path):
    path = tmp_path / 'generated.safetensors'
    raw = contract.fixture('F32')
    path.write_bytes(raw)
    def decode(actual):
        assert actual == raw
        changed = bytearray(raw)
        changed[-1] ^= 1
        path.write_bytes(changed)
        return {'unverified': True}
    with pytest.raises(ValueError):
        contract.load_snapshot(path, contract.digest(raw), decode)


class FakeTensor:
    def __init__(self, values, dtype, shape=None, payload=None):
        self.values, self.dtype = tuple(values), dtype
        self.shape, self.device = shape or (len(values),), SimpleNamespace(type='cpu')
        self.payload = payload
    def reshape(self, *shape):
        self.shape = shape
        return self
    def contiguous(self): return self
    def view(self, dtype):
        assert dtype == 'U8'
        return FakeTensor(self.payload, dtype)
    def tolist(self): return list(self.values)


FAKE_TORCH = SimpleNamespace(float16='F16', bfloat16='BF16', float32='F32', uint8='U8',
    tensor=lambda values, *, dtype, device: FakeTensor(values, dtype),
    equal=lambda a, b: a.values == b.values)


class DecodeError(Exception): pass


def fake_decoder(raw, fault):
    # This test double is only an oracle fault injector. The real native decoder
    # is separately exercised in the contained installed-runtime experiment.
    for dtype in contract.DTYPES:
        if raw == contract.fixture(dtype): break
    else:
        raise DecodeError('generated corruption')
    size = int.from_bytes(raw[:8], 'little')
    header, payload = json.loads(raw[8:8 + size]), raw[8 + size:]
    result = {}
    for name, row in header.items():
        start, end = row['data_offsets']
        data = payload[start:end]
        if dtype == 'BF16':
            values = [struct.unpack('<f', b'\0\0' + data[i:i + 2])[0] for i in range(0, len(data), 2)]
        else:
            values = struct.unpack('<' + ('e' if dtype == 'F16' else 'f') * (len(data) // (2 if dtype == 'F16' else 4)), data)
        result[name] = FakeTensor(values, dtype, tuple(row['shape']), data)
    weight = result['weight']
    if fault == 'keys': result['extra'] = weight
    if fault == 'dtype': weight.dtype = 'I32'
    if fault == 'device': weight.device.type = 'meta'
    if fault == 'shape': weight.shape = (3, 2)
    if fault == 'values': weight.values = (42.0,) * 6
    if fault == 'signed_zero':
        data = bytearray(weight.payload)
        data[(2 if dtype != 'F32' else 4) - 1] &= 0x7f
        weight.payload = bytes(data)  # Numeric equality remains true.
    return result


@pytest.mark.parametrize('fault', ('success', 'keys', 'dtype', 'device', 'shape', 'values', 'signed_zero', 'corrupt_accepted'))
def test_value_oracle_rejects_faulty_decoder_outputs(tmp_path, fault):
    calls = []
    def decode(raw):
        calls.append(raw)
        if fault == 'corrupt_accepted' and raw not in [contract.fixture(d) for d in contract.DTYPES]:
            return {}
        return fake_decoder(raw, fault)
    if fault == 'success':
        report = contract.probe_generated_tensors(SimpleNamespace(load=decode), FAKE_TORCH, tmp_path, DecodeError)
        assert report == contract.expected_report()
        assert len(calls) == 7  # Missing/mismatched files never reach the decoder.
        assert all(report[key] is False for key in contract.FALSE_FLAGS)
    else:
        reason = {'keys': 'generated_tensor_keys_changed', 'signed_zero': 'generated_tensor_payload_changed',
                  'corrupt_accepted': 'corrupt_generated_tensor_accepted'}.get(fault, 'generated_tensor_values_changed')
        with pytest.raises(ValueError, match=reason):
            contract.probe_generated_tensors(SimpleNamespace(load=decode), FAKE_TORCH, tmp_path, DecodeError)


def test_generated_fixture_collision_preserves_existing_bytes(tmp_path):
    path = tmp_path / contract.filenames()[0]
    path.write_bytes(b'previous generated result')
    with pytest.raises(FileExistsError):
        contract.probe_generated_tensors(None, None, tmp_path, DecodeError)
    assert path.read_bytes() == b'previous generated result'


@pytest.mark.parametrize('fault', ('count', 'bool', 'digest', 'ready', 'extra', 'missing', 'reader'))
def test_strict_aggregate_report_rejects_unbound_claims(fault):
    report = deepcopy(contract.expected_report())
    if fault == 'count': report['tensor_count'] += 1
    if fault == 'bool': report['exact_values_verified'] = 1
    if fault == 'digest': report['fixtures_sha256']['f32'] = '0' * 64
    if fault == 'ready': report['execution_ready'] = True
    if fault == 'extra': report['private_path'] = 'generated marker'
    if fault == 'missing': del report['negative_cases']
    if fault == 'reader': report['reader'] = 'load_file'
    with pytest.raises(ValueError): contract.validate_report(report)


@pytest.mark.parametrize('options', ({}, {'prepare': True}, {'prepare': True, 'python_base': 'base', 'synthetic_model_layout': True},
    {'prepare': True, 'python_base': 'base', 'synthetic_tokenizers': True}, {'prepare': True, 'python_base': 'base', 'selected_tokenizers': {}}))
def test_generated_probe_scope_rejected_before_preflight(tmp_path, monkeypatch, options):
    service = ContainedRuntimeQualificationService()
    monkeypatch.setattr(service, '_run', lambda *a, **k: pytest.fail('Invalid scope reached helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path / 'source', tmp_path / 'environment', tmp_path / 'control', None,
                          synthetic_tensor_loading=True, **options)


@pytest.mark.parametrize('other', ('--synthetic-model-layout', '--synthetic-tokenizers', 'missing_parser'))
def test_cli_experiment_exclusivity_without_software_reads(tmp_path, other):
    command = [sys.executable, 'tools/qualify_training_runtime.py', '--source', str(tmp_path / 'source'),
        '--environment', str(tmp_path / 'environment'), '--report', str(tmp_path / 'report.json'),
        '--work-root', str(tmp_path), '--synthetic-tensor-loading']
    if other != 'missing_parser': command += ['--probe-parser', '--python-base', str(tmp_path / 'base'), other]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 2 and '--synthetic-tensor-loading requires' in result.stderr
    assert not (tmp_path / 'report.json').exists()
