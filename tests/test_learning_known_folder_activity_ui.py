"""Existing window progress over known-folder memory actors;no read functions."""
from types import SimpleNamespace
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont,QFontDatabase,QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton

from test_learning_known_folders_admission_ui import review,STOCK
from test_learning_focused_help_ui import capture


@pytest.fixture
def source_app(monkeypatch):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):monkeypatch.setenv('QT_QPA_PLATFORM','windows')
    return QApplication.instance() or QApplication([])


def begin(o,phase='read',state='running'):
    job=SimpleNamespace(state=state,current=0,total=0,message='',cancel_requested=False,queue_wait_seconds=0)
    o.owner.jobs.get=lambda key:job
    def cancel(key):o.state.cancelled.append(key);job.cancel_requested=True
    o.owner.jobs.cancel=cancel
    if phase=='read':o.d._read_swarm()
    else:o.d._run("Checking the selected folder's recorded source…",lambda _:pytest.fail('No actual source check'),lambda value:None)
    task=o.state.tasks[-1];progress=o.d._window_job_progress;progress.refresh()
    return task,progress,job


@pytest.mark.parametrize('phase',['read','check'])
@pytest.mark.parametrize('state',['queued','running'])
def test_unknown_total_activity_elapsed_and_stop_keep_original_task(qt_test_scope,monkeypatch,phase,state):
    with review(qt_test_scope,monkeypatch,mode='confirmed') as o:
        task,p,job=begin(o,phase,state);p._started-=3;p.refresh();qt_test_scope.settle(2)
        assert p.task is task and o.d._task is task and p.activity.active
        assert p.activity.isVisible() and 'Elapsed 3s' in p.bar.text() and 'Total not yet known' in p.bar.text()
        assert p.bar.value()==0 and '%' not in p.bar.text() and not p.stop.isVisible() and o.d.stop.isVisible()
        if state=='queued':assert 'Waiting for background capacity' in p.phase.text()
        QTest.mouseClick(o.d.stop,Qt.LeftButton);p.refresh()
        assert o.state.cancelled==['original-job'] and job.cancel_requested and task._observer=='original-observer'
        assert o.d._task is task and len(o.state.tasks)==1 and o.state.reads==0
        if state=='running':assert 'Stopping at a safe boundary' in p.phase.completeText()
        else:assert 'Waiting for background capacity' in p.phase.completeText()


@pytest.mark.parametrize('mode',STOCK+['unknown_id','unknown_no_id'])
def test_startup_refusal_or_uncertainty_is_not_healthy_activity(qt_test_scope,monkeypatch,mode):
    with review(qt_test_scope,monkeypatch,mode=mode) as o:
        o.d._read_swarm();task=o.state.tasks[-1];p=o.d._window_job_progress
        assert p.task is None and not p.activity.active and not p.timer.isActive()
        assert not p.bar.isVisible()
        assert o.d.status.isVisible()
        if mode in STOCK:assert o.d._task is None and not o.d._admission_unconfirmed
        else:
            assert o.d._task is task and o.d._admission_unconfirmed and o.d.stop.isVisible()
            o.d.reject();assert o.d.isVisible() and o.d._task is task and not p.activity.active
        assert len(o.state.tasks)==1 and o.state.reads==0


@pytest.mark.parametrize('outcome',['complete','failed','cancelled'])
def test_terminal_retires_own_activity_without_dispatching_preview(qt_test_scope,monkeypatch,outcome):
    with review(qt_test_scope,monkeypatch,mode='confirmed') as o:
        task,p,job=begin(o,'check')
        if outcome=='complete':task.signals.complete.emit('synthetic-path')
        elif outcome=='failed':task.signals.failed.emit('Synthetic source changed;review again.')
        else:task.signals.cancelled.emit()
        assert o.d._task is None and p.task is None and not p.activity.active and not p.timer.isActive()
        assert o.d.isVisible() and not o.state.parent_actions and o.state.reads==0


def test_stale_terminal_cannot_retire_replacement_activity(qt_test_scope,monkeypatch):
    with review(qt_test_scope,monkeypatch,mode='confirmed') as o:
        old,p,_=begin(o,'check');old.signals.cancelled.emit()
        new,again,_=begin(o,'check');assert again is p
        old.signals.cancelled.emit();old.signals.failed.emit('late old failure')
        assert p.task is new and o.d._task is new and p.activity.active
        new.signals.cancelled.emit();assert p.task is None and o.d._task is None


def test_confirmed_readonly_close_detaches_and_retires_presentation(qt_test_scope,monkeypatch):
    with review(qt_test_scope,monkeypatch,mode='confirmed') as o:
        task,p,_=begin(o);o.d.reject()
        assert not o.d.isVisible() and o.d._task is None and p.task is None
        assert not p.activity.active and not p.timer.isActive() and task._cancelled
        assert o.state.detached==[('original-job','original-observer')]
        task.signals.complete.emit(({},o.d.review))
        assert not o.d.isVisible() and not o.state.parent_actions


def test_reduced_motion_keeps_elapsed_unknown_total_and_stop(qt_test_scope,monkeypatch):
    with review(qt_test_scope,monkeypatch,mode='confirmed') as o:
        task,p,_=begin(o)
        # Exercise the stock style-hint branch;this is not an OS-setting trial.
        monkeypatch.setattr(p.activity,'_motion_enabled',lambda:False)
        p.refresh();qt_test_scope.settle(2)
        assert p.activity.active and not p.activity._timer.isActive()
        assert 'Elapsed' in p.bar.text() and o.d.stop.isVisible()
        assert p.task is task and o.d._task is task


@pytest.mark.parametrize('phase',['read','check'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_normal_work_stop_and_terminal(source_app,qt_test_scope,monkeypatch,phase,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        with review(qt_test_scope,monkeypatch,mode='confirmed',theme=theme) as o:
            group=theme+'-'+phase;task,p,_=begin(o,phase);p._started-=2;p.refresh()
            qt_test_scope.settle(2);capture(o.d,group,'01_normal_work')
            assert p.activity.isVisible() and o.d.stop.isVisible()
            assert not o.d.status.isVisible()
            QTest.mouseClick(o.d.stop,Qt.LeftButton);p.refresh();capture(o.d,group,'02_stop_requested')
            assert o.d.isVisible() and o.d._task is task and o.state.cancelled==['original-job']
            task.signals.cancelled.emit();qt_test_scope.settle(2);capture(o.d,group,'03_terminal')
            assert p.task is None and not p.activity.active and o.d._task is None
            assert o.d.status.isVisible()
            assert not o.state.parent_actions and o.state.reads==0
    finally:assert QFontDatabase.removeApplicationFont(font)


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_error_and_uncertain_close_attention(source_app,qt_test_scope,monkeypatch,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        group=theme+'-attention'
        with review(qt_test_scope,monkeypatch,mode='confirmed',theme=theme) as o:
            task,p,_=begin(o,'check');task.signals.failed.emit('Source settings changed. Review the recorded source before previewing again.')
            qt_test_scope.settle(2);capture(o.d,group,'01_source_error')
            assert p.task is None and not p.activity.active and o.d.status.isVisible()
        with review(qt_test_scope,monkeypatch,mode='unknown_id',theme=theme) as o:
            o.d._read_swarm();p=o.d._window_job_progress
            qt_test_scope.settle(2);capture(o.d,group,'02_uncertain_start')
            assert not p.activity.active and o.d._task is not None and o.d.status.isVisible()
            back=next(b for b in o.d.findChildren(QPushButton) if b.text()=='Back to Models')
            QTest.mouseClick(back,Qt.LeftButton);qt_test_scope.settle(2)
            capture(o.d,group,'03_close_pending')
            assert o.d.isVisible() and o.d._task is not None and o.d.stop.isVisible()
            assert not p.activity.active and 'Close is pending' in o.d.status.text()
    finally:assert QFontDatabase.removeApplicationFont(font)
