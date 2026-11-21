"""Checkpoint return custody using controlled tasks; no checkpoint files or workers."""
import ast
from copy import deepcopy
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object)
    failed=Signal(str)
    cancelled=Signal()


@pytest.fixture
def checkpoint(qt_test_scope,monkeypatch):
    from qt_app import training_checkpoint_export_dialog as module
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    tasks=[];calls=[];cancelled=[];picked=[]
    value=NS(path=Path('D:/Synthetic/checkpoint-evaluation.safetensors'),sha256='b'*64)
    class Task:
        def __init__(self,jobs,label,work,**kw):
            self.work=work;self.signals=Signals();self.job_id='synthetic-'+str(len(tasks));tasks.append(self)
        def start(self):pass
    monkeypatch.setattr(module,'CoordinatedCallTask',Task)
    monkeypatch.setattr(module,'export_checkpoint',lambda *a,**kw:(calls.append(('export',a,kw)) or value))
    monkeypatch.setattr(module,'register_checkpoint_export',lambda *a,**kw:(calls.append(('register',a,kw)) or 'sha256:'+'c'*64))
    def choose(*a,**kw):picked.append(True);return (str(value.path),'')
    monkeypatch.setattr(QFileDialog,'getSaveFileName',choose)
    cls=module.TrainingCheckpointExportDialog
    if original:=os.environ.get('LRN_ORIGINAL_CHECKPOINT_SOURCE'):
        tree=ast.parse(Path(original).read_text(encoding='utf8'))
        node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TrainingCheckpointExportDialog')
        ns=dict(module.__dict__);exec(compile(ast.Module(body=[node],type_ignores=[]),original,'exec'),ns);cls=ns[node.name]
    registry=NS(snapshot=lambda:({'synthetic':'snapshot'},'a'*64))
    d=cls(NS(run_id='synthetic-run'),{'synthetic':'contract'},{'step':1,'epoch':1},registry,NS(cancel=cancelled.append))
    qt_test_scope.show(d,size=(1000,640))
    registered=[];routes=[];results=[]
    d.resourceRegistered.connect(registered.append);d.generationRequested.connect(lambda v:routes.append(('generate',v)))
    d.evaluationRequested.connect(lambda v:routes.append(('evaluate',v)))
    d.validationRequested.connect(lambda v:routes.append(('validate',v)));d.finished.connect(results.append)
    o=NS(d=d,tasks=tasks,calls=calls,cancelled=cancelled,picked=picked,value=value,registered=registered,
         routes=routes,results=results,scope=qt_test_scope,Task=Task)
    yield o
    if d._task is not None:tasks[-1].signals.cancelled.emit()
    d.reject()


def start(o,kind):
    if kind=='export':o.d._export()
    else:
        o.d.export=o.value;o.d.revision='a'*64;o.d._register()
    return o.tasks[-1]


def returned(task):return task.work(NS(cancel_requested=False))


def terminal(task,kind,value=None):
    if kind=='complete':task.signals.complete.emit(value)
    elif kind=='failed':task.signals.failed.emit('Synthetic terminal failure')
    else:task.signals.cancelled.emit()


@pytest.mark.parametrize('operation',['export','register'])
def test_original_closing_return_witness(checkpoint,operation):
    o=checkpoint;t=start(o,operation);value=returned(t);o.d.reject();terminal(t,'complete',value)
    if operation=='export':assert o.d.export is value
    else:assert o.d.resource_id==value and o.registered==[value]


@pytest.mark.parametrize('operation',['export','register'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_known_returns_survive_terminal_and_close_once(checkpoint,operation,signal,closing):
    o=checkpoint;before=(deepcopy(o.d.contract),deepcopy(o.d.previous));t=start(o,operation);value=returned(t)
    if closing:o.d.reject();o.d.reject()
    terminal(t,signal,value)
    outcome=o.d._checkpoint_outcomes[-1]
    assert outcome['kind']==operation and outcome['result'] is value and outcome['acknowledged']
    assert not outcome['error'] and bool(outcome['terminal_error']) is (signal!='complete')
    if operation=='export':assert o.d.export is value and not o.registered
    else:assert o.d.resource_id==value and o.registered==[value]
    for repeat in ('complete','failed','cancelled'):terminal(t,repeat,value)
    assert len(o.d._checkpoint_outcomes)==1 and len(o.calls)==1 and not o.routes
    assert o.d.contract==before[0] and o.d.previous==before[1]
    assert len(o.results)==int(closing) and len(o.cancelled)==int(closing)


@pytest.mark.parametrize('operation',['export','register'])
@pytest.mark.parametrize('signal',['failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_no_return_never_invents_known_effect(checkpoint,operation,signal,closing):
    o=checkpoint;t=start(o,operation)
    if closing:o.d.reject()
    terminal(t,signal)
    assert not o.d._checkpoint_outcomes and not o.calls and not o.registered and not o.routes
    assert len(o.results)==int(closing)


def test_unconfirmed_complete_holds_without_manufacturing_success(checkpoint):
    o=checkpoint;t=start(o,'export');terminal(t,'complete',o.value)
    assert not o.d._checkpoint_outcomes and o.d.export is None and not o.calls
    assert o.d._checkpoint_acknowledgement_held and o.d.isVisible()
    o.d._export();assert len(o.picked)==1 and len(o.tasks)==1


def test_stale_terminal_cannot_replace_successor(checkpoint):
    o=checkpoint;first=start(o,'export');value=returned(first);terminal(first,'complete',value)
    second=start(o,'export')
    for signal in ('complete','failed','cancelled'):terminal(first,signal,value)
    assert o.d._task is second and len(o.d._checkpoint_outcomes)==1 and o.d.export is None
    value=returned(second);terminal(second,'complete',value)
    assert len(o.d._checkpoint_outcomes)==2 and len(o.calls)==2 and not o.routes


def test_acknowledgement_error_preserves_raw_return_and_blocks_replay(checkpoint):
    o=checkpoint;attempts=[]
    def acknowledge(value):attempts.append(value);raise ValueError('Synthetic acknowledgement failure')
    o.d._launch('Controlled known result',lambda job:o.value,acknowledge,operation='export')
    t=o.tasks[-1];value=returned(t);o.d.reject();terminal(t,'complete',value)
    outcome=o.d._checkpoint_outcomes[-1]
    assert outcome['result'] is value and not outcome['acknowledged'] and outcome['error']
    assert o.d._checkpoint_acknowledgement_held and o.d.isVisible() and not o.results
    o.d._export();terminal(t,'complete',value)
    assert attempts==[value] and len(o.tasks)==1 and not o.picked and not o.routes


@pytest.mark.parametrize('after_return',[False,True])
@pytest.mark.parametrize('has_job_id',[False,True])
def test_ambiguous_start_retains_owner_until_terminal(checkpoint,monkeypatch,after_return,has_job_id):
    o=checkpoint
    def start_raises(task):
        if not has_job_id:task.job_id=None
        if after_return:returned(task)
        raise RuntimeError('Synthetic start admission unknown')
    monkeypatch.setattr(o.Task,'start',start_raises);t=start(o,'export')
    assert o.d._task is t and o.d._checkpoint_admission_unconfirmed and not o.results
    o.d._export();assert len(o.tasks)==1 and len(o.picked)==1
    o.d.reject();o.d.reject();assert o.d._task is t and len(o.cancelled)==int(has_job_id)
    terminal(t,'cancelled');assert o.d._task is None and len(o.results)==1
    assert bool(o.d._checkpoint_outcomes) is after_return
    if after_return:assert o.d.export is o.value


def test_read_result_still_skips_projection_while_closing(checkpoint):
    o=checkpoint;o.d.export=o.value;o.d._review();t=o.tasks[-1];value=returned(t)
    o.d.reject();terminal(t,'complete',value)
    assert not o.d.revision and not o.d._checkpoint_outcomes and not o.registered


def test_registration_notification_can_request_close_without_reentrant_export(checkpoint):
    o=checkpoint
    def notified(value):o.d._export();o.d.reject()
    o.d.resourceRegistered.connect(notified)
    t=start(o,'register');value=returned(t);terminal(t,'complete',value)
    assert o.registered==[value] and len(o.results)==1 and not o.picked
    assert len(o.tasks)==1 and o.d.export is o.value and o.d._checkpoint_outcomes[-1]['acknowledged']


def test_synchronous_completion_then_start_error_does_not_reopen_task(checkpoint,monkeypatch):
    o=checkpoint
    def finish_then_raise(task):
        value=returned(task);terminal(task,'complete',value)
        raise RuntimeError('Synthetic late start error after confirmed return')
    monkeypatch.setattr(o.Task,'start',finish_then_raise);start(o,'export')
    assert o.d._task is None and not o.d._checkpoint_admission_unconfirmed
    assert o.d.export is o.value and o.d._checkpoint_outcomes[-1]['acknowledged']


def test_canonical_core_arguments_and_opt_in_routes_stay_exact(checkpoint):
    from core.training_process import _bytes
    o=checkpoint;t=start(o,'export');value=returned(t);terminal(t,'complete',value)
    kind,args,kw=o.calls[0]
    assert kind=='export' and args==(o.d.plan,o.d.contract,o.d.previous,str(o.value.path))
    assert kw['confirmed_selection']==hashlib.sha256(_bytes(o.d.previous)).hexdigest()
    assert kw['should_cancel']() is False
    o.d._review();t=o.tasks[-1];terminal(t,'complete',returned(t))
    o.d._register();t=o.tasks[-1];value=returned(t);terminal(t,'complete',value)
    kind,args,kw=o.calls[-1]
    assert kind=='register' and args==(o.value,o.d.plan,o.d.contract,o.d.previous,o.d.registry)
    assert kw['expected_registry']=='a'*64 and not o.routes
    QTest.mouseClick(o.d.optional_toggle,Qt.LeftButton)
    QTest.mouseClick(o.d.generate_button,Qt.LeftButton)
    QTest.mouseClick(o.d.evaluation_button,Qt.LeftButton)
    QTest.mouseClick(o.d.validation_button,Qt.LeftButton)
    assert [kind for kind,_ in o.routes]==['generate','evaluate','validate']


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_retained_terminal_error_and_start_hold(checkpoint,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=checkpoint;apply_theme(o.scope.app,theme);group=theme+'-checkpoint-custody'
    t=start(o,'export');value=returned(t);terminal(t,'cancelled',value)
    assert o.d.export is value and 'verified checkpoint export was retained' in o.d.status.text()
    capture(o.d,group,'01_known_return')
    def fail(task):raise RuntimeError('Synthetic start admission unknown')
    monkeypatch.setattr(o.Task,'start',fail);t=start(o,'export')
    assert o.d._task is t and o.d._checkpoint_admission_unconfirmed
    capture(o.d,group,'02_start_held')
