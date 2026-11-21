"""Disconnected owner-return experiment; no Qt, process, socket or live data."""
from dataclasses import replace
from datetime import timedelta
import ast
from pathlib import Path
from queue import Queue
from threading import Event, Thread, get_ident

import pytest

from test_diagnostic_owner_placement import composition, no_external_execution
from test_diagnostic_lifecycle_binding import ticket_for, result_for, events
from suite_core.diagnostic_admission_relay import AdmissionRelay, MAX_PENDING, MAX_COUNTER
from suite_core.diagnostic_host_candidate import Operation, OperationState
from suite_core.diagnostic_lifecycle_binding import Retirement
from suite_core.manager.async_lifecycle_bridge import LifecycleAdmission
from suite_core.diagnostics import RecoveryAction
from suite_core.tests.fixtures.manager.lifecycle_test_fixtures import NOW, State


def signal():
    return LifecycleAdmission('synthetic-bridge', 1, 0, 'poll',
                              ('synthetic-session', 'synthetic-plan'), 1, True, True)


def test_default_off_never_retains_or_calls_provided_callbacks():
    def denied(*args):
        raise AssertionError('disabled relay called a callback')
    relay = AdmissionRelay(on_admission=denied, on_retire=denied)
    assert not relay.publish(signal()) and relay.drain() == 0 and not relay.close()
    assert relay._queue is None and relay._admit is None and relay._retire is None
    assert not relay.status().enabled and not relay.status().retirement_attempted


@pytest.mark.parametrize('kwargs', [dict(enabled=1), dict(enabled=True),
    dict(enabled=True, on_admission=lambda value: None)])
def test_enable_requires_explicit_owner_callbacks(kwargs):
    with pytest.raises(ValueError):
        AdmissionRelay(**kwargs)


@pytest.mark.parametrize('bad', [object(), RuntimeError('never transported'),
    dict(bridge_id='raw'), replace(signal(), expected_session=(object(), 'plan')),
    replace(signal(), terminal=False)])
def test_invalid_payloads_never_enter_queue_or_call_owner(bad):
    calls = []
    relay = AdmissionRelay(enabled=True, on_admission=calls.append, on_retire=lambda: True)
    assert not relay.publish(bad) and relay.drain() == 0
    assert relay.status().queued == 0 and calls == []
    assert relay.close()


def test_sender_is_foreign_thread_safe_but_drain_and_close_are_owner_only():
    calls, replies = [], Queue(maxsize=1)
    owner = get_ident()
    relay = AdmissionRelay(enabled=True,
        on_admission=lambda value: calls.append((get_ident(), value)), on_retire=lambda: True)
    def foreign():
        replies.put((relay.publish(signal()), relay.drain(), relay.close()))
    thread = Thread(target=foreign, name='synthetic-relay-sender')
    thread.start()
    thread.join(timeout=5)
    assert not thread.is_alive() and replies.get(timeout=1) == (True, 0, False)
    assert calls == [] and relay.status().wrong_thread == 2
    assert relay.drain() == 1 and calls == [(owner, signal())]
    assert relay.close()


@pytest.mark.parametrize('mode', ['success', 'foreign_and_duplicate', 'overflow', 'callback_failure'])
def test_actual_failure_and_original_admission_return_to_diagnostic_owner(tmp_path, mode):
    ready, finished = Queue(maxsize=1), Queue(maxsize=1)
    admitted = Event()
    def owner():
        f = relay = None
        error = None
        published = False
        try:
            f = composition(tmp_path / mode)
            def receive(value):
                if mode == 'callback_failure':
                    raise RuntimeError('synthetic receiver failure')
                f.hooks.admission_observer(value)
            relay = AdmissionRelay(enabled=True, on_admission=receive, on_retire=f.hooks.close)
            receipt = f.host.begin(Operation.LIFECYCLE_OBSERVE, admitted=True)
            first = ticket_for(f.bridge, f.controller, 1)
            assert f.hooks.bind(first, receipt)
            f.runner.raise_poll = True
            with f.hooks.during(first) as armed:
                assert armed
                f.controller.poll(NOW + timedelta(seconds=1))
            assert f.host.receipts[-1].state is OperationState.FAILED
            assert events(f.recorder)[0]['failure'][0]['type'] == 'RuntimeError'
            correlation = f.host.receipts[-1].diagnostic_correlation
            assert f.hooks.retire(first, Retirement.FAILED)
            retry = f.host.recovery_pending(receipt.operation_id, action=RecoveryAction.RETRY)
            second = ticket_for(f.bridge, f.controller, 2)
            assert f.hooks.bind(second, retry)
            f.runner.raise_poll = False
            f.runner.complete()
            at = NOW + timedelta(seconds=2)
            with f.hooks.during(second) as armed:
                assert armed
                f.controller.poll(at)
            # The main thread performs the ORIGINAL bridge admission, not an
            # invented DTO/outcome. This disabled fixture starts no bridge worker.
            ready.put((f, relay, second, at, correlation, None))
            published = True
            assert admitted.wait(timeout=5)
            forwarded = relay.drain()
            outcomes = [x['outcome'] for x in events(f.recorder)[0]['recoveries']]
            if mode in ('success', 'foreign_and_duplicate'):
                assert forwarded == (5 if mode == 'foreign_and_duplicate' else 1)
                assert f.host.receipts[-1].state is OperationState.SUCCEEDED
                assert outcomes == ['pending', 'succeeded']
                assert f.host.receipts[-1].diagnostic_correlation == correlation
                assert f.hooks.status().unmatched_signals == (4 if mode == 'foreign_and_duplicate' else 0)
            else:
                assert forwarded == 0 and relay.status().closed and relay.status().incomplete
                assert outcomes == ['pending']
                assert f.host.receipts[-1].state is OperationState.PENDING
                assert f.hooks.status().retired_unresolved == 1
        except BaseException as caught:
            error = caught
            if not published:
                ready.put((None, None, None, None, None, caught))
        finally:
            if relay is not None:
                relay.close()
            if f is not None:
                f.hooks.close()
                f.recorder.close()
            finished.put(error)
    thread = Thread(target=owner, name='synthetic-relay-diagnostic-owner')
    thread.start()
    try:
        f, relay, ticket, at, correlation, error = ready.get(timeout=5)
        assert error is None and f.owner != get_ident()
        observed = []
        def admit(value):
            observed.append(value)
            if mode == 'foreign_and_duplicate':
                assert relay.publish(replace(value, generation=value.generation + 1))
                assert relay.publish(replace(value, expected_session=('foreign', 'plan')))
                assert relay.publish(replace(value, request_id=value.request_id + 1))
            if mode == 'overflow':
                for _ in range(MAX_PENDING):
                    assert relay.publish(replace(value, request_id=value.request_id + 1))
            accepted = relay.publish(value)
            assert accepted is (mode != 'overflow')
            if mode == 'foreign_and_duplicate':
                assert relay.publish(value)
        f.bridge._admission_observer = admit  # Explicit disconnected fixture wiring.
        assert f.bridge.accept_result(result_for(ticket, f.controller, at, 1), at)
        assert len(observed) == 1 and f.bridge.state is State.EXITED and not f.bridge.occupied
        assert f.host.receipts[-1].state is OperationState.PENDING
    finally:
        admitted.set()
        thread.join(timeout=5)
    assert not thread.is_alive()
    assert finished.get(timeout=1) is None


def test_overflow_keeps_oldest_values_until_owner_retires_capture():
    calls, retired = [], []
    relay = AdmissionRelay(enabled=True, on_admission=calls.append,
                           on_retire=lambda: retired.append(True) or True)
    for index in range(MAX_PENDING):
        assert relay.publish(replace(signal(), request_id=index + 1))
    assert not relay.publish(signal())
    assert relay.status().queued == MAX_PENDING and relay.status().incomplete
    assert not relay.publish(signal()) and calls == []
    assert relay.drain() == 0 and calls == [] and retired == [True]
    assert relay.status().discarded == MAX_PENDING and relay.status().retirement_confirmed
    assert relay.close() and retired == [True] and not relay.publish(signal())


@pytest.mark.parametrize('retirement', ['false', 'exception'])
def test_uncertain_retirement_is_not_retried_or_claimed_confirmed(retirement):
    calls = []
    def retire():
        calls.append(True)
        if retirement == 'exception':
            raise RuntimeError('synthetic uncertain retirement')
        return False
    relay = AdmissionRelay(enabled=True, on_admission=lambda value: None, on_retire=retire)
    assert relay.publish(signal()) and not relay.close()
    assert relay.status().closed and relay.status().incomplete
    assert not relay.status().retirement_confirmed and relay.status().discarded == 1
    assert not relay.close() and calls == [True] and not relay.publish(signal())


def test_reentrant_owner_callbacks_do_not_deadlock_or_reopen_capture():
    calls = []
    relay = None
    def receive(value):
        assert relay.drain() == 0 and not relay.close()
        calls.append(value)
    relay = AdmissionRelay(enabled=True, on_admission=receive, on_retire=lambda: True)
    assert relay.publish(signal()) and relay.drain() == 1 and calls == [signal()]
    assert relay.close() and relay.drain() == 0 and not relay.publish(signal())


def test_status_counters_are_bounded_and_relay_has_no_execution_imports():
    relay = AdmissionRelay()
    relay._counts['refused'] = MAX_COUNTER
    assert not relay.publish(signal()) and relay.status().refused == MAX_COUNTER
    source = Path(__file__).parents[1] / 'suite_core/diagnostic_admission_relay.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imports == {'dataclasses', 'queue', 'threading', 'manager.async_lifecycle_bridge'}
    assert not any(isinstance(node, ast.Import) for node in ast.walk(tree))
