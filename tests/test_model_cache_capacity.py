"""Synthetic least-used admission and same-attempt cleanup/copy recovery."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import os

import pytest

from core.model_cache import ModelCacheService, ModelRequirementSet
from core.model_cache_capacity import review_capacity, victim_usage_token, review_cleanup_recommendation
from core.model_resource_registry import ModelResourceError
from core.model_storage_policy import load_policy, save_policy
from core.model_usage import ModelUsageService, UsageAdmissionFacts, UsageAttestation
from core.model_use_leases import cache_state, digest, pinned_entries
from test_model_cache import make_cache, prepare, release

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows owned cache retirement qualification")


def remember(registry, resource_id, execution_id):
    facts = UsageAdmissionFacts("synthetic-capacity-owner", "1", execution_id,
        (resource_id,), digest([resource_id]))
    service = ModelUsageService(registry, admission_verifier=lambda _: facts)
    if not service.summary()["enabled"]:
        service.set_enabled(True)
    admission = service.admit(facts.owner_id, facts.owner_version, facts.execution_id,
        facts.resource_ids, facts.required_set_digest)
    service.success_verifier = lambda _: UsageAttestation(facts.owner_id, facts.owner_version,
        facts.execution_id, facts.resource_ids, facts.required_set_digest,
        datetime.now(timezone.utc).isoformat(), admission)
    assert service.record_success(admission, "synthetic-proof")["state"] == "recorded"


def capacity_fixture(tmp_path, *, victims_needed=1, history=True, automatic="least_used"):
    """Real tiny-file cache and usage services, shared with the coordinator UI tests."""
    cache, all_requirements = make_cache(tmp_path, count=4, qualified=True)
    victims = all_requirements.resources[:2]
    incoming = all_requirements.resources[2:]
    cache.requirement_resolver = lambda *args: victims
    existing = prepare(cache, replace(all_requirements, resources=victims))
    assert existing.status == "complete", existing.message
    release(cache, existing)
    if history:
        remember(cache.registry, victims[0].resource_id, "rare-1")
        remember(cache.registry, victims[1].resource_id, "common-1")
        remember(cache.registry, victims[1].resource_id, "common-2")
    value, token = cache.registry.snapshot()
    sizes = [value["resources"][row.resource_id]["identity"]["size"] for row in all_requirements.resources]
    save_policy(cache.registry, {"cache_limit_bytes": sum(sizes[2:]) + (sizes[1] if victims_needed == 1 else 0),
        "automatic_cleanup": automatic}, expected_registry=token)
    cache.requirement_resolver = lambda *args: incoming
    requirements = replace(all_requirements, resources=incoming)
    return cache, requirements, existing


def review(cache, requirements):
    return cache.preview_prepare(requirements, expected_registry=cache.registry.snapshot()[1])


def recommend(cache,target):
    return cache.recommend_cleanup(target,expected_registry=cache.registry.snapshot()[1])


@pytest.mark.parametrize("protection",["keep_fast","manual_pin","uncertain_use"])
def test_standalone_recommendation_protects_other_copies_and_retains_archives(tmp_path,protection):
    cache,requirements,old=capacity_fixture(tmp_path,automatic="off")
    value,token=cache.registry.snapshot()
    common=old.bindings[1]
    if protection=="keep_fast":
        save_policy(cache.registry,{"resource_policies":{common.resource_id:"keep_fast"}},expected_registry=token)
    else:
        with cache.registry._writer():
            cache_state(value)["leases"]["synthetic-protected"]={
                "kind":"manual" if protection=="manual_pin" else "external",
                "state":"active" if protection=="manual_pin" else "uncertain",
                "entry_ids":[common.entry_id]}
            cache.registry._save(value,token)
    value,token=cache.registry.snapshot()
    entries=cache_state(value)["entries"]
    archives={Path(entry["archive_path"]):Path(entry["archive_path"]).read_bytes() for entry in entries.values()}
    before=cache.registry.path.read_bytes()
    target=entries[old.bindings[0].entry_id]["size"]
    recommendation,preview=recommend(cache,target)
    assert recommendation.ready and recommendation.entry_ids==(old.bindings[0].entry_id,)
    assert recommendation.reclaimable_bytes==target
    assert recommendation.protected_count==recommendation.retained_count==1
    assert recommendation.protected_bytes==recommendation.retained_bytes==entries[common.entry_id]["size"]
    assert recommendation.exclusions[0].entry_id==common.entry_id
    assert preview.entry_ids==recommendation.entry_ids and preview.usage_token
    assert cache.registry.path.read_bytes()==before
    result=cache.apply_cleanup(preview,confirmed=True)
    assert result.status=="complete",result.message
    assert not old.bindings[0].path.exists() and common.path.exists()
    assert all(path.read_bytes()==content for path,content in archives.items())
    saved=cache.registry.snapshot()[0]
    assert load_policy(saved["workspace"]).automatic_cleanup=="off"
    assert all(identity in saved["resources"] for identity in (binding.resource_id for binding in old.bindings))


@pytest.mark.parametrize("history",["disabled","unknown","compacted"])
def test_standalone_unknown_history_never_means_zero_use(tmp_path,history,monkeypatch):
    cache,requirements,old=capacity_fixture(tmp_path,history=history!="unknown",automatic="off")
    if history=="disabled":ModelUsageService(cache.registry).set_enabled(False)
    elif history=="unknown":ModelUsageService(cache.registry).set_enabled(True)
    elif history=="compacted":
        with cache.registry._writer():
            value,token=cache.registry.snapshot();value["model_usage"]["compacted"]=True
            cache.registry._save(value,token)
    calls=[]
    monkeypatch.setattr(cache,"_qualify_cleanup",lambda *a,**k:calls.append(a) or pytest.fail("Unknown history must not qualify a victim"))
    recommendation,preview=recommend(cache,1)
    assert not recommendation.ready and not recommendation.victims and preview is None
    assert recommendation.reclaimable_bytes==0 and recommendation.retained_count==2
    assert recommendation.protected_count==2 and not calls
    assert all(binding.path.exists() for binding in old.bindings)


def test_standalone_changed_archive_is_excluded_and_remaining_target_must_be_met(tmp_path):
    cache,requirements,old=capacity_fixture(tmp_path,automatic="off")
    entries=cache_state(cache.registry.snapshot()[0])["entries"]
    rare=entries[old.bindings[0].entry_id]
    Path(rare["archive_path"]).write_bytes(b"changed permanent original")
    recommendation,preview=recommend(cache,1)
    assert recommendation.ready and recommendation.entry_ids==(old.bindings[1].entry_id,)
    assert recommendation.protected_count==1
    assert recommendation.exclusions[0].entry_id==old.bindings[0].entry_id
    recommendation,preview=recommend(cache,sum(entry["size"] for entry in entries.values()))
    assert not recommendation.ready and not recommendation.victims and preview is None
    assert recommendation.reclaimable_bytes==0 and recommendation.retained_count==2
    assert all(binding.path.exists() for binding in old.bindings)


@pytest.mark.parametrize("change",["pin","use"])
def test_standalone_recommendation_stales_on_new_pin_or_success(tmp_path,change):
    cache,requirements,old=capacity_fixture(tmp_path,automatic="off")
    recommendation,preview=recommend(cache,1)
    if change=="use":remember(cache.registry,old.bindings[0].resource_id,"new-use-after-recommendation")
    else:
        from core.model_use_leases import add_manual_pin
        with cache.registry._writer():
            value,token=cache.registry.snapshot()
            add_manual_pin(cache_state(value),[old.bindings[0].entry_id],old.operation_id)
            cache.registry._save(value,token)
    before=cache.registry.path.read_bytes()
    with pytest.raises(ModelResourceError,match="changed"):
        cache.apply_cleanup(preview,confirmed=True)
    assert cache.registry.path.read_bytes()==before
    assert all(binding.path.exists() for binding in old.bindings)


@pytest.mark.parametrize("new_use",[False,True])
def test_standalone_recommendation_interruption_keeps_fixed_victims_and_usage_proof(tmp_path,monkeypatch,new_use):
    cache,requirements,old=capacity_fixture(tmp_path,automatic="off")
    target=sum(entry["size"] for entry in cache_state(cache.registry.snapshot()[0])["entries"].values())
    recommendation,preview=recommend(cache,target)
    original=cache._save;fired=[]
    def stop(value,token):
        result=original(value,token)
        if not fired and any(op.get("kind")=="cleanup" and len(op.get("retired",[]))==1
                             for op in cache_state(value)["operations"].values()):
            fired.append(True);raise OSError("synthetic after first exact retirement")
        return result
    monkeypatch.setattr(cache,"_save",stop)
    outcome=cache.apply_cleanup(preview,confirmed=True)
    assert fired and outcome.status=="recovery_required"
    assert not old.bindings[0].path.exists() and old.bindings[1].path.exists()
    if new_use:remember(cache.registry,old.bindings[1].resource_id,"new-use-after-interrupted-cleanup")
    reopened=ModelCacheService(cache.registry)
    result=reopened.recover(reopened.preview_recovery(outcome.operation_id),confirmed=True)
    assert result.status==("recovery_required" if new_use else "complete")
    if new_use:assert "Successful-use evidence changed" in result.message
    state=cache_state(cache.registry.snapshot()[0])
    assert tuple(state["operations"][outcome.operation_id]["entry_ids"])==recommendation.entry_ids
    assert old.bindings[1].path.exists()==new_use
    assert all(Path(entry["archive_path"]).exists() for entry in state["entries"].values())


def test_standalone_recommendation_requires_positive_target_and_preserves_insufficient_set(tmp_path):
    cache,requirements,old=capacity_fixture(tmp_path,automatic="off")
    for target in (0,-1,True,2**63):
        with pytest.raises(ModelResourceError,match="positive"):recommend(cache,target)
    recommendation,preview=recommend(cache,2**62)
    assert not recommendation.ready and not recommendation.entry_ids and preview is None
    assert all(binding.path.exists() for binding in old.bindings)


def test_review_removes_only_exact_least_used_copy_then_prepares_whole_set(tmp_path):
    cache, requirements, old = capacity_fixture(tmp_path)
    before = [binding.path.read_bytes() for binding in old.bindings]
    plan = review(cache, requirements)
    assert plan.can_prepare and plan.capacity.ready
    assert len(plan.capacity.victims) == 1
    assert plan.capacity.victims[0].entry_id == old.bindings[0].entry_id
    assert [binding.path.read_bytes() for binding in old.bindings] == before
    progress = []
    result = cache.apply_prepare(plan, confirmed=True, progress=lambda c, t, m: progress.append(m))
    assert result.status == "complete", result.message
    assert len(result.bindings) == 2 and result.manual_pin_id
    assert not old.bindings[0].path.exists() and old.bindings[1].path.read_bytes() == before[1]
    assert all(row.archive_path.exists() for row in requirements.resources)
    assert any("phase 1/2" in message for message in progress) and any("phase 2/2" in message for message in progress)
    state = cache_state(cache.registry.snapshot()[0])
    parent = state["operations"][result.operation_id]
    assert parent["phase"] == "complete"
    assert state["operations"][parent["space_cleanup_id"]]["phase"] == "complete"
    assert all(binding.entry_id in pinned_entries(state) for binding in result.bindings)


@pytest.mark.parametrize("hold", ["disabled_history", "unknown_history", "compacted", "manual_set", "too_large", "keep_fast", "manual_pin", "archive_missing"])
def test_unprovable_full_admission_never_offers_partial_victims(tmp_path, hold):
    cache, requirements, old = capacity_fixture(tmp_path, victims_needed=2, history=hold != "unknown_history")
    value, token = cache.registry.snapshot()
    if hold == "disabled_history":
        ModelUsageService(cache.registry).set_enabled(False)
    elif hold == "compacted":
        with cache.registry._writer():
            value["model_usage"]["compacted"] = True
            cache.registry._save(value, token)
    elif hold == "manual_set":
        requirements = replace(requirements, qualification="unknown")
    elif hold == "too_large":
        save_policy(cache.registry, {"cache_limit_bytes": 1}, expected_registry=token)
    elif hold == "keep_fast":
        save_policy(cache.registry, {"resource_policies": {old.bindings[0].resource_id: "keep_fast"}}, expected_registry=token)
    elif hold == "manual_pin":
        with cache.registry._writer():
            from core.model_use_leases import add_manual_pin
            add_manual_pin(cache_state(value), [old.bindings[0].entry_id], old.operation_id)
            cache.registry._save(value, token)
    elif hold == "archive_missing":
        Path(cache_state(value)["entries"][old.bindings[0].entry_id]["archive_path"]).unlink()
    plan = review(cache, requirements)
    assert not plan.can_prepare and not plan.capacity.ready and not plan.capacity.victims
    with pytest.raises(ModelResourceError, match="held"):
        cache.apply_prepare(plan, confirmed=True)
    assert all(binding.path.exists() for binding in old.bindings)


def test_off_preserves_explicit_cleanup_hold(tmp_path):
    cache, requirements, old = capacity_fixture(tmp_path, automatic="off")
    with pytest.raises(ModelResourceError, match="limit"):
        review(cache, requirements)
    assert all(binding.path.exists() for binding in old.bindings)


@pytest.mark.parametrize("fault", ["parent_reserved", "retiring", "retired_before_save", "one_retired", "cleanup_complete", "copying", "published"])
def test_every_cleanup_copy_boundary_recovers_same_parent_without_reselection(tmp_path, monkeypatch, fault):
    cache, requirements, old = capacity_fixture(tmp_path, victims_needed=2)
    plan = review(cache, requirements)
    original = cache._save
    fired = []
    def fail(value, token):
        state = cache_state(value)
        parents = [op for op in state["operations"].values() if op.get("space_cleanup_id")]
        child = state["operations"][parents[0]["space_cleanup_id"]] if parents else {}
        parent = parents[0] if parents else {}
        hit = ((fault == "parent_reserved" and bool(parent) and child["phase"] == "prepared")
            or (fault == "retiring" and bool(child.get("retiring")))
            or (fault in {"retired_before_save", "one_retired"} and len(child.get("retired", [])) == 1)
            or (fault == "cleanup_complete" and child.get("phase") == "complete")
            or (fault in {"copying", "published"} and any(row["phase"] == fault for row in parent.get("members", []))))
        if hit and not fired and fault == "retired_before_save":
            fired.append(True); raise OSError("synthetic after exact file retirement before registry save")
        result = original(value, token)
        if hit and not fired:
            fired.append(True); raise OSError("synthetic retained phase interruption")
        return result
    monkeypatch.setattr(cache, "_save", fail)
    result = cache.apply_prepare(plan, confirmed=True)
    assert fired and result.status == "recovery_required", result.message
    value, _ = cache.registry.snapshot()
    parent = cache_state(value)["operations"][result.operation_id]
    assert set(parent["reserved_entry_ids"]) <= pinned_entries(cache_state(value))
    monkeypatch.setattr(cache, "_save", original)
    # A child selected in the normal Recovery UI routes to its parent, which
    # repeats whole-set admission before authorizing any remaining retirement.
    reopen = ModelCacheService(cache.registry)
    recovery = reopen.preview_recovery(parent["space_cleanup_id"])
    assert recovery.operation_id == result.operation_id and recovery.capacity.victims == plan.capacity.victims
    outcome = reopen.recover(recovery, confirmed=True)
    assert outcome.status == "complete", outcome.message
    assert len(outcome.bindings) == 2 and all(Path(row.path).exists() for row in outcome.bindings)
    assert all(not row.path.exists() for row in old.bindings)


def test_changed_victim_history_after_partial_cleanup_holds_remaining_copy(tmp_path, monkeypatch):
    cache, requirements, old = capacity_fixture(tmp_path, victims_needed=2)
    original = cache._save
    fired = []
    def stop(value, token):
        saved = original(value, token)
        if any(op.get("preparation_id") and len(op.get("retired", [])) == 1
                for op in cache_state(value)["operations"].values()) and not fired:
            fired.append(True); raise OSError("synthetic partial cleanup")
        return saved
    monkeypatch.setattr(cache, "_save", stop)
    result = cache.apply_prepare(review(cache, requirements), confirmed=True)
    assert result.status == "recovery_required" and not old.bindings[0].path.exists()
    monkeypatch.setattr(cache, "_save", original)
    remember(cache.registry, old.bindings[1].resource_id, "new-victim-use")
    recovery = cache.preview_recovery(result.operation_id)
    held = cache.recover(recovery, confirmed=True)
    assert held.status == "recovery_required" and "history changed" in held.message
    assert old.bindings[1].path.exists()


def test_changed_incoming_source_prevents_any_cleanup(tmp_path):
    cache, requirements, old = capacity_fixture(tmp_path)
    plan = review(cache, requirements)
    requirements.resources[-1].archive_path.write_bytes(b"synthetic changed source")
    with pytest.raises(ModelResourceError):
        cache.apply_prepare(plan, confirmed=True)
    assert all(row.path.exists() for row in old.bindings)


def test_unrelated_success_does_not_change_fixed_victim_token(tmp_path):
    cache, requirements, _ = capacity_fixture(tmp_path)
    plan = review(cache, requirements)
    ids = [row.resource_id for row in plan.capacity.victims]
    remember(cache.registry, requirements.resources[0].resource_id, "unrelated-supported-use")
    assert victim_usage_token(cache.registry.snapshot()[0], ids) == plan.capacity.usage_token


def test_free_space_reserve_can_trigger_cleanup_even_below_cache_limit(tmp_path, monkeypatch):
    import core.model_cache as module
    cache, requirements, old = capacity_fixture(tmp_path)
    save_policy(cache.registry, {"cache_limit_bytes": 1024**3, "minimum_free_bytes": 10}, expected_registry=cache.registry.snapshot()[1])
    sizes = {str(row.path): row.path.stat().st_size for row in old.bindings}
    incoming_bytes = sum(row.archive_path.stat().st_size for row in requirements.resources)
    base_free = incoming_bytes + 10 - sizes[str(old.bindings[0].path)]
    monkeypatch.setattr(module.shutil, "disk_usage", lambda _: SimpleNamespace(free=base_free +
        sum(size for path, size in sizes.items() if not Path(path).exists())))
    plan = review(cache, requirements)
    assert plan.can_prepare and plan.capacity.required_bytes == sizes[str(old.bindings[0].path)]
    result = cache.apply_prepare(plan, confirmed=True)
    assert result.status == "complete", result.message


def test_newly_occupied_incoming_destination_blocks_before_first_retirement(tmp_path, monkeypatch):
    cache, requirements, old = capacity_fixture(tmp_path)
    plan = review(cache, requirements)
    original = cache._finish_prepare
    def occupied(value, token, operation_id, baseline, *args):
        Path(baseline["rows"][0]["destination"]).write_bytes(b"synthetic foreign bytes")
        return original(value, token, operation_id, baseline, *args)
    monkeypatch.setattr(cache, "_finish_prepare", occupied)
    result = cache.apply_prepare(plan, confirmed=True)
    assert result.status == "recovery_required" and "occupied" in result.message
    assert all(row.path.exists() for row in old.bindings)


def test_incoming_reserved_union_survives_manual_pin_release_during_interruption(tmp_path, monkeypatch):
    from core.model_use_leases import ModelUseLeaseService
    cache, requirements, old = capacity_fixture(tmp_path)
    original = cache._finish_prepare
    monkeypatch.setattr(cache, "_finish_prepare", lambda *a, **k: (_ for _ in ()).throw(OSError("synthetic before cleanup")))
    result = cache.apply_prepare(review(cache, requirements), confirmed=True)
    assert result.status == "recovery_required"
    leases = ModelUseLeaseService(cache.registry)
    leases.release(leases.preview_release(result.manual_pin_id), confirmed=True)
    state = cache_state(cache.registry.snapshot()[0])
    reserved = state["operations"][result.operation_id]["reserved_entry_ids"]
    assert len(reserved) == 2 and set(reserved) <= pinned_entries(state)
    monkeypatch.setattr(cache, "_finish_prepare", original)
    recovered = cache.recover(cache.preview_recovery(result.operation_id), confirmed=True)
    assert recovered.status == "complete" and recovered.manual_pin_id != result.manual_pin_id


def test_bounded_review_and_other_volume_never_count_partial_reclaimable_space(tmp_path):
    from core.model_storage_policy import ModelStoragePolicy
    fast = tmp_path / "fast"
    state = {"schema_version": 1, "entries": {}, "operations": {}, "leases": {}, "root_generations": {}}
    observations = []
    for index in range(65):
        identity = "sha256:" + f"{index:064x}"
        state["entries"][str(index)] = {"state": "available", "resource_id": identity,
            "path": str(fast / f"{index}.safetensors"), "file_state": [1, index + 1, 1, 1, 0],
            "size": 1, "role": "checkpoint", "family": "SDXL", "media_type": "Images"}
        observations.append({"owner_id": "synthetic", "owner_version": "1", "execution_id": f"run-{index}",
            "resource_ids": [identity], "required_set_digest": "c" * 64, "sequence": index + 1,
            "completed_at": "2026-01-01T00:00:00+00:00"})
    snapshot = {"model_cache": state, "model_usage": {"schema_version": 1, "enabled": True,
        "generation": "a" * 32, "next_sequence": 66, "closed_through": 65, "pending": {},
        "observations": observations, "compacted": False}}
    policy = ModelStoragePolicy(mode="tiered", fast_root=str(fast), cache_limit_bytes=2,
        minimum_free_bytes=0, automatic_cleanup="least_used")
    checked = []
    def qualify(key):
        checked.append(key)
        return state["entries"][key]
    result = review_capacity(snapshot, policy=policy, incoming_ids=("sha256:" + "f" * 64,),
        incoming_bytes=2, incoming_complete=True, new_bytes=2, charged_bytes=65, free_bytes=1000,
        volume_id=1, qualify=qualify)
    assert not result.ready and not result.victims and len(checked) == 64
    checked.clear()
    result = review_capacity(snapshot, policy=policy, incoming_ids=("sha256:" + "f" * 64,),
        incoming_bytes=2, incoming_complete=True, new_bytes=2, charged_bytes=65, free_bytes=1000,
        volume_id=2, qualify=qualify)
    assert not result.ready and not result.victims and not checked
    result=review_cleanup_recommendation(snapshot,policy=policy,target_bytes=65,volume_id=1,qualify=qualify)
    assert not result.ready and not result.entry_ids and result.reclaimable_bytes==0
    assert len(checked)==64 and result.protected_count==1 and result.retained_count==65
    checked.clear()
    result=review_cleanup_recommendation(snapshot,policy=policy,target_bytes=1,volume_id=2,qualify=qualify)
    assert not result.ready and not checked and result.protected_count==65
    assert len(result.exclusions)==64


def test_parent_recovery_checks_current_protected_boundaries_for_child_victims(tmp_path, monkeypatch):
    cache, requirements, old = capacity_fixture(tmp_path)
    monkeypatch.setattr(cache, "_finish_prepare", lambda *a, **k: (_ for _ in ()).throw(OSError("synthetic before cleanup")))
    result = cache.apply_prepare(review(cache, requirements), confirmed=True)
    state = cache_state(cache.registry.snapshot()[0])
    forbidden = state["entries"][old.bindings[0].entry_id]["archive_path"]
    reopened = ModelCacheService(cache.registry, protected_roots=(forbidden,))
    with pytest.raises(ModelResourceError, match="separate"):
        reopened.preview_recovery(result.operation_id)
    assert all(row.path.exists() for row in old.bindings)


def test_no_fixed_cap_capacity_still_obeys_free_space_reserve(tmp_path):
    from core.model_storage_policy import ModelStoragePolicy
    policy = ModelStoragePolicy(mode="tiered", fast_root=str(tmp_path / "fast"),
        cache_limit_bytes=1, minimum_free_bytes=10, automatic_cleanup="least_used",
        cache_limit_mode="unlimited")
    snapshot = {}
    fit = review_capacity(snapshot, policy=policy, incoming_ids=(), incoming_bytes=2,
        incoming_complete=True, new_bytes=2, charged_bytes=100, free_bytes=100,
        volume_id=1, qualify=lambda _: pytest.fail("No victim should be inspected"))
    assert fit.ready and fit.required_bytes == 0 and not fit.victims
    assert fit.cache_limit_mode == "unlimited"
    held = review_capacity(snapshot, policy=policy, incoming_ids=(), incoming_bytes=2,
        incoming_complete=True, new_bytes=2, charged_bytes=100, free_bytes=11,
        volume_id=1, qualify=lambda _: pytest.fail("Unqualified victim must not be inspected"))
    assert not held.ready and held.required_bytes == 1 and not held.victims
