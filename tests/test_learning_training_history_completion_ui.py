"""History reading/result/projection/reload boundaries; no actual index or worker I/O."""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from test_learning_training_history_returns_ui import history,Index,loaded,begin,work,terminal,settle
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def owner(history):
    o=history;o.readers=[]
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
    else:o.d.buttons.button(QDialogButtonBox.Close).click()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
@pytest.mark.parametrize('busy',[False,True])
def test_reading_precedes_every_result_and_active_cancel(owner,marker,route,busy):
    o=owner;t=begin(o,'page') if busy else None;r=reader(o,marker)
    finish(o,route);assert not o.finished and not o.cancelled and not o.d._closing
    r.refuse=False;r.close();o.scope.settle(2);assert not o.finished and not o.cancelled
    finish(o,route)
    if busy:
        if route in {'accept','done'}:assert not o.cancelled;o.d.reject()
        assert o.cancelled==[t.job_id];v=work(t);terminal(t,value=v);assert o.finished==[0]
    else:assert len(o.finished)==1
    before=list(o.finished);finish(o,route);assert o.finished==before


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_direct_cancel_cannot_cross_refused_reading(owner,marker):
    o=owner;t=begin(o,'page');r=reader(o,marker)
    o.d.cancel_button.click();assert not o.cancelled and not o.d._cancel_requested
    r.refuse=False;r.close();o.scope.settle(2);assert not o.cancelled
    o.d.cancel_button.click();o.d._cancel();assert o.cancelled==[t.job_id]
    v=work(t);terminal(t,value=v);assert not o.d._records and not o.finished


@pytest.mark.parametrize('action',['page','forget','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_late_reading_abandons_close_but_keeps_actual_fact_and_never_replays(owner,action,signal,marker):
    o=owner;t=begin(o,action);v=work(t);o.d.reject();r=reader(o,marker);terminal(t,signal)
    row=o.d._history_returns[-1];calls=list(o.index.calls);facts=len(o.d._history_known_changes);tasks=len(o.tasks)
    assert row['delivery'] is v and row['validated'] and not row['presented']
    assert not o.finished and not o.d._closing and o.d.review_return_button.isEnabled()
    assert facts==(action!='page')
    r.refuse=False;r.close();o.scope.settle(2)
    assert o.index.calls==calls and len(o.tasks)==tasks and not o.finished
    o.d.review_return_button.click();assert row['presented'] and len(o.d._history_known_changes)==facts
    assert len(o.tasks)==tasks and o.index.calls==calls  # Original Close cancellation forbids followup replay.
    o.d.reject();assert o.finished==[0]


@pytest.mark.parametrize('action',['page','forget','recover'])
def test_projection_retry_repeats_only_presentation_not_original_operation(owner,monkeypatch,action):
    o=owner;t=begin(o,action);v=work(t);original=o.d._present_history_delivery
    with monkeypatch.context() as patch:
        patch.setattr(o.d,'_present_history_delivery',lambda *a:(_ for _ in ()).throw(RuntimeError('Synthetic view failure')))
        terminal(t,value=v)
    row=o.d._history_returns[-1];calls=list(o.index.calls);facts=len(o.d._history_known_changes);tasks=len(o.tasks)
    r=reader(o);o.d.review_return_button.click();assert not row['presented'] and o.index.calls==calls
    r.refuse=False;r.close();o.scope.settle(2);assert not row['presented']
    o.d.review_return_button.click();assert row['presented'] and len(o.d._history_known_changes)==facts
    if action!='page':
        assert len(o.tasks)==tasks+1;settle(o)
        assert sum(c[0]==action for c in o.index.calls)==1
    else:assert len(o.tasks)==tasks and o.index.calls==calls
    before=len(o.tasks);o.d._review_history_return();assert len(o.tasks)==before


@pytest.mark.parametrize('action',['forget','recover'])
def test_new_reading_after_ack_abandons_old_followup_until_explicit_refresh(owner,monkeypatch,action):
    o=owner;t=begin(o,action);v=work(t);original=o.d._present_history_delivery
    def new_reading(*args):original(*args);reader(o)
    with monkeypatch.context() as patch:
        patch.setattr(o.d,'_present_history_delivery',new_reading);terminal(t,value=v)
    tasks=len(o.tasks);calls=list(o.index.calls);row=o.d._history_returns[-1]
    assert row['presented'] and row['fact'] and o.d._history_followup_pending is None
    assert o.d._history_reload_needed and o.d.refresh_button.isEnabled()
    for r in o.readers:r.refuse=False;r.close()
    o.scope.settle(2);assert len(o.tasks)==tasks and o.index.calls==calls
    o.d.refresh_button.click();assert len(o.tasks)==tasks+1;settle(o)
    assert sum(c[0]==action for c in o.index.calls)==1 and len(o.d._history_known_changes)==1


@pytest.mark.parametrize('action',['forget','recover'])
def test_followup_source_change_inside_reading_cannot_read_replacement_index(owner,monkeypatch,action):
    from qt_app import learning_help_search
    o=owner;t=begin(o,action);v=work(t);replacement=Index(());calls=[]
    def changed(parent):
        calls.append(parent)
        if len(calls)==2:o.d.index=replacement
        return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',changed);before=len(o.tasks);terminal(t,value=v)
    assert len(o.tasks)==before and not replacement.calls and o.d._history_source_held
    assert o.d._history_followup_pending is None and len(o.d._history_known_changes)==1
    assert not o.d.refresh_button.isEnabled()


@pytest.mark.parametrize('action',['forget','recover'])
def test_new_reader_created_inside_followup_settlement_refuses_old_reload(owner,monkeypatch,action):
    from qt_app import learning_help_search
    o=owner;t=begin(o,action);v=work(t);decisions=[]
    def new_reader(parent):
        decisions.append(parent)
        if len(decisions)==2:reader(o)
        return True
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',new_reader)
        tasks=len(o.tasks);terminal(t,value=v)
    assert len(o.tasks)==tasks and o.d._history_followup_pending is None
    assert o.d._history_reload_needed and not o.d._history_source_held
    assert o.d._history_returns[-1]['presented'] and len(o.d._history_known_changes)==1
    for r in o.readers:r.refuse=False;r.close()
    o.scope.settle(2);assert len(o.tasks)==tasks


@pytest.mark.parametrize('failure',['false','raise'])
@pytest.mark.parametrize('field',['index','revision'])
def test_failed_reading_source_mutation_never_becomes_projection_retry_context(owner,monkeypatch,failure,field):
    from qt_app import learning_help_search
    o=owner;t=begin(o,'page');v=work(t)
    def changed(parent):
        if field=='index':o.d.index=Index(())
        else:o.d._revision='f'*64
        if failure=='raise':raise RuntimeError('Synthetic reading failure')
        return False
    with monkeypatch.context() as patch:
        patch.setattr(learning_help_search,'close_learning_libraries',changed);terminal(t,value=v)
    row=o.d._history_returns[-1]
    assert o.d._history_source_held and row['resume_context'] is None and not row['presented']
    assert not o.d.review_return_button.isEnabled()


@pytest.mark.parametrize('field',['index','revision'])
def test_failed_callback_source_mutation_cannot_become_fresh_retry_source(owner,monkeypatch,field):
    o=owner;t=begin(o,'page');v=work(t)
    def changed(*args):
        if field=='index':o.d.index=Index(())
        else:o.d._revision='f'*64
        raise RuntimeError('Synthetic callback error')
    monkeypatch.setattr(o.d,'_present_history_delivery',changed);terminal(t,value=v)
    assert o.d._history_source_held and o.d._history_returns[-1]['resume_context'] is None
    calls=list(o.index.calls);o.d._review_history_return();assert o.index.calls==calls


def test_partial_page_projection_failure_keeps_snapshot_without_new_source_adoption(owner,monkeypatch):
    o=owner;t=begin(o,'page');v=work(t);original=o.d._present_history_delivery
    def partial(*args):original(*args);raise RuntimeError('Synthetic error after page fields changed')
    monkeypatch.setattr(o.d,'_present_history_delivery',partial);terminal(t,value=v)
    row=o.d._history_returns[-1]
    assert row['delivery'] is v and not row['presented'] and o.d._history_source_held
    assert not o.d.open_button.isEnabled() and not o.d.review_return_button.isEnabled()


@pytest.mark.parametrize('closing',[False,True])
def test_reentrant_projection_cannot_open_forget_reload_or_finish_early(owner,monkeypatch,closing):
    o=owner;t=begin(o,'page');v=work(t);original=o.d._present_history_delivery;observed=[]
    def reentrant(*args):
        original(*args)
        o.d.runs.setCurrentItem(o.d.runs.topLevelItem(0))
        o.d._open_selected();o.d._forget_selected();o.d.refresh();o.d._recover_index()
        if closing:o.d.reject()
        else:o.d.accept();o.d.done(77)
        observed.append((len(o.tasks),list(o.finished)))
    monkeypatch.setattr(o.d,'_present_history_delivery',reentrant);terminal(t,value=v)
    assert observed==[(1,[])] and not o.opened and len(o.tasks)==1
    assert o.finished==([0] if closing else [])


def test_duplicate_terminals_cannot_repeat_accepted_fact_or_followup(owner):
    o=owner;t=begin(o,'forget');v=work(t);terminal(t,value=v);tasks=len(o.tasks)
    assert tasks==3 and len(o.d._history_known_changes)==1
    for signal in ['complete','failed','cancelled']:terminal(t,signal,v)
    assert len(o.tasks)==tasks and len(o.d._history_known_changes)==1
    settle(o);assert len(o.d._history_known_changes)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_return_review_and_abandoned_reload(owner,monkeypatch,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme);o.d.resize(1100,740);t=begin(o,'forget');v=work(t)
    original=o.d._present_history_delivery
    with monkeypatch.context() as patch:
        patch.setattr(o.d,'_present_history_delivery',lambda *a:(_ for _ in ()).throw(RuntimeError('Synthetic result display unavailable')))
        terminal(t,value=v)
    assert o.d.review_return_button.property('primary') and not o.d.open_button.isEnabled()
    capture(o.d,theme+'-history-completion','01_returned_result_held')
    def read_after(*args):original(*args);reader(o)
    with monkeypatch.context() as patch:
        patch.setattr(o.d,'_present_history_delivery',read_after);o.d.review_return_button.click()
    assert len(o.tasks)==2 and o.d.refresh_button.isEnabled() and o.d._history_reload_needed
    for r in o.readers:r.refuse=False;r.close()
    o.scope.settle(2);assert not o.d.review_return_button.isVisible()
    capture(o.d,theme+'-history-completion','02_reload_requires_refresh')
    o.d.refresh_button.click();settle(o)
    assert o.d.runs.topLevelItemCount()==1 and len(o.d._history_known_changes)==1
    assert not o.d.review_return_button.isVisible()
    capture(o.d,theme+'-history-completion','03_current_list_reloaded')
