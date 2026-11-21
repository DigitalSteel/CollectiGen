from __future__ import annotations

from dataclasses import replace

import pytest

from core.category_base_relationships import DirectCategoryBaseAuthority
from core.category_registry import CategoryRecord
from core.tag_database import TagRecord
from core.tag_template_discovery import TagTemplateCandidate,TagTemplateMatch
from core.tag_template_expansion import (
    TAG_TEMPLATE_EXACT_EXISTING,TAG_TEMPLATE_MISSING,TAG_TEMPLATE_TOMBSTONED,
    TagTemplateExpansionItem,TagTemplateExpansionReport,
)
from core.tag_template_organization import (
    TAG_TEMPLATE_ORGANIZE_CREATE,TAG_TEMPLATE_ORGANIZE_HOLD,
    TAG_TEMPLATE_ORGANIZE_MOVE,TAG_TEMPLATE_ORGANIZE_REUSE,
    TagTemplateOrganizationPlanningService,TagTemplateOrganizationStaleError,
    derived_tag_template_category_id,
)
from core.tag_template_store import (
    TagTemplateStoreService,tag_template_selection_fingerprint,
)


class _Categories:
    def __init__(self,records,authorities=None):
        self.categories={record.id:record for record in records}
        self.authorities=dict(authorities or {})

    def get(self,category_id):
        return self.categories.get(str(category_id or ""))

    def direct_category_base(self,category_id):
        return self.authorities.get(str(category_id or ""),DirectCategoryBaseAuthority(
            str(category_id or ""),"","none",False,False,
        ))

    def children_of(self,parent_id):
        return tuple(
            item for item in self.categories.values()
            if item.parent_id==parent_id
        )

    def path_label(self,category_id):
        values=[]; seen=set(); current=self.get(category_id)
        while current is not None and current.id not in seen:
            values.append(current.name); seen.add(current.id)
            current=self.get(current.parent_id)
        return " → ".join(reversed(values)) if values else str(category_id)


class _Tags:
    def __init__(self,records):
        self.tags={record.id:record for record in records}

    @staticmethod
    def identity_names(record):
        return (record.display,*record.aliases)


def _report(*,existing_category="misc"):
    match=TagTemplateMatch(
        tag_id="red_panties",tag="red panties",matched_name="red panties",
        name_basis="Exact canonical name",value_id="red",value="red",
        category_id=existing_category,category="Misc",
        base_resolution="Reviewed Base Tag",
        modifier_resolution="Reviewed Color value",
    )
    candidate=TagTemplateCandidate(
        id="tag_template_candidate.panties_color",template="{color} panties",
        anchor_ids=("panties",),anchor="panties",anchor_forms=("panties",),
        anchor_basis="Exact canonical anchor",
        modifier_family_id="modifier_color",modifier_family="Color",
        placeholder="color",token_position="prefix",
        policy_source="Reviewed Allowed Details",policy_fingerprint="policy-1",
        matches=(match,),
    )
    items=(
        TagTemplateExpansionItem(
            id="tag_template_expansion.blue",value_id="blue",value="blue",
            generated_tag="blue panties",normalized_tag="blue panties",
            outcome=TAG_TEMPLATE_MISSING,identity_basis="No active exact identity",
        ),
        TagTemplateExpansionItem(
            id="tag_template_expansion.red",value_id="red",value="red",
            generated_tag="red panties",normalized_tag="red panties",
            outcome=TAG_TEMPLATE_EXACT_EXISTING,
            identity_basis="One exact canonical owner",
            existing_tag_ids=("red_panties",),existing_tags=("red panties",),
            current_categories=("Misc",),
        ),
    )
    return TagTemplateExpansionReport(candidate,items,2,0)


def _record(report):
    return TagTemplateStoreService.from_report(
        report,selected_result_ids=tuple(item.id for item in report.items),
        reviewed_at="2026-08-26T12:00:00+00:00",
    )


def _reviewed_base(category_id="panties_category"):
    return DirectCategoryBaseAuthority(
        category_id,"panties","own",True,False,
        ("category_base.panties",),"direct",True,
    )


def test_plan_creates_stable_destination_and_includes_missing_and_existing_tags():
    report=_report()
    categories=_Categories((
        CategoryRecord("underwear","Underwear"),
        CategoryRecord("panties_category","Panties",parent_id="underwear"),
        CategoryRecord("misc","Misc"),
    ),{"panties_category":_reviewed_base()})
    tags=_Tags((
        TagRecord("panties","panties",category="panties_category"),
        TagRecord("red_panties","red panties",category="misc"),
    ))

    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(
        _record(report),report,
    )

    expected_id=derived_tag_template_category_id(
        "panties_category",("modifier_color",),
    )
    assert plan.destination.category_id==expected_id
    assert plan.destination.category_action=="Create derived Category"
    assert plan.destination.parent_base_status=="Reviewed Category Base"
    assert tuple(item.action for item in plan.items)==(
        TAG_TEMPLATE_ORGANIZE_CREATE,TAG_TEMPLATE_ORGANIZE_MOVE,
    )
    assert plan.items[1].current_categories==("Misc",)
    assert plan.ready_count==2 and plan.held_count==0
    assert plan.plan_fingerprint==TagTemplateOrganizationPlanningService(
        tags,categories,
    ).preview(_record(report),report).plan_fingerprint


def test_plan_reuses_existing_derived_category_and_in_place_tag():
    report=_report(existing_category="destination")
    destination_id=derived_tag_template_category_id(
        "panties_category",("modifier_color",),
    )
    categories=_Categories((
        CategoryRecord("underwear","Underwear"),
        CategoryRecord("panties_category","Panties",parent_id="underwear"),
        CategoryRecord(
            destination_id,"Panties — Color",parent_id="panties_category",
        ),
    ),{"panties_category":_reviewed_base()})
    tags=_Tags((
        TagRecord("panties","panties",category="panties_category"),
        TagRecord("red_panties","red panties",category=destination_id),
    ))
    report=replace(
        report,items=(report.items[0],replace(
            report.items[1],current_categories=("Underwear → Panties → Panties — Color",),
        )),
    )
    record=_record(report)

    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(record,report)

    assert plan.destination.category_action=="Reuse derived Category"
    assert plan.items[1].action==TAG_TEMPLATE_ORGANIZE_REUSE


def test_exact_category_without_reviewed_base_is_proposed_but_held():
    report=_report()
    categories=_Categories((
        CategoryRecord("underwear","Underwear"),
        CategoryRecord("panties_category","Panties",parent_id="underwear"),
        CategoryRecord("misc","Misc"),
    ))
    tags=_Tags((
        TagRecord("panties","panties",category="panties_category"),
        TagRecord("red_panties","red panties",category="misc"),
    ))

    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(
        _record(report),report,
    )

    assert plan.destination.proposed_base_relationship
    assert plan.destination.parent_base_status=="Proposed exact Category Base"
    assert not plan.destination.ready
    assert all(item.action==TAG_TEMPLATE_ORGANIZE_HOLD for item in plan.items)
    assert "Review the proposed Category Base relationship" in plan.items[0].hold_reasons[0]


def test_collision_protected_placement_and_stale_selection_fail_closed():
    report=_report()
    categories=_Categories((
        CategoryRecord("underwear","Underwear"),
        CategoryRecord("panties_category","Panties",parent_id="underwear"),
        CategoryRecord(
            "other_color","Panties — Color",parent_id="panties_category",
        ),
        CategoryRecord("protected","Protected",extras={"protected":True}),
    ),{"panties_category":_reviewed_base()})
    tags=_Tags((
        TagRecord("panties","panties",category="panties_category"),
        TagRecord("red_panties","red panties",category="protected"),
    ))
    plan=TagTemplateOrganizationPlanningService(tags,categories).preview(
        _record(report),report,
    )
    assert plan.destination.collision_category_ids==("other_color",)
    assert all(item.action==TAG_TEMPLATE_ORGANIZE_HOLD for item in plan.items)

    stale_item=replace(
        report.items[1],outcome=TAG_TEMPLATE_TOMBSTONED,
        hold_reasons=("Deletion history reserves this identity.",),
    )
    stale=replace(report,items=(report.items[0],stale_item))
    original=_record(report)
    record=replace(
        original,expansion_fingerprint=stale.approval_fingerprint,
        candidate_fingerprint=stale.candidate.review_fingerprint,
        selection_fingerprint=tag_template_selection_fingerprint(
            stale.approval_fingerprint,original.selected_result_ids,
        ),
    )
    record.validate()
    with pytest.raises(TagTemplateOrganizationStaleError,match="newly held"):
        TagTemplateOrganizationPlanningService(tags,categories).preview(record,stale)


def test_organization_plan_bounds_categories_and_cancels_without_partial_result():
    report=_report()
    record=_record(report)
    categories=_Categories(tuple(
        CategoryRecord(f"category_{index}",f"Category {index}")
        for index in range(10_001)
    ))
    tags=_Tags((TagRecord("panties","panties"),))
    with pytest.raises(TagTemplateOrganizationStaleError,match="10,000 Categories"):
        TagTemplateOrganizationPlanningService(tags,categories).preview(
            record,report,
        )

    categories=_Categories((
        CategoryRecord("panties_category","Panties"),
    ),{"panties_category":_reviewed_base()})
    with pytest.raises(InterruptedError):
        TagTemplateOrganizationPlanningService(tags,categories).preview(
            record,report,cancelled=lambda:True,
        )
