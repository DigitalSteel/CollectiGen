"""Image history Compare to choice review handoff; memory work only."""
from threading import Event
from types import SimpleNamespace
import pytest
from test_learning_history_task_lifetime_ui import coordinated
from test_learning_focused_help_ui import wait_for
from test_learning_history_completion_ui import actor
from core.background_jobs import BackgroundJobManager


def test_compare_return_launches_original_choice_review(qt_test_scope, monkeypatch):
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        comparison = object()
        review = SimpleNamespace(rows=(), ready=True, message='Synthetic comparison reviewed')
        calls = []
        o.d.browser.review_choices = lambda value, choices, cancelled: (calls.append((value, choices)) or review)
        o.d._launch('compare', lambda cancelled: comparison)
        first = o.d._history_attempts[0]
        wait_for(lambda: first.settled)
        assert len(o.d._history_attempts) == 2, 'Compare return did not dispatch its choice review'
        second = o.d._history_attempts[1]
        wait_for(lambda: second.settled)
        assert calls == [(comparison, {})]
        assert first.receipt['value'] is comparison and second.receipt['value'] is review
        assert o.d._choice_reviewed and o.d._task is None


@pytest.mark.parametrize('terminal', ['complete', 'failed', 'cancelled'])
def test_old_compare_delivery_never_releases_held_review(qt_test_scope, monkeypatch, terminal):
    entered, release = Event(), Event()
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        comparison = object()
        review = SimpleNamespace(rows=(), ready=True, message='Synthetic comparison reviewed')
        def choices(value, choices, cancelled):
            assert value is comparison and choices == {}
            entered.set(); assert release.wait(3); return review
        o.d.browser.review_choices = choices
        try:
            o.d._launch('compare', lambda cancelled: comparison)
            first = o.d._history_attempts[0]
            wait_for(lambda: first.settled)
            assert len(o.d._history_attempts) == 2
            second = o.d._history_attempts[1]
            assert entered.wait(3) and o.d._task is second.task
            first._terminal(terminal, 'synthetic late signal'); first.poll()
            o.d.accept()
            assert not o.results and o.d._task is second.task
        finally:
            release.set()
        wait_for(lambda: second.settled)
        assert o.d._choice_reviewed and o.d._task is None


@pytest.mark.parametrize('phase', ['before', 'after'])
def test_choice_review_admission_failure_keeps_original_facts(qt_test_scope, monkeypatch, phase):
    entered, release = Event(), Event()
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        original = manager.submit_observed
        count = []
        comparison = object()
        review = SimpleNamespace(rows=(), ready=True, message='Synthetic comparison reviewed')
        def submit(*args, **kw):
            count.append(True)
            if len(count) == 1: return original(*args, **kw)
            if phase == 'after': original(*args, **kw)
            raise RuntimeError('Synthetic follow-on admission error')
        monkeypatch.setattr(manager, 'submit_observed', submit)
        def choices(value, choices, cancelled):
            entered.set(); assert release.wait(3); return review
        o.d.browser.review_choices = choices
        try:
            o.d._launch('compare', lambda cancelled: comparison)
            first = o.d._history_attempts[0]
            wait_for(lambda: first.settled)
            assert len(o.d._history_attempts) == 2
            second = o.d._history_attempts[1]
            assert first.receipt['value'] is comparison and 'admission_error' in second.receipt
            if phase == 'after':
                assert entered.wait(3)
                o.d.accept(); assert not o.results and o.d._task is second.task
            else: assert not entered.is_set()
        finally:
            release.set()
        wait_for(lambda: second.settled)
        assert o.d._comparison is comparison and o.d._task is None
        assert o.d._choice_reviewed == (phase == 'after')
        assert len(count) == 2


@pytest.mark.parametrize('case', ['live-predecessor', 'foreign-predecessor', 'wrong-action'])
def test_follow_on_exception_cannot_bypass_active_task_guard(qt_test_scope, monkeypatch, case):
    entered, release = Event(), Event()
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        comparison = object()
        o.d.browser.review_choices = lambda value, choices, cancelled: SimpleNamespace(rows=(), ready=True, message='Synthetic review')
        def work(cancelled):
            entered.set(); assert release.wait(3); return comparison
        try:
            o.d._launch('compare', work)
            first = o.d._history_attempts[0]
            assert entered.wait(3)
            predecessor = object() if case == 'foreign-predecessor' else first.task
            action = 'restore' if case == 'wrong-action' else 'review choices'
            o.d._launch(action, lambda cancelled: pytest.fail('Active work bypassed'), _predecessor=predecessor)
            assert len(o.d._history_attempts) == 1 and o.d._task is first.task
        finally:
            release.set()
        wait_for(lambda: len(o.d._history_attempts) == 2 and o.d._history_attempts[1].settled)


@pytest.mark.parametrize('change', ['browser', 'choices'])
def test_changed_review_context_keeps_both_original_returns(qt_test_scope, monkeypatch, change):
    entered, release = Event(), Event()
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        comparison = object()
        review = SimpleNamespace(rows=(), ready=True, message='Synthetic comparison reviewed')
        original = o.d.browser
        def choices(value, choices, cancelled):
            assert value is comparison and choices == {}
            entered.set(); assert release.wait(3); return review
        original.review_choices = choices
        try:
            o.d._launch('compare', lambda cancelled: comparison)
            first = o.d._history_attempts[0]
            wait_for(lambda: first.settled)
            second = o.d._history_attempts[1]
            assert entered.wait(3)
            if change == 'browser': o.d.browser = object()
            else: o.d._choices['memory-image'] = {'tags': 'current'}
        finally:
            release.set()
        wait_for(lambda: second.settled)
        assert first.receipt['value'] is comparison and second.receipt['value'] is review
        assert o.d._history_attention and o.d._task is second.task
        assert not o.d._choice_reviewed


def test_compare_button_runs_both_original_memory_provider_routes(qt_test_scope, monkeypatch):
    from pathlib import Path
    from core.history_browser import BrowserSelection
    with coordinated(qt_test_scope, monkeypatch) as (o, manager):
        comparison = object(); calls = []
        review = SimpleNamespace(rows=(), ready=True, message='Synthetic comparison reviewed')
        o.d._selected = {'memory-image': BrowserSelection(Path('memory-image'), version_id='memory-version')}
        o.d.browser.preview = lambda selections, cancelled: (calls.append(('compare', selections)) or comparison)
        o.d.browser.review_choices = lambda value, choices, cancelled: (calls.append(('review', value, choices)) or review)
        o.d.update_actions()
        assert o.d.compare_button.isEnabled()
        o.d.compare_button.click()
        wait_for(lambda: len(o.d._history_attempts) == 2 and o.d._history_attempts[1].settled)
        assert [c[0] for c in calls] == ['compare', 'review']
        assert calls[1][1] is comparison and o.d._choice_reviewed


def test_embedded_parent_keeps_exact_follow_on_review_owned(qt_test_scope, monkeypatch):
    entered, release = Event(), Event()
    with actor(qt_test_scope, monkeypatch, 'embedded') as o:
        manager = BackgroundJobManager(); panel = o.d.active_panel; panel.jobs = manager
        comparison = object()
        def choices(value, choices, cancelled):
            entered.set(); assert release.wait(3)
            return SimpleNamespace(rows=(), ready=True, message='Synthetic embedded comparison reviewed')
        panel.browser.review_choices = choices
        try:
            panel._launch('compare', lambda cancelled: comparison)
            wait_for(lambda: len(panel._history_attempts) == 2)
            second = panel._history_attempts[1]
            assert entered.wait(3) and o.d._task is second.task
            o.d.accept(); assert not o.results and o.d.isVisible()
            release.set()
            wait_for(lambda: second.settled)
            assert panel._choice_reviewed and o.d._task is None
            o.d.accept(); assert len(o.results) == 1
        finally:
            release.set()
            assert manager.shutdown(wait=True, timeout=3)
            for attempt in panel._history_attempts:
                wait_for(attempt.scope.physically_drained)
                attempt.timer.stop()
            panel._task = None; panel._history_attention = False
