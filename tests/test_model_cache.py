from __future__ import annotations

from dataclasses import replace
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path

import pytest

import core.model_cache as cache_module
from core.model_cache import CacheResource, ModelRequirementSet, ModelCacheService
from core.model_resource_registry import ModelResourceRegistry, ModelResourceError, ResourceRecoveryRequired, inspect_model_resource
from core.model_storage_policy import save_policy
from core.model_use_leases import ModelUseLeaseService, cache_state

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows cache publication qualification")


def fs_path(path):
    """Address a synthetic cache name the way its filesystem call must on Windows.

    The staging name carries both the operation and the entry id, so a test
    base directory of ordinary depth already pushes it past MAX_PATH (260).
    These tests manipulate those exact names directly; prefixing the same way
    the cache does keeps the assertion about behaviour rather than about the
    probe's own path handling.
    """
    text = str(path)
    if os.name != "nt" or text.startswith("\\\\?\\"):
        return Path(text)
    absolute = os.path.abspath(text)
    if len(absolute) < 240:
        return Path(text)
    if absolute.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + absolute[2:])
    return Path("\\\\?\\" + absolute)



def model_bytes(payload=b"1234"):
    header = json.dumps({"w": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}).encode()
    return len(header).to_bytes(8, "little") + header + payload


def make_cache(tmp_path, *, count=1, qualified=False):
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    archive = tmp_path / "archive"
    archive.mkdir()
    resources = []
    for index in range(count):
        path = archive / f"model-{index}.safetensors"
        path.write_bytes(model_bytes(bytes([index + 1]) * 4))
        role = "checkpoint" if index == 0 else "vae"
        identity = registry.register(inspect_model_resource(path), role=role, family="SDXL", expected_registry=registry.snapshot()[1])
        resources.append(CacheResource(identity, path, role, "SDXL"))
    with registry._writer():
        value, token = registry.snapshot()
        value["workspace"] = {"default_destination": str(archive)}
        value["resources"][resources[0].resource_id]["future"] = {"keep": True}
        registry._save(value, token)
    save_policy(registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"), "cache_limit_bytes": 1024**3, "minimum_free_bytes": 0}, expected_registry=registry.snapshot()[1])
    requirements = ModelRequirementSet(tuple(resources), "adapter_qualified" if qualified else "unknown",
        "synthetic-adapter" if qualified else "", "1" if qualified else "", "request-1" if qualified else "")
    resolver = (lambda *args: tuple(resources)) if qualified else None
    service = ModelCacheService(registry, requirement_resolver=resolver)
    return service, requirements


def prepare(service, requirements, **kwargs):
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    return service.apply_prepare(plan, confirmed=True, **kwargs)


def test_recovery_summary_page_identifies_recorded_sets_without_model_reads(tmp_path,monkeypatch):
    service,requirements=make_cache(tmp_path,count=2)
    def interrupted(_reference):
        raise OSError("Synthetic stop before publishing a copy")
    first=prepare(service,requirements)
    second=prepare(service,replace(requirements,resources=(requirements.resources[1],)),operation_started=interrupted)
    assert first.status=="complete" and second.status=="recovery_required"
    held=[first.operation_id,second.operation_id]
    snapshot,token=service.registry.snapshot()
    assert not cache_state(snapshot)["operations"][second.operation_id]["entry_ids"]
    before=service.registry.path.read_bytes()
    monkeypatch.setattr(cache_module,"inspect_model_resource",lambda *_a,**_k:pytest.fail("Summary must not inspect model files"))
    monkeypatch.setattr(service,"preview_recovery",lambda *_a,**_k:pytest.fail("Summary must not admit recovery"))
    summaries=service.recovery_summaries(held,expected_registry=token)
    assert [summary.operation_id for summary in summaries]==held
    assert [summary.archive_paths for summary in summaries]==[tuple(str(resource.archive_path) for resource in requirements.resources),(str(requirements.resources[1].archive_path),)]
    assert service.registry.path.read_bytes()==before
    with pytest.raises(ModelResourceError,match="bounded page"):
        service.recovery_summaries((f"{index:032x}" for index in range(26)),expected_registry=token)
    with pytest.raises(InterruptedError):
        service.recovery_summaries(held,expected_registry=token,should_cancel=lambda:True)
    with pytest.raises(ModelResourceError,match="Recorded state changed"):
        service.recovery_summaries(held,expected_registry="stale")
    service._directory(held[0]).joinpath("baseline.json").write_bytes(b"synthetic corrupt receipt")
    summaries=service.recovery_summaries(held,expected_registry=token)
    assert not summaries[0].archive_paths and "unavailable" in summaries[0].message
    assert summaries[1].archive_paths==(str(requirements.resources[1].archive_path),)


def release(service, result):
    leases = ModelUseLeaseService(service.registry)
    leases.release(leases.preview_release(result.manual_pin_id), confirmed=True)


def cleanup(service, entries, **kwargs):
    plan = service.preview_cleanup(entries, expected_registry=service.registry.snapshot()[1])
    return service.apply_cleanup(plan, confirmed=True, **kwargs)


def test_cache_binding_precedes_copy_and_cached_only_still_binds(tmp_path):
    service, requirements = make_cache(tmp_path)
    refs = []
    def started(reference):
        refs.append(deepcopy(reference))
        raw = Path(reference["locator"]).read_bytes()
        assert reference["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert reference["owner"] == "model_cache" and reference["reference_kind"] == "immutable_receipt"
        assert cache_state(service.registry.snapshot()[0])["operations"][reference["operation_id"]]["phase"] == "prepared"
        assert all(not fs_path(row["stage"]).exists() for row in json.loads(raw)["rows"])
        reference["evidence"]["related_receipts"].append({"operation_id": "forged"})
    first = prepare(service, requirements, operation_started=started)
    second = prepare(service, requirements, operation_started=started)
    assert first.status == second.status == "complete"
    assert [r["operation_id"] for r in refs] == [first.operation_id, second.operation_id]
    assert first.bindings == second.bindings and first.manual_pin_id != second.manual_pin_id
    service.recover(service.preview_recovery(second.operation_id), confirmed=True,
        operation_started=lambda _: pytest.fail("Complete operation must not emit"))


@pytest.mark.parametrize("mode", ["failure", "cancel"])
def test_cache_binding_failure_or_cancellation_preserves_identity_for_recovery(tmp_path, mode):
    service, requirements = make_cache(tmp_path)
    refs, cancelled = [], []
    def started(reference):
        refs.append(reference)
        if mode == "failure":
            raise LookupError("synthetic binding failure")
        cancelled.append(True)
    held = prepare(service, requirements, operation_started=started, should_cancel=lambda: bool(cancelled))
    assert held.status == "recovery_required" and held.operation_id == refs[0]["operation_id"]
    baseline = json.loads(Path(refs[0]["locator"]).read_bytes())
    assert all(not fs_path(row["destination"]).exists() and not fs_path(row["stage"]).exists() for row in baseline["rows"])
    def fail(reference):
        assert reference == refs[0]
        raise RuntimeError("still cannot bind")
    again = service.recover(service.preview_recovery(held.operation_id), confirmed=True, operation_started=fail)
    assert again.status == "recovery_required"
    assert all(not Path(row["destination"]).exists() for row in baseline["rows"])
    recovered_refs = []
    result = service.recover(service.preview_recovery(held.operation_id), confirmed=True, operation_started=recovered_refs.append)
    assert result.status == "complete" and recovered_refs == refs


def test_cleanup_callback_failure_does_not_retire_cache_copy(tmp_path):
    service, requirements = make_cache(tmp_path)
    prepared = prepare(service, requirements)
    release(service, prepared)
    refs = []
    def fail(reference):
        refs.append(reference)
        assert reference["evidence"]["kind"] == "cleanup"
        raise RuntimeError("not bound")
    held = cleanup(service, [b.entry_id for b in prepared.bindings], operation_started=fail)
    assert held.status == "recovery_required" and all(b.path.exists() for b in prepared.bindings)
    recovered_refs = []
    result = service.recover(service.preview_recovery(held.operation_id), confirmed=True, operation_started=recovered_refs.append)
    assert result.status == "complete" and recovered_refs == refs
    assert all(not b.path.exists() for b in prepared.bindings)


def test_capacity_cleanup_is_bound_with_parent_before_any_retirement(tmp_path):
    from test_model_cache_capacity import remember
    service, requirements = make_cache(tmp_path, count=2, qualified=True)
    size = requirements.resources[0].archive_path.stat().st_size
    save_policy(service.registry, {"mode": "tiered", "fast_root": str(tmp_path / "fast"),
        "cache_limit_bytes": size, "minimum_free_bytes": 0, "automatic_cleanup": "least_used"},
        expected_registry=service.registry.snapshot()[1])
    service.requirement_resolver = lambda *args: requirements.resources[:1]
    first = prepare(service, replace(requirements, resources=requirements.resources[:1]))
    assert first.status == "complete"
    release(service, first)
    remember(service.registry, requirements.resources[0].resource_id, "binding-fixture-use")
    service.requirement_resolver = lambda *args: requirements.resources[1:]
    refs = []
    def fail(reference):
        refs.append(reference)
        child, = reference["evidence"]["related_receipts"]
        raw = Path(child["locator"]).read_bytes()
        assert child["fingerprint"] == hashlib.sha256(raw).hexdigest()
        assert json.loads(raw)["preparation_id"] == reference["operation_id"]
        assert child["evidence"] == {"kind": "cleanup", "related_receipts": []}
        assert first.bindings[0].path.exists()
        raise RuntimeError("cannot bind parent and cleanup")
    held = prepare(service, replace(requirements, resources=requirements.resources[1:]), operation_started=fail)
    assert held.status == "recovery_required" and refs
    assert first.bindings[0].path.exists()


def test_complete_copy_pin_release_cleanup_retains_archive_and_unknown_fields(tmp_path):
    service, requirements = make_cache(tmp_path, count=2)
    before = [item.archive_path.read_bytes() for item in requirements.resources]
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    assert not (tmp_path / "fast").exists() and plan.qualification == "unknown"
    assert "unverified" in plan.message
    result = service.apply_prepare(plan, confirmed=True)
    assert result.status == "complete", result.message
    assert len(result.bindings) == 2 and result.manual_pin_id
    assert [item.archive_path.read_bytes() for item in requirements.resources] == before
    assert all(binding.path.stat().st_nlink == 1 for binding in result.bindings)
    with pytest.raises(ModelResourceError, match="pinned"):
        service.preview_cleanup([b.entry_id for b in result.bindings], expected_registry=service.registry.snapshot()[1])
    release(service, result)
    cleaned = cleanup(service, [b.entry_id for b in result.bindings])
    assert cleaned.status == "complete", cleaned.message
    assert all(not b.path.exists() for b in result.bindings)
    assert [item.archive_path.read_bytes() for item in requirements.resources] == before
    assert service.registry.snapshot()[0]["resources"][requirements.resources[0].resource_id]["future"] == {"keep": True}


def test_complete_adapter_set_requires_trusted_reconstruction(tmp_path):
    service, requirements = make_cache(tmp_path, count=2)
    forged = replace(requirements, qualification="adapter_qualified", adapter_id="manual", adapter_version="1", request_fingerprint="invented")
    with pytest.raises(ModelResourceError, match="do not prove"):
        service.preview_prepare(forged, expected_registry=service.registry.snapshot()[1])
    service.requirement_resolver = lambda *args: requirements.resources[:1]
    with pytest.raises(ModelResourceError, match="reconstruct"):
        service.preview_prepare(forged, expected_registry=service.registry.snapshot()[1])
    service.requirement_resolver = lambda *args: requirements.resources
    assert prepare(service, forged).qualification == "adapter_qualified"


def test_existing_owned_copy_reused_with_new_manual_pin(tmp_path):
    service, requirements = make_cache(tmp_path)
    first = prepare(service, requirements)
    assert first.status == "complete", first.message
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    assert plan.new_bytes == 0 and plan.rows[0].status == "cached"
    second = service.apply_prepare(plan, confirmed=True)
    assert second.status == "complete", second.message
    assert first.bindings == second.bindings and first.manual_pin_id != second.manual_pin_id
    release(service, first)
    with pytest.raises(ModelResourceError, match="pinned"):
        service.preview_cleanup([first.bindings[0].entry_id], expected_registry=service.registry.snapshot()[1])


@pytest.mark.parametrize("fault", ["prepared", "copying", "verified", "published", "available", "complete"])
def test_prepare_recovers_every_saved_member_phase(tmp_path, monkeypatch, fault):
    service, requirements = make_cache(tmp_path)
    original = service._save
    fired = []
    def fail(value, token):
        updated = original(value, token)
        for operation in cache_state(value)["operations"].values():
            hit = operation["phase"] == fault if fault in ("prepared", "complete") else any(m["phase"] == fault for m in operation.get("members", []))
            if hit and not fired:
                fired.append(True)
                raise OSError("synthetic fault after " + fault)
        return updated
    monkeypatch.setattr(service, "_save", fail)
    result = prepare(service, requirements)
    assert result.status == "recovery_required", result.message
    monkeypatch.setattr(service, "_save", original)
    reopened = ModelCacheService(service.registry)
    preview = reopened.preview_recovery(result.operation_id)
    resource = requirements.resources[0]
    assert len(preview.paths) == 1
    assert preview.paths[0][:2] == (resource.resource_id, str(resource.archive_path))
    outcome = reopened.recover(preview, confirmed=True)
    assert outcome.status == "complete", outcome.message
    assert str(outcome.bindings[0].path) == preview.paths[0][2]
    assert requirements.resources[0].archive_path.exists()


def test_cancel_during_copy_retains_original_and_restarts_exact_partial(tmp_path):
    service, requirements = make_cache(tmp_path)
    cancel = []
    def progress(*args):
        if "Copying" in args[-1]:
            cancel.append(True)
    result = prepare(service, requirements, should_cancel=lambda: bool(cancel), progress=progress)
    assert result.status == "recovery_required", result.message
    assert requirements.resources[0].archive_path.exists()
    outcome = service.recover(service.preview_recovery(result.operation_id), confirmed=True)
    assert outcome.status == "complete", outcome.message


def test_partial_set_completed_members_remain_pinned(tmp_path, monkeypatch):
    service, requirements = make_cache(tmp_path, count=2)
    original = service._save
    fired = []
    def fail(value, token):
        updated = original(value, token)
        state = cache_state(value)
        if len(state["entries"]) == 1 and any(m.get("phase") == "available" for op in state["operations"].values() for m in op.get("members", [])) and not fired:
            fired.append(True)
            raise OSError("interrupt between companions")
        return updated
    monkeypatch.setattr(service, "_save", fail)
    result = prepare(service, requirements)
    assert result.status == "recovery_required" and len(result.bindings) == 1
    state = cache_state(service.registry.snapshot()[0])
    assert state["leases"][result.manual_pin_id]["entry_ids"] == [result.bindings[0].entry_id]
    assert all(resource.archive_path.exists() for resource in requirements.resources)
    monkeypatch.setattr(service, "_save", original)
    release(service, result)
    resumed = service.recover(service.preview_recovery(result.operation_id), confirmed=True)
    assert resumed.status == "complete" and resumed.manual_pin_id != result.manual_pin_id


@pytest.mark.parametrize("change", ["archive_missing", "archive_changed", "cache_changed", "cache_replaced", "cache_linked"])
def test_cleanup_protects_last_copy_and_foreign_or_changed_bytes(tmp_path, change):
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    assert result.status == "complete", result.message
    release(service, result)
    archive, hot = requirements.resources[0].archive_path, result.bindings[0].path
    if change == "archive_missing":
        archive.rename(archive.with_suffix(".retained"))
    elif change == "archive_changed":
        archive.write_bytes(model_bytes(b"5678"))
    elif change == "cache_changed":
        hot.write_bytes(model_bytes(b"5678"))
    elif change == "cache_replaced":
        hot.rename(hot.with_suffix(".retained")); hot.write_bytes(archive.read_bytes())
    else:
        os.link(hot, tmp_path / "linked-copy")
    with pytest.raises((ModelResourceError, OSError)):
        service.preview_cleanup([result.bindings[0].entry_id], expected_registry=service.registry.snapshot()[1])
    assert hot.exists()


def test_deep_fast_root_prepares_publishes_and_cleans_up(tmp_path):
    """A realistic deep Fast root keeps the staging name past MAX_PATH.

    The staging folder carries the operation and entry ids, so it is the first
    name to exceed 260 characters. Preparation must still copy, publish and
    retire only its own stage, and cleanup must still remove only the exact
    reviewed copy while the archive original stays.
    """
    service, requirements = make_cache(tmp_path)
    deep = tmp_path
    while len(str(deep / "fast" / "Images" / "SDXL" / "Main Models")) < 250:
        deep = deep / "nested-collection-folder"
    save_policy(service.registry, {"fast_root": str(deep / "fast")},
        expected_registry=service.registry.snapshot()[1])
    result = prepare(service, requirements)
    assert result.status == "complete", result.message
    hot = result.bindings[0].path
    assert len(str(hot)) > 260 and fs_path(hot).exists()
    # Publishing retires the exact staging link; the owned empty folder stays
    # as recorded scaffolding, and no leftover file survives beside the copy.
    staging = [name for name in os.listdir(fs_path(hot.parent))
               if name.startswith(".collectigen-cache-")]
    assert len(staging) == 1 and not os.listdir(fs_path(hot.parent / staging[0]))
    assert [name for name in os.listdir(fs_path(hot.parent))
            if not name.startswith(".collectigen-cache-")] == [hot.name]
    release(service, result)
    assert cleanup(service, [result.bindings[0].entry_id]).status == "complete"
    assert not fs_path(hot).exists()
    assert requirements.resources[0].archive_path.exists()


def test_cleanup_holds_changed_file_after_preview(tmp_path):
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    release(service, result)
    plan = service.preview_cleanup([result.bindings[0].entry_id], expected_registry=service.registry.snapshot()[1])
    result.bindings[0].path.write_bytes(model_bytes(b"9999"))
    with pytest.raises(ModelResourceError, match="changed"):
        service.apply_cleanup(plan, confirmed=True)
    assert result.bindings[0].path.exists()


@pytest.mark.parametrize("when", ["retiring", "removed", "complete"])
def test_cleanup_restart_is_exact_and_idempotent(tmp_path, monkeypatch, when):
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    assert result.status == "complete", result.message
    release(service, result)
    original = service._save
    fired = []
    def fail(value, token):
        updated = original(value, token)
        for op in cache_state(value)["operations"].values():
            if op["kind"] != "cleanup":
                continue
            hit = op.get("retiring") if when == "retiring" else op.get("retired") if when == "removed" else op["phase"] == "complete"
            if hit and not fired:
                fired.append(True); raise OSError("synthetic cleanup fault")
        return updated
    monkeypatch.setattr(service, "_save", fail)
    stopped = cleanup(service, [result.bindings[0].entry_id])
    assert stopped.status == "recovery_required"
    monkeypatch.setattr(service, "_save", original)
    recovered = service.recover(service.preview_recovery(stopped.operation_id), confirmed=True)
    assert recovered.status == "complete", recovered.message
    assert not result.bindings[0].path.exists() and requirements.resources[0].archive_path.exists()


def test_quota_and_keep_fast_policy_never_evict_implicitly(tmp_path):
    service, requirements = make_cache(tmp_path)
    save_policy(service.registry, {"cache_limit_bytes": 1}, expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="exceeded"):
        service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    save_policy(service.registry, {"cache_limit_bytes": 1024**3, "default_policy": "keep_fast"}, expected_registry=service.registry.snapshot()[1])
    result = prepare(service, requirements)
    release(service, result)
    with pytest.raises(ModelResourceError, match="Keep-on-Fast"):
        service.preview_cleanup([result.bindings[0].entry_id], expected_registry=service.registry.snapshot()[1])


def test_explicit_no_fixed_cap_allows_large_complete_set_but_fixed_mode_rejects(tmp_path):
    service, requirements = make_cache(tmp_path, count=2)
    save_policy(service.registry, {"cache_limit_bytes": 1}, expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="exceeded"):
        service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    save_policy(service.registry, {"schema_version": 2, "cache_limit_mode": "unlimited"},
        expected_registry=service.registry.snapshot()[1])
    preview = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    assert preview.can_prepare and preview.cache_limit_mode == "unlimited"
    assert preview.new_bytes > preview.cache_limit_bytes
    assert not (tmp_path / "fast").exists()  # A preview never creates copies.
    result = service.apply_prepare(preview, confirmed=True)
    assert result.status == "complete", result.message
    assert all(binding.path.is_file() for binding in result.bindings)
    save_policy(service.registry, {"cache_limit_mode": "fixed"},
        expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="exceeded"):
        service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])


def test_retired_fast_generation_remains_owned_after_root_change(tmp_path):
    service, requirements = make_cache(tmp_path)
    first = prepare(service, requirements)
    assert first.status == "complete", first.message
    save_policy(service.registry, {"fast_root": str(tmp_path / "new-fast")}, expected_registry=service.registry.snapshot()[1])
    second = prepare(service, requirements)
    assert second.status == "complete", second.message
    assert first.bindings[0].path != second.bindings[0].path
    release(service, first)
    assert cleanup(service, [first.bindings[0].entry_id]).status == "complete"
    assert second.bindings[0].path.exists() and requirements.resources[0].archive_path.exists()


def test_forged_and_stale_preparation_are_rejected(tmp_path):
    service, requirements = make_cache(tmp_path)
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    forged = replace(plan, rows=(replace(plan.rows[0], destination=tmp_path / "forged.safetensors"),))
    with pytest.raises(ModelResourceError, match="unchanged"):
        service.apply_prepare(forged, confirmed=True)
    save_policy(service.registry, {"cache_limit_bytes": 2 * 1024**3}, expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="changed"):
        service.apply_prepare(plan, confirmed=True)
    assert not (tmp_path / "fast").exists()


def test_registry_interruption_requires_registry_recovery_first(tmp_path, monkeypatch):
    service, requirements = make_cache(tmp_path)
    original = service.registry._finish_recovery
    fired = []
    def fail(receipt):
        if not fired:
            fired.append(True); raise OSError("registry interruption")
        return original(receipt)
    monkeypatch.setattr(service.registry, "_finish_recovery", fail)
    result = prepare(service, requirements)
    assert result.status == "recovery_required"
    with pytest.raises(ResourceRecoveryRequired):
        service.preview_recovery(result.operation_id)
    monkeypatch.setattr(service.registry, "_finish_recovery", original)
    assert service.registry.recover() == "committed"
    assert service.recover(service.preview_recovery(result.operation_id), confirmed=True).status == "complete"


def test_same_byte_unowned_destination_is_never_adopted(tmp_path):
    service, requirements = make_cache(tmp_path)
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    target = plan.rows[0].destination
    target.parent.mkdir(parents=True)
    target.write_bytes(requirements.resources[0].archive_path.read_bytes())
    second = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    assert second.rows[0].status == "held" and "unowned" in second.rows[0].reason
    assert not cache_state(service.registry.snapshot()[0])["entries"]


def test_reused_physical_model_preserves_each_selected_role_and_retention(tmp_path):
    service, requirements = make_cache(tmp_path)
    resource = requirements.resources[0]
    service.registry.register(inspect_model_resource(resource.archive_path), role="unet", family="SDXL", expected_registry=service.registry.snapshot()[1])
    first = prepare(service, requirements)
    assert first.status == "complete", first.message
    alternate = replace(requirements, resources=(replace(resource, role="unet"),))
    second = prepare(service, alternate)
    assert second.status == "complete", second.message
    assert first.bindings[0].entry_id == second.bindings[0].entry_id
    assert first.bindings[0].role == "checkpoint" and second.bindings[0].role == "unet"
    release(service, first); release(service, second)
    save_policy(service.registry, {"role_policies": {"unet": "keep_fast"}}, expected_registry=service.registry.snapshot()[1])
    with pytest.raises(ModelResourceError, match="Keep-on-Fast"):
        service.preview_cleanup([first.bindings[0].entry_id], expected_registry=service.registry.snapshot()[1])


def test_cleanup_crash_after_native_retirement_recovers_registry_only(tmp_path, monkeypatch):
    from core.model_file_retirement import PinnedModelRetirement
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    assert result.status == "complete", result.message
    release(service, result)
    original, fired = PinnedModelRetirement.retire, []
    def fail(self):
        original(self)
        if self.path == result.bindings[0].path and not fired:
            fired.append(True); raise OSError("after exact native retirement")
    monkeypatch.setattr(PinnedModelRetirement, "retire", fail)
    stopped = cleanup(service, [result.bindings[0].entry_id])
    assert stopped.status == "recovery_required" and not result.bindings[0].path.exists()
    monkeypatch.setattr(PinnedModelRetirement, "retire", original)
    preview = service.preview_recovery(stopped.operation_id)
    resource = requirements.resources[0]
    assert preview.paths == ((resource.resource_id, str(resource.archive_path), str(result.bindings[0].path)),)
    recovered = service.recover(preview, confirmed=True)
    assert recovered.status == "complete", recovered.message
    assert requirements.resources[0].archive_path.exists()


def test_prepare_crash_after_staging_link_retirement_recovers(tmp_path, monkeypatch):
    from core.model_file_retirement import PinnedModelRetirement
    service, requirements = make_cache(tmp_path)
    original, fired = PinnedModelRetirement.retire, []
    def fail(self):
        original(self)
        if ".collectigen-cache-" in str(self.path) and not fired:
            fired.append(True); raise OSError("after stage link retirement")
    monkeypatch.setattr(PinnedModelRetirement, "retire", fail)
    stopped = prepare(service, requirements)
    assert stopped.status == "recovery_required"
    monkeypatch.setattr(PinnedModelRetirement, "retire", original)
    recovered = service.recover(service.preview_recovery(stopped.operation_id), confirmed=True)
    assert recovered.status == "complete", recovered.message
    assert recovered.bindings[0].path.stat().st_nlink == 1


def test_archive_is_pinned_through_cache_retirement(tmp_path, monkeypatch):
    from core.model_file_retirement import PinnedModelRetirement
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    release(service, result)
    archive = requirements.resources[0].archive_path
    before = archive.read_bytes()
    original = PinnedModelRetirement.retire
    def prove(self):
        if self.path == result.bindings[0].path:
            with pytest.raises(OSError):
                archive.write_bytes(b"replace")
            with pytest.raises(OSError):
                archive.rename(archive.with_suffix(".renamed"))
        return original(self)
    monkeypatch.setattr(PinnedModelRetirement, "retire", prove)
    assert cleanup(service, [result.bindings[0].entry_id]).status == "complete"
    assert archive.read_bytes() == before


def test_publication_collision_preserves_foreign_file_and_archive(tmp_path, monkeypatch):
    service, requirements = make_cache(tmp_path)
    plan = service.preview_prepare(requirements, expected_registry=service.registry.snapshot()[1])
    target = plan.rows[0].destination
    original = cache_module.os.link
    def collision(source, destination, *args, **kwargs):
        if Path(destination) == target:
            target.write_bytes(b"foreign bytes")
        return original(source, destination, *args, **kwargs)
    monkeypatch.setattr(cache_module.os, "link", collision)
    stopped = service.apply_prepare(plan, confirmed=True)
    assert stopped.status == "recovery_required"
    assert target.read_bytes() == b"foreign bytes" and requirements.resources[0].archive_path.exists()
    recovered = service.recover(service.preview_recovery(stopped.operation_id), confirmed=True)
    assert recovered.status == "recovery_required"
    assert target.read_bytes() == b"foreign bytes"


@pytest.mark.parametrize("replacement", [False, True])
def test_modified_or_replaced_partial_stage_is_not_discarded(tmp_path, monkeypatch, replacement):
    service, requirements = make_cache(tmp_path)
    original, fired = service._save, []
    def fail(value, token):
        updated = original(value, token)
        if any(m.get("phase") == "copying" for op in cache_state(value)["operations"].values() for m in op.get("members", [])) and not fired:
            fired.append(True); raise OSError("interrupt empty stage")
        return updated
    monkeypatch.setattr(service, "_save", fail)
    stopped = prepare(service, requirements)
    monkeypatch.setattr(service, "_save", original)
    baseline = json.loads((service._directory(stopped.operation_id) / "baseline.json").read_text())
    stage = Path(baseline["rows"][0]["stage"])
    if replacement:
        fs_path(stage).rename(fs_path(stage.with_suffix(".retained")))
        fs_path(stage).write_bytes(b"")
    else:
        fs_path(stage).write_bytes(b"foreign partial bytes")
    before = fs_path(stage).read_bytes()
    recovered = service.recover(service.preview_recovery(stopped.operation_id), confirmed=True)
    assert recovered.status == "recovery_required"
    assert fs_path(stage).exists() and fs_path(stage).read_bytes() == before


def test_cleanup_preserves_another_location_even_if_foreign_metadata_reuses_entry_id(tmp_path):
    service, requirements = make_cache(tmp_path)
    result = prepare(service, requirements)
    release(service, result)
    identity = requirements.resources[0].resource_id
    foreign = {"path": str(tmp_path / "another-copy.safetensors"), "file_state": [1, 2, 3], "cache_entry_id": result.bindings[0].entry_id, "future": "retain"}
    with service.registry._writer():
        value, token = service.registry.snapshot()
        value["resources"][identity]["locations"].append(foreign)
        service.registry._save(value, token)
    assert cleanup(service, [result.bindings[0].entry_id]).status == "complete"
    assert foreign in service.registry.snapshot()[0]["resources"][identity]["locations"]
