"""VID-01 executable design experiments, NOT a production media validator.

All records, receipts and decoded-output reports are fabricated in memory.
These tests exercise proposed invariants, not codecs, GPU execution, durable
transactions, model quality or existing CollectiGen video support.
"""

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json

import pytest


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             allow_nan=False).encode("utf-8")).hexdigest()


def positive_integer(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Expected a positive integer")
    return value


def presentation_times(ticks, time_base):
    if not isinstance(time_base, (tuple, list)) or len(time_base) != 2:
        raise ValueError("Expected a two-item rational time base")
    numerator, denominator = map(positive_integer, time_base)
    if not ticks or any(type(t) is not int for t in ticks):
        raise ValueError("Missing or invalid presentation timestamps")
    if any(right <= left for left, right in zip(ticks, ticks[1:])):
        raise ValueError("Ambiguous presentation order")
    return tuple(Fraction(t - ticks[0]) * Fraction(numerator, denominator)
                 for t in ticks)


def reviewed_caption(annotations, start, end):
    """Only facts explicitly reviewed for the entire selected interval apply."""
    if end <= start:
        raise ValueError("Empty interval")
    return [a["text"] for a in annotations
            if a["state"] == "confirmed" and a["scope"] == "interval"
            and a["start"] <= start and a["end"] >= end]


def split_conflicts(records, related_pairs):
    """Connected derivative/duplicate evidence groups cannot straddle splits."""
    parent = {r["id"]: r["id"] for r in records}

    def root(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for left, right in related_pairs:
        parent[root(left)] = root(right)
    roles = {}
    for record in records:
        roles.setdefault(root(record["id"]), set()).add(record["split"])
    return [group for group, values in roles.items() if len(values) > 1]


def preview_page(records, cancelled, limit=100):
    page = []
    records = iter(records)
    for _ in range(min(positive_integer(limit), 100)):
        if cancelled():
            break
        try:
            page.append(next(records))
        except StopIteration:
            break
    return page


def scratch_budget(width, height, frames, clips, cache_bytes, staging_bytes):
    # Explicit conservative research policy: two RGB8 clip buffers + dependencies.
    for value in (width, height, frames, clips):
        positive_integer(value)
    if cache_bytes < 0 or staging_bytes < 0:
        raise ValueError("Negative reservation")
    return width * height * frames * clips * 3 * 2 + cache_bytes + staging_bytes


def recipe_state(machine, recipe, override):
    """Synthetic resource-policy examples; these numbers are not model recipes."""
    kept = deepcopy(override)
    if recipe["revision"] != machine["recipe_revision"]:
        return "stale recipe", kept
    if machine["backend"] != recipe["backend"]:
        return "unsupported backend", kept
    if machine["free_vram"] is None:
        return "capacity unknown", kept
    if machine["free_vram"] < recipe["vram"]:
        return "wait or review smaller plan", kept
    if machine["free_disk"] < recipe["disk"]:
        return "storage blocked", kept
    if not machine["resources_ready"]:
        return "acquisition required", kept
    return "candidate for qualification", kept


def recover_job(receipt, observation, current_source, *, durable_receipt=True):
    """A reference decision table; no process control or durable writes occur."""
    if fingerprint(current_source) != receipt["source_digest"]:
        return "stale - replan", ()
    if not durable_receipt:
        return "submission uncertain - reconcile", ()
    if observation.get("job_id") != receipt["job_id"]:
        return "foreign or missing job - reconcile", ()
    state = observation["state"]
    if state == "running":
        return "reattach", ()
    if state in {"cancelled", "oom", "disk_full", "crashed"}:
        return "stopped - retain evidence", ()
    if state != "completed":
        return "unknown - reconcile", ()
    output = observation.get("output", {})
    required = {"hash_verified", "full_decode", "timing_matches", "shape_matches",
                "streams_match", "path_contained", "request_matches", "collision_free"}
    if any(output.get(key) is not True for key in required):
        return "quarantined - verification failed", ()
    return "verified - register idempotently", (receipt["job_id"], output["digest"])


def synthetic_job():
    source = {"asset_id": "synthetic-image", "raw": "  exact\nΩ metadata  ",
              "future": {"unknown": [1, {"nested": True}]}}
    receipt = {"job_id": "fabricated-job-1", "source_digest": fingerprint(source)}
    observation = {"job_id": receipt["job_id"], "state": "completed", "output": {
        "digest": "synthetic-output-digest", "hash_verified": True, "full_decode": True,
        "timing_matches": True, "shape_matches": True, "streams_match": True,
        "path_contained": True, "request_matches": True, "collision_free": True}}
    return source, receipt, observation


def test_rational_vfr_timing_does_not_assume_frame_number_divided_by_fps():
    times = presentation_times([9000, 12003, 18009], (1, 90000))
    assert times == (0, Fraction(1001, 30000), Fraction(3003, 30000))
    assert times[2] != Fraction(2 * 1001, 30000)


@pytest.mark.parametrize("ticks,base", [([], (1, 24)), ([0, 0], (1, 24)),
    ([1, 0], (1, 24)), ([0, True], (1, 24)), ([0, 1], (1, 0)), ([0, 1], (True, 24)),
    ([0, 1], None), ([0, 1], 24), ([0, 1], (1,)), ([0, 1], (1, 24, 1))])
def test_invalid_or_ambiguous_timing_requires_review(ticks, base):
    with pytest.raises(ValueError):
        presentation_times(ticks, base)


def test_frame_and_unreviewed_facts_never_become_whole_clip_caption():
    facts = [dict(text="red cube", scope="interval", state="confirmed", start=0, end=5),
             dict(text="turning", scope="frame", state="confirmed", start=0, end=5),
             dict(text="moving left", scope="interval", state="proposed", start=0, end=5),
             dict(text="blue background", scope="interval", state="confirmed", start=0, end=2)]
    before = deepcopy(facts)
    assert reviewed_caption(facts, 0, 5) == ["red cube"]
    assert facts == before


def test_exact_raw_unknown_fields_and_source_fingerprint_survive_roundtrip():
    source, receipt, _ = synthetic_job()
    restored = json.loads(json.dumps(source, ensure_ascii=False))
    assert restored == source
    assert restored["raw"].encode("utf-8") == source["raw"].encode("utf-8")
    assert fingerprint(restored) == receipt["source_digest"]
    restored["future"]["unknown"][1]["nested"] = False
    assert fingerprint(restored) != receipt["source_digest"]


def test_transitive_split_leakage_at_10000_metadata_records():
    records = [{"id": n, "split": "train"} for n in range(10000)]
    pairs = [(n, n + 1) for n in range(9999)]
    assert not split_conflicts(records, pairs)
    records[-1]["split"] = "validation"
    assert len(split_conflicts(records, pairs)) == 1


def test_preview_is_bounded_and_cancellation_keeps_unconsumed_work():
    records = iter(range(100000))
    assert len(preview_page(records, lambda: False, 10000)) == 100
    assert next(records) == 100
    checks = iter([False, False, True])
    assert preview_page(records, lambda: next(checks)) == [101, 102]
    assert next(records) == 103


def test_batch_disk_reservation_counts_decode_and_staging_not_just_mp4():
    one_rgb = 1280 * 720 * 121 * 3
    assert one_rgb == 334540800
    assert scratch_budget(1280, 720, 121, 2, 1000, 2000) == 4 * one_rgb + 3000


@pytest.mark.parametrize("change,expected", [({}, "candidate for qualification"),
    ({"backend": "cpu"}, "unsupported backend"),
    ({"backend": "unknown"}, "unsupported backend"),
    ({"free_vram": None}, "capacity unknown"),
    ({"free_vram": 4}, "wait or review smaller plan"),
    ({"free_disk": 1}, "storage blocked"),
    ({"recipe_revision": "old"}, "stale recipe"),
    ({"resources_ready": False}, "acquisition required")])
def test_machine_guidance_preserves_expert_override(change, expected):
    machine = dict(backend="cuda", free_vram=16, free_disk=80,
                   recipe_revision="synthetic-v1", resources_ready=True)
    recipe = dict(backend="cuda", vram=12, disk=40, revision="synthetic-v1")
    machine.update(change)
    override = {"duration": "user choice", "seed": 42}
    assert recipe_state(machine, recipe, override) == (expected, override)


@pytest.mark.parametrize("fault", ["cancelled", "oom", "disk_full", "crashed"])
def test_interrupted_jobs_never_register_partial_outputs(fault):
    source, receipt, observation = synthetic_job()
    observation["state"] = fault
    assert recover_job(receipt, observation, source) == ("stopped - retain evidence", ())


@pytest.mark.parametrize("failure", ["hash_verified", "full_decode", "timing_matches",
    "shape_matches", "streams_match", "path_contained", "request_matches", "collision_free"])
def test_each_output_gate_is_required_even_after_completed_message(failure):
    source, receipt, observation = synthetic_job()
    observation["output"][failure] = False
    assert recover_job(receipt, observation, source) == ("quarantined - verification failed", ())


def test_reconnect_ambiguous_submission_stale_source_and_idempotent_registration():
    source, receipt, observation = synthetic_job()
    first = recover_job(receipt, observation, source)
    registry = {first[1]}
    registry.add(recover_job(receipt, observation, source)[1])
    assert len(registry) == 1
    assert recover_job(receipt, observation, source, durable_receipt=False)[1] == ()
    observation["state"] = "running"
    assert recover_job(receipt, observation, source)[0] == "reattach"
    observation["job_id"] = "other-users-job"
    assert recover_job(receipt, observation, source)[1] == ()
    source["raw"] += " changed"
    assert recover_job(receipt, observation, source)[0] == "stale - replan"
