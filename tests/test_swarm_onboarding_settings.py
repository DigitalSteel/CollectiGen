"""Appearance imports patch only reviewed fields with canonical recovery."""
from copy import deepcopy
import json
import pytest

from core.settings import AppSettings
from core.swarm_onboarding_receipts import digest


def marker(theme="dark", before="system"):
    return {"schema_version": 1, "operation_id": digest("op"), "source_digest": digest("source"),
        "account_fingerprint": digest("account"), "category": "appearance", "destination": "ui_theme", "before": before, "after": theme}


def test_appearance_patch_preserves_pending_and_disk_fields_and_reopens(tmp_path):
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    settings.show_tooltips = False  # unsaved draft must stay unsaved
    raw = json.loads(path.read_bytes()); raw["future_setting"] = {"kept": 1}
    path.write_text(json.dumps(raw), encoding="utf-8")
    expected = settings.appearance_import_snapshot(path)
    result = settings.import_appearance("dark", expected=expected, marker=marker(), path=path)
    assert settings.ui_theme == "dark" and not settings.show_tooltips
    reopened = AppSettings.load(path)
    assert reopened.ui_theme == "dark" and reopened.show_tooltips
    assert json.loads(path.read_bytes())["future_setting"] == {"kept": 1}
    assert result["imports"] == [marker()]
    before = path.read_bytes()
    with pytest.raises(ValueError): settings.import_appearance("dark", expected=result, marker=marker(), path=path)
    assert path.read_bytes() == before


def test_appearance_stale_memory_disk_and_publication_failure_preserve_state(tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    expected = settings.appearance_import_snapshot(path)
    settings.ui_theme = "light"
    with pytest.raises(ValueError, match="editor"): settings.import_appearance("dark", expected=expected, marker=marker(), path=path)
    settings.ui_theme = "system"
    other = AppSettings.load(path); other.ui_theme = "midnight"; other.save(path)
    with pytest.raises(ValueError, match="disk"): settings.import_appearance("dark", expected=expected, marker=marker(), path=path)
    settings = AppSettings.load(path); expected = settings.appearance_import_snapshot(path)
    before = path.read_bytes(), deepcopy(settings._extra)
    monkeypatch.setattr(settings, "_save_locked", lambda *a, **kw: (_ for _ in ()).throw(OSError("synthetic fault")))
    with pytest.raises(OSError): settings.import_appearance("dark", expected=expected, marker=marker(before="midnight"), path=path)
    assert settings.ui_theme == "midnight" and (path.read_bytes(), settings._extra) == before


def test_first_appearance_save_uses_clean_defaults_and_stale_save_retains_markers(tmp_path):
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.show_tooltips = False
    settings.import_appearance("dark", expected=settings.appearance_import_snapshot(path), marker=marker(), path=path)
    assert AppSettings.load(path).show_tooltips
    stale = AppSettings()
    stale.save(path)
    assert json.loads(path.read_bytes())["swarm_appearance_imports"] == [marker()]


def test_future_marker_and_secret_like_destination_rejected(tmp_path):
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    before = path.read_bytes()
    with pytest.raises(ValueError):
        settings.import_appearance("custom", expected=settings.appearance_import_snapshot(path), marker=marker(), path=path)
    payload = json.loads(before); payload["swarm_appearance_imports"] = [{**marker(), "schema_version": 2}]
    path.write_text(json.dumps(payload), encoding="utf-8")
    changed = path.read_bytes()
    with pytest.raises(ValueError): settings.appearance_import_snapshot(path)
    assert path.read_bytes() == changed


def test_appearance_marker_cannot_rebind_destination_category_or_before(tmp_path):
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    expected = settings.appearance_import_snapshot(path); before = path.read_bytes()
    other_category = {**marker(), "category": "favorites", "destination": "sha256:" + "0" * 64, "before": None, "after": True}
    for invalid in ({**marker(), "destination": "other"}, marker(before="light"), other_category):
        with pytest.raises(ValueError): settings.import_appearance("dark", expected=expected, marker=invalid, path=path)
        assert path.read_bytes() == before and settings.ui_theme == "system"


def test_appearance_reread_bounds_post_snapshot_external_growth(tmp_path, monkeypatch):
    from core.history_configuration import MAX_SETTINGS_BYTES
    path = tmp_path / "settings.json"
    settings = AppSettings(); settings.save(path)
    expected = settings.appearance_import_snapshot(path)
    snapshot = settings.appearance_import_snapshot
    def grow(selected):
        result = snapshot(selected)
        path.write_bytes(b" " * (MAX_SETTINGS_BYTES + 1))
        return result
    monkeypatch.setattr(settings, "appearance_import_snapshot", grow)
    with pytest.raises(ValueError, match="size limit"):
        settings.import_appearance("dark", expected=expected, marker=marker(), path=path)
    assert settings.ui_theme == "system" and path.stat().st_size == MAX_SETTINGS_BYTES + 1
