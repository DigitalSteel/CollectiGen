"""Exact Manager target health read-back over inert code and settings."""
import pytest

from core.manager_self_update_recovery import RecoveryHold
from tests.test_manager_settings_recovery import fixture


def test_target_start_refuses_executable_drift_during_admission(tmp_path):
    flow = fixture(tmp_path)
    recovery = flow.recovery
    recovery.authorize_apply()
    flow.exe.write_bytes(b"B:executable")
    expected = flow.exe.read_bytes()
    original_gate = recovery.gates
    journal_before = recovery.journal_path.read_bytes()
    active_before = recovery.active_path.read_bytes()

    def change_after_start(name, journal):
        result = original_gate(name, journal)
        if name == "target_starting":
            flow.exe.write_bytes(b"CHANGED DURING START")
        return result

    recovery.gates = change_after_start
    with pytest.raises(RecoveryHold, match="current_executable_pin_mismatch"):
        recovery.starting({"actor": "synthetic"})
    assert recovery.journal_path.read_bytes() == journal_before
    assert recovery.active_path.read_bytes() == active_before

    flow.exe.write_bytes(expected)
    recovery.gates = original_gate
    assert recovery.starting({"actor": "synthetic"})["phase"] == "awaiting_health"


@pytest.mark.parametrize("changed", ["executable", "settings"])
def test_target_health_refuses_drift_during_health_check(tmp_path, changed):
    flow = fixture(tmp_path)
    recovery = flow.recovery
    recovery.authorize_apply()
    flow.exe.write_bytes(b"B:executable")
    recovery.starting({"actor": "synthetic"})
    path = flow.exe if changed == "executable" else flow.settings
    expected = path.read_bytes()
    original_gate = recovery.gates
    journal_before = recovery.journal_path.read_bytes()
    active_before = recovery.active_path.read_bytes()

    def change_after_health(name, journal):
        result = original_gate(name, journal)
        if name == "target_healthy":
            path.write_bytes(b"CHANGED DURING HEALTH")
        return result

    recovery.gates = change_after_health
    with pytest.raises(RecoveryHold):
        recovery.healthy()
    assert path.read_bytes() == b"CHANGED DURING HEALTH"
    assert recovery.journal_path.read_bytes() == journal_before
    assert recovery.active_path.read_bytes() == active_before

    path.write_bytes(expected)
    recovery.gates = original_gate
    assert recovery.healthy()["phase"] == "healthy"
