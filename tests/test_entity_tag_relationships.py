from __future__ import annotations

import json

from core import CharacterDatabase
from core.entity_tag_relationships import (
    EntityTagChange,
    effective_entity_tag_link,
    entity_tag_relationship_index,
    stage_entity_tag_changes,
)
from core.knowledge_relationships import (
    ENTITY_TAG,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore


def _relationship(
    relationship_id: str,
    entity_id: str,
    tag_id: str,
    *,
    reviewed: bool = True,
    disabled: bool = False,
) -> KnowledgeRelationship:
    return KnowledgeRelationship(
        id=relationship_id,
        kind=ENTITY_TAG,
        endpoints=(
            RelationshipEndpoint("character", entity_id, "Example Hero"),
            RelationshipEndpoint("tag", tag_id, tag_id),
        ),
        reviewed=reviewed,
        disabled=disabled,
        source="test",
        layer="user",
    )


def _write_store(path, relationships) -> None:
    store = RelationshipStore(path)
    store.replace(relationships)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(store.payload()) + "\n", encoding="utf-8")


def test_canonical_entity_tag_overrides_stale_compatibility_projection(tmp_path):
    user = tmp_path / "user"
    database = CharacterDatabase(user)
    character = database.add_character(
        "Example Hero",
        knowledge_tag={"status": "reviewed", "tag_id": "stale_tag", "basis": "legacy"},
    )
    _write_store(
        user / "relationships.json",
        (_relationship("canonical_link", character.id, "canonical_tag"),),
    )

    reloaded = CharacterDatabase(user)
    link = reloaded.entity_tag_link("character", character.id)

    assert link.represented is True
    assert link.relationship_ids == ("canonical_link",)
    assert reloaded.entity_tag_id("character", character.id) == "canonical_tag"
    assert reloaded.effective_knowledge_tag("character", character.id)["tag_id"] == "canonical_tag"
    assert reloaded.characters[character.id].knowledge_tag["tag_id"] == "stale_tag"


def test_canonical_disabled_unreviewed_and_conflicting_links_fail_closed(tmp_path):
    user = tmp_path / "user"
    database = CharacterDatabase(user)
    character = database.add_character(
        "Example Hero",
        knowledge_tag={"status": "reviewed", "tag_id": "stale_tag"},
    )
    for relationships, expected_status in (
        ((_relationship("disabled", character.id, "disabled_tag", disabled=True),), None),
        ((_relationship("unreviewed", character.id, "unreviewed_tag", reviewed=False),), None),
        ((
            _relationship("first", character.id, "first_tag"),
            _relationship("second", character.id, "second_tag"),
        ), "canonical_conflict"),
    ):
        _write_store(user / "relationships.json", relationships)
        reloaded = CharacterDatabase(user)
        link = reloaded.effective_knowledge_tag("character", character.id)
        assert reloaded.entity_tag_id("character", character.id) == ""
        assert link.get("tag_id", "") == ""
        assert link.get("status") == expected_status


def test_entity_tag_staging_reuses_one_record_and_disables_competing_defaults(tmp_path):
    default_path = tmp_path / "defaults" / "relationships.json"
    user_path = tmp_path / "user" / "relationships.json"
    _write_store(
        default_path,
        (
            _relationship("default_first", "hero", "old_tag"),
            _relationship("default_second", "hero", "other_tag"),
        ),
    )

    payload, changed_ids = stage_entity_tag_changes(
        default_path,
        user_path,
        (
            EntityTagChange(
                "character",
                "hero",
                "reviewed_tag",
                "Example Hero",
                "Reviewed Tag",
                source="character_tag_bridge",
                basis="manual_review",
            ),
        ),
    )
    user_path.parent.mkdir(parents=True, exist_ok=True)
    user_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    user_store = RelationshipStore(user_path)
    effective = dict(RelationshipStore(default_path).relationships)
    effective.update(user_store.relationships)
    link = effective_entity_tag_link(
        "character",
        "hero",
        {"status": "reviewed", "tag_id": "stale_tag"},
        entity_tag_relationship_index(effective.values()),
    )

    assert set(changed_ids) == {"default_first", "default_second"}
    assert link.tag_id == "reviewed_tag" and link.conflicting is False
    assert user_store.relationships["default_second"].disabled is True
    assert dict(user_store.relationships["default_first"].details)["compatibility_projection"] == "character.knowledge_tag"


def test_entity_tag_index_is_one_pass_and_supports_twenty_thousand_records():
    relationships = tuple(
        _relationship(f"link_{index}", f"character_{index}", f"tag_{index}")
        for index in range(20_000)
    )

    index = entity_tag_relationship_index(relationships)

    assert len(index) == 20_000
    assert effective_entity_tag_link(
        "character", "character_19999", {}, index,
    ).tag_id == "tag_19999"
