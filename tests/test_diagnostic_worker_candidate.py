"""Actual original worker, injected fixture runner only; never app/native work."""
from dataclasses import replace
import builtins
import ctypes
import json
import platform
import socket
import subprocess
from threading import Event, Thread, get_ident
import time

import pytest

from suite_core.manager.async_lifecycle_bridge import AsyncLifecycleBridge
from suite_core.manager.lifecycle_controller import LifecycleController
from suite_core.tests.fixtures.manager.async_test_fixtures import AsyncFixture, NOW, State
from suite_core.diagnostic_worker_candidate import WorkerDiagnosticCapture
from suite_core.diagnostic_host_candidate import HostDiagnostics, Operation, OperationState
from suite_core.diagnostic_lifecycle_binding import Retirement
from suite_core.diagnostics import Diagnostics, Component, RecoveryAction


@pytest.fixture(autouse=True)
def no_external_actions(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('Fixture-worker experiment forbids external execution')
    monkeypatch.setattr(subprocess, 'Popen', denied)
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(ctypes, 'WinDLL', denied, raising=False)
    for name, value in (('system', 'Windows'), ('release', '11'),
                        ('version', 'synthetic'), ('machine', 'AMD64')):
        monkeypatch.setattr(platform, name, lambda value=value: value)
    from suite_core import diagnostics
    monkeypatch.setattr(diagnostics.metadata, 'version', lambda name: '1.0.0')


def until(bridge, fixture, condition, *, drain=True):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if drain:
            bridge.drain(fixture.clock.now())
        if condition():
            return
        time.sleep(.002)
    raise AssertionError('Original fixture worker did not settle within bound')


def settle(bridge, fixture):
    until(bridge, fixture, lambda: not bridge.worker_pending)


def retire(bridge, fixture, state=None):
    fixture.unblock()
    bridge.request_shutdown()
    until(bridge, fixture, lambda: bridge.quiescent)
    assert bridge._thread is None or not bridge._thread.is_alive()
    if state and state.get('recorder'):
        state['recorder'].close()  # Borrowed generated fixture resource, not app data.


def setup(tmp_path, *, mode='normal', observer=None):
    fixture, state = AsyncFixture(), {'retry': Event(), 'capture_threads': []}
    def controller_factory(*, failure_observer=None):
        original = fixture.factory()
        return LifecycleController(deployment_binding=original._deployment,
            fixture_mode=True, runner=original.runner, offer_provider=original.provider,
            gate=original.gate, failure_observer=failure_observer)
    def capture_factory(bridge_id):
        state['capture_threads'].append(get_ident())
        if mode == 'factory_error':
            raise RuntimeError('synthetic capture construction failure')
        recorder = Diagnostics(tmp_path/'generated-diagnostics', component=Component.MANAGER,
                               build='0.1.0-alpha.17')
        host = HostDiagnostics(recorder)
        state.update(recorder=recorder, host=host, receipts=[])
        def receipt_for(ticket):
            state['receipts'].append((ticket.operation, get_ident()))
            if ticket.operation != 'poll':
                return None  # Explicitly unselected dispatch, not an inferred capture.
            if mode == 'receipt_error':
                raise RuntimeError('synthetic receipt admission failure')
            if mode == 'invalid_receipt':
                return object()
            if 'first' not in state:
                state['first'] = host.begin(Operation.LIFECYCLE_OBSERVE, admitted=True)
                state['first_ticket'] = ticket
                return state['first']
            if state['retry'].is_set():
                assert state['capture'].hooks.retire(state['first_ticket'], Retirement.FAILED)
                return host.recovery_pending(state['first'].operation_id, action=RecoveryAction.RETRY)
            return None
        capture = WorkerDiagnosticCapture(host, bridge_id=bridge_id, receipt_for=receipt_for)
        state['capture'] = capture
        return capture
    bridge = AsyncLifecycleBridge(fixture_mode=True, controller_factory=controller_factory,
        clock=fixture.clock, fixture_diagnostic_factory=capture_factory, admission_observer=observer)
    bridge.replace_catalog((fixture.entry,))
    settle(bridge, fixture)
    return bridge, fixture, state


def start(bridge, fixture):
    assert bridge.dispatch(bridge.binding_for(fixture.entry), NOW)
    settle(bridge, fixture)
    assert fixture.starts == 1


def diagnostic_events(state):
    return json.loads(dict(state['recorder'].preview().files)['diagnostics.json'])['events']


def request_poll(bridge):
    before = bridge._next_id
    assert bridge.poll(NOW) is None  # Original API queues work without returning its ID.
    request = bridge._next_id
    assert request == before + 1 and bridge._pending[request][0].operation == 'poll'
    return request


def test_default_does_not_import_capture_or_change_zero_argument_factory(monkeypatch):
    fixture = AsyncFixture()
    original_import = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert 'diagnostic_worker_candidate' not in name
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    bridge = fixture.bridge()
    try:
        bridge.replace_catalog((fixture.entry,))
        settle(bridge, fixture)
        start(bridge, fixture)
        assert bridge.fixture_diagnostic_status is None and not bridge.fixture_diagnostic_failed
    finally:
        retire(bridge, fixture)


@pytest.mark.parametrize('extra', [
    {}, {'fixture_mode': False}, {'fixture_mode': True},
    {'fixture_mode': True, 'controller_factory': lambda: None, 'ollama_scope': object()},
    {'fixture_mode': True, 'controller_factory': lambda: None, 'ollama_factory': lambda: None},
    {'fixture_mode': True, 'controller_factory': lambda: None, 'metadata_binding': object()},
    {'fixture_mode': True, 'controller_factory': lambda: None, 'disposable_module_binding': object()},
])
def test_unsupported_mode_refuses_before_factory_or_worker(monkeypatch, extra):
    calls = []
    monkeypatch.setattr(Thread, 'start', lambda *args: calls.append('worker'))
    with pytest.raises(ValueError, match='exclusive_fixture_diagnostics_required'):
        AsyncLifecycleBridge(fixture_diagnostic_factory=lambda key: calls.append('capture'), **extra)
    assert calls == []


@pytest.mark.parametrize('factory', [lambda: None, lambda *, failure_observer: None])
def test_fixture_factory_requires_optional_observer_and_independent_fallback(monkeypatch, factory):
    calls = []
    monkeypatch.setattr(Thread, 'start', lambda *args: calls.append('worker'))
    with pytest.raises(ValueError, match='optional_fixture_failure_observer_required'):
        AsyncLifecycleBridge(fixture_mode=True, controller_factory=factory,
                             fixture_diagnostic_factory=lambda key: calls.append('capture'))
    assert calls == []


@pytest.mark.parametrize('observer_raises', [False, True])
def test_original_worker_captures_authentic_failure_and_explicit_retry(tmp_path, observer_raises):
    observed = []
    def observer(signal):
        observed.append(signal)
        if observer_raises:
            raise RuntimeError('synthetic external observer error')
    bridge, fixture, state = setup(tmp_path, observer=observer)
    try:
        start(bridge, fixture)
        fixture.raise_poll = True
        request_poll(bridge)
        settle(bridge, fixture)
        assert state['host'].receipts[-1].state is OperationState.FAILED
        correlation = state['host'].receipts[-1].diagnostic_correlation
        assert diagnostic_events(state)[0]['failure'][0]['type'] == 'RuntimeError'
        assert bridge.occupied and bridge.state is State.UNKNOWN
        state['retry'].set()  # Explicit fixture-owner recovery decision.
        fixture.raise_poll = False
        fixture.next_state = State.EXITED
        request_poll(bridge)
        until(bridge, fixture, lambda: bridge._results.qsize() > 0, drain=False)
        result = bridge._results.get_nowait()
        foreign = replace(result, ticket=replace(result.ticket, generation=result.ticket.generation+1))
        assert not bridge.accept_result(foreign, NOW)
        assert bridge.accept_result(result, NOW)
        assert not bridge.accept_result(result, NOW)  # Original replay guard, no second relay record.
        until(bridge, fixture, lambda: state['host'].receipts[-1].state is OperationState.SUCCEEDED)
        assert state['host'].receipts[-1].diagnostic_correlation == correlation
        assert [r['outcome'] for r in diagnostic_events(state)[0]['recoveries']] == ['pending', 'succeeded']
        status = bridge.fixture_diagnostic_status
        assert status.owner_thread == bridge._thread.ident != get_ident()
        assert set(state['capture_threads']) == {status.owner_thread}
        assert {ident for operation, ident in state['receipts']} == {status.owner_thread}
        assert {ident for operation, ident in fixture.calls} == {status.owner_thread}
        assert not status.incomplete and fixture.starts == 1
        assert bridge.state is State.EXITED and not bridge.occupied
        assert len(observed) == 2  # Initial dispatch and exactly one admitted retry.
    finally:
        retire(bridge, fixture, state)
    assert bridge.fixture_diagnostic_status.relay.closed and not bridge.fixture_diagnostic_failed


@pytest.mark.parametrize('mode', ['factory_error', 'receipt_error', 'invalid_receipt'])
def test_diagnostic_failures_preserve_original_execution_and_final_ack(tmp_path, mode):
    bridge, fixture, state = setup(tmp_path, mode=mode)
    try:
        start(bridge, fixture)
        fixture.next_state = State.EXITED
        request_poll(bridge)
        settle(bridge, fixture)
        assert bridge.state is State.EXITED and not bridge.occupied and fixture.starts == 1
        until(bridge, fixture, lambda: bridge.fixture_diagnostic_failed)
        if mode != 'factory_error':
            assert not any(row.get('recoveries') for row in diagnostic_events(state))
    finally:
        retire(bridge, fixture, state)
    assert bridge.quiescent and bridge._final_ack


def test_pending_result_then_close_is_unresolved_not_physical_recovery(tmp_path):
    bridge, fixture, state = setup(tmp_path)
    try:
        start(bridge, fixture)
        fixture.next_state = State.EXITED
        request_poll(bridge)
        until(bridge, fixture, lambda: bridge._results.qsize() > 0, drain=False)
        bridge.request_shutdown()  # Original cancellation/Close authority remains intact.
        bridge._thread.join(timeout=3)
        assert not bridge._thread.is_alive()
        # The owner retired before UI/result admission, without waiting for it.
        status = bridge.fixture_diagnostic_status
        assert status.relay.closed and status.incomplete and status.binding.retired_unresolved == 1
        bridge.drain(NOW)
        assert state['host'].receipts[-1].state is OperationState.PENDING
        assert not diagnostic_events(state)
        assert bridge.quiescent
    finally:
        retire(bridge, fixture, state)


def test_cancelled_observation_never_becomes_diagnostic_success(tmp_path):
    bridge, fixture, state = setup(tmp_path)
    try:
        start(bridge, fixture)
        fixture.block('poll')
        request = request_poll(bridge)
        assert request and fixture.entered.wait(timeout=2)
        assert bridge.cancel(request)
        fixture.next_state = State.EXITED
        fixture.unblock()
        settle(bridge, fixture)
        assert state['host'].receipts[-1].state is OperationState.PENDING
        assert not diagnostic_events(state)
    finally:
        retire(bridge, fixture, state)
    assert bridge.fixture_diagnostic_status.incomplete
