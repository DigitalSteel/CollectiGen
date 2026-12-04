"""Synthetic boundaries for the one-off independent video-pack exercise."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from core.video_dependency_pack import PackFile, PackSelection, VideoDependencyPackService
from tools.qualify_video_offline import (
    EXPECTED_MODELS, EXPECTED_MODEL_PATHS, EXPECTED_RUNTIME, EXPECTED_SOURCE,
    NETWORK_GUARD, clone_verified_pack, copy_audited_source_delta,
    copy_exact_ca_bundle, copy_stock_route_and_migration_delta, install_test_firewall_rule,
    measure_allowed_tree, qualification_succeeded, read_exact_receipt,
    remove_test_firewall_rule, verify_v2_execution_copy,
    probe_copied_import_paths,
)


def test_size_inventory_prunes_protected_and_generated_synthetic_trees(tmp_path):
    runtime = tmp_path / "runtime"
    allowed = runtime / "Lib/site-packages"
    allowed.mkdir(parents=True)
    (allowed / "module.py").write_bytes(b"synthetic")
    protected = allowed / "private"
    protected.mkdir()
    (protected / "untouched.txt").write_bytes(b"synthetic private fixture")
    cache = allowed / "__pycache__"
    cache.mkdir()
    (cache / "untouched.pyc").write_bytes(b"synthetic generated fixture")
    local_only = allowed / "Local Only"
    local_only.mkdir()
    (local_only / "untouched.txt").write_bytes(b"synthetic excluded fixture")
    local_alias = allowed / "local-only"
    local_alias.mkdir()
    (local_alias / "untouched.txt").write_bytes(b"synthetic excluded fixture")
    files, size, excluded = measure_allowed_tree(runtime, ("Lib",))
    assert (files, size, excluded) == (1, len(b"synthetic"), 4)


def test_size_inventory_checks_allowed_child_before_descent(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    runtime = tmp_path / "runtime"
    child = runtime / "Lib" / "junction"
    child.mkdir(parents=True)
    (child / "unread.py").write_bytes(b"unread fixture")
    original_safe_path = tool._safe_path
    original_walk = tool.os.walk
    visited = []

    def guarded(path, *, directory):
        if Path(path) == child:
            raise ValueError("synthetic redirected child")
        return original_safe_path(path, directory=directory)

    def tracked_walk(path, **kwargs):
        for result in original_walk(path, **kwargs):
            visited.append(Path(result[0]))
            yield result

    monkeypatch.setattr(tool, "_safe_path", guarded)
    monkeypatch.setattr(tool.os, "walk", tracked_walk)
    with pytest.raises(ValueError, match="redirected child"):
        measure_allowed_tree(runtime, ("Lib",))
    assert child not in visited


def test_exact_receipt_refuses_redirected_model_path_before_any_file_read(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    synthetic = tmp_path / "runtime.receipt.json"
    monkeypatch.setattr(tool, "DEFAULT_RECEIPT", synthetic)
    models = {role: {"file_name": name, "sha256": digest, "path": str(EXPECTED_MODEL_PATHS[role])}
              for role, (name, digest) in EXPECTED_MODELS.items()}
    record = {"command": [str(EXPECTED_RUNTIME / "python.exe"), "bootstrap.py",
                          str(EXPECTED_SOURCE / "main.py")], "models": models}
    synthetic.write_text(json.dumps(record), encoding="utf-8")
    assert read_exact_receipt(synthetic)["models"] == models
    record["models"]["vae"]["path"] = "D:/Models/Video/Wan2.2/../Local Only/wan2.2_vae.safetensors"
    synthetic.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="exact vae binding"):
        read_exact_receipt(synthetic)


def test_source_correction_admits_only_audited_code_roots(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    source = tmp_path / "installed-source"
    source.mkdir()
    for name in tool.MISSING_SOURCE_FILES:
        (source / name).write_bytes(b"synthetic code")
    for name in tool.MISSING_SOURCE_TREES:
        folder = source / name
        folder.mkdir()
        (folder / "__init__.py").write_bytes(b"synthetic module")
    (source / "comfy_api" / "input").mkdir()
    (source / "comfy_api" / "input" / "public.py").write_bytes(b"public code")
    (source / "comfy_api" / "private").mkdir()
    (source / "comfy_api" / "private" / "secret.py").write_bytes(b"excluded")
    output = tmp_path / "output"
    execution = output / "execution"
    (execution / "source").mkdir(parents=True)
    monkeypatch.setattr(tool, "EXPECTED_SOURCE", source)
    monkeypatch.setattr(tool, "OUTPUT_ROOT", output)
    report = copy_audited_source_delta(execution)
    assert report["file_count"] == 8
    assert (execution / "source/comfy_api/input/public.py").read_bytes() == b"public code"
    assert not (execution / "source/comfy_api/private/secret.py").exists()


def test_ca_correction_is_exact_public_file_and_no_clobber(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    runtime = tmp_path / "installed-runtime"
    source = runtime / "Lib/site-packages/certifi/cacert.pem"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"C" * 287_634)
    output = tmp_path / "output"
    execution = output / "execution"
    execution.mkdir(parents=True)
    monkeypatch.setattr(tool, "EXPECTED_RUNTIME", runtime)
    monkeypatch.setattr(tool, "OUTPUT_ROOT", output)
    report = copy_exact_ca_bundle(execution)
    assert report["byte_length"] == 287_634
    assert (execution / report["path"]).read_bytes() == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        copy_exact_ca_bundle(execution)


def test_stock_route_and_migration_delta_prunes_private_trees(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    source = tmp_path / "installed-source"
    migration = source / "alembic_db"
    migration.mkdir(parents=True)
    (source / "alembic.ini").write_bytes(b"synthetic config")
    (migration / "env.py").write_bytes(b"synthetic migration")
    (migration / "script.py.mako").write_bytes(b"synthetic template")
    (migration / "README.md").write_bytes(b"synthetic docs")
    (migration / "private").mkdir()
    (migration / "private/secret.py").write_bytes(b"excluded")
    runtime = tmp_path / "installed-runtime"
    packages = runtime / "Lib/site-packages"
    docs = packages / "comfyui_embedded_docs/docs"
    docs.mkdir(parents=True)
    (docs / "node.md").write_bytes(b"synthetic docs")
    (docs / "private").mkdir()
    (docs / "private/secret.md").write_bytes(b"excluded")
    for index in range(5):
        media = packages / f"comfyui_workflow_templates_media_{index}"
        media.mkdir(parents=True)
        (media / "preview.webp").write_bytes(b"synthetic media")
    frontend = packages / "comfyui_frontend_package/static"
    frontend.mkdir(parents=True)
    for suffix in (".eot", ".ttf", ".webm"):
        (frontend / f"asset{suffix}").write_bytes(b"synthetic frontend")
    output = tmp_path / "output"
    execution = output / "execution"
    execution.mkdir(parents=True)
    monkeypatch.setattr(tool, "EXPECTED_SOURCE", source)
    monkeypatch.setattr(tool, "EXPECTED_RUNTIME", runtime)
    monkeypatch.setattr(tool, "OUTPUT_ROOT", output)
    original_walk = tool.os.walk
    visited = []

    def tracked_walk(path, **kwargs):
        for result in original_walk(path, **kwargs):
            visited.append(Path(result[0]))
            yield result

    monkeypatch.setattr(tool.os, "walk", tracked_walk)
    report = copy_stock_route_and_migration_delta(execution)
    assert report["migration_source_files"] == 4
    assert report["stock_route_files"] == 9
    assert not any("private" in path.parts for path in visited)
    assert not (execution / "source/alembic_db/private/secret.py").exists()
    assert not (execution / "runtime/Lib/site-packages/comfyui_embedded_docs/docs/private/secret.md").exists()


def test_stock_correction_refuses_redirected_parent(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    source = tmp_path / "installed-source"
    source.mkdir()
    (source / "alembic.ini").write_bytes(b"synthetic config")
    (source / "alembic_db").mkdir()
    runtime = tmp_path / "installed-runtime"
    packages = runtime / "Lib/site-packages"
    (packages / "comfyui_embedded_docs/docs").mkdir(parents=True)
    (packages / "comfyui_frontend_package/static").mkdir(parents=True)
    for index in range(5):
        (packages / f"comfyui_workflow_templates_media_{index}").mkdir()
    output = tmp_path / "output"
    execution = output / "execution"
    execution.mkdir(parents=True)
    external = tmp_path / "external"
    external.mkdir()
    try:
        (execution / "source").symlink_to(external, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlinks unavailable in this Windows test session")
    monkeypatch.setattr(tool, "EXPECTED_SOURCE", source)
    monkeypatch.setattr(tool, "EXPECTED_RUNTIME", runtime)
    monkeypatch.setattr(tool, "OUTPUT_ROOT", output)
    with pytest.raises(ValueError, match="redirected"):
        copy_stock_route_and_migration_delta(execution)
    assert not list(external.iterdir())


def test_clone_copies_only_verified_pack_manifest_files(tmp_path):
    selected = tmp_path / "selected"
    selected.mkdir()
    records = (
        ("model:transformer", "models/transformer/wan.safetensors"),
        ("source:main", "source/main.py"),
        ("interpreter", "runtime/python.exe"),
        ("dependency_manifest", "source/requirements.txt"),
    )
    files = []
    for role, relative in records:
        raw = ("synthetic " + role).encode()
        path = selected / role.replace(":", "-")
        path.write_bytes(raw)
        files.append(PackFile(role, path, relative, hashlib.sha256(raw).hexdigest(),
                              len(raw), "NOASSERTION", {"origin": "synthetic test"}))
    selection = PackSelection(tuple(files), ("transformer",), "synthetic-revision",
                              "runtime/python.exe", "source/requirements.txt",
                              {"runtime": "synthetic"})
    service = VideoDependencyPackService()
    pack = tmp_path / "pack"
    assert service.publish(service.preview(selection, pack), destination_confirmed=True).status == "published"
    result = clone_verified_pack(pack, tmp_path / "execution")
    assert result["files_copied_and_hashed"] == 4
    assert result["bytes_copied_and_hashed"] == sum(row.byte_length for row in files)
    for row in files:
        assert (tmp_path / "execution" / row.relative_path).read_bytes() == row.path.read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        clone_verified_pack(pack, tmp_path / "execution")


def test_corrected_copy_rehashes_exact_official_manifest_and_refuses_extra(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    monkeypatch.setattr(tool, "OUTPUT_ROOT", tmp_path)
    selected = tmp_path / "selected"
    selected.mkdir()
    files = []
    for role, relative in (("model:transformer", "models/transformer/wan.safetensors"),
                           ("source:main", "source/main.py"),
                           ("interpreter", "runtime/python.exe"),
                           ("dependency_manifest", "source/requirements.txt")):
        raw = ("synthetic " + role).encode()
        path = selected / role.replace(":", "-")
        path.write_bytes(raw)
        files.append(PackFile(role, path, relative, hashlib.sha256(raw).hexdigest(),
                              len(raw), "NOASSERTION", {"origin": "synthetic test"}))
    selection = PackSelection(tuple(files), ("transformer",), "synthetic-revision",
                              "runtime/python.exe", "source/requirements.txt", {"runtime": "synthetic"})
    service = VideoDependencyPackService()
    pack = tmp_path / "pack-v2"
    published = service.publish(service.preview(selection, pack), destination_confirmed=True)
    assert published.status == "published"
    (tmp_path / "pack-v2-report.json").write_text(json.dumps({
        "pack_manifest_sha256": published.manifest_sha256}), encoding="utf-8")
    execution = tmp_path / "execution"
    for file in files:
        target = execution / file.relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(file.path.read_bytes())
    for relative in ("runtime/Lib/site-packages/sitecustomize.py",
                     "qualification-guard/sitecustomize.py"):
        target = execution / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(NETWORK_GUARD, encoding="utf-8")
    result = verify_v2_execution_copy(pack, execution)
    assert result["selected_files_reverified"] == len(files)
    assert result["selected_bytes_identical_to_corrected_official_pack"]
    (execution / "unexpected.txt").write_bytes(b"unreviewed")
    with pytest.raises(ValueError, match="unreviewed extra"):
        verify_v2_execution_copy(pack, execution)


def test_process_guard_blocks_external_socket_and_dns_before_network(tmp_path):
    (tmp_path / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
    script = ("import asyncio,socket,sys,subprocess; assert 'sitecustomize' in sys.modules; "
              "\ntry: socket.create_connection(('1.1.1.1',443),timeout=0.1)"
              "\nexcept PermissionError: pass"
              "\nelse: raise AssertionError('external connection admitted')"
              "\ntry: socket.getaddrinfo('example.invalid',443)"
              "\nexcept PermissionError: pass"
              "\nelse: raise AssertionError('external DNS admitted')"
              "\ntry: subprocess.Popen(['blocked-child'])"
              "\nexcept PermissionError: pass"
              "\nelse: raise AssertionError('child process admitted')")
    env = dict(os.environ)
    env["PYTHONPATH"] = str(tmp_path)
    result = subprocess.run([sys.executable, "-B", "-c", script], env=env,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr


def test_copied_import_path_probe_reports_only_aggregate_locality(tmp_path, monkeypatch):
    from tools import qualify_video_offline as tool
    output = tmp_path / "output"
    execution = output / "execution"
    source = execution / "source"
    runtime = execution / "runtime"
    site = runtime / "Lib/site-packages"
    site.mkdir(parents=True)
    source.mkdir()
    executable = runtime / "python.exe"
    executable.write_bytes(b"synthetic interpreter fixture")
    monkeypatch.setattr(tool, "OUTPUT_ROOT", output)
    payload = {"executable": str(executable), "paths": [str(source), str(runtime), str(site)]}
    monkeypatch.setattr(tool.subprocess, "run", lambda *args, **kwargs:
                        subprocess.CompletedProcess(args, 0, json.dumps(payload), ""))
    report = probe_copied_import_paths(execution)
    assert report["all_import_paths_within_task_copy"]
    assert report["original_installed_path_count"] == 0
    assert report["copied_sitepackages_present"]
    retained = (output / "copied-import-path-probe.json").read_text(encoding="utf-8")
    assert str(execution) not in retained


def test_firewall_mutation_refuses_any_non_owned_target(tmp_path):
    outside = tmp_path / "python.exe"
    outside.write_bytes(b"synthetic executable")
    with pytest.raises(ValueError, match="exact copied interpreter"):
        install_test_firewall_rule(outside)
    with pytest.raises(ValueError, match="outside this test"):
        remove_test_firewall_rule("UnrelatedFirewallRule")
    with pytest.raises(ValueError, match="outside this test"):
        remove_test_firewall_rule("CollectiGen-OfflineVideo-" + "z" * 32)


def test_qualification_success_requires_decode_and_cleanup():
    success = {"state": "verified", "owned_runtime_stopped": True,
               "test_only_firewall_rule_removed": True,
               "loopback_ready_under_firewall_rule": True,
               "network_guard": {"external_socket_blocked": True,
                                 "external_dns_blocked": True},
               "output": {"fully_decoded_frames": 9}}
    assert qualification_succeeded(success)
    for broken in ({**success, "state": "execution_error"},
                   {**success, "owned_runtime_stopped": False},
                   {**success, "test_only_firewall_rule_removed": False},
                   {**success, "output": {"fully_decoded_frames": 8}}):
        assert not qualification_succeeded(broken)


def test_cli_returns_failure_for_nonverified_or_unclean_result(monkeypatch, capsys):
    from tools import qualify_video_offline as tool
    monkeypatch.setattr(sys, "argv", ["qualify_video_offline.py", "execute"])
    monkeypatch.setattr(tool, "read_exact_receipt", lambda _path: {})
    monkeypatch.setattr(tool, "execute_isolated_pack", lambda _receipt, retry=False: {
        "state": "execution_error", "owned_runtime_stopped": True,
        "test_only_firewall_rule_removed": True})
    assert tool.main() == 1
    assert '"state": "execution_error"' in capsys.readouterr().out
