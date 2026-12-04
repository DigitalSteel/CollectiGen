"""Canonical trainer Setup navigation and folder selection use generated state."""
from pathlib import Path
import json
import os
from threading import get_ident
from types import SimpleNamespace

from core.trainer_environment import _write_json
from core.trainer_setup_executor import TrainerSetupExecutor
from qt_app.training_setup_queue_controller import open_trainer_setup, TrainerSetupQueueController
from qt_app.training_workflow_controller import TrainingWorkflowController
from core.training_setup_resources import SavedTrainingSetupResolver
from qt_app.training_setup_resources_dialog import TrainingSetupResourcesDialog
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QWidget
from tests.test_training_setup_dialog import jobs,settle
from tests.test_trainer_environment import make_software
from tests.test_training_execution_setup_dialog import Service, SavedSetup, package, saved_request
from tests.test_training_anima_ui import package as anima_package


def test_training_package_shell_opens_trainer_setup_without_losing_pending_run(
        qt_test_scope, tmp_path, monkeypatch):
    """A generated image/caption package reaches Setup through real shell controls."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from core import paths, settings as settings_module, training_workflow
    from core.settings import AppSettings
    from core.trainer_environment import _write_json
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.training_adapter_preview_dialog import TrainingAdapterPreviewDialog
    from qt_app.training_execution_setup_dialog import TrainingExecutionSetupDialog
    from qt_app.training_package_dialog import TrainingPackageResultDialog
    from tests.training_adapter_fixtures import adapter_package
    from tests.test_training_collection_return_ui import _navigate, _wait

    created, registry, _base = adapter_package(tmp_path)
    assert created.verification is not None and created.verification.valid
    profile_root = tmp_path / 'profile'
    profile_root.mkdir()
    source, profile = make_software(profile_root)
    profile_path = tmp_path / 'trainer-profile.json'
    _write_json(profile_path, profile.payload())
    monkeypatch.setenv('TAG_MANAGER_UI_TEST', '1')
    monkeypatch.setattr(paths, 'USER_DATA_DIR', tmp_path / 'user')
    monkeypatch.setattr(dataset_page, 'USER_DATA_DIR', tmp_path / 'user')
    monkeypatch.setattr(dataset_page, 'MODEL_RESOURCES_PATH', registry.path)
    monkeypatch.setattr(settings_module, 'DEFAULT_SETTINGS_PATH', tmp_path / 'settings.json')
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory',
                        lambda *_args, **_kwargs: str(created.destination))

    qualification_checks = []
    def synthetic_qualification(verified, recipe):
        assert verified.package_fingerprint == created.verification.package_fingerprint
        qualification_checks.append(recipe)
        return object()  # Only availability is simulated; package and adapter preview stay real.
    monkeypatch.setattr(training_workflow, '_assets', synthetic_qualification)

    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.save(tmp_path / 'settings.json')
    captures = []
    capture_root = os.environ.get('COLLECTIGEN_TRAINING_SHELL_SETUP_CAPTURE_DIR')
    if capture_root:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual
        if os.name == 'nt':
            font_root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for name in ('segoeui.ttf', 'segoeuib.ttf'):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont('Segoe UI', 10))
        apply_theme(qt_test_scope.app,
                    os.environ.get('COLLECTIGEN_TRAINING_SHELL_SETUP_THEME', 'dark'), False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))
    def capture(name, widget, width=1080, height=790):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, widget, name, width, height))

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False),
                                size=(1920, 1080))
    window.state.setup_queue.trainer_executor = TrainerSetupExecutor(
        window.state.jobs, tmp_path / 'trainer-store', profile_path=profile_path,
        catalog_path=tmp_path / 'missing-catalog.json', source_root=source)
    controller = TrainingWorkflowController(
        window.state.jobs, window, workflow_factory=Service,
        saved_setup=SavedTrainingSetupResolver(tmp_path / 'user' / 'training-setup.json',
                                                profile_path=profile_path))
    window.state._training_workflow_controller = controller
    _navigate(window, 'Training')
    _wait(lambda: window.training_page._loaded and window.training_page._task is None,
          qt_test_scope)
    capture('01_training_entry', window, 1920, 1080)

    route = {'result': False, 'preview': False, 'images_open': False}
    def advance_modals():
        for dialog in QApplication.topLevelWidgets():
            if isinstance(dialog, TrainingPackageResultDialog) and dialog.isVisible() and not route['result']:
                assert dialog.result.verification is not None and dialog.result.verification.valid
                assert dialog.trainer_preview_button.isEnabled()
                capture('02_verified_package', dialog)
                route['result'] = True
                QTest.mouseClick(dialog.trainer_preview_button, Qt.LeftButton)
            elif (isinstance(dialog, TrainingAdapterPreviewDialog) and dialog.isVisible()
                  and not route['preview'] and not route['images_open']
                  and not route.get('second_image')
                  and dialog._task is None and dialog.preview is not None):
                assert dialog.local_training_button.isEnabled()
                assert dialog.preview.goal == 'Teach hero'
                assert len(dialog.preview.images) == 2
                assert all(image.role == 'training' and 'hero' in image.caption
                           for image in dialog.preview.images)
                assert not dialog.readiness_details.isVisible()
                capture('03_training_overview', dialog)
                QTest.mouseClick(dialog.review_images_button, Qt.LeftButton)
                assert dialog.tabs.currentIndex() == 2
                assert dialog.images.currentItem() is not None
                route['images_open'] = True
            elif (isinstance(dialog, TrainingAdapterPreviewDialog) and dialog.isVisible()
                  and route['images_open'] and not route['preview']
                  and dialog._image_task is None):
                assert 'Exact package caption' in dialog.caption._text
                assert 'hero' in dialog.caption._text
                assert len(dialog.image_preview.visible_paths()) == 1
                capture('03a_image_caption_review', dialog)
                if dialog.images.topLevelItemCount() > 1:
                    dialog.images.setCurrentItem(dialog.images.topLevelItem(1))
                    route['images_open'] = False
                    route['second_image'] = True
                    return
            elif (isinstance(dialog, TrainingAdapterPreviewDialog) and dialog.isVisible()
                  and route.get('second_image') and not route['preview']
                  and dialog._image_task is None):
                assert len(dialog.image_preview.visible_paths()) == 1
                assert 'Exact package caption' in dialog.caption._text
                capture('03aa_second_image_caption_review', dialog)
                QTest.mouseClick(dialog.tabs.tabBar(), Qt.LeftButton,
                                 pos=dialog.tabs.tabBar().tabRect(0).center())
                QTest.mouseClick(dialog.all_checks_button, Qt.LeftButton)
                assert dialog.readiness_details.isVisible()
                capture('03b_all_readiness_checks', dialog)
                route['preview'] = True
                QTest.mouseClick(dialog.local_training_button, Qt.LeftButton)
        if route['preview']:
            modal_timer.stop()

    modal_timer = qt_test_scope.own_timer(QTimer())
    modal_timer.setInterval(20)
    modal_timer.timeout.connect(advance_modals)
    modal_timer.start()
    QTest.mouseClick(window.training_page.package_button, Qt.LeftButton)
    _wait(lambda: route['preview'] and any(
        isinstance(dialog, TrainingExecutionSetupDialog)
        for dialog in controller.open_reviews()), qt_test_scope, seconds=30)
    assert qualification_checks
    preparation = next(dialog for dialog in controller.open_reviews()
                       if isinstance(dialog, TrainingExecutionSetupDialog))
    pending_output = tmp_path / 'chosen-output'
    preparation.run_name.setText('hero-training-run')
    preparation.output_root.setText(str(pending_output))
    original = preparation._request_snapshot()
    capture('04_pending_run', preparation, 940, 760)
    QTest.mouseClick(preparation.saved_setup_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: preparation._task is None)
    assert 'Open Trainer Setup' in preparation.status.text()
    capture('05_missing_selection', preparation, 940, 760)
    QTest.mouseClick(preparation.open_trainer_setup_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: getattr(window.setup_page, '_trainer_setup_dialog', None) is not None)
    setup = window.setup_page._trainer_setup_dialog
    assert setup.return_preparation_button.isVisible()
    assert setup.advanced_button.text() == 'Choose Existing Trainer…'
    capture('06_trainer_setup', setup, 940, 760)
    QTest.mouseClick(setup.advanced_button, Qt.LeftButton)
    assert setup.tabs.currentIndex() == 1 and setup.advanced_tasks.currentRow() == 0
    assert setup.existing_button.isVisible() and setup.manual_button.isVisible()
    capture('06b_existing_or_manual', setup, 940, 760)
    QTest.mouseClick(setup.return_preparation_button, Qt.LeftButton)
    assert preparation.isVisible() and preparation._request_snapshot() == original
    assert not preparation.prepare_button.isEnabled()
    assert not (tmp_path / 'user' / 'training-setup.json').exists()
    capture('07_returned_pending_run', preparation, 940, 760)
    setup.reject()
    preparation.reject()
    window.close()
    if capture_root:
        assert all(not report['issues'] for report in captures), [
            (report['name'], report['issues']) for report in captures if report['issues']]


def test_simulated_health_then_saved_setup_returns_to_pending_sdxl_run(
        qt_test_scope, jobs, tmp_path, monkeypatch):
    import os
    from core import paths
    from core.training_setup_selection import TrainingSetupSelectionService
    from core.trainer_environment import TrainerGeneration, TrainerHealth, TrainerEnvironmentStatus
    from qt_app import training_setup_queue_controller as setup_bridge
    from qt_app.training_setup_dialog import TrainingSetupPreview
    from qt_app.training_setup_queue_controller import QueuedTrainerSetup
    from tests.test_training_setup_selection import _inventory, _profile, _software_tree, _tokenizers

    output = os.environ.get('COLLECTIGEN_TRAINER_SAVE_RETURN_CAPTURE_DIR')
    reports = []
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual
        if os.name == 'nt':
            font_root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for name in ('segoeui.ttf', 'segoeuib.ttf'):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont('Segoe UI', 10))
        apply_theme(qt_test_scope.app,
                    os.environ.get('COLLECTIGEN_TRAINER_SAVE_RETURN_THEME', 'dark'), False)
        visual.OUTPUT = claim_output_directory(Path(output))
        def capture(name, widget, width=940, height=760):
            reports.append(visual.capture(qt_test_scope.app, widget, name, width, height))
    else:
        def capture(_name, _widget, _width=940, _height=760):
            return

    software = _software_tree(tmp_path / 'chosen-trainer')
    profile = _profile(software)
    profile_path = tmp_path / 'profile.json'
    _write_json(profile_path, profile.payload())
    tokenizers = tmp_path / 'tokenizers'
    _tokenizers(tokenizers)
    bindings = tuple(_inventory(software / name, tmp_path / 'inventory' / f'{name}.json')
                     for name in ('source', 'environment', 'python'))
    output_root = tmp_path / 'saved-output'
    pending_output = tmp_path / 'pending-output'
    profile_data = tmp_path / 'profile-data'
    monkeypatch.setattr(paths, 'USER_DATA_DIR', profile_data)
    selection_path = profile_data / 'training-setup.json'
    health = TrainerHealth(True, 'Synthetic verified trainer; no native process.')
    generation = TrainerGeneration('', software, profile.sha256, health, 1.0, 'a' * 64)
    result = TrainerEnvironmentStatus('existing', 'healthy', generation)
    reference = {'review_path': str(tmp_path / 'review.json'), 'review_sha256': 'b' * 64}

    class SyntheticController:
        def __init__(self, *_args, **_kwargs): pass
        def supports(self, action): return action == 'existing'
        def prepare(self, action, selected, **_kwargs):
            assert action == 'existing' and selected == str(software)
            return TrainingSetupPreview(
                'existing', 'Review Existing Trainer', 'Synthetic selected software',
                'Synthetic reviewed profile', 'Check this installation',
                reference, True, profile.sha256)
        def apply(self, preview, **_kwargs):
            assert preview.payload == reference
            return QueuedTrainerSetup('existing', 'synthetic-operation', reference,
                                      'Synthetic trainer check queued.')
        def operation(self, identity):
            assert identity == 'synthetic-operation'
            return SimpleNamespace(state='complete', detail='Synthetic trainer verified.', error='')
        def completed(self, pending, **_kwargs):
            assert pending.reference == reference
            return result

    monkeypatch.setattr(setup_bridge, 'TrainerSetupQueueController', SyntheticController)
    monkeypatch.setattr(QFileDialog, 'getExistingDirectory',
                        lambda *_args, **_kwargs: str(software))
    def save_resources(_reference, path, tokens, output, revision, **_kwargs):
        assert _reference == reference and Path(path) == selection_path
        store = TrainingSetupSelectionService(path)
        selected = store.prepare_existing(profile, *bindings, software / 'python/python.exe',
                                          tokens, output)
        return store.save(selected, revision)
    executor = SimpleNamespace(profile=lambda: profile, catalog_path=tmp_path / 'missing-catalog.json',
        managed_root=tmp_path / 'managed', save_resources=save_resources)
    shell = QWidget()
    shell.state = SimpleNamespace(jobs=jobs, setup_queue=SimpleNamespace(trainer_executor=executor))
    shell.setup_page = QWidget(shell)
    qt_test_scope.show(shell)
    shell.setup_page.hide()
    service = Service()
    controller = TrainingWorkflowController(jobs, shell, workflow_factory=lambda: service,
        saved_setup=SavedTrainingSetupResolver(selection_path, profile_path=profile_path))
    preparation = controller.prepare(package(), object(), object())
    preparation.output_root.setText(str(pending_output))
    preparation.run_name.setText('my-pending-run')
    preparation.saved_setup_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert 'Open Trainer Setup' in preparation.status.text()
    capture('01_missing_selection', preparation)
    preparation.open_trainer_setup_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_setup_dialog', None) is not None)
    setup = shell.setup_page._trainer_setup_dialog
    QTest.mouseClick(setup.tabs.tabBar(), Qt.LeftButton,
                     pos=setup.tabs.tabBar().tabRect(1).center())
    assert setup.existing_button.isVisible()
    capture('02_choose_existing', setup)
    setup.existing_button.click()
    settle(qt_test_scope, lambda: setup._task is None and setup.confirm_button.isVisible())
    setup.confirm_button.click()
    settle(qt_test_scope, lambda: setup._task is None and setup.use_button.isVisible())
    capture('03_verified_trainer', setup)
    setup.use_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_resources_dialog', None) is not None)
    resources = shell.setup_page._trainer_resources_dialog
    settle(qt_test_scope, lambda: resources._task is None)
    resources.reject()
    settle(qt_test_scope, lambda: not resources.isVisible())
    assert TrainingSetupSelectionService(selection_path).snapshot()[0] is None
    assert preparation.isVisible() and preparation.run_name.text() == 'my-pending-run'
    assert 'Trainer Setup was not saved' in preparation.saved_setup_status.text()
    assert preparation.status.text() == 'Setup not saved'
    capture('04_cancelled_return', preparation)
    preparation.open_trainer_setup_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_setup_dialog', None) is not setup)
    setup = shell.setup_page._trainer_setup_dialog
    QTest.mouseClick(setup.tabs.tabBar(), Qt.LeftButton,
                     pos=setup.tabs.tabBar().tabRect(1).center())
    setup.existing_button.click()
    settle(qt_test_scope, lambda: setup._task is None and setup.confirm_button.isVisible())
    setup.confirm_button.click()
    settle(qt_test_scope, lambda: setup._task is None and setup.use_button.isVisible())
    setup.use_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_resources_dialog', None) is not resources)
    resources = shell.setup_page._trainer_resources_dialog
    settle(qt_test_scope, lambda: resources._task is None)
    resources.fields['tokenizers'].setText(str(tokenizers))
    resources.fields['output'].setText(str(output_root))
    assert TrainingSetupSelectionService(selection_path).snapshot()[0] is None
    capture('05_save_resources', resources, 780, 350)
    resources.save_button.click()
    settle(qt_test_scope, lambda: resources._task is None and not resources.isVisible())
    settle(qt_test_scope, lambda: 'Trainer Setup was saved' in preparation.saved_setup_status.text())
    assert preparation.status.text() == 'Setup saved'
    assert preparation.isVisible() and preparation.run_name.text() == 'my-pending-run'
    assert preparation.output_root.text() == str(pending_output)
    assert TrainingSetupSelectionService(selection_path).snapshot()[0] is not None
    assert not service.calls
    qt_test_scope.settle(2)
    capture('06_saved_return', preparation)
    preparation.saved_setup_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert preparation.source_root.text() == str(software / 'source')
    assert preparation.output_root.text() == str(pending_output)
    assert preparation.run_name.text() == 'my-pending-run'
    capture('07_loaded_trainer', preparation)
    preparation.prepare_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert preparation.review_button.isVisible() and not preparation.prepare_button.isVisible()
    assert service.calls[0][3]['run_name'] == 'my-pending-run'
    capture('08_ready_to_review', preparation)
    preparation.reject()
    if output:
        assert all(not report['issues'] for report in reports), [
            (report['name'], report['issues']) for report in reports if report['issues']]


def test_missing_saved_trainer_routes_to_setup_and_returns_to_same_preparation(
        qt_test_scope, jobs, tmp_path):
    import os
    output = os.environ.get('COLLECTIGEN_TRAINER_RETURN_CAPTURE_DIR')
    reports = []
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual
        if os.name == 'nt':
            font_root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for name in ('segoeui.ttf', 'segoeuib.ttf'):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont('Segoe UI', 10))
        apply_theme(qt_test_scope.app, os.environ.get('COLLECTIGEN_TRAINER_RETURN_THEME', 'dark'), False)
        visual.OUTPUT = claim_output_directory(Path(output))
        def capture(name, widget):
            reports.append(visual.capture(qt_test_scope.app, widget, name, 940, 760))
    else:
        def capture(_name, _widget):
            return
    source, profile = make_software(tmp_path)
    profile_path = tmp_path / 'profile.json'
    _write_json(profile_path, profile.payload())
    executor = TrainerSetupExecutor(
        jobs, tmp_path / 'trainer-store', profile_path=profile_path,
        catalog_path=tmp_path / 'missing.json', source_root=source)
    state = SimpleNamespace(
        jobs=jobs, setup_queue=SimpleNamespace(trainer_executor=executor))
    shell = QWidget()
    shell.state = state
    shell.setup_page = QWidget(shell)
    qt_test_scope.show(shell)
    shell.setup_page.hide()  # Training is active; Setup is not the current page.
    service = Service()
    saved = SavedSetup(saved_request(tmp_path))
    saved.error = 'Choose a trainer and local resources in Setup first.'
    controller = TrainingWorkflowController(
        jobs, shell, workflow_factory=lambda: service,
        saved_setup=saved)
    preparation = controller.prepare(package(), object(), object())
    preparation.output_root.setText(str(tmp_path / 'chosen-output'))
    preparation.run_name.setText('pending-run')
    original = preparation._request_snapshot()
    assert not preparation.prepare_button.isEnabled()
    capture('01_preparation', preparation)
    preparation.saved_setup_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert 'Open Trainer Setup' in preparation.status.text()
    capture('02_missing_setup', preparation)
    preparation.open_trainer_setup_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_setup_dialog', None) is not None)
    setup = shell.setup_page._trainer_setup_dialog
    assert setup.isVisible()
    assert setup.return_preparation_button.isVisible()
    capture('03_trainer_setup', setup)
    setup.return_preparation_button.click()
    assert preparation.isVisible() and preparation._request_snapshot() == original
    assert not preparation.prepare_button.isEnabled()
    capture('04_returned_preparation', preparation)
    assert not service.calls and not executor.root.exists()
    # Simulate a separately verified Setup selection becoming available. Only
    # the user's explicit Use action may apply it to the still-open run draft.
    saved.error = ''
    preparation.saved_setup_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert preparation.output_root.text() == str(tmp_path / 'chosen-output')
    assert preparation.run_name.text() == 'pending-run'
    assert preparation.source_root.text() == saved.request['source_root']
    assert preparation.prepare_button.isEnabled() and not service.calls
    capture('05_loaded_without_clobber', preparation)
    preparation.tabs.setCurrentIndex(1)
    assert preparation.source_root.isVisible()
    preparation.tabs.setCurrentIndex(0)
    preparation.prepare_button.click()
    settle(qt_test_scope, lambda: preparation._task is None)
    assert service.calls and service.calls[0][3]['run_name'] == 'pending-run'
    assert service.calls[0][3]['output_root'] == str(tmp_path / 'chosen-output')
    assert preparation.review_button.isVisible() and preparation.review_button.isEnabled()
    assert not preparation.prepare_button.isVisible()
    capture('06_prepared_for_review', preparation)
    setup.reject()
    preparation.reject()
    if output:
        assert all(not report['issues'] for report in reports), [
            (report['name'], report['issues']) for report in reports if report['issues']]


def test_anima_missing_saved_trainer_returns_to_same_pending_review(
        qt_test_scope, jobs, tmp_path):
    import os
    output = os.environ.get('COLLECTIGEN_ANIMA_RETURN_CAPTURE_DIR')
    reports = []
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        import qt_visual_test as visual
        if os.name == 'nt':
            font_root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for name in ('segoeui.ttf', 'segoeuib.ttf'):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont('Segoe UI', 10))
        apply_theme(qt_test_scope.app,
            os.environ.get('COLLECTIGEN_ANIMA_RETURN_THEME', 'dark'), False)
        visual.OUTPUT = claim_output_directory(Path(output))
        def capture(name, widget):
            reports.append(visual.capture(qt_test_scope.app, widget, name, 940, 760))
    else:
        def capture(_name, _widget):
            return
    source, profile = make_software(tmp_path)
    profile_path = tmp_path / 'profile.json'
    _write_json(profile_path, profile.payload())
    executor = TrainerSetupExecutor(jobs, tmp_path / 'trainer-store',
        profile_path=profile_path, catalog_path=tmp_path / 'missing.json', source_root=source)
    shell = QWidget()
    shell.state = SimpleNamespace(jobs=jobs,
        setup_queue=SimpleNamespace(trainer_executor=executor))
    shell.setup_page = QWidget(shell)
    qt_test_scope.show(shell)
    shell.setup_page.hide()
    controller = TrainingWorkflowController(jobs, shell,
        saved_setup=SavedTrainingSetupResolver(
            tmp_path / 'missing-selection.json', profile_path=profile_path))
    registry = SimpleNamespace(snapshot=lambda: ({}, '1' * 64))
    review = controller.prepare(anima_package(tmp_path), registry, None)
    review.run_name.setText('pending-anima-run')
    review.fields['output_root'].setText(str(tmp_path / 'chosen-output'))
    before = (review.run_name.text(), review.fields['output_root'].text())
    assert review.sections.tabText(review.sections.currentIndex()) == 'Local Setup'
    capture('01_anima_setup', review)
    review.saved_button.click()
    settle(qt_test_scope, lambda: review._task is None)
    assert 'Open Trainer Setup' in review.status.text()
    assert 'Open Trainer Setup' in review.setup_guidance.text()
    assert review.setup_guidance.isVisible()
    assert not review.fields['source_root'].isVisible()
    assert not review.preview_button.isEnabled()
    assert review.open_trainer_setup_button.isEnabled()
    assert not review.prepare_button.isEnabled() and not review.start_button.isEnabled()
    capture('02_missing_setup', review)
    review.open_trainer_setup_button.click()
    settle(qt_test_scope, lambda: getattr(shell.setup_page, '_trainer_setup_dialog', None) is not None)
    setup = shell.setup_page._trainer_setup_dialog
    assert setup.return_preparation_button.isVisible()
    capture('03_trainer_setup', setup)
    setup.return_preparation_button.click()
    assert review.isVisible()
    assert (review.run_name.text(), review.fields['output_root'].text()) == before
    assert not review.prepare_button.isEnabled() and not review.start_button.isEnabled()
    assert not executor.root.exists()
    capture('04_returned_anima', review)
    setup.reject()
    review.reject()
    if output:
        assert all(not report['issues'] for report in reports), [
            (report['name'], report['issues']) for report in reports if report['issues']]


def test_setup_navigation_loads_profile_in_background_and_preserves_one_dialog(qt_test_scope,jobs,tmp_path):
    source,profile=make_software(tmp_path);profile_path=tmp_path/'profile.json';_write_json(profile_path,profile.payload())
    executor=TrainerSetupExecutor(jobs,tmp_path/'trainer-store',profile_path=profile_path,catalog_path=tmp_path/'missing.json',source_root=source)
    original=executor.profile;threads=[]
    def load():threads.append(get_ident());return original()
    executor.profile=load
    state=SimpleNamespace(jobs=jobs,setup_queue=SimpleNamespace(trainer_executor=executor))
    parent=QWidget();qt_test_scope.show(parent)
    open_trainer_setup(state,parent)
    settle(qt_test_scope,lambda:getattr(parent,'_trainer_setup_dialog',None) is not None and parent._trainer_setup_dialog._task is None)
    dialog=parent._trainer_setup_dialog
    assert threads and threads[0]!=get_ident()
    assert not dialog.managed_button.isEnabled() and dialog.existing_button.isEnabled()
    open_trainer_setup(state,parent);assert parent._trainer_setup_dialog is dialog
    assert not executor.managed_root.exists()
    dialog.reject()


def test_missing_qualified_profile_keeps_manual_without_installation_choices(qt_test_scope,jobs,tmp_path):
    executor=TrainerSetupExecutor(jobs,tmp_path/'trainer-store',profile_path=tmp_path/'missing.json',catalog_path=tmp_path/'catalog.json',source_root=tmp_path/'source')
    state=SimpleNamespace(jobs=jobs,setup_queue=SimpleNamespace(trainer_executor=executor))
    parent=QWidget();qt_test_scope.show(parent)
    open_trainer_setup(state,parent)
    settle(qt_test_scope,lambda:getattr(parent,'_trainer_setup_dialog',None) is not None)
    dialog=parent._trainer_setup_dialog
    assert dialog.manual_button.isEnabled() and not dialog.existing_button.isEnabled() and not dialog.managed_button.isEnabled()
    assert not executor.root.exists();dialog.reject()


def test_resource_choices_are_saved_off_thread_only_after_explicit_confirmation(qt_test_scope,jobs,tmp_path):
    calls=[]
    def save(reference,selection,tokens,output,revision,**kwargs):
        calls.append((get_ident(),reference,tokens,output,revision));return 'f'*64
    executor=SimpleNamespace(save_resources=save)
    value=TrainingSetupResourcesDialog(executor,{'review_path':'generated','review_sha256':'a'*64},tmp_path/'selected.json',jobs,
        default_tokenizers=str(tmp_path/'tokenizers'),default_output=str(tmp_path/'new-output'))
    qt_test_scope.show(value,size=(780,350));settle(qt_test_scope,lambda:value._task is None)
    assert not calls and not (tmp_path/'new-output').exists() and value.save_button.isEnabled()
    value._save();settle(qt_test_scope,lambda:value._task is None)
    assert len(calls)==1 and calls[0][0]!=get_ident() and (tmp_path/'new-output').is_dir()
    assert not value.isVisible()


def test_managed_review_discloses_costs_and_location_before_queue_confirmation(tmp_path):
    _, profile = make_software(tmp_path)
    reference = {'review_path': str(tmp_path / 'review.json'), 'review_sha256': 'a' * 64}
    root = str(tmp_path / 'trainer storage')
    plan = {'download_bytes': 2 * 1024**3, 'license': 'Complete source license\n' * 200}
    value = {'selection': plan, 'storage_budget_bytes': 8 * 1024**3, 'root': root}
    calls = []
    executor = SimpleNamespace(prepare=lambda *args, **kwargs: (reference, value))
    def enqueue(*args):
        calls.append(args)
        return SimpleNamespace(operation=SimpleNamespace(id='queued-review'), message='Queued')
    queue = SimpleNamespace(enqueue_confirmed=enqueue)
    controller = TrainerSetupQueueController(profile, executor, queue, managed_available=True)
    preview = controller.prepare('managed', None, should_cancel=lambda: False, progress=lambda *args: None)
    assert not calls and preview.payload == reference and preview.can_apply
    assert root in preview.summary and '2.00 GiB' in preview.summary and '8.0 GiB' in preview.summary
    assert 'Cost:' in preview.summary and 'no separate estimate' in preview.summary
    assert 'Complete source license' not in preview.summary and 'Complete source license' in preview.details
    pending = controller.apply(preview, should_cancel=lambda: False, progress=lambda *args: None)
    assert len(calls) == 1 and calls[0][2] == reference and pending.reference == reference


def test_setup_reaches_last_retained_trainer_generation_for_review(
        qt_test_scope, tmp_path, monkeypatch):
    import os
    from core.settings import AppSettings
    from qt_app import main_window

    monkeypatch.setenv('TAG_MANAGER_UI_TEST', '1')
    monkeypatch.setattr(main_window, 'USER_DATA_DIR', tmp_path / 'profile')
    source, profile = make_software(tmp_path)
    profile_path = tmp_path / 'trainer-profile.json'
    _write_json(profile_path, profile.payload())
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False), size=(1920, 1080))
    executor = TrainerSetupExecutor(
        window.state.jobs, tmp_path / 'trainer-store', profile_path=profile_path,
        catalog_path=tmp_path / 'missing-catalog.json', source_root=source)
    generation_root = executor.managed_root / 'generations'
    generation_root.mkdir(parents=True)
    for number in range(205):
        (generation_root / f'{number:032x}').mkdir()
    selected_id = f'{204:032x}'
    calls = []
    def prepare(action, selection, **_kwargs):
        calls.append((action, selection))
        return ({'review_path': str(tmp_path / 'review.json'),
                 'review_sha256': 'a' * 64},
                {'selection': selection, 'root': str(executor.managed_root)})
    monkeypatch.setattr(executor, 'prepare', prepare)
    monkeypatch.setattr(window.state.setup_queue, 'trainer_executor', executor)

    output = os.environ.get('COLLECTIGEN_TRAINER_GENERATIONS_CAPTURE_DIR')
    reports = []
    if output:
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        from pathlib import Path
        if os.name == 'nt':
            font_root = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for name in ('segoeui.ttf', 'segoeuib.ttf'):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont('Segoe UI', 10))
        apply_theme(qt_test_scope.app, os.environ.get('COLLECTIGEN_TRAINER_GENERATIONS_THEME', 'dark'), False)
        visual_output = claim_output_directory(Path(output))
        import qt_visual_test as visual
        visual.OUTPUT = visual_output
        def capture(name, widget):
            reports.append(visual.capture(qt_test_scope.app, widget, name,
                                          1920 if widget is window else 940,
                                          1080 if widget is window else 760))
    else:
        def capture(_name, _widget):
            return

    def choose(view, label):
        item = next(view.item(index) for index in range(view.count())
                    if label in view.item(index).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton,
                         pos=view.visualItemRect(item).center())

    choose(window.navigation, 'Setup')
    page = window.setup_page
    choose(page.navigator.section_list, 'Components & Downloads')
    component_tabs = page.component_sections.tabBar()
    QTest.mouseClick(component_tabs, Qt.LeftButton,
                     pos=component_tabs.tabRect(1).center())
    assert page.component_sections.currentIndex() == 1
    assert page.training_setup_button.isVisible()
    capture('01_setup_entry', window)
    QTest.mouseClick(page.training_setup_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: getattr(page, '_trainer_setup_dialog', None) is not None
           and bool(page._trainer_setup_dialog._profile_sha256)
           and page._trainer_setup_dialog._task is None)
    dialog = page._trainer_setup_dialog
    assert dialog.isVisible()
    QTest.mouseClick(dialog.advanced_button, Qt.LeftButton)
    assert dialog.tabs.currentIndex() == 1
    capture('02_advanced_first_page', dialog)
    choose(dialog.advanced_tasks, 'Recovery')
    assert dialog.generation_panel.isVisible() and dialog.rollback_button.isVisible()
    capture('02_recovery', dialog)
    for _ in range(2):
        QTest.mouseClick(dialog.next_generations, Qt.LeftButton)
    assert '201–205' in dialog.generation_page_label.text()
    dialog.generation_picker.setFocus()
    QTest.keyClick(dialog.generation_picker, Qt.Key_End)
    assert dialog.generation_picker.currentData() == selected_id
    assert selected_id in dialog.generation_picker.currentText()
    capture('03_last_generation', dialog)
    assert dialog.rollback_button.isEnabled(), dialog.status.text()
    QTest.mouseClick(dialog.rollback_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: calls and dialog._task is None)
    assert calls == [('rollback', selected_id)]
    assert dialog.confirm_button.isVisible() and dialog.confirm_button.isEnabled()
    assert selected_id in dialog.preview_summary.text()
    capture('04_review_no_apply', dialog)
    QTest.mouseClick(dialog.back_button, Qt.LeftButton)
    QTest.mouseClick(dialog.advanced_button, Qt.LeftButton)
    choose(dialog.advanced_tasks, 'Offline Transfer')
    assert dialog.generation_picker.currentData() == selected_id
    assert dialog.export_button.isVisible() and not dialog.rollback_button.isVisible()
    assert 'awaiting confirmation in Guided setup' in dialog.status.text()
    capture('05_offline_exact_generation', dialog)
    monkeypatch.setattr(QFileDialog, 'getSaveFileName',
                        lambda *_args, **_kwargs: (str(tmp_path / 'trainer-pack.zip'), 'ZIP'))
    QTest.mouseClick(dialog.export_button, Qt.LeftButton)
    settle(qt_test_scope, lambda: len(calls) == 2 and dialog._task is None)
    assert calls[1][0] == 'export' and calls[1][1][0] == selected_id
    assert dialog.confirm_button.isVisible() and dialog.confirm_button.isEnabled()
    assert selected_id in dialog.preview_summary.text()
    assert str(tmp_path / 'trainer-pack.zip') not in dialog.preview_summary.text()
    assert json.dumps(str(tmp_path / 'trainer-pack.zip'))[1:-1] in dialog.preview_detail.toPlainText()
    capture('06_export_review_no_apply', dialog)
    dialog.reject()
    assert len(calls) == 2
    if output:
        assert all(not report['issues'] for report in reports), [
            (report['name'], report['issues']) for report in reports if report['issues']
        ]
