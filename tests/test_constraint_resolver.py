from __future__ import annotations

from core.constraint_resolver import EffectiveConstraintResolver
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_evaluator import RelationshipEvaluator
from core.tag_database import TagDatabase


def _knowledge(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    first = knowledge.add_known_tag("dull", category="test")
    second = knowledge.add_known_tag("iridescent", category="test")
    first.conflicts = [second.id]
    return knowledge, first, second


def _canonical(
    first,
    second,
    *,
    disabled=False,
    reviewed=True,
    scope="same_character",
):
    return KnowledgeRelationship(
        id="appearance.finish.contrary",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", first.id, first.display),
            RelationshipEndpoint("tag", second.id, second.display),
        ),
        directed=False,
        scope=scope,
        label="Contrary Surface Finishes",
        reviewed=reviewed,
        disabled=disabled,
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )


def _resolver(knowledge, relationship):
    registry = KnowledgeRelationshipRegistry([relationship], tags=knowledge)
    return EffectiveConstraintResolver(
        knowledge, RelationshipEvaluator(registry)
    )


def test_canonical_scope_supersedes_inline_pair_projection(tmp_path):
    knowledge, first, second = _knowledge(tmp_path)
    resolver = _resolver(knowledge, _canonical(first, second))

    assert not resolver.conflicts((first.id, second.id), scope="image")
    matches = resolver.conflicts(
        (first.id, second.id), scope="same_character"
    )

    assert len(matches) == 1
    assert matches[0].relationship_id == "appearance.finish.contrary"
    assert matches[0].tag_ids == (first.id, second.id)
    assert matches[0].authority == "canonical"


def test_disabled_canonical_authority_does_not_revive_inline_projection(tmp_path):
    knowledge, first, second = _knowledge(tmp_path)
    resolver = _resolver(
        knowledge,
        _canonical(first, second, disabled=True),
    )

    assert not resolver.conflicts((first.id, second.id), scope="image")
    assert not resolver.conflicts(
        (first.id, second.id), scope="same_character"
    )

    unreviewed = _resolver(
        knowledge,
        _canonical(first, second, reviewed=False),
    )
    assert not unreviewed.conflicts(
        (first.id, second.id), scope="same_character"
    )


def test_unrepresented_inline_pair_remains_a_symmetric_compatibility_view(tmp_path):
    knowledge, first, second = _knowledge(tmp_path)
    resolver = EffectiveConstraintResolver(
        knowledge,
        RelationshipEvaluator(KnowledgeRelationshipRegistry(tags=knowledge)),
    )

    forward = resolver.conflicts((first.id, second.id), scope="image")
    reverse = resolver.conflicts((second.id, first.id), scope="same_object")

    assert len(forward) == len(reverse) == 1
    assert forward[0].authority == reverse[0].authority == "compatibility"
    assert forward[0].relationship_id == reverse[0].relationship_id


def test_canonical_store_failure_does_not_fall_back_to_inline_pair(
    tmp_path,
    monkeypatch,
):
    knowledge, first, second = _knowledge(tmp_path)
    monkeypatch.setattr(
        "core.relationship_evaluator.active_relationship_evaluator",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ValueError("synthetic damaged relationship store")
        ),
    )
    resolver = EffectiveConstraintResolver.load(knowledge)

    assert "synthetic damaged relationship store" in resolver.relationship_error
    assert not resolver.conflicts((first.id, second.id), scope="image")


def test_targeted_compatibility_query_is_linear_in_present_tags(
    tmp_path,
    monkeypatch,
):
    knowledge = TagDatabase(tmp_path / "large-tags.json")
    target = knowledge.add_known_tag("target", category="test")
    present = [
        knowledge.add_known_tag(
            f"present {index}", category="test", rebuild_lookup=False,
        ).id
        for index in range(1000)
    ]
    knowledge._rebuild_lookup()
    resolver = EffectiveConstraintResolver(
        knowledge,
        RelationshipEvaluator(KnowledgeRelationshipRegistry(tags=knowledge)),
    )
    calls = []
    original = knowledge.legacy_conflict_ids
    monkeypatch.setattr(
        knowledge,
        "legacy_conflict_ids",
        lambda tag_id: calls.append(tag_id) or original(tag_id),
    )

    assert not resolver.conflicting_tag_ids(
        target.id,
        present,
        scope="image",
    )
    assert len(calls) <= 2 * len(present)
