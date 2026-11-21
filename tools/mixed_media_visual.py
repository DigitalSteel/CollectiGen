"""Isolated synthetic 1080p evidence for the shared mixed-media inventory."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import build_test_evidence, claim_output_directory, evidence_identity

    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    import qt_visual_test as visual
    from PIL import Image
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from qt_app.media_library_dialog import MediaLibraryDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from test_media_library_ui import _registered_video
    from version import VERSION

    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for filename in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + filename) < 0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setFont(QFont("Segoe UI", 10))
    state = SimpleNamespace(begin_long_operation=lambda *a, **k: (True, ""),
        finish_long_operation=lambda *a: None)
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)),
        scope="mixed_media", synthetic_fixture=True, privacy_safe=True,
        source_fixture="tests/test_media_library_ui.py::_registered_video; header and typed record only, no decoder qualification",
        views=[])

    def wait(ready):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            app.processEvents()
            if ready():
                return
            time.sleep(.01)
        raise RuntimeError("Mixed-media synthetic dialog did not settle")

    def capture(dialog, name):
        view = visual.capture(app, dialog, name, 1500, 900)
        if view["actual_size"][1] > 900:
            view["issues"].append("Mixed-media dialog exceeded the 900px shell-content target.")
        report["views"].append(view)

    populated = output / "synthetic-library"
    populated.mkdir()
    registered = _registered_video(populated / "video-series")
    Image.new("RGB", (320, 180), "#286583").save(populated / "landscape.png")
    (populated / "external-clip.mp4").write_bytes(registered.read_bytes())
    (populated / "renamed-image.webp").write_bytes((populated / "landscape.png").read_bytes())
    empty = output / "empty-library"; empty.mkdir()
    dialog = MediaLibraryDialog(state, [("Synthetic mixed library", populated), ("Empty library", empty)])
    try:
        dialog.show()
        wait(lambda: dialog._inventory is not None and dialog._task is None)
        assert dialog.rows.count() == 4
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            dialog.library_combo.setCurrentIndex(0)
            wait(lambda: dialog._inventory is not None and dialog._task is None)
            dialog.filter_combo.setCurrentText("All media")
            capture(dialog, f"mixed_populated_{theme}")
            for index in range(dialog.rows.count()):
                if "Registered" in dialog.rows.item(index).text():
                    dialog.rows.setCurrentRow(index)
                    break
            wait(lambda: dialog._record is not None and dialog._task is None)
            assert dialog._selected_path == registered and dialog.play_button.isEnabled()
            capture(dialog, f"registered_details_{theme}")
            dialog.filter_combo.setCurrentText("Needs attention")
            assert dialog.rows.count() == 2 and not dialog.play_button.isEnabled()
            dialog.rows.setCurrentRow(0)
            capture(dialog, f"needs_attention_{theme}")
            dialog.library_combo.setCurrentIndex(1)
            wait(lambda: dialog._inventory is not None and dialog._task is None)
            assert dialog.rows.count() == 0
            capture(dialog, f"empty_{theme}")
        ending = build_test_evidence(ROOT, VERSION, Path(__file__))
        report["source_identity_stable"] = evidence_identity(report) == evidence_identity(ending)
        report["status"] = ("passed" if report["source_identity_stable"] and
            not any(view["issues"] for view in report["views"]) else "needs_review")
    finally:
        dialog.close()
        wait(lambda: not dialog.has_active_background_work())
        app.processEvents()
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(report["views"]),
        "source_identity_stable": report["source_identity_stable"], "output": str(output),
        "issues": {v["name"]: v["issues"] for v in report["views"] if v["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
