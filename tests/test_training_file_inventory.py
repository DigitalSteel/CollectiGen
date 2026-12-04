from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
import sys

import pytest

from core import training_file_inventory as module
from core.background_jobs import BackgroundJobManager
from core.training_file_inventory import FileInventoryError, SoftwareInventoryService, canonical
from core.training_process import (TrainingProcessService, TrainingProcessError,
    TrainingRunJournal, ProcessInput, _bytes, _write_new)


@pytest.fixture
def software(tmp_path):
    root = tmp_path / "generated software ü"
    (root / "package" / "__pycache__").mkdir(parents=True)
    (root / "empty").mkdir()
    (root / "package" / "module.py").write_bytes(b"VALUE = 1\n")
    (root / "package" / "__pycache__" / "module.pyc").write_bytes(b"synthetic bytecode; never executed")
    (root / "native.dll").write_bytes(b"synthetic binary; never loaded")
    (root / "METADATA").write_bytes(b"Name: generated\nVersion: 1\n")
    manifest = tmp_path / "software.json"
    service = SoftwareInventoryService()
    captured = service.capture(root)
    service.save(captured, manifest)
    return service, root, manifest, captured


def test_complete_tree_readback_includes_bytecode_native_code_and_empty_directories(software):
    service, root, manifest, captured = software
    assert service.load(root, manifest) == captured
    assert service.verify(root, manifest) == captured.summary()
    assert len(captured.files) == 4 and len(captured.directories) == 4
    assert str(root) not in manifest.read_text(encoding="utf-8")
    assert str(root) not in json.dumps(captured.summary())
    with pytest.raises(FileExistsError):
        service.save(captured, manifest)
    with pytest.raises(FileInventoryError, match="outside"):
        service.save(captured, root / "inventory.json")


@pytest.mark.parametrize("fault", ["source", "native", "bytecode", "add", "remove", "directory", "same_stat"])
def test_unchanged_package_version_cannot_hide_code_or_membership_drift(software, fault):
    service, root, manifest, _ = software
    path = root / "package" / "module.py"
    if fault == "source":
        path.write_bytes(b"changed source")
    elif fault == "native":
        (root / "native.dll").write_bytes(b"changed binary")
    elif fault == "bytecode":
        (root / "package" / "__pycache__" / "module.pyc").write_bytes(b"changed bytecode")
    elif fault == "add":
        (root / "injected.py").write_bytes(b"unexpected")
    elif fault == "remove":
        path.unlink()
    elif fault == "directory":
        (root / "empty").rmdir()
    else:
        before = path.stat()
        path.write_bytes(b"VALUE = 2\n")
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert (root / "METADATA").read_bytes() == b"Name: generated\nVersion: 1\n"
    with pytest.raises(FileInventoryError, match="changed"):
        service.verify(root, manifest)


def test_capture_cancellation_limits_and_progress(software, monkeypatch):
    service, root, _, _ = software
    with pytest.raises(InterruptedError):
        service.capture(root, should_cancel=lambda: True)
    updates = []
    service.capture(root, progress=lambda *args: updates.append(args))
    assert any(0 < done <= total for done, total, _ in updates)
    monkeypatch.setattr(module, "MAX_FILES", 2)
    with pytest.raises(FileInventoryError, match="entry bound"):
        service.capture(root)
    monkeypatch.setattr(module, "MAX_FILES", 200_000)
    monkeypatch.setattr(module, "MAX_BYTES", 1)
    with pytest.raises(FileInventoryError, match="byte bound"):
        service.capture(root)
    monkeypatch.setattr(module, "MAX_BYTES", 1024)
    monkeypatch.setattr(module, "MAX_SECONDS", -1)
    with pytest.raises(FileInventoryError, match="inspection time"):
        service.capture(root)


def test_hash_pool_is_bounded_and_drains_before_cancellation_returns(software, monkeypatch):
    import threading
    import time
    service, root, _, _ = software
    for index in range(12):
        (root / f"generated-{index}.py").write_bytes(b"synthetic")
    active = 0
    peak = 0
    lock = threading.Lock()
    original = module._hash_file
    def slow_hash(*args):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        try:
            time.sleep(.02)
            return original(*args)
        finally:
            with lock:
                active -= 1
    monkeypatch.setattr(module, "_hash_file", slow_hash)
    caller = threading.get_ident()
    def cancel():
        assert threading.get_ident() == caller
        return peak >= 2
    with pytest.raises(InterruptedError):
        service.capture(root, should_cancel=cancel)
    # The qualified suite inventory uses at most eight hashing workers.
    assert 2 <= peak <= 8 and active == 0


def test_directory_allocation_size_is_not_a_content_identity(software, monkeypatch):
    import stat
    service, root, manifest, captured = software
    original = module.checked_path_identity
    size = 0
    def variable_directory_allocation(path, observed):
        nonlocal size
        value = original(path, observed)
        if stat.S_ISDIR(observed.st_mode):
            size = 4096 if size == 0 else 0
            return (*value[:2], size, *value[3:])
        return value
    monkeypatch.setattr(module, "checked_path_identity", variable_directory_allocation)
    assert service.verify(root, manifest) == captured.summary()


def test_symlink_is_rejected_without_reading_target(software, tmp_path):
    service, root, _, _ = software
    outside = tmp_path / "unselected"
    outside.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Host does not allow creating a synthetic symlink")
    with pytest.raises(FileInventoryError, match="redirected"):
        service.capture(root)


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"future": 1}, {"root_identity": [1]},
    {"files": [["../outside", [1, 2, 0, 0, 0], "a" * 64]]},
    {"files": [["C:/outside", [1, 2, 0, 0, 0], "a" * 64]]},
    {"files": [["module.py", [1, 2, 0, 0, 0], "not a hash"]]},
])
def test_untrusted_inventory_schema_and_paths_are_rejected(software, change):
    service, root, manifest, captured = software
    manifest.write_bytes(canonical({**captured.payload(), **change}))
    with pytest.raises(FileInventoryError):
        service.load(root, manifest)


def test_changed_file_during_hash_and_added_file_during_capture_are_rejected(software, monkeypatch):
    service, root, _, _ = software
    original = module._hash_file
    first = True
    def mutate_after_hash(*args, **kwargs):
        nonlocal first
        digest = original(*args, **kwargs)
        if first:
            first = False
            (root / "added.py").write_bytes(b"new")
        return digest
    monkeypatch.setattr(module, "_hash_file", mutate_after_hash)
    with pytest.raises(FileInventoryError, match="changed"):
        service.capture(root)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job process boundary")
@pytest.mark.parametrize("fault", ["success", "before_create", "before_resume", "after_run"])
def test_process_checks_inventory_at_owned_launch_boundaries(software, tmp_path, monkeypatch, fault):
    _, root, manifest, captured = software
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    target = root / "package" / "module.py"
    script = tmp_path / "child.py"
    script.write_text(f"from pathlib import Path\nPath({str(target)!r}).write_bytes(b'changed by generated child')\n" if fault == "after_run" else "print('synthetic success')\n", encoding="utf-8")
    service = TrainingProcessService()
    plan = service.prepare(jobs_root, "run", (sys.executable, "-I", "-S", str(script)),
        inputs=(script,), inventories=((root, manifest),), preview_fingerprint="a" * 64)
    assert plan.schema_version == 2 and len(plan.inventories) == 1
    if fault == "before_create":
        target.write_bytes(b"changed before create")
    elif fault == "before_resume":
        original = service.backend.spawn_suspended
        def change_after_create(owner, *args, **kwargs):
            result = original(owner, *args, **kwargs)
            target.write_bytes(b"changed while suspended")
            return result
        monkeypatch.setattr(service.backend, "spawn_suspended", change_after_create)
    jobs = BackgroundJobManager()
    try:
        result = service.execute(plan, plan.fingerprint, jobs)
        assert result.status == ("exited_unverified" if fault == "success" else "failed"), result
        assert result.tree_stopped and not jobs.active()
        if fault == "success":
            rows, _ = TrainingRunJournal(plan.destination).read()
            receipt = rows[0]["details"]["plan"]
            assert receipt["schema_version"] == 2
            assert receipt["inventories"][0]["manifest_sha256"] == captured.fingerprint
            assert str(root) not in json.dumps(receipt)
            # Inventory v2 receipts recover without re-reading the runtime.
            pending = Path(plan.root) / ".trainer-active.json"
            _write_new(pending, service._pending(plan))
            target.write_bytes(b"changed after completion")
            recovered = service.recover(plan.destination, result.journal_tip)
            assert recovered.status == "exited_unverified" and not pending.exists()
    finally:
        jobs.shutdown()


def test_process_inventory_fingerprint_and_receipt_reject_unbound_manifest(software, tmp_path):
    _, root, manifest, _ = software
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    service = TrainingProcessService()
    plan = service.prepare(jobs_root, "run", (sys.executable, "-I", "-S", "-c", "pass"),
        inventories=((root, manifest),), preview_fingerprint="a" * 64)
    changed = replace(plan, inventories=(replace(plan.inventories[0], manifest_sha256="b" * 64),))
    assert changed.fingerprint != plan.fingerprint
    with pytest.raises(TrainingProcessError):
        changed.validate()
    receipt = json.loads(_bytes(service._receipt(plan)))
    receipt["inventories"][0]["manifest_sha256"] = "b" * 64
    with pytest.raises(TrainingProcessError):
        service._validate_receipt(receipt)


def test_manifest_swapped_after_regular_input_verification_is_rejected(software, tmp_path, monkeypatch):
    service, root, manifest, _ = software
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    owner = TrainingProcessService()
    plan = owner.prepare(jobs_root, "run", (sys.executable, "-I", "-S", "-c", "pass"),
        inventories=((root, manifest),), preview_fingerprint="a" * 64)
    original = SoftwareInventoryService.verify
    def swap_then_verify(self, *args, **kwargs):
        (root / "new.py").write_bytes(b"new")
        newer = self.capture(root)
        manifest.write_bytes(canonical(newer.payload()))
        return original(self, *args, **kwargs)
    monkeypatch.setattr(SoftwareInventoryService, "verify", swap_then_verify)
    with pytest.raises(TrainingProcessError, match="changed after"):
        owner._verify_inputs(plan)


@pytest.mark.skipif(os.name != "nt", reason="Windows Job process boundary")
def test_post_exit_inventory_verification_remains_cancellable(software, tmp_path, monkeypatch):
    _, root, manifest, _ = software
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    owner, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = owner.prepare(jobs_root, "run", (sys.executable, "-I", "-S", "-c", "pass"),
        inventories=((root, manifest),), preview_fingerprint="a" * 64)
    original = owner._verify_owned_inputs
    calls = 0
    def cancel_on_final_check(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3:
            jobs.cancel(jobs.active()[0].id)
        return original(*args, **kwargs)
    monkeypatch.setattr(owner, "_verify_owned_inputs", cancel_on_final_check)
    try:
        result = owner.execute(plan, plan.fingerprint, jobs)
        assert calls == 3 and result.status == "cancelled" and result.tree_stopped
        rows, _ = TrainingRunJournal(plan.destination).read()
        assert [row["state"] for row in rows][-2:] == ["stopping", "cancelled"]
        assert not jobs.active()
    finally:
        jobs.shutdown()


@pytest.mark.skipif(os.name != "nt", reason="Windows Job process boundary")
def test_prelaunch_budget_is_shared_and_stops_suspended_child(software, tmp_path, monkeypatch):
    from types import SimpleNamespace
    import time
    from core import training_process as process_module
    from core import training_verification as verification_module
    _, root, manifest, _ = software
    jobs_root = tmp_path / "jobs"
    jobs_root.mkdir()
    owner, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = owner.prepare(jobs_root, "run", (sys.executable, "-I", "-S", "-c", "pass"),
        inventories=((root, manifest),), preview_fingerprint="a" * 64)
    now = [0.0]
    clock = SimpleNamespace(monotonic=lambda: now[0], sleep=time.sleep)
    monkeypatch.setattr(process_module, "time", clock)
    monkeypatch.setattr(verification_module, "time", clock)
    original_verify = owner._verify_owned_inputs
    def consume_budget(*args, **kwargs):
        result = original_verify(*args, **kwargs)
        now[0] += 100
        return result
    monkeypatch.setattr(owner, "_verify_owned_inputs", consume_budget)
    original_spawn = owner.backend.spawn_suspended
    def slow_spawn(child, *args, **kwargs):
        result = original_spawn(child, *args, **kwargs)
        if args[0][-1] == "pass":
            now[0] += 81
        return result
    monkeypatch.setattr(owner.backend, "spawn_suspended", slow_spawn)
    try:
        result = owner.execute(plan, plan.fingerprint, jobs)
        assert result.status == "failed" and "verification deadline" in result.message
        assert result.tree_stopped and not jobs.active()
        rows, _ = TrainingRunJournal(plan.destination).read()
        assert "running" not in [row["state"] for row in rows]
        assert rows[-1]["state"] == "failed"
    finally:
        jobs.shutdown()
