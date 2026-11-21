from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from core import (
    CategoryRegistry,
    CategoryWorkspaceSession,
    ConfirmedTagIdentityError,
    ConfirmedTagIdentityService,
    ImageAnnotation,
    ImageRecord,
    TagDatabase,
    TagRecord,
)
from core.knowledge_relationships import KnowledgeRelationship,RelationshipEndpoint
from core.annotation import SCHEMA_VERSION
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import TagAliasRelationshipService,tag_alias_relationship_id


def test_retired_replacement_preserves_structured_scopes_and_raw_evidence():
    from core import CharacterAnnotation
    from core.confirmed_tag_identity import replace_retired_image_tag
    annotation=ImageAnnotation("synthetic.png",sdxl_tags=["old footwear","blue eyes"])
    annotation.characters=[CharacterAnnotation(1,tags={"outfit":["old footwear"]})]
    annotation.scene={"future_group":["old footwear"]}
    annotation.excluded=["old footwear"]
    annotation.tag_identities={"old footwear":"old","blue eyes":"eyes"}
    annotation.source={"raw_ai":{"text":"old footwear","future":17}}
    annotation.add_object(identity_tag_id="old",identity_tag="old footwear").tags=["blue eyes"]
    annotation.add_context(kind="reflection",owner_kind="tag",owner_id="old",owner_label="old footwear").tags=["old footwear"]
    replace_retired_image_tag(annotation,"old",("old footwear",),(("shoes","yellow shoes"),))
    assert annotation.sdxl_tags==["yellow shoes","blue eyes"]
    assert annotation.characters[0].tags["outfit"]==["yellow shoes"]
    assert annotation.scene["future_group"]==["yellow shoes"]
    assert annotation.excluded==["yellow shoes"]
    assert annotation.objects[0].identity_tag_id=="shoes"
    assert annotation.objects[0].tags==["blue eyes"]
    assert annotation.contexts[0].owner_id=="shoes"
    assert annotation.contexts[0].tags==["yellow shoes"]
    assert annotation.source=={"raw_ai":{"text":"old footwear","future":17}}
    assert annotation.tag_identities=={"yellow shoes":"shoes","blue eyes":"eyes"}


def test_retired_owner_requires_one_replacement_before_any_mutation():
    from core.confirmed_tag_identity import replace_retired_image_tag
    annotation=ImageAnnotation("synthetic.png",sdxl_tags=["old"])
    annotation.add_object(identity_tag_id="old",identity_tag="old").tags=["blue eyes"]
    before=annotation.to_dict()
    with pytest.raises(ValueError,match="owns image details"):
        replace_retired_image_tag(annotation,"old",("old",),(("a","shoes"),("b","boots")))
    assert annotation.to_dict()==before


def test_retired_guidance_holds_unknown_versions_and_missing_stable_targets(tmp_path):
    from core.confirmed_tag_identity import ConfirmedTagIdentityEntry,removed_tag_guidance
    knowledge=TagDatabase(tmp_path/"tags.json")
    target=knowledge.add_known_tag("yellow shoes",category="clothing_footwear")
    record=TagRecord("old","old footwear","clothing_footwear",notes="Recorded old removal reason.")
    record.extras["retirement_guidance"]={"schema_version":1,"reviewed":True,"reason":"Reviewed reason", "alternatives":[
        {"label":"yellow shoes","tag_id":"missing_target"},
        {"label":"yellow boots","tag_id":""},
    ]}
    entry=ConfirmedTagIdentityEntry("old footwear","old footwear","missing_identity",stable_id="old")
    reason,choices=removed_tag_guidance(knowledge,entry,record)
    assert reason=="Reviewed reason" and choices==(("","yellow shoes"),("","yellow boots"))
    assert target.id not in {tag_id for tag_id,_name in choices}
    record.extras["retirement_guidance"]["schema_version"]=2
    assert removed_tag_guidance(knowledge,entry,record)==("Recorded old removal reason.",())


def _knowledge(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    canonical = knowledge.add_known_tag(
        "blue eyes", category="appearance_body",
    )
    canonical.aliases = ["azure eyes"]
    knowledge._rebuild_lookup()
    knowledge.save()
    return knowledge, canonical


def test_identity_plan_resolves_canonical_alias_and_stored_rename(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    service = ConfirmedTagIdentityService(knowledge)

    resolution = service.require_existing(("blue eyes", "azure eyes"))
    assert resolution.values == ("blue eyes",)
    assert resolution.stable_ids == (canonical.id,)
    assert resolution.identity_by_value == {
        "blue eyes": canonical.id,
        "azure eyes": canonical.id,
    }

    canonical.display = "bright blue eyes"
    canonical.aliases = []
    knowledge._rebuild_lookup()
    resolution = service.require_existing(
        ("blue eyes",),
        stored_ids={"blue eyes": canonical.id},
        confirmation=False,
    )
    assert resolution.values == ("bright blue eyes",)
    assert resolution.stable_ids == (canonical.id,)


def test_canonical_displays_follow_stored_identity_without_mutating_annotation(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    canonical.display = "bright blue eyes"
    canonical.aliases = []
    service = ConfirmedTagIdentityService(knowledge)

    values = ["blue eyes", "bright blue eyes", "unresolved local fact"]
    stored = {"blue eyes": canonical.id}

    assert service.canonical_displays(values, stored_ids=stored) == (
        "bright blue eyes",
        "unresolved local fact",
    )
    assert values == ["blue eyes", "bright blue eyes", "unresolved local fact"]
    assert stored == {"blue eyes": canonical.id}


def test_identity_name_cache_refreshes_after_direct_record_edit(tmp_path):
    knowledge,canonical=_knowledge(tmp_path)
    service=ConfirmedTagIdentityService(knowledge)
    assert service.plan(("azure eyes",)).entries[0].status=="known"

    canonical.aliases=["cerulean eyes"]

    refreshed=service.plan(("azure eyes","cerulean eyes"))
    assert [entry.status for entry in refreshed.entries]==["new","known"]
    assert refreshed.entries[1].stable_id==canonical.id


def test_identity_plan_uses_the_bounded_live_index_at_20000_tags(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.tags={
        f"bulk_{index}":TagRecord(
            f"bulk_{index}",f"Bulk Tag {index:05d}","uncategorized",
        )
        for index in range(20000)
    }
    knowledge._rebuild_lookup()
    service=ConfirmedTagIdentityService(knowledge)

    started=time.perf_counter()
    entries=service.plan(("Bulk Tag 19999","Bulk Tag 00001")).entries
    elapsed=time.perf_counter()-started

    assert tuple(entry.stable_id for entry in entries)==(
        "bulk_19999","bulk_1",
    )
    assert elapsed<0.2


def test_identity_plan_obeys_canonical_alias_disable_over_stale_inline_projection(tmp_path):
    knowledge,canonical=_knowledge(tmp_path)
    relationship=KnowledgeRelationship(
        id=tag_alias_relationship_id("azure eyes"),kind="identity_alias",
        endpoints=(
            RelationshipEndpoint("alias_text","azure eyes","azure eyes"),
            RelationshipEndpoint("tag",canonical.id,canonical.display),
        ),disabled=True,layer="user",
    )
    relationship_path=tmp_path/"relationships.json"
    store=RelationshipStore(relationship_path); store.replace((relationship,)); store.save_verified()
    TagAliasRelationshipService(
        knowledge,default_path=tmp_path/"defaults"/"relationships.json",
        user_path=relationship_path,
    )

    entry=ConfirmedTagIdentityService(knowledge).plan(("azure eyes",)).entries[0]

    assert entry.status=="disabled_alias"
    assert entry.blocked
    assert not entry.stable_id


def test_identity_plan_blocks_collision_tombstone_and_automation_ignore(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    other = knowledge.add_known_tag(
        "other eyes", category="appearance_body",
    )
    other.aliases = ["azure eyes"]
    removed = knowledge.add_known_tag("retired tag", category="uncategorized")
    knowledge.removed_tag_ids.add(removed.id)
    knowledge.tags.pop(removed.id)
    knowledge._rebuild_lookup()
    service = ConfirmedTagIdentityService(
        knowledge,
        evidence_rejected=lambda value: value == "watermark",
    )

    plan = service.plan(("azure eyes", "retired tag", "watermark"))
    assert [entry.status for entry in plan.entries] == [
        "ambiguous", "tombstone", "ignored",
    ]
    assert plan.entries[0].candidate_ids == tuple(
        sorted((canonical.id, other.id))
    )
    with pytest.raises(ConfirmedTagIdentityError):
        service.commit(plan, source="test")


def test_new_identity_commit_is_one_verified_system_knowledge_transaction(tmp_path):
    knowledge, _canonical = _knowledge(tmp_path)
    service = ConfirmedTagIdentityService(knowledge)
    plan = service.plan(("new exact tag", "another new tag"))

    resolution = service.commit(
        plan,
        source="test_confirmation",
        backup_root=tmp_path / "backups",
    )

    assert len(resolution.created_ids) == 2
    assert resolution.backup_path is not None
    assert json.loads(
        (resolution.backup_path / "recovery.json").read_text(encoding="utf-8")
    )["status"] == "complete"
    reloaded = TagDatabase(knowledge.path)
    for value in ("new exact tag", "another new tag"):
        record = reloaded.find(value)
        assert record is not None
        assert record.category == "uncategorized"
        assert record.provenance[-1]["source"] == "test_confirmation"


def test_failed_identity_transaction_restores_in_memory_knowledge(
    tmp_path, monkeypatch,
):
    knowledge, _canonical = _knowledge(tmp_path)
    service = ConfirmedTagIdentityService(knowledge)
    plan = service.plan(("transaction failure",))

    monkeypatch.setattr(
        knowledge,
        "save_verified",
        lambda **_kwargs: (_ for _ in ()).throw(
            RuntimeError("simulated verified-save failure")
        ),
    )

    with pytest.raises(RuntimeError, match="simulated"):
        service.commit(plan, source="test")
    assert knowledge.find("transaction failure") is None


def test_removed_identity_restoration_keeps_stable_id_and_rolls_back_on_failure(
    tmp_path, monkeypatch,
):
    knowledge, _canonical = _knowledge(tmp_path)
    removed = knowledge.add_known_tag(
        "amity blight", category="character_identity"
    )
    knowledge.tags.pop(removed.id)
    knowledge.removed_tag_ids.add(removed.id)
    knowledge._rebuild_lookup()
    knowledge.save()
    service = ConfirmedTagIdentityService(knowledge)
    entry = service.plan(("amity blight",)).entries[0]

    assert entry.status == "tombstone"
    resolution = service.restore_tombstone(
        entry, source="selected_image_batch_confirmation",
        recovery_record=removed,
    )

    restored = TagDatabase(knowledge.path).find("amity blight")
    assert restored is not None
    assert restored.id == removed.id
    assert restored.category == "character_identity"
    assert restored.provenance[-1] == {
        "source": "selected_image_batch_confirmation",
        "raw_value": "amity blight",
        "action": "restore_confirmed_tag_identity",
    }
    assert resolution.stable_ids == (removed.id,)
    assert resolution.backup_path is not None

    second = knowledge.add_known_tag("failed restore", category="uncategorized")
    knowledge.tags.pop(second.id)
    knowledge.removed_tag_ids.add(second.id)
    knowledge._rebuild_lookup()
    failure_entry = service.plan(("failed restore",)).entries[0]
    monkeypatch.setattr(
        knowledge,
        "save_verified",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("simulated failure")),
    )

    with pytest.raises(RuntimeError, match="simulated failure"):
        service.restore_tombstone(
            failure_entry, source="test", recovery_record=second,
        )
    assert knowledge.find("failed restore") is None
    assert second.id in knowledge.removed_tag_ids


def test_confirmed_identity_restores_a_persisted_lifecycle_archive(tmp_path):
    root=tmp_path/"app"; defaults=root/"data"/"defaults"; user=root/"data"/"user"
    defaults.mkdir(parents=True); user.mkdir(parents=True)
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":5,
        "categories":[{"id":"uncategorized","name":"Uncategorized"}],
    }),encoding="utf-8")
    (defaults/"relationships.json").write_text(json.dumps({
        "schema_version":1,"relationships":[],
    }),encoding="utf-8")
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json"); knowledge.apply_category_ordering(categories)
    removed=knowledge.add_known_tag("archived exact tag",category="uncategorized")
    removed.aliases=["archived alias"]
    knowledge.save()
    removal=CategoryWorkspaceSession(knowledge,categories)
    removal.remove_tags((removed.id,)); removal.save()

    current=TagDatabase(user/"tags.json"); current.apply_category_ordering(categories)
    service=ConfirmedTagIdentityService(current)
    entry=service.plan(("archived alias",)).entries[0]
    assert entry.status=="tombstone" and entry.stable_id==removed.id

    resolution=service.restore_tombstone(
        entry,source="selected_image_batch_confirmation",
        recovery_record=current.removed_archive_for_tag(removed.id).tag_record(removed.id),
    )

    restored=TagDatabase(user/"tags.json")
    assert restored.find("archived alias").id==removed.id
    assert removed.id not in restored.removed_tag_ids
    assert resolution.stable_ids==(removed.id,)
    assert resolution.backup_path is not None


def test_removed_archive_name_collision_stays_ambiguous_instead_of_recreating(tmp_path):
    from core import RemovedTagArchive,TagRecord

    knowledge,_canonical=_knowledge(tmp_path)
    for index in (1,2):
        stable_id=f"removed_shared_{index}"
        record=TagRecord(
            stable_id,f"Removed meaning {index}",aliases=["shared removed alias"],
        )
        archive=RemovedTagArchive(
            id=f"archive_{index}",removed_at=f"2026-08-07T12:00:0{index}+00:00",
            source="test",reason="Ambiguity fixture",
            removed_tags=[record.to_dict()],
            recovery_kinds={stable_id:"archived_user"},
        )
        knowledge.removed_tag_ids.add(stable_id)
        knowledge.removed_tag_archives[archive.id]=archive

    entry=ConfirmedTagIdentityService(knowledge).plan(("shared removed alias",)).entries[0]

    assert entry.status=="ambiguous"
    assert entry.candidate_ids==("removed_shared_2","removed_shared_1")
    assert not entry.needs_creation


def test_archived_name_and_legacy_id_tombstone_stay_ambiguous(tmp_path):
    from core import RemovedTagArchive,TagRecord

    knowledge,_canonical=_knowledge(tmp_path)
    record=TagRecord("archived_meaning","Legacy collision")
    archive=RemovedTagArchive(
        id="archive_collision",removed_at="2026-08-07T12:00:00+00:00",
        source="test",reason="Mixed-generation ambiguity fixture",
        removed_tags=[record.to_dict()],
        recovery_kinds={record.id:"archived_user"},
    )
    knowledge.removed_tag_ids.update((record.id,"legacy_collision"))
    knowledge.removed_tag_archives[archive.id]=archive

    entry=ConfirmedTagIdentityService(knowledge).plan(("Legacy collision",)).entries[0]

    assert entry.status=="ambiguous"
    assert set(entry.candidate_ids)=={record.id,"legacy_collision"}
    assert not entry.needs_creation


def test_multiple_removed_identities_restore_or_roll_back_together(
    tmp_path,monkeypatch,
):
    knowledge,_canonical=_knowledge(tmp_path)
    records=[
        knowledge.add_known_tag(value,category="uncategorized")
        for value in ("removed first","removed second")
    ]
    for record in records:
        knowledge.tags.pop(record.id)
        knowledge.removed_tag_ids.add(record.id)
    knowledge._rebuild_lookup(); knowledge.save()
    service=ConfirmedTagIdentityService(knowledge)
    entries=service.plan((record.display for record in records)).entries
    monkeypatch.setattr(
        knowledge,"save_verified",
        lambda **_kwargs:(_ for _ in ()).throw(RuntimeError("batch failure")),
    )

    with pytest.raises(RuntimeError,match="batch failure"):
        service.restore_tombstones(
            entries,source="test",
            recovery_records={record.id:record for record in records},
        )

    assert all(knowledge.find(record.display) is None for record in records)
    assert all(record.id in knowledge.removed_tag_ids for record in records)


def test_removed_identity_restores_from_an_explicit_legacy_image_link(tmp_path):
    from core import TagRecord

    knowledge,_canonical=_knowledge(tmp_path)
    recovery=TagRecord(
        id="renamed_character_identity",display="current reviewed name",
        category="character_identity",aliases=["legacy image name"],
    )
    knowledge.removed_tag_ids.add(recovery.id); knowledge._rebuild_lookup()
    service=ConfirmedTagIdentityService(knowledge)
    entry=service.plan(
        ("legacy image name",),
        stored_ids={"legacy image name":recovery.id},
    ).entries[0]

    assert entry.status=="missing_identity"
    resolution=service.restore_tombstone(
        entry,source="legacy_confirmed_tag_reconciliation",
        recovery_record=recovery,
    )

    assert resolution.stable_ids==(recovery.id,)
    assert knowledge.find("legacy image name").id==recovery.id


def test_stored_identity_plan_does_not_scan_live_names_for_bound_values(
    monkeypatch,tmp_path,
):
    knowledge,_canonical=_knowledge(tmp_path)
    service=ConfirmedTagIdentityService(knowledge)
    requested=[]

    def matches(keys):
        requested.extend(keys)
        return {}

    monkeypatch.setattr(service,"_matches_by_key",matches)
    entry=service.plan(
        ("brown footwear",),
        stored_ids={"brown footwear":"brown_footwear"},
    ).entries[0]

    assert requested==[]
    assert entry.status=="missing_identity"
    assert entry.stable_id=="brown_footwear"


def test_shipped_tombstone_recovery_retains_complete_reviewed_record():
    from core.default_sync import shipped_tag_record
    from core.paths import DEFAULTS_DIR

    recovered = shipped_tag_record(DEFAULTS_DIR, "amity_blight")

    assert recovered is not None
    assert recovered.display == "amity blight"
    assert recovered.category == "character_identity"
    assert "アミティ・ブライト" in recovered.aliases
    assert "reviewed source-scoped fictional identity" in recovered.notes
    assert "exact character" in recovered.notes
    assert any(item.get("community_count") == 582 for item in recovered.provenance)


def test_annotation_identity_map_round_trips_and_image_confirmation_requires_identity(
    tmp_path,
):
    knowledge, canonical = _knowledge(tmp_path)
    image = tmp_path / "sample.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)

    assert record.confirm_sdxl_tags(["azure eyes"], knowledge=knowledge)
    assert record.annotation.sdxl_tags == ["blue eyes"]
    assert record.annotation.tag_identities == {"blue eyes": canonical.id}
    record.save_sidecar(force=True, knowledge=knowledge)

    restored = ImageRecord(image)
    assert restored.annotation.tag_identities == {"blue eyes": canonical.id}
    assert restored.annotation.schema_version == SCHEMA_VERSION == 6
    with pytest.raises(ConfirmedTagIdentityError):
        restored.confirm_sdxl_tags(["unknown tag"], knowledge=knowledge)
    with pytest.raises(ValueError, match="System Knowledge"):
        restored.confirm_sdxl_tags(["blue eyes"])


def test_removed_confirmed_facts_prune_stale_identity_links_on_save(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    image = tmp_path / "pruned.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.confirm_sdxl_tags(["blue eyes"], knowledge=knowledge)
    record.save_sidecar(force=True)

    assert record.remove_tag("blue eyes")
    record.save_sidecar(force=True)

    assert ImageRecord(image).annotation.tag_identities == {}


def test_legacy_reconciliation_creates_only_unambiguous_missing_identities(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    annotation = ImageAnnotation(
        "legacy.png",
        sdxl_tags=["blue eyes", "genuinely new"],
    )
    service = ConfirmedTagIdentityService(knowledge)

    resolution = service.reconcile_annotation(
        annotation,
        source="legacy_confirmed_tag_reconciliation",
        backup_root=tmp_path / "backups",
    )

    created = knowledge.find("genuinely new")
    assert created is not None
    assert resolution.created_ids == (created.id,)
    assert annotation.sdxl_tags == ["blue eyes", "genuinely new"]
    assert annotation.tag_identities == {
        "blue eyes": canonical.id,
        "genuinely new": created.id,
    }


def test_cached_use_audit_distinguishes_confirmed_evidence_and_older_rows(
    tmp_path,
):
    knowledge, canonical = _knowledge(tmp_path)
    records = [
        SimpleNamespace(
            path="confirmed.png",
            tags=["azure eyes"],
            tag_sources={"azure eyes": ["Confirmed Image Knowledge"]},
            sidecar_exists=True,
        ),
        SimpleNamespace(
            path="metadata.png",
            tags=["blue eyes"],
            tag_sources={"blue eyes": ["Image metadata"]},
            sidecar_exists=True,
        ),
        SimpleNamespace(
            path="older-cache.png",
            tags=["blue eyes"],
            tag_sources={},
            sidecar_exists=True,
        ),
    ]

    audit = ConfirmedTagIdentityService.audit_cached_uses(
        (canonical,), records,
    )

    assert audit.image_count == 3
    assert audit.uses_by_tag_id == {canonical.id: ("confirmed.png",)}
    assert audit.uncertain_by_tag_id == {
        canonical.id: ("older-cache.png",),
    }


def test_ten_thousand_image_identity_audit_is_bounded_and_read_only(tmp_path):
    knowledge, canonical = _knowledge(tmp_path)
    annotations = [
        ImageAnnotation(
            f"{index}.png",
            sdxl_tags=["blue eyes", f"new value {index % 25}"],
            tag_identities={"blue eyes": canonical.id},
        )
        for index in range(10_000)
    ]
    before = knowledge.path.read_bytes()
    started = time.perf_counter()

    audit = ConfirmedTagIdentityService(knowledge).audit_annotations(annotations)

    assert audit.image_count == 10_000
    assert audit.confirmed_occurrences == 20_000
    assert audit.unique_values == 26
    assert len(audit.plan.new_entries) == 25
    assert not audit.plan.blockers
    assert knowledge.path.read_bytes() == before
    assert time.perf_counter() - started < 1.0
