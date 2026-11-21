"""Refuse changed Manager inputs before recording normal apply authority."""
from pathlib import Path

import pytest

from core.manager_self_update_recovery import RecoveryHold
from tests.test_manager_settings_recovery import fixture


@pytest.mark.parametrize("changed", ["target_signature", "executable", "settings"])
def test_apply_refuses_drift_during_final_admission(tmp_path, changed):
    flow = fixture(tmp_path)
    recovery = flow.recovery
    path = {"target_signature": Path(flow.target["files"]["signature"]["path"]),
            "executable": flow.exe, "settings": flow.settings}[changed]
    expected = path.read_bytes()
    original_gate = recovery.gates
    journal_before = recovery.journal_path.read_bytes()
    active_before = recovery.active_path.read_bytes()

    def change_after_admission(name, journal):
        result = original_gate(name, journal)
        if name == "exclusive_owner":
            path.write_bytes(b"CHANGED DURING ADMISSION")
        return result

    recovery.gates = change_after_admission
    with pytest.raises(RecoveryHold):
        recovery.authorize_apply()
    assert path.read_bytes() == b"CHANGED DURING ADMISSION"
    assert recovery.journal_path.read_bytes() == journal_before
    assert recovery.active_path.read_bytes() == active_before

    path.write_bytes(expected)
    recovery.gates = original_gate
    assert recovery.authorize_apply()["phase"] == "launch_ready"
