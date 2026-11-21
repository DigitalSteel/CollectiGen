"""Artwork Apply/completion only; services and task dispatch are forbidden."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QWidget
from shiboken6 import delete, isValid

from test_learning_focused_help_ui import capture
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def artwork(qt_test_scope, monkeypatch, tmp_path):
    from qt_app import model_artwork_dialog as owner
    calls = []; cancels = []; results = []
    class Service:
        root = tmp_path / 'synthetic-artwork'
        def __getattr__(self, name):
            pytest.fail('Actual artwork service forbidden: ' + name)
    def run(d, label, function, done):
        calls.append(label)  # Do not invoke the producer or create a worker.
    monkeypatch.setattr(owner.ModelArtworkDialog, '_run', run)
    monkeypatch.setattr(owner, 'CoordinatedCallTask', lambda *a, **k: pytest.fail('Actual task forbidden'))
    d = owner.ModelArtworkDialog(Service(), NS(cancel=cancels.append), 'synthetic-model')
    qt_test_scope.show(d, size=(1000, 760))
    d._loaded(({'source': {'path': 'Synthetic source'}, 'operation_id': 'synthetic'},
               'synthetic-revision', QImage(), '', None))
    d._actions()  # Original task-return tail normally refreshes enabled actions.
    calls.clear(); d.finished.connect(results.append)
    o = NS(d=d, calls=calls, cancels=cancels, results=results, scope=qt_test_scope,
           readers=[], callbacks=[])
    yield o
    for reader in o.readers:
        if isValid(reader): reader.refuse=False; reader.close()
    if isValid(d): d._task=None; delete(d)


def reading(o, marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d, marker); o.readers.append(r); return r


def removal(o):
    QTest.mouseClick(o.d.remove, Qt.LeftButton)
    assert o.d._mode == 'remove' and o.d._review is not None
    return o.d._review


@pytest.mark.parametrize('marker', ['collectigenLearningLibraryOwner', 'collectigenLearningSearchOwner'])
def test_apply_refusal_preserves_review_before_dispatch(artwork, marker):
    o=artwork; review=removal(o); r=reading(o,marker)
    QTest.mouseClick(o.d.apply, Qt.LeftButton)
    assert o.calls == [] and o.d._review is review
    r.refuse=False; r.close(); o.scope.settle(2)
    assert o.calls == []
    QTest.mouseClick(o.d.apply, Qt.LeftButton)
    assert o.calls == ['Applying reviewed artwork']


@pytest.mark.parametrize('route', ['accept','reject','close','escape','done-other','parent'])
def test_every_result_refuses_reading_without_replay(artwork, route):
    o=artwork; r=reading(o)
    def finish():
        if route=='escape': QTest.keyClick(o.d,Qt.Key_Escape)
        elif route=='done-other': o.d.done(42)
        elif route=='parent': return o.d.request_parent_close(lambda:o.callbacks.append(True))
        else: return getattr(o.d,route)()
    answer=finish()
    assert o.d.isVisible() and not o.results and not o.callbacks and not o.d._closing
    if route=='parent': assert answer is False
    r.refuse=False; r.close(); o.scope.settle(2)
    assert o.d.isVisible() and not o.results and not o.callbacks
    finish(); assert not o.d.isVisible() and len(o.results)==1
    # A synchronous True return lets the parent continue itself; the callback
    # belongs only to an asynchronous task return.
    if route=='parent': assert o.callbacks==[]


@pytest.mark.parametrize('change',['review','resource','service','revision','parent','nested'])
def test_apply_revalidates_reading_return_and_drops_nested_intents(artwork,monkeypatch,change):
    from qt_app import learning_help_search as helper
    o=artwork;removal(o); other=QWidget()
    def settle(d):
        if change=='review': d._review={'changed':True}
        elif change=='resource': d.resource_id='other-model'
        elif change=='service': d.service=object()
        elif change=='revision': d._revision='other-revision'
        elif change=='parent': d.setParent(other)
        else: d._apply(); d.reject()
        return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle)
    o.d._apply()
    assert o.calls == (['Applying reviewed artwork'] if change=='nested' else [])
    assert not o.results
    if change=='parent': o.d.setParent(None)
    delete(other)


def test_task_return_reading_refusal_abandons_prior_parent_close(artwork):
    o=artwork;task=NS(job_id='controlled-task');o.d._task=task
    assert o.d.request_parent_close(lambda:o.callbacks.append(True)) is False
    assert o.cancels==['controlled-task'] and o.d._closing
    r=reading(o)
    # Controlled return is component evidence, never actual worker drain.
    o.d._finished(task,lambda value:None,{})
    assert o.d.isVisible() and not o.results and not o.callbacks and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2)
    assert not o.results and not o.callbacks
    o.d.reject();assert len(o.results)==1 and not o.callbacks


def test_reading_refusal_precedes_cancellation_and_accept_keeps_active_task(artwork):
    o=artwork;task=NS(job_id='controlled-task');o.d._task=task;r=reading(o)
    o.d.reject();assert not o.cancels and o.d._task is task and not o.d._closing
    r.refuse=False;r.close();o.d.accept()
    assert o.d._task is task and not o.results and not o.cancels


def test_controlled_task_return_delivers_parent_callback_once(artwork):
    o=artwork;task=NS(job_id='controlled-task');o.d._task=task
    assert o.d.request_parent_close(lambda:o.callbacks.append(True)) is False
    o.d._finished(task,lambda value:None,{})
    assert not o.d.isVisible() and o.results==[QDialog.Rejected] and o.callbacks==[True]
    o.d._finished(task,lambda value:None,{})
    o.d.reject();o.d.accept()
    assert o.results==[QDialog.Rejected] and o.callbacks==[True]


def test_reading_error_keeps_review_and_drops_completion_intent(artwork,monkeypatch):
    from qt_app import learning_help_search as helper
    o=artwork;review=removal(o)
    def fail(*a):raise RuntimeError('Synthetic reading unavailable')
    monkeypatch.setattr(helper,'close_learning_libraries',fail)
    o.d._apply();assert not o.calls and o.d._review is review
    assert o.d.request_parent_close(lambda:o.callbacks.append(True)) is False
    assert o.d.isVisible() and not o.results and o.d._parent_close is None


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_artwork_apply_and_close_holds(artwork,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=artwork;apply_theme(o.scope.app,theme);removal(o);r=reading(o)
    QTest.mouseClick(o.d.apply,Qt.LeftButton)
    assert not o.calls and o.d._review is not None
    capture(o.d,theme+'-artwork-reading','01_apply_held')
    r.refuse=False;r.close();o.d._task=NS(job_id='controlled-task');o.d._actions()
    QTest.mouseClick(o.d.back,Qt.LeftButton)
    assert o.d.isVisible() and o.d._closing
    capture(o.d,theme+'-artwork-reading','02_controlled_stop')
