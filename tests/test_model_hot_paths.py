"""Synthetic prepared-cache namespace qualification; never a live model scan."""
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

import core.model_hot_paths as hot_module
from core.model_hot_paths import ModelHotPathService
from core.model_engine_locations import project_swarm_hot_folders, SWARM_PATH_REVISION
from core.model_cache import CacheResource, ModelRequirementSet, ModelCacheService
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_use_leases import ModelUseLeaseService, cache_lock
from core.swarm_model_paths import ModelPathInventory, ROLE_FIELDS

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows file and ancestor pin qualification")


def prepared(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    archive = tmp_path / "archive" / "model.safetensors"
    archive.parent.mkdir()
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    archive.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    identity = registry.register(inspect_model_resource(archive), role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    cache = ModelCacheService(registry)
    requirements = ModelRequirementSet((CacheResource(identity, archive, "checkpoint", "SDXL"),))
    result = cache.apply_prepare(cache.preview_prepare(requirements, expected_registry=registry.snapshot()[1]), confirmed=True)
    assert result.status == "complete", result.message
    snapshot, token = registry.snapshot()
    inventory = ModelPathInventory("Models;D:/UnknownBefore", {field: "UnknownBefore/" + field for field in ROLE_FIELDS},
        {"source_revision": SWARM_PATH_REVISION}, "synthetic-inventory")
    projection = project_swarm_hot_folders(snapshot, inventory, (result.operation_id,), registry_token=token)
    assert not projection.held, projection.held
    return cache, result, ModelHotPathService(registry), projection


def test_qualify_and_guard_only_current_fast_files_without_registry_or_namespace_writes(tmp_path, monkeypatch):
    cache, result, service, projection = prepared(tmp_path)
    before = cache.registry.path.read_bytes()
    original = hot_module._path
    touched = []
    def checked(path, roots=()):
        touched.append(str(path))
        assert "UnknownBefore" not in str(path)
        return original(path, roots)
    monkeypatch.setattr(hot_module, "_path", checked)
    qualification = service.qualify(projection)
    assert qualification.projection.qualification == "unknown"
    assert len(qualification.files) == 1 and touched
    with service.guard(qualification):
        with pytest.raises(OSError):
            result.bindings[0].path.write_bytes(b"replacement")
        with pytest.raises(OSError):
            result.bindings[0].path.parent.rename(tmp_path / "moved")
        with pytest.raises(ModelResourceError, match="Another cache operation"):
            with cache_lock(cache.registry):
                pytest.fail("Guard must serialize cleanup, release and publication")
    assert cache.registry.path.read_bytes() == before
    assert all(not Path(path).exists() for path in projection.empty_directories)
    assert all(not Path(path).exists() for path in projection.implicit_directories)


@pytest.mark.parametrize("where", ["role", "hidden", "implicit", "inactive", "nested"])
def test_unowned_namespace_contents_block_without_reading_their_bytes(tmp_path, where, monkeypatch):
    _, result, service, projection = prepared(tmp_path)
    root = result.bindings[0].path.parent
    if where == "implicit":
        root = Path(projection.implicit_directories[0])
    elif where == "inactive":
        root = Path(projection.empty_directories[0])
    elif where == "nested":
        root = root / "nested"
    root.mkdir(parents=True, exist_ok=True)
    unexpected = root / (".hidden.safetensors" if where == "hidden" else "unexpected.safetensors")
    unexpected.write_bytes(b"Never inspect these bytes")
    original = Path.open
    def no_unowned_read(path, *args, **kwargs):
        assert path != unexpected
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "open", no_unowned_read)
    with pytest.raises(ModelResourceError, match="unowned|populated"):
        service.qualify(projection)
    assert unexpected.exists()


def test_release_and_policy_revision_stale_qualification(tmp_path):
    cache, result, service, projection = prepared(tmp_path)
    qualification = service.qualify(projection)
    leases = ModelUseLeaseService(cache.registry)
    leases.release(leases.preview_release(result.manual_pin_id), confirmed=True)
    with pytest.raises(ModelResourceError, match="registry changed"):
        with service.guard(qualification):
            pytest.fail("Released pins cannot enter an apply guard")


def test_other_runtime_protection_cannot_replace_manual_pin_for_swarm(tmp_path):
    cache, result, service, projection = prepared(tmp_path)
    # A second owner's protection must not extend the manual Swarm handoff.
    with cache_lock(cache.registry), cache.registry._writer():
        value, token = cache.registry.snapshot()
        value["model_cache"]["leases"]["other-runtime"] = {
            "kind": "execution_preparation", "state": "active",
            "entry_ids": list(projection.entry_ids), "reserved_entry_ids": list(projection.entry_ids)}
        cache.registry._save(value, token)
    value, token = cache.registry.snapshot()
    inventory = ModelPathInventory(projection.before_model_root, dict(projection.before),
        dict(projection.inventory_binding), projection.inventory_fingerprint)
    projection = project_swarm_hot_folders(value, inventory, (result.operation_id,), registry_token=token)
    qualification = service.qualify(projection)
    with service.guard(qualification):
        pass  # Manual plus unrelated active protection is admissible.
    leases = ModelUseLeaseService(cache.registry)
    leases.release(leases.preview_release(result.manual_pin_id), confirmed=True)
    with pytest.raises(ModelResourceError, match="registry changed"):
        with service.guard(qualification):
            pytest.fail("Another runtime cannot replace the released manual pin")
    value, token = cache.registry.snapshot()
    projection = project_swarm_hot_folders(value, inventory, (result.operation_id,), registry_token=token)
    assert projection.held
    with pytest.raises(ModelResourceError, match="manual external-use pin"):
        service.qualify(projection)


@pytest.mark.parametrize("change", ["new_file", "new_empty_folder", "replace_bytes", "hardlink"])
def test_guard_rechecks_namespace_file_identity_and_link_count(tmp_path, change):
    _, result, service, projection = prepared(tmp_path)
    qualification = service.qualify(projection)
    path = result.bindings[0].path
    if change == "new_file":
        (path.parent / "foreign.txt").write_text("foreign")
    elif change == "new_empty_folder":
        Path(projection.empty_directories[0]).mkdir(parents=True)
    elif change == "replace_bytes":
        path.write_bytes(path.read_bytes()[:-4] + b"abcd")
    else:
        os.link(path, tmp_path / "alias.safetensors")
    with pytest.raises((ModelResourceError, RuntimeError)):
        with service.guard(qualification):
            pytest.fail("Stale qualification must never yield")


def test_forged_projection_and_qualification_rejected(tmp_path):
    _, _, service, projection = prepared(tmp_path)
    with pytest.raises(ModelResourceError, match="projection changed"):
        service.qualify(replace(projection, implicit_directories=()))
    qualification = service.qualify(projection)
    with pytest.raises(ModelResourceError, match="unchanged"):
        with service.guard(replace(qualification, files=())):
            pytest.fail("Tampered evidence must not yield")


def test_namespace_bound_and_cancellation_do_not_change_registry(tmp_path, monkeypatch):
    cache, _, service, projection = prepared(tmp_path)
    before = cache.registry.path.read_bytes()
    monkeypatch.setattr(hot_module, "MAX_NAMESPACE_ITEMS", 0)
    with pytest.raises(ModelResourceError, match="bounded"):
        service.qualify(projection)
    with pytest.raises(InterruptedError, match="cancelled"):
        service.qualify(projection, should_cancel=lambda: True)
    assert cache.registry.path.read_bytes() == before


def test_protected_fast_root_rejected_before_namespace_enumeration(tmp_path, monkeypatch):
    cache, _, _, projection = prepared(tmp_path)
    service = ModelHotPathService(cache.registry, protected_roots=(projection.after_model_root,))
    monkeypatch.setattr(hot_module.os, "scandir", lambda *a: pytest.fail("Protected namespace must not be enumerated"))
    with pytest.raises(ModelResourceError, match="separate"):
        service.qualify(projection)


def test_cleanup_reprepare_accepts_receipt_owned_empty_old_staging_folders(tmp_path):
    cache, result, service, projection = prepared(tmp_path)
    leases = ModelUseLeaseService(cache.registry)
    leases.release(leases.preview_release(result.manual_pin_id), confirmed=True)
    plan = cache.preview_cleanup([result.bindings[0].entry_id], expected_registry=cache.registry.snapshot()[1])
    assert cache.apply_cleanup(plan, confirmed=True).status == "complete"
    archive = tmp_path / "archive" / "model.safetensors"
    requirements = ModelRequirementSet((CacheResource(result.bindings[0].resource_id, archive, "checkpoint", "SDXL"),))
    again = cache.apply_prepare(cache.preview_prepare(requirements, expected_registry=cache.registry.snapshot()[1]), confirmed=True)
    assert again.status == "complete", again.message
    value, token = cache.registry.snapshot()
    inventory = ModelPathInventory(projection.before_model_root, dict(projection.before), dict(projection.inventory_binding), projection.inventory_fingerprint)
    fresh = project_swarm_hot_folders(value, inventory, (again.operation_id,), registry_token=token)
    qualification = service.qualify(fresh)
    with service.guard(qualification):
        assert again.bindings[0].path.exists()


def test_late_membership_change_is_detected_before_qualification_returns(tmp_path, monkeypatch):
    _, result, service, projection = prepared(tmp_path)
    original = service._directory
    changed = False
    def inject(path, pins):
        nonlocal changed
        answer = original(path, pins)
        if str(path) in projection.implicit_directories and not changed:
            changed = True
            (result.bindings[0].path.parent / "late.safetensors").write_bytes(b"foreign")
        return answer
    monkeypatch.setattr(service, "_directory", inject)
    with pytest.raises(ModelResourceError, match="changed during"):
        service.qualify(projection)


def test_guard_forwards_progress_and_honors_cancellation_before_external_apply(tmp_path):
    _, _, service, projection = prepared(tmp_path)
    qualification = service.qualify(projection)
    events = []
    cancelled = False
    def progress(*event):
        nonlocal cancelled
        events.append(event)
        cancelled = True
    with pytest.raises(InterruptedError, match="cancelled"):
        with service.guard(qualification, should_cancel=lambda: cancelled, progress=progress):
            pytest.fail("A cancelled guard must not enter the external apply")
    assert events and all(len(event) == 3 for event in events)
