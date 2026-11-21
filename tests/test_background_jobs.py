from __future__ import annotations

from threading import Event
import time

from core.background_jobs import BackgroundJobManager


def _wait_for(predicate,timeout: float=1.0) -> bool:
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():
            return True
        time.sleep(.01)
    return bool(predicate())


def test_gpu_submission_reclaims_retained_ai_runtime_before_worker():
    manager=BackgroundJobManager(limits={"gpu":1})
    events=[]; finished=Event()
    manager.set_ai_runtime_reclaimer(lambda:events.append("reclaimed"))

    job=manager.submit(
        "Native GPU work",lambda _job:(events.append("worker"),finished.set()),
        resource="gpu",reclaim_ai_runtime=True,
    )

    assert finished.wait(1)
    assert _wait_for(lambda:job.state=="complete")
    assert events==["reclaimed","worker"]


def test_explicit_native_gpu_preparation_is_a_safe_noop_without_runtime_owner():
    manager=BackgroundJobManager()
    assert manager.prepare_ai_exclusive_work() is False
