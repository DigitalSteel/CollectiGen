from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest

from core import (
    AppSettings,DatasetManager,ExternalEvidenceImportCheckpointService,
    ExternalEvidenceImportCounts,ExternalEvidenceImportPlanningService,
    ImageAuthorityInitializationService,ImageRecord,MoveHistoryService,
    OperationJournal,TagDatabase,
)
from core.automation_rules import AutomationEngine
from core.external_evidence_import import external_evidence_item_fingerprint
from qt_app.workers import DatasetRefreshWorker


class _Metadata:
    READER_VERSION=1

    def __init__(self,tags=(),plain=()):
        self.tags=list(tags); self.plain=list(plain); self.calls=[]

    def read_embedded_many(self,images):
        self.calls.append(tuple(images))
        return {
            image:{
                "tags":list(self.tags),"plain_language":list(self.plain),
                "generation_info":[],"generation_records":[],
                "raw_generation_fields":{},"standard_metadata":{"FileType":"PNG"},
            }
            for image in images
        }


def _image(path,content=b"synthetic-image"):
    path.write_bytes(content); return path


def test_preview_distinguishes_changed_sources_from_deliberate_reread(tmp_path):
    image=_image(tmp_path/"sample.png")
    image.with_suffix(".txt").write_text("old evidence",encoding="utf-8")
    ImageAuthorityInitializationService(_Metadata(["embedded tag"])).initialize_many([image])
    service=ExternalEvidenceImportPlanningService()

    current=service.build([image],scope_label="selected",mode="changed")
    assert current.reused_count==1
    assert current.reused_paths==(image,) and current.read_paths==()
    assert current.txt_reads==0 and current.metadata_reads==0

    image.with_suffix(".txt").write_text("new and longer evidence",encoding="utf-8")
    changed=service.build([image],scope_label="selected",mode="changed")
    assert changed.txt_reads==1 and changed.metadata_reads==0
    assert changed.items[0].txt_action=="read"
    assert changed.items[0].metadata_action=="reuse"

    reread=service.build([image],scope_label="selected",mode="all")
    assert reread.txt_reads==1 and reread.metadata_reads==1


def test_preview_separates_sources_held_rows_and_stale_scope(tmp_path):
    ready=_image(tmp_path/"ready.png")
    held=_image(tmp_path/"held.png")
    service=ExternalEvidenceImportPlanningService()
    plan=service.build(
        [ready,held],scope_label="current filter",sources=("txt",),
        availability=lambda path:(path==ready,"Synthetic read-only image"),
    )

    assert plan.sources==("txt",)
    assert plan.ready_paths==(ready,)
    assert plan.held_count==1
    assert plan.items[0].metadata_action=="not_selected"
    assert plan.items[1].detail=="Synthetic read-only image"
    assert plan.is_current()

    ready.with_suffix(".txt").write_text("changed after preview",encoding="utf-8")
    assert not plan.is_current()

    metadata_only=service.build(
        [ready],scope_label="current filter",sources=("metadata",),
    )
    ready.with_suffix(".txt").write_text(
        "unselected source changed",encoding="utf-8",
    )
    assert metadata_only.is_current()


def test_cancelled_import_exposes_only_current_durable_resume_checkpoints(
    tmp_path,
):
    first=_image(tmp_path/"first.png")
    second=_image(tmp_path/"second.png")
    planning=ExternalEvidenceImportPlanningService()
    plan=planning.build(
        [first,second],scope_label="selected Ingest images",
        sources=("txt",),mode="all",
    )
    journal=OperationJournal(tmp_path/"operations.jsonl")
    checkpoints=ExternalEvidenceImportCheckpointService(journal)
    session=checkpoints.begin(plan)
    checkpoints.checkpoint(
        session,first,
        counts=ExternalEvidenceImportCounts(
            reread_images=1,source_reads=1,known_tags=2,
        ),
    )
    checkpoints.finish(session,"cancelled",message="Synthetic interruption")

    preview=checkpoints.decorate(planning.build(
        [first,second],scope_label="selected Ingest images",
        sources=("txt",),mode="all",
    ))
    assert preview.resume_operation_id==session.operation_id
    assert preview.resume_completed_paths==(first,)
    assert preview.resume_counts==ExternalEvidenceImportCounts(
        reread_images=1,source_reads=1,known_tags=2,
    )
    assert preview.pending_ready_paths==(second,)
    assert preview.pending_source_reads==1

    resumed=checkpoints.begin(preview)
    assert resumed.resumed and resumed.completed_paths==(first,)
    assert resumed.completed_counts==preview.resume_counts
    operation=journal.latest(
        kind=checkpoints.OPERATION_KIND,statuses=("applying",),
    )
    assert operation is not None and operation.id==session.operation_id
    assert operation.completed==1
    checkpoints.finish(resumed,"complete")
    assert not checkpoints.decorate(preview).resume_operation_id


def test_incomplete_checkpoint_outcome_is_not_resumed_as_exact(tmp_path):
    image=_image(tmp_path/"incomplete-outcome.png")
    planning=ExternalEvidenceImportPlanningService()
    plan=planning.build(
        [image],scope_label="selected Dataset images",
        sources=("metadata",),mode="all",
    )
    journal=OperationJournal(tmp_path/"operations.jsonl")
    checkpoints=ExternalEvidenceImportCheckpointService(journal)
    session=checkpoints.begin(plan)
    journal.append_checkpoint(
        session.operation_id,item=str(image),metadata={
            "contract_version":checkpoints.CONTRACT_VERSION,
            "fingerprint":external_evidence_item_fingerprint(
                image,sources=plan.sources,mode=plan.mode,
                rules_fingerprint=session.rules_fingerprint,
            ),
            "outcome":{"reread_images":1},
        },
    )
    checkpoints.finish(session,"cancelled")

    assert not checkpoints.decorate(plan).resume_available


def test_changed_checkpoint_is_not_offered_as_resumable(tmp_path):
    image=_image(tmp_path/"sample.png")
    caption=image.with_suffix(".txt")
    caption.write_text("previewed",encoding="utf-8")
    planning=ExternalEvidenceImportPlanningService()
    plan=planning.build(
        [image],scope_label="selected Dataset images",
        sources=("txt",),mode="all",
    )
    checkpoints=ExternalEvidenceImportCheckpointService(
        OperationJournal(tmp_path/"operations.jsonl")
    )
    session=checkpoints.begin(plan)
    checkpoints.checkpoint(session,image)
    checkpoints.finish(session,"cancelled")
    caption.write_text("changed after checkpoint",encoding="utf-8")

    current=planning.build(
        [image],scope_label="selected Dataset images",
        sources=("txt",),mode="all",
    )
    assert not checkpoints.decorate(current).resume_operation_id


def test_interrupted_zero_checkpoint_job_reuses_its_exact_operation(tmp_path):
    image=_image(tmp_path/"sample.png")
    plan=ExternalEvidenceImportPlanningService().build(
        [image],scope_label="selected Dataset images",
        sources=("metadata",),mode="all",
    )
    checkpoints=ExternalEvidenceImportCheckpointService(
        OperationJournal(tmp_path/"operations.jsonl")
    )
    first=checkpoints.begin(plan)

    preview=checkpoints.decorate(plan)
    assert preview.resume_operation_id==first.operation_id
    assert preview.resume_count==0 and preview.resume_available
    resumed=checkpoints.begin(preview)
    assert resumed.operation_id==first.operation_id and resumed.resumed


def test_later_terminal_job_supersedes_an_older_matching_resume(tmp_path):
    image=_image(tmp_path/"sample.png")
    plan=ExternalEvidenceImportPlanningService().build(
        [image],scope_label="selected Dataset images",
        sources=("metadata",),mode="all",
    )
    journal=OperationJournal(tmp_path/"operations.jsonl")
    checkpoints=ExternalEvidenceImportCheckpointService(journal)
    first=checkpoints.begin(plan)
    checkpoints.checkpoint(first,image)
    checkpoints.finish(first,"cancelled")
    prior=journal.latest(kind=checkpoints.OPERATION_KIND)
    assert prior is not None
    later=journal.begin(
        checkpoints.OPERATION_KIND,expected=1,metadata=prior.metadata,
    )
    journal.finish(later,"complete")

    assert not checkpoints.decorate(plan).resume_available


def test_rule_change_invalidates_preview_and_saved_checkpoints(tmp_path):
    image=_image(tmp_path/"sample.png")
    rules=["rules-a"]
    planning=ExternalEvidenceImportPlanningService()
    checkpoints=ExternalEvidenceImportCheckpointService(
        OperationJournal(tmp_path/"operations.jsonl"),
        rules_fingerprint_provider=lambda:rules[0],
    )
    preview=checkpoints.decorate(planning.build(
        [image],scope_label="selected Dataset images",
        sources=("metadata",),mode="all",
    ))
    session=checkpoints.begin(preview)
    checkpoints.checkpoint(session,image)
    checkpoints.finish(session,"cancelled")

    rules[0]="rules-b"
    current=checkpoints.decorate(planning.build(
        [image],scope_label="selected Dataset images",
        sources=("metadata",),mode="all",
    ))
    assert current.rules_fingerprint=="rules-b"
    assert not current.resume_available
    with pytest.raises(RuntimeError,match="Automation rules changed"):
        checkpoints.begin(preview)


def test_invalid_sidecar_is_held_without_poisoning_ready_scope_fingerprint(tmp_path):
    ready=_image(tmp_path/"ready.png")
    invalid=_image(tmp_path/"invalid.png")
    invalid.with_suffix(".tags.json").write_text("not json",encoding="utf-8")

    plan=ExternalEvidenceImportPlanningService().build(
        [ready,invalid],scope_label="selected images",sources=("txt",),
    )

    assert plan.ready_paths==(ready,)
    assert plan.held_count==1
    assert "could not be read" in plan.items[1].detail
    assert plan.is_current()


def test_changed_mode_reads_only_the_selected_changed_source(tmp_path):
    image=_image(tmp_path/"changed.png")
    image.with_suffix(".txt").write_text("old evidence",encoding="utf-8")
    metadata=_Metadata(["embedded tag"])
    ImageAuthorityInitializationService(metadata).initialize_many([image])
    metadata.calls.clear()
    image.with_suffix(".txt").write_text("replacement evidence",encoding="utf-8")

    result=ImageAuthorityInitializationService(
        metadata,refresh_external_evidence=True,
        external_evidence_mode="changed",external_evidence_sources=("txt",),
    ).initialize_many([image])

    record=ImageRecord(image)
    assert result.refreshed==1 and result.failed==0
    assert metadata.calls==[]
    assert {item["value"] for item in record.annotation.source["candidate_findings"]}=={
        "replacement evidence","embedded tag",
    }


def test_reread_all_skips_an_exact_noop_sidecar_write(tmp_path,monkeypatch):
    image=_image(tmp_path/"current.png")
    image.with_suffix(".txt").write_text("current evidence",encoding="utf-8")
    metadata=_Metadata(["embedded tag"])
    ImageAuthorityInitializationService(metadata).initialize_many([image])

    def unexpected_write(*_args,**_kwargs):
        raise AssertionError("an exact reread must not rewrite Image Knowledge")

    monkeypatch.setattr(ImageRecord,"save_sidecar",unexpected_write)
    result=ImageAuthorityInitializationService(
        metadata,refresh_external_evidence=True,external_evidence_mode="all",
    ).initialize_many([image])

    assert result.failed==0 and result.refreshed==0 and result.reused==1
    assert result.evidence_counts.reread_images==1
    assert result.evidence_counts.source_reads==2
    assert result.evidence_counts.unchanged_images==1


def test_import_result_classifies_reviewable_evidence(tmp_path):
    image=_image(tmp_path/"classified.png")
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("known tag",category="image")
    record=ImageRecord(image,auto_load=False)
    record.loaded=True
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"ai-only tag","sources":["AI tags"],
    }]
    record.modified=True
    record.save_sidecar(force=True)
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"suppressed tag"}],"merge_rules":[],
    })
    completed=[]
    result=ImageAuthorityInitializationService(
        _Metadata(
            ["known tag","unknown tag","{color} hair","suppressed tag"],
            ["A reviewable description."],
        ),
        knowledge=knowledge,automation_engine=engine,refresh_external_evidence=True,
        external_evidence_mode="all",external_evidence_sources=("metadata",),
    ).initialize_many(
        [image],
        on_external_evidence_complete=lambda _path,_record,counts:
            completed.append(counts),
    )

    counts=result.evidence_counts
    assert completed==[counts]
    assert counts.reread_images==1 and counts.source_reads==1
    assert counts.known_tags==1 and counts.unknown_tags==1
    assert counts.ambiguous_values==1 and counts.descriptions==1
    assert counts.suppressed_values==1
    summary=" ".join(counts.summary_lines(held=2,failed=1))
    assert "skipped 3" in summary and "failed 1" in summary


def test_changed_import_counts_only_the_source_reread_in_this_run(tmp_path):
    image=_image(tmp_path/"one-source-changed.png")
    image.with_suffix(".txt").write_text("current txt candidate",encoding="utf-8")
    ImageAuthorityInitializationService(
        _Metadata(["old metadata candidate"]),
    ).initialize_many([image])
    image.write_bytes(b"metadata-changed-with-image")

    result=ImageAuthorityInitializationService(
        _Metadata(["new metadata candidate"]),refresh_external_evidence=True,
        external_evidence_mode="changed",
        external_evidence_sources=("txt","metadata"),
    ).initialize_many([image])

    assert result.evidence_counts.reread_images==1
    assert result.evidence_counts.source_reads==1
    assert result.evidence_counts.unknown_tags==1


def test_dataset_refresh_worker_imports_only_frozen_paths_and_suppresses_ai(tmp_path):
    first=_image(tmp_path/"first.png")
    second=_image(tmp_path/"second.png")
    first.with_suffix(".txt").write_text("first evidence",encoding="utf-8")
    second.with_suffix(".txt").write_text("second evidence",encoding="utf-8")
    knowledge=TagDatabase(tmp_path/"tags.json")
    manager=DatasetManager(knowledge=knowledge)
    settings=AppSettings(auto_run_wd_on_managed_images=True)
    ai=Mock()
    worker=DatasetRefreshWorker(
        manager,tmp_path,True,knowledge=knowledge,settings=settings,
        operation_journal=OperationJournal(tmp_path/"journal.jsonl"),
        ai_service=ai,refresh_external_evidence=True,
        external_evidence_mode="all",external_evidence_sources=("txt",),
        managed_paths=(first,),run_automatic_ai=False,
    )
    failures=[]; worker.failed.connect(failures.append)

    worker.run()

    assert failures==[]
    assert first.with_suffix(".tags.json").exists()
    assert not second.with_suffix(".tags.json").exists()
    payload=json.loads(first.with_suffix(".tags.json").read_text(encoding="utf-8"))
    assert {item["value"] for item in payload["source"]["candidate_findings"]}=={
        "first evidence",
    }
    assert not ai.mock_calls


def test_dataset_refresh_worker_reuses_and_extends_exact_resume_checkpoints(
    tmp_path,
):
    first=_image(tmp_path/"first.png")
    second=_image(tmp_path/"second.png")
    first.with_suffix(".txt").write_text("first evidence",encoding="utf-8")
    second.with_suffix(".txt").write_text("second evidence",encoding="utf-8")
    ImageAuthorityInitializationService(
        _Metadata(),refresh_external_evidence=True,
        external_evidence_mode="all",external_evidence_sources=("txt",),
    ).initialize_many((first,))
    planning=ExternalEvidenceImportPlanningService()
    plan=planning.build(
        (first,second),scope_label="selected Dataset images",
        sources=("txt",),mode="all",
    )
    checkpoints=ExternalEvidenceImportCheckpointService(
        OperationJournal(tmp_path/"resume-journal.jsonl")
    )
    session=checkpoints.begin(plan)
    checkpoints.checkpoint(session,first)
    checkpoints.finish(session,"cancelled")
    session=checkpoints.begin(checkpoints.decorate(plan))

    knowledge=TagDatabase(tmp_path/"tags.json")
    worker=DatasetRefreshWorker(
        DatasetManager(knowledge=knowledge),tmp_path,True,
        knowledge=knowledge,settings=AppSettings(),
        operation_journal=OperationJournal(tmp_path/"authority-journal.jsonl"),
        refresh_external_evidence=True,external_evidence_mode="all",
        external_evidence_sources=("txt",),managed_paths=(first,second),
        run_automatic_ai=False,
        external_evidence_checkpoint_service=checkpoints,
        external_evidence_checkpoint_session=session,
    )
    failures=[]; worker.failed.connect(failures.append)

    worker.run()

    assert failures==[]
    assert worker._managed_initializer.trusted_existing=={first}
    current=planning.build(
        (first,second),scope_label="selected Dataset images",
        sources=("txt",),mode="all",
    )
    resumed=checkpoints.decorate(current)
    assert set(resumed.resume_completed_paths)=={first,second}


def test_dataset_changed_import_skips_current_rows_without_checkpointing_them(
    tmp_path,
):
    first=_image(tmp_path/"first-current.png")
    second=_image(tmp_path/"second-changed.png")
    first.with_suffix(".txt").write_text("first evidence",encoding="utf-8")
    second.with_suffix(".txt").write_text("old evidence",encoding="utf-8")
    ImageAuthorityInitializationService(
        _Metadata(),refresh_external_evidence=True,
        external_evidence_mode="all",external_evidence_sources=("txt",),
    ).initialize_many((first,second))
    second.with_suffix(".txt").write_text("new evidence",encoding="utf-8")
    planning=ExternalEvidenceImportPlanningService()
    plan=planning.build(
        (first,second),scope_label="selected Dataset images",
        sources=("txt",),mode="changed",
    )
    journal=OperationJournal(tmp_path/"resume-journal.jsonl")
    checkpoints=ExternalEvidenceImportCheckpointService(journal)
    session=checkpoints.begin(plan)
    first_mtime=first.with_suffix(".tags.json").stat().st_mtime_ns

    knowledge=TagDatabase(tmp_path/"tags.json")
    worker=DatasetRefreshWorker(
        DatasetManager(knowledge=knowledge),tmp_path,True,
        knowledge=knowledge,settings=AppSettings(),
        operation_journal=OperationJournal(tmp_path/"authority-journal.jsonl"),
        refresh_external_evidence=True,external_evidence_mode="changed",
        external_evidence_sources=("txt",),managed_paths=(first,second),
        run_automatic_ai=False,
        external_evidence_checkpoint_service=checkpoints,
        external_evidence_checkpoint_session=session,
    )
    failures=[]; worker.failed.connect(failures.append)

    worker.run()

    operation=journal.latest(kind=checkpoints.OPERATION_KIND)
    assert failures==[] and worker._managed_initializer.trusted_existing=={first}
    assert first.with_suffix(".tags.json").stat().st_mtime_ns==first_mtime
    assert operation is not None and operation.expected==1 and operation.completed==1


def test_dataset_dialog_freezes_selected_and_folder_scopes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.external_evidence_import_dialog import ExternalEvidenceImportDialog

    app=QApplication.instance() or QApplication([])
    folder=tmp_path/"nested"; folder.mkdir()
    first=_image(tmp_path/"first.png")
    second=_image(folder/"second.png")
    profile=SimpleNamespace(stable_id="library-a",name="Library A")
    manager=SimpleNamespace(images=[first,second])
    availability=SimpleNamespace(ready_for_write=True,detail="",recovery="")
    dataset=SimpleNamespace(
        images=[first,second],roots=(tmp_path,),
        scoped_profile_managers=lambda:iter(((profile,manager),)),
        profile_manager=lambda _library_id:(profile,manager),
        storage_availability=lambda _path:availability,
    )
    state=SimpleNamespace(jobs=SimpleNamespace(active=lambda:[]))
    dialog=ExternalEvidenceImportDialog(
        state,context_label="Dataset",all_paths=dataset.images,
        roots=dataset.roots,selected=(second,),filtered=(first,second),
        named_scopes=((profile.stable_id,profile.name,manager.images),),
        whole_scope_label="All included libraries",
        availability=lambda _path:(True,""),
    )
    try:
        paths,label=dialog._scope_paths()
        assert paths==(second,) and label=="selected Dataset images"

        folder_index=next(
            index for index in range(dialog.scope.count())
            if tuple(dialog.scope.itemData(index) or ())[0]=="folder"
        )
        dialog.scope.setCurrentIndex(folder_index); dialog._folder=folder
        paths,label=dialog._scope_paths()
        assert paths==(second,) and str(folder) in label

        plan=ExternalEvidenceImportPlanningService().build(
            paths,scope_label=label,mode="all",
            availability=dialog._availability,
        )
        dialog._preview_complete(plan); app.processEvents()
        assert dialog.plan is plan
        assert dialog.import_button.isEnabled()
        assert "never silently confirmed" not in dialog.summary.text().casefold()
        assert "reviewable" in dialog.summary.text().casefold()
        resumed=replace(
            plan,resume_operation_id="op_synthetic",
            resume_completed_paths=(second,),
        )
        dialog._preview_complete(resumed); app.processEvents()
        assert dialog.import_button.text()=="Resume External Evidence"
        assert not dialog.import_button.isEnabled()
        assert "resume 1 verified checkpoint" in dialog.summary.text().casefold()
        assert "no remaining work" in dialog.summary.text().casefold()
        dialog.plan=None; dialog._closing=True
        dialog._preview_complete(plan)
        assert dialog.plan is None
    finally:
        dialog.close(); app.processEvents()


def test_ingest_dialog_has_exact_contextual_scopes_without_library_duplicates(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.external_evidence_import_dialog import ExternalEvidenceImportDialog

    app=QApplication.instance() or QApplication([])
    nested=tmp_path/"nested"; nested.mkdir()
    first=_image(tmp_path/"first.png")
    second=_image(nested/"second.png")
    third=_image(nested/"third.png")
    state=SimpleNamespace(jobs=SimpleNamespace(active=lambda:[]))
    bulk_availability=Mock(return_value={
        first:(True,""),second:(True,""),third:(True,""),
    })
    dialog=ExternalEvidenceImportDialog(
        state,context_label="Ingest",all_paths=(first,second,third),
        roots=(tmp_path,),selected=(second,),filtered=(first,second),
        availability_many=bulk_availability,
        whole_scope_label="All incoming images in the Ingest folder",
    )
    try:
        labels=[dialog.scope.itemText(index) for index in range(dialog.scope.count())]
        assert labels==[
            "Selected Ingest images (1)",
            "Current Ingest search and filters (2)",
            "All incoming images in the Ingest folder (3)",
            "Folder within Ingest…",
        ]
        assert dialog._scope_paths()==((second,),"selected Ingest images")
        dialog.scope.setCurrentIndex(1)
        assert dialog._scope_paths()==(
            (first,second),"current Ingest search and filters",
        )
        dialog.scope.setCurrentIndex(2)
        assert dialog._scope_paths()==(
            (first,second,third),"all incoming images in the ingest folder",
        )
        dialog.scope.setCurrentIndex(3); dialog._folder=nested
        assert dialog._scope_paths()==(
            (second,third),f"folder {nested}",
        )
        dialog.scope.setCurrentIndex(0)
        pool=Mock(); pool.start.side_effect=lambda task:task.run()
        with patch(
            "qt_app.external_evidence_import_dialog.QThreadPool.globalInstance",
            return_value=pool,
        ):
            dialog._build_preview(); app.processEvents()
        bulk_availability.assert_called_once_with((second,))
        assert dialog.plan is not None and dialog.plan.ready_paths==(second,)
    finally:
        dialog.close(); app.processEvents()


def test_ingest_import_runs_only_the_frozen_evidence_plan(tmp_path):
    import qt_app.ingest_page as ingest_module
    from core.history_configuration import HistoryBindingResult

    image=_image(tmp_path/"incoming.png")
    image.with_suffix(".txt").write_text("incoming evidence",encoding="utf-8")
    plan=ExternalEvidenceImportPlanningService().build(
        [image],scope_label="selected Ingest images",sources=("txt",),mode="changed",
    )
    ready=SimpleNamespace(ready_for_write=True,detail="",recovery="")
    captured={}
    page=SimpleNamespace(
        images=[image],state=SimpleNamespace(knowledge=object(),
            history_configuration=SimpleNamespace(resolve=lambda **kwargs:HistoryBindingResult("not_configured","Synthetic source"))),
        _evidence_availability=lambda status:
            ingest_module.IngestPage._evidence_availability(status),
    )
    def run_batch(operation,label,paths,**kwargs):
        captured.update(operation=operation,label=label,paths=tuple(paths),kwargs=kwargs)
        return True
    page._run_batch=run_batch
    result=SimpleNamespace(
        created=1,refreshed=0,reused=0,failed=0,issues=[],cancelled=False,
        evidence_counts=ExternalEvidenceImportCounts(
            reread_images=1,source_reads=1,unknown_tags=1,
        ),
    )
    initializer=Mock(); initializer.initialize_many.return_value=result
    inspector=Mock(); inspector.inspect_images.return_value={image:ready}
    session=SimpleNamespace(
        operation_id="op_synthetic",completed_paths=(),resumed=False,
        current_paths=(),
        completed_counts=ExternalEvidenceImportCounts(),
    )
    checkpoints=Mock(); checkpoints.begin.return_value=session
    with (
        patch.object(ingest_module,"LibraryStorageInspector",return_value=inspector),
        patch.object(ingest_module,"ImageAuthorityInitializationService",return_value=initializer) as service,
        patch.object(ingest_module,"OperationJournal",return_value=object()),
        patch.object(
            ingest_module,"ExternalEvidenceImportCheckpointService",
            return_value=checkpoints,
        ),
    ):
        ingest_module.IngestPage._start_external_evidence_import(page,plan)
        outcome=captured["operation"](
            list(captured["paths"]),lambda *_args:None,lambda:False,
        )
        initializer.initialize_many.reset_mock()
        inspector.inspect_images.return_value={
            image:SimpleNamespace(
                ready_for_write=False,detail="Synthetic read-only image",
                recovery="Restore write access.",
            )
        }
        with pytest.raises(RuntimeError,match="became unavailable"):
            captured["operation"](
                list(captured["paths"]),lambda *_args:None,lambda:False,
            )

    assert captured["paths"]==(image,)
    assert captured["kwargs"]["completion_context"]=="external_evidence"
    service.assert_called_once_with(
        knowledge=page.state.knowledge,journal=service.call_args.kwargs["journal"],
        gather_source_evidence=True,refresh_external_evidence=True,
        external_evidence_mode="changed",external_evidence_sources=("txt",),
        trusted_existing=set(),
    )
    initializer.initialize_many.assert_not_called()
    checkpoints.finish.assert_called_once_with(
        session,"complete",message="External evidence import completed.",
        result={
            "resumed":False,"resume_count":0,"created":1,"refreshed":0,
            "reused":0,"failed":0,
            "reread_images":1,"source_reads":1,"unchanged_images":0,
            "known_tags":0,"unknown_tags":1,"ambiguous_values":0,
            "conflicted_values":0,"descriptions":0,"suppressed_values":0,
        },
    )
    assert outcome["processed"]==1 and outcome["skipped"]==0
    assert "attributed and reviewable" in outcome["summary_lines"][-1]


def test_ingest_import_rechecks_the_frozen_scope_before_reading(tmp_path):
    import qt_app.ingest_page as ingest_module
    from core.history_configuration import HistoryBindingResult

    image=_image(tmp_path/"incoming.png")
    caption=image.with_suffix(".txt")
    caption.write_text("previewed evidence",encoding="utf-8")
    plan=ExternalEvidenceImportPlanningService().build(
        [image],scope_label="selected Ingest images",sources=("txt",),
    )
    captured={}
    page=SimpleNamespace(images=[image],
        state=SimpleNamespace(history_configuration=SimpleNamespace(resolve=lambda **kwargs:HistoryBindingResult("not_configured","Synthetic source"))),
        _run_batch=lambda operation,_label,_paths,**_kwargs:captured.setdefault("operation",operation))

    ingest_module.IngestPage._start_external_evidence_import(page,plan)
    caption.write_text("changed after preview",encoding="utf-8")

    with pytest.raises(RuntimeError,match="scope changed"):
        captured["operation"]([image],lambda *_args:None,lambda:False)


def test_ingest_page_exposes_the_persistent_evidence_import_entry(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    settings=AppSettings(ingest_directory=str(tmp_path))
    state=SimpleNamespace(
        settings=settings,knowledge=TagDatabase(tmp_path/"tags.json"),
        moves=MoveHistoryService(tmp_path/"moves.json",recover=False),
    )
    page=IngestPage(state)
    try:
        assert page.import_external_evidence_button.text()==(
            "Import External Evidence…"
        )
        assert page.import_external_evidence_button.isEnabled()
        assert "exact incoming-image scope" in (
            page.import_external_evidence_button.accessibleDescription()
        )
    finally:
        page.close(); app.processEvents()
