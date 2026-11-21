"""Explicit artwork lifecycle and faults; tiny synthetic models/images only."""
from copy import deepcopy
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, PngImagePlugin
import pytest

import core.model_artwork as artwork
from core.model_artwork import ModelArtworkService, ArtworkRecoveryRequired, project_artwork
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, inspect_model_resource
from tests.test_model_selection import _model


def picture(path, *, color="red", fmt="PNG", size=(80, 40), metadata=False):
    image = Image.new("RGB", size, color)
    options = {}
    if metadata:
        info = PngImagePlugin.PngInfo(); info.add_text("prompt", "Synthetic untrusted text")
        options["pnginfo"] = info
    image.save(path, format=fmt, **options)
    return path


@pytest.fixture
def owner(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "state" / "models.json")
    model = _model(tmp_path / "model.safetensors")
    identity = registry.register(inspect_model_resource(model), role="checkpoint", family="SDXL",
                                 expected_registry=registry.snapshot()[1])
    path = picture(tmp_path / "chosen.png", metadata=True)
    return ModelArtworkService(registry), identity, path


def preview(owner, **kwargs):
    service, identity, path = owner
    return service.preview_local(identity, path, expected_registry=service.registry.snapshot()[1], **kwargs)


def test_explicit_preview_apply_reopen_remove_preserves_source_and_other_record_fields(owner, monkeypatch):
    service, identity, path = owner
    value, token = service.registry.snapshot()
    value["future_registry"] = {"untouched": [1, 2]}
    value["resources"][identity]["future"] = {"keep": True}
    service.registry._save(value, token)
    raw = path.read_bytes(); before = service.registry.path.read_bytes()
    review = preview(owner)
    assert not service.root.exists() and service.registry.path.read_bytes() == before
    assert review.before is None and review.descriptor["content_rating"] == "unknown"
    with Image.open(BytesIO(review.thumbnail_bytes)) as image:
        assert image.mode == "RGBA" and not image.info and image.size == (80, 40)
    result = service.apply(review, confirmed=True)
    assert result.status == "applied" and path.read_bytes() == raw
    value = service.registry.snapshot()[0]
    assert value["future_registry"] == {"untouched": [1, 2]}
    assert value["resources"][identity]["future"] == {"keep": True}
    reopened = ModelArtworkService(service.registry)
    descriptor, token = reopened.read(identity)
    path.unlink()  # saved artwork survives removal of its explicitly chosen source
    monkeypatch.setattr(reopened, "_source", lambda *_: pytest.fail("Passive reopen read source"))
    image = reopened.resolve(descriptor)
    assert image.png_bytes == review.thumbnail_bytes
    recovered = reopened.preview_recovery(result.operation_id)
    assert recovered.status == "completed"
    assert reopened.recover(recovered, confirmed=True).status == "unchanged"
    removed = reopened.remove(identity, expected_registry=token, expected_descriptor=descriptor, confirmed=True)
    assert removed.status == "removed" and reopened.read(identity)[0] is None
    assert reopened.resolve(descriptor).png_bytes == review.thumbnail_bytes


@pytest.mark.parametrize("fmt,extension", [("PNG", "png"), ("JPEG", "jpg"), ("WEBP", "webp")])
def test_supported_stills_resize_and_strip_metadata(owner, tmp_path, fmt, extension):
    service, identity, _ = owner
    path = picture(tmp_path / f"still.{extension}", fmt=fmt, size=(1024, 256))
    review = service.preview_local(identity, path, expected_registry=service.registry.snapshot()[1])
    assert (review.width, review.height, review.format) == (1024, 256, fmt)
    assert (review.descriptor["thumbnail"]["width"], review.descriptor["thumbnail"]["height"]) == (512, 128)
    assert service.apply(review, confirmed=True).status == "applied"


@pytest.mark.parametrize("fault", ["invalid", "extension", "animated", "oversize_bytes", "oversize_pixels"])
def test_malformed_or_unsupported_images_do_not_change_registry_or_create_cache(owner, monkeypatch, fault):
    service, _, path = owner
    before = service.registry.path.read_bytes()
    if fault == "invalid": path.write_bytes(b"not an image")
    elif fault == "extension": picture(path, fmt="JPEG")
    elif fault == "animated":
        Image.new("RGB", (5, 5), "red").save(path, save_all=True, append_images=[Image.new("RGB", (5, 5), "blue")])
    elif fault == "oversize_bytes": monkeypatch.setattr(artwork, "MAX_SOURCE_BYTES", 1)
    else: monkeypatch.setattr(artwork, "MAX_PIXELS", 1)
    with pytest.raises(ModelResourceError): preview(owner)
    assert before == service.registry.path.read_bytes() and not service.root.exists()


@pytest.mark.parametrize("boundary", ["protected", "managed", "changed"])
def test_boundaries_hold_before_image_read(owner, monkeypatch, boundary):
    old, identity, path = owner
    options = {"protected_roots": (path,)} if boundary == "protected" else {"managed_roots": (path,)} if boundary == "managed" else {"boundary_provider": lambda: ((path,), ())}
    service = ModelArtworkService(old.registry, **options)
    original = artwork._bounded_read
    def bounded(target, *args):
        if target == path: pytest.fail("Forbidden image was read")
        return original(target, *args)
    monkeypatch.setattr(artwork, "_bounded_read", bounded)
    with pytest.raises(ModelResourceError):
        service.preview_local(identity, path, expected_registry=old.registry.snapshot()[1])
    assert not service.root.exists()


@pytest.mark.parametrize("field", ["resource", "bytes", "descriptor", "before", "source", "registry"])
def test_tampered_issued_review_never_writes(owner, field):
    service, _, _ = owner
    review = preview(owner); before = service.registry.path.read_bytes()
    if field == "resource": review = replace(review, resource_id="sha256:" + "0" * 64)
    elif field == "bytes": review = replace(review, thumbnail_bytes=review.thumbnail_bytes + b"x")
    elif field == "descriptor": review.descriptor["thumbnail"]["width"] += 1
    elif field == "before": review = replace(review, before={"fake": True})
    elif field == "source": review = replace(review, source_path=review.source_path.with_name("other.png"))
    else: review = replace(review, registry_token="0" * 64)
    with pytest.raises(ModelResourceError, match="review"):
        service.apply(review, confirmed=True)
    assert service.registry.path.read_bytes() == before and not service.root.exists()


def test_apply_rechecks_source_and_registry_and_requires_confirmation(owner):
    service, identity, path = owner
    review = preview(owner)
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.apply(review)
    picture(path, color="blue")
    with pytest.raises(ModelResourceError, match="source image changed"):
        service.apply(review, confirmed=True)
    assert not service.root.exists()
    review = preview(owner)
    value, token = service.registry.snapshot(); value["resources"][identity]["extra"] = 1
    service.registry._save(value, token)
    with pytest.raises(ModelResourceError, match="registry changed"):
        service.apply(review, confirmed=True)
    assert not service.root.exists()


def test_repeat_choice_is_noop_and_does_not_replace_unknown_descriptor_fields(owner):
    service, identity, _ = owner
    result = service.apply(preview(owner), confirmed=True)
    before = service.registry.path.read_bytes()
    review = preview(owner)
    assert review.descriptor == result.descriptor
    assert service.apply(review, confirmed=True).status == "unchanged"
    assert service.registry.path.read_bytes() == before
    value, token = service.registry.snapshot()
    value["resources"][identity]["artwork"]["schema_version"] = 77
    value["resources"][identity]["artwork"]["future"] = {"preserve": True}
    service.registry._save(value, token)
    before = service.registry.path.read_bytes()
    with pytest.raises(ModelResourceError, match="unsupported"): preview(owner)
    assert project_artwork(value["resources"][identity], identity) == (None, "unsupported")
    assert service.registry.path.read_bytes() == before


def test_replacement_retains_prior_cache_and_local_fields(owner):
    service, identity, path = owner
    previous = service.apply(preview(owner), confirmed=True)
    old_image = service.resolve(previous.descriptor).png_bytes
    picture(path, color="blue")
    reviewed = preview(owner)
    assert reviewed.before == previous.descriptor
    result = service.apply(reviewed, confirmed=True)
    assert result.descriptor != previous.descriptor
    assert service.resolve(previous.descriptor).png_bytes == old_image
    assert service.resolve(result.descriptor).png_bytes != old_image


@pytest.mark.parametrize("fault", ["missing", "corrupt"])
def test_reselecting_same_original_repairs_unavailable_cache_in_new_operation(owner, fault):
    service, identity, _ = owner
    previous = service.apply(preview(owner), confirmed=True)
    old = service.root / previous.operation_id / "thumbnail.png"
    if fault == "missing": old.unlink()
    else: old.write_bytes(b"corrupt retained data")
    reviewed = preview(owner)
    assert reviewed.before == previous.descriptor
    assert reviewed.descriptor["operation_id"] != previous.operation_id
    assert service.read(identity)[0] == previous.descriptor
    result = service.apply(reviewed, confirmed=True)
    reopened = ModelArtworkService(service.registry)
    descriptor, _ = reopened.read(identity)
    assert descriptor == result.descriptor
    assert reopened.resolve(descriptor).png_bytes == reviewed.thumbnail_bytes
    assert (not old.exists()) if fault == "missing" else old.read_bytes() == b"corrupt retained data"


@pytest.mark.parametrize("failure", ["link", "registry"])
def test_interrupted_publication_recovers_exact_attempt_without_source(owner, monkeypatch, failure):
    service, identity, path = owner
    previous = service.apply(preview(owner), confirmed=True)
    picture(path, color="blue")
    review = preview(owner)
    with monkeypatch.context() as patch:
        target, name = (artwork.os, "link") if failure == "link" else (service.registry, "_save")
        def fail(*_args, **_kwargs): raise OSError("Synthetic interruption")
        patch.setattr(target, name, fail)
        with pytest.raises(ArtworkRecoveryRequired) as error:
            service.apply(review, confirmed=True)
    assert service.read(identity)[0] == previous.descriptor
    path.unlink()
    reopened = ModelArtworkService(service.registry)
    recovery = reopened.preview_recovery(error.value.operation_id)
    assert recovery.status == "ready", recovery
    result = reopened.recover(recovery, confirmed=True)
    assert result.status == "applied" and result.descriptor == review.descriptor
    assert reopened.preview_recovery(result.operation_id).status == "completed"


def test_failure_before_staging_keeps_old_association_and_holds_recovery(owner, monkeypatch):
    service, identity, path = owner
    previous = service.apply(preview(owner), confirmed=True)
    picture(path, color="blue"); review = preview(owner)
    original = artwork.atomic_verified_bytes
    def fail(path, *args, **kwargs):
        if path.name == "staged.png": raise OSError("Synthetic disk full")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(artwork, "atomic_verified_bytes", fail)
    with pytest.raises(ArtworkRecoveryRequired) as error: service.apply(review, confirmed=True)
    recovery = service.preview_recovery(error.value.operation_id)
    assert recovery.status == "held" and service.read(identity)[0] == previous.descriptor
    with pytest.raises(ModelResourceError): service.recover(recovery, confirmed=True)


def test_no_clobber_collision_retains_foreign_bytes_and_prior_association(owner, monkeypatch):
    service, identity, _ = owner
    review = preview(owner)
    original = service._publish
    def foreign(folder, descriptor, should_cancel=None):
        (folder / "thumbnail.png").write_bytes(b"foreign")
        return original(folder, descriptor, should_cancel)
    monkeypatch.setattr(service, "_publish", foreign)
    with pytest.raises(ArtworkRecoveryRequired) as error: service.apply(review, confirmed=True)
    assert (service.root / error.value.operation_id / "thumbnail.png").read_bytes() == b"foreign"
    assert service.read(identity)[0] is None
    assert service.preview_recovery(error.value.operation_id).status == "held"


def test_cancellation_before_and_after_staging_preserves_association(owner, monkeypatch):
    service, identity, _ = owner
    review = preview(owner)
    with pytest.raises(InterruptedError): service.apply(review, confirmed=True, should_cancel=lambda: True)
    assert not service.root.exists()
    original = service._publish
    def cancelled(folder, descriptor, should_cancel=None):
        raise InterruptedError("Synthetic cancellation")
    monkeypatch.setattr(service, "_publish", cancelled)
    with pytest.raises(ArtworkRecoveryRequired) as error: service.apply(review, confirmed=True)
    assert service.read(identity)[0] is None
    monkeypatch.setattr(service, "_publish", original)
    recovery = service.preview_recovery(error.value.operation_id)
    assert recovery.status == "ready"
    assert service.recover(recovery, confirmed=True).status == "applied"


def test_changed_registry_or_tampered_recovery_never_replays(owner, monkeypatch):
    service, identity, _ = owner
    with monkeypatch.context() as patch:
        patch.setattr(service.registry, "_save", lambda *_: (_ for _ in ()).throw(OSError("Synthetic failure")))
        with pytest.raises(ArtworkRecoveryRequired) as error: service.apply(preview(owner), confirmed=True)
    recovery = service.preview_recovery(error.value.operation_id)
    bad = replace(recovery, descriptor={**recovery.descriptor, "future": 1})
    with pytest.raises(ModelResourceError, match="review changed"): service.recover(bad, confirmed=True)
    value, token = service.registry.snapshot(); value["resources"][identity]["note"] = "new"
    service.registry._save(value, token)
    with pytest.raises(ModelResourceError, match="registry changed"): service.recover(recovery, confirmed=True)
    assert service.preview_recovery(error.value.operation_id).status == "held"


def test_resolve_refuses_corrupt_missing_rebound_or_protected_cache(owner):
    service, identity, _ = owner
    result = service.apply(preview(owner), confirmed=True)
    wrong = deepcopy(result.descriptor); wrong["resource_id"] = "sha256:" + "0" * 64
    with pytest.raises(ModelResourceError, match="receipt"): service.resolve(wrong)
    guarded = ModelArtworkService(service.registry, protected_roots=(service.root,))
    with pytest.raises(ModelResourceError): guarded.resolve(result.descriptor)
    target = service.root / result.operation_id / "thumbnail.png"
    target.write_bytes(b"changed")
    with pytest.raises(ModelResourceError): service.resolve(result.descriptor)
    target.unlink()
    with pytest.raises((OSError, ModelResourceError)): service.resolve(result.descriptor)


def test_remove_requires_exact_current_choice_and_never_deletes_cache(owner):
    service, identity, _ = owner
    result = service.apply(preview(owner), confirmed=True)
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.remove(identity, expected_registry=result.registry_token, expected_descriptor=result.descriptor)
    wrong = {**result.descriptor, "operation_id": "0" * 32}
    with pytest.raises(ModelResourceError, match="choice changed"):
        service.remove(identity, expected_registry=result.registry_token, expected_descriptor=wrong, confirmed=True)
    service.remove(identity, expected_registry=result.registry_token, expected_descriptor=result.descriptor, confirmed=True)
    assert service.resolve(result.descriptor).png_bytes


@pytest.mark.parametrize("phase", ["before_registry_publish", "after_registry_publish"])
def test_canonical_registry_pending_recovery_precedes_artwork_recovery(owner, monkeypatch, phase):
    import core.model_resource_registry as registry_module
    from core.model_resource_registry import ResourceRecoveryRequired
    service, identity, _ = owner
    review = preview(owner)
    with monkeypatch.context() as patch:
        if phase == "before_registry_publish":
            original = registry_module.atomic_verified_bytes
            def fail(path, *args, **kwargs):
                if path == service.registry.path: raise OSError("Synthetic interruption after pending receipt")
                return original(path, *args, **kwargs)
            patch.setattr(registry_module, "atomic_verified_bytes", fail)
        else:
            patch.setattr(service.registry, "_finish_recovery", lambda *_: (_ for _ in ()).throw(OSError("Synthetic interrupted readback")))
        with pytest.raises(ArtworkRecoveryRequired) as error: service.apply(review, confirmed=True)
    with pytest.raises(ResourceRecoveryRequired): service.preview_recovery(error.value.operation_id)
    assert service.registry.recover() == ("unchanged" if phase == "before_registry_publish" else "committed")
    reopened = ModelArtworkService(service.registry)
    recovery = reopened.preview_recovery(error.value.operation_id)
    assert recovery.status == ("ready" if phase == "before_registry_publish" else "completed")
    assert reopened.recover(recovery, confirmed=True).descriptor == review.descriptor
    assert reopened.resolve(reopened.read(identity)[0]).png_bytes == review.thumbnail_bytes


@pytest.mark.parametrize("target_kind", ["source", "cache", "receipt"])
def test_cloud_files_are_rejected_before_content_read_or_native_pin(owner, monkeypatch, target_kind):
    service, _, path = owner
    review = preview(owner)
    result = service.apply(review, confirmed=True) if target_kind != "source" else None
    target = path if target_kind == "source" else service.root / result.operation_id / ("thumbnail.png" if target_kind == "cache" else "receipt.json")
    original_stat, original_read = Path.stat, artwork._bounded_read
    def snapshot(candidate, *args, **kwargs):
        state = original_stat(candidate, *args, **kwargs)
        if candidate == target:
            return SimpleNamespace(st_mode=state.st_mode, st_size=state.st_size, st_file_attributes=0x1000)
        return state
    def read(candidate, *args, **kwargs):
        if candidate == target: pytest.fail("Cloud artwork was hydrated")
        return original_read(candidate, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", snapshot)
    monkeypatch.setattr(artwork, "_bounded_read", read)
    if target_kind == "source":
        monkeypatch.setattr(artwork, "_pinned_model_file", lambda *_: pytest.fail("Cloud source native pin attempted"))
        with pytest.raises(ModelResourceError, match="fully local"): service.apply(review, confirmed=True)
    else:
        with pytest.raises(ModelResourceError, match="fully local"): service.resolve(result.descriptor)


def test_changed_boundary_provider_holds_cached_reads(owner, monkeypatch):
    service, _, _ = owner
    result = service.apply(preview(owner), confirmed=True)
    service.boundary_provider = lambda: ((), (service.root,))
    monkeypatch.setattr(artwork, "_bounded_read", lambda *_: pytest.fail("Changed boundaries read cache"))
    with pytest.raises(ModelResourceError, match="locations changed"): service.resolve(result.descriptor)


def test_source_read_identity_change_is_rejected(owner, monkeypatch):
    service, _, path = owner
    original = artwork._bounded_read
    def read(candidate, *args, **kwargs):
        if candidate == path: raise ModelResourceError("Synthetic file identity changed while reading")
        return original(candidate, *args, **kwargs)
    monkeypatch.setattr(artwork, "_bounded_read", read)
    with pytest.raises(ModelResourceError, match="identity changed"): preview(owner)
    assert not service.root.exists()


def test_inline_source_requires_issued_guard_and_never_fakes_local_provenance(owner):
    from contextlib import contextmanager
    from core.swarm_model_import import PINNED_SWARM_REVISION
    service, identity, path = owner
    local = service.apply(preview(owner), confirmed=True)
    source = {"kind": "swarm_inline", "endpoint": "http://127.0.0.1:9999", "server_id": "synthetic",
              "source_revision": PINNED_SWARM_REVISION, "folder_fingerprint": "a" * 64,
              "subtype": "Stable-Diffusion", "model_name": "model.safetensors", "data_uri_sha256": "b" * 64}
    entered = []
    @contextmanager
    def guard(**kwargs):
        entered.append(True)
        try: yield
        finally: entered.append(False)
    with pytest.raises(ModelResourceError, match="qualified"):
        service._preview_imported(identity, path.read_bytes(), source, expected_registry=service.registry.snapshot()[1], source_guard=None)
    review = service._preview_imported(identity, path.read_bytes(), source,
        expected_registry=service.registry.snapshot()[1], source_guard=guard)
    assert review.source_path is None and review.descriptor["schema_version"] == 2
    assert "path" not in review.descriptor["source"] and review.before == local.descriptor
    result = service.apply(review, confirmed=True)
    assert entered == [True, False]
    reopened = ModelArtworkService(service.registry)
    assert reopened.resolve(result.descriptor).png_bytes == review.thumbnail_bytes
    assert reopened.resolve(local.descriptor).png_bytes
    reopened.remove(identity, expected_registry=result.registry_token, expected_descriptor=result.descriptor, confirmed=True)
    assert reopened.read(identity)[0] is None


def test_source_kind_schema_validation_retains_unknown_versions_without_reads(owner):
    from core.model_artwork import validate_descriptor
    service, identity, _ = owner
    value = preview(owner).descriptor
    assert validate_descriptor({**value, "future_extension": {"keep": 1}})["future_extension"] == {"keep": 1}
    for changed in ({**value, "schema_version": 2}, {**value, "schema_version": 99},
                    {**value, "source": {**value["source"], "kind": "swarm_inline"}}):
        with pytest.raises(ModelResourceError): validate_descriptor(changed, resource_id=identity)
    assert not service.root.exists()
