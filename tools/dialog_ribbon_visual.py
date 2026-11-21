"""Focused synthetic visual gate for the Models and Resolution dialog ribbons."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
RUNNER = Path(__file__).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# This import sets the established isolated user-data/cache roots before Qt
# application modules load, and supplies the shared capture/layout helpers.
import qt_visual_test as visual

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QTreeWidgetItem

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from qt_app.model_workspace_dialog import ModelWorkspaceDialog
from qt_app.resolution_dialog import ResolutionDialog
from qt_app.theme import APP_STYLESHEET, apply_theme
from tools.test_evidence import (
    build_test_evidence,
    claim_output_directory,
    evidence_identity,
    file_sha256,
)
from version import VERSION


def _write(output: Path, report: dict) -> None:
    (output / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8",
    )


def _finish_inventory(report: dict) -> None:
    actual = [item["name"] for item in report["screens"]]
    report["exact_screen_inventory"] = actual
    report["missing_screens"] = sorted(set(report["requested_screens"]) - set(actual))
    report["unexpected_screens"] = sorted(set(actual) - set(report["requested_screens"]))
    report["layout_issues"] = [
        {"screen": item["name"], "issues": item["issues"]}
        for item in report["screens"] if item["issues"]
    ]
    report["issue_count"] = sum(len(item["issues"]) for item in report["layout_issues"])


def _capture(app, report: dict, dialog, name: str, width: int, height: int) -> None:
    report["screens"].append(visual.capture(app, dialog, name, width, height))


def _capture_narrow(app, report: dict, dialog, name: str, width: int, height: int) -> None:
    """Force the requested narrow width despite a dialog's content-size hint."""
    dialog.setFixedWidth(width)
    try:
        _capture(app, report, dialog, name, width, height)
    finally:
        dialog.setMinimumWidth(0)
        dialog.setMaximumWidth(16_777_215)


def _select(app, controller, group: str) -> None:
    if not controller.select_group(group):
        raise RuntimeError(f"Could not select dialog ribbon group: {group}")
    visual.settle(app, 45)
    if controller.bar._group != group:
        raise RuntimeError(f"Dialog ribbon did not settle on {group}")


def _populate_models(dialog) -> None:
    """Render a registry-shaped row without creating a model file or registry record."""
    identity = "sha256:" + "1" * 64
    dialog._records = {
        identity: {
            "locations": [{"path": "synthetic/portrait-sdxl.safetensors"}],
            "declarations": [{"role": "checkpoint", "family": "SDXL"}],
            "lineage": [], "references": [], "provider_evidence": [],
            "user": {"tags": ["synthetic", "portrait"], "notes": "Synthetic visual fixture."},
        },
    }
    dialog.models.clear()
    item = QTreeWidgetItem(["portrait-sdxl.safetensors", "checkpoint / SDXL", "1"])
    item.setData(0, 0x0100, identity)  # Qt.UserRole; avoid importing more Qt surface.
    dialog.models.addTopLevelItem(item)
    dialog.models.setCurrentItem(item)
    dialog.count.setText("1 registered model/resource · Showing 1–1")
    dialog._selection_changed()


def _populate_resolution_results(dialog) -> None:
    """Show recovery/result affordances only; no image or derivative IO occurs."""
    dialog.plans = [{"synthetic": True}]
    dialog.results = [
        {"state": "verified", "plan": {"synthetic": True}},
        {"state": "undone", "plan": {"synthetic": True}},
    ]
    dialog.preview_text.setPlainText(
        "synthetic-portrait.png: 1024 × 1536 → 1024 × 1536 · verified preview\n"
        "Synthetic fixture only; no source image, model, or version folder was read."
    )
    dialog.inspection_text.setPlainText(
        "synthetic-portrait.png: 1024 × 1536 · 1.573 MP · Within Preferred\n"
        "Synthetic dimension inspection only; no source image was read or changed."
    )
    dialog.status.setText("Synthetic ready/result state for dialog layout capture only.")
    dialog.saved_versions_text.setPlainText("verified: synthetic-portrait-resized.png\nundone: synthetic-landscape-resized.png")
    dialog._update_actions()


def _narrow_inventory(controller) -> dict:
    bar = controller.bar
    active = [command.label for command in bar._commands if command.group == bar._group]
    visible = [command.label for command, button in bar._buttons if button.isVisible()]
    overflow = [action.text() for action in bar.overflow_menu.actions() if not action.isSeparator()]
    if bar.overflow.isVisible() != bool(overflow):
        raise RuntimeError(f"Narrow {bar._group} overflow visibility disagrees with its menu.")
    if sorted(visible + overflow) != sorted(active):
        raise RuntimeError(f"Narrow ribbon lost or duplicated {bar._group} commands.")
    return {
        "group": bar._group, "commands": active, "visible": visible,
        "overflow": overflow, "overflow_present": bool(overflow),
    }


def _configure_app(report: dict):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    font_root = Path("C:/Windows/Fonts")
    font_files = [font_root / name for name in ("segoeui.ttf", "segoeuib.ttf")]
    for path in font_files:
        if QFontDatabase.addApplicationFont(str(path)) < 0:
            raise RuntimeError(f"Required visual font unavailable: {path.name}")
    app.setFont(QFont("Segoe UI", 10))
    report["rendering_font"] = {
        "family": "Segoe UI", "point_size": 10,
        "files_sha256": {path.name: file_sha256(path) for path in font_files},
    }
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=visual.OUTPUT)
    options = parser.parse_args()
    output = options.output.resolve() if options.output.is_absolute() else (ROOT / options.output).resolve()
    if output != visual.OUTPUT:
        raise RuntimeError(f"Output resolution disagreed with isolated visual configuration: {output} != {visual.OUTPUT}")
    claim_output_directory(output)
    visual.assert_test_paths_isolated()
    requested = [
        "models_local_dark", "models_provider_evidence_dark", "models_planning_dark", "models_storage_dark",
        "resolution_inspect_dimensions_dark", "resolution_resize_images_dark", "resolution_resize_advanced_dark", "resolution_policy_dark", "resolution_automatic_dark", "resolution_saved_versions_dark",
        "models_narrow800_overflow_dark", "resolution_narrow900_overflow_dark",
        "models_local_light", "resolution_saved_versions_dark_colorblind", "models_search_local_registry_dark",
    ]
    report = {
        "schema_version": 1, "status": "running", "scope": "dialog_ribbons",
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "synthetic_fixture": True, "privacy_safe": True,
        "fixture_boundary": "Synthetic widgets and in-memory rows only; no user library, model, settings, network, or job writes.",
        "requested_screens": requested, "exact_screen_inventory": [], "screens": [],
        **build_test_evidence(ROOT, VERSION, RUNNER),
    }
    _write(output, report)
    app = _configure_app(report)
    jobs = BackgroundJobManager()
    models = resolution = None
    started = time.perf_counter()
    try:
        apply_theme(app, "dark", False)
        registry = ModelResourceRegistry(output / "synthetic-model-registry.json")
        models = ModelWorkspaceDialog(registry, jobs)
        resolution = ResolutionDialog(jobs, settings_file=output / "synthetic-resolution-policy.json")
        models.show(); resolution.show()
        visual.settle(app, 100)
        deadline = time.monotonic() + 10
        while models._task is not None and time.monotonic() < deadline:
            visual.settle(app, 20)
        if models._task is not None:
            raise RuntimeError("Synthetic Models registry read did not settle.")
        _populate_models(models)
        _populate_resolution_results(resolution)
        resolution.hide()

        for group, name in (
            ("Local Models", "models_local_dark"),
            ("Provider Evidence", "models_provider_evidence_dark"),
            ("Planning", "models_planning_dark"),
            ("Storage", "models_storage_dark"),
        ):
            _select(app, models.dialog_commands, group)
            _capture(app, report, models, name, 1100, 850)

        models.hide(); resolution.show()
        for group, name in (
            ("Inspect Dimensions", "resolution_inspect_dimensions_dark"),
            ("Resize Images", "resolution_resize_images_dark"),
            ("Policy", "resolution_policy_dark"),
            ("Automatic Resizing", "resolution_automatic_dark"),
            ("Saved Versions", "resolution_saved_versions_dark"),
        ):
            _select(app, resolution.command_controller, group)
            _capture(app, report, resolution, name, 1100, 850)

        resolution.hide(); models.show()
        _select(app, models.dialog_commands, "Local Models")
        _capture_narrow(app, report, models, "models_narrow800_overflow_dark", 800, 680)
        report["models_narrow_overflow"] = _narrow_inventory(models.dialog_commands)
        apply_theme(app, "light", False)
        _capture(app, report, models, "models_local_light", 1100, 850)
        apply_theme(app, "dark", False)
        models.dialog_commands.open_search(query="registry")
        visual.settle(app, 60)
        search = models.dialog_commands._search_dialog
        if search is None or not search.results.count() or "Models only" not in search.scope.text():
            raise RuntimeError("Dialog-local Models search did not expose its isolated registry command location.")
        _capture(app, report, search, "models_search_local_registry_dark", 800, 560)
        search.reject()

        models.hide(); resolution.show()
        _select(app, resolution.command_controller, "Resize Images")
        resolution.method.setCurrentIndex(1)
        resolution.use_target.setChecked(True)
        resolution.resize_advanced_toggle.click()
        _capture(app, report, resolution, "resolution_resize_advanced_dark", 1100, 850)
        assert resolution.height() <= 850, "Expanded resize options grew beyond the requested window"
        resolution.resize_scroll.ensureWidgetVisible(resolution.execute_button)
        visual.settle(app, 30)
        assert resolution.resize_scroll.viewport().rect().contains(
            resolution.execute_button.mapTo(resolution.resize_scroll.viewport(), resolution.execute_button.rect().center())
        ), "Create action is not reachable by scrolling"
        resolution.method.setCurrentIndex(0)
        resolution.use_target.setChecked(False)
        resolution.resize_advanced_toggle.click()
        _capture_narrow(app, report, resolution, "resolution_narrow900_overflow_dark", 900, 680)
        report["resolution_narrow_overflow"] = _narrow_inventory(resolution.command_controller)
        _select(app, resolution.command_controller, "Saved Versions")
        apply_theme(app, "dark", True)
        _capture(app, report, resolution, "resolution_saved_versions_dark_colorblind", 1100, 850)

        ending = build_test_evidence(ROOT, VERSION, RUNNER)
        report["ending_source_fingerprint_sha256"] = ending["source_fingerprint_sha256"]
        report["ending_runner_sha256"] = ending["runner_sha256"]
        if evidence_identity(report) != evidence_identity(ending):
            raise RuntimeError("Source, runner, version, or environment changed during capture.")
        _finish_inventory(report)
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        report["status"] = "passed" if not (report["issue_count"] or report["missing_screens"] or report["unexpected_screens"] or len(report["exact_screen_inventory"]) != len(set(report["exact_screen_inventory"]))) else "failed"
        _write(output, report)
        if report["status"] != "passed":
            raise RuntimeError("Dialog ribbon visual gate reported incomplete captures or layout issues.")
    except Exception as exc:
        _finish_inventory(report)
        report["status"] = "failed"; report["error"] = f"{type(exc).__name__}: {exc}"
        report["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        _write(output, report)
        raise
    finally:
        for dialog in (models, resolution):
            if dialog is not None:
                dialog.close()
        jobs.shutdown()
        visual.settle(app, 40)
        visual.assert_test_paths_isolated()
    print(json.dumps({"status": report["status"], "screens": len(report["screens"]), "issues": report["issue_count"], "output": str(output)}))


if __name__ == "__main__":
    main()
