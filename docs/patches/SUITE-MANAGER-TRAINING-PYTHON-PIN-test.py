import sys
from types import SimpleNamespace

import pytest

from core import training_preflight as preflight
from core.training_process import ProcessInput, TrainingProcessError


class Reply:
    name = "synthetic.json"
    raw = b"{}"

    def __init__(self, request, progress):
        pass

    def close(self):
        pass


def test_frozen_preflight_carries_reviewed_python_into_prepared_command(tmp_path, monkeypatch):
    python = tmp_path / "python.exe"
    python.write_bytes(b"synthetic exact executable bytes")
    pin = ProcessInput.capture(python)
    service = preflight.ContainedRuntimeQualificationService(worker_python=pin)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    staged = []
    def prepare(root, name, command, **kwargs):
        staged.append(command)
        return SimpleNamespace(inputs=(pin,), fingerprint="synthetic")
    def stop_before_native(plan, fingerprint, jobs, **kwargs):
        raise TrainingProcessError("synthetic stop before native execution")
    service.process = SimpleNamespace(prepare=prepare, execute=stop_before_native)
    with pytest.raises(TrainingProcessError, match="synthetic stop"):
        service._run({"nonce": "fixture"}, tmp_path, None, worker="synthetic", reply_type=Reply)
    assert staged[0][:5] == (str(python), "-I", "-S", "-B", "synthetic")


def test_changed_pin_is_refused_before_bundle_and_after_plan(tmp_path, monkeypatch):
    python = tmp_path / "python.exe"
    python.write_bytes(b"original")
    pin = ProcessInput.capture(python)
    service = preflight.ContainedRuntimeQualificationService(worker_python=pin)
    def denied(*args, **kwargs):
        pytest.fail("Changed interpreter reached external work")
    service.process = SimpleNamespace(prepare=denied, execute=denied)
    python.write_bytes(b"changed")
    with pytest.raises(TrainingProcessError, match="interpreter changed"):
        service._run({"operation": "dataset_admission"}, tmp_path, None, worker="synthetic")
    assert sorted(item.name for item in tmp_path.iterdir()) == ["python.exe"]
    service = preflight.ContainedRuntimeQualificationService(worker_python=ProcessInput.capture(python))
    service.process = SimpleNamespace(prepare=lambda *args, **kwargs: SimpleNamespace(inputs=(pin,)),
                                      execute=denied)
    with pytest.raises(TrainingProcessError, match="changed during preparation"):
        service._run({"nonce": "fixture"}, tmp_path, None, worker="synthetic", reply_type=Reply)
