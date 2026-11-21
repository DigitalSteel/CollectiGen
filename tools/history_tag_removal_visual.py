"""Isolated 1080p evidence for Remove Everywhere history and recovery."""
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
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase
    from core import AppSettings, EventBus, ImageRecord, ImageTagRemovalService, OperationJournal, TagDatabase
    from core.background_jobs import BackgroundJobManager
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import configured_capture
    from qt_app.image_tag_removal_dialog import ImageTagRemovalDialog
    from qt_app.knowledge_page import KnowledgePage
    from qt_app.history_workflow import open_history, close_history_dialogs, history_dialogs_busy
    from qt_app.theme import apply_theme
    from version import VERSION
    import qt_visual_test as visual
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
    target = knowledge.add_known_tag("blue eyes", category="appearance")
    other = knowledge.add_known_tag("smile", category="expression"); knowledge.save()
    service = ImageTagRemovalService(knowledge, OperationJournal(output / "legacy" / "journal.jsonl"))
    parent = QWidget()
    parent.state = SimpleNamespace(settings=settings, history_configuration=configuration, knowledge=knowledge,
        jobs=BackgroundJobManager(), events=EventBus())
    parent.settings = settings
    parent.edit_image_data = SimpleNamespace(emit=lambda path:None)
    views, dialogs, opened = [], [], []
    def settle(dialog):
        visual.settle(app)
        deadline = time.monotonic() + 20
        while dialog._task is not None and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if dialog._task is not None:raise RuntimeError("Synthetic worker did not drain")
        visual.settle(app)
    def capture(dialog, name, width=1000, height=720):
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"tag_removal_{name}_{theme}", width, height))
    def show_history(images, operation):
        dialog = KnowledgePage._open_tag_removal_history(parent, images, operation)
        opened.append(dialog)
        return dialog
    try:
        for scenario in ("preview", "cancelled", "interrupted"):
            images = tuple(source / f"{scenario}-{number}.png" for number in range(3))
            for image in images:
                image.write_bytes(b"Synthetic identity only")
                record = ImageRecord(image)
                record.annotation.sdxl_tags = [target.display, other.display]
                record.annotation.tag_identities = {target.display:target.id, other.display:other.id}
                record.save_sidecar(force=True, knowledge=knowledge)
            operation = configured_capture(configuration, images, operation_kind="image_tag_removal",
                reason="Remove selected confirmed Tags from affected images")
            dialog = ImageTagRemovalDialog(service, images, [target.id], parent=parent,
                history_operation_factory=lambda paths:operation, history_opener=show_history,
                recovery_handler=lambda image:None,
                relationship_summary="2 incoming Tag relationships will be detached; 1 category will return to inherited base behavior.")
            dialogs.append(dialog); dialog.show(); settle(dialog)
            if scenario == "preview":
                assert dialog.preview.ready and dialog.remove_button.isEnabled()
                capture(dialog, scenario); dialog.reject(); continue
            if scenario == "cancelled":
                stop = [False]
                result = service.apply(dialog.preview, history_operation=operation,
                    should_cancel=lambda:stop[0], progress=lambda *a:stop.__setitem__(0, True))
            else:
                context = operation.context_for(images[1]); original = context.store.commit
                def fail(intent):
                    if intent.entity.entity_id == context.entity.entity_id:
                        raise OSError("History completion was interrupted. Keep the current image data and review recovery.")
                    return original(intent)
                with patch.object(context.store, "commit", side_effect=fail):
                    result = service.apply(dialog.preview, history_operation=operation)
            dialog._apply_ready(result)
            assert not dialog.completed and dialog.changed_paths() == images[:1]
            capture(dialog, scenario)
            dialog.history_button.click(); history = opened[-1]; settle(history)
            panel = history.active_panel
            assert panel.units.currentData() == "tags"
            assert panel._records or any(row.status == "needs_recovery" for row in panel._states)
            capture(history, scenario + "_exact_history", 1760, 960)
            if scenario == "cancelled":
                panel.changes.topLevelItem(0).child(0).setCheckState(0, Qt.Checked)
                app.processEvents(); panel.compare(); settle(history)
                assert panel.comparison.rowCount() > 0
                capture(history, "tag_comparison", 1760, 960)
            history.reject()
    finally:
        for dialog in dialogs:dialog.reject(); settle(dialog)
        close_history_dialogs(parent)
        deadline = time.monotonic() + 20
        while history_dialogs_busy(parent) and time.monotonic() < deadline:
            app.processEvents(); time.sleep(.005)
        if history_dialogs_busy(parent):raise RuntimeError("History dialogs failed to drain")
        parent.state.jobs.shutdown(); parent.close(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status":report["status"], "views":len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":raise SystemExit(main())
