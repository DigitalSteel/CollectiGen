"""Synthetic guided video setup and draft-loss decisions; no runtime or user media."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from core.video_generation_draft import load_video_draft
from core.video_runtime_preferences import (
    load_video_runtime_preferences, save_video_runtime_preferences,
)
from qt_app.video_generation_dialog import VideoGenerationDialog


class Jobs:
    def get(self, _job_id):
        return None


class Registry:
    def snapshot(self):
        return {"resources": {}}, "synthetic"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def dialog(tmp_path):
    value = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path)
    value._run = lambda label, operation, completed, **_kwargs: completed(operation())
    value._models.update(transformer="sha256:" + "a" * 64,
                         text_encoder="sha256:" + "b" * 64,
                         vae="sha256:" + "c" * 64)
    value._clean_draft_snapshot = value._draft_display_snapshot()
    return value


def test_guided_setup_is_reusable_without_model_or_prompt_leak(app, tmp_path):
    first = dialog(tmp_path)
    assert any(label.text() == "Minimum free disk space (GiB)"
               for label in first.findChildren(QLabel))
    first.source_root.setText(str(tmp_path / "explicit-comfy"))
    first.python_executable.setText(str(tmp_path / "python" / "python.exe"))
    first.python_runtime_root.setText(str(tmp_path / "python"))
    first.suggest_workspace_button.click()
    first.port.setValue(8191)
    first.free_gib.setValue(6)
    first.transformer_role.setCurrentIndex(first.transformer_role.findData("checkpoint"))
    first.positive.setPlainText("private synthetic prompt")
    first.save_local_setup()
    path = tmp_path / "local-video-runtime.json"
    raw = path.read_text(encoding="utf-8")
    assert "private synthetic prompt" not in raw
    assert "sha256:" not in raw
    assert "comfy-owned-workspace" in raw
    second = dialog(tmp_path)
    assert second._setup_snapshot() == first._setup_snapshot()
    assert not second._setup_dirty()
    assert not second.positive.toPlainText()
    second.port.setValue(8192)
    second.save_local_setup()
    assert (tmp_path / "local-video-runtime.previous.json").read_text(encoding="utf-8") == raw
    assert load_video_runtime_preferences(tmp_path)[0]["port"] == 8192
    first.deleteLater(); second.deleteLater()


def test_local_video_setup_stays_findable_without_default_technical_form(app, tmp_path):
    value = dialog(tmp_path)
    value._update_actions()
    value.show()
    app.processEvents()
    assert not value.runtime_settings_button.isChecked()
    assert not value.runtime_technical_button.isChecked()
    assert not value.storage_options_button.isChecked()
    assert not value.source_root.isVisible()
    assert not value.prepare_storage_button.isVisible()
    assert not value.recover_storage_button.isVisible()
    assert "0 of 4 paths" in value.runtime_summary.text()
    assert "3 of 3 model components" in value.runtime_summary.text()
    assert "not verified" in value.runtime_summary.text()

    value.setup_jump_button.click()
    assert value.runtime_settings_button.isChecked()
    assert value.source_root.hasFocus()
    value.source_root.setText(str(tmp_path / "existing-comfy"))
    value.python_executable.setText(str(tmp_path / "python" / "python.exe"))
    value.python_runtime_root.setText(str(tmp_path / "python"))
    value.suggest_workspace_button.click()
    entered = value._setup_snapshot()
    assert "4 of 4 paths" in value.runtime_summary.text()
    assert "not verified" in value.runtime_summary.text()
    value.runtime_settings_button.click()
    assert not value.source_root.isVisible()
    assert value._setup_snapshot() == entered
    value.runtime_technical_button.click()
    assert value.pack_button.isVisible()
    value.runtime_technical_button.click()

    value._runtime_preview = SimpleNamespace(config=SimpleNamespace(protected_loader=False))
    value._update_actions()
    assert "passed Preview Setup" in value.runtime_summary.text()
    value._runtime_preview = None
    value._runtime_storage_locator = tmp_path / "retained-model-preparation.json"
    value._update_actions()
    assert "Review Model Recovery" in value.setup_jump_button.text()
    assert "retained" in value.runtime_summary.text()
    assert value.storage_options_button.isChecked()
    assert value.recover_storage_button.isVisible()
    value.setup_jump_button.click()
    assert value.recover_storage_button.hasFocus()
    value.hide()
    value.deleteLater()


def test_setup_rejects_unknown_and_stale_records(app, tmp_path):
    value = dialog(tmp_path)
    fields = value._setup_fields()
    digest = save_video_runtime_preferences(tmp_path, fields, expected_sha256=None)
    with pytest.raises(RuntimeError, match="changed elsewhere"):
        save_video_runtime_preferences(tmp_path, dict(fields, port=8190), expected_sha256=None)
    path = tmp_path / "local-video-runtime.json"
    before = path.read_bytes()
    with pytest.raises(ValueError, match="unsupported fields"):
        save_video_runtime_preferences(tmp_path, dict(fields, model_path="unknown"),
                                       expected_sha256=digest)
    assert path.read_bytes() == before
    path.write_text('{"schema_id":"future"}', encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported schema"):
        load_video_runtime_preferences(tmp_path)
    assert path.read_text(encoding="utf-8") == '{"schema_id":"future"}'
    path.write_bytes(b"x" * (16 * 1024 + 1))
    with pytest.raises(ValueError, match="exceeds the supported size"):
        load_video_runtime_preferences(tmp_path)
    value.deleteLater()


def test_new_and_close_preserve_unsaved_draft_until_explicit_decision(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.positive.setPlainText("synthetic clip")
    value._confirm_draft_loss_choice = lambda: "cancel"
    value.new_draft()
    assert value.positive.toPlainText() == "synthetic clip"
    value.close_workspace()
    assert not value._closed
    target = tmp_path / "saved-video.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    value._confirm_draft_loss_choice = lambda: "save"
    value.new_draft()
    assert load_video_draft(target).positive_prompt == "synthetic clip"
    assert value.positive.toPlainText() == ""
    value.positive.setPlainText("discard me")
    value._confirm_draft_loss_choice = lambda: "discard"
    value.close_workspace()
    assert value._closed
    value.deleteLater()


def test_incomplete_save_and_app_preflight_wait_for_success(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    from core.video_generation_draft import VideoAuthoringDraft
    value = dialog(tmp_path)
    value.seed.setText("invalid")
    value._confirm_draft_loss_choice = lambda: "save"
    unfinished = tmp_path / "unfinished-video.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(unfinished), ""))
    pending = []
    value._run = lambda _label, operation, completed, **_kwargs: pending.append((operation, completed))
    value.new_draft()
    assert value.seed.text() == "invalid"
    assert value._draft_close_pending and not unfinished.exists()
    operation, completed = pending.pop()
    completed(operation())
    saved_unfinished = load_video_draft(unfinished)
    assert isinstance(saved_unfinished, VideoAuthoringDraft)
    assert saved_unfinished.controls["seed"] == "invalid"
    assert value.seed.text() != "invalid"
    assert not value._draft_close_pending
    value.seed.setText("3")
    value.positive.setPlainText("synthetic")
    target = tmp_path / "preflight.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    finished = []
    value.draft_save_finished.connect(lambda: finished.append(True))
    assert value.confirm_draft_loss() is False
    assert value._draft_close_pending and not finished and not target.exists()
    operation, completed = pending.pop()
    completed(operation())
    assert target.exists() and finished == [True]
    assert not value._draft_close_pending
    assert value.confirm_draft_loss() is True
    value.deleteLater()


def test_cancelled_app_close_keeps_edits_and_shutdown_can_resume(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("keep my edit")
    value._confirm_draft_loss_choice = lambda: "cancel"
    assert value.confirm_draft_loss() is False
    assert value.positive.toPlainText() == "keep my edit"
    assert not value._shutdown_requested
    value.request_background_shutdown()
    assert value._shutdown_requested
    assert value.resume_after_cancelled_shutdown()
    assert value.positive.toPlainText() == "keep my edit"
    value.deleteLater()


def test_app_close_discard_is_exact_snapshot_and_active_job_stays_retained(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("edited")
    choices = []
    def decide():
        choices.append(True)
        return "discard" if len(choices) == 1 else "cancel"
    value._confirm_draft_loss_choice = decide
    assert value.confirm_draft_loss()
    assert value.confirm_draft_loss()
    assert len(choices) == 1
    value.positive.setPlainText("edited again")
    assert not value.confirm_draft_loss()
    assert len(choices) == 2
    value._job_id = "still-running"
    value.jobs.get = lambda _job_id: SimpleNamespace(state="running")
    value.close_workspace()
    assert not value._closed
    value.deleteLater()
