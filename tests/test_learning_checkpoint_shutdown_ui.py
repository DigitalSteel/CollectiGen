"""Controlled Training-controller shutdown with original checkpoint reading guards."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog,QWidget
from shiboken6 import isValid

from test_learning_checkpoint_export_outcomes_ui import Signals,start,returned,terminal
from test_learning_checkpoint_export_completion_ui import Reading
from test_learning_focused_help_ui import wait_for


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from qt_app import training_checkpoint_export_dialog as checkpoint
    from qt_app import training_workflow_controller as controller
    from PySide6.QtWidgets import QFileDialog
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    tasks=[];calls=[];cancelled=[];picked=[];readers=[]
    value=NS(path=Path('D:/Synthetic/checkpoint.safetensors'),sha256='b'*64)
    class Task:
        def __init__(self,jobs,label,work,**kw):
            self.work=work;self.signals=Signals();self.job_id='controlled-'+str(len(tasks));tasks.append(self)
        def start(self):pass
    monkeypatch.setattr(checkpoint,'CoordinatedCallTask',Task)
    monkeypatch.setattr(controller,'CoordinatedCallTask',lambda *a,**k:pytest.fail('Controller worker forbidden'))
    monkeypatch.setattr(checkpoint,'export_checkpoint',lambda *a,**k:(calls.append('export') or value))
    monkeypatch.setattr(checkpoint,'register_checkpoint_export',lambda *a,**k:(calls.append('register') or 'sha256:'+'c'*64))
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(picked.append(True) or str(value.path),''))
    cls=controller.TrainingWorkflowController
    if path:=os.environ.get('LRN_ORIGINAL_TRAINING_CONTROLLER'):
        node=next(n for n in ast.parse(Path(path).read_text(encoding='utf8')).body if isinstance(n,ast.ClassDef) and n.name==cls.__name__)
        ns=dict(controller.__dict__);exec(compile(ast.Module(body=[node],type_ignores=[]),path,'exec'),ns);cls=ns[node.name]
    parent=QWidget();qt_test_scope.show(parent,size=(360,180));jobs=NS(cancel=cancelled.append)
    def forbidden():pytest.fail('Training service factory forbidden')
    c=cls(jobs,parent,workflow_factory=forbidden,run_service=object())
    d=checkpoint.TrainingCheckpointExportDialog(NS(run_id='synthetic'),{}, {'step':1,'epoch':1},
        NS(snapshot=lambda:({},'a'*64)),jobs,parent)
    c._show(d);qt_test_scope.show(d,size=(1000,640))
    ready=[];registered=[];routes=[];results=[]
    c.backgroundWorkFinished.connect(lambda:ready.append(True));d.resourceRegistered.connect(registered.append)
    d.generationRequested.connect(lambda x:routes.append(x));d.finished.connect(results.append)
    o=NS(d=d,c=c,parent=parent,tasks=tasks,calls=calls,cancelled=cancelled,picked=picked,value=value,
         readers=readers,ready=ready,registered=registered,routes=routes,results=results,scope=qt_test_scope)
    yield o
    c._shutdown_timer.stop()
    for reader in readers:
        if isValid(reader):reader.refuse=False;reader.close()
    if isValid(d):
        if d._task is not None:terminal(tasks[-1],'cancelled')
        if isValid(d):d.reject()
    for dialog in tuple(c.dialogs):
        if isValid(dialog):QDialog.reject(dialog)
    parent.close()


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def late_refusal(o):
    t=start(o,'register');value=returned(t);assert o.c.request_background_shutdown()
    r=read(o);terminal(t,'complete',value);o.c._check_shutdown()
    return r


def test_original_idle_controller_refusal_witness(owner):
    o=owner;read(o)
    assert o.c.request_background_shutdown() is True
    assert not o.c._closing and not o.ready and o.d in o.c.dialogs


def test_original_late_controller_readiness_witness(owner):
    o=owner;t=start(o,'export');value=returned(t);assert o.c.request_background_shutdown()
    read(o);terminal(t,'complete',value);o.c._check_shutdown()
    assert not o.ready and o.d in o.c.dialogs


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_idle_refusal_requires_explicit_shutdown_retry(owner,marker):
    o=owner;r=read(o,marker);assert o.c.request_background_shutdown()
    assert o.c._shutdown_abandoned and not o.c._closing and not o.c._shutdown_timer.isActive()
    assert not o.cancelled and not o.ready and o.d in o.c.dialogs
    r.refuse=False;r.close();o.scope.settle(2);o.c._check_shutdown();assert not o.ready
    assert o.c.request_background_shutdown() is False
    assert not o.c.dialogs and not o.ready and not o.calls


def test_late_refusal_stops_polling_and_later_completion_cannot_revive_shutdown(owner):
    o=owner;r=late_refusal(o)
    assert o.registered and not o.ready and o.c._shutdown_abandoned
    assert not o.c._closing and not o.c._shutdown_timer.isActive()
    r.refuse=False;r.close();o.scope.settle(2)
    o.c._check_shutdown();assert not o.ready
    o.d.reject();o.scope.settle(2);o.c._check_shutdown()
    assert not o.ready and not o.c.dialogs and len(o.registered)==1 and len(o.calls)==1


def test_explicit_new_shutdown_rearms_after_abandonment(owner):
    o=owner;r=late_refusal(o);r.refuse=False;r.close()
    assert o.c.request_background_shutdown() is False
    assert not o.c._shutdown_abandoned and not o.c.dialogs and not o.ready and len(o.registered)==1


@pytest.mark.parametrize('operation',['export','register'])
def test_synchronous_cancel_return_defers_ready_until_after_caller_connects(owner,operation):
    o=owner;t=start(o,operation);value=returned(t)
    def cancel(job):o.cancelled.append(job);terminal(t,'complete',value)
    o.d.jobs.cancel=cancel;assert o.c.request_background_shutdown() is True
    assert not o.ready and not o.c.dialogs
    connected=[];o.c.backgroundWorkFinished.connect(lambda:connected.append(True))
    wait_for(lambda:bool(connected))
    o.c._check_shutdown();o.c._check_shutdown()
    assert o.ready==[True] and connected==[True] and o.cancelled==[t.job_id] and not o.routes


def test_owned_dialog_completion_and_physical_work_both_required(owner):
    o=owner;t=start(o,'export');o.c._retained_task=object();assert o.c.request_background_shutdown()
    terminal(t,'cancelled');o.c._check_shutdown();assert not o.ready
    o.c._retained_task=None;o.c._check_shutdown();assert o.ready==[True]


def test_timer_never_retries_reader_or_preflight(owner,monkeypatch):
    o=owner;r=late_refusal(o)
    monkeypatch.setattr(o.d,'confirm_shell_close',lambda:pytest.fail('Timer must not repeat reading preflight'))
    for _ in range(3):o.c._check_shutdown()
    assert r.isVisible() and not o.ready


def test_refusal_query_remains_pure_even_if_reader_already_closed(owner):
    o=owner;t=start(o,'export');assert o.c.request_background_shutdown();r=read(o);terminal(t,'cancelled')
    r.refuse=False;r.close();assert o.d.has_refused_shell_close()
    o.c._check_shutdown();assert o.c._shutdown_abandoned and not o.ready


class Editor(QDialog):
    editorCloseReady=Signal()
    def __init__(self,parent,*,finish=False):
        super().__init__(parent);self.dirty=True;self.attempts=0;self.finish=finish
    def has_unsaved_changes(self):return self.dirty
    def request_shell_close(self):
        self.attempts+=1
        if self.finish:self.dirty=False;self.reject()


def test_all_owned_reading_precedes_dirty_editor_effects(owner):
    o=owner;editor=o.c._show(Editor(o.parent));read(o)
    assert not o.c.confirm_editor_close() and editor.attempts==0 and not o.ready


def test_existing_dirty_editor_cancel_and_ready_forwarding_preserved(owner):
    o=owner;editor=o.c._show(Editor(o.parent));events=[]
    o.c.editorCloseReady.connect(lambda:events.append(True))
    assert not o.c.confirm_editor_close() and editor.attempts==1 and not o.c._closing
    editor.dirty=False;assert o.c.confirm_editor_close() and editor.isVisible()
    editor.editorCloseReady.emit();assert events==[True] and not o.ready


def test_synchronous_dirty_editor_finish_cannot_emit_early_readiness(owner):
    o=owner;editor=o.c._show(Editor(o.parent,finish=True))
    assert o.c.confirm_editor_close() and editor not in o.c.dialogs and not o.ready
    assert o.d in o.c.dialogs and not o.c._closing


def test_reading_error_and_reentrant_shutdown_fail_closed(owner,monkeypatch):
    o=owner;calls=[]
    def preflight():
        calls.append(True);assert o.c.request_background_shutdown();o.c._check_shutdown()
        raise OSError('Synthetic reading failure')
    monkeypatch.setattr(o.d,'confirm_shell_close',preflight)
    assert o.c.request_background_shutdown() and calls==[True]
    assert o.c._shutdown_abandoned and not o.ready and not o.cancelled and not o.c._closing


def test_new_owned_dialog_during_preflight_requires_fresh_request(owner,monkeypatch):
    o=owner;editor=o.c._show(Editor(o.parent));created=[]
    def preflight():created.append(o.c._show(QDialog(o.parent)));return True
    monkeypatch.setattr(o.d,'confirm_shell_close',preflight)
    assert not o.c.confirm_editor_close() and editor.attempts==0 and not o.ready
    assert created[-1] in o.c.dialogs


def test_normal_idle_completion_notification_still_occurs(owner):
    o=owner;o.d.reject();assert o.ready==[True] and not o.c.dialogs


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_fallback_reading_guard_precedes_generic_editor_effects(owner,marker):
    o=owner;editor=o.c._show(Editor(o.parent));r=Reading(editor,marker);o.readers.append(r)
    assert not o.c.confirm_editor_close() and editor.attempts==0 and not o.ready


def test_pending_timer_only_queries_state_until_original_close_completes(owner,monkeypatch):
    o=owner;t=start(o,'export');assert o.c.request_background_shutdown()
    monkeypatch.setattr(o.d,'confirm_shell_close',lambda:pytest.fail('Polling cannot preflight reading'))
    o.c._check_shutdown();assert not o.ready
    terminal(t,'cancelled');o.c._check_shutdown();assert o.ready==[True]


def test_visible_owned_refusal_blocks_ready_without_physical_work(owner):
    o=owner
    class Refuser(QDialog):
        def reject(self):pass
    held=o.c._show(Refuser(o.parent))
    assert o.c.request_background_shutdown() and held in o.c.dialogs
    o.c._check_shutdown();assert not o.ready and not o.c.has_active_background_work()
    QDialog.reject(held);assert o.ready==[True]


def test_new_shutdown_with_active_work_rearms_once_after_refusal(owner):
    o=owner;r=late_refusal(o);r.refuse=False;r.close()
    t=start(o,'export');value=returned(t);assert o.c.request_background_shutdown()
    assert not o.c._shutdown_abandoned and not o.ready
    terminal(t,'complete',value);o.c._check_shutdown();o.c._check_shutdown()
    assert o.ready==[True] and len(o.registered)==1 and len(o.calls)==2


def test_refusal_query_error_abandons_without_retrying_task(owner,monkeypatch):
    o=owner;t=start(o,'export');assert o.c.request_background_shutdown()
    def error():raise RuntimeError('Synthetic refusal query unavailable')
    monkeypatch.setattr(o.d,'has_refused_shell_close',error);o.c._check_shutdown()
    assert o.c._shutdown_abandoned and not o.c._shutdown_timer.isActive()
    assert o.d._task is t and o.cancelled==[t.job_id] and not o.ready
