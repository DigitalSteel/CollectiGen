from __future__ import annotations

import hashlib
import time
from threading import Event
import pytest

from core.review_queue import ReviewTaskDatabase
from test_derived_refresh import _coordinator, _fixture, _review_factory, _run, _wait_for


def _receipt_for(coordinator, job_id):
    return next(item for item in coordinator.diagnostic_snapshot() if item.get("job_id") == job_id)


def test_unknown_dependency_contract_has_a_content_free_broad_trace(tmp_path):
    images, manager, _knowledge = _fixture(tmp_path, count=2)
    events, jobs, observed, coordinator = _coordinator(manager)
    try:
        events.publish(
            "knowledge_changed", complete=False, dependency_kind="untrusted private label",
            tag_ids=["a private tag name"],
        )
        _wait_for(observed, lambda item: item["state"] == "complete")

        receipt = coordinator.diagnostic_snapshot()[-1]
        request = receipt["requests"][0]
        assert request == {
            "action_code": "knowledge_changed", "change_class": "unknown",
            "expansion_reason": "incomplete_dependency_contract", "request_count": 1,
            "requested_item_count": 0, "all_scope_request_count": 1,
        }
        assert receipt["scopes"] == [{"requested_count": None, "final_count": len(images), "broad": True}]
        assert "private" not in repr(receipt)
    finally:
        coordinator.stop()
        jobs.shutdown(wait=True)


@pytest.mark.parametrize("kind", [[], {"unexpected":"synthetic"}])
def test_malformed_dependency_kind_keeps_conservative_refresh(tmp_path, kind):
    images, manager, _knowledge = _fixture(tmp_path)
    events, jobs, observed, coordinator = _coordinator(manager)
    try:
        coordinator._knowledge_changed(complete=True,dependency_kind=kind,tag_ids=["synthetic"])
        _wait_for(observed,lambda item:item["state"]=="complete")
        receipt=coordinator.diagnostic_snapshot()[-1]
        assert receipt["requests"][0]["expansion_reason"]=="unsupported_dependency_kind"
        assert receipt["scopes"][0]["final_count"]==len(images)
    finally:
        coordinator.stop(); jobs.shutdown(wait=True)


def test_exact_events_coalesce_into_the_active_job_trace(tmp_path, monkeypatch):
    (image,), manager, _knowledge = _fixture(tmp_path)
    _events, jobs, observed, coordinator = _coordinator(manager)
    entered, release = Event(), Event()
    original = manager.index.trusted_managed_images

    def held_trusted(*args, **kwargs):
        entered.set()
        assert release.wait(2)
        return original(*args, **kwargs)

    monkeypatch.setattr(manager.index, "trusted_managed_images", held_trusted)
    try:
        job = coordinator.request([image])
        assert job is not None and entered.wait(2)
        for _ in range(99):
            assert coordinator.request([image]) is job
        release.set()
        _wait_for(observed, lambda item: item["state"] == "complete")

        receipt = _receipt_for(coordinator, job.id)
        assert receipt["total_request_count"] == 100
        assert receipt["requests"] == [{
            "action_code": "refresh_request", "change_class": "unknown",
            "expansion_reason": "none", "request_count": 100,
            "requested_item_count": 100, "all_scope_request_count": 0,
        }]
    finally:
        release.set()
        coordinator.stop()
        jobs.shutdown(wait=True)


def test_warm_reuse_reports_following_review_dependency_and_workflow_work(tmp_path):
    images, manager, _knowledge = _fixture(tmp_path, count=2)
    reviews = ReviewTaskDatabase(tmp_path / "reviews.json")
    _events, jobs, observed, coordinator = _coordinator(
        manager, reviews=reviews,
        review_service_factory=_review_factory(tmp_path / "review-cache.json"),
    )
    try:
        _run(coordinator, observed, images, cause="synthetic first refresh")
        start = len(observed)
        job = coordinator.request(images, cause="synthetic warm refresh")
        assert job is not None
        result = _wait_for(observed, lambda item: item["state"] == "complete", start=start)

        receipt = _receipt_for(coordinator, job.id)
        assert result["reused"] == len(images)
        assert receipt["counters"]["derivation_reused"] == len(images)
        for phase, counter in (("review", "review_images"), ("dependency", "dependency_images"), ("workflow", "workflow_images")):
            assert receipt["phases"][phase]["calls"] == 1
            assert receipt["counters"][counter] == len(images)
    finally:
        coordinator.stop()
        jobs.shutdown(wait=True)


def test_cancelled_and_failed_jobs_keep_their_own_trace_receipts(tmp_path, monkeypatch):
    (image,), manager, _knowledge = _fixture(tmp_path)
    _events, jobs, observed, coordinator = _coordinator(manager)
    entered, release = Event(), Event()
    original = manager.index.trusted_managed_images

    def held_trusted(*args, **kwargs):
        entered.set()
        assert release.wait(2)
        return original(*args, **kwargs)

    monkeypatch.setattr(manager.index, "trusted_managed_images", held_trusted)
    try:
        cancelled_job = coordinator.request([image])
        assert cancelled_job is not None and entered.wait(2)
        jobs.cancel(cancelled_job.id)
        release.set()
        _wait_for(observed, lambda item: item["state"] == "cancelled")
        assert _receipt_for(coordinator, cancelled_job.id)["state"] == "cancelled"

        monkeypatch.setattr(coordinator, "_readable_images", lambda: (_ for _ in ()).throw(OSError("synthetic")))
        start = len(observed)
        failed_job = coordinator.request(None)
        assert failed_job is not None
        _wait_for(observed, lambda item: item["state"] == "failed", start=start)
        assert _receipt_for(coordinator, failed_job.id)["state"] == "failed"
    finally:
        release.set()
        coordinator.stop()
        jobs.shutdown(wait=True)


def test_deferred_visible_work_keeps_the_preempted_job_trace(tmp_path, monkeypatch):
    (image,), manager, _knowledge = _fixture(tmp_path)
    _events, jobs, observed, coordinator = _coordinator(manager)
    entered, release = Event(), Event()
    original = manager.index.trusted_managed_images

    def held_trusted(*args, **kwargs):
        entered.set()
        assert release.wait(2)
        return original(*args, **kwargs)

    monkeypatch.setattr(manager.index, "trusted_managed_images", held_trusted)
    try:
        job = coordinator.request([image])
        assert job is not None and entered.wait(2)
        assert not coordinator.defer_for_visible_work(job.id, label="Synthetic visible work", timeout=0.01)
        release.set()
        _wait_for(observed, lambda item: item["state"] == "deferred")
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            try:
                receipt = _receipt_for(coordinator, job.id)
            except StopIteration:
                time.sleep(0.01)
                continue
            if receipt.get("state") == "cancelled":
                break
            time.sleep(0.01)
        else:
            raise AssertionError("The preempted job did not retain its cancelled trace.")
        assert receipt["job_id"] == job.id
        assert receipt["state"] == "cancelled"
    finally:
        release.set()
        coordinator.stop()
        jobs.shutdown(wait=True)


def test_diagnostic_history_keeps_the_latest_thirty_two_completed_jobs(tmp_path):
    (image,), manager, _knowledge = _fixture(tmp_path)
    _events, jobs, observed, coordinator = _coordinator(manager)
    try:
        job_ids = []
        for _ in range(33):
            start = len(observed)
            job = coordinator.request([image])
            assert job is not None
            job_ids.append(job.id)
            _wait_for(observed, lambda item: item["state"] == "complete", start=start)
        receipts = coordinator.diagnostic_snapshot()
        assert len(receipts) == 32
        assert {item["job_id"] for item in receipts} == set(job_ids[-32:])
    finally:
        coordinator.stop()
        jobs.shutdown(wait=True)


def test_managed_rule_reuse_uses_bounded_connections_and_fails_closed(tmp_path, monkeypatch):
    images, manager, _knowledge = _fixture(tmp_path, count=3)
    _events, jobs, observed, coordinator = _coordinator(manager)
    try:
        _run(coordinator, observed, images, cause="populate managed results")
        expected = manager.index.managed_rule_result(
            images[0], rules_fingerprint=coordinator.initializer_factory(
                manager.knowledge, False,
            ).current_rules_fingerprint(),
        )
        assert expected is not None
        original_connect = manager.index.connect
        calls = 0

        def counted_connect():
            nonlocal calls
            calls += 1
            return original_connect()

        monkeypatch.setattr(manager.index, "connect", counted_connect)
        start = len(observed)
        job = coordinator.request(images, cause="reuse managed results")
        assert job is not None
        result = _wait_for(observed, lambda item: item["state"] == "complete", start=start)
        assert result["reused"] == len(images)
        assert calls <= 4
        assert manager.index.managed_rule_result(
            images[0], rules_fingerprint=expected["rules_fingerprint"],
        ) == expected

        images[0].with_suffix(".tags.json").write_text('{"stale":true}', encoding="utf-8")
        assert manager.index.managed_rule_result(
            images[0], rules_fingerprint=expected["rules_fingerprint"],
        ) is None
        damaged = '{"version":999}'
        with original_connect() as connection, connection:
            connection.execute(
                "UPDATE managed_rule_results SET result_json=?,result_fingerprint=? WHERE path=?",
                (damaged, hashlib.sha256(damaged.encode()).hexdigest(), str(images[1])),
            )
        assert manager.index.managed_rule_result(
            images[1], rules_fingerprint=expected["rules_fingerprint"],
        ) is None
    finally:
        coordinator.stop()
        jobs.shutdown(wait=True)
