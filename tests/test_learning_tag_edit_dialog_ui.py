"""Original existing-record modal Save/read/Close and actual source; synthetic only."""
import ast,traceback
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QTimer,QSignalBlocker,QItemSelectionModel
from PySide6.QtWidgets import QDialog,QPushButton
from shiboken6 import isValid
from test_learning_tag_source_return_ui import make_source_editor
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('theme',['light','dark'])
def test_existing_modal_reading_explicit_save_and_saved_close(created_chain,tmp_path,monkeypatch,theme,guided_source_font):
    from core import tag_record_save as backend
    from core import OrderImpact,OrganizationProfile,DownstreamChangeClassification,classify_system_knowledge_change,ORDER_GROUP_LABELS,effective_tag_sensitivity
    from core.category_registry import exact_category_anchor_ids
    from qt_app.components import IncrementalResultRow
    from qt_app.confidence import STATUS_COLORS
    o=created_chain;p=o.p;live=o.live;selected=live.find('Untouched Tag');original=live._loaded_bytes
    _,services=backend.load_tag_save_authority(live.path,o.request.authorities,prepared_database=live,rule_pair_admission=live.rule_pair_admission)
    for name,value in services.items():setattr(p,'_'+name,value)
    source=make_source_editor(o,tmp_path,monkeypatch,theme)
    p.category_workspace=NS(session=NS(reload_source_snapshot=lambda:None),_membership_records=lambda:(),has_unsaved_changes=lambda:False)
    queued=[];p._queue_category_workspace_refresh=lambda **kw:queued.append(kw)
    p._ensure_tag_editor=lambda:None;p._tag_save_pending=False;p._tag_save_task=None;p._category_refresh_pending=False
    p._tag_dialog_parent=None;p._active_tag_editor_dialog=None;p.order_workspace=None;p.downstream_updates=None
    classifications=[];p.downstream_change_classified=NS(emit=classifications.append);p.content_sensitivity_changed=NS(emit=lambda *a:None);p._changed=lambda *a,**kw:None
    namespace=p._prepare_tag_save.__func__.__globals__
    namespace.update(OrderImpact=OrderImpact,OrganizationProfile=OrganizationProfile,classify_system_knowledge_change=classify_system_knowledge_change,KnowledgePage=type(p),isValid=isValid,QSignalBlocker=QSignalBlocker,QItemSelectionModel=QItemSelectionModel,ORDER_GROUP_LABELS=ORDER_GROUP_LABELS,effective_tag_sensitivity=effective_tag_sensitivity,exact_category_anchor_ids=exact_category_anchor_ids,IncrementalResultRow=IncrementalResultRow,STATUS_COLORS=STATUS_COLORS,
        active_automation_engine=lambda tags:NS(is_evidence_rejected=lambda name:False))
    t=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_save_tag','_open_tag_details','_fill_category_combo','_suggest_order_group','_set_tag_editor_creation_mode','_update_selected_tag_row','_category_path_label','_category_exists','_tag_result_row','_record_downstream_classification'):
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        ns=namespace if name!='_record_downstream_classification' else {'DownstreamChangeClassification':DownstreamChangeClassification}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-existing-modal-method','exec'),ns)
        if name=='_record_downstream_classification':setattr(type(p),name,ns[name])
        else:setattr(p,name,MethodType(ns[name],p))
    p.tag_model.set_rows([IncrementalResultRow(r.id,(r.display,p.categories.path_label(r.category),'Synthetic')) for r in live.tags.values()])
    original_start=p._start_tag_record_save
    def start(request,verified,**kw):o.request=request;return original_start(request,verified,**kw)
    p._start_tag_record_save=start
    errors=[];dialogs=[];readers=[];timed_out=[]
    def drive():
        dialog=p._active_tag_editor_dialog
        try:
            assert dialog is not None and isValid(dialog);dialogs.append(dialog)
            dialog.resize(980,650);dialog.show();o.scope.app.processEvents()
            assert p.current_tag_id==selected.id
            p.tag_notes.setPlainText('Retained independent-reading modal notes')
            action=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible())
            reading=Reading(dialog);readers.append(reading)
            action.click();task_count=len(o.pool.tasks)
            assert task_count==0 and p._tag_save_pending
            assert live.path.read_bytes()==original
            capture(dialog,theme+'-tag-edit-dialog','00_reading_retains_draft')
            reading.refuse=False;reading.close();o.scope.app.processEvents()
            task_count=len(o.pool.tasks);assert task_count==0
            action.click();task_count=len(o.pool.tasks);assert task_count==1,p.tag_save_status.text()
            o.pool.tasks[0].run();_finish_tag_save(p)
            assert p._tag_save_outcome is True,p.tag_save_status.text()
            assert live.tags[selected.id].notes=='Retained independent-reading modal notes'
            from qt_app.components import window_status_footer
            assert window_status_footer(dialog).notice.text()==''
            capture(dialog,theme+'-tag-edit-dialog','01_saved_notes')
            close=next(b for b in dialog.findChildren(QPushButton) if b.text()=='Close' and b.isVisible())
            close.click()
        except BaseException:
            errors.append(traceback.format_exc(limit=5))
            for reading in readers:reading.refuse=False;reading.close()
            if dialog is not None and isValid(dialog):QDialog.done(dialog,QDialog.Rejected)
    timeout=QTimer(p);timeout.setSingleShot(True)
    def expire():
        timed_out.append(True);dialog=p._active_tag_editor_dialog
        if dialog is not None and isValid(dialog):QDialog.done(dialog,QDialog.Rejected)
    timeout.timeout.connect(expire);timeout.start(15000);QTimer.singleShot(0,drive)
    try:
        p._open_tag_details(selected.id,source)
        assert not errors and not timed_out,errors
        assert dialogs[0].result()==QDialog.Accepted and p.tag_editor_panel.parent() is p.tag_splitter
        assert p._active_tag_editor_dialog is None and len(queued)==1
        task_count=len(o.pool.tasks);assert task_count==1 and len(o.finishes)==1
        assert len(classifications)==1 and classifications[0].change_kind=='tag_details'
        assert len(source._source_refresh_calls)==1
        assert source.prose.toPlainText()=='Retain this unsaved synthetic description.'
        assert source.record.annotation.to_dict()==source._source_annotation_before
        assert source.record.image_path.read_bytes()==source._source_image_before
        assert not source.record.sidecar_path.exists() and not source._source_save_calls
        assert p.tag_model.stable_id(p.tag_list.currentIndex())==selected.id
    finally:
        timeout.stop();timeout.deleteLater()
        for reading in readers:reading.refuse=False;reading.close()
        QDialog.done(source,QDialog.Rejected);source.deleteLater();o.scope.app.processEvents()
