from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock


def test_gallery_scale_drag_commits_only_the_settled_density(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import GalleryScaleControl

    app=QApplication.instance() or QApplication([])
    control=GalleryScaleControl(24,168)
    changes=[]
    control.changed.connect(lambda page_size,card_width:changes.append(
        (page_size,card_width)
    ))

    control.slider.setSliderDown(True)
    control.slider.setValue(0)
    control.slider.setValue(1)
    control.slider.setValue(2)
    app.processEvents()

    assert changes==[]
    expected=control.current_data()
    control.slider.setSliderDown(False)
    control.slider.sliderReleased.emit()

    assert changes==[expected]
    control.close(); app.processEvents()


def test_gallery_scale_keyboard_change_remains_immediate(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import GalleryScaleControl

    app=QApplication.instance() or QApplication([])
    control=GalleryScaleControl(24,168)
    changes=[]
    control.changed.connect(lambda page_size,card_width:changes.append(
        (page_size,card_width)
    ))

    target=0 if control.slider.value()!=0 else 1
    control.slider.setValue(target)

    assert changes==[control.current_data()]
    control.close(); app.processEvents()


def test_splitter_and_resize_bursts_share_one_pending_layout_update(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.dataset_page import DatasetPage
    from qt_app.ingest_page import IngestPage

    app=QApplication.instance() or QApplication([])
    for queue_update in (
        DatasetPage._queue_responsive_layout,
        IngestPage._queue_responsive_layout,
    ):
        timer=QTimer(); timer.setSingleShot(True); timer.setInterval(16)
        probe=SimpleNamespace(_responsive_layout_timer=timer)
        queue_update(probe); queue_update(probe); queue_update(probe)
        assert timer.isActive()
        timer.stop()
    app.processEvents()


def test_same_gallery_page_reuses_cards_and_thumbnail_requests(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import (
        ImageCardGrid,set_content_safety_policy,set_library_identity_resolver,
    )

    app=QApplication.instance() or QApplication([])
    set_content_safety_policy(None); set_library_identity_resolver(None)
    paths=[tmp_path/"one.png",tmp_path/"two.png"]
    pool=SimpleNamespace(start=Mock())
    grid=ImageCardGrid(); grid.pool=pool
    grid.set_paths(
        paths,columns=2,card_width=168,show_marks=True,
        selected=(paths[0],),active=paths[0],
    )
    first_generation=grid.generation
    first_cards=dict(grid.cards)

    configure=Mock()
    grid.set_paths(
        paths,columns=1,card_width=168,show_marks=True,
        selected=(paths[1],),active=paths[1],configure=configure,
    )

    assert grid.generation==first_generation
    assert grid.cards==first_cards
    assert pool.start.call_count==len(paths)
    assert configure.call_count==len(paths)
    assert not first_cards[str(paths[0])]._marked_selected
    assert first_cards[str(paths[1])]._marked_selected
    assert first_cards[str(paths[1])]._active_selected
    grid.close(); app.processEvents()


def test_gallery_rebuilds_when_storage_availability_changes(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.gallery import (
        ImageCardGrid,set_content_safety_policy,set_library_identity_resolver,
    )

    app=QApplication.instance() or QApplication([])
    set_content_safety_policy(None)
    image=tmp_path/"remote.png"
    current={"readable":True}
    def identity(_path):
        readable=current["readable"]
        availability=SimpleNamespace(
            state="available" if readable else "unavailable",
            readable=readable,ready_for_write=readable,
            label="Available" if readable else "Unavailable",
            detail="",recovery="",
        )
        return "Library","Working library",tmp_path,availability
    set_library_identity_resolver(identity)
    grid=ImageCardGrid(); grid.pool=SimpleNamespace(start=Mock())
    try:
        grid.set_paths((image,),card_width=168)
        original=grid.cards[str(image)]; generation=grid.generation
        current["readable"]=False
        grid.set_paths((image,),card_width=168)

        assert grid.generation==generation+1
        assert grid.cards[str(image)] is not original
        assert not grid.cards[str(image)].storage_readable
    finally:
        set_library_identity_resolver(None)
        grid.close(); app.processEvents()


def test_dataset_visible_status_scan_is_nonexclusive(monkeypatch,tmp_path):
    from qt_app import dataset_page as dataset_module
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"status.png"
    state=SimpleNamespace(
        knowledge=Mock(),begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),jobs=SimpleNamespace(get=lambda _id:None),
    )
    signals=SimpleNamespace(
        progress=SimpleNamespace(connect=Mock()),
        complete=SimpleNamespace(connect=Mock()),
        failed=SimpleNamespace(connect=Mock()),
    )
    task=SimpleNamespace(signals=signals)
    monkeypatch.setattr(
        DatasetPage,"_storage_readable",staticmethod(lambda _self,_path:True),
    )
    monkeypatch.setattr(dataset_module,"ImageWorkflowStateService",Mock())
    monkeypatch.setattr(
        dataset_module,"CancelableProgressCallTask",Mock(return_value=task),
    )
    page=SimpleNamespace(
        _filter_state_task=None,state=state,_filter_generation=0,
        header=Mock(),cancel_projection_button=Mock(),pool=Mock(),
        characters=Mock(),categories=Mock(),
        settings=SimpleNamespace(ignored_plain_language_sentences=[]),
        apply_filters=Mock(),_workflow_signatures=Mock(),
        dataset=SimpleNamespace(index=None),
        _readiness_context_fingerprint="context-a",
        _workflow_persistence_targets=Mock(return_value={}),
        _workflow_filter_complete=Mock(),_workflow_filter_failed=Mock(),
    )

    assert DatasetPage._start_workflow_filter_scan(
        page,(image,),automatic=True,
    ) is True
    state.begin_long_operation.assert_called_once_with(
        "dataset","Checking image status for 1 image(s)",
        resource="io",exclusive=False,
    )
    page.pool.start.assert_called_once_with(task)


def test_dataset_retains_and_retries_deferred_visible_status_paths(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"deferred.png"
    timer=Mock()
    page=SimpleNamespace(
        isVisible=lambda:True,
        window=lambda:SimpleNamespace(isVisible=lambda:True),
        _pending_content_rating_paths=(),
        _pending_workflow_state_paths=(image,),
        _filter_state_task=None,
        _start_workflow_filter_scan=Mock(return_value=False),
        _visible_background_timer=timer,
    )

    DatasetPage._start_visible_background_work(page)

    assert page._pending_workflow_state_paths==(image,)
    timer.start.assert_called_once_with()


def test_ingest_stage_membership_uses_inventory_without_reopening_records(tmp_path):
    from qt_app.ingest_page import IngestPage

    unprepared=tmp_path/"unprepared.png"
    prepared=tmp_path/"prepared.png"
    ready=tmp_path/"ready.png"
    page=SimpleNamespace(
        _known_record_paths={prepared,ready},
        _state_cache={
            ready:(
                (None,None),
                ("reviewed","green","Ready","Image Knowledge complete"),
                ("",""),"complete",
            ),
        },
        _attention_items_for_path=lambda _path:(),
    )

    assert IngestPage._stage_for(page,unprepared)=="unprepared"
    assert IngestPage._stage_for(page,prepared)=="partial"
    assert IngestPage._stage_for(page,ready)=="complete"


def test_dataset_partial_stage_reuses_persisted_readiness_without_scan(
    monkeypatch,tmp_path,
):
    from core.dataset_index import CachedImageRecord
    from qt_app.dataset_page import DatasetPage

    unprepared=tmp_path/"unprepared.png"
    partial=tmp_path/"partial.png"
    complete=tmp_path/"complete.png"
    records={
        unprepared:CachedImageRecord(str(unprepared),False,False,[]),
        partial:CachedImageRecord(str(partial),False,True,[]),
        complete:CachedImageRecord(str(complete),False,True,[]),
    }
    workflow=lambda ready:SimpleNamespace(
        ready=ready,key="reviewed" if ready else "incomplete",
        training_export_health_state="current",
    )
    tabs=SimpleNamespace(currentIndex=lambda:1,tabData=lambda _index:"partial")
    control=SimpleNamespace(currentData=lambda:"all")
    scan=Mock()
    page=SimpleNamespace(
        dataset=SimpleNamespace(
            root=tmp_path,images=[unprepared,partial,complete],
            index=SimpleNamespace(records_by_path=lambda:records),
        ),
        stage_tabs=tabs,state_filter=control,record_filter=control,
        projection_filter=control,caption_filter=control,
        search=SimpleNamespace(text=lambda:""),batch_selected=set(),page=0,
        filtered=[],render_page=Mock(),
        _readiness_cache={
            partial:((None,None),workflow(False)),
            complete:((None,None),workflow(True)),
        },
        _workflow_cache_current=lambda path:path in {partial,complete},
        _start_workflow_filter_scan=scan,
    )
    monkeypatch.setattr(
        DatasetPage,"_storage_readable",staticmethod(lambda _self,_path:True),
    )

    DatasetPage.apply_filters(page)

    assert page.filtered==[partial]
    scan.assert_not_called()
