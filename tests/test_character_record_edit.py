from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from core import CharacterDatabase,CharacterRecordEditService,CharacterTagBridge,TagDatabase
from core.knowledge_relationships import (
    ASSOCIATED_CHARACTER,CHARACTER_SOURCE,ENTITY_TAG,VERSION_OF,
    KnowledgeRelationship,RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore


def _database(tmp_path):
    database=CharacterDatabase(tmp_path / "knowledge")
    source=database.add_series("Example Work")
    hero=database.add_character(
        "Example Hero",series_id=source.id,aliases=["Hero Alias"],plain_language=["calm hero"],
        knowledge_tag={"tag_id":"tag_hero","status":"reviewed","basis":"manual_review"},
    )
    outfit=database.add_outfit(
        "Winter Outfit",series_id=source.id,character_ids=[hero.id],aliases=["Snow Clothes"],
        knowledge_tag={"tag_id":"tag_outfit","status":"reviewed","basis":"manual_review"},
    )
    return database,source,hero,outfit


def _wait_for_autosave(dialog,app,timeout=5.0):
    from PySide6.QtTest import QTest

    deadline=time.perf_counter()+timeout
    while dialog._save_task is not None and time.perf_counter()<deadline:
        QTest.qWait(10); app.processEvents()
    assert dialog._save_task is None,(dialog._last_error,getattr(dialog._save_task,"state",""),getattr(dialog._save_task,"error",""))


def test_character_variation_and_outfit_collection_round_trip(tmp_path):
    database=CharacterDatabase(tmp_path/"knowledge")
    source=database.add_series("Example Work")
    hero=database.add_character("Example Hero",series_id=source.id)
    variant=database.add_character(
        "Example Hero Alter",series_id=source.id,
        base_character_id=hero.id,variant_type="form",
        knowledge_tag={"tag_id":"example_hero_alter","status":"reviewed"},
    )
    unnamed_outfit=database.add_outfit(
        "Original Outfit Collection",series_id=source.id,character_ids=[hero.id],
        sdxl_tags=["white shirt","striped skirt"],style_tags=["casual clothes"],
    )

    reloaded=CharacterDatabase(database.data_dir)

    assert reloaded.characters[variant.id].base_character_id==hero.id
    assert reloaded.characters[variant.id].variant_type=="form"
    assert reloaded.characters[variant.id].knowledge_tag["tag_id"]=="example_hero_alter"
    saved_outfit=reloaded.outfits[unnamed_outfit.id]
    assert saved_outfit.knowledge_tag=={}
    assert saved_outfit.sdxl_tags==["white shirt","striped skirt"]
    assert saved_outfit.style_tags==["casual clothes"]


def _identity_tags(tmp_path):
    tags=TagDatabase(tmp_path / "tags.json")
    character=tags.add_known_tag("New Character",category="character_identity")
    outfit=tags.add_known_tag("New Outfit",category="character_outfit")
    owner=tags.add_known_tag("Example Hero",category="character_identity")
    tags.save()
    return tags,character,outfit,owner


def test_character_services_use_inherited_category_roles(tmp_path):
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR

    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    source_category=categories.add("Game Sources",parent_id="copyright_series")
    character_category=categories.add("Supporting Cast",parent_id="character_identity")
    outfit_category=categories.add("Seasonal Outfits",parent_id="character_outfit")
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("Role Work",category=source_category.id)
    character_tag=tags.add_known_tag("Role Hero",category=character_category.id)
    outfit_tag=tags.add_known_tag("Role Hero Summer",category=outfit_category.id)
    tags.save()
    database=CharacterDatabase(tmp_path/"knowledge")
    source=database.add_series(
        "Role Work",knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"},
    )
    hero=database.add_character(
        "Role Hero",series_id=source.id,
        knowledge_tag={"tag_id":character_tag.id,"status":"reviewed"},
    )
    database.add_outfit(
        "Role Hero Summer",series_id=source.id,character_ids=[hero.id],
        knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"},
    )

    report=CharacterTagBridge(tags,database,categories).report()
    assert report.row("series",source.id).status=="linked"
    assert report.row("character",hero.id).status=="linked"
    service=CharacterRecordEditService(database,tags,categories)
    assert service.source_tag_error((source_tag.id,))==""
    assert service.outfit_tag_error((outfit_tag.id,),source_tag_id=source_tag.id)==""


def test_linked_character_and_outfit_creation_is_stale_safe_and_read_back_verified(tmp_path):
    database,source,hero,_outfit=_database(tmp_path); tags,character_tag,outfit_tag,owner_tag=_identity_tags(tmp_path)
    database.characters[hero.id].knowledge_tag={"tag_id":owner_tag.id,"status":"reviewed","basis":"test"}; database.save()
    service=CharacterRecordEditService(database,tags)

    character_result=service.create_character(
        character_tag.id,name="Brand New Character",series_id=source.id,identity_type="canonical",
        aliases=["New Alias"],sdxl_tags=["blue eyes"],plain_language=["A new character."],
        original_style_tags=["new style"],origin_label="Example",creator="Tester",
    )
    created=database.characters[character_result.record_id]
    assert created.knowledge_tag["tag_id"]==character_tag.id and created.knowledge_tag["basis"]=="manual_create"
    assert created.series_id==source.id and created.aliases==["New Alias"]
    assert database.entity_tag_id("character",created.id)==character_tag.id
    assert database.character_source_id("character",created.id)==source.id
    assert character_result.backup_directory.is_dir()

    outfit_result=service.create_outfit(
        outfit_tag.id,name="Brand New Outfit",series_id=source.id,character_ids=[hero.id,hero.id],
        aliases=["New Clothes"],sdxl_tags=["white shirt"],plain_language=["A new outfit."],
        style_tags=["new style"],notes="Created from Tag Details.",
    )
    created_outfit=database.outfits[outfit_result.record_id]
    assert created_outfit.character_ids==[hero.id]
    assert created_outfit.knowledge_tag["tag_id"]==outfit_tag.id
    assert database.entity_tag_id("outfit",created_outfit.id)==outfit_tag.id
    assert database.character_source_id("outfit",created_outfit.id)==source.id
    assert database.associated_character_ids(created_outfit.id)==(hero.id,)
    assert created_outfit.notes=="Created from Tag Details."
    assert len([
        item for item in RelationshipStore(database.relationship_path).relationships.values()
        if item.kind==ENTITY_TAG and not item.disabled
    ])==2


def test_linked_collection_creation_rejects_representative_as_component(tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    tags,character_tag,outfit_tag,owner_tag=_identity_tags(tmp_path)
    database.characters[hero.id].knowledge_tag={
        "tag_id":owner_tag.id,"status":"reviewed","basis":"test",
    }
    database.save()
    service=CharacterRecordEditService(database,tags)

    with pytest.raises(ValueError,match="representative SDXL Tag, not a component"):
        service.create_character(
            character_tag.id,name="Brand New Character",series_id=source.id,
            identity_type="canonical",sdxl_tags=["New Character"],
        )
    with pytest.raises(ValueError,match="representative SDXL Tag, not a component"):
        service.create_outfit(
            outfit_tag.id,name="Brand New Outfit",series_id=source.id,
            character_ids=[hero.id],aliases=["New Clothes"],sdxl_tags=["New Clothes"],
        )


def test_existing_local_representative_component_is_preserved_until_reviewed(tmp_path):
    database,source,hero,outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    outfit_tag=tags.add_known_tag("Winter Outfit",category="character_outfit")
    tags.save()
    outfit.knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed","basis":"legacy"}
    outfit.sdxl_tags=["Winter Outfit","white shirt"]
    database.save()

    CharacterRecordEditService(database,tags).update_outfit(
        outfit.id,name=outfit.name,series_id=source.id,character_ids=[hero.id],
        aliases=outfit.aliases,sdxl_tags=outfit.sdxl_tags,
        plain_language=outfit.plain_language,style_tags=outfit.style_tags,
        notes="Reviewed without rewriting legacy components.",
    )

    assert database.outfits[outfit.id].sdxl_tags==["Winter Outfit","white shirt"]


def test_linked_character_source_creation_and_edit_are_verified_and_preserve_tag_link(tmp_path):
    database,_source,_hero,_outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("New Character Source",category="copyright_series")
    tags.save()
    service=CharacterRecordEditService(database,tags)

    created=service.create_series(
        source_tag.id,name="New Character Source",aliases=["Source Alias"],
        original_style_tags=["source style"],
    )

    record=database.series[created.record_id]
    assert record.knowledge_tag["tag_id"]==source_tag.id
    assert record.aliases==["Source Alias"] and record.original_style_tags==["source style"]
    updated=service.update_series(
        record.id,name="New Character Source Prime",aliases=["Source Alias","Prime Alias"],
        original_style_tags=["updated style"],
    )
    saved=database.series[record.id]
    assert updated.backup_directory.is_dir()
    assert saved.name=="New Character Source Prime"
    assert saved.knowledge_tag["tag_id"]==source_tag.id


def test_typed_record_creation_requires_the_role_specific_category(tmp_path):
    database,_source,_hero,_outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    character_tag=tags.add_known_tag("Role Character",category="character_identity")
    outfit_tag=tags.add_known_tag("Role Outfit",category="character_outfit")
    source_tag=tags.add_known_tag("Role Source",category="copyright_series")
    tags.save()

    with pytest.raises(ValueError,match="Character Source"):
        CharacterRecordEditService(database,tags).create_series(
            character_tag.id,name="Wrong Source Role",
        )
    with pytest.raises(ValueError,match="Character Outfit"):
        CharacterRecordEditService(database,tags).create_outfit(
            character_tag.id,name="Wrong Outfit Role",series_id=None,
        )
    with pytest.raises(ValueError,match="Character Identity"):
        CharacterRecordEditService(database,tags).create_character(
            outfit_tag.id,name="Wrong Character Role",series_id=None,identity_type="original",
        )
    assert source_tag.category=="copyright_series"


def test_linked_creation_rejects_existing_candidate_and_stale_tag_database(tmp_path):
    database,_source,_hero,_outfit=_database(tmp_path); tags,character_tag,outfit_tag,_owner_tag=_identity_tags(tmp_path)
    database.add_character("New Character")
    with pytest.raises(ValueError,match="Review Character Tag Links"):
        CharacterRecordEditService(database,tags).create_character(
            character_tag.id,name="Different display",series_id=None,identity_type="original",
        )

    service=CharacterRecordEditService(database,tags)
    tags.add_known_tag("External change",category="character_identity"); tags.save()
    before=database.outfits_path.read_bytes()
    with pytest.raises(RuntimeError,match="System Knowledge changed"):
        service.create_outfit(outfit_tag.id,name="New Outfit",series_id=None)
    assert database.outfits_path.read_bytes()==before


def test_linked_creation_honors_reviewed_exclusion_from_same_name_record(tmp_path):
    database,source,_hero,_outfit=_database(tmp_path); tags,character_tag,_outfit_tag,_owner_tag=_identity_tags(tmp_path)
    competitor=database.add_character("New Character",series_id=source.id)
    competitor.knowledge_tag={
        "status":"reviewed_exclusions","excluded_tag_ids":[character_tag.id],"source":"character_tag_bridge",
    }
    database.save()

    result=CharacterRecordEditService(database,tags).create_character(
        character_tag.id,name="New Character",series_id=None,identity_type="original",
    )

    assert result.record_id in database.characters
    assert database.characters[result.record_id].knowledge_tag["tag_id"]==character_tag.id


def test_character_record_edit_preserves_link_unknown_fields_and_creates_backup(tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    payload=json.loads(database.characters_path.read_text(encoding="utf-8"))
    stored=next(item for item in payload["characters"] if item["id"]==hero.id)
    stored["future_field"]={"keep":True}
    database.characters_path.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    database.load()
    original_link=dict(database.characters[hero.id].knowledge_tag)

    result=CharacterRecordEditService(database).update_character(
        hero.id,name="Example Hero Prime",series_id=source.id,identity_type="canonical",
        aliases=["Hero Alias","Prime"],sdxl_tags=["example hero","example hero"],
        plain_language=["calm hero","blue eyes"],original_style_tags=["anime style"],
        origin_label="Example origin",creator="Example creator",
    )

    saved=database.characters[hero.id]
    assert saved.name=="Example Hero Prime" and saved.aliases==["Hero Alias","Prime"]
    assert saved.sdxl_tags==["example hero"] and saved.default_tags==["example hero"]
    assert saved.extras["future_field"]=={"keep":True}
    assert saved.knowledge_tag==original_link
    assert result.backup_directory.is_dir()
    manifest=json.loads((result.backup_directory / "recovery.json").read_text(encoding="utf-8"))
    assert manifest["status"]=="complete" and manifest["record_id"]==hero.id


def test_outfit_record_edit_uses_stable_character_ids_and_preserves_link(tmp_path):
    database,source,hero,outfit=_database(tmp_path)
    second=database.add_character("Second Hero",series_id=source.id)
    original_link=dict(database.outfits[outfit.id].knowledge_tag)

    CharacterRecordEditService(database).update_outfit(
        outfit.id,name="Winter Outfit",series_id=source.id,character_ids=[second.id,hero.id,second.id],
        aliases=["Snow Clothes"],sdxl_tags=["winter clothes"],plain_language=["warm outfit"],
        style_tags=["winter style"],notes="Reviewed outfit.",
    )

    saved=database.outfits[outfit.id]
    assert saved.character_ids==[second.id,hero.id]
    assert saved.plain_language==["warm outfit"] and saved.notes=="Reviewed outfit."
    assert saved.knowledge_tag==original_link


def test_explicit_outfit_relationship_review_materializes_canonical_authority_without_record_churn(tmp_path):
    database,source,hero,outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    tags.save()
    database.series[source.id].knowledge_tag={
        "tag_id":source_tag.id,"status":"reviewed",
    }
    database.save()
    before_outfit=database.outfits_path.read_bytes()

    result=CharacterRecordEditService(database,tags).update_outfit(
        outfit.id,name=outfit.name,series_id=source.id,
        character_ids=outfit.character_ids,aliases=outfit.aliases,
        sdxl_tags=outfit.sdxl_tags,plain_language=outfit.plain_language,
        style_tags=outfit.style_tags,notes=outfit.notes,
        source_tag_id=source_tag.id,source_tag_explicit=True,
        character_ids_explicit=True,
    )

    assert database.outfits_path.read_bytes()!=before_outfit
    stored=json.loads(database.outfits_path.read_text(encoding="utf-8"))["outfits"][0]
    assert "series_id" not in stored and "character_ids" not in stored
    assert database.character_source_id("outfit",outfit.id)==source.id
    assert database.associated_character_ids(outfit.id)==(hero.id,)
    manifest=json.loads((result.backup_directory/"recovery.json").read_text(encoding="utf-8"))
    assert {Path(item["target"]).name for item in manifest["files"]}=={
        "outfits.json","relationships.json",
    }


def test_character_record_edit_rejects_stale_files_without_overwrite(tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    service=CharacterRecordEditService(database)
    other=CharacterDatabase(database.data_dir)
    other.characters[hero.id].creator="External editor"
    other.save()
    current=database.characters_path.read_bytes()

    with pytest.raises(RuntimeError,match="changed after this editor opened"):
        service.update_character(
            hero.id,name=hero.name,series_id=source.id,identity_type=hero.identity_type,
            aliases=hero.aliases,sdxl_tags=hero.sdxl_tags,plain_language=hero.plain_language,
            original_style_tags=hero.original_style_tags,origin_label=hero.origin_label,creator="Local editor",
        )

    assert database.characters_path.read_bytes()==current


def test_character_record_edit_rejects_stale_canonical_relationships(tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    service=CharacterRecordEditService(database)
    database.relationship_path.write_text(
        json.dumps({"schema_version":1,"relationships":[],"external":True})+"\n",
        encoding="utf-8",
    )
    before=database.characters_path.read_bytes()

    with pytest.raises(RuntimeError,match="changed after this editor opened"):
        service.update_character(
            hero.id,name="Local change",series_id=source.id,identity_type=hero.identity_type,
            aliases=hero.aliases,sdxl_tags=hero.sdxl_tags,plain_language=hero.plain_language,
            original_style_tags=hero.original_style_tags,origin_label=hero.origin_label,creator=hero.creator,
        )

    assert database.characters_path.read_bytes()==before


def test_character_record_edit_rolls_back_failed_write(monkeypatch,tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    before=database.characters_path.read_bytes()
    import core.character_record_edit as module
    real_atomic=module._atomic_json

    def fail_target(path,payload):
        real_atomic(path,payload)
        if path==database.characters_path:
            raise OSError("synthetic write failure")

    monkeypatch.setattr(module,"_atomic_json",fail_target)
    with pytest.raises(OSError,match="synthetic write failure"):
        CharacterRecordEditService(database).update_character(
            hero.id,name="Changed",series_id=source.id,identity_type=hero.identity_type,
            aliases=hero.aliases,sdxl_tags=hero.sdxl_tags,plain_language=hero.plain_language,
            original_style_tags=hero.original_style_tags,origin_label=hero.origin_label,creator=hero.creator,
        )

    assert database.characters_path.read_bytes()==before
    restored=list((database.data_dir / "backups" / "character-record-edit").glob("*/recovery.json"))
    assert restored and json.loads(restored[-1].read_text(encoding="utf-8"))["status"]=="restored"


def test_linked_character_creation_rolls_back_failed_write(monkeypatch,tmp_path):
    database,_source,_hero,_outfit=_database(tmp_path)
    tags,character_tag,_outfit_tag,_owner_tag=_identity_tags(tmp_path)
    before=database.characters_path.read_bytes()
    import core.character_record_edit as module
    real_atomic=module._atomic_json

    def fail_target(path,payload):
        real_atomic(path,payload)
        if path==database.characters_path:
            raise OSError("synthetic creation failure")

    monkeypatch.setattr(module,"_atomic_json",fail_target)
    with pytest.raises(OSError,match="synthetic creation failure"):
        CharacterRecordEditService(database,tags).create_character(
            character_tag.id,name="Created Then Restored",series_id=None,identity_type="original",
        )

    assert database.characters_path.read_bytes()==before
    assert not database.relationship_path.exists()
    assert all(record.name!="Created Then Restored" for record in database.characters.values())
    restored=list((database.data_dir / "backups" / "character-record-edit").glob("*/recovery.json"))
    assert restored and json.loads(restored[-1].read_text(encoding="utf-8"))["status"]=="restored"


def test_character_record_edit_recovers_interrupted_pending_transaction(tmp_path):
    database,_source,hero,_outfit=_database(tmp_path)
    original=database.characters_path.read_bytes()
    backup=database.data_dir / "backups" / "character-record-edit" / "pending_test"
    backup.mkdir(parents=True)
    (backup / "0_characters.json").write_bytes(original)
    database.characters[hero.id].name="Interrupted value"
    database.save()
    manifest={
        "status":"pending","kind":"character","record_id":hero.id,
        "file":{"target":str(database.characters_path.resolve()),"backup":"0_characters.json","existed":True},
    }
    (backup / "recovery.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")

    restored=CharacterRecordEditService.recover_interrupted(database.data_dir)

    assert restored==[backup]
    assert database.characters_path.read_bytes()==original
    saved_manifest=json.loads((backup / "recovery.json").read_text(encoding="utf-8"))
    assert saved_manifest["status"]=="restored" and saved_manifest["restored_at"]


def test_character_relationship_edit_links_source_tag_and_updates_outfit_inverse_atomically(tmp_path):
    database,source,hero,outfit=_database(tmp_path)
    second=database.add_outfit("Summer Outfit",series_id=source.id)
    legacy=database.add_outfit("Legacy Outfit",series_id=source.id,character_ids=[hero.id])
    tags=TagDatabase(tmp_path / "tags.json")
    hero_tag=tags.add_known_tag("Example Hero (Example Work)",category="character_identity")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    winter_tag=tags.add_known_tag("Winter Outfit",category="character_outfit")
    summer_tag=tags.add_known_tag("Summer Outfit",category="character_outfit")
    tags.save()
    database.characters[hero.id].knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    database.outfits[outfit.id].knowledge_tag={"tag_id":winter_tag.id,"status":"reviewed"}
    database.outfits[second.id].knowledge_tag={"tag_id":summer_tag.id,"status":"reviewed"}
    database.series[source.id].knowledge_tag={
        "tag_id":source_tag.id,"status":"reviewed","basis":"manual_review",
    }
    database.series[source.id].extras["future_source_field"]={"keep":True}
    database.save()

    result=CharacterRecordEditService(database,tags).update_character(
        hero.id,name=hero.name,series_id=source.id,identity_type=hero.identity_type,
        aliases=hero.aliases,sdxl_tags=hero.sdxl_tags,plain_language=hero.plain_language,
        original_style_tags=hero.original_style_tags,origin_label=hero.origin_label,creator=hero.creator,
        source_tag_id=source_tag.id,source_tag_explicit=True,outfit_tag_ids=(summer_tag.id,),
    )

    assert database.characters[hero.id].series_id==source.id
    assert database.series[source.id].knowledge_tag["tag_id"]==source_tag.id
    assert database.series[source.id].knowledge_tag["basis"]=="manual_review"
    assert database.series[source.id].extras["future_source_field"]=={"keep":True}
    assert hero.id not in database.outfits[outfit.id].character_ids
    assert hero.id in database.outfits[second.id].character_ids
    assert hero.id in database.outfits[legacy.id].character_ids
    manifest=json.loads((result.backup_directory/"recovery.json").read_text(encoding="utf-8"))
    assert manifest["status"]=="complete"
    assert {Path(item["target"]).name for item in manifest["files"]}=={
        "characters.json","outfits.json","relationships.json",
    }
    assert database.character_source_id("character",hero.id)==source.id
    assert database.associated_character_ids(second.id)==(hero.id,)
    assert database.associated_character_ids(outfit.id)==()


def test_character_version_edit_saves_canonical_relationship_and_projection_atomically(tmp_path):
    database,source,hero,_outfit=_database(tmp_path)
    variant=database.add_character(
        "Example Hero Form",series_id=source.id,identity_type="canonical",
    )

    result=CharacterRecordEditService(database).update_character(
        variant.id,name=variant.name,series_id=source.id,
        identity_type=variant.identity_type,aliases=variant.aliases,
        sdxl_tags=variant.sdxl_tags,plain_language=variant.plain_language,
        original_style_tags=variant.original_style_tags,
        origin_label=variant.origin_label,creator=variant.creator,
        base_character_id=hero.id,variant_type="form",version_explicit=True,
    )

    assert database.characters[variant.id].base_character_id==hero.id
    assert database.characters[variant.id].variant_type=="form"
    assert database.version_of(variant.id)==(hero.id,"form")
    relationship=database.character_relationship(VERSION_OF,"character",variant.id)
    assert relationship.represented and relationship.target_id==hero.id
    assert relationship.details["variant_type"]=="form"
    manifest=json.loads((result.backup_directory/"recovery.json").read_text(encoding="utf-8"))
    assert {Path(item["target"]).name for item in manifest["files"]}=={
        "relationships.json",
    }


def test_unresolved_canonical_character_relationships_survive_unrelated_edits(tmp_path):
    database,source,hero,outfit=_database(tmp_path)
    base=database.add_character("Broader Hero",series_id=source.id)
    hero.base_character_id=base.id
    hero.variant_type="form"
    database.save()
    relationships=(
        KnowledgeRelationship(
            "blocked_source",CHARACTER_SOURCE,
            (RelationshipEndpoint("character",hero.id),RelationshipEndpoint("character_source",source.id)),
            disabled=True,source="test",layer="user",
        ),
        KnowledgeRelationship(
            "blocked_version",VERSION_OF,
            (RelationshipEndpoint("character",hero.id),RelationshipEndpoint("character",base.id)),
            disabled=True,source="test",layer="user",
        ),
        KnowledgeRelationship(
            "blocked_owner",ASSOCIATED_CHARACTER,
            (RelationshipEndpoint("outfit",outfit.id),RelationshipEndpoint("character",hero.id)),
            disabled=True,source="test",layer="user",
        ),
    )
    store=RelationshipStore(database.relationship_path)
    store.replace(relationships)
    database.relationship_path.write_text(json.dumps(store.payload())+"\n",encoding="utf-8")
    database.load()
    before_relationships=database.relationship_path.read_bytes()

    CharacterRecordEditService(database).update_character(
        hero.id,name=hero.name,series_id=source.id,identity_type=hero.identity_type,
        aliases=hero.aliases,sdxl_tags=hero.sdxl_tags,
        plain_language=hero.plain_language,original_style_tags=hero.original_style_tags,
        origin_label=hero.origin_label,creator="Unrelated edit",
        source_tag_explicit=False,version_explicit=False,
    )
    CharacterRecordEditService(database).update_outfit(
        outfit.id,name=outfit.name,series_id=source.id,
        character_ids=(),character_ids_explicit=False,
        aliases=outfit.aliases,sdxl_tags=outfit.sdxl_tags,
        plain_language=outfit.plain_language,style_tags=outfit.style_tags,
        notes="Unrelated edit",source_tag_explicit=False,
    )

    assert database.characters[hero.id].series_id is None
    assert database.characters[hero.id].base_character_id is None
    assert database.outfits[outfit.id].character_ids==[]
    assert database.character_source_id("character",hero.id)==""
    assert database.version_of(hero.id)==("","")
    assert database.associated_character_ids(outfit.id)==()
    assert database.relationship_path.read_bytes()==before_relationships


def test_character_relationship_write_failure_restores_projection_and_canonical_store(
    monkeypatch,tmp_path,
):
    import core.character_record_edit as edit_module

    database,source,hero,_outfit=_database(tmp_path)
    variant=database.add_character("Example Hero Form",series_id=source.id)
    before_character=database.characters_path.read_bytes()
    before_relationship=(
        database.relationship_path.read_bytes()
        if database.relationship_path.exists() else None
    )
    real_atomic=edit_module._atomic_json

    def fail_relationship(path,payload):
        real_atomic(path,payload)
        if path==database.relationship_path:
            raise OSError("synthetic canonical relationship failure")

    monkeypatch.setattr(edit_module,"_atomic_json",fail_relationship)
    with pytest.raises(OSError,match="synthetic canonical relationship failure"):
        CharacterRecordEditService(database).update_character(
            variant.id,name=variant.name,series_id=source.id,
            identity_type=variant.identity_type,aliases=variant.aliases,
            sdxl_tags=variant.sdxl_tags,plain_language=variant.plain_language,
            original_style_tags=variant.original_style_tags,
            origin_label=variant.origin_label,creator=variant.creator,
            base_character_id=hero.id,variant_type="form",version_explicit=True,
        )

    assert database.characters_path.read_bytes()==before_character
    assert (
        database.relationship_path.read_bytes()
        if database.relationship_path.exists() else None
    )==before_relationship
    manifest=next(
        (database.data_dir/"backups"/"character-record-edit").glob("*/recovery.json")
    )
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="restored"


def test_parenthetical_character_name_suggests_exact_source_and_outfit_tags(tmp_path):
    database=CharacterDatabase(tmp_path/"knowledge")
    source=database.add_series("Fate")
    outfit=database.add_outfit("Alter Swimsuit Rider",series_id=source.id)
    tags=TagDatabase(tmp_path/"tags.json")
    character_tag=tags.add_known_tag(
        "Artoria Pendragon (Alter Swimsuit Rider) (Fate)",
        category="character_identity",
    )
    source_tag=tags.add_known_tag("Fate",category="copyright_series")
    outfit_tag=tags.add_known_tag("Alter Swimsuit Rider",category="character_outfit")
    tags.save()
    database.series[source.id].knowledge_tag={
        "tag_id":source_tag.id,"status":"reviewed","basis":"manual_review",
    }
    database.outfits[outfit.id].knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    database.save()
    service=CharacterRecordEditService(database,tags)

    suggestions=service.relationship_suggestions(character_tag.id)

    assert suggestions.source_tag_id==source_tag.id
    assert suggestions.outfit_tag_ids==(outfit_tag.id,)
    assert suggestions.review_notes==()
    created=service.create_character(
        character_tag.id,name=character_tag.display,series_id=None,identity_type="canonical",
        source_tag_id=suggestions.source_tag_id,outfit_tag_ids=suggestions.outfit_tag_ids,
    )
    assert database.characters[created.record_id].series_id==source.id
    assert database.series[source.id].knowledge_tag["tag_id"]==source_tag.id
    assert created.record_id in database.outfits[outfit.id].character_ids


def test_unreviewed_exact_source_candidate_routes_to_bridge_before_character_edit(tmp_path):
    database=CharacterDatabase(tmp_path/"knowledge")
    source=database.add_series("Equestria Girls")
    tags=TagDatabase(tmp_path/"tags.json")
    character_tag=tags.add_known_tag(
        "Applejack (Equestria Girls)",category="character_identity",
    )
    source_tag=tags.add_known_tag("Equestria Girls",category="copyright_series")
    tags.save()
    service=CharacterRecordEditService(database,tags)

    suggestions=service.relationship_suggestions(character_tag.id)

    assert not suggestions.source_tag_id
    assert any("has not been reviewed" in note for note in suggestions.review_notes)
    assert CharacterTagBridge(tags,database).report().row("series",source.id).tag_ids==(source_tag.id,)


def test_character_relationship_bundle_rolls_back_character_and_outfit_files(monkeypatch,tmp_path):
    import core.character_record_edit as edit_module

    database=CharacterDatabase(tmp_path/"knowledge")
    source=database.add_series("Fate")
    outfit=database.add_outfit("Alter Swimsuit Rider",series_id=source.id)
    tags=TagDatabase(tmp_path/"tags.json")
    character_tag=tags.add_known_tag("Artoria Pendragon (Fate)",category="character_identity")
    source_tag=tags.add_known_tag("Fate",category="copyright_series")
    outfit_tag=tags.add_known_tag("Alter Swimsuit Rider",category="character_outfit")
    tags.save()
    database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    database.outfits[outfit.id].knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    database.save()
    before={path:path.read_bytes() for path in (
        database.series_path,database.characters_path,database.outfits_path,
    )}
    original=edit_module._atomic_json

    def fail_relationships(path,payload):
        if path==database.relationship_path:
            raise OSError("simulated relationship write failure")
        original(path,payload)

    monkeypatch.setattr(edit_module,"_atomic_json",fail_relationships)
    with pytest.raises(OSError,match="simulated relationship write failure"):
        CharacterRecordEditService(database,tags).create_character(
            character_tag.id,name=character_tag.display,series_id=None,
            identity_type="canonical",source_tag_id=source_tag.id,
            outfit_tag_ids=(outfit_tag.id,),
        )

    assert {path:path.read_bytes() for path in before}==before
    manifests=list((database.data_dir/"backups"/"character-record-edit").glob("*/recovery.json"))
    assert len(manifests)==1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"]=="restored"


def test_parenthetical_relationship_inference_keeps_ambiguous_or_nested_names_for_review(tmp_path):
    database=CharacterDatabase(tmp_path/"knowledge")
    database.add_series("Example Work")
    tags=TagDatabase(tmp_path/"tags.json")
    ambiguous=tags.add_known_tag("Hero (Work)",category="character_identity")
    first=tags.add_known_tag("First Work",category="copyright_series")
    second=tags.add_known_tag("Second Work",category="copyright_series")
    first.aliases=["Work"]; second.aliases=["Work"]
    nested=tags.add_known_tag("Hero (Variant (Work))",category="character_identity")
    tags.save()
    service=CharacterRecordEditService(database,tags)

    ambiguous_result=service.relationship_suggestions(ambiguous.id)
    nested_result=service.relationship_suggestions(nested.id)

    assert not ambiguous_result.source_tag_id
    assert any("multiple SDXL Tags" in value for value in ambiguous_result.review_notes)
    assert not nested_result.source_tag_id
    assert any("Nested parenthetical" in value for value in nested_result.review_notes)


def test_linked_character_dialog_autosaves_without_navigation(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication,QMessageBox
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    warnings=[]
    monkeypatch.setattr(
        QMessageBox,"warning",
        lambda *_args: warnings.append(_args[-1] if _args else "warning"),
    )
    database,source,hero,outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path / "tags.json")
    tag=tags.add_known_tag("Example Hero",category="character_identity")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    outfit_tag=tags.add_known_tag("Winter Outfit",category="character_outfit")
    tags.save()
    database.characters[hero.id].knowledge_tag={"tag_id":tag.id,"status":"reviewed","basis":"manual_review"}
    database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed","basis":"manual_review"}
    database.outfits[outfit.id].knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed","basis":"manual_review"}
    database.save()
    categories=CategoryRegistry(DEFAULTS_DIR / "categories.json",tmp_path / "categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags),tags,categories,kind="Characters",record_id=hero.id,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.source_tags.values()==(source_tag.id,)
        assert dialog.outfits.values()==(outfit_tag.id,)
        assert dialog.source_tags.add_button.text()=="Choose Character Source…"
        assert dialog.sdxl_tags.add_button.text()=="Add Collection Component SDXL Tag"
        dialog.name.setText("Example Hero Prime")
        dialog._queue_save()
        dialog._flush()
        _wait_for_autosave(dialog,app)
        assert dialog.saved and not dialog._dirty,dialog._last_error
        assert database.characters[hero.id].name=="Example Hero Prime"
        assert "Saved typed Character Knowledge automatically" in dialog.status.text()
        assert database.characters[hero.id].knowledge_tag["tag_id"]==tag.id
        assert not database.relationship_path.exists()
    finally:
        dialog.close(); app.processEvents()
    assert not warnings,dialog._last_error


def test_character_autosave_coalesces_snapshot_and_keeps_qt_responsive(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,source,_hero,_outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    tags.save()
    database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    database.save()
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags,categories),tags,categories,
        kind="Series",record_id=source.id,
    )
    calls=[]
    update=dialog.service.update_series

    def delayed_update(record_id,**values):
        calls.append(values["name"])
        time.sleep(0.15)
        return update(record_id,**values)

    monkeypatch.setattr(dialog.service,"update_series",delayed_update)
    dialog.show(); app.processEvents()
    try:
        dialog.name.setText("Example Work Prime"); dialog._queue_save()
        dialog.name.setText("Example Work Final"); dialog._queue_save()
        heartbeat=[]
        QTimer.singleShot(0,lambda:heartbeat.append(True))
        started=time.perf_counter(); dialog._flush()
        assert time.perf_counter()-started<0.05
        app.processEvents()
        assert heartbeat==[True]
        assert dialog._save_task is not None
        dialog.reject(); app.processEvents()
        assert dialog.isVisible()
        _wait_for_autosave(dialog,app)
        assert not dialog.isVisible()
        assert calls==["Example Work Final"]
        assert database.series[source.id].name=="Example Work Final"
        assert dialog.flush_pending()
    finally:
        dialog.close(); app.processEvents()


def test_linked_outfit_dialog_edits_associated_characters_as_tag_links(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry,TagDatabase
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,source,hero,outfit=_database(tmp_path)
    second=database.add_character("Second Hero",series_id=source.id)
    tags=TagDatabase(tmp_path / "tags.json")
    hero_tag=tags.add_known_tag("Example Hero",category="character_identity")
    second_tag=tags.add_known_tag("Second Hero",category="character_identity")
    outfit_tag=tags.add_known_tag("Winter Outfit",category="character_outfit")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    tags.save()
    database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    database.characters[hero.id].knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    database.characters[second.id].knowledge_tag={"tag_id":second_tag.id,"status":"reviewed"}
    database.outfits[outfit.id].knowledge_tag={"tag_id":outfit_tag.id,"status":"reviewed"}
    database.save()
    categories=CategoryRegistry(DEFAULTS_DIR / "categories.json",tmp_path / "categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags,categories),tags,categories,kind="Outfits",record_id=outfit.id,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.source_tags.values()==(source_tag.id,)
        assert dialog.characters.values()==(hero_tag.id,)
        assert dialog.sdxl_tags.add_button.text()=="Add Collection Component SDXL Tag"
        dialog.characters.set_values((second_tag.id,))
        dialog._associated_characters_changed(); dialog._flush()
        _wait_for_autosave(dialog,app)
        assert dialog.saved and database.outfits[outfit.id].character_ids==[second.id]
        assert database.outfits[outfit.id].knowledge_tag["tag_id"]==outfit_tag.id
    finally:
        dialog.close(); app.processEvents()


def test_linked_character_dialog_edits_version_of_as_reviewed_tag_relationship(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,source,hero,_outfit=_database(tmp_path)
    variant=database.add_character(
        "Example Hero Form",series_id=source.id,
        base_character_id=hero.id,variant_type="form",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("Example Work",category="copyright_series")
    hero_tag=tags.add_known_tag("Example Hero",category="character_identity")
    variant_tag=tags.add_known_tag("Example Hero Form",category="character_identity")
    tags.save()
    database.series[source.id].knowledge_tag={"tag_id":source_tag.id,"status":"reviewed"}
    database.characters[hero.id].knowledge_tag={"tag_id":hero_tag.id,"status":"reviewed"}
    database.characters[variant.id].knowledge_tag={"tag_id":variant_tag.id,"status":"reviewed"}
    database.save()
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags,categories),tags,categories,
        kind="Characters",record_id=variant.id,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.version_base.values()==(hero_tag.id,)
        assert dialog.version_type.currentData()=="form"
        assert "identities remain distinct" in dialog.identity_relationship_status.text()
        dialog.version_type.setCurrentIndex(
            dialog.version_type.findData("class_variant")
        )
        dialog._version_type_changed()
        dialog._flush(); app.processEvents()
        _wait_for_autosave(dialog,app)
        assert dialog.saved
        assert database.version_of(variant.id)==(hero.id,"class_variant")
        assert database.characters[variant.id].base_character_id==hero.id
        assert database.characters[variant.id].variant_type=="class_variant"
    finally:
        dialog.close(); app.processEvents()


def test_creation_dialog_creates_one_reviewed_record_behind_existing_tag(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,_source,_hero,_outfit=_database(tmp_path); tags,character_tag,_outfit_tag,_owner_tag=_identity_tags(tmp_path)
    categories=CategoryRegistry(DEFAULTS_DIR / "categories.json",tmp_path / "categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags),tags,categories,
        kind="Characters",tag_id=character_tag.id,create=True,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.name.text()==character_tag.display
        assert "Nothing is created until" in dialog.status.text()
        dialog.aliases._values=["Created Alias"]
        dialog._create_record(); app.processEvents()
        assert dialog.saved and dialog.record_id in database.characters
        created=database.characters[dialog.record_id]
        assert created.name==character_tag.display and created.aliases==["Created Alias"]
        assert created.knowledge_tag["tag_id"]==character_tag.id
    finally:
        dialog.close(); app.processEvents()


def test_character_source_dialog_creates_and_autosaves_behind_existing_source_tag(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,_source,_hero,_outfit=_database(tmp_path)
    tags=TagDatabase(tmp_path/"tags.json")
    source_tag=tags.add_known_tag("Synthetic Source",category="copyright_series")
    tags.save()
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",tmp_path/"categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags),tags,categories,
        kind="Series",tag_id=source_tag.id,create=True,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.kind=="series" and dialog.name.text()==source_tag.display
        dialog._create_record(); app.processEvents()
        assert dialog.saved and dialog.record_id in database.series
        created=database.series[dialog.record_id]
        assert created.knowledge_tag["tag_id"]==source_tag.id
    finally:
        dialog.close(); app.processEvents()

    editor=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags),tags,categories,
        kind="Series",record_id=created.id,
    )
    editor.show(); app.processEvents()
    try:
        editor.name.setText("Synthetic Source Prime")
        editor._queue_save(); editor._flush(); app.processEvents()
        _wait_for_autosave(editor,app)
        assert editor.saved and database.series[created.id].name=="Synthetic Source Prime"
        assert database.series[created.id].knowledge_tag["tag_id"]==source_tag.id
    finally:
        editor.close(); app.processEvents()


def test_outfit_creation_dialog_resolves_character_tag_chips_to_stable_ids(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from core import CategoryRegistry
    from core.paths import DEFAULTS_DIR
    from qt_app.character_record_editor import CharacterRecordEditorDialog

    app=QApplication.instance() or QApplication([])
    database,_source,hero,_outfit=_database(tmp_path); tags,_character_tag,outfit_tag,owner_tag=_identity_tags(tmp_path)
    database.characters[hero.id].knowledge_tag={"tag_id":owner_tag.id,"status":"reviewed","basis":"test"}
    database.save()
    categories=CategoryRegistry(DEFAULTS_DIR / "categories.json",tmp_path / "categories.json")
    dialog=CharacterRecordEditorDialog(
        CharacterRecordEditService(database,tags),tags,categories,
        kind="Outfits",tag_id=outfit_tag.id,create=True,
    )
    dialog.show(); app.processEvents()
    try:
        dialog.characters.set_values((owner_tag.id,))
        dialog._create_record(); app.processEvents()
        assert dialog.saved and dialog.record_id in database.outfits
        created=database.outfits[dialog.record_id]
        assert created.name==outfit_tag.display and created.character_ids==[hero.id]
        assert created.knowledge_tag["tag_id"]==outfit_tag.id
    finally:
        dialog.close(); app.processEvents()
