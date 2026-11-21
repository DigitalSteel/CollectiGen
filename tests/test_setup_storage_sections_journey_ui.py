"""Visible Setup route through independent library and folder tasks."""
from __future__ import annotations

import os
from pathlib import Path


def test_setup_storage_tasks_keep_drafts_and_save_exact_group(monkeypatch, tmp_path, qt_test_scope, request):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton

    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    settings_path = tmp_path / "settings.json"
    settings = AppSettings()
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.restore_last_dataset = False
    settings.save = lambda: AppSettings.save(settings, path=settings_path)
    output = os.environ.get("COLLECTIGEN_STORAGE_SECTIONS_CAPTURE_DIR")
    reports = []
    if output:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            qt_test_scope.app.setFont(QFont("Segoe UI", 10))
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_STORAGE_SECTIONS_THEME", "dark"), False)
        visual.OUTPUT = Path(output)
        visual.OUTPUT.mkdir(parents=True, exist_ok=True)

    def capture(window, name):
        if output:
            reports.append(visual.capture(qt_test_scope.app, window, name, 1920, 1080))

    def choose(view, label):
        item = next(view.item(i) for i in range(view.count()) if label in view.item(i).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())
        qt_test_scope.settle()
        assert view.currentItem() is not None
        assert label in view.currentItem().text()

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
    def close_window():
        if not window.isVisible():
            return
        if window.setup_page.has_unsaved_changes():
            def discard():
                modal = QApplication.activeModalWidget()
                button = modal.findChild(QPushButton, "discardPendingSetupChanges") if modal else None
                assert button is not None
                QTest.mouseClick(button, Qt.LeftButton)
            QTimer.singleShot(0, discard)
        window.close()
    request.addfinalizer(close_window)

    choose(window.navigation, "Setup")
    page = window.setup_page
    choose(page.navigator.section_list, "Libraries & Storage")
    tasks = page.libraries_storage_nav
    editor = page.folder_locations
    assert not editor.isVisible()
    assert not editor.intro_note.isVisible()
    assert not editor.status.isVisible()
    assert tasks.currentItem().text() == "Image libraries"
    assert page.library_table.isVisible()
    capture(window, "01_image_libraries")

    choose(tasks, "Image folders & backups")
    assert editor.groups["app"].isVisible()
    incoming = str(tmp_path / "incoming")
    field = editor.fields["ingest_directory"]
    field.setFocus()
    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(field, incoming)
    assert field.text() == incoming
    assert editor.dirty_groups() == ["app"]
    capture(window, "02_image_folders_draft")

    choose(tasks, "Image History & Versions")
    assert editor.groups["history"].isVisible()
    choose(tasks, "Global Data History")
    assert editor.groups["structured_history"].isVisible()
    choose(tasks, "Resize version folders")
    resize = editor.fields["output_root"]
    resize.setText(str(tmp_path / "resize-draft"))
    assert set(editor.dirty_groups()) == {"app", "resize"}
    capture(window, "03_resize_draft")

    page.navigator.search.setText("incoming images folder")
    page.navigator.search.setFocus()
    QTest.keyClick(page.navigator.search, Qt.Key_Return)
    qt_test_scope.settle()
    assert tasks.currentItem().text() == "Image folders & backups"
    assert field.isVisible() and field.text() == incoming
    page.navigator.search.clear()
    save = next(button for button in editor.groups["app"].findChildren(QPushButton)
                if button.text() == "Save Storage Folders")
    assert save.isVisible()
    recycle = editor.fields["recycle_directory"]
    recycle.setText(str(Path(incoming) / "recycle"))
    QTest.mouseClick(save, Qt.LeftButton)
    assert "Nothing was saved" in editor.group_status["app"].text()
    assert incoming == field.text()
    assert editor.dirty_groups() == ["app", "resize"]
    capture(window, "04_invalid_folder_recovery")
    recycle.clear()
    QTest.mouseClick(save, Qt.LeftButton)
    assert editor.dirty_groups() == ["resize"], editor.group_status["app"].text()
    assert AppSettings.load(settings_path).ingest_directory == incoming
    assert "Folders saved" in editor.group_status["app"].text()
    capture(window, "05_app_saved_resize_pending")

    choose(tasks, "Resize version folders")
    discard = next(button for button in editor.groups["resize"].findChildren(QPushButton)
                   if button.text() == "Discard Changes")
    QTest.mouseClick(discard, Qt.LeftButton)
    assert not editor.dirty_groups()
    assert AppSettings.load(settings_path).ingest_directory == incoming
    capture(window, "06_resize_discarded")
    choose(page.navigator.section_list, "Getting Started")
    assert not page.has_unsaved_changes()
    if output:
        assert len(reports) == 6
        assert not any(report["issues"] for report in reports), [
            (report["name"], report["issues"]) for report in reports
        ]
    close_window()
