from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core import (
    EXTERNAL_WRITE_BACKUP_ALWAYS,EXTERNAL_WRITE_BACKUP_ASK,
    EXTERNAL_WRITE_BACKUP_OFF,AppSettings,ExternalWritePolicy,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,MetadataBackupPlan,
    MetadataBackupPlanItem,MetadataBackupResult,MetadataBackupResultItem,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_metadata_backup_protection_resolves_always_ask_and_off_before_preview(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.metadata_backup_dialog import MetadataBackupProtectionDialog

    registry=LibraryProfileRegistry((LibraryProfile.create(
        "Private",tmp_path/"library",LibraryRole.LOCAL_ONLY,
    ),))
    blocked=MetadataBackupProtectionDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_ALWAYS,""),registry,
    )
    ask=MetadataBackupProtectionDialog(
        ExternalWritePolicy(
            EXTERNAL_WRITE_BACKUP_ASK,str(tmp_path/"protected backups"),
        ),registry,
    )
    off=MetadataBackupProtectionDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_OFF,""),registry,
    )
    try:
        blocked.show(); ask.show(); off.show(); app.processEvents()
        assert not blocked.preview_button.isEnabled()
        assert not blocked.configure_button.isHidden()
        blocked.configure_button.click()
        assert blocked.action=="configure"

        assert ask.backup_enabled
        ask.ask_backup.setChecked(False)
        assert not ask.backup_enabled
        assert ask.preview_button.isEnabled()
        assert "No external Metadata backup" in ask.backup_status.text()

        assert not off.backup_enabled
        assert off.preview_button.isEnabled()
        assert "required recovery copies" in off.backup_status.text()
    finally:
        blocked.close(); ask.close(); off.close(); app.processEvents()


def test_metadata_plan_is_field_specific_and_requires_exact_privacy_confirmation(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.metadata_backup_dialog import MetadataBackupPlanDialog

    image=tmp_path/"private"/"sample.png"
    plan=MetadataBackupPlan(
        items=[MetadataBackupPlanItem(
            image,"change","XMP:Subject +1/-0 • XMP:Description +0/-0",
        )],
        scope_fingerprint="scope",backup_enabled=True,
        backup_directory=tmp_path/"protected",required_free_bytes=1024,
        available_free_bytes=4096,privacy_confirmation_required=True,
        privacy_message="This Metadata backup crosses the Local Only boundary.",
    )
    dialog=MetadataBackupPlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert not dialog.apply_button.isEnabled()
        assert dialog.tree.headerItem().text(1)=="Managed Metadata target"
        assert dialog.tree.topLevelItem(0).text(1)=="XMP:Subject + XMP:Description"
        assert "TXT" not in dialog.tree.headerItem().text(1)
        dialog.privacy_confirmation.setChecked(True)
        assert dialog.apply_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_metadata_result_keeps_per_image_verified_recovered_and_skipped_outcomes(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QTreeWidget
    from qt_app.metadata_backup_dialog import MetadataBackupResultDialog

    result=MetadataBackupResult(items=[
        MetadataBackupResultItem(tmp_path/"changed.png","verified","read back"),
        MetadataBackupResultItem(tmp_path/"failed.png","failed","write failed",True),
        MetadataBackupResultItem(tmp_path/"unsupported.jpg","unsupported","unavailable"),
    ],recovery_manifest=tmp_path/"protected"/"recovery.json")
    dialog=MetadataBackupResultDialog(result)
    try:
        dialog.show(); app.processEvents()
        tree=dialog.findChild(QTreeWidget)
        assert tree.topLevelItemCount()==3
        assert tree.topLevelItem(0).text(2)=="Changed and verified"
        assert "original restored" in tree.topLevelItem(1).text(2)
        assert "XMP:Subject" in tree.topLevelItem(2).text(1)
    finally:
        dialog.close(); app.processEvents()


def test_dataset_metadata_action_never_enters_generic_txt_metadata_sync(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    image=tmp_path/"sample.png"
    fake=SimpleNamespace(
        selected_paths=Mock(return_value=[image]),
        _backup_tags_to_metadata=Mock(),
    )

    dataset_module.DatasetPage.sync_selected_data(
        fake,[image],preferred_targets=("metadata",),
    )

    fake._backup_tags_to_metadata.assert_called_once_with([image])


def test_dataset_selected_paths_preserve_visible_gallery_order(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    first=tmp_path/"first.png"; second=tmp_path/"second.png"
    monkeypatch.setattr(
        dataset_module,"filter_content_paths",
        Mock(side_effect=AssertionError("Selection must reuse the gallery projection")),
    )
    fake=SimpleNamespace(
        filtered=[second,first],batch_selected={str(first),str(second)},
    )

    assert dataset_module.DatasetPage.selected_paths(fake)==[second,first]


def test_dataset_starts_only_the_confirmed_metadata_plan(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    settings=AppSettings(external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF)
    policy=ExternalWritePolicy.from_settings(settings)
    plan=MetadataBackupPlan(
        items=[MetadataBackupPlanItem(tmp_path/"sample.png","change","change")],
        scope_fingerprint="scope",backup_enabled=False,
        external_policy_fingerprint=policy.fingerprint(),
    )
    service=SimpleNamespace(latest_recovery_for_plan=Mock(return_value=None))

    class AcceptedPlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return dataset_module.QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"MetadataBackupPlanDialog",AcceptedPlanDialog,
    )
    fake=SimpleNamespace(
        _finish_metadata_backup_task=Mock(),_shutdown_requested=False,
        _metadata_backup_plan=None,_metadata_backup_service=service,
        settings=settings,_start_metadata_backup_restore=Mock(),
        _start_metadata_backup_apply=Mock(),
        _notify_background_work_finished=Mock(),header=Mock(),
    )

    dataset_module.DatasetPage._metadata_backup_preview_complete(fake,plan)

    fake._start_metadata_backup_apply.assert_called_once_with(
        plan,privacy_confirmed=False,
        external_policy_fingerprint=policy.fingerprint(),
    )
    fake._start_metadata_backup_restore.assert_not_called()
