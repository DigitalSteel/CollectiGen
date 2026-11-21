import sys
from types import SimpleNamespace

import pytest

from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import ProcessInput, ProcessInventory, TrainingProcessError


class Reply:
    name = "synthetic.json"
    raw = b"{}"

    def __init__(self, request, progress):
        pass

    def close(self):
        pass


def test_frozen_preflight_binds_exact_worker_inventory(tmp_path, monkeypatch):
    root = tmp_path / "worker"
    root.mkdir()
    python = root / "python.exe"
    python.write_bytes(b"synthetic")
    manifest = tmp_path / "worker-inventory.json"
    manifest.write_bytes(b"synthetic inventory")
    pin = ProcessInput.capture(python)
    inventory = ProcessInventory(str(root), str(manifest), ProcessInput.capture(manifest).sha256, 1, 9)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    request = {"nonce": "fixture"}
    def denied(*args, **kwargs):
        pytest.fail("Unqualified interpreter reached process execution")
    service = ContainedRuntimeQualificationService(worker_python=pin)
    service.process = SimpleNamespace(prepare=denied, execute=denied)
    with pytest.raises(TrainingProcessError, match="needs a reviewed Python software inventory"):
        service._run(request, tmp_path, None, worker="synthetic", reply_type=Reply)
    service = ContainedRuntimeQualificationService(worker_python=pin, worker_inventory=inventory)
    recorded = []
    def prepare(root, name, command, **kwargs):
        recorded.append((command[0], kwargs["inventories"]))
        return SimpleNamespace(inputs=(pin,), inventories=(inventory,), fingerprint="synthetic")
    def stop_before_native(*args, **kwargs):
        raise TrainingProcessError("synthetic stop")
    service.process = SimpleNamespace(prepare=prepare, execute=stop_before_native)
    with pytest.raises(TrainingProcessError, match="synthetic stop"):
        service._run(request, tmp_path, None, worker="synthetic", reply_type=Reply)
    assert recorded == [(str(python), ((str(root), str(manifest)),))]
    service.process = SimpleNamespace(prepare=lambda *args, **kwargs: SimpleNamespace(inventories=()),
                                      execute=denied)
    with pytest.raises(TrainingProcessError, match="inventory changed during preparation"):
        service._run(request, tmp_path, None, worker="synthetic", reply_type=Reply)
    service.process = SimpleNamespace(prepare=denied, execute=denied)
    manifest.write_bytes(b"changed")
    with pytest.raises(TrainingProcessError, match="inventory changed"):
        service._run(request, tmp_path, None, worker="synthetic", reply_type=Reply)


def test_real_process_plan_refuses_changed_worker_dependency(tmp_path, monkeypatch):
    from core.training_file_inventory import SoftwareInventoryService
    from core.training_process import TrainingProcessService

    root = tmp_path / "worker"
    root.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    python = root / "python.exe"
    python.write_bytes(b"synthetic python")
    dll = root / "python-test.dll"
    dll.write_bytes(b"synthetic dependency")
    worker = tmp_path / "worker.py"
    worker.write_bytes(b"# inert fixture\n")
    manifest = tmp_path / "inventory.json"
    service = SoftwareInventoryService()
    captured = service.capture(root)
    service.save(captured, manifest)
    pin = ProcessInput.capture(python)
    inventory = ProcessInventory(str(root), str(manifest), ProcessInput.capture(manifest).sha256,
                                 len(captured.files), captured.byte_count)
    preflight = ContainedRuntimeQualificationService(worker_python=pin, worker_inventory=inventory)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    def verify_without_spawn(plan, *args, **kwargs):
        assert plan.inventories == (inventory,)
        TrainingProcessService._verify_inputs(plan)
        dll.write_bytes(b"changed dependency")
        TrainingProcessService._verify_inputs(plan)
        pytest.fail("Changed dependency would reach process start")

    monkeypatch.setattr(preflight.process, "execute", verify_without_spawn)
    with pytest.raises(RuntimeError, match="changed"):
        preflight._run({"nonce": "fixture"}, work, None, worker=worker, reply_type=Reply)
    assert not list(work.iterdir())
