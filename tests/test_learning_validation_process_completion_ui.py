"""Unresolved process metadata refuses completion;no process is ever executed."""
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.training_process import TrainingProcessResult
from core.training_validation import TrainingValidationOutcome
from test_learning_validation_preparation_ui import validation,capture,guided_source_font


def finish(o,route):
    if route=='reject':o.d.reject()
    elif route=='accept':o.d.accept()
    elif route=='done':o.d.done(77)
    elif route=='close':o.d.close()
    elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
    else:QTest.mouseClick(o.d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close),Qt.LeftButton)


@pytest.mark.parametrize('state',['no-outcome','recovery-required'])
@pytest.mark.parametrize('route',['reject','accept','done','close','escape','button'])
def test_idle_unresolved_process_cannot_deliver_any_result(validation,state,route):
    o=validation;o.d._prepared=o.prepared;o.d._ever_started=True
    o.d._last_outcome_seen=state=='recovery-required'
    o.d._phase='running' if state=='no-outcome' else 'recovery_required';o.d._update()
    finish(o,route)
    assert o.d.isVisible() and not o.finished and not o.calls and not o.tasks
    assert o.d.recover_button.isEnabled() and not o.d.start_button.isEnabled()


def test_readiness_phase_cannot_erase_owned_recovery_hold(validation):
    o=validation;o.d._prepared=o.prepared;o.d._ever_started=True
    process=TrainingProcessResult('recovery_required',o.prepared.plan.destination,'',None,False,'e'*64)
    o.d._accept_outcome(TrainingValidationOutcome('recovery_required','Synthetic process remains owned',process))
    o.d._phase='checked';o.d._update();o.d.accept()
    assert o.d._validation_process_recovery_held and not o.finished
    assert not o.d.check_button.isEnabled() and o.d.recover_button.isEnabled()


def test_only_valid_stopped_outcome_clears_recovery_hold(validation):
    o=validation;o.d._prepared=o.prepared;o.d._ever_started=True;o.d._validation_process_recovery_held=True
    wrong=TrainingProcessResult('cancelled',Path('D:/Synthetic/other'),'',0,True,'e'*64)
    with pytest.raises(ValueError):o.d._accept_outcome(TrainingValidationOutcome('cancelled','Wrong process',wrong))
    assert o.d._validation_process_recovery_held
    right=TrainingProcessResult('cancelled',o.prepared.plan.destination,'',0,True,'e'*64)
    o.d._accept_outcome(TrainingValidationOutcome('cancelled','Synthetic stopped process',right))
    assert not o.d._needs_validation_recovery()
    o.d.accept();assert o.finished==[1]


@pytest.mark.parametrize('qualified',[False,True])
def test_original_readiness_callback_stays_nonexecuting(validation,monkeypatch,qualified):
    from types import SimpleNamespace as NS
    o=validation;o.d._request=None;o.d._phase='new';o.d._update()
    monkeypatch.setattr(o.d,'_source_request',lambda job:o.request)
    monkeypatch.setattr(o.module,'qualified_profile',lambda:{} if qualified else None)
    monkeypatch.setattr(o.module,'_qualification_matches_request',lambda *a:None)
    o.d.check_button.click();t=o.tasks[-1];value=t.work(NS(cancel_requested=False));t.signals.complete.emit(value)
    assert o.d._phase==('checked' if qualified else 'unqualified')
    assert o.d.prepare_button.isEnabled()==qualified and not o.calls and not o.published
    assert not o.d._validation_outcomes and not o.d.start_button.isEnabled()


def test_original_execute_callback_and_fingerprint_remain_exact(validation,monkeypatch):
    from types import SimpleNamespace as NS
    o=validation;o.d._prepared=o.prepared;o.d._phase='prepared';o.d._update();executed=[]
    process=TrainingProcessResult('cancelled',o.prepared.plan.destination,'',0,True,'e'*64)
    outcome=TrainingValidationOutcome('cancelled','Synthetic stopped outcome',process)
    def execute(*a,**kw):executed.append((a,kw));return outcome
    monkeypatch.setattr(o.d.service,'execute',execute)
    o.d.start_button.click();t=o.tasks[-1];value=t.work(NS(cancel_requested=False));t.signals.complete.emit(value)
    args,kw=executed[0]
    assert args==(o.prepared,o.d.jobs) and kw['confirmed_fingerprint']==o.prepared.plan.fingerprint
    assert not kw['should_cancel']() and o.d._last_outcome_seen and not o.d._needs_validation_recovery()
    assert o.published==[{'prepared':o.prepared,'outcome':outcome,'registered':False}]


def test_original_explicit_recovery_callback_remains_available(validation,monkeypatch):
    from types import SimpleNamespace as NS
    o=validation;o.d._prepared=o.prepared;o.d._phase='recovery_required'
    o.d._ever_started=True;o.d._validation_process_recovery_held=True;o.d._update();recovered=[]
    process=TrainingProcessResult('cancelled',o.prepared.plan.destination,'',0,True,'e'*64)
    outcome=TrainingValidationOutcome('cancelled','Synthetic recovery metadata',process)
    monkeypatch.setattr(o.d.service,'recover',lambda p:(recovered.append(p) or outcome))
    o.d.recover_button.click();t=o.tasks[-1];value=t.work(NS(cancel_requested=False));t.signals.complete.emit(value)
    assert recovered==[o.prepared] and not o.d._needs_validation_recovery()
    o.d.reject();assert o.finished==[0]


def test_complete_label_is_not_a_stopped_process_proof(validation):
    o=validation;o.d._prepared=o.prepared;o.d._ever_started=True
    for stopped in (False,None,'unverified',1):
        process=TrainingProcessResult('recovery_required',o.prepared.plan.destination,'',None,stopped,'e'*64)
        with pytest.raises(ValueError):
            o.d._accept_outcome(TrainingValidationOutcome('complete','Synthetic process still not stopped',process))
        o.d._update();o.d.accept()
        assert o.d._needs_validation_recovery() and not o.finished and o.d.recover_button.isEnabled()


def test_uncertain_execute_admission_cannot_become_idle_close_permission(validation):
    o=validation;o.d._prepared=o.prepared;o.d._phase='prepared';o.d._update()
    def fail(task):raise RuntimeError('Synthetic execute admission unknown')
    o.Task.on_start=fail;o.d.start_button.click();t=o.tasks[-1]
    assert o.d._task is t and o.d._validation_admission_unconfirmed
    t.signals.cancelled.emit();o.d.accept()
    assert o.d._task is None and not o.finished and o.d._needs_validation_recovery()
    assert o.d.recover_button.isEnabled()


@pytest.mark.parametrize('theme',['light','dark'])
def test_visible_idle_process_hold_keeps_explicit_recovery(validation,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=validation;apply_theme(o.scope.app,theme);o.d._prepared=o.prepared
    o.d._ever_started=True;o.d._last_outcome_seen=False;o.d._phase='running';o.d._update()
    o.d.reject();assert not o.finished and o.d.recover_button.isEnabled()
    capture(o.d,theme+'-validation-process-hold','01_outcome_unknown')
