"""Verify retained rollback custody with inert original-owner recovery fixtures."""
from pathlib import Path

import pytest

from tests.test_manager_update_continuation import flow, service


@pytest.mark.parametrize("member", ["manifest", "signature", "trust", "proof", "inventory", "executable"])
def test_repair_refuses_changed_retained_prior_before_restoring_anything(flow, member):
    flow.prepare()
    flow.recovery.authorize_apply()
    flow.exe.write_bytes(b"INERT B")
    flow.recovery.starting(dict(actor="synthetic B"))
    flow.recovery.startup_failed()
    path = Path(flow.prior["files"][member]["path"])
    original = path.read_bytes()
    path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
    journal = flow.recovery.load()
    lease = flow.owner.fd
    gate_count = len(flow.gates_seen)

    def unexpected_repair(_request):
        pytest.fail("Changed retained prior must never reach repair dispatch")

    reason = ("changed_manager_inventory_pin" if member in {"proof", "inventory"}
              else "retained_payload_missing_or_changed")
    with pytest.raises(ValueError, match=reason):
        flow.launch.repair_update(explicitly_requested=True, executor=unexpected_repair)
    assert flow.recovery.load() == journal
    assert "recovery_admission" not in flow.gates_seen[gate_count:]
    assert flow.settings.read_bytes() == flow.before
    assert flow.exe.read_bytes() == b"INERT B"
    assert flow.owner.fd == lease and lease is not None
    assert flow.launch.state == "update_held"


@pytest.mark.parametrize("member", ["signature", "executable", "settings"])
def test_repair_rechecks_inputs_after_final_admission_gate(flow, member):
    path = {"signature": Path(flow.prior["files"]["signature"]["path"]),
            "executable": flow.exe, "settings": flow.settings}[member]
    gates = flow.recovery.gates
    changed = []

    def change_input(name, journal):
        result = gates(name, journal)
        if name == "recovery_admission" and journal["phase"] == "data_restored" and not changed:
            original = path.read_bytes()
            mutated = bytes([original[0] ^ 1]) + original[1:]
            path.write_bytes(mutated)
            changed.append((original, mutated))
        return result

    def unexpected_repair(_request):
        pytest.fail("Repair dispatched with changed inputs")

    flow.recovery.gates = change_input
    flow.prepare()
    flow.recovery.authorize_apply()
    flow.exe.write_bytes(b"INERT B")
    flow.recovery.starting(dict(actor="synthetic B"))
    flow.recovery.startup_failed()
    with pytest.raises(ValueError):
        flow.launch.repair_update(explicitly_requested=True, executor=unexpected_repair)
    assert changed and flow.recovery.load()["phase"] == "data_restored"
    assert path.read_bytes() == changed[0][1]
    assert flow.owner.fd is not None and flow.launch.state == "update_held"

    path.write_bytes(changed[0][0])

    def repair(request):
        return dict(status="apply_requested", transaction=request["transaction"],
                    binding_sha256=request["binding_sha256"])

    result = flow.launch.repair_update(explicitly_requested=True, executor=repair)
    assert result["phase"] == "awaiting_recovery_health"
