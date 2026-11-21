from unittest.mock import Mock

import pytest

from core.folder_locations import APP_FOLDERS, save_app_folders, save_version_folders
from core.resolution_workflow import load_resolution_settings, save_resolution_settings
from core.settings import AppSettings


def test_reverse_model_separation_includes_retired_fast_roots_before_io(tmp_path, monkeypatch):
    from core.model_storage_policy import prepare_policy_update
    from core.folder_locations import validate_model_folder_separation
    import core.model_workspace as module
    snapshot = {"resources": {}, "workspace": {"default_destination": str(tmp_path / "archive")}}
    snapshot = prepare_policy_update(snapshot, {"mode": "tiered", "fast_root": str(tmp_path / "old-fast"), "cache_limit_bytes": 1000})
    snapshot = prepare_policy_update(snapshot, {"fast_root": str(tmp_path / "new-fast")})
    guard = module._path
    touched = []
    def checked(path, roots=()):
        touched.append(str(path))
        return guard(path, roots)
    monkeypatch.setattr(module, "_path", checked)
    with pytest.raises(RuntimeError, match="protected"):
        validate_model_folder_separation({"ingest_directory": str(tmp_path / "old-fast" / "incoming")}, (),
            snapshot["workspace"], snapshot=snapshot)
    assert str(tmp_path / "old-fast") in touched


def test_history_destination_cannot_engulf_retired_fast_root(tmp_path, monkeypatch):
    from core.folder_locations import save_history_folders
    from core.history_configuration import stage_binding, source_signature
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_workspace import ModelWorkspace
    import core.history_configuration as history
    registry = ModelResourceRegistry(tmp_path / "registry.json")
    service = ModelWorkspace(registry)
    fast = tmp_path / "private" / "history" / "old-fast"
    service.save_destinations(str(tmp_path / "archive"), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"mode": "tiered", "fast_root": str(fast), "cache_limit_bytes": 1000})
    service.save_destinations(str(tmp_path / "archive"), {}, expected_registry=registry.snapshot()[1],
        storage_policy={"fast_root": str(tmp_path / "new-fast")})
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    path = tmp_path / "settings.json"
    settings.save(path)
    proposed = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True)
    check = Mock()
    monkeypatch.setattr(history, "check_storage", check)
    with pytest.raises(ValueError, match="separate"):
        save_history_folders(settings, proposed, expected={}, expected_sources=source_signature(settings),
            registry=registry, resolution_path=tmp_path / "resize.json", settings_path=path)
    check.assert_not_called()
    assert settings.history_storage == {}


def test_history_save_checks_roles_before_storage_metadata_and_retains_old_roots(tmp_path, monkeypatch):
    from core.folder_locations import save_history_folders, protected_roots
    from core.history_configuration import stage_binding, source_signature
    from core.model_resource_registry import ModelResourceRegistry
    from core.model_workspace import ModelWorkspace
    import core.history_configuration as history
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    path = tmp_path / "settings.json"
    settings.save(path)
    registry = ModelResourceRegistry(tmp_path / "models.json")
    token = registry.snapshot()[1]
    ModelWorkspace(registry).save_destinations(str(tmp_path / "private" / "history" / "models"), {}, expected_registry=token)
    value = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True)
    check = Mock()
    monkeypatch.setattr(history, "check_storage", check)
    with pytest.raises(ValueError, match="separate"):
        save_history_folders(settings, value, expected={}, expected_sources=source_signature(settings), registry=registry, resolution_path=tmp_path / "resize.json", settings_path=path)
    check.assert_not_called()
    assert settings.history_storage == {}
    registry = ModelResourceRegistry(tmp_path / "empty-models.json")
    save_history_folders(settings, value, expected={}, expected_sources=source_signature(settings), registry=registry, resolution_path=tmp_path / "resize.json", settings_path=path)
    check.assert_called_once()
    disabled = stage_binding(settings, value, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True, enabled=False)
    check.reset_mock()
    save_history_folders(settings, disabled, expected=value, expected_sources=source_signature(settings), registry=registry, resolution_path=tmp_path / "resize.json", settings_path=path)
    check.assert_not_called()
    assert str(tmp_path / "private" / "history") in protected_roots(settings)
    expected = {key: str(getattr(settings, key)) for key, _ in APP_FOLDERS}
    with pytest.raises(ValueError, match="retained"):
        save_app_folders(settings, {"ingest_directory": str(tmp_path / "private" / "history")}, expected=expected)


def test_resize_folder_change_preserves_evidence_and_revokes_only_changed_direction(tmp_path):
    path = tmp_path / "resolution.json"
    previous = load_resolution_settings(path)
    previous.update(automatic_upscale=True, automatic_downscale=True,
                    upscale_output_root=str(tmp_path / "up"), downscale_output_root=str(tmp_path / "down"),
                    future_field={"retained": [1, 2]}, ai_model_path="exact-model")
    save_resolution_settings(previous, path)
    saved = save_version_folders({"output_root": str(tmp_path / "manual"),
        "upscale_output_root": str(tmp_path / "new-up"), "downscale_output_root": previous["downscale_output_root"]},
        path=path, expected=previous)
    assert not saved["automatic_upscale"]
    assert saved["automatic_downscale"]
    assert saved["policy"] == previous["policy"]
    assert saved["future_field"] == previous["future_field"]
    assert saved["ai_model_path"] == "exact-model"
    assert not (tmp_path / "new-up").exists()
    with pytest.raises(ValueError, match="changed elsewhere"):
        save_version_folders({"output_root": str(tmp_path / "stale")}, path=path, expected=previous)
    assert load_resolution_settings(path) == saved


def test_resize_scope_rejected_before_touching_protected_path(tmp_path, monkeypatch):
    import core.folder_locations as module
    touch = Mock()
    monkeypatch.setattr(module, "_assert_unredirected", touch)
    with pytest.raises(ValueError, match="separate"):
        save_version_folders({"output_root": str(tmp_path / "library" / "versions")},
            path=tmp_path / "policy.json", roots=(tmp_path / "library",))
    touch.assert_not_called()
    assert not (tmp_path / "policy.json").exists()


def test_app_folders_rollback_and_stale_editor(tmp_path):
    settings = AppSettings(ai_models_directory=str(tmp_path / "models"))
    expected = {key: str(getattr(settings, key)) for key, _ in APP_FOLDERS}
    values = dict(expected, external_write_backup_directory=str(tmp_path / "backup"))
    settings.save = Mock(side_effect=OSError("disk full"))
    with pytest.raises(OSError, match="disk full"):
        save_app_folders(settings, values, expected=expected)
    assert settings.external_write_backup_directory == ""
    settings.save = Mock()
    settings.recycle_directory = str(tmp_path / "elsewhere")
    with pytest.raises(ValueError, match="changed elsewhere"):
        save_app_folders(settings, values, expected=expected)
    settings.save.assert_not_called()


def test_app_folders_preserve_backup_mode_and_reject_overlap(tmp_path):
    settings = AppSettings(ai_models_directory=str(tmp_path / "models"), external_write_backup_mode="always")
    settings.save = Mock()
    expected = {key: str(getattr(settings, key)) for key, _ in APP_FOLDERS}
    values = dict(expected, external_write_backup_directory=str(tmp_path / "backups"))
    save_app_folders(settings, values, expected=expected)
    assert settings.external_write_backup_mode == "always"
    assert settings.external_write_backup_directory == values["external_write_backup_directory"]
    assert not (tmp_path / "backups").exists()
    settings.save.reset_mock()
    with pytest.raises(ValueError):
        save_app_folders(settings, dict(values, recycle_directory=values["external_write_backup_directory"]), expected=values)
    settings.save.assert_not_called()
