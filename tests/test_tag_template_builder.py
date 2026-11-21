import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from core.automation_repository import AutomationRuleRepository
from core.tag_template_builder import (
    TagTemplateAnchor,TagTemplateBuilderService,TagTemplateDraft,
    TagTemplateSlot,TagTemplateToken,
)
from core.tag_template_expansion import (
    TAG_TEMPLATE_ALIAS_EQUIVALENT,TAG_TEMPLATE_MISSING,TAG_TEMPLATE_TOMBSTONED,
)
from core.tag_template_store import ReviewedTagTemplate,TagTemplateStoreService


class _Tags:
    def __init__(self,records):
        self.tags={item.id:item for item in records}
        self.removed_tag_ids=set(); self.merged_tag_ids=set()

    @staticmethod
    def effective_aliases(record):
        return tuple(getattr(record,"aliases",()))

    def effective_base_tag(self,record,_categories,derived_anchors=None):
        return getattr(record,"base_id",""),"test","reviewed"

    @staticmethod
    def active_removed_archives():
        return ()


class _Categories:
    categories={}

    @staticmethod
    def exact_category_anchor_ids():
        return {}

    @staticmethod
    def path_ids(_category_id):
        return ()

    @staticmethod
    def path_label(category_id):
        return category_id

    @staticmethod
    def get(_category_id):
        return None


class _Policy:
    groups=("modifier_color","modifier_pattern","modifier_material")

    @staticmethod
    def allows_value(family_id,_value_id,_path):
        return family_id in _Policy.groups


class _Foundation:
    def __init__(self,values):
        self.values=values

    def modifier_group_definitions(self,*_args):
        return self.values

    @staticmethod
    def effective_modifier_policy(*_args):
        return _Policy()


def _tag(stable_id,display,*,aliases=(),base_id="",category=""):
    return SimpleNamespace(
        id=stable_id,display=display,aliases=tuple(aliases),base_id=base_id,
        category=category,attributes=(),
    )


def _slot(stable_id,family,label,value_id,*,required=False):
    return TagTemplateSlot(
        stable_id,family,label,family.removeprefix("modifier_"),(value_id,),
        required=required,
    )


def _service(*,existing=()):
    values={
        "modifier_color":(_tag("blue","blue"),),
        "modifier_pattern":(_tag("striped","striped"),),
        "modifier_material":(_tag("denim","denim"),),
    }
    tags=_Tags((
        _tag("shirt","shirt"),*values["modifier_color"],
        *values["modifier_pattern"],*values["modifier_material"],*existing,
    ))
    return TagTemplateBuilderService(tags,_Categories(),_Foundation(values))


def _draft(*,tokens=None,constraints=None,required=()):
    slots=(
        _slot("color","modifier_color","Color","blue",required="color" in required),
        _slot("pattern","modifier_pattern","Pattern","striped",required="pattern" in required),
        _slot("material","modifier_material","Material","denim",required="material" in required),
    )
    return TagTemplateDraft(
        (TagTemplateAnchor("shirt","shirt"),),slots,
        tokens or (
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("modifier_slot","pattern"),
            TagTemplateToken("modifier_slot","material"),
            TagTemplateToken("anchor","shirt"),
        ),constraints=constraints or {},
    )


def test_three_slots_expand_complete_nonempty_subset_closure_in_token_order():
    report=_service().preview(_draft())

    assert report.potential_count==7
    assert report.bounded_results==0
    assert {item.generated_tag for item in report.items}=={
        "blue shirt","striped shirt","denim shirt","blue striped shirt",
        "blue denim shirt","striped denim shirt","blue striped denim shirt",
    }
    assert all(item.outcome==TAG_TEMPLATE_MISSING for item in report.items)
    assert len({item.id for item in report.items})==7


def test_required_slot_forbidden_pair_and_repeated_slot_token_are_deterministic():
    draft=_draft(
        required=("color",),
        constraints={"forbidden_combinations":({"color":"blue","pattern":"striped"},)},
        tokens=(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("modifier_slot","pattern"),
            TagTemplateToken("modifier_slot","material"),
            TagTemplateToken("anchor","shirt"),
        ),
    )
    report=_service().preview(draft)

    assert {item.generated_tag for item in report.items}=={
        "blue blue shirt","blue blue denim shirt",
    }
    assert all("blue blue" in item.generated_tag for item in report.items)


def test_alias_and_tombstone_identity_are_disclosed_without_recreation():
    alias=_tag("azure_shirt","azure shirt",aliases=("blue shirt",),base_id="shirt")
    service=_service(existing=(alias,))
    report=service.preview(_draft(required=("color","pattern","material")))
    assert all(item.outcome==TAG_TEMPLATE_MISSING for item in report.items)

    color_only=TagTemplateDraft(
        (TagTemplateAnchor("shirt","shirt"),),
        (_slot("color","modifier_color","Color","blue"),),
        (TagTemplateToken("modifier_slot","color"),TagTemplateToken("anchor","shirt")),
    )
    report=service.preview(color_only)
    assert report.items[0].outcome==TAG_TEMPLATE_ALIAS_EQUIVALENT

    service.tags.tags.pop("azure_shirt")
    service.tags.removed_tag_ids.add("blue_shirt")
    report=service.preview(color_only)
    assert report.items[0].outcome==TAG_TEMPLATE_TOMBSTONED


def test_large_potential_fails_before_materializing_and_cancellation_returns_nothing():
    service=_service(); service.max_potential=3
    with pytest.raises(ValueError,match="safe preview limit"):
        service.preview(_draft())

    service.max_potential=20
    calls=0
    def cancelled():
        nonlocal calls
        calls+=1
        return calls>2
    with pytest.raises(InterruptedError):
        service.preview(_draft(),cancelled=cancelled)


def _repository(tmp_path):
    default=tmp_path/"defaults.json"; user=tmp_path/"user.json"
    payload={
        "variables":{},"merge_rules":[],"wildcard_rules":[],
        "combine_rules":[],"ignore_rules":[],"disabled_rules":[],
        "variable_overrides":{},"tag_templates":[],
    }
    default.write_text(json.dumps(payload),encoding="utf-8")
    user.write_text(json.dumps(payload),encoding="utf-8")
    return AutomationRuleRepository(default,user),user


def test_structured_template_approval_roundtrips_roles_slots_tokens_and_selection(tmp_path):
    service=_service(); report=service.preview(_draft())
    selected=(report.items[-1].id,)
    repository,user_path=_repository(tmp_path)

    saved=service.approve(
        repository,report,selected_result_ids=selected,
    ).record
    payload=json.loads(user_path.read_text(encoding="utf-8"))["tag_templates"][0]

    assert len(payload["slots"])==3
    assert [item["slot_id"] for item in payload["tokens"][:3]]==[
        "color","pattern","material",
    ]
    assert payload["selection"]["result_ids"]==list(selected)
    loaded=TagTemplateStoreService(repository).records_with_origin()[0][1]
    assert loaded.modifier_family_ids==(
        "modifier_color","modifier_pattern","modifier_material",
    )
    assert loaded.anchor_roles==("base",)
    assert TagTemplateBuilderService.draft_from_record(loaded).fingerprint==report.draft.fingerprint

    unchanged=service.approve(
        repository,report,selected_result_ids=selected,current=loaded,
    )
    assert not unchanged.updated


def test_selection_edit_invalidates_an_older_parameterized_projection(tmp_path):
    service=_service(); report=service.preview(_draft())
    repository,_user_path=_repository(tmp_path)
    original=service.approve(
        repository,report,selected_result_ids=(report.items[0].id,),
    ).record
    projected=replace(
        original,version=original.version+1,
        projection_rule={"enabled":True,"fingerprint":"reviewed-projection"},
    )
    projected=TagTemplateStoreService(repository).save_record(
        projected,expected_current_fingerprint=original.semantic_fingerprint,
    ).record

    edited=service.approve(
        repository,report,selected_result_ids=(report.items[-1].id,),
        current=projected,
    ).record

    assert edited.projection_rule=={}
    assert not edited.generation_enabled and not edited.fact_expansion_enabled


def test_builder_empty_exclusion_scope_saves_and_round_trips(tmp_path):
    service=_service()
    report=service.preview(_draft(constraints={"forbidden_combinations":()}))
    repository,_user_path=_repository(tmp_path)
    saved=service.approve(
        repository,report,selected_result_ids=(report.items[0].id,),
    ).record
    reloaded=TagTemplateStoreService(repository).records_with_origin()[0][1]
    assert reloaded.to_dict()==saved.to_dict()
    assert reloaded.constraints["forbidden_combinations"]==[]


def test_composite_anchors_retain_one_base_and_typed_additional_roles():
    service=_service(existing=(_tag("garment","garment"),))
    draft=TagTemplateDraft(
        (
            TagTemplateAnchor("shirt","shirt","base"),
            TagTemplateAnchor("garment","garment","implication"),
        ),(_slot("color","modifier_color","Color","blue"),),(
            TagTemplateToken("modifier_slot","color"),
            TagTemplateToken("anchor","shirt"),
            TagTemplateToken("separator",text=","),
            TagTemplateToken("anchor","garment"),
        ),
    )
    report=service.preview(draft)
    record=service.record_from_report(report,selected_result_ids=())
    roundtrip=ReviewedTagTemplate.from_dict(record.to_dict())

    assert roundtrip.anchor_roles==("base","implication")
    assert roundtrip.template=="{color} shirt,garment"
