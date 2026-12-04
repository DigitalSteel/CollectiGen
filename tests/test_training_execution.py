from dataclasses import replace
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution as execution
from core.training_process import TrainingProcessPlan, ProcessInput, _bytes, _directory
from core.training_trial import TrainingTrialLimits


def plan(tmp_path, contract=None):
    contract = contract or {'generated': 'review'}
    executable = tmp_path / 'python.exe'
    executable.write_bytes(b'generated non executable input')
    return TrainingProcessPlan('a' * 32, str(tmp_path), _directory(tmp_path), 'run',
        (str(executable), '-I'), (ProcessInput.capture(executable),),
        hashlib.sha256(_bytes(contract)).hexdigest())


def test_private_review_restores_exact_plan_without_launch(tmp_path):
    contract = {'generated': 'review'}
    selected = plan(tmp_path, contract)
    path, digest = execution.retain_review(selected, contract)
    restored, current = execution.restore_review(path, digest)
    assert restored == selected and current == contract
    assert not selected.destination.exists()
    assert execution.retain_review(selected, contract) == (path, digest)
    value = json.loads(path.read_bytes())
    value['plan']['command'].append('changed')
    path.write_bytes(_bytes(value))
    with pytest.raises(ValueError, match='review_changed'):
        execution.restore_review(path, digest)
    with pytest.raises(ValueError, match='review_changed'):
        execution.restore_review(path, hashlib.sha256(path.read_bytes()).hexdigest())


def test_review_supports_large_bounded_contract_and_never_overwrites(tmp_path):
    contract = {'generated': 'x' * (700 * 1024)}
    selected = plan(tmp_path, contract)
    path, digest = execution.retain_review(selected, contract)
    assert execution.restore_review(path, digest)[1] == contract
    with pytest.raises(ValueError, match='size_bound'):
        execution._write_exact(tmp_path / 'oversize.json', {'value': 'x' * (4 * 1024**2)})
    assert not (tmp_path / 'oversize.json').exists()


def result_service(calls, *, verify_error=False, register_error=False):
    def anchor(*args, **kwargs):
        calls.append('anchor')
        return 'a' * 64
    def verify(*args, **kwargs):
        calls.append('verify')
        if verify_error: raise ValueError('generated invalid output')
        return 'generated verified object'
    def register(*args, **kwargs):
        calls.append('register')
        if register_error: raise ValueError('generated stale registry')
        return 'sha256:' + 'b' * 64
    return SimpleNamespace(anchor_stopped_result=anchor, verify=verify, register=register)


def setup_finish(tmp_path, monkeypatch, *, verify_error=False, register_error=False):
    selected = plan(tmp_path)
    monkeypatch.setattr(execution.continuation, 'anchor_stopped', lambda *a, **k: 'a' * 64)
    monkeypatch.setattr(execution, 'recovery_choices', lambda *a: ({'sequence': 0, 'step': 1},))
    calls = []
    service = execution.TrainingExecutionService(process=object(),
        results=result_service(calls, verify_error=verify_error, register_error=register_error))
    contract = {'continuation': {'contract': {}}}
    outcome = SimpleNamespace(tree_stopped=True, status='exited_unverified', exit_code=0, journal_tip='c' * 64)
    return service, selected, contract, outcome, calls


def test_completion_requires_verified_result_and_registry_write(tmp_path, monkeypatch):
    service, selected, contract, outcome, calls = setup_finish(tmp_path, monkeypatch)
    result = service.finish(selected, contract, outcome, object(), expected_registry='d' * 64)
    assert result.status == 'completed' and result.resource_id.startswith('sha256:')
    assert calls == ['anchor', 'verify', 'register']


def test_registration_publishes_verified_identity_to_run_index(tmp_path, monkeypatch):
    from core.training_run_index import ABSENT_REVISION, RegisteredTrainingResult, TrainingRunIndex, TrainingRunRecord

    service, selected, contract, outcome, _ = setup_finish(tmp_path, monkeypatch, register_error=True)
    index = TrainingRunIndex(tmp_path / "training-runs.json")
    index.register(TrainingRunRecord(
        selected.run_id, "execution", str(tmp_path / "review.json"), "d" * 64,
        selected.fingerprint, str(selected.destination), str(tmp_path / "registry.json"),
        "e" * 64), ABSENT_REVISION)
    service.run_index = index
    assert service.finish(selected, contract, outcome, object(), expected_registry="e" * 64).status == "registration_required"
    assert index.snapshot()[0][0].registered_result is None

    service.results.verify = lambda *args, **kwargs: SimpleNamespace(receipt_sha256="a" * 64)
    service.results.register = lambda *args, **kwargs: "sha256:" + "b" * 64
    completed = service.finish(selected, contract, outcome, object(), expected_registry="e" * 64)
    assert completed.status == "completed"
    (saved,), _ = index.snapshot()
    assert saved.registered_result == RegisteredTrainingResult(completed.resource_id, "a" * 64, outcome.journal_tip)
    assert saved.latest_journal_tip == outcome.journal_tip


def test_history_retry_only_publishes_the_original_registered_result(tmp_path, monkeypatch):
    from core import training_run_recovery as recovery
    from core.training_run_index import RegisteredTrainingResult

    service, selected, contract, process, calls = setup_finish(tmp_path, monkeypatch)
    resource_id = "sha256:" + "b" * 64
    verified = execution.VerifiedTrainingResult(
        selected, process, _bytes(contract), "a" * 64, _bytes({"output": {"resource_id": resource_id}}))
    service.results.verify = lambda *args, **kwargs: verified
    service.run_index = object()
    publications = []

    def publish(index, plan, phase, tip, *, registered_result):
        publications.append((index, plan, phase, tip, registered_result))
        return len(publications) == 2

    monkeypatch.setattr(recovery, "note_outcome", publish)
    completed = service.finish(selected, contract, process, object(), expected_registry="d" * 64)
    assert completed.status == "completed" and completed.history_retry_required
    with pytest.raises(ValueError, match="original verified"):
        service.retry_completed_history(selected, replace(completed, resource_id="sha256:" + "c" * 64))
    retried = service.retry_completed_history(selected, completed)
    assert not retried.history_retry_required and retried.resource_id == resource_id
    pin = RegisteredTrainingResult(resource_id, verified.receipt_sha256, process.journal_tip)
    assert publications == [(service.run_index, selected, "completed", process.journal_tip, pin)] * 2
    assert calls == ["anchor", "register"]


def test_busy_gpu_never_becomes_an_owned_live_process(tmp_path, monkeypatch):
    service, selected, contract, outcome, calls = setup_finish(tmp_path, monkeypatch)
    outcome.status, outcome.tree_stopped = 'held', False
    result = service.finish(selected, contract, outcome, object(), expected_registry='d' * 64)
    assert result.status == 'held' and not calls and not result.checkpoints


def test_unchanged_review_can_be_reused_after_held_gpu_without_overwrite(tmp_path):
    contract = {'generated': 'review'}
    selected = plan(tmp_path, contract)
    path, digest = execution.retain_review(selected, contract)
    state = path.stat()
    assert execution.retain_review(selected, contract) == (path, digest)
    assert path.stat().st_mtime_ns == state.st_mtime_ns
    path.write_bytes(b'changed review')
    with pytest.raises(ValueError, match='review_changed'):
        execution.retain_review(selected, contract)


@pytest.mark.parametrize('fault', ['confirmation', 'registry', 'contract'])
def test_execution_rejects_stale_authority_before_process_or_review(tmp_path, monkeypatch, fault):
    contract = {'resources': {'registry_revision': 'a' * 64}, 'result_binding': {'expected_final_step': 3}}
    selected = plan(tmp_path, contract)
    def validate(*_):
        if fault == 'contract': raise ValueError('invalid generated contract')
    monkeypatch.setattr(execution, 'validate_execution_contract', validate)
    process = SimpleNamespace(execute=lambda *a, **k: pytest.fail('Process must not launch'))
    registry = SimpleNamespace(snapshot=lambda: ({}, ('b' if fault == 'registry' else 'a') * 64))
    with pytest.raises(ValueError):
        execution.TrainingExecutionService(process=process).execute(selected, contract,
            'f' * 64 if fault == 'confirmation' else selected.fingerprint, object(), registry,
            expected_registry='a' * 64)
    assert not (tmp_path / (selected.name + '.execution-review.json')).exists()


def test_progress_consumer_failure_does_not_break_process_control(tmp_path, monkeypatch):
    contract = {'resources': {'registry_revision': 'a' * 64}, 'result_binding': {'expected_final_step': 3}}
    selected = plan(tmp_path, contract)
    monkeypatch.setattr(execution, 'validate_execution_contract', lambda *_: None)
    registry = SimpleNamespace(snapshot=lambda: ({}, 'a' * 64))
    delivered, controls = [], []
    def progress(value):
        delivered.append(value['state'])
        raise RuntimeError('synthetic view closed')
    def run(*args, **kwargs):
        controls.append(kwargs['should_cancel']())
        return SimpleNamespace(status='held', tree_stopped=False, exit_code=None)
    outcome = execution.TrainingExecutionService(process=SimpleNamespace(execute=run)).execute(
        selected, contract, selected.fingerprint, object(), registry,
        expected_registry='a' * 64, progress_callback=progress)
    assert outcome.status == 'held' and delivered == ['starting'] and controls == [False]


def test_trial_memory_sampler_never_interrupts_process_or_masks_recovery(tmp_path, monkeypatch):
    contract = {'resources': {'registry_revision': 'a' * 64},
        'result_binding': {'expected_final_step': 4}}
    selected = plan(tmp_path, contract)
    monkeypatch.setattr(execution, 'validate_execution_contract', lambda *_: None)
    registry = SimpleNamespace(snapshot=lambda: ({}, 'a' * 64))
    events = []
    class Sampler:
        def __init__(self, *_): events.append('construct')
        def start(self): events.append('start')
        def stop(self): events.append('stop'); raise OSError('synthetic telemetry failure')
    def run(*args, **kwargs):
        kwargs['invocation_observer']()
        events.append('process')
        raise RuntimeError('synthetic process failure')
    process = SimpleNamespace(reports_process_invocation=True, execute=run)
    service = execution.TrainingExecutionService(process=process,
        memory_sampler_factory=Sampler)
    with pytest.raises(RuntimeError, match='synthetic process failure'):
        service.execute(selected, contract, selected.fingerprint, object(), registry,
            expected_registry='a' * 64, trial=TrainingTrialLimits(2, 60))
    assert events == ['construct', 'start', 'process', 'stop']


@pytest.mark.parametrize('status,code,stopped', [('cancelled', None, True), ('failed', 2, True),
    ('interrupted', None, True), ('exited_unverified', 2, True), ('failed', None, False)])
def test_cancelled_crashed_or_live_process_never_registers(tmp_path, monkeypatch, status, code, stopped):
    service, selected, contract, outcome, calls = setup_finish(tmp_path, monkeypatch)
    outcome.status, outcome.exit_code, outcome.tree_stopped = status, code, stopped
    result = service.finish(selected, contract, outcome, object(), expected_registry='d' * 64)
    assert result.status != 'completed' and result.resource_id == '' and calls == []
    if stopped: assert result.checkpoints == ({'sequence': 0, 'step': 1},)
    else: assert result.status == 'stopping' and result.checkpoints == ()


def test_invalid_result_retains_recovery_without_registration(tmp_path, monkeypatch):
    service, selected, contract, outcome, calls = setup_finish(tmp_path, monkeypatch, verify_error=True)
    result = service.finish(selected, contract, outcome, object(), expected_registry='d' * 64)
    assert result.status == 'verification_required' and result.checkpoints
    assert calls == ['anchor', 'verify'] and result.verified is None


def test_registry_change_retains_verified_output_for_review(tmp_path, monkeypatch):
    service, selected, contract, outcome, calls = setup_finish(tmp_path, monkeypatch, register_error=True)
    result = service.finish(selected, contract, outcome, object(), expected_registry='d' * 64)
    assert result.status == 'registration_required' and result.verified == 'generated verified object'
    assert calls == ['anchor', 'verify', 'register'] and result.resource_id == ''


@pytest.mark.parametrize('fault', ['wrong_run', 'extra_fields', 'native_text', 'noncanonical'])
def test_failure_display_accepts_only_bound_stable_categories(tmp_path, fault):
    selected = plan(tmp_path)
    work = selected.destination / 'work'
    work.mkdir(parents=True)
    value = {'schema_version': 1, 'kind': 'sdxl_training_failure',
        'process_fingerprint': selected.fingerprint, 'execution_contract_sha256': selected.preview_fingerprint,
        'code': 'out_of_memory', 'error_type': 'OutOfMemoryError'}
    path = work / 'training-failure.json'
    path.write_bytes(_bytes(value))
    assert execution.observed_failure(selected) == 'out_of_memory'
    if fault == 'wrong_run': value['process_fingerprint'] = 'f' * 64
    elif fault == 'extra_fields': value['traceback'] = 'unexpected content'
    elif fault == 'native_text': value['code'] = 'private native message'
    path.write_bytes(_bytes(value) + (b' ' if fault == 'noncanonical' else b''))
    assert execution.observed_failure(selected) == 'runtime_failed'
