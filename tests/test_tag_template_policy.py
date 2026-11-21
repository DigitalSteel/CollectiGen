import json
from contextlib import contextmanager
from dataclasses import replace
from types import SimpleNamespace

import pytest

from core.automation_repository import AutomationRuleRepository
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
from core.tag_template_builder import (
    TagTemplateAnchor,TagTemplateBuildItem,TagTemplateBuildReport,
    TagTemplateBuilderService,TagTemplateDraft,TagTemplateSlot,TagTemplateToken,
)
from core.tag_template_expansion import TAG_TEMPLATE_MISSING
from core.tag_template_organization_apply import TagTemplateOrganizationApplyResult
from core.tag_template_policy import (
    TAG_TEMPLATE_GENERATION_KIND,TagTemplateGenerationService,
    TagTemplatePolicyService,tag_template_policy_scope_fingerprint,
)
from core.tag_template_store import (
    TagTemplateStoreService,tag_template_selection_fingerprint,
)


def _record():
    draft=TagTemplateDraft(
        (TagTemplateAnchor("shirt","shirt"),),(
            TagTemplateSlot("color","modifier_color","Color","color",("blue",)),
        ),(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("anchor","shirt"),
        ),
    )
    item=TagTemplateBuildItem(
        "tag_template_result.blue",("color",),(
            ("color","modifier_color","blue","blue"),
        ),"blue shirt","blue shirt",TAG_TEMPLATE_MISSING,
        "No active exact identity",
    )
    report=TagTemplateBuildReport(draft,(item,),1,0,"policy")
    return TagTemplateBuilderService.record_from_report(
        report,selected_result_ids=(item.id,),
    ),report


def _repository(tmp_path,record):
    empty={
        "variables":{},"merge_rules":[],"wildcard_rules":[],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }
    default=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    default.write_text(json.dumps(empty),encoding="utf-8")
    user.write_text(json.dumps({**empty,"tag_templates":[record.to_dict()]}),encoding="utf-8")
    return AutomationRuleRepository(default,user)


def _plan(record,*,held=0):
    return SimpleNamespace(
        template_id=record.id,template_version=record.version,
        action_counts={"create_tag":1,"move_existing":0,"reuse_in_place":0,"hold":held},
        plan_fingerprint="organization-plan",held_count=held,items=(object(),),
    )


def test_generation_and_fact_expansion_require_one_separate_exact_policy_review(tmp_path):
    record,_report=_record(); repository=_repository(tmp_path,record)
    record=TagTemplateStoreService(repository).records_with_origin()[0][1]
    service=TagTemplatePolicyService(repository)
    preview=service.preview(
        record,_plan(record),generation_enabled=True,fact_expansion_enabled=True,
    )

    saved=service.approve(record,preview).record

    assert saved.version==record.version+1
    assert saved.generation_enabled and saved.fact_expansion_enabled
    assert saved.policy_review["template_version"]==saved.version
    assert saved.policy_review["scope_fingerprint"]==tag_template_policy_scope_fingerprint(saved)
    assert saved.policy_review["generation"]["max_per_run"]==saved.max_per_run
    assert saved.policy_review["fact_expansion"]["review_by_default"] is True


def test_policy_review_can_refresh_materialized_expansion_without_losing_stale_guard(tmp_path):
    record,_report=_record(); repository=_repository(tmp_path,record)
    stored=TagTemplateStoreService(repository).records_with_origin()[0][1]
    refreshed=replace(
        stored,expansion_fingerprint="materialized-expansion",
        selection_fingerprint=tag_template_selection_fingerprint(
            "materialized-expansion",stored.selected_result_ids,
        ),
    )
    preview=TagTemplatePolicyService.preview(
        refreshed,_plan(refreshed),generation_enabled=True,
        fact_expansion_enabled=False,
    )

    saved=TagTemplatePolicyService(repository).approve(
        refreshed,preview,
        expected_current_fingerprint=stored.semantic_fingerprint,
    ).record

    assert saved.expansion_fingerprint=="materialized-expansion"
    assert saved.selection_fingerprint==refreshed.selection_fingerprint
    assert saved.generation_enabled


def test_generation_policy_fails_closed_for_held_or_stale_scope(tmp_path):
    record,_report=_record(); repository=_repository(tmp_path,record)
    record=TagTemplateStoreService(repository).records_with_origin()[0][1]
    service=TagTemplatePolicyService(repository)
    held=service.preview(
        record,_plan(record,held=1),generation_enabled=True,
        fact_expansion_enabled=False,
    )
    with pytest.raises(ValueError,match="all-ready"):
        service.approve(record,held)

    stale=service.preview(
        record,_plan(record),generation_enabled=True,
        fact_expansion_enabled=False,
    )
    with pytest.raises(RuntimeError,match="scope changed"):
        service.approve(record,replace(stale,scope_fingerprint="stale"))


def test_enabled_policy_record_rejects_corrupt_review_fingerprint(tmp_path):
    record,_report=_record(); repository=_repository(tmp_path,record)
    record=TagTemplateStoreService(repository).records_with_origin()[0][1]
    service=TagTemplatePolicyService(repository)
    saved=service.approve(record,service.preview(
        record,_plan(record),generation_enabled=False,
        fact_expansion_enabled=True,
    )).record
    corrupt=dict(saved.policy_review); corrupt["fingerprint"]="corrupt"

    with pytest.raises(ValueError,match="separate review"):
        replace(saved,policy_review=corrupt).validate()


class _Organization:
    def __init__(self,result):
        self.result=result; self.applied=0; self.undone=0

    def apply(self,*_args,**_kwargs):
        self.applied+=1; return self.result

    @staticmethod
    def recover_interrupted():
        return ()

    def undoable_operation(self):
        return SimpleNamespace(id=self.result.operation_id)

    def undo_last(self):
        self.undone+=1; return self.result.operation_id


@pytest.mark.parametrize("bound",[False,True])
def test_reviewed_generation_records_counts_and_links_exact_undo(tmp_path,monkeypatch,bound):
    record,_report=_record(); repository=_repository(tmp_path,record)
    record=TagTemplateStoreService(repository).records_with_origin()[0][1]
    policy=TagTemplatePolicyService(repository)
    record=policy.approve(record,policy.preview(
        record,_plan(record),generation_enabled=True,fact_expansion_enabled=False,
    )).record
    current_plan=_plan(record)
    result=TagTemplateOrganizationApplyResult(
        "organization-op",record.id,record.version,current_plan.plan_fingerprint,
        ("created",),(),(),("relationship",),"category",True,None,True,
    )
    organization=_Organization(result)
    depth=0
    if bound:
        organization.rule_pair_admission=RulePairAdmission(tmp_path)
        original_admit=RulePairAdmission.admit
        @contextmanager
        def tracked(admission):
            nonlocal depth
            with original_admit(admission):
                depth+=1
                try:yield
                finally:depth-=1
        monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    generation=TagTemplateGenerationService(
        organization,tmp_path/"operation_journal.jsonl",
    )
    original_finish=generation.journal.finish
    def checked_finish(*args,**kwargs):
        if bound:assert depth>0
        return original_finish(*args,**kwargs)
    monkeypatch.setattr(generation.journal,"finish",checked_finish)

    applied=generation.run(record,object(),current_plan)

    assert applied is result and organization.applied==1
    history=generation.journal.latest(
        kind=TAG_TEMPLATE_GENERATION_KIND,statuses=("complete",),
    )
    assert history.result=={
        "organization_operation_id":"organization-op",
        "created":1,"moved":0,"reused":0,"changed":True,
    }
    assert generation.undo_last()==history.id
    assert organization.undone==1
    assert depth==0


@pytest.mark.parametrize("action",["run","undo","recover"])
def test_bound_generation_refuses_pending_before_parent_history(tmp_path,monkeypatch,action):
    organization=_Organization(None)
    organization.rule_pair_admission=RulePairAdmission(tmp_path)
    generation=TagTemplateGenerationService(organization,tmp_path/"journal.jsonl")
    pending=organization.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    for name in ("_run_admitted","_undo_last_admitted","_recover_interrupted_admitted"):
        monkeypatch.setattr(generation,name,lambda *_a,**_k:pytest.fail("Parent work began"))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="run":generation.run(None,None,None)
        elif action=="undo":generation.undo_last()
        else:generation.recover_interrupted()
    assert not generation.journal.path.exists()


def test_generation_recovery_closes_orphaned_history_without_repeating_writes(tmp_path):
    record,_report=_record(); result=TagTemplateOrganizationApplyResult(
        "child",record.id,record.version,"plan",(),(),(),(),"",False,None,False,
    )
    organization=_Organization(result)
    service=TagTemplateGenerationService(
        organization,tmp_path/"operation_journal.jsonl",
    )
    operation_id=service.journal.begin(
        TAG_TEMPLATE_GENERATION_KIND,expected=1,
        metadata={"template_id":record.id,"template_version":record.version},
    )

    assert service.recover_interrupted()==(operation_id,)
    assert service.journal.latest(kind=TAG_TEMPLATE_GENERATION_KIND).status=="failed"
    assert organization.applied==0
