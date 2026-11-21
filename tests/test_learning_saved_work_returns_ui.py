"""Raw return custody using memory task actors;no saved-work IO."""
import ast
from pathlib import Path
import pytest
from shiboken6 import delete,isValid
from test_learning_saved_work_admission_ui import actor


def pending(o,value,*,effect=None,completed=None):
    before=len(o.state.tasks)
    o.d._run('Synthetic returned operation',lambda cancelled:value,
             completed or o.state.completed.append,effect=effect)
    task=o.state.tasks[before]
    assert task.callable(None) is value
    assert task._saved_work_return==[value]
    return task


def terminal(task,kind,value):
    if kind=='complete':task.signals.complete.emit(value)
    elif kind=='failed':task.signals.failed.emit('Synthetic terminal failure after return')
    else:task.signals.cancelled.emit()


@pytest.mark.parametrize('kind',['complete','failed','cancelled'])
@pytest.mark.parametrize('effect',[None,'import_saved_item','export_saved_item','export_reviewed_setup','reconcile_preset_save'])
def test_return_is_retained_before_terminal_presentation(qt_test_scope,tmp_path,monkeypatch,kind,effect):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        value={'exact':'synthetic memory result'};task=pending(o,value,effect=effect)
        o.d._cancel_requested=True
        terminal(task,kind,value)
        receipt=(o.d._saved_work_effect_returns[-1] if effect else o.d._last_saved_work_return)
        assert receipt['result'] is value and receipt['task'] is task
        assert receipt['job_id']==task.job_id and receipt['effect']==effect
        assert receipt['terminal']==kind
        assert not o.state.completed and o.d._task is None
        terminal(task,kind,value)
        assert len(o.d._saved_work_effect_returns)==(1 if effect else 0)


@pytest.mark.parametrize('kind',['complete','failed','cancelled'])
@pytest.mark.parametrize('boundary',['close','destroy'])
def test_return_survives_closing_or_destroyed_presentation(qt_test_scope,tmp_path,monkeypatch,kind,boundary):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        value={'state':'saved','operation_id':'synthetic'}
        task=pending(o,value,effect='reconcile_preset_save')
        if boundary=='close':o.d.close()
        else:delete(o.d)
        terminal(task,kind,value)
        assert o.d._saved_work_effect_returns[0]['result'] is value
        assert o.d._task is None and not o.state.completed
        assert o.d.selected_path is None and o.d.requested_action==''
        if boundary=='close':assert len(o.results)==1 and o.finished==[True]
        else:assert not isValid(o.d)


def test_callback_error_retains_return_without_replay(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        calls=[];value={'path':'synthetic'}
        def show(v):
            assert o.d._saved_work_effect_returns[-1]['result'] is v
            calls.append(v);raise RuntimeError('Synthetic projection error')
        task=pending(o,value,effect='import_saved_item',completed=show)
        task.signals.complete.emit(value);task.signals.complete.emit(value)
        assert calls==[value] and len(o.d._saved_work_effect_returns)==1
        assert 'projection error' in o.d.status.text() and len(o.state.tasks)==2


def test_latest_read_does_not_accumulate_page_history_or_erase_effects(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        effect={'path':'synthetic exported path'};task=pending(o,effect,effect='export_saved_item')
        task.signals.complete.emit(effect)
        first={'items':[]};task=pending(o,first);task.signals.complete.emit(first)
        second={'items':['synthetic']};new=pending(o,second);new.signals.complete.emit(second)
        task.signals.complete.emit(first)
        assert o.d._last_saved_work_return['result'] is second
        assert len(o.d._saved_work_effect_returns)==1
        assert o.d._saved_work_effect_returns[0]['result'] is effect


def test_reentrant_presentation_cannot_erase_prior_effect_or_replacement(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        first={'path':'synthetic first'};second={'path':'synthetic second'};replacement=[]
        def show(_):replacement.append(pending(o,second,effect='export_saved_item'))
        old=pending(o,first,effect='import_saved_item',completed=show)
        old.signals.complete.emit(first)
        assert o.d._task is replacement[0] and o.d._saved_work_effect_returns[0]['result'] is first
        old.signals.failed.emit('stale');assert o.d._task is replacement[0]
        replacement[0].signals.complete.emit(second)
        assert [r['result'] for r in o.d._saved_work_effect_returns]==[first,second]


@pytest.mark.parametrize('value',[None,False,0,'',{},[]])
def test_falsy_return_is_still_a_return(qt_test_scope,tmp_path,monkeypatch,value):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        task=pending(o,value,effect='import_saved_item');task.signals.cancelled.emit()
        assert o.d._saved_work_effect_returns[-1]['result'] is value


def test_failure_without_return_does_not_invent_a_no_effect_receipt(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        o.d._run('Synthetic failure',lambda cancelled:(_ for _ in ()).throw(RuntimeError('synthetic')),lambda _:None,effect='import_saved_item')
        task=o.d._task
        with pytest.raises(RuntimeError):task.callable(None)
        task.signals.failed.emit('synthetic')
        assert o.d._saved_work_effect_returns==() and o.d._last_saved_work_return is None


def test_only_actual_effect_routes_are_explicitly_tagged():
    tree=ast.parse(Path('qt_app/generation_saved_work_dialog.py').read_bytes())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='SavedGenerationWorkDialog')
    found={}
    for method in cls.body:
        if isinstance(method,ast.FunctionDef):
            for call in ast.walk(method):
                if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and call.func.attr=='_run':
                    for kw in call.keywords:
                        if kw.arg=='effect':found[method.name]=ast.literal_eval(kw.value)
    assert found=={'review_recovery':'reconcile_preset_save','import_file':'import_saved_item','export_selected':'export_saved_item','_review_setup_export':'export_reviewed_setup'}
