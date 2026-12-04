"""Synthetic selected Tag batch history/recovery presentation evidence."""
from pathlib import Path
import argparse
import json
import os
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont, QFontDatabase
    from core import AppSettings, ConflictRuleEngine, ImageTagBatchService, OperationJournal, TagDatabase
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import HistoryCaptureOperation
    from qt_app.image_tag_batch_dialog import ImageTagBatchDialog
    from qt_app.theme import apply_theme
    import qt_visual_test as visual
    from version import VERSION
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10)); app.setStyle("Fusion")
    source = output / "Synthetic images"; source.mkdir()
    settings = AppSettings(ingest_directory=str(source))
    settings_path = output / "settings.json"; settings.save(settings_path)
    private = output / "Private history"
    binding = stage_binding(settings, {}, "ingest", private, private / "history", private_local=True)
    settings.update_history_storage(binding, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    knowledge = TagDatabase(output / "tags.json")
    tag = knowledge.add_known_tag("soft lighting", category="Image")
    service = ImageTagBatchService(knowledge, ConflictRuleEngine([]), OperationJournal(output / "unused-legacy.jsonl"))
    dialogs, views = [], []
    def settle(dialog):
        visual.settle(app)
        deadline = time.monotonic() + 15
        while dialog._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if dialog._task is not None: raise RuntimeError("Synthetic batch did not settle")
    try:
        for state in ("complete", "interrupted"):
            image = source / (state + ".png"); image.write_bytes(b"Synthetic identity without pixels")
            operation = HistoryCaptureOperation(configuration, [image], operation_kind="tag_batch")
            dialog = ImageTagBatchDialog(service, [image], tag.id,
                history_operation_factory=lambda images, op=operation: op,
                history_opener=lambda images, operation_id: None)
            dialogs.append(dialog); dialog.show(); settle(dialog)
            if state == "interrupted":
                context = operation.context_for(image)
                with patch.object(context.store, "commit", side_effect=OSError("Synthetic journal completion failure")):
                    dialog._apply(); settle(dialog)
                assert dialog.result.history_interrupted
            else:
                dialog._apply(); settle(dialog)
                assert dialog.result.changed == 1
            for theme in ("light", "dark"):
                apply_theme(app, theme)
                views.append(visual.capture(app, dialog, f"tag_history_{state}_{theme}", 1040, 740))
            dialog.hide()
    finally:
        for dialog in dialogs:
            dialog.close()
        app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
