"""Synthetic canonical adapters exercise exact structured-history boundaries."""
from contextlib import contextmanager
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.structured_history import (
    CanonicalEvidence, DomainChange, DomainCursor, DomainEntityRef, DomainScopeRef,
    DomainState, DomainUnit, StructuredHistoryError, StructuredHistoryStore,
)


@pytest.fixture
def rig(tmp_path):
    scope = DomainScopeRef("binding", 1, "profile", tmp_path / "private", tmp_path / "private" / "history",
        ("collections:collections", "allowed_details:tags", "allowed_details:relationships"),
        "configuration-one", (("collections", 1), ("allowed_details", 1)))
    config = {"valid": True, "entered": False, "calls": 0}
    @contextmanager
    def guard(selected):
        assert selected == scope
        if not config["valid"]:
            raise StructuredHistoryError("Configuration changed")
        assert not config["entered"], "Non-reentrant settings guard was entered twice"
        config["entered"] = True
        config["calls"] += 1
        try:
            yield
        finally:
            config["entered"] = False
    entity = DomainEntityRef("collections", "collections:collections", "group", "concept.synthetic", "incarnation-one")
    store = StructuredHistoryStore(scope, authority_guard=guard)
    path = tmp_path / "canonical.json"
    def state(value, *, selected=entity):
        raw = None if value is None else json.dumps(value, sort_keys=True).encode()
        keys = ("description", "members", "unknown")
        return DomainState(selected, value is not None,
            tuple(DomainUnit(key, 1, json.dumps(value[key]) if value is not None and key in value else None) for key in keys),
            (CanonicalEvidence(selected.authority_id, raw),))
    def read():
        raw = path.read_bytes() if path.exists() else None
        return (state(json.loads(raw) if raw is not None else None),)
    def publish(value):
        if value is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(state(value).evidence[0].raw)
    def save(value, **kwargs):
        with store.locked():
            before = read()[0]
            after = state(value)
            receipt = store.prepare((DomainChange(before, after),), operation_kind="synthetic_save", **kwargs)
            publish(value)
            versions = store.commit(receipt, read_current=read) if receipt else ()
        return receipt, versions
    return SimpleNamespace(scope=scope, config=config, guard=guard, entity=entity, store=store,
        path=path, state=state, read=read, publish=publish, save=save)


def test_explicit_current_observation_records_baseline_gap_and_noop_without_canonical_write(rig):
    rig.publish({"description": "present before capture", "outside": "one"})
    current = rig.read()[0]; raw = rig.path.read_bytes()
    baseline = rig.store.observe_current(current, expected_head_id="", operation_id="observe-initial", read_current=lambda: rig.read()[0])
    assert baseline.outcome == "recorded_baseline" and baseline.version.origin == "baseline"
    assert baseline.version.transaction_id == "" and baseline.version.restored_from == ""
    assert rig.path.read_bytes() == raw and rig.store.pending() == ()
    journal = rig.store.journal.path.read_bytes()
    rig.publish({"description": "present before capture", "outside": "later unrelated evidence"})
    current = rig.read()[0]
    unchanged = rig.store.observe_current(current, expected_head_id=baseline.version.version_id,
        operation_id="observe-unchanged", read_current=lambda: rig.read()[0])
    assert unchanged.outcome == "already_current" and unchanged.version == baseline.version
    assert rig.store.journal.path.read_bytes() == journal
    rig.publish({"description": "unrecorded change"}); current = rig.read()[0]; raw = rig.path.read_bytes()
    observed = rig.store.observe_current(current, expected_head_id=baseline.version.version_id,
        operation_id="observe-gap", read_current=lambda: rig.read()[0], reason="Reviewed current state")
    assert observed.outcome == "recorded_observation" and observed.version.origin == "observed"
    assert observed.version.parent_id == baseline.version.version_id
    assert rig.path.read_bytes() == raw and rig.store.pending() == ()
    receipt, versions = rig.save({"description": "ordinary next save"})
    assert receipt.members[0].parent_id == observed.version.version_id and versions[0].origin == "save"


def test_observation_guards_exact_current_head_pending_work_and_readonly_authority(rig):
    rig.save({"description": "recorded"}); head = rig.store.current_head(rig.entity)
    rig.publish({"description": "unrecorded"}); current = rig.read()[0]
    with pytest.raises(StructuredHistoryError, match="head changed"):
        rig.store.observe_current(current, expected_head_id="wrong", operation_id="wrong-head", read_current=lambda: current)
    with pytest.raises(StructuredHistoryError, match="canonical state changed"):
        rig.store.observe_current(current, expected_head_id=head.version_id, operation_id="wrong-current", read_current=lambda: rig.state({"description": "other"}))
    @contextmanager
    def readonly_guard(scope):
        assert scope.writable_domains == ()
        yield
    readonly = StructuredHistoryStore(replace(rig.scope, writable_domains=()), authority_guard=readonly_guard)
    with pytest.raises(StructuredHistoryError, match="writ|disabled|enabled"):
        readonly.observe_current(current, expected_head_id=head.version_id, operation_id="readonly", read_current=lambda: current)
    rig.publish({"description": "recorded"})
    receipt = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "pending"})),), operation_kind="pending")
    journal = rig.store.journal.path.read_bytes()
    with pytest.raises(StructuredHistoryError, match="pending canonical"):
        rig.store.observe_current(rig.read()[0], expected_head_id=head.version_id, operation_id="pending-observation", read_current=lambda: rig.read()[0])
    assert rig.store.journal.path.read_bytes() == journal and rig.store.receipt(receipt.transaction_id) == receipt


@pytest.mark.parametrize("stage", ["snapshot", "before_append", "after_append"])
def test_observation_interruption_and_exact_retry_reopen(rig, monkeypatch, stage):
    rig.publish({"description": "current"}); current = rig.read()[0]; raw = rig.path.read_bytes()
    original_snapshot, original_append = rig.store._snapshot, rig.store.journal._append
    def snapshot(state):
        original_snapshot(state)
        raise OSError("synthetic snapshot delivery")
    def append(event):
        if stage == "after_append": original_append(event)
        raise OSError("synthetic append delivery")
    if stage == "snapshot": monkeypatch.setattr(rig.store, "_snapshot", snapshot)
    else: monkeypatch.setattr(rig.store.journal, "_append", append)
    with pytest.raises(OSError, match="synthetic"):
        rig.store.observe_current(current, expected_head_id="", operation_id="retry-observation", read_current=lambda: rig.read()[0])
    assert rig.path.read_bytes() == raw
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    result = reopened.observe_current(current, expected_head_id="", operation_id="retry-observation", read_current=lambda: rig.read()[0])
    assert result.outcome == ("already_recorded" if stage == "after_append" else "recorded_baseline")
    assert len(reopened.query(rig.entity).versions) == 1 and reopened.pending() == ()
    again = reopened.observe_current(current, expected_head_id="", operation_id="retry-observation", read_current=lambda: rig.read()[0])
    assert again.version == result.version and again.outcome == "already_recorded"


def test_observation_snapshot_time_canonical_drift_never_publishes_event(rig, monkeypatch):
    rig.publish({"description": "reviewed"}); current = rig.read()[0]
    original = rig.store._snapshot
    def drift(state):
        digest = original(state)
        rig.publish({"description": "changed during snapshot"})
        return digest
    monkeypatch.setattr(rig.store, "_snapshot", drift)
    with pytest.raises(StructuredHistoryError, match="canonical state changed"):
        rig.store.observe_current(current, expected_head_id="", operation_id="drift", read_current=lambda: rig.read()[0])
    assert rig.store.current_head(rig.entity) is None and rig.store.pending() == ()
    assert rig.read()[0] != current


def test_observation_retry_refuses_changed_state_reason_and_later_history(rig):
    rig.publish({"description": "initial"}); current = rig.read()[0]
    result = rig.store.observe_current(current, expected_head_id="", operation_id="stable", read_current=lambda: rig.read()[0], reason="approved")
    with pytest.raises(StructuredHistoryError, match="operation or history changed"):
        rig.store.observe_current(current, expected_head_id="", operation_id="stable", read_current=lambda: rig.read()[0], reason="different")
    rig.publish({"description": "later state"})
    with pytest.raises(StructuredHistoryError, match="operation or history changed"):
        rig.store.observe_current(rig.read()[0], expected_head_id="", operation_id="stable", read_current=lambda: rig.read()[0], reason="approved")
    assert rig.store.current_head(rig.entity) == result.version
    rig.publish({"description": "initial"})
    rig.save({"description": "next save"})
    with pytest.raises(StructuredHistoryError, match="operation or history changed"):
        rig.store.observe_current(rig.read()[0], expected_head_id="", operation_id="stable", read_current=lambda: rig.read()[0], reason="approved")


def test_construction_no_io_and_explicit_guard_required(tmp_path, monkeypatch):
    root = tmp_path / "never-created"
    scope = DomainScopeRef("b", 1, "p", root, root / "history", ("a",), "c", (("collections", 1),))
    called = []
    with monkeypatch.context() as patch:
        def forbidden(*args, **kwargs):
            raise AssertionError("Construction must not inspect the filesystem")
        patch.setattr(Path, "resolve", forbidden)
        patch.setattr(Path, "stat", forbidden)
        patch.setattr(Path, "open", forbidden)
        store = StructuredHistoryStore(scope, authority_guard=lambda scope: called.append(scope))
    assert not root.exists() and not called
    with pytest.raises(StructuredHistoryError, match="guard"):
        StructuredHistoryStore(scope, authority_guard=None)
    assert store.scope is scope


def test_guard_enters_once_for_nested_prepare_commit_and_refuses_before_io(rig):
    rig.config["valid"] = False
    with pytest.raises(StructuredHistoryError, match="Configuration"):
        rig.store.query(rig.entity)
    assert not rig.scope.zone_root.exists()
    rig.config["valid"] = True
    receipt, versions = rig.save({"description": "one", "unknown": {"future": None}})
    assert rig.config["calls"] == 1
    assert versions[0].transaction_id == receipt.transaction_id
    assert not rig.config["entered"]


def test_raw_payload_absence_baseline_reopen_and_immutable_receipt(rig):
    receipt, (version,) = rig.save({"description": "one", "unknown": {"generator": "exact\\nfuture"}})
    with pytest.raises(FrozenInstanceError):
        receipt.reason = "changed"
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    page = reopened.query(rig.entity)
    assert [v.origin for v in page.versions] == ["save", "baseline"]
    baseline = reopened.payload(page.versions[-1])
    assert not baseline.present and baseline.evidence[0].raw is None
    assert reopened.payload(version) == rig.read()[0]
    assert datetime.fromisoformat(version.created_at).utcoffset() == timedelta(0)
    assert reopened.version(rig.entity, version.version_id).created_at == version.created_at
    assert reopened.receipt(receipt.transaction_id) == receipt
    assert reopened.reconcile(receipt.transaction_id, read_current=rig.read) == "completed"
    assert not reopened.pending()


def test_noop_does_not_duplicate_history(rig):
    rig.save({"description": "one"})
    before = rig.store.query(rig.entity)
    receipt, versions = rig.save({"description": "one"})
    assert receipt is None and not versions
    assert rig.store.query(rig.entity) == before
    assert rig.store.journal.prune() == {"operations_removed": 0, "snapshots_removed": 0}


def test_exact_old_version_restore_keeps_later_unrelated_data_and_restore_restoration(rig):
    _, (old,) = rig.save({"description": "old", "members": ["one"], "unknown": {"keep": True}})
    _, (new,) = rig.save({"description": "new", "members": ["one", "later"], "unknown": {"keep": True}})
    historical = json.loads(rig.store.payload(old).units[0].value_json)
    current = json.loads(rig.path.read_bytes())
    current["description"] = historical  # Canonical adapter owns this reviewed selection.
    _, (restored,) = rig.save(current, restored_from={rig.entity: old.version_id})
    assert json.loads(rig.path.read_bytes())["members"] == ["one", "later"]
    assert restored.parent_id == new.version_id and restored.restored_from == old.version_id
    rig.save({"description": "later still", "members": ["one", "later", "another"], "unknown": {"keep": True}})
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    selected = reopened.payload(reopened.version(rig.entity, restored.version_id))
    current = json.loads(rig.path.read_bytes())
    current["description"] = json.loads(selected.units[0].value_json)
    _, (again,) = rig.save(current, restored_from={rig.entity: restored.version_id})
    assert again.restored_from == restored.version_id
    assert json.loads(rig.path.read_bytes())["members"][-1] == "another"
    assert rig.store.version(rig.entity, new.version_id) == new


def test_delete_and_restore_absent_entity_preserves_explicit_missing_units(rig):
    _, (saved,) = rig.save({"description": None})
    _, (deleted,) = rig.save(None)
    assert not rig.store.payload(deleted).present
    assert rig.store.payload(saved).units[0].value_json == "null"
    assert rig.store.payload(saved).units[1].value_json is None
    rig.save({"description": None}, restored_from={rig.entity: saved.version_id})
    assert rig.path.exists()


def test_stale_unrecorded_gap_requires_explicit_admission_and_is_not_a_fictional_save(rig):
    rig.save({"description": "saved"})
    rig.publish({"description": "external"})
    with pytest.raises(StructuredHistoryError, match="gap"):
        rig.save({"description": "new"})
    assert json.loads(rig.path.read_bytes())["description"] == "external"
    rig.save({"description": "new"}, observed_gaps=True)
    page = rig.store.query(rig.entity)
    assert [v.origin for v in page.versions][:3] == ["save", "observed", "save"]
    assert json.loads(rig.store.payload(page.versions[1]).units[0].value_json) == "external"


@pytest.mark.parametrize("published,expected", [(False, "unchanged"), (True, "completed")])
def test_exact_interrupted_before_or_after_publication_reconciles_on_reopen(rig, published, expected):
    before = rig.read()[0]
    after = rig.state({"description": "approved"})
    receipt = rig.store.prepare((DomainChange(before, after),), operation_kind="interrupted")
    if published:
        rig.publish({"description": "approved"})
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    assert reopened.pending() == (receipt,)
    assert reopened.reconcile(receipt.transaction_id, read_current=rig.read) == expected
    assert reopened.reconcile(receipt.transaction_id, read_current=rig.read) == expected
    assert not reopened.pending()


def test_divergent_pending_holds_without_canonical_mutation_or_second_prepare(rig):
    receipt = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "approved"})),), operation_kind="save")
    rig.publish({"description": "foreign"})
    exact = rig.path.read_bytes()
    assert rig.store.reconcile(receipt.transaction_id, read_current=rig.read) == "held"
    with pytest.raises(StructuredHistoryError, match="pending"):
        rig.save({"description": "retry"}, observed_gaps=True)
    assert rig.path.read_bytes() == exact
    assert rig.store.pending() == (receipt,)


def test_verified_commit_failure_preserves_pending_and_recovery_retries_exactly(rig, monkeypatch):
    receipt = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "approved"})),), operation_kind="save")
    rig.publish({"description": "approved"})
    original = rig.store.journal._append
    def fail(event):
        if event.get("kind") == "committed":
            raise OSError("synthetic history disk failure")
        original(event)
    monkeypatch.setattr(rig.store.journal, "_append", fail)
    with pytest.raises(OSError, match="disk failure"):
        rig.store.commit(receipt, read_current=rig.read)
    assert rig.store.pending() == (receipt,)
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    assert reopened.reconcile(receipt.transaction_id, read_current=rig.read) == "completed"
    assert len(reopened.query(rig.entity).versions) == 2


def test_snapshot_failure_blocks_canonical_write_before_prepared_receipt(rig, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("synthetic snapshot unavailable")
    monkeypatch.setattr(rig.store.journal, "store_verified_snapshot", fail)
    with pytest.raises(OSError, match="snapshot unavailable"):
        rig.save({"description": "must not publish"})
    assert not rig.path.exists()
    assert not rig.store.pending()


def test_failed_prepare_append_does_not_publish_or_claim_completed_change(rig, monkeypatch):
    original = rig.store.journal._append
    def fail(event):
        if event.get("kind") == "prepared":
            raise OSError("synthetic intent unavailable")
        original(event)
    monkeypatch.setattr(rig.store.journal, "_append", fail)
    with pytest.raises(OSError, match="intent unavailable"):
        rig.save({"description": "must not publish"})
    assert not rig.path.exists()
    assert not rig.store.pending()
    assert [v.origin for v in rig.store.query(rig.entity).versions] == ["baseline"]


def test_commit_appended_then_delivery_failed_is_idempotent_on_reopen(rig, monkeypatch):
    receipt = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "approved"})),), operation_kind="save")
    rig.publish({"description": "approved"})
    original = rig.store.journal._append
    def fail(event):
        original(event)
        if event.get("kind") == "committed":
            raise OSError("synthetic delivery failure")
    monkeypatch.setattr(rig.store.journal, "_append", fail)
    with pytest.raises(OSError):
        rig.store.commit(receipt, read_current=rig.read)
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    assert reopened.reconcile(receipt.transaction_id, read_current=rig.read) == "completed"
    assert len(reopened.query(rig.entity).versions) == 2


def test_commit_refuses_mismatched_readback_scope_or_forged_receipt(rig):
    after = rig.state({"description": "approved"})
    receipt = rig.store.prepare((DomainChange(rig.read()[0], after),), operation_kind="save")
    with pytest.raises(StructuredHistoryError, match="read-back"):
        rig.store.commit(receipt, read_current=rig.read)
    with pytest.raises(StructuredHistoryError, match="exact prepared selection"):
        rig.store.commit(receipt, read_current=lambda: ())
    with pytest.raises(StructuredHistoryError, match="receipt"):
        rig.store.commit(replace(receipt, reason="forged"), read_current=lambda: (after,))
    wrong = replace(after, entity=replace(after.entity, incarnation="replacement"))
    with pytest.raises(StructuredHistoryError, match="exact prepared selection"):
        rig.store.commit(receipt, read_current=lambda: (wrong,))
    assert rig.store.pending() == (receipt,)


def test_scope_and_current_configuration_guards_hold_prepared_write(rig):
    receipt = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "new"})),), operation_kind="save")
    rig.config["valid"] = False
    with pytest.raises(StructuredHistoryError, match="Configuration"):
        rig.store.commit(receipt, read_current=rig.read)
    changed = replace(rig.scope, configuration_fingerprint="changed")
    @contextmanager
    def guard(_scope):
        yield
    new = StructuredHistoryStore(changed, authority_guard=guard)
    assert changed.key == rig.scope.key
    with pytest.raises(StructuredHistoryError, match="admission"):
        new.reconcile(receipt.transaction_id, read_current=rig.read)


def test_capability_changes_preserve_read_history_but_refuse_disabled_domain_writes(rig):
    _, (old,) = rig.save({"description": "recorded"})
    changed = replace(rig.scope, configuration_fingerprint="new", writable_domains=("allowed_details",))
    @contextmanager
    def guard(_scope):
        yield
    new = StructuredHistoryStore(changed, authority_guard=guard)
    assert changed.key == rig.scope.key and new.refresh_index()
    assert new.version(rig.entity, old.version_id) == old
    assert new.payload(old) == rig.read()[0]
    with pytest.raises(StructuredHistoryError, match="read-only"):
        new.prepare((DomainChange(rig.read()[0], rig.state({"description": "not admitted"})),), operation_kind="save")
    policy_entity = DomainEntityRef("allowed_details", "allowed_details:tags", "policy", "tag.policy", "one")
    before = rig.state(None, selected=policy_entity)
    after = rig.state({"description": "policy"}, selected=policy_entity)
    pending = new.prepare((DomainChange(before, after),), operation_kind="policy")
    new.commit(pending, read_current=lambda: (after,))
    assert new.version(rig.entity, old.version_id) == old
    restored = StructuredHistoryStore(replace(rig.scope, configuration_fingerprint="third"), authority_guard=guard)
    assert restored.version(rig.entity, old.version_id) == old


def test_operation_pages_are_bounded_pinned_and_reject_cross_selection_cursors(rig):
    for index in range(6):
        rig.save({"description": str(index)}, operation_id="chosen" if index % 2 == 0 else "other")
    first = rig.store.query(rig.entity, operation_id="chosen", limit=1)
    rig.save({"description": "added after first page"}, operation_id="chosen")
    second = rig.store.query(rig.entity, operation_id="chosen", limit=1, cursor=first.next_cursor)
    third = rig.store.query(rig.entity, operation_id="chosen", limit=1, cursor=second.next_cursor)
    assert first.versions[0].sequence > second.versions[0].sequence > third.versions[0].sequence
    assert third.next_cursor is None
    with pytest.raises(StructuredHistoryError, match="cursor"):
        rig.store.query(rig.entity, operation_id="other", cursor=first.next_cursor)
    with pytest.raises(StructuredHistoryError, match="bounded"):
        rig.store.query(rig.entity, limit=201)
    with pytest.raises(StructuredHistoryError, match="cursor"):
        rig.store.query(rig.entity, operation_id="chosen", cursor=replace(first.next_cursor, before_sequence="invalid"))


def test_incremental_index_replay_and_tampered_index_rebuild(rig):
    _, (version,) = rig.save({"description": "recorded"})
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    assert not reopened.refresh_index(max_events=1)
    assert not reopened.refresh_index(max_events=1)
    assert reopened.refresh_index(max_events=1)
    actual, pointer = reopened._versions[version.version_id]
    reopened._versions[version.version_id] = (replace(actual, operation_id="forged"), pointer)
    with pytest.raises(StructuredHistoryError, match="index"):
        reopened.query(rig.entity)
    assert reopened.refresh_index(rebuild=True)
    assert reopened.version(rig.entity, version.version_id) == version


@pytest.mark.parametrize("mutation", ["unknown_schema", "truncated_tail", "corrupt_payload"])
def test_unknown_or_corrupt_history_never_grants_restoration(rig, mutation):
    _, (version,) = rig.save({"description": "recorded"})
    if mutation == "unknown_schema":
        rig.store.journal._append({"structured_schema": 99, "scope": rig.scope.key, "sequence": 4, "kind": "prepared"})
    elif mutation == "truncated_tail":
        with rig.store.journal.path.open("ab") as stream:
            stream.write(b'{"unfinished":')
    else:
        (rig.store.journal.snapshot_root / (version.payload + ".json")).write_bytes(b"{}\n")
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    with pytest.raises(StructuredHistoryError):
        reopened.payload(version)


def test_missing_payload_wrong_entity_and_replaced_journal_hold(rig):
    _, (version,) = rig.save({"description": "recorded"})
    with pytest.raises(StructuredHistoryError, match="another exact entity"):
        rig.store.version(replace(rig.entity, key="other"), version.version_id)
    (rig.store.journal.snapshot_root / (version.payload + ".json")).unlink()
    with pytest.raises(StructuredHistoryError, match="payload"):
        rig.store.payload(version)
    rig.store.journal.path.write_bytes(b"")
    with pytest.raises(StructuredHistoryError, match="truncated"):
        rig.store.query(rig.entity)


def test_failed_intermediate_index_adoption_poisoned_until_explicit_rebuild(rig, monkeypatch):
    rig.save({"description": "recorded"})
    reopened = StructuredHistoryStore(rig.scope, authority_guard=rig.guard)
    original = reopened._index_event
    def fail(event, pointer):
        original(event, pointer)
        if event["kind"] == "prepared":
            raise ValueError("synthetic failure after partial index adoption")
    monkeypatch.setattr(reopened, "_index_event", fail)
    with pytest.raises(StructuredHistoryError, match="replay failed"):
        reopened.refresh_index()
    monkeypatch.setattr(reopened, "_index_event", original)
    with pytest.raises(StructuredHistoryError, match="explicit verified rebuild"):
        reopened.prepare((DomainChange(rig.read()[0], rig.state({"description": "must hold"})),), operation_kind="save")
    assert reopened.refresh_index(rebuild=True)
    assert reopened.payload(reopened.current_head(rig.entity)) == rig.read()[0]


def test_linked_canonical_stores_commit_as_one_exact_unit_and_hold_partial_state(rig):
    entity = DomainEntityRef("allowed_details", "allowed_details:tags", "policy", "tag.stable", "one")
    def state(value):
        return DomainState(entity, True, (DomainUnit("allowed_details", 1, json.dumps(value)),),
            (CanonicalEvidence("allowed_details:tags", value.encode()),
             CanonicalEvidence("allowed_details:relationships", ("relationship-" + value).encode())))
    before, after = state("before"), state("after")
    receipt = rig.store.prepare((DomainChange(before, after),), operation_kind="policy")
    partial = replace(after, evidence=(after.evidence[0], before.evidence[1]))
    assert rig.store.reconcile(receipt.transaction_id, read_current=lambda: (partial,)) == "held"
    assert rig.store.reconcile(receipt.transaction_id, read_current=lambda: (after,)) == "completed"
    assert rig.store.payload(rig.store.current_head(entity)) == after


def test_pending_on_one_authority_does_not_block_independent_domain(rig):
    first = rig.store.prepare((DomainChange(rig.read()[0], rig.state({"description": "pending"})),), operation_kind="collection")
    entity = DomainEntityRef("allowed_details", "allowed_details:tags", "policy", "tag.other", "one")
    before, after = rig.state(None, selected=entity), rig.state({"description": "independent"}, selected=entity)
    other = rig.store.prepare((DomainChange(before, after),), operation_kind="policy")
    rig.store.commit(other, read_current=lambda: (after,))
    assert rig.store.pending() == (first,)


def test_linked_member_half_completion_never_reports_global_success(rig):
    other = replace(rig.entity, key="second")
    before1, after1 = rig.read()[0], rig.state({"description": "approved"})
    before2, after2 = replace(before1, entity=other), replace(after1, entity=other)
    receipt = rig.store.prepare((DomainChange(before1, after1), DomainChange(before2, after2)), operation_kind="linked")
    assert rig.store.reconcile(receipt.transaction_id, read_current=lambda: (after1, before2)) == "held"
    assert rig.store.reconcile(receipt.transaction_id, read_current=lambda: (after1, after2)) == "completed"
    heads = tuple(rig.store.current_head(e) for e in (rig.entity, other))
    assert heads[0].sequence == heads[1].sequence
    assert {head.operation_id for head in heads} == {receipt.operation_id}


def test_invalid_scope_units_and_linked_evidence_refused_before_publication(rig):
    with pytest.raises(StructuredHistoryError):
        replace(rig.scope, history_root=rig.scope.zone_root.parent)
    with pytest.raises(StructuredHistoryError):
        DomainUnit("future", 2, "null")
    with pytest.raises(StructuredHistoryError):
        DomainUnit("bad", 1, "NaN")
    with pytest.raises(StructuredHistoryError):
        replace(rig.read()[0], units=())
    before, after = rig.read()[0], rig.state({"description": "first"})
    other = replace(rig.entity, key="another")
    with pytest.raises(StructuredHistoryError, match="disagree"):
        rig.store.prepare((DomainChange(before, after), DomainChange(replace(before, entity=other),
            rig.state({"description": "different bytes"}, selected=other))), operation_kind="bad")
    assert not rig.store.journal.path.exists()


def test_payload_and_selection_bounds_hold_before_any_history_publication(rig, monkeypatch):
    import core.structured_history as module
    monkeypatch.setattr(module, "MAX_STATE_BYTES", 64)
    with pytest.raises(StructuredHistoryError, match="bound"):
        DomainUnit("large", 1, json.dumps("x" * 65))
    monkeypatch.setattr(module, "MAX_CHANGES", 1)
    before, after = rig.read()[0], rig.state({"description": "one"})
    with pytest.raises(StructuredHistoryError, match="bounded exact"):
        rig.store.prepare((DomainChange(before, after), DomainChange(before, after)), operation_kind="oversized")
    assert not rig.store.journal.path.exists()


def test_collection_capacity_budgets_remain_bounded_and_transaction_gate_precedes_intent(rig, monkeypatch):
    import core.structured_history as module
    assert (module.MAX_STATE_BYTES, module.MAX_SNAPSHOT_BYTES, module.MAX_TRANSACTION_BYTES) == (
        64 * 1024 * 1024, 96 * 1024 * 1024, 64 * 1024 * 1024)
    assert module.MAX_UNITS == 1000 and module.MAX_EVENT_BYTES == 128 * 1024
    before, after = rig.read()[0], rig.state({"description": "bounded canonical bytes"})
    monkeypatch.setattr(module, "MAX_TRANSACTION_BYTES", len(after.evidence[0].raw) - 1)
    with pytest.raises(StructuredHistoryError, match="transaction bound"):
        rig.store.prepare((DomainChange(before, after),), operation_kind="oversized")
    assert not rig.store.journal.path.exists()


def test_real_redirected_storage_is_refused_without_touching_target(rig, tmp_path):
    target = tmp_path / "other"
    target.mkdir()
    rig.scope.zone_root.mkdir()
    try:
        rig.scope.history_root.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("This Windows account cannot create a synthetic symlink")
    with pytest.raises(RuntimeError):
        rig.store.query(rig.entity)
    assert list(target.iterdir()) == []
