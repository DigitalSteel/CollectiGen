"""Synthetic production-preparation regressions; no native process or GPU runs."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
import hashlib
from pathlib import Path

import pytest

from core import training_continuation as continuation_profile
from core import training_continuation_execution as continuation
from core import training_execution_plan as execution_plan
from core import training_execution_preparation as preparation
from core import training_execution_readiness as readiness
from core.model_resource_registry import ModelResourceRegistry
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_file_inventory import SoftwareInventoryService
from core.training_local_components import LocalComponentSelection, RegisteredModelSelection
from core.training_process import _bytes
from core.training_runtime_contract import ADAPTER_ID, ADAPTER_VERSION, SOURCE_REVISION
from core.training_tokenizer_files import TOKENIZER_FILES, files_identity, read_slot
from test_model_resource_registry import model_file, register, training_package
from test_training_continuation_hooks import fixture_contract


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _software(root):
    return SoftwareInventoryService().capture(root).summary()


def _tokenizer(folder, role):
    folder.mkdir(parents=True)
    values = {
        "vocab.json": b'{"!":0,"x":1}',
        "merges.txt": b"#version: 0.2\n",
        "tokenizer_config.json": _bytes({"synthetic_role": role}).rstrip(b"\n"),
        "special_tokens_map.json": b"{}",
    }
    for name, _ in TOKENIZER_FILES:
        (folder / name).write_bytes(values[name])


def _fixture(tmp_path, monkeypatch):
    source = tmp_path / "software" / "source"
    environment_root = tmp_path / "software" / "environment"
    python_base = tmp_path / "software" / "python-base"
    for root in (source, environment_root, python_base):
        root.mkdir(parents=True)
    prepared_source = tmp_path / "software" / "prepared"
    prepared_source.mkdir()
    patch = prepared_source / "train_network.py"
    patch.write_bytes(b"synthetic prepared source")
    python = python_base / "python.exe"
    python.write_bytes(b"synthetic python")
    (environment_root / "torch-package.txt").write_text("synthetic", encoding="utf-8")
    worker = source / "training_execution_worker.py"
    worker.write_text("# fixed synthetic worker\n", encoding="utf-8")
    code = {name: source / name.replace("/", "-") for name in
            ("core/training_execution_plan.py", "core/training_execution_runtime.py")}
    for name, path in code.items():
        path.write_text("# " + name + "\n", encoding="utf-8")
    monkeypatch.setattr(execution_plan, "WORKER", worker)
    monkeypatch.setattr(execution_plan, "OWNED_CODE", code)
    monkeypatch.setattr(continuation_profile, "PATCH_SHA256", _sha(patch.read_bytes()))

    models = tmp_path / "models"
    models.mkdir()
    base_path = model_file(models / "base.safetensors")
    registry = ModelResourceRegistry(tmp_path / "registry" / "models.json")
    base_id = register(registry, base_path)
    _, registry_revision = registry.snapshot()
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    package = training_package(dataset, base_id)
    token_root = tmp_path / "tokens"
    _tokenizer(token_root / "tokenizer", 1)
    _tokenizer(token_root / "tokenizer_2", 2)
    selection = LocalComponentSelection(str(registry.path), registry_revision,
        RegisteredModelSelection(base_id, str(base_path)), str(token_root / "tokenizer"),
        str(token_root / "tokenizer_2"))

    evidence = tmp_path / "qualification" / "evidence.json"
    evidence.parent.mkdir()
    evidence.write_bytes(_bytes({"schema_version": 1, "kind": "synthetic_sdxl_qualification"}))
    tensor_specs = {
        "lora_unet_block.lora_down.weight": {"shape": [32, 2], "dtype": "F16"},
        "lora_unet_block.lora_up.weight": {"shape": [2, 32], "dtype": "F16"},
    }
    qualification = {"profile": "synthetic-learned-sdxl-v1",
        "evidence_sha256": _sha(evidence.read_bytes()), "adapter_id": ADAPTER_ID,
        "adapter_version": ADAPTER_VERSION, "source_revision": SOURCE_REVISION,
        "runtime_profile": "kohya-uv-45088f04", "worker_sha256": _sha(worker.read_bytes()),
        "owned_code_sha256": {name: _sha(path.read_bytes()) for name, path in code.items()}}
    profile = {"schema_version": 1, "kind": "sdxl_training_execution_profile",
        "qualification": qualification, "base_id": base_id,
        "recipe_policy": {"ranks": [32], "mixed_precision": ["bf16"],
            "output_precision": ["fp16"], "gradient_checkpointing": [True]},
        "tensor_specs_sha256": _sha(_bytes(tensor_specs))}
    profile_path = tmp_path / "qualification" / "training_execution_profile.json"
    profile_path.write_bytes(_bytes(profile))
    monkeypatch.setattr(execution_plan, "PROFILE_FILE", profile_path)

    compatibility = tmp_path / "compatibility"
    compatibility.mkdir()
    initial = fixture_contract(compatibility, maximum=1)
    prerequisite = deepcopy(initial["prerequisite"])
    manifest_raw = (package.destination / preparation.MANIFEST_NAME).read_bytes()
    config = package.manifest["training_configuration"]
    selected = prerequisite["selection"]
    selected.update({"adapter_id": ADAPTER_ID, "adapter_version": ADAPTER_VERSION,
        "source_revision": SOURCE_REVISION, "runtime_profile": qualification["runtime_profile"],
        "configuration_sha256": _sha(_bytes(config)), "registry_revision": registry_revision,
        "base_id": base_id, "local_vae_override_id": None,
        "component_binding_sha256": "c" * 64})
    selected["package"] = preparation.package_selection_binding({"root": str(package.destination),
        "package_fingerprint": package.package_fingerprint, "manifest_sha256": _sha(manifest_raw),
        "recipe": asdict(SdxlLoraRecipe())})
    prerequisite["runtime"]["software_inventories"] = {
        "environment": _software(environment_root), "python_base": _software(python_base)}
    epoch_batches = preparation._epoch_batches(package.manifest)
    package_configuration = preparation.TrainingConfiguration.from_dict(config)
    maximum = package_configuration.epochs * max(
        1, -(-epoch_batches // package_configuration.gradient_accumulation))
    settings = {**continuation.FIXED, "network_dim": 32, "network_alpha": 16.0,
        "learning_rate": package_configuration.learning_rate,
        "mixed_precision": package_configuration.precision,
        "gradient_checkpointing": True, "max_train_steps": maximum,
        "gradient_accumulation_steps": package_configuration.gradient_accumulation,
        "seed": package_configuration.seed, "save_every_n_steps": max(1, maximum // 5)}
    while maximum % settings["save_every_n_steps"]:
        settings["save_every_n_steps"] -= 1
    resolved = continuation.resolved_contract(prerequisite, settings, epoch_batches,
        preparation.dataset_identity(package.destination, package.manifest), initial["prepared_source"])

    tokenizer_rows = []
    tokenizer_identities = []
    for role, folder in ((1, Path(selection.tokenizer_1)), (2, Path(selection.tokenizer_2))):
        blobs = read_slot(folder)
        identity = files_identity(blobs)
        tokenizer_rows.append({"role": role, "identity": identity})
        tokenizer_identities.append(identity)
    native = tmp_path / "readiness" / "native-readiness-evidence.json"
    native.parent.mkdir()
    native.write_bytes(_bytes({"schema_version": 1, "kind": "synthetic_native_readiness"}))
    observation = {"device_type": "cuda", "cuda_index": 0, "name": "Synthetic GPU",
        "compute_capability": [8, 0], "total_memory_bytes": 16 * 1024**3,
        "torch_version": "synthetic", "cuda_version": "synthetic"}
    inventories = {"source": _software(source)["inventory_sha256"],
        "environment": _software(environment_root)["inventory_sha256"],
        "python_base": _software(python_base)["inventory_sha256"]}
    reference = {"schema_version": 1, "kind": "sdxl_reference_execution_admission",
        "qualification_profile": qualification["profile"],
        "qualification_evidence_sha256": qualification["evidence_sha256"],
        "runtime_profile": qualification["runtime_profile"], "source_revision": SOURCE_REVISION,
        "base_id": base_id,
        "component_binding_sha256": preparation.reference_component_binding(base_id, tokenizer_rows),
        "tokenizer_binding_sha256": preparation.reference_tokenizer_binding(tokenizer_rows),
        "tokenizer_identities": tokenizer_rows, "software_inventories": inventories,
        "device_observation_sha256": _sha(_bytes(observation)),
        "continuation_contract_sha256": continuation.digest(resolved),
        "native_readiness_receipt": {"path": str(native), "sha256": _sha(native.read_bytes())}}
    checked = []
    monkeypatch.setattr(readiness, "validate_reference_admission",
                        lambda value, raw: checked.append((deepcopy(value), raw)))
    env = preparation.QualifiedExecutionEnvironment(python, source, environment_root,
                                                     python_base, patch, evidence)
    run_root = tmp_path / "runs"
    run_root.mkdir()
    (tmp_path / "review").mkdir()
    return {"package": package, "registry": registry, "recipe": SdxlLoraRecipe(),
        "selection": selection, "reference": reference, "resolved": resolved, "environment": env,
        "device": observation, "preparation": tmp_path / "review" / "prepared", "run_root": run_root,
        "run_name": "sdxl-run", "tensor_specs": tensor_specs,
        "registry_revision": registry_revision, "checked": checked, "native": native,
        "profile_path": profile_path, "source": source}


def _prepare(value, **changes):
    args = {**value, **changes}
    return preparation.TrainingExecutionPreparationService().prepare(
        args["package"], args["registry"], args["recipe"], args["selection"],
        args["reference"], args["resolved"], args["environment"], args["device"],
        args["preparation"], args["run_root"], args["run_name"],
        tensor_specs=args["tensor_specs"], expected_registry=args["registry_revision"])


def test_prepares_exact_reviewed_contract_without_launch(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    monkeypatch.setattr("core.training_process.TrainingProcessService.execute",
                        lambda *_a, **_k: pytest.fail("preparation launched a process"))
    result = _prepare(value)
    assert execution_plan.validate_worker_contract(result.contract, result.plan) is result.contract
    assert execution_plan.validate_execution_contract(result.contract, result.plan) is result.contract
    purposes = {row["purpose"] for row in result.contract["process"]["inputs"]}
    assert {"reference_admission_receipt", "native_readiness_receipt",
            "qualification_evidence"} <= purposes
    assert result.plan.command[0] == str(value["environment"].python)
    assert Path(result.contract["process"]["inventories"][2]["root"]) == value["environment"].python_base_root
    assert value["checked"] and value["checked"][0][1] == value["native"].read_bytes()
    assert not result.plan.destination.exists()


@pytest.mark.parametrize("fault", ["profile", "qualification", "readiness", "base", "package",
                                    "tokenizer", "device", "inventory"])
def test_stale_or_unqualified_evidence_holds(tmp_path, monkeypatch, fault):
    value = _fixture(tmp_path, monkeypatch)
    if fault == "profile":
        monkeypatch.setattr(execution_plan, "qualified_profile", lambda: None)
    elif fault == "qualification":
        value["environment"].qualification_evidence.write_bytes(b"changed")
    elif fault == "readiness":
        value["native"].write_bytes(b'{"changed":true}\n')
    elif fault == "base":
        Path(value["selection"].base.path).write_bytes(b"changed")
    elif fault == "package":
        (value["package"].destination / preparation.MANIFEST_NAME).write_bytes(b"{}")
    elif fault == "tokenizer":
        Path(value["selection"].tokenizer_1, "vocab.json").write_bytes(b'{"!":0,"y":1}')
    elif fault == "device":
        value["device"]["name"] = "Changed GPU"
    else:
        (value["environment"].environment_root / "changed.txt").write_text("changed", encoding="utf-8")
    with pytest.raises((preparation.TrainingExecutionPreparationError, ValueError)):
        _prepare(value)
    if fault == "profile":
        assert not value["preparation"].exists()


def test_exact_reference_admission_rejects_readiness_boolean(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    value["reference"]["execution_ready"] = True
    with pytest.raises(preparation.TrainingExecutionPreparationError,
                       match="reference_admission_invalid"):
        _prepare(value)


def test_existing_destination_and_early_cancel_never_overwrite(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    value["preparation"].parent.mkdir(exist_ok=True)
    value["preparation"].mkdir()
    marker = value["preparation"] / "preserve.txt"
    marker.write_text("preserve", encoding="utf-8")
    with pytest.raises(preparation.TrainingExecutionPreparationError, match="destination_exists"):
        _prepare(value)
    assert marker.read_text(encoding="utf-8") == "preserve"
    other = _fixture(tmp_path / "cancelled", monkeypatch)
    with pytest.raises(InterruptedError):
        preparation.TrainingExecutionPreparationService().prepare(
            other["package"], other["registry"], other["recipe"], other["selection"],
            other["reference"], other["resolved"], other["environment"], other["device"],
            other["preparation"], other["run_root"], other["run_name"],
            tensor_specs=other["tensor_specs"], expected_registry=other["registry_revision"],
            should_cancel=lambda: True)
    assert not other["preparation"].exists()


def test_duration_and_checkpoint_estimates_derive_from_package_and_schedule(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    result = _prepare(value)
    settings = value["resolved"]["settings"]
    expected_saves = settings["max_train_steps"] // settings["save_every_n_steps"]
    assert result.contract["review"]["estimates"] == {
        "optimizer_steps": settings["max_train_steps"],
        "epochs": preparation.TrainingConfiguration.from_dict(
            value["package"].manifest["training_configuration"]).epochs,
        "checkpoints": expected_saves}
    assert result.contract["result_binding"]["expected_checkpoint_sequence"] == expected_saves - 1


def test_schedule_must_match_selected_package_epochs(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    settings = deepcopy(value["resolved"]["settings"])
    settings["max_train_steps"] *= 2
    changed = continuation.resolved_contract(value["resolved"]["prerequisite"], settings,
        value["resolved"]["epoch_batches"], value["resolved"]["dataset_order_sha256"],
        value["resolved"]["prepared_source"])
    value["reference"]["continuation_contract_sha256"] = continuation.digest(changed)
    with pytest.raises(preparation.TrainingExecutionPreparationError, match="evidence_changed"):
        _prepare(value, resolved=changed)


def test_python_must_belong_to_selected_environment_or_python_base(tmp_path, monkeypatch):
    value = _fixture(tmp_path, monkeypatch)
    foreign = tmp_path / "foreign-python.exe"
    foreign.write_bytes(b"foreign")
    environment = preparation.QualifiedExecutionEnvironment(foreign,
        value["environment"].source_root, value["environment"].environment_root,
        value["environment"].python_base_root, value["environment"].prepared_patch,
        value["environment"].qualification_evidence)
    with pytest.raises(preparation.TrainingExecutionPreparationError, match="environment_invalid"):
        _prepare(value, environment=environment)
    assert not value["preparation"].exists()


def test_preparation_records_use_the_declared_four_mib_bound(tmp_path):
    raw = b'generated contract ' + b'x' * (700 * 1024)
    target = tmp_path / 'generated-contract.json'
    assert preparation._write(target, raw) == _sha(raw)
    assert target.read_bytes() == raw
    with pytest.raises(FileExistsError):
        preparation._write(target, raw)
    oversized = tmp_path / 'oversized.json'
    with pytest.raises(preparation.TrainingExecutionPreparationError, match='receipt_invalid'):
        preparation._write(oversized, b'x' * (preparation.MAX_RECEIPT + 1))
    assert not oversized.exists()
