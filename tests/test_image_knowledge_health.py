from pathlib import Path

import pytest

from core import (
    AIEvidence,
    CharacterAnnotation,
    CharacterDatabase,
    CompletenessIssue,
    DEFAULT_EXPORT_PROFILE,
    ExportProfile,
    ImageKnowledgeCompleteness,
    ImageKnowledgeCompletenessService,
    ImageKnowledgeHealthService,
    ImageRecord,
    ImageWorkflowScoreComponent,
    ImageWorkflowScoreIssue,
    ImageWorkflowState,
    ImageWorkflowStateService,
    TagDatabase,
    TrainingReadinessService,
    builtin_export_profiles,
)
from core.image_knowledge_reconciliation import _fingerprint


def _prepared_record(path: Path) -> ImageRecord:
    path.write_bytes(b"synthetic image")
    record = ImageRecord(path)
    record.annotation.sdxl_tags = [
        "general",
        "1girl",
        "solo",
        "blue hair",
        "green eyes",
        "long hair",
        "black coat",
        "standing",
        "looking down",
        "indoors",
        "window",
        "night",
        "city lights",
        "blue lighting",
        "anime",
        "smile",
        "upper body",
        "portrait",
    ]
    record.annotation.global_tags = {
        "rating": ["general"],
        "subject_count": ["1girl", "solo"],
    }
    record.annotation.scene = {
        "action": ["standing", "looking down"],
        "setting": ["indoors", "window", "night"],
        "style": ["anime", "blue lighting"],
    }
    record.annotation.custom_groups = {
        "appearance": ["blue hair", "green eyes", "long hair"],
        "clothing": ["black coat"],
    }
    record.annotation.plain_language = [
        "A woman with blue hair stands beside a window at night.",
        "She wears a black coat beneath blue city lighting.",
        "The portrait shows her looking down with a quiet smile.",
        "The indoor scene includes a window and distant city lights.",
    ]
    record.annotation.review_status = "reviewed"
    record.modified = True
    record.save_sidecar(force=True)
    return record


class _UnavailableMetadata:
    @staticmethod
    def is_available() -> bool:
        return False


class _Metadata:
    def __init__(self, subjects):
        self.subjects = list(subjects)

    @staticmethod
    def is_available() -> bool:
        return True

    def read_embedded(self, _path):
        return {
            "tag_fields": {"Subject": list(self.subjects)},
            "standard_metadata": {"FileType": "PNG"},
        }


def test_workflow_state_cache_round_trip_is_versioned_and_lossless():
    state=ImageWorkflowState(
        key="problem",color="#dc2626",label="Problem",detail="Repair it",
        score=42,ready=False,issue_codes=("broken_record",),
        last_sdxl_ai_scan="2026-09-03T10:00:00Z",
        score_components=(ImageWorkflowScoreComponent("facts",18.5,40.0),),
        score_issues=(
            ImageWorkflowScoreIssue(
                "broken_record","Broken record",40.0,"facts","Repair the record",
            ),
        ),
        next_image_knowledge_action="Repair the record",
        training_export_health_state="needs_sync",
        training_export_issue_codes=("caption_stale",),
    )

    assert ImageWorkflowState.from_cache_dict(state.to_cache_dict())==state
    assert ImageWorkflowState.from_cache_dict({
        **state.to_cache_dict(),"version":state.CACHE_VERSION+1,
    }) is None
    assert ImageWorkflowState.from_cache_dict({
        **state.to_cache_dict(),"version":1,
    }) is None


def test_workflow_context_fingerprint_changes_with_shared_ignore_policy():
    first=ImageWorkflowStateService(
        ignored_plain_language=("Watermark text",),
    ).context_fingerprint()
    same=ImageWorkflowStateService(
        ignored_plain_language=(" watermark   text ",),
    ).context_fingerprint()
    changed=ImageWorkflowStateService(
        ignored_plain_language=("Different sentence",),
    ).context_fingerprint()

    assert first==same
    assert changed!=first


@pytest.mark.parametrize("decision", ["confirmed", "rejected", "deferred", "renamed"])
def test_resolved_identity_findings_do_not_leave_invisible_review_work(tmp_path, decision):
    from copy import deepcopy
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService

    record = _prepared_record(tmp_path / "resolved.png")
    knowledge = TagDatabase(tmp_path / "tags.json")
    hero = knowledge.add_known_tag("example hero", category="character")
    hero.aliases = ["hero alias"]
    knowledge._rebuild_lookup()
    record.annotation.source["candidate_findings"] = [{
        "kind": "tag", "value": "hero alias", "sources": ["TXT caption"],
    }]
    record.annotation.ai_evidence = [AIEvidence(
        id="scan", model_id="tagger", kind="sdxl_tags",
        tags=[{"tag": "hero alias"}], raw_output={"original": "hero alias"},
    )]
    if decision == "confirmed":
        record.annotation.sdxl_tags.append("example hero")
    elif decision == "rejected":
        record.annotation.source["rejected_tags"] = ["example hero"]
    elif decision == "renamed":
        record.annotation.sdxl_tags.append("old display")
        record.annotation.tag_identities["old display"] = hero.id
    else:
        ImageFindingDecisionService(record.annotation, knowledge=knowledge).defer((
            FindingDecisionTarget("tag", "example hero", ("TXT caption",)),
            FindingDecisionTarget("tag", "example hero", ("tagger",), ("scan",)),
        ))
    before = deepcopy(record.annotation.to_dict())
    state = ImageWorkflowStateService(knowledge=knowledge).assess_record(record)
    assert ImageWorkflowStateService(knowledge=knowledge)._pending_findings(record) == (False, False)
    assert "unresolved_evidence" not in state.issue_codes
    assert state.ready and state.score == 100
    assert record.annotation.to_dict() == before


@pytest.mark.parametrize("kind,value", [
    ("tag", "red scarf"), ("description", "A bright scarf hangs from the window."),
])
def test_source_decisions_resolve_each_source_without_hiding_other_sources(tmp_path, kind, value):
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService

    record = _prepared_record(tmp_path / "scoped.png")
    record.annotation.source["candidate_findings"] = [{
        "kind": kind, "value": value, "sources": ["TXT caption", "Image metadata"],
    }]
    decisions = ImageFindingDecisionService(record.annotation)
    decisions.defer((FindingDecisionTarget(kind, value, ("TXT caption",)),))
    service = ImageWorkflowStateService()
    pending = service.assess_record(record)
    assert service._pending_findings(record) == (False, True)
    assert not pending.ready
    assert pending.score == 92
    decisions.defer((FindingDecisionTarget(kind, value, ("Image metadata",)),))
    resolved = service.assess_record(record)
    assert service._pending_findings(record) == (False, False)
    assert resolved.ready and resolved.score == 100


@pytest.mark.parametrize("with_facts", [False, True])
def test_anonymous_subject_ownership_is_not_an_incomplete_identity(tmp_path, with_facts):
    from copy import deepcopy

    record = _prepared_record(tmp_path / "anonymous.png")
    record.annotation.characters = [CharacterAnnotation(
        slot=1, tags={"hair": ["blue hair"]} if with_facts else {},
    )]
    before = deepcopy(record.annotation.to_dict())
    state = ImageWorkflowStateService().assess_record(record)
    assert "unknown_character" not in state.issue_codes
    assert state.ready and state.score == 100
    assert record.annotation.to_dict() == before


def test_current_empty_source_findings_replace_stale_cached_completeness(tmp_path):
    from copy import deepcopy

    record = _prepared_record(tmp_path / "current.png")
    record.annotation.source["candidate_findings"] = [{
        "kind": "tag", "value": "red scarf", "sources": ["TXT caption"],
    }]
    before = deepcopy(record.annotation.to_dict())
    service = ImageWorkflowStateService()
    assert not service.assess_record(record).ready
    current = service.assess_record(record, derived_result={"candidate_findings": []})
    assert service._pending_findings(record, candidate_findings=[]) == (False, False)
    assert "unresolved_evidence" not in current.issue_codes
    assert current.ready and current.score == 100
    assert record.annotation.to_dict() == before


def test_different_source_decisions_can_resolve_the_same_description(tmp_path):
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService

    record = _prepared_record(tmp_path / "mixed-decisions.png")
    sentence = "A source describes bright blue window lighting."
    record.annotation.source.update({
        "source_fingerprints": {"txt": {"sha256": "a" * 64}},
        "candidate_findings": [{"kind": "description", "value": sentence,
                                "sources": ["TXT caption", "Image metadata"]}],
    })
    decisions = ImageFindingDecisionService(record.annotation)
    decisions.mark_used_as_edited((FindingDecisionTarget(
        "description", sentence, ("TXT caption",),
        source_fingerprint=decisions.source_fingerprint("TXT caption"),
    ),))
    decisions.defer((FindingDecisionTarget("description", sentence, ("Image metadata",)),))
    assert ImageWorkflowStateService().assess_record(record).ready
    record.annotation.source["source_fingerprints"]["txt"]["sha256"] = "b" * 64
    assert not ImageWorkflowStateService().assess_record(record).ready


def test_stored_identity_does_not_confirm_a_different_tag_reusing_its_old_name(tmp_path):
    record = _prepared_record(tmp_path / "reused-name.png")
    knowledge = TagDatabase(tmp_path / "tags.json")
    original = knowledge.add_known_tag("renamed hero", category="character")
    other = knowledge.add_known_tag("old name", category="character")
    other.aliases = ["different hero"]
    knowledge._rebuild_lookup()
    record.annotation.sdxl_tags.append("old name")
    record.annotation.tag_identities["old name"] = original.id
    record.annotation.source["candidate_findings"] = [{
        "kind": "tag", "value": "different hero", "sources": ["TXT caption"],
    }]
    service = ImageWorkflowStateService(knowledge=knowledge)
    assert service._pending_findings(record) == (False, True)
    state = service.assess_record(record)
    assert not state.ready and state.score == 92


def test_ai_edited_wording_is_resolved_only_for_the_reviewed_observation(tmp_path):
    from core.image_fact_decisions import FindingDecisionTarget, ImageFindingDecisionService

    record = _prepared_record(tmp_path / "edited-ai.png")
    sentence = "An original observation describes the window lighting."
    record.annotation.ai_evidence = [AIEvidence(
        id="scan", model_id="captioner", kind="plain_language", plain_language=sentence,
    )]
    decisions = ImageFindingDecisionService(record.annotation)
    decisions.mark_used_as_edited((FindingDecisionTarget(
        "description", sentence, ("captioner",), ("scan",),
    ),))
    state = ImageWorkflowStateService().assess_record(record)
    assert state.ready and state.score == 100
    record.annotation.ai_evidence.append(AIEvidence(
        id="new-scan", model_id="captioner", kind="plain_language", plain_language=sentence,
    ))
    assert not ImageWorkflowStateService().assess_record(record).ready


def test_optional_outputs_do_not_lower_image_knowledge_completeness(tmp_path):
    record = _prepared_record(tmp_path / "sample.png")
    service = ImageKnowledgeCompletenessService()

    without_outputs = service.assess(record.image_path)
    record.export_caption(profile=DEFAULT_EXPORT_PROFILE)
    with_training_txt = service.assess(record.image_path)

    assert without_outputs.score == with_training_txt.score
    assert without_outputs.ready == with_training_txt.ready
    assert {component.name for component in without_outputs.components} == {
        "authoritative_record",
        "review_resolution",
    }
    assert not {
        "missing_txt",
        "missing_txt_source",
        "metadata_not_assessed",
        "metadata_health_not_assessed",
    } & {issue.code for issue in without_outputs.issues}


def test_completeness_counts_only_actionable_findings_and_real_tag_groups(
    tmp_path,
):
    from core import AIEvidence,TagDatabase

    knowledge=TagDatabase(tmp_path/"tags.json")
    categories=("rating","identity","appearance","action","setting")
    tags=[]
    for index in range(15):
        value="sensitive" if index==0 else f"tag {index}"
        knowledge.add_known_tag(value,category=categories[index%len(categories)])
        tags.append(value)
    image=tmp_path/"complete.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=tags
    record.annotation.plain_language=[
        "A blue creature is held carefully by two human hands.",
        "Its face has bright eyes and a small closed-mouth expression.",
        "The paws have visible pads beneath darker colored fur.",
        "A softly blurred indoor room appears in the background.",
    ]
    record.annotation.source.update({
        "rejected_tags":["ignored tag"],
        "candidate_findings":[
            *(
                {"kind":"ambiguous","value":f"raw fragment {index}"}
                for index in range(4)
            ),
            {"kind":"tag","value":"ignored tag","sources":["TXT caption"]},
        ],
    })
    record.annotation.ai_evidence=[
        AIEvidence(
            id="tags",kind="sdxl_tags",model_id="tagger",
            tags=[{"tag":tags[1]},{"tag":"ignored tag"}],
        ),
        AIEvidence(
            id="description",kind="plain_language",model_id="captioner",
            plain_language=record.annotation.plain_language[0],
        ),
    ]
    record.modified=True; record.save_sidecar(force=True)

    report=ImageKnowledgeCompletenessService(knowledge=knowledge).assess(image)
    codes={issue.code for issue in report.issues}

    assert report.ready
    assert "typed_boundary_review" not in codes
    assert "unresolved_evidence" not in codes
    assert "low_tag_diversity" not in codes
    assert report.score==100
    assert codes==set()


def test_complete_unreviewed_record_is_ready_without_claiming_human_review(
    tmp_path,
):
    record=_prepared_record(tmp_path/"automation-ready.png")
    record.annotation.review_status="needs_review"
    record.modified=True; record.save_sidecar(force=True)

    state=ImageWorkflowStateService().assess(record.image_path)

    assert state.ready
    assert state.key=="reviewed"
    assert state.label=="Image Knowledge complete"
    assert state.score==100
    assert "review_pending" not in state.issue_codes
    assert state.detail == "Image Knowledge complete."
    assert ImageRecord(record.image_path).annotation.review_status=="needs_review"


def test_training_export_health_is_exact_profile_specific_and_reproducible(tmp_path):
    record = _prepared_record(tmp_path / "sample.png")
    record.export_caption(profile=DEFAULT_EXPORT_PROFILE)
    service = ImageKnowledgeHealthService(metadata=_UnavailableMetadata())

    current = service.assess(
        record.image_path,
        profile=DEFAULT_EXPORT_PROFILE,
        include_metadata=False,
    )
    tags_only = next(
        profile
        for profile in builtin_export_profiles()
        if profile.profile_id == "collectigen.sdxl.tags-only"
    )
    different = service.assess(
        record.image_path,
        profile=tags_only,
        include_metadata=False,
    )

    assert current.training_export.state == "current"
    assert current.training_export.current
    assert current.training_export.reproducible
    assert current.training_export.verified
    assert different.training_export.state == "stale"
    assert not different.training_export.current
    assert (
        different.training_export.profile_id
        == "collectigen.sdxl.tags-only"
    )
    assert current.completeness.score == different.completeness.score


def test_selected_profile_readiness_stays_separate_across_projection_shapes(tmp_path):
    record = _prepared_record(tmp_path / "profiles.png")
    service = TrainingReadinessService()
    tags_only = next(
        profile for profile in builtin_export_profiles()
        if profile.profile_id == "collectigen.sdxl.tags-only"
    )
    descriptions_only = ExportProfile(
        name="Descriptions only",profile_id="synthetic.descriptions-only",
        include_character_names=False,include_character_tags=False,
        include_outfit_names=False,include_outfit_tags=False,
        include_outfit_prose=False,include_object_identities=False,
        include_object_tags=False,include_global=False,include_scene=False,
        include_contexts=False,include_sdxl=False,include_uncategorized=False,
        include_custom_groups=False,include_plain_language=True,
    )
    empty = ExportProfile(
        name="Empty",profile_id="synthetic.empty",
        include_character_names=False,include_character_tags=False,
        include_outfit_names=False,include_outfit_tags=False,
        include_outfit_prose=False,include_object_identities=False,
        include_object_tags=False,include_global=False,include_scene=False,
        include_contexts=False,include_sdxl=False,include_uncategorized=False,
        include_custom_groups=False,include_plain_language=False,
    )

    reports = {
        "combined": service.assess(record.image_path,DEFAULT_EXPORT_PROFILE),
        "tags": service.assess(record.image_path,tags_only),
        "descriptions": service.assess(record.image_path,descriptions_only),
        "empty": service.assess(record.image_path,empty),
    }

    assert {report.score for report in reports.values()} == {
        reports["combined"].completeness.score
    }
    assert all(reports[key].ready for key in ("combined","tags","descriptions"))
    assert not reports["empty"].ready
    assert {
        issue.code for issue in reports["empty"].issues
        if issue.component == "selected_export"
    } == {"empty_export"}


def test_rating_exclusion_is_selected_profile_not_image_knowledge(tmp_path):
    record = _prepared_record(tmp_path / "rating-excluded.png")
    record.annotation.sdxl_tags.append("explicit")
    record.modified = True
    record.save_sidecar(force=True)
    profile = ExportProfile(maximum_content_rating="general")
    report = TrainingReadinessService(
        knowledge=TagDatabase(tmp_path / "tags.json"),
    ).assess(record.image_path,profile)

    assert report.completeness.ready
    assert not report.ready
    issue = next(item for item in report.issues if item.code == "rating_excluded")
    assert issue.component == "selected_export"


def test_metadata_backup_health_uses_only_the_managed_subject_field(tmp_path):
    record = _prepared_record(tmp_path / "sample.png")
    expected = record.annotation.all_structured_tags()
    partial_service = ImageKnowledgeHealthService(
        metadata=_Metadata(expected[:3])
    )
    partial = partial_service.assess(
        record.image_path,
        include_metadata=True,
    )

    assert partial.metadata_backup.state == "partial"
    assert partial.metadata_backup.missing_tags > 0
    assert partial.metadata_backup.backed_up_tags == 3

    reloaded = ImageRecord(record.image_path)
    reloaded.annotation.projection_state["metadata"] = {
        "status": "verified",
        "projection_fingerprint": _fingerprint(record.image_path),
    }
    reloaded.modified = True
    reloaded.save_sidecar(force=True)
    complete_service = ImageKnowledgeHealthService(
        metadata=_Metadata(expected)
    )
    complete = complete_service.assess(
        record.image_path,
        include_metadata=True,
    )

    assert complete.metadata_backup.state == "current"
    assert complete.metadata_backup.complete
    assert complete.metadata_backup.verified
    assert complete.metadata_backup.current


def test_unavailable_metadata_is_separate_from_completeness(tmp_path):
    record = _prepared_record(tmp_path / "sample.png")
    health = ImageKnowledgeHealthService(
        metadata=_UnavailableMetadata()
    ).assess(record.image_path)

    assert health.metadata_backup.state == "unavailable"
    assert health.completeness.ready
    assert "unchanged" in health.metadata_backup.detail


def test_workflow_state_keeps_output_health_out_of_completeness(tmp_path):
    record = _prepared_record(tmp_path / "sample.png")
    record.export_caption(profile=DEFAULT_EXPORT_PROFILE)
    service = ImageWorkflowStateService()

    current = service.assess(record.image_path)
    score = current.score
    record.caption_path.unlink()
    missing = service.assess(record.image_path)

    assert current.training_export_health_state == "current"
    assert missing.training_export_health_state == "missing"
    assert missing.training_export_issue_codes == ("missing_training_export",)
    assert current.score == missing.score == score
    assert {component.key for component in current.score_components} == {
        "authoritative_record",
        "review_resolution",
    }
    assert "missing_training_export" not in missing.issue_codes


@pytest.mark.parametrize("state",("missing","unreadable"))
def test_missing_or_unreadable_training_txt_does_not_project(
    tmp_path,monkeypatch,state,
):
    record=_prepared_record(tmp_path/"sample.png")
    if state=="unreadable":
        record.caption_path.mkdir()
    profile=ExportProfile(apply_automation_rules=False)

    def unexpected_project(*_args,**_kwargs):
        raise AssertionError("optional output cannot require a projection yet")

    monkeypatch.setattr(profile,"project",unexpected_project)
    health=ImageKnowledgeHealthService().assess_training_export(record,profile)

    assert health.state==state
    assert {issue.code for issue in health.issues}=={
        f"{state}_training_export"
    }


@pytest.mark.parametrize("empty_projection",(False,True))
def test_supplied_training_projection_preserves_output_health(
    tmp_path,monkeypatch,empty_projection,
):
    record=_prepared_record(tmp_path/"sample.png")
    profile=(
        ExportProfile(
            include_character_names=False,include_character_tags=False,
            include_outfit_names=False,include_outfit_tags=False,
            include_outfit_prose=False,include_object_identities=False,
            include_object_tags=False,include_global=False,include_scene=False,
            include_contexts=False,include_sdxl=False,include_uncategorized=False,
            include_custom_groups=False,include_plain_language=False,
            apply_automation_rules=False,
        )
        if empty_projection else ExportProfile(apply_automation_rules=False)
    )
    if empty_projection:
        record.caption_path.write_text("",encoding="utf-8")
    else:
        record.export_caption(profile=profile)
    loaded=ImageRecord(record.image_path)
    projection=profile.project(loaded.annotation)
    service=ImageKnowledgeHealthService()
    expected=service.assess_training_export(loaded,profile)

    def unexpected_project(*_args,**_kwargs):
        raise AssertionError("the exact request-local projection was supplied")

    monkeypatch.setattr(profile,"project",unexpected_project)
    actual=service.assess_training_export(
        loaded,profile,caption_projection=projection,
    )

    assert (projection.render(profile.separator)=="") is empty_projection
    assert actual==expected


def test_readiness_without_output_health_does_not_project(tmp_path,monkeypatch):
    record=_prepared_record(tmp_path/"sample.png")
    profile=ExportProfile(apply_automation_rules=False)

    def unexpected_project(*_args,**_kwargs):
        raise AssertionError("disabled output health cannot require a projection")

    monkeypatch.setattr(profile,"project",unexpected_project)
    readiness=TrainingReadinessService().assess_record(
        record,profile,include_metadata=False,include_output_health=False,
    )

    assert readiness.export_preview==""
    assert readiness.training_export_health is None
    assert readiness.metadata_backup_health is None


def test_ingest_workflow_state_reuses_loaded_record_and_skips_output_health(
    tmp_path,monkeypatch,
):
    record=_prepared_record(tmp_path/"sample.png")
    record.export_caption(profile=DEFAULT_EXPORT_PROFILE)
    loaded=ImageRecord(record.image_path)
    service=ImageWorkflowStateService()

    def unexpected_reopen(*_args,**_kwargs):
        raise AssertionError("the loaded Image Knowledge record was reopened")

    monkeypatch.setattr(
        "core.image_workflow_state.ImageRecord",unexpected_reopen,
    )
    state=service.assess_record(loaded,include_output_health=False)

    assert state.key=="reviewed"
    assert state.training_export_health_state==""
    assert state.metadata_backup_health_state==""


def test_ingest_workflow_state_uses_current_derived_findings(tmp_path):
    record=_prepared_record(tmp_path/"sample.png")
    loaded=ImageRecord(record.image_path)
    loaded.annotation.source["candidate_findings"]=[]
    derived={
        "candidate_findings":[{
            "kind":"tag","value":"red scarf","sources":["TXT caption"],
        }],
        "automatic_rule_state":{"conflict_rules":{"matches":[]}},
    }

    state=ImageWorkflowStateService().assess_record(
        loaded,include_output_health=False,derived_result=derived,
    )

    assert state.key=="review"
    assert "pending source" in state.next_image_knowledge_action.casefold()
    assert state.score==92
    assert "unresolved_evidence" in state.issue_codes


def test_workflow_state_blocks_ready_when_canonical_tag_conflict_is_open(tmp_path):
    record = _prepared_record(tmp_path / "conflict.png")
    record.annotation.sdxl_tags.extend(["short hair", "absurdly long hair"])
    record.modified = True
    record.save_sidecar(force=True)
    service = ImageWorkflowStateService()

    conflicted = service.assess(record.image_path)

    assert conflicted.key == "review", conflicted.detail
    assert conflicted.label == "Needs fact review"
    assert conflicted.issue_codes == ("canonical_tag_conflict",)
    assert "Contrary Hair Lengths" in conflicted.detail
    assert conflicted.score > 0
    assert conflicted.score_components
    assert not conflicted.ready

    record.annotation.source["accepted_conflict_rules"] = [
        "hair_length_same_character"
    ]
    record.modified = True
    record.save_sidecar(force=True)

    accepted = service.assess(record.image_path)
    assert "canonical_tag_conflict" not in accepted.issue_codes


def test_workflow_state_exception_clears_only_its_exact_conflict_rule(tmp_path):
    record = _prepared_record(tmp_path / "conflicts.png")
    record.annotation.sdxl_tags.extend([
        "short hair", "absurdly long hair", "explicit",
    ])
    record.annotation.source["accepted_conflict_rules"] = [
        "hair_length_same_character"
    ]
    record.modified = True
    record.save_sidecar(force=True)

    state = ImageWorkflowStateService().assess(record.image_path)

    assert state.issue_codes == ("canonical_tag_conflict",)
    assert "Contrary Content Ratings" in state.detail
    assert "Conflicting hair lengths" not in state.detail


def test_soft_tag_target_keeps_the_calculated_complete_state(tmp_path):
    record = _prepared_record(tmp_path / "soft-target.png")
    # The structured groups contain fourteen useful general-case Tags, one
    # below the contextual saturation target. This used to short-circuit the
    # shared workflow state to score zero.
    record.annotation.sdxl_tags = []
    record.modified = True
    record.save_sidecar(force=True)

    state = ImageWorkflowStateService().assess(record.image_path)

    assert state.score >= 70
    assert state.ready
    assert state.label == "Image Knowledge complete"
    assert "thin_tag_coverage" in state.issue_codes
    assert state.score_components


def test_raw_ambiguous_source_evidence_is_not_actionable_readiness_work(tmp_path):
    record = _prepared_record(tmp_path / "ambiguous.png")
    record.annotation.source["candidate_findings"] = [
        {"kind": "ambiguous", "value": "raw unsupported fragment"},
    ]
    record.modified = True
    record.save_sidecar(force=True)

    state = ImageWorkflowStateService().assess(record.image_path)

    assert state.ready
    assert state.label == "Image Knowledge complete"
    assert "unresolved_evidence" not in state.issue_codes


def test_actionable_ai_finding_keeps_score_and_routes_fact_review(tmp_path):
    record = _prepared_record(tmp_path / "ai-review.png")
    record.annotation.ai_evidence = [
        AIEvidence(
            id="pending-ai", kind="sdxl_tags", model_id="synthetic-tagger",
            tags=[{"tag": "red scarf", "confidence": 0.91}],
        ),
    ]
    record.modified = True
    record.save_sidecar(force=True)

    state = ImageWorkflowStateService().assess(record.image_path)

    assert state.key == "ai"
    assert state.label == "Needs fact review"
    assert not state.ready
    assert state.score > 0
    assert state.score_components
    assert "unresolved_evidence" in state.issue_codes


def test_prepare_review_scope_keeps_deferral_visible_until_final_decision(tmp_path):
    record = _prepared_record(tmp_path / "deferred-ai.png")
    evidence = AIEvidence(
        id="deferred-ai", kind="sdxl_tags", model_id="synthetic-tagger",
        tags=[{"tag": "red scarf", "confidence": 0.91}],
    )
    record.annotation.ai_evidence = [evidence]
    record.modified = True
    record.save_sidecar(force=True)
    service = ImageWorkflowStateService()

    assert service.has_review_findings(record.image_path)

    evidence.decisions["red scarf"] = "dismissed"
    record.modified = True
    record.save_sidecar(force=True)
    assert not service.has_review_findings(record.image_path)
    assert service.has_review_findings(
        record.image_path, include_deferred=True,
    )

    evidence.decisions["red scarf"] = "accepted"
    record.modified = True
    record.save_sidecar(force=True)
    assert not service.has_review_findings(
        record.image_path, include_deferred=True,
    )


def test_ignored_description_is_not_returned_as_pending_work(tmp_path):
    ignored = "A recurring boilerplate sentence describes the image."
    record = _prepared_record(tmp_path / "ignored-description.png")
    record.annotation.ai_evidence = [
        AIEvidence(
            id="ignored-ai", kind="plain_language", model_id="synthetic-captioner",
            plain_language=ignored,
        ),
    ]
    record.modified = True
    record.save_sidecar(force=True)

    state = ImageWorkflowStateService(
        ignored_plain_language=(ignored,),
    ).assess(record.image_path)

    assert state.ready
    assert state.label == "Image Knowledge complete"
    assert "unresolved_evidence" not in state.issue_codes


def test_ai_history_is_reported_by_kind_without_controlling_completeness(tmp_path):
    record = _prepared_record(tmp_path / "ai-history.png")
    service = ImageWorkflowStateService()

    no_ai = service.assess(record.image_path)
    assert no_ai.ready
    assert no_ai.last_sdxl_ai_scan == ""
    assert no_ai.last_plain_language_ai_scan == ""

    tag_evidence = AIEvidence(
        id="tag-history",kind="sdxl_tags",model_id="synthetic-tagger",
        tags=[{"tag":"blue hair","confidence":0.95}],
    )
    tag_evidence.decisions["blue hair"] = "accepted"
    record.annotation.ai_evidence = [tag_evidence]
    record.modified = True
    record.save_sidecar(force=True)
    one_kind = service.assess(record.image_path)
    assert one_kind.ready
    assert one_kind.last_sdxl_ai_scan
    assert one_kind.last_plain_language_ai_scan == ""

    prose_evidence = AIEvidence(
        id="prose-history",kind="plain_language",
        model_id="synthetic-captioner",
        plain_language="A blue-haired woman stands beside the window.",
    )
    prose_evidence.decisions["plain_language"] = "accepted"
    record.annotation.ai_evidence.append(prose_evidence)
    record.modified = True
    record.save_sidecar(force=True)
    both_kinds = service.assess(record.image_path)
    assert both_kinds.ready
    assert both_kinds.last_sdxl_ai_scan
    assert both_kinds.last_plain_language_ai_scan


def test_unknown_outfit_routes_to_fact_review_without_erasing_score(tmp_path):
    record = _prepared_record(tmp_path / "unknown-outfit.png")
    record.annotation.characters = [
        CharacterAnnotation(
            slot=1, role="person", outfit_ids=["missing-outfit"],
        ),
    ]
    record.modified = True
    record.save_sidecar(force=True)
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()

    state = ImageWorkflowStateService(characters=characters).assess(
        record.image_path
    )

    assert state.key == "review"
    assert state.label == "Needs fact review"
    assert "unknown_outfit" in state.issue_codes
    assert state.score > 0
    assert not state.ready


@pytest.mark.parametrize(
    ("tags", "character_count", "expected"),
    [
        (("general", "simple background"), 0, "simple"),
        (("general", "blue object"), 0, "general"),
        (("general", "blue object"), 1, "character"),
        (("general", "product photography"), 0, "product"),
        (("general", "landscape"), 0, "landscape"),
        (("general", "blue object"), 2, "multi_subject"),
        (("general", "complex scene"), 0, "complex"),
    ],
)
def test_automatic_completeness_case_classification(
    tmp_path, tags, character_count, expected,
):
    image = tmp_path / f"{expected}.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.characters = [
        CharacterAnnotation(slot=index + 1, role="person")
        for index in range(character_count)
    ]

    assert (
        ImageKnowledgeCompletenessService._detect_case(record, list(tags))
        == expected
    )


@pytest.mark.parametrize(
    ("score", "expected"), ((69, False), (70, True), (100, True)),
)
def test_completeness_ready_score_boundaries(score, expected):
    completeness = ImageKnowledgeCompleteness(
        Path("synthetic.png"), score, "general", 15, 1, 15, 4,
    )

    assert completeness.ready is expected


def test_high_integrity_issue_blocks_even_a_100_score():
    completeness = ImageKnowledgeCompleteness(
        Path("synthetic.png"), 100, "general", 15, 1, 15, 4,
        issues=[CompletenessIssue(
            "synthetic_problem", "Synthetic integrity problem", "high", 0,
            "Resolve it.", "authoritative_record",
        )],
    )

    assert not completeness.ready


@pytest.mark.parametrize("gap,expected", [
    ("", (True, True)),
    ("missing_tags", (False, True)),
    ("thin_tag_coverage", (False, True)),
    ("low_tag_diversity", (False, True)),
    ("canonical_tag_conflict", (False, True)),
    ("missing_description", (True, False)),
    ("thin_description", (True, False)),
    ("typed_boundary_review", (False, False)),
    ("typed_tag_boundary_review", (False, True)),
    ("typed_description_boundary_review", (True, False)),
    ("unresolved_evidence", (True, True)),
    ("missing_training_export", (True, True)),
])
def test_saved_coverage_is_independent_by_kind_and_separate_from_review(gap, expected):
    from core.image_workflow_state import image_knowledge_coverage
    state=ImageWorkflowState(
        "review", "yellow", "Review", "Pending review", 80, False,
        issue_codes=(gap,) if gap else (),
        score_components=(ImageWorkflowScoreComponent("authoritative_record",60,70),),
        score_issues=(ImageWorkflowScoreIssue(gap,"Specific gap",1,"authoritative_record","Repair"),) if gap else (),
    )
    coverage=image_knowledge_coverage(state)
    assert (coverage.tags,coverage.descriptions)==expected
    restored=ImageWorkflowState.from_cache_dict(state.to_cache_dict())
    if gap=="typed_boundary_review":
        assert restored is None  # Aggregate legacy findings need reassessment.
        return
    assert image_knowledge_coverage(restored)==coverage


def test_saved_coverage_uses_confirmed_description_baseline_not_scan_history(tmp_path):
    from core.image_workflow_state import image_knowledge_coverage
    record=_prepared_record(tmp_path/"coverage.png")
    service=ImageWorkflowStateService()
    before=service.assess_record(record,include_output_health=False)
    assert image_knowledge_coverage(before).descriptions is True
    assert before.last_plain_language_ai_scan==""
    record.annotation.plain_language=record.annotation.plain_language[:1]
    record.annotation.source["ai_analysis_runs"]={"synthetic":{
        "kind":"plain_language","status":"complete","completed_at":"2026-09-08T10:00:00+00:00",
    }}
    thin=service.assess_record(record,include_output_health=False)
    assert thin.last_plain_language_ai_scan
    assert image_knowledge_coverage(thin).descriptions is False
    assert "thin_description" in thin.issue_codes
    unknown=image_knowledge_coverage(None)
    assert unknown.tags is None and unknown.descriptions is None


def test_description_scan_history_survives_saved_description_and_restart(tmp_path):
    from core.dataset_index import DatasetIndex
    from core.image_workflow_state import image_knowledge_coverage
    record=_prepared_record(tmp_path/"restart.png")
    timestamp="2026-09-08T10:00:00+00:00"
    record.annotation.source["ai_analysis_runs"]={"synthetic":{
        "kind":"plain_language","status":"complete","completed_at":timestamp,
    }}
    record.modified=True; record.save_sidecar(force=True)
    service=ImageWorkflowStateService()
    state=service.assess(record.image_path,include_output_health=False)
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(record.image_path,record.annotation.all_structured_tags())
    index.record_workflow_states({record.image_path:state.to_cache_dict()},context_fingerprint="synthetic")
    restarted=DatasetIndex(tmp_path,tmp_path/"cache")
    payload=restarted.validated_workflow_states([record.image_path],context_fingerprint="synthetic")[record.image_path]
    restored=ImageWorkflowState.from_cache_dict(payload)
    assert restored.last_plain_language_ai_scan==timestamp
    assert image_knowledge_coverage(restored).descriptions is True
    loaded=ImageRecord(record.image_path)
    loaded.annotation.plain_language.append("Soft shadows fall across the surrounding walls.")
    loaded.modified=True; loaded.save_sidecar(force=True)
    assert not restarted.validated_workflow_states([record.image_path],context_fingerprint="synthetic")
    fresh=service.assess(record.image_path,include_output_health=False)
    assert fresh.last_plain_language_ai_scan==timestamp
    assert image_knowledge_coverage(fresh).descriptions is True


def test_coverage_status_and_saved_presence_survive_cache_without_inventing_empty(tmp_path):
    from dataclasses import replace
    from core.image_workflow_state import image_knowledge_coverage
    record=_prepared_record(tmp_path/"presence.png")
    record.annotation.plain_language=["short"]
    service=ImageWorkflowStateService()
    state=service.assess_record(record,include_output_health=False)
    coverage=image_knowledge_coverage(state)
    assert coverage.descriptions is False
    assert coverage.descriptions_stored is True
    assert state.has_saved_tags is True
    restored=ImageWorkflowState.from_cache_dict(state.to_cache_dict())
    assert image_knowledge_coverage(restored)==coverage
    payload=state.to_cache_dict()
    payload.pop("has_saved_tags"); payload.pop("has_saved_descriptions")
    legacy=ImageWorkflowState.from_cache_dict(payload)
    assert legacy is not None
    assert image_knowledge_coverage(legacy).descriptions_stored is None
    record.annotation.plain_language=[]
    empty=service.assess_record(record,include_output_health=False)
    assert image_knowledge_coverage(empty).descriptions_stored is False
    pending=replace(state,key="ai",color="yellow",issue_codes=("unresolved_evidence",))
    assert image_knowledge_coverage(pending).review_pending
    problem=replace(pending,key="problem",color="red")
    assert image_knowledge_coverage(problem).problem
    assert image_knowledge_coverage(problem).review_pending


@pytest.mark.parametrize("kind", ["tag", "description"])
@pytest.mark.parametrize("source", ["ai", "import"])
def test_pending_coverage_tracks_actionable_kind_and_cache(tmp_path, kind, source):
    from copy import deepcopy
    from core.image_workflow_state import image_knowledge_coverage
    record = _prepared_record(tmp_path / "typed-pending.png")
    value = "red scarf" if kind == "tag" else "A red scarf hangs from the window frame."
    if source == "import":
        record.annotation.source["candidate_findings"] = [
            {"kind": kind, "value": value, "sources": ["TXT caption"]},
        ]
    else:
        record.annotation.ai_evidence = [AIEvidence(
            id="typed-scan", model_id="synthetic-model",
            kind="sdxl_tags" if kind == "tag" else "plain_language",
            tags=[{"tag": value}] if kind == "tag" else [],
            plain_language=value if kind == "description" else "",
        )]
    before = deepcopy(record.annotation.to_dict())
    state = ImageWorkflowStateService().assess_record(record, include_output_health=False)
    coverage = image_knowledge_coverage(state)
    assert (coverage.tags_pending, coverage.descriptions_pending) == (kind == "tag", kind == "description")
    assert image_knowledge_coverage(ImageWorkflowState.from_cache_dict(state.to_cache_dict())) == coverage
    assert record.annotation.to_dict() == before
    payload = state.to_cache_dict()
    payload.pop("has_pending_tags"); payload.pop("has_pending_descriptions")
    legacy = image_knowledge_coverage(ImageWorkflowState.from_cache_dict(payload))
    assert legacy.tags_pending is None and legacy.descriptions_pending is None
    if source == "import":
        record.annotation.source["candidate_findings"] = []
    else:
        record.annotation.ai_evidence[0].decisions[value if kind == "tag" else "plain_language"] = "rejected"
    resolved = image_knowledge_coverage(ImageWorkflowStateService().assess_record(record, include_output_health=False))
    assert not resolved.tags_pending and not resolved.descriptions_pending


def test_pending_only_record_has_empty_description_coverage(tmp_path):
    from core.image_workflow_state import image_knowledge_coverage
    path = tmp_path / "empty-authority.png"
    path.write_bytes(b"synthetic")
    record = ImageRecord(path)
    record.annotation.source["candidate_findings"] = [
        {"kind": "tag", "value": "red scarf", "sources": ["TXT caption"]},
    ]
    record.modified = True
    record.save_sidecar(force=True)
    coverage = image_knowledge_coverage(ImageWorkflowStateService().assess_record(record, include_output_health=False))
    assert coverage.tags_pending is True and coverage.descriptions_pending is False
    assert coverage.tags_stored is False and coverage.descriptions_stored is False
    assert coverage.tags_problem is False and coverage.descriptions_problem is False


@pytest.mark.parametrize("descriptions", [[], ["   "], ["A detailed image."]])
def test_missing_useful_description_stays_partial_despite_high_score(tmp_path, descriptions):
    from copy import deepcopy
    from core.image_workflow_state import image_preparation_stage, image_knowledge_coverage

    record = _prepared_record(tmp_path / "description-gap.png")
    record.annotation.plain_language = descriptions
    before = deepcopy(record.annotation.to_dict())
    service = ImageWorkflowStateService()
    state = service.assess_record(record, include_output_health=False)
    assert state.score >= 70
    assert not state.ready
    assert (state.key, state.color) == ("incomplete", "orange")
    assert "missing_description" in state.issue_codes
    assert image_preparation_stage(state, has_record=True) == "partial"
    assert image_knowledge_coverage(state).descriptions is False
    assert "Description" in state.next_image_knowledge_action
    assert record.annotation.to_dict() == before
    legacy={**state.to_cache_dict(),"version":2,"key":"reviewed","color":"green",
            "label":"Image Knowledge complete","detail":"Image Knowledge complete.","ready":True}
    assert ImageWorkflowState.from_cache_dict(legacy)==state
    assert legacy["ready"] is True  # Adaptation must not mutate the saved payload.
    restored = ImageWorkflowState.from_cache_dict(state.to_cache_dict())
    assert image_preparation_stage(restored, has_record=True) == "partial"

    record.annotation.plain_language = ["A woman stands beside a window at night."]
    complete = service.assess_record(record, include_output_health=False)
    assert complete.ready
    assert image_preparation_stage(complete, has_record=True) == "complete"


@pytest.mark.parametrize("with_description", [False, True])
def test_missing_tags_are_a_preparation_gap_not_red_image_data_problem(tmp_path, with_description):
    from core.image_workflow_state import image_knowledge_coverage, image_preparation_stage

    path=tmp_path / "missing-tags.png"
    path.write_bytes(b"synthetic image")
    record=ImageRecord(path)
    if with_description:
        record.annotation.plain_language=["A woman stands by a window at night."]
    record.modified=True
    record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes()

    state=ImageWorkflowStateService().assess_record(record,include_output_health=False)
    assert (state.key,state.color)==("incomplete","orange")
    assert state.label==("Tags needed" if with_description else "Tags and Description needed")
    assert "missing_tags" in state.issue_codes and not state.ready
    assert any(issue.code=="missing_tags" for issue in state.score_issues)
    assert "Tags" in state.next_image_knowledge_action
    assert image_preparation_stage(state,has_record=True)==("partial" if with_description else "unprepared")
    assert not image_knowledge_coverage(state).problem
    assert ImageWorkflowState.from_cache_dict(state.to_cache_dict())==state
    old={**state.to_cache_dict(),"key":"problem","color":"red",
         "label":"Image data problem","detail":"No confirmed-present SDXL tags"}
    assert ImageWorkflowState.from_cache_dict(old)==state
    assert ImageWorkflowState.from_cache_dict({**old,"version":2})==state
    assert old["key"]=="problem"  # Adapting derived state never changes the stored row.
    unsafe={**old,"issue_codes":[*old["issue_codes"],"tag_contradiction"]}
    assert ImageWorkflowState.from_cache_dict(unsafe) is None
    assert record.sidecar_path.read_bytes()==before

    training=TrainingReadinessService().assess_record(record,include_output_health=False)
    assert not training.ready
    assert any(issue.code=="missing_tags" and issue.severity=="high" for issue in training.issues)


def test_confirmed_tag_contradiction_remains_a_red_image_data_problem(tmp_path):
    record=_prepared_record(tmp_path / "contradiction.png")
    record.annotation.confirmed_absent=["blue hair"]
    record.modified=True
    record.save_sidecar(force=True)

    state=ImageWorkflowStateService().assess_record(record,include_output_health=False)
    assert "tag_contradiction" in state.issue_codes
    assert (state.key,state.color,state.label)==("problem","red","Image data problem")
    assert ImageWorkflowState.from_cache_dict(state.to_cache_dict())==state


@pytest.mark.parametrize("tags,sentences", [(0, 4), (15, 0)])
def test_complete_requires_both_useful_content_kinds_even_at_100(tags, sentences):
    report = ImageKnowledgeCompleteness(Path("synthetic.png"), 100, "general", tags, sentences, 15, 4)
    assert not report.ready


def test_v2_workflow_adapter_rejects_ambiguous_content_and_keeps_pending_review(tmp_path):
    record=_prepared_record(tmp_path/"compatible.png")
    service=ImageWorkflowStateService()
    current=service.assess_record(record,include_output_health=False)
    legacy={**current.to_cache_dict(),"version":2}
    assert ImageWorkflowState.from_cache_dict(legacy)==current
    incomplete=dict(legacy); incomplete.pop("has_saved_descriptions")
    assert ImageWorkflowState.from_cache_dict(incomplete) is None
    assert ImageWorkflowState.from_cache_dict({**legacy,"has_saved_tags":False}) is None
    pending={**legacy,"ready":False,"key":"ai","label":"Needs fact review",
             "issue_codes":["missing_description"],"has_pending_tags":True}
    assert ImageWorkflowState.from_cache_dict(pending).key=="ai"


@pytest.mark.parametrize("kind,value", [
    ("tag", "A woman stands near a window in a bright room."),
    ("description", "blue_hair"),
])
def test_confirmed_boundary_warning_preserves_score_and_identifies_one_kind(tmp_path,kind,value):
    from core.image_workflow_state import image_knowledge_coverage,image_preparation_stage
    record=_prepared_record(tmp_path/"boundary.png")
    original=ImageWorkflowStateService().assess_record(record,include_output_health=False)
    target=record.annotation.sdxl_tags if kind=="tag" else record.annotation.plain_language
    target.append(value)
    record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes()
    state=ImageWorkflowStateService().assess_record(record,include_output_health=False)
    assert state.score==original.score==100
    assert not state.ready and image_preparation_stage(state,has_record=True)=="partial"
    assert state.issue_codes==(f"typed_{kind}_boundary_review",)
    issue=state.score_issues[0]
    assert value in issue.label and issue.deduction==0
    assert "Review Value" in state.next_image_knowledge_action
    assert "Open Review Findings" not in state.next_image_knowledge_action
    coverage=image_knowledge_coverage(state)
    assert (coverage.tags,coverage.descriptions)==((False,True) if kind=="tag" else (True,False))
    assert (coverage.tags_pending,coverage.descriptions_pending)==((True,False) if kind=="tag" else (False,True))
    assert image_knowledge_coverage(ImageWorkflowState.from_cache_dict(state.to_cache_dict()))==coverage
    assert record.sidecar_path.read_bytes()==before


def test_stale_title_warning_reassesses_to_complete_without_changing_image_knowledge(tmp_path):
    from dataclasses import replace
    from core.image_workflow_state import image_knowledge_coverage,image_preparation_stage
    record=_prepared_record(tmp_path/"series-title.png")
    title="Don't Toy with Me Miss Nagatoro (series)"
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag(title,category="copyright_series")
    record.annotation.sdxl_tags.append(title)
    record.save_sidecar(force=True)
    before=record.sidecar_path.read_bytes()
    state=ImageWorkflowStateService(knowledge).assess_record(record,include_output_health=False)
    assert state.ready and state.score==100
    assert image_preparation_stage(state,has_record=True)=="complete"
    coverage=image_knowledge_coverage(state)
    assert coverage.tags and coverage.descriptions and not coverage.review_pending
    stale=replace(state,key="review",ready=False,issue_codes=("typed_boundary_review",))
    assert ImageWorkflowState.from_cache_dict(stale.to_cache_dict()) is None
    assert ImageWorkflowState.from_cache_dict(state.to_cache_dict())==state
    assert record.sidecar_path.read_bytes()==before
