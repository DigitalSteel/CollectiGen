"""Opt-in, synthetic Qt checks for the trainer preparation chooser."""
from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
import os
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton, QWidget

from core.background_jobs import BackgroundJobManager
from core.trainer_environment import TrainerEnvironmentService, TrainerEnvironmentStatus, TrainerGeneration, TrainerHealth
from core.trainer_environment_pack import TrainerEnvironmentPack
from qt_app.training_setup_dialog import (
    TrainerSetupServiceController, TrainingSetupDialog, TrainingSetupOverview, TrainingSetupPreview,
    profile_overview,
)
from qt_app.theme import apply_theme
from test_trainer_environment import make_software


OVERVIEW = TrainingSetupOverview('Python 3.11.9 · sd-scripts pinned · CUDA backend',
    'Download: 2.0 GiB · Installed: 4.0 GiB · Temporary storage: 5.0 GiB',
    'Python: PSF-2.0 · sd-scripts: Apache-2.0 · Reviewed dependency licenses',
    'Pinned source URL, full revision, SHA-256 and license evidence supplied by Setup.', 10000)


def settle(scope, condition, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        scope.settle(2)
        if condition(): return
        time.sleep(.005)
    assert condition(), 'Synthetic dialog operation did not settle'

def choose_advanced(dialog, title):
    item = next(dialog.advanced_tasks.item(index) for index in range(dialog.advanced_tasks.count())
                if dialog.advanced_tasks.item(index).text() == title)
    QTest.mouseClick(dialog.advanced_tasks.viewport(), Qt.LeftButton,
                     pos=dialog.advanced_tasks.visualItemRect(item).center())
    assert dialog.advanced_tasks.currentItem() is item


@pytest.fixture
def jobs():
    value = BackgroundJobManager()
    yield value
    value.shutdown()


class Profile:
    def __init__(self):
        self.gui_thread = get_ident()
        self.hash_threads = []

    @property
    def sha256(self):
        assert get_ident() != self.gui_thread, 'Profile hashing must stay off the GUI thread'
        self.hash_threads.append(get_ident())
        return 'a' * 64

    def payload(self):
        raise AssertionError('A supplied overview must not expand the full manifest')


class Controller:
    def __init__(self, root, *, available=True, profile='a' * 64):
        self.root, self.available, self.profile = root, available, profile
        self.prepared, self.applied = [], []
        self.pause = None
        self.error = ''
        self.invalid = None
        self.result = None

    def supports(self, action): return self.available

    def prepare(self, action, selection, *, should_cancel, progress):
        self.prepared.append((action, selection, get_ident()))
        progress(6 * 1024**3, 8 * 1024**3, 'Verifying supplied software')
        if self.pause:
            self.pause.set()
            while not should_cancel(): time.sleep(.005)
            raise InterruptedError('Synthetic safe cancellation')
        if self.error: raise RuntimeError(self.error)
        if self.invalid is not None: return self.invalid
        return TrainingSetupPreview(action, 'Review your setup plan' if action == 'managed' else 'Review Existing Installation',
            (f'Download: 2.0 GiB\nInstalled software: 4.0 GiB\nStorage allowance: 8.0 GiB (includes downloads and recovery files)\nTemporary space and download time: no separate estimate available\nCost: no software purchase is made; your internet provider may charge for data\nLocation: {self.root}\n\nInstall and check the trainer software. Activation and training each require a separate review.'
             if action == 'managed' else 'Verify only these software locations; training compatibility remains separate.'),
            f'Source: {self.root}/sd-scripts\nInterpreter: {self.root}/python/python.exe\nDependencies: {self.root}/python/Lib/site-packages',
            'Install trainer software' if action == 'managed' else 'Confirm ' + action.title(), selection, True, self.profile)

    def apply(self, preview, *, should_cancel, progress):
        self.applied.append((preview, get_ident()))
        if self.error: raise RuntimeError(self.error)
        if self.result is not None: return self.result
        generation = TrainerGeneration('1' * 32, self.root, self.profile,
            TrainerHealth(True, 'Synthetic health'), 1.0, 'b' * 64)
        if preview.action == 'existing':
            return TrainerEnvironmentStatus('existing', 'healthy', generation, 'Synthetic health only')
        return generation


def dialog(scope, jobs, tmp_path, *, profile=True, controller=None, overview=OVERVIEW, generations=()):
    controller = controller or Controller(tmp_path / 'software')
    value = TrainingSetupDialog(Profile() if profile else None, jobs,
        goal_summary='Prepare an SDXL LoRA training package',
        machine_fit_summary='Local GPU detected; recipe and device compatibility still require qualification.',
        controller=controller, overview=overview, generations=generations)
    scope.show(value, size=(940, 760))
    settle(scope, lambda: value._task is None)
    return value, controller


def test_absent_profile_holds_managed_and_keeps_manual_and_explicit_existing(qt_test_scope, jobs, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory', lambda *args: calls.append(True) or '')
    value, controller = dialog(qt_test_scope, jobs, tmp_path, profile=False, overview=None)
    assert not value.managed_button.isEnabled()
    assert value.manual_button.isEnabled() and value.existing_button.isEnabled()
    assert not value.use_button.isVisible()
    assert 'not available' in value.held.text()
    assert not controller.prepared and not calls
    value.existing_button.click()
    assert calls == [True] and not controller.prepared
    selected = []
    value.preparationSelected.connect(selected.append)
    value.manual_button.click()
    assert selected == [{'mode': 'manual'}]
    assert not controller.applied


def test_no_supported_acquisition_plan_never_advertises_managed(qt_test_scope, jobs, tmp_path):
    controller = TrainerSetupServiceController()
    value, _ = dialog(qt_test_scope, jobs, tmp_path, controller=controller)
    assert not value.managed_button.isEnabled()
    assert 'acquisition plan' in value.managed_button.toolTip()
    assert 'acquisition plan' in value.held.text()
    assert value.manual_button.isEnabled()


def test_overview_and_ten_thousand_generations_are_bounded_without_manifest_expansion(qt_test_scope, jobs, tmp_path):
    class BoundedGenerations:
        def __len__(self): return 10000
        def __iter__(self):
            for number in range(10000):
                assert number < 100, 'Dialog consumed beyond its visible generation bound'
                yield f'{number:032x}', 'Verified generation ' + str(number)
    value, _ = dialog(qt_test_scope, jobs, tmp_path, generations=BoundedGenerations())
    assert value.generation_picker.count() == 100
    assert '10,000' in value.inventory_count.text()
    assert len(value.findChildren(QWidget)) < 180
    assert value.profile.hash_threads and all(thread != get_ident() for thread in value.profile.hash_threads)
    assert value.width() <= 1920 and value.height() <= 1080


def test_later_retained_generations_are_reachable_for_review_without_applying(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    generations = [(f'{number:032x}', f'Verified generation {number}')
                   for number in range(205)]
    value, controller = dialog(qt_test_scope, jobs, tmp_path,
                               generations=generations)
    value.advanced_button.click()
    assert value.tabs.currentIndex() == 1
    assert [value.advanced_tasks.item(i).text() for i in range(value.advanced_tasks.count())] == [
        'Existing Software', 'Offline Transfer', 'Recovery', 'Software Details']
    assert value.existing_button.isVisible() and not value.generation_panel.isVisible()
    choose_advanced(value, 'Recovery')
    assert value.generation_picker.count() == 100
    assert value.previous_generations.isVisible() and not value.previous_generations.isEnabled()
    value.next_generations.click()
    assert '101–200' in value.generation_page_label.text()
    value.next_generations.click()
    assert '201–205' in value.generation_page_label.text()
    assert value.generation_picker.count() == 5
    assert not value.next_generations.isEnabled()
    value.generation_picker.setFocus()
    QTest.keyClick(value.generation_picker, Qt.Key_End)
    selected = generations[-1][0]
    assert value.generation_picker.currentData() == selected
    value.rollback_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert controller.prepared[-1][:2] == ('rollback', selected)
    assert not controller.applied
    assert value.tabs.currentIndex() == 0 and value.confirm_button.isVisible()
    value.tabs.setCurrentIndex(1)
    assert value.advanced_tasks.currentItem().text() == 'Recovery'
    assert value.generation_picker.currentData() == selected
    choose_advanced(value, 'Offline Transfer')
    assert value.export_button.isVisible() and not value.rollback_button.isVisible()
    monkeypatch.setattr(QFileDialog, 'getSaveFileName',
                        lambda *_args, **_kwargs: (str(tmp_path / 'trainer-pack.zip'), 'ZIP'))
    value.export_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert controller.prepared[-1][0] == 'export'
    assert controller.prepared[-1][1][0] == selected
    assert not controller.applied
    value.reject()


def test_existing_review_is_explicit_and_result_requires_a_second_selection(qt_test_scope, jobs, tmp_path):
    value, controller = dialog(qt_test_scope, jobs, tmp_path)
    selected, finished = [], []
    value.preparationSelected.connect(selected.append)
    value.operationFinished.connect(lambda *args: finished.append(args))
    value.prepare_action('existing', str(tmp_path / 'selected-installation'))
    settle(qt_test_scope, lambda: value._task is None)
    assert not controller.applied and value.confirm_button.isEnabled()
    assert all(text in value.preview_detail.toPlainText() for text in ('Source:', 'Interpreter:', 'Dependencies:'))
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(controller.applied) == 1 and len(finished) == 1 and not selected
    assert controller.prepared[0][2] != get_ident() and controller.applied[0][1] != get_ident()
    value.use_button.click()
    assert len(selected) == 1 and selected[0]['mode'] == 'existing'
    assert selected[0]['result'].execution_ready is False


@pytest.mark.parametrize('fault', ['wrong_action', 'stale_profile', 'not_preview', 'ambiguous_confirmation'])
def test_malformed_or_stale_previews_never_enable_confirmation(qt_test_scope, jobs, tmp_path, fault):
    controller = Controller(tmp_path)
    valid = TrainingSetupPreview('existing', 'Title', 'Summary', 'Exact locations', 'Verify', None, True, 'a' * 64)
    controller.invalid = ({'can_apply': True} if fault == 'not_preview' else
        replace(valid, action='activate') if fault == 'wrong_action' else
        replace(valid, profile_sha256='c' * 64) if fault == 'stale_profile' else
        replace(valid, can_apply=1))
    value, _ = dialog(qt_test_scope, jobs, tmp_path, controller=controller)
    value.prepare_action('existing', str(tmp_path))
    settle(qt_test_scope, lambda: value._task is None)
    assert not value.confirm_button.isEnabled() and not value.use_button.isVisible()
    assert not controller.applied and value.manual_button.isEnabled()


def test_failed_apply_preserves_recovery_choices_and_clears_confirmation(qt_test_scope, jobs, tmp_path):
    value, controller = dialog(qt_test_scope, jobs, tmp_path, generations=[('1' * 32, 'Prior generation')])
    value.prepare_action('existing', str(tmp_path))
    settle(qt_test_scope, lambda: value._task is None)
    controller.error = 'Synthetic health failure; prior generation preserved'
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert not value.confirm_button.isEnabled()
    assert value.manual_button.isEnabled() and value.repair_button.isEnabled() and value.rollback_button.isEnabled()
    assert 'Synthetic health failure' in value.preview_detail.toPlainText()
    assert value.open_recovery_button.isVisible()
    value.open_recovery_button.click()
    assert value.tabs.currentIndex() == 1 and value.advanced_tasks.currentItem().text() == 'Recovery'
    assert value.generation_picker.currentData() == '1' * 32


@pytest.mark.parametrize('fault', ['dictionary', 'wrong_role', 'stale_profile', 'health_shape', 'inventory', 'timestamp', 'execution_authority'])
def test_malformed_results_cannot_be_selected_or_promoted(qt_test_scope, jobs, tmp_path, fault):
    controller = Controller(tmp_path)
    generation = TrainerGeneration('1' * 32, tmp_path, 'a' * 64, TrainerHealth(True, 'Synthetic'), 1.0, 'b' * 64)
    changed = (replace(generation, profile_sha256='c' * 64) if fault == 'stale_profile' else
        replace(generation, health={'healthy': True}) if fault == 'health_shape' else
        replace(generation, health_inventory_sha256='') if fault == 'inventory' else
        replace(generation, health_checked_at=float('nan')) if fault == 'timestamp' else
        replace(generation, execution_ready=True) if fault == 'execution_authority' else generation)
    controller.result = ({'healthy': True} if fault == 'dictionary' else generation if fault == 'wrong_role'
        else TrainerEnvironmentStatus('existing', 'healthy', changed))
    value, _ = dialog(qt_test_scope, jobs, tmp_path, controller=controller)
    selected, finished = [], []
    value.preparationSelected.connect(selected.append)
    value.operationFinished.connect(lambda *args: finished.append(args))
    value.prepare_action('existing', str(tmp_path))
    settle(qt_test_scope, lambda: value._task is None)
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert not selected and not finished and not value.use_button.isVisible()
    assert value.manual_button.isEnabled() and value._candidate is None


def test_profile_change_after_apply_retains_recovery_without_selection(qt_test_scope, jobs, tmp_path):
    value, controller = dialog(qt_test_scope, jobs, tmp_path)
    original = controller.apply
    def changing(preview, **kwargs):
        result = original(preview, **kwargs)
        value.profile = type('ChangedProfile', (), {'sha256': 'c' * 64})()
        return result
    controller.apply = changing
    value.prepare_action('existing', str(tmp_path))
    settle(qt_test_scope, lambda: value._task is None)
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert not value.use_button.isVisible() and value._candidate is None
    assert 'changed during preparation' in value.preview_detail.toPlainText()


def test_cancel_and_close_wait_for_the_observed_worker(qt_test_scope, jobs, tmp_path):
    value, controller = dialog(qt_test_scope, jobs, tmp_path)
    controller.pause = Event()
    value.prepare_action('existing', str(tmp_path))
    settle(qt_test_scope, controller.pause.is_set)
    assert value._task is not None and value.cancel_button.isEnabled()
    task = value._task
    value.close()
    assert value._closing
    settle(qt_test_scope, lambda: value._task is None)
    assert not value.isVisible() and not controller.applied
    value._finish(task, lambda _: pytest.fail('Stale worker delivery applied'), None)


def test_service_adapter_existing_preview_never_hashes_or_probes_until_confirm(qt_test_scope, jobs, tmp_path):
    source, profile = make_software(tmp_path)
    checked = []
    service = TrainerEnvironmentService(tmp_path / 'managed', profile,
        health_probe=lambda *args: checked.append(get_ident()) or TrainerHealth(True, 'Synthetic'))
    value = TrainingSetupDialog(profile, jobs, goal_summary='Prepare local training',
        machine_fit_summary='Synthetic machine summary', controller=TrainerSetupServiceController(service))
    qt_test_scope.show(value, size=(940, 760))
    settle(qt_test_scope, lambda: value._task is None and bool(value._profile_sha256))
    value.prepare_action('existing', str(source))
    settle(qt_test_scope, lambda: value._task is None)
    assert checked == [] and not service.root.exists()
    assert str(source / 'python/python.exe') in value.preview_detail.toPlainText()
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(checked) == 1 and checked[0] != get_ident()
    assert value.use_button.isVisible() and not service.root.exists()


def test_offline_import_creates_then_separately_activates_generation(qt_test_scope, jobs, tmp_path):
    source, profile = make_software(tmp_path)
    health = lambda *_: TrainerHealth(True, 'Synthetic')
    exporter = TrainerEnvironmentService(tmp_path / 'exporter', profile, health_probe=health)
    original = exporter.install(source)
    archive = tmp_path / 'software.zip'
    TrainerEnvironmentPack(exporter).export(original.generation_id, archive)
    service = TrainerEnvironmentService(tmp_path / 'managed', profile, health_probe=health)
    value = TrainingSetupDialog(profile, jobs, goal_summary='Prepare local training', machine_fit_summary='Synthetic GPU',
        controller=TrainerSetupServiceController(service))
    qt_test_scope.show(value, size=(940, 760))
    settle(qt_test_scope, lambda: value._task is None and bool(value._profile_sha256))
    value.prepare_action('import', str(archive))
    settle(qt_test_scope, lambda: value._task is None)
    assert not service.root.exists()
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.status().state == 'not_selected'
    assert value.use_button.text() == 'Review Trainer Activation'
    value.use_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.status().state == 'not_selected'
    assert value.confirm_button.text() == 'Activate This Generation'
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert service.status().state == 'installed' and not service.status().execution_ready


@pytest.fixture
def render_theme(qt_test_scope):
    # Offscreen Qt on Windows does not discover installed fonts by itself.
    font_id = -1
    font_path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'segoeui.ttf'
    if os.name == 'nt' and font_path.is_file():
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        assert font_id >= 0
        qt_test_scope.app.setFont(QFont('Segoe UI', 10))
    apply_theme(qt_test_scope.app, 'light')
    yield
    if font_id >= 0: QFontDatabase.removeApplicationFont(font_id)


@pytest.mark.parametrize('theme', ['light', 'dark'])
@pytest.mark.parametrize('state', ['held', 'overview', 'preview', 'failure', 'advanced', 'busy', 'queued', 'complete', 'licenses', 'details'])
def test_supported_dialog_states_render_within_1080p(qt_test_scope, jobs, tmp_path, render_theme, state, theme):
    apply_theme(qt_test_scope.app, theme)
    value, controller = dialog(qt_test_scope, jobs, tmp_path, profile=state != 'held',
        overview=None if state == 'held' else OVERVIEW, generations=[('1' * 32, 'Retained generation')])
    if state in {'preview', 'failure', 'details'}:
        if state == 'failure': controller.error = 'Synthetic interrupted installation. Retained software is available for recovery.'
        value.prepare_action('managed', None)
        settle(qt_test_scope, lambda: value._task is None)
    if state == 'details': value.plan_details_button.click()
    if state in {'advanced', 'licenses'}: value.tabs.setCurrentIndex(1)
    if state == 'licenses':
        choose_advanced(value, 'Software Details')
        value._show_overview(replace(OVERVIEW, license_details=('Copyright notice and full license conditions.\n' * 2000) + 'END OF NOTICE'))
        value.next_details.click()
        value.profile_detail.verticalScrollBar().setValue(value.profile_detail.verticalScrollBar().maximum())
    if state == 'busy':
        controller.pause = Event()
        value.prepare_action('existing', str(tmp_path / 'selected'))
        settle(qt_test_scope, controller.pause.is_set)
    if state == 'queued':
        from qt_app.training_setup_queue_controller import QueuedTrainerSetup
        value._applied('managed', QueuedTrainerSetup('managed', 'synthetic-queue', {}, 'Waiting for setup resources'))
        value._queue_timer.stop()
        value._set_stage(2)
        value._update_actions()
    if state == 'complete':
        value._applied('managed', TrainerGeneration('1' * 32, tmp_path, 'a' * 64, TrainerHealth(True, 'Synthetic software verified'), 1., 'b' * 64))
        value._update_actions()
    qt_test_scope.settle()
    assert value.width() <= 1920 and value.height() <= 1080
    assert value.managed_button.isVisibleTo(value) is (state == 'overview')
    if state == 'held':
        assert value.advanced_button.isVisibleTo(value)
    for button in (value.manual_button, value.existing_button):
        assert button.isVisibleTo(value) is (state == 'advanced')
    assert value.confirm_button.isVisibleTo(value) is (state in {'preview', 'details'})
    for button in value.findChildren(QPushButton):
        if button.isVisibleTo(value):
            assert button.width() >= button.fontMetrics().horizontalAdvance(button.text()) + 10
            assert value.rect().contains(button.mapTo(value, button.rect().bottomRight()))
    image = value.grab()
    assert not image.isNull() and image.width() <= 1920 and image.height() <= 1080
    assert image.save(str(tmp_path / (state + '.png')))
    capture_root = os.environ.get('COLLECTIGEN_TRAINER_SETUP_CAPTURES')
    if capture_root:
        destination = Path(capture_root)
        destination.mkdir(parents=True, exist_ok=True)
        assert image.save(str(destination / f'{theme}-{state}.png'))
    if state == 'busy':
        value.cancel_button.click()
        settle(qt_test_scope, lambda: value._task is None)


def test_guided_review_and_advanced_navigation_preserve_plan_and_explicit_apply(qt_test_scope, jobs, tmp_path):
    value, controller = dialog(qt_test_scope, jobs, tmp_path)
    assert value.tabs.currentIndex() == 0 and value.managed_button.isVisibleTo(value)
    assert not value.confirm_button.isVisibleTo(value) and not controller.prepared
    value.managed_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    preview = value._preview
    assert preview.action == 'managed' and not controller.applied
    value.details_button.click()
    assert value.tabs.currentIndex() == 1 and value.profile_detail.hasFocus()
    assert value.advanced_tasks.currentItem().text() == 'Software Details'
    assert not value.confirm_button.isVisibleTo(value)
    value.tabs.setCurrentIndex(0)
    assert value._preview is preview and value.confirm_button.isVisibleTo(value)
    value.back_button.click()
    assert value._preview is preview and not value.confirm_button.isVisibleTo(value)
    value.return_button.click()
    assert value._preview is preview and not controller.applied
    value.confirm_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert len(controller.applied) == 1 and value._candidate[0] == 'managed'
    value.tabs.setCurrentIndex(1)
    assert not value.use_button.isVisibleTo(value)
    value.tabs.setCurrentIndex(0)
    assert value.use_button.isVisibleTo(value)
    value.use_button.click()
    settle(qt_test_scope, lambda: value._task is None)
    assert value._preview.action == 'activate' and len(controller.applied) == 1


def test_complete_license_notices_stay_out_of_labels_and_survive_details(qt_test_scope, jobs, tmp_path):
    _, profile = make_software(tmp_path)
    payload = profile.payload()
    notice = 'Copyright and license conditions\n' * 3000 + 'FINAL NOTICE CLAUSE'
    payload['files'][0]['license'] = notice
    from types import SimpleNamespace
    overview = profile_overview(SimpleNamespace(payload=lambda: payload, sha256='a' * 64))
    assert len(overview.sources) < 200 and 'FINAL NOTICE CLAUSE' not in overview.sources
    assert notice in overview.license_details and len(overview.details) < 2000
    value, _ = dialog(qt_test_scope, jobs, tmp_path, overview=overview)
    assert value.managed_button.isVisibleTo(value)
    value.details_button.click()
    pages = [value.profile_detail.toPlainText()]
    while value.next_details.isEnabled():
        value.next_details.click()
        pages.append(value.profile_detail.toPlainText())
    assert all(len(page) <= value.DETAIL_PAGE_SIZE for page in pages)
    assert notice in ''.join(pages)
    value.previous_details.click()
    assert value.profile_detail.toPlainText() == pages[0]


def test_shared_queue_monitor_is_nonblocking_and_reverifies_result_in_background(qt_test_scope,jobs,tmp_path):
    from types import SimpleNamespace
    from qt_app.training_setup_queue_controller import QueuedTrainerSetup
    controller=Controller(tmp_path)
    state=SimpleNamespace(state='waiting',detail='Waiting for trainer resources',error='')
    controller.apply=lambda preview,**_:QueuedTrainerSetup(preview.action,'generated-operation',{},'Queued')
    controller.operation=lambda _:state
    threads=[]
    generation=TrainerGeneration('1'*32,tmp_path,'a'*64,TrainerHealth(True,'Synthetic health'),1.,'b'*64)
    def completed(pending,**_):
        threads.append(get_ident())
        return TrainerEnvironmentStatus('existing','healthy',generation,'Synthetic health')
    controller.completed=completed
    value,_=dialog(qt_test_scope,jobs,tmp_path,controller=controller)
    value.prepare_action('existing',str(tmp_path))
    settle(qt_test_scope,lambda:value._task is None)
    value._confirm();settle(qt_test_scope,lambda:value._queued is not None)
    assert value._task is None and not value.existing_button.isEnabled()
    assert value.cancel_button.isEnabled() and value.isVisible()
    state.state='complete';state.detail='Software verified'
    value._poll_queued();settle(qt_test_scope,lambda:value._candidate is not None)
    assert threads and threads[0]!=get_ident() and value.use_button.isVisible()


def test_closing_queued_dialog_keeps_confirmed_operation_and_cancel_is_explicit(qt_test_scope,jobs,tmp_path):
    from types import SimpleNamespace
    from qt_app.training_setup_queue_controller import QueuedTrainerSetup
    controller=Controller(tmp_path);cancelled=[]
    controller.operation=lambda _:SimpleNamespace(state='running',detail='Checking local trainer',error='')
    controller.cancel=lambda pending:(cancelled.append(pending.operation_id) or True,'Cancellation requested')
    value,_=dialog(qt_test_scope,jobs,tmp_path,controller=controller)
    value._applied('managed',QueuedTrainerSetup('managed','generated-operation',{},'Queued'))
    value._update_actions();value._cancel()
    assert cancelled==['generated-operation'] and 'Cancellation requested' in value.status.text()
    value.tabs.setCurrentIndex(1)
    assert not value.cancel_button.isEnabled()
    value.tabs.setCurrentIndex(0)
    assert not value.cancel_button.isEnabled()
    value.prepare_action('managed', None)
    value._manual()
    assert not controller.prepared and value.isVisible()
    value.reject();qt_test_scope.settle(2)
    assert not value.isVisible() and cancelled==['generated-operation']


def test_verified_setup_replaces_previous_failure_detail(qt_test_scope,jobs,tmp_path):
    value,_=dialog(qt_test_scope,jobs,tmp_path)
    value._failed('Generated previous health failure')
    result=TrainerGeneration('1'*32,tmp_path,'a'*64,TrainerHealth(True,'Verified generated software'),1.,'b'*64)
    value._applied('repair',result);value._update_actions()
    assert 'failure' not in value.preview_title.text().lower()
    assert 'Generated previous health failure' not in value.preview_detail.toPlainText()
    assert value._candidate[1] is result and value.use_button.text()=='Review Trainer Activation'
