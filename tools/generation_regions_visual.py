"""Synthetic 1080p review of the image-free regional prompt editor."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence

    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from core.generation_regions import empty_region_spec
    from qt_app.generation_regions_dialog import GenerationRegionsDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI required")
    app.setFont(QFont("Segoe UI", 10))
    views = []
    spec = empty_region_spec(1024, 768)
    spec["regions"] = [dict(x=.05, y=.05, width=.4, height=.9,
                            strength=.8, prompt="A blue stone arch"),
                       dict(x=.55, y=.05, width=.4, height=.9,
                            strength=.8, prompt="Warm sunset clouds")]
    portrait_spec = empty_region_spec(512, 1024)
    portrait_spec["regions"] = [dict(x=.1, y=.1, width=.8, height=.35,
                                    strength=.7, prompt="Clouds above"),
                                dict(x=.1, y=.55, width=.8, height=.35,
                                     strength=.7, prompt="Stone steps below")]
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        empty = GenerationRegionsDialog(None, global_prompt="A synthetic landscape",
            width=512, height=512)
        empty.show(); views.append(visual.capture(app, empty, f"regions_empty_{theme}", 1100, 900))
        empty.close()
        populated = GenerationRegionsDialog(None, global_prompt="A synthetic landscape",
            width=1024, height=768, spec=spec)
        populated.show(); views.append(visual.capture(app, populated,
            f"regions_populated_{theme}", 1100, 900))
        populated.close()
        portrait = GenerationRegionsDialog(None, global_prompt="A synthetic vertical scene",
            width=512, height=1024, spec=portrait_spec)
        portrait.show(); views.append(visual.capture(app, portrait,
            f"regions_portrait_{theme}", 1100, 900))
        portrait.close()
        stale = GenerationRegionsDialog(None, global_prompt="A synthetic landscape",
            width=768, height=768, spec=spec)
        stale.show(); views.append(visual.capture(app, stale,
            f"regions_stale_canvas_{theme}", 1100, 900))
        stale.close()
    app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
