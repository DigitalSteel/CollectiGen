from __future__ import annotations

import importlib.util
import json
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

from core.knowledge_relationships import (
    ENTAILMENT,
    SPECIFICITY,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase,TagRecord
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core.tag_semantic_relationships import (
    DEFAULT_SEMANTIC_COMPILER,
    DEFAULT_SEMANTIC_SOURCE,
    REVIEWED_TAG_SEMANTIC_AUTHORITY,
    TagCategoryAssignment,
    TagSemanticChange,
    TagSemanticRelationshipService,
    effective_tag_semantic_links,
    load_reviewed_default_tag_semantic_relationships,
    retire_tag_semantic_projection_payload,
    tag_semantic_compatibility_payload,
    tag_semantic_relationship_index,
    tag_semantic_relationship_id,
)


def _stores(tmp_path, *, bound=False):
    default_path=tmp_path/"defaults"/"relationships.json"
    user_path=tmp_path/"user"/"relationships.json"
    default_path.parent.mkdir(parents=True)
    default_path.write_text(
        json.dumps({"schema_version":1,"relationships":[]})+"\n",
        encoding="utf-8",
    )
    tags=TagDatabase(tmp_path/"user"/"tags.json", rule_pair_admission=RulePairAdmission(tmp_path/"user") if bound else None)
    source=tags.add_known_tag("specific",category="test")
    parent=tags.add_known_tag("broad",category="test")
    implied=tags.add_known_tag("meaning",category="test")
    tags.save()
    return tags,source,parent,implied,default_path,user_path


@pytest.mark.parametrize("action", ["apply", "recover"])
def test_bound_semantic_pending_refuses_before_work(tmp_path, monkeypatch, action):
    tags,source,parent,_,default,user=_stores(tmp_path,bound=True)
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    before=tags.path.read_bytes()
    pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending recovery")
    monkeypatch.setattr(service,"_apply_admitted",lambda *_a,**_k:pytest.fail("Apply started"))
    monkeypatch.setattr(TagSemanticRelationshipService,"_recover_interrupted_admitted",
        classmethod(lambda *_a,**_k:pytest.fail("Recovery started")))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="apply": service.apply((TagSemanticChange(source.id,parent_id=parent.id),))
        else: service.recover_interrupted(tags.path.parent)
    assert tags.path.read_bytes()==before and not user.exists()
    assert not (tags.path.parent/"backups").exists()


def test_semantic_saved_workspace_retains_binding_and_rejects_rebinding(tmp_path,monkeypatch):
    tags,source,parent,_,default,user=_stores(tmp_path,bound=True)
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    admission=tags.rule_pair_admission
    original_admit=RulePairAdmission.admit; depth=0
    @contextmanager
    def tracked(binding):
        nonlocal depth
        with original_admit(binding):
            depth+=1
            try: yield
            finally: depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_rebuild=service._rebuild_index
    def checked_rebuild():
        assert depth>0 and service.workspace.tags.rule_pair_admission==admission
        original_rebuild()
    monkeypatch.setattr(service,"_rebuild_index",checked_rebuild)
    service.apply((TagSemanticChange(source.id,parent_id=parent.id),))
    assert depth==0 and service.workspace.tags.rule_pair_admission==admission
    with pytest.raises(ValueError,match="No semantic"):
        service.apply(())
    assert depth==0
    service.workspace.user_store.path=tmp_path/"foreign"/"relationships.json"
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Tag meaning"):
        service.apply((TagSemanticChange(source.id),))
    assert not service.workspace.user_store.path.exists()
    service.workspace.user_store.path=user
    original_path=tags.path
    tags.path=tmp_path/"different.json"
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Tag meaning"):
        service.apply((TagSemanticChange(source.id),))
    assert not tags.path.exists()
    with pytest.raises(ValueError,match="exact Knowledge participant"):
        TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    tags.path=original_path; tags.rule_pair_admission=None
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Tag meaning"):
        service.apply((TagSemanticChange(source.id),))


def test_historical_relationship_output_audit_is_current():
    script_path = (
        Path(__file__).resolve().parents[1]
        / "tools"
        / "Audit-HistoricalRelationshipOutput.py"
    )
    spec = importlib.util.spec_from_file_location(
        "collectigen_historical_relationship_output_test", script_path,
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.snapshot_summary(module.current_snapshot()) == (
        module.EXPECTED_SUMMARY
    )


def test_reviewed_default_semantic_loader_validates_and_normalizes_authority(
    tmp_path,
):
    tags,source,parent,implied,_default,_user=_stores(tmp_path)
    source.parent_id=parent.id
    source.implies=[parent.id,implied.display]
    relationships=(
        KnowledgeRelationship(
            id=tag_semantic_relationship_id(SPECIFICITY,source.id),
            kind=SPECIFICITY,
            endpoints=(
                RelationshipEndpoint("tag",source.id,"stale source"),
                RelationshipEndpoint("tag",parent.id,"stale parent"),
            ),
            scope="any",layer="default",source=DEFAULT_SEMANTIC_SOURCE,
            details=(
                ("compatibility_projection","tag.relations.parent"),
                ("default_compiler",DEFAULT_SEMANTIC_COMPILER),
            ),
        ),
        KnowledgeRelationship(
            id=tag_semantic_relationship_id(ENTAILMENT,source.id),
            kind=ENTAILMENT,
            endpoints=(
                RelationshipEndpoint("tag",source.id,"stale source"),
                RelationshipEndpoint("tag",implied.id,"stale implied"),
            ),
            scope="any",layer="default",source=DEFAULT_SEMANTIC_SOURCE,
            details=(
                ("compatibility_projection","tag.relations.implies"),
                ("default_compiler",DEFAULT_SEMANTIC_COMPILER),
            ),
        ),
    )

    loaded=load_reviewed_default_tag_semantic_relationships(tags,relationships)

    by_kind={item.kind:item for item in loaded}
    assert set(by_kind)=={SPECIFICITY,ENTAILMENT}
    assert by_kind[SPECIFICITY].target_endpoints[0].id==parent.id
    assert tuple(
        endpoint.id for endpoint in by_kind[ENTAILMENT].target_endpoints
    )==(implied.id,)
    assert all(item.layer=="default" and item.reviewed for item in loaded)
    assert all(
        dict(item.details)["reviewed_authority"]
        ==REVIEWED_TAG_SEMANTIC_AUTHORITY
        for item in loaded
    )
    assert all("default_compiler" not in dict(item.details) for item in loaded)
    assert by_kind[SPECIFICITY].source_endpoint.label==source.display
    assert by_kind[SPECIFICITY].target_endpoints[0].label==parent.display
    assert source.parent_id==parent.id
    assert source.implies==[parent.id,implied.display]


def test_reviewed_default_semantic_loader_rejects_unrepresented_projection(tmp_path):
    tags,source,_parent,_implied,_default,_user=_stores(tmp_path)
    source.implies=["missing reviewed meaning"]
    with pytest.raises(ValueError,match="lacks matching active canonical authority"):
        load_reviewed_default_tag_semantic_relationships(tags,())

    source.implies=[source.id]
    with pytest.raises(ValueError,match="lacks matching active canonical authority"):
        load_reviewed_default_tag_semantic_relationships(tags,())


def test_shipped_semantic_defaults_match_compiler_and_cover_legacy_edges(tmp_path):
    from core.default_sync import load_effective_tag_defaults
    from core.knowledge_relationships import KnowledgeRelationshipRegistry
    from core.relationship_workspace import RelationshipWorkspaceService

    defaults=Path("data/defaults")
    effective=load_effective_tag_defaults(defaults)
    tag_path=tmp_path/"tags.json"
    tag_path.write_text(json.dumps({
        "schema_version":TagDatabase.SCHEMA_VERSION,
        "tags":list(effective.tags),
        "merge_rules":[],
        "removed_tag_ids":sorted(effective.removed_tag_ids),
        "merged_tag_ids":effective.merged_tag_ids,
    },ensure_ascii=False),encoding="utf-8")
    tags=TagDatabase(tag_path)
    stored=RelationshipStore(defaults/"relationships.json")
    retained=load_reviewed_default_tag_semantic_relationships(
        tags,stored.relationships.values(),
    )

    assert len(retained)==48  # Crop Top no longer guarantees Shirt.
    assert sum(item.kind==SPECIFICITY for item in retained)==37
    assert sum(item.kind==ENTAILMENT for item in retained)==11
    assert all(
        dict(item.details).get("reviewed_authority")
        == REVIEWED_TAG_SEMANTIC_AUTHORITY
        for item in retained
    )

    legacy=KnowledgeRelationshipRegistry.from_legacy(
        tags,kinds=(SPECIFICITY,ENTAILMENT),
    )
    blue_striped=tuple(
        item for item in stored.relationships.values()
        if item.source_endpoint is not None
        and item.source_endpoint.id=="blue_striped_shirt"
    )
    assert {
        endpoint.id
        for item in blue_striped
        for endpoint in item.target_endpoints
    } >= {"blue_shirt","striped_shirt"}
    workspace=RelationshipWorkspaceService(
        defaults/"relationships.json",tmp_path/"relationships.json",
    )
    assessment=workspace.assess_legacy_migration(legacy)
    assert assessment.legacy_total==0
    assert assessment.already_represented==0
    assert assessment.additions==()
    for name in (
        "foundation_tags.json", "community_tags.json", "promoted_tags.json",
    ):
        payload=json.loads((defaults/name).read_text(encoding="utf-8"))
        assert payload["schema_version"]>=2
        assert not any(
            "parent" in item.get("relations",{})
            or "implies" in item.get("relations",{})
            for item in payload["tags"]
        )

    two_tone=next(
        item for item in retained
        if item.kind==SPECIFICITY
        and item.source_endpoint is not None
        and item.source_endpoint.id=="two-tone"
    )
    assert tuple(item.id for item in two_tone.target_endpoints)==("multicolored",)


def test_canonical_source_authority_suppresses_inline_projection(tmp_path):
    tags,source,parent,implied,_default,user=_stores(tmp_path)
    source.parent_id=parent.id
    source.implies=[implied.id]
    disabled_parent=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,source.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        disabled=True,
        layer="user",
    )
    canonical_implies=KnowledgeRelationship(
        id=tag_semantic_relationship_id(ENTAILMENT,source.id),
        kind=ENTAILMENT,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="user",
    )
    store=RelationshipStore(user)
    store.replace((disabled_parent,canonical_implies)); store.save_verified()

    resolved=effective_tag_semantic_links(source,store.relationships.values())

    assert resolved.parent_id==""
    assert resolved.implies==(parent.id,)
    assert resolved.specificity_represented
    assert resolved.compatibility_parent_id==parent.id
    assert resolved.compatibility_implies==(implied.id,)


def test_broader_tag_authority_owns_redundant_inline_implication(tmp_path):
    tags,source,parent,_implied,_default,_user=_stores(tmp_path)
    source.parent_id=parent.display
    source.implies=[parent.display]
    canonical_parent=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,source.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="user",disabled=True,
    )

    resolved=effective_tag_semantic_links(source,(canonical_parent,))

    assert resolved.parent_id==""
    assert resolved.implies==()
    assert resolved.specificity_represented
    assert resolved.entailment_represented
    payload={"schema_version":1,"tags":[source.to_dict()]}
    retired=retire_tag_semantic_projection_payload(payload,(canonical_parent,))
    assert retired["schema_version"]==2
    assert "parent" not in retired["tags"][0]["relations"]
    assert "implies" not in retired["tags"][0]["relations"]


def test_projection_retirement_preserves_partially_unrepresented_implication(tmp_path):
    tags,source,parent,implied,_default,_user=_stores(tmp_path)
    source.parent_id=parent.id
    source.implies=[parent.id,implied.id]
    canonical_parent=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,source.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="default",
    )

    retired=retire_tag_semantic_projection_payload(
        {"schema_version":1,"tags":[source.to_dict()]},
        (canonical_parent,),
    )

    assert "parent" not in retired["tags"][0]["relations"]
    assert retired["tags"][0]["relations"]["implies"]==[
        parent.id,implied.id,
    ]


def test_database_semantic_readers_use_canonical_authority_not_stale_projection(
    tmp_path,
):
    tags,source,parent,implied,default,user=_stores(tmp_path)
    source.parent_id=implied.id
    source.implies=[implied.id]
    canonical_parent=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,source.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="user",
    )
    disabled_implies=KnowledgeRelationship(
        id=tag_semantic_relationship_id(ENTAILMENT,source.id),
        kind=ENTAILMENT,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",implied.id,implied.display),
        ),
        layer="user",disabled=True,
    )
    store=RelationshipStore(user)
    store.replace((canonical_parent,disabled_implies)); store.save_verified()

    TagSemanticRelationshipService(tags,default_path=default,user_path=user)

    assert tags.effective_parent_id(source)==parent.id
    assert tags.effective_implies(source)==()
    assert tags.effective_semantic_ids(source)==(parent.id,())
    assert tags.effective_base_tag(source)==(parent.id,None,"explicit")


def test_application_semantic_configuration_survives_tag_reload(tmp_path,monkeypatch):
    import core.app_state as app_state_module

    tags,source,parent,implied,default,user=_stores(tmp_path)
    source.parent_id=implied.id; source.implies=[implied.id]; tags.save()
    relationships=(
        KnowledgeRelationship(
            id=tag_semantic_relationship_id(SPECIFICITY,source.id),
            kind=SPECIFICITY,
            endpoints=(
                RelationshipEndpoint("tag",source.id,source.display),
                RelationshipEndpoint("tag",parent.id,parent.display),
            ),layer="user",
        ),
        KnowledgeRelationship(
            id=tag_semantic_relationship_id(ENTAILMENT,source.id),
            kind=ENTAILMENT,
            endpoints=(
                RelationshipEndpoint("tag",source.id,source.display),
                RelationshipEndpoint("tag",implied.id,implied.display),
            ),layer="user",disabled=True,
        ),
    )
    store=RelationshipStore(user); store.replace(relationships); store.save_verified()
    monkeypatch.setattr(app_state_module,"DEFAULTS_DIR",default.parent)
    monkeypatch.setattr(app_state_module,"RELATIONSHIPS_PATH",user)

    app_state_module._configure_semantic_authority(tags)
    assert tags.effective_semantic_ids(source)==(parent.id,())
    tags.load(); app_state_module._configure_semantic_authority(tags)
    assert tags.effective_semantic_ids(source.id)==(parent.id,())


def test_ambiguous_canonical_parent_fails_closed_without_category_fallback(tmp_path):
    tags,source,parent,implied,default,user=_stores(tmp_path)
    store=RelationshipStore(user)
    store.replace((
        KnowledgeRelationship(
            id="specificity.first",kind=SPECIFICITY,
            endpoints=(
                RelationshipEndpoint("tag",source.id,source.display),
                RelationshipEndpoint("tag",parent.id,parent.display),
            ),
            layer="user",
        ),
        KnowledgeRelationship(
            id="specificity.second",kind=SPECIFICITY,
            endpoints=(
                RelationshipEndpoint("tag",source.id,source.display),
                RelationshipEndpoint("tag",implied.id,implied.display),
            ),
            layer="user",
        ),
    )); store.save_verified()
    service=TagSemanticRelationshipService(
        tags,default_path=default,user_path=user,
    )

    assert tags.semantic_parent_is_ambiguous(source)
    assert tags.effective_parent_id(source)==""
    assert tags.effective_base_tag(source)==("",None,"ambiguous_explicit")
    with pytest.raises(ValueError,match="more than one active Broader Tag"):
        service.effective_for_tag(source.id)


def test_cycle_validation_uses_effective_canonical_graph(tmp_path):
    tags,source,parent,_implied,default,user=_stores(tmp_path)
    parent.parent_id=source.id
    relationship=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,parent.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",parent.id,parent.display),
            RelationshipEndpoint("tag",source.id,source.display),
        ),
        layer="user",disabled=True,
    )
    store=RelationshipStore(user); store.replace((relationship,)); store.save_verified()
    TagSemanticRelationshipService(tags,default_path=default,user_path=user)

    assert tags.validate_tag_relationships(
        source.id,parent_id=parent.id,
    )[0]==parent.id

    store.replace((KnowledgeRelationship.from_dict({
        **relationship.to_dict(),"disabled":False,
    }),)); store.save_verified()
    TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    with pytest.raises(ValueError,match="cycle"):
        tags.validate_tag_relationships(source.id,parent_id=parent.id)


def test_semantic_service_saves_canonical_links_without_live_projection(tmp_path):
    tags,source,parent,implied,default,user=_stores(tmp_path)
    service=TagSemanticRelationshipService(
        tags,default_path=default,user_path=user,
    )

    result=service.apply((TagSemanticChange(
        source.id,parent_id=parent.id,implies=(implied.id,),
        source="test_review",reason="reviewed test",
    ),))

    saved_tags=TagDatabase(tags.path)
    saved=RelationshipStore(user)
    resolved=effective_tag_semantic_links(
        saved_tags.tags[source.id],saved.relationships.values(),
    )
    assert resolved.parent_id==parent.id
    assert resolved.implies==(implied.id,)
    assert saved_tags.tags[source.id].parent_id is None
    assert saved_tags.tags[source.id].implies==[]
    stored_source=next(
        item for item in json.loads(tags.path.read_text(encoding="utf-8"))["tags"]
        if item["id"]==source.id
    )
    assert "parent" not in stored_source["relations"]
    assert "implies" not in stored_source["relations"]
    compatibility=tag_semantic_compatibility_payload(
        saved_tags.tags[source.id],
        tag_semantic_relationship_index(saved.relationships.values()),
    )
    assert compatibility["relations"]["parent"]==parent.id
    assert compatibility["relations"]["implies"]==[implied.id]
    assert set(result.relationship_ids)=={
        tag_semantic_relationship_id(SPECIFICITY,source.id),
        tag_semantic_relationship_id(ENTAILMENT,source.id),
    }
    assert json.loads(result.manifest_path.read_text(encoding="utf-8"))["status"]=="complete"


def test_semantic_service_atomically_saves_category_and_canonical_parent(tmp_path):
    tags,source,parent,_implied,default,user=_stores(tmp_path)
    source.category="other"
    source.ordering.group="action"
    source.ordering.priority=325
    source.ordering.reviewed=True
    tags.save()
    service=TagSemanticRelationshipService(
        tags,default_path=default,user_path=user,
    )

    result=service.apply(
        (TagSemanticChange(
            source.id,parent_id=parent.id,kinds=(SPECIFICITY,),
            source="test_review",reason="reviewed category and parent",
        ),),
        category_assignments=(TagCategoryAssignment(
            source.id,"lighting","scene",225,
            source="test_review",reason="reviewed category repair",
        ),),
    )

    saved_tags=TagDatabase(tags.path)
    saved_source=saved_tags.tags[source.id]
    saved_links=effective_tag_semantic_links(
        saved_source,RelationshipStore(user).relationships.values(),
    )
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert saved_source.category=="lighting"
    assert (
        saved_source.ordering.group,saved_source.ordering.priority,
        saved_source.ordering.reviewed,
    )==(
        "action",325,True,
    )
    assert saved_source.parent_id is None
    assert saved_links.parent_id==parent.id
    assert saved_source.provenance[-1]["action"]==(
        "change_category_with_semantic_relationship"
    )
    assert manifest["category_assignments"]==[{
        "tag_id":source.id,"category_id":"lighting",
    }]
    assert manifest["status"]=="complete"


def test_semantic_service_rejects_unrelated_category_assignment(tmp_path):
    tags,source,parent,implied,default,user=_stores(tmp_path)
    service=TagSemanticRelationshipService(
        tags,default_path=default,user_path=user,
    )
    before=tags.path.read_bytes()

    with pytest.raises(ValueError,match="same Tag's semantic change"):
        service.apply(
            (TagSemanticChange(
                source.id,parent_id=parent.id,kinds=(SPECIFICITY,),
            ),),
            category_assignments=(TagCategoryAssignment(
                implied.id,"lighting","scene",225,
            ),),
        )

    assert tags.path.read_bytes()==before
    assert not user.exists()


def test_schema_eight_preserves_unrepresented_legacy_semantic_fields(tmp_path):
    tags,source,parent,implied,_default,_user=_stores(tmp_path)
    source.parent_id=parent.id
    source.implies=[implied.id]
    tags.save()

    restored=TagDatabase(tags.path)
    restored.save()

    payload=json.loads(tags.path.read_text(encoding="utf-8"))
    stored=next(item for item in payload["tags"] if item["id"]==source.id)
    assert payload["schema_version"]==TagDatabase.SCHEMA_VERSION
    assert stored["relations"]["parent"]==parent.id
    assert stored["relations"]["implies"]==[implied.id]


def test_clearing_semantic_links_disables_authority_without_reviving_inline(tmp_path):
    tags,source,parent,implied,default,user=_stores(tmp_path)
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    service.apply((TagSemanticChange(
        source.id,parent_id=parent.id,implies=(implied.id,),
    ),))

    service.apply((TagSemanticChange(source.id),))

    saved_tags=TagDatabase(tags.path)
    saved=RelationshipStore(user)
    resolved=effective_tag_semantic_links(
        saved_tags.tags[source.id],saved.relationships.values(),
    )
    assert resolved.parent_id=="" and resolved.implies==()
    assert saved_tags.tags[source.id].parent_id is None
    assert saved_tags.tags[source.id].implies==[]
    assert all(item.disabled for item in saved.relationships.values())


def test_clearing_default_semantic_link_materializes_disabled_user_override(tmp_path):
    tags,source,parent,_implied,default,user=_stores(tmp_path)
    relationship=KnowledgeRelationship(
        id="default.specificity.specific.broad",
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="default",
    )
    store=RelationshipStore(default)
    store.replace((relationship,)); store.save_verified()
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)

    assert service.effective_for_tag(source.id).parent_id==parent.id
    service.apply((TagSemanticChange(
        source.id,kinds=(SPECIFICITY,),source="test_review",
    ),))

    override=RelationshipStore(user).relationships[relationship.id]
    assert override.disabled and override.layer=="user"
    assert TagDatabase(tags.path).tags[source.id].parent_id is None
    assert service.effective_for_tag(source.id).parent_id==""


def test_rejected_semantic_cycle_restores_live_in_memory_state(tmp_path):
    tags,source,parent,_implied,default,user=_stores(tmp_path)
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    service.apply((TagSemanticChange(
        source.id,parent_id=parent.id,kinds=(SPECIFICITY,),
    ),))

    with pytest.raises(ValueError,match="cycle"):
        service.apply((TagSemanticChange(
            parent.id,parent_id=source.id,kinds=(SPECIFICITY,),
        ),))

    assert tags.effective_parent_id(source.id)==parent.id
    assert tags.tags[source.id].parent_id is None
    assert tags.tags[parent.id].parent_id is None
    assert TagDatabase(tags.path).tags[parent.id].parent_id is None


@pytest.mark.parametrize("bound",[False,True])
def test_semantic_service_rolls_back_both_files_after_write_failure(monkeypatch,tmp_path,bound):
    tags,source,parent,_implied,default,user=_stores(tmp_path,bound=bound)
    source.category="other"
    tags.save()
    service=TagSemanticRelationshipService(tags,default_path=default,user_path=user)
    original_tags=tags.path.read_bytes()
    original_relationships=user.read_bytes() if user.exists() else None
    import core.tag_semantic_relationships as module
    real_atomic=module._atomic_json
    failed=False

    def fail_tag_once(path,payload):
        nonlocal failed
        if path==tags.path and not failed:
            failed=True
            raise OSError("synthetic tag projection failure")
        return real_atomic(path,payload)

    monkeypatch.setattr(module,"_atomic_json",fail_tag_once)

    with pytest.raises(OSError,match="synthetic tag projection failure"):
        service.apply(
            (TagSemanticChange(
                source.id,parent_id=parent.id,kinds=(SPECIFICITY,),
            ),),
            category_assignments=(TagCategoryAssignment(
                source.id,"lighting","scene",225,
            ),),
        )

    assert tags.path.read_bytes()==original_tags
    assert (user.read_bytes() if user.exists() else None)==original_relationships
    assert tags.tags[source.id].category=="other"
    assert tags.tags[source.id].parent_id is None


def test_semantic_service_recovers_interrupted_transaction(tmp_path):
    data_root=tmp_path/"user"
    data_root.mkdir()
    tag_path=data_root/"tags.json"
    relationship_path=data_root/"relationships.json"
    tag_path.write_bytes(b"changed tags")
    relationship_path.write_bytes(b"changed relationships")
    backup=data_root/"backups"/"relationship-tag-semantics"/"pending"
    backup.mkdir(parents=True)
    (backup/"0_relationships.json").write_bytes(b"old relationships")
    (backup/"1_tags.json").write_bytes(b"old tags")
    manifest=backup/"recovery.json"
    manifest.write_text(json.dumps({
        "schema_version":1,"status":"pending","files":[
            {"target":str(relationship_path.resolve()),"backup":"0_relationships.json","existed":True},
            {"target":str(tag_path.resolve()),"backup":"1_tags.json","existed":True},
        ],
    }),encoding="utf-8")

    restored=TagSemanticRelationshipService.recover_interrupted(data_root)

    assert restored==(manifest,)
    assert relationship_path.read_bytes()==b"old relationships"
    assert tag_path.read_bytes()==b"old tags"
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"]=="restored"


def test_disabled_canonical_source_does_not_revive_legacy_specificity(
    monkeypatch,tmp_path,
):
    import core.paths as paths
    import core.relationship_evaluator as evaluator_module

    tags,source,parent,_implied,default,user=_stores(tmp_path)
    source.parent_id=parent.id; tags.save()
    disabled=KnowledgeRelationship(
        id=tag_semantic_relationship_id(SPECIFICITY,source.id),
        kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",source.id,source.display),
            RelationshipEndpoint("tag",parent.id,parent.display),
        ),
        layer="user",disabled=True,
    )
    store=RelationshipStore(user); store.replace((disabled,)); store.save_verified()
    monkeypatch.setattr(paths,"DEFAULTS_DIR",default.parent)
    monkeypatch.setattr(paths,"RELATIONSHIPS_PATH",user)
    evaluator_module._ACTIVE_EVALUATOR_CACHE=None

    evaluator=evaluator_module.active_relationship_evaluator(tags)

    assert evaluator.broader_paths(source.id)=={}


def test_semantic_lookup_is_bounded_for_twenty_thousand_tags(tmp_path):
    default=tmp_path/"defaults"/"relationships.json"
    default.parent.mkdir(parents=True)
    default.write_text(
        json.dumps({"schema_version":1,"relationships":[]})+"\n",
        encoding="utf-8",
    )
    tags=TagDatabase(tmp_path/"user"/"tags.json")
    tags.tags={
        f"tag_{index:05d}":TagRecord(
            id=f"tag_{index:05d}",display=f"tag {index:05d}",category="test",
        )
        for index in range(20_000)
    }
    tags._rebuild_lookup()
    service=TagSemanticRelationshipService(
        tags,default_path=default,user_path=tmp_path/"user"/"relationships.json",
    )

    started=time.perf_counter()
    resolved=[service.effective_for_tag(tag_id) for tag_id in tags.tags]
    elapsed=time.perf_counter()-started

    assert len(resolved)==20_000
    assert all(not item.parent_id and not item.implies for item in resolved)
    assert elapsed<2.0

    started=time.perf_counter()
    effective=[tags.effective_semantic_ids(record) for record in tags.tags.values()]
    presentation_elapsed=time.perf_counter()-started
    assert len(effective)==20_000 and effective[-1]==("",())
    assert presentation_elapsed<2.0
