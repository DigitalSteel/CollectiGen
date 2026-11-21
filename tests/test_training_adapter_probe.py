from __future__ import annotations

import json
import tomllib
from copy import deepcopy
from dataclasses import replace

import pytest
from PIL import Image

from core import ImageRecord, LibraryImageIdentity, TagDatabase
from core.training_candidate_selection import (
    CandidateOverride, TrainingCandidateSelectionService, TrainingGoal,
    TrainingPermissionDisposition,
)
from tools.training_adapter_probe import fingerprint, preview_manifest


@pytest.fixture
def candidate_plan(tmp_path):
    images = []
    identities = {}
    for index in range(4):
        image = tmp_path / f"synthetic-{index}.png"
        Image.new("RGB", (768 + index, 896), (index * 30, 40, 80)).save(image)
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ["hero", f"pose_{index}", "blue striped shirt"]
        record.modified = True
        record.save_sidecar(force=True)
        images.append(image)
        identities[image] = LibraryImageIdentity("synthetic", image.name)
    service = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))
    plan = service.plan(images, TrainingGoal("Teach a synthetic hero", kind="character", base_model_id="sha256:" + "a" * 64), identities=identities)
    plan = service.apply_overrides(plan, {
        plan.candidates[0].stable_id: CandidateOverride("include", "Synthetic training role.", "training"),
        plan.candidates[1].stable_id: CandidateOverride("include", "Synthetic validation role.", "validation"),
        plan.candidates[2].stable_id: CandidateOverride("include", "Synthetic held-out role.", "holdout"),
        plan.candidates[3].stable_id: CandidateOverride("exclude", "Synthetic exclusion."),
    })
    return service.apply_permission_disposition(plan, TrainingPermissionDisposition("proceed", "Synthetic source scope only.", True))


@pytest.mark.parametrize("adapter", ["sd-scripts", "onetrainer"])
@pytest.mark.parametrize("precision", ["bf16", "fp16", "float32"])
def test_actual_neutral_manifest_survives_loss_aware_round_trip(candidate_plan, adapter, precision):
    config = replace(candidate_plan.configuration, precision=precision, repeats=3, epochs=2, caption_prefix_policy="trigger_and_class", trigger_term="zxhero", class_term="person", override_reason="Synthetic translation comparison.")
    manifest = replace(candidate_plan, configuration=config).to_manifest_dict()
    original = deepcopy(manifest)
    result = preview_manifest(manifest, adapter)
    parsed = tomllib.loads(result["serialized_configuration"]) if adapter == "sd-scripts" else json.loads(result["serialized_configuration"])
    assert parsed == result["configuration_fragment"]
    dataset = json.loads(result["serialized_dataset"])
    assert dataset == ({"datasets": [result["dataset_fragment"]]} if adapter == "sd-scripts" else result["dataset_fragment"])
    assert manifest == original == result["neutral_manifest"]
    assert result["neutral_manifest_sha256"] == fingerprint(original)
    assert not result["execution_ready"] and not result["trainer_parser_checked"]
    assert "no_crop_requires_exact_trainer_bucket_geometry_verification" in result["held"]
    assert "tokenizer_semantics_require_measurement" in result["held"]
    assert result["dispositions"]["captions.prefix_policy"]["status"] == "retained"
    # Trigger/class terms are already owned by the package renderer; never
    # silently apply another trainer caption prefix or erase the source audit.
    assert "zxhero" not in result["serialized_configuration"] + result["serialized_dataset"]
    assert set(result["dispositions"]) == {
        f"{section}.{field}" if isinstance(value, dict) else section
        for section, value in manifest["training_configuration"].items()
        for field in (value if isinstance(value, dict) else (None,))
    }


@pytest.mark.parametrize("adapter", ["sd-scripts", "onetrainer"])
def test_split_exclusions_and_unknown_evidence_never_disappear(candidate_plan, adapter):
    manifest = candidate_plan.to_manifest_dict()
    manifest["future_evidence"] = {"raw": "untouched Ω \\ quoted \" value", "revision": 99}
    before = deepcopy(manifest)
    result = preview_manifest(manifest, adapter)
    for role in ("training", "validation", "holdout"):
        assert result["role_identities"][role] == [row["stable_id"] for row in manifest["candidates"] if row["decision"] == "include" and row["role"] == role]
        assert len(result["role_identities"][role]) == 1
    assert "validation" not in result["serialized_dataset"]
    assert "holdout" not in result["serialized_dataset"]
    assert "evaluation_roles_retained_separately_not_sent_to_training" in result["held"]
    result["neutral_manifest"]["future_evidence"]["revision"] = 0
    assert manifest == before


@pytest.mark.parametrize("adapter", ["sd-scripts", "onetrainer"])
@pytest.mark.parametrize("change", [{"target_model_family": "Anima"}, {"output_kind": "embedding"}, {"target_model_version": "unverified-revision"}])
def test_unverified_family_method_or_revision_does_not_emit_sdxl_settings(candidate_plan, adapter, change):
    config = replace(candidate_plan.configuration, **change, override_reason="Synthetic unsupported target.")
    manifest = replace(candidate_plan, configuration=config).to_manifest_dict()
    result = preview_manifest(manifest, adapter)
    assert result["configuration_fragment"] == {}
    assert result["dataset_fragment"] == {}
    assert not result["execution_ready"]
    assert result["neutral_manifest"] == manifest


@pytest.mark.parametrize("adapter", ["sd-scripts", "onetrainer"])
def test_unknown_neutral_config_is_rejected_before_lossy_translation(candidate_plan, adapter):
    manifest = candidate_plan.to_manifest_dict()
    manifest["training_configuration"]["optimization_request"]["new_setting"] = 7
    with pytest.raises(ValueError, match="unsupported or inconsistent"):
        preview_manifest(manifest, adapter)


def test_no_upscale_and_seed_are_not_claimed_equivalent(candidate_plan):
    config = replace(candidate_plan.configuration, bucket_policy="square", override_reason="Synthetic square configuration.")
    manifest = replace(candidate_plan, configuration=config).to_manifest_dict()
    assert "sd_scripts_no_upscale_requires_bucket_mode" in preview_manifest(manifest, "sd-scripts")["held"]
    ot = preview_manifest(manifest, "onetrainer")
    assert "onetrainer_native_no_upscale_equivalence_unverified" in ot["held"]
    assert ot["dispositions"]["optimization_request.seed"]["status"] == "approximated"
    assert ot["configuration_fragment"]["__version"] == 11
    assert ot["dataset_fragment"]["concepts"][0]["__version"] == 2


def test_onetrainer_native_concepts_and_output_defaults_are_explicitly_held(candidate_plan):
    result = preview_manifest(candidate_plan.to_manifest_dict(), "onetrainer")
    config = json.loads(result["serialized_configuration"])
    assert config["concepts"] == result["dataset_fragment"]["concepts"]
    assert config["training_method"] == "LORA"
    assert "output_format_and_output_dtype_require_explicit_recipe" in result["held"]
    assert "output_model_format" not in config and "output_dtype" not in config
    assert not result["execution_ready"]
    assert result["dispositions"]["expected_output.kind"]["status"] == "approximated"


def test_research_probe_does_not_offer_execution_or_filesystem_inputs():
    # This boundary is intentionally smaller than an adapter: no runtime,
    # network, path reads, commands, or model imports can enter the probe.
    import ast
    import inspect
    import tools.training_adapter_probe as probe

    tree = ast.parse(inspect.getsource(probe))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert imported == {"__future__", "hashlib", "json", "copy", "typing", "core.training_configuration"}
    assert not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"open", "exec", "eval", "__import__"} for node in ast.walk(tree))
