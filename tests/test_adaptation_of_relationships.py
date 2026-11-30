"""KM-07: save a reviewed work-to-work Adaptation Of source link."""

from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from core import CharacterDatabase, CharacterRecordEditService
from core.character_source_relationships import (
    ADAPTATION_OF_SOURCE_KINDS,
    ADAPTATION_OF_TARGET_KINDS,
    active_adaptation_of_records,
    adaptation_of_relationship_id,
    reviewed_adaptation_target,
)
from core.knowledge_pack import PORTABLE_RELATIONSHIP_KINDS, _portable_user_relationships
from core.knowledge_relationships import (
    ADAPTATION_OF,
    CURRENT_RELATIONSHIP_KINDS,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore, validate_relationships


def _database(tmp_path) -> CharacterDatabase:
    return CharacterDatabase(tmp_path / "knowledge")


def _read(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _sources(database: CharacterDatabase) -> dict[str, str]:
    franchise = database.add_series("Example Franchise")
    world = database.add_series("Example World")
    source_work = database.add_series("Original Novel")
    adaptation = database.add_series("Film Adaptation")
    other_work = database.add_series("Unrelated Work")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(world.id, "world")
    service.update_series_kind(source_work.id, "work")
    service.update_series_kind(adaptation.id, "work")
    service.update_series_kind(other_work.id, "work")
    return {
        "franchise": franchise.id,
        "world": world.id,
        "source_work": source_work.id,
        "adaptation": adaptation.id,
        "other_work": other_work.id,
        "plain": plain.id,
    }


def _user_record(database: CharacterDatabase, relationship_id: str) -> KnowledgeRelationship:
    return RelationshipStore(database.relationship_path).relationships[relationship_id]


def test_reviewed_adaptation_of_saves_reloads_and_preserves_unrelated_bytes(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    hero = database.add_character("Adaptation Hero", series_id=ids["adaptation"])
    service = CharacterRecordEditService(database)

    series_before = database.series_path.read_bytes()
    characters_before = database.characters_path.read_bytes()
    defaults_before = _read(database.default_relationship_path)
    unrelated_before = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != ADAPTATION_OF
    }

    result = service.save_reviewed_adaptation_of(
        ids["adaptation"], ids["source_work"]
    )

    assert result.kind == "series"
    assert result.record_id == ids["adaptation"]
    assert result.relationship_id == adaptation_of_relationship_id(
        ids["adaptation"], ids["source_work"]
    )
    assert result.backup_directory.is_dir()

    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.adaptation_of_target_id(ids["adaptation"]) == ids["source_work"]
    assert reloaded.adaptation_of_target_id(ids["source_work"]) == ""
    assert reloaded.adaptation_of_target_id(ids["other_work"]) == ""

    record = _user_record(database, result.relationship_id)
    assert record.kind == ADAPTATION_OF
    assert record.directed is True
    assert record.reviewed is True
    assert record.disabled is False
    assert record.layer == "user"
    assert record.label == "Adaptation Of"
    assert [(endpoint.kind, endpoint.id) for endpoint in record.endpoints] == [
        ("character_source", ids["adaptation"]),
        ("character_source", ids["source_work"]),
    ]
    assert dict(record.details)["reviewed_at"]

    assert database.series_path.read_bytes() == series_before
    assert database.characters_path.read_bytes() == characters_before
    assert _read(database.default_relationship_path) == defaults_before
    unrelated_after = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != ADAPTATION_OF
    }
    assert unrelated_after == unrelated_before
    assert reloaded.characters[hero.id].series_id == ids["adaptation"]
    assert reloaded.series[ids["adaptation"]].effective_kind == "work"
    assert reloaded.series[ids["source_work"]].effective_kind == "work"


@pytest.mark.parametrize(
    ("source_key", "target_key", "message"),
    [
        ("adaptation", "franchise", "different existing work"),
        ("adaptation", "world", "different existing work"),
        ("franchise", "adaptation", "classified as work"),
        ("plain", "adaptation", "classified as work"),
        ("adaptation", "plain", "different existing work"),
    ],
)
def test_invalid_source_kinds_are_rejected_without_writing(
    tmp_path, source_key, target_key, message,
):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    before = _read(database.relationship_path)

    with pytest.raises(ValueError, match=message):
        service.save_reviewed_adaptation_of(ids[source_key], ids[target_key])

    assert _read(database.relationship_path) == before


def test_self_and_unknown_endpoints_are_rejected(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    before = _read(database.relationship_path)

    with pytest.raises(ValueError, match="cannot be an adaptation of itself"):
        service.save_reviewed_adaptation_of(ids["adaptation"], ids["adaptation"])
    with pytest.raises(ValueError, match="work Character Source is no longer available"):
        service.save_reviewed_adaptation_of("missing_work", ids["source_work"])
    with pytest.raises(ValueError, match="source work Character Source is no longer available"):
        service.save_reviewed_adaptation_of(ids["adaptation"], "missing_target")

    assert _read(database.relationship_path) == before


def test_store_rejects_malformed_adaptation_of_endpoints():
    wrong_kind = KnowledgeRelationship(
        "adaptation_of.wrong_endpoint",
        ADAPTATION_OF,
        (
            RelationshipEndpoint("character", "hero"),
            RelationshipEndpoint("character_source", "source_work"),
        ),
    )
    wrong_shape = KnowledgeRelationship(
        "adaptation_of.wrong_shape",
        ADAPTATION_OF,
        (
            RelationshipEndpoint("character_source", "adaptation"),
            RelationshipEndpoint("character_source", "source_work"),
            RelationshipEndpoint("character_source", "extra_work"),
        ),
    )
    self_link = KnowledgeRelationship(
        "adaptation_of.self",
        ADAPTATION_OF,
        (
            RelationshipEndpoint("character_source", "adaptation"),
            RelationshipEndpoint("character_source", "adaptation"),
        ),
    )
    codes = {
        issue.code
        for issue in validate_relationships([wrong_kind, wrong_shape, self_link])
    }
    assert "invalid_adaptation_of" in codes


def test_duplicate_adaptation_review_is_refused_and_store_is_unchanged(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])
    before = database.relationship_path.read_bytes()

    with pytest.raises(ValueError, match="already reviewed as an adaptation"):
        service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])

    assert database.relationship_path.read_bytes() == before


def test_cyclic_adaptation_of_is_refused(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    seeded = KnowledgeRelationship(
        "adaptation_of.seeded_reverse",
        ADAPTATION_OF,
        (
            RelationshipEndpoint("character_source", ids["source_work"]),
            RelationshipEndpoint("character_source", ids["adaptation"]),
        ),
        reviewed=True,
        layer="user",
    )
    store = RelationshipStore(database.relationship_path)
    store.replace([seeded])
    store.save_verified(backup_root=tmp_path / "backups")
    database.load()
    service = CharacterRecordEditService(database)

    with pytest.raises(ValueError, match="create a cycle"):
        service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])

    assert seeded.id in RelationshipStore(database.relationship_path).relationships


def test_disabled_adaptation_of_has_no_authority_and_a_new_review_revives_it(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    result = service.save_reviewed_adaptation_of(
        ids["adaptation"], ids["source_work"]
    )
    store = RelationshipStore(database.relationship_path)
    record = store.relationships[result.relationship_id]
    store.relationships[result.relationship_id] = replace(record, disabled=True)
    store.save_verified(backup_root=tmp_path / "backups")

    disabled = CharacterDatabase(database.data_dir)
    assert disabled.adaptation_of_target_id(ids["adaptation"]) == ""
    assert result.relationship_id in RelationshipStore(
        database.relationship_path
    ).relationships

    revived = CharacterRecordEditService(disabled).save_reviewed_adaptation_of(
        ids["adaptation"], ids["source_work"],
    )
    assert revived.relationship_id == result.relationship_id
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.adaptation_of_target_id(ids["adaptation"]) == ids["source_work"]
    saved = _user_record(database, result.relationship_id)
    assert saved.disabled is False
    assert saved.version == record.version + 1
    assert saved.extras.get("character_source_relationship_history")


def test_adaptation_of_is_portable_and_registered_once(tmp_path):
    assert ADAPTATION_OF in CURRENT_RELATIONSHIP_KINDS
    assert ADAPTATION_OF in PORTABLE_RELATIONSHIP_KINDS
    assert set(PORTABLE_RELATIONSHIP_KINDS) == set(CURRENT_RELATIONSHIP_KINDS)
    record = KnowledgeRelationship(
        adaptation_of_relationship_id("adaptation", "source_work"),
        ADAPTATION_OF,
        (
            RelationshipEndpoint("character_source", "adaptation", "Film Adaptation"),
            RelationshipEndpoint("character_source", "source_work", "Original Novel"),
        ),
        reviewed=True,
        layer="user",
    )
    restored = KnowledgeRelationship.from_dict(json.loads(json.dumps(record.to_dict())))
    assert restored == record
    assert validate_relationships([restored]) == ()

    root = tmp_path / "app"
    _write(
        root / "data" / "user" / "tags.json",
        {"schema_version": 5, "tags": [], "merge_rules": []},
    )
    _write(
        root / "data" / "defaults" / "relationships.json",
        {"schema_version": 1, "relationships": []},
    )
    _write(
        root / "data" / "user" / "relationships.json",
        {"schema_version": 1, "relationships": [record.to_dict()]},
    )

    portable = _portable_user_relationships(root)

    assert [item["id"] for item in portable["relationships"]] == [record.id]
    assert portable["relationships"][0]["kind"] == ADAPTATION_OF


def test_adaptation_of_does_not_imply_cast_appearance_caption_or_reclassification(
    tmp_path,
):
    database = _database(tmp_path)
    ids = _sources(database)
    source_hero = database.add_character(
        "Source Hero", series_id=ids["source_work"]
    )
    adapted_hero = database.add_character(
        "Adaptation Hero", series_id=ids["adaptation"]
    )
    service = CharacterRecordEditService(database)
    cast_before = database.character_ids_for_source(ids["source_work"])
    series_before = database.series_path.read_bytes()
    characters_before = database.characters_path.read_bytes()

    service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])

    assert database.character_ids_for_source(ids["source_work"]) == cast_before == tuple(
        sorted((source_hero.id,))
    )
    assert adapted_hero.id not in database.character_ids_for_source(ids["source_work"])
    assert database.character_ids_for_source(ids["adaptation"]) == (adapted_hero.id,)
    assert database.other_appearance_ids("character", adapted_hero.id) == ()
    assert database.other_appearance_ids("character", source_hero.id) == ()
    assert not hasattr(database, "adaptation_member_ids")
    assert not hasattr(database, "adapted_work_ids")
    assert database.series_path.read_bytes() == series_before
    assert database.characters_path.read_bytes() == characters_before
    assert database.series[ids["adaptation"]].effective_kind == "work"
    assert database.series[ids["source_work"]].effective_kind == "work"
    assert reviewed_adaptation_target({ids["source_work"]: ()}, ids["source_work"]) == ""


def test_stale_adaptation_of_edit_is_refused(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    other = CharacterDatabase(database.data_dir)
    other.series[ids["source_work"]].name = "Externally renamed"
    other.save()
    current = (
        database.relationship_path.read_bytes()
        if database.relationship_path.exists()
        else None
    )

    with pytest.raises(RuntimeError, match="changed after this editor opened"):
        service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])

    assert _read(database.relationship_path) == current


def test_unknown_legacy_relationship_records_survive_adaptation_save(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    legacy = KnowledgeRelationship(
        "future_kind.legacy",
        "future_relationship_kind",
        (
            RelationshipEndpoint("character_source", ids["other_work"]),
            RelationshipEndpoint("character_source", ids["source_work"]),
        ),
        reviewed=True,
        layer="user",
        extras={"legacy_note": "keep exactly", "captions": ["unchanged caption"]},
    )
    store = RelationshipStore(database.relationship_path)
    store.replace([legacy])
    store.save_verified(backup_root=tmp_path / "backups")
    database.load()
    before = RelationshipStore(database.relationship_path).relationships[legacy.id]

    CharacterRecordEditService(database).save_reviewed_adaptation_of(
        ids["adaptation"], ids["source_work"]
    )

    saved = RelationshipStore(database.relationship_path).relationships
    assert saved[legacy.id] == before
    assert saved[legacy.id].to_dict() == legacy.to_dict()
    assert saved[legacy.id].extras["legacy_note"] == "keep exactly"


def test_failed_readback_restores_prior_relationship_revision(monkeypatch, tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    before = _read(database.relationship_path)
    monkeypatch.setattr(
        CharacterDatabase, "adaptation_of_target_id", lambda self, work_id: "",
    )
    service = CharacterRecordEditService(database)

    with pytest.raises(RuntimeError, match="failed read-back verification"):
        service.save_reviewed_adaptation_of(ids["adaptation"], ids["source_work"])

    assert _read(database.relationship_path) == before
