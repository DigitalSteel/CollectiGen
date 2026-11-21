from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import pytest


ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"tools"/"audit_default_knowledge.py"


def _module():
    spec=importlib.util.spec_from_file_location(
        "collectigen_default_knowledge_audit_test",SCRIPT,
    )
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def _authority_bytes():
    defaults=ROOT/"data"/"defaults"
    return {
        path.name:path.read_bytes()
        for path in (
            defaults/"foundation_tags.json",
            defaults/"community_tags.json",
            defaults/"promoted_tags.json",
            defaults/"tag_aliases.json",
            defaults/"categories.json",
            defaults/"conflicts.json",
            defaults/"relationships.json",
            defaults/"characters.json",
            defaults/"outfits.json",
            defaults/"consumer_policies.json",
        )
    }


def test_default_knowledge_audit_reads_effective_canonical_authority_without_writing():
    before=_authority_bytes()

    started=time.perf_counter()
    report=_module().audit()
    elapsed=time.perf_counter()-started

    assert report["mode"]=="report only"
    assert report["authority"]=="effective canonical System Knowledge"
    assert report["legacy_apply_available"] is False
    assert report["tags_scanned"]==14_496
    assert report["canonical_relationships_scanned"]==33_290
    assert report["effective_default_findings"]==[]
    assert report["canonical_name_count"]==14_496
    assert report["active_identity_alias_count"]==21_094
    assert report["effective_alias_count"]==21_094
    assert report["tags_with_effective_aliases"]==8_160
    assert report["identity_name_count"]==35_590
    assert report["identity_name_without_live_owner_count"]==0
    assert report["identity_collision_count"]==0
    assert report["identity_collisions"]==[]
    assert report["identity_review_candidate_count"]==140
    assert report["identity_review_disposition_counts"]=={
        "merge_approved":97,
        "keep_separate":28,
        "compatibility_only":15,
    }
    # Includes BUG-211/212 relationship corrections and the committed
    # correction of overbroad Tag retirement (f122d825).
    assert report["canonical_semantic_record_count"]==7_316
    assert report["canonical_semantic_record_counts"]=={
        "specificity":5_913,
        "entailment":1_403,
        "advisory_association":0,
    }
    assert report["canonical_semantic_source_counts"]=={
        "specificity":5_910,
        "entailment":1_403,
        "advisory_association":0,
    }
    assert report["canonical_semantic_origin_counts"]=={
        "CollectiGen reviewed Tag semantic audit":7_265,
        "CollectiGen reviewed shipped Tag semantics":48,
        "CollectiGen typed relationship review":3,
    }
    assert report["canonical_semantic_target_path_count"]==7_890
    assert report["disabled_semantic_record_count"]==0
    assert report["active_unreviewed_semantic_record_count"]==0
    assert report["semantic_missing_endpoint_count"]==0
    assert report["semantic_missing_endpoints"]==[]
    assert report["semantic_ambiguous_parent_source_count"]==0
    assert report["semantic_ambiguous_parent_sources"]==[]
    assert report["scoped_semantic_overlap_count"]==3
    assert report["reviewed_semantic_evidence_count"]==7_272
    assert report["reviewed_semantic_evidence_counts"]=={
        "specificity":5_879,
        "entailment":1_393,
        "advisory_association":0,
    }
    assert report["reviewed_semantic_evidence_deduplicated_count"]==7
    assert report["reviewed_semantic_evidence_deduplicated_counts"]=={
        "specificity":6,
        "entailment":1,
        "advisory_association":0,
    }
    assert report["semantic_candidate_count"]==3
    assert report["semantic_candidate_counts"]=={
        "specificity":3,
        "entailment":0,
        "advisory_association":0,
    }
    assert report["semantic_candidate_family_count"]==2
    assert report["semantic_review_hold_count"]==3_711
    assert report["semantic_review_hold_counts"]=={
        "specificity":153,
        "entailment":1_030,
        "advisory_association":1_536,
        "relationship_bundle":992,
    }
    assert report["semantic_review_hold_family_count"]==119
    # Approved source/character semantics add ten feral body-type constraints.
    assert report["constraint_authority_count"]==61
    assert report["constraint_scope_counts"]=={
        "image":26,
        "same_character":19,
        "same_object":16,
        "any":0,
    }
    assert report["constraint_origin_counts"]=={
        "CollectiGen reviewed Tag semantic audit":58,
        "CollectiGen reviewed diagnostic knowledge":2,
        "CollectiGen typed relationship review":1,
    }
    assert report["constraint_endpoint_count"]==155
    assert report["constraint_direct_pair_count"]==240
    assert report["disabled_constraint_count"]==0
    assert report["active_unreviewed_constraint_count"]==0
    assert report["constraint_missing_endpoint_count"]==0
    assert report["constraint_missing_endpoints"]==[]
    assert report["constraint_duplicate_direct_pair_count"]==0
    assert report["constraint_duplicate_direct_pairs"]==[]
    assert report["diagnostic_rule_shim_count"]==28
    assert report["projection_free_diagnostic_rule_shim_count"]==28
    assert report["canonical_constraint_without_shim_count"]==33
    assert report["diagnostic_rule_scope_counts"]=={
        "image":26,
        "same_character":2,
        "same_object":0,
        "any":0,
    }
    assert report["diagnostic_rule_severity_counts"]=={
        "error":25,
        "warning":3,
    }
    assert report["reviewed_constraint_evidence_count"]==58
    assert report["constraint_candidate_count"]==0
    assert report["constraint_candidates"]==[]
    assert report["constraint_review_hold_count"]==11
    assert report["constraint_review_hold_family_count"]==8
    assert report["canonical_modifier_role_count"]==0
    assert report["disabled_modifier_role_count"]==0
    assert report["explicit_ordinary_modifier_role_count"]==0
    assert report["canonical_modifier_role_missing_tag_count"]==0
    assert report["category_backed_modifier_value_count"]==232
    assert report["canonical_modifier_role_family_count"]==8
    assert report["canonical_allowed_dimension_count"]==263
    assert report["active_allowed_dimension_count"]==254
    assert report["disabled_allowed_dimension_count"]==9
    assert report["explicit_no_allowed_dimensions_count"]==9
    assert report["active_unreviewed_allowed_dimension_count"]==0
    assert report["duplicate_allowed_dimension_owner_count"]==0
    assert report["allowed_value_path_count"]==1_648
    assert report["canonical_modifier_value_count"]==1_654
    assert report["disabled_modifier_value_count"]==0
    assert report["active_unreviewed_modifier_value_count"]==0
    assert report["unique_modifier_value_path_count"]==1_652
    assert report["missing_exact_modifier_composition_count"]==0
    assert report["composition_only_modifier_value_count"]==4
    assert report["reviewed_allowed_dimension_retirement_count"]==7
    assert report["disabled_allowed_dimension_retirement_count"]==6
    assert report["superseded_allowed_dimension_retirement_count"]==1
    assert report["canonical_allowed_dimension_source_counts"]=={
        "CollectiGen reviewed Tag semantic audit":247,
        "CollectiGen reviewed shipped Allowed Details policies":10,
        "CollectiGen typed relationship review":2,
        "user_review":4,
    }
    assert report["active_allowed_dimension_source_counts"]=={
        "CollectiGen reviewed Tag semantic audit":247,
        "CollectiGen reviewed shipped Allowed Details policies":6,
        "user_review":1,
    }
    assert report["modifier_value_source_counts"]=={
        "CollectiGen reviewed Tag semantic audit":1_652,
        "CollectiGen reviewed shipped modifier compositions":2,
    }
    assert report["canonical_modifier_policy_family_count"]==7
    assert report["modifier_value_compatibility_endpoint_count"]==2
    assert report["legacy_modifier_total_value_count"]==100
    assert report["legacy_modifier_matched_value_count"]==58
    assert report["legacy_modifier_unmatched_value_count"]==42
    assert report["legacy_modifier_shared_value_count"]==0
    assert report["legacy_modifier_match_count"]==58
    assert report["legacy_modifier_family_group_count"]==5
    assert report["modifier_role_candidate_count"]==24
    assert report["modifier_role_candidate_status_counts"]=={
        "family_mismatch":6,
        "review_required":18,
    }
    assert report["modifier_policy_issue_count"]==0
    assert report["modifier_policy_issues"]==[]
    assert report["canonical_usually_related_count"]==0
    assert report["disabled_usually_related_count"]==0
    assert report["active_unreviewed_usually_related_count"]==0
    assert report["canonical_usually_related_authorities"]==[]
    assert report["reviewed_usually_related_hold_count"]==1_536
    assert report["usually_related_candidate_count"]==0
    assert report["usually_related_candidates"]==[]
    assert report["shipped_character_count"]==2_632
    assert report["shipped_outfit_count"]==128
    assert report["character_collection_member_count"]==0
    assert report["outfit_collection_member_count"]==4
    assert report["legacy_character_association_owner_count"]==36
    assert report["legacy_character_association_count"]==286
    assert report["legacy_character_association_source_counts"]=={
        "aggregate local library cache":286,
    }
    assert report["legacy_character_association_status_counts"]=={
        "observed":286,
    }
    assert report["legacy_character_association_top_category_counts"]=={
        "Apparel":49,
        "Appearance":235,
        "Pose":2,
    }
    assert report["legacy_character_association_missing_target_count"]==0
    assert report["legacy_character_association_ambiguous_target_count"]==0
    assert report["legacy_character_association_missing_representative_count"]==0
    assert report["legacy_character_association_existing_member_count"]==0
    assert report["legacy_character_association_eligible_scope_count"]==284
    assert report["legacy_character_association_out_of_scope_count"]==2
    assert report["legacy_character_association_example_reference_count"]==0
    assert report["legacy_character_association_question_profile_count"]==11
    assert report["legacy_character_association_question_profile_row_count"]==59
    assert report["collection_suggestion_candidate_count"]==0
    assert report["collection_suggestion_candidates"]==[]
    assert report["related_collection_issue_count"]==0
    assert report["related_collection_issues"]==[]
    assert report["training_projection_audit_mode"]==(
        "report_only_no_caption_generation"
    )
    assert report["training_projection_image_scan_count"]==0
    assert report["training_projection_caption_render_count"]==0
    assert report["training_projection_write_count"]==0
    assert report["training_policy_record_count"]==42
    assert report["training_exact_restriction_count"]==15
    assert report["training_decision_memo_status"]==(
        "decision_memo_only_not_runtime_authority"
    )
    assert report["training_projection_class_count"]==10
    assert report["training_projection_candidate_effect_count"]==70
    assert report["training_projection_candidate_mode_counts"]=={
        "classify_policy":24,
        "conditional_projection":3,
        "exclude_from_consumer":43,
    }
    assert report["training_projection_review_hold_count"]==19
    assert report["training_projection_review_hold_family_count"]==7
    assert report["training_projection_review_hold_field_counts"]=={
        "Training Output":6,
        "Training Projection":13,
    }
    assert report["training_projection_review_hold_exact_policy_count"]==0
    assert report["training_projection_follow_up_count"]==4
    assert report["training_projection_issue_count"]==0
    assert report["training_projection_issues"]==[]
    assert report["categories_scanned"]==264
    assert report["canonical_category_base_count"]==98
    assert report["ambiguous_category_base_count"]==0
    assert report["missing_category_base_target_count"]==0
    assert report["category_base_candidate_count"]==43
    assert report["category_base_unchanged_target_count"]==31
    assert report["category_base_new_target_count"]==12
    assert report["change_count"]==6
    assert report["family_candidate_count"]==0
    assert elapsed<12.0
    assert {item["id"] for item in report["changes"]}=={
        "backlighting","light","sidelighting",
        "silver_hair","streaked_hair","teal_eyes",
    }
    assert all(item["authority"]=="review_required" for item in report["changes"])
    assert all(
        item["downstream_effects"][-1]
        =="Would not confirm a Tag on an image or rewrite Image Knowledge."
        for item in report["changes"]
    )
    assert all(
        not field.startswith("Also Means review:")
        for item in report["changes"] for field in item["fields"]
    )
    base_candidates=report["category_base_candidates"]
    assert len({item["category_id"] for item in base_candidates})==43
    assert {item["match_basis"] for item in base_candidates}<={
        "stable_id","exact_canonical_name","declared_alias",
    }
    assert all(item["authority"]=="review_required" for item in base_candidates)
    assert sum(item["effective_target_unchanged"] for item in base_candidates)==31
    canonical_alias_candidate=next(
        item for item in base_candidates
        if item["category_id"]=="see_through_clothing"
    )
    assert canonical_alias_candidate["candidate_tag_id"]=="see-through_clothes"
    assert canonical_alias_candidate["match_basis"]=="declared_alias"
    assert canonical_alias_candidate["effective_target_unchanged"] is False
    changed_target=next(
        item for item in base_candidates if item["category_id"]=="clothes_pull"
    )
    assert changed_target["candidate_tag_id"]=="clothes_pull"
    assert changed_target["match_basis"]=="stable_id"
    assert changed_target["effective_target_unchanged"] is False
    assert "review evidence only" in changed_target["before"]
    assert changed_target["direct_member_count"]==57
    assert changed_target["affected_direct_member_count"]==56
    assert changed_target["descendant_member_count"]==0
    assert changed_target["tag_specific_base_override_count"]==9
    assert all(
        "rewrite Image Knowledge" in item["downstream_effects"][-1]
        for item in base_candidates
    )
    dispositions=report["identity_review_dispositions"]
    assert len(dispositions)==140
    assert all(item["authority"]=="reviewed" for item in dispositions)
    assert all(item["reason"] for item in dispositions)
    assert all(item["before"] and item["after"] for item in dispositions)
    assert all(
        "Image Knowledge" in item["downstream_effects"][-1]
        for item in dispositions
    )
    semantic_candidates=report["semantic_candidates"]
    assert {
        (item["source_id"],item["target_id"])
        for item in semantic_candidates
    }=={
        ("backlighting","light"),
        ("sidelighting","light"),
        ("streaked_hair","foundation_hair"),
    }
    assert all(
        item["relationship_kind"]=="specificity"
        and item["authority"]=="review_required"
        and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in semantic_candidates
    )
    semantic_holds=report["semantic_review_holds"]
    assert len({
        (
            item["subject"],item["field"],tuple(item["candidates"]),
        )
        for item in semantic_holds
    })==3_711
    assert all(
        item["family"] and item["reason"]
        and item["authority"]=="reviewed_hold"
        and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in semantic_holds
    )
    overlaps=report["scoped_semantic_overlaps"]
    assert {item["source_id"] for item in overlaps}=={
        "absurdly_long_hair","very_long_hair","very_short_hair",
    }
    assert all(
        item["scopes"]==["any","same_character"]
        and item["authority"]=="reviewed"
        for item in overlaps
    )
    constraint_authorities=report["constraint_authorities"]
    assert len(constraint_authorities)==61
    assert sum(item["direct_pair_count"] for item in constraint_authorities)==240
    assert all(
        len(item["endpoints"])>=2
        and item["authority"]=="reviewed"
        and item["semantics"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in constraint_authorities
    )
    rule_shims=report["diagnostic_rule_shims"]
    assert len(rule_shims)==28
    assert len({item["id"] for item in rule_shims})==28
    assert len({item["relationship_id"] for item in rule_shims})==28
    assert all(
        item["projection_members_retired"] is True
        and item["relation"]=="mutually_exclusive"
        and item["authority"]=="canonical_relationship_shim"
        for item in rule_shims
    )
    constraint_holds=report["constraint_review_holds"]
    assert {item["subject"] for item in constraint_holds}=={
        "lowleg","dark persona","trigger discipline","hot","muted color",
        "dressing","damaged","cross-eyed","feral",
    }
    assert all(
        item["authority"]=="reviewed_hold"
        and item["reason"] and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in constraint_holds
    )
    role_families=report["canonical_modifier_role_families"]
    assert {
        item["family_id"]:item["active_value_count"]
        for item in role_families
    }=={
        "apparel_modifiers":1,
        "modifier_color":24,
        "length":2,
        "modifier_material":12,
        "modifier_pattern":99,
        "shapes":87,
        "size":2,
        "style_2":5,
    }
    assert all(
        item["active_value_count"]==item["category_backed_value_count"]
        and item["explicit_modifier_role_count"]==0
        for item in role_families
    )
    policy_families={
        item["family_id"]:item
        for item in report["canonical_modifier_policy_families"]
    }
    assert set(policy_families)=={
        "modifier_color","length","modifier_material","modifier_pattern",
        "modifier_size","modifier_state","size",
    }
    assert sum(
        item["active_allowed_dimension_count"]
        for item in policy_families.values()
    )==245
    assert sum(
        item["allowed_value_path_count"]
        for item in policy_families.values()
    )==1_648
    assert sum(
        item["modifier_value_count"]
        for item in policy_families.values()
    )==1_654
    compatibility_endpoints=report["modifier_value_compatibility_endpoints"]
    assert {
        (item["legacy_endpoint_id"],item["canonical_value_tag_id"])
        for item in compatibility_endpoints
    }=={
        ("blue","foundation_blue"),
        ("striped","foundation_striped"),
    }
    assert all(
        item["authority"]=="reviewed_exact_compatibility_resolution"
        and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in compatibility_endpoints
    )
    legacy_groups={
        item["legacy_family"]:item
        for item in report["legacy_modifier_family_groups"]
    }
    assert {
        family:(item["matched_candidate_count"],item["review_required_count"])
        for family,item in legacy_groups.items()
    }=={
        "color":(20,3),
        "material":(13,3),
        "pattern":(8,3),
        "size":(6,4),
        "state":(11,11),
    }
    modifier_candidates=report["modifier_role_candidates"]
    assert {item["tag_id"] for item in modifier_candidates}=={
        "blonde_hair","broken","burning","chainmail",
        "cream","cropped","dirty","floating","fur","gold","high-waist",
        "long","multicolored","paper","petite","rainbow","rolled_up",
        "see_through","short","tall","torn","transparent","two-tone","wet",
    }
    assert all(
        item["authority"]=="review_required"
        and item["before"] and item["after"]
        and len(item["source_fingerprint"])==64
        and [option["decision"] for option in item["review_options"]]==[
            "retain_modifier_role","change_family","keep_ordinary",
        ]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in modifier_candidates
    )
    association_families=report["legacy_character_association_families"]
    assert len(association_families)==36
    assert sum(item["evidence_count"] for item in association_families)==286
    assert sum(item["eligible_scope_count"] for item in association_families)==284
    assert sum(
        item["question_profile_evidence_count"]
        for item in association_families
    )==59
    assert all(
        item["authority"]=="legacy_ranked_evidence_only"
        and item["candidate_count"]==0
        and item["representative_tag_id"]==item["character_id"]
        for item in association_families
    )
    association_rows=report["legacy_character_association_evidence"]
    assert len(association_rows)==286
    assert {
        (item["character_id"],item["target_tag_id"])
        for item in association_rows if not item["eligible_collection_scope"]
    }=={
        ("marcille_donato","undressing"),
        ("tokino_sora","dress_pull"),
    }
    assert all(
        item["authority"]=="legacy_ranked_evidence_only"
        and item["representative_tag_id"]==item["character_id"]
        and item["target_tag_id"]
        and len(item["source_file_fingerprint"])==64
        and item["representative_examples"]==[]
        and item["blocking_reasons"]
        and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in association_rows
    )
    assert sum(
        item["current_question_profile_evidence"] for item in association_rows
    )==59
    training_classes={
        item["kind"]:item for item in report["training_projection_classes"]
    }
    assert {
        kind:(
            item["policy_mode"],item["decision_memo_current_state"],
            item["active_canonical_relationship_count"],
            item["review_candidate_count"],item["review_hold_count"],
        )
        for kind,item in training_classes.items()
    }=={
        "identity_alias":("canonicalize_identity","aligned",21_094,0,0),
        "category_base":("exclude_from_consumer","aligned",98,43,0),
        "specificity":("conditional_projection","partial",5_913,3,153),
        "entailment":("conditional_projection","gap",1_403,0,1_030),
        "advisory_association":(
            "exclude_from_consumer","aligned",0,0,1_536,
        ),
        "scoped_constraint":("enforce_constraint","partial",61,0,11),
        "modifier_role":("classify_policy","partial",0,24,0),
        "modifier_value":("conditional_projection","gap",1_654,0,0),
        "allowed_dimension":("classify_policy","gap",254,0,0),
        "associated_character":(
            "exclude_from_consumer","aligned",103,0,0,
        ),
    }
    assert all(
        item["policy_record_id"]
        and item["policy_failed_closed"] is False
        and item["current_runtime_behavior"]
        and item["accepted_candidate_effect"]
        and "Image Knowledge" in item["image_knowledge_effect"]
        for item in training_classes.values()
    )
    training_effects=report["training_projection_candidate_effects"]
    assert Counter(item["candidate_type"] for item in training_effects)=={
        "category_base":43,"specificity":3,"modifier_role":24,
    }
    assert {
        (item["source_id"],item["target_id"])
        for item in training_effects if item["candidate_type"]=="specificity"
    }=={
        ("backlighting","light"),
        ("sidelighting","light"),
        ("streaked_hair","foundation_hair"),
    }
    assert all(
        item["authority"]=="review_required"
        and item["before"] and item["after"]
        and item["training_before"] and item["training_after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in training_effects
    )
    training_holds=report["training_projection_review_holds"]
    assert {item["subject"] for item in training_holds}=={
        "black crop top","cloth","animal cutout","cat cutout",
        "heart cutout","sample watermark","explicit","on grass","teen",
        "young","young woman","missing limb","lewd","low quality",
        "striped","long","large","flaming weapon","glowing weapon",
    }
    assert all(
        item["subject_tag_id"]
        and item["authority"]=="reviewed_hold_not_runtime_policy"
        and item["exact_training_policy_record_id"]==""
        and item["exact_training_policy_mode"]==""
        and item["before"] and item["after"]
        and "Image Knowledge" in item["downstream_effects"][-1]
        for item in training_holds
    )
    assert {
        item["id"] for item in report["training_projection_follow_ups"]
    }=={
        "exact_training_hold_policy","entailment_projection",
        "modifier_projection","consumer_policy_handoff",
    }
    rows_by_family={}
    for item in association_rows:
        rows_by_family.setdefault(item["family"],[]).append(item)
    assert all(
        [item["rank_within_collection"] for item in rows]
        ==list(range(1,len(rows)+1))
        for rows in rows_by_family.values()
    )
    blockers=report["legacy_character_association_blocking_reason_counts"]
    assert blockers[
        "No representative image references are preserved."
    ]==286
    assert blockers[
        "The aggregate cache has no source fingerprint, capture time, or current local-library scope."
    ]==286
    assert blockers[
        "The aggregate does not separate character-wide evidence from outfit-specific evidence."
    ]==286
    assert blockers[
        "No durable accepted/rejected collection decision is attached to this observation."
    ]==286
    assert blockers[
        "The target is outside the Appearance, Apparel, or Style collection scope."
    ]==2
    assert _authority_bytes()==before
    assert not tuple((ROOT/"data"/"defaults").glob("__audit_no_user_*.json"))


def test_default_knowledge_audit_refuses_retired_apply_api_and_cli():
    module=_module()
    with pytest.raises(ValueError,match="Direct default-audit apply is retired"):
        module.audit(apply=True)

    before=_authority_bytes()
    result=subprocess.run(
        [sys.executable,str(SCRIPT),"--apply"],
        cwd=ROOT,capture_output=True,text=True,encoding="utf-8",
    )

    assert result.returncode==2
    assert "--apply is retired" in result.stderr
    assert _authority_bytes()==before

    report_result=subprocess.run(
        [
            sys.executable,str(SCRIPT),
            "--details","1",
        ],
        cwd=ROOT,capture_output=True,text=True,encoding="utf-8",
        env={**os.environ,"PYTHONIOENCODING":"cp1252"},
    )

    assert report_result.returncode==0
    assert '"legacy_character_association_count": 286' in report_result.stdout
    assert '"training_projection_candidate_effect_count": 70' in (
        report_result.stdout
    )
    assert "legacy_character_association_evidence:\n[" in report_result.stdout
    assert "training_projection_review_holds:\n[" in report_result.stdout
    assert "→" in report_result.stdout
    assert _authority_bytes()==before


def test_default_knowledge_audit_exposes_alias_to_canonical_name_collision(tmp_path):
    module=_module()
    database=module.TagDatabase(tmp_path/"tags.json")
    canonical=module.TagRecord(id="canonical",display="shared name",category="one")
    alias_owner=module.TagRecord(id="alias_owner",display="other",category="two")
    database.tags={canonical.id:canonical,alias_owner.id:alias_owner}
    database._rebuild_lookup()
    database.configure_alias_authority(
        {"shared name":("alias_owner",)},
        ("shared name",),
        alias_labels={"shared name":"Shared Name"},
    )

    collisions,missing_owner_count,identity_name_count=(
        module._identity_collisions(database)
    )

    assert missing_owner_count==0
    assert identity_name_count==2
    assert len(collisions)==1
    assert collisions[0]["name"]=="Shared Name"
    assert collisions[0]["authority"]=="review_required"
    assert collisions[0]["owners"]==[
        {
            "id":"alias_owner","tag":"other","category":"two",
            "ownership":"other_name",
        },
        {
            "id":"canonical","tag":"shared name","category":"one",
            "ownership":"canonical_name",
        },
    ]
