from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


def test_move_refresh_queues_only_affected_included_libraries(tmp_path):
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole
    from qt_app.main_window import TagManagerWindow

    profiles=[LibraryProfile.create(name,tmp_path/name,LibraryRole.LOCAL_ONLY)
              for name in ("source","destination","unrelated")]
    for p in profiles:
        Path(p.root).mkdir()
    registry=LibraryProfileRegistry(profiles)
    paths=(Path(profiles[0].root)/"old.png",Path(profiles[1].root)/"new.png")
    dataset=SimpleNamespace(
        configure=Mock(),scope_library_ids=tuple(p.stable_id for p in profiles),
        scoped_profile_managers=lambda:[],
    )
    shell=SimpleNamespace(
        _scan_thread=None,
        settings=SimpleNamespace(
            library_registry=lambda:registry,active_library_id=profiles[0].stable_id,
            library_scope_ids=dataset.scope_library_ids,problems_directory="",
        ),
        state=SimpleNamespace(dataset=dataset,begin_long_operation=Mock(return_value=(True,""))),
        _refresh_library_scope_label=Mock(),_update_recommended=Mock(),
        _start_next_library_refresh=Mock(),
    )
    TagManagerWindow.refresh_library(shell,changed_paths=paths)
    assert shell._library_refresh_queue==[p.stable_id for p in profiles[:2]]
    assert shell._library_refresh_paths_by_id=={
        profiles[0].stable_id:[paths[0]],profiles[1].stable_id:[paths[1]],
    }
    assert shell._library_refresh_kind=="move"
    assert not shell._library_refresh_run_automatic_ai
    shell._start_next_library_refresh.assert_called_once()


@pytest.mark.parametrize("thread_running", [True, False])
def test_move_during_running_or_finishing_refresh_retains_union_for_followup(tmp_path, thread_running):
    from qt_app.main_window import TagManagerWindow
    shell=SimpleNamespace(_scan_thread=SimpleNamespace(isRunning=lambda:thread_running))
    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    TagManagerWindow.refresh_library(shell,changed_paths=(first,))
    TagManagerWindow.refresh_library(shell,changed_paths=(first,second))
    assert shell._pending_move_refresh_paths=={first,second}


@pytest.mark.parametrize("outcome",["complete","cancelled","failed"])
def test_pending_move_refresh_resumes_after_each_scan_outcome(outcome):
    from qt_app.main_window import TagManagerWindow
    shell=SimpleNamespace(
        state=SimpleNamespace(dataset=SimpleNamespace(summary=None,images=[])),
        _library_refresh_cancelled=outcome=="cancelled",
        _library_refresh_failures=[("synthetic","failure")] if outcome=="failed" else [],
        _scan_cancelled=Mock(),_scan_failed=Mock(),_scan_complete=Mock(),
        _resume_pending_move_refresh=Mock(),
    )
    TagManagerWindow._finish_federated_refresh(shell)
    shell._resume_pending_move_refresh.assert_called_once()


def test_move_worker_initializes_and_reads_only_arrived_family(monkeypatch,tmp_path):
    from core.dataset_manager import DatasetManager
    from core.image_authority_initialization import ImageAuthorityInitializationService
    from qt_app.workers import DatasetRefreshWorker

    images=[tmp_path/f"synthetic-{i}.png" for i in range(100)]
    for image in images:
        image.write_bytes(b"synthetic-image")
    settings=SimpleNamespace(auto_import_source_evidence=False)
    manager=DatasetManager()
    initialized=[]; analyzed=[]
    original=ImageAuthorityInitializationService.initialize_many
    def initialize(service,paths,**kwargs):
        paths=list(paths); initialized.extend(paths)
        return original(service,paths,**kwargs)
    monkeypatch.setattr(ImageAuthorityInitializationService,"initialize_many",initialize)
    analyze=manager.analyze
    def record_analyze(paths,**kwargs):
        paths=list(paths); analyzed.extend(paths)
        return analyze(paths,**kwargs)
    monkeypatch.setattr(manager,"analyze",record_analyze)
    worker=DatasetRefreshWorker(
        manager,tmp_path,True,settings=settings,run_automatic_ai=False,
        changed_paths=(tmp_path/"departed.png",images[0]),
    )
    failures=[]; completed=[]
    worker.failed.connect(failures.append); worker.complete.connect(completed.append)
    worker.run()
    assert failures==[]
    assert len(completed)==1
    assert initialized==analyzed==[images[0]]
    assert manager.summary.images==100
    assert not any(image.with_suffix(".tags.json").exists() for image in images[1:])
    assert manager.index.metadata("managed_image_rules_fingerprint","")==""


def test_move_worker_preserves_unrelated_cached_rows_and_counts(monkeypatch,tmp_path):
    from core.dataset_manager import DatasetManager
    from core.image_record import ImageRecord
    from qt_app.workers import DatasetRefreshWorker

    image=tmp_path/"existing.png"; image.write_bytes(b"synthetic-image")
    record=ImageRecord(image,auto_load=False); record.loaded=True
    record.annotation.sdxl_tags=["portrait"]
    record.modified=True; record.save_sidecar(force=True)
    manager=DatasetManager(); settings=SimpleNamespace(auto_import_source_evidence=False)
    warm=DatasetRefreshWorker(manager,tmp_path,True,settings=settings,run_automatic_ai=False)
    failures=[]; warm.failed.connect(failures.append); warm.run()
    assert failures==[]
    before=manager.index.cached_record(image)
    prior_counts=dict(manager.tag_counts)
    new_image=tmp_path/"arrived.png"; new_image.write_bytes(b"synthetic-new")
    worker=DatasetRefreshWorker(
        manager,tmp_path,True,settings=settings,run_automatic_ai=False,
        changed_paths=(new_image,),
    )
    worker.failed.connect(failures.append); worker.run()
    assert failures==[]
    assert manager.index.cached_record(image)==before
    assert manager.validated_records[image]==before
    assert manager.tag_counts==prior_counts
    assert manager.summary.indexed==manager.summary.images==2


def test_move_inventory_does_not_restart_dataset_before_terminal_result():
    from qt_app.main_window import TagManagerWindow
    shell=SimpleNamespace(
        _library_refresh_kind="move",_library_refresh_current=None,
        _scan_cached_ready=True,dataset_page=SimpleNamespace(set_dataset=Mock()),
    )
    TagManagerWindow._inventory_ready(shell,None)
    shell.dataset_page.set_dataset.assert_not_called()


def test_scoped_inventory_reuses_ten_thousand_rows_without_image_reads():
    from core.dataset_index import CachedImageRecord
    from core.dataset_manager import DatasetManager,DatasetSummary
    images=[Path(f"synthetic-library/{i}.png") for i in range(10_000)]
    records={image:CachedImageRecord(str(image),False,True,["portrait"],"")
             for image in images}
    index=SimpleNamespace(records_by_path=Mock(return_value=records))
    manager=DatasetManager(images=images,index=index,summary=DatasetSummary(images=10_000))
    manager.reuse_unchanged_cached({images[0]},previously_validated=records)
    assert manager.summary.indexed==9_999
    assert manager.tag_counts=={"portrait":9_999}
    assert len(manager.validated_records)==9_999
    index.records_by_path.assert_called_once_with()


def test_ingest_move_completion_publishes_exact_scope_once(tmp_path):
    from qt_app.ingest_page import IngestPage
    source=tmp_path/"old.png"; destination=tmp_path/"new.png"
    page=SimpleNamespace(
        _batch_completion_context="",_batch_paths=[source],_state_cache={},
        state=SimpleNamespace(finish_long_operation=Mock()),
        batch_actions=Mock(),refresh_button=Mock(),_finish_preparation_editor=lambda:None,
        batch_progress=Mock(),cancel_batch_button=Mock(),
        images=[source],selected={source},current_path=None,
        library_changed=Mock(),library_paths_changed=Mock(),
        _set_move_undo_available=Mock(),render_page=Mock(),selected_paths=lambda:[],
        batch_summary=Mock(),_notify_background_work_finished=Mock(),
    )
    IngestPage._batch_complete(page,{
        "moved":[str(source)],"move_destinations":[str(destination)],"processed":1,
    })
    assert page.images==[] and page.selected==set()
    page.library_changed.emit.assert_not_called()
    page.library_paths_changed.emit.assert_called_once_with(tuple(sorted((source,destination),key=str)))


def test_completed_library_move_exposes_only_recorded_destinations(tmp_path):
    from core.edit_service import MoveRecord
    from qt_app.ingest_page import IngestPage,_organization_result
    source=tmp_path/"incoming.png"; destination=tmp_path/"library.png"
    other=tmp_path/"unrelated.png"
    destination.write_bytes(b"synthetic image")
    record=MoveRecord([{"from":str(source),"to":str(destination),"sha256":"0"*64}],
                      "synthetic move","",operation_id="exact-one",group_id="exact-batch")
    result={**_organization_result("exact-batch",[record]),
            "moved":[str(source)],"move_destinations":[str(destination),str(other)],"processed":1}
    page=SimpleNamespace(
        _batch_completion_context="move_to_library",_batch_paths=[source],_state_cache={},
        state=SimpleNamespace(finish_long_operation=Mock()),
        batch_actions=Mock(),refresh_button=Mock(),_finish_preparation_editor=lambda:None,
        batch_progress=Mock(),cancel_batch_button=Mock(),
        images=[source],selected={source},current_path=None,
        library_changed=Mock(),library_paths_changed=Mock(),
        _set_move_undo_available=Mock(),render_page=Mock(),selected_paths=lambda:[],
        batch_summary=Mock(),_notify_background_work_finished=Mock(),
        open_dataset_image=Mock(),_completed_library_paths=(),
    )
    IngestPage._batch_complete(page,result)
    assert page._completed_library_paths==(destination,)
    IngestPage._view_completed_library_image(page)
    page.open_dataset_image.emit.assert_called_once_with(str(destination))
    assert other not in page._completed_library_paths


def test_completed_library_handoff_is_removed_by_recovery_or_newer_result(tmp_path):
    from qt_app.ingest_page import IngestPage
    destination=tmp_path/"library.png";destination.write_bytes(b"synthetic image")
    page=SimpleNamespace(_completed_library_paths=(destination,),_batch_task=None,
                         _organization_scope=SimpleNamespace(recovery_operation_id="held"),
                         open_dataset_image=Mock())
    IngestPage._view_completed_library_image(page)
    page.open_dataset_image.emit.assert_not_called()


def test_completed_library_handoff_waits_for_included_dataset_authority(monkeypatch,tmp_path):
    from qt_app import main_window
    path=tmp_path/"library.png";path.write_bytes(b"synthetic image")
    messages=[]
    monkeypatch.setattr(main_window.QMessageBox,"information",
                        lambda _owner,title,_body:messages.append(title))
    identity=SimpleNamespace(library_id="included")
    dataset=SimpleNamespace(images=[path],scope_library_ids=("included",),
                            identity_for_path=lambda _path:identity)
    opened=Mock()
    status=SimpleNamespace(showMessage=Mock())
    shell=SimpleNamespace(_library_scan_active=True,state=SimpleNamespace(dataset=dataset),
                          _pending_completed_dataset_image=None,statusBar=lambda:status,
                          open_dataset_image=opened,
                          open_completed_dataset_image=lambda value:
                              main_window.TagManagerWindow.open_completed_dataset_image(shell,value))
    assert main_window.TagManagerWindow.open_completed_dataset_image(shell,str(path)) is True
    opened.assert_not_called()
    assert shell._pending_completed_dataset_image==path
    assert "when the library check finishes" in status.showMessage.call_args.args[0]
    shell._library_scan_active=False
    main_window.TagManagerWindow._finish_pending_completed_dataset_handoff(shell)
    opened.assert_called_once_with(str(path))
    assert shell._pending_completed_dataset_image is None
    dataset.scope_library_ids=("other",)
    opened.reset_mock()
    assert main_window.TagManagerWindow.open_completed_dataset_image(shell,str(path)) is False
    opened.assert_not_called()
    assert messages==["Moved image not yet in Dataset"]
