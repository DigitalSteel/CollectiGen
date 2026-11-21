"""Global history enrollment uses synthetic profile declarations, never live data."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from core.settings import AppSettings
from core.history_configuration import stage_binding as stage_image, validate_configuration as validate_image
from core.structured_history_configuration import (
    StructuredHistoryConfigurationService, authority_signature, configuration,
    stage_binding, structured_history_roots, validate_configuration,
)


def rig(tmp_path, *, domains=("collections",)):
    path = tmp_path / "profile" / "settings.json"
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    zone = tmp_path / "private"
    value = stage_binding(settings, {}, path, zone, zone / "global", domains=domains, private_local=True)
    return settings, path, zone, value


def save_enrollment(settings, path, value):
    settings.save(path)
    settings.update_structured_history_storage(value, expected={},
        expected_authority=authority_signature(settings, path), path=path)


def test_default_off_and_explicit_staging_never_inspect_sources(tmp_path):
    settings = AppSettings(); path = tmp_path / "profile" / "settings.json"
    with patch.object(Path, "stat", side_effect=AssertionError("no metadata")), \
         patch.object(Path, "resolve", side_effect=AssertionError("no resolve")), \
         patch.object(Path, "open", side_effect=AssertionError("no contents")):
        assert StructuredHistoryConfigurationService(settings, settings_path=path).resolve("collections").status == "not_configured"
        value = stage_binding(settings, {}, path, tmp_path / "private", tmp_path / "private" / "global",
            domains=("collections", "allowed_details"), private_local=True)
        settings.structured_history_storage = value
        service = StructuredHistoryConfigurationService(settings, settings_path=path)
        assert service.resolve("collections").status == "configured"
        assert service.resolve("allowed_details").status == "configured"
        assert service.resolve("credentials").status == "unsupported"
    assert not (tmp_path / "private").exists()


def test_domain_scope_is_explicit_and_disabled_roots_remain_protected(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    settings.structured_history_storage = value
    service = StructuredHistoryConfigurationService(settings, settings_path=path)
    selected = service.resolve("collections")
    assert selected.status == "configured"
    assert service.resolve("allowed_details").status == "not_configured"
    disabled = stage_binding(settings, value, path, zone, zone / "global", domains=("collections",), private_local=True, enabled=False)
    settings.structured_history_storage = disabled
    assert service.resolve("collections").status == "disabled"
    assert structured_history_roots(disabled) == (str(zone / "global").lower(),)
    with pytest.raises(ValueError, match="changed"):
        service.require_current(selected)


def test_scope_retains_read_domains_and_separates_write_admission(tmp_path):
    settings, path, zone, value = rig(tmp_path, domains=("collections", "allowed_details"))
    settings.structured_history_storage = value
    service = StructuredHistoryConfigurationService(settings, settings_path=path)
    before = service.resolve("collections").scope()
    reduced = stage_binding(settings, value, path, zone, zone / "global",
        domains=("allowed_details",), private_local=True)
    settings.structured_history_storage = reduced
    after = service.resolve("allowed_details").scope()
    assert before.key == after.key
    assert after.writable_domains == ("allowed_details",)
    assert dict(after.domain_versions) == {"collections": 1, "allowed_details": 1}
    assert "collections:collections" in after.authority_ids
    assert before.configuration_fingerprint != after.configuration_fingerprint
    with pytest.raises(ValueError):
        service.resolve("collections").scope()


def test_real_settings_guard_nested_store_access_and_stale_disk(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    save_enrollment(settings, path, value)
    service = StructuredHistoryConfigurationService(settings, settings_path=path)
    descriptor = service.resolve("collections")
    store = service.store(descriptor)
    with store.locked():
        assert store.pending() == ()
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["structured_history_storage"] = {}
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="unavailable or changed"):
        store.pending()


def test_folder_save_rejects_model_and_resize_overlap(tmp_path):
    from core.folder_locations import save_structured_history_folders
    from core.model_resource_registry import ModelResourceRegistry
    from unittest.mock import Mock
    settings, path, zone, value = rig(tmp_path)
    settings.save(path)
    registry = ModelResourceRegistry(tmp_path / "models.json")
    registry.snapshot = Mock(return_value=({"workspace": {"default_destination": str(zone / "global" / "models")}}, "token"))
    with pytest.raises(ValueError, match="separate"):
        save_structured_history_folders(settings, value, expected={},
            expected_authority=authority_signature(settings, path), registry=registry,
            resolution_path=tmp_path / "resize.json", settings_path=path)
    assert AppSettings.load(path).structured_history_storage == {}


def test_expanding_domain_coverage_keeps_binding_identity_and_unknown_fields(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    original = next(iter(value["bindings"].values()))
    value["future_note"] = {"preserve": True}
    original["future_binding_note"] = ["retain"]
    expanded = stage_binding(settings, value, path, zone, zone / "global",
        domains=("collections", "allowed_details"), private_local=True)
    current = next(iter(expanded["bindings"].values()))
    assert current["binding_id"] == original["binding_id"]
    assert current["generation"] == original["generation"]
    assert expanded["future_note"] == {"preserve": True}
    assert current["future_binding_note"] == ["retain"]
    reduced = stage_binding(settings, expanded, path, zone, zone / "global", domains=("allowed_details",), private_local=True)
    assert not next(iter(reduced["bindings"].values()))["domains"]["collections"]["enabled"]


def test_storage_and_profile_relocation_retire_without_adopting_or_moving(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    first = next(iter(value["bindings"].values()))
    changed = stage_binding(settings, value, path, zone, zone / "second", domains=("collections",), private_local=True)
    second = next(row for row in changed["bindings"].values() if not row["retired"])
    assert second["profile_authority_id"] == first["profile_authority_id"]
    assert second["generation"] == first["generation"] + 1
    assert changed["bindings"][first["binding_id"]]["retired"]
    with pytest.raises(ValueError, match="Retained"):
        stage_binding(settings, changed, path, zone, zone / "global", domains=("collections",), private_local=True)
    elsewhere = tmp_path / "other-profile" / "settings.json"
    settings.structured_history_storage = changed
    assert StructuredHistoryConfigurationService(settings, settings_path=elsewhere).resolve("collections").status == "needs_review"
    relocated = stage_binding(settings, changed, elsewhere, zone, zone / "third", domains=("collections",), private_local=True)
    third = next(row for row in relocated["bindings"].values() if not row["retired"])
    assert third["profile_authority_id"] != second["profile_authority_id"]
    assert not zone.exists()


@pytest.mark.parametrize("fault", ["schema", "domain", "adapter", "relative", "network", "profile", "source", "outside", "drive", "consent"])
def test_unsafe_or_unknown_configuration_holds_before_io(tmp_path, fault):
    settings, path, zone, value = rig(tmp_path)
    item = next(iter(value["bindings"].values())); zone_item = value["zones"][item["zone_id"]]
    if fault == "schema": value["schema_version"] = 999
    elif fault == "domain": item["domains"]["unknown"] = item["domains"].pop("collections")
    elif fault == "adapter": item["domains"]["collections"]["adapter_version"] = 999
    elif fault == "relative": item["history_root"] = "relative"
    elif fault == "network": zone_item["zone_root"] = r"\\server\private"; item["history_root"] = r"\\server\private\global"
    elif fault == "profile": zone_item["zone_root"] = str(path.parent); item["history_root"] = str(path.parent / "global")
    elif fault == "source": zone_item["zone_root"] = settings.ingest_directory; item["history_root"] = str(Path(settings.ingest_directory) / "global")
    elif fault == "outside": item["history_root"] = str(tmp_path / "outside")
    elif fault == "drive": zone_item["zone_root"] = str(zone.anchor)
    else: zone_item["role"] = "unclassified"
    settings.structured_history_storage = deepcopy(value)
    with patch.object(Path, "stat", side_effect=AssertionError("no IO")):
        result = StructuredHistoryConfigurationService(settings, settings_path=path).resolve("collections")
        assert result.status == "needs_review", result
    assert settings.structured_history_storage == value


def test_reusing_private_zone_requires_separate_image_and_global_stores(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    settings.history_storage = stage_image(settings, {}, "ingest", zone, zone / "images", private_local=True)
    assert validate_configuration(value, settings, settings_path=path) == value
    settings.structured_history_storage = value
    with pytest.raises(ValueError, match="separate"):
        stage_image(settings, settings.history_storage, "ingest", zone, zone / "global" / "images", private_local=True)
    with pytest.raises(ValueError, match="separate"):
        stage_binding(settings, {}, path, zone, zone / "images" / "global", domains=("collections",), private_local=True)
    assert validate_image(settings.history_storage, settings) == settings.history_storage


def test_known_sync_declaration_is_rejected_without_inspection(tmp_path, monkeypatch):
    settings, path, zone, value = rig(tmp_path)
    monkeypatch.setenv("OneDrive", str(zone))
    with patch.object(Path, "stat", side_effect=AssertionError("no IO")):
        with pytest.raises(ValueError, match="synchronized"):
            validate_configuration(value, settings, settings_path=path)


def test_enrollment_patch_preserves_newer_unrelated_preferences_and_stale_save_keeps_enrollment(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    settings.save(path)
    stale = AppSettings.load(path)
    other = AppSettings.load(path); other._extra["future-preference"] = {"keep": [1, None]}; other.save(path)
    settings.update_structured_history_storage(value, expected={}, expected_authority=authority_signature(settings, path), path=path)
    assert json.loads(path.read_bytes())["future-preference"] == {"keep": [1, None]}
    stale.window_geometry = "unrelated draft"
    stale.save(path)
    current = json.loads(path.read_bytes())
    assert current["structured_history_storage"] == value
    assert current["window_geometry"] == "unrelated draft"
    assert stale.structured_history_storage == value


@pytest.mark.parametrize("change", ["binding", "roles", "image_history", "future"])
def test_stale_enrollment_patch_never_overwrites_new_authority(tmp_path, change):
    settings, path, zone, value = rig(tmp_path)
    save_enrollment(settings, path, value)
    expected = deepcopy(value); signature = authority_signature(settings, path)
    raw = json.loads(path.read_bytes())
    if change == "binding": next(iter(raw["structured_history_storage"]["bindings"].values()))["enabled"] = False
    elif change == "roles": raw["recycle_directory"] = str(tmp_path / "new-recycle")
    elif change == "image_history": raw["history_storage"] = {"schema_version": 999}
    else: raw["structured_history_storage"]["schema_version"] = 999
    path.write_text(json.dumps(raw), encoding="utf-8"); before = path.read_bytes()
    with pytest.raises(ValueError):
        settings.update_structured_history_storage(value, expected=expected, expected_authority=signature, path=path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", ["disable", "domain", "missing", "invalid", "authority"])
def test_guard_rechecks_disk_and_releases_settings_lock(tmp_path, change):
    settings, path, zone, value = rig(tmp_path)
    save_enrollment(settings, path, value)
    service = StructuredHistoryConfigurationService(settings, settings_path=path)
    selected = service.resolve("collections")
    with service.write_guard(selected): pass
    before = path.read_bytes(); raw = json.loads(before)
    binding = next(iter(raw["structured_history_storage"]["bindings"].values()))
    if change == "disable": binding["enabled"] = False
    elif change == "domain": binding["domains"]["collections"]["enabled"] = False
    elif change == "authority": binding["domains"]["collections"]["authorities"]["collections"] = str(tmp_path / "changed.json")
    if change == "missing": path.unlink()
    elif change == "invalid": path.write_bytes(b"not settings")
    else: path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="unavailable or changed"):
        with service.write_guard(selected): pytest.fail("changed authority admitted")
    path.write_bytes(before)
    with service.write_guard(selected): pass


def test_ordinary_settings_cannot_reassign_retained_global_store(tmp_path):
    settings, path, zone, value = rig(tmp_path)
    save_enrollment(settings, path, value)
    before = path.read_bytes()
    settings.recycle_directory = str(zone / "global")
    with pytest.raises(ValueError, match="separate"):
        settings.save(path)
    assert path.read_bytes() == before


def test_unknown_future_global_configuration_is_preserved_by_ordinary_save(tmp_path):
    path = tmp_path / "profile" / "settings.json"
    settings = AppSettings(); settings.save(path)
    raw = json.loads(path.read_bytes()); raw["structured_history_storage"] = {"schema_version": 900, "future": "untouched"}
    path.write_text(json.dumps(raw), encoding="utf-8")
    loaded = AppSettings.load(path); loaded.window_geometry = "new position"; loaded.save(path)
    assert json.loads(path.read_bytes())["structured_history_storage"] == raw["structured_history_storage"]
