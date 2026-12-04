"""Synthetic strict launch-contract validation; no trainer or GPU execution."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_execution_plan as execution_plan
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_file_inventory import SoftwareInventoryService
from core.training_package import MANIFEST_NAME
from core.training_process import LOCAL_ENVIRONMENT, ProcessInput, ProcessInventory, TrainingProcessPlan, _bytes, _directory
from core.training_runtime_contract import ADAPTER_ID, ADAPTER_VERSION, SOURCE_REVISION, synthetic_configurations
from core.training_tokenizer_files import TOKENIZER_FILES
from test_model_resource_registry import training_package
from test_training_continuation_hooks import fixture_contract


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _inventory(tmp_path, purpose, root=None):
    root = root or (tmp_path / purpose)
    if not root.exists():
        root.mkdir()
        (root / "member.txt").write_text(purpose, encoding="utf-8")
    inventory = SoftwareInventoryService().capture(root)
    manifest = tmp_path / f"{purpose}.json"
    SoftwareInventoryService.save(inventory, manifest)
    summary = inventory.summary()
    plan = ProcessInventory(str(root), str(manifest), _sha(manifest.read_bytes()), summary["files"], summary["bytes"])
    contract = {"purpose": purpose, **asdict(plan), "inventory_sha256": summary["inventory_sha256"]}
    return plan, contract


def _input(path, index, purpose, slot="0"):
    selected = ProcessInput.capture(path)
    return selected, {"index": index, "purpose": purpose, "slot": slot,
                      "path": selected.path, "state": list(selected.state), "sha256": selected.sha256}


def _rebind_receipt(fixture, purpose, value):
    contract = deepcopy(fixture.contract)
    row = next(item for item in contract["process"]["inputs"] if item["purpose"] == purpose)
    Path(row["path"]).write_bytes(_bytes(value))
    inputs = list(fixture.plan.inputs)
    inputs[row["index"]], updated = _input(row["path"], row["index"], purpose)
    row.update(updated)
    eligibility = __import__("json").loads(fixture.eligibility.read_bytes())
    eligibility[purpose + "_sha256" if purpose != "device_receipt" else "device_receipt_sha256"] = updated["sha256"]
    fixture.eligibility.write_bytes(_bytes(eligibility))
    eligibility_row = next(item for item in contract["process"]["inputs"] if item["purpose"] == "eligibility_receipt")
    inputs[eligibility_row["index"]], updated_eligibility = _input(
        fixture.eligibility, eligibility_row["index"], "eligibility_receipt")
    eligibility_row.update(updated_eligibility)
    contract["resources"]["eligibility_receipt_sha256"] = updated_eligibility["sha256"]
    fixture.contract_path.write_bytes(_bytes(contract))
    inputs[contract["process"]["contract_input_index"]] = ProcessInput.capture(fixture.contract_path)
    plan = replace(fixture.plan, inputs=tuple(inputs), preview_fingerprint=_sha(_bytes(contract)))
    return contract, plan


def _build(tmp_path, monkeypatch, *, maximum=1, batches=2):
    dataset = tmp_path / "dataset"
    continuation_root = tmp_path / "continuation"
    dataset.mkdir(); continuation_root.mkdir()
    base_path = tmp_path / "sdxl-base.safetensors"
    base_path.write_bytes(b"synthetic selected base")
    base_id = "sha256:" + _sha(base_path.read_bytes())
    package = training_package(dataset, base_id)
    source_root = tmp_path / "source_inventory"
    source_root.mkdir()
    prepared_patch = source_root / "train_network.py"
    prepared_patch.write_bytes(b"synthetic prepared source")
    # Build both prerequisite and resolved continuation records against the
    # same synthetic prepared source identity.
    monkeypatch.setattr(execution_plan.continuation.continuation, "PATCH_SHA256",
                        _sha(prepared_patch.read_bytes()))
    resolved = fixture_contract(continuation_root, batches=batches, maximum=maximum)
    resolved["settings"]["mixed_precision"] = "bf16"
    proposal = asdict(SdxlLoraRecipe())
    configuration = deepcopy(synthetic_configurations()[0])
    configuration.update(
        output_name="trained",
        mixed_precision=resolved["settings"]["mixed_precision"],
        gradient_accumulation_steps=resolved["settings"]["gradient_accumulation_steps"],
        learning_rate=resolved["settings"]["learning_rate"],
    )
    tensor_specs = {
        "lora_unet_block.lora_down.weight": {"shape": [32, 2], "dtype": "F16"},
        "lora_unet_block.lora_up.weight": {"shape": [2, 32], "dtype": "F16"},
    }
    worker = tmp_path / "training_execution_worker.py"
    worker.write_text("# synthetic fixed worker\n", encoding="utf-8")
    code_plan = tmp_path / "training_execution_plan.py"
    code_result = tmp_path / "training_result.py"
    code_plan.write_text("# synthetic plan validator\n", encoding="utf-8")
    code_result.write_text("# synthetic result verifier\n", encoding="utf-8")
    monkeypatch.setattr(execution_plan, "WORKER", worker)
    monkeypatch.setattr(execution_plan, "OWNED_CODE", {
        "training_execution_plan.py": code_plan,
        "training_result.py": code_result,
    })
    qualification_evidence = tmp_path / "qualification-evidence.json"
    qualification_evidence.write_bytes(_bytes({"schema_version": 1, "kind": "synthetic_qualification"}))
    qualification = {
        "profile": "synthetic-learned-sdxl-v1",
        "evidence_sha256": _sha(qualification_evidence.read_bytes()),
        "adapter_id": ADAPTER_ID,
        "adapter_version": ADAPTER_VERSION,
        "source_revision": SOURCE_REVISION,
        "runtime_profile": "kohya-uv-45088f04",
        "worker_sha256": _sha(worker.read_bytes()),
        "owned_code_sha256": {
            "training_execution_plan.py": _sha(code_plan.read_bytes()),
            "training_result.py": _sha(code_result.read_bytes()),
        },
    }
    profile = {"schema_version": 1, "kind": "sdxl_training_execution_profile",
               "qualification": qualification, "base_id": base_id,
               "recipe_policy": {"ranks": [32], "mixed_precision": ["bf16"],
                                 "output_precision": ["fp16"], "gradient_checkpointing": [True]},
               "tensor_specs_sha256": _sha(_bytes(tensor_specs))}
    profile_file = tmp_path / "training_execution_profile.json"
    profile_file.write_bytes(_bytes(profile))
    monkeypatch.setattr(execution_plan, "PROFILE_FILE", profile_file)
    inventory_pairs = [_inventory(tmp_path, "source_inventory", source_root)]
    inventory_pairs.extend(_inventory(tmp_path, purpose) for purpose in (
        "environment_inventory", "python_base_inventory"))
    inventory_pairs.append(_inventory(tmp_path, "package_inventory", package.destination))
    plan_inventories = tuple(pair[0] for pair in inventory_pairs)
    contract_inventories = [pair[1] for pair in inventory_pairs]
    manifest_raw = (package.destination / MANIFEST_NAME).read_bytes()
    package_binding = {
        "path": str(package.destination),
        "fingerprint": package.package_fingerprint,
        "manifest_sha256": _sha(manifest_raw),
        "configuration_sha256": _sha(_bytes(package.manifest["training_configuration"])),
        "plan_fingerprint": package.manifest["candidate_plan"]["plan_fingerprint"],
    }
    tokenizer_resources = []
    tokenizer_paths = []
    for role in (1, 2):
        folder = tmp_path / f"tokenizer-{role}"
        folder.mkdir()
        files = {}
        for name, _ in TOKENIZER_FILES:
            path = folder / name
            path.write_bytes(f"synthetic {role} {name}".encode("utf-8"))
            files[name] = _sha(path.read_bytes())
            tokenizer_paths.append((path, f"tokenizer_{role}_file", name))
        tokenizer_resources.append({"role": role, "path": str(folder), "files": files,
                                    "identity": "clip-files-v1:" + _sha(_bytes(files))})
    resources = {
        "base": {"id": base_id, "path": str(base_path)},
        "vae": None,
        "tokenizers": tokenizer_resources,
        "registry_revision": "b" * 64,
        "component_binding_sha256": "c" * 64,
        "tokenizer_binding_sha256": "d" * 64,
        "eligibility_receipt_sha256": "0" * 64,
    }
    eligibility = {
        "schema_version": 1,
        "kind": "sdxl_execution_eligibility",
        "qualification_profile": qualification["profile"],
        "qualification_evidence_sha256": qualification["evidence_sha256"],
        "package_fingerprint": package_binding["fingerprint"],
        "configuration_sha256": package_binding["configuration_sha256"],
        "registry_revision": resources["registry_revision"],
        "base_id": base_id,
        "vae_id": None,
        "component_binding_sha256": resources["component_binding_sha256"],
        "tokenizer_binding_sha256": resources["tokenizer_binding_sha256"],
        "source_inventory_sha256": contract_inventories[0]["inventory_sha256"],
        "environment_inventory_sha256": contract_inventories[1]["inventory_sha256"],
        "python_base_inventory_sha256": contract_inventories[2]["inventory_sha256"],
        "package_inventory_sha256": contract_inventories[3]["inventory_sha256"],
        "device_receipt_sha256": "1" * 64,
        "selected_model_receipt_sha256": "2" * 64,
        "selected_dataset_receipt_sha256": "3" * 64,
        "component_receipt_sha256": "4" * 64,
        "tokenizer_receipt_sha256": "5" * 64,
        "reference_admission_receipt_sha256": "6" * 64,
        "native_readiness_receipt_sha256": "7" * 64,
    }
    eligibility_path = tmp_path / "eligibility.json"
    eligibility_path.write_bytes(_bytes(eligibility))
    resources["eligibility_receipt_sha256"] = _sha(eligibility_path.read_bytes())
    configuration_path = tmp_path / "trainer.toml"
    configuration_path.write_text("# exact generated configuration\n", encoding="utf-8")
    python = tmp_path / "python.exe"
    python.write_bytes(b"synthetic interpreter")
    observation = {"device_type": "cuda", "cuda_index": 0, "name": "Synthetic GPU",
                   "compute_capability": [8, 9], "total_memory_bytes": 24 * 1024**3,
                   "torch_version": "synthetic", "cuda_version": "synthetic"}
    receipt_values = {
        "device_receipt": {"schema_version": 1, "kind": "sdxl_device_observation",
            "qualification_profile": qualification["profile"],
            "qualification_evidence_sha256": qualification["evidence_sha256"],
            "environment_profile": LOCAL_ENVIRONMENT, "observation": observation,
            "observation_sha256": _sha(_bytes(observation))},
        "selected_model_receipt": {"schema_version": 1, "kind": "sdxl_selected_model",
            "registry_revision": resources["registry_revision"], "base": resources["base"], "vae": None},
        "selected_dataset_receipt": {"schema_version": 1, "kind": "sdxl_selected_dataset",
            "package": package_binding, "package_inventory_sha256": contract_inventories[3]["inventory_sha256"],
            "dataset_order_sha256": resolved["dataset_order_sha256"],
            "epoch_batches": resolved["epoch_batches"],
            "images": {"count": package.manifest["counts"]["included_images"], "roles": {
                role: sum(item["role"] == role for item in package.manifest["package_plan"]["items"])
                for role in {item["role"] for item in package.manifest["package_plan"]["items"]}},
                "manifest_sha256": package_binding["manifest_sha256"]}},
        "component_receipt": {"schema_version": 1, "kind": "sdxl_component_selection",
            "binding_sha256": resources["component_binding_sha256"], "base": resources["base"], "vae": None},
        "tokenizer_receipt": {"schema_version": 1, "kind": "sdxl_tokenizer_selection",
            "binding_sha256": resources["tokenizer_binding_sha256"], "tokenizers": resources["tokenizers"]},
    }
    native_readiness = tmp_path / "native-readiness.json"
    native_readiness.write_bytes(_bytes({"schema_version": 1, "kind": "synthetic_native_readiness"}))
    receipt_values["reference_admission_receipt"] = {
        "schema_version": 1, "kind": "sdxl_reference_execution_admission",
        "qualification_profile": qualification["profile"],
        "qualification_evidence_sha256": qualification["evidence_sha256"],
        "runtime_profile": qualification["runtime_profile"],
        "source_revision": qualification["source_revision"], "base_id": base_id,
        "component_binding_sha256": resources["component_binding_sha256"],
        "tokenizer_binding_sha256": resources["tokenizer_binding_sha256"],
        "tokenizer_identities": [{"role": row["role"], "identity": row["identity"]}
                                 for row in tokenizer_resources],
        "software_inventories": {name: contract_inventories[index]["inventory_sha256"]
                                 for index, name in enumerate(("source", "environment", "python_base"))},
        "device_observation_sha256": _sha(_bytes(observation)),
        "continuation_contract_sha256": _sha(_bytes(resolved)),
        "native_readiness_receipt": {"path": str(native_readiness),
                                     "sha256": _sha(native_readiness.read_bytes())},
    }
    receipts = {}
    for purpose, value in receipt_values.items():
        path = tmp_path / f"{purpose}.json"
        path.write_bytes(_bytes(value))
        receipts[purpose] = path
    for purpose, field in (("device_receipt", "device_receipt_sha256"),
                           ("selected_model_receipt", "selected_model_receipt_sha256"),
                           ("selected_dataset_receipt", "selected_dataset_receipt_sha256"),
                           ("component_receipt", "component_receipt_sha256"),
                           ("tokenizer_receipt", "tokenizer_receipt_sha256"),
                           ("reference_admission_receipt", "reference_admission_receipt_sha256")):
        eligibility[field] = _sha(receipts[purpose].read_bytes())
    eligibility["native_readiness_receipt_sha256"] = _sha(native_readiness.read_bytes())
    eligibility_path.write_bytes(_bytes(eligibility))
    resources["eligibility_receipt_sha256"] = _sha(eligibility_path.read_bytes())
    indexed = [
        (python, "python", "0"), (worker, "worker", "0"),
        (profile_file, "qualification_profile", "0"),
        (qualification_evidence, "qualification_evidence", "0"),
        (package.destination / MANIFEST_NAME, "package_manifest", "0"),
        (configuration_path, "configuration", "0"), (eligibility_path, "eligibility_receipt", "0"),
        (base_path, "base_model", "0"), (prepared_patch, "prepared_patch", "0"),
        *((path, purpose, "0") for purpose, path in receipts.items()),
        (native_readiness, "native_readiness_receipt", "0"),
        *((Path(item.manifest_path), row["purpose"], "0") for item, row in inventory_pairs),
        *((path, "owned_code", name) for name, path in execution_plan.OWNED_CODE.items()),
        *tokenizer_paths,
    ]
    inputs, contract_inputs = [], []
    for index, (path, purpose, slot) in enumerate(indexed):
        selected, row = _input(path, index, purpose, slot)
        inputs.append(selected); contract_inputs.append(row)
    root = tmp_path / "runs"
    root.mkdir()
    output_relative = "work/trained.safetensors"
    settings = deepcopy(resolved["settings"])
    review_arguments = {
        "network_module": "networks.lora", "network_train_unet_only": True,
        "network_dim": settings["network_dim"], "network_alpha": settings["network_alpha"],
        "learning_rate": settings["learning_rate"], "mixed_precision": settings["mixed_precision"],
        "save_precision": configuration["save_precision"], "gradient_checkpointing": settings["gradient_checkpointing"],
        "max_train_steps": settings["max_train_steps"],
        "gradient_accumulation_steps": settings["gradient_accumulation_steps"], "seed": settings["seed"],
        "save_every_n_steps": 1, "save_state": True, "workers": 0,
        "output_relative_path": output_relative,
    }
    roles = {}
    for item in package.manifest["package_plan"]["items"]:
        roles[item["role"]] = roles.get(item["role"], 0) + 1
    result_binding = {
        "output_relative_path": output_relative,
        "role": "lora", "family": "SDXL", "parent_ids": [base_id],
        "package_path": package_binding["path"], "package_fingerprint": package_binding["fingerprint"],
        "manifest_sha256": package_binding["manifest_sha256"],
        "configuration_sha256": package_binding["configuration_sha256"],
        "settings": settings, "settings_sha256": _sha(_bytes(settings)),
        "trainer_id": ADAPTER_ID, "trainer_version": SOURCE_REVISION,
        "continuation_contract": resolved,
        "expected_final_step": maximum,
        "expected_final_epoch": __import__("math").ceil(maximum / __import__("math").ceil(batches / 2)),
        "expected_checkpoint_sequence": maximum - 1,
        "tensor_specs": tensor_specs,
        "required_metadata": {"ss_network_module": "networks.lora", "ss_network_dim": "32"},
    }
    name = "synthetic-run"
    contract_index = len(inputs)
    contract_path = tmp_path / "execution-contract.json"
    command = [str(python), "-I", "-S", "-B", "-X", "utf8", str(worker), str(contract_path)]
    contract = {
        "schema_version": 1, "kind": execution_plan.KIND, "profile": execution_plan.PROFILE,
        "qualification": qualification,
        "workspace": {"root": str(root), "root_identity": list(_directory(root)), "name": name},
        "process": {"environment_profile": LOCAL_ENVIRONMENT, "command": command,
                    "contract_input_index": contract_index, "inputs": contract_inputs,
                    "inventories": contract_inventories},
        "package": package_binding,
        "recipe": {"adapter_id": ADAPTER_ID, "adapter_version": ADAPTER_VERSION,
                   "source_revision": SOURCE_REVISION, "runtime_profile": qualification["runtime_profile"],
                   "proposal": proposal, "configuration": configuration},
        "resources": resources,
        "continuation": {"mode": "fresh", "contract": resolved, "previous": None},
        "review": {
            "images": {"count": package.manifest["counts"]["included_images"], "roles": roles,
                       "manifest_sha256": package_binding["manifest_sha256"]},
            "configuration_sha256": package_binding["configuration_sha256"],
            "configuration_file_sha256": _sha(configuration_path.read_bytes()),
            "trainer_arguments": review_arguments,
            "resources": {"base": resources["base"], "vae": None, "tokenizers": resources["tokenizers"],
                          "tokenizer_binding_sha256": resources["tokenizer_binding_sha256"]},
            "output": {"relative_path": output_relative, "collision": "reserved"},
            "estimates": {"optimizer_steps": maximum,
                          "epochs": __import__("math").ceil(maximum / __import__("math").ceil(batches / 2)),
                          "checkpoints": maximum},
            "sampling": {"mode": "none"},
            "checkpoint": {"save_every_n_steps": 1, "resume_mode": "fresh"},
            "privacy": {"compute": "local", "connectivity": "normal", "data_transfer": "none"},
        },
        "result_binding": result_binding,
    }
    contract_path.write_bytes(_bytes(contract))
    inputs.append(ProcessInput.capture(contract_path))
    plan = TrainingProcessPlan(
        "1" * 32, str(root), _directory(root), name, tuple(command), tuple(inputs),
        _sha(_bytes(contract)), inventories=plan_inventories, schema_version=3,
        environment_profile=LOCAL_ENVIRONMENT,
    )
    return SimpleNamespace(contract=contract, plan=plan, profile=profile, package=package,
                           configuration_path=configuration_path, worker=worker,
                           inventory_roots=[Path(item.root) for item in plan_inventories],
                           eligibility=eligibility_path, contract_path=contract_path,
                           base=base_path, patch=prepared_patch, receipts=receipts,
                           tokenizer=tokenizer_paths[0][0], profile_file=profile_file)


def test_exact_qualified_contract_validates_and_returns_original(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    assert execution_plan.validate_contract_structure(fixture.contract) is fixture.contract
    assert execution_plan.validate_worker_contract(fixture.contract, fixture.plan) is fixture.contract
    assert execution_plan.validate_execution_contract(fixture.contract, fixture.plan) is fixture.contract


def test_qualified_algorithm_accepts_bound_duration_outside_reference_fixture(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch, maximum=4, batches=6)
    assert fixture.contract["result_binding"]["expected_final_step"] == 4
    assert fixture.contract["review"]["estimates"] == {"optimizer_steps": 4, "epochs": 2, "checkpoints": 4}
    assert execution_plan.validate_execution_contract(fixture.contract, fixture.plan) is fixture.contract


def test_resume_sequence_counts_only_saves_after_exact_selected_step(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch, maximum=3, batches=2)
    value = deepcopy(fixture.contract)
    destination = tmp_path / "prior-run"
    previous = {
        "destination": str(destination),
        "binding": {"run_id": "2" * 32, "process_sha256": "3" * 64, "preview_sha256": "4" * 64},
        "anchor_sha256": "5" * 64, "sequence": 0, "name": "step-1-state", "step": 1, "epoch": 1,
        "checkpoint_receipt_sha256": "6" * 64, "continuation_receipt_sha256": "7" * 64,
    }
    value["continuation"] = {"mode": "resume", "contract": value["continuation"]["contract"],
                             "previous": previous}
    slots = ("checkpoint_anchor", "journal_header", "journal_entry", "checkpoint_receipt",
             "continuation_receipt", "save_returned",
             "member:model.safetensors", "member:optimizer.bin", "member:scheduler.bin",
             "member:random_states_0.pkl", "member:train_state.json")
    first = value["process"]["contract_input_index"]
    for offset, slot in enumerate(slots):
        value["process"]["inputs"].append({"index": first + offset, "purpose": "resume_evidence",
            "slot": slot, "path": str(destination / (slot.replace(":", "-") + ".synthetic")),
            "state": [1, 2, 3, 4, 5], "sha256": "8" * 64})
    value["process"]["contract_input_index"] = first + len(slots)
    value["result_binding"]["expected_checkpoint_sequence"] = 1
    value["review"]["estimates"]["checkpoints"] = 2
    value["review"]["checkpoint"]["resume_mode"] = "explicit_anchored_checkpoint"
    assert execution_plan.validate_contract_structure(value) is value
    value["result_binding"]["expected_checkpoint_sequence"] = 2
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="cross_binding"):
        execution_plan.validate_contract_structure(value)


def test_product_validation_is_honestly_unavailable_without_real_profile(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    monkeypatch.setattr(execution_plan, "qualified_profile", lambda: None)
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="profile_unqualified"):
        execution_plan.validate_execution_contract(fixture.contract, fixture.plan)


def test_stopped_result_can_reuse_validator_when_reserved_output_exists(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    output = fixture.plan.destination / "work" / "trained.safetensors"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"completed output evidence")
    assert execution_plan.validate_execution_contract(fixture.contract, fixture.plan) is fixture.contract


@pytest.mark.parametrize("field", ("execution_ready", "training_started", "worker_ready"))
def test_no_boolean_or_worker_claim_can_enter_contract(tmp_path, monkeypatch, field):
    fixture = _build(tmp_path, monkeypatch)
    value = deepcopy(fixture.contract)
    value[field] = True
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="contract"):
        execution_plan.validate_contract_structure(value)


@pytest.mark.parametrize("fault", ("flags", "worker", "contract_arg", "extra"))
def test_arbitrary_wrapper_command_is_rejected_by_structure(tmp_path, monkeypatch, fault):
    fixture = _build(tmp_path, monkeypatch)
    value = deepcopy(fixture.contract)
    command = value["process"]["command"]
    if fault == "flags": command[2] = "-E"
    elif fault == "worker": command[6] = str(tmp_path / "other.py")
    elif fault == "contract_arg": command[7] = str(tmp_path / "other.json")
    else: command.append("--unreviewed")
    if fault in {"flags", "extra"}:
        with pytest.raises(execution_plan.TrainingExecutionPlanError, match="command"):
            execution_plan.validate_contract_structure(value)
    else:
        # Paths are structurally valid, but cannot match the process plan.
        with pytest.raises(execution_plan.TrainingExecutionPlanError):
            execution_plan.validate_execution_contract(value, fixture.plan)


@pytest.mark.parametrize("target", ("input", "inventory", "package", "worker", "owned_code", "profile",
                                    "qualification_evidence", "base", "tokenizer", "receipt", "native", "patch"))
def test_fresh_files_and_software_are_rechecked(tmp_path, monkeypatch, target):
    fixture = _build(tmp_path, monkeypatch)
    if target == "input": fixture.configuration_path.write_text("changed", encoding="utf-8")
    elif target == "inventory": (fixture.inventory_roots[0] / "member.txt").write_text("changed", encoding="utf-8")
    elif target == "package": (fixture.package.destination / MANIFEST_NAME).write_bytes(b"{}")
    elif target == "worker": fixture.worker.write_text("changed", encoding="utf-8")
    elif target == "owned_code": next(iter(execution_plan.OWNED_CODE.values())).write_text("changed", encoding="utf-8")
    elif target == "profile": fixture.profile_file.write_bytes(b"changed")
    elif target == "qualification_evidence":
        row = next(row for row in fixture.contract["process"]["inputs"]
                   if row["purpose"] == "qualification_evidence")
        Path(row["path"]).write_bytes(b"changed")
    elif target == "base": fixture.base.write_bytes(b"changed")
    elif target == "tokenizer": fixture.tokenizer.write_bytes(b"changed")
    elif target == "receipt": fixture.receipts["selected_model_receipt"].write_bytes(b"changed")
    elif target == "native":
        row = next(row for row in fixture.contract["process"]["inputs"]
                   if row["purpose"] == "native_readiness_receipt")
        Path(row["path"]).write_bytes(b"changed")
    else: fixture.patch.write_bytes(b"changed")
    with pytest.raises(execution_plan.TrainingExecutionPlanError):
        execution_plan.validate_execution_contract(fixture.contract, fixture.plan)


@pytest.mark.parametrize("fault", ("base", "config", "recipe", "continuation", "output", "layout"))
def test_cross_bound_recipe_resource_result_and_review_changes_are_rejected(tmp_path, monkeypatch, fault):
    fixture = _build(tmp_path, monkeypatch)
    value = deepcopy(fixture.contract)
    if fault == "base": value["result_binding"]["parent_ids"] = ["sha256:" + "f" * 64]
    elif fault == "config": value["review"]["configuration_sha256"] = "f" * 64
    elif fault == "recipe": value["recipe"]["proposal"]["rank"] = 16
    elif fault == "continuation": value["result_binding"]["settings"]["seed"] = 7
    elif fault == "output": value["review"]["output"]["relative_path"] = "work/other.safetensors"
    else: value["result_binding"]["tensor_specs"][next(iter(value["result_binding"]["tensor_specs"]))]["shape"] = [1]
    with pytest.raises(execution_plan.TrainingExecutionPlanError):
        if fault == "layout":
            execution_plan.validate_execution_contract(value, fixture.plan)
        else:
            execution_plan.validate_contract_structure(value)


def test_contract_file_and_preview_digest_are_one_cycle_free_binding(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    assert fixture.plan.inputs[fixture.contract["process"]["contract_input_index"]].sha256 == fixture.plan.preview_fingerprint
    changed = replace(fixture.plan, preview_fingerprint="0" * 64)
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="contract_unbound|contract_input"):
        execution_plan.validate_execution_contract(fixture.contract, changed)


def test_eligibility_receipt_has_exact_measurement_bindings_and_no_ready_flag(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    receipt = fixture.eligibility.read_bytes()
    value = __import__("json").loads(receipt)
    value["execution_ready"] = True
    fixture.eligibility.write_bytes(_bytes(value))
    with pytest.raises(execution_plan.TrainingExecutionPlanError):
        execution_plan.validate_execution_contract(fixture.contract, fixture.plan)


def test_rebound_receipt_hash_cannot_replace_selected_model_semantics(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    value = __import__("json").loads(fixture.receipts["selected_model_receipt"].read_bytes())
    value["registry_revision"] = "f" * 64
    contract, plan = _rebind_receipt(fixture, "selected_model_receipt", value)
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="model_receipt"):
        execution_plan.validate_worker_contract(contract, plan)


def test_rebound_reference_admission_cannot_replace_device_semantics(tmp_path, monkeypatch):
    fixture = _build(tmp_path, monkeypatch)
    value = __import__("json").loads(fixture.receipts["reference_admission_receipt"].read_bytes())
    value["device_observation_sha256"] = "f" * 64
    contract, plan = _rebind_receipt(fixture, "reference_admission_receipt", value)
    with pytest.raises(execution_plan.TrainingExecutionPlanError, match="reference_admission"):
        execution_plan.validate_worker_contract(contract, plan)
