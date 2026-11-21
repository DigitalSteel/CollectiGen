"""Original typed panels, memory providers and work only; no history IO."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event, get_ident
from types import SimpleNamespace
import os
import pytest
from shiboken6 import isValid
from core.background_jobs import BackgroundJobManager
from qt_app.history_domain_panel import OrganizationHistoryPanel
from qt_app.collection_history_panel import CollectionHistoryPanel
from qt_app.history_workspace_dialog import HistoryWorkspaceDialog
from test_learning_focused_help_ui import wait_for, capture
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_history_completion_ui import result


class MemoryBrowser:
    domain_key = 'organization'
    group_id = 'synthetic-collection'
    scope_text = 'Synthetic selected operations only'
    observation_only = False
    def __init__(self):
        self.calls = []
    def invalidate(self):
        self.calls.append('invalidate')
    def __getattr__(self, name):
        if name in {'paths', 'entity_ids', 'operation_targets'}:
            return ()
        if name in {'service', 'configuration', 'canonical', 'dataset', 'scope_current'}:
            return None
        pytest.fail('Unexpected provider call: ' + name)


@contextmanager
def typed(scope, monkeypatch, kind):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve() == Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    manager = BackgroundJobManager()
    activations = []
    # Suppress only the original entry's automatic browse; never call a real
    # provider. All original widgets, consumers and workspace guards remain.
    monkeypatch.setattr(OrganizationHistoryPanel, 'activate', lambda self: activations.append(self))
    monkeypatch.setattr(CollectionHistoryPanel, 'activate', lambda self: activations.append(self))
    browser = MemoryBrowser()
    cls = CollectionHistoryPanel if kind == 'collection' else OrganizationHistoryPanel
    d = HistoryWorkspaceDialog(manager, domains=((kind, 'Synthetic ' + kind,
        lambda jobs, parent: cls(browser, jobs, parent)),
        ('other', 'Other synthetic domain', lambda jobs, parent: OrganizationHistoryPanel(MemoryBrowser(), jobs, parent))))
    panel = d.active_panel
    results = []
    d.finished.connect(results.append)
    scope.show(d, size=(1540, 930))
    assert activations == [panel]
    try:
        yield SimpleNamespace(d=d, p=panel, manager=manager, browser=browser, results=results)
    finally:
        assert manager.shutdown(wait=True, timeout=3)
        for p in d._panels.values():
            for a in p._history_attempts:
                wait_for(a.scope.physically_drained)
                a.timer.stop()
            p._task = None
            p._history_consuming = None
            p._history_attention = False
        if isValid(d):
            d.reject()
            scope.settle(2)


def start(o, operation, consume, action='restore', writes=False):
    index = len(o.p._history_attempts)
    o.p.launch(action, operation, consume, writes=writes)
    return o.p._history_attempts[index]


@pytest.mark.parametrize('kind', ['organization', 'collection'])
def test_terminal_waits_for_original_memory_thread_and_consumes_once(qt_test_scope, monkeypatch, kind):
    terminal, release = Event(), Event()
    raw, seen = object(), []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        original = o.manager._notify_listeners
        def notify(job, listeners):
            original(job, listeners)
            terminal.set()
            assert release.wait(3)
        monkeypatch.setattr(o.manager, '_notify_listeners', notify)
        try:
            a = start(o, lambda cancelled: raw, lambda value: seen.append((value, get_ident())))
            assert terminal.wait(3)
            qt_test_scope.settle()
            assert a.receipt['value'] is raw and not a.scope.physically_drained()
            assert o.d._task is a.task and not seen
            o.d.accept()
            o.d.domain.setCurrentIndex(1)
            assert o.d._active == kind and not o.results
        finally:
            release.set()
        wait_for(lambda: a.settled)
        assert seen == [(raw, get_ident())] and o.d._task is None
        a._terminal('complete'); a.poll()
        assert len(seen) == 1


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('action,writes,consumed', [('restore', False, True), ('observe', True, True), ('compare', False, False)])
def test_cancel_preserves_returned_write_facts(qt_test_scope, monkeypatch, kind, action, writes, consumed):
    entered, release = Event(), Event()
    raw, seen = object(), []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def work(cancelled):
            entered.set()
            assert release.wait(3)
            assert cancelled()
            return raw
        try:
            a = start(o, work, seen.append, action, writes)
            assert entered.wait(3)
            o.p.cancel_work()
        finally:
            release.set()
        wait_for(lambda: a.settled)
        assert a.receipt['value'] is raw and bool(seen) == consumed
        assert o.d._task is None


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('change', ['browser', 'jobs', 'serial', 'provider-scope', 'comparison', 'selection', 'confirmation'])
def test_changed_context_holds_raw_result_without_replay(qt_test_scope, monkeypatch, kind, change):
    entered, release = Event(), Event()
    raw, seen = object(), []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def work(cancelled):
            entered.set(); assert release.wait(3); return raw
        try:
            a = start(o, work, seen.append)
            assert entered.wait(3)
            if change == 'browser': o.p.browser = MemoryBrowser()
            elif change == 'jobs': o.p.jobs = object()
            elif change == 'serial': o.p._serial += 1
            elif change == 'provider-scope': o.browser.group_id = 'different-memory-scope'
            elif change == 'comparison': o.p._comparison = object()
            elif change == 'selection':
                if kind == 'collection': o.p._member_keys.add('different-member')
                else: o.p._selected['different-member'] = object()
            else:
                # Corruption probe deliberately bypasses the G75D user guard;
                # ordinary control changes while work runs are now refused.
                from PySide6.QtCore import QSignalBlocker
                check = o.p.confirm_observation if kind == 'collection' else o.p.confirm
                with QSignalBlocker(check):check.setChecked(True)
        finally:
            release.set()
        wait_for(lambda: a.settled)
        assert a.receipt['value'] is raw and not seen and o.p._history_attention
        assert o.d._task is a.task
        o.d.accept(); assert not o.results
        count = len(o.p._history_attempts)
        o.p.launch('retry', lambda cancelled: pytest.fail('No replay'), seen.append)
        assert len(o.p._history_attempts) == count


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('failure', ['consumer', 'entered-write', 'read'])
def test_failures_retain_custody_or_release_known_read(qt_test_scope, monkeypatch, kind, failure):
    with typed(qt_test_scope, monkeypatch, kind) as o:
        raw = object()
        def work(cancelled):
            if failure != 'consumer': raise RuntimeError('Synthetic operation error')
            return raw
        def consume(value):
            assert value is raw
            raise RuntimeError('Synthetic display error')
        a = start(o, work, consume, 'compare' if failure == 'read' else 'restore')
        wait_for(lambda: a.settled)
        if failure == 'read':
            assert o.d._task is None and not o.p._history_attention
        else:
            assert o.d._task is a.task and o.p._history_attention
            assert a.receipt['value'] is raw if failure == 'consumer' else a.receipt['error'] is not None


@pytest.mark.parametrize('kind', ['organization', 'collection'])
def test_consumer_blocks_parent_result_but_preserves_follow_on_task(qt_test_scope, monkeypatch, kind):
    entered, release = Event(), Event()
    seen = []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def child(cancelled):
            entered.set(); assert release.wait(3); return 'child'
        def consume(value):
            assert o.p._task is None and o.d._task is o.p._history_consuming.task
            assert not o.p.reload_button.isEnabled()
            o.d.accept(); assert not o.results
            o.d.domain.setCurrentIndex(1); assert o.d._active == kind
            o.p.launch('member follow-on', child, seen.append)
            assert o.d._task is o.p._history_attempts[-1].task
        try:
            first = start(o, lambda cancelled: 'parent', consume, 'browse')
            wait_for(lambda: first.settled)
            assert entered.wait(3), first.receipt
            second = o.p._history_attempts[-1]
            assert second is not first and o.d._task is second.task
        finally:
            release.set()
        wait_for(lambda: second.settled)
        assert seen == ['child'] and o.d._task is None


def test_collection_real_loaded_signal_starts_original_member_consumer(qt_test_scope, monkeypatch):
    with typed(qt_test_scope, monkeypatch, 'collection') as o:
        version = SimpleNamespace(version_id='memory-version', timestamp='', producer='', reason='', coverage=())
        # The real version selection path is the continuation boundary; provide
        # its rows in memory rather than invoking any history store.
        calls = []
        o.browser.member_page = lambda v, offset: (calls.append((v, offset)) or SimpleNamespace(rows=(), next_offset=None, total=0))
        def loaded(value):
            item = _version_item(version)
            o.p.versions.addTopLevelItem(item)
            o.p.versions.setCurrentItem(item)
        a = start(o, lambda cancelled: 'memory page', loaded, 'browse')
        wait_for(lambda: len(o.p._history_attempts) == 2 and o.p._history_attempts[-1].settled)
        assert calls == [(version, 0)] and not o.p._history_attention, a.receipt


def _version_item(version):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem
    item = QTreeWidgetItem(['Synthetic version'])
    item.setData(0, Qt.UserRole, version)
    return item


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('route', ['accept', 'reject', 'close', 'escape', 'done-accept', 'done-reject', 'done-other'])
def test_every_parent_result_keeps_consumer_custody(qt_test_scope, monkeypatch, kind, route):
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def consume(value):
            assert o.p._task is None and o.d._task is not None
            result(o.d, route)
            assert not o.results and o.d.isVisible()
        a = start(o, lambda cancelled: object(), consume)
        wait_for(lambda: a.settled)
        assert 'presentation_error' not in a.receipt


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('phase', ['before', 'after'])
def test_ambiguous_submission_retains_exact_attempt(qt_test_scope, monkeypatch, kind, phase):
    entered, release = Event(), Event()
    seen = []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        original = o.manager.submit_observed
        def submit(*args, **kw):
            if phase == 'after': original(*args, **kw)
            raise RuntimeError('Synthetic ambiguous submission')
        monkeypatch.setattr(o.manager, 'submit_observed', submit)
        def work(cancelled):
            entered.set(); assert release.wait(3); return 'original'
        try:
            a = start(o, work, seen.append)
            assert 'admission_error' in a.receipt
            if phase == 'after':
                assert entered.wait(3)
                o.d.accept(); assert not o.results and o.d._task is a.task
            else:
                assert not entered.is_set() and a.settled and o.d._task is None
        finally:
            release.set()
        wait_for(lambda: a.settled)
        assert seen == (['original'] if phase == 'after' else [])
        a.start(); assert len(o.p._history_attempts) == 1


@pytest.mark.parametrize('kind', ['organization', 'collection'])
def test_delayed_page_uses_original_provider_and_cursor(qt_test_scope, monkeypatch, kind):
    with typed(qt_test_scope, monkeypatch, kind) as o:
        captured, seen = [], []
        cursor = 'exact-memory-cursor'
        o.p._cursor = cursor
        o.browser.page = lambda value, cancelled: seen.append(value)
        monkeypatch.setattr(o.p, 'launch', lambda action, operation, consume: captured.append(operation))
        o.p.load()
        o.p.browser = MemoryBrowser(); o.p._cursor = 'replacement-memory-cursor'
        assert len(captured) == 1
        captured[0](lambda: False)
        assert seen == [cursor]


@pytest.mark.parametrize('kind', ['organization', 'collection'])
def test_consumer_error_never_clears_follow_on_ownership(qt_test_scope, monkeypatch, kind):
    entered, release = Event(), Event()
    seen = []
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def child(cancelled):
            entered.set(); assert release.wait(3); return 'child'
        def consume(value):
            o.p.launch('follow-on', child, seen.append)
            raise RuntimeError('Synthetic consumer failure after handoff')
        try:
            first = start(o, lambda cancelled: 'parent', consume, 'browse')
            wait_for(lambda: first.settled)
            assert entered.wait(3)
            second = o.p._history_attempts[-1]
            assert o.d._task is second.task and o.p._history_attention
        finally:
            release.set()
        wait_for(lambda: second.settled)
        assert not seen and second.receipt['value'] == 'child'
        assert o.d._task is second.task and o.p._history_attention


@pytest.mark.parametrize('kind', ['organization', 'collection'])
@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_typed_retained_result_states(qt_test_scope, monkeypatch, kind, theme, guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app, theme)
    with typed(qt_test_scope, monkeypatch, kind) as o:
        def broken(value): raise RuntimeError('Synthetic display failure')
        a = start(o, lambda cancelled: object(), broken)
        wait_for(lambda: a.settled)
        qt_test_scope.settle()
        assert o.p._history_attention and not o.p.cancel.isEnabled()
        capture(o.d, 'typed-history-' + kind, theme + '-retained-result')
