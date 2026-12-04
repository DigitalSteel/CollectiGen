"""Synthetic Guided Review saved-history and TXT partial-outcome presentation."""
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
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"), TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QFont, QFontDatabase
    from core import AppSettings, CategoryRegistry, CharacterDatabase, ImageRecord, TagDatabase, EventBus
    from core.background_jobs import BackgroundJobManager
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import HistoryCaptureOperation
    from qt_app.history_workflow import open_history, close_history_dialogs, history_dialogs_busy
    from qt_app.theme import apply_theme
    import qt_app.guided_review_dialog as module
    import qt_visual_test as visual
    from version import VERSION
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10)); app.setStyle("Fusion")
    source = output / "Synthetic images"; source.mkdir()
    settings = AppSettings(ingest_directory=str(source))
    settings_path = output / "settings.json"; settings.save(settings_path)
    private = output / "Private history"
    binding = stage_binding(settings, {}, "ingest", private, private / "history", private_local=True)
    settings.update_history_storage(binding, expected={}, expected_sources=source_signature(settings), path=settings_path)
    configuration = HistoryConfigurationService(settings, settings_path=settings_path)
    categories_path = output / "synthetic-categories.json"
    categories_path.write_text(json.dumps({"schema_version":4,"categories":[{"id":"species","name":"Species"}]}), encoding="utf-8")
    categories = CategoryRegistry(categories_path, output / "user-categories.json")
    knowledge = TagDatabase(output / "tags.json")
    knowledge.apply_category_ordering(categories)
    knowledge.add_known_tag("dragon", category="species"); knowledge.add_known_tag("wolf", category="species"); knowledge.save()
    characters = CharacterDatabase(output / "profile")
    state = SimpleNamespace(settings=settings, history_configuration=configuration, knowledge=knowledge,
        jobs=BackgroundJobManager(), events=EventBus(), dataset=None, selected_image="",
        begin_long_operation=lambda *a, **kw:(True,""), update_long_operation=lambda *a, **kw:None,
        finish_long_operation=lambda *a:None, request_long_operation_cancel=lambda *a:True)
    parent = QWidget(); parent.state = state; parent.settings = settings; parent.characters = characters
    views, dialogs = [], []
    def settle(dialog, attr="_scan_task"):
        visual.settle(app)
        deadline = time.monotonic() + 20
        while getattr(dialog, attr) is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if getattr(dialog, attr) is not None:raise RuntimeError("Synthetic worker did not settle")
        visual.settle(app)
        if getattr(dialog, attr) is not None:raise RuntimeError("Synthetic follow-up worker did not settle")
    def capture(dialog, name, width=1240, height=790):
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"guided_history_{name}_{theme}", width, height))
    try:
        for scenario in ("complete", "interrupted", "txt_failed", "cancelled", "legacy_unavailable"):
            image = source / (scenario + ".png"); image.write_bytes(b"Synthetic image without pixels")
            record = ImageRecord(image)
            record.annotation.source["candidate_findings"] = [{"kind":"tag","value":"dragon","sources":["Local AI"]}]
            record.save_sidecar(force=True)
            state.dataset = SimpleNamespace(images=[image], index=None); state.selected_image = str(image)
            operation = HistoryCaptureOperation(configuration, [image], operation_kind="guided_review", reason="Reviewed species decision")
            opened = []
            def show_history(paths, operation_id):
                browser = open_history(parent, paths, operation_target=operation_id, recovery_handler=lambda path:None)
                opened.append(browser); return browser
            with patch.object(module, "USER_DATA_DIR", output / "profile"):
                dialog = module.GuidedTagReviewDialog(state, categories, characters,
                    history_operation_factory=lambda paths:operation, history_opener=show_history)
            dialogs.append(dialog)
            dialog.topic.setCurrentIndex(dialog.topic.findData("species"))
            entry = dialog.service.entry_for_image(image, "species")
            dialog.entries = [entry]; dialog._queue_built = True; dialog._show_current(); dialog.show()
            if scenario == "legacy_unavailable":
                dialog._history_target = ((image,), "untracked-legacy-operation"); dialog._update_actions(); dialog.undo_last()
                settle(opened[-1], "_task"); assert not opened[-1]._records
                capture(opened[-1], scenario, 1760, 960); opened[-1].reject(); continue
            if scenario == "cancelled":
                result = dialog.service.confirm_absent(entry, history_operation=operation, should_cancel=lambda:True)
                dialog._decision_complete(result, entry)
                assert result.status == "cancelled"
            elif scenario == "interrupted":
                context = operation.context_for(image); original = context.store.commit; calls = [0]
                def commit(intent):
                    calls[0] += 1
                    if calls[0] == 2:raise OSError("Synthetic TXT bookkeeping completion fault")
                    return original(intent)
                with patch.object(context.store, "commit", side_effect=commit):
                    dialog._apply(dialog.service.confirm_absent); settle(dialog)
                assert dialog._last_result.status == "interrupted"
            elif scenario == "txt_failed":
                with patch.object(ImageRecord, "export_caption", side_effect=OSError("Synthetic TXT unavailable")):
                    dialog._apply(dialog.service.confirm_absent); settle(dialog)
                assert dialog._last_result.status == "projection_failed"
            else:
                dialog._apply(dialog.service.confirm_absent); settle(dialog)
                assert dialog._last_result.status == "complete" and not dialog.entries
            capture(dialog, scenario)
            if scenario in {"complete", "interrupted"}:
                dialog.undo_last(); settle(opened[-1], "_task")
                if scenario == "complete":assert opened[-1]._records
                else:assert any(item.status == "needs_recovery" for item in opened[-1]._states)
                capture(opened[-1], scenario + "_exact_operation", 1760, 960); opened[-1].reject()
            dialog.hide()
    finally:
        for dialog in dialogs:dialog.reject(); settle(dialog)
        close_history_dialogs(parent)
        deadline = time.monotonic() + 20
        while history_dialogs_busy(parent) and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if history_dialogs_busy(parent):raise RuntimeError("History dialogs failed to drain")
        state.jobs.shutdown(); parent.close(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status":report["status"], "views":len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":raise SystemExit(main())
