"""Synthetic exact Fast-reference authority and publication lifetime checks."""
from copy import deepcopy
from dataclasses import replace
import os
from pathlib import Path

import pytest

import core.model_cache as cache_module
import core.model_cache_reference as reference_module
from core.model_cache_reference import ModelCacheReferenceService
from core.model_resource_registry import ModelResourceError
from core.model_use_leases import ModelUseLeaseService, cache_lock, cache_state
from test_model_cache import make_cache, prepare, release

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows exact file-sharing boundary")


@pytest.fixture
def ready(tmp_path):
    cache, requirements = make_cache(tmp_path)
    prepared = prepare(cache, requirements)
    assert prepared.status == "complete", prepared.message
    return cache, requirements, prepared, ModelCacheReferenceService(cache)


def review(ready, **changes):
    cache, _, prepared, references = ready
    binding = prepared.bindings[0]
    args = dict(resource_id=binding.resource_id, selected_path=binding.path,
        entry_id=binding.entry_id, manual_pin_id=prepared.manual_pin_id, role=binding.role,
        family=binding.family, media_type=binding.media_type,
        expected_registry=cache.registry.snapshot()[1])
    args.update(changes)
    return references.review(**args)


def update(cache, mutate):
    with cache.registry._writer():
        value, token = cache.registry.snapshot()
        mutate(value)
        cache.registry._save(value, token)


def test_exact_reference_hashes_only_selected_file_once_per_boundary(ready, monkeypatch):
    cache, requirements, prepared, references = ready
    original = cache_module.inspect_model_resource
    reads = []
    def inspect(path, **kwargs):
        reads.append(Path(path))
        return original(path, **kwargs)
    monkeypatch.setattr(cache_module, "inspect_model_resource", inspect)
    result = review(ready)
    assert reads == [prepared.bindings[0].path]
    assert isinstance(result.review.proof_json, bytes)
    result.inspection.container["untrusted_mutation"] = True
    with references.pinned(result.review) as checked:
        assert checked.inspection.resource_id == prepared.bindings[0].resource_id
        assert "untrusted_mutation" not in checked.inspection.container
    assert reads == [prepared.bindings[0].path] * 2
    assert requirements.resources[0].archive_path not in reads
    state, _ = cache.registry.snapshot()
    assert cache._verify_entry(state, prepared.bindings[0].entry_id) == cache_state(state)["entries"][prepared.bindings[0].entry_id]


@pytest.mark.parametrize("kind", ["mutated", "wrong_service", "expired"])
def test_only_issued_unchanged_review_has_authority(ready, kind):
    cache, _, _, references = ready
    result = review(ready)
    candidate = result.review
    if kind == "mutated":
        candidate = replace(candidate, proof_json=b"{}")
    elif kind == "wrong_service":
        references = ModelCacheReferenceService(cache)
    else:
        references._issued.clear()
    with pytest.raises(ModelResourceError, match="issued"):
        with references.pinned(candidate):
            pytest.fail("Unissued reference was admitted")


@pytest.mark.parametrize("kind", ["owner_phase", "owner_member", "owner_entries", "typed_location", "archive_row", "context", "root", "pin_released", "pin_wrong_entry", "pin_owner", "uncertain"])
def test_changed_ownership_policy_and_pin_proofs_are_held(ready, kind):
    cache, _, prepared, _ = ready
    entry_id = prepared.bindings[0].entry_id
    def mutate(value):
        state = cache_state(value)
        entry = state["entries"][entry_id]
        owner = state["operations"][prepared.operation_id]
        pin = state["leases"][prepared.manual_pin_id]
        record = value["resources"][entry["resource_id"]]
        if kind == "owner_phase": owner["phase"] = "recovery_required"
        elif kind == "owner_member": owner["members"][0]["phase"] = "published"
        elif kind == "owner_entries": owner["entry_ids"] = []
        elif kind == "typed_location":
            next(row for row in record["locations"] if row.get("cache_entry_id") == entry_id)["cache_entry_id"] = "wrong"
        elif kind == "archive_row":
            record["locations"] = [row for row in record["locations"] if row.get("cache_entry_id")]
        elif kind == "context": entry["contexts"] = [{"role": "vae", "family": "SDXL", "media_type": "Images"}]
        elif kind == "root": value["workspace"]["storage_policy"]["fast_root"] += "-changed"
        elif kind == "pin_released": pin["state"] = "released"
        elif kind == "pin_wrong_entry": pin["entry_ids"] = []
        elif kind == "pin_owner": owner["manual_pin_id"] = "wrong"
        else:
            state["leases"]["uncertain-test"] = {"kind": "unknown", "state": "uncertain", "entry_ids": [entry_id]}
    update(cache, mutate)
    with pytest.raises(ModelResourceError):
        review(ready)


@pytest.mark.parametrize("kind", ["missing", "changed"])
def test_receipt_is_required_without_archive_rehash(ready, kind):
    cache, _, prepared, _ = ready
    path = cache._directory(prepared.operation_id) / "baseline.json"
    if kind == "missing": path.unlink()
    else: path.write_text("{}", encoding="utf-8")
    with pytest.raises(ModelResourceError):
        review(ready)


def test_completed_reuse_manual_pin_is_valid_after_original_pin_released(ready):
    cache, requirements, first, _ = ready
    second = prepare(cache, requirements)
    release(cache, first)
    result = review(ready, manual_pin_id=second.manual_pin_id)
    assert result.review.manual_pin_id == second.manual_pin_id


@pytest.mark.parametrize("kind", ["other_path", "bytes", "replacement", "hardlink", "ancestor"])
def test_file_and_ancestor_changes_are_held(ready, tmp_path, kind):
    _, _, prepared, references = ready
    result = review(ready)
    path = prepared.bindings[0].path
    if kind == "other_path":
        other = tmp_path / path.name
        other.write_bytes(path.read_bytes())
        with pytest.raises(ModelResourceError): review(ready, selected_path=other)
        return
    if kind == "bytes":
        data = path.read_bytes(); path.write_bytes(data[:-4] + b"xxxx")
    elif kind == "replacement":
        data = path.read_bytes(); path.rename(path.with_suffix(".saved")); path.write_bytes(data)
    elif kind == "hardlink": os.link(path, tmp_path / "alias.safetensors")
    else: path.parent.rename(path.parent.with_name(path.parent.name + "-moved"))
    with pytest.raises((ModelResourceError, OSError)):
        with references.pinned(result.review): pytest.fail("Changed file admitted")


def test_protected_boundary_is_not_exempted(ready):
    cache, _, prepared, _ = ready
    protected = cache_module.ModelCacheService(cache.registry, protected_roots=(prepared.bindings[0].path.parent,))
    other = (*ready[:3], ModelCacheReferenceService(protected))
    with pytest.raises(ModelResourceError): review(other)


def test_guard_holds_cache_and_native_pins_through_registry_publication(ready):
    cache, requirements, prepared, references = ready
    result = review(ready)
    path = prepared.bindings[0].path
    archive_before = requirements.resources[0].archive_path.read_bytes()
    leases = ModelUseLeaseService(cache.registry)
    pin_review = leases.preview_release(prepared.manual_pin_id)
    with references.pinned(result.review):
        with pytest.raises(ModelResourceError, match="cache operation"):
            leases.release(pin_review, confirmed=True)
        with pytest.raises(OSError):
            with path.open("r+b"): pass
        with pytest.raises(OSError): path.rename(path.with_suffix(".moved"))
        with pytest.raises(OSError): path.parent.rename(path.parent.with_name("moved"))
        with cache.registry._writer():
            value, token = cache.registry.snapshot()
            value["resources"][result.review.resource_id]["reference_test"] = {"published": True}
            cache.registry._save(value, token)
            assert cache.registry.snapshot()[0]["resources"][result.review.resource_id]["reference_test"] == {"published": True}
        with pytest.raises(ModelResourceError):
            with cache_lock(cache.registry): pass
    with cache_lock(cache.registry): pass
    with path.open("r+b"): pass
    assert requirements.resources[0].archive_path.read_bytes() == archive_before
    assert cache_state(cache.registry.snapshot()[0])["leases"][prepared.manual_pin_id]["state"] == "active"


@pytest.mark.parametrize("kind", ["consumer_error", "cancel", "stale_during_hash"])
def test_errors_release_all_guards_without_publication_or_pin_changes(ready, kind):
    cache, _, prepared, references = ready
    result = review(ready)
    before = deepcopy(cache.registry.snapshot()[0])
    def progress(*_):
        if kind == "cancel": raise InterruptedError("synthetic cancellation")
        update(cache, lambda value: value["resources"][result.review.resource_id].update(reference_test="concurrent"))
    with pytest.raises((RuntimeError, InterruptedError, ModelResourceError)):
        with references.pinned(result.review, progress=None if kind == "consumer_error" else progress):
            if kind == "consumer_error": raise RuntimeError("synthetic publisher failure")
            pytest.fail("Changed or cancelled reference admitted")
    with cache_lock(cache.registry): pass
    with prepared.bindings[0].path.open("r+b"): pass
    after = cache.registry.snapshot()[0]
    assert cache_state(after) == cache_state(before)
    if kind != "stale_during_hash": assert after == before


def test_missing_entry_preserves_legacy_verifier_contract(ready):
    cache, _, prepared, _ = ready
    path = prepared.bindings[0].path
    path.unlink()
    value, _ = cache.registry.snapshot()
    entry = cache_state(value)["entries"][prepared.bindings[0].entry_id]
    assert cache._verify_entry(value, prepared.bindings[0].entry_id, allow_missing=True) == entry
    assert cache._verify_entry_with_inspection(value, prepared.bindings[0].entry_id, allow_missing=True) == (entry, None)
    with pytest.raises((ModelResourceError, OSError)): review(ready)


@pytest.mark.parametrize("ids", [None, "entry", {"entry": True}])
def test_malformed_active_use_ids_cannot_be_treated_as_unrelated(ready, ids):
    cache, _, _, _ = ready
    def mutate(value):
        lease = {"kind": "future_owner", "state": "active"}
        if ids is not None: lease["entry_ids"] = ids
        cache_state(value)["leases"]["future-test"] = lease
    # Intentionally corrupt synthetic persisted state to exercise the read boundary;
    # canonical writes correctly reject these malformed collections themselves.
    value, _ = cache.registry.snapshot()
    mutate(value)
    cache.registry.path.write_bytes(cache_module._bytes(value))
    with pytest.raises(ModelResourceError): review(ready)


def test_released_history_keeps_unknown_forward_fields(ready):
    cache, _, _, _ = ready
    update(cache, lambda value: cache_state(value)["leases"].update({"old": {
        "kind": "future_owner", "state": "released", "entry_ids": [], "future": {"opaque": True},
        "reserved_entry_ids": {"historical": "opaque"}}}))
    assert review(ready).inspection.resource_id == ready[2].bindings[0].resource_id


def test_same_file_moved_through_replaced_ancestor_invalidates_review(ready):
    _, _, prepared, references = ready
    result = review(ready)
    path = prepared.bindings[0].path
    old = path.parent.with_name(path.parent.name + "-previous")
    path.parent.rename(old)
    path.parent.mkdir()
    (old / path.name).rename(path)
    with pytest.raises(ModelResourceError, match="proof changed"):
        with references.pinned(result.review): pytest.fail("Replaced ancestor admitted")


def test_nonlocal_ancestor_is_rejected_before_native_pin(ready, monkeypatch):
    parent = ready[2].bindings[0].path.parent
    original = Path.stat
    class NonlocalStat:
        def __init__(self, value): self.value = value
        st_file_attributes = 0x400000
        def __getattr__(self, name): return getattr(self.value, name)
    def changed(path, *args, **kwargs):
        value = original(path, *args, **kwargs)
        return NonlocalStat(value) if path == parent else value
    monkeypatch.setattr(Path, "stat", changed)
    monkeypatch.setattr(reference_module, "_pinned_model_file", lambda *a, **k: pytest.fail("Native pin must not hydrate"))
    with pytest.raises(ModelResourceError, match="local"):
        review(ready)


def test_unrelated_selected_path_is_rejected_before_path_inspection(ready, monkeypatch, tmp_path):
    monkeypatch.setattr(ready[0], "_guard", lambda *a: pytest.fail("Unrelated path inspected"))
    with pytest.raises(ModelResourceError, match="exact available"):
        review(ready, selected_path=tmp_path / "unrelated.safetensors")
