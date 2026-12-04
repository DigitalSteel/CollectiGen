from __future__ import annotations

import hashlib
import json
import os
import shutil
from contextlib import contextmanager
from dataclasses import replace

import pytest


@pytest.mark.parametrize('dtype', ['F8_E4M3', 'F8_E5M2', 'F8_E4M3FNUZ', 'F8_E5M2FNUZ'])
def test_fp8_header_inspection_preserves_exact_byte_bounds(dtype):
    from core.model_resource_registry import _header, ModelResourceError
    import json
    raw = json.dumps({'w': {'dtype': dtype, 'shape': [2, 3], 'data_offsets': [0, 6]}}).encode()
    assert _header(raw, 6)['dtypes'] == [dtype]
    with pytest.raises(ModelResourceError):
        _header(raw, 12)
    bad = json.dumps({'w': {'dtype': dtype, 'shape': [2, 3], 'data_offsets': [0, 12]}}).encode()
    with pytest.raises(ModelResourceError):
        _header(bad, 12)
from PIL import Image

import core.model_resource_registry as module
from core.annotation import GenerationResource
from core.model_resource_registry import ModelResourceError, ModelResourceRegistry, ResourceRecoveryRequired, inspect_model_resource


def model_file(path, *, payload=b"\x00\x00\x80\x3f", metadata=None):
    header = {"weight": {"dtype": "F32", "shape": [len(payload) // 4], "data_offsets": [0, len(payload)]},
              "__metadata__": metadata or {"source": "synthetic"}}
    raw = json.dumps(header).encode("utf-8")
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + payload)
    return path


def register(registry, path, **kwargs):
    inspection = inspect_model_resource(path)
    return registry.register(inspection, role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1], **kwargs)


def test_attach_exact_copy_preserves_all_nonlocation_fields_and_duplicate_is_noop(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    original = model_file(tmp_path / "original.safetensors")
    identity = register(registry, original, source="retained source", license_note="retained license")
    snapshot, token = registry.snapshot()
    record = snapshot["resources"][identity]
    record["user"] = {"display_name": "Original name", "notes": "Keep", "favorite": True, "future": [1]}
    record["lineage"] = [{"future_claim": {"preserve": True}}]
    record["future"] = {"opaque": 42}
    record["locations"][0]["future_location"] = "keep"
    registry._save(snapshot, token)
    before, token = registry.snapshot()
    copy = tmp_path / "copy.safetensors"; copy.write_bytes(original.read_bytes())
    inspected = inspect_model_resource(copy)
    assert registry.attach_verified_location(identity, inspected, expected_registry=token) == identity
    after, current = registry.snapshot()
    old_record, new_record = before["resources"][identity], after["resources"][identity]
    assert {key: value for key, value in old_record.items() if key != "locations"} == {
        key: value for key, value in new_record.items() if key != "locations"}
    assert new_record["locations"][0] == old_record["locations"][0]
    assert len(new_record["locations"]) == 2
    monkeypatch.setattr(registry, "_save", lambda *args: pytest.fail("Unchanged duplicate must not publish"))
    registry.attach_verified_location(identity, inspected, expected_registry=current)
    assert registry.snapshot()[1] == current


def test_attach_copy_wrong_target_missing_record_stale_revision_and_cancel_do_not_write(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    original = model_file(tmp_path / "original.safetensors")
    identity = register(registry, original)
    wrong = inspect_model_resource(model_file(tmp_path / "wrong.safetensors", payload=b"5678"))
    before = registry.path.read_bytes(); token = registry.snapshot()[1]
    with pytest.raises(ModelResourceError, match="does not match"):
        registry.attach_verified_location(identity, wrong, expected_registry=token)
    with pytest.raises(ModelResourceError, match="missing"):
        registry.attach_verified_location(wrong.resource_id, wrong, expected_registry=token)
    with pytest.raises(ModelResourceError, match="changed"):
        registry.attach_verified_location(identity, inspect_model_resource(original), expected_registry="stale")
    with pytest.raises(InterruptedError):
        registry.attach_verified_location(identity, inspect_model_resource(original), expected_registry=token, should_cancel=lambda: True)
    assert registry.path.read_bytes() == before


@pytest.mark.parametrize("during_lock", [False, True])
def test_attach_copy_rechecks_bytes_before_and_inside_writer(tmp_path, monkeypatch, during_lock):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    original = model_file(tmp_path / "original.safetensors")
    identity = register(registry, original)
    copy = tmp_path / "copy.safetensors"; copy.write_bytes(original.read_bytes())
    inspection = inspect_model_resource(copy); token = registry.snapshot()[1]
    before = registry.path.read_bytes()
    if during_lock:
        writer = registry._writer
        @contextmanager
        def changed():
            with writer():
                model_file(copy, payload=b"5678")
                yield
        monkeypatch.setattr(registry, "_writer", changed)
    else:
        model_file(copy, payload=b"5678")
    with pytest.raises(ModelResourceError, match="changed"):
        registry.attach_verified_location(identity, inspection, expected_registry=token)
    assert registry.path.read_bytes() == before


@pytest.mark.parametrize("phase", ["before_publish", "after_publish"])
def test_attach_copy_interrupted_publication_uses_existing_exact_recovery(tmp_path, monkeypatch, phase):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    original = model_file(tmp_path / "original.safetensors")
    identity = register(registry, original)
    copy = tmp_path / "copy.safetensors"; copy.write_bytes(original.read_bytes())
    inspection = inspect_model_resource(copy); token = registry.snapshot()[1]
    atomic, finish = module.atomic_verified_bytes, registry._finish_recovery
    if phase == "before_publish":
        def interrupted(path, *args, **kwargs):
            if path == registry.path: raise OSError("synthetic interrupted publication")
            return atomic(path, *args, **kwargs)
        monkeypatch.setattr(module, "atomic_verified_bytes", interrupted)
    else:
        monkeypatch.setattr(registry, "_finish_recovery", lambda _: (_ for _ in ()).throw(OSError("synthetic interrupted receipt")))
    with pytest.raises(OSError):
        registry.attach_verified_location(identity, inspection, expected_registry=token)
    with pytest.raises(ResourceRecoveryRequired): registry.snapshot()
    monkeypatch.setattr(module, "atomic_verified_bytes", atomic)
    monkeypatch.setattr(registry, "_finish_recovery", finish)
    assert registry.recover() == ("committed" if phase == "after_publish" else "unchanged")
    assert len(registry.snapshot()[0]["resources"][identity]["locations"]) == (2 if phase == "after_publish" else 1)


def test_stable_identity_duplicates_and_portable_generation_evidence(tmp_path):
    path = model_file(tmp_path / "base.safetensors", metadata={"unknown": "preserve exactly Ω"})
    before = path.read_bytes()
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    assert not registry.path.parent.exists()
    resource_id = register(registry, path)
    duplicate = tmp_path / "renamed.safetensors"
    shutil.copy2(path, duplicate)
    assert register(registry, duplicate) == resource_id == "sha256:" + hashlib.sha256(before).hexdigest()
    value, _ = registry.snapshot()
    assert len(value["resources"]) == 1
    assert len(value["resources"][resource_id]["locations"]) == 2
    assert value["resources"][resource_id]["identity"]["container"]["metadata"]["unknown"] == "preserve exactly Ω"
    reference = GenerationResource(name="unrelated", hashes={"sha256": resource_id[7:]})
    resolved = registry.resolve(reference, role="checkpoint", family="SDXL")
    assert resolved.status == "identity_verified" and resolved.compatibility == "unverified"
    assert registry.resolve(GenerationResource(name=path.name, hashes={"model_hash": resource_id[7:17]})).status == "unresolved"
    assert registry.resolve(resource_id, family="Anima").status == "declaration_mismatch"
    assert path.read_bytes() == before


@pytest.mark.parametrize("header,payload", [
    ({"w": {"dtype": "F32", "shape": [2], "data_offsets": [0, 4]}}, b"1234"),
    ({"w": {"dtype": "F4", "shape": [2], "data_offsets": [0, 1]}}, b"1"),
    ({"w": {"dtype": "F32", "shape": [True], "data_offsets": [0, 4]}}, b"1234"),
    ({"w": {"dtype": "F32", "shape": [1], "data_offsets": [4, 8]}}, b"12345678"),
    ({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}, "v": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}, b"1234"),
    ({"__metadata__": {"prompt": {"code": "not executed"}}}, b""),
    ({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}, b"12345"),
])
def test_malformed_or_unsupported_tensor_structures_are_rejected(tmp_path, header, payload):
    path = tmp_path / "bad.safetensors"
    raw = json.dumps(header).encode()
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + payload)
    with pytest.raises(ModelResourceError):
        inspect_model_resource(path)


@pytest.mark.parametrize("raw", [b"{}", b'{"x":1,"x":2}', b"{}\x00", b' {"x":1}', b'{"__metadata__":{"x":NaN}}'])
def test_invalid_headers_never_fall_back_to_model_loading(tmp_path, raw):
    path = tmp_path / "bad.safetensors"
    path.write_bytes(len(raw).to_bytes(8, "little") + raw)
    with pytest.raises(ModelResourceError):
        inspect_model_resource(path)


def test_oversized_header_cancel_and_unsafe_extension(tmp_path):
    path = tmp_path / "bad.safetensors"
    path.write_bytes((module.MAX_HEADER_BYTES + 1).to_bytes(8, "little"))
    with pytest.raises(ModelResourceError, match="header"):
        inspect_model_resource(path)
    path = model_file(path)
    with pytest.raises(InterruptedError):
        inspect_model_resource(path, should_cancel=lambda: True)
    unsafe = tmp_path / "unsafe.ckpt"
    unsafe.write_bytes(b"not a pickle reader")
    with pytest.raises(ModelResourceError, match="Other model formats"):
        inspect_model_resource(unsafe)


def test_mutation_during_and_after_inspection_does_not_register(tmp_path):
    path = model_file(tmp_path / "base.safetensors", payload=b"1234" * 400_000)
    def mutate(*_):
        path.write_bytes(b"changed")
    with pytest.raises(ModelResourceError):
        inspect_model_resource(path, progress=mutate)
    model_file(path)
    inspection = inspect_model_resource(path)
    registry = ModelResourceRegistry(tmp_path / "models.json")
    token = registry.snapshot()[1]
    model_file(path, payload=b"5678")
    with pytest.raises(ModelResourceError, match="changed"):
        registry.register(inspection, role="checkpoint", family="SDXL", expected_registry=token)
    assert not registry.path.exists()


def test_stale_writer_unknown_fields_and_unavailable_copy(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    path = model_file(tmp_path / "base.safetensors")
    stale = registry.snapshot()[1]
    identity = register(registry, path)
    with pytest.raises(ModelResourceError, match="registry changed"):
        registry.register(inspect_model_resource(path), role="checkpoint", family="SDXL", expected_registry=stale)
    value, _ = registry.snapshot()
    value["future_top"] = {"version": 9}
    value["resources"][identity]["future_record"] = {"keep": [1, 2]}
    registry.path.write_text(json.dumps(value), encoding="utf-8")
    register(registry, path, source="Reviewed source")
    after, _ = registry.snapshot()
    assert after["future_top"] == value["future_top"]
    assert after["resources"][identity]["future_record"] == {"keep": [1, 2]}
    path.unlink()
    assert registry.resolve(identity).status == "unavailable"
    before = registry.path.read_bytes()
    value["schema_version"] = 3
    registry.path.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ModelResourceError, match="schema"):
        registry.snapshot()
    assert registry.path.read_bytes() != before


@pytest.mark.parametrize("phase", ["before_publish", "after_publish"])
def test_interrupted_registry_write_has_exact_recoverable_outcome(tmp_path, monkeypatch, phase):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    path = model_file(tmp_path / "base.safetensors")
    original = module.atomic_verified_bytes
    def fault(target, payload, **kwargs):
        if target == registry.path:
            if phase == "after_publish":
                original(target, payload, **kwargs)
            raise OSError("Synthetic interrupted registry write")
        return original(target, payload, **kwargs)
    monkeypatch.setattr(module, "atomic_verified_bytes", fault)
    with pytest.raises(OSError):
        register(registry, path)
    with pytest.raises(ResourceRecoveryRequired):
        registry.snapshot()
    monkeypatch.setattr(module, "atomic_verified_bytes", original)
    assert registry.recover() == ("committed" if phase == "after_publish" else "unchanged")
    assert len(registry.snapshot()[0]["resources"]) == (1 if phase == "after_publish" else 0)
    assert registry.recover() == "nothing_pending"


def test_recovery_refuses_unrelated_registry_changes(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    path = model_file(tmp_path / "base.safetensors")
    monkeypatch.setattr(registry, "_finish_recovery", lambda _: (_ for _ in ()).throw(OSError("interrupt")))
    with pytest.raises(OSError):
        register(registry, path)
    registry.path.write_bytes(b'{"unrelated":"preserve"}')
    other = ModelResourceRegistry(registry.path)
    with pytest.raises(ResourceRecoveryRequired, match="differs"):
        other.recover()
    assert registry.path.read_bytes() == b'{"unrelated":"preserve"}'
    assert registry.pending.exists()


def test_commit_rechecks_verified_file_and_process_lock(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    path = model_file(tmp_path / "base.safetensors")
    with registry._writer():
        with pytest.raises(ModelResourceError, match="active"):
            with ModelResourceRegistry(registry.path)._writer():
                pass
    original = registry._writer
    @contextmanager
    def changing_writer():
        with original():
            path.write_bytes(b"changed after inspection")
            yield
    monkeypatch.setattr(registry, "_writer", changing_writer)
    with pytest.raises(ModelResourceError, match="changed"):
        register(registry, path)
    assert not registry.path.exists()


def training_package(tmp_path, base_id):
    from core import ImageRecord, LibraryImageIdentity, TagDatabase, TrainingCandidateSelectionService, TrainingGoal, TrainingPermissionDisposition, TrainingPackageService
    image = tmp_path / "synthetic.png"
    Image.new("RGB", (768, 896), "navy").save(image)
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["hero", "portrait"]
    record.modified = True
    record.save_sidecar(force=True)
    service = TrainingCandidateSelectionService(TagDatabase(tmp_path / "tags.json"))
    plan = service.plan((image,), TrainingGoal("Teach hero", base_model_id=base_id), identities={image: LibraryImageIdentity("synthetic", image.name)})
    plan = service.apply_permission_disposition(plan, TrainingPermissionDisposition("proceed", "Synthetic fixture only.", True))
    packages = TrainingPackageService()
    preview = packages.preview(plan, tmp_path / "package")
    assert preview.ready, preview.issues
    result = packages.apply(preview, preview.decision.execution())
    assert result.status == "created", result.issues
    return result.verification


def test_training_lineage_uses_verified_package_exact_parents_and_keeps_them_immutable(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    base = model_file(tmp_path / "base.safetensors")
    base_id = register(registry, base)
    package = training_package(tmp_path, base_id)
    output = inspect_model_resource(model_file(tmp_path / "output.safetensors", payload=b"5678"))
    before, token = registry.snapshot()
    settings = {"rank": 4}
    original_resolve = registry.resolve
    def mutate_caller_settings(*args, **kwargs):
        settings["rank"] = 99
        return original_resolve(*args, **kwargs)
    monkeypatch.setattr(registry, "resolve", mutate_caller_settings)
    output_id = registry.register_training_result(output, package_path=package.destination, expected_package_fingerprint=package.package_fingerprint,
        expected_registry=token, parent_ids=(base_id,), trainer_id="synthetic", trainer_version="test-v1", settings=settings, role="lora", family="SDXL")
    after, _ = registry.snapshot()
    assert after["resources"][base_id] == before["resources"][base_id]
    lineage = after["resources"][output_id]["lineage"][0]
    assert lineage["parent_ids"] == [base_id]
    assert lineage["package_fingerprint"] == package.package_fingerprint
    assert lineage["settings"] == {"rank": 4} and settings == {"rank": 99}
    assert lineage["settings_sha256"] == hashlib.sha256(b'{"rank": 4}\n').hexdigest()
    assert lineage["execution_receipt"] == "unavailable" and lineage["authority"] == "user_attributed"
    assert registry.resolve(output_id).status == "identity_verified"
    with pytest.raises(ModelResourceError, match="package changed"):
        registry.register_training_result(output, package_path=package.destination, expected_package_fingerprint="wrong", expected_registry=token,
            parent_ids=(base_id,), trainer_id="synthetic", trainer_version="test-v1", settings={}, role="lora", family="SDXL")


def test_scalar_and_empty_tensors_are_valid_containers(tmp_path):
    path = tmp_path / "scalar.safetensors"
    header = json.dumps({"empty": {"dtype": "F32", "shape": [0], "data_offsets": [0, 0]},
        "scalar": {"dtype": "F32", "shape": [], "data_offsets": [0, 4]}}).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    assert inspect_model_resource(path).container["tensor_count"] == 2


def test_registry_capacity_and_unknown_location_fields_preserve_existing_records(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    first = model_file(tmp_path / "first.safetensors")
    identity = register(registry, first)
    value, _ = registry.snapshot()
    value["resources"][identity]["locations"][0]["future_location_note"] = {"keep": True}
    registry.path.write_text(json.dumps(value), encoding="utf-8")
    register(registry, first)
    assert registry.snapshot()[0]["resources"][identity]["locations"][0]["future_location_note"] == {"keep": True}
    before = registry.path.read_bytes()
    monkeypatch.setattr(module, "MAX_RESOURCES", 1)
    with pytest.raises(ModelResourceError, match="resource count"):
        register(registry, model_file(tmp_path / "second.safetensors", payload=b"5678"))
    assert registry.path.read_bytes() == before and not registry.pending.exists()


@pytest.mark.parametrize("attribute", [0x1000, 0x40000, 0x400000])
def test_cloud_placeholders_are_held_before_open(tmp_path, monkeypatch, attribute):
    from pathlib import Path
    from types import SimpleNamespace
    source = model_file(tmp_path / "cloud.safetensors")
    real_stat, real_open = Path.stat, os.open
    def file_stat(path, **kwargs):
        state = real_stat(path, **kwargs)
        if path == source:
            return SimpleNamespace(st_mode=state.st_mode, st_file_attributes=attribute)
        return state
    def opening(path, *args, **kwargs):
        assert Path(path) != source, "Cloud placeholder must not be opened"
        return real_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", file_stat)
    monkeypatch.setattr(os, "open", opening)
    with pytest.raises(ModelResourceError, match="hydration"):
        inspect_model_resource(source)


def test_derived_registration_holds_legacy_base_and_changed_parent(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    base = model_file(tmp_path / "base.safetensors")
    base_id = register(registry, base)
    output = inspect_model_resource(model_file(tmp_path / "output.safetensors", payload=b"5678"))
    package = training_package(tmp_path, "model-registry:legacy-base")
    kwargs = dict(package_path=package.destination, expected_package_fingerprint=package.package_fingerprint,
        expected_registry=registry.snapshot()[1], parent_ids=(base_id,), trainer_id="synthetic", trainer_version="v1", settings={}, role="lora", family="SDXL")
    with pytest.raises(ModelResourceError, match="verified sha256"):
        registry.register_training_result(output, **kwargs)
    other = tmp_path / "exact-package-fixture"
    other.mkdir()
    package = training_package(other, base_id)
    kwargs.update(package_path=package.destination, expected_package_fingerprint=package.package_fingerprint)
    before = registry.path.read_bytes()
    original = registry._writer
    @contextmanager
    def changing_parent():
        with original():
            base.write_bytes(b"changed after parent verification")
            yield
    monkeypatch.setattr(registry, "_writer", changing_parent)
    with pytest.raises(ModelResourceError, match="changed"):
        registry.register_training_result(output, **kwargs)
    assert registry.path.read_bytes() == before
