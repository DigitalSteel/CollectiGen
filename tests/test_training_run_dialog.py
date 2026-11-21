"""Opt-in synthetic local-run UI checks; no trainer, model, or image reads."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from threading import Event, get_ident
import time

import pytest
from PySide6.QtWidgets import QWidget

from core.background_jobs import BackgroundJobManager
from core.training_execution import TrainingExecutionOutcome
from core.training_process import ProcessInput, TrainingProcessPlan, TrainingProcessResult, _bytes
from core.training_result import VerifiedTrainingResult
from qt_app.training_run_dialog import TrainingRunDialog
from core.training_metrics import TrainingMetric, TrainingMetricsSnapshot
from core.training_trial import TrainingTrialLimits, TrainingTrialReceipt, retain_intent
from core.training_resource_guidance import TrialMemoryObservation
from test_training_setup_dialog import render_theme


def settle(scope, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate(): return
        time.sleep(.005)
    assert predicate(), 'Synthetic run dialog did not settle'


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


def prepared(tmp_path, *, images=10000, maximum=4):
    resources = {'base': {'id': 'sha256:' + 'b' * 64, 'path': str(tmp_path / 'selected-base.safetensors')},
        'vae': None, 'registry_revision': 'a' * 64, 'tokenizers': [{'role': 1}, {'role': 2}]}
    contract = {'resources': resources, 'package': {'path': str(tmp_path / 'selected-package'), 'fingerprint': 'd' * 64},
        'recipe': {'configuration': {'network_dim': 32, 'learning_rate': .0001, 'mixed_precision': 'bf16'}},
        'process': {'command': ['python.exe', '-I', '-S', '-B', '-X', 'utf8', 'worker.py', 'contract.json']},
        'review': {'images': {'count': images, 'roles': {'training': images}},
            'estimates': {'optimizer_steps': maximum, 'epochs': 2, 'checkpoints': maximum},
            'trainer_arguments': {'network_module': 'networks.lora', 'network_train_unet_only': True},
            'checkpoint': {'save_every_n_steps': 1, 'resume_mode': 'fresh'},
            'privacy': {'compute': 'local', 'connectivity': 'normal', 'data_transfer': 'none'},
            'sampling': {'mode': 'none'}, 'resources': deepcopy(resources)},
        'result_binding': {'output_relative_path': 'work/trained.safetensors', 'expected_final_step': maximum}}
    interpreter = str(tmp_path / 'python.exe')
    plan = TrainingProcessPlan('1' * 32, str(tmp_path), (1, 2), 'synthetic-run',
        (interpreter, '-I', '-S', '-B', '-X', 'utf8', str(tmp_path / 'worker.py'), str(tmp_path / 'contract.json')),
        (ProcessInput(interpreter, (1, 2, 10, 4, 0), 'a' * 64),), hashlib.sha256(_bytes(contract)).hexdigest())
    return plan, contract


class Service:
    def __init__(self, status='completed', *, checkpoint_count=1):
        self.status, self.checkpoint_count = status, checkpoint_count
        self.calls, self.recover_calls = [], []
        self.entered, self.release, self.cancel_seen = Event(), Event(), Event()
        self.wait = False
        self.error = ''
        self.invalid = None
        self.progress_callback = None

    def execute(self, plan, contract, fingerprint, jobs, registry, *, expected_registry, should_cancel, progress_callback):
        self.plan, self.contract, self.fingerprint = plan, contract, fingerprint
        self.calls.append((plan, fingerprint, expected_registry, get_ident()))
        self.progress_callback = progress_callback
        progress_callback({'state': 'starting', 'optimizer_step': 0, 'max_train_steps': contract['result_binding']['expected_final_step']})
        self.entered.set()
        while self.wait and not self.release.is_set():
            if should_cancel(): self.cancel_seen.set()
            time.sleep(.005)
        if self.error: raise RuntimeError(self.error)
        if self.invalid is not None: return self.invalid
        return self.outcome(plan, contract, fingerprint)

    def outcome(self, plan, contract, fingerprint, status=None):
        status = status or self.status
        process = TrainingProcessResult('held' if status == 'held' else 'exited_unverified' if status in {'completed', 'verification_required', 'registration_required'} else status,
            plan.destination, 'Synthetic process result', 0 if status in {'completed', 'verification_required', 'registration_required'} else 2,
            status not in {'held', 'stopping'}, 'e' * 64)
        resource = 'sha256:' + 'c' * 64
        verified = VerifiedTrainingResult(plan, process, _bytes(contract), 'f' * 64,
            _bytes({'output': {'resource_id': resource}})) if status in {'completed', 'registration_required'} else None
        checkpoints = []
        for sequence in range(self.checkpoint_count if status not in {'held', 'stopping'} else 0):
            step = sequence + 1
            previous = {'destination': str(plan.destination), 'binding': {'run_id': plan.run_id,
                'process_sha256': fingerprint, 'preview_sha256': plan.preview_fingerprint},
                'anchor_sha256': 'f' * 64, 'sequence': sequence, 'name': f'training-step{step:08d}-state',
                'step': step, 'epoch': 1, 'checkpoint_receipt_sha256': '8' * 64, 'continuation_receipt_sha256': '9' * 64}
            checkpoints.append({'sequence': sequence, 'step': step, 'epoch': 1, 'previous': previous})
        return TrainingExecutionOutcome(status, plan.destination, 'Synthetic ' + status + ' outcome; retained workspace is available.', process,
            resource if status == 'completed' else '', 'f' * 64, tuple(checkpoints), verified,
            'out_of_memory' if status == 'failed' else '')

    def recover(self, plan, contract, tip):
        self.recover_calls.append((plan, tip, get_ident()))
        outcome = self.outcome(plan, contract, plan.fingerprint, 'interrupted')
        return outcome.process, outcome.checkpoint_anchor_sha256, outcome.checkpoints

    def progress(self, state='running', *, revision=1, step=1):
        self.progress_callback({'schema_version': 1, 'kind': 'training_progress', 'revision': revision,
            'process_fingerprint': self.fingerprint, 'execution_contract_sha256': self.plan.preview_fingerprint,
            'state': state, 'optimizer_step': step, 'max_train_steps': self.contract['result_binding']['expected_final_step'],
            'epoch': 1, 'loss': .125, 'checkpoint_sequence': 0 if state in {'checkpoint', 'completed'} else None,
            'checkpoint_tip': 'f' * 64 if state in {'checkpoint', 'completed'} else None})


def dialog(scope, jobs, tmp_path, *, service=None, maximum=4, missing=False):
    plan, contract = prepared(tmp_path, maximum=maximum)
    service = service or Service()
    value = TrainingRunDialog(None if missing else plan, None if missing else contract, jobs, object(),
        expected_registry='a' * 64, service=service, goal_summary='Train an SDXL character LoRA from the reviewed package')
    scope.show(value, size=(940, 760))
    return value, service


def test_constructor_is_memory_only_and_never_launches(qt_test_scope, jobs, tmp_path, monkeypatch):
    plan, contract = prepared(tmp_path)
    original = TrainingProcessPlan.fingerprint.fget
    reads = []
    def fingerprint(value):
        reads.append(get_ident())
        assert get_ident() != main_thread, 'Plan hashing ran on the GUI thread'
        return original(value)
    main_thread = get_ident()
    monkeypatch.setattr(TrainingProcessPlan, 'fingerprint', property(fingerprint))
    service = Service()
    with monkeypatch.context() as context:
        context.setattr(Path, 'open', lambda *_args, **_kwargs: pytest.fail('Constructor attempted file I/O'))
        value = TrainingRunDialog(plan, contract, jobs, object(), expected_registry='a' * 64, service=service)
    qt_test_scope.show(value, size=(940, 760))
    assert not reads and not service.calls and value.start_button.isEnabled()
    assert '10,000' in value.scope.text() and len(value.findChildren(QWidget)) < 150
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert reads and all(thread != main_thread for thread in reads)
    assert service.calls[0][3] != main_thread


def test_missing_review_is_held_without_a_profile_override(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path, missing=True)
    assert value._state == 'held' and not value.start_button.isEnabled()
    value.start_button.click()
    assert not service.calls


def test_wrong_contract_never_reaches_execution(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    value.contract['recipe']['configuration']['network_dim'] = 64
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert not service.calls and value._state == 'failed'
    assert 'changed' in value.result_message.text()


def test_start_confirms_exact_snapshot_and_generation_remains_explicit(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    registered, generations, packages = [], [], []
    value.resourceRegistered.connect(registered.append)
    value.generationPlanningRequested.connect(generations.append)
    value.reviewPackageRequested.connect(packages.append)
    value.package_button.click()
    assert packages == [value.contract['package']] and not service.calls
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.calls[0][1] == value.plan.fingerprint
    assert 'Not collected for this ordinary run' in value.memory_view.text()
    assert value._state == 'completed' and registered == ['sha256:' + 'c' * 64] and not generations
    assert not value.start_button.isEnabled()
    value.generation_button.click()
    assert generations == registered


def test_explicit_measured_trial_keeps_result_actions_disabled(qt_test_scope, jobs, tmp_path):
    class TrialService(Service):
        supports_metrics = True

        def execute(self, plan, contract, fingerprint, jobs, registry, *, expected_registry,
                    should_cancel, progress_callback, metrics_callback, trial):
            del jobs, registry, should_cancel
            self.calls.append((plan, fingerprint, expected_registry, get_ident(), trial))
            progress_callback({'state': 'starting', 'optimizer_step': 0,
                               'max_train_steps': contract['result_binding']['expected_final_step']})
            process = TrainingProcessResult('cancelled', plan.destination,
                'Synthetic stopped trial', None, True, 'e' * 64)
            metrics = TrainingMetricsSnapshot(fingerprint, plan.preview_fingerprint,
                contract['result_binding']['expected_final_step'],
                (TrainingMetric(2, 'running', 1, 1, .5, 3.0, None, 0, 0, 'a' * 64),), 'b' * 64)
            metrics_callback(metrics, '')
            receipt = TrainingTrialReceipt('trial_stopped', 'step_limit', fingerprint,
                plan.preview_fingerprint, process.journal_tip, metrics.tip, 1, 1, 0,
                None, None, None, '', trial, 'c' * 64)
            checkpoints = self.outcome(plan, contract, fingerprint, 'cancelled').checkpoints
            return TrainingExecutionOutcome('trial_stopped', plan.destination,
                'Synthetic measured trial stopped; no model was registered.', process,
                checkpoint_anchor_sha256='f' * 64, checkpoints=checkpoints,
                trial=receipt, metrics=metrics,
                memory=TrialMemoryObservation('0' * 64, plan.preview_fingerprint,
                    '1' * 64, 'synthetic', 2 * 1024**3, 1, '2026-09-17T12:00:00+00:00'))

    service = TrialService()
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service, maximum=20)
    registered = []
    exports = []
    value.resourceRegistered.connect(registered.append)
    value.checkpointExportRequested.connect(exports.append)
    assert value.start_button.text() == 'Start Local Training'
    value.trial_toggle.setChecked(True)
    assert value.trial_steps.value() == 10 and value.trial_seconds.value() == 300
    assert value.start_button.text() == 'Start Measured Trial'
    assert not value.start_button.isEnabled()
    assert value.grab().save(str(tmp_path / 'trial-review.png'))
    value.trial_confirm.setChecked(True)
    assert value.start_button.isEnabled()
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'trial_stopped' and service.calls[0][4].max_optimizer_steps == 10
    assert not registered and not value.resume_button.isEnabled()
    assert value.checkpoint_picker.isEnabled() and value.export_checkpoint_button.isEnabled()
    selected = value.checkpoint_picker.currentData()
    value.export_checkpoint_button.click()
    assert exports == [selected] and selected['step'] == 1
    assert not value.verify_button.isEnabled() and not value.register_button.isEnabled()
    assert not value.generation_button.isVisible() and not value.start_button.isVisible()
    assert '1 observed records' in value.metrics_view.status.text()
    assert 'Unknown' in value.memory_view.text()
    assert 'No memory-fit conclusion' in value.memory_view.text()
    assert value.grab().save(str(tmp_path / 'trial-result.png'))


def test_retained_trial_recovery_never_promotes_normal_result(qt_test_scope, jobs, tmp_path):
    plan, contract = prepared(tmp_path, maximum=20)
    limits = TrainingTrialLimits(3, 60)
    retain_intent(plan, contract, limits)

    class RetainedTrialService:
        supports_metrics = True

        def __init__(self): self.calls = []

        def recover(self, selected, contract_value, tip):
            self.calls.append('recover')
            assert selected is plan and tip == 'e' * 64
            process = TrainingProcessResult('cancelled', plan.destination,
                'Synthetic stopped trial', None, True, tip)
            return process, 'f' * 64, ()

        def metrics(self, selected, contract_value):
            self.calls.append('metrics')
            return None

        def finish(self, selected, contract_value, process, registry, *, expected_registry,
                   trial, metrics):
            self.calls.append('finish_trial')
            assert trial == limits and metrics is None
            receipt = TrainingTrialReceipt('trial_cancelled', 'user_cancel', plan.fingerprint,
                plan.preview_fingerprint, process.journal_tip, '', 0, 0, 0,
                None, None, None, '', limits, 'a' * 64)
            return TrainingExecutionOutcome('trial_cancelled', plan.destination,
                'Retained trial was cancelled; no model registered.', process, trial=receipt)

    service = RetainedTrialService()
    value = TrainingRunDialog(plan, contract, jobs, object(), expected_registry='a' * 64,
                              service=service, retained=True, retained_tip='e' * 64)
    qt_test_scope.show(value, size=(940, 760))
    assert value._state == 'recovery_required'
    value.recover_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.calls == ['recover', 'metrics', 'finish_trial']
    assert value._state == 'trial_cancelled' and value._trial_limits == limits
    assert not value.resume_button.isEnabled() and not value.verify_button.isEnabled()
    assert not value.register_button.isEnabled() and not value.generation_button.isVisible()


def test_cancel_and_close_retain_owner_until_process_death(qt_test_scope, jobs, tmp_path):
    service = Service('cancelled'); service.wait = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    value.start_button.click()
    settle(qt_test_scope, service.entered.is_set)
    task = value._task
    value.close()
    settle(qt_test_scope, service.cancel_seen.is_set)
    assert value.isVisible() and value._task is task and value._state == 'cancelling'
    assert not task._cancelled and task._observer
    service.release.set()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'cancelled' and not value.isVisible()


def test_stopping_outcome_requires_explicit_recovery_before_close(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path, service=Service('stopping'))
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'stopping' and value.recover_button.isEnabled()
    value.close()
    assert value.isVisible()
    value.recover_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.recover_calls and service.recover_calls[0][2] != get_ident()
    assert value._state == 'interrupted' and not value.isVisible()


def test_busy_gpu_hold_allows_explicit_retry_and_close(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path, service=Service('held'))
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'held' and value.start_button.isEnabled() and not value._observed_running
    assert len(service.calls) == 1
    service.status = 'cancelled'
    value.start_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(service.calls) == 2 and value._state == 'cancelled'
    value.close(); assert not value.isVisible()


def test_wrapper_cancellation_does_not_discard_the_stopped_outcome(qt_test_scope, jobs, tmp_path):
    service = Service('cancelled'); service.wait = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    value.start_button.click()
    settle(qt_test_scope, service.entered.is_set)
    task = value._task
    jobs.cancel(task.job_id)
    settle(qt_test_scope, service.cancel_seen.is_set)
    assert value._cancel_event.is_set()
    service.release.set()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'cancelled' and value._outcome.process.tree_stopped
    assert not task._cancelled


def test_exception_before_progress_keeps_recovery_ownership(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    def raises_without_progress(*_args, **_kwargs):
        raise RuntimeError('Synthetic failure before the first observation')
    service.execute = raises_without_progress
    value.start_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'stopping' and not value._observed_running
    value.close(); assert value.isVisible()
    value.recover_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'stopping' and value.isVisible() and not service.recover_calls
    assert 'Process death has not been confirmed' in value.result_message.text()


def test_contract_mutation_during_service_cannot_promote_result(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    original = service.outcome
    def changed(plan, contract, fingerprint, status=None):
        result = original(plan, contract, fingerprint, status)
        contract['recipe']['configuration']['network_dim'] = 64
        return result
    service.outcome = changed
    registered = []; value.resourceRegistered.connect(registered.append)
    value.start_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._state == 'stopping' and not registered


def test_progress_never_promotes_results_and_stale_events_are_ignored(qt_test_scope, jobs, tmp_path):
    service = Service('cancelled'); service.wait = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    registered = []; value.resourceRegistered.connect(registered.append)
    value.start_button.click()
    settle(qt_test_scope, service.entered.is_set)
    service.progress('running', revision=2, step=2)
    qt_test_scope.settle()
    assert value._state == 'running' and value.progress.value() == 500
    service.progress('running', revision=1, step=1)
    qt_test_scope.settle(); assert value.progress.value() == 500
    service.progress('completed', revision=3, step=4)
    qt_test_scope.settle(); assert value._state == 'verifying' and not registered
    task, token = value._task, value._serial
    service.release.set(); settle(qt_test_scope, lambda: value._task is None)
    value._on_progress(token, {'state': 'completed'})
    value._finish(task, None, 'stale error')
    assert value._state == 'cancelled' and not registered


@pytest.mark.parametrize('status,signal_name,button_name', [
    ('verification_required', 'retryVerificationRequested', 'verify_button'),
    ('registration_required', 'registerRequested', 'register_button')])
def test_result_recovery_requires_explicit_parent_review(qt_test_scope, jobs, tmp_path, status, signal_name, button_name):
    value, service = dialog(qt_test_scope, jobs, tmp_path, service=Service(status))
    requests, registered = [], []
    getattr(value, signal_name).connect(requests.append)
    value.resourceRegistered.connect(registered.append)
    value.start_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert not requests and not registered and not value.generation_button.isVisible()
    getattr(value, button_name).click()
    assert len(requests) == 1 and len(service.calls) == 1


def test_checkpoint_selection_is_bounded_and_never_auto_resumes(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path, service=Service('interrupted', checkpoint_count=1000), maximum=2000)
    requests = []; value.resumeRequested.connect(requests.append)
    value.start_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value.checkpoint_picker.count() == 1000 and '1,000' in value.checkpoint_count.text()
    assert len(value.findChildren(QWidget)) < 150 and not requests
    value.checkpoint_picker.setCurrentIndex(999)
    value.resume_button.click()
    assert len(requests) == 1 and requests[0]['sequence'] == 999 and len(service.calls) == 1
    requests[0]['step'] = 0
    assert value.checkpoint_picker.currentData()['step'] == 1000


@pytest.mark.parametrize('fault', ['wrong_type', 'wrong_destination', 'wrong_resource', 'oversized_checkpoints'])
def test_malformed_outcomes_never_register_or_enable_generation(qt_test_scope, jobs, tmp_path, fault):
    from dataclasses import replace
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    original = service.outcome
    def bad(plan, contract, fingerprint, status=None):
        result = original(plan, contract, fingerprint, status)
        if fault == 'wrong_type': return {'status': 'completed'}
        if fault == 'wrong_destination': return replace(result, destination=tmp_path / 'different-run')
        if fault == 'wrong_resource': return replace(result, resource_id='sha256:' + '6' * 64)
        return replace(result, checkpoints=result.checkpoints * 1001)
    service.outcome = bad
    registered = []; value.resourceRegistered.connect(registered.append)
    value.start_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert not registered and not value.generation_button.isVisible() and value._state == 'stopping'


@pytest.mark.parametrize('state', ['review', 'running', 'cancelling', 'held', 'stopping', 'failed', 'registration_required', 'completed'])
def test_supported_run_states_render_at_1080p(qt_test_scope, jobs, tmp_path, render_theme, state):
    service = Service(state if state not in {'review', 'running', 'cancelling'} else 'cancelled')
    service.wait = state in {'running', 'cancelling'}
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    if state != 'review':
        value.start_button.click()
        if service.wait:
            settle(qt_test_scope, service.entered.is_set)
            service.progress('running', revision=1, step=2)
            qt_test_scope.settle()
            if state == 'cancelling': value.cancel_button.click()
        else: settle(qt_test_scope, lambda: value._task is None)
    image = value.grab()
    assert not image.isNull() and image.width() <= 1920 and image.height() <= 1080
    assert value.start_button.isVisibleTo(value) is (state not in {'registration_required', 'completed'})
    assert value.start_button.width() >= value.start_button.fontMetrics().horizontalAdvance(value.start_button.text()) + 10
    assert image.save(str(tmp_path / (state + '.png')))
    if service.wait:
        service.release.set(); settle(qt_test_scope, lambda: value._task is None)
