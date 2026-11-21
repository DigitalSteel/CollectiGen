"""Synthetic Models -> frozen training data -> Models visual journey."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence, file_sha256
    output = claim_output_directory(args.output)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["TAG_MANAGER_UI_TEST"] = "1"
    os.environ["TAG_MANAGER_UI_TEST_USER_DATA_DIR"] = str(output / "profile")
    os.environ["TAG_MANAGER_UI_TEST_CACHE_DIR"] = str(output / "cache")
    import qt_visual_test as visual
    visual.OUTPUT = output
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication, QFileDialog, QTabWidget
    from core.background_jobs import BackgroundJobManager
    from qt_app.model_workspace_dialog import ModelWorkspaceDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from tests.test_model_training_reference import reference_fixture
    from version import VERSION

    app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(APP_STYLESHEET)
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
        if QFontDatabase.addApplicationFont(str(font)) < 0: raise RuntimeError("Missing supported rendering font")
    app.setFont(QFont("Segoe UI", 10))
    fixture = output / "synthetic"; fixture.mkdir()
    registry, reference, package, _ = reference_fixture(fixture)
    jobs = BackgroundJobManager(); views = []
    dialog = ModelWorkspaceDialog(registry, jobs)
    def wait(predicate):
        deadline = time.monotonic() + 15
        while not predicate() and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        app.processEvents()
        if not predicate(): raise RuntimeError("Synthetic reference workflow did not settle")
    dialog.show(); wait(lambda: dialog._task is None and dialog._lineage_index is not None)
    try:
        dialog.search.setText("Synthetic model 00001")
        dialog.models.setCurrentItem(dialog.models.topLevelItem(0))
        dialog.notes.setPlainText("Keep this model note while reviewing the recorded package.")
        dialog.tabs.setCurrentIndex(1)
        dialog.lineage_kind.setCurrentIndex(dialog.lineage_kind.findData("references"))
        for theme in ("dark", "light"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"reference_entry_{theme}", 1180, 900))
            with patch.object(QFileDialog, "getExistingDirectory", return_value=str(package.destination)):
                dialog.open_relationship_button.click()
                wait(lambda: dialog._task is None and hasattr(dialog, "_reference_dialog"))
            review = dialog._reference_dialog
            views.append(visual.capture(app, review, f"frozen_data_{theme}", 1040, 760))
            review.findChild(QTabWidget).setCurrentIndex(1)
            views.append(visual.capture(app, review, f"frozen_settings_{theme}", 1040, 760))
            review.reject(); app.processEvents()
            assert dialog.search.text() == "Synthetic model 00001"
            assert dialog.notes.toPlainText().startswith("Keep this model note")
            dialog.tabs.setCurrentIndex(0)
            views.append(visual.capture(app, dialog, f"reference_return_notes_{theme}", 1180, 900))
            dialog.tabs.setCurrentIndex(1)
        with patch.object(QFileDialog, "getExistingDirectory", return_value=""):
            dialog.open_relationship_button.click()
        views.append(visual.capture(app, dialog, "reference_cancelled", 1180, 900))
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(fixture / "missing-package")):
            dialog.open_relationship_button.click(); wait(lambda: dialog._task is None)
        views.append(visual.capture(app, dialog, "reference_unavailable", 1180, 900))
        snapshot, revision = registry.snapshot()
        snapshot["resources"][reference.model_id]["user"]["notes"] = "External saved note"
        registry._save(snapshot, revision)
        assert dialog.open_relationship_button.isEnabled(), "Reference retry must remain available after an unavailable package"
        dialog.open_relationship_button.click()
        assert "registry changed" in dialog.status.text(), dialog.status.text()
        views.append(visual.capture(app, dialog, "reference_stale_registry", 1180, 900))
    finally:
        dialog._allow_note_close = True; dialog.reject(); jobs.shutdown(); app.processEvents()
    owned = ("core/model_training_reference.py", "core/training_package.py", "core/model_workspace.py",
             "qt_app/model_workspace_dialog.py", "qt_app/training_package_dialog.py",
             "tests/test_model_training_reference.py")
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), scope="model-training-reference",
        source_hashes={name: file_sha256(ROOT / name) for name in owned}, views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views),
        "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
