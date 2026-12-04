from dataclasses import replace
import json

import pytest

from core.model_detection import inspect_header_suggestions, review_model_files
from core.model_resource_registry import ModelResourceError, inspect_model_resource, ModelResourceRegistry
from core.model_workspace import ModelWorkspace


def model(path, metadata=None, *, lora=False, byte=1):
    tensors = {"test.lora_down.weight": {"dtype": "F32", "shape": [1, 1], "data_offsets": [0, 4]},
        "test.lora_up.weight": {"dtype": "F32", "shape": [1, 1], "data_offsets": [4, 8]}} if lora else {
        "w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}
    raw = json.dumps({"__metadata__": metadata or {}, **tensors}).encode()
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + bytes([byte]) * (8 if lora else 4))
    headers = []
    inspection = inspect_model_resource(path, header_observer=lambda value: headers.append(inspect_header_suggestions(value)))
    return inspection, headers[0]


def claim(identity, version, *, created="2026-01-01T00:00:00Z", model_id=10):
    return {"authority": "attributed_provider_evidence", "provider": "civitai", "currentness": "stale",
        "source": {"retrieved_at": "2026-09-18T00:00:00Z"},
        "item": {"provider_model_id": model_id, "provider_version_id": version, "role": "LoRA", "base_model": "SDXL",
            "created_at": created, "files": [{"hash_scope": "full_file", "sha256": identity[7:]}]}}


def test_validated_lora_pair_and_embedded_family_are_attributed_suggestions(tmp_path):
    inspection, header = model(tmp_path / "not-an-inference.safetensors", {"ss_base_model_version": "SDXL"}, lora=True)
    result = review_model_files([inspection], {"resources": {}}, headers={inspection.resource_id: header})[inspection.resource_id]
    assert (result.role, result.family, result.status) == ("lora", "SDXL", "suggested")
    assert any("matrix pairs" in evidence for evidence in result.evidence)
    assert any("Embedded ss_base_model_version" in evidence for evidence in result.evidence)


@pytest.mark.parametrize("architecture,family,role", [
    ("stable-diffusion-xl-v1-base/lora", "SDXL", "lora"),
    ("stable-diffusion-xl-v1-refiner/lora", "SDXL", "lora"),
    ("stable-diffusion-xl-v1/vae", "SDXL", "vae"),
    ("stable-diffusion-xl-turbo-v1/controlnet", "SDXL", "control_model"),
    ("stable-diffusion-xl-v1-base/textual-inversion", "SDXL", "embedding"),
    ("anima-preview/control-net-lllite", "Anima", "control_model"),
])
def test_standardized_architecture_identifiers_are_exact_attributed_claims(tmp_path, architecture, family, role):
    inspection, header = model(tmp_path / "model.safetensors", {"modelspec.architecture": architecture})
    result = review_model_files([inspection], {"resources": {}}, headers={inspection.resource_id: header})[inspection.resource_id]
    assert (result.family, result.role, result.status) == (family, role, "suggested")
    assert any("Identifier mapping: https://github.com/" in evidence for evidence in result.evidence)


@pytest.mark.parametrize("architecture,family", [
    ("stable-diffusion-xl-v1-base", "SDXL"),
    ("stable-diffusion-xl-v1-base/future-component", "SDXL"),
    ("stable-diffusion-xl-v1-base-imposter/lora", ""),
    ("anima-preview/future-component", ""),
])
def test_unqualified_architecture_and_component_do_not_guess_type(tmp_path, architecture, family):
    inspection, header = model(tmp_path / "model.safetensors", {"modelspec.architecture": architecture})
    result = review_model_files([inspection], {"resources": {}}, headers={inspection.resource_id: header})[inspection.resource_id]
    assert (result.family, result.role, result.status) == (family, "", "unknown")


def test_filename_does_not_identify_unknown_model_and_header_mismatch_is_held(tmp_path):
    inspection, header = model(tmp_path / "SDXL-newest-LoRA.safetensors")
    result = review_model_files([inspection], {"resources": {}}, headers={inspection.resource_id: header})[inspection.resource_id]
    assert result.status == "unknown" and not result.role and not result.family
    assert not result.related_versions
    with pytest.raises(ModelResourceError, match="header"):
        review_model_files([inspection], {"resources": {}}, headers={inspection.resource_id: replace(header, header_sha256="changed")})


def test_disagreeing_metadata_and_user_declarations_are_not_auto_assignable(tmp_path):
    inspection, header = model(tmp_path / "model.safetensors", {"modelspec.architecture": "Anima", "ss_base_model_version": "SDXL", "model_type": "lora"})
    result = review_model_files([inspection], {"resources": {inspection.resource_id: {"declarations": [{"role": "checkpoint", "family": "SDXL"}]}}}, headers={inspection.resource_id: header})[inspection.resource_id]
    assert result.status == "conflict" and not result.role and not result.family


def test_exact_duplicate_groups_keep_scanned_and_recorded_paths_without_reading_them(tmp_path, monkeypatch):
    first, header = model(tmp_path / "first.safetensors")
    second, _ = model(tmp_path / "second.safetensors")
    missing = str(tmp_path / "recorded-but-unavailable.safetensors")
    snapshot = {"resources": {first.resource_id: {"locations": [{"path": str(first.path)}, {"path": missing}]}}}
    monkeypatch.setattr(type(tmp_path), "read_bytes", lambda *_: pytest.fail("Implicit location read"))
    result = review_model_files([first, second], snapshot)[first.resource_id]
    assert result.duplicate and len(result.scanned_copies) == 2 and missing in result.recorded_copies
    assert first.path.exists() and second.path.exists()


def test_same_provider_version_variants_and_earlier_versions_stay_distinct(tmp_path):
    current, _ = model(tmp_path / "current.safetensors", byte=1)
    old, _ = model(tmp_path / "older.safetensors", byte=2)
    variant, _ = model(tmp_path / "variant.safetensors", byte=3)
    snapshot = {"resources": {
        current.resource_id: {"provider_evidence": [claim(current.resource_id, 2, created="2026-02-01T00:00:00Z")]},
        old.resource_id: {"provider_evidence": [claim(old.resource_id, 1)]},
        variant.resource_id: {"provider_evidence": [claim(variant.resource_id, 2, created="2026-02-01T00:00:00Z")]},
    }}
    result = review_model_files([current], snapshot)[current.resource_id]
    assert result.status == "suggested" and not result.duplicate
    assert any("Earlier recorded provider version" in value for value in result.related_versions)
    assert any("Different file or variant" in value for value in result.related_versions)
    assert all("not an upgrade recommendation" in value for value in result.related_versions)


def test_unqualified_hash_and_unknown_dates_do_not_invent_version_chronology(tmp_path):
    first, _ = model(tmp_path / "first.safetensors", byte=1)
    second, _ = model(tmp_path / "second.safetensors", byte=2)
    first_claim, second_claim = claim(first.resource_id, 1, created="unknown"), claim(second.resource_id, 2)
    snapshot = {"resources": {first.resource_id: {"provider_evidence": [first_claim]}, second.resource_id: {"provider_evidence": [second_claim]}}}
    result = review_model_files([first], snapshot)[first.resource_id]
    assert "chronology unknown" in result.related_versions[0]
    first_claim["item"]["files"][0]["hash_scope"] = "partial_file"
    result = review_model_files([first], snapshot)[first.resource_id]
    assert not result.related_versions and result.status == "unknown"


def test_evidence_budget_and_cancellation_hold_partial_suggestions(tmp_path, monkeypatch):
    first, header = model(tmp_path / "first.safetensors", {"modelspec.base_model": "SDXL", "model_type": "lora"})
    snapshot = {"resources": {first.resource_id: {"provider_evidence": [claim(first.resource_id, 1)]}}}
    monkeypatch.setattr("core.model_detection.MAX_CLAIMS", 0)
    result = review_model_files([first], snapshot, headers={first.resource_id: header})[first.resource_id]
    assert result.status == "unknown" and not result.version_scope_complete
    with pytest.raises(InterruptedError): review_model_files([first], snapshot, should_cancel=lambda: True)


def test_folder_collects_small_header_suggestions_once_and_detection_is_read_only(tmp_path, monkeypatch):
    root = tmp_path / "models"; root.mkdir()
    model(root / "one.safetensors", {"ss_base_model_version": "Anima", "model_type": "checkpoint"})
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    workspace = ModelWorkspace(registry)
    preview = workspace.preview_folder(root, collect_detection=True)
    monkeypatch.setattr("core.model_workspace.inspect_model_resource", lambda *_args, **_kwargs: pytest.fail("Repeated hash"))
    result = workspace.detect_preview(preview)
    assert next(iter(result.values())).family == "Anima"
    assert not registry.path.exists()
    registry._save({"schema_version": 1, "resources": {}, "future": "changed"}, preview.registry_token)
    with pytest.raises(ModelResourceError, match="changed"): workspace.detect_preview(preview)
