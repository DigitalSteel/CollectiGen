"""Synthetic resolution dialog captures with isolated profiles and provenance."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inspection-only", action="store_true", help="Capture only dimension loading, results and retry states without resizing.")
    parser.add_argument("--ingest-access", action="store_true", help="Exercise configured Ingest and distinct access errors with synthetic paths; requires --inspection-only.")
    args = parser.parse_args()
    if args.ingest_access and not args.inspection_only:
        parser.error("--ingest-access requires --inspection-only")
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PIL import Image
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Required Segoe UI font unavailable")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    apply_theme(app, "dark")
    app.setFont(QFont("Segoe UI", 10))
    source = output / "synthetic-source.png"
    Image.new("RGB", (640, 480), "#34485a").save(source)
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [source], settings_file=output / "policy.json")
    if args.ingest_access:
        from core.library_profiles import LibraryProfile, LibraryProfileRegistry
        from core.resolution_workflow import validate_resolution_access
        access = {"registry": LibraryProfileRegistry(), "ingest": str(output)}
        dialog.inspection_guard = lambda paths: validate_resolution_access(
            access["registry"], paths, ingest_directory=access["ingest"])
    dialog.output_root.setText(str(output / "versions"))
    dialog.show()
    views = []
    inspection = dialog
    settings = None
    def wait():
        deadline = time.monotonic() + 20
        while dialog._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.01)
        if dialog._task is not None:
            raise RuntimeError("Resolution fixture timed out")
    try:
        if not args.inspection_only:
            settings = ResolutionDialog(jobs, settings_file=output / "policy.json")
            dialog = settings
            dialog.show()
            views.append(visual.capture(app, dialog, "resolution_policy", 1020, 790))
            dialog.close()
            dialog = inspection
        if args.inspection_only:
            dialog._inspection_state = "running"
            dialog._task = object()
            dialog.inspection_text.setPlainText("Loading dimensions for 1 image…\nChecking file freshness and reusing the Resolution filter's known dimensions.")
            dialog.status.setText("Load image dimensions: queued; waiting for a background worker…")
            dialog._update_actions()
            views.append(visual.capture(app, dialog, "resolution_dimensions_loading", 820, 520))
            dialog._task = None
        dialog.inspect(); wait()
        views.append(visual.capture(app, dialog, "resolution_dimensions", 820, 520))
        if args.inspection_only:
            if args.ingest_access:
                access["ingest"] = ""
                dialog.inspect(); wait()
                assert dialog._inspection_state == "failed"
            else:
                dialog._inspection_state = "running"
                dialog._failure("Synthetic library unavailable. Reconnect the library and retry.")
            views.append(visual.capture(app, dialog, "resolution_dimensions_retry", 820, 520))
            if args.ingest_access:
                access["ingest"] = str(output)
                access["registry"] = LibraryProfileRegistry([LibraryProfile(
                    stable_id="synthetic-private", name="Synthetic private", root=str(output), role="local_only")])
                dialog.inspect(); wait()
                assert "unavailable for Local Only" in dialog.inspection_text.toPlainText()
                views.append(visual.capture(app, dialog, "resolution_dimensions_private", 820, 520))
                access["registry"] = LibraryProfileRegistry()
            dialog.inspect(); wait()
            apply_theme(app, "light")
            views.append(visual.capture(app, dialog, "resolution_dimensions_light", 820, 520))
        else:
            dialog.continue_resize_button.click()
            dialog = inspection._resize_dialog
            dialog.output_root.setText(str(output / "versions"))
            views.append(visual.capture(app, dialog, "resolution_resize_setup", 1020, 790))
            if not dialog.execute_button.visibleRegion().contains(dialog.execute_button.rect()):
                raise AssertionError("Create Resized Versions must remain visible below the scrollable options and preview")
            if dialog.execute_button.mapTo(dialog, QPoint(0, 0)).x() <= dialog.width() / 2:
                raise AssertionError("Create Resized Versions must align to the right of its fixed action row")
            dialog.resize_method_buttons["esrgan"].click()
            dialog.resize_scroll.ensureWidgetVisible(dialog.model_control)
            views.append(visual.capture(app, dialog, "resolution_ai_model_empty", 1020, 790))
            if not dialog.model_browse.isVisible() or not dialog.model_manage.isVisible():
                raise AssertionError("AI model selection and acquisition entry must be visible with the model field")
            dialog.resize_method_buttons["generative"].click()
            dialog.resize_scroll.verticalScrollBar().setValue(0)
            views.append(visual.capture(app, dialog, "resolution_generative_unavailable", 1020, 790))
            if dialog.preview_button.isEnabled() or dialog.execute_button.isEnabled():
                raise AssertionError("Unavailable generative resizing must not enable execution")
            dialog.resize_method_buttons["lanczos"].click()
            dialog.preview(); wait()
            if not dialog.plans:
                raise RuntimeError(dialog.status.text())
            views.append(visual.capture(app, dialog, "resolution_resize_preview", 1020, 790))
            dialog.execute(); wait()
            if not dialog.results or dialog.results[0]["state"] != "verified":
                raise RuntimeError(dialog.status.text())
            views.append(visual.capture(app, dialog, "resolution_verified", 1020, 790))
            apply_theme(app, "light")
            views.append(visual.capture(app, dialog, "resolution_verified_light", 1020, 790))
            dialog.command_controller.select_group("Resize Images")
            views.append(visual.capture(app, dialog, "resolution_resize_light", 1020, 790))
            dialog.close()
            dialog = settings
            dialog._closed = False
            dialog.show()
            dialog.command_controller.select_group("Policy")
            views.append(visual.capture(app, dialog, "resolution_policy_light", 1020, 790))
            dialog.command_controller.select_group("Automatic Resizing")
            views.append(visual.capture(app, dialog, "resolution_automation_light", 1020, 790))
            apply_theme(app, "dark")
            views.append(visual.capture(app, dialog, "resolution_automation_off", 1020, 790))
            dialog.automatic_method.setCurrentIndex(dialog.automatic_method.findData("esrgan"))
            views.append(visual.capture(app, dialog, "resolution_automation_ai", 1020, 790))
    finally:
        inspection.close()
        if settings is not None:
            settings.close()
        jobs.shutdown()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="resolution-ingest-access" if args.ingest_access else "resolution-inspection" if args.inspection_only else "resolution-dialog", views=views,
                  status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views), "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
