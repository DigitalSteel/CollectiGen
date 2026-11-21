import pytest

from suite_core.discovery import component_staging as staging
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active
from suite_core.tests.test_transaction_order import healthy_current


def test_late_version_directory_is_preserved_with_prior_rollback_chain(tmp_path):
    root, original, current, journal, previous_bytes, saved_data = healthy_current(tmp_path)
    version = "0.1.0-alpha.3"
    release = package(tmp_path, version=version)
    target = root / "Apps" / COMPONENT.value / version

    def claim_destination(phase):
        if phase == "new_journal_established":
            target.mkdir()

    with pytest.raises(staging.StagingHold, match="immutable_version_already_exists"):
        activate(root, current, release, version=version, failpoint=claim_destination)
    assert target.is_dir() and not list(target.iterdir())
    assert read_active(root) == current
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST) == current
    assert journal.read_bytes() == previous_bytes
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST,
                                    rollback_approved=True) == original
    assert target.is_dir() and not list(target.iterdir())
    assert data_hash(root) == saved_data
