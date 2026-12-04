"""Synthetic reservation/publication/recovery checks; no executable models."""
from dataclasses import replace
from pathlib import Path
import os

import pytest

from core.model_cache import ModelCacheService
from core.model_execution_cache import ModelExecutionCacheService, RECEIPT_NAME
from core.model_resource_registry import ModelResourceError
from core.model_use_leases import ModelUseLeaseService, cache_state, pinned_entries
from test_model_cache import make_cache, prepare

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows cache publication qualification")


def setup(tmp_path, count=2):
    cache, requirements = make_cache(tmp_path, count=count, qualified=True)
    owner = ModelExecutionCacheService(cache.registry, owner_id="synthetic-adapter", owner_version="1")
    return cache, requirements, owner


def owned(cache, requirements, owner, root):
    preview = cache.preview_prepare(requirements, expected_registry=cache.registry.snapshot()[1])
    return owner.prepare(receipt_root=root, owner_fingerprint="a" * 64, owner_context={},
        requirements=requirements, expected_registry=preview.registry_token, cache_preview=preview,
        requirement_resolver=cache.requirement_resolver)


def test_reservation_is_durable_before_first_publication_and_preserves_manual_pin(tmp_path, monkeypatch):
    cache, requirements, owner = setup(tmp_path)
    manual = prepare(cache, requirements)
    saves = []
    original = ModelCacheService._finish_prepare
    def inspect_first(service, value, token, operation_id, baseline, *args):
        state = cache_state(service.registry.snapshot()[0])
        pin_id = state["operations"][operation_id]["execution_pin_id"]
        pin = state["leases"][pin_id]
        assert set(pin["reserved_entry_ids"]) == {r["entry_id"] for r in baseline["rows"]}
        assert all(r["entry_id"] in pinned_entries(state) for r in baseline["rows"])
        assert state["leases"][manual.manual_pin_id]["state"] == "active"
        saves.append(pin_id)
        return original(service, value, token, operation_id, baseline, *args)
    monkeypatch.setattr(ModelCacheService, "_finish_prepare", inspect_first)
    status = owned(cache, requirements, owner, tmp_path)
    assert status.status == "ready" and saves == [status.execution_id]
    state = cache_state(cache.registry.snapshot()[0])
    assert "manual_pin_id" not in state["operations"][status.operation_id]
    leases = ModelUseLeaseService(cache.registry, terminal_verifier=lambda *a: "process_stopped")
    with pytest.raises(ModelResourceError):
        leases.preview_release(status.execution_id)
    with pytest.raises(ModelResourceError):
        leases.reconcile_use(status.execution_id)
    assert all(Path(path).exists() for _, path in status.bindings)


@pytest.mark.parametrize("fault", ["prepared", "copying", "published", "available", "complete"])
def test_publication_fault_keeps_exact_locator_and_all_future_entry_pins(tmp_path, monkeypatch, fault):
    cache, requirements, owner = setup(tmp_path)
    original = ModelCacheService._save
    fired = []
    def fail(service, value, token):
        result = original(service, value, token)
        for op in cache_state(value)["operations"].values():
            if (op["phase"] == fault or any(m["phase"] == fault for m in op.get("members", []))) and not fired:
                fired.append(True)
                raise OSError("synthetic fault")
        return result
    monkeypatch.setattr(ModelCacheService, "_save", fail)
    status = owned(cache, requirements, owner, tmp_path)
    assert fired and status.status in {"ready", "recovery_required"}
    assert (tmp_path / RECEIPT_NAME).exists()
    state = cache_state(cache.registry.snapshot()[0])
    assert len(state["leases"][status.execution_id]["reserved_entry_ids"]) == 2
    monkeypatch.setattr(ModelCacheService, "_save", original)
    reopened = ModelExecutionCacheService(cache.registry, owner_id="synthetic-adapter", owner_version="1")
    recovered = reopened.recover(status.receipt_path)
    assert recovered.status == "ready" and recovered.execution_id == status.execution_id
    assert len(recovered.bindings) == 2
    with pytest.raises(ModelResourceError, match="pinned"):
        cache.preview_cleanup(state["leases"][status.execution_id]["reserved_entry_ids"],
            expected_registry=cache.registry.snapshot()[1])


def test_receipt_and_state_compare_before_transition_and_no_manual_conversion(tmp_path):
    cache, requirements, owner = setup(tmp_path)
    status = owned(cache, requirements, owner, tmp_path)
    _, record = owner.read(status.receipt_path)
    with pytest.raises(ModelResourceError, match="trusted owner"):
        owner.update(status.receipt_path, record, {"state": "released"})
    owner.transition_verifier = lambda execution_id, snapshot, proof: {"phase": "bound", "plan_fingerprint": "b" * 64} if proof == "synthetic-owner-proof" else None
    owner.update(status.receipt_path, record, "synthetic-owner-proof")
    with pytest.raises(ModelResourceError, match="ownership changed"):
        owner.update(status.receipt_path, record, {"state": "released"})
    status.receipt_path.write_bytes(b"{}")
    with pytest.raises(ModelResourceError, match="receipt"):
        owner.status(status.receipt_path)
    state = cache_state(cache.registry.snapshot()[0])
    assert state["leases"][status.execution_id]["state"] == "active"


def test_qualified_label_without_owner_reconstruction_is_held(tmp_path):
    cache, requirements, owner = setup(tmp_path)
    with pytest.raises(ModelResourceError, match="trusted owner"):
        owner.prepare(receipt_root=tmp_path, owner_fingerprint="a" * 64, owner_context={},
            requirements=requirements, expected_registry=cache.registry.snapshot()[1])
    assert not (tmp_path / RECEIPT_NAME).exists()
