"""Focused synthetic Setup folder and contextual handoff captures."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def history_views(app, output, visual):
    """Exercise only the new shared History settings group in synthetic Setup."""
    from core.settings import AppSettings
    from qt_app.pages import SetupPage
    from qt_app.theme import apply_theme
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    settings = AppSettings(ingest_directory=str(output / "Incoming Images"), library_profiles=[{
        "schema_version": 1, "stable_id": "synthetic-studio", "name": "Studio illustrations",
        "root": str(output / "Studio library"), "role": "local_only"}])
    settings.save()
    setup = SetupPage(settings)
    setup.resize(1760, 900)
    setup.show()
    setup.show_section("libraries_storage")
    widget = setup.folder_locations
    editor = widget.history_editor
    views = []
    def capture(name):
        app.processEvents()
        setup.navigator._reveal(widget.groups["history"])
        views.append(visual.capture(app, setup, "history_" + name, 1760, 900))
    capture("unconfigured_dark")
    apply_theme(app, "light")
    capture("unconfigured_light")
    apply_theme(app, "dark")
    editor.zone.setText(str(output / "Private history"))
    editor.history.setText(str(output / "Private history" / "Studio versions"))
    editor.enabled.setChecked(True)
    assert not widget.save_group("history")
    capture("designation_required")
    editor.private.setChecked(True)
    assert widget.save_group("history"), widget.status.text()
    capture("configured")
    editor.enabled.setChecked(False)
    assert widget.save_group("history"), widget.status.text()
    capture("disabled_retained")
    editor.history.setText(str(output / "Private history" / "New Studio versions"))
    editor.enabled.setChecked(True)
    assert widget.save_group("history"), widget.status.text()
    capture("new_store_retained")
    settings.library_profiles[0]["role"] = "cloud_synced"
    editor.reload()
    capture("source_needs_review")
    settings.history_storage = {"schema_version": 999, "future": {"retained": True}}
    editor.reload()
    widget._saved_values["history"] = widget._group_values("history")
    apply_theme(app, "light")
    capture("unsupported_read_only_light")
    setup.navigator.search.setText("history folder")
    setup.navigator.search.setFocus()
    QTest.keyClick(setup.navigator.search, Qt.Key_Return)
    views.append(visual.capture(app, setup, "history_search", 1760, 900))
    setup.close()
    return views


def structured_history_views(app, output, visual):
    """Synthetic global enrollment in the actual searchable Setup section."""
    from core.settings import AppSettings
    from qt_app.pages import SetupPage
    from qt_app.theme import apply_theme
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    settings = AppSettings(ingest_directory=str(output / "Incoming Images"))
    settings.save()
    setup = SetupPage(settings)
    setup.resize(1760, 900)
    setup.show()
    setup.show_section("libraries_storage")
    widget = setup.folder_locations
    editor = widget.structured_history_editor
    views = []
    def capture(name):
        app.processEvents()
        setup.navigator._reveal(widget.groups["structured_history"])
        views.append(visual.capture(app, setup, "global_history_" + name, 1760, 900))
    capture("off_dark")
    apply_theme(app, "light")
    capture("off_light")
    apply_theme(app, "dark")
    editor.zone.setText(str(output / "Private history"))
    editor.history.setText(str(output / "Private history" / "Global versions"))
    editor.domains["collections"].setChecked(True)
    editor.enabled.setChecked(True)
    assert not widget.save_group("structured_history")
    capture("designation_required")
    editor.private.setChecked(True)
    assert widget.save_group("structured_history"), widget.status.text()
    capture("collections_configured")
    editor.domains["allowed_details"].setChecked(True)
    assert widget.save_group("structured_history"), widget.status.text()
    apply_theme(app, "light")
    capture("both_configured_light")
    editor.enabled.setChecked(False)
    assert widget.save_group("structured_history"), widget.status.text()
    capture("disabled_retained_light")
    editor.history.setText(str(output / "Private history" / "New global versions"))
    editor.enabled.setChecked(True)
    assert widget.save_group("structured_history"), widget.status.text()
    apply_theme(app, "dark")
    capture("new_store_retained")
    editor.history.setText(str(output / "Incoming Images" / "Unsafe history"))
    assert not widget.save_group("structured_history")
    capture("unsafe_draft_retained")
    widget.reload_group("structured_history")
    settings.structured_history_storage = {"schema_version": 999, "future": {"retain": True}}
    editor.reload()
    widget._saved_values["structured_history"] = widget._group_values("structured_history")
    apply_theme(app, "light")
    capture("unsupported_light")
    setup.navigator.search.setText("global history")
    setup.navigator.search.setFocus()
    QTest.keyClick(setup.navigator.search, Qt.Key_Return)
    views.append(visual.capture(app, setup, "global_history_search", 1760, 900))
    setup.close()
    return views


def model_storage_views(app, output, visual):
    """Synthetic staged tier settings in the actual Setup and contextual editor."""
    from core.settings import AppSettings
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app.pages import SetupPage
    from qt_app.folder_locations import open_folder_locations
    from qt_app.theme import apply_theme
    from PySide6.QtCore import QPoint, QTimer
    from PySide6.QtWidgets import QDialog, QScrollArea
    settings = AppSettings(ai_models_directory=str(output / "Analysis models"))
    settings.save()
    setup = SetupPage(settings)
    setup.resize(1760, 900)
    setup.show()
    setup.show_section("libraries_storage")
    widget = setup.folder_locations
    policy = widget.storage_policy
    views = []
    def capture(name, control=None):
        app.processEvents()
        setup.navigator._reveal(control or widget.fields["default_destination"])
        views.append(visual.capture(app, setup, "model_storage_" + name, 1760, 900))
    capture("single_dark")
    widget.fields["default_destination"].setText(str(output / "Archive models"))
    policy.mode.setCurrentIndex(policy.mode.findData("tiered"))
    policy.fast_root.setText(str(output / "Fast models"))
    policy.limit.setValue(120)
    policy.reserve.setValue(20)
    capture("tiered_draft_dark")
    apply_theme(app, "light")
    capture("tiered_draft_light")
    policy.advanced_button.setChecked(True)
    policy.set_override("family_policies", "Images:Anima", "keep_fast")
    policy.set_override("role_policies", "lora", "on_demand")
    capture("advanced_light", policy.advanced)
    assert widget.save_group("models"), widget.status.text()
    widget.reload_group("models")
    assert policy.mode.currentData() == "tiered" and policy.limit.value() == 120
    apply_theme(app, "dark")
    capture("saved_reopened_dark", policy)
    policy.fast_root.setText(str(output / "Archive models" / "Unsafe fast"))
    assert not widget.save_group("models")
    capture("overlap_held", widget.group_status["models"])
    widget.reload_group("models")
    policy.mode.setCurrentIndex(policy.mode.findData("single"))
    assert widget.save_group("models"), widget.status.text()
    assert widget.registry.snapshot()[0]["model_cache"]["root_generations"]
    capture("disabled_retained_dark")
    errors = []
    def capture_dialog():
        dialog = app.activeModalWidget()
        try:
            assert isinstance(dialog, QDialog)
            editor = dialog.editor
            editor.storage_policy.mode.setCurrentIndex(editor.storage_policy.mode.findData("tiered"))
            editor.storage_policy.advanced_button.setChecked(True)
            dialog.resize(1000, 900)
            app.processEvents()
            for scroll in dialog.findChildren(QScrollArea):
                top = editor.groups["models"].mapTo(scroll.widget(), QPoint(0, 0)).y()
                scroll.verticalScrollBar().setValue(top)
            views.append(visual.capture(app, dialog, "model_storage_contextual_dark", 1000, 900))
            apply_theme(app, "light")
            views.append(visual.capture(app, dialog, "model_storage_contextual_light", 1000, 900))
        except Exception as exc:
            errors.append(exc)
        finally:
            if isinstance(dialog, QDialog):
                dialog.editor.reload()
                dialog.reject()
    QTimer.singleShot(50, capture_dialog)
    open_folder_locations(setup, settings=settings, registry=widget.registry,
        resolution_path=widget.resolution_path)
    setup.close()
    if errors:
        raise errors[0]
    return views


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--history-only", action="store_true")
    parser.add_argument("--structured-history-only", action="store_true")
    parser.add_argument("--model-storage-only", action="store_true")
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QDialog, QScrollArea
    from core.settings import AppSettings
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app.pages import SetupPage
    from qt_app.folder_locations import open_folder_locations
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Required Segoe UI font unavailable")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(APP_STYLESHEET)
    apply_theme(app, "dark")
    if args.history_only or args.structured_history_only or args.model_storage_only:
        runner = model_storage_views if args.model_storage_only else (structured_history_views if args.structured_history_only else history_views)
        views = runner(app, output, visual)
        report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
            status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": report["status"], "views": len(views),
            "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
        return 0 if report["status"] == "passed" else 1
    settings = AppSettings(ai_models_directory=str(output / "analysis"))
    setup = SetupPage(settings)
    setup.resize(1760, 900)
    setup.show()
    setup.show_section("libraries_storage")
    views = [visual.capture(app, setup, "setup_folders_top", 1760, 900)]
    for key in ("external_write_backup_directory", "default_destination", "downscale_output_root"):
        control = setup.folder_locations.fields[key]
        setup.navigator._reveal(control)
        views.append(visual.capture(app, setup, "setup_" + key, 1760, 900))
    setup.navigator.search.setText("backup")
    views.append(visual.capture(app, setup, "setup_folder_search", 1760, 900))
    setup.navigator.search.clear()
    def capture_dialog():
        dialog = app.activeModalWidget()
        assert isinstance(dialog, QDialog)
        views.append(visual.capture(app, dialog, "contextual_setup_folders", 1000, 900))
        for scroll in dialog.findChildren(QScrollArea):
            scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
        views.append(visual.capture(app, dialog, "contextual_setup_resize_folders", 1000, 900))
        dialog.editor.overrides.set_overrides({
            "upscaler": str(output / "Models" / "Upscalers"),
            "checkpoint:SDXL": str(output / "Models" / "Image generation" / "SDXL"),
            "lora:SDXL": str(output / "Models" / "LoRA adapters" / "SDXL"),
            "text_encoder": str(output / "Models" / "Shared supporting models" / "Text encoders"),
        })
        for scroll in dialog.findChildren(QScrollArea):
            scroll.ensureWidgetVisible(dialog.editor.overrides)
        views.append(visual.capture(app, dialog, "contextual_model_folder_table", 1000, 900))
        apply_theme(app, "light")
        views.append(visual.capture(app, dialog, "contextual_model_folder_table_light", 900, 760))
        apply_theme(app, "dark")
        # Synthetic capture-only edits are discarded without persisting them.
        dialog.editor.reload()
        dialog.reject()
    QTimer.singleShot(50, capture_dialog)
    open_folder_locations(setup, settings=settings,
        registry=ModelResourceRegistry(output / "models.json"), resolution_path=output / "policy.json")
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    import time
    jobs = BackgroundJobManager()
    resolution = ResolutionDialog(jobs, settings_file=output / "policy.json")
    models = ModelWorkspaceDialog(ModelResourceRegistry(output / "models.json"), jobs, settings=settings)
    try:
        deadline = time.monotonic() + 10
        while models._task is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.01)
        assert models._task is None
        models.show()
        models.tabs.setCurrentIndex(models.tabs.count() - 1)
        views.append(visual.capture(app, models, "models_storage_summary", 1100, 850))
        models.hide()
        resolution.show()
        for index, name in ((1, "manual_resize_locations"), (2, "automatic_resize_locations")):
            resolution.tabs.setCurrentIndex(index)
            views.append(visual.capture(app, resolution, name, 1100, 850))
    finally:
        models.close()
        resolution.close()
        jobs.shutdown()
    setup.close()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
                  status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
