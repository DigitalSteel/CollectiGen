import pytest

from core.annotation import GenerationResource
from core.generation_swarm_components import prepare_swarm_components


FULL = "a" * 64
TENSOR = "b" * 64
CAP = "capability-fingerprint"
PARAMETERS = {key: {} for key in ("model", "automaticvae", "vae", "loras",
    "loraweights", "loratencweights", "cliplmodel", "t5xxlmodel",
    "qwenmodel", "mistralmodel")}


def resource(identifier, role, full, *, weights=None):
    return GenerationResource(id=identifier, role=role, name="Catalog " + identifier,
        hashes={"sha256": full}, weights=weights or {})


def binding(item, name, tensor, *, family="stable-diffusion-xl-v1", model_class="", slot=None):
    return {"role": item.role, "resource_id": "sha256:" + item.hashes["sha256"],
            "name": name, "tensor_sha256": tensor, "verified": True,
            "capability_fingerprint": CAP, "family": family,
            "model_class": model_class, "slot": slot}


def setup(family="stable-diffusion-xl-v1", model_class=""):
    main = resource("main", "checkpoint", FULL)
    request = {"resources": [main], "model_hash": FULL, "model": ""}
    bindings = {"main": binding(main, "models/exact.safetensors", TENSOR,
                                family=family, model_class=model_class)}
    capabilities = {"fingerprint": CAP, "parameters": PARAMETERS,
                    "supported_families": [family]}
    return request, bindings, capabilities


def add(request, bindings, identifier, role, full, tensor, *, slot=None, weights=None):
    item = resource(identifier, role, full, weights=weights)
    request["resources"].append(item)
    bindings[identifier] = binding(item, f"models/{identifier}.safetensors", tensor, slot=slot)
    return item


def test_sdxl_maps_exact_checkpoint_vae_and_ordered_loras_with_explicit_zero_weights():
    request, bindings, caps = setup()
    add(request, bindings, "vae", "vae", "c" * 64, "d" * 64)
    add(request, bindings, "first", "lora", "e" * 64, "f" * 64,
        weights={"model": 0, "text_encoder": 0.25})
    add(request, bindings, "second", "lora", "1" * 64, "2" * 64,
        weights={"model": 1.5, "text_encoder": 0})
    result = prepare_swarm_components(request, bindings, caps)
    assert result["payload"] == {"model": "models/exact.safetensors", "automaticvae": False,
        "vae": "models/vae.safetensors",
        "loras": "models/first.safetensors,models/second.safetensors",
        "loraweights": "0,1.5", "loratencweights": "0.25,0"}
    assert result["expected_params"]["loras"] == ["models/first.safetensors", "models/second.safetensors"]
    assert [(row["param"], row["name"]) for row in result["expected_models"]] == [
        ("model", "models/exact.safetensors"), ("vae", "models/vae.safetensors"),
        ("loras", "models/first.safetensors"), ("loras", "models/second.safetensors")]
    assert result["resources"][0]["full_file_sha256"] == FULL
    assert result["resources"][0]["tensor_sha256"] == TENSOR
    assert result["notes"]["pair_qualified"] is False


def test_sdxl_maps_one_exact_neutral_controlnet_resource_without_guessing_preprocessing():
    request, bindings, caps = setup()
    caps["parameters"] = {**PARAMETERS, "controlnetmodel": {}}
    selected = add(request, bindings, "guide", "controlnet", "c" * 64, "d" * 64)
    bindings["guide"]["role"] = "control_model"
    result = prepare_swarm_components(request, bindings, caps)
    assert result["payload"]["controlnetmodel"] == "models/guide.safetensors"
    assert result["expected_models"][-1] == {"param": "controlnetmodel",
        "name": "models/guide.safetensors", "tensor_sha256": "d" * 64}
    assert result["resources"][-1]["full_file_sha256"] == selected.hashes["sha256"]


@pytest.mark.parametrize(("family", "model_class", "slots"), [
    ("flux-1", "flux.1-dev", ("cliplmodel", "t5xxlmodel")),
    ("anima", "anima", ("qwenmodel",)),
    ("flux-2", "flux.2-dev", ("mistralmodel",)),
])
def test_modular_families_require_exact_explicit_slots(family, model_class, slots):
    request, bindings, caps = setup(family, model_class)
    with pytest.raises(ValueError, match="requires exact bound companions"):
        prepare_swarm_components(request, bindings, caps)
    add(request, bindings, "vae", "vae", "c" * 64, "d" * 64)
    for index, slot in enumerate(slots):
        add(request, bindings, f"encoder{index}", "text_encoder",
            str(index + 1) * 64, str(index + 3) * 64, slot=slot)
    result = prepare_swarm_components(request, bindings, caps)
    assert set(result["payload"]) == {"model", "automaticvae", "vae", *slots}
    assert [row["param"] for row in result["expected_models"]] == ["model", "vae", *slots]


def test_flux2_klein_and_unreviewed_variants_do_not_inherit_dev_mapping():
    request, bindings, caps = setup("flux-2-klein-4b", "flux.2-klein-4b")
    with pytest.raises(ValueError, match="no reviewed Swarm component mapping"):
        prepare_swarm_components(request, bindings, caps)
    request, bindings, caps = setup("flux-2", "flux.2-klein-4b")
    with pytest.raises(ValueError, match="no reviewed component mapping"):
        prepare_swarm_components(request, bindings, caps)


@pytest.mark.parametrize("mutation", [
    lambda req, bound: bound.pop("main"),
    lambda req, bound: bound["main"].update(resource_id="sha256:" + "c" * 64),
    lambda req, bound: bound["main"].update(tensor_sha256="missing"),
    lambda req, bound: bound["main"].update(verified=False),
    lambda req, bound: bound["main"].update(capability_fingerprint="stale"),
    lambda req, bound: req["resources"][0].extras.update(unknown="directive"),
    lambda req, bound: req["resources"][0].extra_fields.update(future="directive"),
    lambda req, bound: req.update(unknown_setting="directive"),
])
def test_missing_stale_or_unknown_binding_fields_fail_closed(mutation):
    request, bindings, caps = setup()
    mutation(request, bindings)
    with pytest.raises(ValueError):
        prepare_swarm_components(request, bindings, caps)


def test_ambiguous_encoder_slots_and_unbound_selected_resource_fail():
    request, bindings, caps = setup("flux-1", "flux.1-dev")
    add(request, bindings, "vae", "vae", "c" * 64, "d" * 64)
    add(request, bindings, "first", "text_encoder", "e" * 64, "f" * 64,
        slot="cliplmodel")
    add(request, bindings, "second", "text_encoder", "1" * 64, "2" * 64,
        slot="cliplmodel")
    with pytest.raises(ValueError, match="same Swarm parameter slot"):
        prepare_swarm_components(request, bindings, caps)
    bindings["second"]["slot"] = None
    with pytest.raises(ValueError, match="exact text-encoder parameter slot"):
        prepare_swarm_components(request, bindings, caps)
    bindings["second"]["slot"] = "t5xxlmodel"
    del bindings["second"]
    with pytest.raises(ValueError, match="verified local Swarm binding"):
        prepare_swarm_components(request, bindings, caps)


@pytest.mark.parametrize("bad_weight", [float("nan"), float("inf"), "0", 11, True])
def test_lora_weights_are_explicit_finite_numbers(bad_weight):
    request, bindings, caps = setup()
    add(request, bindings, "lora", "lora", "c" * 64, "d" * 64,
        weights={"model": bad_weight, "text_encoder": 0})
    with pytest.raises(ValueError, match="explicit finite"):
        prepare_swarm_components(request, bindings, caps)
