"""Real Category editor boundaries with synthetic fields and memory session only."""
from contextlib import contextmanager
from types import MethodType,SimpleNamespace
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QLineEdit,QTextEdit,QComboBox,QCheckBox,QLabel,QVBoxLayout,QDialog
from shiboken6 import isValid,delete
from qt_app import category_workspace as owner,learning_help_search
from test_learning_model_selector_guards_ui import Reading


@contextmanager
def host(scope,*,editor=True):
    h=QWidget();h.inspector=QWidget(h);h.category_fields=QWidget(h.inspector)
    layout=QVBoxLayout(h.category_fields)
    for name in ['category_name','category_color']:
        widget=QLineEdit();setattr(h,name,widget);layout.addWidget(widget)
    h.category_description=QTextEdit();layout.addWidget(h.category_description)
    for name,values in {'category_parent':[('Top level','')],'color_policy':[('None','none')],
            'base_tag_policy':[('None','none')],'category_base_scope':[('Direct','direct')],
            'category_sensitivity':[('General','general')],'sensitivity_policy':[('None','none')]}.items():
        widget=QComboBox();[widget.addItem(label,value) for label,value in values];setattr(h,name,widget);layout.addWidget(widget)
    h.category_base_tag=QWidget();h.category_base_tag.values=lambda:();layout.addWidget(h.category_base_tag)
    h.reusable_modifier_family=QCheckBox();h.category_advanced_toggle=QCheckBox()
    h.category_parent_label=QLabel();h.category_parent_value=QLabel()
    h.selected_key=('category','synthetic');h._loading_details=False;h._category_name_dirty=False
    h._category_edit_validation_pending=False;h._category_edit_dialog=None;h._category_edit_status=None;h._category_edit_buttons=None
    h._category_base_review_context={};h._automatic_save_task=None
    state=SimpleNamespace(updates=[],saves=[],statuses=[],flushes=0,save_accepted=True,busy_on_save=False)
    record=SimpleNamespace(id='synthetic',name='Synthetic Category',parent_id=None,description='Before',color='',color_policy='none',sensitivity_rating='general',sensitivity_policy='none',extras={})
    def update(category_id,**values):
        state.updates.append((category_id,values.copy()))
        for key in ['name','parent_id','description','color','color_policy','sensitivity_rating','sensitivity_policy']:setattr(record,key,values[key])
        record.extras['reusable_modifier_family']=values['reusable_modifier_family'];return record
    def forbidden(*a,**k):pytest.fail('Actual Category store/writer forbidden')
    h.session=SimpleNamespace(get=lambda _:record,has_changes=False,update_category=update,save=forbidden,discard=forbidden,
        is_protected_category=lambda _:False,effective_semantic_role=lambda _:'',path_label=lambda _:'Synthetic parent')
    def persist(*a,**k):
        state.saves.append((a,k))
        if state.busy_on_save:h._automatic_save_task=object()
        return state.save_accepted
    h._persist_automatic_change=persist;h._set_context_status=lambda text:state.statuses.append(text);h._set_status=lambda text,**kw:state.statuses.append(text)
    h._direct_category_base_values=lambda _:('','none');h._direct_category_base_scope=lambda _:'direct';h._direct_category_base_scope_reviewed=lambda _:False
    h._refresh_structure_category_item=lambda _:None;h._refresh_staged_category_inspector=lambda _:None
    h._confirm_reparent=lambda *a:True
    for name in ['_queue_details','_category_name_edited','_stage_details','_category_details_snapshot','_category_details_reading_ready','_can_close_category_details','_focus_category_details']:
        setattr(h,name,MethodType(getattr(owner.CategoryWorkspace,name),h))
    def flush():state.flushes+=1;return owner.CategoryWorkspace._flush_details(h)
    h._flush_details=flush
    h._details_timer=QTimer(h);h._details_timer.setSingleShot(True);h._details_timer.setInterval(1);h._details_timer.timeout.connect(h._stage_details)
    h.category_name.setText(record.name);h.category_description.setPlainText(record.description)
    h.category_description.textChanged.connect(h._queue_details);h.category_name.textEdited.connect(h._category_name_edited)
    scope.show(h,size=(500,240));results=[]
    if editor:
        d=owner.CategoryDetailsDialog(h._can_close_category_details,h);QVBoxLayout(d).addWidget(h.category_fields)
        h._category_edit_dialog=d;d._draft_pending=False;d._reading_held=False
        d._category_session=h.session;d._category_selected=h.selected_key;d._category_fields=h.category_fields
        d.finished.connect(results.append);scope.show(d,size=(700,600))
    else:d=None
    try:yield SimpleNamespace(h=h,d=d,state=state,record=record,results=results)
    finally:
        if isValid(h):
            h._details_timer.stop()
            for r in h.findChildren(Reading):r.refuse=False;r.close()
            h.close();scope.settle(2)


def test_description_timeout_refusal_keeps_draft_until_explicit_close(qt_test_scope):
    with host(qt_test_scope) as o:
        r=Reading(o.d);r.show();o.h.category_description.setPlainText('Unsaved correction');qt_test_scope.settle(3)
        assert not o.h._details_timer.isActive() and o.d._draft_pending and o.d._reading_held
        assert not o.state.updates and not o.state.saves and not o.results
        r.refuse=False;r.close();qt_test_scope.settle(3)
        assert not o.state.updates and o.h.category_description.toPlainText()=='Unsaved correction'
        o.d.reject()
        assert len(o.state.updates)==len(o.state.saves)==1 and o.results==[QDialog.Rejected]
        assert not o.d._draft_pending


def test_busy_save_keeps_original_task_and_correction(qt_test_scope):
    with host(qt_test_scope) as o:
        task=object();o.h._automatic_save_task=task;o.h.category_description.setPlainText('Pending')
        o.d.reject()
        assert o.h._automatic_save_task is task and not o.state.updates and not o.results
        assert o.d._draft_pending


@pytest.mark.parametrize('change',['selection','session','editor','field','text','destroyed','reentrant'])
def test_reading_preflight_rechecks_original_edit_context(qt_test_scope,monkeypatch,change):
    with host(qt_test_scope) as o:
        h=o.h;h.category_description.setPlainText('Pending');h._details_timer.stop()
        def settle(_):
            if change=='selection':h.selected_key=('category','changed')
            elif change=='session':h.session=object()
            elif change=='editor':h._category_edit_dialog=None
            elif change=='field':h.category_name=QLineEdit('replacement')
            elif change=='text':h.category_name.setText('changed')
            elif change=='destroyed':delete(h)
            else:h._stage_details()
            return True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle);h._stage_details()
        assert len(o.state.updates)==int(change=='reentrant')
        assert len(o.state.saves)==int(change=='reentrant')


def test_rejected_save_request_does_not_become_saved_on_noop_retry(qt_test_scope):
    with host(qt_test_scope) as o:
        o.state.save_accepted=False;o.h.category_description.setPlainText('Pending');o.h._details_timer.stop()
        o.h._stage_details();assert o.d._draft_pending and o.d._save_request_refused
        o.d.reject();assert not o.results and o.d._draft_pending and len(o.state.saves)==1


@pytest.mark.parametrize('exit_kind',['accepted','unapproved','exception','late_reading'])
def test_real_assembly_teardown_never_flushes_again_or_orphans_editor(qt_test_scope,monkeypatch,exit_kind):
    with host(qt_test_scope,editor=False) as o:
        h=o.h;created=[];results=[];readers=[]
        def execute(d):
            created.append(d);d.finished.connect(results.append)
            if exit_kind in {'accepted','late_reading'}:
                d.reject()
                if exit_kind=='late_reading':r=Reading(d);r.show();readers.append(r)
                return QDialog.Rejected
            r=Reading(d);r.show();readers.append(r);h.category_description.setPlainText('Retained correction')
            if exit_kind=='exception':raise RuntimeError('Synthetic exec exit')
            return QDialog.Rejected
        with monkeypatch.context() as m:
            m.setattr(owner.CategoryDetailsDialog,'exec',execute)
            if exit_kind=='exception':
                with pytest.raises(RuntimeError,match='exec exit'):h._focus_category_details()
            else:h._focus_category_details()
        d=created[0]
        if exit_kind=='accepted':
            assert h._category_edit_dialog is None and h.category_fields.parent() is h.inspector
            assert o.state.flushes==2 and results==[QDialog.Rejected]
        else:
            assert h._category_edit_dialog is d and h.category_fields.parent() is not h.inspector
            assert d.isVisible() and not o.state.saves
            before=o.state.flushes
            for r in readers:r.refuse=False;r.close()
            if exit_kind=='late_reading':
                d.reject();assert o.state.flushes==before and results==[QDialog.Rejected]
            else:
                h._details_timer.stop();d.reject();assert len(o.state.saves)==1 and results==[QDialog.Rejected]
            assert h._category_edit_dialog is None and h.category_fields.parent() is h.inspector


def test_entry_reading_refusal_precedes_flush_and_assembly(qt_test_scope):
    with host(qt_test_scope,editor=False) as o:
        r=Reading(o.h);r.show();o.h._focus_category_details()
        assert o.state.flushes==0 and o.h._category_edit_dialog is None and not o.state.saves


@pytest.mark.parametrize('change',['session','selection','fields','deleted'])
def test_cleanup_preserves_surviving_original_owner_after_context_drift(qt_test_scope,monkeypatch,change):
    with host(qt_test_scope,editor=False) as o:
        h=o.h;original=(h.session,h.selected_key,h.category_fields);created=[];results=[]
        def execute(d):
            created.append(d);d.finished.connect(results.append);d.reject()
            if change=='session':h.session=object()
            elif change=='selection':h.selected_key=('category','changed')
            elif change=='fields':h.category_fields=QWidget()
            else:delete(h)
            return QDialog.Rejected
        with monkeypatch.context() as m:
            m.setattr(owner.CategoryDetailsDialog,'exec',execute);h._focus_category_details()
        assert not o.state.saves and results==[QDialog.Rejected]
        if change!='deleted':
            d=created[0];assert h._category_edit_dialog is d and original[2].parent() is not h.inspector
            h._stage_details();assert not o.state.updates
            h.session,h.selected_key,h.category_fields=original
            # The blocked drift attempt is still a real pending draft;explicit
            # Close revalidates the no-change state before cleanup,not a replay.
            d.reject();assert h._category_edit_dialog is None and results==[QDialog.Rejected]


def test_entry_keeps_already_running_save_unchanged(qt_test_scope):
    with host(qt_test_scope,editor=False) as o:
        task=object();o.h._automatic_save_task=task;o.h._focus_category_details()
        assert o.h._automatic_save_task is task and o.state.flushes==0
        assert o.h._category_edit_dialog is None and not o.state.updates


@pytest.mark.parametrize('pending',[False,True])
def test_explicit_close_adopts_canonical_recovery_without_staging_old_draft(qt_test_scope,monkeypatch,pending):
    with host(qt_test_scope) as o:
        h=o.h
        if pending:h.category_description.setPlainText('Old correction');h._details_timer.stop()
        recovered=SimpleNamespace(**vars(o.record));recovered.description='Recovered saved value'
        h.session=SimpleNamespace(get=lambda _:recovered)
        refreshed=[]
        def refresh(record):
            refreshed.append(record);h._loading_details=True
            try:h.category_description.setPlainText(record.description)
            finally:h._loading_details=False
        h._refresh_staged_category_inspector=refresh
        with monkeypatch.context() as m:
            m.setattr(owner.QMessageBox,'question',lambda *a:owner.QMessageBox.No)
            o.d.reject()
        if pending:
            assert not o.results and h.category_description.toPlainText()=='Old correction'
            with monkeypatch.context() as m:
                m.setattr(owner.QMessageBox,'question',lambda *a:owner.QMessageBox.Yes);o.d.reject()
            assert refreshed==[recovered] and h.category_description.toPlainText()=='Recovered saved value'
        assert o.results==[QDialog.Rejected] and not o.state.updates and not o.state.saves


def test_reading_opened_by_readiness_callback_still_refuses_result(qt_test_scope):
    with host(qt_test_scope) as o:
        readers=[]
        def ready():
            if not readers:r=Reading(o.d);r.show();readers.append(r)
            return True
        o.d._can_close=ready;o.d.reject()
        assert not o.results and o.d.isVisible()
        readers[0].refuse=False;readers[0].close();assert not o.results
        o.d.reject();assert o.results==[QDialog.Rejected] and not o.state.updates


def test_assembled_editor_closes_once_after_canonical_context_recovery(qt_test_scope,monkeypatch):
    with host(qt_test_scope,editor=False) as o:
        results=[]
        def execute(d):
            d.finished.connect(results.append)
            o.h.session=SimpleNamespace(get=lambda _:o.record)
            d.reject();return QDialog.Rejected
        with monkeypatch.context() as m:
            m.setattr(owner.CategoryDetailsDialog,'exec',execute);o.h._focus_category_details()
        assert results==[QDialog.Rejected] and o.h._category_edit_dialog is None
        assert o.h.category_fields.parent() is o.h.inspector and not o.state.updates


def test_staging_cannot_follow_fields_into_a_replacement_window(qt_test_scope,monkeypatch):
    with host(qt_test_scope) as o:
        foreign=QWidget();fields=o.h.category_fields
        def settle(_):fields.setParent(foreign);return True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle);o.h._stage_details()
        assert not o.state.updates and o.d._draft_pending
        fields.setParent(o.d)


def test_cleanup_never_steals_fields_from_a_replacement_owner(qt_test_scope,monkeypatch):
    from PySide6.QtWidgets import QScrollArea
    with host(qt_test_scope,editor=False) as o:
        foreign=QWidget();created=[];fields=o.h.category_fields;results=[]
        def execute(d):
            created.append(d);d.finished.connect(results.append);d.reject()
            fields.setParent(foreign);return QDialog.Rejected
        with monkeypatch.context() as m:
            m.setattr(owner.CategoryDetailsDialog,'exec',execute);o.h._focus_category_details()
        d=created[0];assert fields.parent() is foreign and o.h._category_edit_dialog is d
        scroll=d.findChild(QScrollArea);fields.setParent(scroll.viewport());d.reject()
        assert o.h._category_edit_dialog is None and results==[QDialog.Rejected] and not o.state.saves
