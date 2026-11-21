from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import (
    GenerationInput,
    GenerationRecord,
    GenerationResource,
    GenerationSettingResult,
    GenerationStage,
    ImageAnnotation,
    parse_generation_payload,
    translate_generation_record,
)


FIXTURES = Path(__file__).parent / "tests" / "fixtures" / "generation"


def _text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _json(name: str) -> dict:
    return json.loads(_text(name))


def test_generation_fixture_inventory_is_metadata_only_and_sanitized():
    expected = {
        "forge_a1111.txt",
        "sdnext.txt",
        "swarmui.json",
        "comfyui_api.json",
        "comfyui_workflow.json",
    }
    assert expected <= {path.name for path in FIXTURES.iterdir()}
    for name in expected:
        raw = (FIXTURES / name).read_bytes()
        assert len(raw) < 20_000
        text = raw.decode("utf-8").casefold()
        assert "sanitized" in text or "asset://" in text
        assert "c:\\users\\" not in text
        assert "/home/" not in text
        assert "@gmail.com" not in text


def test_forge_fixture_builds_typed_resources_and_generation_stages():
    raw = _text("forge_a1111.txt")
    record = parse_generation_payload(raw, source_field="Parameters")

    assert record.raw == raw
    assert record.format == "forge"
    assert (record.generator_name, record.generator_version) == ("Forge", "2.0.1")
    assert record.seed == 123456789
    assert record.width == 1024 and record.height == 1024
    assert {item.role for item in record.resources} >= {
        "checkpoint", "vae", "lora", "embedding", "controlnet", "upscaler", "extension"
    }
    lora = next(item for item in record.resources if item.role == "lora")
    assert lora.hashes["sha256"] == "3333eeeeffff"
    assert lora.weights == {"model": 0.65, "clip": 0.65}
    assert lora.provenance["source_path"] == "positive_prompt"
    assert {item.kind for item in record.stages} >= {
        "first_pass", "hires", "refiner", "control", "post_process"
    }
    first = record.stages[0]
    assert first.seeds == [123456789, 987654321]
    hires = next(item for item in record.stages if item.kind == "hires")
    assert (hires.width, hires.height, hires.steps) == (1536, 1536, 12)
    control = next(item for item in record.stages if item.kind == "control")
    assert control.inputs[0].reference == "asset://control/edge-map-001"
    assert next(
        item for item in record.adapter_report if item.source_path == "settings.ControlNet 0"
    ).status == "translated"
    assert next(
        item for item in record.adapter_report if item.source_path == "settings.ADetailer model"
    ).status == "translated"


def test_sdnext_fixture_keeps_pipeline_extras_and_durable_inputs():
    raw = _text("sdnext.txt")
    record = parse_generation_payload(raw, source_field="Parameters")

    assert record.raw == raw
    assert record.format == "sdnext"
    assert (record.generator_name, record.generator_version) == ("SD.Next", "2026.1")
    assert record.scheduler == "FlowMatch"
    assert record.extras["Pipeline"] == "Flux"
    assert any(item.status == "untranslated" and item.source_path.endswith("Pipeline") for item in record.adapter_report)
    first = record.stages[0]
    assert {(item.kind, item.reference) for item in first.inputs} == {
        ("init_image", "asset://init/paper-layout-001"),
        ("mask", "asset://mask/paper-layout-001"),
    }


def test_swarm_fixture_maps_hashes_batch_control_and_unknown_extension():
    raw = _json("swarmui.json")
    record = parse_generation_payload(raw, source_field="Comment")

    assert record.raw is raw
    assert record.format == "swarmui"
    assert (record.generator_name, record.generator_version) == ("SwarmUI", "0.9.7")
    assert record.model == "sanitized_cosmos_sdxl.safetensors"
    assert record.stages[0].batch_index == 2
    assert record.stages[0].batch_size == 4
    assert [item.name for item in record.resources if item.role == "lora"] == [
        "ceramic_glaze", "night_shapes"
    ]
    control = next(item for item in record.stages if item.kind == "control")
    assert control.inputs[0].reference == "asset://control/depth-map-001"
    assert any(path.endswith("extension_example.mode") for path in record.extras)
    untranslated = {item.source_path for item in record.adapter_report if item.status == "untranslated"}
    assert any(path.endswith("extension_example.mode") for path in untranslated)
    assert not any("lorahashes" in path for path in untranslated)
    restored = GenerationRecord.from_dict(record.to_dict())
    assert restored.raw == raw
    assert restored.resources[0].provenance == record.resources[0].provenance


def test_comfy_api_fixture_is_graph_aware_and_retains_unknown_nodes():
    raw = _json("comfyui_api.json")
    record = parse_generation_payload(raw, source_field="Prompt")

    assert record.raw is raw
    assert record.format == "comfyui"
    assert record.positive_prompt == "a modular pavilion in a quiet public plaza"
    assert record.negative_prompt == "text, watermark"
    assert record.seed == 13579
    assert (record.width, record.height) == (1024, 1024)
    assert {item.role for item in record.resources} >= {
        "checkpoint", "unet", "text_encoder", "vae", "lora", "controlnet", "upscaler"
    }
    assert {item.kind for item in record.stages} >= {
        "first_pass", "refiner", "hires", "control", "post_process"
    }
    first = record.stages[0]
    assert first.kind == "first_pass"
    assert all(item.kind != "control_image" for item in first.inputs)
    assert any(
        resource_id.startswith("res_checkpoint_") for resource_id in first.resource_ids
    )
    refiner = next(item for item in record.stages if item.kind == "refiner")
    assert refiner.seeds == [13580]
    assert refiner.denoising_strength == 0.3
    control = next(item for item in record.stages if item.kind == "control")
    assert control.inputs[0].reference == "asset://control/depth-map-002"
    assert record.extras["nodes.99"]["class_type"] == "SanitizedExtensionNode"
    assert any(item.status == "untranslated" and item.source_path == "nodes.99" for item in record.adapter_report)


def test_comfy_saved_workflow_reports_widget_inference_as_approximate():
    raw = _text("comfyui_workflow.json")
    record = parse_generation_payload(raw, source_field="Workflow")

    assert record.raw == raw
    assert record.format == "comfyui"
    assert record.model == "sanitized_flux_dev.safetensors"
    assert (record.width, record.height) == (1216, 832)
    assert record.seed == 97531
    assert any(item.status == "approximated" for item in record.adapter_report)
    assert record.extras["nodes.8"]["class_type"] == "SanitizedWorkflowExtension"


def test_nested_generation_contract_round_trips_unknown_future_fields():
    resource = GenerationResource.from_dict({
        "role": "unet", "name": "example.safetensors", "future_resource": {"keep": True}
    })
    stage = GenerationStage.from_dict({
        "kind": "first_pass",
        "inputs": [{"kind": "mask", "reference": "asset://mask/1", "future_input": 7}],
        "future_stage": [1, 2],
    })
    result = GenerationSettingResult.from_dict({
        "source_path": "x", "status": "translated", "future_result": "keep"
    })
    record = GenerationRecord(
        resources=[resource],
        stages=[stage],
        adapter_report=[result],
        raw=" exact raw ",
    )
    annotation = ImageAnnotation("example.png", generation_records=[record])
    restored = ImageAnnotation.from_dict(annotation.to_dict(), "example.png").generation_records[0]

    assert restored.raw == " exact raw "
    assert restored.resources[0].to_dict()["future_resource"] == {"keep": True}
    assert restored.stages[0].to_dict()["future_stage"] == [1, 2]
    assert restored.stages[0].inputs[0].to_dict()["future_input"] == 7
    assert restored.adapter_report[0].to_dict()["future_result"] == "keep"


def test_translation_preview_reports_every_loss_class_without_touching_raw():
    raw = _json("comfyui_api.json")
    record = parse_generation_payload(raw, source_field="Prompt")
    record.resources.append(
        GenerationResource(id="res_unet_test", role="unet", name="sanitized_unet.safetensors")
    )
    record.resources.append(
        GenerationResource(id="res_extension_test", role="extension", name="sanitized-extension")
    )
    record.stages[0].inputs.append(GenerationInput(kind="future_input", reference="asset://future/1"))

    translation = translate_generation_record(record, "A1111")
    statuses = {item.status for item in translation.report}

    assert translation.target_format == "automatic1111"
    assert translation.lossy
    assert statuses == {"supported", "translated", "approximated", "untranslated", "unsupported"}
    assert "raw" not in translation.settings
    assert record.raw is raw
    with pytest.raises(ValueError, match="Unsupported generation target"):
        translate_generation_record(record, "unknown-engine")
