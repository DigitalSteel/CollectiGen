"""Selected Dataset image correction through the real shell and visible editor."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QDialog, QMessageBox


def test_dataset_description_cancel_save_and_same_image_return(monkeypatch, tmp_path, qt_test_scope):
    from core import ImageRecord
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app.image_data_editor import ImageDataEditor
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    library = tmp_path / "Synthetic Dataset"
    library.mkdir()
    image_path = library / "blue-rectangle.png"
    pixels = QImage(320, 240, QImage.Format_RGB32)
    pixels.fill(QColor("#527aab"))
    assert pixels.save(str(image_path))
    original_description = "A flat blue rectangle fills this synthetic image."
    corrected_description = "A flat muted blue rectangle fills the entire landscape frame."
    record = ImageRecord(image_path)
    record.annotation.plain_language = [original_description]
    record.save_sidecar()
    sidecar = image_path.with_suffix(".tags.json")

    # The sole configured library is an isolated synthetic fixture, never user data.
    profile = LibraryProfile.create("Synthetic Dataset", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(LibraryProfileRegistry([profile]), active_library_id=profile.stable_id)
    settings.library_scope_ids = [profile.stable_id]
    settings.restore_last_dataset = True
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.suggest_wd_for_missing_tags = False
    settings.suggest_joycaption_for_missing_descriptions = False
    settings.gallery_content_level = "explicit"
    settings.gallery_hidden_ratings = []
    settings.gallery_blur_unknown = False
    settings.save()
    app = qt_test_scope.app
    reports = []
    capture_root = os.environ.get("COLLECTIGEN_DATASET_CORRECTION_CAPTURE_DIR")
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        from tools.test_evidence import build_test_evidence, claim_output_directory
        from version import VERSION
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_DATASET_CORRECTION_THEME", "dark"), False)
        output = claim_output_directory(Path(capture_root))
        monkeypatch.setattr(visual, "OUTPUT", output)

    state = ["start"]
    errors = []
    driving = [False]
    baseline = []
    search_failure = [False]
    deadline = time.monotonic() + 75
    window = None

    def capture(widget, name):
        if capture_root:
            width, height = (1920, 1080) if widget is window else (1180, 820)
            reports.append(visual.capture(app, widget, name, width, height))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        QTest.mouseClick(widget, Qt.LeftButton)

    def button(parent, text):
        visible = [widget for widget in parent.findChildren(QAbstractButton) if widget.isVisible()]
        match = next((widget for widget in visible if widget.text().replace("&", "") == text), None)
        assert match is not None, (text, [widget.text() for widget in visible if "Edit" in widget.text()])
        return match

    def description_tab(editor):
        tabs = editor.tabs.tabBar()
        index = next(index for index in range(tabs.count()) if tabs.tabText(index) == "Descriptions")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        assert editor.prose.isVisible()

    def replace_description(editor, value):
        click(editor.prose)
        QTest.keyClick(editor.prose, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(editor.prose, value)

    def later(next_state, callback):
        state[0] = next_state
        QTimer.singleShot(0, callback)

    def open_selected(page, next_state):
        card = page.cards.get(str(image_path))
        assert card is not None and card.preview.isVisible()
        assert page.current_path == image_path
        edit = button(window, "Edit Image Data\u2026")
        later(next_state, lambda: click(edit))

    def drive():
        if driving[0]: return
        driving[0] = True
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            editor = next((widget for widget in visible if isinstance(widget, ImageDataEditor)), None)
            message = next((widget for widget in visible if isinstance(widget, QMessageBox)), None)
            page = getattr(window, "dataset_page", None)
            if message is not None:
                if state[0] == "discard":
                    assert message.windowTitle() == "Discard unsaved changes?", message.text()
                    later("discarded", lambda: click(message.button(QMessageBox.Discard)))
                elif state[0] == "saved":
                    assert message.windowTitle() == "Review Metadata before saving", message.text()
                    later("saved", lambda: click(message.button(QMessageBox.Yes)))
                else:
                    raise AssertionError(message.text())
                return
            if state[0] == "start" and page is not None and page.isVisible():
                state[0] = "scan"
                click(button(window, "Refresh Libraries"))
            elif state[0] == "scan":
                if page.has_active_background_work() or window._scan_thread is not None: return
                if image_path not in page.dataset.images: return
                if not page.empty_results_panel.isVisible(): return
                assert page.current_stage() == "complete"
                assert "no complete images" in page.empty_results_panel.text().lower()
                assert page.browse_stage_button.text() == "Browse Partially Prepared Images"
                assert not page.clear_results_filters_button.isVisible()
                capture(window, "00_empty_complete_stage")
                later("stage_recovered", lambda: click(page.browse_stage_button))
            elif state[0] == "stage_recovered":
                if page.has_active_background_work(): return
                if page.current_stage() != "partial" or str(image_path) not in page.cards: return
                assert not page.empty_results_panel.isVisible()
                click(page.cards[str(image_path)].preview)
                assert page.current_path == image_path
                original_project = page._dataset_search_store.project
                def fail_first_search(dataset, spec, **kwargs):
                    if spec.query == "blue-rectangle" and not search_failure[0]:
                        search_failure[0] = True
                        raise RuntimeError("Synthetic search interruption")
                    return original_project(dataset, spec, **kwargs)
                monkeypatch.setattr(page._dataset_search_store, "project", fail_first_search)
                click(page.search)
                QTest.keyClicks(page.search, "blue-rectangle")
                state[0] = "search_failed"
            elif state[0] == "search_failed":
                if page.has_active_background_work() or page._search_timer.isActive(): return
                if not page.retry_search_button.isVisible(): return
                assert search_failure[0]
                assert page.search.text() == "blue-rectangle"
                assert page.current_stage() == "partial"
                assert page.current_path == image_path
                assert "previous result" in page.result_label.text().lower()
                assert "not matches for the current search" in page.retry_search_hint.text()
                capture(window, "00_search_failed_retry_visible")
                later("search_retried", lambda: click(page.retry_search_button))
            elif state[0] == "search_retried":
                if page.has_active_background_work(): return
                if str(image_path) not in page.cards or page.retry_search_button.isVisible(): return
                assert page.search.text() == "blue-rectangle"
                assert page.current_stage() == "partial"
                assert page.current_path == image_path
                assert "matching image" in page.result_label.text().lower()
                capture(window, "00_search_retried_same_image")
                click(page.search)
                QTest.keyClick(page.search, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(page.search, "deliberately-unmatched-image")
                state[0] = "filtered_empty"
            elif state[0] == "filtered_empty":
                if (page._dataset_search_task is not None
                        or page._filter_state_task is not None
                        or page._search_timer.isActive()): return
                if not page.empty_results_panel.isVisible(): return
                assert page.clear_results_filters_button.isVisible()
                assert not page.browse_stage_button.isVisible()
                assert page.current_stage() == "partial"
                capture(window, "00_filtered_empty_stage")
                later("select", lambda: click(page.clear_results_filters_button))
            elif state[0] == "select":
                if page.has_active_background_work(): return
                card = page.cards.get(str(image_path))
                if card is None or not card.preview.isVisible(): return
                assert page.current_stage() == "partial"
                assert not page.search.text()
                click(card.preview)
                state[0] = "selected"
            elif state[0] == "selected":
                if (page.current_path != image_path or page.current_record is None
                        or page.has_active_background_work()): return
                assert original_description in page.current_record.annotation.plain_language
                assert page.preparation_controls.action_button.property("secondaryLauncher") is True, (
                    page.batch_selected, str(page.current_path),
                    page.preparation_controls.action_button.text(),
                )
                assert button(window, "Edit Image Data\u2026").isEnabled()
                baseline.append(sidecar.read_bytes())
                capture(window, "01_selected_dataset")
                open_selected(page, "cancel_edit")
            elif state[0] == "cancel_edit" and editor is not None:
                assert editor.record.image_path == image_path
                description_tab(editor)
                assert original_description == editor.prose.toPlainText().strip()
                replace_description(editor, "This draft must be discarded without changing saved knowledge.")
                capture(editor, "02_unsaved_description")
                later("discard", lambda: click(button(editor, "Cancel")))
            elif state[0] == "discarded" and editor is None:
                if page.has_active_background_work(): return
                assert sidecar.read_bytes() == baseline[0]
                assert page.current_path == image_path
                assert original_description in ImageRecord(image_path).annotation.plain_language
                capture(window, "03_cancelled_same_image")
                open_selected(page, "save_edit")
            elif state[0] == "save_edit" and editor is not None:
                description_tab(editor)
                assert original_description == editor.prose.toPlainText().strip()
                replace_description(editor, corrected_description)
                capture(editor, "04_review_correction")
                later("saved", lambda: click(editor.save_button))
            elif state[0] == "saved" and editor is not None:
                assert not editor.save_failure_details_button.isVisible(), editor.save_status.text()
            elif state[0] == "saved" and editor is None:
                if page.has_active_background_work(): return
                assert corrected_description in ImageRecord(image_path).annotation.plain_language
                assert page.current_path == image_path
                assert corrected_description in page.current_record.annotation.plain_language
                assert page.stage_tabs.tabData(page.stage_tabs.currentIndex()) == "partial"
                assert not page.search.text()
                capture(window, "05_saved_dataset_return")
                open_selected(page, "readback")
            elif state[0] == "readback" and editor is not None:
                description_tab(editor)
                assert editor.record.image_path == image_path
                assert corrected_description == editor.prose.toPlainText().strip()
                assert not editor.has_unsaved_changes()
                capture(editor, "06_reopened_saved_description")
                later("closed", lambda: click(button(editor, "Cancel")))
            elif state[0] == "closed" and editor is None:
                if page.has_active_background_work(): return
                assert page.current_path == image_path
                saved_pixels = QImage(str(image_path))
                assert saved_pixels.size() == pixels.size()
                assert all(saved_pixels.pixelColor(x, y) == QColor("#527aab")
                           for x, y in ((0, 0), (160, 120), (319, 239)))
                state[0] = "done"
                driver.stop()
        except Exception as exc:
            tabs = getattr(page, "stage_tabs", None)
            stages = [(tabs.tabData(i), tabs.tabText(i)) for i in range(tabs.count())] if tabs else ()
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}; stages={stages}")
            driver.stop()
            for widget in visible:
                if isinstance(widget, QMessageBox): widget.done(QMessageBox.Discard)
                elif isinstance(widget, QDialog): widget.done(QDialog.Rejected)
        finally:
            driving[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(30)
    driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Dataset")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        driver.start()
        while state[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert not errors, "\n".join(errors)
        page = getattr(window, "dataset_page", None)
        diagnostic = (state[0],
            [page.stage_tabs.tabText(i) for i in range(page.stage_tabs.count())] if page else (),
            len(page.dataset.images) if page and page.dataset else None,
            len(page.cards) if page else None,
            page.gallery_status.text() if page and hasattr(page, "gallery_status") else "",
            page.search.text() if page else "",
            bool(page._dataset_search_task) if page else False,
            page._dataset_search_pending_text() if page else "")
        assert state[0] == "done", (
            f"state={state[0]} query={page.search.text() if page else ''} "
            f"task={bool(page._dataset_search_task) if page else False} "
            f"timer={page._search_timer.isActive() if page else False} "
            f"pending={page._dataset_search_pending_text() if page else ''} "
            f"filtered={len(page.filtered) if page else -1}; {diagnostic[:5]}"
        )
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__))
            (output / "report.json").write_text(json.dumps({**evidence,
                "scope": "synthetic Dataset description cancel, save and selected-image return",
                "captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
