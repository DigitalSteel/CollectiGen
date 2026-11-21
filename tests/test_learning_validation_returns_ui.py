"""Actual return custody using controlled tasks only;no evaluator or recovery I/O."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from core.training_process import TrainingProcessResult
from core.training_validation import PreparedValidation,TrainingValidationOutcome
from test_learning_validation_preparation_ui import validation,returned,terminal,capture,guided_source_font


def outcome(o,status='complete'):
    o.prepared.request_sha256='a'*64
    process=TrainingProcessResult('exited_unverified',o.prepared.plan.destination,'',0,True,'e'*64)
    report={'process_fingerprint':o.prepared.plan.fingerprint,'request_sha256':'a'*64,
        'qualification':'product','values':[{'stable_id':'synthetic','mse_by_timestep':[.2,.4]}],
        'mean_mse':.3,'elapsed_seconds':1.5,'peak_cuda_memory_bytes':1024**2}
    return TrainingValidationOutcome(status,'Synthetic held-out measurement retained.',process,report)


def launch(o,monkeypatch,kind,result):
    o.d._prepared=o.prepared;o.d._phase='prepared';o.d._update()
    if kind=='execute':
        monkeypatch.setattr(o.d.service,'execute',lambda *a,**kw:result)
        o.d.start_button.click()
    else:
        monkeypatch.setattr(o.d.service,'recover',lambda p:result)
        o.d.recover_button.click()
    return o.tasks[-1]


@pytest.mark.parametrize('kind',['execute','recover'])
@pytest.mark.parametrize('signal',['complete','failed','cancelled'])
@pytest.mark.parametrize('closing',[False,True])
def test_actual_process_return_precedes_terminal_kind_and_close(validation,monkeypatch,kind,signal,closing):
    o=validation;r=outcome(o);t=launch(o,monkeypatch,kind,r);value=returned(t)
    if closing:o.d.reject()
    terminal(t,signal,value)
    row=o.d._validation_outcomes[-1]
    assert row['result'] is value and row['acknowledged'] and row['kind']==kind
    assert o.d._report is r.report and not o.d._needs_validation_recovery()
    assert o.published==[{'prepared':o.prepared,'outcome':r,'registered':False}]
    assert o.finished==([0] if closing else [])
    for other in ('complete','failed','cancelled'):terminal(t,other,value)
    assert len(o.published)==len(o.d._validation_outcomes)==1


@pytest.mark.parametrize('kind',['execute','recover'])
def test_signal_payload_cannot_invent_a_return(validation,monkeypatch,kind):
    o=validation;r=outcome(o);t=launch(o,monkeypatch,kind,r)
    terminal(t,'complete',r)
    assert not o.published and not o.d._validation_outcomes[-1]['confirmed_return']
    o.d.accept();assert not o.finished and o.d.recover_button.isEnabled()


@pytest.mark.parametrize('failure',['chart','notification'])
def test_projection_and_notification_are_independent_and_never_retried(validation,monkeypatch,failure):
    o=validation;r=outcome(o);events=[]
    def fail(*a):events.append(failure);raise RuntimeError('Synthetic '+failure+' failure')
    monkeypatch.setattr(o.d,'_set_report' if failure=='chart' else '_publish_review',fail)
    t=launch(o,monkeypatch,'execute',r);returned(t);o.d.reject();terminal(t,'failed')
    row=o.d._validation_outcomes[-1]
    assert row['result'] is r and row['error'] and not row['acknowledged']
    assert o.d._report is r.report and not o.finished and o.d.recover_button.isEnabled()
    assert bool(o.published)==(failure=='chart')
    terminal(t,'complete',r);assert events==[failure]


@pytest.mark.parametrize('invalid',['wrong-destination','wrong-fingerprint','wrong-request','candidate',
    'untyped-process','unstopped','no-report','wrong-exit','wrong-qualification'])
def test_invalid_actual_return_is_retained_without_measurement_or_release(validation,monkeypatch,invalid):
    o=validation;r=outcome(o)
    if invalid=='wrong-destination':r=replace(r,process=replace(r.process,destination=Path('D:/Synthetic/other')))
    elif invalid=='wrong-fingerprint':r.report['process_fingerprint']='b'*64
    elif invalid=='wrong-request':r.report['request_sha256']='b'*64
    elif invalid=='wrong-qualification':r.report['qualification']='candidate_only'
    elif invalid=='candidate':r=replace(r,status='candidate_complete')
    elif invalid=='untyped-process':r=replace(r,process=NS(**vars(r.process)))
    elif invalid=='unstopped':r=replace(r,process=replace(r.process,tree_stopped=False))
    elif invalid=='no-report':r=replace(r,report=None)
    else:r=replace(r,process=replace(r.process,exit_code=1))
    t=launch(o,monkeypatch,'execute',r);returned(t);terminal(t,'complete',r)
    assert o.d._validation_outcomes[-1]['result'] is r
    assert not o.published and o.d._report is None and o.d._needs_validation_recovery()
    assert o.d.recover_button.isEnabled() and not o.d.start_button.isEnabled()


def test_conflicting_payload_does_not_replace_actual_outcome(validation,monkeypatch):
    o=validation;r=outcome(o);t=launch(o,monkeypatch,'execute',r);returned(t)
    terminal(t,'complete',None)
    assert o.d._report is r.report and o.published[0]['outcome'] is r


def test_late_prepared_replacement_cannot_adopt_execution_return(validation,monkeypatch):
    o=validation;r=outcome(o);t=launch(o,monkeypatch,'execute',r);returned(t)
    o.d._prepared=NS(**vars(o.prepared));terminal(t,'complete',r)
    assert not o.published and o.d._needs_validation_recovery()


@pytest.mark.parametrize('change',['review','prepared','candidate'])
def test_recovery_cannot_replace_selected_review_identity(validation,monkeypatch,change):
    o=validation;r=outcome(o);t=launch(o,monkeypatch,'recover',r);value=returned(t)
    if change=='review':o.d.retained_review=(Path('D:/Synthetic/other-review'),None)
    elif change=='prepared':o.d._prepared=NS(**vars(o.prepared))
    else:o.prepared.candidate=True
    terminal(t,'complete',value)
    assert o.d._validation_outcomes[-1]['result'] is value and not o.published
    assert o.d._needs_validation_recovery() and o.d._validation_source_held
    assert not o.d.recover_button.isEnabled()  # Reopen exact source;changed selection cannot recover it.


def test_retained_entry_returns_exact_typed_review_without_file_reads(validation,monkeypatch):
    o=validation;r=outcome(o)
    p=PreparedValidation(o.prepared.plan,Path('D:/Synthetic/request'),'a'*64,o.request,
        False,o.prepared.review_path,o.prepared.review_sha256)
    o.d._prepared=None;o.d.retained_review=(p.review_path,p.review_sha256);o.d._update()
    monkeypatch.setattr(o.module,'restore_prepared',lambda path,sha:p)
    monkeypatch.setattr(o.d.service,'recover',lambda prepared:r)
    o.d.recover_button.click();t=o.tasks[-1];value=returned(t);terminal(t,'cancelled')
    assert o.d._prepared is p and o.d._report is r.report and o.published[0]['prepared'] is p
    assert o.d._validation_outcomes[-1]['result'] is value


@pytest.mark.parametrize('wrong',['path','hash','candidate','untyped'])
def test_restored_return_cannot_adopt_another_review(validation,monkeypatch,wrong):
    o=validation;r=outcome(o);path=o.prepared.review_path;sha=o.prepared.review_sha256
    p=PreparedValidation(o.prepared.plan,Path('D:/Synthetic/request'),'a'*64,o.request,
        False,path,sha)
    if wrong=='path':p=replace(p,review_path=Path('D:/Synthetic/other-review'))
    elif wrong=='hash':p=replace(p,review_sha256='b'*64)
    elif wrong=='candidate':p=replace(p,candidate=True)
    else:p=NS(**vars(p))
    o.d._prepared=None;o.d.retained_review=(path,sha);o.d._update()
    monkeypatch.setattr(o.module,'restore_prepared',lambda *a:p)
    monkeypatch.setattr(o.d.service,'recover',lambda prepared:r)
    o.d.recover_button.click();t=o.tasks[-1];value=returned(t);terminal(t,'complete',value)
    assert o.d._prepared is None and not o.published and o.d._needs_validation_recovery()
    assert o.d.recover_button.isEnabled() and o.d._validation_outcomes[-1]['result'] is value


def test_explicit_recovery_can_acknowledge_after_projection_failure(validation,monkeypatch):
    o=validation;r=outcome(o);original=o.d._set_report
    def fail(report):raise RuntimeError('Synthetic chart unavailable')
    monkeypatch.setattr(o.d,'_set_report',fail)
    t=launch(o,monkeypatch,'execute',r);returned(t);terminal(t,'complete',r)
    assert o.d._needs_validation_recovery() and len(o.published)==1
    monkeypatch.setattr(o.d,'_set_report',original);calls=[]
    monkeypatch.setattr(o.d.service,'recover',lambda p:(calls.append(p) or r))
    o.d.recover_button.click();t=o.tasks[-1];value=returned(t);terminal(t,'complete',value)
    assert calls==[o.prepared] and len(o.published)==2 and len(o.d._validation_outcomes)==2
    assert not o.d._needs_validation_recovery() and o.d._report is r.report


def test_unknown_stopped_status_does_not_release_completion(validation,monkeypatch):
    o=validation;r=replace(outcome(o),status='unknown',report=None)
    t=launch(o,monkeypatch,'execute',r);returned(t);terminal(t,'complete',r)
    o.d.accept();assert not o.finished and o.d._needs_validation_recovery()
    assert not o.d.start_button.isEnabled() and o.d.recover_button.isEnabled()


@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('held',[False,True])
def test_visible_retained_measurement_or_projection_hold(validation,monkeypatch,theme,held,guided_source_font):
    from qt_app.theme import apply_theme
    o=validation;apply_theme(o.scope.app,theme);r=outcome(o)
    if held:
        def fail(report):raise RuntimeError('Synthetic chart unavailable')
        monkeypatch.setattr(o.d,'_set_report',fail)
    t=launch(o,monkeypatch,'execute',r);returned(t);terminal(t,'failed')
    assert o.d._report is r.report and bool(o.d._needs_validation_recovery())==held
    capture(o.d,theme+'-validation-returns','02_projection_held' if held else '01_measurement_retained')
