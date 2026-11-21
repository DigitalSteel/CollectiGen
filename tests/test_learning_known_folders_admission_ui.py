"""Original known-folder UI task custody over memory protocol actors only."""
from contextlib import contextmanager
from types import MethodType, SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QPushButton, QMessageBox

from qt_app.model_workspace_dialog import KnownModelFoldersDialog, ModelWorkspaceDialog
from qt_app.workers import ProgressCallSignals
from test_learning_focused_help_ui import capture
from test_learning_models_return_ui import returning, select

STOCK = ['Background work is shutting down.',
         'Background work queue is at capacity; retry after active work finishes.']


@contextmanager
def review(scope, monkeypatch, mode='unknown_id', parent=None, theme='dark'):
    from qt_app import workers
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    state = SimpleNamespace(tasks=[], cancelled=[], detached=[], reads=0, parent_actions=[])
    jobs = SimpleNamespace(cancel=state.cancelled.append, get=lambda key: None)
    owner = parent or QDialog()
    owner.jobs = jobs; owner._settings_snapshot = {}; owner._snapshot_token = 'revision'
    owner.workspace = SimpleNamespace(protected_roots=())
    owner._swarm_folder_reader = None
    def forbidden_read():
        state.reads += 1
        pytest.fail('Actual connected source read is outside this memory test')
    owner._read_known_swarm_folders = forbidden_read
    if parent is None:
        owner.registry = SimpleNamespace(snapshot=lambda: ({'resources': {}}, 'revision'))
        owner._load = lambda: state.parent_actions.append('reload')
        owner._choose_destination = lambda: state.parent_actions.append('setup')
        owner._preview_known_folder = lambda path: state.parent_actions.append(('preview', path))
        scope.show(owner, size=(560, 300))
    class Task:
        def __init__(self, manager, name, function, **options):
            self.manager = manager; self.name = name; self.function = function
            self.job_id = ''; self._observer = ''; self._cancelled = False
            self.signals = ProgressCallSignals(); state.tasks.append(self)
        def start(self):
            if mode in STOCK: raise RuntimeError(mode)
            if mode != 'unknown_no_id':
                self.job_id = 'original-job'; self._observer = 'original-observer'
            if mode in {'sync_terminal', 'sync_terminal_then_raise'}:
                self._observer = ''; self.signals.failed.emit('Definite memory constructor failure')
                if mode == 'sync_terminal_then_raise': raise ValueError('Later startup exception')
                return
            if mode.startswith('unknown'): raise ValueError('Synthetic uncertain startup')
        def cancel(self):
            self._cancelled = True
            if self._observer: state.detached.append((self.job_id, self._observer))
            self._observer = ''
        def terminal(self, child):
            self._observer = ''
            self.signals.complete.emit(({}, child.review))
    monkeypatch.setattr(workers, 'CoordinatedCallTask', Task)
    child = KnownModelFoldersDialog(owner)
    owner._known_folders_dialog = child
    if parent is not None:
        owner._close_known_folder_review = MethodType(ModelWorkspaceDialog._close_known_folder_review, owner)
    scope.show(child, size=(1000, 700)); scope.settle(2)
    try:
        yield SimpleNamespace(d=child, owner=owner, state=state)
        assert state.reads == 0
    finally:
        from shiboken6 import isValid
        if isValid(child):
            if child._task is not None:
                child._task.terminal(child)
            child.reject()
        owner._known_folders_dialog = None
        if parent is None: owner.close()
        scope.settle(2)


def start(o):
    QTest.mouseClick(o.d.read_swarm, Qt.LeftButton)
    assert o.state.tasks
    return o.state.tasks[-1]


@pytest.mark.parametrize('reason', STOCK)
def test_exact_pre_enrollment_refusal_restores_retry_without_source_read(qt_test_scope, monkeypatch, reason):
    with review(qt_test_scope, monkeypatch, reason) as o:
        task = start(o)
        assert o.d._task is None and not o.d._admission_unconfirmed
        assert o.d.read_swarm.isEnabled() and 'not admitted' in o.d.status.text()
        assert not task.job_id and not o.state.detached and not o.state.cancelled
        QTest.mouseClick(o.d.read_swarm, Qt.LeftButton)
        assert len(o.state.tasks) == 2 and o.d._task is None


@pytest.mark.parametrize('mode', ['unknown_id', 'unknown_no_id'])
def test_unknown_start_retains_original_task_and_cannot_retry(qt_test_scope, monkeypatch, mode):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = start(o); observer = task._observer
        assert o.d._task is task and o.d._admission_unconfirmed and not task._cancelled
        assert not o.d.read_swarm.isEnabled() and not o.d.reload.isEnabled()
        QTest.mouseClick(o.d.read_swarm, Qt.LeftButton)
        o.d._run('Must not replace original', lambda job: pytest.fail('Unexpected read'), lambda result: None)
        assert len(o.state.tasks) == 1 and task._observer == observer and not o.state.detached


@pytest.mark.parametrize('mode', ['unknown_id', 'unknown_no_id'])
@pytest.mark.parametrize('route', ['stop', 'back', 'close'])
def test_uncertain_stop_and_close_retain_observation_until_original_terminal(qt_test_scope, monkeypatch, mode, route):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = start(o); observer = task._observer
        if route == 'stop': QTest.mouseClick(o.d.stop, Qt.LeftButton)
        elif route == 'back':
            button = next(b for b in o.d.findChildren(QPushButton) if b.text() == 'Back to Models')
            QTest.mouseClick(button, Qt.LeftButton)
        else: o.d.close()
        assert o.d.isVisible() and o.d._task is task and o.d._admission_unconfirmed
        assert task._observer == observer and not task._cancelled and not o.state.detached
        if mode == 'unknown_id': assert o.state.cancelled == ['original-job']
        else: assert not o.state.cancelled
        assert not o.state.parent_actions
        o.d._finish(object(), lambda result: pytest.fail('Stale result'), object())
        assert o.d._task is task
        task.terminal(o.d)
        assert o.d._task is None and not o.d._admission_unconfirmed and not o.state.parent_actions
        assert o.d.isVisible() == (route == 'stop')
        o.d._finish(task, lambda result: pytest.fail('Duplicate result'), object())


@pytest.mark.parametrize('mode', ['sync_terminal', 'sync_terminal_then_raise'])
def test_synchronous_definite_failure_is_not_reclassified_or_disconnected_twice(qt_test_scope, monkeypatch, mode):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = start(o)
        assert o.d._task is None and not o.d._admission_unconfirmed
        assert o.d.read_swarm.isEnabled() and o.d.status.text() == 'Definite memory constructor failure'
        assert not task._cancelled and not o.state.detached


def test_confirmed_read_only_close_keeps_existing_detach_and_late_result_suppression(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, 'confirmed') as o:
        task = start(o); o.d.reject()
        assert o.d._task is None and not o.d.isVisible() and task._cancelled
        assert o.state.detached == [('original-job', 'original-observer')]
        o.d._finish(task, lambda result: pytest.fail('Detached result applied'), object())
        assert not o.state.parent_actions


@pytest.mark.parametrize('hidden', [False, True])
@pytest.mark.parametrize('route', ['reject', 'close', 'done_rejected', 'accept'])
def test_parent_cannot_retire_or_publish_when_original_child_task_is_uncertain(qt_test_scope, monkeypatch, returning, hidden, route):
    parent = returning.make(); select(parent); closed_artwork = []
    parent.browser = SimpleNamespace(close_artwork=lambda: closed_artwork.append(True))
    with review(qt_test_scope, monkeypatch, parent=parent) as o:
        task = start(o)
        if hidden: o.d.hide()
        accepted = []; parent.accepted.connect(lambda: accepted.append(parent.selected_for_selector_id))
        if route == 'accept': parent._return_selected_to_selector()
        elif route == 'done_rejected': parent.done(QDialog.Rejected)
        else: getattr(parent, route)()
        assert parent.isVisible() and not accepted and parent.selected_for_selector_id == ''
        assert o.d._task is task and o.d._closing and not task._cancelled
        assert not closed_artwork and not o.state.detached
        task.terminal(o.d)
        assert not o.d.isVisible() and parent.isVisible() and not accepted
        parent.reject(); assert not parent.isVisible()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_visible_uncertain_read_and_pending_close_status_preserve_original_actor(qt_test_scope, monkeypatch, theme):
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    try:
        with review(qt_test_scope, monkeypatch, theme=theme) as o:
            task = start(o); capture(o.d, theme + '-uncertain', '01_original_held')
            QTest.mouseClick(o.d.stop, Qt.LeftButton)
            assert task._observer == 'original-observer' and not task._cancelled
            o.d.close(); capture(o.d, theme + '-uncertain', '02_close_pending')
            assert o.d.isVisible() and o.d._task is task
            task.terminal(o.d)
            assert not o.d.isVisible() and o.d._task is None and not o.state.parent_actions
    finally:
        assert QFontDatabase.removeApplicationFont(font)


def test_old_terminal_cannot_clear_a_new_original_task_or_restart_closed_review(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch) as o:
        first = start(o); first.terminal(o.d)
        second = start(o); assert second is not first
        o.d._finish(first, lambda result: pytest.fail('Old terminal applied'), object())
        assert o.d._task is second and o.d._admission_unconfirmed and not second._cancelled
        o.d.reject(); second.terminal(o.d)
        assert not o.d.isVisible() and o.d._task is None
        count = len(o.state.tasks)
        o.d._run('No replay after closed review', lambda job: pytest.fail('Unexpected read'), lambda result: None)
        assert len(o.state.tasks) == count


@pytest.mark.parametrize('message,job_id,observer', [
    ('Synthetic worker capacity refusal', '', ''),
    (STOCK[0], 'already-enrolled', 'retained-observer'),
    (STOCK[1], 'already-enrolled', 'retained-observer'),
])
def test_runtimeerror_text_cannot_erase_unknown_or_already_enrolled_work(qt_test_scope, monkeypatch, message, job_id, observer):
    from qt_app import workers
    with review(qt_test_scope, monkeypatch) as o:
        def uncertain_start(task):
            task.job_id = job_id; task._observer = observer
            raise RuntimeError(message)
        monkeypatch.setattr(workers.CoordinatedCallTask, 'start', uncertain_start)
        task = start(o)
        assert o.d._task is task and o.d._admission_unconfirmed and not task._cancelled
        assert task._observer == observer and not o.state.detached
        assert not o.d.read_swarm.isEnabled()


def test_confirmed_deleted_review_unobserves_and_suppresses_queued_result(qt_test_scope, monkeypatch):
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid
    with review(qt_test_scope, monkeypatch, 'confirmed') as o:
        task = start(o)
        o.d.deleteLater(); QCoreApplication.sendPostedEvents(o.d, QEvent.DeferredDelete)
        assert not isValid(o.d) and task._cancelled
        assert o.state.detached == [('original-job', 'original-observer')]
        o.d._finish(task, lambda result: pytest.fail('Deleted review received result'), object())
        assert not o.state.parent_actions


def test_known_folder_refusal_expires_discard_permission_before_later_notes(qt_test_scope, monkeypatch, returning):
    parent = returning.make()
    parent._confirm_note_close = MethodType(ModelWorkspaceDialog._confirm_note_close, parent)
    parent._note_drafts = {'id': {'notes': 'First synthetic pending note'}}
    approvals = []
    monkeypatch.setattr(QMessageBox, 'question',
        lambda *args: approvals.append(parent._note_drafts['id']['notes']) or QMessageBox.Yes)
    with review(qt_test_scope, monkeypatch, parent=parent) as o:
        task = start(o); parent.reject()
        assert parent.isVisible() and not getattr(parent, '_allow_note_close', False)
        parent._note_drafts['id']['notes'] = 'Later synthetic pending note'
        parent.reject()
        assert approvals == ['First synthetic pending note', 'Later synthetic pending note']
        assert parent.isVisible() and o.d._task is task and not task._cancelled


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_unformattable_startup_error_keeps_original_hold(qt_test_scope, monkeypatch, theme):
    from qt_app import workers
    class Unformattable(RuntimeError):
        def __str__(self): raise ValueError('Synthetic diagnostic formatting failed')
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    try:
        with review(qt_test_scope, monkeypatch, theme=theme) as o:
            def bad_start(task):
                if theme == 'dark':
                    task.job_id = 'original-job'; task._observer = 'original-observer'
                raise Unformattable()
            monkeypatch.setattr(workers.CoordinatedCallTask, 'start', bad_start)
            task = start(o)
            assert o.d._task is task and o.d._admission_unconfirmed and not task._cancelled
            assert not o.d.read_swarm.isEnabled() and not o.state.detached
            assert 'error details unavailable' in o.d.status.text()
            capture(o.d, theme + '-error-format', '01_original_held')
    finally:
        assert QFontDatabase.removeApplicationFont(font)
