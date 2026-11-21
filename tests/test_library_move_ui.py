from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest

from core import (
    CharacterDatabase,DestinationSafetyDecision,ImageRecord,ImageWorkflowState,
    LibraryBoundaryDecision,
    LIBRARY_NAMING_IMAGE_HASH,LIBRARY_NAMING_KEEP,
    LibraryMovePlan,LibraryMovePlanItem,LibraryMovePlanningService,LibraryMoveProtectionService,LibraryProfile,
    LibraryProfileRegistry,LibraryRole,MoveHistoryService,TransferMember,
    TransferRecoveryRequired,VerifiedTransferPlan,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_local_only_preview_describes_safety_as_library_readiness(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from qt_app.library_move_dialog import LibraryMovePreviewDialog
    state=ImageWorkflowState("reviewed","green","Image Knowledge complete","Ready",100,True)
    destination=LibraryProfile.create("Private library",tmp_path/"library",LibraryRole.LOCAL_ONLY)
    safety=DestinationSafetyDecision("ready","general","Confirmed rating",(),
        destination.share_safety_policy,"synthetic-policy","0"*64)
    item=LibraryMovePlanItem(tmp_path/"synthetic.png",state,Path(destination.root),.75,
        safety=safety,skipped_levels=("Visual style",))
    dialog=LibraryMovePreviewDialog(LibraryMovePlan([item],destination_profile=destination),
        include_projection_options=False)
    dialog.show(); app.processEvents()
    try:
        row=dialog.tree.topLevelItem(0)
        assert row.text(5)=="Ready for this Local Only library"
        assert "Ready to share" not in row.data(5,Qt.AccessibleTextRole)
        assert dialog.automatic_note.text()==(
            "Handled automatically: 1 image has missing organization details "
            "and uses the nearest known folder in this library."
        )
    finally:
        dialog.close()


def test_policy_warning_preview_allows_deliberate_move_and_keeps_privacy_gate(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.library_move_dialog import LibraryMovePreviewDialog
    state=ImageWorkflowState("reviewed","green","Image Knowledge complete","Ready",100,True)
    destination=LibraryProfile.create("Cloud",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED)
    item=LibraryMovePlanItem(tmp_path/"synthetic.png",state,Path(destination.root),.99,
        safety=DestinationSafetyDecision("ready_with_warning","explicit","Confirmed rating",
            ("Explicit exceeds the destination's Questionable limit.",),
            destination.share_safety_policy,"synthetic-policy","synthetic-hash"))
    plan=LibraryMovePlan(items=[item],destination_profile=destination)
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    dialog.resize(1180,760); dialog.show(); app.processEvents()
    try:
        assert not plan.pending and plan.safety_warnings==[item]
        assert dialog.ready_button.isEnabled()
        assert dialog.ready_button.text()=="Move with Warnings"
        assert "Explicit exceeds" in dialog.safety_warning.text()
        assert not dialog.review_button.isEnabled()
        assert dialog.rect().contains(dialog.buttons.geometry())
        assert dialog.tree.height()>100
        dialog.grab().save(str(tmp_path/"policy-warning.png"))
        dialog.ready_button.click()
        assert dialog.action=="ready"
    finally:
        dialog.close()
    plan.boundary_decision=LibraryBoundaryDecision(True,True,"Synthetic exact crossing.")
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    assert not dialog.ready_button.isEnabled()
    dialog.boundary_confirmation.setChecked(True)
    assert dialog.ready_button.isEnabled()
    dialog.close()


def test_named_library_destination_dialog_explains_selected_storage_role(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.library_profile_dialog import LibraryDestinationDialog

    private=LibraryProfile.create(
        "Private Studio",tmp_path/"private",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Team NAS",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    dialog=LibraryDestinationDialog(
        LibraryProfileRegistry((private,shared)),
        active_library_id=shared.stable_id,source_count=3,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.destination.currentData()==shared.stable_id
        assert "Team NAS" in dialog.destination.currentText()
        assert str(tmp_path/"shared") in dialog.root.text()
        assert "Shared destination" in dialog.guidance.text()
        assert "verified copy" in dialog.guidance.text()
        assert dialog.naming.currentData()==LIBRARY_NAMING_IMAGE_HASH
        assert "full image SHA-256" in dialog.guidance.text()
        assert not dialog.storage_details.isVisible()
        dialog.details_toggle.click(); app.processEvents()
        assert dialog.storage_details.isVisible()
        assert "shared storage" in dialog.storage_details.text()
        assert "full SHA-256" in dialog.storage_details.text()
        assert dialog.continue_button.isEnabled()
        assert dialog.continue_button.text()=="Review Move…"
    finally:
        dialog.close(); app.processEvents()


def test_named_library_open_dialog_treats_personal_and_shared_as_peer_collections(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.library_profile_dialog import LibraryOpenDialog

    private=LibraryProfile.create(
        "Personal Collection",tmp_path/"personal",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Friends Drive",tmp_path/"friends",LibraryRole.CLOUD_SYNCED,
    )
    dialog=LibraryOpenDialog(
        LibraryProfileRegistry((private,shared)),active_library_id=private.stable_id,
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.library.count()==2
        assert "Personal Collection" in dialog.library.currentText()
        assert "current" in dialog.library.currentText()
        shared_index=dialog.library.findData(shared.stable_id)
        dialog.library.setCurrentIndex(shared_index); app.processEvents()
        assert "Friends Drive" in dialog.library.currentText()
        assert str(tmp_path/"friends") in dialog.root.text()
        assert "virtual drive" in dialog.guidance.text().casefold()
        assert "available offline work normally" in dialog.guidance.text().casefold()
        assert "does not mix" in next(
            label.text() for label in dialog.findChildren(type(dialog.guidance))
            if "same Dataset tools" in label.text()
        )
        dialog.accept()
        assert dialog.result()==QDialog.Accepted
        assert dialog.profile==shared
    finally:
        dialog.close(); app.processEvents()


def test_library_scope_dialog_defaults_to_all_and_supports_persistent_subset(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog
    from qt_app.library_profile_dialog import LibraryScopeDialog

    private=LibraryProfile.create(
        "Personal Collection",tmp_path/"personal",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Friends Drive",tmp_path/"friends",LibraryRole.CLOUD_SYNCED,
    )
    registry=LibraryProfileRegistry((private,shared))
    dialog=LibraryScopeDialog(
        registry,default_library_id=private.stable_id,
        counts_by_id={private.stable_id:4,shared.stable_id:7},
    )
    dialog.show(); app.processEvents()
    try:
        assert dialog.all_libraries.isChecked()
        assert "2 collections" in dialog.summary.text()
        assert "11 known" in dialog.summary.text()
        dialog.all_libraries.setChecked(False)
        dialog.libraries.item(0).setCheckState(Qt.Unchecked)
        app.processEvents()
        assert "1 of 2 collections" in dialog.summary.text()
        dialog.accept()
        assert dialog.result()==QDialog.Accepted
        assert dialog.scope_library_ids==(shared.stable_id,)
    finally:
        dialog.close(); app.processEvents()


def test_first_library_scope_has_one_clear_folder_action(monkeypatch):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    from qt_app.library_profile_dialog import LibraryScopeDialog

    dialog=LibraryScopeDialog(LibraryProfileRegistry(()))
    dialog.show(); app.processEvents()
    try:
        assert dialog.windowTitle()=="Choose Your First Image Library"
        assert not dialog.all_libraries.isVisible()
        assert not dialog.libraries.isVisible()
        assert not dialog.summary.isVisible()
        assert dialog.choose_folder_button.isVisible()
        assert dialog.choose_folder_button.text()=="Choose Library Folder…"
        assert not dialog.apply_button.isVisible()
        QTest.mouseClick(dialog.choose_folder_button,Qt.LeftButton)
        assert dialog.result()==QDialog.Accepted and dialog.choose_folder
    finally:
        dialog.close();app.processEvents()


def test_main_window_library_filter_changes_scope_without_switching_default_or_scanning(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QDialog,QFileDialog
    from core import AppSettings
    import qt_app.main_window as main_window_module

    private_root=tmp_path/"personal"; shared_root=tmp_path/"friends"
    private_root.mkdir(); shared_root.mkdir()
    private=LibraryProfile.create(
        "Personal Collection",private_root,LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Friends Drive",shared_root,LibraryRole.CLOUD_SYNCED,
    )
    settings=AppSettings()
    settings.set_library_registry(
        LibraryProfileRegistry((private,shared)),active_library_id=private.stable_id,
    )
    settings.save=Mock()

    class AcceptedSharedLibraryFilter:
        def __init__(self,*_args,**_kwargs):
            self.choose_folder=False
            self.scope_library_ids=(shared.stable_id,)

        def exec(self):
            return QDialog.Accepted

    monkeypatch.setattr(main_window_module,"LibraryScopeDialog",AcceptedSharedLibraryFilter)
    folder_picker=Mock(return_value="")
    monkeypatch.setattr(QFileDialog,"getExistingDirectory",folder_picker)
    dataset=SimpleNamespace(profile_managers=lambda:(),configure=Mock())
    window=SimpleNamespace(
        settings=settings,state=SimpleNamespace(dataset=dataset),
        _library_scope_changed=Mock(),
    )

    main_window_module.TagManagerWindow.choose_library(window)

    assert settings.active_library_id==private.stable_id
    assert settings.working_directory==str(private_root)
    assert settings.library_scope_ids==[shared.stable_id]
    settings.save.assert_called_once()
    folder_picker.assert_not_called()
    dataset.configure.assert_called_once()
    window._library_scope_changed.assert_called_once()


def test_library_refresh_queues_each_included_peer_manager(monkeypatch,tmp_path):
    from core import AppSettings,FederatedDatasetManager
    from qt_app.main_window import TagManagerWindow

    private=LibraryProfile.create(
        "Personal Collection",tmp_path/"personal",LibraryRole.LOCAL_ONLY,
    )
    shared=LibraryProfile.create(
        "Friends Drive",tmp_path/"friends",LibraryRole.CLOUD_SYNCED,
    )
    registry=LibraryProfileRegistry((private,shared))
    settings=AppSettings()
    settings.set_library_registry(registry,active_library_id=private.stable_id)
    dataset=FederatedDatasetManager(
        registry,preferred_library_id=private.stable_id,
    )
    state=SimpleNamespace(dataset=dataset,begin_long_operation=Mock(return_value=(True,"")))
    window=SimpleNamespace(
        settings=settings,state=state,_scan_thread=None,
        _library_scan_active=False,_last_library_outcome="",
        _update_recommended=Mock(),_start_next_library_refresh=Mock(),
        _refresh_library_scope_label=Mock(),
        choose_library=Mock(),
    )

    TagManagerWindow.refresh_library(window,restore_cached=True)

    assert window._library_refresh_queue==[
        private.stable_id,shared.stable_id,
    ]
    assert dataset.manager(private.stable_id) is not dataset.manager(shared.stable_id)
    state.begin_long_operation.assert_called_once_with(
        "library","Opening remembered libraries",resource="io",exclusive=False,
    )
    window._refresh_library_scope_label.assert_called_once()
    window._start_next_library_refresh.assert_called_once()


def test_dataset_header_keeps_filtered_named_library_identity_visible(monkeypatch,tmp_path):
    _app(monkeypatch)
    from qt_app.dataset_page import DatasetPage

    profile=LibraryProfile.create(
        "Friends Drive",tmp_path/"friends",LibraryRole.CLOUD_SYNCED,
    )
    header=SimpleNamespace(set_context=Mock())
    page=SimpleNamespace(
        settings=SimpleNamespace(library_profile_for_path=Mock(return_value=profile)),
        header=header,batch_selected={"old"},apply_filters=Mock(),
        workflow_states=SimpleNamespace(context_fingerprint=lambda:"synthetic-context"),
        _sync_exception_storage_state=Mock(),
        _invalidate_workflow_work=Mock(),_invalidate_editor_load=Mock(),
        _restore_persisted_workflow_states=Mock(),
        _sync_dataset_filter_options=Mock(),
    )
    dataset=SimpleNamespace(
        scoped_profile_managers=lambda:iter(((profile,SimpleNamespace(root=None)),)),
        explicit_scope_library_ids=(profile.stable_id,),
        images=[tmp_path/"friends"/"one.png"],
    )

    DatasetPage.set_dataset(page,dataset)

    header.set_context.assert_called_once_with(
        "Friends Drive — Cloud Drive / Synced Folder — 1 image(s)"
    )
    assert page.dataset is dataset
    assert page.batch_selected==set()
    page._invalidate_workflow_work.assert_called_once()
    page._invalidate_editor_load.assert_called_once()
    page._restore_persisted_workflow_states.assert_not_called()
    page._sync_dataset_filter_options.assert_called_once()
    page.apply_filters.assert_called_once()
    page._sync_exception_storage_state.assert_called_once()


def test_shared_image_card_shows_named_source_library(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.gallery import ImageCard,set_library_identity_resolver

    profile=LibraryProfile.create(
        "Friends Drive",tmp_path/"friends",LibraryRole.CLOUD_SYNCED,
    )
    image=tmp_path/"friends"/"same-name.png"
    set_library_identity_resolver(
        lambda path:profile if Path(path)==image else None
    )
    card=ImageCard(image)
    card.show(); app.processEvents()
    try:
        assert card.library_label.text()=="Friends Drive"
        assert card.library_label.isVisible()
        assert "Cloud Drive / Synced Folder" in card.library_label.toolTip()
        assert "source library Friends Drive" in card.accessibleName()
    finally:
        card.close(); set_library_identity_resolver(None); app.processEvents()


def test_named_library_destination_dialog_returns_operation_only_naming_choice(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.library_profile_dialog import LibraryDestinationDialog

    profile=LibraryProfile.create(
        "Private Studio",tmp_path/"private",LibraryRole.LOCAL_ONLY,
    )
    dialog=LibraryDestinationDialog(
        LibraryProfileRegistry((profile,)),naming_policy=LIBRARY_NAMING_KEEP,
    )
    dialog.show(); app.processEvents()
    try:
        index=dialog.naming.findData(LIBRARY_NAMING_IMAGE_HASH)
        dialog.naming.setCurrentIndex(index); app.processEvents()
        assert "This choice applies to this move only" in dialog.guidance.text()
        assert "operation-only choice" in dialog.storage_details.text()
        assert "reusable default remains in Rules & Automation" in (
            dialog.storage_details.text()
        )
        dialog.accept()
        assert dialog.naming_policy==LIBRARY_NAMING_IMAGE_HASH
        assert dialog.result()==QDialog.Accepted
    finally:
        dialog.close(); app.processEvents()


def test_dataset_operation_naming_override_does_not_replace_reusable_default(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import qt_app.dataset_page as dataset_module

    image=tmp_path/"sample.png"; image.write_bytes(b"image")
    profile=LibraryProfile.create(
        "Studio",tmp_path/"studio",LibraryRole.LOCAL_ONLY,
    )
    registry=LibraryProfileRegistry((profile,))
    settings=SimpleNamespace(
        active_library_id=profile.stable_id,
        library_move_naming_policy=LIBRARY_NAMING_KEEP,
        library_registry=Mock(return_value=registry),save=Mock(),
    )
    destination=SimpleNamespace(
        exec=Mock(return_value=QDialog.Accepted),profile=profile,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    fake=SimpleNamespace(
        selected_paths=Mock(return_value=[image]),dataset=object(),
        settings=settings,
        _begin_library_move_preview=Mock(),
    )

    with (
        patch.object(dataset_module.DatasetPage,"_storage_writable",return_value=True),
        patch.object(dataset_module.DatasetPage,"_has_library_roots",return_value=True),
        patch.object(dataset_module,"LibraryDestinationDialog",return_value=destination),
    ):
        dataset_module.DatasetPage.move_selected_to_library(fake)

    settings.save.assert_not_called()
    assert settings.library_move_naming_policy==LIBRARY_NAMING_KEEP
    fake._begin_library_move_preview.assert_called_once_with(
        [image],profile,LIBRARY_NAMING_IMAGE_HASH,
    )


def test_move_preview_requires_separate_local_only_boundary_confirmation(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHeaderView,QLabel
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    image=tmp_path/"incoming"/"sample.png"
    image.parent.mkdir(); image.write_bytes(b"synthetic")
    destination_profile=LibraryProfile.create(
        "Team NAS",tmp_path/"shared",LibraryRole.NETWORK_SHARED,
    )
    target=tmp_path/"shared"/"general"/"sample.png"
    member=TransferMember(image,target,len(b"synthetic"),image.stat().st_mtime_ns)
    transfer=VerifiedTransferPlan(
        image,target.parent,(member,),"copy_remove","error",
        member.size,1_000_000,(),
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete",
        "No blocking issue was found.",90,True,
    )
    item=LibraryMovePlanItem(
        image,state,target.parent,.99,("Rating: general",),(),(),None,[],
        None,transfer,
    )
    boundary=LibraryBoundaryDecision(
        True,True,"This exact synthetic transfer crosses Local Only.",
    )
    plan=LibraryMovePlan([item],destination_profile,boundary)
    dialog=LibraryMovePreviewDialog(plan)
    dialog.show(); app.processEvents()
    try:
        assert dialog.destination_heading.text()=="Move 1 image to Team NAS"
        assert dialog.destination_heading.objectName()=="metricValue"
        assert dialog.destination_details.objectName()=="mutedLabel"
        assert str(destination_profile.root) in dialog.destination_details.text()
        assert str(destination_profile.root) in dialog.destination_details.toolTip()
        assert "Sources: Incoming images — Separate storage: 1" in dialog.help_button.help_text
        assert dialog.summary.text()=="1 selected  •  1 ready"
        assert dialog.summary.objectName()=="metricValue"
        assert "File naming:" in dialog.help_button.help_text
        assert "Nothing moves until you choose a scope." in dialog.help_button.help_text
        assert dialog.safety_note.accessibleName()=="Destination safety result"
        assert "exact image SHA-256" in dialog.safety_note.toolTip()
        assert not any(
            label.objectName()=="sectionTitle"
            for label in dialog.findChildren(QLabel)
        )
        header=dialog.tree.header()
        assert all(
            header.sectionResizeMode(column)!=QHeaderView.ResizeToContents
            for column in range(dialog.tree.columnCount())
        )
        assert dialog.tree.minimumHeight()>=160
        row=dialog.tree.topLevelItem(0)
        assert str(image) in row.toolTip(0)
        assert str(target) in row.toolTip(2)
        assert str(image) in row.data(0,Qt.AccessibleTextRole)
        assert str(target) in row.data(2,Qt.AccessibleTextRole)
        assert dialog.boundary_confirmation is not None
        assert "exact image families" in dialog.boundary_confirmation.text()
        assert not dialog.ready_button.isEnabled()
        assert not dialog.all_button.isEnabled()
        assert dialog.ready_button.text()=="Move Ready Only"
        assert dialog.ready_button.property("primary") is True
        assert "Confirm the Local Only boundary" in dialog.ready_button.toolTip()
        dialog.boundary_confirmation.setChecked(True); app.processEvents()
        assert dialog.boundary_confirmed()
        assert dialog.ready_button.isEnabled()
        assert dialog.all_button.isEnabled()
        assert "complete routes" in dialog.ready_button.toolTip()
        assert "exactly as listed" in dialog.all_button.toolTip()
        assert dialog.tree.topLevelItem(0).text(3).startswith("Verified copy/remove")
    finally:
        dialog.close(); app.processEvents()

    dataset_dialog=LibraryMovePreviewDialog(
        plan,source_context="the current library",include_projection_options=False,
    )
    dataset_dialog.show(); app.processEvents()
    try:
        assert dataset_dialog.sync_txt is None
        assert dataset_dialog.sync_metadata is None
        assert "stay in the current library" in dataset_dialog.help_button.help_text
    finally:
        dataset_dialog.close(); app.processEvents()


def test_move_preview_keeps_large_held_selection_scannable(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QAbstractItemView
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    source=tmp_path/"incoming"
    destination_root=tmp_path/"shared"
    source.mkdir(); destination_root.mkdir()
    destination_profile=LibraryProfile.create(
        "Google Drive",destination_root,LibraryRole.CLOUD_SYNCED,
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    items=[]
    for index in range(24):
        image=source/f"image-{index:02}.png"
        image.write_bytes(b"synthetic")
        target=destination_root/"explicit"/image.name
        member=TransferMember(
            image,target,image.stat().st_size,image.stat().st_mtime_ns,
        )
        transfer=VerifiedTransferPlan(
            image,target.parent,(member,),"copy_remove","error",
            member.size,1_000_000,(),
        )
        safety=DestinationSafetyDecision(
            "review_required","unknown","No confirmed rating",
            ("Review the missing synthetic safety information.",),
            destination_profile.share_safety_policy,"synthetic-policy",f"{index:064x}",
        )
        items.append(LibraryMovePlanItem(
            image,state,target.parent,.25,
            ("Missing values skipped to the nearest resolved parent",),
            (),(),None,[],None,transfer,safety,("Visual style","Species"),
        ))
    plan=LibraryMovePlan(
        items,destination_profile,LibraryBoundaryDecision(
            True,True,
            "These 24 exact synthetic image families cross the Local Only boundary.",
        ),LIBRARY_NAMING_IMAGE_HASH,
    )
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    dialog.show(); app.processEvents()
    try:
        assert dialog.summary.text()=="24 selected  •  24 need action"
        assert dialog.automatic_note.text()==(
            "Handled automatically: 24 images have missing organization details "
            "and use the nearest known folder in this library."
        )
        assert "Unsorted" not in dialog.help_button.help_text
        assert "nearest known folder" in dialog.automatic_note.text()
        assert dialog.tree.topLevelItem(0).text(4)==(
            "Skipped: Visual style, Species"
        )
        assert dialog.safety_note.text()==(
            "24 images need review before moving to this destination."
        )
        assert dialog.tree.topLevelItemCount()==24
        assert dialog.tree.verticalScrollMode()==QAbstractItemView.ScrollPerItem
        assert dialog.tree.height()>=160
        assert dialog.boundary_group is not None
        assert not dialog.boundary_group.isVisible()
        assert dialog.buttons.isVisible()
        assert dialog.buttons.geometry().bottom()<=dialog.rect().bottom()
        assert not dialog.ready_button.isEnabled()
        assert dialog.review_button.isEnabled()
        assert dialog.review_button.property("primary") is True
        assert not dialog.all_button.isVisible()
        assert "No confirmed rating" in dialog.safety_reason.text()
        assert "Review the missing synthetic safety information" in dialog.safety_reason.text()
        assert "Setup &gt; Library &amp; Storage &gt; Locations" in dialog.help_button.help_text
    finally:
        dialog.close(); app.processEvents()


def test_explicit_fallback_keeps_exact_boundary_confirmation_before_move_all(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    image=tmp_path/"fallback.png"; image.write_bytes(b"synthetic")
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",100,True,
    )
    item=LibraryMovePlanItem(
        image,state,tmp_path/"Unsorted",.25,
        missing_levels=("Visual style",),
        safety=DestinationSafetyDecision(
            "ready","general","Confirmed Image Knowledge rating",
            ("Confirmed General content is within the destination safety limit.",),
            "through_questionable","fingerprint","0"*64,
        ),
    )
    plan=LibraryMovePlan(
        [item],LibraryProfile.create(
            "Cloud",tmp_path/"cloud",LibraryRole.CLOUD_SYNCED,
        ),LibraryBoundaryDecision(True,True,"Synthetic exact crossing."),
    )
    dialog=LibraryMovePreviewDialog(plan,include_projection_options=False)
    dialog.show(); app.processEvents()
    try:
        assert not plan.ready
        assert dialog.boundary_group.isVisible()
        assert dialog.all_button.isVisible()
        assert not dialog.all_button.isEnabled()
        dialog.boundary_confirmation.setChecked(True); app.processEvents()
        assert dialog.all_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_move_preview_uses_transfer_recovery_without_external_backup_gate(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    image=tmp_path/"incoming"/"sample.png"
    image.parent.mkdir(); image.write_bytes(b"synthetic")
    destination=tmp_path/"library"/"general"
    member=TransferMember(
        image,destination/image.name,image.stat().st_size,image.stat().st_mtime_ns,
    )
    transfer=VerifiedTransferPlan(
        image,destination,(member,),"rename","error",0,1_000_000,(),
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    item=LibraryMovePlanItem(
        image,state,destination,.99,("Rating: general",),(),(),None,[],None,transfer,
    )
    plan=LibraryMovePlan([item])
    dialog=LibraryMovePreviewDialog(plan)
    dialog.show(); app.processEvents()
    try:
        labels=[label.text() for label in dialog.findChildren(QLabel)]
        assert not any("external-write protection" in text.casefold() for text in labels)
        assert not any("backup" in text.casefold() for text in labels)
        assert dialog.ready_button.isEnabled()
        assert dialog.all_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_ingest_move_preview_is_relocation_only(monkeypatch):
    from PySide6.QtWidgets import QDialog
    import qt_app.ingest_page as ingest_module

    plan=LibraryMovePlan([])
    dialog=SimpleNamespace(exec=Mock(return_value=QDialog.Rejected),action="")
    preview=Mock(return_value=dialog)
    page=SimpleNamespace(_finish_move_preview_task=Mock())

    monkeypatch.setattr(ingest_module,"_MovePreviewDialog",preview)
    ingest_module.IngestPage._move_preview_complete(page,plan)

    preview.assert_called_once_with(
        plan,page,include_projection_options=False,
    )


def test_ingest_move_hold_returns_to_exact_image_action_instead_of_empty_editor(
    monkeypatch,tmp_path,
):
    from PySide6.QtWidgets import QDialog
    import qt_app.ingest_page as ingest_module

    image=tmp_path/"held.png"
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",100,True,
    )
    held=LibraryMovePlanItem(
        image,state,tmp_path,1.0,safety=DestinationSafetyDecision(
            "review_required","unknown","No confirmed content rating",
            ("Confirm an exact content rating before sharing.",),
            "through_questionable","fingerprint","0"*64,
        ),
    )
    plan=LibraryMovePlan([held])
    dialog=SimpleNamespace(
        exec=Mock(return_value=QDialog.Accepted),action="review",
    )
    page=SimpleNamespace(
        _finish_move_preview_task=Mock(),selected=set(),render_page=Mock(),
        select_image=Mock(),review_selected_data=Mock(),
    )
    monkeypatch.setattr(ingest_module,"_MovePreviewDialog",Mock(return_value=dialog))

    ingest_module.IngestPage._move_preview_complete(page,plan)

    assert page.selected=={image}
    page.render_page.assert_called_once_with()
    page.select_image.assert_called_once_with(str(image))
    page.review_selected_data.assert_not_called()


@pytest.mark.parametrize("rating",["general","explicit"])
def test_dataset_selected_move_uses_shared_verified_engine_and_profile_provenance(monkeypatch,tmp_path,rating):
    from qt_app.dataset_page import DatasetPage

    source_root=tmp_path/"private"
    destination_root=tmp_path/"shared"
    source_root.mkdir(); destination_root.mkdir()
    image=source_root/"sample.png"
    image.write_bytes(b"synthetic-image")
    record=ImageRecord(image)
    record.annotation.sdxl_tags=[rating]
    record.annotation.review_status="needs_review"
    record.modified=True; record.save_sidecar(force=True)
    image.with_suffix(".txt").write_text("synthetic caption",encoding="utf-8")
    image.with_suffix(".xmp").write_text("synthetic metadata",encoding="utf-8")
    source_profile=LibraryProfile.create(
        "Private Studio",source_root,LibraryRole.LOCAL_ONLY,
    )
    destination_profile=LibraryProfile.create(
        "Team NAS",destination_root,LibraryRole.NETWORK_SHARED,
    ).with_reviewed_image_knowledge_required(False)
    registry=LibraryProfileRegistry((source_profile,destination_profile))
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    characters=CharacterDatabase(tmp_path/"characters"); characters.load()
    planner=LibraryMovePlanningService(
        destination_root,characters,destination_profile=destination_profile,
        library_registry=registry,transfers=moves,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,
    )
    monkeypatch.setattr(
        planner.states,"assess",lambda _path:ImageWorkflowState(
            "reviewed","green","Image Knowledge complete","Ready",95,True,
        ),
    )
    route=destination_root/"general"
    monkeypatch.setattr(
        planner.router,"suggest",lambda _record:SimpleNamespace(
            destination=route,confidence=.99,reasons=("Rating: general",),
            missing=(),
        ),
    )
    with pytest.raises(InterruptedError,match="cancelled safely"):
        planner.preview(
            [image],should_cancel=lambda:True,
            include_projection_preview=False,
        )
    assert image.exists() and not any(destination_root.iterdir())
    plan=planner.preview([image],include_projection_preview=False)
    assert plan.ready and plan.items[0].reconciliation is None
    assert bool(plan.safety_warnings)==(rating=="explicit")
    assert plan.items[0].transfer is not None
    assert plan.items[0].transfer.mode=="copy_remove"
    assert planner.is_current(plan.items[0])
    planner.destination_profile=destination_profile.with_reviewed_image_knowledge_required(
        True
    )
    assert planner.is_current(plan.items[0])  # Retired preference has no authority.
    planner.destination_profile=destination_profile.with_share_safety_policy("general_only")
    assert not planner.is_current(plan.items[0])
    planner.destination_profile=destination_profile
    assert plan.boundary_decision is not None
    assert plan.boundary_decision.requires_explicit_confirmation

    page=SimpleNamespace(
        _library_move_planner=planner,state=SimpleNamespace(moves=moves),
    )
    progress=[]
    result=DatasetPage._execute_library_move_items(
        page,plan.ready,plan,True,
        lambda index,total,name:progress.append((index,total,name)),lambda:False,
    )
    assert result["processed"]==1 and not result["errors"]
    assert progress==[(1,1,image.name)]
    move=moves.last_available()
    assert move is not None and len(move.files)==4
    digest=hashlib.sha256(b"synthetic-image").hexdigest()
    assert Path(move.files[0]["to"]).name==f"{digest}.png"
    assert all(not Path(item["from"]).exists() for item in move.files)
    assert all(Path(item["to"]).exists() for item in move.files)
    operation=next(
        item for item in moves.journal.operations()
        if item.id==move.operation_id
    )
    assert operation.metadata["source_profile_ids"]==[source_profile.stable_id]
    assert operation.metadata["destination_profile_id"]==destination_profile.stable_id
    assert operation.metadata["privacy_boundary_confirmed"] is True
    assert operation.metadata["naming_policy"]==LIBRARY_NAMING_IMAGE_HASH
    assert operation.metadata["original_image_name"]=="sample.png"


def test_dataset_reorganize_skips_preview_when_already_current(
    monkeypatch,tmp_path,
):
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    root=tmp_path/"library"; root.mkdir()
    image=root/"sample.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    profile=LibraryProfile.create(
        "Private Studio",root,LibraryRole.LOCAL_ONLY,
    )
    information=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    monkeypatch.setattr(
        DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True,
    )
    monkeypatch.setattr(
        dataset_module,"OrganizationRouter",
        lambda *_args,**_kwargs:SimpleNamespace(
            suggest=lambda _record:SimpleNamespace(destination=root),
        ),
    )
    begin=Mock()
    page=SimpleNamespace(
        current_record=record,dataset=object(),
        _library_root_for=lambda _path:root,
        settings=SimpleNamespace(
            library_registry=lambda:LibraryProfileRegistry((profile,)),
            organization_profile=None,
        ),
        characters=object(),_begin_library_move_preview=begin,
    )

    DatasetPage.reorganize_current(page)

    information.assert_called_once()
    assert information.call_args.args[1]=="Already organized"
    begin.assert_not_called()


def test_dataset_reorganize_uses_saved_hash_naming_in_current_folder(
    monkeypatch,tmp_path,
):
    from qt_app.dataset_page import DatasetPage

    root=tmp_path/"library"; root.mkdir()
    image=root/"old-name.png"; image.write_bytes(b"synthetic")
    record=ImageRecord(image)
    profile=LibraryProfile.create(
        "Private Studio",root,LibraryRole.LOCAL_ONLY,
    )
    begin=Mock()
    page=SimpleNamespace(
        current_record=record,dataset=object(),
        _library_root_for=lambda _path:root,
        settings=SimpleNamespace(
            library_registry=lambda:LibraryProfileRegistry((profile,)),
            organization_profile=None,
            library_move_naming_policy=LIBRARY_NAMING_IMAGE_HASH,
        ),
        characters=object(),_begin_library_move_preview=begin,
    )
    monkeypatch.setattr(
        DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True,
    )

    DatasetPage.reorganize_current(page)

    begin.assert_called_once_with(
        [image],profile,LIBRARY_NAMING_IMAGE_HASH,
    )


def test_dataset_selected_reorganize_requires_one_named_library(monkeypatch,tmp_path):
    from qt_app.dataset_page import DatasetPage
    import qt_app.dataset_page as dataset_module

    first_root=tmp_path/"first"; second_root=tmp_path/"second"
    first_root.mkdir(); second_root.mkdir()
    first=first_root/"a.png"; second=second_root/"b.png"
    first.write_bytes(b"a"); second.write_bytes(b"b")
    first_profile=LibraryProfile.create("First",first_root,LibraryRole.LOCAL_ONLY)
    second_profile=LibraryProfile.create("Second",second_root,LibraryRole.LOCAL_ONLY)
    registry=LibraryProfileRegistry((first_profile,second_profile))
    information=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    monkeypatch.setattr(
        DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True,
    )
    begin=Mock()
    page=SimpleNamespace(
        selected_paths=lambda:[first,second],dataset=object(),
        settings=SimpleNamespace(
            library_registry=lambda:registry,
            library_move_naming_policy=LIBRARY_NAMING_IMAGE_HASH,
        ),
        _begin_library_move_preview=begin,
    )

    DatasetPage._reorganize_paths(page, [first, second])

    assert information.call_args.args[1]=="Choose one named library"
    begin.assert_not_called()


def test_dataset_apply_executes_same_folder_hash_rename(tmp_path):
    from qt_app.dataset_page import DatasetPage

    image=tmp_path/"old-name.png"; image.write_bytes(b"synthetic")
    target=tmp_path/("a"*64+".png")
    transfer=VerifiedTransferPlan(
        image,tmp_path,
        (TransferMember(image,target,image.stat().st_size,image.stat().st_mtime_ns),),
        "rename","error",0,1_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256="a"*64,
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    item=LibraryMovePlanItem(image,state,tmp_path,.99,transfer=transfer)
    plan=LibraryMovePlan([item],naming_policy=LIBRARY_NAMING_IMAGE_HASH)
    move=Mock(return_value=SimpleNamespace(operation_id="same-folder-rename",
        files=[{"from":str(image),"to":str(target)}]))
    page=SimpleNamespace(
        _library_move_planner=SimpleNamespace(is_current=lambda _item:True),
        state=SimpleNamespace(moves=SimpleNamespace(move=move)),
    )

    result=DatasetPage._execute_library_move_items(
        page,[item],plan,False,lambda *_args:None,lambda:False,
    )

    assert result["processed"]==1 and result["skipped"]==0
    move.assert_called_once()


def test_ingest_move_protects_complete_scope_before_optional_projection(
    monkeypatch,tmp_path,
):
    from qt_app.ingest_page import IngestPage

    source=tmp_path/"incoming"; destination=tmp_path/"library"/"general"
    source.mkdir(parents=True); destination.parent.mkdir(parents=True)
    image=source/"sample.png"; image.write_bytes(b"synthetic-image")
    sidecar=image.with_suffix(".tags.json")
    sidecar.write_text('{"schema_version": 7}',encoding="utf-8")
    moves=MoveHistoryService(tmp_path/"user"/"move_history.json")
    transfer=moves.preview(image,destination,collision_policy="error")
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    difference=SimpleNamespace(available=True,error="",will_write=True)
    reconciliation=SimpleNamespace(difference=Mock(return_value=difference))
    item=LibraryMovePlanItem(
        image,state,destination,.99,("Rating: general",),(),(),
        reconciliation,[],None,transfer,
    )
    service=LibraryMoveProtectionService(moves._engine)
    protection=service.preview(
        (transfer,),backup_enabled=True,backup_directory=tmp_path/"protected",
        external_policy_fingerprint="policy-a",
    )
    plan=LibraryMovePlan([item],protection=protection)
    projection_apply=Mock(return_value=SimpleNamespace(
        errors=[],changed_targets=("txt",),
    ))
    planner=SimpleNamespace(
        is_current=Mock(return_value=True),
        reconciliation=SimpleNamespace(apply=projection_apply),
        naming_policy=LIBRARY_NAMING_KEEP,
    )
    captured={}

    def run_batch(operation,_label,paths,*,completion_context):
        assert completion_context=="move_to_library"
        captured["result"]=operation(paths,lambda *_args:None,lambda:False)

    page=SimpleNamespace(
        _move_planner=planner,_move_protection_service=service,
        state=SimpleNamespace(moves=moves),selected={image},_run_batch=run_batch,
    )
    from core.settings import AppSettings
    page.settings=AppSettings()

    IngestPage._apply_move_plan(
        page,[item],("txt",),True,None,None,plan,"policy-a",
    )

    assert captured["result"]["processed"]==1
    assert not captured["result"]["errors"]
    projection_apply.assert_called_once_with(
        reconciliation,targets=["txt"],durable_backup=False,
    )
    record=moves.last_available()
    operation=next(
        value for value in moves.journal.operations()
        if value.id==record.operation_id
    )
    manifest=Path(operation.metadata["protected_backup_manifest"])
    assert manifest.is_file()
    payload=json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["status"]=="complete"
    assert all(entry["state"]=="verified" for entry in payload["entries"])


def test_ingest_move_stops_the_batch_when_transfer_recovery_is_uncertain(
    tmp_path,
):
    from qt_app.ingest_page import IngestPage

    source=tmp_path/"incoming"; destination=tmp_path/"library"
    source.mkdir(); destination.mkdir()
    images=[]; items=[]; transfers=[]
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    for name in ("first","second"):
        image=source/f"{name}.png"; image.write_bytes(name.encode("utf-8"))
        member=TransferMember(
            image,destination/image.name,image.stat().st_size,image.stat().st_mtime_ns,
        )
        transfer=VerifiedTransferPlan(
            image,destination,(member,),"rename","error",0,1_000_000,(),
        )
        images.append(image); transfers.append(transfer)
        items.append(LibraryMovePlanItem(
            image,state,destination,.99,("Rating: general",),(),(),None,[],
            None,transfer,
        ))
    service=LibraryMoveProtectionService()
    protection=service.preview(
        transfers,backup_enabled=False,external_policy_fingerprint="policy-off",
    )
    plan=LibraryMovePlan(items,protection=protection)
    move=Mock(side_effect=TransferRecoveryRequired("synthetic uncertain state"))
    planner=SimpleNamespace(is_current=Mock(return_value=True))
    captured={}

    def run_batch(operation,_label,paths,*,completion_context):
        assert completion_context=="move_to_library"
        captured["result"]=operation(paths,lambda *_args:None,lambda:False)

    page=SimpleNamespace(
        _move_planner=planner,_move_protection_service=service,
        state=SimpleNamespace(moves=SimpleNamespace(move=move)),
        selected=set(images),_run_batch=run_batch,
    )

    IngestPage._apply_move_plan(
        page,items,(),True,None,None,plan,"policy-off",
    )

    assert captured["result"]["recovery_required"]
    assert len(captured["result"]["errors"])==1
    assert move.call_count==1


def test_move_preview_shows_full_hash_destination_and_duplicate_decision(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    image=tmp_path/"incoming"/"original.png"
    image.parent.mkdir(); image.write_bytes(b"synthetic")
    sidecar=image.with_suffix(".tags.json"); sidecar.write_bytes(b'{"schema_version":7}')
    digest="a"*64
    target=tmp_path/"library"/"general"/f"{digest}.png"
    target_sidecar=target.with_suffix(".tags.json")
    members=(
        TransferMember(image,target,image.stat().st_size,image.stat().st_mtime_ns),
        TransferMember(
            sidecar,target_sidecar,sidecar.stat().st_size,sidecar.stat().st_mtime_ns,
        ),
    )
    transfer=VerifiedTransferPlan(
        image,target.parent,members,"rename","error",0,1_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256=digest,
        duplicate_target=target,
    )
    state=ImageWorkflowState(
        "reviewed","green","Image Knowledge complete","Ready",95,True,
    )
    item=LibraryMovePlanItem(
        image,state,target.parent,.99,("Rating: general",),(),(),None,[],None,transfer,
    )
    plan=LibraryMovePlan([item],naming_policy=LIBRARY_NAMING_IMAGE_HASH)
    dialog=LibraryMovePreviewDialog(plan)
    dialog.show(); app.processEvents()
    try:
        assert dialog.tree.topLevelItem(0).text(2)==str(target)
        assert dialog.tree.topLevelItem(0).text(3).startswith("Exact duplicate")
        assert str(target_sidecar) in dialog.tree.topLevelItem(0).toolTip(2)
        assert str(sidecar) in dialog.tree.topLevelItem(0).toolTip(0)
        assert "full SHA-256" in dialog.help_button.help_text
        assert "No file changes are eligible" in dialog.help_button.help_text
        assert not dialog.ready_button.isEnabled()
        assert not dialog.all_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_move_preview_discloses_selected_family_paths_without_crowding_default(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.library_move_dialog import LibraryMovePreviewDialog

    image=tmp_path/"incoming"/"original.png"
    image.parent.mkdir(); image.write_bytes(b"synthetic")
    sidecar=image.with_suffix(".tags.json"); sidecar.write_bytes(b'{}')
    digest="a"*64
    target=tmp_path/"library"/"general"/f"{digest}.png"
    members=(
        TransferMember(image,target,image.stat().st_size,image.stat().st_mtime_ns),
        TransferMember(
            sidecar,target.with_suffix(".tags.json"),
            sidecar.stat().st_size,sidecar.stat().st_mtime_ns,
        ),
    )
    transfer=VerifiedTransferPlan(
        image,target.parent,members,"rename","error",0,1_000_000,(),False,
        naming_policy=LIBRARY_NAMING_IMAGE_HASH,image_sha256=digest,
    )
    state=ImageWorkflowState("reviewed","green","Image Knowledge complete","Ready",95,True)
    ready_item=LibraryMovePlanItem(
        image,state,target.parent,.99,("Rating: general",),(),(),None,[],None,transfer,
    )
    duplicate_item=replace(
        ready_item,transfer=replace(transfer,duplicate_target=target),
    )
    dialog=LibraryMovePreviewDialog(
        LibraryMovePlan([ready_item,duplicate_item],naming_policy=LIBRARY_NAMING_IMAGE_HASH)
    )
    dialog.show(); app.processEvents()
    try:
        assert not dialog.exact_paths.isVisible()
        dialog.show_exact_paths.setFocus()
        QTest.keyClick(dialog.show_exact_paths,Qt.Key_Space)
        assert dialog.exact_paths.isVisible()
        detail=dialog.exact_paths.toPlainText()
        assert str(image) in detail and str(target) in detail
        assert str(sidecar) in detail and str(target.with_suffix(".tags.json")) in detail
        dialog.tree.setFocus()
        QTest.keyClick(dialog.tree,Qt.Key_Down)
        detail=dialog.exact_paths.toPlainText()
        assert "Exact duplicate; no file changes are planned" in detail
        assert str(sidecar) not in detail
        dialog.show_exact_paths.setFocus()
        QTest.keyClick(dialog.show_exact_paths,Qt.Key_Space)
        assert not dialog.exact_paths.isVisible()
    finally:
        dialog.close(); app.processEvents()
