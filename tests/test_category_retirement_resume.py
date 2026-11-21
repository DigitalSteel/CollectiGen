"""Synthetic selected terminal observations; no startup/UI acceptance."""
import json
import os

import pytest

from core.category_retirement import (
    CategoryRetirementHold, _digest, _reconstruct_retirement_source_pin, _sha,
    classify_category_retirement, source_pin,
)
from core.category_retirement_resume import prepare_completed_retirement_resume
from tests.test_category_retirement import OP, canonical_bytes, prepared_workspace


def completed(root):
    original, candidate, plan = prepared_workspace(root)
    fresh, result = candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    state = classify_category_retirement(root, OP)
    return original, fresh, plan, result, state


def inspect(fresh, state):
    return prepare_completed_retirement_resume(fresh, OP,
        expected_plan_sha256=state.plan_sha256,
        expected_receipt_sha256=state.receipt_sha256)


def retained(root):
    return {str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*") if path.is_file() and path.suffix != ".lock"}


def test_named_terminal_attempt_loads_detached_authority_without_writes_or_release(tmp_path, monkeypatch):
    original, fresh, plan, _, state = completed(tmp_path)
    saved = retained(tmp_path)
    from core import character_database
    monkeypatch.setattr(character_database, "recover_interrupted_character_transactions",
        lambda *args, **kwargs: pytest.fail("unexpected recovery"))
    result = inspect(fresh, state)
    assert result.operation_id == OP and result.receipt_sha256 == state.receipt_sha256
    assert result.plan_sha256 == plan.plan_sha256
    assert result.source_sha256 == source_pin(result.source_paths)
    assert result.session is not fresh and not result.session.has_changes
    assert not set(plan.target_ids).intersection(result.session.live_tags.tags)
    assert set(plan.target_ids).issubset(original.live_tags.tags)  # no shared adoption
    assert retained(tmp_path) == saved
    assert fresh.live_tags.rule_pair_admission.pending_root.joinpath(f"category-retirement.{OP}.json").is_file()


@pytest.mark.parametrize("changed", ["unwritten", "participant", "backup", "reference", "other_pending", "receipt"])
def test_changed_selected_evidence_stays_held_without_writes(tmp_path, changed):
    _, fresh, plan, result, state = completed(tmp_path)
    if changed == "unwritten": fresh.live_categories.default_path.write_bytes(b"{}")
    elif changed == "participant": (tmp_path / "tags.json").write_bytes(b"newer correction")
    elif changed == "backup": (result.backup_directory / "1_tags.json").write_bytes(b"damaged")
    elif changed == "reference":
        (fresh.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json").write_bytes(b"{}")
    elif changed == "other_pending": (fresh.live_tags.rule_pair_admission.pending_root / "other.json").write_bytes(b"{}")
    else: (result.backup_directory / "recovery.json").write_bytes(b"{}")
    saved = retained(tmp_path)
    with pytest.raises(CategoryRetirementHold): inspect(fresh, state)
    assert retained(tmp_path) == saved


@pytest.mark.parametrize("status", ["retirement_pending", "retirement_restored"])
def test_all_after_noncomplete_receipt_does_not_finish_or_replay(tmp_path, status):
    _, fresh, _, result, state = completed(tmp_path)
    receipt = result.backup_directory / "recovery.json"
    value = json.loads(receipt.read_bytes()); value["status"] = status
    receipt.write_text(json.dumps(value), encoding="utf-8")
    state = classify_category_retirement(tmp_path, OP)
    saved = retained(tmp_path)
    with pytest.raises(CategoryRetirementHold, match="terminal"): inspect(fresh, state)
    assert retained(tmp_path) == saved


@pytest.mark.parametrize("changed", ["optional_owner", "order", "duplicate", "foreign_basename"])
def test_different_code_owned_recipe_is_not_guessed_into_matching(tmp_path, monkeypatch, changed):
    _, fresh, _, _, state = completed(tmp_path)
    sources = fresh._reload_source_paths()
    if changed == "optional_owner": fresh.live_patterns = None
    elif changed == "order": monkeypatch.setattr(fresh, "_reload_source_paths", lambda: tuple(reversed(sources)))
    elif changed == "duplicate": monkeypatch.setattr(fresh, "_reload_source_paths", lambda: (*sources, sources[0]))
    else:
        foreign = tmp_path / "foreign" / "tags.json"
        foreign.parent.mkdir(); foreign.write_bytes((tmp_path / "tags.json").read_bytes())
        monkeypatch.setattr(fresh, "_reload_source_paths", lambda: tuple(
            foreign if path == tmp_path / "tags.json" else path for path in sources))
    saved = retained(tmp_path)
    with pytest.raises(CategoryRetirementHold): inspect(fresh, state)
    assert retained(tmp_path) == saved


@pytest.mark.parametrize("boundary", ["unwritten", "participant", "reference", "layout"])
def test_mutation_during_bundle_loading_cannot_qualify_stale_observations(tmp_path, monkeypatch, boundary):
    _, fresh, plan, _, state = completed(tmp_path)
    reload = fresh.prepare_detached_reload
    def changed_reload():
        prepared = reload()
        if boundary == "unwritten": fresh.live_categories.default_path.write_bytes(b"{}")
        elif boundary == "participant": (tmp_path / "tags.json").write_bytes(b"newer correction")
        elif boundary == "reference":
            (fresh.live_tags.rule_pair_admission.pending_root / f"category-retirement.{OP}.json").write_bytes(b"{}")
        else: prepared[1].live_patterns = None
        return prepared
    monkeypatch.setattr(fresh, "prepare_detached_reload", changed_reload)
    with pytest.raises(CategoryRetirementHold): inspect(fresh, state)
    assert classify_category_retirement(tmp_path, OP).outcome in {"complete", "diverged"}
    # The observer never rewrites a participant to undo the injected newer data.
    if boundary == "participant": assert (tmp_path / "tags.json").read_bytes() == b"newer correction"
    else: assert canonical_bytes(tmp_path, plan) == dict(plan.payloads)


def test_before_absence_and_every_duplicate_occurrence_use_the_original_pin(tmp_path):
    tags = tmp_path / "tags.json"
    categories = tmp_path / "categories.json"
    categories.write_bytes(b"before categories")
    unwritten = tmp_path / "defaults.json"; unwritten.write_bytes(b"unchanged defaults")
    sources = (tags, categories, tags, unwritten, categories)
    before = source_pin(sources)
    rows = [{"name": "categories.json", "before": _sha(categories.read_bytes())},
        {"name": "tags.json", "before": None}]
    categories.write_bytes(b"after categories"); tags.write_bytes(b"newly created")
    assert _reconstruct_retirement_source_pin(tmp_path, sources, rows) == before
    assert source_pin(sources) != before
    # Explicit codec check: path ordering, duplicates and absence are retained.
    assert before == _digest([(os.path.normcase(str(path)),
        None if path == tags else rows[0]["before"] if path == categories else _sha(unwritten.read_bytes()))
        for path in sources])
    unwritten.write_bytes(b"changed defaults")
    assert _reconstruct_retirement_source_pin(tmp_path, sources, rows) != before


def test_recorded_absent_participant_can_be_loaded_after_creation(tmp_path):
    _, fresh, plan, _, state = completed(tmp_path)
    assert any(before is None and after is not None for _, before, after in plan.participants)
    assert inspect(fresh, state).plan_sha256 == plan.plan_sha256


@pytest.mark.parametrize("operation", ["../../outside", "op_" + "A" * 32, None, "op_" + "0" * 31])
def test_bad_operation_is_rejected_before_any_reference_read(tmp_path, monkeypatch, operation):
    from core import category_retirement_resume as module
    monkeypatch.setattr(module, "_read", lambda *args: pytest.fail("malformed attempt caused a read"))
    with pytest.raises(CategoryRetirementHold, match="exact valid"):
        prepare_completed_retirement_resume(None, operation,
            expected_plan_sha256="a" * 64, expected_receipt_sha256="b" * 64)


def test_restart_recipe_with_characters_loads_without_recovery_or_shared_state(tmp_path, monkeypatch):
    from core import character_database
    from core.automation_rule_conversion import RulePairAdmission
    from core.category_registry import CategoryRegistry
    from core.character_database import CharacterDatabase
    from core.pattern_registry import PatternRegistry
    from core.tag_database import TagDatabase
    from core.tag_order_workspace import CategoryWorkspaceSession
    from tests.test_category_retirement import bound_workspace
    original, tags = bound_workspace(tmp_path)
    original = CategoryWorkspaceSession(tags, original.live_categories, original.live_patterns,
        CharacterDatabase(tmp_path, recover_interrupted=False),
        default_relationship_path=original.default_relationship_path,
        user_relationship_path=original.user_relationship_path,
        foundation=original._modifier_foundation, publish_live_authority=False)
    candidate, plan = original.prepare_tag_retirement((tags.find("blue eyes").id,), reason="Reviewed")
    candidate._publish_prepared_tag_retirement(plan, operation_id=OP)
    state = classify_category_retirement(tmp_path, OP)
    monkeypatch.setattr(character_database, "recover_interrupted_character_transactions",
        lambda *args, **kwargs: pytest.fail("restart inspection ran Character recovery"))
    # Reconstruct solely from code-owned paths/current disk, not a worker result.
    recipe = CategoryWorkspaceSession(
        TagDatabase(tmp_path / "tags.json", rule_pair_admission=RulePairAdmission(tmp_path)),
        CategoryRegistry(original.live_categories.default_path, tmp_path / "categories.json"),
        PatternRegistry(original.live_patterns.default_path, tmp_path / "patterns.json"),
        CharacterDatabase(tmp_path, recover_interrupted=False),
        default_relationship_path=original.default_relationship_path,
        user_relationship_path=original.user_relationship_path,
        foundation=original._modifier_foundation, publish_live_authority=False)
    saved = retained(tmp_path)
    result = inspect(recipe, state)
    assert result.session.characters is not recipe.characters
    assert result.session.characters._recover_interrupted is False
    assert retained(tmp_path) == saved


def test_layout_change_from_new_restore_archive_remains_held(tmp_path, monkeypatch):
    _, fresh, _, _, state = completed(tmp_path)
    fresh._restore_default_tag_paths = (fresh.live_categories.default_path.with_name("foundation_tags.json"),)
    saved = retained(tmp_path)
    with pytest.raises(CategoryRetirementHold, match="source recipe"): inspect(fresh, state)
    assert retained(tmp_path) == saved
