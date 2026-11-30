from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path

import pytest

from core import CharacterDatabase, CharacterRecordEditService
from core.character_source_relationships import (
    SEQUEL_TO_SOURCE_KINDS,
    SEQUEL_TO_TARGET_KINDS,
    active_sequel_to_records,
    reviewed_sequel_target,
    sequel_to_relationship_id,
)
from core.knowledge_pack import PORTABLE_RELATIONSHIP_KINDS, _portable_user_relationships
from core.knowledge_relationships import (
    CURRENT_RELATIONSHIP_KINDS,
    SEQUEL_TO,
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
    early_work = database.add_series("Original Work")
    late_work = database.add_series("Sequel Work")
    other_work = database.add_series("Other Work")
    plain = database.add_series("Unclassified Source")
    service = CharacterRecordEditService(database)
    service.update_series_kind(franchise.id, "franchise")
    service.update_series_kind(world.id, "world")
    service.update_series_kind(early_work.id, "work")
    service.update_series_kind(late_work.id, "work")
    service.update_series_kind(other_work.id, "work")
    return {
        "franchise": franchise.id,
        "world": world.id,
        "early_work": early_work.id,
        "late_work": late_work.id,
        "other_work": other_work.id,
        "plain": plain.id,
    }


def _user_record(database: CharacterDatabase, relationship_id: str) -> KnowledgeRelationship:
    return RelationshipStore(database.relationship_path).relationships[relationship_id]


def test_reviewed_sequel_to_saves_reloads_and_preserves_unrelated_bytes(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    hero = database.add_character("Sequel Hero", series_id=ids["late_work"])
    service = CharacterRecordEditService(database)

    series_before = database.series_path.read_bytes()
    characters_before = database.characters_path.read_bytes()
    defaults_before = _read(database.default_relationship_path)
    unrelated_before = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != SEQUEL_TO
    }

    result = service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert result.kind == "series"
    assert result.record_id == ids["late_work"]
    assert result.relationship_id == sequel_to_relationship_id(
        ids["late_work"], ids["early_work"]
    )
    assert result.backup_directory.is_dir()

    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.sequel_to_target_id(ids["late_work"]) == ids["early_work"]
    assert reloaded.sequel_to_target_id(ids["early_work"]) == ""
    assert reloaded.sequel_to_target_id(ids["other_work"]) == ""

    record = _user_record(database, result.relationship_id)
    assert record.kind == SEQUEL_TO
    assert record.directed is True
    assert record.reviewed is True
    assert record.disabled is False
    assert record.layer == "user"
    assert record.label == "Sequel To"
    assert [(endpoint.kind, endpoint.id) for endpoint in record.endpoints] == [
        ("character_source", ids["late_work"]),
        ("character_source", ids["early_work"]),
    ]
    assert dict(record.details)["reviewed_at"]

    assert database.series_path.read_bytes() == series_before
    assert database.characters_path.read_bytes() == characters_before
    assert _read(database.default_relationship_path) == defaults_before
    unrelated_after = {
        item.id: item.to_dict()
        for item in database._user_relationships
        if item.kind != SEQUEL_TO
    }
    assert unrelated_after == unrelated_before
    assert reloaded.characters[hero.id].series_id == ids["late_work"]
    assert reloaded.series[ids["late_work"]].effective_kind == "work"
    assert reloaded.series[ids["early_work"]].effective_kind == "work"


@pytest.mark.parametrize(
    ("source_key", "target_key", "message"),
    [
        ("late_work", "franchise", "different existing work"),
        ("late_work", "world", "different existing work"),
        ("franchise", "late_work", "classified as work"),
        ("plain", "late_work", "classified as work"),
        ("late_work", "plain", "different existing work"),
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
        service.save_reviewed_sequel_to(ids[source_key], ids[target_key])

    assert _read(database.relationship_path) == before


def test_self_and_unknown_endpoints_are_rejected(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    before = _read(database.relationship_path)

    with pytest.raises(ValueError, match="cannot be a sequel to itself"):
        service.save_reviewed_sequel_to(ids["late_work"], ids["late_work"])
    with pytest.raises(ValueError, match="work Character Source is no longer available"):
        service.save_reviewed_sequel_to("missing_work", ids["early_work"])
    with pytest.raises(ValueError, match="earlier work Character Source is no longer available"):
        service.save_reviewed_sequel_to(ids["late_work"], "missing_target")

    assert _read(database.relationship_path) == before


def test_store_rejects_malformed_sequel_to_endpoints():
    wrong_kind = KnowledgeRelationship(
        "sequel_to.wrong_endpoint",
        SEQUEL_TO,
        (
            RelationshipEndpoint("character", "hero"),
            RelationshipEndpoint("character_source", "early_work"),
        ),
    )
    wrong_shape = KnowledgeRelationship(
        "sequel_to.wrong_shape",
        SEQUEL_TO,
        (
            RelationshipEndpoint("character_source", "late_work"),
            RelationshipEndpoint("character_source", "early_work"),
            RelationshipEndpoint("character_source", "extra_work"),
        ),
    )
    self_link = KnowledgeRelationship(
        "sequel_to.self",
        SEQUEL_TO,
        (
            RelationshipEndpoint("character_source", "late_work"),
            RelationshipEndpoint("character_source", "late_work"),
        ),
    )
    codes = {
        issue.code
        for issue in validate_relationships([wrong_kind, wrong_shape, self_link])
    }
    assert "invalid_sequel_to" in codes


def test_duplicate_sequel_review_is_refused_and_store_is_unchanged(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])
    before = database.relationship_path.read_bytes()

    with pytest.raises(ValueError, match="already reviewed as a sequel"):
        service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert database.relationship_path.read_bytes() == before


def test_cyclic_sequel_to_is_refused(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    seeded = KnowledgeRelationship(
        "sequel_to.seeded_reverse",
        SEQUEL_TO,
        (
            RelationshipEndpoint("character_source", ids["early_work"]),
            RelationshipEndpoint("character_source", ids["late_work"]),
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
        service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert seeded.id in RelationshipStore(database.relationship_path).relationships


def test_disabled_sequel_to_has_no_authority_and_a_new_review_revives_it(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    result = service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])
    store = RelationshipStore(database.relationship_path)
    record = store.relationships[result.relationship_id]
    store.relationships[result.relationship_id] = replace(record, disabled=True)
    store.save_verified(backup_root=tmp_path / "backups")

    disabled = CharacterDatabase(database.data_dir)
    assert disabled.sequel_to_target_id(ids["late_work"]) == ""
    assert result.relationship_id in RelationshipStore(
        database.relationship_path
    ).relationships

    revived = CharacterRecordEditService(disabled).save_reviewed_sequel_to(
        ids["late_work"], ids["early_work"],
    )
    assert revived.relationship_id == result.relationship_id
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.sequel_to_target_id(ids["late_work"]) == ids["early_work"]
    saved = _user_record(database, result.relationship_id)
    assert saved.disabled is False
    assert saved.version == record.version + 1
    assert saved.extras.get("character_source_relationship_history")


def test_sequel_to_is_portable_and_registered_once(tmp_path):
    assert SEQUEL_TO in CURRENT_RELATIONSHIP_KINDS
    assert SEQUEL_TO in PORTABLE_RELATIONSHIP_KINDS
    assert set(PORTABLE_RELATIONSHIP_KINDS) == set(CURRENT_RELATIONSHIP_KINDS)
    record = KnowledgeRelationship(
        sequel_to_relationship_id("late_work", "early_work"),
        SEQUEL_TO,
        (
            RelationshipEndpoint("character_source", "late_work", "Sequel Work"),
            RelationshipEndpoint("character_source", "early_work", "Original Work"),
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
    assert portable["relationships"][0]["kind"] == SEQUEL_TO


def test_sequel_to_does_not_imply_cast_appearance_caption_or_reclassification(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    early_hero = database.add_character("Original Hero", series_id=ids["early_work"])
    late_hero = database.add_character("Sequel Hero", series_id=ids["late_work"])
    service = CharacterRecordEditService(database)
    cast_before = database.character_ids_for_source(ids["early_work"])
    series_before = database.series_path.read_bytes()
    characters_before = database.characters_path.read_bytes()

    service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert database.character_ids_for_source(ids["early_work"]) == cast_before == tuple(
        sorted((early_hero.id,))
    )
    assert late_hero.id not in database.character_ids_for_source(ids["early_work"])
    assert database.character_ids_for_source(ids["late_work"]) == (late_hero.id,)
    assert database.other_appearance_ids("character", late_hero.id) == ()
    assert database.other_appearance_ids("character", early_hero.id) == ()
    assert not hasattr(database, "sequel_to_member_ids")
    assert not hasattr(database, "prequel_ids")
    assert database.series_path.read_bytes() == series_before
    assert database.characters_path.read_bytes() == characters_before
    assert database.series[ids["late_work"]].effective_kind == "work"
    assert database.series[ids["early_work"]].effective_kind == "work"
    assert reviewed_sequel_target({ids["early_work"]: ()}, ids["early_work"]) == ""


def test_stale_sequel_to_edit_is_refused(tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    service = CharacterRecordEditService(database)
    other = CharacterDatabase(database.data_dir)
    other.series[ids["early_work"]].name = "Externally renamed"
    other.save()
    current = database.relationship_path.read_bytes() if database.relationship_path.exists() else None

    with pytest.raises(RuntimeError, match="changed after this editor opened"):
        service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert _read(database.relationship_path) == current


def test_failed_readback_restores_prior_relationship_revision(monkeypatch, tmp_path):
    database = _database(tmp_path)
    ids = _sources(database)
    before = _read(database.relationship_path)
    monkeypatch.setattr(
        CharacterDatabase, "sequel_to_target_id", lambda self, work_id: "",
    )
    service = CharacterRecordEditService(database)

    with pytest.raises(RuntimeError, match="failed read-back verification"):
        service.save_reviewed_sequel_to(ids["late_work"], ids["early_work"])

    assert _read(database.relationship_path) == before


def test_sequel_to_constant_references_are_declared_authority():
    assert SEQUEL_TO_SOURCE_KINDS == frozenset({"work"})
    assert SEQUEL_TO_TARGET_KINDS == frozenset({"work"})
    assert active_sequel_to_records(()) == ()
    root = Path(__file__).resolve().parents[1]
    matrix_file = root / "tools" / "relationship-authority-matrix.json"
    if not matrix_file.is_file():
        pytest.skip(
            "public candidate has no relationship authority matrix; "
            "the row is validated in the private writer receipt"
        )
    matrix = json.loads(matrix_file.read_text(encoding="utf-8"))
    row = next(item for item in matrix["relationships"] if item["kind"] == SEQUEL_TO)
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
            if any(
                isinstance(node, ast.Name) and node.id == "SEQUEL_TO"
                for node in ast.walk(tree)
            ):
                references.add(path.relative_to(root).as_posix())
    assert references <= owned

    assert SEQUEL_TO_SOURCE_KINDS == frozenset({"work"})
    assert SEQUEL_TO_TARGET_KINDS == frozenset({"work"})
    assert active_sequel_to_records(()) == ()
