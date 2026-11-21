"""Synthetic UI checks for explicit local training preparation; no native launch."""
from copy import deepcopy
import hashlib
from pathlib import Path
from threading import Event, get_ident
import time
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QDialog, QWidget

from core.background_jobs import BackgroundJobManager
from core.training_execution_preparation import TrainingExecutionPreparation
from core.training_process import TrainingProcessPlan, _bytes
from qt_app.training_execution_setup_dialog import TrainingExecutionSetupDialog


def settle(scope, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate(): return
        time.sleep(.005)
    assert predicate(), 'Synthetic training preparation dialog did not settle'


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


def package(images=12):
    return SimpleNamespace(valid=True, destination=Path('unused'), package_fingerprint='a' * 64,
        manifest={'candidate_plan': {'goal': {'text': 'Train a small watercolor character LoRA'}},
            'counts': {'included_images': images, 'training': max(0, images - 2),
                'validation': 1 if images > 1 else 0, 'holdout': 1 if images > 1 else 0}})


def locations(tmp_path):
    return {name: str(tmp_path / leaf) for name, leaf in (
        ('source_root', 'source'), ('environment_root', 'environment'),
        ('python_base_root', 'python-base'), ('python', 'python-base/python.exe'),
        ('tokenizers_root', 'tokenizers'), ('output_root', 'runs'))}


def result_for(request):
    inventories = [{'purpose': purpose, 'root': request[name]} for purpose, name in (
        ('source_inventory', 'source_root'), ('environment_inventory', 'environment_root'),
        ('python_base_inventory', 'python_base_root'))]
    tokens = [{'role': 1, 'path': str(Path(request['tokenizers_root']) / 'tokenizer')},
              {'role': 2, 'path': str(Path(request['tokenizers_root']) / 'tokenizer_2')}]
    command = [request['python'], '-I', '-S', '-B', '-X', 'utf8',
               str(Path(request['source_root']) / 'worker.py'),
               str(Path(request['output_root']) / 'preparation/contract.json')]
    contract = {'workspace': {'root': request['output_root'], 'name': request['run_name']},
        'process': {'command': command, 'inventories': inventories},
        'resources': {'tokenizers': tokens}}
    plan = TrainingProcessPlan('1' * 32, request['output_root'], (1, 2), request['run_name'],
        tuple(command), (), hashlib.sha256(_bytes(contract)).hexdigest())
    return TrainingExecutionPreparation(plan, contract,
        Path(request['output_root']) / 'preparation', {'execution_contract': 'b' * 64})


class Service:
    def __init__(self):
        self.calls = []
        self.entered, self.release, self.cancel_seen = Event(), Event(), Event()
        self.wait = False
        self.error = ''
        self.invalid = None
        self.recovery_required = False
        self.require_recovery_on_error = False
        self.recover_calls = []

    def prepare(self, package_, registry, recipe, request, *, should_cancel, progress):
        self.calls.append((package_, registry, recipe, deepcopy(request), get_ident()))
        progress(1, 4, 'Checking selected trainer source')
        self.entered.set()
        while self.wait and not self.release.is_set():
            if should_cancel():
                self.cancel_seen.set()
                raise InterruptedError('cancelled')
            time.sleep(.005)
        if self.error:
            if self.require_recovery_on_error: self.recovery_required = True
            raise RuntimeError(self.error)
        return self.invalid if self.invalid is not None else result_for(request)

    def recover_preparation(self, *, should_cancel, progress):
        self.recover_calls.append(get_ident())
        progress(1, 1, 'Confirmed preparation process shutdown')
        if should_cancel(): return False
        self.recovery_required = False
        return True


class SavedSetup:
    def __init__(self, request):
        self.request = deepcopy(request)
        self.calls = []
        self.entered, self.release = Event(), Event()
        self.wait = False
        self.error = ''

    def __call__(self, *, should_cancel=None, progress=None):
        self.cancel_callback = should_cancel
        self.calls.append(get_ident()); self.entered.set()
        while self.wait and not self.release.is_set():
            time.sleep(.005)
        if self.error:
            raise RuntimeError(self.error)
        return deepcopy(self.request)


def saved_request(tmp_path, *, run_name='saved-watercolor-lora', checkpoint_interval=0):
    return {**locations(tmp_path / 'saved'), 'run_name': run_name,
            'checkpoint_interval': checkpoint_interval}


def dialog(scope, jobs, tmp_path, *, service=None, selected_package=None, saved_setup=None):
    service = service or Service()
    value = TrainingExecutionSetupDialog(selected_package or package(), object(), object(), jobs,
        service=service, saved_setup=saved_setup)
    for name, text in locations(tmp_path).items(): getattr(value, name).setText(text)
    value.run_name.setText('watercolor-lora-01')
    scope.show(value, size=(940, 760))
    return value, service


def test_constructor_is_memory_only_and_goal_led(qt_test_scope, jobs, tmp_path, monkeypatch):
    service = Service()
    saved = SavedSetup(saved_request(tmp_path))
    with monkeypatch.context() as context:
        context.setattr(Path, 'open', lambda *_a, **_k: pytest.fail('constructor attempted file I/O'))
        value = TrainingExecutionSetupDialog(package(10_000), object(), object(), jobs,
            service=service, saved_setup=saved)
    qt_test_scope.show(value, size=(940, 760))
    assert 'watercolor character' in value.goal_label.text()
    assert '10,000 selected images' in value.package_summary.text()
    assert 'uploads nothing' in value.findChildren(QWidget)[0].window().findChildren(type(value.goal_label))[3].text() or value._ready
    assert not service.calls and not saved.calls and value.saved_setup_button.isEnabled()
    assert len(value.findChildren(QWidget)) < 100


def test_saved_setup_unavailable_is_explicit_and_manual_fields_remain(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    assert not value.saved_setup_button.isEnabled()
    assert 'no saved training setup' in value.saved_setup_status.text().casefold()
    assert value.tokenizers_root.isVisible() and value.output_root.isVisible() and value.run_name.isVisible()
    value.tabs.setCurrentIndex(1)
    assert value.source_root.isVisible() and value.environment_root.isVisible()
    assert not service.calls


def test_missing_saved_selection_offers_setup_and_retains_pending_choices(
        qt_test_scope, jobs, tmp_path):
    saved = SavedSetup(saved_request(tmp_path))
    saved.error = 'Choose a trainer and local resources in Setup first.'
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    original = value._request_snapshot()
    assert 'check for a saved' in value.saved_setup_status.text().casefold()
    requested = []
    value.trainerSetupRequested.connect(lambda: requested.append(True))
    value.saved_setup_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert 'Open Trainer Setup' in value.status.text()
    value.open_trainer_setup_button.click()
    assert requested == [True]
    assert value._request_snapshot() == original
    assert value.isVisible() and not service.calls


def test_saved_setup_loads_exact_request_off_gui_without_preparing(qt_test_scope, jobs, tmp_path):
    saved = SavedSetup(saved_request(tmp_path, checkpoint_interval=25))
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    pending_output = value.output_root.text()
    pending_run_name = value.run_name.text()
    main_thread = get_ident()
    value.saved_setup_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(saved.calls) == 1 and saved.calls[0] != main_thread
    expected = {**saved.request, 'output_root': pending_output,
                'run_name': pending_run_name}
    assert value._current_request() == expected
    assert 'were kept' in value.saved_setup_status.text()
    assert 'loaded' in value.saved_setup_status.text().casefold()
    assert value.preparation is None and not service.calls
    assert value.prepare_button.isEnabled() and value.result() == QDialog.Rejected
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert service.calls[0][3] == expected
    assert value.review_button.isVisible() and not value.prepare_button.isVisible()


def test_saved_setup_fills_blank_run_choices_without_preparing(qt_test_scope, jobs, tmp_path):
    saved = SavedSetup(saved_request(tmp_path))
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    value.output_root.clear(); value.run_name.clear()
    assert not value.prepare_button.isEnabled()
    value.saved_setup_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._current_request() == saved.request
    assert value.preparation is None and not service.calls


@pytest.mark.parametrize('failure', ['error', 'missing', 'extra', 'noncanonical'])
def test_saved_setup_error_or_invalid_schema_keeps_current_choices(
        qt_test_scope, jobs, tmp_path, failure):
    request = saved_request(tmp_path)
    if failure == 'missing': request.pop('python')
    elif failure == 'extra': request['claimed_ready'] = True
    elif failure == 'noncanonical': request['run_name'] = ' saved-name '
    saved = SavedSetup(request)
    if failure == 'error': saved.error = 'synthetic selection read failure'
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    original = value._request_snapshot()
    value.saved_setup_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value._request_snapshot() == original
    assert 'unavailable' in value.saved_setup_status.text().casefold()
    assert value.preparation is None and not service.calls


@pytest.mark.parametrize('signals_blocked', [False, True])
def test_saved_setup_late_result_never_overwrites_intervening_edit(
        qt_test_scope, jobs, tmp_path, signals_blocked):
    saved = SavedSetup(saved_request(tmp_path)); saved.wait = True
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    value.saved_setup_button.click(); assert saved.entered.wait(2)
    if signals_blocked: value.output_root.blockSignals(True)
    value.output_root.setText(str(tmp_path / 'user-changed-output'))
    if signals_blocked: value.output_root.blockSignals(False)
    saved.release.set(); settle(qt_test_scope, lambda: value._task is None)
    assert value.output_root.text() == str(tmp_path / 'user-changed-output')
    assert 'changed' in value.saved_setup_status.text().casefold()
    assert value.preparation is None and not service.calls


def test_saved_setup_cancel_and_close_wait_for_owned_lookup(qt_test_scope, jobs, tmp_path):
    saved = SavedSetup(saved_request(tmp_path)); saved.wait = True
    value, service = dialog(qt_test_scope, jobs, tmp_path, saved_setup=saved)
    original = value._request_snapshot()
    value.saved_setup_button.click(); assert saved.entered.wait(2)
    settle(qt_test_scope, lambda: value._task is not None)
    task = value._task
    value.reject()
    assert value.isVisible() and value._closing
    saved.release.set(); settle(qt_test_scope, lambda: value._task is None)
    settle(qt_test_scope, lambda: not value.isVisible())
    assert jobs.get(task.job_id).cancel_requested
    assert value._request_snapshot() == original and not service.calls


def test_prepare_passes_exact_schema_off_gui_and_requires_review_click(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    ready, review = [], []
    value.preparationReady.connect(ready.append); value.reviewTrainingRequested.connect(review.append)
    main_thread = get_ident()
    value.prepare_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(service.calls) == 1 and service.calls[0][4] != main_thread
    request = service.calls[0][3]
    assert set(request) == {'source_root', 'environment_root', 'python_base_root', 'python',
        'tokenizers_root', 'output_root', 'run_name', 'checkpoint_interval'}
    assert request['checkpoint_interval'] == 0 and request['run_name'] == 'watercolor-lora-01'
    assert ready == [value.preparation] and not review
    assert value.result() == QDialog.Rejected and value.review_button.isVisible()
    value.review_button.click()
    assert review == ready and value.result() == QDialog.Accepted


def test_busy_cancel_is_cooperative_and_retains_choices(qt_test_scope, jobs, tmp_path):
    service = Service(); service.wait = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    original = value._values()
    value.prepare_button.click()
    assert service.entered.wait(2)
    settle(qt_test_scope, lambda: value._task is not None)
    task = value._task
    assert not value.prepare_button.isEnabled() and value.cancel_button.isVisible()
    value.cancel_button.click()
    settle(qt_test_scope, service.cancel_seen.is_set)
    settle(qt_test_scope, lambda: value._task is None)
    assert jobs.get(task.job_id).cancel_requested and not task._cancelled
    assert value._values() == original and value.preparation is None
    assert value.prepare_button.isEnabled() and 'cancel' in value.status.text().casefold()


def test_changed_selection_discards_stale_result(qt_test_scope, jobs, tmp_path):
    service = Service(); service.wait = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    ready = []; value.preparationReady.connect(ready.append)
    value.prepare_button.click(); assert service.entered.wait(2)
    value.run_name.setText('new-review-name')
    service.release.set()
    settle(qt_test_scope, lambda: value._task is None)
    assert not ready and value.preparation is None
    assert value.run_name.text() == 'new-review-name' and 'changed' in value.status.text().casefold()


def test_field_and_checkpoint_edits_invalidate_prepared_authority(qt_test_scope, jobs, tmp_path):
    value, _service = dialog(qt_test_scope, jobs, tmp_path)
    emitted = []; value.reviewTrainingRequested.connect(emitted.append)
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    bound = value.prepared_request
    assert bound == value._current_request() and value.preparation is not None
    bound['run_name'] = 'caller-cannot-change-internal-snapshot'
    assert value.prepared_request['run_name'] == 'watercolor-lora-01'
    value.output_root.setText(str(tmp_path / 'different-runs'))
    assert value.preparation is None and value.prepared_request is None
    assert not value.review_button.isVisible() and not emitted
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value.preparation is not None
    value.checkpoint_interval.setValue(25)
    assert value.preparation is None and value.prepared_request is None
    assert not value.review_button.isVisible() and not emitted


def test_review_rechecks_snapshot_even_after_blocked_signal_edit(qt_test_scope, jobs, tmp_path):
    value, _service = dialog(qt_test_scope, jobs, tmp_path)
    emitted = []; value.reviewTrainingRequested.connect(emitted.append)
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    value.run_name.blockSignals(True)
    value.run_name.setText('programmatic-stale-name')
    value.run_name.blockSignals(False)
    assert value.preparation is not None  # simulate a caller bypassing ordinary edit signals
    value.review_button.click()
    assert not emitted and value.preparation is None and value.prepared_request is None
    assert value.isVisible()


@pytest.mark.parametrize('failure', ['service', 'wrong_result', 'wrong_binding'])
def test_failure_and_malformed_result_are_held_for_retry(qt_test_scope, jobs, tmp_path, failure):
    service = Service()
    if failure == 'service': service.error = 'synthetic readiness failure'
    elif failure == 'wrong_result': service.invalid = {'claimed': True}
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    if failure == 'wrong_binding':
        request = value._current_request(); bad = result_for(request)
        bad.contract['workspace']['name'] = 'other-run'; service.invalid = bad
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert value.preparation is None and not value.review_button.isVisible()
    assert value.run_name.text() == 'watercolor-lora-01' and value.prepare_button.isEnabled()


def test_recovery_blocks_close_and_prepare_until_process_death(qt_test_scope, jobs, tmp_path):
    service = Service(); service.error = 'native worker delivery failed'; service.require_recovery_on_error = True
    value, _ = dialog(qt_test_scope, jobs, tmp_path, service=service)
    value.prepare_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert service.calls
    assert value.recover_button.isVisible() and not value.prepare_button.isEnabled()
    value.reject()
    assert value.isVisible() and value.result() == QDialog.Rejected
    value.recover_button.click(); settle(qt_test_scope, lambda: value._task is None)
    assert service.recover_calls and not service.recovery_required
    assert value.prepare_button.isEnabled() and not value.recover_button.isVisible()


def test_manual_fallback_is_explicit_and_never_prepares(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    signals = []; value.manualPackageRequested.connect(lambda: signals.append(True))
    value.manual_button.click()
    assert signals == [True] and not service.calls and value.result() == QDialog.Rejected


def test_invalid_or_oversized_package_is_held(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path, selected_package=package(50_001))
    assert not value._ready and not value.prepare_button.isEnabled()
    assert '50,000' in value.held.text()
    value.prepare_button.click(); assert not service.calls


def test_1080p_setup_busy_ready_and_advanced_states(qt_test_scope, jobs, tmp_path):
    value, service = dialog(qt_test_scope, jobs, tmp_path)
    assert value.size().width() <= 1920 and value.size().height() <= 1080
    images = [value.grab()]
    value.tabs.setCurrentIndex(1); images.append(value.grab())
    value.tabs.setCurrentIndex(0); value.prepare_button.click()
    settle(qt_test_scope, lambda: value._task is None); images.append(value.grab())
    for index, image in enumerate(images):
        assert not image.isNull()
        assert image.save(str(tmp_path / f'training-execution-setup-{index}.png'))
