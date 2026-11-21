"""Deferred editor callbacks release snapshots and reject late deliveries."""
from pathlib import Path
from types import MethodType,SimpleNamespace
from unittest.mock import Mock
import weakref

import pytest
from PySide6.QtWidgets import QApplication,QWidget,QDialog
from shiboken6 import delete

from qt_app.deferred_editor import defer_editor_delivery
from qt_app.dataset_page import DatasetPage
from qt_app.ingest_page import IngestPage


class Snapshot:pass


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("ending",["deleted","shutdown"])
def test_deferred_delivery_releases_payload_without_invoking_dead_or_shutdown_page(app,ending):
    owner=QWidget();snapshot=Snapshot();reference=weakref.ref(snapshot);called=Mock()
    defer_editor_delivery(owner,called,(snapshot,));del snapshot
    if ending=="deleted":delete(owner)
    else:owner._shutdown_requested=True
    app.processEvents()
    called.assert_not_called();assert reference() is None
    if ending=="shutdown":owner.close()


def test_timer_does_not_keep_owner_alive(app):
    owner=QWidget();reference=weakref.ref(owner)
    defer_editor_delivery(owner,lambda *_:pytest.fail("deleted page was invoked"),())
    del owner
    assert reference() is None
    app.processEvents()


def _editor_type(reference,on_open=None):
    class Editor:
        SAVE_AND_NEXT=101;REQUEST_SKIP_NEXT=102;REQUEST_PREVIOUS=103
        def __init__(self,*args,**kwargs):
            assert kwargs["prepared_context"] is reference()
            self.ai_requested=Mock();self.tabs=Mock();self.persisted_changes=False
        def exec(self):
            if on_open is not None:on_open()
            assert reference() is None,"completed callback still pins the construction snapshot"
            return QDialog.Rejected
    return Editor


@pytest.mark.parametrize("queue",[False,True])
def test_dataset_callback_returns_and_consumes_snapshot_before_modal_execution(app,monkeypatch,queue):
    import qt_app.dataset_page as module
    page=QWidget();image=Path("synthetic.png");record=SimpleNamespace(image_path=image,annotation={})
    page._editor_load_generation=4;page._editor_load_task=object();page.header=Mock()
    page._editor_request_current=Mock(return_value=True);page._readiness_cache={}
    page.settings=Mock();page.state=SimpleNamespace(knowledge=Mock());page.characters=Mock()
    page._editor_queue=[image];page._editor_queue_index=0;page._batch_conflict_context={}
    page._run_data_editor_dialog=MethodType(DatasetPage._run_data_editor_dialog,page)
    page._run_editor_queue_dialog=MethodType(DatasetPage._run_editor_queue_dialog,page)
    monkeypatch.setattr(DatasetPage,"current_stage",lambda _:"partial")
    snapshot=Snapshot();reference=weakref.ref(snapshot)
    monkeypatch.setattr(module,"ImageDataEditor",_editor_type(reference))
    DatasetPage._gallery_editor_loaded(page,(4,image,queue,0,(),record,None,None,snapshot))
    del snapshot
    assert reference() is not None
    app.processEvents()
    assert reference() is None
    page.close()


def test_dataset_delivery_rechecks_selection_after_callback_before_opening(app):
    page=QWidget();page._editor_load_generation=4;page.header=Mock()
    page._editor_request_current=Mock(return_value=True)
    page._run_data_editor_dialog=Mock();snapshot=Snapshot();reference=weakref.ref(snapshot)
    DatasetPage._gallery_editor_loaded(page,(4,Path("old.png"),False,-1,(),None,None,None,snapshot))
    del snapshot;page._editor_request_current.return_value=False
    app.processEvents()
    page._run_data_editor_dialog.assert_not_called();assert reference() is None
    page.close()


def test_ingest_context_callback_does_not_pin_old_snapshot_after_nested_edit(app,monkeypatch):
    import qt_app.ingest_page as module
    page=QWidget();image=Path("synthetic.png");record=SimpleNamespace(image_path=image)
    page.current_path=image;page.current_record=record;page.current_report=None
    page._editor_queue=[image];page._editor_queue_index=0;page._editor_queue_tab_index=0
    page._batch_conflict_context={};page._current_editor_preview=object()
    page._editor_context_token=lambda:"current";page._editor_source_signature=lambda _:"source"
    request=(image,id(record),0,"current")
    page._editor_context_request=request;page._editor_context_task=None
    page._current_editor_source_signature="source"
    page.open_data_editor=MethodType(IngestPage.open_data_editor,page)
    page._run_data_editor=MethodType(IngestPage._run_data_editor,page)
    page._current_ingest_image=lambda _:None;page._stage_for=lambda _:"partial"
    page._clear_editor_prefetch=Mock();page._schedule_adjacent_editor_prefetch=Mock();page.settings=Mock()
    page.state=SimpleNamespace(knowledge=Mock());page.characters=Mock()
    snapshot=Snapshot();reference=weakref.ref(snapshot)
    monkeypatch.setattr(module,"capture_operation",lambda *_args,**_kwargs:None)
    monkeypatch.setattr(module,"ImageDataEditor",_editor_type(reference,
        lambda:setattr(page,"_prepared_editor_context",None)))
    IngestPage._image_editor_context_ready(page,(request,"source",snapshot,object()))
    del snapshot
    app.processEvents()
    assert getattr(page,"_prepared_editor_context",None) is None
    assert reference() is None
    page.close()


@pytest.mark.parametrize("change",["selection","generation","source"])
def test_ingest_ready_delivery_rejects_stale_record_or_source(app,change):
    page=QWidget();image=Path("synthetic.png");record=object()
    page.current_path=image;page.current_record=record;page._editor_queue_index=0
    page._editor_context_token=lambda:"current";page._editor_source_signature=lambda _:"source"
    page.open_data_editor=Mock();page.select_image=Mock()
    request=(image,id(record),0,"current")
    defer_editor_delivery(page,IngestPage._deliver_ready_editor,(request,"source"))
    if change=="selection":page.current_path=Path("other.png")
    elif change=="generation":page._editor_context_token=lambda:"new"
    else:page._editor_source_signature=lambda _:"changed"
    app.processEvents()
    page.open_data_editor.assert_not_called()
    if change=="source":page.select_image.assert_called_once_with(str(image))
    page.close()
