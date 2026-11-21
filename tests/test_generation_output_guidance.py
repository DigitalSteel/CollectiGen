"""Deterministic output sizing and honest fit evidence, without a generator."""
from __future__ import annotations

from datetime import datetime, timezone
from core.generation_output_guidance import plan_output_resolution


MODEL = "sha256:" + "a" * 64


def test_image_choices_preserve_exact_ratio_bounds_and_family_budget():
    from core.generation_output_guidance import IMAGE_ASPECT_RATIOS, image_size_choices
    for family, budget in (("sdxl", 1024 ** 2), ("anima", 1024 ** 2), ("sd1", 512 ** 2)):
        for _, ratio in IMAGE_ASPECT_RATIOS:
            choices = image_size_choices(ratio, model_evidence={"family": family, "evidence_kind": "verified_family"})
            for _, (width, height) in choices:
                assert width * ratio[1] == height * ratio[0]
                assert width % 64 == height % 64 == 0
                assert max(width, height) <= 8192 and width * height <= 32_000_000
            if choices:
                assert choices[0][1][0] * choices[0][1][1] <= budget
    assert image_size_choices((1, 1), model_evidence={}) == []


def test_image_preview_geometry_is_exact_or_held_never_silently_cropped():
    from core.generation_output_guidance import plan_image_output_resolution
    options = dict(model_evidence=exact(), installed_stages=installed("base", "resize"), detail_preference="faithful")
    result = plan_image_output_resolution(1920, 1080, **options)
    assert result["base"] == {"width": 1024, "height": 576}
    assert result["stages"][0]["width"] == result["base"]["width"]
    assert result["final"] == {"width": 1920, "height": 1080}
    assert not result["application_blocker"]
    for width, height in ((1000, 777), (8192, 4096)):
        held = plan_image_output_resolution(width, height, **options)
        assert held["application_blocker"] and not held["can_execute"]


def test_image_base_never_enlarges_small_targets_or_exceeds_adapter_dimensions():
    from core.generation_output_guidance import exact_image_base
    assert exact_image_base(64, 64, 1024 ** 2) == (64, 64)
    assert exact_image_base(8192, 256, 1024 ** 2) == (2048, 64)
    assert exact_image_base(1000, 777, 1024 ** 2) is None


def exact(catalog="stabilityai/sdxl-base-1.0", version="1.0"):
    return {"catalog_id": catalog, "version": version, "resource_id": MODEL,
            "verified": True, "evidence_kind": "exact_model"}


def installed(*kinds):
    return {kind: {"installed": True, "supported": True, "adapter_id": "synthetic",
                   "resource_id": MODEL} for kind in kinds}


def test_lower_memory_reduces_real_base_work_keeps_final_and_never_claims_fit():
    result = plan_output_resolution(2048, 2048, model_evidence=exact(),
        installed_stages=installed("base", "resize"), detail_preference="generative",
        goal_preset="lower_memory", refine=True)
    assert result["base"]["width"] * result["base"]["height"] <= 1024 ** 2 // 2
    assert result["final"] == {"width": 2048, "height": 2048}
    assert [s["kind"] for s in result["stages"]] == ["base", "resize"]
    assert result["detail_preference"] == "faithful"
    assert result["vram"]["evidence"] == "unknown"
    assert "quality guarantee" in " ".join(result["messages"])


def test_goal_presets_review_concrete_stages_without_oversizing_or_invented_sampling():
    options = dict(model_evidence=exact(), installed_stages=installed("base", "resize"),
                   detail_preference="generative")
    quick = plan_output_resolution(2048, 2048, **options, goal_preset="quick_preview")
    assert quick["base"] == quick["final"] == {"width": 1024, "height": 1024}
    assert quick["requested_final"] == {"width": 2048, "height": 2048}
    assert [stage["kind"] for stage in quick["stages"]] == ["base"]
    assert quick["detail_preference"] == "faithful"
    balanced = plan_output_resolution(2048, 2048, **options, goal_preset="balanced")
    assert balanced["final"] == {"width": 2048, "height": 2048}
    assert [stage["kind"] for stage in balanced["stages"]] == ["base", "resize"]
    assert balanced["vram"]["evidence"] == "unknown"


def test_no_free_memory_blocks_even_when_peak_requirement_unknown():
    result = plan_output_resolution(1024, 1024, model_evidence=exact(),
        installed_stages=installed("base"), detail_preference="faithful",
        machine={"status": "measured", "available_vram_gib": 0, "total_vram_gib": 16,
                 "observed_at": datetime.now(timezone.utc).isoformat()})
    assert not result["can_execute"]
    assert result["vram"]["assessment"] == "limited"
    assert result["vram"]["evidence"] == "unknown"


def test_desired_final_is_separate_from_ratio_aligned_base_and_missing_stage_actionable():
    result = plan_output_resolution(2048, 1152, model_evidence=exact(),
        installed_stages=installed("base"), detail_preference="generative")
    assert result["final"] == {"width": 2048, "height": 1152}
    base = result["base"]
    assert base["width"] * base["height"] <= 1024 * 1024
    assert abs(base["width"] / base["height"] - 16 / 9) < 0.08
    assert [stage["kind"] for stage in result["stages"]] == ["base", "generative_upscale"]
    assert not result["can_execute"]
    assert "qualify" in result["stages"][1]["action"]
    assert result["vram"]["evidence"] == "unknown"


def test_faithful_and_generative_are_distinct_installed_stage_choices():
    faithful = plan_output_resolution(2048, 2048, model_evidence=exact(),
        installed_stages=installed("base", "resize"), detail_preference="faithful")
    creative = plan_output_resolution(2048, 2048, model_evidence=exact(),
        installed_stages=installed("base", "generative_upscale"), detail_preference="generative")
    assert faithful["stages"][-1]["kind"] == "resize"
    assert creative["stages"][-1]["kind"] == "generative_upscale"
    assert faithful["can_execute"] and creative["can_execute"]


def test_folder_hint_and_unversioned_family_cannot_claim_model_specific_size():
    hint = {**exact(), "evidence_kind": "folder_hint"}
    result = plan_output_resolution(2000, 1000, model_evidence=hint,
        installed_stages=installed("base"), detail_preference="faithful")
    assert result["base"] == result["final"]
    assert result["model_evidence"] == "unknown"
    assert not result["can_execute"]
    unknown = plan_output_resolution(2000, 1000,
        model_evidence={**exact(), "version": "other"},
        installed_stages=installed("base"), detail_preference="faithful")
    assert unknown["model_evidence"] == "unknown"


def test_profile_examples_remain_exact_variant_specific():
    flux = plan_output_resolution(1536, 1024,
        model_evidence=exact("black-forest-labs/flux.1-dev", "1"),
        installed_stages=installed("base", "resize"), detail_preference="faithful")
    anima = plan_output_resolution(1536, 1024,
        model_evidence=exact("circlestone-labs/anima-base-v1.0", "Base-v1.0"),
        installed_stages=installed("base", "resize"), detail_preference="faithful")
    assert flux["profile"] == "FLUX.1 dev"
    assert anima["profile"] == "Anima Base v1.0"
    assert flux["base"]["width"] * flux["base"]["height"] <= 1024 * 1024


def test_legacy_shape_only_peak_records_are_retained_as_unqualified_history():
    from copy import deepcopy
    stages = installed("base", "resize")
    machine = {"status": "measured", "gpu_fingerprint": "gpu-1",
               "runtime_fingerprint": "runtime-1", "available_vram_gib": 4.0,
               "total_vram_gib": 16, "observed_at": datetime.now(timezone.utc).isoformat()}
    records = [{"kind": "measured", "stage": "base", "model_resource_id": MODEL,
                "gpu_fingerprint": "gpu-1", "runtime_fingerprint": "runtime-1",
                "width": 1024, "height": 1024, "frame_count": None, "peak_vram_gib": 9.0}]
    before = deepcopy(records)
    result = plan_output_resolution(2048, 2048, model_evidence=exact(),
        installed_stages=stages, detail_preference="faithful", machine=machine,
        fit_evidence=records)
    assert result["vram"]["evidence"] == "unknown"
    assert result["vram"]["assessment"] == "not_proven" and result["can_execute"]
    assert result["vram"]["reason"] == "unqualified_evidence"
    assert records == before


def test_lower_memory_never_increases_an_already_small_draft():
    result = plan_output_resolution(2048, 2048, model_evidence=exact(),
        installed_stages=installed("base", "resize"), detail_preference="faithful",
        goal_preset="lower_memory", current_base={"width": 512, "height": 512})
    assert result["base"]["width"] * result["base"]["height"] <= 512 ** 2 // 2
    assert result["final"] == {"width": 2048, "height": 2048}


def test_wan_temporal_and_video_stage_gates_are_separate_from_image_upscale():
    wan = exact("wan-ai/wan2.2-ti2v-5b", "TI2V-5B")
    result = plan_output_resolution(1920, 1056, model_evidence=wan,
        installed_stages=installed("base", "generative_upscale"),
        detail_preference="generative", modality="video", frame_count=49, fps=24)
    assert result["base"] == {"width": 1280, "height": 704}
    assert result["stages"][-1]["kind"] == "video_upscale"
    assert not result["can_execute"]
    bad = plan_output_resolution(1280, 704, model_evidence=wan,
        installed_stages=installed("base"), detail_preference="faithful",
        modality="video", frame_count=50, fps=30)
    assert not bad["can_execute"]
    assert any("4n+1" in message for message in bad["messages"])


def test_missing_machine_identity_cannot_become_measured_or_refuse_execution():
    request = dict(model_evidence=exact(), installed_stages=installed('base'), detail_preference='faithful')
    record = {'kind':'measured', 'stage':'base', 'model_resource_id':MODEL,
              'width':1024,'height':1024,'frame_count':None,'peak_vram_gib':9}
    result = plan_output_resolution(1024,1024,**request,machine={},fit_evidence=[record])
    assert result['vram']['evidence'] == 'unknown'
    record.update(gpu_fingerprint='gpu',runtime_fingerprint='runtime')
    result = plan_output_resolution(1024,1024,**request,
        machine={'gpu_fingerprint':'gpu','runtime_fingerprint':'runtime','available_vram_gib':8},fit_evidence=[record])
    assert result['vram']['assessment'] == 'not_proven'
    assert result['can_execute']


def test_verified_family_and_folder_suggestions_keep_distinct_authorities():
    for kind in ('verified_family','folder_hint'):
        result = plan_output_resolution(2048,2048,
            model_evidence={'family':'sdxl','resource_id':MODEL,'evidence_kind':kind},
            installed_stages=installed('base','resize'),detail_preference='faithful')
        assert result['base'] == {'width':1024,'height':1024}
        assert result['model_evidence'] == kind
        assert result['can_execute'] == (kind == 'verified_family')


def test_direct_diffusion_size_cannot_be_final_target_or_unknown_override():
    import pytest
    from core.generation_output_guidance import validate_base_canvas
    assert validate_base_canvas(1024,1024,family='sdxl') == 1024**2
    for family in ('sd1','sdxl','unknown'):
        with pytest.raises(ValueError, match='base canvas'):
            validate_base_canvas(2048,2048,family=family)
    with pytest.raises(ValueError, match='qualified adapter'):
        validate_base_canvas(2048,2048,family='sdxl',measured_limit=2048**2)
