import json

import pytest

from suite_core.discovery import component_staging as staging
from suite_core.tests.test_component_staging import COMPONENT, TRUST, data_hash, read_active
from suite_core.tests.test_transaction_order import healthy_current


def test_cleanup_drift_cannot_replace_active_rollback_pointer(tmp_path, monkeypatch):
    root, original, current, journal, journal_bytes, saved_data = healthy_current(tmp_path)
    leftover_stage = journal.parent / json.loads(journal_bytes)["stage"]
    leftover_stage.mkdir()
    original_file = root / original["directory"] / "old.txt"
    original_bytes = original_file.read_bytes()
    remove_stage = staging.shutil.rmtree

    def remove_and_mutate(path):
        assert path == leftover_stage
        remove_stage(path)
        original_file.write_bytes(b"X" * len(original_bytes))

    with monkeypatch.context() as patch:
        patch.setattr(staging.shutil, "rmtree", remove_and_mutate)
        with pytest.raises(staging.StagingHold):
            staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, rollback_approved=True)

    assert read_active(root) == current
    assert journal.read_bytes() == journal_bytes
    assert data_hash(root) == saved_data
    original_file.write_bytes(original_bytes)
    assert staging.finish_or_recover(root, component=COMPONENT, trust_bytes=TRUST, rollback_approved=True) == original
    assert data_hash(root) == saved_data
