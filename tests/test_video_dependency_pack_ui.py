"""Synthetic UI boundaries for the selected-file video Offline Pack."""
from __future__ import annotations

import json
import os
from pathlib import Path
import threading
import time
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QMessageBox

from core.background_jobs import BackgroundJobManager
from core.library_profiles import LibraryProfileRegistry
from core.video_dependency_pack import VideoDependencyPackService
from qt_app.video_dependency_pack_dialog import VideoDependencyPackDialog
from test_video_dependency_pack import _selection


def _selection_json(tmp_path: Path):
    selection = _selection(tmp_path, closure=False)
    payload = selection.manifest_dict()
    payload["schema_id"] = "collectigen.video-pack-selection.v1"
    payload.pop("independently_offline_qualified")
    for row, item in zip(payload["files"], selection.files):
        row["relative_path"] = row.pop("path")
        row["source_path"] = str(item.path)
    path = tmp_path / "selection.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path, selection


def _settings():
    return SimpleNamespace(external_write_backup_mode="off", external_write_backup_directory="",
                           library_registry=lambda: LibraryProfileRegistry())


def _settle(dialog, *, timeout=5):
    app = QApplication.instance()
    deadline = time.monotonic() + timeout
    while dialog.has_active_background_work() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.005)
    app.processEvents()
    assert not dialog.has_active_background_work(), dialog.status.text()


def test_normal_runtime_builder_loads_reviewable_selection_without_json(qt_test_scope, tmp_path):
    selection = _selection(tmp_path, closure=False)
    jobs = BackgroundJobManager()
    called = []
    def build(*, should_cancel=None):
        called.append(True)
        assert callable(should_cancel)
        return selection
    dialog = VideoDependencyPackDialog(jobs, _settings(), selection_builder=build)
    try:
        assert dialog.build_selection_button.isEnabled()
        dialog.build_selection_button.click()
        _settle(dialog)
        assert called == [True]
        assert dialog.selection is selection
        assert "Reviewed runtime" in dialog.selection_path.text()
        assert "Runtime closure not supplied" in dialog.closure_status.text()
        assert not dialog.publish_button.isEnabled()
    finally:
        dialog.close(); jobs.shutdown()


def test_video_runtime_pack_button_uses_real_selection_and_verified_export(qt_test_scope, tmp_path, monkeypatch):
    from test_video_dependency_pack_selection import _fixture
    from qt_app.video_generation_dialog import VideoGenerationDialog
    preview = _fixture(tmp_path)
    jobs = BackgroundJobManager()
    video = VideoGenerationDialog(jobs, SimpleNamespace(), _settings(), tmp_path / "draft")
    video._runtime_preview = preview
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    try:
        video.open_dependency_pack()
        dialog = video._pack_dialog
        dialog.build_selection_button.click()
        _settle(dialog)
        assert dialog.selection is not None, dialog.status.text()
        assert set(dialog.selection.model_roles) == {"transformer", "text_encoder", "vae"}
        target = tmp_path / "exported-pack"
        dialog.destination_edit.setText(str(target))
        dialog.preview_pack(); _settle(dialog)
        assert dialog.plan is not None, dialog.status.text()
        dialog.confirm_destination.setChecked(True)
        dialog.publish_pack(); _settle(dialog)
        assert dialog.result is not None, dialog.status.text()
        dialog.verify_pack(); _settle(dialog)
        assert dialog.verification is not None
        assert not dialog.selection.runtime_closure_supplied
        assert not preview.config.workspace_root.exists()
    finally:
        video._runtime_preview = None
        if video._pack_dialog:
            video._pack_dialog.close()
        video.close(); jobs.shutdown()


def test_selected_pack_preview_requires_exact_confirmation_and_preserves_gates(qt_test_scope, tmp_path, monkeypatch):
    selection_path, selection = _selection_json(tmp_path)
    jobs = BackgroundJobManager()
    dialog = VideoDependencyPackDialog(jobs, _settings())
    destination = tmp_path / "new-offline-pack"
    try:
        dialog.show()
        assert dialog.width() <= 1080 and dialog.height() <= 1080
        assert dialog.load_selection_file(selection_path)
        assert "5 selected files" in dialog.summary.text()
        assert "synthetic-license-id" in dialog.license_status.text()
        assert "Runtime closure not supplied" in dialog.closure_status.text()
        assert not dialog.publish_button.isEnabled()
        dialog.destination_edit.setText(str(destination))
        dialog.preview_pack()
        _settle(dialog)
        assert dialog.plan is not None and dialog.plan.selection.fingerprint == selection.fingerprint
        assert not destination.exists()
        assert not dialog.publish_button.isEnabled()
        dialog.confirm_destination.setChecked(True)
        assert dialog.publish_button.isEnabled()
        monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.No)
        dialog.publish_pack()
        assert not dialog.has_active_background_work() and not destination.exists()
        monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.Yes)
        if os.name == "nt":
            dialog.publish_pack()
            _settle(dialog)
            assert dialog.result.status == "published"
            assert all(item.path.is_file() for item in selection.files)
            dialog.verify_pack()
            _settle(dialog)
            assert dialog.verification.file_count == len(selection.files)
            assert not dialog.verification.independently_offline_qualified
            assert "runtime_dependency_closure_not_supplied" in dialog.status.text()
    finally:
        jobs.shutdown(wait=True, timeout=5)
        dialog.close()


def test_destination_change_discards_reviewed_pack_and_invalid_selection_cannot_preview(qt_test_scope, tmp_path):
    selection_path, _ = _selection_json(tmp_path)
    jobs = BackgroundJobManager()
    dialog = VideoDependencyPackDialog(jobs, _settings())
    try:
        wrong = tmp_path / "duplicate.json"
        wrong.write_text('{"schema_id":"collectigen.video-pack-selection.v1","files":[],"files":[]}', encoding="utf-8")
        assert not dialog.load_selection_file(wrong)
        assert dialog.selection is None and not dialog.preview_button.isEnabled()
        assert dialog.load_selection_file(selection_path)
        dialog.destination_edit.setText(str(tmp_path / "first-pack"))
        dialog.preview_pack()
        _settle(dialog)
        assert dialog.plan is not None
        dialog.confirm_destination.setChecked(True)
        dialog.destination_edit.setText(str(tmp_path / "different-pack"))
        assert dialog.plan is None and not dialog.confirm_destination.isChecked()
        assert not dialog.publish_button.isEnabled()
        assert not (tmp_path / "first-pack").exists()
        assert not dialog.load_selection_file(wrong)
        assert dialog.selection is None and not dialog.preview_button.isEnabled()
    finally:
        jobs.shutdown(wait=True, timeout=5)
        dialog.close()


def test_incomplete_publish_exposes_confirmed_finish_recovery(qt_test_scope, tmp_path, monkeypatch):
    selection_path, _ = _selection_json(tmp_path)
    jobs = BackgroundJobManager()
    service = VideoDependencyPackService()
    dialog = VideoDependencyPackDialog(jobs, _settings(), service=service)
    destination = tmp_path / "recoverable-pack"
    original_publish = service._publish_stage
    try:
        assert dialog.load_selection_file(selection_path)
        dialog.destination_edit.setText(str(destination))
        dialog.preview_pack()
        _settle(dialog)
        dialog.confirm_destination.setChecked(True)
        monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.Yes)
        monkeypatch.setattr(service, "_publish_stage", lambda *_a: (_ for _ in ()).throw(OSError("synthetic interruption")))
        dialog.publish_pack()
        _settle(dialog)
        assert dialog.result.status == "recovery_required"
        assert service._journal_path(destination).is_file()
        assert not destination.exists() and not dialog.confirm_destination.isChecked()
        dialog.recover_pack()
        assert not dialog.has_active_background_work() and service._journal_path(destination).exists()
        dialog.confirm_destination.setChecked(True)
        monkeypatch.setattr(service, "_publish_stage", original_publish)
        dialog.recover_pack()
        _settle(dialog)
        assert dialog.result.status == "published"
        assert destination.is_dir() and not service._journal_path(destination).exists()
    finally:
        jobs.shutdown(wait=True, timeout=5)
        dialog.close()


def test_shutdown_waits_for_owned_preview_and_can_resume(qt_test_scope, tmp_path):
    selection_path, _ = _selection_json(tmp_path)
    jobs = BackgroundJobManager()
    entered = threading.Event()
    release = threading.Event()

    class SlowService(VideoDependencyPackService):
        def preview(self, selection, destination, *, should_cancel=None, disk_free=None):
            entered.set()
            release.wait(3)
            if should_cancel and should_cancel():
                raise InterruptedError("Preview cancelled")
            return super().preview(selection, destination, should_cancel=should_cancel, disk_free=disk_free)

    dialog = VideoDependencyPackDialog(jobs, _settings(), service=SlowService())
    finished = []
    dialog.background_work_finished.connect(lambda: finished.append(True))
    try:
        assert dialog.load_selection_file(selection_path)
        dialog.destination_edit.setText(str(tmp_path / "offline-pack"))
        dialog.preview_pack()
        assert entered.wait(2)
        assert dialog.has_active_background_work()
        assert dialog.request_background_shutdown() is False
        assert dialog.has_active_background_work() and not finished
        release.set()
        _settle(dialog)
        assert finished == [True]
        assert dialog.resume_after_cancelled_shutdown()
        assert dialog.preview_button.isEnabled()
        assert not (tmp_path / "offline-pack").exists()
    finally:
        release.set()
        jobs.shutdown(wait=True, timeout=5)
        dialog.close()
