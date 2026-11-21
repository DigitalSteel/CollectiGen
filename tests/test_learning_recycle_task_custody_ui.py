"""Recycle source/task and partial return custody; fake services/pool only."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from test_learning_recycle_purge_receipt_ui import recycle,run
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def owner(recycle,monkeypatch):
    from qt_app import recycle_bin_dialog as m
    o=recycle;o.bookkeeping=[];o.cancellations=[];o.updates=[];o.values=[];o.readers=[]
    o.state.finish_long_operation=lambda *args:o.bookkeeping.append(args)
    o.state.request_long_operation_cancel=lambda *args:o.cancellations.append(args)
    o.state.update_long_operation=lambda *args:o.updates.append(args)
    monkeypatch.setattr(m,'show_operation_in_progress',lambda *args:None)
    yield o
    for reader in o.readers:reader.refuse=False;reader.close()


def begin_read(o,operation=None):
    assert o.d._begin_recycle_operation('Synthetic read')[0]
    o.d._start_task('Synthetic read',operation or (lambda *args:{'actual':'captured'}),o.values.append)
    return o.tasks[-1]


def terminal(task,kind='complete',value=None):
    if kind=='complete':task.signals.complete.emit(value)
    elif kind=='cancelled':task.signals.cancelled.emit()
    else:task.signals.failed.emit('Synthetic late task failure')


def read(o,marker='collectigenLearningLibraryOwner'):
    r=Reading(o.d,marker);o.readers.append(r);return r


def finish(o,route):
    if route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    elif route=='close':o.d.close()
    elif route=='other':o.d.done(77)
    else:getattr(o.d,route)()


@pytest.mark.parametrize('kind',['complete','failed','cancelled'])
def test_actual_return_and_duplicate_terminal_custody(owner,kind):
    o=owner;t=begin_read(o);value=run(t);terminal(t,kind,NS(forged=True))
    row=o.d._recycle_returns[-1]
    assert row['returned']['value'] is value and row['snapshot']==value
    assert o.values==([value] if kind=='complete' else []) and o.d._task is None
    assert o.bookkeeping==[('recycle_bin',)]
    for duplicate in ['complete','failed','cancelled']:terminal(t,duplicate,value)
    assert len(o.d._recycle_returns)==1 and o.bookkeeping==[('recycle_bin',)]


def test_uncaptured_signal_never_invents_result_or_allows_work_replay(owner):
    o=owner;t=begin_read(o);terminal(t,value={'forged':'result'})
    assert not o.values and o.d._recycle_hold and o.d._task is None
    with pytest.raises(InterruptedError):run(t)


@pytest.mark.parametrize('field',['state','settings','service','pool'])
def test_source_replacement_cannot_adopt_or_cleanup_foreign_owner(owner,field):
    o=owner;t=begin_read(o);value=run(t)
    foreign=NS(recycle=NS(),finish_long_operation=lambda *args:pytest.fail('Foreign cleanup'))
    if field=='service':o.state.recycle=foreign.recycle
    elif field=='pool':o.d.pool=foreign
    else:setattr(o.d,field,foreign)
    terminal(t)
    assert not o.values and o.d._recycle_returns[-1]['returned']['value'] is value
    assert o.bookkeeping==[('recycle_bin',)] and o.d._recycle_hold and o.d._task is None


def test_original_progress_and_cancel_callbacks_survive_rebinding(owner):
    o=owner;t=begin_read(o)
    o.state.update_long_operation=lambda *a:pytest.fail('Rebound progress')
    o.state.request_long_operation_cancel=lambda *a:pytest.fail('Rebound cancellation')
    t.signals.progress.emit(1,2,'Synthetic item');o.d.cancel_work();o.d.cancel_work()
    assert len(o.updates)==1 and o.cancellations==[('recycle_bin',)] and t.cancelled
    terminal(t,'cancelled');assert o.bookkeeping==[('recycle_bin',)]


def test_unknown_pool_start_remains_owned_until_original_terminal(owner):
    o=owner
    def start(task,priority):o.tasks.append(task);raise RuntimeError('Synthetic unknown launch')
    o.d.pool.start=start;t=begin_read(o)
    assert o.d._task is t and o.d._recycle_active['start_error']=='Synthetic unknown launch'
    assert not o.bookkeeping and not o.d._recycle_returns
    o.d.cancel_work();o.d.cancel_work();assert o.cancellations==[('recycle_bin',)]
    value=run(t);terminal(t);assert o.d._task is None and o.values==[value]


@pytest.mark.parametrize('route',['reject','accept','other','close','escape'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_precedes_cancel_and_every_result(owner,route,marker):
    o=owner;t=begin_read(o);r=read(o,marker);finish(o,route)
    assert not t.cancelled and not o.finished and o.d._task is t
    r.refuse=False;r.close();assert not t.cancelled and not o.finished
    finish(o,route);assert t.cancelled and o.cancellations==[('recycle_bin',)]
    terminal(t,'cancelled');assert len(o.finished)==1 and o.bookkeeping==[('recycle_bin',)]


@pytest.mark.parametrize('route',['reject','accept','other','close','escape'])
def test_every_result_waits_original_task_and_delivers_once(owner,route):
    o=owner;t=begin_read(o);finish(o,route);assert not o.finished and o.d._task is t
    run(t);terminal(t);assert len(o.finished)==1
    finish(o,route);assert len(o.finished)==1


@pytest.mark.parametrize('hidden',[False,True])
def test_new_reader_abandons_pending_return_even_if_already_closed(owner,hidden):
    o=owner;t=begin_read(o);o.d.reject();r=read(o)
    if hidden:r.refuse=False;r.close()
    run(t);terminal(t);assert not o.finished
    r.refuse=False;r.close();assert not o.finished
    o.d.reject();assert o.finished==[0]


def test_terminal_during_reading_retains_result_without_running_callback(owner):
    o=owner;t=begin_read(o);value=run(t);r=read(o)
    terminal(t);assert not o.values and o.d._recycle_returns[-1]['returned']['value'] is value
    assert o.d._task is None and o.bookkeeping==[('recycle_bin',)]
    r.refuse=False;r.close();assert not o.values


def test_bookkeeping_failure_never_retries_or_clears_retained_return(owner):
    o=owner;attempts=[]
    def fail(*args):attempts.append(args);raise OSError('Synthetic original bookkeeping failure')
    o.state.finish_long_operation=fail;t=begin_read(o);value=run(t);terminal(t)
    assert len(attempts)==1 and o.d._task is None and o.d._recycle_hold
    assert o.d._recycle_returns[-1]['returned']['value'] is value
    o.d.reject();assert not o.finished and o.d._recycle_cleanup_hold


def start_batch(o,kind):
    inputs=tuple(replace(r,status='active') for r in o.records)
    def restore(identity,**kwargs):
        o.calls.append(('restore',identity,kwargs));return replace(next(r for r in o.records if r.id==identity),status='restored')
    def route(identity,destination,**kwargs):
        o.calls.append((kwargs['route'],identity,kwargs));return replace(next(r for r in o.records if r.id==identity),status='routed_'+kwargs['route'])
    o.service.restore=restore;o.service.route=route
    if kind=='orphan':
        paths=tuple(Path(r.original_path) for r in o.records)
        o.d._selected_orphan_paths=lambda:paths;o.d._confirm_exact=lambda *args,**kwargs:True
        o.service.preview_recycle=lambda path,**kwargs:NS(ready=True,errors=(),path=path)
        def apply(plan,**kwargs):
            o.calls.append(('orphan',str(plan.path),kwargs))
            return replace(next(r for r in o.records if Path(r.original_path)==plan.path),original_path=str(plan.path),status='active',move_operation_id='synthetic-move')
        o.service.apply_recycle=apply;o.d.recycle_selected_orphans()
    else:o.d._start_record_operation(kind,inputs,Path('D:/Synthetic/destination') if kind!='restore' else None)
    return o.tasks[-1]


@pytest.mark.parametrize('kind',['restore','ingest','library','orphan'])
@pytest.mark.parametrize('signal',['failed','cancelled'])
def test_partial_write_receipts_precede_next_progress_and_survive_terminal(owner,kind,signal):
    o=owner;t=start_batch(o,kind)
    def progress(current,*args):
        if current==1:raise OSError('Synthetic progress failure after one returned item')
    with pytest.raises(OSError):run(t,progress=progress)
    terminal(t,signal)
    row=o.d._recycle_returns[-1]
    assert len(row['known']['records'])==1 and len(row['known']['raw'])==1 and len(o.calls)==1
    assert row['returned']['error']=='Synthetic progress failure after one returned item'
    assert 'receipts retained: 1' in o.d.operation_status.text() and 'no uncommitted' not in o.d.operation_status.text()


def test_invalid_item_return_stops_remaining_batch_and_retains_raw(owner):
    o=owner;inputs=tuple(replace(r,status='active') for r in o.records)
    def restore(identity,**kwargs):o.calls.append(identity);return NS(forged=True)
    o.service.restore=restore;o.d._start_record_operation('restore',inputs);t=o.tasks[-1];value=run(t);terminal(t)
    row=o.d._recycle_returns[-1]
    assert o.calls==['one'] and row['known']['invalid'] and not row['known']['records']
    assert len(row['known']['raw'])==1 and value['completed']==[] and o.d._recycle_hold


def test_reentrant_reader_close_cannot_start_new_operation_or_return(owner):
    o=owner;t=begin_read(o);r=read(o);r.refuse=False;original=r.closeEvent
    def close(event):o.d.reject();o.d.accept();assert not o.d._begin_recycle_operation('Reentrant')[0];original(event)
    r.closeEvent=close;o.d.reject();assert not o.finished and len(o.tasks)==1
    terminal(t,'cancelled');assert o.finished==[0]


def test_source_change_during_admission_finishes_original_without_dispatch(owner):
    o=owner
    def admit(*args,**kwargs):o.state.recycle=NS();return True,''
    o.state.begin_long_operation=admit
    assert not o.d._begin_recycle_operation('Changed admission')[0]
    assert o.bookkeeping==[('recycle_bin',)] and not o.tasks and o.d._recycle_hold


def test_old_terminal_cleanup_does_not_clear_legitimate_followup_task(owner):
    o=owner
    def followup(value):
        o.d._finish_task();begin_read(o,lambda *args:'second actual return')
    assert o.d._begin_recycle_operation('first')[0]
    o.d._start_task('first',lambda *args:'first actual return',followup)
    first=o.tasks[-1];run(first);terminal(first)
    second=o.tasks[-1];assert second is not first and o.d._task is second and len(o.bookkeeping)==1
    run(second);terminal(second);assert o.d._task is None and len(o.bookkeeping)==2 and o.values==['second actual return']


def test_partial_record_snapshot_is_independent_of_original_mutation(owner):
    o=owner;t=start_batch(o,'restore');run(t)
    row=o.d._recycle_active;returned=row['known']['raw'][0][1]
    returned.status='changed';returned._extra['unknown']['kept']=False
    assert row['known']['records'][0].status=='restored' and row['known']['records'][0]._extra['unknown']['kept'] is True


@pytest.mark.parametrize('kind',['restore','ingest','library','orphan'])
def test_queued_core_method_cannot_be_rebound(owner,kind):
    o=owner;t=start_batch(o,kind)
    def foreign(*a,**k):pytest.fail('Rebound Core call')
    for name in ['restore','route','preview_recycle','apply_recycle']:setattr(o.service,name,foreign)
    value=run(t);assert len(o.calls)==2 and len(o.d._recycle_active['known']['records'])==2
    terminal(t);assert o.d._task is None


def test_terminal_inside_reading_settlement_never_replays_completion(owner,monkeypatch):
    from qt_app import learning_help_search
    o=owner;t=begin_read(o);value=run(t)
    def settle(dialog):terminal(t);return True
    monkeypatch.setattr(learning_help_search,'close_learning_libraries',settle)
    o.d.cancel_work()
    assert not o.values and not o.cancellations and o.d._task is None
    assert o.d._recycle_returns[-1]['returned']['value'] is value


def test_owner_cancel_notification_failure_still_stops_original_task_once(owner):
    o=owner;attempts=[]
    def fail(*args):attempts.append(args);raise OSError('Synthetic cancel notification failure')
    o.state.request_long_operation_cancel=fail;t=begin_read(o)
    o.d.cancel_work();o.d.cancel_work()
    assert t.cancelled and len(attempts)==1 and o.d._task is t
    row=o.d._recycle_active;assert row['cancel_requested'] and row['cancel_error']=='Synthetic cancel notification failure'
    terminal(t,'cancelled');assert o.d._task is None and o.bookkeeping==[('recycle_bin',)]


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_partial_return_and_uncertain_launch(owner,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme);t=start_batch(o,'restore')
    def progress(current,*args):
        if current:raise OSError('Synthetic post-return progress error')
    with pytest.raises(OSError):run(t,progress=progress)
    terminal(t,'failed');o.scope.settle();capture(o.d,'recycle-task-custody',theme+'_partial_return')
    assert 'receipts retained: 1' in o.d.operation_status.text() and o.d._task is None
