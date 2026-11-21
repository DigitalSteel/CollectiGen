"""Synthetic Setup-to-Models Fast cleanup through visible controls and saved readback."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from tests.test_model_cache import make_cache, prepare, release
from tests.test_model_cache_capacity import remember


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Qualified Windows cache boundary")


@pytest.mark.parametrize("interrupt_cleanup", [False, True])
def test_setup_models_recommended_fast_cleanup_customizes_restores_and_reopens(
    monkeypatch, tmp_path, qt_test_scope, interrupt_cleanup,
):
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QScrollArea

    import core.paths as paths
    import tests.test_model_cache as cache_fixtures
    from core.model_cache import ModelCacheService
    from core.model_storage_policy import save_policy
    from core.model_use_leases import cache_state
    from core.settings import AppSettings
    from qt_app.main_window import TagManagerWindow
    from qt_app.model_cache_dialog import ModelCacheDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog

    monkeypatch.setenv("TAG_MANAGER_UI_TEST", "1")

    def large_model_bytes(payload):
        body = payload * (2**20 // len(payload))
        header = json.dumps({"w": {"dtype": "F32", "shape": [len(body) // 4],
                                   "data_offsets": [0, len(body)]}}).encode()
        return len(header).to_bytes(8, "little") + header + body

    (tmp_path / "synthetic-cache").mkdir()
    with monkeypatch.context() as fixture_patch:
        fixture_patch.setattr(cache_fixtures, "model_bytes", large_model_bytes)
        service, requirements = make_cache(tmp_path / "synthetic-cache", count=3, qualified=True)
    registry = service.registry
    prepared = prepare(service, requirements)
    assert prepared.status == "complete"
    release(service, prepared)
    rare, second, unknown = requirements.resources
    remember(registry, rare.resource_id, "cleanup-rare")
    remember(registry, second.resource_id, "cleanup-second")
    if not interrupt_cleanup:
        save_policy(registry, {"resource_policies": {second.resource_id: "keep_fast"}},
                    expected_registry=registry.snapshot()[1])
    initial = cache_state(registry.snapshot()[0])
    fast_by_id = {entry["resource_id"]: (key, Path(entry["path"]))
                  for key, entry in initial["entries"].items()}
    originals = {row.resource_id: row.archive_path.read_bytes() for row in requirements.resources}
    fast_bytes = {identity: path.read_bytes() for identity, (_key, path) in fast_by_id.items()}
    original_save = ModelCacheService._save
    interrupted = []

    def interrupt_after_first_retirement(cache_service, value, token):
        result = original_save(cache_service, value, token)
        if (not interrupted and any(operation.get("kind") == "cleanup"
                and len(operation.get("retired", ())) == 1
                for operation in cache_state(value)["operations"].values())):
            interrupted.append(True)
            raise OSError("Synthetic interruption after one recorded Fast retirement")
        return result

    if interrupt_cleanup:
        monkeypatch.setattr(ModelCacheService, "_save", interrupt_after_first_retirement)
    monkeypatch.setattr(paths, "MODEL_RESOURCES_PATH", registry.path)

    settings = AppSettings(ai_models_directory=str(rare.archive_path.parent))
    settings.restore_last_dataset = False
    settings.check_dependencies_on_startup = False
    settings.check_updates_on_startup = False
    app = qt_test_scope.app
    native = app.testAttribute(Qt.AA_DontUseNativeDialogs)
    app.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    capture_dir = os.environ.get("COLLECTIGEN_MODEL_CACHE_CLEANUP_JOURNEY_CAPTURE_DIR")
    reports = []
    if capture_dir:
        import qt_visual_test as visual
        from PySide6.QtGui import QFont, QFontDatabase
        from qt_app.theme import apply_theme

        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        app.setFont(QFont("Segoe UI", 10))
        apply_theme(app, "dark", False)
        output = Path(capture_dir) / ("interrupted" if interrupt_cleanup else "ordinary")
        output.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(visual, "OUTPUT", output)

    def capture(widget, name):
        if capture_dir:
            report = visual.capture(app, widget, name, 1920, 1080)
            reports.append(report)
            if name == "cleanup_reopened_saved_models":
                assert report["actual_size"][0] <= 1920, (
                    f"window={widget.minimumSizeHint().width()} "
                    f"commands={widget.dialog_commands.bar.minimumSizeHint().width()} "
                    f"row={widget.dialog_commands.bar.row_widget.minimumSizeHint().width()} "
                    f"browser={widget.management_browser_panel.minimumSizeHint().width()} "
                    f"splitter={widget.management_splitter.minimumSizeHint().width()}")

    step = ["workspace"]
    errors = []
    deadline = time.monotonic() + 100

    def click(button):
        assert button is not None and button.isVisible() and button.isEnabled(), (
            step[0], getattr(button, "text", lambda: "")())
        ancestor = button.parentWidget()
        while ancestor is not None:
            if isinstance(ancestor, QScrollArea):
                ancestor.ensureWidgetVisible(button)
            ancestor = ancestor.parentWidget()
        qt_test_scope.settle()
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
                capture(workspace, "cleanup_models_start")
                step[0] = "storage"
                click(workspace.start_storage_button)
            elif current == "storage" and workspace is not None:
                manage = ribbon_button(workspace, "models.manage_fast")
                assert manage.isVisible()
                capture(workspace, "cleanup_storage_entry")
                step[0] = "cleanup"
                click(manage)
            elif current == "cleanup" and cache is not None:
                if cache._task is not None or cache._token is None:
                    return
                assert cache.tabs.tabText(cache.tabs.currentIndex()) == "Cleanup"
                assert cache.recommend_cleanup.isVisible()
                assert not cache.cleanup_advanced.isVisible()
                assert not cache.apply_cleanup.isEnabled()
                cache.reclaim_target.setFocus()
                QTest.keyClick(cache.reclaim_target, Qt.Key_A, Qt.ControlModifier)
                QTest.keyClicks(cache.reclaim_target, "2" if interrupt_cleanup else "1")
                QTest.keyClick(cache.reclaim_target, Qt.Key_Return)
                assert cache.reclaim_target.value() == (2 if interrupt_cleanup else 1)
                capture(cache, "cleanup_goal")
                step[0] = "recommended"
                click(cache.recommend_cleanup)
            elif current == "recommended" and cache is not None:
                if cache._task is not None or cache._cleanup_recommendation is None:
                    return
                recommendation = cache._cleanup_recommendation
                assert recommendation.ready and cache._cleanup is not None, cache.cleanup_summary.text()
                expected_ids = (fast_by_id[rare.resource_id][0],)
                if interrupt_cleanup:
                    expected_ids += (fast_by_id[second.resource_id][0],)
                assert recommendation.entry_ids == expected_ids
                assert recommendation.protected_count >= (1 if interrupt_cleanup else 2)
                assert cache.recommended_entries.isVisible()
                assert not cache.cleanup_advanced.isVisible()
                assert cache.apply_cleanup.isEnabled()
                assert all(path.read_bytes() == fast_bytes[identity]
                           for identity, (_key, path) in fast_by_id.items())
                capture(cache, "cleanup_recommended_decision")
                step[0] = "expert"
                click(cache.customize_cleanup)
            elif current == "expert" and cache is not None:
                assert cache.cleanup_advanced.isVisible()
                click(cache.cleanup_exact_toggle)
                assert str(fast_by_id[rare.resource_id][1]) in cache.cleanup_details.toPlainText()
                assert "Excluded from recommendation" in cache.cleanup_details.toPlainText()
                capture(cache, "cleanup_expert_details")
                step[0] = "restored"
                click(cache.restore_cleanup)
            elif current == "restored" and cache is not None:
                if cache._task is not None or cache._cleanup_recommendation is None:
                    return
                expected_ids = (fast_by_id[rare.resource_id][0],)
                if interrupt_cleanup:
                    expected_ids += (fast_by_id[second.resource_id][0],)
                assert cache._cleanup_recommendation.entry_ids == expected_ids
                click(cache.customize_cleanup)
                assert not cache.cleanup_advanced.isVisible()
                assert cache.apply_cleanup.isEnabled()
                capture(cache, "cleanup_restored_review")
                step[0] = "completed"
                click(cache.apply_cleanup)
            elif current == "completed" and cache is not None:
                if cache._task is not None or not cache.outcomes:
                    return
                if interrupt_cleanup:
                    assert interrupted and cache.outcomes[-1].status == "recovery_required"
                    assert "1 of 2 reviewed Fast copies removed" in cache.cleanup_summary.text()
                    assert cache.cleanup_result_recovery.isVisible()
                    capture(cache, "cleanup_interrupted_result")
                    monkeypatch.setattr(ModelCacheService, "_save", original_save)
                    step[0] = "recovery_review"
                    click(cache.cleanup_result_recovery)
                    return
                assert cache.outcomes[-1].status == "complete", cache.status.text()
                assert "1 of 1 reviewed Fast copies removed" in cache.cleanup_summary.text()
                state = cache_state(registry.snapshot()[0])
                removed_key, removed_path = fast_by_id[rare.resource_id]
                assert state["entries"][removed_key]["state"] == "retired"
                assert not removed_path.exists()
                for identity in (second.resource_id, unknown.resource_id):
                    key, path = fast_by_id[identity]
                    assert state["entries"][key]["state"] == "available"
                    assert path.read_bytes() == fast_bytes[identity]
                for row in requirements.resources:
                    assert row.archive_path.read_bytes() == originals[row.resource_id]
                capture(cache, "cleanup_saved_result")
                step[0] = "returned"
                click(cache.close_button)
            elif current == "recovery_review" and cache is not None:
                if cache._task is not None or cache._recovery is None:
                    return
                assert cache.tabs.tabText(cache.tabs.currentIndex()) == "Recovery"
                assert "1 of 2 reviewed copies recorded removed" in cache.recovery_summary.text()
                capture(cache, "cleanup_exact_recovery")
                step[0] = "recovered"
                click(cache.recover_button)
            elif current == "recovered" and cache is not None:
                if cache._task is not None or len(cache.outcomes) < 2:
                    return
                assert cache.outcomes[-1].status == "complete", cache.status.text()
                assert "2 of 2 reviewed Fast copies removed" in cache.cleanup_summary.text()
                state = cache_state(registry.snapshot()[0])
                for identity in (rare.resource_id, second.resource_id):
                    key, path = fast_by_id[identity]
                    assert state["entries"][key]["state"] == "retired"
                    assert not path.exists()
                key, path = fast_by_id[unknown.resource_id]
                assert state["entries"][key]["state"] == "available"
                assert path.read_bytes() == fast_bytes[unknown.resource_id]
                for row in requirements.resources:
                    assert row.archive_path.read_bytes() == originals[row.resource_id]
                capture(cache, "cleanup_recovered_result")
                step[0] = "returned"
                click(cache.close_button)
            elif current == "returned" and cache is None and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                assert f"Fast cleanup removed {2 if interrupt_cleanup else 1} reviewed " in workspace.status.text()
                capture(workspace, "cleanup_models_return")
                step[0] = "reopen_models"
                workspace._allow_note_close = True
                workspace.reject()
            elif current == "reopen_models" and workspace is None:
                step[0] = "saved_reopen"
                QTimer.singleShot(0, lambda: click(page.models_workspace_button))
            elif current == "saved_reopen" and workspace is not None:
                if workspace._task is not None or not workspace._registry_loaded:
                    return
                assert workspace.start_panel.isVisible()
                click(workspace.start_browse_button)
                assert not workspace.start_panel.isVisible()
                saved = workspace.registry.snapshot()[0]
                assert len(saved["resources"]) == 3
                assert all(row.archive_path.read_bytes() == originals[row.resource_id]
                           for row in requirements.resources)
                assert cache_state(saved)["entries"][fast_by_id[rare.resource_id][0]]["state"] == "retired"
                capture(workspace, "cleanup_reopened_saved_models")
                step[0] = "done"
                driver.stop()
                workspace._allow_note_close = True
                workspace.reject()
        except Exception as exc:
            errors.append(f"{step[0]}: {type(exc).__name__}: {exc}")
            driver.stop()
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    if isinstance(widget, ModelWorkspaceDialog):
                        widget._allow_note_close = True
                    widget.reject()

    driver = qt_test_scope.own_timer(QTimer())
    driver.setInterval(25)
    driver.timeout.connect(drive)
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
        while step[0] != "done" and not errors and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.01)
        assert not errors, "\n".join(errors)
        assert step[0] == "done", step[0]
        if capture_dir:
            assert not {Path(report["file"]).name: report["issues"]
                        for report in reports if report["issues"]}
            (output / "report.json").write_text(json.dumps({"captures": reports}, indent=2), encoding="utf-8")
    finally:
        driver.stop()
        app.setAttribute(Qt.AA_DontUseNativeDialogs, native)
