from __future__ import annotations

import json
from pathlib import Path
from contextlib import contextmanager

import pytest

import core.tag_order_workspace as tag_order_workspace_module
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
from core.category_base_relationships import category_base_relationship_id
from core.category_registry import CategoryRecord,CategoryRegistry
from core.knowledge_engine import FoundationKnowledge
from core.knowledge_relationships import (
    CATEGORY_BASE,MODIFIER_VALUE,SPECIFICITY,KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.paths import DEFAULTS_DIR
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase
from core.tag_template_discovery import TagTemplateCandidate,TagTemplateMatch
from core.tag_template_builder import (
    TagTemplateAnchor,TagTemplateBuildItem,TagTemplateBuildReport,
    TagTemplateBuilderService,TagTemplateDraft,TagTemplateSlot,TagTemplateToken,
)
from core.tag_template_expansion import (
    TAG_TEMPLATE_EXACT_EXISTING,TAG_TEMPLATE_MISSING,
    TagTemplateExpansionItem,TagTemplateExpansionReport,
)
from core.tag_template_organization import (
    TagTemplateOrganizationPlanningService,TagTemplateOrganizationStaleError,
)
from core.tag_template_organization_apply import (
    TAG_TEMPLATE_ORGANIZATION_APPLY_KIND,
    TagTemplateOrganizationApplyService,derived_tag_template_tag_id,
)
from core.tag_template_store import TagTemplateStoreService


def _write(path,payload):
    path.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")


def _fixture(tmp_path, *, bound=False):
    categories_path=tmp_path/"categories.json"
    relationships_path=tmp_path/"relationships.json"
    default_relationships=tmp_path/"default-relationships.json"
    base=KnowledgeRelationship(
        id=category_base_relationship_id("panties_category"),kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","panties_category","Panties"),
            RelationshipEndpoint("tag","panties","panties"),
        ),scope="organization",source="test",layer="default",
        details=(("policy","own"),("member_scope","direct")),
    )
    _write(default_relationships,{
        "schema_version":1,"relationships":[base.to_dict()],
    })
    _write(relationships_path,{"schema_version":1,"future_store":{"keep":True},"relationships":[]})
    categories=CategoryRegistry(DEFAULTS_DIR/"categories.json",categories_path)
    categories.categories["panties_category"]=CategoryRecord(
        "panties_category","Panties",parent_id="clothing",source="user",
    )
    categories.categories["misc"]=CategoryRecord("misc","Misc",source="user")
    categories.save_user()
    categories.configure_category_base_authority((base,))
    admission=RulePairAdmission(tmp_path) if bound else None
    tags=TagDatabase(tmp_path/"tags.json",rule_pair_admission=admission); tags.apply_category_ordering(categories)
    tags.add_known_tag("panties",category="panties_category")
    tags.add_known_tag("blue",category="modifier_color")
    tags.add_known_tag("red",category="modifier_color")
    tags.add_known_tag("red panties",category="misc")
    tags.save()
    match=TagTemplateMatch(
        tag_id="red_panties",tag="red panties",matched_name="red panties",
        name_basis="Exact canonical name",value_id="red",value="red",
        category_id="misc",category="Misc",base_resolution="Reviewed Base Tag",
        modifier_resolution="Reviewed Color value",
    )
    candidate=TagTemplateCandidate(
        id="tag_template_candidate.panties_color",template="{color} panties",
        anchor_ids=("panties",),anchor="panties",anchor_forms=("panties",),
        anchor_basis="Exact canonical anchor",modifier_family_id="modifier_color",
        modifier_family="Color",placeholder="color",token_position="prefix",
        policy_source="Reviewed Allowed Details",policy_fingerprint="policy-1",
        matches=(match,),
    )
    expansion=TagTemplateExpansionReport(candidate,(
        TagTemplateExpansionItem(
            id="tag_template_expansion.blue",value_id="blue",value="blue",
            generated_tag="blue panties",normalized_tag="blue panties",
            outcome=TAG_TEMPLATE_MISSING,identity_basis="No active exact identity",
        ),
        TagTemplateExpansionItem(
            id="tag_template_expansion.red",value_id="red",value="red",
            generated_tag="red panties",normalized_tag="red panties",
            outcome=TAG_TEMPLATE_EXACT_EXISTING,identity_basis="One exact canonical owner",
            existing_tag_ids=("red_panties",),existing_tags=("red panties",),
            current_categories=("Misc",),
        ),
    ),2,0)
    record=TagTemplateStoreService.from_report(
        expansion,selected_result_ids=tuple(item.id for item in expansion.items),
        reviewed_at="2026-08-26T12:00:00+00:00",
    )
    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(record,expansion)
    service=TagTemplateOrganizationApplyService(
        tags_path=tags.path,category_default_path=categories.default_path,
        category_user_path=categories.user_path,
        modifier_path=DEFAULTS_DIR/"modifiers.json",concept_path=DEFAULTS_DIR/"concepts.json",
        default_relationship_path=default_relationships,
        user_relationship_path=relationships_path,
        journal_path=tmp_path/"operation_journal.jsonl",
        rule_pair_admission=admission,
    )
    foundation=FoundationKnowledge(DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json")
    return service,tags,categories,foundation,record,expansion,plan


@pytest.mark.parametrize("action",["apply","undo","recover"])
def test_bound_template_operation_refuses_pending_before_history_or_authority_work(tmp_path,monkeypatch,action):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path,bound=True)
    paths=(tags.path,categories.user_path,service.user_relationship_path,service.journal.path)
    before={p:p.read_bytes() if p.exists() else None for p in paths}
    pending=service.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"unknown recovery evidence")
    for name in ("_apply_admitted","_undo_last_admitted","_recover_interrupted_admitted"):
        monkeypatch.setattr(service,name,lambda *_a,**_k:pytest.fail("Admitted work began"))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="apply":service.apply(record,expansion,plan,tags=tags)
        elif action=="undo":service.undo_last()
        else:service.recover_interrupted()
    assert {p:p.read_bytes() if p.exists() else None for p in paths}==before


def test_template_operation_refuses_wrong_native_binding_before_reads(tmp_path,monkeypatch):
    service,tags,_,_,record,expansion,plan=_fixture(tmp_path,bound=True)
    tags.rule_pair_admission=RulePairAdmission(tmp_path/"other")
    monkeypatch.setattr(service,"_mutable_snapshot",lambda:pytest.fail("Read before exact binding check"))
    with pytest.raises(ValueError,match="exact Knowledge pair"):
        service.apply(record,expansion,plan,tags=tags)
    from core.tag_template_policy import TagTemplateGenerationService
    facade=TagTemplateGenerationService(service,tmp_path/"parent_journal.jsonl")
    with pytest.raises(ValueError,match="exact Knowledge pair"):
        facade.run(record,expansion,plan,tags=tags)
    assert not facade.journal.path.exists()
    with pytest.raises(ValueError,match="exact Knowledge participant"):
        TagTemplateOrganizationApplyService(
            tags_path=tmp_path/"different.json",category_default_path=service.category_default_path,
            category_user_path=service.category_user_path,modifier_path=service.modifier_path,
            concept_path=service.concept_path,default_relationship_path=service.default_relationship_path,
            user_relationship_path=service.user_relationship_path,journal_path=service.journal.path,
            rule_pair_admission=service.rule_pair_admission)


def test_bound_template_save_rollback_undo_and_history_retain_lease(tmp_path,monkeypatch):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path,bound=True)
    depth=0; observed=[]
    original_admit=RulePairAdmission.admit
    @contextmanager
    def tracked(admission):
        nonlocal depth
        with original_admit(admission):
            depth+=1
            try:yield
            finally:depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_save=TagDatabase.save
    fail=True
    def checked_save(database):
        assert depth>0 and database.rule_pair_admission==service.rule_pair_admission
        observed.append("save")
        if fail:raise OSError("synthetic held-save failure")
        return original_save(database)
    monkeypatch.setattr(TagDatabase,"save",checked_save)
    original_finish=service.journal.finish
    def checked_finish(*args,**kwargs):
        assert depth>0
        observed.append("terminal history")
        return original_finish(*args,**kwargs)
    monkeypatch.setattr(service.journal,"finish",checked_finish)
    original_write=service._write_bytes
    def checked_restore(*args,**kwargs):
        assert depth>0
        observed.append("restore")
        return original_write(*args,**kwargs)
    monkeypatch.setattr(service,"_write_bytes",checked_restore)
    before={p:p.read_bytes() for p in (tags.path,categories.user_path,service.user_relationship_path)}
    with pytest.raises(OSError,match="synthetic"):
        service.apply(record,expansion,plan,tags=tags,categories=categories,foundation=foundation)
    assert depth==0 and {p:p.read_bytes() for p in before}==before
    fail=False
    service.apply(record,expansion,plan,tags=tags,categories=categories,foundation=foundation)
    service.undo_last()
    assert depth==0 and {p:p.read_bytes() for p in before}==before
    assert "terminal history" in observed and "restore" in observed


def test_apply_creates_moves_and_links_one_atomic_reviewed_scope(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)

    result=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )

    generated_id=derived_tag_template_tag_id("tag_template_expansion.blue")
    assert result.changed and result.created_tag_ids==(generated_id,)
    assert result.moved_tag_ids==("red_panties",) and result.category_created
    saved_tags=TagDatabase(tags.path)
    assert saved_tags.tags[generated_id].category==result.category_id
    assert saved_tags.tags["red_panties"].category==result.category_id
    provenance=saved_tags.tags[generated_id].extras["tag_template_creation"]
    assert provenance["template_id"]==record.id
    assert provenance["template_version"]==record.version
    assert provenance["value_ids"]==["blue"]
    assert provenance["operation_id"]==result.operation_id
    assert saved_tags.tags[generated_id].parent_id is None
    assert saved_tags.tags[generated_id].attributes==[]
    saved_categories=CategoryRegistry(categories.default_path,categories.user_path)
    assert saved_categories.get(result.category_id).parent_id=="panties_category"
    assert saved_categories.get(result.category_id).extras["tag_template_destination"]["modifier_family_ids"]==["modifier_color"]
    relationships=RelationshipStore(service.user_relationship_path)
    kinds=[item.kind for item in relationships.relationships.values()]
    assert kinds.count(SPECIFICITY)==2 and kinds.count(MODIFIER_VALUE)==2
    assert relationships.extras["future_store"]=={"keep":True}
    operation=service.undoable_operation()
    assert operation is not None and operation.id==result.operation_id
    assert len(operation.changes)==3
    assert result.backup_directory.joinpath("recovery.json").is_file()


def test_apply_multi_modifier_result_uses_one_dimension_set_destination_and_all_typed_links(tmp_path):
    service,tags,categories,foundation,_record,_expansion,_plan=_fixture(tmp_path)
    tags.add_known_tag("striped",category="modifier_pattern"); tags.save()
    draft=TagTemplateDraft(
        (TagTemplateAnchor("panties","panties"),),(
            TagTemplateSlot("color","modifier_color","Color","color",("blue",)),
            TagTemplateSlot("pattern","modifier_pattern","Pattern","pattern",("striped",)),
        ),(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("modifier_slot","pattern"),
            TagTemplateToken("anchor","panties"),
        ),
    )
    item=TagTemplateBuildItem(
        "tag_template_result.multi","color pattern".split(),(
            ("color","modifier_color","blue","blue"),
            ("pattern","modifier_pattern","striped","striped"),
        ),"blue striped panties","blue striped panties",TAG_TEMPLATE_MISSING,
        "No active exact identity",
    )
    expansion=TagTemplateBuildReport(draft,(item,),1,0,"multi-policy")
    record=TagTemplateBuilderService.record_from_report(
        expansion,selected_result_ids=(item.id,),
        reviewed_at="2026-08-28T12:00:00+00:00",
    )
    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(
        record,expansion,
    )

    result=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )

    assert plan.destination.modifier_family_ids==(
        "modifier_color","modifier_pattern",
    )
    saved_categories=CategoryRegistry(categories.default_path,categories.user_path)
    destination=saved_categories.get(result.category_id)
    assert destination.extras["tag_template_destination"]["modifier_family_ids"]==[
        "modifier_color","modifier_pattern",
    ]
    generated=TagDatabase(tags.path).tags[derived_tag_template_tag_id(item.id)]
    provenance=generated.extras["tag_template_creation"]
    assert provenance["modifier_family_ids"]==[
        "modifier_color","modifier_pattern",
    ]
    assert provenance["value_ids"]==["blue","striped"]
    relationships=RelationshipStore(service.user_relationship_path)
    assert sum(item.kind==MODIFIER_VALUE for item in relationships.relationships.values())==2


def test_exact_category_base_proposal_can_be_reviewed_and_applied_in_same_transaction(tmp_path):
    service,tags,categories,foundation,_record,_expansion,_plan=_fixture(tmp_path)
    _write(service.default_relationship_path,{"schema_version":1,"relationships":[]})
    categories.configure_category_base_authority(())
    categories.categories["synthetic_base"]=CategoryRecord(
        "synthetic_base","synthetic base",source="user",
    )
    categories.save_user()
    tags.add_known_tag("synthetic base",category="synthetic_base"); tags.save()
    draft=TagTemplateDraft(
        (TagTemplateAnchor("synthetic_base","synthetic base"),),(
            TagTemplateSlot("color","modifier_color","Color","color",("blue",)),
        ),(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("anchor","synthetic_base"),
        ),destination_policy={"approved_category_base":{
            "category_id":"synthetic_base","target_id":"synthetic_base",
            "match_basis":"stable_id",
        }},
    )
    item=TagTemplateBuildItem(
        "tag_template_result.base","color".split(),(
            ("color","modifier_color","blue","blue"),
        ),"blue synthetic base","blue synthetic base",TAG_TEMPLATE_MISSING,
        "No active exact identity",
    )
    expansion=TagTemplateBuildReport(draft,(item,),1,0,"base-policy")
    record=TagTemplateBuilderService.record_from_report(
        expansion,selected_result_ids=(item.id,),
    )
    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(record,expansion)
    assert plan.destination.reviewed_base_approval and plan.destination.ready

    service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )

    relationships=RelationshipStore(service.user_relationship_path)
    assert any(
        item.kind==CATEGORY_BASE and item.endpoints[1].id=="synthetic_base"
        for item in relationships.relationships.values()
    )


def test_apply_batches_relationship_index_and_semantic_staging(tmp_path,monkeypatch):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    calls={"modifier":0,"semantic":0}
    original_modifier=tag_order_workspace_module.modifier_composition_resolutions
    original_semantic=tag_order_workspace_module.stage_tag_semantic_changes

    def count_modifier(*args,**kwargs):
        calls["modifier"]+=1
        return original_modifier(*args,**kwargs)

    def count_semantic(*args,**kwargs):
        calls["semantic"]+=1
        return original_semantic(*args,**kwargs)

    monkeypatch.setattr(
        tag_order_workspace_module,"modifier_composition_resolutions",count_modifier,
    )
    monkeypatch.setattr(
        tag_order_workspace_module,"stage_tag_semantic_changes",count_semantic,
    )

    service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )

    assert calls=={"modifier":1,"semantic":1}


def test_apply_reloads_stores_and_refuses_a_post_preview_edit(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    changed=TagDatabase(tags.path)
    changed.tags["red_panties"].category="panties_category"
    changed.save()
    changed_bytes=tags.path.read_bytes()

    with pytest.raises(TagTemplateOrganizationStaleError,match="plan changed"):
        service.apply(
            record,expansion,plan,tags=tags,categories=categories,
            foundation=foundation,
        )

    assert tags.path.read_bytes()==changed_bytes
    assert service.journal.latest(kind=TAG_TEMPLATE_ORGANIZATION_APPLY_KIND) is None


def test_apply_is_idempotent_after_materialization(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    first=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )
    current_tags=TagDatabase(tags.path)
    current_categories=CategoryRegistry(categories.default_path,categories.user_path)
    current_categories.configure_category_base_authority(
        RelationshipStore(service.default_relationship_path).relationships.values(),
    )
    current_plan=TagTemplateOrganizationPlanningService(
        current_tags,current_categories,
    ).preview(record,expansion)

    second=service.apply(
        record,expansion,current_plan,tags=current_tags,categories=current_categories,
        foundation=foundation,
    )

    assert first.changed and not second.changed
    saved=TagDatabase(tags.path)
    assert len([item for item in saved.tags.values() if item.display=="blue panties"])==1
    assert service.undoable_operation().id==first.operation_id


def test_apply_move_only_scope_journals_but_does_not_rewrite_relationships(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    first=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )
    current_tags=TagDatabase(tags.path)
    current_tags.tags["red_panties"].category="misc"
    current_tags.tags["red_panties"].provenance=[
        item for item in current_tags.tags["red_panties"].provenance
        if item.get("source")!="reviewed_tag_template"
    ]
    current_tags.save()
    current_categories=CategoryRegistry(categories.default_path,categories.user_path)
    current_categories.configure_category_base_authority(
        RelationshipStore(service.default_relationship_path).relationships.values(),
    )
    current_plan=TagTemplateOrganizationPlanningService(
        current_tags,current_categories,
    ).preview(record,expansion)
    relationships_before=service.user_relationship_path.read_bytes()

    second=service.apply(
        record,expansion,current_plan,tags=current_tags,
        categories=current_categories,foundation=foundation,
    )

    assert second.changed and second.operation_id!=first.operation_id
    assert second.created_tag_ids==() and second.moved_tag_ids==("red_panties",)
    assert service.user_relationship_path.read_bytes()==relationships_before
    assert len(service.undoable_operation().changes)==3
    service.undo_last()
    assert TagDatabase(tags.path).tags["red_panties"].category=="misc"
    assert service.user_relationship_path.read_bytes()==relationships_before


def test_apply_failure_restores_exact_three_store_bytes(tmp_path,monkeypatch):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    before={path:(path.read_bytes() if path.exists() else None) for path in paths}
    original_save=TagDatabase.save

    def fail_template_save(self):
        if self.path.resolve()==tags.path.resolve():raise OSError("synthetic tag write failure")
        return original_save(self)

    monkeypatch.setattr(TagDatabase,"save",fail_template_save)
    with pytest.raises(OSError,match="synthetic"):
        service.apply(
            record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
        )
    assert {path:(path.read_bytes() if path.exists() else None) for path in paths}==before
    assert service.undoable_operation() is None
    operation=service.journal.latest(kind=TAG_TEMPLATE_ORGANIZATION_APPLY_KIND)
    assert operation is not None and operation.status=="failed"


def test_cancellation_after_journaling_stops_before_the_atomic_save(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    before={path:(path.read_bytes() if path.exists() else None) for path in paths}

    def cancelled():
        operation=service.journal.latest(
            kind=TAG_TEMPLATE_ORGANIZATION_APPLY_KIND,statuses=("applying",),
        )
        return bool(operation is not None and len(operation.changes)==3)

    with pytest.raises(InterruptedError):
        service.apply(
            record,expansion,plan,tags=tags,categories=categories,
            foundation=foundation,cancelled=cancelled,
        )

    assert {path:(path.read_bytes() if path.exists() else None) for path in paths}==before
    operation=service.journal.latest(kind=TAG_TEMPLATE_ORGANIZATION_APPLY_KIND)
    assert operation is not None and operation.status=="cancelled"


def test_undo_restores_exact_bytes_and_refuses_newer_changes(tmp_path):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    before={path:(path.read_bytes() if path.exists() else None) for path in paths}
    result=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )
    after={path:path.read_bytes() for path in paths}
    service.undo_last()
    assert {path:(path.read_bytes() if path.exists() else None) for path in paths}==before
    assert next(item for item in service.journal.operations() if item.id==result.operation_id).status=="undone"

    # A fresh operation remains protected from an unrelated later edit.
    tags=TagDatabase(tags.path); categories=CategoryRegistry(categories.default_path,categories.user_path)
    categories.configure_category_base_authority(
        RelationshipStore(service.default_relationship_path).relationships.values(),
    )
    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(record,expansion)
    service.apply(record,expansion,plan,tags=tags,categories=categories,foundation=foundation)
    current_relationships=service.user_relationship_path.read_bytes()
    payload=json.loads(tags.path.read_text(encoding="utf-8")); payload["future_edit"]={"keep":True}
    _write(tags.path,payload); changed=tags.path.read_bytes()
    with pytest.raises(RuntimeError,match="changed after"):
        service.undo_last()
    assert tags.path.read_bytes()==changed
    assert service.user_relationship_path.read_bytes()==current_relationships


@pytest.mark.parametrize("bound",[False,True])
def test_interrupted_partial_operation_restores_before_snapshots(tmp_path,bound):
    service,tags,categories,_foundation,_record,_expansion,_plan=_fixture(tmp_path,bound=bound)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    operation_id=service.journal.begin(
        TAG_TEMPLATE_ORGANIZATION_APPLY_KIND,expected=3,
    )
    values=[]
    for path in paths:
        before,exists=service._disk_payload(path)
        after={**before,"synthetic_after":path.name}
        service.journal.append_change(
            operation_id,item=str(path.resolve()),before=before,after=after,
            metadata={"existed_before":exists,"exists_after":True},
        )
        values.append((path,before,exists,after))
    service._write_payload(values[0][0],values[0][3])

    if bound:
        with service.rule_pair_admission.admit():
            assert service.recover_interrupted()==(operation_id,)
    else:
        assert service.recover_interrupted()==(operation_id,)
    for path,before,exists,_after in values:
        current,current_exists=service._disk_payload(path)
        assert current_exists==exists and current==before
    operation=next(item for item in service.journal.operations() if item.id==operation_id)
    assert operation.status=="failed"


@pytest.mark.parametrize("bound",[False,True])
def test_partial_recovery_failure_does_not_flip_an_already_original_store(
    tmp_path,monkeypatch,bound,
):
    service,tags,categories,_foundation,_record,_expansion,_plan=_fixture(tmp_path,bound=bound)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    operation_id=service.journal.begin(
        TAG_TEMPLATE_ORGANIZATION_APPLY_KIND,expected=3,
    )
    values=[]
    for path in paths:
        before,exists=service._disk_payload(path)
        after={**before,"synthetic_after":path.name}
        service.journal.append_change(
            operation_id,item=str(path.resolve()),before=before,after=after,
            metadata={"existed_before":exists,"exists_after":True},
        )
        values.append((path,before,exists,after))
    service._write_payload(values[1][0],values[1][3])
    first_before=paths[0].read_bytes()
    original_write=service._write_payload

    def fail_changed_store(path,payload):
        if path.resolve()==paths[1].resolve():
            raise OSError("synthetic recovery write failure")
        return original_write(path,payload)

    monkeypatch.setattr(service,"_write_payload",fail_changed_store)
    with pytest.raises(OSError,match="synthetic recovery"):
        service.recover_interrupted()

    assert paths[0].read_bytes()==first_before
    assert service._disk_payload(paths[1])==(values[1][3],True)


@pytest.mark.parametrize("bound",[False,True])
def test_restart_finishes_an_interrupted_undo_from_exact_backups(tmp_path,bound):
    service,tags,categories,foundation,record,expansion,plan=_fixture(tmp_path,bound=bound)
    paths=(tags.path,categories.user_path,service.user_relationship_path)
    before_bytes={path:(path.read_bytes() if path.exists() else None) for path in paths}
    result=service.apply(
        record,expansion,plan,tags=tags,categories=categories,foundation=foundation,
    )
    original=service.undoable_operation()
    assert original is not None and original.id==result.operation_id
    changes=service._operation_changes(original)
    undo_id=service.journal.begin(
        "tag_template_organization_undo",expected=3,
        metadata={"restores":original.id},
    )
    for path,before,before_exists,after,after_exists in changes:
        service.journal.append_change(
            undo_id,item=str(path),before=after,after=before,
            metadata={
                "existed_before":after_exists,"exists_after":before_exists,
            },
        )
    _backup,backup_entries=service._backup_entries(original)
    first_path=changes[0][0]
    first_raw,first_exists=backup_entries[first_path]
    service._write_bytes(first_path,first_raw if first_exists else None)

    assert service.recover_interrupted()==(undo_id,)
    assert {
        path:(path.read_bytes() if path.exists() else None) for path in paths
    }==before_bytes
    operations={item.id:item for item in service.journal.operations()}
    assert operations[undo_id].status=="complete"
    assert operations[original.id].status=="undone"


def test_restart_recognizes_fully_saved_operation_and_keeps_exact_undo(tmp_path):
    service,tags,categories,_foundation,_record,_expansion,_plan=_fixture(tmp_path)
    paths=(categories.user_path,tags.path,service.user_relationship_path)
    operation_id=service.journal.begin(
        TAG_TEMPLATE_ORGANIZATION_APPLY_KIND,expected=3,
        metadata={
            "template_id":"tag_template.synthetic","template_version":1,
            "plan_fingerprint":"plan","category_id":"synthetic",
        },
    )
    backup=tags.path.parent/"backups"/"category-workspace"/operation_id
    backup.mkdir(parents=True)
    entries=[]; before_bytes={}
    for index,path in enumerate(paths):
        before,exists=service._disk_payload(path)
        before_bytes[path]=path.read_bytes() if exists else None
        after={**before,"synthetic_complete":path.name}
        backup_name=f"{index}_{path.name}"
        if exists:(backup/backup_name).write_bytes(before_bytes[path])
        entries.append({
            "target":str(path.resolve()),"backup":backup_name,"existed":exists,
        })
        service.journal.append_change(
            operation_id,item=str(path.resolve()),before=before,after=after,
            metadata={"existed_before":exists,"exists_after":True},
        )
        service._write_payload(path,after)
    _write(backup/"recovery.json",{"status":"complete","files":entries})

    assert service.recover_interrupted()==(operation_id,)
    operation=service.undoable_operation()
    assert operation is not None and operation.id==operation_id
    assert Path(operation.result["backup_directory"])==backup
    service.undo_last()
    assert {
        path:(path.read_bytes() if path.exists() else None) for path in paths
    }==before_bytes
