"""Generated-only resolved schedule, hook ordering and retained journal checks."""
from copy import deepcopy
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_checkpoint as checkpoint
from core import training_continuation as continuation
from core import training_continuation_execution as execution
from core import training_continuation_hooks as hooks
from core.training_process import _bytes
from test_training_continuation import contract_fixture
from test_training_checkpoint import BINDING


def fixture_contract(tmp_path, batches=4, maximum=3):
    prerequisite = contract_fixture(tmp_path)[2]
    settings = {**deepcopy(execution.FIXED), 'network_dim': 32, 'network_alpha': 16.0,
        'learning_rate': .001, 'mixed_precision': 'no', 'gradient_checkpointing': True,
        'max_train_steps': maximum, 'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    source = {'original_sha256': continuation.SOURCE_SHA256, 'patched_sha256': continuation.PATCH_SHA256,
        'catalog_sha256': 'a' * 64}
    return execution.resolved_contract(prerequisite, settings, batches, 'b' * 64, source)


def fake_torch():
    return SimpleNamespace(get_num_threads=lambda: 2, are_deterministic_algorithms_enabled=lambda: True,
        cuda=SimpleNamespace(is_initialized=lambda: False),
        backends=SimpleNamespace(cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=False)),
            cudnn=SimpleNamespace(allow_tf32=False, benchmark=False, deterministic=True)),
        Generator=lambda **k: SimpleNamespace(manual_seed=lambda x: None),
        utils=SimpleNamespace(data=SimpleNamespace(DataLoader=lambda dataset, **k: dataset)))


class Dataset:
    def __init__(self, count=4): self.count = count
    def __len__(self): return self.count
    def set_current_epoch(self, epoch): pass


def make_runtime(tmp_path, monkeypatch, *, contract=None, binding=BINDING, previous=None):
    if contract is None: contract = fixture_contract(tmp_path)
    destination = tmp_path / binding['run_id']
    work = destination / 'work'; work.mkdir(parents=True)
    torch = fake_torch()
    monkeypatch.setenv('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    runtime = hooks.Runtime(work, binding, contract, torch, None, previous=previous)
    args = SimpleNamespace(**deepcopy(contract['settings']), save_state=True, resume=None, resume_from_huggingface=False)
    if previous:
        row = execution.anchored_checkpoint(**previous, contract=contract)
        args.resume = str(Path(previous['destination']) / 'work' / row['name'])
    calls = []
    accelerator = SimpleNamespace(num_processes=1, distributed_type='NO', mixed_precision='no',
        gradient_accumulation_steps=2, sync_gradients=True, register_load_state_pre_hook=calls.append)
    state = {role: 'a' * 64 for role in execution.STATE_ROLES}
    monkeypatch.setattr(hooks, 'snapshot', lambda *a, **k: deepcopy(state))
    def save(folder):
        step = runtime.last_step + 1
        epoch = math.ceil(step / math.ceil(contract['epoch_batches'] / 2))
        for name in checkpoint.FILES:
            (Path(folder) / name).write_bytes(b'generated opaque state')
        (Path(folder) / 'train_state.json').write_bytes(_bytes({'current_epoch': epoch, 'current_step': step}))
    accelerator.save_state = save
    runtime.dataloader(torch, args, accelerator, Dataset(contract['epoch_batches']), batch_size=1,
        shuffle=True, num_workers=0, persistent_workers=False)
    return runtime, args, accelerator, state, calls


def anchor_fixture(runtime, status='exited_unverified'):
    rows = runtime.journal.read(runtime.sequence - 1, runtime.tip)
    entries = []
    for row in rows:
        entries.append({**{key: row[key] for key in ('sequence','name','step','epoch')}, 'tip': execution.digest(row)})
    value = {'schema_version': 1, 'profile': execution.PROFILE, 'binding': runtime.binding,
        'contract_sha256': execution.digest(runtime.contract), 'process_tip': 'f' * 64,
        'process_state': status, 'entries': entries, 'tail_held': False, 'resume_ready': False}
    (runtime.work.parent / 'checkpoint-anchor.json').write_bytes(_bytes(value))
    return {'destination': str(runtime.work.parent), 'binding': runtime.binding,
        'anchor_sha256': execution.digest(value), 'sequence': 0}


def test_shared_lightweight_profile_identifiers_match_application_contract():
    from core.training_runtime_contract import ADAPTER_ID, ADAPTER_VERSION, RUNTIME_PROFILE_NAMES
    from core.training_runtime_qualification import PROFILES
    from core import training_adapter_preview
    assert set(PROFILES) == RUNTIME_PROFILE_NAMES
    assert (ADAPTER_ID, ADAPTER_VERSION) == (training_adapter_preview.ADAPTER_ID, training_adapter_preview.ADAPTER_VERSION)


@pytest.mark.parametrize('batches', (1, 3, 4, 5, 17))
def test_resolved_positions_include_short_tail_and_completed_state(tmp_path, batches):
    contract = fixture_contract(tmp_path, batches, 12)
    count = 0
    for epoch in range(12):
        for batch in range(batches):
            if (batch + 1) % 2 == 0 or batch + 1 == batches:
                count += 1
                execution.saved_position(contract, count, epoch + 1)
                if count == 12:
                    with pytest.raises(ValueError): execution.saved_position(contract, count, epoch + 1, resume=True)
                    return
                cursor = execution.saved_position(contract, count, epoch + 1, resume=True)
                expected = (epoch + 1, 0, count) if batch + 1 == batches else (epoch, batch + 1, count)
                assert cursor == expected


@pytest.mark.parametrize('field,value', (('max_train_steps', True), ('max_train_steps', 0),
    ('save_every_n_steps', 0), ('learning_rate', float('nan')), ('network_alpha', 1000),
    ('mixed_precision', 'fp64'), ('initial_step', 1), ('optimizer_type', 'Adam'),
    ('lr_scheduler_args', ['changed']), ('console_log_simple', False), ('save_every_n_steps', 2)))
def test_invalid_execution_settings_hold(tmp_path, field, value):
    contract = fixture_contract(tmp_path)
    contract['settings'][field] = value
    with pytest.raises(ValueError): execution.validate_contract(contract)


def test_fresh_save_and_resume_require_exact_callback_order(tmp_path, monkeypatch):
    runtime, args, accelerator, state, calls = make_runtime(tmp_path, monkeypatch)
    assert calls == [runtime.before_load]
    with pytest.raises(ValueError, match='fetch_before'): runtime.begin_epoch(0, 0)
    runtime.after_load(accelerator, None, None, None)
    runtime.begin_epoch(0, 0)
    saved = runtime.save_state(args, accelerator, 1)
    assert saved['journal_tip'] == runtime.tip
    previous = anchor_fixture(runtime)
    binding = {**BINDING, 'run_id': '2' * 32}
    resumed, new_args, new_accel, new_state, _ = make_runtime(tmp_path, monkeypatch,
        contract=runtime.contract, binding=binding, previous=previous)
    with pytest.raises(ValueError, match='load_hook_missing'): resumed.after_load(new_accel, None, None, None)
    resumed.before_load([], new_args.resume)
    resumed.after_load(new_accel, None, None, None)
    resumed.begin_epoch(0, 2)
    assert resumed.last_step == 1
    with pytest.raises(ValueError, match='unexpected_load'): resumed.before_load([], new_args.resume)
    with pytest.raises(ValueError, match='callback_order'): resumed.after_load(new_accel, None, None, None)


@pytest.mark.parametrize('role', sorted(execution.STATE_ROLES))
def test_restored_state_mismatch_stops_before_fetch(tmp_path, monkeypatch, role):
    runtime, args, accelerator, state, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    runtime.begin_epoch(0, 0)
    runtime.save_state(args, accelerator, 1)
    previous = anchor_fixture(runtime)
    resumed, new_args, new_accel, new_state, _ = make_runtime(tmp_path, monkeypatch,
        contract=runtime.contract, binding={**BINDING, 'run_id': '2' * 32}, previous=previous)
    resumed.before_load([], new_args.resume)
    new_state[role] = 'b' * 64
    with pytest.raises(ValueError, match='restored_state'): resumed.after_load(new_accel, None, None, None)
    with pytest.raises(ValueError, match='fetch_before'): resumed.begin_epoch(0, 2)


@pytest.mark.parametrize('fault', ('foreign', 'schedule', 'anchor', 'journal', 'complete'))
def test_preload_mismatch_never_reads_optimizer_payload(tmp_path, monkeypatch, fault):
    runtime, args, accelerator, state, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    runtime.begin_epoch(0, 0)
    runtime.save_state(args, accelerator, 1)
    if fault == 'complete':
        runtime.save_state(args, accelerator, 2)
        runtime.begin_epoch(1, 0)
        runtime.save_state(args, accelerator, 3)
    previous = anchor_fixture(runtime)
    if fault == 'complete': previous['sequence'] = 2
    resumed, new_args, new_accel, _, _ = make_runtime(tmp_path, monkeypatch,
        contract=runtime.contract, binding={**BINDING, 'run_id': '2' * 32}, previous=previous) if fault != 'complete' else (None, None, None, None, None)
    monkeypatch.setattr(checkpoint, '_snapshot', lambda *a, **k: pytest.fail('Payload accessed before compatibility'))
    if fault == 'complete':
        with pytest.raises(ValueError): execution.anchored_checkpoint(**previous, contract=runtime.contract)
        return
    if fault == 'schedule': new_args.seed += 1
    if fault == 'anchor': (runtime.work.parent / 'checkpoint-anchor.json').write_bytes(b'{}')
    if fault == 'journal': (runtime.journal.folder / '0000.json').write_bytes(b'{}')
    with pytest.raises(ValueError): resumed.before_load([], tmp_path / 'foreign' if fault == 'foreign' else new_args.resume)


@pytest.mark.parametrize('fault', ('save_raises', 'save_mutates', 'companion_write', 'journal_write', 'not_synced', 'duplicate', 'existing_folder'))
def test_save_failures_preserve_state_without_publishing_a_new_tip(tmp_path, monkeypatch, fault):
    runtime, args, accelerator, state, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    runtime.begin_epoch(0, 0)
    tip = runtime.tip
    if fault == 'not_synced': accelerator.sync_gradients = False
    elif fault == 'existing_folder': (runtime.work / 'training-step00000001-state').mkdir()
    elif fault == 'duplicate':
        runtime.save_state(args, accelerator, 1); tip = runtime.tip
    elif fault == 'save_raises':
        def fail(folder):
            (Path(folder) / 'model.safetensors').write_bytes(b'partial state')
            raise RuntimeError('generated writer failure')
        accelerator.save_state = fail
    elif fault == 'save_mutates':
        original = accelerator.save_state
        def mutate(folder): original(folder); state['python_rng'] = 'c' * 64
        accelerator.save_state = mutate
    elif fault == 'companion_write':
        monkeypatch.setattr(continuation, '_write_new', lambda *a, **k: (_ for _ in ()).throw(OSError('full disk')))
    else:
        monkeypatch.setattr(execution, '_write_new', lambda *a, **k: (_ for _ in ()).throw(OSError('full disk')))
    with pytest.raises((ValueError, RuntimeError, OSError)): runtime.save_state(args, accelerator, 1)
    assert runtime.tip == tip


@pytest.mark.parametrize('mode', ('FSDP', 'DEEPSPEED', 'MULTI_GPU'))
def test_distributed_even_one_process_is_held(tmp_path, monkeypatch, mode):
    runtime, args, accelerator, _, _ = make_runtime(tmp_path, monkeypatch)
    accelerator.distributed_type = mode
    with pytest.raises(ValueError, match='accelerator_changed'): runtime.after_load(accelerator, None, None, None)


def test_earlier_anchor_survives_unpublished_later_tail(tmp_path, monkeypatch):
    runtime, args, accelerator, _, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    runtime.begin_epoch(0, 0)
    runtime.save_state(args, accelerator, 1)
    previous = anchor_fixture(runtime)
    (runtime.journal.folder / '0001.json').write_bytes(b'{')
    checked = execution.anchored_checkpoint(**previous, contract=runtime.contract)
    assert checked['step'] == 1
    with pytest.raises(ValueError): execution.anchored_checkpoint(**{**previous, 'sequence': 1}, contract=runtime.contract)


def test_environment_must_precede_torch_and_policy_precedes_cuda(monkeypatch):
    monkeypatch.setitem(hooks.sys.modules, 'torch', object())
    with pytest.raises(ValueError, match='imported_early'): hooks.prepare_environment()
    torch = fake_torch(); torch.cuda.is_initialized = lambda: True
    monkeypatch.setenv('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    with pytest.raises(ValueError, match='initialized_early'): hooks.configure_torch(torch)


@pytest.mark.parametrize('resuming', (False, True))
@pytest.mark.parametrize('cursor', ((0, 1), (1, 0), (2, 0), (True, 0)))
def test_wrong_first_cursor_stops_before_dataset_mutation(tmp_path, monkeypatch, resuming, cursor):
    runtime, args, accelerator, _, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    if resuming:
        runtime.begin_epoch(0, 0); runtime.save_state(args, accelerator, 1)
        previous = anchor_fixture(runtime)
        runtime, args, accelerator, _, _ = make_runtime(tmp_path, monkeypatch,
            contract=runtime.contract, binding={**BINDING, 'run_id': '2' * 32}, previous=previous)
        runtime.before_load([], args.resume); runtime.after_load(accelerator, None, None, None)
    runtime.dataset.set_current_epoch = lambda epoch: pytest.fail('Wrong cursor touched dataset')
    with pytest.raises(ValueError, match='epoch_cursor'): runtime.begin_epoch(*cursor)


def test_epoch_repetition_save_epoch_and_disabled_state_saving_hold(tmp_path, monkeypatch):
    runtime, args, accelerator, _, _ = make_runtime(tmp_path, monkeypatch)
    runtime.after_load(accelerator, None, None, None)
    with pytest.raises(ValueError, match='save_epoch'): runtime.save_state(args, accelerator, 1)
    runtime.begin_epoch(0, 0)
    with pytest.raises(ValueError, match='epoch_cursor'): runtime.begin_epoch(0, 0)
    args.save_state = False
    with pytest.raises(ValueError, match='saving_disabled'): runtime.save_state(args, accelerator, 1)
    args.save_state = True
    del args.seed
    with pytest.raises(ValueError, match='arguments_missing'): runtime.save_state(args, accelerator, 1)


@pytest.mark.parametrize('left,right', (((1, 2), [1, 2]), ({1: 'a'}, {'1': 'a'}), (1, True), (1, 1.0),
    ({'type': 'list', 'items': []}, [])))
def test_raw_state_container_and_scalar_types_cannot_alias(left, right):
    torch = SimpleNamespace(is_tensor=lambda value: False, get_rng_state=lambda: [1],
        cuda=SimpleNamespace(is_available=lambda: False))
    np = SimpleNamespace(ndarray=type('Array', (), {}), random=SimpleNamespace(get_state=lambda: [2]))
    model = SimpleNamespace(named_parameters=lambda: [], state_dict=lambda: {})
    optimizer = SimpleNamespace(param_groups=[], state_dict=lambda: {})
    accelerator = SimpleNamespace(unwrap_model=lambda value: value, step=0)
    def hashed(value):
        scheduler = SimpleNamespace(state_dict=lambda: value)
        return hooks.snapshot(accelerator, model, optimizer, scheduler, torch, np)['scheduler']
    assert hashed(left) != hashed(right)


@pytest.mark.parametrize('field,value', (('execution_ready', True), ('selected_recipe_resume_verified', True),
    ('generated_sdxl_hooks_verified', True), ('load_calls', True), ('contract_sha256', '0' * 64),
    ('binding', {}), ('denials', ['read']), ('batches', []), ('fetches', []), ('saves', [])))
def test_controller_rejects_inflated_or_unbound_reports_before_checkpoint_reads(tmp_path, monkeypatch, field, value):
    from tools import qualify_training_hooks as control
    contract = fixture_contract(tmp_path)
    plan = SimpleNamespace(run_id=BINDING['run_id'], fingerprint=BINDING['process_sha256'],
        preview_fingerprint=BINDING['preview_sha256'], validate=lambda: None)
    checked = {'status': 'generated_cpu_hooks_passed', 'scope': 'generated-cpu-hook-control',
        'execution_ready': False, 'selected_recipe_resume_verified': False, 'generated_sdxl_hooks_verified': False,
        'binding': BINDING, 'batches': [{}] * 6, 'fetches': [{}] * 7, 'saves': [{}] * 3,
        'final_state': {role: 'a' * 64 for role in execution.STATE_ROLES}, 'journal_tip': 'b' * 64,
        'load_calls': 0, 'contract_sha256': execution.digest(contract), 'denials': []}
    checked[field] = value
    monkeypatch.setattr(execution, 'CheckpointJournal', lambda *a, **k: pytest.fail('Unbound report touched checkpoint'))
    with pytest.raises(ValueError, match='worker_report'): control.check_worker(checked, plan, contract, 0)


@pytest.mark.parametrize('fault', ('request', 'nonce', 'phase', 'process', 'extra', 'valid'))
def test_cancel_receipts_bind_two_exact_launch_requests(tmp_path, fault):
    from tools import qualify_training_hooks as control
    plan = SimpleNamespace(destination=tmp_path, fingerprint='a' * 64, inputs=(), inventories=())
    for index, phase in enumerate(('before-create', 'before-resume')):
        nonce = str(index + 1) * 32
        request = {'schema_version': 1, 'nonce': nonce, 'phase': phase,
            'process_fingerprint': plan.fingerprint, 'inputs': [], 'inventories': []}
        value = {'schema_version': 1, 'nonce': nonce, 'phase': phase,
            'process_fingerprint': plan.fingerprint, 'request_sha256': execution.digest(request), 'status': 'verified'}
        if index:
            if fault == 'request': value['request_sha256'] = 'b' * 64
            if fault == 'nonce': value['nonce'] = '1' * 32
            if fault == 'phase': value['phase'] = 'after-exit'
            if fault == 'process': value['process_fingerprint'] = 'c' * 64
            if fault == 'extra': value['unknown'] = True
        (tmp_path / ('verification-' + phase + '.json')).write_bytes(_bytes(value))
    if fault == 'valid': assert len(control.cancelled_receipts(plan)) == 2
    else:
        with pytest.raises(ValueError, match='cancel_receipts'): control.cancelled_receipts(plan)


def test_cancel_waits_for_complete_post_save_signal_and_matching_journal(tmp_path):
    from tools import qualify_training_hooks as control
    (tmp_path / 'work').mkdir(); (tmp_path / 'checkpoint-events').mkdir()
    entry = tmp_path / 'checkpoint-events/0000.json'
    ready = tmp_path / 'work/cancel-ready.json'
    assert not control.cancellation_ready(tmp_path)
    entry.write_bytes(b'finished generated entry')
    assert not control.cancellation_ready(tmp_path)
    ready.write_bytes(b'{')
    assert not control.cancellation_ready(tmp_path)
    ready.write_bytes(_bytes({'step': 1, 'journal_tip': hooks.hashlib.sha256(entry.read_bytes()).hexdigest()}))
    assert control.cancellation_ready(tmp_path)
    entry.write_bytes(b'partial or replaced')
    assert not control.cancellation_ready(tmp_path)


@pytest.mark.parametrize('changed', (False, True))
def test_final_inspection_uses_nonpreparing_contract_and_rejects_drift(tmp_path, changed):
    from tools import qualify_training_hooks as control
    options = SimpleNamespace(source='explicit-public-source', environment='explicit-environment',
        profile='kohya-uv-45088f04', python_base='only-for-initial-preparation')
    expected, jobs, receipt = object(), object(), {'generated-reinspection': True}
    calls = []
    def preflight(source, environment, root, passed_jobs, *, profile):
        calls.append((source, environment, root, passed_jobs, profile))
        return (object() if changed else expected), None, None, receipt
    service = SimpleNamespace(preflight=preflight)
    if changed:
        with pytest.raises(ValueError, match='runtime_changed'):
            control.final_inspection(service, options, tmp_path, jobs, expected)
    else:
        assert control.final_inspection(service, options, tmp_path, jobs, expected) == receipt
    assert calls == [(options.source, options.environment, tmp_path, jobs, options.profile)]
