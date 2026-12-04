"""Synthetic regression checks for the generated SDXL continuation hooks."""
from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from core import training_checkpoint as checkpoint
from core import training_continuation_execution as execution
from core import training_continuation_hooks as hooks
from core import training_sdxl_hook_experiment as sdxl
from core.training_process import _bytes
from test_training_checkpoint import BINDING
from test_training_continuation_hooks import Dataset, fake_torch, fixture_contract
from tools import qualify_training_hooks as control


def _hash(number):
    return f'{number:064x}'


def _state(step):
    value = {role: _hash(100 + index) for index, role in enumerate(sorted(execution.STATE_ROLES))}
    value.update(model=_hash(step + 1), optimizer=_hash(step + 11), optimizer_binding=_hash(30))
    return value


def _gpu_contract(tmp_path):
    original = fixture_contract(tmp_path)
    settings = deepcopy(original['settings'])
    settings.update(learning_rate=.0001, mixed_precision='bf16')
    return execution.resolved_contract(original['prerequisite'], settings, 4,
        sdxl.dataset_identity(), original['prepared_source'])


def _journal_rows(start):
    rows = []
    for sequence, step in enumerate(range(start + 1, 4)):
        rows.append({'sequence': sequence, 'name': f'training-step{step:08d}-state',
            'step': step, 'epoch': math.ceil(step / 2),
            'proof': {'checkpoint_receipt_sha256': _hash(200 + step),
                'continuation_receipt_sha256': _hash(210 + step)},
            'state': _state(step)})
    return rows


def _report(contract, start=0):
    rows = _journal_rows(start)
    batches = []
    for index in range(start * 2, 6):
        batches.append({'example': index % 4, 'epoch': index // 4, 'before': _state(index // 2),
            'loss': 1.0 + index, 'noise': _hash(300 + index), 'latents': _hash(310 + index),
            'accumulator_step': (index + 1) % 4,
            'gradients': {'values': _hash(320 + index), 'layout': _hash(330),
                'sync': bool(index % 2), 'present': 1444},
            'update_gradients': {'values': _hash(340 + index), 'layout': _hash(330),
                'sync': bool(index % 2), 'present': 1444}})
    fetches = [{'epoch': index // 4, 'index': index % 4, 'example': index % 4}
        for index in range(start * 2, 7)]
    saves = [{key: row[key] for key in ('name', 'step', 'epoch', 'proof')} |
        {'journal_tip': execution.digest(row)} for row in rows]
    return {'status': 'generated_sdxl_hooks_passed', 'scope': 'generated-sdxl-hook-control',
        'execution_ready': False, 'selected_recipe_resume_verified': False,
        'generated_sdxl_hooks_verified': False, 'binding': deepcopy(BINDING),
        'batches': batches, 'fetches': fetches, 'saves': saves,
        'final_state': _state(3), 'journal_tip': execution.digest(rows[-1]),
        'load_calls': int(start > 0), 'contract_sha256': execution.digest(contract), 'denials': [],
        'weights': [{'step': step, 'hash': _hash(400 + offset)}
            for offset, step in enumerate((*range(start + 1, 4), 3))],
        'base_hashes': {role: _hash(500 + index)
            for index, role in enumerate(('unet', 'encoder_1', 'encoder_2', 'vae'))},
        'device': {'index': 0, 'capability': [12, 0], 'total_bytes': 16 * 1024**3,
            'free_before_bytes': 10 * 1024**3, 'peak_allocated_bytes': 8 * 1024**3},
        'saved_states': [_state(step) for step in range(start + 1, 4)]}


def _plan():
    return SimpleNamespace(run_id=BINDING['run_id'], fingerprint=BINDING['process_sha256'],
        preview_fingerprint=BINDING['preview_sha256'], validate=lambda: None,
        destination=Path('generated-destination'))


def _stub_checkpoint_reads(monkeypatch, rows):
    class Journal:
        def __init__(self, *args, **kwargs): pass
        def read(self, sequence, tip):
            assert sequence == len(rows) - 1
            assert tip == execution.digest(rows[-1])
            return deepcopy(rows)
    monkeypatch.setattr(execution, 'CheckpointJournal', Journal)
    monkeypatch.setattr(control.continuation, 'inspect_checkpoint', lambda *args, **kwargs: None)


def test_gpu_worker_schema_binds_journal_states_and_proofs(tmp_path, monkeypatch):
    contract = _gpu_contract(tmp_path)
    rows = _journal_rows(0)
    checked = _report(contract)
    _stub_checkpoint_reads(monkeypatch, rows)
    control.check_worker(checked, _plan(), contract, 0, mode='sdxl')


@pytest.mark.parametrize('fault', ('overstated', 'extra', 'missing_saved_state', 'load_count',
    'save_proof', 'saved_state'))
def test_gpu_worker_rejects_unbound_or_malformed_evidence(tmp_path, monkeypatch, fault):
    contract = _gpu_contract(tmp_path)
    rows = _journal_rows(0)
    checked = _report(contract)
    if fault == 'overstated': checked['generated_sdxl_hooks_verified'] = True
    elif fault == 'extra': checked['unknown'] = None
    elif fault == 'missing_saved_state': checked['saved_states'].pop()
    elif fault == 'load_count': checked['load_calls'] = True
    elif fault == 'save_proof': checked['saves'][0]['proof']['receipt_sha256'] = _hash(999)
    else: checked['saved_states'][0]['torch_rng'] = _hash(999)
    _stub_checkpoint_reads(monkeypatch, rows)
    with pytest.raises(ValueError):
        control.check_worker(checked, _plan(), contract, 0, mode='sdxl')


def _matching_resume(reference, contract, start):
    resumed = _report(contract, start)
    resumed['batches'] = deepcopy(reference['batches'][start * 2:])
    resumed['fetches'] = deepcopy(reference['fetches'][start * 2:])
    resumed['final_state'] = deepcopy(reference['final_state'])
    resumed['saved_states'] = deepcopy(reference['saved_states'][start:])
    resumed['weights'] = [deepcopy(row) for row in reference['weights'] if row['step'] > start]
    resumed['base_hashes'] = deepcopy(reference['base_hashes'])
    return resumed


@pytest.mark.parametrize('start', (1, 2))
def test_gpu_compare_requires_exact_suffix_but_not_process_specific_proofs(tmp_path, start):
    contract = _gpu_contract(tmp_path)
    reference = _report(contract)
    resumed = _matching_resume(reference, contract, start)
    resumed['saves'][0]['proof'] = {'checkpoint_receipt_sha256': _hash(901),
        'continuation_receipt_sha256': _hash(902)}
    resumed['saves'][0]['journal_tip'] = _hash(903)
    control.compare(reference, resumed, start, mode='sdxl')


@pytest.mark.parametrize('role', sorted(execution.STATE_ROLES))
@pytest.mark.parametrize('location', ('batch', 'saved', 'final'))
def test_gpu_compare_checks_every_state_role(tmp_path, role, location):
    contract = _gpu_contract(tmp_path)
    reference = _report(contract)
    resumed = _matching_resume(reference, contract, 1)
    target = {'batch': resumed['batches'][0]['before'],
        'saved': resumed['saved_states'][0], 'final': resumed['final_state']}[location]
    target[role] = _hash(999)
    with pytest.raises(ValueError, match='sdxl_comparison_changed'):
        control.compare(reference, resumed, 1, mode='sdxl')


@pytest.mark.parametrize('fault', ('batch', 'fetch_drop', 'fetch_order', 'weights', 'base'))
def test_gpu_compare_checks_compute_fetch_weight_and_base_evidence(tmp_path, fault):
    contract = _gpu_contract(tmp_path)
    reference = _report(contract)
    resumed = _matching_resume(reference, contract, 1)
    if fault == 'batch': resumed['batches'][0]['noise'] = _hash(999)
    elif fault == 'fetch_drop': resumed['fetches'].pop()
    elif fault == 'fetch_order': resumed['fetches'][0], resumed['fetches'][1] = resumed['fetches'][1], resumed['fetches'][0]
    elif fault == 'weights': resumed['weights'][0]['hash'] = _hash(999)
    else: resumed['base_hashes']['unet'] = _hash(999)
    with pytest.raises(ValueError, match='sdxl_comparison_changed'):
        control.compare(reference, resumed, 1, mode='sdxl')


@pytest.mark.parametrize('fault', ('no_model_update', 'no_optimizer_update', 'gradient_hash',
    'gradient_count', 'gradient_sync', 'loss', 'device_index', 'device_capacity'))
def test_sdxl_evidence_rejects_noop_invalid_gradients_losses_and_device(tmp_path, fault):
    contract = _gpu_contract(tmp_path)
    value = _report(contract)
    rows = _journal_rows(0)
    if fault == 'no_model_update':
        value['saved_states'][0]['model'] = value['batches'][0]['before']['model']
        rows[0]['state']['model'] = value['saved_states'][0]['model']
    elif fault == 'no_optimizer_update':
        value['saved_states'][0]['optimizer'] = value['batches'][0]['before']['optimizer']
        rows[0]['state']['optimizer'] = value['saved_states'][0]['optimizer']
    elif fault == 'gradient_hash': value['batches'][0]['gradients']['values'] = 'bad'
    elif fault == 'gradient_count': value['batches'][0]['gradients']['present'] = 0
    elif fault == 'gradient_sync': value['batches'][0]['gradients']['sync'] = True
    elif fault == 'loss': value['batches'][0]['loss'] = 0.0
    elif fault == 'device_index': value['device']['index'] = 1
    else: value['device']['free_before_bytes'] = 4 * 1024**3
    with pytest.raises(ValueError, match='continuation_sdxl_evidence_changed'):
        control.check_sdxl(value, rows, 0)


def test_sdxl_observer_calls_real_hook_first_and_retains_real_save_proof(tmp_path, monkeypatch):
    contract = _gpu_contract(tmp_path)
    binding = deepcopy(BINDING)
    work = tmp_path / binding['run_id'] / 'work'
    work.mkdir(parents=True)
    torch = fake_torch()
    monkeypatch.setenv('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    runtime = sdxl.Runtime(work, binding, contract, torch, None)
    args = SimpleNamespace(**deepcopy(contract['settings']), save_state=True,
        resume=None, resume_from_huggingface=False)
    load_hooks, calls = [], []
    accelerator = SimpleNamespace(num_processes=1, distributed_type='NO', mixed_precision='bf16',
        gradient_accumulation_steps=2, sync_gradients=True, step=0,
        register_load_state_pre_hook=load_hooks.append,
        backward=lambda *a, **k: calls.append('backward'))
    optimizer = SimpleNamespace(step=lambda *a, **k: calls.append('step'))
    state = _state(0)
    monkeypatch.setattr(hooks, 'snapshot', lambda *args, **kwargs: deepcopy(state))
    ready_seen = []
    runtime.models['unet'] = SimpleNamespace(state_dict=lambda: {'generated': True})
    monkeypatch.setattr(sdxl, 'state_hash', lambda *args: ready_seen.append(runtime.ready) or _hash(700))
    monkeypatch.setattr(sdxl, 'gradient_state', lambda *args: {
        'values': _hash(701), 'layout': _hash(702), 'sync': accelerator.sync_gradients, 'present': 1444})
    runtime.dataloader(torch, args, accelerator, Dataset(), batch_size=1,
        shuffle=True, num_workers=0, persistent_workers=False)
    runtime.after_load(accelerator, object(), optimizer, object())
    assert runtime.ready and ready_seen == [True]
    runtime.batches.append({})
    accelerator.backward(None)
    optimizer.step()
    assert calls == ['backward', 'step']
    assert set(runtime.batches[-1]) == {'gradients', 'update_gradients'}

    runtime.begin_epoch(0, 0)
    def save(folder):
        for name in checkpoint.FILES:
            (Path(folder) / name).write_bytes(b'generated opaque state')
        (Path(folder) / 'train_state.json').write_bytes(_bytes({'current_epoch': 1, 'current_step': 1}))
    accelerator.save_state = save
    saved = runtime.save_state(args, accelerator, 1)
    rows = runtime.journal.read(0, runtime.tip)
    assert runtime.saves == [saved]
    assert set(saved['proof']) == {'checkpoint_receipt_sha256', 'continuation_receipt_sha256'}
    assert saved['proof'] == rows[0]['proof']
    assert rows[0]['state'] == state
    assert saved['journal_tip'] == execution.digest(rows[0])


def test_generated_worker_rejects_modes_and_fixture_scope_before_runtime(monkeypatch):
    from tools import training_continuation_worker as worker
    code = str(Path(sdxl.__file__).parent)
    with pytest.raises(ValueError, match='continuation_generated_mode_invalid'):
        worker.run({'code': code, 'mode': 'selected-recipe'})
    settings = {**deepcopy(execution.FIXED), 'network_dim': 32, 'network_alpha': 16.0,
        'learning_rate': .001, 'mixed_precision': 'no', 'gradient_checkpointing': True,
        'max_train_steps': 3, 'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    request = {'code': code, 'mode': 'cpu', 'contract': {'settings': settings,
        'epoch_batches': 4, 'dataset_order_sha256': execution.digest(['generated-order', 0, 1, 2, 3])},
        'fault': 'selected-data'}
    with pytest.raises(ValueError, match='continuation_generated_fixture_changed'):
        worker.run(request)


def test_trainer_appended_parent_stays_inside_guarded_code_inventory(tmp_path):
    """Reproduce namespace scanning without broadening the worker read roots."""
    workspace = tmp_path / 'workspace'
    code = workspace / 'frozen-code'
    namespace = code / 'networks'
    namespace.mkdir(parents=True)
    (namespace / 'lora.py').write_text('VALUE = "generated"\n', encoding='utf-8')
    patch = (b'import importlib, os, sys\n'
        b'sys.path.append(os.path.dirname(__file__))\n'
        b'importlib.import_module("networks.lora")\n')
    outside = tmp_path / 'outside'
    outside_namespace = outside / 'networks'
    outside_namespace.mkdir(parents=True)
    (outside_namespace / 'lora.py').write_text('VALUE = "generated"\n', encoding='utf-8')
    outside_patch = outside / 'patched_train_network.py'
    outside_patch.write_bytes(patch)
    staged_patch = control.stage_patch(code, patch)
    assert staged_patch.parent == code
    bad_workspace = tmp_path / 'bad-workspace'
    bad_code = bad_workspace / 'frozen-code'
    bad_code.mkdir(parents=True)

    script = r'''
import json
from pathlib import Path
import runpy
import sys
probe = runpy.run_path(sys.argv[1])
workspace, code, patch = map(Path, sys.argv[2:5])
sys.path[:] = [str(code)]
guard = probe['install_guard'](workspace, (code,), read_files=(patch,),
    profile='local-processing-v1')
try:
    runpy.run_path(patch)
    status, reason = 'imported', None
except BaseException as exc:
    status, reason = type(exc).__name__, str(exc)
print(json.dumps({'status': status, 'reason': reason, 'denials': sorted(guard)}))
'''
    probe = Path(__file__).parents[1] / 'tools' / 'training_runtime_probe.py'
    def isolated(guarded_workspace, guarded_code, path):
        completed = subprocess.run((sys.executable, '-I', '-S', '-B', '-X', 'utf8', '-c', script,
            str(probe), str(guarded_workspace), str(guarded_code), str(path)), check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8')
        return json.loads(completed.stdout)

    denied = isolated(bad_workspace, bad_code, outside_patch)
    # Importlib treats the guard's PermissionError as an unavailable namespace
    # candidate, but the guard retains the causal denial for the controller.
    assert denied['status'] != 'imported'
    assert denied['denials'] == ['external_directory_denied']
    assert isolated(workspace, code, staged_patch) == {'status': 'imported', 'reason': None, 'denials': []}
