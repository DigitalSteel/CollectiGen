"""Visible Generate history selection keeps result actions on the opened job."""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest


def _click_list(view, label):
    item = next(view.item(index) for index in range(view.count())
                if view.item(index).text() == label)
    view.scrollToItem(item)
    QTest.mouseClick(view.viewport(), Qt.LeftButton,
                     pos=view.visualItemRect(item).center())


def _until(scope, predicate, seconds=18):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        scope.settle(2)
    assert predicate()


def test_generate_recent_jobs_hold_prior_result_until_selected_job_opens(
        monkeypatch, tmp_path, qt_test_scope):
    from threading import Event
    from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter, digest
    from core.generation_planning import GenerationPlan
    from core.settings import AppSettings
    from qt_app import generation_dialog, generation_workflow, main_window

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
        (_ for _ in ()).throw(AssertionError("History review must not probe a generator")))

    receipts = []
    for name, color in (("First image", "navy"), ("Second image", "olive")):
        image_path = tmp_path / f"{name.replace(' ', '-').lower()}.png"
        Image.new("RGB", (32, 32), color).save(image_path)
        plan = GenerationPlan.create(None).revise({"goal": name, "positive_prompt": name})
        receipts.append({"job_id": name, "state": "verified",
                         "prepared": {"plan": plan.to_dict()},
                         "outputs": [{"path": str(image_path),
                                      "sha256": hashlib.sha256(image_path.read_bytes()).hexdigest()}]})
    by_id = {receipt["job_id"]: receipt for receipt in receipts}
    recover_attempts = []
    verified = []
    task_names = []
    check_started, release_check = Event(), Event()
    task_factory = generation_dialog.CoordinatedCallTask

    def track_task(jobs, name, work, **options):
        task_names.append(name)
        return task_factory(jobs, name, work, **options)

    monkeypatch.setattr(generation_dialog, "CoordinatedCallTask", track_task)

    monkeypatch.setattr(GenerationExecutionService, "history", lambda _service: receipts)

    def recover(_service, job_id, *, adapter=None, expected_receipt_digest=None):
        assert expected_receipt_digest == digest(by_id[job_id])
        recover_attempts.append(job_id)
        if job_id == "Second image" and recover_attempts.count(job_id) == 1:
            check_started.set()
            assert release_check.wait(15)
            raise ValueError("Synthetic retained job temporarily unavailable")
        return by_id[job_id]

    def checked_paths(_service, receipt):
        verified.append(receipt["job_id"])
        return [Path(receipt["outputs"][0]["path"])]

    monkeypatch.setattr(GenerationExecutionService, "recover", recover)
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", checked_paths)
    settings = AppSettings()
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False), size=(1920, 1080))

    capture_root = os.environ.get("COLLECTIGEN_RESULTS_SELECTION_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory

        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_RESULTS_SELECTION_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))

        def capture(name):
            reports.append(visual.capture(qt_test_scope.app, window, name, 1920, 1080))
    else:
        def capture(_name):
            return

    _click_list(window.navigation, "Generate")
    _until(qt_test_scope, lambda: hasattr(window, "generation_page"))
    QTest.mouseClick(window.generation_page.begin_button, Qt.LeftButton)
    dialog = window.generation_page.active_workspace()
    assert dialog is not None
    _until(qt_test_scope, lambda: not dialog._pending)
    unchanged_request = dialog.plan.to_dict()
    picker = window.generation_page.draft_choice
    assert picker.isVisible()
    QTest.mouseClick(dialog.more_draft_actions_button, Qt.LeftButton)
    assert dialog.save_button.isVisible() and dialog.export_button.isVisible()
    tab = dialog.tabs.tabBar()
    QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(3).center())
    page = window.generation_page
    assert page.generate_actions.isVisible()
    assert not any(widget.isVisible() for widget in (
        page.begin_button, page.resume_button, page.use_setup_button, page.create_setup_button,
    ))
    draft_tools = (picker, dialog.more_draft_actions_button, dialog.save_button,
                   dialog.load_button, dialog.export_button)
    assert not any(widget.isVisible() for widget in draft_tools)
    result_actions = (dialog.preview_result_button, dialog.finish_result_button, dialog.ingest_button,
                      dialog.result_action, dialog.result_action_button)
    assert not dialog.history_choice.isVisible() and not dialog.recover_button.isVisible()
    assert not any(action.isVisible() for action in result_actions)
    assert not dialog.more_result_actions_toggle.isVisible() and not dialog.results_experiment_button.isVisible()
    QTest.mouseClick(dialog.history_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.history_choice.count() == 2 and not dialog._pending)
    assert dialog.history_choice.currentData()["job_id"] == "First image"
    assert dialog.history_choice.isVisible() and dialog.recover_button.isVisible()
    assert dialog.recover_button.text() == "Open Verified Result"
    assert not any(action.isVisible() for action in result_actions)
    assert not dialog.next_step_button.isVisible()
    capture("01_recent_jobs")

    QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.receipt is not None and not dialog._pending)
    assert dialog.receipt["job_id"] == "First image"
    assert dialog.workflow_context.labels["using"].text() == "First image"
    assert dialog.preview_result_button.isVisible() and dialog.ingest_button.isVisible()
    assert dialog.more_result_actions_toggle.isVisible() and not dialog.more_result_actions.isVisible()
    assert dialog.preview_result_button.property("primary")
    assert not dialog.ingest_button.property("primary")
    assert dialog.preview_result_button.text() in dialog.workflow_context.labels["next_step"].text()
    assert not dialog.recover_button.isVisible()
    assert not dialog.next_step_button.isVisible()
    QTest.mouseClick(dialog.preview_result_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.result_preview.isVisible() and not dialog._pending)
    assert dialog.result_preview.path == Path(receipts[0]["outputs"][0]["path"])
    assert dialog.more_result_actions_toggle.mapTo(dialog, QPoint()).y() < dialog.result_preview.mapTo(dialog, QPoint()).y()
    assert dialog.ingest_button.property("primary")
    assert not dialog.preview_result_button.property("primary")
    assert dialog.ingest_button.text() in dialog.workflow_context.labels["next_step"].text()
    capture("02_first_opened_preview")
    QTest.mouseClick(dialog.more_result_actions_toggle, Qt.LeftButton)
    assert all(action.isVisible() and action.isEnabled() for action in result_actions)
    assert dialog.outcome_toggle.isVisible() and dialog.results_experiment_button.isVisible()
    capture("08_more_result_actions")

    dialog.history_choice.setFocus()
    QTest.keyClick(dialog.history_choice, Qt.Key_Down)
    _until(qt_test_scope, lambda: dialog.history_choice.currentData()["job_id"] == "Second image")
    assert not dialog.ingest_button.isEnabled() and not dialog.preview_result_button.isEnabled()
    assert not any(action.isVisible() for action in result_actions)
    assert not dialog.more_result_actions_toggle.isVisible() and not dialog.more_result_actions_toggle.isChecked()
    assert dialog.recover_button.isVisible()
    assert dialog.recover_button.property("primary")
    assert dialog.result_preview.path is None and not dialog.result_preview.isVisible()
    assert "Second image" in dialog.opened_result_status.text()
    assert dialog.plan.to_dict() == unchanged_request
    assert {"Load recent generation jobs", "Check saved generation job", "Open result preview"} <= set(task_names)
    capture("03_second_selected_not_opened")

    QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
    try:
        _until(qt_test_scope, check_started.is_set)
        assert dialog.workflow_context.labels["using"].text() == "Second image"
        assert dialog.workflow_context.labels["readiness"].text() == "Checking the selected saved job…"
        assert not dialog.next_step_button.isVisible() and not dialog.result_notice.isVisible()
        capture("09_checking_saved_job")
    finally:
        release_check.set()
    _until(qt_test_scope, lambda: recover_attempts.count("Second image") == 1 and not dialog._pending)
    assert dialog.receipt["job_id"] == "First image"
    assert not dialog.ingest_button.isEnabled() and dialog.result_preview.path is None
    assert dialog.history_choice.currentText() == "Second image · check failed"
    assert dialog.history_choice.itemText(0) == "First image · verified"
    assert dialog.history_choice.currentData() == receipts[1]
    assert dialog.result_notice.text() == "Synthetic retained job temporarily unavailable"
    assert dialog.recover_button.text() == "Retry Saved Job Check"
    assert dialog.workflow_context.labels["readiness"].text() == "Saved job check failed."
    assert dialog.recover_button.isVisible() and not any(action.isVisible() for action in result_actions)
    assert not dialog.next_step_button.isVisible()
    capture("04_failed_recovery")

    dialog.history_choice.setFocus()
    QTest.keyClick(dialog.history_choice, Qt.Key_Up)
    _until(qt_test_scope, lambda: dialog.history_choice.currentData()["job_id"] == "First image")
    assert dialog.ingest_button.isEnabled() and not dialog.recover_button.isVisible()
    QTest.keyClick(dialog.history_choice, Qt.Key_Down)
    _until(qt_test_scope, lambda: dialog.history_choice.currentData()["job_id"] == "Second image")
    assert dialog.result_notice.text() == "Synthetic retained job temporarily unavailable"
    assert dialog.recover_button.text() == "Retry Saved Job Check"

    QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.receipt["job_id"] == "Second image" and not dialog._pending)
    assert dialog.workflow_context.labels["using"].text() == "Second image"
    assert dialog.history_choice.currentText() == "Second image · verified"
    assert dialog.ingest_button.isEnabled() and not dialog.result_preview.isVisible()
    QTest.mouseClick(dialog.preview_result_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.result_preview.isVisible() and not dialog._pending)
    assert dialog.result_preview.path == Path(receipts[1]["outputs"][0]["path"])
    assert verified == ["First image", "Second image"]
    capture("05_second_opened_preview")

    changed_image = Path(receipts[1]["outputs"][0]["path"])
    original_image = changed_image.read_bytes()
    changed_image.write_bytes(original_image + b"disposable change after opening")
    try:
        QTest.mouseClick(dialog.preview_result_button, Qt.LeftButton)
        _until(qt_test_scope, lambda: dialog.recover_button.isVisible() and not dialog._pending)
        assert dialog.history_choice.currentText() == "Second image · check failed"
        assert dialog.recover_button.text() == "Retry Saved Job Check"
        assert not dialog.result_preview.isVisible() and dialog.result_preview.path is None
        assert not any(action.isVisible() for action in result_actions)
        assert dialog.result_notice.text() == "The result changed while its preview was loading."
        assert dialog.result_notice.isVisible()
        capture("06_failed_after_open")
        QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(0).center())
        assert not dialog.result_notice.isVisible()
        QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(3).center())
        assert dialog.result_notice.isVisible()
        assert dialog.recover_button.text() == "Retry Saved Job Check"
    finally:
        changed_image.write_bytes(original_image)
    QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.preview_result_button.isVisible() and not dialog._pending)
    assert dialog.history_choice.currentText() == "Second image · verified"
    assert not dialog.recover_button.isVisible() and not dialog.result_preview.isVisible()
    assert dialog.plan.to_dict() == unchanged_request
    assert not any(widget.isVisible() for widget in draft_tools)
    QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(0).center())
    assert window.generation_page.active_workspace() is dialog
    assert dialog.plan.to_dict() == unchanged_request
    assert all(widget.isVisible() for widget in draft_tools)
    assert page.begin_button.isVisible() and page.resume_button.isVisible()
    assert not page.generate_actions.isVisible()
    assert not dialog.result_notice.isVisible()
    assert "Ingest" not in dialog.status.text()
    assert dialog.workflow_context.labels["readiness"].text() == "Describe the image before generation."
    status = dialog.status.text()
    dialog.status.setText("")
    assert not dialog.status.isVisible()
    dialog.status.setText("The draft could not be saved.")
    assert dialog.status.isVisible()
    dialog.status.setText(status)
    capture("07_returned_to_request")
    if capture_root:
        assert len(reports) == 9 and not any(report["issues"] for report in reports)
    dialog.close()


def test_generate_result_missing_ingest_folder_opens_canonical_repair(
        monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QPushButton
    from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter, digest
    from core.generation_planning import GenerationPlan
    from core.image_record import ImageRecord
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app import generation_workflow, main_window
    from qt_app.folder_locations import FolderLocationsDialog
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    from tests.test_generation_execution import FakeAdapter, ImmediateJobs, prepared

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    profile = tmp_path / "profile"
    monkeypatch.setattr(main_window, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", profile)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_args, **_kwargs:
        (_ for _ in ()).throw(AssertionError("Result recovery must not probe a generator")))
    plan = GenerationPlan.create(None).revise({"goal": "Folder recovery", "positive_prompt": "Folder recovery"})
    request = prepared()
    request["plan"] = plan.to_dict()
    request["fingerprint"] = digest({key: value for key, value in request.items() if key != "fingerprint"})
    service = GenerationExecutionService(profile / "generation", ImmediateJobs())
    receipt = service.submit(FakeAdapter(), request, confirmed=True).result
    assert receipt["state"] == "verified"
    image = Path(receipt["outputs"][0]["path"])
    sidecar = image.with_suffix(".tags.json")
    source_bytes, sidecar_bytes = image.read_bytes(), sidecar.read_bytes()
    source_annotation = ImageRecord(image).annotation
    checks = []
    verified_output_paths = GenerationExecutionService.verified_output_paths
    def checked_paths(execution, expected):
        checks.append(expected["job_id"])
        return verified_output_paths(execution, expected)
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", checked_paths)
    settings = AppSettings()
    library = tmp_path / "dataset"; library.mkdir()
    library_profile = LibraryProfile.create("Synthetic Dataset", library, LibraryRole.CLOUD_SYNCED)
    settings.set_library_registry(LibraryProfileRegistry([library_profile]),
                                  active_library_id=library_profile.stable_id)
    settings.library_scope_ids = [library_profile.stable_id]
    settings.ingest_directory = ""
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings_path = tmp_path / "settings.json"
    settings.save = lambda: AppSettings.save(settings, path=settings_path)
    window = qt_test_scope.show(main_window.TagManagerWindow(
        settings=settings, genuinely_new_profile=False), size=(1920, 1080))
    capture_root = os.environ.get("COLLECTIGEN_INGEST_FOLDER_RECOVERY_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import claim_output_directory
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_INGEST_FOLDER_RECOVERY_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(qt_test_scope.app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))

        def capture(name, target=window):
            width, height = ((1920, 1080) if target is window else
                             (1120, 800) if isinstance(target, IngestImportPreviewDialog) else (760, 360))
            reports.append(visual.capture(qt_test_scope.app, target, name, width, height))
    else:
        def capture(_name, target=window):
            return

    _click_list(window.navigation, "Generate")
    _until(qt_test_scope, lambda: hasattr(window, "generation_page"))
    QTest.mouseClick(window.generation_page.begin_button, Qt.LeftButton)
    dialog = window.generation_page.active_workspace()
    _until(qt_test_scope, lambda: dialog is not None and not dialog._pending)
    unchanged = dialog.plan.to_dict()
    tab = dialog.tabs.tabBar()
    QTest.mouseClick(tab, Qt.LeftButton, pos=tab.tabRect(3).center())
    QTest.mouseClick(dialog.history_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.history_choice.count() == 1 and not dialog._pending)
    QTest.mouseClick(dialog.recover_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.receipt is not None and not dialog._pending)
    capture("01_verified_result")
    QTest.mouseClick(dialog.ingest_button, Qt.LeftButton)
    _until(qt_test_scope, lambda: dialog.ingest_folder_button.isVisible() and not dialog._pending)
    assert window.navigation.currentRow() == 7 and dialog.receipt == receipt
    assert checks == [receipt["job_id"]] and "No results were imported" in dialog.ingest_folder_recovery_note.text()
    assert dialog.plan.to_dict() == unchanged
    capture("02_missing_ingest_folder")

    incoming = tmp_path / "incoming"; incoming.mkdir()
    editor_seen = []
    def save_folder():
        modal = next((widget for widget in QApplication.topLevelWidgets()
                      if isinstance(widget, FolderLocationsDialog) and widget.isVisible()), None)
        assert modal is not None
        assert modal.editor.groups["app"].isVisible()
        assert not modal.editor.field_forms["problems_directory"][0].isRowVisible(
            modal.editor.field_forms["problems_directory"][1])
        editor_seen.append(True)
        capture("03_incoming_folder_editor", modal)
        modal.editor.fields["ingest_directory"].setText(str(incoming))
        save = next(button for button in modal.editor.groups["app"].findChildren(QPushButton)
                    if button.text() == "Save Storage Folders")
        QTest.mouseClick(save, Qt.LeftButton)
        assert AppSettings.load(settings_path).ingest_directory == str(incoming)
        QTest.mouseClick(modal.findChild(QDialogButtonBox).button(QDialogButtonBox.Close), Qt.LeftButton)
    QTimer.singleShot(0, save_folder)
    QTest.mouseClick(dialog.ingest_folder_button, Qt.LeftButton)
    assert editor_seen and window.navigation.currentRow() == 7
    assert not dialog.ingest_folder_button.isVisible() and dialog.ingest_button.isEnabled()
    assert checks == [receipt["job_id"]] and dialog.plan.to_dict() == unchanged
    capture("04_ready_to_resend")
    review_errors = []
    review_seen = []
    def review_import(deadline):
        modal = next((widget for widget in QApplication.topLevelWidgets()
                      if isinstance(widget, IngestImportPreviewDialog) and widget.isVisible()), None)
        if modal is None:
            if time.monotonic() >= deadline:
                review_errors.append("Ingest copy review did not open")
            else:
                QTimer.singleShot(20, lambda: review_import(deadline))
            return
        try:
            assert len(modal.plan.ready("copy")) == 1
            assert not modal.plan.ready("move")
            assert modal.plan.items[0].source == image
            assert modal.plan.items[0].destination == incoming
            assert modal.action() == "copy" and modal.action_combo is None
            assert modal.action_explanation.text() == (
                "Original files stay in place. Undo is unavailable because no Recycle folder is configured."
            )
            assert modal.help_button.isVisible()
            assert modal.add_button.isEnabled()
            QTest.mouseClick(modal.show_exact_paths, Qt.LeftButton)
            assert modal.exact_paths.isVisible()
            capture("05_ingest_copy_review", modal)
            review_seen.append(True)
            QTest.mouseClick(modal.add_button, Qt.LeftButton)
        except Exception as exc:
            review_errors.append(repr(exc))
            modal.reject()
    QTimer.singleShot(0, lambda: review_import(time.monotonic() + 15))
    QTest.mouseClick(dialog.ingest_button, Qt.LeftButton)
    imported = incoming / image.name
    _until(qt_test_scope, lambda: bool(review_errors) or
           (bool(review_seen) and window.ingest_page._batch_task is None and imported.is_file()), 30)
    assert not review_errors, review_errors
    _until(qt_test_scope, lambda: not window.ingest_page.has_active_background_work() and
           window.ingest_page._state_scan_task is None and
           window.ingest_page._scan_task is None and window._scan_thread is None, 30)
    assert checks == [receipt["job_id"], receipt["job_id"]]
    assert window.ingest_page.isVisible() and dialog.plan.to_dict() == unchanged
    assert window.ingest_page.recent_import_panel.isVisible()
    assert window.ingest_page.review_added_button.isVisible()
    assert image.read_bytes() == source_bytes and sidecar.read_bytes() == sidecar_bytes
    assert imported.read_bytes() == source_bytes
    copied_annotation = ImageRecord(imported).annotation
    for key, value in source_annotation.source.items():
        assert copied_annotation.source.get(key) == value
    assert copied_annotation.generation_records == source_annotation.generation_records
    assert copied_annotation.review_status == "needs_review"
    assert not copied_annotation.sdxl_tags and not copied_annotation.plain_language
    assert service.recover(receipt["job_id"])["state"] == "verified"
    _until(qt_test_scope, lambda: window.ingest_page._scan_task is None and
           not window.ingest_page.has_active_background_work(), 30)
    key, color, _, label = window.ingest_page._state_for(imported)
    assert (key, color) in {("incomplete", "orange"), ("review", "yellow"), ("ai", "yellow")}
    assert "Problem" not in label
    tabs = window.ingest_page.stage_tabs
    stage = window.ingest_page._stage_for(imported)
    destination_tab = next(index for index in range(tabs.count()) if tabs.tabData(index) == stage)
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(destination_tab).center())
    _until(qt_test_scope, lambda: imported in window.ingest_page.visible_paths())
    capture("06_imported_result")
    page = window.ingest_page
    _until(qt_test_scope, lambda: str(imported) in page.cards)
    if page.clear_selection_button.isVisible():
        QTest.mouseClick(page.clear_selection_button, Qt.LeftButton)
    card = page.cards[str(imported)]
    assert card.mark.isVisible() and not card.mark.isChecked()
    assert not page.select_all_button.isVisible()
    card_size = card.size()
    QTest.mouseClick(card.mark, Qt.LeftButton)
    _until(qt_test_scope, lambda: card.mark.isVisible() and card.mark.isChecked())
    assert card.size() == card_size and imported in page.selected
    assert not page.select_all_button.isVisible() and page.clear_selection_button.isVisible()
    capture("07_batch_selected")
    QTest.mouseClick(card.mark, Qt.LeftButton)
    _until(qt_test_scope, lambda: imported not in page.selected and card.mark.isVisible() and not card.mark.isChecked())
    assert card.size() == card_size and not page.select_all_button.isVisible()
    if capture_root:
        assert len(reports) == 7 and not any(report["issues"] for report in reports)
    _until(qt_test_scope, lambda: not window.ingest_page.has_active_background_work() and
           window.ingest_page._state_scan_task is None and
           window.ingest_page._scan_task is None and window._scan_thread is None, 30)
    _until(qt_test_scope, lambda: not getattr(window, "dataset_page", None) or
           not window.dataset_page.has_active_background_work(), 30)
    _until(qt_test_scope, lambda: not window.generation_page.has_active_background_work(), 30)
    assert window.close(), {"status": window.statusBar().currentMessage(),
                            "dataset_busy": (window.dataset_page.has_active_background_work()
                                             if hasattr(window, "dataset_page") else False),
                            "generation_busy": window.generation_page.has_active_background_work(),
                            "ingest_busy": window.ingest_page.has_active_background_work()}
