from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest
import json

from core.history_configuration import (HistoryConfigurationService, configuration,
    history_roots, stage_binding, validate_configuration, sources, check_storage)
from core.settings import AppSettings


def configured(tmp_path, *, role="local_only"):
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"), library_profiles=[{
        "schema_version": 1, "stable_id": "studio", "name": "Studio",
        "root": str(tmp_path / "source"), "role": role}])
    settings.history_storage = stage_binding(settings, {}, "library:studio",
        str(tmp_path / "private"), str(tmp_path / "private" / "studio"), private_local=True)
    return settings


@pytest.mark.parametrize("role", ["local_only", "network_shared", "cloud_synced", "removable_archive"])
def test_explicit_sources_resolve_without_any_source_io(tmp_path, role):
    settings = configured(tmp_path, role=role)
    with patch.object(Path, "stat", side_effect=AssertionError("no metadata IO")), patch.object(Path, "resolve", side_effect=AssertionError("no resolve")), patch.object(Path, "open", side_effect=AssertionError("no content IO")):
        service = HistoryConfigurationService(settings)
        result = service.resolve(path=tmp_path / "source" / "image.png")
        assert result.status == "configured", result.reason
        assert service.require_current(result, path=tmp_path / "source" / "image.png") == result
        assert service.resolve(path=tmp_path / "unknown" / "image.png").status == "not_configured"
    assert not (tmp_path / "private").exists()


def test_scope_uses_exact_source_authority_and_private_storage(tmp_path):
    settings = configured(tmp_path)
    service = HistoryConfigurationService(settings)
    descriptor = service.resolve(source_key="library:studio")
    scope = service.require_current(descriptor, source_key="library:studio").scope()
    assert scope.source_zone_root == tmp_path / "source"
    assert scope.zone_root == tmp_path / "private"
    assert scope.history_root == tmp_path / "private" / "studio"


def test_rename_keeps_binding_root_or_role_change_holds_it(tmp_path):
    settings = configured(tmp_path)
    service = HistoryConfigurationService(settings)
    first = service.resolve(source_key="library:studio")
    settings.library_profiles[0]["name"] = "Renamed"
    assert service.resolve(source_key="library:studio") == first
    settings.library_profiles[0]["role"] = "cloud_synced"
    assert service.resolve(source_key="library:studio").status == "needs_review"
    with pytest.raises(ValueError, match="changed"):
        service.require_current(first, source_key="library:studio")
    settings.library_profiles[0]["role"] = "local_only"
    settings.library_profiles[0]["root"] = str(tmp_path / "moved")
    assert service.resolve(source_key="library:studio").status == "needs_review"


def test_changed_source_can_be_disabled_without_rebinding_its_retained_store(tmp_path):
    settings = configured(tmp_path)
    settings.library_profiles[0]["role"] = "cloud_synced"
    value = stage_binding(settings, settings.history_storage, "library:studio", str(tmp_path / "private"), str(tmp_path / "private" / "studio"), private_local=True, enabled=False)
    assert len(value["bindings"]) == 1
    assert not next(iter(value["bindings"].values()))["enabled"]
    assert next(iter(value["bindings"].values()))["source_role"] == "local_only"


def test_ingest_is_explicit_stable_and_not_arbitrary_unclassified_enrollment(tmp_path):
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    assert HistoryConfigurationService(settings).resolve(path=tmp_path / "incoming" / "a.png").status == "not_configured"
    value = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "incoming"), private_local=True)
    settings.history_storage = value
    binding = next(iter(value["bindings"].values()))
    assert binding["source_role"] == "unclassified"
    assert binding["library_id"].startswith("ingest:")
    disabled = stage_binding(settings, value, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "incoming"), private_local=True, enabled=False)
    assert next(iter(disabled["bindings"].values()))["library_id"] == binding["library_id"]
    settings.history_storage = disabled
    assert HistoryConfigurationService(settings).resolve(source_key="ingest").status == "disabled"
    with pytest.raises(ValueError):
        stage_binding(settings, value, "arbitrary", str(tmp_path / "private"), str(tmp_path / "private" / "other"), private_local=True)


def test_changing_store_retires_old_without_reusing_or_deleting(tmp_path):
    settings = configured(tmp_path)
    original = deepcopy(settings.history_storage)
    old = tmp_path / "private" / "studio"
    changed = stage_binding(settings, original, "library:studio", str(tmp_path / "private"), str(tmp_path / "private" / "second"), private_local=True)
    assert len(changed["bindings"]) == 2
    assert str(old) in history_roots(changed)
    assert sum(row["retired"] and not row["enabled"] for row in changed["bindings"].values()) == 1
    with pytest.raises(ValueError, match="retained stores"):
        stage_binding(settings, changed, "library:studio", str(tmp_path / "private"), str(old), private_local=True)
    assert settings.history_storage == original
    assert not old.exists()


@pytest.mark.parametrize("kind", ["future", "unknown-role", "relative", "network", "source-overlap", "outside-zone", "traversal", "drive-zone"])
def test_unsupported_or_unsafe_configuration_is_held_before_io(tmp_path, kind):
    settings = configured(tmp_path)
    value = settings.history_storage
    zone = next(iter(value["zones"].values()))
    binding = next(iter(value["bindings"].values()))
    if kind == "future": value["schema_version"] = 999
    elif kind == "unknown-role": zone["role"] = "synced"
    elif kind == "relative": binding["history_root"] = "relative"
    elif kind == "network": zone["zone_root"] = r"\\server\share\private"; binding["history_root"] = r"\\server\share\private\history"
    elif kind == "source-overlap": zone["zone_root"] = str(tmp_path / "source"); binding["history_root"] = str(tmp_path / "source" / "history")
    elif kind == "outside-zone": binding["history_root"] = str(tmp_path / "elsewhere")
    elif kind == "traversal": binding["history_root"] = str(tmp_path / "private" / ".." / "other")
    else: zone["zone_root"] = str(tmp_path.anchor)
    before = deepcopy(value)
    with patch.object(Path, "stat", side_effect=AssertionError("no IO")):
        assert HistoryConfigurationService(settings).resolve(source_key="library:studio").status == "needs_review"
    assert settings.history_storage == before


def test_unknown_fields_survive_and_explicit_designation_required(tmp_path):
    settings = configured(tmp_path)
    settings.history_storage["future"] = {"keep": [1, 2]}
    with pytest.raises(ValueError, match="designate"):
        stage_binding(settings, settings.history_storage, "library:studio", str(tmp_path / "private"), str(tmp_path / "private" / "studio"), private_local=False)
    assert configuration(settings.history_storage)["future"] == {"keep": [1, 2]}
    with pytest.raises(ValueError, match="separate"):
        validate_configuration(settings.history_storage, settings, extra_roots=(str(tmp_path / "private" / "studio" / "models"),))


def test_future_source_profile_is_preserved_and_not_eligible(tmp_path):
    settings = configured(tmp_path)
    settings.library_profiles[0].update(schema_version=999, future_profile={"retain": True})
    before = deepcopy(settings.library_profiles)
    assert HistoryConfigurationService(settings).resolve(source_key="library:studio").status == "needs_review"
    with pytest.raises(ValueError, match="supported source"):
        stage_binding(settings, settings.history_storage, "library:studio", str(tmp_path / "private"), str(tmp_path / "private" / "second"), private_local=True)
    assert settings.library_profiles == before


def test_mismatched_source_identity_cannot_admit_a_write(tmp_path):
    settings = configured(tmp_path)
    next(iter(settings.history_storage["bindings"].values()))["library_id"] = "different-library"
    assert HistoryConfigurationService(settings).resolve(source_key="library:studio").status == "needs_review"


def test_zone_containing_shared_source_is_not_a_private_storage_zone(tmp_path):
    settings = configured(tmp_path, role="cloud_synced")
    zone = next(iter(settings.history_storage["zones"].values()))
    zone["zone_root"] = str(tmp_path)
    with pytest.raises(ValueError, match="synchronized"):
        validate_configuration(settings.history_storage, settings)


@pytest.mark.parametrize("variable", ["OneDrive", "OneDriveCommercial", "OneDriveConsumer"])
def test_known_sync_zone_is_rejected_lexically_even_without_registered_cloud_library(tmp_path, monkeypatch, variable):
    settings = configured(tmp_path)
    monkeypatch.setenv(variable, str(tmp_path / "private"))
    with patch.object(Path, "stat", side_effect=AssertionError("must reject before IO")):
        with pytest.raises(ValueError, match="known synchronized"):
            validate_configuration(settings.history_storage, settings)


def test_storage_check_only_observes_explicit_storage_and_does_not_create(tmp_path, monkeypatch):
    from core import training_source_io
    checked = []
    monkeypatch.setattr(training_source_io, "_assert_unredirected", lambda path: checked.append(path))
    zone = tmp_path / "private"
    check_storage(zone, zone / "history")
    assert checked == [zone, zone / "history"]
    assert not zone.exists()
    monkeypatch.setattr(training_source_io, "_assert_unredirected", lambda path: (_ for _ in ()).throw(ValueError("redirected")))
    with pytest.raises(ValueError, match="redirected"):
        check_storage(zone, zone / "history")


@pytest.mark.parametrize("change", ["disabled", "root", "protected-role", "missing", "invalid", "future"])
def test_write_guard_checks_disk_authority_and_releases_lock(tmp_path, change):
    from core.history_configuration import source_signature
    settings = configured(tmp_path)
    value = deepcopy(settings.history_storage)
    settings.history_storage = {}
    path = tmp_path / "settings.json"
    settings.save(path)
    settings.update_history_storage(value, expected={}, expected_sources=source_signature(settings), path=path)
    service = HistoryConfigurationService(settings, settings_path=path)
    descriptor = service.resolve(source_key="library:studio")
    with service.write_guard(descriptor, source_key="library:studio") as admitted:
        assert admitted == descriptor
    raw = path.read_bytes()
    payload = json.loads(raw)
    if change == "disabled": next(iter(payload["history_storage"]["bindings"].values()))["enabled"] = False
    elif change == "root": payload["library_profiles"][0]["root"] = str(tmp_path / "new-source"); payload["working_directory"] = str(tmp_path / "new-source")
    elif change == "protected-role": payload["ai_models_directory"] = str(tmp_path / "other-models")
    elif change == "future": payload["history_storage"]["schema_version"] = 999
    if change == "missing": path.unlink()
    elif change == "invalid": path.write_bytes(b"invalid json")
    else: path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="authority is unavailable or changed"):
        with service.write_guard(descriptor, source_key="library:studio"):
            pytest.fail("stale context admitted")
    path.write_bytes(raw)
    with service.write_guard(descriptor, source_key="library:studio"):
        pass


def _hold_history_settings_lock(path, acquired, release):
    from core.settings import _settings_writer
    with _settings_writer(Path(path)):
        acquired.set()
        release.wait(15)


def test_settings_process_lock_serializes_history_and_ordinary_publishers(tmp_path):
    import multiprocessing
    path = tmp_path / "settings.json"
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    settings.save(path)
    before = path.read_bytes()
    context = multiprocessing.get_context("spawn")
    acquired, release = context.Event(), context.Event()
    process = context.Process(target=_hold_history_settings_lock, args=(str(path), acquired, release))
    process.start()
    try:
        assert acquired.wait(10), "child did not acquire settings lock"
        with pytest.raises(OSError):
            settings.save(path)
        from core.history_configuration import source_signature
        with pytest.raises(OSError):
            settings.update_history_storage({}, expected={}, expected_sources=source_signature(settings), path=path)
        assert path.read_bytes() == before
    finally:
        release.set()
        process.join(15)
        if process.is_alive(): process.terminate(); process.join()
    assert process.exitcode == 0
    settings.save(path)
