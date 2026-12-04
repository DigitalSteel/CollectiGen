"""Registry continuity regressions for exact retained SDXL checkpoints."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import pytest

from core import training_checkpoint as checkpoint
from core import training_continuation_execution as continuation
from core import training_execution_plan as execution_plan
from core import training_execution_preparation as preparation
from core import training_execution_selection as selection
from core.model_resource_registry import inspect_model_resource
from core.training_process import _bytes
from test_model_resource_registry import model_file, register
from test_training_checkpoint import BINDING
from test_training_execution_selection import _case, _select


def _advance_registry(value, tmp_path, kind):
    target = model_file(tmp_path / f"{kind}.safetensors", payload=(kind.encode("utf-8") * 4)[:16])
    if kind == "completed-output":
        value["registry"].register_training_result(
            inspect_model_resource(target), package_path=value["package"].destination,
            expected_package_fingerprint=value["package"].package_fingerprint,
            expected_registry=value["registry_revision"],
            parent_ids=(value["selection"].base.resource_id,), trainer_id="synthetic-trainer",
            trainer_version="synthetic-version", settings={"optimizer_steps": 1},
            role="lora", family="SDXL")
    else:
        register(value["registry"], target)
    _, revision = value["registry"].snapshot()
    assert revision != value["registry_revision"]
    value["selection"] = replace(value["selection"], registry_revision=revision)
    value["registry_revision"] = revision
    return revision


@pytest.mark.parametrize("addition", ["unrelated", "completed-output"])
def test_resume_selection_preserves_historical_contract_after_registry_addition(
        tmp_path, monkeypatch, addition):
    value = _case(tmp_path, monkeypatch)
    first = _select(value, save_every_n_steps=1)
    historical = first.resolved["prerequisite"]["selection"]["registry_revision"]
    current = _advance_registry(value, tmp_path, addition)

    resumed = _select(value, save_every_n_steps=1, resume_contract=first.resolved)

    assert resumed.resolved == first.resolved
    assert resumed.resolved["prerequisite"]["selection"]["registry_revision"] == historical
    assert historical != current
    assert resumed.schedule["mode"] == "resume"


def _previous_checkpoint(root, resolved):
    destination = root / "retained-run"
    work = destination / "work"
    work.mkdir(parents=True)
    name = "training-step00000001-state"
    folder = work / name
    folder.mkdir()
    for member in checkpoint.FILES:
        (folder / member).write_bytes(("generated-" + member).encode("utf-8"))
    receipt = work / (name + ".collectigen.json")
    continuation_receipt = receipt.with_suffix(".continuation.json")
    save_returned = receipt.with_suffix(".save-returned.json")
    receipt.write_bytes(_bytes({"kind": "synthetic-checkpoint-receipt"}))
    continuation_receipt.write_bytes(_bytes({"kind": "synthetic-continuation-receipt"}))
    save_returned.write_bytes(_bytes({"kind": "synthetic-save-returned"}))
    proof = {
        "checkpoint_receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
        "continuation_receipt_sha256": hashlib.sha256(continuation_receipt.read_bytes()).hexdigest(),
    }
    journal = continuation.CheckpointJournal(destination, BINDING, resolved, create=True)
    previous_tip = continuation.digest(journal.header)
    state = {role: continuation.digest([role, 1]) for role in continuation.STATE_ROLES}
    tip = journal.append(name, 1, 1, proof, state, 0, previous_tip)
    anchor = {"schema_version": 1, "profile": continuation.PROFILE, "binding": BINDING,
        "contract_sha256": continuation.digest(resolved), "process_tip": "f" * 64,
        "process_state": "exited_unverified",
        "entries": [{"sequence": 0, "name": name, "step": 1, "epoch": 1, "tip": tip}],
        "tail_held": False, "resume_ready": False}
    anchor_path = destination / "checkpoint-anchor.json"
    anchor_path.write_bytes(_bytes(anchor))
    return {"destination": str(destination), "binding": deepcopy(BINDING),
        "anchor_sha256": hashlib.sha256(anchor_path.read_bytes()).hexdigest(),
        "sequence": 0, "name": name, "step": 1, "epoch": 1, **proof}


def test_resume_preparation_binds_current_registry_outside_historical_continuation(
        tmp_path, monkeypatch):
    value = _case(tmp_path, monkeypatch)
    first = _select(value, save_every_n_steps=1)
    historical = first.resolved["prerequisite"]["selection"]["registry_revision"]
    current = _advance_registry(value, tmp_path, "completed-output")
    joined = _select(value, save_every_n_steps=1, resume_contract=first.resolved)
    previous = _previous_checkpoint(tmp_path / "checkpoint", first.resolved)
    # Checkpoint payload semantics have their own frozen-source suite. This test
    # keeps the real anchor/journal/input binding and isolates registry lineage.
    monkeypatch.setattr(execution_plan.resume_contract, "inspect_checkpoint",
                        lambda *_args, **_kwargs: {})

    result = preparation.TrainingExecutionPreparationService().prepare(
        value["package"], value["registry"], value["recipe"], value["selection"],
        joined.admission, joined.resolved, value["environment"], joined.device_observation,
        value["preparation"], value["run_root"], value["run_name"],
        tensor_specs=value["tensor_specs"], previous=previous, expected_registry=current)

    assert result.contract["continuation"]["contract"] == first.resolved
    assert result.contract["continuation"]["contract"]["prerequisite"]["selection"][
        "registry_revision"] == historical
    assert result.contract["resources"]["registry_revision"] == current != historical
    receipt_paths = {row["purpose"]: Path(row["path"])
                     for row in result.contract["process"]["inputs"]}
    selected_model = json.loads(receipt_paths["selected_model_receipt"].read_bytes())
    eligibility = json.loads(receipt_paths["eligibility_receipt"].read_bytes())
    assert selected_model["registry_revision"] == current
    assert eligibility["registry_revision"] == current


def test_resume_still_rejects_stale_current_selection_and_changed_contract(
        tmp_path, monkeypatch):
    value = _case(tmp_path, monkeypatch)
    first = _select(value, save_every_n_steps=1)
    stale_selection = value["selection"]
    current = _advance_registry(value, tmp_path, "unrelated")

    with pytest.raises((selection.TrainingExecutionSelectionError, ValueError),
                       match="registry_changed"):
        _select(value, selection=stale_selection, registry_revision=current,
                save_every_n_steps=1, resume_contract=first.resolved)

    settings = deepcopy(first.resolved["settings"])
    settings["seed"] += 1
    changed = continuation.resolved_contract(
        first.resolved["prerequisite"], settings, first.resolved["epoch_batches"],
        first.resolved["dataset_order_sha256"], first.resolved["prepared_source"])
    with pytest.raises(selection.TrainingExecutionSelectionError,
                       match="resume_contract_changed"):
        _select(value, save_every_n_steps=1, resume_contract=changed)
