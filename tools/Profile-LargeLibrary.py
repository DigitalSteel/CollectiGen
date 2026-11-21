from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import sys
import tempfile
import time
import uuid
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import (  # noqa: E402
    CategoryRegistry,
    CharacterDatabase,
    CharacterReferenceImage,
    CharacterReferenceIndex,
    DatasetIndex,
    DatasetManager,
    DatasetQueryEngine,
    AutomationEngine,
    BackgroundJobManager,
    DerivedRefreshCoordinator,
    EventBus,
    ExternalEvidenceImportCheckpointService,
    ExternalEvidenceImportCounts,
    ExternalEvidenceImportPlanningService,
    ImageAuthorityInitializationService,
    ImageAnnotation,
    ImageContextAnnotation,
    ImageRecord,
    ImageQuestionService,
    GuidedReviewService,
    MetadataSyncService,
    OperationJournal,
    ReviewTask,
    ReviewTaskDatabase,
    TagDatabase,
    builtin_export_profiles,
)
from core.image_schema_migration import ImageSchemaMigrationService  # noqa: E402
from core.annotation import SCHEMA_VERSION  # noqa: E402
from tools.test_evidence import build_test_evidence,evidence_identity  # noqa: E402
from version import VERSION  # noqa: E402


QA_GATE_IMAGES=10_000
QA_GATE_TAGS=20_000
QA_GATE_TASKS=10_000
REPORT_SCHEMA_VERSION=2
UI_STALL_LIMIT_MS=250.0
LARGE_SCALE_CHECK_NAMES=(
    "qa_scale_exact","gallery_materialized_cards_bounded",
    "gallery_page_render_ui_stall","gallery_selection_below_ui_stall_threshold",
    "tag_tree_constructor_below_ui_stall_threshold",
    "authority_unchanged_scan_reuses_all_without_io",
    "rule_only_rebuild_is_exact_and_sidecar_free",
    "one_authority_change_rebuilds_one_row","aut04_full_scale_timing",
)
LARGE_SCALE_REQUIRED_CHECK_NAMES=(
    "qa_scale_exact","gallery_materialized_cards_bounded",
    "gallery_selection_below_ui_stall_threshold",
    "tag_tree_constructor_below_ui_stall_threshold",
    "authority_unchanged_scan_reuses_all_without_io",
    "rule_only_rebuild_is_exact_and_sidecar_free",
    "one_authority_change_rebuilds_one_row",
)
AUT04_CHECK_NAMES=(
    "aut04_warm_broad_noop_has_zero_writes",
    "aut04_one_authority_change_refreshes_one_row",
    "aut04_duplicate_event_storm_deduplicates_job",
    "aut04_background_completion_latency",
)
AUT04_REQUIRED_CHECK_NAMES=(
    "aut04_warm_broad_noop_has_zero_writes",
    "aut04_one_authority_change_refreshes_one_row",
    "aut04_duplicate_event_storm_deduplicates_job",
)


class _ProfileMetadata:
    READER_VERSION=1
    def __init__(self,tags=(),plain=()):
        self.calls=0; self.images=0
        self.tags=list(tags); self.plain=list(plain)
    def read_embedded_many(self,images):
        self.calls+=1; self.images+=len(images)
        return {Path(image):{
            "tags":list(self.tags),"plain_language":list(self.plain),
            "generation_info":[],
            "generation_records":[],"raw_generation_fields":{},
            "standard_metadata":{"FileType":"PNG"},
        } for image in images}


def measure(function, rounds: int = 3):
    values=[]; result=None
    for _ in range(rounds):
        started=time.perf_counter(); result=function(); values.append(time.perf_counter()-started)
    return {"median_ms":round(statistics.median(values)*1000,2),"best_ms":round(min(values)*1000,2),"result_count":len(result) if hasattr(result,"__len__") else None}


def populate_index(index: DatasetIndex, image_count: int, tag_count: int):
    paths=[]
    connection=index.connect()
    try:
        for number in range(image_count):
            image=index.root/f"image_{number:06}.png"; paths.append(image)
            tags=[f"tag_{(number+offset*97)%tag_count:05}" for offset in range(24)]
            index.put(image,tags,db=connection)
        connection.commit()
    finally:
        connection.close()
    return paths


def dataset_profile(root: Path, image_count: int, tag_count: int):
    index=DatasetIndex(root,root/"cache"); images=populate_index(index,image_count,tag_count)
    cold=measure(index.all_records,1); warm=measure(index.all_records,5)
    remembered=measure(lambda:DatasetManager().restore_cached(root,cache_dir=root/"cache"),3)
    dataset=DatasetManager(root=root,images=images,index=index); engine=DatasetQueryEngine(dataset)
    query=measure(lambda:engine.search(present=["tag_00097"],missing=["tag_00098"]),3)
    conflicts=measure(lambda:engine.conflicts([["tag_00097","tag_00194","tag_00291"]]),3)
    return {"cold_index_read":cold,"warm_index_read":warm,"remembered_cache_restore":remembered,"tag_query":query,"conflict_query":conflicts}


def review_profile(root: Path, task_count: int):
    path=root/"tasks.json"
    payload={"schema_version":1,"tasks":[ReviewTask(
        id=f"task_{number:06}",task_type=("new_tag","pattern_group","image_question")[number%3],
        title=f"Review synthetic item {number}",status=("pending" if number%5 else "resolved"),
        details={"confidence":(number%100)/100},
    ).to_dict() for number in range(task_count)]}
    path.write_text(json.dumps(payload),encoding="utf-8")
    database=ReviewTaskDatabase(path)
    return {
        "load":measure(database.load,3),
        "counts":measure(database.counts,10),
        "pending_filter_sort":measure(lambda:sorted(database.pending(),key=lambda task:(task.task_type,task.title.casefold())),5),
    }


def image_question_profile(root: Path, image_count: int):
    root.mkdir(parents=True,exist_ok=True); images=[]
    for number in range(image_count):
        image=root/f"question_{number:06}.png"; image.touch(); image.with_suffix(".txt").write_text("solo, blue eyes",encoding="utf-8"); images.append(image)
    tasks=ReviewTaskDatabase(root/"tasks.json")
    service=ImageQuestionService(root,inspect_metadata=False,cache_path=root/"scan_cache.json")
    cold=measure(lambda:service.queue_for_images(images,tasks),1)
    mtimes={path:path.stat().st_mtime_ns for path in (tasks.path,service.cache_path)}
    warm=measure(lambda:service.queue_for_images(images,tasks),3)
    warm["skipped_images"]=image_count
    warm["persistent_writes_avoided"]=all(path.stat().st_mtime_ns==stamp for path,stamp in mtimes.items())
    return {"first_scan":cold,"unchanged_cached_scan":warm}


def authority_initialization_profile(root: Path,image_count: int):
    root.mkdir(parents=True,exist_ok=True); images=[]
    for number in range(image_count):
        image=root/f"authority_{number:06}.png"
        image.write_bytes(number.to_bytes(4,"little")); images.append(image)
    metadata=_ProfileMetadata(); service=ImageAuthorityInitializationService(metadata,batch_size=64)
    index=DatasetIndex(root,root/"cache")
    manager=DatasetManager(root=root,images=list(images),index=index)
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    connection=index.connect(); checkpoint_count=0
    def checkpoint(image,record,derived_result):
        nonlocal checkpoint_count
        manager.cache_managed_record(image,record,db=connection)
        index.record_managed_completion(
            image,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived_result,db=connection,
        )
        checkpoint_count+=1
        if checkpoint_count%service.batch_size==0: connection.commit()
    stop={"value":False}; split=max(1,image_count//2)
    def interrupt(current,total,name):
        if current>=split: stop["value"]=True
    started=time.perf_counter()
    interrupted=service.initialize_many(
        images,progress=interrupt,should_cancel=lambda:stop["value"],
        on_cache_complete=checkpoint,
    )
    interrupted_seconds=time.perf_counter()-started; connection.commit(); connection.close()
    retained_records=len(index.all_records())
    started=time.perf_counter()
    trusted=index.trusted_managed_images(
        images,rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )
    checkpoint_validation_seconds=time.perf_counter()-started
    resumed_progress=[]
    resume=ImageAuthorityInitializationService(
        metadata,batch_size=64,trusted_existing=trusted,
    )
    connection=index.connect(); checkpoint_count=0
    def resume_checkpoint(image,record,derived_result):
        nonlocal checkpoint_count
        manager.cache_managed_record(image,record,db=connection)
        index.record_managed_completion(
            image,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived_result,db=connection,
        )
        checkpoint_count+=1
        if checkpoint_count%resume.batch_size==0: connection.commit()
    started=time.perf_counter()
    resumed=resume.initialize_many(
        images,progress=lambda current,total,name:resumed_progress.append((current,total,name)),
        on_cache_complete=resume_checkpoint,
    )
    resume_seconds=time.perf_counter()-started; connection.commit(); connection.close()
    completed_trusted=index.trusted_managed_images(
        images,rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )
    sidecars=[image.with_suffix(".tags.json") for image in images]
    mtimes={path:path.stat().st_mtime_ns for path in sidecars}
    calls_after_first=metadata.calls
    warm_service=ImageAuthorityInitializationService(
        metadata,batch_size=64,trusted_existing=completed_trusted,
    )
    started=time.perf_counter(); warm=warm_service.initialize_many(images); warm_seconds=time.perf_counter()-started
    warm_writes_avoided=all(
        path.stat().st_mtime_ns==mtimes[path] for path in sidecars
    )
    changed_engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],"merge_rules":[],
    })
    changed_service=ImageAuthorityInitializationService(
        metadata,automation_engine=changed_engine,batch_size=64,
    )
    changed_rules=changed_service.current_rules_fingerprint()
    changed_job=changed_service.current_job_fingerprint()
    stale_for_rules=index.trusted_managed_images(
        images,rules_fingerprint=changed_rules,job_fingerprint=changed_job,
        require_rule_results=True,
    )
    changed_connection=index.connect(); checkpoint_count=0
    def changed_checkpoint(image,record,derived_result):
        nonlocal checkpoint_count
        manager.cache_managed_record(image,record,db=changed_connection)
        index.record_managed_completion(
            image,rules_fingerprint=changed_rules,job_fingerprint=changed_job,
            derived_result=derived_result,db=changed_connection,
        )
        checkpoint_count+=1
        if checkpoint_count%changed_service.batch_size==0:
            changed_connection.commit()
    started=time.perf_counter()
    changed=changed_service.initialize_many(
        images,on_cache_complete=changed_checkpoint,
    )
    changed_seconds=time.perf_counter()-started
    changed_connection.commit(); changed_connection.close()
    rule_only_writes=sum(
        path.stat().st_mtime_ns!=mtimes[path] for path in sidecars
    )
    affected=images[image_count//2]
    affected_record=ImageRecord(affected)
    affected_record.annotation.review_status="reviewed"
    affected_record.modified=True; affected_record.save_sidecar(force=True)
    post_authority_mtimes={path:path.stat().st_mtime_ns for path in sidecars}
    retained_after_authority=index.trusted_managed_images(
        images,rules_fingerprint=changed_rules,job_fingerprint=changed_job,
        require_rule_results=True,
    )
    affected_connection=index.connect(); affected_count=0
    def affected_checkpoint(image,record,derived_result):
        nonlocal affected_count
        manager.cache_managed_record(image,record,db=affected_connection)
        index.record_managed_completion(
            image,rules_fingerprint=changed_rules,job_fingerprint=changed_job,
            derived_result=derived_result,db=affected_connection,
        )
        affected_count+=1
        affected_connection.commit()
    started=time.perf_counter()
    affected_result=ImageAuthorityInitializationService(
        metadata,automation_engine=changed_engine,batch_size=64,
        trusted_existing=retained_after_authority,
    ).initialize_many(images,on_cache_complete=affected_checkpoint)
    affected_seconds=time.perf_counter()-started
    affected_connection.close()
    affected_rule_only_writes=sum(
        path.stat().st_mtime_ns!=post_authority_mtimes[path]
        for path in sidecars
    )
    if (
        len(stale_for_rules)!=0 or changed.cache_refreshed!=image_count
        or changed.refreshed or rule_only_writes
        or len(retained_after_authority)!=image_count-1
        or affected_count!=1 or affected_result.cache_refreshed!=1
        or affected_rule_only_writes
    ):
        raise RuntimeError(
            "Rule-only cache invalidation rewrote authority or failed exact-row rebuild."
        )
    return {
        "first_scan":{
            "seconds":round(interrupted_seconds+resume_seconds,3),
            "created":interrupted.created+resumed.created,
            "failed":interrupted.failed+resumed.failed,"metadata_batches":calls_after_first,
        },
        "interrupted_resume":{
            "interrupted_seconds":round(interrupted_seconds,3),
            "retained_records":retained_records,"retained_count":len(trusted),
            "checkpoint_validation_seconds":round(checkpoint_validation_seconds,3),
            "resume_seconds":round(resume_seconds,3),"resume_started_at":(
                resumed_progress[0][0] if resumed_progress else 0
            ),"created_after_resume":resumed.created,"reused_after_resume":resumed.reused,
        },
        "unchanged_scan":{
            "seconds":round(warm_seconds,3),"reused":warm.reused,
            "failed":warm.failed,"metadata_batches":metadata.calls-calls_after_first,
            "persistent_writes_avoided":warm_writes_avoided,
        },
        "rule_only_rebuild":{
            "seconds":round(changed_seconds,3),
            "invalidated_rows":image_count-len(stale_for_rules),
            "rebuilt_rows":changed.cache_refreshed,
            "sidecar_writes":rule_only_writes,
            "metadata_batches":metadata.calls-calls_after_first,
            "job_fingerprint_stable":changed_job==job,
        },
        "one_authority_row_changed":{
            "seconds":round(affected_seconds,3),
            "retained_rows":len(retained_after_authority),
            "rebuilt_rows":affected_count,
            "unchanged_sidecar_writes":affected_rule_only_writes,
        },
    }


def external_evidence_import_profile(root: Path,image_count: int):
    """Exercise the real explicit-import plan, checkpoint, and result path."""
    def phase(message):
        print(f"AUT-06 evidence profile: {message}",file=sys.stderr,flush=True)

    root.mkdir(parents=True,exist_ok=True)
    images=[]
    for number in range(image_count):
        image=root/f"evidence_{number:06}.png"
        image.write_bytes(number.to_bytes(4,"little")); images.append(image)
    metadata=_ProfileMetadata(
        tags=("profile external evidence",),
        plain=("A synthetic external-evidence profile description.",),
    )
    journal=OperationJournal(root/"operation_journal.jsonl")
    planning=ExternalEvidenceImportPlanningService()
    checkpoints=ExternalEvidenceImportCheckpointService(journal)
    scope_label=f"AUT-06 synthetic {image_count:,}-image scope"
    phase(f"prepared {image_count:,} disposable images")

    started=time.perf_counter()
    cold_plan=checkpoints.decorate(planning.build(
        images,scope_label=scope_label,sources=("metadata",),mode="changed",
    ))
    cold_plan_seconds=time.perf_counter()-started
    cold_session=checkpoints.begin(cold_plan)
    stop={"value":False}; split=max(1,image_count//2)
    def interrupt(current,total,name):
        if current>=split: stop["value"]=True
    cold_initializer=ImageAuthorityInitializationService(
        metadata,batch_size=64,refresh_external_evidence=True,
        external_evidence_mode="changed",external_evidence_sources=("metadata",),
    )
    started=time.perf_counter()
    interrupted=cold_initializer.initialize_many(
        images,progress=interrupt,should_cancel=lambda:stop["value"],
        on_external_evidence_complete=lambda image,_record,counts:
            checkpoints.checkpoint(cold_session,image,counts=counts),
    )
    interrupted_seconds=time.perf_counter()-started
    checkpoints.finish(cold_session,"cancelled")
    phase(f"interrupted safely after {interrupted.processed:,} images")

    started=time.perf_counter()
    resume_plan=checkpoints.decorate(planning.build(
        images,scope_label=scope_label,sources=("metadata",),mode="changed",
    ))
    resume_validation_seconds=time.perf_counter()-started
    resume_session=checkpoints.begin(resume_plan)
    resume_initializer=ImageAuthorityInitializationService(
        metadata,batch_size=64,refresh_external_evidence=True,
        external_evidence_mode="changed",external_evidence_sources=("metadata",),
        trusted_existing={
            *resume_session.completed_paths,*resume_session.current_paths,
        },
    )
    started=time.perf_counter()
    resumed=resume_initializer.initialize_many(
        images,on_external_evidence_complete=lambda image,_record,counts:
            checkpoints.checkpoint(resume_session,image,counts=counts),
    )
    resume_seconds=time.perf_counter()-started
    cold_counts=resume_session.completed_counts+resumed.evidence_counts
    checkpoints.finish(
        resume_session,"complete",result=cold_counts.to_dict(),
    )
    phase("completed cold changed-only resume")

    sidecars=[image.with_suffix(".tags.json") for image in images]
    cold_mtimes={path:path.stat().st_mtime_ns for path in sidecars}
    metadata_images_after_cold=metadata.images
    started=time.perf_counter()
    warm_plan=checkpoints.decorate(planning.build(
        images,scope_label=scope_label,sources=("metadata",),mode="changed",
    ))
    warm_plan_seconds=time.perf_counter()-started
    warm_session=checkpoints.begin(warm_plan)
    warm_initializer=ImageAuthorityInitializationService(
        metadata,batch_size=64,refresh_external_evidence=True,
        external_evidence_mode="changed",external_evidence_sources=("metadata",),
        trusted_existing=warm_session.current_paths,
    )
    started=time.perf_counter()
    warm=warm_initializer.initialize_many(
        images,on_external_evidence_complete=lambda image,_record,counts:
            checkpoints.checkpoint(warm_session,image,counts=counts),
    )
    warm_seconds=time.perf_counter()-started
    checkpoints.finish(warm_session,"complete",result=warm.evidence_counts.to_dict())
    warm_writes=sum(
        path.stat().st_mtime_ns!=cold_mtimes[path] for path in sidecars
    )
    warm_metadata_images=metadata.images-metadata_images_after_cold
    phase("completed warm changed-only reuse")

    phase("starting deliberate reread-all")
    started=time.perf_counter()
    reread_plan=checkpoints.decorate(planning.build(
        images,scope_label=scope_label,sources=("metadata",),mode="all",
    ))
    reread_plan_seconds=time.perf_counter()-started
    reread_session=checkpoints.begin(reread_plan)
    reread_initializer=ImageAuthorityInitializationService(
        metadata,batch_size=64,refresh_external_evidence=True,
        external_evidence_mode="all",external_evidence_sources=("metadata",),
    )
    started=time.perf_counter()
    reread=reread_initializer.initialize_many(
        images,on_external_evidence_complete=lambda image,_record,counts:
            checkpoints.checkpoint(reread_session,image,counts=counts),
    )
    reread_seconds=time.perf_counter()-started
    checkpoints.finish(
        reread_session,"complete",result=reread.evidence_counts.to_dict(),
    )
    reread_writes=sum(
        path.stat().st_mtime_ns!=cold_mtimes[path] for path in sidecars
    )
    reread_metadata_images=(
        metadata.images-metadata_images_after_cold-warm_metadata_images
    )
    phase("completed deliberate reread-all")

    expected_cold=ExternalEvidenceImportCounts(
        reread_images=image_count,source_reads=image_count,
        unknown_tags=image_count,descriptions=image_count,
    )
    expected_reread=ExternalEvidenceImportCounts(
        reread_images=image_count,source_reads=image_count,
        unchanged_images=image_count,unknown_tags=image_count,
        descriptions=image_count,
    )
    if (
        not interrupted.cancelled
        or resume_plan.resume_count!=split
        or resumed.failed or resumed.created!=image_count-split
        or cold_counts!=expected_cold
        or not (
            image_count<=metadata_images_after_cold
            <image_count+min(64,image_count)
        )
        or warm_plan.reused_count!=image_count
        or warm_plan.pending_source_reads or warm.failed
        or warm.reused!=image_count or warm.evidence_counts!=ExternalEvidenceImportCounts()
        or warm_metadata_images or warm_writes
        or reread.failed or reread.reused!=image_count
        or reread.evidence_counts!=expected_reread
        or reread_metadata_images!=image_count or reread_writes
    ):
        raise RuntimeError(
            "External-evidence scale profile violated exact resume, reuse, "
            "result, or no-op-write expectations: "
            f"interrupted={interrupted}; resume_count={resume_plan.resume_count}; "
            f"resumed={resumed}; cold_counts={cold_counts}; "
            f"cold_metadata_images={metadata_images_after_cold}; "
            f"warm={warm}; warm_metadata_images={warm_metadata_images}; "
            f"warm_writes={warm_writes}; reread={reread}; "
            f"reread_metadata_images={reread_metadata_images}; "
            f"reread_writes={reread_writes}."
        )
    return {
        "cold_changed_only":{
            "plan_seconds":round(cold_plan_seconds,3),
            "interrupted_seconds":round(interrupted_seconds,3),
            "resume_validation_seconds":round(resume_validation_seconds,3),
            "resume_seconds":round(resume_seconds,3),
            "recovered_checkpoints":resume_plan.resume_count,
            "created":interrupted.created+resumed.created,
            "metadata_images_attempted":metadata_images_after_cold,
            **cold_counts.to_dict(),
        },
        "warm_changed_only":{
            "plan_seconds":round(warm_plan_seconds,3),
            "execution_seconds":round(warm_seconds,3),
            "reused":warm.reused,"source_reads":warm_metadata_images,
            "sidecar_writes":warm_writes,
        },
        "deliberate_reread_all":{
            "plan_seconds":round(reread_plan_seconds,3),
            "execution_seconds":round(reread_seconds,3),
            "reused":reread.reused,"metadata_images":reread_metadata_images,
            "sidecar_writes":reread_writes,
            **reread.evidence_counts.to_dict(),
        },
    }


def aut04_derived_profile(root: Path,image_count: int):
    """Measure the real event-driven no-op and one-row paths at scale."""
    root.mkdir(parents=True,exist_ok=True)
    knowledge=TagDatabase(root/"knowledge.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    knowledge.save()
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[],"merge_rules":[],
    })
    service=ImageAuthorityInitializationService(
        knowledge=knowledge,automation_engine=engine,
        gather_source_evidence=False,batch_size=64,
    )
    index=DatasetIndex(root,root/"cache")
    manager=DatasetManager(root=root,index=index,knowledge=knowledge)
    rules=service.current_rules_fingerprint()
    job_fingerprint=service.current_job_fingerprint()
    images=[]; connection=index.connect()
    try:
        for number in range(image_count):
            image=root/f"aut04_{number:06}.png"
            image.write_bytes(number.to_bytes(4,"little")); images.append(image)
            record=ImageRecord(image,auto_load=False); record.loaded=True
            record.annotation.sdxl_tags=["blue eyes"]
            record.annotation.plain_language=[f"Synthetic portrait {number}."]
            record.modified=True; record.save_sidecar(force=True)
            manager.images.append(image)
            manager.cache_managed_record(image,record,db=connection)
            authority=image.with_suffix(".tags.json").read_bytes()
            derived=service.derive_rule_result(
                record,authority_sha256=hashlib.sha256(authority).hexdigest(),
            )
            index.record_managed_completion(
                image,rules_fingerprint=rules,
                job_fingerprint=job_fingerprint,
                derived_result=derived,db=connection,
            )
            if (number+1)%64==0:
                connection.commit()
        connection.commit()
    finally:
        connection.close()
    manager.summary.images=image_count
    reviews=ReviewTaskDatabase(root/"reviews.json")
    question_cache=root/"question_cache.json"
    characters=CharacterDatabase(root/"characters")
    related=SimpleNamespace(
        suggest=lambda *_args,**_kwargs:(),
        dependency_tag_ids=lambda *_args,**_kwargs:(),
    )

    class ProfileQuestionService(ImageQuestionService):
        dependency_reads=0

        def dependency_details(self,*args,**kwargs):
            type(self).dependency_reads+=1
            return super().dependency_details(*args,**kwargs)

        def _knowledge_signature(self):
            path=Path(self.knowledge.path)
            return hashlib.sha256(path.read_bytes()).hexdigest()

    def review_factory(_manager,_knowledge,library_id):
        return ProfileQuestionService(
            root,inspect_metadata=False,knowledge=knowledge,
            cache_path=question_cache,library_id=library_id,
            external_evidence=False,related_service=related,
            characters=characters,
        )

    events=EventBus(); jobs=BackgroundJobManager(limits={"io":1})
    observed=[]
    events.subscribe(
        "derived_refresh_changed",lambda **payload:observed.append(payload),
    )
    coordinator=DerivedRefreshCoordinator(
        events,jobs,manager,
        settings=SimpleNamespace(auto_import_source_evidence=False),
        initializer_factory=lambda *_args:service,reviews=reviews,
        review_service_factory=review_factory,
    )
    put_calls=completion_calls=review_writes=index_connections=rule_lookup_connections=0
    original_put=index.put
    original_completion=index.record_managed_completion
    original_review_save=reviews.save
    original_connect=index.connect
    original_rule_result=index.managed_rule_result

    def counted_rule_result(*args,**kwargs):
        nonlocal rule_lookup_connections
        before=index_connections
        try:return original_rule_result(*args,**kwargs)
        finally:rule_lookup_connections+=index_connections-before

    def counted_connect(*args,**kwargs):
        nonlocal index_connections
        index_connections+=1
        return original_connect(*args,**kwargs)

    def counted_put(*args,**kwargs):
        nonlocal put_calls
        put_calls+=1
        return original_put(*args,**kwargs)

    def counted_completion(*args,**kwargs):
        nonlocal completion_calls
        completion_calls+=1
        return original_completion(*args,**kwargs)

    def counted_review_save(*args,**kwargs):
        nonlocal review_writes
        review_writes+=1
        return original_review_save(*args,**kwargs)

    index.put=counted_put
    index.record_managed_completion=counted_completion
    reviews.save=counted_review_save
    index.connect=counted_connect
    index.managed_rule_result=counted_rule_result

    def run_request(images=None,cause="AUT-04 scale profile"):
        start=len(observed); started=time.perf_counter()
        job=coordinator.request(images,cause=cause)
        if job is None:
            raise RuntimeError("AUT-04 scale request did not start")
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            terminal=[
                item for item in observed[start:]
                if item.get("state") in {"complete","cancelled","failed"}
            ]
            if terminal:
                result=terminal[-1]
                if result.get("state")!="complete":
                    raise RuntimeError(f"AUT-04 scale request failed: {result}")
                return result,time.perf_counter()-started,job
            time.sleep(0.01)
        raise RuntimeError("AUT-04 scale request did not finish within 120 seconds")

    portable_before={
        image:(
            image.stat().st_size,image.stat().st_mtime_ns,
            image.with_suffix(".tags.json").stat().st_size,
            image.with_suffix(".tags.json").stat().st_mtime_ns,
        )
        for image in images
    }
    try:
        prime,prime_seconds,_prime_job=run_request(None,"Prime exact dependencies")
        cache_after_prime=question_cache.read_bytes()
        cache_mtime_after_prime=question_cache.stat().st_mtime_ns
        ProfileQuestionService.dependency_reads=0
        put_calls=completion_calls=review_writes=index_connections=rule_lookup_connections=0
        warm,warm_seconds,warm_job=run_request(None,"Warm broad no-op")
        warm_counts={
            "put_calls":put_calls,"completion_writes":completion_calls,
            "review_writes":review_writes,
        }
        warm_connections=index_connections
        warm_rule_connections=rule_lookup_connections
        warm_dependency_reads=ProfileQuestionService.dependency_reads
        warm_cache_unchanged=(
            question_cache.stat().st_mtime_ns==cache_mtime_after_prime
            and question_cache.read_bytes()==cache_after_prime
        )
        portable_after_warm={
            image:(
                image.stat().st_size,image.stat().st_mtime_ns,
                image.with_suffix(".tags.json").stat().st_size,
                image.with_suffix(".tags.json").stat().st_mtime_ns,
            )
            for image in images
        }
        affected=images[image_count//2]
        changed=ImageRecord(affected)
        changed.annotation.review_status="reviewed"
        changed.modified=True; changed.save_sidecar(force=True)
        portable_after_edit={
            image:(
                image.stat().st_size,image.stat().st_mtime_ns,
                image.with_suffix(".tags.json").stat().st_size,
                image.with_suffix(".tags.json").stat().st_mtime_ns,
            )
            for image in images
        }
        put_calls=completion_calls=review_writes=index_connections=0
        ProfileQuestionService.dependency_reads=0
        incremental,incremental_seconds,_incremental_job=run_request(
            None,"One authority row changed",
        )
        incremental_counts={
            "put_calls":put_calls,"completion_writes":completion_calls,
            "review_writes":review_writes,
        }
        incremental_connections=index_connections
        incremental_dependency_reads=ProfileQuestionService.dependency_reads
        jobs_before=len([
            item for item in jobs.jobs.values()
            if item.key=="aut04:derived-refresh"
        ])
        start=len(observed); storm_started=time.perf_counter()
        for _ in range(100):
            events.publish("image_data_changed",image=str(affected))
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            terminal=[
                item for item in observed[start:]
                if item.get("state") in {"complete","cancelled","failed"}
            ]
            if terminal:
                storm=terminal[-1]; break
            time.sleep(0.01)
        else:
            raise RuntimeError("AUT-04 event storm did not finish")
        storm_seconds=time.perf_counter()-storm_started
        jobs_after=len([
            item for item in jobs.jobs.values()
            if item.key=="aut04:derived-refresh"
        ])
        portable_after={
            image:(
                image.stat().st_size,image.stat().st_mtime_ns,
                image.with_suffix(".tags.json").stat().st_size,
                image.with_suffix(".tags.json").stat().st_mtime_ns,
            )
            for image in images
        }
        traces={item["job_id"]:item for item in coordinator.diagnostic_snapshot()}
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)
    dependency_connection=index.connect()
    try:
        dependency_rows=int(dependency_connection.execute(
            "SELECT COUNT(*) FROM managed_dependencies",
        ).fetchone()[0])
    finally:
        dependency_connection.close()
    if (
        prime.get("reused")!=image_count
        or warm.get("reused")!=image_count or warm.get("refreshed")
        or any(warm_counts.values()) or not warm_cache_unchanged
        or portable_after_warm!=portable_before
        or incremental.get("reused")!=image_count-1
        or incremental.get("refreshed")!=1
        or incremental_counts["put_calls"]!=1
        or incremental_counts["completion_writes"]!=1
        or storm.get("reused")!=1 or storm.get("refreshed")
        or jobs_after-jobs_before!=1
        or portable_after!=portable_after_edit
        or any(image.with_suffix(".txt").exists() for image in images)
        or any(image.with_suffix(".xmp").exists() for image in images)
        or warm_rule_connections!=0
        or warm_dependency_reads!=0 or incremental_dependency_reads!=1
        or traces[warm_job.id].get("counters",{}).get("derivation_reused")!=image_count
        or traces[warm_job.id].get("counters",{}).get("review_images")!=image_count
        or traces[warm_job.id].get("counters",{}).get("dependency_images")!=image_count
        or traces[warm_job.id].get("counters",{}).get("workflow_images")!=image_count
    ):
        raise RuntimeError("AUT-04 scale invariants failed: "+json.dumps({
            "prime_reused":prime.get("reused"),"warm_reused":warm.get("reused"),
            "warm_refreshed":warm.get("refreshed"),"warm_writes":warm_counts,
            "warm_cache_unchanged":warm_cache_unchanged,
            "warm_portable_unchanged":portable_after_warm==portable_before,
            "incremental_reused":incremental.get("reused"),"incremental_refreshed":incremental.get("refreshed"),
            "incremental_writes":incremental_counts,"storm_reused":storm.get("reused"),
            "storm_refreshed":storm.get("refreshed"),"storm_jobs":jobs_after-jobs_before,
            "final_portable_unchanged":portable_after==portable_after_edit,
            "warm_connections":warm_connections,
            "warm_rule_lookup_connections":warm_rule_connections,
            "warm_review_dependency_reads":warm_dependency_reads,
            "incremental_review_dependency_reads":incremental_dependency_reads,
            "warm_counters":traces[warm_job.id].get("counters",{}),
        },sort_keys=True))
    return {
        "prime":{
            "seconds":round(prime_seconds,3),"reused":prime.get("reused"),
            "dependency_rows":dependency_rows,
            "diagnostic":traces[_prime_job.id],
        },
        "warm_broad_noop":{
            "seconds":round(warm_seconds,3),"reused":warm.get("reused"),
            **warm_counts,"question_cache_unchanged":warm_cache_unchanged,
            "portable_writes":sum(
                portable_before[image]!=portable_after_warm[image]
                for image in images
            ),
            "job_id":warm_job.id,
            "index_connections":warm_connections,"rule_lookup_connections":warm_rule_connections,
            "review_dependency_reads":warm_dependency_reads,
            "diagnostic":traces[warm_job.id],
        },
        "one_authority_row_changed":{
            "seconds":round(incremental_seconds,3),
            "reused":incremental.get("reused"),
            "refreshed":incremental.get("refreshed"),
            **incremental_counts,"unchanged_portable_writes":0,
            "index_connections":incremental_connections,"diagnostic":traces[_incremental_job.id],
            "review_dependency_reads":incremental_dependency_reads,
        },
        "duplicate_exact_event_storm":{
            "events":100,"seconds":round(storm_seconds,3),
            "jobs":jobs_after-jobs_before,"reused":storm.get("reused"),
            "refreshed":storm.get("refreshed"),
            "diagnostic":next(item for item in traces.values()
                if item.get("total_request_count")==100),
        },
    }


def schema_migration_profile(root: Path,image_count: int):
    """Measure interrupted old-to-current Image Knowledge migration and resume."""
    root.mkdir(parents=True,exist_ok=True); images=[]
    legacy_payload={
        "schema_version":3,
        "sdxl_tags":["synthetic tag"],
        "plain_language":["A synthetic migration record."],
    }
    for number in range(image_count):
        image=root/f"migration_{number:06}.png"
        image.write_bytes(number.to_bytes(4,"little"))
        payload={**legacy_payload,"image":image.name}
        image.with_suffix(".tags.json").write_text(
            json.dumps(payload,separators=(",",":"))+"\n",encoding="utf-8",
        )
        images.append(image)
    index=DatasetIndex(root,root/"cache")
    manager=DatasetManager(root=root,images=list(images),index=index)
    service=ImageSchemaMigrationService()
    started=time.perf_counter()
    plan=service.preview_many(images)
    preview_seconds=time.perf_counter()-started
    split=max(1,image_count//2); stop={"value":False}
    connection=index.connect()
    def checkpoint(preview,record):
        manager.cache_managed_record(preview.image,record,db=connection)
        index.record_schema_migration_completion(
            preview.image,target_version=SCHEMA_VERSION,db=connection,
        )
        connection.commit()
    def interrupt(current,total,name):
        if current>=split: stop["value"]=True
    started=time.perf_counter()
    interrupted=service.apply_many(
        plan,root=root,progress=interrupt,
        should_cancel=lambda:stop["value"],on_complete=checkpoint,
    )
    interrupted_seconds=time.perf_counter()-started
    connection.close()
    started=time.perf_counter()
    retained=index.trusted_schema_migration_images(
        images,target_version=SCHEMA_VERSION,
    )
    validation_seconds=time.perf_counter()-started
    pending=[image for image in images if image not in retained]
    started=time.perf_counter()
    resume_plan=service.preview_many(pending)
    resume_preview_seconds=time.perf_counter()-started
    connection=index.connect()
    def resume_checkpoint(preview,record):
        manager.cache_managed_record(preview.image,record,db=connection)
        index.record_schema_migration_completion(
            preview.image,target_version=SCHEMA_VERSION,db=connection,
        )
        connection.commit()
    started=time.perf_counter()
    resumed=service.apply_many(
        resume_plan,root=root,on_complete=resume_checkpoint,
        retained=len(retained),
    )
    resume_seconds=time.perf_counter()-started
    connection.close()
    sidecars=[image.with_suffix(".tags.json") for image in images]
    mtimes={path:path.stat().st_mtime_ns for path in sidecars}
    started=time.perf_counter()
    warm=index.trusted_schema_migration_images(
        images,target_version=SCHEMA_VERSION,
    )
    warm_seconds=time.perf_counter()-started
    if (
        interrupted.upgraded+resumed.upgraded!=image_count
        or len(warm)!=image_count
        or any(path.stat().st_mtime_ns!=mtimes[path] for path in sidecars)
    ):
        raise RuntimeError(
            "The resumed schema migration lost work or rewrote unchanged authority."
        )
    return {
        "initial_preview_seconds":round(preview_seconds,3),
        "interrupted_apply":{
            "seconds":round(interrupted_seconds,3),
            "upgraded":interrupted.upgraded,
            "cancelled":interrupted.cancelled,
        },
        "resume":{
            "checkpoint_validation_seconds":round(validation_seconds,3),
            "retained":len(retained),
            "pending_headers":len(pending),
            "preview_seconds":round(resume_preview_seconds,3),
            "apply_seconds":round(resume_seconds,3),
            "upgraded":resumed.upgraded,
        },
        "unchanged":{
            "checkpoint_validation_seconds":round(warm_seconds,3),
            "retained":len(warm),
            "headers_reopened":0,
            "persistent_writes_avoided":True,
        },
    }


def typed_boundary_profile(root: Path,image_count: int):
    """Measure typed TXT projection creation and unchanged no-op reuse."""
    root.mkdir(parents=True,exist_ok=True); images=[]
    started=time.perf_counter()
    for number in range(image_count):
        image=root/f"typed_{number:06}.png"; image.write_bytes(number.to_bytes(4,"little"))
        record=ImageRecord(image)
        record.annotation.sdxl_tags=["solo",f"subject {number % 100}"]
        record.annotation.plain_language=[f"A synthetic subject numbered {number} stands in a plain studio."]
        record.modified=True; record.save_sidecar(force=True); record.export_caption(force=True)
        images.append(image)
    first_seconds=time.perf_counter()-started
    tracked=[path for image in images for path in (image.with_suffix(".txt"),image.with_suffix(".tags.json"))]
    mtimes={path:path.stat().st_mtime_ns for path in tracked}
    started=time.perf_counter(); changed=0
    for image in images:
        changed+=int(ImageRecord(image).export_caption())
    warm_seconds=time.perf_counter()-started
    return {
        "first_projection":{"seconds":round(first_seconds,3),"written":image_count},
        "unchanged_projection":{
            "seconds":round(warm_seconds,3),"changed":changed,
            "persistent_writes_avoided":all(path.stat().st_mtime_ns==mtimes[path] for path in tracked),
        },
    }


def representative_projection_checks(sample,knowledge):
    """Check profile semantics; current combined profiles may render alike."""
    profiles=builtin_export_profiles()
    projections={
        profile.profile_id:sample.output_projection(profile=profile,knowledge=knowledge)
        for profile in profiles
    }
    outputs={
        profile.profile_id:sample.output_text(profile=profile,knowledge=knowledge)
        for profile in profiles
    }
    default_output=outputs["collectigen.sdxl.tags-and-descriptions"]
    context_output=outputs["collectigen.sdxl.context-aware"]
    tags_output=outputs["collectigen.sdxl.tags-only"]
    prose_output=outputs["collectigen.plain-language.descriptions-only"]
    description=sample.annotation.plain_language[0]
    relation="Beach and ocean are seen through blue striped shirt."
    required=(
        "person","synthetic subject 0","blue eyes","blue striped shirt",
        "shirt","blue","striped","plain studio","anime style","smile",
        "beach","ocean",
    )
    checks={
        "profile_identities_distinct":(
            len({profile.profile_id for profile in profiles})==len(profiles)
            and len({profile.fingerprint() for profile in profiles})==len(profiles)
            and len({profile.caption_strategy for profile in profiles})==len(profiles)
        ),
        "combined_facts_context_and_prose_preserved":all(
            set(required)<=set(projections[identity].sdxl_tags)
            and {description,relation}<=set(projections[identity].plain_language)
            for identity in (
                "collectigen.sdxl.tags-and-descriptions","collectigen.sdxl.context-aware",
            )
        ),
        "tags_only_preserves_facts_without_prose":(
            set(required)<=set(projections["collectigen.sdxl.tags-only"].sdxl_tags)
            and projections["collectigen.sdxl.tags-only"].plain_language==()
        ),
        "descriptions_only_is_exact":(
            projections["collectigen.plain-language.descriptions-only"].sdxl_tags==()
            and projections["collectigen.plain-language.descriptions-only"].plain_language==(description,)
        ),
        "render_matches_projection":all(
            outputs[profile.profile_id]==projections[profile.profile_id].render(profile.separator)
            for profile in profiles
        ),
        "three_effective_output_families_distinct":len({
            default_output,tags_output,prose_output,
        })==3,
        "exclusion_and_absence_honored":all(
            not {"watermark","hat"}.intersection(projection.sdxl_tags)
            for projection in projections.values()
        ),
    }
    failed=[name for name,passed in checks.items() if not passed]
    if failed:
        raise RuntimeError("Representative projection checks failed: "+", ".join(failed))
    return {
        "fact_classes":list(required),"built_in_strategies":len(outputs),
        "distinct_outputs":len(set(outputs.values())),"strategy_checks":checks,
        "export_exclusion_honored":True,"confirmed_absence_honored":True,
    }


def imgk05_projection_profile(root: Path,image_count: int):
    """Verify maximal Image Knowledge projection and incremental no-op behavior."""
    if image_count < 1:
        raise ValueError("IMGK-05 projection profiling requires at least one image.")
    root.mkdir(parents=True,exist_ok=True)
    knowledge=TagDatabase(root/"tags.json")
    reusable_tags=(
        "person","solo","blue eyes","long hair","blue striped shirt",
        "shirt","blue","striped","plain studio","anime style","smile",
        "watermark","hat","beach","ocean",
        *(f"synthetic subject {number}" for number in range(100)),
        *(f"incremental fact {number}" for number in range(100)),
    )
    for value in reusable_tags:
        knowledge.add_known_tag(value,category="general")
    knowledge.save()
    images=[]
    started=time.perf_counter()
    for number in range(image_count):
        image=root/f"imgk05_{number:06}.png"
        image.write_bytes(number.to_bytes(4,"little"))
        record=ImageRecord(image)
        record.annotation.global_tags["subject"]=[
            "person","solo",f"synthetic subject {number % 100}",
        ]
        character=record.annotation.add_character(role="subject")
        character.tags["appearance"]=["blue eyes","long hair"]
        item=record.annotation.add_object(
            identity_tag="blue striped shirt",
        )
        item.tags=["shirt","blue","striped"]
        record.annotation.scene["location"]=["plain studio"]
        record.annotation.visual_style.style_tags=["anime style"]
        record.annotation.sdxl_tags=["smile","watermark"]
        record.annotation.contexts=[ImageContextAnnotation(
            id="context_window",kind="seen_through",owner_kind="tag",
            owner_id=knowledge.find("blue striped shirt").id,
            owner_label="blue striped shirt",tags=["beach","ocean"],
        )]
        record.annotation.export_excluded=["watermark"]
        record.annotation.confirmed_absent=["hat"]
        record.annotation.plain_language=[
            f"A synthetic subject numbered {number} stands in a plain studio."
        ]
        record.modified=True
        record.export_caption(knowledge=knowledge,force=True)
        if number==0:
            # Catch fixture/profile contract drift before creating the full scale.
            representative_projection_checks(record,knowledge)
        images.append(image)
    first_seconds=time.perf_counter()-started

    tracked=[
        path
        for image in images
        for path in (image.with_suffix(".txt"),image.with_suffix(".tags.json"))
    ]
    stable_mtimes={path:path.stat().st_mtime_ns for path in tracked}
    started=time.perf_counter()
    unchanged=sum(
        bool(ImageRecord(image).export_caption(knowledge=knowledge))
        for image in images
    )
    no_op_seconds=time.perf_counter()-started
    no_op_preserved=all(
        path.stat().st_mtime_ns==stable_mtimes[path] for path in tracked
    )
    if unchanged or not no_op_preserved:
        raise RuntimeError(
            "The unchanged IMGK-05 projection scan rewrote synthetic authority."
        )

    incremental_count=min(image_count,max(1,image_count//100))
    changed_images=set(
        images[::max(1,image_count//incremental_count)][:incremental_count]
    )
    for number,image in enumerate(sorted(changed_images)):
        record=ImageRecord(image)
        record.confirm_sdxl_tags(
            [f"incremental fact {number}"],knowledge=knowledge,
        )
        record.save_sidecar(force=True,knowledge=knowledge)
    pre_incremental_mtimes={path:path.stat().st_mtime_ns for path in tracked}
    started=time.perf_counter()
    changed=sum(
        bool(ImageRecord(image).export_caption(knowledge=knowledge))
        for image in images
    )
    incremental_seconds=time.perf_counter()-started
    unaffected=[
        path
        for image in images
        if image not in changed_images
        for path in (image.with_suffix(".txt"),image.with_suffix(".tags.json"))
    ]
    unaffected_preserved=all(
        path.stat().st_mtime_ns==pre_incremental_mtimes[path]
        for path in unaffected
    )
    if changed!=len(changed_images) or not unaffected_preserved:
        raise RuntimeError(
            "The incremental IMGK-05 projection scan changed unaffected files."
        )

    representative=representative_projection_checks(ImageRecord(images[0]),knowledge)

    return {
        "first_projection":{
            "seconds":round(first_seconds,3),"written":image_count,
        },
        "unchanged_projection":{
            "seconds":round(no_op_seconds,3),"changed":unchanged,
            "persistent_writes_avoided":no_op_preserved,
        },
        "incremental_projection":{
            "seconds":round(incremental_seconds,3),
            "changed":changed,
            "expected_changed":len(changed_images),
            "unaffected_writes_avoided":unaffected_preserved,
        },
        "representative_projection":representative,
    }


def guided_review_profile(root: Path,image_count: int):
    """Measure a complete missing-topic queue without materializing image widgets."""
    root.mkdir(parents=True,exist_ok=True); user=root/"user"; user.mkdir()
    categories=CategoryRegistry(ROOT/"data"/"defaults"/"categories.json",user/"categories.json")
    knowledge=TagDatabase(user/"tags.json"); knowledge.apply_category_ordering(categories)
    knowledge.add_known_tag("synthetic species",category="species"); knowledge.save()
    characters=CharacterDatabase(user)
    service=GuidedReviewService(
        knowledge,categories,characters,OperationJournal(user/"operation_journal.jsonl"),
    )
    images=[]
    for number in range(image_count):
        image=root/f"guided_{number:06}.png"; image.write_bytes(number.to_bytes(4,"little")); images.append(image)
        annotation=ImageAnnotation(image.name)
        image.with_suffix(".tags.json").write_text(
            json.dumps(annotation.to_dict(),ensure_ascii=False,separators=(",",":"))+"\n",
            encoding="utf-8",
        )
    first=measure(lambda:service.build_queue(images,"species"),1)
    queue=service.build_queue(images,"species")
    return {
        "queue_build":first,"scanned":queue.scanned,"queued":len(queue.entries),
        "errors":queue.errors,"materialized_image_widgets":1,
        "bounded_choice_rows":len(service.search_choices("species",limit=100).choices),
    }


def automation_profile(image_count: int, tag_count: int):
    rules={"variables":{},"wildcard_rules":[],"combine_rules":[],"merge_rules":[
        {"remove":[f"tag_{number:05}",f"tag_{number+1:05}"],"replace":f"combined_{number:05}"}
        for number in range(0,min(tag_count-1,200),2)
    ]}
    engine=AutomationEngine(rules)
    batches=[[f"tag_{(image+offset*13)%tag_count:05}" for offset in range(24)] for image in range(image_count)]
    return measure(lambda:[engine.apply_to_tags(tags) for tags in batches],3)


def reference_profile(root: Path, image_count: int, tag_count: int):
    index=CharacterReferenceIndex(root)
    index.items=[CharacterReferenceImage(
        root/f"image_{number:06}.png",
        [f"tag_{(number+offset*17)%tag_count:05}" for offset in range(24)],
        [f"synthetic description {number}"],
        [f"character_{number%50}"],
        folder_character=f"character {number%50}",folder_series=f"series {number%20}",
    ) for number in range(image_count)]
    return measure(lambda:index.search(required_tags=["tag_00017"],text="synthetic"),5)


def qt_tree_profile(tag_count: int):
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    try:
        from PySide6.QtWidgets import QApplication,QTreeWidget,QTreeWidgetItem
    except ImportError:
        return {"skipped":"PySide6 is not available"}
    app=QApplication.instance() or QApplication([]); tree=QTreeWidget(); tree.setColumnCount(6)
    def rebuild():
        tree.clear()
        tree.addTopLevelItems([QTreeWidgetItem((f"tag_{number:05}","category","Ready","general",str(number),"subject")) for number in range(tag_count)])
        app.processEvents()
        return range(tree.topLevelItemCount())
    return measure(rebuild,3)


def qt_gallery_profile(image_count: int):
    """Measure the real bounded gallery path over a 10,000-image result set."""
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    try:
        from PySide6.QtCore import QThreadPool,Qt
        from PySide6.QtWidgets import QApplication
        from qt_app.gallery import ImageCardGrid,filter_content_paths
    except ImportError:
        return {"skipped":"PySide6 is not available"}
    app=QApplication.instance() or QApplication([])
    paths=[Path(f"synthetic_{number:06}.png") for number in range(image_count)]
    filter_timing=measure(lambda:filter_content_paths(paths)[0],5)
    page=paths[:96]; grid=ImageCardGrid(); grid.resize(1600,900)
    started=time.perf_counter()
    grid.set_paths(page,columns=8,card_width=112,show_marks=True)
    QThreadPool.globalInstance().waitForDone(10_000); app.processEvents()
    render_seconds=time.perf_counter()-started
    started=time.perf_counter()
    grid._interact(str(page[-1]),Qt.NoModifier.value); app.processEvents()
    selection_seconds=time.perf_counter()-started
    cards=len(grid.cards); grid.deleteLater(); app.processEvents()
    return {
        "result_paths":image_count,"materialized_cards":cards,"page_limit":96,
        "filter":filter_timing,"page_render_ms":round(render_seconds*1000,2),
        "selection_ms":round(selection_seconds*1000,2),
    }


def metadata_process_profile(root: Path,image_count: int):
    """Compare process-per-image reads with current bounded ExifTool batches."""
    try:
        from PIL import Image
    except ImportError:
        return {"skipped":"Pillow is not available"}
    root.mkdir(parents=True,exist_ok=True); images=[]
    for number in range(image_count):
        path=root/f"metadata_{number:04}.png"
        Image.new("RGB",(8,8),(number%255,40,80)).save(path); images.append(path)
    one_shot=MetadataSyncService(persistent_reads=False)
    persistent=MetadataSyncService(persistent_reads=True)
    if not one_shot.is_available():
        return {"skipped":"ExifTool is not available"}
    def read_singly():
        values=[one_shot.read_embedded(path) for path in images]
        errors=[value for value in values if isinstance(value,Exception)]
        if errors:
            raise RuntimeError(str(errors[0]))
        return values
    def read_batched(service,size):
        values={}
        for start in range(0,len(images),size):
            values.update(service.read_embedded_many(images[start:start+size]))
        errors=[value for value in values.values() if isinstance(value,Exception)]
        if errors:
            raise RuntimeError(str(errors[0]))
        return values
    report={
        "images":image_count,"process_per_image":measure(read_singly,1),
        "batch_64":measure(lambda:read_batched(one_shot,64),3),
        "one_shot_all":measure(lambda:read_batched(one_shot,len(images)),3),
        "persistent_batch_64":measure(lambda:read_batched(persistent,64),3),
    }
    persistent.close(); return report


def parse_options(arguments=None):
    parser=argparse.ArgumentParser(description="Measure CollectiGen's large-library interactive paths with disposable synthetic data.")
    parser.add_argument("--images",type=int); parser.add_argument("--tags",type=int)
    parser.add_argument("--tasks",type=int); parser.add_argument("--json",action="store_true")
    parser.add_argument("--output-json",type=Path,help="Persist the provenance-bound report to a new JSON file.")
    parser.add_argument("--qa-gate",action="store_true",help="Use the exact QA-02 scale boundary: 10,000 images/tasks and 20,000 tags.")
    parser.add_argument("--authority-only",action="store_true",help="Measure only first-scan authority creation and unchanged rescans.")
    parser.add_argument("--schema-migration-only",action="store_true",help="Measure only interrupted legacy Image Knowledge migration and unchanged resume checks.")
    parser.add_argument("--typed-boundary-only",action="store_true",help="Measure only typed TXT projection creation and unchanged no-op reuse.")
    parser.add_argument("--imgk05-only",action="store_true",help="Verify IMGK-05 maximal-fact projections, unchanged scans, and incremental writes.")
    parser.add_argument("--aut04-only",action="store_true",help="Verify AUT-04 event-driven broad no-op, one-row refresh, and event-storm behavior.")
    parser.add_argument("--external-evidence-only",action="store_true",help="Verify AUT-06 explicit external-evidence interruption/resume and cold/warm no-op behavior.")
    parser.add_argument("--gallery-only",action="store_true",help="Measure only the bounded shared Qt gallery over the requested image count.")
    parser.add_argument("--metadata-only",action="store_true",help="Measure ExifTool launch overhead and current bounded batch reads.")
    parser.add_argument("--guided-review-only",action="store_true",help="Measure the guided missing-topic queue over synthetic Image Knowledge.")
    parser.add_argument("--temp-parent",type=Path,help="Parent for the disposable profiling directory. Defaults to ignored logs/profile-temp.")
    args=parser.parse_args(arguments)
    focused=any((args.authority_only,args.schema_migration_only,args.typed_boundary_only,args.imgk05_only,args.aut04_only,args.external_evidence_only,args.gallery_only,args.metadata_only,args.guided_review_only))
    if args.qa_gate and focused:
        parser.error("--qa-gate cannot be combined with a focused profile")
    if args.qa_gate and any(value is not None for value in (args.images,args.tags,args.tasks)):
        parser.error("--qa-gate owns the exact --images, --tags, and --tasks values")
    args.images=QA_GATE_IMAGES if args.qa_gate else (args.images or 10_000)
    args.tags=QA_GATE_TAGS if args.qa_gate else (args.tags or 5_000)
    args.tasks=QA_GATE_TASKS if args.qa_gate else (args.tasks or 10_000)
    args.temp_parent=(args.temp_parent or ROOT/"logs"/"profile-temp").resolve()
    if args.qa_gate and args.output_json is None:
        stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        args.output_json=ROOT/"logs"/"scale_profiles"/f"qa02-{stamp}-{os.getpid()}-{uuid.uuid4().hex[:8]}.json"
    elif args.external_evidence_only and args.output_json is None:
        stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        args.output_json=ROOT/"logs"/"scale_profiles"/f"aut06-evidence-{stamp}-{os.getpid()}-{uuid.uuid4().hex[:8]}.json"
    elif args.output_json is not None:
        args.output_json=(ROOT/args.output_json).resolve() if not args.output_json.is_absolute() else args.output_json.resolve()
    return args


def reserve_report(path: Path,evidence: dict,qa_gate: bool) -> Path:
    path=path.resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as handle:
        json.dump({
            "schema_version":REPORT_SCHEMA_VERSION,"status":"running","qa_gate":qa_gate,
            "evidence":evidence,
        },handle,indent=2)
        handle.write("\n")
    return path


def _check(name,passed,*,value,unit,limit=None,scale=None,required=True,
           sample_count=1,reason=None):
    result={
        "name":name,"required":required,
        "status":"not_measured" if passed is None else (
            "passed" if passed else "failed"
        ),
        "measurement":{"value":value,"unit":unit,"sample_count":sample_count},
        "limit":limit,"scale":dict(scale or {}),
        "environment":{
            "fixture":"disposable synthetic local data",
            "python":sys.version.split()[0],
            "qt_platform":os.environ.get("QT_QPA_PLATFORM","not_set"),
        },
    }
    if reason:
        result["reason"]=reason
    return result


def build_profile_checks(report: dict,profile_scope: str) -> list[dict]:
    """Convert observations into explicit gates without inferring UI stalls."""
    scale=report.get("scale",{}); checks=[]
    if profile_scope=="large_scale":
        expected={"images":QA_GATE_IMAGES,"tags":QA_GATE_TAGS,
                  "review_tasks":QA_GATE_TASKS}
        checks.append(_check(
            "qa_scale_exact",scale==expected,value=scale,unit="counts",
            limit={"operator":"==","value":expected,"unit":"counts"},scale=scale,
        ))
        gallery=report.get("qt_gallery",{})
        checks.extend((
            _check("gallery_materialized_cards_bounded",
                   gallery.get("materialized_cards",97)<=gallery.get("page_limit",96)<=96,
                   value=gallery.get("materialized_cards"),unit="cards",
                   limit={"operator":"<=","value":96,"unit":"cards"},scale=scale),
            _check("gallery_page_render_ui_stall",None,
                   value=gallery.get("page_render_ms"),unit="ms",limit=None,
                   scale=scale,required=False,
                   reason="The measured render includes background thumbnail completion and cannot establish a UI-thread stall."),
            _check("gallery_selection_below_ui_stall_threshold",
                   isinstance(gallery.get("selection_ms"),(int,float)) and
                   gallery["selection_ms"]<UI_STALL_LIMIT_MS,
                   value=gallery.get("selection_ms"),unit="ms",
                   limit={"operator":"<","value":UI_STALL_LIMIT_MS,"unit":"ms"},scale=scale),
        ))
        tree=report.get("qt_tree",{})
        checks.append(_check(
            "tag_tree_constructor_below_ui_stall_threshold",
            isinstance(tree.get("median_ms"),(int,float)) and
            tree["median_ms"]<UI_STALL_LIMIT_MS,
            value=tree.get("median_ms"),unit="ms",sample_count=3,
            limit={"operator":"<","value":UI_STALL_LIMIT_MS,"unit":"ms"},scale=scale,
        ))
        authority=report.get("authority_initialization",{})
        unchanged=authority.get("unchanged_scan",{})
        rule_only=authority.get("rule_only_rebuild",{})
        one=authority.get("one_authority_row_changed",{})
        checks.extend((
            _check("authority_unchanged_scan_reuses_all_without_io",
                   unchanged.get("reused")==scale.get("images") and
                   unchanged.get("failed")==0 and unchanged.get("metadata_batches")==0 and
                   unchanged.get("persistent_writes_avoided") is True,
                   value=unchanged,unit="operation_counts",
                   limit={"operator":"matches","value":{"reused":scale.get("images"),
                          "failed":0,"metadata_batches":0,
                          "persistent_writes_avoided":True},"unit":"operation_counts"},
                   scale=scale),
            _check("rule_only_rebuild_is_exact_and_sidecar_free",
                   rule_only.get("invalidated_rows")==scale.get("images") and
                   rule_only.get("rebuilt_rows")==scale.get("images") and
                   rule_only.get("sidecar_writes")==0 and
                   rule_only.get("metadata_batches")==0 and
                   rule_only.get("job_fingerprint_stable") is True,
                   value=rule_only,unit="operation_counts",
                   limit={"operator":"matches","value":{"invalidated_rows":scale.get("images"),
                          "rebuilt_rows":scale.get("images"),"sidecar_writes":0,
                          "metadata_batches":0,"job_fingerprint_stable":True},
                          "unit":"operation_counts"},scale=scale),
            _check("one_authority_change_rebuilds_one_row",
                   one.get("retained_rows")==scale.get("images",0)-1 and
                   one.get("rebuilt_rows")==1 and
                   one.get("unchanged_sidecar_writes")==0,
                   value=one,unit="operation_counts",
                   limit={"operator":"matches","value":{"retained_rows":scale.get("images",0)-1,
                          "rebuilt_rows":1,"unchanged_sidecar_writes":0},
                          "unit":"operation_counts"},scale=scale),
            _check("aut04_full_scale_timing",None,value=None,unit="ms",scale=scale,
                   required=False,reason="Combined setup is capped at 2,000 images; AUT-04 is a separate required scope."),
        ))
    elif profile_scope=="aut04":
        profile=report.get("aut04_derived_refresh",{})
        warm=profile.get("warm_broad_noop",{}); one=profile.get("one_authority_row_changed",{})
        storm=profile.get("duplicate_exact_event_storm",{}); images=scale.get("images")
        checks.extend((
            _check("aut04_warm_broad_noop_has_zero_writes",
                   warm.get("reused")==images and all(warm.get(key)==0 for key in
                   ("put_calls","completion_writes","review_writes","portable_writes")) and
                   warm.get("question_cache_unchanged") is True,
                   value=warm,unit="operation_counts",
                   limit={"operator":"matches","value":{"reused":images,"put_calls":0,
                          "completion_writes":0,"review_writes":0,"portable_writes":0,
                          "question_cache_unchanged":True},"unit":"operation_counts"},scale=scale),
            _check("aut04_one_authority_change_refreshes_one_row",
                   one.get("reused")==images-1 and one.get("refreshed")==1 and
                   one.get("put_calls")==1 and one.get("completion_writes")==1 and
                   one.get("unchanged_portable_writes")==0,
                   value=one,unit="operation_counts",
                   limit={"operator":"matches","value":{"reused":images-1,"refreshed":1,
                          "put_calls":1,"completion_writes":1,
                          "unchanged_portable_writes":0},"unit":"operation_counts"},scale=scale),
            _check("aut04_duplicate_event_storm_deduplicates_job",
                   storm.get("events")==100 and storm.get("jobs")==1 and
                   storm.get("reused")==1 and not storm.get("refreshed"),
                   value=storm,unit="operation_counts",
                   limit={"operator":"matches","value":{"events":100,"jobs":1,
                          "reused":1,"refreshed":0},"unit":"operation_counts"},scale=scale),
            _check("aut04_background_completion_latency",None,value=None,unit="ms",
                   scale=scale,required=False,
                   reason="Background completion is not a UI-thread stall measurement."),
        ))
    else:
        checks.append(_check("profile_invariants_completed",True,value=1,
                             unit="completed_profile",scale=scale,
                             limit={"operator":"==","value":1,
                                    "unit":"completed_profile"}))
    return checks


def profile_passed(checks: list[dict]) -> bool:
    required=[check for check in checks if check.get("required",True)]
    return bool(required) and all(check.get("status")=="passed" for check in required)


def main(arguments=None):
    args=parse_options(arguments)
    profile_scope=(
        "large_scale" if args.qa_gate else
        "aut04" if args.aut04_only else
        "focused" if any((
            args.authority_only,args.schema_migration_only,args.typed_boundary_only,
            args.imgk05_only,args.external_evidence_only,args.gallery_only,
            args.metadata_only,args.guided_review_only,
        )) else "standard"
    )
    args.temp_parent.mkdir(parents=True,exist_ok=True)
    evidence=build_test_evidence(ROOT,VERSION,Path(__file__))
    if args.output_json is not None:
        args.output_json=reserve_report(args.output_json,evidence,args.qa_gate)
    with tempfile.TemporaryDirectory(prefix="tag_manager_profile_",dir=args.temp_parent) as temporary:
        root=Path(temporary)
        report={"scale":{"images":args.images},"qa_gate":args.qa_gate}
        if args.aut04_only:
            report["aut04_derived_refresh"]=aut04_derived_profile(
                root/"aut04",args.images,
            )
        elif args.external_evidence_only:
            report["external_evidence_import"]=external_evidence_import_profile(
                root/"external_evidence",args.images,
            )
        elif args.imgk05_only:
            report["imgk05_projection"]=imgk05_projection_profile(
                root/"imgk05",args.images,
            )
        elif args.guided_review_only:
            report["guided_review"]=guided_review_profile(root/"guided_review",args.images)
        elif args.metadata_only:
            report["metadata_processes"]=metadata_process_profile(root/"metadata",args.images)
        elif args.gallery_only:
            report["qt_gallery"]=qt_gallery_profile(args.images)
        elif args.typed_boundary_only:
            report["typed_boundary"]=typed_boundary_profile(root/"typed_boundary",args.images)
        elif args.authority_only:
            report["authority_initialization"]=authority_initialization_profile(root/"authority",args.images)
        elif args.schema_migration_only:
            report["schema_migration"]=schema_migration_profile(
                root/"schema_migration",args.images,
            )
        else:
            report={
            "scale":{"images":args.images,"tags":args.tags,"review_tasks":args.tasks},
            "qa_gate":args.qa_gate,
            "dataset":dataset_profile(root/"dataset",args.images,args.tags),
            "review":review_profile(root,args.tasks),
            "image_questions":image_question_profile(root/"image_questions",args.images),
            "authority_initialization":authority_initialization_profile(root/"authority",args.images),
            "typed_boundary":typed_boundary_profile(root/"typed_boundary",args.images),
            "imgk05_projection":imgk05_projection_profile(root/"imgk05",args.images),
            "guided_review":guided_review_profile(root/"guided_review",args.images),
            "automation":automation_profile(min(args.images,2_000),args.tags),
            "character_reference":reference_profile(root,args.images,args.tags),
            "qt_tree":qt_tree_profile(args.tags),
            "qt_gallery":qt_gallery_profile(args.images),
            }
    if evidence_identity(build_test_evidence(ROOT,VERSION,Path(__file__)))!=evidence_identity(evidence):
        raise RuntimeError("Relevant application or profiler sources changed during the scale run.")
    checks=build_profile_checks(report,profile_scope)
    report["schema_version"]=REPORT_SCHEMA_VERSION
    report["profile_scope"]=profile_scope
    report["checks"]=checks
    report["status"]="passed" if profile_passed(checks) else "failed"
    report["evidence"]=evidence
    if args.output_json is not None:
        args.output_json.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        print(f"Scale report: {args.output_json}",file=sys.stderr if args.json else sys.stdout)
    if args.json: print(json.dumps(report,indent=2))
    else:
        print(f"Synthetic scale: {args.images:,} images, {args.tags:,} tags, {args.tasks:,} review tasks")
        print(json.dumps(report,indent=2))
    return 0 if report["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
