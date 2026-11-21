"""Focused synthetic 1080p evidence for reviewed least-used space management."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--anima-only", action="store_true", help="Capture only the changed Anima preparation states")
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import pytest
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QScrollArea
    from core.background_jobs import BackgroundJobManager
    from core.model_use_leases import cache_state
    from qt_app.model_storage_policy_editor import ModelStoragePolicyEditor
    from qt_app.theme import apply_theme
    from tests.test_model_capacity_ui import capacity_dialog, anima_capacity_dialog
    from tests.test_model_cache_ui import wait
    from version import VERSION
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name)
    app.setStyle("Fusion"); app.setFont(QFont("Segoe UI", 10))
    visual.OUTPUT = output
    jobs = BackgroundJobManager(); windows = []; views = []
    class Scope:
        def show(self, widget, *, size):
            windows.append(widget); widget.resize(*size); widget.show(); app.processEvents()
        def settle(self, count): app.processEvents()
    scope = Scope()
    def capture(widget, name, width=1180, height=960):
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            if name == "anima_least_used_review":
                widget.sections.setCurrentIndex(2)
                widget.resize(width, height); visual.settle(app)
                area = widget.findChild(QScrollArea)
                if area: area.ensureWidgetVisible(widget.storage_group, 20, 20)
            captured = visual.capture(app, widget, name + "_" + theme, width, height)
            if name == "anima_least_used_review":
                captured["prepare_label"] = widget.prepare_button.text()
                if "Make Room" not in widget.prepare_button.text():
                    raise RuntimeError("Anima's visible preparation action lost the cleanup consequence")
            views.append(captured)
    try:
        for label, history in (() if args.anima_only else (("eligible", True), ("unknown_history", False))):
            root = output / label; root.mkdir()
            dialog, cache, requirements, _ = capacity_dialog(scope, app, jobs, root, history=history, victims_needed=2)
            capture(dialog, "least_used_" + label)
            if history:
                editor = ModelStoragePolicyEditor(); editor.load(cache.registry.snapshot()[0]["workspace"])
                editor.limit.setValue(20); editor.reserve.setValue(2)
                scope.show(editor, size=(1120, 940)); capture(editor, "least_used_policy", 1120, 940); editor.close()
                original = cache._save; fired = []
                def interrupted(value, token):
                    saved = original(value, token)
                    if not fired and any(op.get("preparation_id") and len(op.get("retired", [])) == 1
                            for op in cache_state(value)["operations"].values()):
                        fired.append(True); raise OSError("Synthetic interrupted cleanup")
                    return saved
                cache._save = interrupted
                dialog.apply_button.click(); wait(app, lambda: dialog._task is None)
                cache._save = original
                if not dialog.outcomes or dialog.outcomes[-1].status != "recovery_required":
                    raise RuntimeError(dialog.status.text())
                dialog._result_recovery(); wait(app, lambda: dialog._task is None)
                capture(dialog, "least_used_retained_recovery")
            dialog.reject()
        with pytest.MonkeyPatch.context() as patch:
            root = output / "anima"; root.mkdir()
            dialog, _, _ = anima_capacity_dialog(scope, app, jobs, root, patch)
            capture(dialog, "anima_local_setup", 1100, 960)
            dialog.sections.setCurrentIndex(1)
            capture(dialog, "anima_training_settings", 1100, 960)
            dialog.fixed_settings_button.click()
            capture(dialog, "anima_fixed_package_settings", 1100, 960)
            dialog.fixed_settings_button.click()
            dialog.sections.setCurrentIndex(2)
            area = dialog.findChild(QScrollArea)
            if area: area.ensureWidgetVisible(dialog.storage_group)
            capture(dialog, "anima_least_used_review", 1100, 960)
            dialog.reject()
    finally:
        for widget in windows:
            if hasattr(widget, "done"): widget.done(0)
            else: widget.close()
        jobs.shutdown(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="least-used-space-management",
        views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__": raise SystemExit(main())
