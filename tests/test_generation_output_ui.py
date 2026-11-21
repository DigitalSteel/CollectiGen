"""Desired final pixels stay separate from executable generator base pixels."""
from types import SimpleNamespace
from datetime import datetime, timezone

import pytest
from PySide6.QtWidgets import QApplication

from core.annotation import GenerationResource, GenerationStage
from qt_app.generation_dialog import GenerationDialog
from qt_app.video_generation_dialog import VideoGenerationDialog


MODEL = "sha256:" + "a" * 64


@pytest.fixture
def app(monkeypatch, qt_test_scope):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


class Registry:
    def snapshot(self):
        return {"resources": {MODEL: {"declarations": [
            {"role": "checkpoint", "family": "SDXL"}], "locations": []}}}, "synthetic"


def dialog(tmp_path):
    value = GenerationDialog(SimpleNamespace(), registry=Registry(), storage_root=tmp_path)
    value._run = lambda key, operation, done: done(operation())
    resource = GenerationResource(id=MODEL, role="checkpoint", hashes={"sha256": "a" * 64},
                                  compatibility=["SDXL"])
    value.plan = value.plan.revise({"resources": [resource.to_dict()], "model_hash": "a" * 64}, source="test")
    value.binding = {"resource_id": MODEL}
    value._refresh_from_plan()
    return value


def test_lower_memory_preview_apply_and_reopen_preserve_explicit_choices(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("Synthetic lower-memory scene")
    value.seed.setText("42")
    value.final_width.setValue(2048); value.final_height.setValue(2048)
    value.generation_goal_preset.setCurrentIndex(value.generation_goal_preset.findData("lower_memory"))
    before = value.plan.request.to_dict()
    value.preview_output_plan()
    preview = value._output_preview["base"]
    assert preview["width"] * preview["height"] <= 1024 ** 2 // 2
    assert value.plan.request.to_dict() == before
    value.apply_best_base()
    assert (value.plan.request.width, value.plan.request.height) == (preview["width"], preview["height"])
    assert value.plan.target_context["output_plan"]["kind"] == "faithful_resize"
    assert value.final_width.value() == 2048
    for key in ("positive_prompt", "seed", "steps", "sampler", "scheduler", "model", "resources"):
        assert value.plan.request.to_dict().get(key) == before.get(key)
    value.save_to(tmp_path / "smaller.json"); value.load_from(tmp_path / "smaller.json")
    assert value.generation_goal_preset.currentData() == "lower_memory"
    assert value.plan.request.width == preview["width"]
    value.close()


def test_ratio_orientation_custom_and_visible_base_share_canonical_draft(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("Synthetic geometry")
    value.seed.setText("173")
    before = value.plan.request.to_dict()
    value.output_aspect.setCurrentIndex(value.output_aspect.findText("Portrait · 2:3"))
    width, height = value.final_width.value(), value.final_height.value()
    assert width * 3 == height * 2 and width < height
    assert value.plan.request.to_dict() == before
    assert "Local family suggestion" in value.output_summary.text()
    value.output_swap.click()
    assert (value.final_width.value(), value.final_height.value()) == (height, width)
    assert value.output_aspect.currentData() == (3, 2)
    value.final_width.setValue(1920); value.final_height.setValue(1080)
    value.preview_output_plan()
    proposed = value._output_preview["base"]
    assert proposed == {"width": 1024, "height": 576}
    value.apply_best_base()
    assert (value.plan.request.width, value.plan.request.height) == (1024, 576)
    value.size_width.setValue(768)
    assert value.plan.request.width == 768 and "output_plan" not in value.plan.target_context
    assert value.final_width.value() == 1920
    assert value._output_preview is None
    value.final_width.setValue(1000); value.final_height.setValue(777)
    assert value.output_aspect.currentData() is None
    value.preview_output_plan()
    assert not value.output_apply_button.isEnabled() and "No 64-pixel" in value.output_summary.text()
    value.save_to(tmp_path / "sizes.json"); value.load_from(tmp_path / "sizes.json")
    assert (value.final_width.value(), value.final_height.value()) == (1000, 777)
    assert value.plan.request.width == 768 and value.output_aspect.currentData() is None
    for field in ("positive_prompt", "seed", "steps", "sampler", "scheduler"):
        assert value.plan.request.to_dict().get(field) == before.get(field)
    value.close()


def test_custom_final_size_reveals_exact_pixels_without_editing_request(app, tmp_path):
    value = dialog(tmp_path)
    value.plan = value.plan.revise({"request": {"width": 768, "height": 512}}, source="test")
    value._refresh_from_plan()
    before = value.plan.to_dict()
    assert "Generator base: 768 × 512" in value.output_summary.text()
    value.output_preset.setCurrentIndex(value.output_preset.findData("custom"))
    assert value.output_customization.isChecked()
    assert value.plan.to_dict() == before
    value.close()


def test_automatic_size_advice_never_observes_or_reads_registry(app, tmp_path):
    value = dialog(tmp_path)
    def forbidden(*args):
        pytest.fail("Automatic local size advice must not perform IO")
    value.registry.snapshot = forbidden
    value.adapter = SimpleNamespace(capabilities={"version": "synthetic"}, observe_resources=forbidden)
    value.output_aspect.setCurrentIndex(value.output_aspect.findText("Widescreen · 16:9"))
    value.final_width.setValue(1920); value.final_height.setValue(1080)
    assert "Local family suggestion: 1024 × 576" in value.output_summary.text()
    assert "Peak GPU memory is unknown" in value.output_summary.text()
    value.final_width.setValue(2048); value.final_height.setValue(2048)
    smaller = GenerationResource(id="sha256:" + "b" * 64, role="checkpoint",
        hashes={"sha256": "b" * 64}, compatibility=["sd1"])
    value.plan = value.plan.revise({"resources": [smaller.to_dict()], "model_hash": "b" * 64})
    before = value.plan.request.to_dict()
    value._invalidate_output_plan(); value._refresh_from_plan()
    assert "Local family suggestion: 512 × 512" in value.output_summary.text()
    assert value.plan.request.to_dict() == before and value.final_width.value() == 2048
    value.save_to(tmp_path / "local.json"); value.close()


def test_prepared_readiness_displays_actual_qualified_range_and_invalidates_on_edit(app, tmp_path):
    from core.generation_resource_guard import assess_memory_evidence, _digest
    value = dialog(tmp_path)
    value.seed.setText("173")
    observation = {"status": "measured", "available_vram_gib": 12, "total_vram_gib": 16,
        "observed_at": datetime.now(timezone.utc).isoformat(), "gpu_fingerprint": "gpu", "competing_gpu_jobs": 0}
    context = {"identity_verified": True, "request_fingerprint": "a" * 64,
        "runtime_fingerprint": "b" * 64, "hardware_fingerprint": "c" * 64, "reported_gpu_fingerprint": "gpu"}
    row = {**context, "schema_id": "collectigen.generation-memory-evidence.v1", "qualified": True,
        "kind": "measured", "scope": "request_process", "coverage": "complete_request",
        "completed": True, "successful": True, "competing_gpu_jobs": 0,
        "measurement_sha256": "d" * 64, "stages_fingerprint": _digest([]),
        "peak_vram_gib": 6, "observed_at": observation["observed_at"]}
    value.adapter = SimpleNamespace(prepare=lambda *a, **k: {"valid": True, "capabilities": {"version": "synthetic"}},
        observe_resources=lambda: observation,
        assess_resources=lambda prepared, current: assess_memory_evidence([], context, current,
            [row, {**row, "peak_vram_gib": 4}]))
    value.prepare_request(); value._update_actions()
    assert "4.00–6.00 GiB" in value.memory_status.text() and "not a predicted range" in value.memory_status.text()
    value.positive.setPlainText("Different computation")
    assert "4.00–6.00" not in value.memory_status.text()
    value.save_to(tmp_path / "range.json"); value.close()


def test_anima_refine_is_held_with_faithful_recovery_without_draft_loss(app, tmp_path):
    value = dialog(tmp_path)
    value._output_model_evidence = lambda *args: {"resource_id": MODEL, "family": "anima", "evidence_kind": "verified_family"}
    value.binding = {"resource_id": MODEL, "family": "anima"}
    value.final_width.setValue(2048); value.final_height.setValue(2048)
    value.output_preference.setCurrentIndex(value.output_preference.findData("generative"))
    before = value.plan.to_dict()
    value.preview_output_plan()
    assert value.plan.to_dict() == before and not value.output_apply_button.isEnabled()
    assert "Choose Resize without adding detail" in value.output_summary.text()
    value.output_preference.setCurrentIndex(value.output_preference.findData("faithful"))
    value.preview_output_plan(); value.apply_best_base()
    assert value.plan.target_context["output_plan"]["kind"] == "faithful_resize"
    value.save_to(tmp_path / "anima.json"); value.close()


def test_held_summary_fits_and_full_recovery_details_are_scrollable(app, tmp_path):
    value = dialog(tmp_path)
    value._output_model_evidence = lambda *args: {"resource_id": MODEL, "family": "anima", "evidence_kind": "verified_family"}
    value.binding = {"resource_id": MODEL, "family": "anima"}
    value.final_width.setValue(2048); value.final_height.setValue(1152)
    value.output_preference.setCurrentIndex(value.output_preference.findData("generative"))
    value.preview_output_plan()
    value.resize(1760, 920); value.show(); app.processEvents()
    assert "Choose Resize without adding detail" in value.output_summary.text()
    assert value.output_summary.height() >= value.output_summary.heightForWidth(value.output_summary.width())
    assert not value.output_details.isVisible()
    value.output_details_toggle.setChecked(True); app.processEvents()
    assert value.output_details.isVisible() and value.output_details.isReadOnly()
    assert value.output_details.toPlainText().endswith("Model-based AI upscaling is reviewed separately from the finished result.")
    value.output_details.verticalScrollBar().setValue(value.output_details.verticalScrollBar().maximum())
    assert value.output_details.verticalScrollBar().value() == value.output_details.verticalScrollBar().maximum()
    value.save_to(tmp_path / "held-details.json"); value.close()


def test_regional_editor_handoff_is_explicit_and_draft_roundtrips(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from core.generation_regions import empty_region_spec
    from qt_app.generation_regions_dialog import GenerationRegionsDialog
    value = dialog(tmp_path)
    value.plan = value.plan.revise({"width": 1024, "height": 1024})
    value._refresh_from_plan()
    spec = empty_region_spec(1024, 1024)
    spec["regions"] = [{"x": 0, "y": 0, "width": .5, "height": 1,
                        "strength": .75, "prompt": "synthetic blue cube"}]
    def accepted(editor):
        editor.accepted_spec = spec
        return QDialog.Accepted
    monkeypatch.setattr(GenerationRegionsDialog, "exec", accepted)
    before = value.plan.request.to_dict()
    value.edit_regional_prompts()
    assert value.plan.request.to_dict() == before
    assert value.plan.target_context["regional_prompt"] == spec
    assert value.prepared is None and "Review Regional" in value.regional_prompts_button.text()
    value.save_to(tmp_path / "regions.json"); value.load_from(tmp_path / "regions.json")
    assert value.plan.target_context["regional_prompt"] == spec
    spec["regions"] = []
    value.edit_regional_prompts()
    assert "regional_prompt" not in value.plan.target_context
    value.plan = value.plan.revise({"target_context": {"regional_prompt": {"schema_version": "future"}}})
    value.edit_regional_prompts()
    assert "regional_prompt" not in value.plan.target_context
    value.close()


def test_goal_presets_apply_only_reviewed_size_and_preserve_prompt_seed_sampling(app, tmp_path):
    value = dialog(tmp_path)
    value.positive.setPlainText("A synthetic scene")
    value.seed.setText("42")
    value.final_width.setValue(2048); value.final_height.setValue(2048)
    value.generation_goal_preset.setCurrentIndex(value.generation_goal_preset.findData("quick_preview"))
    before = value.plan.request.to_dict()
    value.preview_output_plan()
    assert value.plan.request.to_dict() == before
    assert "sets the final output to 1024" in value.output_summary.text()
    value.apply_best_base()
    assert (value.plan.request.width, value.plan.request.height) == (1024, 1024)
    assert value.final_width.value() == value.final_height.value() == 1024
    assert "output_plan" not in value.plan.target_context
    for key in ("positive_prompt", "seed", "steps", "sampler", "scheduler", "model", "resources"):
        assert value.plan.request.to_dict().get(key) == before.get(key)
    value.final_width.setValue(2048); value.final_height.setValue(2048)
    value.output_preference.setCurrentIndex(value.output_preference.findData("generative"))
    value.generation_goal_preset.setCurrentIndex(value.generation_goal_preset.findData("balanced"))
    value.preview_output_plan(); value.apply_best_base()
    assert value.plan.target_context["output_plan"]["kind"] == "faithful_resize"
    assert value.output_preference.currentData() == "faithful"
    path = tmp_path / "balanced.json"
    value.save_to(path); value.load_from(path)
    assert value.generation_goal_preset.currentData() == "balanced"
    value.close()


def test_connected_memory_observation_is_visible_but_does_not_claim_fit(app, tmp_path):
    value = dialog(tmp_path)
    calls = []
    def observe():
        calls.append(True)
        return {"status": "measured", "available_vram_gib": 3.5, "total_vram_gib": 16,
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "message": "3.5 GiB free GPU memory observed."}
    value.adapter = SimpleNamespace(capabilities={"version": "synthetic"}, observe_resources=observe)
    value.output_preset.setCurrentIndex(1)
    value.preview_output_plan()
    assert len(calls) == 1
    assert "Last observed free GPU memory: 3.50 GiB" in value.output_details.toPlainText()
    assert value._output_preview["vram"]["evidence"] == "unknown"
    assert value._output_preview["vram"]["available_vram_gib"] == 3.5
    value.adapter.observe_resources = lambda: {**observe(), "available_vram_gib": 0}
    value.preview_output_plan()
    before = value.plan.to_dict()
    value.apply_best_base()
    assert value.plan.to_dict() == before
    assert "memory evidence cannot support" in value.status.text()
    value.save_to(tmp_path / "draft.json"); value.close()


def test_quick_preview_uses_adapter_alignment_without_adding_resize(app, tmp_path):
    value = dialog(tmp_path)
    value._output_model_evidence = lambda *args: {
        "resource_id": MODEL, "family": "flux.1", "evidence_kind": "verified_family"}
    value.final_width.setValue(1536); value.final_height.setValue(1024)
    value.generation_goal_preset.setCurrentIndex(value.generation_goal_preset.findData("quick_preview"))
    value.preview_output_plan()
    reviewed = value._output_preview["base"]
    assert (reviewed["width"], reviewed["height"]) == (1152, 768)
    value.apply_best_base()
    assert (value.plan.request.width, value.plan.request.height) == (1152, 768)
    assert "output_plan" not in value.plan.target_context
    assert value.plan.target_context["output_goal"]["final_width"] == 1152
    value.save_to(tmp_path / "preview.json"); value.close()


def test_memory_recovery_keeps_draft_and_receipt_and_requires_proven_stop(app, tmp_path):
    value = dialog(tmp_path)
    receipt = {"state": "outcome_unknown", "failure_class": "out_of_memory"}
    value.receive_receipt(receipt)
    assert not value.memory_recovery_button.isEnabled()
    value.tabs.setCurrentIndex(3)
    value.review_memory_recovery()
    assert value.tabs.currentIndex() == 3
    receipt["server_stopped"] = True
    value.receive_receipt(receipt)
    before = value.plan.to_dict()
    assert value.memory_recovery_button.isEnabled()
    value.review_memory_recovery()
    assert value.tabs.currentIndex() == 0
    assert value.plan.to_dict() == before
    assert value.receipt == receipt
    assert "nothing retries automatically" in value.memory_recovery_help.text()
    value.save_to(tmp_path / "failed-draft.json"); value.close()


@pytest.mark.parametrize("width,height", [(512, 512), (512, 256), (64, 64)])
def test_lower_memory_small_draft_review_apply_reopen_never_enlarges(app, tmp_path, width, height):
    value = dialog(tmp_path)
    value.positive.setPlainText("Synthetic small draft")
    value.seed.setText("42")
    value.size_width.setValue(width); value.size_height.setValue(height)
    value.final_width.setValue(width * 4); value.final_height.setValue(height * 4)
    value.generation_goal_preset.setCurrentIndex(value.generation_goal_preset.findData("lower_memory"))
    before = value.plan.request.to_dict()
    value.preview_output_plan()
    proposed = value._output_preview["base"]
    assert proposed["width"] * proposed["height"] <= width * height
    assert value.plan.request.to_dict() == before
    value.apply_best_base()
    assert (value.plan.request.width, value.plan.request.height) == (proposed["width"], proposed["height"])
    for key in ("positive_prompt", "seed", "steps", "sampler", "scheduler", "resources"):
        assert value.plan.request.to_dict().get(key) == before.get(key)
    value.save_to(tmp_path / "small.json"); value.load_from(tmp_path / "small.json")
    assert value.plan.request.width == proposed["width"] and value.plan.request.height == proposed["height"]
    assert value.plan.target_context["output_goal"]["final_width"] == width * 4
    assert value.prepared is None
    value.close()


def test_readiness_zero_free_blocks_submit_until_fresh_prepare_preserving_draft(app, tmp_path, monkeypatch):
    value = dialog(tmp_path)
    value.seed.setText("42")
    memory = {"status": "measured", "available_vram_gib": 0, "total_vram_gib": 16,
              "observed_at": datetime.now(timezone.utc).isoformat()}
    value.adapter = SimpleNamespace(prepare=lambda *a, **k: {"valid": True, "capabilities": {"version": "test"}},
                                    observe_resources=lambda: dict(memory))
    value.safety_ack.setChecked(True)
    before = value.plan.to_dict()
    value.prepare_request(); value._update_actions()
    assert "zero" in value.status.text() and not value.submit_button.isEnabled()
    value.submit_reviewed()
    assert value.receipt is None and value.plan.to_dict() == before
    value._memory_observation["observed_at"] = "2000-01-01T00:00:00Z"
    value._update_actions()
    assert "stale" in value.memory_status.text() and not value.submit_button.isEnabled()
    memory["available_vram_gib"] = 8
    value.prepare_request(); value._update_actions()
    assert value.submit_button.isEnabled() and "unproven" in value.memory_status.text()
    value.save_to(tmp_path / "refresh.json"); value.load_from(tmp_path / "refresh.json")
    assert value.prepared is None and not value.submit_button.isEnabled()
    value.close()


def test_connection_wires_lazy_unavailable_memory_provider_without_inventory(app, tmp_path, monkeypatch):
    from core.generation_execution import GenerationExecutionService, SwarmLocalAdapter
    from core.generation_memory_evidence import GenerationMemoryEvidenceProvider
    def forbidden(*args):
        pytest.fail("Default memory provider must not read history or run calibration")
    monkeypatch.setattr(GenerationExecutionService, "_memory_evidence_history", forbidden)
    monkeypatch.setattr(SwarmLocalAdapter, "probe", lambda self: {
        "healthy": True, "adapter_id": "synthetic", "version": "test", "fingerprint": "synthetic"})
    value = dialog(tmp_path)
    value.check_connection()
    assert isinstance(value.adapter.memory_evidence_provider, GenerationMemoryEvidenceProvider)
    result = value.adapter.memory_evidence_provider({}, {})
    assert result["reason"] == "native_verifier_unavailable" and not result["records"]
    value.save_to(tmp_path / "provider.json"); value.load_from(tmp_path / "provider.json")
    assert "memory_evidence_provider" not in value.plan.to_dict()
    assert value.prepared is None
    value.close()


@pytest.mark.parametrize("changes", [{"observed_at": "2000-01-01T00:00:00Z"},
    {"observed_at": "2999-01-01T00:00:00Z"}, {"status": "unknown"},
    {"total_vram_gib": None}, {"available_vram_gib": float("nan")}])
def test_unusable_observation_never_claims_current_free_memory(changes):
    observation = {"status": "measured", "available_vram_gib": 3.5, "total_vram_gib": 16,
                   "observed_at": datetime.now(timezone.utc).isoformat(), **changes}
    text = GenerationDialog._memory_observation_text(observation)
    assert "3.50 GiB" not in text and "unproven" in text


def test_memory_observation_is_invalidated_by_draft_or_connection_change(app, tmp_path):
    value = dialog(tmp_path)
    value.adapter = SimpleNamespace()
    value._memory_observation_plan_digest = value.plan.digest
    value._memory_observation_adapter = value.adapter
    value.memory_status.setText("Synthetic retained observation")
    value._update_actions()
    assert value.memory_status.text() == "Synthetic retained observation"
    value.positive.setPlainText("Changed request")
    assert "No current observation" in value.memory_status.text()
    value._memory_observation_plan_digest = value.plan.digest
    value.memory_status.setText("Synthetic retained observation")
    value._connection_changed()
    assert "No current observation" in value.memory_status.text()
    value.save_to(tmp_path / "changed.json"); value.close()


def test_final_goal_preview_apply_base_save_reopen_and_prepare_block(app, tmp_path):
    value = dialog(tmp_path)
    assert "output_goal" not in value.plan.target_context
    value.output_preset.setCurrentIndex(value.output_preset.findData("custom"))
    value.final_width.setValue(2048)
    value.final_height.setValue(1152)
    value.output_preference.setCurrentIndex(value.output_preference.findData("faithful"))
    assert value.plan.request.width is None
    goal = value.plan.target_context["output_goal"]
    assert (goal["final_width"], goal["final_height"], goal["detail_preference"]) == (2048, 1152, "faithful")
    value.preview_output_plan()
    recommended = value._output_preview
    assert recommended["model_evidence"] == "verified_family"
    assert recommended["base"]["width"] * recommended["base"]["height"] <= 1024 * 1024
    assert recommended["vram"]["evidence"] == "unknown"
    assert not recommended["can_execute"]
    value.apply_best_base()
    base = (value.plan.request.width, value.plan.request.height)
    assert base[0] * 1152 == base[1] * 2048
    assert base[0] * base[1] <= recommended["base"]["width"] * recommended["base"]["height"]
    assert value.plan.target_context["output_goal"]["final_width"] == 2048
    assert value.plan.target_context["output_plan"] == {
        "schema_id": "collectigen.output-plan.v1", "kind": "faithful_resize",
        "base_width": base[0], "base_height": base[1],
        "final_width": 2048, "final_height": 1152,
        "filter": "lanczos", "reviewed": True}
    assert value._output_followup_blocker() == ""
    assert "resize with Lanczos" in value.output_summary.text()
    assert "does not invent detail" in value.output_summary.text()
    calls = []
    class Adapter:
        def prepare(self, plan, binding, registry, source_current):
            calls.append(plan.to_dict())
            return {"valid": False}
    value.adapter = Adapter()
    value.seed.setText("1")
    value.prepare_request()
    assert calls
    path = tmp_path / "output-plan.json"
    value.save_to(path)
    value.load_from(path)
    assert value.plan.target_context["output_goal"]["final_height"] == 1152
    assert value.final_width.value() == 2048
    assert value.final_height.value() == 1152
    assert value._output_followup_blocker() == ""
    value.close()


def test_model_change_invalidates_recommendation_but_preserves_final_goal(app, tmp_path):
    value = dialog(tmp_path)
    value.output_preset.setCurrentIndex(3)
    value.preview_output_plan(); value.apply_best_base()
    assert "recommendation" in value.plan.target_context["output_goal"]
    value.model_hash.setText("b" * 64)
    assert "recommendation" not in value.plan.target_context["output_goal"]
    assert value.plan.target_context["output_goal"]["final_width"] == 1216
    assert value._output_preview is None
    value.close()


def test_generative_followup_remains_blocked_without_qualified_stage(app, tmp_path):
    value = dialog(tmp_path)
    value.output_preset.setCurrentIndex(value.output_preset.findData("custom"))
    value.final_width.setValue(2048); value.final_height.setValue(1152)
    value.output_preference.setCurrentIndex(value.output_preference.findData("generative"))
    value.preview_output_plan(); value.apply_best_base()
    assert "output_plan" not in value.plan.target_context
    assert "No executable final-size stage" in value._output_followup_blocker()
    value.close()


def test_bound_refinement_keeps_two_diffusion_passes_small_and_exact_final(app, tmp_path):
    from test_generation_refinement import caps
    value = dialog(tmp_path)
    value.binding["family"] = "sdxl"
    value.adapter = SimpleNamespace(capabilities=caps())
    value.output_preset.setCurrentIndex(value.output_preset.findData("custom"))
    value.final_width.setValue(2048); value.final_height.setValue(1152)
    value.output_preference.setCurrentIndex(value.output_preference.findData("generative"))
    value.preview_output_plan(); value.apply_best_base()
    pipeline = value.plan.target_context["output_plan"]
    assert pipeline["kind"] == "generative_refine"
    assert pipeline["base_width"] * pipeline["base_height"] <= 1024 ** 2
    assert (pipeline["refine_width"], pipeline["refine_height"]) == (pipeline["base_width"], pipeline["base_height"])
    assert (pipeline["final_width"], pipeline["final_height"]) == (2048, 1152)
    assert not value._output_followup_blocker()
    summary = value.output_summary.text()
    assert "second detail pass" in summary
    assert "strength 0.25" in summary
    assert "10 effective steps" in summary
    assert "Lanczos" in summary
    assert "does not invent detail" not in summary
    value.close()


def test_faithful_resize_refuses_upscale_task_and_keeps_goal(app, tmp_path):
    value = dialog(tmp_path)
    value.plan = value.plan.revise({"stages": [GenerationStage(
        kind="first_pass", label="Synthetic upscale", extras={"image_task": "upscale"}).to_dict()]},
        source="test")
    value.output_preset.setCurrentIndex(value.output_preset.findData("custom"))
    value.final_width.setValue(2048); value.final_height.setValue(1152)
    value.preview_output_plan(); value.apply_best_base()
    assert "output_plan" not in value.plan.target_context
    assert value.plan.request.width is None
    assert value.plan.target_context["output_goal"]["final_width"] == 2048
    assert "limited to" in value.status.text()
    value.close()


def test_unverified_or_unknown_model_does_not_invent_family_or_memory_fit(app, tmp_path):
    value = GenerationDialog(SimpleNamespace(), storage_root=tmp_path)
    value._run = lambda key, operation, done: done(operation())
    value.output_preset.setCurrentIndex(1)
    value.preview_output_plan()
    assert value._output_preview["model_evidence"] == "unknown"
    assert value._output_preview["base"] == value._output_preview["final"]
    assert value._output_preview["vram"]["evidence"] == "unknown"
    assert "Peak GPU memory: unknown" in value.output_summary.text()
    value.close()


def test_video_final_goal_survives_reopen_separate_from_native_canvas(app, tmp_path):
    value = VideoGenerationDialog(SimpleNamespace(), Registry(), None, tmp_path,
                                  pinned_wan_resource_id=MODEL)
    value._models.update(transformer=MODEL, text_encoder="sha256:" + "b" * 64,
                         vae="sha256:" + "c" * 64)
    value.positive.setPlainText("Synthetic video")
    value.video_final_width.setValue(1920)
    value.video_final_height.setValue(1056)
    value.preview_video_output_plan()
    assert value._video_output_preview["model_evidence"] == "exact_model"
    assert value._video_output_preview["base"] == {"width": 1280, "height": 704}
    request = value._typed_request(require_runtime=False)
    assert request.extra_fields["output_goal"]["final_width"] == 1920
    reopened = VideoGenerationDialog(SimpleNamespace(), Registry(), None, tmp_path)
    reopened._restore_draft(request)
    assert reopened._loaded_future is None
    assert reopened.video_final_width.value() == 1920
    assert reopened.video_final_height.value() == 1056
    assert "1920" in reopened.video_output_summary.text()
    value._confirm_draft_loss_choice = lambda: "discard"
    value.close(); reopened.close()


def test_arbitrary_video_model_does_not_claim_wan_canvas(app, tmp_path):
    value = VideoGenerationDialog(SimpleNamespace(), Registry(), None, tmp_path)
    value._models["transformer"] = MODEL
    value.video_final_width.setValue(1920); value.video_final_height.setValue(1056)
    value.preview_video_output_plan()
    assert value._video_output_preview["model_evidence"] == "unknown"
    assert value._video_output_preview["base"] == {"width": 1920, "height": 1056}
    value._confirm_draft_loss_choice = lambda: "discard"
    value.close()
