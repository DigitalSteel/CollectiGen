"""Accepted result custody with generated notices/pixels; no image/profile scans."""
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from core.background_jobs import BackgroundJobManager
from core.duplicate_finder import DuplicateDistinctDecision,DuplicateDecisionStore
from test_learning_focused_help_ui import wait_for,capture


class Decisions:
    def __init__(self,root):
        self.rows=tuple(DuplicateDistinctDecision('generated-'+str(i),'2026-10-30T12:00:00+00:00','Generated independent comparison '+str(i),'first-'+str(i),root/('generated-first-'+str(i)+'.png'),'second-'+str(i),root/('generated-second-'+str(i)+'.png')) for i in [1,2])
        self.entered=Event();self.release=Event();self.attempts=[];self.mode='success'
    def history(self):return self.rows
    def remove_key(self,key):
        self.attempts.append(key);self.entered.set();assert self.release.wait(10),'owned generated operation not released'
        if self.mode=='failure':raise OSError('Generated persistence error;no real store used')
        self.rows=tuple(row for row in self.rows if row.key!=key)
        return self.mode!='absent'


def make(scope,monkeypatch,root,decisions=None):
    import qt_app.duplicate_finder_dialog as ui
    preview_tasks=[];original=ui.AsyncCallTask
    def preview_task(fn):
        task=original(fn);preview_tasks.append(task);return task
    def generated_pixels(_path):
        image=QImage(80,60,QImage.Format_RGB32);image.fill(Qt.darkCyan);return image
    monkeypatch.setattr(ui,'AsyncCallTask',preview_task);monkeypatch.setattr(ui,'QImage',generated_pixels);monkeypatch.setattr(ui,'content_safety_policy',lambda:None)
    warnings=[];monkeypatch.setattr(ui.QMessageBox,'warning',lambda *a,**k:warnings.append((a[1],a[2])))
    store=decisions or Decisions(root);manager=BackgroundJobManager(limits={'io':1});state=NS(settings=NS(gallery_blur_unknown=False),jobs=manager,duplicates=NS(decisions=store));d=ui.DistinctHistoryDialog(state);scope.show(d,size=(1080,790));changed=[];finished=[];d.changed.connect(changed.append);d.finished.connect(finished.append)
    return NS(d=d,scope=scope,store=store,manager=manager,changed=changed,finished=finished,warnings=warnings,previews=preview_tasks)


def settle(o):wait_for(lambda:o.d._task is None);QApplication.processEvents()


def cleanup(o):
    if isinstance(o.store,Decisions):o.store.release.set()
    assert o.manager.shutdown(wait=True,timeout=2),'owned coordinator did not drain'
    for t in o.previews:wait_for(t.is_finished)
    QApplication.processEvents()
    if isValid(o.d):
        assert o.d._task is None,'terminal result was not delivered to owner'
        o.d.close()


@pytest.fixture
def owner(qt_test_scope,monkeypatch,tmp_path):
    o=make(qt_test_scope,monkeypatch,tmp_path)
    try:yield o
    finally:cleanup(o)


def remove(o,*,accept=True,group=None):
    import qt_app.duplicate_finder_dialog as ui
    confirmations=[]
    def choose():
        box=QApplication.activeModalWidget();assert isinstance(box,QMessageBox)
        assert box.windowTitle()=='Remove Reviewed-Distinct Mark'
        assert box.defaultButton().text()=='Cancel' and box.escapeButton().text()=='Cancel'
        confirmations.append(True)
        if group:capture(box,group,'02_explicit_confirmation')
        target=next(b for b in box.buttons() if b.text()==('Remove Mark' if accept else 'Cancel'))
        QTest.mouseClick(target,Qt.LeftButton)
    QTimer.singleShot(0,choose);QTest.mouseClick(o.d.remove,Qt.LeftButton);assert confirmations==[True]


@pytest.mark.parametrize('route',['close','escape','reject','done'])
@pytest.mark.parametrize('mode',['success','failure'])
def test_pending_completion_retains_observer_and_exact_terminal_result(owner,route,mode):
    o=owner;o.store.mode=mode;remove(o);wait_for(o.store.entered.is_set);task=o.d._task;key='generated-1'
    if route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    elif route=='done':o.d.done(QDialog.Rejected)
    else:getattr(o.d,route)()
    assert o.d.isVisible() and not o.finished and task._observer and not task._cancelled
    assert not o.changed and o.store.attempts==[key] and not o.d.remove.isEnabled()
    o.store.release.set();settle(o);assert o.d.isVisible() and not o.finished
    if mode=='success':assert o.changed==[key] and 'mark removed' in o.d.outcome.text() and o.d.table.rowCount()==1
    else:assert o.changed==[] and 'not confirmed' in o.d.outcome.text() and o.d.remove.isEnabled() and len(o.warnings)==1
    QTest.qWait(25);assert o.store.attempts==[key]
    QTest.mouseClick(o.d.close_button,Qt.LeftButton);assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_confirmation_delayed_progress_and_known_result(owner,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);group=theme+'-distinct-success';capture(d,group,'01_selected_mark');remove(o,group=group);wait_for(o.store.entered.is_set);QTest.qWait(1100);p=d._window_job_progress
    assert p.activity.active and 'Elapsed 1' in p.bar.toolTip() and p.bar.value()==0 and 'Total not yet known' in p.bar.format()
    assert not p.stop.isVisible() and p._external_cancel is d.close_button
    assert 'does not undo' in d.close_button.toolTip();capture(d,group,'03_delayed_accepted_operation')
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert d.isVisible() and not o.finished and not d._task._cancelled
    o.store.release.set();settle(o);assert o.changed==['generated-1'] and 'No image or Image Knowledge changed' in d.outcome.text();assert not p.timer.isActive() and not p.activity.active;capture(d,group,'04_known_result')
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_failure_retained_then_deliberate_retry(owner,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);group=theme+'-distinct-retry';o.store.mode='failure';remove(o);wait_for(o.store.entered.is_set);o.store.release.set();settle(o)
    assert 'not confirmed' in d.outcome.text() and not o.changed and o.store.attempts==['generated-1'];capture(d,group,'01_failure_retained')
    o.store.mode='success';remove(o);settle(o);assert o.changed==['generated-1'] and o.store.attempts==['generated-1','generated-1'];capture(d,group,'02_explicit_retry_result')


def test_read_only_selection_during_removal_keeps_exact_bound_key(owner):
    o=owner;remove(o);wait_for(o.store.entered.is_set);o.d.table.setFocus();QTest.keyClick(o.d.table,Qt.Key_Down);assert o.d._selected().key=='generated-2';o.d._remove_selected();assert o.store.attempts==['generated-1'];o.store.release.set();settle(o);assert o.changed==['generated-1'] and [r.key for r in o.d.rows]==['generated-2']


def test_cancelled_delivery_is_uncertain_not_unchanged(owner):
    o=owner;remove(o);wait_for(o.store.entered.is_set);task=o.d._task;o.manager.cancel(task.job_id);assert task._observer and not task._cancelled;o.store.release.set();settle(o);assert o.d.isVisible() and not o.changed and not o.finished;assert 'not confirmed' in o.d.outcome.text() and 'does not prove' in o.d.outcome.text();assert o.d.table.rowCount()==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_cancelled_outcome_with_empty_current_history(owner,theme):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme,False);o.store.rows=o.store.rows[:1];o.d._refresh();remove(o);wait_for(o.store.entered.is_set);task=o.d._task;o.manager.cancel(task.job_id);o.store.release.set();settle(o)
    assert o.d.isVisible() and not o.changed and not o.finished and o.d.table.rowCount()==0
    assert 'not confirmed' in o.d.outcome.text() and 'does not prove' in o.d.outcome.text()
    assert not o.d.remove.isEnabled() and not o.d._window_job_progress.timer.isActive()
    capture(o.d,theme+'-distinct-cancelled','01_uncertain_result_empty_history')


def test_already_absent_result_has_no_changed_or_retry(owner):
    o=owner;o.store.mode='absent';remove(o);wait_for(o.store.entered.is_set);o.store.release.set();settle(o);assert 'already absent' in o.d.outcome.text() and not o.changed and len(o.store.attempts)==1


def test_success_synchronizes_remaining_selection_reason_and_remove(owner):
    o=owner;remove(o);wait_for(o.store.entered.is_set);o.store.release.set();settle(o)
    assert o.d._selected().key=='generated-2'
    assert o.d.reason.text()=='Reason: Generated independent comparison 2' and o.d.remove.isEnabled()
    assert o.changed==['generated-1'] and o.d.table.item(0,1).text()=='generated-first-2.png'


def test_confirmation_cancel_starts_no_operation(owner):
    o=owner;remove(o,accept=False);assert o.d._task is None and not o.store.attempts and not o.changed and not o.d.outcome.isVisible()


@pytest.mark.parametrize('route',['reject','done'])
def test_idle_completion_cancels_owned_preview_once(owner,route):
    o=owner;calls=[];o.d._preview_tasks=[NS(cancel=lambda:calls.append('preview'))]
    if route=='done':o.d.done(QDialog.Rejected)
    else:o.d.reject()
    assert calls==['preview'] and o.finished==[QDialog.Rejected]


def test_temporary_canonical_decision_removal_readback_and_reopen(qt_test_scope,monkeypatch,tmp_path):
    from test_duplicate_finder import _synthetic
    store=DuplicateDecisionStore(tmp_path/'generated-decisions.json');first=replace(_synthetic('generated-first',1),path=tmp_path/'generated-first.png');second=replace(_synthetic('generated-second',2),path=tmp_path/'generated-second.png');key=store.mark_distinct(first,second)
    o=make(qt_test_scope,monkeypatch,tmp_path,store)
    try:
        assert o.d.table.rowCount()==1;remove(o);settle(o);assert o.changed==[key] and not store.history();assert not DuplicateDecisionStore(store.path).history();assert store.backup.is_file();assert not first.path.exists() and not second.path.exists()
    finally:cleanup(o)
