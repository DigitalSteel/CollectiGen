"""Synthetic memory evidence checks; no live server or model inspection."""
import pytest

from core.generation_resource_guard import (assess_memory,
    classify_memory_failure, normalize_swarm_memory)


def response(*, total=16 << 30, used=6 << 30, free=10 << 30):
    return {"gpus": {"private device name": {"total_memory": total,
            "used_memory": used, "free_memory": free, "model": "private model"}},
            "cpu": {"private": "do not retain"}, "session_id": "private session"}


def qualified_memory_fixture():
    from datetime import datetime, timezone
    from core.generation_resource_guard import _digest
    stages = [{"kind": "base", "width": 512, "height": 512}]
    now = datetime.now(timezone.utc).isoformat()
    observation = {"status": "measured", "available_vram_gib": 5,
                   "total_vram_gib": 16, "observed_at": now,
                   "gpu_fingerprint": "gpu", "competing_gpu_jobs": 0}
    context = {"identity_verified": True, "request_fingerprint": "a" * 64,
               "runtime_fingerprint": "b" * 64, "hardware_fingerprint": "c" * 64,
               "reported_gpu_fingerprint": "gpu"}
    row = {**{k: context[k] for k in ("request_fingerprint", "runtime_fingerprint", "hardware_fingerprint")},
           "schema_id": "collectigen.generation-memory-evidence.v1", "qualified": True,
           "kind": "measured", "scope": "request_process", "coverage": "complete_request",
           "completed": True, "successful": True, "competing_gpu_jobs": 0,
           "measurement_sha256": "d" * 64, "stages_fingerprint": _digest(stages),
           "peak_vram_gib": 6, "observed_at": now}
    return stages, context, observation, row


@pytest.mark.parametrize("field,value", [
    ("qualified", False), ("schema_id", "future"), ("request_fingerprint", "e" * 64),
    ("runtime_fingerprint", "e" * 64), ("hardware_fingerprint", "e" * 64),
    ("stages_fingerprint", "e" * 64), ("observed_at", "2000-01-01T00:00:00Z"),
    ("observed_at", "2999-01-01T00:00:00Z"), ("observed_at", "2026-01-01"),
    ("scope", "whole_device"), ("coverage", "partial"), ("completed", False),
    ("successful", False), ("competing_gpu_jobs", 1), ("competing_gpu_jobs", False),
    ("measurement_sha256", "missing"), ("peak_vram_gib", float("nan")),
    ("peak_vram_gib", float("inf")), ("peak_vram_gib", True), ("peak_vram_gib", 17),
])
def test_unqualified_peak_history_never_grants_or_refuses_admission(field, value):
    from copy import deepcopy
    from core.generation_resource_guard import assess_memory_evidence
    stages, context, observation, row = qualified_memory_fixture()
    row[field] = value
    before = deepcopy(row)
    result = assess_memory_evidence(stages, context, observation, [row])
    assert result["evidence"] == "unknown" and result["assessment"] == "not_proven"
    assert result["unqualified_samples"] == 1
    assert row == before  # Retain raw records, without silent migration or deletion.


def test_exact_profiles_use_highest_peak_and_require_current_uncontended_memory():
    from core.generation_resource_guard import assess_memory_evidence
    stages, context, observation, row = qualified_memory_fixture()
    result = assess_memory_evidence(stages, context, observation,
                                    [{**row, "peak_vram_gib": 2}, row])
    assert result["peak_vram_gib"] == 6 and result["assessment"] == "limited"
    assert result["observed_peak_range_gib"] == [2, 6]
    assert "2.00–6.00 GiB" in result["message"] and "not a predicted range" in result["message"]
    for changes in ({"competing_gpu_jobs": None}, {"competing_gpu_jobs": 1},
                    {"observed_at": "2000-01-01T00:00:00Z"},
                    {"available_vram_gib": 16}):
        result = assess_memory_evidence(stages, context, {**observation, **changes}, [row])
        assert result["assessment"] == "not_proven"
    estimated = {**row, "kind": "estimated", "scope": "estimate", "basis": "Synthetic calibrated estimator"}
    result = assess_memory_evidence(stages, context, observation, [estimated])
    assert result["evidence"] == "estimated" and result["assessment"] == "not_proven"
    assert result["observed_peak_range_gib"] is None
    assert assess_memory_evidence(stages, {**context, "identity_verified": False}, observation, [row])["evidence"] == "unknown"
    assert assess_memory_evidence(stages, context, observation, [row] * 257)["reason"] == "incomplete_review"


def test_observed_range_excludes_estimates_and_inapplicable_history():
    from core.generation_resource_guard import assess_memory_evidence
    stages, context, observation, row = qualified_memory_fixture()
    samples = [row, {**row, "peak_vram_gib": 3}, {**row, "peak_vram_gib": 1, "qualified": False},
        {**row, "peak_vram_gib": 2, "kind": "estimated", "scope": "estimate", "basis": "synthetic"},
        {**row, "peak_vram_gib": 9, "request_fingerprint": "f" * 64}]
    result = assess_memory_evidence(stages, context, observation, samples)
    assert result["observed_peak_range_gib"] == [3, 6] and result["qualified_samples"] == 2
    assert result["peak_vram_gib"] == 6 and result["assessment"] == "limited"
    assert assess_memory_evidence(stages, {}, observation, samples)["observed_peak_range_gib"] is None


@pytest.mark.parametrize("timestamp", [None, "garbage", "2000-01-01T00:00:00Z", "2999-01-01T00:00:00Z"])
def test_stale_or_undated_zero_free_cannot_block_current_work(timestamp):
    from core.generation_resource_guard import review_memory_observation
    _, _, observation, _ = qualified_memory_fixture()
    observation.update(available_vram_gib=0, observed_at=timestamp)
    assert review_memory_observation(observation)["status"] == "unknown"


def test_peak_request_identity_includes_seed_companions_conditioning_and_settings():
    from copy import deepcopy
    from core.generation_resource_guard import memory_request_key
    p = {"payload": {"seed": 1, "prompt": "synthetic", "steps": 20},
         "capabilities": {"fingerprint": "reported runtime"}, "binding": {"resource_id": "model"}}
    key = memory_request_key(p)
    for field, value in (("seed", 2), ("steps", 21), ("precision", "fp8"), ("offload", True)):
        changed = deepcopy(p); changed["payload"][field] = value
        assert memory_request_key(changed) != key
    for field in ("components", "conditioning", "source_image", "mask", "output_plan", "refinement"):
        changed = deepcopy(p); changed[field] = {"exact": "changed"}
        assert memory_request_key(changed) != key
    changed = deepcopy(p); changed["payload"]["session_id"] = "new session"
    assert memory_request_key(changed) == key


def test_normalize_one_gpu_discards_identity_and_requires_consistent_bytes():
    measured = normalize_swarm_memory(response())
    assert measured == {"status": "measured", "available_vram_gib": 10.0,
        "total_vram_gib": 16.0,
        "message": "Current free VRAM was observed on one GPU; it can change before allocation."}
    assert "private" not in str(measured)
    assert normalize_swarm_memory(response(free=11 << 30))["status"] == "unknown"
    assert normalize_swarm_memory(response(free=True))["status"] == "unknown"
    multiple = response(); multiple["gpus"]["another device"] = multiple["gpus"]["private device name"]
    ambiguous = normalize_swarm_memory(multiple)
    assert ambiguous["status"] == "unknown" and ambiguous["available_vram_gib"] is None


def test_assess_uses_only_measured_free_and_qualified_explicit_peak():
    measured = normalize_swarm_memory(response())
    assert assess_memory(measured)["status"] == "not_proven"
    assert assess_memory(measured, required_peak_gib=8)["status"] == "not_proven"
    assert assess_memory(measured, required_peak_gib=12)["status"] == "limited"
    assert assess_memory(normalize_swarm_memory(response(used=16 << 30, free=0)))["status"] == "limited"
    assert assess_memory(normalize_swarm_memory(None))["status"] == "unknown"
    assert assess_memory({"status": "measured", "available_vram_gib": 0})["status"] == "unknown"
    for invalid in (0, -1, float("nan"), float("inf"), True, "12"):
        with pytest.raises(ValueError, match="qualified peak"):
            assess_memory(measured, required_peak_gib=invalid)


def test_oom_classifier_requires_explicit_error_evidence():
    assert classify_memory_failure({"error": "CUDA out of memory", "prompt": "private"})
    assert classify_memory_failure(MemoryError())
    assert classify_memory_failure(RuntimeError("HIP memory allocation failed"))
    assert classify_memory_failure(type("TorchOutOfMemoryError", (RuntimeError,), {})())
    assert classify_memory_failure({"error": {"message": "CUDA out of memory"}})
    assert not classify_memory_failure({"error": "Backend disconnected", "prompt": "out of memory"})
    assert not classify_memory_failure("model memory usage unknown")
    assert not classify_memory_failure(None)


def test_observed_cost_matching_excludes_seed_but_invalidates_computational_inputs():
    from copy import deepcopy
    from core.generation_resource_guard import request_cost_key, summarize_job_costs, device_fingerprint
    prepared = {"payload": {"seed": 42, "prompt": "synthetic prompt", "steps": 20},
                "capabilities": {"fingerprint": "runtime-1"}, "binding": {"resource_id": "model"}}
    raw = response(); raw["gpus"]["private device name"]["name"] = "test GPU"
    gpu = device_fingerprint(raw)
    assert len(gpu) == 64 and "private" not in gpu
    assert device_fingerprint(response()) == ""
    key = request_cost_key(prepared)
    receipt = {"state": "verified", "prepared": prepared,
               "observed_cost": {"request_key": key, "gpu_fingerprint": gpu,
                                 "elapsed_seconds": 12, "retained_bytes": 2048,
                                 "sampled_device_used_gib": 10}}
    obs = {"gpu_fingerprint": gpu}
    changed = deepcopy(prepared); changed["payload"]["seed"] = 99
    result = summarize_job_costs(changed, obs, [receipt], count=3)
    assert result["seconds_range"] == [36, 36]
    assert result["retained_bytes_range"] == [6144, 6144]
    assert "sampling may miss" in result["message"] and "unproven" in result["message"]
    for field, value in (("prompt", "different"), ("steps", 30), ("width", 512)):
        changed = deepcopy(prepared); changed["payload"][field] = value
        assert summarize_job_costs(changed, obs, [receipt])["status"] == "unknown"
    changed = deepcopy(prepared); changed["capabilities"]["fingerprint"] = "runtime-2"
    assert summarize_job_costs(changed, obs, [receipt])["status"] == "unknown"
    assert summarize_job_costs(prepared, {"gpu_fingerprint": "other"}, [receipt])["status"] == "unknown"
    assert summarize_job_costs(prepared, {}, [receipt])["status"] == "unknown"
    receipt["state"] = "failed"
    assert summarize_job_costs(prepared, obs, [receipt])["status"] == "unknown"


@pytest.mark.parametrize("field,value", [("elapsed_seconds", float("nan")),
    ("elapsed_seconds", True), ("retained_bytes", -1), ("retained_bytes", True)])
def test_malformed_observed_cost_is_not_an_estimate(field, value):
    from core.generation_resource_guard import request_cost_key, summarize_job_costs
    p = {"payload": {}, "capabilities": {"fingerprint": "runtime"}}
    sample = {"request_key": request_cost_key(p), "gpu_fingerprint": "gpu",
              "elapsed_seconds": 1, "retained_bytes": 12}
    sample[field] = value
    assert summarize_job_costs(p, {"gpu_fingerprint": "gpu"},
        [{"state": "verified", "prepared": p, "observed_cost": sample}])["status"] == "unknown"


def test_queue_forecast_requires_matching_evidence_for_every_changed_setting():
    from core.generation_resource_guard import request_cost_key, summarize_group_costs
    a = {"payload": {"steps": 20}, "capabilities": {"fingerprint": "runtime"}}
    b = {"payload": {"steps": 30}, "capabilities": {"fingerprint": "runtime"}}
    def receipt(p, duration):
        return {"state": "verified", "prepared": p, "observed_cost": {
            "request_key": request_cost_key(p), "gpu_fingerprint": "gpu",
            "elapsed_seconds": duration, "retained_bytes": 100}}
    partial = summarize_group_costs([a, b], {"gpu_fingerprint": "gpu"}, [receipt(a, 10)])
    assert partial["status"] == "unknown" and partial["matched"] == 1
    full = summarize_group_costs([a, b, a], {"gpu_fingerprint": "gpu"}, [receipt(a, 10), receipt(b, 20)])
    assert full["seconds_range"] == [40, 40]
    assert full["retained_bytes_range"] == [300, 300]


def test_unrecognized_history_rows_do_not_block_resource_guidance():
    from core.generation_resource_guard import summarize_job_costs
    prepared = {"payload": {}, "capabilities": {"fingerprint": "runtime"}}
    result = summarize_job_costs(prepared, {"gpu_fingerprint": "gpu"},
                                 [None, [], "invalid", {}])
    assert result["status"] == "unknown"
