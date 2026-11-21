from __future__ import annotations

import time
from pathlib import Path

from PIL import Image
import pytest


@pytest.fixture
def app(monkeypatch, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return qt_test_scope.app


def settle(app, dialog):
    deadline = time.monotonic() + 10
    while dialog._task is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    assert dialog._task is None, dialog.status.text()


def test_shared_manual_preview_execute_recovery_and_ingest_handoff(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    source = tmp_path / "source.png"
    Image.new("RGBA", (40, 20), "red").save(source)
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, [source], settings_file=tmp_path / "policy.json", purpose="resize")
    dialog.output_root.setText(str(tmp_path / "versions"))
    dialog.use_target.setChecked(True)
    dialog.manual_target.setValue(.0032)
    try:
        dialog.inspect(); settle(app, dialog)
        assert "40 × 20" in dialog.inspection_text.toPlainText()
        dialog.preview(); settle(app, dialog)
        assert len(dialog.plans) == 1, dialog.status.text()
        assert "80 × 40" in dialog.preview_text.toPlainText()
        assert dialog.execute_button.isEnabled()
        dialog.execute(); settle(app, dialog)
        assert dialog.results[0]["state"] == "verified", dialog.status.text()
        captured = []
        dialog.ingest_requested.connect(captured.extend)
        dialog.ingest()
        assert [version.output for version in captured] == [Path(dialog.results[0]["output"])]
        assert all(version.verify() for version in captured)
        dialog.undo(); settle(app, dialog)
        assert dialog.results[0]["state"] == "undone"
        dialog.restore(); settle(app, dialog)
        assert dialog.results[0]["state"] == "verified"
        dialog.history(); settle(app, dialog)
        assert len(dialog.results) == 1
    finally:
        dialog.close(); jobs.shutdown()


def test_policy_rejects_invalid_range_and_preview_invalidates(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, settings_file=tmp_path / "policy.json")
    try:
        assert not dialog.automatic_upscale.isChecked()
        assert not dialog.automatic_downscale.isChecked()
        dialog.lower_mp.setValue(12)
        dialog.save_policy()
        assert not (tmp_path / "policy.json").exists()
        dialog.lower_mp.setValue(3)
        dialog.save_policy()
        assert (tmp_path / "policy.json").exists()
        dialog.plans = [{"fingerprint": "fake"}]
        dialog.manual_target.setValue(5)
        assert dialog.plans == []
        dialog.automatic_upscale.setChecked(True)
        dialog.save_policy()
        assert "Choose a protected version folder" in dialog.status.text()
    finally:
        dialog.close(); jobs.shutdown()


def test_resolution_settings_excludes_image_work_and_opens_dedicated_saved_versions(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, settings_file=tmp_path / "policy.json")
    try:
        assert dialog.tabs.tabBar().isHidden()
        assert [dialog.command_controller.bar.tabs.tabData(index)
                for index in range(dialog.command_controller.bar.tabs.count())] == [
                    "Policy", "Automatic Resizing",
                ]
        assert dialog.command_controller.select_group("Automatic Resizing")
        assert dialog.tabs.currentIndex() == 3
        assert not dialog.command_controller.select_group("Saved Versions")
        assert not dialog.command_controller.select_group("Resize Images")
        dialog.results = [{"state": "verified", "output": str(tmp_path / "version.png")}]
        dialog._show_results(dialog.results)
        child = dialog._resize_dialog
        assert child.command_controller.bar._group == "Saved Versions"
        assert child.ingest_button.text() == "Add 1 Verified Result Through Ingest…"
        assert child.undo_button.text() == "Undo 1 Verified Version"
        assert "1 verified" in child.saved_versions_summary.text()
    finally:
        dialog.close(); jobs.shutdown()


def test_resolution_saved_versions_stays_separate_and_busy_locks_ribbon_sources(app, tmp_path):
    from core.background_jobs import BackgroundJobManager
    from qt_app.resolution_dialog import ResolutionDialog
    jobs = BackgroundJobManager()
    dialog = ResolutionDialog(jobs, settings_file=tmp_path / "policy.json", purpose="resize")
    try:
        dialog._show_results([{"state": "verified", "output": str(tmp_path / "version.png")}])
        assert dialog.tabs.currentIndex() == 4
        assert dialog.saved_versions_text.parentWidget() is dialog.saved_preview_host
        result_text = dialog.saved_versions_text.toPlainText()
        dialog._show_records([])
        assert dialog.saved_versions_text.toPlainText() == result_text
        assert dialog.preview_text is not dialog.saved_versions_text
        assert dialog.execute_button.parentWidget() is not dialog.saved_preview_host
        dialog._task = object()
        dialog._update_actions()
        assert dialog.cancel_button.isEnabled()
        assert not dialog.model_browse.isEnabled()
        assert not dialog.command_controller.bar.tabs.isEnabled()
        dialog._task = None
        dialog._update_actions()
        assert not dialog.cancel_button.isEnabled()
        assert dialog.model_browse.isEnabled()
    finally:
        dialog.close(); jobs.shutdown()


def test_settings_ai_model_and_verified_history_remain_available_without_image_scope(app, tmp_path, monkeypatch):
    from core.background_jobs import BackgroundJobManager
    import qt_app.resolution_dialog as module
    jobs = BackgroundJobManager()
    dialog = module.ResolutionDialog(jobs, settings_file=tmp_path / "policy.json")
    saved = []
    monkeypatch.setattr(module, "save_resolution_settings", lambda value, *a, **kw: saved.append(value))
    try:
        dialog.command_controller.select_group("Automatic Resizing")
        dialog.automatic_method.setCurrentIndex(dialog.automatic_method.findData("esrgan"))
        assert not dialog.model_control.isHidden()
        assert "resolution.history" in {command.key for command in dialog.command_controller.commands}
        assert dialog.model_browse.parentWidget() is dialog.model_control
        assert dialog.model_file.parentWidget() is dialog.model_file_details
        assert dialog.model_file_details.isHidden()
        assert dialog.model_manage.parentWidget() is dialog.model_control
        assert dialog.model_check.parentWidget() is dialog.model_control
        model_path = str(tmp_path / "synthetic-model.safetensors")
        dialog.model_path.setText(model_path)
        assert dialog.model_identity.text() == "synthetic-model.safetensors"
        assert dialog.model_identity.toolTip() == model_path
        assert "Preview checks" in dialog.model_status.text()
        dialog.model_file_toggle.click()
        assert not dialog.model_file_details.isHidden()
        dialog.model_file_toggle.click()
        assert dialog.model_file_details.isHidden()
        assert dialog.model_path.text() == model_path
        dialog.automatic_upscale.setChecked(True)
        dialog.upscale_output_root.setText(str(tmp_path / "versions"))
        dialog.save_policy()
        assert not saved
        assert "verified manual" in dialog.status.text()
        spec = {"path": model_path, "identity": "synthetic-verified-model"}
        dialog._show_results([{"state": "verified", "plan": {"model_spec": spec}}])
        dialog._resize_dialog.close()
        dialog.save_policy()
        assert saved[0]["automatic_ai_model_spec"] == spec
        assert saved[0]["automatic_upscale"] is True
        assert saved[0]["automatic_downscale"] is False
        assert dialog.command_controller.bar._group == "Automatic Resizing"
    finally:
        dialog.close(); jobs.shutdown()
