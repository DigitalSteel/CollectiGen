"""Held-out preparation custody;no original worker,service,files or evaluator."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QObject,Signal

from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font


class Signals(QObject):
    complete=Signal(object)
    failed=Signal(str)
    cancelled=Signal()


@pytest.fixture
def validation(qt_test_scope,monkeypatch):
    from qt_app import training_validation_dialog as m
    tasks=[];calls=[];cancelled=[];published=[];finished=[]
    request={'qualification':'product','cases':[{'stable_id':'synthetic','seed':42}]}
    prepared=NS(candidate=False,request=request,review_path=Path('D:/Synthetic/heldout.validation-review.json'),
        review_sha256='d'*64,plan=NS(fingerprint='f'*64,destination=Path('D:/Synthetic/heldout')))
    class Task:
        on_start=None
        def __init__(self,jobs,label,work,**kw):
            self.work=work;self.signals=Signals();self.job_id='synthetic-'+str(len(tasks));tasks.append(self)
        def start(self):
            if Task.on_start:Task.on_start(self)
    monkeypatch.setattr(m,'CoordinatedCallTask',Task)
    def forbidden(*a,**kw):pytest.fail('Original qualification/file/process service forbidden')
    for name in ('qualified_profile','_read','restore_prepared','request_for_verified','request_for_checkpoint_export'):
        monkeypatch.setattr(m,name,forbidden)
    def prepare(*a,**kw):calls.append((a,kw));return prepared
    service=NS(prepare=prepare,execute=forbidden,recover=forbidden)
    plan=NS(command=('D:/Synthetic/python.exe',));selected=({'synthetic':True},NS(path=Path('D:/Synthetic/no-model.safetensors')))
    purposes=('source_inventory','environment_inventory','python_base_inventory','package_inventory')
    inventories=[{'purpose':p,'root':'D:/Synthetic/'+p,'manifest_path':'D:/Synthetic/'+p+'/manifest.json'} for p in purposes]
    contract={'review':{'images':{'roles':{'validation':1}}},'process':{'inventories':inventories}}
    d=m.TrainingValidationDialog(plan,contract,selected,NS(cancel=cancelled.append),
        evaluation_root=Path('D:/Synthetic'),service=service)
    d._request=request;d._phase='checked';d._update();qt_test_scope.show(d,size=(1000,760))
    d.reviewRetained.connect(published.append);d.finished.connect(finished.append)
    o=NS(d=d,module=m,tasks=tasks,calls=calls,cancelled=cancelled,published=published,finished=finished,
        prepared=prepared,request=request,plan=plan,selected=selected,contract=contract,Task=Task,scope=qt_test_scope)
    yield o
    if d._task is not None:tasks[-1].signals.cancelled.emit()
    # Explicit synthetic teardown only;never claim a real process stopped.
    d._ever_started=False;d._validation_process_recovery_held=False;d._phase='new';d.reject()


def start(o):
    o.d.prepare_button.click();assert o.d._task is o.tasks[-1];return o.tasks[-1]


def returned(task):return task.work(NS(cancel_requested=False))


def terminal(task,signal,value=None):
    if signal=='complete':task.signals.complete.emit(value)
    elif signal=='failed':task.signals.failed.emit('Synthetic terminal failure')
    else:task.signals.cancelled.emit()


@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_known_prepared_review_is_acknowledged_once_even_after_close_or_error(validation,signal,closing):
    o=validation;t=start(o);value=returned(t)
    if closing:o.d.reject();assert o.d._closing
    terminal(t,signal,value)
    assert o.d._prepared is value and o.d._phase=='prepared'
    row=o.d._validation_outcomes[-1]
    assert row['confirmed_return'] and row['result'] is value and row['acknowledged']
    assert o.published==[{'prepared':value,'outcome':None,'registered':False}]
    assert not o.d._ever_started and len(o.calls)==1
    assert o.finished==([0] if closing else [])
    for again in ('complete','failed','cancelled'):terminal(t,again,value)
    assert len(o.published)==1 and len(o.d._validation_outcomes)==1 and len(o.calls)==1


def test_original_prepare_arguments_and_explicit_start_boundary(validation):
    o=validation;t=start(o);value=returned(t);terminal(t,'complete',value)
    args,kw=o.calls[0]
    assert args==(o.plan,o.d.contract,o.selected)
    assert kw['root']==Path('D:/Synthetic') and kw['interpreter']=='D:/Synthetic/python.exe'
    assert kw['name'].startswith('heldout-') and len(kw['name'])==24
    assert kw['source_inventory']=='D:/Synthetic/source_inventory/manifest.json'
    assert kw['environment_inventory']=='D:/Synthetic/environment_inventory/manifest.json'
    assert kw['python_base_inventory']=='D:/Synthetic/python_base_inventory/manifest.json'
    assert kw['package_inventory']=='D:/Synthetic/package_inventory/manifest.json'
    assert not kw['should_cancel']() and not o.d._ever_started and o.d.start_button.isEnabled()


@pytest.mark.parametrize('invalid',['candidate','qualification','malformed'])
def test_invalid_product_return_is_retained_without_start_authority(validation,invalid):
    o=validation
    if invalid=='candidate':o.prepared.candidate=True
    elif invalid=='qualification':o.prepared.request={**o.request,'qualification':'candidate'}
    else:del o.prepared.candidate
    t=start(o);value=returned(t);terminal(t,'complete',value)
    assert o.d._validation_acknowledgement_held and not o.d._validation_outcomes[-1]['acknowledged']
    assert o.d._validation_outcomes[-1]['result'] is value and not o.published
    assert not o.d.start_button.isEnabled() and not o.d._ever_started
    o.d._prepare();assert len(o.tasks)==1


@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
def test_no_call_return_cannot_be_promoted_or_automatically_retried(validation,signal):
    o=validation;t=start(o);terminal(t,signal,o.prepared)
    assert o.d._prepared is None and not o.published and not o.calls
    row=o.d._validation_outcomes[-1];assert not row['confirmed_return'] and not row['acknowledged']
    assert o.d._validation_acknowledgement_held and not o.d.prepare_button.isEnabled()


def test_signal_payload_cannot_replace_actual_return(validation):
    o=validation;t=start(o);value=returned(t);terminal(t,'complete',object())
    assert o.d._prepared is value and o.published[0]['prepared'] is value


def test_failed_acknowledgement_keeps_raw_review_without_republication(validation,monkeypatch):
    o=validation
    def fail(value):raise RuntimeError('Synthetic retained-index acknowledgement failure')
    monkeypatch.setattr(o.d,'_publish_review',fail)
    t=start(o);value=returned(t);o.d.reject();terminal(t,'complete',value)
    assert o.d._prepared is value and o.d._validation_outcomes[-1]['result'] is value
    assert o.d._validation_acknowledgement_held and not o.d._closing and not o.finished
    terminal(t,'complete',value);assert len(o.d._validation_outcomes)==1 and not o.d.start_button.isEnabled()


def test_unconfirmed_start_keeps_observer_until_actual_terminal(validation):
    o=validation
    def fail(task):raise RuntimeError('Synthetic admission unknown')
    o.Task.on_start=fail;t=start(o)
    assert o.d._validation_admission_unconfirmed and o.d._task is t
    o.d._prepare();assert len(o.tasks)==1
    value=returned(t);o.d.reject();terminal(t,'complete',value)
    assert o.d._prepared is value and o.finished==[0]


def test_synchronous_terminal_then_start_error_does_not_reopen(validation):
    o=validation
    def complete(task):terminal(task,'complete',returned(task));raise RuntimeError('Synthetic late admission error')
    o.Task.on_start=complete;o.d.prepare_button.click()
    assert o.d._task is None and not o.d._validation_admission_unconfirmed and len(o.published)==1


def test_reentrant_close_from_known_review_notification_settles_after_ack(validation):
    o=validation;o.d.reviewRetained.connect(lambda value:o.d.reject())
    t=start(o);terminal(t,'complete',returned(t))
    assert o.finished==[0] and len(o.published)==1 and o.d._validation_outcomes[-1]['acknowledged']


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_known_review_and_uncertain_start(validation,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=validation;apply_theme(o.scope.app,theme)
    t=start(o);terminal(t,'cancelled',returned(t))
    assert 'prepared review is retained' in o.d.status.text()
    capture(o.d,theme+'-validation-preparation','01_retained_review')
    o.d._prepared=None;o.d._phase='checked';o.d._update()
    def fail(task):raise RuntimeError('Synthetic admission unknown')
    o.Task.on_start=fail;start(o)
    capture(o.d,theme+'-validation-preparation','02_start_held')
