from __future__ import annotations

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
import tomllib

import pytest

from core.background_jobs import BackgroundJobManager
from core.training_process import TrainingProcessError, TrainingProcessService
from core.training_runtime_contract import configuration_toml, synthetic_configurations, validate_configuration
from core import training_runtime_qualification as runtime
from tools.qualify_training_runtime import main


@pytest.mark.parametrize("config", synthetic_configurations())
def test_strict_contract_round_trip_preserves_types(config):
    decoded = tomllib.loads(configuration_toml(config))
    assert decoded == config
    assert all(type(decoded[key]) is type(value) for key, value in config.items())


@pytest.mark.parametrize("change", [
    {"surprise": 1}, {"resume": "arbitrary.ckpt"}, {"output_config": True},
    {"general": {"max_train_epochs": 2}}, {"network_module": "untrusted.code"},
    {"network_train_unet_only": False}, {"network_dim": True}, {"network_dim": "32"},
    {"network_dim": 3}, {"network_dim": 129}, {"network_alpha": 33.0},
    {"learning_rate": 0}, {"learning_rate": float("nan")}, {"learning_rate": float("inf")},
    {"learning_rate": 10 ** 400},
    {"mixed_precision": "float32"}, {"save_precision": "no"},
    {"gradient_checkpointing": "false"}, {"cache_latents": 0},
    {"max_data_loader_n_workers": False}, {"max_train_epochs": 1.5},
    {"seed": -1}, {"save_state": True}, {"output_name": "../outside"},
    {"pretrained_model_name_or_path": ["unexpected"]},
])
def test_native_toml_type_bypass_cannot_enter_adapter_contract(change):
    with pytest.raises(ValueError):
        validate_configuration({**synthetic_configurations()[0], **change})


@pytest.fixture
def installation(tmp_path, monkeypatch):
    source = tmp_path / "synthetic source ü"
    source.mkdir()
    config = synthetic_configurations()[0]
    # A fake parser deliberately models the upstream permissive TOML namespace.
    entry = '''import argparse
def setup_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config_file')
    for key, value in VALUES.items():
        if type(value) is bool:
            parser.add_argument('--'+key, action='store_true')
        else:
            parser.add_argument('--'+key, type=type(value), default=None)
    return parser
'''
    (source / "sdxl_train_network.py").write_text("VALUES = " + repr(config) + "\n" + entry, encoding="utf-8")
    (source / "library").mkdir()
    (source / "library" / "args.py").write_text('''import argparse
import toml
from pathlib import Path
def read_config_from_file(args, parser):
    values = toml.load(args.config_file)
    result = parser.parse_args(namespace=argparse.Namespace(**values))
    result.config_file = str(Path(args.config_file).with_suffix(''))
    return result
''', encoding="utf-8")
    (source / "LICENSE.md").write_text("Synthetic parser fixture; no vendor code.", encoding="utf-8")
    catalog = tmp_path / "catalog.json"
    files = {p.relative_to(source).as_posix(): [hashlib.sha256(p.read_bytes()).hexdigest()] for p in source.rglob("*") if p.is_file()}
    catalog.write_text(json.dumps({"schema_version": 1, "source_revision": runtime.SOURCE_REVISION, "files": files}), encoding="utf-8")
    monkeypatch.setattr(runtime, "CATALOG", catalog)
    environment = tmp_path / "synthetic environment"
    (environment / "Scripts").mkdir(parents=True)
    (environment / "Scripts" / "python.exe").write_bytes(b"identity fixture, never executed")
    site = environment / "Lib" / "site-packages"
    site.mkdir(parents=True)
    for package, version in runtime.PACKAGES.items():
        path = site / (package.replace("-", "_") + "-" + (version or "1.0") + ".dist-info")
        path.mkdir()
        (path / "METADATA").write_text(f"Name: {package}\nVersion: {version or '1.0'}\n", encoding="utf-8")
    (site / "toml.py").write_text('''import json
from pathlib import Path
def load(path):
    return {key.strip(): json.loads(value) for key, value in
            (line.split('=', 1) for line in Path(path).read_text(encoding='utf-8').splitlines())}
''', encoding="utf-8")
    root = tmp_path / "synthetic jobs"
    root.mkdir()
    service = runtime.TrainingRuntimeQualificationService()
    return service, source, environment, root, catalog


def test_inspection_is_read_only_and_has_no_paths_in_summary(installation):
    service, source, environment, _, _ = installation
    before = {str(p): p.read_bytes() for p in source.rglob("*") if p.is_file()}
    record = service.inspect(source, environment)
    assert record.probe_ready and not record.summary()["execution_ready"]
    assert record.profile == "sd-scripts-requirements"
    assert not record.summary()["runtime_code_verified"]
    assert str(source) not in json.dumps(record.summary()) and str(environment) not in json.dumps(record.summary())
    assert before == {str(p): p.read_bytes() for p in source.rglob("*") if p.is_file()}


def test_metadata_profile_cannot_claim_package_implementation_identity(installation):
    service, source, environment, _, _ = installation
    before = service.inspect(source, environment)
    (environment / "Lib" / "site-packages" / "toml.py").write_text("changed package implementation", encoding="utf-8")
    after = service.inspect(source, environment)
    assert before == after  # deliberate, disclosed boundary of this probe
    assert not after.summary()["runtime_code_verified"] and not after.summary()["execution_ready"]
    assert "complete_runtime_code_identity" in after.summary()["remaining_gates"]


@pytest.mark.parametrize("fault,expected", [
    ("interpreter", "interpreter_unavailable"),
    ("source", "source_missing_or_changed:sdxl_train_network.py"),
    ("version", "package_version_mismatch:accelerate"),
    ("duplicate", "package_missing_or_ambiguous:accelerate"),
    ("metadata", "package_metadata_invalid:accelerate"),
])
def test_inspection_holds_specific_prerequisite_failures(installation, fault, expected):
    service, source, environment, _, _ = installation
    site = environment / "Lib" / "site-packages"
    metadata = site / "accelerate-1.6.0.dist-info" / "METADATA"
    if fault == "interpreter":
        (environment / "Scripts" / "python.exe").unlink()
    elif fault == "source":
        (source / "sdxl_train_network.py").write_text("changed", encoding="utf-8")
    elif fault == "version":
        metadata.write_text("Name: accelerate\nVersion: 9.0\n", encoding="utf-8")
    elif fault == "duplicate":
        (site / "accelerate-9.0.dist-info").mkdir()
    else:
        metadata.write_text("Name: accelerate\nVersion: 1.6.0\nVersion: 9.0\n", encoding="utf-8")
    record = service.inspect(source, environment)
    assert expected in record.blockers and not record.probe_ready
    with pytest.raises(TrainingProcessError, match="prerequisites"):
        service.run_parser(record, installation[3], None)


def test_pinned_profiles_are_distinct_and_explicit(installation):
    service, source, environment, _, _ = installation
    record = service.inspect(source, environment, profile="kohya-uv-45088f04")
    assert set(record.blockers) == {"package_version_mismatch:accelerate", "package_version_mismatch:diffusers"}
    with pytest.raises(TrainingProcessError):
        service.inspect(source, environment, profile="future")


@pytest.mark.parametrize("path", ["../outside.py", "C:/outside.py", "library/../outside.py", "library\\outside.py"])
def test_catalog_cannot_escape_source_selection(installation, path):
    service, source, environment, _, catalog = installation
    catalog.write_text(json.dumps({"schema_version": 1, "source_revision": runtime.SOURCE_REVISION, "files": {path: ["a" * 64]}}), encoding="utf-8")
    with pytest.raises(TrainingProcessError, match="source identity"):
        service.inspect(source, environment)


def test_stale_inspection_cannot_launch(installation):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    (source / "sdxl_train_network.py").write_text("changed", encoding="utf-8")
    with pytest.raises(TrainingProcessError, match="changed"):
        service.run_parser(inspection, root, None)
    assert not list(root.iterdir())


def test_metadata_changed_during_process_preparation_cannot_launch(installation, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    original = TrainingProcessService.prepare
    def change_then_prepare(owner, *args, **kwargs):
        path = environment / "Lib" / "site-packages" / "accelerate-1.6.0.dist-info" / "METADATA"
        path.write_bytes(path.read_bytes() + b"X-Changed: synthetic\n")
        return original(owner, *args, **kwargs)
    monkeypatch.setattr(TrainingProcessService, "prepare", change_then_prepare)
    with pytest.raises(TrainingProcessError, match="while preparing"):
        service.run_parser(inspection, root, None)
    assert not list(root.glob("parser-run-*"))


def test_cli_reports_holds_without_mutation_or_imports(installation, tmp_path):
    _, source, environment, root, _ = installation
    (environment / "Scripts" / "python.exe").unlink()
    report = tmp_path / "readiness.json"
    result = main(["--source", str(source), "--environment", str(environment), "--report", str(report), "--probe-parser", "--work-root", str(root)])
    assert result == 2 and not json.loads(report.read_bytes())["execution_ready"]
    runs = list(root.glob('preflight-*'))
    assert len(runs) == 1 and (runs[0] / 'preflight-result.json').is_file()
    assert not list(root.rglob('parser-inputs-*'))
    with pytest.raises(SystemExit):
        main(["--source", str(source), "--environment", str(environment), "--report", str(report)])


@pytest.mark.parametrize("raw", [b'{"schema_version":1,"schema_version":2}', b'{"value":NaN}'])
def test_duplicate_and_nonfinite_evidence_is_rejected(raw):
    with pytest.raises(ValueError):
        runtime._json(raw)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job qualification")
@pytest.mark.parametrize("fault", ["success", "import", "type", "network", "write", "read", "process", "pth", "local_os_query", "handled_denial"])
def test_contained_synthetic_parser_and_failure_boundaries(installation, monkeypatch, fault, tmp_path):
    service, source, environment, root, catalog = installation
    sentinel = tmp_path / "forbidden.txt"
    sentinel.write_text("synthetic private marker", encoding="utf-8")
    entry = source / "sdxl_train_network.py"
    old = entry.read_text(encoding="utf-8")
    changes = {
        "import": "raise RuntimeError('do not persist private details')\n",
        "type": "VALUES['network_dim'] = 'unexpected'\n",
        "network": "import socket\nsocket.socket()\n",
        "write": f"open({str(sentinel)!r}, 'w').write('overwritten')\n",
        "read": f"open({str(sentinel)!r}).read()\n",
        "process": "import subprocess\nsubprocess.Popen(['unexpected.exe'])\n",
        "local_os_query": "import socket, os\nsocket.gethostname()\nwith open(os.devnull, 'w') as sink: sink.write('discarded')\n",
        "handled_denial": "import subprocess\ntry: subprocess.Popen(['unexpected.exe'])\nexcept PermissionError: pass\n",
    }
    entry.write_text(old + changes.get(fault, ""), encoding="utf-8")
    values = json.loads(catalog.read_bytes())
    values["files"]["sdxl_train_network.py"] = [hashlib.sha256(entry.read_bytes()).hexdigest()]
    catalog.write_text(json.dumps(values), encoding="utf-8")
    # Importable untracked source and automatic .pth execution must stay absent.
    (source / "sitecustomize.py").write_text("raise RuntimeError('untracked')", encoding="utf-8")
    (environment / "Lib" / "site-packages" / "surprise.pth").write_text(f"import pathlib; pathlib.Path({str(sentinel)!r}).write_text('overwritten')", encoding="utf-8")
    inspection = replace(service.inspect(source, environment), interpreter=sys.executable)
    monkeypatch.setattr(service, "inspect", lambda *args, **kwargs: inspection)
    # The generated fake parser supports the project test interpreter. Give this
    # fixture its own exact contract; production keeps Kohya's Python 3.10/3.11.
    fixture_contract = tmp_path / "synthetic_contract.py"
    fixture_contract.write_text(runtime.CONTRACT.read_text(encoding="utf-8") + f"\nPYTHON_VERSIONS = {{{sys.version_info[:2]!r}}}\n", encoding="utf-8")
    monkeypatch.setattr(runtime, "CONTRACT", fixture_contract)
    monkeypatch.setattr(runtime, "PYTHON_VERSIONS", {sys.version_info[:2]})
    executed = []
    original_execute = TrainingProcessService.execute
    def capture_execute(owner, plan, fingerprint, manager):
        result = original_execute(owner, plan, fingerprint, manager)
        executed.append((plan, result))
        return result
    monkeypatch.setattr(TrainingProcessService, "execute", capture_execute)
    jobs = BackgroundJobManager()
    try:
        report, destination = service.run_parser(inspection, root, jobs)
        assert not jobs.active()
    finally:
        jobs.shutdown()
    successes = {"success", "pth", "local_os_query", "handled_denial"}
    assert report["status"] == ("parser_checked" if fault in successes else "held"), report
    assert not report["execution_ready"]
    assert sentinel.read_text(encoding="utf-8") == "synthetic private marker"
    assert "do not persist private details" not in json.dumps(report)
    assert not list(root.glob("parser-inputs-*/source/sitecustomize.py"))
    assert json.loads((destination / "qualification.json").read_bytes()) == report
    if fault in successes:
        assert len(report["checks"]["cases"]) == 4
    elif fault in {"network", "write", "read", "process"}:
        assert report["reason"] == {"network": "network_or_process_denied", "process": "network_or_process_denied", "write": "external_write_denied", "read": "external_or_model_read_denied"}[fault]
    if fault == "handled_denial":
        assert report["blocked_operations"] == ["subprocess.Popen"]
    if fault == "success":
        plan, result = executed[0]
        request = json.loads(Path(plan.command[-1]).read_bytes())
        artifact = destination / "work" / "parser-result.json"
        original = artifact.read_bytes()
        for change in ({"schema_version": True}, {"nonce": "b" * 32}, {"execution_ready": True},
                       {"source_revision": "future"}, {"checks": None}, {"surprise": True},
                       {"blocked_operations": ["private text"]}, {"failure_site": "private path"}):
            artifact.write_text(json.dumps({**json.loads(original), **change}), encoding="utf-8")
            checked = service.verify_result(inspection, plan, result, request)
            assert checked["status"] == "held" and checked["reason"] == "parser_evidence_invalid"
        artifact.write_bytes(original)
        verification_receipt = destination / "verification-after-exit.json"
        verification_raw = verification_receipt.read_bytes()
        verification_receipt.write_bytes(b'{}')
        assert service.verify_result(inspection, plan, result, request)["reason"] == "parser_evidence_invalid"
        verification_receipt.write_bytes(verification_raw)
        assert service.verify_result(inspection, plan, replace(result, journal_tip="0" * 64), request)["status"] == "held"
        assert service.verify_result(inspection, plan, replace(result, tree_stopped=False), request)["status"] == "held"
        artifact.write_bytes(b" " * 32_769)
        assert service.verify_result(inspection, plan, result, request)["reason"] == "parser_evidence_invalid"
        artifact.write_bytes(original)


def test_catalog_accounts_for_exact_git_and_windows_checkout_bytes():
    catalog = json.loads(runtime.CATALOG.read_bytes())
    assert catalog["source_revision"] == runtime.SOURCE_REVISION
    assert len(catalog["files"]) == 111 and "LICENSE.md" in catalog["files"]
    assert all(1 <= len(hashes) <= 2 for hashes in catalog["files"].values())


def test_explicit_base_and_environment_inventory_binding(installation, tmp_path, monkeypatch):
    from core.training_file_inventory import FileInventoryError
    from core import training_file_inventory as inventory_module
    from types import SimpleNamespace
    service, source, environment, _, _ = installation
    base = tmp_path / "selected base"
    (base / "Lib").mkdir(parents=True)
    (base / "python.exe").write_bytes(b"synthetic base, never executed")
    config = environment / "pyvenv.cfg"
    config.write_text(f"home = {base}\n", encoding="utf-8")
    inspection = service.inspect(source, environment)
    software = service.inspect_software(inspection, base)
    assert tuple(role for role, _ in software) == ("environment", "python_base")
    assert all(item.files for _, item in software)
    config.write_text("home = unexpected\n", encoding="utf-8")
    with pytest.raises(TrainingProcessError, match="differs"):
        service.inspect_software(inspection, base)
    config.write_text(f"home = {base}\n", encoding="utf-8")
    now = [0.0]
    monkeypatch.setattr(inventory_module, "time", SimpleNamespace(monotonic=lambda: now[0]))
    original = runtime.SoftwareInventoryService.capture
    def consume_budget(self, *args, **kwargs):
        now[0] += 100
        return original(self, *args, **kwargs)
    monkeypatch.setattr(runtime.SoftwareInventoryService, "capture", consume_budget)
    with pytest.raises(FileInventoryError, match="inspection time"):
        service.inspect_software(inspection, base)


def test_inventory_mode_binds_manifests_and_never_promotes_whole_runtime(installation, tmp_path, monkeypatch):
    from types import SimpleNamespace
    service, source, environment, root, _ = installation
    base = tmp_path / "selected base"
    (base / "Lib").mkdir(parents=True)
    (base / "python.exe").write_bytes(b"synthetic base, never executed")
    (environment / "pyvenv.cfg").write_text(f"home = {base}\n", encoding="utf-8")
    inspection = service.inspect(source, environment)
    software = service.inspect_software(inspection, base)
    plans = []
    def capture_plan(owner, plan, fingerprint, jobs, **kwargs):
        assert plan.fingerprint == fingerprint
        owner._verify_inputs(plan)
        plans.append(plan)
        return SimpleNamespace()
    monkeypatch.setattr(TrainingProcessService, "execute", capture_plan)
    monkeypatch.setattr(service, "verify_result", lambda record, *args: {**record.summary(), "status": "parser_checked"})
    report, _ = service.run_parser(inspection, root, None, software=software)
    plan = plans[0]
    assert plan.schema_version == 2 and len(plan.inventories) == 2
    assert plan.command[1:4] == ("-I", "-S", "-B")
    request = json.loads(Path(plan.command[-1]).read_bytes())
    assert request["runtime_roots"] == {role: item.root for role, item in software}
    assert report["software_inventory_verified"] and not report["runtime_code_verified"]
    assert not report["execution_ready"]
    assert report["software_inventories"] == {role: item.summary() for role, item in software}


@pytest.mark.skipif(os.name != "nt", reason="Windows Job qualification")
@pytest.mark.parametrize("fault", ["environment", "python_base", "unbound_success"])
def test_child_confirms_actual_roots_but_cannot_supply_its_own_inventory_authority(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    contract = tmp_path / "generated_contract.py"
    contract.write_text(runtime.CONTRACT.read_text(encoding="utf-8") + f"\nPYTHON_VERSIONS = {{{sys.version_info[:2]!r}}}\n", encoding="utf-8")
    monkeypatch.setattr(runtime, "PYTHON_VERSIONS", {sys.version_info[:2]})
    roots = {"environment": str(Path(sys.executable).parents[1]), "python_base": sys.base_prefix}
    if fault != "unbound_success":
        roots[fault] = str(tmp_path / "wrong software")
    request = {"schema_version": 2, "nonce": "a" * 32,
        "source_revision": runtime.SOURCE_REVISION, "source": str(source),
        "site_packages": str(environment / "Lib" / "site-packages"),
        "contract": str(contract), "runtime_roots": roots}
    request_path = tmp_path / "request.json"
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, "run", (sys.executable, "-I", "-S", "-B", str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, request_path, contract), preview_fingerprint="b" * 64)
    try:
        result = process.execute(plan, plan.fingerprint, jobs)
    finally:
        jobs.shutdown()
    artifact = json.loads((plan.destination / "work" / "parser-result.json").read_bytes())
    assert artifact["software_roots_checked"] == (fault == "unbound_success")
    assert artifact["reason"] == ("synthetic_parser_only" if fault == "unbound_success" else "runtime_roots_mismatch")
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked["status"] == "held" and not checked["execution_ready"]
