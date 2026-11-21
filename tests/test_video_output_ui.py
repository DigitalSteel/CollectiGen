"""Final video-size controls use the same bounded request as the native service."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from core.video_generation_draft import load_video_draft
from core.video_output_goal import validate_video_output_goal
from qt_app.video_generation_dialog import VideoGenerationDialog


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


class Jobs:
    def get(self, _job_id):
        return None


class Registry:
    def snapshot(self):
        return {"resources": {}}, "synthetic"


def dialog(tmp_path):
    value = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path)
    value._run = lambda label, operation, completed, **kwargs: completed(operation())
    value._models.update(transformer="sha256:" + "a" * 64,
                         text_encoder="sha256:" + "b" * 64,
                         vae="sha256:" + "c" * 64)
    value.positive.setPlainText("A quiet synthetic scene")
    return value


def test_faithful_final_goal_review_request_and_reopen(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.video_final_width.setValue(1920)
    value.video_final_height.setValue(1080)
    value.preview_video_output_plan()
    assert "center black-pad" in value.video_output_summary.text()
    assert "does not invent detail" in value.video_output_summary.text()
    stage = value._final_stage_review(value._video_output_goal())
    assert stage["source"] == [1280, 704] and stage["final"] == [1920, 1080]
    assert stage["fitted"] == [1920, 1056] and stage["pad_top"] == 12
    request = value._typed_request(require_runtime=False)
    assert validate_video_output_goal(request) == request.extra_fields["output_goal"]
    assert request.expected_output_bytes == 256 * 1024**2
    assert request.storage_budget_bytes == 512 * 1024**2
    target = tmp_path / "final-goal.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    value.save_draft()
    reopened = dialog(tmp_path)
    reopened._restore_draft(load_video_draft(target))
    assert reopened._loaded_future is None
    assert reopened.video_output_cap_mib.value() == 256
    assert reopened.video_reserve_mib.value() == 512
    assert reopened._draft_request().to_dict() == request.to_dict()
    value.deleteLater(); reopened.deleteLater()


def test_equal_final_goal_is_retained_without_extra_stage(app, tmp_path):
    value = dialog(tmp_path)
    value.video_final_width.setValue(1280)
    value.video_final_height.setValue(704)
    request = value._typed_request(require_runtime=False)
    assert request.extra_fields["output_goal"] == {
        "final_width": 1280, "final_height": 704, "detail_preference": "faithful"}
    assert validate_video_output_goal(request) is None
    assert request.expected_output_bytes is None and request.storage_budget_bytes is None
    assert "no final stage runs" in value.video_output_summary.text()
    value.deleteLater()


def test_unsupported_final_method_and_unfunded_reserve_block_request(app, tmp_path):
    value = dialog(tmp_path)
    value.video_final_width.setValue(1920); value.video_final_height.setValue(1080)
    value.video_detail_preference.setCurrentIndex(value.video_detail_preference.findData("generative"))
    with pytest.raises(ValueError, match="Only faithful"):
        value._typed_request(require_runtime=False)
    value.video_detail_preference.setCurrentIndex(value.video_detail_preference.findData("faithful"))
    value.video_output_cap_mib.setValue(200); value.video_reserve_mib.setValue(300)
    with pytest.raises(ValueError, match="at least twice"):
        value._typed_request(require_runtime=False)
    value.video_reserve_mib.setValue(400)
    assert value._typed_request(require_runtime=False).expected_output_bytes == 200 * 1024**2
    value.video_final_width.setValue(4096); value.video_final_height.setValue(4096)
    with pytest.raises(ValueError, match="8,294,400"):
        value._typed_request(require_runtime=False)
    value.deleteLater()


def test_non_mib_loaded_budget_is_exact_inspect_save_only(app, tmp_path):
    value = dialog(tmp_path)
    value.video_final_width.setValue(1920); value.video_final_height.setValue(1080)
    base = value._typed_request(require_runtime=False)
    unusual = replace(base, expected_output_bytes=123_456_789,
                      storage_budget_bytes=512 * 1024**2)
    value._restore_draft(unusual)
    assert value._loaded_future is unusual
    assert value._draft_request().to_dict() == unusual.to_dict()
    assert not value.scroll.isEnabled()
    value.deleteLater()


def test_equal_goal_with_existing_caps_remains_exact_inspect_save_only(app, tmp_path):
    value = dialog(tmp_path)
    value.video_final_width.setValue(1280); value.video_final_height.setValue(704)
    base = value._typed_request(require_runtime=False)
    unusual = replace(base, expected_output_bytes=128 * 1024**2,
                      storage_budget_bytes=512 * 1024**2)
    value._restore_draft(unusual)
    assert value._loaded_future is unusual
    assert value._draft_request().to_dict() == unusual.to_dict()
    value.deleteLater()
