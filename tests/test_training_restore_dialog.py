"""Generated retained-run restoration; no trainer processes or user data."""
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event, get_ident
import time
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QWidget

from core import training_execution as execution
from core import training_execution_plan as execution_plan
from core import training_package as packages
from core import training_run_recovery as recovery
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_process import TrainingProcessResult
from core.training_run_index import TrainingRunIndex, TrainingRunIndexError
from qt_app import training_restore_dialog as restore_ui
from qt_app import training_run_dialog as run_ui
from qt_app.training_workflow_controller import TrainingWorkflowController
from test_model_resource_registry import training_package
from test_training_execution import plan as process_plan
from test_training_execution_setup_dialog import locations, package
from test_training_history_dialog import Index, record as history_record
from test_training_run_dialog import Service as RunService, jobs, prepared, settle


def context(tmp_path, *, kind='execution', phase='completed'):
    plan, contract = prepared(tmp_path)
    pointer = replace(history_record(tmp_path, 1, kind=kind, phase=phase),
        run_id=plan.run_id, plan_fingerprint=plan.fingerprint,
        destination=str(plan.destination),
        registry_revision=contract['resources']['registry_revision'] if kind == 'execution' else '')
    review = recovery.IndexedTrainingReview(pointer, plan, contract)
    if kind == 'readiness':
        return recovery.RestoredTrainingContext(review)
    request = {**locations(tmp_path), 'run_name': plan.name, 'checkpoint_interval': 0}
    return recovery.RestoredTrainingContext(review, package(), object(), object(), request)


class RestoreProbe:
    def __init__(self, value, *, wait=False, error=''):
        self.value, self.wait, self.error = value, wait, error
        self.calls = []
        self.entered, self.release, self.cancel_seen = Event(), Event(), Event()

    def __call__(self, index, run_id, revision, *, should_cancel, allow_process_only=False):
        self.calls.append((index, run_id, revision, get_ident()))
        self.entered.set()
        while self.wait and not self.release.is_set():
            if should_cancel(): self.cancel_seen.set()
            time.sleep(.005)
        if self.error: raise RuntimeError(self.error)
        return self.value


class RestoreIndex:
    """Small faithful phase-update seam for a selected retained record."""
    def __init__(self, record):
        self.record = record
        self.revision = 'a' * 64
        self.updates = []

    def snapshot(self):
        return (self.record,), self.revision

    def update_phase(self, run_id, phase, expected_revision, *, latest_journal_tip=None):
        assert run_id == self.record.run_id
        assert expected_revision == self.revision
        self.updates.append((run_id, phase, latest_journal_tip or ''))
        self.record = replace(self.record, phase=phase,
            latest_journal_tip=latest_journal_tip or self.record.latest_journal_tip)
        self.revision = 'b' * 64
        return self.revision


def restoring(scope, jobs, value, monkeypatch, *, probe=None):
    probe = probe or RestoreProbe(value)
    monkeypatch.setattr(restore_ui, 'restore_training_context', probe)
    dialog = restore_ui.TrainingRestoreDialog(
        RestoreIndex(value.review.record), value.review.record.run_id, 'a' * 64, jobs)
    assert not probe.calls
    scope.show(dialog, size=(660, 360))
    return dialog, probe


def test_execution_restore_runs_in_background_and_emits_only_the_checked_context(qt_test_scope, jobs, tmp_path, monkeypatch):
    value = context(tmp_path)
    probe = RestoreProbe(value, wait=True)
    dialog, probe = restoring(qt_test_scope, jobs, value, monkeypatch, probe=probe)
    restored = []
    dialog.restored.connect(restored.append)
    try:
        settle(qt_test_scope, probe.entered.is_set)
        assert dialog._task is not None and not restored
        assert probe.calls[0][1:3] == (value.review.record.run_id, 'a' * 64)
        assert probe.calls[0][3] != get_ident()
        probe.release.set()
        settle(qt_test_scope, lambda: dialog._task is None)
        assert restored == [value] and not dialog.isVisible()
    finally:
        probe.release.set()
        settle(qt_test_scope, lambda: dialog._task is None)


def test_close_during_restore_retains_task_until_completion_and_discards_delivery(qt_test_scope, jobs, tmp_path, monkeypatch):
    value = context(tmp_path)
    probe = RestoreProbe(value, wait=True)
    dialog, probe = restoring(qt_test_scope, jobs, value, monkeypatch, probe=probe)
    restored = []
    dialog.restored.connect(restored.append)
    try:
        settle(qt_test_scope, probe.entered.is_set)
        task = dialog._task
        dialog.reject()
        settle(qt_test_scope, probe.cancel_seen.is_set)
        assert dialog._task is task and dialog.isVisible() and not restored
        probe.release.set()
        settle(qt_test_scope, lambda: dialog._task is None)
        assert not restored and not dialog.isVisible()
    finally:
        probe.release.set()
        settle(qt_test_scope, lambda: dialog._task is None)


@pytest.mark.parametrize('queued', [False, True])
def test_restore_error_or_queue_failure_waits_for_original_terminal(qt_test_scope, jobs, tmp_path, monkeypatch, queued):
    value = context(tmp_path)
    probe = RestoreProbe(value, error='Generated unavailable review')
    if queued:
        def fail(_task): raise RuntimeError('Generated queue unavailable')
        monkeypatch.setattr(restore_ui.CoordinatedCallTask, 'start', fail)
    dialog, probe = restoring(qt_test_scope, jobs, value, monkeypatch, probe=probe)
    if queued:
        # A start exception alone cannot certify that admission never happened.
        # This queue stub dispatches no work; simulate its original observer's
        # terminal explicitly before expecting the owner to become dismissible.
        settle(qt_test_scope, lambda: dialog._task is not None)
        task = dialog._task
        assert dialog._restore_admission_unconfirmed and dialog.isVisible()
        task.signals.failed.emit('Generated queue unavailable; original terminal observed')
    settle(qt_test_scope, lambda: dialog._task is None)
    assert 'Generated' in dialog.message.text()
    assert not dialog.recover_button.isEnabled()
    assert bool(probe.calls) is not queued
    dialog.reject()
    assert not dialog.isVisible()


def test_controller_deduplicates_history_open_and_retained_run_without_launch(qt_test_scope, jobs, tmp_path, monkeypatch):
    value = context(tmp_path, phase='completed')
    index = Index((value.review.record,))
    probe = RestoreProbe(value, wait=True)
    monkeypatch.setattr(restore_ui, 'restore_training_context', probe)
    parent = QWidget(); qt_test_scope.show(parent)
    service = RunService()
    controller = TrainingWorkflowController(jobs, parent, run_index=index, run_service=service)
    registered = []; controller.resourceRegistered.connect(registered.append)
    history = controller.history()
    assert controller.history() is history
    settle(qt_test_scope, lambda: history._task is None)
    opened = controller._open_retained(value.review.record, index.revision)
    assert controller._open_retained(value.review.record, index.revision) is opened
    try:
        settle(qt_test_scope, probe.entered.is_set)
        assert len(probe.calls) == 1
        probe.release.set()
        settle(qt_test_scope, lambda: any(isinstance(item, run_ui.TrainingRunDialog) for item in controller.dialogs))
        run = next(item for item in controller.dialogs if isinstance(item, run_ui.TrainingRunDialog))
        assert controller._open_retained(value.review.record, index.revision) is run
        assert run._restored and run._state == 'recovery_required'
        assert not run.start_button.isEnabled() and not run.register_button.isEnabled()
        run.start_button.click(); run._start()
        assert not service.calls and not service.recover_calls and not registered
        assert run._outcome is None
        controller.request_background_shutdown()
    finally:
        probe.release.set()
        settle(qt_test_scope, lambda: not controller.has_active_background_work())


class RecoveryService(RunService):
    def __init__(self, *, status='verification_required', fault=''):
        super().__init__(status)
        self.fault = fault

    def execute(self, *_args, **_kwargs):
        pytest.fail('Opening or recovering a retained review cannot launch training')

    def recover(self, plan, contract, tip):
        self.recover_calls.append((plan, contract, tip, get_ident()))
        if self.fault == 'error': raise RuntimeError('Generated recovery is unavailable')
        outcome = self.outcome(plan, contract, plan.fingerprint)
        if self.fault == 'foreign':
            outcome = replace(outcome, process=replace(outcome.process, destination=plan.destination / 'foreign'))
        if self.fault == 'checkpoint':
            outcome.checkpoints[0]['previous']['binding']['process_sha256'] = '0' * 64
        return outcome.process, outcome.checkpoint_anchor_sha256, outcome.checkpoints


def retained(scope, jobs, tmp_path, monkeypatch, service):
    plan, contract = prepared(tmp_path)
    monkeypatch.setattr(run_ui, 'TrainingRunJournal', lambda destination: SimpleNamespace(read=lambda: ([], 'e' * 64)))
    dialog = run_ui.TrainingRunDialog(plan, contract, jobs, object(),
        expected_registry=contract['resources']['registry_revision'], service=service, retained=True)
    scope.show(dialog, size=(940, 760))
    return dialog


def test_explicit_stopped_recovery_enables_only_verification_and_resume_review(qt_test_scope, jobs, tmp_path, monkeypatch):
    service = RecoveryService()
    dialog = retained(qt_test_scope, jobs, tmp_path, monkeypatch, service)
    verify, resume, registered = [], [], []
    dialog.retryVerificationRequested.connect(verify.append)
    dialog.resumeRequested.connect(resume.append)
    dialog.resourceRegistered.connect(registered.append)
    assert not service.recover_calls and not dialog.verify_button.isEnabled()
    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert len(service.recover_calls) == 1 and service.recover_calls[0][3] != get_ident()
    assert dialog._state == 'verification_required'
    assert dialog.verify_button.isEnabled() and dialog.resume_button.isEnabled()
    assert not dialog.start_button.isEnabled() and not dialog.register_button.isEnabled()
    assert not verify and not resume and not registered
    dialog.verify_button.click(); dialog.resume_button.click()
    assert verify == [dialog._outcome] and len(resume) == 1
    assert resume[0]['binding']['process_sha256'] == dialog.plan.fingerprint
    assert not registered and not service.calls
    dialog.reject()


@pytest.mark.parametrize('fault', ['error', 'foreign', 'checkpoint', 'missing_journal'])
def test_unresolved_retained_recovery_stays_held_and_can_close_without_new_owner(qt_test_scope, jobs, tmp_path, monkeypatch, fault):
    service = RecoveryService(fault=fault)
    dialog = retained(qt_test_scope, jobs, tmp_path, monkeypatch, service)
    if fault == 'missing_journal':
        def missing(_path): raise OSError('Generated journal unavailable')
        monkeypatch.setattr(run_ui, 'TrainingRunJournal', missing)
    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._state == 'recovery_required' and not dialog._process_invoked.is_set()
    assert not dialog.start_button.isEnabled() and not dialog.verify_button.isEnabled()
    assert not dialog.resume_button.isEnabled() and not dialog.register_button.isEnabled()
    assert len(service.recover_calls) == (0 if fault == 'missing_journal' else 1)
    dialog.reject()
    assert not dialog.isVisible()


@pytest.mark.parametrize('status', ['interrupted', 'recovery_required'])
def test_stopped_non_successful_recovery_never_enables_output_verification(qt_test_scope, jobs, tmp_path, monkeypatch, status):
    service = RecoveryService(status=status)
    dialog = retained(qt_test_scope, jobs, tmp_path, monkeypatch, service)
    dialog.recover_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._state == status and not dialog.verify_button.isEnabled()
    assert dialog.resume_button.isEnabled() is (status == 'interrupted')
    assert not dialog.start_button.isEnabled() and not dialog.register_button.isEnabled()
    dialog.reject()


@pytest.mark.parametrize('stopped,status', [(True, 'interrupted'), (True, 'recovery_required'), (False, 'recovery_required')])
def test_readiness_only_reconciles_the_selected_process_on_explicit_click(qt_test_scope, jobs, tmp_path, monkeypatch, stopped, status):
    value = context(tmp_path, kind='readiness', phase='ready')
    calls, journals, restored = [], [], []
    process = object()
    monkeypatch.setattr(restore_ui, 'TrainingProcessService', lambda: process)
    def journal(destination):
        journals.append(destination)
        return SimpleNamespace(read=lambda: ([], 'b' * 64))
    def reconcile(plan, selected_process, tip):
        calls.append((plan, selected_process, tip, get_ident()))
        return TrainingProcessResult(status, plan.destination, 'Generated recovery',
            tree_stopped=stopped, journal_tip='c' * 64)
    monkeypatch.setattr(restore_ui, 'TrainingRunJournal', journal)
    monkeypatch.setattr(restore_ui, 'recover_plan_process', reconcile)
    dialog, probe = restoring(qt_test_scope, jobs, value, monkeypatch)
    dialog.restored.connect(restored.append)
    settle(qt_test_scope, lambda: dialog._task is None)
    assert not calls and not journals and not restored
    assert dialog.recover_button.isEnabled() and dialog.isVisible()
    dialog.recover_button.click(); settle(qt_test_scope, lambda: dialog._task is None)
    assert journals == [value.review.plan.destination]
    assert calls[0][:3] == (value.review.plan, process, 'b' * 64) and calls[0][3] != get_ident()
    assert len(calls) == 1 and not restored
    assert ('has stopped' in dialog.message.text()) is (stopped and status != 'recovery_required')
    expected_phase = status if status in {'interrupted', 'recovery_required'} else 'stopped'
    assert dialog.index.updates == [(value.review.plan.run_id, expected_phase, 'c' * 64)]
    assert (dialog.index.record.phase, dialog.index.record.latest_journal_tip) == (expected_phase, 'c' * 64)
    dialog.reject()


@pytest.fixture
def core_review(tmp_path, monkeypatch):
    dataset = tmp_path / 'generated-package-source'; dataset.mkdir()
    verified = training_package(dataset, 'sha256:' + 'b' * 64)
    contract = {'package': {'path': str(verified.destination), 'fingerprint': verified.package_fingerprint},
        'recipe': {'proposal': asdict(SdxlLoraRecipe())},
        'resources': {'registry_revision': 'a' * 64,
            'tokenizers': [{'path': str(tmp_path / 'tokenizers/tokenizer')} ]},
        'process': {'command': [str(tmp_path / 'python.exe')], 'inventories': [
            {'purpose': name + '_inventory', 'root': str(tmp_path / name)}
            for name in ('source', 'environment', 'python_base')]},
        'continuation': {'contract': {'settings': {'save_every_n_steps': 2}}}}
    plan = process_plan(tmp_path, contract)
    # Exercise real retained-review/index/package checks while isolating the
    # full native execution contract validator, covered by its dedicated suite.
    monkeypatch.setattr(execution_plan, 'validate_contract_structure', lambda value: value)
    index = TrainingRunIndex(tmp_path / 'state/runs.json')
    path, digest = execution.retain_review(plan, contract)
    recovery.register_review(index, plan, 'execution', path, digest,
        registry_path=tmp_path / 'generated-registry.json', registry_revision='a' * 64)
    return index, index.snapshot()[1], plan, contract, verified


def test_core_restore_rechecks_real_generated_package_and_keeps_registry_lazy(core_review):
    index, revision, plan, contract, verified = core_review
    result = recovery.restore_training_context(index, plan.run_id, revision)
    assert result.review.plan == plan and result.package == verified
    assert result.recipe == SdxlLoraRecipe()
    assert not result.registry.path.exists()
    assert result.request == {
        'source_root': contract['process']['inventories'][0]['root'],
        'environment_root': contract['process']['inventories'][1]['root'],
        'python_base_root': contract['process']['inventories'][2]['root'],
        'python': contract['process']['command'][0], 'tokenizers_root': str(Path(plan.root) / 'tokenizers'),
        'output_root': plan.root, 'run_name': plan.name, 'checkpoint_interval': 2}
    assert not plan.destination.exists()


def test_core_restore_rejects_changed_generated_package(core_review):
    index, revision, plan, _contract, verified = core_review
    caption = next(verified.destination.rglob('*.txt'))
    caption.write_bytes(caption.read_bytes() + b'changed generated caption')
    with pytest.raises(TrainingRunIndexError, match='package changed or is unavailable'):
        recovery.restore_training_context(index, plan.run_id, revision)


@pytest.mark.parametrize('missing', [False, True])
def test_changed_package_preserves_explicit_process_only_recovery(
        core_review, qt_test_scope, jobs, monkeypatch, missing):
    index, revision, plan, _contract, verified = core_review
    caption = next(verified.destination.rglob('*.txt'))
    if missing:
        caption.unlink()
    else:
        caption.write_bytes(caption.read_bytes() + b'changed generated caption')
    revision = index.update_phase(plan.run_id, 'recovery_required', revision,
        latest_journal_tip='b' * 64)
    with pytest.raises(TrainingRunIndexError, match='package changed or is unavailable'):
        recovery.restore_training_context(index, plan.run_id, revision)
    partial = recovery.restore_training_context(index, plan.run_id, revision,
        allow_process_only=True)
    assert partial.package_error and partial.review.plan == plan
    assert partial.package is partial.registry is partial.recipe is partial.request is None
    calls, restored = [], []
    def reconcile(selected, _process, tip):
        calls.append((selected, tip))
        return TrainingProcessResult('interrupted', plan.destination,
            'Generated process stopped', tree_stopped=True, journal_tip='c' * 64)
    monkeypatch.setattr(restore_ui, 'recover_plan_process', reconcile)
    monkeypatch.setattr(execution.TrainingExecutionService, 'execute',
        lambda *_args, **_kwargs: pytest.fail('Recovery must not train'))
    dialog = restore_ui.TrainingRestoreDialog(index, plan.run_id, revision, jobs)
    dialog.restored.connect(restored.append)
    qt_test_scope.show(dialog, size=(660, 360))
    settle(qt_test_scope, lambda: dialog._task is None and dialog.recover_button.isVisible())
    assert dialog.recover_button.isEnabled() and not calls and not restored
    assert 'Output verification and resume remain unavailable' in dialog.message.text()
    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert calls == [(plan, 'b' * 64)] and not restored
    assert 'has stopped' in dialog.message.text()
    assert index.snapshot()[0][0].latest_journal_tip == 'c' * 64
    dialog.reject()


@pytest.mark.parametrize('during_package', [False, True])
def test_core_restore_rejects_stale_index_before_or_after_package_check(core_review, monkeypatch, during_package):
    index, revision, plan, _contract, _verified = core_review
    original = packages.TrainingPackageService.verify
    calls = []
    def verify(service, *args, **kwargs):
        calls.append(True)
        result = original(service, *args, **kwargs)
        index.update_phase(plan.run_id, 'failed', revision)
        return result
    monkeypatch.setattr(packages.TrainingPackageService, 'verify', verify)
    if not during_package:
        index.update_phase(plan.run_id, 'failed', revision)
    with pytest.raises(TrainingRunIndexError, match='run list changed'):
        recovery.restore_training_context(index, plan.run_id, revision)
    assert bool(calls) is during_package


@pytest.mark.parametrize('after_package', [False, True])
def test_core_restore_cancellation_returns_no_context(core_review, monkeypatch, after_package):
    index, revision, plan, _contract, _verified = core_review
    cancelled = Event()
    original = packages.TrainingPackageService.verify
    calls = []
    def verify(service, *args, **kwargs):
        calls.append(True)
        result = original(service, *args, **kwargs)
        cancelled.set()
        return result
    monkeypatch.setattr(packages.TrainingPackageService, 'verify', verify)
    if not after_package: cancelled.set()
    with pytest.raises(InterruptedError, match='cancelled'):
        recovery.restore_training_context(index, plan.run_id, revision, should_cancel=cancelled.is_set)
    assert bool(calls) is after_package
