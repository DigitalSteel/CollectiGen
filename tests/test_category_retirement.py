"""Synthetic receipt protocol/startup checks; no production publisher enabled."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from core.category_retirement import (
    CategoryRetirementHold, classify_category_retirement,
    preflight_category_retirements, retirement_authority_key,
)
from core.tag_order_workspace import CategoryWorkspaceSession


OP = "op_" + "1" * 32


def sha(raw):
    return hashlib.sha256(raw).hexdigest() if raw is not None else None


def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def receipt(root, *, status="retirement_pending", absent=False):
    folder = root / "backups" / "category-workspace" / OP
    folder.mkdir(parents=True)
    before = {"categories.json": b'{"before":"category"}', "tags.json": b'{"before":"tag"}',
        "patterns.json": None if absent else b'{"before":"pattern"}'}
    after = {"categories.json": b'{"after":"category"}', "tags.json": b'{"after":"tag"}',
        "patterns.json": b'{"after":"pattern"}'}
    rows, backups = [], []
    for index, (name, raw) in enumerate(before.items()):
        rows.append({"name": name, "before": sha(raw), "after": sha(after[name])})
        backup_name = f"{index}_{name}" if raw is not None else None
        backups.append({"name": name, "file": backup_name, "sha256": sha(raw)})
        if raw is not None:
            (root / name).write_bytes(raw)
            (folder / backup_name).write_bytes(raw)
    plan = {"authority_key": retirement_authority_key(root), "source_sha256": "a" * 64,
        "target_ids": ["2" * 32], "participants": rows}
    value = {"schema_version": 1, "kind": "category_tag_retirement", "status": status,
        "operation_id": OP, "plan": plan, "plan_sha256": digest(plan), "backups": backups}
    path = folder / "recovery.json"
    write_json(path, value)
    return path, value, before, after


def snapshot(root):
    return {str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("status,phase,outcome", [
    ("retirement_pending", "before", "unchanged"),
    ("retirement_pending", "after", "published"),
    ("retirement_complete", "after", "complete"),
    ("retirement_restored", "before", "restored"),
    ("retirement_complete", "before", "interrupted"),
    ("retirement_restored", "after", "interrupted"),
    ("retirement_pending", "partial", "interrupted"),
    ("retirement_pending", "newer", "diverged"),
])
def test_exact_selected_states_are_read_only(tmp_path, status, phase, outcome):
    path, value, before, after = receipt(tmp_path, status=status, absent=True)
    if phase == "after":
        for name, raw in after.items():
            (tmp_path / name).write_bytes(raw)
    elif phase == "partial":
        (tmp_path / "tags.json").write_bytes(after["tags.json"])
    elif phase == "newer":
        (tmp_path / "tags.json").write_bytes(b"newer independent correction")
    saved = snapshot(tmp_path)
    result = classify_category_retirement(tmp_path, OP, expected_plan_sha256=value["plan_sha256"])
    assert result.outcome == outcome
    assert result.receipt_sha256 == sha(path.read_bytes())
    assert result.operation_id == OP
    assert snapshot(tmp_path) == saved


@pytest.mark.parametrize("phase,notice", [("before", "starting state"),
    ("after", "Do not replay"), ("partial", "part of the save"), ("newer", "newer")])
def test_unresolved_receipt_holds_without_replay(tmp_path, phase, notice):
    _, _, _, after = receipt(tmp_path)
    if phase == "after":
        for name, raw in after.items(): (tmp_path / name).write_bytes(raw)
    elif phase == "partial": (tmp_path / "tags.json").write_bytes(after["tags.json"])
    elif phase == "newer": (tmp_path / "tags.json").write_bytes(b"later valid edit")
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold, match=notice):
        preflight_category_retirements(tmp_path)
    assert snapshot(tmp_path) == saved


@pytest.mark.parametrize("status", ["retirement_complete", "retirement_restored"])
def test_historical_terminal_receipts_do_not_block_later_edits(tmp_path, status):
    path, _, _, _ = receipt(tmp_path, status=status)
    (tmp_path / "tags.json").write_bytes(b"legitimate later authority")
    (path.parent / "1_tags.json").unlink()
    saved = snapshot(tmp_path)
    preflight_category_retirements(tmp_path)
    assert snapshot(tmp_path) == saved
    # Startup skipping a historical receipt is not verification of that attempt.
    with pytest.raises(CategoryRetirementHold, match="backup"):
        classify_category_retirement(tmp_path, OP)


@pytest.mark.parametrize("mutation", ["schema", "status", "kind", "operation", "foreign", "target",
    "duplicate", "unexpected", "digest", "backup", "missing_participant"])
def test_invalid_typed_receipts_fail_closed(tmp_path, mutation):
    path, value, _, _ = receipt(tmp_path)
    if mutation == "schema": value["schema_version"] = 2
    elif mutation == "status": value["status"] = "retirement_unknown"
    elif mutation == "kind": value["kind"] = "unknown_kind"
    elif mutation == "operation": value["operation_id"] = "op_" + "3" * 32
    elif mutation == "foreign": value["plan"]["authority_key"] = "f" * 64
    elif mutation == "target": value["plan"]["target_ids"] = ["invalid\x00identity"]
    elif mutation == "duplicate": value["plan"]["participants"].append(copy.deepcopy(value["plan"]["participants"][0]))
    elif mutation == "unexpected": value["plan"]["participants"][0]["name"] = "characters.json"
    elif mutation == "digest": value["plan_sha256"] = "0" * 64
    elif mutation == "backup": value["backups"][0]["file"] = "../../other"
    elif mutation == "missing_participant": value["plan"]["participants"].pop(1)
    if mutation != "digest": value["plan_sha256"] = digest(value["plan"])
    write_json(path, value)
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold): preflight_category_retirements(tmp_path)
    with pytest.raises(CategoryRetirementHold): classify_category_retirement(tmp_path, OP)
    assert snapshot(tmp_path) == saved


@pytest.mark.parametrize("damage", ["missing", "changed", "directory"])
def test_bad_backups_never_authorize_completion(tmp_path, damage):
    path, _, _, after = receipt(tmp_path)
    for name, raw in after.items(): (tmp_path / name).write_bytes(raw)
    backup = path.parent / "1_tags.json"
    if damage == "changed": backup.write_bytes(b"wrong backup")
    else:
        backup.unlink()
        if damage == "directory": backup.mkdir()
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold): classify_category_retirement(tmp_path, OP)
    with pytest.raises(CategoryRetirementHold): preflight_category_retirements(tmp_path)
    assert snapshot(tmp_path) == saved


def test_unchanged_participant_is_both_and_deleted_participant_is_exact_absence(tmp_path):
    path, value, before, after = receipt(tmp_path)
    value["plan"]["participants"][0]["after"] = sha(before["categories.json"])
    value["plan"]["participants"][2]["after"] = None
    value["plan_sha256"] = digest(value["plan"])
    write_json(path, value)
    (tmp_path / "tags.json").write_bytes(after["tags.json"])
    (tmp_path / "patterns.json").unlink()
    result = classify_category_retirement(tmp_path, OP)
    assert result.outcome == "published"
    assert result.participants == (("categories.json", "both"), ("tags.json", "after"), ("patterns.json", "after"))


def test_plan_pin_missing_receipt_and_unsafe_operation_are_held(tmp_path):
    receipt(tmp_path)
    with pytest.raises(CategoryRetirementHold, match="plan changed"):
        classify_category_retirement(tmp_path, OP, expected_plan_sha256="9" * 64)
    with pytest.raises(CategoryRetirementHold, match="missing"):
        classify_category_retirement(tmp_path, "op_" + "4" * 32)
    with pytest.raises(CategoryRetirementHold, match="exact"):
        classify_category_retirement(tmp_path, "../../outside")


def test_duplicate_json_keys_and_oversized_receipt_are_held(tmp_path, monkeypatch):
    import core.category_retirement as module
    path, value, _, _ = receipt(tmp_path)
    raw = json.dumps(value).replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1')
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(CategoryRetirementHold): preflight_category_retirements(tmp_path)
    write_json(path, value)
    monkeypatch.setattr(module, "MAX_RECEIPT_BYTES", 64)
    with pytest.raises(CategoryRetirementHold): preflight_category_retirements(tmp_path)


def test_receipt_changes_during_inspection_are_held(tmp_path, monkeypatch):
    import core.category_retirement as module
    path, _, _, _ = receipt(tmp_path)
    original = module._read
    count = 0
    def changed_read(target, limit):
        nonlocal count
        if target == path:
            count += 1
            if count == 2: return b"changed receipt"
        return original(target, limit)
    monkeypatch.setattr(module, "_read", changed_read)
    with pytest.raises(CategoryRetirementHold, match="changed during"):
        classify_category_retirement(tmp_path, OP)


def test_preflight_all_typed_attempts_precedes_legacy_restoration(tmp_path):
    receipt(tmp_path)
    legacy = tmp_path / "backups" / "category-workspace" / "000_legacy"
    legacy.mkdir()
    (legacy / "0_tags.json").write_bytes(b"legacy restore must not run")
    write_json(legacy / "recovery.json", {"status": "pending", "files": [{
        "target": str(tmp_path / "tags.json"), "backup": "0_tags.json", "existed": True}]})
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold): CategoryWorkspaceSession.recover_interrupted(tmp_path)
    # Pair exclusion may create its lock, but neither authority nor receipts change.
    assert {name: raw for name, raw in snapshot(tmp_path).items() if name in saved} == saved


def test_legacy_recovery_behavior_is_preserved(tmp_path):
    folder = tmp_path / "backups" / "category-workspace" / "legacy"
    folder.mkdir(parents=True)
    target = tmp_path / "tags.json"
    target.write_bytes(b"legacy partial")
    (folder / "0_tags.json").write_bytes(b"legacy before")
    write_json(folder / "recovery.json", {"status": "pending", "files": [{
        "target": str(target), "backup": "0_tags.json", "existed": True}]})
    assert CategoryWorkspaceSession.recover_interrupted(tmp_path) == [folder]
    assert target.read_bytes() == b"legacy before"
    assert json.loads((folder / "recovery.json").read_bytes())["status"] == "restored"


def test_app_startup_preflight_is_before_any_other_recovery_write(tmp_path, monkeypatch):
    from core import app_state
    import core.knowledge_pack as packs
    receipt(tmp_path)
    monkeypatch.setattr(app_state, "USER_DATA_DIR", tmp_path)
    calls = []
    monkeypatch.setattr(packs, "recover_interrupted_knowledge_pack_imports", lambda root: calls.append(root))
    with pytest.raises(CategoryRetirementHold): app_state._load_knowledge()
    assert calls == []


def test_empty_profile_preflight_does_not_create_recovery_files(tmp_path):
    preflight_category_retirements(tmp_path)
    assert snapshot(tmp_path) == {}


@pytest.mark.parametrize("changing", ["participant", "backup"])
def test_participant_or_backup_changes_during_inspection_are_held(tmp_path, monkeypatch, changing):
    import core.category_retirement as module
    path, _, _, _ = receipt(tmp_path)
    selected = tmp_path / "tags.json" if changing == "participant" else path.parent / "1_tags.json"
    original = module._read
    count = 0
    def changed_read(target, limit):
        nonlocal count
        if target == selected:
            count += 1
            if count == 2: return b"later unrelated data"
        return original(target, limit)
    monkeypatch.setattr(module, "_read", changed_read)
    with pytest.raises(CategoryRetirementHold, match="changed during"):
        classify_category_retirement(tmp_path, OP)


def test_recovery_inventory_and_participant_reads_are_bounded(tmp_path, monkeypatch):
    import core.category_retirement as module
    receipt(tmp_path)
    monkeypatch.setattr(module, "MAX_RECEIPTS", 0)
    with pytest.raises(CategoryRetirementHold, match="bounded startup"):
        preflight_category_retirements(tmp_path)
    monkeypatch.setattr(module, "MAX_PARTICIPANT_BYTES", 4)
    with pytest.raises(CategoryRetirementHold):
        classify_category_retirement(tmp_path, OP)


def test_redirected_root_is_refused_before_receipt_reads(tmp_path, monkeypatch):
    import core.category_retirement as module
    def refused(*args, **kwargs):
        raise RuntimeError("synthetic redirected root")
    monkeypatch.setattr(module, "_checked_path", refused)
    def forbidden(*args):
        pytest.fail("redirected authority was read")
    monkeypatch.setattr(module, "_read", forbidden)
    with pytest.raises(CategoryRetirementHold): preflight_category_retirements(tmp_path)
    with pytest.raises(CategoryRetirementHold): classify_category_retirement(tmp_path, OP)


def test_classifier_matches_actual_native_save_bytes_including_patterns(tmp_path):
    # Actual native save supplies the before/after bytes; manually constructed
    # typed receipt remains component evidence, not a new production publisher.
    from tests.test_category_workspace import _workspace
    categories, tags, patterns = _workspace(tmp_path)
    session = CategoryWorkspaceSession(tags, categories, patterns)
    target = tags.find("blue eyes").id
    session.remove_tags((target,))
    payloads = session.transaction_payloads(include_patterns=True)
    before = {path.name: path.read_bytes() if path.exists() else None for path in payloads}
    session.save(recovery_id=OP)
    folder = tmp_path / "backups" / "category-workspace" / OP
    rows, backups = [], []
    for index, name in enumerate(("categories.json", "tags.json", "patterns.json")):
        current = (tmp_path / name).read_bytes()
        assert json.loads(current) == payloads[tmp_path / name]
        rows.append({"name": name, "before": sha(before[name]), "after": sha(current)})
        backup_name = f"{index}_{name}" if before[name] is not None else None
        backups.append({"name": name, "file": backup_name, "sha256": sha(before[name])})
        if backup_name is not None: assert (folder / backup_name).read_bytes() == before[name]
    plan = {"authority_key": retirement_authority_key(tmp_path), "source_sha256": "a" * 64,
        "target_ids": [target], "participants": rows}
    value = {"schema_version": 1, "kind": "category_tag_retirement", "status": "retirement_pending",
        "operation_id": OP, "plan": plan, "plan_sha256": digest(plan), "backups": backups}
    write_json(folder / "recovery.json", value)
    result = classify_category_retirement(tmp_path, OP)
    assert result.outcome == "published"
    assert dict(result.participants)["patterns.json"] == "after"
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold, match="Do not replay"):
        CategoryWorkspaceSession.recover_interrupted(tmp_path)
    assert {name: raw for name, raw in snapshot(tmp_path).items() if name in saved} == saved


def test_generated_template_tag_identity_round_trips(tmp_path):
    from core.tag_template_organization_apply import derived_tag_template_tag_id
    path, value, _, _ = receipt(tmp_path)
    target = derived_tag_template_tag_id("tag_template_result.synthetic")
    assert target.startswith("tag_template_tag.")
    value["plan"]["target_ids"] = [target]
    value["plan_sha256"] = digest(value["plan"])
    write_json(path, value)
    assert classify_category_retirement(tmp_path, OP).outcome == "unchanged"


@pytest.mark.parametrize("kind", [None, "unknown_kind"])
def test_damaged_typed_receipt_cannot_fall_into_legacy_pending_recovery(tmp_path, kind):
    path, value, _, after = receipt(tmp_path)
    (tmp_path / "tags.json").write_bytes(after["tags.json"])
    value["status"] = "pending"
    if kind is None: value.pop("kind")
    else: value["kind"] = kind
    write_json(path, value)
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold): CategoryWorkspaceSession.recover_interrupted(tmp_path)
    assert {name: raw for name, raw in snapshot(tmp_path).items() if name in saved} == saved


def bound_workspace(root):
    from tests.test_category_workspace import _workspace
    from core.automation_rule_conversion import RulePairAdmission
    categories, tags, patterns = _workspace(root)
    tags.rule_pair_admission = RulePairAdmission(root)
    return CategoryWorkspaceSession(tags, categories, patterns), tags


def test_prepared_retirement_is_clean_detached_and_matches_exact_native_bytes(tmp_path):
    session, tags = bound_workspace(tmp_path)
    target = tags.find("blue eyes").id
    saved = snapshot(tmp_path)
    candidate, plan = session.prepare_tag_retirement((target,), reason="Reviewed image correction")
    assert plan.target_ids == (target,)
    assert not session.has_changes and target in session._state.tags
    assert candidate.has_changes and target not in candidate._state.tags
    assert plan.plan_sha256 == digest(plan.declaration())
    assert {name: raw for name, raw in snapshot(tmp_path).items() if name in saved} == saved
    assert candidate.live_tags.rule_pair_admission is tags.rule_pair_admission
    candidate.save()
    for name, expected in plan.payloads:
        assert ((tmp_path / name).read_bytes() if (tmp_path / name).exists() else None) == expected
    assert candidate._state.removed_tag_ids.issuperset(plan.target_ids)


def test_retirement_requires_clean_saved_authority_and_exact_admission(tmp_path):
    session, tags = bound_workspace(tmp_path)
    target = tags.find("blue eyes").id
    tags.rule_pair_admission = None
    with pytest.raises(CategoryRetirementHold, match="admission"):
        session.prepare_tag_retirement((target,), reason="reviewed")
    from core.automation_rule_conversion import RulePairAdmission
    tags.rule_pair_admission = RulePairAdmission(tmp_path)
    session.remove_tags((target,))
    with pytest.raises(CategoryRetirementHold, match="unrelated"):
        session.prepare_tag_retirement((target,), reason="reviewed")


def test_retirement_refuses_changed_defaults_before_staging_or_writes(tmp_path):
    session, tags = bound_workspace(tmp_path)
    target = tags.find("blue eyes").id
    path = session.live_patterns.default_path
    value = json.loads(path.read_bytes())
    value["future_default"] = True
    write_json(path, value)
    saved = snapshot(tmp_path)
    with pytest.raises(CategoryRetirementHold, match="sources changed"):
        session.prepare_tag_retirement((target,), reason="reviewed")
    assert not session.has_changes
    assert {name: raw for name, raw in snapshot(tmp_path).items() if name in saved} == saved


def test_retirement_source_pin_includes_path_identity_and_explicit_absence(tmp_path):
    from core.category_retirement import source_pin
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    before = source_pin((first,))
    assert before != source_pin((second,))
    first.write_bytes(b"")
    assert before != source_pin((first,))


def test_retirement_rejects_foreign_participant_without_writing_it(tmp_path):
    from core.category_retirement import _plan_native_retirement
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    with pytest.raises(CategoryRetirementHold, match="bound Category"):
        _plan_native_retirement(tmp_path, ("synthetic-id",), "a" * 64,
            {tmp_path / "tags.json": {}, outside / "categories.json": {}})
    assert list(outside.iterdir()) == []


def test_frozen_plan_matches_changed_relationships_and_non_ascii_unknown_fields(tmp_path):
    from tests.test_category_workspace import _workspace, _write_relationships
    from core.automation_rule_conversion import RulePairAdmission
    from core.knowledge_relationships import ENTAILMENT, KnowledgeRelationship, RelationshipEndpoint
    categories, tags, patterns = _workspace(tmp_path)
    target = tags.find("blue eyes")
    other = tags.find("black hair")
    tags._payload_extras["future_payload"] = {"retain": "café 日本語"}
    tags.save()
    patterns.user_extras["future_payload"] = {"retain": ["naïve"]}
    patterns.save_user()
    link = KnowledgeRelationship(id="entailment.synthetic", kind=ENTAILMENT, directed=True,
        endpoints=(RelationshipEndpoint("tag", target.id, target.display),
            RelationshipEndpoint("tag", other.id, other.display)), layer="default")
    _write_relationships(categories.default_path.with_name("relationships.json"), link,
        future_payload={"retain": "défaut"})
    tags.rule_pair_admission = RulePairAdmission(tmp_path)
    session = CategoryWorkspaceSession(tags, categories, patterns)
    candidate, plan = session.prepare_tag_retirement((target.id,), reason="Reviewed café correction")
    assert {name for name, _, _ in plan.participants} == {
        "categories.json", "tags.json", "patterns.json", "relationships.json"}
    assert not (tmp_path / "relationships.json").exists()
    candidate.save()
    for name, expected in plan.payloads:
        assert (tmp_path / name).read_bytes() == expected
    assert json.loads((tmp_path / "tags.json").read_bytes())["future_payload"] == {"retain": "café 日本語"}


def test_source_changes_during_detached_retirement_discard_candidate(tmp_path, monkeypatch):
    session, tags = bound_workspace(tmp_path)
    target = tags.find("blue eyes").id
    original = session.prepare_detached_reload
    def changed():
        result = original()
        path = session.live_categories.default_path
        value = json.loads(path.read_bytes())
        value["future_default"] = "later change"
        write_json(path, value)
        return result
    monkeypatch.setattr(session, "prepare_detached_reload", changed)
    with pytest.raises(CategoryRetirementHold, match="sources changed"):
        session.prepare_tag_retirement((target,), reason="reviewed")
    assert not session.has_changes and target in session._state.tags
    assert not (tmp_path / "backups").exists()


@pytest.mark.parametrize("targets", [(), ("same", "same"), ("invalid\x00id",), tuple(str(i) for i in range(1001))])
def test_invalid_retirement_targets_refuse_before_detached_reload(tmp_path, monkeypatch, targets):
    session, _ = bound_workspace(tmp_path)
    def forbidden():
        pytest.fail("invalid retirement input reached authority reload")
    monkeypatch.setattr(session, "prepare_detached_reload", forbidden)
    with pytest.raises(CategoryRetirementHold):
        session.prepare_tag_retirement(targets, reason="reviewed")
    assert not session.has_changes


def test_plan_declaration_is_detached_and_source_count_is_bounded(tmp_path):
    from core.category_retirement import source_pin
    session, tags = bound_workspace(tmp_path)
    _, plan = session.prepare_tag_retirement((tags.find("blue eyes").id,), reason="reviewed")
    token = plan.plan_sha256
    value = plan.declaration()
    value["target_ids"].append("not selected")
    value["participants"][0]["after"] = None
    assert plan.plan_sha256 == token
    with pytest.raises(CategoryRetirementHold, match="source declaration"):
        source_pin(tmp_path / f"synthetic{i}.json" for i in range(65))


def prepared_workspace(root):
    session, tags = bound_workspace(root)
    target = tags.find("blue eyes").id
    candidate, plan = session.prepare_tag_retirement((target,), reason="Reviewed image correction")
    return session, candidate, plan


def test_private_native_publisher_uses_typed_receipt_and_returns_fresh_authority(tmp_path):
    from core.automation_rule_conversion import CategoryRetirementAdmissionError, RulePairAdmission
    session, candidate, plan = prepared_workspace(tmp_path)
    fresh, result = candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert not fresh.has_changes
    assert not set(plan.target_ids).intersection(fresh._state.tags)
    assert set(plan.target_ids).issubset(fresh._state.removed_tag_ids)
    assert set(plan.target_ids).issubset(session._state.tags)  # Detached original is not silently adopted.
    for name, expected in plan.payloads: assert (tmp_path / name).read_bytes() == expected
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"
    assert json.loads((result.backup_directory / "recovery.json").read_bytes())["status"] == "retirement_complete"
    reference = candidate.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json"
    assert json.loads(reference.read_bytes())["plan_sha256"] == plan.plan_sha256
    # Retain the hold after worker return, even for a newly acquired binding.
    with pytest.raises(CategoryRetirementAdmissionError): RulePairAdmission(tmp_path).assert_clear()
    with pytest.raises(CategoryRetirementAdmissionError):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)


def canonical_bytes(root, plan):
    return {name: (root / name).read_bytes() if (root / name).exists() else None
        for name, _, _ in plan.participants}


@pytest.mark.parametrize("boundary", ["categories.json", "tags.json", "patterns.json", "terminal_before"])
def test_native_write_failure_restores_only_exact_own_bytes(tmp_path, monkeypatch, boundary):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    before = canonical_bytes(tmp_path, plan)
    original = module._replace_file
    failed = False
    def fail_once(path, raw, expected):
        nonlocal failed
        selected = "recovery.json" if boundary == "terminal_before" else boundary
        if path.name == selected and not failed:
            failed = True
            raise OSError("synthetic write boundary")
        return original(path, raw, expected)
    monkeypatch.setattr(module, "_replace_file", fail_once)
    with pytest.raises(OSError, match="synthetic write"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert failed
    assert canonical_bytes(tmp_path, plan) == before
    assert classify_category_retirement(tmp_path, OP).outcome == "restored"
    assert list(candidate.live_tags.rule_pair_admission.pending_root.iterdir()) == []


@pytest.mark.parametrize("boundary", ["terminal_after", "reference_missing", "reference_changed"])
def test_completed_write_uncertainty_never_rolls_back_or_replays(tmp_path, monkeypatch, boundary):
    import core.category_retirement as module
    from core.automation_rule_conversion import CategoryRetirementAdmissionError
    _, candidate, plan = prepared_workspace(tmp_path)
    original = module._replace_file
    reference = candidate.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json"
    def fail_after(path, raw, expected):
        original(path, raw, expected)
        if path.name == "recovery.json":
            if boundary == "terminal_after": raise OSError("synthetic terminal return")
            if boundary == "reference_missing": reference.unlink()
            else: reference.write_bytes(b"foreign replacement reference")
    monkeypatch.setattr(module, "_replace_file", fail_after)
    with pytest.raises(CategoryRetirementHold, match="recovery review"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"
    with pytest.raises(CategoryRetirementAdmissionError): candidate.live_tags.rule_pair_admission.assert_clear()


def test_newer_data_after_partial_write_prevents_all_restoration(tmp_path, monkeypatch):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    original = module._replace_file
    def divergence(path, raw, expected):
        if path.name == "tags.json":
            (tmp_path / "tags.json").write_bytes(b"newer independent correction")
            raise OSError("synthetic concurrent writer")
        original(path, raw, expected)
    monkeypatch.setattr(module, "_replace_file", divergence)
    with pytest.raises(CategoryRetirementHold, match="recovery review"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert (tmp_path / "categories.json").read_bytes() == dict(plan.payloads)["categories.json"]
    assert (tmp_path / "tags.json").read_bytes() == b"newer independent correction"
    assert classify_category_retirement(tmp_path, OP).outcome == "diverged"


def test_damage_to_any_backup_prevents_all_restoration(tmp_path, monkeypatch):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    original = module._replace_file
    def damage(path, raw, expected):
        if path.name == "tags.json":
            backup = tmp_path / "backups" / "category-workspace" / OP / "1_tags.json"
            backup.write_bytes(b"damaged backup")
            raise OSError("synthetic backup damage")
        original(path, raw, expected)
    monkeypatch.setattr(module, "_replace_file", damage)
    with pytest.raises(CategoryRetirementHold, match="recovery review"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert (tmp_path / "categories.json").read_bytes() == dict(plan.payloads)["categories.json"]
    with pytest.raises(CategoryRetirementHold, match="backup"):
        classify_category_retirement(tmp_path, OP)


@pytest.mark.parametrize("cut", ["reference", "receipt"])
def test_bootstrap_crash_preserves_fast_hold_without_participant_writes(tmp_path, monkeypatch, cut):
    import core.category_retirement as module
    from core.automation_rule_conversion import CategoryRetirementAdmissionError, RulePairAdmission
    _, candidate, plan = prepared_workspace(tmp_path)
    before = canonical_bytes(tmp_path, plan)
    original = module._create_file
    def crash(path, raw):
        original(path, raw)
        if (cut == "reference" and path.name.startswith("category-retirement.")) or (cut == "receipt" and path.name == "recovery.json"):
            raise SystemExit("synthetic process cut")
    monkeypatch.setattr(module, "_create_file", crash)
    with pytest.raises(SystemExit): candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == before
    with pytest.raises(CategoryRetirementAdmissionError): RulePairAdmission(tmp_path).assert_clear()
    receipt_path = tmp_path / "backups" / "category-workspace" / OP / "recovery.json"
    assert receipt_path.exists() == (cut == "receipt")


def test_fast_reference_holds_retained_engine_nested_writer_and_other_process(tmp_path, monkeypatch):
    import core.category_retirement as module
    from core.automation_rule_conversion import CategoryRetirementAdmissionError, RulePairAdmission
    from core.automation_rules import AutomationEngine
    import subprocess
    import sys
    session, candidate, plan = prepared_workspace(tmp_path)
    admission = session.live_tags.rule_pair_admission
    engine = AutomationEngine({}, knowledge=session.live_tags, rule_pair_admission=admission)
    assert engine.project_tags(["black hair"])[0] == ["black hair"]
    original = module._replace_file
    checked = False
    def verify_hold(path, raw, expected):
        nonlocal checked
        if path.name == "tags.json":
            with pytest.raises(CategoryRetirementAdmissionError): engine.project_tags(["black hair"])
            with pytest.raises(CategoryRetirementAdmissionError): session.live_tags.save()
            with pytest.raises(CategoryRetirementAdmissionError): RulePairAdmission(tmp_path).assert_clear()
            code = "from core.automation_rule_conversion import RulePairAdmission, CategoryRetirementAdmissionError; import sys\ntry: RulePairAdmission(sys.argv[1]).assert_clear()\nexcept CategoryRetirementAdmissionError: sys.exit(17)\nsys.exit(2)"
            child = subprocess.run([sys.executable, "-B", "-c", code, str(tmp_path)],
                capture_output=True, text=True, timeout=15)
            assert child.returncode == 17, child.stderr
            checked = True
        original(path, raw, expected)
    monkeypatch.setattr(module, "_replace_file", verify_hold)
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert checked
    with pytest.raises(CategoryRetirementAdmissionError): admission.assert_clear()
    with pytest.raises(CategoryRetirementAdmissionError): engine.project_tags(["black hair"])


def test_changed_source_or_staged_plan_refuses_before_backup(tmp_path):
    _, candidate, plan = prepared_workspace(tmp_path)
    candidate._state.tags[next(iter(candidate._state.tags))].display = "Unreviewed edit"
    with pytest.raises(CategoryRetirementHold, match="differs"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert not (tmp_path / "backups").exists()


def test_exact_existing_attempt_is_not_replayed(tmp_path):
    _, candidate, plan = prepared_workspace(tmp_path)
    folder = tmp_path / "backups" / "category-workspace" / OP
    folder.mkdir(parents=True)
    (folder / "retained.txt").write_bytes(b"retained attempt evidence")
    before = canonical_bytes(tmp_path, plan)
    with pytest.raises(FileExistsError): candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == before
    assert (folder / "retained.txt").read_bytes() == b"retained attempt evidence"


def test_unwritten_default_change_during_publication_never_becomes_success(tmp_path, monkeypatch):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    before = canonical_bytes(tmp_path, plan)
    default = candidate.live_categories.default_path
    original = module._replace_file
    def changed_default(path, raw, expected):
        original(path, raw, expected)
        if path.name == "categories.json":
            value = json.loads(default.read_bytes())
            value["newer_metadata"] = "preserve external update"
            write_json(default, value)
    monkeypatch.setattr(module, "_replace_file", changed_default)
    with pytest.raises(CategoryRetirementHold, match="Unwritten"):
        candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == before
    assert json.loads(default.read_bytes())["newer_metadata"] == "preserve external update"
    assert classify_category_retirement(tmp_path, OP).outcome == "restored"


def test_restoration_failure_retains_pending_reference_and_exact_evidence(tmp_path, monkeypatch):
    import core.category_retirement as module
    from core.automation_rule_conversion import CategoryRetirementAdmissionError
    _, candidate, plan = prepared_workspace(tmp_path)
    original = module._replace_file
    def fail_restore(path, raw, expected):
        if path.name == "patterns.json": raise OSError("synthetic write failure")
        if path.name == "tags.json" and raw != dict(plan.payloads)["tags.json"]:
            raise OSError("synthetic restore failure")
        original(path, raw, expected)
    monkeypatch.setattr(module, "_replace_file", fail_restore)
    with pytest.raises(CategoryRetirementHold): candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert classify_category_retirement(tmp_path, OP).outcome == "interrupted"
    with pytest.raises(CategoryRetirementAdmissionError): candidate.live_tags.rule_pair_admission.assert_clear()


def test_missing_backup_after_all_writes_holds_before_any_restoration(tmp_path, monkeypatch):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    original = module._replace_file
    def damage_after_last(path, raw, expected):
        original(path, raw, expected)
        if path.name == "patterns.json":
            (tmp_path / "backups" / "category-workspace" / OP / "1_tags.json").unlink()
            raise OSError("synthetic terminal backup loss")
    monkeypatch.setattr(module, "_replace_file", damage_after_last)
    with pytest.raises(CategoryRetirementHold): candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)


def test_native_publisher_persists_all_four_participants(tmp_path):
    from tests.test_category_workspace import _write_relationships
    from core.knowledge_relationships import ENTAILMENT, KnowledgeRelationship, RelationshipEndpoint
    session, tags = bound_workspace(tmp_path)
    target, other = tags.find("blue eyes"), tags.find("black hair")
    link = KnowledgeRelationship(id="entailment.synthetic", kind=ENTAILMENT, directed=True,
        endpoints=(RelationshipEndpoint("tag", target.id, target.display),
            RelationshipEndpoint("tag", other.id, other.display)), layer="default")
    _write_relationships(session.live_categories.default_path.with_name("relationships.json"), link)
    session = CategoryWorkspaceSession(tags, session.live_categories, session.live_patterns)
    candidate, plan = session.prepare_tag_retirement((target.id,), reason="Reviewed correction")
    assert len(plan.participants) == 4
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"


def test_forged_plan_cannot_read_or_publish_foreign_participants(tmp_path):
    import core.category_retirement as module
    from dataclasses import replace
    _, candidate, plan = prepared_workspace(tmp_path)
    forged = replace(plan, participants=(("../foreign.json", "a" * 64, "b" * 64), *plan.participants[1:]))
    with pytest.raises(CategoryRetirementHold):
        module._publish_native_retirement(tmp_path, candidate.live_tags.rule_pair_admission.pending_root,
            forged, OP, lambda after: None, lambda: None)
    assert not (tmp_path / "backups").exists()


def test_completed_private_publication_never_clears_reference_before_shared_adoption(tmp_path, monkeypatch):
    import core.category_retirement as module
    _, candidate, plan = prepared_workspace(tmp_path)
    def forbidden(path, raw):
        pytest.fail("detached publication tried to release shared consumers")
    monkeypatch.setattr(module, "_clear_reference", forbidden)
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)
    assert classify_category_retirement(tmp_path, OP).outcome == "complete"
    reference = candidate.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json"
    assert json.loads(reference.read_bytes())["plan_sha256"] == plan.plan_sha256
