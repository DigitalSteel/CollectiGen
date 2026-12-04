"""Synthetic contextual Help rendering and scroll evidence; no user profile reads."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-controls", action="store_true", help="Capture the three dialog Help entry points instead of guide text.")
    parser.add_argument("--topic", action="append", help="Capture only these guide IDs; repeat for affected content.")
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QDialogButtonBox
    from qt_app.components import ContextHelpDialog
    from qt_app.help_content import WORKSPACE_HELP, SECTION_HELP
    from qt_app.gallery import IMAGE_BADGE_HELP
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION

    unknown = set(args.topic or ()) - (set(WORKSPACE_HELP) | set(SECTION_HELP))
    if unknown or (args.topic and args.local_controls):
        parser.error("Use known guide IDs with --topic, separately from --local-controls")

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI required")
    app.setFont(QFont("Segoe UI", 10))
    views = []
    if args.local_controls:
        from types import SimpleNamespace
        from core.background_jobs import BackgroundJobManager
        from core.model_resource_registry import ModelResourceRegistry
        from qt_app.model_workspace_dialog import ModelWorkspaceDialog
        from qt_app.media_library_dialog import MediaLibraryDialog
        from qt_app.generation_regions_dialog import GenerationRegionsDialog

        class QuietModels(ModelWorkspaceDialog):
            def _load(self):
                pass

        class QuietMedia(MediaLibraryDialog):
            def load_page(self, *args):
                pass

        for theme in ("light", "dark"):
            apply_theme(app, theme)
            dialogs = {
                "models": QuietModels(ModelResourceRegistry(output / "synthetic-models.json"), BackgroundJobManager()),
                "review-media": QuietMedia(SimpleNamespace(), [("Synthetic empty library", output / "synthetic-library")]),
                "generation-regions": GenerationRegionsDialog(None, global_prompt="Synthetic landscape", width=512, height=512),
            }
            for topic, dialog in dialogs.items():
                dialog.show(); visual.settle(app)
                view = visual.capture(app, dialog, f"local_help_{topic}_{theme}", 1100, 900)
                if not dialog.help_button.isVisible():
                    view["issues"].append("Local Help is hidden")
                views.append(view)
                dialog.close(); visual.settle(app)
    for theme in ("light", "dark"):
        if args.local_controls:
            break
        apply_theme(app, theme)
        for topic, text in {**WORKSPACE_HELP, **SECTION_HELP}.items():
            if args.topic and topic not in args.topic:
                continue
            if topic in {"ingest", "dataset", "knowledge"}:
                text += IMAGE_BADGE_HELP
            dialog = ContextHelpDialog(topic.replace("-", " ").title(), text)
            dialog.show(); visual.settle(app)
            view = visual.capture(app, dialog, f"help_{topic}_{theme}", 640, 520)
            if dialog.guide.horizontalScrollBar().maximum():
                view["issues"].append("Help requires horizontal scrolling")
            views.append(view)
            dialog.guide.verticalScrollBar().setValue(dialog.guide.verticalScrollBar().maximum())
            visual.settle(app)
            close = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Close)
            if not close.isVisible() or not close.isEnabled():
                view["issues"].append("Close is unavailable at end of guide")
            if topic in {"training", "generate", "dataset", "setup"}:
                views.append(visual.capture(app, dialog, f"help_{topic}_end_{theme}", 640, 520))
            dialog.close(); visual.settle(app)
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(v["issues"] for v in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {v["name"]: v["issues"] for v in views if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
