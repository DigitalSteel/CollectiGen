from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from core import (
    AppSettings,LIBRARY_NAMING_IMAGE_HASH,LIBRARY_NAMING_KEEP,
    LibraryPrivacyPolicy,LibraryProfile,LibraryProfileRegistry,LibraryRole,
)


def _history_settings(tmp_path):
    from core.history_configuration import stage_binding, source_signature
    path = tmp_path / "settings.json"
    settings = AppSettings(ingest_directory=str(tmp_path / "incoming"))
    settings.save(path)
    value = stage_binding(settings, {}, "ingest", str(tmp_path / "private"), str(tmp_path / "private" / "history"), private_local=True)
    return path, settings, value, source_signature(settings)


def test_history_patch_preserves_newer_unrelated_preferences_and_unknown_fields(tmp_path):
    path, settings, value, signature = _history_settings(tmp_path)
    current = json.loads(path.read_text(encoding="utf-8"))
    current.update(theme="light", future_settings={"keep": [1, 2]})
    path.write_text(json.dumps(current), encoding="utf-8")
    settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)
    after = json.loads(path.read_text(encoding="utf-8"))
    assert after == dict(current, history_storage=value)
    assert settings.history_storage == value


def test_stale_ordinary_save_carries_latest_history_and_history_editor_rejects_stale(tmp_path):
    path, settings, value, signature = _history_settings(tmp_path)
    stale = AppSettings.load(path)
    settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)
    stale.theme = "light"
    stale.save(path)
    assert stale.history_storage == value
    assert AppSettings.load(path).history_storage == value
    with pytest.raises(ValueError, match="changed elsewhere"):
        settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)


@pytest.mark.parametrize("change", ["source", "history"])
def test_history_patch_rejects_disk_authority_change_without_writes(tmp_path, change):
    path, settings, value, signature = _history_settings(tmp_path)
    current = json.loads(path.read_text(encoding="utf-8"))
    if change == "source": current["ingest_directory"] = str(tmp_path / "other")
    else: current["history_storage"] = value
    before = json.dumps(current).encode()
    path.write_bytes(before)
    with pytest.raises(ValueError, match="changed elsewhere"):
        settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)
    assert path.read_bytes() == before
    assert settings.history_storage == {}


def test_future_history_round_trips_preferences_but_holds_folder_and_history_edits(tmp_path):
    path, settings, value, signature = _history_settings(tmp_path)
    current = json.loads(path.read_text(encoding="utf-8"))
    future = {"schema_version": 99, "opaque": ["preserve"]}
    current["history_storage"] = future
    path.write_text(json.dumps(current), encoding="utf-8")
    settings = AppSettings.load(path)
    settings.theme = "light"
    settings.save(path)
    assert AppSettings.load(path).history_storage == future
    with pytest.raises(ValueError, match="unsupported"):
        settings.update_history_storage(value, expected=future, expected_sources=signature, path=path)
    settings.ingest_directory = str(tmp_path / "new-source")
    with pytest.raises(ValueError, match="unsupported"):
        settings.save(path)
    assert AppSettings.load(path).ingest_directory == current["ingest_directory"]


@pytest.mark.parametrize("role", ["ingest_directory", "ai_models_directory", "library"])
def test_ordinary_settings_cannot_assign_retained_history_to_another_role(tmp_path, role):
    path, settings, value, signature = _history_settings(tmp_path)
    settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)
    target = str(tmp_path / "private" / "history" / "child")
    if role == "library": settings.working_directory = target
    else: setattr(settings, role, target)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="retained"):
        settings.save(path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("initial", [True, False])
@pytest.mark.parametrize("failure", ["before-publication", "readback", "third-state"])
def test_settings_publisher_preserves_original_or_detected_third_state(tmp_path, monkeypatch, initial, failure):
    from core.settings import SettingsRecoveryRequiredError
    path = tmp_path / "settings.json"
    settings = AppSettings()
    if initial: settings.save(path)
    prior = path.read_bytes() if initial else None
    settings.theme = "light"
    third = b'{"theme":"external", "evidence":"retain exact bytes"}'
    original_replace, original_read = Path.replace, Path.read_text
    def replace(source, destination):
        if source == path.with_suffix(".json.tmp") and failure == "before-publication":
            raise OSError("publication blocked")
        return original_replace(source, destination)
    def read(target, *args, **kwargs):
        if target == path:
            if failure == "third-state": target.write_bytes(third)
            raise OSError("readback unavailable")
        return original_read(target, *args, **kwargs)
    monkeypatch.setattr(Path, "replace", replace)
    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(SettingsRecoveryRequiredError if failure == "third-state" else OSError):
        settings.save(path)
    assert (path.read_bytes() if path.exists() else None) == (third if failure == "third-state" else prior)
    if initial:
        assert prior in [item.read_bytes() for item in (tmp_path / "settings-history").glob("*.json")]


def test_history_publication_failure_retains_memory_and_external_state(tmp_path, monkeypatch):
    from core.settings import SettingsRecoveryRequiredError
    path, settings, value, signature = _history_settings(tmp_path)
    previous = path.read_bytes()
    third = b'{"history_storage":{"schema_version":999},"external":"new"}'
    original = Path.read_text
    def read(target, *args, **kwargs):
        if target == path:
            target.write_bytes(third)
            return third.decode()
        return original(target, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(SettingsRecoveryRequiredError, match="recovery is required"):
        settings.update_history_storage(value, expected={}, expected_sources=signature, path=path)
    assert path.read_bytes() == third
    assert settings.history_storage == {}
    assert previous in [item.read_bytes() for item in (tmp_path / "settings-history").glob("*.json")]


def test_legacy_working_folder_becomes_stable_local_only_profile(tmp_path):
    library=tmp_path/"legacy-library"
    settings_path=tmp_path/"settings.json"
    settings_path.write_text(
        json.dumps({"working_directory":str(library)}),encoding="utf-8",
    )

    first=AppSettings.load(settings_path)
    profile=first.library_registry().profiles[0]
    assert profile.root==str(library)
    assert profile.role==LibraryRole.LOCAL_ONLY.value
    assert first.active_library_id==profile.stable_id
    assert first.working_directory==str(library)

    first.save(settings_path)
    second=AppSettings.load(settings_path)
    assert second.active_library_id==profile.stable_id
    assert second.library_registry().profiles==(profile,)


def test_named_library_round_trip_preserves_unknown_profile_fields(tmp_path):
    root=tmp_path/"shared"
    payload={
        "schema_version":1,
        "stable_id":"library-shared",
        "name":"Studio NAS",
        "root":str(root),
        "role":"network_shared",
        "future_availability_policy":{"exact":True},
    }
    path=tmp_path/"settings.json"
    path.write_text(json.dumps({
        "working_directory":str(root),
        "active_library_id":"library-shared",
        "library_profiles":[payload],
    }),encoding="utf-8")

    settings=AppSettings.load(path)
    settings.save(path)
    saved=json.loads(path.read_text(encoding="utf-8"))
    assert saved["library_profiles"][0]["future_availability_policy"]=={"exact":True}
    assert saved["active_library_id"]=="library-shared"


def test_library_review_requirement_is_conservative_and_round_trips(tmp_path):
    original=LibraryProfile.create(
        "Cloud",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
    )
    assert original.require_reviewed_image_knowledge

    configured=original.with_reviewed_image_knowledge_required(False)
    restored=LibraryProfile.from_dict(configured.to_dict())

    assert not restored.require_reviewed_image_knowledge
    assert restored.stable_id==original.stable_id


def test_library_move_naming_policy_round_trips_and_unknown_values_fail_to_keep(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(library_move_naming_policy=LIBRARY_NAMING_IMAGE_HASH)
    settings.save(path)
    assert AppSettings.load(path).library_move_naming_policy==LIBRARY_NAMING_IMAGE_HASH

    payload=json.loads(path.read_text(encoding="utf-8"))
    payload["library_move_naming_policy"]="future-unsafe-policy"
    path.write_text(json.dumps(payload),encoding="utf-8")
    assert AppSettings.load(path).library_move_naming_policy==LIBRARY_NAMING_KEEP


def test_registry_rejects_duplicate_and_overlapping_active_roots(tmp_path):
    first=LibraryProfile.create("Primary",tmp_path/"library",LibraryRole.LOCAL_ONLY)
    registry=LibraryProfileRegistry((first,))

    duplicate=LibraryProfile.create("Another",tmp_path/"library",LibraryRole.NETWORK_SHARED)
    codes={issue.code for issue in registry.validate(duplicate)}
    assert "duplicate_root" in codes

    nested=LibraryProfile.create("Nested",tmp_path/"library"/"child",LibraryRole.LOCAL_ONLY)
    codes={issue.code for issue in registry.validate(nested)}
    assert "overlapping_root" in codes
    with pytest.raises(ValueError,match="overlaps"):
        registry.add(nested)
    assert registry.profile_for_path(tmp_path/"library"/"image.png")==first
    assert registry.profile_for_path(tmp_path) is None


def test_active_profile_keeps_legacy_working_fields_compatible(tmp_path):
    local=LibraryProfile.create("Private",tmp_path/"private",LibraryRole.LOCAL_ONLY)
    shared=LibraryProfile.create("Team",tmp_path/"team",LibraryRole.NETWORK_SHARED)
    registry=LibraryProfileRegistry((local,shared))
    settings=AppSettings()

    settings.set_library_registry(registry,active_library_id=shared.stable_id)
    assert settings.active_library_id==shared.stable_id
    assert settings.working_directory==shared.root
    assert settings.dataset_directory==shared.root
    assert settings.recent_directories[0]==shared.root


def test_direct_library_picker_reuses_profiles_and_rejects_nested_roots(tmp_path):
    settings=AppSettings()
    first=settings.select_library_root(tmp_path/"library",preferred_name="Private")
    assert first.role==LibraryRole.LOCAL_ONLY.value
    assert settings.select_library_root(tmp_path/"library").stable_id==first.stable_id
    assert len(settings.library_registry().profiles)==1

    with pytest.raises(ValueError,match="overlaps"):
        settings.select_library_root(tmp_path/"library"/"nested")
    assert settings.active_library_id==first.stable_id


def test_local_only_content_is_denied_to_network_until_exact_boundary_action(tmp_path):
    local=LibraryProfile.create("Private",tmp_path/"private",LibraryRole.LOCAL_ONLY)
    shared=LibraryProfile.create("Team",tmp_path/"team",LibraryRole.NETWORK_SHARED)
    future=LibraryProfile.create("Future",tmp_path/"future","future_remote_role")

    assert not LibraryPrivacyPolicy.permits_derived_network_content(local)
    with pytest.raises(PermissionError,match="Local Only"):
        LibraryPrivacyPolicy.require_derived_network_content(local)
    assert LibraryPrivacyPolicy.permits_derived_network_content(shared)
    assert not LibraryPrivacyPolicy.permits_derived_network_content(future)
    registry=LibraryProfileRegistry((local,shared))
    assert not LibraryPrivacyPolicy.permits_path_network_content(
        registry,tmp_path/"private"/"image.png",
    )
    assert LibraryPrivacyPolicy.permits_path_network_content(
        registry,tmp_path/"team"/"image.png",
    )
    assert not LibraryPrivacyPolicy.permits_path_network_content(
        registry,tmp_path/"unclassified"/"image.png",
    )
    with pytest.raises(PermissionError,match="not inside"):
        LibraryPrivacyPolicy.require_path_network_content(
            registry,tmp_path/"unclassified"/"image.png",
        )

    crossing=LibraryPrivacyPolicy.movement(local,shared)
    assert crossing.blocked_by_default
    assert crossing.requires_explicit_confirmation
    staying=LibraryPrivacyPolicy.movement(local,local)
    assert not staying.blocked_by_default
    assert not staying.requires_explicit_confirmation


def test_non_local_library_roles_require_verified_copy_even_on_one_volume(tmp_path):
    local=LibraryProfile.create("Local",tmp_path/"local",LibraryRole.LOCAL_ONLY)
    network=LibraryProfile.create("Network",tmp_path/"network",LibraryRole.NETWORK_SHARED)
    cloud=LibraryProfile.create("Cloud",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED)
    removable=LibraryProfile.create(
        "Archive",tmp_path/"archive",LibraryRole.REMOVABLE_ARCHIVE,
    )
    future=LibraryProfile.create("Future",tmp_path/"future","future_remote_role")

    assert not LibraryPrivacyPolicy.requires_verified_copy(local,local)
    assert not LibraryPrivacyPolicy.requires_verified_copy(None,local)
    for remote in (network,cloud,removable,future):
        assert LibraryPrivacyPolicy.requires_verified_copy(local,remote)
        assert LibraryPrivacyPolicy.requires_verified_copy(remote,local)
