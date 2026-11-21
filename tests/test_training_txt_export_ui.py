from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core import (
    EXTERNAL_WRITE_BACKUP_ALWAYS,EXTERNAL_WRITE_BACKUP_ASK,
    EXTERNAL_WRITE_BACKUP_OFF,AppSettings,ExternalWritePolicy,ImageRecord,
    LibraryProfile,LibraryProfileRegistry,LibraryRole,TagDatabase,
)
from core.dataset_export import DatasetCaptionExportService
from core.export_profile import export_profile_by_id


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _image(path: Path,tag="solo") -> Path:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"image")
    record=ImageRecord(path)
    record.annotation.sdxl_tags=[tag]
    record.modified=True
    record.save_sidecar(force=True)
    return path


def _plan(tmp_path):
    image=_image(tmp_path/"library"/"sample.png")
    output=tmp_path/"training"
    output.mkdir()
    (output/"sample.txt").write_text("old",encoding="utf-8")
    profile=export_profile_by_id(
        "collectigen.sdxl.tags-only"
    ).with_maximum_content_rating("explicit")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    return service.preview(
        (image,),output,dataset_root=image.parent,profile=profile,
    ),service


def _adjacent_plan(tmp_path,*,backup_enabled=True,privacy=False):
    image=_image(tmp_path/"library"/"sample.png")
    image.with_suffix(".txt").write_text("old",encoding="utf-8")
    backup=tmp_path/"protected backups"
    profile=export_profile_by_id(
        "collectigen.sdxl.tags-only"
    ).with_maximum_content_rating("explicit")
    service=DatasetCaptionExportService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(
        (image,),None,dataset_root=image.parent,profile=profile,
        destination_mode="adjacent",backup_enabled=backup_enabled,
        backup_directory=backup if backup_enabled else None,
        privacy_confirmation_required=privacy,
        privacy_message=(
            "This exact adjacent export crosses the Local Only storage boundary."
            if privacy else ""
        ),
    )
    return plan,service


def test_training_export_destination_resolves_shared_protection_before_preview(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_txt_export_dialog import (
        TrainingTXTExportDestinationDialog,
    )

    registry=LibraryProfileRegistry((LibraryProfile.create(
        "Private",tmp_path/"library",LibraryRole.LOCAL_ONLY,
    ),))
    blocked=TrainingTXTExportDestinationDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_ALWAYS,""),registry,
    )
    ask=TrainingTXTExportDestinationDialog(
        ExternalWritePolicy(
            EXTERNAL_WRITE_BACKUP_ASK,str(tmp_path/"protected backups"),
        ),registry,
    )
    off=TrainingTXTExportDestinationDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_OFF,""),registry,
    )
    try:
        blocked.show(); ask.show(); off.show(); app.processEvents()
        assert blocked.destination_mode=="adjacent"
        assert not blocked.continue_button.isEnabled()
        assert not blocked.configure_button.isHidden()
        blocked.configure_button.click()
        assert blocked.action=="configure"

        assert ask.backup_enabled
        ask.ask_backup.setChecked(False)
        assert not ask.backup_enabled
        assert ask.continue_button.isEnabled()
        assert "automatic restore" in ask.backup_status.text()

        off.adjacent.setChecked(True)
        app.processEvents()
        assert off.destination_mode=="adjacent"
        assert not off.backup_enabled
        assert off.continue_button.isEnabled()
        assert "may replace source-adjacent TXT" in off.consequence.text()
    finally:
        blocked.close(); ask.close(); off.close(); app.processEvents()


def test_adjacent_training_export_plan_requires_exact_privacy_confirmation(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_txt_export_dialog import TrainingTXTExportPlanDialog

    plan,_service=_adjacent_plan(tmp_path,privacy=True)
    dialog=TrainingTXTExportPlanDialog(
        plan,restore_available=True,recovery_required=False,
    )
    try:
        dialog.show(); app.processEvents()
        labels="\n".join(
            label.text() for label in dialog.findChildren(QLabel)
        )
        assert "Review exact adjacent" in labels
        assert str(plan.items[0].target) in dialog.tree.topLevelItem(0).text(1)
        assert not dialog.export_button.isEnabled()
        assert dialog.privacy_confirmation is not None
        dialog.privacy_confirmation.setChecked(True)
        assert dialog.export_button.isEnabled()
        assert not dialog.restore_button.isHidden()
    finally:
        dialog.close(); app.processEvents()


def test_backup_off_plan_discloses_no_new_restore_but_keeps_prior_restore_action(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_txt_export_dialog import TrainingTXTExportPlanDialog

    plan,_service=_adjacent_plan(tmp_path,backup_enabled=False)
    dialog=TrainingTXTExportPlanDialog(plan,restore_available=True)
    try:
        dialog.show(); app.processEvents()
        labels="\n".join(
            label.text() for label in dialog.findChildren(QLabel)
        )
        assert "Off — no recovery for this new export" in labels
        assert "cannot be restored automatically" in labels
        assert not dialog.restore_button.isHidden()
    finally:
        dialog.close(); app.processEvents()


def test_training_export_plan_dialog_exposes_exact_write_and_recovery_states(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_txt_export_dialog import TrainingTXTExportPlanDialog

    plan,_service=_plan(tmp_path)
    dialog=TrainingTXTExportPlanDialog(
        plan,restore_available=True,recovery_required=False,
    )
    try:
        dialog.show(); app.processEvents()
        assert dialog.tree.topLevelItemCount()==1
        row=dialog.tree.topLevelItem(0)
        assert row.text(0)=="sample.png"
        assert row.text(1)=="sample.txt"
        assert row.text(2)=="Replace after verified backup"
        assert row.text(3)=="solo"
        assert dialog.export_button.isEnabled()
        assert dialog.export_button.text()=="Export 1 Changed TXT"
        assert not dialog.restore_button.isHidden()

        no_recovery=TrainingTXTExportPlanDialog(plan)
        no_recovery.show(); app.processEvents()
        assert no_recovery.restore_button.isHidden()
        no_recovery.close()

        blocked=TrainingTXTExportPlanDialog(
            plan,restore_available=True,recovery_required=True,
        )
        blocked.show(); app.processEvents()
        assert not blocked.export_button.isEnabled()
        assert not blocked.restore_button.isHidden()
        blocked.close()
    finally:
        dialog.close(); app.processEvents()


def test_training_export_review_reaches_late_results_and_exact_caption_parts(monkeypatch,tmp_path,qt_test_scope):
    from dataclasses import replace
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.training_txt_export_dialog import TrainingTXTExportPlanDialog

    plan,_service=_plan(tmp_path)
    caption="late-caption Ω界 "*2000
    items=[replace(plan.items[0],image=tmp_path/f"image-{index:03}.png",
                   target=plan.output_directory/f"image-{index:03}.txt",
                   caption=caption if index==200 else f"caption {index}")
           for index in range(401)]
    plan=replace(plan,items=items)
    before=tuple((item.image,item.target,item.caption,item.disposition) for item in items)
    dialog=qt_test_scope.show(TrainingTXTExportPlanDialog(plan))
    assert dialog.tree.topLevelItemCount()==200
    assert not dialog.previous.isEnabled() and dialog.next.isEnabled()
    QTest.mouseClick(dialog.next,Qt.LeftButton)
    assert dialog.tree.topLevelItem(0).text(0)=="image-200.png"
    assert dialog.selected_target.text()==str(items[200].target)
    assert dialog.caption.page.maximum()>1
    parts=[]
    for part in range(1,dialog.caption.page.maximum()+1):
        dialog.caption.page.setValue(part)
        parts.append(dialog.caption.text.toPlainText())
    assert "".join(parts)==caption
    dialog.page.setValue(3)
    assert dialog.tree.topLevelItemCount()==1 and not dialog.next.isEnabled()
    assert dialog.tree.topLevelItem(0).text(0)=="image-400.png"
    dialog.search.setText("late-caption")
    assert dialog.tree.topLevelItemCount()==1
    assert dialog.tree.topLevelItem(0).text(0)=="image-200.png"
    dialog.search.setText("not in this plan")
    assert dialog.tree.topLevelItemCount()==0
    assert "Clear search" in dialog.page_status.text()
    assert not dialog.selected_target.text() and not dialog.caption.text.toPlainText()
    assert dialog.export_button.text()=="Export 401 Changed TXT"
    assert dialog.export_button.isEnabled()
    dialog.search.setFocus()
    QTest.keyClick(dialog.search,Qt.Key_Return)
    assert dialog.isVisible() and dialog.action==""
    dialog.search.clear()
    dialog.page.setFocus()
    QTest.keyClick(dialog.page.lineEdit(),Qt.Key_Return)
    assert dialog.isVisible() and dialog.action==""
    assert tuple((item.image,item.target,item.caption,item.disposition) for item in items)==before


def test_training_export_review_filters_results_without_claiming_backup(monkeypatch,tmp_path,qt_test_scope):
    from dataclasses import replace
    from qt_app.training_txt_export_dialog import TrainingTXTExportPlanDialog
    plan,_service=_adjacent_plan(tmp_path,backup_enabled=False)
    held=replace(plan.items[0],disposition="failed",target=None,caption="",
                 error="Cannot inspect this target")
    plan=replace(plan,items=[plan.items[0],held])
    dialog=qt_test_scope.show(TrainingTXTExportPlanDialog(plan))
    assert dialog.tree.topLevelItem(0).text(2)=="Replace TXT — no backup"
    dialog.result_filter.setCurrentIndex(dialog.result_filter.findData("failed"))
    assert dialog.tree.topLevelItemCount()==1
    assert dialog.caption.text.toPlainText()==held.error
    assert dialog.selected_target.text()=="Unavailable"
    dialog.result_filter.setCurrentIndex(dialog.result_filter.findData("create"))
    assert dialog.tree.topLevelItemCount()==0
    assert dialog.export_button.text()=="Export 1 Changed TXT"
    assert not dialog.caption.text.toPlainText()
    dialog.result_filter.setCurrentIndex(0)
    assert dialog.tree.topLevelItemCount()==2


def test_training_export_destination_must_not_overlap_an_image_library(tmp_path):
    from qt_app.dataset_page import DatasetPage

    library=tmp_path/"library"
    image=library/"sample.png"
    fake=SimpleNamespace(_library_root_for=Mock(return_value=library))

    assert not DatasetPage._training_export_destination_is_separate(
        fake,(image,),library,
    )
    assert not DatasetPage._training_export_destination_is_separate(
        fake,(image,),library/"nested-export",
    )
    assert not DatasetPage._training_export_destination_is_separate(
        fake,(image,),tmp_path,
    )
    assert DatasetPage._training_export_destination_is_separate(
        fake,(image,),tmp_path.parent/"separate-training-export",
    )

    unregistered=SimpleNamespace(_library_root_for=Mock(return_value=None))
    assert not DatasetPage._training_export_destination_is_separate(
        unregistered,(image,),library,
    )
    assert not DatasetPage._training_export_destination_is_separate(
        unregistered,(image,),library/"nested-export",
    )


def test_dataset_adjacent_export_skips_folder_picker_and_previews_same_plan(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    image=_image(tmp_path/"library"/"sample.png")
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    plan=SimpleNamespace(items=[])
    service=SimpleNamespace(preview=Mock(return_value=plan))

    class ProfileDialog:
        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return dataset_module.QDialog.Accepted

        def selected_profile(self):
            return profile

    class DestinationDialog:
        action="continue"
        destination_mode="adjacent"
        backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return dataset_module.QDialog.Accepted

    captured={}
    task=SimpleNamespace(signals=SimpleNamespace(
        progress=Mock(),complete=Mock(),cancelled=Mock(),failed=Mock(),
    ))

    def task_factory(call):
        captured["call"]=call
        return task

    monkeypatch.setattr(dataset_module,"_TrainingTXTExportDialog",ProfileDialog)
    monkeypatch.setattr(
        dataset_module,"TrainingTXTExportDestinationDialog",DestinationDialog,
    )
    monkeypatch.setattr(
        dataset_module,"DatasetCaptionExportService",lambda *_args:service,
    )
    monkeypatch.setattr(
        dataset_module,"CancelableProgressCallTask",task_factory,
    )
    monkeypatch.setattr(
        dataset_module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True,
    )
    folder_picker=Mock(side_effect=AssertionError("adjacent mode chose a folder"))
    monkeypatch.setattr(
        dataset_module.QFileDialog,"getExistingDirectory",folder_picker,
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
    )
    state=SimpleNamespace(
        knowledge=knowledge,
        begin_long_operation=Mock(return_value=(True,None)),
    )
    fake=SimpleNamespace(
        _training_export_task=None,_training_export_profile_id="",
        characters=None,categories=None,state=state,settings=settings,
        export_profiles=SimpleNamespace(),
        dataset=SimpleNamespace(identity_for_path=Mock(return_value=None)),
        _library_root_for=Mock(return_value=image.parent),
        open_automation=SimpleNamespace(emit=Mock()),header=Mock(),
        cancel_projection_button=Mock(),update_selection_controls=Mock(),
        _training_export_progress=Mock(),
        _training_export_preview_complete=Mock(),
        _training_export_cancelled=Mock(),_training_export_failed=Mock(),
        pool=SimpleNamespace(start=Mock()),
    )

    dataset_module.DatasetPage._export_training_captions(fake,(image,))
    returned=captured["call"](Mock(),Mock(return_value=False))

    folder_picker.assert_not_called()
    assert returned is plan
    assert plan.privacy_confirmation_required is False
    service.preview.assert_called_once()
    assert service.preview.call_args.args[1] is None
    assert service.preview.call_args.kwargs["destination_mode"]=="adjacent"
    assert service.preview.call_args.kwargs["backup_enabled"] is False


def test_training_export_preview_confirmation_starts_only_the_accepted_plan(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    plan,service=_plan(tmp_path)

    class AcceptedPlanDialog:
        action="export"

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return dataset_module.QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"TrainingTXTExportPlanDialog",AcceptedPlanDialog,
    )
    profile_store=SimpleNamespace(resolve=Mock(return_value=plan.profile))
    fake=SimpleNamespace(
        _finish_training_export_task=Mock(),
        _shutdown_requested=False,
        _training_export_plan=None,
        _training_export_service=service,
        export_profiles=profile_store,
        settings=AppSettings(export_content_level="explicit"),
        _start_training_export_apply=Mock(),
        _start_training_export_restore=Mock(),
        _notify_background_work_finished=Mock(),
        header=Mock(),
    )

    dataset_module.DatasetPage._training_export_preview_complete(fake,plan)

    fake._finish_training_export_task.assert_called_once_with()
    fake._start_training_export_apply.assert_called_once_with(
        plan,privacy_confirmed=False,
        external_policy_fingerprint=ExternalWritePolicy.from_settings(
            fake.settings
        ).fingerprint(),
    )
    fake._start_training_export_restore.assert_not_called()
    fake._notify_background_work_finished.assert_not_called()


def test_training_export_refuses_policy_changed_after_preview(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    plan,service=_plan(tmp_path)
    old=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ALWAYS,
        external_write_backup_directory=str(tmp_path/"protected backups"),
    )
    plan.external_policy_fingerprint=ExternalWritePolicy.from_settings(
        old
    ).fingerprint()
    plan.backup_directory=tmp_path/"protected backups"

    class AcceptedPlanDialog:
        action="export"
        privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return dataset_module.QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"TrainingTXTExportPlanDialog",AcceptedPlanDialog,
    )
    information=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    fake=SimpleNamespace(
        _finish_training_export_task=Mock(),_shutdown_requested=False,
        _training_export_plan=None,_training_export_service=service,
        export_profiles=SimpleNamespace(resolve=Mock(return_value=plan.profile)),
        settings=AppSettings(
            export_content_level="explicit",
            external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
        ),
        _start_training_export_apply=Mock(),
        _start_training_export_restore=Mock(),
        _notify_background_work_finished=Mock(),header=Mock(),
    )

    dataset_module.DatasetPage._training_export_preview_complete(fake,plan)

    assert information.call_args.args[1]=="External-write protection changed"
    fake._start_training_export_apply.assert_not_called()
    fake._notify_background_work_finished.assert_called_once_with()


def test_training_export_interrupted_recovery_blocks_a_new_apply(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    plan,_service=_plan(tmp_path)
    recovery=tmp_path/"recovery.json"
    service=SimpleNamespace(
        latest_recovery_for_plan=Mock(return_value=recovery),
    )

    class RestorePlanDialog:
        action="restore"

        def __init__(self,*_args,**kwargs):
            assert kwargs["recovery_required"]

        def exec(self):
            return dataset_module.QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"TrainingTXTExportPlanDialog",RestorePlanDialog,
    )
    fake=SimpleNamespace(
        _finish_training_export_task=Mock(),
        _shutdown_requested=False,
        _training_export_plan=None,
        _training_export_service=service,
        _start_training_export_apply=Mock(),
        _start_training_export_restore=Mock(),
        _notify_background_work_finished=Mock(),
    )

    dataset_module.DatasetPage._training_export_preview_complete(fake,plan)

    fake._start_training_export_restore.assert_called_once_with(plan)
    fake._start_training_export_apply.assert_not_called()


def test_training_export_unreadable_recovery_blocks_apply(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    plan,_service=_plan(tmp_path)
    service=SimpleNamespace(
        latest_recovery_for_plan=Mock(
            side_effect=PermissionError("synthetic denial")
        ),
    )
    warning=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"warning",warning)
    fake=SimpleNamespace(
        _finish_training_export_task=Mock(),
        _shutdown_requested=False,
        _training_export_plan=None,
        _training_export_service=service,
        _start_training_export_apply=Mock(),
        _start_training_export_restore=Mock(),
        _notify_background_work_finished=Mock(),
    )

    dataset_module.DatasetPage._training_export_preview_complete(fake,plan)

    warning.assert_called_once()
    assert "synthetic denial" in warning.call_args.args[2]
    fake._start_training_export_apply.assert_not_called()
    fake._start_training_export_restore.assert_not_called()
    fake._notify_background_work_finished.assert_called_once_with()


def test_dataset_shutdown_cancels_active_training_export():
    from qt_app.dataset_page import DatasetPage

    task=SimpleNamespace(
        signals=SimpleNamespace(cancelled=object()),cancel=Mock(),
    )
    state=SimpleNamespace(request_long_operation_cancel=Mock())
    inactive=SimpleNamespace(has_active_background_work=Mock(return_value=False))
    fake=SimpleNamespace(
        _shutdown_requested=False,_training_export_task=task,state=state,
        image_identity_correction=inactive,
        training_caption_projection=inactive,
    )

    assert DatasetPage.request_background_shutdown(fake)
    task.cancel.assert_called_once_with()
    state.request_long_operation_cancel.assert_called_once_with("dataset")


def test_training_export_status_follows_visible_caption_review():
    from qt_app.dataset_page import DatasetPage

    projection=Mock()
    projection.isVisible.return_value=True
    fake=SimpleNamespace(header=Mock(),training_caption_projection=projection)
    DatasetPage._set_training_export_status(fake,"Training TXT export • Created 2")
    fake.header.set_status.assert_called_once_with("Training TXT export • Created 2")
    projection.show_export_outcome.assert_called_once_with("Training TXT export • Created 2",severity="info")
    projection.isVisible.return_value=False
    projection.show_export_outcome.reset_mock()
    DatasetPage._set_training_export_status(fake,"Training TXT apply stopped",severity="warning")
    projection.show_export_outcome.assert_not_called()
