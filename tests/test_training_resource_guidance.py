"""Synthetic trial GPU telemetry, with no hardware query or native trainer."""
from __future__ import annotations

import hashlib
from threading import Event
from types import SimpleNamespace
import time

import pytest

from core.training_process import _bytes
from core import training_resource_guidance as memory


def fixture(tmp_path):
    destination = tmp_path / "run"
    destination.mkdir()
    receipt = tmp_path / "device.json"
    receipt.write_bytes(_bytes({"kind": "sdxl_device_observation", "observation": {
        "device_type": "cuda", "cuda_index": 0, "name": "Synthetic GPU",
        "total_memory_bytes": 16 * 1024**3}}))
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    plan = SimpleNamespace(destination=destination, fingerprint="a" * 64,
        preview_fingerprint="b" * 64)
    contract = {"qualification": {"runtime_profile": "synthetic-runtime"},
        "process": {"inputs": [{"purpose": "device_receipt", "path": str(receipt), "sha256": digest}]}}
    return plan, contract


def test_sampled_high_water_is_bound_retained_and_stale_refused(tmp_path, monkeypatch):
    plan, contract = fixture(tmp_path)
    entered = Event()
    readings = iter((2 * 1024**3, 3 * 1024**3))
    monkeypatch.setattr(memory, "TrainingRunJournal", lambda _: SimpleNamespace(read=lambda: (
        [{"state": "running", "details": {"pid": 123}}], "c" * 64)))
    def sample(pid, name, total):
        assert (pid, name, total) == (123, "Synthetic GPU", 16 * 1024**3)
        entered.set()
        try: return next(readings)
        except StopIteration: return None
    sampler = memory.TrialMemorySampler(plan, contract, sample_source=sample)
    sampler.start()
    assert entered.wait(2)
    deadline = time.monotonic() + 2
    while sampler._count < 2 and time.monotonic() < deadline:
        time.sleep(.01)
    observed = sampler.stop()
    assert sampler._thread is not None and not sampler._thread.is_alive()
    assert observed.sample_count == 2 and observed.sampled_high_water_bytes == 3 * 1024**3
    assert "sampled lower bound" in observed.display()
    assert "not a no-OOM guarantee" in observed.display()
    assert memory.retain_observation(plan, contract, observed) == observed
    assert memory.load_observation(plan, contract) == observed
    assert memory.retain_observation(plan, contract, observed) == observed
    changed = {**contract, "process": {"inputs": [{**contract["process"]["inputs"][0],
        "sha256": "f" * 64}]}}
    with pytest.raises(ValueError, match="stale"):
        memory.load_observation(plan, changed)
    with pytest.raises(ValueError, match="stale"):
        memory.retain_observation(plan, changed, observed)
    path = plan.destination / memory.NAME
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="invalid"):
        memory.load_observation(plan, contract)


def test_missing_device_or_telemetry_remains_unknown(tmp_path, monkeypatch):
    plan, contract = fixture(tmp_path)
    contract["process"]["inputs"][0]["sha256"] = "f" * 64
    sampler = memory.TrialMemorySampler(plan, contract, sample_source=lambda *_: pytest.fail("No query"))
    sampler.start()
    observed = sampler.stop()
    assert observed.sample_count == 0 and observed.sampled_high_water_bytes is None
    assert "unavailable" in observed.display()


def test_native_parser_rejects_ambiguous_device_and_unavailable_process(monkeypatch):
    monkeypatch.setattr(memory, "_csv", lambda command: [
        ("gpu-one", "Synthetic GPU", "16384"), ("gpu-two", "Synthetic GPU", "16384")]
        if command.startswith("--query-gpu") else [("123", "gpu-one", "2048")])
    assert memory._native_sample(123, "Synthetic GPU", 16 * 1024**3) is None
    monkeypatch.setattr(memory, "_csv", lambda command: [("gpu-one", "Synthetic GPU", "16384")]
        if command.startswith("--query-gpu") else [("123", "gpu-one", "N/A")])
    assert memory._native_sample(123, "Synthetic GPU", 16 * 1024**3) is None
    monkeypatch.setattr(memory, "_csv", lambda command: [("gpu-one", "Synthetic GPU", "16384")]
        if command.startswith("--query-gpu") else [("123", "gpu-one", "2048")])
    assert memory._native_sample(123, "Synthetic GPU", 16 * 1024**3) == 2048 * 1024**2


def test_sample_after_process_stopped_is_discarded(tmp_path, monkeypatch):
    plan, contract = fixture(tmp_path)
    reads = iter((([{"state": "running", "details": {"pid": 123}}], "a" * 64),
        ([{"state": "running", "details": {"pid": 123}},
          {"state": "stopping", "details": {}}], "b" * 64)))
    monkeypatch.setattr(memory, "TrainingRunJournal", lambda _: SimpleNamespace(read=lambda: next(reads)))
    sampler = memory.TrialMemorySampler(plan, contract,
        sample_source=lambda *_: (sampler._stop.set() or 2 * 1024**3))
    sampler._run()
    observed = sampler.stop()
    assert observed.sample_count == 0 and observed.sampled_high_water_bytes is None
