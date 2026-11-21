"""History admission/delivery custody; controlled tasks and generated fake index only."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal
from PySide6.QtWidgets import QDialog

from core.training_run_index import TrainingRunIndex,TrainingRunPage
from test_training_history_dialog import Index,record
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal()


@pytest.fixture
def history(qt_test_scope,monkeypatch):
    from qt_app import training_history_dialog as m
    tasks=[];timers=[];cancelled=[];finished=[];opened=[]
    class Task:
        on_start=None
        def __init__(self,jobs,label,operation,**kw):
            self.jobs=jobs;self.label=label;self.operation=operation;self.signals=Signals()
            self.job_id='synthetic-history-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
    def forbidden(*a,**kw):pytest.fail('No original Training index operation authorized')
    for name in ['page','forget','recover']:monkeypatch.setattr(TrainingRunIndex,name,forbidden)
    monkeypatch.setattr(m,'CoordinatedCallTask',Task)
    monkeypatch.setattr(m.QTimer,'singleShot',lambda delay,callback:timers.append(callback))
    index=Index((record(Path('D:/Synthetic/history'),3),record(Path('D:/Synthetic/history'),2)))
    jobs=NS(cancel=cancelled.append);d=m.TrainingHistoryDialog(index,jobs)
    d.finished.connect(finished.append);d.openRunRequested.connect(lambda r,v:opened.append((r,v)))
    qt_test_scope.show(d,size=(1000,700))
    o=NS(d=d,module=m,Task=Task,tasks=tasks,timers=timers,index=index,jobs=jobs,
        cancelled=cancelled,finished=finished,opened=opened,scope=qt_test_scope)
    yield o
    QDialog.done(d,QDialog.Rejected)


def work(t):return t.operation(NS(cancel_requested=False))


def terminal(t,kind='complete',value=None):
    if kind=='complete':t.signals.complete.emit(value)
    elif kind=='failed':t.signals.failed.emit('Synthetic late worker error')
    else:t.signals.cancelled.emit()


def settle(o):
    t=o.tasks[-1];v=work(t);terminal(t,value=v);return v


def loaded(o):
    o.d.refresh_button.click();settle(o)
    assert o.d.runs.topLevelItemCount()==2
    o.d.runs.setCurrentItem(o.d.runs.topLevelItem(0));return o.d._selected()


def begin(o,action):
    if action=='page':o.d.refresh_button.click()
    elif action=='forget':loaded(o);o.d.forget_button.click()
    else:o.d._needs_recovery=True;o.d._update_actions();o.d.recover_button.click()
    return o.tasks[-1]


@pytest.mark.parametrize('action',['page','forget','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_actual_history_deliveries_and_known_changes_survive_terminal_kind(history,action,signal,closing):
    o=history;t=begin(o,action);value=work(t)
    if closing:o.d.reject();o.d.reject();assert o.cancelled==[t.job_id]
    terminal(t,signal,NS(forged=True));row=o.d._history_returns[-1]
    assert row['delivery'] is value and row['validated'],row['presentation_error']
    assert row['outer_error']==('' if signal=='complete' else 'Synthetic late worker error' if signal=='failed' else 'History check cancelled at a safe boundary.')
    assert len(o.d._history_known_changes)==(0 if action=='page' else 1)
    if action=='forget':assert row['fact']['run_id']==f'{3:032x}' and row['fact']['revision']=='b'*64
    if action=='recover':assert row['fact']['revision']=='c'*64
    assert o.finished==([0] if closing else [])
    before=len(o.d._history_returns);facts=len(o.d._history_known_changes);tasks=len(o.tasks)
    for duplicate in ['complete','failed','cancelled']:terminal(t,duplicate,value)
    assert len(o.d._history_returns)==before and len(o.d._history_known_changes)==facts and len(o.tasks)==tasks


@pytest.mark.parametrize('action',['page','forget','recover'])
def test_start_exception_preserves_original_observer_and_cancel_once(history,action):
    o=history
    if action=='forget':loaded(o)
    if action=='recover':o.d._needs_recovery=True;o.d._update_actions()
    def fail(t):raise RuntimeError('Synthetic admission uncertain')
    o.Task.on_start=fail
    {'page':o.d.refresh_button,'forget':o.d.forget_button,'recover':o.d.recover_button}[action].click()
    t=o.tasks[-1];assert o.d._task is t and o.d._history_admission_unconfirmed
    assert not o.d.refresh_button.isEnabled() and 'may have started' in o.d.page_summary.text()
    o.d._cancel();o.d._cancel();o.d.reject();assert o.cancelled==[t.job_id] and not o.finished
    v=work(t);terminal(t,'failed')
    assert o.d._history_returns[-1]['delivery'] is v and o.finished==[0]


def test_late_start_exception_after_synchronous_terminal_does_not_resurrect(history):
    o=history
    def done(t):v=work(t);terminal(t,value=v);raise RuntimeError('Synthetic late start error')
    o.Task.on_start=done;o.d.refresh_button.click()
    assert o.d._task is None and not o.d._history_admission_unconfirmed and not o.d._history_start_errors
    assert o.d._history_returns[-1]['validated']


@pytest.mark.parametrize('action',['page','forget','recover'])
def test_terminal_payload_cannot_invent_uncaptured_delivery(history,action):
    o=history;t=begin(o,action);before=len(o.d._history_known_changes);calls=list(o.index.calls)
    terminal(t,value=o.module._Delivery(o.d._serial,action,('f'*64,0)))
    row=o.d._history_returns[-1]
    assert row['delivery'] is None and not row['validated'] and len(o.d._history_known_changes)==before
    assert o.index.calls==calls and o.d._history_projection_held
    assert 'No actual saved-list result was received' in o.d.page_summary.text()


@pytest.mark.parametrize('action',['page','forget','recover'])
@pytest.mark.parametrize('closing',[False,True])
def test_replacement_index_cannot_redirect_submitted_work_or_adopt_return(history,action,closing):
    o=history;t=begin(o,action);replacement=Index(())
    o.d.index=replacement;v=work(t)
    if closing:o.d.reject()
    terminal(t,value=v)
    assert not replacement.calls and o.d._history_source_held and not o.d._history_returns[-1]['presented']
    assert o.d._history_returns[-1]['delivery'] is v
    assert len(o.d._history_known_changes)==(action!='page')
    assert o.finished==([0] if closing else [])
    before=len(o.tasks);o.d.refresh();o.d._forget_selected();o.d._recover_index();assert len(o.tasks)==before


def test_source_change_during_ui_invalidation_refuses_submission(history,monkeypatch):
    o=history;original=o.d._invalidate_page;replacement=Index(())
    def changed(message):original(message);o.d.index=replacement
    monkeypatch.setattr(o.d,'_invalidate_page',changed);o.d.refresh_button.click()
    assert not o.tasks and not o.index.calls and not replacement.calls and o.d._history_source_held


def test_cancel_uses_original_jobs_even_after_parent_replaces_current_manager(history):
    o=history;t=begin(o,'page');other=[];o.d.jobs=NS(cancel=other.append)
    o.d._cancel();o.d.reject();assert o.cancelled==[t.job_id] and not other
    terminal(t,'cancelled');assert o.finished==[0]


def test_cancel_failure_keeps_original_task_and_diagnostic_without_retry(history):
    o=history;t=begin(o,'page');attempts=[]
    def fail(job_id):attempts.append(job_id);raise RuntimeError('Synthetic stop unavailable')
    o.jobs.cancel=fail;o.d._cancel();o.d._cancel();o.d.reject()
    assert attempts==[t.job_id] and o.d._task is t and o.d._history_cancel_errors
    terminal(t,'cancelled');assert o.finished==[0]


@pytest.mark.parametrize('action',['page','forget','recover'])
def test_display_failure_keeps_actual_delivery_and_known_mutation(history,monkeypatch,action):
    o=history;t=begin(o,action);v=work(t);calls=list(o.index.calls)
    monkeypatch.setattr(o.d,'_present_history_delivery',lambda *a:(_ for _ in ()).throw(RuntimeError('Synthetic view unavailable')))
    terminal(t,value=v);row=o.d._history_returns[-1]
    assert row['delivery'] is v and row['validated'] and row['presentation_error']=='Synthetic view unavailable'
    assert len(o.d._history_known_changes)==(action!='page') and o.d._history_projection_held
    assert not o.d.forget_button.isEnabled() and not o.d.refresh_button.isEnabled()
    o.d._forget_selected();o.d.refresh();assert o.index.calls==calls
    o.d.reject();assert o.finished==[0]


@pytest.mark.parametrize('wrong',['token','action','page-offset','forget-revision','recover-revision'])
def test_wrong_delivery_scope_cannot_acknowledge_a_list_change(history,wrong):
    o=history;action='forget' if wrong=='forget-revision' else 'recover' if wrong=='recover-revision' else 'page'
    if wrong=='forget-revision':o.index.forget=lambda *a:None
    if wrong=='recover-revision':o.index.recover=lambda:False
    if wrong=='page-offset':o.index.page=lambda **kw:TrainingRunPage((),1,1,None,'a'*64)
    t=begin(o,action);v=work(t)
    if wrong=='token':object.__setattr__(v,'token',v.token+1)
    if wrong=='action':object.__setattr__(v,'action','recover')
    terminal(t,value=v);row=o.d._history_returns[-1]
    assert row['delivery'] is v and not row['validated'] and not o.d._history_known_changes


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_uncertain_start_and_known_change_projection_hold(history,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=history;apply_theme(o.scope.app,theme);selected=loaded(o)
    def fail(t):raise RuntimeError('Synthetic admission uncertain')
    o.Task.on_start=fail;o.d.forget_button.click()
    capture(o.d,theme+'-training-history-returns','01_start_unconfirmed')
    v=work(o.tasks[-1]);calls=list(o.index.calls)
    monkeypatch.setattr(o.d,'_present_history_delivery',lambda *a:(_ for _ in ()).throw(RuntimeError('Synthetic presentation unavailable')))
    terminal(o.tasks[-1],value=v)
    assert o.d._history_known_changes[-1]['fact']['run_id']==selected.run_id and o.index.calls==calls
    capture(o.d,theme+'-training-history-returns','02_known_change_held')


@pytest.mark.parametrize('recovery_required',[False,True])
def test_original_worker_error_is_retained_without_inventing_saved_change(history,recovery_required):
    o=history;o.index.recovery_required=recovery_required
    if not recovery_required:o.index.page_error=RuntimeError('Synthetic readable index error')
    t=begin(o,'page');v=work(t);terminal(t,'failed')
    row=o.d._history_returns[-1]
    assert row['delivery'] is v and row['validated'] and v.error and not o.d._history_known_changes
    assert o.d._needs_recovery is recovery_required
    assert o.d.recover_button.isEnabled() is recovery_required
    assert o.d.refresh_button.isEnabled() is (not recovery_required)
    assert not o.d._history_projection_held


@pytest.mark.parametrize('action',['forget','recover'])
def test_close_keeps_known_change_even_when_presentation_raises(history,monkeypatch,action):
    o=history;t=begin(o,action);v=work(t);o.d.reject()
    monkeypatch.setattr(o.d,'_present_history_delivery',lambda *a:(_ for _ in ()).throw(RuntimeError('Synthetic late render failure')))
    terminal(t,'cancelled');row=o.d._history_returns[-1]
    assert row['delivery'] is v and row['fact'] and row['presentation_error']=='Synthetic late render failure'
    assert len(o.d._history_known_changes)==1 and o.finished==[0]


@pytest.mark.parametrize('action',['page','forget','recover'])
def test_source_change_during_presentation_cannot_trigger_foreign_reload_or_open(history,monkeypatch,action):
    o=history;t=begin(o,action);v=work(t);replacement=Index(())
    original=o.d._present_history_delivery
    def changed(*args):o.d.index=replacement;original(*args)
    monkeypatch.setattr(o.d,'_present_history_delivery',changed);before=len(o.tasks)
    terminal(t,value=v)
    assert o.d._history_source_held and not o.d._history_returns[-1]['presented']
    assert not replacement.calls and len(o.tasks)==before
    o.d._open_selected();assert not o.opened
    assert len(o.d._history_known_changes)==(action!='page')
