from __future__ import annotations

import json
import hashlib
import sqlite3
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest

from core.annotation import GenerationRecord,ImageAnnotation,SCHEMA_VERSION
from core.ai_interrogation import AIInterrogationService,InterrogationResult,TagPrediction
from core.automatic_ai_analysis import AutomaticAIAnalysisService
from core.automation_rules import AutomationEngine
from core.conflict_rules import ConflictRule,ConflictRuleEngine
from core.dataset_index import DatasetIndex
from core.image_authority_initialization import ImageAuthorityInitializationService
from core.image_record import ImageRecord
from core.operation_journal import OperationJournal
from core.tag_database import TagDatabase


class FakeMetadata:
    READER_VERSION=7

    def __init__(self,values=None):
        self.values=dict(values or {}); self.calls=[]

    def read_embedded_many(self,images):
        self.calls.append(list(images))
        return {image:self.values.get(image,{"tags":[],"plain_language":[],
            "generation_info":[],"generation_records":[],
            "raw_generation_fields":{},"standard_metadata":{"FileType":"PNG"}})
            for image in images}


def _image(path: Path,content: bytes=b"synthetic-image") -> Path:
    path.write_bytes(content)
    return path


def test_first_scan_creates_minimal_authority_and_keeps_txt_unconfirmed(tmp_path):
    image=_image(tmp_path/"captioned.png")
    image.with_suffix(".txt").write_text(
        "solo, blue hair, A person stands beneath a bright winter sky.",encoding="utf-8",
    )
    metadata=FakeMetadata({image:{
        "tags":["blue eyes"],"plain_language":["The portrait uses soft side lighting."],
        "generation_info":[],"generation_records":[],"raw_generation_fields":{},
        "standard_metadata":{"ImageWidth":1024,"ImageHeight":1536,"FileType":"PNG"},
    }})

    result=ImageAuthorityInitializationService(metadata,batch_size=8).initialize_many([image])

    assert result.created==1 and result.failed==0 and not result.cancelled
    payload=json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))
    assert payload["schema_version"]==SCHEMA_VERSION
    assert payload["sdxl_tags"]==[] and payload["plain_language"]==[]
    findings=payload["source"]["candidate_findings"]
    assert {item["value"] for item in findings}=={
        "solo","blue hair","blue eyes",
        "A person stands beneath a bright winter sky.",
        "The portrait uses soft side lighting.",
    }
    assert payload["standard_metadata"]["ImageWidth"]==1024
    assert payload["file_identity"]["sha256"]
    assert payload["source"]["source_fingerprints"]["txt"]["sha256"]
    assert payload["source"]["source_fingerprints"]["metadata"]["status"]=="verified"
    assert image.with_suffix(".txt").read_text(encoding="utf-8").startswith("solo, blue hair")


def test_generator_payload_and_parsed_record_are_kept_out_of_training_facts(tmp_path):
    image=_image(tmp_path/"generated.png")
    raw="blue-haired person\nNegative prompt: text\nSteps: 20, Seed: 7"
    generation=GenerationRecord(
        source="Image metadata",source_field="Parameters",format="automatic1111",
        positive_prompt="blue-haired person",seed=7,raw=raw,
    ).to_dict()
    metadata=FakeMetadata({image:{
        "tags":[],"plain_language":[],"generation_info":[raw],
        "generation_records":[generation],"raw_generation_fields":{"Parameters":raw},
        "standard_metadata":{"FileType":"PNG"},
    }})

    ImageAuthorityInitializationService(metadata).initialize_many([image])
    payload=json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))

    assert payload["generation_records"][0]["raw"]==raw
    assert payload["generation_records"][0]["seed"]==7
    assert payload["sdxl_tags"]==[] and payload["plain_language"]==[]


def test_durable_refresh_retires_only_legacy_cache_fields_and_keeps_authority(tmp_path):
    image=_image(tmp_path/"legacy-cache-fields.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["confirmed fact"])
    record.annotation.source={
        "evidence":[{
            "name":"Imported archive","raw_payload":{"future":True},
            "provenance":{"source_id":"synthetic-source"},
        }],
        "rejected_tags":["per-image rejection"],
        "candidate_automation":{"projection_rules":["legacy"]},
        "automatic_rule_state":{"fingerprint":"legacy"},
        "managed_scan":{"last_observed_at":"legacy"},
        "future_source":{"kept":True},
    }
    record.modified=True; record.save_sidecar(force=True)
    payload=json.loads(record.sidecar_path.read_text(encoding="utf-8"))
    payload["future_root"]={"kept":"exactly"}
    record.sidecar_path.write_text(
        json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",
    )

    result=ImageAuthorityInitializationService(
        FakeMetadata(),gather_source_evidence=False,
    ).initialize_many([image])
    updated=json.loads(record.sidecar_path.read_text(encoding="utf-8"))

    assert result.refreshed==1 and result.failed==0
    assert updated["sdxl_tags"]==["confirmed fact"]
    assert updated["source"]["rejected_tags"]==["per-image rejection"]
    assert updated["source"]["evidence"][0]["raw_payload"]=={"future":True}
    assert updated["source"]["evidence"][0]["provenance"]=={
        "source_id":"synthetic-source",
    }
    assert updated["source"]["future_source"]=={"kept":True}
    assert updated["future_root"]=={"kept":"exactly"}
    assert not {
        "candidate_automation","automatic_rule_state","managed_scan",
    }.intersection(updated["source"])


def test_unchanged_rescan_reuses_sidecar_without_txt_or_metadata_extraction(tmp_path,monkeypatch):
    image=_image(tmp_path/"stable.png")
    image.with_suffix(".txt").write_text("solo, green eyes",encoding="utf-8")
    metadata=FakeMetadata()
    service=ImageAuthorityInitializationService(metadata)
    first=service.initialize_many([image])
    sidecar=image.with_suffix(".tags.json"); before=sidecar.stat().st_mtime_ns

    def unexpected_parse(_value):
        raise AssertionError("unchanged TXT was reparsed")
    monkeypatch.setattr("core.image_authority_initialization.parse_generated_caption",unexpected_parse)
    metadata.calls.clear()
    second=service.initialize_many([image])

    assert first.created==1 and second.reused==1 and second.refreshed==0
    assert metadata.calls==[] and sidecar.stat().st_mtime_ns==before


def test_index_trust_ignores_txt_changes_but_not_image_or_json_changes(tmp_path):
    image=_image(tmp_path/"indexed.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(image,[])
    image.with_suffix(".txt").write_text("changed outside JSON",encoding="utf-8")

    assert index.trusted_sidecars([image])=={image}
    image.write_bytes(b"changed image")
    assert index.trusted_sidecars([image])==set()
    index.put(image,[])
    image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    assert index.trusted_sidecars([image])==set()


def test_managed_completion_checkpoint_requires_matching_job_rules_image_and_sidecar(tmp_path):
    image=_image(tmp_path/"checkpointed.png")
    service=ImageAuthorityInitializationService(FakeMetadata())
    service.initialize_many([image])
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(image,[])
    index.record_managed_completion(
        image,rules_fingerprint=rules,job_fingerprint=job,
    )

    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
    )=={image}
    assert index.trusted_managed_images(
        [image],rules_fingerprint="changed",job_fingerprint=job,
    )==set()
    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint="changed",
    )==set()
    image.with_suffix(".txt").write_text("deliberate refresh only",encoding="utf-8")
    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
    )=={image}
    image.write_bytes(b"changed image")
    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
    )==set()
    image.write_bytes(b"synthetic-image")
    index.record_managed_completion(
        image,rules_fingerprint=rules,job_fingerprint=job,
    )
    image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
    )==set()


def test_rule_change_restores_large_validated_authority_without_filesystem_probes(
    monkeypatch,tmp_path,
):
    count=9_537
    root=tmp_path/"remembered-library"
    index=DatasetIndex(root,tmp_path/"cache")
    images=[root/f"image-{position:05}.png" for position in range(count)]
    image_rows=[
        (str(image),10,20,-1,-1,30,40,"[]","{}","[]","")
        for image in images
    ]
    checkpoint_rows=[
        (str(image),10,20,30,40,"old-rules","authority-job")
        for image in images
    ]
    with index.connect() as connection:
        connection.executemany(
            """INSERT INTO images(
                   path,image_size,image_mtime,caption_size,caption_mtime,
                   sidecar_size,sidecar_mtime,tags_json,tag_sources_json,
                   plain_language_json,error
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            image_rows,
        )
        connection.executemany(
            """INSERT INTO managed_scan_checkpoints(
                   path,image_size,image_mtime,sidecar_size,sidecar_mtime,
                   rules_fingerprint,job_fingerprint
               ) VALUES(?,?,?,?,?,?,?)""",
            checkpoint_rows,
        )
        connection.commit()

    def unexpected_probe(_path):
        raise AssertionError("validated startup results must not probe shared files")

    monkeypatch.setattr("core.dataset_index._signature",unexpected_probe)
    started=time.perf_counter()
    current=index.trusted_managed_images(
        images,rules_fingerprint="new-rules",job_fingerprint="authority-job",
        validated_images=set(images),require_rule_results=True,
    )
    authority=index.trusted_managed_authority_images(
        images,job_fingerprint="authority-job",validated_images=set(images),
    )
    elapsed=time.perf_counter()-started

    assert current==set()
    assert authority==set(images)
    assert index.trusted_managed_authority_images(
        images,job_fingerprint="changed-job",validated_images=set(images),
    )==set()
    assert elapsed<3


def test_rule_only_change_rebuilds_exact_local_result_without_sidecar_write(tmp_path):
    image=_image(tmp_path/"local-rule-result.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["watermark"])
    record.modified=True; record.save_sidecar(force=True)
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    first_engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[],"merge_rules":[],
    })
    first=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=first_engine,
    )
    first_rules=first.current_rules_fingerprint(); job=first.current_job_fingerprint()
    def publish(service,rules):
        def checkpoint(path,current,derived):
            index.put(path,[])
            index.record_managed_completion(
                path,rules_fingerprint=rules,
                job_fingerprint=service.current_job_fingerprint(),
                derived_result=derived,
            )
        return checkpoint
    first.initialize_many(
        [image],on_cache_complete=publish(first,first_rules),
    )
    sidecar=image.with_suffix(".tags.json")
    portable_before=sidecar.read_bytes(); stat_before=sidecar.stat()

    changed_engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],"merge_rules":[],
    })
    changed=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=changed_engine,
    )
    changed_rules=changed.current_rules_fingerprint()

    assert changed.current_job_fingerprint()==job
    assert index.trusted_managed_images(
        [image],rules_fingerprint=first_rules,job_fingerprint=job,
        require_rule_results=True,
    )=={image}
    assert index.trusted_managed_images(
        [image],rules_fingerprint=changed_rules,job_fingerprint=job,
        require_rule_results=True,
    )==set()

    result=changed.initialize_many(
        [image],on_cache_complete=publish(changed,changed_rules),
    )
    stat_after=sidecar.stat()
    cached=index.managed_rule_result(
        image,rules_fingerprint=changed_rules,
    )

    assert result.refreshed==0 and result.reused==1 and result.cache_refreshed==1
    assert sidecar.read_bytes()==portable_before
    assert stat_after.st_mtime_ns==stat_before.st_mtime_ns
    assert cached is not None
    assert cached["authority_sha256"]==hashlib.sha256(portable_before).hexdigest()
    assert cached["automatic_rule_state"]["transform_rules"]["matching_rules"]==[
        "Ignore: watermark → removed",
    ]
    portable=json.loads(portable_before)
    assert "automatic_rule_state" not in portable["source"]
    assert "candidate_automation" not in portable["source"]
    assert "managed_scan" not in portable["source"]


def test_system_knowledge_identity_change_invalidates_rules_not_durable_job(tmp_path):
    knowledge=TagDatabase(tmp_path/"tags.json")
    record=knowledge.add_known_tag(
        "blue hair",category="appearance",seen_count=1,
    )
    first=ImageAuthorityInitializationService(FakeMetadata(),knowledge=knowledge)
    first_rules=first.current_rules_fingerprint(); first_job=first.current_job_fingerprint()

    record.seen_count=999
    observations_only=ImageAuthorityInitializationService(
        FakeMetadata(),knowledge=knowledge,
    ).current_rules_fingerprint()
    record.aliases.append("azure hair")
    knowledge._rebuild_lookup()
    changed=ImageAuthorityInitializationService(FakeMetadata(),knowledge=knowledge)

    assert observations_only==first_rules
    assert changed.current_rules_fingerprint()!=first_rules
    assert changed.current_job_fingerprint()==first_job


def test_missing_or_corrupt_rule_cache_rebuilds_from_portable_authority(tmp_path):
    image=_image(tmp_path/"rebuild-cache.png")
    service=ImageAuthorityInitializationService(FakeMetadata())
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    def checkpoint(path,_record,derived):
        index.put(path,[])
        index.record_managed_completion(
            path,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived,
        )
    service.initialize_many([image],on_cache_complete=checkpoint)
    sidecar=image.with_suffix(".tags.json")
    portable=sidecar.read_bytes(); portable_mtime=sidecar.stat().st_mtime_ns
    damaged="{}"
    connection=index.connect()
    try:
        with connection:
            connection.execute(
                "UPDATE managed_rule_results SET result_json=?,result_fingerprint=? WHERE path=?",
                (damaged,hashlib.sha256(damaged.encode()).hexdigest(),str(image)),
            )
    finally:
        connection.close()

    assert index.managed_rule_result(image,rules_fingerprint=rules) is None
    assert index.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )==set()
    rebuilt=service.initialize_many([image],on_cache_complete=checkpoint)
    assert rebuilt.reused==1 and rebuilt.cache_refreshed==1
    assert index.managed_rule_result(image,rules_fingerprint=rules) is not None
    assert sidecar.read_bytes()==portable
    assert sidecar.stat().st_mtime_ns==portable_mtime

    lost=DatasetIndex(tmp_path,tmp_path/"empty-cache")
    assert lost.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )==set()
    def republish(path,_record,derived):
        lost.put(path,[])
        lost.record_managed_completion(
            path,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived,
        )
    recovered=service.initialize_many([image],on_cache_complete=republish)
    assert recovered.reused==1 and recovered.cache_refreshed==1
    assert lost.managed_rule_result(image,rules_fingerprint=rules) is not None
    assert sidecar.read_bytes()==portable

    connection=lost.connect()
    try:
        with connection:
            connection.execute("DROP TABLE managed_rule_results")
            connection.execute("CREATE TABLE managed_rule_results(broken TEXT)")
    finally:
        connection.close()
    repaired=DatasetIndex(tmp_path,tmp_path/"empty-cache")
    connection=repaired.connect()
    try:
        columns={
            row[1] for row in connection.execute(
                "PRAGMA table_info(managed_rule_results)",
            )
        }
    finally:
        connection.close()
    assert {"path","authority_sha256","result_json"}.issubset(columns)
    assert repaired.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )==set()


def test_rule_result_and_completion_checkpoint_roll_back_together(tmp_path):
    image=_image(tmp_path/"cache-transaction.png")
    service=ImageAuthorityInitializationService(FakeMetadata())
    derived=[]
    service.initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    connection=index.connect()
    try:
        connection.execute(
            """CREATE TRIGGER fail_managed_checkpoint
               BEFORE INSERT ON managed_scan_checkpoints
               BEGIN SELECT RAISE(ABORT,'synthetic checkpoint failure'); END"""
        )
        with pytest.raises(sqlite3.IntegrityError,match="synthetic checkpoint failure"):
            index.record_managed_completion(
                image,rules_fingerprint=rules,job_fingerprint=job,
                derived_result=derived[0],db=connection,
            )
        result_count=connection.execute(
            "SELECT COUNT(*) FROM managed_rule_results",
        ).fetchone()[0]
        checkpoint_count=connection.execute(
            "SELECT COUNT(*) FROM managed_scan_checkpoints",
        ).fetchone()[0]
    finally:
        connection.close()

    assert result_count==0 and checkpoint_count==0


def test_schema_six_cache_keeps_saved_view_but_requires_rule_result_rebuild(tmp_path):
    image=_image(tmp_path/"schema-six-cache.png")
    service=ImageAuthorityInitializationService(FakeMetadata())
    service.initialize_many([image])
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    cache=tmp_path/"cache"; original=DatasetIndex(tmp_path,cache)
    original.put(
        image,["confirmed cache value"],
        tag_sources={"confirmed cache value":["Confirmed Image Knowledge"]},
    )
    original.record_managed_completion(
        image,rules_fingerprint=rules,job_fingerprint=job,
    )
    connection=original.connect()
    try:
        with connection:
            connection.execute(
                "UPDATE metadata SET value='6' WHERE key='schema_version'",
            )
            connection.execute("DROP TABLE managed_rule_results")
    finally:
        connection.close()

    migrated=DatasetIndex(tmp_path,cache)

    assert migrated.metadata("schema_version")==str(DatasetIndex.SCHEMA_VERSION)
    assert migrated.records_by_path()[image].tags==["confirmed cache value"]
    assert migrated.trusted_managed_images(
        [image],rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )==set()


def test_cancelled_rule_cache_rebuild_resumes_at_exact_local_rows(tmp_path):
    images=[_image(tmp_path/f"rule-resume-{index:02}.png",bytes([index])) for index in range(12)]
    initial=ImageAuthorityInitializationService(FakeMetadata(),batch_size=1)
    initial.initialize_many(images)
    portable={image:image.with_suffix(".tags.json").read_bytes() for image in images}
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],"merge_rules":[],
    })
    service=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,batch_size=1,
    )
    rules=service.current_rules_fingerprint(); job=service.current_job_fingerprint()
    connection=index.connect(); stop={"value":False}
    def checkpoint(image,_record,derived):
        index.put(image,[],db=connection)
        index.record_managed_completion(
            image,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived,db=connection,
        )
        connection.commit()
    def progress(current,_total,_name):
        if current==5:
            stop["value"]=True
    first=service.initialize_many(
        images,progress=progress,should_cancel=lambda:stop["value"],
        on_cache_complete=checkpoint,
    )
    connection.close()

    retained=index.trusted_managed_images(
        images,rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )
    assert first.cancelled and first.cache_refreshed==5
    assert retained==set(images[:5])

    resumed_connection=index.connect(); restored=[]
    def resume_checkpoint(image,_record,derived):
        index.put(image,[],db=resumed_connection)
        index.record_managed_completion(
            image,rules_fingerprint=rules,job_fingerprint=job,
            derived_result=derived,db=resumed_connection,
        )
        resumed_connection.commit()
    resumed=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,batch_size=1,
        trusted_existing=retained,
    ).initialize_many(
        images,progress=lambda *values:restored.append(values),
        on_cache_complete=resume_checkpoint,
    )
    resumed_connection.close()

    assert restored[0]==(5,12,"Restored completed work")
    assert resumed.reused==12 and resumed.cache_refreshed==7
    assert index.trusted_managed_images(
        images,rules_fingerprint=rules,job_fingerprint=job,
        require_rule_results=True,
    )==set(images)
    assert all(
        image.with_suffix(".tags.json").read_bytes()==portable[image]
        for image in images
    )


def test_missing_image_removes_saved_view_and_managed_checkpoint(tmp_path):
    image=_image(tmp_path/"removed.png")
    service=ImageAuthorityInitializationService(FakeMetadata())
    service.initialize_many([image])
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    index.put(image,[])
    index.record_managed_completion(
        image,rules_fingerprint=service.current_rules_fingerprint(),
        job_fingerprint=service.current_job_fingerprint(),
    )
    index.record_schema_migration_completion(
        image,target_version=SCHEMA_VERSION,
    )

    assert index.remove_missing([])==1
    assert index.all_records()==[]
    connection=index.connect()
    try:
        count=connection.execute("SELECT COUNT(*) FROM managed_scan_checkpoints").fetchone()[0]
        migration_count=connection.execute(
            "SELECT COUNT(*) FROM image_schema_migration_checkpoints"
        ).fetchone()[0]
    finally:
        connection.close()
    assert count==0
    assert migration_count==0


def test_interrupted_scan_restores_progress_and_saved_view_from_per_image_checkpoints(tmp_path):
    images=[_image(tmp_path/f"resume_{index}.png",bytes([index])) for index in range(12)]
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    from core.dataset_manager import DatasetManager
    manager=DatasetManager(root=tmp_path,images=list(images),index=index)
    first_metadata=FakeMetadata(); first_service=ImageAuthorityInitializationService(
        first_metadata,batch_size=1,
    )
    rules=first_service.current_rules_fingerprint(); job=first_service.current_job_fingerprint()
    connection=index.connect(); stop={"value":False}
    def checkpoint(image,record):
        manager.cache_managed_record(image,record,db=connection)
        index.record_managed_completion(
            image,rules_fingerprint=rules,job_fingerprint=job,db=connection,
        )
        connection.commit()
    def first_progress(current,total,name):
        if current==5:
            stop["value"]=True
    first=first_service.initialize_many(
        images,progress=first_progress,should_cancel=lambda:stop["value"],
        on_complete=checkpoint,
    )
    connection.close()

    assert first.cancelled and first.created==5
    assert len(index.all_records())==5
    trusted=index.trusted_managed_images(
        images,rules_fingerprint=rules,job_fingerprint=job,
    )
    assert trusted==set(images[:5])

    second_metadata=FakeMetadata(); progress=[]
    second_service=ImageAuthorityInitializationService(
        second_metadata,batch_size=1,trusted_existing=trusted,
    )
    second=second_service.initialize_many(
        images,progress=lambda current,total,name:progress.append((current,total,name)),
    )

    assert progress[0]==(5,12,"Restored completed work")
    assert second.reused==5 and second.created==7 and second.failed==0
    assert len(second_metadata.calls)==7


def test_dataset_refresh_worker_publishes_partial_scan_before_resume(monkeypatch,tmp_path):
    from types import SimpleNamespace
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    images=[_image(tmp_path/f"worker_{index:03}.png",bytes([index])) for index in range(40)]
    monkeypatch.setattr(
        "core.image_authority_initialization.MetadataSyncService",FakeMetadata,
    )
    settings=SimpleNamespace(
        auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    manager=DatasetManager(); cancelled=[]; inventory_ready={"value":False}
    first=DatasetRefreshWorker(manager,tmp_path,True,settings=settings)
    first.inventory_ready.connect(
        lambda _summary:inventory_ready.update(value=True)
    )
    first.progress.connect(
        lambda current,total,name:
        first.cancel()
        if inventory_ready["value"] and current>=25 else None
    )
    first.cancelled.connect(cancelled.append)
    first.run()

    assert cancelled
    assert manager.index is not None and len(manager.index.all_records())==25
    restored=DatasetManager(); restored_summary=restored.restore_cached(tmp_path)
    assert restored_summary is not None and restored_summary.images==25
    probe=ImageAuthorityInitializationService(
        FakeMetadata(),gather_source_evidence=False,
    )
    retained=manager.index.trusted_managed_images(
        images,
        rules_fingerprint=probe.current_rules_fingerprint(),
        job_fingerprint=probe.current_job_fingerprint(),
        require_rule_results=True,
    )
    assert retained==set(images[:25])

    progress=[]; completed=[]
    second=DatasetRefreshWorker(manager,tmp_path,True,settings=settings)
    second.progress.connect(lambda current,total,name:progress.append((current,total,name)))
    second.complete.connect(completed.append)
    second.run()

    assert completed and completed[0].images==40
    assert progress[0][0]==25
    assert len(manager.index.all_records())==40


def test_unchanged_startup_shares_one_signature_validation_across_consumers(
    monkeypatch,tmp_path,
):
    from types import SimpleNamespace
    from core.dataset_index import DatasetIndex
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    images=[_image(tmp_path/f"remembered_{index:03}.png",bytes([index])) for index in range(8)]
    metadata_instances=[]
    class TrackingMetadata(FakeMetadata):
        def __init__(self):
            super().__init__(); metadata_instances.append(self)
    monkeypatch.setattr(
        "core.image_authority_initialization.MetadataSyncService",TrackingMetadata,
    )
    settings=SimpleNamespace(
        auto_import_source_evidence=True,
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    first=DatasetRefreshWorker(DatasetManager(),tmp_path,True,settings=settings)
    first.run()
    assert len(metadata_instances)==1 and len(metadata_instances[0].calls)==1
    for scope in ("dataset","ingest"):
        first.dataset.index.record_workflow_states(
            {image:{"scope":scope} for image in images},
            context_fingerprint=scope,cache_scope=scope,
        )

    calls=[]; original=DatasetIndex.fingerprint
    def counted(image):
        calls.append(Path(image)); return original(image)
    monkeypatch.setattr(DatasetIndex,"fingerprint",staticmethod(counted))
    restored=DatasetManager(); completed=[]
    second=DatasetRefreshWorker(
        restored,tmp_path,True,restore_cached=True,settings=settings,
    )
    second.complete.connect(completed.append)
    second.run()

    assert completed and completed[0].reused_from_cache==len(images)
    assert calls==images
    assert set(restored.validated_records)==set(images)
    assert restored.changed_images==set()
    assert len(metadata_instances)==2 and metadata_instances[1].calls==[]
    for scope in ("dataset","ingest"):
        assert set(restored.index.cached_workflow_states(
            context_fingerprint=scope,cache_scope=scope,
        ))==set(images)

    changed=images[3]
    changed.write_bytes(b"changed synthetic image bytes")
    refreshed=DatasetManager(); refreshed_complete=[]
    third=DatasetRefreshWorker(
        refreshed,tmp_path,True,restore_cached=True,settings=settings,
    )
    third.complete.connect(refreshed_complete.append)
    third.run()

    assert refreshed_complete
    assert refreshed.changed_images=={changed}
    assert set(refreshed.validated_records)==set(images)
    assert len(metadata_instances)==3 and metadata_instances[2].calls==[]


def test_startup_publishes_inventory_only_after_changed_projection_is_retired(
    monkeypatch,tmp_path,
):
    from core.dataset_manager import DatasetManager
    from core.image_workflow_state import ImageWorkflowState
    from qt_app.workers import DatasetRefreshWorker

    image=_image(tmp_path/"changed.png")
    original=DatasetManager(); original.inventory(tmp_path)
    original.index.put(image,["solo"])
    state=ImageWorkflowState(
        key="reviewed",color="green",label="Complete",detail="Ready",
        score=100,ready=True,
    )
    original.index.record_workflow_states(
        {image:state.to_cache_dict()},context_fingerprint="context-a",
    )
    image.with_suffix(".txt").write_text("external change",encoding="utf-8")
    monkeypatch.setattr(
        "core.image_authority_initialization.MetadataSyncService",FakeMetadata,
    )
    settings=SimpleNamespace(
        auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    restored=DatasetManager(); at_inventory=[]
    worker=DatasetRefreshWorker(
        restored,tmp_path,True,restore_cached=True,settings=settings,
    )
    worker.inventory_ready.connect(
        lambda _summary:at_inventory.append(
            restored.index.cached_workflow_states(
                context_fingerprint="context-a",
            )
        )
    )

    worker.run()

    assert at_inventory==[{}]


def test_startup_inventory_reports_discovery_progress_and_cancels_safely(
    tmp_path,
):
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    for index in range(60):
        _image(tmp_path/f"discover_{index:03}.png",bytes([index]))
    worker=DatasetRefreshWorker(DatasetManager(),tmp_path,True,settings=None)
    progress=[]; cancelled=[]; published=[]
    worker.progress.connect(
        lambda current,total,name:(
            progress.append((current,total,name)),
            worker.cancel() if total==0 and current>=25 else None,
        )
    )
    worker.cancelled.connect(cancelled.append)
    worker.inventory_ready.connect(published.append)

    worker.run()

    assert progress and progress[0][0]>=25 and progress[0][1]==0
    assert cancelled and published==[]


def test_rule_change_defers_validated_startup_results_without_reopening_sidecars(
    monkeypatch,tmp_path,
):
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    images=[_image(tmp_path/f"deferred_{index:03}.png",bytes([index])) for index in range(8)]
    monkeypatch.setattr(
        "core.image_authority_initialization.MetadataSyncService",FakeMetadata,
    )
    settings=SimpleNamespace(
        auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    DatasetRefreshWorker(DatasetManager(),tmp_path,True,settings=settings).run()

    monkeypatch.setattr(
        ImageAuthorityInitializationService,"current_rules_fingerprint",
        lambda _self:"changed-system-knowledge-and-rules",
    )
    original_read=Path.read_bytes

    def guarded_read(path):
        if path.suffixes[-2:]==[".tags",".json"]:
            raise AssertionError("remembered startup reopened an authority sidecar")
        return original_read(path)

    monkeypatch.setattr(Path,"read_bytes",guarded_read)
    restored=DatasetManager(); authority_results=[]; completed=[]
    worker=DatasetRefreshWorker(
        restored,tmp_path,True,restore_cached=True,settings=settings,
    )
    worker.authority_initialization_complete.connect(authority_results.append)
    worker.complete.connect(completed.append)
    worker.run()

    assert completed and authority_results
    result=authority_results[0]
    assert result.reused==len(images) and result.failed==0
    assert set(result.deferred_rule_refresh_paths)==set(images)
    assert restored.index.metadata("managed_image_rules_fingerprint")!=(
        "changed-system-knowledge-and-rules"
    )


def test_main_window_defers_stale_rule_results_until_foreground_startup_work_yields(tmp_path):
    from qt_app.main_window import TagManagerWindow

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    refresh=Mock()
    window=SimpleNamespace(
        _authority_initialization_results=[],
        _pending_startup_derived_paths=set(),
        _startup_derived_refresh_scheduled=False,
        state=SimpleNamespace(
            derived_refresh=refresh,jobs=SimpleNamespace(shutting_down=False),
        ),
    )
    result=SimpleNamespace(
        deferred_rule_refresh_paths=[first,second,first],
    )

    TagManagerWindow._authority_initialization_complete(window,result)

    assert window._authority_initialization_results==[result]
    assert window._pending_startup_derived_paths=={first,second}
    refresh.request.assert_not_called()

    TagManagerWindow._start_startup_derived_refresh(window)

    refresh.request.assert_called_once_with(
        (first,second),
        cause=(
            "System Knowledge or Automation changed; refreshing "
            "rebuildable local results"
        ),
    )


def test_cancelled_startup_validation_stops_at_a_bounded_cached_checkpoint(
    monkeypatch,tmp_path,
):
    from types import SimpleNamespace
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    images=[_image(tmp_path/f"cancel_{index:03}.png",bytes([index])) for index in range(40)]
    monkeypatch.setattr(
        "core.image_authority_initialization.MetadataSyncService",FakeMetadata,
    )
    settings=SimpleNamespace(
        auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,
        auto_run_joy_on_managed_images=False,
    )
    DatasetRefreshWorker(DatasetManager(),tmp_path,True,settings=settings).run()

    restored=DatasetManager(); cancelled=[]; validating={"active":False}
    worker=DatasetRefreshWorker(
        restored,tmp_path,True,restore_cached=True,settings=settings,
    )
    worker.phase.connect(
        lambda label:validating.update(active=label=="Validating saved image data")
    )
    worker.progress.connect(
        lambda current,_total,_name:
        worker.cancel() if validating["active"] and current>=25 else None
    )
    worker.cancelled.connect(cancelled.append)
    worker.run()

    assert cancelled
    assert len(restored.validated_records)==25
    assert len(restored.indexed_images)==25
    assert restored.changed_images==set()


def test_projection_rules_preserve_confirmed_and_candidate_facts_while_conflicts_flag_review(tmp_path):
    image=_image(tmp_path/"rules.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=[
        "red hair","shirt","blue shirt","watermark",
    ],
                                      plain_language=["A confirmed portrait description."])
    record.annotation.source["rejected_tags"]=["watermark"]
    record.annotation.source["rejected_descriptions"]=["Rejected source prose."]
    record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(
        "coat, red coat, blue hair, watermark, "
        "A confirmed portrait description., Rejected source prose., "
        "The subject is shown against a pale studio background.",encoding="utf-8",
    )
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],
        "merge_rules":[
            {"remove":["shirt","blue shirt"],"replace":"blue shirt",
             "confidence":1.0,"requires_review":False},
            {"remove":["coat","red coat"],"replace":"red coat",
             "confidence":1.0,"requires_review":False},
        ],
    },conflicts=ConflictRuleEngine([
        ConflictRule("hair_color",["red hair","blue hair"],label="Hair color conflict"),
    ]))

    derived=[]
    result=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,
        journal=OperationJournal(tmp_path/"operation_journal.jsonl"),
        refresh_external_evidence=True,
    ).initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )
    updated=ImageRecord(image)
    findings=updated.annotation.source["candidate_findings"]
    values={item["value"] for item in findings}

    assert result.refreshed==1 and result.automated==0 and result.warnings==1
    assert result.evidence_counts.reread_images==1
    assert result.evidence_counts.source_reads==2
    assert result.evidence_counts.conflicted_values==1
    assert set(updated.annotation.all_structured_tags())=={
        "red hair","shirt","blue shirt","watermark",
    }
    assert updated.annotation.plain_language==["A confirmed portrait description."]
    assert {"coat","red coat"}.issubset(values)
    assert "watermark" not in values and "Rejected source prose." not in values
    assert "A confirmed portrait description." not in values
    blue=next(
        item for item in derived[0]["candidate_findings"]
        if item["value"]=="blue hair"
    )
    assert blue["review_required"] and "Hair color conflict" in blue["conflicts"][0]
    automation=derived[0]["candidate_automation"]
    assert automation["applied_rules"]==[]
    assert automation["projection_rules"]
    assert automation["conflicts"][0]["rule_id"]=="hair_color"
    state=derived[0]["automatic_rule_state"]
    assert state["transform_rules"]["mode"]=="training_projection_only"
    assert state["transform_rules"]["applied_rules"]==[]
    assert len(state["transform_rules"]["matching_rules"])==2
    assert state["conflict_rules"]=={"mode":"review_only","matches":[]}
    operation=OperationJournal(tmp_path/"operation_journal.jsonl").latest(
        kind="automatic_image_rules",
    )
    assert operation is None
    assert "candidate_automation" not in updated.annotation.source
    assert "automatic_rule_state" not in updated.annotation.source
    assert "managed_scan" not in updated.annotation.source


def test_unresolved_template_from_txt_is_preserved_as_ambiguous_evidence(tmp_path):
    image=_image(tmp_path/"template-evidence.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["solo"])
    record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(
        "{color} thighhighs, blue thighhighs", encoding="utf-8",
    )
    engine=AutomationEngine({
        "variables":{"color":["blue","red"]},
        "wildcard_rules":[],"combine_rules":[],"ignore_rules":[],
        "merge_rules":[{
            "remove":["thighhighs","{color} thighhighs"],
            "replace":"{color} thighhighs",
            "confidence":1.0,"requires_review":False,
        }],
    })

    ImageAuthorityInitializationService(
        FakeMetadata(), automation_engine=engine,
        journal=OperationJournal(tmp_path/"operation_journal.jsonl"),
        refresh_external_evidence=True,
    ).initialize_many([image])

    updated=ImageRecord(image)
    template=next(
        item for item in updated.annotation.source["candidate_findings"]
        if item["value"]=="{color} thighhighs"
    )
    assert template["kind"]=="ambiguous" and template["review_required"]
    assert "{color} thighhighs" in updated.annotation.source["evidence"][0]["raw_text"]
    assert "{color} thighhighs" not in updated.annotation.all_structured_tags()


def test_candidate_projection_context_never_replaces_imported_fact(tmp_path):
    image=_image(tmp_path/"confirmed-candidate-rule.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["coat"])
    record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text("red coat",encoding="utf-8")
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],"ignore_rules":[],
        "merge_rules":[{
            "remove":["coat","red coat"],"replace":"outerwear",
            "confidence":1.0,"requires_review":False,
        }],
    })

    derived=[]
    result=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,refresh_external_evidence=True,
    ).initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )
    updated=ImageRecord(image)

    assert result.refreshed==1
    assert updated.annotation.all_structured_tags()==["coat"]
    assert [item["value"] for item in updated.annotation.source["candidate_findings"]]==["red coat"]
    automation=derived[0]["candidate_automation"]
    assert automation["applied_rules"]==[]
    assert automation["projection_rules"]


def test_changed_txt_is_ignored_normally_and_forced_refresh_preserves_authority(tmp_path):
    image=_image(tmp_path/"changed.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["confirmed tag"])
    record.annotation.source["rejected_tags"]=["ignored tag"]
    record.modified=True; record.save_sidecar(force=True)
    caption=image.with_suffix(".txt"); caption.write_text("old candidate",encoding="utf-8")
    metadata=FakeMetadata(); forced=ImageAuthorityInitializationService(
        metadata,refresh_external_evidence=True,
    )
    forced.initialize_many([image]); metadata.calls.clear()
    caption.write_text("new candidate, ignored tag",encoding="utf-8")

    normal=ImageAuthorityInitializationService(metadata).initialize_many([image])
    cached=ImageRecord(image)
    result=forced.initialize_many([image])
    updated=ImageRecord(image)

    assert normal.reused==1
    assert {item["value"] for item in cached.annotation.source["candidate_findings"]}=={"old candidate"}
    assert result.refreshed==1 and metadata.calls==[[image]]
    assert updated.annotation.sdxl_tags==["confirmed tag"]
    assert {item["value"] for item in updated.annotation.source["candidate_findings"]}=={"new candidate"}


def test_changed_image_sets_cached_metadata_aside_without_rereading(tmp_path):
    image=_image(tmp_path/"changed-image.png")
    metadata=FakeMetadata({image:{
        "tags":["old embedded tag"],"plain_language":[],"generation_info":[],
        "generation_records":[{
            "source":"Image metadata","source_field":"Parameters",
            "format":"automatic1111","raw":"old payload",
        }],"raw_generation_fields":{"Parameters":"old payload"},
        "standard_metadata":{"FileType":"PNG"},
    }})
    service=ImageAuthorityInitializationService(metadata)
    service.initialize_many([image]); metadata.calls.clear()
    image.write_bytes(b"replacement image content")

    result=service.initialize_many([image])
    record=ImageRecord(image)

    assert metadata.calls==[] and result.refreshed==1
    assert not any(
        item.get("value")=="old embedded tag"
        for item in record.annotation.source["candidate_findings"]
    )
    assert record.annotation.source["stale_metadata_observations"][-1]["evidence"]["tags"]==["old embedded tag"]
    assert record.annotation.source["source_fingerprints"]["metadata"]["status"]=="stale"
    assert record.annotation.generation_records==[] and record.annotation.standard_metadata=={}
    assert any(issue.code=="metadata_stale" for issue in result.issues)


def test_concurrent_sidecar_or_source_change_is_never_overwritten(tmp_path):
    appeared=_image(tmp_path/"appeared.png")
    changed=_image(tmp_path/"changed-during-read.png")
    changed_txt=changed.with_suffix(".txt"); changed_txt.write_text("first value",encoding="utf-8")
    external={"schema_version":SCHEMA_VERSION,"image":appeared.name,"sdxl_tags":["external authority"]}

    class ConcurrentMetadata(FakeMetadata):
        def read_embedded_many(self,images):
            appeared.with_suffix(".tags.json").write_text(json.dumps(external),encoding="utf-8")
            changed_txt.write_text("second value",encoding="utf-8")
            return super().read_embedded_many(images)

    result=ImageAuthorityInitializationService(ConcurrentMetadata()).initialize_many([appeared,changed])

    assert result.created==0 and result.failed==2
    assert json.loads(appeared.with_suffix(".tags.json").read_text(encoding="utf-8"))==external
    assert not changed.with_suffix(".tags.json").exists()
    assert {issue.code for issue in result.issues}=={"concurrent_sidecar","initialization_failed"}


def test_failed_refresh_never_restores_over_a_concurrent_writer(tmp_path,monkeypatch):
    image=_image(tmp_path/"refresh-race.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    image.with_suffix(".txt").write_text("changed evidence",encoding="utf-8")
    external={"schema_version":SCHEMA_VERSION,"image":image.name,"sdxl_tags":["external authority"]}

    def racing_save(record,*,force=False):
        record.sidecar_path.write_text(json.dumps(external),encoding="utf-8")
        raise RuntimeError("synthetic concurrent write")
    monkeypatch.setattr(ImageRecord,"save_sidecar",racing_save)

    result=ImageAuthorityInitializationService(
        FakeMetadata(),refresh_external_evidence=True,
    ).initialize_many([image])

    assert result.failed==1
    assert json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))==external


def test_cancel_and_restart_resume_at_per_image_atomic_boundaries(tmp_path):
    images=[_image(tmp_path/f"image_{index}.png",bytes([index])) for index in range(4)]
    stop={"value":False}
    def progress(current,total,name):
        if current==1: stop["value"]=True
    service=ImageAuthorityInitializationService(FakeMetadata(),batch_size=1)

    first=service.initialize_many(images,progress=progress,should_cancel=lambda:stop["value"])
    stop["value"]=False
    second=service.initialize_many(images)

    assert first.cancelled and first.created==1
    assert second.reused==1 and second.created==3 and second.failed==0
    assert all(image.with_suffix(".tags.json").is_file() for image in images)


def test_metadata_scope_is_published_before_small_batch_and_cancel_saves_nothing(tmp_path):
    images=[_image(tmp_path/f"small-{index}.png") for index in range(12)]
    status=[]; stop={"value":False}

    class CancellingMetadata(FakeMetadata):
        def read_embedded_many(self,values):
            assert status[-1]==(
                0,12,"Reading Metadata batch 1 of 1 (12 image(s))",
            )
            stop["value"]=True
            return super().read_embedded_many(values)

    result=ImageAuthorityInitializationService(
        CancellingMetadata(),batch_size=64,
    ).initialize_many(
        images,status=lambda *values:status.append(values),
        should_cancel=lambda:stop["value"],
    )

    assert result.cancelled and result.processed==0
    assert status[0]==(0,12,"Preparing Image Knowledge batch 1 of 1")
    assert not any(image.with_suffix(".tags.json").exists() for image in images)


def test_large_reused_startup_reports_scope_without_filesystem_or_metadata_reads(tmp_path):
    images=[tmp_path/f"remembered-{index:05d}.png" for index in range(9_537)]
    metadata=FakeMetadata(); progress=[]

    result=ImageAuthorityInitializationService(
        metadata,trusted_existing=images,
    ).initialize_many(images,progress=lambda *values:progress.append(values))

    assert result.reused==9_537 and result.processed==9_537
    assert progress==[(9_537,9_537,"Restored completed work")]
    assert metadata.calls==[]


def test_persistent_metadata_timeout_is_for_the_complete_batch():
    from core.metadata_sync import _PersistentExifToolReader

    reader=_PersistentExifToolReader("synthetic-exiftool",timeout=0.05)
    process=Mock(); process.poll.return_value=None
    reader._process=process; reader._start=Mock(); reader._lines=Mock()
    reader._lines.get.return_value=b"partial JSON\n"

    with patch(
        "core.metadata_sync.time.monotonic",
        side_effect=(100.0,100.01,100.06),
    ), pytest.raises(TimeoutError,match="Metadata batch"):
        reader.execute(("-j","one.png"))

    assert reader._lines.get.call_count==1
    assert reader._lines.get.call_args.kwargs["timeout"]<=0.05
    process.kill.assert_called_once_with()


def test_one_shot_metadata_read_has_timeout_and_clear_failure(tmp_path,monkeypatch):
    from core.metadata_sync import MetadataSyncService

    image=tmp_path/"timeout.png"
    service=MetadataSyncService(
        "synthetic-exiftool",persistent_reads=False,read_timeout=7.0,
    )
    monkeypatch.setattr(service,"is_available",lambda:True)
    with patch(
        "core.metadata_sync.subprocess.run",
        side_effect=subprocess.TimeoutExpired(("exiftool",),7.0),
    ) as run:
        result=service.read_embedded_many((image,))

    assert run.call_args.kwargs["timeout"]==7.0
    assert isinstance(result[image],TimeoutError)
    assert "one-shot Metadata batch within 7 seconds" in str(result[image])


def test_persistent_timeout_recovers_once_with_the_same_bounded_timeout(
    tmp_path,monkeypatch,
):
    from core.metadata_sync import MetadataSyncService

    image=tmp_path/"recovered.png"
    service=MetadataSyncService("synthetic-exiftool",read_timeout=3.0)
    monkeypatch.setattr(service,"is_available",lambda:True)
    reader=Mock(); reader.execute.side_effect=TimeoutError("persistent timeout")
    service._reader=reader
    payload=json.dumps([{"SourceFile":str(image),"FileType":"PNG"}]).encode()
    completed=SimpleNamespace(stdout=payload,stderr=b"",returncode=0)
    with patch("core.metadata_sync.subprocess.run",return_value=completed) as run:
        result=service.read_embedded_many((image,))

    assert not isinstance(result[image],Exception)
    assert run.call_args.kwargs["timeout"]==3.0
    reader.close.assert_called_once_with(force=True)


def test_cancel_after_persistent_wait_skips_one_shot_recovery(tmp_path,monkeypatch):
    from core.metadata_sync import MetadataSyncService

    image=tmp_path/"cancelled.png"; stop={"value":False}
    service=MetadataSyncService("synthetic-exiftool",read_timeout=3.0)
    monkeypatch.setattr(service,"is_available",lambda:True)
    reader=Mock()
    def timeout(_arguments):
        stop["value"]=True
        raise TimeoutError("persistent timeout")
    reader.execute.side_effect=timeout; service._reader=reader
    with patch(
        "core.metadata_sync.subprocess.run",
        side_effect=AssertionError("cancelled read must not start recovery"),
    ):
        result=service.read_embedded_many(
            (image,),should_cancel=lambda:stop["value"],
        )

    assert isinstance(result[image],InterruptedError)
    reader.close.assert_called_once_with(force=True)


def test_partial_failure_is_explicit_and_does_not_stop_other_images(tmp_path,monkeypatch):
    good=_image(tmp_path/"good.png"); readonly=_image(tmp_path/"readonly.png")
    original=ImageRecord.create_sidecar
    def create(record):
        if record.image_path==readonly:
            raise PermissionError("read-only shared folder")
        return original(record)
    monkeypatch.setattr(ImageRecord,"create_sidecar",create)

    result=ImageAuthorityInitializationService(FakeMetadata()).initialize_many([readonly,good])

    assert result.created==1 and result.failed==1
    assert good.with_suffix(".tags.json").is_file()
    assert not readonly.with_suffix(".tags.json").exists()
    assert "write access" in result.issues[0].recovery


def test_unavailable_image_is_explicit_and_never_creates_authority(tmp_path):
    missing=tmp_path/"unavailable.png"

    result=ImageAuthorityInitializationService(FakeMetadata()).initialize_many([missing])

    assert result.failed==1 and result.issues[0].code=="image_unavailable"
    assert "Restore access" in result.issues[0].recovery
    assert not missing.with_suffix(".tags.json").exists()


def test_metadata_failure_still_creates_minimal_authority_with_retry_guidance(tmp_path):
    image=_image(tmp_path/"metadata-failure.png")

    class FailedMetadata(FakeMetadata):
        def read_embedded_many(self,images):
            self.calls.append(list(images))
            return {Path(value):RuntimeError("shared drive disconnected") for value in images}

    result=ImageAuthorityInitializationService(FailedMetadata()).initialize_many([image])
    payload=json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))

    assert result.created==1 and result.failed==0 and result.warnings==1
    assert result.issues[0].code=="metadata_unavailable"
    assert "refresh" in result.issues[0].recovery.casefold()
    assert payload["source"]["source_fingerprints"]["metadata"]["status"]=="error"
    assert payload["source"]["candidate_findings"]==[]


def test_invalid_existing_sidecar_is_reported_and_left_byte_exact(tmp_path):
    image=_image(tmp_path/"invalid.png")
    sidecar=image.with_suffix(".tags.json"); original=b"[invalid sidecar]"
    sidecar.write_bytes(original)

    result=ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])

    assert result.failed==1 and result.issues[0].code=="invalid_sidecar"
    assert sidecar.read_bytes()==original


def test_source_import_can_be_disabled_without_skipping_minimal_authority(tmp_path):
    image=_image(tmp_path/"disabled.png")
    image.with_suffix(".txt").write_text("solo, blue eyes",encoding="utf-8")
    metadata=FakeMetadata()

    result=ImageAuthorityInitializationService(
        metadata,gather_source_evidence=False,
    ).initialize_many([image])
    payload=json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))

    assert result.created==1 and metadata.calls==[]
    assert payload["source"]["candidate_findings"]==[]
    assert "managed_scan" not in payload["source"]
    assert payload["file_identity"]["sha256"]


def test_rule_change_uses_cached_sources_without_pruning_confirmed_data(tmp_path):
    image=_image(tmp_path/"rule-change.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["temporary tag"])
    record.modified=True; record.save_sidecar(force=True)
    metadata=FakeMetadata()
    first_engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[],"merge_rules":[],
    })
    ImageAuthorityInitializationService(
        metadata,automation_engine=first_engine,
    ).initialize_many([image])
    metadata.calls.clear()
    sidecar=image.with_suffix(".tags.json")
    before_bytes=sidecar.read_bytes(); before_stat=sidecar.stat()
    ignore_engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"temporary tag"}],"merge_rules":[],
    })

    derived=[]
    result=ImageAuthorityInitializationService(
        metadata,automation_engine=ignore_engine,
        journal=OperationJournal(tmp_path/"rules.jsonl"),
    ).initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )

    updated=ImageRecord(image)
    after_stat=sidecar.stat()
    assert result.refreshed==0 and result.reused==1
    assert result.cache_refreshed==1 and result.automated==0 and metadata.calls==[]
    assert sidecar.read_bytes()==before_bytes
    assert (after_stat.st_size,after_stat.st_mtime_ns)==(
        before_stat.st_size,before_stat.st_mtime_ns,
    )
    assert updated.annotation.all_structured_tags()==["temporary tag"]
    state=derived[0]["automatic_rule_state"]["transform_rules"]
    assert state["mode"]=="training_projection_only"
    assert state["matching_rules"]==["Ignore: temporary tag → removed"]
    assert state["applied_rules"]==[]


def test_confirmed_conflict_is_diagnostic_and_never_changes_authority(tmp_path):
    image=_image(tmp_path/"confirmed-conflict.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["red hair","blue hair"])
    record.modified=True; record.save_sidecar(force=True)
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[],"merge_rules":[],
    },conflicts=ConflictRuleEngine([
        ConflictRule("hair_color",["red hair","blue hair"],label="Hair color conflict"),
    ]))

    derived=[]
    result=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,
    ).initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )
    updated=ImageRecord(image)

    assert result.refreshed==1 and result.conflicts==1
    assert set(updated.annotation.all_structured_tags())=={"red hair","blue hair"}
    matches=derived[0]["automatic_rule_state"]["conflict_rules"]
    assert matches["mode"]=="review_only" and matches["matches"][0]["rule_id"]=="hair_color"


def test_confirmed_projection_refresh_needs_no_journal_and_preserves_fact(tmp_path):
    image=_image(tmp_path/"no-journal.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["watermark"])
    record.modified=True; record.save_sidecar(force=True)
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    sidecar=image.with_suffix(".tags.json")
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[{"tag":"watermark"}],"merge_rules":[],
    })

    before=sidecar.read_bytes(); before_stat=sidecar.stat(); derived=[]
    result=ImageAuthorityInitializationService(
        FakeMetadata(),automation_engine=engine,
    ).initialize_many(
        [image],on_cache_complete=lambda _image,_record,value:derived.append(value),
    )

    updated=ImageRecord(image)
    after_stat=sidecar.stat()
    assert result.failed==0 and result.refreshed==0 and result.cache_refreshed==1
    assert sidecar.read_bytes()==before
    assert after_stat.st_mtime_ns==before_stat.st_mtime_ns
    assert updated.annotation.all_structured_tags()==["watermark"]
    state=derived[0]["automatic_rule_state"]["transform_rules"]
    assert state["mode"]=="training_projection_only"
    assert state["matching_rules"]==["Ignore: watermark → removed"]
    assert "latest_operation" not in updated.annotation.source


def test_existing_json_requires_forced_external_refresh_even_after_import_is_enabled(tmp_path):
    image=_image(tmp_path/"enable-import.png")
    image.with_suffix(".txt").write_text("solo, blue eyes",encoding="utf-8")
    metadata=FakeMetadata()
    disabled=ImageAuthorityInitializationService(
        metadata,gather_source_evidence=False,
    ).initialize_many([image])
    normal=ImageAuthorityInitializationService(
        metadata,gather_source_evidence=True,
    ).initialize_many([image])
    enabled=ImageAuthorityInitializationService(
        metadata,gather_source_evidence=True,refresh_external_evidence=True,
    ).initialize_many([image])
    record=ImageRecord(image)

    assert disabled.created==1 and normal.reused==1 and enabled.refreshed==1
    assert {item["value"] for item in record.annotation.source["candidate_findings"]}=={"solo","blue eyes"}
    assert "managed_scan" not in record.annotation.source
    assert record.annotation.source["source_fingerprints"]["txt"]["sha256"]


class FakeTagBackend:
    model_id="test/tagger"
    batch_size=1

    def __init__(self): self.calls=0; self.tag="blue eyes"

    def evidence_identity(self):
        return {"model_id":self.model_id,"model_revision":"v1","kind":"sdxl_tags",
                "prompt":"","settings":{"threshold":.5}}

    def analyze(self,image):
        self.calls+=1
        return InterrogationResult(
            self.model_id,"sdxl_tags",[TagPrediction(self.tag,.91)],
            model_revision="v1",settings={"threshold":.5},
        )


def _automatic_settings():
    return SimpleNamespace(
        auto_run_wd_on_managed_images=True,
        auto_run_joy_on_managed_images=False,
        auto_merge_ai_tags=False,
        wd_consensus_minimum=1,
    )


def test_automatic_ai_records_completion_skips_current_and_allows_force(tmp_path):
    image=_image(tmp_path/"automatic-ai.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    backend=FakeTagBackend(); ai=AIInterrogationService()
    automatic=AutomaticAIAnalysisService(
        _automatic_settings(),ai=ai,tag_backends=[backend],
    )

    first=automatic.analyze_many([image])
    second=automatic.analyze_many([image])
    backend.tag="red eyes"
    forced=ai.analyze_batch(
        [image],backend,force=True,run_mode="forced",
    )
    payload=json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))

    assert first.processed==1 and second.skipped==1 and forced.processed==1
    assert first.changed_paths==[image]
    assert second.changed_paths==[]
    assert backend.calls==2
    runs=payload["source"]["ai_analysis_runs"]
    assert len(runs)==1
    marker=next(iter(runs.values()))
    assert marker["status"]=="complete" and marker["mode"]=="forced"
    assert marker["completed_at"] and marker["image_hash"]
    evidence=payload["ai_evidence"]
    assert len(evidence)==1 and [item["tag"] for item in evidence[0]["tags"]]==["red eyes"]


def test_automatic_ai_reuses_backend_across_bounded_chunks_and_releases_once(tmp_path):
    images=[_image(tmp_path/f"automatic-chunk-{index}.png") for index in range(2)]
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many(images)

    class ReleasingBackend(FakeTagBackend):
        def __init__(self): super().__init__(); self.releases=0
        def release(self): self.releases+=1

    backend=ReleasingBackend()
    result=AutomaticAIAnalysisService(
        _automatic_settings(),ai=AIInterrogationService(),tag_backends=[backend],
        batch_size=1,
    ).analyze_many(images)

    assert result.processed==2 and backend.calls==2 and backend.releases==1


def test_automatic_ai_progress_finishes_after_tag_review_and_description(tmp_path):
    image=_image(tmp_path/"automatic-progress.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    first=FakeTagBackend(); first.model_id="test/tagger-a"
    second=FakeTagBackend(); second.model_id="test/tagger-b"

    class DescriptionBackend:
        model_id="test/description"

        def evidence_identity(self):
            return {
                "model_id":self.model_id,"model_revision":"v1",
                "kind":"plain_language","prompt":"describe","settings":{},
            }

        def analyze(self,_image):
            return InterrogationResult(
                self.model_id,"plain_language",[],
                plain_language="A synthetic description.",
                model_revision="v1",prompt="describe",
            )

    settings=_automatic_settings()
    settings.auto_run_joy_on_managed_images=True
    events=[]

    result=AutomaticAIAnalysisService(
        settings,ai=AIInterrogationService(),tag_backends=[first,second],
        description_backend=DescriptionBackend(),batch_size=1,
    ).analyze_many(
        [image],progress=lambda current,total,label:events.append(
            (current,total,label)
        ),
    )

    assert result.processed==3
    assert events[-1][0]==events[-1][1]
    assert events[-1][2]==image.name
    assert all(current<total for current,total,_label in events[:-1])


def test_automatic_ai_records_and_clears_its_owned_runtime_lease(tmp_path):
    image=_image(tmp_path/"automatic-ai-lease.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])

    class FakeLease:
        def __init__(self): self.events=[]
        def tracked(self,label):
            lease=self
            class Tracking:
                def __enter__(self): lease.events.append(("begin",label))
                def __exit__(self,*_): lease.events.append(("finish",label))
            return Tracking()

    lease=FakeLease()
    result=AutomaticAIAnalysisService(
        _automatic_settings(),ai=AIInterrogationService(),
        tag_backends=[FakeTagBackend()],ai_work_lease=lease,
    ).analyze_many([image])

    assert result.processed==1
    assert lease.events==[
        ("begin","Automatic AI analysis"),("finish","Automatic AI analysis"),
    ]


def test_cancelled_ai_batch_releases_backend_without_saving_partial_evidence(tmp_path):
    image=_image(tmp_path/"cancelled-description.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])

    class CancelledBackend:
        model_id="test/description"

        def __init__(self): self.cancelled=False; self.releases=0
        def evidence_identity(self):
            return {
                "model_id":self.model_id,"model_revision":"v1",
                "kind":"plain_language","prompt":"describe","settings":{},
            }
        def analyze_with_cancellation(self,_image,_should_cancel):
            self.cancelled=True
            return InterrogationResult(
                self.model_id,"plain_language",plain_language="partial result",
                model_revision="v1",prompt="describe",
            )
        def release(self): self.releases+=1

    backend=CancelledBackend()
    with pytest.raises(InterruptedError,match="cancelled safely"):
        AIInterrogationService().analyze_batch(
            [image],backend,should_cancel=lambda:backend.cancelled,
        )

    assert backend.releases==1
    assert ImageRecord(image).annotation.ai_evidence==[]


def test_automatic_plain_language_cancellation_is_reported_and_releases_once(tmp_path):
    image=_image(tmp_path/"automatic-cancelled-description.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])

    class CancelledBackend:
        model_id="test/description"

        def __init__(self): self.cancelled=False; self.releases=0
        def evidence_identity(self):
            return {
                "model_id":self.model_id,"model_revision":"v1",
                "kind":"plain_language","prompt":"describe","settings":{},
            }
        def analyze_with_cancellation(self,_image,_should_cancel):
            self.cancelled=True
            return InterrogationResult(
                self.model_id,"plain_language",plain_language="partial result",
                model_revision="v1",prompt="describe",
            )
        def release(self): self.releases+=1

    settings=_automatic_settings()
    settings.auto_run_wd_on_managed_images=False
    settings.auto_run_joy_on_managed_images=True
    backend=CancelledBackend()
    result=AutomaticAIAnalysisService(
        settings,ai=AIInterrogationService(),description_backend=backend,
    ).analyze_many([image],should_cancel=lambda:backend.cancelled)

    assert result.cancelled and result.processed==0
    assert backend.releases==1
    assert ImageRecord(image).annotation.ai_evidence==[]


def test_automatic_ai_can_confirm_only_multi_model_consensus(tmp_path):
    image=_image(tmp_path/"automatic-consensus.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])

    class ConsensusBackend(FakeTagBackend):
        def __init__(self,model_id,extra):
            super().__init__(); self.model_id=model_id; self.extra=extra
        def analyze(self,image):
            self.calls+=1
            return InterrogationResult(
                self.model_id,"sdxl_tags",[
                    TagPrediction("blue eyes",.91),TagPrediction(self.extra,.88),
                ],model_revision="v1",settings={"threshold":.5},
            )

    settings=_automatic_settings(); settings.auto_merge_ai_tags=True; settings.wd_consensus_minimum=2
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance_body")
    knowledge.save()
    result=AutomaticAIAnalysisService(
        settings,knowledge=knowledge,ai=AIInterrogationService(),tag_backends=[
            ConsensusBackend("test/tagger-a","solo"),
            ConsensusBackend("test/tagger-b","smile"),
        ],batch_size=1,
    ).analyze_many([image])
    record=ImageRecord(image)

    assert result.processed==2 and result.auto_merged==1
    assert record.annotation.all_structured_tags()==["blue eyes"]
    assert {item["tag"] for evidence in record.annotation.ai_evidence for item in evidence.tags}=={
        "blue eyes","solo","smile",
    }
    assert {
        evidence.model_id: {item["tag"] for item in evidence.typed_tags()}
        for evidence in record.annotation.ai_evidence
    }=={
        "test/tagger-a":{"blue eyes","solo"},
        "test/tagger-b":{"blue eyes","smile"},
    }
    assert {
        evidence.model_id: {item["tag"] for item in evidence.typed_observed_tags()}
        for evidence in record.annotation.ai_evidence
    }=={
        "test/tagger-a":{"blue eyes","solo"},
        "test/tagger-b":{"blue eyes","smile"},
    }


def test_ai_consensus_keeps_below_threshold_union_per_model_after_restart(tmp_path):
    image=_image(tmp_path/"below-threshold-union.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in ("blue eyes","solo","smile"):
        knowledge.add_known_tag(value,category="appearance")

    class UnionBackend(FakeTagBackend):
        def __init__(self,model_id,extra):
            super().__init__(); self.model_id=model_id; self.extra=extra
        def analyze(self,image):
            self.calls+=1
            return InterrogationResult(
                self.model_id,"sdxl_tags",[
                    TagPrediction("blue eyes",.91),TagPrediction(self.extra,.88),
                ],model_revision="v1",settings={"threshold":.5},
            )

    result=AIInterrogationService().analyze_taggers(
        [image],[
            UnionBackend("test/tagger-a","solo"),
            UnionBackend("test/tagger-b","smile"),
        ],knowledge,force=True,auto_merge=True,minimum_agreement=3,
    )
    restarted=ImageRecord(image)

    assert result.auto_merged==0 and result.review_paths==[image]
    assert restarted.annotation.all_structured_tags()==[]
    assert {
        evidence.model_id: [item["tag"] for item in evidence.typed_tags()]
        for evidence in restarted.annotation.ai_evidence
    }=={
        "test/tagger-a":["blue eyes","solo"],
        "test/tagger-b":["blue eyes","smile"],
    }
    assert {
        evidence.model_id: [item["tag"] for item in evidence.typed_observed_tags()]
        for evidence in restarted.annotation.ai_evidence
    }=={
        "test/tagger-a":["blue eyes","solo"],
        "test/tagger-b":["blue eyes","smile"],
    }


def test_automatic_ai_never_treats_one_model_as_consensus(tmp_path):
    image=_image(tmp_path/"automatic-one-model.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    settings=_automatic_settings(); settings.auto_merge_ai_tags=True; settings.wd_consensus_minimum=1

    result=AutomaticAIAnalysisService(
        settings,ai=AIInterrogationService(),tag_backends=[FakeTagBackend()],
    ).analyze_many([image])

    assert result.processed==1 and result.auto_merged==0
    assert ImageRecord(image).annotation.all_structured_tags()==[]


def test_automatic_ai_combines_one_model_with_imported_source_evidence(tmp_path):
    image=_image(tmp_path/"automatic-one-model-imported.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name)
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"blue eyes","sources":["TXT caption","Image metadata"],
    }]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    settings=_automatic_settings()
    settings.auto_merge_ai_tags=True
    settings.wd_consensus_minimum=1

    result=AutomaticAIAnalysisService(
        settings,knowledge=knowledge,ai=AIInterrogationService(),
        tag_backends=[FakeTagBackend()],
    ).analyze_many([image])

    assert result.processed==1 and result.auto_merged==1
    assert ImageRecord(image).annotation.all_structured_tags()==["blue eyes"]


def test_ai_evidence_keeps_maximal_findings_and_marks_conflicts_for_review(tmp_path):
    image=_image(tmp_path/"ai-rules.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["red hair"])
    record.modified=True; record.save_sidecar(force=True)
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],"ignore_rules":[],
        "merge_rules":[{
            "remove":["coat","red coat"],"replace":"outerwear",
            "confidence":1.0,"requires_review":False,
        }],
    },conflicts=ConflictRuleEngine([
        ConflictRule("hair_color",["red hair","blue hair"],label="Hair color conflict"),
    ]))
    analysis=InterrogationResult(
        "test/tagger","sdxl_tags",[
            TagPrediction("coat",.95),TagPrediction("red coat",.90),TagPrediction("blue hair",.88),
        ],model_revision="v1",settings={"threshold":.5},
    )

    AIInterrogationService().save_evidence(
        ImageRecord(image),analysis,automation_engine=engine,run_mode="automatic",
    )
    updated=ImageRecord(image)
    evidence=updated.annotation.ai_evidence[-1]
    predictions={item["tag"]:item for item in evidence.tags}

    assert set(updated.annotation.all_structured_tags())=={"red hair"}
    assert set(predictions)=={"coat","red coat","blue hair"}
    assert predictions["blue hair"]["review_required"] is True
    assert "Hair color conflict" in predictions["blue hair"]["conflicts"][0]


def test_ai_consensus_counts_imported_txt_and_metadata_as_one_source(tmp_path):
    image=_image(tmp_path/"imported-consensus.png")
    caption=image.with_suffix(".txt")
    caption.write_text("blue eyes",encoding="utf-8")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name)
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"blue eyes","sources":["TXT caption","Image metadata"],
    }]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")

    class SourceBackend(FakeTagBackend):
        def __init__(self,model_id,tags):
            super().__init__(); self.model_id=model_id; self.tags=tags
        def analyze(self,image):
            self.calls+=1
            return InterrogationResult(
                self.model_id,"sdxl_tags",
                [TagPrediction(value,.91) for value in self.tags],
                model_revision="v1",settings={"threshold":.5},
            )

    service=AIInterrogationService()
    first=service.analyze_taggers(
        [image],[
            SourceBackend("test/tagger-a",["blue eyes"]),
            SourceBackend("test/tagger-b",["smile"]),
        ],knowledge,force=True,auto_merge=True,minimum_agreement=3,
    )
    assert first.auto_merged==0
    assert ImageRecord(image).annotation.all_structured_tags()==[]

    second=service.analyze_taggers(
        [image],[
            SourceBackend("test/tagger-a",["blue eyes"]),
            SourceBackend("test/tagger-b",["blue eyes"]),
        ],knowledge,force=True,auto_merge=True,minimum_agreement=3,
    )
    updated=ImageRecord(image)
    assert second.auto_merged==1
    assert updated.annotation.all_structured_tags()==["blue eyes"]
    assert caption.read_text(encoding="utf-8")=="blue eyes"


def test_ai_consensus_allows_one_model_plus_one_imported_source_family(tmp_path):
    image=_image(tmp_path/"one-model-imported-consensus.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name)
    record.annotation.source["candidate_findings"]=[{
        "kind":"tag","value":"blue eyes",
        "sources":["TXT caption","Image metadata"],
    }]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")

    result=AIInterrogationService().analyze_taggers(
        [image],[FakeTagBackend()],knowledge,
        force=True,auto_merge=True,minimum_agreement=1,
    )

    assert result.auto_merged==1
    assert ImageRecord(image).annotation.all_structured_tags()==["blue eyes"]


def test_ai_consensus_keeps_unknown_agreement_as_findings(tmp_path):
    image=_image(tmp_path/"unknown-consensus.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    knowledge=TagDatabase(tmp_path/"tags.json")

    class UnknownBackend(FakeTagBackend):
        def __init__(self,model_id):
            super().__init__(); self.model_id=model_id; self.tag="unknown model tag"

    result=AIInterrogationService().analyze_taggers(
        [image],[UnknownBackend("test/tagger-a"),UnknownBackend("test/tagger-b")],
        knowledge,auto_merge=True,minimum_agreement=2,
    )
    record=ImageRecord(image)

    assert result.auto_merged==0 and result.conflicts_held==0
    assert record.annotation.all_structured_tags()==[]
    assert image in result.review_paths
    assert {
        evidence.model_id: [item["tag"] for item in evidence.tags]
        for evidence in record.annotation.ai_evidence
    }=={
        "test/tagger-a":["unknown model tag"],
        "test/tagger-b":["unknown model tag"],
    }


def test_ai_consensus_counts_each_model_identity_once(tmp_path):
    image=_image(tmp_path/"duplicate-model-consensus.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")

    class DuplicateModelBackend(FakeTagBackend):
        model_id="test/same-tagger"

    result=AIInterrogationService().analyze_taggers(
        [image],[DuplicateModelBackend(),DuplicateModelBackend()],
        knowledge,auto_merge=True,minimum_agreement=2,
    )
    record=ImageRecord(image)

    assert result.processed==1 and result.skipped_existing==1 and result.auto_merged==0
    assert record.annotation.all_structured_tags()==[]
    assert image in result.review_paths


def test_ai_consensus_uses_current_and_cached_model_observations(tmp_path):
    image=_image(tmp_path/"cached-consensus.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")

    class IdentifiedBackend(FakeTagBackend):
        def __init__(self,model_id):
            super().__init__(); self.model_id=model_id

    service=AIInterrogationService()
    cached=IdentifiedBackend("test/tagger-a")
    service.analyze_batch([image],cached,knowledge)
    current=IdentifiedBackend("test/tagger-b")
    result=service.analyze_taggers(
        [image],[cached,current],knowledge,auto_merge=True,minimum_agreement=2,
    )

    assert cached.calls==1 and current.calls==1
    assert result.skipped_existing==1 and result.processed==1 and result.auto_merged==1
    assert ImageRecord(image).annotation.all_structured_tags()==["blue eyes"]


def test_ai_consensus_does_not_reconfirm_an_existing_fact(tmp_path):
    image=_image(tmp_path/"confirmed-consensus.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["blue eyes"])
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")

    class IdentifiedBackend(FakeTagBackend):
        def __init__(self,model_id):
            super().__init__(); self.model_id=model_id

    result=AIInterrogationService().analyze_taggers(
        [image],[IdentifiedBackend("test/tagger-a"),IdentifiedBackend("test/tagger-b")],
        knowledge,force=True,auto_merge=True,minimum_agreement=2,
    )

    assert result.auto_merged==0
    assert result.review_paths==[]
    assert ImageRecord(image).annotation.all_structured_tags()==["blue eyes"]


def test_ai_consensus_holds_a_known_diagnostic_conflict_for_review(tmp_path):
    image=_image(tmp_path/"conflicting-consensus.png")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation=ImageAnnotation(image.name,sdxl_tags=["solo"])
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("2girls",category="subject count")

    class ConflictBackend(FakeTagBackend):
        def __init__(self,model_id):
            super().__init__(); self.model_id=model_id; self.tag="2girls"

    result=AIInterrogationService().analyze_taggers(
        [image],[ConflictBackend("test/tagger-a"),ConflictBackend("test/tagger-b")],
        knowledge,force=True,auto_merge=True,minimum_agreement=2,
    )
    updated=ImageRecord(image)

    assert result.auto_merged==0 and result.conflicts_held==1
    assert updated.annotation.all_structured_tags()==["solo"]
    assert image in result.review_paths


def test_automatic_ai_reruns_after_image_or_model_settings_change(tmp_path):
    image=_image(tmp_path/"ai-identity.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    backend=FakeTagBackend(); automatic=AutomaticAIAnalysisService(
        _automatic_settings(),ai=AIInterrogationService(),tag_backends=[backend],
    )

    automatic.analyze_many([image])
    image.write_bytes(b"changed image")
    changed_image=automatic.analyze_many([image])
    backend.evidence_identity=lambda:{
        "model_id":backend.model_id,"model_revision":"v1","kind":"sdxl_tags",
        "prompt":"","settings":{"threshold":.75},
    }
    original_analyze=backend.analyze
    def changed_analysis(path):
        value=original_analyze(path); value.settings={"threshold":.75}; return value
    backend.analyze=changed_analysis
    changed_settings=automatic.analyze_many([image])
    runs=ImageRecord(image).annotation.source["ai_analysis_runs"]

    assert changed_image.processed==1 and changed_settings.processed==1
    assert backend.calls==3 and len(runs)==2


def test_ai_result_does_not_overwrite_a_concurrently_changed_sidecar(tmp_path):
    image=_image(tmp_path/"ai-race.png")
    ImageAuthorityInitializationService(FakeMetadata()).initialize_many([image])
    external={"schema_version":SCHEMA_VERSION,"image":image.name,"sdxl_tags":["external"]}

    class RacingBackend(FakeTagBackend):
        def analyze(self,path):
            path.with_suffix(".tags.json").write_text(json.dumps(external),encoding="utf-8")
            return super().analyze(path)

    result=AIInterrogationService().analyze_batch([image],RacingBackend())

    assert result.processed==0 and result.errors
    assert json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))==external


def test_ai_result_does_not_overwrite_a_concurrently_created_sidecar(tmp_path):
    image=_image(tmp_path/"ai-create-race.png")
    external={"schema_version":SCHEMA_VERSION,"image":image.name,"sdxl_tags":["external"]}

    class RacingBackend(FakeTagBackend):
        def analyze(self,path):
            path.with_suffix(".tags.json").write_text(json.dumps(external),encoding="utf-8")
            return super().analyze(path)

    result=AIInterrogationService().analyze_batch([image],RacingBackend())

    assert result.processed==0 and result.errors
    assert json.loads(image.with_suffix(".tags.json").read_text(encoding="utf-8"))==external

@pytest.mark.parametrize("referenced_change", [False, True])
def test_startup_reuses_own_derived_proof_across_repeated_restarts(monkeypatch,tmp_path,referenced_change):
    from core.dataset_manager import DatasetManager
    from qt_app.workers import DatasetRefreshWorker

    library=tmp_path/"library"; library.mkdir()
    images=[_image(library/f"saved_{i}.png",bytes([i])) for i in range(3)]
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    used=knowledge.add_known_tag("blue eyes",category="appearance")
    for number,image in enumerate(images):
        record=ImageRecord(image,auto_load=False); record.loaded=True
        record.annotation=ImageAnnotation(image.name,sdxl_tags=[used.display] if number==0 else [])
        record.sidecar_path.write_text(json.dumps(record.annotation.to_dict()),encoding="utf-8")
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",FakeMetadata)
    monkeypatch.setattr("core.automation_repository.active_automation_engine",
        lambda current:AutomationEngine({},current,ConflictRuleEngine()))
    settings=SimpleNamespace(auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,auto_run_joy_on_managed_images=False)
    first=DatasetRefreshWorker(DatasetManager(),library,True,settings=settings,knowledge=knowledge)
    first.run()
    assert first.dataset.index is not None
    original_bytes={image:image.with_suffix(".tags.json").read_bytes() for image in images}
    knowledge.add_known_tag("unrelated prop",category="appearance")
    if referenced_change:
        used.display="renamed eyes"; knowledge._rebuild_lookup()
    original_read=Path.read_bytes
    def guarded_read(path):
        if path.suffixes[-2:]==[".tags",".json"]:
            raise AssertionError("restart reopened image authority")
        return original_read(path)
    with monkeypatch.context() as blocked:
        blocked.setattr(Path,"read_bytes",guarded_read)
        blocked.setattr(ImageRecord,"load",lambda *_args:pytest.fail("restart loaded image authority"))
        for _restart in range(2):
            results=[]; completed=[]; failed=[]
            worker=DatasetRefreshWorker(DatasetManager(),library,True,restore_cached=True,
                settings=settings,knowledge=knowledge)
            worker.authority_initialization_complete.connect(results.append)
            worker.complete.connect(completed.append)
            worker.failed.connect(failed.append)
            worker.run()
            assert completed and results and not failed
            assert results[0].reused==len(images)
            assert set(results[0].deferred_rule_refresh_paths)==({images[0]} if referenced_change else set())
    assert {image:image.with_suffix(".tags.json").read_bytes() for image in images}==original_bytes

@pytest.mark.parametrize("expanded_defaults", [False, True])
def test_completed_review_refresh_survives_fresh_startup_and_library_event(monkeypatch,tmp_path,expanded_defaults):
    from core.background_jobs import BackgroundJobManager
    from core.dataset_manager import DatasetManager
    from core.derived_refresh import DerivedRefreshCoordinator
    from core.events import EventBus
    from core.image_questions import ImageQuestionService
    from core.review_queue import ReviewTaskDatabase
    from core.character_database import CharacterDatabase
    from qt_app.workers import DatasetRefreshWorker
    from dataclasses import asdict
    from core import conflict_policy, workflow_semantic_proof
    library=tmp_path/"library";library.mkdir()
    images=[_image(library/f"image_{i}.png",bytes([i])) for i in range(3)]
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    knowledge.add_known_tag("blue eyes",category="appearance");knowledge.save()
    monkeypatch.setattr("core.image_authority_initialization.MetadataSyncService",FakeMetadata)
    # Use the real shipped rule loader, including its typed conflict policies.
    # The first session can model the expanded default fields shipped before
    # the compatibility correction, without changing any evaluation behavior.
    expanded = [expanded_defaults]
    serializer = conflict_policy.conflict_rule_cache_payload
    def cache_payload(rule, *, structured=False, **options):
        if expanded[0]:
            return asdict(rule) if structured else dict(vars(rule))
        return serializer(rule, structured=structured, **options)
    monkeypatch.setattr(conflict_policy, "conflict_rule_cache_payload", cache_payload)
    monkeypatch.setattr(workflow_semantic_proof, "conflict_rule_cache_payload", cache_payload)
    settings=SimpleNamespace(auto_import_source_evidence=False,
        auto_run_wd_on_managed_images=False,auto_run_joy_on_managed_images=False)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    characters=CharacterDatabase(tmp_path/"characters")
    for restart in range(3):
        expanded[0] = expanded_defaults and restart == 0
        current=TagDatabase(knowledge.path)
        manager=DatasetManager(knowledge=current);results=[]
        worker=DatasetRefreshWorker(manager,library,True,restore_cached=bool(restart),
            settings=settings,knowledge=current)
        worker.authority_initialization_complete.connect(results.append)
        worker.run()
        assert results and not results[0].deferred_rule_refresh_paths
        events=EventBus();jobs=BackgroundJobManager(limits={"io":1});observed=[]
        events.subscribe("derived_refresh_changed",lambda **payload:observed.append(payload))
        coordinator=DerivedRefreshCoordinator(events,jobs,manager,settings=settings,reviews=reviews,
            review_service_factory=lambda mgr,tags,libid:ImageQuestionService(mgr.root,
                knowledge=tags,characters=characters,cache_path=tmp_path/"questions.json",
                library_id=libid,inspect_metadata=False,external_evidence=False))
        try:
            events.publish("library_data_changed",images=tuple(map(str,manager.changed_images)))
            if restart==0:
                deadline=time.monotonic()+8
                while not any(item["state"]=="complete" for item in observed) and time.monotonic()<deadline:
                    time.sleep(.01)
                assert any(item["state"]=="complete" and item["review_failed"]==0 for item in observed),observed
            else:
                assert not observed and not jobs.active()
            assert manager.index.managed_dependency_refresh_images(images)==set()
        finally:
            coordinator.stop();jobs.shutdown(wait=True)


def test_real_rule_contract_is_stable_across_processes(tmp_path):
    import os
    import sys
    knowledge = TagDatabase(tmp_path / "synthetic-knowledge.json")
    knowledge.add_known_tag("blue eyes", category="appearance")
    knowledge.save()
    script = """
import json, sys
from pathlib import Path
from core.tag_database import TagDatabase
from core.image_authority_initialization import ImageAuthorityInitializationService
service = ImageAuthorityInitializationService(knowledge=TagDatabase(Path(sys.argv[1])))
proof = service.derived_semantic_proof()
print(json.dumps([service.current_rules_fingerprint(), service.current_job_fingerprint(), proof.hard, proof.scoped_hard]))
"""
    results = []
    for seed in ("1", "27", "913"):
        result = subprocess.run([sys.executable, "-c", script, str(knowledge.path)],
            env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, check=True)
        results.append(json.loads(result.stdout))
    assert results[0] == results[1] == results[2]
