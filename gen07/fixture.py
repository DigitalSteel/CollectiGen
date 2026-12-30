"""Source-synthetic saved generation requests and results for GEN-07.

Nothing here reads a real library, image, model, prompt history, adapter or
signed artefact. Every request/result pair is authored synthetic evidence with
an explicit identity, origin, state, library role and captured version so the
agent can show exact lineage and record a reviewed outcome without touching
confirmed knowledge.

The records live in the same approval-gated store shape as ASSIST-05/GEN-13,
so the transaction, stale guard, backup, atomic commit, read-back and undo are
reused verbatim. Each record starts with an empty ``outcome_learning`` field;
only approval fills it.
"""
from __future__ import annotations

from pathlib import Path

from assist05 import fixture as assist_fixture

SCOPE = dict(assist_fixture.SCOPE)
ELIGIBLE_ROLES = {"network-shared", "cloud-synced", "removable-archive"}
EXCLUDED_ROLES = {"local-only", "unclassified"}

OUTCOMES = ("useful", "failed", "mixed")
REASON_CODES = {
    "useful": ("matched_intent", "good_quality", "reusable_prompt", "reusable_settings"),
    "failed": ("wrong_subject", "visible_artifact", "prompt_mismatch",
               "unstable_output", "resource_error"),
    "mixed": ("partial_match", "inconsistent_samples", "matched_intent",
              "visible_artifact", "reusable_prompt"),
}
FIXTURE_ID = "gen07-synthetic-generation-outcomes-v1"
SOURCE_REVISION = "gen07-fixture-rev-1"


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def _digest(value: object) -> str:
    return assist_fixture.sha256(canonical(value))


def _saved_request(*, request_id, model, model_hash, resource, resource_hash,
                   adapter, adapter_version, prompt, settings, stages):
    """The frozen request shape read by the GEN-07 saved-request UI."""
    return {
        "schema_version": 1,
        "request_id": request_id,
        "origin": "saved_request",
        "state": "recorded",
        "prepared": {"plan": {"request": {
            "model": model,
            "model_hash": model_hash,
            "resource_id": resource,
            "resource_hash": resource_hash,
            "adapter": adapter,
            "adapter_version": adapter_version,
            "prompt": prompt,
            "settings": settings,
            "stages": stages,
        }}},
    }


def _result(*, result_id, request_id, output_sha256, output_bytes, output_format):
    return {
        "result_id": result_id,
        "origin": "generated_result",
        "state": "recorded",
        "produced_from_request_id": request_id,
        "output": {"sha256": output_sha256, "bytes": output_bytes, "format": output_format},
    }


def _evidence(*, request, result, samples, captured_at, freshness, note):
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "captured_at": captured_at,
        "evidence_freshness": freshness,
        "note": note,
        "request": request,
        "result": result,
        "request_sha256": _digest(request),
        "result_sha256": _digest(result),
        "samples": samples,
    }


MOONLIT_REQUEST = _saved_request(
    request_id="req-moonlit-0001",
    model="synthetic-portrait-xl", model_hash="sha256:" + "a" * 64,
    resource="ckpt/synthetic-portrait-xl.safetensors",
    resource_hash="sha256:" + "b" * 64,
    adapter="comfy-hotshot", adapter_version="1.4.2",
    prompt="moonlit ceremonial portrait, long silver hair",
    settings={"seed": 12345, "steps": 28, "sampler": "dpmpp_2m"},
    stages=[{"kind": "generate", "inputs": [], "scheduler": "default"}],
)
MOONLIT_RESULT = _result(
    result_id="res-moonlit-0001", request_id="req-moonlit-0001",
    output_sha256="sha256:" + "c" * 64, output_bytes=842_112, output_format="png",
)
MOONLIT_EVIDENCE = _evidence(
    request=MOONLIT_REQUEST, result=MOONLIT_RESULT,
    samples={"count": 3, "distinct_results": 3, "distinct_seeds": 3},
    captured_at="2026-12-20T10:00:00+00:00", freshness="current",
    note="Three recorded outputs from the exact saved request and identities.",
)

CRIMSON_REQUEST = _saved_request(
    request_id="req-crimson-0002",
    model="synthetic-anime-v2", model_hash="sha256:" + "d" * 64,
    resource="ckpt/synthetic-anime-v2.safetensors",
    resource_hash="sha256:" + "e" * 64,
    adapter="comfy-hotshot", adapter_version="1.4.2",
    prompt="crimson-eyed portrait, close framing",
    settings={"seed": 777, "steps": 20, "sampler": "euler_a"},
    stages=[{"kind": "generate", "inputs": [], "scheduler": "fast"}],
)
CRIMSON_RESULT = _result(
    result_id="res-crimson-0002", request_id="req-crimson-0002",
    output_sha256="sha256:" + "f" * 64, output_bytes=512_008, output_format="png",
)
CRIMSON_EVIDENCE = _evidence(
    request=CRIMSON_REQUEST, result=CRIMSON_RESULT,
    samples={"count": 1, "distinct_results": 1, "distinct_seeds": 1},
    captured_at="2026-11-02T09:30:00+00:00", freshness="stale",
    note="One recorded output; evidence predates the current adapter revision.",
)

DRIFTWOOD_REQUEST = _saved_request(
    request_id="req-driftwood-0003",
    model="synthetic-scenery-xl", model_hash="sha256:" + "1" * 64,
    resource="ckpt/synthetic-scenery-xl.safetensors",
    resource_hash="sha256:" + "2" * 64,
    adapter="diffusers", adapter_version="0.31.0",
    prompt="traveller on a driftwood shore",
    settings={"seed": 424242, "steps": 32, "sampler": "dpmpp_2m"},
    stages=[{"kind": "generate", "inputs": [], "scheduler": "default"}],
)
DRIFTWOOD_RESULT = _result(
    result_id="res-driftwood-0003", request_id="req-driftwood-0003",
    output_sha256="sha256:" + "3" * 64, output_bytes=1_024_004, output_format="png",
)
DRIFTWOOD_EVIDENCE = _evidence(
    request=DRIFTWOOD_REQUEST, result=DRIFTWOOD_RESULT,
    samples={"count": 2, "distinct_results": 2, "distinct_seeds": 2},
    captured_at="2026-12-22T16:45:00+00:00", freshness="current",
    note="Two recorded outputs; one matched the goal, one did not.",
)

LOCAL_REQUEST = _saved_request(
    request_id="req-local-0004",
    model="synthetic-private", model_hash="sha256:" + "4" * 64,
    resource="ckpt/synthetic-private.safetensors",
    resource_hash="sha256:" + "5" * 64,
    adapter="comfy-hotshot", adapter_version="1.4.2",
    prompt="private local-only sample",
    settings={"seed": 1, "steps": 10, "sampler": "euler"},
    stages=[{"kind": "generate", "inputs": [], "scheduler": "default"}],
)
LOCAL_RESULT = _result(
    result_id="res-local-0004", request_id="req-local-0004",
    output_sha256="sha256:" + "6" * 64, output_bytes=64_000, output_format="png",
)
LOCAL_EVIDENCE = _evidence(
    request=LOCAL_REQUEST, result=LOCAL_RESULT,
    samples={"count": 1, "distinct_results": 1, "distinct_seeds": 1},
    captured_at="2026-12-01T00:00:00+00:00", freshness="current",
    note="Local Only scope probe: must never be read by an agent action.",
)


def _record(record_id, role, evidence):
    return {
        "id": record_id,
        "record_kind": "generation_outcome_learning",
        "library_role": role,
        "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"],
        "destination_id": SCOPE["destination_id"],
        "outcome_learning": None,
        "version": 1,
        "evidence": evidence,
    }


RECORDS = [
    _record("genres-moonlit", "network-shared", MOONLIT_EVIDENCE),
    _record("genres-crimson", "cloud-synced", CRIMSON_EVIDENCE),
    _record("genres-driftwood", "removable-archive", DRIFTWOOD_EVIDENCE),
    _record("genres-local", "local-only", LOCAL_EVIDENCE),
]


def build(root: Path) -> Path:
    """Create a fresh GEN-07 fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    (root / "records.json").write_bytes(canonical(RECORDS))
    (root / "scope.json").write_bytes(canonical(SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "note": "Synthetic saved requests and generated results only. No real "
                "model, library, prompt history, adapter or signed artefact.",
        "records_sha256": assist_fixture.sha256((root / "records.json").read_bytes()),
        "result_ids": [r["evidence"]["result"]["result_id"] for r in RECORDS],
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root
