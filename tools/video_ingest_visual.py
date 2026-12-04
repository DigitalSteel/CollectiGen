"""Isolated synthetic 1080p review of Video Ingest listing and receipt transfer."""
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

    from tools.test_evidence import build_test_evidence, claim_output_directory

    output = claim_output_directory(args.output)
    os.environ.update(
        QT_QPA_PLATFORM="offscreen",
        TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"),
    )

    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from qt_app.video_ingest_dialog import VideoIngestDialog
    from test_video_ingest import _fixture
    from version import VERSION

    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)
    for font in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + font) < 0:
            raise RuntimeError("Segoe UI is required for supported captures")
    app.setFont(QFont("Segoe UI", 10))
    state = SimpleNamespace(
        begin_long_operation=lambda *_a, **_k: (True, ""),
        finish_long_operation=lambda *_a: None,
    )
    views = []

    def wait(ready):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            app.processEvents()
            if ready():
                return
            time.sleep(.01)
        raise RuntimeError("Synthetic video Ingest dialog did not settle")

    def capture(dialog, name):
        view = visual.capture(app, dialog, name, 1500, 900)
        if view["actual_size"][1] > 900:
            view["issues"].append("Video Ingest dialog exceeded the 900px shell-content target.")
        views.append(view)

    empty_root = output / "empty-ingest"
    empty_root.mkdir()
    empty = VideoIngestDialog(state, empty_root)
    empty.show()
    wait(lambda: empty._task is None and "registered" in empty.status.text())
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        capture(empty, f"empty_{theme}")
    empty.close()

    populated_dir = output / "populated"
    populated_dir.mkdir()
    service, receipt, source, ingest, _history, descriptor = _fixture(populated_dir)
    descriptor["generation"]["request"].update(
        positive_prompt="A synthetic square crossing the frame at sunrise",
        motion="Move steadily right", camera="Fixed camera",
        goal="A short silent synthetic clip",
    )
    plan = service.preview(receipt, source, ingest)
    result = service.transfer(plan)
    if result.status != "transferred":
        raise RuntimeError("Synthetic populated fixture transfer failed: " + result.message)
    populated = VideoIngestDialog(state, ingest)
    populated.show()
    wait(lambda: populated.rows.count() == 1 and populated._task is None)
    populated.rows.setCurrentRow(0)
    wait(lambda: populated._record is not None and populated._task is None)
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        capture(populated, f"populated_summary_{theme}")
        populated.raw_record.setChecked(True)
        capture(populated, f"populated_raw_{theme}")
        populated.raw_record.setChecked(False)
    populated.close()

    blocked_dir = output / "blocked"
    blocked_dir.mkdir()
    blocked_service, blocked_receipt, blocked_source, blocked_ingest, _h, _d = _fixture(blocked_dir)
    blocked_receipt.write_text('{"status":"verified","job_id":"changed"}', encoding="utf-8")
    blocked = VideoIngestDialog(state, blocked_ingest, service=blocked_service,
                                receipt_path=blocked_receipt, source_path=blocked_source)
    blocked.show()
    wait(lambda: blocked._plan is not None and blocked._task is None)
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        capture(blocked, f"receipt_blocked_{theme}")
    blocked.close()

    private_dir = output / "privacy"
    private_dir.mkdir()
    private_service, private_receipt, private_source, private_ingest, _h, _d = _fixture(
        private_dir, shared_destination=True,
    )
    privacy = VideoIngestDialog(state, private_ingest, service=private_service,
                                receipt_path=private_receipt, source_path=private_source)
    privacy.show()
    wait(lambda: privacy._plan is not None and privacy._task is None)
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        capture(privacy, f"privacy_review_{theme}")
        privacy.boundary.setChecked(True)
        capture(privacy, f"privacy_confirmed_{theme}")
        privacy.boundary.setChecked(False)
    privacy.boundary.setChecked(True)
    privacy.copy_button.click()
    wait(lambda: privacy.rows.count() == 1 and privacy._task is None)
    apply_theme(app, "dark")
    capture(privacy, "privacy_copy_result_dark")
    privacy.close()

    report = dict(
        build_test_evidence(ROOT, VERSION, Path(__file__)),
        source_fixture="tests/test_video_ingest.py::_fixture; synthetic bytes and receipt only",
        views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review",
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]},
        "output": str(output),
    }))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
