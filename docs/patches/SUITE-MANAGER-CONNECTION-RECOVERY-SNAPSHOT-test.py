from contextlib import nullcontext
from hashlib import sha256
from types import SimpleNamespace

import pytest

from core import encyclopedia_installation as installation


def test_recovery_preserves_pending_record_replaced_after_snapshot(tmp_path, monkeypatch):
    base = tmp_path / "state"
    base.mkdir()
    journal = {"before": None, "target": None}
    (base / "transaction.json").write_bytes(installation.canonical(journal))
    pending = base / "connection-pending.json"
    pending.write_bytes(installation.canonical({
        "schema": 1, "journal_sha256": sha256(installation.canonical(journal)).hexdigest(),
        "target": None, "prior_selection": None,
    }))
    replacement = b'{"unknown": true}'
    validations = []

    def validate(*_args):
        validations.append(True)
        if len(validations) == 2:
            pending.write_bytes(replacement)

    def recover(*_args, preflight, **_kwargs):
        preflight(tmp_path, base, None)

    def unexpected_publication(**_kwargs):
        pytest.fail("Changed pending record must hold publication")

    monkeypatch.setattr(installation, "validate_journal", validate)
    monkeypatch.setattr(installation, "finish_or_recover_admitted", recover)
    service = SimpleNamespace(
        store=SimpleNamespace(observe=lambda: SimpleNamespace(digest="expected"), selected=lambda _: None),
        component=installation.COMPONENT, acquisition=SimpleNamespace(trust=b"fixture"),
        admission=None, payload_policy=None,
        _scope=lambda: nullcontext((tmp_path, base, None, None)),
        _publish_connection=unexpected_publication,
    )
    with pytest.raises(ValueError, match="changed_connection_recovery_intent"):
        installation.EncyclopediaInstallation.recover(service, confirmed=True)
    assert pending.read_bytes() == replacement
    assert not list(base.glob("connection-history-*"))
