import pytest

from suite_core.discovery import component_staging as staging
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active
from suite_core.tests.test_transaction_order import healthy_current


def test_staging_refuses_to_replace_journal_changed_during_handoff(tmp_path):
    root, original, current, journal, previous_bytes, saved_data = healthy_current(tmp_path)
    changed = previous_bytes + b"\n"
    version = "0.1.0-alpha.3"
    release = package(tmp_path, version=version)

    def edit_current(phase):
        if phase == "prior_journal_preserved":
            journal.write_bytes(changed)

    with pytest.raises(staging.StagingHold, match="current_journal_changed"):
        activate(root, current, release, version=version, failpoint=edit_current)

    assert journal.read_bytes() == changed
    assert read_active(root) == current
    assert not (root / "Apps" / COMPONENT.value / version).exists()
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == current
    assert journal.read_bytes() == changed
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST,
                                    rollback_approved=True) == original
    assert data_hash(root) == saved_data
