"""Anima observer/result safety with controlled tasks only;no native service calls."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.training_process import TrainingProcessResult
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal()


@pytest.fixture
def anima(qt_test_scope,monkeypatch):
    from qt_app import training_anima_dialog as m
    from qt_app import job_progress
    tasks=[];cancelled=[];bindings=[];finished=[];readers=[]
    class Task:
        on_start=None
        def __init__(self,jobs,label,operation,**kw):
            self.jobs=jobs;self.label=label;self.operation=operation;self.signals=Signals()
            self.job_id='synthetic-anima-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
    def forbidden(*a,**kw):pytest.fail('Original Anima service/model/resource/file operation forbidden')
    service=NS(**{k:forbidden for k in ['prepare_selection','preview','prepare','execute','recover',
        'verify_result','register','open_review','open_resources','prepare_resources','discard_resources']})
    def bind(owner,task,**kw):
        b=NS(task=task,options=kw,finished=[]);b.finish=lambda task:b.finished.append(task);bindings.append(b);return b
    monkeypatch.setattr(m,'CoordinatedCallTask',Task);monkeypatch.setattr(job_progress,'bind_job_progress',bind)
    package=NS(valid=True,destination=Path('D:/Synthetic/anima-package'),manifest={'counts':{'training':8},
        'training_configuration':{'target':{'model_family':'Anima','model_version':'Base v1.0'},
        'image_preparation':{'target_resolution':256},'weighting':{'repeats':2,'epochs':12},
        'optimization_request':{'batch_size':1,'gradient_accumulation':4,'learning_rate':.00002,'seed':77}}})
    d=m.AnimaTrainingDialog(package,NS(),NS(cancel=cancelled.append),service=service,
        qualification_path=Path('D:/Synthetic/no-qualification.json'))
    qt_test_scope.show(d,size=(1100,850));d.finished.connect(finished.append)
    prepared=NS(plan=NS(destination=Path('D:/Synthetic/anima-run'),fingerprint='a'*64))
    o=NS(d=d,module=m,Task=Task,tasks=tasks,cancelled=cancelled,bindings=bindings,finished=finished,
        readers=readers,prepared=prepared,scope=qt_test_scope)
    yield o
    for r in readers:r.refuse=False;r.close()
    if d._task is not None:tasks[-1].signals.cancelled.emit()
    d._anima_acknowledgement_held=False;d._run_attempted=False;d._outcome=None;d._prepared=None;d._closing=False;d.reject()


def start(o,callback=None,label='Synthetic Anima review'):
    value=object();o.d._task_start(label,lambda job:value,callback or (lambda result:None))
    return o.tasks[-1],value


def reader(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='done':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:QTest.mouseClick(o.d.buttons.button(QDialogButtonBox.Close),Qt.LeftButton)


@pytest.mark.parametrize('state',['missing','false','none','integer','wrong-destination','untyped'])
@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
def test_every_idle_result_holds_without_typed_matching_stopped_metadata(anima,state,route):
    o=anima;o.d._prepared=o.prepared;o.d._run_attempted=True
    p=TrainingProcessResult('cancelled',o.prepared.plan.destination,'Synthetic stopped metadata',0,True,'e'*64)
    if state=='missing':p=None
    elif state=='false':p=TrainingProcessResult(p.status,p.destination,p.message,0,False,p.journal_tip)
    elif state=='none':p=TrainingProcessResult(p.status,p.destination,p.message,0,None,p.journal_tip)
    elif state=='integer':p=TrainingProcessResult(p.status,p.destination,p.message,0,1,p.journal_tip)
    elif state=='wrong-destination':p=TrainingProcessResult(p.status,Path('D:/Synthetic/other'),p.message,0,True,p.journal_tip)
    else:p=NS(**vars(p))
    o.d._outcome=p;o.d._actions();finish(o,route)
    assert o.d.isVisible() and not o.finished and not o.tasks and not o.cancelled
    assert o.d._needs_anima_recovery() and not o.d.start_button.isEnabled()


@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
def test_matching_typed_stopped_metadata_allows_one_explicit_result(anima,route):
    o=anima;o.d._prepared=o.prepared;o.d._run_attempted=True
    o.d._outcome=TrainingProcessResult('cancelled',o.prepared.plan.destination,'Synthetic stop',0,True,'e'*64)
    o.d._actions();finish(o,route);assert len(o.finished)==1
    finish(o,route);assert len(o.finished)==1 and not o.d.isVisible()


@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refuses_before_any_active_close_or_stop(anima,marker,route):
    o=anima;t,value=start(o);r=reader(o,marker);finish(o,route)
    assert o.d._task is t and not o.cancelled and not o.finished and not o.d._closing
    assert not o.d._stop_event.is_set()
    r.refuse=False;r.close();o.scope.settle(2);assert not o.cancelled and not o.finished
    finish(o,route)
    if route in {'accept','done'}:assert not o.cancelled;o.d.reject()
    o.d.reject();assert o.cancelled==[t.job_id]
    t.signals.complete.emit(value);assert o.finished==[0]


def test_start_exception_keeps_original_observer_and_progress_until_real_terminal(anima):
    o=anima;callbacks=[]
    def fail(task):raise RuntimeError('Synthetic admission remains uncertain')
    o.Task.on_start=fail;t,value=start(o,callbacks.append)
    assert o.d._task is t and o.d._anima_admission_unconfirmed and not o.bindings[0].finished
    assert o.d._anima_start_errors[-1]['task'] is t and not callbacks
    start(o);assert len(o.tasks)==1
    o.d.reject();assert not o.finished;t.signals.complete.emit(value)
    assert callbacks==[value] and o.finished==[0] and not o.d._anima_admission_unconfirmed


def test_uncertain_run_terminal_cannot_release_close_without_process_metadata(anima):
    o=anima;o.d._prepared=o.prepared;o.d._run_attempted=True
    def fail(task):raise RuntimeError('Synthetic run admission uncertain')
    o.Task.on_start=fail;t,value=start(o,label='Running Anima training')
    o.d.reject();assert not o.cancelled and o.d._stop_event.is_set()
    t.signals.failed.emit('Synthetic terminal did not prove native stop')
    assert o.d._task is None and not o.finished and o.d._needs_anima_recovery()
    assert o.d.recover_button.isEnabled()


def test_synchronous_terminal_then_start_exception_cannot_resurrect_observer(anima):
    o=anima;seen=[]
    def settle(task):task.signals.complete.emit('Synthetic return');raise RuntimeError('Synthetic late start error')
    o.Task.on_start=settle;start(o,seen.append)
    assert seen==['Synthetic return'] and o.d._task is None and not o.d._anima_admission_unconfirmed
    assert not o.d._anima_start_errors


def test_callback_exception_keeps_delivered_diagnostic_and_holds_completion(anima):
    o=anima
    def fail(value):raise RuntimeError('Synthetic acknowledgement failed')
    t,value=start(o,fail);o.d.reject();t.signals.complete.emit(value)
    assert o.d._anima_projection_failures[-1]['delivered_result'] is value
    assert o.d._anima_acknowledgement_held and not o.finished and not o.d._closing
    start(o);assert len(o.tasks)==1;o.d.accept();assert not o.finished


def test_late_reading_and_reentrant_close_cannot_hide_before_acknowledgement(anima):
    o=anima;seen=[]
    def done(value):
        assert o.d._anima_finish_busy and not o.finished
        reader(o);o.d.reject();seen.append(value)
    t,value=start(o,done);o.d.reject();t.signals.complete.emit(value)
    assert seen==[value] and not o.finished and not o.d._closing
    r=o.readers[-1];r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    o.d.reject();assert o.finished==[0]


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_unknown_start_and_idle_native_ownership_hold(anima,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=anima;apply_theme(o.scope.app,theme)
    def fail(task):raise RuntimeError('Synthetic startup not confirmed')
    o.Task.on_start=fail;t,value=start(o);assert o.d._task is t
    assert 'Do not retry' in o.d.review.text()
    capture(o.d,theme+'-anima-completion','01_start_unconfirmed')
    t.signals.cancelled.emit();o.d._prepared=o.prepared;o.d._run_attempted=True;o.d._actions();o.d.reject()
    assert not o.finished and o.d.recover_button.isEnabled()
    assert 'choose Check Recovery' in o.d.review.text()
    capture(o.d,theme+'-anima-completion','02_process_outcome_unknown')
