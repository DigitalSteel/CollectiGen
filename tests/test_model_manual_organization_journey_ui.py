"""Synthetic Setup-to-organization journey through visible Models controls."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from tests.test_model_workspace import model_bytes


def test_setup_manual_folder_register_review_move_and_reopen_saved_models(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QApplication, QDialog, QDialogButtonBox, QFileDialog, QPushButton, QScrollArea,
    )

    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from qt_app.folder_locations import FolderLocationsDialog
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_relocation_dialog import ModelRelocationDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog, SelectedModelFilesDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    root = tmp_path / "manual-models"
    (root / "VAEs").mkdir(parents=True)
    originals = {}
    for index, path in enumerate((root / "chosen-lora.safetensors",
                                  root / "VAEs" / "chosen-vae.safetensors",
                                  root / "leave-unselected.safetensors")):
        content = model_bytes()[:-4] + index.to_bytes(4, "little")
        path.write_bytes(content)
        originals[path] = content
    lora, vae, untouched = tuple(originals)
    identities = {path: "sha256:" + hashlib.sha256(content).hexdigest()
                  for path, content in originals.items()}
    seed = tmp_path / "already-registered.safetensors"
    seed.write_bytes(model_bytes()[:-4] + b"seed")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    registry = ModelResourceRegistry(registry_path)
    seed_id = registry.register(inspect_model_resource(seed), role="checkpoint", family="Flux",
                                expected_registry=registry.snapshot()[1])
    destination = tmp_path / "organized-models"
    settings = AppSettings(ai_models_directory=str(root))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    settings.restore_last_dataset = False
    app = qt_test_scope.app
    capture_dir = os.environ.get("COLLECTIGEN_MANUAL_MODEL_ORGANIZATION_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_MANUAL_MODEL_ORGANIZATION_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    step = ["start"]
    errors = []
    deadline = time.monotonic() + (100 if capture_dir else 65)

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), (
            step[0], getattr(button, "text", lambda: "")())
        QTest.mouseClick(button, Qt.LeftButton)

    def choose_combo(combo, value):
        assert combo.isVisible() and combo.isEnabled()
        index = next((i for i in range(combo.count()) if combo.itemData(i) == value), -1)
        assert index > 0, (value, [combo.itemData(i) for i in range(combo.count())])
        combo.setFocus()
        QTest.keyClick(combo, Qt.Key_Home)
        for _ in range(index):
            QTest.keyClick(combo, Qt.Key_Down)
        assert combo.currentData() == value

    def select_row_check(workspace, path):
        from PySide6.QtCore import QPoint
        item = next(workspace.folder_files.topLevelItem(i)
                    for i in range(workspace.folder_files.topLevelItemCount())
                    if workspace.folder_files.topLevelItem(i).data(0, Qt.UserRole) == path)
        workspace.folder_files.scrollToItem(item)
        QTest.mouseClick(workspace.folder_files.viewport(), Qt.LeftButton,
                         pos=workspace.folder_files.visualItemRect(item).topLeft() + QPoint(15, 9))
        assert item.checkState(0) == Qt.Unchecked

    def configure_move(dialog):
        assert set(dialog._sources) == {identities[lora], identities[vae]}
        click(dialog.check_files)
        for path, role, family in ((lora, "lora", "SDXL"), (vae, "vae", "Anima")):
            item, source, declaration, media = dialog._sources[identities[path]]
            assert item.checkState(0) == Qt.Checked
            choose_combo(source, str(path))
            choose_combo(declaration, (role, family))
            choose_combo(media, "Images")

    def drive():
        try:
            assert time.monotonic() < deadline, step[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            workspace = next((widget for widget in visible if isinstance(widget, ModelWorkspaceDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, SelectedModelFilesDialog)), None)
            move = next((widget for widget in visible if isinstance(widget, ModelRelocationDialog)), None)
            folders = next((widget for widget in visible if isinstance(widget, FolderLocationsDialog)), None)
            current = step[0]
            if current == "start" and workspace is not None and workspace._task is None:
                assert workspace.start_panel.isVisible()
                assert not workspace.return_to_selector_button.isVisible()
                capture(workspace, "manual_folder_start")
                step[0] = "add"
                click(workspace.start_add_button)
            elif current == "add" and workspace is not None:
                step[0] = "folder_chooser"
                QTimer.singleShot(0, lambda: click(workspace.start_folder_button))
            elif current == "folder_chooser" and chooser is not None:
                assert Path(chooser.directory().absolutePath()) == root
                step[0] = "declare"
                click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open))
            elif current == "declare" and chooser is None and workspace is not None:
                if workspace._task is not None or workspace._index_preview is None:
                    return
                assert set(registry.snapshot()[0]["resources"]) == {seed_id}
                workspace.role.setFocus()
                QTest.keyClick(workspace.role, Qt.Key_Home)
                for _ in range(workspace.role.findText("lora")):
                    QTest.keyClick(workspace.role, Qt.Key_Down)
                workspace.family.setFocus()
                QTest.keyClick(workspace.family, Qt.Key_Home)
                for _ in range(workspace.family.findData("SDXL")):
                    QTest.keyClick(workspace.family, Qt.Key_Down)
                click(workspace.folder_advanced_button)
                click(workspace.assign_folder_button)
                workspace.folder_scope.setFocus()
                QTest.keyClick(workspace.folder_scope, Qt.Key_Down)
                assert workspace.folder_scope.currentText() == "VAEs"
                workspace.role.setFocus()
                QTest.keyClick(workspace.role, Qt.Key_Home)
                for _ in range(workspace.role.findText("vae")):
                    QTest.keyClick(workspace.role, Qt.Key_Down)
                workspace.family.setFocus()
                QTest.keyClick(workspace.family, Qt.Key_Home)
                for _ in range(workspace.family.findData("Anima")):
                    QTest.keyClick(workspace.family, Qt.Key_Down)
                click(workspace.assign_folder_button)
                workspace.folder_scope.setFocus()
                QTest.keyClick(workspace.folder_scope, Qt.Key_Home)
                click(workspace.select_page_button)
                assert len(workspace._folder_checked) == 3
                select_row_check(workspace, untouched)
                assert workspace._folder_checked == {lora, vae}
                step[0] = "review_registration"
                QTimer.singleShot(0, lambda: click(workspace.apply_index_button))
            elif current == "review_registration" and review is not None:
                assert review.files.topLevelItemCount() == 2
                assert "lora / SDXL: 1" in review.type_summary.text()
                assert "vae / Anima: 1" in review.type_summary.text()
                step[0] = "registered"
                click(review.confirm_button)
            elif current == "registered" and workspace is not None:
                if workspace._task is not None or len(registry.snapshot()[0]["resources"]) != 3:
                    return
                saved = registry.snapshot()[0]["resources"]
                assert set(saved) == {seed_id, identities[lora], identities[vae]}
                assert identities[untouched] not in saved
                for path, role, family in ((lora, "lora", "SDXL"), (vae, "vae", "Anima")):
                    assert saved[identities[path]]["declarations"][0]["role"] == role
                    assert saved[identities[path]]["declarations"][0]["family"] == family
                    assert path.read_bytes() == originals[path]
                assert workspace.resume_review_button.isVisible()
                assert workspace.registration_followup.isVisible()
                assert workspace.registration_setup_button.isVisible()
                assert not workspace.registration_organize_button.isVisible()
                assert not workspace.return_to_selector_button.isVisible()
                assert not destination.exists()
                capture(workspace, "registered_missing_folder_preference")
                step[0] = "folder_setup"
                QTimer.singleShot(0, lambda: click(workspace.registration_setup_button))
            elif current == "folder_setup" and folders is not None:
                editor = folders.editor
                field = editor.fields["default_destination"]
                assert not field.text()
                field.setFocus()
                QTest.keyClicks(field, str(destination))
                save = next(button for button in editor.groups["models"].findChildren(QPushButton)
                            if button.text() == "Save Model Settings")
                scroll = folders.findChild(QScrollArea)
                scroll.ensureWidgetVisible(save)
                click(save)
                assert editor.group_status["models"].text().startswith("Folders saved")
                assert registry.snapshot()[0]["workspace"]["default_destination"] == str(destination)
                capture(folders, "saved_folder_location")
                step[0] = "configured"
                click(folders.findChild(QDialogButtonBox).button(QDialogButtonBox.Close))
            elif current == "configured" and workspace is not None and folders is None:
                if workspace._task is not None:
                    return
                assert workspace.registration_organize_button.isVisible()
                assert set(registry.snapshot()[0]["resources"]) == {seed_id, identities[lora], identities[vae]}
                capture(workspace, "registered_ready_for_organization")
                step[0] = "choose_move"
                click(workspace.registration_organize_button)
            elif current == "choose_move" and move is not None:
                if move._task is not None or move._token is None:
                    return
                configure_move(move)
                step[0] = "cancel_preview"
                click(move.preview_button)
            elif current == "cancel_preview" and move is not None:
                if move._task is not None or move._preview is None:
                    return
                assert all(row.status == "ready" for row in move._preview.rows), move.status.text()
                assert {row.selection.source: row.destination for row in move._preview.rows} == {
                    lora: destination / lora.name, vae: destination / vae.name}
                assert str(lora) in move.details.toPlainText()
                assert str(destination / lora.name) in move.details.toPlainText()
                assert all(path.read_bytes() == content for path, content in originals.items())
                capture(move, "exact_organization_preview")
                step[0] = "reopen_move"
                click(move.close_button)
            elif current == "reopen_move" and workspace is not None and move is None:
                if workspace._task is not None:
                    return
                assert all(path.read_bytes() == content for path, content in originals.items())
                assert not destination.exists()
                assert set(registry.snapshot()[0]["resources"]) == {seed_id, identities[lora], identities[vae]}
                assert workspace.registration_organize_button.isVisible()
                step[0] = "reopened"
                click(workspace.registration_organize_button)
            elif current == "reopened" and move is not None:
                if move._task is not None or move._token is None:
                    return
                configure_move(move)
                step[0] = "approved_preview"
                click(move.preview_button)
            elif current == "approved_preview" and move is not None:
                if move._task is not None or move._preview is None:
                    return
                assert all(row.status == "ready" for row in move._preview.rows)
                assert {row.selection.source: row.destination for row in move._preview.rows} == {
                    lora: destination / lora.name, vae: destination / vae.name}
                click(move.check_ready)
                assert move.apply_button.isEnabled() and "2" in move.apply_button.text()
                capture(move, "reopened_ready_to_move")
                saved = registry.snapshot()[0]["resources"]
                for path in (lora, vae):
                    assert path.read_bytes() == originals[path]
                    assert {Path(loc["path"]) for loc in saved[identities[path]]["locations"]} == {path}
                assert untouched.read_bytes() == originals[untouched]
                assert identities[untouched] not in saved
                assert seed.read_bytes() == model_bytes()[:-4] + b"seed"
                assert not destination.exists()
                step[0] = "moved"
                click(move.apply_button)
            elif current == "moved" and move is not None:
                if move._task is not None or len(move.outcomes) != 2:
                    return
                assert [outcome.status for outcome in move.outcomes] == ["complete", "complete"]
                assert "All 2 selected model files moved" in move.review_summary.text()
                assert not move.apply_button.isVisible() and not move.check_ready.isVisible()
                assert move.close_button.text() == "Done — Back to Models"
                for source in (lora, vae):
                    target = destination / source.name
                    assert not source.exists()
                    assert target.read_bytes() == originals[source]
                assert untouched.read_bytes() == originals[untouched]
                assert seed.read_bytes() == model_bytes()[:-4] + b"seed"
                saved = registry.snapshot()[0]["resources"]
                assert set(saved) == {seed_id, identities[lora], identities[vae]}
                operations = registry.snapshot()[0]["model_relocations"]
                assert len(operations) == 2
                assert {record["phase"] for record in operations.values()} == {"complete"}
                for source in (lora, vae):
                    assert {Path(loc["path"]) for loc in saved[identities[source]]["locations"]} == {
                        destination / source.name}
                assert {Path(loc["path"]) for loc in saved[seed_id]["locations"]} == {seed}
                capture(move, "organization_saved_result")
                step[0] = "returned"
                click(move.close_button)
            elif current == "returned" and workspace is not None and move is None:
                if workspace._task is not None:
                    return
                assert not workspace.registration_organize_button.isVisible()
                assert set(registry.snapshot()[0]["resources"]) == {
                    seed_id, identities[lora], identities[vae]}
                assert "Organized 2 selected model files" in workspace.status.text()
                capture(workspace, "organization_return_to_models")
                step[0] = "reopen_models"
                click(next(box.button(QDialogButtonBox.Cancel)
                           for box in workspace.findChildren(QDialogButtonBox)
                           if box.button(QDialogButtonBox.Cancel) is not None
                           and box.button(QDialogButtonBox.Cancel).isVisible()))
            elif current == "reopen_models" and workspace is None:
                step[0] = "saved_reopen"
                QTimer.singleShot(0, lambda: click(page.models_workspace_button))
            elif current == "saved_reopen" and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                assert workspace.start_panel.isVisible()
                step[0] = "saved_browse"
                click(workspace.start_browse_button)
            elif current == "saved_browse" and workspace is not None:
                if workspace._task is not None:
                    return
                assert not workspace.start_panel.isVisible()
                saved = workspace.registry.snapshot()[0]["resources"]
                for source in (lora, vae):
                    assert {Path(loc["path"]) for loc in saved[identities[source]]["locations"]} == {
                        destination / source.name}
                assert workspace.models.topLevelItemCount() == 3
                assert not workspace.registration_followup.isVisible()
                capture(workspace, "organization_reopened_saved_models")
                step[0] = "done"
                driver.stop()
                click(next(box.button(QDialogButtonBox.Cancel)
                           for box in workspace.findChildren(QDialogButtonBox)
                           if box.button(QDialogButtonBox.Cancel) is not None
                           and box.button(QDialogButtonBox.Cancel).isVisible()))
        except Exception as exc:
            errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    driver.timeout.connect(drive)
    window = None
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        setup = next(navigation.item(i) for i in range(navigation.count())
                     if navigation.item(i).text() == "Setup")
        navigation.scrollToItem(setup)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton,
                         pos=navigation.visualItemRect(setup).center())
        qt_test_scope.settle()
        page = window.setup_page
        ai = next(page.navigator.section_list.item(i)
                  for i in range(page.navigator.section_list.count())
                  if "AI Tools & Models" in page.navigator.section_list.item(i).text())
        page.navigator.section_list.scrollToItem(ai)
        QTest.mouseClick(page.navigator.section_list.viewport(), Qt.LeftButton,
                         pos=page.navigator.section_list.visualItemRect(ai).center())
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        index = next(i for i in range(tabs.count()) if tabs.tabText(i) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        driver.start()
        click(page.models_workspace_button)
        while step[0] != "done" and not errors and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert not errors, "\n".join(errors)
        assert step[0] == "done", step[0]
        if capture_dir:
            assert not {Path(report["file"]).name: report["issues"]
                        for report in reports if report["issues"]}
            (output / "report.json").write_text(
                json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()
        if window is not None and window.isVisible():
            if window.setup_page.has_unsaved_changes():
                def discard_pending_setup():
                    modal = QApplication.activeModalWidget()
                    assert modal is not None, "Expected the pending Setup changes review"
                    button = modal.findChild(QPushButton, "discardPendingSetupChanges")
                    assert button is not None, "Expected the Setup Discard button"
                    click(button)
                QTimer.singleShot(0, discard_pending_setup)
            window.close()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
