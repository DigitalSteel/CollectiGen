"""Visible-control registration from the real shell using only synthetic files."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import pytest

from tests.test_model_workspace import model_bytes


def test_generate_picker_registers_existing_file_and_returns_exact_choice(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    model = tmp_path / "models" / "first-checkpoint.safetensors"
    model.parent.mkdir()
    original = model_bytes()
    model.write_bytes(original)
    identity = "sha256:" + hashlib.sha256(original).hexdigest()
    settings = AppSettings(ai_models_directory=str(model.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    state = ["selector"]
    errors = []
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_SELECTOR_RETURN_CAPTURE_DIR")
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
        apply_theme(app, "dark", False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)
    deadline = time.monotonic() + (75 if capture_dir else 45)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            workspace = next((widget for widget in visible if isinstance(widget, ModelWorkspaceDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            step = state[0]
            if step == "selector" and selector is not None:
                if selector._task is not None: return
                assert selector.empty_state.isVisible() and selector.find_models_button.isVisible()
                capture(selector, "generate_model_picker_empty")
                state[0] = "models"
                QTimer.singleShot(0, lambda: click(selector.manage_button))
            elif step == "models" and workspace is not None:
                if workspace._task is not None or not workspace.empty_models_panel.isVisible(): return
                assert workspace.return_to_selector_button.isVisible()
                assert not workspace.return_to_selector_button.isEnabled()
                capture(workspace, "picker_models_empty")
                state[0] = "file"
                QTimer.singleShot(0, lambda: click(workspace.empty_inspect_button))
            elif step == "file" and chooser is not None:
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None and field.isVisible()
                click(field)
                QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(field, model.name)
                QTest.keyClick(field, Qt.Key_Tab)
                state[0] = "open_file"
            elif step == "open_file" and chooser is not None:
                assert [Path(path) for path in chooser.selectedFiles()] == [model]
                state[0] = "declare"
                click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open))
            elif step == "declare" and chooser is None and workspace is not None:
                if workspace._task is not None or workspace._inspection is None: return
                workspace.role.setCurrentText("checkpoint")
                workspace.family.setText("SDXL")
                capture(workspace, "picker_model_declaration")
                state[0] = "registered"
                click(workspace.use_button)
            elif step == "registered" and workspace is not None:
                if workspace._task is not None or workspace.models.currentItem() is None: return
                assert workspace.models.currentItem().data(0, Qt.UserRole) == identity
                assert workspace.return_to_selector_button.isEnabled()
                capture(workspace, "picker_model_registered")
                state[0] = "returned"
                click(workspace.return_to_selector_button)
            elif step == "returned" and workspace is None and selector is not None:
                if selector._task is not None or selector.models.currentItem() is None: return
                row = selector.models.currentItem().data(0, Qt.UserRole)
                assert (row.resource_id, row.role, row.family) == (identity, "checkpoint", "SDXL")
                assert not selector.selected_resource_id
                capture(selector, "picker_exact_return_pending")
                state[0] = "used"
                click(selector.use_button)
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        qt_test_scope.settle()
        click(window.generation_page.begin_button)
        qt_test_scope.settle()
        plan = window._generation_dialog
        driver.start()
        click(plan.choose_resource_button)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert state[0] == "used"
        while "selected-resource" in plan._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.model_hash == identity.removeprefix("sha256:"), plan.status.text()
        assert plan.main_model_choice.text() == model.name
        assert plan._chosen_model_summary().startswith(model.name)
        assert plan.plan.request.model == ""
        assert plan.plan.request.resources[-1].name == "Registered Checkpoint"
        assert plan.resource_tree.topLevelItem(plan.resource_tree.topLevelItemCount() - 1).text(1) == model.name
        saved = ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
        assert identity in saved and model.read_bytes() == original
        if capture_dir:
            capture(plan, "generate_selected_model")
            assert len(reports) == 6
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_generate_picker_preserves_custom_name_during_browse_and_applies_after_save(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_selector_dialog import ModelSelectorDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    model = tmp_path / "models" / "existing.safetensors"
    model.parent.mkdir()
    model.write_bytes(model_bytes())
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    registry = ModelResourceRegistry(registry_path)
    identity = registry.register(inspect_model_resource(model), role="checkpoint", family="SDXL",
                                 expected_registry=registry.snapshot()[1])
    settings = AppSettings(ai_models_directory=str(model.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_PICKER_DRAFT_CAPTURE_DIR")
    captures = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_MODEL_PICKER_DRAFT_THEME", "dark"), False)
        output = Path(capture_dir); output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            captures.append(visual.capture(app, widget, name, 1220, 850))

    state = ["select"]
    errors = []
    deadline = time.monotonic() + 35

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            selector = next((widget for widget in QApplication.topLevelWidgets()
                             if isinstance(widget, ModelSelectorDialog) and widget.isVisible()), None)
            if selector is None or selector._task is not None:
                return
            if state[0] == "select":
                item = selector.models.topLevelItem(0)
                assert item is not None and item.data(0, Qt.UserRole).resource_id == identity
                selector.models.setCurrentItem(item)
                if selector.task_focused and not selector.more_options_button.isChecked():
                    click(selector.more_options_button)
                capture(selector, "01_selected_model")
                selector.display_name.setText("My saved model")
                selector.favorite.setChecked(True)
                state[0] = "filtered"
                selector.search.setText("no-matching-model")
            elif state[0] == "filtered":
                assert selector._current_row() is None
                assert len(selector._preference_drafts) == 1
                capture(selector, "02_filtered_pending_edit")
                state[0] = "restored"
                click(selector.use_button)
            elif state[0] == "restored":
                assert selector._current_row().resource_id == identity
                assert selector.display_name.text() == "My saved model" and selector.favorite.isChecked()
                capture(selector, "03_reviewed_pending_edit")
                state[0] = "saved"
                click(selector.save_preferences_button)
            elif state[0] == "saved":
                assert not selector._preference_drafts
                assert selector._current_row().resource_id == identity
                capture(selector, "04_saved_model_preferences")
                state[0] = "used"
                click(selector.use_button)
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        item = next(window.navigation.item(index) for index in range(window.navigation.count())
                    if window.navigation.item(index).text() == "Generate")
        window.navigation.scrollToItem(item)
        QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                         pos=window.navigation.visualItemRect(item).center())
        qt_test_scope.settle()
        click(window.generation_page.begin_button)
        qt_test_scope.settle()
        plan = window._generation_dialog
        driver.start()
        click(plan.choose_resource_button)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert state[0] == "used"
        while "selected-resource" in plan._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.model_hash == identity.removeprefix("sha256:")
        assert plan.main_model_choice.text() == "My saved model"
        user = ModelResourceRegistry(registry_path).snapshot()[0]["resources"][identity]["user"]
        assert (user["display_name"], user["favorite"]) == ("My saved model", True)
        assert model.read_bytes() == model_bytes()
        if capture_dir:
            capture(plan, "05_generate_selected_saved_model")
            assert len(captures) == 5
            assert not {Path(report["file"]).name: report["issues"] for report in captures if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": captures}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()


def test_generate_missing_model_location_recovers_then_uses_exact_copy(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workspace_dialog import ExactModelCopyDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    models = tmp_path / "models"; models.mkdir()
    original = models / "original.safetensors"
    original.write_bytes(model_bytes())
    registry = ModelResourceRegistry(registry_path)
    identity = registry.register(inspect_model_resource(original), role="checkpoint", family="SDXL",
                                 expected_registry=registry.snapshot()[1])
    copy = models / "exact-copy.safetensors"
    original.rename(copy)
    settings = AppSettings(ai_models_directory=str(models))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_MISSING_RETURN_CAPTURE_DIR")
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
        apply_theme(app, "dark", False)
        output = Path(capture_dir); output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    state = ["select"]
    errors = []
    deadline = time.monotonic() + (95 if capture_dir else 55)

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            repair = next((widget for widget in visible if isinstance(widget, ExactModelCopyDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            step = state[0]
            if step == "select" and selector is not None and selector._task is None:
                row = next(selector.models.topLevelItem(index)
                           for index in range(selector.models.topLevelItemCount())
                           if selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == identity)
                selector.models.setCurrentItem(row)
                capture(selector, "01_pending_missing_model")
                state[0] = "failed"
                click(selector.use_button)
            elif step == "failed" and selector is not None and selector._task is None:
                assert not selector.selected_resource_id
                assert "Nothing was applied" in selector.status.text()
                assert selector.repair_choice_button.isVisible()
                capture(selector, "02_failed_with_repair")
                state[0] = "cancel"
                click(selector.repair_choice_button)
            elif step == "cancel" and repair is not None:
                assert not repair.attached
                capture(repair, "03_exact_copy_start")
                state[0] = "after_cancel"
                click(repair.back)
            elif step == "after_cancel" and repair is None and selector is not None and selector._task is None:
                assert "No exact copy was added" in selector.status.text()
                assert selector.repair_choice_button.isVisible()
                assert not selector.selected_resource_id
                capture(selector, "04_cancel_retains_choice")
                state[0] = "choose_copy"
                click(selector.repair_choice_button)
            elif step == "choose_copy" and repair is not None:
                state[0] = "file"
                QTimer.singleShot(0, lambda: click(repair.choose))
            elif step == "file" and chooser is not None:
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None and field.isVisible()
                click(field)
                QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                assert Path(chooser.directory().absolutePath()) == models
                QTest.keyClicks(field, copy.name)
                QTest.keyClick(field, Qt.Key_Tab)
                state[0] = "open_file"
            elif step == "open_file" and chooser is not None:
                assert [Path(path) for path in chooser.selectedFiles()] == [copy]
                state[0] = "review_copy"
                click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open))
            elif step == "review_copy" and chooser is None and repair is not None and repair._task is None:
                assert repair.apply.isEnabled()
                assert not selector.selected_resource_id
                capture(repair, "05_exact_copy_verified")
                state[0] = "use_again"
                click(repair.apply)
            elif step == "use_again" and repair is None and selector is not None and selector._task is None:
                row = selector._current_row()
                assert (row.resource_id, row.role, row.family) == (identity, "checkpoint", "SDXL")
                assert not selector.selected_resource_id
                assert copy.read_bytes() == model_bytes()
                capture(selector, "06_repaired_pending_choice")
                state[0] = "used"
                click(selector.use_button)
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        item = next(window.navigation.item(index) for index in range(window.navigation.count())
                    if window.navigation.item(index).text() == "Generate")
        window.navigation.scrollToItem(item)
        QTest.mouseClick(window.navigation.viewport(), Qt.LeftButton,
                         pos=window.navigation.visualItemRect(item).center())
        qt_test_scope.settle()
        click(window.generation_page.begin_button)
        qt_test_scope.settle()
        plan = window._generation_dialog
        driver.start()
        click(plan.choose_resource_button)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert state[0] == "used"
        while "selected-resource" in plan._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.model_hash == identity.removeprefix("sha256:")
        assert plan.main_model_choice.text() == original.name  # The model's registered display name is retained.
        locations = ModelResourceRegistry(registry_path).snapshot()[0]["resources"][identity]["locations"]
        assert any(Path(location["path"]).resolve() == copy.resolve() for location in locations)
        if capture_dir:
            capture(plan, "07_generate_selected_repaired_model")
            assert len(reports) == 7
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_generate_guidance_returns_companions_but_blocks_unsupported_apply(monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_companion_readiness_dialog import ModelCompanionReadinessDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_companion_readiness import model

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    registry = ModelResourceRegistry(registry_path)
    identities = {}
    vae_path = tmp_path / "models" / "vae.safetensors"
    for index, (slot, role, family) in enumerate((
        ("main", "checkpoint", "Anima"), ("text_encoder", "text_encoder", "Qwen3"),
        ("vae", "vae", "Qwen-Image")), 1):
        inspection = model(tmp_path / "models" / f"{slot}.safetensors", index)
        registry.register(inspection, role=role, family=family, expected_registry=registry.snapshot()[1])
        identities[slot] = inspection.resource_id
    original_vae_bytes = vae_path.read_bytes()
    settings = AppSettings(ai_models_directory=str(tmp_path / "models"))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_root = os.environ.get("COLLECTIGEN_GENERATE_GUIDANCE_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = Path(capture_root) / "anima"
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            reports.append(visual.capture(app, widget, name, 1220, 850))
    state = ["choose_main"]
    errors = []
    deadline = time.monotonic() + 65

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            guidance = next((widget for widget in visible if isinstance(widget, ModelWorkflowGuidanceDialog)), None)
            review = next((widget for widget in visible if isinstance(widget, ModelCompanionReadinessDialog)), None)
            step = state[0]
            if step == "choose_main" and selector is not None:
                if selector._task is not None: return
                row = next((selector.models.topLevelItem(index)
                    for index in range(selector.models.topLevelItemCount())
                    if selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == identities["main"]), None)
                assert row is not None
                selector.models.setCurrentItem(row)
                state[0] = "main_selected"
                click(selector.use_button)
            elif step == "guidance" and guidance is not None:
                assert guidance.base_model_id.text() == identities["main"]
                assert guidance.target.currentData() == "circlestone-labs/anima-base-v1.0"
                assert guidance.tabs.tabText(0) == "Recommendation"
                assert not guidance.base_model_id.isVisible() and not guidance.tabs.isTabVisible(2)
                assert guidance.required_resources_button.isVisible()
                assert guidance.use_button.text() == "Use Generation Recommendation"
                assert not guidance.use_button.isEnabled()
                capture(guidance, "recommendation_start")
                click(guidance.customize_model_set)
                assert guidance.base_model_id.isVisible() and guidance.tabs.isTabVisible(2)
                capture(guidance, "customize_model_set")
                click(guidance.customize_model_set)
                assert not guidance.base_model_id.isVisible()
                guidance.goal.setText("Create a synthetic Anima image")
                state[0] = "review"
                click(guidance.required_resources_button)
            elif step in {"review", "next_companion"} and review is not None:
                if review._task is not None: return
                slot = "text_encoder" if step == "review" else "vae"
                row = next((review.rows.topLevelItem(index)
                    for index in range(review.rows.topLevelItemCount())
                    if review.rows.topLevelItem(index).data(0, Qt.UserRole).slot == slot), None)
                assert row is not None
                review.rows.setCurrentItem(row)
                if step == "review": capture(review, "required_resources")
                state[0] = "choose_" + slot
                click(review.locate)
            elif step in {"choose_text_encoder", "choose_vae"} and selector is not None:
                if selector._task is not None: return
                slot = step.removeprefix("choose_")
                row = next((selector.models.topLevelItem(index)
                    for index in range(selector.models.topLevelItemCount())
                    if selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == identities[slot]), None)
                assert row is not None
                selector.models.setCurrentItem(row)
                state[0] = "selected_" + slot
                click(selector.use_button)
            elif step in {"selected_text_encoder", "selected_vae"} and review is not None and selector is None:
                if review._task is not None: return
                slot = step.removeprefix("selected_")
                assert any(choice.slot == slot and choice.resource_id == identities[slot]
                           for choice in review.request.choices)
                if slot == "text_encoder":
                    state[0] = "next_companion"
                else:
                    assert any(choice.slot == "main" and choice.resource_id == identities["main"]
                               for choice in review.request.choices)
                    assert review.return_to_guidance_button.isEnabled()
                    capture(review, "reviewed_companions")
                    vae_path.write_bytes(original_vae_bytes + b"changed synthetic bytes")
                    state[0] = "failed_recheck"
                    click(review.recheck)
            elif step == "failed_recheck" and review is not None:
                if review._task is not None or not getattr(review.report, "review_id", ""): return
                vae_row = next((review.rows.topLevelItem(index)
                    for index in range(review.rows.topLevelItemCount())
                    if review.rows.topLevelItem(index).data(0, Qt.UserRole).slot == "vae"), None)
                assert vae_row is not None and vae_row.text(4) == "Failed", (
                    [(row.slot, row.verification) for row in review.report.rows],
                    [choice.slot for choice in review.request.choices],
                )
                assert not review.return_to_guidance_button.isEnabled()
                capture(review, "changed_companion_blocked")
                vae_path.write_bytes(original_vae_bytes)
                state[0] = "restored_recheck"
                click(review.recheck)
            elif step == "restored_recheck" and review is not None:
                if review._task is not None or not getattr(review.report, "review_id", ""): return
                vae_row = next((review.rows.topLevelItem(index)
                    for index in range(review.rows.topLevelItemCount())
                    if review.rows.topLevelItem(index).data(0, Qt.UserRole).slot == "vae"), None)
                assert vae_row is not None and vae_row.text(4) == "Verified"
                assert review.return_to_guidance_button.isEnabled()
                capture(review, "restored_companion_rechecked")
                state[0] = "returned"
                click(review.return_to_guidance_button)
            elif step == "returned" and guidance is not None and review is None:
                assert guidance.resource_bindings == {
                    "text_encoder": identities["text_encoder"], "vae": identities["vae"]}
                assert not {identities["text_encoder"], identities["vae"]} & set(guidance.verified_resource_ids)
                click(guidance.customize_model_set)
                assert guidance.companion_tree.isVisible()
                assert guidance.companion_id.text() == identities["text_encoder"]
                click(guidance.customize_model_set)
                state[0] = "preview"
                click(guidance.preview_button)
            elif step == "preview" and guidance is not None:
                assert guidance.plan is not None
                assert not guidance.use_button.isEnabled()
                capture(guidance, "unsupported_recommendation")
                state[0] = "blocked"
                click(guidance.buttons.button(QDialogButtonBox.Cancel))
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        qt_test_scope.settle()
        click(window.generation_page.begin_button)
        qt_test_scope.settle()
        plan = window._generation_dialog
        plan.positive.setPlainText("A synthetic blue sculpture")
        driver.start()
        click(plan.choose_resource_button)
        assert not errors, "\n".join(errors)
        assert state[0] == "main_selected"
        while "selected-resource" in plan._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.model_hash == identities["main"].removeprefix("sha256:"), plan.status.text()
        capture(plan, "selected_main_draft")
        state[0] = "guidance"
        click(plan.model_guidance_button)
        while state[0] != "blocked" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        driver.stop()
        assert not errors, "\n".join(errors)
        assert state[0] == "blocked"
        assert plan.plan.request.positive_prompt == "A synthetic blue sculpture"
        assert {resource.role: resource.id for resource in plan.plan.request.resources
                if resource.id in identities.values()} == {
            "checkpoint": identities["main"]}
        capture(plan, "cancel_preserves_draft")
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_generate_sdxl_recommendation_applies_to_saved_request(monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt, QTimer, QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit
    from shiboken6 import isValid
    import core.paths as paths
    from core.generation_planning import load_plan
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    from qt_app.model_selector_dialog import ModelSelectorDialog
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_companion_readiness import model

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    registry = ModelResourceRegistry(registry_path)
    inspection = model(tmp_path / "models" / "sdxl-base.safetensors")
    registry.register(inspection, role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    settings = AppSettings(ai_models_directory=str(inspection.path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    state = ["choose_main"]
    errors = []
    deadline = time.monotonic() + (180 if os.environ.get("COLLECTIGEN_GENERATE_GUIDANCE_CAPTURE_DIR") else 130)
    saved = tmp_path / "generation" / "reviewed-sdxl-plan.json"
    original_request = [None]
    recommended = [None]
    capture_root = os.environ.get("COLLECTIGEN_GENERATE_GUIDANCE_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = Path(capture_root) / "sdxl"
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_root:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            selector = next((widget for widget in visible if isinstance(widget, ModelSelectorDialog)), None)
            guidance = next((widget for widget in visible if isinstance(widget, ModelWorkflowGuidanceDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            browser = next((widget for widget in visible if isinstance(widget, SavedGenerationWorkDialog)), None)
            if state[0] == "choose_main" and selector is not None:
                if selector._task is not None: return
                row = next((selector.models.topLevelItem(index)
                    for index in range(selector.models.topLevelItemCount())
                    if selector.models.topLevelItem(index).data(0, Qt.UserRole).resource_id == inspection.resource_id), None)
                assert row is not None
                selector.models.setCurrentItem(row)
                state[0] = "main_selected"
                click(selector.use_button)
            elif state[0] == "guidance" and guidance is not None:
                assert guidance.base_model_id.text() == inspection.resource_id
                assert guidance.target.currentData() == "stabilityai/sdxl-base-1.0"
                assert guidance.tabs.tabText(0) == "Recommendation"
                assert not guidance.base_model_id.isVisible() and not guidance.tabs.isTabVisible(2)
                assert not guidance.required_resources_button.isVisible()
                assert "sdxl-base.safetensors" in guidance.selection_context.text()
                assert guidance.use_button.text() == "Use Generation Recommendation"
                assert not guidance.use_button.isEnabled()
                capture(guidance, "recommendation_start")
                click(guidance.customize_model_set)
                assert guidance.base_model_id.isVisible() and guidance.tabs.isTabVisible(2)
                capture(guidance, "customize_model_set")
                click(guidance.customize_model_set)
                QTest.mouseClick(guidance.goal, Qt.LeftButton)
                QTest.keyClicks(guidance.goal, "Create a synthetic studio portrait")
                state[0] = "preview"
                click(guidance.preview_button)
            elif state[0] == "preview" and guidance is not None:
                assert guidance.plan is not None and guidance.use_button.isEnabled()
                assert guidance.plan.generation_configuration.steps == 44
                recommended[0] = guidance.plan.recommended_generation_configuration
                assert recommended[0] is not None and recommended[0].steps != 44
                comparison = guidance.generation_preview.toPlainText().lower()
                assert "current request / recommended baseline / pending choice" in comparison
                assert "steps: current 44" in comparison
                capture(guidance, "reviewed_recommendation")
                state[0] = "cancelled"
                click(guidance.buttons.button(QDialogButtonBox.Cancel))
            elif state[0] == "guidance_restore" and guidance is not None:
                QTest.mouseClick(guidance.goal, Qt.LeftButton)
                QTest.keyClicks(guidance.goal, "Create a synthetic studio portrait")
                state[0] = "restore_preview"
                click(guidance.preview_button)
            elif state[0] == "restore_preview" and guidance is not None:
                assert guidance.plan is not None and guidance.plan.generation_configuration.steps == 44
                click(guidance.customize_model_set)
                tab = next(index for index in range(guidance.tabs.count())
                    if guidance.tabs.tabText(index) == "Generation Preview")
                QTest.mouseClick(guidance.tabs.tabBar(), Qt.LeftButton,
                    pos=guidance.tabs.tabBar().tabRect(tab).center())
                QApplication.processEvents()
                assert guidance.restore_button.isVisible() and guidance.restore_button.isEnabled()
                top = guidance.restore_button.mapTo(guidance.content_scroll.viewport(), QPoint(0, 0)).y()
                assert 0 <= top and top + guidance.restore_button.height() <= guidance.content_scroll.viewport().height()
                capture(guidance, "restore_choice")
                state[0] = "restored"
                click(guidance.restore_button)
            elif state[0] == "restored" and guidance is not None:
                assert guidance.plan.generation_configuration == recommended[0]
                assert plan.plan.request.steps == 44 and plan.plan.request.cfg_scale == 9.5
                capture(guidance, "restored_pending_recommendation")
                state[0] = "applied"
                click(guidance.use_button)
            elif state[0] == "save" and chooser is not None:
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None and field.isVisible()
                click(field)
                QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(field, str(saved))
                state[0] = "saved"
                button = chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Save)
                click(button)
                if chooser.isVisible():
                    QTimer.singleShot(100, lambda: QTest.mouseClick(button, Qt.LeftButton)
                                      if isValid(chooser) and chooser.isVisible() else None)
                driver.stop()
            elif state[0] == "resume" and browser is not None:
                if browser._task is not None: return
                rows = [browser.tree.topLevelItem(index) for index in range(browser.tree.topLevelItemCount())]
                exact = [row for row in rows if "sdxl-base.safetensors" in row.text(1)]
                assert len(exact) == 1, [(row.text(0), row.text(1)) for row in rows]
                assert "Model not chosen" not in exact[0].text(1)
                capture(browser, "resume_exact_checkpoint")
                browser.tree.setCurrentItem(exact[0])
                state[0] = "resumed"
                click(browser.open_button)
                driver.stop()
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        navigation = window.navigation
        item = next(navigation.item(index) for index in range(navigation.count())
                    if navigation.item(index).text() == "Generate")
        navigation.scrollToItem(item)
        QTest.mouseClick(navigation.viewport(), Qt.LeftButton, pos=navigation.visualItemRect(item).center())
        qt_test_scope.settle()
        click(window.generation_page.begin_button)
        qt_test_scope.settle()
        plan = window._generation_dialog
        QTest.mouseClick(plan.positive, Qt.LeftButton)
        QTest.keyClicks(plan.positive, "A synthetic studio portrait")
        driver.start()
        click(plan.choose_resource_button)
        assert not errors, "\n".join(errors)
        assert state[0] == "main_selected"
        while "selected-resource" in plan._pending and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        capture(plan, "selected_main_draft")
        click(plan.expert_settings)
        plan.tabs.widget(0).ensureWidgetVisible(plan.steps)
        QTest.mouseClick(plan.steps, Qt.LeftButton)
        QTest.keyClick(plan.steps, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(plan.steps, "44")
        QTest.keyClick(plan.steps, Qt.Key_Tab)
        plan.tabs.widget(0).ensureWidgetVisible(plan.cfg_scale)
        QTest.mouseClick(plan.cfg_scale, Qt.LeftButton)
        QTest.keyClick(plan.cfg_scale, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(plan.cfg_scale, "9.5")
        QTest.keyClick(plan.cfg_scale, Qt.Key_Tab)
        assert plan.plan.request.steps == 44 and plan.plan.request.cfg_scale == 9.5
        original_request[0] = plan.plan.request.to_dict()
        state[0] = "guidance"
        click(plan.model_guidance_button)
        while state[0] != "cancelled" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        while (any(isinstance(widget, ModelWorkflowGuidanceDialog) and widget.isVisible()
                   for widget in QApplication.topLevelWidgets())
               and not errors and time.monotonic() < deadline):
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert plan.plan.request.to_dict() == original_request[0]
        capture(plan, "cancel_preserves_custom_request")
        state[0] = "guidance_restore"
        click(plan.model_guidance_button)
        while state[0] != "applied" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert state[0] == "applied"
        assert plan.plan.request.positive_prompt == "A synthetic studio portrait"
        assert plan.main_model_choice.text() == inspection.path.name
        assert plan.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        recommended_changes = recommended[0].request_changes()
        for field in ("width", "height", "steps", "cfg_scale", "sampler", "scheduler"):
            assert getattr(plan.plan.request, field) == recommended_changes.get(field, original_request[0][field]), field
        assert plan.plan.request.positive_prompt == original_request[0]["positive_prompt"]
        assert plan.plan.request.seed == original_request[0]["seed"]
        assert "preflight" in plan.status.text().lower()
        capture(plan, "applied_recommendation")
        state[0] = "save"
        click(plan.save_button)
        while (not saved.is_file() or plan._pending) and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert saved.is_file() and not plan._pending, plan.status.text()
        reopened = load_plan(saved)
        assert reopened.request.positive_prompt == plan.plan.request.positive_prompt
        assert reopened.request.model_hash == plan.plan.request.model_hash
        for field in ("width", "height", "steps", "cfg_scale", "sampler", "scheduler"):
            assert getattr(reopened.request, field) == recommended_changes.get(field, original_request[0][field]), field
        assert reopened.request.seed == original_request[0]["seed"]
        assert reopened.target_context["model_guidance"]["family"] == "SDXL"
        capture(plan, "saved_recommendation")
        resume_prompt = "A synthetic studio portrait with a blue backdrop"
        plan.tabs.widget(0).ensureWidgetVisible(plan.positive)
        QTest.mouseClick(plan.positive, Qt.LeftButton)
        QTest.keyClick(plan.positive, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(plan.positive, resume_prompt)
        while plan.plan.request.positive_prompt != resume_prompt and time.monotonic() < deadline:
            QTest.qWait(20)
        assert plan.plan.request.positive_prompt == resume_prompt
        click(plan.close_button)
        while window._generation_dialog is not None and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert window._generation_dialog is None, plan.draft_status.text()
        assert plan._draft_path.is_file(), (plan._draft_path, plan.draft_status.text())
        state[0] = "resume"
        driver.start()
        click(window.generation_page.resume_button)
        while state[0] != "resumed" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert state[0] == "resumed"
        resumed = window._generation_dialog
        while (resumed.plan.request.model_hash != inspection.resource_id.removeprefix("sha256:")
                or resumed._pending) and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert resumed.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        assert resumed.plan.request.positive_prompt == resume_prompt
        assert resumed.main_model_choice.text() == inspection.path.name
        capture(resumed, "resumed_exact_checkpoint")
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_populated_setup_models_goal_entry_cancel_and_expert_browse(monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QPushButton, QScrollArea
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from core.resource_browser_view import folder_key

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    root = tmp_path / "models"; root.mkdir()
    model = root / "existing.safetensors"; original = model_bytes(); model.write_bytes(original)
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    registry = ModelResourceRegistry(registry_path)
    identity = registry.register(inspect_model_resource(model), role="lora", family="SDXL",
                                 expected_registry=registry.snapshot()[1])
    other = tmp_path / "other-models" / "second.safetensors"
    other.parent.mkdir()
    other.write_bytes(original[:-4] + b"next")
    registry.register(inspect_model_resource(other), role="checkpoint", family="Flux",
                      expected_registry=registry.snapshot()[1])
    settings = AppSettings(ai_models_directory=str(root))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    state = ["start"]
    errors = []
    dirty_before_browse = []
    capture_dir = os.environ.get("COLLECTIGEN_MODELS_BROWSE_CAPTURE_DIR")
    reports = []
    theme_ready = [False]
    if capture_dir:
        import qt_visual_test as visual
        from qt_app.theme import apply_theme
        from PySide6.QtGui import QFont, QFontDatabase
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)
    def capture(widget, name):
        if capture_dir:
            if not theme_ready[0]:
                if os.name == "nt":
                    font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
                    for font_name in ("segoeui.ttf", "segoeuib.ttf"):
                        assert QFontDatabase.addApplicationFont(str(font_root / font_name)) >= 0
                    app.setFont(QFont("Segoe UI", 10))
                apply_theme(app, os.environ.get("COLLECTIGEN_MODELS_BROWSE_THEME", "dark"), False)
                theme_ready[0] = True
            reports.append(visual.capture(app, widget, name, 1220, 850))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def unwind_test_dialogs():
        # This is failure cleanup for synthetic fixtures, not a product close
        # path. Bypass confirmation handlers so the original failure reaches
        # pytest instead of nesting an unattended modal after the driver stops.
        from shiboken6 import isValid
        for widget in reversed(QApplication.topLevelWidgets()):
            if (isValid(widget) and widget.isVisible()
                    and isinstance(widget, (ModelWorkspaceDialog, QFileDialog, QMessageBox))):
                QDialog.done(widget, QDialog.Rejected)

    window = None
    page = None

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            dialog = next((widget for widget in visible if isinstance(widget, ModelWorkspaceDialog)), None)
            chooser = next((widget for widget in visible if isinstance(widget, QFileDialog)), None)
            if state[0] == "start" and dialog is not None:
                if dialog._task is not None or not dialog._registry_loaded: return
                assert dialog.start_panel.isVisible() and not dialog.management_splitter.isVisible()
                assert dialog.dialog_commands.bar._group == "Start"
                capture(dialog, "01_start")
                state[0] = "add"
                click(dialog.start_add_button)
            elif state[0] == "add" and dialog is not None:
                assert dialog.start_folder_button.isVisible()
                state[0] = "cancel_folder"
                QTimer.singleShot(0, lambda: click(dialog.start_folder_button))
            elif state[0] == "cancel_folder" and chooser is not None:
                state[0] = "returned"
                box = chooser.findChild(QDialogButtonBox)
                click(box.button(QDialogButtonBox.Cancel))
            elif state[0] == "returned" and chooser is None and dialog is not None:
                assert dialog.start_panel.isVisible() and dialog.start_add_panel.isVisible()
                assert len(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == 2
                dirty_before_browse.append(set(window.setup_page._dirty_sections))
                state[0] = "browse"
                click(dialog.start_browse_button)
            elif state[0] == "browse" and dialog is not None:
                assert dialog.management_splitter.isVisible() and dialog.models.topLevelItemCount() == 2
                assert not dialog.browser.presentation_controls.isVisible()
                assert dialog.management_view_button.isVisible()
                assert dialog.unselected_model_detail.isVisible()
                assert not dialog.tabs.isVisible()
                assert not dialog.browser.summary.isVisible()
                assert "2 matching models" in dialog.count.text()
                capture(dialog, "02_browse_default")
                state[0] = "customize"
                click(dialog.management_view_button)
            elif state[0] == "customize" and dialog is not None:
                assert dialog.browser.presentation_controls.isVisible()
                capture(dialog, "03_browse_customized")
                folder = folder_key(str(root))
                dialog.browser.folders.setCurrentItem(dialog.browser._folder_items[folder])
                assert dialog.models.topLevelItemCount() == 1
                assert dialog.models.topLevelItem(0).data(0, Qt.UserRole) == identity
                state[0] = "scoped"
                click(dialog.management_view_button)
            elif state[0] == "scoped" and dialog is not None:
                assert dialog.management_folder_scope.isVisible()
                assert dialog.models.topLevelItemCount() == 1
                capture(dialog, "04_folder_scope_recovery")
                state[0] = "cleared"
                click(dialog.management_clear_folder_button)
            elif state[0] == "cleared" and dialog is not None:
                assert dialog.models.topLevelItemCount() == 2
                assert not dialog.management_folder_scope.isVisible()
                capture(dialog, "05_all_folders_restored")
                dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
                assert not dialog.unselected_model_detail.isVisible()
                assert dialog.tabs.isVisible() and dialog.detail.isVisible()
                capture(dialog, "06_selected_model_details")
                assert model.read_bytes() == original
                state[0] = "done"
                driver.stop()
                box = next(box for box in dialog.findChildren(QDialogButtonBox)
                           if box.button(QDialogButtonBox.Cancel) is not None and box.button(QDialogButtonBox.Cancel).isVisible())
                click(box.button(QDialogButtonBox.Cancel))
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            print(f"Models browse journey failed: {errors[-1]}", flush=True)
            driver.stop()
            QTimer.singleShot(0, unwind_test_dialogs)

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        def choose_list(view, label):
            item = next(view.item(index) for index in range(view.count()) if label in view.item(index).text())
            view.scrollToItem(item)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())
        choose_list(window.navigation, "Setup")
        qt_test_scope.settle()
        page = window.setup_page
        choose_list(page.navigator.section_list, "AI Tools & Models")
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        index = next(index for index in range(tabs.count()) if tabs.tabText(index) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea): parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        # Startup inventory can stage a visible JoyCaption memory recommendation
        # while Models is open. Let that independent Setup change settle before
        # recording the browse-only dirty baseline.
        inventory_deadline = time.monotonic() + 15
        while page._component_inventory_task is not None and time.monotonic() < inventory_deadline:
            QTest.qWait(20)
            time.sleep(0.001)
        assert page._component_inventory_task is None, "Setup component inventory did not settle"
        deadline = time.monotonic() + 25
        driver.start()
        click(page.models_workspace_button)
        assert not errors, "\n".join(errors)
        assert state[0] == "done"
        assert dirty_before_browse and page._dirty_sections == dirty_before_browse[0]
        if capture_dir:
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            evidence = build_test_evidence(Path(__file__).resolve().parents[1], VERSION, Path(__file__))
            (output / "report.json").write_text(json.dumps({**evidence, "captures": reports}, indent=2), encoding="utf-8")
        if page.has_unsaved_changes():
            def discard_setup_draft():
                prompt = next(widget for widget in QApplication.topLevelWidgets()
                              if isinstance(widget, QMessageBox) and widget.isVisible())
                click(prompt.findChild(QPushButton, "discardPendingSetupChanges"))
            QTimer.singleShot(0, discard_setup_draft)
        assert window.close()
    finally:
        driver.stop()
        unwind_test_dialogs()
        if window is not None and window.isVisible():
            if page is not None and page.has_unsaved_changes():
                def discard_pending_setup():
                    prompt = next(widget for widget in QApplication.topLevelWidgets()
                                  if isinstance(widget, QMessageBox) and widget.isVisible())
                    click(prompt.findChild(QPushButton, "discardPendingSetupChanges"))
                QTimer.singleShot(0, discard_pending_setup)
            window.close()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_models_reviewed_generation_setup_reaches_new_saved_generate_draft(monkeypatch, tmp_path, qt_test_scope):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox, QScrollArea
    import core.paths as paths
    from core.generation_planning import load_plan
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app import generation_workflow
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
    from tests.test_model_companion_readiness import model

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "MODEL_RESOURCES_PATH", registry_path)
    monkeypatch.setattr(generation_workflow, "USER_DATA_DIR", tmp_path)
    inspection = model(tmp_path / "models" / "sdxl-base.safetensors")
    registry = ModelResourceRegistry(registry_path)
    registry.register(inspection, role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    settings = AppSettings(ai_models_directory=str(inspection.path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    saved = tmp_path / "generation" / "models-reviewed-plan.json"
    state = ["start"]
    original_models = []
    errors = []
    deadline = time.monotonic() + 40
    capture_root = os.environ.get("COLLECTIGEN_MODELS_HANDOFF_CAPTURE_DIR")
    reports = []
    if capture_root:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        theme = os.environ.get("COLLECTIGEN_MODELS_HANDOFF_THEME", "dark")
        assert theme in {"dark", "light"}
        apply_theme(app, theme, False)
        output = Path(capture_root)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name, size=(1220, 850)):
        if capture_root:
            reports.append(visual.capture(app, widget, name, *size))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), state[0]
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, state[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            models = next((widget for widget in visible if isinstance(widget, ModelWorkspaceDialog)), None)
            guidance = next((widget for widget in visible if isinstance(widget, ModelWorkflowGuidanceDialog)), None)
            if state[0] == "start" and models is not None:
                if models._task is not None or not models._registry_loaded: return
                assert models.dialog_commands.bar._group == "Start"
                original_models.append(models)
                state[0] = "browse"
                capture(models, "models_start")
                click(models.start_browse_button)
            elif state[0] == "browse" and models is not None:
                if models._task is not None or models.models.topLevelItemCount() == 0: return
                row = next(models.models.topLevelItem(index)
                    for index in range(models.models.topLevelItemCount())
                    if models.models.topLevelItem(index).data(0, Qt.UserRole) == inspection.resource_id)
                models.models.scrollToItem(row)
                QTest.mouseClick(models.models.viewport(), Qt.LeftButton,
                    pos=models.models.visualItemRect(row).center())
                assert models.models.currentItem() is row
                bar = models.dialog_commands.bar
                start_index = next(index for index in range(bar.tabs.count()) if bar.tabs.tabData(index) == "Start")
                state[0] = "start choose"
                QTest.mouseClick(bar.tabs, Qt.LeftButton, pos=bar.tabs.tabRect(start_index).center())
            elif state[0] == "start choose" and models is not None:
                assert models.dialog_commands.bar._group == "Start"
                state[0] = "planning"
                click(models.start_choose_button)
            elif state[0] == "planning" and models is not None:
                assert models.dialog_commands.bar._group == "Planning"
                assert models.planning_panel.isVisible() and not models.management_splitter.isVisible()
                assert models.planning_heading.text() == "Choose a model plan"
                assert "sdxl-base.safetensors" in models.planning_summary.text()
                capture(models, "models_planning_default", (1050, 850))
                click(models.planning_browser_button)
                assert models.management_splitter.isVisible()
                assert not models.use_button.isVisible()
                assert models.models.currentItem().data(0, Qt.UserRole) == inspection.resource_id
                capture(models, "models_planning_browse")
                click(models.planning_browser_button)
                assert not models.management_splitter.isVisible()
                bar = models.dialog_commands.bar
                command = next(button for item, button in bar._buttons if item.key == "models.plan_generation")
                if models._task is not None or not command.isEnabled(): return
                state[0] = "opening guidance"
                if command.isVisible():
                    click(command)
                else:
                    click(bar.overflow)
                    menu = bar.overflow_menu
                    action = next(action for action in menu.actions() if action.text() == "Recommend for Image Generation…")
                    QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
                state[0] = "guidance"
            elif state[0] == "guidance" and guidance is not None:
                assert guidance.workflow.currentData() == "generation"
                assert guidance.use_button.text() == "Use Generation Recommendation"
                assert not guidance.base_model_id.isVisible()
                state[0] = "editing"
                capture(guidance, "recommendation_start")
                click(guidance.customize_model_set)
                assert guidance.base_model_id.isVisible()
                capture(guidance, "recommendation_expert")
                click(guidance.customize_model_set)
                assert not guidance.base_model_id.isVisible()
                QTest.mouseClick(guidance.goal, Qt.LeftButton)
                QTest.keyClicks(guidance.goal, "Create a synthetic portrait")
                guidance.content_scroll.ensureWidgetVisible(guidance.preview_button)
                QApplication.processEvents()
                assert guidance.preview_button.isVisible()
                state[0] = "preview"
                click(guidance.preview_button)
            elif state[0] == "preview" and guidance is not None:
                if not guidance.use_button.isEnabled(): return
                assert guidance.plan.request.workflow_kind == "generation"
                state[0] = "continue"
                capture(guidance, "reviewed_recommendation")
                click(guidance.use_button)
            elif state[0] == "continue" and models is not None and guidance is None:
                assert models.generation_handoff is not None
                assert models.continue_generation_button.isVisible()
                assert models.planning_panel.isVisible() and not models.management_splitter.isVisible()
                assert models.planning_heading.text() == "Reviewed image setup"
                assert "Image setup reviewed" in models.planning_summary.text()
                state[0] = "handoff"
                capture(models, "models_continue", (1050, 850))
                click(models.continue_generation_button)
            elif state[0] == "handoff":
                message = next((widget for widget in visible if isinstance(widget, QMessageBox)), None)
                if message is not None:
                    assert message.windowTitle() == "Leave Setup with unsaved changes", (message.windowTitle(), message.text())
                    return_to_setup = next(button for button in message.buttons() if button.text() == "Return to Setup")
                    state[0] = "returned setup"
                    click(return_to_setup)
                elif getattr(window, "_generation_dialog", None) is not None:
                    state[0] = "opened"
                    driver.stop()
            elif state[0] == "returned setup" and page.models_generation_return_panel.isVisible():
                assert models is None
                assert page._dirty_sections
                assert getattr(window, "_generation_dialog", None) is None
                assert page._retained_model_generation_dialog is original_models[0]
                capture(window, "setup_return_with_review", (1920, 1080))
                state[0] = "resumed models"
                QTimer.singleShot(0, lambda: click(page.models_generation_return_panel.action_button))
            elif state[0] == "resumed models" and models is not None:
                assert models is original_models[0]
                assert models.generation_handoff is not None
                assert models.dialog_commands.bar._group == "Planning"
                assert models.planning_panel.isVisible() and not models.management_splitter.isVisible()
                capture(models, "resumed_reviewed_models")
                state[0] = "handoff retry"
                click(models.continue_generation_button)
            elif state[0] == "handoff retry":
                message = next((widget for widget in visible if isinstance(widget, QMessageBox)), None)
                if message is not None:
                    assert message.windowTitle() == "Leave Setup with unsaved changes"
                    discard = next(button for button in message.buttons() if button.text() == "Discard Changes")
                    state[0] = "leaving setup"
                    click(discard)
            elif state[0] == "leaving setup" and getattr(window, "_generation_dialog", None) is not None:
                state[0] = "opened"
                driver.stop()
        except Exception as exc:
            errors.append(f"{state[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        def choose_list(view, label):
            item = next(view.item(index) for index in range(view.count()) if label in view.item(index).text())
            view.scrollToItem(item)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())
        choose_list(window.navigation, "Setup")
        qt_test_scope.settle()
        page = window.setup_page
        choose_list(page.navigator.section_list, "AI Tools & Models")
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        index = next(index for index in range(tabs.count()) if tabs.tabText(index) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea): parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        driver.start()
        click(page.models_workspace_button)
        while state[0] != "opened" and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert state[0] == "opened"
        while getattr(window, "_generation_dialog", None) is None and not errors and time.monotonic() < deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        plan = window._generation_dialog
        assert plan.plan.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        assert plan.plan.goal == "Create a synthetic portrait"
        assert not plan._pending
        capture(window, "generate_reviewed_draft", (1920, 1080))
        monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
            lambda *_args, **_kwargs: (str(saved), "Generation plan (*.json)")))
        click(plan.save_button)
        save_deadline = time.monotonic() + 30
        while (not saved.is_file() or plan._pending) and not errors and time.monotonic() < save_deadline:
            QTest.qWait(20)
        assert not errors, "\n".join(errors)
        assert saved.is_file() and not plan._pending, plan.status.text()
        reopened = load_plan(saved)
        assert reopened.request.model_hash == inspection.resource_id.removeprefix("sha256:")
        assert reopened.goal == "Create a synthetic portrait"
        assert reopened.target_context["model_guidance"]["family"] == "SDXL"
        capture(window, "generate_saved_draft", (1920, 1080))
        if capture_root:
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
        click(plan.close_button)
        while getattr(window, "_generation_dialog", None) is not None and time.monotonic() < deadline:
            QTest.qWait(20)
        assert getattr(window, "_generation_dialog", None) is None
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


@pytest.mark.parametrize("mode", ("restore_changed", "exclude_held", "scan_retry"))
def test_setup_folder_registration_scope_review_and_saved_result(monkeypatch, tmp_path, qt_test_scope, mode):
    from PySide6.QtCore import Qt, QTimer, QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QPushButton, QScrollArea
    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
    from core.model_workspace import ModelWorkspace
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog, SelectedModelFilesDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    root = tmp_path / "models"; root.mkdir()
    originals = {}
    (root / "VAEs").mkdir()
    for index in range(2):
        path = (root / "VAEs" if index else root) / f"example-{index}.safetensors"
        originals[path] = model_bytes()[:-4] + index.to_bytes(4, "little")
        path.write_bytes(originals[path])
    held = root / "unrecognized.ckpt"; held.write_bytes(b"synthetic unsupported file")
    changed_path = next(path for path in originals if path.parent.name == "VAEs")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    existing = tmp_path / "previously-registered.safetensors"
    existing.write_bytes(model_bytes()[:-4] + b"seed")
    registry = ModelResourceRegistry(registry_path)
    existing_id = registry.register(inspect_model_resource(existing), role="checkpoint", family="Flux",
                                    expected_registry=registry.snapshot()[1])
    settings = AppSettings(ai_models_directory=str(root))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    scan_attempts = [0]
    if mode == "scan_retry":
        normal_scan = ModelWorkspace.preview_folder
        def unavailable_once(workspace, *args, **kwargs):
            scan_attempts[0] += 1
            if scan_attempts[0] == 1:
                raise OSError("Synthetic model folder temporarily unavailable")
            return normal_scan(workspace, *args, **kwargs)
        monkeypatch.setattr(ModelWorkspace, "preview_folder", unavailable_once)
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    step = ["open_models"]
    done = [False]
    errors = []
    deadline = time.monotonic() + (65 if mode in {"exclude_held", "scan_retry"} else 45)
    reports = []
    capture_dir = (os.environ.get("COLLECTIGEN_MODEL_FOLDER_RETRY_CAPTURE_DIR") if mode == "scan_retry"
        else os.environ.get("COLLECTIGEN_MODEL_FOLDER_HELD_CAPTURE_DIR") if mode == "exclude_held" else None)
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme
        if os.name == "nt":
            font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for name in ("segoeui.ttf", "segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
            app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, os.environ.get("COLLECTIGEN_MODEL_FOLDER_RETRY_THEME", "dark")
            if mode == "scan_retry" else "dark", False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), f"Unavailable at {step[0]}"
        QTest.mouseClick(button, Qt.LeftButton)

    def drive():
        try:
            assert time.monotonic() < deadline, step[0]
            dialogs = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            workspace = next((widget for widget in dialogs if isinstance(widget, ModelWorkspaceDialog)), None)
            chooser = next((widget for widget in dialogs if isinstance(widget, QFileDialog)), None)
            review = next((widget for widget in dialogs if isinstance(widget, SelectedModelFilesDialog)), None)
            if step[0] == "open_models" and workspace is not None and workspace._task is None:
                assert workspace.start_panel.isVisible() and workspace.dialog_commands.bar._group == "Start"
                capture(workspace, "setup_folder_start")
                step[0] = "add_models"
                click(workspace.start_add_button)
            elif step[0] == "add_models" and workspace is not None:
                assert workspace.start_folder_button.isVisible()
                step[0] = "choose_folder"
                QTimer.singleShot(0, lambda: click(workspace.start_folder_button))
            elif step[0] == "choose_folder" and chooser is not None:
                assert Path(chooser.directory().absolutePath()) == root
                step[0] = "scan_failed" if mode == "scan_retry" else "assign"
                click(chooser.findChild(QDialogButtonBox).button(QDialogButtonBox.Open))
            elif step[0] == "scan_failed" and chooser is None and workspace is not None:
                if workspace._task is not None: return
                assert scan_attempts == [1] and workspace._index_preview is None
                assert "Folder review failed" in workspace.folder_summary.text()
                assert "Scanning" not in workspace.folder_summary.text()
                assert workspace.retry_folder_button.isVisible() and workspace.retry_folder_button.isEnabled()
                assert workspace.choose_another_folder_button.isVisible()
                assert set(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == {existing_id}
                capture(workspace, "setup_folder_scan_failed")
                step[0] = "assign"
                click(workspace.retry_folder_button)
            elif step[0] == "assign" and chooser is None and workspace is not None:
                if workspace._task is not None or workspace._index_preview is None: return
                if mode == "scan_retry":
                    assert scan_attempts == [2]
                    assert not workspace.retry_folder_button.isVisible()
                    capture(workspace, "setup_folder_retry_review")
                assert set(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == {existing_id}
                workspace.role.setFocus()
                QTest.keyClick(workspace.role, Qt.Key_Home)
                for _ in range(workspace.role.findText("lora")): QTest.keyClick(workspace.role, Qt.Key_Down)
                workspace.family.setFocus()
                QTest.keyClick(workspace.family, Qt.Key_Home)
                for _ in range(workspace.family.findData("SDXL")): QTest.keyClick(workspace.family, Qt.Key_Down)
                click(workspace.folder_advanced_button)
                click(workspace.assign_folder_button)
                workspace.folder_scope.setFocus()
                QTest.keyClick(workspace.folder_scope, Qt.Key_Down)
                assert workspace.folder_scope.currentText() == "VAEs"
                workspace.role.setFocus()
                QTest.keyClick(workspace.role, Qt.Key_Home)
                for _ in range(workspace.role.findText("vae")): QTest.keyClick(workspace.role, Qt.Key_Down)
                workspace.family.setFocus()
                QTest.keyClick(workspace.family, Qt.Key_Home)
                for _ in range(workspace.family.findData("Anima")): QTest.keyClick(workspace.family, Qt.Key_Down)
                click(workspace.assign_folder_button)
                workspace.folder_scope.setFocus()
                QTest.keyClick(workspace.folder_scope, Qt.Key_Home)
                click(workspace.select_page_button)
                assert len(workspace._folder_checked) == 2
                step[0] = "cancel_review"
                QTimer.singleShot(0, lambda: click(workspace.apply_index_button))
            elif step[0] == "cancel_review" and review is not None:
                assert review.files.topLevelItemCount() == 2
                assert "2 checked files" in review.summary.text()
                assert "1 held file is excluded" in review.summary.text()
                step[0] = "reopen_review"
                click(review.cancel_button)
            elif step[0] == "reopen_review" and review is None and workspace is not None:
                assert len(workspace._folder_checked) == 2
                assert set(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == {existing_id}
                changed_path.write_bytes(model_bytes()[:-4] + b"stale")
                step[0] = "confirm_review"
                QTimer.singleShot(0, lambda: click(workspace.apply_index_button))
            elif step[0] == "confirm_review" and review is not None:
                assert review.files.topLevelItemCount() == 2
                assert "lora / SDXL: 1" in review.type_summary.text()
                assert "vae / Anima: 1" in review.type_summary.text()
                step[0] = "registration_failed"
                click(review.confirm_button)
            elif step[0] == "registration_failed" and workspace is not None:
                if workspace._task is not None: return
                assert set(ModelResourceRegistry(registry_path).snapshot()[0]["resources"]) == {existing_id}
                assert workspace.recheck_review_button.isVisible()
                assert workspace.recheck_review_button.text() == "Recheck Reviewed Files"
                assert len(workspace._folder_checked) == 2
                if mode != "exclude_held": changed_path.write_bytes(originals[changed_path])
                step[0] = "rechecked"
                click(workspace.recheck_review_button)
            elif step[0] == "rechecked" and workspace is not None:
                if workspace._task is not None or workspace._review_requires_check: return
                if mode == "exclude_held":
                    assert workspace.review_held_button.isVisible()
                    click(workspace.review_held_button)
                    item = workspace.folder_files.currentItem()
                    assert item is not None and item.text(1) == "Held"
                    assert item.data(0, Qt.UserRole) == changed_path
                    reason = item.data(0, Qt.UserRole + 1)
                    assert reason and reason in item.text(4) and reason in workspace.file_evidence.toPlainText()
                    assert not workspace.apply_index_button.isEnabled()
                    capture(workspace, "setup_folder_held_decision")
                    QTest.mouseClick(workspace.folder_files.viewport(), Qt.LeftButton,
                        pos=workspace.folder_files.visualItemRect(item).topLeft() + QPoint(15, 9))
                    assert changed_path not in workspace._folder_checked
                    assert workspace.apply_index_button.isEnabled()
                assert workspace.apply_index_button.isEnabled()
                step[0] = "confirm_review_again"
                QTimer.singleShot(0, lambda: click(workspace.apply_index_button))
            elif step[0] == "confirm_review_again" and review is not None:
                assert review.files.topLevelItemCount() == (1 if mode == "exclude_held" else 2)
                if mode == "exclude_held":
                    assert "2 held files" in review.summary.text()
                    capture(review, "setup_folder_exact_subset")
                step[0] = "registered"
                click(review.confirm_button)
            elif step[0] == "registered" and workspace is not None:
                expected_count = 2 if mode == "exclude_held" else 3
                if workspace._task is not None or workspace.models.topLevelItemCount() != expected_count: return
                assert workspace.browser.isVisible() and workspace.models.currentItem() is not None
                saved = ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                assert len(saved) == expected_count and existing_id in saved
                expected_declarations = {("lora", "SDXL")} if mode == "exclude_held" else {("lora", "SDXL"), ("vae", "Anima")}
                assert {(record["declarations"][0]["role"], record["declarations"][0]["family"])
                        for identity, record in saved.items() if identity != existing_id} == expected_declarations
                assert all(path.read_bytes() == (model_bytes()[:-4] + b"stale" if mode == "exclude_held" and path == changed_path else content)
                           for path, content in originals.items())
                assert held.read_bytes() == b"synthetic unsupported file"
                if mode == "exclude_held":
                    capture(workspace, "setup_folder_subset_completed")
                    assert workspace.resume_review_button.isVisible()
                    step[0] = "held_returned"
                    click(workspace.resume_review_button)
                    return
                if mode == "scan_retry":
                    capture(workspace, "setup_folder_retry_registered")
                done[0] = True
                step[0] = "closed"
                driver.stop()
                click(next(box.button(QDialogButtonBox.Cancel) for box in workspace.findChildren(QDialogButtonBox)
                           if box.button(QDialogButtonBox.Cancel) is not None and box.button(QDialogButtonBox.Cancel).isVisible()))
            elif step[0] == "held_returned" and workspace is not None:
                assert workspace.folder_files.isVisible() and workspace.tabs.currentIndex() == 4
                assert "Remaining file review" in workspace.status.text()
                assert workspace._folder_assignments[changed_path].family == "Anima"
                click(workspace.review_held_button)
                item = workspace.folder_files.currentItem()
                if item.data(0, Qt.UserRole) != changed_path:
                    click(workspace.review_held_button)
                    item = workspace.folder_files.currentItem()
                assert item.data(0, Qt.UserRole) == changed_path and item.text(1) == "Held"
                assert item.data(0, Qt.UserRole + 1) in workspace.file_evidence.toPlainText()
                capture(workspace, "setup_folder_held_remainder")
                done[0] = True
                step[0] = "closed"
                driver.stop()
                click(next(box.button(QDialogButtonBox.Cancel) for box in workspace.findChildren(QDialogButtonBox)
                           if box.button(QDialogButtonBox.Cancel) is not None and box.button(QDialogButtonBox.Cancel).isVisible()))
        except Exception as exc:
            errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()

    driver = qt_test_scope.own_timer(QTimer()); driver.setInterval(25); driver.timeout.connect(drive)
    window = None
    try:
        window = qt_test_scope.show(TagManagerWindow(settings=settings, genuinely_new_profile=False))
        def choose_list(view, label):
            item = next(view.item(i) for i in range(view.count()) if label in view.item(i).text())
            view.scrollToItem(item)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(item).center())
        choose_list(window.navigation, "Setup")
        qt_test_scope.settle()
        page = window.setup_page
        choose_list(page.navigator.section_list, "AI Tools & Models")
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        index = next(i for i in range(tabs.count()) if tabs.tabText(i) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(index).center())
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea): parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        driver.start()
        click(page.models_workspace_button)
        assert not errors, "\n".join(errors)
        assert done[0], step[0]
        if capture_dir:
            assert len(reports) == (4 if mode == "scan_retry" else 5)
            assert not {Path(report["file"]).name: report["issues"] for report in reports if report["issues"]}
            scope = ("Setup folder scan failure to explicit retry and registered readback"
                if mode == "scan_retry" else "Setup to held model file exclusion and remaining review")
            (output / "report.json").write_text(json.dumps({"scope": scope,
                "captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible(): widget.reject()
        if window is not None and window.isVisible():
            if window.setup_page.has_unsaved_changes():
                def discard_pending_setup():
                    prompt = QApplication.activeModalWidget()
                    assert isinstance(prompt, QMessageBox), "Expected pending Setup review"
                    click(prompt.findChild(QPushButton, "discardPendingSetupChanges"))
                QTimer.singleShot(0, discard_pending_setup)
            window.close()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)


def test_setup_existing_model_registration_and_chooser_cancel(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QApplication, QDialog, QDialogButtonBox, QFileDialog, QLineEdit, QPushButton,
        QScrollArea,
    )

    import core.paths as paths
    from core.model_resource_registry import ModelResourceRegistry
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    registry_path = tmp_path / "profile" / "model_resources.json"
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry_path)
    model = tmp_path / "models" / "Novice example.safetensors"
    model.parent.mkdir()
    original = model_bytes()
    model.write_bytes(original)
    changed = original[:-4] + b"new!"
    identity = "sha256:" + hashlib.sha256(changed).hexdigest()
    registry = ModelResourceRegistry(registry_path)
    settings = AppSettings(ai_models_directory=str(model.parent))
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False

    app = qt_test_scope.app
    native_dialogs_disabled = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_dir = os.environ.get("COLLECTIGEN_SINGLE_MODEL_CAPTURE_DIR")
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
        apply_theme(app, "dark", False)
        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            reports.append(visual.capture(app, widget, name, 1220, 850))

    errors = []
    state = {"step": "open_models", "cancelled": False, "completed": False}
    deadline = time.monotonic() + 45
    window = None

    def click(widget):
        assert widget.isVisible(), f"Hidden control: {widget.objectName()}"
        assert widget.isEnabled(), f"Disabled control: {widget.objectName()}"
        QTest.mouseClick(widget, Qt.LeftButton)

    def list_item(view, text):
        item = next(view.item(i) for i in range(view.count())
                    if text in view.item(i).text())
        view.scrollToItem(item)
        QTest.mouseClick(view.viewport(), Qt.LeftButton,
                         pos=view.visualItemRect(item).center())

    def wait(predicate):
        while not predicate() and time.monotonic() < deadline:
            app.processEvents()
            QTest.qWait(10)
        assert predicate(), f"Timed out at {state['step']}"

    def cancel_button(dialog):
        boxes = dialog.findChildren(QDialogButtonBox)
        return next(box.button(QDialogButtonBox.Cancel) for box in boxes
                    if box.button(QDialogButtonBox.Cancel) is not None
                    and box.button(QDialogButtonBox.Cancel).isVisible())

    def stop_failed_modals():
        # Failure cleanup only; successful journey actions use visible controls.
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QDialog) and widget.isVisible():
                widget.reject()

    def drive():
        try:
            assert time.monotonic() < deadline, f"Timed out at {state['step']}"
            dialog = next((item for item in QApplication.topLevelWidgets()
                           if isinstance(item, ModelWorkspaceDialog)
                           and item.isVisible()), None)
            chooser = next((item for item in QApplication.topLevelWidgets()
                            if isinstance(item, QFileDialog) and item.isVisible()), None)
            step = state["step"]
            if step == "open_models" and dialog is not None:
                if dialog._task is not None or not dialog.empty_models_panel.isVisible():
                    return
                assert registry.snapshot()[0]["resources"] == {}
                capture(dialog, "setup_models_empty")
                state["step"] = "cancel_chooser"
                QTimer.singleShot(0, lambda: click(dialog.empty_inspect_button))
            elif step == "cancel_chooser" and chooser is not None:
                state["step"] = "inspect_again"
                click(cancel_button(chooser))
            elif step == "inspect_again" and chooser is None and dialog is not None:
                assert registry.snapshot()[0]["resources"] == {}
                assert model.read_bytes() == original
                assert dialog.empty_models_panel.isVisible()
                state["cancelled"] = True
                state["step"] = "choose_file"
                QTimer.singleShot(0, lambda: click(dialog.empty_inspect_button))
            elif step == "choose_file" and chooser is not None:
                field = chooser.findChild(QLineEdit, "fileNameEdit")
                assert field is not None and field.isVisible()
                assert Path(chooser.directory().absolutePath()) == model.parent
                click(field)
                QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(field, model.name)
                QTest.keyClick(field, Qt.Key_Tab)
                state["step"] = "open_selected_file"
            elif step == "open_selected_file" and chooser is not None:
                assert [Path(path) for path in chooser.selectedFiles()] == [model]
                state["step"] = "declare"
                box = chooser.findChild(QDialogButtonBox)
                click(box.button(QDialogButtonBox.Open))
            elif step == "declare" and chooser is None and dialog is not None:
                if dialog._task is not None or dialog._inspection is None:
                    return
                assert registry.snapshot()[0]["resources"] == {}
                assert model.name in dialog.detail.text()
                assert dialog.family.isVisible() and dialog.role.isVisible()
                assert dialog.single_file_panel.isVisible()
                assert model.name in dialog.single_file_summary.text()
                assert not dialog.management_splitter.isVisible()
                assert not dialog.search.isVisible()
                assert not dialog.single_file_identity.isVisible()
                dialog.family.setFocus()
                QTest.keyClick(dialog.family, Qt.Key_Home)
                for _ in range(dialog.family.findData("SDXL")):
                    QTest.keyClick(dialog.family, Qt.Key_Down)
                assert dialog.family.text() == "SDXL"
                dialog.role.setFocus()
                QTest.keyClick(dialog.role, Qt.Key_Home)
                for _ in range(dialog.role.findText("lora")):
                    QTest.keyClick(dialog.role, Qt.Key_Down)
                assert dialog.role.currentText() == "lora"
                assert dialog.use_button.text() == "Register Model"
                capture(dialog, "single_model_declaration")
                # The preview is now stale; registration must fail without a write.
                model.write_bytes(changed)
                state["step"] = "held"
                click(dialog.use_button)
            elif step == "held" and dialog is not None:
                if dialog._task is not None or not dialog.recheck_inspected_button.isVisible():
                    return
                assert registry.snapshot()[0]["resources"] == {}
                assert dialog._inspection is None
                assert dialog.role.currentText() == "lora"
                assert dialog.family.text() == "SDXL"
                assert "Recheck This File" in dialog.status.text()
                assert dialog.single_file_panel.isVisible()
                assert not dialog.management_splitter.isVisible()
                assert not dialog.use_button.isVisible()
                capture(dialog, "changed_file_held")
                state["step"] = "rechecked"
                click(dialog.recheck_inspected_button)
            elif step == "rechecked" and dialog is not None:
                if dialog._task is not None or dialog._inspection is None:
                    return
                assert dialog._inspection.resource_id == identity
                assert "identity changed" in dialog.status.text().lower()
                assert registry.snapshot()[0]["resources"] == {}
                assert not dialog.recheck_inspected_button.isVisible()
                assert dialog.role.currentText() == "lora"
                assert dialog.family.text() == "SDXL"
                assert dialog.single_file_panel.isVisible()
                assert dialog.use_button.isVisible()
                capture(dialog, "changed_file_rechecked")
                state["step"] = "registered"
                click(dialog.use_button)
            elif step == "registered" and dialog is not None:
                if dialog._task is not None or dialog.models.topLevelItemCount() != 1:
                    return
                assert dialog.browser.isVisible()
                assert not dialog.empty_models_panel.isVisible()
                item = dialog.models.currentItem()
                assert item is not None, "Registered model is not visibly selected"
                assert item.data(0, Qt.UserRole) == identity
                # Reopen saved authority, independently of the dialog's projection.
                saved = ModelResourceRegistry(registry_path).snapshot()[0]["resources"]
                assert set(saved) == {identity}
                assert any(
                    declaration["role"] == "lora" and declaration["family"] == "SDXL"
                    for declaration in saved[identity]["declarations"]
                )
                assert any(location["path"] == str(model) for location in saved[identity]["locations"])
                assert model.read_bytes() == changed
                capture(dialog, "single_model_registered")
                state["completed"] = True
                state["step"] = "closed"
                driver.stop()
                click(cancel_button(dialog))
        except Exception as exc:
            errors.append(f"{state['step']}: {type(exc).__name__}: {exc}")
            driver.stop()
            stop_failed_modals()

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    driver.timeout.connect(drive)
    watchdog = qt_test_scope.own_timer(QTimer())
    watchdog.setSingleShot(True)

    def timeout():
        visible = [f"{type(widget).__name__}: {widget.windowTitle()}"
                   for widget in QApplication.topLevelWidgets()
                   if widget.isVisible() and isinstance(widget, QDialog)]
        visible.extend(f"chooser={widget.selectedFiles()} field={widget.findChild(QLineEdit, 'fileNameEdit').text()}"
                       for widget in QApplication.topLevelWidgets()
                       if isinstance(widget, QFileDialog) and widget.isVisible())
        errors.append(f"Journey watchdog expired at {state['step']}; {visible}")
        driver.stop()
        stop_failed_modals()

    watchdog.timeout.connect(timeout)
    try:
        window = qt_test_scope.show(TagManagerWindow(
            settings=settings, genuinely_new_profile=False,
        ))
        list_item(window.navigation, "Setup")
        wait(lambda: hasattr(window, "setup_page") and window.setup_page.isVisible())
        page = window.setup_page
        list_item(page.navigator.section_list, "AI Tools & Models")
        qt_test_scope.settle()
        tabs = page.ai_sections.tabBar()
        locations = next(i for i in range(tabs.count())
                         if tabs.tabText(i) == "Model Locations")
        QTest.mouseClick(tabs, Qt.LeftButton, pos=tabs.tabRect(locations).center())
        qt_test_scope.settle()
        # Scroll the real Setup content; do not invoke its navigation handlers.
        parent = page.models_workspace_button.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(page.models_workspace_button)
            parent = parent.parentWidget()
        qt_test_scope.settle()
        assert page.models_workspace_button.text() == "Browse or Index Models…"
        deadline = time.monotonic() + 45
        watchdog.start(45000)
        driver.start()
        click(page.models_workspace_button)
        assert not errors, "\n".join(errors)
        assert state["cancelled"] and state["completed"], state
        assert page.isVisible()
        assert model.read_bytes() == changed
        if capture_dir:
            (Path(capture_dir) / "report.json").write_text(json.dumps({
                "captures": reports,
            }, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        watchdog.stop()
        stop_failed_modals()
        if window is not None and window.isVisible():
            if window.setup_page.has_unsaved_changes():
                def discard_pending_setup():
                    modal = QApplication.activeModalWidget()
                    assert modal is not None, "Expected the pending Setup changes review"
                    button = modal.findChild(QPushButton, "discardPendingSetupChanges")
                    click(button)
                QTimer.singleShot(0, discard_pending_setup)
            window.close()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native_dialogs_disabled)
