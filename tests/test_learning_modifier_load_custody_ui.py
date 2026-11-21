"""Original compatibility owner;memory-only stock tasks,metadata and isolated reading."""
from pathlib import Path
from types import SimpleNamespace as NS
from threading import Event
import os
import pytest
from PySide6.QtCore import Qt,QThreadPool
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font

class Pool:
    def __init__(self,mode='queued'):self.mode=mode;self.attempts=[];self.accepted=[]
    def start(self,task):
        self.attempts.append(task)
        if self.mode=='before-error':raise RuntimeError('Synthetic dispatch acceptance unknown')
        self.accepted.append(task)
        if self.mode=='after-error':raise RuntimeError('Synthetic dispatch returned uncertain')

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from qt_app import knowledge_page as ui
    actors=[];forbidden_calls=[]
    def forbidden(*a,**kw):forbidden_calls.append(True);pytest.fail('No actual KnowledgePage,policy save/Undo or private Knowledge reads')
    for name in ('__init__','_apply_modifier_compatibility_request','_undo_last_modifier_compatibility_batch'):
        monkeypatch.setattr(ui.KnowledgePage,name,forbidden)
    def make(mode='queued',show=True,use_service=True):
        calls=[];pool=Pool(mode);base=NS(id='base',display='Synthetic Base',category='synthetic')
        record=NS(id='synthetic-modifier',display='Synthetic modifier');modifier=NS(group='synthetic-group')
        entry=NS(tag_id='base',policy_fingerprint='synthetic-policy',source_label='Synthetic reviewed policy',source_kind='synthetic',
            is_migration=False,needs_source_review=False,reviewed_at='',provenance_source='synthetic',needs_evidence_review=True,
            evidence_label='Synthetic reviewed evidence',evidence_reason='Memory metadata only')
        raw=(entry,)
        def load(**kw):calls.append(kw);return raw
        service=NS(base_entries=load)
        foundation=NS(modifier_policy_base_entries=lambda *a,**kw:load(**kw),canonical_modifier_group=lambda group,categories:group,modifier_group_label=lambda group,categories:'Synthetic group')
        knowledge=NS(tags={'base':base},identity_names=lambda row:(row.display,));categories=NS(path_label=lambda key:'Synthetic Category')
        d=ui.ModifierCompatibilityDialog(knowledge,categories,foundation,record,modifier,policy_service=service if use_service else None,pool=pool)
        finished=[];d.finished.connect(finished.append);o=NS(d=d,pool=pool,calls=calls,raw=raw,record=record,modifier=modifier,knowledge=knowledge,categories=categories,service=service,foundation=foundation,finished=finished,scope=qt_test_scope)
        actors.append(o)
        if show:qt_test_scope.show(d,size=(1120,720));wait_for(lambda:bool(pool.attempts))
        return o
    o=make();o.make=make;yield o
    assert not forbidden_calls
    for a in reversed(actors):
        d=a.d
        if not isValid(d):continue
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        if d._load_task is not None:
            task=d._load_task;task.cancel()
            if not task.is_finished():task.run()
            d._poll_compatibility_load()
        d._load_poll_timer.stop();delete(d)

def finish(o):o.d._load_task.run();o.d._poll_compatibility_load()

@pytest.mark.parametrize('use_service',[False,True])
def test_dispatch_freezes_original_query_and_retains_task_through_callable_marker(owner,use_service):
    o=owner if use_service else owner.make(use_service=False);d=o.d;task=d._load_task
    assert o.pool.attempts==[task] and not o.calls and d.model.rowCount()==0
    assert d._load_receipt['task'] is task
    emitted=task._emit
    def before_marker(signal,*args):
        emitted(signal,*args)
        assert not task.is_finished() and d._load_task is task and not d._loaded
        assert d._load_receipt['outcome'][1] is o.raw and not o.finished
    task._emit=before_marker;task.run()
    assert d._load_task is task and d.model.rowCount()==0
    d._poll_compatibility_load()
    assert d._loaded and d._load_task is None and d.model.rowCount()==1 and d._load_receipt['presented']
    assert o.calls==[{'group':'synthetic-group',**({'value_id':'synthetic-modifier'} if use_service else {})}]
    assert d.original_ids()==('base',);d.reject();assert o.finished==[QDialog.Rejected]

def test_reject_before_queued_startup_dispatches_nothing(owner):
    o=owner.make(show=False);d=o.d;d.reject();d._start_load();o.scope.settle(2)
    assert o.finished==[QDialog.Rejected] and not o.pool.attempts and not o.calls and d._load_task is None

def test_reading_refusal_before_startup_does_not_dispatch_or_replay(owner):
    o=owner.make(show=False);d=o.d;r=Reading(d,'collectigenLearningLibraryOwner');d._start_load()
    assert not o.pool.attempts and not d._load_attempted and 'not started' in d.load_status.text()
    r.refuse=False;r.close();d.reject();o.scope.settle(2)
    assert o.finished==[QDialog.Rejected] and not o.pool.attempts

@pytest.mark.parametrize('route',['accept','done-accept','reject','done-reject','escape','close'])
def test_result_routes_cannot_complete_before_callable_terminal(owner,route):
    d=owner.d;task=d._load_task
    if route=='accept':d.accept()
    elif route=='done-accept':d.done(QDialog.Accepted)
    elif route=='reject':d.reject()
    elif route=='done-reject':d.done(QDialog.Rejected)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:d.close()
    assert not owner.finished and d.isVisible() and d._load_task is task
    cancelling=route not in ('accept','done-accept');assert task.is_cancelled()==cancelling
    task.run();d._poll_compatibility_load()
    if cancelling:
        assert owner.finished==[QDialog.Rejected] and not owner.calls and d._load_receipt['outcome'] is None
    else:
        assert not owner.finished and d._loaded;d.accept();d.accept();assert owner.finished==[QDialog.Accepted]

@pytest.mark.parametrize('phase',['queued','running','signal'])
def test_cancel_retains_delivered_only_without_claiming_undisclosed_outcome(owner,phase):
    d=owner.d;task=d._load_task;emitted=task._emit
    if phase=='queued':d.reject()
    elif phase=='running':
        original=task.callable
        def running():
            d.reject();assert not owner.finished and task.is_cancelled();return original()
        task.callable=running
    else:
        def signal(signal,*args):
            emitted(signal,*args);d.reject();assert not owner.finished and d._load_receipt['outcome'][1] is owner.raw
        task._emit=signal
    task.run();d._poll_compatibility_load()
    assert owner.finished==[QDialog.Rejected] and d._load_receipt['task'] is task and d._load_receipt['callable_terminal']
    assert (d._load_receipt['outcome'] is not None)==(phase=='signal')
    assert len(owner.pool.attempts)==1

@pytest.mark.parametrize('kind',['complete','failed'])
def test_terminal_marker_waits_for_delayed_queued_signal(owner,kind):
    d=owner.d;task=d._load_task;pending=[]
    if kind=='failed':
        def fail():raise RuntimeError('Synthetic policy load unavailable')
        task.callable=fail
    task._emit=lambda signal,*args:pending.append((signal,args));task.run();d._poll_compatibility_load()
    assert task.is_finished() and d._load_task is task and d._load_receipt['outcome'] is None and not d._loaded
    assert 'waiting for its result' in d.load_status.text()
    pending[0][0].emit(*pending[0][1]);d._poll_compatibility_load()
    assert d._load_task is None and d._load_receipt['outcome'][0]==kind and d._load_receipt['presented']
    if kind=='failed':assert 'unavailable' in d.load_status.text() and not d._loaded
    else:assert d._loaded

def test_late_delivered_result_after_close_is_retained_without_reopening(owner):
    d=owner.d;task=d._load_task;pending=[];task._emit=lambda signal,*args:pending.append((signal,args));task.run()
    d.reject();assert owner.finished==[QDialog.Rejected] and d._load_receipt['outcome'] is None
    pending[0][0].emit(*pending[0][1])
    assert d._load_receipt['outcome'][1] is owner.raw and not d._loaded and not d.isVisible() and len(owner.pool.attempts)==1

@pytest.mark.parametrize('mode',['before-error','after-error'])
def test_uncertain_start_retains_same_attempt_without_resubmission(owner,mode):
    o=owner.make(mode);d=o.d;task=d._load_task
    assert d._load_receipt['admission_error'] and d._load_receipt['task'] is task
    d._start_load();d._poll_compatibility_load();d.accept();d.reject();d._poll_compatibility_load()
    assert not o.finished and d._load_task is task and len(o.pool.attempts)==1 and not task.is_finished()
    assert not o.calls
    if mode=='after-error':
        task.run();d._poll_compatibility_load();assert o.finished==[QDialog.Rejected]
    else:assert 'unconfirmed' in d.load_status.text()

@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_precedes_cancellation_and_requires_explicit_retry(owner,marker):
    d=owner.d;task=d._load_task;r=Reading(d,marker);d.reject()
    assert not task.is_cancelled() and not owner.finished and not d._load_close_requested
    r.refuse=False;r.close();d._poll_compatibility_load();assert not task.is_cancelled()
    d.reject();assert task.is_cancelled() and not owner.finished
    task.run();d._poll_compatibility_load();assert owner.finished==[QDialog.Rejected] and not owner.calls

def test_late_reading_refusal_after_cancel_does_not_loop_or_project(owner,monkeypatch):
    d=owner.d;task=d._load_task;d.reject();r=Reading(d,'collectigenLearningLibraryOwner');calls=[];original=helper.close_learning_libraries
    monkeypatch.setattr(helper,'close_learning_libraries',lambda owner:(calls.append(owner),original(owner))[1])
    task.run();d._poll_compatibility_load();count=len(calls)
    for _ in range(4):d._poll_compatibility_load()
    assert count==1 and len(calls)==count and not owner.finished and d._load_receipt['task'] is task
    r.refuse=False;r.close();d._poll_compatibility_load();assert not owner.finished
    d.reject();assert owner.finished==[QDialog.Rejected] and not d._loaded

@pytest.mark.parametrize('mutation',['service','knowledge','record','group','source-id','parent'])
def test_source_replacement_cannot_retarget_dispatch_or_present_old_result(owner,mutation):
    d=owner.d;task=d._load_task
    if mutation=='service':d.policy_service=NS(base_entries=lambda **kw:pytest.fail('Retargeted service'))
    elif mutation=='knowledge':d.knowledge=NS(tags={})
    elif mutation=='record':d.modifier_record=NS(id='changed',display='Changed')
    elif mutation=='group':d.modifier.group='changed'
    elif mutation=='source-id':d.modifier_record.id='changed'
    else:
        parent=QDialog();d.setParent(parent)
    task.run();d._poll_compatibility_load()
    assert owner.calls==[{'group':'synthetic-group','value_id':'synthetic-modifier'}]
    assert not d._loaded and not owner.finished and d._load_receipt['outcome'][1] is owner.raw
    assert d._load_projection_hold and d.model.rowCount()==0
    d.accept();assert not owner.finished;d.reject();assert owner.finished==[QDialog.Rejected]
    if mutation=='parent':d.setParent(None);delete(parent)

def test_duplicate_and_stale_callbacks_cannot_replace_receipt(owner):
    d=owner.d;task=d._load_task
    d._retain_compatibility_load(object(),'complete',('stale',));assert d._load_receipt['outcome'] is None
    task.run();raw=d._load_receipt['outcome'];d._retain_compatibility_load(task,'failed','Duplicate failure')
    assert d._load_receipt['outcome'] is raw
    d._poll_compatibility_load();assert d._loaded and d._load_receipt['outcome'] is raw and len(owner.calls)==1

def test_uncertain_start_can_resolve_only_from_same_tasks_actual_terminal_return(owner):
    o=owner.make('after-error');d=o.d;task=d._load_task;task.run();d._poll_compatibility_load()
    assert d._loaded and d._load_receipt['outcome'][1] is o.raw and d._load_receipt['admission_error']
    assert d._load_task is None and len(o.calls)==1 and o.pool.attempts==[task]
    d.reject();assert o.finished==[QDialog.Rejected]

@pytest.mark.parametrize('mutation',['reentry','source'])
def test_nested_reading_cannot_cancel_or_finish_under_changed_context(owner,monkeypatch,mutation):
    d=owner.d;task=d._load_task;original=helper.close_learning_libraries;seen=[]
    def settle(parent):
        if parent is d and not seen:
            seen.append(True)
            if mutation=='reentry':d.reject()
            else:d.modifier_record=NS(id='changed',display='Changed during reading')
        return original(parent)
    monkeypatch.setattr(helper,'close_learning_libraries',settle);d.reject()
    assert not owner.finished
    assert task.is_cancelled()==(mutation=='reentry')
    if mutation=='source':assert 'changed while reading' in d.load_status.text()

def test_active_help_search_prevents_load_cancellation_without_replaying_close(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;task=d._load_task;entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:modifier-load','Synthetic load','## Loading\n\nMemory scope only.','synthetic:G83A')])
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic Help search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held)
    search=helper.LearningHelpSearchDialog(d,topics=topics);owner.scope.show(search,size=(800,550))
    try:
        QTest.keyClicks(search.query,'loading');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        d.reject();assert not owner.finished and not task.is_cancelled()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not owner.finished and not task.is_cancelled()
        d.reject();task.run();d._poll_compatibility_load();assert owner.finished==[QDialog.Rejected] and not owner.calls
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)

@pytest.mark.parametrize('failure',['before-rows','after-rows','source-during-rows'])
def test_projection_failure_retains_raw_and_keeps_partial_controls_inert(owner,monkeypatch,failure):
    d=owner.d;task=d._load_task;original=d._refresh
    def broken(*a):
        if failure!='before-rows':original(*a)
        if failure=='source-during-rows':d.modifier_record=NS(id='changed',display='Changed');return
        raise RuntimeError('Synthetic projection failed')
    monkeypatch.setattr(d,'_refresh',broken);task.run();d._poll_compatibility_load()
    assert d._load_receipt['outcome'][1] is owner.raw and d._load_task is task and d._load_projection_hold
    assert not d.results.isEnabled() and not d._loaded
    if d.model.rowCount():d.results.selectionModel().select(d.model.index(0,0),d.results.selectionModel().SelectionFlag.Select|d.results.selectionModel().SelectionFlag.Rows)
    d._update_actions();assert all(not b.isEnabled() for b in (d.add_button,d.retain_button,d.remove_button,d.remove_matching_button,d.undo_button,d.save_button))
    assert not d._added_ids and not d._reviewed_ids and not d._removed_ids
    d._poll_compatibility_load();assert len(owner.calls)==1
    d.reject();assert owner.finished==[QDialog.Rejected]

def test_real_stock_task_uses_only_bounded_memory_callable_and_keeps_ui_responsive(owner):
    d=owner.d;task=d._load_task;entered,release=Event(),Event();pool=QThreadPool();pool.setMaxThreadCount(1);task.setAutoDelete(False);original=task.callable
    def held():entered.set();assert release.wait(10);return original()
    task.callable=held
    try:
        pool.start(task);wait_for(entered.is_set);QTest.qWait(30);assert d.isVisible() and not task.is_finished()
        d.reject();assert not owner.finished and task.is_cancelled()
        release.set();wait_for(task.is_finished);wait_for(lambda:owner.finished==[QDialog.Rejected])
        assert len(owner.calls)==1 and d._load_receipt['outcome'] is None
    finally:release.set();assert pool.waitForDone(2000)

def test_loading_reuses_moving_unknown_progress_and_elapsed_feedback(owner):
    d=owner.d;bar=d.load_activity;phase=bar._phase
    assert bar.active and bar.isVisible() and 'unknown' in bar.accessibleDescription()
    QTest.qWait(160)
    if bar._motion_enabled():assert bar._phase!=phase and bar._timer.isActive()
    else:assert not bar._timer.isActive()
    assert 'elapsed' in d.load_status.text()
    finish(owner);assert not bar.active and not bar.isVisible() and not bar._timer.isActive()

@pytest.mark.parametrize('phase',['before-cancel','before-projection'])
@pytest.mark.parametrize('failed_save',[False,True])
def test_actual_notes_preserve_load_and_outcome_without_replay(owner,monkeypatch,library,phase,failed_save):
    d=owner.d;task=d._load_task
    lib=helper.show_learning_library(d,context='modifier-batch-preview');wait_for(lambda:lib._task is None and lib._reader is not None)
    lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic compatibility load note')
    save=library[0].save_note;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    if phase=='before-cancel':d.reject();assert not task.is_cancelled() and not owner.calls
    else:
        task.run();d._poll_compatibility_load();assert d._load_receipt['outcome'][1] is owner.raw and not d._loaded
    assert not owner.finished and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close()
    d._poll_compatibility_load();assert not owner.finished
    if phase=='before-cancel':d.reject();task.run();d._poll_compatibility_load();assert owner.finished==[QDialog.Rejected] and not owner.calls
    else:
        assert not d._loaded;d.accept();assert not owner.finished;d._poll_compatibility_load();assert d._loaded;d.accept();assert owner.finished==[QDialog.Accepted] and len(owner.calls)==1

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('state',['loading','cancel-wait','reading-refused','result','failed','uncertain'])
def test_load_custody_visible_states(owner,theme,state,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);o=owner.make('before-error') if state=='uncertain' else owner;d=o.d
    if state=='cancel-wait':d.reject()
    elif state=='reading-refused':Reading(d,'collectigenLearningLibraryOwner');d.reject()
    elif state=='result':finish(o)
    elif state=='failed':
        def fail():raise RuntimeError('Synthetic policy load unavailable')
        d._load_task.callable=fail;finish(o)
    d._poll_compatibility_load();capture(d,theme+'-modifier-load',state)
    if state in ('uncertain','reading-refused'):
        button=next(b for b in d.findChildren(QPushButton) if b.text()=='More Status')
        QTest.mouseClick(button,Qt.LeftButton)
        assert d.load_status.isVisible()
        capture(d,theme+'-modifier-load',state+'-details')
