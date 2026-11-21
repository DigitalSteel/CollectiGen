from __future__ import annotations

import json
from dataclasses import replace

import pytest

from core import CharacterDatabase
from core.default_sync import sync_promoted_defaults
from core.character_projection_storage import (
    CHARACTER_STORAGE_SCHEMA_VERSION,
    OUTFIT_STORAGE_SCHEMA_VERSION,
    SERIES_STORAGE_SCHEMA_VERSION,
    character_record_compatibility_payload,
    compile_default_character_projection_relationships,
    retire_shipped_character_projection_payloads,
    validate_shipped_character_projection_payloads,
)
from core.relationship_store import RelationshipStore


def _payloads():
    link = {
        "tag_id": "hero_tag",
        "status": "reviewed",
        "basis": "manual_review",
        "future_link_field": {"keep": True},
    }
    series = {
        "schema_version": 3,
        "series": [
            {
                "id": "work",
                "name": "Example Work",
                "knowledge_tag": {
                    "tag_id": "work_tag",
                    "status": "reviewed",
                    "basis": "manual_review",
                },
            }
        ],
    }
    characters = {
        "schema_version": 5,
        "characters": [
            {"id": "base", "name": "Base Hero", "series_id": "work"},
            {
                "id": "hero",
                "name": "Example Hero",
                "series_id": "work",
                "base_character_id": "base",
                "variant_type": "form",
                "knowledge_tag": link,
            },
        ],
    }
    outfits = {
        "schema_version": 3,
        "outfits": [
            {
                "id": "uniform",
                "name": "Example Uniform",
                "series_id": "work",
                "character_ids": ["hero"],
                "knowledge_tag": {
                    "tag_id": "uniform_tag",
                    "status": "reviewed",
                },
            }
        ],
    }
    return series, characters, outfits


def test_shipped_character_projections_relocate_exactly_and_retire():
    series, characters, outfits = _payloads()
    compilation = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels={
            "work_tag": "Example Work",
            "hero_tag": "Example Hero",
            "uniform_tag": "Example Uniform",
        },
    )

    assert compilation.entity_tag_count == 3
    assert compilation.character_source_count == 3
    assert compilation.associated_character_count == 1
    assert compilation.version_of_count == 1
    assert validate_shipped_character_projection_payloads(
        series, characters, outfits, compilation.relationships,
    ) == 9
    hero = character_record_compatibility_payload(
        "character", {"id": "hero"}, compilation.relationships,
    )
    assert hero["series_id"] == "work"
    assert hero["base_character_id"] == "base"
    assert hero["variant_type"] == "form"
    assert hero["knowledge_tag"]["future_link_field"] == {"keep": True}

    retired = retire_shipped_character_projection_payloads(
        series, characters, outfits, compilation.relationships,
    )
    assert retired[0]["schema_version"] == SERIES_STORAGE_SCHEMA_VERSION
    assert retired[1]["schema_version"] == CHARACTER_STORAGE_SCHEMA_VERSION
    assert retired[2]["schema_version"] == OUTFIT_STORAGE_SCHEMA_VERSION
    assert "knowledge_tag" not in retired[0]["series"][0]
    assert "series_id" not in retired[1]["characters"][0]
    assert "base_character_id" not in retired[1]["characters"][1]
    assert "character_ids" not in retired[2]["outfits"][0]
    validate_shipped_character_projection_payloads(
        *retired, compilation.relationships, require_retired=True,
    )
    assert retire_shipped_character_projection_payloads(
        *retired, compilation.relationships,
    ) == retired

    recompiled = compile_default_character_projection_relationships(
        *retired,
        tag_labels={
            "work_tag": "Example Work",
            "hero_tag": "Example Hero",
            "uniform_tag": "Example Uniform",
        },
        existing_relationships=compilation.relationships,
    )
    assert recompiled.relationships == ()
    assert recompiled.managed_existing_ids == frozenset()


def test_shipped_character_projection_mismatch_fails_closed():
    series, characters, outfits = _payloads()
    compilation = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels={
            "work_tag": "Example Work",
            "hero_tag": "Example Hero",
            "uniform_tag": "Example Uniform",
        },
    )
    characters["characters"][1]["series_id"] = "different_work"

    with pytest.raises(ValueError, match="does not match canonical"):
        validate_shipped_character_projection_payloads(
            series, characters, outfits, compilation.relationships,
        )


def test_entity_tag_relocation_preserves_version_until_payload_changes():
    series, characters, outfits = _payloads()
    labels = {
        "work_tag": "Example Work",
        "hero_tag": "Example Hero",
        "uniform_tag": "Example Uniform",
    }
    initial = compile_default_character_projection_relationships(
        series, characters, outfits, tag_labels=labels,
    )
    hero_link = next(
        relationship
        for relationship in initial.relationships
        if relationship.kind == "entity_tag"
        and relationship.source_endpoint.id == "hero"
    )
    existing = tuple(
        replace(relationship, version=7)
        if relationship.id == hero_link.id
        else relationship
        for relationship in initial.relationships
    )

    unchanged = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels=labels,
        existing_relationships=existing,
    )
    unchanged_link = next(
        relationship
        for relationship in unchanged.relationships
        if relationship.id == hero_link.id
    )
    assert unchanged_link.version == 7

    characters["characters"][1]["knowledge_tag"]["basis"] = "curator_review"
    changed = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels=labels,
        existing_relationships=existing,
    )
    changed_link = next(
        relationship
        for relationship in changed.relationships
        if relationship.id == hero_link.id
    )
    assert changed_link.version == 8


def test_character_database_strips_matching_defaults_but_keeps_local_override(tmp_path):
    series, characters, outfits = _payloads()
    compilation = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels={
            "work_tag": "Example Work",
            "hero_tag": "Example Hero",
            "uniform_tag": "Example Uniform",
        },
    )
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    defaults.mkdir()
    user.mkdir()
    store = RelationshipStore(defaults / "relationships.json")
    store.replace(compilation.relationships)
    (defaults / "relationships.json").write_text(
        json.dumps(store.payload()) + "\n", encoding="utf-8",
    )
    for name, payload in (
        ("series.json", series),
        ("characters.json", characters),
        ("outfits.json", outfits),
    ):
        (user / name).write_text(json.dumps(payload) + "\n", encoding="utf-8")

    database = CharacterDatabase(user)
    assert database.character_source_id("character", "hero") == "work"
    assert database.version_of("hero") == ("base", "form")
    database.save()
    stored = json.loads((user / "characters.json").read_text(encoding="utf-8"))
    hero = next(item for item in stored["characters"] if item["id"] == "hero")
    assert stored["schema_version"] == CHARACTER_STORAGE_SCHEMA_VERSION
    assert not {
        "knowledge_tag", "series_id", "base_character_id", "variant_type",
    }.intersection(hero)

    # A pre-canonical local correction remains authoritative and remains stored
    # until a reviewed writer promotes it to a user relationship.
    hero["series_id"] = None
    hero["base_character_id"] = "base"
    hero["variant_type"] = "class_variant"
    stored["characters"] = [
        hero if item["id"] == "hero" else item for item in stored["characters"]
    ]
    (user / "characters.json").write_text(
        json.dumps(stored) + "\n", encoding="utf-8",
    )
    reloaded = CharacterDatabase(user)
    assert reloaded.character_source_id("character", "hero") == ""
    assert reloaded.version_of("hero") == ("base", "class_variant")
    reloaded.save()
    preserved = json.loads(
        (user / "characters.json").read_text(encoding="utf-8")
    )
    preserved_hero = next(
        item for item in preserved["characters"] if item["id"] == "hero"
    )
    assert "series_id" in preserved_hero and preserved_hero["series_id"] is None
    assert preserved_hero["variant_type"] == "class_variant"


def test_default_sync_compares_compatibility_views_and_stores_no_projections(tmp_path):
    series, characters, outfits = _payloads()
    compilation = compile_default_character_projection_relationships(
        series,
        characters,
        outfits,
        tag_labels={
            "work_tag": "Example Work",
            "hero_tag": "Example Hero",
            "uniform_tag": "Example Uniform",
        },
    )
    retired_series, retired_characters, retired_outfits = (
        retire_shipped_character_projection_payloads(
            series, characters, outfits, compilation.relationships,
        )
    )
    defaults = tmp_path / "data" / "defaults"
    user = tmp_path / "data" / "user"
    defaults.mkdir(parents=True)
    user.mkdir(parents=True)
    for filename, payload in (
        ("series.json", retired_series),
        ("characters.json", retired_characters),
        ("outfits.json", retired_outfits),
        ("foundation_tags.json", {"schema_version": 1, "tags": []}),
        ("community_tags.json", {"schema_version": 1, "tags": []}),
        (
            "promoted_tags.json",
            {
                "schema_version": 1,
                "tags": [],
                "merge_rules": [],
                "removed_tag_ids": [],
                "merged_tag_ids": {},
            },
        ),
    ):
        (defaults / filename).write_text(
            json.dumps(payload) + "\n", encoding="utf-8",
        )
    store = RelationshipStore(defaults / "relationships.json")
    store.replace(compilation.relationships)
    (defaults / "relationships.json").write_text(
        json.dumps(store.payload()) + "\n", encoding="utf-8",
    )
    for filename, payload in (
        ("series.json", series),
        ("characters.json", characters),
        ("outfits.json", outfits),
    ):
        (user / filename).write_text(
            json.dumps(payload) + "\n", encoding="utf-8",
        )

    sync_promoted_defaults(defaults, user)

    stored_character = next(
        item
        for item in json.loads(
            (user / "characters.json").read_text(encoding="utf-8")
        )["characters"]
        if item["id"] == "hero"
    )
    assert not {
        "knowledge_tag", "series_id", "base_character_id", "variant_type",
    }.intersection(stored_character)
    stored_outfit = json.loads(
        (user / "outfits.json").read_text(encoding="utf-8")
    )["outfits"][0]
    assert not {
        "knowledge_tag", "series_id", "character_ids",
    }.intersection(stored_outfit)

    database = CharacterDatabase(user)
    assert database.character_source_id("character", "hero") == "work"
    assert database.version_of("hero") == ("base", "form")
    assert database.compatibility_record_payload(
        "outfit", "uniform"
    )["character_ids"] == ["hero"]
