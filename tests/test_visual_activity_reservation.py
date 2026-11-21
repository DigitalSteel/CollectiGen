"""The shell visual check reserves current work and still detects strip failures."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from qt_visual_test import assert_visual_activity_strip, reserve_visual_activity


class Jobs:
    def __init__(self):
        self.busy = False

    def active(self):
        return [SimpleNamespace(name="Late fixture check", state="running", resource="io")] if self.busy else []


class State:
    def __init__(self, jobs, *, deny_first=False, always_deny=False):
        self.jobs = jobs
        self.calls = 0
        self.deny_first = deny_first
        self.always_deny = always_deny

    def begin_long_operation(self, owner, label):
        assert (owner, label) == ("visual", "Testing global activity")
        assert not self.jobs.active()
        self.calls += 1
        if self.always_deny or self.deny_first and self.calls == 1:
            return False, "Concurrent work took the slot"
        return True, ""


class Window:
    def __init__(self, state):
        self.state = state
        self.syncs = 0
        self._displayed_long_operation_owner = ""
        self._long_operation_events = {}

    def _sync_job_activity(self):
        self.syncs += 1


def test_late_fixture_work_must_finish_before_exclusive_reservation():
    jobs = Jobs()
    assert not jobs.active()  # The prior fixture drain observed idle.
    state = State(jobs)
    window = Window(state)
    calls = 0

    def process_events():
        nonlocal calls
        calls += 1
        if calls == 1:
            jobs.busy = True
        elif calls == 3:
            jobs.busy = False

    reserve_visual_activity(SimpleNamespace(processEvents=process_events), window, timeout=1)
    assert calls == 3
    assert state.calls == 1 and window.syncs == 1


def test_contention_after_idle_read_gets_one_fresh_admission_attempt():
    jobs = Jobs()
    state = State(jobs, deny_first=True)
    window = Window(state)
    reserve_visual_activity(SimpleNamespace(processEvents=lambda: None), window, timeout=1)
    assert state.calls == 2 and window.syncs == 2


def test_persistent_reservation_failure_retains_exact_diagnostics():
    jobs = Jobs()
    state = State(jobs, always_deny=True)
    window = Window(state)
    with pytest.raises(RuntimeError, match="could not reserve the activity strip") as error:
        reserve_visual_activity(SimpleNamespace(processEvents=lambda: None), window, timeout=0)
    assert "Concurrent work took the slot" in str(error.value)
    assert "active_jobs=[]" in str(error.value)
    assert state.calls == 1


def test_successful_reservation_does_not_mask_missing_strip():
    jobs = Jobs()
    window = Window(State(jobs))
    window.activity_label = SimpleNamespace(isVisible=lambda: False)
    window.progress = SimpleNamespace(
        maximum=lambda: 10, value=lambda: 3, format=lambda: "30%",
    )
    with pytest.raises(RuntimeError, match="Long-running work is not visible") as error:
        assert_visual_activity_strip(window)
    assert "label_visible=False" in str(error.value)
