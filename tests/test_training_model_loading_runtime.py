"""Schema-8 generated full-model loading receipt and boundary tests.

Every child dependency below is generated test code.  It has no real model,
catalog, safetensors payload, or native package dependency.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import zipfile

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_model_loading_contract as loading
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


def result_value(request, checks, model_checks):
    return {
        "schema_version": 1,
        "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)),
        "source_revision": runtime.SOURCE_REVISION,
        "status": "parser_checked",
        "reason": "generated_full_model_loading_only",
        "checks": checks,
        "execution_ready": False,
        "python_version": "3.11.14",
        "denied_operation": "none",
        "failure_site": "",
        "blocked_operations": [],
        "software_roots_checked": True,
        "native_observation_sha256": "d" * 64,
        "model_loading_checks": model_checks,
    }


@pytest.mark.parametrize("fault", ("success", "nonce", "count", "hash", "true_flag", "extra", "unbound_native"))
def test_schema8_binds_exact_model_loading_receipt_and_native_observation(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    request = {"schema_version": 8, "nonce": "a" * 32}
    checks, model_checks = parser_checks(), loading.expected_report()
    value = result_value(request, checks, model_checks)
    if fault == "nonce":
        value["nonce"] = "b" * 32
    elif fault == "count":
        value["model_loading_checks"] = {**model_checks, "base_tensors": model_checks["base_tensors"] + 1}
    elif fault == "hash":
        changed = dict(model_checks["fixture_sha256"])
        changed["base"] = "0" * 64
        value["model_loading_checks"] = {**model_checks, "fixture_sha256": changed}
    elif fault == "true_flag":
        value["model_loading_checks"] = {**model_checks, "selected_model_weights_loaded": True}
    elif fault == "extra":
        value["model_loading_checks"] = {**model_checks, "private": "synthetic marker"}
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
        assert combined == {"parser": checks, "model_loading": model_checks}
        return {"synthetic_unit_only": True}
    monkeypatch.setattr(runtime, "verify_observation", verify)
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True,))
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *a: rows[0]["details"]["plan"])
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert not checked["execution_ready"] and not checked["runtime_code_verified"]
    if fault == "success":
        assert observed == [{"parser": checks, "model_loading": model_checks}]
        assert checked["status"] == "parser_checked"
        assert checked["synthetic_model_loading_verified"] is True
        assert checked["model_loading_checks"] == model_checks
        return
    assert not observed and checked["status"] == "held"
    assert checked["model_loading_checks"] is None
    assert checked["synthetic_model_loading_verified"] is False


@pytest.mark.parametrize("fault", ("null", "non_null"))
def test_schema8_exit2_receipt_requires_null_model_loading_evidence(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    request = {"schema_version": 8, "nonce": "a" * 32}
    value = {
        "schema_version": 1, "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)), "source_revision": runtime.SOURCE_REVISION,
        "status": "held", "reason": "model_loading_failed", "checks": None, "execution_ready": False,
        "python_version": "3.11.14", "denied_operation": "none", "failure_site": "",
        "blocked_operations": [], "software_roots_checked": True, "native_observation_sha256": "",
        "model_loading_checks": None if fault == "null" else loading.expected_report(),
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
    assert checked["model_loading_checks"] is None
    assert checked["synthetic_model_loading_verified"] is False
    if fault == "null":
        assert checked["status"] == "held" and checked["reason"] == "model_loading_failed"
    else:
        assert checked["status"] == "held" and checked["reason"] == "parser_evidence_invalid"


def generated_model_loading_bundle(path, effect):
    """Write a ZIP-only child contract; it has no package side effects."""
    source = """def filenames():
    return ()
def probe_generated_models(module, torch, safetensors, catalog, work):
    %s
    return %r
""" % (effect.replace("\n", "\n    "), loading.expected_report())
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("_collectigen_model_probe/__init__.py", "")
        archive.writestr("_collectigen_model_probe/training_model_loading_contract.py", source)


def test_schema8_reinspection_clears_model_loading_authority(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    checked = {
        **inspection.summary(), "status": "parser_checked", "reason": "generated_full_model_loading_only",
        "checks": parser_checks(), "model_loading_checks": loading.expected_report(),
        "synthetic_model_loading_verified": True, "execution_ready": False, "runtime_code_verified": False,
    }
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip="f" * 64)
    monkeypatch.setattr(service, "verify_result", lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, "inspect", lambda *a, **k: replace(inspection, blockers=("changed",)))
    owner = SimpleNamespace(execute=lambda *a, **k: result)
    held, _ = service.execute_prepared(inspection, plan, {"schema_version": 8}, None, process_service=owner)
    assert held["status"] == "held" and held["reason"] == "runtime_changed"
    assert held["model_loading_checks"] is None
    assert held["synthetic_model_loading_verified"] is False
    assert not held["execution_ready"] and not held["runtime_code_verified"]


@pytest.mark.skipif(os.name != "nt", reason="Windows owned process")
@pytest.mark.parametrize("native", (False, True))
@pytest.mark.parametrize("fault", ("unbound_success", "network", "handled_network", "cache_read",
    "model_read", "memory", "crash", "cancel", "deadline"))
def test_generated_child_boundary_failures_hold_model_loading_authority(installation, tmp_path, monkeypatch, fault, native):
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
    library = source / "library"
    library.mkdir(exist_ok=True)
    (library / "__init__.py").write_text("", encoding="utf-8")
    (library / "sdxl_model_util.py").write_text("# generated unit fixture\n", encoding="utf-8")
    effects = {
        "network": "import socket; socket.socket()",
        "handled_network": "import socket\ntry: socket.socket()\nexcept PermissionError: pass",
        "cache_read": "(work / 'cache' / 'missing.json').read_bytes()",
        "model_read": "(work / 'unselected.safetensors').read_bytes()",
        "memory": "raise MemoryError('synthetic private exception marker')",
        "crash": "raise RuntimeError('synthetic private exception marker')",
        "cancel": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        "deadline": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }
    bundle = tmp_path / "generated-model-loading.zip"
    generated_model_loading_bundle(bundle, effects.get(fault, "pass"))
    catalog = tmp_path / "generated-model-loading-catalog.json"
    catalog.write_bytes(b"{}")
    protocol = tmp_path / "generated_protocol.py"
    protocol.write_text("def wait_for_observation(*a): return 'a' * 64\n", encoding="utf-8")
    request = {
        "schema_version": 14 if native else 8, "nonce": "a" * 32, "source_revision": runtime.SOURCE_REVISION,
        "source": str(source), "site_packages": str(site), "contract": str(parser_contract),
        "model_loading_bundle": str(bundle), "model_loading_catalog": str(catalog),
        "runtime_roots": {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix},
        "native_observation": {"mapping": "generated-unit-only", "protocol": str(protocol)},
    }
    request_path = tmp_path / "request.json"
    if native:
        request['environment_profile'] = 'local-processing-v1'
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, "run", (sys.executable, "-I", "-S", "-B", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, bundle, catalog, protocol, request_path),
        environment_profile='local-processing-v1' if native else 'diagnostic-offline-v1',
        preview_fingerprint="b" * 64, timeout_seconds=2 if fault == "deadline" else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / "work" / "ready").exists()) if fault == "cancel" else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["status"] == "held" and not checked["execution_ready"]
    assert checked["model_loading_checks"] is None
    assert checked["synthetic_model_loading_verified"] is False
    artifact = plan.destination / "work" / "parser-result.json"
    if fault in {"cancel", "deadline"}:
        assert (plan.destination / "work" / "ready").exists()
        assert not artifact.exists()
        assert result.status == ("cancelled" if fault == "cancel" else "failed")
        return
    assert artifact.exists()
    value = json.loads(artifact.read_bytes())
    if fault == "unbound_success" or (native and fault in {"network", "handled_network"}):
        assert value["status"] == "parser_checked" and value["model_loading_checks"] is not None
        assert checked["reason"] == ("native_process_profile_mismatch" if native else "parser_evidence_invalid")
        if native:
            assert value['local_processing_checks']['loopback_before_import'] is True
            assert value['local_processing_checks']['loopback_after_loading'] is True
    else:
        assert value["status"] == "held" and value["model_loading_checks"] is None
        assert value["reason"] == {
            "network": "network_or_process_denied", "handled_network": "model_loading_boundary_failed",
            "cache_read": "external_or_model_read_denied", "model_read": "external_or_model_read_denied",
            "memory": "model_loading_failed", "crash": "model_loading_failed",
        }[fault]
    assert b"synthetic private exception marker" not in artifact.read_bytes()
