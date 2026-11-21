"""Original task/result custody with fabricated snapshots, never real writers."""
import ast,json,time
from dataclasses import replace
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QObject,Signal,QTimer
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


class Signals(QObject):
    complete=Signal(object)
    failed=Signal(str)


class ControlledTask:
    def __init__(self,operation):self.operation=operation;self.signals=Signals()
    def run(self):
        try:value=self.operation()
        except Exception as error:self.signals.failed.emit(str(error))
        else:self.signals.complete.emit(value)


class ControlledPool:
    def __init__(self):self.tasks=[];self.reject=False;self.attempted=None
    def start(self,task):
        self.attempted=task
        if self.reject:raise RuntimeError('Synthetic dispatch unavailable')
        self.tasks.append(task)  # No actual QRunnable or native pool execution.


@pytest.fixture
def delivery(prepared,tmp_path,monkeypatch):
    from core import tag_record_save as backend
    o=prepared;p=o.p
    assert p._prepare_tag_save(auto=True)
    original=o.admissions[0][0]
    request=replace(original,record=replace(original.record,path=tmp_path/'delivery-only-tag.json'),
        authorities=replace(original.authorities,relationship_user=tmp_path/'delivery-only-relations.json'))
    saved_bytes=json.dumps({'synthetic_result':True,'record':json.loads(request.record.record_json)}).encode()
    relationship_bytes=b'{"synthetic_result_relationships":true}'
    request.record.path.write_bytes(saved_bytes);request.authorities.relationship_user.write_bytes(relationship_bytes)
    result=NS(database=NS(_loaded_bytes=saved_bytes),services=NS(synthetic=True),relationship_bytes=relationship_bytes,record_id='a')
    o.request=request;o.result=result;o.pool=ControlledPool();p.pool=o.pool
    o.starts=[];o.finishes=[];o.adoptions=[];o.completions=[];o.background=[];o.worker_calls=[];o.recovery_calls=[];o.current_checks=[];o.warnings=[]
    # Stock warning's presentation boundary only; manual caller routing/title
    # and honest outcome wording are checked without another modal test loop.
    p._tag_save_problem.__func__.__globals__['QMessageBox']=NS(warning=lambda *a:o.warnings.append((a[1],a[2])))
    o.acquired=True;o.worker_error=False;o.recovery_current=True;o.recovery_database=NS(_loaded_bytes=saved_bytes);o.recovery_services=NS(synthetic_recovery=True);o.completion_error=False
    p.state.begin_long_operation=lambda operation,label:o.starts.append((operation,label)) or (o.acquired,'another synthetic operation')
    p.state.finish_long_operation=lambda operation:o.finishes.append(operation)
    p.background_work_finished=NS(emit=lambda:o.background.append(True))
    p._adopt_tag_save_authority=lambda *args:o.adoptions.append(args)
    # The preparation fixture's admitted marker was not a real task. Start this
    # isolated lifecycle from a fresh marker; it is not retirement evidence.
    p._tag_save_task=None;p._tag_save_outcome=None;p._tag_close_after_save=None;p._pending_tag_conflict_handoff=None
    p.setParent(o.root);p.hide()  # Original helper's no-modal window is this root.
    def adapter(incoming):
        assert incoming is request;o.worker_calls.append(incoming)
        if o.worker_error:raise OSError('Synthetic worker result unavailable')
        return result
    def recover(path,authorities,*,rule_pair_admission):
        assert path==request.record.path and authorities is request.authorities
        o.recovery_calls.append((path,rule_pair_admission));return o.recovery_database,o.recovery_services
    def current(*args):o.current_checks.append(args);return o.recovery_current
    monkeypatch.setattr(backend,'tag_save_authority_is_current',current)
    def forbidden(*a,**kw):pytest.fail('Unexpected created-record adoption or actual backend writer')
    monkeypatch.setattr(backend,'prepare_created_tag_adoption_steps',forbidden)
    namespace={'__package__':'qt_app','__name__':'qt_app._task_delivery_test','AsyncCallTask':ControlledTask,'save_tag_details':adapter,'load_tag_save_authority':recover,'isValid':isValid,'QTimer':QTimer,'time':time}
    t=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage');node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_start_tag_record_save')
    exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-task-delivery','exec'),namespace)
    p._start_tag_record_save=MethodType(namespace['_start_tag_record_save'],p)
    def complete(value):
        assert p._tag_save_task is None  # Original release precedes GUI completion.
        o.completions.append(value)
        if o.completion_error:raise RuntimeError('Synthetic display needs attention')
    o.complete=complete;o.namespace=namespace
    yield o
    assert not p.tags.path.exists()  # Original backend Tag path never written.


def start(o):return o.p._start_tag_record_save(o.request,o.complete,auto=True)


def test_operation_refusal_does_not_dispatch_or_release_unowned_operation(delivery):
    o=delivery;o.acquired=False
    assert not start(o) and not o.pool.tasks and not o.finishes
    assert o.p._tag_save_task is None and o.p._tag_save_outcome is None and o.root.isEnabled()


@pytest.mark.parametrize('failure',['construction','dispatch'])
def test_start_failures_preserve_draft_and_release_acquired_operation(delivery,failure):
    o=delivery;draft=o.p.tag_notes.toPlainText()
    if failure=='construction':
        def fail(*a):raise RuntimeError('Synthetic task construction unavailable')
        o.namespace['AsyncCallTask']=fail
    else:o.pool.reject=True
    assert not start(o) and o.p._tag_save_task is None and o.p._tag_save_pending
    assert o.p._tag_save_outcome is False and o.root.isEnabled() and len(o.finishes)==1
    assert o.p.tag_notes.toPlainText()==draft and not o.completions and not o.worker_calls
    assert o.p.tag_save_status.text().startswith('Not saved' if failure=='construction' else 'Save result needs review')


@pytest.mark.parametrize('enabled',[True,False])
def test_matching_result_delivers_once_restores_prior_window_and_close_request(delivery,enabled):
    o=delivery;o.root.setEnabled(enabled);closed=[]
    if enabled:
        close_after=QDialog(o.root);close_after.accepted.connect(lambda:closed.append(True));o.p._tag_close_after_save=close_after
    assert start(o);task=o.pool.tasks[0]
    assert o.p._tag_save_task is task and not o.root.isEnabled() and o.p._tag_save_pending and not o.completions
    task.run()
    assert o.p._tag_save_task is None and o.p._tag_save_outcome is True and not o.p._tag_save_pending
    assert o.root.isEnabled()==enabled and o.adoptions==[(o.result.database,o.result.services)]
    assert o.completions==[o.result] and len(o.finishes)==1 and task._tag_callbacks_disconnected
    task.signals.complete.emit(o.result);task.signals.failed.emit('Duplicate terminal signal')
    assert o.completions==[o.result] and len(o.finishes)==1 and closed==([True] if enabled else [])


@pytest.mark.parametrize('failure',['worker','mismatch','recovery-error','stale-recovery'])
def test_failed_or_stale_result_keeps_custody_through_recovery_without_writer_replay(delivery,failure):
    o=delivery;draft=o.p.tag_notes.toPlainText();o.worker_error=failure!='mismatch'
    assert start(o);task=o.pool.tasks[0]
    if failure=='mismatch':o.request.record.path.write_bytes(b'{"synthetic_newer_snapshot":true}')
    task.run()
    assert len(o.pool.tasks)==2 and o.p._tag_save_task is task and not o.root.isEnabled() and not o.finishes
    recovery=o.pool.tasks[1]
    if failure=='recovery-error':recovery.signals.failed.emit('Synthetic recovery unavailable')
    else:
        o.recovery_current=failure!='stale-recovery';o.recovery_database._loaded_bytes=o.request.record.path.read_bytes();recovery.run()
    assert o.p._tag_save_task is None and o.p._tag_save_outcome is False and o.p._tag_save_pending
    assert o.root.isEnabled() and o.p.tag_notes.toPlainText()==draft and not o.completions and len(o.finishes)==1
    assert len(o.pool.tasks)==2 and len(o.worker_calls)==1
    assert task._tag_callbacks_disconnected and recovery._tag_callbacks_disconnected
    assert o.p.tag_save_status.text().startswith('Save result needs review')
    assert 'may have completed' in o.p.tag_save_status.text()
    task.signals.complete.emit(o.result);assert not o.completions


def test_completion_display_error_retains_known_synthetic_success(delivery):
    o=delivery;o.completion_error=True;assert start(o);o.pool.tasks[0].run()
    assert o.p._tag_save_outcome is True and not o.p._tag_save_pending and o.completions==[o.result]
    assert 'saved' in o.p.tag_save_status.text().lower() and 'attention' in o.p.tag_save_status.text().lower()
    assert o.root.isEnabled() and len(o.finishes)==1 and len(o.pool.tasks)==1


def test_manual_uncertain_result_warning_keeps_original_review_boundary(delivery):
    o=delivery;o.worker_error=True
    assert o.p._start_tag_record_save(o.request,o.complete,auto=False)
    o.pool.tasks[0].run();o.pool.tasks[1].signals.failed.emit('Synthetic reload unavailable')
    assert len(o.warnings)==1 and o.warnings[0][0]=='Save result needs review'
    assert 'may have completed' in o.warnings[0][1]
    assert o.p._tag_save_pending and not o.completions and len(o.finishes)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_busy_and_recovery_error_feedback_on_original_panel(delivery,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=delivery;apply_theme(o.scope.app,theme);o.worker_error=True
    assert start(o);capture(o.root,theme+'-tag-task-delivery','01_busy_original_panel')
    o.pool.tasks[0].run();o.pool.tasks[1].signals.failed.emit('Synthetic source recovery unavailable')
    assert o.p._tag_save_outcome is False and o.root.isEnabled() and not o.completions
    capture(o.root,theme+'-tag-task-delivery','02_draft_retained_after_error')
