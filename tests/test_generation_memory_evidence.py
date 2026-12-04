"""Synthetic provenance fixtures only; no native telemetry or installed files."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from core.generation_memory_evidence import (
    GenerationMemoryEvidenceProvider, NativeMemoryAttestation, TRACE_SCHEMA,
    UnavailableNativeMemoryVerifier, evidence_digest, qualify_measurement, retain_measurement,
)
from core.generation_resource_guard import assess_memory_evidence, memory_request_key


def memory_fixture(prepared=None, output_sha256="f" * 64):
    now = datetime.now(timezone.utc)
    prepared = prepared or {"payload": {"seed": 42, "width": 512, "height": 512},
        "binding": {"resource_id": "sha256:" + "a" * 64},
        "capabilities": {"fingerprint": "synthetic runtime"}, "plan": {"request": {"stages": []}}}
    observation = {"status": "measured", "available_vram_gib": 5, "total_vram_gib": 16,
        "gpu_fingerprint": "b" * 64, "competing_gpu_jobs": 0, "observed_at": now.isoformat()}
    trace = {"schema_id": TRACE_SCHEMA, "request_fingerprint": memory_request_key(prepared),
        "output_sha256": output_sha256,
        "stages_fingerprint": evidence_digest(prepared.get("plan", {}).get("request", {}).get("stages", [])),
        "runtime_fingerprint": "c" * 64, "hardware_fingerprint": "d" * 64,
        "process_fingerprint": "e" * 64, "gpu_fingerprint": "b" * 64,
        "scope": "request_process", "method": "native_high_water", "coverage": "complete_request",
        "completed": True, "successful": True, "dropped_events": 0, "counter_resets": 0, "competing_gpu_jobs": 0,
        "started_at": (now - timedelta(seconds=10)).isoformat(),
        "completed_at": (now - timedelta(seconds=5)).isoformat(),
        "events": [{"phase": phase, "elapsed_ns": index * 1_000_000_000,
                    "peak_bytes": (index + 1) * (1 << 30),
                    "process_fingerprint": "e" * 64, "gpu_fingerprint": "b" * 64}
                   for index, phase in enumerate(("begin", "load", "diffusion", "decode", "finish", "end"))]}
    return prepared, observation, trace


def fixture_attestation(prepared, observation, trace):
    # Identities deliberately come from fixture authority, not trace assertions.
    return NativeMemoryAttestation(memory_request_key(prepared), evidence_digest(trace),
        "c" * 64, "d" * 64, "e" * 64, "1" * 64, "b" * 64,
        datetime.now(timezone.utc).isoformat(), "process_allocation_high_water_v1")


class FixtureVerifier:
    available = True

    def __init__(self, prepared, observation, trace):
        self.issued = fixture_attestation(prepared, observation, trace)
        self.calls = 0

    def verify(self, prepared, observation, retained):
        self.calls += 1
        return self.issued if retained.get("measurement_sha256") == self.issued.measurement_sha256 else None


def test_default_verifier_performs_no_history_or_native_io():
    def forbidden(*args):
        pytest.fail("Unavailable native verification must not read history")
    provider = GenerationMemoryEvidenceProvider(forbidden)
    assert isinstance(provider.verifier, UnavailableNativeMemoryVerifier)
    assert provider({}, {}) == {"context": {}, "records": [], "reason": "native_verifier_unavailable"}
    assert provider.verifier.verify(None, None, None) is None


def test_verified_synthetic_trace_produces_exact_profile_without_exposing_raw_fields():
    prepared, observation, trace = memory_fixture()
    trace["future_field"] = {"private": "preserved only as raw evidence"}
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    original = deepcopy(retained)
    verifier = FixtureVerifier(prepared, observation, trace)
    provider = GenerationMemoryEvidenceProvider(lambda p: [retained], verifier)
    result = provider(prepared, observation)
    assert verifier.calls == 1 and retained == original
    assert "private" not in str(result) and "future_field" not in str(result)
    assessment = assess_memory_evidence([], result["context"], observation, result["records"])
    assert assessment["evidence"] == "measured" and assessment["assessment"] == "limited"
    assert assessment["peak_vram_gib"] == 6


@pytest.mark.parametrize("field,value", [
    ("schema_id", "future.schema"), ("scope", "whole_device"), ("method", "allocator_only"),
    ("method", "polled_device"), ("coverage", "partial"), ("completed", False),
    ("successful", False), ("dropped_events", 1), ("dropped_events", False),
    ("counter_resets", 1), ("competing_gpu_jobs", 1), ("runtime_fingerprint", "2" * 64),
    ("hardware_fingerprint", "2" * 64), ("process_fingerprint", "2" * 64),
    ("gpu_fingerprint", "2" * 64), ("stages_fingerprint", "2" * 64),
    ("started_at", "2000-01-01T00:00:00Z"), ("completed_at", "2999-01-01T00:00:00Z"),
    ("completed_at", "2026-01-01"),
])
def test_structural_claims_do_not_bypass_coverage_and_identity_checks(field, value):
    prepared, observation, trace = memory_fixture()
    trace[field] = value
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    proof = fixture_attestation(prepared, observation, trace)
    with pytest.raises(ValueError):
        qualify_measurement(retained, prepared, observation, proof)


@pytest.mark.parametrize("mutation", ["missing", "order", "clock_reset", "counter_reset",
    "negative", "bool", "oversized", "wrong_process", "wrong_gpu", "duration"])
def test_incomplete_phase_streams_never_become_request_peaks(mutation):
    prepared, observation, trace = memory_fixture()
    events = trace["events"]
    if mutation == "missing": events.pop()
    elif mutation == "order": events[2]["phase"] = "decode"
    elif mutation == "clock_reset": events[3]["elapsed_ns"] = 0
    elif mutation == "counter_reset": events[3]["peak_bytes"] = 1
    elif mutation == "negative": events[0]["peak_bytes"] = -1
    elif mutation == "bool": events[0]["elapsed_ns"] = False
    elif mutation == "oversized": events[-1]["peak_bytes"] = 17 << 30
    elif mutation == "wrong_process": events[3]["process_fingerprint"] = "2" * 64
    elif mutation == "wrong_gpu": events[3]["gpu_fingerprint"] = "2" * 64
    elif mutation == "duration": events[-1]["elapsed_ns"] += 10_000_000
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    with pytest.raises(ValueError):
        qualify_measurement(retained, prepared, observation, fixture_attestation(prepared, observation, trace))


@pytest.mark.parametrize("change", ["stale", "future", "unsupported", "mapping", "tampered", "changed_request"])
def test_stored_qualification_and_expired_attestations_do_not_authorize_admission(change):
    prepared, observation, trace = memory_fixture()
    trace.update(qualified=True, identity_verified=True)
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    proof = fixture_attestation(prepared, observation, trace)
    if change == "stale": proof = replace(proof, verified_at="2000-01-01T00:00:00Z")
    elif change == "future": proof = replace(proof, verified_at="2999-01-01T00:00:00Z")
    elif change == "unsupported": proof = replace(proof, capability="allocator_only")
    elif change == "mapping": proof = vars(proof)
    elif change == "tampered": retained["measurement"]["events"][-1]["peak_bytes"] += 1
    elif change == "changed_request": prepared["payload"]["seed"] += 1
    with pytest.raises(ValueError):
        qualify_measurement(retained, prepared, observation, proof)


def test_provider_bounds_history_and_rejects_identity_drift_during_review():
    prepared, observation, trace = memory_fixture()
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    verifier = FixtureVerifier(prepared, observation, trace)
    provider = GenerationMemoryEvidenceProvider(lambda p: [retained] * 257, verifier)
    assert provider(prepared, observation)["reason"] == "history_exceeds_bound" and verifier.calls == 0
    class Changing(FixtureVerifier):
        def verify(self, *args):
            proof = super().verify(*args)
            return replace(proof, current_process_fingerprint=("1" if self.calls == 1 else "2") * 64)
    provider = GenerationMemoryEvidenceProvider(lambda p: [retained, retained], Changing(prepared, observation, trace))
    assert provider(prepared, observation)["reason"] == "identity_changed_during_review"
    provider = GenerationMemoryEvidenceProvider(lambda p: [retained], SimpleUnavailable())
    assert provider(prepared, observation)["records"] == [{"qualified": False}]


class SimpleUnavailable:
    available = True

    def verify(self, *args):
        return None


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "x" * (512 * 1024)],
                         ids=["nan", "infinity", "oversized"])
def test_retention_rejects_nonfinite_and_oversized_raw_evidence(bad):
    prepared, _, trace = memory_fixture()
    trace["extra"] = bad
    with pytest.raises(ValueError):
        retain_measurement(trace, prepared, trace["output_sha256"])


def test_retention_preserves_unknown_schema_but_binds_request_output_and_bounds_events():
    prepared, _, trace = memory_fixture()
    trace.update(schema_id="future.schema", future={"kept": True}, qualified=True)
    retained = retain_measurement(trace, prepared, trace["output_sha256"])
    assert retained["measurement"] == trace and "qualified" not in retained
    with pytest.raises(ValueError, match="exact request"):
        retain_measurement(trace, prepared, "0" * 64)
    trace["events"] = [{}] * 2049
    with pytest.raises(ValueError, match="event count"):
        retain_measurement(trace, prepared, trace["output_sha256"])


@pytest.mark.parametrize("bad", [("tuple",), {1: "numeric key"}])
def test_retention_rejects_types_that_change_during_json_readback(bad):
    prepared, _, trace = memory_fixture()
    trace["unknown"] = bad
    with pytest.raises(ValueError, match="JSON types"):
        retain_measurement(trace, prepared, trace["output_sha256"])
