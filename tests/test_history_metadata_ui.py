"""Actual Metadata UI separates private capture and per-image completion."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from test_history_workflow import capture_rig

pytestmark = pytest.mark.usefixtures("qt_test_scope")


def label_text(dialog):
    from PySide6.QtWidgets import QLabel
    return "\n".join(label.text() for label in dialog.findChildren(QLabel))


@pytest.mark.parametrize("native", [True, False])
def test_backup_off_result_distinguishes_native_private_recovery(tmp_path, native):
    from qt_app.metadata_backup_dialog import MetadataBackupResultDialog
    from tools.history_metadata_visual import metadata_result
    result = metadata_result(tmp_path)
    result.native_history = native
    dialog = MetadataBackupResultDialog(result)
    text = label_text(dialog)
    if native:
        assert "configured private history storage" in text
        assert "no durable restore was created" not in text
    else:
        assert "no durable restore was created" in text
        assert "copies remain" not in text
    dialog.close()


def test_native_partial_result_keeps_completed_failed_and_skipped_distinct(tmp_path):
    from PySide6.QtWidgets import QTreeWidget
    from qt_app.metadata_backup_dialog import MetadataBackupResultDialog
    from tools.history_metadata_visual import metadata_result
    dialog = MetadataBackupResultDialog(metadata_result(tmp_path, partial=True))
    text = label_text(dialog)
    for expected in ("Cancelled safely after completed images", "Changed and verified 1",
        "Already current 1", "Failed 1", "Unsupported 1", "Not processed 1", "Automatically recovered 0"):
        assert expected in text
    tree = dialog.findChild(QTreeWidget)
    assert tree.topLevelItemCount() == 5
    assert [tree.topLevelItem(i).text(2) for i in range(5)] == [
        "Changed and verified", "Already current", "Failed", "Unsupported / unavailable", "Not processed"]
    assert "private recovery were retained" in tree.topLevelItem(2).text(3)
    assert "original restored" not in tree.topLevelItem(2).text(2)
    dialog.close()


def test_native_plan_off_discloses_required_history_and_partial_restore(tmp_path):
    from qt_app.metadata_backup_dialog import MetadataBackupPlanDialog
    from tools.history_metadata_visual import native_metadata_plan
    dialog = MetadataBackupPlanDialog(native_metadata_plan(tmp_path), restore_available=True)
    text = label_text(dialog)
    assert "private history still retains saved Image Knowledge and required recovery copies" in text
    assert "Newer data is held" in text
    assert "Completed image restores are retained" in text
    assert "Restore changes nothing if any target is newer" not in text
    assert "no durable restore" not in text
    assert dialog.apply_button.isEnabled()
    assert not dialog.restore_button.isHidden()
    dialog.close()


@pytest.mark.parametrize("partial", [False, True])
def test_dataset_restore_warning_reports_actual_partial_completion(monkeypatch, tmp_path, partial):
    from qt_app.dataset_page import DatasetPage, QMessageBox
    from tools.history_metadata_visual import restore_page_boundary, restore_result
    page = restore_page_boundary()
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    DatasetPage._metadata_backup_restore_complete(page, restore_result(tmp_path, partial=partial))
    assert page.calls == ["discard", "finish", "refresh", "finished"]
    warning.assert_called_once()
    _, title, text = warning.call_args.args
    assert title == "Newer Metadata was not overwritten"
    assert f"Restored {int(partial)}" in text
    assert f"Already restored {int(partial)}" in text
    assert "Held newer images 2" in text
    assert page.status.text() in text and "held.png:" in text
    if partial:
        assert "Completed images were retained" in text
        assert "before changing any" not in text
    else:
        assert "Restore stopped; current data and recovery evidence were retained" in text
    page.close()


def test_dataset_shutdown_suppresses_modal_warning_but_finishes_refresh(monkeypatch, tmp_path):
    from qt_app.dataset_page import DatasetPage, QMessageBox
    from tools.history_metadata_visual import restore_page_boundary, restore_result
    page = restore_page_boundary(); page._shutdown_requested = True
    warning = Mock()
    monkeypatch.setattr(QMessageBox, "warning", warning)
    DatasetPage._metadata_backup_restore_complete(page, restore_result(tmp_path, partial=True))
    warning.assert_not_called()
    assert page.calls == ["discard", "finish", "refresh", "finished"]
    assert "Restored 1" in page.status.text()
    page.close()


def test_dataset_metadata_service_receives_real_native_capture_factory(monkeypatch, capture_rig):
    from PySide6.QtWidgets import QWidget, QDialog
    import qt_app.dataset_page as module
    from core import TagDatabase
    from core.history_workflow import HistoryCaptureOperation
    from core.history_configuration import path_key
    page = QWidget()
    page.settings = capture_rig.settings
    page.state = SimpleNamespace(knowledge=TagDatabase(capture_rig.settings_path.parent / "tags.json"),
        history_configuration=capture_rig.configuration,
        begin_long_operation=lambda *a:(False, "Synthetic existing operation"))
    page.characters = None
    page._metadata_backup_task = page._projection_task = page._training_export_task = None
    created = []
    real_service = module.MetadataBackupService
    def service(*args, **kwargs):
        value = real_service(*args, **kwargs); created.append(value); return value
    monkeypatch.setattr(module, "MetadataBackupService", service)
    monkeypatch.setattr(module.DatasetPage, "_storage_scope_ready", lambda *a, **k:True)
    monkeypatch.setattr(module, "MetadataSyncService", lambda *a:SimpleNamespace())
    monkeypatch.setattr(module, "show_operation_in_progress", lambda *a:None)
    monkeypatch.setattr(module, "USER_DATA_DIR", capture_rig.settings_path.parent / "user")
    monkeypatch.setattr(module, "MetadataBackupProtectionDialog", lambda *a:SimpleNamespace(
        exec=lambda:QDialog.Accepted, action="continue", backup_enabled=False))
    paths = list(capture_rig.images[:2])
    module.DatasetPage._backup_tags_to_metadata(page, paths)
    assert len(created) == 1
    operation = created[0].history_operation_factory(tuple(paths))
    assert isinstance(operation, HistoryCaptureOperation)
    assert set(operation.members) == {path_key(image) for image in paths}
    assert operation.operation_kind == "managed_metadata_backup"
    page.close()
