"""Generated package policy references: no installed trainer or private reads."""
from dataclasses import replace
from copy import deepcopy
import json

import pytest

from core import training_package_effects as effects
from core.training_configuration import TrainingConfiguration
from core.training_adapter_preview import SdScriptsSdxlLoraPreviewService
from training_adapter_fixtures import adapter_package


def artifact(size, *, mode="RGB", format_name="PNG", operations=()):
    return {"transform": {"output_dimensions": list(size), "output_mode": mode,
        "output_format": format_name, "operations": list(operations)}}


@pytest.mark.parametrize("size,updates,case,removed,held", [
    ((1024,1024), {}, "aligned", (0,0,0,0), False),
    ((512,768), {}, "small", (0,0,0,0), False),
    ((777,513), {}, "oddlandscape", (4,0,5,1), True),
    ((513,777), {}, "oddportrait", (0,4,1,5), True),
    ((2048,2048), {}, "downscale", (0,0,0,0), False),
    ((512,512), {"allow_upscale":True}, "upscale", (0,0,0,0), False),
    ((1024,1024), {"bucket_policy":"square"}, "square", (0,0,0,0), False),
    ((777,513), {"crop_policy":"center"}, "oddlandscape", (4,0,5,1), True),
])
def test_exact_reference_geometry_is_policy_specific_and_never_selected_pixel_evidence(size, updates, case, removed, held):
    result = effects.assess_image(artifact(size), {"package_caption":"café, {red|blue}, (detail:1.2)"},
        "training", replace(TrainingConfiguration(), **updates))
    assert result.reference_case == case and result.removed_ltrb == removed
    assert (result.status == "held") == held
    assert ("crop_conflict" in result.holds) == (held and not updates)
    assert ("crop_policy_unverified" in result.holds) == (updates.get("crop_policy") == "center")
    assert "prediction only" in result.detail() and "not been run" in result.detail()
    if case == "oddlandscape":
        assert result.conditioning_crop_hw == (2,0)  # Not the actual 4/0 removed pixels.
    if case in {"upscale", "downscale"}:
        assert "Resizing changes pixels" in result.detail()


@pytest.mark.parametrize("size,updates", [
    ((768,896), {}), ((512,512), {}), ((1024,1024), {"allow_upscale":True}),
    ((1024,1024), {"target_resolution":768}), ((512,512), {"bucket_policy":"square"}),
    ((2048,1024), {"bucket_policy":"square"}),
])
def test_unmeasured_geometry_never_infers_or_invents_an_effect(size, updates):
    result = effects.assess_image(artifact(size), {"package_caption":"literal"}, "training",
        replace(TrainingConfiguration(), **updates))
    assert result.status == "held" and result.holds == ("geometry_unmeasured",)
    assert result.resized_wh is result.output_wh is result.removed_ltrb is None


@pytest.mark.parametrize("kwargs,expected", [
    ({"mode":"RGBA"}, {"alpha_loss", "pixels_unmeasured"}),
    ({"mode":"L"}, {"pixels_unmeasured"}),
    ({"format_name":"JPEG"}, {"pixels_unmeasured"}),
    ({"format_name":"WEBP"}, {"pixels_unmeasured"}),
    ({"operations":("preserve_alpha_in_source_bytes",)}, {"alpha_loss"}),
    ({"operations":("preserve_color_profile_in_source_bytes",)}, {"pixels_unmeasured"}),
    ({"operations":("preserve_compatible_color_profile",)}, {"pixels_unmeasured"}),
])
def test_color_format_and_alpha_are_independent_holds(kwargs, expected):
    result = effects.assess_image(artifact((1024,1024), **kwargs), {"package_caption":"literal"}, "training", TrainingConfiguration())
    assert set(result.holds) == expected and result.status == "held"


def test_no_upscale_policy_checks_each_axis_and_alpha_never_inherits_package_consent():
    assert effects.policy_holds(input_wh=(512,768), resized_wh=(1024,512), removed_ltrb=(0,0,0,0),
        crop_policy="none", allow_upscale=False, has_alpha=True) == ("upscale_conflict", "alpha_loss")
    assert effects.policy_holds(input_wh=(512,768), resized_wh=(1024,512), removed_ltrb=(1,2,3,4),
        crop_policy="center", allow_upscale=True, has_alpha=True) == ("alpha_loss",)


@pytest.mark.parametrize("text,changes", [("literal",False),("café, {red|blue}",False),("\ufefffirst",False),
    (" first ",True),("first\nsecond",True),("first\rsecond",True),("",True)])
def test_caption_reference_respects_one_line_trimming_bom_and_literals(text, changes):
    result = effects.assess_image(artifact((1024,1024)), {"package_caption":text}, "training", TrainingConfiguration())
    assert ("caption_change" in result.holds) == changes


@pytest.mark.parametrize("role", ["validation", "holdout"])
def test_evaluation_roles_are_not_assessed_as_training_inputs(role):
    result = effects.assess_image(artifact((777,513), mode="RGBA"), {"package_caption":"literal"}, role, TrainingConfiguration())
    assert result.status == "not_training" and not result.holds and not result.reference_case


def test_verified_package_binds_exact_effect_pairs_roles_policy_and_profile_without_writes(tmp_path, monkeypatch):
    specs = (("RGB", (1024,1024), "PNG"), ("RGB", (777,513), "PNG"),
        ("RGBA", (513,777), "PNG"), ("RGBA", (512,768), "PNG"), ("RGB", (512,768), "PNG"))
    result, registry, _ = adapter_package(tmp_path, count=5, image_specs=specs,
        roles=("training", "training", "training", "validation", "holdout"))
    snapshot = {p:p.read_bytes() for p in result.destination.rglob("*") if p.is_file()}
    service = SdScriptsSdxlLoraPreviewService()
    preview = service.preview(result.verification, registry)
    by_size = {(item.role, item.width, item.height):item for item in preview.images}
    assert by_size["training",1024,1024].effects.status == "reference_match"
    assert by_size["training",777,513].effects.holds == ("crop_conflict",)
    assert set(by_size["training",513,777].effects.holds) == {"crop_conflict", "alpha_loss", "pixels_unmeasured"}
    assert all(item.effects.status == "not_training" for item in preview.images if item.role != "training")
    assert preview.image_effects_profile_sha256 == effects.profile_sha256()
    assert json.loads(preview.manifest_json) == result.verification.manifest and not preview.execution_ready
    assert snapshot == {p:p.read_bytes() for p in result.destination.rglob("*") if p.is_file()}
    assert {r.code for r in preview.requirements} >= {"geometry_unverified", "image_policy_crop_conflict", "image_policy_alpha_loss"}
    artifacts = {item["path"]:item for item in result.verification.manifest["artifacts"]}
    for item in preview.images:
        assert item.image_sha256 == artifacts[item.image_path]["sha256"]
        assert item.caption_sha256 == artifacts[item.caption_path]["sha256"]
        assert item.caption == artifacts[item.caption_path]["package_caption"]
    monkeypatch.setattr(effects, "profile_sha256", lambda: "b" * 64)
    assert service.preview(result.verification, registry).fingerprint != preview.fingerprint


def test_cancellation_during_projection_cannot_return_partial_effects(tmp_path):
    from core.model_resource_registry import ResourceResolution
    from core.training_adapter_preview import SdxlLoraRecipe
    result, _, _ = adapter_package(tmp_path)
    calls = []
    def cancel():
        calls.append(True)
        return len(calls) == 2
    with pytest.raises(InterruptedError):
        SdScriptsSdxlLoraPreviewService._build_verified(result.verification,
            TrainingConfiguration.from_dict(result.verification.manifest["training_configuration"]),
            ResourceResolution("unregistered", reason="Generated fixture"), SdxlLoraRecipe(), cancel)


def test_preview_explicitly_retains_reference_dataset_controls(tmp_path):
    result, registry, _ = adapter_package(tmp_path)
    preview = SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)
    dataset = json.loads(preview.dataset_json)["datasets"][0]
    assert dataset["bucket_reso_steps"] == 64 and dataset["validation_split"] == 0.0
    subset = dataset["subsets"][0]
    assert subset["caption_extension"] == ".txt" and subset["alpha_mask"] is False
    assert subset["caption_dropout_rate"] == subset["caption_tag_dropout_rate"] == 0.0
    assert subset["cache_info"] is subset["is_reg"] is subset["enable_wildcard"] is False
    assert not any(value is None for value in subset.values())


def test_package_mutation_during_effect_projection_revokes_preview(tmp_path, monkeypatch):
    result, registry, _ = adapter_package(tmp_path)
    path = result.destination / result.verification.manifest["package_plan"]["items"][0]["caption_path"]
    original = effects.assess_image
    def mutate(*args):
        value = original(*args)
        path.write_bytes(b"generated changed caption\n")
        return value
    monkeypatch.setattr(effects, "assess_image", mutate)
    with pytest.raises(ValueError, match="changed during preview"):
        SdScriptsSdxlLoraPreviewService().preview(result.verification, registry)


def test_fifty_thousand_effects_remain_bounded_and_preserve_role_scope(tmp_path):
    from core.model_resource_registry import ResourceResolution
    from core.training_adapter_preview import SdxlLoraRecipe
    result, _, _ = adapter_package(tmp_path)
    manifest = deepcopy(result.verification.manifest)
    # Pure projection scale fixture; no claim of 50,000 real package I/O reads.
    template = manifest["package_plan"]["items"][0]
    manifest["package_plan"]["items"] = [dict(template, stable_id=f"generated-{n}",
        role="validation" if n % 5 == 0 else "training") for n in range(effects.MAX_ITEMS)]
    args = (replace(result.verification, manifest=manifest), TrainingConfiguration.from_dict(manifest["training_configuration"]),
        ResourceResolution("unregistered", reason="Generated scale fixture"), SdxlLoraRecipe())
    preview = SdScriptsSdxlLoraPreviewService._build_verified(*args)
    assert len(preview.images) == effects.MAX_ITEMS
    assert sum(image.effects.status == "not_training" for image in preview.images) == 10_000
    assert sum(image.effects.status == "held" for image in preview.images) == 40_000
    manifest["package_plan"]["items"].append(template)
    with pytest.raises(ValueError, match="50,000"):
        SdScriptsSdxlLoraPreviewService._build_verified(*args)
