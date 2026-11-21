"""Retained Training return custody; controlled tasks/DTOs, no process or index I/O."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox

from core.training_process import TrainingProcessPlan,TrainingProcessResult
from core.training_run_index import TrainingRunRecord
from core.training_run_recovery import IndexedTrainingReview,RestoredTrainingContext
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal()


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from qt_app import training_restore_dialog as m
    tasks=[];timers=[];cancelled=[];finished=[];published=[];calls=[];readers=[]
    class Task:
        on_start=None
        def __init__(self,jobs,label,operation,**kw):
            self.operation=operation;self.label=label;self.signals=Signals();self.job_id='synthetic-restore-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
    monkeypatch.setattr(m,'CoordinatedCallTask',Task)
    monkeypatch.setattr(m.QTimer,'singleShot',lambda _delay,callback:timers.append(callback))
    plan=TrainingProcessPlan('1'*32,'D:/Synthetic/runs',(1,2),'selected-run',('python.exe',),(),'a'*64)
    record=TrainingRunRecord(plan.run_id,'readiness','D:/Synthetic/readiness.json','b'*64,plan.fingerprint,str(plan.destination),latest_journal_tip='e'*64)
    review=IndexedTrainingReview(record,plan,{})
    o=NS(module=m,Task=Task,tasks=tasks,timers=timers,cancelled=cancelled,finished=finished,published=published,calls=calls,readers=readers,plan=plan,review=review,scope=qt_test_scope)
    o.context=RestoredTrainingContext(review)
    def restore(*a,**kw):calls.append(('open',a,kw));return o.context
    def recover(*a,**kw):calls.append(('recover',a,kw));return o.result
    def saved(*a,**kw):calls.append(('saved',a,kw));return o.saved
    monkeypatch.setattr(m,'restore_training_context',restore)
    monkeypatch.setattr(m,'recover_plan_process',recover)
    monkeypatch.setattr(m,'note_outcome',saved)
    monkeypatch.setattr(m,'TrainingProcessService',lambda:NS(synthetic=True))
    monkeypatch.setattr(m.TrainingRunJournal,'read',lambda *a:pytest.fail('No original journal read authorized'))
    o.result=TrainingProcessResult('cancelled',plan.destination,'Synthetic stopped',0,True,'f'*64);o.saved=True
    d=m.TrainingRestoreDialog(NS(),plan.run_id,'c'*64,NS(cancel=cancelled.append));o.d=d
    d.finished.connect(finished.append);d.restored.connect(published.append);qt_test_scope.show(d,size=(850,420))
    yield o
    for r in readers:r.refuse=False;r.close()
    QDialog.done(d,QDialog.Rejected)


def reading(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def returned(t):return t.operation(NS(cancel_requested=False))


def terminal(t,signal='complete',value=None):
    if signal=='complete':t.signals.complete.emit(value)
    elif signal=='failed':t.signals.failed.emit('Synthetic late terminal failure')
    else:t.signals.cancelled.emit()


def opened(o):
    o.d._open();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v);return v


def begin(o,kind):
    if kind=='recover':opened(o);o.d.recover_button.click()
    else:o.d._open()
    return o.tasks[-1]


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='done':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:o.d.buttons.button(QDialogButtonBox.Close).click()


@pytest.mark.parametrize('kind',['open','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_actual_return_survives_terminal_kind_and_close(owner,kind,signal,closing):
    o=owner;t=begin(o,kind);value=returned(t)
    if closing:o.d.reject();o.d.reject();assert o.cancelled==[t.job_id]
    terminal(t,signal,NS(forged=True));r=o.d._restore_returns[-1]
    assert r['returned'] and r['result'] is value and r['acknowledged'],r['error']
    if kind=='recover':assert o.d._readiness.record.latest_journal_tip==o.result.journal_tip
    assert not o.published and o.finished==([0] if closing else [])
    before=len(o.d._restore_returns)
    for duplicate in ['complete','failed','cancelled']:terminal(t,duplicate)
    assert len(o.d._restore_returns)==before and len(o.finished)==int(closing)


@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_precedes_every_result_and_active_cancellation(owner,route,marker):
    o=owner;t=begin(o,'open');r=reading(o,marker);finish(o,route)
    assert not o.finished and not o.cancelled and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.cancelled
    finish(o,route)
    if route in {'accept','done'}:assert not o.cancelled;o.d.reject()
    assert o.cancelled==[t.job_id];terminal(t,'cancelled');assert o.finished==[0]


@pytest.mark.parametrize('kind',['open','recover'])
def test_start_exception_keeps_original_observer_until_original_terminal(owner,kind):
    o=owner
    if kind=='recover':opened(o)
    def fail(t):raise RuntimeError('Synthetic uncertain admission')
    o.Task.on_start=fail
    o.d._open() if kind=='open' else o.d.recover_button.click()
    t=o.tasks[-1];assert o.d._task is t and o.d._restore_admission_unconfirmed
    o.d.reject();o.d.reject();assert o.cancelled==[t.job_id] and not o.finished
    value=returned(t);terminal(t,'failed');assert o.d._restore_returns[-1]['result'] is value and o.finished==[0]


def test_late_post_completion_start_exception_cannot_resurrect_task(owner):
    o=owner
    def completed(t):
        v=returned(t);terminal(t,value=v);raise RuntimeError('Synthetic late start exception')
    o.Task.on_start=completed;o.d._open()
    assert o.d._task is None and not o.d._restore_admission_unconfirmed and not o.d._restore_start_errors


@pytest.mark.parametrize('closing',[False,True])
def test_execution_handoff_is_one_shot_and_close_does_not_open_next_review(owner,closing):
    o=owner;o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,kind='execution')))
    t=begin(o,'open');v=returned(t)
    if closing:o.d.reject()
    terminal(t,value=v)
    assert o.published==([] if closing else [v]) and o.finished==([0] if closing else [1])
    assert o.d._restore_returns[-1]['result'] is v
    terminal(t,value=v);assert len(o.finished)==1


@pytest.mark.parametrize('kind',['open','recover'])
def test_reading_refuses_projection_then_explicit_review_never_repeats_operation(owner,kind):
    o=owner;t=begin(o,kind);v=returned(t);r=reading(o);terminal(t,value=v)
    row=o.d._restore_returns[-1];assert row['result'] is v and row['validated'] and not row['acknowledged']
    calls=list(o.calls);assert o.d.review_return_button.isEnabled()
    o.d.reject();assert not o.finished
    r.refuse=False;r.close();o.scope.settle(2);assert not row['acknowledged'] and o.calls==calls
    o.d.review_return_button.click();assert row['acknowledged'] and o.calls==calls


@pytest.mark.parametrize('wrong',['untyped','run','destination','saved-flag','stop-flag'])
def test_wrong_returns_do_not_create_checked_context_or_stopped_claim(owner,wrong):
    o=owner
    if wrong in {'saved-flag','stop-flag','destination'}:
        opened(o)
        if wrong=='saved-flag':o.saved=1
        elif wrong=='stop-flag':o.result=replace(o.result,tree_stopped=1)
        else:o.result=replace(o.result,destination=Path('D:/Synthetic/other'))
        o.d.recover_button.click()
    else:
        if wrong=='untyped':o.context=NS(review=o.review)
        else:o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,run_id='2'*32)))
        o.d._open()
    t=o.tasks[-1];v=returned(t);terminal(t,value=v)
    row=o.d._restore_returns[-1];assert row['result'] is v and not row['validated'] and not o.published
    assert o.d._restore_acknowledgement_held and 'held' in o.d.message.text()


@pytest.mark.parametrize('change',['index','jobs','run','revision','review'])
def test_changed_source_keeps_actual_return_without_adoption(owner,change):
    o=owner;t=begin(o,'open');v=returned(t)
    if change in {'index','jobs'}:setattr(o.d,change,NS())
    elif change=='run':o.d.run_id='2'*32
    elif change=='revision':o.d.revision='d'*64
    else:o.d._readiness=replace(o.review)
    terminal(t,value=v)
    row=o.d._restore_returns[-1];assert row['result'] is v and not row['acknowledged'] and not o.published


def test_projection_failure_retains_recovery_and_saved_false_without_recovery_replay(owner,monkeypatch):
    o=owner;opened(o);o.saved=False
    original=o.d._launch
    def launch(label,work,callback):
        attempts=[]
        def projected(value):
            attempts.append(value)
            if len(attempts)==1:raise RuntimeError('Synthetic presentation unavailable')
            callback(value)
        original(label,work,projected)
    monkeypatch.setattr(o.d,'_launch',launch);o.d.recover_button.click();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert o.d._restore_returns[-1]['result']==(o.result,False)
    calls=list(o.calls);o.d.review_return_button.click()
    assert o.calls==calls and 'saved run list needs recovery' in o.d.message.text()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_uncertain_admission_and_retained_projection(owner,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme)
    def fail(t):raise RuntimeError('Synthetic startup unconfirmed')
    o.Task.on_start=fail;o.d._open();capture(o.d,theme+'-training-restore','01_admission_unconfirmed')
    v=returned(o.tasks[-1]);r=reading(o);terminal(o.tasks[-1],value=v)
    assert o.d.review_return_button.property('primary') and not o.d.recover_button.isEnabled()
    capture(o.d,theme+'-training-restore','02_return_held')
    r.refuse=False;r.close();o.d.review_return_button.click()
    assert o.d._readiness is o.review and o.d.recover_button.isEnabled()
    capture(o.d,theme+'-training-restore','03_return_reviewed')


@pytest.mark.parametrize('kind',['open','recover'])
def test_terminal_payload_cannot_invent_actual_return(owner,kind):
    o=owner;t=begin(o,kind);calls=list(o.calls)
    terminal(t,value=o.context if kind=='open' else (o.result,True))
    row=o.d._restore_returns[-1]
    assert not row['returned'] and not row['validated'] and not o.published
    assert o.d._restore_acknowledgement_held and o.calls==calls and not o.finished


def test_projection_after_handoff_failure_never_emits_the_onward_request_twice(owner,monkeypatch):
    o=owner;o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,kind='execution')))
    original=o.d._opened;attempts=[]
    def render(value):
        original(value);attempts.append(value)
        if len(attempts)==1:raise RuntimeError('Synthetic display failed after handoff')
    monkeypatch.setattr(o.d,'_opened',render);o.d._open();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert o.published==[v] and not o.finished and o.d._restore_acknowledgement_held
    calls=list(o.calls);o.d.review_return_button.click()
    assert o.published==[v] and o.finished==[1] and o.calls==calls


def test_cancel_failure_keeps_original_observer_and_does_not_retry_cancel(owner):
    o=owner;t=begin(o,'open');attempts=[]
    def fail(job_id):attempts.append(job_id);raise RuntimeError('Synthetic cancel unavailable')
    o.d.jobs.cancel=fail;o.d.reject();o.d.reject()
    assert o.d._task is t and attempts==[t.job_id] and not o.finished
    v=returned(t);terminal(t,value=v);assert o.finished==[0]


def test_new_reading_and_source_change_during_acknowledgement_cannot_handoff(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,kind='execution')))
    o.d._open();v=returned(o.tasks[-1])
    with monkeypatch.context() as patch:
        def changed(parent):parent.revision='d'*64;return True
        patch.setattr(learning_help_search,'close_learning_libraries',changed)
        terminal(o.tasks[-1],value=v)
    assert not o.published and not o.finished and o.d._restore_acknowledgement_held
    assert o.d._restore_source_held and not o.d.review_return_button.isEnabled()
    o.d._review_restore_return();assert not o.published and not o.finished


def test_parent_source_change_during_handoff_cannot_become_a_retry_source(owner):
    o=owner;o.context=replace(o.context,review=replace(o.review,record=replace(o.review.record,kind='execution')))
    o.d.restored.connect(lambda _:setattr(o.d,'revision','d'*64))
    o.d._open();v=returned(o.tasks[-1]);terminal(o.tasks[-1],value=v)
    assert o.published==[v] and o.d._restore_source_held and not o.finished
    assert not o.d.review_return_button.isEnabled()
    o.d._review_restore_return();assert o.published==[v] and not o.finished
