"""Generated collection/child lifetime evidence; no Dataset or native store."""
from copy import deepcopy
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from test_concept_group_dialog import app, _dialog, _Store, _group, _HoldingTask
from test_learning_focused_help_ui import library, wait_for


class Reading(QDialog):
    def __init__(self, owner, marker):
        super().__init__(owner)
        self.setProperty(marker, True)
        self.refuse = True
        self.attempts = 0
        self.show()

    def closeEvent(self, event):
        self.attempts += 1
        if self.refuse:
            event.ignore()
        else:
            super().closeEvent(event)


@pytest.fixture
def owner(app, monkeypatch):
    d = _dialog(monkeypatch, _Store((_group(),)))
    d.show(); app.processEvents()
    yield d
    for child in d.findChildren(Reading):
        child.refuse = False
        child.close()
    d.reject(); d.deleteLater(); app.processEvents()


@pytest.mark.parametrize('marker', ['collectigenLearningLibraryOwner', 'collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route', ['accept', 'done', 'reject', 'close', 'escape', 'handoff'])
def test_reading_refusal_preserves_live_owner_and_explicit_retry(app, owner, marker, route):
    d = owner; child = Reading(d, marker)
    before = (d._generation, d._revision, d._group_id, deepcopy(d._payload))
    results = []; d.finished.connect(results.append)
    assert d.has_active_background_work()  # Dataset must not reuse/rebind.
    if route == 'done': d.done(QDialog.Accepted)
    elif route == 'escape': QTest.keyClick(d, Qt.Key_Escape)
    elif route == 'handoff': assert not d.complete_training_handoff()
    else: getattr(d, route)()
    app.processEvents()
    assert child.attempts and d.isVisible() and not d._closed and not results
    assert (d._generation, d._revision, d._group_id, d._payload) == before
    child.refuse = False; child.close(); app.processEvents()
    assert not d.has_active_background_work() and not results
    if route == 'handoff': assert d.complete_training_handoff()
    else: d.reject()
    assert d._closed and len(results) == 1
    d.reject(); d.accept(); assert len(results) == 1


def test_child_completion_notifies_existing_parent_drain_after_hide(app, owner):
    d = owner; child = Reading(d, 'collectigenLearningLibraryOwner')
    seen = []; d.background_work_finished.connect(lambda: seen.append(d.has_active_background_work()))
    assert d.has_active_background_work()
    assert d.request_background_shutdown() and d.has_active_background_work()
    assert not d._closed and not seen
    child.refuse = False; child.close(); app.processEvents()
    assert seen == [False]  # One observer despite repeated ownership queries.
    d.reject(); assert d._closed


@pytest.mark.parametrize('cancellable', [True, False])
@pytest.mark.parametrize('delivery', ['complete', 'failed'])
def test_collection_drain_remains_available_before_reading_settlement(app, monkeypatch, owner, cancellable, delivery):
    import qt_app.concept_group_dialog as ui
    d = owner; monkeypatch.setattr(ui, 'CoordinatedCallTask', _HoldingTask)
    published = []; d._run('Generated collection operation', lambda job: {}, published.append, cancellable=cancellable)
    task = _HoldingTask.last; child = Reading(d, 'collectigenLearningSearchOwner')
    assert d.request_background_shutdown()
    assert task.cancelled == cancellable
    if not cancellable:
        assert d._pending is not None and not d._closed
        if delivery == 'complete': task.signals.complete.emit({})
        else: task.signals.failed.emit('Generated failed save')
    assert d._pending is None and not d._closed and d.isVisible()
    assert d.has_active_background_work() and not published
    child.refuse = False; child.close(); app.processEvents()
    d.reject(); assert d._closed and not d.has_active_background_work()


def test_training_does_not_hide_or_emit_until_reading_settles(app, owner):
    d = owner; child = Reading(d, 'collectigenLearningLibraryOwner')
    group = d._current_group()
    group['members'] = [{'library_id': 'library.generated', 'relative_path': 'generated.png'}]
    calls = []; d.training_requested.connect(calls.append)
    # Exercise the real preflight before any rules refresh or goal invocation.
    d._prepare_training(); assert not calls and d.isVisible() and not d._closed
    child.refuse = False; child.close(); app.processEvents()
    # A cancelled goal is not an accepted dialog result or a permanent latch.
    d._prepare_training(); d._prepare_training()
    assert len(calls) == 2 and calls[0] == calls[1]
    assert calls[0] is not group and calls[0]['members'] is not group['members']
    assert not d._training_handoff_active and not d._closed and d.isVisible()
    d.training_requested.connect(lambda snapshot: d.complete_training_handoff())
    d._prepare_training()
    assert len(calls) == 3 and d._closed and d.result() == QDialog.Accepted


def test_accept_cannot_retire_pending_saved_update(app, monkeypatch, owner):
    import qt_app.concept_group_dialog as ui
    d = owner; monkeypatch.setattr(ui, 'CoordinatedCallTask', _HoldingTask)
    d._run('Generated save', lambda job: {}, lambda value: None)
    task = _HoldingTask.last; d.accept(); d.done(QDialog.Accepted)
    assert d._pending is not None and not task.cancelled and not d._closed
    task.signals.complete.emit({}); d.reject(); assert d._closed


@pytest.mark.parametrize('route', ['close', 'handoff', 'shutdown'])
def test_actual_generated_library_notes_refuse_then_save_and_release(app, owner, library, monkeypatch, route):
    from PySide6.QtWidgets import QMessageBox
    from qt_app.learning_help_search import show_learning_library
    monkeypatch.setattr(QMessageBox, 'warning', lambda *a, **k: QMessageBox.Cancel)
    d = owner; show_learning_library(d, context='dataset'); lib = library[1][-1]
    wait_for(lambda: lib._task is None)
    if lib._reader is not None: lib._reader.close()
    lib.note.setPlainText('Generated Collections lifetime note')
    assert d.has_active_background_work()
    if route == 'shutdown': assert d.request_background_shutdown()
    elif route == 'handoff': assert not d.complete_training_handoff()
    else: assert not d.close()
    assert not d._closed and d.isVisible() and lib.isVisible()
    QTest.mouseClick(lib.save_note_button, Qt.LeftButton)
    wait_for(lambda: lib._task is None); assert not lib._note_dirty()
    lib.close(); app.processEvents(); assert not d.has_active_background_work()
    d.reject(); assert d._closed


def test_actual_delayed_search_holds_shutdown_until_worker_returns(app, owner, monkeypatch):
    from threading import Event
    from shiboken6 import isValid
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    entered, release = Event(), Event()
    topics = help_guide_topics([('generated:collections', 'Generated Collections', '## Collections\n\nReview.', 'synthetic:G32A1')])
    def held(*a, **k):
        entered.set(); assert release.wait(10)
        assert not k['should_continue']()
        raise InterruptedError('Generated search returned')
    monkeypatch.setattr(helper, 'search_help_guides', held)
    d = owner; search = helper.LearningHelpSearchDialog(d, topics=topics); search.show()
    notices = []; d.background_work_finished.connect(lambda: notices.append(d.has_active_background_work()))
    try:
        QTest.keyClicks(search.query, 'Collections'); QTest.keyClick(search.query, Qt.Key_Return)
        wait_for(entered.is_set); assert d.has_active_background_work()
        assert d.request_background_shutdown() and not d._closed
        assert search._task is not None and d.has_active_background_work()
        release.set(); wait_for(lambda: not isValid(search) or not search.isVisible())
        wait_for(lambda: bool(notices)); assert notices[-1] is False
        assert not d._closed  # No automatic training handoff or replay.
        d.reject(); assert d._closed
    finally:
        release.set()
        if isValid(search): wait_for(lambda: search._task is None)
