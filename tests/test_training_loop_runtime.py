"""Schema-17 receipt, process-fault, and retained-output checks."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from io import BytesIO
import zipfile

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_runtime_qualification as runtime
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError, TrainingProcessService, TrainingRunJournal
from test_training_runtime_qualification import installation
from test_training_model_loading_runtime import parser_checks, result_value
from test_training_loop import _report


def test_training_loop_bundle_is_deterministic_and_contains_only_bound_sources():
    first = runtime.training_loop_bundle()
    assert first == runtime.training_loop_bundle()
    with zipfile.ZipFile(BytesIO(first)) as archive:
        expected = {"_collectigen_training_loop/__init__.py"} | {
            "_collectigen_training_loop/" + path.name for path in runtime.TRAINING_LOOP_CODE
        }
        assert set(archive.namelist()) == expected
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())


def test_schema17_preparation_pins_utf8_before_the_probe_script(installation, tmp_path):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    base = tmp_path / "generated base"
    (base / "Lib").mkdir(parents=True)
    (base / "python.exe").write_bytes(b"synthetic executable; never launched")
    (environment / "pyvenv.cfg").write_text("home = " + str(base), encoding="utf-8")
    (environment / "native.dll").write_bytes(b"synthetic software bytes")
    software = service.inspect_software(inspection, base)
    plan, request = service.prepare_parser(
        inspection, root, software=software, synthetic_training_loop=True
    )
    assert request["schema_version"] == 17
    assert plan.command[:6] == (inspection.interpreter, "-I", "-S", "-B", "-X", "utf8")
    assert plan.command[6:] == (
        str(plan.destination.parent / ("parser-inputs-" + request["nonce"]) / runtime.PROBE.name),
        str(plan.destination.parent / ("parser-inputs-" + request["nonce"]) / "request.json"),
    )


@pytest.mark.parametrize("fault", (
    "success", "native_hash", "profile", "controls", "old_packet", "malformed",
    "network_denial", "file_denial", "receipts", "base_changed", "output_changed",
    "held", "held_checks", "runtime_changed", "tree",
))
def test_schema17_binds_exact_generated_loop_without_granting_selected_training(
    installation, monkeypatch, fault
):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    prepared = TrainingProcessService().prepare(
        root, "run", (sys.executable, "-c", "pass"), inputs=(),
        preview_fingerprint=inspection.fingerprint, environment_profile="local-processing-v1"
    )
    prepared.destination.mkdir()
    (prepared.destination / "events").mkdir()
    plan = SimpleNamespace(
        destination=prepared.destination, fingerprint=prepared.fingerprint,
        schema_version=3, environment_profile="local-processing-v1", inventories=(True, True)
    )
    request = {"schema_version": 17, "nonce": "a" * 32, "environment_profile": "local-processing-v1"}
    checks, loop = parser_checks(), _report()
    value = result_value(request, checks, None)
    value.pop("model_loading_checks")
    value.update(
        training_loop_checks=deepcopy(loop), reason="generated_training_loop_only",
        environment_profile="local-processing-v1",
        local_processing_checks=runtime.native_connectivity_checks(17),
    )
    if fault == "profile":
        plan.environment_profile = "diagnostic-offline-v1"
    elif fault == "controls":
        value["local_processing_checks"]["loopback_after_training"] = 1
    elif fault == "old_packet":
        value.pop("training_loop_checks")
    elif fault == "malformed":
        value["training_loop_checks"] = []
    elif fault == "network_denial":
        value["blocked_operations"] = ["socket.__new__"]
    elif fault == "file_denial":
        value["blocked_operations"] = ["external_or_model_read_denied"]
    elif fault == "base_changed":
        value["training_loop_checks"]["base_models"]["unet"]["after_sha256"] = "0" * 64
    held = fault in {"held", "held_checks"}
    if held:
        value.update(
            status="held", reason="training_loop_failed", checks=None,
            local_processing_checks=None, native_observation_sha256="",
            training_loop_checks=None if fault == "held" else loop,
        )
    result = SimpleNamespace(
        status="failed" if held else "exited_unverified", exit_code=2 if held else 0,
        tree_stopped=fault != "tree", destination=plan.destination, journal_tip="f" * 64,
    )
    receipts = ["1" * 64, "2" * 64, "3" * 64] if fault != "receipts" else ["1" * 64]
    rows = [
        {"details": {"plan": json.loads(runtime._bytes(TrainingProcessService._receipt(prepared)))}},
        {"state": result.status, "details": {
            "exit_code": result.exit_code, "tree_stopped": result.tree_stopped,
            "input_verification_sha256": receipts,
            "native_observation_sha256": value["native_observation_sha256"],
        }},
    ]
    monkeypatch.setattr(TrainingProcessService, "_receipt", lambda *args: rows[0]["details"]["plan"])
    monkeypatch.setattr(TrainingRunJournal, "read", lambda *args: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, "verified_receipt_hashes", lambda *args: receipts)
    monkeypatch.setattr(runtime, "_read", lambda *args, **kwargs: runtime._bytes(value))

    def outputs(actual, work):
        assert actual == loop and work == plan.destination / "work"
        if fault == "output_changed":
            raise ValueError("changed_generated_output")

    monkeypatch.setattr(runtime, "verify_loop_outputs", outputs)
    observed = []

    def verify(_, __, combined, ___):
        assert combined == {
            "parser": checks,
            "training_loop": loop,
            "local_processing": runtime.native_connectivity_checks(17),
        }
        observed.append(True)
        if fault == "native_hash":
            raise ValueError("stale_native")
        return {"synthetic_unit_only": True}

    monkeypatch.setattr(runtime, "verify_observation", verify)
    checked = service.verify_result(inspection, plan, result, request)
    assert checked["execution_ready"] is False
    assert checked["selected_training_started"] is False
    assert "training_started" not in checked
    if fault in {"success", "file_denial", "runtime_changed"}:
        assert checked["generated_training_loop_verified"] is True
        assert checked["training_loop_checks"] == loop
        assert observed == [True]
        if fault == "runtime_changed":
            monkeypatch.setattr(service, "verify_result", lambda *args: deepcopy(checked))
            owner = SimpleNamespace(execute=lambda *args, **kwargs: result)
            checked, _ = service.execute_prepared(
                inspection, plan, request, None, process_service=owner,
                reinspect=lambda: replace(inspection, blockers=("changed",)),
            )
        else:
            return
    assert checked["status"] == "held"
    assert checked["generated_training_loop_verified"] is False
    assert checked["training_loop_checks"] is None
    assert checked["local_processing_checks"] is None


@pytest.mark.parametrize("options", (
    {},
    {"prepare": True},
    {"prepare": True, "python_base": "base", "synthetic_unet_step": True},
    {"prepare": True, "python_base": "base", "selected_tokenizers": {}},
    {"prepare": True, "python_base": "base", "native_model_loading": True},
))
def test_training_loop_selection_requires_exclusive_prepared_software(installation, options):
    _, source, environment, root, _ = installation
    with pytest.raises(TrainingProcessError, match="generated GPU step"):
        ContainedRuntimeQualificationService().preflight(
            source, environment, root, None, synthetic_training_loop=True, **options
        )


@pytest.mark.skipif(os.name != "nt", reason="Windows process ownership")
@pytest.mark.parametrize("fault", (
    "unbound_success", "network", "malformed", "model_read", "handled_read",
    "capacity", "precision", "crash", "cancel", "deadline",
))
def test_schema17_owned_child_holds_faults_and_keeps_local_connectivity(
    installation, tmp_path, fault
):
    service, source, environment, root, _ = installation
    contract = tmp_path / "parser.py"
    contract.write_text(
        runtime.CONTRACT.read_text(encoding="utf-8")
        + "\nPYTHON_VERSIONS = {" + repr(sys.version_info[:2]) + "}\n",
        encoding="utf-8",
    )
    site = environment / "Lib/site-packages"
    (site / "torch.py").write_text("# generated fake\n", encoding="utf-8")
    (site / "transformers.py").write_text("# generated fake\n", encoding="utf-8")
    (site / "safetensors").mkdir()
    (site / "safetensors/__init__.py").write_text("", encoding="utf-8")
    (site / "safetensors/torch.py").write_text("", encoding="utf-8")
    (site / "PIL").mkdir()
    (site / "PIL/__init__.py").write_text("", encoding="utf-8")
    (site / "PIL/Image.py").write_text("", encoding="utf-8")
    (source / "library/__init__.py").write_text("", encoding="utf-8")
    (source / "library/sdxl_model_util.py").write_text("", encoding="utf-8")
    (source / "library/strategy_sdxl.py").write_text("", encoding="utf-8")
    effect = {
        "network": "import socket\ns = socket.socket(); s.bind(('127.0.0.1', 0)); s.close()",
        "model_read": "(work / 'unselected.safetensors').read_bytes()",
        "handled_read": "try: (work / 'unselected.safetensors').read_bytes()\nexcept PermissionError: pass",
        "crash": "raise RuntimeError('synthetic exception marker')",
        "cancel": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        "deadline": "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }.get(fault, "pass")
    gate = (
        "raise ValueError('unet_step_gpu_capacity_held')" if fault == "capacity"
        else "raise ValueError('unet_step_cuda_precision_unavailable')" if fault == "precision"
        else "pass"
    )
    returned = "None" if fault == "malformed" else repr(_report())
    code = (
        "def filenames(): return ()\n"
        "def device_gate(torch):\n    " + gate + "\n"
        "def probe_loop(*args):\n    work = args[-1]\n    "
        + effect.replace("\n", "\n    ") + "\n    return " + returned + "\n"
    )
    bundle = tmp_path / "loop.zip"
    with zipfile.ZipFile(bundle, "w") as archive:
        archive.writestr("_collectigen_training_loop/__init__.py", "")
        archive.writestr("_collectigen_training_loop/training_loop_contract.py", code)
    catalog = tmp_path / "generated-loop-catalog.json"
    catalog.write_bytes(b"{}")
    protocol = tmp_path / "protocol.py"
    protocol.write_text("def wait_for_observation(*args): return 'a' * 64\n", encoding="utf-8")
    request = {
        "schema_version": 17,
        "nonce": "a" * 32,
        "source_revision": runtime.SOURCE_REVISION,
        "source": str(source),
        "site_packages": str(site),
        "contract": str(contract),
        "training_loop_bundle": str(bundle),
        "training_loop_catalog": str(catalog),
        "environment_profile": "local-processing-v1",
        "runtime_roots": {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix},
        "native_observation": {"mapping": "generated-unit-only", "protocol": str(protocol)},
    }
    request_path = tmp_path / "request.json"
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(
        root, "run", (sys.executable, "-I", "-S", "-B", "-X", "utf8", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, contract, bundle, catalog, protocol, request_path),
        environment_profile="local-processing-v1", preview_fingerprint="b" * 64,
        timeout_seconds=2 if fault == "deadline" else 20,
    )
    try:
        result = process.execute(
            plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / "work/ready").exists()) if fault == "cancel" else None,
        )
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["generated_training_loop_verified"] is False
    assert checked["status"] == "held"
    artifact = plan.destination / "work/parser-result.json"
    if fault in {"cancel", "deadline"}:
        assert (plan.destination / "work/ready").exists()
        assert not artifact.exists()
        assert result.status == ("cancelled" if fault == "cancel" else "failed")
        return
    raw = artifact.read_bytes()
    value = json.loads(raw)
    assert b"synthetic exception marker" not in raw
    if fault in {"unbound_success", "network", "malformed"}:
        assert value["status"] == "parser_checked"
        assert value["local_processing_checks"] == runtime.native_connectivity_checks(17)
        assert (value["training_loop_checks"] is None) == (fault == "malformed")
    else:
        assert value["training_loop_checks"] is None
        assert value["status"] == "held"
        assert value["reason"] == {
            "model_read": "external_or_model_read_denied",
            "handled_read": "training_loop_boundary_failed",
            "capacity": "unet_step_gpu_capacity_held",
            "precision": "unet_step_cuda_precision_unavailable",
            "crash": "training_loop_failed",
        }[fault]


@pytest.mark.parametrize("fault", ("success", "size", "hash", "missing", "directory"))
def test_three_retained_outputs_require_exact_stable_files(tmp_path, fault):
    value = _report()
    for filename, row in zip(runtime.training_loop.filenames(), value["checkpoints"]):
        raw = ("generated-" + filename).encode("ascii")
        (tmp_path / filename).write_bytes(raw)
        row.update(output_bytes=len(raw), output_sha256=runtime._sha(raw))
    assert {path.name for path in tmp_path.iterdir()} == set(runtime.training_loop.filenames())
    path = tmp_path / runtime.training_loop.filenames()[0]
    if fault == "size":
        path.write_bytes(path.read_bytes() + b"changed")
    elif fault == "hash":
        path.write_bytes(b"x" * path.stat().st_size)
    elif fault in {"missing", "directory"}:
        path.unlink()
    if fault == "directory":
        path.mkdir()
    if fault == "success":
        runtime.verify_loop_outputs(value, tmp_path)
    else:
        with pytest.raises((ValueError, OSError, TrainingProcessError)):
            runtime.verify_loop_outputs(value, tmp_path)
