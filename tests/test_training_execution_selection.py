"""Synthetic selection construction tests; no process, model load, or GPU use."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
import hashlib
from pathlib import Path

import pytest

from core import training_continuation_execution as continuation
from core import training_execution_preparation as preparation
from core import training_execution_readiness as readiness
from core import training_execution_selection as selection_module
from core import training_resume_adapter
from core.training_file_inventory import SoftwareInventoryService
from core.training_process import _bytes
from core.training_tokenizer_files import TOKENIZER_FILES
from test_training_execution_preparation import _fixture as preparation_fixture


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _inventory(root, folder, purpose):
    captured = SoftwareInventoryService().capture(root)
    path = folder / (purpose + ".json")
    SoftwareInventoryService.save(captured, path)
    summary = captured.summary()
    return {"purpose": purpose, "root": str(root), "manifest_path": str(path),
        "manifest_sha256": _sha(path.read_bytes()), "inventory_sha256": summary["inventory_sha256"],
        "file_count": summary["files"], "byte_count": summary["bytes"]}


def _case(tmp_path, monkeypatch):
    value = preparation_fixture(tmp_path, monkeypatch)
    original = value["source"] / "train_network_original.py"
    original.write_bytes(b"synthetic original source")
    catalog = tmp_path / "source-catalog.json"
    catalog.write_bytes(_bytes({"source_revision": preparation.SOURCE_REVISION,
                                "files": {"train_network.py": [_sha(original.read_bytes())]}}))
    patched = value["environment"].prepared_patch
    monkeypatch.setattr(continuation, "patch_source",
                        lambda raw, selected: patched.read_text(encoding="utf-8"))
    monkeypatch.setattr(training_resume_adapter, "SOURCE_HASHES", (_sha(original.read_bytes()),))
    native_folder = tmp_path / "native-selection"
    native_folder.mkdir()
    inventories = [
        _inventory(value["source"], native_folder, "source_inventory"),
        _inventory(value["environment"].environment_root, native_folder, "environment_inventory"),
        _inventory(value["environment"].python_base_root, native_folder, "python_base_inventory"),
    ]
    token_root = Path(value["selection"].tokenizer_1).parent
    rows = []
    for role, slot in enumerate(("tokenizer", "tokenizer_2"), 1):
        for name, _ in TOKENIZER_FILES:
            path = token_root / slot / name
            rows.append({"index": len(rows), "purpose": "tokenizer", "slot": f"{role}/{name}",
                         "path": str(path), "state": [1, 2, path.stat().st_size, 3, 4],
                         "sha256": _sha(path.read_bytes())})
    qualification = {key: value["reference"][key] for key in
                     ("qualification_profile", "qualification_evidence_sha256", "runtime_profile")}
    qualification = {"profile": qualification["qualification_profile"],
        "evidence_sha256": qualification["qualification_evidence_sha256"],
        "runtime_profile": qualification["runtime_profile"]}
    configuration = preparation._runtime_configuration(
        value["package"].manifest, value["recipe"], value["selection"].base.path)
    request = {"schema_version": 1, "kind": readiness.KIND,
        "workspace": {"root": str(value["run_root"]), "root_identity": [1, 2], "name": "readiness"},
        "process": {"command": ["synthetic"], "inputs": rows, "contract_input_index": len(rows),
                    "inventories": inventories, "environment_profile": "local-processing-v1"},
        "selection": {"qualification": qualification, "base_id": value["selection"].base.resource_id,
            "tokenizers_root": str(token_root),
            "tokenizer_identities": [row["identity"] for row in value["reference"]["tokenizer_identities"]],
            "configuration": configuration},
        "expected_packages": {"torch": "synthetic"}, "source_revision": preparation.SOURCE_REVISION}
    device = deepcopy(value["device"])
    native = {"schema_version": 1, "kind": readiness.RESULT_KIND,
        "process_fingerprint": "a" * 64, "request_sha256": readiness.digest(request),
        "device_observation": device, "runtime": {"python_version": "3.11.14",
            "packages": {"torch": "synthetic"}}, "tokenizers": {},
        "configuration_sha256": readiness.digest(configuration), "denials": []}
    evidence = {"schema_version": 1, "kind": readiness.RECEIPT_KIND,
        "plan": {}, "request": request, "native": native, "native_sha256": readiness.digest(native),
        "process_journal_tip": "b" * 64, "input_verification_sha256": ["c" * 64]}
    evidence_path = native_folder / "native-readiness-evidence.json"
    evidence_path.write_bytes(readiness.canonical(evidence))
    receipt = {"path": str(evidence_path), "sha256": _sha(evidence_path.read_bytes())}
    calls = []
    monkeypatch.setattr(readiness, "validate_reference_admission",
                        lambda admission, raw: calls.append((deepcopy(admission), raw)))
    source = selection_module.PreparedTrainingSource(original, catalog, patched)
    value.update(native_receipt=receipt, prepared_source=source, readiness_calls=calls,
                 evidence=evidence, evidence_path=evidence_path)
    return value


def _select(value, **changes):
    args = {**value, **changes}
    return selection_module.TrainingExecutionSelectionService().select(
        args["package"], args["registry"], args["recipe"], args["selection"],
        args["native_receipt"], args["prepared_source"],
        expected_registry=args["registry_revision"],
        save_every_n_steps=args.get("save_every_n_steps"),
        resume_contract=args.get("resume_contract"))


def _rewrite_native(value, evidence):
    value["evidence_path"].write_bytes(readiness.canonical(evidence))
    value["native_receipt"] = {"path": str(value["evidence_path"]),
                               "sha256": _sha(value["evidence_path"].read_bytes())}


def test_constructs_valid_records_from_actual_package_registry_and_native_manifests(tmp_path, monkeypatch):
    value = _case(tmp_path, monkeypatch)
    monkeypatch.setattr("core.training_process.TrainingProcessService.execute",
                        lambda *_a, **_k: pytest.fail("selection launched a process"))
    result = _select(value)
    assert continuation.validate_contract(result.resolved) == result.resolved
    assert result.admission["base_id"] == value["selection"].base.resource_id
    assert result.admission["tokenizer_identities"] == value["reference"]["tokenizer_identities"]
    assert result.schedule["checkpoints"] <= 5
    assert result.schedule["optimizer_steps"] == (
        result.schedule["epochs"] * -(-result.schedule["epoch_batches"]
                                      // result.resolved["settings"]["gradient_accumulation_steps"]))
    assert value["readiness_calls"][0][1] == value["evidence_path"].read_bytes()
    changed = result.admission
    changed["base_id"] = "sha256:" + "f" * 64
    assert result.admission["base_id"] == value["selection"].base.resource_id


def test_expert_interval_and_resume_require_exact_resolved_contract(tmp_path, monkeypatch):
    value = _case(tmp_path, monkeypatch)
    first = _select(value, save_every_n_steps=1)
    assert first.schedule["checkpoints"] == first.schedule["optimizer_steps"]
    resumed = _select(value, save_every_n_steps=1, resume_contract=first.resolved)
    assert resumed.schedule["mode"] == "resume" and resumed.resolved == first.resolved
    other_settings = deepcopy(first.resolved["settings"])
    other_settings["seed"] += 1
    other = continuation.resolved_contract(first.resolved["prerequisite"], other_settings,
        first.resolved["epoch_batches"], first.resolved["dataset_order_sha256"],
        first.resolved["prepared_source"])
    with pytest.raises(selection_module.TrainingExecutionSelectionError,
                       match="resume_contract_changed"):
        _select(value, save_every_n_steps=1, resume_contract=other)
    with pytest.raises(selection_module.TrainingExecutionSelectionError,
                       match="checkpoint_interval_invalid"):
        _select(value, save_every_n_steps=3)


@pytest.mark.parametrize("fault", ("base", "registry", "package", "recipe", "configuration", "tokenizers",
                                    "inventory", "source", "receipt"))
def test_changed_selected_facts_hold_before_contract_return(tmp_path, monkeypatch, fault):
    value = _case(tmp_path, monkeypatch)
    if fault == "base":
        Path(value["selection"].base.path).write_bytes(b"changed")
    elif fault == "registry":
        value["registry_revision"] = "f" * 64
    elif fault == "package":
        (value["package"].destination / preparation.MANIFEST_NAME).write_bytes(b"{}")
    elif fault == "recipe":
        value["recipe"] = replace(value["recipe"], rank=16)
    elif fault == "configuration":
        evidence = deepcopy(value["evidence"])
        evidence["request"]["selection"]["configuration"]["seed"] += 1
        _rewrite_native(value, evidence)
    elif fault == "tokenizers":
        value["selection"] = replace(value["selection"], tokenizer_1=value["selection"].tokenizer_2)
    elif fault == "inventory":
        (value["environment"].environment_root / "changed.txt").write_text("changed", encoding="utf-8")
    elif fault == "source":
        value["prepared_source"].patched.write_bytes(b"changed")
    else:
        value["evidence_path"].write_bytes(b"{}")
    with pytest.raises((selection_module.TrainingExecutionSelectionError, ValueError, RuntimeError)):
        _select(value)


def test_early_cancellation_returns_no_records(tmp_path, monkeypatch):
    value = _case(tmp_path, monkeypatch)
    with pytest.raises(InterruptedError):
        selection_module.TrainingExecutionSelectionService().select(
            value["package"], value["registry"], value["recipe"], value["selection"],
            value["native_receipt"], value["prepared_source"],
            expected_registry=value["registry_revision"], should_cancel=lambda: True)
