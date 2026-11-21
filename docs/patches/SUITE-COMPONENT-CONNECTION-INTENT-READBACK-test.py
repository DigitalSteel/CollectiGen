"""A saved connection cannot clear independently changed recovery evidence."""
import json

import pytest

from tests.test_encyclopedia_installation import Fixture, no_external_actions
from tests.test_organizer_installation import OrganizerFixture


@pytest.mark.parametrize("fixture_type", [Fixture, OrganizerFixture])
@pytest.mark.parametrize("changed", ["intent", "active"])
def test_connection_save_preserves_recovery_on_drift(tmp_path, monkeypatch, fixture_type, changed):
    flow = fixture_type(tmp_path, monkeypatch)
    flow.add()
    state = flow.root / "State" / flow.service.component.value
    pending = state / "connection-pending.json"
    active = state / "active.json"
    original_save = flow.store.save
    original_intent = []
    original_active = []

    def save_then_replace(*args, **kwargs):
        result = original_save(*args, **kwargs)
        original_intent.append(pending.read_bytes())
        original_active.append(active.read_bytes())
        if changed == "intent":
            replacement = json.loads(original_intent[-1])
            replacement["journal_sha256"] = "0" * 64
            pending.write_text(json.dumps(replacement), encoding="utf-8")
        else:
            active.unlink()
        return result

    monkeypatch.setattr(flow.store, "save", save_then_replace)
    held = flow.install()
    assert not held.connection_saved
    assert held.installed.connection_pending
    if changed == "intent":
        assert "changed_connection_publication_intent" in held.reason
        assert json.loads(pending.read_bytes())["journal_sha256"] == "0" * 64
    else:
        assert "installed_origin_reference_mismatch" in held.reason
        assert pending.read_bytes() == original_intent[0] and not active.exists()
    journal = (state / "transaction.json").read_bytes()
    calls = list(flow.calls)

    pending.write_bytes(original_intent[0])
    active.write_bytes(original_active[0])
    monkeypatch.setattr(flow.store, "save", original_save)
    retried = flow.service.retry_connection()
    assert retried.connection_saved and not pending.exists()
    assert flow.calls == calls
    assert (state / "transaction.json").read_bytes() == journal
