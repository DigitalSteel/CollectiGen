from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from core import CharacterDatabase, CharacterRecordEditService
from core.character_source_relationships import (
    PART_OF_SOURCE_KINDS,
    PART_OF_TARGET_KINDS,
    active_part_of_records,
    part_of_relationship_id,
    reviewed_part_of_target,
)
from core.knowledge_pack import PORTABLE_RELATIONSHIP_KINDS, _portable_user_relationships
from core.knowledge_relationships import (
    CURRENT_RELATIONSHIP_KINDS,
    PART_OF,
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
    second_franchise = database.add_series("Second Franchise")
    work = database.add_series("Example Work")
    world = database.add_series("Example World")
    other_work = database.add_series("Other Work")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(second_franchise.id, "franchise")
    service.update_series_kind(work.id, "work")
    service.update_series_kind(world.id, "world")
    service.update_series_kind(other_work.id, "work")
    return {
        "franchise": franchise.id,
        "franchise2": second_franchise.id,
        "work": work.id,
        "world": world.id,
        "other_work": other_work.id,
        "plain": plain.id,
    }


def _user_record(database: CharacterDatabase, relationship_id: str) -> KnowledgeRelationship:
    return RelationshipStore(database.relationship_path).relationships[relationship_id]


def test_reviewed_part_of_saves_reloads_and_preserves_unrelated_bytes(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    hero = database.add_character("Example Hero", series_id=ids["work"])
    service = CharacterRecordEditService(database)

    series_before = database.series_path.read_bytes()
    characters_before = database.characters_path.read_bytes()
    defaults_before = (
        database.default_relationship_path.read_bytes()
        if database.default_relationship_path.exists()
        else None
    )
    unrelated_before = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != PART_OF
    }

    result = service.save_reviewed_part_of(ids["work"], ids["franchise"])

    assert result.kind == "series"
    assert result.record_id == ids["work"]
    assert result.relationship_id == part_of_relationship_id(ids["work"], ids["franchise"])
    assert result.backup_directory.is_dir()

    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.part_of_target_id(ids["work"]) == ids["franchise"]
    assert reloaded.part_of_target_id(ids["other_work"]) == ""
    assert reloaded.part_of_target_id(ids["franchise"]) == ""

    record = _user_record(database, result.relationship_id)
    assert record.kind == PART_OF
    assert record.directed is True
    assert record.reviewed is True
    assert record.disabled is False
    assert record.layer == "user"
    assert record.label == "Part Of"
    assert [(endpoint.kind, endpoint.id) for endpoint in record.endpoints] == [
        ("character_source", ids["work"]),
        ("character_source", ids["franchise"]),
    ]
    assert dict(record.details)["reviewed_at"]

    assert database.series_path.read_bytes() == series_before
    assert database.characters_path.read_bytes() == characters_before
    defaults_after = (
        database.default_relationship_path.read_bytes()
        if database.default_relationship_path.exists()
        else None
    )
    assert defaults_after == defaults_before
    unrelated_after = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != PART_OF
    }
    assert unrelated_after == unrelated_before
    assert reloaded.characters[hero.id].series_id == ids["work"]
    assert reloaded.series[ids["work"]].effective_kind == "work"
    assert reloaded.series[ids["franchise"]].effective_kind == "franchise"


@pytest.mark.parametrize(
    ("source_key", "target_key", "message"),
    [
        ("work", "other_work", "franchise or world"),
        ("franchise", "franchise2", "classified as work"),
        ("plain", "franchise", "classified as work"),
        ("work", "plain", "franchise or world"),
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
        service.save_reviewed_part_of(ids[source_key], ids[target_key])

    assert _read(database.relationship_path) == before


def test_self_and_unknown_endpoints_are_rejected(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    before = _read(database.relationship_path)

    with pytest.raises(ValueError, match="cannot be part of itself"):
        service.save_reviewed_part_of(ids["work"], ids["work"])
    with pytest.raises(ValueError, match="work Character Source is no longer available"):
        service.save_reviewed_part_of("missing_work", ids["franchise"])
    with pytest.raises(ValueError, match="franchise or world Character Source is no longer available"):
        service.save_reviewed_part_of(ids["work"], "missing_target")

    assert _read(database.relationship_path) == before


def test_store_rejects_malformed_part_of_endpoints():
    wrong_kind = KnowledgeRelationship(
        "part_of.wrong_endpoint",
        PART_OF,
        (
            RelationshipEndpoint("character", "hero"),
            RelationshipEndpoint("character_source", "franchise"),
        ),
    )
    wrong_shape = KnowledgeRelationship(
        "part_of.wrong_shape",
        PART_OF,
        (
            RelationshipEndpoint("character_source", "work"),
            RelationshipEndpoint("character_source", "franchise"),
            RelationshipEndpoint("character_source", "extra"),
        ),
    )
    self_link = KnowledgeRelationship(
        "part_of.self",
        PART_OF,
        (
            RelationshipEndpoint("character_source", "work"),
            RelationshipEndpoint("character_source", "work"),
        ),
    )
    codes = {issue.code for issue in validate_relationships([wrong_kind, wrong_shape, self_link])}
    assert "invalid_part_of" in codes


def test_duplicate_review_is_refused_and_store_is_unchanged(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    service.save_reviewed_part_of(ids["work"], ids["franchise"])
    before = database.relationship_path.read_bytes()

    with pytest.raises(ValueError, match="already reviewed as part of"):
        service.save_reviewed_part_of(ids["work"], ids["franchise"])

    assert database.relationship_path.read_bytes() == before


def test_cyclic_part_of_is_refused(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    seeded = KnowledgeRelationship(
        "part_of.seeded_reverse",
        PART_OF,
        (
            RelationshipEndpoint("character_source", ids["franchise"]),
            RelationshipEndpoint("character_source", ids["work"]),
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
        service.save_reviewed_part_of(ids["work"], ids["franchise"])

    assert seeded.id in RelationshipStore(database.relationship_path).relationships


def test_disabled_part_of_has_no_authority_and_a_new_review_revives_it(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    result = service.save_reviewed_part_of(ids["work"], ids["franchise"])
    store = RelationshipStore(database.relationship_path)
    record = store.relationships[result.relationship_id]
    store.relationships[result.relationship_id] = replace(record, disabled=True)
    store.save_verified(backup_root=tmp_path / "backups")

    disabled = CharacterDatabase(database.data_dir)
    assert disabled.part_of_target_id(ids["work"]) == ""
    assert result.relationship_id in RelationshipStore(database.relationship_path).relationships

    revived = CharacterRecordEditService(disabled).save_reviewed_part_of(
        ids["work"], ids["franchise"],
    )
    assert revived.relationship_id == result.relationship_id
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.part_of_target_id(ids["work"]) == ids["franchise"]
    saved = _user_record(database, result.relationship_id)
    assert saved.disabled is False
    assert saved.version == record.version + 1
    assert saved.extras.get("character_source_relationship_history")


def test_part_of_is_portable_and_registered_once():
    assert PART_OF in CURRENT_RELATIONSHIP_KINDS
    assert PART_OF in PORTABLE_RELATIONSHIP_KINDS
    assert set(PORTABLE_RELATIONSHIP_KINDS) == set(CURRENT_RELATIONSHIP_KINDS)
    record = KnowledgeRelationship(
        part_of_relationship_id("work", "franchise"),
        PART_OF,
        (
            RelationshipEndpoint("character_source", "work", "Work"),
            RelationshipEndpoint("character_source", "franchise", "Franchise"),
        ),
        reviewed=True,
        layer="user",
    )
    restored = KnowledgeRelationship.from_dict(json.loads(json.dumps(record.to_dict())))
    assert restored == record
    assert validate_relationships([restored]) == ()


def test_part_of_is_portable_through_the_knowledge_pack_adapter(tmp_path):
    root = tmp_path / "app"
    _write(root / "data" / "user" / "tags.json", {"schema_version": 5, "tags": [], "merge_rules": []})
    _write(root / "data" / "defaults" / "relationships.json", {"schema_version": 1, "relationships": []})
    record = KnowledgeRelationship(
        part_of_relationship_id("work", "franchise"),
        PART_OF,
        (
            RelationshipEndpoint("character_source", "work", "Work"),
            RelationshipEndpoint("character_source", "franchise", "Franchise"),
        ),
        reviewed=True,
        layer="user",
    )
    _write(
        root / "data" / "user" / "relationships.json",
        {"schema_version": 1, "relationships": [record.to_dict()]},
    )

    portable = _portable_user_relationships(root)

    assert [item["id"] for item in portable["relationships"]] == [record.id]
    assert portable["relationships"][0]["kind"] == PART_OF


def test_part_of_does_not_imply_reverse_membership_appearance_or_cast(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    work_hero = database.add_character("Work Hero", series_id=ids["work"])
    franchise_hero = database.add_character("Franchise Hero", series_id=ids["franchise"])
    service = CharacterRecordEditService(database)
    before = database.character_ids_for_source(ids["franchise"])

    service.save_reviewed_part_of(ids["work"], ids["franchise"])

    assert database.character_ids_for_source(ids["franchise"]) == before == tuple(
        sorted((franchise_hero.id,))
    )
    assert work_hero.id not in database.character_ids_for_source(ids["franchise"])
    assert database.other_appearance_ids("character", work_hero.id) == ()
    assert not hasattr(database, "part_of_member_ids")
    assert reviewed_part_of_target({ids["franchise"]: ()}, ids["franchise"]) == ""


def test_part_of_constant_references_are_declared_authority(tmp_path):
    root = Path(__file__).resolve().parents[1]
    matrix_path = root / "tools" / "relationship-authority-matrix.json"
    if matrix_path.exists():
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        row = next(item for item in matrix["relationships"] if item["kind"] == PART_OF)
        groups = matrix["shared_path_groups"]
        owned: set[str] = set()
        for field in (
            "writers", "readers", "editors", "imports", "merge_remove",
            "automation", "projections", "compatibility_adapters", "registry_validation",
        ):
            for value in row[field]:
                owned.update(groups[value[1:]] if value.startswith("@") else [value])

        references: set[str] = set()
        for directory in (root / "core", root / "qt_app"):
            for path in sorted(directory.rglob("*.py")):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                if any(isinstance(node, ast.Name) and node.id == "PART_OF" for node in ast.walk(tree)):
                    references.add(path.relative_to(root).as_posix())
        assert references <= owned

    assert PART_OF_SOURCE_KINDS == frozenset({"work"})
    assert PART_OF_TARGET_KINDS == frozenset({"franchise", "world"})
    assert active_part_of_records(()) == ()
