from __future__ import annotations

import json
import time

import pytest

from core.category_registry import CategoryRegistry
from core.knowledge_engine import FoundationKnowledge
from core.tag_database import RemovedTagArchive,TagDatabase,TagRecord
from core.tag_template_discovery import TagTemplateDiscoveryService
from core.tag_template_expansion import (
    TAG_TEMPLATE_ALIAS_EQUIVALENT,TAG_TEMPLATE_CONFLICTING,
    TAG_TEMPLATE_EXACT_EXISTING,
    TAG_TEMPLATE_EXCLUDED,TAG_TEMPLATE_IGNORED,TAG_TEMPLATE_MISSING,
    TAG_TEMPLATE_TOMBSTONED,TagTemplateExpansionService,
    TagTemplateExpansionStaleError,
)


def _write(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload),encoding="utf-8")


def _state(tmp_path,*,reviewed_base=True,duplicate_anchor=False):
    defaults=tmp_path/"defaults"; user=tmp_path/"user"
    _write(defaults/"categories.json",{
        "schema_version":3,
        "categories":[
            {"id":"appearance","name":"Appearance"},
            {"id":"fur_traits","name":"Fur traits","parent_id":"appearance"},
            {"id":"modifier","name":"Reusable Modifiers","semantic_role":"reusable_modifier","protected":True},
            {"id":"modifier_color","name":"Colors","parent_id":"modifier","semantic_role":"modifier_color","protected":True},
        ],
    })
    categories=CategoryRegistry(defaults/"categories.json",user/"categories.json")
    tags=TagDatabase(user/"tags.json")
    blue=tags.add_known_tag("blue",category="modifier_color")
    fur=tags.add_known_tag("fur",category="fur_traits")
    fur.allowed_modifier_groups=["modifier_color"]
    blue_fur=tags.add_known_tag("blue fur",category="fur_traits")
    if duplicate_anchor:
        duplicate=tags.add_known_tag("body fur",category="fur_traits")
        duplicate.aliases=["fur"]
    if reviewed_base:
        tags.configure_semantic_authority(
            {blue_fur.id:(fur.id,)},{},{blue_fur.id},(),
        )
    tags.save()
    foundation=FoundationKnowledge(
        defaults/"missing_modifiers.json",defaults/"missing_concepts.json",
    )
    return tags,categories,foundation,blue,fur,blue_fur


def _candidate(report,template="{color} fur"):
    return next(item for item in report.candidates if item.template==template)


def test_exact_fur_family_is_reported_without_writing(tmp_path):
    tags,categories,foundation,blue,fur,blue_fur=_state(tmp_path)
    before=tags.path.read_bytes()
    progress=[]

    report=TagTemplateDiscoveryService(tags,categories,foundation).discover(
        lambda current,total,label:progress.append((current,total,label)),
    )

    candidate=_candidate(report)
    assert candidate.anchor_ids==(fur.id,)
    assert candidate.modifier_family_id=="modifier_color"
    assert candidate.token_position=="prefix"
    assert candidate.ready_for_review
    assert candidate.matching_record_count==1
    assert candidate.matches[0].tag_id==blue_fur.id
    assert candidate.matches[0].value_id==blue.id
    assert candidate.matches[0].base_resolution=="Reviewed Tag-specific Broader Tag"
    assert candidate.matches[0].modifier_resolution=="Exact canonical or declared Other Name decomposition"
    assert progress[0][0]==0 and progress[-1][0]==progress[-1][1]
    assert tags.path.read_bytes()==before


def test_declared_other_names_are_exact_evidence_and_lexical_base_is_held(tmp_path):
    tags,categories,foundation,_blue,fur,blue_fur=_state(
        tmp_path,reviewed_base=False,
    )
    blue_fur.aliases=["azure fur"]
    tags.tags["blue"].aliases=["azure"]
    tags._rebuild_lookup()

    report=TagTemplateDiscoveryService(tags,categories,foundation).discover()

    candidate=_candidate(report)
    assert not candidate.ready_for_review
    assert any("no reviewed Base Tag" in reason for reason in candidate.hold_reasons)
    assert {item.matched_name for item in candidate.matches}=={"blue fur","azure fur"}
    assert any(item.name_basis=="Declared Other Name" for item in candidate.matches)
    assert candidate.anchor_ids==(fur.id,)


def test_ambiguous_anchor_and_conflicting_reviewed_base_remain_held(tmp_path):
    tags,categories,foundation,_blue,fur,blue_fur=_state(
        tmp_path,reviewed_base=False,duplicate_anchor=True,
    )
    body=tags.find("body fur")
    tags.configure_semantic_authority(
        {blue_fur.id:(body.id,)},{},{blue_fur.id},(),
    )

    report=TagTemplateDiscoveryService(tags,categories,foundation).discover()
    candidate=next(
        item for item in report.candidates
        if "fur" in item.anchor_forms and item.modifier_family_id=="modifier_color"
    )

    assert not candidate.ready_for_review
    assert set(candidate.anchor_ids)=={fur.id,body.id}
    assert any("more than one stable Tag" in reason for reason in candidate.hold_reasons)


def test_conflicting_typed_modifier_value_is_disclosed(tmp_path):
    tags,categories,foundation,blue,_fur,blue_fur=_state(tmp_path)
    red=tags.add_known_tag("red",category="modifier_color")

    class Slot:
        is_set=True
        value_id=red.id

    report=TagTemplateDiscoveryService(
        tags,categories,foundation,
        composition_resolver={blue_fur.id:{"modifier_color":Slot()}},
    ).discover()
    candidate=_candidate(report)

    assert not candidate.ready_for_review
    assert any("conflicts with the existing reviewed modifier value" in reason for reason in candidate.hold_reasons)
    assert candidate.matches[0].modifier_resolution=="Conflicts with existing modifier value"
    assert blue.id!=red.id


def test_one_excluded_value_does_not_hide_a_separately_ready_family_match(tmp_path):
    tags,categories,foundation,blue,fur,blue_fur=_state(tmp_path)
    red=tags.add_known_tag("red",category="modifier_color")
    red_fur=tags.add_known_tag("red fur",category="fur_traits")
    tags.configure_semantic_authority(
        {blue_fur.id:(fur.id,),red_fur.id:(fur.id,)},{},
        {blue_fur.id,red_fur.id},(),
    )

    class Policy:
        groups=("modifier_color",)
        source_label="Reviewed scoped Color policy"
        record_fingerprint="policy"
        blocked_reason=""
        authority="canonical"

        @staticmethod
        def allows_value(_group,value_id,_path):
            return value_id==blue.id

    class Policies:
        @staticmethod
        def effective_for_tag(_tag_id):return Policy()

    candidate=_candidate(TagTemplateDiscoveryService(
        tags,categories,foundation,policy_resolver=Policies(),
    ).discover())

    assert candidate.ready_for_review
    assert candidate.ready_match_count==1
    assert candidate.held_match_count==1
    assert any(item.value_id==red.id and item.held for item in candidate.matches)


def test_one_record_with_distinct_exact_value_decompositions_holds_the_family(tmp_path):
    tags,categories,foundation,_blue,_fur,blue_fur=_state(tmp_path)
    tags.add_known_tag("red",category="modifier_color")
    blue_fur.aliases=["red fur"]
    tags._rebuild_lookup()

    candidate=_candidate(
        TagTemplateDiscoveryService(tags,categories,foundation).discover()
    )

    assert not candidate.ready_for_review
    assert candidate.ready_match_count==2
    assert candidate.family_hold_reasons
    assert "multiple exact value decompositions" in candidate.family_hold_reasons[0]


def test_discovery_bounds_tags_candidates_progress_and_cancellation(tmp_path):
    tags,categories,foundation,blue,fur,_blue_fur=_state(tmp_path)
    for index in range(75):
        record=TagRecord(
            f"shade_fur_{index:03}",f"blue fur {index:03}","fur_traits",
            parent_id=fur.id,allowed_modifier_groups=["modifier_color"],
        )
        tags.tags[record.id]=record
    tags._rebuild_lookup()

    bounded=TagTemplateDiscoveryService(
        tags,categories,foundation,max_tags=4,max_candidates=1,
    ).discover()
    assert bounded.processed_tags==4
    assert bounded.bounded_tags==74
    assert len(bounded.candidates)<=1

    with pytest.raises(InterruptedError):
        TagTemplateDiscoveryService(tags,categories,foundation).discover(
            cancelled=lambda:True,
        )


def test_discovery_bounds_retained_candidate_families(tmp_path):
    tags,categories,foundation,blue,fur,_blue_fur=_state(tmp_path)
    for index in range(6):
        anchor=tags.add_known_tag(f"object {index:02}",category="fur_traits")
        anchor.allowed_modifier_groups=["modifier_color"]
        composed=tags.add_known_tag(
            f"blue object {index:02}",category="fur_traits",
        )
        composed.parent_id=anchor.id
    tags._rebuild_lookup()

    report=TagTemplateDiscoveryService(
        tags,categories,foundation,max_candidates=2,
    ).discover()

    assert len(report.candidates)==2
    assert report.bounded_candidates==5


def test_twenty_thousand_tag_pass_stays_bounded(tmp_path):
    tags,categories,foundation,blue,fur,blue_fur=_state(tmp_path)
    tags.tags={blue.id:blue,fur.id:fur,blue_fur.id:blue_fur}
    for index in range(20_002):
        tags.tags[f"ordinary_{index:05}"]=TagRecord(
            f"ordinary_{index:05}",f"ordinary concept {index:05}","appearance",
        )
    tags._rebuild_lookup()

    started=time.perf_counter()
    report=TagTemplateDiscoveryService(tags,categories,foundation).discover()
    elapsed=time.perf_counter()-started

    assert report.processed_tags==20_000
    assert report.bounded_tags==5
    assert len(report.candidates)<=1_000
    assert elapsed<5.0
    with pytest.raises(TagTemplateExpansionStaleError,match="above 20,000"):
        TagTemplateExpansionService(tags,categories,foundation).preview(
            _candidate(report),
        )


def test_expansion_indexes_twenty_thousand_current_tags_within_bound(tmp_path):
    tags,categories,foundation,blue,fur,blue_fur=_state(tmp_path)
    tags.tags={blue.id:blue,fur.id:fur,blue_fur.id:blue_fur}
    for index in range(19_997):
        tags.tags[f"ordinary_{index:05}"]=TagRecord(
            f"ordinary_{index:05}",f"ordinary concept {index:05}","appearance",
        )
    tags._rebuild_lookup()
    candidate=_candidate(
        TagTemplateDiscoveryService(tags,categories,foundation).discover()
    )

    started=time.perf_counter()
    report=TagTemplateExpansionService(tags,categories,foundation).preview(candidate)
    elapsed=time.perf_counter()-started

    assert report.processed_values==1
    assert report.items[0].outcome==TAG_TEMPLATE_EXACT_EXISTING
    assert elapsed<10.0


def test_ready_family_expansion_classifies_identity_history_and_scope_without_writing(tmp_path):
    tags,categories,foundation,blue,fur,blue_fur=_state(tmp_path)
    red=tags.add_known_tag("red",category="modifier_color")
    green=tags.add_known_tag("green",category="modifier_color")
    gold=tags.add_known_tag("gold",category="modifier_color")
    black=tags.add_known_tag("black",category="modifier_color")
    white=tags.add_known_tag("white",category="modifier_color")
    orange=tags.add_known_tag("orange",category="modifier_color")
    scarlet_fur=tags.add_known_tag("scarlet fur",category="fur_traits")
    scarlet_fur.aliases=["red fur"]
    tags.add_known_tag("orange fur",category="fur_traits")
    tags.configure_semantic_authority(
        {blue_fur.id:(fur.id,),scarlet_fur.id:(fur.id,)},{},
        {blue_fur.id,scarlet_fur.id},(),
    )
    removed=TagRecord("gold_fur_removed","gold fur","fur_traits")
    archive=RemovedTagArchive(
        id="removed_gold_fur",removed_at="2026-08-26T12:00:00+00:00",
        source="test",reason="Expansion tombstone fixture",
        removed_tags=[removed.to_dict()],
        recovery_kinds={removed.id:"archived_user"},
    )
    tags.removed_tag_ids.add(removed.id)
    tags.removed_tag_archives[archive.id]=archive
    tags._rebuild_lookup(); tags.save()
    before=tags.path.read_bytes()

    class Policy:
        groups=("modifier_color",)
        source_label="Reviewed scoped Color policy"
        record_fingerprint="policy-1"
        blocked_reason=""
        authority="canonical_user"

        @staticmethod
        def allows_value(_group,value_id,_path):return value_id!=white.id

    class Policies:
        @staticmethod
        def effective_for_tag(_tag_id):return Policy()

    discovery=TagTemplateDiscoveryService(
        tags,categories,foundation,policy_resolver=Policies(),
    )
    candidate=_candidate(discovery.discover())
    report=TagTemplateExpansionService(
        tags,categories,foundation,policy_resolver=Policies(),
        ignore_values=("black fur",),
    ).preview(candidate)
    outcomes={item.value_id:item.outcome for item in report.items}

    assert outcomes[blue.id]==TAG_TEMPLATE_EXACT_EXISTING
    assert outcomes[red.id]==TAG_TEMPLATE_ALIAS_EQUIVALENT
    assert outcomes[green.id]==TAG_TEMPLATE_MISSING
    assert outcomes[gold.id]==TAG_TEMPLATE_TOMBSTONED
    assert outcomes[black.id]==TAG_TEMPLATE_IGNORED
    assert outcomes[white.id]==TAG_TEMPLATE_EXCLUDED
    assert outcomes[orange.id]==TAG_TEMPLATE_CONFLICTING
    assert report.potential_count==7
    assert report.ready_count==3 and report.held_count==4
    assert tags.path.read_bytes()==before


def test_family_expansion_requires_exact_discovery_fingerprint(tmp_path):
    tags,categories,foundation,_blue,fur,blue_fur=_state(tmp_path)
    candidate=_candidate(
        TagTemplateDiscoveryService(tags,categories,foundation).discover()
    )
    red=tags.add_known_tag("red",category="modifier_color")
    red_fur=tags.add_known_tag("red fur",category="fur_traits")
    tags.configure_semantic_authority(
        {blue_fur.id:(fur.id,),red_fur.id:(fur.id,)},{},
        {blue_fur.id,red_fur.id},(),
    )
    tags._rebuild_lookup()

    with pytest.raises(TagTemplateExpansionStaleError,match="changed after discovery"):
        TagTemplateExpansionService(tags,categories,foundation).preview(candidate)


def test_family_expansion_bounds_values_and_cancels_without_partial_report(tmp_path):
    tags,categories,foundation,_blue,_fur,_blue_fur=_state(tmp_path)
    tags.add_known_tag("red",category="modifier_color")
    tags.add_known_tag("green",category="modifier_color")
    tags.add_known_tag("white",category="modifier_color")
    tags._rebuild_lookup()
    candidate=_candidate(
        TagTemplateDiscoveryService(tags,categories,foundation).discover()
    )

    report=TagTemplateExpansionService(
        tags,categories,foundation,max_values=2,
    ).preview(candidate)
    assert report.processed_values==2
    assert report.bounded_values==2

    with pytest.raises(InterruptedError):
        TagTemplateExpansionService(tags,categories,foundation).preview(
            candidate,cancelled=lambda:True,
        )
