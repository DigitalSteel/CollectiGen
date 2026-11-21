from __future__ import annotations

from types import SimpleNamespace

import pytest

from core import (
    AppSettings,
    DatasetManager,
    EventBus,
    ImageRecord,
    TagDatabase,
)


class ImmediatePool:
    @staticmethod
    def start(task):
        task.run()


def _page(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.image_identity_correction_widget as correction_module

    app = QApplication.instance() or QApplication([])
    user = tmp_path / "user"
    monkeypatch.setattr(correction_module, "USER_DATA_DIR", user)
    monkeypatch.setattr(
        correction_module.QThreadPool,
        "globalInstance",
        staticmethod(lambda: ImmediatePool()),
    )
    knowledge = TagDatabase(user / "tags.json")
    canonical = knowledge.add_known_tag(
        "bright blue eyes", category="appearance_body",
    )
    canonical.aliases = ["azure eyes"]
    knowledge.merged_tag_ids["retired_eyes"] = canonical.id
    knowledge.removed_tag_ids.add("retired_eyes")
    knowledge._rebuild_lookup()
    knowledge.save()
    library = tmp_path / "library"
    library.mkdir()
    image = library / "sample.png"
    image.write_bytes(b"image")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["azure eyes"]
    record.annotation.tag_identities = {"azure eyes": "retired_eyes"}
    record.modified = True
    record.save_sidecar(force=True)
    dataset = DatasetManager(knowledge=knowledge)
    dataset.inventory(library)
    dataset.analyze()
    active = []
    state = SimpleNamespace(
        knowledge=knowledge,
        dataset=dataset,
        events=EventBus(),
        settings=AppSettings(),
        begin_long_operation=lambda owner, label: (
            active.append((owner, label)) or True, ""
        ),
        update_long_operation=lambda *_args, **_kwargs: None,
        finish_long_operation=lambda owner: active.append(("finished", owner)),
        request_long_operation_cancel=lambda _owner: True,
    )
    page = correction_module.ImageIdentityCorrectionWidget(state)
    page.show()
    app.processEvents()
    return app, correction_module, page, canonical, image, active


def test_prefilled_matching_image_handoff_previews_applies_and_reviews_exact_changes(
    monkeypatch, tmp_path,
):
    app, module, page, canonical, image, active = _page(
        monkeypatch, tmp_path,
    )
    refreshes = []
    returns = []
    page.refresh_requested.connect(lambda: refreshes.append(True))
    page.open_tag_encyclopedia.connect(
        lambda review_view, scope: returns.append((review_view, scope))
    )
    confirmations=[]
    history_requests=[]
    restored_paths=[]
    monkeypatch.setattr(module,"open_history",lambda owner,paths,**kwargs:history_requests.append((owner,paths,kwargs)))
    page.history_restored.connect(restored_paths.append)
    def accept_question(_parent,title,text,*_args,**_kwargs):
        confirmations.append((title,text))
        return module.QMessageBox.Yes
    monkeypatch.setattr(module.QMessageBox,"question",accept_question)
    try:
        page.open_scope({
                "origin": "tag_encyclopedia",
                "kind": "system_knowledge_identity",
                "stable_ids": (canonical.id, "retired_eyes"),
                "source_names": ("azure eyes",),
                "label": "duplicate-tag merge into bright blue eyes",
            })
        assert "duplicate-tag merge" in page.matching_scope_label.text()
        assert "did not start a scan" in page.matching_status.text()
        assert page._matching_preview is None
        assert page.matching_return_button.isVisible()
        page.matching_return_button.click()
        assert returns and returns[0][0] == "all"
        assert returns[0][1]["origin"] == "dataset"

        page.matching_audit_button.click()
        app.processEvents()

        assert page._matching_preview is not None
        assert page._matching_preview.will_change == 1
        notice=page.downstream_updates.load()
        assert notice.active and notice.audit_state=="audited"
        assert notice.remaining_count==1 and notice.safe_count==1
        assert page.matching_tree.topLevelItemCount() == 1
        row=page.matching_tree.topLevelItem(0)
        assert row.text(2)=="Exact link available"
        assert 'Link existing "azure eyes" to System Knowledge as "bright blue eyes"' in row.text(3)
        assert "visible spelling changes" in row.text(3)
        assert canonical.id not in row.text(3)
        detail=page.matching_detail.toPlainText()
        assert 'Existing confirmed Tag: "azure eyes"' in detail
        assert 'System Knowledge Tag: "bright blue eyes"' in detail
        assert 'Visible spelling: changes from "azure eyes" to "bright blue eyes"' in detail
        assert "Internal identity (secondary detail)" in detail
        assert "retired_eyes" in detail
        assert "Checked 1 matching candidate from 1 indexed image" in page.matching_status.text()
        assert "not new image facts" in page.matching_status.text()
        assert page.matching_apply_button.isEnabled()
        assert active[0][0] == "dataset"
        assert active[-1] == ("finished", "dataset")
        assert page._matching_set_busy(
            True, "Starting another matching-image operation…",
        )
        assert not page.matching_apply_button.isEnabled()
        page._matching_set_busy(False)
        assert page.matching_apply_button.isEnabled()

        page.matching_apply_button.click()
        app.processEvents()

        assert confirmations
        assert confirmations[0][0]=="Apply matching-image link corrections"
        assert "already-confirmed Tags" in confirmations[0][1]
        assert "They do not add image facts" in confirmations[0][1]
        assert "Review Correction Changes" in confirmations[0][1]

        saved = ImageRecord(image).annotation
        assert saved.sdxl_tags == ["bright blue eyes"]
        assert saved.tag_identities == {"bright blue eyes": canonical.id}
        assert refreshes
        assert "1 changed" in page.matching_status.text()
        assert page.matching_undo_button.isEnabled()
        notice=page.downstream_updates.load()
        assert not notice.active
        assert notice.remaining_count==0
        assert notice.recovery_available
        assert page._matching_preview is not None
        assert "already use current" in page.matching_detail.toPlainText()

        page.matching_undo_button.click()
        app.processEvents()

        assert ImageRecord(image).annotation.sdxl_tags == ["bright blue eyes"]
        assert len(history_requests)==1
        assert history_requests[0][1]==(image,)
        assert history_requests[0][2]["operation_target"]==page._history_correction_target[1]
        history_requests[0][2]["on_complete"]((image,))
        assert restored_paths==[(image,)]
        assert page.downstream_updates.load().active
    finally:
        page.close()
        app.processEvents()


@pytest.mark.parametrize("interrupted", [False, True])
def test_native_correction_retains_exact_history_across_navigation(monkeypatch,tmp_path,interrupted):
    from core.history_configuration import HistoryConfigurationService, stage_binding, source_signature
    from core.history_workflow import HistoryCaptureOperation
    app,module,page,canonical,image,_active=_page(monkeypatch,tmp_path)
    settings=page.settings
    settings.ingest_directory=str(image.parent)
    settings_path=tmp_path/"settings.json"
    settings.save(settings_path)
    private=tmp_path/"private"
    value=stage_binding(settings,{},"ingest",private,private/"history",private_local=True)
    settings.update_history_storage(value,expected={},expected_sources=source_signature(settings),path=settings_path)
    configuration=HistoryConfigurationService(settings,settings_path=settings_path)
    page.state.history_configuration=configuration
    operation=HistoryCaptureOperation(configuration,[image],operation_kind="image_identity_correction")
    monkeypatch.setattr(module,"capture_operation",lambda owner,images,**kw:operation)
    context=operation.context_for(image)
    if interrupted:
        monkeypatch.setattr(context.store,"commit",lambda intent:(_ for _ in ()).throw(OSError("Synthetic completion failure")))
    opened=[]
    monkeypatch.setattr(module,"open_history",lambda owner,paths,**kw:opened.append((paths,kw)))
    monkeypatch.setattr(module.QMessageBox,"question",lambda *a,**kw:module.QMessageBox.Yes)
    try:
        page.open_scope({"origin":"dataset","stable_ids":(canonical.id,)})
        page.audit_matching_images()
        page.apply_matching_corrections()
        app.processEvents()
        assert ImageRecord(image).annotation.sdxl_tags==["bright blue eyes"]
        assert context.store.has_pending(context.entity)==interrupted
        if interrupted:
            assert "may already be saved" in page.matching_status.text()
            assert "Saved history needs recovery" in page.matching_detail.toPlainText()
        page.open_scope({"origin":"dashboard","stable_ids":("different",)})
        page.undo_matching_correction()
        assert opened[0][0]==(image,)
        assert opened[0][1]["operation_target"]==operation.operation_id
        recover=[]
        page.edit_image_data.connect(recover.append)
        opened[0][1]["recovery_handler"](image)
        assert recover==[str(image)]
    finally:
        page.request_background_shutdown();page.close();app.processEvents()


def test_dashboard_alias_cleanup_handoff_starts_read_only_audit(monkeypatch,tmp_path):
    app,_module,page,canonical,_image,_active=_page(monkeypatch,tmp_path)
    try:
        page.open_scope({
                "origin":"dashboard",
                "kind":"alias_cleanup",
                "stable_ids":(canonical.id,),
                "source_names":("azure eyes",),
                "label":"Review saved alias cleanup",
                "start_audit":True,
            })
        app.processEvents()

        assert page._matching_preview is not None
        assert page._matching_preview.will_change==1
        assert page.matching_tree.topLevelItemCount()==1
        assert "Checked 1 matching candidate" in page.matching_status.text()
        assert page.matching_audit_button.text()=="Check Matching Images"
    finally:
        page.close(); app.processEvents()


def test_dashboard_check_waits_for_busy_library_and_keeps_scope(monkeypatch,tmp_path):
    app,module,page,canonical,image,_active=_page(monkeypatch,tmp_path)
    from PySide6.QtTest import QTest

    begin=page.state.begin_long_operation
    busy=[True]
    page.state.begin_long_operation=lambda *args:(False,"Checking libraries") if busy[0] else begin(*args)
    before=image.with_suffix(".tags.json").read_bytes()
    scope={"origin":"dashboard","stable_ids":(canonical.id,),"start_audit":True}
    try:
        page.open_scope(scope); app.processEvents()
        assert page.has_active_background_work()
        assert "will start automatically" in page.matching_status.text()
        assert "Check queued" in page.matching_detail.toPlainText()
        page.open_scope({"stable_ids":("different",)})
        assert page._matching_scope["stable_ids"]==(canonical.id,)
        busy[0]=False
        QTest.qWait(650)
        assert page._matching_preview.will_change==1
        assert not page.has_active_background_work()
        assert image.with_suffix(".tags.json").read_bytes()==before
    finally:
        page.request_background_shutdown(); page.close(); app.processEvents()


def test_apply_verification_waits_for_refresh_then_updates_dashboard(monkeypatch,tmp_path):
    app,module,page,canonical,image,_active=_page(monkeypatch,tmp_path)
    from PySide6.QtTest import QTest
    from qt_app.pages import DashboardPage

    dashboard=DashboardPage()
    page.downstream_updates_changed.connect(
        lambda:dashboard.set_downstream_notice(page.downstream_updates.load())
    )
    begin=page.state.begin_long_operation
    busy=[False]
    page.state.begin_long_operation=lambda *args:(False,"Refreshing library") if busy[0] else begin(*args)
    page.refresh_requested.connect(lambda:busy.__setitem__(0,True))
    monkeypatch.setattr(module.QMessageBox,"question",lambda *_args,**_kwargs:module.QMessageBox.Yes)
    try:
        page.open_scope({"origin":"dashboard","stable_ids":(canonical.id,)})
        page.audit_matching_images()
        page.apply_matching_corrections(); app.processEvents()
        assert page.downstream_updates.load().active
        assert page.has_active_background_work()
        assert "1 changed" in page.matching_status.text()
        busy[0]=False
        QTest.qWait(650)
        assert not page.downstream_updates.load().active
        assert dashboard.downstream_notice.isHidden()
        assert not dashboard.tag_recovery_notice.isHidden()
        assert "already use current" in page.matching_detail.toPlainText()
        # A recovery-only handoff after completion explains the available action.
        page.open_scope(page.downstream_updates.load().handoff_scope())
        assert "Review Correction Changes" in page.matching_detail.toPlainText()
        assert not page.has_active_background_work()
    finally:
        page.request_background_shutdown(); dashboard.close(); page.close(); app.processEvents()


def test_waiting_check_cancel_and_shutdown_do_not_clear_notice(monkeypatch,tmp_path):
    app,_module,page,canonical,_image,_active=_page(monkeypatch,tmp_path)
    from PySide6.QtTest import QTest

    try:
        page.audit_matching_images()
        page.state.begin_long_operation=lambda *_args:(False,"Other work")
        page.open_scope({"origin":"dashboard","start_audit":True})
        app.processEvents()
        page.cancel_matching_task()
        assert not page.has_active_background_work()
        assert page.downstream_updates.load().active
        assert "cancelled" in page.matching_status.text()
        page.audit_matching_images()
        assert page.has_active_background_work()
        page.request_background_shutdown()
        QTest.qWait(650)
        assert not page.has_active_background_work()
        assert not page._matching_audit_retry.isActive()
        assert page.downstream_updates.load().active
    finally:
        page.request_background_shutdown(); page.close(); app.processEvents()


def test_apply_keeps_unchecked_corrections_pending(monkeypatch,tmp_path):
    app,module,page,_canonical,image,_active=_page(monkeypatch,tmp_path)
    from PySide6.QtCore import Qt

    other=image.with_name("second.png")
    other.write_bytes(b"image")
    other.with_suffix(".tags.json").write_bytes(image.with_suffix(".tags.json").read_bytes())
    page.state.dataset.inventory(image.parent); page.state.dataset.analyze()
    monkeypatch.setattr(module.QMessageBox,"question",lambda *_args,**_kwargs:module.QMessageBox.Yes)
    try:
        page.audit_matching_images()
        assert page._matching_preview.will_change==2
        page.matching_tree.topLevelItem(1).setCheckState(0,Qt.Unchecked)
        page.apply_matching_corrections(); app.processEvents()
        assert page._matching_preview.will_change==1
        assert page.downstream_updates.load().active
        assert page.downstream_updates.load().remaining_count==1
    finally:
        page.request_background_shutdown(); page.close(); app.processEvents()


def test_maintenance_window_reuses_preview_and_protects_active_work(monkeypatch,tmp_path):
    app,module,page,canonical,_image,_active=_page(monkeypatch,tmp_path)
    from PySide6.QtWidgets import QWidget
    import qt_app.dataset_page as dataset_module

    parent=QWidget(); parent.show()
    fake=SimpleNamespace(
        image_identity_correction=page,_image_tag_maintenance_dialog=None,
        window=lambda:parent,
    )
    scope={"origin":"dashboard","stable_ids":(canonical.id,)}
    try:
        assert dataset_module.DatasetPage._open_image_tag_maintenance(fake,scope)
        app.processEvents()
        dialog=fake._image_tag_maintenance_dialog
        assert dialog.isVisible() and page.window() is dialog
        assert page._matching_scope==scope
        assert page._matching_preview is None
        dialog.reject()
        assert not dialog.isVisible()
        assert dataset_module.DatasetPage._open_image_tag_maintenance(fake,scope)
        assert fake._image_tag_maintenance_dialog is dialog
        # Neither re-entry nor closing may orphan a running correction.
        page._matching_task=object()
        monkeypatch.setattr(dataset_module.QMessageBox,"information",lambda *_:None)
        dataset_module.DatasetPage._open_image_tag_maintenance(
            fake,{"origin":"dashboard","stable_ids":("different",)},
        )
        dialog.close(); app.processEvents()
        assert dialog.isVisible()
        assert page._matching_scope==scope
        page._matching_task=None
        dialog.close()
        assert not dialog.isVisible()
    finally:
        page._matching_task=None
        parent.close(); page.close(); app.processEvents()


def test_matching_preview_exposes_bounded_controls_and_accessible_status(
    monkeypatch, tmp_path,
):
    app, _module, page, canonical, image, _active = _page(
        monkeypatch, tmp_path,
    )
    try:
        page.resize(1600,900); app.processEvents()
        page.matching_audit_button.click(); app.processEvents()
        apply_top=page.matching_apply_button.mapTo(
            page,page.matching_apply_button.rect().topLeft()
        )
        assert apply_top.y()>page.matching_tree.mapTo(
            page,page.matching_tree.rect().bottomRight()
        ).y()
        assert apply_top.y()>page.matching_detail.mapTo(
            page,page.matching_detail.rect().bottomRight()
        ).y()
        assert page.matching_apply_button.mapTo(
            page,page.matching_apply_button.rect().bottomRight()
        ).x()==page.width()-page.layout().contentsMargins().right()-1
        page.open_scope({"label":"fresh scope"})
        assert page.size().width()==1600
        assert page.matching_apply_button.mapTo(
            page,page.matching_apply_button.rect().bottomRight()
        ).x()<page.width()
        assert any(
            label.text()=="Link confirmed image Tags to System Knowledge"
            for label in page.findChildren(type(page.matching_status))
        )
        assert page.matching_audit_button.text() == "Check Matching Images"
        assert page.matching_include_button.text()=="Check Exact on This Page"
        assert page.matching_exclude_button.text()=="Uncheck This Page"
        assert page.matching_tree.headerItem().text(3)=="What will change"
        assert "does not add image facts" in page.matching_status.text()
        from core import ImageIdentityCorrectionChange,ImageIdentityCorrectionItem
        missing=ImageIdentityCorrectionItem(
            image,"fingerprint","will_change",changes=(
                ImageIdentityCorrectionChange(
                    "Stable identity","Not recorded",canonical.id,
                    canonical.id,"missing_identity_link",
                ),
            ),
        )
        summary=page._matching_summary(missing)
        assert f'Link existing "{canonical.display}" to System Knowledge' in summary
        assert "visible spelling unchanged" in summary
        assert canonical.id not in summary
        assert page.matching_status.accessibleName() == (
            "Matching image correction status"
        )
        assert page.matching_tree.accessibleName() == (
            "Matching image correction preview"
        )
        assert page.matching_page_label.text() == "0 of 0"
        assert not page.matching_apply_button.isEnabled()
    finally:
        page.close()
        app.processEvents()


def test_matching_preview_routes_removed_identity_to_recovery_review(
    monkeypatch,tmp_path,
):
    app,_module,page,_canonical,_image,_active=_page(monkeypatch,tmp_path)
    try:
        page.state.knowledge.merged_tag_ids.pop("retired_eyes")
        page.state.knowledge.save()
        page.matching_audit_button.click(); app.processEvents()

        assert page._matching_preview.unresolved==1
        assert "0 images have exact link" in page.matching_status.text()
        assert "1 other image is held" in page.matching_status.text()
        assert page._matching_removed_ids==("retired_eyes",)
        assert not page.matching_restore_removed.isHidden()
        assert page.matching_restore_removed.text()=="Review Removed Tag…"
        assert "removed identity" in page.matching_detail.toPlainText()
    finally:
        page.close(); app.processEvents()


def test_matching_write_completion_does_not_restart_library_scan_during_close(
    monkeypatch,tmp_path,
):
    app,_module,page,_canonical,image,_active=_page(monkeypatch,tmp_path)
    refreshes=[]
    restored=[]
    page.refresh_requested.connect(lambda:refreshes.append(True))
    page.history_restored.connect(restored.append)
    try:
        page._shutdown_requested=True
        result=SimpleNamespace(
            changed=1,stale=0,failed=0,not_processed=0,
        )

        page._matching_apply_ready(result)
        page._history_restore_complete((image,))

        assert refreshes==[]
        assert restored==[]
    finally:
        page.close(); app.processEvents()


def test_checkpoint_only_recovery_remains_reachable_after_open_and_conflict(monkeypatch,tmp_path):
    app,module,original,_canonical,_image,_active=_page(monkeypatch,tmp_path)
    from unittest.mock import Mock
    from qt_app.dataset_page import _ImageTagMaintenanceDialog

    checkpoint=original._matching_checkpoint_path()
    checkpoint.write_text("{}",encoding="utf-8")
    monkeypatch.setattr(module.ImageIdentityCorrectionWidget,"_recover_matching_correction",lambda self:None)
    audit=Mock()
    monkeypatch.setattr(module.ImageIdentityCorrectionWidget,"audit_matching_images",audit)
    page=module.ImageIdentityCorrectionWidget(original.state)
    dialog=_ImageTagMaintenanceDialog(page)
    try:
        dialog.show()
        page.open_scope({"origin":"dashboard","start_audit":False})
        app.processEvents()
        assert page.downstream_updates.load().recovery_available
        assert not page.matching_undo_button.isEnabled()
        page._matching_recovery_ready(SimpleNamespace(conflicts=("changed image",)))
        dialog.close()
        assert checkpoint.exists()
        assert page.downstream_updates.load().recovery_available
        audit.assert_not_called()
    finally:
        dialog.close(); original.close(); app.processEvents()
