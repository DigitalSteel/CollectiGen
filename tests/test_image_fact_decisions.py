from __future__ import annotations

import pytest

from core import (
    AIEvidence,
    AIInterrogationService,
    BatchPreparationService,
    FindingDecisionTarget,
    ImageAnnotation,
    ImageFindingDecisionService,
    ImageKnowledgeCompletenessService,
    ImageQuestionService,
    ImageRecord,
    ImageWorkflowStateService,
    InterrogationResult,
    TagDatabase,
    TagPrediction,
    accept_confirmed_tag_decisions,
    description_review_classification,
    tag_addition_decision_issues,
)


def test_description_review_classification_is_conservative_and_non_semantic():
    confirmed = ["A woman with green hair poses with three swords."]

    assert description_review_classification(
        "The green-haired woman poses while holding three swords.", confirmed,
    ) == "Alternative wording"
    assert description_review_classification(
        "She wears a red sash in a bright room.", confirmed,
    ) == "New description"
    assert description_review_classification(
        "A woman smiles.", ["A man smiles."],
    ) == "New description"
    assert description_review_classification(
        "Knight’s blue armor.", ["Knight's blue armor."],
    ) == "Alternative wording"


def test_unresolved_automation_template_cannot_be_confirmed_as_tag():
    annotation = ImageAnnotation("sample.png")

    issues = tag_addition_decision_issues(
        annotation,
        ("{color} thighhighs", "blue thighhighs"),
    )

    assert [(issue.kind, issue.value) for issue in issues] == [
        ("unresolved_automation_template", "{color} thighhighs"),
    ]


def test_used_as_edited_tracks_exact_source_fingerprint_and_ai_identity():
    annotation = ImageAnnotation("sample.png")
    annotation.source["source_fingerprints"] = {
        "txt": {"sha256": "a" * 64},
        "metadata": {
            "status": "verified", "reader_version": 3,
            "input": {"sha256": "b" * 64},
        },
    }
    annotation.source["candidate_findings"] = [{
        "kind": "description", "value": "A person smiles.",
        "sources": ["TXT caption", "Image metadata"],
    }]
    evidence = AIEvidence(
        id="ai_caption_1", model_id="captioner", kind="plain_language",
        plain_language="A person smiles.", raw_output="preserved",
    )
    annotation.ai_evidence = [evidence]
    service = ImageFindingDecisionService(annotation)

    assert service.mark_used_as_edited((
        FindingDecisionTarget(
            "description", "A person smiles.", ("TXT caption",),
            source_fingerprint=service.source_fingerprint("TXT caption"),
        ),
        FindingDecisionTarget(
            "description", "A person smiles.", ("captioner",),
            (evidence.id,),
        ),
    ))
    assert service.source_was_used_as_edited(
        "description", "A person smiles.", "TXT caption",
    )
    assert not service.source_was_used_as_edited(
        "description", "A person smiles.", "Image metadata",
    )
    assert service.source_was_used_as_edited(
        "description", "A person smiles.", "captioner",
        evidence_id=evidence.id,
    )
    assert not service.source_was_used_as_edited(
        "description", "A person smiles.", "captioner",
        evidence_id="ai_caption_2",
    )

    annotation.source["source_fingerprints"]["txt"]["sha256"] = "c" * 64
    assert not service.source_was_used_as_edited(
        "description", "A person smiles.", "TXT caption",
    )
    assert annotation.source["candidate_findings"][0]["sources"] == [
        "TXT caption", "Image metadata",
    ]
    assert evidence.raw_output == "preserved"


def test_candidate_refresh_keeps_unresolved_provenance_and_reopens_changed_source(
    tmp_path,
):
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation(image.name)
    record.annotation.source["source_fingerprints"] = {
        "txt": {"sha256": "a" * 64},
        "metadata": {
            "reader_version": 1, "input": {"sha256": "b" * 64},
        },
    }
    service = ImageFindingDecisionService(record.annotation)
    service.mark_used_as_edited((FindingDecisionTarget(
        "description", "A person smiles.", ("TXT caption",),
        source_fingerprint=service.source_fingerprint("TXT caption"),
    ),))
    evidence = [
        {
            "name": "TXT caption", "plain_language": ["A person smiles."],
        },
        {
            "name": "Image metadata",
            "plain_language": ["A person smiles."],
        },
    ]

    BatchPreparationService.update_candidate_findings(
        record, evidence,
        replace_sources=("TXT caption", "Image metadata"),
    )
    assert record.annotation.source["candidate_findings"] == [{
        "kind": "description", "value": "A person smiles.",
        "sources": ["Image metadata"],
    }]

    record.annotation.source["source_fingerprints"]["txt"]["sha256"] = "c" * 64
    BatchPreparationService.update_candidate_findings(
        record, evidence,
        replace_sources=("TXT caption", "Image metadata"),
    )
    assert record.annotation.source["candidate_findings"][0]["sources"] == [
        "TXT caption", "Image metadata",
    ]


def test_used_as_edited_is_resolved_in_shared_workflow_and_completeness(tmp_path):
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation(
        image.name, plain_language=["A final edited description."],
    )
    record.annotation.source["source_fingerprints"] = {
        "txt": {"sha256": "a" * 64},
        "metadata": {
            "reader_version": 1, "input": {"sha256": "b" * 64},
        },
    }
    record.annotation.source["candidate_findings"] = [{
        "kind": "description", "value": "The original source wording.",
        "sources": ["TXT caption", "Image metadata"],
    }]
    service = ImageFindingDecisionService(record.annotation)
    service.mark_used_as_edited(tuple(
        FindingDecisionTarget(
            "description", "The original source wording.", (source,),
            source_fingerprint=service.source_fingerprint(source),
        )
        for source in ("TXT caption", "Image metadata")
    ))

    assert ImageWorkflowStateService()._pending_findings(record) == (False, False)
    assert ImageKnowledgeCompletenessService()._unresolved_source_findings(
        record
    ) == 0

    record.annotation.source["source_fingerprints"]["txt"]["sha256"] = "c" * 64
    assert ImageWorkflowStateService()._pending_findings(record) == (False, True)
    assert ImageKnowledgeCompletenessService()._unresolved_source_findings(
        record
    ) == 1


def test_shared_finding_decisions_preserve_raw_evidence_and_exact_defer_scope(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    canonical = knowledge.add_known_tag("animal ears", category="appearance")
    canonical.aliases = ["kemonomimi"]
    knowledge._rebuild_lookup()
    annotation = ImageAnnotation("sample.png")
    annotation.source["candidate_findings"] = [
        {
            "kind": "tag", "value": "kemonomimi",
            "sources": ["Image metadata"],
        },
        {
            "kind": "description", "value": "A person smiles.",
            "sources": ["TXT caption"],
        },
    ]
    tag_evidence = AIEvidence(
        model_id="tagger", kind="sdxl_tags",
        observed_tags=[{"tag": "animal ears", "confidence": 0.9}],
        tags=[{"tag": "animal ears", "confidence": 0.9}],
        raw_output={"preserved": True},
    )
    description_evidence = AIEvidence(
        model_id="captioner", kind="plain_language",
        plain_language="A person smiles. They wave.",
        raw_output="unchanged raw caption",
    )
    newer_tag_evidence = AIEvidence(
        model_id="tagger",kind="sdxl_tags",
        tags=[{"tag":"animal ears","confidence":0.91}],
    )
    newer_description_evidence = AIEvidence(
        model_id="captioner",kind="plain_language",
        plain_language="A person smiles. They wave.",
    )
    annotation.ai_evidence = [
        tag_evidence,description_evidence,
        newer_tag_evidence,newer_description_evidence,
    ]
    service = ImageFindingDecisionService(annotation, knowledge=knowledge)

    assert service.defer((
        FindingDecisionTarget(
            "tag", "kemonomimi", ("Image metadata", "tagger"),
            (tag_evidence.id,),
        ),
        FindingDecisionTarget(
            "description", "A person smiles.", ("captioner",),
            (description_evidence.id,),
        ),
    ))
    assert tag_evidence.decisions["animal ears"] == "dismissed"
    assert newer_tag_evidence.decisions == {}
    assert newer_description_evidence.decisions == {}
    assert service.source_is_deferred(
        "tag", "kemonomimi", "Image metadata",
    )
    assert service.source_is_deferred(
        "tag", "animal ears", "tagger", evidence_id=tag_evidence.id,
    )
    assert service.source_is_deferred(
        "description", "A person smiles.", "captioner",
        evidence_id=description_evidence.id,
    )
    assert not service.source_is_deferred(
        "description", "A person smiles.", "captioner",
        evidence_id="new_evidence",
    )
    assert annotation.source["candidate_findings"][0]["value"] == "kemonomimi"
    assert tag_evidence.raw_output == {"preserved": True}
    assert description_evidence.raw_output == "unchanged raw caption"

    assert service.ignore_for_image(
        tags=("kemonomimi",), descriptions=("A person smiles.",),
    )
    assert service._tag_identity("animal ears") in service.ignored_tag_identities()
    assert "a person smiles" in service.ignored_description_keys()
    assert tag_evidence.decisions["animal ears"] == "rejected"
    assert not service.source_is_deferred(
        "tag", "kemonomimi", "Image metadata",
    )

    assert service.restore_image_ignores(
        tags=("animal ears",), descriptions=("A person smiles.",),
    )
    assert not service.ignored_tag_identities()
    assert not service.ignored_description_keys()
    assert "animal ears" not in tag_evidence.decisions


def test_shared_finding_acceptance_reconciles_alias_and_partial_description_decisions(
    tmp_path,
):
    knowledge = TagDatabase(tmp_path / "tags.json")
    canonical = knowledge.add_known_tag("animal ears", category="appearance")
    canonical.aliases = ["kemonomimi"]
    knowledge._rebuild_lookup()
    annotation = ImageAnnotation("sample.png")
    annotation.confirmed_absent = ["kemonomimi"]
    annotation.source["rejected_tags"] = ["kemonomimi"]
    annotation.source["rejected_descriptions"] = [
        "A person smiles.", "They wave.",
    ]
    evidence = AIEvidence(
        model_id="captioner", kind="plain_language",
        plain_language="A person smiles. They wave.",
        decisions={"plain_language": "rejected"},
    )
    annotation.ai_evidence = [evidence]
    service = ImageFindingDecisionService(annotation, knowledge=knowledge)

    assert service.accept_confirmed_tags(("animal ears",))
    assert annotation.confirmed_absent == []
    assert annotation.source["rejected_tags"] == []

    assert service.accept_confirmed_descriptions(("A person smiles.",))
    annotation.plain_language = ["A person smiles."]
    assert annotation.source["rejected_descriptions"] == ["They wave."]
    assert "plain_language" not in evidence.decisions
    annotation.plain_language.append("They wave.")
    assert service.accept_confirmed_descriptions(annotation.plain_language)
    assert "rejected_descriptions" not in annotation.source
    assert evidence.decisions["plain_language"] == "accepted"


def test_explicit_confirmation_reconciles_negative_decisions_without_losing_evidence():
    annotation = ImageAnnotation("sample.png")
    annotation.confirmed_absent = ["blue eyes"]
    annotation.export_excluded = ["blue eyes"]
    annotation.source["rejected_tags"] = ["blue eyes", "green eyes"]
    evidence = AIEvidence(
        model_id="synthetic",
        observed_tags=[{"tag": "blue eyes", "confidence": 0.91}],
        tags=[{"tag": "blue eyes", "confidence": 0.91}],
        raw_output={"unchanged": True},
        decisions={"blue eyes": "rejected"},
    )
    annotation.ai_evidence = [evidence]

    issues = tag_addition_decision_issues(annotation, ["blue eyes"])
    assert {issue.kind for issue in issues} == {
        "confirmed_absent",
        "per_image_rejection",
    }

    assert accept_confirmed_tag_decisions(annotation, ["blue eyes"])
    assert annotation.confirmed_absent == []
    assert annotation.source["rejected_tags"] == ["green eyes"]
    assert evidence.decisions["blue eyes"] == "accepted"
    assert evidence.observed_tags == [{"tag": "blue eyes", "confidence": 0.91}]
    assert evidence.raw_output == {"unchanged": True}
    assert annotation.export_excluded == ["blue eyes"]


def test_record_removal_and_clear_cover_every_confirmed_tag_container(tmp_path):
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.global_tags["content"] = ["solo"]
    first = record.annotation.add_character(role="subject")
    first.tags["appearance"] = ["blue eyes"]
    second = record.annotation.add_character(role="background")
    second.tags["appearance"] = ["blue eyes"]
    item = record.annotation.add_object(
        identity_tag_id="tag_shirt",
        identity_tag="shirt",
    )
    item.tags = ["blue"]
    record.annotation.scene["location"] = ["outdoors"]
    record.annotation.visual_style.style_tags = ["anime style"]
    record.annotation.sdxl_tags = ["smile"]
    record.annotation.uncategorized = ["looking at viewer"]
    record.annotation.export_excluded = ["blue eyes", "shirt"]
    record.annotation.confirmed_absent = ["hat"]
    record.annotation.ai_evidence = [
        AIEvidence(
            model_id="synthetic",
            observed_tags=[{"tag": "hat"}],
            raw_output="hat",
        )
    ]

    assert not record.add_tag("hat")
    assert "hat" not in record.annotation.all_structured_tags()
    assert record.annotation.confirmed_absent == ["hat"]

    assert record.remove_tag("blue eyes", character_slot=first.slot)
    assert first.tags["appearance"] == []
    assert second.tags["appearance"] == ["blue eyes"]
    assert record.annotation.export_excluded == ["blue eyes", "shirt"]

    assert record.remove_tag("shirt", object_id=item.id)
    assert item.identity_tag is None
    assert item.identity_tag_id is None
    assert record.annotation.export_excluded == ["blue eyes"]

    assert record.clear_tags()
    assert record.annotation.all_structured_tags() == []
    assert record.annotation.export_excluded == []
    assert record.annotation.confirmed_absent == ["hat"]
    assert record.annotation.ai_evidence[0].observed_tags == [{"tag": "hat"}]
    assert len(record.annotation.characters) == 2
    assert len(record.annotation.objects) == 1


def test_source_questions_and_ai_findings_honor_confirmed_absence(tmp_path):
    knowledge = TagDatabase(tmp_path / "tags.json")
    for value in ("blue eyes", "green eyes", "red shirt"):
        knowledge.add_known_tag(value, category="test")
    image = tmp_path / "sample.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.confirmed_absent = ["blue eyes"]
    record.annotation.source["rejected_tags"] = ["green eyes"]
    record.annotation.ai_evidence = [
        AIEvidence(
            model_id="synthetic",
            observed_tags=[{"tag": "blue eyes", "confidence": 0.94}],
            tags=[{"tag": "blue eyes", "confidence": 0.94}],
        )
    ]
    record.modified = True
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(
        "blue eyes, green eyes, red shirt", encoding="utf-8"
    )

    questions = ImageQuestionService(
        tmp_path, inspect_metadata=False, knowledge=knowledge
    ).questions_for(image)
    tag_values = {
        value
        for question in questions
        if question.action == "add_sdxl_tags"
        for value in question.values
    }
    assert tag_values == {"red shirt"}

    comparison = AIInterrogationService().reconcile(
        record,
        InterrogationResult(
            model_id="synthetic",
            kind="sdxl_tags",
            tags=[TagPrediction("blue eyes", 0.94, "general")],
        ),
    )
    assert [item.tag for item in comparison.previously_rejected] == ["blue eyes"]
    assert comparison.suggested_tags == []
    assert not AIInterrogationService._has_unresolved_findings(record)

    before = record.sidecar_path.read_bytes()
    try:
        ImageQuestionService.apply(
            image,
            {"action": "add_sdxl_tags", "values": ["blue eyes"]},
        )
    except ValueError as exc:
        assert "cannot silently reverse" in str(exc)
    else:
        raise AssertionError("The contradictory review action should be blocked.")
    assert record.sidecar_path.read_bytes() == before


def test_saved_character_registration_question_cannot_write_unlinked_typed_records(tmp_path):
    image=tmp_path/"retired-character-question.png"
    image.write_bytes(b"synthetic")

    with pytest.raises(ValueError,match="retired Character Knowledge writer"):
        ImageQuestionService.apply(
            image,
            {
                "action":"register_character",
                "values":["Unlinked Hero","Unlinked Work"],
            },
        )

    assert not image.with_suffix(".tags.json").exists()
    assert not image.with_suffix(".txt").exists()


def test_character_question_preserves_unrelated_removed_tag_identity(tmp_path):
    image=tmp_path/"anna.png"
    image.write_bytes(b"synthetic")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.save()
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["brown footwear"]
    record.annotation.tag_identities={"brown footwear":"brown_footwear"}
    record.modified=True
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text("unchanged projection",encoding="utf-8")

    changed=ImageQuestionService.apply(
        image,{
            "action":"assign_character",
            "values":["anna_frozen","anna (frozen)","frozen"],
        },knowledge,
    )

    saved=ImageRecord(image)
    assert changed
    assert [item.character_id for item in saved.annotation.characters]==[
        "anna_frozen",
    ]
    assert saved.annotation.tag_identities=={
        "brown footwear":"brown_footwear",
    }
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==(
        "unchanged projection"
    )


def test_preparation_and_ai_honor_ignored_tag_identity_across_aliases(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    canonical=knowledge.add_known_tag(
        "looking at another",category="pose",
    )
    canonical.aliases=["looking toward another"]
    knowledge._rebuild_lookup()
    image=tmp_path/"ignored-alias.png"
    image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    record.annotation.source["rejected_tags"]=["looking toward another"]

    BatchPreparationService.update_candidate_findings(
        record,[{
            "name":"AI: test/tagger",
            "tags":[canonical.display],
        }],knowledge,
    )
    assert record.annotation.source["candidate_findings"]==[]

    result=InterrogationResult(
        model_id="test/tagger",kind="sdxl_tags",
        tags=[TagPrediction(canonical.display,0.98,"pose")],
    )
    service=AIInterrogationService()
    comparison=service.reconcile(record,result,knowledge)
    assert [item.tag for item in comparison.previously_rejected]==[
        canonical.display,
    ]
    assert comparison.suggested_tags==[]
    assert service.filter_cacheable_result(
        record,result,knowledge,
    ).tags==[]
    assert service._merge_suggested_tags(
        record,[],result.tags,knowledge,
    )==(0,0,1)
    assert record.annotation.all_structured_tags()==[]
