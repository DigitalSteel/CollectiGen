"""Exact-copy admission custody over memory tasks; never call model services."""
from contextlib import contextmanager
from types import MethodType, SimpleNamespace
from pathlib import Path
import os

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from shiboken6 import isValid

from qt_app.model_workspace_dialog import ExactModelCopyDialog, ModelWorkspaceDialog
from qt_app.model_selector_dialog import ModelSelectorDialog
from qt_app.workers import ProgressCallSignals
from test_learning_focused_help_ui import capture
from test_learning_known_folders_admission_ui import STOCK

IDENTITY = 'sha256:' + 'a' * 64
PHASES = ['preview', 'attach', 'recover']


def memory_preview(path='synthetic-selected-copy.safetensors'):
    from core.model_workspace import ExactLocationPreview
    from core.model_resource_registry import ResourceInspection
    return ExactLocationPreview(IDENTITY, ResourceInspection(Path(path).absolute(), IDENTITY, 12, (), {}), 'revision')


@pytest.fixture
def source_app(monkeypatch):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'): monkeypatch.setenv('QT_QPA_PLATFORM', 'windows')
    return QApplication.instance() or QApplication([])


@contextmanager
def review(scope, monkeypatch, mode='unknown_id', theme='dark', parent_kind='models'):
    from qt_app import workers
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    state = SimpleNamespace(tasks=[], cancelled=[], detached=[], returns=[], continuations=[], mode=mode)
    owner = QDialog(); owner.jobs = SimpleNamespace(cancel=state.cancelled.append, get=lambda key: None)
    owner.registry = SimpleNamespace(snapshot=lambda: ({'resources': {}}, 'revision'))
    owner._closing = False; owner._load = lambda: state.returns.append('reload')
    owner._unavailable_choice = 'synthetic-unavailable-choice'
    method = ModelWorkspaceDialog._exact_copy_finished if parent_kind == 'models' else ModelSelectorDialog._exact_copy_finished
    owner._exact_copy_finished = MethodType(method, owner)
    class Task:
        def __init__(self, manager, name, function, **options):
            self.manager, self.name, self.function = manager, name, function
            self.job_id = ''; self._observer = ''; self._cancelled = False
            self.signals = ProgressCallSignals(); state.tasks.append(self)
        def start(self):
            mode = state.mode
            if mode in STOCK: raise RuntimeError(mode)
            if mode != 'unknown_no_id':
                self.job_id, self._observer = 'original-job', 'original-observer'
            if mode == 'stock_observer': self.job_id = ''
            if mode in {'stock_id', 'stock_observer'}: raise RuntimeError(STOCK[0])
            if mode in {'sync_terminal', 'sync_terminal_then_raise'}:
                self.fail('Definite memory constructor failure')
                if mode == 'sync_terminal_then_raise': raise ValueError('Later startup error')
                return
            if mode.startswith('unknown'): raise ValueError('Synthetic uncertain startup')
        def cancel(self):
            self._cancelled = True
            if self._observer: state.detached.append((self.job_id, self._observer))
            self._observer = ''
        def fail(self, text='Synthetic original terminal failure'):
            self._observer = ''; self.signals.failed.emit(text)
        def returned(self, value):
            record = self._copy_outcome
            record.update(returned=True, value=value)
            if record['phase'] == 'recover':
                record['reconciliation'].update(returned=True, outcome=value[0], snapshot_returned=True, token=value[1])
            self._observer = ''; self.signals.complete.emit((True, value, False))
    monkeypatch.setattr(workers, 'CoordinatedCallTask', Task)
    child = ExactModelCopyDialog(owner, IDENTITY, 'revision')
    def forbidden(*a, **kw): pytest.fail('No actual inspection, attachment or registry recovery')
    child.workspace.preview_exact_location = forbidden
    child.workspace.attach_exact_location = forbidden
    owner.registry.recover = forbidden
    owner._exact_copy_dialog = child
    child.finished.connect(lambda _: owner._exact_copy_finished(child) if isValid(owner) else None)
    scope.show(owner, size=(560, 300)); scope.show(child, size=(1000, 700)); scope.settle(2)
    try:
        yield SimpleNamespace(d=child, owner=owner, state=state)
    finally:
        if isValid(child):
            if child._task is not None: child._task.fail()
            child.reject()
        if isValid(owner): owner.close()
        scope.settle(2)


def begin(o, phase):
    if phase == 'preview': o.d.preview_path('synthetic-selected-copy.safetensors')
    elif phase == 'attach':
        o.d._preview = memory_preview()
        QTest.mouseClick(o.d.apply, Qt.LeftButton) if o.d.apply.isEnabled() else o.d._apply()
    else: o.d._recover()
    assert o.state.tasks
    return o.state.tasks[-1]


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('reason', STOCK)
def test_exact_stock_no_admission_allows_deliberate_retry(qt_test_scope, monkeypatch, phase, reason):
    with review(qt_test_scope, monkeypatch, reason) as o:
        task = begin(o, phase)
        assert o.d._task is None and not o.d._admission_unconfirmed
        assert o.d.choose.isEnabled() and 'not admitted' in o.d.status.text()
        assert not task._cancelled and not o.state.detached and not o.state.cancelled
        begin(o, phase); assert len(o.state.tasks) == 2


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('mode', ['unknown_id', 'unknown_no_id', 'stock_id', 'stock_observer'])
def test_uncertain_start_keeps_exact_task_observer_and_blocks_replacement(qt_test_scope, monkeypatch, phase, mode):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = begin(o, phase); observer = task._observer
        assert o.d._task is task and o.d._admission_unconfirmed and not task._cancelled
        assert not o.d.choose.isEnabled() and not o.d.apply.isEnabled() and not o.d.recover.isEnabled()
        assert o.d.stop.isVisible() and o.d.stop.isEnabled() == bool(task.job_id)
        status = o.d.status.text(); o.d._progress(task, 1, 2, 'Late progress')
        assert o.d.status.text() == status and 'unconfirmed' in status
        o.d._run('Forbidden replacement', lambda _: pytest.fail('No replacement'), lambda _: None)
        assert len(o.state.tasks) == 1 and task._observer == observer and not o.state.detached


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('mode', ['unknown_id', 'unknown_no_id'])
@pytest.mark.parametrize('route', ['stop', 'back', 'close'])
def test_uncertain_stop_or_close_waits_for_original_terminal(qt_test_scope, monkeypatch, phase, mode, route):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = begin(o, phase); observer = task._observer
        if route == 'stop': o.d._stop()
        elif route == 'back': QTest.mouseClick(o.d.back, Qt.LeftButton)
        else: o.d.close()
        assert o.d.isVisible() and o.d._task is task and task._observer == observer
        assert not task._cancelled and not o.state.detached and not o.state.returns
        assert o.state.cancelled == (['original-job'] if task.job_id else [])
        o.d._finish(object(), lambda _: pytest.fail('Stale result'), (True, None, False))
        task.fail(); assert o.d._task is None and not o.d._admission_unconfirmed
        assert o.d.isVisible() == (route == 'stop')
        o.d._finish(task, lambda _: pytest.fail('Duplicate result'), (True, None, False))


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('mode', ['sync_terminal', 'sync_terminal_then_raise'])
def test_synchronous_terminal_is_not_reclassified_or_detached_twice(qt_test_scope, monkeypatch, phase, mode):
    with review(qt_test_scope, monkeypatch, mode) as o:
        task = begin(o, phase)
        assert o.d._task is None and not o.d._admission_unconfirmed
        assert o.d.status.text().startswith('Definite memory constructor failure')
        if phase != 'preview': assert o.d._effect_hold and 'not fully confirmed' in o.d.status.text()
        assert not task._cancelled and not o.state.detached


@pytest.mark.parametrize('phase', PHASES)
def test_confirmed_mutation_capable_work_close_preserves_observer(qt_test_scope, monkeypatch, phase):
    with review(qt_test_scope, monkeypatch, 'confirmed') as o:
        task = begin(o, phase); o.d.reject()
        assert o.d.isVisible() and o.d._task is task and task._observer == 'original-observer'
        assert not task._cancelled and not o.state.detached
        task.fail(); assert not o.d.isVisible() and o.d._task is None


@pytest.mark.parametrize('phase', PHASES)
def test_confirmed_start_enables_original_stop_after_identity_arrives(qt_test_scope, monkeypatch, phase):
    with review(qt_test_scope, monkeypatch, 'confirmed') as o:
        task = begin(o, phase)
        assert o.d.stop.isVisible() and o.d.stop.isEnabled()
        QTest.mouseClick(o.d.stop, Qt.LeftButton)
        assert o.state.cancelled == ['original-job'] and task._observer == 'original-observer'
        assert o.d._task is task and not task._cancelled


def test_old_start_exception_and_terminal_cannot_erase_reentrant_replacement(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch, 'sync_terminal_then_raise') as o:
        real = o.d._finish
        def finish(task, complete, result, **options):
            real(task, complete, result, **options)
            if len(o.state.tasks) == 1:
                o.state.mode = 'confirmed'; begin(o, 'preview')
        monkeypatch.setattr(o.d, '_finish', finish)
        old = begin(o, 'preview'); old = o.state.tasks[0]; new = o.state.tasks[1]
        assert o.d._task is new and not o.d._admission_unconfirmed
        old.fail('Late duplicate'); assert o.d._task is new and not new._cancelled


@pytest.mark.parametrize('parent_kind', ['models', 'selector'])
def test_parent_close_ticket_is_original_single_use_and_not_replaceable(qt_test_scope, monkeypatch, parent_kind):
    with review(qt_test_scope, monkeypatch, parent_kind=parent_kind) as o:
        task = begin(o, 'attach')
        assert not o.d.request_parent_close(lambda: o.state.continuations.append('original'))
        ticket = o.d._close_parent
        assert not o.d.request_parent_close(lambda: pytest.fail('Replaced Close intent'))
        assert o.d._close_parent is ticket and not o.state.continuations
        task.fail(); assert o.state.continuations == ['original'] and o.d._close_parent is None
        ticket(); assert o.state.continuations == ['original']


@pytest.mark.parametrize('change', ['owner', 'child'])
def test_replaced_owner_or_child_cannot_consume_original_parent_close(qt_test_scope, monkeypatch, change):
    with review(qt_test_scope, monkeypatch) as o:
        task = begin(o, 'attach'); o.d.request_parent_close(lambda: pytest.fail('Stale parent Close'))
        ticket = o.d._close_parent
        if change == 'owner': o.d.owner = QDialog()
        else: o.owner._exact_copy_dialog = object()
        task.fail(); ticket(); assert o.d._close_parent is None
        if change == 'owner': o.d.owner = o.owner


def test_deleted_owner_cannot_receive_result_or_parent_close(qt_test_scope, monkeypatch):
    with review(qt_test_scope, monkeypatch) as o:
        task = begin(o, 'attach'); o.d.request_parent_close(lambda: pytest.fail('Deleted owner Close'))
        ticket = o.d._close_parent
        o.d.setParent(None); o.owner.deleteLater()
        QCoreApplication.sendPostedEvents(o.owner, QEvent.DeferredDelete)
        assert not isValid(o.owner)
        o.d._finish(task, lambda _: pytest.fail('Deleted owner result'), (True, None, False))
        ticket(); assert o.d._close_parent is None and task._cancelled
        # Explicit teardown of the isolated memory actor, not retirement proof.
        o.d._task = None; o.d.reject()


@pytest.mark.parametrize('phase', PHASES)
def test_original_success_preserves_existing_phase_projection(qt_test_scope, monkeypatch, phase):
    with review(qt_test_scope, monkeypatch) as o:
        task = begin(o, phase)
        preview = memory_preview()
        value = preview if phase == 'preview' else IDENTITY if phase == 'attach' else ('committed', 'new-revision')
        task.returned(value)
        assert o.d._task is None and not o.d._admission_unconfirmed
        if phase == 'preview': assert o.d._preview is preview and o.d.apply.isEnabled()
        elif phase == 'attach': assert o.d.attached and not o.d.isVisible()
        else: assert o.d.revision == 'new-revision' and not o.d.recover.isVisible()


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_visible_uncertain_attention_parent_close_and_terminal(source_app, qt_test_scope, monkeypatch, theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'): assert QGuiApplication.platformName() == 'windows'
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    try:
        with review(qt_test_scope, monkeypatch, mode='confirmed', theme=theme) as o:
            preview_task = begin(o, 'preview')
            preview = memory_preview()
            preview_task.returned(preview)
            o.state.mode = 'unknown_id'
            task = begin(o, 'attach'); capture(o.d, theme+'-attention', '01_uncertain')
            QTest.mouseClick(o.d.stop, Qt.LeftButton)
            assert o.d.isVisible() and task._observer == 'original-observer'
            QTest.mouseClick(o.d.back, Qt.LeftButton); capture(o.d, theme+'-attention', '02_close_pending')
            assert 'Close is pending' in o.d.status.text() and o.d.isVisible()
            task.fail(); assert not o.d.isVisible()
        with review(qt_test_scope, monkeypatch, mode='unknown_no_id', theme=theme) as o:
            task = begin(o, 'preview'); capture(o.d, theme+'-attention', '03_no_identity')
            assert not o.d.stop.isEnabled() and 'cannot target' in o.d.status.text()
            task.fail(); capture(o.d, theme+'-attention', '04_terminal')
            assert o.d.choose.isEnabled() and not o.d.stop.isVisible()
    finally: assert QFontDatabase.removeApplicationFont(font)
