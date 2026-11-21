"""Inert source checks for Manager's original pre-birth helper binding."""
from threading import RLock
from types import MappingProxyType, SimpleNamespace

import pytest

from core.manager_launch_owner import LaunchHold
from core.ollama_owned_windows import HelperAttempt, WindowsOwnedProcess
from suite_core.manager.bootstrap_entry import EntryHold, NormalEntrySession
from suite_core.manager.launcher_main import OWNED_HELPER_PRODUCTION_QUALIFIED


@pytest.fixture
def inert_binding():
    # Bypass Windows constructors. These typed objects have no native handles.
    session = object.__new__(NormalEntrySession)
    session.state = "ready"
    session.helper_capabilities = []
    session.helper_outstanding = None
    session.binding = SimpleNamespace(owner_generation=1, channel_epoch="e" * 32)
    entry, launcher = object(), object()
    session.wire = SimpleNamespace(
        lock=RLock(), proof=SimpleNamespace(binding_sha256="b" * 64),
        document={"entry": entry, "launcher": launcher},
        channel=SimpleNamespace(local_witness=lambda: entry, peer_witness=lambda: launcher),
    )

    def inert_native():
        native = object.__new__(WindowsOwnedProcess)
        native.job = None
        native.logs = {}
        return native

    native = inert_native()
    reviewed = dict(installation_id="fixture", lifecycle_identity="original",
                    program="fixture.exe", publication_manifest_sha256="a" * 64,
                    prepared_inventory_sha256="c" * 64)
    return session, native, reviewed


def test_original_helper_binding_refuses_substitution_before_reservation(inert_binding):
    session, native, reviewed = inert_binding
    launcher = session.wire.document["launcher"]
    with pytest.raises(EntryHold, match="independent_helper_program_pin_required"):
        session.prepare_owned_helper_capability(native, reviewed, "invalid")
    assert not session.helper_capabilities and not hasattr(native, "helper_capability")
    session.wire.channel.peer_witness = lambda: object()
    with pytest.raises(EntryHold, match="native_entry_peer_changed"):
        session.prepare_owned_helper_capability(native, reviewed, "d" * 64)
    assert not session.helper_capabilities and not hasattr(native, "helper_capability")
    session.wire.channel.peer_witness = lambda: launcher

    capability = session.prepare_owned_helper_capability(native, reviewed, "d" * 64)
    assert session.helper_capabilities == [capability] and native.helper_capability is capability
    reviewed["program"] = "replacement.exe"
    assert capability.reviewed["program"] == "fixture.exe"
    replacement = object.__new__(WindowsOwnedProcess)
    with pytest.raises(EntryHold, match="fresh_ready_normal_helper_binding_required"):
        session.prepare_owned_helper_capability(replacement, reviewed, "d" * 64)
    assert not hasattr(replacement, "helper_capability")
    with pytest.raises(EntryHold, match="original_native_helper_attempt_required"):
        capability.reserve({})
    session.binding.owner_generation = 2
    with pytest.raises(EntryHold, match="original_helper_capability_generation_changed"):
        capability.reserve({})
    assert not capability.attempts and session.helper_outstanding is None
    assert OWNED_HELPER_PRODUCTION_QUALIFIED is False


def test_delayed_grant_is_consumed_once_and_settled_without_creation(inert_binding):
    session, native, reviewed = inert_binding
    capability = session.prepare_owned_helper_capability(native, reviewed, "d" * 64)
    attempt_id = "a" * 32
    attempt = HelperAttempt(attempt_id, MappingProxyType(dict(reviewed, helper_attempt_id=attempt_id)))
    native.helper_attempt = attempt
    native._helper_attempt_capability = capability
    session.reservations = {}
    session.scope = dict(generation=1, roles=["manager"], roles_sha256="f" * 64)
    wire = session.wire
    wire.incoming = 0
    wire.received_pending = None
    wire.channel.read_fault = None
    sent = []
    idle_reads = iter([True, True, False, False, False])
    reservation = "c" * 32
    wire.send = lambda kind, payload: sent.append((kind, payload))

    def receive(*, timeout=None):
        if next(idle_reads):
            raise LaunchHold("control_channel_idle_timeout")
        kind, request = sent[-1]
        reply, phase = {
            "helper-reserve": ("helper-grant", "granted"),
            "helper-status": ("helper-status", "granted"),
            "helper-non-creation": ("helper-settled", "non_creation_settled"),
        }[kind]
        wire.incoming += 1
        fields = ("attempt_id", "context_sha256", "role", "program_sha256")
        payload = {key: request[key] for key in fields}
        payload.update(reservation=reservation, phase=phase, helper_generation=1,
                       disposition=phase, scope=session.scope, row_sha256="e" * 64,
                       transfer_mode=None, native_helper=None)
        return dict(kind=reply, sequence=wire.incoming, payload=payload)

    wire.receive = receive
    with pytest.raises(LaunchHold, match="control_channel_idle_timeout"):
        capability.reserve(attempt.context)
    assert capability.close_held and session.helper_outstanding is not None
    assert capability.observe_original_reply(attempt)["phase"] == "reserve_pending"
    with pytest.raises(EntryHold, match="fresh_pre_birth_native_attempt_required"):
        capability.reserve(attempt.context)
    assert capability.observe_original_reply(attempt)["phase"] == "reserved"
    assert [kind for kind, _ in sent] == ["helper-reserve"]
    assert capability.close_held and reservation in session.reservations

    settled = capability.reconcile_non_creation(attempt)
    assert settled.attempt is attempt and settled.evidence_id == "e" * 64
    assert [kind for kind, _ in sent] == ["helper-reserve", "helper-status", "helper-non-creation"]
    assert not capability.close_held and session.helper_outstanding is None
    assert not session.reservations and native.job is None and not native._helper_create_entered
