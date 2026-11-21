"""Synthetic Setup-to-Models Fast-copy recovery through visible controls."""

from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

from core.model_use_leases import cache_state
from tests.test_model_cache import make_cache


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Qualified Windows cache boundary")


def test_setup_models_recovers_retained_fast_copy_and_returns_to_pending_notes(
    monkeypatch, tmp_path, qt_test_scope,
):
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QMenu, QPushButton, QScrollArea

    import core.paths as paths
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_cache_dialog import ModelCacheDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")
    cache_root = tmp_path / "synthetic-cache"
    cache_root.mkdir()
    service, requirements = make_cache(cache_root,count=2)
    registry = service.registry
    # Duplicate custom names must remain identifiable by original filenames.
    with registry._writer():
        value, token = registry.snapshot()
        for selected in requirements.resources:
            value["resources"][selected.resource_id].setdefault("user", {})["display_name"] = "Synthetic model"
        registry._save(value, token)
    resource = requirements.resources[0]
    completed=service.apply_prepare(service.preview_prepare(
        replace(requirements,resources=(requirements.resources[1],)),
        expected_registry=registry.snapshot()[1]),confirmed=True)
    assert completed.status=="complete"
    completed_fast=Path(completed.bindings[0].path)
    completed_bytes=completed_fast.read_bytes()
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry.path)

    # A core-owned fixture records the interrupted transaction before opening
    # the shell; every UI transition below uses a visible control.
    original_save = service._save
    interrupted = []

    def interrupt_after_journal(value, token):
        if not interrupted and any(
            operation.get("phase") == "prepared"
            for operation in cache_state(value)["operations"].values()
        ):
            interrupted.append(True)
            original_save(value, token)
            raise OSError("Synthetic interruption after saved Fast-copy journal")
        return original_save(value, token)

    with monkeypatch.context() as fixture_patch:
        fixture_patch.setattr(service, "_save", interrupt_after_journal)
        preview = service.preview_prepare(requirements, expected_registry=registry.snapshot()[1])
        retained = service.apply_prepare(preview, confirmed=True)
    assert interrupted and retained.status == "recovery_required"
    assert cache_state(registry.snapshot()[0])["operations"][retained.operation_id]["phase"] != "complete"
    archive_bytes = resource.archive_path.read_bytes()

    settings = AppSettings(ai_models_directory=str(resource.archive_path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    step = ["workspace"]
    errors = []
    deadline = time.monotonic() + 75
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_CACHE_RECOVERY_JOURNEY_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase

        from qt_app.theme import apply_theme

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        app.setFont(QFont("Segoe UI", 10))
        apply_theme(app,os.environ.get("COLLECTIGEN_MODEL_CACHE_RECOVERY_THEME","dark"), False)

        output = Path(capture_dir)
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            running=driver.isActive();driver.stop()
            try:reports.append(visual.capture(app, widget, name, 1920, 1080))
            finally:
                if running:driver.start()

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), (
            step[0], getattr(button, "text", lambda: "")())
        ancestor = button.parentWidget()
        while ancestor is not None:
            if isinstance(ancestor, QScrollArea):
                ancestor.ensureWidgetVisible(button)
            ancestor = ancestor.parentWidget()
        running=driver.isActive();driver.stop()
        try:qt_test_scope.settle()
        finally:
            if running:driver.start()
        if isinstance(button, QCheckBox):
            QTest.mouseClick(button, Qt.LeftButton, pos=QPoint(12, button.height() // 2))
        else:
            QTest.mouseClick(button, Qt.LeftButton)

    def ribbon_button(workspace, key):
        return next(button for command, button in workspace.dialog_commands.bar._buttons
                    if command.key == key)

    def drive():
        try:
            assert time.monotonic() < deadline, step[0]
            visible = [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]
            workspace = next((widget for widget in visible if isinstance(widget, ModelWorkspaceDialog)), None)
            cache = next((widget for widget in visible if isinstance(widget, ModelCacheDialog)), None)
            current = step[0]
            if current == "workspace" and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                assert workspace.start_panel.isVisible()
                workspace.models.setCurrentItem(workspace.models.topLevelItem(0))
                assert workspace.models.currentItem().data(0, Qt.UserRole) == resource.resource_id
                workspace.notes.setPlainText("Unsubmitted recovery context")
                assert workspace._note_drafts
                capture(workspace, "cache_recovery_models_start")
                step[0] = "opening_storage"
                click(workspace.start_storage_button)
                assert workspace._active_ribbon_group == "Storage"
                step[0] = "storage"
            elif current == "storage" and workspace is not None:
                manage = ribbon_button(workspace, "models.manage_fast")
                capture(workspace, "cache_recovery_storage_route")
                if manage.isVisible():
                    step[0] = "recovery"
                    click(manage)
                else:
                    step[0]="storage_menu_recovery"
                    click(workspace.dialog_commands.bar.overflow)
            elif current in {"storage_menu_recovery","storage_menu_review"}:
                menu=next((widget for widget in visible if isinstance(widget,QMenu)),None)
                if menu is None:return
                action=next(action for action in menu.actions() if "Manage Fast Copies" in action.text())
                assert action.isEnabled()
                step[0]="recovery" if current=="storage_menu_recovery" else "review"
                QTest.mouseClick(menu,Qt.LeftButton,pos=menu.actionGeometry(action).center())
            elif current == "recovery" and cache is not None:
                if cache._task is not None or cache._token is None:
                    return
                assert cache.tabs.tabText(cache.tabs.currentIndex()) == "Recovery"
                assert cache.operations.count() == 3
                held_label=cache.operations.itemText(cache.operations.findData(retained.operation_id))
                completed_label=cache.operations.itemText(cache.operations.findData(completed.operation_id))
                assert "model-0.safetensors" in held_label and "model-1.safetensors" in held_label
                assert "Completed" in completed_label and "model-1.safetensors" in completed_label
                assert "Ref " in held_label and held_label!=completed_label
                assert cache.operations.currentData() == retained.operation_id
                assert "Review this recorded operation" in cache.recovery_summary.text()
                assert not cache.recover_button.isEnabled()
                assert not cache.recovery_details.isVisible()
                capture(cache, "cache_recovery_retained_decision")
                step[0] = "reopen"
                click(cache.close_button)
            elif current == "reopen" and cache is None and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                manage = ribbon_button(workspace, "models.manage_fast")
                if not manage.isEnabled():
                    return
                assert workspace.models.currentItem().data(0, Qt.UserRole) == resource.resource_id
                assert workspace.notes.toPlainText() == "Unsubmitted recovery context"
                assert cache_state(registry.snapshot()[0])["operations"][retained.operation_id]["phase"] != "complete"
                if manage.isVisible():
                    step[0] = "review"
                    click(manage)
                else:
                    step[0]="storage_menu_review"
                    click(workspace.dialog_commands.bar.overflow)
            elif current == "review" and cache is not None:
                if cache._task is not None or cache._token is None:
                    return
                assert cache.operations.currentData() == retained.operation_id
                assert cache.tabs.tabText(cache.tabs.currentIndex()) == "Recovery"
                capture(cache, "cache_recovery_reopened")
                click(cache.operations)
                index=cache.operations.model().index(cache.operations.findData(retained.operation_id),0)
                cache.operations.view().scrollTo(index)
                QTest.mouseClick(cache.operations.view().viewport(),Qt.LeftButton,
                    pos=cache.operations.view().visualRect(index).center())
                assert cache.operations.currentData()==retained.operation_id
                click(cache.recovery_exact_toggle)
                assert cache.recovery_details.isVisible(), (
                    cache.recovery_exact_toggle.isChecked(), cache.recovery_details.isHidden(),
                    cache.tabs.currentIndex(), cache.recovery_details.parentWidget().isVisible(),
                )
                step[0] = "preview"
                click(cache.inspect_recovery)
            elif current == "preview" and cache is not None:
                if cache._task is not None or cache._recovery is None:
                    return
                exact = cache.recovery_details.toPlainText()
                assert retained.operation_id in exact
                assert resource.resource_id in exact
                assert str(resource.archive_path) in exact
                assert str(cache._recovery.paths[0][2]) in exact
                assert cache.recover_button.isEnabled()
                capture(cache, "cache_recovery_exact_review")
                step[0] = "completed"
                click(cache.recover_button)
            elif current == "completed" and cache is not None:
                if cache._task is not None or not cache.outcomes:
                    return
                assert cache.outcomes[-1].status == "complete", cache.status.text()
                state = cache_state(registry.snapshot()[0])
                assert state["operations"][retained.operation_id]["phase"] == "complete"
                assert resource.archive_path.read_bytes() == archive_bytes
                assert all(Path(binding.path).exists() for binding in cache.outcomes[-1].bindings)
                assert completed_fast.read_bytes()==completed_bytes
                assert state["operations"][completed.operation_id]["phase"]=="complete"
                capture(cache, "cache_recovery_completed")
                outcome = cache.outcomes[-1]
                assert cache.review_summary.text().startswith("Fast copies prepared")
                assert not cache.apply_button.isVisible() and not cache.result_recovery.isVisible()
                assert retained.operation_id not in cache.review_summary.text()
                assert not cache.preparation_details.isVisible()
                assert any(resource.archive_path.name in cache.rows.topLevelItem(index).text(0)
                           for index in range(cache.rows.topLevelItemCount()))
                assert len({cache.rows.topLevelItem(index).text(0)
                            for index in range(cache.rows.topLevelItemCount())}) == len(outcome.bindings)
                click(cache.preparation_exact_toggle)
                assert cache.preparation_details.isVisible()
                assert retained.operation_id in cache.preparation_details.toPlainText()
                for binding in outcome.bindings:
                    assert binding.resource_id in cache.preparation_details.toPlainText()
                    assert str(binding.path) in cache.preparation_details.toPlainText()
                capture(cache, "cache_preparation_exact_result")
                click(cache.preparation_exact_toggle)
                assert not cache.preparation_details.isVisible()
                step[0] = "returned"
                click(cache.close_button)
            elif current == "returned" and cache is None and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                assert workspace.models.currentItem().data(0, Qt.UserRole) == resource.resource_id
                assert workspace.notes.toPlainText() == "Unsubmitted recovery context"
                assert registry.snapshot()[0]["resources"][resource.resource_id].get("user", {}).get("notes", "") != "Unsubmitted recovery context"
                capture(workspace, "cache_recovery_models_return")
                step[0] = "done"
                driver.stop()
                workspace._allow_note_close = True
                workspace.reject()
        except Exception as exc:
            errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
            print(errors[-1],flush=True)
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget,QMenu) and widget.isVisible():widget.hide()
                if isinstance(widget, QDialog) and widget.isVisible():
                    if isinstance(widget, ModelWorkspaceDialog):
                        widget._allow_note_close = True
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
        driver.start()
        click(page.models_workspace_button)
        assert not errors, "\n".join(errors)
        assert step[0] == "done", step[0]
        if capture_dir:
            assert not {Path(report["file"]).name: report["issues"]
                        for report in reports if report["issues"]}
            from tools.test_evidence import build_test_evidence
            from version import VERSION
            report=build_test_evidence(Path(__file__).resolve().parents[1],VERSION,Path(__file__))
            report.update(scope="model-cache-recovery-identification",captures=reports)
            (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        # Setup may normalize this synthetic configuration into a pending
        # draft. Close through its real Discard control, not an injected
        # confirmation or a teardown modal with no completion-driving timer.
        def discard_pending_setup():
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    button = widget.findChild(QPushButton, "discardPendingSetupChanges")
                    if button is not None and button.isVisible():
                        QTest.mouseClick(button, Qt.LeftButton)
        close_driver = qt_test_scope.own_timer(QTimer())
        close_driver.setInterval(25)
        close_driver.timeout.connect(discard_pending_setup)
        close_driver.start()
        try:
            if window is not None:
                window.close()
        finally:
            close_driver.stop()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
