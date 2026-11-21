from __future__ import annotations

from dataclasses import replace
from types import MethodType,SimpleNamespace
from unittest.mock import Mock

from core import (
    EXTERNAL_WRITE_BACKUP_ALWAYS,EXTERNAL_WRITE_BACKUP_ASK,
    EXTERNAL_WRITE_BACKUP_OFF,AppSettings,ExternalWriteDecision,
    ExternalWritePolicy,ImageEvidenceInspector,ImageRecord,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,ManagedMetadataCorrectionPlan,
    ManagedMetadataCorrectionResult,SourceCorrectionResult,
    SourceCorrectionChoice,SourceCorrectionService,TagDatabase,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _source_fixture(tmp_path):
    image=tmp_path/"library"/"sample.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["red hair"]
    record.modified=True
    record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text(
        "blue eyes, red hair, solo",encoding="utf-8",
    )
    return image


def test_source_correction_protection_resolves_always_ask_and_off(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.source_correction_dialog import (
        SourceCorrectionProtectionDialog,
    )

    registry=LibraryProfileRegistry((LibraryProfile.create(
        "Private",tmp_path/"library",LibraryRole.LOCAL_ONLY,
    ),))
    blocked=SourceCorrectionProtectionDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_ALWAYS,""),registry,
    )
    ask=SourceCorrectionProtectionDialog(
        ExternalWritePolicy(
            EXTERNAL_WRITE_BACKUP_ASK,str(tmp_path/"protected backups"),
        ),registry,
    )
    off=SourceCorrectionProtectionDialog(
        ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_OFF,""),registry,
    )
    try:
        blocked.show(); ask.show(); off.show(); app.processEvents()
        assert not blocked.preview_button.isEnabled()
        assert "blocked" in blocked.backup_status.text().casefold()
        assert not blocked.configure_button.isHidden()
        assert not blocked.projection_button.isHidden()
        blocked.projection_button.click()
        assert blocked.action=="projection_exclusion"
        blocked.action=""
        blocked.configure_button.click()
        assert blocked.action=="configure"

        assert ask.backup_enabled
        ask.ask_backup.setChecked(False)
        assert not ask.backup_enabled
        assert ask.preview_button.isEnabled()
        assert "private recovery" in ask.backup_status.text()

        assert not off.backup_enabled
        assert off.preview_button.isEnabled()
        assert "no external backup" in off.backup_status.text().casefold()
    finally:
        blocked.close(); ask.close(); off.close(); app.processEvents()


def test_source_correction_preview_keeps_three_meanings_and_exact_bytes_visible(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.source_correction_dialog import SourceCorrectionPlanDialog

    image=_source_fixture(tmp_path)
    decision=ExternalWriteDecision.from_values(
        backup_enabled=False,privacy_confirmation_required=True,
        privacy_message="This exact scope crosses the Local Only boundary.",
    )
    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=decision,
    )
    dialog=SourceCorrectionPlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        text="\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert "Remove only from this Training TXT" in text
        assert "The fact is false for this image" in text
        assert "Keep the fact but omit it from training" in text
        assert "future caption export may emit it again" in text
        assert dialog.before.toPlainText()=="blue eyes, red hair, solo"
        assert dialog.after.toPlainText()=="blue eyes, solo"
        assert not dialog.apply_button.isEnabled()
        dialog.privacy_confirmation.setChecked(True)
        assert dialog.apply_button.isEnabled()
        assert dialog.width()<=900 and dialog.height()<=760
        assert dialog.projection_button.isEnabled()
        assert not dialog.paired_button.isEnabled()
        dialog.projection_button.click()
        assert dialog.action=="projection_exclusion"
    finally:
        dialog.close(); app.processEvents()


def test_protected_source_correction_preview_offers_paired_false_fact(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.source_correction_dialog import SourceCorrectionPlanDialog

    image=_source_fixture(tmp_path)
    plan=SourceCorrectionService().plan_txt_tag_removal(
        image,"red hair",write_decision=ExternalWriteDecision.from_values(
            backup_enabled=True,backup_directory=tmp_path/"protected",
        ),
    )
    dialog=SourceCorrectionPlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert dialog.paired_button.isEnabled()
        assert "confirmed absent" in dialog.paired_button.toolTip()
        dialog.paired_button.click()
        assert dialog.action=="paired_image_knowledge"
    finally:
        dialog.close(); app.processEvents()


def test_source_correction_preview_distinguishes_txt_description_and_metadata(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.source_correction_dialog import SourceCorrectionPlanDialog

    image=_source_fixture(tmp_path)
    description="A person stands beside a blue bicycle."
    image.with_suffix(".txt").write_text(description,encoding="utf-8")
    txt_plan=SourceCorrectionService().plan_txt_description_removal(
        image,description,write_decision=ExternalWriteDecision.from_values(
            backup_enabled=False,
        ),
    )
    metadata_plan=ManagedMetadataCorrectionPlan(
        image=image.resolve(),source_path=image.resolve(),
        source_kind="managed_metadata",source_field="XMP:Subject",
        value_kind="tag",value="red hair",disposition="change",
        detail="Remove one exact value from XMP:Subject only.",
        original_text="red hair, blue eyes",updated_text="blue eyes",
        write_decision=ExternalWriteDecision.from_values(backup_enabled=False),
    )
    txt_dialog=SourceCorrectionPlanDialog(txt_plan)
    metadata_dialog=SourceCorrectionPlanDialog(metadata_plan)
    try:
        txt_dialog.show(); metadata_dialog.show(); app.processEvents()
        assert "Plain Language Description" in "\n".join(
            label.text() for label in txt_dialog.findChildren(type(txt_dialog.status))
        )
        assert txt_dialog.projection_button.isHidden()
        assert not txt_dialog.paired_button.isEnabled()
        assert txt_dialog.apply_button.text()=="Remove from Training TXT"

        assert metadata_dialog.windowTitle()=="Review managed Metadata Correction"
        assert metadata_dialog.projection_button.isHidden()
        assert metadata_dialog.paired_button.isHidden()
        assert metadata_dialog.apply_button.text()=="Remove from Metadata"
        assert "XMP:Subject" in "\n".join(
            label.text()
            for label in metadata_dialog.findChildren(type(metadata_dialog.status))
        )
    finally:
        txt_dialog.close(); metadata_dialog.close(); app.processEvents()


def test_source_correction_preview_offers_paired_description_and_metadata(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.source_correction_dialog import (
        SourceCorrectionPlanDialog,SourceCorrectionResultDialog,
    )

    image=_source_fixture(tmp_path)
    description="A careful whole-image description."
    image.with_suffix(".txt").write_text(description,encoding="utf-8")
    record=ImageRecord(image)
    record.annotation.plain_language=[description]
    record.modified=True; record.save_sidecar(force=True)
    decision=ExternalWriteDecision.from_values(
        backup_enabled=True,backup_directory=tmp_path/"protected",
    )
    txt_plan=SourceCorrectionService().plan_txt_description_removal(
        image,description,write_decision=decision,
    )
    metadata_plan=ManagedMetadataCorrectionPlan(
        image=image.resolve(),source_path=image.resolve(),
        source_kind="managed_metadata",source_field="XMP:Description",
        value_kind="description",value=description,disposition="change",
        detail="Remove one exact managed description.",
        original_text=description,updated_text="",
        confirmed_in_image_knowledge=True,write_decision=decision,
        choices=(
            SourceCorrectionChoice(
                "source_only","Remove only from this managed Metadata field",
                "Keep Image Knowledge unchanged.",
                "dataset.source_correction.preview",
            ),
            SourceCorrectionChoice(
                "paired_image_knowledge",
                "The description is false for this image",
                "Remove both exact values with verified recovery.",
                "dataset.source_correction.preview",
            ),
        ),
    )
    txt_dialog=SourceCorrectionPlanDialog(txt_plan)
    metadata_dialog=SourceCorrectionPlanDialog(metadata_plan)
    metadata_result=SourceCorrectionResultDialog(
        ManagedMetadataCorrectionResult(
            "complete","Changed both",image.resolve(),
            recovery_manifest=tmp_path/"protected"/"recovery.json",
            value_kind="description",source_field="XMP:Description",
            meaning="paired_image_knowledge",
        )
    )
    try:
        txt_dialog.show(); metadata_dialog.show(); metadata_result.show()
        app.processEvents()
        assert txt_dialog.paired_button.isEnabled()
        assert "not on this image" in txt_dialog.paired_button.toolTip()
        assert metadata_dialog.paired_button.isEnabled()
        assert metadata_dialog.paired_button.text()==(
            "Correct Fact + Managed Metadata…"
        )
        assert metadata_result.heading.text()==(
            "Managed Metadata and Image Knowledge changed and verified"
        )
        assert metadata_result.restore_button.text()==(
            "Restore Managed Metadata + Image Knowledge"
        )
    finally:
        txt_dialog.close(); metadata_dialog.close(); metadata_result.close()
        app.processEvents()


def test_source_correction_result_exposes_restore_only_for_recoverable_change(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.source_correction_dialog import SourceCorrectionResultDialog

    source=tmp_path/"sample.txt"
    recoverable=SourceCorrectionResult(
        "complete","Changed",source,
        recovery_manifest=tmp_path/"protected"/"recovery.json",
    )
    unprotected=SourceCorrectionResult("complete","Changed",source)
    failed=SourceCorrectionResult(
        "failed","Write failed; automatic restore also failed.",source,
    )
    paired=SourceCorrectionResult(
        "complete","Changed both",source,
        recovery_manifest=tmp_path/"protected"/"paired-recovery.json",
        meaning="paired_image_knowledge",
    )
    metadata=ManagedMetadataCorrectionResult(
        "complete","Changed Metadata",tmp_path/"sample.png",
        recovery_manifest=tmp_path/"protected"/"metadata-recovery.json",
        value_kind="tag",source_field="XMP:Subject",
    )
    first=SourceCorrectionResultDialog(recoverable)
    second=SourceCorrectionResultDialog(unprotected)
    third=SourceCorrectionResultDialog(failed)
    fourth=SourceCorrectionResultDialog(paired)
    fifth=SourceCorrectionResultDialog(metadata)
    try:
        first.show(); second.show(); third.show(); fourth.show(); fifth.show()
        app.processEvents()
        assert not first.restore_button.isHidden()
        assert second.restore_button.isHidden()
        assert third.heading.text()=="Training TXT correction needs attention"
        assert third.restore_button.isHidden()
        assert fourth.heading.text()==(
            "Training TXT and Image Knowledge changed and verified"
        )
        assert fourth.restore_button.text()==(
            "Restore Training TXT + Image Knowledge"
        )
        assert fifth.heading.text()=="Managed Metadata changed and verified"
        assert fifth.restore_button.text()=="Restore Original Managed Metadata"
        first.restore_button.click()
        assert first.action=="restore"
    finally:
        first.close(); second.close(); third.close(); fourth.close(); fifth.close()
        app.processEvents()


def test_dataset_source_correction_dispatch_is_owned_and_scope_is_strict(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    owned=SimpleNamespace(
        _open_source_correction_scope=Mock(return_value=True),
    )
    scope={"image":"sample.png","source_kind":"training_txt",
           "value_kind":"tag","value":"red hair"}
    assert DatasetPage.open_function(
        owned,"dataset.source_correction.preview",scope,
    )
    owned._open_source_correction_scope.assert_called_once_with(scope)

    image=_source_fixture(tmp_path)
    fake=SimpleNamespace(dataset=SimpleNamespace(images=[image]))
    with monkeypatch.context() as patcher:
        notice=Mock()
        patcher.setattr(dataset_module.QMessageBox,"information",notice)
        assert not DatasetPage._open_source_correction_scope(
            fake,{**scope,"image":str(image),"meaning":"paired_image_knowledge"},
        )
        assert "Nothing was selected or changed" in notice.call_args.args[2]

        notice.reset_mock()
        assert not DatasetPage._open_source_correction_scope(
            fake,{**scope,"image":str(tmp_path/"missing.png")},
        )
        assert "scope was not broadened" in notice.call_args.args[2]

        notice.reset_mock()
        assert not DatasetPage._open_source_correction_scope(fake,{
            **scope,"image":str(image),"source_kind":"managed_metadata",
            "source_field":"IPTC:Keywords",
        })
        assert "supported source field" in notice.call_args.args[2]


def test_ingest_source_correction_handoff_is_exact_and_one_shot(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming"/"sample.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"synthetic image")
    captured={}
    fake=SimpleNamespace(
        images=[image],_pending_source_correction_scope=None,
    )
    fake._current_ingest_image=lambda value:IngestPage._current_ingest_image(
        fake,value,
    )

    class Receiver:
        def emit(self,scope):
            captured["scope"]=dict(scope)
            captured["image"]=IngestPage.consume_source_correction_handoff(
                fake,scope,
            )

    fake.source_correction_requested=Receiver()
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
        "origin":"universal_editor.tag_manager",
        "return_context":{"workspace":"tag_manager","selected_value":"red hair"},
    }

    assert IngestPage._queue_source_correction_handoff(fake,scope)
    assert captured["image"]==image.resolve()
    assert captured["scope"]["origin"]==(
        "ingest.universal_editor.tag_manager"
    )
    assert captured["scope"]["return_context"]["workspace"]==(
        "ingest.tag_manager"
    )
    assert IngestPage.consume_source_correction_handoff(
        fake,captured["scope"],
    ) is None


def test_ingest_description_handoff_preserves_its_editor_workspace(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming"/"sample.png"
    image.parent.mkdir(parents=True); image.write_bytes(b"synthetic image")
    captured={}
    fake=SimpleNamespace(images=[image],_pending_source_correction_scope=None)
    fake._current_ingest_image=lambda value:IngestPage._current_ingest_image(
        fake,value,
    )

    class Receiver:
        def emit(self,scope):
            captured.update(scope)
            IngestPage.consume_source_correction_handoff(fake,scope)

    fake.source_correction_requested=Receiver()
    assert IngestPage._queue_source_correction_handoff(fake,{
        "image":str(image),"source_kind":"managed_metadata",
        "source_field":"XMP:Description","value_kind":"description",
        "value":"A careful description.","meaning":"source_only",
        "origin":"universal_editor.descriptions",
        "return_context":{"workspace":"descriptions"},
    })
    assert captured["origin"]=="ingest.universal_editor.descriptions"
    assert captured["return_context"]["workspace"]=="ingest.descriptions"


def test_ingest_editor_enables_and_routes_current_source_correction(
    monkeypatch,tmp_path,
):
    from qt_app.image_data_editor import REQUEST_SOURCE_CORRECTION
    from qt_app.ingest_page import IngestPage
    import qt_app.ingest_page as ingest_module

    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic image")
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    }
    captured={}

    class Connection:
        def connect(self,_callback):
            pass

    class Tabs:
        @staticmethod
        def currentIndex():
            return 2

    class Dialog:
        SAVE_AND_NEXT=105; REQUEST_SKIP_NEXT=104; REQUEST_PREVIOUS=103

        def __init__(self,*_args,**kwargs):
            captured["available"]=kwargs["source_correction_available"]
            captured["preparation_complete"]=kwargs["preparation_complete"]
            captured["prepared_context"]=kwargs["prepared_context"]
            self.ai_requested=Connection(); self.tabs=Tabs()
            self.persisted_changes=False
            self.source_correction_scope=scope

        @staticmethod
        def exec():
            return REQUEST_SOURCE_CORRECTION

    monkeypatch.setattr(ingest_module,"ImageDataEditor",Dialog)
    fake=SimpleNamespace(
        current_record=SimpleNamespace(image_path=image),current_report=object(),
        settings=AppSettings(),state=SimpleNamespace(knowledge=object()),
        characters=object(),_editor_queue=[image],_editor_queue_index=0,
        _batch_conflict_context={},_current_editor_preview=object(),
        _editor_queue_tab_index=0,_active_editor=None,images=[image],
        _reopen_editor_after_inspection=False,
        _schedule_adjacent_editor_prefetch=Mock(),
        _clear_editor_prefetch=Mock(),
        _queue_source_correction_handoff=Mock(return_value=True),
        _stage_for=Mock(return_value="unprepared"),
    )
    fake._current_ingest_image=lambda value:IngestPage._current_ingest_image(
        fake,value,
    )
    prepared_context=object(); context_token=("prepared editor context",)
    fake._editor_context_token=lambda:context_token
    fake._editor_source_signature=lambda path:("synthetic source",str(path))
    fake._prepared_editor_context=(context_token,prepared_context)
    fake._run_data_editor=lambda *args,**kwargs:IngestPage._run_data_editor(fake,*args,**kwargs)

    IngestPage.open_data_editor(fake)

    assert captured["available"] is True
    assert captured["preparation_complete"] is False
    assert captured["prepared_context"] is prepared_context
    assert fake._editor_queue_tab_index==2
    fake._queue_source_correction_handoff.assert_called_once_with(scope)


def test_ingest_return_reloads_exact_image_and_reopens_tag_manager(tmp_path):
    from qt_app.ingest_page import IngestPage

    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic image")
    fake=SimpleNamespace(
        images=[image],_state_cache={image:object()},
        _reopen_editor_after_inspection=False,
        _clear_editor_prefetch=Mock(),select_image=Mock(),
    )
    fake._current_ingest_image=lambda value:IngestPage._current_ingest_image(
        fake,value,
    )
    scope={
        "image":str(image),
        "return_context":{"workspace":"ingest.tag_manager"},
    }

    assert IngestPage.resume_source_correction_return(fake,scope)

    assert image not in fake._state_cache
    assert fake._reopen_editor_after_inspection is True
    fake._clear_editor_prefetch.assert_called_once_with()
    fake.select_image.assert_called_once_with(str(image.resolve()))


def test_main_window_returns_ingest_handoff_to_fresh_editor_context(tmp_path):
    from qt_app.main_window import TagManagerWindow

    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic image")

    class Navigation:
        row=1

        def setCurrentRow(self,value):
            self.row=value

        def currentRow(self):
            return self.row

    ingest=SimpleNamespace(
        consume_source_correction_handoff=Mock(return_value=image.resolve()),
        source_correction_image_is_current=Mock(return_value=True),
        resume_source_correction_return=Mock(return_value=True),
    )
    dataset=SimpleNamespace(
        open_ingest_source_correction=Mock(return_value=True),
    )
    fake=SimpleNamespace(
        ingest_page=ingest,dataset_page=dataset,navigation=Navigation(),
        _ensure_page=Mock(),
    )
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
        "origin":"ingest.universal_editor.tag_manager",
    }

    assert TagManagerWindow.open_ingest_source_correction(fake,scope)

    # The already open Dataset is reused without a second preparation handoff.
    fake._ensure_page.assert_not_called()
    routed_scope,guard=dataset.open_ingest_source_correction.call_args.args
    assert routed_scope["image"]==str(image.resolve())
    assert guard==ingest.source_correction_image_is_current
    assert fake.navigation.currentRow()==1
    ingest.resume_source_correction_return.assert_called_once_with(routed_scope)


def test_main_window_keeps_contextual_projection_open_until_explicit_return(
    tmp_path,
):
    from qt_app.main_window import TagManagerWindow

    image=tmp_path/"incoming.png"; image.write_bytes(b"synthetic image")

    class Navigation:
        row=1

        def setCurrentRow(self,value):
            self.row=value

        def currentRow(self):
            return self.row

    ingest=SimpleNamespace(
        consume_source_correction_handoff=Mock(return_value=image.resolve()),
        source_correction_image_is_current=Mock(return_value=True),
        resume_source_correction_return=Mock(return_value=True),
    )
    dataset=SimpleNamespace(
        open_ingest_source_correction=Mock(return_value=True),
        has_contextual_projection_handoff=Mock(return_value=True),
    )
    fake=SimpleNamespace(
        ingest_page=ingest,dataset_page=dataset,navigation=Navigation(),
        _ensure_page=Mock(),
    )
    fake._return_ingest_source_correction=MethodType(
        TagManagerWindow._return_ingest_source_correction,fake,
    )
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
        "origin":"ingest.universal_editor.tag_manager",
    }

    assert TagManagerWindow.open_ingest_source_correction(fake,scope)
    assert fake.navigation.currentRow()==2
    ingest.resume_source_correction_return.assert_not_called()

    returned={**scope,"image":str(image.resolve())}
    assert TagManagerWindow._return_ingest_source_correction(fake,returned)
    assert fake.navigation.currentRow()==1
    ingest.resume_source_correction_return.assert_called_once_with(returned)


def test_dataset_accepts_only_live_ingest_context_and_rechecks_before_apply(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    settings=AppSettings(external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF)

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action=""

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )
    fake._open_source_correction_scope=MethodType(
        DatasetPage._open_source_correction_scope,fake,
    )
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
        "origin":"ingest.universal_editor.tag_manager",
    }
    guard=Mock(side_effect=(True,True))

    assert DatasetPage.open_ingest_source_correction(fake,scope,guard)

    assert guard.call_count==2
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==(
        "blue eyes, solo"
    )
    fake.refresh_requested.emit.assert_not_called()


def test_dataset_holds_ingest_scope_that_changes_during_preview(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    source=image.with_suffix(".txt"); original=source.read_bytes()

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[]),
        settings=AppSettings(
            external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
        ),
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )
    fake._open_source_correction_scope=MethodType(
        DatasetPage._open_source_correction_scope,fake,
    )
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
        "origin":"ingest.universal_editor.tag_manager",
    }

    assert DatasetPage.open_ingest_source_correction(
        fake,scope,Mock(side_effect=(True,False)),
    )

    assert source.read_bytes()==original
    assert notice.call_args.args[1]=="Source correction scope changed"
    assert "current Ingest inventory" in notice.call_args.args[2]


def test_dataset_applies_only_the_frozen_source_correction(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    settings=AppSettings(external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF)
    captured={}

    class ProtectionDialog:
        action="continue"
        backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"
        privacy_confirmation=None

        def __init__(self,plan,*_args,**_kwargs):
            captured["plan"]=plan

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action=""

        def __init__(self,result,*_args,**_kwargs):
            captured["result"]=result

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )
    scope={
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    }

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,scope)

    assert captured["plan"].image==image.resolve()
    assert captured["plan"].value=="red hair"
    assert captured["result"].status=="complete"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==(
        "blue eyes, solo"
    )
    assert ImageRecord(image).annotation.sdxl_tags==["red hair"]
    fake.refresh_requested.emit.assert_called_once_with()


def test_dataset_applies_exact_txt_description_source_correction(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    source.write_text("A careful whole-image description.",encoding="utf-8")

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,plan,*_args,**_kwargs):
            assert plan.value_kind=="description"

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action=""

        def __init__(self,result,*_args,**_kwargs):
            assert result.status=="complete"

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),
        settings=AppSettings(
            external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
        ),
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"description",
        "value":"A careful whole-image description.",
        "meaning":"source_only",
    })
    assert source.read_text(encoding="utf-8")==""
    assert ImageRecord(image).annotation.sdxl_tags==["red hair"]
    fake.refresh_requested.emit.assert_called_once_with()


def test_dataset_dispatches_exact_managed_metadata_scope(monkeypatch,tmp_path):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    captured={}
    decision=ExternalWriteDecision.from_values(backup_enabled=False)
    plan=ManagedMetadataCorrectionPlan(
        image=image.resolve(),source_path=image.resolve(),
        source_kind="managed_metadata",source_field="XMP:Subject",
        value_kind="tag",value="red hair",disposition="change",
        detail="Remove one exact managed value.",write_decision=decision,
    )

    class Service:
        def __init__(self,*_args,**_kwargs):
            pass

        def plan(self,*args,**kwargs):
            captured["plan_args"]=(args,kwargs)
            captured["plan"]=replace(
                plan,write_decision=kwargs["write_decision"],
            )
            return captured["plan"]

        def apply(self,actual,execution=None):
            captured["applied"]=(actual,execution)
            return ManagedMetadataCorrectionResult(
                "complete","Changed",image.resolve(),
                value_kind="tag",source_field="XMP:Subject",
            )

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**kwargs):
            captured["protection"]=kwargs

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,actual,*_args,**_kwargs):
            assert actual is captured["plan"]

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action=""

        def __init__(self,result,*_args,**_kwargs):
            captured["result"]=result

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(dataset_module,"ManagedMetadataCorrectionService",Service)
    monkeypatch.setattr(dataset_module,"MetadataSyncService",Mock())
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),
        settings=AppSettings(
            external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
        ),
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"managed_metadata",
        "source_field":"XMP:Subject","value_kind":"tag",
        "value":"red hair","meaning":"source_only",
    })
    assert captured["protection"]=={
        "source_kind":"managed_metadata","value_kind":"tag",
    }
    assert captured["plan_args"][1]["source_field"]=="XMP:Subject"
    assert captured["applied"][0] is captured["plan"]
    assert captured["result"].source_kind=="managed_metadata"
    fake.refresh_requested.emit.assert_called_once_with()


def test_source_correction_projection_choice_routes_without_writing_txt(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    before=image.with_suffix(".txt").read_bytes()

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="projection_exclusion"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    route=Mock(return_value=True)
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),
        settings=AppSettings(external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF),
        state=SimpleNamespace(knowledge=None),
        open_automation=SimpleNamespace(emit=Mock()),
        _open_projection_exclusion_scope=route,
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    })

    route.assert_called_once_with(
        image.resolve(),"red hair",contextual_guard=None,return_scope=None,
    )
    assert image.with_suffix(".txt").read_bytes()==before


def test_dataset_applies_protected_paired_false_fact_correction(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ALWAYS,
        external_write_backup_directory=str(tmp_path/"protected"),
    )
    captured={}

    class ProtectionDialog:
        action="continue"; backup_enabled=True

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="paired_image_knowledge"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action=""

        def __init__(self,result,*_args,**_kwargs):
            captured["result"]=result

        def exec(self):
            return QDialog.Rejected

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    })

    assert captured["result"].status=="complete"
    assert captured["result"].meaning=="paired_image_knowledge"
    assert "red hair" not in ImageRecord(image).annotation.all_structured_tags()
    assert ImageRecord(image).annotation.confirmed_absent==["red hair"]
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==(
        "blue eyes, solo"
    )
    fake.refresh_requested.emit.assert_called_once_with()


def test_dataset_applies_protected_paired_false_description_correction(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    description="A careful whole-image description."
    image.with_suffix(".txt").write_text(description,encoding="utf-8")
    record=ImageRecord(image)
    record.annotation.plain_language=[description]
    record.modified=True; record.save_sidecar(force=True)
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ALWAYS,
        external_write_backup_directory=str(tmp_path/"protected"),
    )
    captured={}

    class ProtectionDialog:
        action="continue"; backup_enabled=True
        def __init__(self,*_args,**_kwargs): pass
        def exec(self): return QDialog.Accepted

    class PlanDialog:
        action="paired_image_knowledge"; privacy_confirmation=None
        def __init__(self,plan,*_args,**_kwargs):
            assert plan.value_kind=="description"
            assert plan.paired_disposition=="change"
        def exec(self): return QDialog.Accepted

    class ResultDialog:
        action=""
        def __init__(self,result,*_args,**_kwargs):
            captured["result"]=result
        def exec(self): return QDialog.Rejected

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"description","value":description,
        "meaning":"source_only",
    })
    assert captured["result"].status=="complete"
    assert captured["result"].value_kind=="description"
    assert image.with_suffix(".txt").read_text(encoding="utf-8")==""
    saved=ImageRecord(image).annotation
    assert saved.plain_language==[]
    assert saved.source["rejected_descriptions"]==[description]


def test_dataset_dispatches_protected_paired_managed_metadata(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ALWAYS,
        external_write_backup_directory=str(tmp_path/"protected"),
    )
    captured={}

    class Service:
        def __init__(self,*_args,**kwargs):
            captured["knowledge"]=kwargs.get("knowledge")
        def plan(self,image_value,value,**kwargs):
            return ManagedMetadataCorrectionPlan(
                image=image_value.resolve(),
                source_path=image_value.resolve(),
                source_kind="managed_metadata",
                source_field=kwargs["source_field"],
                value_kind=kwargs["value_kind"],value=value,
                disposition="change",detail="Remove exact value.",
                confirmed_in_image_knowledge=True,
                write_decision=kwargs["write_decision"],
                paired_disposition="change",
                paired_detail="Remove both exact values.",
                paired_recovery_plan=object(),
            )
        def apply(self,plan,execution=None,*,meaning="source_only"):
            captured["meaning"]=meaning
            return ManagedMetadataCorrectionResult(
                "complete","Changed both",plan.source_path,
                source_kind="managed_metadata",value_kind=plan.value_kind,
                source_field=plan.source_field,meaning=meaning,
            )

    class ProtectionDialog:
        action="continue"; backup_enabled=True
        def __init__(self,*_args,**_kwargs): pass
        def exec(self): return QDialog.Accepted

    class PlanDialog:
        action="paired_image_knowledge"; privacy_confirmation=None
        def __init__(self,*_args,**_kwargs): pass
        def exec(self): return QDialog.Accepted

    class ResultDialog:
        action=""
        def __init__(self,result,*_args,**_kwargs):
            captured["result"]=result
        def exec(self): return QDialog.Rejected

    monkeypatch.setattr(dataset_module,"ManagedMetadataCorrectionService",Service)
    monkeypatch.setattr(dataset_module,"MetadataSyncService",Mock())
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge="knowledge"),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"managed_metadata",
        "source_field":"XMP:Subject","value_kind":"tag",
        "value":"red hair","meaning":"source_only",
    })
    assert captured["knowledge"]=="knowledge"
    assert captured["meaning"]=="paired_image_knowledge"
    assert captured["result"].source_kind=="managed_metadata"


def test_dataset_projection_exclusion_saves_only_projection_decision(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QMessageBox
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    before=source.read_bytes()
    focus={}
    projection=Mock()
    projection.has_active_background_work.return_value=False
    def open_scope(_paths,**kwargs):
        focus.update(kwargs["focus"])
        return True
    projection.open_scope.side_effect=open_scope
    browse=object()
    tabs=Mock(); tabs.currentWidget.return_value=browse
    events=SimpleNamespace(publish=Mock())
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image],index=None),
        state=SimpleNamespace(knowledge=None,events=events),settings=AppSettings(),
        training_caption_projection=projection,
        workflow_tabs=tabs,_training_projection_return_widget=None,
        _projection_exclusion_scope={},_projection_exclusion_guard=None,
        _projection_exclusion_return_scope=None,header=Mock(),
    )
    fake._publish_editor_image_data_changed=MethodType(
        DatasetPage._publish_editor_image_data_changed,fake,
    )
    monkeypatch.setattr(
        dataset_module.QMessageBox,"question",Mock(return_value=QMessageBox.Yes),
    )

    assert DatasetPage._open_projection_exclusion_scope(
        fake,image,"red hair",
    )
    assert focus["image"]==str(image.resolve())
    assert focus["excluded"] is False

    DatasetPage._apply_projection_exclusion(fake,{
        **focus,"exclude":True,
    })

    saved=ImageRecord(image)
    assert saved.annotation.sdxl_tags==["red hair"]
    assert saved.annotation.export_excluded==["red hair"]
    assert source.read_bytes()==before
    projection.update_projection_exclusion.assert_called_once()
    events.publish.assert_called_once()
    assert events.publish.call_args.kwargs["source"]==(
        "training_projection_exclusion"
    )


def test_ingest_projection_exclusion_rechecks_context_after_confirmation(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QMessageBox
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    before=image.with_suffix(".tags.json").read_bytes()
    focus={}
    projection=Mock()
    projection.has_active_background_work.return_value=False
    def open_scope(_paths,**kwargs):
        focus.update(kwargs["focus"])
        return True
    projection.open_scope.side_effect=open_scope
    tabs=Mock(); tabs.currentWidget.return_value=object()
    guard=Mock(side_effect=(True,True,False))
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[],index=None),
        state=SimpleNamespace(knowledge=None,events=None),settings=AppSettings(),
        training_caption_projection=projection,workflow_tabs=tabs,
        _training_projection_return_widget=None,
        _projection_exclusion_scope={},_projection_exclusion_guard=None,
        _projection_exclusion_return_scope=None,header=Mock(),
    )
    monkeypatch.setattr(
        dataset_module.QMessageBox,"question",Mock(return_value=QMessageBox.Yes),
    )
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)

    assert DatasetPage._open_projection_exclusion_scope(
        fake,image,"red hair",contextual_guard=guard,
        return_scope={"image":str(image)},
    )
    DatasetPage._apply_projection_exclusion(fake,{**focus,"exclude":True})

    assert guard.call_count==3
    assert image.with_suffix(".tags.json").read_bytes()==before
    assert notice.call_args.args[1]=="Training projection scope changed"
    projection.update_projection_exclusion.assert_not_called()


def test_dataset_projection_exclusion_rechecks_membership_after_confirmation(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QMessageBox
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path).resolve()
    before=image.with_suffix(".tags.json").read_bytes()
    dataset=SimpleNamespace(images=[image],index=None)
    fake=SimpleNamespace(
        dataset=dataset,state=SimpleNamespace(knowledge=None),settings=AppSettings(),
        training_caption_projection=Mock(),
        _projection_exclusion_scope={
            "image":str(image),"value":"red hair","contextual":False,
        },
        _projection_exclusion_guard=None,
    )
    def confirm(*_args,**_kwargs):
        dataset.images=[]
        return QMessageBox.Yes
    monkeypatch.setattr(dataset_module.QMessageBox,"question",confirm)
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)

    DatasetPage._apply_projection_exclusion(fake,{
        "image":str(image),"value":"red hair","exclude":True,
    })

    assert image.with_suffix(".tags.json").read_bytes()==before
    assert notice.call_args.args[1]=="Training projection scope changed"


def test_dataset_immediate_restore_refreshes_once_and_restores_exact_txt(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    original=image.with_suffix(".txt").read_bytes()
    settings=AppSettings(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_ALWAYS,
        external_write_backup_directory=str(tmp_path/"protected"),
    )

    class ProtectionDialog:
        action="continue"; backup_enabled=True

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class ResultDialog:
        action="restore"

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    monkeypatch.setattr(
        dataset_module,"SourceCorrectionResultDialog",ResultDialog,
    )
    monkeypatch.setattr(dataset_module.QMessageBox,"information",Mock())
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    })

    assert image.with_suffix(".txt").read_bytes()==original
    fake.refresh_requested.emit.assert_called_once_with()


def test_dataset_holds_preview_when_library_privacy_role_changes(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=_source_fixture(tmp_path)
    source=image.with_suffix(".txt")
    original=source.read_bytes()
    local=LibraryProfileRegistry((LibraryProfile.create(
        "Private",image.parent,LibraryRole.LOCAL_ONLY,
    ),))
    shared=LibraryProfileRegistry((LibraryProfile.create(
        "Shared",image.parent,LibraryRole.NETWORK_SHARED,
    ),))
    settings=SimpleNamespace(
        external_write_backup_mode=EXTERNAL_WRITE_BACKUP_OFF,
        external_write_backup_directory="",
        library_registry=Mock(side_effect=(local,shared)),
    )

    class ProtectionDialog:
        action="continue"; backup_enabled=False

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    class PlanDialog:
        action="apply"; privacy_confirmation=None

        def __init__(self,*_args,**_kwargs):
            pass

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(
        dataset_module,"SourceCorrectionProtectionDialog",ProtectionDialog,
    )
    monkeypatch.setattr(dataset_module,"SourceCorrectionPlanDialog",PlanDialog)
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)
    fake=SimpleNamespace(
        dataset=SimpleNamespace(images=[image]),settings=settings,
        state=SimpleNamespace(knowledge=None),
        refresh_requested=SimpleNamespace(emit=Mock()),
        open_automation=SimpleNamespace(emit=Mock()),
    )

    assert dataset_module.DatasetPage._open_source_correction_scope(fake,{
        "image":str(image),"source_kind":"training_txt",
        "value_kind":"tag","value":"red hair","meaning":"source_only",
    })

    assert source.read_bytes()==original
    assert notice.call_args.args[1]=="Source correction protection changed"
    fake.refresh_requested.emit.assert_not_called()


def _source_editor(monkeypatch,tmp_path):
    from core import CharacterDatabase
    from qt_app.image_data_editor import ImageDataEditor
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=_source_fixture(tmp_path)
    image.with_suffix(".txt").write_text(
        "red hair, blue eyes",encoding="utf-8",
    )
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in ("red hair","blue eyes"):
        knowledge.add_known_tag(value,category="appearance")
    knowledge.save()
    record=ImageRecord(image)
    report=ImageEvidenceInspector(knowledge=knowledge).inspect(
        image,include_metadata=False,
    )
    characters=CharacterDatabase(tmp_path/"characters")
    characters.load()
    editor=ImageDataEditor(
        record,report,AppSettings(),knowledge=knowledge,
        characters=characters,allow_ai=False,image_knowledge_only=True,
        source_correction_available=True,
    )
    return editor


def test_universal_editor_exposes_exact_txt_action_for_confirmed_and_pending_tags(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.image_data_editor import ImageDataEditor

    confirmed=_source_editor(monkeypatch,tmp_path/"confirmed")
    pending=_source_editor(monkeypatch,tmp_path/"pending")
    try:
        confirmed.tag_chips.select_values(("red hair",))
        confirmed._update_confirmed_tag_actions()
        assert confirmed.remove_confirmed_from_training_txt_button.isEnabled()
        confirmed.remove_confirmed_from_training_txt_button.click()
        assert confirmed.result()==ImageDataEditor.REQUEST_SOURCE_CORRECTION
        assert confirmed.source_correction_scope=={
            "image":str(confirmed.record.image_path),
            "source_kind":"training_txt","value_kind":"tag",
            "value":"red hair","meaning":"source_only",
            "origin":"universal_editor.tag_manager",
            "return_context":{
                "image":str(confirmed.record.image_path),
                "workspace":"tag_manager","selected_value":"red hair",
                "queue_index":0,"queue_count":1,
            },
        }

        pending._pending_tag_selection_changed(("blue eyes",))
        assert pending.remove_pending_from_training_txt_button.isEnabled()
        pending.remove_pending_from_training_txt_button.click()
        assert pending.result()==ImageDataEditor.REQUEST_SOURCE_CORRECTION
        assert pending.source_correction_scope["value"]=="blue eyes"
    finally:
        confirmed.close(); pending.close(); app.processEvents()


def test_universal_editor_keeps_txt_and_metadata_source_actions_independent(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from core import CharacterDatabase
    from core.source_inspection import EvidenceSource,ImageEvidenceReport
    from qt_app.image_data_editor import ImageDataEditor
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=_source_fixture(tmp_path)
    knowledge=TagDatabase(tmp_path/"tags.json")
    for value in ("red hair","blue eyes"):
        knowledge.add_known_tag(value,category="appearance")
    knowledge.save()
    description="A careful whole-image description."
    report=ImageEvidenceReport(image,[
        EvidenceSource(
            "TXT caption",available=True,
            tags=["red hair","blue eyes"],plain_language=[description],
            raw_text=f"red hair, blue eyes\n\n{description}",
        ),
        EvidenceSource(
            "Image metadata",available=True,
            tags=["red hair","blue eyes"],plain_language=[description],
            tag_fields={"Subject":["red hair","blue eyes"]},
            description_fields={"Description":description},
        ),
    ])
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()

    tag_editor=ImageDataEditor(
        ImageRecord(image),report,AppSettings(),knowledge=knowledge,
        characters=characters,allow_ai=False,image_knowledge_only=True,
        source_correction_available=True,
    )
    description_editor=ImageDataEditor(
        ImageRecord(image),report,AppSettings(),knowledge=knowledge,
        characters=characters,allow_ai=False,image_knowledge_only=True,
        source_correction_available=True,
    )
    try:
        tag_editor.tag_chips.select_values(("red hair",))
        tag_editor._update_confirmed_tag_actions()
        assert tag_editor.remove_confirmed_from_training_txt_button.isEnabled()
        assert tag_editor.remove_confirmed_from_metadata_button.isEnabled()
        tag_editor.remove_confirmed_from_metadata_button.click()
        assert tag_editor.result()==ImageDataEditor.REQUEST_SOURCE_CORRECTION
        assert tag_editor.source_correction_scope=={
            "image":str(image),"source_kind":"managed_metadata",
            "source_field":"XMP:Subject","value_kind":"tag",
            "value":"red hair","meaning":"source_only",
            "origin":"universal_editor.tag_manager",
            "return_context":{
                "image":str(image),"workspace":"tag_manager",
                "selected_value":"red hair","queue_index":0,
                "queue_count":1,
            },
        }

        row=description_editor.description_suggestions.topLevelItem(0)
        assert row is not None
        row.setSelected(True); description_editor._update_suggestion_actions()
        assert (
            description_editor
            .remove_pending_description_from_training_txt_button.isEnabled()
        )
        assert (
            description_editor
            .remove_pending_description_from_metadata_button.isEnabled()
        )
        description_editor.remove_pending_description_from_metadata_button.click()
        assert description_editor.result()==ImageDataEditor.REQUEST_SOURCE_CORRECTION
        assert description_editor.source_correction_scope["source_field"]==(
            "XMP:Description"
        )
        assert description_editor.source_correction_scope["value_kind"]==(
            "description"
        )
        assert description_editor.source_correction_scope["origin"]==(
            "universal_editor.descriptions"
        )
        assert description_editor.source_correction_scope["return_context"][
            "workspace"
        ]=="descriptions"
    finally:
        tag_editor.close(); description_editor.close(); app.processEvents()


def test_universal_editor_does_not_offer_txt_action_for_another_source(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from core.source_inspection import EvidenceSource,ImageEvidenceReport
    from core import CharacterDatabase
    from qt_app.image_data_editor import ImageDataEditor
    import qt_app.image_data_editor as editor_module

    monkeypatch.setattr(
        editor_module,"CATEGORIES_PATH",tmp_path/"categories.json",
    )
    image=tmp_path/"sample.png"; image.write_bytes(b"synthetic image")
    record=ImageRecord(image)
    knowledge=TagDatabase(tmp_path/"tags.json")
    knowledge.add_known_tag("blue eyes",category="appearance")
    knowledge.save()
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    report=ImageEvidenceReport(image,[
        EvidenceSource("Image metadata",available=True,tags=["blue eyes"]),
    ])
    editor=ImageDataEditor(
        record,report,AppSettings(),knowledge=knowledge,
        characters=characters,allow_ai=False,image_knowledge_only=True,
    )
    try:
        editor._pending_tag_selection_changed(("blue eyes",))
        assert editor.remove_pending_from_training_txt_button.isHidden()
        assert not editor.remove_pending_from_training_txt_button.isEnabled()
    finally:
        editor.close(); app.processEvents()
