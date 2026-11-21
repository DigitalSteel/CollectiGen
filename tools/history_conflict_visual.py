"""Synthetic conflict decisions, partial recovery, and exact History route at 1080p."""
from pathlib import Path
import argparse
import json
import os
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
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QFont, QFontDatabase
    from core import AppSettings, ConflictRuleEngine, ImageRecord, TagDatabase, EventBus
    from core.conflict_rules import ConflictRule
    from core.background_jobs import BackgroundJobManager
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import HistoryCaptureOperation
    from qt_app.history_workflow import open_history, close_history_dialogs, history_dialogs_busy
    from qt_app.theme import apply_theme
    import qt_app.conflict_review_dialog as module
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
    for value in ("safe", "questionable"):
        knowledge.add_known_tag(value, category="rating")
    knowledge.save()
    engine = ConflictRuleEngine((ConflictRule("synthetic-rating", ["safe", "questionable"],
        scope="image", label="Contrary content ratings"),))
    state = SimpleNamespace(settings=settings, history_configuration=configuration, knowledge=knowledge,
        jobs=BackgroundJobManager(), events=EventBus(), dataset=None,
        begin_long_operation=lambda *a, **kw:(True,""), update_long_operation=lambda *a, **kw:None,
        finish_long_operation=lambda *a:None, request_long_operation_cancel=lambda *a:True)
    parent = QWidget(); parent.state = state; parent.settings = settings
    views, dialogs = [], []
    def settle(dialog, attr="_scan_task"):
        # History starts its initial browse on a queued Qt timer after show().
        visual.settle(app)
        deadline = time.monotonic() + 20
        while getattr(dialog, attr) is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if getattr(dialog, attr) is not None: raise RuntimeError("Synthetic worker did not settle")
        visual.settle(app)
        if getattr(dialog, attr) is not None: raise RuntimeError("Synthetic follow-up worker did not settle")
    def capture(dialog, name, width=1240, height=790):
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"conflict_history_{name}_{theme}", width, height))
    try:
        for scenario in ("complete", "interrupted", "cancelled", "legacy_unavailable"):
            images = tuple(source / f"{scenario}-{index + 1}.png" for index in range(3))
            for image in images:
                image.write_bytes(b"Synthetic fixture without decoded pixels")
                record = ImageRecord(image)
                record.annotation.sdxl_tags = ["safe", "questionable"]
                record.save_sidecar(force=True, knowledge=knowledge)
            state.dataset = SimpleNamespace(images=list(images), index=None,
                manager_for_path=lambda path:object(), storage_availability=lambda path:SimpleNamespace(ready_for_write=True))
            operation = HistoryCaptureOperation(configuration, images, operation_kind="conflict_review", reason="Reviewed rating exceptions")
            opened = []
            def show_history(paths, operation_id):
                browser = open_history(parent, paths, operation_target=operation_id, recovery_handler=lambda path:None)
                opened.append(browser)
                return browser
            with patch.object(module, "USER_DATA_DIR", output / "profile"):
                dialog = module.ConflictReviewDialog(state, conflicts=engine,
                    history_operation_factory=lambda paths:operation, history_opener=show_history)
            dialogs.append(dialog)
            entries = tuple(dialog.service.build_queue(images).entries)
            assert len(entries) == 3
            dialog.entries = list(entries); dialog._refresh_queue_rows(); dialog._show_current()
            dialog.show()
            if scenario == "legacy_unavailable":
                dialog._history_target = (images, "untracked-legacy-operation")
                dialog.undo.setEnabled(True)
                dialog.undo_last()
                settle(opened[-1], "_task")
                capture(opened[-1], scenario, 1760, 960)
                opened[-1].reject()
                continue
            if scenario == "cancelled":
                stop = [False]
                result = dialog.service.accept_exceptions(entries, "Reviewed synthetic exception", history_operation=operation,
                    should_cancel=lambda:stop[0], progress=lambda *a:stop.__setitem__(0, True))
                dialog._decision_complete(result, entries)
                assert result.cancelled
            elif scenario == "interrupted":
                context = operation.context_for(images[1]); original = context.store.commit
                def commit(intent):
                    if intent.entity.entity_id == context.entity.entity_id:
                        raise OSError("Synthetic saved-history completion interruption")
                    return original(intent)
                with patch.object(context.store, "commit", side_effect=commit):
                    dialog._apply(lambda selected, **options: dialog.service.accept_exceptions(selected, "Reviewed synthetic exception", **options), entries)
                    settle(dialog)
                assert dialog._last_result.history_interrupted
            else:
                dialog._apply(lambda selected, **options: dialog.service.accept_exceptions(selected, "Reviewed synthetic exception", **options), entries)
                settle(dialog)
                assert len(dialog._last_result.images) == 3
            capture(dialog, scenario)
            if scenario in {"complete", "interrupted"}:
                dialog.undo_last(); settle(opened[-1], "_task")
                assert opened[-1]._records
                if scenario == "interrupted":
                    assert any(item.status == "needs_recovery" for item in opened[-1]._states)
                capture(opened[-1], scenario + "_exact_operation", 1760, 960)
                opened[-1].reject()
            dialog.hide()
    finally:
        for dialog in dialogs:
            dialog.reject(); settle(dialog)
        close_history_dialogs(parent)
        deadline = time.monotonic() + 20
        while history_dialogs_busy(parent) and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if history_dialogs_busy(parent): raise RuntimeError("History dialogs failed to drain")
        parent.close(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status":report["status"], "views":len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
