"""Synthetic source, task, mask and persistence boundaries in Generate."""
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace

from PIL import Image
import pytest


@pytest.fixture(autouse=True)
def synthetic_draft_cleanup(monkeypatch, qt_test_scope):
    """Keep discard handling installed through scope cleanup, even on failure."""
    from PySide6.QtWidgets import QMessageBox

    def discard_incomplete_draft(parent, title, text, buttons, default):
        assert title == "Unsaved Image Draft"
        assert buttons == QMessageBox.Discard | QMessageBox.Cancel
        assert default == QMessageBox.Cancel
        return QMessageBox.Discard

    monkeypatch.setattr(QMessageBox, "warning", discard_incomplete_draft)


def make_dialog(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_app.generation_dialog import GenerationDialog
    app = QApplication.instance() or QApplication([])
    stream = BytesIO()
    Image.new("RGB", (64, 48), "navy").save(stream, format="PNG")
    raw = stream.getvalue()
    digest = sha256(raw).hexdigest()
    identity = {"collection": [{"image_sha256": digest, "knowledge_sha256": None}]}
    dialog = GenerationDialog(SimpleNamespace(), storage_root=tmp_path,
        source_identity=identity, source_current_provider=lambda: identity,
        source_image_provider=lambda: {"bytes": raw, "sha256": digest}, source_image_bytes=raw)
    dialog.configure_remix()
    return app, dialog, raw


def test_remix_has_actual_input_and_strength_does_not_replace_dimensions(tmp_path):
    app, dialog, raw = make_dialog(tmp_path)
    assert dialog.plan.intent == "variation"
    item = dialog.plan.request.stages[0].inputs[0]
    assert item.kind == "init_image" and item.reference == "sha256:" + sha256(raw).hexdigest()
    assert dialog.plan.request.denoising_strength == .5
    dialog.size_width.setValue(96)
    dialog.remix_strength.setValue(.35)
    assert dialog.plan.request.width == 96
    assert dialog.plan.request.denoising_strength == .35
    assert dialog.plan.request.stages[0].inputs[0].strength == .35
    dialog.close()


def test_repair_levels_and_guidance_preserve_source_without_starting_job(tmp_path):
    app, dialog, raw = make_dialog(tmp_path)
    original = dialog.plan.source_identity
    dialog.repair_intent.setCurrentIndex(dialog.repair_intent.findData('touchup'))
    dialog.apply_repair_approach()
    assert dialog.plan.request.denoising_strength == .25
    assert dialog.plan.target_context['repair_intent']['approach'] == 'touchup'
    dialog.repair_intent.setCurrentIndex(dialog.repair_intent.findData('reimagine'))
    dialog.apply_repair_approach()
    assert dialog.plan.request.stages[0].inputs[0].kind == 'reference_image'
    assert dialog.plan.request.stages[0].extras['image_task'] == 'guided'
    assert dialog.plan.request.denoising_strength is None
    assert not dialog.remix_strength.isEnabled()
    assert dialog.plan.source_identity == original
    assert dialog.source_image_bytes == raw
    assert dialog.receipt is None
    dialog.image_task.setCurrentIndex(dialog.image_task.findData('control_image'))
    dialog.remix_strength.setValue(.35)
    assert dialog.plan.request.stages[0].inputs[0].extras['strength'] == .35
    assert dialog.remix_strength.value() == .35
    assert not dialog.source_panel.isHidden()
    dialog.close()


def test_source_task_switches_to_upscale_and_saves_reopens_exact_mask(tmp_path, monkeypatch):
    from core.generation_masks import create_mask_payload
    from qt_app import generation_mask_dialog
    app, dialog, raw = make_dialog(tmp_path)
    dialog.image_task.setCurrentIndex(dialog.image_task.findData("upscale"))
    assert (dialog.plan.request.width, dialog.plan.request.height) == (96, 72)
    dialog.image_task.setCurrentIndex(dialog.image_task.findData("masked"))
    assert not dialog._mask_payload()
    stream = BytesIO()
    Image.new("L", (64, 48), 255).save(stream, format="PNG")
    payload = create_mask_payload(raw, stream.getvalue(), feather_px=3)
    class MaskEditor:
        def __init__(self, *args, **kwargs): pass
        def exec(self): pass
        def result_payload(self): return payload
    monkeypatch.setattr(generation_mask_dialog, "GenerationMaskDialog", MaskEditor)
    dialog.edit_mask()
    assert dialog._mask_payload() == payload.to_dict()
    path = tmp_path / "mask-plan.json"
    dialog.save_to(path)
    dialog.load_from(path)
    assert dialog._mask_payload() == payload.to_dict()
    assert dialog.image_task.currentData() == "masked"
    assert dialog.prepared is None
    assert dialog.source_record is None
    dialog.image_task.setCurrentIndex(dialog.image_task.findData("remix"))
    assert not dialog._mask_payload()
    dialog.save_to(path)
    dialog.load_from(path)
    dialog.image_task.setCurrentIndex(dialog.image_task.findData("masked"))
    assert dialog._mask_payload() == payload.to_dict()
    dialog.close()


def test_problem_reason_stays_visible_without_becoming_prompt(tmp_path):
    app, dialog, raw = make_dialog(tmp_path)
    before = dialog.plan.request.positive_prompt
    context = dialog.plan.target_context
    context["repair_context"] = {"reason": "Malformed left hand", "source_workspace": "Problems"}
    dialog.plan = dialog.plan.revise({"target_context": context}, source="test")
    dialog._refresh_from_plan()
    assert "Problem: Malformed left hand" in dialog.source_detail.text()
    assert dialog.plan.request.positive_prompt == before
    dialog.close()


def test_load_unrelated_plan_does_not_reuse_source_controls(tmp_path):
    from core.generation_planning import GenerationPlan, save_plan
    app, dialog, raw = make_dialog(tmp_path)
    other = GenerationPlan.create(None, intent="variation", source_identity={"collection": [{"image_sha256": "a" * 64}]})
    other = other.revise({"stages": [dialog.plan.request.stages[0].to_dict()]}, source="test")
    path = tmp_path / "other-plan.json"
    save_plan(path, other)
    dialog.load_from(path)
    assert not dialog.image_task.isEnabled()
    assert "Reconnect Source Images" in dialog.source_detail.text()
    assert "Image Knowledge" in dialog.source_detail.text()
    dialog.close()


@pytest.mark.parametrize("action", ["same_seed", "new_seed", "remix", "upscale"])
def test_result_reuse_checks_output_and_keeps_original_draft(tmp_path, monkeypatch, action):
    from core.generation_execution import GenerationExecutionService
    app, dialog, raw = make_dialog(tmp_path)
    dialog.plan = dialog.plan.choose_seed("specific", 0)
    before = dialog.plan.to_dict()
    receipt = {"state": "verified", "prepared": {"plan": before}, "outputs": [{"path": "synthetic.png"}]}
    dialog.receipt = receipt
    checks = []
    def verified(service, value):
        checks.append(value)
        return ["synthetic.png"]
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", verified)
    monkeypatch.setattr(dialog, "_run", lambda key, work, done: done(work()))
    values = []
    dialog.result_action_requested.connect(values.append)
    dialog.result_action.setCurrentIndex(dialog.result_action.findData(action))
    dialog.create_result_draft()
    assert checks == [receipt] and len(values) == 1
    assert values[0]["paths"] == ["synthetic.png"]
    if action in {"same_seed", "new_seed"}:
        assert values[0]["plan"].to_dict()["plan_id"] != before["plan_id"]
        assert (values[0]["plan"].request.seed == 0) == (action == "same_seed")
    else:
        assert values[0]["plan"] is None
    assert dialog.plan.to_dict() == before and dialog.receipt == receipt
    monkeypatch.setattr(GenerationExecutionService, "verified_output_paths", lambda *args: (_ for _ in ()).throw(ValueError("changed")))
    with pytest.raises(ValueError, match="changed"):
        dialog.create_result_draft()
    assert len(values) == 1
    dialog.close()
