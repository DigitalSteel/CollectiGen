"""Saved comparison custody with substituted tasks/storage; no original workers."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal

from core.training_evaluation import create_evaluation,evaluation_cells
from test_training_evaluation import template
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_focused_help_ui import capture


class Signals(QObject):
    complete=Signal(object)
    failed=Signal(str)
    cancelled=Signal()


@pytest.fixture
def comparison(qt_test_scope,monkeypatch):
    from qt_app import training_evaluation_dialog as m
    tasks=[];calls=[];cancelled=[];routes=[];finished=[]
    session=create_evaluation(template(),prompts=['Synthetic cube'],seeds=[42])
    path=Path('D:/Synthetic/comparison.json')
    group=({'id':'synthetic-group'},Path('D:/Synthetic/queue.json'),'b'*64)
    class Task:
        on_start=None
        def __init__(self,jobs,label,work,**kw):
            self.work=work;self.signals=Signals();self.job_id='synthetic-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
    monkeypatch.setattr(m,'CoordinatedCallTask',Task)
    monkeypatch.setattr(m,'save_plan',lambda *a,**kw:(calls.append(('save',a,kw)) or 'a'*64))
    monkeypatch.setattr(m,'recover_plan',lambda p:calls.append(('recover',p)))
    monkeypatch.setattr(m,'load_plan',lambda p:session)
    monkeypatch.setattr(m,'prepare_missing_batch',lambda *a,**kw:(calls.append(('batch',a,kw)) or group))
    monkeypatch.setattr(m.QFileDialog,'getSaveFileName',lambda *a:(str(path),''))
    monkeypatch.setattr(m.QFileDialog,'getOpenFileName',lambda *a:(str(path),''))
    d=m.TrainingEvaluationDialog(NS(cancel=cancelled.append),NS(root=Path('D:/Synthetic'),history=lambda:[]),template)
    qt_test_scope.show(d,size=(1180,790))
    d.batchRequested.connect(routes.append);d.finished.connect(finished.append)
    o=NS(d=d,module=m,tasks=tasks,calls=calls,cancelled=cancelled,routes=routes,
         finished=finished,session=session,path=path,group=group,Task=Task,scope=qt_test_scope,patch=monkeypatch)
    yield o
    if d._task is not None:tasks[-1].signals.cancelled.emit()
    d._observation_baseline=(d.favorite.isChecked(),d.notes.text())
    d.reject()


def start(o,kind,*,after_save=None,dirty=False):
    d=o.d
    if kind=='create':
        d._template_plan=template();d.prompts.setPlainText('Synthetic cube');d._create()
    elif kind=='recover':d._recover()
    else:
        d._loaded((o.session,o.path,'0'*64))
        if kind=='batch':d._queue_missing()
        else:
            key=evaluation_cells(o.session)[0].key
            row={'job_id':'gen-'+'1'*32,'sha256':'f'*64,'path':'D:/Synthetic/not-read.png'}
            d.results={key:[row]};d._select_keys([key])
            if dirty:d.notes.setText('Submitted observation')
            o.patch.setattr(o.module,'matched_results',lambda *a,**kw:{key:[row]})
            d._save_note(after_save=after_save)
    assert d._task is o.tasks[-1]
    return o.tasks[-1]


def terminal(task,kind,value):
    if kind=='complete':task.signals.complete.emit(value)
    elif kind=='failed':task.signals.failed.emit('Synthetic terminal error')
    else:task.signals.cancelled.emit()


@pytest.mark.parametrize('operation',['create','recover','observation','batch'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_known_return_is_retained_without_replaying_handoffs(comparison,operation,signal,closing):
    o=comparison;continuations=[]
    task=start(o,operation,after_save=lambda:continuations.append(True))
    value=task.work(NS(cancel_requested=False))
    if closing:o.d.reject();assert o.d._closing
    terminal(task,signal,value)
    assert o.d._task is None
    assert len(o.d._evaluation_outcomes)==1
    outcome=o.d._evaluation_outcomes[0]
    assert outcome['kind']==operation and outcome['result'] is value and outcome['acknowledged']
    assert bool(outcome['terminal_error'])==(signal!='complete')
    if operation=='batch':assert o.d._prepared_comparison is value
    elif operation=='observation':assert o.d._saved_evaluation[2]==value
    else:assert o.d._saved_evaluation is value
    assert o.routes==([value] if operation=='batch' and not closing and signal=='complete' else [])
    assert continuations==([True] if operation=='observation' and not closing and signal=='complete' else [])
    calls=list(o.calls)
    for duplicate in ('complete','failed','cancelled'):terminal(task,duplicate,value)
    assert len(o.d._evaluation_outcomes)==1 and o.calls==calls
    if closing:assert o.finished==[0]


def test_observation_baseline_is_exact_submitted_draft(comparison):
    o=comparison;t=start(o,'observation',dirty=True)
    o.d.reject()
    assert not o.d._closing  # Existing dirty-observation guard remains authoritative.
    value=t.work(NS(cancel_requested=False))
    o.d.notes.setText('Newer unsaved observation')
    terminal(t,'complete',value)
    assert o.d._observation_baseline==(False,'Submitted observation')
    assert o.d.has_unsaved_changes()
    assert o.d.notes.text()=='Newer unsaved observation'


def test_acknowledgement_failure_holds_exact_outcome(comparison,monkeypatch):
    o=comparison
    def fail(value):raise RuntimeError('Synthetic acknowledgement failure')
    monkeypatch.setattr(o.d,'_acknowledge_prepared_comparison',fail)
    t=start(o,'batch');value=t.work(NS(cancel_requested=False));o.d.reject()
    terminal(t,'complete',value)
    assert o.d._evaluation_outcome_held and not o.d._closing and not o.finished
    assert o.d._evaluation_outcomes[0]['result'] is value
    assert not o.d._evaluation_outcomes[0]['acknowledged']
    o.d._queue_missing();assert len(o.tasks)==1 and not o.routes


def test_projection_failure_cannot_erase_saved_acknowledgement(comparison,monkeypatch):
    o=comparison
    monkeypatch.setattr(o.d,'_loaded',lambda value:(_ for _ in ()).throw(RuntimeError('Synthetic display failure')))
    t=start(o,'create');value=t.work(NS(cancel_requested=False));terminal(t,'complete',value)
    assert o.d._saved_evaluation is value and o.d._evaluation_outcomes[0]['acknowledged']
    assert o.d._evaluation_outcome_held and not o.d.create.isEnabled()


def test_start_exception_keeps_original_observer(comparison):
    o=comparison
    def start_raises(task):raise RuntimeError('Synthetic admission unknown')
    o.Task.on_start=start_raises
    t=start(o,'batch');assert o.d._task is t
    o.d._queue_missing();assert len(o.tasks)==1
    value=t.work(NS(cancel_requested=False));o.d.reject();terminal(t,'complete',value)
    assert o.d._prepared_comparison is value and o.finished==[0] and not o.routes


def test_known_return_ignores_conflicting_signal_payload(comparison):
    o=comparison;t=start(o,'batch');value=t.work(NS(cancel_requested=False))
    terminal(t,'complete',('untrusted signal payload',))
    assert o.d._prepared_comparison is value and o.routes==[value]


def test_writer_signal_without_return_does_not_invent_success(comparison):
    o=comparison;t=start(o,'create');terminal(t,'complete',('unconfirmed',))
    assert o.d._evaluation_outcome_held and o.d._saved_evaluation is None
    assert not o.d._evaluation_outcomes and not o.calls


def test_save_then_navigation_can_start_its_own_task(comparison):
    o=comparison;t=start(o,'observation',after_save=o.d._open,dirty=True)
    value=t.work(NS(cancel_requested=False));terminal(t,'complete',value)
    assert len(o.tasks)==2 and o.d._task is o.tasks[1]
    assert o.d._evaluation_outcomes[0]['acknowledged']


def test_read_only_completion_during_close_still_skips_projection(comparison):
    o=comparison;o.d._open();t=o.tasks[-1];value=t.work(NS(cancel_requested=False))
    o.d.reject();terminal(t,'complete',value)
    assert o.d.session is None and not o.d._evaluation_outcomes and o.finished==[0]


def test_duplicate_old_terminal_cannot_finish_next_task(comparison):
    o=comparison;t=start(o,'batch');value=t.work(NS(cancel_requested=False));terminal(t,'complete',value)
    o.d._queue_missing();new=o.tasks[-1]
    terminal(t,'failed',value)
    assert o.d._task is new and len(o.d._evaluation_outcomes)==1 and o.routes==[value]


def test_synchronous_completion_then_start_error_is_already_settled(comparison):
    o=comparison
    def finish_then_raise(task):
        value=task.work(NS(cancel_requested=False));terminal(task,'complete',value)
        raise RuntimeError('Synthetic late start error')
    o.Task.on_start=finish_then_raise
    # A synchronous terminal has cleared _task by the time _queue_missing returns.
    o.d._loaded((o.session,o.path,'0'*64));o.d._queue_missing()
    assert o.d._task is None and o.d._prepared_comparison is o.group and o.routes==[o.group]
    assert 'unconfirmed' not in o.d.status.text()


@pytest.mark.parametrize('operation',['create','recover','batch','observation'])
def test_original_storage_arguments_and_scope_remain(comparison,operation):
    import hashlib
    o=comparison;t=start(o,operation);value=t.work(NS(cancel_requested=False))
    if operation in ('create','observation'):
        kind,args,kw=o.calls[-1]
        assert kind=='save' and args[0]==o.path
        assert kw=={'expected_digest':hashlib.sha256(b'<absent>').hexdigest() if operation=='create' else '0'*64}
    elif operation=='recover':assert o.calls==[('recover',str(o.path))]
    else:
        kind,args,kw=o.calls[-1]
        assert kind=='batch' and args==(o.session,o.d.service,o.d.service.root)
        assert kw['batch']==0 and kw['should_cancel']() is False
    terminal(t,'complete',value)


@pytest.mark.parametrize('scope',['run','resource'])
def test_mismatched_saved_scope_never_starts_recovery(comparison,scope):
    o=comparison
    if scope=='run':o.d.run_id='another-run'
    else:o.d.required_resource='another-resource'
    o.d._recover();t=o.tasks[-1]
    with pytest.raises(ValueError):t.work(NS(cancel_requested=False))
    terminal(t,'failed',None)
    assert not o.calls and o.d._saved_evaluation is None


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_retained_outcome_and_start_hold(comparison,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=comparison;apply_theme(o.scope.app,theme)
    t=start(o,'batch');value=t.work(NS(cancel_requested=False));terminal(t,'cancelled',value)
    assert 'queue is retained' in o.d.status.text() and 'reopen' in o.d.status.text() and not o.routes
    capture(o.d,theme+'-comparison-custody','01_retained_outcome')
    def fail(task):raise RuntimeError('Synthetic admission unknown')
    o.Task.on_start=fail;o.d._queue_missing()
    assert o.d._task is o.tasks[-1] and not o.d.queue_missing.isEnabled()
    capture(o.d,theme+'-comparison-custody','02_start_held')
