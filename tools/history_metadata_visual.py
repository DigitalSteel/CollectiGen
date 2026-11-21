"""Synthetic native Metadata result and Dataset restore-message evidence."""
from pathlib import Path
import argparse
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def metadata_result(root, *, partial=False):
    from core.metadata_backup import MetadataBackupResult, MetadataBackupResultItem
    items = [MetadataBackupResultItem(root / "completed.png", "verified", "Managed fields and saved history were verified.")]
    if partial:
        items.extend([
            MetadataBackupResultItem(root / "current.png", "current", "Managed Metadata is already current."),
            MetadataBackupResultItem(root / "held.png", "failed", "History completion was interrupted. Current data and private recovery were retained."),
            MetadataBackupResultItem(root / "unavailable.png", "unsupported", "Managed Metadata is unavailable for this format."),
            MetadataBackupResultItem(root / "unprocessed.png", "not_processed", "Stopped before this image changed."),
        ])
    return MetadataBackupResult(items=items, cancelled=partial, native_history=True)


def restore_result(root, *, partial=False):
    from core.metadata_backup import MetadataBackupRestoreResult
    return MetadataBackupRestoreResult(
        restored=[root / "completed.png"] if partial else [],
        already_restored=[root / "already-restored.png"] if partial else [],
        held=[root / "held.png", root / "unprocessed.png"],
        errors=["held.png: Saved Image Knowledge changed after the Metadata operation. Review this exact image before retrying."],
    )


def native_metadata_plan(root):
    from core.metadata_backup import MetadataBackupPlan, MetadataBackupPlanItem
    image = root / "selected.png"
    return MetadataBackupPlan(
        items=[MetadataBackupPlanItem(image, "change", "XMP:Subject +1 / -0; XMP:Description +0 / -0")],
        backup_enabled=False, history_operations={image: SimpleNamespace(operation_id="synthetic-native")},
        required_free_bytes=4096, available_free_bytes=1024 * 1024,
    )


def restore_page_boundary():
    """A QWidget owner; the production completion method creates the message."""
    from PySide6.QtWidgets import QWidget, QLabel
    page = QWidget()
    page.status = QLabel(page)
    page.header = SimpleNamespace(set_status=page.status.setText)
    page.calls = []
    page._shutdown_requested = False
    page._discard_metadata_downstream_context = lambda: page.calls.append("discard")
    page._finish_metadata_backup_task = lambda: page.calls.append("finish")
    page._refresh_metadata_backup_paths = lambda: page.calls.append("refresh")
    page._notify_background_work_finished = lambda: page.calls.append("finished")
    return page


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from tools.test_evidence import claim_output_directory, build_test_evidence
    output = claim_output_directory(args.output)
    os.environ.update(QT_QPA_PLATFORM="offscreen", TAG_MANAGER_UI_TEST="1",
        TAG_MANAGER_UI_TEST_USER_DATA_DIR=str(output / "profile"),
        TAG_MANAGER_UI_TEST_CACHE_DIR=str(output / "cache"))
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.metadata_backup_dialog import MetadataBackupResultDialog, MetadataBackupPlanDialog, MetadataBackupProtectionDialog
    from core import AppSettings, ExternalWritePolicy
    import qt_app.dataset_page as dataset_module
    from qt_app.theme import apply_theme
    from version import VERSION
    import qt_visual_test as visual
    visual.OUTPUT = output
    app = QApplication.instance() or QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf"):
        if QFontDatabase.addApplicationFont("C:/Windows/Fonts/" + name) < 0:
            raise RuntimeError("Segoe UI unavailable")
    app.setFont(QFont("Segoe UI", 10)); app.setStyle("Fusion")
    page = restore_page_boundary()
    dialogs, views = [], []
    def capture(dialog, name, width, height):
        for theme in ("light", "dark"):
            apply_theme(app, theme)
            views.append(visual.capture(app, dialog, f"history_metadata_{name}_{theme}", width, height))
    try:
        settings = AppSettings(external_write_backup_mode="off")
        protection = MetadataBackupProtectionDialog(ExternalWritePolicy.from_settings(settings), settings.library_registry(), page)
        dialogs.append(protection)
        capture(protection, "protection_off", 920, 420); protection.close()
        plan = MetadataBackupPlanDialog(native_metadata_plan(output / "Synthetic images"), page, restore_available=True)
        dialogs.append(plan)
        capture(plan, "native_plan_off", 1180, 720); plan.close()
        for partial in (False, True):
            dialog = MetadataBackupResultDialog(metadata_result(output / "Synthetic images", partial=partial), page)
            dialogs.append(dialog)
            capture(dialog, "partial_result" if partial else "backup_off", 1180, 720)
            dialog.close()
        for partial in (False, True):
            messages = []
            def warning(parent, title, message):
                box = QMessageBox(QMessageBox.Warning, title, message, QMessageBox.Ok, parent)
                messages.append(box); dialogs.append(box)
                return QMessageBox.Ok
            with patch.object(dataset_module.QMessageBox, "warning", side_effect=warning):
                dataset_module.DatasetPage._metadata_backup_restore_complete(page,
                    restore_result(output / "Synthetic images", partial=partial))
            assert len(messages) == 1
            assert "Restored 1" in messages[0].text() if partial else "Restored 0" in messages[0].text()
            capture(messages[0], "partial_restore" if partial else "held_restore", 920, 380)
            messages[0].close()
    finally:
        for dialog in dialogs:dialog.close()
        page.close(); app.processEvents()
    report = dict(build_test_evidence(ROOT, VERSION, Path(__file__)), views=views,
        status="passed" if not any(view["issues"] for view in views) else "needs_layout_review")
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status":report["status"], "views":len(views)}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":raise SystemExit(main())
