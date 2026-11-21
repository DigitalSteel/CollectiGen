"""The visible Training -> Dataset -> Training route reloads saved collections."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest


def _wait(predicate, scope, seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        scope.settle(2)
        if predicate():
            return
        time.sleep(.005)
    assert predicate()


def _navigate(window, label):
    item = next(window.navigation.item(index) for index in range(window.navigation.count())
                if window.navigation.item(index).text() == label)
    window.navigation.scrollToItem(item)
    QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                     pos=window.navigation.visualItemRect(item).center())


def test_create_collection_from_training_returns_to_saved_row(monkeypatch, tmp_path, qt_test_scope):
    from core import paths
    from core import settings as settings_module
    from core.settings import AppSettings
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(dataset_page, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    monkeypatch.setattr(dataset_page, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.save(settings_path)
    capture_dir = os.environ.get("COLLECTIGEN_TRAINING_EMPTY_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        app = qt_test_scope.app
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = claim_output_directory(Path(capture_dir))
        visual.OUTPUT = output

    def capture(widget, name, width=1920, height=1080):
        if capture_dir:
            reports.append(visual.capture(qt_test_scope.app, widget, name, width, height))

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080))
    _navigate(window, "Training")
    _wait(lambda: hasattr(window, "training_page") and window.training_page._loaded, qt_test_scope)
    page = window.training_page
    assert page.empty.isVisible()
    assert page.empty_dataset_button.isVisible()
    assert not page.dataset_button.isVisible()
    capture(window, "training_no_collections")
    QTest.mouseClick(page.empty_dataset_button, Qt.LeftButton)
    _wait(lambda: hasattr(window, "dataset_page") and
          getattr(window.dataset_page, "_concept_group_dialog", None) is not None, qt_test_scope)
    dialog = window.dataset_page._concept_group_dialog
    assert dialog.isVisible()
    capture(dialog, "dataset_collection_editor", 900, 700)
    _wait(lambda: dialog._pending is None and dialog.new_button.isEnabled(), qt_test_scope)
    QTest.mouseClick(dialog.new_button, Qt.LeftButton)
    QTest.mouseClick(dialog.name, Qt.LeftButton)
    QTest.keyClicks(dialog.name, "First training collection")
    assert dialog.name.text() == "First training collection"
    assert dialog.save_button.isVisible() and dialog.save_button.isEnabled(), dialog.status.text()
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    try:
        _wait(lambda: dialog._pending is None and not dialog._new_group, qt_test_scope)
    except AssertionError:
        raise AssertionError((dialog.status.text(), dialog._pending, dialog._new_group)) from None
    dialog.close()
    _navigate(window, "Training")
    _wait(lambda: page._task is None and page.items.topLevelItemCount() == 1, qt_test_scope)
    assert page.items.topLevelItem(0).text(0) == "First training collection"
    assert not page.empty.isVisible()
    assert page.dataset_button.isVisible()
    capture(window, "training_saved_collection")
    page.items.setCurrentItem(page.items.topLevelItem(0))
    assert page.open_button.text() == "Add Images in Dataset…"
    assert "select images" in page.scope.text()
    QTest.mouseClick(page.open_button, Qt.LeftButton)
    _wait(lambda: window.navigation.currentItem().text() == "Dataset", qt_test_scope)
    _navigate(window, "Training")
    _wait(lambda: page._task is None and page.items.topLevelItemCount() == 1, qt_test_scope)
    assert page.items.currentItem().text(0) == "First training collection"
    if capture_dir:
        assert len(reports) == 3 and all(not report["issues"] for report in reports)
        (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")


def test_collection_members_to_saved_training_draft_visible_route(monkeypatch, tmp_path, qt_test_scope):
    import hashlib
    import json
    import os
    from pathlib import Path

    from PIL import Image
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QAbstractButton, QDialogButtonBox, QInputDialog, QLineEdit

    from core import ImageRecord, TrainingPlanDraftError, TrainingPlanDraftStore, paths
    from core.concept_groups import ConceptGroupStore
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from core import settings as settings_module
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateGoalDialog, TrainingConfigurationDialog,
        TrainingRecommendationRestoreDialog,
    )

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(dataset_page, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    monkeypatch.setattr(dataset_page, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    library = tmp_path / "synthetic-library"
    library.mkdir()
    image_path = library / "hero.png"
    Image.new("RGB", (1024, 1024), "black").save(image_path)
    record = ImageRecord(image_path)
    record.annotation.sdxl_tags = ["hero"]
    record.modified = True
    record.save_sidecar(force=True)
    profile = LibraryProfile.create("Synthetic Training Images", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.save(settings_path)

    capture_root = os.environ.get("COLLECTIGEN_TRAINING_COLLECTION_CAPTURE_DIR")
    captures = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence, claim_output_directory
        from version import VERSION

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = claim_output_directory(Path(capture_root))
        visual.OUTPUT = output

    def capture(widget, name, width=1920, height=1080):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, widget, name, width, height))

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False),
                                size=(1920, 1080))
    _navigate(window, "Training")
    _wait(lambda: window.training_page._loaded, qt_test_scope)
    training = window.training_page
    capture(window, "01_training_empty")
    QTest.mouseClick(training.dataset_button, Qt.LeftButton)
    _wait(lambda: getattr(window.dataset_page, "_concept_group_dialog", None) is not None,
          qt_test_scope)
    dialog = window.dataset_page._concept_group_dialog
    _wait(lambda: dialog._pending is None and dialog.new_button.isEnabled(), qt_test_scope)
    QTest.mouseClick(dialog.new_button, Qt.LeftButton)
    QTest.keyClicks(dialog.name, "Hero study")
    QTest.mouseClick(dialog.save_button, Qt.LeftButton)
    _wait(lambda: dialog._pending is None and not dialog._new_group, qt_test_scope)
    dialog.close()
    _navigate(window, "Training")
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1,
          qt_test_scope)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(training.items.topLevelItem(0)).center())
    assert training.open_button.text() == "Add Images in Dataset…"
    capture(window, "02_collection_needs_images")
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    dataset = window.dataset_page
    refresh = next(button for button in window.findChildren(QAbstractButton)
                   if button.isVisible() and button.text().replace("&", "") == "Refresh Libraries")
    QTest.mouseClick(refresh, Qt.LeftButton)
    _wait(lambda: dataset.dataset is not None and image_path in dataset.dataset.images
          and window._scan_thread is None, qt_test_scope, seconds=30)
    stage = next(index for index in range(dataset.stage_tabs.count())
                 if dataset.stage_tabs.tabData(index) == "partial")
    QTest.mouseClick(dataset.stage_tabs, Qt.LeftButton,
                     pos=dataset.stage_tabs.tabRect(stage).center())
    _wait(lambda: str(image_path) in dataset.cards, qt_test_scope, seconds=30)
    card = dataset.cards[str(image_path)]
    QTest.mouseClick(card.preview, Qt.LeftButton)
    assert image_path in dataset.selected_paths()
    ribbon = window.command_bar.tabs
    training_tab = next(index for index in range(ribbon.count())
                        if ribbon.tabText(index) == "Training")
    QTest.mouseClick(ribbon, Qt.LeftButton, pos=ribbon.tabRect(training_tab).center())
    add_to_collection = next(button for button in window.command_bar.row_widget.findChildren(QAbstractButton)
                             if button.isVisible() and "Add to Collection" in button.text())
    assert add_to_collection.isEnabled()
    capture(window, "03_dataset_selected_image")
    QTest.mouseClick(add_to_collection, Qt.LeftButton)
    _wait(lambda: dataset._concept_group_dialog is not None and
          dataset._concept_group_dialog.isVisible(), qt_test_scope)
    dialog = dataset._concept_group_dialog
    _wait(lambda: dialog._pending is None and dialog.add_button.isVisible(), qt_test_scope)
    assert dialog.add_button.isEnabled()
    QTest.mouseClick(dialog.add_button, Qt.LeftButton)
    _wait(lambda: dialog._pending is None and dialog.members.rowCount() == 1,
          qt_test_scope, seconds=30)
    saved, _revision = ConceptGroupStore(tmp_path / "concept_groups.json").snapshot()
    group = next(iter(saved["groups"].values()))
    assert group["members"][0]["image_sha256"] == hashlib.sha256(image_path.read_bytes()).hexdigest()
    capture(dialog, "04_exact_collection_members", 1040, 760)
    dialog.close()
    _navigate(window, "Training")
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1
          and training.items.topLevelItem(0).data(0, Qt.UserRole).member_count == 1,
          qt_test_scope)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(training.items.topLevelItem(0)).center())
    assert training.open_button.text() == "Prepare Training…"
    capture(window, "05_populated_collection")

    def accept_goal():
        goal = next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget, TrainingCandidateGoalDialog) and widget.isVisible()), None)
        if goal is None:
            return
        QTest.mouseClick(goal.goal_text, Qt.LeftButton)
        QTest.keyClick(goal.goal_text, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(goal.goal_text, "Teach the hero's identity")
        capture(goal, "06_plain_language_goal", 720, 600)
        QTest.mouseClick(goal.continue_button, Qt.LeftButton)
        goal_timer.stop()

    goal_timer = qt_test_scope.own_timer(QTimer())
    goal_timer.setInterval(20)
    goal_timer.timeout.connect(accept_goal)
    goal_timer.start()
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    review = training._review
    assert review.plan.goal.text == "Teach the hero's identity"
    assert len(review.plan.frozen_scope) == 1
    assert review.save_draft_button.isEnabled()
    assert "saved exact snapshot" in review.workflow_context.labels["using"].text()
    assert "concept." not in review.workflow_context.labels["using"].text()
    assert "concept." in review.workflow_context.labels["using"].toolTip()
    assert not review.tabs.isTabVisible(4)
    capture(window, "07_plan_review")
    QTest.mouseClick(review.details_button, Qt.LeftButton)
    assert review.tabs.isTabVisible(4)
    QTest.mouseClick(review.tabs.tabBar(), Qt.LeftButton,
                     pos=review.tabs.tabBar().tabRect(4).center())
    assert group["id"] in review.manifest_preview.toPlainText()
    capture(window, "07_exact_plan_details")
    QTest.mouseClick(review.details_button, Qt.LeftButton)
    assert review.tabs.currentIndex() == 0 and not review.tabs.isTabVisible(4)

    def name_draft():
        prompt = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, QInputDialog) and widget.isVisible()), None)
        if prompt is None:
            return
        name = prompt.findChild(QLineEdit)
        QTest.mouseClick(name, Qt.LeftButton)
        QTest.keyClick(name, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(name, "Hero study draft")
        QTest.mouseClick(prompt.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok), Qt.LeftButton)
        name_timer.stop()

    name_timer = qt_test_scope.own_timer(QTimer())
    name_timer.setInterval(20)
    name_timer.timeout.connect(name_draft)
    name_timer.start()
    real_save = review.draft_store.save_plan
    def fail_readback(*_args, **_kwargs):
        raise TrainingPlanDraftError("Verified read-back failed")
    monkeypatch.setattr(review.draft_store, "save_plan", fail_readback)
    QTest.mouseClick(review.save_draft_button, Qt.LeftButton)
    _wait(lambda: review._draft_save_task is None and "Draft not saved" in review.draft_status.text(),
          qt_test_scope, seconds=30)
    assert review.save_draft_button.isEnabled()
    assert review.draft is None
    assert not TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()
    capture(window, "08_failed_draft_retry")
    monkeypatch.setattr(review.draft_store, "save_plan", real_save)
    name_timer.start()
    QTest.mouseClick(review.save_draft_button, Qt.LeftButton)
    _wait(lambda: review.draft is not None and review._draft_save_task is None,
          qt_test_scope, seconds=30)
    assert review.draft.name == "Hero study draft"
    saved_draft = TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()[0]
    assert saved_draft.fingerprint == review.draft.fingerprint
    assert saved_draft.goal.text == "Teach the hero's identity"
    capture(window, "08_saved_draft")
    QTest.mouseClick(review.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None and training._task is None, qt_test_scope)
    assert training.kind.isEnabled()
    training.kind.setFocus()
    QTest.keyClick(training.kind, Qt.Key_Down)
    assert training.kind.currentData() == "drafts"
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1,
          qt_test_scope)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(training.items.topLevelItem(0)).center())
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    reopened = training._review
    assert reopened.draft.name == "Hero study draft"
    assert reopened.plan.goal.text == "Teach the hero's identity"
    assert len(reopened.plan.frozen_scope) == 1
    assert reopened.draft.fingerprint == saved_draft.fingerprint
    capture(window, "09_reopened_draft")
    setup_tab = reopened.tabs.tabBar()
    QTest.mouseClick(setup_tab, Qt.LeftButton, pos=setup_tab.tabRect(3).center())
    reopened.training_setup_scroll.ensureWidgetVisible(reopened.training_setup)
    caption_row=reopened.training_setup.topLevelItem(2)
    QTest.mouseClick(reopened.training_setup.viewport(), Qt.LeftButton,
                     pos=reopened.training_setup.visualItemRect(caption_row).center())
    assert reopened.training_setup.currentItem() is caption_row
    assert "Canonical captions are preserved" in reopened.training_setup_why.text()
    assert "Review exact package captions" in reopened.training_setup_fix.text()
    assert reopened.configure_button.isVisible() and reopened.configure_button.isEnabled()
    capture(window, "10_training_setup")
    recommended = reopened.plan.configuration
    changed_epochs = recommended.epochs + 1

    def configure(mode):
        def choose_settings():
            config = next((widget for widget in QApplication.topLevelWidgets()
                           if isinstance(widget, TrainingConfigurationDialog) and widget.isVisible()), None)
            if config is None:
                return
            advanced = config.tabs.tabBar()
            QTest.mouseClick(advanced, Qt.LeftButton, pos=advanced.tabRect(1).center())
            QTest.mouseClick(config.epochs, Qt.LeftButton)
            QTest.keyClick(config.epochs, Qt.Key_Up)
            assert config.epochs.value() == changed_epochs
            QTest.mouseClick(config.override_reason.viewport(), Qt.LeftButton)
            QTest.keyClicks(config.override_reason, "Use one more epoch for this reviewed study.")
            capture(config, f"11_expert_{mode}_pending", 800, 700)
            if mode == "cancel":
                button = config.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)
            else:
                assert config.save_button.isEnabled(), config.issue.text()
                button = config.save_button
            config_timer.stop()
            QTest.mouseClick(button, Qt.LeftButton)

        config_timer = qt_test_scope.own_timer(QTimer())
        config_timer.setInterval(20)
        config_timer.timeout.connect(choose_settings)
        config_timer.start()
        QTest.mouseClick(reopened.configure_button, Qt.LeftButton)

    configure("cancel")
    assert reopened.plan.configuration == recommended
    configure("apply")
    assert reopened.plan.configuration.epochs == changed_epochs
    assert "reviewed study" in reopened.plan.configuration.override_reason
    capture(window, "12_expert_applied")
    name_timer.start()
    QTest.mouseClick(reopened.save_draft_button, Qt.LeftButton)
    _wait(lambda: reopened._draft_save_task is None and reopened.draft is not None
          and reopened.draft.fingerprint != saved_draft.fingerprint,
          qt_test_scope, seconds=30)
    expert_saved = TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()[0]
    assert expert_saved.fingerprint == reopened.draft.fingerprint
    assert expert_saved.configuration().epochs == changed_epochs
    QTest.mouseClick(reopened.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None and training._task is None, qt_test_scope)
    training.refresh_button.click()
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1,
          qt_test_scope)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(training.items.topLevelItem(0)).center())
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    expert_reopened = training._review
    assert expert_reopened.draft.fingerprint == expert_saved.fingerprint
    assert expert_reopened.plan.configuration.epochs == changed_epochs
    capture(window, "13_expert_reopened")
    setup_tab = expert_reopened.tabs.tabBar()
    QTest.mouseClick(setup_tab, Qt.LeftButton, pos=setup_tab.tabRect(3).center())

    def restore(mode):
        stage = ["configuration"]
        errors = []
        deadline = time.monotonic() + 15

        def choose_restore():
            config = preview = None
            try:
                config = next((widget for widget in QApplication.topLevelWidgets()
                               if isinstance(widget, TrainingConfigurationDialog) and widget.isVisible()), None)
                preview = next((widget for widget in QApplication.topLevelWidgets()
                                if isinstance(widget, TrainingRecommendationRestoreDialog) and widget.isVisible()), None)
                assert time.monotonic() < deadline, (stage[0], config, preview)
                if stage[0] == "configuration" and config is not None:
                    assert config.restore_recommendation_button.isEnabled(), config.recommendation_status.text()
                    stage[0] = "preview"
                    QTimer.singleShot(0, lambda button=config.restore_recommendation_button:
                                      QTest.mouseClick(button, Qt.LeftButton))
                elif stage[0] == "preview" and preview is not None:
                    assert preview.changes.topLevelItemCount() > 0
                    capture(preview, f"14_restore_{mode}_comparison", 900, 600)
                    stage[0] = "finish"
                    button = (preview.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)
                              if mode == "cancel" else preview.restore_button)
                    QTest.mouseClick(button, Qt.LeftButton)
                elif stage[0] == "finish" and config is not None and preview is None:
                    assert config.configuration().epochs == (
                        changed_epochs if mode == "cancel" else recommended.epochs
                    )
                    button = (config.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel)
                              if mode == "cancel" else config.save_button)
                    stage[0] = "done"
                    restore_timer.stop()
                    QTest.mouseClick(button, Qt.LeftButton)
            except Exception as exc:
                errors.append(f"{stage[0]}: {type(exc).__name__}: {exc}")
                restore_timer.stop()
                if preview is not None:
                    preview.reject()
                if config is not None:
                    config.reject()

        restore_timer = qt_test_scope.own_timer(QTimer())
        restore_timer.setInterval(20)
        restore_timer.timeout.connect(choose_restore)
        restore_timer.start()
        QTest.mouseClick(expert_reopened.configure_button, Qt.LeftButton)
        assert not errors, errors
        assert stage[0] == "done", stage[0]

    restore("cancel")
    assert expert_reopened.plan.configuration.epochs == changed_epochs
    restore("apply")
    assert expert_reopened.plan.configuration.epochs == recommended.epochs
    assert not expert_reopened.plan.configuration.override_reason
    capture(window, "15_recommendation_restored")
    name_timer.start()
    QTest.mouseClick(expert_reopened.save_draft_button, Qt.LeftButton)
    _wait(lambda: expert_reopened._draft_save_task is None
          and expert_reopened.draft.fingerprint != expert_saved.fingerprint,
          qt_test_scope, seconds=30)
    restored_saved = TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()[0]
    assert restored_saved.configuration().epochs == recommended.epochs
    QTest.mouseClick(expert_reopened.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None and training._task is None, qt_test_scope)
    training.refresh_button.click()
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1,
          qt_test_scope)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(training.items.topLevelItem(0)).center())
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    final_review = training._review
    assert final_review.draft.fingerprint == restored_saved.fingerprint
    assert final_review.plan.configuration.epochs == recommended.epochs
    capture(window, "16_restored_reopened")
    QTest.mouseClick(final_review.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None, qt_test_scope)
    if capture_root:
        assert not {item["name"]: item["issues"] for item in captures if item["issues"]}
        evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION,
                                       Path(__file__))
        (output / "report.json").write_text(json.dumps({
            **evidence, "scope": "synthetic Training collection to saved draft",
            "captures": captures,
        }, indent=2), encoding="utf-8")


def test_changed_collection_refreshes_same_selection_before_saved_plan(
    monkeypatch, tmp_path, qt_test_scope,
):
    """The real Training entry refuses stale membership, then visibly recovers."""
    import hashlib
    import json
    import os
    from pathlib import Path
    from threading import Event

    from PIL import Image
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QAbstractButton, QDialogButtonBox, QInputDialog, QLineEdit

    from core import ImageRecord, TrainingPlanDraftStore, paths
    from core.concept_groups import ConceptGroupStore
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from core.training_candidate_selection import TrainingCandidateSelectionService
    from core import settings as settings_module
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.training_candidate_plan_dialog import TrainingCandidateGoalDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(dataset_page, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(paths, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    monkeypatch.setattr(dataset_page, "TRAINING_PLAN_DRAFTS_PATH", tmp_path / "drafts.json")
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    library = tmp_path / "synthetic-library"
    library.mkdir()
    images = (library / "hero.png", library / "hero-expression.png")
    for path, color in zip(images, ("black", "white")):
        Image.new("RGB", (1024, 1024), color).save(path)
        record = ImageRecord(path)
        record.annotation.sdxl_tags = ["hero"]
        record.modified = True
        record.save_sidecar(force=True)
    profile = LibraryProfile.create("Synthetic Training Images", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.save(settings_path)

    store = ConceptGroupStore(tmp_path / "concept_groups.json")
    group = store.create("Hero collection", expected_revision=store.snapshot()[1])

    def member(path):
        return {"library_id": profile.stable_id, "relative_path": path.name,
                "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    store.add_members(group["id"], [member(images[0])], expected_revision=store.snapshot()[1])
    capture_root = os.environ.get("COLLECTIGEN_TRAINING_STALE_CAPTURE_DIR")
    captures = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = Path(capture_root)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, widget, name, 1920, 1080))

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False),
                                size=(1920, 1080))
    _navigate(window, "Dataset")
    refresh_libraries = next(button for button in window.findChildren(QAbstractButton)
                             if button.isVisible() and button.text().replace("&", "") == "Refresh Libraries")
    QTest.mouseClick(refresh_libraries, Qt.LeftButton)
    _wait(lambda: window.dataset_page.dataset is not None
          and all(path in window.dataset_page.dataset.images for path in images)
          and window._scan_thread is None, qt_test_scope, seconds=30)
    _navigate(window, "Training")
    _wait(lambda: window.training_page._loaded and window.training_page._task is None,
          qt_test_scope)
    training = window.training_page
    row = training.items.topLevelItem(0)
    assert row.data(0, Qt.UserRole).member_count == 1
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(row).center())
    assert training.open_button.text() == "Prepare Training…"
    capture(window, "01_original_collection")

    original_resolve = training.catalog.resolve_collection
    entered, release = Event(), Event()

    def held_resolve(*args):
        entered.set()
        assert release.wait(8)
        return original_resolve(*args)

    monkeypatch.setattr(training.catalog, "resolve_collection", held_resolve)
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    assert entered.wait(2)
    assert training.cancel_button.isVisible()
    QTest.mouseClick(training.cancel_button, Qt.LeftButton)
    release.set()
    _wait(lambda: training._task is None and "Prepare Training again" in training.status.text(),
          qt_test_scope)
    assert training._review is None and training.items.currentItem().data(0, Qt.UserRole).key == group["id"]
    capture(window, "01b_cancelled_check")
    monkeypatch.setattr(training.catalog, "resolve_collection", original_resolve)

    # Simulate Dataset or another writer updating the canonical store after
    # Training rendered its snapshot. No source image is changed by Training.
    store.add_members(group["id"], [member(images[1])], expected_revision=store.snapshot()[1])
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._task is None and "Choose Refresh" in training.status.text(),
          qt_test_scope)
    assert training._review is None and not training._planning
    assert not TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()
    assert training.items.currentItem().data(0, Qt.UserRole).member_count == 1
    capture(window, "02_changed_collection_held")

    QTest.mouseClick(training.refresh_button, Qt.LeftButton)
    _wait(lambda: training._task is None and training.items.currentItem() is not None
          and training.items.currentItem().data(0, Qt.UserRole).member_count == 2,
          qt_test_scope)
    assert training.items.currentItem().data(0, Qt.UserRole).key == group["id"]
    assert "2 saved images" in training.scope.text()
    capture(window, "03_refreshed_same_collection")

    def accept_goal():
        goal = next((widget for widget in QApplication.topLevelWidgets()
                     if isinstance(widget, TrainingCandidateGoalDialog) and widget.isVisible()), None)
        if goal is None:
            return
        QTest.mouseClick(goal.goal_text, Qt.LeftButton)
        QTest.keyClicks(goal.goal_text, "Teach the hero's identity")
        QTest.mouseClick(goal.continue_button, Qt.LeftButton)
        goal_timer.stop()

    goal_timer = qt_test_scope.own_timer(QTimer())
    goal_timer.setInterval(20)
    goal_timer.timeout.connect(accept_goal)

    original_plan = TrainingCandidateSelectionService.plan
    planned, deliver = Event(), Event()

    def hold_finished_plan(service, *args, **kwargs):
        plan = original_plan(service, *args, **kwargs)
        planned.set()
        assert deliver.wait(8)
        return plan

    monkeypatch.setattr(TrainingCandidateSelectionService, "plan", hold_finished_plan)
    goal_timer.start()
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: planned.is_set() and training.cancel_training_button.isVisible(),
          qt_test_scope, seconds=30)
    assert window.dataset_page._training_candidate_task is not None
    QTest.mouseClick(training.cancel_training_button, Qt.LeftButton)
    assert window.dataset_page._training_candidate_task.is_cancelled()
    deliver.set()
    _wait(lambda: window.dataset_page._training_candidate_task is None
          and not training._planning and "cancelled safely" in training.status.text(),
          qt_test_scope, seconds=30)
    assert training._review is None and training.open_button.isEnabled()
    assert "Choose Prepare Training again to retry" in training.status.text()
    assert training.items.currentItem().data(0, Qt.UserRole).key == group["id"]
    assert not TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()
    capture(window, "03b_cancelled_finished_plan")
    monkeypatch.setattr(TrainingCandidateSelectionService, "plan", original_plan)

    goal_timer.start()
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    review = training._review
    assert len(review.plan.frozen_scope) == 2
    capture(window, "04_current_plan")
    QTest.mouseClick(review.details_button, Qt.LeftButton)
    QTest.mouseClick(review.tabs.tabBar(), Qt.LeftButton,
                     pos=review.tabs.tabBar().tabRect(4).center())
    assert group["id"] in review.manifest_preview.toPlainText()
    capture(window, "05_exact_membership")

    def name_draft():
        prompt = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, QInputDialog) and widget.isVisible()), None)
        if prompt is None:
            return
        name = prompt.findChild(QLineEdit)
        QTest.mouseClick(name, Qt.LeftButton)
        QTest.keyClicks(name, "Hero refreshed draft")
        QTest.mouseClick(prompt.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok), Qt.LeftButton)
        name_timer.stop()

    name_timer = qt_test_scope.own_timer(QTimer())
    name_timer.setInterval(20)
    name_timer.timeout.connect(name_draft)
    name_timer.start()
    QTest.mouseClick(review.save_draft_button, Qt.LeftButton)
    _wait(lambda: review._draft_save_task is None and review.draft is not None,
          qt_test_scope, seconds=30)
    saved = TrainingPlanDraftStore(tmp_path / "drafts.json").all_drafts()[0]
    assert saved.candidate_count == 2
    assert saved.fingerprint == review.draft.fingerprint
    QTest.mouseClick(review.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None and training._task is None, qt_test_scope)
    training.kind.setFocus()
    QTest.keyClick(training.kind, Qt.Key_Down)
    assert training.kind.currentData() == "drafts"
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1
          and training.items.topLevelItem(0).data(0, Qt.UserRole).key == saved.draft_id,
          qt_test_scope)
    row = training.items.topLevelItem(0)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(row).center())
    assert training.open_button.isEnabled() and training.open_button.text() == "Resume Draft…"
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    try:
        _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    except AssertionError:
        raise AssertionError((training.status.text(), training._planning,
                              training._task, training.kind.currentData())) from None
    reopened = training._review
    assert reopened.draft.fingerprint == saved.fingerprint
    assert len(reopened.plan.frozen_scope) == 2
    capture(window, "06_saved_reopened")
    QTest.mouseClick(reopened.close_button, Qt.LeftButton)
    _wait(lambda: training._review is None, qt_test_scope)
    if capture_root:
        assert not {item["name"]: item["issues"] for item in captures if item["issues"]}
        (output / "report.json").write_text(json.dumps({"captures": captures}, indent=2),
                                              encoding="utf-8")


def test_saved_draft_package_preview_cancel_build_reopen_and_recover(
    monkeypatch, tmp_path, qt_test_scope,
):
    """Visible Training actions retain the draft through cancellation and recovery."""
    import json
    import os
    from pathlib import Path
    from threading import Event

    from PIL import Image
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QAbstractButton, QDialogButtonBox, QFileDialog

    from core import (
        ImageRecord, LibraryImageIdentity, TagDatabase, TrainingCandidateSelectionService,
        TrainingGoal, TrainingPackageService, TrainingPermissionDisposition,
        TrainingPlanDraftStore, paths,
    )
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from core import settings as settings_module
    from qt_app import dataset_page
    from qt_app.main_window import TagManagerWindow
    from qt_app.training_package_dialog import (
        TrainingPackageDestinationDialog, TrainingPackagePlanDialog,
        TrainingPackageResultDialog,
    )

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(paths, "USER_DATA_DIR", tmp_path)
    monkeypatch.setattr(dataset_page, "USER_DATA_DIR", tmp_path)
    drafts_path = tmp_path / "drafts.json"
    monkeypatch.setattr(paths, "TRAINING_PLAN_DRAFTS_PATH", drafts_path)
    monkeypatch.setattr(dataset_page, "TRAINING_PLAN_DRAFTS_PATH", drafts_path)
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(settings_module, "DEFAULT_SETTINGS_PATH", settings_path)
    library = tmp_path / "synthetic-library"
    library.mkdir()
    image = library / "hero.png"
    Image.new("RGB", (1024, 1024), "black").save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero", "portrait"]
    record.modified = True
    record.save_sidecar(force=True)
    profile = LibraryProfile.create("Synthetic Training Images", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.save(settings_path)

    service = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))
    plan = service.plan(
        (image,), TrainingGoal(
            "Teach hero", kind="character", base_model_id="sha256:" + "a" * 64,
        ), identities={image: LibraryImageIdentity(profile.stable_id, image.name)},
    )
    plan = service.apply_permission_disposition(
        plan, TrainingPermissionDisposition("proceed", "Reviewed synthetic scope.", True),
    )
    assert plan.package_ready
    saved = TrainingPlanDraftStore(drafts_path).save_plan(plan, "Ready hero draft").draft
    before_draft = drafts_path.read_bytes()
    exports = tmp_path / "exports"
    exports.mkdir()
    destination = exports / "hero-package"
    route = {"phase": "build"}
    route_errors = []

    capture_root = os.environ.get("COLLECTIGEN_TRAINING_PACKAGE_CAPTURE_DIR")
    captures = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme

        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(fonts / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, "dark", False)
        output = Path(capture_root)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            captures.append(visual.capture(qt_test_scope.app, widget, name, 1920, 1080))

    window = qt_test_scope.show(
        TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080),
    )
    _navigate(window, "Dataset")
    refresh = next(button for button in window.findChildren(QAbstractButton)
                   if button.isVisible() and button.text().replace("&", "") == "Refresh Libraries")
    QTest.mouseClick(refresh, Qt.LeftButton)
    _wait(lambda: window.dataset_page.dataset is not None
          and image in window.dataset_page.dataset.images
          and window._scan_thread is None, qt_test_scope, seconds=30)
    _navigate(window, "Training")
    training = window.training_page
    _wait(lambda: training._loaded and training._task is None, qt_test_scope)
    training.kind.setFocus()
    QTest.keyClick(training.kind, Qt.Key_Down)
    assert training.kind.currentData() == "drafts"
    _wait(lambda: training._task is None and training.items.topLevelItemCount() == 1,
          qt_test_scope)
    row = training.items.topLevelItem(0)
    QTest.mouseClick(training.items.viewport(), Qt.LeftButton,
                     pos=training.items.visualItemRect(row).center())
    assert row.data(0, Qt.UserRole).key == saved.draft_id
    assert training.open_button.text() == "Resume Draft…"
    capture(window, "01_saved_draft_selected")

    def choose_destination():
        dialog = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, TrainingPackageDestinationDialog) and widget.isVisible()), None)
        if dialog is None:
            return
        if route["phase"] == "recover":
            if (dialog.parent_folder.text() != str(exports)
                    or dialog.package_name.text() != destination.name):
                route_errors.append(("destination",dialog.parent_folder.text(),dialog.package_name.text()))
                dialog.reject(); destination_timer.stop()
                return
        else:
            dialog.parent_folder.setText(str(exports))
            dialog.package_name.setText(destination.name)
        assert dialog.preview_button.isEnabled()
        QTest.mouseClick(dialog.preview_button, Qt.LeftButton)
        destination_timer.stop()

    destination_timer = qt_test_scope.own_timer(QTimer())
    destination_timer.setInterval(20)
    destination_timer.timeout.connect(choose_destination)

    original_preview = TrainingPackageService.preview
    previewed, release = Event(), Event()

    def hold_finished_preview(package_service, *args, **kwargs):
        preview = original_preview(package_service, *args, **kwargs)
        assert preview.ready, preview.issues
        previewed.set()
        assert release.wait(8)
        return preview

    monkeypatch.setattr(TrainingPackageService, "preview", hold_finished_preview)
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    assert training._review.plan.package_ready
    destination_timer.start()
    QTest.mouseClick(training._review.package_button, Qt.LeftButton)
    _wait(lambda: previewed.is_set() and training.cancel_training_button.isVisible(),
          qt_test_scope, seconds=30)
    assert window.dataset_page._training_package_stage == "preview"
    QTest.mouseClick(training.cancel_training_button, Qt.LeftButton)
    assert window.dataset_page._training_package_task.is_cancelled()
    release.set()
    _wait(lambda: window.dataset_page._training_package_task is None
          and not training._planning, qt_test_scope, seconds=30)
    assert training._review is None
    assert window.dataset_page._training_package_plan is None
    assert training.items.currentItem().data(0, Qt.UserRole).key == saved.draft_id
    assert "Choose Retry Package Preview" in training.status.text()
    assert training.retry_package_button.isVisible() and training.retry_package_button.isEnabled()
    assert training.retry_package_button.property("primary") is True
    assert training.open_button.property("primary") is False
    assert before_draft == drafts_path.read_bytes() and not destination.exists()
    assert not any(isinstance(widget, TrainingPackagePlanDialog) and widget.isVisible()
                   for widget in QApplication.topLevelWidgets())
    capture(window, "02_cancelled_preview")
    monkeypatch.setattr(TrainingPackageService, "preview", original_preview)

    reviews = []
    results = []

    def build_review():
        dialog = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, TrainingPackagePlanDialog) and widget.isVisible()), None)
        if dialog is None:
            return
        if dialog.plan.destination != destination or (route["phase"] != "recover" and not dialog.plan.ready):
            route_errors.append(("preview",dialog.plan.destination,dialog.plan.ready,route["phase"]))
            dialog.reject(); review_timer.stop()
            return
        reviews.append(dialog.plan)
        capture(dialog, "09_exact_recovery_plan" if route["phase"] == "recover" else "03_exact_package_review")
        if route["phase"] == "recover":
            if dialog.recovery_receipt != interrupted.recovery_receipt or not dialog.recover_button.isEnabled():
                route_errors.append(("review",dialog.recovery_receipt,dialog.recover_button.isEnabled()))
                dialog.reject(); review_timer.stop()
                return
            QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
            route["phase"] = "recovered"
            review_timer.stop()
            return
        if dialog.privacy_confirmation is not None:
            QTest.mouseClick(dialog.privacy_confirmation, Qt.LeftButton)
        assert dialog.build_button.isEnabled()
        QTest.mouseClick(dialog.build_button, Qt.LeftButton)
        review_timer.stop()

    def close_result():
        dialog = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, TrainingPackageResultDialog) and widget.isVisible()), None)
        if dialog is None:
            return
        if route["phase"] not in ("interrupted", "finder"):
            assert dialog.result.verification is not None and dialog.result.verification.valid
        results.append(dialog.result)
        capture(dialog, {
            "build": "04_package_result" if len(results) == 1 else "05_reopened_result",
            "interrupted": "06_interrupted_package",
            "finder": "07_find_matching_draft",
            "recovered": "10_recovered_package",
        }[route["phase"]])
        if len(results)==1:
            QTest.mouseClick(dialog.details_button, Qt.LeftButton)
            assert dialog.details_panel.isVisible()
            capture(dialog, "04b_package_result_details")
        if route["phase"] == "finder":
            if not dialog.find_draft_button.isEnabled():
                route_errors.append(("finder",dialog.result.status,dialog.result.recovery_phase))
                dialog.reject(); result_timer.stop()
                return
            QTest.mouseClick(dialog.find_draft_button, Qt.LeftButton)
        else:
            QTest.mouseClick(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
        result_timer.stop()

    review_timer = qt_test_scope.own_timer(QTimer())
    review_timer.setInterval(20)
    review_timer.timeout.connect(build_review)
    result_timer = qt_test_scope.own_timer(QTimer())
    result_timer.setInterval(20)
    result_timer.timeout.connect(close_result)
    review_timer.start()
    result_timer.start()
    QTest.mouseClick(training.retry_package_button, Qt.LeftButton)
    _wait(lambda: len(results) == 1 and window.dataset_page._training_package_task is None
          and not training._planning, qt_test_scope, seconds=30)
    assert reviews and results[0].status == "created"
    assert destination.is_dir() and results[0].verification.destination == destination
    assert before_draft == drafts_path.read_bytes()
    assert not training.retry_package_button.isVisible()
    assert training.open_button.property("primary") is True

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(destination))
    result_timer.start()
    QTest.mouseClick(training.package_button, Qt.LeftButton)
    _wait(lambda: len(results) == 2 and window.dataset_page._training_package_task is None
          and not training._planning, qt_test_scope, seconds=30)
    assert results[1].status == "current"
    assert results[1].verification.package_fingerprint == results[0].verification.package_fingerprint

    from core import training_package as package_module
    original_rename = package_module._rename_directory_no_replace
    def interrupt_promotion(*_args):
        raise OSError("Synthetic promotion interruption")
    monkeypatch.setattr(package_module,"_rename_directory_no_replace",interrupt_promotion)
    destination = exports / "hero-interrupted"
    route["phase"] = "interrupted"
    destination_timer.start(); review_timer.start(); result_timer.start()
    QTest.mouseClick(training.open_button, Qt.LeftButton)
    _wait(lambda: training._review is not None, qt_test_scope, seconds=30)
    QTest.mouseClick(training._review.package_button, Qt.LeftButton)
    _wait(lambda: len(results) == 3 and window.dataset_page._training_package_task is None
          and not training._planning, qt_test_scope, seconds=30)
    assert results[2].status == "recovery_required"
    interrupted = results[2]
    assert interrupted.recovery_receipt is not None and not destination.exists()
    monkeypatch.setattr(package_module,"_rename_directory_no_replace",original_rename)

    route["phase"] = "finder"
    monkeypatch.setattr(QFileDialog,"getExistingDirectory",lambda *_:str(exports))
    QTest.mouseClick(training.package_recovery_button, Qt.LeftButton)
    finder = training._recovery_finder
    assert finder is not None and finder.isVisible()
    QTest.mouseClick(finder.folder_button, Qt.LeftButton)
    _wait(lambda: training._task is None and finder.items.topLevelItemCount() == 1,
          qt_test_scope, seconds=30)
    result_timer.start()
    QTest.mouseClick(finder.review_button, Qt.LeftButton)
    _wait(lambda: len(results)==4 and window.dataset_page._training_package_task is None,
          qt_test_scope,seconds=30)
    staged_manifest=results[3].verification.manifest["candidate_plan"]
    assert saved.plan_manifest != staged_manifest
    _wait(lambda: training._task is None and training.items.topLevelItemCount()==1
          and training.kind.currentData()=="drafts",qt_test_scope,seconds=30)
    assert training.items.topLevelItem(0).data(0,Qt.UserRole).key == saved.draft_id
    assert training.all_drafts_button.isVisible()
    capture(window,"08_matching_saved_draft")

    route["phase"] = "recover"
    row = training.items.topLevelItem(0)
    QTest.mouseClick(training.items.viewport(),Qt.LeftButton,
                     pos=training.items.visualItemRect(row).center())
    destination_timer.start(); review_timer.start(); result_timer.start()
    QTest.mouseClick(training.open_button,Qt.LeftButton)
    _wait(lambda: training._review is not None,qt_test_scope,seconds=30)
    QTest.mouseClick(training._review.package_button,Qt.LeftButton)
    _wait(lambda: len(results) == 5 and window.dataset_page._training_package_task is None
          and not training._planning or bool(route_errors),qt_test_scope,seconds=30)
    assert not route_errors,route_errors
    assert results[4].status == "recovered" and destination.is_dir()
    assert before_draft == drafts_path.read_bytes()
    if capture_root:
        assert not {item["name"]: item["issues"] for item in captures if item["issues"]}
        (output / "report.json").write_text(json.dumps({"captures": captures}, indent=2),
                                              encoding="utf-8")
