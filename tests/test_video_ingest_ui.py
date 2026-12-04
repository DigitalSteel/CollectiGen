"""Connected synthetic receipt review, copy, catalog and shutdown checks."""
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog

from core.video_asset import VideoAssetRecord, companion_path
from qt_app.video_ingest_dialog import VideoIngestDialog
from test_video_ingest import _fixture


def _until(scope, predicate):
    deadline = monotonic() + 8
    while not predicate() and monotonic() < deadline:
        scope.settle()
        sleep(.005)
    assert predicate()


def _state():
    return SimpleNamespace(begin_long_operation=Mock(return_value=(True, "")),
                           finish_long_operation=Mock())


def test_verified_result_review_copies_then_lists_unreviewed_video(qt_test_scope, tmp_path):
    service, receipt, source, ingest, _history, descriptor = _fixture(tmp_path)
    descriptor["generation"]["request"].update(
        positive_prompt="A synthetic moving square", motion="Move right",
        camera="Fixed", goal="Show a short silent test clip",
    )
    dialog = VideoIngestDialog(_state(), ingest, service=service,
                               receipt_path=receipt, source_path=source)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._plan is not None and dialog._task is None)
    assert dialog.copy_button.isEnabled()
    assert not dialog.rows.isVisible()
    assert not companion_path(source).exists()  # Review is read-only.
    imported = []
    dialog.imported.connect(imported.append)
    dialog.copy_button.click()
    _until(qt_test_scope, lambda: dialog.rows.count() == 1 and dialog._task is None)
    assert imported == [ingest / source.name]
    assert dialog.rows.isVisible()
    assert source.exists()
    record = VideoAssetRecord.read(imported[0])
    assert record.to_dict()["review_status"] == "needs_review"
    assert record.to_dict()["generation"] == descriptor["generation"]
    dialog.rows.setCurrentRow(0)
    _until(qt_test_scope, lambda: dialog._record is not None and dialog._task is None)
    assert dialog.play_button.isEnabled()
    assert "Duration:" in dialog.details.toPlainText()
    assert "A synthetic moving square" in dialog.details.toPlainText()
    assert "Move right" in dialog.details.toPlainText()
    assert "schema_id" not in dialog.details.toPlainText()
    dialog.raw_record.setChecked(True)
    assert "collectigen.video-asset.v1" in dialog.details.toPlainText()
    dialog.close()


def test_video_privacy_crossing_needs_exact_confirmation(qt_test_scope, tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path, shared_destination=True)
    dialog = VideoIngestDialog(_state(), ingest, service=service,
                               receipt_path=receipt, source_path=source)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._plan is not None and dialog._task is None)
    assert dialog.boundary.isVisible()
    assert not dialog.copy_button.isEnabled()
    dialog.boundary.setChecked(True)
    assert dialog.copy_button.isEnabled()
    dialog.copy_button.click()
    _until(qt_test_scope, lambda: (ingest / source.name).exists() and dialog._task is None)
    assert companion_path(ingest / source.name).is_file()
    dialog.close()
    assert source.is_file()


def test_cancel_after_copy_still_shows_imported_video(qt_test_scope, tmp_path, monkeypatch):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    dialog = VideoIngestDialog(_state(), ingest, service=service,
                               receipt_path=receipt, source_path=source)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._plan is not None and dialog._task is None)
    imported = []
    dialog.imported.connect(imported.append)
    original_copy = service.moves.copy

    def copy_then_cancel(*args, **kwargs):
        result = original_copy(*args, **kwargs)
        dialog._task.cancel()  # Thread-safe event; transaction already committed.
        return result

    monkeypatch.setattr(service.moves, "copy", copy_then_cancel)
    dialog.copy_button.click()
    _until(qt_test_scope, lambda: dialog.rows.count() == 1 and dialog._task is None)
    assert imported == [ingest / source.name]
    assert "Cancelled" not in dialog.status.text()
    assert source.is_file() and companion_path(imported[0]).is_file()
    dialog.close()


def test_video_preview_close_cancels_and_drains_before_finishing(qt_test_scope, tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    entered = Event()
    def preview(*_args, should_cancel):
        entered.set()
        while not should_cancel():
            sleep(.005)
        raise InterruptedError("cancelled")
    service.preview = preview
    state = _state()
    dialog = VideoIngestDialog(state, ingest, service=service,
                               receipt_path=receipt, source_path=source)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, entered.is_set)
    assert dialog.has_active_background_work()
    finished = []
    dialog.finished.connect(finished.append)
    dialog.close()
    _until(qt_test_scope, lambda: bool(finished))
    assert not dialog.has_active_background_work()
    state.finish_long_operation.assert_called_once_with("ingest")
    assert not companion_path(source).exists()


def test_video_catalog_unknown_schema_is_inspectable_not_playable(qt_test_scope, tmp_path):
    import json
    source = tmp_path / "future.mp4"
    source.write_bytes(b"opaque")
    payload = {"schema_id": "collectigen.video-asset.future", "schema_version": 900,
               "unknown": {"timeline": [1, 2]}, "review_status": "needs_review"}
    companion_path(source).write_text(json.dumps(payload), encoding="utf-8")
    dialog = VideoIngestDialog(_state(), tmp_path)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog.rows.count() == 1 and dialog._task is None)
    dialog.rows.setCurrentRow(0)
    _until(qt_test_scope, lambda: dialog._record is not None and dialog._task is None)
    assert not dialog.play_button.isEnabled()
    assert dialog._record.to_dict() == payload
    assert "newer schema" in dialog.status.text()
    dialog.close()


def test_empty_video_catalog_explains_next_action(qt_test_scope, tmp_path):
    dialog = VideoIngestDialog(_state(), tmp_path)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._task is None and "registered" in dialog.status.text())
    assert dialog.rows.count() == 0
    assert "Copy Verified Video to Ingest" in dialog.details.toPlainText()
    assert not dialog.play_button.isEnabled()
    dialog.close()


def test_changed_receipt_holds_copy_without_writing_companion(qt_test_scope, tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    receipt.write_text('{"status":"verified","job_id":"changed"}', encoding="utf-8")
    dialog = VideoIngestDialog(_state(), ingest, service=service,
                               receipt_path=receipt, source_path=source)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog._plan is not None and dialog._task is None)
    assert not dialog._plan.ready and not dialog.copy_button.isEnabled()
    assert "receipt" in dialog.details.toPlainText().lower()
    assert not companion_path(source).exists()
    dialog.close()


def test_player_start_error_is_visible_and_dialog_shutdown_waits_for_active_player(
    qt_test_scope, monkeypatch, tmp_path,
):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    assert service.transfer(plan).status == "transferred"
    dialog = VideoIngestDialog(_state(), ingest)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog.rows.count() == 1 and dialog._task is None)
    dialog.rows.setCurrentRow(0)
    _until(qt_test_scope, lambda: dialog._record is not None and dialog._task is None)

    from qt_app import video_preview_dialog as preview_module
    original = preview_module.VideoPreviewDialog
    monkeypatch.setattr(preview_module, "VideoPreviewDialog",
                        lambda *_a, **_k: (_ for _ in ()).throw(ValueError("missing frame evidence")))
    dialog.play_button.click()
    assert "missing frame evidence" in dialog.status.text()

    class ActivePlayer(QDialog):
        background_work_finished = Signal()

        def __init__(self, *_args, **kwargs):
            super().__init__(kwargs.get("parent"))
            self.active = True
            self.shutdown_requested = False

        def has_active_background_work(self):
            return self.active

        def request_background_shutdown(self):
            self.shutdown_requested = True
            return True

    monkeypatch.setattr(preview_module, "VideoPreviewDialog", ActivePlayer)
    dialog.play_button.click()
    player = dialog._player
    assert isinstance(player, ActivePlayer)
    dialog.close()
    assert player.shutdown_requested and dialog.has_active_background_work()
    player.active = False
    player.background_work_finished.emit()
    _until(qt_test_scope, lambda: not dialog.isVisible())
    monkeypatch.setattr(preview_module, "VideoPreviewDialog", original)


def test_real_player_close_releases_ingest_owner_and_allows_reopen(qt_test_scope, tmp_path):
    service, receipt, source, ingest, _history, _descriptor = _fixture(tmp_path)
    plan = service.preview(receipt, source, ingest)
    assert service.transfer(plan).status == "transferred"
    dialog = VideoIngestDialog(_state(), ingest)
    qt_test_scope.show(dialog)
    _until(qt_test_scope, lambda: dialog.rows.count() == 1 and dialog._task is None)
    dialog.rows.setCurrentRow(0)
    _until(qt_test_scope, lambda: dialog._record is not None and dialog._task is None)
    dialog.play_button.click()
    first = dialog._player
    assert first is not None
    _until(qt_test_scope, lambda: "unavailable" in first.status.text())
    _until(qt_test_scope, lambda: not first.has_active_background_work())
    first_finished = []
    first.finished.connect(first_finished.append)
    first.close()
    _until(qt_test_scope, lambda: not first.isVisible())
    assert first_finished == [QDialog.Rejected]
    assert dialog._player is None
    assert dialog.play_button.isEnabled()
    first.close()
    qt_test_scope.settle()
    assert first_finished == [QDialog.Rejected]
    dialog.play_button.click()
    second = dialog._player
    assert second is not None and second is not first
    second.close()
    _until(qt_test_scope, lambda: dialog._player is None)
    dialog.close()
