from __future__ import annotations

import json

from core import CharacterDatabase
from core.character_relationships import (
    CharacterRelationshipChange,
    character_relationship_index,
    effective_character_relationship,
    stage_character_relationship_changes,
)
from core.knowledge_relationships import (
    ASSOCIATED_CHARACTER,
    CHARACTER_SOURCE,
    VERSION_OF,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore


def _relationship(
    relationship_id: str,
    kind: str,
    source_kind: str,
    source_id: str,
    target_kind: str,
    target_id: str,
    *,
    reviewed: bool = True,
    disabled: bool = False,
    details=(),
    extras=None,
) -> KnowledgeRelationship:
    return KnowledgeRelationship(
        id=relationship_id,
        kind=kind,
        endpoints=(
            RelationshipEndpoint(source_kind,source_id,source_id),
            RelationshipEndpoint(target_kind,target_id,target_id),
        ),
        reviewed=reviewed,
        disabled=disabled,
        source="test",
        layer="user",
        details=tuple(details),
        extras=dict(extras or {}),
    )


def _write_store(path,relationships,*,marker="") -> None:
    store=RelationshipStore(path)
    store.replace(relationships)
    if marker:
        store.extras["future_store_field"]={"marker":marker}
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(store.payload())+"\n",encoding="utf-8")


def test_canonical_character_relationships_override_stale_compatibility():
    relationships=(
        _relationship(
            "source","character_source","character","hero",
            "character_source","canonical_work",
        ),
        _relationship(
            "owner_a","associated_character","outfit","uniform",
            "character","hero_a",
        ),
        _relationship(
            "owner_b","associated_character","outfit","uniform",
            "character","hero_b",
        ),
        _relationship(
            "version","version_of","character","hero_form",
            "character","hero_base",details=(("variant_type","form"),),
        ),
    )
    index=character_relationship_index(relationships)

    assert effective_character_relationship(
        CHARACTER_SOURCE,"character","hero",("stale_work",),index,
    ).target_id=="canonical_work"
    assert effective_character_relationship(
        ASSOCIATED_CHARACTER,"outfit","uniform",("legacy_owner",),index,
    ).target_ids==("hero_a","hero_b")
    version=effective_character_relationship(
        VERSION_OF,"character","hero_form",("legacy_base",),index,
    )
    assert version.target_id=="hero_base"
    assert version.details["variant_type"]=="form"


def test_character_database_consumers_use_canonical_cross_entity_authority(tmp_path):
    database=CharacterDatabase(tmp_path/"knowledge")
    old_source=database.add_series("Old Work")
    new_source=database.add_series("New Work")
    old_base=database.add_character("Old Base",series_id=old_source.id)
    new_base=database.add_character("New Base",series_id=new_source.id)
    variant=database.add_character("Alternate Hero",series_id=old_source.id)
    old_owner=database.add_character("Old Owner",series_id=old_source.id)
    new_owner=database.add_character("New Owner",series_id=new_source.id)
    outfit=database.add_outfit(
        "Example Outfit",series_id=old_source.id,character_ids=[old_owner.id],
    )
    variant.base_character_id=old_base.id
    variant.variant_type="form"
    database.save()
    _write_store(database.relationship_path,(
        _relationship(
            "source",CHARACTER_SOURCE,"character",variant.id,
            "character_source",new_source.id,
        ),
        _relationship(
            "outfit_source",CHARACTER_SOURCE,"outfit",outfit.id,
            "character_source",new_source.id,
        ),
        _relationship(
            "owner",ASSOCIATED_CHARACTER,"outfit",outfit.id,
            "character",new_owner.id,
        ),
        _relationship(
            "version",VERSION_OF,"character",variant.id,
            "character",new_base.id,details=(("variant_type","class_variant"),),
        ),
    ))

    reloaded=CharacterDatabase(database.data_dir)

    assert reloaded.character_source_id("character",variant.id)==new_source.id
    assert reloaded.character_source_id("outfit",outfit.id)==new_source.id
    assert reloaded.associated_character_ids(outfit.id)==(new_owner.id,)
    assert reloaded.outfit_ids_for_character(new_owner.id)==(outfit.id,)
    assert reloaded.outfit_ids_for_character(old_owner.id)==()
    assert reloaded.version_of(variant.id)==(new_base.id,"class_variant")
    assert "New Work" in reloaded.character_label(variant.id)


def test_disabled_unreviewed_and_conflicting_single_relationships_fail_closed():
    for relationship in (
        _relationship(
            "disabled",CHARACTER_SOURCE,"character","hero",
            "character_source","disabled_work",disabled=True,
        ),
        _relationship(
            "unreviewed",CHARACTER_SOURCE,"character","hero",
            "character_source","unreviewed_work",reviewed=False,
        ),
    ):
        resolved=effective_character_relationship(
            CHARACTER_SOURCE,"character","hero",("legacy_work",),
            character_relationship_index((relationship,)),
        )
        assert resolved.represented is True
        assert resolved.target_ids==()

    conflicts=(
        _relationship(
            "first",VERSION_OF,"character","hero_form","character","base_a",
        ),
        _relationship(
            "second",VERSION_OF,"character","hero_form","character","base_b",
        ),
    )
    resolved=effective_character_relationship(
        VERSION_OF,"character","hero_form",("legacy_base",),
        character_relationship_index(conflicts),
    )
    assert resolved.conflicting is True
    assert resolved.target_ids==()


def test_staging_preserves_history_unknown_fields_and_disables_stale_targets(tmp_path):
    default_path=tmp_path/"defaults"/"relationships.json"
    user_path=tmp_path/"user"/"relationships.json"
    _write_store(default_path,(
        _relationship(
            "default_source",CHARACTER_SOURCE,"character","hero",
            "character_source","old_work",
            details=(("future_detail","keep"),),
            extras={"future_relationship_field":{"keep":True}},
        ),
        _relationship(
            "old_owner",ASSOCIATED_CHARACTER,"outfit","uniform",
            "character","old_character",
        ),
    ))
    _write_store(user_path,(),marker="keep")

    payload,changed_ids=stage_character_relationship_changes(
        default_path,user_path,(
            CharacterRelationshipChange(
                CHARACTER_SOURCE,"character","hero",("new_work",),
                source_label="Hero",
                target_labels=(("new_work","New Work"),),
                compatibility_target_ids=("old_work",),
            ),
            CharacterRelationshipChange(
                ASSOCIATED_CHARACTER,"outfit","uniform",("new_character",),
                source_label="Uniform",
                target_labels=(("new_character","New Character"),),
                compatibility_target_ids=("old_character",),
            ),
        ),
    )

    assert payload["future_store_field"]=={"marker":"keep"}
    user_path.write_text(json.dumps(payload)+"\n",encoding="utf-8")
    user=RelationshipStore(user_path)
    effective=dict(RelationshipStore(default_path).relationships)
    effective.update(user.relationships)
    index=character_relationship_index(effective.values())
    assert effective_character_relationship(
        CHARACTER_SOURCE,"character","hero",("old_work",),index,
    ).target_id=="new_work"
    assert effective_character_relationship(
        ASSOCIATED_CHARACTER,"outfit","uniform",("old_character",),index,
    ).target_ids==("new_character",)
    revised=user.relationships["default_source"]
    assert revised.target_endpoints[0].id=="new_work"
    assert revised.extras["future_relationship_field"]=={"keep":True}
    assert revised.extras["character_relationship_history"]
    assert dict(revised.details)["future_detail"]=="keep"
    assert user.relationships["old_owner"].disabled is True
    assert set(changed_ids).issubset(user.relationships)


def test_character_relationship_index_supports_twenty_thousand_records():
    relationships=tuple(
        _relationship(
            f"source_{index}",CHARACTER_SOURCE,"character",f"character_{index}",
            "character_source",f"source_{index}",
        )
        for index in range(20_000)
    )

    index=character_relationship_index(relationships)

    assert len(index)==20_000
    assert effective_character_relationship(
        CHARACTER_SOURCE,"character","character_19999",(),index,
    ).target_id=="source_19999"
