"""Synthetic reference qualification checks; no native runtime or real weights."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import importlib
import json
import math
from pathlib import Path
import struct
import sys
from types import ModuleType, SimpleNamespace

import pytest

from core import training_reference_experiment as reference
from core import training_reference_loading as reference_loading
from core import training_continuation_execution as execution
from core.training_tokenizer_files import canonical
from tools import qualify_training_reference as qualifier
from tools import training_reference_worker as worker


def tokenizer_binding():
    report = {'slots': [{'role': role, 'identity': 'clip-files-v1:' + str(role) * 64}
                        for role in (1, 2)]}
    fingerprint = execution.digest({'base': 'sha256:' + reference.BASE_SHA256,
        'tokenizers': [row['identity'] for row in report['slots']]})
    contract = {'prerequisite': {'selection': {'component_binding_sha256': fingerprint}}}
    return report, contract


def test_tokenizer_binding_accepts_only_the_bound_original_order():
    report, contract = tokenizer_binding()
    reference.check_tokenizer_binding(report, contract)
    changed = deepcopy(report)
    changed['slots'][1]['identity'] = 'clip-files-v1:' + '3' * 64
    with pytest.raises(ValueError, match='tokenizer_binding_changed'):
        reference.check_tokenizer_binding(changed, contract)


@pytest.mark.parametrize('fault', ['reorder', 'duplicate_role', 'boolean_role', 'float_role',
                                  'missing_role', 'missing_identity', 'extra_slot', 'missing_slot', 'not_list'])
def test_tokenizer_binding_rejects_ambiguous_roles_and_slot_changes(fault):
    report, contract = tokenizer_binding()
    if fault == 'reorder': report['slots'].reverse()
    elif fault == 'duplicate_role': report['slots'][1]['role'] = 1
    elif fault == 'boolean_role': report['slots'][0]['role'] = True
    elif fault == 'float_role': report['slots'][0]['role'] = 1.0
    elif fault == 'missing_role': del report['slots'][0]['role']
    elif fault == 'missing_identity': del report['slots'][0]['identity']
    elif fault == 'extra_slot': report['slots'].append(deepcopy(report['slots'][1]))
    elif fault == 'missing_slot': report['slots'].pop()
    else: report['slots'] = tuple(report['slots'])
    with pytest.raises(ValueError, match='tokenizer_binding_changed'):
        reference.check_tokenizer_binding(report, contract)


@pytest.mark.parametrize('resolution', [512, 1024])
def test_geometry_has_distinct_exact_dataset_identity(resolution):
    identity = reference.dataset_identity(resolution)
    assert len(identity) == 64
    assert identity != reference.dataset_identity(1536 - resolution)
    assert identity == execution.digest({'profile': 'reference-sdxl-generated-data-v1',
        'resolution': resolution, 'captions': reference.CAPTIONS, 'colors': reference.COLORS,
        'repeats': 1, 'shuffle_caption': False})


@pytest.mark.parametrize('resolution', [True, 512.0, '512', 64, 256, 768, 2048, None])
def test_geometry_rejects_unqualified_or_ambiguous_sizes(resolution):
    with pytest.raises(ValueError, match='resolution_unsupported'):
        reference.dataset_identity(resolution)


def baseline_and_resume(step):
    baseline = {'load_calls': 0,
        'batches': [{'batch': i, 'state': str(i)} for i in range(6)],
        'fetches': [{'fetch': i} for i in range(7)],
        'saved_states': [{'model': str(i), 'optimizer': str(i + 5)} for i in range(3)],
        'final_state': {role: role + '-final' for role in execution.STATE_ROLES},
        'base_hashes': {'unet': 'base'}, 'auxiliary_tensors': {'tensor_state_sha256': 'aux'},
        'tokenizers': tokenizer_binding()[0],
        'outputs': [{'weights_sha256': 'weights', 'tensor_specs': {'lora_unet_generated': {'dtype': 'F16', 'shape': [2]}}}]}
    resumed = deepcopy(baseline)
    resumed.update(load_calls=1, batches=deepcopy(baseline['batches'][step * 2:]),
                   fetches=deepcopy(baseline['fetches'][step * 2:]),
                   saved_states=deepcopy(baseline['saved_states'][step:]))
    return baseline, resumed


@pytest.mark.parametrize('step', [1, 2])
def test_mid_epoch_and_epoch_boundary_comparison_accept_exact_remaining_work(step):
    baseline, resumed = baseline_and_resume(step)
    qualifier.compare(baseline, resumed, step)


@pytest.mark.parametrize('fault', ['load', 'batches', 'fetches', 'saved_state', 'final_model', 'final_rng',
                                  'base', 'auxiliary', 'tokenizer', 'weights', 'layout', 'wrong_offset'])
def test_continuation_comparison_rejects_each_distinct_mismatch(fault):
    baseline, resumed = baseline_and_resume(1)
    if fault == 'load': resumed['load_calls'] = 0
    elif fault == 'batches': resumed['batches'][0]['state'] = 'changed'
    elif fault == 'fetches': resumed['fetches'][0]['fetch'] = 77
    elif fault == 'saved_state': resumed['saved_states'][0]['optimizer'] = 'changed'
    elif fault == 'final_model': resumed['final_state']['model'] = 'changed'
    elif fault == 'final_rng': resumed['final_state']['cuda_rng'] = 'changed'
    elif fault == 'base': resumed['base_hashes']['unet'] = 'changed'
    elif fault == 'auxiliary': resumed['auxiliary_tensors']['tensor_state_sha256'] = 'changed'
    elif fault == 'tokenizer': resumed['tokenizers']['slots'].reverse()
    elif fault == 'weights': resumed['outputs'][0]['weights_sha256'] = 'changed'
    elif fault == 'layout': resumed['outputs'][0]['tensor_specs']['lora_unet_generated']['shape'] = [3]
    else: resumed['batches'] = deepcopy(baseline['batches'][1:])
    with pytest.raises(ValueError, match='resume_comparison_changed'):
        qualifier.compare(baseline, resumed, 1)


class TinyTensor:
    """Small scalar/position fixture implementing only the loader's tensor API."""
    def __init__(self, values, shape, dtype='torch.float16'):
        self.values, self.shape, self.dtype = tuple(values), tuple(shape), dtype
        self.device = SimpleNamespace(type='cpu')

    @property
    def ndim(self): return len(self.shape)
    def reshape(self, *shape): return TinyTensor(self.values, shape, self.dtype)
    def cpu(self): return self
    def to(self, dtype): return TinyTensor(self.values, self.shape, dtype)
    def item(self):
        assert len(self.values) == 1
        return self.values[0]


def tiny_torch():
    return SimpleNamespace(float16='torch.float16', int64='torch.int64',
        arange=lambda n, dtype: TinyTensor(range(n), (n,), dtype),
        equal=lambda left, right: left.shape == right.shape and left.values == right.values,
        isfinite=lambda tensor: SimpleNamespace(item=lambda: all(math.isfinite(value) for value in tensor.values)))


def tiny_reference_file(tmp_path, fault=None):
    # 2,513 generated scalar weights exercise exact routing, not SDXL shapes.
    normal = {f'generated.weight{n:04d}': [1] for n in range(2513)}
    tensors = [(name, shape, [float(n % 3)]) for n, (name, shape) in enumerate(normal.items())]
    positions = list(range(77))
    if fault == 'positions': positions[17] = 18
    scale = float('inf') if fault == 'infinite' else float('nan') if fault == 'nan' else 2.5
    tensors.extend([(reference_loading.POSITION_IDS, [1, 77], positions),
                    (reference_loading.LOGIT_SCALE, [] if fault != 'scale_shape' else [1], [scale])])
    rows, chunks, offset = {}, [], 0
    for name, shape, values in tensors:
        raw = struct.pack('<' + 'e' * len(values), *values)
        rows[name] = {'dtype': 'F16', 'shape': shape, 'data_offsets': [offset, offset + len(raw)]}
        offset += len(raw)
        chunks.append(raw)
    header = canonical(rows)
    header += b' ' * (-len(header) % 8)
    raw = struct.pack('<Q', len(header)) + header + b''.join(chunks)
    path = tmp_path / 'generated-reference.safetensors'
    path.write_bytes(raw)
    return path, hashlib.sha256(raw).hexdigest(), {'tensors': normal}


def decoding_double(encoded):
    size = int.from_bytes(encoded[:8], 'little')
    row = json.loads(encoded[8:8 + size])['tensor']
    raw = encoded[8 + size:]
    values = struct.unpack('<' + 'e' * (len(raw) // 2), raw)
    return {'tensor': TinyTensor(values, row['shape'])}


def loader_harness(monkeypatch, path, fault=None):
    torch = tiny_torch()
    observed = {'assembled': [], 'handles': [], 'hashes': [], 'extras': []}
    original_verified = reference_loading.loading.verified_file
    original_hash = reference_loading.loading._hash
    @contextmanager
    def verified(*args):
        with original_verified(*args) as value:
            observed['handles'].append(value[0])
            yield value
    def hashed(handle):
        observed['hashes'].append(True)
        return original_hash(handle)
    def assemble(module, supplied_torch, state):
        assert module is None and supplied_torch is torch
        assert len(state) == 2513 and all(name.startswith('generated.weight') for name in state)
        observed['assembled'].append(set(state))
        state.clear()
        values = list(range(77))
        if fault == 'runtime_positions': values[0] = 1
        dtype = 'torch.float16' if fault == 'runtime_dtype' else 'torch.int64'
        encoder = SimpleNamespace(text_model=SimpleNamespace(embeddings=SimpleNamespace(
            position_ids=TinyTensor(values, (1, 77), dtype))))
        if fault == 'changed_bytes':
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        return {'encoder_1': encoder, 'encoder_2': object(), 'vae': object(), 'unet': object()}
    def auxiliary_hash(extras, supplied_torch):
        assert supplied_torch is torch
        observed['extras'].append({name: tuple(tensor.values) for name, tensor in extras.items()})
        return 'a' * 64
    monkeypatch.setattr(reference_loading.loading, 'verified_file', verified)
    monkeypatch.setattr(reference_loading.loading, '_hash', hashed)
    monkeypatch.setattr(reference_loading.loading, 'assemble', assemble)
    monkeypatch.setattr(reference_loading, 'state_hash', auxiliary_hash)
    return torch, observed


def test_reference_loader_routes_only_normal_tensors_and_preserves_verified_extras(tmp_path, monkeypatch):
    path, digest, catalog = tiny_reference_file(tmp_path)
    torch, observed = loader_harness(monkeypatch, path)
    models, evidence = reference_loading.load_reference_models(None, torch, decoding_double, path, digest, catalog)
    assert set(models) == {'encoder_1', 'encoder_2', 'vae', 'unet'}
    assert len(observed['assembled']) == 1 and len(observed['assembled'][0]) == 2513
    assert observed['extras'] == [{reference_loading.POSITION_IDS: tuple(range(77)), reference_loading.LOGIT_SCALE: (2.5,)}]
    assert evidence == {'profile': 'sdxl-reference-encoder-extras-v1', 'tensor_state_sha256': 'a' * 64,
        'position_ids_verified': True, 'logit_scale': 2.5,
        'logit_scale_use': 'retained_base_identity_not_used_by_sdxl_conditioning'}
    assert len(observed['hashes']) == 2 and all(handle.closed for handle in observed['handles'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


@pytest.mark.parametrize('fault', ['positions', 'infinite', 'nan', 'scale_shape', 'runtime_positions', 'runtime_dtype', 'changed_bytes'])
def test_reference_loader_rejects_bad_auxiliary_state_and_changed_verified_file(tmp_path, monkeypatch, fault):
    path, digest, catalog = tiny_reference_file(tmp_path, fault)
    torch, observed = loader_harness(monkeypatch, path, fault)
    with pytest.raises(ValueError, match='reference_encoder_|model_loading_'):
        reference_loading.load_reference_models(None, torch, decoding_double, path, digest, catalog)
    assert all(handle.closed for handle in observed['handles'])
    if fault in ('positions', 'infinite', 'nan', 'scale_shape'):
        assert observed['assembled'] == []
    if fault == 'changed_bytes':
        assert len(observed['hashes']) == 2


def test_worker_guard_permits_only_exact_final_and_state_tensor_paths_before_native_import(tmp_path, monkeypatch):
    from tools import training_runtime_probe as probe
    source, code, site, resources = (tmp_path / name for name in ('source', 'code', 'site', 'public-resources'))
    for path in (source, code, site, resources): path.mkdir()
    (source / 'train_network.py').write_bytes(b'generated source; never executed')
    patch = code / 'patched.py'
    patch.write_bytes(b'generated patch; never executed')
    work = tmp_path / 'run' / 'work'
    work.mkdir(parents=True)
    monkeypatch.chdir(work)
    calls, audit = [], []
    monkeypatch.setattr(probe.sys, 'addaudithook', audit.append)
    def guard(*args, **kwargs):
        probe.install_guard(*args, **kwargs)
        calls.append(kwargs)
        # This raises with the old omission, exercising the actual audit hook.
        audit[-1]('open', (str(work / 'generated-training.safetensors'), 'rb', 0))
        audit[-1]('open', (str(work / 'training-step00000001-state/model.safetensors'), 'rb', 0))
        with pytest.raises(probe.ProbeDenied):
            audit[-1]('open', (str(work / 'unlisted.safetensors'), 'rb', 0))
        raise RuntimeError('generated_stop_before_native_import')
    prepared = {'synthetic': 'prepared'}
    fake_execution = SimpleNamespace(FIXED=execution.FIXED, source_identity=lambda *args: prepared)
    modules = {'training_continuation_hooks': SimpleNamespace(prepare_environment=lambda: None),
               'training_continuation_execution': fake_execution, 'training_process': SimpleNamespace(),
               'training_reference_experiment': reference}
    def owned(name):
        assert name.startswith('_collectigen_reference.'), 'No native module may be imported'
        return modules[name.split('.')[-1]]
    monkeypatch.setattr(worker, 'importlib', SimpleNamespace(import_module=owned))
    monkeypatch.setattr(worker, 'runpy', SimpleNamespace(run_path=lambda _: {'install_guard': guard}))
    monkeypatch.setattr(worker, 'sys', SimpleNamespace(modules={}, path=list(sys.path), base_prefix=sys.base_prefix))
    settings = {**execution.FIXED, 'network_dim': 32, 'network_alpha': 16.0, 'learning_rate': .0001,
        'mixed_precision': 'bf16', 'gradient_checkpointing': True, 'max_train_steps': 3,
        'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    request = {'code': str(code), 'source': str(source), 'site': str(site), 'resolution': 512,
        'resources': str(resources), 'previous': None, 'patch': str(patch), 'probe': str(tmp_path / 'probe.py'),
        'catalog': {}, 'contract': {'settings': settings, 'epoch_batches': 4,
            'dataset_order_sha256': reference.dataset_identity(512), 'prepared_source': prepared,
            'prerequisite': {'selection': {'base_id': 'sha256:' + reference.BASE_SHA256}}}}
    with pytest.raises(RuntimeError, match='stop_before_native_import'):
        worker.run(request)
    assert len(calls) == 1 and calls[0]['profile'] == 'local-processing-v1'


def test_qualifier_stages_importable_pure_tokenizer_helpers_before_any_process(tmp_path, monkeypatch):
    from core import background_jobs, training_preflight, training_file_inventory, training_resume_adapter
    source = tmp_path / 'synthetic-source'
    source.mkdir()
    (source / 'train_network.py').write_bytes(b'generated source; never executed')
    resources = tmp_path / 'synthetic-public-resources'
    resources.mkdir()
    run_parent = tmp_path / 'qualifications'
    run_parent.mkdir()
    work_root = run_parent / 'reference-01'
    inspected = []
    class Jobs:
        def shutdown(self): pass
    class Process:
        def prepare(self, *args, **kwargs):
            code = work_root / 'frozen-code'
            package = ModuleType('_generated_reference_stage')
            package.__path__ = [str(code)]
            monkeypatch.setitem(sys.modules, package.__name__, package)
            try:
                loaded = importlib.import_module(package.__name__ + '.training_reference_tokenizers')
                assert callable(loaded.load_reference_tokenizers)
                assert Path(sys.modules[package.__name__ + '.training_tokenizer_files'].__file__).parent == code
                inspected.append(True)
            finally:
                for name in list(sys.modules):
                    if name.startswith(package.__name__ + '.'):
                        monkeypatch.delitem(sys.modules, name)
            raise ValueError('reference_synthetic_staging_complete')
        def execute(self, *args, **kwargs):
            raise AssertionError('No native process may execute')
    class Service:
        process = Process()
        def preflight(self, *args, **kwargs):
            inspection = SimpleNamespace(probe_ready=True, site_packages='synthetic-site', interpreter='synthetic-python')
            return inspection, SimpleNamespace(inventories=[]), {'source': str(source)}, {}
    monkeypatch.setattr(background_jobs, 'BackgroundJobManager', Jobs)
    monkeypatch.setattr(training_preflight, 'ContainedRuntimeQualificationService', Service)
    monkeypatch.setattr(qualifier.continuation, 'check_profile_code', lambda: None)
    monkeypatch.setattr(qualifier.continuation, 'CODE_HASHES', {'training_tokenizer_contract.py': [], 'training_source_io.py': []})
    monkeypatch.setattr(qualifier.execution, 'implementation_identity', lambda: {})
    monkeypatch.setattr(qualifier.execution, 'source_identity', lambda *args: {})
    monkeypatch.setattr(training_resume_adapter, 'patch_source', lambda *args: '# generated patch')
    monkeypatch.setattr(qualifier, 'reference_contract', lambda *args: {'generated': 'staging-only'})
    # Storage has separate primary-owned tests; this seam exercises only staging.
    monkeypatch.setattr(qualifier, 'storage_usage', lambda *args: 0)
    usage = qualifier.shutil.disk_usage(run_parent)
    monkeypatch.setattr(qualifier.shutil, 'disk_usage', lambda _: type(usage)(64 * 1024**3, 0, 64 * 1024**3))
    monkeypatch.setattr(training_file_inventory.SoftwareInventoryService, 'capture', lambda *args: SimpleNamespace())
    monkeypatch.setattr(training_file_inventory.SoftwareInventoryService, 'save', lambda value, path: path.write_bytes(b'{}'))
    options = SimpleNamespace(work_root=work_root, source=source, resources=resources,
        environment=tmp_path / 'environment', python_base=tmp_path / 'python', resolution=512, profile='synthetic')
    assert qualifier.qualify(options) == 2
    assert inspected == [True]
    report = json.loads((work_root / 'result.json').read_bytes())
    assert report['reason'] == 'reference_synthetic_staging_complete'
    assert report['phases'] == {} and report['execution_ready'] is False


def test_qualification_report_has_explicit_large_readback_bound(tmp_path):
    value = {'status': 'generated', 'evidence': 'x' * (700 * 1024)}
    path = tmp_path / 'result.json'
    qualifier.write_report(path, value)
    assert json.loads(path.read_bytes()) == value
    with pytest.raises(FileExistsError):
        qualifier.write_report(path, value)
    with pytest.raises(ValueError, match='report_size_bound'):
        qualifier.write_report(tmp_path / 'oversize.json', {'evidence': 'x' * (4 * 1024**2)})
    assert not (tmp_path / 'oversize.json').exists()


def test_storage_budget_counts_only_explicit_nonoverlapping_roots(tmp_path):
    resources, qualification = tmp_path / 'resources', tmp_path / 'qualification'
    resources.mkdir()
    qualification.mkdir()
    (resources / 'public.bin').write_bytes(b'123')
    (qualification / 'generated.bin').write_bytes(b'45678')
    (tmp_path / 'outside.bin').write_bytes(b'x' * 500)
    assert qualifier.storage_usage(resources, qualification) == 8
    with pytest.raises(ValueError, match='roots_overlap'):
        qualifier.storage_usage(resources, resources)
    with pytest.raises(ValueError, match='roots_overlap'):
        qualifier.storage_usage(resources, tmp_path)
