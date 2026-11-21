"""Bounded generated-only fixtures for the complete-model reader/adapter."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import struct
from types import SimpleNamespace

import pytest

from core import training_sdxl_loading as loader
from core import training_model_loading_contract as contract
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError


def container(rows, payload=b'\0\0\0\0'):
    header = json.dumps(rows, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 8)
    return struct.pack('<Q', len(header)) + header + payload


def row(shape=None):
    return {'dtype': 'F16', 'shape': shape or [2], 'data_offsets': [0, 4]}


def write(path, raw):
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_bounded_record_rewrap_uses_shared_header_and_one_handle(tmp_path, monkeypatch):
    path = tmp_path / 'test.safetensors'
    raw = container({'weight': row(), '__metadata__': {'unknown': 'preserved'}})
    sha = write(path, raw)
    calls, opened = [], []
    original = loader.os.open
    def opening(*args, **kwargs):
        opened.append(args[0])
        return original(*args, **kwargs)
    monkeypatch.setattr(loader.os, 'open', opening)
    tensor = SimpleNamespace(device=SimpleNamespace(type='cpu'), dtype='torch.float16', shape=(2,))
    def decode(encoded):
        size = int.from_bytes(encoded[:8], 'little')
        assert json.loads(encoded[8:8 + size]) == {'tensor': row()}
        assert encoded[8 + size:] == b'\0\0\0\0'
        calls.append(encoded)
        return {'tensor': tensor}
    with loader.verified_file(path, sha, {'weight': [2]}) as verified:
        assert loader.decode_state(verified, decode) == {'weight': tensor}
    assert opened == [path] and len(calls) == 1 and path.read_bytes() == raw


@pytest.mark.parametrize('fault', ('missing', 'extra', 'shape', 'dtype', 'offset', 'truncated', 'identity', 'header_size', 'duplicate'))
def test_unsupported_header_or_identity_holds_before_decode(tmp_path, fault):
    path = tmp_path / 'test.safetensors'
    rows = {'weight': row()}
    payload = b'\0' * 4
    if fault == 'missing': rows = {'other': row()}
    if fault == 'extra': rows['extra'] = {'dtype': 'F16', 'shape': [1], 'data_offsets': [4, 6]}; payload += b'\0\0'
    if fault == 'shape': rows['weight']['shape'] = [1, 2]
    if fault == 'dtype': rows['weight']['dtype'] = 'I16'
    if fault == 'offset': rows['weight']['data_offsets'] = [1, 5]
    raw = container(rows, payload)
    if fault == 'truncated': raw = raw[:-1]
    if fault == 'header_size': raw = struct.pack('<Q', loader.resource.MAX_HEADER_BYTES + 1) + b'{}'
    if fault == 'duplicate':
        header = b'{"weight":{"dtype":"F16","dtype":"F16","shape":[2],"data_offsets":[0,4]}}'
        raw = struct.pack('<Q', len(header)) + header + payload
    sha = write(path, raw)
    if fault == 'identity': sha = '0' * 64
    with pytest.raises((ValueError, loader.resource.ModelResourceError)):
        with loader.verified_file(path, sha, {'weight': [2]}):
            pytest.fail('Invalid input reached decoding')


@pytest.mark.parametrize('fault', ('keys', 'shape', 'dtype', 'device', 'failure'))
def test_decoder_failure_is_not_retried(tmp_path, fault):
    path = tmp_path / 'test.safetensors'
    sha = write(path, container({'weight': row()}))
    calls = []
    def decode(_):
        calls.append(1)
        if fault == 'failure': raise MemoryError('generated failure')
        tensor = SimpleNamespace(device=SimpleNamespace(type='cuda' if fault == 'device' else 'cpu'),
            dtype='torch.float32' if fault == 'dtype' else 'torch.float16', shape=(3,) if fault == 'shape' else (2,))
        return {'unexpected' if fault == 'keys' else 'tensor': tensor}
    with pytest.raises(MemoryError if fault == 'failure' else ValueError):
        with loader.verified_file(path, sha, {'weight': [2]}) as verified:
            loader.decode_state(verified, decode)
    assert calls == [1]


def test_mutation_after_decoding_prevents_model_return(tmp_path):
    path = tmp_path / 'test.safetensors'
    raw = container({'weight': row()})
    sha = write(path, raw)
    with pytest.raises(ValueError):
        with loader.verified_file(path, sha, {'weight': [2]}):
            path.write_bytes(raw[:-1] + b'\x01')


def test_missing_vae_holds_before_allocating_base(tmp_path):
    path = tmp_path / 'base.safetensors'
    key = loader.PREFIXES[3] + 'weight'
    sha = write(path, container({key: row()}))
    def decode(_): pytest.fail('Missing VAE must hold before base allocation')
    with pytest.raises(FileNotFoundError):
        loader.load_models(None, None, decode, path, sha, {'tensors': {key: [2]}},
            vae=tmp_path / 'missing.safetensors', vae_sha256='0' * 64)


def test_changed_payload_restored_before_final_hash_is_still_rejected(tmp_path, monkeypatch):
    path = tmp_path / 'test.safetensors'
    # Disable prefetch only in this fault fixture so changed bytes actually
    # reach decoding instead of the reader safely retaining the original data.
    fdopen = loader.os.fdopen
    monkeypatch.setattr(loader.os, 'fdopen', lambda fd, mode: fdopen(fd, mode, buffering=0))
    raw = container({'weight': row(), 'bias': {'dtype': 'F16', 'shape': [2], 'data_offsets': [4, 8]}}, b'\0' * 8)
    sha = write(path, raw)
    initial = path.stat()
    calls = []
    def decode(encoded):
        calls.append(1)
        if len(calls) == 2:
            assert encoded[-1:] == b'\x01', 'Fault must reach the actual decoded payload'
        path.write_bytes(raw[:-1] + b'\x01' if len(calls) == 1 else raw)
        os.utime(path, ns=(initial.st_atime_ns, initial.st_mtime_ns))
        return {'tensor': SimpleNamespace(device=SimpleNamespace(type='cpu'), dtype='torch.float16', shape=(2,))}
    with pytest.raises(ValueError, match='model_loading_decoded_bytes_changed'):
        with loader.verified_file(path, sha, {'weight': [2], 'bias': [2]}) as verified:
            loader.decode_state(verified, decode)
    assert calls == [1, 1] and path.read_bytes() == raw


def test_embedded_vae_is_required_even_with_override(tmp_path):
    key = loader.PREFIXES[3] + 'weight'
    base, vae = tmp_path / 'base.safetensors', tmp_path / 'vae.safetensors'
    base_sha = write(base, container({'unrelated': row()}))
    vae_sha = write(vae, container({'weight': row()}))
    with pytest.raises(ValueError, match='layout_unsupported'):
        loader.load_models(None, None, lambda _: pytest.fail('Unsupported base decoded'), base, base_sha,
            {'tensors': {key: [2]}}, vae=vae, vae_sha256=vae_sha)


@pytest.mark.parametrize('fault', ('count', 'hash', 'size', 'private_loaded', 'dtype', 'reader', 'extra', 'integer_bool'))
def test_strict_full_model_report(fault):
    value = deepcopy(contract.expected_report())
    if fault == 'count': value['tensor_value_checks'] -= 1
    if fault == 'hash': value['fixture_sha256']['base'] = '0' * 64
    if fault == 'size': value['fixture_bytes']['vae'] += 1
    if fault == 'private_loaded': value['selected_model_weights_loaded'] = True
    if fault == 'dtype': value['component_dtypes']['encoder_1'] = 'F16'
    if fault == 'reader': value['reader'] = 'load_file'
    if fault == 'extra': value['private'] = 'generated marker'
    if fault == 'integer_bool': value['generated_model_weights_loaded'] = 1
    with pytest.raises(ValueError): contract.validate_report(value)


def test_fixture_stream_is_bounded_and_vae_has_distinct_values():
    catalog = {'tensors': {loader.PREFIXES[0] + 'weight': [2], loader.PREFIXES[3] + 'bias': [2]}}
    base = b''.join(contract.fixture_blocks(catalog, 'base'))
    vae = b''.join(contract.fixture_blocks(catalog, 'vae'))
    for raw, expected in ((base, b'\0\x20\0\x20\0\x24\0\x24'), (vae, b'\0\xa0\0\xa0')):
        # Sorted first_stage_model precedes model.diffusion_model: the override
        # is the negative of the embedded VAE constant, not another base copy.
        size = int.from_bytes(raw[:8], 'little')
        assert raw[8 + size:] == expected
    assert all(len(block) <= loader.CHUNK for block in contract.fixture_blocks(catalog, 'base'))


@pytest.mark.parametrize('other', ('synthetic_tokenizers', 'synthetic_model_layout', 'synthetic_tensor_loading'))
def test_full_model_excludes_other_experiments_before_any_reads(tmp_path, monkeypatch, other):
    service = ContainedRuntimeQualificationService()
    monkeypatch.setattr(service, '_run', lambda *a, **k: pytest.fail('Mixed probe entered helper'))
    with pytest.raises(TrainingProcessError):
        service.preflight(tmp_path / 'source', tmp_path / 'environment', tmp_path / 'control', None,
            prepare=True, python_base=tmp_path / 'base', synthetic_model_loading=True, **{other: True})
