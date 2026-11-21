"""Preparation assessment custody with controlled tasks; no image or AI reads."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from core.preparation_policy_impact import PreparationImpactItem, PreparationPolicyImpact
from core.preparation_workflow import PreparationOptions
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(int, int, str)


@pytest.fixture
def impact(qt_test_scope, monkeypatch):
    from qt_app import preparation_impact_dialog as m
    tasks, cancelled, calls, finished, notifications, scheduled = [], [], [], [], [], []
    class Task:
        on_start = None
        def __init__(self, jobs, title, operation, **kwargs):
            self.jobs = jobs; self.operation = operation; self.signals = Signals()
            self.job_id = 'synthetic-impact-' + str(len(tasks)); tasks.append(self)
        def start(self):
            if Task.on_start: Task.on_start(self)
        def cancel(self):
            pytest.fail('Observer-detaching task.cancel must not be used')
    def forbidden(*args, **kwargs):
        pytest.fail('No original preparation/image/AI service may run')
    monkeypatch.setattr(m.PreparationPolicyImpactService, 'preview', forbidden)
    monkeypatch.setattr(m, 'CoordinatedCallTask', Task)
    monkeypatch.setattr(m.QTimer, 'singleShot', lambda delay, callback: scheduled.append(callback))
    images = (Path('synthetic-one.png'), Path('synthetic-two.png'))
    report = PreparationPolicyImpact(images, ('Read current evidence; do not run AI.',), tuple(
        PreparationImpactItem(p, 'review', 'Review retained current Description evidence.') for p in images))
    state = {'current': True}
    def current():
        if state.get('error'): raise OSError('Synthetic unavailable scope')
        if state.get('on_current'): state['on_current']()
        return state['current']
    def preview(*args, **kwargs): calls.append((args, kwargs)); return report
    service = NS(preview=preview); jobs = NS(cancel=cancelled.append)
    owner = NS(_notify_background_work_finished=lambda: notifications.append(True))
    context = m.PreparationImpactContext(images, jobs, service, current, owner)
    d = m.PreparationImpactDialog(context, PreparationOptions())
    d.finished.connect(finished.append); qt_test_scope.show(d, size=(1000, 720))
    o = NS(d=d, tasks=tasks, Task=Task, cancelled=cancelled, calls=calls, finished=finished,
           notifications=notifications, scheduled=scheduled, service=service, jobs=jobs,
           owner=owner, context=context, report=report, state=state, readers=[], scope=qt_test_scope)
    yield o
    for reader in o.readers: reader.refuse = False; reader.close()
    QDialog.done(d, QDialog.Rejected)


def start(o):
    o.d._start(); return o.tasks[-1]


def work(task):
    try: return task.operation(NS(update=lambda *args: None, checkpoint=lambda: True))
    except Exception: return None


def terminal(task, kind='complete', payload=None):
    if kind == 'complete': task.signals.complete.emit(payload)
    elif kind == 'failed': task.signals.failed.emit('Synthetic late error')
    else: task.signals.cancelled.emit()


def read(o, marker='collectigenLearningLibraryOwner'):
    reader = Reading(o.d, marker); o.readers.append(reader); return reader


def finish(o, route):
    if route == 'close': o.d.close()
    elif route == 'escape': QTest.keyClick(o.d, Qt.Key_Escape)
    elif route == 'other': o.d.done(77)
    else: getattr(o.d, route)()


@pytest.mark.parametrize('kind', ['complete', 'failed', 'cancelled'])
@pytest.mark.parametrize('route', ['reject', 'accept', 'other', 'close', 'escape', 'none'])
def test_actual_return_retained_across_terminal_and_every_close(impact, kind, route):
    o = impact; t = start(o); assert work(t) is o.report
    if route != 'none':
        finish(o, route); finish(o, route)
        assert o.d._task is t and o.cancelled == [t.job_id] and not o.finished
    terminal(t, kind, NS(forged=True))
    row = o.d._impact_returns[-1]
    assert row['returned']['value'] is o.report and row['checked_report'] is o.report
    assert o.d._task is None
    assert len(o.finished) == (route != 'none')
    assert (o.d.report is o.report) == (route == 'none' and kind == 'complete')
    for duplicate in ['complete', 'failed', 'cancelled']: terminal(t, duplicate, o.report)
    assert len(o.d._impact_returns) == 1 and len(o.calls) == 1


@pytest.mark.parametrize('marker', ['collectigenLearningLibraryOwner', 'collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route', ['reject', 'accept', 'other', 'close', 'escape'])
def test_refused_reading_precedes_cancel_and_return_without_replay(impact, marker, route):
    o = impact; t = start(o); reader = read(o, marker)
    finish(o, route)
    assert not o.cancelled and not o.finished and o.d._task is t
    reader.refuse = False; reader.close()
    assert not o.cancelled and not o.finished
    finish(o, route); assert o.cancelled == [t.job_id]
    terminal(t, 'cancelled'); assert len(o.finished) == 1


def test_reading_abandons_initial_check_until_explicit_action(impact):
    o = impact; reader = read(o); o.d._start()
    assert not o.tasks and o.d.check_button.isVisible()
    reader.refuse = False; reader.close(); assert not o.tasks
    QTest.mouseClick(o.d.check_button, Qt.LeftButton)
    assert len(o.tasks) == 1


@pytest.mark.parametrize('kind', ['complete', 'failed', 'cancelled'])
def test_new_reader_after_close_abandons_pending_result(impact, kind):
    o = impact; t = start(o); work(t); o.d.reject(); reader = read(o)
    terminal(t, kind)
    assert not o.finished and o.d._impact_pending_result is None and o.d._task is None
    reader.refuse = False; reader.close(); assert not o.finished
    o.d.reject(); assert o.finished == [QDialog.Rejected]


@pytest.mark.parametrize('replacement', ['context', 'options', 'is_current'])
def test_source_replacement_cannot_redirect_work_or_cancel_or_adopt(impact, replacement):
    o = impact; t = start(o)
    if replacement == 'context':
        setattr(o.d, replacement, replace(o.context, service=NS(preview=lambda *a, **k: pytest.fail('Foreign read')),
                                        jobs=NS(cancel=lambda *a: pytest.fail('Foreign cancel')), owner=NS()))
    elif replacement == 'options': o.d.options = PreparationOptions(force_all_ai=True)
    else: o.d.is_current = lambda: True
    o.d.reject(); work(t); terminal(t)
    assert len(o.calls) == 1 and o.cancelled == [t.job_id]
    assert o.d._impact_returns[-1]['checked_report'] is o.report and not o.d.report
    assert o.owner._preparation_impact_dialog is None


def test_forged_signal_cannot_invent_report(impact):
    o = impact; t = start(o); terminal(t, payload=o.report)
    assert not o.d.report and not o.calls and 'checked_report' not in o.d._impact_returns[-1]
    assert 'No captured' in o.d.status.text()


@pytest.mark.parametrize('bad', ['foreign', 'partial', 'duplicate', 'status', 'cancelled-partial', 'wrong-type'])
def test_malformed_or_partial_reports_never_present_completed_counts(impact, bad):
    o = impact; report = o.report
    if bad == 'foreign': report = replace(report, images=(Path('foreign.png'),))
    elif bad == 'partial': report = replace(report, items=report.items[:1])
    elif bad == 'duplicate': report = replace(report, items=(report.items[0], report.items[0]))
    elif bad == 'status': report = replace(report, items=(replace(report.items[0], status='invented'), report.items[1]))
    elif bad == 'cancelled-partial': report = replace(report, cancelled=True)
    else: report = NS(images=report.images, items=report.items, steps=report.steps, cancelled=False)
    o.service.preview = lambda *args, **kwargs: report
    t = start(o); work(t); terminal(t)
    row = o.d._impact_returns[-1]
    assert row['returned']['value'] is report and not o.d.report and 'checked_report' not in row


def test_uncertain_start_keeps_original_task_and_cancels_once(impact):
    o = impact
    def fail(task): raise RuntimeError('Synthetic unconfirmed admission')
    o.Task.on_start = fail; t = start(o)
    assert o.d._task is t and not o.d._impact_returns
    assert 'unconfirmed' in o.d.status.text()
    o.d._start(); assert len(o.tasks) == 1
    o.d.reject(); o.d.reject(); assert o.cancelled == [t.job_id]
    work(t); terminal(t); assert o.finished == [QDialog.Rejected]


def test_cancel_failure_does_not_release_or_retry_original_work(impact):
    o = impact; attempts = []
    def fail(job_id): attempts.append(job_id); raise OSError('Synthetic stop failure')
    o.jobs.cancel = fail; t = start(o)
    o.d.reject(); o.d.reject()
    assert attempts == [t.job_id] and o.d._task is t and not o.finished
    terminal(t, 'cancelled'); assert o.finished == [QDialog.Rejected]


def test_synchronous_cancel_terminal_delivers_once_after_intent_unwinds(impact):
    o = impact
    o.jobs.cancel = lambda job_id: terminal(o.tasks[-1], 'cancelled')
    start(o); o.d.accept(); assert o.finished == [QDialog.Accepted]


def test_actual_error_survives_late_signal_and_display_failure(impact, monkeypatch):
    o = impact
    def fail(*a, **k): raise OSError('Synthetic original read error')
    o.service.preview = fail; t = start(o); work(t)
    monkeypatch.setattr(o.d, '_render', lambda: (_ for _ in ()).throw(RuntimeError('Synthetic display failure')))
    terminal(t)
    row = o.d._impact_returns[-1]
    assert row['returned']['error'] == 'Synthetic original read error'
    assert row['display_error'] == 'Synthetic display failure' and o.d._task is None
    o.d.reject(); assert o.finished == [QDialog.Rejected]


def test_source_mutation_during_reading_abandons_start_and_close(impact):
    o = impact; reader = read(o); reader.refuse = False
    original = reader.closeEvent
    def mutate(event): o.d.options = PreparationOptions(force_all_ai=True); original(event)
    reader.closeEvent = mutate
    o.d._start(); assert not o.tasks
    reader.show(); o.d.reject(); assert not o.finished
    o.d.reject(); assert o.finished == [QDialog.Rejected]


def test_new_reader_opened_then_closed_still_abandons_pending_return(impact):
    o = impact; t = start(o); o.d.reject(); r = read(o)
    r.refuse = False; r.close(); terminal(t, 'cancelled')
    assert not o.finished and o.d._impact_pending_result is None
    o.d.reject(); assert o.finished == [QDialog.Rejected]


def test_reentrant_reader_close_cannot_start_cancel_or_return(impact):
    o = impact; t = start(o); r = read(o); r.refuse = False
    original = r.closeEvent
    def reenter(event):
        o.d._start(); o.d.reject(); o.d.accept(); original(event)
    r.closeEvent = reenter
    o.d.reject()
    assert len(o.tasks) == 1 and o.cancelled == [t.job_id] and not o.finished
    terminal(t, 'cancelled'); assert o.finished == [QDialog.Rejected]


def test_predicate_exception_and_mutation_never_dispatch(impact):
    o = impact
    o.state['error'] = True; o.d._start(); assert not o.tasks
    o.state['error'] = False
    o.state['current'] = False; o.d._start(); assert not o.tasks
    o.state['current'] = True
    o.state['on_current'] = lambda: setattr(o.d, 'options', PreparationOptions(force_all_ai=True))
    o.d._start(); assert not o.tasks


@pytest.mark.parametrize('control', ['filter', 'steps', 'next'])
def test_view_controls_settle_reading_and_consume_old_gesture(impact, control):
    o = impact; t = start(o); work(t); terminal(t); r = read(o)
    if control == 'filter':
        old = o.d.outcome_filter.currentIndex(); o.d.outcome_filter.setCurrentIndex(1)
        assert o.d.outcome_filter.currentIndex() == old
    elif control == 'steps':
        o.d.steps_toggle.click(); assert not o.d.steps_toggle.isChecked()
    else:
        o.d._move(1); assert o.d.page == 0
    assert r.isVisible() and not o.finished and len(o.calls) == 1


def test_cancel_before_job_identity_keeps_observer_until_later_identity(impact):
    o = impact; t = start(o); t.job_id = ''; o.d.reject()
    assert not o.cancelled and o.d._task is t
    t.job_id = 'original-admitted-job'; o.d.reject(); o.d.reject()
    assert o.cancelled == [t.job_id]
    terminal(t, 'cancelled'); assert o.finished == [QDialog.Rejected]


def test_successful_raw_assessment_survives_broken_projection(impact, monkeypatch):
    o = impact; t = start(o); work(t)
    monkeypatch.setattr(o.d, '_ready', lambda value: (_ for _ in ()).throw(RuntimeError('Synthetic projection failure')))
    terminal(t)
    row = o.d._impact_returns[-1]
    assert row['checked_report'] is o.report and row['returned']['value'] is o.report
    assert row['presentation_error'] == 'Synthetic projection failure' and not o.d.report
    assert o.d.check_button.isVisible()


def test_close_display_failure_cannot_drop_actual_result_or_block_return(impact, monkeypatch):
    o = impact; t = start(o); work(t); terminal(t)
    monkeypatch.setattr(o.d.rows, 'clear', lambda: (_ for _ in ()).throw(RuntimeError('Synthetic Close display failure')))
    o.d.reject()
    assert o.finished == [QDialog.Rejected] and o.owner._preparation_impact_dialog is None
    row = o.d._impact_returns[-1]
    assert row['checked_report'] is o.report and row['close_display_error'] == 'Synthetic Close display failure'


@pytest.mark.parametrize('drift', ['predicate', 'context'])
def test_drift_after_presentation_cannot_relabel_old_counts_as_new_scope(impact, drift):
    o = impact; t = start(o); work(t); terminal(t)
    if drift == 'predicate': o.state['current'] = False
    else: o.d.context = replace(o.context, images=(Path('foreign-scope.png'),))
    o.d._move(1)
    assert o.d.report is None and o.d.rows.topLevelItemCount() == 0
    assert 'retained' in o.d.status.text() and not o.d.check_button.isVisible()
    assert o.d._impact_returns[-1]['checked_report'] is o.report and len(o.calls) == 1


@pytest.mark.parametrize('branch', ['cancelled-report', 'drift-at-projection'])
def test_checked_return_is_not_acknowledged_as_presented_when_projection_declines(impact, monkeypatch, branch):
    o = impact
    if branch == 'cancelled-report':
        o.service.preview = lambda *a, **k: replace(o.report, items=(), cancelled=True)
    else:
        original = o.d._ready
        def ready(report): o.state['current'] = False; original(report)
        monkeypatch.setattr(o.d, '_ready', ready)
    t = start(o); work(t); terminal(t)
    row = o.d._impact_returns[-1]
    assert 'checked_report' in row and row['presented'] is False and o.d.report is None


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_controlled_wait_result_and_retained_error_frames(impact, guided_source_font, theme):
    from qt_app.theme import apply_theme
    o = impact; apply_theme(o.scope.app, theme)
    t = start(o); o.scope.settle(); capture(o.d, 'preparation-impact', theme + '_01_checking')
    assert 'does not prepare' in o.d.status.text()
    work(t); terminal(t); o.scope.settle(); capture(o.d, 'preparation-impact', theme + '_02_assessed')
    assert o.d.rows.topLevelItemCount() == 2 and 'Needs review: 2' in o.d.status.text()
    o.d._start(); t = o.tasks[-1]; o.d.reject(); o.scope.settle()
    capture(o.d, 'preparation-impact', theme + '_03_stopping')
    reader = read(o); terminal(t, 'failed'); reader.refuse = False; reader.close(); o.scope.settle()
    capture(o.d, 'preparation-impact', theme + '_04_settled_return')
    assert not o.finished and 'Back to Options again' in o.d.status.text()
