"""Regression checks for durable, exact stopped-training restoration."""
from __future__ import annotations

from dataclasses import replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution as execution
from core import training_run_recovery as recovery
from core.training_process import (
    TrainingProcessResult,
    TrainingProcessService,
    TrainingRunJournal,
    _bytes,
)
from qt_app import training_restore_dialog as restore_ui
from qt_app import training_run_dialog as run_ui
from test_training_execution import plan as process_plan
from test_training_restore_dialog import context, restoring
from test_training_run_dialog import jobs, prepared, settle
from test_training_workflow import case as workflow_case, run as prepare_workflow


def _changed_process_journal(plan):
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    journal = TrainingRunJournal(plan.destination)
    receipt = TrainingProcessService._receipt(plan)
    retained_tip = journal.append(
        "reserved",
        {
            "plan": receipt,
            "fingerprint": hashlib.sha256(_bytes(receipt)).hexdigest(),
        },
        "",
    )
    current_tip = journal.append("starting", {"owner": "generated"}, retained_tip)
    assert current_tip != retained_tip
    return retained_tip, current_tip


def test_pre_invocation_readiness_failure_does_not_hold_workflow_shutdown(
    tmp_path, monkeypatch
):
    value = workflow_case(tmp_path, monkeypatch)
    service = value[2]
    service.readiness.process_invoked = False

    def fail_before_process(*_args, **_kwargs):
        service.readiness.process_invoked = False
        raise OSError("generated run-index publication failed")

    service.readiness.execute = fail_before_process

    with pytest.raises(OSError, match="run-index"):
        prepare_workflow(value)

    assert service.readiness.process_invoked is False
    assert service.recovery_required is False


def test_execution_restore_uses_retained_tip_and_rejects_changed_journal(
    qt_test_scope, jobs, tmp_path
):
    selected, contract = prepared(tmp_path)
    retained_tip, _current_tip = _changed_process_journal(selected)
    process_calls = []
    process = SimpleNamespace(
        recover=lambda *args: process_calls.append(args)
        or pytest.fail("a changed journal must hold before process recovery")
    )
    service = execution.TrainingExecutionService(process=process)
    dialog = run_ui.TrainingRunDialog(
        selected,
        contract,
        jobs,
        object(),
        expected_registry=contract["resources"]["registry_revision"],
        service=service,
        retained=True,
        retained_tip=retained_tip,
    )
    qt_test_scope.show(dialog, size=(940, 760))

    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)

    assert process_calls == []
    assert dialog._state == "recovery_required"
    assert "differs" in dialog.result_message.text()
    dialog.reject()


def test_readiness_restore_uses_retained_tip_and_rejects_changed_journal(
    qt_test_scope, jobs, tmp_path, monkeypatch
):
    value = context(tmp_path, kind="readiness", phase="recovery_required")
    retained_tip, _current_tip = _changed_process_journal(value.review.plan)
    record = replace(value.review.record, latest_journal_tip=retained_tip)
    value = replace(value, review=replace(value.review, record=record))
    process_calls = []
    process = SimpleNamespace(
        recover=lambda *args: process_calls.append(args)
        or pytest.fail("a changed journal must hold before process recovery")
    )
    monkeypatch.setattr(restore_ui, "TrainingProcessService", lambda: process)
    dialog, _probe = restoring(qt_test_scope, jobs, value, monkeypatch)
    settle(qt_test_scope, lambda: dialog._task is None)

    dialog.recover_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)

    assert process_calls == []
    assert "differs" in dialog.message.text()
    dialog.reject()


def test_stopped_recovery_without_checkpoint_journal_keeps_result_reviewable(
    tmp_path, monkeypatch
):
    selected = process_plan(tmp_path)
    contract = {"continuation": {"contract": {}}}
    stopped = TrainingProcessResult(
        "failed",
        selected.destination,
        "Generated trainer stopped before its first checkpoint.",
        2,
        True,
        "c" * 64,
    )
    monkeypatch.setattr(recovery, "recover_plan_process", lambda *_: stopped)
    monkeypatch.setattr(
        execution.continuation,
        "anchor_stopped",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            FileNotFoundError("generated checkpoint journal absent")
        ),
    )

    observed, anchor, choices = execution.TrainingExecutionService(
        process=object()
    ).recover(selected, contract, "b" * 64)

    assert observed is stopped
    assert observed.tree_stopped is True
    assert (anchor, choices) == ("", ())


@pytest.mark.parametrize("index_updated", (True, False))
def test_recovery_updates_index_without_revoking_proven_stop(
    tmp_path, monkeypatch, index_updated
):
    selected = process_plan(tmp_path)
    contract = {"continuation": {"contract": {}}}
    stopped = TrainingProcessResult(
        "interrupted",
        selected.destination,
        "Generated stopped process.",
        None,
        True,
        "c" * 64,
    )
    choices = ({"sequence": 0, "step": 1},)
    run_index = object()
    updates = []
    monkeypatch.setattr(recovery, "recover_plan_process", lambda *_: stopped)
    monkeypatch.setattr(
        execution.continuation, "anchor_stopped", lambda *_args, **_kwargs: "d" * 64
    )
    monkeypatch.setattr(execution, "recovery_choices", lambda *_args, **_kwargs: choices)

    def note(index, plan, phase, tip=""):
        updates.append((index, plan, phase, tip))
        return index_updated

    monkeypatch.setattr(recovery, "note_outcome", note)
    observed, anchor, retained = execution.TrainingExecutionService(
        process=object(), run_index=run_index
    ).recover(selected, contract, "b" * 64)

    assert updates == [(run_index, selected, "interrupted", stopped.journal_tip)]
    assert observed.status == stopped.status
    assert observed.destination == stopped.destination
    assert observed.tree_stopped is True
    assert observed.journal_tip == stopped.journal_tip
    assert (anchor, retained) == ("d" * 64, choices)


def test_execution_preflight_failure_does_not_hold_shutdown(qt_test_scope, jobs, tmp_path, monkeypatch):
    selected, contract = prepared(tmp_path)
    monkeypatch.setattr(execution, 'validate_execution_contract', lambda *_: None)
    def failed_snapshot():
        raise OSError('Generated registry read failed before process invocation')
    registry = SimpleNamespace(snapshot=failed_snapshot)
    process = SimpleNamespace(execute=lambda *_args, **_kwargs: pytest.fail('Preflight started a process'))
    dialog = run_ui.TrainingRunDialog(selected, contract, jobs, registry,
        expected_registry=contract['resources']['registry_revision'],
        service=execution.TrainingExecutionService(process=process))
    qt_test_scope.show(dialog, size=(940, 760))
    dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._state == 'failed'
    assert not dialog._process_invoked.is_set()
    assert not selected.destination.exists()
    dialog.reject()
    assert not dialog.isVisible()

@pytest.mark.parametrize('fault', ['root', 'pending'])
def test_native_owner_preflight_failure_does_not_hold_run_dialog(qt_test_scope, jobs, tmp_path, monkeypatch, fault):
    from core import training_process as owner
    selected, contract = prepared(tmp_path)
    monkeypatch.setattr(execution, 'validate_execution_contract', lambda *_: None)
    registry = SimpleNamespace(snapshot=lambda: ({}, contract['resources']['registry_revision']))
    selected = replace(selected, root_identity=owner._directory(selected.root))
    native = owner.TrainingProcessService()
    monkeypatch.setattr(native, '_execute_owned', lambda *_: pytest.fail('Native ownership started'))
    if fault == 'root':
        original = owner._directory
        monkeypatch.setattr(owner, '_directory', lambda path: (9, 9) if Path(path) == Path(selected.root) else original(path))
    else:
        (Path(selected.root) / owner.PENDING_NAME).write_bytes(b'generated retained prior owner')
    dialog = run_ui.TrainingRunDialog(selected, contract, jobs, registry,
        expected_registry=contract['resources']['registry_revision'],
        service=execution.TrainingExecutionService(process=native))
    qt_test_scope.show(dialog, size=(940, 760))
    dialog.start_button.click()
    settle(qt_test_scope, lambda: dialog._task is None)
    assert dialog._state == 'failed' and not dialog._process_invoked.is_set()
    assert not selected.destination.exists() and not native._held
    assert not [job for job in jobs.active() if job.resource == 'gpu']
    dialog.reject()
    assert not dialog.isVisible()


def test_native_owner_observation_precedes_unknown_owner_failure(jobs, tmp_path, monkeypatch):
    from core import training_process as owner
    selected = process_plan(tmp_path)
    native = owner.TrainingProcessService()
    observed = []
    def unexpected(*_):
        assert observed == [True]
        raise RuntimeError('generated unexpected owner failure')
    monkeypatch.setattr(native, '_execute_owned', unexpected)
    with pytest.raises(RuntimeError, match='unexpected owner'):
        native.execute(selected, selected.fingerprint, jobs,
            invocation_observer=lambda: observed.append(True))
    assert observed == [True] and selected.run_id in native._held
    assert [job for job in jobs.active() if job.resource == 'gpu']
    # This injected owner never created native code; release its test-only slot.
    held_jobs, job_id, _ = native._held.pop(selected.run_id)
    held_jobs.release(job_id, state='failed')
