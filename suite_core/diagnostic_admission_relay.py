"""Disconnected, default-off owner-return adapter; never lifecycle authority.

Only admitted value DTOs cross its bounded queue. The existing binder owns
association and recovery; callers must inspect incomplete/retirement status.
No production composition, worker creation, scheduling or diagnostic I/O.
"""
from dataclasses import dataclass
from queue import Empty, Full, Queue
from threading import Lock, get_ident

from .manager.async_lifecycle_bridge import LifecycleAdmission

MAX_PENDING = 32
MAX_COUNTER = 2**31


@dataclass(frozen=True)
class RelayStatus:
    enabled: bool
    closed: bool
    incomplete: bool
    queued: int
    forwarded: int
    refused: int
    overflowed: int
    wrong_thread: int
    callback_failures: int
    discarded: int
    retirement_attempted: bool
    retirement_confirmed: bool


def _valid(value):
    if type(value) is not LifecycleAdmission:
        return False
    return (
        type(value.bridge_id) is str and 0 < len(value.bridge_id) <= 64
        and type(value.request_id) is int and 0 < value.request_id < 2**63
        and type(value.generation) is int and 0 <= value.generation < 2**63
        and type(value.operation) is str and value.operation in ('dispatch', 'poll')
        and type(value.expected_session) is tuple and len(value.expected_session) == 2
        and all(type(x) is str and 0 < len(x) <= 256 for x in value.expected_session)
        and type(value.observation_serial) is int and 0 < value.observation_serial < 2**63
        and type(value.terminal) is bool and type(value.succeeded) is bool
        and (not value.succeeded or value.terminal)
    )


class AdmissionRelay:
    """Nonblocking sender with drain/close restricted to its constructing owner.

    ``on_retire`` must return True to confirm original binder retirement. Loss
    or callback failure closes the capture unresolved, never retries callbacks,
    and cannot establish that any original worker/process has exited.
    """

    def __init__(self, *, enabled=False, on_admission=None, on_retire=None):
        if type(enabled) is not bool:
            raise ValueError('explicit_boolean_required')
        if enabled and (not callable(on_admission) or not callable(on_retire)):
            raise ValueError('explicit_owner_callbacks_required')
        self._enabled = enabled
        self._owner = get_ident()
        self._lock = Lock()
        self._queue = Queue(maxsize=MAX_PENDING) if enabled else None
        self._admit = on_admission if enabled else None
        self._retire = on_retire if enabled else None
        self._closed = False
        self._incomplete = False
        self._busy = False
        self._retirement_attempted = False
        self._retirement_confirmed = False
        self._counts = dict(forwarded=0, refused=0, overflowed=0,
                            wrong_thread=0, callback_failures=0, discarded=0)

    def _count(self, name):
        # All callers hold this relay's lock; values never contain user content.
        self._counts[name] = min(MAX_COUNTER, self._counts[name] + 1)

    def publish(self, signal):
        """Copy no errors/hosts; return refusal without waiting for queue space."""
        valid = _valid(signal)
        with self._lock:
            if not self._enabled or self._closed or self._incomplete or not valid:
                self._count('refused')
                return False
            try:
                self._queue.put_nowait(signal)
            except Full:
                self._count('refused')
                self._count('overflowed')
                self._incomplete = True
                return False
            return True

    def _begin_owner_call(self):
        with self._lock:
            if get_ident() != self._owner:
                self._count('wrong_thread')
                self._count('refused')
                return False
            if not self._enabled or self._busy:
                self._count('refused')
                return False
            self._busy = True
            return True

    def _retire_owner(self):
        with self._lock:
            if self._retirement_attempted:
                return self._retirement_confirmed
            self._closed = True
            self._retirement_attempted = True
            for _ in range(MAX_PENDING):
                try:
                    self._queue.get_nowait()
                except Empty:
                    break
                self._count('discarded')
            callback = self._retire
        # No lock while calling the original owner; reentrant operations refuse.
        try:
            confirmed = callback() is True
        except Exception:
            confirmed = False
        with self._lock:
            self._retirement_confirmed = confirmed
            if not confirmed:
                self._count('callback_failures')
                self._incomplete = True
            self._admit = self._retire = None
        return confirmed

    def drain(self):
        """Forward at most one bounded batch, on the original owner only."""
        if not self._begin_owner_call():
            return 0
        forwarded = 0
        try:
            for _ in range(MAX_PENDING):
                with self._lock:
                    if self._closed or self._incomplete:
                        break
                    try:
                        signal = self._queue.get_nowait()
                    except Empty:
                        break
                    callback = self._admit
                try:
                    callback(signal)
                except Exception:
                    with self._lock:
                        self._count('callback_failures')
                        self._incomplete = True
                    break
                with self._lock:
                    self._count('forwarded')
                forwarded += 1
            with self._lock:
                incomplete = self._incomplete
            if incomplete:
                self._retire_owner()
            return forwarded
        finally:
            with self._lock:
                self._busy = False

    def close(self):
        if not self._begin_owner_call():
            return False
        try:
            return self._retire_owner()
        finally:
            with self._lock:
                self._busy = False

    def status(self):
        with self._lock:
            return RelayStatus(self._enabled, self._closed, self._incomplete,
                self._queue.qsize() if self._queue is not None else 0,
                **self._counts, retirement_attempted=self._retirement_attempted,
                retirement_confirmed=self._retirement_confirmed)
