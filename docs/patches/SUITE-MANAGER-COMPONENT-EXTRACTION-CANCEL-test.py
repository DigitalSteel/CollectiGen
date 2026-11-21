import pytest

from core.organizer_connection import COMPONENT, REQUIRED_ENTRIES
from tests.test_organizer_installation import OrganizerFixture, no_external_actions


def test_organizer_stop_during_member_copy_keeps_recovery_available(tmp_path, monkeypatch):
    fixture = OrganizerFixture(tmp_path, monkeypatch)
    fixture.add(contents=b"x" * (3 * 65536))
    before = fixture.sentinel.read_bytes()
    owned = fixture.root / "State" / COMPONENT.value
    entry = sorted(REQUIRED_ENTRIES)[0]
    partial_sizes = []

    def stop_after_first_block():
        for directory in owned.glob("staging-*"):
            partial = directory / entry
            if partial.is_file() and partial.stat().st_size == 65536:
                partial_sizes.append(65536)
                return True
        return False

    with pytest.raises(InterruptedError, match="pending staging"):
        fixture.service.install(fixture.reviewed(), confirmed=True, should_cancel=stop_after_first_block)
    assert partial_sizes == [65536]
    assert (owned / "pending-transaction.json").is_file()
    assert fixture.store.selected(fixture.store.observe()) is None
    fixture.service.recover(confirmed=True)
    assert not (owned / "pending-transaction.json").exists()
    assert not list(owned.glob("staging-*"))
    assert fixture.sentinel.read_bytes() == before
    assert fixture.install().connection_saved
