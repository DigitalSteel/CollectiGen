from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core import (
    EXTERNAL_WRITE_BACKUP_ALWAYS,EXTERNAL_WRITE_BACKUP_ASK,
    EXTERNAL_WRITE_BACKUP_OFF,AppSettings,ExternalWritePolicy,
    DatasetManager,EventBus,LibraryProfile,LibraryProfileRegistry,LibraryRole,
    TagDatabase,
)


def test_external_write_backup_settings_round_trip_and_fail_closed(tmp_path):
    path=tmp_path/"settings.json"
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ASK,
        external_write_backup_directory=str(tmp_path/"protected backups"),
    )
    settings.save(path)

    restored=AppSettings.load(path)

    assert restored.external_write_backup_mode==EXTERNAL_WRITE_BACKUP_ASK
    assert restored.external_write_backup_directory==str(
        tmp_path/"protected backups"
    )
    payload=json.loads(path.read_text(encoding="utf-8"))
    payload["external_write_backup_mode"]="future-unsafe-mode"
    path.write_text(json.dumps(payload),encoding="utf-8")
    assert AppSettings.load(path).external_write_backup_mode==(
        EXTERNAL_WRITE_BACKUP_ALWAYS
    )


def test_external_write_policy_modes_and_backup_destination_validation(tmp_path):
    library=LibraryProfile.create(
        "Private Library",tmp_path/"library",LibraryRole.LOCAL_ONLY,
    )
    registry=LibraryProfileRegistry((library,))
    missing=ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_ALWAYS,"")
    assert missing.backup_enabled()
    assert missing.backup_destination_issues(registry)

    overlapping=ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_ALWAYS,str(tmp_path/"library"/"backups"),
    )
    assert "overlaps" in overlapping.backup_destination_issues(registry)[0]

    protected=ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_ASK,str(tmp_path/"external-write-backups"),
    )
    assert protected.backup_destination_issues(registry)==()
    assert protected.backup_enabled()
    assert not protected.backup_enabled(False)
    assert ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_OFF,"",
    ).backup_destination_issues(registry,enabled=False)==()
    not_a_folder=tmp_path/"backup-file"
    not_a_folder.write_text("not a folder",encoding="utf-8")
    assert "must be a folder" in ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_ALWAYS,str(not_a_folder),
    ).backup_destination_issues(registry)[0]


def test_external_write_policy_preserves_and_rejects_redirected_backup_root(
    monkeypatch,tmp_path,
):
    selected=(tmp_path/"selected-backup").absolute()
    policy=ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_ALWAYS,str(selected),
    )
    real_is_symlink=Path.is_symlink
    monkeypatch.setattr(
        Path,"is_symlink",
        lambda path:path==selected or real_is_symlink(path),
    )

    assert policy.configured_backup_directory==selected
    assert "symbolic link" in policy.backup_destination_issues()[0]


def test_external_write_policy_reports_exact_local_only_boundary_crossings(
    tmp_path,
):
    local=LibraryProfile.create(
        "Private",tmp_path/"private",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Shared",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    registry=LibraryProfileRegistry((local,shared))
    policy=ExternalWritePolicy(
        EXTERNAL_WRITE_BACKUP_ALWAYS,str(tmp_path/"protected-backups"),
    )
    source=tmp_path/"private"/"sample.png"

    crossing=policy.boundary_for_pairs(
        registry,((source,tmp_path/"shared"/"sample.txt"),),
        backup_enabled=True,
    )
    same_zone=policy.boundary_for_pairs(
        registry,((source,tmp_path/"private"/"sample.txt"),),
        backup_enabled=True,
    )
    metadata_crossing=policy.boundary_for_pairs(
        registry,((tmp_path/"shared"/"sample.png",tmp_path/"shared"/"sample.png"),),
        backup_enabled=True,
        artifact_label="managed Metadata",workflow_label="Metadata backup",
    )

    assert crossing.confirmation_required
    assert "derived TXT: Local Only" in crossing.message
    assert "Network / Shared" in crossing.message
    assert not same_zone.confirmation_required
    assert same_zone.message.startswith("Training TXT and any verified backups")
    assert same_zone.source_roles==("Local Only",)
    assert same_zone.destination_roles==(
        "Local Only","Local Only (unclassified)",
    )
    assert metadata_crossing.confirmation_required
    assert "This Metadata backup crosses" in metadata_crossing.message
    assert "verified backup: Network / Shared" in metadata_crossing.message
    assert "derived TXT" not in metadata_crossing.message


def test_automation_settings_owns_and_saves_external_write_protection(
    monkeypatch,tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    user=tmp_path/"user"
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",user)
    settings=AppSettings()
    settings.save=Mock()
    knowledge=TagDatabase(user/"tags.json")
    state=SimpleNamespace(
        settings=settings,knowledge=knowledge,
        dataset=DatasetManager(knowledge=knowledge),events=EventBus(),
    )
    page=automation_module.AutomationPage(state)
    page.show(); app.processEvents()
    try:
        assert page.external_write_backup_mode.currentData()==(
            EXTERNAL_WRITE_BACKUP_ALWAYS
        )
        assert "blocked" in page.external_write_backup_status.text()
        settings.save.reset_mock()
        page.external_write_backup_mode.setCurrentIndex(
            page.external_write_backup_mode.findData(
                EXTERNAL_WRITE_BACKUP_ASK
            )
        )
        assert settings.external_write_backup_mode==EXTERNAL_WRITE_BACKUP_ASK
        settings.save.assert_called_once_with()

        destination=tmp_path/"protected external writes"
        destination.mkdir()
        settings.save.reset_mock()
        import qt_app.folder_locations as folder_ui
        def edit_in_setup(parent, **kwargs):
            assert kwargs["focus"] == "external_write_backup_directory"
            from core.model_resource_registry import ModelResourceRegistry
            editor = folder_ui.FolderLocationsWidget(settings, parent,
                registry=ModelResourceRegistry(tmp_path/"models.json"),
                resolution_path=tmp_path/"resolution.json")
            editor.fields["external_write_backup_directory"].setText(str(destination))
            assert editor.save_group("app"), editor.status.text()
        monkeypatch.setattr(folder_ui, "open_folder_locations", edit_in_setup)
        page._choose_external_write_backup_directory()
        assert settings.external_write_backup_directory==str(destination)
        settings.save.assert_called_once_with()
        assert "Ask for each operation" in page.external_write_backup_status.text()
    finally:
        page.close(); app.processEvents()
