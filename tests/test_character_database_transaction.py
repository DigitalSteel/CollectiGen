from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from core.character_database import CharacterDatabase
from core.knowledge_relationships import (
    CHARACTER_SOURCE,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore


def _database(tmp_path):
    database = CharacterDatabase(tmp_path / "knowledge")
    source = database.add_series("Old Source")
    hero = database.add_character("Old Character", series_id=source.id)
    outfit = database.add_outfit(
        "Old Outfit", series_id=source.id, character_ids=[hero.id],
    )
    return database, source.id, hero.id, outfit.id


def _files(database):
    return (
        database.series_path,
        database.characters_path,
        database.outfits_path,
    )


def _bytes(database):
    return {path: path.read_bytes() for path in _files(database)}


def _database_manifests(database):
    return set(
        (database.data_dir / "backups" / "character-database-save").glob(
            "*/recovery.json"
        )
    )


@pytest.mark.parametrize("target_name", ("series.json", "characters.json", "outfits.json"))
@pytest.mark.parametrize("phase", ("before", "partial", "after"))
def test_character_database_save_restores_complete_bundle_at_every_failure_phase(
    tmp_path, monkeypatch, target_name, phase,
):
    import core.character_database as module

    database, source_id, character_id, outfit_id = _database(tmp_path)
    before = _bytes(database)
    database.series[source_id].name = "New Source"
    database.characters[character_id].name = "New Character"
    database.outfits[outfit_id].name = "New Outfit"
    target = database.data_dir / target_name
    original = module._atomic_json
    previous_manifests = _database_manifests(database)

    def fail_at_target(path, payload):
        if path != target:
            return original(path, payload)
        if phase == "before":
            raise OSError("synthetic pre-replacement failure")
        if phase == "partial":
            path.write_bytes(b'{"partial":')
            raise OSError("synthetic partial-replacement failure")
        original(path, payload)
        raise OSError("synthetic post-replacement failure")

    monkeypatch.setattr(module, "_atomic_json", fail_at_target)
    with pytest.raises(OSError, match="synthetic"):
        database.save()

    assert _bytes(database) == before
    assert database.series[source_id].name == "Old Source"
    assert database.characters[character_id].name == "Old Character"
    assert database.outfits[outfit_id].name == "Old Outfit"
    created = _database_manifests(database) - previous_manifests
    assert len(created) == 1
    manifest = json.loads(created.pop().read_text(encoding="utf-8"))
    assert manifest["status"] == "restored"
    assert {Path(item["target"]).name for item in manifest["files"]} == {
        "series.json", "characters.json", "outfits.json",
    }


def test_character_database_rejects_stale_instance_and_reloads_current_state(tmp_path):
    database, source_id, _character_id, _outfit_id = _database(tmp_path)
    stale = CharacterDatabase(database.data_dir)
    current = CharacterDatabase(database.data_dir)
    current.series[source_id].name = "Newer Source"
    current.save()
    saved = _bytes(current)
    manifests = _database_manifests(current)

    stale.series[source_id].name = "Stale Source"
    with pytest.raises(RuntimeError, match="changed after this database loaded"):
        stale.save()

    assert _bytes(stale) == saved
    assert stale.series[source_id].name == "Newer Source"
    assert _database_manifests(stale) == manifests


def test_character_database_load_cannot_restore_an_active_transaction(
    tmp_path, monkeypatch,
):
    import core.character_database as module

    database, source_id, character_id, outfit_id = _database(tmp_path)
    database.series[source_id].name = "New Source"
    database.characters[character_id].name = "New Character"
    database.outfits[outfit_id].name = "New Outfit"
    original = module._atomic_json
    loader_errors = []
    started_loader = False

    def write_with_competing_loader(path, payload):
        nonlocal started_loader
        original(path, payload)
        if started_loader or path not in _files(database):
            return
        started_loader = True

        def load_during_save():
            try:
                CharacterDatabase(database.data_dir)
            except BaseException as exc:
                loader_errors.append(exc)

        thread = threading.Thread(target=load_during_save)
        thread.start()
        thread.join(timeout=5)
        assert not thread.is_alive()

    monkeypatch.setattr(module, "_atomic_json", write_with_competing_loader)

    database.save()

    assert len(loader_errors) == 1
    assert isinstance(loader_errors[0], RuntimeError)
    assert "being saved or recovered" in str(loader_errors[0])
    reloaded = CharacterDatabase(database.data_dir)
    assert reloaded.series[source_id].name == "New Source"
    assert reloaded.characters[character_id].name == "New Character"
    assert reloaded.outfits[outfit_id].name == "New Outfit"


def test_character_database_rechecks_staleness_after_pending_manifest(
    tmp_path, monkeypatch,
):
    import core.character_database as module

    database, source_id, _character_id, _outfit_id = _database(tmp_path)
    database.series[source_id].name = "Pending local change"
    original = module._atomic_json
    external_bytes = None
    changed = False

    def change_after_pending_manifest(path, payload):
        nonlocal changed, external_bytes
        original(path, payload)
        if changed or path.name != "recovery.json" or payload.get("status") != "pending":
            return
        changed = True
        external = json.loads(database.series_path.read_text(encoding="utf-8"))
        external["future_external_field"] = "preserve this revision"
        external_bytes = (json.dumps(external, indent=2) + "\n").encode("utf-8")
        database.series_path.write_bytes(external_bytes)

    monkeypatch.setattr(module, "_atomic_json", change_after_pending_manifest)

    with pytest.raises(RuntimeError, match="changed after this database loaded"):
        database.save()

    assert changed
    assert database.series_path.read_bytes() == external_bytes
    manifest = max(_database_manifests(database), key=lambda path: path.stat().st_mtime_ns)
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == "stale"
    assert database._series_extras["future_external_field"] == "preserve this revision"


def test_character_database_rejects_changed_relationship_authority(tmp_path):
    database, _source_id, character_id, _outfit_id = _database(tmp_path)
    relationship_payload = RelationshipStore(database.relationship_path).payload()
    relationship_payload["future_external_field"] = "preserve relationships"
    external_bytes = (json.dumps(relationship_payload, indent=2) + "\n").encode("utf-8")
    database.relationship_path.write_bytes(external_bytes)
    database.characters[character_id].name = "Stale local change"

    with pytest.raises(RuntimeError, match="relationship knowledge changed"):
        database.save()

    assert database.relationship_path.read_bytes() == external_bytes
    assert database.characters[character_id].name == "Old Character"


def test_character_database_readback_mismatch_restores_exact_prior_revision(
    tmp_path, monkeypatch,
):
    import core.character_database as module

    database, _source_id, character_id, _outfit_id = _database(tmp_path)
    before = _bytes(database)
    database.characters[character_id].name = "Changed Character"
    original = module._atomic_json
    previous_manifests = _database_manifests(database)

    def corrupt_character_readback(path, payload):
        if path == database.characters_path:
            payload = json.loads(json.dumps(payload))
            payload["characters"][0]["name"] = "Corrupted Read-back"
        original(path, payload)

    monkeypatch.setattr(module, "_atomic_json", corrupt_character_readback)
    with pytest.raises(RuntimeError, match="exact read-back verification"):
        database.save()

    assert _bytes(database) == before
    assert database.characters[character_id].name == "Old Character"
    created = _database_manifests(database) - previous_manifests
    assert len(created) == 1
    assert json.loads(created.pop().read_text(encoding="utf-8"))["status"] == "restored"


@pytest.mark.parametrize(
    "backup_kind", ("character-database-save", "character-tag-bridge"),
)
@pytest.mark.parametrize("published_prefix", (0, 1, 2, 3))
def test_character_database_load_recovers_every_interrupted_published_prefix(
    tmp_path, published_prefix, backup_kind,
):
    database, source_id, character_id, outfit_id = _database(tmp_path)
    before = _bytes(database)
    paths = tuple(sorted(_files(database), key=lambda value: value.name))
    backup = (
        database.data_dir / "backups" / backup_kind
        / f"pending_{published_prefix}"
    )
    backup.mkdir(parents=True)
    entries = []
    for index, path in enumerate(paths):
        name = f"{index}_{path.name}"
        (backup / name).write_bytes(before[path])
        entries.append({
            "target": str(path.resolve()), "backup": name, "existed": True,
        })
    (backup / "recovery.json").write_text(
        json.dumps({
            "status": "pending",
            "operation": "database-save",
            "kind": "character-knowledge",
            "record_id": "",
            "files": entries,
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    for path in paths[:published_prefix]:
        path.write_bytes(b'{"interrupted": true}\n')

    recovered = CharacterDatabase(database.data_dir)

    assert _bytes(recovered) == before
    assert recovered.series[source_id].name == "Old Source"
    assert recovered.characters[character_id].name == "Old Character"
    assert recovered.outfits[outfit_id].name == "Old Outfit"
    manifest = json.loads((backup / "recovery.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "restored" and manifest["restored_at"]


def test_character_database_preserves_future_schemas_and_unknown_fields(tmp_path):
    database, source_id, character_id, outfit_id = _database(tmp_path)
    paths_and_collections = (
        (database.series_path, "series", source_id),
        (database.characters_path, "characters", character_id),
        (database.outfits_path, "outfits", outfit_id),
    )
    for path, collection, record_id in paths_and_collections:
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["schema_version"] = 99
        payload["future_store_field"] = {"keep": path.name}
        record = next(item for item in payload[collection] if item["id"] == record_id)
        record["future_record_field"] = {"keep": record_id}
        path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    database = CharacterDatabase(database.data_dir)
    database.characters[character_id].aliases.append("Future-safe alias")

    database.save()

    for path, collection, record_id in paths_and_collections:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["schema_version"] == 99
        assert payload["future_store_field"] == {"keep": path.name}
        record = next(item for item in payload[collection] if item["id"] == record_id)
        assert record["future_record_field"] == {"keep": record_id}


@pytest.mark.parametrize("invalid_kind", ("duplicate", "missing_source"))
def test_character_database_rejects_invalid_cross_entity_storage(tmp_path, invalid_kind):
    database, _source_id, _character_id, _outfit_id = _database(tmp_path)
    payload = json.loads(database.characters_path.read_text(encoding="utf-8"))
    if invalid_kind == "duplicate":
        payload["characters"].append(dict(payload["characters"][0]))
        expected = "duplicate stable ID"
    else:
        payload["characters"][0]["series_id"] = "missing_source"
        expected = "references missing Character Source"
    database.characters_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match=expected):
        CharacterDatabase(database.data_dir)


def test_character_database_rejects_ambiguous_character_source_authority(tmp_path):
    database, _source_id, character_id, _outfit_id = _database(tmp_path)
    alternate = database.add_series("Alternate Source")
    relationships = []
    for index, source_id in enumerate(tuple(database.series)[:2]):
        relationships.append(KnowledgeRelationship(
            id=f"source_{index}",
            kind=CHARACTER_SOURCE,
            endpoints=(
                RelationshipEndpoint("character", character_id, "Character"),
                RelationshipEndpoint("character_source", source_id, "Source"),
            ),
            source="test",
            layer="user",
        ))
    assert alternate.id in {item.target_endpoints[0].id for item in relationships}
    store = RelationshipStore(database.relationship_path)
    store.replace(relationships)
    database.relationship_path.write_text(
        json.dumps(store.payload(), indent=2) + "\n", encoding="utf-8",
    )

    with pytest.raises(ValueError, match="ambiguous Character Source IDs"):
        CharacterDatabase(database.data_dir)


@pytest.mark.parametrize(
    ("payload", "expected"),
    (([], "one JSON object"), ({"characters": {}}, "valid characters collection")),
)
def test_character_database_rejects_invalid_character_file_structure(
    tmp_path, payload, expected,
):
    database, _source_id, _character_id, _outfit_id = _database(tmp_path)
    database.characters_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match=expected):
        CharacterDatabase(database.data_dir)


def test_each_public_creation_helper_uses_one_complete_database_transaction(tmp_path):
    database = CharacterDatabase(tmp_path / "knowledge")
    previous = _database_manifests(database)

    source = database.add_series("Example Work")
    after_source = _database_manifests(database)
    character = database.add_character("Example Hero", series_id=source.id)
    after_character = _database_manifests(database)
    database.add_outfit(
        "Example Outfit", series_id=source.id, character_ids=[character.id],
    )
    after_outfit = _database_manifests(database)

    assert len(after_source - previous) == 1
    assert len(after_character - after_source) == 1
    assert len(after_outfit - after_character) == 1
    for manifest_path in after_outfit - previous:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["status"] == "complete"
        assert {Path(item["target"]).name for item in manifest["files"]} == {
            "series.json", "characters.json", "outfits.json",
        }
