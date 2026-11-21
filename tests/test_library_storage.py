from __future__ import annotations

from pathlib import Path
from types import MethodType,SimpleNamespace

import pytest

from core import (
    CharacterDatabase,DatasetManager,FederatedDatasetManager,ImageRecord,IngestImportPlanningService,
    LibraryFileState,LibraryMovePlanningService,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,LibraryStorageInspector,MoveHistoryService,
    VerifiedTransferEngine,
    WINDOWS_FILE_ATTRIBUTE_OFFLINE,WINDOWS_FILE_ATTRIBUTE_PINNED,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN,
)


def _image(root: Path,name: str="image.png") -> Path:
    root.mkdir(parents=True,exist_ok=True)
    image=root/name
    image.write_bytes(b"synthetic image bytes")
    return image


@pytest.mark.parametrize("attribute",(
    WINDOWS_FILE_ATTRIBUTE_OFFLINE,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,
))
def test_windows_remote_content_attributes_hold_image_without_opening_bytes(
    tmp_path,attribute,
):
    image=_image(tmp_path)
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:attribute if path==image else 0,
    )

    availability=inspector.inspect_image(image)

    assert availability.state is LibraryFileState.ONLINE_ONLY
    assert not availability.readable and not availability.writable
    assert "sync provider" in availability.recovery


def test_inventory_uses_directory_enumeration_for_recall_on_open(monkeypatch,tmp_path):
    image=_image(tmp_path)

    class _Entry:
        name=image.name
        path=str(image)

        @staticmethod
        def stat(*,follow_symlinks):
            assert not follow_symlinks
            return SimpleNamespace(
                st_file_attributes=WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN,
            )

    class _Entries(list):
        def __enter__(self): return self
        def __exit__(self,*_args): return False

    monkeypatch.setattr(
        "core.library_storage.os.scandir",lambda _parent:_Entries((_Entry(),)),
    )

    availability=LibraryStorageInspector().inspect_images((image,))[image]

    assert availability.state is LibraryFileState.ONLINE_ONLY


def test_inventory_reuses_enumerated_family_stats_without_path_reprobes(
    monkeypatch,tmp_path,
):
    image=_image(tmp_path)
    image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    original=Path.stat; calls=[]

    def counted(path,*args,**kwargs):
        if path.parent==tmp_path:
            calls.append(path.name)
        return original(path,*args,**kwargs)

    monkeypatch.setattr(Path,"stat",counted)
    availability=LibraryStorageInspector().inspect_images((image,))[image]

    assert availability.state is LibraryFileState.AVAILABLE
    assert calls==[]


def test_available_offline_cloud_family_remains_ready_for_ordinary_work(tmp_path):
    image=_image(tmp_path/"cloud")
    image.with_suffix(".tags.json").write_text("{}",encoding="utf-8")
    destination=tmp_path/"destination"; destination.mkdir()
    inspector=LibraryStorageInspector(
        attribute_reader=lambda _path:WINDOWS_FILE_ATTRIBUTE_PINNED,
    )

    availability=inspector.inspect_image(image)
    transfer=VerifiedTransferEngine(inspector).preview(
        image,destination,force_copy=True,
    )

    assert availability.state is LibraryFileState.AVAILABLE
    assert availability.readable and availability.ready_for_write
    assert transfer.ready


def test_cloud_conflict_artifacts_hold_original_and_conflict_copy(tmp_path):
    original=_image(tmp_path,"portrait.png")
    conflict=_image(tmp_path,"portrait (Sam's conflicted copy 2026-08-02).png")
    sidecar=tmp_path/"portrait.tags (conflicted copy 2026-08-02).json"
    sidecar.write_text("{}",encoding="utf-8")
    inspector=LibraryStorageInspector()

    states=inspector.inspect_images((original,conflict),detect_conflicts=True)

    assert states[original].state is LibraryFileState.CONFLICT
    assert set(states[original].conflict_paths)=={conflict,sidecar}
    assert states[conflict].state is LibraryFileState.CONFLICT
    assert states[original].readable and not states[original].writable


def test_read_only_family_can_be_copied_but_not_moved(tmp_path):
    image=_image(tmp_path/"source")
    destination=tmp_path/"destination"; destination.mkdir()
    inspector=LibraryStorageInspector(access_checker=lambda _path,_mode:False)

    availability=inspector.inspect_image(image)
    copy_plan=VerifiedTransferEngine(inspector).preview(
        image,destination,force_copy=True,preserve_source=True,
    )
    move_plan=VerifiedTransferEngine(inspector).preview(
        image,destination,force_copy=True,
    )

    assert availability.state is LibraryFileState.READ_ONLY
    assert availability.readable and not availability.writable
    assert copy_plan.ready
    assert not move_plan.ready and "Read-only" in " ".join(move_plan.errors)


def test_dataset_inventory_keeps_cached_online_only_image_without_analyzing_it(tmp_path):
    image=_image(tmp_path)
    first=DatasetManager()
    first.inventory(tmp_path)
    first.index.put(image,["remembered"])

    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        if path==image else 0,
    )
    restored=DatasetManager(
        storage_role="cloud_synced",storage_inspector=inspector,
    )
    summary=restored.inventory(tmp_path)
    restored.analyze()

    assert restored.images==[image]
    assert restored.readable_images==[] and restored.writable_images==[]
    assert summary.online_only==1
    assert restored.tag_counts=={"remembered":1}
    assert image in restored.indexed_images
    assert image not in restored.validated_records
    assert image not in restored.changed_images


def test_transfer_preview_blocks_remote_content_before_hash_or_mutation(tmp_path):
    image=_image(tmp_path/"source")
    destination=tmp_path/"destination"
    destination.mkdir()
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_OFFLINE
        if path==image else 0,
    )
    engine=VerifiedTransferEngine(inspector)

    preview=engine.preview(image,destination)

    assert not preview.ready
    assert "Online-only" in " ".join(preview.errors)
    assert image.exists() and not any(destination.iterdir())


def test_transfer_revalidation_holds_conflict_created_after_preview(tmp_path):
    image=_image(tmp_path/"source")
    destination=tmp_path/"destination"
    destination.mkdir()
    engine=VerifiedTransferEngine()
    preview=engine.preview(image,destination,force_copy=True)
    assert preview.ready

    conflict=_image(
        image.parent,"image.sync-conflict-20260802-120000-device.png",
    )

    with pytest.raises(OSError,match="Sync conflict held"):
        engine.prepare_hashes(preview)
    assert image.exists() and conflict.exists() and not any(destination.iterdir())


def test_placeholder_reconnect_becomes_readable_only_after_new_inventory(tmp_path):
    image=_image(tmp_path)
    attributes={image:WINDOWS_FILE_ATTRIBUTE_OFFLINE}
    manager=DatasetManager(
        storage_role="cloud_synced",
        storage_inspector=LibraryStorageInspector(
            attribute_reader=lambda path:attributes.get(path,0),
        ),
    )

    manager.inventory(tmp_path)
    assert manager.storage_availability(image).state is LibraryFileState.ONLINE_ONLY

    attributes[image]=0
    assert manager.storage_availability(image).state is LibraryFileState.ONLINE_ONLY
    manager.inventory(tmp_path)

    assert manager.storage_availability(image).state is LibraryFileState.AVAILABLE
    assert manager.readable_images==[image] and manager.writable_images==[image]


@pytest.mark.parametrize("runtime_state",("checking","cancelled","saved_unverified"))
def test_federated_catalog_never_reads_library_until_current(
    tmp_path,runtime_state,
):
    image=_image(tmp_path)
    profile=LibraryProfile.create("Cloud",tmp_path,LibraryRole.CLOUD_SYNCED)
    dataset=FederatedDatasetManager(LibraryProfileRegistry((profile,)))
    manager=dataset.manager(profile.stable_id)
    manager.root=tmp_path; manager.images=[image]
    dataset.set_library_availability(profile.stable_id,runtime_state)

    assert dataset.images==[image]
    assert dataset.readable_images==[] and dataset.writable_images==[]
    assert not dataset.storage_availability(image).readable

    dataset.set_library_availability(profile.stable_id,"current")
    assert dataset.readable_images==[image] and dataset.writable_images==[image]


def test_completed_inventory_releases_browsing_but_holds_writes_until_startup_finishes(tmp_path):
    from unittest.mock import Mock,patch
    from qt_app.main_window import TagManagerWindow

    image=_image(tmp_path)
    profile=LibraryProfile.create("Remembered",tmp_path,LibraryRole.LOCAL_ONLY)
    dataset=FederatedDatasetManager(LibraryProfileRegistry((profile,)))
    manager=dataset.manager(profile.stable_id)
    summary=manager.inventory(tmp_path)
    dataset.set_library_availability(profile.stable_id,"saved_checking")
    window=SimpleNamespace(
        _library_refresh_current=profile,
        state=SimpleNamespace(dataset=dataset),
        _scan_cached_ready=True,
        dashboard=SimpleNamespace(clear_overview=Mock()),
        progress=Mock(),
    )

    with patch("qt_app.main_window.set_progress_bar"):
        TagManagerWindow._inventory_ready(window,summary)

    assert dataset.library_availability(profile.stable_id)=="validated_checking"
    availability=dataset.storage_availability(image)
    assert availability.readable and not availability.ready_for_write
    assert "startup" in availability.detail.casefold()
    window.dashboard.clear_overview.assert_not_called()


@pytest.mark.parametrize("validated",(False,True))
def test_cancelled_library_preserves_only_verified_browsing(tmp_path,validated):
    from qt_app.main_window import TagManagerWindow

    image=_image(tmp_path)
    profile=LibraryProfile.create("Synthetic",tmp_path,LibraryRole.LOCAL_ONLY)
    dataset=FederatedDatasetManager(LibraryProfileRegistry((profile,)))
    manager=dataset.manager(profile.stable_id)
    manager.inventory(tmp_path)
    dataset.set_library_availability(
        profile.stable_id,"validated_checking" if validated else "saved_checking",
    )
    window=SimpleNamespace(
        _library_refresh_current=profile,state=SimpleNamespace(dataset=dataset),
        _library_refresh_queue=[profile],
    )
    TagManagerWindow._library_member_cancelled(window,None)

    assert dataset.library_availability(profile.stable_id)==(
        "validated_cancelled" if validated else "cancelled"
    )
    assert dataset.readable_images==([image] if validated else [])
    assert dataset.writable_images==[]
    assert not dataset.storage_availability(image).ready_for_write
    assert window._library_refresh_queue==[] and window._library_refresh_cancelled
    if validated:
        assert "Resume" in dataset.storage_availability(image).recovery
        # An image without inventory proof cannot become readable after Cancel.
        manager.images.append(tmp_path/"unverified.png")
        assert dataset.readable_images==[image]


def test_library_cancel_does_not_schedule_new_classification(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from unittest.mock import Mock
    from PySide6.QtWidgets import QApplication
    from qt_app.main_window import TagManagerWindow

    app=QApplication.instance() or QApplication([])
    window=SimpleNamespace(
        state=SimpleNamespace(finish_long_operation=Mock()),
        _refresh_library_scope_label=Mock(),refresh_review_count=Mock(),
        _show_summary=Mock(),statusBar=Mock(return_value=Mock()),
        _library_refresh_kind="normal",_start_ingest_refresh_once=Mock(),
        _schedule_startup_derived_refresh=Mock(),
    )
    TagManagerWindow._scan_cancelled(window,None)
    window._start_ingest_refresh_once.assert_not_called()
    window._schedule_startup_derived_refresh.assert_not_called()
    assert window._last_library_outcome=="cancelled"
    window._pending_startup_derived_paths={"synthetic.png"}
    window._startup_derived_refresh_scheduled=True
    TagManagerWindow._start_startup_derived_refresh(window)
    assert not window._startup_derived_refresh_scheduled
    assert window._pending_startup_derived_paths=={"synthetic.png"}


def test_gallery_card_discloses_held_storage_and_does_not_offer_file_actions(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import ImageCard,set_library_identity_resolver

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"saved-placeholder.png"
    availability=SimpleNamespace(
        state=LibraryFileState.ONLINE_ONLY,label="Online-only",
        detail="Not present locally",recovery="Make available, then refresh",
        readable=False,ready_for_write=False,
    )
    set_library_identity_resolver(
        lambda _path:("Friends Drive","Cloud Drive / Synced Folder",str(tmp_path),availability)
    )
    card=ImageCard(image)
    card.show(); app.processEvents()
    try:
        assert not card.storage_readable and not card.storage_writable
        assert not card.allow_data_edit
        assert "Online-only" in card.preview.text()
        menu,actions=card._build_context_menu()
        assert not actions["view_image"].isEnabled()
        assert not actions["external"].isEnabled()
        assert not next(action for action in menu.actions() if action.menu()).isEnabled()
    finally:
        card.close()
        set_library_identity_resolver(None)


def test_destination_recall_attribute_blocks_preview(tmp_path):
    image=_image(tmp_path/"source")
    destination=tmp_path/"destination"
    destination.mkdir()
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN
        if path==destination else 0,
    )

    preview=VerifiedTransferEngine(inspector).preview(image,destination)

    assert not preview.ready
    assert "destination folder is online-only" in " ".join(preview.errors)
    assert image.exists() and not any(destination.iterdir())


def test_destination_becoming_online_only_after_preview_preserves_source(tmp_path):
    image=_image(tmp_path/"source")
    destination=tmp_path/"destination"; destination.mkdir()
    attributes={}
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:attributes.get(path,0),
    )
    engine=VerifiedTransferEngine(inspector)
    plan=engine.preview(image,destination,force_copy=True)
    hashes=engine.prepare_hashes(plan)
    attributes[destination]=WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN

    with pytest.raises(OSError,match="destination folder is online-only"):
        engine.execute(plan,hashes,"synthetic-operation")

    assert image.exists() and not any(destination.iterdir())


def test_named_library_move_planner_holds_placeholder_before_image_data_reads(
    monkeypatch,tmp_path,
):
    source_root=tmp_path/"source"
    destination=tmp_path/"destination"
    destination.mkdir()
    image=_image(source_root)
    profile=LibraryProfile.create("Cloud",source_root,LibraryRole.CLOUD_SYNCED)
    target=LibraryProfile.create("Personal",destination,LibraryRole.LOCAL_ONLY)
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_OFFLINE
        if path==image else 0,
    )
    moves=MoveHistoryService(tmp_path/"user"/"moves.json")
    moves._engine.storage=inspector
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        destination,characters,destination_profile=target,
        library_registry=LibraryProfileRegistry((profile,target)),transfers=moves,
    )
    monkeypatch.setattr(
        planner.states,"assess",
        lambda _path:(_ for _ in ()).throw(AssertionError("placeholder image data was read")),
    )

    plan=planner.preview((image,))

    assert len(plan.pending)==1 and not plan.ready
    assert "Online-only" in " ".join(plan.items[0].errors)


def test_add_images_duplicate_check_does_not_hash_placeholder(
    monkeypatch,tmp_path,
):
    source=_image(tmp_path/"source")
    ingest=tmp_path/"ingest"; ingest.mkdir()
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        if path==source else 0,
    )
    moves=MoveHistoryService(tmp_path/"user"/"moves.json")
    moves._engine.storage=inspector
    planner=IngestImportPlanningService(ingest,transfers=moves)
    monkeypatch.setattr(
        "core.ingest_import._sha256",
        lambda _path:(_ for _ in ()).throw(AssertionError("placeholder bytes were hashed")),
    )

    plan=planner.preview_files((source,))

    assert not plan.ready("copy") and not plan.ready("move")
    assert "Online-only" in " ".join(plan.items[0].errors)


def test_dataset_complete_selection_holds_preparation_when_one_image_is_held(tmp_path):
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage

    available=tmp_path/"available.png"
    held=tmp_path/"held.png"
    states={
        available:SimpleNamespace(readable=True,ready_for_write=True),
        held:SimpleNamespace(readable=False,ready_for_write=False),
    }
    page=SimpleNamespace(
        batch_selected={str(available),str(held)},selection_label=Mock(),
        _projection_task=None,_library_move_task=None,
        _preparation_task=None,batch_mode="",preparation_controls=Mock(),
        stage_tabs=SimpleNamespace(currentIndex=lambda:0,tabData=lambda _index:"complete"),
        preparation_paths=Mock(return_value=[]),
        dataset=SimpleNamespace(storage_availability=lambda path:states[Path(path)]),
    )

    DatasetPage.update_selection_controls(page)

    assert "1 unavailable" in page.selection_label.setText.call_args.args[0]
    scope_call=page.preparation_controls.set_scope.call_args
    assert scope_call.args[0]==0
    assert scope_call.kwargs["enabled"] is False
    assert scope_call.kwargs["button_text"]=="Re-run Preparation (2)…"
    assert scope_call.kwargs["description"]=="all selected images must be locally available and writable"


def test_dataset_filename_filter_keeps_held_catalog_entry_visible(tmp_path):
    from unittest.mock import Mock
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"remembered-online-only.png"
    availability=SimpleNamespace(readable=False,ready_for_write=False)
    state_filter=SimpleNamespace(currentData=lambda:"all")
    projection_filter=SimpleNamespace(currentData=lambda:"all")
    page=SimpleNamespace(
        dataset=SimpleNamespace(
            roots=(tmp_path,),images=[image],index=SimpleNamespace(
                records_by_path=lambda:{},
            ),
            storage_availability=lambda _path:availability,
        ),
        state_filter=state_filter,record_filter=state_filter,
        projection_filter=projection_filter,caption_filter=projection_filter,
        search=SimpleNamespace(text=lambda:"remembered"),
        batch_selected=set(),page=2,render_page=Mock(),
    )

    DatasetPage.apply_filters(page)

    assert page.filtered==[image]
    page.render_page.assert_called_once_with()


def test_dataset_external_open_refuses_online_only_image(monkeypatch,tmp_path):
    import qt_app.dataset_page as dataset_module
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"online-only.png"
    availability=SimpleNamespace(
        readable=False,ready_for_write=False,label="Online-only",
    )
    messages=[]; opened=[]
    page=SimpleNamespace(
        current_path=image,
        dataset=SimpleNamespace(storage_availability=lambda _path:availability),
    )
    page._storage_scope_ready=MethodType(DatasetPage._storage_scope_ready,page)
    monkeypatch.setattr(
        dataset_module.QMessageBox,"information",
        lambda *_args:messages.append(_args),
    )
    monkeypatch.setattr(
        dataset_module.QDesktopServices,"openUrl",
        lambda url:opened.append(url),
    )

    DatasetPage.open_external(page)

    assert messages and not opened
    assert "Nothing was changed" in messages[0][2]


def test_image_record_write_rechecks_placeholder_state(monkeypatch,tmp_path):
    image=_image(tmp_path)
    record=ImageRecord(image)
    record.add_tag("synthetic")
    inspector=LibraryStorageInspector(
        attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
        if path==image else 0,
    )
    monkeypatch.setattr(
        "core.image_record.LibraryStorageInspector",lambda:inspector,
    )

    with pytest.raises(OSError,match="Online-only"):
        record.save_sidecar()

    assert not image.with_suffix(".tags.json").exists()


def test_refresh_worker_skips_all_managed_writes_and_reads_for_placeholder(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.workers import DatasetRefreshWorker

    QApplication.instance() or QApplication([])
    image=_image(tmp_path)
    manager=DatasetManager(
        storage_role="cloud_synced",
        storage_inspector=LibraryStorageInspector(
            attribute_reader=lambda path:WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN
            if path==image else 0,
        ),
    )
    completed=[]; failed=[]
    worker=DatasetRefreshWorker(manager,tmp_path,True,settings=None)
    worker.complete.connect(completed.append)
    worker.failed.connect(failed.append)

    worker.run()

    assert not failed and completed
    assert completed[0].online_only==1
    assert not image.with_suffix(".tags.json").exists()
    assert image not in manager.validated_records


def test_gallery_grid_does_not_queue_thumbnail_for_online_only_image(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.gallery as gallery_module

    app=QApplication.instance() or QApplication([])
    image=tmp_path/"online-only.png"
    availability=SimpleNamespace(
        state=LibraryFileState.ONLINE_ONLY,label="Online-only",
        readable=False,ready_for_write=False,
    )
    gallery_module.set_content_safety_policy(None)
    gallery_module.set_library_identity_resolver(
        lambda _path:("Cloud","Cloud Drive / Synced Folder",str(tmp_path),availability)
    )
    monkeypatch.setattr(
        gallery_module,"ThumbnailTask",
        lambda *_args,**_kwargs:(_ for _ in ()).throw(
            AssertionError("thumbnail task was queued for online-only content")
        ),
    )
    grid=gallery_module.ImageCardGrid()
    try:
        grid.set_paths((image,)); app.processEvents()
        assert str(image) in grid.cards
        assert "Online-only" in grid.cards[str(image)].preview.text()
    finally:
        grid.close()
        gallery_module.set_library_identity_resolver(None)
