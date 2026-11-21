import json
from dataclasses import replace
from types import SimpleNamespace

from core.automation_repository import AutomationRuleRepository
from core.knowledge_relationships import (
    KnowledgeRelationship,RelationshipEndpoint,SPECIFICITY,
)
from core.tag_template_builder import (
    TagTemplateAnchor,TagTemplateBuildItem,TagTemplateBuildReport,
    TagTemplateBuilderService,TagTemplateDraft,TagTemplateSlot,TagTemplateToken,
)
from core.tag_template_expansion import TAG_TEMPLATE_MISSING
from core.tag_template_projection import (
    TagTemplateAssociationSuggestion,TagTemplateProjectionFact,
    TagTemplateProjectionService,
)
from core.tag_template_store import TagTemplateStoreService


def _tag(stable_id,label,*,base_id="",template_id=""):
    provenance=({"source":"reviewed_tag_template","template_id":template_id},) if template_id else ()
    return SimpleNamespace(
        id=stable_id,display=label,base_id=base_id,provenance=provenance,
    )


class _Tags:
    def __init__(self,records):self.tags={item.id:item for item in records}

    @staticmethod
    def effective_base_tag(record,_categories):
        return record.base_id,"test","reviewed"


def _resolution(value,relationship):
    return SimpleNamespace(
        is_set=True,value_id=value,relationship_id=relationship,
    )


def _fixture(*,include_combined=True):
    draft=TagTemplateDraft(
        (TagTemplateAnchor("panties","panties"),),(
            TagTemplateSlot("color","modifier_color","Color","color",("blue","red")),
            TagTemplateSlot("pattern","modifier_pattern","Pattern","pattern",("striped",)),
        ),(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("modifier_slot","pattern"),
            TagTemplateToken("anchor","panties"),
        ),
    )
    item=TagTemplateBuildItem(
        "tag_template_result.combo",("color","pattern"),(
            ("color","modifier_color","blue","blue"),
            ("pattern","modifier_pattern","striped","striped"),
        ),"blue striped panties","blue striped panties",TAG_TEMPLATE_MISSING,
        "No active exact identity",
    )
    report=TagTemplateBuildReport(draft,(item,),1,0,"policy")
    record=TagTemplateBuilderService.record_from_report(
        report,selected_result_ids=(item.id,),
    )
    rule={"enabled":True,"schema_version":1,"template_id":record.id}
    record=replace(record,projection_rule=rule)
    records=[
        _tag("panties","panties"),
        _tag("blue_panties","blue panties",base_id="panties",template_id=record.id),
        _tag("red_panties","red panties",base_id="panties",template_id=record.id),
        _tag("striped_panties","striped panties",base_id="panties",template_id=record.id),
    ]
    if include_combined:
        records.append(_tag(
            "blue_striped_panties","blue striped panties",
            base_id="panties",template_id=record.id,
        ))
    compositions={
        "blue_panties":{"modifier_color":_resolution("blue","mod.blue")},
        "red_panties":{"modifier_color":_resolution("red","mod.red")},
        "striped_panties":{"modifier_pattern":_resolution("striped","mod.striped")},
        "blue_striped_panties":{
            "modifier_color":_resolution("blue","mod.combo.blue"),
            "modifier_pattern":_resolution("striped","mod.combo.striped"),
        },
    }
    specificity=KnowledgeRelationship(
        "specificity.combo",SPECIFICITY,(
            RelationshipEndpoint("tag","blue_striped_panties"),
            RelationshipEndpoint("tag","panties"),
        ),directed=True,reviewed=True,
    )
    return TagTemplateProjectionService(
        _Tags(records),SimpleNamespace(),(record,),
        compositions=compositions,relationships=(specificity,),
    ),record


def _fact(tag_id,owner="garment-1",*,kind="object",protected=False):
    return TagTemplateProjectionFact(
        tag_id,tag_id.replace("_"," "),kind,owner,"test",protected,
    )


def test_projection_selects_exact_maximal_compatible_target_without_mutating_facts():
    service,_record=_fixture()
    facts=(_fact("panties"),_fact("blue_panties"),_fact("striped_panties"))
    snapshot=tuple(facts)

    report=service.preview(facts)

    assert facts==snapshot
    assert len(report.ready)==1
    scope=report.ready[0]
    assert scope.target_tag_id=="blue_striped_panties"
    assert scope.coverage==2
    assert scope.modifier_values==(
        ("modifier_color","blue"),("modifier_pattern","striped"),
    )
    assert set(scope.omitted_tag_ids)=={
        "panties","blue_panties","striped_panties",
    }


def test_projection_holds_conflicts_unknown_owner_protected_decisions_and_missing_target():
    service,_record=_fixture()
    conflicting=service.preview((
        _fact("panties"),_fact("blue_panties"),_fact("red_panties"),
    ))
    assert conflicting.held and "conflicting values" in conflicting.held[0].hold_reasons[0]

    unknown=service.preview((
        _fact("panties",owner=""),_fact("blue_panties",owner=""),
    ))
    assert len(unknown.held)==2
    assert all("unknown" in item.hold_reasons[0] for item in unknown.held)

    protected=service.preview((
        _fact("panties"),_fact("blue_panties",protected=True),
    ))
    assert "protected" in protected.held[0].hold_reasons[0]

    missing,_record=_fixture(include_combined=False)
    report=missing.preview((
        _fact("panties"),_fact("blue_panties"),_fact("striped_panties"),
    ))
    assert "missing" in report.held[0].hold_reasons[0]


def test_projection_keeps_owner_scopes_separate():
    service,_record=_fixture()
    report=service.preview((
        _fact("panties","one"),_fact("blue_panties","one"),
        _fact("panties","two"),_fact("striped_panties","two"),
    ))

    assert {(item.owner_id,item.target_tag_id) for item in report.ready}=={
        ("one","blue_panties"),("two","striped_panties"),
    }


def test_bounded_association_suggestions_use_existing_graph_and_guards():
    service,_record=_fixture()
    source=_fact("blue_striped_panties")

    suggestions=service.association_suggestions(
        source,confirmed_absent_ids=("blue_panties",),
        rejected_tag_ids=("striped_panties",),max_suggestions=3,
    )

    assert {item.tag_id for item in suggestions}=={
        "panties","blue_panties","striped_panties",
    }
    assert next(item for item in suggestions if item.tag_id=="panties").eligible
    assert next(item for item in suggestions if item.tag_id=="blue_panties").blocked_reason=="Confirmed absent"
    assert next(item for item in suggestions if item.tag_id=="striped_panties").blocked_reason=="Previously rejected"
    assert all(item.relationship_path for item in suggestions)
    assert all(
        len(item.relationship_kinds)==len(item.relationship_path)
        and set(item.relationship_kinds)<={"specificity","modifier_value"}
        for item in suggestions
    )


def _repository(tmp_path,record):
    payload={
        "variables":{},"merge_rules":[],"wildcard_rules":[],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[record.to_dict()],
    }
    default=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    default.write_text(json.dumps({**payload,"tag_templates":[]}),encoding="utf-8")
    user.write_text(json.dumps(payload),encoding="utf-8")
    return AutomationRuleRepository(default,user)


def test_projection_rule_is_one_parameterized_verified_template_record(tmp_path):
    _service,record=_fixture()
    record=replace(record,projection_rule={})
    repository=_repository(tmp_path,record)
    loaded=TagTemplateStoreService(repository).records_with_origin()[0][1]

    saved=TagTemplateProjectionService.publish_rule(repository,loaded).record

    assert saved.version==loaded.version+1
    assert saved.projection_rule["enabled"] is True
    assert saved.projection_rule["base_tag_id"]=="panties"
    assert saved.projection_rule["modifier_family_ids"]==[
        "modifier_color","modifier_pattern",
    ]
    assert saved.projection_rule["maximal_compatible"] is True


def test_materialized_template_associations_join_shared_related_tag_review_and_policy(tmp_path):
    from core.annotation import ImageAnnotation,ObjectAnnotation
    from core.fact_expansion_policy import DeterministicFactExpansionPolicy
    from core.related_tag_suggestions import RelatedTagSuggestionService
    from core.tag_database import TagDatabase

    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("shirt",category="misc")
    knowledge.add_known_tag("blue striped shirt",category="misc")
    knowledge.save()
    annotation=ImageAnnotation("example.png")
    annotation.objects=[ObjectAnnotation(slot=1,tags=["blue striped shirt"])]

    class _Templates:
        @staticmethod
        def association_suggestions(fact,**_kwargs):
            if fact.owner_kind!="object":return ()
            return (TagTemplateAssociationSuggestion(
                "tag_template.shirt","blue_striped_shirt","shirt","shirt",
                "object","1",("specificity.combo","modifier.blue"),
                "Reviewed template subset",True,"",True,
            ),)

    service=RelatedTagSuggestionService(
        knowledge,tag_template_service=_Templates(),
    )
    suggestions=service.suggest(
        ("blue striped shirt",),annotation=annotation,
    )

    suggestion=next(item for item in suggestions if item.owner_kind=="object")
    assert suggestion.tag_id=="shirt"
    assert suggestion.relation_kinds==("template_modifier",)
    assert suggestion.relationship_ids==("specificity.combo","modifier.blue")
    assert suggestion.policy_permits_fact_expansion
    decision=DeterministicFactExpansionPolicy(
        enabled=True,relationship_kinds=("template_modifier",),max_depth=1,
    ).evaluate(suggestion)
    assert decision.allowed
