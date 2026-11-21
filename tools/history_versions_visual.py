"""Synthetic 1080p evidence for the shared saved Image Knowledge browser."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def synthetic_history(root):
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_versions import HistoryStore
    from core.image_knowledge_history import ImageKnowledgeHistory
    from core.image_record import ImageRecord
    from core.settings import AppSettings
    from core.history_browser import HistoryBrowser
    source = root / "Synthetic images"
    source.mkdir(parents=True)
    settings = AppSettings(ingest_directory=str(source))
    path = root / "synthetic-settings.json"
    settings.save(path)
    value = stage_binding(settings, {}, "ingest", str(root / "Private storage"), str(root / "Private storage" / "History"), private_local=True)
    settings.update_history_storage(value, expected={}, expected_sources=source_signature(settings), path=path)
    config = HistoryConfigurationService(settings, settings_path=path)
    descriptor = config.resolve(source_key="ingest")
    service = ImageKnowledgeHistory(HistoryStore(descriptor.scope()), authority_guard=lambda: config.write_guard(descriptor, source_key="ingest"))
    records = []
    for name in ("Harbor study", "Forest study", "City study"):
        image = source / (name + ".png")
        image.write_bytes(b"Synthetic fixture: no pixels are decoded")
        record = ImageRecord(image, history_context=service.context(image, operation_id="initial-save", operation_kind="Initial saved descriptions", reason="Reviewed original description", producer="CollectiGen"))
        record.annotation.plain_language = ["A quiet scene in soft afternoon light."]
        record.save_sidecar(force=True)
        record.history_context = service.context(image, operation_id="description-batch", operation_kind="Description batch", reason="Revised lighting descriptions for the selected images", producer="CollectiGen")
        record.annotation.plain_language = ["A quiet scene in warm evening light."]
        record.annotation.sdxl_tags = ["newer unrelated tag"]
        record.save_sidecar(force=True)
        records.append(record)
    return HistoryBrowser(config, [record.image_path for record in records], operation_target="description-batch"), service, records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--comparison-only", action="store_true", help="Capture only affected readable comparisons in dark and light themes")
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"), TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtCore import Qt
    from core.background_jobs import BackgroundJobManager
    from core.history_browser import HistoryBrowser
    from core.history_configuration import HistoryConfigurationService
    from core.settings import AppSettings
    from qt_app.history_versions_dialog import HistoryVersionsDialog
    from qt_app.theme import APP_STYLESHEET, apply_theme
    from version import VERSION
    import qt_visual_test as visual
    visual.OUTPUT = output
    previous_hook = sys.excepthook
    def retain_signal_failure(kind, value, trace):
        import traceback
        (output / "signal-failure.txt").write_text("".join(traceback.format_exception(kind, value, trace)), encoding="utf-8")
        previous_hook(kind, value, trace)
    sys.excepthook = retain_signal_failure
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(APP_STYLESHEET)
    apply_theme(app, "dark")
    jobs = BackgroundJobManager()
    dialogs, views = [], []
    def settle(dialog):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            app.processEvents()
            if dialog._task is None: return
            time.sleep(.005)
        raise RuntimeError("Synthetic history worker did not settle")
    def show(browser, **kwargs):
        dialog = HistoryVersionsDialog(browser, jobs, **kwargs)
        dialogs.append(dialog)
        dialog.show()
        settle(dialog)
        return dialog
    def capture(dialog, name):
        if args.comparison_only and name not in {"history_proposed_description_restore", "history_proposed_description_restore_light"}: return
        views.append(visual.capture(app, dialog, name, 1760, 960))
    def select(dialog):
        dialog.changes.topLevelItem(0).child(0).setCheckState(0, Qt.Checked)
        dialog.compare_button.click()
        settle(dialog)
    def choose(dialog):
        for index in range(dialog.comparison.rowCount()):
            combo = dialog.comparison.cellWidget(index, 6)
            if combo.isEnabled(): combo.setCurrentIndex(combo.findData("historical"))
        dialog.review_choices.click()
        settle(dialog)
    try:
        empty = show(HistoryBrowser(HistoryConfigurationService(AppSettings()), [output / "Unknown image.png"]))
        capture(empty, "history_unconfigured")
        empty.hide()
        browser, service, records = synthetic_history(output)
        dialog = show(browser)
        capture(dialog, "history_changes_exact_members")
        dialog.tabs.setCurrentIndex(1); settle(dialog)
        capture(dialog, "history_versions_fixed_operation")
        dialog.tabs.setCurrentIndex(0); settle(dialog)
        select(dialog)
        capture(dialog, "history_comparison_choices_required")
        choose(dialog)
        assert dialog.apply_button.isEnabled(), dialog.status.text()
        dialog.comparison.setCurrentCell(0, 0)
        capture(dialog, "history_proposed_description_restore")
        apply_theme(app, "light")
        capture(dialog, "history_proposed_description_restore_light")
        apply_theme(app, "dark")
        if args.comparison_only:
            report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
                status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
            (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"status": report["status"], "views": len(views)}))
            return 0 if report["status"] == "passed" else 1
        dialog.apply_button.click(); settle(dialog)
        capture(dialog, "history_restore_result")
        dialog.hide()
        record = records[1]
        record.history_context = service.context(record.image_path, operation_id="later-overlap", operation_kind="Later description edit", producer="CollectiGen")
        record.annotation.plain_language = ["A different current description from a later operation."]
        record.save_sidecar(force=True)
        overlap = show(HistoryBrowser(browser.configuration, [record.image_path], operation_target="description-batch"))
        select(overlap)
        capture(overlap, "history_later_overlap")
        overlap.hide()
        record = records[2]
        record.history_context = service.context(record.image_path, operation_id="later-context", operation_kind="Changed subject", producer="CollectiGen")
        record.annotation.add_character(character_id="synthetic-new-subject")
        record.annotation.plain_language = ["A description for the newer subject."]
        record.save_sidecar(force=True)
        held = show(HistoryBrowser(browser.configuration, [record.image_path], operation_target="description-batch"))
        select(held); choose(held)
        assert not held.apply_button.isEnabled()
        capture(held, "history_dependency_held")
        held.hide()
        complete = show(HistoryBrowser(browser.configuration, [records[0].image_path], operation_target="description-batch"))
        complete.units.setCurrentIndex(complete.units.findData("record"))
        select(complete); choose(complete)
        assert complete.apply_button.isEnabled(), complete.status.text()
        capture(complete, "history_complete_saved_data_scope")
        complete.hide()
        absent = show(HistoryBrowser(browser.configuration, [records[0].image_path], operation_target="initial-save"))
        absent.units.setCurrentIndex(absent.units.findData("record_absence"))
        select(absent); choose(absent)
        assert absent.apply_button.isEnabled(), absent.status.text()
        capture(absent, "history_recorded_absence_scope")
        absent.hide()
        raw = records[2].sidecar_path.read_bytes()
        intended = json.loads(raw)
        intended["plain_language"] = ["Interrupted synthetic save"]
        service.store.prepare(records[2].history_context.entity, raw, json.dumps(intended).encode(), operation_id="pending-recovery")
        recovery = show(HistoryBrowser(browser.configuration, [records[2].image_path]), recovery_handler=lambda image: None)
        recovery.changes.setCurrentItem(recovery.changes.topLevelItem(0))
        capture(recovery, "history_exact_editor_recovery_route")
    finally:
        for dialog in dialogs:
            dialog.reject()
            settle(dialog)
        jobs.shutdown()
        app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "views": len(views), "issues": {view["name"]: view["issues"] for view in views if view["issues"]}}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    try:
        result = main()
    except Exception:
        import traceback
        if "--output" in sys.argv:
            destination = Path(sys.argv[sys.argv.index("--output") + 1])
            if destination.is_dir():
                (destination / "failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise
    raise SystemExit(result)
