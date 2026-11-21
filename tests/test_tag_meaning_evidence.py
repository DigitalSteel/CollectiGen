from __future__ import annotations

import json

import pytest

from core.review_queue import ReviewTaskDatabase
from core.tag_database import TagDatabase
from core.tag_meaning_evidence import (
    MAX_MEANING_OBSERVATIONS,
    MAX_MEANING_SOURCES_PER_VARIANT,
    TAG_MEANING_TASK_TYPE,
    TagMeaningDiscoveryService,
    TagMeaningEvidenceStore,
    TagMeaningReviewService,
)


def _knowledge(path):
    tags=TagDatabase(path)
    blue=tags.add_known_tag("blue flame",category="effects")
    blue.aliases=["azure flame"]
    other=tags.add_known_tag("red flame",category="effects")
    tags.save()
    return tags,blue,other


def _observation(
    observation_id,definition,*,tag_id="",tag_name="blue flame",
    source_label="Example Wiki",source_version="2026-08",freshness="current",
    confidence=.8,
):
    return {
        "id":observation_id,
        "tag_id":tag_id,
        "tag_name":tag_name,
        "definition":definition,
        "community_guidance":"Use for a visibly blue flame rather than blue lighting alone.",
        "source_kind":"imported_attributed",
        "source_label":source_label,
        "source_url":f"https://example.invalid/wiki/{observation_id}",
        "source_version":source_version,
        "source_page_id":observation_id,
        "retrieved_at":"2026-08-25T12:00:00+00:00",
        "freshness":freshness,
        "confidence":confidence,
    }


def _write_store(path,observations):
    path.write_text(json.dumps({
        "schema_version":1,"observations":list(observations),
    }),encoding="utf-8")


def _queued(tmp_path,observations):
    tags,blue,other=_knowledge(tmp_path/"tags.json")
    evidence_path=tmp_path/"tag_meaning_evidence.json"
    _write_store(evidence_path,observations)
    evidence=TagMeaningEvidenceStore(evidence_path)
    discovery=TagMeaningDiscoveryService(tags,evidence)
    report=discovery.discover()
    reviews=ReviewTaskDatabase(tmp_path/"tasks.json")
    result=discovery.queue(report,reviews)
    return tags,blue,other,evidence_path,reviews,report,result


def test_discovery_keeps_conflicting_attributed_text_side_by_side_and_deduplicates_sources(tmp_path):
    observations=[
        _observation("one","A flame whose visible fire is predominantly blue."),
        _observation(
            "two","A flame whose visible fire is predominantly blue.",
            source_label="Second Wiki",confidence=.9,
        ),
        _observation(
            "three","A stylized fire effect rendered with an explicitly blue body.",
            tag_name="azure flame",freshness="stale",confidence=.7,
        ),
        _observation("missing","A valid definition attached to no exact saved identity.",tag_name="missing flame"),
        _observation("bad","Community-confirmed reusable vocabulary."),
    ]
    tags,blue,_other=_knowledge(tmp_path/"tags.json")
    path=tmp_path/"tag_meaning_evidence.json"; _write_store(path,observations)
    store=TagMeaningEvidenceStore(path)
    report=TagMeaningDiscoveryService(tags,store).discover()

    assert len(report.candidates)==1
    proposal=report.candidates[0]
    assert proposal.tag_id==blue.id and len(proposal.variants)==2
    assert len(proposal.variants[0]["sources"])==2
    assert proposal.variants[1]["freshness"]=="stale"
    assert {issue.reason for issue in report.issues}>={
        "invalid_observation","missing_exact_tag",
    }


def test_discovery_omits_already_reviewed_summary_and_durable_queue_outcome(tmp_path):
    tags,blue,_other=_knowledge(tmp_path/"tags.json")
    observation=_observation("one","A flame whose visible fire is predominantly blue.")
    blue.notes=(
        observation["definition"]+" "+observation["community_guidance"]
    )
    tags.save_verified()
    path=tmp_path/"tag_meaning_evidence.json"; _write_store(path,[observation])
    report=TagMeaningDiscoveryService(tags,TagMeaningEvidenceStore(path)).discover()
    assert not report.candidates
    assert any(issue.reason=="already_reviewed" for issue in report.issues)

    observations=[_observation("two","A separate current definition for a blue flame effect.")]
    tags.load(); _write_store(path,observations)
    discovery=TagMeaningDiscoveryService(tags,TagMeaningEvidenceStore(path))
    report=discovery.discover(); reviews=ReviewTaskDatabase(tmp_path/"tasks.json")
    first=discovery.queue(report,reviews)
    reviews.save_status(first.task_ids[0],"ignored")
    assert not report.unrecorded(reviews)
    second=discovery.queue(report,reviews)
    assert second.queued==0 and second.skipped==1


def test_accept_saves_selected_summary_provenance_and_only_reranks_same_tag(tmp_path):
    observations=[
        _observation("one","A flame whose visible fire is predominantly blue."),
        _observation("two","A stylized fire effect rendered with an explicitly blue body.",confidence=.7),
    ]
    tags,blue,other,evidence_path,reviews,_report,queued=_queued(tmp_path,observations)
    task=reviews.tasks[queued.task_ids[0]]
    related=reviews.add_task(
        task_type=TAG_MEANING_TASK_TYPE,title="Later blue evidence",
        source_key="tag_meaning:blue:later",details={
            "tag_id":blue.id,"tag":blue.display,"current_summary":"",
            "current_summary_fingerprint":task.details["current_summary_fingerprint"],
            "variants":[task.details["variants"][1]],"confidence":.7,
        },
    )
    unrelated=reviews.add_task(
        task_type=TAG_MEANING_TASK_TYPE,title="Red evidence",
        source_key="tag_meaning:red:later",details={
            "tag_id":other.id,"tag":other.display,"current_summary":"",
            "current_summary_fingerprint":task.details["current_summary_fingerprint"],
            "variants":[task.details["variants"][1]],"confidence":.7,
        },
    )
    reviews.save(); unrelated_before=unrelated.to_dict()
    chosen=task.details["variants"][0]
    service=TagMeaningReviewService(tags,reviews,evidence_path)
    result=service.decide(
        task.id,"accepted",variant_fingerprint=chosen["fingerprint"],
    )

    saved=TagDatabase(tags.path).tags[blue.id]
    assert saved.notes==chosen["summary"]
    provenance=next(
        item for item in saved.provenance
        if item.get("action")=="reviewed_meaning_usage"
    )
    assert provenance["review_status"]=="approved"
    assert provenance["summary_fingerprint"]
    assert provenance["evidence_sources"][0]["source_label"]=="Example Wiki"
    assert provenance["evidence_source_count"]==1
    assert provenance["evidence_sources_omitted"]==0
    assert result.backup_directory.is_dir()
    assert result.related_pending_reranked==1
    assert reviews.tasks[task.id].status=="resolved"
    assert reviews.tasks[related.id].details["current_summary"]==chosen["summary"]
    assert reviews.tasks[unrelated.id].to_dict()==unrelated_before


def test_reject_is_durable_and_does_not_change_system_knowledge(tmp_path):
    queued_state=_queued(
        tmp_path,[_observation("one","A flame whose visible fire is predominantly blue.")],
    )
    tags,blue,_other,evidence_path,reviews,_report,queued=queued_state
    before=tags.path.read_bytes()
    result=TagMeaningReviewService(tags,reviews,evidence_path).decide(
        queued.task_ids[0],"rejected",
    )
    assert result.decision=="rejected"
    assert tags.path.read_bytes()==before
    assert reviews.tasks[queued.task_ids[0]].status=="ignored"
    assert reviews.tasks[queued.task_ids[0]].details["resolution"]["system_knowledge_effect"]=="none"


def test_queue_supersedes_only_the_same_tags_stale_pending_evidence_question(tmp_path):
    tags,blue,other,evidence_path,reviews,_report,first=_queued(
        tmp_path,[_observation("one","A flame whose visible fire is predominantly blue.")],
    )
    unrelated=reviews.add_task(
        task_type=TAG_MEANING_TASK_TYPE,title="Red evidence",
        source_key="tag_meaning:red:keep",details={"tag_id":other.id},
    )
    reviews.save(); unrelated_before=unrelated.to_dict()
    _write_store(evidence_path,[
        _observation("two","A revised attributed definition for a visibly blue flame."),
    ])
    tags.load(); discovery=TagMeaningDiscoveryService(
        tags,TagMeaningEvidenceStore(evidence_path),
    )
    second=discovery.queue(discovery.discover(),reviews)
    saved=ReviewTaskDatabase(reviews.path)

    assert second.queued==1 and second.superseded==1
    assert saved.tasks[first.task_ids[0]].status=="resolved"
    assert saved.tasks[first.task_ids[0]].details["resolution"]["decision"]=="superseded_by_evidence_refresh"
    assert saved.tasks[second.task_ids[0]].status=="pending"
    assert saved.tasks[unrelated.id].to_dict()==unrelated_before


def test_queue_storage_failure_restores_the_previous_review_queue(monkeypatch,tmp_path):
    tags,_blue,_other=_knowledge(tmp_path/"tags.json")
    evidence_path=tmp_path/"tag_meaning_evidence.json"
    _write_store(evidence_path,[
        _observation("one","A flame whose visible fire is predominantly blue."),
    ])
    reviews=ReviewTaskDatabase(tmp_path/"tasks.json")
    reviews.add_task(task_type="other",title="Keep",source_key="keep")
    reviews.save(); before=reviews.path.read_bytes()
    discovery=TagMeaningDiscoveryService(
        tags,TagMeaningEvidenceStore(evidence_path),
    )
    report=discovery.discover()
    monkeypatch.setattr(
        reviews,"save",lambda:(_ for _ in ()).throw(OSError("synthetic queue failure")),
    )

    with pytest.raises(OSError,match="synthetic queue failure"):
        discovery.queue(report,reviews)
    assert reviews.path.read_bytes()==before
    assert len(reviews.tasks)==1
    assert next(iter(reviews.tasks.values())).source_key=="keep"


@pytest.mark.parametrize("stale_kind",["evidence","knowledge"])
def test_accept_fails_closed_when_evidence_or_current_summary_changed(tmp_path,stale_kind):
    tags,blue,_other,evidence_path,reviews,_report,queued=_queued(
        tmp_path,[_observation("one","A flame whose visible fire is predominantly blue.")],
    )
    task=reviews.tasks[queued.task_ids[0]]
    if stale_kind=="evidence":
        _write_store(evidence_path,[
            _observation("changed","A changed attributed definition for a blue flame."),
        ])
    else:
        external=TagDatabase(tags.path)
        external.tags[blue.id].notes="A separate manual reviewed summary."
        external.save_verified()
    with pytest.raises(RuntimeError):
        TagMeaningReviewService(tags,reviews,evidence_path).decide(
            task.id,"accepted",
            variant_fingerprint=task.details["variants"][0]["fingerprint"],
        )
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="pending"


def test_interrupted_accept_recovers_from_saved_meaning_authority(tmp_path):
    tags,blue,_other,evidence_path,reviews,_report,queued=_queued(
        tmp_path,[_observation("one","A flame whose visible fire is predominantly blue.")],
    )
    task=reviews.tasks[queued.task_ids[0]]; variant=task.details["variants"][0]
    tags.load(); record=tags.tags[blue.id]; record.notes=variant["summary"]
    record.provenance.append({
        "source":"reviewed_attributed_meaning",
        "action":"reviewed_meaning_usage",
        "evidence_fingerprint":variant["fingerprint"],
    })
    tags.save_verified()
    task.status="applying"; task.details["resolution"]={
        "decision":"accepted","variant_fingerprint":variant["fingerprint"],
    }
    reviews.save()

    recovered=TagMeaningReviewService(tags,reviews,evidence_path).recover_interrupted()
    assert len(recovered)==1 and recovered[0].recovered
    assert recovered[0].decision=="accepted"
    assert ReviewTaskDatabase(reviews.path).tasks[task.id].status=="resolved"


def test_discovery_bounds_one_large_evidence_pass(tmp_path):
    tags,_blue,_other=_knowledge(tmp_path/"tags.json")
    observations=[
        _observation(
            f"row-{index}","A flame whose visible fire is predominantly blue.",
            source_version=str(index),
        )
        for index in range(MAX_MEANING_OBSERVATIONS+1)
    ]
    path=tmp_path/"tag_meaning_evidence.json"; _write_store(path,observations)
    report=TagMeaningDiscoveryService(tags,TagMeaningEvidenceStore(path)).discover()
    assert report.processed_observations==MAX_MEANING_OBSERVATIONS
    assert report.bounded_observations==1
    assert len(report.candidates)==1 and len(report.candidates[0].variants)==1
    variant=report.candidates[0].variants[0]
    assert variant["source_observation_count"]==MAX_MEANING_OBSERVATIONS
    assert len(variant["sources"])==MAX_MEANING_SOURCES_PER_VARIANT
    assert variant["sources_omitted"]==MAX_MEANING_OBSERVATIONS-MAX_MEANING_SOURCES_PER_VARIANT
    assert any(issue.reason=="observation_limit" for issue in report.issues)


def test_evidence_inbox_fails_closed_above_its_byte_limit(monkeypatch,tmp_path):
    import core.tag_meaning_evidence as meaning_module

    path=tmp_path/"tag_meaning_evidence.json"
    path.write_text('{"schema_version":1,"observations":[]}',encoding="utf-8")
    monkeypatch.setattr(meaning_module,"MAX_MEANING_EVIDENCE_BYTES",10)
    with pytest.raises(ValueError,match="16 MiB"):
        TagMeaningEvidenceStore(path)
