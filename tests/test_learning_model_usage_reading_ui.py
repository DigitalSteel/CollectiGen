"""Model Usage contextual reading with synthetic descriptors and no real writes."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import copy
import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QPushButton

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core.model_usage import ModelUsageService
from tests.test_model_storage_recommendations import synthetic_placement_snapshot
from tests.test_model_usage_ui import show, wait, choose_task
from test_learning_focused_help_ui import library, wait_for, capture
from tests.test_learning_ingest_import_review_ui import Reading, scroll, open_library


@contextmanager
def actor(scope, tmp_path, monkeypatch, theme='dark', writer=None):
    from qt_app.theme import apply_theme
    apply_theme(scope.app, theme, False)
    registry = ModelResourceRegistry(tmp_path/'synthetic-registry.json')
    registry._save(synthetic_placement_snapshot(tmp_path), registry.snapshot()[1])
    original = registry.path.read_bytes()
    service = ModelUsageService(registry)
    reads, writes, measures, handoffs = [], [], [], []
    summary = service.summary

    def read():
        reads.append(True)
        value = summary()
        # Declared synthetic visible history, without recording a real run.
        value['retained_successes'] = 2
        return value

    def forbidden(*args, **kwargs):
        raise AssertionError('Actual policy/tracking/reset/model operation forbidden')

    monkeypatch.setattr(service, 'summary', read)
    monkeypatch.setattr(service, 'set_enabled', forbidden)
    monkeypatch.setattr(service, 'reset', forbidden)
    monkeypatch.setattr(registry, '_save', forbidden)
    jobs = BackgroundJobManager()
    d = show(scope, jobs, registry, service=service,
             space_reader=lambda snapshot: measures.append(True) or None,
             policy_writer=writer or (lambda *args: writes.append(args)))
    d.folders_requested.connect(lambda: handoffs.append('folders'))
    d.prepare_requested.connect(lambda identity: handoffs.append(identity))
    d.rows.setCurrentItem(d.rows.topLevelItem(0))
    d.retention.setCurrentIndex(d.retention.findData('keep_fast'))
    try:
        yield SimpleNamespace(d=d, jobs=jobs, reads=reads, writes=writes,
                              measures=measures, handoffs=handoffs)
    finally:
        d.reject()
        jobs.shutdown()
        assert registry.path.read_bytes() == original


def state(o):
    d = o.d
    return (d._draft_state(), copy.deepcopy(d._review), d.preference_review.toPlainText(),
            d.tasks.currentIndex(), d.details.isVisible(), d._task, d.changed,
            d._closing, d._closed, d.parent_closing, d._close_parent,
            tuple(o.reads), tuple(o.writes), tuple(o.measures), tuple(o.handoffs))


@pytest.mark.parametrize('intent', ['retention', 'tracking', 'reset', 'confirm',
                                   'refresh', 'measure', 'folders', 'prepare'])
def test_reading_holds_before_model_usage_intent(qt_test_scope, tmp_path, monkeypatch, intent):
    with actor(qt_test_scope, tmp_path, monkeypatch) as o:
        d = o.d
        if intent in ('tracking', 'reset'):
            choose_task(d, 'Successful-use History')
            d.remember.setChecked(True)
        if intent == 'confirm':
            QTest.mouseClick(d.review_retention, Qt.LeftButton)
        action = {'retention': d.review_retention, 'tracking': d.review_setting,
                  'reset': d.review_reset, 'confirm': d.confirm, 'refresh': d.refresh,
                  'measure': d.measure, 'folders': d.folders, 'prepare': d.prepare}[intent]
        assert action.isEnabled() and action.isVisible()
        before = state(o)
        child = Reading(d)
        QTest.mouseClick(action, Qt.LeftButton)
        assert state(o) == before
        child.refuse = False
        child.close()
        QTest.qWait(20)
        assert state(o) == before  # No replay when reading finishes.
        QTest.mouseClick(action, Qt.LeftButton)
        wait(qt_test_scope, lambda: d._task is None)
        if intent in ('retention', 'tracking', 'reset'):
            assert d._review[0] == intent and not o.writes and not d.changed
        elif intent == 'confirm':
            assert len(o.writes) == 1 and d.changed
        elif intent in ('refresh', 'measure'):
            assert len(o.reads) == 2 and len(o.measures) == int(intent == 'measure')
        else:
            assert len(o.handoffs) == 1


@pytest.mark.parametrize('route', ['button', 'window', 'parent', 'done'])
def test_reading_holds_completion_before_flags(qt_test_scope, tmp_path, monkeypatch, route):
    with actor(qt_test_scope, tmp_path, monkeypatch) as o:
        d = o.d
        before = state(o)
        child = Reading(d)
        callbacks = []

        def attempt():
            if route == 'button': QTest.mouseClick(d.close_button, Qt.LeftButton)
            elif route == 'window': assert not d.close()
            elif route == 'parent': assert not d.request_parent_close(lambda: callbacks.append(True))
            else: d.done(QDialog.Rejected)

        attempt()
        assert state(o) == before and d.isVisible() and not callbacks
        child.refuse = False
        child.close()
        QTest.qWait(20)
        assert state(o) == before and d.isVisible()
        if route == 'window': assert d.close()
        elif route == 'parent': assert d.request_parent_close(lambda: callbacks.append(True))
        else: attempt()
        assert not d.isVisible() and not callbacks


@pytest.mark.parametrize('hold', ['before_close', 'before_finish'])
def test_acknowledged_change_survives_reading_hold(qt_test_scope, tmp_path, monkeypatch, hold):
    entered, release = Event(), Event()
    writes = []

    def writer(*args):
        writes.append(args)
        entered.set()
        assert release.wait(6)

    try:
        with actor(qt_test_scope, tmp_path, monkeypatch, writer=writer) as o:
            d = o.d
            QTest.mouseClick(d.review_retention, Qt.LeftButton)
            QTest.mouseClick(d.confirm, Qt.LeftButton)
            wait(qt_test_scope, entered.is_set)
            callbacks = []
            if hold == 'before_finish':
                assert not d.request_parent_close(lambda: callbacks.append(True))
                assert not d.help_button.isEnabled()
            child = Reading(d)  # Controlled marked child;not a real late user entry.
            if hold == 'before_close':
                QTest.mouseClick(d.close_button, Qt.LeftButton)
                assert not d._closing and d.help_button.isEnabled()
            release.set()
            wait(qt_test_scope, lambda: d._task is None)
            assert d.changed and len(writes) == 1 and d.isVisible() and not d._closed
            assert 'Retention preference saved.' in d.status.text() and not callbacks
            child.refuse = False
            child.close()
            QTest.qWait(20)
            assert d.isVisible() and not callbacks
            QTest.mouseClick(d.close_button, Qt.LeftButton)
            assert not d.isVisible() and callbacks == ([True] if hold == 'before_finish' else [])
    finally:
        release.set()


def test_model_usage_guide_and_existing_article_identity():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    content = json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic = next(t for t in content['topics'] if t['topic_id'] == 'learning:model-usage')
    assert topic['body'] == SECTION_HELP['model-usage']
    assert LEARNING_CONTEXT_TOPICS['model-usage'] == topic['topic_id']
    for text in ('future eligible', 'not secure erase', 'active or manual pins',
                 'does not copy or delete', 'Close waits', 'never replayed',
                 'installed-package behavior remain unqualified'):
        assert text in topic['body']


@pytest.mark.parametrize('theme', ['dark', 'light'])
def test_model_usage_help_reader_note_returns_exact_draft(qt_test_scope, tmp_path, monkeypatch, library, theme):
    with actor(qt_test_scope, tmp_path, monkeypatch, theme) as o:
        d = o.d
        d.details_toggle.setChecked(True)
        QTest.mouseClick(d.review_retention, Qt.LeftButton)
        before = state(o)
        group = theme+'-model-usage-reading'
        capture(d, group, '01_reviewed_owner')
        d.activateWindow(); d.confirm.setFocus(); wait_for(d.confirm.hasFocus)
        QTest.keyClick(d.confirm, Qt.Key_F1)
        wait_for(lambda: d.help_button._help_dialog is not None)
        guide = d.help_button._help_dialog
        assert guide.windowTitle() == d.windowTitle()+' Help'
        scroll(guide.guide, guide, group, '02_help')
        guide.close()
        guide, lib = open_library(d, library)
        assert lib._context == 'model-usage'
        reader = lib._reader
        scroll(reader.guide, reader, group, '03_reader')
        QTest.keyClick(reader.guide, Qt.Key_F, Qt.ControlModifier)
        QTest.keyClicks(reader.find_text, 'Close waits')
        QTest.keyClick(reader.find_text, Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection()
        reader.close()
        QTest.mouseClick(lib.notes_button, Qt.LeftButton)
        QTest.keyClicks(lib.note, 'Synthetic independent model usage note')
        QTest.mouseClick(lib.save_note_button, Qt.LeftButton)
        wait_for(lambda: lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:model-usage') == 'Synthetic independent model usage note'
        capture(lib, group, '04_saved_reading_note')
        lib.close(); guide.close()
        assert state(o) == before
        capture(d, group, '05_exact_owner_return')
