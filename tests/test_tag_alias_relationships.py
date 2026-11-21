from __future__ import annotations

import json
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.knowledge_relationships import (
    IDENTITY_ALIAS,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import (
    DEFAULT_ALIAS_COMPILER,
    TagAliasChange,
    TagAliasCollisionError,
    TagAliasMove,
    TagAliasPreflightError,
    TagAliasProposal,
    TagAliasRelationshipService,
    build_default_tag_alias_relationships,
    effective_tag_aliases,
    load_tag_alias_source,
    publish_tag_alias_storage_authority,
    tag_alias_compatibility_index,
    tag_alias_compatibility_payload,
    resolve_tag_alias,
    tag_alias_evidence_impacts,
    tag_alias_relationship_id,
    tag_alias_source_updates_from_payloads,
)
from core.tag_collection import normalize_tag
from core.tag_database import TagDatabase,TagRecord
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError


def _stores(tmp_path, *,bound=False):
    default_path=tmp_path/"defaults"/"relationships.json"
    user_path=tmp_path/"user"/"relationships.json"
    default_path.parent.mkdir(parents=True)
    default_path.write_text(
        json.dumps({"schema_version":1,"relationships":[]})+"\n",
        encoding="utf-8",
    )
    tags=TagDatabase(tmp_path/"user"/"tags.json",rule_pair_admission=RulePairAdmission(tmp_path/"user") if bound else None)
    first=tags.add_known_tag("first tag",category="test")
    second=tags.add_known_tag("second tag",category="test")
    tags.save()
    return tags,first,second,default_path,user_path


@pytest.mark.parametrize("action",["apply","recover"])
def test_bound_other_names_pending_refuses_before_work(tmp_path,monkeypatch,action):
    tags,first,_,default,user=_stores(tmp_path,bound=True)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    before=tags.path.read_bytes(); pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    monkeypatch.setattr(service,"_apply_admitted",lambda *_a,**_k:pytest.fail("Apply started"))
    monkeypatch.setattr(TagAliasRelationshipService,"_recover_interrupted_admitted",
        classmethod(lambda *_a,**_k:pytest.fail("Recovery started")))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="apply":service.apply((TagAliasChange(first.id,("other name",)),))
        else:service.recover_interrupted(tags.path.parent)
    assert tags.path.read_bytes()==before and not user.exists()
    assert not (tags.path.parent/"backups").exists()


def test_other_names_retains_binding_through_return_and_refuses_changed_destination(tmp_path,monkeypatch):
    tags,first,_,default,user=_stores(tmp_path,bound=True)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    binding=tags.rule_pair_admission; original=RulePairAdmission.admit; depth=0
    @contextmanager
    def tracked(owner):
        nonlocal depth
        with original(owner):
            depth+=1
            try:yield
            finally:depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_apply=service._apply_admitted
    def checked(*args,**kwargs):
        result=original_apply(*args,**kwargs)
        assert depth>0 and service.workspace.tags.rule_pair_admission==binding
        return result
    monkeypatch.setattr(service,"_apply_admitted",checked)
    service.apply((TagAliasChange(first.id,("other name",)),))
    assert depth==0
    service.workspace.user_store.path=tmp_path/"foreign"/"relationships.json"
    with pytest.raises(RuleConversionAdmissionError):service.apply(())
    assert not service.workspace.user_store.path.exists()
    service.workspace.user_store.path=user; tags.rule_pair_admission=None
    with pytest.raises(RuleConversionAdmissionError):service.apply(())
    assert depth==0


def _relationship(
    alias,target,*,relationship_id="",disabled=False,layer="user",
    include_order=True,
):
    return KnowledgeRelationship(
        id=relationship_id or tag_alias_relationship_id(alias),
        kind=IDENTITY_ALIAS,
        endpoints=(
            RelationshipEndpoint("alias_text",alias.casefold(),alias),
            RelationshipEndpoint("tag",target.id,target.display),
        ),
        disabled=disabled,layer=layer,
        details=(
            (("compatibility_projection","tag.aliases"),("alias_order","0"))
            if include_order else (("compatibility_projection","tag.aliases"),)
        ),
    )


def test_default_alias_compiler_uses_stable_authority_and_omits_self_alias(tmp_path):
    tags,first,second,_default,_user=_stores(tmp_path)
    first.aliases=["First alternate",first.display]
    second.aliases=["Secondary spelling"]

    compiled=build_default_tag_alias_relationships(tags)

    assert [item.id for item in compiled]==[
        tag_alias_relationship_id("First alternate"),
        tag_alias_relationship_id("Secondary spelling"),
    ]
    assert all(item.kind==IDENTITY_ALIAS and item.reviewed for item in compiled)
    assert all(item.layer=="default" for item in compiled)
    assert all(
        dict(item.details)["default_compiler"]==DEFAULT_ALIAS_COMPILER
        for item in compiled
    )
    assert [dict(item.details)["alias_order"] for item in compiled]==["0","0"]
    assert tuple(item.target_endpoints[0].id for item in compiled)==(
        first.id,second.id,
    )
    assert first.aliases==["First alternate",first.display]


def test_default_alias_compiler_rejects_ambiguous_identity_claims(tmp_path):
    tags,first,second,_default,_user=_stores(tmp_path)
    first.aliases=["shared spelling"]
    second.aliases=["Shared_Spelling"]
    with pytest.raises(ValueError,match="declared by both"):
        build_default_tag_alias_relationships(tags)

    second.aliases=[]
    first.aliases=[second.display]
    with pytest.raises(ValueError,match="canonical name"):
        build_default_tag_alias_relationships(tags)

    opaque=TagRecord(id="opaque_id",display="distinct name",category="test")
    tags.tags[opaque.id]=opaque
    first.aliases=[opaque.id]
    with pytest.raises(ValueError,match="stable ID"):
        build_default_tag_alias_relationships(tags)


def test_alias_source_updates_distinguish_legacy_fields_from_retired_self_aliases():
    updates=tag_alias_source_updates_from_payloads((
        {
            "schema_version":4,
            "tags":[{"id":"legacy","display":"legacy","aliases":["old name"]}],
        },
        {
            "schema_version":5,
            "tags":[{"id":"compat","display":"compat","aliases":["compat"]}],
        },
        {
            "schema_version":5,
            "tags":[{
                "id":"reviewed","display":"reviewed","aliases":[],
                "provenance":[{"reviewed_fields":["aliases"]}],
            }],
        },
    ))

    assert updates=={"legacy":("old name",),"reviewed":()}


def test_shipped_alias_defaults_match_compiler_and_cover_legacy_names(tmp_path):
    from core.category_registry import CategoryRegistry
    from core.conflict_rules import ConflictRuleEngine
    from core.default_sync import load_effective_tag_defaults,resolve_effective_tag_defaults
    from core.knowledge_relationships import KnowledgeRelationshipRegistry
    from core.relationship_workspace import RelationshipWorkspaceService

    defaults=Path("data/defaults")
    alias_source=load_tag_alias_source(defaults/"tag_aliases.json")
    assert len(alias_source)==8_110
    assert sum(len(values) for values in alias_source.values())==21_011
    assert {"anohana", "anohana (series)", "ano hi mita hana no namae wo bokutachi wa mada shiranai."}.issubset(
        alias_source["ano_hi_mita_hana_no_namae_wo_bokutachi_wa_mada_shiranai"]
    )
    assert {"hayase nagatoro", "nagatoro hayase (don't toy with me miss nagatoro)"}.issubset(
        alias_source["nagatoro_hayase"]
    )
    for name in ("foundation_tags.json","community_tags.json","promoted_tags.json"):
        payload=json.loads((defaults/name).read_text(encoding="utf-8"))
        assert int(payload["schema_version"])>=5
        for item in payload.get("tags",()):
            assert all(
                normalize_tag(alias)==normalize_tag(item.get("display") or item.get("id"))
                for alias in item.get("aliases",())
            )
    effective=load_effective_tag_defaults(defaults)
    nagatoro=next(item for item in effective.tags if item["id"]=="nagatoro_hayase")
    assert any(item.get("source")=="CollectiGen reviewed Tag semantic audit" for item in nagatoro.get("provenance",()))
    tag_path=tmp_path/"tags.json"
    tag_path.write_text(json.dumps({
        "schema_version":TagDatabase.SCHEMA_VERSION,
        "tags":list(effective.tags),
        "merge_rules":[],
        "removed_tag_ids":sorted(effective.removed_tag_ids),
        "merged_tag_ids":effective.merged_tag_ids,
    },ensure_ascii=False),encoding="utf-8")
    tags=TagDatabase(tag_path)
    expected=build_default_tag_alias_relationships(tags)
    stored=RelationshipStore(defaults/"relationships.json")
    compiled=tuple(
        item for item in stored.relationships.values()
        if dict(item.details).get("default_compiler")==DEFAULT_ALIAS_COMPILER
    )

    assert {
        item.id:item.to_dict() for item in compiled
    }=={
        item.id:item.to_dict() for item in expected
    }
    assert len(compiled)==20_997
    legacy=KnowledgeRelationshipRegistry.from_legacy(tags,kinds=(IDENTITY_ALIAS,))
    workspace=RelationshipWorkspaceService(
        defaults/"relationships.json",tmp_path/"relationships.json",
    )
    assessment=workspace.assess_legacy_migration(legacy)
    assert assessment.legacy_total==20_997
    assert assessment.already_represented==20_997
    assert assessment.additions==()

    complete_legacy=KnowledgeRelationshipRegistry.from_legacy(
        tags,
        categories=CategoryRegistry(
            defaults/"categories.json",tmp_path/"categories.json",
        ),
        conflicts=ConflictRuleEngine.load(defaults/"conflicts.json"),
    )
    complete=workspace.assess_legacy_migration(complete_legacy)
    assert complete.legacy_total==20_997
    assert complete.already_represented==20_997
    assert complete.additions==()

    raw_payloads=[
        json.loads((defaults/name).read_text(encoding="utf-8"))
        for name in ("foundation_tags.json","community_tags.json","promoted_tags.json")
    ]
    promoted=raw_payloads[-1]
    raw_effective=resolve_effective_tag_defaults(
        (
            (
                item for item in payload.get("tags",())
                if isinstance(item,dict)
            )
            for payload in raw_payloads
        ),
        removed_tag_ids=promoted.get("removed_tag_ids",()),
        merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
    )
    raw_tag_path=tmp_path/"raw-tags.json"
    raw_tag_path.write_text(json.dumps({
        "schema_version":TagDatabase.SCHEMA_VERSION,
        "tags":list(raw_effective.tags),
        "merge_rules":[],
    }),encoding="utf-8")
    raw_legacy=KnowledgeRelationshipRegistry.from_legacy(
        TagDatabase(raw_tag_path),
        categories=CategoryRegistry(
            defaults/"categories.json",tmp_path/"raw-categories.json",
        ),
        conflicts=ConflictRuleEngine.load(defaults/"conflicts.json"),
    )
    assert raw_legacy.relationships==()


def test_application_alias_configuration_survives_tag_reload(tmp_path,monkeypatch):
    import core.app_state as app_state_module

    tag_path=tmp_path/"tags.json"; relationship_path=tmp_path/"relationships.json"
    database=TagDatabase(tag_path)
    owner=database.add_known_tag("preferred",category="test")
    suppressed=database.add_known_tag("suppressed",category="test")
    suppressed.aliases.append("retired alias"); database.save()
    relationship=_relationship("retired alias",owner,disabled=True)
    store=RelationshipStore(relationship_path); store.replace((relationship,)); store.save_verified()
    monkeypatch.setattr(app_state_module,"DEFAULTS_DIR",tmp_path/"defaults")
    monkeypatch.setattr(app_state_module,"RELATIONSHIPS_PATH",relationship_path)

    app_state_module._configure_alias_authority(database)
    assert database.find("retired alias") is None
    database.load()
    app_state_module._configure_alias_authority(database)
    assert database.find("retired alias") is None


def test_canonical_alias_authority_suppresses_inline_projection(tmp_path):
    tags,first,second,_default,user=_stores(tmp_path)
    first.aliases=["old name"]
    disabled=_relationship("old name",first,disabled=True)
    canonical=_relationship("other name",second)
    store=RelationshipStore(user); store.replace((disabled,canonical)); store.save_verified()

    first_effective=effective_tag_aliases(tags,store.relationships.values(),first.id)
    second_effective=effective_tag_aliases(tags,store.relationships.values(),second.id)

    assert first_effective.aliases==()
    assert first_effective.compatibility_aliases==()
    assert second_effective.aliases==("other name",)
    assert resolve_tag_alias(tags,store.relationships.values(),"old name").status=="disabled"


def test_storage_publisher_retains_pre_order_alias_projection(tmp_path):
    tags,first,_second,_default,_user=_stores(tmp_path)
    first.aliases=["second alias","first alias"]
    legacy_relationships=(
        _relationship("second alias",first,include_order=False),
        _relationship("first alias",first,include_order=False),
    )

    index=publish_tag_alias_storage_authority(tags,legacy_relationships)
    tags.save()
    stored=TagDatabase(tags.path).tags[first.id]

    assert stored.aliases==["second alias","first alias"]
    assert tag_alias_compatibility_payload(
        stored,legacy_relationships,index=index,
    )["aliases"]==["second alias","first alias"]


def test_alias_compatibility_payload_reconstructs_order_without_redirect_names(tmp_path):
    tags,first,_second,_default,_user=_stores(tmp_path)
    first.aliases=["legacy only"]
    second=_relationship("second reviewed",first)
    second=KnowledgeRelationship.from_dict({
        **second.to_dict(),
        "details":{"compatibility_projection":"tag.aliases","alias_order":"1"},
    })
    first_reviewed=_relationship("first reviewed",first)
    first_reviewed=KnowledgeRelationship.from_dict({
        **first_reviewed.to_dict(),
        "details":{"compatibility_projection":"tag.aliases","alias_order":"0"},
    })
    redirect=_relationship("merged donor",first,relationship_id="merged.alias")
    redirect=KnowledgeRelationship.from_dict({
        **redirect.to_dict(),
        "details":{"identity_resolution":"merge_approved"},
    })
    relationships=(second,redirect,first_reviewed)
    index=tag_alias_compatibility_index(relationships)

    payload=tag_alias_compatibility_payload(
        first,relationships,index=index,
    )

    assert payload["aliases"]==[
        "legacy only","first reviewed","second reviewed",
    ]
    assert "merged donor" not in payload["aliases"]


def test_database_identity_names_publish_canonical_labels_not_stale_projection(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    first.aliases=["Retired Alias","Compatibility Only"]
    disabled=_relationship("Retired Alias",first,disabled=True)
    canonical=_relationship("Canonical Display Alias",second)
    store=RelationshipStore(user); store.replace((disabled,canonical)); store.save_verified()

    TagAliasRelationshipService(tags,default_path=default,user_path=user)

    assert tags.effective_aliases(first)==("Compatibility Only",)
    assert tags.identity_names(first)==("first tag","Compatibility Only")
    assert tags.effective_aliases(second)==("Canonical Display Alias",)
    assert "canonical display alias" in tags.identity_name_keys()
    assert "retired alias" not in tags.identity_name_keys()


def test_alias_service_saves_canonical_record_and_explicit_old_reader_view(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    result=service.apply((TagAliasChange(
        first.id,("First alternate","Secondary spelling"),
        source="test_review",reason="reviewed aliases",
    ),))

    saved_tags=TagDatabase(tags.path); saved_store=RelationshipStore(user)
    effective=effective_tag_aliases(
        saved_tags,saved_store.relationships.values(),first.id,
    )
    assert effective.aliases==("First alternate","Secondary spelling")
    assert saved_tags.tags[first.id].aliases==[]
    stored=next(
        item for item in json.loads(tags.path.read_text(encoding="utf-8"))["tags"]
        if item["id"]==first.id
    )
    assert "aliases" not in stored
    compatibility=tag_alias_compatibility_payload(
        saved_tags.tags[first.id],saved_store.relationships.values(),
    )
    assert compatibility["aliases"]==list(effective.aliases)
    publish_tag_alias_storage_authority(
        saved_tags,saved_store.relationships.values(),
    )
    assert saved_tags.find("First alternate").id==first.id
    assert set(result.relationship_ids)=={
        tag_alias_relationship_id("First alternate"),
        tag_alias_relationship_id("Secondary spelling"),
    }
    assert [
        dict(saved_store.relationships[item].details)["alias_order"]
        for item in result.relationship_ids
    ]==["0","1"]
    assert json.loads(result.manifest_path.read_text(encoding="utf-8"))["status"]=="complete"


def test_clearing_alias_disables_authority_without_inline_revival(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    service.apply((TagAliasChange(first.id,("old name",)),))

    service.apply((TagAliasChange(first.id,()),))

    saved_tags=TagDatabase(tags.path); saved_store=RelationshipStore(user)
    relationship=saved_store.relationships[tag_alias_relationship_id("old name")]
    assert relationship.disabled
    assert saved_tags.tags[first.id].aliases==[]
    assert effective_tag_aliases(
        saved_tags,saved_store.relationships.values(),first.id,
    ).aliases==()
    assert service.resolve("old name").status=="disabled"
    assert tags.find("old name") is None


def test_clearing_default_alias_materializes_disabled_user_override(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    relationship=_relationship(
        "shipped name",first,relationship_id="default.alias.first",layer="default",
    )
    store=RelationshipStore(default); store.replace((relationship,)); store.save_verified()
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    assert service.effective_for_tag(first.id).aliases==("shipped name",)

    service.apply((TagAliasChange(first.id,()),))

    override=RelationshipStore(user).relationships[relationship.id]
    assert override.disabled and override.layer=="user"
    assert TagDatabase(tags.path).tags[first.id].aliases==[]
    assert service.resolve("shipped name").status=="disabled"


def test_adding_alias_does_not_override_unchanged_default_alias(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    shipped=_relationship("shipped name",first,layer="default")
    store=RelationshipStore(default); store.replace((shipped,)); store.save_verified()
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    service.apply((TagAliasChange(
        first.id,("shipped name","new reviewed name"),source="test_review",
    ),))

    saved=RelationshipStore(user)
    assert set(saved.relationships)=={
        tag_alias_relationship_id("new reviewed name"),
    }
    assert TagDatabase(tags.path).tags[first.id].aliases==[]


def test_alias_collision_requires_explicit_move_and_move_retains_both_tags(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    first.aliases=["shared spelling"]; tags.save()
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    with pytest.raises(TagAliasCollisionError) as captured:
        service.apply((TagAliasChange(second.id,("shared spelling",)),))
    assert captured.value.owner_ids==(first.id,)
    assert tags.tags[first.id].aliases==["shared spelling"]

    service.apply((TagAliasChange(
        second.id,("shared spelling",),
        moves=(TagAliasMove("shared spelling",first.id),),
    ),))

    saved=TagDatabase(tags.path)
    assert saved.tags[first.id].display=="first tag"
    assert saved.tags[first.id].aliases==[]
    assert saved.tags[second.id].display=="second tag"
    assert saved.tags[second.id].aliases==[]
    assert service.resolve("shared spelling").tag_id==second.id


def test_canonical_name_cannot_be_stolen_as_an_alias(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    with pytest.raises(TagAliasCollisionError) as captured:
        service.apply((TagAliasChange(
            second.id,(first.display,),
            moves=(TagAliasMove(first.display,first.id),),
        ),))

    assert captured.value.owner_kind=="canonical_name"
    assert tags.find(first.display).id==first.id


def test_ambiguous_inline_alias_resolves_to_nothing_instead_of_file_order(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    first.aliases=["ambiguous"]; second.aliases=["ambiguous"]
    tags._rebuild_lookup()

    assert tags.find("ambiguous") is None
    assert tags.identity_owner_ids("ambiguous")==tuple(sorted((first.id,second.id)))
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    assert service.resolve("ambiguous").status=="ambiguous"
    assert tags.find("ambiguous") is None


@pytest.mark.parametrize("bound",[False,True])
def test_alias_service_rolls_back_both_files_after_write_failure(monkeypatch,tmp_path,bound):
    tags,first,_second,default,user=_stores(tmp_path,bound=bound)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    original_tags=tags.path.read_bytes()
    original_relationships=user.read_bytes() if user.exists() else None
    import core.tag_alias_relationships as module
    real_atomic=module._atomic_json; failed=False

    def fail_tag_once(path,payload):
        nonlocal failed
        if path==tags.path and not failed:
            failed=True
            raise OSError("synthetic alias projection failure")
        return real_atomic(path,payload)

    monkeypatch.setattr(module,"_atomic_json",fail_tag_once)
    with pytest.raises(OSError,match="synthetic alias projection failure"):
        service.apply((TagAliasChange(first.id,("alternate",)),))

    assert tags.path.read_bytes()==original_tags
    assert (user.read_bytes() if user.exists() else None)==original_relationships
    assert tags.tags[first.id].aliases==[]


def test_alias_service_recovers_interrupted_transaction(tmp_path):
    data_root=tmp_path/"user"; data_root.mkdir()
    tag_path=data_root/"tags.json"; relationship_path=data_root/"relationships.json"
    tag_path.write_bytes(b"changed tags"); relationship_path.write_bytes(b"changed relationships")
    backup=data_root/"backups"/"relationship-tag-aliases"/"pending"; backup.mkdir(parents=True)
    (backup/"0_relationships.json").write_bytes(b"old relationships")
    (backup/"1_tags.json").write_bytes(b"old tags")
    manifest=backup/"recovery.json"
    manifest.write_text(json.dumps({
        "schema_version":1,"status":"pending","files":[
            {"target":str(relationship_path.resolve()),"backup":"0_relationships.json","existed":True},
            {"target":str(tag_path.resolve()),"backup":"1_tags.json","existed":True},
        ],
    }),encoding="utf-8")

    restored=TagAliasRelationshipService.recover_interrupted(data_root)

    assert restored==(manifest,)
    assert relationship_path.read_bytes()==b"old relationships"
    assert tag_path.read_bytes()==b"old tags"
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="restored"


def test_alias_lookup_is_bounded_for_twenty_thousand_tags(tmp_path):
    default=tmp_path/"defaults"/"relationships.json"; default.parent.mkdir(parents=True)
    default.write_text(json.dumps({"schema_version":1,"relationships":[]})+"\n",encoding="utf-8")
    tags=TagDatabase(tmp_path/"user"/"tags.json")
    tags.tags={
        f"tag_{index:05d}":TagRecord(
            id=f"tag_{index:05d}",display=f"tag {index:05d}",category="test",
            aliases=[f"alternate {index:05d}"],
        )
        for index in range(20_000)
    }
    tags._rebuild_lookup()
    compiled=build_default_tag_alias_relationships(tags)
    store=RelationshipStore(default)
    store.replace(compiled)
    store.save_verified()
    started=time.perf_counter()
    service=TagAliasRelationshipService(
        tags,default_path=default,user_path=tmp_path/"user"/"relationships.json",
    )
    initialization_elapsed=time.perf_counter()-started

    assert initialization_elapsed<2.0

    started=time.perf_counter()
    resolved=[service.resolve(f"alternate {index:05d}") for index in range(20_000)]
    elapsed=time.perf_counter()-started

    assert all(item.resolved for item in resolved)
    assert elapsed<2.0

    started=time.perf_counter()
    summaries=[service.effective_for_tag(tag_id) for tag_id in tags.tags]
    summary_elapsed=time.perf_counter()-started
    assert len(summaries)==20_000
    assert all(len(item.aliases)==1 for item in summaries)
    assert summary_elapsed<2.0

    started=time.perf_counter()
    names=[tags.identity_names(record) for record in tags.tags.values()]
    presentation_elapsed=time.perf_counter()-started
    assert len(names)==20_000 and names[-1][-1]=="alternate 19999"
    assert presentation_elapsed<2.0


def test_alias_evidence_impact_separates_cached_source_classes():
    records=(
        SimpleNamespace(
            tags=["observed name"],
            tag_sources={"observed name":["Confirmed Image Knowledge","Adjacent TXT"]},
        ),
        SimpleNamespace(
            tags=["observed name"],
            tag_sources={"observed name":["Embedded XMP Metadata","AI analysis"]},
        ),
        SimpleNamespace(tags=["other"],tag_sources={"other":["Adjacent TXT"]}),
    )

    impact=tag_alias_evidence_impacts(("Observed Name",),records)[0]

    assert impact.available and impact.observed_images==2
    assert impact.confirmed_images==1 and impact.txt_images==1
    assert impact.metadata_images==1 and impact.ai_images==1


def test_alias_preflight_unifies_identity_history_and_cached_source_impact(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    removed=tags.add_known_tag("retired spelling",category="test")
    del tags.tags[removed.id]; tags.removed_tag_ids.add(removed.id)
    tags._rebuild_lookup()
    tags.save()
    records=(SimpleNamespace(
        tags=["new spelling"],
        tag_sources={
            "new spelling":["Confirmed Image Knowledge","Adjacent TXT","AI analysis"],
        },
    ),)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    plan=service.preflight((
        TagAliasProposal("new spelling",first.id),
        TagAliasProposal(first.display,second.id),
        TagAliasProposal("retired spelling",first.id),
    ),records=records)

    by_name={entry.alias:entry for entry in plan.entries}
    ready=by_name["new spelling"]
    assert ready.status=="ready" and not ready.blocked
    assert ready.impact.confirmed_images==1
    assert ready.impact.txt_images==1 and ready.impact.ai_images==1
    collision=by_name[first.display]
    assert collision.status=="owner_collision" and collision.owner_ids==(first.id,)
    tombstone=by_name["retired spelling"]
    assert tombstone.status=="removed_identity" and tombstone.removed_ids==(removed.id,)
    assert not plan.can_apply and len(plan.blockers)==2


def test_alias_preflight_blocks_one_spelling_from_targeting_two_live_tags(tmp_path):
    tags,first,second,default,user=_stores(tmp_path)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    plan=service.preflight((
        TagAliasProposal("shared new spelling",first.id),
        TagAliasProposal("shared new spelling",second.id),
    ),records=())

    assert {entry.status for entry in plan.entries}=={"batch_collision"}
    assert all(entry.owner_ids==tuple(sorted((first.id,second.id))) for entry in plan.entries)


def test_alias_save_rechecks_removed_identity_even_without_ui_preflight(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    removed=tags.add_known_tag("retired spelling",category="test")
    del tags.tags[removed.id]; tags.removed_tag_ids.add(removed.id)
    tags._rebuild_lookup()
    tags.save()
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)

    with pytest.raises(TagAliasPreflightError) as captured:
        service.apply((TagAliasChange(first.id,("retired spelling",)),))

    assert captured.value.plan.blockers[0].status=="removed_identity"
    assert TagDatabase(tags.path).find("retired spelling") is None


def test_alias_removal_preflight_blocks_confirmed_or_unavailable_impact(tmp_path):
    tags,first,_second,default,user=_stores(tmp_path)
    service=TagAliasRelationshipService(tags,default_path=default,user_path=user)
    service.apply((TagAliasChange(first.id,("old spelling",)),))
    records=(SimpleNamespace(
        tags=["old spelling"],
        tag_sources={"old spelling":["Confirmed Image Knowledge","Adjacent TXT"]},
    ),)

    confirmed=service.preflight(
        (TagAliasProposal("old spelling",first.id),),records=records,action="remove",
    )
    unavailable=service.preflight(
        (TagAliasProposal("old spelling",first.id),),records=None,action="remove",
    )
    raw_only=service.preflight(
        (TagAliasProposal("old spelling",first.id),),
        records=(SimpleNamespace(
            tags=["old spelling"],tag_sources={"old spelling":["Adjacent TXT"]},
        ),),action="remove",
    )

    assert confirmed.blockers[0].status=="confirmed_use"
    assert unavailable.blockers[0].status=="impact_unavailable"
    assert raw_only.can_apply and raw_only.entries[0].status=="ready_remove"
