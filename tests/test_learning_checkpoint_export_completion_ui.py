"""Reading before checkpoint completion; controlled tasks and synthetic returns only."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox

from test_learning_checkpoint_export_outcomes_ui import checkpoint,start,returned,terminal
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


@pytest.fixture
def owner(checkpoint):
    o=checkpoint;o.readers=[];yield o
    for reader in o.readers:reader.refuse=False;reader.close()


def read(o,marker='collectigenLearningLibraryOwner'):
    reader=Reading(o.d,marker);o.readers.append(reader);return reader


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='other':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:QTest.mouseClick(o.d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_original_reading_close_witness(owner,marker):
    o=owner;read(o,marker);o.d.reject()
    assert o.d.isVisible() and not o.results and not o.d._closing


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','other','close','escape','button'])
def test_idle_results_refuse_before_side_effects_and_require_retry(owner,marker,route):
    o=owner;r=read(o,marker);finish(o,route)
    assert o.d.isVisible() and not o.results and not o.cancelled and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.results
    finish(o,route);assert len(o.results)==1 and not o.d.isVisible()
    finish(o,route);assert len(o.results)==1 and not o.routes and not o.calls


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','other','close','escape','button'])
def test_active_task_cannot_be_abandoned_or_cancelled_before_reading(owner,marker,route):
    o=owner;t=start(o,'export');r=read(o,marker);finish(o,route)
    assert o.d._task is t and not o.cancelled and not o.results and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.results and not o.cancelled
    finish(o,route)
    if route in ('accept','other'):
        assert o.d._task is t and not o.cancelled and not o.d._closing
        o.d.reject()
    assert o.cancelled==[t.job_id] and o.d._task is t and o.d._closing
    o.d.reject();assert o.cancelled==[t.job_id]
    terminal(t,'cancelled');assert len(o.results)==1 and not o.routes and not o.calls


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('operation',['export','register'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_late_reading_drops_close_but_keeps_known_acknowledgement(owner,marker,operation,signal):
    o=owner;t=start(o,operation);value=returned(t);o.d.reject();r=read(o,marker)
    terminal(t,signal,value)
    assert o.d._task is None and not o.d._closing and o.d.isVisible() and not o.results and r.isVisible()
    outcome=o.d._checkpoint_outcomes[-1];assert outcome['acknowledged'] and outcome['result'] is value
    if operation=='export':assert o.d.export is value
    else:assert o.registered==[value] and o.d.resource_id==value
    r.refuse=False;r.close();o.scope.settle(2);assert not o.results
    o.d.reject();assert len(o.results)==1 and len(o.calls)==1 and not o.routes
    for again in ('complete','failed','cancelled'):terminal(t,again,value)
    assert len(o.d._checkpoint_outcomes)==1 and len(o.results)==1


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_read_only_projection_refuses_then_requires_fresh_review(owner,marker):
    o=owner;o.d.export=o.value;o.d._review();t=o.tasks[-1];r=read(o,marker)
    terminal(t,'complete',returned(t))
    assert not o.d.revision and o.d._task is None and not o.d._checkpoint_outcomes and r.isVisible()
    r.refuse=False;r.close();o.scope.settle(2);assert not o.d.revision and len(o.tasks)==1
    o.d._review();fresh=o.tasks[-1];terminal(fresh,'complete',returned(fresh))
    assert o.d.revision=='a'*64 and len(o.tasks)==2 and not o.routes


@pytest.mark.parametrize('signal',['failed','cancelled'])
def test_no_return_terminal_cannot_close_through_new_reading(owner,signal):
    o=owner;t=start(o,'export');o.d.reject();r=read(o);terminal(t,signal)
    assert not o.d._closing and not o.results and not o.d._checkpoint_outcomes and r.isVisible()
    r.refuse=False;r.close();o.d.reject();assert len(o.results)==1


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_acknowledgement_callback_reading_refusal_never_gates_known_effect(owner,marker):
    o=owner
    def notify(value):read(o,marker);o.d.reject();o.d.accept();o.d._export()
    o.d.resourceRegistered.connect(notify);t=start(o,'register');value=returned(t);terminal(t,'complete',value)
    assert o.registered==[value] and o.d._checkpoint_outcomes[-1]['acknowledged']
    assert not o.results and not o.d._closing and not o.picked and 'Finish or save' in o.d.status.text()
    o.readers[-1].refuse=False;o.readers[-1].close();o.d.reject();assert len(o.results)==1


def test_reading_error_and_reentrant_completion_refuse_safely(owner,monkeypatch):
    from qt_app import learning_help_search as helper
    o=owner;calls=[]
    def error(d):
        calls.append(True);d.reject();d.accept();d._export();raise OSError('Synthetic reading refusal')
    monkeypatch.setattr(helper,'close_learning_libraries',error);o.d.reject()
    assert calls==[True] and not o.results and not o.cancelled and not o.d._closing
    assert not o.picked and not o.tasks and not o.routes


def test_synchronous_cancel_return_does_not_overwrite_late_reading_hold(owner):
    o=owner;t=start(o,'export');value=returned(t)
    def cancel(job):o.cancelled.append(job);read(o);terminal(t,'complete',value)
    o.d.jobs.cancel=cancel;o.d.reject()
    assert o.d.export is value and not o.results and not o.d._closing
    assert o.cancelled==[t.job_id] and 'Finish or save' in o.d.status.text()
    o.readers[-1].refuse=False;o.readers[-1].close();o.d.reject();assert len(o.results)==1


def test_idle_reading_finish_can_receive_known_return_without_recursive_close(owner,monkeypatch):
    from qt_app import learning_help_search as helper
    o=owner;t=start(o,'register');value=returned(t);count=[]
    def settle(d):count.append(True);terminal(t,'complete',value);d.accept();return True
    monkeypatch.setattr(helper,'close_learning_libraries',settle);o.d.reject()
    assert count==[True] and o.registered==[value] and len(o.results)==1
    assert o.d._checkpoint_outcomes[-1]['acknowledged'] and not o.routes


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_unknown_start_and_reading_keep_original_task_owned(owner,monkeypatch,marker):
    o=owner
    def uncertain(task):task.job_id=None;raise RuntimeError('Synthetic admission unknown')
    monkeypatch.setattr(o.Task,'start',uncertain);t=start(o,'export');r=read(o,marker);o.d.reject()
    assert o.d._task is t and o.d._checkpoint_admission_unconfirmed and not o.d._closing
    assert not o.cancelled and not o.results
    r.refuse=False;r.close();o.d.reject()
    assert o.d._task is t and o.d._closing and not o.cancelled and not o.results
    assert 'startup remains unconfirmed' in o.d.status.text()
    terminal(t,'cancelled');assert len(o.results)==1 and not o.d._checkpoint_outcomes


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_reading_hold_and_late_known_return(owner,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme);group=theme+'-checkpoint-reading'
    r=read(o);finish(o,'button');assert not o.results and not o.d._closing
    capture(o.d,group,'01_close_held');r.refuse=False;r.close()
    t=start(o,'export');value=returned(t);o.d.reject()
    assert o.d._task is t and o.d._closing and 'Stopping at a safe checkpoint boundary' in o.d.status.text()
    capture(o.d,group,'02_stop_requested')
    r=read(o);terminal(t,'cancelled',value)
    assert o.d.export is value and not o.results and not o.d._closing
    capture(o.d,group,'03_known_return_held')
    r.refuse=False;r.close();assert not o.results
    finish(o,'button');assert len(o.results)==1
