from __future__ import annotations

from dataclasses import replace
import json

import pytest

from core.history_versions import HistoryError, HistoryScope, HistoryStore
from core.image_knowledge_history import ImageKnowledgeHistory, RestoreSelection, RestoreUnit
from core.image_record import ImageRecord


def history(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    return ImageKnowledgeHistory(HistoryStore(HistoryScope("synthetic", "test", tmp_path, root, tmp_path / "history")))


def record(service, number=0):
    image = service.store.scope.library_root / f"{number}.png"
    image.write_bytes(b"synthetic")
    context = service.context(image, operation_id="initial-batch")
    rec = ImageRecord(image, history_context=context)
    rec.annotation.plain_language = ["original description"]
    rec.annotation.sdxl_tags = ["original tag"]
    rec.annotation.extra_fields["future_field"] = {"unknown": [None, "exact raw"]}
    rec.annotation.source["raw_generator_evidence"] = "unknown generator: raw\\nexact"
    rec.save_sidecar(force=True)
    version = service.store.query(context.entity).versions[0]
    return rec, context.entity, version


def test_operation_selection_freezes_multiple_saves_and_choice_comparison(tmp_path):
    service = history(tmp_path)
    rec, entity, before = record(service)
    rec.history_context = service.context(rec.image_path, operation_id="selected-operation")
    for caption in ("intermediate", "final"):
        rec.annotation.plain_language = [caption]
        rec.save_sidecar(force=True)
    after = service.store.current_head(entity)
    rec.history_context = service.context(rec.image_path, operation_id="later-operation")
    rec.annotation.plain_language = ["later overlap"]
    rec.save_sidecar(force=True)
    selection = service.operation_selection(entity, "selected-operation")
    assert (selection.target_version, selection.base_version, selection.mode) == (before.version_id, after.version_id, "operation")
    preview = service.preview_restore((selection,))
    original_journal = service.store.journal.path.read_bytes()
    original_sidecar = rec.sidecar_path.read_bytes()
    kept = service.compare_restore(preview, choices={})[0]
    changed = service.compare_restore(preview, choices={entity.entity_id + ":descriptions": "historical"})[0]
    assert kept.proposed == original_sidecar and not kept.held
    assert changed.units[0].later_overlap
    assert "original description" in changed.units[0].historical
    assert "later overlap" in changed.units[0].current
    assert changed.units[0].proposed == changed.units[0].historical
    assert not changed.held
    assert service.store.journal.path.read_bytes() == original_journal
    assert rec.sidecar_path.read_bytes() == original_sidecar
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "complete"
    assert json.loads(rec.sidecar_path.read_bytes()) == json.loads(changed.proposed)


def test_operation_selection_rejects_interleaving_and_pending_writes(tmp_path):
    service = history(tmp_path)
    rec, entity, _ = record(service)
    for operation in ("one", "two", "one"):
        rec.history_context = service.context(rec.image_path, operation_id=operation)
        rec.annotation.plain_language.append(operation)
        rec.save_sidecar(force=True)
    with pytest.raises(HistoryError, match="interleaved"):
        service.operation_selection(entity, "one")
    with pytest.raises(HistoryError, match="No committed"):
        service.operation_selection(entity, "missing")
    current = rec.sidecar_path.read_bytes()
    service.store.prepare(entity, current, current.replace(b'original description', b'uncommitted'), operation_id="pending")
    with pytest.raises(HistoryError, match="recovery"):
        service.operation_selection(entity, "two")


def test_operation_selection_initial_baseline_and_comparison_scope(tmp_path):
    service = history(tmp_path)
    _, entity, after = record(service)
    selection = service.operation_selection(entity, "initial-batch", units=(RestoreUnit("record_absence"),))
    assert selection.base_version == after.version_id
    preview = service.preview_restore((selection,))
    comparison = service.compare_restore(preview)[0]
    assert comparison.proposed is None and not comparison.held
    with pytest.raises(HistoryError, match="scope"):
        service.compare_restore(replace(preview, scope_key="foreign"))
    with pytest.raises(HistoryError, match="choices"):
        service.compare_restore(preview, choices={entity.entity_id: "unknown"})


def test_seven_of_100_descriptions_restart_and_restore_restoration(tmp_path):
    service = history(tmp_path)
    records = [record(service, n) for n in range(100)]
    selected = records[:7]
    bases = {}
    for rec, entity, _ in records:
        rec.history_context = service.context(rec.image_path, operation_id="actual-100-image-batch")
        rec.annotation.plain_language = ["newer description"]
        rec.annotation.sdxl_tags = ["batch changed tag"]
        rec.save_sidecar(force=True)
        bases[entity.entity_id] = service.store.current_head(entity).version_id
    for rec, _, _ in selected:
        rec.history_context = service.context(rec.image_path, operation_id="later-disjoint-facts")
        rec.annotation.sdxl_tags = ["newer unrelated tag"]
        rec.save_sidecar(force=True)
    all_before = {str(rec.image_path): rec.sidecar_path.read_bytes() for rec, _, _ in records}
    assert all(json.loads(value)["plain_language"] == ["newer description"] for value in all_before.values())
    assert all(json.loads(all_before[str(rec.image_path)])["sdxl_tags"] == ["batch changed tag"] for rec, _, _ in records[7:])
    later = {entity.entity_id: service.store.query(entity).versions[0].version_id for _, entity, _ in selected}
    preview = service.preview_restore(tuple(RestoreSelection(entity, version.version_id, bases[entity.entity_id], mode="operation") for _, entity, version in selected))
    assert all(item.requires_choice and not item.held for item in preview.items)
    with pytest.raises(HistoryError, match="Choose"):
        service.apply_restore(preview, choices={})
    results = service.apply_restore(preview, choices={entity.entity_id: "historical" for _, entity, _ in selected})
    assert [r.status for r in results] == ["complete"] * 7
    for rec, _, _ in selected:
        after = json.loads(rec.sidecar_path.read_bytes())
        before = json.loads(all_before[str(rec.image_path)])
        assert after["plain_language"] == ["original description"]
        after["plain_language"] = before["plain_language"]
        assert after == before
    for rec, _, _ in records[7:]:
        assert rec.sidecar_path.read_bytes() == all_before[str(rec.image_path)]
    reopened = ImageKnowledgeHistory(HistoryStore(service.store.scope))
    restored = reopened.preview_restore(tuple((entity, later[entity.entity_id]) for _, entity, _ in selected))
    result = reopened.apply_restore(restored, choices={entity.entity_id: "historical" for _, entity, _ in selected})
    assert all(item.status == "complete" for item in result)
    assert all(ImageRecord(rec.image_path).caption == ["newer description"] for rec, _, _ in selected)
    assert all(reopened.store.query(entity).versions[0].restored_from == later[entity.entity_id] for _, entity, _ in selected)


def test_stale_or_fabricated_preview_cannot_write(tmp_path):
    service = history(tmp_path)
    rec, entity, original = record(service)
    rec.annotation.plain_language = ["newer"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, original.version_id),))
    bad = replace(preview, items=(replace(preview.items[0], proposed=b'{"arbitrary":"patch"}'),))
    before = rec.sidecar_path.read_bytes()
    result = service.apply_restore(bad, choices={entity.entity_id: "historical"})
    assert result[0].status == "held"
    assert rec.sidecar_path.read_bytes() == before
    rec.annotation.sdxl_tags.append("newest unrelated")
    rec.save_sidecar(force=True)
    newest = rec.sidecar_path.read_bytes()
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "held"
    assert rec.sidecar_path.read_bytes() == newest


def test_linked_context_change_holds_descriptions_without_changing_tags(tmp_path):
    service = history(tmp_path)
    rec, entity, original = record(service)
    rec.annotation.add_character(character_id="different-subject")
    rec.annotation.plain_language = ["new subject description"]
    rec.save_sidecar(force=True)
    before = rec.sidecar_path.read_bytes()
    preview = service.preview_restore(((entity, original.version_id),))
    assert any("characters" in reason for reason in preview.items[0].held)
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "held"
    assert rec.sidecar_path.read_bytes() == before


def test_cancel_preserves_completed_and_reports_remaining_exactly(tmp_path):
    service = history(tmp_path)
    values = [record(service, n) for n in range(3)]
    for rec, _, _ in values:
        rec.annotation.plain_language = ["later"]
        rec.save_sidecar(force=True)
    preview = service.preview_restore(tuple((entity, version.version_id) for _, entity, version in values))
    calls = iter((False, True, True))
    result = service.apply_restore(preview, choices={entity.entity_id: "historical" for _, entity, _ in values}, cancelled=lambda: next(calls))
    assert [item.status for item in result] == ["complete", "pending", "pending"]
    assert ImageRecord(values[0][0].image_path).caption == ["original description"]
    assert ImageRecord(values[1][0].image_path).caption == ["later"]


def test_known_description_decisions_restore_with_text_preserving_tag_decisions(tmp_path):
    service = history(tmp_path)
    rec, entity, _ = record(service)
    rec.annotation.source["finding_decisions"] = [{"kind": "description", "value": "old", "decision": "used_as_edited"}]
    rec.save_sidecar(force=True)
    original = service.store.query(entity).versions[0]
    rec.annotation.plain_language = ["newer"]
    rec.annotation.source["finding_decisions"] = [{"kind": "tag", "value": "newer tag", "decision": "rejected"}]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, original.version_id),))
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "complete"
    decisions = ImageRecord(rec.image_path).annotation.source["finding_decisions"]
    assert {item["kind"] for item in decisions} == {"tag", "description"}


def test_ordinary_restore_difference_is_distinct_from_later_overlap(tmp_path):
    service = history(tmp_path)
    rec, entity, old = record(service)
    rec.annotation.plain_language = ["first replacement"]
    rec.save_sidecar(force=True)
    base = service.store.current_head(entity)
    selection = RestoreSelection(entity, old.version_id, base.version_id, mode="operation")
    first = service.preview_restore((selection,)).items[0]
    assert first.requires_choice and not first.later_overlap
    rec.annotation.sdxl_tags.append("unrelated newer tag")
    rec.save_sidecar(force=True)
    unrelated = service.preview_restore((selection,)).items[0]
    assert not unrelated.later_overlap
    rec.annotation.plain_language = ["later replacement"]
    rec.save_sidecar(force=True)
    overlap = service.preview_restore((selection,)).items[0]
    assert overlap.later_overlap
    assert overlap.base == first.base and overlap.history_head != first.history_head


@pytest.mark.parametrize("description", [None, "missing"])
def test_missing_null_description_is_retained_but_not_silently_coerced(tmp_path, description):
    service = history(tmp_path)
    rec, entity, _ = record(service)
    raw = json.loads(rec.sidecar_path.read_bytes())
    if description == "missing":
        raw.pop("plain_language")
    else:
        raw["plain_language"] = None
    before = json.dumps(raw).encode()
    rec.sidecar_path.write_bytes(before)
    reopened = ImageRecord(rec.image_path, history_context=rec.history_context)
    reopened.annotation.plain_language = ["new value"]
    reopened.save_sidecar(force=True)
    target = service.store.query(entity).versions[1]
    assert service.store.payload(entity, target.snapshot) == before
    preview = service.preview_restore(((entity, target.version_id),))
    assert any("Canonical parsing" in reason for reason in preview.items[0].held)
    current = rec.sidecar_path.read_bytes()
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "held" and rec.sidecar_path.read_bytes() == current


def test_changed_linked_evidence_and_unknown_description_policy_are_held(tmp_path):
    from core import AIEvidence
    service = history(tmp_path)
    rec, entity, old = record(service)
    rec.annotation.ai_evidence.append(AIEvidence(kind="plain_language", plain_language="raw new observation", raw_output={"exact": "raw new observation"}))
    rec.annotation.source["future_description_policy"] = {"unknown": None}
    rec.annotation.plain_language = ["new"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, old.version_id),))
    assert any("AI evidence" in item for item in preview.items[0].held)
    assert any("future_description_policy" in item for item in preview.items[0].held)


def test_unsupported_future_schema_is_readable_as_exact_history_but_not_restorable(tmp_path):
    service = history(tmp_path)
    rec, entity, old = record(service)
    raw = json.loads(rec.sidecar_path.read_bytes())
    raw["schema_version"] += 100
    current = json.dumps(raw).encode()
    rec.sidecar_path.write_bytes(current)
    with pytest.raises(HistoryError, match="schema"):
        service.preview_restore(((entity, old.version_id),))
    assert rec.sidecar_path.read_bytes() == current


def test_aggregate_preview_budget_rejects_whole_selection_without_write(tmp_path, monkeypatch):
    import core.image_knowledge_history as module
    service = history(tmp_path)
    values = [record(service, number) for number in range(2)]
    before = [rec.sidecar_path.read_bytes() for rec, _, _ in values]
    first = service.preview_restore(((values[0][1], values[0][2].version_id),)).items[0]
    monkeypatch.setattr(module, "MAX_PREVIEW_BYTES", len(first.historical) + len(first.current) + len(first.proposed) + 10)
    with pytest.raises(HistoryError, match="aggregate byte budget"):
        service.preview_restore(tuple((entity, version.version_id) for _, entity, version in values))
    assert [rec.sidecar_path.read_bytes() for rec, _, _ in values] == before


def test_cancelled_preview_never_returns_a_partial_authorization(tmp_path):
    from core.image_knowledge_history import HistoryPreviewCancelled
    service = history(tmp_path)
    values = [record(service, number) for number in range(2)]
    before = [rec.sidecar_path.read_bytes() for rec, _, _ in values]
    calls = iter((False, False, False, False, True))
    with pytest.raises(HistoryPreviewCancelled, match="no partial"):
        service.preview_restore(tuple((entity, version.version_id) for _, entity, version in values), cancelled=lambda: next(calls))
    assert [rec.sidecar_path.read_bytes() for rec, _, _ in values] == before


def test_changed_source_attribution_holds_historical_description_decisions(tmp_path):
    service = history(tmp_path)
    rec, entity, _ = record(service)
    rec.annotation.source["finding_decisions"] = [{"kind": "description", "value": "original", "source_fingerprint": "old"}]
    rec.annotation.source["source_fingerprints"] = {"txt": {"sha256": "old"}}
    rec.save_sidecar(force=True)
    old = service.store.query(entity).versions[0]
    rec.annotation.source["source_fingerprints"] = {"txt": {"sha256": "new"}}
    rec.annotation.plain_language = ["new"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, old.version_id),))
    assert any("source attribution" in reason for reason in preview.items[0].held)


def test_restore_reports_interrupted_after_write_not_unchanged_hold(tmp_path, monkeypatch):
    service = history(tmp_path)
    rec, entity, old = record(service)
    rec.annotation.plain_language = ["new"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, old.version_id),))
    original_append = service.store.journal._append

    def fail_restore_commit(event):
        if event.get("event") == "version" and event.get("origin") == "restore":
            raise OSError("synthetic restore history failure")
        original_append(event)

    monkeypatch.setattr(service.store.journal, "_append", fail_restore_commit)
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "interrupted"
    assert ImageRecord(rec.image_path).caption == ["original description"]
    restarted = HistoryStore(service.store.scope)
    assert len(restarted.reconcile(entity)) == 1
    assert restarted.query(entity).versions[0].restored_from == old.version_id


def typed_history(tmp_path):
    from core import TagDatabase
    knowledge = TagDatabase(tmp_path / "knowledge.json")
    for value in ("blue", "red", "green", "later"):
        knowledge.add_known_tag(value, category="test")
    basic = history(tmp_path)
    return ImageKnowledgeHistory(basic.store, knowledge=knowledge)


def tagged_record(service):
    image = service.store.scope.library_root / "tags.png"
    image.write_bytes(b"synthetic tag image")
    context = service.context(image, operation_id="original")
    rec = ImageRecord(image, history_context=context)
    rec.annotation.sdxl_tags = ["blue", "green"]
    rec.annotation.plain_language = ["preserve description"]
    rec.annotation.extra_fields["future_raw"] = {"null": None, "exact": "unknown"}
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    return rec, context.entity, service.store.current_head(context.entity)


def test_typed_tag_restore_preserves_later_tags_and_all_unselected_facts(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.history_context = service.context(rec.image_path, operation_id="tag-batch")
    rec.annotation.sdxl_tags = ["red"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    after = service.store.current_head(entity)
    rec.history_context = service.context(rec.image_path, operation_id="later-work")
    rec.annotation.sdxl_tags.append("later")
    rec.annotation.plain_language = ["newer unrelated description"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    selection = RestoreSelection(entity, before.version_id, after.version_id, (RestoreUnit("tags"),), "operation")
    preview = service.preview_restore((selection,))
    assert not preview.items[0].held
    assert {change.unit.key for change in preview.items[0].changes} == {"blue", "green", "red"}
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == "complete"
    current = ImageRecord(rec.image_path)
    assert set(current.annotation.sdxl_tags) == {"blue", "green", "later"}
    assert current.caption == ["newer unrelated description"]
    assert current.annotation.extra_fields["future_raw"] == {"null": None, "exact": "unknown"}


def test_per_unit_choices_can_keep_one_tag_and_restore_another(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.annotation.sdxl_tags = ["red"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    after = service.store.current_head(entity)
    preview = service.preview_restore((RestoreSelection(entity, before.version_id, after.version_id, (RestoreUnit("tags"),), "operation"),))
    choices = {entity.entity_id + ":tags:blue": "historical", entity.entity_id + ":tags:green": "current", entity.entity_id + ":tags:red": "current"}
    assert service.apply_restore(preview, choices=choices)[0].status == "complete"
    assert set(ImageRecord(rec.image_path).annotation.sdxl_tags) == {"blue", "red"}
    assert service.store.current_head(entity).restored_units == ("tags:blue",)


def test_operation_scope_requires_real_after_version_and_ignores_unchanged_units(tmp_path):
    service = history(tmp_path)
    rec, entity, before = record(service)
    rec.history_context = service.context(rec.image_path, operation_id="tag-only")
    rec.annotation.sdxl_tags = ["changed tag"]
    rec.save_sidecar(force=True)
    after = service.store.current_head(entity)
    rec.history_context = service.context(rec.image_path, operation_id="later-description")
    rec.annotation.plain_language = ["later description"]
    rec.save_sidecar(force=True)
    with pytest.raises(HistoryError, match="exact after"):
        service.preview_restore((RestoreSelection(entity, before.version_id, mode="operation"),))
    preview = service.preview_restore((RestoreSelection(entity, before.version_id, after.version_id, mode="operation"),))
    assert not preview.items[0].requires_choice
    assert service.apply_restore(preview, choices={})[0].status == "kept-current"
    wrong_after = service.store.current_head(entity)
    with pytest.raises(HistoryError, match="proven operation"):
        service.preview_restore((RestoreSelection(entity, before.version_id, wrong_after.version_id, mode="operation"),))


def test_absence_exclusion_contradiction_requires_linked_tag_choice(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.annotation.sdxl_tags.remove("blue")
    rec.annotation.confirmed_absent = ["blue"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    absent = service.store.current_head(entity)
    preview = service.preview_restore((RestoreSelection(entity, before.version_id, absent.version_id, (RestoreUnit("absence"),), "operation"),))
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "complete"
    # Restoring only the historical absence into currently present blue is invalid.
    rec = ImageRecord(rec.image_path, history_context=rec.history_context)
    rec.annotation.sdxl_tags.append("blue")
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    preview = service.preview_restore((RestoreSelection(entity, absent.version_id, units=(RestoreUnit("absence"),)),))
    assert preview.items[0].held
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "held"


def test_current_knowledge_change_invalidates_preview_without_global_writes(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.annotation.sdxl_tags = ["red"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    preview = service.preview_restore((RestoreSelection(entity, before.version_id, units=(RestoreUnit("tags"),)),))
    before_bytes = rec.sidecar_path.read_bytes()
    removed = service.knowledge.find("blue")
    service.knowledge.removed_tag_ids.add(removed.id)
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "held"
    assert rec.sidecar_path.read_bytes() == before_bytes


def test_whole_record_restore_preserves_exact_unknown_raw_snapshot(tmp_path):
    service = history(tmp_path)
    rec, entity, old = record(service)
    expected = rec.sidecar_path.read_bytes()
    rec.annotation.plain_language = ["changed"]
    rec.annotation.extra_fields["future_field"] = {"unknown": ["newer"]}
    rec.save_sidecar(force=True)
    preview = service.preview_restore((RestoreSelection(entity, old.version_id, units=(RestoreUnit("record"),)),))
    assert not preview.items[0].held
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "complete"
    assert rec.sidecar_path.read_bytes() == expected


def test_absence_restore_and_restore_deletion_use_protected_snapshots(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, original = tagged_record(service)
    absence = service.store.query(entity).versions[-1]
    expected = rec.sidecar_path.read_bytes()
    preview = service.preview_restore((RestoreSelection(entity, absence.version_id, units=(RestoreUnit("record_absence"),)),))
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "complete"
    assert not rec.sidecar_path.exists()
    quarantines = list(rec.image_path.parent.glob("*.history-quarantine"))
    assert len(quarantines) == 1 and quarantines[0].read_bytes() == expected
    reopened = ImageKnowledgeHistory(HistoryStore(service.store.scope), knowledge=service.knowledge)
    preview = reopened.preview_restore((RestoreSelection(entity, original.version_id, units=(RestoreUnit("record"),)),))
    assert reopened.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "complete"
    assert rec.sidecar_path.read_bytes() == expected


def test_description_preview_never_serializes_unrelated_global_authority(tmp_path, monkeypatch):
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.annotation.plain_language = ["new"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    monkeypatch.setattr(service.knowledge, "_payload", lambda: pytest.fail("whole knowledge serialized"))
    monkeypatch.setattr(service.knowledge, "find", lambda *a, **k: pytest.fail("unrelated tag authority inspected"))
    assert service.preview_restore(((entity, before.version_id),)).items[0].requires_choice


def test_relevant_authority_budget_is_explicit_and_no_partial_preview(tmp_path, monkeypatch):
    import core.image_knowledge_history as module
    service = typed_history(tmp_path)
    rec, entity, before = tagged_record(service)
    rec.annotation.sdxl_tags = ["red"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    monkeypatch.setattr(module, "MAX_AUTHORITY_ITEMS", 1)
    with pytest.raises(HistoryError, match="authority.*item budget"):
        service.preview_restore((RestoreSelection(entity, before.version_id, units=(RestoreUnit("tags"),)),))


@pytest.mark.parametrize("ownership,expected", [("wrong", "held"), ("shared", "complete"), ("generic", "complete")])
def test_character_outfit_restoration_uses_canonical_relationships(tmp_path, ownership, expected):
    from core import CharacterDatabase
    service = history(tmp_path)
    characters = CharacterDatabase(tmp_path / "characters")
    one = characters.add_character("One")
    two = characters.add_character("Two")
    owners = {"wrong": [one.id], "shared": [one.id, two.id], "generic": []}[ownership]
    outfit = characters.add_outfit("Synthetic outfit", character_ids=owners)
    service.characters = characters
    rec, entity, _ = record(service)
    assignment = rec.annotation.add_character(character_id=two.id)
    assignment.outfit_ids = [outfit.id]
    rec.save_sidecar(force=True)
    historical = service.store.current_head(entity)
    rec.annotation.characters.clear()
    rec.save_sidecar(force=True)
    preview = service.preview_restore((RestoreSelection(entity, historical.version_id, units=(RestoreUnit("characters"),)),))
    result = service.apply_restore(preview, choices={entity.entity_id: "historical"})
    assert result[0].status == expected, result[0].message


def test_admission_guard_wraps_real_write_once_and_retirement_blocks_old_context(tmp_path):
    from contextlib import contextmanager
    service = history(tmp_path)
    admitted, events = [True], []

    @contextmanager
    def guard():
        if not admitted[0]:
            raise HistoryError("configuration retired")
        events.append("enter")
        yield
        events.append("exit")

    service.authority_guard = guard
    rec, entity, _ = record(service)
    events.clear()
    rec.annotation.plain_language = ["guarded"]
    rec.save_sidecar(force=True)
    assert events == ["enter", "exit"]
    current = rec.sidecar_path.read_bytes()
    admitted[0] = False
    rec.annotation.plain_language = ["forbidden old context"]
    with pytest.raises(HistoryError, match="retired"):
        rec.save_sidecar(force=True)
    assert rec.sidecar_path.read_bytes() == current


def test_object_context_restore_requires_valid_owner_and_tag_partition(tmp_path):
    service = typed_history(tmp_path)
    rec, entity, _ = tagged_record(service)
    red = service.knowledge.find("red")
    owner = rec.annotation.add_object(identity_tag_id=red.id, identity_tag="red")
    owner.tags = ["green"]
    view = rec.annotation.add_context(kind="reflected_in", owner_kind="object", owner_id=owner.id, owner_label="red")
    view.tags = ["blue"]
    rec.annotation.sdxl_tags = []
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    before = service.store.current_head(entity)
    rec.history_context = service.context(rec.image_path, operation_id="move-to-main")
    rec.annotation.objects.clear()
    rec.annotation.contexts.clear()
    rec.annotation.sdxl_tags = ["red", "green", "blue"]
    rec.annotation.plain_language = ["moved to main view"]
    rec.save_sidecar(force=True, knowledge=service.knowledge)
    after = service.store.current_head(entity)
    partial = service.preview_restore((RestoreSelection(entity, before.version_id, after.version_id, (RestoreUnit("contexts"),), "operation"),))
    assert partial.items[0].held
    complete = service.preview_restore((RestoreSelection(entity, before.version_id, after.version_id, (RestoreUnit("objects"), RestoreUnit("contexts"), RestoreUnit("tags"), RestoreUnit("descriptions")), "operation"),))
    assert not complete.items[0].held
    held_comparison = service.compare_restore(complete, choices={entity.entity_id + ":descriptions": "historical"})[0]
    assert held_comparison.held
    kept_comparison = service.compare_restore(complete, choices={})[0]
    assert not kept_comparison.held
    outcome = service.apply_restore(complete, choices={entity.entity_id: "historical"})[0]
    assert outcome.status == "complete", outcome.message
    restored = ImageRecord(rec.image_path).annotation
    assert restored.objects[0].id == owner.id
    assert restored.contexts[0].owner_id == owner.id
    assert restored.contexts[0].tags == ["blue"] and restored.sdxl_tags == []


def test_review_and_decision_units_preserve_raw_evidence_and_newer_text(tmp_path):
    from core import AIEvidence
    service = history(tmp_path)
    rec, entity, _ = record(service)
    evidence = AIEvidence(kind="plain_language", plain_language="model observation", raw_output={"unknown": [1, None]}, decisions={"plain_language": "accepted"})
    rec.annotation.ai_evidence.append(evidence)
    rec.annotation.review_status = "reviewed"
    rec.save_sidecar(force=True)
    before = service.store.current_head(entity)
    rec.history_context = service.context(rec.image_path, operation_id="review-decisions")
    rec.annotation.review_status = "needs_review"
    rec.annotation.ai_evidence[0].decisions["plain_language"] = "rejected"
    rec.save_sidecar(force=True)
    after = service.store.current_head(entity)
    rec.annotation.plain_language = ["newer unselected text"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore((RestoreSelection(entity, before.version_id, after.version_id, (RestoreUnit("review"), RestoreUnit("decisions")), "operation"),))
    assert not preview.items[0].held
    outcome = service.apply_restore(preview, choices={entity.entity_id: "historical"})[0]
    assert outcome.status == "complete", outcome.message
    restored = ImageRecord(rec.image_path).annotation
    assert restored.review_status == "reviewed"
    assert restored.ai_evidence[0].decisions["plain_language"] == "accepted"
    assert restored.ai_evidence[0].raw_output == {"unknown": [1, None]}
    assert restored.plain_language == ["newer unselected text"]


def test_preview_holds_pending_recovery_without_mutating_journal(tmp_path):
    service = history(tmp_path)
    rec, entity, old = record(service)
    before = rec.sidecar_path.read_bytes()
    value = json.loads(before)
    value["plain_language"] = ["prepared"]
    service.store.prepare(entity, before, json.dumps(value).encode(), operation_id="pending")
    journal = service.store.journal.path.read_bytes()
    with pytest.raises(HistoryError, match="recovery is pending"):
        service.preview_restore(((entity, old.version_id),))
    assert service.store.journal.path.read_bytes() == journal
    assert service.reconcile(entity)


def test_restore_guard_checks_retired_configuration_before_writing(tmp_path):
    from contextlib import contextmanager
    service = history(tmp_path)
    rec, entity, old = record(service)
    rec.annotation.plain_language = ["new"]
    rec.save_sidecar(force=True)
    preview = service.preview_restore(((entity, old.version_id),))
    before = rec.sidecar_path.read_bytes()

    @contextmanager
    def retired():
        raise HistoryError("configuration retired on disk")
        yield

    service.authority_guard = retired
    assert service.apply_restore(preview, choices={entity.entity_id: "historical"})[0].status == "held"
    assert rec.sidecar_path.read_bytes() == before
