from __future__ import annotations

import json
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock,patch

from core.ai_runtime_recovery import (
    AIWorkLease,AIWorkRecovery,ProcessIdentity,current_process_identity,
    inspect_process,recover_ai_work,
)
from core.app_state import AppState
from core.background_jobs import BackgroundJobManager


def _identity(pid: int=41,started: int=8128) -> ProcessIdentity:
    return ProcessIdentity(pid,str(Path("C:/runtime/python.exe").resolve()),started)


def test_current_process_identity_is_exact_and_stable():
    current=current_process_identity()
    assert current is not None
    assert current.pid>0 and current.started>0 and Path(current.executable).is_file()
    assert inspect_process(current.pid)==current


def test_ai_work_lease_is_nested_marks_stopping_and_clears_on_finish(tmp_path):
    marker=tmp_path/"active-ai.json"
    lease=AIWorkLease(marker,tmp_path,identity_provider=lambda:_identity())

    assert lease.begin("Suggesting descriptions")
    assert lease.begin("Nested AI work")
    lease.request_stop()
    payload=json.loads(marker.read_text(encoding="utf-8"))

    assert payload["label"]=="Suggesting descriptions"
    assert payload["state"]=="stopping"
    assert payload["pid"]==41 and payload["process_started"]==8128

    lease.finish()
    assert marker.is_file()
    lease.finish()
    assert not marker.exists()


def test_recovery_clears_dead_or_reused_process_without_terminating_it(tmp_path):
    marker=tmp_path/"active-ai.json"
    lease=AIWorkLease(marker,tmp_path,identity_provider=lambda:_identity())
    assert lease.begin("AI analysis")
    terminator=Mock(return_value=True)

    result=recover_ai_work(
        marker,tmp_path,terminate=True,
        process_inspector=lambda _pid:_identity(started=9999),
        process_terminator=terminator,
    )

    assert result.status=="stale_cleared"
    assert not marker.exists()
    terminator.assert_not_called()


def test_recovery_requires_confirmation_before_stopping_exact_prior_process(tmp_path):
    marker=tmp_path/"active-ai.json"
    lease=AIWorkLease(marker,tmp_path,identity_provider=lambda:_identity())
    assert lease.begin("Plain Language Description analysis")

    found=recover_ai_work(
        marker,tmp_path,process_inspector=lambda _pid:_identity(),
    )
    assert found.needs_confirmation and marker.is_file()

    terminator=Mock(return_value=True)
    stopped=recover_ai_work(
        marker,tmp_path,terminate=True,
        process_inspector=lambda _pid:_identity(),
        process_terminator=terminator,
    )
    assert stopped.status=="terminated" and not marker.exists()
    terminator.assert_called_once_with(_identity())


def test_app_state_tracks_only_gpu_work_in_the_durable_ai_lease():
    class FakeLease:
        def __init__(self): self.events=[]
        def begin(self,label): self.events.append(("begin",label)); return True
        def request_stop(self): self.events.append(("stop",))
        def finish(self): self.events.append(("finish",))

    state=object.__new__(AppState)
    state.jobs=BackgroundJobManager()
    state.events=SimpleNamespace(publish=Mock())
    state.ai_work_lease=FakeLease()
    state._operation_gate={}
    state._ai_lease_owners=set()
    state._operation_lock=RLock()

    assert state.begin_long_operation("ai","Run AI",resource="gpu")[0]
    assert state.request_long_operation_cancel("ai")
    state.finish_long_operation("ai")
    assert state.ai_work_lease.events==[
        ("begin","Run AI"),("stop",),("finish",),
    ]

    assert state.begin_long_operation("scan","Read files",resource="io")[0]
    state.finish_long_operation("scan")
    assert len(state.ai_work_lease.events)==3


def test_passive_startup_and_visible_rating_checks_share_resource_limits():
    state=object.__new__(AppState)
    state.jobs=BackgroundJobManager(limits={"io":2,"cpu":2})
    state.events=SimpleNamespace(publish=Mock())
    state.ai_work_lease=Mock()
    state._operation_gate={}
    state._ai_lease_owners=set()
    state._operation_lock=RLock()

    assert state.begin_long_operation(
        "library","Opening remembered library",resource="io",exclusive=False,
    )[0]
    assert state.begin_long_operation(
        "content_safety","Checking visible ratings",resource="cpu",exclusive=False,
    )[0]
    assert {job.name for job in state.jobs.active()}=={
        "Opening remembered library","Checking visible ratings",
    }

    state.finish_long_operation("content_safety")
    state.finish_long_operation("library")


def test_startup_recovery_stops_only_after_confirmation():
    import qt_main

    active=AIWorkRecovery("active","AI analysis",314,"Prior work is active.")
    terminated=AIWorkRecovery("terminated","AI analysis",314,"Prior work stopped.")
    with patch(
        "core.ai_runtime_recovery.recover_ai_work",side_effect=[active,terminated],
    ) as recover, patch("qt_main._native_confirmation",return_value=True):
        proceed,notice=qt_main._recover_previous_ai_work()

    assert proceed and notice=="Prior work stopped."
    assert recover.call_count==2
    assert recover.call_args_list[1].kwargs["terminate"] is True


def test_startup_recovery_refuses_a_second_session_when_cleanup_is_declined():
    import qt_main

    active=AIWorkRecovery("active","AI analysis",314,"Prior work is active.")
    with patch(
        "core.ai_runtime_recovery.recover_ai_work",return_value=active,
    ) as recover, patch("qt_main._native_confirmation",return_value=False):
        proceed,notice=qt_main._recover_previous_ai_work()

    assert not proceed and not notice
    recover.assert_called_once()
