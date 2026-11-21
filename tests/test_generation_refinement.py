from copy import deepcopy
import base64
import io
import json

import pytest
from PIL import Image

from core.generation_refinement import prepare_refinement
from test_generation_execution import adapter_contract


def plan():
    return {"schema_id": "collectigen.output-plan.v1", "kind": "generative_refine",
        "base_width": 64, "base_height": 64, "refine_width": 64, "refine_height": 64,
        "final_width": 128, "final_height": 128, "strength": .25, "steps": 40, "reviewed": True}


def caps():
    return {"version": "synthetic", "features": ["comfyui", "refiners"], "parameters": {
        "refinermethod": {"values": ["PostApply"]}, "refinercontrol": {}, "refinersteps": {},
        "refinerupscale": {}, "refinerupscalemethod": {"values": ["pixel-lanczos"]}}}


def prepare(value=None, capabilities=None):
    value = value or plan()
    return prepare_refinement(value, width=64, height=64, output_goal={
        "schema_id": "collectigen.output-goal.v1", "detail_preference": "generative",
        "final_width": 128, "final_height": 128},
        binding={"family": "sdxl", "resource_id": "sha256:" + "a" * 64}, capabilities=capabilities or caps())


def test_refinement_reuses_exact_main_model_and_keeps_final_resize_separate():
    result = prepare()
    assert result["generator_canvas"] == [64, 64]
    assert result["resize"]["final_width"] == 128
    assert "refinermodel" not in result["payload"]
    assert result["payload"]["refinerupscale"] == 1


@pytest.mark.parametrize("changes", [{"refine_width": 4096, "refine_height": 4096},
    {"base_width": 128}, {"reviewed": False}, {"strength": .8}, {"steps": True}, {"unknown": 1}])
def test_refinement_rejects_unsafe_or_stale_plan(changes):
    with pytest.raises(ValueError):
        prepare({**plan(), **changes})


def test_refinement_requires_live_exact_methods():
    changed = caps()
    changed["parameters"]["refinermethod"]["values"] = ["StepSwap"]
    with pytest.raises(ValueError, match="exact refinement method"):
        prepare(capabilities=changed)


def test_refinement_rejects_rounding_to_zero_sampling_steps():
    with pytest.raises(ValueError, match="no refinement steps"):
        prepare({**plan(), "strength": .25, "steps": 1})


def test_refinement_holds_returned_unreviewed_refiner_model(tmp_path):
    from test_generation_execution import prepared, FakeAdapter, ImmediateJobs
    from core.generation_execution import GenerationExecutionService, digest

    frozen = prepared()
    frozen["binding"]["family"] = "sdxl"
    frozen["capabilities"] = caps()
    frozen["refinement"] = prepare()
    frozen["payload"].update(frozen["refinement"]["payload"])
    frozen["plan"]["target_context"] = {"output_plan": plan(), "output_goal": {
        "schema_id": "collectigen.output-goal.v1", "detail_preference": "generative",
        "final_width": 128, "final_height": 128}}
    frozen["fingerprint"] = digest({key: value for key, value in frozen.items() if key != "fingerprint"})

    class ExtraModelResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if "metadata" in event:
                    metadata = json.loads(event["metadata"])
                    metadata["sui_models"].append({"param": "refinermodel",
                        "name": "unreviewed.safetensors", "hash": "c" * 64})
                    event["metadata"] = json.dumps(metadata)
                yield event

    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    with pytest.raises(ValueError, match="unreviewed model resource"):
        service.submit(ExtraModelResult(), frozen, confirmed=True)
    assert service.history()[0]["state"] == "outcome_unknown"
    assert not service.history()[0]["outputs"]


def test_real_adapter_prepares_and_verifies_two_canvas_refinement(adapter_contract, tmp_path):
    from test_generation_execution import FakeAdapter, ImmediateJobs
    from core.generation_execution import GenerationExecutionService
    from core.image_record import ImageRecord
    from pathlib import Path

    adapter, registry, binding, base = adapter_contract
    original_post = adapter.transport.post

    def post(route, payload):
        response = original_post(route, payload)
        if route == "ListBackends":
            response["0"]["features"] = ["comfyui", "refiners"]
        elif route == "ListT2IParams":
            response["list"].extend([
                {"id": "refinermethod", "values": ["PostApply///Post-Apply (Normal)"]},
                {"id": "refinercontrol"}, {"id": "refinersteps"},
                {"id": "refinerupscale"},
                {"id": "refinerupscalemethod", "values": ["pixel-lanczos"]},
            ])
        return response

    adapter.transport.post = post
    adapter.probe()
    binding = adapter.bind_model(binding["name"], binding["path"], registry)
    output_plan = {**plan(), "refine_width": 128, "refine_height": 128,
        "final_width": 256, "final_height": 256}
    goal = {"schema_id": "collectigen.output-goal.v1", "detail_preference": "generative",
        "final_width": 256, "final_height": 256}
    reviewed = base.revise({"target_context": {"output_goal": goal, "output_plan": output_plan}})
    frozen = adapter.prepare(reviewed, binding, registry)
    assert frozen["payload"]["refinermethod"] == "PostApply"
    assert frozen["payload"]["refinerupscale"] == 2
    assert frozen["refinement"]["generator_canvas"] == [128, 128]
    assert frozen["refinement"]["effective_steps"] == 10
    assert adapter.revalidate(frozen)["session_id"] == "s"

    class RefinedResult(FakeAdapter):
        def events(self, payload, **kwargs):
            for event in super().events(payload, **kwargs):
                if "image" in event:
                    raw = io.BytesIO()
                    Image.new("RGB", (128, 128), "blue").save(raw, format="PNG")
                    event["image"] = "data:image/png;base64," + base64.b64encode(raw.getvalue()).decode("ascii")
                yield event

    service = GenerationExecutionService(tmp_path / "jobs", ImmediateJobs())
    receipt = service.submit(RefinedResult(tensor_hash=binding["tensor_sha256"]), frozen, confirmed=True).result
    assert receipt["state"] == "verified"
    output = receipt["outputs"][0]
    with Image.open(output["path"]) as image:
        assert image.size == (256, 256)
    with Image.open(Path(output["path"]).parent / "raw-result.png") as image:
        assert image.size == (128, 128)
    record = ImageRecord(output["path"]).annotation.generation_records[0]
    assert record.width == record.height == 64  # Original Swarm metadata remains exact.
    assert record.extra_fields["collectigen_execution"]["refinement"] == {
        **frozen["refinement"], "refiner_seed": frozen["payload"]["seed"] + 1}
    assert record.extra_fields["collectigen_execution"]["raw_generator_sha256"] == output["raw_generator_sha256"]
    assert service.verified_output_paths(receipt) == [output["path"]]


def test_refined_raw_and_final_survive_verified_handoff_and_tamper_blocks(tmp_path):
    from test_generation_execution import prepared, FakeAdapter, ImmediateJobs
    from core.generation_execution import GenerationExecutionService, digest
    from core.image_record import ImageRecord
    from pathlib import Path
    from PIL import Image
    frozen = prepared()
    frozen["binding"]["family"] = "sdxl"
    frozen["capabilities"] = caps()
    frozen["refinement"] = prepare()
    frozen["payload"].update(frozen["refinement"]["payload"])
    frozen["plan"]["target_context"] = {"output_plan": plan(), "output_goal": {
        "schema_id": "collectigen.output-goal.v1", "detail_preference": "generative",
        "final_width": 128, "final_height": 128}}
    frozen["fingerprint"] = digest({key: value for key, value in frozen.items() if key != "fingerprint"})
    service = GenerationExecutionService(tmp_path, ImmediateJobs())
    receipt = service.submit(FakeAdapter(), frozen, confirmed=True).result
    assert receipt["state"] == "verified"
    path = Path(receipt["outputs"][0]["path"])
    with Image.open(path) as image:
        assert image.size == (128, 128)
    evidence = ImageRecord(path).annotation.generation_records[0].extra_fields["collectigen_execution"]
    assert evidence["refinement"] == {**frozen["refinement"], "refiner_seed": 13}
    assert evidence["raw_generator_sha256"]
    (path.parent / "raw-result.png").write_bytes(b"tampered")
    with pytest.raises(ValueError):
        service.verified_output_paths(receipt)
