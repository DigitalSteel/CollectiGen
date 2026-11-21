"""Exact-copy guidance/reading/progress over memory jobs and isolated notes."""
from contextlib import contextmanager
from types import MethodType, SimpleNamespace
from pathlib import Path
import json
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QTreeWidget, QTreeWidgetItem
from shiboken6 import isValid

from qt_app.model_workspace_dialog import ModelWorkspaceDialog
from test_learning_exact_copy_admission_ui import review, begin, memory_preview, IDENTITY, PHASES, source_app
from test_learning_exact_copy_custody_ui import operation, terminal
from test_learning_model_selector_guards_ui import Reading
from test_learning_focused_help_ui import library, capture, wait_for
from test_learning_model_file_review_ui import open_library


@contextmanager
def actor(scope, monkeypatch, **options):
    with review(scope, monkeypatch, **options) as o:
        try: yield o
        finally:
            if isValid(o.d):
                for reading in o.d.findChildren(Reading): reading.refuse = False; reading.close()
                for lib in o.d.findChildren(QDialog):
                    if lib.property('collectigenLearningLibraryOwner') and hasattr(lib, '_note_baseline'):
                        lib._note_baseline = lib.note.toPlainText()
                from qt_app.learning_help_search import close_learning_libraries
                close_learning_libraries(o.d)


@pytest.mark.parametrize('route', ['choose', 'preview', 'attach', 'recover', 'run', 'reject', 'close', 'parent', 'accept', 'done_accept', 'done_reject'])
def test_reading_refusal_precedes_copy_intent_and_never_replays(qt_test_scope, monkeypatch, route):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        o.d._preview = memory_preview(); o.d._update_actions(); preview = o.d._preview
        snapshots = []; picker = []
        o.owner.registry.snapshot = lambda: snapshots.append(True) or ({'resources': {}}, 'revision')
        monkeypatch.setattr(QFileDialog, 'getOpenFileName', lambda *a: picker.append(True) or ('synthetic-selected-copy.safetensors', ''))
        reading = Reading(o.d); reading.show()
        def invoke():
            if route == 'choose': QTest.mouseClick(o.d.choose, Qt.LeftButton)
            elif route == 'preview': o.d.preview_path('synthetic-selected-copy.safetensors')
            elif route == 'attach': QTest.mouseClick(o.d.apply, Qt.LeftButton)
            elif route == 'recover': o.d._recover()
            elif route == 'run': o.d._run('Forbidden while reading', lambda _: pytest.fail('No operation'), lambda _: None)
            elif route == 'parent': return o.d.request_parent_close(lambda: pytest.fail('No deferred parent intent'))
            elif route == 'reject': o.d.reject()
            elif route == 'close': o.d.close()
            elif route == 'accept': o.d.accept()
            else: o.d.done(QDialog.Accepted if route == 'done_accept' else QDialog.Rejected)
        invoke(); qt_test_scope.settle(2)
        assert o.d.isVisible() and reading.isVisible() and o.d._preview is preview
        assert not snapshots and not picker and not o.state.tasks and not o.state.cancelled
        assert not o.d._closing and not o.d._parent_closing and o.d._close_parent is None
        reading.refuse = False; reading.close(); qt_test_scope.settle(2)
        assert not snapshots and not picker and not o.state.tasks
        invoke(); qt_test_scope.settle(2)
        if route in {'choose', 'preview', 'attach', 'recover', 'run'}:
            assert len(o.state.tasks) == 1
            assert bool(picker) == (route == 'choose')
        else: assert not o.d.isVisible()


@pytest.mark.parametrize('change', ['revision', 'identity', 'owner', 'child', 'busy', 'preview'])
def test_post_reading_context_is_rechecked_before_consuming_preview(qt_test_scope, monkeypatch, change):
    from qt_app import learning_help_search
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        original_close = learning_help_search.close_learning_libraries
        o.d._preview = memory_preview(); original = o.d._preview
        def settle(owner):
            if change == 'revision': o.d.revision = 'changed'
            elif change == 'identity': o.d.resource_id = 'sha256:'+'b'*64
            elif change == 'owner': o.d.owner = QDialog()
            elif change == 'child': o.owner._exact_copy_dialog = object()
            elif change == 'busy': o.d._task = object()
            else: o.d._preview = memory_preview('different.safetensors')
            return True
        monkeypatch.setattr(learning_help_search, 'close_learning_libraries', settle)
        o.d._apply(); assert not o.state.tasks
        if change != 'preview': assert o.d._preview is original
        o.d.owner = o.owner; o.owner._exact_copy_dialog = o.d; o.d._task = None
        monkeypatch.setattr(learning_help_search, 'close_learning_libraries', original_close)


def progress_job(o, phase, *, state='running', measured=False):
    job = SimpleNamespace(state=state, current=25 if measured else 0, total=100 if measured else 0,
                          message='Reading selected model bytes' if measured else '', cancel_requested=False, queue_wait_seconds=0)
    o.owner.jobs.get = lambda key: job
    def cancel(key): o.state.cancelled.append(key); job.cancel_requested = True
    o.owner.jobs.cancel = cancel
    task = begin(o, phase); progress = o.d._window_job_progress; progress._started -= 2; progress.refresh()
    return task, progress, job


@pytest.mark.parametrize('phase', PHASES)
@pytest.mark.parametrize('state', ['queued', 'running'])
def test_stock_unknown_total_elapsed_activity_and_original_stop(qt_test_scope, monkeypatch, phase, state):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        task, p, job = progress_job(o, phase, state=state)
        assert p.task is task and p.activity.active and p.activity.isVisible()
        assert 'Elapsed 2s' in p.bar.text() and 'Total not yet known' in p.bar.text() and '%' not in p.bar.text()
        assert not o.d.status.isVisible() and o.d.stop.isEnabled() and not p.stop.isVisible()
        QTest.mouseClick(o.d.stop, Qt.LeftButton); p.refresh()
        assert o.state.cancelled == ['original-job'] and task._observer == 'original-observer'
        assert o.d._task is task and p.task is task
        task.fail(); assert p.task is None and not p.activity.active and not p.timer.isActive()
        assert o.d.status.isVisible()


@pytest.mark.parametrize('phase', ['preview', 'attach'])
def test_measured_progress_uses_reported_total_and_mib(qt_test_scope, monkeypatch, phase):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        task, p, job = progress_job(o, phase, measured=True)
        assert not p.activity.isVisible() and not p.activity.active
        assert p.bar.value() > 0 and 'MiB' in p.bar.text() and 'Elapsed 2s' in p.bar.text()
        assert job.current == 25 and job.total == 100 and o.d._task is task


def test_reduced_motion_keeps_progress_scope_and_original_cancellation(qt_test_scope, monkeypatch):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        task, p, _ = progress_job(o, 'preview')
        monkeypatch.setattr(p.activity, '_motion_enabled', lambda: False); p.refresh(); qt_test_scope.settle(2)
        assert p.activity.active and not p.activity._timer.isActive() and o.d.stop.isEnabled()
        assert 'Elapsed' in p.bar.text() and p.task is task


def test_stop_during_reading_preserves_reading_and_original_observer(qt_test_scope, monkeypatch):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        task, p, _ = progress_job(o, 'preview'); reading = Reading(o.d); reading.show()
        QTest.mouseClick(o.d.stop, Qt.LeftButton)
        assert reading.isVisible() and o.d._task is task and task._observer == 'original-observer'
        assert o.state.cancelled == ['original-job'] and not o.d._closing


def test_returned_attachment_is_acknowledged_before_actual_reading_veto(qt_test_scope, monkeypatch):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach'); reading = Reading(o.d); reading.show(); terminal(op)
        p = o.d._window_job_progress
        assert o.d.attached and op.record['ack_attempted'] and o.d.isVisible() and reading.isVisible()
        assert p.task is None and not p.timer.isActive() and not o.state.returns
        reading.refuse = False; reading.close(); assert not o.state.returns
        QTest.mouseClick(o.d.back, Qt.LeftButton)
        assert o.state.returns == ['reload'] and o.d.attached


def test_terminal_parent_close_waits_for_reading_with_acknowledgement_retained(qt_test_scope, monkeypatch):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        op = operation(o, 'attach'); assert not o.d.request_parent_close(lambda: o.state.continuations.append(o.d.attached))
        reading = Reading(o.d); reading.show(); terminal(op, 'cancelled')
        assert o.d.attached and o.d._closing and o.d.isVisible() and not o.state.continuations
        assert o.d._window_job_progress.task is None and not o.d.stop.isVisible() and o.d.status.isVisible()
        assert 'Close still waits for reading' in o.d.status.text()
        ticket = o.d._close_parent; reading.refuse = False; reading.close()
        QTest.mouseClick(o.d.back, Qt.LeftButton); ticket()
        assert o.state.continuations == [True] and not o.d.isVisible()


def test_parent_close_refusal_does_not_set_ticket_or_cancel(qt_test_scope, monkeypatch):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        task, _, _ = progress_job(o, 'attach'); reading = Reading(o.d); reading.show()
        assert not o.d.request_parent_close(lambda: pytest.fail('No queued Close'))
        assert not o.d._parent_closing and o.d._close_parent is None and not o.d._closing and not o.state.cancelled
        assert o.d._task is task


def test_actual_learning_note_save_then_deliberate_attach_retry(qt_test_scope, monkeypatch, library):
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        o.d._preview = memory_preview(); o.d._update_actions(); original = o.d._preview
        guide, lib = open_library(o.d, library); lib._reader.close()
        QTest.mouseClick(lib.notes_button, Qt.LeftButton); QTest.keyClicks(lib.note, 'Synthetic exact-copy reading note')
        monkeypatch.setattr(QMessageBox, 'warning', lambda *args: QMessageBox.Cancel)
        QTest.mouseClick(o.d.apply, Qt.LeftButton)
        assert lib.isVisible() and lib._note_dirty() and o.d._preview is original and not o.state.tasks
        QTest.mouseClick(lib.save_note_button, Qt.LeftButton)
        wait_for(lambda: lib._task is None and not lib._note_dirty()); assert not o.state.tasks
        QTest.mouseClick(o.d.apply, Qt.LeftButton)
        assert len(o.state.tasks) == 1 and o.d._preview is None


@pytest.mark.parametrize('mutation', ['veto', 'busy', 'revision', 'selection'])
def test_models_entry_preflights_before_notes_or_child_construction(qt_test_scope, monkeypatch, mutation):
    from qt_app import model_workspace_dialog as module, learning_help_search
    with actor(qt_test_scope, monkeypatch, mode='confirmed') as o:
        o.d.hide(); p = o.owner; p._task = None; p._snapshot_token = 'revision'; p.workspace = SimpleNamespace(protected_roots=())
        p.models = QTreeWidget(p); item = QTreeWidgetItem(['Synthetic model']); item.setData(0, Qt.UserRole, IDENTITY)
        p.models.addTopLevelItem(item); p.models.setCurrentItem(item)
        events = []; p._stash_notes = lambda: events.append('stash')
        p._locate_exact_copy = MethodType(ModelWorkspaceDialog._locate_exact_copy, p)
        monkeypatch.setattr(module, 'ExactModelCopyDialog', lambda *args: events.append('constructed'))
        def settle(owner):
            if mutation == 'veto': return False
            if mutation == 'busy': p._task = object()
            elif mutation == 'revision': p._snapshot_token = 'changed'
            else: p.models.clear()
            return True
        monkeypatch.setattr(learning_help_search, 'close_learning_libraries', settle)
        p._locate_exact_copy(); assert not events
        p._task = None


def test_exact_guide_and_additive_topic_source_boundary():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from tests.test_learning_bundled_topics import _assert_source_boundary, _defines_source_symbol
    x = json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic = next(t for t in x['topics'] if t['topic_id'] == 'learning:exact-model-copy')
    assert topic['body'] == SECTION_HELP['exact-model-copy'] and LEARNING_CONTEXT_TOPICS['exact-model-copy'] == topic['topic_id']
    _assert_source_boundary(topic)
    for ref in topic['source'].split('; '):
        path, symbol = ref.split('::'); assert _defines_source_symbol(Path(path).read_text(encoding='utf-8-sig'), symbol)


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_visible_help_find_return_progress_and_reading_held_result(source_app, qt_test_scope, monkeypatch, library, theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'): assert QGuiApplication.platformName() == 'windows'
    font = QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf'); assert font >= 0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0], 10))
    try:
        with actor(qt_test_scope, monkeypatch, mode='confirmed', theme=theme) as o:
            group = theme+'-guide'; capture(o.d, group, '01_start')
            QTest.keyClick(o.d.details, Qt.Key_F1)
            wait_for(lambda: o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
            guide = o.d.help_button._help_dialog; capture(guide, group, '02_help'); guide.close()
            guide, lib = open_library(o.d, library); reader = lib._reader
            assert lib._context == 'exact-model-copy' and lib._current.topic.topic_id == 'learning:exact-model-copy'
            capture(reader, group, '03_article'); bar = reader.guide.verticalScrollBar(); page = 0
            while bar.value() < bar.maximum():
                assert page < 12
                bar.setValue(min(bar.maximum(), bar.value()+max(1, bar.pageStep()-24))); QTest.qWait(15)
                capture(reader, group, f'03_article_scroll_{page:02d}'); page += 1
            QTest.keyClick(reader.guide, Qt.Key_F, Qt.ControlModifier); QTest.keyClicks(reader.find_text, 'reconciliation'); QTest.keyClick(reader.find_text, Qt.Key_Return)
            assert reader.guide.textCursor().hasSelection(); capture(reader, group, '04_find')
            reader.close(); capture(lib, group, '05_library')
            QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close), Qt.LeftButton); wait_for(lambda: not lib.isVisible()); guide.close()
            task, p, job = progress_job(o, 'preview'); capture(o.d, group, '06_unknown_work')
            job.current, job.total, job.message = 25, 100, 'Inspecting the selected copy'; p.refresh(); capture(o.d, group, '07_measured_work')
            QTest.mouseClick(o.d.stop, Qt.LeftButton); p.refresh(); capture(o.d, group, '08_stop')
            task.fail(); assert p.task is None
            preview = operation(o, 'preview'); terminal(preview)
            op = operation(o, 'attach'); o.d.request_parent_close(lambda: o.state.continuations.append(o.d.attached))
            reading = Reading(o.d); reading.show(); terminal(op, 'cancelled')
            capture(o.d, group, '09_reading_held_result')
            assert o.d.attached and o.d.isVisible() and o.d.status.isVisible() and not o.d.stop.isVisible()
            reading.refuse = False; reading.close(); QTest.mouseClick(o.d.back, Qt.LeftButton)
            assert o.state.continuations == [True] and not o.d.isVisible()
    finally: assert QFontDatabase.removeApplicationFont(font)
