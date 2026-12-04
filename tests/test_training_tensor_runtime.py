"""Schema-7 generated safetensor decoding receipt and boundary tests.

Every child dependency below is synthetic.  These tests exercise receipt,
containment and recovery authority only; they never inspect a selected model.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_tensor_contract as tensor
from core import training_runtime_qualification as runtime
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_runtime_qualification import installation


def parser_checks():
    return {
        "cases": [
            {"requested_sha256": runtime._sha(runtime._bytes(config)), "effective_sha256": "b" * 64}
            for config in runtime.synthetic_configurations()
        ],
        "parser_destinations": 198,
        "defaults_sha256": "c" * 64,
        "unknown_cli_rejected": True,
    }


def result_value(request, checks, tensor_checks):
    return {
        "schema_version": 1,
        "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)),
        "source_revision": runtime.SOURCE_REVISION,
        "status": "parser_checked",
        "reason": "generated_local_tensor_loading_only",
        "checks": checks,
        "execution_ready": False,
        "python_version": "3.11.14",
        "denied_operation": "none",
        "failure_site": "",
        "blocked_operations": [],
        "software_roots_checked": True,
        "native_observation_sha256": "d" * 64,
        "tensor_loading_checks": tensor_checks,
    }


@pytest.mark.parametrize("fault", ("success", "nonce", "count", "false_flag", "extra", "unbound_native"))
def test_schema7_binds_exact_tensor_receipt_and_native_observation(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    request = {"schema_version": 7, "nonce": "a" * 32}
    checks = parser_checks()
    tensor_checks = tensor.expected_report()
    value = result_value(request, checks, tensor_checks)
    if fault == "nonce":
        value["nonce"] = "b" * 32
    elif fault == "count":
        value["tensor_loading_checks"] = {**tensor_checks, "tensor_count": tensor_checks["tensor_count"] + 1}
    elif fault == "false_flag":
        value["tensor_loading_checks"] = {**tensor_checks, "model_weights_loaded": True}
    elif fault == "extra":
        value["tensor_loading_checks"] = {**tensor_checks, "private": "synthetic marker"}
    elif fault == "unbound_native":
        value["native_observation_sha256"] = "e" * 64
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    rows = [
        {"details": {"plan": json.loads(runtime._bytes(TrainingProcessService._receipt(plan)))}},
        {"state": result.status, "details": {"exit_code": 0, "tree_stopped": True,
            "input_verification_sha256": ["1" * 64], "native_observation_sha256": "d" * 64}},
    ]
    monkeypatch.setattr(TrainingRunJournal, "read", lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, "verified_receipt_hashes", lambda *a: ["1" * 64])
    parser_result = plan.destination / "work" / "parser-result.json"
    monkeypatch.setattr(runtime, "_read", lambda path, **_: runtime._bytes(value) if Path(path) == parser_result else pytest.fail(path))
    observed = []
    def verify(_, __, combined, ___):
        observed.append(deepcopy(combined))
        assert combined == {"parser": checks, "tensor_loading": tensor_checks}
        return {"synthetic_unit_only": True}
    monkeypatch.setattr(runtime, "verify_observation", verify)
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True,))
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *a: rows[0]["details"]["plan"])
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert not checked["execution_ready"] and not checked["runtime_code_verified"]
    if fault == "success":
        assert observed == [{"parser": checks, "tensor_loading": tensor_checks}]
        assert checked["status"] == "parser_checked"
        assert checked["synthetic_tensor_loading_verified"] is True
        assert checked["tensor_loading_checks"] == tensor_checks
        return
    assert not observed and checked["status"] == "held"
    assert checked["tensor_loading_checks"] is None
    assert checked["synthetic_tensor_loading_verified"] is False


def test_schema7_reinspection_clears_tensor_loading_authority(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    checked = {
        **inspection.summary(),
        "status": "parser_checked",
        "reason": "generated_local_tensor_loading_only",
        "checks": parser_checks(),
        "tensor_loading_checks": tensor.expected_report(),
        "synthetic_tensor_loading_verified": True,
        "execution_ready": False,
        "runtime_code_verified": False,
    }
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    monkeypatch.setattr(service, "verify_result", lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, "inspect", lambda *a, **k: replace(inspection, blockers=("changed",)))
    owner = SimpleNamespace(execute=lambda *a, **k: result)
    held, _ = service.execute_prepared(inspection, plan, {"schema_version": 7}, None, process_service=owner)
    assert held["status"] == "held" and held["reason"] == "runtime_changed"
    assert held["tensor_loading_checks"] is None
    assert held["synthetic_tensor_loading_verified"] is False
    assert not held["execution_ready"] and not held["runtime_code_verified"]


@pytest.mark.parametrize("fault", ("null", "non_null"))
def test_schema7_exit2_receipt_requires_null_tensor_loading_evidence(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    request = {"schema_version": 7, "nonce": "a" * 32}
    value = {
        "schema_version": 1,
        "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)),
        "source_revision": runtime.SOURCE_REVISION,
        "status": "held",
        "reason": "tensor_loading_failed",
        "checks": None,
        "execution_ready": False,
        "python_version": "3.11.14",
        "denied_operation": "none",
        "failure_site": "",
        "blocked_operations": [],
        "software_roots_checked": True,
        "native_observation_sha256": "",
        "tensor_loading_checks": None if fault == "null" else tensor.expected_report(),
    }
    result = SimpleNamespace(status="failed", exit_code=2, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    rows = [
        {"details": {"plan": json.loads(runtime._bytes(TrainingProcessService._receipt(plan)))}},
        {"state": result.status, "details": {"exit_code": 2, "tree_stopped": True,
            "input_verification_sha256": ["1" * 64], "native_observation_sha256": ""}},
    ]
    monkeypatch.setattr(TrainingRunJournal, "read", lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, "verified_receipt_hashes", lambda *a: ["1" * 64])
    parser_result = plan.destination / "work" / "parser-result.json"
    monkeypatch.setattr(runtime, "_read", lambda path, **_: runtime._bytes(value) if Path(path) == parser_result else pytest.fail(path))
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True,))
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *a: rows[0]["details"]["plan"])
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked["tensor_loading_checks"] is None
    assert checked["synthetic_tensor_loading_verified"] is False
    if fault == "null":
        assert checked["status"] == "held" and checked["reason"] == "tensor_loading_failed"
    else:
        assert checked["status"] == "held" and checked["reason"] == "parser_evidence_invalid"


def generated_tensor_contract(path, effect):
    """Create a path-free schema-7 child double with the production report."""
    path.write_text("""def filenames():
    return (%r, %r, %r, %r, %r, %r, %r, %r)
def probe_generated_tensors(safetensors, torch, workspace, error_type):
    work = workspace
    %s
    return %r
""" % (*tensor.filenames(), effect.replace("\n", "\n    "), tensor.expected_report()), encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows owned process")
@pytest.mark.parametrize("fault", ("unbound_success", "network", "handled_network", "cache_read",
    "model_read", "crash", "cancel", "deadline"))
def test_schema7_child_boundary_failures_hold_tensor_authority(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / "generated_parser_contract.py"
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding="utf-8") +
        "\nPYTHON_VERSIONS = {" + repr(sys.version_info[:2]) + "}\n", encoding="utf-8")
    monkeypatch.setattr(runtime, "PYTHON_VERSIONS", {sys.version_info[:2]})
    site = environment / "Lib" / "site-packages"
    (site / "torch.py").write_text("# generated unit fixture\n", encoding="utf-8")
    package = site / "safetensors"
    package.mkdir()
    (package / "__init__.py").write_text("class SafetensorError(Exception): pass\n", encoding="utf-8")
    (package / "torch.py").write_text("def load(raw): return {}\n", encoding="utf-8")
    effects = {
        "network": "import socket; socket.socket()",
        "handled_network": "import socket\ntry: socket.socket()\nexcept PermissionError: pass",
        "cache_read": "(work / 'cache' / 'missing.json').read_bytes()",
        "model_read": "(work / 'unselected.safetensors').read_bytes()",
        "crash": "raise RuntimeError('synthetic private exception marker')",
        "cancel": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        "deadline": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }
    tensor_contract = tmp_path / "generated_tensor_contract.py"
    generated_tensor_contract(tensor_contract, effects.get(fault, "pass"))
    protocol = tmp_path / "generated_protocol.py"
    protocol.write_text("def wait_for_observation(*a): return 'a' * 64\n", encoding="utf-8")
    request = {
        "schema_version": 7,
        "nonce": "a" * 32,
        "source_revision": runtime.SOURCE_REVISION,
        "source": str(source),
        "site_packages": str(site),
        "contract": str(parser_contract),
        "tensor_contract": str(tensor_contract),
        "runtime_roots": {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix},
        "native_observation": {"mapping": "generated-unit-only", "protocol": str(protocol)},
    }
    request_path = tmp_path / "request.json"
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, "run", (sys.executable, "-I", "-S", "-B", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, tensor_contract, protocol, request_path),
        preview_fingerprint="b" * 64, timeout_seconds=2 if fault == "deadline" else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / "work" / "ready").exists()) if fault == "cancel" else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["status"] == "held" and not checked["execution_ready"]
    assert checked["tensor_loading_checks"] is None
    assert checked["synthetic_tensor_loading_verified"] is False
    artifact = plan.destination / "work" / "parser-result.json"
    if fault in {"cancel", "deadline"}:
        assert (plan.destination / "work" / "ready").exists()
        assert not artifact.exists()
        assert result.status == ("cancelled" if fault == "cancel" else "failed")
        return
    assert artifact.exists()
    value = json.loads(artifact.read_bytes())
    if fault == "unbound_success":
        assert value["status"] == "parser_checked" and value["tensor_loading_checks"] is not None
        assert checked["reason"] == "parser_evidence_invalid"
    else:
        assert value["status"] == "held" and value["tensor_loading_checks"] is None
        assert value["reason"] == {
            "network": "network_or_process_denied",
            "handled_network": "tensor_loading_boundary_failed",
            "cache_read": "external_or_model_read_denied",
            "model_read": "external_or_model_read_denied",
            "crash": "tensor_loading_failed",
        }[fault]
    assert b"synthetic private exception marker" not in artifact.read_bytes()
