"""Synthetic 1080p review of optional upscaler acquisition and model guidance."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"), TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.model_resource_registry import ModelResourceRegistry
    from core import AppSettings
    from qt_app.resolution_models_dialog import UpscalerModelsDialog
    from qt_app.dependency_dialog import DependencyDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name)
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    app.setFont(QFont("Segoe UI", 10))
    jobs = BackgroundJobManager()
    registry = ModelResourceRegistry(output / "models.json")
    dialog = UpscalerModelsDialog(registry, jobs)
    views = []
    def capture(name):
        dialog.show()
        views.append(visual.capture(app, dialog, name, 920, 760))
    try:
        apply_theme(app, "dark")
        capture("upscalers_empty")
        for index, name in ((0, "general"), (1, "anime"), (2, "remacri")):
            dialog.models.setCurrentIndex(index)
            dialog.destination.setText(str(output / dialog.models.currentData().filename))
            dialog._review()
            capture("upscalers_review_" + name)
        dialog._task = object()
        dialog.status.setText("Downloading selected model: 16,000,000 / 33,467,822")
        dialog._update_actions()
        capture("upscalers_downloading")
        dialog._task = None
        dialog._failure("Synthetic connection failure. No model was registered.")
        dialog._update_actions()
        capture("upscalers_retry")
        dialog._installed(dict(path=str(output / "model.safetensors"), device="unavailable",
            runtime=dict(ready=False,error="Synthetic missing runtime. No live runtime was inspected.")))
        dialog._update_actions()
        capture("upscalers_runtime_unavailable")
        dialog._installed(dict(path=str(output / "model.safetensors"), device="cpu", runtime=dict(ready=True)))
        dialog._update_actions()
        capture("upscalers_installed")
        apply_theme(app, "light")
        capture("upscalers_installed_light")
        dialog.models.setCurrentIndex(3)
        capture("upscalers_custom_local_light")
        dialog.license_button.click()
        capture("upscalers_identity_light")
        dialog.close()
        settings = AppSettings()
        with patch.object(DependencyDialog, "refresh"):
            setup = DependencyDialog(settings, state=SimpleNamespace(jobs=jobs), embedded=True)
        for label in setup.capability_status.values():
            label.setText("Synthetic status")
        setup.show()
        views.append(visual.capture(app, setup, "setup_upscaler_entry_light", 1120, 880))
        setup.close()
        from qt_app.model_selector_dialog import ModelSelectorDialog
        from qt_app.model_workspace_dialog import ModelWorkspaceDialog
        for cls, name, kwargs in ((ModelSelectorDialog, "upscaler_picker_entry", {"role":"upscaler"}),
                                  (ModelWorkspaceDialog, "models_upscaler_entry", {})):
            surface = cls(registry, jobs, **kwargs)
            surface.show()
            deadline = time.monotonic() + 10
            while surface._task is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.01)
            if surface._task is not None:
                raise RuntimeError("Synthetic Models capture timed out")
            views.append(visual.capture(app, surface, name, 1120, 850))
            surface.close()
    finally:
        dialog._task = None
        dialog.close()
        jobs.shutdown()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="resolution-model-acquisition",
                  views=views, status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(status=report["status"], views=len(views), issues={v["name"]:v["issues"] for v in views if v["issues"]})))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
