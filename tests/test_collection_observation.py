"""Explicit Collection current-state review; no canonical or image mutation."""
from dataclasses import replace
import json

import pytest

from core.collection_history import CollectionHistoryAdapter
from core.concept_groups import ConceptGroupError, ConceptGroupStore, _bytes
from core.structured_history import DomainChange, StructuredHistoryError, StructuredHistoryStore
from test_collection_history import rig, member


def native_evidence(store):
    return {str(path.relative_to(store.path.parent)): path.read_bytes()
        for path in (store.path.parent / "concept-group-recovery").rglob("*") if path.is_file()}


def test_initial_observation_writes_only_history_and_never_inspects_images(rig, monkeypatch):
    native = ConceptGroupStore(rig.path)
    group = native.create("Before capture", "saved", expected_revision=native.snapshot()[1])
    group = native.add_members(group["id"], [member("does-not-exist.png")], expected_revision=native.snapshot()[1])
    raw = rig.path.read_bytes(); stamp = rig.path.stat().st_mtime_ns; receipts = native_evidence(native)
    def forbidden(*args, **kwargs): pytest.fail("Observation cannot write canonical data or inspect images")
    monkeypatch.setattr(rig.store, "_change", forbidden)
    monkeypatch.setattr(rig.store, "_commit", forbidden)
    monkeypatch.setattr("core.concept_groups.capture_members", forbidden)
    monkeypatch.setattr("core.concept_groups.resolve_members", forbidden)
    monkeypatch.setattr(rig.adapter, "_proof", forbidden)
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    assert plan.mode == "initial_baseline" and plan.can_confirm
    assert plan.expected_head_id == plan.expected_head_payload == ""
    assert any(row.kind == "member" and row.key == ("synthetic", "does-not-exist.png") for row in plan.rows)
    result = rig.adapter.confirm_observation(rig.store, plan)
    assert result.outcome == "recorded_baseline" and result.version.origin == "baseline"
    assert rig.path.read_bytes() == raw and rig.path.stat().st_mtime_ns == stamp
    assert native_evidence(native) == receipts and not rig.store.pending.exists() and not rig.history.pending()
    assert rig.adapter.confirm_observation(rig.store, plan).outcome == "already_recorded"


def test_explicit_gap_then_separate_normal_save_preserves_saved_state_and_unsaved_draft(rig):
    group = rig.create(); original = rig.version(group)
    off = ConceptGroupStore(rig.path)
    off.edit(group["id"], "Changed while Off", "current saved", expected_revision=off.snapshot()[1])
    off.add_members(group["id"], [member()], expected_revision=off.snapshot()[1])
    draft = {"name": "Unsaved draft name", "description": "Unsaved draft description"}
    with pytest.raises(StructuredHistoryError, match="Unrecorded current-state gap"):
        rig.store.edit(group["id"], draft["name"], draft["description"], expected_revision=rig.store.snapshot()[1])
    raw = rig.path.read_bytes(); stamp = rig.path.stat().st_mtime_ns; receipts = native_evidence(rig.store)
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    assert plan.mode == "gap" and plan.expected_head_id == original.version_id
    description = next(row for row in plan.rows if row.key == "description")
    assert json.loads(description.current_json) == "original description"
    assert json.loads(description.proposed_json) == "current saved"
    result = rig.adapter.confirm_observation(rig.store, plan)
    assert result.outcome == "recorded_observation" and result.version.parent_id == original.version_id
    assert rig.path.read_bytes() == raw and rig.path.stat().st_mtime_ns == stamp and native_evidence(rig.store) == receipts
    assert draft == {"name": "Unsaved draft name", "description": "Unsaved draft description"}
    saved = rig.store.edit(group["id"], **draft, expected_revision=rig.store.snapshot()[1])
    assert saved["name"] == draft["name"] and saved["members"] == [member()]
    assert rig.version(group).origin == "save" and rig.version(group).parent_id == result.version.version_id


def test_unchanged_target_does_not_record_other_collection_changes(rig):
    group = rig.create(); head = rig.version(group)
    second = rig.create("Other")
    off = ConceptGroupStore(rig.path)
    off.edit(second["id"], "Other changed", "not target", expected_revision=off.snapshot()[1])
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    assert plan.mode == "unchanged" and plan.rows == ()
    journal = rig.history.journal.path.read_bytes(); raw = rig.path.read_bytes()
    result = rig.adapter.confirm_observation(rig.store, plan)
    assert result.outcome == "already_current" and result.version == head
    assert rig.history.journal.path.read_bytes() == journal and rig.path.read_bytes() == raw


def test_observation_exact_plan_revision_head_admission_and_identity_holds(rig):
    group = rig.create()
    off = ConceptGroupStore(rig.path)
    off.edit(group["id"], "Off", "gap", expected_revision=off.snapshot()[1])
    first = rig.adapter.plan_observation(rig.store, group["id"])
    second = rig.adapter.plan_observation(rig.store, group["id"])
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="review changed"):
        rig.adapter.confirm_observation(rig.store, replace(first, expected_revision="invented"))
    rig.config["valid"] = False
    with pytest.raises(StructuredHistoryError, match="Configuration changed"):
        rig.adapter.confirm_observation(rig.store, first)
    rig.config["valid"] = True
    result = rig.adapter.confirm_observation(rig.store, first)
    with pytest.raises(StructuredHistoryError, match="head changed"):
        rig.adapter.confirm_observation(rig.store, second)
    store, adapter = rig.reopen()
    assert adapter.confirm_observation(store, first).version == result.version
    assert rig.path.read_bytes() == raw
    pending = adapter.plan_observation(store, group["id"])
    off.edit(group["id"], "Changed after preview", "another gap", expected_revision=off.snapshot()[1])
    with pytest.raises(ConceptGroupError, match="changed after observation"):
        adapter.confirm_observation(store, pending)
    doc = json.loads(rig.path.read_bytes()); doc["groups"][group["id"]]["created_at"] = "replacement creation"
    rig.path.write_bytes(_bytes(doc))
    with pytest.raises(ConceptGroupError, match="incarnation"):
        adapter.plan_observation(store, group["id"])
    with pytest.raises(ConceptGroupError, match="exact authority path"):
        adapter.plan_observation(ConceptGroupStore(rig.path.with_name("other.json")), group["id"])
    with pytest.raises(ConceptGroupError, match="absent Collection"):
        adapter.plan_observation(store, "concept." + "0" * 32)


@pytest.mark.parametrize("pending_kind", ["native", "structured"])
def test_observation_refuses_pending_work_in_preview_and_confirmation(rig, pending_kind):
    group = rig.create(); plan = rig.adapter.plan_observation(rig.store, group["id"])
    if pending_kind == "native": rig.store.pending.write_bytes(b"synthetic native pending")
    else:
        before = rig.adapter.state(rig.path.read_bytes(), group["id"])
        document = json.loads(rig.path.read_bytes()); document["groups"][group["id"]]["description"] = "intended after"
        after = rig.adapter.state(_bytes(document), group["id"])
        rig.history.prepare((DomainChange(before, after),), operation_kind="pending")
    journal = rig.history.journal.path.read_bytes(); raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="Recover"):
        rig.adapter.plan_observation(rig.store, group["id"])
    with pytest.raises(ConceptGroupError, match="Recover"):
        rig.adapter.confirm_observation(rig.store, plan)
    assert rig.history.journal.path.read_bytes() == journal and rig.path.read_bytes() == raw


def test_readonly_observation_is_held_and_unknown_metadata_remains_exact(rig):
    group = rig.create()
    off = ConceptGroupStore(rig.path)
    doc = off.snapshot()[0]; doc["groups"][group["id"]]["future_extension"] = {"nested": ["exact", 2]}
    rig.path.write_bytes(_bytes(doc))
    readonly = StructuredHistoryStore(replace(rig.history.scope, writable_domains=()), authority_guard=rig.history.authority_guard)
    adapter = CollectionHistoryAdapter(readonly, authority_path=rig.path)
    plan = adapter.plan_observation(rig.store, group["id"])
    assert not plan.can_confirm and "read-only" in " ".join(plan.held_reasons)
    with pytest.raises(ConceptGroupError, match="read-only"):
        adapter.confirm_observation(rig.store, plan)
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    row = next(row for row in plan.rows if row.key == "other")
    assert json.loads(row.proposed_json)["future_extension"] == {"nested": ["exact", 2]}
    raw = rig.path.read_bytes()
    result = rig.adapter.confirm_observation(rig.store, plan)
    assert rig.adapter._group(rig.history.payload(result.version))["future_extension"] == {"nested": ["exact", 2]}
    assert rig.path.read_bytes() == raw


def test_observation_member_difference_pages_are_bounded(rig):
    group = rig.create()
    off = ConceptGroupStore(rig.path)
    off.add_members(group["id"], [member(f"{i:04}.png") for i in range(1101)], expected_revision=off.snapshot()[1])
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    assert len([row for row in plan.rows if row.kind == "member"]) == 1101
    first = plan.page(limit=100)
    assert len(first.rows) == 100 and first.next_offset == 100
    assert plan.page(offset=first.next_offset).rows == plan.rows[100:200]
    with pytest.raises(ConceptGroupError, match="bounded"):
        plan.page(limit=201)


def test_uncertain_observation_append_retries_same_exact_plan_after_restart(rig, monkeypatch):
    group = rig.create()
    off = ConceptGroupStore(rig.path)
    off.edit(group["id"], "Unrecorded", "current state", expected_revision=off.snapshot()[1])
    plan = rig.adapter.plan_observation(rig.store, group["id"])
    raw = rig.path.read_bytes(); stamp = rig.path.stat().st_mtime_ns; receipts = native_evidence(rig.store)
    append = rig.history.journal._append
    def delivery_failure(event):
        append(event)
        raise OSError("synthetic observation result delivery failed")
    monkeypatch.setattr(rig.history.journal, "_append", delivery_failure)
    with pytest.raises(OSError, match="result delivery"):
        rig.adapter.confirm_observation(rig.store, plan)
    store, adapter = rig.reopen()
    result = adapter.confirm_observation(store, plan)
    assert result.outcome == "already_recorded" and result.version.origin == "observed"
    assert len(adapter.history.query(plan.entity, operation_id=plan.operation_id).versions) == 1
    assert rig.path.read_bytes() == raw and rig.path.stat().st_mtime_ns == stamp
    assert native_evidence(store) == receipts and not store.pending.exists() and not adapter.history.pending()
