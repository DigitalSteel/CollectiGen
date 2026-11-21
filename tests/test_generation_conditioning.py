"""Pure, synthetic image conditioning mappings for SwarmUI."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from io import BytesIO

from PIL import Image
import pytest

from core.generation_conditioning import prepare_conditioning, prepare_reference_batch


def png(size=(64, 64), color=(1, 2, 3)):
    stream = BytesIO()
    Image.new("RGB", size, color).save(stream, format="PNG")
    return stream.getvalue()


SOURCE = png()
HASH = sha256(SOURCE).hexdigest()
FULL = "a" * 64
TENSOR = "b" * 64
PARAMS = {name: {} for name in ("controlnetmodel", "controlnetimageinput",
    "controlnetstrength", "controlnetstart", "controlnetend", "controlnetpreprocessor",
    "promptimages", "usereferenceonly", "revisionstrength", "smartimagepromptresizing")}


def capabilities(*features):
    return {"parameters": deepcopy(PARAMS), "features": list(features), "fingerprint": "cap-1"}


def control_input():
    return {"kind": "control_image", "source_sha256": HASH,
            "source_width": 64, "source_height": 64, "target_width": 64, "target_height": 64,
            "resource_id": "sha256:" + FULL, "strength": 0.5, "start": 0.1, "end": 0.9,
            "preprocessor": "None", "extras": {"author_note": "synthetic"}}


def binding():
    return {"verified": True, "role": "control_model", "resource_id": "sha256:" + FULL,
            "tensor_sha256": TENSOR, "name": "control/depth.safetensors",
            "capability_fingerprint": "cap-1"}


def reference_input():
    return {"kind": "reference_image", "source_sha256": HASH,
            "source_width": 64, "source_height": 64, "target_width": 64,
            "target_height": 64, "extras": {"caption": "synthetic"}}


def test_controlnet_exact_wire_and_model_evidence():
    mapped = prepare_conditioning(control_input(), SOURCE, binding(),
                                  capabilities("controlnet"), "sdxl")
    wire = mapped["wireparams"]
    assert wire["controlnetmodel"] == "control/depth.safetensors"
    assert wire["controlnetimageinput"].startswith("data:image/png;base64,")
    assert wire["controlnetpreprocessor"] == "None"
    assert wire["controlnetstrength"] == 0.5
    assert mapped["expectedparams"] == wire
    assert mapped["expected_models"] == [{"role": "controlnet", "swarm_name": "control/depth.safetensors",
        "full_file_sha256": FULL, "tensor_sha256": TENSOR}]
    assert mapped["source_summary"]["extras"] == {"author_note": "synthetic"}


def test_reference_only_disables_other_implicit_image_paths():
    mapped = prepare_conditioning(reference_input(), SOURCE, None,
                                  capabilities("supports_reference_only"), "stable-diffusion-v1")
    wire = mapped["wireparams"]
    assert wire["usereferenceonly"] is True
    assert wire["revisionstrength"] == 0
    assert wire["smartimagepromptresizing"] is False
    assert wire["promptimages"].startswith("data:image/png;base64,")
    assert mapped["expected_models"] == []


def test_feature_and_parameter_gates_block_unqualified_automatic_paths():
    with pytest.raises(ValueError, match="supports_reference_only"):
        prepare_conditioning(reference_input(), SOURCE, None, capabilities(), "sd1")
    caps = capabilities("controlnet")
    del caps["parameters"]["controlnetpreprocessor"]
    with pytest.raises(ValueError, match="parameters"):
        prepare_conditioning(control_input(), SOURCE, binding(), caps, "sd1")
    with pytest.raises(ValueError, match="family"):
        prepare_conditioning(control_input(), SOURCE, binding(), capabilities("controlnet"), "flux-1")


@pytest.mark.parametrize("change", [
    {"strength": 0}, {"start": 0.5, "end": 0.5}, {"start": -0.1},
    {"preprocessor": "Auto"}, {"future": "unmapped"},
])
def test_dead_or_unknown_control_settings_rejected(change):
    selected = {**control_input(), **change}
    with pytest.raises(ValueError):
        prepare_conditioning(selected, SOURCE, binding(), capabilities("controlnet"), "sd1")


def test_wrong_source_binding_or_extra_model_is_rejected():
    with pytest.raises(ValueError, match="source bytes"):
        prepare_conditioning(control_input(), png(color=(3, 2, 1)), binding(),
                             capabilities("controlnet"), "sd1")
    bound = binding()
    bound["tensor_sha256"] = "not-hash"
    with pytest.raises(ValueError, match="cached tensor"):
        prepare_conditioning(control_input(), SOURCE, bound, capabilities("controlnet"), "sd1")
    with pytest.raises(ValueError, match="extra model"):
        prepare_conditioning(reference_input(), SOURCE, binding(),
                             capabilities("supports_reference_only"), "sd1")


def test_labeled_resize_requires_exact_original_and_wire_bytes():
    wire_image = png((128, 64))
    selected = reference_input()
    selected.update(target_width=128, resize={"operation": "contain",
        "output_sha256": sha256(wire_image).hexdigest()})
    result = prepare_conditioning(selected,
        {"source_bytes": SOURCE, "wire_bytes": wire_image}, None,
        capabilities("supports_reference_only"), "sdxl")
    assert result["source_summary"]["wire_sha256"] == sha256(wire_image).hexdigest()
    selected["resize"]["output_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="labeled exact"):
        prepare_conditioning(selected, {"source_bytes": SOURCE, "wire_bytes": wire_image},
                             None, capabilities("supports_reference_only"), "sdxl")


def test_batched_reference_only_retains_ordered_exact_sources():
    second = png(color=(4, 5, 6))
    second_input = {**reference_input(), "source_sha256": sha256(second).hexdigest()}
    mapped = prepare_reference_batch([reference_input(), second_input],
                                     [SOURCE, second],
                                     capabilities("supports_reference_only"), "sdxl")
    assert mapped["wireparams"]["promptimages"].count("data:image/png;base64,") == 2
    assert "|" in mapped["wireparams"]["promptimages"]
    assert mapped["source_summary"]["reference_count"] == 2
    assert [row["source_sha256"] for row in mapped["source_summary"]["references"]] == [
        HASH, sha256(second).hexdigest()]
    with pytest.raises(ValueError, match="distinct"):
        prepare_reference_batch([reference_input(), reference_input()],
                                [SOURCE, SOURCE], capabilities("supports_reference_only"), "sdxl")
    with pytest.raises(ValueError, match="source bytes"):
        prepare_reference_batch([reference_input(), second_input],
                                [SOURCE, SOURCE], capabilities("supports_reference_only"), "sdxl")
