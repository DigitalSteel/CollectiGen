from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from core.category_registry import CategoryRegistry
from core.conflict_rules import ConflictRuleEngine
from core.default_sync import load_effective_tag_defaults
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_evaluator import RelationshipEvaluator
from core.relationship_store import RelationshipStore
from core.relationship_workspace import RelationshipWorkspaceService
from core.scoped_constraint_projection import (
    CONFLICT_RULE_MEMBER_PROJECTION_SCHEMA_VERSION,
    LEGACY_INLINE_CONSTRAINT_COMPILER,
    SCOPED_CONSTRAINT_COMPATIBILITY_PROJECTION,
    publish_scoped_constraint_storage_authority,
    retire_shipped_conflict_rule_member_projection_payload,
    retire_shipped_scoped_constraint_projection_payload,
    scoped_constraint_compatibility_index,
    scoped_constraint_compatibility_payload,
    validate_shipped_conflict_rule_member_projections,
    validate_shipped_scoped_constraint_projections,
)
from core.tag_database import TagDatabase


DEFAULTS = Path("data/defaults")


def _effective_tags(tmp_path: Path) -> TagDatabase:
    effective = load_effective_tag_defaults(DEFAULTS)
    path = tmp_path / "tags.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": TagDatabase.SCHEMA_VERSION,
                "tags": list(effective.tags),
                "merge_rules": [],
                "removed_tag_ids": sorted(effective.removed_tag_ids),
                "merged_tag_ids": effective.merged_tag_ids,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return TagDatabase(path)


def _constraint(first, second, *, legacy_compiler: bool = False):
    details = [
        (
            "compatibility_projection",
            SCOPED_CONSTRAINT_COMPATIBILITY_PROJECTION,
        ),
    ]
    if legacy_compiler:
        details.append(("default_compiler", LEGACY_INLINE_CONSTRAINT_COMPILER))
    return KnowledgeRelationship(
        id="modifier.finish.dull-glossy.contrary",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", first.id, first.display),
            RelationshipEndpoint("tag", second.id, second.display),
        ),
        directed=False,
        scope="same_object",
        label="Contrary Surface Finishes",
        reviewed=True,
        details=tuple(details),
        layer="default",
    )


def test_projection_validation_requires_independent_canonical_authority(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    dull = tags.add_known_tag("dull", category="test")
    glossy = tags.add_known_tag("glossy", category="test")
    dull.conflicts = [glossy.id]

    with pytest.raises(ValueError, match="lack canonical scoped-constraint"):
        validate_shipped_scoped_constraint_projections(
            tags, (_constraint(dull, glossy, legacy_compiler=True),)
        )

    assert validate_shipped_scoped_constraint_projections(
        tags, (_constraint(dull, glossy),)
    ) == 1


def test_shipped_projection_retirement_is_schema_versioned_and_narrow():
    source = {
        "schema_version": 3,
        "future_top": {"keep": True},
        "tags": [
            {
                "id": "dull",
                "relations": {
                    "conflicts": ["glossy"],
                    "constraint_provenance": [{"target_id": "glossy"}],
                    "future_relation": {"keep": True},
                },
            }
        ],
    }

    retired = retire_shipped_scoped_constraint_projection_payload(source)

    assert retired["schema_version"] == 4
    assert retired["future_top"] == {"keep": True}
    assert retired["tags"][0]["relations"] == {
        "future_relation": {"keep": True}
    }
    assert source["tags"][0]["relations"]["conflicts"] == ["glossy"]


def test_conflict_rule_member_retirement_is_validated_and_narrow(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    short = tags.add_known_tag("short hair", category="test")
    very_short = tags.add_known_tag("very short hair", category="test")
    long = tags.add_known_tag("long hair", category="test")
    unrelated = tags.add_known_tag("unrelated", category="test")
    relationships = (
        KnowledgeRelationship(
            id="hair.very_short.specificity",
            kind="specificity",
            endpoints=(
                RelationshipEndpoint("tag", very_short.id, very_short.display),
                RelationshipEndpoint("tag", short.id, short.display),
            ),
            directed=True,
            scope="same_character",
        ),
        KnowledgeRelationship(
            id="hair.length.contrary",
            kind=SCOPED_CONSTRAINT,
            endpoints=(
                RelationshipEndpoint("tag", short.id, short.display),
                RelationshipEndpoint("tag", long.id, long.display),
            ),
            directed=False,
            scope="same_character",
        ),
    )
    source = {
        "schema_version": 2,
        "future_top": {"keep": True},
        "rules": [
            {
                "id": "hair_length",
                "label": "Hair length",
                "tags": ["very short hair", "short hair", "long hair"],
                "scope": "same_character",
                "relationship_id": "hair.length.contrary",
                "future_rule": {"keep": True},
            }
        ],
    }

    retired = retire_shipped_conflict_rule_member_projection_payload(
        source, tags, relationships,
    )

    assert retired["schema_version"] == (
        CONFLICT_RULE_MEMBER_PROJECTION_SCHEMA_VERSION
    )
    assert retired["future_top"] == {"keep": True}
    assert retired["rules"][0] == {
        "id": "hair_length",
        "label": "Hair length",
        "scope": "same_character",
        "relationship_id": "hair.length.contrary",
        "future_rule": {"keep": True},
    }
    assert source["rules"][0]["tags"] == [
        "very short hair", "short hair", "long hair",
    ]
    assert validate_shipped_conflict_rule_member_projections(
        retired, tags, relationships, require_retired=True,
    ) == 1

    stale = json.loads(json.dumps(source))
    stale["rules"][0]["tags"].append(unrelated.display)
    with pytest.raises(ValueError, match="exactly one canonical branch"):
        retire_shipped_conflict_rule_member_projection_payload(
            stale, tags, relationships,
        )


def test_mutable_storage_retires_only_represented_conflict_pairs(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    dull = tags.add_known_tag("dull", category="test")
    glossy = tags.add_known_tag("glossy", category="test")
    future = tags.add_known_tag("future finish", category="test")
    dull.conflicts = [glossy.id, future.id]
    dull.relation_extras["constraint_provenance"] = [
        {"target_id": glossy.id, "authority": "legacy"},
        {"target_id": future.id, "authority": "future"},
        "preserve-unknown-evidence",
    ]

    publish_scoped_constraint_storage_authority(
        tags, (_constraint(dull, glossy),),
    )
    payload = tags._payload()
    stored = next(item for item in payload["tags"] if item["id"] == dull.id)

    assert payload["schema_version"] == TagDatabase.SCHEMA_VERSION
    assert stored["relations"]["conflicts"] == [future.id]
    assert stored["relations"]["constraint_provenance"] == [
        {"target_id": future.id, "authority": "future"},
        "preserve-unknown-evidence",
    ]


def test_old_reader_conflict_view_distinguishes_represented_from_active(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    dull = tags.add_known_tag("dull", category="test")
    glossy = tags.add_known_tag("glossy", category="test")
    future = tags.add_known_tag("future finish", category="test")
    dull.conflicts = [glossy.id, future.id]
    dull.relation_extras["constraint_provenance"] = [
        {"target_id": glossy.id},
        {"target_id": future.id},
    ]
    active = _constraint(dull, glossy)

    index = scoped_constraint_compatibility_index((active,))
    assert index.represented_targets[dull.id] == (glossy.id,)
    assert index.active_targets[dull.id] == (glossy.id,)
    compatibility = scoped_constraint_compatibility_payload(
        dull, index=index,
    )
    assert compatibility["relations"]["conflicts"] == [future.id, glossy.id]
    assert compatibility["relations"]["constraint_provenance"] == [
        {"target_id": future.id}
    ]

    disabled_index = scoped_constraint_compatibility_index((
        replace(active, disabled=True),
    ))
    assert disabled_index.represented_targets[dull.id] == (glossy.id,)
    assert dull.id not in disabled_index.active_targets
    disabled = scoped_constraint_compatibility_payload(
        dull, index=disabled_index,
    )
    assert disabled["relations"]["conflicts"] == [future.id]

    unreviewed_index = scoped_constraint_compatibility_index((
        replace(active, reviewed=False),
    ))
    assert unreviewed_index.represented_targets[dull.id] == (glossy.id,)
    assert dull.id not in unreviewed_index.active_targets


def test_shipped_constraints_have_one_canonical_authority_and_no_projection(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    stored = RelationshipStore(DEFAULTS / "relationships.json")
    constraints = tuple(
        item
        for item in stored.relationships.values()
        if item.kind == SCOPED_CONSTRAINT
    )

    assert validate_shipped_scoped_constraint_projections(
        tags, stored.relationships.values()
    ) == 0
    assert all(not record.conflicts for record in tags.tags.values())
    assert all(
        "constraint_provenance" not in record.relation_extras
        for record in tags.tags.values()
    )
    assert len(constraints) == 61  # Ten reviewed feral/body-type branch pairs.
    assert not any(
        dict(item.details).get("default_compiler")
        == LEGACY_INLINE_CONSTRAINT_COMPILER
        for item in constraints
    )
    assert {
        "modifier.finish.dull-glossy.contrary",
        "modifier.finish.dull-shiny.contrary",
        "modifier.length.long-short.contrary",
        "modifier.size.large-small.contrary",
    }.issubset(stored.relationships)

    conflict_payload = json.loads(
        (DEFAULTS / "conflicts.json").read_text(encoding="utf-8")
    )
    assert conflict_payload["schema_version"] >= (
        CONFLICT_RULE_MEMBER_PROJECTION_SCHEMA_VERSION
    )
    assert all("tags" not in item for item in conflict_payload["rules"])
    assert validate_shipped_conflict_rule_member_projections(
        conflict_payload,
        tags,
        stored.relationships.values(),
        require_retired=True,
    ) == 28

    for name in (
        "foundation_tags.json",
        "community_tags.json",
        "promoted_tags.json",
    ):
        payload = json.loads((DEFAULTS / name).read_text(encoding="utf-8"))
        assert payload["schema_version"] >= 4
        assert all(
            "conflicts" not in item.get("relations", {})
            and "constraint_provenance" not in item.get("relations", {})
            for item in payload.get("tags", ())
        )

    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags,
        categories=CategoryRegistry(
            DEFAULTS / "categories.json", tmp_path / "categories.json"
        ),
        conflicts=ConflictRuleEngine.load(DEFAULTS / "conflicts.json"),
    )
    assessment = RelationshipWorkspaceService(
        DEFAULTS / "relationships.json", tmp_path / "relationships.json"
    ).assess_legacy_migration(legacy)
    assert assessment.legacy_total == 20_997
    assert assessment.already_represented == 20_997
    assert assessment.additions == ()


def test_contextual_constraints_and_two_tone_specificity_evaluate_by_scope(
    tmp_path,
):
    tags = _effective_tags(tmp_path)
    registry = KnowledgeRelationshipRegistry(
        RelationshipStore(DEFAULTS / "relationships.json").relationships.values(),
        tags=tags,
    )
    evaluator = RelationshipEvaluator(registry)

    assert evaluator.conflicts(("dull", "glossy"), scope="same_object")
    assert not evaluator.conflicts(("dull", "glossy"), scope="image")

    two_tone = tags.tags["two-tone"]
    assert two_tone.parent_id is None
    assert two_tone.conflicts == []
    projection = evaluator.keep_most_specific(
        ("multicolored", "two-tone"), scope="same_object"
    )
    assert projection.tag_ids == ("two-tone",)
    assert not projection.conflicts
