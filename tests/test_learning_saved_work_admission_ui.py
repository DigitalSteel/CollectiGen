"""Saved-work task ownership with memory coordinator stand-ins;no storage IO."""
from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from PySide6.QtCore import QObject,Signal
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid,delete
from qt_app import generation_saved_work_dialog as owner


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal()


@contextmanager
def actor(scope,tmp_path,monkeypatch):
    state=SimpleNamespace(mode='normal',tasks=[],starts=0,cancels=[],dialog=None,work=[],completed=[],cancel_error=False)
    def forbidden(*a,**kw):pytest.fail('Actual saved storage/import/export/recovery operation forbidden')
    for name in ['list_recent_saved_work','import_selected_saved_work','export_selected_saved_work','export_reviewed_setup','review_setup_export','read_recipe_import_evidence']:
        monkeypatch.setattr(owner,name,forbidden)
    class Task:
        def __init__(self,jobs,name,callable_,**kw):
            self.job_id='';self.callable=callable_;self.signals=Signals();state.tasks.append(self)
        def start(self):
            state.starts+=1;mode=state.mode
            if mode=='shutdown':raise RuntimeError('Background work is shutting down.')
            if mode=='capacity':raise RuntimeError('Background work queue is at capacity; retry after active work finishes.')
            if mode=='same_text_wrong_type':raise ValueError('Background work is shutting down.')
            if mode=='unknown':raise RuntimeError('Synthetic unknown launch')
            if mode=='missing_id':self.job_id=None;raise RuntimeError('Background work is shutting down.')
            if mode=='entered':
                self.callable(None);raise RuntimeError('Background work queue is at capacity; retry after active work finishes.')
            self.job_id='synthetic-'+str(state.starts)
            if mode=='enrolled':raise RuntimeError('Synthetic admission unconfirmed')
            if mode=='enrolled_rejection':raise RuntimeError('Background work is shutting down.')
            if mode=='destroyed':delete(state.dialog);raise RuntimeError('Synthetic late launch error')
            if mode=='terminal_raise':
                self.signals.complete.emit('memory-result');raise RuntimeError('Synthetic error after terminal delivery')
            if mode=='failed_raise':
                self.signals.failed.emit('Synthetic terminal failure');raise RuntimeError('Synthetic error after terminal failure')
    def cancel(job_id):
        state.cancels.append(job_id)
        if state.cancel_error:raise RuntimeError('Synthetic cancellation request failed')
    jobs=SimpleNamespace(cancel=cancel)
    monkeypatch.setattr(owner,'CoordinatedCallTask',Task)
    d=owner.SavedGenerationWorkDialog(jobs,tmp_path/'synthetic-no-files','drafts',selection_only=True);state.dialog=d
    # The initial page is a supplied terminal DTO;its file-reading callable never runs.
    state.tasks[-1].signals.complete.emit(dict(items=[],next_offset=None,truncated=False,skipped=0))
    results=[];finished=[];d.finished.connect(results.append);d.background_work_finished.connect(lambda:finished.append(True))
    scope.show(d,size=(850,500))
    def run(completed=None):
        def work(cancelled):state.work.append(cancelled());return 'memory-result'
        before=len(state.tasks)
        d._run('Synthetic saved-work operation',work,completed or state.completed.append)
        return state.tasks[before] if len(state.tasks)>before else state.tasks[-1]
    try:yield SimpleNamespace(d=d,state=state,run=run,results=results,finished=finished,jobs=jobs)
    finally:
        if isValid(d):
            if d._task is not None:d._task.signals.failed.emit('Synthetic fixture cleanup terminal')
            d.reject();scope.settle(2)


@pytest.mark.parametrize('mode',['unknown','enrolled','enrolled_rejection','entered','missing_id','same_text_wrong_type'])
def test_uncertain_start_retains_exact_task_and_blocks_replacement(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode=mode;task=o.run();count=len(o.state.tasks)
        assert o.d._task is task and o.d._admission_unconfirmed and o.d.has_active_background_work()
        assert not o.d.refresh_button.isEnabled() and not o.d.close_button.isEnabled()
        o.run();o.d.accept();o.d.done(QDialog.Rejected)
        assert len(o.state.tasks)==count and not o.results and o.d.isVisible()
        assert task._saved_work_invocation['entered']==(mode=='entered')


@pytest.mark.parametrize('mode',['shutdown','capacity'])
def test_exact_stock_rejection_releases_for_deliberate_retry(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode=mode;task=o.run()
        assert o.d._task is None and not o.d._admission_unconfirmed and not o.state.work
        assert o.d.refresh_button.isEnabled() and 'not admitted' in o.d.status.text()
        count=len(o.state.tasks);assert count==2
        o.state.mode='normal';new=o.run();assert new is not task and o.d._task is new
        task.signals.complete.emit('stale');assert o.d._task is new and not o.state.completed


def test_presentation_failure_before_start_does_not_claim_admission(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        original=o.d._update_actions;calls=[]
        def update():
            calls.append(True)
            if len(calls)==1:raise RuntimeError('Synthetic pre-start presentation failure')
            original()
        monkeypatch.setattr(o.d,'_update_actions',update);before=o.state.starts;o.run()
        assert o.state.starts==before and o.d._task is None and not o.d._admission_unconfirmed


@pytest.mark.parametrize('mode',['terminal_raise','failed_raise'])
def test_terminal_delivery_then_start_error_cannot_resurrect_owner(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode=mode;task=o.run()
        assert task._saved_work_invocation['terminal'] and o.d._task is None and not o.d._admission_unconfirmed
        task.signals.complete.emit('duplicate');task.signals.failed.emit('duplicate')
        assert o.state.completed==(['memory-result'] if mode=='terminal_raise' else [])


def test_terminal_callback_can_start_replacement_without_old_error_overwriting_it(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode='terminal_raise';replacements=[]
        def completed(value):
            o.state.completed.append(value);o.state.mode='normal';replacements.append(o.run())
        old=o.run(completed)
        assert replacements and o.d._task is replacements[0] and o.d._task is not old
        assert not o.d._admission_unconfirmed and o.state.completed==['memory-result']


@pytest.mark.parametrize('terminal',['complete','failed','cancelled'])
def test_close_waits_for_original_terminal_and_delivers_once(qt_test_scope,tmp_path,monkeypatch,terminal):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode='enrolled';task=o.run();o.d.close()
        assert o.d._task is task and o.d.isVisible() and not o.results
        assert o.state.cancels==[task.job_id]
        if terminal=='complete':task.signals.complete.emit('memory-result')
        elif terminal=='failed':task.signals.failed.emit('Synthetic terminal failure')
        else:task.signals.cancelled.emit()
        assert o.results==[QDialog.Rejected] and o.finished==[True] and o.d._task is None
        task.signals.complete.emit('duplicate');o.d.accept();o.d.reject();o.run()
        assert o.results==[QDialog.Rejected] and len(o.state.tasks)==2


def test_cancellation_error_keeps_original_observation(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        task=o.run();o.state.cancel_error=True;o.d.cancel_loading()
        assert o.d._task is task and o.d._cancel_requested and not o.results
        assert task.callable(None)=='memory-result' and o.state.work==[True]
        task.signals.cancelled.emit();assert o.d._task is None


def test_destroyed_qt_presentation_does_not_erase_uncertain_task(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.state.mode='destroyed';task=o.run()
        assert not isValid(o.d) and o.d._task is task and o.d._admission_unconfirmed
        task.signals.complete.emit('memory-result')
        assert o.d._task is None and not o.d._admission_unconfirmed and not o.state.completed


def test_terminal_during_cancel_can_destroy_presentation(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        task=o.run()
        def cancel(_):delete(o.d);task.signals.cancelled.emit()
        o.jobs.cancel=cancel;o.d.cancel_loading()
        assert not isValid(o.d) and o.d._task is None


def test_terminal_during_cancel_keeps_terminal_status(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        task=o.run()
        o.jobs.cancel=lambda _:task.signals.cancelled.emit()
        o.d.cancel_loading()
        assert o.d._task is None
        assert o.d.status.text()=="Operation cancelled. No further files will be read."
