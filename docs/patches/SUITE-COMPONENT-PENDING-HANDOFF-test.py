import pytest

from suite_core.discovery import component_staging as staging
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active
from suite_core.tests.test_transaction_order import healthy_current


@pytest.mark.parametrize("boundary", ["prior_journal_preserved", "new_journal_established"])
def test_handoff_preserves_replaced_pending_record_and_active_version(tmp_path, boundary):
    root, original, current, journal, previous_bytes, saved_data = healthy_current(tmp_path)
    pending = journal.with_name("pending-transaction.json")
    version = "0.1.0-alpha.3"
    release = package(tmp_path, version=version)
    changed = b'{"external":true}'
    reviewed = []

    def replace_pending(phase):
        if phase == boundary:
            reviewed.append(pending.read_bytes())
            pending.write_bytes(changed)

    with pytest.raises(staging.StagingHold, match="pending_journal_changed"):
        activate(root, current, release, version=version, failpoint=replace_pending)
    assert pending.read_bytes() == changed
    assert read_active(root) == current
    assert not (root / "Apps" / COMPONENT.value / version).exists()
    if boundary == "prior_journal_preserved":
        assert journal.read_bytes() == previous_bytes
    else:
        assert journal.read_bytes() == reviewed[0]

    pending.write_bytes(reviewed[0])
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == current
    assert journal.read_bytes() == previous_bytes
    assert staging.finish_or_recover(
        root, component=COMPONENT, trust_bytes=TRUST, rollback_approved=True) == original
    assert data_hash(root) == saved_data
