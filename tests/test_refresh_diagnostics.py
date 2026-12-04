import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from core.refresh_diagnostics import RefreshTrace


def test_trace_keeps_only_fixed_vocabulary_and_safe_job_identifiers():
    trace = RefreshTrace()
    trace.add_request(
        action_code="C:/private/image.png", change_class="my secret tag",
        requested_count=-4, expansion_reason="folder names",
    )
    trace.bind_job("C:/private/job")
    trace.finish("user text must not survive")

    snapshot = trace.snapshot()
    assert snapshot["request"] == {
        "action_code": "unknown", "change_class": "unknown",
        "requested_count": None, "expansion_reason": "unknown",
    }
    assert snapshot["job_id"] == "unknown"
    assert snapshot["state"] == "unknown"
    assert "private" not in json.dumps(snapshot)


def test_trace_accumulates_measured_work_and_keeps_scope_history_bounded():
    trace = RefreshTrace()
    trace.add_request(requested_count=2)
    trace.bind_job(str(uuid4()))
    trace.start()
    with trace.phase("cache_read"):
        trace.count("previous_rows_loaded", 2)
    trace.count("not_a_counter", 99)
    for number in range(10):
        trace.scope(requested_count=number, final_count=number + 1, broad=number > 5)
    trace.finish("complete")

    snapshot = trace.snapshot()
    assert snapshot["job_id"] != "unknown"
    assert snapshot["counters"] == {"previous_rows_loaded": 2}
    assert snapshot["phases"]["cache_read"]["calls"] == 1
    assert snapshot["phases"]["cache_read"]["seconds"] >= 0
    assert len(snapshot["scopes"]) == 8
    assert snapshot["scopes"][0]["requested_count"] == 0
    assert snapshot["dropped_scope_samples"] == 2
    assert snapshot["queue_seconds"] >= 0
    assert snapshot["duration_seconds"] >= 0


def test_trace_coalesces_repeated_requests_and_records_observed_expansion_reason():
    trace = RefreshTrace()
    for _ in range(100):
        trace.add_request(
            action_code="image_data_changed", change_class="image_evidence",
            requested_count=2, expansion_reason="none",
        )
    trace.add_request(requested_count=None)
    trace.expansion_reason("dependency_cache_unavailable")
    trace.expansion_reason("dependency_cache_unavailable")

    snapshot = trace.snapshot()
    repeated = snapshot["requests"][0]
    assert repeated["request_count"] == 100
    assert repeated["requested_item_count"] == 200
    assert snapshot["total_request_count"] == 101
    assert snapshot["requests"][1]["all_scope_request_count"] == 1
    assert snapshot["expansion_reasons"] == ["dependency_cache_unavailable"]


def test_trace_keeps_only_uuid_job_ids():
    trace = RefreshTrace()
    trace.bind_job(uuid4().hex)
    assert trace.snapshot()["job_id"] != "unknown"
    trace.bind_job("a tag name must not be retained")
    assert trace.snapshot()["job_id"] == "unknown"


def test_request_aggregation_is_bounded_when_many_causal_tuples_arrive():
    trace = RefreshTrace()
    actions = [
        "refresh_request", "image_data_changed", "library_data_changed",
        "knowledge_changed", "tag_policy_changed", "visible_work_resume",
    ]
    changes = ["unknown", "image_evidence", "library_membership", "tag_identity",
               "tag_policy", "relationship"]
    reasons = ["none", "explicit_all", "incomplete_dependency_contract"]
    for number in range(33):
        trace.add_request(
            action_code=actions[number % len(actions)],
            change_class=changes[(number // len(actions)) % len(changes)],
            requested_count=number,
            expansion_reason=reasons[number // (len(actions) * len(changes))],
        )

    snapshot = trace.snapshot()
    assert len(snapshot["requests"]) == 32
    assert snapshot["dropped_request_count"] == 1
    assert snapshot["total_request_count"] == 33


def test_trace_is_thread_safe_and_snapshot_is_not_live_state():
    trace = RefreshTrace()
    trace.start()

    def record(_: int) -> None:
        with trace.phase("derive"):
            trace.count("derivation_computed")

    with ThreadPoolExecutor(max_workers=8) as workers:
        list(workers.map(record, range(80)))

    first = trace.snapshot()
    first["counters"]["derivation_computed"] = -1
    first["phases"]["derive"]["calls"] = -1
    second = trace.snapshot()
    assert second["counters"]["derivation_computed"] == 80
    assert second["phases"]["derive"]["calls"] == 80
