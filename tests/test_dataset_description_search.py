from __future__ import annotations

from contextlib import closing
import json
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import Mock

from core.dataset_index import CachedImageRecord,DatasetIndex
from core.dataset_manager import DatasetManager
from core.evidence_query import EvidenceQueryService
from core.image_record import ImageRecord
from core.image_workflow_state import (
    ImageWorkflowScoreComponent,ImageWorkflowScoreIssue,ImageWorkflowState,
)
from qt_app.dataset_page import DatasetPage


def _dataset_page(image,record,query: str):
    state_filter=SimpleNamespace(currentData=lambda:"all")
    projection_filter=SimpleNamespace(currentData=lambda:"all")
    return SimpleNamespace(
        dataset=SimpleNamespace(
            root=image.parent,images=[image],
            index=SimpleNamespace(records_by_path=lambda:{image:record}),
        ),
        state_filter=state_filter,record_filter=state_filter,
        projection_filter=projection_filter,caption_filter=projection_filter,
        search=SimpleNamespace(text=lambda:query),batch_selected=set(),page=2,
        filtered=[],render_page=Mock(),
    )


def test_workflow_index_managers_deduplicate_by_owner_identity(tmp_path):
    first=DatasetManager(root=tmp_path,index=DatasetIndex(tmp_path,tmp_path/"cache-a"))
    second=DatasetManager(root=tmp_path,index=DatasetIndex(tmp_path,tmp_path/"cache-b"))
    page=SimpleNamespace(dataset=SimpleNamespace(scoped_profile_managers=lambda:(
        (object(),first),(object(),first),(object(),second),
    )))
    result=DatasetPage._workflow_index_managers(page)
    assert len(result)==2 and result[0] is first and result[1] is second


def test_dataset_search_matches_confirmed_description_without_mixing_tag_evidence(tmp_path):
    image=tmp_path/"search.png"; image.write_bytes(b"image")
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    sentence="A blue bicycle rests beside a brick wall."
    index.put(
        image,["solo"],tag_sources={"solo":["Confirmed Image Knowledge"]},
        plain_language=[sentence],
    )
    restarted=DatasetIndex(tmp_path,tmp_path/"cache")
    cached=restarted.records_by_path()[image]
    page=_dataset_page(image,cached,"BLUE BICYCLE")

    DatasetPage.apply_filters(page)

    assert cached.plain_language==[sentence]
    assert page.filtered==[image]
    assert EvidenceQueryService().query(
        restarted,(("blue bicycle",),),True,
    )==()


def test_pre_description_cache_row_is_retained_but_requires_readable_refresh(tmp_path):
    image=tmp_path/"legacy.png"; image.write_bytes(b"image")
    cache=tmp_path/"cache"; original=DatasetIndex(tmp_path,cache)
    original.put(image,["solo"])
    with closing(original.connect()) as db,db:
        db.execute("""CREATE TABLE images_v3 (
            path TEXT PRIMARY KEY,
            image_size INTEGER NOT NULL, image_mtime INTEGER NOT NULL,
            caption_size INTEGER NOT NULL, caption_mtime INTEGER NOT NULL,
            sidecar_size INTEGER NOT NULL, sidecar_mtime INTEGER NOT NULL,
            tags_json TEXT NOT NULL, tag_sources_json TEXT NOT NULL DEFAULT '{}',
            error TEXT NOT NULL DEFAULT ''
        )""")
        db.execute("""INSERT INTO images_v3
            SELECT path,image_size,image_mtime,caption_size,caption_mtime,
                   sidecar_size,sidecar_mtime,tags_json,tag_sources_json,error
            FROM images""")
        db.execute("DROP TABLE images")
        db.execute("ALTER TABLE images_v3 RENAME TO images")
        db.execute("UPDATE metadata SET value='3' WHERE key='schema_version'")

    migrated=DatasetIndex(tmp_path,cache)
    remembered=migrated.records_by_path()[image]

    assert migrated.metadata("schema_version")==str(DatasetIndex.SCHEMA_VERSION)
    assert remembered.tags==["solo"] and remembered.plain_language==[]
    assert migrated.get_if_fresh(image) is None


def test_tag_only_cached_record_does_not_create_a_description_match(tmp_path):
    image=tmp_path/"tag-only.png"
    cached=CachedImageRecord(str(image),False,True,["blue bicycle"])
    page=_dataset_page(image,cached,"brick wall")

    DatasetPage.apply_filters(page)

    assert page.filtered==[]


def test_dataset_analysis_and_managed_updates_publish_confirmed_descriptions(tmp_path):
    image=tmp_path/"managed.png"; image.write_bytes(b"image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["solo"]
    record.annotation.plain_language=["A person stands beside a blue bicycle."]
    record.modified=True; record.save_sidecar(force=True)
    manager=DatasetManager(
        root=tmp_path,images=[image],index=DatasetIndex(tmp_path,tmp_path/"cache"),
    )

    manager.analyze()

    assert manager.index.records_by_path()[image].plain_language==[
        "A person stands beside a blue bicycle."
    ]
    record.annotation.plain_language=["The person now holds the bicycle."]
    manager.cache_managed_record(image,record)
    assert manager.index.records_by_path()[image].plain_language==[
        "The person now holds the bicycle."
    ]


def test_dataset_description_search_scans_ten_thousand_cached_rows(tmp_path):
    images=[tmp_path/f"{number:05}.png" for number in range(10_000)]
    records={
        image:CachedImageRecord(
            str(image),False,True,["solo"],plain_language=[
                "A unique blue bicycle is beside the wall."
                if number==9_999 else "A person stands outdoors."
            ],
        )
        for number,image in enumerate(images)
    }
    state_filter=SimpleNamespace(currentData=lambda:"all")
    projection_filter=SimpleNamespace(currentData=lambda:"all")
    page=SimpleNamespace(
        dataset=SimpleNamespace(
            root=tmp_path,images=images,
            index=SimpleNamespace(records_by_path=lambda:records),
        ),
        state_filter=state_filter,record_filter=state_filter,
        projection_filter=projection_filter,caption_filter=projection_filter,
        search=SimpleNamespace(text=lambda:"unique blue bicycle"),
        batch_selected=set(),page=0,filtered=[],render_page=Mock(),
    )

    started=perf_counter(); DatasetPage.apply_filters(page)

    assert page.filtered==[images[-1]]
    assert perf_counter()-started<1.5


def test_dataset_problem_filter_reuses_ten_thousand_cached_states(tmp_path):
    images=[tmp_path/f"{number:05}.png" for number in range(10_000)]
    problem=SimpleNamespace(
        key="problem",ready=False,training_export_health_state="current",
    )
    ready=SimpleNamespace(
        key="reviewed",ready=True,training_export_health_state="current",
    )
    cache={
        image:((),problem if number in {123,9_999} else ready)
        for number,image in enumerate(images)
    }
    state_filter=SimpleNamespace(currentData=lambda:"problem")
    projection_filter=SimpleNamespace(currentData=lambda:"all")
    scan=Mock()
    page=SimpleNamespace(
        dataset=SimpleNamespace(root=tmp_path,images=images,index=None),
        state_filter=state_filter,record_filter=state_filter,
        projection_filter=projection_filter,caption_filter=projection_filter,
        search=SimpleNamespace(text=lambda:""),batch_selected=set(),page=0,
        filtered=[],render_page=Mock(),_readiness_cache=cache,
        _workflow_cache_current=lambda path:path in cache,
        _start_workflow_filter_scan=scan,
    )

    started=perf_counter(); DatasetPage.apply_filters(page)

    assert page.filtered==[images[123],images[-1]]
    assert perf_counter()-started<1.5
    scan.assert_not_called()


def test_complete_stage_uses_one_bulk_storage_snapshot_at_twenty_thousand_images(tmp_path):
    from core.library_storage import LibraryFileAvailability

    images=[tmp_path/f"{number:05d}.png" for number in range(20_000)]
    records={path:SimpleNamespace(sidecar_exists=True) for path in images[1:]}
    ready=SimpleNamespace(ready=True,training_export_health_state="current")
    cache={path:((),ready) for path in images[1:]}
    snapshot={path:LibraryFileAvailability() for path in images}
    snapshot[images[-1]]=LibraryFileAvailability(readable=False,writable=False)
    state=SimpleNamespace(currentData=lambda:"all")
    bulk=Mock(return_value=snapshot)
    individual=Mock(side_effect=AssertionError("no per-image routing in a catalog filter"))
    page=SimpleNamespace(
        dataset=SimpleNamespace(
            root=tmp_path,images=images,
            index=SimpleNamespace(records_by_path=lambda:records),
            storage_availability_by_path=bulk,storage_availability=individual,
        ),
        stage_tabs=SimpleNamespace(currentIndex=lambda:0,tabData=lambda _index:"complete"),
        state_filter=state,record_filter=state,projection_filter=state,caption_filter=state,
        search=SimpleNamespace(text=lambda:""),batch_selected=set(),page=0,
        filtered=[],render_page=Mock(),_readiness_cache=cache,
        _workflow_cache_current=lambda path:path in cache,
        _start_workflow_filter_scan=Mock(),
    )

    DatasetPage.apply_filters(page)

    assert page.filtered==images[1:-1]
    bulk.assert_called_once_with()
    individual.assert_not_called()
    page._start_workflow_filter_scan.assert_not_called()
    # A new availability snapshot excludes a newly held image on the next filter.
    snapshot[images[1]]=LibraryFileAvailability(readable=False,writable=False)
    DatasetPage.apply_filters(page)
    assert page.filtered==images[2:-1]
    assert bulk.call_count==2


def test_complete_stage_without_backing_index_skips_catalog_work_at_twenty_thousand_images(
    tmp_path,
):
    class LengthOnlyImages:
        def __len__(self):
            return 20_000

        def __iter__(self):
            raise AssertionError("complete no-index fast path iterated the catalog")

    state=SimpleNamespace(currentData=lambda:"all")
    availability=Mock(side_effect=AssertionError("unneeded availability snapshot"))
    individual=Mock(side_effect=AssertionError("unneeded per-image availability"))
    scan=Mock(side_effect=AssertionError("unneeded workflow scan"))
    render=Mock()
    page=SimpleNamespace(
        dataset=SimpleNamespace(
            root=tmp_path,images=LengthOnlyImages(),index=None,
            storage_availability_by_path=availability,
            storage_availability=individual,
        ),
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:"complete",
        ),
        state_filter=state,record_filter=state,
        projection_filter=state,caption_filter=state,
        search=SimpleNamespace(text=lambda:""),
        batch_selected={"previous-selection"},page=7,filtered=["previous-result"],
        render_page=render,_readiness_cache={},
        _workflow_cache_current=Mock(),_start_workflow_filter_scan=scan,
    )

    DatasetPage.apply_filters(page,preserve_page=True)

    assert page.filtered==[]
    assert page.batch_selected==set()
    assert page.page==7
    render.assert_called_once_with()
    availability.assert_not_called()
    individual.assert_not_called()
    scan.assert_not_called()
    page._workflow_cache_current.assert_not_called()


def test_complete_stage_with_empty_backing_index_keeps_availability_projection(tmp_path):
    from core.library_storage import LibraryFileAvailability

    image=tmp_path/"indexed.png"
    state=SimpleNamespace(currentData=lambda:"all")
    availability=Mock(return_value={image:LibraryFileAvailability()})
    scan=Mock()
    dataset=SimpleNamespace(
        root=tmp_path,images=[image],
        index=SimpleNamespace(records_by_path=lambda:{}),
        storage_availability_by_path=availability,
    )
    page=SimpleNamespace(
        dataset=dataset,
        stage_tabs=SimpleNamespace(
            currentIndex=lambda:0,tabData=lambda _index:"complete",
        ),
        state_filter=state,record_filter=state,
        projection_filter=state,caption_filter=state,
        search=SimpleNamespace(text=lambda:""),
        batch_selected=set(),page=0,filtered=[],render_page=Mock(),
        _readiness_cache={},_workflow_cache_current=Mock(),
        _start_workflow_filter_scan=scan,
    )

    DatasetPage.apply_filters(page)

    assert page.filtered==[]
    availability.assert_called_once_with()
    scan.assert_not_called()


def test_no_record_stage_counts_use_catalog_length_without_iteration():
    class LengthOnlyImages:
        def __len__(self):
            return 20_000

        def __iter__(self):
            raise AssertionError("empty stage counts iterated the catalog")

    keys=("unprepared","partial","complete")
    labels={}
    tabs=SimpleNamespace(
        count=lambda:len(keys),tabData=lambda index:keys[index],
        setTabText=lambda index,text:labels.__setitem__(index,text),
    )
    page=SimpleNamespace(
        dataset=SimpleNamespace(images=LengthOnlyImages()),
        stage_tabs=tabs,_filter_records={},_readiness_cache={},
    )

    DatasetPage._update_stage_tab_counts(page)

    assert labels=={
        0:"Unprepared (20,000)",
        1:"Partially Prepared (0)",
        2:"Complete (0)",
    }


def test_empty_workflow_indexes_keep_current_context_and_memory_results(tmp_path):
    fingerprint=Mock(return_value="current-dataset-context")
    remembered={tmp_path/"synthetic.png":object()}
    page=SimpleNamespace(
        _workflow_index_managers=lambda:(),
        _readiness_context_fingerprint="previous-dataset-context",
        workflow_states=SimpleNamespace(context_fingerprint=fingerprint),
        _readiness_cache=dict(remembered),
    )

    assert DatasetPage._restore_persisted_workflow_states(page)=={}

    assert page._readiness_context_fingerprint=="current-dataset-context"
    assert page._readiness_cache==remembered
    fingerprint.assert_called_once_with()


def test_workflow_state_projection_survives_restart_without_file_probes(
    tmp_path,monkeypatch,
):
    image=tmp_path/"remembered.png"; image.write_bytes(b"image")
    image.with_suffix(".tags.json").write_text(
        '{"schema_version":6}',encoding="utf-8",
    )
    cache=tmp_path/"cache"; original=DatasetIndex(tmp_path,cache)
    original.put(image,["solo"])
    expected=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,issue_codes=(),
        score_components=(ImageWorkflowScoreComponent("facts",40.0,40.0),),
        score_issues=(
            ImageWorkflowScoreIssue(
                "projection_note","Projection note",0.0,"outputs","Review outputs",
            ),
        ),
        training_export_health_state="current",
    )
    original.record_workflow_states(
        {image:expected.to_cache_dict()},context_fingerprint="context-a",
    )

    restarted=DatasetIndex(tmp_path,cache)
    monkeypatch.setattr(
        "core.dataset_index._signature",
        lambda _path:(_ for _ in ()).throw(AssertionError("unexpected file probe")),
    )
    payloads=restarted.cached_workflow_states(context_fingerprint="context-a")

    assert ImageWorkflowState.from_cache_dict(payloads[image])==expected
    assert restarted.cached_workflow_states(context_fingerprint="context-b")=={}


def test_ten_thousand_workflow_projections_restore_quickly_after_restart(
    tmp_path,monkeypatch,
):
    cache=tmp_path/"cache"; index=DatasetIndex(tmp_path,cache)
    state=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,
    )
    state_json=json.dumps(
        state.to_cache_dict(),sort_keys=True,separators=(",",":"),
    )
    paths=[tmp_path/f"{number:05d}.png" for number in range(10_000)]
    with closing(index.connect()) as db,db:
        db.executemany(
            """INSERT INTO images(
                   path,image_size,image_mtime,caption_size,caption_mtime,
                   sidecar_size,sidecar_mtime,tags_json,tag_sources_json,
                   plain_language_json,error
               ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                (str(path),1,1,-1,-1,1,1,"[]","{}","[]","")
                for path in paths
            ),
        )
        db.executemany(
            """INSERT INTO image_workflow_states(
                   path,image_size,image_mtime,caption_size,caption_mtime,
                   sidecar_size,sidecar_mtime,context_fingerprint,state_json
               ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                (str(path),1,1,-1,-1,1,1,"context-a",state_json)
                for path in paths
            ),
        )

    monkeypatch.setattr(
        "core.dataset_index._signature",
        lambda _path:(_ for _ in ()).throw(AssertionError("unexpected file probe")),
    )
    started=perf_counter()
    restarted=DatasetIndex(tmp_path,cache)
    payloads=restarted.cached_workflow_states(context_fingerprint="context-a")
    restored=[ImageWorkflowState.from_cache_dict(value) for value in payloads.values()]
    elapsed=perf_counter()-started

    assert len(restored)==10_000
    assert all(value is not None and value.ready for value in restored)
    assert elapsed<2.0


def test_changed_indexed_signature_invalidates_only_that_workflow_projection(tmp_path):
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    first.write_bytes(b"first"); second.write_bytes(b"second")
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    state=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,
    )
    for image in (first,second):
        index.put(image,["solo"])
    index.record_workflow_states(
        {image:state.to_cache_dict() for image in (first,second)},
        context_fingerprint="context-a",
    )

    first.write_bytes(b"first changed outside the application")
    index.put(first,["solo"])

    restored=index.cached_workflow_states(context_fingerprint="context-a")
    assert set(restored)=={second}


def test_ingest_projection_validation_uses_timestamps_before_trusting_database(tmp_path):
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    first.write_bytes(b"first"); second.write_bytes(b"second")
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    state=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,
    )
    index.record_workflow_states(
        {image:state.to_cache_dict() for image in (first,second)},
        context_fingerprint="context-a",
    )

    first.write_bytes(b"changed outside the application")
    restored=index.validated_workflow_states(
        (first,second),context_fingerprint="context-a",
    )

    assert set(restored)=={second}


def test_workflow_projection_write_rejects_a_source_family_changed_during_assessment(tmp_path):
    image=tmp_path/"racing.png"; image.write_bytes(b"before")
    index=DatasetIndex(tmp_path,tmp_path/"cache")
    before=index.fingerprint(image)
    image.write_bytes(b"changed while classification was running")
    state=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,
    )

    recorded=index.record_workflow_states(
        {image:state.to_cache_dict()},context_fingerprint="context-a",
        expected_fingerprints={image:before},
    )

    assert recorded==set()
    assert index.validated_workflow_states(
        (image,),context_fingerprint="context-a",
    )=={}


def test_startup_validation_retires_changed_workflow_projection_before_publish(tmp_path):
    image=tmp_path/"changed.png"; image.write_bytes(b"image")
    manager=DatasetManager(); manager.inventory(tmp_path)
    manager.index.put(image,["solo"])
    state=ImageWorkflowState(
        key="reviewed",color="#16a34a",label="Complete",detail="Ready",
        score=100,ready=True,
    )
    manager.index.record_workflow_states(
        {image:state.to_cache_dict()},context_fingerprint="context-a",
    )
    image.with_suffix(".txt").write_text("external change",encoding="utf-8")

    restored=DatasetManager(); restored.restore_cached(tmp_path)
    restored.inventory(tmp_path)
    restored.validate_cached()

    assert restored.index.cached_workflow_states(
        context_fingerprint="context-a",
    )=={}


def test_schema_eight_upgrade_keeps_catalog_and_adds_workflow_projection(tmp_path):
    image=tmp_path/"existing.png"; image.write_bytes(b"image")
    cache=tmp_path/"cache"; original=DatasetIndex(tmp_path,cache)
    original.put(image,["solo"])
    with closing(original.connect()) as db,db:
        db.execute("DROP TABLE image_workflow_states")
        db.execute("UPDATE metadata SET value='8' WHERE key='schema_version'")

    migrated=DatasetIndex(tmp_path,cache)

    assert migrated.records_by_path()[image].tags==["solo"]
    with closing(migrated.connect()) as db:
        assert db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='image_workflow_states'"
        ).fetchone()==(1,)
