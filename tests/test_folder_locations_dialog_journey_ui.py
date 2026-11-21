"""Visible contextual Folder Locations tasks, independent drafts, and recovery."""
from __future__ import annotations

import os
from pathlib import Path


def test_contextual_folder_tasks_save_and_recover(monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QPushButton

    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app.folder_locations import FolderLocationsDialog, open_folder_locations

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    settings_path = tmp_path / "settings.json"
    settings = AppSettings()
    settings.save = lambda: AppSettings.save(settings, path=settings_path)
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    output = os.environ.get("COLLECTIGEN_FOLDER_MODAL_CAPTURE_DIR")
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
        apply_theme(qt_test_scope.app, os.environ.get("COLLECTIGEN_FOLDER_MODAL_THEME", "dark"), False)
        visual.OUTPUT = Path(output)
        visual.OUTPUT.mkdir(parents=True, exist_ok=True)

    def capture(dialog, name):
        if output:
            reports.append(visual.capture(qt_test_scope.app, dialog, name, 1000, 850))

    def click(button):
        assert button.isVisible() and button.isEnabled(), button.text()
        QTest.mouseClick(button, Qt.LeftButton)

    def choose(editor, row):
        nav = editor.task_nav
        item = nav.item(row)
        nav.scrollToItem(item)
        QTest.mouseClick(nav.viewport(), Qt.LeftButton, pos=nav.visualItemRect(item).center())
        assert nav.currentRow() == row

    done = []
    def drive():
        dialog = next((widget for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, FolderLocationsDialog) and widget.isVisible()), None)
        assert dialog is not None
        editor = dialog.editor
        assert editor.task_nav.currentRow() == 0
        assert editor.groups["app"].isVisible()
        assert not editor.groups["models"].isVisible()
        capture(dialog, "01_image_folders")

        draft = str(tmp_path / "incoming")
        editor.fields["ingest_directory"].setText(draft)
        choose(editor, 1)
        assert editor.groups["history"].isVisible()
        choose(editor, 2)
        assert editor.groups["structured_history"].isVisible()
        choose(editor, 3)
        assert editor.groups["resize"].isVisible()
        choose(editor, 4)
        assert editor.groups["models"].isVisible()
        assert editor.model_sections.currentIndex() == 0
        assert editor.fields["ingest_directory"].text() == draft
        capture(dialog, "02_new_model_folders")
        click(editor.folder_details_button)
        assert editor.folder_details.isVisible()
        capture(dialog, "03_advanced_model_folders")
        click(editor.folder_details_button)
        choose(editor, 5)
        assert editor.model_sections.currentIndex() == 1
        capture(dialog, "04_fast_storage")
        choose(editor, 6)
        assert editor.groups["analysis"].isVisible()
        capture(dialog, "05_analysis_folder")

        choose(editor, 0)
        save = next(button for button in editor.groups["app"].findChildren(QPushButton)
                    if button.text() == "Save Storage Folders")
        click(save)
        assert not editor.dirty_groups(), editor.group_status["app"].text()
        assert AppSettings.load(settings_path).ingest_directory == draft
        capture(dialog, "06_saved")
        click(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close))
        done.append(True)

    QTimer.singleShot(0, drive)
    open_folder_locations(None, settings=settings, registry=registry,
                          resolution_path=tmp_path / "resolution.json")
    assert done
    if output:
        assert len(reports) == 6
        assert not any(report["issues"] for report in reports), reports
