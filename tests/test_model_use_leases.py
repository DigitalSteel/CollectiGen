from __future__ import annotations

from dataclasses import replace
import json
import os

import pytest

from core.model_cache import CacheResource, ModelRequirementSet, ModelCacheService
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_use_leases import ModelUseLeaseService, cache_lock, cache_state

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows preparation/lease integration")


def prepared(tmp_path, *, qualified=False):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    archive = tmp_path / "archive" / "model.safetensors"
    archive.parent.mkdir()
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    archive.write_bytes(len(header).to_bytes(8, "little") + header + b"1234")
    identity = registry.register(inspect_model_resource(archive), role="checkpoint", family="SDXL", expected_registry=registry.snapshot()[1])
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    resources = (CacheResource(identity, archive, "checkpoint", "SDXL"),)
    requirements = ModelRequirementSet(resources, "adapter_qualified" if qualified else "unknown", "test-adapter", "1", "request-1")
    service = ModelCacheService(registry, requirement_resolver=(lambda *a: resources) if qualified else None)
    plan = service.preview_prepare(requirements, expected_registry=registry.snapshot()[1])
    result = service.apply_prepare(plan, confirmed=True)
    assert result.status == "complete", result.message
    return service, result


def test_manual_pin_persists_reopen_and_release_deletes_nothing(tmp_path):
    cache, result = prepared(tmp_path)
    service = ModelUseLeaseService(ModelResourceRegistry(cache.registry.path))
    preview = service.preview_release(result.manual_pin_id)
    with pytest.raises(ModelResourceError, match="Confirm"):
        service.release(preview)
    service.release(preview, confirmed=True)
    assert result.bindings[0].path.exists()
    assert cache_state(cache.registry.snapshot()[0])["leases"][result.manual_pin_id]["state"] == "released"


def test_forged_and_stale_manual_release_cannot_unpin(tmp_path):
    cache, result = prepared(tmp_path)
    service = ModelUseLeaseService(cache.registry)
    preview = service.preview_release(result.manual_pin_id)
    with pytest.raises(ModelResourceError, match="unchanged"):
        service.release(replace(preview, entry_ids=()), confirmed=True)
    save_policy(cache.registry, {"cache_limit_bytes": 2 * 1024**3}, expected_registry=cache.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="changed"):
        service.release(preview, confirmed=True)
    assert cache_state(cache.registry.snapshot()[0])["leases"][result.manual_pin_id]["state"] == "active"


def test_caller_ids_alone_never_grant_execution_lease(tmp_path):
    cache, result = prepared(tmp_path)
    service = ModelUseLeaseService(cache.registry, use_verifier=lambda *a: True)
    with pytest.raises(ModelResourceError, match="complete required"):
        service.acquire_use(result.operation_id, consumer_job_id="job-1")


def test_execution_lease_requires_fresh_consumer_verifier(tmp_path):
    cache, result = prepared(tmp_path, qualified=True)
    service = ModelUseLeaseService(cache.registry)
    with pytest.raises(ModelResourceError, match="admission verifier"):
        service.acquire_use(result.operation_id, consumer_job_id="job-1")
    service.use_verifier = lambda *a: False
    with pytest.raises(ModelResourceError, match="did not verify"):
        service.acquire_use(result.operation_id, consumer_job_id="job-1")


def test_unknown_execution_stays_pinned_until_qualified_terminal_proof(tmp_path):
    cache, result = prepared(tmp_path, qualified=True)
    service = ModelUseLeaseService(cache.registry, use_verifier=lambda *a: True)
    lease = service.acquire_use(result.operation_id, consumer_job_id="job-1")
    service.release(service.preview_release(result.manual_pin_id), confirmed=True)
    assert service.reconcile_use(lease.lease_id).state == "uncertain"
    with pytest.raises(ModelResourceError, match="pinned"):
        cache.preview_cleanup([result.bindings[0].entry_id], expected_registry=cache.registry.snapshot()[1])
    reopened = ModelUseLeaseService(cache.registry, terminal_verifier=lambda *a: "server_stopped")
    assert reopened.reconcile_use(lease.lease_id).state == "released"
    assert cache.preview_cleanup([result.bindings[0].entry_id], expected_registry=cache.registry.snapshot()[1]).reclaimable_bytes > 0


def test_cleanup_preview_stales_when_lease_is_acquired(tmp_path):
    cache, result = prepared(tmp_path, qualified=True)
    service = ModelUseLeaseService(cache.registry, use_verifier=lambda *a: True)
    service.release(service.preview_release(result.manual_pin_id), confirmed=True)
    plan = cache.preview_cleanup([result.bindings[0].entry_id], expected_registry=cache.registry.snapshot()[1])
    service.acquire_use(result.operation_id, consumer_job_id="job-1")
    with pytest.raises(ModelResourceError, match="changed"):
        cache.apply_cleanup(plan, confirmed=True)
    assert result.bindings[0].path.exists()


def test_retired_fast_generation_cannot_bind_new_hot_only_launch(tmp_path):
    cache, result = prepared(tmp_path, qualified=True)
    save_policy(cache.registry, {"fast_root": str(tmp_path / "replacement-fast")}, expected_registry=cache.registry.snapshot()[1])
    service = ModelUseLeaseService(cache.registry, use_verifier=lambda *a: True)
    with pytest.raises(ModelResourceError, match="older Fast"):
        service.acquire_use(result.operation_id, consumer_job_id="job-1")


def test_cache_lock_contention_does_not_drop_pin(tmp_path):
    cache, result = prepared(tmp_path)
    service = ModelUseLeaseService(cache.registry)
    preview = service.preview_release(result.manual_pin_id)
    with cache_lock(cache.registry):
        with pytest.raises(ModelResourceError, match="active"):
            service.release(preview, confirmed=True)
    assert cache_state(cache.registry.snapshot()[0])["leases"][result.manual_pin_id]["state"] == "active"


def test_leases_do_not_rewrite_selection_use_count(tmp_path):
    cache, result = prepared(tmp_path, qualified=True)
    identity = result.bindings[0].resource_id
    with cache.registry._writer():
        value, token = cache.registry.snapshot()
        value["resources"][identity]["user"] = {"use_count": 7, "last_used_at": "selection time", "future": True}
        cache.registry._save(value, token)
    service = ModelUseLeaseService(cache.registry, use_verifier=lambda *a: True, terminal_verifier=lambda *a: "proven_unsubmitted")
    lease = service.acquire_use(result.operation_id, consumer_job_id="job-1")
    service.reconcile_use(lease.lease_id)
    assert cache.registry.snapshot()[0]["resources"][identity]["user"] == {"use_count": 7, "last_used_at": "selection time", "future": True}


def test_cache_authority_pins_parent_and_lock_identity(tmp_path):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    with cache_lock(registry):
        with pytest.raises(OSError):
            registry.path.parent.rename(tmp_path / "renamed-registry")
        with pytest.raises(OSError):
            (registry.path.parent / "model-cache.lock").rename(registry.path.parent / "replaced-lock")
        with pytest.raises(ModelResourceError, match="active"):
            with cache_lock(registry):
                pytest.fail("A replacement lock must not split authority")


def test_cache_lock_allows_registry_parent_with_protected_siblings(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "models.json")
    backups, analysis = tmp_path / "backups", tmp_path / "analysis"
    backups.mkdir(); analysis.mkdir()
    monkeypatch.setattr(os, "scandir", lambda *a, **kw: pytest.fail("Exact registry locking must not enumerate protected siblings"))
    with cache_lock(registry, protected_roots=(backups, analysis)):
        assert (tmp_path / "model-cache.lock").exists()
        with pytest.raises(OSError):
            (tmp_path / "model-cache.lock").rename(tmp_path / "replacement.lock")
    assert backups.is_dir() and analysis.is_dir()


@pytest.mark.parametrize("protected", ["registry", "lock", "registry_child", "lock_child", "parent"])
def test_cache_lock_rejects_exact_protected_registry_or_lock_before_creation(tmp_path, protected):
    directory = tmp_path / "uncreated"
    registry = ModelResourceRegistry(directory / "models.json")
    lock = directory / "model-cache.lock"
    roots = {"registry": registry.path, "lock": lock, "registry_child": registry.path / "private",
        "lock_child": lock / "private", "parent": directory}
    with pytest.raises(ModelResourceError, match="separate"):
        with cache_lock(registry, protected_roots=(roots[protected],)):
            pytest.fail("Protected exact files must not be opened")
    assert not directory.exists()
