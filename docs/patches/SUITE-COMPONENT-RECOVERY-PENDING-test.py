import pytest

from suite_core.discovery import component_staging as staging
from suite_core.tests.test_component_staging import COMPONENT, TRUST, activate, data_hash, package, read_active, setup_root


def test_recovery_preserves_pending_journal_changed_after_validation(tmp_path, monkeypatch):
    root, original, _ = setup_root(tmp_path)
    current = activate(root, original, package(tmp_path))
    staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, health_verified=True)
    journal = root / "State" / COMPONENT.value / "transaction.json"
    previous_bytes, saved_data = journal.read_bytes(), data_hash(root)
    pending = journal.with_name("pending-transaction.json")
    version = "0.1.0-alpha.3"

    def interrupt(phase):
        if phase == "prior_journal_preserved":
            raise RuntimeError("handoff interrupted")

    with pytest.raises(RuntimeError, match="handoff interrupted"):
        activate(root, current, package(tmp_path, version=version), version=version, failpoint=interrupt)

    validate = staging.validate_journal

    def replace_pending_after_validation(record, *args):
        validate(record, *args)
        if record["target"]["version"] == version:
            pending.write_bytes(previous_bytes)

    monkeypatch.setattr(staging, "validate_journal", replace_pending_after_validation)
    with pytest.raises(staging.StagingHold, match="pending_journal_changed"):
        staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST)

    assert pending.read_bytes() == journal.read_bytes() == previous_bytes
    assert read_active(root) == current
    assert data_hash(root) == saved_data
