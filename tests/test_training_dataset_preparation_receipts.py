"""Schema-11 selected-package preparation receipt and revocation tests.

These tests use generated package metadata and synthetic process receipts only.
They do not launch a native helper or inspect an installed trainer runtime.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core import training_dataset_preparation as preparation
from core import training_runtime_qualification as runtime
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_dataset_preparation import package_fixture
from test_training_runtime_qualification import installation


def _parser_checks():
    return {
        "cases": [
            {"requested_sha256": runtime._sha(runtime._bytes(config)), "effective_sha256": "b" * 64}
            for config in runtime.synthetic_configurations()
        ],
        "parser_destinations": 198,
        "defaults_sha256": "c" * 64,
        "unknown_cli_rejected": True,
    }


def _request(tmp_path):
    package, selection = package_fixture(tmp_path)
    summary = preparation.assess_manifest(package.manifest)
    selected = {
        "package": str(tmp_path / "owned-replica"),
        "binding": preparation.binding(selection),
        "summary": summary,
        "code_bundle": str(tmp_path / "preparation-code.zip"),
    }
    return {"schema_version": 11, "nonce": "a" * 32, "dataset_preparation": selected}


def _result_value(request, checks, preparation_checks):
    return {
        "schema_version": 1,
        "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)),
        "source_revision": runtime.SOURCE_REVISION,
        "status": "parser_checked",
        "reason": "selected_package_preparation_only",
        "checks": checks,
        "execution_ready": False,
        "python_version": "3.11.14",
        "denied_operation": "none",
        "failure_site": "",
        "blocked_operations": [],
        "software_roots_checked": True,
        "native_observation_sha256": "d" * 64,
        "dataset_preparation_checks": preparation_checks,
    }


def _prepared_plan(root, inspection):
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    return plan


def _journal(monkeypatch, plan, result, *, native="d" * 64):
    rows = [
        {"details": {"plan": json.loads(runtime._bytes(TrainingProcessService._receipt(plan)))}},
        {"state": result.status, "details": {"exit_code": result.exit_code, "tree_stopped": True,
            "input_verification_sha256": ["1" * 64], "native_observation_sha256": native}},
    ]
    monkeypatch.setattr(TrainingRunJournal, "read", lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, "verified_receipt_hashes", lambda *a: ["1" * 64])
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *a: rows[0]["details"]["plan"])
    return rows


@pytest.mark.parametrize("fault", ("success", "nonce", "binding", "authority", "extra", "unbound_native"))
def test_schema11_binds_exact_preparation_receipt_and_never_enables_training(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checks = _parser_checks()
    preparation_checks = preparation.expected_report(request["dataset_preparation"])
    value = _result_value(request, checks, preparation_checks)
    if fault == "nonce":
        value["nonce"] = "b" * 32
    elif fault == "binding":
        value["dataset_preparation_checks"] = deepcopy(preparation_checks)
        value["dataset_preparation_checks"]["binding"]["package_fingerprint"] = "0" * 64
    elif fault == "authority":
        value["dataset_preparation_checks"] = {**preparation_checks, "selected_dataset_verified": True}
    elif fault == "extra":
        value["dataset_preparation_checks"] = {**preparation_checks, "private": "generated marker"}
    elif fault == "unbound_native":
        value["native_observation_sha256"] = "e" * 64
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    _journal(monkeypatch, plan, result)
    parser_result = plan.destination / "work" / "parser-result.json"
    monkeypatch.setattr(runtime, "_read", lambda path, **_: runtime._bytes(value) if Path(path) == parser_result else pytest.fail(path))
    observed = []
    def verify(_, __, combined, ___):
        observed.append(deepcopy(combined))
        assert combined == {"parser": checks, "dataset_preparation": preparation_checks}
        return {"generated_unit_only": True}
    monkeypatch.setattr(runtime, "verify_observation", verify)
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True, True, True))
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked["execution_ready"] is False
    if fault == "success":
        assert observed == [{"parser": checks, "dataset_preparation": preparation_checks}]
        assert checked["status"] == "parser_checked"
        assert checked["package_preparation_verified"] is True
        assert checked["dataset_preparation_checks"] == preparation_checks
        assert checked["dataset_preparation_checks"]["selected_dataset_verified"] is False
        assert checked["dataset_preparation_checks"]["model_compatibility_verified"] is False
        assert checked["dataset_preparation_checks"]["offline_execution_verified"] is False
        return
    assert not observed and checked["status"] == "held"
    assert checked["package_preparation_verified"] is False
    assert checked["dataset_preparation_checks"] is None


@pytest.mark.parametrize("fault", ("null", "non_null"))
def test_schema11_exit2_receipt_requires_null_preparation_evidence(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    value = _result_value(request, None, None if fault == "null" else preparation.expected_report(request["dataset_preparation"]))
    value.update(status="held", reason="dataset_preparation_failed", checks=None, native_observation_sha256="")
    result = SimpleNamespace(status="failed", exit_code=2, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    _journal(monkeypatch, plan, result, native="")
    parser_result = plan.destination / "work" / "parser-result.json"
    monkeypatch.setattr(runtime, "_read", lambda path, **_: runtime._bytes(value) if Path(path) == parser_result else pytest.fail(path))
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True, True, True))
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked["dataset_preparation_checks"] is None
    assert checked["package_preparation_verified"] is False
    if fault == "null":
        assert checked["status"] == "held" and checked["reason"] == "dataset_preparation_failed"
    else:
        assert checked["status"] == "held" and checked["reason"] == "parser_evidence_invalid"


def test_schema11_reinspection_clears_preparation_authority(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checked = {
        **inspection.summary(), "status": "parser_checked", "reason": "selected_package_preparation_only",
        "checks": _parser_checks(), "dataset_preparation_checks": preparation.expected_report(request["dataset_preparation"]),
        "package_preparation_verified": True, "execution_ready": False, "runtime_code_verified": False,
    }
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    monkeypatch.setattr(service, "verify_result", lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, "inspect", lambda *a, **k: replace(inspection, blockers=("changed",)))
    owner = SimpleNamespace(execute=lambda *a, **k: result)
    held, _ = service.execute_prepared(inspection, plan, request, None, process_service=owner)
    assert held["status"] == "held" and held["reason"] == "runtime_changed"
    assert held["dataset_preparation_checks"] is None
    assert held["package_preparation_verified"] is False
    assert held["execution_ready"] is False and held["runtime_code_verified"] is False


import os
from zipfile import ZIP_DEFLATED, ZipFile
from core.background_jobs import BackgroundJobManager


def generated_preparation_bundle(path, effect, expected):
    """Create a staged ZIP package with the schema-11 probe signature."""
    source = """def expected_report(request):
    return %r
def validate_report(value, request):
    if value != expected_report(request): raise ValueError('dataset_package_report_changed')
    return value
def probe_package(config_module, entry_module, dataset_module, torch, np, Image, request, work):
    %s
    return expected_report(request)
""" % (expected, effect.replace("\n", "\n    "))
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as archive:
        archive.writestr("_collectigen_preparation/__init__.py", b"")
        archive.writestr("_collectigen_preparation/training_dataset_preparation.py", source)


@pytest.mark.skipif(os.name != "nt", reason="Windows owned process")
@pytest.mark.parametrize("fault", ("unbound_success", "network", "handled_network", "cache_read",
    "model_read", "crash", "cancel", "deadline"))
def test_schema11_child_boundary_failures_hold_preparation_authority(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / "generated_parser_contract.py"
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding="utf-8") +
        "\nPYTHON_VERSIONS = {" + repr(sys.version_info[:2]) + "}\n", encoding="utf-8")
    monkeypatch.setattr(runtime, "PYTHON_VERSIONS", {sys.version_info[:2]})
    site = environment / "Lib" / "site-packages"
    (site / "torch.py").write_text("# generated unit fixture\n", encoding="utf-8")
    (site / "numpy.py").write_text("# generated unit fixture\n", encoding="utf-8")
    library = source / "library"
    for name in ("config_util.py", "dataset.py"):
        (library / name).write_text("# generated unit fixture\n", encoding="utf-8")
    package_by_fault = {
        "network": "import socket; socket.socket()",
        "handled_network": "import socket\ntry: socket.socket()\nexcept PermissionError: pass",
        "cache_read": "(work / 'cache' / 'missing.json').read_bytes()",
        "model_read": "(work / 'unselected.safetensors').read_bytes()",
        "crash": "raise RuntimeError('synthetic private exception marker')",
        "cancel": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        "deadline": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }
    bundle = tmp_path / "generated_preparation_bundle.zip"
    selected_request = _request(tmp_path)["dataset_preparation"]
    generated_preparation_bundle(bundle, package_by_fault.get(fault, "pass"), preparation.expected_report(selected_request))
    (site / "PIL").mkdir()
    (site / "PIL/__init__.py").write_text("# generated", encoding="utf-8")
    (site / "PIL/Image.py").write_text("# generated", encoding="utf-8")
    protocol = tmp_path / "generated_protocol.py"
    protocol.write_text("def wait_for_observation(*a): return 'a' * 64\n", encoding="utf-8")
    request = {
        "schema_version": 11, "nonce": "a" * 32, "source_revision": runtime.SOURCE_REVISION,
        "source": str(source), "site_packages": str(site), "contract": str(parser_contract),
        "dataset_preparation": {**selected_request, "code_bundle": str(bundle)},
        "runtime_roots": {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix},
        "native_observation": {"mapping": "generated-unit-only", "protocol": str(protocol)},
    }
    request_path = tmp_path / "request.json"
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, "run", (sys.executable, "-I", "-S", "-B", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, bundle, protocol, request_path),
        preview_fingerprint="b" * 64, timeout_seconds=2 if fault == "deadline" else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / "work" / "ready").exists()) if fault == "cancel" else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["status"] == "held" and not checked["execution_ready"]
    assert checked["dataset_preparation_checks"] is None
    assert checked["package_preparation_verified"] is False
    artifact = plan.destination / "work" / "parser-result.json"
    if fault in {"cancel", "deadline"}:
        assert (plan.destination / "work" / "ready").exists()
        assert not artifact.exists()
        assert result.status == ("cancelled" if fault == "cancel" else "failed")
        return
    assert artifact.exists()
    value = json.loads(artifact.read_bytes())
    if fault == "unbound_success":
        assert value["status"] == "parser_checked" and value["dataset_preparation_checks"] is not None
        assert checked["reason"] == "parser_evidence_invalid"
    else:
        assert value["status"] == "held" and value["dataset_preparation_checks"] is None
        assert value["reason"] == {
            "network": "network_or_process_denied", "handled_network": "dataset_preparation_boundary_failed",
            "cache_read": "external_or_model_read_denied", "model_read": "external_or_model_read_denied",
            "crash": "dataset_preparation_failed",
        }[fault]
    assert b"synthetic private exception marker" not in artifact.read_bytes()
