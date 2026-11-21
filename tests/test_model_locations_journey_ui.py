"""Synthetic Setup-entry Model Locations route using visible controls and saved readback."""
from __future__ import annotations

import os
from pathlib import Path


def test_setup_model_locations_first_time_and_advanced_paths_save_and_leave(monkeypatch, tmp_path, qt_test_scope, request):
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea, QPushButton

    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import folder_locations
    from qt_app.main_window import TagManagerWindow

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(folder_locations, "MODEL_RESOURCES_PATH", registry_path)
    settings = AppSettings(ai_models_directory=str(tmp_path / "analysis"))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.restore_last_dataset = False
    app = qt_test_scope.app
    output = os.environ.get("COLLECTIGEN_MODEL_LOCATIONS_CAPTURE_DIR")
    capture_only = os.environ.get("COLLECTIGEN_MODEL_LOCATIONS_CAPTURE_ONLY", "")
    reports = []
    if output:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_MODEL_LOCATIONS_THEME", "dark"), False)
        visual.OUTPUT = Path(output)
        visual.OUTPUT.mkdir(parents=True, exist_ok=True)

    def capture(window, name):
        if output and (not capture_only or name == capture_only):
            reports.append(visual.capture(app, window, name, 1920, 1080))

    def choose_list(view, label):
        item = next(view.item(i) for i in range(view.count()) if label in view.item(i).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())

    def enter(field, value):
        field.setFocus()
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(field, value)
        assert field.text() == value

    def choose_model_task(page, label):
        view = page.model_locations_nav
        choose_list(view, label)
        qt_test_scope.settle()
        assert view.currentItem().text() == label

    def reveal(widget):
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(widget, 16, 16)
            parent = parent.parentWidget()
        qt_test_scope.settle()

    window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False), size=(1920, 1080))
    def close_test_window():
        if not window.isVisible():
            return
        page = window.setup_page
        if page.has_unsaved_changes():
            def discard_test_setup_draft():
                modal = QApplication.activeModalWidget()
                assert modal is not None
                button = modal.findChild(QPushButton, "discardPendingSetupChanges")
                assert button is not None
                QTest.mouseClick(button, Qt.LeftButton)
            QTimer.singleShot(0, discard_test_setup_draft)
        window.close()
    request.addfinalizer(close_test_window)
    choose_list(window.navigation, "Setup")
    qt_test_scope.settle()
    page = window.setup_page
    choose_list(page.navigator.section_list, "AI Tools & Models")
    qt_test_scope.settle()
    tabs = page.ai_sections.tabBar()
    location_index = next(i for i in range(tabs.count()) if tabs.tabText(i) == "Model Locations")
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(location_index).center())
    qt_test_scope.settle()
    editor = page.folder_locations
    assert page.model_locations_nav.currentItem().text() == "New model folders"
    reveal(editor.fields["default_destination"])
    archive = str(tmp_path / "archive")
    fast = str(tmp_path / "fast")
    enter(editor.fields["default_destination"], archive)
    assert "LoRA:" in editor.model_destination_preview.text()
    reveal(editor.model_destination_preview)
    capture(window, "01_first_time_locations")
    choose_model_task(page, "Fast storage")
    editor.storage_policy.mode.setFocus()
    QTest.keyClick(editor.storage_policy.mode, Qt.Key_End)
    assert editor.storage_policy.mode.currentData() == "tiered"
    assert editor.storage_policy.limit.value() == 100
    assert editor.storage_policy.reserve.value() == 20
    enter(editor.storage_policy.fast_root, fast)
    capture(window, "02_fast_storage")
    choose_model_task(page, "New model folders")
    assert editor.folder_details.isHidden()
    assert "LoRA:" in editor.model_destination_preview.text()

    reveal(editor.folder_details_button)
    QTest.mouseClick(editor.folder_details_button, Qt.LeftButton)
    assert not editor.folder_details.isHidden()
    enter(editor.family_root, archive)
    template = next(button for button in editor.folder_details.findChildren(QPushButton)
                    if button.text() == "Preview Image / Video Family Folders")
    reveal(template)
    QTest.mouseClick(template, Qt.LeftButton)
    sdxl = str(Path(archive) / "Images" / "SDXL")
    assert f"LoRA: {Path(sdxl) / 'LoRAs'}" in editor.model_destination_preview.text()
    assert f"VAE: {Path(sdxl) / 'VAEs'}" in editor.model_destination_preview.text()
    reveal(editor.family_destinations)
    capture(window, "03_advanced_destination_preview")
    reveal(editor.folder_details_button)
    QTest.mouseClick(editor.folder_details_button, Qt.LeftButton)
    assert editor.folder_details.isHidden()
    save = next(button for button in editor.groups["models"].findChildren(QPushButton)
                if button.text() == "Save Model Settings")
    reveal(save)
    QTest.mouseClick(save, Qt.LeftButton)
    assert not editor.dirty_groups(), editor.group_status["models"].text()
    assert "Folders saved" in editor.group_status["models"].text()
    capture(window, "04_saved_locations")
    saved = ModelResourceRegistry(registry_path).snapshot()[0]["workspace"]
    assert saved["default_destination"] == archive
    assert saved["family_destinations"]["Images:SDXL"] == sdxl
    assert saved["storage_policy"]["cache_limit_bytes"] == 100 * 2**30
    assert saved["storage_policy"]["minimum_free_bytes"] == 20 * 2**30
    choose_model_task(page, "Fast storage")
    editor.storage_policy.limit.setValue(0)
    reveal(save)
    QTest.mouseClick(save, Qt.LeftButton)
    assert page.model_locations_nav.currentItem().text() == "Fast storage"
    assert "positive cache limit" in editor.group_status["models"].text()
    capture(window, "05_invalid_cap_recovery")
    editor.storage_policy.limit.setValue(100)
    assert "Draft updated" in editor.group_status["models"].text()
    reveal(editor.storage_policy.advanced_button)
    QTest.mouseClick(editor.storage_policy.advanced_button, Qt.LeftButton)
    assert not editor.storage_policy.advanced.isHidden()
    reveal(editor.storage_policy.no_fixed_cap)
    assert editor.storage_policy.no_fixed_cap.isVisible()
    QTest.mouseClick(editor.storage_policy.no_fixed_cap, Qt.LeftButton, pos=QPoint(12, 7))
    assert editor.storage_policy.no_fixed_cap.isChecked(), editor.storage_policy.no_fixed_cap.geometry()
    assert not editor.storage_policy.limit.isEnabled()
    reveal(editor.storage_policy.advanced)
    capture(window, "06_advanced_no_fixed_cap")
    controls = (editor.storage_policy.fast_root, editor.storage_policy.limit,
                editor.storage_policy.reserve, editor.storage_policy.advanced_button)
    tops = [control.mapTo(window, QPoint(0, 0)).y() for control in controls]
    bottoms = [top + control.height() for top, control in zip(tops, controls)]
    assert all(bottoms[i] <= tops[i + 1] for i in range(len(tops) - 1)), list(zip(tops, bottoms))
    reveal(save)
    QTest.mouseClick(save, Qt.LeftButton)
    assert not editor.dirty_groups(), editor.group_status["models"].text()
    saved = ModelResourceRegistry(registry_path).snapshot()[0]["workspace"]
    assert saved["storage_policy"]["schema_version"] == 2
    assert saved["storage_policy"]["cache_limit_mode"] == "unlimited"
    assert saved["storage_policy"]["minimum_free_bytes"] == 20 * 2**30
    QTest.mouseClick(editor.storage_policy.advanced_button, Qt.LeftButton)
    assert editor.storage_policy.advanced.isHidden()
    page.navigator.search.setText("Fast storage advanced policy")
    page.navigator.search.setFocus()
    QTest.keyClick(page.navigator.search, Qt.Key_Return)
    qt_test_scope.settle()
    assert page.model_locations_nav.currentItem().text() == "Fast storage"
    assert editor.storage_policy.advanced.isVisible()
    assert editor.storage_policy.advanced_button.isChecked()
    page.navigator.search.clear()
    choose_model_task(page, "New model folders")
    enter(editor.fields["default_destination"], str(tmp_path / "draft-only"))
    choose_model_task(page, "Analysis model folder")
    enter(editor.fields["ai_models_directory"], str(tmp_path / "analysis-draft"))
    assert set(editor.dirty_groups()) == {"models", "analysis"}
    choose_model_task(page, "New model folders")
    assert editor.fields["default_destination"].text().endswith("draft-only")
    choose_model_task(page, "Analysis model folder")
    assert editor.fields["ai_models_directory"].text().endswith("analysis-draft")
    capture(window, "07_analysis_folder")
    analysis_discard = next(button for button in editor.groups["analysis"].findChildren(QPushButton)
                            if button.text() == "Discard Changes")
    QTest.mouseClick(analysis_discard, Qt.LeftButton)
    assert editor.dirty_groups() == ["models"]
    choose_model_task(page, "New model folders")
    model_discard = next(button for button in editor.groups["models"].findChildren(QPushButton)
                         if button.text() == "Discard Changes")
    QTest.mouseClick(model_discard, Qt.LeftButton)
    assert not editor.dirty_groups()
    other = next(i for i in range(tabs.count()) if i != location_index)
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(other).center())
    assert tabs.currentIndex() == other
    QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(location_index).center())
    assert tabs.currentIndex() == location_index
    assert not editor.dirty_groups()
    assert not Path(archive).exists() and not Path(fast).exists()
    if output:
        assert len(reports) == (1 if capture_only else 7)
        assert not any(report["issues"] for report in reports), [(r["name"], r["issues"]) for r in reports]
    # The independent synthetic component inventory may stage unrelated AI
    # configuration. Explicitly discard that test-only draft during teardown.
    close_test_window()
