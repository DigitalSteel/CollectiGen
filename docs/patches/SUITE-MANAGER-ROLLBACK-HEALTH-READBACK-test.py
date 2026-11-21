"""Reject stale Manager rollback health evidence over inert fixture files."""
import pytest

from tests.test_manager_update_continuation import flow, service


@pytest.mark.parametrize("changed", ["executable", "settings"])
def test_rollback_health_rechecks_restored_state_after_gate(flow, changed):
    gate = flow.recovery.gates
    changed_path = flow.exe if changed == "executable" else flow.settings
    changed_once = []

    def readback_then_change(name, journal):
        evidence = gate(name, journal)
        if name == "prior_reopened_healthy_and_closed" and not changed_once:
            changed_path.write_bytes(b"CHANGED DURING HEALTH")
            changed_once.append(True)
        return evidence

    flow.recovery.gates = readback_then_change
    flow.prepare()
    flow.recovery.authorize_apply()
    flow.exe.write_bytes(b"INERT B")
    flow.recovery.starting(dict(actor="synthetic B"))
    flow.recovery.startup_failed()

    def repair(request):
        flow.exe.write_bytes(b"INERT A")
        return dict(status="apply_requested", transaction=request["transaction"],
                    binding_sha256=request["binding_sha256"])

    flow.launch.repair_update(explicitly_requested=True, executor=repair)
    before = flow.recovery.load()
    with pytest.raises(ValueError):
        flow.launch.verify_update_recovered()
    assert changed_once and flow.recovery.load() == before
    assert flow.owner.fd is not None
    changed_path.write_bytes(b"INERT A" if changed == "executable" else flow.before)
    assert flow.launch.verify_update_recovered()["phase"] == "recovery_verified"
