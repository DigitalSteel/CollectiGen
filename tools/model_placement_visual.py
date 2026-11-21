"""Synthetic 1080p placement, first-setup opt-in and protected Anima preparation."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import pytest
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.background_jobs import BackgroundJobManager
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app.model_usage_dialog import ModelUsageDialog
    from qt_app.model_storage_policy_editor import ModelStoragePolicyEditor
    from qt_app.theme import apply_theme
    from tests.test_model_storage_recommendations import synthetic_placement_snapshot
    from tests.test_model_usage_onboarding_ui import onboarding_usage_rig
    from tests.test_training_anima_cache_ui import ready_dialog
    from version import VERSION
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name)
    app.setStyle("Fusion"); app.setFont(QFont("Segoe UI", 10))
    jobs = BackgroundJobManager(); views = []; windows = []
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if not predicate(): raise RuntimeError("Synthetic placement view did not settle")
    def capture(widget, name, width=1280, height=960):
        widget.show(); views.append(visual.capture(app, widget, name, width, height))
    class Scope:
        def show(self, widget, *, size):
            windows.append(widget); widget.resize(*size); widget.show(); app.processEvents()
        def settle(self, _count): app.processEvents()
    try:
        registry = ModelResourceRegistry(output / "models.json")
        state = synthetic_placement_snapshot(output)
        state["workspace"]["storage_policy"].update(cache_limit_bytes=40 * 1024**3, minimum_free_bytes=4 * 1024**3)
        for record in state["resources"].values(): record["identity"]["size"] *= 32 * 1024**2
        registry._save(state, registry.snapshot()[1])
        dialog = ModelUsageDialog(registry, jobs, space_reader=lambda _: 100 * 1024**3)
        windows.append(dialog); wait(lambda: dialog._task is None)
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            dialog.tasks.setCurrentWidget(dialog.placement_task)
            dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
            capture(dialog, "placement_unmeasured_" + theme)
            dialog.measure.click(); wait(lambda: dialog._task is None)
            dialog.rows.setCurrentItem(dialog.rows.topLevelItem(0))
            capture(dialog, "placement_complete_set_" + theme)
            dialog.details_toggle.click()
            capture(dialog, "placement_selected_details_" + theme)
            dialog.details_toggle.click()
            dialog.retention.setCurrentIndex(dialog.retention.findData("keep_fast"))
            dialog.review_retention.click(); capture(dialog, "placement_keep_warm_review_" + theme)
            dialog.tasks.setCurrentWidget(dialog.history_task)
            dialog.remember.setChecked(True); dialog.review_setting.click()
            capture(dialog, "placement_optional_tracking_review_" + theme)
            editor = ModelStoragePolicyEditor(); editor.load(state["workspace"])
            editor.default_policy.setCurrentIndex(editor.default_policy.findData("keep_fast"))
            capture(editor, "placement_default_keep_warm_" + theme, 1050, 760); editor.close()
        dialog.reject()
        with pytest.MonkeyPatch.context() as patch:
            first, _, _ = onboarding_usage_rig(output / "setup", patch)
            windows.append(first)
            for theme in ("dark", "light"):
                apply_theme(app, theme); first.pages.setCurrentIndex(0); first._page_changed()
                capture(first, "first_setup_usage_choice_" + theme, 1120, 880)
                first.remember_model_use.setChecked(True)
                first.pages.setCurrentIndex(first.pages.count() - 1); first._page_changed()
                capture(first, "first_setup_usage_review_" + theme, 1120, 880)
            first.done(0)
        with pytest.MonkeyPatch.context() as patch:
            training_root = output / "synthetic-training"; training_root.mkdir()
            training, _, _ = ready_dialog(Scope(), jobs, training_root, patch)
            for theme in ("dark", "light"):
                apply_theme(app, theme)
                # Scroll storage into view while fixed progress/actions remain visible.
                from PySide6.QtWidgets import QScrollArea
                area = training.findChild(QScrollArea)
                if area: area.ensureWidgetVisible(training.storage_group)
                capture(training, "anima_cache_readiness_" + theme, 1100, 960)
            training.prepare_button.click(); wait(lambda: training._task is None)
            if training._prepared is None: raise RuntimeError(training.status.text())
            for theme in ("dark", "light"):
                apply_theme(app, theme)
                if area: area.ensureWidgetVisible(training.storage_group)
                capture(training, "anima_retained_cache_preparation_" + theme, 1100, 960)
            training.reject()
    finally:
        for widget in windows:
            if hasattr(widget, "done"): widget.done(0)
            else: widget.close()
        jobs.shutdown(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="model-placement-and-preparation",
        views=views, status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__": raise SystemExit(main())
