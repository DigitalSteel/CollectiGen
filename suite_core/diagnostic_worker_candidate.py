"""Explicit fixture-worker composition; no production activation or recorder I/O."""
from contextlib import contextmanager
from dataclasses import dataclass
from threading import get_ident

from .diagnostic_admission_relay import AdmissionRelay, RelayStatus
from .diagnostic_host_candidate import HostDiagnostics
from .diagnostic_lifecycle_binding import compose_lifecycle_diagnostics, BindingStatus, MAX_COUNTER


@dataclass(frozen=True)
class WorkerCaptureStatus:
    owner_thread: int
    incomplete: bool
    setup_failures: int
    relay: RelayStatus
    binding: BindingStatus


class WorkerDiagnosticCapture:
    """Borrow an explicit host and receipt decision from its fixture owner.

    The receipt provider may return None for unselected work. Recovery/retirement
    decisions belong to that provider and existing binder, never this adapter.
    """

    def __init__(self, host, *, bridge_id, receipt_for):
        if type(host) is not HostDiagnostics or not callable(receipt_for):
            raise ValueError('explicit_fixture_host_and_receipts_required')
        self.owner_thread = get_ident()
        self.bridge_id = bridge_id
        self.hooks = compose_lifecycle_diagnostics(host, bridge_id=bridge_id, enabled=True)
        if not self.hooks.status().enabled:
            raise ValueError('exact_fixture_bridge_required')
        self.failure_observer = self.hooks.failure_observer
        self.relay = AdmissionRelay(enabled=True,
            on_admission=self.hooks.admission_observer, on_retire=self.hooks.close)
        self._receipt_for = receipt_for
        self._setup_failures = 0

    def _owner(self):
        if get_ident() != self.owner_thread:
            raise RuntimeError('original_diagnostic_owner_required')

    def _lost(self):
        self._setup_failures = min(MAX_COUNTER, self._setup_failures + 1)
        self.relay.close()  # Diagnostic retirement only, not original worker Close.

    @contextmanager
    def operation(self, ticket):
        self._owner()
        self.drain()
        if self.relay.status().closed:
            yield False
            return
        try:
            receipt = self._receipt_for(ticket)
            if receipt is not None and not self.hooks.bind(ticket, receipt):
                self._lost()
        except Exception:
            self._lost()
            yield False
            return
        if receipt is None or self.relay.status().closed:
            yield False
            return
        with self.hooks.during(ticket) as armed:
            yield armed  # Never suppress or replay the original lifecycle call.

    def drain(self):
        self._owner()
        return self.relay.drain()

    def close(self):
        self._owner()
        return self.relay.close()

    def status(self):
        self._owner()
        relay, binding = self.relay.status(), self.hooks.status()
        return WorkerCaptureStatus(self.owner_thread,
            bool(self._setup_failures or relay.incomplete or not binding.recording_complete
                 or binding.retired_unresolved), self._setup_failures, relay, binding)
