"""Connected original visible basic controls and caption handoff; synthetic only."""
import ast,traceback
from datetime import datetime,timezone
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QTimer,QSignalBlocker,QItemSelectionModel,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton
from shiboken6 import isValid
from test_learning_tag_source_return_ui import make_source_editor
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def basics(created_chain,tmp_path,monkeypatch):
    from core import tag_record_save as backend
    from core import OrderImpact,OrganizationProfile,DownstreamChangeClassification,classify_system_knowledge_change,ORDER_GROUP_LABELS,effective_tag_sensitivity
    from core.category_registry import exact_category_anchor_ids
    from qt_app.components import IncrementalResultRow
    from qt_app.confidence import STATUS_COLORS
    o=created_chain;p=o.p;live=o.live;o.selected=live.find('Untouched Tag');o.initial=live._loaded_bytes
    _,services=backend.load_tag_save_authority(live.path,o.request.authorities,prepared_database=live,rule_pair_admission=live.rule_pair_admission)
    for name,value in services.items():setattr(p,'_'+name,value)
    o.source=make_source_editor(o,tmp_path,monkeypatch,'light')
    o.scopes=[];o.classifications=[];o.ratings=[];o.refreshes=[];o.handoffs=[]
    p.category_workspace=NS(session=NS(reload_source_snapshot=lambda:None),_membership_records=lambda:(),has_unsaved_changes=lambda:False,open_caption_arrangement=o.handoffs.append,selected_key=None)
    p._queue_category_workspace_refresh=lambda **kw:o.refreshes.append(kw)
    p._ensure_tag_editor=lambda:None;p._tag_save_pending=False;p._tag_save_task=None;p._category_refresh_pending=False;p.order_workspace=None;p.downstream_updates=None
    p.downstream_change_classified=NS(emit=o.classifications.append);p.content_sensitivity_changed=NS(emit=o.ratings.append);p._changed=lambda *a,**kw:o.scopes.append(kw)
    old_suggest=p._suggest_order_group;old_mark=p._mark_tag_ordering_edited;old_order=p.show_caption_order;old_control=p._save_tag_control_change
    old_inheritance=p._refresh_tag_inheritance;old_role=p._refresh_tag_semantic_role
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(datetime=datetime,timezone=timezone,OrderImpact=OrderImpact,OrganizationProfile=OrganizationProfile,classify_system_knowledge_change=classify_system_knowledge_change,KnowledgePage=type(p),isValid=isValid,QSignalBlocker=QSignalBlocker,QItemSelectionModel=QItemSelectionModel,ORDER_GROUP_LABELS=ORDER_GROUP_LABELS,effective_tag_sensitivity=effective_tag_sensitivity,exact_category_anchor_ids=exact_category_anchor_ids,IncrementalResultRow=IncrementalResultRow,STATUS_COLORS=STATUS_COLORS,active_automation_engine=lambda tags:NS(is_evidence_rejected=lambda name:False))
    t=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_save_tag','_open_tag_details','_fill_category_combo','_suggest_order_group','_refresh_tag_inheritance','_active_category_resolver','_editor_effective_base','_mark_tag_ordering_edited','show_caption_order','_set_tag_editor_creation_mode','_update_selected_tag_row','_category_path_label','_category_exists','_tag_result_row','_record_downstream_classification'):
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        target=ns if name!='_record_downstream_classification' else {'DownstreamChangeClassification':DownstreamChangeClassification}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-basic-control-method','exec'),target)
        if name=='_record_downstream_classification':setattr(type(p),name,target[name])
        else:setattr(p,name,MethodType(target[name],p))
    # Rebind earlier fixture placeholders to exact original methods in original
    # signal order. These are actual stock widget signals, never direct emit.
    for slot in (old_suggest,old_inheritance,old_role):p.tag_category.currentIndexChanged.disconnect(slot)
    for slot in (p._suggest_order_group,p._refresh_tag_inheritance,old_role):p.tag_category.currentIndexChanged.connect(slot)
    p.tag_sensitivity.activated.disconnect(old_inheritance);p.tag_sensitivity.activated.disconnect(old_control)
    p.tag_sensitivity.activated.connect(p._refresh_tag_inheritance);p.tag_sensitivity.activated.connect(p._save_tag_control_change)
    for signal in (p.tag_order_group.activated,p.tag_priority.editingFinished):
        signal.disconnect(old_mark);signal.disconnect(old_control);signal.connect(p._mark_tag_ordering_edited);signal.connect(p._save_tag_control_change)
    order_button=next(b for b in p.tag_editor_panel.findChildren(QPushButton) if b.text()=='Change Order…')
    order_button.clicked.disconnect(old_order);order_button.clicked.connect(p.show_caption_order);o.order_button=order_button
    p._set_workbench_scope=lambda value:o.handoffs.append(('scope',value));p._ensure_order_workspace=lambda:True
    p.tag_model.set_rows([IncrementalResultRow(r.id,(r.display,p.categories.path_label(r.category),'Synthetic')) for r in live.tags.values()])
    p._load_tag_record_into_editor(o.selected,load_examples=False);p._restore_tag_selection((o.selected.id,));p._set_tag_editor_creation_mode(False)
    p._active_tag_source_editor=o.source
    original_start=p._start_tag_record_save
    def start(request,verified,**kw):o.request=request;return original_start(request,verified,**kw)
    p._start_tag_record_save=start
    try:yield o
    finally:
        p._active_tag_source_editor=None;QDialog.done(o.source,QDialog.Rejected);o.source.deleteLater();o.scope.app.processEvents()


def activate(o,combo,data):
    index=combo.findData(data);assert index>=0
    combo.showPopup();o.scope.app.processEvents();view=combo.view();target=combo.model().index(index,0);view.scrollTo(target);o.scope.app.processEvents()
    QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(target).center());o.scope.app.processEvents()


def change(o,field):
    p=o.p;label='Basics' if field=='category' else 'Safety & References'
    index=next(i for i in range(p.tag_editor_tabs.count()) if p.tag_editor_tabs.tabText(i).replace('&&','&')==label)
    QTest.mouseClick(p.tag_editor_tabs.tabBar(),Qt.LeftButton,pos=p.tag_editor_tabs.tabBar().tabRect(index).center());o.scope.app.processEvents()
    if field=='category':activate(o,p.tag_category,'created_category')
    elif field=='sensitivity':activate(o,p.tag_sensitivity,'sensitive')
    else:
        p.tag_content_flags.setFocus();p.tag_content_flags.selectAll();QTest.keyClicks(p.tag_content_flags,'violence');QTest.keyClick(p.tag_content_flags,Qt.Key_Tab);o.scope.app.processEvents()


def finish(o):
    count=len(o.pool.tasks);assert count==1,o.p.tag_save_status.text()
    o.pool.tasks[0].run();_finish_tag_save(o.p)
    assert o.p._tag_save_outcome is True,o.p.tag_save_status.text()


def verify(o,field):
    r=o.live.tags[o.selected.id]
    assert o.p.current_tag_id==r.id and o.p.tag_model.stable_id(o.p.tag_list.currentIndex())==r.id
    assert r.to_dict()['future_record']==o.selected.to_dict()['future_record']
    if field in ('category','combined'):
        assert r.category=='created_category' and r.ordering.group=='scene' and r.ordering.priority==217
        expected='tag_membership';assert len(o.source._source_refresh_calls)==1
    else:
        expected='content_sensitivity_only';assert not o.source._source_refresh_calls and len(o.ratings)==1
    if field in ('sensitivity','combined'):
        assert r.content_sensitivity.minimum_rating=='sensitive'
        assert o.p.tag_sensitivity_effective.text().startswith('Sensitive')
    if field in ('flags','combined'):assert 'violence' in r.content_sensitivity.content_flags
    assert len(o.classifications)==1 and o.classifications[0].change_kind==expected
    assert o.source.record.annotation.to_dict()==o.source._source_annotation_before
    assert o.source.record.image_path.read_bytes()==o.source._source_image_before
    assert o.source.prose.toPlainText()=='Retain this unsaved synthetic description.' and not o.source.record.sidecar_path.exists()
    assert not o.source._source_save_calls and len(o.finishes)==1


def modal(o,fields,theme=None):
    p=o.p;errors=[];dialogs=[]
    def drive():
        d=p._active_tag_editor_dialog
        try:
            dialogs.append(d);d.resize(980,650);d.show();o.scope.app.processEvents()
            for f in fields:change(o,f)
            count=len(o.pool.tasks);assert count==0 and p._tag_save_pending
            if theme:capture(d,theme+'-tag-basic-controls','00_batched_draft')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible()).click();finish(o)
            if theme:capture(d,theme+'-tag-basic-controls','01_saved_controls')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:
            errors.append(traceback.format_exc(limit=5));QDialog.done(d,QDialog.Rejected)
    timer=QTimer(p);timer.setSingleShot(True);timer.timeout.connect(lambda:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected) if p._active_tag_editor_dialog is not None else None);timer.start(15000);QTimer.singleShot(0,drive)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:timer.stop();timer.deleteLater()
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted


@pytest.mark.parametrize('mode',['persistent','modal'])
@pytest.mark.parametrize('field',['category','sensitivity','flags'])
def test_original_visible_control_save_authority(basics,field,mode):
    o=basics
    if mode=='modal':modal(o,[field])
    else:change(o,field);finish(o)
    verify(o,field)


@pytest.mark.parametrize('theme',['light','dark'])
def test_combined_modal_changes_publish_membership_not_rating_only(basics,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=basics;apply_theme(o.scope.app,theme);modal(o,['category','sensitivity','flags'],theme);verify(o,'combined')


@pytest.mark.parametrize('field',['category','flags'])
def test_persistent_refusal_retains_controls_without_replay(basics,field):
    o=basics;r=Reading(o.root)
    try:
        change(o,field);count=len(o.pool.tasks);assert count==0 and o.p._tag_save_pending
        assert o.live.path.read_bytes()==o.initial
        wait_for(lambda:not o.p._tag_save_timer.isActive())
        count=len(o.pool.tasks);assert count==0
        r.refuse=False;r.close();QTest.qWait(max(50,o.p._tag_save_timer.interval()*3));count=len(o.pool.tasks);assert count==0
        change(o,field);wait_for(lambda:len(o.pool.tasks)==1);finish(o);verify(o,field)
    finally:r.refuse=False;r.close()


def test_change_order_is_guarded_category_workspace_handoff(basics):
    o=basics;r=Reading(o.root)
    try:
        o.order_button.click();assert not o.handoffs
        r.refuse=False;r.close();o.scope.app.processEvents();assert not o.handoffs
        o.order_button.click();assert o.handoffs==[('scope','categories'),('tag',o.selected.id)]
        assert not o.pool.tasks and o.live.path.read_bytes()==o.initial
    finally:r.refuse=False;r.close()
