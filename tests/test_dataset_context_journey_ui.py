"""Dataset context correction through the real shell and visible controls."""

import json
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QDialog, QMessageBox


def test_dataset_context_cancel_undo_save_and_same_image_readback(
    monkeypatch, tmp_path, qt_test_scope,
):
    from core import ImageRecord, TagDatabase
    from core.app_state import AppState
    from core.library_profiles import LibraryProfile, LibraryProfileRegistry, LibraryRole
    from core.settings import AppSettings
    from qt_app.image_data_editor import ImageContextAssignmentDialog, ImageDataEditor
    from qt_app.main_window import TagManagerWindow
    from qt_app.tag_relationship_editor import TagReferencePickerDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    library = tmp_path / "Synthetic Dataset"
    library.mkdir()
    image_path = library / "window-view.png"
    pixels = QImage(320, 240, QImage.Format_RGB32)
    pixels.fill(QColor("#527aab"))
    assert pixels.save(str(image_path))
    knowledge = TagDatabase(tmp_path / "tags.json")
    tags = {name: knowledge.add_known_tag(name, category="test")
            for name in ("window", "beach", "ocean")}
    record = ImageRecord(image_path)
    record.annotation.sdxl_tags = ["window", "beach", "ocean"]
    record.annotation.tag_identities = {name: tag.id for name, tag in tags.items()}
    record.save_sidecar()
    sidecar = image_path.with_suffix(".tags.json")
    baseline = []

    profile = LibraryProfile.create("Synthetic Dataset", library, LibraryRole.LOCAL_ONLY)
    settings = AppSettings()
    settings.set_library_registry(
        LibraryProfileRegistry([profile]), active_library_id=profile.stable_id,
    )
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
    capture_root = os.environ.get("COLLECTIGEN_DATASET_CONTEXT_CAPTURE_DIR")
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
        apply_theme(app, "dark", False)
        output = claim_output_directory(Path(capture_root))
        monkeypatch.setattr(visual, "OUTPUT", output)
    state = ["start"]
    errors = []
    driving = [False]
    deadline = time.monotonic() + 90
    window = None

    def capture(widget, name):
        if capture_root:
            width, height = (1920, 1080) if widget is window else (1180, 820)
            reports.append(visual.capture(app, widget, name, width, height))

    def click(widget):
        assert widget is not None and widget.isVisible() and widget.isEnabled(), state[0]
        QTest.mouseClick(widget, Qt.LeftButton)

    def button(parent, label):
        choices = [item for item in parent.findChildren(QAbstractButton)
                   if item.isVisible() and item.text().replace("&", "") == label]
        assert choices, (label, state[0])
        return choices[0]

    def later(next_state, callback):
        state[0] = next_state
        QTimer.singleShot(0, callback)

    def tag_tab(editor):
        tabs = editor.tabs.tabBar()
        index = next(index for index in range(tabs.count())
                     if tabs.tabText(index).startswith("Image Knowledge"))
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        assert editor.tag_chips.isVisible()

    def select_tags(editor):
        chips = {chip.value: chip for chip in editor.tag_chips._chips}
        assert {"window", "beach", "ocean"} <= chips.keys()
        for value, modifier in (("beach", Qt.NoModifier),
                                ("ocean", Qt.ControlModifier)):
            chip = chips[value]
            editor.tag_chips.scroll.ensureWidgetVisible(chip)
            assert chip.isVisible()
            QTest.mouseClick(chip, Qt.LeftButton, modifier)
        assert set(editor.tag_chips.selected_values()) == {"beach", "ocean"}
        assert editor.set_context_button.isEnabled()

    def open_selected(page, next_state):
        assert page.current_path == image_path
        card = page.cards.get(str(image_path))
        assert card is not None and card.preview.isVisible()
        later(next_state, lambda: click(button(window, "Edit Image Data\u2026")))

    def choose_combo(combo, index):
        assert combo.isVisible() and combo.isEnabled()
        combo.setFocus()
        QTest.keyClick(combo, Qt.Key_Home)
        for _ in range(index):
            QTest.keyClick(combo, Qt.Key_Down)
        assert combo.currentIndex() == index

    def drive():
        if driving[0]:
            return
        driving[0] = True
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets()
                       if widget.isVisible()]
            editor = next((widget for widget in visible
                           if isinstance(widget, ImageDataEditor)), None)
            assignment = next((widget for widget in visible
                               if isinstance(widget, ImageContextAssignmentDialog)), None)
            picker = next((widget for widget in visible
                           if isinstance(widget, TagReferencePickerDialog)), None)
            message = next((widget for widget in visible
                            if isinstance(widget, QMessageBox)), None)
            page = getattr(window, "dataset_page", None)

            if message is not None:
                assert state[0] == "save_preview", (state[0], message.text())
                assert message.windowTitle() == "Review Metadata before saving"
                later("saved", lambda: click(message.button(QMessageBox.Yes)))
                return
            if state[0] == "start" and page is not None and page.isVisible():
                state[0] = "scan"
                click(button(window, "Refresh Libraries"))
            elif state[0] == "scan":
                if page.has_active_background_work() or window._scan_thread is not None:
                    return
                if image_path not in page.dataset.images:
                    return
                tabs = page.stage_tabs
                index = next(i for i in range(tabs.count())
                             if tabs.tabData(i) == "partial")
                QTest.mouseClick(tabs, Qt.LeftButton,
                                 pos=tabs.tabRect(index).center())
                state[0] = "select"
            elif state[0] == "select":
                if page.has_active_background_work():
                    return
                card = page.cards.get(str(image_path))
                if card is None or not card.preview.isVisible():
                    return
                click(card.preview)
                state[0] = "selected"
            elif state[0] == "selected":
                if page.current_path != image_path or page.current_record is None:
                    return
                baseline.append(sidecar.read_bytes())
                capture(window, "01_selected_dataset")
                open_selected(page, "edit")
            elif state[0] == "edit" and editor is not None:
                tag_tab(editor)
                select_tags(editor)
                later("cancel_context", lambda: click(editor.set_context_button))
            elif state[0] == "cancel_context" and assignment is not None:
                assert assignment.selected_facts.toPlainText().splitlines() == [
                    "beach", "ocean",
                ]
                capture(assignment, "02_context_cancel_choice")
                later("cancelled_context", lambda: click(button(assignment, "Cancel")))
            elif state[0] == "cancelled_context" and assignment is None:
                assert editor is not None and not editor.has_unsaved_changes()
                assert sidecar.read_bytes() == baseline[0]
                later("create_context", lambda: click(editor.set_context_button))
            elif state[0] == "create_context" and assignment is not None:
                choose_combo(assignment.destination,
                             assignment.destination.findData(assignment.NEW_CONTEXT))
                choose_combo(assignment.kind,
                             assignment.kind.findData("seen_through"))
                choose_combo(assignment.owner, 1)
                assert not assignment.ok_button.isEnabled()
                capture(assignment, "03_owner_required")
                later("choose_owner", lambda: click(assignment.owner_tag_button))
            elif state[0] == "choose_owner" and picker is not None:
                QTest.keyClicks(picker.search, "window")
                assert picker.model.rowCount() == 1
                assert picker.choose_button.isEnabled()
                assert picker.selected_tag_id() == tags["window"].id
                capture(picker, "04_confirmed_owner_picker")
                later("owner_chosen", lambda: click(picker.choose_button))
            elif state[0] == "owner_chosen" and assignment is not None and picker is None:
                assert assignment.owner_tag_status.text() == "window"
                assert assignment.ok_button.isEnabled()
                later("staged", lambda: click(assignment.ok_button))
            elif state[0] == "staged" and assignment is None:
                assert editor is not None and editor.has_unsaved_changes()
                assert sidecar.read_bytes() == baseline[0]
                context = editor._working_contexts[0]
                assert context.display_label == "Seen Through Window"
                assert context.tags == ["beach", "ocean"]
                assert context.owner_id == tags["window"].id
                capture(editor, "05_staged_context")
                later("undone", lambda: click(editor.undo_tag_button))
            elif state[0] == "undone":
                assert editor is not None and editor._working_contexts == []
                assert sidecar.read_bytes() == baseline[0]
                capture(editor, "06_undo_restored")
                select_tags(editor)
                later("reapply", lambda: click(editor.set_context_button))
            elif state[0] == "reapply" and assignment is not None:
                choose_combo(assignment.destination,
                             assignment.destination.findData(assignment.NEW_CONTEXT))
                choose_combo(assignment.kind,
                             assignment.kind.findData("seen_through"))
                choose_combo(assignment.owner, 1)
                later("rechoose_owner", lambda: click(assignment.owner_tag_button))
            elif state[0] == "rechoose_owner" and picker is not None:
                QTest.keyClicks(picker.search, "window")
                assert picker.selected_tag_id() == tags["window"].id
                later("reowner_chosen", lambda: click(picker.choose_button))
            elif state[0] == "reowner_chosen" and assignment is not None and picker is None:
                later("restaged", lambda: click(assignment.ok_button))
            elif state[0] == "restaged" and assignment is None:
                assert editor is not None and editor.has_unsaved_changes()
                assert sidecar.read_bytes() == baseline[0]
                later("save_preview", lambda: click(editor.save_button))
            elif state[0] == "saved" and editor is None:
                if page.has_active_background_work():
                    return
                restored = ImageRecord(image_path)
                assert len(restored.annotation.contexts) == 1
                context = restored.annotation.contexts[0]
                assert context.kind == "seen_through"
                assert context.owner_kind == "tag"
                assert context.owner_id == tags["window"].id
                assert context.tags == ["beach", "ocean"]
                assert set(restored.annotation.all_structured_tags(
                    include_contexts=False)) == {"window"}
                assert page.current_path == image_path
                capture(window, "07_saved_same_selection")
                open_selected(page, "readback")
            elif state[0] == "readback" and editor is not None:
                tag_tab(editor)
                assert editor.record.image_path == image_path
                assert len(editor.record.annotation.contexts) == 1
                context = editor.record.annotation.contexts[0]
                assert context.display_label == "Seen Through Window"
                assert context.owner_id == tags["window"].id
                assert context.tags == ["beach", "ocean"]
                assert not editor.has_unsaved_changes()
                capture(editor, "08_reopened_context")
                later("closed", lambda: click(button(editor, "Cancel")))
            elif state[0] == "closed" and editor is None:
                assert page.current_path == image_path
                assert sidecar.read_bytes() != baseline[0]
                assert QImage(str(image_path)).pixelColor(160, 120) == QColor("#527aab")
                state[0] = "done"
                driver.stop()
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in visible:
                if isinstance(widget, QMessageBox):
                    widget.done(QMessageBox.No)
                elif isinstance(widget, QDialog):
                    widget.done(QDialog.Rejected)
        finally:
            driving[0] = False

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(30)
    driver.timeout.connect(drive)
    try:
        app_state = AppState(settings=settings, knowledge=knowledge)
        window = qt_test_scope.show(TagManagerWindow(
            settings=settings, state=app_state, genuinely_new_profile=False,
        ))
        navigation = window.navigation
        item = next(navigation.item(i) for i in range(navigation.count())
                    if navigation.item(i).text() == "Dataset")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                         pos=navigation.visualItemRect(item).center())
        driver.start()
        while state[0] != "done" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
            time.sleep(.002)
        assert not errors, "\n".join(errors)
        assert state[0] == "done", state[0]
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"]
                        for report in reports if report["issues"]}
            evidence = build_test_evidence(
                Path(__file__).resolve().parents[1], VERSION, Path(__file__),
            )
            (output / "report.json").write_text(json.dumps({
                **evidence,
                "scope": "synthetic Dataset context cancel, owner, undo, save, and readback",
                "captures": reports,
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
