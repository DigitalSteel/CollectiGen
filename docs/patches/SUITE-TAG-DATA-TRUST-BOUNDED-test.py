from types import SimpleNamespace

import pytest

from suite_core.encyclopedia import tag_data_feed_entry as entry


def test_tag_data_refuses_public_trust_growth_before_creating_cache(tmp_path, monkeypatch):
    settings = tmp_path / "settings.json"
    trust = tmp_path / "trust.json"
    trust.write_bytes(b"{}")
    host = SimpleNamespace(service=SimpleNamespace(settings_path=settings),
                           controller=SimpleNamespace(settings_path=settings))
    factory = entry.standalone_tag_data_factory(settings_path=settings, trust_path=trust)
    read = entry.read_stable_training_source

    def grow_then_read(path, *, max_bytes):
        assert max_bytes == entry.MAX_METADATA_BYTES
        trust.write_bytes(b" " * (max_bytes + 1))
        return read(path, max_bytes=max_bytes)

    def unexpected_registration(_trust):
        pytest.fail("Oversized trust bytes must not reach registration")

    monkeypatch.setattr(entry, "read_stable_training_source", grow_then_read)
    monkeypatch.setattr(entry, "published_tag_data_registration", unexpected_registration)
    with pytest.raises(ValueError, match="exceeds the requested byte limit"):
        factory(host)
    assert not (tmp_path / "TagDataAcquisition").exists()
    assert not settings.exists()
