"""EDIT-01: protected version/backup locations in Organizer Setup."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from core.external_write_policy import ExternalWritePolicy
from core.folder_locations import save_version_folders, validate_version_folders
from core.resolution_workflow import load_resolution_settings, save_resolution_settings
from core.settings import AppSettings
from qt_app.folder_locations import FolderLocationsWidget
from qt_app.pages import SetupPage
from qt_app.resolution_dialog import resolution_events


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def _settings(tmp_path, backup_directory=""):
    return AppSettings._from_payload(
        {
            "ui_theme": "dark",
            "ai_models_directory": str(tmp_path / "models"),
            "ingest_directory": str(tmp_path / "ingest"),
            "external_write_backup_directory": backup_directory,
        }
    )


def _dependency_service(tmp_path):
    return SimpleNamespace(
        wd_model_dir_for=lambda _key: tmp_path / "models",
        capability_profile="organizer-image",
        components=lambda **_kwargs: [],
        component_pack_available=lambda: False,
        recovered_optional_components=False,
        optional_cleanup_pending=False,
        recovered_removals=(),
        recovered_installs=(),
    )


def test_network_protected_version_and_backup_roots_are_refused(tmp_path):
    with pytest.raises(ValueError, match="machine-local"):
        validate_version_folders({"output_root": r"\\server\share\versions"})

    policy = ExternalWritePolicy("always", r"\\server\share\backups")
    issues = policy.backup_destination_issues(None)
    assert issues and "machine-local" in issues[0]


def test_refused_save_preserves_prior_resolution_policy(tmp_path):
    policy_path = tmp_path / "resolution_policy.json"
    good = tmp_path / "good-versions"
    good.mkdir()
    prior = {
        "schema_version": 1,
        "policy": {},
        "output_root": str(good),
        "upscale_output_root": "",
        "downscale_output_root": "",
    }
    save_resolution_settings(prior, policy_path)
    before = policy_path.read_bytes()

    with pytest.raises(ValueError, match="machine-local"):
        save_version_folders(
            {"output_root": r"\\server\share\versions"},
            path=policy_path,
            expected=prior,
        )

    assert policy_path.read_bytes() == before
    assert load_resolution_settings(policy_path)["output_root"] == str(good)


def test_setup_exposes_protected_backup_and_version_locations(app, tmp_path):
    backup = tmp_path / "protected-backups"
    backup.mkdir()
    settings = _settings(tmp_path, backup_directory=str(backup))
    page = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        page.resize(1200, 900)
        page.show()
        app.processEvents()
        labels = [page.libraries_storage_nav.item(i).text() for i in range(page.libraries_storage_nav.count())]
        assert "Image folders & backups" in labels
        assert "Resize version folders" in labels
        assert "external_write_backup_directory" in page.folder_locations.fields
        assert "output_root" in page.folder_locations.fields
        assert page.folder_locations.fields["external_write_backup_directory"].accessibleName() == "Protected image backups"
        assert page.folder_locations.fields["output_root"].accessibleName() == "Manual resize versions"
        assert page.folder_locations.fields["external_write_backup_directory"].text() == str(backup)
    finally:
        page.close()


def test_setup_refuses_network_backup_location_and_keeps_prior_settings(app, monkeypatch, tmp_path):
    backup = tmp_path / "protected-backups"
    backup.mkdir()
    settings = _settings(tmp_path, backup_directory=str(backup))
    saved = []
    monkeypatch.setattr(AppSettings, "save", lambda self, *args, **kwargs: saved.append(1))

    page = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        page.resize(1200, 900)
        page.show()
        app.processEvents()
        widget = page.folder_locations
        widget.fields["external_write_backup_directory"].setText(r"\\server\share\backups")
        assert widget.save_group("app") is False
        assert not saved
        assert settings.external_write_backup_directory == str(backup)
        assert widget.fields["external_write_backup_directory"].text() == r"\\server\share\backups", (
            "the draft stays visible so the user can correct it"
        )
        assert "Nothing was saved" in widget.group_status["app"].text()
    finally:
        page.close()


def test_reachable_remote_backup_and_version_roots_are_refused_before_mutation(app, monkeypatch, tmp_path):
    """A mapped-drive style remote root passes reachability but must still be refused."""
    import core.path_safety as path_safety_module
    import core.external_write_policy as policy_module

    monkeypatch.setattr(path_safety_module, "is_remote_path", lambda _path: True)
    monkeypatch.setattr(policy_module, "is_remote_path", lambda _path: True)

    backup = tmp_path / "protected-backups"
    backup.mkdir()
    settings = _settings(tmp_path, backup_directory=str(backup))
    saved = []
    monkeypatch.setattr(AppSettings, "save", lambda self, *args, **kwargs: saved.append(1))
    page = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        page.resize(1200, 900)
        page.show()
        app.processEvents()
        widget = page.folder_locations
        remote = tmp_path / "mapped-share"
        remote.mkdir()
        widget.fields["external_write_backup_directory"].setText(str(remote))
        assert widget.save_group("app") is False
        assert not saved
        assert settings.external_write_backup_directory == str(backup)
        assert "machine-local" in widget.group_status["app"].text()

        policy_path = tmp_path / "resolution_policy.json"
        good = tmp_path / "good-versions"
        good.mkdir()
        prior = {"schema_version": 1, "policy": {}, "output_root": str(good)}
        save_resolution_settings(prior, policy_path)
        with pytest.raises(ValueError, match="machine-local"):
            save_version_folders({"output_root": str(remote)}, path=policy_path, expected=prior)
        assert load_resolution_settings(policy_path)["output_root"] == str(good)
    finally:
        page.close()


def test_setup_choose_save_and_reopen_protected_version_location(app, monkeypatch, tmp_path):
    policy_path = tmp_path / "resolution_policy.json"
    monkeypatch.setattr("core.resolution_workflow.settings_path", lambda: policy_path)
    target = tmp_path / "chosen-versions"
    target.mkdir()

    settings = _settings(tmp_path)
    page = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        page.resize(1200, 900)
        page.show()
        app.processEvents()
        page.folder_locations.select_group_task("resize")
        page.folder_locations.fields["output_root"].setText(str(target))
        assert page.folder_locations.save_group("resize") is True
        assert load_resolution_settings(policy_path)["output_root"] == str(target)
    finally:
        page.close()

    reopened = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        reopened.resize(1200, 900)
        reopened.show()
        app.processEvents()
        assert reopened.folder_locations.fields["output_root"].text() == str(target)
    finally:
        reopened.close()


def test_setup_reopens_saved_protected_version_location(app, monkeypatch, tmp_path):
    policy_path = tmp_path / "resolution_policy.json"
    monkeypatch.setattr("core.resolution_workflow.settings_path", lambda: policy_path)
    first = tmp_path / "first-versions"
    second = tmp_path / "second-versions"
    first.mkdir()
    second.mkdir()
    policy = {
        "schema_version": 1,
        "policy": {},
        "output_root": str(first),
        "upscale_output_root": "",
        "downscale_output_root": "",
    }
    save_resolution_settings(policy, policy_path)

    settings = _settings(tmp_path)
    page = SetupPage(
        settings,
        defer_expensive_initialization=True,
        dependency_service_factory=lambda _settings: _dependency_service(tmp_path),
    )
    try:
        page.resize(1200, 900)
        page.show()
        app.processEvents()
        assert page.folder_locations.fields["output_root"].text() == str(first)

        policy["output_root"] = str(second)
        save_resolution_settings(policy, policy_path)
        resolution_events().policy_changed.emit()
        app.processEvents()
        assert page.folder_locations.fields["output_root"].text() == str(second)
    finally:
        page.close()
