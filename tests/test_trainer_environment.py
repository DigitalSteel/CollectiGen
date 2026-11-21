from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys

import pytest

from core import trainer_environment as module
from core.trainer_environment import (
    TrainerEnvironmentBusy, TrainerEnvironmentError, TrainerEnvironmentService,
    TrainerHealth, TrainerProfile,
)
from core.training_file_inventory import FileInventoryError


def make_software(tmp_path):
    root = tmp_path / "supplied software ü"
    files = []
    for name, role, raw in (
        ("python/python.exe", "python", b"synthetic standalone executable; never run"),
        ("sd-scripts/train.py", "trainer", b"synthetic trainer; never imported"),
        ("python/Lib/site-packages/transformers/models/module.py", "dependency", b"synthetic dependency"),
        ("licenses/LICENSE.txt", "license", b"synthetic test license"),
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        files.append({"path": name, "role": role, "size_bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "source_url": "https://example.invalid/generated/software", "license": "Synthetic-test-only"})
    manifest = {"schema_version": 1, "profile_id": "synthetic-portable-trainer-v1",
        "python": {"version": "3.11.9", "executable": "python/python.exe",
                   "source_url": "https://example.invalid/python-standalone.zip",
                   "source_sha256": "a" * 64, "license": "PSF-2.0"},
        "trainer": {"name": "sd-scripts", "revision": "b" * 40,
                    "source_url": "https://example.invalid/sd-scripts-source.zip",
                    "source_sha256": "c" * 64, "license": "Apache-2.0"},
        "backend": {"name": "synthetic", "version": "1.0", "platform": "win-amd64"},
        "files": files}
    return root, TrainerProfile.from_dict(manifest)


@pytest.fixture
def environment(tmp_path):
    source, profile = make_software(tmp_path)
    calls = []
    def health(root, checked_profile):
        calls.append((root, checked_profile.sha256))
        return TrainerHealth(True, "Generated health fixture only")
    service = TrainerEnvironmentService(tmp_path / "managed", profile, health_probe=health)
    return service, source, calls


def test_install_is_separate_immutable_and_never_execution_ready(environment):
    service, source, calls = environment
    before_path, before_modules = tuple(sys.path), set(sys.modules)
    assert service.status().state == "not_installed"
    assert not service.root.exists()
    generation = service.install(source)
    assert generation.profile_sha256 == service.profile.sha256
    assert len(generation.health_inventory_sha256) == 64
    assert generation.health.healthy and not generation.execution_ready
    assert not (service.root / "active.json").exists()
    receipt = (generation.software_root.parent / "receipt.json").read_bytes()
    selected = service.activate(generation.generation_id)
    assert selected.generation_id == generation.generation_id
    assert len(calls) == 2
    assert service.status().state == "installed"
    assert not service.status().execution_ready
    assert (generation.software_root.parent / "receipt.json").read_bytes() == receipt
    assert tuple(sys.path) == before_path
    assert not any(name.startswith(("torch", "transformers", "diffusers")) for name in set(sys.modules) - before_modules)


def test_exact_profile_identity_includes_all_software_attribution(environment):
    service, _, _ = environment
    profile = service.profile
    for section, key, value in (("python", "version", "3.12.1"), ("python", "source_sha256", "d" * 64),
                                ("trainer", "revision", "e" * 40), ("backend", "platform", "other")):
        changed = profile.payload()
        changed[section][key] = value
        assert TrainerProfile.from_dict(changed).sha256 != profile.sha256
    for key, value in (("sha256", "f" * 64), ("size_bytes", 0), ("license", "Changed"),
                       ("source_url", "https://example.invalid/changed")):
        changed = profile.payload()
        changed["files"][0][key] = value
        assert TrainerProfile.from_dict(changed).sha256 != profile.sha256
    changed = profile.payload()
    changed["files"].reverse()
    assert TrainerProfile.from_dict(changed).sha256 == profile.sha256
    profile.payload()["files"][0]["sha256"] = "0" * 64
    assert profile.sha256 == service.profile.sha256


@pytest.mark.parametrize("name", ["../escape", "C:/escape", "a\\b", "/absolute", "a//b", "a/./b", "NUL.txt", "a./b", "a:stream", "a/b ", "a\x00b"])
def test_profile_rejects_unsafe_paths(environment, name):
    profile = environment[0].profile.payload()
    profile["files"][-1]["path"] = name
    with pytest.raises(TrainerEnvironmentError):
        TrainerProfile.from_dict(profile)


@pytest.mark.parametrize("fault", ["case", "prefix", "model", "dataset", "role", "bytes", "digest", "python", "revision", "license", "source"])
def test_profile_rejects_collisions_data_and_unpinned_inputs(environment, fault):
    profile = environment[0].profile.payload()
    if fault == "case":
        profile["files"].append({**profile["files"][0], "path": profile["files"][0]["path"].upper()})
    elif fault == "prefix":
        profile["files"].append({**profile["files"][0], "path": "python"})
    elif fault == "model":
        profile["files"][0]["path"] = "weights.safetensors"
    elif fault == "dataset":
        profile["files"][0]["path"] = "datasets/caption.txt"
    elif fault == "role":
        profile["files"][0]["role"] = "model"
    elif fault == "bytes":
        profile["files"][0]["size_bytes"] = True
    elif fault == "digest":
        profile["files"][0]["sha256"] = "missing"
    elif fault == "python":
        profile["python"]["executable"] = "missing/python.exe"
    elif fault == "revision":
        profile["trainer"]["revision"] = "main"
    elif fault == "license":
        profile["files"][0]["license"] = ""
    else:
        profile["python"]["source_url"] = "https://user:password@127.0.0.1/python"
    with pytest.raises(TrainerEnvironmentError):
        TrainerProfile.from_dict(profile)


def test_existing_installation_is_explicit_read_only_and_unverified_without_health(environment):
    service, source, calls = environment
    assert service.inspect_existing(source).state == "healthy"
    assert len(calls) == 1 and not service.root.exists()
    service.health_probe = None
    assert service.inspect_existing(source).state == "unverified"
    assert not service.root.exists()
    with pytest.raises(TrainerEnvironmentError, match="fresh"):
        service.install(source, activate=True)
    assert not (service.root / "active.json").exists()
    assert len(service.recover_interrupted()) == 1


def test_failed_and_mutating_health_cannot_replace_active_generation(environment):
    service, source, _ = environment
    old = service.install(source, activate=True)
    pointer = (service.root / "active.json").read_bytes()
    service.health_probe = lambda *_: TrainerHealth(False, "Synthetic failed probe")
    with pytest.raises(TrainerEnvironmentError, match="health verification failed"):
        service.repair(source, activate=True)
    def mutate(root, profile):
        path = root / profile.files[0]["path"]
        state = path.stat()
        os.utime(path, ns=(state.st_atime_ns, state.st_mtime_ns + 1000000000))
        return TrainerHealth(True, "Mutation cannot confer health")
    service.health_probe = mutate
    with pytest.raises(TrainerEnvironmentError, match="identity changed"):
        service.repair(source, activate=True)
    assert (service.root / "active.json").read_bytes() == pointer
    assert service.verify_generation(old.generation_id).health_inventory_sha256 == old.health_inventory_sha256
    assert len(service.recover_interrupted()) == 2


def test_repair_retains_old_generation_and_rollback_requires_fresh_health(environment):
    service, source, calls = environment
    old = service.install(source, activate=True)
    new = service.repair(source)
    assert new.generation_id != old.generation_id
    assert service.status().generation.generation_id == old.generation_id
    service.activate(new.generation_id)
    before = len(calls)
    service.rollback(old.generation_id)
    assert len(calls) == before + 1
    assert service.status().generation.generation_id == old.generation_id
    assert service.verify_generation(new.generation_id).generation_id == new.generation_id


def test_cancellation_during_copy_preserves_old_and_retains_partial_stage(environment, monkeypatch):
    service, source, _ = environment
    old = service.install(source, activate=True)
    copy = module._copy_file
    copied = []
    def cancel_after_first(*args):
        result = copy(*args)
        copied.append(True)
        return result
    monkeypatch.setattr(module, "_copy_file", cancel_after_first)
    with pytest.raises(InterruptedError):
        service.install(source, cancel=lambda: bool(copied), activate=True)
    assert service.status().generation.generation_id == old.generation_id
    assert len(service.recover_interrupted()) == 1


def test_interrupted_publish_retains_stage_and_can_repair_with_new_generation(environment, monkeypatch):
    service, source, _ = environment
    old = service.install(source, activate=True)
    rename = Path.rename
    def fail_publish(path, destination):
        if path.parent.name == "staging":
            raise OSError("Synthetic interruption before publish")
        return rename(path, destination)
    monkeypatch.setattr(Path, "rename", fail_publish)
    with pytest.raises(OSError, match="interruption"):
        service.repair(source, activate=True)
    retained = service.recover_interrupted()
    assert len(retained) == 1
    monkeypatch.setattr(Path, "rename", rename)
    new = service.repair(source, activate=True)
    assert new.generation_id not in retained
    assert service.verify_generation(old.generation_id).generation_id == old.generation_id
    assert service.recover_interrupted() == retained


def test_active_pointer_readback_failure_restores_prior_generation(environment, monkeypatch):
    service, source, _ = environment
    old = service.install(source, activate=True)
    new = service.repair(source)
    original = module._read_json
    failed = []
    def fail_after_new_pointer(path, **kwargs):
        value = original(path, **kwargs)
        if Path(path).name == "active.json" and value["generation_id"] == new.generation_id and not failed:
            failed.append(True)
            raise TrainerEnvironmentError("Synthetic read-back failure")
        return value
    monkeypatch.setattr(module, "_read_json", fail_after_new_pointer)
    with pytest.raises(TrainerEnvironmentError, match="read-back failure"):
        service.activate(new.generation_id)
    assert service.status().generation.generation_id == old.generation_id
    assert service.verify_generation(new.generation_id).generation_id == new.generation_id


def test_first_activation_readback_failure_preserves_generation_without_selection(environment, monkeypatch):
    service, source, _ = environment
    generation = service.install(source)
    original = module._read_json
    def fail_active(path, **kwargs):
        if Path(path).name == "active.json":
            raise TrainerEnvironmentError("Synthetic first activation read-back failure")
        return original(path, **kwargs)
    monkeypatch.setattr(module, "_read_json", fail_active)
    with pytest.raises(TrainerEnvironmentError, match="read-back failure"):
        service.activate(generation.generation_id)
    assert not (service.root / "active.json").exists()
    assert service.status().state == "not_selected"
    assert service.verify_generation(generation.generation_id).generation_id == generation.generation_id


@pytest.mark.parametrize("fault", ["content", "extra", "missing", "identity", "directory"])
def test_changed_generation_cannot_activate_or_report_verified(environment, fault):
    service, source, _ = environment
    generation = service.install(source, activate=True)
    path = generation.software_root / "sd-scripts/train.py"
    if fault == "content":
        path.write_bytes(b"changed")
    elif fault == "extra":
        (generation.software_root / "extra.py").write_bytes(b"extra")
    elif fault == "missing":
        path.unlink()
    elif fault == "identity":
        state = path.stat()
        os.utime(path, ns=(state.st_atime_ns, state.st_mtime_ns + 1000000000))
    else:
        (generation.software_root / "new-empty-directory").mkdir()
    with pytest.raises((TrainerEnvironmentError, FileInventoryError)):
        service.activate(generation.generation_id)
    assert service.status().state == "unverified"


def test_exclusive_operation_lock_blocks_install_and_recovery(environment):
    service, source, _ = environment
    other = TrainerEnvironmentService(service.root, service.profile, health_probe=service.health_probe)
    with service._locked():
        with pytest.raises(TrainerEnvironmentBusy):
            other.install(source)
        with pytest.raises(TrainerEnvironmentBusy):
            other.recover_interrupted()
    assert other.install(source).health.healthy


def test_low_disk_space_fails_without_touching_existing_generation(environment, monkeypatch):
    service, source, _ = environment
    old = service.install(source, activate=True)
    usage = module.shutil.disk_usage(service.root)
    monkeypatch.setattr(module.shutil, "disk_usage", lambda _: type(usage)(usage.total, usage.used, 0))
    with pytest.raises(TrainerEnvironmentError, match="free space"):
        service.repair(source, activate=True)
    assert service.status().generation.generation_id == old.generation_id
    assert service.recover_interrupted() == ()


def test_no_app_runtime_or_overlapping_source_destination(environment):
    service, source, _ = environment
    with pytest.raises(TrainerEnvironmentError, match="app Python"):
        TrainerEnvironmentService(Path(sys.prefix) / "trainer", service.profile)
    with pytest.raises(TrainerEnvironmentError, match="outside managed"):
        service.install(service.root / "software")


def test_cancelled_probe_cannot_activate(environment):
    service, source, _ = environment
    old = service.install(source, activate=True)
    stop = []
    def health(*_):
        stop.append(True)
        return TrainerHealth(True, "Cancelled before health receipt")
    service.health_probe = health
    with pytest.raises(InterruptedError):
        service.repair(source, activate=True, cancel=lambda: bool(stop))
    assert service.status().generation.generation_id == old.generation_id


def test_redirected_source_is_rejected_without_following_link(environment, monkeypatch):
    service, source, _ = environment
    original = module._check_path
    def reject_redirect(path, directory=False):
        if Path(path) == source / "sd-scripts/train.py":
            raise FileInventoryError("Generated redirected path")
        return original(path, directory=directory)
    monkeypatch.setattr(module, "_check_path", reject_redirect)
    with pytest.raises(FileInventoryError, match="redirected"):
        service.install(source)
    assert not (service.root / "active.json").exists()
