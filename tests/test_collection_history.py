"""Synthetic exact Collection decisions; no live profile or image inspection."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from core.collection_history import AUTHORITY, CollectionHistoryAdapter
from core.concept_groups import ConceptGroupError, ConceptGroupStore, _bytes, _hash, MAX_BYTES
from core.structured_history import DomainScopeRef, StructuredHistoryError, StructuredHistoryStore


def member(name="one.png", fingerprint="a" * 64):
    return {"library_id": "synthetic", "relative_path": name, "image_sha256": fingerprint}


@pytest.fixture
def rig(tmp_path):
    scope = DomainScopeRef("binding", 1, "profile", tmp_path / "private", tmp_path / "private" / "history",
        (AUTHORITY,), "admission", (("collections", 1),), ("collections",))
    config = {"valid": True, "entered": False}
    @contextmanager
    def guard(_scope):
        assert not config["entered"], "settings guard is nonreentrant"
        if not config["valid"]: raise StructuredHistoryError("Configuration changed")
        config["entered"] = True
        try: yield
        finally: config["entered"] = False
    path = tmp_path / "profile" / "concept_groups.json"
    def reopen():
        history = StructuredHistoryStore(scope, authority_guard=guard)
        adapter = CollectionHistoryAdapter(history, authority_path=path)
        return ConceptGroupStore(path, history_factory=lambda: adapter), adapter
    store, adapter = reopen()
    def create(name="First"):
        return store.create(name, "original description", expected_revision=store.snapshot()[1])
    def version(group):
        return adapter.history.current_head(adapter.entity(group["id"]))
    proofs = []
    @contextmanager
    def proof(rows):
        assert config["entered"]
        proofs.append(deepcopy(rows))
        yield
    return SimpleNamespace(store=store, adapter=adapter, history=adapter.history, config=config,
        path=path, create=create, version=version, reopen=reopen, proof=proof, proofs=proofs)


def test_off_retains_native_receipt_and_does_not_invent_enrollment(tmp_path):
    path = tmp_path / "concept_groups.json"
    store = ConceptGroupStore(path)
    group = store.create("Off", expected_revision=store.snapshot()[1])
    assert group["id"].startswith("concept.")
    receipts = list((tmp_path / "concept-group-recovery").glob("*/receipt.json"))
    assert len(receipts) == 1 and json.loads(receipts[0].read_bytes())["schema_version"] == 1
    assert not list(tmp_path.rglob("versions.jsonl"))


def test_application_factory_cannot_silently_bypass_off_admission(tmp_path):
    store = ConceptGroupStore(tmp_path / "concept_groups.json", history_factory=lambda: None)
    with pytest.raises(ConceptGroupError, match="saved-settings admission"):
        store.create("Unsafe Off", expected_revision=store.snapshot()[1])
    with pytest.raises(ConceptGroupError, match="saved-settings admission"):
        store.recover()
    assert not store.path.exists() and not store.pending.exists()


def test_capture_create_edit_reopen_native_link_and_no_image_io(rig):
    group = rig.create(); original = rig.version(group)
    group = rig.store.edit(group["id"], "Renamed", "Changed", expected_revision=rig.store.snapshot()[1])
    store, adapter = rig.reopen()
    page = adapter.page(group["id"])
    assert len(page.versions) == 3  # initial absent baseline, create, edit
    assert original in page.versions
    assert adapter._group(adapter.history.payload(page.versions[0]))["name"] == "Renamed"
    assert not store.pending.exists() and adapter.history.pending() == ()
    receipt = next((rig.path.parent / "concept-group-recovery").glob("*/receipt.json"))
    assert json.loads(receipt.read_bytes())["schema_version"] == 2
    assert not rig.proofs


def test_selected_older_description_preserves_later_name_other_group_unknowns_and_lineage(rig):
    group = rig.create(); old = rig.version(group)
    frozen = deepcopy(group)
    group = rig.store.edit(group["id"], "Later name", "later description", expected_revision=rig.store.snapshot()[1])
    second = rig.create("Other")
    before_other = deepcopy(second)
    plan = rig.adapter.plan_restore(rig.store, old, fields=("description",))
    assert not plan.can_apply and plan.rows[0].conflict
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="explicitly accept"):
        rig.adapter.apply_restore(rig.store, plan)
    assert rig.path.read_bytes() == raw
    plan = rig.adapter.plan_restore(rig.store, old, fields=("description",), overwrite=True)
    result = rig.adapter.apply_restore(rig.store, plan)
    assert result["name"] == "Later name" and result["description"] == frozen["description"]
    assert rig.store.snapshot()[0]["groups"][second["id"]] == before_other
    restored = rig.version(group)
    assert restored.restored_from == old.version_id and restored.origin == "restore"
    assert frozen["name"] == "First"


def test_exact_membership_selection_keeps_later_unrelated_members_and_proves_both_sides(rig):
    group = rig.create()
    selected = {**member(), "future": {"keep": True}}
    group = rig.store.add_members(group["id"], [selected], expected_revision=rig.store.snapshot()[1])
    old = rig.version(group)
    rig.store.remove_members(group["id"], [selected], expected_revision=rig.store.snapshot()[1])
    rig.store.add_members(group["id"], [{**selected, "future": {"keep": "newer"}}], expected_revision=rig.store.snapshot()[1])
    rig.store.remove_members(group["id"], [selected], expected_revision=rig.store.snapshot()[1])
    group = rig.store.add_members(group["id"], [member("later.png")], expected_revision=rig.store.snapshot()[1])
    plan = rig.adapter.plan_restore(rig.store, old, member_keys=(("synthetic", "one.png"),),
        overwrite=True, proof=rig.proof)
    result = rig.adapter.apply_restore(rig.store, plan, proof=rig.proof)
    assert {row["relative_path"] for row in result["members"]} == {"one.png", "later.png"}
    assert next(row for row in result["members"] if row["relative_path"] == "one.png")["future"] == {"keep": "newer"}
    assert not result["ignored_members"] and len(rig.proofs) == 2
    assert all({row["relative_path"] for row in rows} == {"one.png"} for rows in rig.proofs)
    assert len(rig.adapter.history.payload(rig.version(group)).units) == 6


def test_absent_member_decision_requires_exact_current_witness_and_never_becomes_ignored(rig):
    group = rig.create(); old = rig.version(group)
    group = rig.store.add_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1])
    page = rig.adapter.member_page(old, canonical=rig.store)
    assert page.total == 1 and page.rows[0].conflict
    assert json.loads(page.rows[0].proposed_json)["status"] == "absent"
    assert json.loads(page.rows[0].current_json)["row"] == member()
    with pytest.raises(ConceptGroupError, match="proof is required"):
        rig.adapter.plan_restore(rig.store, old, member_keys=(("synthetic", "one.png"),), overwrite=True)
    plan = rig.adapter.plan_restore(rig.store, old, member_keys=(("synthetic", "one.png"),),
        overwrite=True, proof=rig.proof)
    result = rig.adapter.apply_restore(rig.store, plan, proof=rig.proof)
    assert result["members"] == [] and result.get("ignored_members", []) == []
    assert rig.proofs[-1][0]["image_sha256"] == member()["image_sha256"]
    with pytest.raises(ConceptGroupError, match="no exact"):
        rig.adapter.plan_restore(rig.store, old, member_keys=(("synthetic", "invented.png"),), proof=rig.proof)


def test_stale_mutated_and_configuration_changed_plans_preserve_canonical(rig):
    group = rig.create(); old = rig.version(group)
    group = rig.store.edit(group["id"], "new", "new", expected_revision=rig.store.snapshot()[1])
    plan = rig.adapter.plan_restore(rig.store, old, fields=("description",), overwrite=True)
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="preview changed"):
        rig.adapter.apply_restore(rig.store, replace(plan, proposed_json="{}"))
    rig.config["valid"] = False
    with pytest.raises(StructuredHistoryError, match="Configuration changed"):
        rig.adapter.apply_restore(rig.store, plan)
    assert rig.path.read_bytes() == raw
    rig.config["valid"] = True
    rig.create("Later")
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="changed"):
        rig.adapter.apply_restore(rig.store, plan)
    assert rig.path.read_bytes() == raw


def test_historical_name_conflict_is_visible_in_preview_before_apply(rig):
    group = rig.create(); historical = rig.version(group)
    rig.store.edit(group["id"], "Renamed", "new", expected_revision=rig.store.snapshot()[1])
    rig.create("First")
    plan = rig.adapter.plan_restore(rig.store, historical, fields=("name",), overwrite=True)
    assert not plan.can_apply and "already exists" in " ".join(plan.held_reasons)


def test_retained_readonly_history_browses_but_preview_holds_restore(rig):
    group = rig.create(); old = rig.version(group)
    rig.store.edit(group["id"], "new", "new", expected_revision=rig.store.snapshot()[1])
    history = StructuredHistoryStore(replace(rig.history.scope, writable_domains=()), authority_guard=rig.history.authority_guard)
    adapter = CollectionHistoryAdapter(history, authority_path=rig.path)
    assert old in adapter.page(group["id"]).versions
    plan = adapter.plan_restore(rig.store, old, fields=("description",), overwrite=True)
    assert not plan.can_apply and "read-only" in " ".join(plan.held_reasons)
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="read-only"):
        adapter.apply_restore(rig.store, plan)
    assert rig.path.read_bytes() == raw


def test_reenabled_capture_holds_unrecorded_changes_without_inventing_saved_history(rig):
    group = rig.create(); head = rig.version(group)
    off = ConceptGroupStore(rig.path)
    off.edit(group["id"], "Changed while Off", "unknown interval", expected_revision=off.snapshot()[1])
    raw = rig.path.read_bytes()
    with pytest.raises(StructuredHistoryError, match="Unrecorded current-state gap"):
        rig.store.edit(group["id"], "New enrolled save", "no silent adoption", expected_revision=rig.store.snapshot()[1])
    assert rig.path.read_bytes() == raw and rig.version(group) == head and not rig.history.pending()


@pytest.mark.parametrize("stage", ["native_receipt", "before_publish", "after_publish", "after_history", "cleanup"])
def test_two_journal_faults_restart_to_exact_before_or_after(rig, monkeypatch, stage):
    group = rig.create(); revision = rig.store.snapshot()[1]; before = rig.path.read_bytes()
    real_write = rig.store._write_bytes
    def write(path, raw):
        if stage == "native_receipt" and path == rig.store.pending:
            raise OSError("synthetic before native receipt")
        if path == rig.path and stage in {"before_publish", "after_publish"}:
            if stage == "after_publish": real_write(path, raw)
            raise OSError("synthetic publication fault")
        if stage == "cleanup" and path.name == "result.json":
            raise OSError("synthetic native cleanup fault")
        real_write(path, raw)
    monkeypatch.setattr(rig.store, "_write_bytes", write)
    if stage == "after_history":
        real_resolve = rig.adapter.resolve_native
        def fail(*args):
            real_resolve(*args)
            raise OSError("synthetic history delivery fault")
        monkeypatch.setattr(rig.adapter, "resolve_native", fail)
    with pytest.raises(OSError, match="synthetic"):
        rig.store.edit(group["id"], "After", "after", expected_revision=revision)
    store, adapter = rig.reopen()
    expected = "unchanged" if stage in {"native_receipt", "before_publish"} else "committed"
    assert store.recover() == expected
    assert adapter.history.pending() == () and not store.pending.exists()
    if expected == "unchanged": assert rig.path.read_bytes() == before
    else: assert store.snapshot()[0]["groups"][group["id"]]["name"] == "After"


def test_third_state_and_wrong_binding_never_clear_linked_pending(rig, monkeypatch):
    group = rig.create(); real_write = rig.store._write_bytes
    def fail(path, raw):
        if path == rig.path: raise OSError("synthetic")
        real_write(path, raw)
    monkeypatch.setattr(rig.store, "_write_bytes", fail)
    with pytest.raises(OSError):
        rig.store.edit(group["id"], "After", "after", expected_revision=rig.store.snapshot()[1])
    old = rig.path.read_bytes()
    foreign = json.loads(old); foreign["groups"][group["id"]]["description"] = "third state"
    rig.path.write_bytes(_bytes(foreign)); raw = rig.path.read_bytes()
    store, adapter = rig.reopen()
    with pytest.raises(ConceptGroupError, match="both recovery"):
        store.recover()
    assert rig.path.read_bytes() == raw and store.pending.exists() and adapter.history.pending()
    rig.path.write_bytes(old)
    with pytest.raises(ConceptGroupError, match="invalid"):
        ConceptGroupStore(rig.path).recover()  # Old/Off reader cannot clear v2 receipt.
    assert store.pending.exists()
    native = json.loads(store.pending.read_bytes())
    native["history_scope"] = "wrong-binding"
    raw = _bytes(native)
    store.pending.write_bytes(raw)
    (rig.path.parent / "concept-group-recovery" / native["operation_id"] / "receipt.json").write_bytes(raw)
    with pytest.raises(ConceptGroupError, match="another exact binding"):
        store.recover()
    assert store.pending.exists() and adapter.history.pending()


def test_exact_path_uuid_creation_evidence_and_absent_group_hold(rig):
    group = rig.create()
    with pytest.raises(ConceptGroupError, match="exact authority path"):
        ConceptGroupStore(rig.path.with_name("other.json"), history_factory=lambda: rig.adapter).create("No", expected_revision=_hash(None))
    baseline = rig.adapter.page(group["id"]).versions[-1]
    with pytest.raises(ConceptGroupError, match="absent Collection is unsupported"):
        rig.adapter.plan_restore(rig.store, baseline, fields=("name",), overwrite=True)
    doc = json.loads(rig.path.read_bytes()); doc["groups"][group["id"]]["created_at"] = "contradictory"
    rig.path.write_bytes(_bytes(doc)); raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="incarnation"):
        rig.store.edit(group["id"], "No", "No", expected_revision=rig.store.snapshot()[1])
    assert rig.path.read_bytes() == raw


def test_replaced_image_requires_proof_and_holds_instead_of_fabricating_identity(rig):
    group = rig.create()
    group = rig.store.add_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1]); old = rig.version(group)
    rig.store.remove_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1])
    rig.store.add_members(group["id"], [member(fingerprint="b" * 64)], expected_revision=rig.store.snapshot()[1])
    plan = rig.adapter.plan_restore(rig.store, old, member_keys=(("synthetic", "one.png"),), overwrite=True, proof=rig.proof)
    assert not plan.can_apply and "image bytes changed" in " ".join(plan.held_reasons)
    assert {row["image_sha256"] for row in rig.proofs[-1]} == {"a" * 64, "b" * 64}
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="image bytes changed"):
        rig.adapter.apply_restore(rig.store, plan, proof=rig.proof)
    assert rig.path.read_bytes() == raw


def test_large_membership_uses_bounded_selectors_not_per_member_units(rig):
    group = rig.create()
    group = rig.store.add_members(group["id"], [member(f"{i:04}.png") for i in range(1101)], expected_revision=rig.store.snapshot()[1])
    version = rig.version(group)
    assert len(rig.history.payload(version).units) == 6
    page = rig.adapter.member_page(version, offset=1000, limit=100)
    assert len(page.rows) == 100 and page.total == 1101 and page.next_offset == 1100
    assert len(rig.adapter.member_page(version, offset=page.next_offset).rows) == 1
    with pytest.raises(ConceptGroupError, match="bounded"):
        rig.adapter.member_page(version, limit=201)
    with pytest.raises(ConceptGroupError, match="5,000"):
        rig.adapter.plan_restore(rig.store, version, member_keys=tuple(("synthetic", str(i)) for i in range(5001)))


def test_near_native_16mib_document_enrolled_roundtrip_and_selective_restore(rig):
    # Forward-compatible opaque evidence makes an existing supported document large.
    # Seed before enrollment, then exercise real captured save/readback and selected restore.
    plain = ConceptGroupStore(rig.path)
    group = plain.create("Large", "original", expected_revision=plain.snapshot()[1])
    doc = plain.snapshot()[0]
    doc["groups"][group["id"]]["future_extension"] = "z" * (MAX_BYTES - 4096)
    raw = _bytes(doc); assert MAX_BYTES - 4096 < len(raw) < MAX_BYTES
    rig.path.write_bytes(raw)
    group = rig.store.edit(group["id"], "Large", "first enrolled", expected_revision=rig.store.snapshot()[1])
    first = rig.version(group)
    group = rig.store.edit(group["id"], "Later name", "later", expected_revision=rig.store.snapshot()[1])
    store, adapter = rig.reopen()
    plan = adapter.plan_restore(store, first, fields=("description",), overwrite=True)
    result = adapter.apply_restore(store, plan)
    assert result["name"] == "Later name" and result["description"] == "first enrolled"
    assert result["future_extension"] == doc["groups"][group["id"]]["future_extension"]
    assert len(adapter.page(group["id"]).versions) == 4 and not adapter.history.pending()
    assert len(rig.path.read_bytes()) < MAX_BYTES


def rule_preview(group, rules, rows):
    from core.collection_rules import RulePreview
    from core.concept_groups import PreparedCollectionRules, _rule_capture_fingerprint, group_fingerprint
    preview = RulePreview(rules, (), (), ("synthetic-current",), ("memory",))
    rows = tuple(rows)
    return PreparedCollectionRules(group["id"], group_fingerprint(group), preview, rows,
        _rule_capture_fingerprint(preview, rows))


@pytest.fixture
def rules(monkeypatch):
    # Exact image proof is injected; this fixture controls only cached rule freshness.
    from core.collection_rules import normalize_collection_rules
    monkeypatch.setattr("core.collection_rules.rule_preview_is_current", lambda preview, dataset: dataset["current"])
    return normalize_collection_rules({"schema_version": 1, "library_ids": ["synthetic"], "match_mode": "all",
        "include_tags": ["blue"], "exclude_tags": [], "include_words": [], "exclude_words": []})


def test_rule_restore_recalculates_current_companions_and_rechecks_freshness(rig, rules):
    dataset = {"current": True}
    group = rig.create()
    group = rig.store.apply_rule_update(rule_preview(group, rules, [member()]), dataset, expected_revision=rig.store.snapshot()[1])
    historical = rig.version(group)
    group = rig.store.disable_rules(group["id"], expected_revision=rig.store.snapshot()[1])
    prepared = rule_preview(group, rules, [member("new-match.png")])
    plan = rig.adapter.plan_restore(rig.store, historical, fields=("rules",), overwrite=True,
        prepared_rules=prepared, dataset=dataset, proof=rig.proof)
    assert plan.can_apply and len(plan.companions) == 1
    assert plan.companion_page(limit=1).rows[0].key == ("synthetic", "new-match.png")
    assert {row["relative_path"] for row in rig.proofs[-1]} == {"new-match.png"}
    raw = rig.path.read_bytes(); dataset["current"] = False
    with pytest.raises(ConceptGroupError, match="evidence changed"):
        rig.adapter.apply_restore(rig.store, plan, prepared_rules=prepared, dataset=dataset, proof=rig.proof)
    assert rig.path.read_bytes() == raw
    dataset["current"] = True
    result = rig.adapter.apply_restore(rig.store, plan, prepared_rules=prepared, dataset=dataset, proof=rig.proof)
    by_name = {row["relative_path"]: row for row in result["members"]}
    assert by_name["one.png"].get("membership_source", "manual") == "manual"
    assert by_name["new-match.png"]["membership_source"] == "automatic"


def test_disabling_historical_rules_reviews_automatic_to_manual_companions(rig, rules):
    dataset = {"current": True}
    group = rig.create(); historical = rig.version(group)
    group = rig.store.apply_rule_update(rule_preview(group, rules, [member()]), dataset, expected_revision=rig.store.snapshot()[1])
    plan = rig.adapter.plan_restore(rig.store, historical, fields=("rules",), overwrite=True, proof=rig.proof)
    assert plan.can_apply and plan.companions[0].key == ("synthetic", "one.png")
    assert json.loads(plan.companions[0].current_json)["row"]["membership_source"] == "automatic"
    result = rig.adapter.apply_restore(rig.store, plan, proof=rig.proof)
    assert "rules" not in result and "membership_source" not in result["members"][0]


def test_automatic_historical_membership_is_held_without_compatible_proof_and_manual_restore_stays_separate(rig, rules):
    dataset = {"current": True}
    group = rig.create()
    group = rig.store.apply_rule_update(rule_preview(group, rules, [member()]), dataset, expected_revision=rig.store.snapshot()[1])
    historical = rig.version(group)
    group = rig.store.remove_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1])
    prepared = rule_preview(group, rules, [member()])
    plan = rig.adapter.plan_restore(rig.store, historical, member_keys=(("synthetic", "one.png"),),
        overwrite=True, proof=rig.proof, prepared_rules=prepared, dataset=dataset)
    assert not plan.can_apply and "compatible current rule proof" in " ".join(plan.held_reasons)
    raw = rig.path.read_bytes()
    with pytest.raises(ConceptGroupError, match="manual re-add"):
        rig.adapter.apply_restore(rig.store, plan, proof=rig.proof, prepared_rules=prepared, dataset=dataset)
    assert rig.path.read_bytes() == raw
    # Existing explicit manual restore retains its established semantics and is captured.
    result = rig.store.restore_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1])
    assert "membership_source" not in result["members"][0] and not result["ignored_members"]
    assert rig.version(group).origin == "save"


def test_rule_membership_cannot_restore_historical_absence_that_refresh_would_undo(rig, rules):
    dataset = {"current": True}
    group = rig.create()
    group = rig.store.apply_rule_update(rule_preview(group, rules, []), dataset, expected_revision=rig.store.snapshot()[1])
    historical = rig.version(group)
    group = rig.store.apply_rule_update(rule_preview(group, rules, [member()]), dataset, expected_revision=rig.store.snapshot()[1])
    prepared = rule_preview(group, rules, [member()])
    plan = rig.adapter.plan_restore(rig.store, historical, member_keys=(("synthetic", "one.png"),),
        overwrite=True, proof=rig.proof, prepared_rules=prepared, dataset=dataset)
    assert not plan.can_apply and "cannot preserve" in " ".join(plan.held_reasons)


def test_failed_selected_proof_at_apply_preserves_both_canonical_and_history(rig):
    group = rig.create(); historical = rig.version(group)
    rig.store.add_members(group["id"], [member()], expected_revision=rig.store.snapshot()[1])
    plan = rig.adapter.plan_restore(rig.store, historical, member_keys=(("synthetic", "one.png"),),
        overwrite=True, proof=rig.proof)
    @contextmanager
    def changed(rows):
        raise ConceptGroupError("Current image proof changed")
        yield
    raw = rig.path.read_bytes(); head = rig.version(group)
    with pytest.raises(ConceptGroupError, match="proof changed"):
        rig.adapter.apply_restore(rig.store, plan, proof=changed)
    assert rig.path.read_bytes() == raw and rig.version(group) == head and not rig.history.pending()
