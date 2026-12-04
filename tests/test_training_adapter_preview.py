from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import tomllib

import pytest

from core.training_adapter_preview import (
    SdScriptsSdxlLoraPreviewService, SdxlLoraRecipe, verified_adapter_image_path,
)
from training_adapter_fixtures import adapter_package


def test_verified_package_proposal_preserves_exact_authority_and_is_read_only(tmp_path):
    result, registry, base = adapter_package(tmp_path, update_config={"caption_prefix_policy":"trigger", "trigger_term":"zxhero"})
    original = {path: path.read_bytes() for path in result.destination.rglob("*") if path.is_file()}
    original[registry.path] = registry.path.read_bytes()
    original[base] = base.read_bytes()
    service = SdScriptsSdxlLoraPreviewService()
    preview = service.preview(result.verification, registry)
    assert not preview.execution_ready
    assert preview.base_status == "identity_verified"
    assert json.loads(preview.manifest_json) == result.verification.manifest
    assert all(path.read_bytes() == value for path, value in original.items())
    assert set(path for path in result.destination.rglob("*") if path.is_file()) == set(original) - {registry.path, base}
    proposal = tomllib.loads(preview.configuration_toml)
    assert proposal["network_module"] == "networks.lora" and proposal["network_train_unet_only"] is True
    assert proposal["save_model_as"] == "safetensors" and proposal["save_precision"] == "fp16"
    assert proposal["max_data_loader_n_workers"] == 0 and proposal["persistent_data_loader_workers"] is False
    assert "max_token_length" not in proposal and "output_dir" not in proposal and "dataset_config" not in proposal
    assert "zxhero" not in preview.configuration_toml and "zxhero" not in preview.dataset_json
    assert all(item.caption.count("zxhero") == 1 for item in preview.images)
    assert len(preview.images) == 2
    assert {r.code for r in preview.requirements} >= {"geometry_unverified", "tokenizers_unverified", "output_process_unqualified", "machine_fit_unmeasured"}
    assert service.preview(result.verification, registry).fingerprint == preview.fingerprint
    assert service.preview(result.verification, registry, SdxlLoraRecipe(rank=64)).fingerprint != preview.fingerprint


def test_selected_package_image_view_refuses_changed_missing_or_foreign_artifacts(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    image = preview.images[0]
    target = result.destination / image.image_path
    assert verified_adapter_image_path(result.verification, preview, image) == target
    with pytest.raises(ValueError, match="Choose an image"):
        verified_adapter_image_path(result.verification, preview,
                                    replace(image, stable_id="not selected"))
    original = target.read_bytes()
    target.write_bytes(original + b"changed")
    with pytest.raises(ValueError, match="changed"):
        verified_adapter_image_path(result.verification, preview, image)
    target.unlink()
    with pytest.raises(ValueError, match="missing or unavailable"):
        verified_adapter_image_path(result.verification, preview, image)


def test_selected_image_view_preserves_cancellation(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    with pytest.raises(InterruptedError, match="cancelled"):
        verified_adapter_image_path(result.verification, preview, preview.images[0],
                                    should_cancel=lambda: True)


def test_selected_image_view_refuses_changed_exact_caption(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    image = preview.images[0]
    caption = result.destination / image.caption_path
    caption.write_bytes(caption.read_bytes() + b"different")
    with pytest.raises(ValueError, match="image or caption changed"):
        verified_adapter_image_path(result.verification, preview, image)


@pytest.mark.parametrize("precision,expected", [("bf16","bf16"),("fp16","fp16"),("float32","no")])
def test_compute_and_output_precisions_are_independent(tmp_path, precision, expected):
    result, registry, _ = adapter_package(tmp_path, update_config={"precision":precision})
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry, SdxlLoraRecipe(output_precision="float"))
    proposal = tomllib.loads(preview.configuration_toml)
    assert proposal["mixed_precision"] == expected and proposal["save_precision"] == "float"


@pytest.mark.parametrize("updates", [{"rank":True},{"rank":0},{"alpha":float("nan")},{"alpha":33}, {"gradient_checkpointing":1}, {"output_precision":"pickle"},{"schema_version":2}])
def test_recipe_rejects_unbounded_or_ambiguous_settings(updates):
    with pytest.raises(ValueError):
        replace(SdxlLoraRecipe(), **updates).validate()
    with pytest.raises(ValueError):
        SdxlLoraRecipe.from_dict({"custom_network_module":"arbitrary"})


def test_missing_base_is_an_honest_hold_and_never_guessed(tmp_path):
    result, registry, base = adapter_package(tmp_path)
    base.unlink()
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    assert preview.base_status == "unavailable" and not preview.base_path
    assert "base_unavailable" in {item.code for item in preview.requirements}
    assert "pretrained_model_name_or_path" not in tomllib.loads(preview.configuration_toml)


def test_other_training_methods_remain_manual_and_do_not_resolve_models(tmp_path, monkeypatch):
    result, registry, _ = adapter_package(tmp_path, update_config={"output_kind":"full_fine_tune"})
    monkeypatch.setattr(registry,"resolve",lambda *a,**k:pytest.fail("Unsupported method must not inspect a base"))
    with pytest.raises(ValueError,match="ordinary LoRA only"):
        SdScriptsSdxlLoraPreviewService().preview(result.verification,registry)


@pytest.mark.parametrize("change_base", [False, True])
def test_changed_package_and_changed_base_during_preview_are_held(tmp_path, monkeypatch, change_base):
    result, registry, base = adapter_package(tmp_path)
    image = result.destination / result.verification.manifest["package_plan"]["items"][0]["image_path"]
    original = registry.resolve
    def changing(*args, **kwargs):
        resolved = original(*args, **kwargs)
        (base if change_base else image).write_bytes(b"changed during verification")
        return resolved
    monkeypatch.setattr(registry, "resolve", changing)
    with pytest.raises(ValueError, match="changed during"):
        SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    monkeypatch.setattr(registry, "resolve", original)
    if not change_base:
        with pytest.raises(ValueError, match="failed verification"):
            SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)


@pytest.mark.parametrize("change", ["disappeared", "registry entry changed"])
def test_stale_base_evidence_refuses_sdxl_preview(tmp_path, monkeypatch, change):
    from core.model_resource_registry import inspect_model_resource

    result, registry, base = adapter_package(tmp_path)
    resolve = registry.resolve

    def changed(*args, **kwargs):
        resolved = resolve(*args, **kwargs)
        if change == "disappeared":
            base.unlink()
        else:
            alternate = tmp_path / "alternate.safetensors"
            alternate.write_bytes(base.read_bytes())
            registry.attach_verified_location(
                resolved.resource_id, inspect_model_resource(alternate),
                expected_registry=registry.snapshot()[1],
            )
        return resolved

    monkeypatch.setattr(registry, "resolve", changed)
    with pytest.raises(ValueError, match=f"base model {change}"):
        SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)


def test_cancellation_and_unsafe_expected_paths_never_resolve_a_model(tmp_path, monkeypatch):
    result, registry, _ = adapter_package(tmp_path)
    monkeypatch.setattr(registry, "resolve", lambda *a, **k: pytest.fail("Model resolution must not start"))
    with pytest.raises(InterruptedError):
        SdScriptsSdxlLoraPreviewService().preview(result.verification, registry, should_cancel=lambda: True)
    manifest = deepcopy(result.verification.manifest)
    manifest["artifacts"][0]["path"] = "../outside-private-file"
    with pytest.raises(ValueError, match="unsafe path"):
        SdScriptsSdxlLoraPreviewService().preview(replace(result.verification, manifest=manifest), registry)


@pytest.mark.parametrize("phase", [
    "Verifying the exact training package",
    "Verifying the exact registered base model",
])
def test_progress_cancellation_skips_next_verification(tmp_path, monkeypatch, phase):
    from core.training_package import TrainingPackageService

    result, registry, _ = adapter_package(tmp_path)
    cancelled = False

    def progress(_done, _total, message):
        nonlocal cancelled
        if message == phase:
            cancelled = True

    def unexpected_call(*args, **kwargs):
        pytest.fail("Cancellation at progress must skip the next verification")

    if phase == "Verifying the exact training package":
        monkeypatch.setattr(TrainingPackageService, "verify", unexpected_call)
    else:
        monkeypatch.setattr(registry, "resolve", unexpected_call)
    with pytest.raises(InterruptedError):
        SdScriptsSdxlLoraPreviewService().preview(
            result.verification, registry, progress=progress, should_cancel=lambda: cancelled)
    assert cancelled


def test_forged_cached_verification_does_not_replace_live_package_verification(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    wrong = replace(result.verification, package_fingerprint="a"*64)
    with pytest.raises(ValueError, match="changed or failed"):
        SdScriptsSdxlLoraPreviewService().preview(wrong, registry)
    partial = deepcopy(result.verification.manifest)
    partial["artifacts"] = partial["artifacts"][:1]
    with pytest.raises(ValueError, match="cached package inventory"):
        SdScriptsSdxlLoraPreviewService().preview(replace(result.verification, manifest=partial), registry)


def test_real_package_roles_are_preserved_without_training_on_evaluation_images(tmp_path):
    result, registry, _ = adapter_package(tmp_path,count=4,roles=("training","validation","holdout","excluded"))
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification,registry)
    assert {image.role for image in preview.images} == {"training","validation","holdout"}
    assert len(preview.excluded_ids) == 1
    directory = Path(json.loads(preview.dataset_json)["datasets"][0]["subsets"][0]["image_dir"])
    actual_images = {path.relative_to(result.destination).as_posix() for path in directory.iterdir() if path.suffix != ".txt"}
    assert actual_images == {item.image_path for item in preview.images if item.role == "training"}


def test_every_neutral_field_has_a_disposition_and_manifest_evidence_is_retained(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    neutral = result.verification.manifest["training_configuration"]
    expected = {f"{section}.{key}" for section, value in neutral.items() if isinstance(value, dict) for key in value}
    expected.add("schema_version")
    assert expected <= {row.field for row in preview.settings}
    assert json.loads(preview.manifest_json)["candidate_plan"]["permission_review"]["status"] == "proceed"
    assert "local" not in json.loads(preview.manifest_json)["lineage"]


def test_large_projection_retains_roles_and_bounds_renderable_inventory(tmp_path):
    # Package byte verification has its own real-file tests. Exercise the pure
    # post-verification projection at scale without generating 10,000 images.
    from core.training_configuration import TrainingConfiguration
    from core.model_resource_registry import ResourceResolution
    result, registry, _ = adapter_package(tmp_path)
    manifest = deepcopy(result.verification.manifest)
    template = manifest["package_plan"]["items"][0]
    manifest["package_plan"]["items"] = [dict(template, stable_id=f"synthetic-{n}", role="validation" if n%5 == 0 else "training") for n in range(10_000)]
    preview = SdScriptsSdxlLoraPreviewService._build_verified(replace(result.verification,manifest=manifest),
        TrainingConfiguration.from_dict(manifest["training_configuration"]), ResourceResolution("unregistered",reason="Synthetic scale fixture"), SdxlLoraRecipe())
    assert len(preview.images) == 10_000
    assert sum(image.role == "training" for image in preview.images) == 8_000
    assert "evaluation_roles_unavailable" in {r.code for r in preview.requirements}
    subset = json.loads(preview.dataset_json)["datasets"][0]["subsets"][0]
    assert Path(subset["image_dir"]).parts[-2:] == ("images", "training")
