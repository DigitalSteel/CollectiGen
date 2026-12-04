from __future__ import annotations

import json
import time

import pytest

from core.category_registry import CategoryRegistry
from core.default_sync import load_effective_tag_defaults
from core.knowledge_engine import FoundationKnowledge, SuggestionEngine
from core.paths import DEFAULTS_DIR
from core.pattern_registry import PatternRegistry
from core.relationship_store import RelationshipStore
from core.review_queue import ReviewTaskDatabase
from core.tag_broader_discovery import (
    TAG_BROADER_PROPOSAL_TASK_TYPE,
    TagBroaderDiscoveryService,
    TagBroaderReviewService,
)
from core.tag_database import TagDatabase,TagRecord
from core.tag_semantic_relationships import (
    TagCategoryAssignment,
    TagSemanticChange,
    TagSemanticRelationshipService,
    publish_tag_semantic_authority,
)
from core.tag_alias_relationships import publish_tag_alias_storage_authority


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def _stores(tmp_path, *, include_side=False):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    _write(defaults / "categories.json", {
        "schema_version": 2,
        "categories": [
            {"id": "scene", "name": "Scene"},
            {"id": "lighting", "name": "Lighting", "parent_id": "scene"},
            {"id": "other", "name": "Other"},
        ],
    })
    _write(defaults / "patterns.json", {
        "schema_version": 1,
        "patterns": [{
            "id": "common_lighting",
            "name": "Common lighting vocabulary",
            "regex": "(?:back|side)lighting",
            "category": "lighting",
            "confidence": 0.98,
            "concept_id": "light",
        }],
    })
    _write(defaults / "concepts.json", {
        "schema_version": 1,
        "concepts": [{
            "id": "light", "display": "light", "category": "lighting",
            "allowed_modifiers": [],
        }],
    })
    _write(defaults / "modifiers.json", {
        "schema_version": 1, "groups": {}, "group_priorities": {},
    })
    _write(defaults / "relationships.json", {
        "schema_version": 1, "relationships": [],
    })
    categories = CategoryRegistry(
        defaults / "categories.json", user / "categories.json",
    )
    tags = TagDatabase(user / "tags.json")
    tags.apply_category_ordering(categories)
    light = tags.add_known_tag("light", category="lighting")
    back = tags.add_known_tag("backlighting", category="lighting")
    side = (
        tags.add_known_tag("sidelighting", category="lighting")
        if include_side else None
    )
    unrelated = tags.add_known_tag("unrelated", category="other")
    tags.save()
    patterns = PatternRegistry(
        defaults / "patterns.json", user / "patterns.json",
    )
    foundation = FoundationKnowledge(
        defaults / "modifiers.json", defaults / "concepts.json",
    )
    engine = SuggestionEngine(foundation, patterns, tags)
    reviews = ReviewTaskDatabase(user / "tasks.json")
    discovery = TagBroaderDiscoveryService(
        tags, categories, engine,
        default_relationship_path=defaults / "relationships.json",
        user_relationship_path=user / "relationships.json",
    )
    review = TagBroaderReviewService(
        tags, categories, reviews, engine,
        default_relationship_path=defaults / "relationships.json",
        user_relationship_path=user / "relationships.json",
    )
    return {
        "defaults": defaults, "user": user, "categories": categories,
        "tags": tags, "light": light, "back": back, "side": side,
        "unrelated": unrelated, "patterns": patterns, "engine": engine,
        "reviews": reviews, "discovery": discovery, "review": review,
    }


def _queue(state):
    report = state["discovery"].discover()
    result = state["discovery"].queue(report, state["reviews"])
    return report, result, state["reviews"].tasks[result.task_ids[0]]


def test_discovery_is_report_only_and_explains_exact_pattern_path(tmp_path):
    state = _stores(tmp_path)
    before = {
        path: path.read_bytes() for path in (
            state["tags"].path,
            state["defaults"] / "relationships.json",
        )
    }

    report = state["discovery"].discover()

    assert len(report.candidates) == 1
    proposal = report.candidates[0]
    assert (proposal.tag_id, proposal.target_id) == (
        state["back"].id, state["light"].id,
    )
    assert proposal.pattern_id == "common_lighting"
    assert proposal.category_path == "Scene → Lighting"
    assert proposal.confidence == pytest.approx(0.98)
    assert report.processed_tags == 3 and report.bounded_tags == 0
    assert all(path.read_bytes() == payload for path, payload in before.items())


def test_discovery_excludes_existing_parent_and_coupled_category_change(tmp_path):
    state = _stores(tmp_path)
    semantic = TagSemanticRelationshipService(
        state["tags"],
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    )
    semantic.apply((TagSemanticChange(
        state["back"].id, parent_id=state["light"].id,
        kinds=("specificity",),
    ),))
    state["back"].category = "other"
    state["tags"].save()
    state["tags"].load()

    report = state["discovery"].discover()

    assert not report.candidates


def test_discovery_retains_category_change_as_held_exact_finding(tmp_path):
    state = _stores(tmp_path)
    state["back"].category = "other"
    state["tags"].save(); state["tags"].load()

    report = state["discovery"].discover()

    assert not report.candidates
    assert len(report.held_candidates) == 1
    held = report.held_candidates[0]
    assert held.tag_id == state["back"].id
    assert held.target_id == state["light"].id
    assert held.review_boundary == "category_change_required"
    assert held.proposed_category_id == "lighting"
    assert held.category_path == "Other"
    assert held.proposed_category_path == "Scene → Lighting"
    assert not held.independently_safe
    issue = next(item for item in report.issues if item.tag_id == held.tag_id)
    assert issue.reason == held.review_boundary
    assert "Other" in issue.detail and "Scene → Lighting" in issue.detail


def test_discovery_retains_out_of_path_target_as_held_exact_finding(tmp_path):
    state = _stores(tmp_path)
    state["light"].category = "other"
    state["tags"].save(); state["tags"].load()

    report = state["discovery"].discover()

    assert not report.candidates
    assert len(report.held_candidates) == 1
    held = report.held_candidates[0]
    assert held.review_boundary == "broader_target_outside_category_path"
    assert held.category_path == "Scene → Lighting"
    assert held.target_category_path == "Other"
    assert not state["discovery"].candidate_for_tag(held.tag_id)


def test_queue_requires_one_explicit_held_finding(tmp_path):
    state = _stores(tmp_path, include_side=True)
    state["back"].category = state["side"].category = "other"
    state["tags"].save(); state["tags"].load()
    report = state["discovery"].discover()
    held_keys = tuple(item.source_key for item in report.held_candidates)

    with pytest.raises(ValueError, match="exactly one held"):
        state["discovery"].queue(
            report, state["reviews"], allow_held=True,
        )
    with pytest.raises(ValueError, match="exactly one held"):
        state["discovery"].queue(
            report, state["reviews"],
            selected_source_keys=held_keys, allow_held=True,
        )

    queued = state["discovery"].queue(
        report, state["reviews"],
        selected_source_keys=(held_keys[0],), allow_held=True,
    )
    task = state["reviews"].tasks[queued.task_ids[0]]
    assert queued.queued == 1
    assert task.details["review_boundary"] == "category_change_required"
    assert task.details["proposed_category_id"] == "lighting"
    assert "Category-impact review" in task.description


def test_accept_held_category_change_is_atomic_and_verified(tmp_path):
    state = _stores(tmp_path)
    state["back"].category = "other"
    state["tags"].save(); state["tags"].load()
    report = state["discovery"].discover()
    held = report.held_candidates[0]
    queued = state["discovery"].queue(
        report, state["reviews"],
        selected_source_keys=(held.source_key,), allow_held=True,
    )

    result = state["review"].decide(queued.task_ids[0], "accepted")

    saved_tags = TagDatabase(state["tags"].path)
    saved_record = saved_tags.tags[held.tag_id]
    semantic = TagSemanticRelationshipService(
        saved_tags,
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    )
    manifest = json.loads((result.backup_directory / "recovery.json").read_text(
        encoding="utf-8",
    ))
    assert saved_record.category == "lighting"
    assert saved_record.ordering.group == "scene"
    assert semantic.effective_for_tag(held.tag_id).parent_id == held.target_id
    assert saved_record.parent_id is None
    assert manifest["category_assignments"] == [{
        "tag_id": held.tag_id, "category_id": "lighting",
    }]
    assert manifest["status"] == "complete"
    resolution = ReviewTaskDatabase(state["reviews"].path).tasks[
        queued.task_ids[0]
    ].details["resolution"]
    assert resolution["review_boundary"] == "category_change_required"
    assert resolution["image_knowledge_effect"] == "none"


def test_accept_out_of_path_target_keeps_source_category(tmp_path):
    state = _stores(tmp_path)
    state["light"].category = "other"
    state["tags"].save(); state["tags"].load()
    report = state["discovery"].discover()
    held = report.held_candidates[0]
    queued = state["discovery"].queue(
        report, state["reviews"],
        selected_source_keys=(held.source_key,), allow_held=True,
    )

    state["review"].decide(queued.task_ids[0], "accepted")

    saved_tags = TagDatabase(state["tags"].path)
    semantic = TagSemanticRelationshipService(
        saved_tags,
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    )
    assert saved_tags.tags[held.tag_id].category == "lighting"
    assert semantic.effective_for_tag(held.tag_id).parent_id == held.target_id


def test_rejection_is_durable_queue_only_and_reranks_related_questions(tmp_path):
    state = _stores(tmp_path)
    _report, queued, task = _queue(state)
    related = state["reviews"].add_task(
        task_type="new_tag", title="Review sidelighting", source_key="new:side",
        details={
            "tag": "sidelighting", "seen_count": 4,
            "suggestion": dict(state["engine"].suggest("sidelighting").__dict__),
        },
    )
    unrelated = state["reviews"].add_task(
        task_type="new_tag", title="Review cactus", source_key="new:cactus",
        details={"tag": "cactus", "seen_count": 2, "suggestion": {}},
    )
    state["reviews"].save()
    unrelated_before = unrelated.to_dict()
    tags_before = state["tags"].path.read_bytes()
    relationships = state["user"] / "relationships.json"
    relationships_before = relationships.read_bytes() if relationships.exists() else None

    result = state["review"].decide(task.id, "rejected")

    assert result.decision == "rejected"
    assert result.related_pending_reranked == 1
    assert state["reviews"].tasks[task.id].status == "ignored"
    assert "related_rerank" in state["reviews"].tasks[related.id].details
    assert state["reviews"].tasks[unrelated.id].to_dict() == unrelated_before
    assert state["tags"].path.read_bytes() == tags_before
    assert (relationships.read_bytes() if relationships.exists() else None) == relationships_before


def test_accept_writes_canonical_parent_and_verified_recovery_manifest(tmp_path):
    state = _stores(tmp_path)
    _report, _queued, task = _queue(state)
    related = state["reviews"].add_task(
        task_type="new_tag", title="Review sidelighting", source_key="new:side",
        details={
            "tag": "sidelighting", "seen_count": 4,
            "suggestion": dict(state["engine"].suggest("sidelighting").__dict__),
        },
    )
    unrelated = state["reviews"].add_task(
        task_type="other", title="Keep", source_key="keep",
    )
    state["reviews"].save()
    unrelated_before = unrelated.to_dict()

    result = state["review"].decide(task.id, "accepted")

    saved_tags = TagDatabase(state["tags"].path)
    semantic = TagSemanticRelationshipService(
        saved_tags,
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    )
    assert semantic.effective_for_tag(state["back"].id).parent_id == state["light"].id
    assert saved_tags.tags[state["back"].id].parent_id is None
    relationship = next(iter(RelationshipStore(
        state["user"] / "relationships.json",
    ).relationships.values()))
    assert relationship.source == "reviewed_local_discovery"
    assert "Common lighting vocabulary" in dict(relationship.details)["reason"]
    assert json.loads((result.backup_directory / "recovery.json").read_text(
        encoding="utf-8",
    ))["status"] == "complete"
    assert result.related_pending_reranked == 1
    assert state["reviews"].tasks[task.id].status == "resolved"
    assert "related_rerank" in state["reviews"].tasks[related.id].details
    assert state["reviews"].tasks[unrelated.id].to_dict() == unrelated_before


def test_decision_fails_closed_after_pattern_or_system_knowledge_change(tmp_path):
    state = _stores(tmp_path)
    _report, _queued, task = _queue(state)
    state["back"].notes = "A manually reviewed note changed."
    state["tags"].save_verified()

    with pytest.raises(RuntimeError, match="changed after this question"):
        state["review"].decide(task.id, "accepted")

    assert ReviewTaskDatabase(state["reviews"].path).tasks[task.id].status == "pending"
    assert not (state["user"] / "relationships.json").exists()


def test_interrupted_accept_recovers_from_canonical_parent_authority(tmp_path):
    state = _stores(tmp_path)
    _report, _queued, task = _queue(state)
    TagSemanticRelationshipService(
        state["tags"],
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    ).apply((TagSemanticChange(
        state["back"].id, parent_id=state["light"].id,
        kinds=("specificity",), source="reviewed_local_discovery",
    ),))
    task.status = "applying"
    task.details["resolution"] = {
        "decision": "accepted", "target_id": state["light"].id,
    }
    state["reviews"].save()

    recovered = state["review"].recover_interrupted()

    assert len(recovered) == 1 and recovered[0].recovered
    assert recovered[0].decision == "accepted"
    assert ReviewTaskDatabase(state["reviews"].path).tasks[task.id].status == "resolved"


def test_interrupted_held_accept_requires_category_and_parent_authority(tmp_path):
    state = _stores(tmp_path)
    state["back"].category = "other"
    state["tags"].save(); state["tags"].load()
    report = state["discovery"].discover()
    held = report.held_candidates[0]
    queued = state["discovery"].queue(
        report, state["reviews"],
        selected_source_keys=(held.source_key,), allow_held=True,
    )
    task = state["reviews"].tasks[queued.task_ids[0]]
    TagSemanticRelationshipService(
        state["tags"],
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    ).apply((TagSemanticChange(
        held.tag_id, parent_id=held.target_id,
        kinds=("specificity",), source="reviewed_local_discovery",
    ),))
    task.status = "applying"
    state["reviews"].save()

    first = state["review"].recover_interrupted()

    assert first[0].decision == "recovered_for_review"
    assert ReviewTaskDatabase(state["reviews"].path).tasks[task.id].status == "pending"

    state["tags"].load()
    TagSemanticRelationshipService(
        state["tags"],
        default_path=state["defaults"] / "relationships.json",
        user_path=state["user"] / "relationships.json",
    ).apply(
        (TagSemanticChange(
            held.tag_id, parent_id=held.target_id,
            kinds=("specificity",), source="reviewed_local_discovery",
        ),),
        category_assignments=(TagCategoryAssignment(
            held.tag_id,"lighting","scene",200,
            source="reviewed_local_discovery",
        ),),
    )
    task = state["reviews"].tasks[task.id]
    task.status = "applying"
    state["reviews"].save()

    second = state["review"].recover_interrupted()

    assert second[0].decision == "accepted"
    assert ReviewTaskDatabase(state["reviews"].path).tasks[task.id].status == "resolved"


def test_held_decision_fails_closed_after_category_authority_change(tmp_path):
    state = _stores(tmp_path)
    state["back"].category = "other"
    state["tags"].save(); state["tags"].load()
    report = state["discovery"].discover()
    held = report.held_candidates[0]
    queued = state["discovery"].queue(
        report, state["reviews"],
        selected_source_keys=(held.source_key,), allow_held=True,
    )
    category_path = state["defaults"] / "categories.json"
    payload = json.loads(category_path.read_text(encoding="utf-8"))
    payload["categories"][1]["description"] = "Changed after discovery."
    _write(category_path, payload)

    with pytest.raises(RuntimeError, match="changed after this question"):
        state["review"].decide(queued.task_ids[0], "accepted")

    saved = ReviewTaskDatabase(state["reviews"].path)
    assert saved.tasks[queued.task_ids[0]].status == "pending"
    assert TagDatabase(state["tags"].path).tags[held.tag_id].category == "other"


def test_evidence_refresh_supersedes_only_same_tag_pending_question(tmp_path):
    state = _stores(tmp_path)
    _report, first, _task = _queue(state)
    unrelated = state["reviews"].add_task(
        task_type=TAG_BROADER_PROPOSAL_TASK_TYPE,
        title="Other proposal", source_key="tag_broader:other:keep",
        details={"tag_id": state["unrelated"].id},
    )
    state["reviews"].save()
    unrelated_before = unrelated.to_dict()
    pattern = state["patterns"].patterns["common_lighting"]
    pattern.confidence = 0.99
    pattern.source = "user"
    state["patterns"].save_user()
    state["patterns"].load()

    report = state["discovery"].discover()
    second = state["discovery"].queue(report, state["reviews"])
    saved = ReviewTaskDatabase(state["reviews"].path)

    assert second.queued == 1 and second.superseded == 1
    assert saved.tasks[first.task_ids[0]].status == "resolved"
    assert saved.tasks[first.task_ids[0]].details["resolution"]["decision"] == "superseded_by_evidence_refresh"
    assert saved.tasks[second.task_ids[0]].status == "pending"
    assert saved.tasks[unrelated.id].to_dict() == unrelated_before


def test_queue_failure_restores_previous_review_store(monkeypatch, tmp_path):
    state = _stores(tmp_path)
    state["reviews"].add_task(
        task_type="other", title="Keep", source_key="keep",
    )
    state["reviews"].save()
    before = state["reviews"].path.read_bytes()
    report = state["discovery"].discover()
    monkeypatch.setattr(
        state["reviews"], "save",
        lambda: (_ for _ in ()).throw(OSError("synthetic queue failure")),
    )

    with pytest.raises(OSError, match="synthetic queue failure"):
        state["discovery"].queue(report, state["reviews"])

    assert state["reviews"].path.read_bytes() == before
    assert tuple(state["reviews"].tasks)[0]
    assert next(iter(state["reviews"].tasks.values())).source_key == "keep"


def test_discovery_bounds_large_tag_and_candidate_passes(monkeypatch, tmp_path):
    import core.tag_broader_discovery as module

    state = _stores(tmp_path, include_side=True)
    monkeypatch.setattr(module, "MAX_BROADER_DISCOVERY_TAGS", 3)
    monkeypatch.setattr(module, "MAX_BROADER_DISCOVERY_CANDIDATES", 1)

    report = state["discovery"].discover()

    assert report.processed_tags == 3
    assert report.bounded_tags == 1
    assert report.bounded_candidates == 1
    assert len(report.candidates) == 1
    assert {issue.reason for issue in report.issues} >= {
        "tag_scan_limit", "candidate_limit",
    }


def test_discovery_candidate_bound_includes_held_findings(monkeypatch,tmp_path):
    import core.tag_broader_discovery as module

    state=_stores(tmp_path,include_side=True)
    state["back"].category=state["side"].category="other"
    state["tags"].save(); state["tags"].load()
    monkeypatch.setattr(module,"MAX_BROADER_DISCOVERY_CANDIDATES",1)

    report=state["discovery"].discover()

    assert not report.candidates
    assert len(report.held_candidates)==1
    assert report.bounded_candidates==1
    assert any(issue.reason=="candidate_limit" for issue in report.issues)


def test_shipped_broader_tag_distribution_retains_ready_and_held_findings(
    tmp_path,
):
    effective=load_effective_tag_defaults(DEFAULTS_DIR)
    tags=TagDatabase(tmp_path/"tags.json")
    tags.tags={
        record.id:record
        for payload in effective.tags
        for record in (TagRecord.from_dict(dict(payload)),)
    }
    tags._rebuild_lookup()
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    relationships=tuple(RelationshipStore(
        DEFAULTS_DIR/"relationships.json",
    ).relationships.values())
    publish_tag_alias_storage_authority(tags,relationships)
    publish_tag_semantic_authority(tags,relationships)
    patterns=PatternRegistry(
        DEFAULTS_DIR/"patterns.json",tmp_path/"patterns.json",
    )
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    service=TagBroaderDiscoveryService(
        tags,categories,SuggestionEngine(foundation,patterns,tags),
        default_relationship_path=DEFAULTS_DIR/"relationships.json",
        user_relationship_path=tmp_path/"relationships.json",
    )

    started=time.perf_counter()
    report=service.discover()
    elapsed=time.perf_counter()-started

    assert [(item.tag,item.target) for item in report.candidates]==[
        ("streaked hair","hair"),
    ]
    assert len(report.held_candidates)==9
    assert sum(
        item.review_boundary=="category_change_required"
        for item in report.held_candidates
    )==7
    assert sum(
        item.review_boundary=="broader_target_outside_category_path"
        for item in report.held_candidates
    )==2
    # The reviewed crop-top guarantee was removed; discovery must hold it for review.
    assert any(item.tag=="crop top" and item.review_boundary=="category_change_required"
        for item in report.held_candidates)
    assert report.processed_tags==14_496
    assert elapsed<3.0
