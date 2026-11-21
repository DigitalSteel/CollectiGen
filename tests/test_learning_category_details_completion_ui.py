"""Category Details completion only;memory readiness callbacks,no autosave IO."""
from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QWidget
from shiboken6 import isValid,delete
from qt_app.category_workspace import CategoryDetailsDialog
from test_learning_model_selector_guards_ui import Reading


@contextmanager
def actor(scope):
    state=SimpleNamespace(ready=False,calls=0)
    def can_close():state.calls+=1;return state.ready
    d=CategoryDetailsDialog(can_close);results=[];d.finished.connect(results.append)
    scope.show(d,size=(500,200))
    try:yield SimpleNamespace(d=d,state=state,results=results,callback=can_close)
    finally:
        if isValid(d):
            for r in d.findChildren(Reading):r.refuse=False;r.close()
            state.ready=True;d._can_close=can_close;d.close();scope.settle(2)


ROUTES=['accept','reject','done_accept','done_reject','close','escape']
def invoke(d,route):
    if route=='accept':d.accept()
    elif route=='reject':d.reject()
    elif route=='done_accept':d.done(QDialog.Accepted)
    elif route=='done_reject':d.done(QDialog.Rejected)
    elif route=='close':d.close()
    else:QTest.keyClick(d,Qt.Key_Escape)


@pytest.mark.parametrize('route',ROUTES)
def test_every_route_waits_for_original_readiness_and_delivers_once(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        invoke(o.d,route)
        assert o.d.isVisible() and o.state.calls==1 and not o.results
        o.state.ready=True;invoke(o.d,route)
        expected=QDialog.Accepted if route in {'accept','done_accept'} else QDialog.Rejected
        assert not o.d.isVisible() and o.results==[expected] and o.state.calls==2
        o.d.accept();o.d.reject();o.d.done(QDialog.Accepted)
        assert o.results==[expected] and o.state.calls==2


@pytest.mark.parametrize('route',ROUTES)
def test_reading_refusal_precedes_callback_without_queue(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        o.state.ready=True;r=Reading(o.d);r.show()
        invoke(o.d,route)
        assert o.d.isVisible() and o.state.calls==0 and not o.results
        r.refuse=False;r.close()
        assert o.state.calls==0 and not o.results
        invoke(o.d,route)
        assert o.state.calls==1 and len(o.results)==1


@pytest.mark.parametrize('stage',['reading','callback'])
@pytest.mark.parametrize('change',['callback','parent','destroyed','reentrant'])
def test_completion_rechecks_original_owner_after_both_decisions(qt_test_scope,monkeypatch,stage,change):
    from qt_app import learning_help_search
    with actor(qt_test_scope) as o:
        d=o.d;parent=QWidget()
        def mutate():
            if change=='callback':d._can_close=lambda:True
            elif change=='parent':d.setParent(parent)
            elif change=='destroyed':delete(d)
            else:d.accept();d.reject();d.done(QDialog.Rejected)
        def callback():o.state.calls+=1;mutate();return True
        if stage=='callback':d._can_close=callback
        def settle(_):
            if stage=='reading':mutate()
            return True
        o.state.ready=True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle)
            d.done(QDialog.Accepted)
        assert o.results==([QDialog.Accepted] if change=='reentrant' else [])
        assert o.state.calls==(1 if stage=='callback' or change=='reentrant' else 0)
        if isValid(d) and change=='parent':d.setParent(None)


def test_callback_error_retains_owner_and_explicit_retry(qt_test_scope):
    with actor(qt_test_scope) as o:
        def fail():raise RuntimeError('Synthetic readiness unavailable')
        o.d._can_close=fail
        with pytest.raises(RuntimeError,match='readiness'):o.d.done(QDialog.Rejected)
        assert o.d.isVisible() and not o.results and not o.d._completion_active
        o.d._can_close=o.callback;o.state.ready=True;o.d.reject()
        assert o.results==[QDialog.Rejected] and o.state.calls==1
