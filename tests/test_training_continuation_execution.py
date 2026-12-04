"""Synthetic checkpoint-journal publication and stopped-process anchoring."""
from __future__ import annotations

import hashlib
import json

import pytest

from core import training_checkpoint as checkpoint
from core import training_continuation_execution as execution
from core.training_process import (
    ProcessInput,
    TrainingProcessPlan,
    TrainingProcessService,
    TrainingRunJournal,
    _bytes,
    _directory,
)
from test_training_continuation_hooks import fixture_contract


class StoppedBackend:
    active = False

    @classmethod
    def active_named(cls, _name):
        return cls.active


def synthetic_plan(tmp_path):
    root = tmp_path / "runs"
    root.mkdir()
    executable = tmp_path / "synthetic-worker.bin"
    executable.write_bytes(b"synthetic process input")
    plan = TrainingProcessPlan(
        "1" * 32,
        str(root),
        _directory(root),
        "generated-run",
        (str(executable),),
        (ProcessInput.capture(executable),),
        "2" * 64,
    )
    plan.validate()
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    journal = TrainingRunJournal(plan.destination)
    receipt = TrainingProcessService._receipt(plan)
    tip = journal.append(
        "reserved",
        {
            "plan": receipt,
            "fingerprint": hashlib.sha256(_bytes(receipt)).hexdigest(),
        },
        "",
    )
    return plan, journal, tip


def terminal_tip(journal, tip, status):
    if status == "exited_unverified":
        tip = journal.append("starting", {"owner": "synthetic"}, tip)
        tip = journal.append("running", {"pid": 1}, tip)
    return journal.append(
        status,
        {"tree_stopped": True, "outputs_verified": False},
        tip,
    )


def checkpoint_prefix(plan, contract, count=1):
    journal = execution.CheckpointJournal(
        plan.destination,
        checkpoint.binding_for(plan),
        contract,
        create=True,
    )
    tip = execution.digest(journal.header)
    for sequence in range(count):
        step = sequence + 1
        epoch = 1 if step <= 2 else 2
        proof = {
            "checkpoint_receipt_sha256": execution.digest(["checkpoint", step]),
            "continuation_receipt_sha256": execution.digest(["continuation", step]),
        }
        state = {role: execution.digest([role, step]) for role in execution.STATE_ROLES}
        tip = journal.append(
            f"training-step{step:08d}-state",
            step,
            epoch,
            proof,
            state,
            sequence,
            tip,
        )
    return journal, tip


@pytest.mark.parametrize(
    "status",
    ("exited_unverified", "failed", "cancelled", "interrupted"),
)
def test_anchor_publishes_valid_prefix_for_every_stopped_outcome(tmp_path, status):
    plan, process_journal, tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    checkpoint_prefix(plan, contract)
    tip = terminal_tip(process_journal, tip, status)
    service = TrainingProcessService(backend=StoppedBackend)

    anchor_sha256 = execution.anchor_stopped(
        plan,
        tip,
        contract,
        process_service=service,
    )

    anchored = execution.anchored_checkpoint(
        str(plan.destination),
        checkpoint.binding_for(plan),
        contract,
        anchor_sha256,
        0,
    )
    anchor = json.loads((plan.destination / "checkpoint-anchor.json").read_bytes())
    assert anchored["step"] == 1
    assert anchor["process_state"] == status
    assert anchor["process_tip"] == tip
    assert anchor["tail_held"] is False


@pytest.mark.parametrize("tail", ("torn", "unknown", "beyond_capacity", "oversized"))
def test_anchor_retains_earlier_prefix_and_holds_unpublished_tail(tmp_path, tail):
    plan, process_journal, tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    journal, _ = checkpoint_prefix(plan, contract)
    if tail == "torn":
        (journal.folder / "0001.json").write_bytes(b"{")
    elif tail == "unknown":
        (journal.folder / "unexpected.member").write_bytes(b"held")
    elif tail == "beyond_capacity":
        (journal.folder / f"{execution.MAX_SAVES:04d}.json").write_bytes(b"held")
    else:
        (journal.folder / "0001.json").write_bytes(b"x" * 8193)
    tip = terminal_tip(process_journal, tip, "failed")

    anchor_sha256 = execution.anchor_stopped(
        plan,
        tip,
        contract,
        process_service=TrainingProcessService(backend=StoppedBackend),
    )

    anchor = json.loads((plan.destination / "checkpoint-anchor.json").read_bytes())
    assert anchor["tail_held"] is True
    assert [entry["step"] for entry in anchor["entries"]] == [1]
    assert execution.anchored_checkpoint(
        str(plan.destination),
        checkpoint.binding_for(plan),
        contract,
        anchor_sha256,
        0,
    )["step"] == 1


def test_stale_process_tip_and_active_process_never_publish_anchor(tmp_path):
    plan, process_journal, tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    checkpoint_prefix(plan, contract)
    tip = process_journal.append("starting", {"owner": "synthetic"}, tip)
    tip = process_journal.append("running", {"pid": 1}, tip)
    service = TrainingProcessService(backend=StoppedBackend)

    with pytest.raises(checkpoint.CheckpointError):
        execution.anchor_stopped(plan, "0" * 64, contract, process_service=service)
    assert not (plan.destination / "checkpoint-anchor.json").exists()

    StoppedBackend.active = True
    try:
        with pytest.raises(checkpoint.CheckpointError):
            execution.anchor_stopped(plan, tip, contract, process_service=service)
    finally:
        StoppedBackend.active = False
    assert not (plan.destination / "checkpoint-anchor.json").exists()


def test_anchor_write_crash_retries_same_bytes_without_overwrite(tmp_path, monkeypatch):
    plan, process_journal, tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    checkpoint_prefix(plan, contract)
    tip = terminal_tip(process_journal, tip, "failed")
    service = TrainingProcessService(backend=StoppedBackend)
    original = execution._write_new

    def crash_after_write(path, raw):
        original(path, raw)
        if path.name == "checkpoint-anchor.json":
            raise OSError("synthetic controller crash")

    monkeypatch.setattr(execution, "_write_new", crash_after_write)
    with pytest.raises(checkpoint.CheckpointError):
        execution.anchor_stopped(plan, tip, contract, process_service=service)
    path = plan.destination / "checkpoint-anchor.json"
    before = path.read_bytes()
    monkeypatch.setattr(
        execution,
        "_write_new",
        lambda *_args, **_kwargs: pytest.fail("retry must not overwrite the anchor"),
    )

    anchor_sha256 = execution.anchor_stopped(plan, tip, contract, process_service=service)

    assert path.read_bytes() == before
    assert anchor_sha256 == hashlib.sha256(before).hexdigest()


def test_interrupted_recovery_retry_accepts_original_process_tip(tmp_path):
    plan, _process_journal, running_tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    checkpoint_prefix(plan, contract)
    service = TrainingProcessService(backend=StoppedBackend)

    first = execution.anchor_stopped(
        plan,
        running_tip,
        contract,
        process_service=service,
    )
    path = plan.destination / "checkpoint-anchor.json"
    before = path.read_bytes()
    second = execution.anchor_stopped(
        plan,
        running_tip,
        contract,
        process_service=service,
    )

    rows, current_tip = TrainingRunJournal(plan.destination).read()
    anchor = json.loads(before)
    assert rows[-1]["state"] == "interrupted"
    assert rows[-1]["previous"] == running_tip
    assert current_tip == anchor["process_tip"]
    assert first == second == hashlib.sha256(before).hexdigest()
    assert path.read_bytes() == before


@pytest.mark.parametrize("fault", ("name", "step", "epoch", "proof", "state"))
def test_malformed_append_never_writes_a_record(tmp_path, fault):
    plan, _process_journal, _tip = synthetic_plan(tmp_path)
    contract = fixture_contract(tmp_path)
    journal = execution.CheckpointJournal(
        plan.destination,
        checkpoint.binding_for(plan),
        contract,
        create=True,
    )
    name, step, epoch = "training-step00000001-state", 1, 1
    proof = {
        "checkpoint_receipt_sha256": "3" * 64,
        "continuation_receipt_sha256": "4" * 64,
    }
    state = {role: "5" * 64 for role in execution.STATE_ROLES}
    if fault == "name":
        name = "../foreign-state"
    elif fault == "step":
        step = 0
    elif fault == "epoch":
        epoch = 2
    elif fault == "proof":
        proof.pop("continuation_receipt_sha256")
    else:
        state.pop(next(iter(execution.STATE_ROLES)))

    with pytest.raises(checkpoint.CheckpointError):
        journal.append(
            name,
            step,
            epoch,
            proof,
            state,
            0,
            execution.digest(journal.header),
        )

    assert not (journal.folder / "0000.json").exists()
