"""Opt-in footer cleanup survives terminal delivery until physical worker drain."""
from pathlib import Path
import os
import threading

import pytest
from PySide6.QtTest import QTest

from tests.test_job_progress_ui import ui, qt_scope, settle


def capture(owner,name):
    folder=os.environ.get('REFINEMENT_DRAIN_CAPTURES')
    if not folder:return
    root=Path(folder).resolve()
    assert root.is_relative_to(Path(__file__).resolve().parents[1]/'.tmp')
    root.mkdir(parents=True,exist_ok=True)
    assert owner.grab().save(str(root/(name+'.png')))


@pytest.mark.parametrize('outcome',['complete','failed','cancelled'])
def test_terminal_footer_retains_exact_scope_until_worker_drains(ui,monkeypatch,outcome):
    from PySide6.QtGui import QFont, QFontDatabase
    from qt_app.theme import apply_theme
    from qt_app.job_progress import bind_job_progress
    from qt_app.workers import CoordinatedCallTask
    if os.name=='nt':
        fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        for name in ('segoeui.ttf','segoeuib.ttf'):
            assert QFontDatabase.addApplicationFont(str(fonts/name))>=0
    ui.app.setFont(QFont('Segoe UI',10))
    apply_theme(ui.app,os.environ.get('REFINEMENT_DRAIN_THEME','dark'),False)
    ui.owner.resize(1920,1080);settle(ui.app)
    release=threading.Event();cleanup=threading.Event();entered=threading.Event()
    original=ui.jobs._notify_listeners
    def hold_terminal(job,listeners):
        original(job,listeners)
        entered.set()
        assert cleanup.wait(5),'Synthetic worker cleanup release timed out'
    monkeypatch.setattr(ui.jobs,'_notify_listeners',hold_terminal)
    def work(job):
        while not release.wait(.005):
            if job.cancel_requested:raise InterruptedError('Cancelled read')
        if outcome=='failed':raise ValueError('Synthetic read failure')
        return 'read complete'
    scope=ui.jobs.create_execution_scope()
    task=CoordinatedCallTask(ui.jobs,'Review image details',work,resource='io',execution_scope=scope)
    guard_threads=[];ui_thread=threading.get_ident()
    def drained():
        guard_threads.append(threading.get_ident())
        return scope.physically_drained()
    binding=bind_job_progress(ui.owner,task,title='Review image details',unit='participants',
                              drain_guard=drained)
    try:
        task.start();settle(ui.app,lambda:ui.jobs.get(task.job_id).state=='running')
        if outcome=='cancelled':binding.cancel()
        else:release.set()
        settle(ui.app,entered.is_set)
        binding.refresh();settle(ui.app)
        assert ui.jobs.get(task.job_id).state==outcome
        assert not scope.physically_drained()
        assert binding.task is task and binding.timer.isActive()
        assert binding.phase.isVisibleTo(ui.owner)
        assert binding.phase.text()=='Review image details · Finishing background cleanup'
        assert binding.activity.isVisibleTo(ui.owner) and not binding.stop.isEnabled()
        assert 'Total not yet known' in binding.bar.format()
        if outcome=='complete':
            QTest.qWait(1100)
            assert 'Elapsed 1s' in binding.bar.format()
        capture(ui.owner,outcome+'-cleanup-retained')
        other=CoordinatedCallTask(ui.jobs,'Other window work',lambda job:None)
        with pytest.raises(RuntimeError,match='active operation'):
            binding.attach(other,title='Other',unit='items')
        cleanup.set();settle(ui.app,lambda:scope.physically_drained() and binding.task is None)
        assert not binding.timer.isActive() and binding.phase.isHidden() and binding.activity.isHidden()
        assert guard_threads and set(guard_threads)=={ui_thread}
        capture(ui.owner,outcome+'-drained')
    finally:
        release.set();cleanup.set()


def test_drain_guard_rejects_noncallable_without_claiming_owner(ui):
    from qt_app.job_progress import bind_job_progress
    from qt_app.workers import CoordinatedCallTask
    task=CoordinatedCallTask(ui.jobs,'Review details',lambda job:None)
    with pytest.raises(TypeError,match='nonblocking'):
        bind_job_progress(ui.owner,task,title='Review details',drain_guard=False)
    assert ui.owner._window_job_progress.task is None
