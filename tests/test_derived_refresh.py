from __future__ import annotations

import json
import time
import sqlite3
import pytest
from pathlib import Path
from threading import Event,RLock,Thread
from types import SimpleNamespace

from core.automation_rules import AutomationEngine
from core.app_state import AppState
from core.background_jobs import BackgroundJobManager
from core.character_database import CharacterDatabase
from core.dataset_index import CachedImageRecord,DatasetIndex
from core.dataset_manager import DatasetManager
from core.derived_refresh import DerivedRefreshCoordinator
from core.events import EventBus
from core.image_authority_initialization import ImageAuthorityInitializationService
from core.image_questions import ImageQuestionService
from core.image_record import ImageRecord
from core.knowledge_relationships import (
    ENTAILMENT,KnowledgeRelationship,RelationshipEndpoint,
)
from core.library_storage import LibraryFileAvailability,LibraryFileState
from core.federated_dataset import FederatedDatasetManager
from core.library_profiles import (
    LibraryProfile,LibraryProfileRegistry,LibraryRole,
)
from core.tag_database import TagDatabase
from core.review_queue import ReviewTaskDatabase
from core.related_tag_suggestions import RelatedTagSuggestionService


def _save_record(image:Path,tags,descriptions):
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation.sdxl_tags=list(tags)
    record.annotation.plain_language=list(descriptions)
    record.modified=True; record.save_sidecar(force=True)
    return ImageRecord(image)


def _fixture(tmp_path:Path,count:int=1):
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    for name in ("blue eyes","green eyes","portrait"):
        knowledge.add_known_tag(name,category="appearance")
    knowledge.save()
    images=[]
    manager=DatasetManager(
        root=tmp_path,index=DatasetIndex(tmp_path,tmp_path/"cache"),
        knowledge=knowledge,
    )
    for index in range(count):
        image=tmp_path/f"image-{index}.png"; image.write_bytes(b"synthetic-image")
        record=_save_record(image,["blue eyes"],["A blue portrait."])
        images.append(image); manager.images.append(image)
        manager.cache_managed_record(image,record)
    manager.summary.images=len(images)
    return images,manager,knowledge


def _dependency_cache_service(tmp_path,knowledge,*,cache_name="questions.json"):
    return ImageQuestionService(
        tmp_path,inspect_metadata=False,knowledge=knowledge,
        cache_path=tmp_path/cache_name,external_evidence=False,
        characters=CharacterDatabase(tmp_path/"characters"),
        related_service=SimpleNamespace(
            suggest=lambda *_args,**_kwargs:(),
            dependency_tag_ids=lambda *_args,**_kwargs:(),
        ),
    )


def test_review_dependency_cache_reopens_without_record_parse_or_queue_write(tmp_path,monkeypatch):
    images,_manager,knowledge=_fixture(tmp_path,3)
    service=_dependency_cache_service(tmp_path,knowledge)
    tasks=ReviewTaskDatabase(tmp_path/"reviews.json")
    first=service.queue_for_images(images,tasks)
    cache_before=service.cache_path.read_bytes()
    reopened=_dependency_cache_service(tmp_path,knowledge)
    def unexpected(*_args,**_kwargs):
        raise AssertionError("warm review recomputed or rewrote current evidence")
    monkeypatch.setattr(reopened,"dependency_details",unexpected)
    monkeypatch.setattr(reopened,"questions_for",unexpected)
    monkeypatch.setattr(tasks,"save",unexpected)
    result=reopened.queue_for_images(images,tasks)
    assert result["errors"]==0
    assert result["cached"]==3
    assert result["dependencies"]==first["dependencies"]
    assert service.cache_path.read_bytes()==cache_before


@pytest.mark.parametrize("change",["sidecar","rules","knowledge","corrupt","missing","old_version"])
def test_review_dependency_cache_rebuild_matches_fresh_oracle(tmp_path,monkeypatch,change):
    images,_manager,knowledge=_fixture(tmp_path)
    image=images[0]
    service=_dependency_cache_service(tmp_path,knowledge)
    tasks=ReviewTaskDatabase(tmp_path/"reviews.json")
    derived={image:{"rules_fingerprint":"rules-v1"}}
    service.queue_for_images(images,tasks,derived_results=derived)
    if change=="sidecar":
        _save_record(image,["green eyes"],["A green portrait."])
    elif change=="rules":
        derived[image]["rules_fingerprint"]="rules-v2"
    elif change=="knowledge":
        knowledge.add_known_tag("new fact",category="appearance")
        knowledge.save()
    else:
        payload=json.loads(service.cache_path.read_text(encoding="utf-8"))
        entry=next(iter(payload["images"].values()))
        if change=="corrupt":
            entry["dependencies"]["tag_ids"]=["wrong-id"]
        elif change=="missing":
            entry.pop("dependencies")
        else:
            payload["version"]=4
        service.cache_path.write_text(json.dumps(payload),encoding="utf-8")
    reopened=_dependency_cache_service(tmp_path,knowledge)
    calls=[]; original=reopened.dependency_details
    def counted(*args,**kwargs):
        calls.append(args[0]); return original(*args,**kwargs)
    monkeypatch.setattr(reopened,"dependency_details",counted)
    result=reopened.queue_for_images(images,tasks,derived_results=derived)
    oracle=_dependency_cache_service(tmp_path,knowledge,cache_name="fresh-questions.json")
    expected=oracle.queue_for_images(images,ReviewTaskDatabase(tmp_path/"fresh-reviews.json"),derived_results=derived)
    assert result["errors"]==0 and calls==images
    assert result["dependencies"]==expected["dependencies"]


def test_review_dependency_cache_refuses_mid_read_authority_change(tmp_path,monkeypatch):
    images,_manager,knowledge=_fixture(tmp_path)
    service=_dependency_cache_service(tmp_path,knowledge)
    original=service.dependency_details
    def changed(image,questions):
        result=original(image,questions)
        _save_record(image,["green eyes"],["Changed during review"])
        return result
    monkeypatch.setattr(service,"dependency_details",changed)
    result=service.queue_for_images(images,ReviewTaskDatabase(tmp_path/"reviews.json"))
    assert result["errors"]==1
    assert not result["dependencies"]
    assert not service.cache_path.exists()


def test_review_dependency_cache_repairs_deleted_queue_without_reopening_outcomes(tmp_path,monkeypatch):
    from core.image_questions import ImageQuestion
    images,_manager,knowledge=_fixture(tmp_path)
    service=_dependency_cache_service(tmp_path,knowledge)
    tasks=ReviewTaskDatabase(tmp_path/"reviews.json")
    monkeypatch.setattr(service,"questions_for",lambda *_args,**_kwargs:[
        ImageQuestion("one","One","Check one","inspect"),
        ImageQuestion("two","Two","Check two","inspect"),
    ])
    service.queue_for_images(images,tasks)
    one,two=list(tasks.tasks.values())
    tasks.save_status(one.id,"resolved")
    tasks.save_status(two.id,"ignored")
    reopened=_dependency_cache_service(tmp_path,knowledge)
    assert reopened.queue_for_images(images,tasks)["cached"]==1
    saved=ReviewTaskDatabase(tasks.path)
    assert saved.tasks[one.id].status=="resolved"
    assert saved.tasks[two.id].status=="ignored"
    tasks.path.unlink()
    result=reopened.queue_for_images(images,tasks)
    assert result["created"]==2 and result["errors"]==0


def test_review_identity_resolution_is_once_per_unregistered_image(tmp_path,monkeypatch):
    service=_dependency_cache_service(tmp_path,TagDatabase(tmp_path/"knowledge.json"))
    image=tmp_path/"image.png"
    original=Path.resolve; calls=[]
    def counted(path,*args,**kwargs):
        calls.append(path); return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,"resolve",counted)
    assert service.image_identity_key(image)==str(original(image))
    assert calls==[image]


def test_replace_cached_batch_rebuilds_touched_details_once(monkeypatch,tmp_path):
    manager=DatasetManager()
    first=CachedImageRecord(
        str(tmp_path/"first.png"),False,True,["blue eyes"],"",
        {"blue eyes":["Imported tag"]},[],
    )
    second=CachedImageRecord(
        str(tmp_path/"second.png"),False,True,["green eyes"],"",
        {"green eyes":["Confirmed Image Knowledge"]},[],
    )
    for record in (first,second):
        manager._apply_cached(record,reused=False)
        path=Path(record.path)
        manager.validated_records[path]=record
        manager.indexed_images.add(path)
    rebuilt=[]; original=manager._rebuild_cached_tag_details
    monkeypatch.setattr(
        manager,"_rebuild_cached_tag_details",
        lambda keys:(rebuilt.append(set(keys)),original(keys))[1],
    )
    first_after=CachedImageRecord(
        first.path,False,True,["green eyes"],"",
        {"green eyes":["Imported tag"]},[],
    )
    second_after=CachedImageRecord(
        second.path,False,True,["portrait"],"",
        {"portrait":["Confirmed Image Knowledge"]},[],
    )

    manager.replace_cached_batch(((first_after,first),(second_after,second)))

    assert rebuilt==[{"blue eyes","green eyes","portrait"}]
    assert manager.tag_counts=={"green eyes":1,"portrait":1}
    assert manager.tag_sources=={
        "green eyes":{"Imported tag"},
        "portrait":{"Confirmed Image Knowledge"},
    }
    assert manager.tag_examples=={
        "green eyes":first.path,"portrait":second.path,
    }


def test_replace_cached_batch_ten_thousand_rows_has_one_detail_scan(monkeypatch):
    manager=DatasetManager(); previous=[]; replacements=[]
    for index in range(10_000):
        path=f"synthetic-{index:05d}.png"
        before=CachedImageRecord(
            path,False,True,["old tag"],"",{"old tag":["Imported tag"]},[],
        )
        after=CachedImageRecord(
            path,False,True,["new tag"],"",{"new tag":["Imported tag"]},[],
        )
        previous.append(before); replacements.append((after,before))
        manager._apply_cached(before,reused=False)
        image=Path(path); manager.validated_records[image]=before
        manager.indexed_images.add(image)
    rebuilds=[]; original=manager._rebuild_cached_tag_details
    monkeypatch.setattr(
        manager,"_rebuild_cached_tag_details",
        lambda keys:(rebuilds.append(set(keys)),original(keys))[1],
    )

    manager.replace_cached_batch(replacements)

    assert rebuilds==[{"old tag","new tag"}]
    assert manager.tag_counts=={"new tag":10_000}
    assert manager.summary.indexed==10_000


def test_cache_managed_record_uses_one_exact_cache_lookup(monkeypatch,tmp_path):
    images,manager,_knowledge=_fixture(tmp_path)
    image=images[0]
    manager.validated_records.clear()
    monkeypatch.setattr(
        manager.index,"records_by_path",
        lambda:(_ for _ in ()).throw(
            AssertionError("single-row update materialized the full cache")
        ),
    )
    record=_save_record(image,["green eyes"],["A green portrait."])

    manager.cache_managed_record(image,record)

    assert manager.validated_records[image].tags==["green eyes"]


def _initializer(knowledge,gather_source_evidence):
    engine=AutomationEngine({
        "variables":{},"wildcard_rules":[],"combine_rules":[],
        "ignore_rules":[],"merge_rules":[],
    })
    return ImageAuthorityInitializationService(
        knowledge=knowledge,automation_engine=engine,
        gather_source_evidence=gather_source_evidence,
    )


def _coordinator(manager,*,reviews=None,review_service_factory=None):
    events=EventBus(); jobs=BackgroundJobManager(limits={"io":1})
    observed=[]
    events.subscribe(
        "derived_refresh_changed",lambda **payload:observed.append(payload),
    )
    coordinator=DerivedRefreshCoordinator(
        events,jobs,manager,
        settings=SimpleNamespace(auto_import_source_evidence=True),
        initializer_factory=_initializer,
        reviews=reviews,review_service_factory=review_service_factory,
    )
    return events,jobs,observed,coordinator


def _federated_fixture(tmp_path:Path,*,counts=(1,1)):
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    for name in ("blue eyes","green eyes"):
        knowledge.add_known_tag(name,category="appearance")
    knowledge.save()
    roots=(tmp_path/"personal",tmp_path/"shared")
    profiles=(
        LibraryProfile.create("Personal",roots[0],LibraryRole.LOCAL_ONLY),
        LibraryProfile.create("Shared",roots[1],LibraryRole.NETWORK_SHARED),
    )
    for root in roots:
        root.mkdir()
    dataset=FederatedDatasetManager(
        LibraryProfileRegistry(profiles),knowledge=knowledge,
    )
    by_library={}
    for profile,count in zip(profiles,counts):
        records=[]
        for index in range(count):
            image=Path(profile.root)/f"image-{index}.png"
            image.write_bytes(b"synthetic")
            records.append((
                image,_save_record(image,["blue eyes"],["A portrait."]),
            ))
        manager=dataset.manager(profile.stable_id)
        manager.inventory(profile.root)
        manager.index=DatasetIndex(
            Path(profile.root),tmp_path/"cache"/profile.stable_id,
        )
        for image,record in records:
            manager.cache_managed_record(image,record)
        dataset.set_library_availability(profile.stable_id,"current")
        by_library[profile.stable_id]=tuple(image for image,_record in records)
    return dataset,profiles,by_library,knowledge


def _review_factory(cache_path):
    def create(manager,knowledge,library_id):
        return ImageQuestionService(
            manager.root,inspect_metadata=False,knowledge=knowledge,
            cache_path=cache_path,library_id=library_id,
            external_evidence=False,
            related_service=SimpleNamespace(
                suggest=lambda *_args,**_kwargs:(),
            ),
        )
    return create


def _wait_for(observed,predicate,timeout=4.0,*,start=0):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        matches=[item for item in observed[start:] if predicate(item)]
        if matches:
            return matches[-1]
        time.sleep(0.01)
    raise AssertionError(f"Timed out waiting for derived refresh: {observed!r}")


def _run(coordinator,observed,images=None,cause="test change"):
    start=len(observed)
    job=coordinator.request(images,cause=cause)
    assert job is not None
    return _wait_for(
        observed,lambda item:item["state"] in {
            "complete","cancelled","failed",
        },start=start,
    )


def _cached_rows(index,image):
    path=str(Path(image))
    with sqlite3.connect(index.path) as db:
        return {
            table:tuple(db.execute(
                f"SELECT * FROM {table} WHERE path=? ORDER BY rowid",(path,),
            ))
            for table in (
                "images","managed_scan_checkpoints","managed_rule_results",
                "managed_dependencies",
            )
        }


def test_event_storm_coalesces_and_never_writes_portable_authority(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    events,jobs,observed,coordinator=_coordinator(manager)
    before={
        image:image.read_bytes(),
        image.with_suffix(".tags.json"):image.with_suffix(".tags.json").read_bytes(),
    }

    for _index in range(100):
        events.publish("image_data_changed",image=str(image))
    completed=_wait_for(observed,lambda item:item["state"]=="complete")

    assert sum(item["state"]=="queued" for item in observed)==1
    assert completed["refreshed"]==1
    assert completed["scope"]=="images"
    assert image.read_bytes()==before[image]
    assert image.with_suffix(".tags.json").read_bytes()==before[
        image.with_suffix(".tags.json")
    ]
    assert not image.with_suffix(".txt").exists()
    assert not image.with_suffix(".xmp").exists()
    coordinator.stop(); jobs.shutdown(wait=True)


def test_library_event_refreshes_exact_changes_and_repairs_dependency_coverage(
    tmp_path,
):
    images,manager,_knowledge=_fixture(tmp_path,count=2)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"question-cache.json"),
    )
    _run(coordinator,observed,images,cause="initial dependency coverage")

    start=len(observed)
    events.publish("library_data_changed",images=(str(images[0]),))
    exact=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )
    assert exact["scope"]=="images"
    assert exact["images"]==(str(images[0]),)

    manager.index.invalidate_managed_dependencies(images[1])
    start=len(observed)
    events.publish("library_data_changed",images=())
    repaired=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )
    assert repaired["scope"]=="images"
    assert repaired["images"]==(str(images[1]),)
    assert manager.index.managed_dependency_images(
        images,tag_ids=(),relationship_ids=(),
    )==set()

    warm_start=len(observed)
    review_checkpoint=(
        reviews.path.exists(),
        reviews.path.read_bytes() if reviews.path.exists() else b"",
    )
    cache_path=tmp_path/"question-cache.json"
    cache_bytes=cache_path.read_bytes()
    events.publish("library_data_changed",images=())
    time.sleep(0.05)
    assert observed[warm_start:]==[]
    assert (
        reviews.path.exists(),
        reviews.path.read_bytes() if reviews.path.exists() else b"",
    )==review_checkpoint
    assert cache_path.read_bytes()==cache_bytes

    coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_move_event_does_not_repair_unrelated_missing_coverage(tmp_path):
    images,manager,_knowledge=_fixture(tmp_path,count=3)
    events,jobs,observed,coordinator=_coordinator(manager)
    try:
        # Every row initially lacks dependency coverage: a normal library
        # check repairs it, but moving one family must keep its exact scope.
        events.publish("library_data_changed",images=(str(images[0]),),exact_changes=True)
        result=_wait_for(observed,lambda item:item["state"]=="complete")
        assert result["scope"]=="images"
        assert result["images"]==(str(images[0]),)
        assert result["total"]==1
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_image_refresh_reads_only_its_requested_cached_rows(monkeypatch,tmp_path):
    images,manager,_knowledge=_fixture(tmp_path,3)
    manager.validated_records.pop(images[1])
    _events,jobs,observed,coordinator=_coordinator(manager)
    requested=[]
    original=manager.index.records_for_paths
    def bounded(paths,db=None):
        paths=tuple(paths); requested.append(paths)
        return original(paths,db)
    monkeypatch.setattr(manager.index,"records_for_paths",bounded)
    monkeypatch.setattr(manager.index,"records_by_path",lambda: (_ for _ in ()).throw(
        AssertionError("An exact refresh must not decode the whole library")
    ))
    try:
        result=_run(coordinator,observed,[images[1]])
        assert result["failed"]==0
        assert requested==[(images[1],)]
        assert result["refreshed"]==1
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_image_event_replaces_typed_row_and_in_memory_aggregates(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    _events,jobs,observed,coordinator=_coordinator(manager)
    _run(coordinator,observed,[image],cause="initial result")
    updated=_save_record(image,["green eyes"],["A green portrait."])
    authority_after_save=image.with_suffix(".tags.json").read_bytes()

    result=_run(coordinator,observed,[image],cause="Image Knowledge changed")
    cached=manager.index.records_by_path()[image]

    assert result["refreshed"]==1 and result["failed"]==0
    assert cached.tags==["green eyes"]
    assert cached.plain_language==["A green portrait."]
    assert manager.tag_counts=={"green eyes":1}
    assert set(manager.tag_sources)=={"green eyes"}
    assert manager.tag_examples["green eyes"]==str(image)
    assert manager.summary.indexed==1
    assert image.with_suffix(".tags.json").read_bytes()==authority_after_save
    assert updated.annotation.sdxl_tags==["green eyes"]
    coordinator.stop(); jobs.shutdown(wait=True)


def test_knowledge_event_rebuilds_all_rows_and_explains_cause(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    events,jobs,observed,coordinator=_coordinator(manager)
    _run(coordinator,observed,images,cause="initial result")
    knowledge.add_known_tag("new reviewed tag",category="appearance")
    knowledge.save()

    start=len(observed); events.publish("knowledge_changed")
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    assert result["scope"]=="all"
    assert result["refreshed"]==2
    assert result["reused"]==0
    assert result["cause"]=="System Knowledge or Automation rules changed"
    coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_relationship_event_targets_only_dependency_image(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    unrelated=_save_record(images[1],["portrait"],["An unrelated portrait."])
    manager.cache_managed_record(images[1],unrelated)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,images,cause="initial dependency result")
    unrelated_before=_cached_rows(manager.index,images[1])
    queue_path=tmp_path/"reviews.json"
    queue_before=queue_path.read_bytes() if queue_path.exists() else b""
    blue_id=knowledge.find("blue eyes").id

    start=len(observed)
    events.publish(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=(blue_id,),relationship_ids=("reviewed-relation",),
    )
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    assert result["scope"]=="images"
    assert result["refreshed"]==0 and result["reused"]==1
    assert result["images"]==(str(images[0]),)
    assert _cached_rows(manager.index,images[1])==unrelated_before
    assert (queue_path.read_bytes() if queue_path.exists() else b"")==queue_before
    coordinator.stop(); jobs.shutdown(wait=True)


def test_tag_policy_event_requires_complete_stable_id_coverage(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    unrelated=_save_record(images[1],["portrait"],["An unrelated portrait."])
    manager.cache_managed_record(images[1],unrelated)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,images,cause="initial dependency result")
    blue_id=knowledge.find("blue eyes").id

    start=len(observed)
    events.publish(
        "tag_membership_changed",tag_ids=(blue_id,),complete=True,
    )
    exact=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )
    assert exact["scope"]=="images"
    assert exact["images"]==(str(images[0]),)

    start=len(observed)
    events.publish(
        "modifier_policy_changed",tag_ids=(blue_id,),complete=True,
    )
    exact_modifier=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )
    assert exact_modifier["scope"]=="images"
    assert exact_modifier["images"]==(str(images[0]),)

    start=len(observed)
    events.publish("modifier_policy_changed",tag_ids=(blue_id,))
    fallback=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )
    assert fallback["scope"]=="all"
    assert set(fallback["images"])==set(map(str,images))
    coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_relationship_addition_creates_question_for_newly_affected_image(
    tmp_path,
):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    unrelated=_save_record(images[1],["portrait"],["An unrelated portrait."])
    manager.cache_managed_record(images[1],unrelated)
    blue_id=knowledge.find("blue eyes").id
    green_id=knowledge.find("green eyes").id
    suggestions=[]

    def create_review_service(manager,knowledge,library_id):
        related=SimpleNamespace(suggest=lambda tags,**_kwargs:(
            tuple(suggestions) if "blue eyes" in tuple(tags) else ()
        ))
        return ImageQuestionService(
            manager.root,inspect_metadata=False,knowledge=knowledge,
            cache_path=tmp_path/"review-cache.json",library_id=library_id,
            external_evidence=False,related_service=related,
        )

    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,review_service_factory=create_review_service,
    )
    _run(coordinator,observed,images,cause="initial dependency result")
    unrelated_before=_cached_rows(manager.index,images[1])
    suggestions.append(SimpleNamespace(
        eligible=True,tag_id=green_id,display="green eyes",
        supporting_tag_id=blue_id,supporting_display="blue eyes",
        path_ids=(blue_id,green_id),path_displays=("blue eyes","green eyes"),
        relationship_ids=("reviewed-relation",),
        canonical_relationship_kinds=("entailment",),
        scope="Image-wide",owner_kind="image",owner_id="",owner_group="",
        source="Reviewed System Knowledge",path_label="blue eyes → green eyes",
    ))
    (tmp_path/"relationships.json").write_text(
        '{"revision":1}\n',encoding="utf-8",
    )

    start=len(observed)
    events.publish(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=(blue_id,green_id),relationship_ids=("reviewed-relation",),
    )
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    reviews.load()
    related=[
        task for task in reviews.pending()
        if task.task_type=="image_question"
        and task.details.get("derived_context",{}).get(
            "related_tag_suggestions"
        )
    ]
    assert result["scope"]=="images" and result["reused"]==1
    assert result["review_created"]==1 and result["images"]==(str(images[0]),)
    assert len(related)==1 and related[0].image_path==str(images[0])
    exact=related[0].details["derived_context"]["related_tag_suggestions"][0]
    assert exact["path_ids"]==[blue_id,green_id]
    assert exact["relationship_ids"]==["reviewed-relation"]
    assert _cached_rows(manager.index,images[1])==unrelated_before

    pending_task=related[0]
    source_prefix=pending_task.source_key.rsplit(":",1)[0]+":"
    history=reviews.add_task(
        task_type="image_question",title="Preserved completed history",
        image_path=images[0],source_key=source_prefix+"historical",
        details={"derivation_mode":"saved_authority"},
    )
    reviews.save(); reviews.save_status(history.id,"completed")
    suggestions.clear()
    (tmp_path/"relationships.json").write_text(
        '{"revision":2}\n',encoding="utf-8",
    )
    start=len(observed)
    events.publish(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=(blue_id,green_id),relationship_ids=("reviewed-relation",),
    )
    retired_result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    reviews.load()
    assert retired_result["review_retired"]==1
    assert reviews.tasks[pending_task.id].status=="ignored"
    assert reviews.tasks[history.id].status=="completed"
    assert _cached_rows(manager.index,images[1])==unrelated_before
    coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_relationship_reaches_reviewed_character_dependency(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    character_tag=knowledge.add_known_tag("Example Hero",category="appearance")
    related_tag=knowledge.add_known_tag("heroic cape",category="appearance")
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters")
    hero=characters.add_character("Example Hero")
    hero.knowledge_tag={"tag_id":character_tag.id,"status":"reviewed"}
    characters.save()

    assigned=ImageRecord(images[0])
    assigned.annotation.add_character(character_id=hero.id)
    assigned.modified=True; assigned.save_sidecar()
    manager.cache_managed_record(images[0],ImageRecord(images[0]))
    unrelated=_save_record(images[1],["portrait"],["An unrelated portrait."])
    manager.cache_managed_record(images[1],unrelated)

    def create_review_service(manager,knowledge,library_id):
        return ImageQuestionService(
            manager.root,inspect_metadata=False,knowledge=knowledge,
            characters=characters,cache_path=tmp_path/"review-cache.json",
            library_id=library_id,external_evidence=False,
            related_service=RelatedTagSuggestionService(
                knowledge,characters=characters,
            ),
        )

    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,review_service_factory=create_review_service,
    )
    _run(coordinator,observed,images,cause="initial character dependencies")
    assert manager.index.managed_dependency_images(
        images,tag_ids=(character_tag.id,),relationship_ids=(),
    )=={images[0]}
    unrelated_before=_cached_rows(manager.index,images[1])

    relationship=KnowledgeRelationship(
        "hero_to_cape",ENTAILMENT,
        (
            RelationshipEndpoint(
                "tag",character_tag.id,character_tag.display,
            ),
            RelationshipEndpoint("tag",related_tag.id,related_tag.display),
        ),
        source="test",layer="user",
    )
    (tmp_path/"relationships.json").write_text(
        json.dumps({
            "schema_version":2,
            "relationships":[relationship.to_dict()],
        })+"\n",encoding="utf-8",
    )

    start=len(observed)
    events.publish(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=(character_tag.id,related_tag.id),
        relationship_ids=(relationship.id,),
    )
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    reviews.load()
    suggestions=[
        suggestion
        for task in reviews.pending()
        if task.image_path==str(images[0])
        for suggestion in task.details.get("derived_context",{}).get(
            "related_tag_suggestions",()
        )
    ]
    cape=next(
        suggestion for suggestion in suggestions
        if suggestion.get("target_tag_id")==related_tag.id
    )
    assert result["scope"]=="images"
    assert result["images"]==(str(images[0]),)
    assert cape["path_ids"]==[character_tag.id,related_tag.id]
    assert cape["relationship_ids"]==[relationship.id]
    assert _cached_rows(manager.index,images[1])==unrelated_before
    coordinator.stop(); jobs.shutdown(wait=True)


def test_character_dependency_requires_complete_alternative_service_contract(
    tmp_path,
):
    (image,),manager,knowledge=_fixture(tmp_path)
    record=ImageRecord(image)
    record.annotation.add_character(role="subject")
    record.modified=True; record.save_sidecar()
    service=ImageQuestionService(
        manager.root,inspect_metadata=False,knowledge=knowledge,
        cache_path=tmp_path/"review-cache.json",external_evidence=False,
        related_service=SimpleNamespace(suggest=lambda *_args,**_kwargs:()),
    )

    details=service.dependency_details(image,())

    assert details["complete"] is False


def test_incomplete_dependency_index_keeps_exact_matches_and_unknown_rows(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=2)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,images,cause="initial dependency result")
    manager.index.invalidate_managed_dependencies(images[1])

    start=len(observed)
    events.publish(
        "knowledge_changed",dependency_kind="relationship",complete=True,
        tag_ids=(knowledge.find("blue eyes").id,),
    )
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    assert result["scope"]=="images"
    assert result["refreshed"]==0 and result["reused"]==2
    coordinator.stop(); jobs.shutdown(wait=True)


def test_failed_question_projection_retires_exact_dependency_coverage(tmp_path):
    (image,),manager,knowledge=_fixture(tmp_path)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,[image],cause="initial dependency result")
    blue_id=knowledge.find("blue eyes").id
    assert manager.index.managed_dependency_images(
        (image,),tag_ids=(blue_id,),
    )=={image}
    _save_record(image,["green eyes"],["A changed portrait."])
    coordinator.review_service_factory=lambda *_args:SimpleNamespace(
        queue_for_images=lambda *_args,**_kwargs:(_ for _ in ()).throw(
            RuntimeError("synthetic question projection failure")
        )
    )

    result=_run(
        coordinator,observed,[image],cause="Image Knowledge changed",
    )

    assert result["refreshed"]==1 and result["review_failed"]==1
    assert manager.index.managed_dependency_images(
        (image,),tag_ids=(blue_id,),
    ) is None
    coordinator.stop(); jobs.shutdown(wait=True)


def test_schema_seven_cache_is_retained_but_exact_coverage_starts_incomplete(
    tmp_path,
):
    (image,),manager,knowledge=_fixture(tmp_path)
    with sqlite3.connect(manager.index.path) as db:
        db.execute(
            "UPDATE metadata SET value='7' WHERE key='schema_version'"
        )
        db.execute("DROP TABLE managed_dependencies")

    reopened=DatasetIndex(tmp_path,tmp_path/"cache")

    assert image in reopened.records_by_path()
    assert reopened.managed_dependency_images(
        (image,),tag_ids=(knowledge.find("blue eyes").id,),
    ) is None


def test_noop_event_reuses_current_checkpoint_without_cache_write(tmp_path,monkeypatch):
    (image,),manager,_knowledge=_fixture(tmp_path)
    _events,jobs,observed,coordinator=_coordinator(manager)
    _run(coordinator,observed,[image],cause="initial result")
    generation=manager.index.evidence_snapshot_token()
    authority=image.with_suffix(".tags.json").read_bytes()
    manager.validated_records.clear()
    monkeypatch.setattr(manager.index,"records_for_paths",lambda *_args: (_ for _ in ()).throw(
        AssertionError("Trusted rows need no previous-record decoding")
    ))

    result=_run(coordinator,observed,[image],cause="duplicate event")

    assert result["refreshed"]==0
    assert result["reused"]==1
    assert manager.index.evidence_snapshot_token()==generation
    assert image.with_suffix(".tags.json").read_bytes()==authority
    coordinator.stop(); jobs.shutdown(wait=True)


def test_read_only_but_readable_image_refreshes_only_local_cache(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    manager.storage_states[image]=LibraryFileAvailability(
        LibraryFileState.READ_ONLY,"Read-only synthetic fixture","",True,False,
    )
    _events,jobs,observed,coordinator=_coordinator(manager)
    authority=image.with_suffix(".tags.json").read_bytes()

    result=_run(coordinator,observed,[image],cause="read-only image changed")

    assert result["refreshed"]==1 and result["skipped"]==0
    assert image.with_suffix(".tags.json").read_bytes()==authority
    coordinator.stop(); jobs.shutdown(wait=True)


def test_rule_refresh_uses_only_guarded_before_and_after_sidecar_reads(
    monkeypatch,tmp_path,
):
    (image,),manager,_knowledge=_fixture(tmp_path)
    _events,jobs,observed,coordinator=_coordinator(manager)
    sidecar=image.with_suffix(".tags.json")
    original_read=Path.read_bytes
    reads=[]

    def counted_read(path):
        if path==sidecar:
            reads.append(path)
        return original_read(path)

    monkeypatch.setattr(Path,"read_bytes",counted_read)
    result=_run(coordinator,observed,[image],cause="rule identity changed")

    assert result["state"]=="complete" and result["refreshed"]==1
    assert reads==[sidecar,sidecar]
    coordinator.stop(); jobs.shutdown(wait=True)


def test_rule_refresh_rolls_back_when_sidecar_bytes_change_during_work(
    monkeypatch,tmp_path,
):
    (image,),manager,_knowledge=_fixture(tmp_path)
    _events,jobs,observed,coordinator=_coordinator(manager)
    sidecar=image.with_suffix(".tags.json")
    original_read=Path.read_bytes
    cached_before=_cached_rows(manager.index,image)
    reads=0

    def racing_read(path):
        nonlocal reads
        content=original_read(path)
        if path!=sidecar:
            return content
        reads+=1
        if reads==2:
            return content[:-1]+bytes([content[-1]^1])
        return content

    monkeypatch.setattr(Path,"read_bytes",racing_read)
    result=_run(coordinator,observed,[image],cause="concurrent sidecar edit")

    assert result["state"]=="complete"
    assert result["refreshed"]==0 and result["failed"]==1
    assert reads==2
    assert _cached_rows(manager.index,image)==cached_before
    assert "changed during its derived refresh" in result["message"]
    coordinator.stop(); jobs.shutdown(wait=True)


def test_unavailable_image_is_held_without_opening_or_writing_it(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    manager.storage_states[image]=LibraryFileAvailability(
        LibraryFileState.UNAVAILABLE,"Unavailable synthetic fixture","",False,False,
    )
    _events,jobs,observed,coordinator=_coordinator(manager)
    authority=image.with_suffix(".tags.json").read_bytes()

    result=_run(coordinator,observed,[image],cause="unavailable image changed")

    assert result["refreshed"]==0 and result["skipped"]==1
    assert image.with_suffix(".tags.json").read_bytes()==authority
    coordinator.stop(); jobs.shutdown(wait=True)


def test_cancelled_refresh_leaves_signature_checkpoint_for_next_request(tmp_path):
    images,manager,_knowledge=_fixture(tmp_path,count=8)
    _events,jobs,observed,coordinator=_coordinator(manager)

    job=coordinator.request(images,cause="cancel test")
    assert job is not None; jobs.cancel(job.id)
    cancelled=_wait_for(observed,lambda item:item["state"]=="cancelled")
    resumed=_run(coordinator,observed,images,cause="resume test")

    assert cancelled["refreshed"]==0
    assert resumed["refreshed"]==len(images)
    assert resumed["failed"]==0
    coordinator.stop(); jobs.shutdown(wait=True)


def test_mid_batch_cancel_keeps_live_aggregates_aligned_with_local_index(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=2)
    _events,jobs,observed,coordinator=_coordinator(manager)
    for image in images:
        _save_record(image,["green eyes"],["A changed portrait."])
    original_put=manager.index.put
    cancelled=False

    def cancelling_put(*args,**kwargs):
        nonlocal cancelled
        cached=original_put(*args,**kwargs)
        if not cancelled:
            cancelled=True
            jobs.cancel(coordinator._job.id)
        return cached

    monkeypatch.setattr(manager.index,"put",cancelling_put)
    result=_run(coordinator,observed,images,cause="mid-batch cancel test")

    assert result["state"]=="cancelled"
    assert result["refreshed"]==0
    assert manager.tag_counts=={"blue eyes":2}
    assert {
        tuple(record.tags) for record in manager.index.records_by_path().values()
    }=={("blue eyes",)}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_cancel_after_committed_batch_reports_and_reuses_exact_progress(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=70)
    _events,jobs,observed,coordinator=_coordinator(manager)
    for image in images:
        _save_record(image,["green eyes"],["A changed portrait."])
    original_put=manager.index.put; calls=0

    def cancelling_put(*args,**kwargs):
        nonlocal calls
        cached=original_put(*args,**kwargs); calls+=1
        if calls==65:
            jobs.cancel(coordinator._job.id)
        return cached

    monkeypatch.setattr(manager.index,"put",cancelling_put)
    cancelled=_run(coordinator,observed,images,cause="committed cancel test")

    assert cancelled["state"]=="cancelled"
    assert cancelled["refreshed"]==64
    assert manager.tag_counts=={"green eyes":64,"blue eyes":6}
    monkeypatch.setattr(manager.index,"put",original_put)
    resumed=_run(coordinator,observed,images,cause="resume committed test")
    assert resumed["refreshed"]==6 and resumed["reused"]==64
    assert manager.tag_counts=={"green eyes":70}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_visible_work_yields_and_resumes_exact_derived_scope(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=70)
    events,jobs,observed,coordinator=_coordinator(manager)
    long_operations=[]
    events.subscribe(
        "long_operation_changed",
        lambda **payload:long_operations.append(payload),
    )
    for image in images:
        _save_record(image,["green eyes"],["A changed portrait."])
    original_put=manager.index.put
    reached_resumable_boundary=Event(); calls=0

    def wait_for_preemption(*args,**kwargs):
        nonlocal calls
        cached=original_put(*args,**kwargs); calls+=1
        if calls==65:
            reached_resumable_boundary.set()
            deadline=time.monotonic()+2
            while (
                coordinator._job is not None
                and not coordinator._job.cancel_requested
                and time.monotonic()<deadline
            ):
                time.sleep(0.005)
        return cached

    monkeypatch.setattr(manager.index,"put",wait_for_preemption)
    state=object.__new__(AppState)
    state.jobs=jobs; state.events=events; state.derived_refresh=coordinator
    state.ai_work_lease=SimpleNamespace(
        begin=lambda _label:False,request_stop=lambda:None,finish=lambda:None,
    )
    state._operation_gate={}; state._ai_lease_owners=set()
    state._derived_yield_owners=set(); state._operation_lock=RLock()

    first=coordinator.request(images[:-1],cause="System Knowledge changed")
    assert first is not None and reached_resumable_boundary.wait(2)
    visible_started=time.monotonic()
    started,active=AppState.begin_long_operation(
        state,"dataset","Classifying selected image data",resource="io",
    )

    assert started and not active and time.monotonic()-visible_started<1
    assert first.state=="cancelled"
    assert any(item["state"]=="deferred" for item in observed)
    assert manager.tag_counts=={"green eyes":64,"blue eyes":6}
    visible=jobs.get(state._operation_gate["dataset"])
    assert visible is not None and visible.external and visible.state=="running"
    events.publish("image_data_changed",image=str(images[-1]))
    assert coordinator._job is None
    assert AppState.request_long_operation_cancel(state,"dataset")
    assert visible.cancel_requested and coordinator._job is None

    resume_start=len(observed)
    AppState.finish_long_operation(state,"dataset")
    resumed=_wait_for(
        observed,lambda item:item["state"]=="complete",start=resume_start,
    )

    assert resumed["refreshed"]==6 and resumed["reused"]==64
    assert manager.tag_counts=={"green eyes":70}
    assert [item["active"] for item in long_operations]==[True,False]
    assert len([
        job for job in jobs.jobs.values()
        if job.key=="aut04:derived-refresh"
    ])==2
    coordinator.stop(); jobs.shutdown(wait=True)


def test_shutdown_while_visible_work_holds_a_yield_does_not_restart(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=1)
    events,jobs,observed,coordinator=_coordinator(manager)
    _save_record(images[0],["green eyes"],["A changed portrait."])
    original_put=manager.index.put
    refresh_started=Event()

    def wait_for_preemption(*args,**kwargs):
        cached=original_put(*args,**kwargs)
        refresh_started.set()
        deadline=time.monotonic()+2
        while (
            coordinator._job is not None
            and not coordinator._job.cancel_requested
            and time.monotonic()<deadline
        ):
            time.sleep(0.005)
        return cached

    monkeypatch.setattr(manager.index,"put",wait_for_preemption)
    state=object.__new__(AppState)
    state.jobs=jobs; state.events=events; state.derived_refresh=coordinator
    state.ai_work_lease=SimpleNamespace(
        begin=lambda _label:False,request_stop=lambda:None,finish=lambda:None,
    )
    state._operation_gate={}; state._ai_lease_owners=set()
    state._derived_yield_owners=set(); state._operation_lock=RLock()

    first=coordinator.request(images,cause="Image Knowledge changed")
    assert first is not None and refresh_started.wait(2)
    started,_active=AppState.begin_long_operation(
        state,"dataset","Classifying selected image data",resource="io",
    )
    assert started and first.state=="cancelled"
    assert observed[-1]["state"]=="deferred"

    coordinator.stop()
    AppState.finish_long_operation(state,"dataset")
    time.sleep(0.05)

    assert coordinator._job is None
    assert len([
        job for job in jobs.jobs.values()
        if job.key=="aut04:derived-refresh"
    ])==1
    jobs.shutdown(wait=True)


def test_yield_requeues_every_scope_consumed_by_the_active_job(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=3)
    events,jobs,observed,coordinator=_coordinator(manager)
    for image in images:
        _save_record(image,["green eyes"],["A changed portrait."])
    original_put=manager.index.put
    second_scope_started=Event(); calls=0

    def add_scope_then_wait_for_preemption(*args,**kwargs):
        nonlocal calls
        cached=original_put(*args,**kwargs); calls+=1
        if calls==1:
            coordinator.request(
                (images[1],),cause="Reviewed System Knowledge changed",
            )
        elif calls==2:
            second_scope_started.set()
            deadline=time.monotonic()+2
            while (
                coordinator._job is not None
                and not coordinator._job.cancel_requested
                and time.monotonic()<deadline
            ):
                time.sleep(0.005)
        return cached

    monkeypatch.setattr(
        manager.index,"put",add_scope_then_wait_for_preemption,
    )
    state=object.__new__(AppState)
    state.jobs=jobs; state.events=events; state.derived_refresh=coordinator
    state.ai_work_lease=SimpleNamespace(
        begin=lambda _label:False,request_stop=lambda:None,finish=lambda:None,
    )
    state._operation_gate={}; state._ai_lease_owners=set()
    state._derived_yield_owners=set(); state._operation_lock=RLock()

    first=coordinator.request((images[0],),cause="Image Knowledge changed")
    assert first is not None and second_scope_started.wait(2)
    started,_active=AppState.begin_long_operation(
        state,"dataset","Classifying selected image data",resource="io",
    )
    assert started and first.state=="cancelled"
    events.publish("image_data_changed",image=str(images[2]))

    resume_start=len(observed)
    AppState.finish_long_operation(state,"dataset")
    resumed=_wait_for(
        observed,lambda item:item["state"]=="complete",start=resume_start,
    )

    assert set(resumed["images"])=={str(image) for image in images}
    assert resumed["reused"]>=2
    assert manager.tag_counts=={"green eyes":3}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_yield_timeout_keeps_visible_work_blocked_and_restarts_maintenance(
    tmp_path,monkeypatch,
):
    images,manager,_knowledge=_fixture(tmp_path,count=1)
    _events,jobs,observed,coordinator=_coordinator(manager)
    _save_record(images[0],["green eyes"],["A changed portrait."])
    original_put=manager.index.put
    indivisible_call=Event(); release=Event()

    def blocked_put(*args,**kwargs):
        indivisible_call.set()
        assert release.wait(2)
        return original_put(*args,**kwargs)

    monkeypatch.setattr(manager.index,"put",blocked_put)
    first=coordinator.request(images,cause="Image Knowledge changed")
    assert first is not None and indivisible_call.wait(2)

    yielded=coordinator.defer_for_visible_work(
        first.id,label="Auditing selected library",timeout=0.02,
    )

    assert not yielded and first.cancel_requested
    assert observed[-1]["state"]=="deferred"
    assert "can be retried" in observed[-1]["message"]
    release.set()
    resumed=_wait_for(observed,lambda item:item["state"]=="complete")
    assert resumed["reused"]==1
    assert len([
        job for job in jobs.jobs.values()
        if job.key=="aut04:derived-refresh"
    ])==2
    coordinator.stop(); jobs.shutdown(wait=True)


def test_visible_work_does_not_preempt_an_unrelated_job():
    jobs=BackgroundJobManager(limits={"io":1})
    blocker_started=Event(); release=Event(); defer_calls=[]

    def blocking(_job):
        blocker_started.set(); assert release.wait(2)

    blocker=jobs.submit("User-owned import",blocking,resource="io")
    assert blocker_started.wait(1)
    state=object.__new__(AppState)
    state.jobs=jobs; state.events=EventBus()
    state.derived_refresh=SimpleNamespace(
        defer_for_visible_work=lambda job_id,**_kwargs:(
            defer_calls.append(job_id) or False
        ),
    )
    state.ai_work_lease=SimpleNamespace(begin=lambda _label:False)
    state._operation_gate={}; state._ai_lease_owners=set()
    state._derived_yield_owners=set(); state._operation_lock=RLock()

    started,active=AppState.begin_long_operation(
        state,"dataset","Classifying selected image data",resource="io",
    )

    assert not started and active=="User-owned import"
    assert defer_calls==[blocker.id] and not blocker.cancel_requested
    release.set()
    deadline=time.monotonic()+1
    while blocker.state!="complete" and time.monotonic()<deadline:
        time.sleep(0.005)
    assert blocker.state=="complete"
    jobs.shutdown(wait=True)


def test_one_invalid_sidecar_does_not_block_another_image(tmp_path):
    images,manager,_knowledge=_fixture(tmp_path,count=2)
    images[0].with_suffix(".tags.json").write_text("{invalid",encoding="utf-8")
    _events,jobs,observed,coordinator=_coordinator(manager)

    result=_run(coordinator,observed,images,cause="partial failure test")

    assert result["refreshed"]==1
    assert result["failed"]==1
    assert "Expecting property name" in result["message"]
    assert manager.index.records_by_path()[images[1]].tags==["blue eyes"]
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_refresh_routes_each_row_to_its_own_local_index(tmp_path):
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    knowledge.add_known_tag("blue eyes",category="appearance"); knowledge.save()
    roots=(tmp_path/"personal",tmp_path/"shared")
    for root in roots:
        root.mkdir()
    profiles=(
        LibraryProfile.create("Personal",roots[0],LibraryRole.LOCAL_ONLY),
        LibraryProfile.create("Shared",roots[1],LibraryRole.NETWORK_SHARED),
    )
    dataset=FederatedDatasetManager(
        LibraryProfileRegistry(profiles),knowledge=knowledge,
    )
    images=[]
    for profile in profiles:
        image=Path(profile.root)/"image.png"; image.write_bytes(b"synthetic")
        record=_save_record(image,["blue eyes"],["A portrait."])
        manager=dataset.manager(profile.stable_id); manager.inventory(profile.root)
        manager.cache_managed_record(image,record); images.append(image)
        dataset.set_library_availability(profile.stable_id,"current")
    _events,jobs,observed,coordinator=_coordinator(dataset)

    result=_run(coordinator,observed,None,cause="System Knowledge changed")

    assert result["scope"]=="all" and result["refreshed"]==2
    for profile,image in zip(profiles,images):
        manager=dataset.manager(profile.stable_id)
        assert manager.index.records_by_path()[image].plain_language==["A portrait."]
        assert manager.tag_counts=={"blue eyes":1}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_cache_failure_holds_one_library_and_continues_then_retries(
    tmp_path,monkeypatch,
):
    dataset,profiles,by_library,_knowledge=_federated_fixture(tmp_path)
    personal=dataset.manager(profiles[0].stable_id)
    shared=dataset.manager(profiles[1].stable_id)
    personal_image=by_library[profiles[0].stable_id][0]
    shared_image=by_library[profiles[1].stable_id][0]
    for image in (personal_image,shared_image):
        _save_record(image,["green eyes"],["A changed portrait."])
        image.with_suffix(".txt").write_bytes(b"portable caption sentinel")
        image.with_suffix(".xmp").write_bytes(b"portable metadata sentinel")
    shared.storage_states[shared_image]=LibraryFileAvailability(
        LibraryFileState.READ_ONLY,"Read-only shared fixture","",True,False,
    )
    portable={
        path:path.read_bytes()
        for image in (personal_image,shared_image)
        for path in (
            image,image.with_suffix(".tags.json"),
            image.with_suffix(".txt"),image.with_suffix(".xmp"),
        )
    }
    original_connect=personal.index.connect
    monkeypatch.setattr(
        personal.index,"connect",
        lambda:(_ for _ in ()).throw(OSError("synthetic cache unavailable")),
    )
    monkeypatch.setattr(
        ImageRecord,"save_sidecar",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            AssertionError("derived refresh wrote portable authority")
        ),
    )
    _events,jobs,observed,coordinator=_coordinator(dataset)

    partial=_run(coordinator,observed,None,cause="System Knowledge changed")

    assert partial["state"]=="complete"
    assert partial["refreshed"]==1 and partial["failed"]==1
    assert "held for Recheck" in partial["message"]
    assert personal.tag_counts=={"blue eyes":1}
    assert shared.tag_counts=={"green eyes":1}
    assert all(path.read_bytes()==content for path,content in portable.items())
    assert Path(personal.root) not in personal.index.path.parents
    assert Path(shared.root) not in shared.index.path.parents

    monkeypatch.setattr(personal.index,"connect",original_connect)
    restart=len(observed)
    retried=coordinator.request(
        (personal_image,),cause="Retry restored local cache",
    )
    assert retried is not None
    complete=_wait_for(
        observed,lambda item:item["state"]=="complete",start=restart,
    )
    assert complete["refreshed"]==1 and complete["failed"]==0
    assert personal.tag_counts=={"green eyes":1}
    assert shared.tag_counts=={"green eyes":1}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_requested_cache_read_failure_holds_only_its_library(tmp_path,monkeypatch):
    dataset,profiles,by_library,_knowledge=_federated_fixture(tmp_path)
    first=dataset.manager(profiles[0].stable_id)
    first.validated_records.clear()
    monkeypatch.setattr(first.index,"records_for_paths",lambda *_args: (_ for _ in ()).throw(
        sqlite3.OperationalError("synthetic requested cache read failure")
    ))
    _events,jobs,observed,coordinator=_coordinator(dataset)
    try:
        result=_run(coordinator,observed,None)
        assert result["state"]=="complete"
        assert result["failed"]==1 and result["refreshed"]==1
        assert "held for Recheck" in result["message"]
        assert first.tag_counts=={"blue eyes":1}
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_cache_commit_failure_does_not_stop_later_library(
    tmp_path,monkeypatch,
):
    dataset,profiles,by_library,_knowledge=_federated_fixture(tmp_path)
    first=dataset.manager(profiles[0].stable_id)
    second=dataset.manager(profiles[1].stable_id)
    for images in by_library.values():
        _save_record(images[0],["green eyes"],["A changed portrait."])
    original_connect=first.index.connect
    connect_calls=0

    class CommitFailure:
        def __init__(self,connection):
            self.connection=connection

        def __getattr__(self,name):
            return getattr(self.connection,name)

        def commit(self):
            raise OSError("synthetic cache commit failure")

    def failing_refresh_connection():
        nonlocal connect_calls
        connect_calls+=1
        connection=original_connect()
        if connect_calls==2:
            return CommitFailure(connection)
        return connection

    monkeypatch.setattr(first.index,"connect",failing_refresh_connection)
    _events,jobs,observed,coordinator=_coordinator(dataset)

    result=_run(coordinator,observed,None,cause="System Knowledge changed")

    assert result["state"]=="complete"
    assert result["refreshed"]==1 and result["failed"]==1
    assert "stopped during refresh" in result["message"]
    assert first.tag_counts=={"blue eyes":1}
    assert second.tag_counts=={"green eyes":1}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_dependency_cache_exception_repairs_only_its_own_library(tmp_path,monkeypatch):
    dataset,profiles,by_library,knowledge=_federated_fixture(tmp_path)
    _events,jobs,observed,coordinator=_coordinator(dataset)
    initial=_run(coordinator,observed,None,cause="initial dependency rows")
    assert initial["refreshed"]==2
    first=dataset.manager(profiles[0].stable_id)
    second=dataset.manager(profiles[1].stable_id)
    second.index.record_managed_dependencies(
        by_library[profiles[1].stable_id][0],tag_ids=(),
    )
    original_resolver=first.index.managed_dependency_images
    monkeypatch.setattr(
        first.index,"managed_dependency_images",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            OSError("synthetic dependency cache failure")
        ),
    )
    start=len(observed)

    job=coordinator.request(
        (),cause="Reviewed System Knowledge dependencies changed",
        dependency_tag_ids=(knowledge.find("blue eyes").id,),
    )
    assert job is not None
    result=_wait_for(
        observed,lambda item:item["state"]=="complete",start=start,
    )

    assert result["scope"]=="images"
    assert result["images"]==tuple(map(str,by_library[profiles[0].stable_id]))
    assert result["reused"]==len(by_library[profiles[0].stable_id])
    assert result["refreshed"]==0 and result["failed"]==0
    monkeypatch.setattr(
        first.index,"managed_dependency_images",original_resolver,
    )
    tag_id=knowledge.find("blue eyes").id
    first_image=by_library[profiles[0].stable_id][0]
    second=dataset.manager(profiles[1].stable_id)
    first.index.record_managed_dependencies(first_image,tag_ids=(tag_id,))
    second.index.record_managed_dependencies(
        by_library[profiles[1].stable_id][0],tag_ids=(),
    )
    exact_start=len(observed)
    exact_job=coordinator.request(
        (),cause="Dependency coverage restored",dependency_tag_ids=(tag_id,),
    )
    assert exact_job is not None
    exact=_wait_for(
        observed,lambda item:item["state"]=="complete",start=exact_start,
    )
    assert exact["scope"]=="images" and exact["reused"]==1
    assert exact["images"]==(str(first_image),)
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_unavailable_library_is_held_then_rejoins_without_authority_write(
    tmp_path,monkeypatch,
):
    dataset,profiles,by_library,_knowledge=_federated_fixture(tmp_path)
    personal_image=by_library[profiles[0].stable_id][0]
    shared_image=by_library[profiles[1].stable_id][0]
    for image in (personal_image,shared_image):
        _save_record(image,["green eyes"],["A changed portrait."])
    shared=dataset.manager(profiles[1].stable_id)
    shared.storage_states[shared_image]=LibraryFileAvailability(
        LibraryFileState.UNAVAILABLE,"Disconnected shared fixture","",False,False,
    )
    dataset.set_library_availability(profiles[1].stable_id,"unavailable")
    offline_sidecar=shared_image.with_suffix(".tags.json")
    offline_bytes=offline_sidecar.read_bytes()
    original_read=Path.read_bytes

    def reject_offline_read(path):
        if Path(path)==offline_sidecar:
            raise AssertionError("unavailable shared authority was opened")
        return original_read(path)

    monkeypatch.setattr(Path,"read_bytes",reject_offline_read)
    _events,jobs,observed,coordinator=_coordinator(dataset)

    held=_run(coordinator,observed,None,cause="System Knowledge changed")

    assert held["refreshed"]==1 and str(shared_image) not in held["images"]
    assert dataset.manager(profiles[0].stable_id).tag_counts=={"green eyes":1}
    assert shared.tag_counts=={"blue eyes":1}
    monkeypatch.setattr(Path,"read_bytes",original_read)
    assert offline_sidecar.read_bytes()==offline_bytes

    shared.storage_states[shared_image]=LibraryFileAvailability()
    dataset.set_library_availability(profiles[1].stable_id,"current")
    resumed=_run(coordinator,observed,None,cause="Shared library restored")
    assert resumed["refreshed"]==1 and resumed["reused"]==1
    assert shared.tag_counts=={"green eyes":1}
    assert offline_sidecar.read_bytes()==offline_bytes
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_review_failure_does_not_block_other_library_dependencies(
    tmp_path,
):
    dataset,profiles,by_library,knowledge=_federated_fixture(tmp_path)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    first_root=Path(profiles[0].root)

    class ReviewProjection:
        def __init__(self,manager):
            self.manager=manager

        def queue_for_images(self,images,_reviews,**_kwargs):
            paths=tuple(Path(image) for image in images)
            if Path(self.manager.root)==first_root:
                raise OSError("synthetic Review cache failure")
            return {
                "dependencies":{
                    str(path):{"complete":True,"tag_ids":(),"relationship_ids":()}
                    for path in paths
                },
            }

    factory=lambda manager,_knowledge,_library_id:ReviewProjection(manager)
    _events,jobs,observed,coordinator=_coordinator(
        dataset,reviews=reviews,review_service_factory=factory,
    )

    result=_run(coordinator,observed,None,cause="System Knowledge changed")

    assert result["state"]=="complete" and result["refreshed"]==2
    assert result["review_failed"]==1
    assert "Review queue refresh failed" in result["message"]
    first=dataset.manager(profiles[0].stable_id)
    second=dataset.manager(profiles[1].stable_id)
    assert first.index.managed_dependency_images(
        by_library[profiles[0].stable_id],tag_ids=(knowledge.find("blue eyes").id,),
    ) is None
    assert second.index.managed_dependency_images(
        by_library[profiles[1].stable_id],tag_ids=(knowledge.find("blue eyes").id,),
    )==set()
    coordinator.stop(); jobs.shutdown(wait=True)


def test_federated_cancellation_reuses_committed_library_on_restart(
    tmp_path,monkeypatch,
):
    dataset,profiles,by_library,_knowledge=_federated_fixture(
        tmp_path,counts=(64,6),
    )
    for images in by_library.values():
        for image in images:
            _save_record(image,["green eyes"],["A changed portrait."])
    second=dataset.manager(profiles[1].stable_id)
    original_put=second.index.put; cancelled=False

    def cancel_in_second_library(*args,**kwargs):
        nonlocal cancelled
        cached=original_put(*args,**kwargs)
        if not cancelled:
            cancelled=True
            jobs.cancel(coordinator._job.id)
        return cached

    _events,jobs,observed,coordinator=_coordinator(dataset)
    monkeypatch.setattr(second.index,"put",cancel_in_second_library)

    interrupted=_run(
        coordinator,observed,None,cause="federated cancellation boundary",
    )

    assert interrupted["state"]=="cancelled"
    assert dataset.manager(profiles[0].stable_id).tag_counts=={"green eyes":64}
    assert second.tag_counts=={"blue eyes":6}
    monkeypatch.setattr(second.index,"put",original_put)
    resumed=_run(coordinator,observed,None,cause="federated restart")
    assert resumed["reused"]==64 and resumed["refreshed"]==6
    assert second.tag_counts=={"green eyes":6}
    coordinator.stop(); jobs.shutdown(wait=True)


def test_saved_evidence_proactively_creates_review_question_without_external_read(
    tmp_path,monkeypatch,
):
    (image,),manager,_knowledge=_fixture(tmp_path)
    record=ImageRecord(image)
    record.annotation.source["evidence"]=[{
        "name":"TXT caption","tags":["green eyes"],"plain_language":[],
        "ambiguous_fragments":[],
    }]
    record.modified=True; record.save_sidecar()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    monkeypatch.setattr(
        "core.source_inspection.ImageEvidenceInspector.inspect",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            AssertionError("automatic Review refresh reread an external source")
        ),
    )
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    authority=image.with_suffix(".tags.json").read_bytes()

    result=_run(coordinator,observed,[image],cause="Image Knowledge changed")

    reviews.load()
    pending=[task for task in reviews.pending() if task.task_type=="image_question"]
    assert result["review_created"]==1 and result["review_failed"]==0
    assert len(pending)==1
    assert pending[0].details["action"]=="add_sdxl_tags"
    assert pending[0].details["values"]==["green eyes"]
    assert pending[0].details["derivation_mode"]=="saved_authority"
    assert pending[0].details["derived_cause"]=="Image Knowledge changed"
    assert image.with_suffix(".tags.json").read_bytes()==authority
    assert not image.with_suffix(".txt").exists()
    coordinator.stop(); jobs.shutdown(wait=True)


def test_review_question_noop_reuses_cache_without_rewriting_queue(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    record=ImageRecord(image)
    record.annotation.source["evidence"]=[{
        "name":"Imported source","tags":["green eyes"],
        "plain_language":[],"ambiguous_fragments":[],
    }]
    record.modified=True; record.save_sidecar()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,[image],cause="initial Review refresh")
    before=(tmp_path/"reviews.json").read_bytes()

    result=_run(coordinator,observed,[image],cause="duplicate event")

    assert result["review_created"]==0
    assert result["review_refreshed"]==0
    assert result["review_retired"]==0
    assert (tmp_path/"reviews.json").read_bytes()==before
    coordinator.stop(); jobs.shutdown(wait=True)


def test_review_refresh_merges_queue_state_saved_by_another_database_instance(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    record=ImageRecord(image)
    record.annotation.source["evidence"]=[{
        "name":"Imported source","tags":["green eyes"],
        "plain_language":[],"ambiguous_fragments":[],
    }]
    record.modified=True; record.save_sidecar()
    queue_path=tmp_path/"reviews.json"
    reviews=ReviewTaskDatabase(queue_path)
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    separate=ReviewTaskDatabase(queue_path)
    decision=separate.add_task(
        task_type="new_tag",title="Keep this separate decision",
        source_key="separate:decision",details={"tag":"blue eyes"},
    )
    separate.save()

    result=_run(coordinator,observed,[image],cause="Image Knowledge changed")

    saved=ReviewTaskDatabase(queue_path)
    assert decision.id in saved.tasks
    assert result["review_created"]==1
    assert len(saved.tasks)==2
    coordinator.stop(); jobs.shutdown(wait=True)


def test_review_database_instances_serialize_the_same_queue_path(tmp_path):
    first=ReviewTaskDatabase(tmp_path/"reviews.json")
    second=ReviewTaskDatabase(tmp_path/"reviews.json")
    attempting=Event(); acquired=Event()

    def enter_second():
        attempting.set()
        with second.transaction():
            acquired.set()

    worker=Thread(target=enter_second)
    with first.transaction():
        worker.start()
        assert attempting.wait(1)
        assert not acquired.wait(.05)
    worker.join(1)
    assert acquired.is_set() and not worker.is_alive()


def test_image_change_retires_only_obsolete_pending_derived_question(tmp_path):
    (image,),manager,knowledge=_fixture(tmp_path)
    record=ImageRecord(image)
    record.annotation.source["evidence"]=[{
        "name":"Imported source","tags":["green eyes"],
        "plain_language":[],"ambiguous_fragments":[],
    }]
    record.modified=True; record.save_sidecar()
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    _run(coordinator,observed,[image],cause="initial Review refresh")
    reviews.load(); task=reviews.pending()[0]

    updated=ImageRecord(image)
    updated.confirm_sdxl_tags(["green eyes"],knowledge=knowledge)
    updated.modified=True; updated.save_sidecar()
    result=_run(coordinator,observed,[image],cause="Image Knowledge changed")

    reviews.load(); retired=reviews.tasks[task.id]
    assert result["review_retired"]==1
    assert retired.status=="ignored"
    assert retired.details["resolution"]["outcome"]=="no_longer_applicable"
    coordinator.stop(); jobs.shutdown(wait=True)


def test_event_refresh_retires_legacy_projection_cleanup_question(tmp_path):
    (image,),manager,_knowledge=_fixture(tmp_path)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    legacy=reviews.add_task(
        task_type="merge_suggestion",title="Legacy cleanup",
        image_path=image,source_key="cleanup:legacy",
        details={"rule_id":"old-rule"},
    )
    reviews.save()
    _events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )

    result=_run(coordinator,observed,[image],cause="Automation rules changed")

    reviews.load(); retired=reviews.tasks[legacy.id]
    assert result["review_legacy_retired"]==1
    assert retired.status=="ignored"
    assert retired.details["resolution"]["outcome"]=="legacy_projection_retired"
    coordinator.stop(); jobs.shutdown(wait=True)


def test_saved_authority_questions_keep_conflict_and_relationship_paths(tmp_path):
    (image,),manager,knowledge=_fixture(tmp_path)
    suggestion=SimpleNamespace(
        eligible=True,tag_id="green-id",display="green eyes",
        supporting_tag_id="blue-id",supporting_display="blue eyes",
        path_ids=("blue-id","green-id"),
        path_displays=("blue eyes","green eyes"),
        relationship_ids=("reviewed-relation",),
        canonical_relationship_kinds=("entailment",),
        scope="Image-wide",owner_kind="image",owner_id="",owner_group="",
        source="Reviewed System Knowledge",
        path_label="blue eyes → green eyes",
    )
    related=SimpleNamespace(suggest=lambda *_args,**_kwargs:(suggestion,))
    service=ImageQuestionService(
        manager.root,inspect_metadata=False,knowledge=knowledge,
        cache_path=tmp_path/"review-cache.json",external_evidence=False,
        related_service=related,
    )
    derived={
        "rules_fingerprint":"a"*64,"candidate_findings":[],
        "candidate_conflicts":[],
        "automatic_rule_state":{"conflict_rules":{"matches":[{
            "rule_id":"eye-conflict","message":"Eye colors conflict",
            "tags":["blue eyes","green eyes"],"ambiguous":False,
            "severity":"warning","character_slot":None,
        }]}},
    }

    questions=service.questions_for(image,derived_result=derived)

    by_code={question.code:question for question in questions}
    conflict=next(
        question for code,question in by_code.items()
        if code.startswith("diagnostic_conflicts_")
    )
    related_question=next(
        question for code,question in by_code.items()
        if code.startswith("related_tags_")
    )
    assert conflict.action=="review_in_editor"
    assert conflict.context["diagnostic_conflicts"][0]["rule_id"]=="eye-conflict"
    exact=related_question.context["related_tag_suggestions"][0]
    assert exact["target_tag_id"]=="green-id"
    assert exact["relationship_ids"]==["reviewed-relation"]
    assert exact["relationship_kinds"]==["entailment"]
    assert exact["depth"]==1 and exact["scope"]=="Image-wide"


def test_identity_event_unions_stable_dependencies_and_legacy_names(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=3)
    for image in images[1:]:
        record=_save_record(image,["portrait"],["An unrelated portrait."])
        manager.cache_managed_record(image,record)
    reviews=ReviewTaskDatabase(tmp_path/"reviews.json")
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/"review-cache.json"),
    )
    try:
        _run(coordinator,observed,images,cause="initial dependency result")
        unrelated_before=_cached_rows(manager.index,images[2])
        start=len(observed)
        events.publish(
            "knowledge_changed",dependency_kind="tag_identity",complete=True,
            tag_ids=(knowledge.find("blue eyes").id,),images=(str(images[1]),),
        )
        result=_wait_for(observed,lambda item:item["state"]=="complete",start=start)
        assert result["scope"]=="images"
        assert set(result["images"])=={str(images[0]),str(images[1])}
        assert _cached_rows(manager.index,images[2])==unrelated_before
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_terminal_refresh_preserves_every_exact_path_beyond_notification_limit(tmp_path):
    events,jobs,observed,coordinator=_coordinator(SimpleNamespace())
    paths=tuple(str(tmp_path/f"synthetic-{i}.png") for i in range(10_000))
    job=SimpleNamespace(id="synthetic",state="complete",current=len(paths),
                        total=len(paths),error="",result={
                            "affected":paths,"refreshed":(),"scope":"images",
                            "workflow_proofs":{paths[-1]:("context","digest")},
                        })
    try:
        coordinator._finished(job)
        assert observed[-1]["scope"]=="images"
        assert observed[-1]["images"]==paths
        assert observed[-1]["workflow_proofs"]==job.result["workflow_proofs"]
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_refresh_proves_current_workflow_without_rewriting_authority(tmp_path):
    from core.image_workflow_state import ImageWorkflowState
    from core.workflow_state_cache import workflow_state_digest

    images,manager,_knowledge=_fixture(tmp_path,count=2)
    state=ImageWorkflowState("complete","green","Complete","Synthetic",100,True)
    payload=state.to_cache_dict()
    manager.index.record_workflow_states({image:payload for image in images},context_fingerprint="current")
    before={image.with_suffix(".tags.json"):image.with_suffix(".tags.json").read_bytes() for image in images}
    # TXT is separate from the automation-rule cache; changing it must reject
    # workflow reuse even when the derived rule result itself is trusted.
    images[1].with_suffix(".txt").write_text("changed synthetic source",encoding="utf-8")
    _events,jobs,observed,coordinator=_coordinator(manager)
    try:
        result=_run(coordinator,observed,None)
        assert result["workflow_proofs"]=={
            str(images[0]):("current",workflow_state_digest(payload)),
        }
        assert all(path.read_bytes()==data for path,data in before.items())
        assert manager.index.current_workflow_proofs(images,should_cancel=lambda:True)=={}
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_workflow_proof_is_scoped_and_corrupt_cache_fails_closed(tmp_path,monkeypatch):
    from core.image_workflow_state import ImageWorkflowState

    images,manager,_knowledge=_fixture(tmp_path,count=3)
    index=manager.index
    state=ImageWorkflowState("complete","green","Complete","Synthetic",100,True)
    index.record_workflow_states({path:state.to_cache_dict() for path in images},context_fingerprint="context")
    calls=[]; original=index.fingerprint
    def fingerprint(path):
        calls.append(path)
        return original(path)
    monkeypatch.setattr(index,"fingerprint",fingerprint)
    assert set(index.current_workflow_proofs([images[1]]))=={str(images[1])}
    assert calls==[images[1]]
    connection=index.connect()
    try:
        connection.execute("UPDATE image_workflow_states SET state_json=? WHERE path=?",("broken",str(images[1])))
        connection.commit()
    finally:
        connection.close()
    assert index.current_workflow_proofs([images[1]])=={}
    monkeypatch.setattr(index,"connect",lambda:(_ for _ in ()).throw(OSError("synthetic cache unavailable")))
    assert index.current_workflow_proofs(images)=={}


def test_missing_dependency_coverage_repairs_only_unknown_rows(tmp_path):
    images,manager,knowledge=_fixture(tmp_path,count=1000)
    tag_id=knowledge.find("blue eyes").id
    with manager.index.connect() as db:
        for image in images[1:]:
            manager.index.record_managed_dependencies(image,tag_ids=(),db=db)
        manager.index.record_managed_dependencies(images[2],tag_ids=(tag_id,),db=db)
    # The strict query still fails closed for consumers requiring full coverage.
    assert manager.index.managed_dependency_images(images,tag_ids=(tag_id,)) is None
    assert manager.index.managed_dependency_refresh_images(images,tag_ids=(tag_id,)) == {
        images[0],images[2],
    }
    _events,jobs,_observed,coordinator=_coordinator(manager)
    try:
        assert coordinator._dependency_images(images,tag_ids={tag_id},relationship_ids=set()) == {
            images[0],images[2],
        }
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_vocabulary_event_refreshes_indexed_new_name_without_unrelated_images(tmp_path):
    from core.app_state import _vocabulary_refresh_dependency
    images,manager,knowledge=_fixture(tmp_path,count=3)
    record=_save_record(images[0],['new shimmer'],['A shimmering subject.'])
    manager.cache_managed_record(images[0],record)
    legacy=_save_record(images[1],['old shimmer'],['An older spelling.'])
    manager.cache_managed_record(images[1],legacy)
    reviews=ReviewTaskDatabase(tmp_path/'reviews.json')
    events,jobs,observed,coordinator=_coordinator(
        manager,reviews=reviews,
        review_service_factory=_review_factory(tmp_path/'review-cache.json'),
    )
    try:
        _run(coordinator,observed,images,cause='initial dependency result')
        unrelated_before=_cached_rows(manager.index,images[2])
        tag=knowledge.add_known_tag('new shimmer',category='appearance')
        tag.aliases.append('old shimmer'); knowledge._rebuild_lookup()
        knowledge.save()
        snapshot=json.dumps({'tags':[tag.to_dict()]})
        payload=_vocabulary_refresh_dependency(
            knowledge,manager.index,('new shimmer',),snapshot,snapshot,
        )
        assert payload['complete'] is True
        assert set(payload['images'])=={str(images[0]),str(images[1])}
        start=len(observed)
        events.publish('knowledge_changed',**payload)
        result=_wait_for(observed,lambda item:item['state']=='complete',start=start)
        assert result['scope']=='images'
        assert set(result['images'])=={str(images[0]),str(images[1])}
        assert _cached_rows(manager.index,images[2])==unrelated_before
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)
