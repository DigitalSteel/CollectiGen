"""Original relocation returns and split write/read custody; no model/registry I/O."""
from pathlib import Path
from types import SimpleNamespace as NS
from dataclasses import replace

import pytest
from PySide6.QtCore import QObject,Signal
from PySide6.QtWidgets import QDialog

from core.model_relocation import RelocationOutcome,RelocationSelection,RelocationRow,RelocationPreview,RelocationRecovery
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal()


class Registry:
    def __init__(self):self.calls=[];self.fail=False
    def snapshot(self):
        self.calls.append('snapshot')
        if self.fail:raise OSError('Synthetic registry read failure after returned write')
        return {'resources':{},'model_relocations':{}},'a'*64


@pytest.fixture
def relocation(qt_test_scope,monkeypatch):
    from qt_app import model_relocation_dialog as m,workers,job_progress
    tasks=[];cancelled=[];finished=[];calls=[]
    class Task:
        on_start=None
        def __init__(self,jobs,title,operation,**kw):
            self.jobs=jobs;self.title=title;self.operation=operation;self.signals=Signals();self.job_id='synthetic-move-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
        def cancel(self):pass
    def forbidden(*a,**kw):pytest.fail('No actual model move/recovery/read authorized')
    for name in ['apply','recover','preview','preview_recovery']:monkeypatch.setattr(m.ModelRelocationService,name,forbidden)
    monkeypatch.setattr(workers,'CoordinatedCallTask',Task)
    monkeypatch.setattr(job_progress,'bind_job_progress',lambda *a,**kw:NS(finish=lambda *a:None))
    monkeypatch.setattr(m.QTimer,'singleShot',lambda *a:None)
    source=Path('D:/Synthetic/relocation/source.safetensors');destination=Path('D:/Synthetic/relocation/organized.safetensors')
    outcome=RelocationOutcome('row-1','op-1','complete','Synthetic move return',source,destination)
    def apply(*a,**kw):calls.append(('apply',a,kw));return (outcome,)
    def recover(*a,**kw):calls.append(('recover',a,kw));return outcome
    service=NS(apply=apply,recover=recover);registry=Registry();jobs=NS(cancel=cancelled.append)
    d=m.ModelRelocationDialog(registry,jobs,service=service);d.finished.connect(finished.append)
    qt_test_scope.show(d,size=(1200,800))
    o=NS(d=d,Task=Task,tasks=tasks,cancelled=cancelled,finished=finished,calls=calls,registry=registry,service=service,jobs=jobs,outcome=outcome,scope=qt_test_scope)
    yield o
    QDialog.done(d,QDialog.Rejected)


def begin(o,kind):
    d=o.d
    if kind=='apply':
        d._preview=RelocationPreview('preview','a'*64,'digest',(RelocationRow('row-1',RelocationSelection('resource',o.outcome.source,'lora','SDXL'),o.outcome.destination,'synthetic','ready',''),))
        d._checked_rows=lambda:('row-1',);d._apply()
    elif kind=='recover':
        d._recovery=RelocationRecovery('preview','op-1','a'*64,'digest','admitted',o.outcome.source,o.outcome.destination,'synthetic');d._recover()
    else:d._load()
    return o.tasks[-1]


def work(t):
    try:return t.operation(NS(cancel_requested=False,update=lambda *a:None))
    except Exception:return None


def terminal(t,kind='complete',value=None):
    if kind=='complete':t.signals.complete.emit(value)
    elif kind=='failed':t.signals.failed.emit('Synthetic late task error')
    else:t.signals.cancelled.emit()


@pytest.mark.parametrize('kind',['read','apply','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_actual_return_survives_every_terminal_and_close(relocation,kind,signal,closing):
    o=relocation;t=begin(o,kind);value=work(t)
    if closing:o.d.reject();o.d.reject();assert o.cancelled==[t.job_id]
    terminal(t,signal,NS(forged=True));row=o.d._relocation_returns[-1]
    assert row['returned']['value'] is value
    assert len(o.d._relocation_known_changes)==(kind!='read')
    if kind!='read':assert o.d.outcomes==(o.outcome,)
    assert o.finished==([0] if closing else [])
    count=len(o.d._relocation_returns)
    for duplicate in ['complete','failed','cancelled']:terminal(t,duplicate,value)
    assert len(o.d._relocation_returns)==count


@pytest.mark.parametrize('kind',['apply','recover'])
@pytest.mark.parametrize('closing',[False,True])
def test_write_outcomes_precede_later_registry_read_failure(relocation,kind,closing):
    o=relocation;o.registry.fail=True;t=begin(o,kind);work(t)
    if closing:o.d.reject()
    terminal(t,'failed');row=o.d._relocation_returns[-1]
    assert row['known']['outcomes']==(o.outcome,) and row['checked_outcomes']==(o.outcome,)
    assert o.d.outcomes==(o.outcome,) and len(o.d._relocation_known_changes)==1
    assert 'Synthetic registry read failure' in row['returned']['error'] and o.d._relocation_hold
    assert not o.finished
    if closing:
        o.d.review_return.click();o.d.reject();assert o.finished==[0]
    before=len(o.tasks);o.d._apply();o.d._recover();o.d._load();assert len(o.tasks)==before


@pytest.mark.parametrize('kind',['read','apply','recover'])
def test_start_exception_does_not_fake_terminal_or_release_original_task(relocation,kind):
    o=relocation
    def fail(t):raise RuntimeError('Synthetic unknown admission')
    o.Task.on_start=fail;t=begin(o,kind)
    assert o.d._task is t and not o.d._relocation_returns
    assert o.d._relocation_active['start_error']=='Synthetic unknown admission'
    o.d._stop();o.d._stop();assert o.cancelled==[t.job_id]
    work(t);terminal(t);assert o.d._task is None and len(o.d._relocation_returns)==1


@pytest.mark.parametrize('field',['registry','service','jobs'])
def test_original_receivers_and_cancel_owner_survive_replacement(relocation,field):
    o=relocation;t=begin(o,'apply');replacement=NS(cancel=lambda *a:pytest.fail('Foreign cancellation'),snapshot=lambda:pytest.fail('Foreign registry read'),apply=lambda *a,**k:pytest.fail('Foreign write'))
    setattr(o.d,field,replacement);o.d._stop();work(t);terminal(t)
    assert o.cancelled==[t.job_id] and len(o.calls)==1 and o.registry.calls==['snapshot']
    row=o.d._relocation_returns[-1];assert row['checked_outcomes']==(o.outcome,) and o.d._relocation_hold
    assert not o.d.outcomes and not row['presented']


def test_signal_payload_cannot_invent_uncaptured_return(relocation):
    o=relocation;t=begin(o,'apply');terminal(t,value=((o.outcome,),o.registry.snapshot()))
    assert not o.d._relocation_known_changes and not o.d.outcomes and o.d._relocation_hold and not o.calls


def test_empty_actual_outcomes_do_not_infer_a_changed_file(relocation):
    o=relocation;o.service.apply=lambda *a,**kw:();t=begin(o,'apply');work(t);terminal(t)
    assert o.d._relocation_returns[-1]['checked_outcomes']==()
    assert not o.d._relocation_known_changes and not o.d.outcomes and not o.d._relocation_hold


def test_render_failure_keeps_outcomes_before_callback(relocation,monkeypatch):
    o=relocation
    def fail(value):raise RuntimeError('Synthetic result render failure')
    monkeypatch.setattr(o.d,'_applied',fail);t=begin(o,'apply');value=work(t);terminal(t,value=value)
    assert o.d.outcomes==(o.outcome,) and o.d._relocation_returns[-1]['returned']['value'] is value
    assert o.d._relocation_hold and len(o.d._relocation_known_changes)==1


def test_failed_cancel_is_retained_and_not_retried(relocation):
    o=relocation;attempts=[]
    def fail(job):attempts.append(job);raise OSError('Synthetic cancel failure')
    o.jobs.cancel=fail;t=begin(o,'apply');o.d._stop();o.d._stop()
    assert attempts==[t.job_id] and o.d._task is t
    work(t);terminal(t)
    assert o.d._relocation_returns[-1]['cancel_error']=='Synthetic cancel failure' and o.d.outcomes==(o.outcome,)


def test_synchronous_completion_then_start_exception_does_not_resurrect_task(relocation):
    o=relocation
    def finish(t):work(t);terminal(t);raise RuntimeError('Synthetic late start error')
    o.Task.on_start=finish;begin(o,'apply')
    assert o.d._task is None and len(o.d._relocation_returns)==1 and not o.d._relocation_hold


def test_registry_change_during_callback_holds_new_intent(relocation,monkeypatch):
    o=relocation;original=o.d._applied
    def changed(value):original(value);o.d.registry=Registry()
    monkeypatch.setattr(o.d,'_applied',changed);t=begin(o,'apply');work(t);terminal(t)
    assert o.d._relocation_hold and not o.d._relocation_returns[-1]['presented']
    assert len(o.d._relocation_known_changes)==1


@pytest.mark.parametrize('bad',['source','destination','row','duplicate','untyped'])
def test_mismatched_known_outcomes_remain_raw_without_checked_fact(relocation,bad):
    o=relocation;value=replace(o.outcome,**{'source':Path('D:/Synthetic/other')} if bad=='source' else {'destination':Path('D:/Synthetic/other')} if bad=='destination' else {'row_id':'other'} if bad=='row' else {})
    o.service.apply=lambda *a,**kw:(value,value) if bad=='duplicate' else (NS(untyped=True),) if bad=='untyped' else (value,)
    t=begin(o,'apply');work(t);terminal(t)
    assert o.d._relocation_returns[-1]['known']['outcomes'] and not o.d._relocation_known_changes
    assert not o.d.outcomes and o.d._relocation_hold


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_known_move_held_after_registry_read_failure(relocation,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=relocation;apply_theme(o.scope.app,theme);o.registry.fail=True;t=begin(o,'apply');work(t);terminal(t,'failed')
    assert not o.d.apply_button.isEnabled() and o.d.close_button.isEnabled()
    assert o.d.close_button.text()=='Back to Models' and '1 original move outcome' in o.d.status.text()
    capture(o.d,theme+'-relocation-return','01_known_outcome_held')
