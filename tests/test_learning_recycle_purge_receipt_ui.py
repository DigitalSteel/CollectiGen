"""Permanent-delete receipt retention with fake service/task only; no file I/O."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QDialog

from core.recycle_bin import PurgeMember,PurgePlan,RecycleRecord,RecycleBinService
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object);failed=Signal(str);cancelled=Signal();progress=Signal(int,int,str)


@pytest.fixture
def recycle(qt_test_scope,monkeypatch):
    from qt_app import recycle_bin_dialog as m
    tasks=[];calls=[];changes=[];finished=[];refreshes=[]
    class Task:
        def __init__(self,operation):self.operation=operation;self.signals=Signals();self.cancelled=False
        def cancel(self):self.cancelled=True
    def forbidden(*a,**k):pytest.fail('Actual Recycle purge/restore/route/audit is forbidden')
    for name in ['apply_purge','restore','route','apply_recycle']:monkeypatch.setattr(RecycleBinService,name,forbidden)
    monkeypatch.setattr(m,'CancelableProgressCallTask',Task)
    monkeypatch.setattr(m.QTimer,'singleShot',lambda *a:None)
    monkeypatch.setattr(m.QMessageBox,'warning',lambda *a,**k:None)
    records=tuple(RecycleRecord(key,'purged','image','D:/Synthetic/original-'+key+'.png',
                               'D:/Synthetic/recycle-'+key+'.png',routed_operation_id='synthetic-operation',
                               _extra={'unknown':{'kept':True}}) for key in ['one','two'])
    plan=PurgePlan(tuple(PurgeMember(r.id,Path(r.current_path),'a'*64,7,123) for r in records),
                   tuple(r.id for r in records),'synthetic-plan')
    def apply(plan,**kwargs):calls.append((plan,kwargs));return records
    def page(**kwargs):refreshes.append(kwargs);return NS(page=0,items=(),total=0,page_size=24,issues=())
    service=NS(apply_purge=apply,page=page,validate_root=lambda:Path('D:/Synthetic/Recycle'))
    settings=NS(library_registry=lambda:NS(profiles=()),gallery_page_size=24,ingest_directory='')
    state=NS(settings=settings,recycle=service,begin_long_operation=lambda *a,**k:(True,''),
             finish_long_operation=lambda *a:None,update_long_operation=lambda *a:None,
             request_long_operation_cancel=lambda *a:None)
    d=m.RecycleBinDialog(state);d.pool=NS(start=lambda task,priority:tasks.append(task))
    d.changed.connect(lambda:changes.append(True));d.finished.connect(finished.append)
    qt_test_scope.show(d,size=(1180,760))
    o=NS(d=d,records=records,plan=plan,service=service,state=state,tasks=tasks,calls=calls,
         changes=changes,finished=finished,scope=qt_test_scope,refreshes=refreshes)
    yield o
    QDialog.done(d,QDialog.Rejected)


def begin(o):o.d._start_purge(o.plan);return o.tasks[-1]


def run(task,*,progress=None):
    return task.operation(progress or (lambda *a:None),lambda:False)


def test_actual_return_precedes_progress_and_projection_and_survives_mutation(recycle):
    o=recycle;t=begin(o)
    def progress(current,*args):
        if current:assert o.d._purge_receipts[-1]['records']==o.records
    result=run(t,progress=progress);row=o.d._purge_receipts[-1]
    assert row['raw_return'] is o.records and tuple(r.id for r in row['records'])==o.plan.entry_ids
    assert o.calls[0][0] is o.plan and callable(o.calls[0][1]['should_cancel'])
    o.records[0].status='changed';o.records[0]._extra['unknown']['kept']=False
    assert row['records'][0].status=='purged' and row['records'][0]._extra['unknown']['kept'] is True
    t.signals.complete.emit({'completed':['forged']})
    assert row['projection']['completed']==['one','two'] and len(o.changes)==1 and o.d._task is None
    t.signals.complete.emit(result);assert len(o.changes)==1 and len(o.calls)==1


@pytest.mark.parametrize('terminal',['failed','cancelled'])
def test_post_return_progress_error_retains_receipt_and_holds_further_delete(recycle,terminal):
    o=recycle;t=begin(o)
    def progress(current,*args):
        if current:raise OSError('Synthetic post-return progress failure')
    with pytest.raises(OSError):run(t,progress=progress)
    row=o.d._purge_receipts[-1]
    assert row['raw_return'] is o.records and len(row['records'])==2
    assert row['error']=='Synthetic post-return progress failure'
    if terminal=='failed':t.signals.failed.emit('Synthetic late task failure')
    else:t.signals.cancelled.emit()
    assert 'receipt retained for 2 exact' in o.d.operation_status.text()
    assert 'no uncommitted' not in o.d.operation_status.text()
    assert o.d._purge_receipt_hold and o.d._task is None
    o.d._start_purge(o.plan);assert len(o.tasks)==1 and len(o.calls)==1


@pytest.mark.parametrize('kind',['wrong-type','list','partial','foreign','status','operation','mixed-operation'])
def test_invalid_returns_are_retained_without_false_acknowledgement(recycle,kind):
    o=recycle;value=o.records
    if kind=='wrong-type':value=(NS(id='one'),NS(id='two'))
    elif kind=='list':value=list(value)
    elif kind=='partial':value=value[:1]
    elif kind=='foreign':value=(replace(value[0],id='foreign'),value[1])
    elif kind=='status':value=(replace(value[0],status='active'),value[1])
    elif kind=='operation':value=(replace(value[0],routed_operation_id=''),value[1])
    else:value=(replace(value[0],routed_operation_id='another-operation'),value[1])
    o.service.apply_purge=lambda *a,**k:value;t=begin(o)
    with pytest.raises(ValueError):run(t)
    row=o.d._purge_receipts[-1];assert row['raw_return'] is value and 'records' not in row
    t.signals.failed.emit('Synthetic invalid result')
    assert o.d._purge_receipt_hold and not o.changes
    assert 'needs review' in o.d.operation_status.text()


def test_captured_original_service_cannot_be_redirected_before_work(recycle):
    o=recycle;t=begin(o)
    o.state.recycle=NS(apply_purge=lambda *a,**k:pytest.fail('Foreign deletion'))
    run(t)
    assert len(o.calls)==1 and o.d._purge_receipts[-1]['records']==o.records


def test_admission_callback_cannot_replace_the_original_apply_method(recycle):
    o=recycle
    def begin_operation(*a,**k):o.service.apply_purge=lambda *a,**k:pytest.fail('Rebound deletion');return True,''
    o.state.begin_long_operation=begin_operation;t=begin(o);run(t)
    assert len(o.calls)==1


@pytest.mark.parametrize('phase',['before-progress','service'])
def test_error_without_return_does_not_infer_any_deleted_item(recycle,phase):
    o=recycle
    def fail(*a,**k):raise OSError('Synthetic failure without returned receipt')
    if phase=='service':o.service.apply_purge=fail
    t=begin(o)
    with pytest.raises(OSError):run(t,progress=fail if phase=='before-progress' else None)
    row=o.d._purge_receipts[-1];assert 'raw_return' not in row and 'records' not in row
    t.signals.failed.emit('Synthetic task error');assert not o.changes and o.d._purge_receipt_hold


def test_forged_completion_cannot_manufacture_receipt_or_allow_later_replay(recycle):
    o=recycle;t=begin(o);t.signals.complete.emit({'completed':['one','two']})
    assert not o.calls and not o.changes and o.d._purge_receipt_hold
    with pytest.raises(InterruptedError):run(t)
    assert not o.calls


def test_following_display_failure_keeps_checked_receipt(recycle):
    o=recycle;t=begin(o);run(t)
    def fail():raise OSError('Synthetic following refresh failure')
    o.d.refresh_records=fail;t.signals.complete.emit(None)
    row=o.d._purge_receipts[-1]
    assert row['presentation_error']=='Synthetic following refresh failure' and len(row['records'])==2
    assert o.d._purge_receipt_hold and o.d._task is None and len(o.changes)==1


def test_old_completion_cannot_clear_a_different_owned_task(recycle):
    o=recycle;t=begin(o);run(t);foreign=NS();o.d._task=foreign;t.signals.complete.emit(None)
    assert o.d._task is foreign and not o.changes


def test_old_receipt_does_not_replace_a_later_nonpurge_failure(recycle):
    o=recycle;t=begin(o);run(t);t.signals.complete.emit(None)
    o.d._task=NS();o.d._operation_kind='Synthetic read-only audit';o.d._task_failed('Synthetic audit failure')
    assert o.d.operation_status.text()=='Synthetic read-only audit needs attention'


@pytest.mark.parametrize('held',[False,True])
def test_permanent_delete_menu_matches_receipt_hold(recycle,monkeypatch,held):
    from PySide6.QtCore import QPoint
    from qt_app import recycle_bin_dialog as m
    o=recycle;o.d._purge_receipt_hold=held
    monkeypatch.setattr(o.d,'_record_selection_ready',lambda:True)
    class Action:
        def __init__(self,text):self.text=text;self.enabled=False
        def setEnabled(self,value):self.enabled=value
    class Menu:
        def __init__(self,*args):self.items=[]
        def addAction(self,text):a=Action(text);self.items.append(a);return a
        def addSeparator(self):pass
        def exec(self,*args):
            action=next(a for a in self.items if a.text=='Permanently Delete…')
            assert action.enabled==(not held)
            return None
    monkeypatch.setattr(m,'QMenu',Menu);o.d._show_recycle_menu(QPoint())
    assert not o.tasks and not o.calls


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_retained_fake_receipt_after_progress_failure(recycle,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=recycle;apply_theme(o.scope.app,theme);t=begin(o)
    def progress(current,*a):
        if current:raise OSError('Synthetic progress failure after fake Core return')
    with pytest.raises(OSError):run(t,progress=progress)
    t.signals.failed.emit('Synthetic later worker failure');o.scope.settle()
    assert not o.d.purge_button.isEnabled() and '2 exact' in o.d.operation_status.text()
    capture(o.d,'recycle-purge-receipt',theme+'_retained_fake_receipt')
