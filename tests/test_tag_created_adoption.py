from __future__ import annotations

import copy
import json

import pytest

import core.tag_record_save as save_module
from core.knowledge_relationships import (
    ALLOWED_DIMENSION,
    IDENTITY_ALIAS,
    MODIFIER_VALUE,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.category_registry import exact_category_anchor_ids
from core.scoped_constraint_projection import (
    SCOPED_CONSTRAINT_COMPATIBILITY_PROJECTION,
    scoped_constraint_compatibility_payload,
)
from core.tag_database import TagDatabase
from core.tag_palette_index import prepare_tag_palette_index
from core.tag_record_save import (
    TagCreatedSaveDelta,
    TagDetailsSaveRequest,
    TagRecordSaveRequest,
    TagSaveAuthorities,
    load_tag_save_authority,
    prepare_created_tag_adoption,
    prepare_created_tag_adoption_steps,
    save_tag_details,
    source_stamp,
)


CREATED_ID="created_tag"


@pytest.mark.parametrize('canonical_aliases',[False,True])
@pytest.mark.parametrize('display',['Created Name','Existing'])
def test_created_lookup_matches_complete_rebuild_and_detaches_candidate_indexes(
    tmp_path,canonical_aliases,display,
):
    from core.tag_database import TagRecord

    live=TagDatabase(tmp_path/'tags.json')
    existing=TagRecord(id='existing',display='Existing',aliases=['Created Name'],conflicts=['created'])
    other=TagRecord(id='other',display='Other',aliases=['Shared Alias'])
    live.tags={record.id:record for record in (existing,other)}
    live._rebuild_lookup()
    if canonical_aliases:
        live.configure_alias_authority({
            'new alias':('other',),'created name':('other',),'suppressed':(),
        },('new alias','created name','suppressed'))
    before=_live_snapshot(live)
    record=TagRecord(id='created',display=display,
        aliases=['Shared Alias','new_alias','New Alias','suppressed','Existing'],
        conflicts=['created','other','missing'])
    class NoTagScan(dict):
        def values(self):
            raise AssertionError('Single-create index extension must not rescan every Tag')
    candidate=copy.copy(live)
    candidate.tags=NoTagScan({**live.tags,record.id:record})
    candidate._extend_created_record_lookup(record)
    oracle=copy.copy(candidate)
    oracle.tags=dict(candidate.tags)
    oracle._rebuild_lookup()
    for name in ('_lookup','_display_name_owners','_inline_alias_owners','_legacy_conflict_index'):
        assert getattr(candidate,name)==getattr(oracle,name)
        assert getattr(candidate,name) is not getattr(live,name)
    assert candidate._relationship_signature_revision==live._relationship_signature_revision+1
    assert _live_snapshot(live)==before
    candidate._legacy_conflict_index['existing'].add('candidate-only')
    assert _live_snapshot(live)==before


def _write_json(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(
        json.dumps(payload,indent=2,ensure_ascii=False)+"\n",
        encoding="utf-8",
    )


def _fixture(tmp_path):
    defaults=tmp_path/"defaults"
    user=tmp_path/"user"
    category_default=defaults/"categories.json"
    category_user=user/"categories.json"
    modifiers=defaults/"modifiers.json"
    concepts=defaults/"concepts.json"
    relationship_default=defaults/"relationships.json"
    relationship_user=user/"relationships.json"
    tag_path=user/"tags.json"
    _write_json(category_default,{"schema_version":6,"categories":[
        {
            "id":"created_category","name":"Created Canonical",
            "ordering":{"group":"scene","priority":217,"reviewed":True},
        },
        {"id":"test","name":"Test"},
        {
            "id":"modifier_color","name":"Color",
            "semantic_role":"modifier_color",
        },
    ]})
    _write_json(category_user,{"schema_version":6,"categories":[]})
    _write_json(modifiers,{"groups":{},"future_modifier_root":{"keep":[1]}})
    _write_json(concepts,{"concepts":[],"future_concept_root":{"keep":[2]}})
    relationships=(
        KnowledgeRelationship(
            id="alias.created.synthetic",
            kind=IDENTITY_ALIAS,
            endpoints=(
                RelationshipEndpoint("alias_text","created former","Created Former"),
                RelationshipEndpoint("tag",CREATED_ID,"Created Canonical"),
            ),
            source="synthetic_review",
            layer="default",
            details=(("compatibility_projection","tag.aliases"),("alias_order","0")),
        ),
        KnowledgeRelationship(
            id="specificity.created.synthetic",
            kind=SPECIFICITY,
            endpoints=(
                RelationshipEndpoint("tag",CREATED_ID,"Created Canonical"),
                RelationshipEndpoint("tag","parent_tag","Parent Tag"),
            ),
            source="synthetic_review",
            layer="default",
            details=(("compatibility_projection","tag.relations.parent"),),
        ),
        KnowledgeRelationship(
            id="modifier.created.synthetic",
            kind=MODIFIER_VALUE,
            endpoints=(
                RelationshipEndpoint("tag",CREATED_ID,"Created Canonical"),
                RelationshipEndpoint("tag","blue_tag","Blue"),
            ),
            source="synthetic_review",
            layer="default",
            details=(("modifier_dimension_id","modifier_color"),),
        ),
        KnowledgeRelationship(
            id="allowed.created.synthetic",
            kind=ALLOWED_DIMENSION,
            endpoints=(
                RelationshipEndpoint("tag",CREATED_ID,"Created Canonical"),
                RelationshipEndpoint(
                    "modifier_dimension","modifier_color","Color",
                ),
            ),
            source="synthetic_review",
            layer="default",
            details=((
                "compatibility_projection",
                "tag.relations.allowed_modifier_groups",
            ),),
        ),
        KnowledgeRelationship(
            id="constraint.created.synthetic",
            kind=SCOPED_CONSTRAINT,
            endpoints=(
                RelationshipEndpoint("tag",CREATED_ID,"Created Canonical"),
                RelationshipEndpoint("tag","untouched_tag","Untouched Tag"),
            ),
            directed=False,
            scope="same_object",
            source="synthetic_review",
            layer="default",
            details=((
                "compatibility_projection",
                SCOPED_CONSTRAINT_COMPATIBILITY_PROJECTION,
            ),),
        ),
    )
    _write_json(relationship_default,{
        "schema_version":2,
        "relationships":[item.to_dict() for item in relationships],
        "future_relationship_root":{"keep":[3]},
    })
    _write_json(relationship_user,{"schema_version":2,"relationships":[]})
    _write_json(tag_path,{
        "schema_version":TagDatabase.SCHEMA_VERSION,
        "tags":[
            {
                "id":"parent_tag","display":"Parent Tag","category":"test",
                "future_parent":{"nested":[{"keep":True}]},
            },
            {
                "id":"untouched_tag","display":"Untouched Tag","category":"test",
                "aliases":["Untouched Inline"],
                "provenance":[{"source":"synthetic","unknown":{"keep":[4]}}],
                "future_record":{"nested":[1,{"exact":True}]},
            },
            {
                "id":"blue_tag","display":"Blue","category":"modifier_color",
                "future_modifier_value":{"keep":True},
            },
        ],
        "merge_rules":[],
        "future_tag_root":{"nested":{"keep":[5]}},
    })
    source_paths=(category_default,category_user,modifiers,concepts)
    authorities=TagSaveAuthorities(
        category_default,category_user,modifiers,concepts,
        relationship_default,relationship_user,
        relationship_default.read_bytes(),relationship_user.read_bytes(),
        tuple((path,source_stamp(path)) for path in source_paths),
    )
    live,services=load_tag_save_authority(tag_path,authorities)
    created={
        "id":CREATED_ID,
        "display":"Created Canonical",
        "category":"created_category",
        "aliases":["Created Inline"],
        "provenance":[{"source":"synthetic create","receipt":{"keep":[6]}}],
        "content_sensitivity":{
            "minimum_rating":"sensitive",
            "content_flags":["violence"],
            "classification_confidence":0.75,
            "classification_status":"reviewed",
            "provenance":[{"source":"synthetic review"}],
            "future_sensitivity":{"keep":[7]},
        },
        "ordering":{
            "group":"other","priority":100,"reviewed":False,
            "provenance":[],"future_ordering":{"keep":[8]},
        },
        "relations":{"future_relation":{"keep":[9]}},
        "future_record":{"nested":[{"keep":10}]},
    }
    record_request=TagRecordSaveRequest(
        tag_path,live._loaded_bytes,json.dumps(created,ensure_ascii=False),True,
    )
    request=TagDetailsSaveRequest(
        record_request,authorities,"record","{}",True,None,True,
    )
    return live,services,request,created


def _save_delta(request,monkeypatch=None):
    if monkeypatch is None:
        result=save_tag_details(request)
    else:
        calls=[]
        with monkeypatch.context() as scoped:
            scoped.setattr(
                save_module,"load_tag_save_authority",
                lambda *_args,**_kwargs:calls.append(True),
            )
            result=save_tag_details(request)
        assert calls==[]
    assert isinstance(result,TagCreatedSaveDelta)
    assert set(result.__dataclass_fields__)=={
        "saved_bytes","record","relationship_bytes","impact",
    }
    assert result.record is request.record
    assert result.saved_bytes==request.record.path.read_bytes()
    return result


def _live_snapshot(live):
    cache_names=(
        "_lookup","_display_name_owners","_inline_alias_owners","_legacy_conflict_index",
        "_canonical_alias_owners","_canonical_aliases_by_owner",
        "_canonical_parent_targets","_canonical_implies_by_source",
        "_represented_conflict_targets","_modifier_compatibility_values",
        "_modifier_families_by_source","_represented_allowed_dimension_sources",
    )
    return (
        id(live.tags),
        tuple((key,id(record),record.to_dict()) for key,record in live.tags.items()),
        tuple((name,copy.deepcopy(getattr(live,name,None))) for name in cache_names),
        live._loaded_bytes,
        getattr(live,"_relationship_signature_revision",0),
        id(getattr(live,"_categories",None)),
    )


def _finish(steps):
    while True:
        try:
            next(steps)
        except StopIteration as completed:
            return completed.value


def _palette_shape(palette):
    return (
        palette.known_keys,
        tuple(record.id for record in palette.ordered_records),
        tuple(
            (record.id,key,haystack,path_ids)
            for record,key,haystack,path_ids in palette.ordered_entries
        ),
        {
            key:tuple(record.id for record in records)
            for key,records in palette.exact_identity_index.items()
        },
        palette.descendant_counts,
    )


def test_receipt_only_create_adopts_full_authority_without_cloning_live_records(
    tmp_path,monkeypatch,
):
    live,_services,request,created=_fixture(tmp_path)
    expected_records=live.tags
    expected_revision=live._relationship_signature_revision
    unchanged={key:record for key,record in live.tags.items()}
    live_before=_live_snapshot(live)

    delta=_save_delta(request,monkeypatch)

    assert _live_snapshot(live)==live_before
    assert CREATED_ID not in live.tags
    with monkeypatch.context() as scoped:
        scoped.setattr(TagDatabase,'_rebuild_lookup',lambda *_:pytest.fail(
            'Verified single-record adoption must not rebuild all Tag ownership indexes'))
        result=prepare_created_tag_adoption(
            live,request,delta,
            expected_records=expected_records,
            expected_revision=expected_revision,
        )
    candidate=result.database
    full_database,full_services=load_tag_save_authority(
        request.record.path,request.authorities,
    )
    full_palette=prepare_tag_palette_index(
        full_database,full_database._categories,
    )
    assert candidate is not live
    assert candidate.tags is not live.tags
    assert CREATED_ID not in live.tags
    assert all(candidate.tags[key] is record for key,record in unchanged.items())
    assert all(live.tags[key] is record for key,record in unchanged.items())
    assert candidate._payload()==full_database._payload()
    assert candidate.tags[CREATED_ID].extras["future_record"]==created["future_record"]
    assert candidate.tags[CREATED_ID].content_sensitivity.extras[
        "future_sensitivity"
    ]==created["content_sensitivity"]["future_sensitivity"]
    assert candidate.tags[CREATED_ID].ordering.extras[
        "future_ordering"
    ]==created["ordering"]["future_ordering"]
    assert candidate._payload_extras==full_database._payload_extras
    assert candidate.identity_names(CREATED_ID)==full_database.identity_names(CREATED_ID)
    assert result.services["tag_alias_service"].effective_for_tag(
        CREATED_ID
    )==full_services["tag_alias_service"].effective_for_tag(CREATED_ID)
    assert result.services["tag_semantic_service"].effective_for_tag(
        CREATED_ID
    )==full_services["tag_semantic_service"].effective_for_tag(CREATED_ID)
    assert result.services["tag_alias_service"].effective_for_tag(
        CREATED_ID
    ).aliases==("Created Inline","Created Former")
    assert result.services["tag_semantic_service"].effective_for_tag(
        CREATED_ID
    ).parent_id=="parent_tag"
    modifier=result.services["modifier_composition_service"].effective_for_tag(
        CREATED_ID
    )
    full_modifier=full_services[
        "modifier_composition_service"
    ].effective_for_tag(CREATED_ID)
    assert modifier==full_modifier
    assert modifier.by_family()["modifier_color"].value_id=="blue_tag"
    allowed=result.services["modifier_policy_service"].effective_for_tag(
        CREATED_ID
    )
    full_allowed=full_services["modifier_policy_service"].effective_for_tag(
        CREATED_ID
    )
    assert allowed==full_allowed
    assert allowed.groups==("modifier_color",)
    assert allowed.authority=="canonical_default"
    assert allowed.relationship_ids==("allowed.created.synthetic",)
    assert candidate._represented_conflict_targets[CREATED_ID]==(
        "untouched_tag",
    )
    assert full_database._represented_conflict_targets[CREATED_ID]==(
        "untouched_tag",
    )
    stored_relations=candidate._record_payload(
        candidate.tags[CREATED_ID]
    )["relations"]
    assert "conflicts" not in stored_relations
    compatibility=scoped_constraint_compatibility_payload(
        candidate.tags[CREATED_ID],
        result.services["relationship_workspace"].effective,
    )
    assert compatibility["relations"]["conflicts"]==["untouched_tag"]
    candidate_anchors=exact_category_anchor_ids(
        candidate._categories.categories.values(),candidate.tags.values(),
    )
    full_anchors=exact_category_anchor_ids(
        full_database._categories.categories.values(),full_database.tags.values(),
    )
    assert candidate_anchors==full_anchors
    assert candidate_anchors["created_category"]==CREATED_ID
    assert result.palette_index is not None
    assert _palette_shape(result.palette_index)==_palette_shape(full_palette)
    assert result.palette_index.exact_identity_index[
        "created canonical"
    ]==(candidate.tags[CREATED_ID],)
    assert result.palette_index.exact_identity_index[
        "created former"
    ]==(candidate.tags[CREATED_ID],)
    assert result.palette_index.exact_identity_index[
        "created inline"
    ]==(candidate.tags[CREATED_ID],)
    assert result.palette_index.descendant_counts["created_category"]==1
    assert candidate.tags[CREATED_ID].ordering.group=="scene"
    assert candidate.tags[CREATED_ID].ordering.priority==217
    assert result.record_change is request.record


def _make_stale(kind,live,request,delta):
    if kind=="bytes":
        request.record.path.write_bytes(delta.saved_bytes+b" ")
    elif kind=="loaded_bytes":
        live._loaded_bytes=b"stale live receipt"
    elif kind=="map":
        live.tags=dict(live.tags)
    elif kind=="revision":
        live._relationship_signature_revision+=1
    elif kind=="authority":
        payload=json.loads(request.authorities.category_user.read_text(encoding="utf-8"))
        payload["external_revision"]="changed"
        _write_json(request.authorities.category_user,payload)
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize(
    "stale_kind",("bytes","loaded_bytes","map","revision","authority"),
)
def test_create_adoption_rejects_stale_inputs_before_preparation(
    tmp_path,stale_kind,
):
    live,_services,request,_created=_fixture(tmp_path)
    expected_records=live.tags
    expected_revision=live._relationship_signature_revision
    delta=_save_delta(request)
    _make_stale(stale_kind,live,request,delta)
    live_before=_live_snapshot(live)

    with pytest.raises(RuntimeError):
        prepare_created_tag_adoption(
            live,request,delta,
            expected_records=expected_records,
            expected_revision=expected_revision,
        )

    assert _live_snapshot(live)==live_before
    assert CREATED_ID not in live.tags


@pytest.mark.parametrize(
    "stale_kind",("bytes","loaded_bytes","map","revision","authority"),
)
def test_create_adoption_rejects_stale_inputs_after_authority_phases(
    tmp_path,stale_kind,
):
    live,_services,request,_created=_fixture(tmp_path)
    expected_records=live.tags
    expected_revision=live._relationship_signature_revision
    delta=_save_delta(request)
    steps=prepare_created_tag_adoption_steps(
        live,request,delta,
        expected_records=expected_records,
        expected_revision=expected_revision,
    )
    for _ in range(9):
        assert next(steps) is None
    _make_stale(stale_kind,live,request,delta)
    live_before=_live_snapshot(live)

    with pytest.raises(RuntimeError):
        _finish(steps)

    assert _live_snapshot(live)==live_before
    assert CREATED_ID not in live.tags


def test_abandoned_prepared_candidate_does_not_mutate_live_snapshot(tmp_path):
    live,_services,request,_created=_fixture(tmp_path)
    delta=_save_delta(request)
    live_before=_live_snapshot(live)
    steps=prepare_created_tag_adoption_steps(
        live,request,delta,
        expected_records=live.tags,
        expected_revision=live._relationship_signature_revision,
    )

    assert next(steps) is None
    steps.close()

    assert _live_snapshot(live)==live_before
    assert CREATED_ID not in live.tags


def test_optional_palette_failure_preserves_verified_adoption(tmp_path,monkeypatch):
    import core.tag_palette_index as palette_module
    live,_services,request,_created=_fixture(tmp_path)
    before=_live_snapshot(live)
    delta=_save_delta(request)
    def unavailable(*_args):
        yield
        raise RuntimeError("synthetic optional palette failure")
    monkeypatch.setattr(palette_module,"prepare_tag_palette_index_steps",unavailable)
    result=prepare_created_tag_adoption(live,request,delta,
        expected_records=live.tags,expected_revision=live._relationship_signature_revision)
    assert result.palette_index is None
    assert result.database.tags[CREATED_ID].display=="Created Canonical"
    assert result.database._loaded_bytes==request.record.path.read_bytes()
    assert _live_snapshot(live)==before
