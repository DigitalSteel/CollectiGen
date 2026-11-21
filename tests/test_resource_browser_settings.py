"""Saved browser presentation uses the canonical settings transaction."""
from copy import deepcopy
import json

import pytest

from core.settings import AppSettings


def test_browser_preference_patch_preserves_other_editors_and_reopens(tmp_path):
    path = tmp_path / "settings.json"
    first = AppSettings()
    first.save(path)
    stale = AppSettings.load(path)
    first.show_tooltips = False
    first.save(path)
    saved = stale.update_resource_browser_view("models", {"mode": "details", "density": 4},
        expected={}, path=path)
    restored = AppSettings.load(path)
    assert not restored.show_tooltips
    assert restored.resource_browser_views == saved
    assert saved["views"]["models"]["mode"] == "details"
    # An unrelated old settings editor cannot erase newly saved browser choices.
    first.ui_theme = "light"
    first.save(path)
    assert AppSettings.load(path).resource_browser_views == saved
    assert first.resource_browser_views == saved


def test_browser_stale_and_future_preferences_hold_without_writes(tmp_path):
    path = tmp_path / "settings.json"
    first = AppSettings()
    first.save(path)
    stale = AppSettings.load(path)
    first.update_resource_browser_view("models", {"mode": "thumbnails"}, expected={}, path=path)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="changed elsewhere"):
        stale.update_resource_browser_view("models", {"density": 1}, expected={}, path=path)
    assert path.read_bytes() == before and stale.resource_browser_views == {}
    payload = json.loads(before)
    future = {"schema_version": 99, "views": {"models": {"future": True}}}
    payload["resource_browser_views"] = future
    path.write_text(json.dumps(payload), encoding="utf-8")
    loaded = AppSettings.load(path)
    assert loaded.resource_browser_views == future
    before = path.read_bytes()
    with pytest.raises(ValueError):
        loaded.update_resource_browser_view("models", {"mode": "cards"}, expected=deepcopy(future), path=path)
    assert path.read_bytes() == before and loaded.resource_browser_views == future


def test_first_browser_preference_save_and_failed_publication(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    settings = AppSettings()
    settings.update_resource_browser_view("models", {"reverse": True}, expected={}, path=path)
    assert AppSettings.load(path).resource_browser_views["views"]["models"]["reverse"]
    previous = deepcopy(settings.resource_browser_views)
    before = path.read_bytes()
    def fail(*args, **kwargs):
        raise OSError("Synthetic publication failure")
    monkeypatch.setattr(settings, "_save_locked", fail)
    with pytest.raises(OSError):
        settings.update_resource_browser_view("models", {"mode": "list"}, expected=previous, path=path)
    assert settings.resource_browser_views == previous and path.read_bytes() == before
    new = AppSettings()
    monkeypatch.setattr(new, "_save_locked", fail)
    with pytest.raises(OSError):
        new.update_resource_browser_view("models", {"mode": "list"}, expected={}, path=tmp_path / "new.json")
    assert new.resource_browser_views == {}
