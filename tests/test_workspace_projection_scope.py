from __future__ import annotations

import json
from pathlib import Path

from core import CategoryRegistry, CategoryWorkspaceSession, FoundationKnowledge, TagDatabase, TagRecord
from core.allowed_dimension_policy import publish_allowed_dimension_storage_authority
from core.knowledge_relationships import (
    ALLOWED_DIMENSION,
    MODIFIER_VALUE,
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.modifier_composition import publish_modifier_composition_storage_authority
from core.paths import DEFAULTS_DIR
from core.scoped_constraint_projection import publish_scoped_constraint_storage_authority


def test_category_structure_sort_preserves_casefold_and_id_tie_order():
    from types import SimpleNamespace
    from core.tag_order_workspace import prepare_category_structure_search_index

    records=[TagRecord(id=key,display=display,category='test') for key,display in (
        ('z','STRASSE'),('a','Straße'),('B','same'),('b','SAME'),('c','different'),
    )]
    session=SimpleNamespace(all_categories=lambda:(),all_tags=lambda:iter(records))
    tags=SimpleNamespace(identity_names=lambda record:(record.display,))
    expected=sorted(records,key=lambda record:(record.display.casefold(),record.id))
    for selected in (None,{'z','a','b'}):
        result=prepare_category_structure_search_index(session,tags,review_filter_tag_ids=selected)
        assert result[2]['test']==[record for record in expected if selected is None or record.id in selected]


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def _relationship_files(
    tmp_path: Path, relationships: tuple[KnowledgeRelationship, ...]
) -> tuple[Path, Path]:
    default_path = tmp_path / "default-relationships.json"
    user_path = tmp_path / "relationships.json"
    _write_json(
        default_path,
        {
            "schema_version": 2,
            "relationships": [item.to_dict() for item in relationships],
        },
    )
    _write_json(user_path, {"schema_version": 2, "relationships": []})
    return default_path, user_path


def _projection_fixture(tmp_path: Path, *, unrelated_count: int = 1):
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    foundation = FoundationKnowledge(
        DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json"
    )
    tags = TagDatabase(tmp_path / "tags.json")
    blue = tags.add_known_tag("scope blue", category="modifier_color")
    future = tags.add_known_tag("scope future", category="uncategorized")

    constraint_source = tags.add_known_tag(
        "scope constraint source", category="uncategorized"
    )
    constraint_target = tags.add_known_tag(
        "scope constraint target", category="uncategorized"
    )
    constraint_source.conflicts = [constraint_target.id, future.id]
    constraint_target.conflicts = [constraint_source.id, future.id]
    constraint_source.relation_extras["constraint_provenance"] = [
        {"target_id": constraint_target.id, "authority": "canonical"},
        {"target_id": future.id, "authority": "future"},
        "preserve-unknown-constraint-evidence",
    ]
    constraint_target.relation_extras["constraint_provenance"] = [
        {"target_id": constraint_source.id, "authority": "canonical"},
        {"target_id": future.id, "authority": "future"},
    ]

    modifier_only = tags.add_known_tag(
        "scope modifier only", category="clothing_tops"
    )
    modifier_only.attributes = [blue.id, "future_finish:matte"]
    modifier_only.allowed_modifier_groups = ["future_dimension"]
    modifier_only.relation_extras["modifier_value_provenance"] = {
        "modifier_color": {"authority": "canonical"},
        "future_finish": {"authority": "future"},
    }
    modifier_only.relation_extras["allowed_modifier_groups_provenance"] = {
        "authority": "future"
    }

    allowed_only = tags.add_known_tag(
        "scope allowed only", category="clothing_tops"
    )
    allowed_only.attributes = ["future_texture:woven"]
    allowed_only.allowed_modifier_groups = ["modifier_color", "future_dimension"]
    allowed_only.relation_extras["modifier_value_provenance"] = {
        "future_texture": {"authority": "future"}
    }
    allowed_only.relation_extras["allowed_modifier_groups_provenance"] = {
        "authority": "canonical"
    }

    both_owned = tags.add_known_tag("scope both owned", category="clothing_tops")
    both_owned.attributes = [blue.id, "future_material:glass"]
    both_owned.allowed_modifier_groups = ["modifier_color", "future_dimension"]
    both_owned.relation_extras["modifier_value_provenance"] = {
        "modifier_color": {"authority": "canonical"},
        "future_material": {"authority": "future"},
    }
    both_owned.relation_extras["allowed_modifier_groups_provenance"] = {
        "authority": "canonical"
    }

    unrelated_ids = []
    for index in range(unrelated_count):
        record = tags.add_known_tag(
            f"scope unrelated {index:05d}", category="uncategorized"
        )
        record.conflicts = [future.id]
        record.attributes = [f"future_attribute:{index}"]
        record.allowed_modifier_groups = [f"future_dimension:{index}"]
        record.relation_extras["constraint_provenance"] = [
            {"target_id": future.id, "authority": "future"},
            "preserve-unknown-constraint-evidence",
        ]
        record.relation_extras["modifier_value_provenance"] = {
            "future_attribute": {"authority": "future"}
        }
        record.relation_extras["allowed_modifier_groups_provenance"] = {
            "authority": "future"
        }
        unrelated_ids.append(record.id)

    tags.save()
    relationships = (
        KnowledgeRelationship(
            "scope.constraint",
            SCOPED_CONSTRAINT,
            (
                RelationshipEndpoint(
                    "tag", constraint_source.id, constraint_source.display
                ),
                RelationshipEndpoint(
                    "tag", constraint_target.id, constraint_target.display
                ),
            ),
            directed=False,
            details=(("compatibility_projection", "tag.relations.conflicts"),),
            source="synthetic",
            layer="default",
        ),
        KnowledgeRelationship(
            "scope.modifier-only",
            MODIFIER_VALUE,
            (
                RelationshipEndpoint("tag", modifier_only.id, modifier_only.display),
                RelationshipEndpoint("tag", blue.id, blue.display),
            ),
            directed=True,
            details=(("modifier_dimension_id", "modifier_color"),),
            source="synthetic",
            layer="default",
        ),
        KnowledgeRelationship(
            "scope.both-modifier",
            MODIFIER_VALUE,
            (
                RelationshipEndpoint("tag", both_owned.id, both_owned.display),
                RelationshipEndpoint("tag", blue.id, blue.display),
            ),
            directed=True,
            details=(("modifier_dimension_id", "modifier_color"),),
            source="synthetic",
            layer="default",
        ),
        KnowledgeRelationship(
            "scope.allowed-only",
            ALLOWED_DIMENSION,
            (
                RelationshipEndpoint("tag", allowed_only.id, allowed_only.display),
                RelationshipEndpoint(
                    "modifier_dimension", "modifier_color", "Color"
                ),
            ),
            directed=True,
            source="synthetic",
            layer="default",
        ),
        KnowledgeRelationship(
            "scope.both-allowed",
            ALLOWED_DIMENSION,
            (
                RelationshipEndpoint("tag", both_owned.id, both_owned.display),
                RelationshipEndpoint(
                    "modifier_dimension", "modifier_color", "Color"
                ),
            ),
            directed=True,
            source="synthetic",
            layer="default",
        ),
    )
    default_path, user_path = _relationship_files(tmp_path, relationships)
    records = {
        "constraint_source": constraint_source.id,
        "constraint_target": constraint_target.id,
        "modifier_only": modifier_only.id,
        "allowed_only": allowed_only.id,
        "both_owned": both_owned.id,
        "unrelated": unrelated_ids[0],
    }
    return (
        tags,
        categories,
        foundation,
        relationships,
        default_path,
        user_path,
        records,
        tuple(unrelated_ids),
    )


def _roundtrip_projection_oracle(
    tags: TagDatabase,
    categories: CategoryRegistry,
    foundation: FoundationKnowledge,
    relationships: tuple[KnowledgeRelationship, ...],
) -> dict[str, TagRecord]:
    oracle = TagDatabase(tags.path)
    publish_modifier_composition_storage_authority(
        oracle,
        relationships,
        categories=categories,
        foundation=foundation,
    )
    publish_allowed_dimension_storage_authority(oracle, relationships)
    publish_scoped_constraint_storage_authority(oracle, relationships)
    payload = oracle._payload()
    return {
        item["id"]: TagRecord.from_dict(item)
        for item in payload["tags"]
    }


def test_workspace_projection_scope_matches_full_roundtrip_and_preserves_unowned_fields(
    tmp_path,
):
    (
        tags,
        categories,
        foundation,
        relationships,
        default_path,
        user_path,
        ids,
        _,
    ) = _projection_fixture(tmp_path)
    oracle = _roundtrip_projection_oracle(
        tags, categories, foundation, relationships
    )

    session = CategoryWorkspaceSession(
        TagDatabase(tags.path),
        categories,
        default_relationship_path=default_path,
        user_relationship_path=user_path,
        foundation=foundation,
        publish_live_authority=False,
    )
    staged = session._state.tags

    assert {
        record_id: record.to_dict() for record_id, record in staged.items()
    } == {
        record_id: record.to_dict() for record_id, record in oracle.items()
    }
    source = staged[ids["constraint_source"]]
    assert source.conflicts == ["scope_future"]
    assert source.relation_extras["constraint_provenance"] == [
        {"target_id": "scope_future", "authority": "future"},
        "preserve-unknown-constraint-evidence",
    ]

    modifier_only = staged[ids["modifier_only"]]
    assert modifier_only.attributes == ["future_finish:matte"]
    assert modifier_only.allowed_modifier_groups == ["future_dimension"]
    assert modifier_only.relation_extras["modifier_value_provenance"] == {
        "future_finish": {"authority": "future"}
    }
    assert modifier_only.relation_extras[
        "allowed_modifier_groups_provenance"
    ] == {"authority": "future"}

    allowed_only = staged[ids["allowed_only"]]
    assert allowed_only.attributes == ["future_texture:woven"]
    assert allowed_only.allowed_modifier_groups is None
    assert allowed_only.relation_extras["modifier_value_provenance"] == {
        "future_texture": {"authority": "future"}
    }
    assert "allowed_modifier_groups_provenance" not in allowed_only.relation_extras

    both_owned = staged[ids["both_owned"]]
    assert both_owned.attributes == ["future_material:glass"]
    assert both_owned.allowed_modifier_groups is None
    assert both_owned.relation_extras["modifier_value_provenance"] == {
        "future_material": {"authority": "future"}
    }
    assert "allowed_modifier_groups_provenance" not in both_owned.relation_extras

    unrelated = staged[ids["unrelated"]]
    assert unrelated.to_dict() == TagDatabase(tags.path).tags[
        ids["unrelated"]
    ].to_dict()


def test_workspace_projection_refreshes_empty_authority_provenance_like_oracle(
    tmp_path,
):
    (
        tags,
        categories,
        foundation,
        relationships,
        default_path,
        user_path,
        ids,
        _,
    ) = _projection_fixture(tmp_path)
    authority_owners = (
        "constraint_source",
        "constraint_target",
        "modifier_only",
        "allowed_only",
        "both_owned",
    )
    for name in authority_owners:
        tags.tags[ids[name]].relation_extras = {}
    tags.save()
    oracle = _roundtrip_projection_oracle(
        tags, categories, foundation, relationships,
    )

    session = CategoryWorkspaceSession(
        TagDatabase(tags.path),
        categories,
        default_relationship_path=default_path,
        user_relationship_path=user_path,
        foundation=foundation,
        publish_live_authority=False,
    )

    assert {
        record_id: record.to_dict() for record_id, record in session._state.tags.items()
    } == {
        record_id: record.to_dict() for record_id, record in oracle.items()
    }


def test_generated_large_vocabulary_converts_only_canonical_projection_owners(
    tmp_path, monkeypatch
):
    (
        tags,
        categories,
        foundation,
        _,
        default_path,
        user_path,
        ids,
        unrelated_ids,
    ) = _projection_fixture(tmp_path, unrelated_count=2_000)
    loaded_tags = TagDatabase(tags.path)
    original_from_dict = TagRecord.from_dict.__func__
    converted_ids = []

    def counted_from_dict(cls, payload):
        converted_ids.append(str(payload.get("id") or ""))
        return original_from_dict(cls, payload)

    monkeypatch.setattr(TagRecord, "from_dict", classmethod(counted_from_dict))
    CategoryWorkspaceSession(
        loaded_tags,
        categories,
        default_relationship_path=default_path,
        user_relationship_path=user_path,
        foundation=foundation,
        publish_live_authority=False,
    )

    expected = {
        ids["constraint_source"],
        ids["constraint_target"],
        ids["modifier_only"],
        ids["allowed_only"],
        ids["both_owned"],
    }
    assert set(converted_ids) == expected
    assert len(converted_ids) == len(expected)
    assert not set(unrelated_ids).intersection(converted_ids)
