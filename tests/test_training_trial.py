from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution as execution
from core import training_trial as trial
from core.training_process import ProcessInput, TrainingProcessPlan, TrainingProcessResult, _bytes, _directory
from core.training_progress import TrainingProgressWriter


REGISTRY = "a" * 64


def selected(tmp_path, *, steps=20):
    contract = {"resources": {"registry_revision": REGISTRY},
                "result_binding": {"expected_final_step": steps},
                "continuation": {"contract": {}}}
    executable = tmp_path / "synthetic-python.exe"
    executable.write_bytes(b"fixture only")
    plan = TrainingProcessPlan("f" * 32, str(tmp_path), _directory(tmp_path), "trial-run",
        (str(executable), "-I"), (ProcessInput.capture(executable),),
        hashlib.sha256(_bytes(contract)).hexdigest())
    return plan, contract


def test_trial_intent_is_exact_bounded_and_no_clobber(tmp_path):
    plan, contract = selected(tmp_path)
    limits = trial.TrainingTrialLimits(3, 60)
    tip = trial.retain_intent(plan, contract, limits)
    assert len(tip) == 64 and trial.load_intent(plan, contract) == limits
    assert trial.retain_intent(plan, contract, limits) == tip
    with pytest.raises(trial.TrainingTrialError):
        trial.retain_intent(plan, contract, trial.TrainingTrialLimits(4, 60))
    for invalid in (trial.TrainingTrialLimits(1, 60), trial.TrainingTrialLimits(20, 60),
                    trial.TrainingTrialLimits(3, 59), trial.TrainingTrialLimits(3, 1201)):
        with pytest.raises(trial.TrainingTrialError): invalid.validate(20)
    path = tmp_path / (plan.name + trial.INTENT_SUFFIX)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(trial.TrainingTrialError): trial.load_intent(plan, contract)


class SyntheticProcess:
    reports_process_invocation = True

    def __init__(self, clock, *, limit="step"):
        self.clock = clock
        self.limit = limit
        self.cancel_seen = False

    def execute(self, plan, fingerprint, jobs, *, should_cancel, running_observer,
                invocation_observer):
        del fingerprint, jobs, running_observer
        invocation_observer()
        work = plan.destination / "work"
        work.mkdir(parents=True)
        writer = TrainingProgressWriter(work, plan.fingerprint, plan.preview_fingerprint,
                                        20, clock=lambda: self.clock[0])
        writer.publish("starting", 0, 0)
        self.clock[0] = 2
        assert not should_cancel()
        if self.limit == "step":
            writer.publish("running", 1, 1, loss=.8)
            self.clock[0] = 4
            assert not should_cancel()
            writer.publish("running", 3, 1, loss=.4)
            self.clock[0] = 6
        else:
            self.clock[0] = 62
        self.cancel_seen = should_cancel()
        return TrainingProcessResult("cancelled" if self.cancel_seen else "exited_unverified",
            plan.destination, "Synthetic stopped process", None, True, "b" * 64)


@pytest.mark.parametrize("stop,reason", [("step", "step_limit"), ("elapsed", "elapsed_limit")])
def test_measured_trial_uses_existing_cancel_owner_and_never_registers(tmp_path, monkeypatch, stop, reason):
    plan, contract = selected(tmp_path)
    monkeypatch.setattr(execution, "validate_execution_contract", lambda *_: None)
    monkeypatch.setattr(execution.continuation, "anchor_stopped", lambda *a, **k: "c" * 64)
    monkeypatch.setattr(execution, "recovery_choices", lambda *a, **k: ())
    clock = [1.0]
    process = SyntheticProcess(clock, limit=stop)
    result_calls = []
    results = SimpleNamespace(anchor_stopped_result=lambda *a, **k: result_calls.append("anchor"),
        verify=lambda *a, **k: result_calls.append("verify"),
        register=lambda *a, **k: result_calls.append("register"))
    registry = SimpleNamespace(snapshot=lambda: ({}, REGISTRY), path=tmp_path / "registry.json")
    service = execution.TrainingExecutionService(process=process, results=results,
                                                  clock=lambda: clock[0])
    callbacks = []
    outcome = service.execute(plan, contract, plan.fingerprint, object(), registry,
        expected_registry=REGISTRY, metrics_callback=lambda data, error: callbacks.append((data, error)),
        trial=trial.TrainingTrialLimits(3, 60))
    assert process.cancel_seen and outcome.status == "trial_stopped"
    assert outcome.trial.stop_reason == reason and not result_calls
    assert outcome.resource_id == "" and outcome.verified is None
    assert outcome.process.tree_stopped and outcome.trial.process_journal_tip == "b" * 64
    assert trial.load_receipt(plan, contract) == outcome.trial
    assert service.metrics(plan, contract) == outcome.metrics
    assert callbacks and not outcome.metrics_error
    if stop == "step":
        assert outcome.trial.measured_steps == 2
        assert outcome.trial.seconds_per_step == 1.0
        assert outcome.metrics.observed_gaps
    else:
        assert outcome.trial.measured_steps == 0
        assert outcome.trial.seconds_per_step is None


def test_trial_receipt_refuses_live_owner_and_tamper(tmp_path):
    plan, contract = selected(tmp_path)
    limits = trial.TrainingTrialLimits(3, 60)
    trial.retain_intent(plan, contract, limits)
    plan.destination.mkdir()
    live = TrainingProcessResult("stopping", plan.destination, "Synthetic live", None, False, "b" * 64)
    with pytest.raises(trial.TrainingTrialError):
        trial.retain_receipt(plan, contract, limits, live, status="trial_stopped",
                             stop_reason="step_limit", metrics=None)
    assert not (plan.destination / trial.RECEIPT_NAME).exists()
    stopped = TrainingProcessResult("cancelled", plan.destination, "Synthetic stopped", None, True, "b" * 64)
    receipt = trial.retain_receipt(plan, contract, limits, stopped, status="trial_cancelled",
                                   stop_reason="user_cancel", metrics=None)
    assert trial.load_receipt(plan, contract) == receipt
    assert trial.receipt_matches_process(receipt, stopped)
    assert not trial.receipt_matches_process(receipt, TrainingProcessResult(
        "failed", plan.destination, "Synthetic mismatch", 2, True, "b" * 64))
    path = plan.destination / trial.RECEIPT_NAME
    payload = json.loads(path.read_bytes())
    payload["observed_step"] = 19
    path.write_bytes(_bytes(payload))
    with pytest.raises(trial.TrainingTrialError):
        trial.retain_receipt(plan, contract, limits, stopped, status="trial_cancelled",
                             stop_reason="user_cancel", metrics=None)


@pytest.mark.parametrize("process_status,exit_code,wanted", [
    ("failed", 2, "trial_failed"),
    ("interrupted", None, "trial_interrupted"),
    ("exited_unverified", 0, "trial_ended_before_limit"),
])
def test_failed_interrupted_or_early_exit_trial_never_verifies_model(
        tmp_path, monkeypatch, process_status, exit_code, wanted):
    plan, contract = selected(tmp_path)
    monkeypatch.setattr(execution, "validate_execution_contract", lambda *_: None)
    monkeypatch.setattr(execution.continuation, "anchor_stopped", lambda *a, **k: "c" * 64)
    monkeypatch.setattr(execution, "recovery_choices", lambda *a, **k: ())
    monkeypatch.setattr(execution, "observed_failure", lambda *a: "out_of_memory")

    class Process:
        reports_process_invocation = True

        def execute(self, selected_plan, fingerprint, jobs, *, should_cancel,
                    running_observer, invocation_observer):
            del fingerprint, jobs, should_cancel, running_observer
            invocation_observer()
            selected_plan.destination.mkdir()
            return TrainingProcessResult(process_status, selected_plan.destination,
                "Synthetic stopped process", exit_code, True, "b" * 64)

    calls = []
    results = SimpleNamespace(anchor_stopped_result=lambda *a, **k: calls.append("anchor"),
        verify=lambda *a, **k: calls.append("verify"),
        register=lambda *a, **k: calls.append("register"))
    registry = SimpleNamespace(snapshot=lambda: ({}, REGISTRY), path=tmp_path / "registry.json")
    result = execution.TrainingExecutionService(process=Process(), results=results).execute(
        plan, contract, plan.fingerprint, object(), registry, expected_registry=REGISTRY,
        trial=trial.TrainingTrialLimits(3, 60))
    assert result.status == wanted and not calls
    assert result.verified is None and result.resource_id == ""
    assert result.trial.failure_code == ("out_of_memory" if process_status == "failed" else "")
    assert trial.load_receipt(plan, contract) == result.trial
