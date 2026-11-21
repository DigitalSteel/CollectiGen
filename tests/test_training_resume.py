"""Generated counter, source admission, sampler and continuation regressions."""
from copy import deepcopy
import hashlib
from io import BytesIO
import random
from types import SimpleNamespace
import zipfile

import pytest

from core import training_resume_adapter as adapter
from tools import qualify_training_resume as experiment


@pytest.mark.parametrize('batches', (1, 2, 3, 4, 5, 8, 17))
@pytest.mark.parametrize('accumulation', (1, 2, 3, 8))
def test_optimizer_position_matches_consumed_batches_including_short_tail(batches, accumulation):
    # Independent loop simulation includes the final partial accumulation.
    checkpoints = [(0, 0, 0)]
    count = 0
    for epoch in range(3):
        for batch in range(batches):
            if (batch + 1) % accumulation == 0 or batch + 1 == batches:
                count += 1
                checkpoints.append((epoch + 1, 0, count) if batch + 1 == batches else (epoch, batch + 1, count))
    for expected in checkpoints:
        assert adapter.position(expected[2], batches, accumulation, count + 1) == expected


@pytest.mark.parametrize('values', ((True, 4, 2, 3), (-1, 4, 2, 3), (3, 4, 2, 3),
    (4, 4, 2, 3), (0, 0, 2, 3), (0, 4, 0, 3), (0, 4, 1025, 3),
    (0, 1000001, 2, 3), (0, 4, 2, 1_000_000_001), (1., 4, 2, 3)))
def test_invalid_or_complete_resume_is_held(values):
    with pytest.raises(ValueError, match='resume_position_invalid'):
        adapter.position(*values)


def test_sampler_reconstructs_exact_epoch_suffix_without_touching_training_rng():
    state = random.getstate()
    first = adapter.EpochSampler(41, 42)
    for epoch in range(3):
        first.select(epoch, 0)
        whole = list(first)
        assert sorted(whole) == list(range(41)) and whole != sorted(whole)
        for skip in (1, 2, 17, 40):
            fresh = adapter.EpochSampler(41, 42)
            fresh.select(epoch, skip)
            assert len(fresh) == 41 and list(fresh) == whole[skip:]
    assert random.getstate() == state


@pytest.mark.parametrize('epoch,skip', ((-1, 0), (True, 0), (0, -1), (0, 4), (0, True)))
def test_sampler_rejects_invalid_cursor(epoch, skip):
    with pytest.raises(ValueError):
        adapter.EpochSampler(4, 42).select(epoch, skip)


def test_epoch_setup_precedes_fetch_and_preserves_training_rng_even_on_failure():
    runtime = adapter.Runtime(None, None)
    runtime.sampler = adapter.EpochSampler(4, 42)
    seeds, epochs = [], []
    runtime.generator = SimpleNamespace(manual_seed=seeds.append)
    def epoch(value):
        epochs.append(value)
        random.seed(0)
        if value == 3:
            raise RuntimeError('generated dataset error')
    runtime.dataset = SimpleNamespace(set_current_epoch=epoch)
    state = random.getstate()
    runtime.begin_epoch(1, 2)
    assert epochs == [2] and seeds == [43]
    assert runtime.sampler.skip == 2 and random.getstate() == state
    with pytest.raises(RuntimeError):
        runtime.begin_epoch(2, 0)
    assert random.getstate() == state


def test_unreviewed_source_is_rejected_even_with_a_forged_catalog():
    raw = b'raise RuntimeError("must never execute")'
    with pytest.raises(ValueError, match='resume_source_changed'):
        adapter.patch_source(raw, {'source_revision': adapter.REVISION,
            'files': {'train_network.py': [hashlib.sha256(raw).hexdigest()]}})


@pytest.mark.parametrize('field,value', (('num_processes', 2), ('seed', None), ('num_workers', 1),
    ('persistent_workers', True), ('batch_size', 2), ('shuffle', False), ('initial_step', 1),
    ('initial_epoch', 1), ('skip_until_initial_step', True), ('max_train_epochs', 1)))
def test_unqualified_loader_settings_hold_before_constructing_a_loader(field, value):
    args = SimpleNamespace(seed=42, initial_step=None, initial_epoch=None,
        skip_until_initial_step=False, max_train_epochs=None)
    accelerator = SimpleNamespace(num_processes=1)
    kwargs = dict(batch_size=1, shuffle=True, num_workers=0, persistent_workers=False)
    if field in kwargs:
        kwargs[field] = value
    elif field == 'num_processes':
        accelerator.num_processes = value
    else:
        setattr(args, field, value)
    with pytest.raises(ValueError, match='resume_runtime_scope_invalid'):
        adapter.Runtime(None, None).dataloader(None, args, accelerator, [0, 1], **kwargs)


def test_generated_bundle_is_exact_and_deterministic():
    raw = experiment.bundle()
    assert raw == experiment.bundle()
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        assert set(archive.namelist()) == {'_collectigen_resume/__init__.py'} | {
            '_collectigen_resume/' + path.name for path in experiment.code_paths()}
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())
    worker = experiment.worker_source()
    assert worker == experiment.worker_source()
    compile(worker, '<generated worker>', 'exec')


def test_exact_patch_moves_only_reviewed_counter_and_loader_anchors(monkeypatch):
    raw = b'''class Trainer:
    def train(self):
        train_dataloader = torch.utils.data.DataLoader(
            dataset, shuffle=True)
        state = {"current_step": current_step.value + 1}
        args_util.resume_from_local_or_hf_if_specified(accelerator, args)
        # calculate steps to skip when resuming or starting from a specific step
        global_step = -1
        noise_scheduler = self.get_noise_scheduler(args, accelerator.device)
        if initial_step > 0:  # only if skip_until_initial_step is specified
            global_step = -2
        # log device and dtype for each model
        progress = range(args.max_train_steps - initial_step)
        for epoch in range(2):
            current_epoch.value = epoch + 1
            for batch in range(2):
                if True:
                    if True:
                        if True:
                            if True:
                                checkpoint_io.save_and_remove_state_stepwise(args, accelerator, global_step)
'''
    digest = hashlib.sha256(raw).hexdigest()
    # Generated source tests anchor behavior, not actual source admission.
    monkeypatch.setattr(adapter, 'SOURCE_HASHES', (digest,))
    catalog = {'source_revision': adapter.REVISION, 'files': {'train_network.py': [digest]}}
    patched = adapter.patch_source(raw, catalog)
    compile(patched, '<generated trainer>', 'exec')
    assert 'global_step = -' not in patched and '"current_step": global_step' in patched
    assert '_collectigen_resume.dataloader(torch, args, accelerator,' in patched
    assert '_collectigen_resume.begin_epoch(epoch, resume_batches' in patched
    assert '_collectigen_resume.after_load(accelerator, network, optimizer, lr_scheduler)' in patched
    assert 'range(args.max_train_steps - global_step)' in patched
    assert '_collectigen_resume.save_state(args, accelerator, global_step)' in patched
    with pytest.raises(ValueError, match='resume_source_changed'):
        adapter.patch_source(raw + b'\n', catalog)


def reports(step):
    reference = {'status': 'generated_resume_phase_passed', 'configuration': {'fixture': True},
        'profile': adapter.PROFILE, 'base_hashes': {'unet': 'a' * 64},
        'saves': {str(i): {'state': {'step': i}} for i in range(1, 4)},
        'batches': [{'example': i, 'noise': i, 'loss': float(i)} for i in range(6)],
        'final_state': {'optimizer': 'b' * 64},
        'weights': [{'step': i, 'hash': str(i)} for i in (1, 2, 3, 3)]}
    resumed = deepcopy(reference)
    resumed.update(restored=reference['saves'][str(step)]['state'],
        batches=deepcopy(reference['batches'][step * 2:]),
        weights=[row for row in reference['weights'] if row['step'] > step],
        saves={key: row for key, row in reference['saves'].items() if int(key) > step})
    return reference, resumed


@pytest.mark.parametrize('step', (1, 2))
@pytest.mark.parametrize('fault', ('none', 'order', 'noise', 'loss', 'optimizer', 'restore', 'missing_save', 'weights', 'profile'))
def test_continuation_requires_exact_order_rng_compute_and_progress(step, fault):
    reference, resumed = reports(step)
    if fault in ('order', 'noise', 'loss'):
        resumed['batches'][0][{'order': 'example', 'noise': 'noise', 'loss': 'loss'}[fault]] = -1
    elif fault == 'optimizer':
        resumed['final_state']['optimizer'] = '0' * 64
    elif fault == 'restore':
        resumed['restored'] = {'step': -1}
    elif fault == 'missing_save':
        resumed['saves'] = {}
    elif fault == 'weights':
        resumed['weights'] = []
    elif fault == 'profile':
        resumed['profile'] = 'other'
    if fault == 'none':
        assert experiment.compare(reference, resumed, step)
    else:
        with pytest.raises(ValueError, match='resume_continuation_changed'):
            experiment.compare(reference, resumed, step)


def phase():
    state = {key: 'a' * 64 for key in ('model', 'optimizer', 'optimizer_binding', 'scheduler', 'python_rng', 'numpy_rng', 'torch_rng', 'cuda_rng', 'accelerator_step')}
    states = [{**state, 'model': f'{step:064x}', 'optimizer': f'{step + 8:064x}'} for step in range(4)]
    return {'schema_version': 1, 'status': 'generated_resume_phase_passed', 'profile': adapter.PROFILE,
        'source_revision': adapter.REVISION, 'source_sha256': adapter.SOURCE_HASHES[0],
        'patched_source_sha256': 'b' * 64, 'denials': [], 'execution_ready': False,
        'selected_training_started': False, 'full_sdxl_resume_verified': False,
        'configuration': {'cpu_order_control': True}, 'base_hashes': {},
        'binding': {'run_id': 'c' * 32, 'process_sha256': 'd' * 64, 'preview_sha256': 'e' * 64},
        'final_state': states[3],
        'batches': [{'example': i % 4, 'epoch': i // 4, 'before': states[i // 2],
            'accumulator_step': (i + 1) % 4, 'noise': 'f' * 64, 'loss': 1.0} for i in range(6)],
        'saves': {str(i): {'name': f'generated-training-step{i:08d}-state', 'step': i,
            'epoch': 1 if i < 3 else 2, 'state': states[i], 'receipt_sha256': '1' * 64,
            'completion_sha256': '2' * 64} for i in (1, 2, 3)},
        'weights': [{'step': i, 'hash': 'a' * 64} for i in (1, 2, 3)],
        'fetches': [{'epoch': i // 4, 'index': i % 4, 'example': i % 4} for i in range(7)]}


@pytest.mark.parametrize('fault', ('none', 'schema', 'truthy', 'extra', 'revision', 'source', 'patch',
    'denial', 'binding', 'config', 'state', 'nonfinite', 'count', 'position', 'receipt', 'weights', 'fetch', 'phase'))
def test_versioned_phase_rejects_malformed_or_overstated_evidence(fault):
    value = phase()
    if fault == 'schema': value['schema_version'] = True
    elif fault == 'truthy': value['execution_ready'] = 0
    elif fault == 'extra': value['unknown'] = None
    elif fault == 'revision': value['source_revision'] = 'other'
    elif fault == 'source': value['source_sha256'] = '0' * 64
    elif fault == 'patch': value['patched_source_sha256'] = '0' * 64
    elif fault == 'denial': value['denials'] = ['generated denial']
    elif fault == 'binding': value['binding']['run_id'] = '../wrong'
    elif fault == 'config': value['configuration'] = {'cpu_order_control': 1}
    elif fault == 'state': value['final_state'] = {}
    elif fault == 'nonfinite': value['batches'][0]['loss'] = float('nan')
    elif fault == 'count': value['batches'].pop()
    elif fault == 'position': value['saves']['1']['step'] = True
    elif fault == 'receipt': value['saves']['1']['receipt_sha256'] = 'bad'
    elif fault == 'weights': value['weights'] = []
    elif fault == 'fetch': value['fetches'].pop()
    elif fault == 'phase': value['batches'][0]['accumulator_step'] = 0
    if fault == 'none':
        assert experiment.validate_phase(value, 0, True, 'b' * 64) == value
    else:
        with pytest.raises(ValueError, match='resume_report_invalid'):
            experiment.validate_phase(value, 0, True, 'b' * 64)


def test_optimizer_binding_detects_positional_slot_reassignment_and_layout_changes():
    from core.training_resume_experiment import optimizer_binding
    def parameter():
        return SimpleNamespace(dtype='float32', device='cuda:0', shape=(2, 2), stride=lambda: (2, 1))
    first, second = parameter(), parameter()
    model = SimpleNamespace(named_parameters=lambda: iter((('first', first), ('second', second))))
    optimizer = SimpleNamespace(param_groups=[{'params': [first, second]}])
    before = optimizer_binding(model, optimizer)
    # A state_dict can keep the same positional IDs despite this reassignment.
    optimizer.param_groups[0]['params'].reverse()
    assert optimizer_binding(model, optimizer) != before
    optimizer.param_groups[0]['params'].reverse()
    assert optimizer_binding(model, optimizer) == before
    second.device = 'cpu'
    assert optimizer_binding(model, optimizer) != before
    optimizer.param_groups[0]['params'] = [first, first]
    with pytest.raises(ValueError, match='resume_optimizer_binding_invalid'):
        optimizer_binding(model, optimizer)
    optimizer.param_groups[0]['params'] = [parameter()]
    with pytest.raises(ValueError, match='resume_optimizer_binding_invalid'):
        optimizer_binding(model, optimizer)


def gpu_phase():
    value = phase()
    del value['fetches'], value['full_sdxl_resume_verified']
    value['learned_resource_compatibility_verified'] = False
    value['configuration'] = {'images': 4, 'accumulation': 2, 'maximum_steps': 3,
        'seed': 42, 'workers': 0, 'random_augmentation': False, 'console_log_simple': True,
        'deterministic_algorithms': True, 'cublas_workspace_config': ':4096:8',
        'cudnn_benchmark': False, 'cudnn_deterministic': True}
    value['base_hashes'] = {key: '1' * 64 for key in ('unet', 'encoder_1', 'encoder_2', 'vae')}
    value['device'] = {'index': 0, 'capability': [12, 0], 'total_bytes': 16 * 1024**3,
        'free_before_bytes': 10 * 1024**3, 'peak_allocated_bytes': 8 * 1024**3}
    value['weights'].append(deepcopy(value['weights'][-1]))
    for index, row in enumerate(value['batches']):
        row.update(latents='2' * 64, gradients={'values': '3' * 64, 'layout': '4' * 64, 'present': 1444, 'sync': bool(index % 2)},
            update_gradients={'values': '5' * 64, 'layout': '4' * 64, 'present': 1444, 'sync': bool(index % 2)})
    return value


@pytest.mark.parametrize('fault', ('none', 'gradient_missing', 'gradient_hash', 'gradient_layout',
    'gradient_sync', 'update_sync_type', 'binding_missing', 'deterministic', 'cublas', 'device', 'learned'))
def test_gpu_phase_requires_deterministic_gradient_and_optimizer_binding_evidence(fault):
    value = gpu_phase()
    if fault == 'gradient_missing': del value['batches'][0]['gradients']
    elif fault == 'gradient_hash': value['batches'][0]['gradients']['values'] = 'wrong'
    elif fault == 'gradient_layout': value['batches'][0]['gradients']['layout'] = 'wrong'
    elif fault == 'gradient_sync': value['batches'][0]['gradients']['sync'] = True
    elif fault == 'update_sync_type': value['batches'][0]['update_gradients']['sync'] = 0
    elif fault == 'binding_missing': del value['final_state']['optimizer_binding']
    elif fault == 'deterministic': value['configuration']['deterministic_algorithms'] = False
    elif fault == 'cublas': value['configuration']['cublas_workspace_config'] = ''
    elif fault == 'device': value['device']['free_before_bytes'] = 4 * 1024**3
    elif fault == 'learned': value['learned_resource_compatibility_verified'] = True
    if fault == 'none':
        assert experiment.validate_phase(value, 0, False, 'b' * 64) == value
    else:
        with pytest.raises(ValueError, match='resume_report_invalid'):
            experiment.validate_phase(value, 0, False, 'b' * 64)


@pytest.mark.parametrize('fault', ('none', 'no_update', 'premature_update', 'lost_update', 'final', 'no_gradients', 'count_type'))
def test_phase_requires_real_updates_and_continuous_state(fault):
    value = gpu_phase()
    if fault == 'no_update':
        for row in value['batches']:
            row['before']['model'] = row['before']['optimizer'] = '0' * 64
        for row in value['saves'].values():
            row['state']['model'] = row['state']['optimizer'] = '0' * 64
    elif fault == 'premature_update':
        value['batches'][1]['before'] = {**value['batches'][1]['before'], 'model': '7' * 64}
    elif fault == 'lost_update':
        value['batches'][2]['before'] = {**value['batches'][2]['before'], 'optimizer': '7' * 64}
    elif fault == 'final': value['final_state'] = {**value['final_state'], 'model': '7' * 64}
    elif fault == 'no_gradients': value['batches'][0]['gradients']['present'] = 0
    elif fault == 'count_type': value['batches'][0]['gradients']['present'] = 1444.0
    if fault == 'none':
        assert experiment.validate_phase(value, 0, False, 'b' * 64) == value
    else:
        with pytest.raises(ValueError, match='resume_report_invalid'):
            experiment.validate_phase(value, 0, False, 'b' * 64)
