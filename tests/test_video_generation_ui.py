"""Synthetic video workspace decisions; no Comfy runtime or user media."""
from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QGraphicsBlurEffect, QWidget

from core.video_generation import ImageSourceReference, Rational, VideoGenerationRequest
from core.video_generation_draft import VideoAuthoringDraft, load_video_draft
from core.comfy_video_resources import QUALIFIED_MODELS
from qt_app.video_generation_dialog import VideoGenerationDialog


A, B, C = (sha256 for _slot, sha256 in QUALIFIED_MODELS)


def _immediate_observed(value):
    def run(label, operation, completed, **kwargs):
        task = SimpleNamespace(job_id="synthetic-step")
        value._task = task
        value._task_label = label
        value._task_cancelable = kwargs.get("cancelable", True)
        try:
            result = operation()
        except Exception as exc:
            value._failed_task(task, str(exc))
        else:
            value._finished_task(task, completed, result)
    value._run = run


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


class Registry:
    def snapshot(self):
        records = {}
        for role, sha, name in (("unet", A, "wan.safetensors"),
                                ("text_encoder", B, "umt5.safetensors"),
                                ("vae", C, "vae.safetensors")):
            records["sha256:" + sha] = {"declarations": [{"role": role,
                "family": "Wan2.2"}],
                "locations": [{"path": str(Path("D:/synthetic") / name)}]}
        return {"resources": records}, "snapshot"


class Jobs:
    def __init__(self):
        self.jobs = {}
        self.listeners = {}

    def get(self, job_id):
        return self.jobs.get(job_id)

    def cancel(self, job_id):
        self.cancelled = job_id

    def observe(self, job_id, listener):
        self.listeners[job_id] = listener
        return "observer"


def dialog(tmp_path):
    value = VideoGenerationDialog(Jobs(), Registry(), None, tmp_path)
    value._run = lambda label, operation, completed, resource="io", **kwargs: completed(operation())
    value._models.update(transformer="sha256:" + A,
                         text_encoder="sha256:" + B, vae="sha256:" + C)
    value._refresh_model_displays()
    value._clean_draft_snapshot = value._draft_display_snapshot()
    return value


def _video_action_captures(qt_test_scope, value, branch):
    root = os.environ.get("COLLECTIGEN_VIDEO_ACTION_CAPTURE_DIR")
    if not root:
        return lambda _name: None, lambda: None
    import qt_visual_test as visual
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.theme import apply_theme
    from tools.test_evidence import build_test_evidence, claim_output_directory
    from version import VERSION

    if os.name == "nt":
        font_root = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for name in ("segoeui.ttf", "segoeuib.ttf"):
            assert QFontDatabase.addApplicationFont(str(font_root / name)) >= 0
        qt_test_scope.app.setFont(QFont("Segoe UI", 10))
    apply_theme(qt_test_scope.app, "dark", False)
    output = claim_output_directory(Path(root) / branch)
    visual.OUTPUT = output
    reports = []

    def capture(name):
        reports.append(visual.capture(qt_test_scope.app, value, name, 980, 820))

    def finish():
        assert all(not report["issues"] for report in reports)
        (output / "report.json").write_text(json.dumps({
            "route": f"Video action presentation > {branch}", "theme": "dark",
            "captures": reports,
            "provenance": build_test_evidence(Path(__file__).resolve().parents[1],
                                               VERSION, Path(__file__)),
        }, indent=2), encoding="utf-8")

    return capture, finish


def test_video_actions_lead_with_current_step_and_disclose_same_buttons(
    tmp_path, qt_test_scope,
):
    value = qt_test_scope.show(dialog(tmp_path))
    capture, finish_captures = _video_action_captures(qt_test_scope, value, "stages")
    draft_before = value._draft_display_snapshot()
    assert value.preview_setup_button.isVisible()
    assert value.close_button.isVisible()
    assert value.more_actions_button.isVisible()
    assert value.start_button.isHidden()
    assert value.submit_button.isHidden()
    assert value.recover_button.isHidden()
    assert value.preview_video_button.isHidden()
    assert value.save_button.isHidden()
    capture("01_default_next_action")

    value.positive.setPlainText("A synthetic unfinished video idea")
    assert value.save_button.isVisible() and value.save_button.isEnabled()
    assert value.preview_setup_button.isVisible()
    value.positive.clear()
    assert value.save_button.isHidden()

    value.more_actions_button.setFocus()
    QTest.keyClick(value.more_actions_button, Qt.Key_Space)
    assert value.more_actions_button.isChecked()
    assert value.start_button.isVisible() and not value.start_button.isEnabled()
    assert value.recover_button.isVisible() and not value.recover_button.isEnabled()
    assert value._task is None and value._draft_display_snapshot() == draft_before
    capture("02_expanded_expert_actions")
    QTest.keyClick(value.more_actions_button, Qt.Key_Space)
    assert not value.more_actions_button.isChecked()
    assert value.start_button.isHidden()
    assert value._draft_display_snapshot() == draft_before

    value._runtime_preview = SimpleNamespace(config=SimpleNamespace(protected_loader=False))
    value._update_actions()
    assert value.start_button.isVisible() and value.start_button.isEnabled()
    assert value.preview_setup_button.isHidden()
    capture("03_runtime_ready")

    value._runtime_receipt = SimpleNamespace()
    value._update_actions()
    assert value.prepare_button.isVisible() and value.prepare_button.isEnabled()
    assert value.stop_button.isVisible() and value.stop_button.isEnabled()
    assert value.start_button.isHidden()
    capture("04_runtime_owned")

    value._prepared = {"graph_plan": {"requires_review": True}}
    value._update_actions()
    assert value.submit_button.isVisible() and not value.submit_button.isEnabled()
    assert value.review_loss.isVisible()
    capture("05_prepared_needs_acknowledgment")
    value.review_loss.setChecked(True)
    assert value.submit_button.isVisible() and value.submit_button.isEnabled()

    value._job_id = "synthetic-job"
    value._job_adapter = object()
    value.jobs.jobs[value._job_id] = SimpleNamespace(state="running")
    value._update_actions()
    assert value.cancel_job_button.isVisible() and value.cancel_job_button.isEnabled()
    assert value.stop_button.isHidden() and not value.stop_button.isEnabled()
    capture("06_active_job_cancel")
    value.jobs.jobs[value._job_id].state = "failed"
    value._update_actions()
    assert value.recover_button.isVisible() and value.recover_button.isEnabled()
    assert value.stop_button.isVisible()
    capture("07_failed_job_recovery")

    value._job_id = ""
    value._verified_receipt = SimpleNamespace()
    value._update_actions()
    assert all(button.isVisible() for button in (
        value.preview_video_button, value.finish_video_button, value.ingest_button,
    ))
    assert value.submit_button.isHidden()
    assert value._draft_display_snapshot() == draft_before
    capture("08_verified_result")
    finish_captures()


def test_video_uncertain_busy_and_future_holds_keep_safe_actions_visible(
    tmp_path, qt_test_scope,
):
    value = qt_test_scope.show(dialog(tmp_path))
    capture, finish_captures = _video_action_captures(qt_test_scope, value, "holds")
    value._runtime_start_uncertain = True
    value._update_actions()
    assert value.stop_button.isVisible() and value.stop_button.isEnabled()
    assert value.preview_setup_button.isHidden()
    capture("01_uncertain_start_stop")

    value._runtime_start_uncertain = False
    value._task = object()
    value._task_cancelable = True
    value._update_actions()
    assert value.cancel_step_button.isVisible() and value.cancel_step_button.isEnabled()
    capture("02_cancelable_step")
    value._task_cancelable = False
    value._update_actions()
    assert value.cancel_step_button.isHidden()
    assert value.close_button.isVisible()
    capture("03_noncancelable_step")

    value._task = None
    value._runtime_storage_locator = tmp_path / "synthetic-runtime-owner.json"
    value._update_actions()
    assert value.setup_jump_button.text() == "Review Model Recovery…"
    assert value.preview_setup_button.isHidden()
    QTest.mouseClick(value.setup_jump_button, Qt.LeftButton)
    assert value.recover_storage_button.hasFocus()
    capture("04_retained_model_recovery")

    value._runtime_storage_locator = None
    value._loaded_future = object()
    value._update_actions()
    assert value.preview_setup_button.isHidden() and not value.preview_setup_button.isEnabled()
    assert value.more_actions_button.isVisible() and value.close_button.isVisible()
    capture("05_future_request_hold")
    finish_captures()


def test_video_draft_defaults_and_explicit_prompt_mapping(app, tmp_path):
    value = dialog(tmp_path)
    assert value.task_choice.currentData() == "t2v"
    assert (value.frame_width.value(), value.frame_height.value(), value.frames.value(), value.fps.value()) == (1280, 704, 49, 24)
    assert not value.source_button.isVisible()
    value.positive.setPlainText("A paper boat")
    value.motion.setText("slow drift")
    request = value._typed_request(require_runtime=False)
    assert isinstance(request, VideoGenerationRequest)
    assert request.positive_prompt == "A paper boat" and request.motion == "slow drift"
    value.append_intent.setChecked(True)
    mapped = value._typed_request(require_runtime=False)
    assert mapped.positive_prompt == "A paper boat\nslow drift" and mapped.motion == ""
    value.task_choice.setCurrentIndex(1)
    assert value.request_form.isRowVisible(value._source_still_row)
    assert value.request_form.isRowVisible(value._source_review_row)
    with pytest.raises(ValueError, match="source image"):
        value._typed_request(require_runtime=False)
    value.deleteLater()


def test_video_request_keeps_expert_settings_reachable_without_default_overflow(
    qt_test_scope, tmp_path,
):
    app = qt_test_scope.app
    value = qt_test_scope.show(dialog(tmp_path))
    capture, finish_captures = _video_action_captures(qt_test_scope, value, "request_layout")
    value.resize(980, 820)
    app.processEvents()
    assert value.scroll.horizontalScrollBar().maximum() == 0
    assert not value.request_details_button.isChecked()
    assert not value.output_details_button.isChecked()
    assert not value.negative.isVisible()
    assert not value.video_final_width.isVisible()
    assert not value.request_form.isRowVisible(value._source_still_row)
    assert not value.request_form.isRowVisible(value._source_review_row)
    assert not value.request_form.isRowVisible(value._loaded_draft_row)
    assert "49 frames at 24 fps" in value.request_summary.text()
    assert all(label.isReadOnly() and label.text().startswith("sha256:")
               for label in value.model_labels.values())
    assert not value.model_exact_button.isChecked()
    assert [value.model_names[role].text() for role in value._models] == [
        "wan.safetensors", "umt5.safetensors", "vae.safetensors",
    ]
    capture("01_default_video_request")

    value.request_details_button.click()
    value.output_details_button.click()
    value.positive.setPlainText("A paper boat")
    value.seed.setText("42")
    value.negative.setPlainText("storm")
    value.video_final_width.setValue(1920)
    value.video_final_height.setValue(1080)
    capture("02_expert_video_request")
    value.request_details_button.click()
    value.output_details_button.click()
    app.processEvents()
    assert value.scroll.horizontalScrollBar().maximum() == 0
    assert "seed 42" in value.request_summary.text()
    assert "1920" in value.video_output_overview.text()
    request = value._typed_request(require_runtime=False)
    assert request.seed == 42 and request.negative_prompt == "storm"
    value.scroll.verticalScrollBar().setValue(value.scroll.verticalScrollBar().maximum())
    app.processEvents()
    capture("03_registered_components_and_recovery")
    value.setup_jump_button.click()
    app.processEvents()
    assert value.runtime_settings_button.isChecked()
    assert value.source_root.hasFocus()
    assert value.scroll.horizontalScrollBar().maximum() == 0
    capture("04_local_setup_from_visible_jump")
    value.runtime_settings_button.click()

    value.seed.setText("invalid")
    with pytest.raises(ValueError, match="seed"):
        value._typed_request(require_runtime=False)
    assert value.request_details_button.isChecked()
    assert value.seed.hasFocus()
    finish_captures()
    value._clean_draft_snapshot = value._draft_display_snapshot()


def test_video_model_names_keep_exact_ids_available_across_draft_restore(
    qt_test_scope, tmp_path,
):
    value = qt_test_scope.show(dialog(tmp_path), size=(980, 820))
    value.section_bar.setCurrentIndex(1)
    snapshot, revision = value.registry.snapshot()
    snapshot["resources"]["sha256:" + A]["user"] = {
        "display_name": "Blue Aurora",
    }
    value.registry = SimpleNamespace(snapshot=lambda: (snapshot, revision))
    value._refresh_model_displays()
    assert value.model_names["transformer"].text() == "Blue Aurora"
    assert value.model_names["transformer"].textFormat() == Qt.PlainText
    assert not value.model_labels["transformer"].isVisible()
    value.model_exact_button.click()
    assert value.model_labels["transformer"].isVisible()
    assert value.model_labels["transformer"].text() == "sha256:" + A
    assert value.scroll.horizontalScrollBar().maximum() == 0
    value.model_exact_button.click()
    value.model_exact_button.setFocus()
    QTest.keyClick(value.model_exact_button, Qt.Key_Space)
    assert value.model_exact_button.isChecked() and value.model_labels["vae"].isVisible()
    QTest.keyClick(value.model_exact_button, Qt.Key_Space)
    assert not value.model_exact_button.isChecked()
    snapshot["resources"]["sha256:" + A]["user"]["display_name"] = "Blue Aurora " * 12
    value._refresh_model_displays()
    qt_test_scope.app.processEvents()
    assert value.scroll.horizontalScrollBar().maximum() == 0
    snapshot["resources"]["sha256:" + A]["user"]["display_name"] = "Blue Aurora"
    value._refresh_model_displays()

    saved = VideoGenerationRequest(
        task="t2v", model_resource_id="sha256:" + A,
        positive_prompt="A synthetic paper boat", negative_prompt="", goal="",
        motion="", camera="", width=512, height=288,
        frame_count=17, fps=Rational(12, 1), seed=41,
        resources=("sha256:" + B, "sha256:" + C),
    )
    value._restore_draft(saved)
    assert value.model_names["transformer"].text() == "Blue Aurora"
    assert value.model_names["text_encoder"].text() == "umt5.safetensors"
    assert value.model_labels["vae"].text() == "sha256:" + C
    value._model_locations["text_encoder"] = ("sha256:" + B, str(tmp_path / "unregistered-name.safetensors"))
    value._refresh_model_displays()
    assert value.model_names["text_encoder"].text() == "umt5.safetensors"
    value._restore_draft(replace(saved, resources=()))
    assert value.model_names["text_encoder"].text() == "None selected"
    assert value.model_labels["vae"].text() == "None selected"
    value.registry = SimpleNamespace(snapshot=lambda: ({"resources": {}}, "missing"))
    value._refresh_model_displays()
    assert value.model_names["transformer"].text() == "Saved model name unavailable in Models"
    assert value.model_labels["transformer"].text() == "sha256:" + A
    from core.model_resource_registry import ResourceRecoveryRequired
    value.registry = SimpleNamespace(snapshot=lambda: (_ for _ in ()).throw(
        ResourceRecoveryRequired("Synthetic registry recovery is pending")))
    value._refresh_model_displays()
    assert value.model_names["transformer"].text() == "Saved model name unavailable in Models"
    assert value.model_labels["transformer"].text() == "sha256:" + A
    value.close()


def test_video_named_sections_preserve_request_and_separate_setup(app, tmp_path):
    value = dialog(tmp_path)
    value.show(); app.processEvents()
    assert value.section_bar.tabText(0) == "Request and Output"
    assert value.positive.isVisible() and value.video_output_overview.isVisible()
    assert not value.model_buttons["transformer"].isVisible()
    assert not value.runtime_summary.isVisible()
    value.positive.setPlainText("A synthetic rainy street")
    value.section_bar.setCurrentIndex(1)
    assert value.model_buttons["transformer"].isVisible()
    assert not value.positive.isVisible() and not value.runtime_summary.isVisible()
    value.section_bar.setCurrentIndex(2)
    assert value.runtime_summary.isVisible() and not value.model_buttons["transformer"].isVisible()
    value.source_root.setText(str(tmp_path / "existing-comfy"))
    value.section_bar.setCurrentIndex(0)
    assert value.positive.toPlainText() == "A synthetic rainy street"
    assert value.source_root.text() == str(tmp_path / "existing-comfy")
    value.seed.setText("invalid")
    value.section_bar.setCurrentIndex(2)
    with pytest.raises(ValueError, match="seed"):
        value._typed_request(require_runtime=False)
    assert value.section_bar.currentIndex() == 0
    assert value.request_details_button.isChecked() and value.seed.hasFocus()
    value.hide(); value.deleteLater()


def test_memory_guidance_and_confirmed_native_oom_are_not_fit_or_retry_claims(app, tmp_path):
    value = dialog(tmp_path)
    observed = {"status": "measured", "available_vram_gib": 8.25,
                "observed_at": "2026-09-17T14:05:06+00:00"}
    message = value._memory_guidance(observed)
    assert "8.2 GiB" in message
    assert "2026-09-17 14:05:06 UTC" in message
    assert "peak requirement is unknown" in message
    assert "fit is not proven" in message
    assert "unavailable" in value._memory_guidance({"status": "unknown"})

    failed = {"state": "failed", "failure_class": "out_of_memory"}
    guidance = value._receipt_status(failed)
    assert "Native history reported memory exhaustion" in guidance
    assert "fewer 4n+1 frames" in guidance
    assert "qualified 49-frame limit" in guidance
    assert "No automatic retry or settings change" in guidance
    unknown = value._receipt_status({"state": "outcome_unknown",
                                     "failure_class": "out_of_memory"})
    assert "Recover this exact native job" in unknown
    assert "memory exhaustion" not in unknown
    zero = value._receipt_status({"state": "failed", "failure_class": "insufficient_vram"})
    assert "blocked before native submission" in zero
    value.deleteLater()


def test_video_memory_observation_clears_on_draft_runtime_model_and_late_job(
        app, tmp_path):
    value = dialog(tmp_path)
    observation = {"status": "measured", "available_vram_gib": 7.5,
                   "observed_at": "2026-09-17T14:05:06+00:00"}
    shown = value._memory_guidance(observation)

    value.memory_status.setText(shown)
    value.positive.setPlainText("new synthetic prompt")
    assert "unknown" in value.memory_status.text()
    assert "7.5 GiB" not in value.memory_status.text()

    value.memory_status.setText(shown)
    value._models["vae"] = "sha256:" + "e" * 64
    value._invalidate()
    assert "7.5 GiB" not in value.memory_status.text()

    value.memory_status.setText(shown)
    value.source_root.setText(str(tmp_path / "different-comfy"))
    assert "7.5 GiB" not in value.memory_status.text()

    value.memory_status.setText(shown)
    draft = value._typed_request(require_runtime=False)
    value._restore_draft(draft)
    assert "7.5 GiB" not in value.memory_status.text()

    value._job_id = "synthetic-job"
    value._job_memory_context_revision = value._memory_context_revision
    value.memory_status.setText(shown)
    value.seed.setText("9")
    value._job_terminal({"id": "synthetic-job", "result": {
        "state": "failed", "memory_at_execution": observation}, "error": ""})
    assert "7.5 GiB" not in value.memory_status.text()
    value.deleteLater()


def test_late_prepare_cannot_restore_memory_observation_for_changed_draft(
        app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module

    value = dialog(tmp_path)
    value.positive.setPlainText("synthetic first request")
    value._runtime_receipt = SimpleNamespace(preview=SimpleNamespace(model_bindings={
        role: {"resource_id": resource_id} for role, resource_id in value._models.items()}))
    monkeypatch.setattr(module, "verify_runtime", lambda _receipt: None)
    adapter = SimpleNamespace(
        bind_request_versions=lambda request: request,
        prepare=lambda _request, **_kwargs: {"graph_plan": {}},
        prepared_memory_observation={"status": "measured",
            "available_vram_gib": 7.5,
            "observed_at": "2026-09-17T14:05:06+00:00"})
    value._make_adapter = lambda: adapter
    pending = {}
    value._run = lambda _label, operation, completed, **_kwargs: pending.update(
        operation=operation, completed=completed)
    value.prepare_video()
    assert pending, value.status.text()
    value.frames.setValue(45)
    pending["completed"](pending["operation"]())
    assert value._prepared is None
    assert "7.5 GiB" not in value.memory_status.text()
    assert "changed during preparation" in value.status.text()
    value.deleteLater()


def test_qualified_native_bounds_and_larger_neutral_draft_preserved(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("A bounded synthetic scene")
    assert value.frame_width.maximum() == value.frame_height.maximum() == 1280
    assert value.frames.maximum() == 49
    value.frame_height.setValue(736)
    with pytest.raises(ValueError, match="qualified native recipe"):
        value._typed_request(require_runtime=False)
    value.frame_height.setValue(704)
    base = value._typed_request(require_runtime=False)
    larger = replace(base, width=1312, frame_count=53)
    value._restore_draft(larger)
    assert value.frame_width.value() == 1312 and value.frames.value() == 53
    assert value._loaded_future is larger
    assert value._draft_request().to_dict() == larger.to_dict()
    with pytest.raises(ValueError, match="cannot execute"):
        value._typed_request(require_runtime=False)
    value.new_draft()
    assert value.frame_width.maximum() == 1280 and value.frames.maximum() == 49
    value.deleteLater()


def test_exact_png_source_and_state_change_block_provider(app, tmp_path, monkeypatch):
    from core.annotation import GenerationRecord
    from core.image_record import ImageRecord
    from qt_app import gallery
    monkeypatch.setattr(gallery, "_content_safety_policy", None)
    value = dialog(tmp_path)
    source = tmp_path / "source.png"
    image = QImage(64, 64, QImage.Format_RGB32)
    image.fill(0x778899)
    assert image.save(str(source))
    record = ImageRecord(source, auto_load=False)
    record.loaded = True
    record.annotation.generation_records = [GenerationRecord(
        raw={"original": "synthetic payload"}, positive_prompt="source prompt")]
    record.annotation.standard_metadata = {"synthetic": "retained"}
    record.modified = True
    assert record.save_sidecar()
    value.task_choice.setCurrentIndex(1)
    value.attach_source(source)
    assert value._source_ref is not None
    assert isinstance(value.source_preview.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    value.source_preview.reveal_temporarily()
    assert value.source_preview.viewer.image_label.graphicsEffect() is None
    value.prepare_for_privacy_capture()
    assert isinstance(value.source_preview.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert value._source_provider(value._source_ref) == source.read_bytes()
    lineage = value._source_state_provider(value._source_ref)
    assert lineage["source_state_sha256"] == value._source_ref.source_state_sha256
    assert lineage["generation_records"][0]["raw"] == {"original": "synthetic payload"}
    assert lineage["standard_metadata"] == {"synthetic": "retained"}
    sidecar = source.with_suffix(".tags.json")
    sidecar.write_text(sidecar.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        value._source_state_provider(value._source_ref)
    value.attach_source(source)
    source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="source image changed"):
        value._source_provider(value._source_ref)
    value.deleteLater()


def test_protected_native_crop_preview_tracks_canvas_and_original_is_unchanged(app, tmp_path, monkeypatch):
    from PIL import Image
    from qt_app import gallery
    from core.comfy_video_adapter import expected_resize_transform
    monkeypatch.setattr(gallery, "_content_safety_policy", None)
    value = dialog(tmp_path)
    value.positive.setPlainText("Move the synthetic green center")
    path = tmp_path / "bands.png"
    image = Image.new("RGB", (64, 32), "green")
    for x in range(16):
        for y in range(32):
            image.putpixel((x, y), (255, 0, 0))
            image.putpixel((63 - x, y), (0, 0, 255))
    image.save(path)
    original = path.read_bytes()
    value.task_choice.setCurrentIndex(1)
    value.frame_width.setValue(64); value.frame_height.setValue(64)
    value.attach_source(path)
    assert value._native_crop_rect(64, 32, 64, 64) == (16, 0, 32, 32)
    assert "crop (16, 0) to 32 × 32" in value.native_source_label.text()
    assert isinstance(value.source_preview.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert isinstance(value.native_source_preview.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    center = value.native_source_preview.viewer._source.toImage().pixelColor(0, 0)
    assert center.green() > center.red() and center.green() > center.blue()
    request = value._typed_request(require_runtime=False)
    assert request.source_image.transform_sha256 == expected_resize_transform(
        value._source_ref.sha256, 64, 32, 64, 64)
    value.frame_width.setValue(128); value.frame_height.setValue(64)
    assert value._native_crop_rect(64, 32, 128, 64) == (0, 0, 64, 32)
    assert "crop (0, 0) to 64 × 32" in value.native_source_label.text()
    value.native_source_preview.reveal_temporarily()
    value.prepare_for_privacy_capture()
    assert isinstance(value.native_source_preview.viewer.image_label.graphicsEffect(), QGraphicsBlurEffect)
    assert path.read_bytes() == original
    value.deleteLater()


def test_preview_setup_captures_roles_and_never_starts_runtime(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.source_root.setText(str(tmp_path / "source"))
    value.python_executable.setText(str(tmp_path / "runtime" / "python.exe"))
    value.python_runtime_root.setText(str(tmp_path / "runtime"))
    value.workspace_root.setText(str(tmp_path / "owned"))
    seen = []
    def fake_preview(config, **kwargs):
        seen.append((config, kwargs))
        return SimpleNamespace(config=config, model_manifest={"transformer": {"path": "synthetic",
            "sha256": A}})
    monkeypatch.setattr(module, "preview_runtime", fake_preview)
    value.preview_setup()
    assert seen[0][0].transformer.sha256 == A
    assert seen[0][0].text_encoder.sha256 == B
    assert seen[0][0].vae.sha256 == C
    value._update_actions()
    assert value.runtime_technical_button.isChecked()
    assert "passed Preview Setup" in value.runtime_summary.text()
    assert value.start_button.isEnabled()
    assert not (tmp_path / "owned").exists()
    value.deleteLater()


def choose_extra_copy(value, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    import qt_app.model_selector_dialog as selectors
    snapshot, token = value.registry.snapshot()
    path = str(tmp_path / "chosen-copy.safetensors")
    snapshot["resources"]["sha256:" + A]["locations"].append({"path": path})
    value.registry = SimpleNamespace(snapshot=lambda: (snapshot, token))
    selector = SimpleNamespace(selected_resource_id="sha256:" + A, selected_path=path,
        exec=lambda: QDialog.Accepted)
    monkeypatch.setattr(selectors, "ModelSelectorDialog", lambda *args, **kwargs: selector)
    value.choose_model("transformer")
    return snapshot, path


def test_video_model_picker_keeps_other_roles_and_current_choice_on_cancel(
    app, tmp_path, monkeypatch,
):
    from PySide6.QtWidgets import QDialog
    import qt_app.model_selector_dialog as selectors

    value = dialog(tmp_path)
    opened = []

    def selector(*_args, **kwargs):
        opened.append(kwargs)
        return SimpleNamespace(exec=lambda: QDialog.Rejected,
                               selected_resource_id="", selected_path="")

    monkeypatch.setattr(selectors, "ModelSelectorDialog", selector)
    original = dict(value._models)
    value.choose_model("vae")
    request = opened[-1]
    assert request["role"] == "vae"
    assert request["task_focused"] is True
    assert request["current_choice_label"] == "VAE: vae.safetensors"
    assert request["required_roles"] == ("unet", "text_encoder", "vae")
    assert request["selected_resources"] == (
        {"resource_id": "sha256:" + A, "role": "unet", "family": "Wan2.2"},
        {"resource_id": "sha256:" + B, "role": "text_encoder", "family": "Wan2.2"},
    )
    assert value._models == original

    value._model_roles["transformer"] = "checkpoint"
    value.choose_model("transformer")
    request = opened[-1]
    assert request["role"] == ""
    assert request["required_roles"] == ("text_encoder", "vae")
    assert {role for _identity, role, _family in request["allowed_declarations"]} == {
        "unet", "checkpoint"}
    assert {item["role"] for item in request["selected_resources"]} == {"text_encoder", "vae"}
    assert value._models == original
    value.deleteLater()


def test_video_preview_rejects_saved_wrong_recipe_model_before_runtime_work(app, tmp_path):
    value = dialog(tmp_path)
    snapshot, revision = value.registry.snapshot()
    other_id = "sha256:" + "f" * 64
    snapshot["resources"][other_id] = {
        "declarations": [{"role": "vae", "family": "Wan2.2"}],
        "locations": [{"path": str(tmp_path / "other-wan-vae.safetensors")}],
    }
    value.registry = SimpleNamespace(snapshot=lambda: (snapshot, revision))
    value._models["vae"] = other_id
    value._refresh_model_displays()
    assert "not usable by this Wan recipe" in value.model_names["vae"].text()
    with pytest.raises(ValueError, match="exact qualified Wan2.2 TI2V-5B vae"):
        value._model_config(value._runtime_setup_fields())
    snapshot["resources"]["sha256:" + C]["declarations"] = [
        {"role": "vae", "family": "Wan2.2"},
        {"role": "vae", "family": "wan_2_2"},
    ]
    value._models["vae"] = "sha256:" + C
    with pytest.raises(ValueError, match="exact qualified Wan2.2 TI2V-5B vae"):
        value._model_config(value._runtime_setup_fields())
    snapshot["resources"]["sha256:" + C]["declarations"] = [
        {"role": "vae", "family": "SDXL"},
    ]
    value._refresh_model_displays()
    assert "not usable by this Wan recipe" in value.model_names["vae"].text()
    with pytest.raises(ValueError, match="exact qualified Wan2.2 TI2V-5B vae"):
        value._model_config(value._runtime_setup_fields())
    value.deleteLater()


def test_video_setup_retains_verified_selector_copy_in_frozen_fields(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    _, path = choose_extra_copy(value, tmp_path, monkeypatch)
    pending = []
    value._run = lambda label, operation, completed, **kwargs: pending.append(operation)
    monkeypatch.setattr(module, "preview_runtime", lambda config, **kwargs: config)
    value.preview_setup()
    # A later UI choice cannot redirect the already admitted preview operation.
    value._model_locations["transformer"] = ("sha256:" + A, str(tmp_path / "later-copy"))
    config = pending[0]()
    assert str(config.transformer.path) == path
    assert config.transformer.sha256 == A
    assert not Path(path).exists()
    value.deleteLater()


def test_video_setup_does_not_fall_back_after_selected_location_changes(app, tmp_path, monkeypatch):
    value = dialog(tmp_path)
    snapshot, _ = choose_extra_copy(value, tmp_path, monkeypatch)
    snapshot["resources"]["sha256:" + A]["locations"].pop()
    with pytest.raises(ValueError, match="selected transformer location changed"):
        value.preview_setup()
    value.deleteLater()


def test_reopened_video_draft_requires_fresh_choice_for_ambiguous_locations(app, tmp_path, monkeypatch):
    value = dialog(tmp_path)
    choose_extra_copy(value, tmp_path, monkeypatch)
    value.positive.setPlainText("synthetic clip")
    value._restore_draft(value._typed_request(require_runtime=False))
    assert not value._model_locations
    with pytest.raises(ValueError, match="location is missing or ambiguous"):
        value.preview_setup()
    value.deleteLater()


def test_new_draft_save_load_and_future_schema_preservation(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.positive.setPlainText("synthetic clip")
    target = tmp_path / "video-draft.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    monkeypatch.setattr(module.QFileDialog, "getOpenFileName", lambda *a: (str(target), ""))
    value.save_draft()
    assert target.exists()
    original = target.read_bytes()
    value.save_draft()
    assert target.read_bytes() == original
    value.load_draft()
    assert value.positive.toPlainText() == "synthetic clip"
    assert "Reattach" not in value.status.text()
    assert value._models["transformer"] == "sha256:" + A
    t2v_request = value._typed_request(require_runtime=False)
    raw = t2v_request.to_dict()
    raw["future_extension"] = {"keep": True}
    future = VideoGenerationRequest.from_dict(raw)
    value._restore_draft(future)
    assert value._loaded_future.to_dict() == raw
    assert value._draft_request().to_dict() == raw
    with pytest.raises(ValueError, match="cannot execute"):
        value._typed_request(require_runtime=False)
    i2v = replace(t2v_request, task="i2v",
        source_image=ImageSourceReference("d" * 64, 123, "e" * 64))
    value._restore_draft(i2v)
    assert "Reattach the exact source" in value.status.text()
    value.deleteLater()


@pytest.mark.parametrize("task,missing", [("t2v", "transformer"),
    ("t2v", "text_encoder"), ("t2v", "vae"), ("i2v", "source")])
def test_unfinished_video_draft_saves_reopens_without_becoming_executable(
    app, tmp_path, monkeypatch, task, missing,
):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.task_choice.setCurrentIndex(value.task_choice.findData(task))
    value.positive.setPlainText("A synthetic traveler turns")
    value.motion.setText("slow turn")
    value.seed.setText("7")
    if missing != "source":
        value._models[missing] = ""
        value._refresh_model_displays()
    target = tmp_path / f"unfinished-{task}-{missing}.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    assert value.save_draft()
    saved = load_video_draft(target)
    assert isinstance(saved, VideoAuthoringDraft)
    assert saved.controls["positive"] == "A synthetic traveler turns"
    if missing == "source":
        assert saved.controls["source_image"] is None
    else:
        assert saved.controls["models"][missing] == ""
    reopened = dialog(tmp_path)
    reopened._restore_draft(saved)
    assert reopened.positive.toPlainText() == value.positive.toPlainText()
    assert reopened.motion.text() == "slow turn"
    assert reopened.task_choice.currentData() == task
    with pytest.raises(ValueError):
        reopened._typed_request(require_runtime=False)
    assert reopened._draft_request() == saved
    reopened.deleteLater()
    value.deleteLater()


def test_unfinished_animate_source_survives_edit_and_close_save(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.task_choice.setCurrentIndex(value.task_choice.findData("i2v"))
    value._source_ref = ImageSourceReference("d" * 64, 123, "e" * 64)
    value._models["transformer"] = ""
    value.positive.setPlainText("synthetic source turns")
    target = tmp_path / "close-saved-incomplete.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    value._confirm_draft_loss_choice = lambda: "save"
    value.close_workspace()
    assert value._closed and target.exists()
    saved = load_video_draft(target)
    assert isinstance(saved, VideoAuthoringDraft)
    assert saved.controls["source_image"]["sha256"] == "d" * 64
    reopened = dialog(tmp_path)
    reopened._restore_draft(saved)
    assert "reattach the exact image" in reopened.source_label.text()
    reopened.negative.setPlainText("blur")
    revised = reopened._draft_request()
    assert isinstance(revised, VideoAuthoringDraft)
    assert revised.controls["source_image"] == saved.controls["source_image"]
    assert revised.controls["negative"] == "blur"
    with pytest.raises(ValueError):
        reopened._typed_request(require_runtime=False)
    reopened.deleteLater()
    value.deleteLater()


def test_loaded_supported_goal_survives_edit_and_saved_draft(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.positive.setPlainText("original prompt")
    request = replace(value._typed_request(require_runtime=False), goal="slow orbit of the scene")
    value._restore_draft(request)
    assert not value._loaded_future
    value.positive.setPlainText("edited prompt")
    edited = value._draft_request()
    assert edited.positive_prompt == "edited prompt"
    assert edited.goal == request.goal
    assert edited.fps == request.fps and edited.model_resource_id == request.model_resource_id
    target = tmp_path / "edited-goal.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    value.save_draft()
    assert load_video_draft(target).to_dict() == edited.to_dict()
    value.deleteLater()


def test_fractional_fps_and_unmapped_fields_remain_exact_inspect_save_only(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value.positive.setPlainText("exact draft")
    request = replace(value._typed_request(require_runtime=False),
        fps=Rational(24000, 1001), goal="retained goal", intent="variation",
        overrides={"future_setting": 3}, stages=({"original": "raw stage"},),
        expected_output_bytes=123456)
    value._restore_draft(request)
    assert value._loaded_future is request
    assert "24000/1001" in value.loaded_draft_note.text()
    assert value.request_form.isRowVisible(value._loaded_draft_row)
    assert "Exact saved request retained" in value.request_summary.text()
    assert not value.scroll.isEnabled()
    assert value._draft_request().to_dict() == request.to_dict()
    with pytest.raises(ValueError, match="cannot execute"):
        value._typed_request(require_runtime=False)
    target = tmp_path / "exact-fractional.json"
    monkeypatch.setattr(module.QFileDialog, "getSaveFileName", lambda *args: (str(target), ""))
    value.save_draft()
    assert load_video_draft(target).to_dict() == request.to_dict()
    value.deleteLater()


def test_close_hides_but_never_stops_owned_runtime(app, tmp_path):
    value = dialog(tmp_path)
    value._runtime_receipt = object()
    closed = []
    value.workspace_closed.connect(lambda: closed.append(True))
    value.close_workspace()
    assert not closed and not value._closed
    value._runtime_receipt = None
    value.close_workspace()
    assert closed and value._closed
    value.deleteLater()


def test_review_gate_owned_job_observer_and_exact_ingest_descriptor(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    value._runtime_receipt = object()
    value._adapter = object()
    value._prepared = {"graph_plan": {"requires_review": True}}
    monkeypatch.setattr(module, "verify_runtime", lambda receipt: None)
    submitted = []
    job = SimpleNamespace(id="job-1", state="running", result=None, error="", message="")
    value.jobs.jobs[job.id] = job
    value.service = SimpleNamespace(
        submit=lambda adapter, prepared, confirmed: (submitted.append((adapter, prepared, confirmed)) or job),
        verified_video_outputs=lambda receipt: [{"path": str(tmp_path / "jobs" / "result.mp4"),
            "output_receipt": {"path": str(tmp_path / "jobs" / "receipt.json")}}])
    value.submit_video()
    assert not submitted and "acknowledge" in value.status.text()
    value.review_loss.setChecked(True)
    value.submit_video()
    assert submitted[0][1]["reviewed_loss"] is True
    assert submitted[0][2] is True
    assert value._job_id == "job-1"
    receipt = {"state": "verified", "outputs": [{"path": str(tmp_path / "jobs" / "result.mp4")}],
               "job_id": "job-1"}
    value.job_finished.emit({"id": "job-1", "state": "complete", "result": receipt, "error": ""})
    app.processEvents()
    assert value._verified_receipt == receipt
    emitted = []
    value.ingest_requested.connect(emitted.append)
    value.send_to_ingest()
    assert emitted[0]["source_path"] == str(tmp_path / "jobs" / "result.mp4")
    assert emitted[0]["receipt_path"] == str(tmp_path / "jobs" / "receipt.json")
    value._job_timer.stop()
    value.deleteLater()


def test_edited_video_draft_recovers_original_job_and_can_retry_failed_recovery(
        qt_test_scope, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module

    value = qt_test_scope.show(dialog(tmp_path))
    _immediate_observed(value)
    submitted_adapter = object()
    value._adapter = submitted_adapter
    value._prepared = {"graph_plan": {"requires_review": False}}
    value._runtime_receipt = object()
    monkeypatch.setattr(module, "verify_runtime", lambda _receipt: None)
    job = SimpleNamespace(id="exact-video-job", state="running", result=None,
                          error="", message="")
    value.jobs.jobs[job.id] = job
    calls = []
    recovered = {"state": "verified", "job_id": job.id, "outputs": []}

    def recover(job_id, adapter):
        calls.append((job_id, adapter))
        if len(calls) == 1:
            raise RuntimeError("Synthetic native history is temporarily unavailable")
        return recovered

    value.service = SimpleNamespace(submit=lambda *_args, **_kwargs: job,
                                    recover=recover)
    value.submit_video()
    assert value._job_id == job.id and value._job_adapter is submitted_adapter
    job.state = "failed"
    value._job_terminal({"id": job.id, "result": {"state": "outcome_unknown"},
                         "error": ""})
    value.positive.setPlainText("A corrected idea for a later deliberate request")
    assert value._adapter is None and value._prepared is None
    assert "previously submitted video" in value.status.text()
    assert value.submit_button.isHidden()
    assert value.recover_button.isVisible() and value.recover_button.isEnabled()
    assert "previously submitted" in value.recover_button.toolTip()

    QTest.mouseClick(value.recover_button, Qt.LeftButton)
    assert "temporarily unavailable" in value.status.text()
    assert value._verified_receipt is None
    assert value.recover_button.isEnabled()
    QTest.mouseClick(value.recover_button, Qt.LeftButton)
    assert calls == [(job.id, submitted_adapter), (job.id, submitted_adapter)]
    assert value._verified_receipt is recovered
    assert not value.recover_button.isEnabled()
    assert value.preview_video_button.isVisible()
    assert "corrected idea" in value.positive.toPlainText()
    assert value._adapter is None and value._prepared is None
    assert "Recovered exact video job state: verified" in value.status.text()
    value._job_timer.stop()
    value.deleteLater()


def test_workflow_handoff_uses_verified_callback_and_generated_result(app, tmp_path, monkeypatch):
    import qt_app.video_generation_workflow as workflow
    host = QWidget()
    host.state = SimpleNamespace(jobs=Jobs(), settings=None)
    opened, received = [], []
    navigation = SimpleNamespace(row=6)
    navigation.currentRow = lambda: navigation.row
    def navigate(row):
        navigation.row = row
        opened.append(row)
    navigation.setCurrentRow = navigate
    window = SimpleNamespace(
        navigation=navigation,
        generation_page=SimpleNamespace(add_workspace=lambda *args, **kwargs: opened.append(kwargs)),
        ingest_page=SimpleNamespace(_start_video_ingest_preview=lambda *args: received.append(args) or True))
    monkeypatch.setattr(workflow, "_host", lambda parent: host)
    monkeypatch.setattr(workflow, "_setup_window", lambda parent: window)
    monkeypatch.setattr(workflow, "ModelResourceRegistry", lambda path: Registry())
    monkeypatch.setattr(workflow, "USER_DATA_DIR", tmp_path)
    value = workflow.open_video_generation_workspace(host)
    assert any(isinstance(item, dict) and item["media_type"] == "video" for item in opened)
    assert value.minimumSize().isEmpty()
    result = tmp_path / "jobs" / "result.mp4"
    receipt = tmp_path / "jobs" / "receipt.json"
    value.ingest_requested.emit({"receipt_path": str(receipt), "source_path": str(result),
        "service": value.service, "receipt": {"job_id": "job-1", "state": "verified"}})
    app.processEvents()
    assert received[0][:2] == (receipt, result)
    seen = []
    value.service.verified_video_outputs = lambda expected: seen.append(expected) or []
    assert received[0][2](receipt) == []
    assert seen == [{"job_id": "job-1", "state": "verified"}]
    with pytest.raises(ValueError, match="receipt differs"):
        received[0][2](tmp_path / "other-receipt.json")
    value.deleteLater(); host.deleteLater()

def test_tiered_runtime_cannot_bypass_preparation_or_policy_change(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    snapshot, token = value.registry.snapshot()
    fields = value._runtime_setup_fields()
    config = value._model_config(fields)
    assert not config.protected_loader
    value._runtime_preview = SimpleNamespace(config=config)
    snapshot['workspace'] = {'storage_policy': {'schema_version': 1, 'mode': 'tiered',
        'fast_root': str(tmp_path / 'fast'), 'cache_limit_bytes': 10**9}}
    value.registry.snapshot = lambda: (snapshot, token)
    monkeypatch.setattr(module, 'start_runtime', lambda *a, **k: pytest.fail('manual bypass'))
    monkeypatch.setattr('core.comfy_video_runtime.get_held_runtime_recovery', lambda preview: None)
    _immediate_observed(value)
    value.start_runtime()
    assert 'Storage policy changed' in value.status.text()
    protected = value._model_config(fields)
    assert protected.protected_loader
    value._runtime_preview = SimpleNamespace(config=protected)
    value._update_actions()
    assert not value.start_button.isEnabled()
    value.start_runtime()
    assert 'Prepare Model Storage' in value.status.text()
    value.deleteLater()


def test_prepared_parent_uses_exact_lifecycle_and_preserves_between_clips(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    locator = tmp_path / 'owner' / 'comfy-runtime-owner.json'
    calls = []
    receipt = SimpleNamespace(protected_verifier=object())
    lifecycle = SimpleNamespace(
        protected_roots=(), managed_roots=(),
        start=lambda path, **kw: calls.append(('start', path, kw)) or receipt,
        stop=lambda path, **kw: calls.append(('stop', path, kw)) or SimpleNamespace(state='stopped'))
    config = replace(value._model_config(value._runtime_setup_fields()), protected_loader=True)
    child = SimpleNamespace(selected_status=SimpleNamespace(locator=locator), selected_lifecycle=lifecycle,
        selected_config=config)
    value._runtime_storage_dialog = child
    value._runtime_storage_finished(child, QDialog.DialogCode.Accepted)
    assert value.start_button.isEnabled()
    assert not value.new_button.isEnabled() and not value.source_root.isEnabled()
    monkeypatch.setattr(module, 'start_runtime', lambda *a, **k: pytest.fail('legacy start'))
    monkeypatch.setattr(module, 'stop_runtime', lambda *a, **k: pytest.fail('legacy stop'))
    _immediate_observed(value)
    value.start_runtime()
    value.positive.setPlainText('A second clip')
    assert value._runtime_receipt is receipt and value._runtime_storage_locator == locator
    assert calls == [('start', locator, {'confirmed': True})]
    value.stop_runtime()
    assert calls[-1] == ('stop', locator, {'confirmed': True})
    assert value._runtime_storage_locator is None and value._runtime_receipt is None
    assert value.positive.toPlainText() == 'A second clip'
    value.deleteLater()


def test_uncertain_protected_start_requires_exact_stop_before_shutdown(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    locator = tmp_path / 'owner' / 'comfy-runtime-owner.json'
    def fail_start(*a, **k):
        raise RuntimeError('startup acknowledgement lost')
    stops = []
    life = SimpleNamespace(start=fail_start, protected_roots=(), managed_roots=(),
        stop=lambda path, **kw: stops.append(path) or SimpleNamespace(state='stopped'))
    value._runtime_storage_locator = locator
    value._runtime_storage_status = SimpleNamespace(state='bound')
    value._runtime_lifecycle = life
    monkeypatch.setattr(module, 'stop_runtime', lambda *a, **k: pytest.fail('unowned stop'))
    _immediate_observed(value)
    value.start_runtime()
    assert value._runtime_start_uncertain and value.has_active_background_work()
    assert value.stop_button.isEnabled() and not value.start_button.isEnabled()
    assert 'reservation was released' in value.status.text()
    finished = []
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert stops == [locator] and finished == [True]
    assert not value.has_active_background_work()
    value.deleteLater()


def test_preparation_locks_draft_and_only_fresh_terminal_status_unlocks(app, tmp_path):
    value = dialog(tmp_path)
    locator = tmp_path / 'owner' / 'comfy-runtime-owner.json'
    value.positive.setPlainText('retain draft')
    value._retain_runtime_storage_locator(str(locator))
    value.new_draft(); value._reset_draft(); value.load_draft(); value.preview_setup()
    assert value.positive.toPlainText() == 'retain draft'
    assert not value.new_button.isEnabled() and not value.preview_setup_button.isEnabled()
    value._runtime_storage_state_changed(SimpleNamespace(state='uncertain', message='held', locator=locator))
    assert value._runtime_storage_locator == locator
    value._runtime_storage_state_changed(SimpleNamespace(state='discarded', message='closed', locator=locator))
    assert value._runtime_storage_locator is None and value.new_button.isEnabled()
    value.deleteLater()


def test_real_preparation_child_freezes_configuration_and_held_close(app, tmp_path):
    value = dialog(tmp_path)
    config = value._model_config(value._runtime_setup_fields())
    value._open_runtime_storage(config=config)
    child = value._runtime_storage_dialog
    assert child is not None and child.config == config
    assert child.storage_root.is_dir()
    value.port.setValue(value.port.value() + 1)
    assert child.config.port == config.port
    child._task = SimpleNamespace()
    finished = []
    value.background_work_finished.connect(lambda: finished.append(True))
    value.request_background_shutdown()
    assert child._cancel.is_set() and value._runtime_storage_dialog is child
    assert value.has_active_background_work() and not finished
    task = child._task
    child._finished(task, lambda _: None, None)
    assert value._runtime_storage_dialog is None and finished == [True]
    assert not value.has_active_background_work()
    child.deleteLater(); value.deleteLater()

def test_recovery_selection_survives_failed_read_and_browse_cannot_edit(app, tmp_path, monkeypatch):
    import qt_app.video_generation_dialog as module
    value = dialog(tmp_path)
    locator = tmp_path / 'retained' / 'comfy-runtime-owner.json'
    value._open_runtime_storage(locator=locator)
    child = value._runtime_storage_dialog
    child._failed('synthetic unavailable owner')
    child.reject()
    assert value._runtime_storage_locator == locator and not value.start_button.isEnabled()
    assert all(not button.isEnabled() for button in value.runtime_browse_buttons)
    monkeypatch.setattr(module.QFileDialog, 'getExistingDirectory', lambda *a, **k: pytest.fail('locked browse'))
    before = value.source_root.text()
    value._browse_runtime(value.source_root, True)
    assert value.source_root.text() == before
    assert not value.new_button.isEnabled()
    value._runtime_storage_state_changed(SimpleNamespace(state='discarded', message='closed', locator=locator))
    assert all(button.isEnabled() for button in value.runtime_browse_buttons)
    child.deleteLater(); value.deleteLater()


def test_first_preparation_creates_only_guarded_app_owner_container(app, tmp_path):
    value = dialog(tmp_path)
    config = value._model_config(value._runtime_setup_fields())
    value.storage_root = tmp_path / 'fresh-profile' / 'video_generation'
    value._open_runtime_storage(config=config)
    child = value._runtime_storage_dialog
    assert child.storage_root == value.storage_root / 'runtime-preparations'
    assert child.storage_root.is_dir() and not list(child.storage_root.iterdir())
    child.reject(); child.deleteLater(); value.deleteLater()

def test_reopened_preparation_restores_exact_models_without_changing_prompt(app, tmp_path):
    value = dialog(tmp_path)
    config = replace(value._model_config(value._runtime_setup_fields()), protected_loader=True,
        source_root=tmp_path / 'retained-source', port=8999)
    value._models = {slot: '' for slot in value._models}
    value.positive.setPlainText('keep this new clip prompt')
    locator = tmp_path / 'retained' / 'comfy-runtime-owner.json'
    value._runtime_storage_locator = locator
    child = SimpleNamespace(selected_status=SimpleNamespace(locator=locator), selected_config=config,
        selected_lifecycle=object())
    value._runtime_storage_dialog = child
    value._runtime_storage_finished(child, QDialog.DialogCode.Accepted)
    assert value._models['transformer'] == 'sha256:' + config.transformer.sha256
    assert value.source_root.text() == str(config.source_root) and value.port.value() == 8999
    assert value._model_locations['vae'][1] == str(config.vae.path)
    assert value.positive.toPlainText() == 'keep this new clip prompt'
    assert value.start_button.isEnabled() and not value.source_root.isEnabled()
    value.deleteLater()

def test_prepared_start_rechecks_current_library_boundaries(app, tmp_path):
    value = dialog(tmp_path)
    value._runtime_storage_locator = tmp_path / 'owner' / 'comfy-runtime-owner.json'
    value._runtime_storage_status = SimpleNamespace(state='bound')
    value._runtime_lifecycle = SimpleNamespace(protected_roots=(), managed_roots=(),
        start=lambda *a, **k: pytest.fail('stale boundary start'))
    value.settings = SimpleNamespace(ingest_directory=str(tmp_path / 'new-private-boundary'))
    _immediate_observed(value)
    value.start_runtime()
    assert 'boundaries changed' in value.status.text()
    assert value._runtime_storage_locator is not None and value._runtime_receipt is None
    value._shutdown_timer.stop(); value.deleteLater()
