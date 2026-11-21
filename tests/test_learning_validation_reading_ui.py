"""Reading precedes validation intents/results;controlled tasks/services only."""
from types import SimpleNamespace as NS
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox

from test_learning_validation_preparation_ui import validation,start,returned,terminal
from test_learning_validation_returns_ui import outcome,launch
from test_learning_evaluation_completion_ui import Reading


@pytest.fixture
def owner(validation):
    o=validation;o.readers=[]
    yield o
    for r in o.readers:r.refuse=False;r.close()


def reader(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='done':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:QTest.mouseClick(o.d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('action',['check','prepare','start','recover'])
def test_reading_refuses_each_intent_without_replay(owner,marker,action):
    o=owner
    if action=='check':o.d._request=None;o.d._phase='new'
    if action in {'start','recover'}:o.d._prepared=o.prepared;o.d._phase='prepared'
    o.d._update();r=reader(o,marker)
    getattr(o.d,action+'_button' if action!='check' else 'check_button').click()
    assert not o.tasks and not o.cancelled and not o.finished and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.tasks
    getattr(o.d,action+'_button' if action!='check' else 'check_button').click()
    assert len(o.tasks)==1


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
@pytest.mark.parametrize('busy',[False,True])
def test_reading_precedes_every_result_and_active_cancellation(owner,marker,route,busy):
    o=owner;t=start(o) if busy else None
    if t is not None:returned(t)
    r=reader(o,marker)
    finish(o,route)
    assert not o.finished and not o.cancelled and not o.d._closing and o.d.isVisible()
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.cancelled
    finish(o,route)
    if busy:
        if route in {'accept','done'}:assert not o.cancelled;o.d.reject()
        o.d.reject();assert o.cancelled==[t.job_id]
        terminal(t,'cancelled');assert o.finished==[0]
    else:assert len(o.finished)==1


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_direct_cancel_cannot_cross_refused_reading(owner,marker):
    o=owner;t=start(o);r=reader(o,marker);o.d.cancel_button.click()
    assert not o.cancelled and o.d._task is t
    r.refuse=False;r.close();o.d.cancel_button.click();o.d.cancel_button.click()
    assert o.cancelled==[t.job_id] and not o.d._closing


@pytest.mark.parametrize('kind',['prepare','execute','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_late_reading_abandons_close_but_preserves_known_return(owner,monkeypatch,kind,signal):
    o=owner
    if kind=='prepare':t=start(o)
    else:t=launch(o,monkeypatch,kind,outcome(o))
    value=returned(t);o.d.reject();assert o.d._closing
    r=reader(o);terminal(t,signal,value)
    assert not o.finished and not o.d._closing and o.d._task is None
    row=o.d._validation_outcomes[-1];assert row['result'] is value and row['acknowledged']
    assert len(o.published)==1
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished
    o.d.reject();assert o.finished==[0]


@pytest.mark.parametrize('change',['service','contract','selection','prepared','root'])
def test_source_change_inside_reading_decision_refuses_start(owner,monkeypatch,change):
    from qt_app import learning_help_search as reading
    o=owner;o.d._prepared=o.prepared;o.d._phase='prepared';o.d._update()
    def settle(parent):
        if change=='service':o.d.service=NS()
        elif change=='contract':o.d.contract['new']=True
        elif change=='selection':o.d.selected=({'changed':True},o.selected[1])
        elif change=='prepared':o.d._prepared=NS(**vars(o.prepared))
        else:o.d.evaluation_root=Path('D:/Synthetic/other')
        return True
    monkeypatch.setattr(reading,'close_learning_libraries',settle)
    o.d.start_button.click()
    assert not o.tasks and not o.d._ever_started and o.d._validation_source_held
    assert not o.d.start_button.isEnabled()


def test_new_reader_during_reading_settlement_refuses_intent(owner,monkeypatch):
    from qt_app import learning_help_search as reading
    o=owner
    with monkeypatch.context() as patch:
        patch.setattr(reading,'close_learning_libraries',lambda parent:(reader(o) and True))
        o.d.prepare_button.click();assert not o.tasks


def test_changed_source_during_work_retains_raw_without_adopting_measurement(owner,monkeypatch):
    o=owner;r=outcome(o);t=launch(o,monkeypatch,'execute',r);returned(t)
    o.d.contract['changed']=True;terminal(t,'complete',r)
    assert o.d._validation_outcomes[-1]['result'] is r
    assert not o.published and o.d._report is None and o.d._validation_source_held


def test_reading_added_during_notification_abandons_old_close(owner):
    o=owner;t=start(o);value=returned(t);o.d.reject()
    o.d.reviewRetained.connect(lambda row:reader(o));terminal(t,'complete',value)
    assert not o.finished and not o.d._closing and o.published[0]['prepared'] is value


def test_parent_notification_source_change_cannot_replay_old_close(owner):
    o=owner;t=start(o);value=returned(t);o.d.reject()
    o.d.reviewRetained.connect(lambda row:o.d.contract.update(changed=True))
    terminal(t,'complete',value)
    assert not o.finished and not o.d._closing and o.d._validation_source_held
    assert o.d._validation_outcomes[-1]['acknowledged'] and len(o.published)==1


def test_retained_entry_automatic_recheck_honors_new_reading(owner,monkeypatch):
    o=owner;before=len(o.tasks)
    d=o.module.TrainingValidationDialog.open_retained(Path('D:/Synthetic/review'), 'a'*64,
        jobs=o.d.jobs,service=o.d.service,parent=o.d)
    r=Reading(d,'collectigenLearningLibraryOwner');o.readers.append(r);o.scope.show(d)
    o.scope.settle(3);assert len(o.tasks)==before and not d._task
    r.refuse=False;r.close();o.scope.settle(2);assert len(o.tasks)==before
    d.reject()
