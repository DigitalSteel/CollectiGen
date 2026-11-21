"""Cache Stop/completion protocol; every registry/service/task action forbidden."""
from pathlib import Path
from types import SimpleNamespace as NS
import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import delete,isValid

from test_learning_focused_help_ui import capture
from test_learning_setup_export_review_ui import Reading
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def cache(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import model_cache_dialog as owner
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    calls=[];cancels=[];results=[];readers=[]
    class Never:
        def __getattr__(self,name):pytest.fail('Actual cache/lease/registry forbidden: '+name)
    def run(d,title,function,complete):calls.append(title)  # Never call producer.
    monkeypatch.setattr(owner.ModelCacheDialog,'_run',run)
    monkeypatch.setattr(owner,'ModelCacheService',lambda *a,**k:pytest.fail('Actual cache constructor forbidden'))
    monkeypatch.setattr(owner,'ModelUseLeaseService',lambda *a,**k:pytest.fail('Actual lease constructor forbidden'))
    d=owner.ModelCacheDialog(Never(),NS(cancel=cancels.append),service=Never(),lease_service=Never())
    qt_test_scope.show(d,size=(1080,760));calls.clear();d.finished.connect(results.append)
    o=NS(d=d,scope=qt_test_scope,calls=calls,cancels=cancels,results=results,readers=readers,callbacks=[],normal=[])
    yield o
    for r in readers:
        if isValid(r):r.refuse=False;r.close()
    if isValid(d):d._task=None;delete(d)


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def task(o):
    t=NS(job_id='controlled-cache-task',cancel=lambda *a:None)
    o.d.destroyed.connect(t.cancel);o.d._task=t;o.d._update_actions();return t


def finish(o,route):
    if route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    elif route=='other':o.d.done(42)
    elif route=='parent':return o.d.request_parent_close(lambda:o.callbacks.append(True))
    else:return getattr(o.d,route)()


@pytest.mark.parametrize('route',['accept','reject','close','escape','other','parent'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_results_keep_refusing_reading_without_replay(cache,route,marker):
    o=cache;r=read(o,marker);answer=finish(o,route)
    assert o.d.isVisible() and not o.results and not o.callbacks and not o.d._closing
    if route=='parent':assert answer is False
    r.refuse=False;r.close();o.scope.settle(2)
    assert o.d.isVisible() and not o.results and not o.callbacks
    finish(o,route);assert not o.d.isVisible() and len(o.results)==1 and not o.callbacks
    o.d.reject();o.d.accept();assert len(o.results)==1


@pytest.mark.parametrize('route',['accept','other'])
def test_nonclose_result_cannot_release_active_task(cache,route):
    o=cache;t=task(o);finish(o,route)
    assert o.d._task is t and o.d.isVisible() and not o.results and not o.cancels


def test_reading_precedes_one_close_cancellation_and_task_custody(cache):
    o=cache;t=task(o);r=read(o)
    o.d.reject();assert not o.cancels and not o.d._closing and o.d._task is t
    r.refuse=False;r.close();o.d.reject();o.d.reject()
    assert o.cancels==['controlled-cache-task'] and o.d._closing and o.d._task is t and not o.results


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_explicit_stop_requires_reading_then_exact_retry(cache,marker):
    o=cache;t=task(o);r=read(o,marker)
    QTest.mouseClick(o.d.stop,Qt.LeftButton);assert not o.cancels and o.d._task is t
    r.refuse=False;r.close();o.scope.settle(2);assert not o.cancels
    QTest.mouseClick(o.d.stop,Qt.LeftButton)
    assert o.cancels==['controlled-cache-task'] and o.d._task is t and not o.results


@pytest.mark.parametrize('late_reading',[False,True])
def test_closing_task_return_never_replays_normal_callback(cache,late_reading):
    o=cache;t=task(o)
    assert o.d.request_parent_close(lambda:o.callbacks.append(True)) is False
    r=read(o) if late_reading else None
    o.d._finish(t,lambda value:o.normal.append(value),'controlled-return')
    assert not o.normal and o.d._task is None
    if late_reading:
        assert o.d.isVisible() and not o.results and not o.callbacks and not o.d._closing
        r.refuse=False;r.close();o.scope.settle(2)
        assert o.d.isVisible() and not o.results and not o.callbacks and not o.normal
        QTest.mouseClick(o.d.close_button,Qt.LeftButton)
        assert o.results==[QDialog.Rejected] and not o.callbacks and not o.normal
    else:assert o.results==[QDialog.Rejected] and o.callbacks==[True]
    o.d._finish(t,lambda value:o.normal.append(value),'duplicate')
    assert len(o.results)==1 and not o.normal


def test_normal_task_callback_stays_original_without_close_intent(cache):
    o=cache;t=task(o);o.d._finish(t,lambda value:o.normal.append(value),'controlled-return')
    assert o.normal==['controlled-return'] and o.d.isVisible() and not o.results


def test_reading_error_and_reentrant_result_cannot_install_continuation(cache,monkeypatch):
    from qt_app import learning_help_search as helper
    o=cache
    def error(*a):raise RuntimeError('Synthetic reading error')
    monkeypatch.setattr(helper,'close_learning_libraries',error)
    assert o.d.request_parent_close(lambda:o.callbacks.append(True)) is False
    assert o.d.isVisible() and not o.results and o.d._close_parent is None
    def nested(d):d.accept();d.reject();return True
    monkeypatch.setattr(helper,'close_learning_libraries',nested)
    o.d.reject();assert o.results==[QDialog.Rejected] and not o.callbacks


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_cache_reading_hold_and_controlled_stop(cache,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=cache;apply_theme(o.scope.app,theme);r=read(o)
    QTest.mouseClick(o.d.close_button,Qt.LeftButton)
    assert o.d.isVisible() and not o.results
    capture(o.d,theme+'-cache-completion','01_reading_hold')
    r.refuse=False;r.close();task(o)
    QTest.mouseClick(o.d.close_button,Qt.LeftButton)
    assert o.d._closing and o.d.isVisible() and not o.results
    capture(o.d,theme+'-cache-completion','02_controlled_stop')
