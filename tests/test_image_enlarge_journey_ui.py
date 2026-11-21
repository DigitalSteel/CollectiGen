"""Visible selected-image Resize routes to Generate or copy-only Ingest."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QDialogButtonBox, QMessageBox


@pytest.mark.parametrize("route", ["generative", "faithful", "faithful_close", "faithful_changed", "remix", "animate",
                                    "guided_faithful", "guided_detail", "guided_close", "guided_transform", "guided_cancel"])
def test_dataset_selected_image_actions_routes(monkeypatch, tmp_path, qt_test_scope, route):
    from core import ImageRecord
    from core.generation_execution import SwarmLocalAdapter
    from core.generation_planning import load_plan
    from core.video_generation_draft import VideoAuthoringDraft, load_video_draft
    from core.image_derivatives import DerivativeIngestHandoff
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app import generation_workflow, video_generation_workflow, video_generation_dialog
    from qt_app.main_window import TagManagerWindow
    from qt_app.resolution_dialog import ResolutionDialog
    from qt_app.image_change_goal_dialog import ImageChangeGoalDialog
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path / "profile")
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(video_generation_workflow, "USER_DATA_DIR", tmp_path / "profile")
    monkeypatch.setattr(video_generation_workflow, "MODEL_RESOURCES_PATH", tmp_path / "models.json")
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda *_a, **_k:
                        (_ for _ in ()).throw(AssertionError("Routing must not probe a generator")))
    library = tmp_path / "Synthetic Dataset"; library.mkdir()
    source = library / "small-favorite.png"
    incoming = tmp_path / "Synthetic Ingest"; incoming.mkdir()
    image = QImage(320, 240, QImage.Format_RGB32); image.fill(QColor("#426d93"))
    assert image.save(str(source))
    record = ImageRecord(source)
    record.annotation.sdxl_tags = ["synthetic"]
    record.annotation.plain_language = ["small blue image"]
    record.save_sidecar()
    sidecar = source.with_suffix(".tags.json")
    source_knowledge = json.loads(sidecar.read_text(encoding="utf-8"))
    source_knowledge["review_status"] = "reviewed"
    sidecar.write_text(json.dumps(source_knowledge), encoding="utf-8")
    original = source.read_bytes()
    profile = LibraryProfile.create("Synthetic Dataset", library, LibraryRole.CLOUD_SYNCED)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.ingest_directory = str(incoming)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.gallery_content_level = "explicit"
    settings.gallery_hidden_ratings = []
    settings.gallery_blur_unknown = False
    settings.save()

    app = qt_test_scope.app
    capture_root = os.environ.get({
        "faithful": "COLLECTIGEN_FAITHFUL_RESIZE_CAPTURE_DIR",
        "faithful_close": "COLLECTIGEN_FAITHFUL_CLOSE_CAPTURE_DIR",
        "faithful_changed": "COLLECTIGEN_FAITHFUL_CHANGED_CAPTURE_DIR",
        "generative": "COLLECTIGEN_IMAGE_ENLARGE_CAPTURE_DIR",
        "remix": "COLLECTIGEN_DATASET_REMIX_CAPTURE_DIR",
        "animate": "COLLECTIGEN_DATASET_ANIMATE_CAPTURE_DIR",
        "guided_faithful": "COLLECTIGEN_IMAGE_GOAL_CAPTURE_DIR",
        "guided_detail": "COLLECTIGEN_IMAGE_GOAL_CAPTURE_DIR",
        "guided_close": "COLLECTIGEN_IMAGE_GOAL_CAPTURE_DIR",
        "guided_transform": "COLLECTIGEN_IMAGE_GOAL_CAPTURE_DIR",
        "guided_cancel": "COLLECTIGEN_IMAGE_GOAL_CAPTURE_DIR",
    }[route])
    if capture_root and route.startswith("guided_"):
        capture_root = str(Path(capture_root) / route)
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
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_IMAGE_ENLARGE_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        visual.OUTPUT = claim_output_directory(Path(capture_root))

    def capture(widget, name):
        if capture_root:
            width, height = ((1920, 1080) if widget is window else
                             (680, 470) if isinstance(widget, ImageChangeGoalDialog) else
                             (1220, 850))
            reports.append(visual.capture(app, widget, name, width, height))

    def wait(predicate, label, seconds=65):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert predicate(), label

    def click(widget):
        assert widget.isVisible() and widget.isEnabled(), widget.objectName() or widget.text()
        QTest.mouseClick(widget, Qt.LeftButton)

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
    navigation = window.navigation
    dataset_item = next(navigation.item(i) for i in range(navigation.count())
                        if navigation.item(i).text() == "Dataset")
    QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                     pos=navigation.visualItemRect(dataset_item).center())
    wait(lambda: hasattr(window, "dataset_page") and window.dataset_page.isVisible(), "Dataset entry")
    refresh = next(button for button in window.findChildren(QAbstractButton)
                   if button.text() == "Refresh Libraries" and button.isVisible())
    click(refresh)
    page = window.dataset_page
    wait(lambda: window._scan_thread is None and source in page.dataset.images, "Synthetic image scan")
    partial = next(i for i in range(page.stage_tabs.count())
                   if page.stage_tabs.tabData(i) == "partial")
    QTest.mouseClick(page.stage_tabs, Qt.LeftButton, pos=page.stage_tabs.tabRect(partial).center())
    wait(lambda: str(source) in page.cards and page.cards[str(source)].preview.isVisible(), "Image card")
    click(page.cards[str(source)].preview)
    wait(lambda: page.current_path == source, "Selected image")
    if not page._summary_visible:
        click(page.summary_visibility_button)
    if not page.inspector.isVisible():
        wait(lambda: page.inspect_current_button.isVisible() or page.inspector.isVisible(),
             "Selected-image inspection action")
    if not page.inspector.isVisible():
        click(page.inspect_current_button)
    wait(lambda: "Loading this image's information" not in page.overview.toPlainText(),
         "Selected-image inspector ready")
    capture(window, "01_selected_small_image")
    actions = page.inspector_actions
    assert actions.isVisible()
    menu = actions.menu()
    option_state = []
    guided = route.startswith("guided_")
    goal = route.removeprefix("guided_")
    goal_selected = []
    goal_errors = []
    def select_goal():
        chooser = next((item for item in app.topLevelWidgets()
                        if isinstance(item, ImageChangeGoalDialog) and item.isVisible()), None)
        if chooser is None:
            QTimer.singleShot(20, select_goal)
            return
        try:
            assert "not a general blur, noise, or damage repair tool" in chooser.buttons["detail"].accessibleDescription()
            if goal != "cancel":
                button = chooser.buttons[goal]
                assert button.isVisible() and button.isEnabled()
                button.setFocus()
                QTest.keyClick(button, Qt.Key_Space)
                assert button.isChecked()
            capture(chooser, "02_goal_choice")
            goal_selected.append("cancel" if goal == "cancel" else chooser.selected_intent())
            click(chooser.actions.button(QDialogButtonBox.Cancel) if goal == "cancel" else chooser.continue_button)
        except Exception as exc:
            goal_errors.append(repr(exc))
            chooser.reject()
    def select_image_action():
        if not menu.isVisible():
            QTimer.singleShot(20, select_image_action)
            return
        label = "Choose How to Change This Image…" if guided else {
            "remix": "Remix This Image…",
            "animate": "Animate This Image…",
        }.get(route, "Resize This Image…")
        selected_action = next(action for action in menu.actions()
                               if action.text() == label)
        option_state.append(selected_action.isEnabled())
        if capture_root:
            assert menu.grab().save(str(Path(visual.OUTPUT) / "02_image_actions_menu.png"))
        if guided:
            QTimer.singleShot(20, select_goal)
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(selected_action).center())
    QTimer.singleShot(0, lambda: click(actions))
    QTimer.singleShot(20, select_image_action)
    wait(lambda: bool(option_state), "Image action in inspected-image menu", 5)
    assert option_state == [True], "Image action must be available for this inspected fixture"
    if guided:
        wait(lambda: bool(goal_selected) or bool(goal_errors), "Chosen image goal", 5)
        assert not goal_errors, goal_errors
        assert goal_selected == [goal]
    if route == "guided_cancel":
        assert getattr(window, "_generation_dialog", None) is None
        assert getattr(page, "_resolution_dialog", None) is None
        assert source.read_bytes() == original
        capture(window, "03_cancelled_return")
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (Path(capture_root) / "report.json").write_text(
                json.dumps({"captures": reports}, indent=2), encoding="utf-8")
        wait(lambda: not page.has_active_background_work() and window._scan_thread is None,
             "Dataset settled before close")
        assert window.close()
        return
    if route in {"remix", "animate", "guided_close", "guided_transform"}:
        source_hash = hashlib.sha256(original).hexdigest()
        sidecar_before_handoff = sidecar.read_bytes()
        if route != "animate":
            wait(lambda: getattr(window, "_generation_dialog", None) is not None,
                 "Source-bound Remix draft")
            generation = window._generation_dialog
            wait(lambda: generation.remix_source and generation.plan.source_identity,
                 "Exact Remix source attached")
            assert generation.plan.source_identity["collection"][0]["image_sha256"] == source_hash
            assert generation.plan.request.stages[0].extras["image_task"] == "remix"
            if guided:
                assert generation.plan.target_context["image_origin_intent"] == goal
                assert abs(generation.plan.request.denoising_strength -
                           {"close": .25, "transform": .65}[goal]) < .001
                assert "Starting choice:" in generation.source_detail.text()
                assert not generation.repair_intent.isVisible()
                assert not generation.apply_repair_button.isVisible()
            assert generation.seed_mode.currentData() == "random"
            assert generation.plan.seed_choice == "random"
            assert type(generation.plan.request.seed) is int
            assert "Choose a valid seed" not in generation.status.text()
            capture(generation, "03_source_bound_remix_draft")
            if route == "guided_close":
                strength_editor = generation.remix_strength.lineEdit()
                assert strength_editor.isVisible() and strength_editor.isEnabled()
                strength_editor.setFocus()
                strength_editor.selectAll()
                QTest.keyClicks(strength_editor, "0.35")
                QTest.keyClick(strength_editor, Qt.Key_Return)
                wait(lambda: abs(generation.plan.request.denoising_strength - .35) < .001,
                     "Editable advanced amount of change")
                assert generation.plan.target_context["image_origin_intent"] == "close"
                assert "Starting choice:" in generation.source_detail.text()
                capture(generation, "04_edited_change_strength")
            remix_seed = generation.plan.request.seed
            draft_path = generation._draft_path
            click(generation.close_button)
            wait(lambda: getattr(window, "_generation_dialog", None) is None,
                 "Remix workspace closed")
            saved_remix = load_plan(draft_path)
            assert saved_remix.source_identity["collection"][0]["image_sha256"] == source_hash
            assert saved_remix.request.seed == remix_seed
            assert saved_remix.seed_choice == "random"
            if guided:
                assert saved_remix.target_context["image_origin_intent"] == goal
                assert abs(saved_remix.request.denoising_strength -
                           (.35 if goal == "close" else .65)) < .001
        else:
            wait(lambda: getattr(window, "_video_generation_dialog", None) is not None,
                 "Source-bound Animate draft")
            video = window._video_generation_dialog
            wait(lambda: video._source_ref is not None and video._source_path == source.absolute(),
                 "Exact Animate source attached")
            assert video._source_snapshot["source_image_sha256"] == source_hash
            assert video.task_choice.currentData() == "i2v"
            capture(video, "03_source_bound_animate_draft")
            video.positive.setPlainText("Synthetic favorite turns toward the camera")
            saved_video = tmp_path / "profile" / "video_generation" / "dataset-animate.json"
            monkeypatch.setattr(video_generation_dialog.QFileDialog, "getSaveFileName",
                                lambda *_args, **_kwargs: (str(saved_video), ""))
            click(video.save_button)
            wait(lambda: saved_video.is_file() and video._task is None,
                 "Unfinished Dataset Animate save")
            saved = load_video_draft(saved_video)
            assert isinstance(saved, VideoAuthoringDraft)
            assert saved.controls["source_image"]["source_state_sha256"] == video._source_ref.source_state_sha256
            assert saved.controls["positive"] == video.positive.toPlainText()
            capture(video, "04_saved_incomplete_animate_draft")
            click(video.close_button)
            wait(lambda: getattr(window, "_video_generation_dialog", None) is None,
                 "Animate workspace closed")
        assert source.read_bytes() == original and sidecar.read_bytes() == sidecar_before_handoff
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (Path(capture_root) / "report.json").write_text(
                json.dumps({"captures": reports}, indent=2), encoding="utf-8")
        wait(lambda: not page.has_active_background_work() and window._scan_thread is None,
             "Dataset settled before close")
        assert window.close()
        return
    wait(lambda: isinstance(getattr(page, "_resolution_dialog", None), ResolutionDialog), "Resize entry")
    inspection = page._resolution_dialog
    wait(lambda: inspection._task is None and inspection._inspection_state in {"complete", "failed"},
         "Dimensions inspected")
    assert inspection._inspection_state == "complete", inspection.status.text()
    click(inspection.continue_resize_button)
    resize = inspection._resize_dialog
    wait(lambda: resize is not None and resize.isVisible(), "Resize choices")
    assert resize.method.currentData() == ("esrgan" if route == "guided_detail" else "lanczos")
    if route == "guided_detail":
        assert "compatible model" in resize.resize_method_buttons["esrgan"].accessibleDescription()
        capture(resize, "03_ai_detail_review")
        click(resize.model_file_toggle)
        assert resize.model_file_details.isVisible()
        capture(resize, "04_ai_model_file_details")
        click(resize.model_file_toggle)
        assert resize.model_file_details.isHidden()
        assert source.read_bytes() == original
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (Path(capture_root) / "report.json").write_text(
                json.dumps({"captures": reports}, indent=2), encoding="utf-8")
        resize.close()
        inspection.close()
        wait(lambda: not page.has_active_background_work() and window._scan_thread is None,
             "Dataset settled before close")
        assert window.close()
        return
    assert resize.preview_button.isEnabled()
    assert not resize.continue_generate_button.isVisible()
    capture(resize, "02_faithful_resize_default")
    if route.startswith("faithful") or route == "guided_faithful":
        resize.output_root.setText(str(tmp_path / "Protected Versions"))
        resize.use_target.setChecked(True)
        resize.manual_target.setValue(.1536)
        click(resize.preview_button)
        wait(lambda: resize._task is None and bool(resize.plans), "Faithful resize preview")
        assert resize.execute_button.isEnabled(), resize.status.text()
        capture(resize, "03_faithful_preview")
        click(resize.execute_button)
        wait(lambda: resize._task is None and bool(resize.results), "Saved faithful version")
        assert resize.results[0]["state"] == "verified", resize.status.text()
        derivative = Path(resize.results[0]["output"])
        derivative_bytes = derivative.read_bytes()
        derivative_sidecar = derivative.with_suffix(".tags.json")
        lineage = json.loads(derivative_sidecar.read_text(encoding="utf-8"))["derivative_lineage"]
        assert json.loads(derivative_sidecar.read_text(encoding="utf-8"))["review_status"] == "unreviewed"
        assert lineage["parent_sha256"] == hashlib.sha256(original).hexdigest()
        assert resize.saved_preview_host.isHidden()
        capture(resize, "04_saved_version")
        click(resize.saved_versions_toggle)
        assert resize.saved_versions_text.isVisible()
        capture(resize, "04b_exact_saved_versions")
        click(resize.saved_versions_toggle)
        assert resize.ingest_button.isVisible() and resize.ingest_button.isEnabled()
        click(resize.ingest_button)
        wait(lambda: window.ingest_page.isVisible(), "Ingest handoff")
        ingest_page = window.ingest_page

        review_errors = []
        review_events = []
        expected_pins = DerivativeIngestHandoff.from_verified_result(resize.results[0]).verify()
        def review(cancel, deadline, blocked=False):
            preview = next((item for item in ingest_page.findChildren(IngestImportPreviewDialog)
                            if item.isVisible()), None)
            if preview is None:
                if time.monotonic() >= deadline:
                    review_errors.append("Ingest review did not open: " + ingest_page.add_images_location_notice.text())
                    return
                QTimer.singleShot(20, lambda: review(cancel, deadline, blocked))
                return
            try:
                if blocked:
                    assert not preview.plan.ready("copy")
                    assert "changed after verification" in " ".join(preview.plan.errors)
                    capture(preview, "07_changed_retry_refused")
                    review_events.append("blocked")
                    click(preview.buttons.button(QDialogButtonBox.Cancel))
                    return
                assert preview.plan.items[0].source == derivative
                assert preview.plan.ready("copy")
                assert not preview.plan.ready("move")
                assert preview.plan.items[0].copy_plan.expected_hashes == expected_pins
                assert "saved result" in " ".join(preview.plan.move_errors)
                if cancel:
                    capture(preview, "05_ingest_review")
                    click(preview.buttons.button(QDialogButtonBox.Cancel))
                else:
                    click(preview.show_exact_paths)
                    assert preview.exact_paths.isVisible()
                    capture(preview, "07_retry_expert_copy")
                    click(preview.add_button)
            except Exception as exc:
                review_errors.append(repr(exc))
                preview.reject()

        QTimer.singleShot(0, lambda: review(True, time.monotonic() + 15))
        wait(lambda: bool(review_errors) or ingest_page._pending_add_images_request is not None,
             "Cancelled review retry", 25)
        assert not review_errors, review_errors
        assert ingest_page._pending_add_images_request == ("files", (derivative,), True)
        assert ingest_page._pending_add_images_verified_versions[0].verify() == expected_pins
        assert ingest_page.retry_add_images_button.isVisible()
        assert "no images were imported" in ingest_page.add_images_location_notice.text().lower()
        assert not list(incoming.iterdir())
        assert derivative.read_bytes() == derivative_bytes
        capture(window, "06_cancelled_retry")
        if route == "faithful_changed":
            derivative_sidecar.write_bytes(derivative_sidecar.read_bytes() + b" ")
            QTimer.singleShot(0, lambda: review(False, time.monotonic() + 15, True))
            click(ingest_page.retry_add_images_button)
            wait(lambda: bool(review_errors) or "blocked" in review_events,
                 "Changed saved version refused on retry", 25)
            assert not review_errors, review_errors
            assert not list(incoming.iterdir())
            assert source.read_bytes() == original
            assert ingest_page._pending_add_images_verified_versions
            if capture_root:
                assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
                (Path(capture_root) / "report.json").write_text(
                    json.dumps({"captures": reports}, indent=2), encoding="utf-8")
            inspection.close()
            wait(lambda: not page.has_active_background_work() and
                 not ingest_page.has_active_background_work() and window._scan_thread is None,
                 "Changed-version refusal settled before close")
            assert window.close()
            return
        scan_started = threading.Event()
        scan_release = threading.Event()
        if route == "faithful_close":
            original_projection = ingest_page._compute_state_projection
            def hold_projection(path):
                scan_started.set()
                assert scan_release.wait(10)
                return original_projection(path)
            monkeypatch.setattr(ingest_page, "_compute_state_projection", hold_projection)
        QTimer.singleShot(0, lambda: review(False, time.monotonic() + 15))
        click(ingest_page.retry_add_images_button)
        wait(lambda: bool(review_errors) or
             (ingest_page._batch_task is None and (incoming / derivative.name).is_file()),
             "Copied version in Ingest", 30)
        assert not review_errors, review_errors
        imported = incoming / derivative.name
        assert imported.read_bytes() == derivative_bytes
        assert derivative.read_bytes() == derivative_bytes
        imported_knowledge = json.loads(imported.with_suffix(".tags.json").read_text(encoding="utf-8"))
        assert imported_knowledge["derivative_lineage"] == lineage
        assert imported_knowledge["review_status"] == "unreviewed"
        assert json.loads(sidecar.read_text(encoding="utf-8"))["review_status"] == "reviewed"
        assert source.read_bytes() == original
        if route == "faithful_close":
            try:
                wait(scan_started.is_set, "Post-import state scan started", 10)
                assert ingest_page.has_active_background_work()
                assert not window.close(), "Close must defer while Ingest owns the scan"
                assert window._close_after_ingest
            finally:
                scan_release.set()
            wait(lambda: not window.isVisible(), "Deferred close after state scan", 15)
            return
        wait(lambda: not ingest_page.has_active_background_work() and
             ingest_page._state_scan_task is None and
             window._scan_thread is None, "Ingest and library refresh settled")
        assert ingest_page.recent_import_panel.isVisible()
        assert ingest_page.review_added_button.isVisible()
        assert ingest_page.current_stage() == "unprepared"
        inspection.close()
        wait(lambda: not page.has_active_background_work() and
             ingest_page._state_scan_task is None,
             "Dataset and Ingest completed before close")
        capture(window, "08_imported_unreviewed")
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (Path(capture_root) / "report.json").write_text(
                json.dumps({"captures": reports}, indent=2), encoding="utf-8")
        assert window.close(), {
            "status": window.statusBar().currentMessage(),
            "ingest_busy": ingest_page.has_active_background_work(),
            "dataset_busy": page.has_active_background_work(),
            "scan": window._scan_thread is not None,
        }
        return
    resize.resize_scroll.ensureWidgetVisible(resize.resize_method_buttons["generative"])
    QTest.qWait(30)
    click(resize.resize_method_buttons["generative"])
    assert resize.method.currentData() == "generative"
    assert resize.continue_generate_button.isVisible() and resize.continue_generate_button.isEnabled()
    assert not resize.preview_button.isVisible() and not resize.execute_button.isVisible()
    assert not resize.use_target.isVisible() and not resize.output_root.isVisible()
    assert not resize.resize_advanced_toggle.isVisible() and not resize.manual_folders_button.isVisible()
    assert "separate source-bound draft" in resize.generative_guidance.text()
    capture(resize, "03_generative_choice")
    sidecar_before_handoff = sidecar.read_bytes()
    click(resize.continue_generate_button)
    wait(lambda: getattr(window, "_generation_dialog", None) is not None,
         "Source-bound Generate handoff")
    assert window._generation_dialog.remix_source
    generation = window._generation_dialog
    assert not resize.isVisible()
    assert generation.image_task.currentData() == "upscale"
    assert not generation.repair_intent.isVisible() and not generation.apply_repair_button.isVisible()
    assert generation.source_task_summary.isVisible()
    assert "Generative upscale" in generation.source_task_summary.text()
    assert "may redraw details" in generation.source_task_summary.text()
    assert not generation.intent.isVisible()
    assert generation.plan.intent == "variation"
    assert generation.plan.request.width > 320 and generation.plan.request.height > 240
    inputs = generation.plan.request.stages[0].inputs
    assert any(item.kind == "init_image" and item.extras["sha256"] == hashlib.sha256(original).hexdigest()
               for item in inputs)
    assert not (generation.storage_root / "jobs").exists()
    capture(generation, "04_source_bound_upscale_draft")
    generation.tabs.currentWidget().ensureWidgetVisible(generation.remix_strength)
    QTest.qWait(30)
    click(generation.remix_strength)
    strength_editor = generation.remix_strength.lineEdit()
    strength_editor.selectAll()
    QTest.keyClicks(strength_editor, "0.35")
    QTest.keyClick(strength_editor, Qt.Key_Return)
    QTest.qWait(100)
    assert abs(generation.plan.request.denoising_strength - .35) < .001, (
        generation.remix_strength.value(), generation.plan.request.denoising_strength,
        generation.status.text())
    capture(generation, "05_advanced_strength")
    draft_path = generation._draft_path
    click(generation.close_button)
    wait(lambda: getattr(window, "_generation_dialog", None) is None and resize.isVisible(),
         "Return to retained Resize")
    assert resize.method.currentData() == "generative" and resize.continue_generate_button.isEnabled()
    assert "Returned from Generate" in resize.status.text()
    saved = load_plan(draft_path)
    assert saved.request.width > 320 and abs(saved.request.denoising_strength - .35) < .001
    assert saved.source_identity["collection"][0]["image_sha256"] == hashlib.sha256(original).hexdigest()
    assert source.read_bytes() == original and sidecar.read_bytes() == sidecar_before_handoff
    capture(resize, "06_returned_resize_choices")
    if capture_root:
        assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
        (Path(capture_root) / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    inspection.close()
