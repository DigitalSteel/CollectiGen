from __future__ import annotations

import json
import time
from contextlib import contextmanager

import pytest

from core import CategoryRegistry, FoundationKnowledge, TagDatabase
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.knowledge_relationships import (
    MODIFIER_VALUE,
    MODIFIER_VALUE_STATE,
    NOT_SET_MODIFIER_VALUE,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.modifier_composition import (
    DEFAULT_MODIFIER_COMPOSITION_COMPILER,
    DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
    REVIEWED_MODIFIER_COMPOSITION_AUTHORITY,
    ModifierCompositionService,
    build_default_modifier_composition_relationships,
    load_reviewed_default_modifier_composition_relationships,
    modifier_composition_relationship_id,
    modifier_composition_resolutions,
)
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore, validate_relationships
from core.reusable_modifier_projection import (
    retire_shipped_reusable_modifier_projection_payload,
)
from core.tag_semantic_relationships import publish_tag_semantic_authority


def _service(tmp_path, *,bound=False):
    default_path=tmp_path/"default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n',encoding="utf-8",
    )
    user_path=tmp_path/"relationships.json"
    user_path.write_text(json.dumps({
        "schema_version":2,"future_top":{"kept":True},"relationships":[],
    })+"\n",encoding="utf-8")
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    tags=TagDatabase(tmp_path/"tags.json",rule_pair_admission=RulePairAdmission(tmp_path) if bound else None)
    base=tags.add_known_tag("hoodie",category="clothing_tops")
    base.allowed_modifier_groups=["modifier_color"]
    blue=tags.add_known_tag("blue",category="modifier_color")
    red=tags.add_known_tag("red",category="modifier_color")
    composed=tags.add_known_tag("red hoodie",category="clothing_tops")
    composed.parent_id=base.id
    composed.attributes=[blue.id,"future_finish:matte"]
    tags.save()
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    service=ModifierCompositionService(
        tags,categories,foundation,
        default_path=default_path,user_path=user_path,
    )
    return service,tags,categories,foundation,base,blue,red,composed,user_path


@pytest.mark.parametrize("action",["apply","recover"])
def test_bound_composition_pending_refuses_before_work(tmp_path,monkeypatch,action):
    service,tags,*_= _service(tmp_path,bound=True)
    before={p:p.read_bytes() for p in (tags.path,service.workspace.user_store.path)}
    pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    monkeypatch.setattr(service,"_apply_admitted",lambda *_a,**_k:pytest.fail("Apply started"))
    monkeypatch.setattr(ModifierCompositionService,"_recover_interrupted_admitted",
        classmethod(lambda *_a,**_k:pytest.fail("Recovery started")))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="apply":service.apply("",(),())
        else:service.recover_interrupted(tmp_path)
    assert {p:p.read_bytes() for p in before}==before and not (tmp_path/"backups").exists()


def test_composition_retains_binding_through_return_and_refuses_changed_destination(tmp_path,monkeypatch):
    service,tags,_,_,base,blue,red,composed,user=_service(tmp_path,bound=True)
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
    service.apply(composed.id,(red.id,"future_finish:matte"),({
        "group":"modifier_color","previous_value_ids":[blue.id],"value_id":red.id,"source":"manual_choice",
    },),base_tag_id=base.id,tag_name=composed.display,expected_fingerprints={})
    assert depth==0
    service.workspace.user_store.path=tmp_path/"foreign"/"relationships.json"
    with pytest.raises(RuleConversionAdmissionError):service.apply("",(),())
    assert not service.workspace.user_store.path.exists()
    service.workspace.user_store.path=user; tags.rule_pair_admission=None
    with pytest.raises(RuleConversionAdmissionError):service.apply("",(),())
    assert depth==0


def test_modifier_value_validation_requires_one_reviewed_family_slot():
    active=KnowledgeRelationship(
        "modifier.color",MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag","blue_hoodie","blue hoodie"),
            RelationshipEndpoint("tag","blue","blue"),
        ),
        details=(("modifier_dimension_id","modifier_color"),),
    )
    duplicate=KnowledgeRelationship(
        "modifier.color.duplicate",MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag","blue_hoodie","blue hoodie"),
            RelationshipEndpoint(
                MODIFIER_VALUE_STATE,NOT_SET_MODIFIER_VALUE,"Not set",
            ),
        ),
        details=(("modifier_dimension_id","modifier_color"),),
    )
    invalid=KnowledgeRelationship(
        "modifier.invalid",MODIFIER_VALUE,
        (
            RelationshipEndpoint("category","clothes","Clothes"),
            RelationshipEndpoint("tag","blue","blue"),
        ),
    )

    assert not validate_relationships((active,))
    codes={issue.code for issue in validate_relationships((active,duplicate,invalid))}
    assert {"duplicate_modifier_value_slot","invalid_modifier_value"}<=codes


def test_default_modifier_composition_compiler_requires_exact_field_review(tmp_path):
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    tags=TagDatabase(tmp_path/"tags.json")
    base=tags.add_known_tag("shirt",category="shirt")
    reviewed=tags.add_known_tag("blue shirt",category="shirt")
    reviewed.parent_id=base.id; reviewed.attributes=["blue"]
    reviewed.relation_extras["modifier_value_provenance"]={
        "modifier_color":{
            "value_id":"blue",
            "source":DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
            "reviewed_at":"2026-08-06T12:00:00+00:00",
            "base_tag_id":base.id,
            "tag_name":reviewed.display,
        },
    }
    combined=tags.add_known_tag("blue striped shirt",category="shirt")
    combined.parent_id=base.id; combined.attributes=["blue","striped"]
    combined.relation_extras["modifier_value_provenance"]={
        family:{
            "value_id":value,
            "source":DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
            "reviewed_at":"2026-08-06T12:00:00+00:00",
            "base_tag_id":base.id,
            "tag_name":combined.display,
        }
        for family,value in (
            ("modifier_color","blue"),("modifier_pattern","striped"),
        )
    }
    missing_review=tags.add_known_tag("red shirt",category="shirt")
    missing_review.parent_id=base.id; missing_review.attributes=["red"]
    stale_review=tags.add_known_tag("green shirt",category="shirt")
    stale_review.parent_id=base.id; stale_review.attributes=["green"]
    stale_review.relation_extras["modifier_value_provenance"]={
        "modifier_color":{
            "value_id":"green",
            "source":DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
            "reviewed_at":"2026-08-06T12:00:00+00:00",
            "base_tag_id":base.id,
            "tag_name":"old green shirt name",
        },
    }
    ambiguous=tags.add_known_tag("blue red shirt",category="shirt")
    ambiguous.parent_id=base.id; ambiguous.attributes=["blue","red"]
    ambiguous.relation_extras["modifier_value_provenance"]={
        "modifier_color":{
            "value_id":"blue",
            "source":DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
            "reviewed_at":"2026-08-06T12:00:00+00:00",
            "base_tag_id":base.id,
            "tag_name":ambiguous.display,
        },
    }

    compiled=build_default_modifier_composition_relationships(
        tags,categories,foundation,
    )

    assert len(compiled)==3
    assert {
        (item.source_endpoint.id,dict(item.details)["modifier_dimension_id"])
        for item in compiled
    }=={
        (reviewed.id,"modifier_color"),
        (combined.id,"modifier_color"),
        (combined.id,"modifier_pattern"),
    }
    color=next(
        item for item in compiled
        if item.source_endpoint.id==reviewed.id
    )
    assert color.target_endpoints[0].kind=="modifier_value"
    assert color.target_endpoints[0].id=="blue"
    assert color.layer=="default" and color.reviewed
    assert dict(color.details)=={
        "modifier_dimension_id":"modifier_color",
        "operation":"reviewed_shipped_default",
        "base_tag_id":base.id,
        "tag_name":"blue shirt",
        "review_source":DIRECT_MODIFIER_COMPOSITION_REVIEW_SOURCE,
        "reviewed_at":"2026-08-06T12:00:00+00:00",
        "compatibility_projection":"tag.relations.attributes",
        "default_compiler":DEFAULT_MODIFIER_COMPOSITION_COMPILER,
    }


def test_shipped_modifier_defaults_use_retained_canonical_authority(tmp_path):
    from core.default_sync import load_effective_tag_defaults

    effective=load_effective_tag_defaults(DEFAULTS_DIR)
    tag_path=tmp_path/"tags.json"
    tag_path.write_text(json.dumps({
        "schema_version":TagDatabase.SCHEMA_VERSION,
        "tags":list(effective.tags),
        "merge_rules":[],
        "removed_tag_ids":sorted(effective.removed_tag_ids),
        "merged_tag_ids":effective.merged_tag_ids,
    },ensure_ascii=False),encoding="utf-8")
    tags=TagDatabase(tag_path)
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"categories.json",
    )
    foundation=FoundationKnowledge(
        DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
    )
    stored=RelationshipStore(DEFAULTS_DIR/"relationships.json")
    publish_tag_semantic_authority(tags,stored.relationships.values())
    retained=load_reviewed_default_modifier_composition_relationships(
        tags,categories,foundation,stored.relationships.values(),
    )
    assert build_default_modifier_composition_relationships(
        tags,categories,foundation,
    )==()
    assert len(retained)==2
    assert all(
        dict(item.details).get("reviewed_authority")
        == REVIEWED_MODIFIER_COMPOSITION_AUTHORITY
        for item in retained
    )
    source_ids={"blue_shirt","blue_striped_shirt","striped_shirt"}
    compiled=tuple(
        item for item in stored.relationships.values()
        if item.kind==MODIFIER_VALUE
        and item.source_endpoint is not None
        and item.source_endpoint.id in source_ids
    )

    assert len(compiled)==4
    assert {
        (item.source_endpoint.id,item.target_endpoints[0].label)
        for item in compiled
    }=={
        ("blue_shirt","blue"),
        ("blue_striped_shirt","blue"),
        ("blue_striped_shirt","striped"),
        ("striped_shirt","striped"),
    }
    legacy=KnowledgeRelationshipRegistry.from_legacy(
        tags,kinds=(MODIFIER_VALUE,),
    )
    assert legacy.relationships==()
    service=ModifierCompositionService(
        tags,categories,foundation,
        default_path=DEFAULTS_DIR/"relationships.json",
        user_path=tmp_path/"relationships.json",
    )
    assessment=service.workspace.assess_legacy_migration(legacy)
    assert assessment.legacy_total==0
    assert assessment.already_represented==0
    assert assessment.additions==()
    blue_shirt=service.effective_for_tag("blue_shirt")
    striped_shirt=service.effective_for_tag("striped_shirt")
    combined=service.effective_for_tag("blue_striped_shirt")
    assert blue_shirt.values==("foundation_blue",)
    assert striped_shirt.values==("foundation_striped",)
    assert set(combined.values)=={"blue","striped"}
    assert not blue_shirt.compatibility_values
    assert not striped_shirt.compatibility_values
    assert not combined.compatibility_values
    assert {item.layer for item in combined.canonical}=={"default"}

    tags.tags["blue_shirt"].attributes=["red"]
    with pytest.raises(ValueError,match="lacks matching active canonical authority"):
        load_reviewed_default_modifier_composition_relationships(
            tags,categories,foundation,stored.relationships.values(),
        )


def test_shipped_reusable_modifier_projection_retirement_preserves_other_fields():
    payload={
        "schema_version":2,
        "tags":[{
            "id":"composed",
            "relations":{
                "attributes":["blue"],
                "modifier_value_provenance":{"modifier_color":{"source":"review"}},
                "allowed_modifier_groups":["modifier_color"],
                "allowed_modifier_groups_provenance":{"source":"review"},
                "conflicts":["red"],
                "future_relation":{"kept":True},
            },
        }],
        "future_top":{"kept":True},
    }

    retired=retire_shipped_reusable_modifier_projection_payload(payload)

    assert retired["schema_version"]==3
    relations=retired["tags"][0]["relations"]
    assert "attributes" not in relations
    assert "modifier_value_provenance" not in relations
    assert "allowed_modifier_groups" not in relations
    assert "allowed_modifier_groups_provenance" not in relations
    assert relations["conflicts"]==["red"]
    assert relations["future_relation"]=={"kept":True}
    assert retired["future_top"]=={"kept":True}
    assert payload["tags"][0]["relations"]["attributes"]==["blue"]


def test_modifier_composition_saves_canonical_slot_without_represented_projection(tmp_path):
    service,tags,categories,foundation,base,blue,red,composed,user_path=_service(tmp_path)
    before=service.effective_for_tag(composed.id)
    assert before.values==(blue.id,"future_finish:matte")
    assert before.compatibility_values==before.values

    result=service.apply(
        composed.id,(red.id,"future_finish:matte"),
        ({
            "group":"modifier_color","previous_value_ids":[blue.id],
            "value_id":red.id,"source":"manual_choice",
        },),
        base_tag_id=base.id,tag_name=composed.display,
        expected_fingerprints={},backup_root=tmp_path/"backups",
    )

    relationship_id=modifier_composition_relationship_id(
        composed.id,"modifier_color",
    )
    assert result.relationship_ids==(relationship_id,)
    stored=RelationshipStore(user_path)
    assert stored.extras["future_top"]=={"kept":True}
    relationship=stored.relationships[relationship_id]
    assert relationship.kind==MODIFIER_VALUE
    assert relationship.endpoints[0].id==composed.id
    assert relationship.endpoints[1].id==red.id
    assert dict(relationship.details)["modifier_dimension_id"]=="modifier_color"
    assert dict(relationship.details)["operation"]=="manual_choice"
    saved=TagDatabase(tags.path).tags[composed.id]
    assert saved.attributes==["future_finish:matte"]
    assert saved.attributes_projection_present
    assert json.loads(result.manifest_path.read_text(encoding="utf-8"))["status"]=="complete"
    view=service.effective_for_tag(composed.id)
    assert view.values==(red.id,"future_finish:matte")
    assert view.compatibility_values==("future_finish:matte",)
    assert view.by_family()["modifier_color"].value_id==red.id
    legacy=KnowledgeRelationshipRegistry.from_legacy(
        tags,kinds=(MODIFIER_VALUE,),
    )
    entries=service.workspace.workspace_entries(legacy)
    canonical=next(item for item in entries if item.relationship.id==relationship_id)
    assert canonical.migration_state=="compatibility_projection"
    assert canonical.compatibility_sources==("tag.relations.attributes",)


def test_exact_canonical_literal_suppresses_only_its_matching_projection(tmp_path):
    service,tags,categories,foundation,_base,_blue,_red,composed,user_path=_service(tmp_path)
    composed.attributes=["legacy_blue","future_finish:matte"]
    tags.save()
    relationship=KnowledgeRelationship(
        modifier_composition_relationship_id(composed.id,"modifier_color"),
        MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag",composed.id,composed.display),
            RelationshipEndpoint("modifier_value","legacy_blue","legacy blue"),
        ),
        details=(("modifier_dimension_id","modifier_color"),),
        source="shipped_default",layer="default",
    )
    default_store=RelationshipStore(service.workspace.default_store.path)
    default_store.replace((relationship,)); default_store.save_verified()

    effective=ModifierCompositionService(
        tags,categories,foundation,
        default_path=default_store.path,user_path=user_path,
    ).effective_for_tag(composed.id)

    assert effective.values==("legacy_blue","future_finish:matte")
    assert effective.compatibility_values==("future_finish:matte",)


def test_modifier_composition_service_reuses_one_canonical_resolution_index(
    monkeypatch,tmp_path,
):
    service,_,_,_,base,_,_,composed,_=_service(tmp_path)
    import core.modifier_composition as composition_module

    original=composition_module.modifier_composition_resolutions
    calls=[]
    def counted(*args,**kwargs):
        calls.append(1)
        return original(*args,**kwargs)
    monkeypatch.setattr(
        composition_module,"modifier_composition_resolutions",counted,
    )

    assert service.effective_for_tag(composed.id).tag_id==composed.id
    assert service.effective_for_tag(base.id).tag_id==base.id
    assert service.effective_for_tag(composed.id).tag_id==composed.id
    assert len(calls)==1


def test_modifier_clear_reuses_slot_and_preserves_history_and_future_values(tmp_path):
    service,tags,_categories,_foundation,base,blue,red,composed,user_path=_service(tmp_path)
    first=service.apply(
        composed.id,(red.id,"future_finish:matte"),
        ({
            "group":"modifier_color","previous_value_ids":[blue.id],
            "value_id":red.id,"source":"manual_choice",
        },),
        base_tag_id=base.id,tag_name=composed.display,expected_fingerprints={},
    )
    current=service.effective_for_tag(composed.id).by_family()["modifier_color"]

    cleared=service.apply(
        composed.id,("future_finish:matte",),
        ({
            "group":"modifier_color","previous_value_ids":[red.id],
            "value_id":"","source":"manual_clear",
        },),
        base_tag_id=base.id,tag_name=composed.display,
        expected_fingerprints={"modifier_color":current.record_fingerprint},
    )

    assert cleared.relationship_ids==first.relationship_ids
    relationship=RelationshipStore(user_path).relationships[first.relationship_ids[0]]
    assert relationship.endpoints[1].kind==MODIFIER_VALUE_STATE
    assert relationship.endpoints[1].id==NOT_SET_MODIFIER_VALUE
    assert relationship.extras["modifier_composition_history"][0]["value_id"]==red.id
    assert TagDatabase(tags.path).tags[composed.id].attributes==["future_finish:matte"]
    view=service.effective_for_tag(composed.id)
    assert view.values==("future_finish:matte",)
    assert not view.by_family()["modifier_color"].is_set


def test_modifier_composition_user_not_set_overrides_default_without_mutating_it(tmp_path):
    service,tags,categories,foundation,base,blue,_red,composed,user_path=_service(tmp_path)
    relationship_id=modifier_composition_relationship_id(
        composed.id,"modifier_color",
    )
    default=KnowledgeRelationship(
        relationship_id,MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag",composed.id,composed.display),
            RelationshipEndpoint("tag",blue.id,blue.display),
        ),
        details=(("modifier_dimension_id","modifier_color"),),
        source="shipped_default",layer="default",
    )
    default_store=RelationshipStore(service.workspace.default_store.path)
    default_store.replace((default,)); default_store.save_verified()
    default_before=default_store.path.read_bytes()
    service=ModifierCompositionService(
        tags,categories,foundation,
        default_path=default_store.path,user_path=user_path,
    )
    current=service.effective_for_tag(composed.id)
    assert current.values==(blue.id,"future_finish:matte")

    service.apply(
        composed.id,("future_finish:matte",),
        ({
            "group":"modifier_color","previous_value_ids":[blue.id],
            "value_id":"","source":"manual_clear",
        },),base_tag_id=base.id,tag_name=composed.display,
        expected_fingerprints=current.fingerprints(),
    )

    assert default_store.path.read_bytes()==default_before
    override=RelationshipStore(user_path).relationships[relationship_id]
    assert override.layer=="user"
    assert override.endpoints[1].kind==MODIFIER_VALUE_STATE
    assert service.effective_for_tag(composed.id).values==("future_finish:matte",)


def test_rejected_suggestion_is_canonical_and_name_and_base_scoped(tmp_path):
    service,_tags,_categories,_foundation,base,blue,_red,composed,_user_path=_service(tmp_path)
    composed.attributes=[]
    service.tags.save()
    service=ModifierCompositionService(
        service.tags,service.categories,service.foundation,
        default_path=service.workspace.default_store.path,
        user_path=service.workspace.user_store.path,
    )

    service.apply(
        composed.id,(),
        ({
            "group":"modifier_color","previous_value_ids":[],"value_id":"",
            "source":"reject_exact_name_suggestion",
            "suggested_value_id":blue.id,
        },),
        base_tag_id=base.id,tag_name="blue hoodie",expected_fingerprints={},
    )

    resolution=service.resolutions()[composed.id]["modifier_color"]
    assert resolution.operation=="reject_exact_name_suggestion"
    assert resolution.suggested_value_id==blue.id
    assert resolution.base_tag_id==base.id
    assert resolution.tag_name=="blue hoodie"
    assert resolution.value_id==""


def test_modifier_composition_rejects_stale_relationship_and_tag_files(tmp_path):
    service,tags,categories,foundation,base,blue,red,composed,user_path=_service(tmp_path)
    competing=ModifierCompositionService(
        tags,categories,foundation,
        default_path=service.workspace.default_store.path,user_path=user_path,
    )
    competing.apply(
        composed.id,(red.id,"future_finish:matte"),
        ({
            "group":"modifier_color","previous_value_ids":[blue.id],
            "value_id":red.id,"source":"manual_choice",
        },),base_tag_id=base.id,tag_name=composed.display,
        expected_fingerprints={},
    )

    with pytest.raises(RuntimeError,match="changed after this Tag was opened"):
        service.apply(
            composed.id,(blue.id,"future_finish:matte"),
            ({
                "group":"modifier_color","previous_value_ids":[blue.id],
                "value_id":blue.id,"source":"manual_choice",
            },),base_tag_id=base.id,tag_name=composed.display,
            expected_fingerprints={},
        )


@pytest.mark.parametrize("bound",[False,True])
def test_modifier_composition_failed_readback_restores_both_files(
    tmp_path,monkeypatch,bound,
):
    service,tags,_categories,_foundation,base,blue,red,composed,user_path=_service(tmp_path,bound=bound)
    tag_before=tags.path.read_bytes(); relationships_before=user_path.read_bytes()
    original_payload=TagDatabase._payload

    def corrupt_readback(database):
        payload=original_payload(database)
        if database is not tags:
            payload["corrupt_readback"]={"unexpected":True}
        return payload

    monkeypatch.setattr(TagDatabase,"_payload",corrupt_readback)
    with pytest.raises(RuntimeError,match="read-back verification"):
        service.apply(
            composed.id,(red.id,"future_finish:matte"),
            ({
                "group":"modifier_color","previous_value_ids":[blue.id],
                "value_id":red.id,"source":"manual_choice",
            },),base_tag_id=base.id,tag_name=composed.display,
            expected_fingerprints={},backup_root=tmp_path/"backups",
        )

    assert tags.path.read_bytes()==tag_before
    assert user_path.read_bytes()==relationships_before
    manifest=next((tmp_path/"backups").glob("*/recovery.json"))
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="restored"


def test_modifier_composition_startup_recovery_restores_exact_files(tmp_path):
    tag_path=tmp_path/"tags.json"; relationship_path=tmp_path/"relationships.json"
    tag_path.write_bytes(b"new tags"); relationship_path.write_bytes(b"new relationships")
    backup=tmp_path/"backups"/"relationship-modifier-composition"/"pending"
    backup.mkdir(parents=True)
    (backup/"0_relationships.json").write_bytes(b"old relationships")
    (backup/"1_tags.json").write_bytes(b"old tags")
    manifest={
        "status":"pending","files":[
            {"target":str(relationship_path.resolve()),"backup":"0_relationships.json","existed":True},
            {"target":str(tag_path.resolve()),"backup":"1_tags.json","existed":True},
        ],
    }
    (backup/"recovery.json").write_text(json.dumps(manifest),encoding="utf-8")

    restored=ModifierCompositionService.recover_interrupted(tmp_path)

    assert restored==(backup/"recovery.json",)
    assert relationship_path.read_bytes()==b"old relationships"
    assert tag_path.read_bytes()==b"old tags"
    assert json.loads((backup/"recovery.json").read_text(encoding="utf-8"))["status"]=="restored"


def test_modifier_composition_resolution_is_bounded_for_twenty_thousand_slots():
    relationships=tuple(
        KnowledgeRelationship(
            f"modifier.{index:05d}",MODIFIER_VALUE,
            (
                RelationshipEndpoint("tag",f"composed_{index:05d}"),
                RelationshipEndpoint("tag",f"value_{index:05d}"),
            ),
            details=(("modifier_dimension_id","modifier_color"),),
        )
        for index in range(20_000)
    )

    started=time.perf_counter()
    resolutions=modifier_composition_resolutions(relationships)
    elapsed=time.perf_counter()-started

    assert len(resolutions)==20_000
    assert resolutions["composed_19999"]["modifier_color"].value_id=="value_19999"
    assert elapsed<3.0
