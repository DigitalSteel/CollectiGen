"""SUITE-08B negative placement evidence using real, finite stock threads.

Original controller/bridge/binder, fixture runner only. No application, process,
Qt, native probe or production diagnostic root. Thread operations are sequential
with bounded joins; this does not implement a cross-owner relay.
"""
from datetime import timedelta
import ctypes
import platform
from queue import Queue
import socket
import subprocess
from threading import Event, Thread, get_ident
from types import SimpleNamespace

import pytest

from test_diagnostic_patched_lifecycle import controller_fixture
from test_diagnostic_lifecycle_binding import ticket_for, result_for, events
from suite_core.manager import lifecycle_controller
from suite_core.manager.async_lifecycle_bridge import AsyncLifecycleBridge
from suite_core.tests.fixtures.manager.lifecycle_test_fixtures import NOW, State
from suite_core.diagnostics import Diagnostics, Component, RecoveryAction
from suite_core.diagnostic_host_candidate import HostDiagnostics, Operation, OperationState
from suite_core.diagnostic_lifecycle_binding import compose_lifecycle_diagnostics, Retirement


@pytest.fixture(autouse=True)
def no_external_execution(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("Owner-placement unit checks forbid process/network/native execution")
    monkeypatch.setattr(subprocess, "Popen", denied)
    monkeypatch.setattr(socket, "socket", denied)
    monkeypatch.setattr(ctypes, "WinDLL", denied, raising=False)
    for name, value in (("system", "Windows"), ("release", "11"),
                        ("version", "synthetic"), ("machine", "AMD64")):
        monkeypatch.setattr(platform, name, lambda value=value: value)
    from suite_core import diagnostics
    monkeypatch.setattr(diagnostics.metadata, "version", lambda name: "1.0.0")


def composition(root):
    recorder = Diagnostics(root, component=Component.MANAGER, build="0.1.0-alpha.17")
    host = HostDiagnostics(recorder)
    hooks = None
    bridge = AsyncLifecycleBridge(admission_observer=lambda signal: hooks.admission_observer(signal))
    hooks = compose_lifecycle_diagnostics(host, bridge_id=bridge.bridge_id, enabled=True)
    controller, runner, binding = controller_fixture(lifecycle_controller, hooks.failure_observer)
    assert controller.dispatch(binding, NOW)
    bridge.generation = controller.generation
    assert not bridge.enabled and bridge._thread is None
    return SimpleNamespace(recorder=recorder, host=host, hooks=hooks, bridge=bridge,
                           controller=controller, runner=runner, owner=get_ident())


def test_admission_owner_bundle_cannot_capture_worker_failure_or_certify_recovery(tmp_path):
    f = composition(tmp_path / "admission-owned")
    receipt = f.host.begin(Operation.LIFECYCLE_OBSERVE, admitted=True)
    ticket = ticket_for(f.bridge, f.controller, 1)
    assert f.hooks.bind(ticket, receipt)
    observed = Queue(maxsize=1)
    f.runner.raise_poll = True
    def worker_call():
        try:
            with f.hooks.during(ticket) as armed:
                f.controller.poll(NOW + timedelta(seconds=1))
            observed.put((get_ident(), armed, None))
        except BaseException as error:
            observed.put((get_ident(), None, error))
    thread = Thread(target=worker_call, name="synthetic-owner-placement")
    try:
        thread.start()
        identity, armed, error = observed.get(timeout=5)
        thread.join(timeout=5)
        assert not thread.is_alive() and error is None
        assert identity != f.owner and armed is False
        assert f.controller.state is State.UNKNOWN and f.controller.occupied
        assert f.hooks.status().uncaptured_failures == 1
        assert not f.hooks.status().recording_complete
        assert f.host.receipts[-1].state is OperationState.PENDING
        assert events(f.recorder) == []

        # Original lifecycle may later settle, but its lost original failure must
        # never be converted into diagnostic recovery success.
        f.runner.raise_poll = False
        f.runner.complete()
        at = NOW + timedelta(seconds=2)
        f.controller.poll(at)
        assert f.bridge.accept_result(result_for(ticket, f.controller, at, 1), at)
        assert f.bridge.state is State.EXITED and not f.bridge.occupied
        assert f.host.receipts[-1].state is OperationState.PENDING
        assert f.hooks.status().recording_failures == 1
        assert events(f.recorder) == []
    finally:
        thread.join(timeout=5)
        f.hooks.close()
        f.recorder.close()


def test_worker_owned_bundle_captures_error_but_cannot_admit_foreign_thread_completion(tmp_path):
    ready, finished = Queue(maxsize=1), Queue(maxsize=1)
    admit_done = Event()
    def worker_owner():
        f = None
        try:
            f = composition(tmp_path / "worker-owned")
            receipt = f.host.begin(Operation.LIFECYCLE_OBSERVE, admitted=True)
            first = ticket_for(f.bridge, f.controller, 1)
            assert f.hooks.bind(first, receipt)
            f.runner.raise_poll = True
            with f.hooks.during(first) as armed:
                assert armed
                f.controller.poll(NOW + timedelta(seconds=1))
            assert f.host.receipts[-1].state is OperationState.FAILED
            correlation = f.host.receipts[-1].diagnostic_correlation
            assert correlation and f.hooks.retire(first, Retirement.FAILED)
            retry = f.host.recovery_pending(receipt.operation_id, action=RecoveryAction.RETRY)
            assert retry.attempt_admitted
            second = ticket_for(f.bridge, f.controller, 2)
            assert f.hooks.bind(second, retry)
            f.runner.raise_poll = False
            f.runner.complete()
            at = NOW + timedelta(seconds=2)
            with f.hooks.during(second) as armed:
                assert armed
                f.controller.poll(at)
            ready.put((f, second, at, correlation, None))
            assert admit_done.wait(timeout=5), "Admission owner did not return"
        except BaseException as error:
            if f is None or ready.empty():
                # Bounded handoff of actual test error, never a production signal.
                try: ready.put_nowait((None, None, None, None, error))
                except Exception: pass
            finished.put(error)
        finally:
            if f is not None:
                f.hooks.close()
                f.recorder.close()
            if finished.empty(): finished.put(None)
    thread = Thread(target=worker_owner, name="synthetic-diagnostic-owner")
    thread.start()
    try:
        f, ticket, at, correlation, error = ready.get(timeout=5)
        assert error is None
        assert f.owner != get_ident()
        assert f.bridge.accept_result(result_for(ticket, f.controller, at, 1), at)
        assert f.bridge.state is State.EXITED and not f.bridge.occupied
        assert f.host.receipts[-1].state is OperationState.PENDING
        assert f.host.receipts[-1].diagnostic_correlation == correlation
        assert f.hooks.status().unmatched_signals == 1
        assert f.hooks.status().tracked == 1
        assert events(f.recorder)[0]["failure"][0]["type"] == "RuntimeError"
        assert [r["outcome"] for r in events(f.recorder)[0]["recoveries"]] == ["pending"]
    finally:
        admit_done.set()
        thread.join(timeout=5)
    assert not thread.is_alive()
    assert finished.get(timeout=1) is None
    assert f.hooks.status().closed and f.hooks.status().retired_unresolved == 1
    assert f.host.receipts[-1].state is OperationState.PENDING
