from __future__ import annotations

from dataclasses import replace
import hashlib
import json

import pytest

from core.annotation import ImageAnnotation
from core.model_workflow_guidance import (
    BASELINE_PATH, GenerationAdapterAvailability, GenerationConfigurationRecommendation,
    GuidanceRequest, MachineCapabilityProfile, ModelWorkflowGuidanceService,
    ModelWorkflowKnowledgeError, ResourceBinding, validate_catalog,
)


SDXL = "stabilityai/sdxl-base-1.0"
ANIMA = "circlestone-labs/anima-base-v1.0"
KREA = "krea/krea-2-raw"
WAN = "wan-ai/wan2.2-ti2v-5b"
ADAPTER = ("collectigen.sd-scripts-sdxl-lora-preview", 2)
MODEL_ID = "sha256:" + "a" * 64
TEXT_ENCODER_ID = "sha256:" + "b" * 64
VAE_ID = "pack-sha256:" + "c" * 64
GENERATION_ADAPTER = GenerationAdapterAvailability(
    "collectigen.swarmui.t2i.v1", 1, "synthetic-runtime-v1", "f" * 64,
)


def machine(**changes):
    return replace(MachineCapabilityProfile(
        cpu_threads=16, ram_gib=64, gpu_name="Synthetic GPU", gpu_backend="cuda",
        gpu_vram_gib=24, free_storage_gib=200, competing_gpu_jobs=0,
        observed_at="2026-09-14T12:00:00+00:00", evidence="detected",
        current_fingerprint="hardware-a",
    ), **changes)


def registry(family="SDXL"):
    return {"schema_version": 1, "resources": {MODEL_ID: {
        "identity": {"resource_id": MODEL_ID}, "locations": [], "lineage": [],
        "declarations": [{"role": "checkpoint", "family": family}],
    }}}


def request(target=SDXL, kind="character"):
    return GuidanceRequest("Teach the same confirmed synthetic character", kind, target, "balanced", MODEL_ID)


def test_public_companion_projection_is_pure_explicit_and_carries_catalog_claims(monkeypatch):
    from pathlib import Path
    service = ModelWorkflowGuidanceService()
    monkeypatch.setattr(Path, "stat", lambda *a, **k: pytest.fail("Loaded projection must not inspect files"))
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("Loaded projection must not read files"))
    projected = service.companion_projection(ANIMA, "training")
    assert projected.known and projected.target_id == ANIMA
    assert len(projected.requirements) == 2 and projected.sources and projected.catalog_fingerprint
    assert all(not requirement.accepted_sha256 for requirement in projected.requirements)
    assert all(row.availability == "missing" and row.compatibility == "not_assessed" for row in projected.assessments)
    empty = service.companion_projection(SDXL, "generation")
    assert empty.known and not empty.requirements
    unknown = service.companion_projection("", "generation")
    assert not unknown.known and not unknown.requirements and not unknown.sources


def test_public_companion_projection_reuses_typed_binding_assessment():
    service = ModelWorkflowGuidanceService()
    projection = service.companion_projection(ANIMA, "training",
        bindings=(ResourceBinding("text_encoder", MODEL_ID),), registry_snapshot=registry())
    assert projection.assessments[0].availability == "declaration_mismatch"
    assert not projection.assessments[0].ready
    with pytest.raises(ModelWorkflowKnowledgeError):
        service.companion_projection(ANIMA, "generation", bindings=("invented",))
    with pytest.raises(ModelWorkflowKnowledgeError):
        service.companion_projection(ANIMA, "unknown")


def test_baseline_is_dated_primary_source_version_aware_and_separates_states():
    service = ModelWorkflowGuidanceService()
    assert service.catalog["as_of"] == "2026-09-15"
    assert {row["id"] for row in service.targets()} == {SDXL, ANIMA, KREA, WAN}
    assert all(row["sources"] and all(source["url"].startswith("https://") for source in row["sources"]) for row in service.targets())
    assert next(row for row in service.targets() if row["id"] == KREA)["variant"] == "raw-training-base"
    plan = service.recommend(request(), machine(), registry_snapshot=registry(), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,))
    assert (plan.catalog_status, plan.adapter_status, plan.machine_status) == ("current", "tested_adapter", "ready_after_preflight")
    assert plan.can_apply
    assert "Teach the same confirmed synthetic character" in plan.configuration.recommendation_scope
    assert "quality" in " ".join(plan.limitations).casefold()


def test_generation_recommendation_is_a_deliberate_patch_and_requires_exact_runtime_identity():
    service = ModelWorkflowGuidanceService()
    request_value = GuidanceRequest(
        "Create a synthetic studio portrait", "character", SDXL, "balanced", MODEL_ID,
        workflow_kind="generation",
    )
    preview = service.recommend(
        request_value, machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,),
    )
    assert preview.can_apply and not preview.can_run
    assert preview.configuration is None
    assert preview.generation_configuration.request_changes() == {
        "width": 1024, "height": 1024, "steps": 20,
    }
    assert dict(preview.generation_configuration.setting_evidence)["steps"] == "collectigen_neutral_default"
    assert {
        "generation_adapter_unavailable", "generation_runtime_setting_required",
    } <= {issue.code for issue in preview.issues}

    current = GenerationConfigurationRecommendation.from_request(
        width=896, height=1152, steps=28, cfg_scale=6.5,
        sampler="synthetic-sampler", scheduler="synthetic-scheduler",
    )
    ready = service.recommend(
        request_value, machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,),
        available_generation_adapters=(GENERATION_ADAPTER,),
        current_generation_configuration=current,
    )
    assert ready.adapter_status == "tested_adapter"
    assert ready.machine_status == "not_ready"
    assert ready.can_apply and not ready.can_run
    assert "generation_resources_unmeasured" in {issue.code for issue in ready.issues}
    assert ready.generation_configuration.request_changes() == {
        "width": 896, "height": 1152, "steps": 28, "cfg_scale": 6.5,
        "sampler": "synthetic-sampler", "scheduler": "synthetic-scheduler",
    }
    assert ready.preserved_generation_configuration is current
    assert dict(ready.generation_configuration.setting_evidence)["steps"] == "user_preserved"


def test_current_generation_request_distinguishes_explicit_clear_from_unset_recommendation():
    current = GenerationConfigurationRecommendation.from_request(
        width=768, height=768, steps=24, cfg_scale=None, sampler="", scheduler="",
    )
    assert current.request_changes()["cfg_scale"] is None
    assert current.request_changes()["sampler"] == ""
    assert current.request_changes()["scheduler"] == ""


def test_typed_companions_distinguish_selection_verification_and_catalog_compatibility(tmp_path):
    service = ModelWorkflowGuidanceService()
    missing = service.recommend(request(ANIMA), machine(), registry_snapshot=registry("Anima"))
    assert {item.slot for item in missing.companion_assessments} == {"text_encoder", "vae"}
    assert all(item.availability == "missing" and item.blocking for item in missing.companion_assessments)

    payload = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    anima = next(item for item in payload["records"] if item["id"] == ANIMA)
    for requirement, digest in zip(anima["companion_requirements"], ("b" * 64, "pack-sha256:" + "c" * 64)):
        requirement["compatibility_status"] = "documented"
        requirement["revision"] = "synthetic-r1"
        requirement["accepted_sha256"] = [digest]
    catalog = tmp_path / "typed-catalog.json"
    catalog.write_text(json.dumps(payload), encoding="utf-8")
    snapshot = registry("Anima")
    snapshot["resources"].update({
        TEXT_ENCODER_ID: {
            "identity": {"resource_id": TEXT_ENCODER_ID}, "locations": [], "lineage": [],
            "declarations": [{"role": "text_encoder", "family": "Qwen3", "version": "synthetic-r1"}],
        },
        VAE_ID: {
            "identity": {"resource_id": VAE_ID}, "locations": [], "lineage": [],
            "declarations": [{"role": "vae", "family": "Qwen-Image", "version": "synthetic-r1"}],
        },
    })
    selected = GuidanceRequest(
        "Teach the same confirmed synthetic character", "character", ANIMA, "balanced", MODEL_ID,
        resource_bindings=(
            ResourceBinding("text_encoder", TEXT_ENCODER_ID), ResourceBinding("vae", VAE_ID),
        ),
    )
    plan = ModelWorkflowGuidanceService(catalog).recommend(
        selected, machine(), registry_snapshot=snapshot,
        verified_resource_ids=(MODEL_ID, TEXT_ENCODER_ID, VAE_ID),
    )
    assert all(item.ready for item in plan.companion_assessments)
    assert not any(issue.code.startswith("companion_") for issue in plan.issues)
    assert plan.configuration.to_dict()["model_guidance"] == plan.resource_binding_evidence()
    assert {item["resource_id"] for item in plan.configuration.to_dict()["model_guidance"]["bindings"]} == {
        TEXT_ENCODER_ID, VAE_ID,
    }

    snapshot["resources"][TEXT_ENCODER_ID]["declarations"][0]["version"] = "wrong-r2"
    wrong_version = ModelWorkflowGuidanceService(catalog).recommend(
        selected, machine(), registry_snapshot=snapshot,
        verified_resource_ids=(MODEL_ID, TEXT_ENCODER_ID, VAE_ID),
    )
    text_encoder = next(item for item in wrong_version.companion_assessments if item.slot == "text_encoder")
    assert text_encoder.availability == "declaration_mismatch" and text_encoder.blocking
    snapshot["resources"][TEXT_ENCODER_ID]["declarations"][0]["version"] = "synthetic-r1"
    snapshot["resources"][VAE_ID]["declarations"][0]["family"] = "Different VAE"
    mismatch = ModelWorkflowGuidanceService(catalog).recommend(
        selected, machine(), registry_snapshot=snapshot,
        verified_resource_ids=(MODEL_ID, TEXT_ENCODER_ID, VAE_ID),
    )
    vae = next(item for item in mismatch.companion_assessments if item.slot == "vae")
    assert vae.availability == "declaration_mismatch" and vae.blocking


def test_same_confirmed_facts_produce_distinct_versioned_profiles_without_mutation():
    service = ModelWorkflowGuidanceService()
    annotation = ImageAnnotation.from_dict({
        "sdxl_tags": ["solo", "blue eyes", "red coat"],
        "plain_language": ["A solitary figure in a red coat stands beneath cool light."],
    }, "synthetic.png")
    before = annotation.to_dict()
    sdxl = service.recommend(request(), machine()).caption_profile
    anima = service.recommend(request(ANIMA), machine()).caption_profile
    assert sdxl is not None and anima is not None
    first = service.project_confirmed_caption(
        service.recommend(request(), machine()), annotation,
    )
    second = service.project_confirmed_caption(
        service.recommend(request(ANIMA), machine()), annotation,
    )
    assert first != second
    assert "solitary figure" not in first.casefold()
    assert "solitary figure" in second.casefold()
    assert annotation.to_dict() == before
    assert (sdxl.profile_id, sdxl.version) == ("collectigen.sdxl.tags-only", 6)
    assert (anima.profile_id, anima.version) == ("research.trn02.anima-base-v1.0-mixed", 6)


@pytest.mark.parametrize(
    ("profile", "code"),
    [
        (machine(gpu_backend="cpu", gpu_name="", gpu_vram_gib=None), "gpu_unavailable"),
        (machine(gpu_backend="unknown", gpu_vram_gib=None), "backend_unknown"),
        (machine(gpu_vram_gib=6), "vram_low"),
        (machine(free_storage_gib=2), "storage_low"),
        (machine(ram_gib=8), "ram_low"),
    ],
)
def test_unsupported_or_insufficient_machine_stays_honest(profile, code):
    plan = ModelWorkflowGuidanceService().recommend(
        request(), profile, registry_snapshot=registry(), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,),
    )
    assert code in {issue.code for issue in plan.issues}
    assert plan.machine_status == "not_ready"
    assert plan.can_apply
    assert not plan.can_run


def test_high_and_constrained_gpu_receive_different_explained_configurations():
    service = ModelWorkflowGuidanceService()
    high = service.recommend(request(), machine(gpu_vram_gib=32))
    constrained = service.recommend(request(), machine(gpu_vram_gib=10))
    assert (high.configuration.batch_size, high.configuration.gradient_accumulation, high.configuration.precision) == (4, 1, "bf16")
    assert (constrained.configuration.batch_size, constrained.configuration.gradient_accumulation, constrained.configuration.precision) == (1, 4, "fp16")
    reason = next(item.reason for item in high.recommended_configuration.recommendations if item.field == "batch_size")
    assert "VRAM" in reason


def test_competing_job_and_stale_measurement_are_cautions_not_quality_evidence():
    plan = ModelWorkflowGuidanceService().recommend(
        request(), machine(competing_gpu_jobs=2, measurement_fingerprint="hardware-old"),
        registry_snapshot=registry(), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,),
    )
    assert {"competing_jobs", "measurement_stale"} <= {issue.code for issue in plan.issues}
    assert plan.can_apply
    assert not plan.can_run
    assert "quality" in plan.explanation.casefold()


def test_registered_name_is_not_ready_without_fresh_exact_identity_or_adapter():
    service = ModelWorkflowGuidanceService()
    plan = service.recommend(request(), machine(), registry_snapshot=registry())
    assert {"model_recheck_required", "adapter_unavailable"} <= {issue.code for issue in plan.issues}
    mismatch = service.recommend(request(), machine(), registry_snapshot=registry("Anima"), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,))
    assert "exact_model_missing" in {issue.code for issue in mismatch.issues}


def test_anima_krea_and_video_never_inherit_sdxl_adapter_readiness():
    service = ModelWorkflowGuidanceService()
    anima = service.recommend(request(ANIMA), machine(), registry_snapshot=registry("Anima"), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,))
    krea = service.recommend(request(KREA), machine(), registry_snapshot=registry("Krea 2"), verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,))
    video = service.recommend(GuidanceRequest("Create a short synthetic clip", "video", WAN), machine())
    assert anima.adapter_status == krea.adapter_status == "unavailable"
    assert (anima.recommended_configuration.target_resolution,
            anima.recommended_configuration.batch_size,
            anima.recommended_configuration.gradient_accumulation,
            anima.recommended_configuration.learning_rate) == (256, 1, 1, 2e-5)
    assert "adapter_unavailable" in {issue.code for issue in anima.issues}
    assert "adapter_unavailable" in {issue.code for issue in krea.issues}
    assert video.configuration is None and "video_contract" in {issue.code for issue in video.issues}
    assert not video.can_apply


def test_anima_guidance_uses_known_planned_scope_for_native_step_gate():
    service=ModelWorkflowGuidanceService()
    novice=service.recommend(request(ANIMA),machine(),image_count=201,
        registry_snapshot=registry("Anima"),verified_resource_ids=(MODEL_ID,))
    assert novice.planned_image_upper_bound==201
    assert (novice.recommended_configuration.epochs,
            novice.recommended_configuration.gradient_accumulation)==(9,1)
    assert "upper bound" in next(item.reason for item in novice.recommended_configuration.recommendations
                                 if item.field=="gradient_accumulation")
    assert replace(novice,machine_status="ready_after_preflight").can_run
    too_large=service.recommend(request(ANIMA),machine(),image_count=16_001,
        registry_snapshot=registry("Anima"),verified_resource_ids=(MODEL_ID,))
    assert too_large.can_apply and not replace(too_large,machine_status="ready_after_preflight").can_run
    assert "native_training_settings_incompatible" in {issue.code for issue in too_large.issues}
    unknown=service.recommend(request(ANIMA),machine(),image_count=0)
    assert unknown.planned_image_upper_bound is None
    assert unknown.recommended_configuration.epochs==10
    with pytest.raises(ModelWorkflowKnowledgeError,match="bounded planned-image"):
        service.recommend(request(ANIMA),machine(),image_count=50_001)


def test_native_incompatible_expert_stays_available_for_manual_handoff_but_not_run():
    service = ModelWorkflowGuidanceService()
    original = service.recommend(request(), machine(), registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,), available_adapters=(ADAPTER,)).configuration
    expert = replace(original, target_resolution=1536, override_reason="External settings")
    plan = service.recommend(request(), machine(), current_configuration=expert,
        registry_snapshot=registry(), verified_resource_ids=(MODEL_ID,),
        available_adapters=(ADAPTER,))
    assert plan.configuration == expert and plan.can_apply
    assert not plan.can_run
    assert "native_training_settings_incompatible" in {issue.code for issue in plan.issues}


def test_target_or_existing_configuration_version_mismatch_is_not_silently_substituted():
    service = ModelWorkflowGuidanceService()
    with pytest.raises(ModelWorkflowKnowledgeError, match="exact target"):
        service.recommend(request("unknown/model"), machine())
    original = service.recommend(request(), machine()).configuration
    edited = replace(original, target_model_version="0.9", batch_size=3, override_reason="Keep the reviewed older setup.")
    plan = service.recommend(request(), machine(), current_configuration=edited)
    assert plan.configuration.target_model_version == "1.0"
    assert plan.preserved_configuration is edited
    assert "preserved_target_mismatch" in {issue.code for issue in plan.issues}
    invalid = replace(original, batch_size=0)
    invalid_plan = service.recommend(request(), machine(), current_configuration=invalid)
    assert not invalid_plan.can_apply


def test_goal_text_is_retained_in_the_exact_recommendation_scope():
    service = ModelWorkflowGuidanceService()
    first = service.recommend(GuidanceRequest("Teach the blue coat", "character", SDXL), machine())
    second = service.recommend(GuidanceRequest("Teach the red boots", "character", SDXL), machine())
    assert first.configuration.recommendation_scope != second.configuration.recommendation_scope
    assert "blue coat" in first.configuration.recommendation_scope
    assert "red boots" in second.configuration.recommendation_scope


def test_validated_update_preserves_notes_unknown_fields_and_rejects_stale_or_conflicting_evidence(tmp_path):
    current = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    current["records"][0]["user_notes"] = "Keep my reviewed note."
    current["records"][0]["future_extension"] = {"keep": True}
    current["records"][0]["recipe"]["future_recipe_field"] = {"keep": "recipe"}
    current["records"][0]["generation_recipe"]["future_generation_field"] = ["keep"]
    current["records"][0]["generation_recipe"]["configuration"]["future_setting"] = 7
    current["records"][1]["companion_requirements"][0]["future_companion_field"] = True
    incoming = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    incoming["catalog_version"] = 2
    incoming["as_of"] = "2026-09-15"
    incoming["records"][0]["sources"][0]["checked_on"] = "2026-09-15"
    incoming["records"][0]["summary"] = "Updated public summary."
    preview = ModelWorkflowGuidanceService.preview_update(current, incoming)
    merged = preview.payload["records"][0]
    assert preview.changed
    assert merged["summary"] == "Updated public summary."
    assert merged["user_notes"] == "Keep my reviewed note."
    assert merged["future_extension"] == {"keep": True}
    assert merged["recipe"]["future_recipe_field"] == {"keep": "recipe"}
    assert merged["generation_recipe"]["future_generation_field"] == ["keep"]
    assert merged["generation_recipe"]["configuration"]["future_setting"] == 7
    anima_merged = next(item for item in preview.payload["records"] if item["id"] == ANIMA)
    assert anima_merged["companion_requirements"][0]["future_companion_field"] is True
    stale = json.loads(json.dumps(incoming)); stale["records"][0]["sources"][0]["checked_on"] = "2026-09-13"
    assert "Ignored stale update" in ModelWorkflowGuidanceService.preview_update(current, stale).issues[0]
    conflict = json.loads(json.dumps(current)); conflict["records"][0]["summary"] = "Same-date conflict"
    assert "conflicting same-date" in ModelWorkflowGuidanceService.preview_update(current, conflict).issues[0]

    local = tmp_path / "catalog.json"; update = tmp_path / "update.json"
    local.write_text(json.dumps(current), encoding="utf-8")
    update.write_text(json.dumps(incoming), encoding="utf-8")
    digest = hashlib.sha256(local.read_bytes()).hexdigest()
    local.write_text(json.dumps({**current, "reviewer": "changed"}), encoding="utf-8")
    with pytest.raises(ModelWorkflowKnowledgeError, match="changed after preview"):
        ModelWorkflowGuidanceService.apply_update(local, update, expected_local_sha256=digest)


def test_first_update_uses_user_overlay_and_source_stale_guard(tmp_path):
    source = tmp_path / "update.json"
    overlay = tmp_path / "user" / "model_workflow_knowledge.json"
    incoming = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    incoming["records"].append({
        "id": "example/new-public-model", "family": "Example", "version": "1",
        "variant": "base", "modality": "image", "goal_kinds": ["concept"],
        "catalog_status": "investigation_only", "license": "Example test license",
        "summary": "A synthetic public catalog update fixture.",
        "sources": [{"url": "https://example.invalid/model", "kind": "official_model_card",
                     "applicable_revision": "fixture-1", "revision_status": "immutable_revision",
                     "checked_on": "2026-09-14"}],
        "recipe": None, "limitations": ["Synthetic fixture only."],
    })
    incoming["catalog_version"] = 2
    source.write_text(json.dumps(incoming), encoding="utf-8")
    baseline_before = BASELINE_PATH.read_bytes()
    service = ModelWorkflowGuidanceService(update_path=overlay)
    preview = service.preview_update_file(source)
    catalog_token = service.catalog_write_token()
    source_token = service.source_file_fingerprint(source)
    source.write_text(json.dumps({**incoming, "reviewer": "changed after preview"}), encoding="utf-8")
    with pytest.raises(ModelWorkflowKnowledgeError, match="update file changed"):
        service.apply_update_file(source, expected_catalog_sha256=catalog_token, expected_incoming_sha256=source_token)
    source.write_text(json.dumps(incoming), encoding="utf-8")
    result = service.apply_update_file(
        source, expected_catalog_sha256=catalog_token,
        expected_incoming_sha256=service.source_file_fingerprint(source),
    )
    assert result.changed and overlay.exists()
    assert BASELINE_PATH.read_bytes() == baseline_before
    receipts = list(overlay.with_name(overlay.name + ".recovery").glob("*.recovery.json"))
    assert len(receipts) == 1
    assert json.loads(receipts[0].read_text(encoding="utf-8"))["status"] == "applied"


def test_interrupted_catalog_publication_requires_recovery_then_refreshes_unchanged_retry(tmp_path, monkeypatch):
    import core.model_workflow_guidance as module
    payload = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    payload["catalog_version"] += 1
    source = tmp_path / "incoming.json"; source.write_text(json.dumps(payload), encoding="utf-8")
    service = ModelWorkflowGuidanceService(update_path=tmp_path / "user" / "catalog.json")
    atomic = module.atomic_verified_bytes
    def interrupted(path, data, *, label):
        if label == "Model-workflow recovery receipt finalize": raise OSError("synthetic finalize failure")
        return atomic(path, data, label=label)
    monkeypatch.setattr(module, "atomic_verified_bytes", interrupted)
    with pytest.raises(OSError, match="finalize"):
        service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
            expected_incoming_sha256=service.source_file_fingerprint(source))
    monkeypatch.setattr(module, "atomic_verified_bytes", atomic)
    with pytest.raises(ModelWorkflowKnowledgeError, match="[Rr]ecover"):
        service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
            expected_incoming_sha256=service.source_file_fingerprint(source))
    outcome = service.reconcile_update()
    assert outcome.status == "applied"
    assert service.catalog["catalog_version"] == payload["catalog_version"]
    retry = service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
        expected_incoming_sha256=service.source_file_fingerprint(source))
    assert not retry.changed and service.catalog["catalog_version"] == payload["catalog_version"]


def test_missing_overlay_rejects_baseline_change_after_preview(tmp_path):
    baseline = tmp_path / "baseline.json"
    overlay = tmp_path / "user" / "knowledge.json"
    incoming = tmp_path / "incoming.json"
    baseline.write_bytes(BASELINE_PATH.read_bytes())
    incoming.write_bytes(BASELINE_PATH.read_bytes())
    service = ModelWorkflowGuidanceService(baseline, update_path=overlay)
    expected_catalog = service.catalog_write_token()
    expected_incoming = service.source_file_fingerprint(incoming)

    changed = json.loads(baseline.read_text(encoding="utf-8"))
    changed["user_notes"] = "changed during preview"
    baseline.write_text(json.dumps(changed), encoding="utf-8")

    with pytest.raises(ModelWorkflowKnowledgeError, match="local catalog changed"):
        service.apply_update_file(
            incoming,
            expected_catalog_sha256=expected_catalog,
            expected_incoming_sha256=expected_incoming,
        )
    assert not overlay.exists()


def recovery_fixture(tmp_path, *, existing=False):
    from copy import deepcopy
    baseline = tmp_path / "baseline.json"; baseline.write_bytes(BASELINE_PATH.read_bytes())
    payload = json.loads(baseline.read_text(encoding="utf-8"))
    payload["catalog_version"] += 1
    record = deepcopy(payload["records"][0]); record["id"] = "synthetic/recovery-target"
    payload["records"].append(record)
    source = tmp_path / "incoming.json"; source.write_text(json.dumps(payload), encoding="utf-8")
    overlay = tmp_path / "user" / "catalog.json"
    if existing:
        overlay.parent.mkdir(); overlay.write_bytes(baseline.read_bytes())
    return ModelWorkflowGuidanceService(baseline, update_path=overlay), source, payload


def interrupt_update(service, source, monkeypatch, phase):
    import core.model_workflow_guidance as module
    atomic = module.atomic_verified_bytes
    def interrupted(path, data, *, label):
        if phase == "before" and label == "Model-workflow knowledge update":
            raise OSError("synthetic before publication")
        result = atomic(path, data, label=label)
        if ((phase == "after" and label == "Model-workflow knowledge update")
                or (phase == "finalize" and label == "Model-workflow recovery receipt finalize")):
            raise OSError("synthetic after publication")
        return result
    # Finalization failure must leave its receipt prepared, not finalize first.
    def fail_finalize(path, data, *, label):
        if label == "Model-workflow recovery receipt finalize": raise OSError("synthetic finalize")
        return atomic(path, data, label=label)
    with monkeypatch.context() as patch:
        patch.setattr(module, "atomic_verified_bytes", fail_finalize if phase == "finalize" else interrupted)
        with pytest.raises(OSError):
            service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
                expected_incoming_sha256=service.source_file_fingerprint(source))
    return next(service.update_path.with_name(service.update_path.name + ".recovery").glob("*.recovery.json"))


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("phase", ["before", "after", "finalize"])
def test_catalog_recovery_classifies_exact_outcome_and_reopens(tmp_path, monkeypatch, existing, phase):
    service, source, payload = recovery_fixture(tmp_path, existing=existing)
    before = service.update_path.read_bytes() if existing else None
    receipt = interrupt_update(service, source, monkeypatch, phase)
    details = json.loads(receipt.read_text(encoding="utf-8"))
    assert details["before_exists"] is existing
    details["future_receipt_evidence"] = {"keep": [1, 2]}
    receipt.write_text(json.dumps(details), encoding="utf-8")
    disk_before = service.update_path.read_bytes() if service.update_path.exists() else None
    reopened = ModelWorkflowGuidanceService(service.baseline_path, update_path=service.update_path)
    state = reopened.update_recovery_state()
    expected = "unchanged" if phase == "before" else "applied"
    assert state.pending and state.status == expected
    outcome = reopened.reconcile_update()
    assert outcome.status == expected and not outcome.pending
    assert (service.update_path.read_bytes() if service.update_path.exists() else None) == disk_before
    assert reopened.catalog["catalog_version"] == payload["catalog_version"] - (phase == "before")
    assert json.loads(receipt.read_text(encoding="utf-8"))["future_receipt_evidence"] == {"keep": [1, 2]}
    assert not ModelWorkflowGuidanceService(service.baseline_path, update_path=service.update_path).update_recovery_state().pending
    if phase == "before": assert disk_before == before


@pytest.mark.parametrize("change", ["malformed", "unknown_schema", "wrong_path", "changed_before", "newer_target", "multiple", "legacy_absence", "changed_baseline"])
def test_uncertain_catalog_recovery_preserves_all_bytes(tmp_path, monkeypatch, change):
    service, source, _ = recovery_fixture(tmp_path)
    receipt = interrupt_update(service, source, monkeypatch, "before" if change in {"legacy_absence", "changed_baseline"} else "finalize")
    value = json.loads(receipt.read_text(encoding="utf-8"))
    if change == "malformed": receipt.write_text("{", encoding="utf-8")
    elif change == "unknown_schema": value["schema_version"] = 9
    elif change == "wrong_path": value["before"] = "../outside.json"
    elif change == "changed_before": (receipt.parent / value["before"]).write_text("{}", encoding="utf-8")
    elif change == "newer_target":
        latest = json.loads(service.update_path.read_text(encoding="utf-8"))
        latest["future_user_evidence"] = {"retain": "newer"}
        service.update_path.write_text(json.dumps(latest), encoding="utf-8")
    elif change == "multiple": (receipt.parent / "conflicting.recovery.json").write_text(json.dumps(value), encoding="utf-8")
    elif change == "legacy_absence": value.pop("before_exists")
    elif change == "changed_baseline":
        baseline = json.loads(service.baseline_path.read_text(encoding="utf-8")); baseline["future"] = "changed"
        service.baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
    if change in {"unknown_schema", "wrong_path", "legacy_absence"}: receipt.write_text(json.dumps(value), encoding="utf-8")
    retained = {path: path.read_bytes() for path in tmp_path.rglob("*.json")}
    assert service.update_recovery_state().status == "uncertain"
    assert service.reconcile_update().status == "uncertain"
    with pytest.raises(ModelWorkflowKnowledgeError, match="Recover"):
        service.preview_update_file(source)
    assert retained == {path: path.read_bytes() for path in tmp_path.rglob("*.json")}


def test_catalog_unchanged_retry_reloads_external_current_and_keeps_unknown_facts(tmp_path):
    service, source, payload = recovery_fixture(tmp_path, existing=True)
    payload["future_root"] = {"keep": True}
    payload["records"][0]["user_notes"] = "Retain local knowledge"
    payload["records"][0]["future"] = ["retained"]
    service.update_path.write_text(json.dumps(payload), encoding="utf-8")
    source.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ModelWorkflowKnowledgeError, match="Reload"):
        service.preview_update_file(source)
    result = service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
        expected_incoming_sha256=service.source_file_fingerprint(source))
    assert not result.changed and service.catalog == payload
    assert service.reconcile_update().status == "current"


def test_catalog_recovery_bounds_receipts_and_refuses_redirect_before_read(tmp_path, monkeypatch):
    import core.model_workflow_guidance as module
    service, source, _ = recovery_fixture(tmp_path)
    receipt = interrupt_update(service, source, monkeypatch, "before")
    monkeypatch.setattr(module, "MAX_RECOVERY_RECEIPTS", 0)
    assert "limit" in service.update_recovery_state().summary
    monkeypatch.setattr(module, "MAX_RECOVERY_RECEIPTS", 64)
    guard = module._assert_unredirected
    def redirected(path):
        if path == receipt.parent: raise module.ModelResourceError("Synthetic redirected recovery folder")
        return guard(path)
    monkeypatch.setattr(module, "_assert_unredirected", redirected)
    assert "redirected" in service.reconcile_update().summary


def test_newer_catalog_during_receipt_finalize_is_preserved_and_requires_reload(tmp_path, monkeypatch):
    import core.model_workflow_guidance as module
    service, source, payload = recovery_fixture(tmp_path)
    atomic = module.atomic_verified_bytes
    newer = {**payload, "future_user_evidence": "Retain the independent newer state"}
    def changed(path, data, *, label):
        atomic(path, data, label=label)
        if label == "Model-workflow recovery receipt finalize":
            service.update_path.write_text(json.dumps(newer), encoding="utf-8")
    with monkeypatch.context() as patch:
        patch.setattr(module, "atomic_verified_bytes", changed)
        with pytest.raises(ModelWorkflowKnowledgeError, match="changed after publication"):
            service.apply_update_file(source, expected_catalog_sha256=service.catalog_write_token(),
                expected_incoming_sha256=service.source_file_fingerprint(source))
    with pytest.raises(ModelWorkflowKnowledgeError, match="Reload"):
        service.require_current_catalog()
    before = service.update_path.read_bytes()
    assert service.reconcile_update().status == "current"
    assert service.catalog == newer and service.update_path.read_bytes() == before


def test_catalog_validation_rejects_missing_sources_and_future_schema():
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    value["schema_version"] = 2
    with pytest.raises(ModelWorkflowKnowledgeError, match="schema"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8")); value["records"][0]["sources"] = []
    with pytest.raises(ModelWorkflowKnowledgeError, match="source"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8")); value["records"][0]["recipe"]["resolution"] = "1024"
    with pytest.raises(ModelWorkflowKnowledgeError, match="recipe"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    value["records"][1]["companion_requirements"].append(
        dict(value["records"][1]["companion_requirements"][0])
    )
    with pytest.raises(ModelWorkflowKnowledgeError, match="duplicated"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    value["records"][0]["generation_recipe"]["configuration"]["width"] = 1025
    with pytest.raises(ModelWorkflowKnowledgeError, match="width"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    value["records"][0]["generation_recipe"]["minimum_vram_gib"] = 8
    with pytest.raises(ModelWorkflowKnowledgeError, match="Unmeasured"):
        validate_catalog(value)
    value = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    requirement = value["records"][1]["companion_requirements"][0]
    requirement["compatibility_status"] = "documented"
    requirement["accepted_sha256"] = ["b" * 64]
    with pytest.raises(ModelWorkflowKnowledgeError, match="exact revision"):
        validate_catalog(value)


def test_shipped_baseline_has_no_write_authority():
    service = ModelWorkflowGuidanceService()
    assert service.update_path is None
    with pytest.raises(ModelWorkflowKnowledgeError, match="shipped baseline"):
        service.apply_update_file(
            BASELINE_PATH, expected_catalog_sha256=service.catalog_write_token(),
            expected_incoming_sha256=service.source_file_fingerprint(BASELINE_PATH),
        )
