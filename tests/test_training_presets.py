from dataclasses import replace

import pytest

from core.training_configuration import recommended_training_configuration
from core.training_presets import preview_training_preset, training_workload


def _config(family="SDXL"):
    return recommended_training_configuration(
        target_model_family=family,
        target_model_version="Base-v1.0" if family == "Anima" else "1.0",
    )


def test_workload_requires_exact_sdxl_bucket_counts_and_uses_epoch_rounding():
    config = replace(_config(), batch_size=2, gradient_accumulation=2, repeats=3, epochs=4,
                     override_reason="Synthetic exact bucket check")
    unknown = training_workload(config, 5)
    assert unknown.total_exposures == 60
    assert unknown.effective_batch == 4
    assert unknown.optimizer_steps is None
    known = training_workload(config, 5, bucket_counts={(512, 512): 3, (768, 512): 2})
    # Per epoch: ceil(9/2) + ceil(6/2) = 8 batches; 4 steps after accumulation.
    assert known.optimizer_steps == 16
    assert "16 optimizer steps" in known.summary
    with pytest.raises(ValueError, match="exactly cover"):
        training_workload(config, 5, bucket_counts={(512, 512): 4})
    assert "unavailable" in training_workload(config, None).summary


def test_anima_workload_and_native_boundary_are_exact_without_gpu_claim():
    config = _config("Anima")
    assert (config.target_resolution, config.batch_size, config.gradient_accumulation,
            config.learning_rate) == (256, 1, 1, 2e-5)
    current = preview_training_preset(config, preset_id="current", training_image_count=7)
    assert current.configuration is config
    assert current.workload.optimizer_steps == 70
    assert current.native_status == "native_candidate"
    assert any("unmeasured" in caution for caution in current.cautions)
    excessive = preview_training_preset(config, preset_id="current", training_image_count=201)
    assert excessive.native_status == "native_incompatible"
    assert any("2,000" in reason for reason in excessive.native_reasons)


def test_lower_memory_preview_preserves_expert_until_explicit_application():
    original = replace(_config(), batch_size=4,
                       learning_rate=3e-5, override_reason="My reviewed rate")
    preview = preview_training_preset(original, preset_id="lower_memory",
                                     training_image_count=12, goal_kind="character")
    assert (original.target_resolution, original.batch_size) == (1024, 4)
    assert (preview.configuration.target_resolution, preview.configuration.batch_size) == (1024, 1)
    assert preview.configuration.learning_rate == 3e-5
    assert "My reviewed rate" in preview.configuration.override_reason
    assert {change.field for change in preview.changes} == {"batch_size"}
    assert any("quality" in caution for caution in preview.cautions)
    already_low = replace(original, target_resolution=512, batch_size=1)
    unchanged = preview_training_preset(already_low, preset_id="lower_memory", training_image_count=12)
    assert unchanged.configuration is already_low
    assert not unchanged.changes
    assert unchanged.native_status == "native_incompatible"  # 512 px is external/manual SDXL.


def test_native_default_is_explicit_and_manual_preserves_incompatible_values():
    expert = replace(_config("Anima"), target_resolution=1024, batch_size=4,
                     gradient_accumulation=12, learning_rate=0.0005,
                     override_reason="External research setup")
    before = preview_training_preset(expert, preset_id="current", training_image_count=8)
    assert before.native_status == "native_incompatible"
    native = preview_training_preset(expert, preset_id="native_default", training_image_count=8)
    assert native.native_status == "native_candidate"
    assert (native.configuration.target_resolution, native.configuration.batch_size,
            native.configuration.gradient_accumulation, native.configuration.learning_rate) == (256, 1, 1, 2e-5)
    assert native.configuration is not expert
    assert "External research setup" in native.configuration.override_reason
    external = preview_training_preset(expert, preset_id="external_manual", training_image_count=8)
    assert external.configuration is expert
    assert external.native_status == "external_manual_only"
    assert external.changes == ()


def test_sdxl_native_candidate_is_only_settings_screen_and_unknown_family_is_manual():
    config = _config()
    candidate = preview_training_preset(config, preset_id="native_default", training_image_count=None)
    assert candidate.native_status == "native_candidate"
    assert candidate.workload.optimizer_steps is None
    unknown = replace(config, target_model_family="Research Model")
    assert preview_training_preset(unknown, preset_id="current", training_image_count=3).native_status == "external_manual_only"


def test_sdxl_native_preset_matches_actual_dataset_preparation_predicate(tmp_path):
    from core import training_dataset_preparation as preparation
    from training_adapter_fixtures import adapter_package

    expert = replace(_config(), target_resolution=768, bucket_policy="square",
                     crop_policy="center", allow_upscale=True, batch_size=8,
                     override_reason="External experiment")
    native = preview_training_preset(expert, preset_id="native_default", training_image_count=1)
    assert native.native_status == "native_candidate"
    assert (native.configuration.target_resolution, native.configuration.bucket_policy,
            native.configuration.crop_policy, native.configuration.allow_upscale,
            native.configuration.batch_size) == (1024, "aspect_ratio", "none", False, 1)
    update = {change.field: change.after for change in native.changes}
    (tmp_path / "native").mkdir()
    result, _, _ = adapter_package(tmp_path / "native", count=2,
        image_specs=(("RGB", (1024, 1024), "PNG"),) * 2,
        roles=("training", "holdout"),
        update_config={"target_model_version": "1.0", **update})
    assert "dataset_recipe_unmeasured" not in preparation.assess_manifest(
        result.verification.manifest)["holds"]
    low = preview_training_preset(native.configuration, preset_id="lower_memory",
                                  training_image_count=1)
    assert low.configuration.target_resolution == 1024
    assert low.native_status == "native_candidate"
    assert any("lower resolution" in reason.lower() for reason in
               preview_training_preset(expert, preset_id="current",
                                       training_image_count=1).native_reasons)


def test_anima_native_default_caps_epochs_at_actual_native_step_bound():
    from core.training_anima import AnimaSettings, anima_optimizer_steps

    config = _config("Anima")
    selected = preview_training_preset(config, preset_id="native_default",
                                       training_image_count=201)
    assert selected.configuration.epochs == 9
    assert selected.workload.optimizer_steps == 1809
    assert selected.native_status == "native_candidate"
    AnimaSettings(max_steps=selected.workload.optimizer_steps,
                  resolution=selected.configuration.target_resolution,
                  batch_size=selected.configuration.batch_size,
                  gradient_accumulation=selected.configuration.gradient_accumulation,
                  repeats=selected.configuration.repeats,
                  learning_rate=selected.configuration.learning_rate).validate()
    assert anima_optimizer_steps(201, selected.configuration.repeats,
        selected.configuration.epochs, selected.configuration.batch_size,
        selected.configuration.gradient_accumulation)[1] == selected.workload.optimizer_steps
    assert config.epochs == 10


def test_anima_native_default_keeps_large_known_scope_inside_step_limit():
    config = _config("Anima")
    selected = preview_training_preset(config, preset_id="native_default",
                                       training_image_count=2_001)
    assert (selected.configuration.gradient_accumulation,
            selected.configuration.epochs,selected.workload.optimizer_steps) == (2,1,1001)
    assert selected.native_status == "native_candidate"
    assert config.gradient_accumulation == 1 and config.epochs == 10
    impossible = preview_training_preset(config,preset_id="native_default",
                                         training_image_count=16_001)
    assert impossible.native_status == "native_incompatible"
