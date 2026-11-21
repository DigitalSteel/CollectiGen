from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


def _dashboard(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.pages import DashboardPage

    app=QApplication.instance() or QApplication([])
    page=DashboardPage(); page.show(); app.processEvents()
    return app,page


def test_dashboard_has_one_primary_action_and_hides_unavailable_metrics(monkeypatch):
    app,page=_dashboard(monkeypatch)
    from PySide6.QtWidgets import QPushButton
    try:
        assert not page.overview.isVisible()
        assert page.recommended_group.title()=="Library status"
        assert page.recommended_group.accessibleName()==(
            "Included library status and next step"
        )
        assert page.recommendation_panel.title_label.text()=="Included libraries"
        assert page.recommended_text.accessibleName()=="Library status detail"
        assert bool(page.recommended_button.property("primary"))
        assert sum(bool(button.property("primary")) for button in page.findChildren(QPushButton))==1
        assert page.recommended_button.accessibleDescription()
        assert page.guided_workflows.isVisible()
        assert page.guided_review_button.text()=="Open Guided Review…"
        assert page.recommended_button.width()==page.guided_review_button.width()
        assert page.recommended_button.height()==page.recommendation_panel.action_panel.height()
        assert page.guided_review_button.height()==page.guided_review_panel.action_panel.height()
        assert not any(button.text() in {"Open Ingest","Open Dataset","Open Knowledge"} for button in page.findChildren(QPushButton))

        page.set_overview(images="120 total",captions="84 images\n70% have caption files",records="105 images\n88% have organized data",tags="30 understood\n90 learned definitions")
        app.processEvents()
        assert page.overview.isVisible()
        assert "Images: 120 total" in page.overview.accessibleDescription()
        page.clear_overview(); app.processEvents()
        assert not page.overview.isVisible()
    finally:
        page.close()


def test_dashboard_owns_the_global_guided_review_entry(monkeypatch):
    app,page=_dashboard(monkeypatch)
    try:
        requested=[]
        page.guided_review_requested.connect(lambda:requested.append(True))
        page.guided_review_button.click(); app.processEvents()
        assert requested==[True]
        assert "does not change image data" in page.guided_review_panel.accessibleDescription()
    finally:
        page.close(); app.processEvents()


def test_dashboard_presents_missing_setup_locations_without_duplicating_libraries(
    monkeypatch,
):
    app,page=_dashboard(monkeypatch)
    try:
        requested=[]
        page.setup_attention_requested.connect(lambda:requested.append(True))
        page.set_setup_attention((
            "Incoming Images: Ingest cannot load incoming images.",
            "Recycle Bin: recycle actions are unavailable.",
        ))
        app.processEvents()

        assert page.setup_notice.isVisible()
        assert "2 storage locations are not configured" in (
            page.setup_notice_text.text()
        )
        assert "Incoming Images" in page.setup_notice_text.text()
        assert "Recycle Bin" in page.setup_notice_text.text()
        assert "libraries" not in page.setup_notice_text.text().casefold()
        assert page.setup_notice_button.text()=="Review Setup…"
        assert "does not scan" in page.setup_notice_button.accessibleDescription()
        page.setup_notice_button.click(); app.processEvents()
        assert requested==[True]

        page.set_setup_attention(()); app.processEvents()
        assert not page.setup_notice.isVisible()
    finally:
        page.close(); app.processEvents()


def test_dashboard_guided_review_reuses_review_center_service_without_navigation():
    from qt_app.main_window import TagManagerWindow

    review_page=SimpleNamespace(open_guided_review=Mock())
    fake=SimpleNamespace(_ensure_page=Mock(),review_page=review_page)
    TagManagerWindow.open_dashboard_guided_review(fake)
    fake._ensure_page.assert_called_once_with(3)
    review_page.open_guided_review.assert_called_once_with(parent=fake)


def test_dashboard_announces_semantic_status_recommendation_and_notice_changes(monkeypatch):
    app,page=_dashboard(monkeypatch)
    try:
        announcements=Mock()
        monkeypatch.setattr("qt_app.pages.announce_accessibly",announcements)
        page.set_library_status("saved_checking","Saved view ready • checking files for changes")
        page.set_recommendation("The saved view is ready.","Browse Saved Library",True)
        page.set_vocabulary_notice(12); app.processEvents()
        assert announcements.call_count==3
        assert all(call.args[1] for call in announcements.call_args_list)
        assert "Saved view ready" in page.recommended_group.accessibleDescription()
        assert page.vocabulary_notice_text.accessibleName()==page.vocabulary_notice_text.text()

        page.set_library_status("saved_checking","Saved view ready • checking files for changes")
        page.set_recommendation("The saved view is ready.","Browse Saved Library",True)
        page.set_vocabulary_notice(12); app.processEvents()
        assert announcements.call_count==3
    finally:
        page.close()


def test_dashboard_presents_cached_alias_cleanup_without_starting_work(monkeypatch):
    app,page=_dashboard(monkeypatch)
    from core import IdentityCleanupNotice
    try:
        requested=[]
        page.downstream_updates_requested.connect(lambda:requested.append(True))
        page.set_downstream_notice(IdentityCleanupNotice(
            active=True,audit_state="audited",library_image_count=120,
            candidate_count=6,remaining_count=4,safe_count=2,held_count=2,
            overlapping_warning_count=1,
        ))
        app.processEvents()

        assert page.downstream_notice.isVisible()
        assert "checked 6 matching candidates from 120 indexed images" in page.downstream_notice_text.text()
        assert "4 matching images" in page.downstream_notice_text.text()
        assert "2 have exact corrections" in page.downstream_notice_text.text()
        assert "1 of the exact-correction image" in page.downstream_notice_text.text()
        assert page.downstream_notice_button.text()==(
            "Review Related Updates\u2026"
        )
        assert "Action: Review Related Updates." in (
            page.downstream_notice.accessibleDescription()
        )
        assert "preview and confirmation" in page.downstream_notice_button.accessibleDescription()
        page.downstream_notice_button.click()
        assert requested==[True]

        page.set_downstream_notice(IdentityCleanupNotice())
        app.processEvents()
        assert not page.downstream_notice.isVisible()
    finally:
        page.close(); app.processEvents()


def test_dashboard_combines_alias_and_projection_follow_up(monkeypatch):
    app,page=_dashboard(monkeypatch)
    from core import IdentityCleanupNotice,ProjectionUpdateNotice
    try:
        page.set_downstream_notice(
            IdentityCleanupNotice(
                active=True,cached_possible_count=2,
            ),
            ProjectionUpdateNotice(
                active=True,affected_tag_ids=("tag_blue",),
                cached_affected_image_count=4,captions_pending=True,
                metadata_pending=True,
            ),
        )
        app.processEvents()

        text=page.downstream_notice_text.text()
        assert "2 possible matching images" in text
        assert "Saved Tag changes may affect related files" in text
        assert "4 matching images" in text
        assert "Training TXT captions" in text
        assert "managed Metadata backups" in text
        assert page.downstream_notice.isVisible()
        assert page.downstream_notice_title.text()=="Related updates available"
    finally:
        page.close(); app.processEvents()


def test_dashboard_recovery_only_notice_does_not_imply_pending_cleanup(monkeypatch):
    app,page=_dashboard(monkeypatch)
    from core import IdentityCleanupNotice
    try:
        requested=[]
        page.tag_recovery_requested.connect(lambda:requested.append(True))
        page.set_downstream_notice(IdentityCleanupNotice(recovery_available=True))
        app.processEvents()
        assert not page.downstream_notice.isVisible()
        assert page.tag_recovery_button.isVisible()
        assert requested==[]
        page.tag_recovery_button.click()
        assert requested==[True]
        page.set_downstream_notice(IdentityCleanupNotice())
        assert page.downstream_notice.isHidden()
        assert page.tag_recovery_button.isHidden()
    finally:
        page.close(); app.processEvents()


def test_dashboard_downstream_handoff_uses_saved_scope(qt_test_scope,tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    store.record_identity_change(
        stable_ids=("tag_blue",),source_names=("old blue",),
        label="Rename old blue",cached_possible_count=2,
    )
    from PySide6.QtWidgets import QWidget
    fake=QWidget()
    fake.downstream_updates=store
    fake.open_dataset_function=Mock()

    TagManagerWindow.review_downstream_updates(fake)
    fake.open_dataset_function.assert_not_called()
    fake._downstream_review_dialog.actions["identity"].click()

    function_id,scope=fake.open_dataset_function.call_args.args
    assert function_id=="dataset.image_facts.update_matching"
    assert scope["origin"]=="dashboard"
    assert scope["start_audit"] is True
    assert scope["stable_ids"]==("tag_blue",)
    assert scope["source_names"]==("old blue",)
    fake.close()


def test_dashboard_projection_handoff_uses_stable_saved_scope(qt_test_scope,tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    notice=store.record_projection_change(
        affected_tag_ids=("tag_blue",),
        changed_category_ids=("appearance",),
        label="Saved caption-order change",captions=False,metadata=True,
    )
    from PySide6.QtWidgets import QWidget
    fake=QWidget()
    fake.downstream_updates=store
    fake.open_dataset_function=Mock()

    TagManagerWindow.review_downstream_updates(fake)
    fake.open_dataset_function.assert_not_called()
    fake._downstream_review_dialog.actions["metadata"].click()

    function_id,scope=fake.open_dataset_function.call_args.args
    assert function_id=="dataset.image_data.sync_order_projections"
    assert scope["target"]=="metadata"
    assert scope["stable_ids"]==("tag_blue",)
    assert scope["category_ids"]==("appearance",)
    assert scope["notice_updated_at"]==notice.updated_at
    assert scope["kind"]=="knowledge_projection_update"
    fake.close()


def test_dashboard_recovery_handoff_starts_no_audit(tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow

    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    store.record_identity_recovery(True)
    fake=SimpleNamespace(
        downstream_updates=store,open_dataset_function=Mock(),
        _refresh_downstream_update_notice=Mock(),
    )
    TagManagerWindow.review_downstream_updates(fake)
    function_id,scope=fake.open_dataset_function.call_args.args
    assert function_id=="dataset.image_facts.update_matching"
    assert scope["start_audit"] is False


def test_related_updates_checklist_separates_recovery_and_refreshes_steps(qt_test_scope):
    from core import IdentityCleanupNotice, ProjectionUpdateNotice
    from qt_app.downstream_review_dialog import DownstreamReviewDialog
    from PySide6.QtWidgets import QLabel, QGroupBox

    identity=IdentityCleanupNotice(recovery_available=True)
    projection=ProjectionUpdateNotice(
        active=True,affected_tag_ids=("tag-blue",),captions_pending=True,
        metadata_pending=True,cached_affected_image_count=0,
        change_labels=("Changed blue eyes output order",),updated_at="revision-a",
    )
    dialog=DownstreamReviewDialog(identity,projection)
    dialog.show(); qt_test_scope.app.processEvents()
    requests=[]
    dialog.requested.connect(lambda target,scope:requests.append((target,scope)))
    assert dialog.summary.text()=="2 pending steps"
    assert list(dialog.actions)==["captions","metadata","identity_recovery"]
    assert any("No matching images" in label.text() for label in dialog.findChildren(QLabel))
    assert any("Optional Recovery" in group.title() for group in dialog.findChildren(QGroupBox))
    dialog.actions["captions"].click()
    assert requests==[("captions",projection.handoff_scope("captions"))]
    dialog.actions["identity_recovery"].click()
    assert requests[-1][1]["start_audit"] is False
    dialog.refresh(identity,ProjectionUpdateNotice())
    assert dialog.summary.text()=="No saved update reminders remain."
    assert list(dialog.actions)==["identity_recovery"]
    dialog.close()


def test_dashboard_multiple_steps_keep_checklist_and_exact_scope(qt_test_scope,tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow
    from PySide6.QtWidgets import QWidget

    host=QWidget()
    host.downstream_updates=DownstreamUpdateStore(tmp_path/"updates.json")
    projection=host.downstream_updates.record_projection_change(
        affected_tag_ids=("blue",),label="Changed blue",captions=True,metadata=True,
    )
    host.open_dataset_function=Mock()
    TagManagerWindow.review_downstream_updates(host)
    dialog=host._downstream_review_dialog
    host.open_dataset_function.assert_not_called()
    dialog.actions["metadata"].click()
    host.open_dataset_function.assert_called_once_with(
        "dataset.image_data.sync_order_projections",projection.handoff_scope("metadata"),
    )
    assert dialog.isVisible()
    TagManagerWindow.review_downstream_updates(host)
    assert host._downstream_review_dialog is dialog
    dialog.close(); host.close()


def test_dashboard_dismisses_only_optional_reminders_and_preserves_recovery(qt_test_scope,tmp_path):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow
    from qt_app.pages import DashboardPage
    from PySide6.QtWidgets import QWidget

    host=QWidget()
    host.dashboard=DashboardPage(host)
    store=host.downstream_updates=DownstreamUpdateStore(tmp_path/"updates.json")
    store.record_identity_recovery(True)
    recovery=store.load()
    store.record_projection_change(
        affected_tag_ids=("blue",),label="Changed blue",captions=True,metadata=True,
    )
    host.open_dataset_function=Mock()
    host._refresh_downstream_update_notice=lambda:TagManagerWindow._refresh_downstream_update_notice(host)
    TagManagerWindow.review_downstream_updates(host)
    dialog=host._downstream_review_dialog
    assert set(dialog.dismiss_actions)=={"captions","metadata"}
    dialog.dismiss_actions["captions"].click()
    assert store.load_projection().pending_targets==("metadata",)
    assert list(dialog.dismiss_actions)==["metadata"]
    assert not host.dashboard.downstream_notice.isHidden()
    dialog.dismiss_actions["metadata"].click()
    assert not DownstreamUpdateStore(store.path).load_projection().active
    assert store.load()==recovery
    assert host.dashboard.downstream_notice.isHidden()
    assert not host.dashboard.tag_recovery_button.isHidden()
    assert "No saved update reminders" in dialog.summary.text()
    host.open_dataset_function.assert_not_called()
    TagManagerWindow.review_tag_update_recovery(host)
    assert host.open_dataset_function.call_args.args[1]["start_audit"] is False
    store.record_projection_change(affected_tag_ids=("blue",),label="New change",metadata=True)
    host._refresh_downstream_update_notice()
    assert not host.dashboard.downstream_notice.isHidden()
    assert "recovery record" not in host.dashboard.downstream_notice_text.text()
    dialog.close(); host.close()


def test_dashboard_dismissal_retains_newer_reminders_and_save_failures(qt_test_scope,tmp_path,monkeypatch):
    from core import DownstreamUpdateStore
    from qt_app.main_window import TagManagerWindow
    from PySide6.QtWidgets import QWidget

    host=QWidget()
    store=host.downstream_updates=DownstreamUpdateStore(tmp_path/"updates.json")
    store.record_projection_change(affected_tag_ids=("blue",),label="Old",metadata=True)
    host.open_dataset_function=Mock()
    host._refresh_downstream_update_notice=Mock()
    TagManagerWindow.review_downstream_updates(host)
    dialog=host._downstream_review_dialog
    newer=store.record_projection_change(affected_tag_ids=("red",),label="New",captions=True)
    dialog.dismiss_actions["metadata"].click()
    assert store.load_projection()==newer
    assert "Saved updates changed" in dialog.summary.text()
    assert set(dialog.dismiss_actions)=={"captions","metadata"}
    monkeypatch.setattr(store,"complete_projection_target",Mock(side_effect=OSError("readonly")))
    dialog.dismiss_actions["metadata"].click()
    assert "Could not save dismissal" in dialog.summary.text()
    assert store.load_projection()==newer
    host.open_dataset_function.assert_not_called()
    dialog.close(); host.close()


def test_startup_recovery_notice_uses_background_history_and_rejects_stale_result(
    monkeypatch,tmp_path,
):
    import qt_app.main_window as module
    from core import DownstreamUpdateStore,ImageIdentityCorrectionService

    monkeypatch.setattr(module,"USER_DATA_DIR",tmp_path)
    history=Mock(return_value=object())
    monkeypatch.setattr(ImageIdentityCorrectionService,"latest_undoable_in",history)
    task=Mock(); factory=Mock(return_value=task)
    monkeypatch.setattr(module,"CoordinatedCallTask",factory)
    store=DownstreamUpdateStore(tmp_path/"downstream_updates.json")
    fake=SimpleNamespace(
        state=SimpleNamespace(jobs=object()),downstream_updates=store,
        _refresh_downstream_update_notice=Mock(),
    )
    module.TagManagerWindow._prepare_tag_recovery_notice(fake)
    history.assert_not_called()
    worker=factory.call_args.args[2]
    ready=task.signals.complete.connect.call_args.args[0]
    ready(worker(None))
    assert store.load().recovery_available
    fake._refresh_downstream_update_notice.assert_called_once_with()
    # A late startup reader cannot overwrite a completed restore's newer cache.
    module.TagManagerWindow._prepare_tag_recovery_notice(fake)
    ready=task.signals.complete.connect.call_args.args[0]
    store.record_identity_recovery(False)
    ready(True)
    assert not store.load().recovery_available


def test_dashboard_recommendation_state_precedence_is_presentation_only(monkeypatch,tmp_path):
    app,page=_dashboard(monkeypatch)
    from qt_app.main_window import TagManagerWindow
    from core.image_authority_initialization import ImageAuthorityInitializationIssue,ImageAuthorityInitializationResult

    dataset=SimpleNamespace(root=None,images=[])
    fake=SimpleNamespace(
        settings=SimpleNamespace(
            working_directory="",dataset_directory="",ingest_directory="",
            problems_directory="",recycle_directory="",
        ),
        state=SimpleNamespace(dataset=dataset),dashboard=page,pending=0,
        _library_scan_active=False,_scan_cached_ready=False,_last_library_outcome="",
        _scan_phase_label="Opening the library",_authority_initialization_result=None,
        refresh_library=Mock(),choose_library=Mock(),
    )
    update=lambda:TagManagerWindow._update_recommended(fake)
    try:
        update()
        assert page.library_state.text()=="No current or saved image-library view"
        assert page.recommended_button.text()=="Choose Libraries…"
        assert page.setup_notice.isVisible()
        assert "image librar" not in page.setup_notice_text.text().casefold()
        assert not page.overview.isVisible()

        fake.settings.ingest_directory=str(tmp_path/"incoming")
        fake.settings.problems_directory=str(tmp_path/"problems")
        fake.settings.recycle_directory=str(tmp_path/"recycle")
        update()
        assert not page.setup_notice.isVisible()

        fake.settings.working_directory=str(tmp_path); update()
        assert page.library_state.text().startswith("Named libraries configured")
        assert page.recommended_button.text()=="Open Included Libraries"
        assert fake._recommended_action=="refresh"

        fake._library_scan_active=True
        update()
        assert page.library_state.text().startswith("Checking libraries")
        assert not page.recommended_button.isEnabled()

        dataset.root=tmp_path; dataset.images=[tmp_path/"one.png"]
        page.set_overview(images="1 total",captions="0 images",records="0 images",tags="0 understood")
        fake._scan_cached_ready=True; update()
        assert page.recommended_button.text()=="Browse Saved Dataset"
        assert page.overview.isVisible()

        fake._library_scan_active=False; fake._last_library_outcome="cancelled"; update()
        assert page.library_state.text().startswith("Partially ready")
        assert page.recommended_button.text()=="Resume Library Checks"

        fake._last_library_outcome="cached_failed"; update()
        assert page.library_state.text().startswith("Saved views available")

        dataset.root=None; dataset.images=[]; fake._last_library_outcome="failed"; update()
        assert page.library_state.text().startswith("Unavailable")
        assert not page.overview.isVisible()

        dataset.root=tmp_path; dataset.images=[tmp_path/"one.png"]; fake._last_library_outcome="ready"
        fake._authority_initialization_result=ImageAuthorityInitializationResult(issues=[
            ImageAuthorityInitializationIssue(tmp_path/"one.png","write_failed","Synthetic failure","Retry",blocking=True),
        ])
        update()
        assert page.library_state.text().startswith("Current view ready with problems")
        assert page.recommended_button.text()=="Review Dataset"

        fake._authority_initialization_result=None; dataset.images=[]; update()
        assert page.library_state.text().startswith("Current included-library view")
        assert page.recommended_button.text()=="Open Ingest"

        dataset.images=[tmp_path/"one.png"]; fake.pending=7; update()
        assert page.library_state.text()=="Current included-library view"
        assert page.recommended_button.text()=="Review Suggestions"
        assert "7 unreviewed item" in page.recommended_button.accessibleDescription()
        assert "not images or errors" in page.recommended_button.accessibleDescription()
        assert "several items may belong to one image" in page.recommended_text.text()

        fake.pending=0; update()
        assert page.recommended_button.text()=="Improve Incomplete Images"
        fake.refresh_library.assert_not_called(); fake.choose_library.assert_not_called()
    finally:
        page.close(); app.processEvents()


def test_dashboard_empty_library_recommendation_opens_ingest():
    from qt_app.main_window import TagManagerWindow

    navigation=Mock()
    fake=SimpleNamespace(_recommended_action="ingest",navigation=navigation)
    TagManagerWindow.run_recommended(fake)
    navigation.setCurrentRow.assert_called_once_with(1)


def test_dashboard_prioritizes_notices_and_keyboard_order(qt_test_scope):
    from core import IdentityCleanupNotice
    from PySide6.QtCore import Qt
    from qt_app.pages import DashboardPage

    page=DashboardPage()
    page.set_setup_attention(("Incoming Images: choose a destination.",))
    page.set_downstream_notice(IdentityCleanupNotice(
        active=True,cached_possible_count=2,recovery_available=True,
    ))
    page.set_vocabulary_notice(3)
    page.show(); qt_test_scope.app.processEvents()
    widgets=(page.recommended_group,page.setup_notice,page.downstream_notice,
             page.tag_tools,page.guided_workflows)
    positions=[page.content.layout().indexOf(widget) for widget in widgets]
    assert positions==sorted(positions)
    expected=(page.setup_notice_button,page.downstream_notice_button,
              page.vocabulary_notice_button,page.tag_recovery_button,
              page.guided_review_button)
    current=page.recommended_button
    for button in expected:
        for _ in range(150):
            current=current.nextInFocusChain()
            if current.isVisible() and current.isEnabled() and current.focusPolicy() & Qt.TabFocus:
                break
        assert current is button


def test_dashboard_connection_facts_are_inline_unique_and_do_not_retain_old_status(qt_test_scope):
    from core.swarm_runtime import SwarmSnapshot
    from PySide6.QtCore import Qt
    from qt_app.pages import DashboardPage

    page=DashboardPage(); actions=[]; generation=[]
    page.swarm_setup_requested.connect(actions.append)
    page.generation_requested.connect(lambda:generation.append(True))
    page.show(); qt_test_scope.app.processEvents()
    page.set_swarm_status(SwarmSnapshot(
        "ready","Ready","<b>Observed connection</b>",True,
        last_health_check="2026-09-17T10:00:00Z",runtime_version="synthetic-v1",
        resource_summary="Synthetic GPU memory observation",work_status_known=True,
    ))
    assert page.swarm_summary.textFormat()==Qt.PlainText
    assert page.swarm_detail.textFormat()==Qt.PlainText
    assert "Saved observation" in page.swarm_freshness.text()
    assert "2026-09-17T10:00:00Z" in page.swarm_freshness.text()
    assert not page.swarm_detail.isHidden()
    assert "Synthetic GPU" in page.swarm_detail.text()
    assert "SwarmUI version: synthetic-v1" in page.swarm_detail.text()
    assert "<b>Observed connection</b>" not in page.swarm_detail.text()
    assert "2026-09-17T10:00:00Z" not in page.swarm_detail.text()
    assert not hasattr(page, "swarm_details_button")
    assert not actions and not generation
    import os
    capture=os.environ.get("COLLECTIGEN_DASHBOARD_CONNECTION_CAPTURE")
    if capture:
        from pathlib import Path
        from PySide6.QtGui import QFont,QFontDatabase
        from qt_app.theme import apply_theme
        if os.name=="nt" and "Segoe UI" not in QFontDatabase.families():
            root=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
            for name in ("segoeui.ttf","segoeuib.ttf"):
                assert QFontDatabase.addApplicationFont(str(root/name))>=0
        qt_test_scope.app.setFont(QFont("Segoe UI",10))
        apply_theme(qt_test_scope.app,"dark",False)
        page.resize(1200,800); qt_test_scope.app.processEvents()
        destination=Path(capture); destination.parent.mkdir(parents=True,exist_ok=True)
        assert page.grab().save(str(destination))

    page.set_swarm_status(SwarmSnapshot("offline","Offline","Reconnect safely.",True))
    assert page.swarm_detail.isHidden()  # No extra facts means no empty disclosure.
    assert "Synthetic GPU" not in page.swarm_detail.text()
    assert "2026-09-17T10:00:00Z" not in page.swarm_freshness.text()
    assert "time unavailable" in page.swarm_freshness.text()
    page.swarm_primary_button.click()
    page.swarm_check_button.click()
    assert actions==["setup","reconnect"]
    page.set_swarm_status(SwarmSnapshot("not_configured","Not configured","Choose a setup path.",False))
    assert page.swarm_check_button.isHidden()
    assert page.swarm_update_button.isHidden()
    assert "Saved observation" not in page.swarm_freshness.text()
    assert "Training and video" in page.swarm_scope.text()
    assert not generation


def test_dashboard_workflow_guide_is_in_page_help_not_on_canvas(qt_test_scope):
    from PySide6.QtWidgets import QGroupBox
    from qt_app.components import PageHeader
    from qt_app.pages import DashboardPage

    page=DashboardPage()
    assert not any(group.title()=="How the workspaces fit together"
                   for group in page.findChildren(QGroupBox))
    header=page.findChild(PageHeader)
    dialog=header.show_help(); qt_test_scope.settle()
    assert "How the workspaces fit together" in dialog.guide.toPlainText()
    assert "Generation does not require training a model first" in dialog.guide.toPlainText()
    assert "Optional Tag review and recovery" in dialog.guide.toPlainText()
    assert dialog.isVisible()
    dialog.close()
    reopened=header.show_help()
    assert reopened.isVisible()
    assert "How the workspaces fit together" in reopened.guide.toPlainText()
    assert not hasattr(page,"training_page")
    assert not hasattr(page,"generation_page")


def test_dashboard_optional_tag_panels_explain_visibility_and_share_action_layout(qt_test_scope):
    from core import IdentityCleanupNotice
    from qt_app.pages import DashboardPage

    page=DashboardPage(); qt_test_scope.show(page)
    names=[]; recovery=[]
    page.vocabulary_requested.connect(lambda:names.append(True))
    page.tag_recovery_requested.connect(lambda:recovery.append(True))
    assert page.tag_tools.isHidden()
    page.set_vocabulary_notice(12); qt_test_scope.settle()
    assert page.tag_tools.isVisible() and page.vocabulary_notice.isVisible()
    assert page.tag_recovery_notice.isHidden()
    assert "without saved vocabulary decisions" in page.vocabulary_notice_text.text()
    assert "Undecided names may appear again" in page.vocabulary_notice_text.text()
    assert not names and not recovery
    page.vocabulary_notice_button.click()
    assert names==[True]
    page.set_downstream_notice(IdentityCleanupNotice(recovery_available=True))
    qt_test_scope.settle()
    assert page.tag_recovery_notice.isVisible()
    assert "does not mean a new update" in page.tag_recovery_text.text()
    for panel in (page.vocabulary_notice,page.tag_recovery_notice):
        assert panel.card.objectName()=="statusActionCard"
        assert panel.action_button.parentWidget() is panel.action_panel
        assert panel.action_button.width()==page.recommended_button.width()
        assert panel.action_button.text().endswith("…")
        assert not panel.action_button.property("primary")
    page.tag_recovery_button.click()
    assert recovery==[True]
    page.set_vocabulary_notice(0)
    assert page.tag_tools.isVisible() and page.vocabulary_notice.isHidden()
    page.set_downstream_notice(IdentityCleanupNotice())
    assert page.tag_tools.isHidden() and page.tag_recovery_notice.isHidden()
    page.set_vocabulary_notice(1)
    assert page.tag_tools.isVisible() and page.vocabulary_notice.isVisible()
