from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

from core import (
    BatchInterrogationResult,BatchPreparationService,ImageRecord,OperationJournal,
    PreferredCaptionPreparationService,PreparationOptions,PreparationStaleError,TagDatabase,
    UnifiedPreparationService,
)
from core.ai_interrogation import (
    AIInterrogationService,InterrogationResult,TagPrediction,
)
from core.settings import AppSettings


class _TagBackend:
    model_id="test/preparation-tagger"
    batch_size=1

    def __init__(self):
        self.calls=0

    def evidence_identity(self):
        return {
            "model_id":self.model_id,"model_revision":"v1","kind":"sdxl_tags",
            "prompt":"","settings":{"threshold":0.5},
        }

    def analyze(self,_image):
        self.calls+=1
        return InterrogationResult(
            self.model_id,"sdxl_tags",[TagPrediction("blue eyes",0.9)],
            model_revision="v1",settings={"threshold":0.5},
        )


def test_ai_freshness_window_reruns_stale_exact_evidence(tmp_path):
    image=tmp_path/"freshness.png"
    image.write_bytes(b"synthetic image")
    backend=_TagBackend()
    ai=AIInterrogationService()

    first=ai.analyze_batch([image],backend,maximum_age_seconds=3600)
    fresh=ai.analyze_batch([image],backend,maximum_age_seconds=3600)
    record=ImageRecord(image)
    record.annotation.ai_evidence[0].created_at=(
        datetime.now(timezone.utc)-timedelta(hours=2)
    ).isoformat()
    record.modified=True
    record.save_sidecar(force=True)
    stale=ai.analyze_batch([image],backend,maximum_age_seconds=3600)
    refreshed=ImageRecord(image)

    assert first.processed==1 and fresh.skipped_existing==1
    assert stale.processed==1 and backend.calls==2
    assert len(refreshed.annotation.ai_evidence)==1
    assert AIInterrogationService.evidence_is_fresh(
        refreshed.annotation.ai_evidence[0],3600,
    )


def test_unified_preparation_passes_one_freshness_policy_to_both_ai_kinds():
    ai=Mock()
    ai.work_units.side_effect=lambda count,backends:count*len(backends)
    ai.analyze_taggers.return_value=BatchInterrogationResult(
        processed=2,skipped_existing=1,auto_merged=3,conflicts_held=1,
    )
    ai.analyze_batch.return_value=BatchInterrogationResult(
        processed=1,skipped_existing=2,
    )
    tagger=SimpleNamespace(model_id="tagger")
    captioner=SimpleNamespace(model_id="captioner")
    options=PreparationOptions(
        read_external_evidence=False,skip_ai_value=12,skip_ai_unit="hours",
        apply_safe_facts=True,
    )

    result=UnifiedPreparationService(None,ai).run(
        [Path("one.png"),Path("two.png")],options,
        tag_backends=[tagger],description_backend=captioner,
        minimum_tag_agreement=2,
    )

    assert result.tag_model_passes==2 and result.description_model_passes==1
    assert result.ai_passes_skipped==3 and result.safe_tags_applied==3
    assert ai.analyze_taggers.call_args.kwargs["maximum_age_seconds"]==12*3600
    assert ai.analyze_batch.call_args.kwargs["maximum_age_seconds"]==12*3600
    assert ai.analyze_taggers.call_args.kwargs["auto_merge"] is True


def test_preparation_freshness_settings_round_trip(tmp_path):
    path=tmp_path/"settings.json"
    assert AppSettings().ingest_create_duplicate_fingerprints is True
    settings=AppSettings(
        ingest_create_duplicate_fingerprints=False,
        prepare_read_external_evidence=False,
        prepare_ai_skip_value=18,prepare_ai_skip_unit="hours",
        prepare_confidence_preset="custom",prepare_tag_vote_minimum=4,
        prepare_external_evidence_vote=False,
        prepare_confirm_safe_tags=False,
        prepare_preferred_descriptions=True,
    )
    settings.save(path)

    restored=AppSettings.load(path)

    assert restored.ingest_create_duplicate_fingerprints is False
    assert restored.prepare_read_external_evidence is False
    assert restored.prepare_ai_skip_value==18
    assert restored.prepare_ai_skip_unit=="hours"
    assert restored.prepare_confidence_preset=="custom"
    assert restored.prepare_tag_vote_minimum==4
    assert restored.prepare_external_evidence_vote is False
    assert restored.prepare_confirm_safe_tags is False
    assert restored.prepare_preferred_descriptions is True


def test_preparation_confidence_presets_have_explicit_promotion_thresholds():
    assert PreparationOptions(
        confidence_preset="conservative",
    ).tag_agreement_requirement(2)==3
    assert PreparationOptions(
        confidence_preset="balanced",
    ).tag_agreement_requirement(1)==2
    permissive=PreparationOptions(confidence_preset="permissive")
    assert permissive.tag_agreement_requirement(4)==1
    assert permissive.allows_single_model_promotion
    assert PreparationOptions(
        confidence_preset="unexpected",
    ).normalized_confidence_preset=="balanced"
    custom=PreparationOptions(
        confidence_preset="balanced",minimum_tag_votes=4,
        count_external_evidence_vote=False,
    )
    assert custom.tag_agreement_requirement()==4
    assert not custom.uses_external_evidence_vote
    assert custom.normalized_confidence_preset=="custom"


def test_permissive_preparation_alone_can_promote_one_current_model(tmp_path):
    image=tmp_path/"single-model.png"
    image.write_bytes(b"synthetic image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    ai=AIInterrogationService()
    backend=_TagBackend()
    balanced=PreparationOptions(
        read_external_evidence=False,suggest_plain_language=False,
        confidence_preset="balanced",force_all_ai=True,
    )

    first=UnifiedPreparationService(knowledge,ai).run(
        [image],balanced,tag_backends=[backend],minimum_tag_agreement=1,
    )
    assert first.safe_tags_applied==0
    assert ImageRecord(image).annotation.all_structured_tags()==[]

    journal=OperationJournal(tmp_path/"journal.jsonl")
    permissive=PreparationOptions(
        read_external_evidence=False,suggest_plain_language=False,
        confidence_preset="permissive",force_all_ai=True,
    )
    service=UnifiedPreparationService(knowledge,ai,journal=journal)
    second=service.run(
        [image],permissive,tag_backends=[backend],minimum_tag_agreement=4,
    )

    assert second.safe_tags_applied==1
    assert ImageRecord(image).annotation.all_structured_tags()==["blue eyes"]
    operation=journal.latest(kind=service.OPERATION_KIND)
    assert operation is not None and operation.status=="complete"
    assert operation.metadata["confidence_preset"]=="permissive"
    assert operation.metadata["tag_agreement"]==1
    assert operation.metadata["external_evidence_vote"] is False
    assert [change["reason"] for change in operation.changes]==[
        "Save current AI evidence","Confirm safely agreed Tags",
    ]


@pytest.mark.parametrize(("external_vote","expected"),((True,1),(False,0)))
def test_preparation_can_configure_the_single_txt_metadata_vote(
    tmp_path,external_vote,expected,
):
    image=tmp_path/f"external-{external_vote}.png"
    image.write_bytes(b"synthetic image")
    image.with_suffix(".txt").write_text("blue eyes",encoding="utf-8")
    knowledge=TagDatabase(tmp_path/f"tags-{external_vote}.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    options=PreparationOptions(
        suggest_plain_language=False,force_all_ai=True,
        minimum_tag_votes=2,count_external_evidence_vote=external_vote,
    )

    result=UnifiedPreparationService(
        knowledge,AIInterrogationService(),
    ).run([image],options,tag_backends=[_TagBackend()])

    assert result.safe_tags_applied==expected
    assert len(ImageRecord(image).annotation.all_structured_tags())==expected


def test_permissive_preparation_still_suppresses_global_evidence_ignores(tmp_path):
    image=tmp_path/"ignored-model-tag.png"
    image.write_bytes(b"synthetic image")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    engine=SimpleNamespace(
        is_evidence_rejected=lambda value:value=="blue eyes",
        conflict_warnings=lambda *_args:[],
    )
    options=PreparationOptions(
        read_external_evidence=False,suggest_plain_language=False,
        confidence_preset="permissive",force_all_ai=True,
    )

    with patch(
        "core.automation_repository.active_automation_engine",
        return_value=engine,
    ):
        result=UnifiedPreparationService(
            knowledge,AIInterrogationService(),
        ).run([image],options,tag_backends=[_TagBackend()])

    record=ImageRecord(image)
    assert result.safe_tags_applied==0
    assert record.annotation.all_structured_tags()==[]
    assert record.annotation.ai_evidence[-1].tags[0]["tag"]=="blue eyes"
    assert record.annotation.ai_evidence[-1].observed_tags[0]["tag"]=="blue eyes"


def test_unified_preparation_pause_resumes_same_transaction_and_undoes_all(tmp_path):
    images=[]
    for name in ("one.png","two.png"):
        image=tmp_path/name
        image.write_bytes(b"synthetic image")
        image.with_suffix(".txt").write_text("blue eyes",encoding="utf-8")
        images.append(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    journal=OperationJournal(tmp_path/"journal.jsonl")
    service=UnifiedPreparationService(
        knowledge,AIInterrogationService(),journal=journal,
    )
    options=PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        apply_safe_facts=False,
    )
    checks={"count":0}

    def pause_after_first():
        checks["count"]+=1
        return checks["count"]>1

    paused=service.run(images,options,should_cancel=pause_after_first)
    resumed=service.run(images,options)

    assert paused.cancelled and paused.changes_recorded==1
    assert resumed.resumed and not resumed.cancelled
    assert resumed.operation_id==paused.operation_id
    assert resumed.changes_recorded==2
    assert all(image.with_suffix(".tags.json").exists() for image in images)
    assert journal.latest(kind=service.OPERATION_KIND).status=="complete"

    undone=service.undo(resumed.operation_id)

    assert undone.changed==2
    assert all(not image.with_suffix(".tags.json").exists() for image in images)
    assert journal.latest(kind=service.OPERATION_KIND).status=="undone"


def test_unified_preparation_resumes_an_applying_restart_journal(tmp_path):
    image=tmp_path/"restart.png"
    image.write_bytes(b"synthetic image")
    image.with_suffix(".txt").write_text("blue eyes",encoding="utf-8")
    journal=OperationJournal(tmp_path/"journal.jsonl")
    service=UnifiedPreparationService(
        None,AIInterrogationService(),journal=journal,
    )
    options=PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        apply_safe_facts=False,
    )
    signature=service._run_signature([image],options,[],None,1)
    interrupted_id=journal.begin(
        service.OPERATION_KIND,expected=1,
        metadata={"signature":signature},
    )

    result=service.run([image],options)

    assert result.resumed
    assert result.operation_id==interrupted_id
    assert journal.latest(kind=service.OPERATION_KIND).status=="complete"


def test_custom_confidence_values_are_part_of_the_resume_identity(tmp_path):
    image=tmp_path/"identity.png"
    image.write_bytes(b"synthetic image")
    service=UnifiedPreparationService(None,AIInterrogationService())
    baseline=PreparationOptions(
        suggest_plain_language=False,minimum_tag_votes=2,
        count_external_evidence_vote=True,confirm_safe_tags=True,
        prepare_preferred_descriptions=False,
    )
    changed_votes=PreparationOptions(
        suggest_plain_language=False,minimum_tag_votes=3,
        count_external_evidence_vote=True,confirm_safe_tags=True,
        prepare_preferred_descriptions=False,
    )
    changed_source_policy=PreparationOptions(
        suggest_plain_language=False,minimum_tag_votes=2,
        count_external_evidence_vote=False,confirm_safe_tags=True,
        prepare_preferred_descriptions=False,
    )

    signatures={
        service._run_signature([image],options,[],None,1)
        for options in (baseline,changed_votes,changed_source_policy)
    }

    assert len(signatures)==3


def test_unified_preparation_undo_refuses_later_image_knowledge_edit(tmp_path):
    image=tmp_path/"edited.png"
    image.write_bytes(b"synthetic image")
    image.with_suffix(".txt").write_text("blue eyes",encoding="utf-8")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    service=UnifiedPreparationService(
        knowledge,AIInterrogationService(),
        journal=OperationJournal(tmp_path/"journal.jsonl"),
    )
    result=service.run([image],PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        apply_safe_facts=False,
    ))
    record=ImageRecord(image)
    record.annotation.plain_language=["A later manual description."]
    record.modified=True
    record.save_sidecar(force=True)

    with pytest.raises(PreparationStaleError,match="changed after this batch"):
        service.undo(result.operation_id)


def test_inward_evidence_refresh_refuses_stale_inspection(tmp_path):
    image=tmp_path/"stale-source.png"
    image.write_bytes(b"synthetic image")
    caption=image.with_suffix(".txt")
    caption.write_text("blue eyes",encoding="utf-8")
    service=BatchPreparationService()
    item=service.assess(image)
    caption.write_text("green eyes",encoding="utf-8")

    with pytest.raises(RuntimeError,match="no stale evidence was saved"):
        service.apply(
            item,prepare_from_txt=True,remember_evidence=True,
            fill_gaps_from_metadata=False,
        )

    assert not image.with_suffix(".tags.json").exists()


def test_failed_preparation_write_is_recorded_but_not_claimed_as_undoable(tmp_path):
    image=tmp_path/"failed-write.png"
    image.write_bytes(b"synthetic image")
    image.with_suffix(".txt").write_text("blue eyes",encoding="utf-8")
    journal=OperationJournal(tmp_path/"journal.jsonl")
    service=UnifiedPreparationService(
        None,AIInterrogationService(),journal=journal,
    )
    options=PreparationOptions(
        suggest_sdxl_tags=False,suggest_plain_language=False,
        apply_safe_facts=False,
    )

    with patch(
        "core.batch_preparation.ImageRecord.save_sidecar",
        side_effect=OSError("synthetic write failure"),
    ):
        result=service.run([image],options)

    operation=journal.latest(kind=service.OPERATION_KIND)
    assert result.changes_recorded==0
    assert result.errors==["failed-write.png: synthetic write failure"]
    assert operation is not None and len(operation.changes)==1
    assert not image.with_suffix(".tags.json").exists()


def test_multi_tagger_progress_finishes_after_consensus_and_review_index(tmp_path):
    images=[]
    for name in ("one.png","two.png"):
        image=tmp_path/name
        image.write_bytes(b"synthetic image")
        images.append(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    first=_TagBackend(); first.model_id="test/tagger-a"
    second=_TagBackend(); second.model_id="test/tagger-b"
    events=[]

    result=AIInterrogationService().analyze_taggers(
        images,[first,second],knowledge,
        progress=lambda current,total,label:events.append((current,total,label)),
        force=True,auto_merge=True,minimum_agreement=2,
    )

    assert result.auto_merged==2
    assert events[-1][0]==events[-1][1]
    assert events[-1][2].startswith("Preparing review findings:")
    assert all(current<total for current,total,_label in events[:-1])
    assert any(label.startswith("Applying agreed Tags:") for _,_,label in events)


def test_ai_only_outcomes_explain_partial_and_current_images(tmp_path):
    image=tmp_path/"outcome.png"
    image.write_bytes(b"synthetic image")
    successful=_TagBackend(); successful.model_id="test/success"

    class _FailingTagBackend(_TagBackend):
        model_id="test/failure"

        def analyze(self,_image):
            raise RuntimeError("synthetic model failure")

    options=PreparationOptions(
        read_external_evidence=False,suggest_plain_language=False,
        confirm_safe_tags=False,prepare_preferred_descriptions=False,
    )
    service=UnifiedPreparationService(None,AIInterrogationService())

    partial=service.run(
        [image],options,tag_backends=[successful,_FailingTagBackend()],
    )
    current=service.run([image],options,tag_backends=[successful])

    assert partial.outcome_counts()["partial"]==1
    assert "synthetic model failure" in partial.outcomes[0].detail()
    assert current.outcome_counts()["skipped"]==1
    assert "current pass(es) reused" in current.outcomes[0].detail()


def test_cancelled_ai_run_keeps_completed_per_image_outcomes(tmp_path):
    images=[]
    for name in ("one.png","two.png"):
        image=tmp_path/name
        image.write_bytes(b"synthetic image")
        images.append(image)
    journal=OperationJournal(tmp_path/"journal.jsonl")
    service=UnifiedPreparationService(
        None,AIInterrogationService(),journal=journal,
    )
    stop={"value":False}

    def progress(_current,_total,label):
        if label.endswith("one.png"):
            stop["value"]=True

    result=service.run(
        images,PreparationOptions(
            read_external_evidence=False,suggest_plain_language=False,
            confirm_safe_tags=False,prepare_preferred_descriptions=False,
        ),tag_backends=[_TagBackend()],progress=progress,
        should_cancel=lambda:stop["value"],
    )

    operation=journal.latest(kind=service.OPERATION_KIND)
    assert result.cancelled
    assert result.outcomes[0].completed_ai_passes==1
    assert result.outcomes[0].status=="completed"
    assert result.outcomes[1].status=="partial"
    assert "cancelled before every requested pass finished" in result.outcomes[1].detail()
    assert operation is not None and operation.status=="cancelled"
    snapshot=journal.load_snapshot(operation.result["snapshot"])
    assert snapshot[0]["tag_model_passes"]==1
    assert snapshot[1]["status"]=="partial"


def test_preparation_persists_browsable_result_snapshot_for_ten_thousand_images(
    tmp_path,
):
    images=[tmp_path/f"image-{index:05d}.png" for index in range(10_000)]
    journal=OperationJournal(tmp_path/"journal.jsonl")
    service=UnifiedPreparationService(
        None,AIInterrogationService(),journal=journal,
    )
    started=time.perf_counter()
    result=service.run(images,PreparationOptions(
        read_external_evidence=False,suggest_sdxl_tags=False,
        suggest_plain_language=False,confirm_safe_tags=False,
        prepare_preferred_descriptions=False,
    ))
    elapsed=time.perf_counter()-started

    operation=journal.latest(kind=service.OPERATION_KIND)
    assert result.outcome_counts()=={
        "completed":10_000,"partial":0,"skipped":0,
        "conflicted":0,"failed":0,
    }
    assert operation is not None
    assert operation.result["counts"]==result.outcome_counts()
    snapshot=journal.load_snapshot(operation.result["snapshot"])
    assert len(snapshot)==10_000
    assert snapshot[0]["image"].endswith("image-00000.png")
    assert snapshot[-1]["image"].endswith("image-09999.png")
    assert elapsed<10.0


def test_whole_preparation_undo_includes_preferred_description_upgrade(tmp_path):
    image=tmp_path/"preferred.png"
    image.write_bytes(b"synthetic image")
    ai=AIInterrogationService()
    analysis=InterrogationResult(
        "test/preferred-captioner","plain_language",[],
        plain_language="A detailed preferred description.",
        model_revision="v1",prompt="Describe the image.",
        settings={"max_new_tokens":256},
    )
    ai.save_evidence(ImageRecord(image),analysis)
    identity={
        "model_id":analysis.model_id,"model_revision":analysis.model_revision,
        "kind":analysis.kind,"prompt":analysis.prompt,
        "settings":analysis.settings,
    }
    journal=OperationJournal(tmp_path/"journal.jsonl")
    preferred=PreferredCaptionPreparationService(
        journal,lambda _record:dict(identity),
    )
    service=UnifiedPreparationService(
        None,ai,preferred_caption_service=preferred,journal=journal,
    )
    options=PreparationOptions(
        read_external_evidence=False,suggest_sdxl_tags=False,
        suggest_plain_language=False,apply_safe_facts=True,
    )

    result=service.run([image],options)

    prepared=ImageRecord(image)
    assert result.preferred_descriptions_applied==1
    assert prepared.annotation.plain_language==[
        "A detailed preferred description."
    ]
    parent=next(
        item for item in journal.operations()
        if item.id==result.operation_id
    )
    assert [change["reason"] for change in parent.changes]==[
        "Prepare confirmed Descriptions from preferred captioner"
    ]

    undone=service.undo(result.operation_id)
    restored=ImageRecord(image)
    assert undone.changed==1
    assert restored.annotation.plain_language==[]
    assert restored.annotation.ai_evidence[-1].decisions=={}


def test_ingest_preparation_scope_requires_selection_for_complete_stage():
    from qt_app.ingest_page import IngestPage

    one=Path("one.png"); two=Path("two.png")
    fake=SimpleNamespace(images=[one,two],selected=set(),stage_tabs=None)
    fake.selected_paths=lambda:IngestPage.selected_paths(fake)
    with patch("qt_app.ingest_page.filter_content_paths",return_value=([one,two],[])):
        assert IngestPage.preparation_paths(fake)==[one,two]
        fake.selected={two}
        assert IngestPage.preparation_paths(fake)==[two]
        fake.selected=set()
        fake.stage_tabs=SimpleNamespace(
            currentIndex=lambda:2,tabData=lambda _index:"complete",
        )
        assert IngestPage.preparation_paths(fake)==[]


def test_ingest_complete_preparation_rejects_implicit_programmatic_scope():
    from qt_app.ingest_page import IngestPage

    options=PreparationOptions(read_external_evidence=True)
    page=SimpleNamespace(
        preparation_controls=SimpleNamespace(options=lambda:options,take_submitted_paths=lambda:None),
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:2,tabData=lambda _index:"complete",
        ),
        preparation_paths=lambda:[],
    )
    with patch("qt_app.ingest_page.QMessageBox.information") as information:
        IngestPage.batch_prepare(page)

    information.assert_called_once_with(
        page,"Choose images to refresh",
        "Select one or more complete images before re-running preparation.",
    )


def test_dataset_preparation_scope_uses_actionable_stages_or_selection():
    from qt_app.dataset_page import DatasetPage

    images=[Path("one.png"),Path("two.png")]
    state_filter=SimpleNamespace(currentData=lambda:"all")
    fake=SimpleNamespace(
        batch_mode="",state_filter=state_filter,filtered=images,batch_selected=set(),
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:2,tabData=lambda _index:"complete",
        ),
    )
    fake.selected_paths=lambda:[]
    with patch("qt_app.dataset_page.filter_content_paths",return_value=(images,[])):
        assert DatasetPage.preparation_paths(fake)==[]
        fake.stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:"unprepared",
        )
        assert DatasetPage.preparation_paths(fake)==images
        fake.stage_tabs=SimpleNamespace(
            currentIndex=lambda:1,tabData=lambda _index:"partial",
        )
        assert DatasetPage.preparation_paths(fake)==images


def test_editor_preparation_uses_page_owned_ingest_pipeline():
    from qt_app.ingest_page import IngestPage

    image=Path("selected.png")
    options=PreparationOptions(suggest_sdxl_tags=False)
    editor=SimpleNamespace(record=SimpleNamespace(image_path=image),ai_failed=Mock())
    fake=SimpleNamespace(_active_editor=editor,batch_prepare=Mock())

    IngestPage._editor_preparation_requested(fake,editor,options)

    fake.batch_prepare.assert_called_once_with(
        options=options,paths=(image,),editor=editor,
    )
    editor.ai_failed.assert_not_called()


def test_editor_preparation_uses_page_owned_dataset_pipeline():
    from qt_app.dataset_page import DatasetPage

    image=Path("selected.png")
    options=PreparationOptions(suggest_plain_language=False)
    editor=SimpleNamespace(record=SimpleNamespace(image_path=image),ai_failed=Mock())
    fake=SimpleNamespace(current_record=None,prepare_images=Mock())

    DatasetPage.run_image_preparation(fake,options,editor)

    fake.prepare_images.assert_called_once_with(
        options=options,paths=(image,),editor=editor,
    )
    editor.ai_failed.assert_not_called()


def test_page_owned_preparation_progress_reaches_active_editor():
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage

    editor=SimpleNamespace(set_preparation_progress=Mock())
    ingest=SimpleNamespace(
        state=SimpleNamespace(update_long_operation=Mock()),
        selection_label=Mock(),_preparation_editor=editor,
        _batch_progress_scope="the active image",_batch_progress_unit="work steps",
        batch_progress=Mock(),
    )
    dataset=SimpleNamespace(
        state=SimpleNamespace(update_long_operation=Mock()),
        header=Mock(),_preparation_editor=editor,
    )

    with patch("qt_app.ingest_page.set_progress_bar"):
        IngestPage._batch_progress(ingest,2,5,"Generating AI Tags")
    DatasetPage.preparation_progress(dataset,3,5,"Generating AI Descriptions")

    assert editor.set_preparation_progress.call_args_list==[
        call(2,5,"Generating AI Tags"),
        call(3,5,"Generating AI Descriptions"),
    ]


def test_dataset_editor_explains_when_preparation_is_already_running():
    from qt_app.dataset_page import DatasetPage

    editor=SimpleNamespace(
        preparation_unavailable=Mock(),ai_failed=Mock(),
    )
    page=SimpleNamespace(_preparation_task=object())

    DatasetPage.prepare_images(page,editor=editor)

    editor.preparation_unavailable.assert_called_once()
    assert "another Dataset preparation" in editor.preparation_unavailable.call_args.args[0]
    editor.ai_failed.assert_not_called()


def test_preparation_controls_expose_scope_and_persist_freshness():
    from PySide6.QtWidgets import QApplication
    from qt_app.preparation_controls import PreparationControls

    app=QApplication.instance() or QApplication([])
    settings=SimpleNamespace(
        suggest_wd_for_missing_tags=True,
        suggest_joycaption_for_missing_descriptions=True,
        prepare_ai_skip_value=7,prepare_ai_skip_unit="days",
        prepare_confidence_preset="balanced",prepare_tag_vote_minimum=2,
        prepare_external_evidence_vote=True,
        prepare_confirm_safe_tags=True,
        prepare_preferred_descriptions=True,
        wd_consensus_minimum=3,save=Mock(),
    )
    controls=PreparationControls(settings)
    controls.set_scope(
        25,button_text="Prepare All Images",
        description="all 25 available incoming images",
    )
    controls.skip_value.setValue(12)
    controls.skip_unit.setCurrentIndex(controls.skip_unit.findData("hours"))
    app.processEvents()

    assert controls.action_button.text()=="Prepare All Images"
    assert controls.action_button.isEnabled()
    assert all((
        controls.read_external.isChecked(),controls.suggest_tags.isChecked(),
        controls.suggest_plain.isChecked(),controls.confirm_tags.isChecked(),
        controls.prepare_descriptions.isChecked(),
    ))
    assert settings.prepare_ai_skip_value==12
    assert settings.prepare_ai_skip_unit=="hours"
    assert settings.save.call_count==2
    assert {
        controls.sources_group.title(),controls.generation_group.title(),
        controls.application_group.title(),
    }=={"Sources","AI Analysis","Automatic Changes"}
    assert controls.confidence_detail.isHidden()
    assert controls.tuning_options.isHidden()
    assert "Reuse matching AI: 12 hours" in controls.tuning_summary.text()
    assert "Tag confirmation: 2 votes; TXT/Metadata counts" in controls.tuning_summary.text()
    before_tuning=controls.options()
    controls.tuning_toggle.click()
    assert not controls.tuning_options.isHidden()
    controls.tuning_toggle.click()
    assert controls.tuning_options.isHidden()
    assert controls.options()==before_tuning
    assert "at least 2 independent votes" in controls.minimum_votes.toolTip()
    assert "25 images" in controls.summary.text()
    assert "Read text files and metadata" in controls.summary.text()
    assert "AI suggests tags and descriptions" in controls.summary.text()
    assert "Confirm eligible tags and save descriptions" in controls.summary.text()
    assert "last 12 hours" in controls.summary.toolTip()
    assert len(controls.summary.text()) < 125
    assert all(control.toolTip() for control in (
        controls.read_external,controls.suggest_tags,controls.suggest_plain,
        controls.confirm_tags,controls.prepare_descriptions,
        controls.skip_value,controls.force_all,controls.confidence_preset,
        controls.minimum_votes,controls.external_vote,
    ))
    controls.confidence_preset.setCurrentIndex(
        controls.confidence_preset.findData("permissive")
    )
    app.processEvents()
    assert controls.options().confidence_preset=="permissive"
    assert controls.options().minimum_tag_votes==1
    assert controls.options().count_external_evidence_vote is False
    assert not controls.confidence_detail.isHidden()
    assert controls.confidence_detail.text()=="⚠ One AI model may confirm Tags"
    assert "TXT/Metadata does not add a vote" in controls.confidence_detail.toolTip()
    assert controls.confidence_detail.objectName()=="warningLabel"
    assert settings.prepare_confidence_preset=="permissive"
    controls.minimum_votes.setValue(4)
    app.processEvents()
    assert controls.confidence_preset.currentData()=="custom"
    assert controls.options().minimum_tag_votes==4
    assert settings.prepare_confidence_preset=="custom"
    assert settings.prepare_tag_vote_minimum==4
    assert controls.confidence_detail.isHidden()
    assert "at least 4 independent votes" in controls.minimum_votes.toolTip()
    controls.minimum_votes.setValue(2)
    controls.external_vote.setChecked(True)
    app.processEvents()
    assert controls.confidence_preset.currentData()=="balanced"
    controls.confirm_tags.setChecked(False)
    app.processEvents()
    assert not controls.confidence_preset.isEnabled()
    assert controls.options().confirms_safe_tags is False
    assert controls.options().prepares_preferred_descriptions is True
    controls._arrange_sections(620)
    assert controls._section_mode=="stacked"
    controls._arrange_sections(800)
    assert controls._section_mode=="wrapped"
    controls._arrange_sections(1200)
    assert controls._section_mode=="wide"
    settings.suggest_wd_for_missing_tags=False
    settings.suggest_joycaption_for_missing_descriptions=False
    settings.prepare_ai_skip_value=3
    settings.prepare_ai_skip_unit="days"
    settings.prepare_confidence_preset="conservative"
    settings.prepare_tag_vote_minimum=3
    settings.prepare_external_evidence_vote=True
    settings.prepare_confirm_safe_tags=True
    settings.prepare_preferred_descriptions=False
    settings.save.reset_mock()
    controls.refresh_from_settings(); app.processEvents()
    assert not controls.suggest_tags.isChecked()
    assert not controls.suggest_plain.isChecked()
    assert controls.skip_value.value()==3
    assert controls.skip_unit.currentData()=="days"
    assert controls.confidence_preset.currentData()=="conservative"
    assert controls.minimum_votes.value()==3
    assert controls.external_vote.isChecked()
    assert controls.confirm_tags.isChecked()
    assert not controls.prepare_descriptions.isChecked()
    settings.save.assert_not_called()
    controls.close()


def test_compact_preparation_launcher_stages_dialog_choices_until_start(monkeypatch):
    from PySide6.QtWidgets import (
        QApplication,QDialog,QLabel,QPushButton,QToolButton,
    )
    from qt_app.preparation_controls import PreparationControls

    app=QApplication.instance() or QApplication([])
    settings=SimpleNamespace(
        prepare_read_external_evidence=True,
        suggest_wd_for_missing_tags=True,
        suggest_joycaption_for_missing_descriptions=True,
        prepare_ai_skip_value=7,prepare_ai_skip_unit="days",
        prepare_confidence_preset="balanced",prepare_tag_vote_minimum=2,
        prepare_external_evidence_vote=True,
        prepare_confirm_safe_tags=True,
        prepare_preferred_descriptions=True,
        wd_consensus_minimum=2,save=Mock(),
    )
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(
        14,button_text="Prepare Selected Images (14)",
        description="14 explicitly selected images",
        detail_provider=lambda options:(
            "AI estimate available" if (
                options.suggest_sdxl_tags or options.suggest_plain_language
            )
            else "No AI generation selected"
        ),
    )
    requested=Mock(); controls.requested.connect(requested)
    assert all(group.isHidden() for group in (
        controls.sources_group,controls.generation_group,
        controls.application_group,
    ))
    assert controls.action_button.popupMode()==QToolButton.MenuButtonPopup
    assert controls.action_button.property("primary") is True
    assert controls.action_button.property("featured") is True
    assert controls.action_button.property("preparationLauncher") is True
    assert controls.action_button.minimumWidth()>=180
    assert controls.action_button.minimumWidth()>=(
        controls.action_button.fontMetrics().horizontalAdvance(
            controls.action_button.text()
        )+64
    )
    assert controls.action_button.minimumHeight()>=38
    assert [action.text() for action in controls.action_button.menu().actions()]==[
        "Read TXT / Metadata Only",
        "Generate AI Tags Only",
        "Generate AI Descriptions Only",
        "Generate All AI",
        "Force All AI Scans…",
    ]
    assert not controls.focused_actions["force_all_ai"].isVisible()

    def cancel_dialog(dialog):
        editor=next(
            child for child in dialog.findChildren(PreparationControls)
            if child is not controls
        )
        editor.read_external.setChecked(False)
        editor.suggest_tags.setChecked(False)
        assert settings.save.call_count==0
        dialog.reject()
        return QDialog.Rejected

    monkeypatch.setattr(QDialog,"exec",cancel_dialog)
    controls.action_button.click(); app.processEvents()
    assert settings.prepare_read_external_evidence is True
    assert settings.suggest_wd_for_missing_tags is True
    assert settings.save.call_count==0
    requested.assert_not_called()

    def accept_dialog(dialog):
        dialog.show(); app.processEvents()
        assert dialog.width()<=1040
        assert dialog.save_defaults.isChecked()
        editor=next(
            child for child in dialog.findChildren(PreparationControls)
            if child is not controls
        )
        editor.read_external.setChecked(False)
        editor.suggest_tags.setChecked(False)
        editor.suggest_plain.setChecked(True)
        editor.prepare_descriptions.setChecked(False)
        editor.skip_value.setValue(18)
        editor.skip_unit.setCurrentIndex(editor.skip_unit.findData("hours"))
        assert settings.save.call_count==0
        scope=next(
            label for label in dialog.findChildren(QLabel)
            if label.text().startswith("Scope: 14 explicitly selected images.")
        )
        assert not scope.accessibleName() or scope.accessibleName()==scope.text()
        estimate=next(
            label for label in dialog.findChildren(QLabel)
            if label.text()=="AI estimate available"
        )
        disclosure=next(
            button for button in dialog.findChildren(QPushButton)
            if button.text()=="Show preparation details"
        )
        assert not estimate.isVisible() and not editor.tuning_summary.isVisible()
        disclosure.click()
        assert estimate.isVisible() and editor.tuning_summary.isVisible()
        disclosure.click()
        assert not estimate.isVisible()
        start=next(
            button for button in dialog.findChildren(QPushButton)
            if button.text()=="Start Preparation" and not button.isHidden()
        )
        start.click()
        return dialog.result()

    monkeypatch.setattr(QDialog,"exec",accept_dialog)
    controls.action_button.click(); app.processEvents()
    assert settings.save.call_count==1
    assert settings.prepare_read_external_evidence is False
    assert settings.suggest_wd_for_missing_tags is False
    assert settings.suggest_joycaption_for_missing_descriptions is True
    assert settings.prepare_ai_skip_value==18
    assert settings.prepare_ai_skip_unit=="hours"
    requested.assert_called_once_with()
    submitted=controls.options()
    assert not submitted.read_external_evidence
    assert not submitted.suggest_sdxl_tags
    assert submitted.suggest_plain_language
    assert not submitted.prepares_preferred_descriptions
    assert controls.summary.text() == "14 images \u2022 AI suggests descriptions \u2022 Review only"
    controls.close()


def test_prepare_images_can_use_choices_once_without_changing_defaults(monkeypatch):
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from qt_app.preparation_controls import PreparationControls

    app=QApplication.instance() or QApplication([])
    settings=AppSettings()
    settings.save=Mock()
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(1,button_text="Prepare Images",description="1 selected image")
    requested=Mock(); controls.requested.connect(requested)
    before=(settings.prepare_read_external_evidence,
            settings.ingest_create_duplicate_fingerprints)

    def accept_once(dialog):
        dialog.show(); app.processEvents()
        assert dialog.save_defaults.isChecked()
        dialog.save_defaults.setChecked(False)
        editor=next(child for child in dialog.findChildren(PreparationControls)
                    if child is not controls)
        editor.read_external.setChecked(not before[0])
        dialog.create_duplicate_fingerprints.setChecked(not before[1])
        start=next(button for button in dialog.findChildren(QPushButton)
                   if button.text()=="Start Preparation" and not button.isHidden())
        start.click()
        return dialog.result()

    monkeypatch.setattr(QDialog,"exec",accept_once)
    controls._action_requested("full")
    assert requested.call_count==1
    assert controls.options().read_external_evidence is not before[0]
    assert controls.take_submitted_fingerprints() is not before[1]
    assert (settings.prepare_read_external_evidence,
            settings.ingest_create_duplicate_fingerprints)==before
    settings.save.assert_not_called()
    controls.close()


def test_prepare_images_waits_for_current_scope_before_opening(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QDialog
    from qt_app.components import PageHeader
    from qt_app.preparation_controls import PreparationControls
    from qt_app.preparation_impact_dialog import PreparationImpactContext

    app = QApplication.instance() or QApplication([])
    header = PageHeader("Dataset")
    owner = SimpleNamespace(header=header)
    controls = PreparationControls(AppSettings(), inline_options=False)
    controls.set_scope(1, button_text="Continue Preparation (1)", description="1 matching image")
    images = []
    controls.impact_context_provider = lambda: PreparationImpactContext(
        tuple(images), None, None, lambda: True, owner
    )
    requested = Mock()
    controls.requested.connect(requested)
    review = Mock(return_value=QDialog.Rejected)
    monkeypatch.setattr(QDialog, "exec", review)

    controls.action_button.click()
    assert header.status.text() == "No images are ready to prepare. Check the image list and try again."
    review.assert_not_called()
    requested.assert_not_called()

    images.append(tmp_path / "current.png")
    controls.action_button.click()
    review.assert_called_once()
    assert not header.status.text()
    requested.assert_not_called()
    controls.close()
    header.close()
    app.processEvents()


def test_prepare_images_save_failure_restores_defaults_and_does_not_start(monkeypatch):
    from PySide6.QtWidgets import QApplication,QDialog,QPushButton
    from qt_app.preparation_controls import PreparationControls,QMessageBox

    app=QApplication.instance() or QApplication([])
    settings=AppSettings()
    settings.save=Mock(side_effect=OSError("synthetic save failure"))
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(1,button_text="Prepare Images",description="1 selected image")
    requested=Mock(); controls.requested.connect(requested)
    before=(settings.prepare_read_external_evidence,
            settings.ingest_create_duplicate_fingerprints)
    warnings=[]
    monkeypatch.setattr(QMessageBox,"warning",lambda *args:warnings.append(args))

    def accept_save(dialog):
        dialog.show(); app.processEvents()
        editor=next(child for child in dialog.findChildren(PreparationControls)
                    if child is not controls)
        editor.read_external.setChecked(not before[0])
        dialog.create_duplicate_fingerprints.setChecked(not before[1])
        start=next(button for button in dialog.findChildren(QPushButton)
                   if button.text()=="Start Preparation" and not button.isHidden())
        start.click()
        return dialog.result()

    monkeypatch.setattr(QDialog,"exec",accept_save)
    controls._action_requested("full")
    assert warnings and warnings[0][2].startswith("Could not save")
    assert (settings.prepare_read_external_evidence,
            settings.ingest_create_duplicate_fingerprints)==before
    requested.assert_not_called()
    controls.close()


def test_native_ai_tag_loader_failure_gives_specific_recovery_without_guessing():
    from qt_app.preparation_controls import ai_tag_runtime_recovery

    title,message=ai_tag_runtime_recovery(
        "DLL load failed while importing onnxruntime_pybind11_state: "
        "The specified module could not be found."
    )
    assert title=="AI Tag Runtime Could Not Load"
    assert "Open AI Tag Setup" in message
    assert "Repair" in message and "Restart CollectiGen" in message
    assert "Technical detail:" in message
    assert ai_tag_runtime_recovery("A source image changed") is None


def test_preparation_controls_keep_actions_above_summary_and_one_runtime_note(
    monkeypatch,tmp_path,
):
    import json
    import os

    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QFont,QFontDatabase,QFontMetrics
    from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QVBoxLayout,QWidget
    from qt_app.preparation_controls import PreparationControls
    from qt_app.theme import apply_theme

    app=QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    if os.name=="nt" and app.platformName()=="offscreen":
        font_root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        if "Segoe UI" not in QFontDatabase.families():
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(font_root/name))>=0
        app.setFont(QFont("Segoe UI",10))
    apply_theme(app,"dark",False)
    font_metrics=QFontMetrics(app.font())
    assert all(font_metrics.inFontUcs4(ord(value)) for value in "A•…")
    settings=AppSettings(); settings.save=Mock()
    host=QWidget(); host.resize(1920,1040)
    layout=QVBoxLayout(host)
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(
        12,button_text="Re-run Preparation (12)…",
        description="12 explicitly selected complete images",
    )
    controls.set_context(
        refresh=True,secondary=True,
        summary=(
            "Complete selection • saved Image Knowledge stays authoritative • "
            "review the chosen refresh work before starting"
        ),
    )
    controls.set_undo_available(True)
    standard_apply=QPushButton("Standard Apply")
    standard_apply.setProperty("primary",True)
    layout.addWidget(controls); layout.addWidget(standard_apply); layout.addStretch(1)
    host.show(); app.processEvents()
    dialog,_editor=controls.create_options_dialog("full")
    dialog.resize(960,900); dialog.show(); app.processEvents()
    try:
        assert (host.width(),host.height())==(1920,1040)
        assert (dialog.width(),dialog.height())==(960,900)
        action_top=controls.action_button.mapTo(controls,QPoint()).y()
        action_bottom=action_top+controls.action_button.height()
        undo_top=controls.undo_button.mapTo(controls,QPoint()).y()
        undo_bottom=undo_top+controls.undo_button.height()
        summary_top=controls.summary.mapTo(controls,QPoint()).y()
        runtime_notes=[
            label for label in dialog.findChildren(QLabel)
            if label.accessibleName()=="Preparation AI memory policy"
        ]

        assert controls.action_button.height()==standard_apply.height()==38
        assert controls.undo_button.height()==standard_apply.height()
        assert abs(action_top-undo_top)<=2
        assert summary_top>=max(action_bottom,undo_bottom)
        assert controls.summary.wordWrap()
        assert controls.summary.width()<=controls.width()
        assert len(runtime_notes)==1
        assert runtime_notes[0].isVisible()

        artifact_root=Path(
            os.environ.get("COLLECTIGEN_LAYOUT_ARTIFACT_ROOT",str(tmp_path))
        )
        artifact_root.mkdir(parents=True,exist_ok=True)
        screenshot=artifact_root/"layout-preparation-dialog.png"
        measurements=artifact_root/"layout-preparation-measurements.json"
        assert dialog.grab().save(str(screenshot))
        measurements.write_text(json.dumps({
            "viewport":{"width":host.width(),"height":host.height()},
            "controls":{"width":controls.width(),"height":controls.height()},
            "action":{"top":action_top,"rendered_height":controls.action_button.height()},
            "undo":{"top":undo_top,"rendered_height":controls.undo_button.height()},
            "standard_apply_height":standard_apply.height(),
            "summary":{
                "top":summary_top,"width":controls.summary.width(),
                "height":controls.summary.height(),
            },
            "dialog":{"width":dialog.width(),"height":dialog.height()},
            "runtime_policy_label_count":len(runtime_notes),
            "font":app.font().family(),
            "required_glyphs_present":True,
        },indent=2),encoding="utf-8")
    finally:
        dialog.close(); host.close(); app.processEvents()


def test_complete_preparation_context_uses_refresh_vocabulary_and_force_mode():
    from PySide6.QtWidgets import QApplication,QLabel,QToolButton
    from qt_app.preparation_controls import PreparationControls

    app=QApplication.instance() or QApplication([])
    settings=SimpleNamespace(
        prepare_read_external_evidence=True,
        suggest_wd_for_missing_tags=True,
        suggest_joycaption_for_missing_descriptions=True,
        prepare_ai_skip_value=7,prepare_ai_skip_unit="days",
        prepare_confidence_preset="balanced",prepare_tag_vote_minimum=2,
        prepare_external_evidence_vote=True,
        prepare_confirm_safe_tags=True,
        prepare_preferred_descriptions=True,
        wd_consensus_minimum=2,save=Mock(),
    )
    controls=PreparationControls(settings,inline_options=False)
    controls.set_scope(
        8_827,button_text="Re-run Preparation (8,827)…",
        description="8,827 explicitly selected complete image(s)",
    )
    move_button=QToolButton()
    controls.set_context(
        refresh=True,secondary=True,
        leading_action=move_button,
        summary="8,827 complete images selected • choose a destination or refresh",
    )
    app.processEvents()

    assert controls.action_row.itemAt(0).widget() is move_button
    assert controls.action_row.itemAt(1).widget() is controls.action_button
    assert controls.action_button.property("secondaryLauncher") is True
    assert controls.action_button.minimumWidth()>=(
        controls.action_button.fontMetrics().horizontalAdvance(
            controls.action_button.text()
        )+64
    )
    assert [
        action.text() for action in controls.action_button.menu().actions()
    ]==[
        "Re-read TXT / Metadata","Refresh AI Tags",
        "Refresh AI Descriptions","Refresh All AI","Force All AI Scans…",
    ]
    assert controls.focused_actions["force_all_ai"].isVisible()
    dialog,editor=controls.create_options_dialog("force_all_ai")
    assert dialog.windowTitle()=="Force All AI Scans"
    assert editor.suggest_tags.isChecked()
    assert editor.suggest_plain.isChecked()
    assert editor.force_all.isChecked()
    assert "already complete" in next(
        label.text() for label in dialog.findChildren(QLabel)
        if "already complete" in label.text()
    )
    dialog.close(); controls.close()


def test_complete_image_editor_uses_secondary_refresh_preparation_context(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"complete.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    settings=AppSettings(); settings.save=Mock()
    editors=[]
    try:
        incomplete=editor_module.ImageDataEditor(
            record,settings=settings,knowledge=knowledge,
            characters=characters,
            preview_image=QImage(1,1,QImage.Format_RGB32),
        )
        editors.append(incomplete)
        assert incomplete.generate_ai_button.text()=="Prepare Image…"
        assert not bool(
            incomplete.generate_ai_button.property("secondaryLauncher")
        )
        assert incomplete.generate_ai_button.accessibleName()=="Prepare this image"
        assert incomplete.save_button.text()=="No Changes to Save"
        assert not incomplete.save_button.isEnabled()
        assert not bool(incomplete.save_button.property("primary"))
        incomplete.prose.setPlainText("A staged description.")
        app.processEvents()
        assert incomplete.save_button.text()=="Save Changes"
        assert incomplete.save_button.isEnabled()
        assert incomplete.save_button.property("primary") is True

        complete=editor_module.ImageDataEditor(
            record,settings=settings,knowledge=knowledge,
            characters=characters,
            preview_image=QImage(1,1,QImage.Format_RGB32),
            preparation_complete=True,
        )
        editors.append(complete)
        assert complete.generate_ai_button.text()=="Re-run Preparation…"
        assert complete.generate_ai_button.property("secondaryLauncher") is True
        assert complete.generate_ai_button.accessibleName()==(
            "Re-run preparation for this complete image"
        )
        assert "This image is complete" in complete.generate_ai_button.toolTip()
        assert complete.save_button.text()=="No Changes to Save"
        assert not complete.save_button.isEnabled()
        assert [
            action.text()
            for action in complete.generate_ai_button.menu().actions()
        ]==[
            "Re-read TXT / Metadata","Refresh AI Tags",
            "Refresh AI Descriptions","Refresh All AI","Force All AI Scans…",
        ]
    finally:
        for editor in editors:
            editor.close()
        app.processEvents()


def test_dataset_complete_image_passes_refresh_state_into_editor(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"complete-route.png"; image.write_bytes(b"synthetic")
    record=SimpleNamespace(image_path=image,annotation=SimpleNamespace())
    captured={}
    signal=SimpleNamespace(connect=Mock())
    dialog=SimpleNamespace(
        ai_requested=signal,preparation_requested=signal,
        edit_tag_requested=signal,create_tag_requested=signal,
        exec=Mock(return_value=QDialog.Rejected),persisted_changes=False,
    )

    def build_editor(*_args,**kwargs):
        captured.update(kwargs)
        return dialog

    monkeypatch.setattr("qt_app.dataset_page.ImageDataEditor",build_editor)
    page=SimpleNamespace(
        current_record=None,undo_annotation=None,
        _readiness_cache={image:((),SimpleNamespace(ready=True))},
        settings=Mock(),characters=Mock(),_active_editor=None,
        state=SimpleNamespace(knowledge=Mock()),
        run_image_ai=Mock(),run_image_preparation=Mock(),
        edit_tag_requested=Mock(),create_tag_requested=Mock(),
    )

    assert DatasetPage._run_data_editor_dialog(page,record,None)==QDialog.Rejected
    assert captured["preparation_complete"] is True


def test_clean_editor_queue_advances_without_writing_a_no_op_save(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from core import CharacterDatabase
    import qt_app.image_data_editor as editor_module

    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"queue.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    editor=editor_module.ImageDataEditor(
        record,knowledge=knowledge,characters=characters,allow_ai=False,
        preview_image=QImage(1,1,QImage.Format_RGB32),
        queue_index=0,queue_count=2,
    )
    try:
        editor._save_record=Mock(return_value=True)
        assert editor.save_next_button.text()=="Next"
        assert editor.save_next_button.isEnabled()
        editor.save_and_next()
        editor._save_record.assert_not_called()
        assert editor.result()==editor.SAVE_AND_NEXT
    finally:
        editor.close(); app.processEvents()


def test_ingest_preparation_and_move_actions_follow_explicit_scope():
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QApplication,QLabel,QPushButton
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    one=Path("one.png"); two=Path("two.png")
    page=SimpleNamespace(
        images=[one,two],selected=set(),_batch_task=None,
        settings=SimpleNamespace(
            suggest_joycaption_for_missing_descriptions=False,
            plain_language_model="description-model",
        ),
        _state_cache={
            one:((),(),("2026-08-26T00:00:00+00:00","")),
            two:((),(),("","")),
        },
        selection_label=QLabel(),preparation_controls=Mock(),
        ai_time_estimate=QLabel(),review_selected_button=QPushButton(),
        organize_button=QPushButton(),
        move_library_action=QAction(None),move_problems_action=QAction(None),
        move_folder_action=QAction(None),
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:"unprepared",
        ),
    )
    page.selected_paths=lambda:IngestPage.selected_paths(page)
    page.preparation_paths=lambda:IngestPage.preparation_paths(page)
    with (
        patch("qt_app.ingest_page.filter_content_paths",return_value=([one,two],[])),
        patch(
            "qt_app.ingest_page.configured_wd_backends",
            return_value=[SimpleNamespace(model_id="tag-model")],
        ),
        patch("qt_app.ingest_page.ai_estimate_short_text",return_value="AI estimate: under a minute"),
    ):
        IngestPage.update_selection(page)
        assert not hasattr(page,"selection_actions")
        assert not page.organize_button.isEnabled()
        assert page.preparation_controls.set_scope.call_args.kwargs["button_text"] == "Prepare Unprepared Images (2)"
        detail_provider=page.preparation_controls.set_scope.call_args.kwargs[
            "detail_provider"
        ]
        detail=detail_provider(PreparationOptions())
        assert "full-scope upper bound, not remaining work" in detail
        assert "up to 2 Tag passes" in detail
        assert "up to 2 Description passes" in detail
        assert "Of 2 assessed images, 1 had tags and 0 had descriptions" in detail
        assert "Existing results may need refreshing" in detail
        assert "Skip exact matching AI results" in detail
        assert "models/revisions" in detail
        assert len(detail.splitlines())==4
        forced=detail_provider(PreparationOptions(force_all_ai=True))
        assert "Reuse: Off" in forced and "Skip exact matching" not in forced

        page.selected={one,two}
        IngestPage.update_selection(page)
        assert page.organize_button.isEnabled()

        page.stage_tabs=SimpleNamespace(
            currentIndex=lambda:2,tabData=lambda _index:"complete",
        )
        page._gallery_scope_paths=frozenset()
        IngestPage.update_selection(page)
        assert page.selection_label.text()=="Batch selection: 2 • 2 outside current filters"
        scope=page.preparation_controls.set_scope.call_args
        assert scope.kwargs["button_text"]=="Re-run Preparation (2)…"
        assert "complete" not in scope.kwargs["description"]
        assert "other stages or filters" in scope.kwargs["description"]
        context=page.preparation_controls.set_context.call_args.kwargs
        assert "complete images selected" not in context["summary"]
        assert context["refresh"] is True
        assert context["secondary"] is True
        assert context.get("leading_action") is None

        page.selected=set(); page._batch_task=None
        IngestPage.update_selection(page)
        scope=page.preparation_controls.set_scope.call_args
        assert scope.args[0]==0
        assert scope.kwargs["button_text"]=="Re-run Preparation…"
        assert not page.organize_button.isEnabled()

        page._batch_task=object()
        IngestPage.update_selection(page)
        assert not page.organize_button.isEnabled()
    app.processEvents()


def test_dataset_library_training_actions_follow_scope_and_busy_state():
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QApplication,QLabel
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    plan=QAction(None); resume=QAction(None)
    page=SimpleNamespace(
        batch_selected=set(),batch_mode="",selection_label=QLabel(),
        _projection_task=None,_library_move_task=None,
        _preparation_task=None,
        filtered=[Path("one.png")],dataset=object(),
        plan_training_scope_action=plan,resume_training_plan_action=resume,
        training_plan_drafts=SimpleNamespace(all_drafts=lambda:[object()]),
        preparation_controls=Mock(),
        preparation_paths=lambda:[],
        _storage_writable=lambda _path:True,
        _update_preparation_emphasis=lambda stage=None: DatasetPage._update_preparation_emphasis(page,stage),
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:"unprepared",
        ),
    )

    DatasetPage.update_selection_controls(page)
    assert not hasattr(page,"selection_actions")
    assert plan.isEnabled()
    assert resume.isEnabled()

    page.batch_selected={"one.png","two.png"}
    DatasetPage.update_selection_controls(page)
    assert plan.isEnabled()
    assert resume.isEnabled()

    page._preparation_task=object()
    DatasetPage.update_selection_controls(page)
    assert not plan.isEnabled()
    assert not resume.isEnabled()
    app.processEvents()


def test_dataset_preparation_and_training_txt_actions_follow_the_stage():
    from PySide6.QtWidgets import QApplication,QLabel
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    images=[Path("one.png"),Path("two.png")]
    stage=["unprepared"]
    tabs=SimpleNamespace(
        currentIndex=lambda:0,tabData=lambda _index:stage[0],
    )
    controls=Mock()
    page=SimpleNamespace(
        batch_selected=set(),batch_mode="",selection_label=QLabel(),
        _projection_task=None,_library_move_task=None,_preparation_task=None,
        filtered=list(images),dataset=object(),
        training_plan_drafts=SimpleNamespace(all_drafts=lambda:[]),
        preparation_controls=controls,preparation_paths=lambda:list(images),
        stage_tabs=tabs,
        _storage_writable=lambda _path:True,
        _update_preparation_emphasis=lambda stage=None: DatasetPage._update_preparation_emphasis(page,stage),
    )

    DatasetPage.update_selection_controls(page)
    scope=controls.set_scope.call_args
    assert scope.kwargs["button_text"]=="Prepare Unprepared Images (2)"
    controls.set_context.assert_called_with(refresh=False,secondary=False)
    controls.setVisible.assert_called_with(True)

    stage[0]="partial"
    DatasetPage.update_selection_controls(page)
    scope=controls.set_scope.call_args
    assert scope.kwargs["button_text"]=="Continue Preparation (2)"
    controls.set_context.assert_called_with(refresh=False,secondary=False)
    controls.setVisible.assert_called_with(True)

    stage[0]="complete"
    page.preparation_paths=lambda:[]
    DatasetPage.update_selection_controls(page)
    scope=controls.set_scope.call_args
    assert scope.kwargs["button_text"]=="Re-run Preparation…"
    controls.set_context.assert_called_with(refresh=True,secondary=True)
    controls.setVisible.assert_called_with(False)
    app.processEvents()


def test_dataset_training_txt_filter_is_complete_only_and_resets_when_hidden():
    from PySide6.QtWidgets import QApplication,QComboBox,QGridLayout,QWidget
    from qt_app.dataset_page import DatasetPage

    app=QApplication.instance() or QApplication([])
    stage=["complete"]
    state_filter=QComboBox()
    projection_filter=QComboBox()
    projection_filter.addItem("All TXT projections","all")
    projection_filter.addItem("TXT needs synchronization","needs_sync")
    projection_filter.setCurrentIndex(1)
    filter_host=QWidget(); filter_layout=QGridLayout(filter_host)
    state_group=QWidget(); projection_group=QWidget()
    filter_layout.addWidget(state_group,1,0,1,2)
    filter_layout.addWidget(projection_group,1,2,1,2)
    page=SimpleNamespace(
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:stage[0],
        ),
        state_filter=state_filter,projection_filter=projection_filter,
        state_filter_group=state_group,projection_filter_group=projection_group,
        browse_filter_layout=filter_layout,
        dataset=SimpleNamespace(images=[Path("one.png")]),
        _sync_dataset_filter_emphasis=Mock(),
    )

    DatasetPage._sync_dataset_filter_options(page)
    assert not page.projection_filter_group.isHidden()
    assert page.projection_filter.currentData()=="needs_sync"

    stage[0]="partial"
    DatasetPage._sync_dataset_filter_options(page)
    assert page.projection_filter_group.isHidden()
    assert page.projection_filter.currentData()=="all"

    stage[0]="unprepared"
    DatasetPage._sync_dataset_filter_options(page)
    assert page.projection_filter_group.isHidden()
    assert page.projection_filter.currentData()=="all"
    app.processEvents()


def test_ingest_choose_folder_uses_the_explicit_selection(tmp_path):
    from PySide6.QtWidgets import QFileDialog,QMessageBox
    from qt_app.ingest_page import IngestPage

    working=tmp_path/"library"; destination=working/"chosen"
    working.mkdir(); destination.mkdir()
    images=[tmp_path/"one.png",tmp_path/"two.png"]
    for image in images:
        image.write_bytes(b"synthetic")
        image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    moves=Mock()
    moves.move.side_effect=lambda path,folder,**_kwargs:SimpleNamespace(
        files=[{"to":str(folder/path.name)}],
    )
    page=SimpleNamespace(
        selected_paths=lambda:list(images),
        settings=SimpleNamespace(working_directory=str(working)),
        state=SimpleNamespace(moves=moves),_run_batch=Mock(),
    )

    with (
        patch.object(QFileDialog,"getExistingDirectory",return_value=str(destination)),
        patch.object(QMessageBox,"question",return_value=QMessageBox.Yes),
    ):
        IngestPage.move_active_to_folder(page)

    operation,label,paths=page._run_batch.call_args.args
    assert paths==images
    assert "selected images" in label
    result=operation(paths,lambda *_:None)
    assert result["processed"]==2
    assert result["moved"]==[str(path) for path in images]
    assert moves.move.call_count==2


@pytest.mark.parametrize("from_editor",[False,True])
@pytest.mark.parametrize("enabled,cancelled",[(True,False),(False,False),(True,True)])
def test_ingest_preparation_fingerprint_step_reuses_scope_and_honors_opt_out(
    tmp_path,monkeypatch,enabled,cancelled,from_editor,
):
    import qt_app.ingest_page as module

    paths=(tmp_path/"one.png",tmp_path/"two.png")
    options=PreparationOptions(read_external_evidence=True,suggest_sdxl_tags=False,
        suggest_plain_language=False,confirm_safe_tags=False,prepare_preferred_descriptions=False)
    settings=AppSettings(ingest_directory=str(tmp_path),
        ingest_create_duplicate_fingerprints=not enabled)
    controls=SimpleNamespace(take_submitted_paths=lambda:paths,
        take_submitted_fingerprints=lambda:enabled,options=lambda:options,
        set_undo_available=Mock(),remember_setup_return=Mock())
    service=Mock()
    service.run.return_value.as_page_result.return_value={"summary_lines":["Prepared"],"errors":[]}
    monkeypatch.setattr(module,"UnifiedPreparationService",Mock(return_value=service))
    monkeypatch.setattr(module,"OperationJournal",Mock())
    monkeypatch.setattr(module,"ensure_capability",lambda *args,**kwargs:True)
    result=SimpleNamespace(cancelled=cancelled,indexed=1,reused=1,issue_count=0,issues=())
    warm=Mock(return_value=result)
    monkeypatch.setattr("core.duplicate_preflight.warm_duplicate_fingerprints",warm)
    outputs=[]
    def batch(operation,label,actual,**kwargs):
        outputs.append(operation(actual,Mock(),lambda:False))
        return True
    page=SimpleNamespace(settings=settings,root=tmp_path,preparation_controls=controls,
        state=SimpleNamespace(knowledge=Mock(),ai=Mock(),duplicates=object()),
        selected_paths=lambda:list(paths),_run_batch=batch)
    editor=SimpleNamespace(preparation_controls=controls,ai_failed=Mock()) if from_editor else None
    if from_editor:
        page.preparation_controls=SimpleNamespace(take_submitted_fingerprints=lambda:not enabled,set_undo_available=Mock())
    module.IngestPage.batch_prepare(page,options=options,paths=paths,editor=editor)
    assert controls.remember_setup_return.call_count==int(not from_editor)
    if not from_editor:
        controls.remember_setup_return.assert_called_once_with(options,paths,enabled)
    assert warm.call_count==int(enabled)
    if enabled:
        assert tuple(warm.call_args.args[1])==paths
        assert warm.call_args.args[2]==tmp_path
    assert service.run.call_count==int(not (enabled and cancelled))
    if enabled and cancelled:
        assert outputs[0]["cancelled"] and outputs[0]["processed"]==0
    elif enabled:
        assert "1 new or refreshed, 1 valid entries reused" in outputs[0]["summary_lines"][0]


def test_month_reuse_duration_round_trips_and_uses_thirty_day_months(tmp_path):
    settings=AppSettings(prepare_ai_skip_value=2,prepare_ai_skip_unit="months")
    path=tmp_path/"settings.json"
    settings.save(path)
    restored=AppSettings.load(path)
    assert restored.prepare_ai_skip_unit=="months"
    options=PreparationOptions(skip_ai_value=restored.prepare_ai_skip_value,skip_ai_unit=restored.prepare_ai_skip_unit)
    assert options.maximum_ai_age_seconds==60*86400


@pytest.mark.parametrize("enabled,cancelled",[(True,False),(False,False),(True,True)])
@pytest.mark.parametrize("from_editor",[False,True])
def test_dataset_fingerprint_step_honors_launching_controls_and_cancellation(tmp_path,monkeypatch,enabled,cancelled,from_editor):
    import qt_app.dataset_page as module
    from core import LibraryProfile,LibraryProfileRegistry,LibraryRole
    paths=(tmp_path/"one.png",)
    settings=AppSettings(ingest_create_duplicate_fingerprints=not enabled)
    options=PreparationOptions(read_external_evidence=True,suggest_sdxl_tags=False,
        suggest_plain_language=False,confirm_safe_tags=False,prepare_preferred_descriptions=False)
    controls=SimpleNamespace(take_submitted_paths=lambda:paths,take_submitted_fingerprints=lambda:enabled,
        options=lambda:options,set_undo_available=Mock(),remember_setup_return=Mock())
    service=Mock();service.run.return_value.as_page_result.return_value={"summary_lines":["Prepared"],"errors":[]}
    monkeypatch.setattr(module,"UnifiedPreparationService",Mock(return_value=service))
    monkeypatch.setattr(module,"OperationJournal",Mock())
    monkeypatch.setattr(module,"ensure_capability",lambda *a,**k:True)
    monkeypatch.setattr(module.DatasetPage,"_storage_scope_ready",lambda *a,**k:True)
    history=SimpleNamespace(operation_id="frozen-dataset-preparation")
    capture=Mock(return_value=history)
    monkeypatch.setattr(module,"capture_operation",capture)
    warm=Mock(return_value=SimpleNamespace(cancelled=cancelled,indexed=1,reused=0,issue_count=0,issues=()))
    monkeypatch.setattr("core.duplicate_preflight.warm_dataset_duplicate_fingerprints",warm)
    outputs=[]
    class Task:
        def __init__(self,work):
            self.work=work
            self.signals=SimpleNamespace(**{key:Mock() for key in ("progress","complete","cancelled","failed")})
    monkeypatch.setattr(module,"CancelableProgressCallTask",Task)
    page=SimpleNamespace(settings=settings,preparation_controls=controls,_preparation_task=None,
        _remember_history_target=Mock(),
        state=SimpleNamespace(knowledge=Mock(),ai=Mock(),duplicates=object(),begin_long_operation=Mock(return_value=(True,""))),
        selected_paths=lambda:list(paths),header=Mock(),update_selection_controls=Mock(),cancel_projection_button=Mock(),
        preparation_progress=Mock(),preparation_complete=Mock(),preparation_cancelled=Mock(),preparation_failed=Mock(),
        pool=SimpleNamespace(start=lambda task:outputs.append(task.work(Mock(),lambda:False))))
    editor=SimpleNamespace(preparation_controls=controls,ai_failed=Mock()) if from_editor else None
    if from_editor:
        page.preparation_controls=SimpleNamespace(take_submitted_fingerprints=lambda:not enabled,set_undo_available=Mock())
    module.DatasetPage.prepare_images(page,options=options,paths=paths,editor=editor)
    assert controls.remember_setup_return.call_count==int(not from_editor)
    if not from_editor:
        controls.remember_setup_return.assert_called_once_with(options,paths,enabled)
    assert tuple(capture.call_args.args[1])==paths
    page._remember_history_target.assert_called_once_with("preparation",paths,history.operation_id)
    assert warm.call_count==int(enabled)
    if enabled:assert tuple(warm.call_args.args[1])==paths
    assert service.run.call_count==int(not (enabled and cancelled))
    if service.run.called:assert service.run.call_args.kwargs["history_operation"] is history
    if enabled and cancelled:assert outputs[0]["cancelled"] and outputs[0]["processed"]==0
    elif enabled:assert "1 new or refreshed" in outputs[0]["summary_lines"][0]


def test_dataset_cache_only_completion_does_not_publish_image_changes(monkeypatch):
    import qt_app.dataset_page as module
    monkeypatch.setattr(module,"should_show_preparation_results",lambda result:False)
    page=SimpleNamespace(state=SimpleNamespace(finish_long_operation=Mock()),
        preparation_controls=SimpleNamespace(discard_setup_return=Mock()),
        cancel_projection_button=Mock(),_refresh_preparation_paths=Mock(),
        _finish_preparation_editor=Mock(return_value=None),update_selection_controls=Mock(),
        _shutdown_requested=False,header=Mock(),_notify_background_work_finished=Mock(),
        _preparation_paths=[Path("image.png")])
    module.DatasetPage.preparation_complete(page,{"skip_followup_state_scan":True,
        "cancelled":True,"summary_lines":["Fingerprint creation paused safely."]})
    page._refresh_preparation_paths.assert_not_called()
    page._finish_preparation_editor.assert_called_once_with(refresh=False)
    page.preparation_controls.discard_setup_return.assert_called_once_with()
    assert page._preparation_paths==[]
