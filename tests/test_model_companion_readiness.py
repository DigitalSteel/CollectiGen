"""Synthetic readiness boundaries; no live catalog overrides or model assets."""
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from core import model_companion_readiness as readiness
from core import training_anima as anima
from core.model_cache import ModelCacheService
from core.model_companion_readiness import (CompanionChoice, CompanionReadinessRequest, CompanionReadinessService,
    CompanionAcquisitionHandoff, validate_companion_acquisition)
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_workflow_guidance import ModelWorkflowGuidanceService


def model(path, payload=1, *, embedded=False):
    names = ["weight"] + ([f"net.llm_adapter.blocks.{i}.weight" for i in range(100)] if embedded else [])
    header = {name: {"dtype": "F32", "shape": [1], "data_offsets": [i * 4, (i + 1) * 4]} for i, name in enumerate(names)}
    raw = json.dumps(header).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + bytes([payload]) * (4 * len(names)))
    return inspect_model_resource(path)


def rig(tmp_path, monkeypatch, *, embedded=True, guidance=False):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    choices = []
    for index, (slot, role, family, constant) in enumerate((
            ("main", "unet", "Anima", "BASE_ID"), ("text_encoder", "text_encoder", "Qwen3", "QWEN_ID"),
            ("vae", "vae", "Qwen-Image", "VAE_ID"))):
        inspection = model(tmp_path / "archive" / (slot + ".safetensors"), index + 1, embedded=slot == "main" and embedded)
        registry.register(inspection, role=role, family=family, expected_registry=registry.snapshot()[1])
        monkeypatch.setattr(anima, constant, inspection.resource_id)
        choices.append(CompanionChoice(slot, inspection.resource_id, str(inspection.path), role, family))
    request = CompanionReadinessRequest(anima.BASE_ID, "training", anima.RESOURCE_PROFILE_ID,
        anima.RESOURCE_ADAPTER_ID, anima.SOURCE_REVISION, tuple(choices))
    service = CompanionReadinessService(registry, guidance=ModelWorkflowGuidanceService() if guidance else None)
    return registry, request, service


def verify(service, request, **kwargs):
    return service.verify(request, expected_registry=service.registry.snapshot()[1], **kwargs)


def test_exact_planned_profile_is_opt_in_and_never_grants_registration_or_readiness(tmp_path, monkeypatch):
    _, request, _ = rig(tmp_path, monkeypatch)
    registry = ModelResourceRegistry(tmp_path / "unregistered" / "models.json")
    service = CompanionReadinessService(registry)
    snapshot, token = registry.snapshot()
    assert not any(row.adapter_id for row in service.available_profiles(snapshot, request.main_resource_id))
    planned = service.available_profiles(snapshot, request.main_resource_id, allow_planned=True)
    exact = [row for row in planned if row.adapter_id]
    assert len(exact) == 1 and exact[0].applicability == "exact_profile_unverified"
    assert exact[0].adapter_id == request.adapter_id and exact[0].adapter_version == request.adapter_version
    assert not any(row.adapter_id for row in service.available_profiles(snapshot, "sha256:" + "f" * 64, allow_planned=True))
    monkeypatch.setattr(registry, "resolve", lambda *args, **kwargs: pytest.fail("Unregistered planning must not read models"))
    report = service.verify(request, expected_registry=token)
    assert report.held and report.qualification == "unknown" and not report.can_prepare and not report.ready_to_run
    assert all(row.verification == "not_checked" for row in report.rows)
    with pytest.raises(ModelResourceError): service.requirements(report)
    assert registry.snapshot() == (snapshot, token) and not registry.path.exists()


def test_profiles_and_projection_are_pure_and_never_infer_family_admission(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch, guidance=True)
    value, token = registry.snapshot()
    monkeypatch.setattr(Path, "stat", lambda *a, **k: pytest.fail("Projection must not inspect paths"))
    monkeypatch.setattr(registry, "resolve", lambda *a, **k: pytest.fail("Projection must not verify files"))
    profiles = service.available_profiles(value, request.main_resource_id)
    assert sum(profile.applicability == "exact_profile_unverified" for profile in profiles) == 1
    assert all(profile.applicability == "unknown" for profile in profiles if not profile.adapter_id)
    report = service.project(request, snapshot=value, registry_token=token)
    assert report.qualification == "unknown" and not report.can_prepare and not report.ready_to_run
    generic = service.project(replace(request, workflow_kind="generation", adapter_id="", adapter_version=""), snapshot=value, registry_token=token)
    assert generic.authority == "catalog_claims" and generic.qualification == "unknown"
    unrelated = service.available_profiles(value, "sha256:" + "f" * 64)
    assert all(profile.applicability == "unknown" for profile in unrelated)


def test_unknown_empty_profile_projects_main_without_fabricated_readiness(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch, guidance=True)
    value, token = registry.snapshot()
    request = CompanionReadinessRequest(request.main_resource_id, target_id="stabilityai/sdxl-base-1.0")
    report = service.project(request, snapshot=value, registry_token=token)
    assert len(report.rows) == 1 and report.rows[0].slot == "main" and report.rows[0].availability == "missing"
    assert not report.can_prepare and report.qualification == "unknown"


def test_training_authority_cannot_leak_into_generation_or_other_version(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    value, token = registry.snapshot()
    for changed in (replace(request, workflow_kind="generation"), replace(request, adapter_version="other"),
                    replace(request, target_id="other"), replace(request, adapter_id="other")):
        report = service.project(changed, snapshot=value, registry_token=token)
        assert report.held and report.qualification == "unknown" and report.authority != "anima_training_resource_contract"


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_exact_anima_set_qualifies_without_packages_runtime_network_or_recency(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    before = registry.path.read_bytes()
    monkeypatch.setattr(anima.AnimaTrainingService, "__init__", lambda *a, **k: pytest.fail("No training service/package construction"))
    report = verify(service, request)
    assert report.qualification == "adapter_qualified" and report.can_prepare and not report.ready_to_run
    assert all(row.verification == "verified" and row.compatibility == "matched" for row in report.rows)
    requirements = service.requirements(report)
    assert len(requirements.resources) == 3
    assert service.resolver()(requirements.adapter_id, requirements.adapter_version, requirements.request_fingerprint) == requirements.resources
    assert registry.path.read_bytes() == before


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
@pytest.mark.parametrize("claim_status,expected", [("documented", "catalog_match"), ("not_assessed", "unknown")])
def test_catalog_hash_match_never_becomes_adapter_qualification(tmp_path, monkeypatch, claim_status, expected):
    registry, request, service = rig(tmp_path, monkeypatch, guidance=True)
    # Loaded catalog claims can carry exact hashes without owning an adapter.
    record = next(row for row in service.guidance.catalog["records"] if row["id"] == anima.RESOURCE_PROFILE_ID)
    for row, choice in zip(record["companion_requirements"], request.choices[1:]):
        row["accepted_sha256"] = [choice.resource_id]
        row["compatibility_status"] = claim_status
    monkeypatch.setattr(service.guidance, "require_current_catalog", lambda: None)
    manual = replace(request, workflow_kind="generation", adapter_id="", adapter_version="")
    report = verify(service, manual)
    assert report.can_prepare and report.qualification == "unknown"
    assert service.requirements(report).qualification == "unknown"
    assert all(row.compatibility == expected for row in report.rows[1:])


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_missing_required_slot_keeps_verified_manual_preparation_unknown(tmp_path, monkeypatch):
    _, request, service = rig(tmp_path, monkeypatch)
    report = verify(service, replace(request, choices=request.choices[:1]))
    assert report.can_prepare and report.qualification == "unknown"
    assert report.rows[1].availability == "missing"
    assert len(service.requirements(report).resources) == 1


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_exact_owner_requires_embedded_adapter_structure(tmp_path, monkeypatch):
    _, request, service = rig(tmp_path, monkeypatch, embedded=False)
    with pytest.raises(anima.AnimaError, match="embedded"):
        verify(service, request)


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_explicit_missing_path_never_falls_back_to_another_registered_copy(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    original = Path(request.choices[1].path)
    alternate = tmp_path / "alternate.safetensors"
    alternate.write_bytes(original.read_bytes())
    registry.register(inspect_model_resource(alternate), role="text_encoder", family="Qwen3", expected_registry=registry.snapshot()[1])
    original.unlink()
    original_open = Path.open
    def no_alternate(path, *args, **kwargs):
        assert path != alternate
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", no_alternate)
    report = verify(service, request)
    assert not report.can_prepare and report.held
    assert next(row for row in report.rows if row.slot == "text_encoder").availability == "unavailable"


def test_protected_choice_blocks_before_any_selected_bytes(tmp_path, monkeypatch):
    registry, request, _ = rig(tmp_path, monkeypatch)
    service = CompanionReadinessService(registry, protected_roots=(request.choices[-1].path,))
    monkeypatch.setattr(registry, "resolve", lambda *a, **k: pytest.fail("No selected bytes before all boundaries pass"))
    with pytest.raises(ModelResourceError, match="separate"):
        verify(service, request)


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
@pytest.mark.parametrize("change", ["registry", "file", "owner", "request_key", "adapter"])
def test_issued_resolver_reconstructs_fresh_owner_set_and_holds_stale_inputs(tmp_path, monkeypatch, change):
    registry, request, service = rig(tmp_path, monkeypatch)
    requirements = service.requirements(verify(service, request))
    if change == "registry":
        with registry._writer():
            value, token = registry.snapshot(); value["workspace"] = {"future": "changed"}; registry._save(value, token)
    elif change == "file":
        Path(request.choices[-1].path).write_bytes(b"changed")
    elif change == "owner":
        monkeypatch.setattr(anima, "SOURCE_SCRIPT_SHA256", "b" * 64)
    elif change == "request_key":
        requirements = replace(requirements, request_fingerprint="f" * 64)
    else:
        requirements = replace(requirements, adapter_version="other")
    with pytest.raises((ModelResourceError, anima.AnimaError)):
        service.resolver()(requirements.adapter_id, requirements.adapter_version, requirements.request_fingerprint)


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_tampered_report_and_stale_catalog_cannot_issue_requirements(tmp_path, monkeypatch):
    _, request, service = rig(tmp_path, monkeypatch, guidance=True)
    report = verify(service, request)
    with pytest.raises(ModelResourceError, match="unchanged"):
        service.requirements(replace(report, request=replace(request, choices=request.choices[:1])))
    service.guidance.catalog["catalog_version"] += 1
    with pytest.raises((ModelResourceError, ValueError)):
        service.requirements(report)


def test_acquisition_handoff_has_exact_slot_scope_without_download_or_query(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    value, token = registry.snapshot()
    report = service.project(replace(request, choices=request.choices[:1]), snapshot=value, registry_token=token)
    handoff = service.acquisition_handoff(report, "vae")
    assert handoff.request == report.request and handoff.expected_resource_ids == (anima.VAE_ID,)
    assert handoff.role == "vae" and handoff.family == "Qwen-Image"
    with pytest.raises(ModelResourceError, match="slot/profile"):
        service.acquisition_handoff(report, "unrelated")


@pytest.mark.parametrize("change", ["short_hash", "other_hash", "wrong_role", "wrong_family", "stale_owner"])
def test_acquisition_guard_holds_wrong_identity_declaration_or_changed_owner(tmp_path, monkeypatch, change):
    registry, request, service = rig(tmp_path, monkeypatch)
    value, token = registry.snapshot()
    handoff = service.acquisition_handoff(service.project(request, snapshot=value, registry_token=token), "vae")
    identity, role, family = anima.VAE_ID, "vae", "Qwen-Image"
    if change == "short_hash":
        identity = "sha256:short"
    elif change == "other_hash":
        identity = "sha256:" + "f" * 64
    elif change == "wrong_role":
        role = "checkpoint"
    elif change == "wrong_family":
        family = "SDXL"
    else:
        monkeypatch.setattr(anima, "SOURCE_REVISION", "changed")
    with pytest.raises(ModelResourceError):
        validate_companion_acquisition(handoff, identity, role=role, family=family)


def test_acquisition_guard_is_pure_and_normalizes_declared_family_aliases(monkeypatch):
    identity = "sha256:" + "a" * 64
    request = CompanionReadinessRequest(identity)
    handoff = CompanionAcquisitionHandoff(request, "vae", "vae", "SDXL", (), "catalog", "catalog_claims")
    monkeypatch.setattr(Path, "stat", lambda *a, **k: pytest.fail("Acquisition guard must not inspect files"))
    assert validate_companion_acquisition(handoff, identity, role="vae", family="SDXL 1.0") == identity
    # Unknown expected IDs allow deliberate exact manual acquisition, not a
    # compatibility assertion. Main identity remains exact even in this state.
    main = replace(handoff, slot="main", role="", family="")
    assert validate_companion_acquisition(main, identity, role="unet", family="Anima") == identity
    with pytest.raises(ModelResourceError, match="main identity"):
        validate_companion_acquisition(main, "sha256:" + "b" * 64)


@pytest.mark.skipif(os.name != "nt", reason="Windows pinned-file verification")
def test_cancellation_stops_verification_and_resolver_before_admission(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    before = registry.path.read_bytes()
    with pytest.raises(InterruptedError):
        verify(service, request, should_cancel=lambda: True)
    requirements = service.requirements(verify(service, request))
    with pytest.raises(InterruptedError):
        service.resolver(should_cancel=lambda: True)(requirements.adapter_id, requirements.adapter_version, requirements.request_fingerprint)
    assert registry.path.read_bytes() == before


@pytest.mark.skipif(os.name != "nt", reason="Windows cache integration")
def test_real_cache_preview_and_apply_reconstruct_qualified_set(tmp_path, monkeypatch):
    registry, request, service = rig(tmp_path, monkeypatch)
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    requirements = service.requirements(verify(service, request))
    resolver = service.resolver()
    calls = []
    def reconstruct(*args):
        calls.append(args)
        return resolver(*args)
    cache = ModelCacheService(registry, requirement_resolver=reconstruct)
    preview = cache.preview_prepare(requirements, expected_registry=registry.snapshot()[1])
    assert all(row.status == "copy" for row in preview.rows)
    result = cache.apply_prepare(preview, confirmed=True)
    assert result.status == "complete" and result.qualification == "adapter_qualified"
    assert len(calls) >= 2 and len(result.bindings) == 3


@pytest.mark.parametrize("change", ["duplicate", "wrong_role", "wrong_main", "extra_slot"])
def test_conflicting_choices_are_rejected_or_held_without_io(tmp_path, monkeypatch, change):
    registry, request, service = rig(tmp_path, monkeypatch)
    value, token = registry.snapshot()
    if change == "duplicate":
        changed = replace(request, choices=request.choices + (request.choices[0],))
    elif change == "wrong_main":
        changed = replace(request, main_resource_id="sha256:" + "f" * 64)
    elif change == "wrong_role":
        changed = replace(request, choices=(replace(request.choices[0], role="checkpoint"), *request.choices[1:]))
    else:
        changed = replace(request, choices=(*request.choices, replace(request.choices[0], slot="extra")))
    if change in ("duplicate", "wrong_main"):
        with pytest.raises(ModelResourceError):
            service.project(changed, snapshot=value, registry_token=token)
    else:
        assert service.project(changed, snapshot=value, registry_token=token).held
