"""Early Recycle intent/consent/handoff guards;spies and fake dialogs only."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Qt,Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from test_learning_recycle_task_custody_ui import owner,begin_read,run,terminal,read
from test_learning_recycle_purge_receipt_ui import recycle
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def intents(owner,monkeypatch):
    from qt_app import recycle_bin_dialog as m
    o=owner;o.effects=[];o.handoffs=[];o.dialogs=[]
    o.state.settings.active_library_id='synthetic-library'
    o.state.settings.library_profiles=[]
    o.d._selected_record_ids=lambda:('one',)
    o.service.record=lambda key:o.effects.append(('record',key)) or o.records[0]
    o.service.preview_purge=lambda ids:o.effects.append(('preview-purge',ids)) or o.plan
    monkeypatch.setattr(o.d,'_start_purge',lambda plan:o.effects.append(('purge-dispatch',plan)))
    monkeypatch.setattr(o.d,'_review_record_action',lambda *a,**k:o.effects.append(('review',a,k)))
    monkeypatch.setattr(o.d,'_start_audit',lambda:o.effects.append(('audit-dispatch',o.d._audit_roots)))
    monkeypatch.setattr(o.d,'_confirm_exact_after_reading',lambda *a,**k:o.effects.append(('consent',a)) or True)
    monkeypatch.setattr(m.QFileDialog,'getExistingDirectory',lambda *a:o.effects.append(('picker',)) or 'D:/Synthetic/Chosen')
    class Picker:
        callback=None
        def __init__(self,*a,**k):o.effects.append(('library-picker',));self.profile=NS(root='D:/Synthetic/Library')
        def exec(self):
            if Picker.callback:Picker.callback()
            return QDialog.Accepted
    monkeypatch.setattr(m,'LibraryDestinationDialog',Picker);o.Picker=Picker;o.module=m
    return o


def invoke(o,name):
    d=o.d
    if name=='focus':return d.focus_record_ids(('one',))
    if name=='record-page':return d._change_recycle_page(1)
    if name=='audit-page':return d._change_audit_page(1)
    return getattr(d,name)()


@pytest.mark.parametrize('name',['refresh_records','restore_selected','route_selected_ingest','route_selected_library',
    'purge_selected','audit_managed','audit_folder','recycle_selected_orphans','focus','show_all_records','record-page','audit-page'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_precedes_all_entry_effects(intents,name,marker):
    o=intents;before=len(o.refreshes);scope=o.d._task_scope();r=read(o,marker)
    invoke(o,name)
    assert r.isVisible() and not o.effects and len(o.refreshes)==before and o.d._task_scope()==scope
    r.refuse=False;r.close();assert not o.effects and len(o.refreshes)==before


@pytest.mark.parametrize('change',['source','selection','profiles','picker','consent'])
def test_change_during_reader_close_abandons_before_record_or_picker(intents,change,monkeypatch):
    o=intents;r=read(o);r.refuse=False;original=r.closeEvent
    def mutate(event):
        if change=='source':o.state.recycle=NS()
        elif change=='selection':o.d._selected_record_ids=lambda:('two',)
        elif change=='profiles':o.state.settings.library_profiles=[{'id':'changed','root':'D:/Synthetic/Other'}]
        elif change=='picker':monkeypatch.setattr(o.module.QFileDialog,'getExistingDirectory',lambda *a:pytest.fail('Rebound picker'))
        else:o.d._confirm_exact=lambda *a,**k:pytest.fail('Rebound consent')
        original(event)
    r.closeEvent=mutate;o.d.audit_folder()
    assert not o.effects
    if change=='profiles':assert o.state.settings.library_profiles[0]['id']=='changed'


@pytest.mark.parametrize('change',['selection','profiles','source','new-reader','hidden-reader'])
def test_confirmed_purge_never_dispatches_after_modal_context_change(intents,change,monkeypatch):
    o=intents
    def confirm(*args,**kwargs):
        o.effects.append(('consent',))
        if change=='selection':o.d._selected_record_ids=lambda:('two',)
        elif change=='profiles':o.state.settings.library_profiles=[{'id':'changed'}]
        elif change=='source':o.state.recycle=NS()
        else:
            r=read(o)
            if change=='hidden-reader':r.refuse=False;r.close()
        return True
    monkeypatch.setattr(o.d,'_confirm_exact_after_reading',confirm);o.d.purge_selected()
    assert not any(e[0]=='purge-dispatch' for e in o.effects)
    assert o.effects[0][0]=='preview-purge'


@pytest.mark.parametrize('kind',['folder','library'])
@pytest.mark.parametrize('change',['selection','profiles','source','new-reader','error'])
def test_picker_return_rechecks_scope_and_preserves_changed_settings(intents,kind,change,monkeypatch):
    o=intents
    def mutate():
        if change=='selection':o.d._selected_record_ids=lambda:('two',)
        elif change=='profiles':o.state.settings.library_profiles=[{'id':'saved-child-change'}]
        elif change=='source':o.state.recycle=NS()
        elif change=='new-reader':read(o)
        else:raise OSError('Synthetic picker failure')
    if kind=='folder':
        def picker(*args):o.effects.append(('picker',));mutate();return 'D:/Synthetic/Chosen'
        monkeypatch.setattr(o.module.QFileDialog,'getExistingDirectory',picker);o.d.audit_folder()
    else:o.Picker.callback=mutate;o.d.route_selected_library()
    assert not any(e[0] in ['audit-dispatch','review'] for e in o.effects)
    if change=='profiles':assert o.state.settings.library_profiles==[{'id':'saved-child-change'}]


def test_unchanged_library_picker_and_audit_scope_have_explicit_single_dispatch(intents):
    o=intents;o.d.route_selected_library()
    assert [e[0] for e in o.effects]==['record','library-picker','review']
    o.effects.clear();o.d.audit_folder()
    assert [e[0] for e in o.effects]==['picker','audit-dispatch']
    assert o.d._audit_roots==(Path('D:/Synthetic/Chosen'),)


def test_reentrant_picker_cannot_close_or_start_another_action(intents):
    o=intents
    def reenter():o.d.reject();o.d.accept();o.d.purge_selected();o.d.audit_folder()
    o.Picker.callback=reenter;o.d.route_selected_library()
    assert not o.finished and [e[0] for e in o.effects]==['record','library-picker','review']


def test_record_reader_source_change_stops_before_next_record(intents):
    o=intents;o.d._selected_record_ids=lambda:('one','two')
    def record(key):o.effects.append(('record',key));o.state.recycle=NS();return o.records[0]
    o.service.record=record;o.d.restore_selected()
    assert o.effects==[('record','one')]


def test_abandoned_filter_timer_never_replays_after_reading(intents):
    o=intents;before=len(o.refreshes);r=read(o)
    o.d.search.setText('Synthetic changed filter');assert not o.d.search_timer.isActive()
    r.refuse=False;r.close();QTest.qWait(180)
    assert len(o.refreshes)==before and o.d.search.text()=='Synthetic changed filter'
    o.d.refresh_records();assert len(o.refreshes)==before+1


def test_native_filter_gesture_is_consumed_and_fresh_input_works(intents):
    o=intents;r=read(o);d=o.d;d.activateWindow();d.search.setFocus();QTest.keyClicks(d.search,'x')
    assert d.search.text()=='' and r.isVisible()
    r.refuse=False;r.close();assert d.search.text()==''
    QTest.keyClicks(d.search,'x');assert d.search.text()=='x'
    d.search_timer.stop()


def test_focus_and_paging_preserve_exact_controlled_scope(intents):
    o=intents;o.d.focus_record_ids(('one',));assert o.d._record_scope==('one',)
    assert o.refreshes[-1]['record_ids']==('one',)
    o.d.show_all_records();assert o.d._record_scope is None and 'record_ids' not in o.refreshes[-1]
    with pytest.raises(ValueError):o.d.focus_record_ids(())


class HistorySignals(QObject):
    busyChanged=Signal(bool)


@pytest.mark.parametrize('boundary',['page','validate_root'])
def test_reader_opened_by_record_load_stops_following_read_and_publication(intents,monkeypatch,boundary):
    o=intents;service=o.state.recycle;calls=[]
    original_page=service.page;original_root=service.validate_root
    def page(*args,**kwargs):
        calls.append('page');value=original_page(*args,**kwargs)
        if boundary=='page':read(o)
        return value
    def root(*args,**kwargs):
        calls.append('root');value=original_root(*args,**kwargs)
        if boundary=='validate_root':read(o)
        return value
    monkeypatch.setattr(service,'page',page);monkeypatch.setattr(service,'validate_root',root)
    o.d.recycle_status.setText('Original display')
    o.d.refresh_records()
    assert calls==(['page'] if boundary=='page' else ['page','root'])
    assert o.d.recycle_status.text()=='Original display'


@pytest.mark.parametrize('change',['none','source','profiles','reading','closed'])
def test_owned_history_return_is_retained_without_foreign_adoption(intents,change,monkeypatch):
    o=intents;calls=[];history=HistorySignals()
    def open_history(*args,**kwargs):o.handoffs.append(kwargs);return history
    monkeypatch.setattr(o.module,'open_recycle_history',open_history)
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{'one':NS()})
    assert len(o.handoffs)==1
    monkeypatch.setattr(o.d,'_history_restored_after_reading',calls.append)
    if change=='source':o.state.recycle=NS()
    elif change=='profiles':o.state.settings.library_profiles=[{'id':'new'}]
    elif change=='reading':read(o)
    elif change=='closed':o.d._recycle_closed=True
    outcomes=(NS(status='complete',previous_path=None,current_path=None),)
    o.handoffs[0]['on_outcomes'](outcomes)
    assert o.d._recycle_history_returns[-1]['raw_outcomes'] is outcomes
    assert calls==([outcomes] if change=='none' else [])


def test_history_busy_return_can_enable_parent_after_owned_selection_changes(intents,monkeypatch):
    o=intents;history=HistorySignals();monkeypatch.setattr(o.module,'open_recycle_history',lambda *a,**k:history)
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{})
    o.d._selected_record_ids=lambda:();history.busyChanged.emit(False)
    assert o.d.tabs.isEnabled()


def test_history_duplicate_cannot_replay_abandoned_or_completed_adoption(intents,monkeypatch):
    o=intents;calls=[];history=HistorySignals()
    def open_history(*args,**kwargs):o.handoffs.append(kwargs);return history
    monkeypatch.setattr(o.module,'open_recycle_history',open_history)
    monkeypatch.setattr(o.d,'_history_restored_after_reading',calls.append)
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{})
    callback=o.handoffs[0]['on_outcomes'];outcomes=(NS(status='complete',operation_id='one'),)
    r=read(o);callback(outcomes);assert not calls
    r.refuse=False;r.close();callback(outcomes);assert not calls
    changed=(NS(status='complete',operation_id='two'),);callback(changed);callback(changed)
    # Closing a newly opened reader does not revive the abandoned origin.
    assert not calls and o.d._recycle_history_returns[-1]['duplicate_delivery']
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{})
    callback=o.handoffs[-1]['on_outcomes'];callback(changed);callback(changed)
    assert calls==[changed] and o.d._recycle_history_returns[-1]['duplicate_delivery']


@pytest.mark.parametrize('change',['source','reading'])
def test_history_factory_return_cannot_adopt_changed_parent(intents,monkeypatch,change):
    o=intents;history=HistorySignals();busy=[]
    def open_history(*args,**kwargs):
        o.handoffs.append(kwargs)
        if change=='source':o.state.recycle=NS()
        else:read(o)
        return history
    monkeypatch.setattr(o.module,'open_recycle_history',open_history)
    monkeypatch.setattr(o.d,'_history_busy_changed',busy.append)
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{})
    assert not busy and len(o.handoffs)==1
    values=(NS(status='complete'),);o.handoffs[0]['on_outcomes'](values)
    assert o.d._recycle_history_returns[-1]['raw_outcomes'] is values
    assert o.d._recycle_history_returns[-1]['presentation_held']


def test_history_display_source_change_keeps_original_evidence_and_status(intents,monkeypatch):
    o=intents;history=HistorySignals()
    def open_history(*args,**kwargs):o.handoffs.append(kwargs);return history
    monkeypatch.setattr(o.module,'open_recycle_history',open_history)
    o.d._open_reviewed_recycle_history((o.records[0],),'restore_origin',None,None,{})
    def display(outcomes):o.state.recycle=NS()
    monkeypatch.setattr(o.d,'_history_restored_after_reading',display)
    values=(NS(status='complete'),);o.handoffs[0]['on_outcomes'](values)
    row=o.d._recycle_history_returns[-1]
    assert row['raw_outcomes'] is values and row['presentation_held'] and o.d._recycle_hold


@pytest.mark.parametrize('route',['exact','route'])
def test_existing_confirmation_defaults_stay_cancel(intents,monkeypatch,route):
    o=intents
    class Button:
        def __init__(self,text):self.text=text;self.enabled=True
        def setEnabled(self,value):self.enabled=value
    class Box:
        Critical=1;Question=2;NoButton=0;DestructiveRole=3;AcceptRole=4;Cancel=5
        def __init__(self,*args):self.buttons=[];self.check=None
        def addButton(self,text,*args):b=Button(text);self.buttons.append(b);return b
        def setDefaultButton(self,b):self.default=b
        def setEscapeButton(self,b):self.escape=b
        def setDetailedText(self,text):pass
        def setCheckBox(self,check):self.check=check
        def exec(self):
            assert self.default.text==self.Cancel and self.escape is self.default
            if self.check is not None:assert not self.check.isChecked() and not self.buttons[0].enabled
            return 0
        def clickedButton(self):return self.default
    monkeypatch.setattr(o.module,'QMessageBox',Box)
    if route=='exact':
        # Exercise the unchanged original confirmation body,not the fixture spy.
        from qt_app.recycle_bin_dialog import RecycleBinDialog
        monkeypatch.setattr(o.d,'_confirm_exact_after_reading',RecycleBinDialog._confirm_exact_after_reading.__get__(o.d))
        assert not o.d._confirm_exact('Synthetic','Review','Synthetic paths','Delete',destructive=True,boundary_required=True)
    else:
        plan=NS(transfer=NS(members=(),required_bytes=0,mode='copy'),boundary_decision=NS(requires_explicit_confirmation=True))
        assert o.d._confirm_route('Synthetic',(plan,),Path('D:/Synthetic'))==(False,False)


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_reading_hold_scope_drift_and_explicit_retry(intents,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=intents;apply_theme(o.scope.app,theme);r=read(o)
    o.d.purge_selected();o.scope.settle();capture(o.d,'recycle-intents',theme+'_01_reading_hold')
    assert not o.effects
    r.refuse=False;r.close();o.scope.settle();assert not o.effects
    o.d.purge_selected();o.scope.settle();capture(o.d,'recycle-intents',theme+'_02_explicit_review')
    assert [e[0] for e in o.effects]==['preview-purge','consent','purge-dispatch']
