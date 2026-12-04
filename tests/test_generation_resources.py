import pytest

from core.generation_resources import discover_swarm_models


HASH = "a" * 64


class ListingTransport:
    def __init__(self, files):
        self.files = files
        self.calls = []

    def post(self, route, payload):
        self.calls.append((route, payload))
        assert route == "ListModels"
        return {"folders": [], "files": self.files}


def row(name, *, hash_sha256="0x" + HASH, **changes):
    return {"name": name, "hash_sha256": hash_sha256,
            "local": True, "is_supported_model_format": True,
            "compat_class": "stable-diffusion-xl-v1", **changes}


def test_discovery_uses_only_read_only_bounded_local_list_and_exact_cached_hash():
    transport = ListingTransport([
        row("models/alias-two.safetensors"),
        row("models/alias-one.safetensors", hash_sha256=HASH.upper()),
        row("models/similar-name.safetensors", hash_sha256="b" * 64),
        row("models/uncached.safetensors", hash_sha256=""),
        row("models/remote.safetensors", local=False),
        row("models/unsupported.safetensors", is_supported_model_format=False),
    ])
    candidates = discover_swarm_models(transport, "synthetic-session", HASH)
    assert [item["name"] for item in candidates] == [
        "models/alias-one.safetensors", "models/alias-two.safetensors"]
    assert all(item["cached_tensor_sha256"] == HASH for item in candidates)
    assert transport.calls == [("ListModels", {
        "session_id": "synthetic-session", "path": "", "depth": 20,
        "subtype": "Stable-Diffusion", "allowRemote": False, "dataImages": False,
    })]


@pytest.mark.parametrize(("role", "subtype"), [
    ("checkpoint", "Stable-Diffusion"), ("lora", "LoRA"),
    ("vae", "VAE"), ("text_encoder", "Clip"),
    ("controlnet", "ControlNet"), ("control_model", "ControlNet"),
])
def test_discovery_maps_category_to_explicit_swarm_subtype_without_executable_claim(role, subtype):
    transport = ListingTransport([row("exact.safetensors")])
    result = discover_swarm_models(transport, "session", HASH, role=role)
    assert result[0]["role"] == role and result[0]["subtype"] == subtype
    assert transport.calls[0][1]["subtype"] == subtype


def test_missing_cached_hash_never_gets_computed_or_guessed():
    transport = ListingTransport([row("same-title.safetensors", hash_sha256=""),
                                  row("same-title-copy.safetensors", hash_sha256=None),
                                  row("malformed.safetensors", hash_sha256="invalid", hash=HASH)])
    assert discover_swarm_models(transport, "session", HASH) == ()
    assert len(transport.calls) == 1


@pytest.mark.parametrize("bad", [
    [{"name": "../outside.safetensors", "hash_sha256": HASH, "local": True,
      "is_supported_model_format": True}],
    [row("/absolute.safetensors")],
    [row("same.safetensors", hash_sha256=HASH, hash="0x" + "b" * 64)],
    [row("same.safetensors"), row("same.safetensors", compat_class="sd1")],
    [None],
])
def test_malformed_or_conflicting_list_fails_closed(bad):
    with pytest.raises(ValueError):
        discover_swarm_models(ListingTransport(bad), "session", HASH)


def test_unbounded_or_invalid_requests_fail_before_transport():
    transport = ListingTransport([])
    for kwargs in ({"role": "wildcard"}, {"selected_tensor_sha256": "short"},
                   {"session_id": "bad\nsession"}):
        arguments = {"session_id": "session", "selected_tensor_sha256": HASH,
                     "role": "checkpoint", **kwargs}
        with pytest.raises(ValueError):
            discover_swarm_models(transport, **arguments)
    assert transport.calls == []
    with pytest.raises(ValueError, match="unsupported model list"):
        discover_swarm_models(ListingTransport([{}] * 20_001), "session", HASH)
