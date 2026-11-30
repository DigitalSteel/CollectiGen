from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import CharacterDatabase, CharacterRecordEditService
from core.character_database import (
    SERIES_RECORD_KINDS,
    SERIES_RECORD_KIND_UNSPECIFIED,
    SeriesRecord,
    series_record_kind,
)


def _database(tmp_path) -> tuple[CharacterDatabase, str, str]:
    database = CharacterDatabase(tmp_path / "knowledge")
    source = database.add_series(
        "Example Work", aliases=["Work Alias"], original_style_tags=["anime style"],
    )
    hero = database.add_character("Example Hero", series_id=source.id)
    return database, source.id, hero.id


def _stored_series(database: CharacterDatabase) -> list[dict]:
    payload = json.loads(database.series_path.read_text(encoding="utf-8"))
    return payload["series"]


def _stored_series_row(database: CharacterDatabase, record_id: str) -> dict:
    return next(item for item in _stored_series(database) if item["id"] == record_id)


def _write_stored_series_row(
    database: CharacterDatabase, record_id: str, update: dict,
    *, document_extra: dict | None = None,
) -> None:
    payload = json.loads(database.series_path.read_text(encoding="utf-8"))
    row = next(item for item in payload["series"] if item["id"] == record_id)
    row.update(update)
    payload.update(document_extra or {})
    database.series_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    database.load()


def _backup_manifests(database: CharacterDatabase) -> list[Path]:
    root = database.data_dir / "backups" / "character-record-edit"
    if not root.is_dir():
        return []
    return sorted(root.glob("*/recovery.json"))


def test_series_kind_codec_treats_absent_and_unrecognized_values_as_unspecified():
    assert SERIES_RECORD_KINDS == ("franchise", "work", "world", "unspecified")
    assert SERIES_RECORD_KIND_UNSPECIFIED == "unspecified"

    legacy = SeriesRecord("legacy_source", "Legacy Source", aliases=["Legacy Alias"])
    assert legacy.kind is None
    assert legacy.effective_kind == "unspecified"
    assert "kind" not in legacy.to_dict()
    assert legacy.to_dict() == {
        "id": "legacy_source", "name": "Legacy Source",
        "aliases": ["Legacy Alias"], "original_style_tags": [],
    }

    classified = SeriesRecord(
        "work_source", "Work Source", kind="work",
        knowledge_tag={"tag_id": "tag_source", "status": "reviewed"},
    )
    assert classified.effective_kind == "work"
    payload = classified.to_dict()
    assert payload["kind"] == "work"
    assert payload["knowledge_tag"] == {"tag_id": "tag_source", "status": "reviewed"}

    for value in ("franchise", "work", "world", "unspecified"):
        assert series_record_kind(value) == value
    for value in (None, "", "  ", "timeline", "Work", 7, ["work"], {"kind": "work"}):
        assert series_record_kind(value) == "unspecified"

    preserved = SeriesRecord("legacy_source", "Legacy Source", kind="timeline")
    assert preserved.effective_kind == "unspecified"
    assert preserved.to_dict()["kind"] == "timeline"


def test_unclassified_source_reads_unspecified_and_unchanged_saves_keep_absence(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    assert "kind" not in _stored_series_row(database, source_id)
    assert database.series[source_id].effective_kind == "unspecified"
    assert database.series[source_id].kind is None

    characters_before = database.characters_path.read_bytes()
    database.save()
    assert "kind" not in _stored_series_row(database, source_id)
    assert database.characters_path.read_bytes() == characters_before

    series_before = database.series_path.read_bytes()
    backups_before = _backup_manifests(database)
    record = database.series[source_id]
    result = CharacterRecordEditService(database).update_series(
        record.id, name=record.name, aliases=record.aliases,
        original_style_tags=record.original_style_tags,
    )
    assert result.backup_directory == Path()
    assert database.series_path.read_bytes() == series_before
    assert _backup_manifests(database) == backups_before
    assert "kind" not in _stored_series_row(database, source_id)


def test_explicit_known_kind_edit_round_trips_and_preserves_the_record(tmp_path):
    database, source_id, hero_id = _database(tmp_path)
    _write_stored_series_row(
        database, source_id,
        {"kind": "work", "future_field": {"keep": True}},
        document_extra={"future_top_level": {"keep": True}},
    )
    observed = database.series[source_id]
    assert observed.kind == "work" and observed.effective_kind == "work"
    assert observed.aliases == ["Work Alias"]
    characters_before = database.characters_path.read_bytes()
    outfits_before = database.outfits_path.read_bytes()
    relationships_before = (
        database.relationship_path.read_bytes()
        if database.relationship_path.exists() else None
    )

    result = CharacterRecordEditService(database).update_series_kind(source_id, "franchise")
    assert result.backup_directory.is_dir()

    reloaded = CharacterDatabase(database.data_dir)
    saved = reloaded.series[source_id]
    assert saved.kind == "franchise" and saved.effective_kind == "franchise"
    assert saved.name == "Example Work"
    assert saved.aliases == ["Work Alias"]
    assert saved.original_style_tags == ["anime style"]
    assert saved.extras["future_field"] == {"keep": True}
    stored = _stored_series_row(reloaded, source_id)
    assert stored["kind"] == "franchise"
    assert stored["future_field"] == {"keep": True}
    document = json.loads(reloaded.series_path.read_text(encoding="utf-8"))
    assert document["future_top_level"] == {"keep": True}
    assert reloaded.characters_path.read_bytes() == characters_before
    assert reloaded.outfits_path.read_bytes() == outfits_before
    reloaded_relationship_bytes = (
        reloaded.relationship_path.read_bytes()
        if reloaded.relationship_path.exists() else None
    )
    assert reloaded_relationship_bytes == relationships_before
    assert reloaded.characters[hero_id].series_id == source_id
    assert reloaded.character_source_id("character", hero_id) == source_id

    series_after_edit = reloaded.series_path.read_bytes()
    repeat = CharacterRecordEditService(reloaded).update_series_kind(source_id, "franchise")
    assert repeat.backup_directory == Path()
    assert reloaded.series_path.read_bytes() == series_after_edit


def test_unrecognized_stored_kind_round_trips_without_authority(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    _write_stored_series_row(
        database, source_id, {"kind": "continuity", "future_field": {"keep": True}},
    )
    observed = database.series[source_id]
    assert observed.kind == "continuity"
    assert observed.effective_kind == "unspecified"

    database.save()
    assert _stored_series_row(database, source_id)["kind"] == "continuity"

    CharacterRecordEditService(database).update_series(
        source_id, name="Renamed Work", aliases=["Work Alias"],
        original_style_tags=["anime style"],
    )
    reloaded = CharacterDatabase(database.data_dir)
    saved = reloaded.series[source_id]
    assert saved.name == "Renamed Work"
    assert saved.kind == "continuity"
    assert saved.effective_kind == "unspecified"
    stored = _stored_series_row(reloaded, source_id)
    assert stored["kind"] == "continuity"
    assert stored["future_field"] == {"keep": True}

    CharacterRecordEditService(reloaded).update_series_kind(source_id, "world")
    assert _stored_series_row(reloaded, source_id)["kind"] == "world"
    assert CharacterDatabase(database.data_dir).series[source_id].effective_kind == "world"


def test_non_string_stored_kind_round_trips_without_authority(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    _write_stored_series_row(database, source_id, {"kind": 7})
    observed = database.series[source_id]
    assert observed.kind == 7
    assert observed.effective_kind == "unspecified"

    database.save()
    assert _stored_series_row(database, source_id)["kind"] == 7
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.series[source_id].kind == 7
    assert reloaded.series[source_id].effective_kind == "unspecified"


def test_explicit_null_stored_kind_round_trips_without_authority(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    _write_stored_series_row(database, source_id, {"kind": None})
    observed = database.series[source_id]
    assert observed.kind is None
    assert observed.kind_present is True
    assert observed.effective_kind == "unspecified"

    database.save()
    assert _stored_series_row(database, source_id)["kind"] is None
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.series[source_id].kind is None
    assert reloaded.series[source_id].effective_kind == "unspecified"
    assert _stored_series_row(reloaded, source_id)["kind"] is None


def test_explicit_unspecified_kind_is_stored_and_reloads_unspecified(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    CharacterRecordEditService(database).update_series_kind(source_id, "unspecified")

    stored = _stored_series_row(database, source_id)
    assert stored["kind"] == "unspecified"
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.series[source_id].kind == "unspecified"
    assert reloaded.series[source_id].effective_kind == "unspecified"


def test_kind_edit_refuses_unreviewed_values_and_missing_records(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    service = CharacterRecordEditService(database)
    before = database.series_path.read_bytes()
    backups_before = _backup_manifests(database)

    for value in ("series", "Work", "", "  ", "continuity", None, 3):
        with pytest.raises(ValueError, match="Character Source kind"):
            service.update_series_kind(source_id, value)
    assert database.series_path.read_bytes() == before
    assert _backup_manifests(database) == backups_before
    assert "kind" not in _stored_series_row(database, source_id)

    with pytest.raises(ValueError, match="no longer available"):
        service.update_series_kind("missing_source", "work")


def test_kind_edit_refuses_stale_series_files(tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    service = CharacterRecordEditService(database)
    other = CharacterDatabase(database.data_dir)
    other.series[source_id].name = "Externally renamed"
    other.save()
    current = database.series_path.read_bytes()

    with pytest.raises(RuntimeError, match="changed after this editor opened"):
        service.update_series_kind(source_id, "work")

    assert database.series_path.read_bytes() == current


def test_kind_edit_readback_mismatch_restores_the_prior_revision(monkeypatch, tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    before = database.series_path.read_bytes()
    import core.character_record_edit as module
    real_payload = module.character_record_storage_payload

    def drop_kind_payload(kind, record, *args, **kwargs):
        payload = real_payload(kind, record, *args, **kwargs)
        payload.pop("kind", None)
        return payload

    monkeypatch.setattr(module, "character_record_storage_payload", drop_kind_payload)
    with pytest.raises(RuntimeError, match="failed read-back verification"):
        CharacterRecordEditService(database).update_series_kind(source_id, "work")

    assert database.series_path.read_bytes() == before
    assert "kind" not in _stored_series_row(database, source_id)
    manifests = _backup_manifests(database)
    assert manifests and json.loads(manifests[-1].read_text(encoding="utf-8"))["status"] == "restored"


def test_kind_edit_rolls_back_a_failed_write(monkeypatch, tmp_path):
    database, source_id, _hero_id = _database(tmp_path)
    before = database.series_path.read_bytes()
    import core.character_record_edit as module
    real_atomic = module._atomic_json

    def fail_target(path, payload):
        real_atomic(path, payload)
        if path == database.series_path:
            raise OSError("synthetic source kind write failure")

    monkeypatch.setattr(module, "_atomic_json", fail_target)
    with pytest.raises(OSError, match="synthetic source kind write failure"):
        CharacterRecordEditService(database).update_series_kind(source_id, "work")

    assert database.series_path.read_bytes() == before
    assert "kind" not in _stored_series_row(database, source_id)
    manifests = _backup_manifests(database)
    assert manifests and json.loads(manifests[-1].read_text(encoding="utf-8"))["status"] == "restored"


def test_pack_record_comparison_keeps_an_explicit_series_kind():
    from core.knowledge_pack import _canonical_record

    legacy = {"id": "source", "name": "Source"}
    assert "kind" not in _canonical_record("series", legacy)
    assert _canonical_record("series", {**legacy, "kind": "work"})["kind"] == "work"
    assert (
        _canonical_record("series", {**legacy, "kind": "continuity"})["kind"]
        == "continuity"
    )
