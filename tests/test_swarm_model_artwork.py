"""Pinned Swarm inline artwork with synthetic transport and tiny local fixtures."""
import base64
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from io import BytesIO
from pathlib import Path
import random
from types import SimpleNamespace

from PIL import Image, PngImagePlugin
import pytest

import core.swarm_model_artwork as module
from core.model_artwork import ArtworkRecoveryRequired, ModelArtworkService
from core.model_resource_registry import ModelResourceError
from core.model_selection import ModelSelectionService
from core.swarm_model_artwork import SwarmModelArtwork, SwarmArtworkUnavailable, parse_inline_artwork
from core.swarm_model_import import SwarmModelImportError, parse_describe_model
from core.swarm_model_paths import ModelPathInventory
from tests.test_swarm_model_import import setup, _model_bytes, make_fast_source


@pytest.fixture
def fast_owner(tmp_path):
    configured = make_fast_source(tmp_path)
    importer, model_cache, prepared, paths, previous, selection, _ = configured
    transport = ArtworkTransport(previous.model)
    paths.manager.transport = transport
    artwork = ModelArtworkService(model_cache.registry)
    return SwarmModelArtwork(artwork, importer), artwork, configured, transport


def fast_artwork_review(owner):
    service, _, configured, _ = owner
    _, cache, prepared, _, _, selection, _ = configured
    binding = prepared.bindings[0]
    return service.preview(binding.resource_id, binding.path, subtype="Stable-Diffusion", model_name=binding.path.name,
        expected_registry=cache.registry.snapshot()[1], cache_selection=selection)


def test_fast_artwork_uses_one_hash_each_boundary_and_existing_publication_owner(fast_owner, monkeypatch):
    import core.model_cache as cache_module
    from core.model_use_leases import cache_lock
    service, artwork, configured, transport = fast_owner
    _, cache, prepared, _, _, selection, _ = configured
    binding = prepared.bindings[0]
    with monkeypatch.context() as patch:
        patch.setattr(cache_module, "inspect_model_resource", lambda *a, **k: pytest.fail("Candidates hashed Fast"))
        assert service.candidates(binding.resource_id, binding.path, expected_registry=cache.registry.snapshot()[1],
            cache_selection=selection)[0].model_name == binding.path.name
    reads = []
    original_inspect = cache_module.inspect_model_resource
    def inspected(path, **kwargs):
        reads.append(Path(path)); return original_inspect(path, **kwargs)
    monkeypatch.setattr(cache_module, "inspect_model_resource", inspected)
    monkeypatch.setattr(module, "inspect_model_resource", lambda *a, **k: pytest.fail("Extra artwork hash"))
    reviewed = fast_artwork_review(fast_owner)
    assert reads == [binding.path]
    original_save = cache.registry._save
    writes = []
    def saved(value, token):
        with pytest.raises(ModelResourceError):
            with cache_lock(cache.registry): pass
        with pytest.raises(OSError):
            with binding.path.open("r+b"): pass
        writes.append(True)
        return original_save(value, token)
    monkeypatch.setattr(cache.registry, "_save", saved)
    result = service.apply(reviewed, confirmed=True)
    assert writes and reads == [binding.path] * 2
    monkeypatch.setattr(transport, "post", lambda *a, **k: pytest.fail("Reopen must not reconnect"))
    reopened = ModelArtworkService(cache.registry)
    assert reopened.resolve(result.descriptor).png_bytes == reviewed.artwork.thumbnail_bytes


@pytest.mark.parametrize("change", ["payload", "pin", "folder", "unavailable"])
def test_fast_artwork_stale_or_unavailable_source_preserves_existing_state(fast_owner, change, monkeypatch):
    from tests.test_model_cache import release
    from core.model_use_leases import cache_lock
    service, _, configured, transport = fast_owner
    _, cache, prepared, paths, _, _, _ = configured
    reviewed = fast_artwork_review(fast_owner)
    if change == "payload": transport.model["preview_image"] = data_uri(image_bytes(color="blue"))
    elif change == "pin": release(cache, prepared)
    elif change == "folder": paths.inventory.values["sdmodelfolder"] = paths.inventory.model_root
    else: monkeypatch.setattr(transport, "post", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    before = cache.registry.snapshot()
    with pytest.raises(ModelResourceError): service.apply(reviewed, confirmed=True)
    assert cache.registry.snapshot() == before
    with cache_lock(cache.registry): pass
    with prepared.bindings[0].path.open("r+b"): pass


def image_bytes(fmt="PNG", color="red", *, animated=False):
    image = Image.new("RGB", (80, 40), color)
    stream = BytesIO()
    options = {}
    if fmt == "PNG":
        metadata = PngImagePlugin.PngInfo(); metadata.add_text("prompt", "Synthetic text to discard")
        options["pnginfo"] = metadata
    if animated:
        options.update(save_all=True, append_images=[Image.new("RGB", image.size, "blue")])
    image.save(stream, format=fmt, **options)
    return stream.getvalue()


def data_uri(raw=None, mime="png"):
    return f"data:image/{mime};base64," + base64.b64encode(raw or image_bytes()).decode("ascii")


def payload(value=None):
    return {"model": {"name": "nested/chosen.safetensors", "local": True,
                      "preview_image": data_uri() if value is None else value}}


def parse(value):
    return parse_inline_artwork(value, subtype="LoRA", model_name="nested/chosen.safetensors")


class ArtworkTransport:
    def __init__(self, metadata):
        self.model = {**deepcopy(metadata), "preview_image": data_uri()}
        self.calls = []
        self.after = None

    def post(self, route, data, *, max_bytes):
        assert route == "DescribeModel" and max_bytes == module.MAX_ARTWORK_RESPONSE_BYTES
        self.calls.append((route, deepcopy(data), max_bytes))
        result = {"model": deepcopy(self.model)}
        if self.after: self.after()
        return result


@pytest.fixture
def owner(setup):
    importer, registry, paths, previous, identity, selected = setup
    transport = ArtworkTransport(previous.model)
    paths.manager.transport = transport
    cache = ModelArtworkService(registry)
    return SwarmModelArtwork(cache, importer), cache, registry, paths, transport, identity, selected


def review(owner, **kwargs):
    service, _, registry, _, _, identity, selected = owner
    return service.preview(identity, selected, subtype="LoRA", model_name="nested/chosen.safetensors",
                           expected_registry=registry.snapshot()[1], **kwargs)


@pytest.mark.parametrize("fmt,mime", [("PNG", "png"), ("JPEG", "jpeg"), ("JPEG", "jpg"), ("WEBP", "webp")])
def test_strict_supported_inline_formats_and_documented_jpg_alias(fmt, mime):
    raw = image_bytes(fmt)
    result = parse(payload(data_uri(raw, mime)))
    assert result.raw_bytes == raw and result.format == fmt and (result.width, result.height) == (80, 40)


@pytest.mark.parametrize("value", ["", "  ", "imgs/model_placeholder.jpg", "imgs/legacy_ckpt.jpg"])
def test_placeholders_are_unavailable(value):
    with pytest.raises(SwarmArtworkUnavailable) as exc: parse(payload(value))
    assert exc.value.status == "unavailable"


def test_missing_and_null_preview_are_unavailable():
    for model in ({"name": "nested/chosen.safetensors", "local": True},
                  {"name": "nested/chosen.safetensors", "local": True, "preview_image": None}):
        with pytest.raises(SwarmArtworkUnavailable) as exc: parse({"model": model})
        assert exc.value.status == "unavailable"


@pytest.mark.parametrize("value", ["/ViewSpecial/LoRA/chosen.safetensors?editid=1", "https://example.invalid/image.png",
    "file:///private.png", "data:image/svg+xml;base64,PHN2Zz4=", "data:image/png;charset=utf-8;base64,YQ==",
    "data:image/png;base64,%%%%", "data:image/png;base64,", "data:image/png;base64,YQ===",
    "data:image/png;base64,YR==", "data:image/png;base64,YQ==\n", {"url": "https://example.invalid"}])
def test_references_noncanonical_base64_and_other_representations_are_unsupported(value):
    with pytest.raises(SwarmArtworkUnavailable) as exc: parse(payload(value))
    assert exc.value.status == "unsupported"


def test_mime_mismatch_animation_truncated_and_pixel_bounds_are_unsupported(monkeypatch):
    for value in (data_uri(image_bytes("JPEG"), "png"), data_uri(image_bytes(animated=True)), data_uri(b"truncated")):
        with pytest.raises(SwarmArtworkUnavailable): parse(payload(value))
    monkeypatch.setattr("core.model_artwork.MAX_PIXELS", 1)
    with pytest.raises(SwarmArtworkUnavailable): parse(payload())


def test_separate_budgets_do_not_expand_metadata_parser(monkeypatch):
    image = Image.frombytes("RGB", (750, 750), random.Random(1).randbytes(750 * 750 * 3))
    stream = BytesIO(); image.save(stream, format="PNG")
    value = payload(data_uri(stream.getvalue()))
    assert len(value["model"]["preview_image"]) > 1024 * 1024
    assert parse(value).width == 750
    with pytest.raises(SwarmModelImportError, match="import limit"):
        parse_describe_model(value, subtype="LoRA", model_name="nested/chosen.safetensors")
    too_much_metadata = payload(); too_much_metadata["model"]["future"] = "x" * module.MAX_METADATA_BYTES
    with pytest.raises(SwarmModelImportError, match="metadata limit"): parse(too_much_metadata)
    with monkeypatch.context() as patch:
        patch.setattr(module, "MAX_INLINE_CHARS", 32)
        with pytest.raises(SwarmArtworkUnavailable): parse(payload())
    monkeypatch.setattr(module, "MAX_ARTWORK_RESPONSE_BYTES", 32)
    with pytest.raises(SwarmModelImportError, match="response limit"): parse(payload())


@pytest.mark.parametrize("change", [{"local": False}, {"name": "different.safetensors"}, {"title": 7}])
def test_selected_local_envelope_semantics_remain_required(change):
    value = payload(); value["model"].update(change)
    with pytest.raises(SwarmModelImportError): parse(value)


def test_candidates_are_metadata_only_and_preview_apply_reopen_uses_single_cache(owner, monkeypatch):
    service, cache, registry, _, transport, identity, selected = owner
    with monkeypatch.context() as patch:
        patch.setattr(module, "inspect_model_resource", lambda *_a, **_k: pytest.fail("Candidates hashed model"))
        assert service.candidates(identity, selected, expected_registry=registry.snapshot()[1])[0].subtype == "LoRA"
    assert not transport.calls and not cache.root.exists()
    snapshot, token = registry.snapshot()
    reviewed = review(owner)
    assert registry.snapshot()[1] == token and not cache.root.exists()
    assert reviewed.artwork.source_path is None
    assert reviewed.artwork.descriptor["schema_version"] == 2
    assert reviewed.artwork.descriptor["source"]["kind"] == "swarm_inline"
    assert "path" not in reviewed.artwork.descriptor["source"]
    result = service.apply(reviewed, confirmed=True)
    record = registry.snapshot()[0]["resources"][identity]
    assert record["declarations"] == snapshot["resources"][identity]["declarations"]
    assert "swarm_model_evidence" not in record
    assert record["artwork"] == result.descriptor
    with Image.open(BytesIO(cache.resolve(result.descriptor).png_bytes)) as image:
        assert image.mode == "RGBA" and image.info == {}
    assert len(transport.calls) == 2 and {call[0] for call in transport.calls} == {"DescribeModel"}
    monkeypatch.setattr(transport, "post", lambda *_a, **_k: pytest.fail("Cached reopen queried Swarm"))
    monkeypatch.setattr(module, "inspect_model_resource", lambda *_a, **_k: pytest.fail("Cached reopen hashed model"))
    reopened = ModelArtworkService(registry)
    descriptor, _ = reopened.read(identity)
    assert reopened.resolve(descriptor).png_bytes == reviewed.artwork.thumbnail_bytes
    assert reopened.preview_recovery(result.operation_id).status == "completed"
    assert ModelSelectionService(registry).project()[0][0].artwork_status == "recorded"


def test_apply_holds_model_pin_through_canonical_registry_publication(owner, monkeypatch):
    service, cache, registry, _, _, _, _ = owner
    reviewed = review(owner)
    pins = []
    @contextmanager
    def pin(path, roots):
        pins.append(path)
        try: yield
        finally: pins.pop()
    original = registry._save
    def save(*args):
        assert pins == [reviewed.selected_path]
        return original(*args)
    monkeypatch.setattr(module, "_pinned_model_file", pin)
    monkeypatch.setattr(registry, "_save", save)
    assert service.apply(reviewed, confirmed=True).status == "applied"
    assert not pins


@pytest.mark.parametrize("target", ["wrapper", "nested", "inspection", "binding"])
def test_tampered_review_is_refused_before_new_source_access(owner, target):
    service, cache, _, _, transport, _, _ = owner
    reviewed = review(owner); count = len(transport.calls)
    if target == "wrapper": reviewed = replace(reviewed, model_name="other.safetensors")
    elif target == "nested": reviewed.artwork.descriptor["source"]["model_name"] = "other.safetensors"
    elif target == "inspection": reviewed.inspection.container["metadata"]["tampered"] = "yes"
    else: reviewed.source_binding["server_id"] = "other"
    with pytest.raises(ModelResourceError, match="review changed"): service.apply(reviewed, confirmed=True)
    assert len(transport.calls) == count and not cache.root.exists()


def test_missing_issued_source_guard_and_reconstructed_dto_cannot_apply(owner):
    service, cache, registry, _, transport, _, _ = owner
    reviewed = review(owner); count = len(transport.calls)
    with pytest.raises(ModelResourceError, match="review changed"):
        ModelArtworkService(registry).apply(reviewed.artwork, confirmed=True)
    cache._source_guards.clear()
    with pytest.raises(ModelResourceError, match="expired"): service.apply(reviewed, confirmed=True)
    assert len(transport.calls) == count and not cache.root.exists()


@pytest.mark.parametrize("drift", ["artwork", "mime_alias", "model", "enrollment", "folders", "registry"])
def test_apply_rechecks_exact_source_model_and_registry(owner, drift):
    service, cache, registry, paths, transport, identity, selected = owner
    if drift == "mime_alias": transport.model["preview_image"] = data_uri(image_bytes("JPEG"), "jpeg")
    reviewed = review(owner)
    if drift == "artwork": transport.model["preview_image"] = data_uri(image_bytes(color="blue"))
    elif drift == "mime_alias": transport.model["preview_image"] = transport.model["preview_image"].replace("image/jpeg", "image/jpg")
    elif drift == "model": selected.write_bytes(_model_bytes(b"9876"))
    elif drift == "enrollment": paths.binding["server_id"] = "changed"
    elif drift == "folders": paths.inventory = replace(paths.inventory, fingerprint="changed")
    else:
        value, token = registry.snapshot(); value["resources"][identity]["future"] = {"keep": True}
        registry._save(value, token)
    with pytest.raises(ModelResourceError): service.apply(reviewed, confirmed=True)
    assert not cache.root.exists()


def test_source_changing_during_read_is_held(owner):
    _, cache, _, paths, transport, _, _ = owner
    transport.after = lambda: setattr(paths, "inventory", replace(paths.inventory, fingerprint="changed"))
    with pytest.raises(ModelResourceError, match="changed during"): review(owner)
    assert not cache.root.exists()


@pytest.mark.parametrize("block", ["protected", "managed", "provider", "fast", "remote"])
def test_authority_boundaries_hold_before_any_source_api_or_model_hash(owner, monkeypatch, block):
    service, cache, registry, paths, transport, identity, selected = owner
    if block == "protected": cache.protected_roots = (selected.parent,)
    elif block == "managed": cache.managed_roots = (selected.parent,)
    elif block == "provider": cache.boundary_provider = lambda: ((selected.parent,), ())
    elif block == "fast":
        monkeypatch.setattr(module, "retained_fast_roots", lambda _: (selected.parent,))
    else: paths.binding["endpoint"] = "http://example.invalid:9999"
    monkeypatch.setattr(module, "inspect_model_resource", lambda *_a, **_k: pytest.fail("Forbidden model was hashed"))
    with pytest.raises(ModelResourceError): review(owner)
    assert not transport.calls and not cache.root.exists()


def test_permanent_model_outside_enrolled_role_cannot_be_mapped_by_name(owner, tmp_path):
    service, cache, registry, _, transport, identity, selected = owner
    other = tmp_path / selected.name; other.write_bytes(selected.read_bytes())
    registry.attach_verified_location(identity, module.inspect_model_resource(other), expected_registry=registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="correspondence"):
        service.candidates(identity, other, expected_registry=registry.snapshot()[1])
    assert not transport.calls


def test_cloud_selected_model_refused_before_api_or_native_pin(owner, monkeypatch):
    service, cache, _, _, transport, _, selected = owner
    reviewed = review(owner); count = len(transport.calls)
    original = Path.stat
    def snapshot(path, *args, **kwargs):
        state = original(path, *args, **kwargs)
        return SimpleNamespace(st_mode=state.st_mode, st_file_attributes=0x1000) if path == selected else state
    monkeypatch.setattr(Path, "stat", snapshot)
    monkeypatch.setattr(module, "_pinned_model_file", lambda *_: pytest.fail("Cloud pin attempted"))
    with pytest.raises(ModelResourceError, match="fully local"): service.apply(reviewed, confirmed=True)
    assert len(transport.calls) == count and not cache.root.exists()


@pytest.mark.parametrize("failure", ["link", "registry"])
def test_interrupted_import_uses_canonical_offline_recovery_without_source(owner, monkeypatch, failure):
    import core.model_artwork as canonical
    service, cache, registry, _, transport, identity, _ = owner
    reviewed = review(owner)
    with monkeypatch.context() as patch:
        target, name = (canonical.os, "link") if failure == "link" else (registry, "_save")
        patch.setattr(target, name, lambda *_a, **_k: (_ for _ in ()).throw(OSError("Synthetic interruption")))
        with pytest.raises(ArtworkRecoveryRequired) as exc: service.apply(reviewed, confirmed=True)
    assert cache.read(identity)[0] is None
    monkeypatch.setattr(transport, "post", lambda *_a, **_k: pytest.fail("Recovery contacted source"))
    monkeypatch.setattr(module, "inspect_model_resource", lambda *_a, **_k: pytest.fail("Recovery hashed model"))
    reopened = ModelArtworkService(registry)
    recovered = reopened.preview_recovery(exc.value.operation_id)
    assert recovered.status == "ready"
    result = reopened.recover(recovered, confirmed=True)
    assert reopened.resolve(result.descriptor).png_bytes == reviewed.artwork.thumbnail_bytes


def test_import_repeat_is_noop_and_same_source_repairs_broken_cache(owner):
    service, cache, registry, _, _, identity, _ = owner
    initial = service.apply(review(owner), confirmed=True)
    before = registry.path.read_bytes()
    assert service.apply(review(owner), confirmed=True).status == "unchanged"
    assert registry.path.read_bytes() == before
    old = cache.root / initial.operation_id / "thumbnail.png"; old.write_bytes(b"retained corrupt data")
    repaired = service.apply(review(owner), confirmed=True)
    assert repaired.operation_id != initial.operation_id and old.read_bytes() == b"retained corrupt data"
    assert cache.resolve(cache.read(identity)[0]).png_bytes


def test_cancel_before_request_and_after_response_creates_no_cache(owner):
    service, cache, _, _, transport, _, _ = owner
    with pytest.raises(InterruptedError): review(owner, should_cancel=lambda: True)
    assert not transport.calls
    cancelled = [False]
    transport.after = lambda: cancelled.__setitem__(0, True)
    with pytest.raises(InterruptedError): review(owner, should_cancel=lambda: cancelled[0])
    assert not cache.root.exists()


def test_unavailable_source_and_user_confirmation_preserve_prior_association(owner):
    service, cache, registry, _, transport, identity, _ = owner
    result = service.apply(review(owner), confirmed=True)
    reviewed = review(owner); count = len(transport.calls)
    with pytest.raises(ModelResourceError, match="Confirm"): service.apply(reviewed)
    assert len(transport.calls) == count
    transport.model["preview_image"] = "/ViewSpecial/LoRA/chosen.safetensors"
    with pytest.raises(SwarmArtworkUnavailable): service.apply(reviewed, confirmed=True)
    assert cache.read(identity)[0] == result.descriptor
