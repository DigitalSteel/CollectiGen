from __future__ import annotations

from threading import RLock,Event
from types import SimpleNamespace
from unittest.mock import Mock,patch
import time

from core.app_state import AppState
from core.background_jobs import BackgroundJobManager
from core.settings import AppSettings


def _wait_for(predicate,timeout: float=1.0) -> bool:
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():
            return True
        time.sleep(.01)
    return bool(predicate())


class _Lease:
    def __init__(self): self.events=[]
    def begin(self,label): self.events.append(("begin",label)); return True
    def finish(self): self.events.append(("finish",))


class _Runtimes:
    mode="on_demand"
    def __init__(self): self.calls=[]
    def configure(self,settings): self.calls.append(("configure",settings))
    def needs_maintenance(self): return False
    def release_all(self,reason,*,wait): self.calls.append(("release",reason,wait)); return True
    def reap_expired(self): self.calls.append(("reap",)); return 0
    def invalidate(self,*,reason): self.calls.append(("invalidate",reason))
    def preload(self,specs,*,progress,should_cancel):
        self.calls.append(("preload",specs,should_cancel())); return ("ready",)


def _state():
    state=object.__new__(AppState)
    state.settings=AppSettings()
    state.jobs=BackgroundJobManager(limits={"gpu":1})
    state.ai_runtimes=_Runtimes()
    state.ai_work_lease=_Lease()
    state._operation_lock=RLock()
    state._ai_lease_owners=set()
    return state


def test_state_configuration_and_component_callbacks_keep_hardware_work_off_callers():
    state=_state()

    state.configure_ai_runtimes()
    state._before_component_mutation(SimpleNamespace())
    state._after_component_mutation(SimpleNamespace())

    assert state.ai_runtimes.calls==[
        ("configure",state.settings),
        ("release","another GPU workflow needs resources",True),
        ("invalidate","local AI components changed"),
    ]


def test_idle_maintenance_uses_gpu_worker_and_does_not_preload_on_demand():
    state=_state()
    assert state.maintain_ai_runtimes(allow_preload=True) is None
    state.ai_runtimes.needs_maintenance=lambda:True
    job=state.maintain_ai_runtimes(allow_preload=True)

    assert job is not None
    assert _wait_for(lambda:job.state=="complete")
    assert state.ai_runtimes.calls==[("reap",)]
    assert state.ai_work_lease.events==[
        ("begin","Local AI runtime maintenance"),("finish",),
    ]


def test_preload_mode_uses_only_dependency_ready_specs_from_worker():
    state=_state(); state.ai_runtimes.mode="preload"
    state.settings.ai_runtime_mode="preload"; state._ai_preload_pending=True
    dependencies=Mock(); dependencies.return_value.capability_ready.return_value=True
    specs=Mock(return_value=("wd-spec",))

    with patch("core.app_state.DependencyService",dependencies),patch(
        "core.app_state.configured_runtime_specs",specs,
    ):
        job=state.maintain_ai_runtimes(allow_preload=True)
        assert job is not None and _wait_for(lambda:job.state=="complete")

    readiness=specs.call_args.kwargs["readiness"]
    assert readiness("wd","model",object())
    assert state.ai_runtimes.calls==[
        ("reap",),("preload",("wd-spec",),False),
    ]
    assert state.maintain_ai_runtimes(allow_preload=True) is None


def test_manual_release_is_queued_and_deduplicated_without_blocking_caller():
    state=_state()
    state._ai_preload_pending=True
    entered=Event(); finish=Event()
    original=state.ai_runtimes.release_all
    def release(reason,*,wait):
        entered.set(); assert finish.wait(2)
        return original(reason,wait=wait)
    state.ai_runtimes.release_all=release
    first=state.free_ai_memory()
    assert entered.wait(1)
    second=state.free_ai_memory()
    finish.set()
    assert first[0] and second[0]
    assert _wait_for(lambda:state.ai_runtimes.calls==[("release","manual release",True)])
    assert not state._ai_preload_pending
