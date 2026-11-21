"""Schema-6 synthetic model-layout boundary tests.

The child fixtures below are generated stand-ins only.  They deliberately do
not claim a real software inventory, native observation, or model load.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_model_contract as model
from core import training_runtime_qualification as runtime
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_runtime_qualification import installation


def generated_catalog():
    """A bounded catalog fixture satisfying the production catalog validator."""
    tensors = {}
    for prefix in model.PREFIXES:
        for number in range(250):
            tensors[f"{prefix}generated_{number}.weight"] = [1]
    tensors.update({
        model.PREFIXES[0] + "input_blocks.0.0.weight": [320, 4, 3, 3],
        model.PREFIXES[1] + "text_model.embeddings.token_embedding.weight": [49408, 768],
        model.PREFIXES[2] + "token_embedding.weight": [49408, 1280],
    })
    return model.validate_catalog({"schema_version": 1, "profile": model.PROFILE,
        "source_revision": model.SOURCE_REVISION, "tensors": tensors})


def parser_checks():
    return {"cases": [{"requested_sha256": runtime._sha(runtime._bytes(config)),
                         "effective_sha256": "b" * 64}
                        for config in runtime.synthetic_configurations()],
            "parser_destinations": 198, "defaults_sha256": "c" * 64,
            "unknown_cli_rejected": True}


def result_value(request, checks, model_checks):
    return {"schema_version": 1, "nonce": request["nonce"],
        "request_sha256": runtime._sha(runtime._bytes(request)),
        "source_revision": runtime.SOURCE_REVISION, "status": "parser_checked",
        "reason": "generated_meta_model_layout_only", "checks": checks,
        "execution_ready": False, "python_version": "3.11.14",
        "denied_operation": "none", "failure_site": "", "blocked_operations": [],
        "software_roots_checked": True, "native_observation_sha256": "d" * 64,
        "model_layout_checks": model_checks}


@pytest.mark.parametrize("fault", ("success", "missing_catalog", "malformed_catalog",
                                  "stale_catalog", "stale_checks"))
def test_schema6_binds_parser_and_layout_and_holds_all_bad_catalog_evidence(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / "events").mkdir()
    request = {"schema_version": 6, "nonce": "a" * 32}
    catalog = generated_catalog()
    model_checks = model.layout_report(catalog)
    checks = parser_checks()
    value = result_value(request, checks, model_checks)
    if fault == "stale_checks":
        value["model_layout_checks"] = {**model_checks, "tensor_count": model_checks["tensor_count"] + 1}
    alternate = deepcopy(catalog)
    alternate["tensors"][model.PREFIXES[3] + "generated_0.weight"] = [2]
    alternate = model.validate_catalog(alternate)
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
                             destination=plan.destination, journal_tip="f" * 64)
    rows = [{"details": {"plan": json.loads(runtime._bytes(TrainingProcessService._receipt(plan)))}},
            {"state": result.status, "details": {"exit_code": 0, "tree_stopped": True,
             "input_verification_sha256": ["1" * 64], "native_observation_sha256": "d" * 64}}]
    monkeypatch.setattr(TrainingRunJournal, "read", lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, "verified_receipt_hashes", lambda *a: ["1" * 64])
    parser_result = plan.destination / "work" / "parser-result.json"
    catalog_path = plan.destination / "work" / model.CATALOG_FILE
    def read(path, **_):
        path = Path(path)
        if path == parser_result:
            return runtime._bytes(value)
        if path == catalog_path:
            if fault == "missing_catalog":
                raise FileNotFoundError(path)
            if fault == "malformed_catalog":
                return b"{}"
            return model.canonical(alternate if fault == "stale_catalog" else catalog)
        raise AssertionError(path)
    monkeypatch.setattr(runtime, "_read", read)
    observed = []
    def verify(_, __, combined, ___):
        observed.append(deepcopy(combined))
        assert combined == {"parser": checks, "model_layout": model_checks}
        return {"synthetic_unit_only": True}
    monkeypatch.setattr(runtime, "verify_observation", verify)
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint, inventories=(True,))
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *a: rows[0]["details"]["plan"])
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert not checked["execution_ready"] and not checked["runtime_code_verified"]
    if fault == "success":
        assert observed == [{"parser": checks, "model_layout": model_checks}]
        assert checked["status"] == "parser_checked"
        assert checked["synthetic_model_layout_verified"] is True
        return
    assert not observed and checked["status"] == "held"
    assert checked["model_layout_checks"] is None
    assert checked["synthetic_model_layout_verified"] is False


def test_schema6_reinspection_change_clears_layout_authority(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, "run", (sys.executable, "-c", "pass"),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    checked = {**inspection.summary(), "status": "parser_checked", "reason": "generated_meta_model_layout_only",
        "checks": parser_checks(), "model_layout_checks": model.layout_report(generated_catalog()),
        "synthetic_model_layout_verified": True, "execution_ready": False,
        "runtime_code_verified": False}
    result = SimpleNamespace(status="exited_unverified", exit_code=0, tree_stopped=True,
                             destination=plan.destination, journal_tip="f" * 64)
    monkeypatch.setattr(service, "verify_result", lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, "inspect", lambda *a, **k: replace(inspection, blockers=("changed",)))
    owner = SimpleNamespace(execute=lambda *a, **k: result)
    held, _ = service.execute_prepared(inspection, plan, {"schema_version": 6}, None,
        process_service=owner)
    assert held["status"] == "held" and held["reason"] == "runtime_changed"
    assert held["model_layout_checks"] is None
    assert held["synthetic_model_layout_verified"] is False
    assert not held["execution_ready"] and not held["runtime_code_verified"]


def generated_model_contract(path, effect):
    """Write a standalone contract which only creates generated catalog bytes."""
    path.write_text("""import hashlib, json
PREFIXES = (%r, %r, %r, %r)
CATALOG_FILE = 'generated-model-layout.json'
def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
def probe_generated_layout(module, torch, work):
    %s
    tensors = {}
    for prefix in PREFIXES:
        for number in range(250): tensors[prefix + 'generated_' + str(number) + '.weight'] = [1]
    tensors[PREFIXES[0] + 'input_blocks.0.0.weight'] = [320, 4, 3, 3]
    tensors[PREFIXES[1] + 'text_model.embeddings.token_embedding.weight'] = [49408, 768]
    tensors[PREFIXES[2] + 'token_embedding.weight'] = [49408, 1280]
    catalog = {'schema_version': 1, 'profile': %r, 'source_revision': %r, 'tensors': tensors}
    raw = canonical(catalog)
    (work / CATALOG_FILE).write_bytes(raw)
    return {'schema_version': 1, 'kind': 'sdxl_generated_model_layout', 'profile': %r,
      'catalog_sha256': hashlib.sha256(raw).hexdigest(), 'tensor_count': len(tensors),
      'group_counts': [sum(name.startswith(prefix) for name in tensors) for prefix in PREFIXES],
      'meta_roundtrip_verified': True, 'negative_cases': ['missing', 'unexpected', 'shape'],
      'model_weights_loaded': False, 'model_compatibility_verified': False,
      'offline_execution_verified': False, 'execution_ready': False}
""" % (*model.PREFIXES, effect.replace("\n", "\n    "), model.PROFILE, model.SOURCE_REVISION,
       model.PROFILE), encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows owned process")
@pytest.mark.parametrize("fault", ("unbound_success", "network", "handled_network", "cache_read",
                                  "model_read", "crash", "cancel", "deadline"))
def test_schema6_child_boundary_failures_never_promote_layout_authority(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / "generated_parser_contract.py"
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding="utf-8") +
        "\nPYTHON_VERSIONS = {" + repr(sys.version_info[:2]) + "}\n", encoding="utf-8")
    monkeypatch.setattr(runtime, "PYTHON_VERSIONS", {sys.version_info[:2]})
    site = environment / "Lib" / "site-packages"
    (site / "torch.py").write_text("# generated unit fixture\n", encoding="utf-8")
    (source / "library" / "sdxl_model_util.py").write_text("# generated unit fixture\n", encoding="utf-8")
    effects = {
        "network": "import socket; socket.socket()",
        "handled_network": "import socket\ntry: socket.socket()\nexcept PermissionError: pass",
        "cache_read": "(work / 'cache' / 'missing.json').read_bytes()",
        "model_read": "(work / 'absent.safetensors').read_bytes()",
        "crash": "raise RuntimeError('synthetic private exception marker')",
        "cancel": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        "deadline": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }
    model_contract = tmp_path / "generated_model_contract.py"
    generated_model_contract(model_contract, effects.get(fault, "pass"))
    protocol = tmp_path / "generated_protocol.py"
    protocol.write_text("def wait_for_observation(*a): return 'a' * 64\n", encoding="utf-8")
    request = {"schema_version": 6, "nonce": "a" * 32, "source_revision": runtime.SOURCE_REVISION,
        "source": str(source), "site_packages": str(site), "contract": str(parser_contract),
        "model_contract": str(model_contract),
        "runtime_roots": {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix},
        "native_observation": {"mapping": "generated-unit-only", "protocol": str(protocol)}}
    request_path = tmp_path / "request.json"
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, "run", (sys.executable, "-I", "-S", "-B", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, model_contract, protocol, request_path),
        preview_fingerprint="b" * 64, timeout_seconds=2 if fault == "deadline" else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / "work" / "ready").exists()) if fault == "cancel" else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["status"] == "held" and not checked["execution_ready"]
    assert checked["model_layout_checks"] is None
    assert checked["synthetic_model_layout_verified"] is False
    artifact = plan.destination / "work" / "parser-result.json"
    if fault in {"cancel", "deadline"}:
        assert (plan.destination / 'work/ready').exists()
        assert not artifact.exists()
        assert result.status == ('cancelled' if fault == 'cancel' else 'failed')
    else:
        assert artifact.exists()
        value = json.loads(artifact.read_bytes())
        if fault == "unbound_success":
            assert value["status"] == "parser_checked" and value["model_layout_checks"] is not None
            assert checked["reason"] == "parser_evidence_invalid"
        else:
            assert value["status"] == "held" and value["model_layout_checks"] is None
            assert value['reason'] == {
                'network': 'network_or_process_denied', 'handled_network': 'model_layout_boundary_failed',
                'cache_read': 'external_or_model_read_denied', 'model_read': 'external_or_model_read_denied',
                'crash': 'model_layout_failed'}[fault]
        assert b"synthetic private exception marker" not in artifact.read_bytes()
