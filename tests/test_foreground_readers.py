"""Safe opt-in reader yielding preserves work and never preempts writes/AI."""
from threading import Event
from unittest.mock import Mock

import pytest

from core.background_jobs import BackgroundJobManager


def _reader(manager,name="Classification"):
    ready=Event();finish=Event();done=Event();flush=Mock()
    def work(job):
        manager.allow_foreground_yield(job.id,before_yield=flush)
        job.update(64,100,"64 completed")
        ready.set()
        while not finish.is_set():
            if not job.checkpoint():break
            finish.wait(.001)
        return "completed once"
    job=manager.submit(name,work,resource="io",key=name)
    manager.observe(job.id,lambda _job:done.set())
    assert ready.wait(2)
    return job,finish,done,flush


def test_foreground_yields_both_readers_then_resumes_same_jobs_and_progress():
    manager=BackgroundJobManager(limits={"io":2})
    first=_reader(manager,"Dataset");second=_reader(manager,"Ingest")
    try:
        foreground,started=manager.try_acquire_after_readers("Prepare one image",key="prepare")
        assert started
        for job,_finish,_done,flush in (first,second):
            assert job.state=="paused" and not job.cancel_requested
            assert job.current==64
            flush.assert_called_once_with()
        assert manager.scheduler_snapshot()["active"]["io"]==1
        manager.release(foreground.id)
        for job,finish,done,_flush in (first,second):
            assert job.state=="running"
            finish.set();assert done.wait(2)
            assert job.state=="complete"
        assert manager.scheduler_snapshot()["active"]["io"]==0
    finally:manager.shutdown(wait=True)


def test_reader_handoff_timeout_restores_admission_without_cancelling_work():
    manager=BackgroundJobManager();ready=Event();finish=Event()
    def work(job):
        manager.allow_foreground_yield(job.id);ready.set();finish.wait(2)
    reader=manager.submit("Slow current image",work,resource="io")
    assert ready.wait(2)
    try:
        blocker,started=manager.try_acquire_after_readers("Prepare",timeout=.01)
        assert not started and blocker.id==reader.id
        assert reader.state=="running" and not reader.cancel_requested
        assert not manager._reader_handoff and not manager._reader_yield_requests
    finally:finish.set();manager.shutdown(wait=True)


@pytest.mark.parametrize("resource",("io","gpu"))
def test_unregistered_write_or_trainer_prevents_handoff_and_reader_is_untouched(resource):
    manager=BackgroundJobManager(limits={"io":2})
    reader=_reader(manager)
    write,started=manager.try_acquire("Writing image or running trainer",resource=resource)
    assert started
    try:
        _blocker,admitted=manager.try_acquire_after_readers("Prepare",timeout=.01)
        assert not admitted
        assert write.state=="running" and not write.cancel_requested
        assert reader[0].state=="running"
        reader[3].assert_not_called()
    finally:
        manager.release(write.id);reader[1].set();manager.shutdown(wait=True)


def test_cancelling_a_yielded_reader_does_not_release_foreground_capacity():
    manager=BackgroundJobManager();reader=_reader(manager)
    foreground,started=manager.try_acquire_after_readers("Prepare",key="prepare")
    assert started
    try:
        manager.cancel(reader[0].id)
        assert reader[2].wait(2)
        assert reader[0].state=="cancelled"
        assert foreground.state=="running"
        assert manager.scheduler_snapshot()["active"]["io"]==1
        manager.release(foreground.id)
        assert manager.scheduler_snapshot()["active"]["io"]==0
    finally:manager.shutdown(wait=True)


def test_shutdown_drains_yielded_reader_without_resuming_it():
    manager=BackgroundJobManager();reader=_reader(manager)
    _foreground,started=manager.try_acquire_after_readers("Prepare",key="prepare")
    assert started
    assert manager.shutdown(wait=True)
    assert reader[2].wait(2)
    assert reader[0].state=="cancelled"


def test_external_qt_reader_yields_through_app_state_and_resumes_same_owner():
    from core.app_state import AppState
    from core.events import EventBus
    from threading import RLock,Thread
    state=AppState.__new__(AppState)
    state.jobs=BackgroundJobManager()
    state.events=EventBus();state._operation_lock=RLock()
    state._operation_gate={};state._ai_lease_owners=set()
    state.derived_refresh=None
    assert state.begin_long_operation("dataset","Classify",exclusive=False)[0]
    reader=state.jobs.get(state._operation_gate["dataset"])
    flush=Mock();ready=Event();finish=Event()
    def work():
        state.jobs.allow_foreground_yield(reader.id,before_yield=flush)
        ready.set()
        while not finish.is_set() and reader.checkpoint():finish.wait(.001)
    thread=Thread(target=work);thread.start();assert ready.wait(2)
    try:
        assert state.begin_long_operation("ingest","Prepare selected image")[0]
        foreground=state.jobs.get(state._operation_gate["ingest"])
        assert reader.state=="paused" and foreground.state=="running"
        flush.assert_called_once_with()
        state.finish_long_operation("ingest")
        assert reader.state=="running" and state._operation_gate["dataset"]==reader.id
    finally:
        finish.set();thread.join(2);state.finish_long_operation("dataset")
        state.jobs.shutdown(wait=True)


def test_foreground_reader_handoff_deduplicates_existing_key():
    manager=BackgroundJobManager();reader=_reader(manager)
    try:
        existing,started=manager.try_acquire_after_readers("Duplicate classification",key=reader[0].key)
        assert not started and existing.id==reader[0].id
        assert not manager._reader_yield_requests
        reader[3].assert_not_called()
    finally:reader[1].set();manager.shutdown(wait=True)


def test_user_pause_survives_automatic_foreground_yield():
    manager=BackgroundJobManager();reader=_reader(manager)
    try:
        manager.pause(reader[0].id)
        foreground,started=manager.try_acquire_after_readers("Prepare")
        assert started
        manager.release(foreground.id)
        assert reader[0].state=="paused" and reader[0]._pause.is_set()
        assert not reader[2].is_set()
        manager.resume(reader[0].id)
        assert reader[0].state=="running"
        reader[1].set();assert reader[2].wait(2)
    finally:manager.shutdown(wait=True)


def test_user_pause_and_resume_while_yielded_does_not_resume_before_foreground_finishes():
    manager=BackgroundJobManager();reader=_reader(manager)
    try:
        foreground,started=manager.try_acquire_after_readers("Prepare")
        assert started
        manager.pause(reader[0].id)
        assert reader[0]._pause.is_set()
        manager.resume(reader[0].id)
        assert reader[0].state=="paused" and not reader[0]._pause.is_set()
        assert reader[0].id in manager._yielded_readers
        manager.release(foreground.id)
        assert reader[0].state=="running"
        reader[1].set();assert reader[2].wait(2)
    finally:manager.shutdown(wait=True)


def test_gui_admission_returns_promptly_when_reader_cannot_checkpoint():
    from core.app_state import AppState
    from core.events import EventBus
    from threading import RLock
    from time import monotonic
    manager=BackgroundJobManager();ready=Event();finish=Event()
    def work(job):
        manager.allow_foreground_yield(job.id);ready.set();finish.wait(2)
    reader=manager.submit("Slow image read",work,resource="io")
    assert ready.wait(2)
    state=AppState.__new__(AppState);state.jobs=manager;state.events=EventBus()
    state._operation_lock=RLock();state._operation_gate={};state._ai_lease_owners=set();state.derived_refresh=None
    try:
        started=monotonic()
        assert not state.begin_long_operation("prepare","Prepare image")[0]
        assert monotonic()-started<.5
        assert reader.state=="running" and not reader.cancel_requested
        assert not manager._reader_handoff and not manager._reader_yield_requests
        assert not state._operation_gate
    finally:finish.set();manager.shutdown(wait=True)
