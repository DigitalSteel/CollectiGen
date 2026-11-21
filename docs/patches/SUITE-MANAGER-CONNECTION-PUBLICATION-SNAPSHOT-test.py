"""Synthetic checks for the shared post-install settings publication."""
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from core import encyclopedia_installation as installation


@pytest.mark.parametrize("replacement_phase", [None, "before_save", "after_save"])
def test_connection_publication_clears_only_its_reviewed_intent(tmp_path, replacement_phase):
    pending = tmp_path / "connection-pending.json"
    selected = SimpleNamespace(version="0.1.0", mapping=lambda: {"version": "0.1.0"})
    installed = installation.InstalledEncyclopedia(
        selected, "activated", "active", "journal", False, connection_pending=True)
    installation.atomic(pending, {
        "schema": 1, "journal_sha256": "journal",
        "target": selected.mapping(), "prior_selection": None,
    })
    replacement = b'{"external":true}'
    saved = []

    def check():
        if replacement_phase == "before_save":
            pending.write_bytes(replacement)

    def save(value, *, expected):
        assert expected == "expected"
        saved.append(value)
        if replacement_phase == "after_save":
            pending.write_bytes(replacement)

    service = SimpleNamespace(
        _scope=lambda: nullcontext((tmp_path, tmp_path, None, check)),
        _observe=lambda *_: installed,
        store=SimpleNamespace(observe=lambda: saved[-1] if saved else None,
                              selected=lambda value: value, save=save),
    )
    result = installation.EncyclopediaInstallation._publish_connection(
        service, expected="expected")
    if replacement_phase is None:
        assert result.connection_saved and not pending.exists()
        assert saved == [selected]
    else:
        assert not result.connection_saved and "changed_connection_publication_intent" in result.reason
        assert pending.read_bytes() == replacement
        assert saved == ([] if replacement_phase == "before_save" else [selected])
