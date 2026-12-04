from pathlib import Path

import pytest

from core.model_organization import (configured_family_hints, destination_path,
                                     family_destination_template, normalize_model_family)


def test_family_aliases_only_canonicalize_known_labels():
    assert normalize_model_family("Stable Diffusion XL") == "SDXL"
    assert normalize_model_family("flux 1") == "Flux.1"
    assert normalize_model_family("Flux.2") == "Flux.2"
    assert normalize_model_family("Krea") == "Krea"
    assert normalize_model_family("Future XL") == "Future XL"
    assert normalize_model_family("Future 2") != normalize_model_family("Future 1")


def test_family_layout_has_separate_image_video_and_shared_paths(tmp_path):
    values = family_destination_template(tmp_path / "models")
    assert values["Images:SDXL"] == str(tmp_path / "models" / "Images" / "SDXL")
    assert values["Images:Krea"] == str(tmp_path / "models" / "Images" / "Krea")
    assert values["Video:Wan2.2"] == str(tmp_path / "models" / "Video" / "Wan2.2")
    assert values["Shared"] == str(tmp_path / "models" / "Shared")
    assert not (tmp_path / "models").exists()
    with pytest.raises(ValueError, match="absolute"):
        family_destination_template(Path("relative"))


def test_acquisition_resolution_retains_exact_legacy_precedence_and_source(tmp_path):
    roots = family_destination_template(tmp_path / "new")
    workspace = {"default_destination": str(tmp_path / "old"),
                 "destination_overrides": {"lora:SDXL": str(tmp_path / "chosen"),
                                           "lora": str(tmp_path / "legacy-loras")},
                 "family_destinations": roots}
    assert destination_path(workspace, role="lora", family="SDXL") == (
        str(tmp_path / "chosen"), "explicit role and family override")
    assert destination_path(workspace, role="lora", family="Anima") == (
        str(tmp_path / "new" / "Images" / "Anima" / "LoRAs"), "configured family destination")
    assert destination_path(workspace, role="vae", family="Stable Diffusion XL") == (
        str(tmp_path / "new" / "Images" / "SDXL" / "VAEs"), "configured family destination")
    assert destination_path(workspace, role="vae", family="Shared") == (
        str(tmp_path / "new" / "Shared" / "VAEs"), "configured family destination")
    assert destination_path(workspace, role="checkpoint", family="Wan2.2", media_type="Video") == (
        str(tmp_path / "new" / "Video" / "Wan2.2" / "Main Models"), "configured family destination")
    assert destination_path(workspace, role="lora", family="Other") == (
        str(tmp_path / "legacy-loras"), "legacy role override")


def test_video_destination_never_uses_legacy_image_override_or_default(tmp_path):
    workspace = {"default_destination": str(tmp_path / "legacy-default"),
                 "destination_overrides": {"checkpoint:SDXL": str(tmp_path / "legacy-image"),
                                           "checkpoint": str(tmp_path / "legacy-role")},
                 "family_destinations": {"Video:SDXL": str(tmp_path / "Video" / "SDXL")}}
    assert destination_path(workspace, role="checkpoint", family="SDXL", media_type="Video") == (
        str(tmp_path / "Video" / "SDXL" / "Main Models"), "configured family destination")
    workspace["family_destinations"] = {}
    assert destination_path(workspace, role="checkpoint", family="SDXL", media_type="Video") == (
        "", "video family destination not configured")


def test_legacy_conflicting_alias_roots_hold_resolution(tmp_path):
    workspace = {"family_destinations": {"Images:Flux.1": str(tmp_path / "first"),
                                         "Images:flux1": str(tmp_path / "second")}}
    assert destination_path(workspace, role="checkpoint", family="Flux.1") == (
        "", "conflicting configured family destinations")


def test_only_explicit_configured_folders_supply_soft_hints_and_conflicts_survive(tmp_path):
    workspace = {"family_destinations": {"Images:SDXL": str(tmp_path / "images"),
                                         "Video:Wan2.2": str(tmp_path / "video")},
                 "destination_overrides": {"lora:Anima": str(tmp_path / "legacy-anima"),
                                           "lora": str(tmp_path / "generic-loras")}}
    assert configured_family_hints(workspace, [tmp_path / "unconfigured" / "SDXL" / "x.safetensors"]) == ()
    assert configured_family_hints(workspace, [tmp_path / "images" / "Main Models" / "x.safetensors",
                                               tmp_path / "video" / "Main Models" / "x.safetensors"]) == (
        ("Images", "SDXL"), ("Video", "Wan2.2"))
    assert configured_family_hints(workspace, [tmp_path / "legacy-anima" / "x.safetensors"]) == (
        ("Images", "Anima"),)
    assert configured_family_hints(workspace, [tmp_path / "generic-loras" / "x.safetensors"]) == ()
