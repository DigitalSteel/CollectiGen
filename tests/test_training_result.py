"""Synthetic managed-result verification without launching a trainer or GPU."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import model_resource_registry as registry_module
from core import training_checkpoint as checkpoint
from core import training_continuation as continuation
from core import training_continuation_execution as execution
from core import training_result as result
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.training_package import MANIFEST_NAME
from core.training_process import (
    ProcessInput,
    TrainingProcessPlan,
    TrainingProcessResult,
    TrainingProcessService,
    TrainingRunJournal,
    _bytes,
    _directory,
)
from core.training_verification import PHASES, verified_receipt_hashes
from test_model_resource_registry import model_file, training_package
from test_training_continuation_hooks import fixture_contract


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _safetensors(path: Path, specs: dict, metadata: dict) -> Path:
    header, payload, cursor = {}, bytearray(), 0
    sizes = {"F16": 2, "BF16": 2, "F32": 4}
    for index, (name, spec) in enumerate(specs.items()):
        count = 1
        for size in spec["shape"]:
            count *= size
        size = count * sizes[spec["dtype"]]
        header[name] = {"dtype": spec["dtype"], "shape": spec["shape"], "data_offsets": [cursor, cursor + size]}
        payload.extend(bytes([(index + 1) % 251]) * size)
        cursor += size
    header["__metadata__"] = metadata
    raw_header = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.write_bytes(len(raw_header).to_bytes(8, "little") + raw_header + payload)
    return path


def _verification_receipts(plan):
    for index, phase in enumerate(PHASES):
        nonce = f"{index + 1:032x}"
        request = {
            "schema_version": 1,
            "nonce": nonce,
            "phase": phase,
            "process_fingerprint": plan.fingerprint,
            "inputs": [asdict(item) for item in plan.inputs],
            "inventories": [asdict(item) for item in plan.inventories],
        }
        receipt = {
            "schema_version": 1,
            "nonce": nonce,
            "phase": phase,
            "process_fingerprint": plan.fingerprint,
            "request_sha256": _sha(_bytes(request)),
            "status": "verified",
        }
        (plan.destination / f"verification-{phase}.json").write_bytes(_bytes(receipt))
    return verified_receipt_hashes(plan)


def _checkpoint(plan, contract):
    binding = checkpoint.binding_for(plan)
    journal = execution.CheckpointJournal(plan.destination, binding, contract, create=True)
    name, step, epoch = "training-step00000001-state", 1, 1
    folder = plan.destination / "work" / name
    folder.mkdir()
    for member in checkpoint.FILES:
        (folder / member).write_bytes(b"synthetic retained state")
    (folder / "train_state.json").write_bytes(_bytes({"current_epoch": epoch, "current_step": step}))
    completion = checkpoint.record_save_completion(plan.destination / "work", name, binding, step=step, epoch=epoch)
    proof = continuation.seal_checkpoint(
        plan.destination / "work",
        name,
        binding,
        contract["prerequisite"],
        step=step,
        epoch=epoch,
        completion_sha256=completion,
    )
    state = {role: _sha(_bytes([role, step])) for role in execution.STATE_ROLES}
    tip = journal.append(name, step, epoch, proof, state, 0, execution.digest(journal.header))
    return {"name": name, "step": step, "epoch": epoch, "proof": proof, "state": state, "tip": tip}


def _terminal_process(plan):
    journal = TrainingRunJournal(plan.destination)
    process_receipt = TrainingProcessService._receipt(plan)
    tip = journal.append("reserved", {"plan": process_receipt, "fingerprint": _sha(_bytes(process_receipt))}, "")
    tip = journal.append("starting", {"owner": "synthetic"}, tip)
    tip = journal.append("running", {"pid": 1, "pause_supported": False}, tip)
    receipts = _verification_receipts(plan)
    message = "The process exited; outputs still require independent adapter verification."
    tip = journal.append(
        "exited_unverified",
        {
            "exit_code": 0,
            "tree_stopped": True,
            "message": message,
            "log_sha256": _sha(b""),
            "outputs_verified": False,
            "input_verification_sha256": receipts,
        },
        tip,
    )
    return TrainingProcessResult("exited_unverified", plan.destination, message, 0, True, tip)


def _worker_receipt(fixture):
    output = fixture.output.read_bytes()
    row = fixture.checkpoint
    progress = {"schema_version": 1, "kind": "training_progress", "revision": 1,
        "process_fingerprint": fixture.plan.fingerprint,
        "execution_contract_sha256": fixture.plan.preview_fingerprint,
        "state": "completed", "optimizer_step": row["step"], "max_train_steps": row["step"],
        "epoch": row["epoch"], "loss": .1, "checkpoint_sequence": 0,
        "checkpoint_tip": row["tip"]}
    (fixture.plan.destination / "work/training-progress.json").write_bytes(_bytes(progress))
    value = {
        "schema_version": 1,
        "kind": "sdxl_training_result",
        "status": "completed",
        "process_fingerprint": fixture.plan.fingerprint,
        "execution_contract_sha256": fixture.plan.preview_fingerprint,
        "output_relative_path": fixture.binding["output_relative_path"],
        "output_sha256": _sha(output),
        "output_bytes": len(output),
        "final_step": row["step"],
        "final_epoch": row["epoch"],
        "checkpoint_sequence": 0,
        "checkpoint_tip": row["tip"],
        "checkpoint_name": row["name"],
        "checkpoint_receipt_sha256": row["proof"]["checkpoint_receipt_sha256"],
        "continuation_receipt_sha256": row["proof"]["continuation_receipt_sha256"],
        "progress_tip": _sha(_bytes(progress)),
        "model_state_sha256": row["state"]["model"],
    }
    fixture.worker.write_bytes(_bytes(value))
    return value


def _build(tmp_path, monkeypatch):
    registry = ModelResourceRegistry(tmp_path / "private" / "models.json")
    base = model_file(tmp_path / "base.safetensors")
    base_id = registry.register(
        inspect_model_resource(base),
        role="checkpoint",
        family="SDXL",
        expected_registry=registry.snapshot()[1],
    )
    dataset_root = tmp_path / "dataset"
    continuation_root = tmp_path / "continuation"
    dataset_root.mkdir()
    continuation_root.mkdir()
    package = training_package(dataset_root, base_id)
    continuation_contract = fixture_contract(continuation_root, batches=2, maximum=1)
    tensor_specs = {
        "lora_unet_block.lora_down.weight": {"shape": [4, 2], "dtype": "F16"},
        "lora_unet_block.lora_up.weight": {"shape": [2, 4], "dtype": "F16"},
    }
    manifest_raw = (package.destination / MANIFEST_NAME).read_bytes()
    settings = deepcopy(continuation_contract["settings"])
    binding = {
        "output_relative_path": "work/trained.safetensors",
        "role": "lora",
        "family": "SDXL",
        "parent_ids": [base_id],
        "package_path": str(package.destination),
        "package_fingerprint": package.package_fingerprint,
        "manifest_sha256": _sha(manifest_raw),
        "configuration_sha256": _sha(_bytes(package.manifest["training_configuration"])),
        "settings": settings,
        "settings_sha256": _sha(_bytes(settings)),
        "trainer_id": "sd-scripts",
        "trainer_version": "6721028",
        "continuation_contract": continuation_contract,
        "expected_final_step": 1,
        "expected_final_epoch": 1,
        "expected_checkpoint_sequence": 0,
        "tensor_specs": tensor_specs,
        "required_metadata": {"ss_network_module": "networks.lora", "ss_network_dim": "4"},
    }
    contract = {"schema_version": 1, "kind": "synthetic_sdxl_execution", "result_binding": binding}
    root = tmp_path / "runs"
    root.mkdir()
    executable = tmp_path / "synthetic-worker.bin"
    executable.write_bytes(b"synthetic worker")
    plan = TrainingProcessPlan(
        "1" * 32,
        str(root),
        _directory(root),
        "generated-run",
        (str(executable),),
        (ProcessInput.capture(executable),),
        _sha(_bytes(contract)),
    )
    plan.validate()
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    (plan.destination / "work").mkdir()
    (plan.destination / "process.log").write_bytes(b"")
    fixture = SimpleNamespace(
        registry=registry,
        base=base,
        base_id=base_id,
        package=package,
        contract=contract,
        binding=binding,
        plan=plan,
        output=plan.destination / "work" / "trained.safetensors",
        worker=plan.destination / "work" / result.WORKER_RESULT_NAME,
    )
    fixture.checkpoint = _checkpoint(plan, continuation_contract)
    _safetensors(
        fixture.output,
        tensor_specs,
        {
            **binding["required_metadata"],
            "collectigen_execution_contract_sha256": plan.preview_fingerprint,
            "future_safe_metadata": "preserved",
        },
    )
    _worker_receipt(fixture)
    fixture.outcome = _terminal_process(plan)
    monkeypatch.setattr(result, "validate_execution_contract", lambda value, selected: deepcopy(value))
    return fixture


def _anchor_and_verify(fixture):
    service = result.SdxlTrainingResultService()
    anchor = service.anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)
    return service, anchor, service.verify(fixture.plan, fixture.outcome, fixture.contract, anchor)


def test_verified_result_registers_managed_lineage_only_after_all_proofs(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    service, anchor, verified = _anchor_and_verify(fixture)

    receipt = verified.receipt
    assert receipt["result_anchor_sha256"] == anchor
    assert receipt["output"]["tensor_count"] == 2
    assert receipt["checkpoint"]["model_state_sha256"] == fixture.checkpoint["state"]["model"]
    expected_registry = fixture.registry.snapshot()[1]
    resource_id = service.register(fixture.registry, verified, expected_registry)

    record = fixture.registry.snapshot()[0]["resources"][resource_id]
    assert record["declarations"] == [{
        "role": "lora", "family": "SDXL", "source": "", "license_note": "",
        "authority": "collectigen_verified", "compatibility": "adapter_verified",
    }]
    lineage = record["lineage"][0]
    assert lineage["authority"] == "collectigen_verified"
    assert lineage["execution_receipt"] == "sha256:" + verified.receipt_sha256
    assert lineage["quality"] == "unmeasured"
    assert lineage["parent_ids"] == [fixture.base_id]


@pytest.mark.parametrize(
    "change",
    (
        {"status": "cancelled"},
        {"status": "failed", "exit_code": 2},
        {"tree_stopped": False},
        {"journal_tip": "0" * 64},
    ),
)
def test_only_independently_stopped_success_can_be_anchored(tmp_path, monkeypatch, change):
    fixture = _build(tmp_path, monkeypatch)
    outcome = TrainingProcessResult(
        change.get("status", fixture.outcome.status),
        fixture.outcome.destination,
        fixture.outcome.message,
        change.get("exit_code", fixture.outcome.exit_code),
        change.get("tree_stopped", fixture.outcome.tree_stopped),
        change.get("journal_tip", fixture.outcome.journal_tip),
    )
    with pytest.raises(result.TrainingResultError, match="process"):
        result.SdxlTrainingResultService().anchor_stopped_result(fixture.plan, outcome, fixture.contract)
    assert not (fixture.plan.destination / result.ANCHOR_NAME).exists()


def test_runtime_boolean_cannot_replace_execution_contract_validation(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    monkeypatch.setattr(result, "validate_execution_contract", lambda *_: {"execution_ready": True})
    with pytest.raises(result.TrainingResultError, match="contract"):
        result.SdxlTrainingResultService().anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)


@pytest.mark.parametrize("fault", ("path", "hash", "step", "model"))
def test_worker_claims_do_not_override_reviewed_path_checkpoint_or_state(tmp_path, monkeypatch, fault):
    fixture = _build(tmp_path, monkeypatch)
    value = json.loads(fixture.worker.read_bytes())
    if fault == "path":
        value["output_relative_path"] = "../outside.safetensors"
    elif fault == "hash":
        value["output_sha256"] = "0" * 64
    elif fault == "step":
        value["final_step"] = 2
    else:
        value["model_state_sha256"] = "0" * 64
    fixture.worker.write_bytes(_bytes(value))
    service = result.SdxlTrainingResultService()
    if fault in {"path", "step"}:
        with pytest.raises(result.TrainingResultError, match="worker"):
            service.anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)
    else:
        anchor = service.anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)
        with pytest.raises(result.TrainingResultError, match="output|checkpoint"):
            service.verify(fixture.plan, fixture.outcome, fixture.contract, anchor)


@pytest.mark.parametrize("fault", ("missing", "extra", "dtype", "metadata"))
def test_exact_tensor_layout_dtype_and_required_metadata_are_enforced(tmp_path, monkeypatch, fault):
    fixture = _build(tmp_path, monkeypatch)
    specs = deepcopy(fixture.binding["tensor_specs"])
    metadata = {
        **fixture.binding["required_metadata"],
        "collectigen_execution_contract_sha256": fixture.plan.preview_fingerprint,
    }
    if fault == "missing":
        specs.pop(next(iter(specs)))
    elif fault == "extra":
        specs["lora_unet_extra.lora_down.weight"] = {"shape": [4, 1], "dtype": "F16"}
    elif fault == "dtype":
        specs[next(iter(specs))]["dtype"] = "F32"
    else:
        metadata.pop("ss_network_dim")
    _safetensors(fixture.output, specs, metadata)
    _worker_receipt(fixture)
    service = result.SdxlTrainingResultService()
    anchor = service.anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)
    with pytest.raises(result.TrainingResultError, match="output|metadata"):
        service.verify(fixture.plan, fixture.outcome, fixture.contract, anchor)


@pytest.mark.parametrize("target", ("anchor", "worker", "checkpoint", "log", "progress"))
def test_post_anchor_tampering_is_rejected(tmp_path, monkeypatch, target):
    fixture = _build(tmp_path, monkeypatch)
    service = result.SdxlTrainingResultService()
    anchor = service.anchor_stopped_result(fixture.plan, fixture.outcome, fixture.contract)
    if target == "anchor":
        (fixture.plan.destination / result.ANCHOR_NAME).write_bytes(b"{}")
    elif target == "worker":
        fixture.worker.write_bytes(fixture.worker.read_bytes() + b" ")
    elif target == "checkpoint":
        path = fixture.plan.destination / "work" / fixture.checkpoint["name"] / "optimizer.bin"
        path.write_bytes(b"changed")
    elif target == "progress":
        (fixture.plan.destination / "work/training-progress.json").write_bytes(b'{}')
    else:
        (fixture.plan.destination / "process.log").write_bytes(b"changed")
    with pytest.raises(result.TrainingResultError):
        service.verify(fixture.plan, fixture.outcome, fixture.contract, anchor)


@pytest.mark.parametrize("target", ("output", "package", "parent"))
def test_registration_rechecks_every_mutable_source(tmp_path, monkeypatch, target):
    fixture = _build(tmp_path, monkeypatch)
    service, _, verified = _anchor_and_verify(fixture)
    before = fixture.registry.path.read_bytes()
    if target == "output":
        fixture.output.write_bytes(b"changed")
    elif target == "package":
        (fixture.package.destination / MANIFEST_NAME).write_bytes(b"{}")
    else:
        fixture.base.write_bytes(b"changed")
    with pytest.raises(result.TrainingResultError):
        service.register(fixture.registry, verified, fixture.registry.snapshot()[1])
    assert fixture.registry.path.read_bytes() == before


def test_registry_stale_token_and_existing_user_record_preserve_lineage(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    service, _, verified = _anchor_and_verify(fixture)
    stale = fixture.registry.snapshot()[1]
    other = model_file(tmp_path / "other.safetensors", payload=b"5678")
    fixture.registry.register(
        inspect_model_resource(other), role="checkpoint", family="SDXL",
        expected_registry=stale,
    )
    with pytest.raises(result.TrainingResultError, match="registry"):
        service.register(fixture.registry, verified, stale)

    output = inspect_model_resource(fixture.output)
    fixture.registry.register(
        output, role="lora", family="SDXL", source="user attributed",
        expected_registry=fixture.registry.snapshot()[1],
    )
    before = deepcopy(fixture.registry.snapshot()[0]["resources"][output.resource_id])
    with pytest.raises(result.TrainingResultError, match="collision"):
        service.register(fixture.registry, verified, fixture.registry.snapshot()[1])
    assert fixture.registry.snapshot()[0]["resources"][output.resource_id] == before
    assert before["lineage"] == [] and before["declarations"][0]["authority"] == "user_declared"


def test_interrupted_atomic_registration_uses_existing_registry_recovery(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    service, _, verified = _anchor_and_verify(fixture)
    original = registry_module.atomic_verified_bytes

    def interrupt(target, payload, **kwargs):
        if Path(target) == fixture.registry.path:
            raise OSError("synthetic interrupted publication")
        return original(target, payload, **kwargs)

    monkeypatch.setattr(registry_module, "atomic_verified_bytes", interrupt)
    with pytest.raises(result.TrainingResultError):
        service.register(fixture.registry, verified, fixture.registry.snapshot()[1])
    monkeypatch.setattr(registry_module, "atomic_verified_bytes", original)
    assert fixture.registry.recover() == "unchanged"
    assert set(fixture.registry.snapshot()[0]["resources"]) == {fixture.base_id}


def test_reopening_exact_registered_result_does_not_write_registry(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    service, _, verified = _anchor_and_verify(fixture)
    original_revision = fixture.registry.snapshot()[1]
    resource_id = service.register(fixture.registry, verified, original_revision)
    before = fixture.registry.path.read_bytes()
    revision = fixture.registry.snapshot()[1]
    assert original_revision != revision
    monkeypatch.setattr(fixture.registry, "_save", lambda *_: pytest.fail("Reopening wrote the registry"))
    assert service.register(fixture.registry, verified, revision) == resource_id
    assert service.register(fixture.registry, verified, original_revision) == resource_id
    assert fixture.registry.path.read_bytes() == before


@pytest.mark.parametrize("change", ("receipt", "lineage", "declaration", "extension"))
def test_reopening_never_overwrites_changed_registered_result(tmp_path, monkeypatch, change):
    fixture = _build(tmp_path, monkeypatch)
    service, _, verified = _anchor_and_verify(fixture)
    resource_id = service.register(fixture.registry, verified, fixture.registry.snapshot()[1])
    with fixture.registry._writer():
        value, revision = fixture.registry.snapshot()
        record = value["resources"][resource_id]
        if change == "receipt":
            record["lineage"][0]["execution_receipt"] = "sha256:" + "0" * 64
        elif change == "lineage":
            record["lineage"][0]["quality"] = "user assessed"
        elif change == "declaration":
            record["declarations"][0]["source"] = "user correction"
        else:
            record["future_extension"] = {"retain": True}
        fixture.registry._save(value, revision)
    before = fixture.registry.path.read_bytes()
    with pytest.raises(result.TrainingResultError, match="collision"):
        service.register(fixture.registry, verified, fixture.registry.snapshot()[1])
    assert fixture.registry.path.read_bytes() == before
