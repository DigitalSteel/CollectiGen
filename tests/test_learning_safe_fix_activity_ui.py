"""Original maintenance activity;flat synthetic stores and stock Qt workers."""
from contextlib import contextmanager
from threading import Event
import pytest
from PySide6.QtCore import Qt,QRunnable
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton
from test_learning_safe_fix_connected_ui import connected,scan,drive_review,checkbox,assert_saved_subset,visible_status,manifests
from test_learning_focused_help_ui import wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font


def start(o,phase):
    if phase=='scan':QTest.mouseClick(o.w.scan_button,Qt.LeftButton)
    else:
        def choose(d):
            checkbox(d,'tag',o.shirt.id);QTest.mouseClick(d.apply_button,Qt.LeftButton)
        drive_review(o,choose)


def idle(o):
    wait_for(lambda:o.w._task is None)
    assert not o.w.activity.active and o.w.activity.isHidden() and o.w.activity_status.isHidden()
    assert not o.w._activity_timer.isActive() and not o.w.activity._timer.isActive()
    assert o.w._activity_task is None and o.w._activity_timer.parent() is o.w
    visible_status(o)


@contextmanager
def hold(o,monkeypatch,phase):
    from core.knowledge_curator import KnowledgeCurator
    if phase=='apply':scan(o)
    entered,release=Event(),Event();method='preview' if phase=='scan' else 'apply_reviewed'
    original=getattr(KnowledgeCurator,method)
    def held(self,*a,**kw):
        entered.set();assert release.wait(15),'Owned activity fixture timed out before release'
        return original(self,*a,**kw)
    monkeypatch.setattr(KnowledgeCurator,method,held)
    try:
        start(o,phase);wait_for(entered.is_set);yield o.w._task
    finally:
        release.set();wait_for(lambda:o.w._task is None)


@pytest.mark.parametrize('phase',['scan','apply'])
@pytest.mark.parametrize('theme',['light','dark'])
def test_original_running_activity_moves_elapsed_and_retires_at_terminal(connected,monkeypatch,phase,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;w=o.w;apply_theme(o.scope.app,theme)
    monkeypatch.setattr(w.activity,'_motion_enabled',lambda:True)
    with hold(o,monkeypatch,phase) as task:
        wait_for(lambda:w.activity.isVisible() and w.status.isVisible() and w.activity_status.isVisible())
        assert w._activity_task is task and task.state=='running' and w.activity.active
        assert w._activity_timer.isActive() and w.activity._timer.isActive()
        position=w.activity._phase;wait_for(lambda:w.activity._phase!=position)
        wait_for(lambda:w._activity_clock.elapsed()>=1100 and 'Elapsed 0s' not in w.activity_status.text())
        assert 'Total not yet known' in w.activity_status.text() and '%' not in w.activity_status.text()
        assert all(not b.isEnabled() for b in (w.scan_button,w.review_button,w.return_button))
        assert not any(b.isVisible() and b.text().startswith(('Cancel','Stop')) for b in w.findChildren(QPushButton))
        assert all(p.read_bytes()==b for p,b in o.before.items())
        capture(w,theme+'-maintenance-'+phase,'01_running_elapsed')
    idle(o)
    if phase=='apply':assert_saved_subset(o)
    else:assert w._report is not None and not manifests(o)
    capture(w,theme+'-maintenance-'+phase,'02_terminal')


@pytest.mark.parametrize('phase',['scan','apply'])
def test_reduced_motion_keeps_elapsed_and_original_task(connected,monkeypatch,phase,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;w=o.w;apply_theme(o.scope.app,'dark')
    # Exercise the stock style-hint branch without changing an OS preference.
    monkeypatch.setattr(w.activity,'_motion_enabled',lambda:False)
    with hold(o,monkeypatch,phase) as task:
        wait_for(lambda:w.activity_status.isVisible())
        assert w.activity.active and not w.activity._timer.isActive() and w._activity_task is task
        position=w.activity._phase
        wait_for(lambda:w._activity_clock.elapsed()>=1100 and 'Elapsed 0s' not in w.activity_status.text())
        assert w.activity._phase==position and w._activity_timer.isActive()
        assert 'Total not yet known' in w.activity_status.text()
        capture(w,'dark-maintenance-reduced-motion',phase)
    idle(o)


def test_original_queued_task_shows_waiting_capacity_without_replacement(connected,monkeypatch,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;w=o.w;apply_theme(o.scope.app,'light');entered,release=Event(),Event()
    class Blocker(QRunnable):
        def run(self):entered.set();assert release.wait(15)
    blocker=Blocker();o.pool.start(blocker);wait_for(entered.is_set)
    try:
        start(o,'scan');task=w._task
        wait_for(lambda:w.activity_status.isVisible())
        assert task is w._activity_task and task.state=='queued'
        assert 'Waiting for background capacity' in w.activity_status.text()
        wait_for(lambda:w._activity_clock.elapsed()>=1100 and 'Elapsed 0s' not in w.activity_status.text())
        assert all(p.read_bytes()==b for p,b in o.before.items())
        capture(w,'light-maintenance-queued','waiting_original_task')
    finally:
        release.set();wait_for(lambda:w._task is None)
    idle(o);assert w._report is not None and len(o.operations)==2


@pytest.mark.parametrize('phase',['scan','apply'])
def test_failure_retires_activity_and_only_visible_explicit_retry_restarts(connected,monkeypatch,phase,guided_source_font):
    from core.knowledge_curator import KnowledgeCurator
    from qt_app.theme import apply_theme
    o=connected;w=o.w;apply_theme(o.scope.app,'dark')
    if phase=='apply':scan(o)
    entered,release=Event(),Event();method='preview' if phase=='scan' else 'apply_reviewed'
    original=getattr(KnowledgeCurator,method);calls=[]
    def fail_once(self,*a,**kw):
        calls.append(True)
        if len(calls)==1:
            entered.set();assert release.wait(15);raise RuntimeError('Synthetic maintenance activity failure')
        return original(self,*a,**kw)
    monkeypatch.setattr(KnowledgeCurator,method,fail_once)
    try:
        start(o,phase);wait_for(entered.is_set);assert w.activity.active
    finally:
        release.set();wait_for(lambda:w._task is None)
    idle(o);assert o.failures and len(calls)==1 and w._report is None
    assert all(p.read_bytes()==b for p,b in o.before.items()) and not manifests(o)
    capture(w,'dark-maintenance-retry',phase+'_failed')
    o.scope.settle(3);assert len(calls)==1 and not w._activity_timer.isActive()
    # Preserve the observed error locally;the receipt spy is reset for the new
    # deliberate attempt,not interpreted as automatic failure recovery.
    errors=tuple(o.failures);o.failures.clear();assert 'Synthetic maintenance activity failure' in str(errors)
    scan(o)
    if phase=='apply':start(o,phase);assert_saved_subset(o)
    idle(o);assert len(calls)==2
    capture(w,'dark-maintenance-retry',phase+'_explicit_retry')


def test_stale_saved_source_retires_activity_without_saved(connected,guided_source_font):
    from qt_app.theme import apply_theme
    o=connected;w=o.w;apply_theme(o.scope.app,'light');scan(o)
    o.tags_path.write_bytes(o.tags_path.read_bytes()+b' \n');expected=o.tags_path.read_bytes()
    start(o,'apply');idle(o)
    assert 'no longer current' in w.status.text() and not o.changed and not manifests(o)
    assert o.tags_path.read_bytes()==expected
    capture(w,'light-maintenance-stale','retired_without_saved')


@pytest.mark.parametrize('phase',['scan','apply'])
def test_dispatch_exception_cannot_advertise_healthy_activity_or_retry(connected,phase):
    o=connected;w=o.w
    if phase=='apply':scan(o)
    dispatched=[]
    class Refuse:
        def start(self,task):dispatched.append(task);raise RuntimeError('Synthetic dispatch refused before entry')
    w.pool=Refuse()
    try:
        with pytest.raises(RuntimeError,match='before entry'):
            if phase=='scan':w.scan_system_knowledge()
            else:w._apply_safe_fixes({o.hat.id},{'hat'})
        assert len(dispatched)==1 and w._task is dispatched[0] and w._task.state=='queued'
        assert not w.activity.active and not w._activity_timer.isActive() and w._activity_task is None
        o.scope.settle(3);assert len(dispatched)==1 and not manifests(o)
    finally:
        # This test executor provably never called task.run. Release only this
        # known never-started fixture hold;product admission recovery unchanged.
        w._task=None;o.state.finish_long_operation('knowledge');w._set_busy(False)
        w.pool=o.pool


def test_synchronous_terminal_before_dispatch_return_leaves_no_phantom_activity(connected):
    o=connected;w=o.w
    class Immediate:
        def start(self,task):task.run()
    w.pool=Immediate()
    try:
        start(o,'scan');assert w._report is not None and w._task is None
        assert not w.activity.active and not w._activity_timer.isActive() and w._activity_task is None
        assert all(p.read_bytes()==b for p,b in o.before.items())
    finally:w.pool=o.pool
