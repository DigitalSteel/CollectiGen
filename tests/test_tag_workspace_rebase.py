from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import CategoryRegistry, CategoryWorkspaceSession, FoundationKnowledge, PatternRegistry, TagDatabase, TagRecord
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.paths import DEFAULTS_DIR
from core.tag_record_save import TagRecordSaveRequest, save_tag_record
from core.tag_order_workspace import prepare_category_structure_search_index


def _write_relationships(
    path: Path, relationships: tuple[KnowledgeRelationship, ...] = ()
) -> None:
    path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "relationships": [item.to_dict() for item in relationships],
            }
        )
        + "\n",
        encoding="utf-8",
    )


def _workspace(tmp_path: Path, relationships=()):
    tmp_path.mkdir(parents=True, exist_ok=True)
    default_relationships = tmp_path / "default-relationships.json"
    user_relationships = tmp_path / "relationships.json"
    _write_relationships(default_relationships, tuple(relationships))
    _write_relationships(user_relationships)
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    tags = TagDatabase(tmp_path / "tags.json")
    baseline = tags.add_known_tag("rebase baseline", category="uncategorized")
    tags.save()
    session = CategoryWorkspaceSession(
        tags,
        categories,
        default_relationship_path=default_relationships,
        user_relationship_path=user_relationships,
        foundation=FoundationKnowledge(
            DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json"
        ),
        publish_live_authority=False,
    )
    return session, tags, categories, baseline


def _workspace_with_stale_construction_source(tmp_path: Path, source: str):
    tmp_path.mkdir(parents=True, exist_ok=True)
    category_default=tmp_path/"categories-default.json"
    category_user=tmp_path/"categories.json"
    pattern_default=tmp_path/"patterns-default.json"
    pattern_user=tmp_path/"patterns.json"
    modifiers=tmp_path/"modifiers.json"
    concepts=tmp_path/"concepts.json"
    category_default.write_bytes((DEFAULTS_DIR/"categories.json").read_bytes())
    category_user.write_text(
        json.dumps({"schema_version":6,"categories":[]})+"\n",
        encoding="utf-8",
    )
    pattern_default.write_bytes((DEFAULTS_DIR/"patterns.json").read_bytes())
    pattern_user.write_text(
        json.dumps({"schema_version":1,"patterns":[]})+"\n",
        encoding="utf-8",
    )
    modifiers.write_bytes((DEFAULTS_DIR/"modifiers.json").read_bytes())
    concepts.write_bytes((DEFAULTS_DIR/"concepts.json").read_bytes())
    categories=CategoryRegistry(category_default,category_user)
    patterns=PatternRegistry(pattern_default,pattern_user)
    foundation=FoundationKnowledge(modifiers,concepts)
    tags=TagDatabase(tmp_path/"tags.json")
    tags.add_known_tag(
        "stale construction baseline",category="uncategorized",
    )
    tags.save()
    default_relationships=tmp_path/"default-relationships.json"
    user_relationships=tmp_path/"relationships.json"
    _write_relationships(default_relationships)
    _write_relationships(user_relationships)
    stale_path={
        "tag":tags.path,
        "category_user":category_user,
        "category_default":category_default,
        "pattern_user":pattern_user,
        "pattern_default":pattern_default,
        "modifiers":modifiers,
        "concepts":concepts,
    }[source]
    stale_path.write_bytes(stale_path.read_bytes()+b" ")
    session=CategoryWorkspaceSession(
        tags,categories,patterns,
        default_relationship_path=default_relationships,
        user_relationship_path=user_relationships,
        foundation=foundation,
        publish_live_authority=False,
    )
    return session


def _verified_create(
    session: CategoryWorkspaceSession,
    *,
    stable_id: str = "verified_created",
):
    record = TagRecord(
        id=stable_id,
        display=stable_id.replace("_", " "),
        category="uncategorized",
        notes="Created through the verified single-record writer",
    )
    request = TagRecordSaveRequest(
        path=session.live_tags.path,
        expected_bytes=session.live_tags.path.read_bytes(),
        record_json=json.dumps(record.to_dict()),
        created=True,
    )
    result = save_tag_record(request)
    return record, request, result


def _state_payload(session: CategoryWorkspaceSession) -> dict:
    return {
        "categories": {
            key: value.to_dict() for key, value in session._state.categories.items()
        },
        "tags": {key: value.to_dict() for key, value in session._state.tags.items()},
        "disabled_default_ids": sorted(session._state.disabled_default_ids),
        "patterns": {
            key: value.to_dict() for key, value in session._state.patterns.items()
        },
        "removed_tag_ids": sorted(session._state.removed_tag_ids),
        "removed_tag_archives": {
            key: value.to_dict()
            for key, value in session._state.removed_tag_archives.items()
        },
        "merged_tag_ids": dict(session._state.merged_tag_ids),
        "relationships": {
            key: value.to_dict()
            for key, value in session._state.relationships.items()
        },
    }


def _structure_payload(session: CategoryWorkspaceSession) -> dict:
    (
        records,
        children,
        tags_by_category,
        paths,
        ancestors,
        category_haystacks,
        tag_haystacks,
    ) = prepare_category_structure_search_index(session, session.live_tags)
    return {
        "record_ids": tuple(sorted(records)),
        "children": {
            key: tuple(record.id for record in values)
            for key, values in children.items()
        },
        "tags_by_category": {
            key: tuple(record.id for record in values)
            for key, values in tags_by_category.items()
        },
        "paths": paths,
        "ancestors": ancestors,
        "category_haystacks": category_haystacks,
        "tag_haystacks": tag_haystacks,
    }


def test_verified_create_rebase_activates_once_and_preserves_edit_history_and_save(
    tmp_path,
):
    predecessor, live_tags, categories, baseline = _workspace(tmp_path)
    staged_baseline = predecessor._state.tags[baseline.id]
    assert staged_baseline is not live_tags.tags[baseline.id]
    created, request, result = _verified_create(predecessor)

    snapshot, candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    assert predecessor.ownership_state == "active"
    assert candidate.ownership_state == "prepared"
    assert candidate._state.tags[baseline.id] is staged_baseline
    assert created.id in candidate._state.tags
    assert created.id not in predecessor._state.tags
    assert candidate._state.tags is not predecessor._state.tags
    assert candidate._initial.tags is not predecessor._initial.tags
    assert {record.id for record in candidate.all_tags()} == set(
        candidate._state.tags
    )
    assert candidate.get("uncategorized") is not None

    _, full_reload = predecessor.prepare_detached_reload()
    assert _state_payload(candidate) == _state_payload(full_reload)

    for operation in (
        lambda: candidate.create_category("Prepared mutation"),
        candidate.undo,
        candidate.redo,
        candidate.reset,
        candidate.save,
    ):
        with pytest.raises(RuntimeError, match="snapshot is prepared"):
            operation()

    assert candidate.activate_verified_tag_rebase(predecessor, snapshot) is candidate
    assert candidate.ownership_state == "active"
    assert predecessor.ownership_state == "retired"
    assert predecessor._state.tags == predecessor._initial.tags == {}
    assert baseline.id in candidate._state.tags
    assert candidate._state.tags[baseline.id] is staged_baseline

    for operation in (
        predecessor.all_tags,
        predecessor.all_categories,
        lambda: predecessor.create_category("Retired mutation"),
        predecessor.undo,
        predecessor.redo,
        predecessor.reset,
        predecessor.save,
    ):
        with pytest.raises(RuntimeError, match="snapshot is retired"):
            operation()
    with pytest.raises(RuntimeError, match="Only a prepared"):
        candidate.activate_verified_tag_rebase(predecessor, snapshot)

    assert categories.get("appearance_body") is not None
    candidate.change_tag_categories((baseline.id,), "appearance_body")
    assert candidate._state.tags[baseline.id].category == "appearance_body"
    assert live_tags.tags[baseline.id].category == "uncategorized"
    assert candidate.undo()
    assert candidate._state.tags[baseline.id].category == "uncategorized"
    assert candidate.redo()
    candidate.save()
    restored = TagDatabase(live_tags.path)
    assert restored.tags[baseline.id].category == "appearance_body"
    assert restored.tags[created.id].notes == created.notes
    assert candidate.ownership_state == "active"
    assert candidate._reload_baseline == candidate.reload_source_snapshot()


def test_rebase_rejects_dirty_or_history_bearing_predecessor_without_writing(tmp_path):
    dirty, _, _, _ = _workspace(tmp_path / "dirty")
    dirty.create_category("Unsaved category")
    _, request, result = _verified_create(dirty, stable_id="dirty_create")
    saved_bytes = dirty.live_tags.path.read_bytes()
    assert dirty.prepare_verified_tag_rebase(request, result.saved_bytes) is None
    assert dirty.live_tags.path.read_bytes() == saved_bytes
    assert dirty.ownership_state == "active"

    history, _, _, _ = _workspace(tmp_path / "history")
    history.create_category("Undone category")
    assert history.undo() and not history.has_changes and history.can_redo
    _, request, result = _verified_create(history, stable_id="history_create")
    saved_bytes = history.live_tags.path.read_bytes()
    assert history.prepare_verified_tag_rebase(request, result.saved_bytes) is None
    assert history.live_tags.path.read_bytes() == saved_bytes
    assert history.ownership_state == "active"


def test_rebase_rejects_stale_verified_change_without_writing(tmp_path):
    predecessor, _, _, _ = _workspace(tmp_path)
    _, request, result = _verified_create(predecessor)
    stale_request = TagRecordSaveRequest(
        path=request.path,
        expected_bytes=b"stale-pre-save-authority",
        record_json=request.record_json,
        created=True,
    )
    saved_bytes = predecessor.live_tags.path.read_bytes()

    assert predecessor.prepare_verified_tag_rebase(
        stale_request, result.saved_bytes
    ) is None
    assert predecessor.live_tags.path.read_bytes() == saved_bytes
    assert predecessor.ownership_state == "active"


@pytest.mark.parametrize(
    "source",
    (
        "tag",
        "category_user",
        "category_default",
        "pattern_user",
        "pattern_default",
        "modifiers",
        "concepts",
    ),
)
def test_rebase_requires_current_loaded_source_receipts(tmp_path, source):
    predecessor=_workspace_with_stale_construction_source(tmp_path,source)
    assert predecessor._reload_baseline is None
    _,request,result=_verified_create(
        predecessor,stable_id=f"created_after_stale_{source}",
    )
    exact_saved_bytes=predecessor.live_tags.path.read_bytes()

    assert predecessor.prepare_verified_tag_rebase(
        request,result.saved_bytes,
    ) is None
    assert predecessor.ownership_state=="active"
    assert predecessor.live_tags.path.read_bytes()==exact_saved_bytes


def test_activation_rejects_changed_source_and_consumes_failed_candidate(tmp_path):
    predecessor, _, categories, _ = _workspace(tmp_path)
    _, request, result = _verified_create(predecessor)
    snapshot, candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    categories.user_path.write_text(
        json.dumps({"schema_version": 6, "categories": []}) + "\n",
        encoding="utf-8",
    )
    exact_files = {
        path: path.read_bytes()
        for path in (predecessor.live_tags.path, categories.user_path)
    }

    with pytest.raises(RuntimeError, match="System Knowledge changed"):
        candidate.activate_verified_tag_rebase(predecessor, snapshot)

    assert candidate.ownership_state == "retired"
    assert predecessor.ownership_state == "active"
    assert candidate._state.tags == {}
    assert all(path.read_bytes() == value for path, value in exact_files.items())
    with pytest.raises(RuntimeError, match="Only a prepared"):
        candidate.activate_verified_tag_rebase(predecessor, snapshot)


def test_activation_rejects_changed_predecessor_state_without_touching_source(tmp_path):
    predecessor, _, _, _ = _workspace(tmp_path)
    _, request, result = _verified_create(predecessor)
    snapshot, candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    saved_bytes = predecessor.live_tags.path.read_bytes()
    predecessor.create_category("Concurrent staged category")

    with pytest.raises(RuntimeError, match="predecessor changed"):
        candidate.activate_verified_tag_rebase(predecessor, snapshot)

    assert candidate.ownership_state == "retired"
    assert predecessor.ownership_state == "active"
    assert predecessor.has_changes
    assert predecessor.live_tags.path.read_bytes() == saved_bytes


def test_prepare_rejects_interleaved_predecessor_mutation(monkeypatch, tmp_path):
    predecessor, _, _, _ = _workspace(tmp_path)
    _, request, result = _verified_create(predecessor)
    saved_bytes = predecessor.live_tags.path.read_bytes()
    original_snapshot = CategoryWorkspaceSession._snapshot
    interleaved = False

    def _interleaving_snapshot(state):
        nonlocal interleaved
        snapshot = original_snapshot(state)
        if not interleaved and state is predecessor._state:
            interleaved = True
            predecessor.create_category("Concurrent prepare mutation")
        return snapshot

    monkeypatch.setattr(
        CategoryWorkspaceSession,
        "_snapshot",
        staticmethod(_interleaving_snapshot),
    )

    assert predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    ) is None
    assert interleaved
    assert predecessor.ownership_state == "active"
    assert predecessor.has_changes
    assert predecessor.live_tags.path.read_bytes() == saved_bytes


def test_activation_rejects_changed_candidate_and_consumes_it(tmp_path):
    predecessor, _, _, _ = _workspace(tmp_path)
    _, request, result = _verified_create(predecessor)
    snapshot, candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    saved_bytes = predecessor.live_tags.path.read_bytes()
    candidate._state.changed = True

    with pytest.raises(RuntimeError, match="prepared Tag rebase changed"):
        candidate.activate_verified_tag_rebase(predecessor, snapshot)

    assert candidate.ownership_state == "retired"
    assert predecessor.ownership_state == "active"
    assert predecessor.live_tags.path.read_bytes() == saved_bytes


def test_activation_rejects_wrong_snapshot_and_wrong_predecessor(tmp_path):
    predecessor, _, _, _ = _workspace(tmp_path / "first")
    other, _, _, _ = _workspace(tmp_path / "other")
    _, request, result = _verified_create(predecessor)
    snapshot, wrong_owner_candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    saved_bytes = predecessor.live_tags.path.read_bytes()

    with pytest.raises(RuntimeError, match="predecessor does not match"):
        wrong_owner_candidate.activate_verified_tag_rebase(other, snapshot)
    assert wrong_owner_candidate.ownership_state == "retired"
    assert predecessor.ownership_state == other.ownership_state == "active"
    assert predecessor.live_tags.path.read_bytes() == saved_bytes

    snapshot, wrong_snapshot_candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    wrong_snapshot = (*snapshot[:-1], b"not-the-checked-source")
    with pytest.raises(RuntimeError, match="checked source snapshot"):
        wrong_snapshot_candidate.activate_verified_tag_rebase(
            predecessor, wrong_snapshot
        )
    assert wrong_snapshot_candidate.ownership_state == "retired"
    assert predecessor.ownership_state == "active"
    assert predecessor.live_tags.path.read_bytes() == saved_bytes


def test_rebase_falls_back_when_created_id_is_a_canonical_endpoint(tmp_path):
    future_id = "verified_created"
    relationship = KnowledgeRelationship(
        "constraint.future-endpoint",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", "rebase_baseline", "rebase baseline"),
            RelationshipEndpoint("tag", future_id, "verified created"),
        ),
        directed=False,
        details=(("compatibility_projection", "tag.relations.conflicts"),),
        source="synthetic",
        layer="default",
    )
    predecessor, _, _, _ = _workspace(tmp_path, (relationship,))
    _, request, result = _verified_create(predecessor, stable_id=future_id)
    saved_bytes = predecessor.live_tags.path.read_bytes()

    assert predecessor.prepare_verified_tag_rebase(request, result.saved_bytes) is None
    assert predecessor.ownership_state == "active"
    assert predecessor.live_tags.path.read_bytes() == saved_bytes


def test_complex_created_tag_matches_full_reload_state_and_derived_outputs(tmp_path):
    predecessor, live_tags, categories, baseline = _workspace(tmp_path)
    category = categories.get("appearance_body")
    assert category is not None
    created = TagRecord(
        id="complex_body_anchor",
        display=category.name,
        category=category.id,
        aliases=["complex body alias", "future body wording"],
        parent_id=baseline.id,
        attributes=["future_modifier_value"],
        implies=[baseline.id],
        conflicts=[baseline.id, "future_conflict_target"],
        allowed_modifier_groups=["color", "future_dimension"],
        notes="Complex verified-create oracle",
        provenance=[
            {
                "source": "synthetic_review",
                "nested_future_evidence": {
                    "provider": "fixture",
                    "values": ["one", {"two": 2}],
                },
            }
        ],
        extras={
            "future_record_envelope": {
                "schema": 17,
                "payload": {"preserve": [True, None, "exact"]},
            }
        },
        relation_extras={
            "parent_provenance": {
                "source": "synthetic_review",
                "future": {"confidence": 0.75},
            },
            "modifier_value_provenance": [
                {
                    "value_id": "future_modifier_value",
                    "future": {"review": ["kept"]},
                }
            ],
            "constraint_provenance": {
                baseline.id: {"source": "synthetic_review", "future": [1, 2]},
            },
            "future_relation_envelope": {"nested": {"preserve": "verbatim"}},
        },
    )
    request = TagRecordSaveRequest(
        path=live_tags.path,
        expected_bytes=live_tags.path.read_bytes(),
        record_json=json.dumps(created.to_dict()),
        created=True,
    )
    result = save_tag_record(request)
    exact_saved_bytes = live_tags.path.read_bytes()
    assert exact_saved_bytes == result.saved_bytes

    # Match application adoption: the verified worker authority replaces the
    # shared live database in place before the workspace refresh is prepared.
    verified_live = TagDatabase(live_tags.path)
    verified_live.apply_category_ordering(categories)
    live_tags.__dict__.update(verified_live.__dict__)

    snapshot, candidate = predecessor.prepare_verified_tag_rebase(
        request, result.saved_bytes
    )
    oracle_snapshot, full_reload = predecessor.prepare_detached_reload()
    assert snapshot == oracle_snapshot
    assert _state_payload(candidate) == _state_payload(full_reload)

    candidate_record = candidate._state.tags[created.id]
    oracle_record = full_reload._state.tags[created.id]
    assert candidate_record is not live_tags.tags[created.id]
    assert candidate_record.to_dict() == oracle_record.to_dict()
    assert candidate_record.extras == created.extras
    assert candidate_record.relation_extras == created.relation_extras
    assert candidate.live_tags.identity_names(candidate_record) == (
        full_reload.live_tags.identity_names(oracle_record)
    )
    assert candidate.exact_category_anchor_ids() == (
        full_reload.exact_category_anchor_ids()
    )
    assert candidate.exact_category_anchor_ids()[category.id] == created.id
    assert candidate.effective_base_tag(category.id) == (
        full_reload.effective_base_tag(category.id)
    )
    candidate_relationships = candidate._effective_relationships()
    oracle_relationships = full_reload._effective_relationships()
    assert candidate._tag_compatibility_payload(
        candidate_record,
        candidate_relationships,
        tags=candidate._state.tags,
    ) == full_reload._tag_compatibility_payload(
        oracle_record,
        oracle_relationships,
        tags=full_reload._state.tags,
    )
    assert _structure_payload(candidate) == _structure_payload(full_reload)
    assert live_tags.path.read_bytes() == exact_saved_bytes

    candidate.activate_verified_tag_rebase(predecessor, snapshot)
    assert live_tags.path.read_bytes() == exact_saved_bytes
