from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import pytest

from core import (
    AIEvidence,AppSettings,EvidenceQueryService,FederatedDatasetManager,
    ImageFindingDecisionService,ImageQuestionService,ImageRecord,
    LibraryImageIdentity,LibraryProfile,LibraryProfileRegistry,LibraryRole,
    MissingTagExceptionStore,MissingTagSearch,ReviewTaskDatabase,TagDatabase,
)
from core.annotation import CharacterAnnotation,ImageAnnotation
from core.generation_character_suggestions import (
    load_suggestion_sources,recheck_suggestion_sources,suggest_character_outfit_setup,
)


def _federated(tmp_path):
    personal_root=tmp_path/"personal"
    shared_root=tmp_path/"friends"
    personal_root.mkdir(); shared_root.mkdir()
    personal=LibraryProfile.create(
        "Personal Collection",personal_root,LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Friends Drive",shared_root,LibraryRole.CLOUD_SYNCED,
    )
    dataset=FederatedDatasetManager(
        LibraryProfileRegistry((personal,shared)),
        preferred_library_id=personal.stable_id,
    )
    return dataset,personal,shared


def test_federated_dataset_aggregates_peer_libraries_without_losing_identity(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_image=Path(personal.root)/"people"/"same.png"
    shared_image=Path(shared.root)/"references"/"same.png"
    personal_image.parent.mkdir(); shared_image.parent.mkdir()
    personal_image.write_bytes(b"personal")
    shared_image.write_bytes(b"shared")

    dataset.manager(personal.stable_id).inventory(personal.root)
    dataset.manager(shared.stable_id).inventory(shared.root)

    assert dataset.images==[personal_image,shared_image]
    assert dataset.all_images==[personal_image,shared_image]
    assert dataset.identity_for_path(personal_image)==LibraryImageIdentity(
        personal.stable_id,"people/same.png",
    )
    shared_identity=dataset.identity_for_path(shared_image)
    assert shared_identity==LibraryImageIdentity(
        shared.stable_id,"references/same.png",
    )
    assert dataset.path_for_identity(shared_identity)==shared_image
    assert dataset.root==Path(personal.root)
    assert dataset.roots==(Path(personal.root),Path(shared.root))


def test_federated_scope_filters_queries_without_removing_other_library_state(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_image=Path(personal.root)/"personal.png"
    shared_image=Path(shared.root)/"shared.png"
    personal_image.write_bytes(b"personal"); shared_image.write_bytes(b"shared")
    personal_manager=dataset.manager(personal.stable_id)
    shared_manager=dataset.manager(shared.stable_id)
    personal_manager.inventory(personal.root)
    shared_manager.inventory(shared.root)
    personal_manager.index.put(personal_image,["solo"])
    shared_manager.index.put(shared_image,["friends"])
    personal_manager.analyze(); shared_manager.analyze()

    dataset.set_scope((shared.stable_id,))

    assert dataset.images==[shared_image]
    assert dataset.all_images==[personal_image,shared_image]
    assert dataset.summary.images==1 and dataset.all_summary.images==2
    assert set(dataset.tag_counts)=={"friends"}
    assert [record.path for record in dataset.index.all_records()]==[str(shared_image)]
    assert dataset.manager(personal.stable_id).images==[personal_image]

    dataset.set_scope(())
    assert dataset.scope_library_ids==(personal.stable_id,shared.stable_id)
    assert set(dataset.tag_counts)=={"solo","friends"}


def _indexed_suggestion_federation(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    paths={}
    for profile in (personal,shared):
        path=Path(profile.root)/"same.png"
        path.write_bytes(b"synthetic image")
        annotation=ImageAnnotation(
            image=path.name,
            characters=[CharacterAnnotation(
                slot=1,character_id="selene",
                tags={"appearance":["silver hair"]},
            )],
        )
        path.with_suffix(".tags.json").write_text(
            json.dumps(annotation.to_dict()),encoding="utf-8",
        )
        manager=dataset.manager(profile.stable_id)
        manager.inventory(profile.root)
        manager.index.put(path,["Selene"])
        dataset.set_library_availability(profile.stable_id,"current")
        paths[profile.stable_id]=path
    return dataset,personal,shared,paths


def test_suggestion_stream_opens_only_checked_federated_library(tmp_path,monkeypatch):
    dataset,personal,shared,_paths=_indexed_suggestion_federation(tmp_path)
    unchecked=dataset.manager(shared.stable_id).index
    def unexpected(*_args,**_kwargs):
        pytest.fail("The unchecked library index was opened or decoded")
    monkeypatch.setattr(unchecked,"iter_records",unexpected)
    monkeypatch.setattr(unchecked,"all_records",unexpected)
    monkeypatch.setattr(unchecked,"connect",unexpected)
    monkeypatch.setattr(dataset.index,"all_records",unexpected)
    sources,capture=load_suggestion_sources(dataset,(personal.stable_id,))
    assert len(sources)==1 and sources[0].state=="current"
    assert sources[0].library_id==personal.stable_id
    assert capture.included_library_ids==(personal.stable_id,)
    recheck_suggestion_sources(dataset,capture)


def test_suggestion_stream_keeps_same_relative_name_in_two_libraries(tmp_path,monkeypatch):
    dataset,personal,shared,_paths=_indexed_suggestion_federation(tmp_path)
    unrelated=Path(shared.root)/"unrelated.png"
    unrelated.write_bytes(b"synthetic unrelated image")
    unrelated_sidecar=unrelated.with_suffix(".tags.json")
    unrelated_sidecar.write_text(
        json.dumps(ImageAnnotation(image=unrelated.name).to_dict()),encoding="utf-8",
    )
    dataset.manager(shared.stable_id).index.put(unrelated,["unrelated"])
    monkeypatch.setattr(dataset.index,"all_records",lambda: pytest.fail("full decode"))
    scope=(personal.stable_id,shared.stable_id)
    sources,capture=load_suggestion_sources(dataset,scope)
    assert len(sources)==3
    assert {source.library_id for source in sources}==set(scope)
    assert len({source.image_id for source in sources})==3
    report=suggest_character_outfit_setup(
        "character","selene",sources,included_library_ids=scope,
    )
    assert report.eligible_images==2
    assert any(row.text=="silver hair" and row.supporting_images==2
               for row in report.suggestions)
    recheck_suggestion_sources(dataset,capture)
    # A nonmatching image is still a frozen scoped row.
    unrelated_sidecar.write_text(
        json.dumps(ImageAnnotation(
            image=unrelated.name,plain_language=["new detail"],
        ).to_dict()),encoding="utf-8",
    )
    with pytest.raises(ValueError,match="Image Knowledge changed"):
        recheck_suggestion_sources(dataset,capture)


def test_suggestion_stream_stops_before_next_federated_library(tmp_path,monkeypatch):
    dataset,personal,shared,_paths=_indexed_suggestion_federation(tmp_path)
    later=dataset.manager(shared.stable_id).index
    monkeypatch.setattr(later,"iter_records",
                        lambda **_kwargs: pytest.fail("later library decoded"))
    stopped=[False]
    with pytest.raises(InterruptedError):
        load_suggestion_sources(
            dataset,(personal.stable_id,shared.stable_id),
            should_cancel=lambda: stopped[0],
            progress=lambda position,_total: stopped.__setitem__(0,position>=1),
        )
    assert stopped[0]


def test_suggestion_stream_closes_local_cursor_when_scope_limit_stops(tmp_path,monkeypatch):
    dataset,personal,shared,_paths=_indexed_suggestion_federation(tmp_path)
    local=dataset.manager(shared.stable_id).index
    original=local.iter_records
    closed=[]

    def tracked_stream(**kwargs):
        try:
            yield from original(**kwargs)
        finally:
            closed.append(True)

    monkeypatch.setattr(local,"iter_records",tracked_stream)
    with pytest.raises(ValueError,match="bounded analysis limit"):
        load_suggestion_sources(dataset,(personal.stable_id,shared.stable_id),max_images=1)
    assert closed==[True]


def test_federated_selected_stream_rejects_invalid_scope_without_broadening(tmp_path):
    dataset,personal,shared,paths=_indexed_suggestion_federation(tmp_path)
    assert list(dataset.index.iter_records_for_libraries(()))==[]
    empty=dataset.index.connect_for_libraries(())
    assert empty.connections=={}
    with pytest.raises(ValueError,match="outside the selected library scope"):
        dataset.index.get_if_fresh(paths[personal.stable_id],empty)
    assert dataset.index.evidence_snapshot_token_for_libraries(())==("federated",())
    with pytest.raises(ValueError,match="scope changed"):
        dataset.index.iter_records_for_libraries(("not-in-scope",))
    dataset.set_scope((personal.stable_id,))
    with pytest.raises(ValueError,match="scope changed"):
        dataset.index.connect_for_libraries((shared.stable_id,))


def test_editing_a_library_root_clears_only_that_roots_cached_state(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_manager=dataset.manager(personal.stable_id)
    shared_manager=dataset.manager(shared.stable_id)
    personal_manager.root=Path(personal.root); personal_manager.images=[Path(personal.root)/"old.png"]
    shared_manager.root=Path(shared.root); shared_manager.images=[Path(shared.root)/"kept.png"]
    changed_root=tmp_path/"personal-new"; changed_root.mkdir()
    changed=personal.with_changes(root=str(changed_root))

    dataset.configure(LibraryProfileRegistry((changed,shared)))

    assert dataset.manager(personal.stable_id) is personal_manager
    assert personal_manager.root is None and personal_manager.images==[]
    assert shared_manager.images==[Path(shared.root)/"kept.png"]
    assert dataset.library_availability(personal.stable_id)=="not_loaded"


def test_federated_index_routes_updates_and_connections_to_owning_library(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_image=Path(personal.root)/"personal.png"
    shared_image=Path(shared.root)/"shared.png"
    personal_image.write_bytes(b"personal"); shared_image.write_bytes(b"shared")
    dataset.manager(personal.stable_id).inventory(personal.root)
    dataset.manager(shared.stable_id).inventory(shared.root)

    connections=dataset.index.connect()
    try:
        dataset.index.put(personal_image,["solo"],db=connections)
        dataset.index.put(shared_image,["group"],db=connections)
        connections.commit()
        assert dataset.index.get_if_fresh(personal_image,connections).tags==["solo"]
        assert dataset.index.get_if_fresh(shared_image,connections).tags==["group"]
    finally:
        connections.close()

    personal_records=dataset.manager(personal.stable_id).index.records_by_path()
    shared_records=dataset.manager(shared.stable_id).index.records_by_path()
    assert set(personal_records)=={personal_image}
    assert set(shared_records)=={shared_image}


def test_bulk_storage_snapshot_preserves_exact_scoped_availability(tmp_path,monkeypatch):
    from core.library_storage import LibraryFileAvailability,LibraryFileState

    dataset,personal,shared=_federated(tmp_path)
    paths=[Path(personal.root)/f"image-{index}.png" for index in range(5)]
    manager=dataset.manager(personal.stable_id); manager.images=paths
    manager.storage_states={
        paths[1]:LibraryFileAvailability(),
        paths[2]:LibraryFileAvailability(LibraryFileState.READ_ONLY,writable=False),
        paths[3]:LibraryFileAvailability(LibraryFileState.ONLINE_ONLY,readable=False,writable=False),
        paths[4]:LibraryFileAvailability(LibraryFileState.CONFLICT,writable=False),
    }
    dataset.manager(shared.stable_id).images=[Path(shared.root)/"excluded.png"]
    dataset.set_library_availability(shared.stable_id,"current")
    dataset.set_scope((personal.stable_id,))
    for state in ("current","validated_checking","validated_cancelled","unavailable","not_loaded"):
        dataset.set_library_availability(personal.stable_id,state)
        expected={path:dataset.storage_availability(path) for path in paths}
        with monkeypatch.context() as patch:
            patch.setattr(dataset,"_library_id_for_path",lambda _path:(_ for _ in ()).throw(
                AssertionError("bulk inventory must not resolve each path's owner"),
            ))
            actual=dataset.storage_availability_by_path()
        assert actual==expected
        assert set(actual)==set(paths)
        assert not actual[paths[3]].readable
        assert not actual[paths[2]].ready_for_write
        assert not actual[paths[4]].ready_for_write
        if state in {"validated_checking","validated_cancelled"}:
            assert not actual[paths[0]].readable  # Unknown startup entries remain held.
            assert actual[paths[1]].readable and not actual[paths[1]].ready_for_write
        if state not in {"current","validated_checking","validated_cancelled"}:
            assert not any(value.readable for value in actual.values())


def test_overlapping_roots_cannot_create_conflicting_bulk_storage_owners(tmp_path):
    for nested in (False,True):
        first=LibraryProfile.create("First",tmp_path/"root",LibraryRole.LOCAL_ONLY)
        second=LibraryProfile.create(
            "Second",tmp_path/"root"/"nested" if nested else tmp_path/"root",
            LibraryRole.CLOUD_SYNCED,
        )
        dataset=FederatedDatasetManager(LibraryProfileRegistry((first,second)))
        assert tuple(dataset.scoped_profile_managers())==()
        assert dataset.storage_availability_by_path()=={}
        assert not dataset.storage_availability(tmp_path/"root"/"nested"/"image.png").readable


def test_federated_evidence_cache_invalidates_after_saved_image_ignore(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("legs on head",category="uncategorized")
    dataset.knowledge=knowledge
    personal_image=Path(personal.root)/"ignored.png"
    shared_image=Path(shared.root)/"retained.png"
    personal_image.write_bytes(b"personal")
    shared_image.write_bytes(b"shared")
    for profile,image in ((personal,personal_image),(shared,shared_image)):
        manager=dataset.manager(profile.stable_id)
        manager.inventory(profile.root)
        record=ImageRecord(image)
        record.annotation.ai_evidence=[AIEvidence(
            model_id="example/tagger",kind="sdxl_tags",
            tags=[{"tag":"legs on head","confidence":.9}],
        )]
        dataset.cache_managed_record(image,record)

    query=EvidenceQueryService()
    assert query.query(
        dataset.index,(("legs on head",),),True,
    )==(str(personal_image),str(shared_image))
    initial_token=dataset.index.evidence_snapshot_token()

    ignored=ImageRecord(personal_image)
    ignored.annotation.ai_evidence=[AIEvidence(
        model_id="example/tagger",kind="sdxl_tags",
        tags=[{"tag":"legs on head","confidence":.9}],
    )]
    assert ImageFindingDecisionService(
        ignored.annotation,knowledge=knowledge,
    ).ignore_for_image(tags=("legs on head",))
    dataset.cache_managed_record(personal_image,ignored)

    assert ignored.annotation.ai_evidence[0].tags==[
        {"tag":"legs on head","confidence":.9},
    ]
    assert ignored.annotation.source["rejected_tags"]==["legs on head"]
    assert dataset.index.evidence_snapshot_token()!=initial_token
    assert query.query(
        dataset.index,(("legs on head",),),True,
    )==(str(shared_image),)

    dataset.set_scope((personal.stable_id,))
    assert query.query(
        dataset.index,(("legs on head",),),True,
    )==()


def test_settings_persist_all_library_scope_and_drop_removed_ids(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    settings=AppSettings()
    registry=dataset.registry
    settings.set_library_registry(
        registry,active_library_id=personal.stable_id,
    )
    settings.library_scope_ids=[shared.stable_id]
    path=tmp_path/"settings.json"

    settings.save(path)
    restored=AppSettings.load(path)

    assert restored.active_library_id==personal.stable_id
    assert restored.library_scope_ids==[shared.stable_id]
    restored.set_library_registry(
        LibraryProfileRegistry((personal,)),active_library_id=personal.stable_id,
    )
    assert restored.library_scope_ids==[]


def test_same_relative_path_exceptions_remain_separate_between_libraries(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_image=Path(personal.root)/"same.png"
    shared_image=Path(shared.root)/"same.png"
    search=MissingTagSearch("solo")
    store=MissingTagExceptionStore(tmp_path/"exceptions.json")

    store.hide(search,[personal_image],personal.root,personal.stable_id)

    assert store.hidden(search,personal_image,personal.root,personal.stable_id)
    assert not store.hidden(search,shared_image,shared.root,shared.stable_id)


def test_legacy_relative_exceptions_bind_only_to_prior_default_library(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    personal_image=Path(personal.root)/"same.png"
    shared_image=Path(shared.root)/"same.png"
    search=MissingTagSearch("solo")
    exception_path=tmp_path/"exceptions.json"
    exception_path.write_text(json.dumps({
        "schema_version":1,
        "search_exceptions":{search.key:["same.png"]},
    }),encoding="utf-8")
    store=MissingTagExceptionStore(exception_path)

    assert store.bind_legacy_library(personal.stable_id)==1
    assert store.hidden(search,personal_image,personal.root,personal.stable_id)
    assert not store.hidden(search,shared_image,shared.root,shared.stable_id)
    assert store.bind_legacy_library(personal.stable_id)==0


def test_review_questions_keep_stable_library_identity_for_duplicate_names(tmp_path):
    dataset,personal,shared=_federated(tmp_path)
    tasks=ReviewTaskDatabase(tmp_path/"reviews.json")
    for profile in (personal,shared):
        image=Path(profile.root)/"same.png"
        image.write_bytes(b"image")
        image.with_suffix(".txt").write_text("solo",encoding="utf-8")
        service=ImageQuestionService(
            Path(profile.root),inspect_metadata=False,
            cache_path=tmp_path/"question-cache.json",
            library_id=profile.stable_id,
        )
        service.queue_for_images([image],tasks)

    questions=[
        task for task in tasks.tasks.values()
        if task.task_type=="image_question"
    ]
    assert len(questions)==2
    assert {task.details["library_id"] for task in questions}=={
        personal.stable_id,shared.stable_id,
    }
    assert all(
        task.details["relative_image_path"]=="same.png"
        for task in questions
    )


def test_four_library_ten_thousand_image_catalog_queries_stay_bounded(tmp_path):
    profiles=[]
    for number,role in enumerate((
        LibraryRole.LOCAL_ONLY,LibraryRole.CLOUD_SYNCED,
        LibraryRole.NETWORK_SHARED,LibraryRole.REMOVABLE_ARCHIVE,
    ),1):
        root=tmp_path/f"library-{number}"; root.mkdir()
        profiles.append(LibraryProfile.create(f"Library {number}",root,role))
    dataset=FederatedDatasetManager(LibraryProfileRegistry(profiles))
    for profile in profiles:
        manager=dataset.manager(profile.stable_id)
        manager.root=Path(profile.root)
        manager.images=[
            Path(profile.root)/f"group-{index%25}"/f"image-{index}.png"
            for index in range(2500)
        ]
        manager.summary.images=len(manager.images)

    started=perf_counter()
    images=dataset.images
    records=[dataset.identity_for_path(path) for path in images]
    elapsed=perf_counter()-started

    assert len(images)==10_000
    assert len(set(item.key for item in records if item is not None))==10_000
    assert elapsed<0.75
    dataset.set_scope((profiles[1].stable_id,profiles[3].stable_id))
    assert len(dataset.images)==5_000
