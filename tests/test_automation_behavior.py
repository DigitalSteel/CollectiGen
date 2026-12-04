from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import pytest

from core import (
    AppSettings,AutomationBehaviorPolicy,DatasetManager,EventBus,
    ExportContentPolicy,ExternalEvidenceIntakePolicy,LIBRARY_NAMING_KEEP,
    LibraryCheckPolicy,TagDatabase,
)


def test_behavior_policy_normalizes_values_and_presets_without_model_mutation():
    settings=AppSettings(
        wd_general_threshold=2.0,wd_character_threshold=0.0,
        wd_rating_threshold=.42,wd_consensus_minimum=400,
        prepare_confidence_preset="invalid",prepare_tag_vote_minimum=0,
    )
    policy=AutomationBehaviorPolicy.from_settings(settings)

    assert policy.wd_general_threshold==.95
    assert policy.wd_character_threshold==.05
    assert policy.wd_rating_threshold==.42
    assert policy.wd_consensus_minimum==99
    assert policy.prepare_confidence_preset=="custom"
    assert policy.prepare_tag_vote_minimum==1

    maximum=policy.workflow_preset(
        "maximum",tag_ready=True,description_ready=False,
        enabled_tag_models=3,
    )
    assert maximum.auto_run_wd_on_managed_images
    assert not maximum.auto_run_joy_on_managed_images
    assert maximum.auto_merge_ai_tags
    assert maximum.prepare_confirm_safe_tags
    assert not maximum.prepare_preferred_descriptions
    assert maximum.wd_consensus_minimum==2
    assert maximum.prepare_confidence_preset=="balanced"
    assert settings.enabled_wd_taggers==[
        "SmilingWolf/wd-eva02-large-tagger-v3"
    ]


def test_library_check_policy_round_trips_only_trigger_and_scope():
    settings=AppSettings(
        validate_library_on_startup=False,include_subfolders=False,
    )
    policy=LibraryCheckPolicy.from_settings(settings)
    assert policy==LibraryCheckPolicy(False,False)

    updated=LibraryCheckPolicy(True,True)
    updated.apply_to(settings)
    assert settings.validate_library_on_startup is True
    assert settings.include_subfolders is True


def test_export_content_policy_normalizes_and_round_trips_rating_boundary():
    settings=AppSettings(export_content_level="questionable")
    assert ExportContentPolicy.from_settings(settings)==(
        ExportContentPolicy("questionable")
    )
    ExportContentPolicy("future-rating").apply_to(settings)
    assert settings.export_content_level=="explicit"


@pytest.fixture
def behavior_page(monkeypatch,tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    import qt_app.automation_page as automation_module

    app=QApplication.instance() or QApplication([])
    user=tmp_path/"user"
    monkeypatch.setattr(automation_module,"USER_DATA_DIR",user)
    knowledge=TagDatabase(user/"tags.json")
    knowledge.add_known_tag("example",category="image")
    knowledge.save()
    settings=AppSettings(
        wd_general_threshold=.35,wd_character_threshold=.85,
        wd_rating_threshold=.35,auto_merge_ai_tags=False,
    )
    settings.save=Mock()
    state=SimpleNamespace(
        knowledge=knowledge,dataset=DatasetManager(knowledge=knowledge),
        events=EventBus(),settings=settings,
        moves=SimpleNamespace(can_undo=Mock(return_value=False),journal=None),
        begin_long_operation=Mock(return_value=(True,"")),
        update_long_operation=Mock(),finish_long_operation=Mock(),
        request_long_operation_cancel=Mock(return_value=True),
    )
    page=automation_module.AutomationPage(state)
    page.show(); app.processEvents()
    yield app,page,state
    page.close(); app.processEvents()


def _bind_synthetic_library(page,state,root,images):
    """Match the federated, rooted Dataset authority used by the real shell."""
    from core import FederatedDatasetManager
    from core.library_profiles import LibraryProfile,LibraryProfileRegistry,LibraryRole

    root.mkdir(exist_ok=True)
    profile=LibraryProfile.create("Synthetic library",root,LibraryRole.LOCAL_ONLY)
    registry=LibraryProfileRegistry((profile,))
    state.settings.set_library_registry(registry,active_library_id=profile.stable_id)
    state.dataset=FederatedDatasetManager(
        registry,preferred_library_id=profile.stable_id,
        scope_library_ids=(profile.stable_id,),knowledge=state.knowledge,
    )
    manager=state.dataset.manager(profile.stable_id)
    manager.root=root
    manager.images=list(images)
    state.dataset.set_library_availability(profile.stable_id,"current")
    page.set_dataset(state.dataset)


def _synthetic_image(path):
    from PySide6.QtGui import QColor,QImage
    image=QImage(8,8,QImage.Format_ARGB32)
    image.fill(QColor("#4b5137"))
    assert image.save(str(path))


def test_automation_value_controls_scroll_page_without_editing_or_saving(
    behavior_page,
):
    from PySide6.QtCore import QPoint,QPointF,Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QComboBox,QDoubleSpinBox,QSpinBox

    app,page,state=behavior_page
    page.tabs.setCurrentWidget(page.fact_expansion_tab)
    page.resize(700,420); app.processEvents()
    covered=set()
    for key,scroll in page.policy_scrolls.items():
        section=("ai" if key.startswith("ai") else
                 "organization" if key.startswith("organization") else key)
        page.policy_sections.setCurrentIndex(page.policy_section_indexes[section])
        if section=="ai":page.behavior_detail_tabs.setCurrentWidget(scroll)
        if section=="organization":page.organization_detail_tabs.setCurrentWidget(scroll)
        app.processEvents()
        # Short focused tabs need not scroll. Give the viewport a bounded
        # overflow so wheel routing is still exercised for their controls.
        scroll.widget().setMinimumHeight(scroll.viewport().height()+300)
        app.processEvents()
        assert scroll.verticalScrollBar().maximum()>0
        content=scroll.widget()
        controls=[
            control
            for kind in (QComboBox,QSpinBox,QDoubleSpinBox)
            for control in content.findChildren(kind)
            if control.isEnabled()
        ]
        covered.update(type(control) for control in controls)
        for control in controls:
            _assert_control_wheel_scrolls(
                app,page,state,scroll,control,QComboBox,QWheelEvent,
                QPoint,QPointF,Qt,
            )
    assert covered=={QComboBox,QSpinBox,QDoubleSpinBox}

    before=page.behavior_consensus.value()
    page.behavior_consensus.stepUp()
    assert page.behavior_consensus.value()==before+1
    assert page.save_behavior.isEnabled()


def _assert_control_wheel_scrolls(
    app,page,state,scroll,control,QComboBox,QWheelEvent,QPoint,QPointF,Qt,
):
    for focused in (False,True):
        if focused:
            control.setFocus()
        else:
            control.clearFocus(); page.setFocus()
        app.processEvents()
        assert control.hasFocus() is focused
        scroll.verticalScrollBar().setValue(0)
        before=(
            control.currentIndex() if isinstance(control,QComboBox)
            else control.value()
        )
        state.settings.save.reset_mock()
        event=QWheelEvent(
            QPointF(5,5),QPointF(5,5),QPoint(),QPoint(0,-120),
            Qt.NoButton,Qt.NoModifier,Qt.ScrollUpdate,False,
        )

        app.sendEvent(control,event)

        after=(
            control.currentIndex() if isinstance(control,QComboBox)
            else control.value()
        )
        assert after==before,control.objectName() or type(control).__name__
        assert scroll.verticalScrollBar().value()>0
        state.settings.save.assert_not_called()


def test_automation_owns_staged_behavior_save_without_starting_work(behavior_page):
    app,page,state=behavior_page
    changed=Mock(); page.behavior_changed.connect(changed)

    assert page.open_function("automation.behavior.ai",{"origin":"setup"})
    assert page.tabs.currentWidget() is page.fact_expansion_tab
    assert page.behavior_preset.hasFocus()
    assert not page.save_behavior.isEnabled()

    page.behavior_auto_confirm.setChecked(True)
    page.behavior_general_threshold.setValue(.45)
    page.behavior_prepare_preset.setCurrentIndex(
        page.behavior_prepare_preset.findData("permissive")
    )
    app.processEvents()

    assert page.behavior_consensus.minimum()==2
    assert page.behavior_consensus.value()>=2
    assert page.behavior_prepare_votes.value()==1
    assert not page.behavior_prepare_external_vote.isChecked()
    assert page.save_behavior.isEnabled()
    assert "not been saved or run" in page.behavior_status.text()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()

    page.save_behavior.click(); app.processEvents()

    state.settings.save.assert_called_once_with()
    assert state.settings.auto_merge_ai_tags
    assert state.settings.wd_consensus_minimum>=2
    assert state.settings.wd_general_threshold==pytest.approx(.45)
    assert state.settings.prepare_confidence_preset=="permissive"
    assert state.settings.prepare_tag_vote_minimum==1
    assert not state.settings.prepare_external_evidence_vote
    assert not page.save_behavior.isEnabled()
    assert "no job was started" in page.behavior_status.text()
    changed.assert_called_once_with()
    state.begin_long_operation.assert_not_called()


def test_behavior_save_failure_keeps_staged_controls_and_restores_active_policy(
    behavior_page,
):
    app,page,state=behavior_page
    original=AutomationBehaviorPolicy.from_settings(state.settings)
    page.behavior_general_threshold.setValue(.55); app.processEvents()
    state.settings.save.side_effect=OSError("simulated verified-save failure")

    with patch("qt_app.automation_page.QMessageBox.warning") as warning:
        assert page._save_behavior_settings() is False

    assert AutomationBehaviorPolicy.from_settings(state.settings)==original
    assert page.behavior_general_threshold.value()==pytest.approx(.55)
    assert page.save_behavior.isEnabled()
    assert "prior verified behavior remains active" in page.behavior_status.text()
    warning.assert_called_once()


def test_review_preset_is_preview_only_until_staged_and_saved(behavior_page):
    app,page,state=behavior_page
    page.behavior_auto_wd.setChecked(True)
    page.behavior_prepare_confirm.setChecked(True)
    page._behavior_saved_policy=page._behavior_policy_from_controls()
    page.save_behavior.setEnabled(False)
    state.settings.save.reset_mock()

    page.behavior_preset.setCurrentIndex(
        page.behavior_preset.findData("review")
    )
    app.processEvents()

    assert page.behavior_auto_wd.isChecked()
    assert page.behavior_prepare_confirm.isChecked()
    assert page.stage_behavior_preset.isEnabled()
    changes={
        page.behavior_preset_changes.topLevelItem(i).text(0):tuple(
            page.behavior_preset_changes.topLevelItem(i).text(column)
            for column in (1,2)
        ) for i in range(page.behavior_preset_changes.topLevelItemCount())
    }
    assert changes["Analyze Tags after library checks"]==("On","Off")
    assert changes["Confirm safe Tags during Prepare"]==("On","Off")
    assert "nothing is saved until Save AI / Prepare Defaults" in (
        page.behavior_preset_preview.text()
    )
    state.settings.save.assert_not_called()

    page.stage_behavior_preset.click(); app.processEvents()
    assert not page.behavior_auto_wd.isChecked()
    assert not page.behavior_prepare_confirm.isChecked()
    assert page.save_behavior.isEnabled()
    assert page.behavior_preset.currentData()==""
    assert page.behavior_preset_changes.isHidden()
    assert "Preset changes are staged" in page.behavior_preset_preview.text()
    state.settings.save.assert_not_called()


@pytest.mark.parametrize("pending",("controls","preview"))
def test_background_readiness_keeps_pending_behavior(behavior_page,pending):
    _app,page,state=behavior_page
    if pending=="controls":
        page.behavior_prepare_reuse_value.setValue(42)
    else:
        page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("review"))
    staged=page._behavior_policy_from_controls()
    preview=page._behavior_preview_policy
    task=object(); page._capability_task=task
    page._behavior_capability_complete(task,(True,True,2))
    assert page._behavior_policy_from_controls()==staged
    assert page._behavior_preview_policy==preview
    assert page.save_behavior.isEnabled()==(pending=="controls")
    assert page._behavior_capability_result==(True,True,2)
    assert page.discard_behavior.isEnabled()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()


def test_ai_model_handoff_keeps_preset_review_and_refreshes_without_saving(
    behavior_page,monkeypatch,
):
    app,page,state=behavior_page
    monkeypatch.setattr(page,"_behavior_capabilities",lambda:(False,False,0))
    page.settings_navigation.select_section("ai")
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("maximum"))
    assert page._behavior_preview_policy is not None
    assert not page.choose_ai_models.isHidden()
    requested=[]
    page.ai_setup_requested.connect(requested.append)
    page.choose_ai_models.click()
    assert requested==["sdxl"]
    assert page._behavior_preview_policy is not None
    state.settings.save.assert_not_called()
    monkeypatch.setattr(page,"_behavior_capabilities",lambda:(True,True,2))
    page.refresh_behavior_prerequisites(); app.processEvents()
    assert page.choose_ai_models.isHidden()
    assert page._behavior_preview_policy is not None
    assert page.behavior_preset.currentData()=="maximum"
    assert page.stage_behavior_preset.isEnabled()
    assert not page.save_behavior.isEnabled()
    state.settings.save.assert_not_called()


def test_ai_model_handoff_keeps_expert_policy_draft_and_targets_description(
    behavior_page,monkeypatch,
):
    _app,page,state=behavior_page
    monkeypatch.setattr(page,"_behavior_capabilities",lambda:(True,False,1))
    page.behavior_general_threshold.setValue(.6)
    assert page.save_behavior.isEnabled()
    requested=[]
    page.ai_setup_requested.connect(requested.append)
    page.choose_ai_models.click()
    assert requested==["descriptions"]
    page.refresh_behavior_prerequisites()
    assert page.behavior_general_threshold.value()==.6
    assert page.save_behavior.isEnabled()
    assert "still unsaved" in page.behavior_status.text()
    state.settings.save.assert_not_called()


def test_discard_behavior_restores_saved_scope_and_clears_preset(behavior_page):
    _app,page,state=behavior_page
    saved=AutomationBehaviorPolicy.from_settings(state.settings)
    page.library_check_startup.setChecked(not page.library_check_startup.isChecked())
    other_draft=page.library_check_startup.isChecked()
    page.behavior_prepare_reuse_value.setValue(42)
    page.behavior_general_threshold.setValue(.6)
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("review"))
    page.discard_behavior.click()
    assert page._behavior_policy_from_controls()==saved
    assert not page.save_behavior.isEnabled()
    assert not page.discard_behavior.isEnabled()
    assert page._behavior_preview_policy is None
    assert page.behavior_preset.currentData()==""
    assert page.behavior_preset_changes.isHidden()
    assert page.library_check_startup.isChecked()==other_draft
    assert page.save_library_check_policy.isEnabled()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()


def test_preset_preview_invalidates_after_manual_edit(behavior_page):
    _app,page,state=behavior_page
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("review"))
    assert page._behavior_preview_policy is not None
    page.behavior_prepare_reuse_value.setValue(42)
    page._stage_behavior_preset()
    assert page.behavior_prepare_reuse_value.value()==42
    assert page._behavior_preview_policy is None
    assert page.behavior_preset_changes.isHidden()
    assert not page.stage_behavior_preset.isEnabled()
    state.settings.save.assert_not_called()


def test_failed_readiness_keeps_dirty_status_and_retry_save(behavior_page):
    _app,page,state=behavior_page
    page.behavior_prepare_reuse_value.setValue(42)
    task=object(); page._capability_task=task
    page._behavior_capability_failed(task,"Synthetic unavailable component")
    assert "Pending changes kept" in page.behavior_status.text()
    assert page.save_behavior.isEnabled()
    with patch("qt_app.automation_page.QMessageBox.warning"):
        state.settings.save.side_effect=OSError("Synthetic disk error")
        assert not page._save_behavior_settings()
    assert state.settings.prepare_ai_skip_value!=42
    assert page.behavior_prepare_reuse_value.value()==42
    assert page.discard_behavior.isEnabled()
    state.settings.save.side_effect=None
    assert page._save_behavior_settings()
    assert state.settings.prepare_ai_skip_value==42
    assert not page.discard_behavior.isEnabled()


def test_behavior_save_reopens_exact_values_without_starting_work(behavior_page,tmp_path):
    _app,page,state=behavior_page
    path=tmp_path/"saved-policy.json"
    state.settings.save=lambda:AppSettings.save(state.settings,path)
    page.behavior_prepare_reuse_value.setValue(42)
    page.behavior_auto_wd.setChecked(True)
    expected=page._behavior_policy_from_controls()
    assert page._save_behavior_settings()
    state.settings=AppSettings.load(path)
    page._refresh_behavior_settings()
    assert page._behavior_policy_from_controls()==expected
    assert not page.save_behavior.isEnabled()
    assert not page.discard_behavior.isEnabled()
    state.begin_long_operation.assert_not_called()


def test_failed_readiness_keeps_preview_only_stageable(behavior_page):
    _app,page,state=behavior_page
    page.behavior_preset.setCurrentIndex(page.behavior_preset.findData("review"))
    preview=page._behavior_preview_policy
    task=object(); page._capability_task=task
    page._behavior_capability_failed(task,"Synthetic unavailable component")
    assert page._behavior_preview_policy==preview
    assert page.stage_behavior_preset.isEnabled()
    assert not page.behavior_preset_changes.isHidden()
    assert not page.save_behavior.isEnabled()
    assert page.discard_behavior.isEnabled()
    assert "Pending changes kept" in page.behavior_status.text()
    state.settings.save.assert_not_called()


def test_evidence_intake_policy_stages_saves_and_requests_contextual_refresh(
    behavior_page,
):
    app,page,state=behavior_page
    state.settings.auto_import_source_evidence=False
    page._refresh_evidence_intake_settings()
    state.settings.save.reset_mock()
    changed=Mock(); page.evidence_policy_changed.connect(changed)

    assert page.open_function("automation.evidence.intake",{"origin":"setup"})
    assert page.evidence_intake_auto.hasFocus()
    page.evidence_intake_auto.setChecked(True); app.processEvents()

    assert page.save_evidence_intake.isEnabled()
    assert "not been saved or run" in page.evidence_intake_status.text()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()

    assert page._save_evidence_intake_settings()
    assert ExternalEvidenceIntakePolicy.from_settings(state.settings)==(
        ExternalEvidenceIntakePolicy(auto_import_source_evidence=True)
    )
    state.settings.save.assert_called_once_with()
    changed.assert_called_once_with(True)
    state.begin_long_operation.assert_not_called()


def test_evidence_intake_save_failure_restores_active_policy(behavior_page):
    app,page,state=behavior_page
    original=ExternalEvidenceIntakePolicy.from_settings(state.settings)
    page.evidence_intake_auto.setChecked(not original.auto_import_source_evidence)
    app.processEvents()
    state.settings.save.side_effect=OSError("simulated verified-save failure")

    with patch("qt_app.automation_page.QMessageBox.warning") as warning:
        assert page._save_evidence_intake_settings() is False

    assert ExternalEvidenceIntakePolicy.from_settings(state.settings)==original
    assert page.save_evidence_intake.isEnabled()
    assert "prior verified intake policy remains active" in (
        page.evidence_intake_status.text()
    )
    warning.assert_called_once()


def test_automation_owns_staged_organization_policy_without_starting_work(
    behavior_page,
):
    app,page,state=behavior_page
    changed=Mock(); page.organization_policy_changed.connect(changed)
    assert not page.organization_fallback_enabled.isChecked()
    assert not page.organization_fallback.isEnabled()
    assert "Missing values are skipped" in page.organization_route_preview.text()
    character_type=page.organization_general_levels[2].findData("character_type")
    page.organization_general_levels[2].setCurrentIndex(character_type)
    page.organization_fallback_enabled.setChecked(True)
    page.organization_naming.setCurrentIndex(
        page.organization_naming.findData(LIBRARY_NAMING_KEEP)
    )
    app.processEvents()

    assert page.save_organization_policy.isEnabled()
    assert "not been saved or applied" in page.organization_status.text()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()

    assert page._save_organization_settings()
    assert state.settings.organization_profile["levels"][2]=="character_type"
    assert state.settings.organization_profile["fallback_enabled"] is True
    assert state.settings.library_move_naming_policy==LIBRARY_NAMING_KEEP
    state.settings.save.assert_called_once_with()
    changed.assert_called_once_with(state.settings.organization_profile)
    state.begin_long_operation.assert_not_called()
    assert not page.save_organization_policy.isEnabled()


def test_organization_policy_save_failure_restores_active_policy(behavior_page):
    _app,page,state=behavior_page
    original_profile=dict(state.settings.organization_profile)
    original_naming=state.settings.library_move_naming_policy
    page.organization_fallback_enabled.setChecked(True)
    page.organization_fallback.setText("Needs Review")
    state.settings.save.side_effect=OSError("simulated verified-save failure")

    with patch("qt_app.automation_page.QMessageBox.warning") as warning:
        assert page._save_organization_settings() is False

    assert state.settings.organization_profile==original_profile
    assert state.settings.library_move_naming_policy==original_naming
    assert page.save_organization_policy.isEnabled()
    assert "prior verified organization policy remains active" in (
        page.organization_status.text()
    )
    warning.assert_called_once()


def test_automation_owns_staged_library_check_trigger_and_scope(behavior_page):
    app,page,state=behavior_page
    page.library_check_startup.setChecked(
        not page.library_check_startup.isChecked()
    )
    page.library_check_subfolders.setChecked(
        not page.library_check_subfolders.isChecked()
    )
    app.processEvents()

    assert page.save_library_check_policy.isEnabled()
    assert "not been saved or run" in page.library_check_status.text()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()

    assert page._save_library_check_settings()
    assert LibraryCheckPolicy.from_settings(state.settings)==(
        page._library_check_policy_from_controls()
    )
    state.settings.save.assert_called_once_with()
    state.begin_long_operation.assert_not_called()
    assert not page.save_library_check_policy.isEnabled()


def test_library_check_policy_save_failure_restores_active_policy(behavior_page):
    _app,page,state=behavior_page
    original=LibraryCheckPolicy.from_settings(state.settings)
    page.library_check_startup.setChecked(
        not page.library_check_startup.isChecked()
    )
    state.settings.save.side_effect=OSError("simulated verified-save failure")

    with patch("qt_app.automation_page.QMessageBox.warning") as warning:
        assert page._save_library_check_settings() is False

    assert LibraryCheckPolicy.from_settings(state.settings)==original
    assert page.save_library_check_policy.isEnabled()
    assert "prior verified library-check policy remains active" in (
        page.library_check_status.text()
    )
    warning.assert_called_once()


def test_automation_owns_staged_dataset_export_content_boundary(behavior_page):
    app,page,state=behavior_page
    page.export_content_rating.setCurrentIndex(
        page.export_content_rating.findData("questionable")
    )
    app.processEvents()

    assert page.save_export_content_policy.isEnabled()
    assert "not been saved or applied" in page.export_content_status.text()
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()

    assert page._save_export_content_settings()
    assert state.settings.export_content_level=="questionable"
    state.settings.save.assert_called_once_with()
    state.begin_long_operation.assert_not_called()
    assert not page.save_export_content_policy.isEnabled()


def test_export_and_protection_have_separate_destinations_and_save_boundaries(behavior_page):
    app,page,state=behavior_page
    nav=page.settings_navigation
    assert nav.select_section("exports")
    assert nav.current_section=="exports"
    assert page.export_content_rating.isVisible()
    assert not page.external_write_backup_mode.isVisible()
    page.export_content_rating.setCurrentIndex(
        page.export_content_rating.findData("questionable")
    )
    app.processEvents()
    assert page.save_export_content_policy.isEnabled()
    state.settings.save.assert_not_called()

    nav.search.setText("Back up originals before external writes")
    app.processEvents()
    assert nav.section_list.count()==1
    nav.section_list.setCurrentRow(0); app.processEvents()
    assert nav.current_section=="protection"
    assert page.external_write_backup_mode.hasFocus()
    assert page.export_content_rating.currentData()=="questionable"
    nav.search.clear(); app.processEvents()
    assert nav.select_section("protection")
    assert nav.current_section=="protection"
    assert page.external_write_backup_mode.isVisible()
    assert not page.export_content_rating.isVisible()
    assert "saves this policy immediately" in page.external_write_save_note.text()
    page.external_write_backup_mode.setCurrentIndex(
        page.external_write_backup_mode.findData("ask")
    )
    app.processEvents()
    assert state.settings.external_write_backup_mode=="ask"
    state.settings.save.assert_called_once_with()
    assert nav.select_section("exports")
    assert page.export_content_rating.currentData()=="questionable"
    assert page.save_export_content_policy.isEnabled()


def test_export_content_policy_save_failure_restores_active_policy(behavior_page):
    _app,page,state=behavior_page
    original=ExportContentPolicy.from_settings(state.settings)
    page.export_content_rating.setCurrentIndex(
        page.export_content_rating.findData("general")
    )
    state.settings.save.side_effect=OSError("simulated verified-save failure")

    with patch("qt_app.automation_page.QMessageBox.warning") as warning:
        assert page._save_export_content_settings() is False

    assert ExportContentPolicy.from_settings(state.settings)==original
    assert page.save_export_content_policy.isEnabled()
    assert "prior verified export content policy remains active" in (
        page.export_content_status.text()
    )
    warning.assert_called_once()


def test_dataset_owns_explicit_external_evidence_import_entry(behavior_page,tmp_path):
    import qt_app.dataset_page as dataset_module
    from PySide6.QtWidgets import QComboBox,QDialog

    app,_automation,state=behavior_page
    root=tmp_path/"library"; root.mkdir()
    image=root/"sample.png"; _synthetic_image(image)
    plan=object()
    scope=QComboBox()
    scope.addItem("Selected Images",("selected",""))
    scope.addItem("Matching Results",("current_filter",""))
    fake_dialog=SimpleNamespace(plan=plan,scope=scope,exec=Mock(return_value=QDialog.Accepted))
    with patch.object(
        dataset_module,"ExternalEvidenceImportDialog",return_value=fake_dialog,
    ):
        page=dataset_module.DatasetPage(state)
        _bind_synthetic_library(page,state,root,(image,))
        requested=Mock(); page.refresh_external_evidence.connect(requested)
        try:
            assert page.import_external_evidence_action.text()==(
                "Import External Evidence…"
            )
            page.import_external_evidence_action.trigger(); app.processEvents()
            requested.assert_called_once_with(plan)
            state.begin_long_operation.assert_not_called()
        finally:
            page.close(); app.processEvents()


def test_dataset_inspector_uses_one_scoped_actions_menu(behavior_page):
    import qt_app.dataset_page as dataset_module

    app,_automation,state=behavior_page
    page=dataset_module.DatasetPage(state)
    try:
        actions=[
            action.text() for action in page.inspector_actions.menu().actions()
            if not action.isSeparator()
        ]
        assert page.inspector_actions.text()=="Image Actions"
        assert page.inspector_actions.accessibleName()==(
            "Actions for the inspected image"
        )
        assert actions==[
            "Choose How to Change This Image…",
            "Edit Image Data…","Resize This Image…","Remix This Image…",
            "Animate This Image…","Create Generation Setup from Image…",
            "Review Saved Edit…","Back Up Tags to Metadata…",
            "Manage Exceptions…","Open Externally","Reorganize Image…",
            "Move to Problems…","Move to Recycle Bin…","Review Move History…",
        ]
        assert not hasattr(page,"inspector_more_toggle")
    finally:
        page.close(); app.processEvents()


def test_guided_image_change_refuses_missing_inspected_source(
    behavior_page, monkeypatch, tmp_path,
):
    from qt_app import image_change_goal_dialog
    from qt_app.dataset_page import DatasetPage

    app, _automation, state = behavior_page
    page = DatasetPage(state)
    notice = Mock()
    chooser = Mock()
    monkeypatch.setattr(image_change_goal_dialog.QMessageBox, "information", notice)
    monkeypatch.setattr(image_change_goal_dialog, "choose_image_change_goal", chooser)
    try:
        image_change_goal_dialog.open_image_change_goal(page, tmp_path / "missing.png")
        notice.assert_called_once()
        chooser.assert_not_called()
    finally:
        page.close(); app.processEvents()


def test_dataset_guided_image_action_keeps_inspected_scope_and_busy_guard(
    behavior_page, monkeypatch,
):
    import qt_app.dataset_page as dataset_module
    from qt_app import image_change_goal_dialog

    app, _automation, state = behavior_page
    page = dataset_module.DatasetPage(state)
    opened = Mock(); notice = Mock()
    monkeypatch.setattr(image_change_goal_dialog, "open_image_change_goal", opened)
    monkeypatch.setattr(dataset_module, "show_operation_in_progress", notice)
    action = next(item for item in page.inspector_actions.menu().actions()
                  if item.text() == "Choose How to Change This Image…")
    try:
        page.current_path = Path("inspected.png")
        page.batch_selected = {"different-checked.png"}
        action.trigger()
        opened.assert_called_once_with(page, Path("inspected.png"))
        page._batch_task = object()
        action.trigger()
        opened.assert_called_once()
        notice.assert_called_once_with(page, "Dataset task")
    finally:
        page.close(); app.processEvents()


def test_dataset_inspector_resize_uses_only_inspected_image_and_busy_guard(behavior_page,monkeypatch):
    import qt_app.dataset_page as dataset_module
    import qt_app.resolution_dialog as resolution_module

    app,_automation,state=behavior_page
    page=dataset_module.DatasetPage(state)
    opened=Mock(); busy_notice=Mock()
    monkeypatch.setattr(resolution_module,"open_resolution_workspace",opened)
    monkeypatch.setattr(dataset_module,"show_operation_in_progress",busy_notice)
    action=next(action for action in page.inspector_actions.menu().actions()
                if action.text()=="Resize This Image…")
    try:
        page.current_path=Path("inspected.png")
        page.batch_selected={"different-checked.png"}
        action.trigger()
        opened.assert_called_once_with(page,paths=(Path("inspected.png"),))
        assert action not in page.inspector_write_buttons

        page.current_path=None
        action.trigger()
        opened.assert_called_once()

        page.current_path=Path("inspected.png")
        page._batch_task=object()
        action.trigger()
        opened.assert_called_once()
        busy_notice.assert_called_once_with(page,"Dataset task")
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("label,action_id", [
    ("Remix This Image…", "remix"),
    ("Animate This Image…", "animate_this_image"),
])
def test_dataset_inspector_create_actions_keep_inspected_source_and_busy_guard(
    behavior_page, monkeypatch, label, action_id,
):
    import qt_app.dataset_page as dataset_module
    from qt_app import generation_workflow, video_generation_workflow

    app,_automation,state=behavior_page
    page=dataset_module.DatasetPage(state)
    opened=Mock(); busy_notice=Mock()
    if action_id=="remix":
        monkeypatch.setattr(generation_workflow,"open_generation_workspace",opened)
    else:
        monkeypatch.setattr(video_generation_workflow,"open_video_generation_workspace",opened)
    monkeypatch.setattr(dataset_module,"show_operation_in_progress",busy_notice)
    action=next(action for action in page.inspector_actions.menu().actions()
                if action.text()==label)
    try:
        page.current_path=Path("inspected.png")
        page.batch_selected={"different-checked.png"}
        action.trigger()
        if action_id=="remix":
            opened.assert_called_once_with(page,paths=(Path("inspected.png"),),remix=True)
        else:
            opened.assert_called_once_with(page,source_path=Path("inspected.png"))

        page.current_path=None
        action.trigger()
        assert opened.call_count==1

        page.current_path=Path("inspected.png")
        page._batch_task=object()
        action.trigger()
        assert opened.call_count==1
        busy_notice.assert_called_once_with(page,"Dataset task")
    finally:
        page.close(); app.processEvents()


def test_dataset_narrow_layout_switches_between_gallery_and_inspector(
    behavior_page,tmp_path,
):
    import qt_app.dataset_page as dataset_module

    app,_automation,state=behavior_page
    root=tmp_path/"library"; root.mkdir()
    selected=root/"selected.png"; _synthetic_image(selected)
    page=dataset_module.DatasetPage(state)
    _bind_synthetic_library(page,state,root,(selected,))
    page.current_path=selected
    page.show(); app.processEvents()
    try:
        page.width=lambda:900
        page._narrow_inspector_open=False
        page.update_responsive_layout(); app.processEvents()
        assert not page.browser.isHidden()
        assert page.inspector.isHidden()
        assert page.header._compact_mode
        assert page.header._status_footer_binding.footer.isAncestorOf(page.header.status)
        assert page.header._layout.indexOf(page.header.status)==-1
        assert page.header._header_row.indexOf(page.header.status)==-1
        assert page.library_actions.minimumWidth()>=(
            page.library_actions.fontMetrics().horizontalAdvance(
                page.library_actions.text()
            )+24
        )
        assert not page.inspect_current_button.isHidden()
        assert page.inspector_back_button.isHidden()
        assert page.gallery_primary_row.indexOf(page.selection_header)==-1
        assert page.gallery_narrow_row.indexOf(page.selection_header)>=0

        page.show_current_inspector(); app.processEvents()
        assert page.browser.isHidden()
        assert not page.inspector.isHidden()
        assert not page.inspector_back_button.isHidden()

        page.show_dataset_browser(); app.processEvents()
        assert not page.browser.isHidden()
        assert page.inspector.isHidden()

        page.width=lambda:1400
        page.update_responsive_layout(); app.processEvents()
        assert not page.browser.isHidden()
        assert not page.inspector.isHidden()
        assert not page.header._compact_mode
        assert page.header._status_footer_binding.footer.isAncestorOf(page.header.status)
        assert page.header._header_row.indexOf(page.header.status)==-1
        assert page.header._layout.indexOf(page.header.status)==-1
        assert page.inspector_back_button.isHidden()
        assert page.gallery_primary_row.indexOf(page.selection_header)>=0
        assert page.gallery_narrow_row.indexOf(page.selection_header)==-1
    finally:
        page.close(); app.processEvents()


def test_dataset_summary_visibility_is_persistent_and_selection_neutral(
    behavior_page,tmp_path,
):
    from PySide6.QtCore import QSettings,Qt
    from PySide6.QtTest import QTest
    import qt_app.dataset_page as dataset_module

    app,_automation,state=behavior_page
    ui_settings=QSettings(str(tmp_path/"dataset-ui.ini"),QSettings.IniFormat)
    ui_settings.setValue("dataset/summary_visible",False)
    root=tmp_path/"library"; root.mkdir()
    first=root/"first.png"; second=root/"second.png"
    _synthetic_image(first); _synthetic_image(second)
    page=dataset_module.DatasetPage(state,ui_settings=ui_settings)
    _bind_synthetic_library(page,state,root,(first,second))
    page.width=lambda:1400
    page.current_path=first
    page.show(); page.update_responsive_layout(); app.processEvents()
    try:
        assert page.inspector.isHidden()
        assert page.summary_visibility_button.isChecked()
        assert page.summary_visibility_button.text()==""
        assert not page.summary_visibility_button.icon().isNull()
        assert page.summary_visibility_button.menu() is None

        page.current_path=second
        page.update_responsive_layout(); app.processEvents()
        assert page.inspector.isHidden()
        assert page.current_path==second

        page.summary_visibility_button.click(); app.processEvents()
        assert not page.inspector.isHidden()
        assert page.current_path==second
        assert ui_settings.value("dataset/summary_visible",type=bool) is True

        QTest.keyClick(page.summary_visibility_button,Qt.Key_Space); app.processEvents()
        assert page.inspector.isHidden()
        assert ui_settings.value("dataset/summary_visible",type=bool) is False
    finally:
        page.close(); app.processEvents()


def test_dataset_gallery_reflows_after_summary_resizes_its_viewport(
    behavior_page,tmp_path,
):
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    import qt_app.dataset_page as dataset_module

    app,_automation,state=behavior_page
    ui_settings=QSettings(str(tmp_path/"dataset-reflow-ui.ini"),QSettings.IniFormat)
    ui_settings.setValue("dataset/summary_visible",False)
    root=tmp_path/"library"; root.mkdir()
    paths=[]
    for index in range(12):
        path=root/f"dataset-{index:02d}.png"
        _synthetic_image(path); paths.append(path)
    page=dataset_module.DatasetPage(state,ui_settings=ui_settings)
    _bind_synthetic_library(page,state,root,paths)
    page.resize(1400,720); page.width=lambda:1400
    page.show(); app.processEvents()
    try:
        page.filtered=list(paths)
        page.render_page()
        QTest.qWait(80)
        assert page.inspector.isHidden()
        full_columns=page.gallery_columns()
        page.batch_selected={paths[1]}
        page.gallery.set_paths(
            paths,columns=full_columns,
            card_width=page.settings.gallery_card_width,
            show_marks=True,selected=page.batch_selected,
        )
        page.cards=page.gallery.cards
        page._last_gallery_columns=full_columns
        card_ids={path:id(card) for path,card in page.cards.items()}

        page.current_path=paths[0]
        page.toggle_summary()
        QTest.qWait(50)

        assert not page.inspector.isHidden()
        assert ui_settings.value("dataset/summary_visible",type=bool) is True
        assert page.gallery_columns()<full_columns
        assert page.gallery._columns==page.gallery_columns()
        assert card_ids=={path:id(card) for path,card in page.cards.items()}
        assert page.batch_selected=={paths[1]}
    finally:
        page.close(); app.processEvents()


def test_ingest_summary_visibility_is_persistent_and_selection_neutral(
    behavior_page,tmp_path,monkeypatch,
):
    from PySide6.QtCore import QSettings,Qt
    from PySide6.QtTest import QTest
    import qt_app.ingest_page as ingest_module

    app,_automation,state=behavior_page
    incoming=tmp_path/"incoming"; incoming.mkdir()
    state.settings.ingest_directory=str(incoming)
    monkeypatch.setattr(
        ingest_module.IngestPage,"_start_conflict_preparation",lambda self:None,
    )
    ui_settings=QSettings(str(tmp_path/"ingest-ui.ini"),QSettings.IniFormat)
    ui_settings.setValue("ingest/summary_visible",False)
    page=ingest_module.IngestPage(
        state,defer_expensive_initialization=True,ui_settings=ui_settings,
    )
    page.width=lambda:1400
    first=incoming/"first.png"; second=incoming/"second.png"
    _synthetic_image(first); _synthetic_image(second)
    page.images=[first,second]
    page.current_path=first
    page._sync_empty_inventory_presentation()
    page.show(); page.update_responsive_layout(); app.processEvents()
    try:
        assert page.review_panel.isHidden()
        assert page.summary_visibility_button.isChecked()
        assert page.summary_visibility_button.text()==""
        assert not page.summary_visibility_button.icon().isNull()
        assert page.summary_visibility_button.menu() is None

        page.current_path=second
        page.update_responsive_layout(); app.processEvents()
        assert page.review_panel.isHidden()
        assert page.current_path==second

        page.summary_visibility_button.click(); app.processEvents()
        assert not page.review_panel.isHidden()
        assert page.current_path==second
        assert ui_settings.value("ingest/summary_visible",type=bool) is True

        QTest.keyClick(page.summary_visibility_button,Qt.Key_Space); app.processEvents()
        assert page.review_panel.isHidden()
        assert ui_settings.value("ingest/summary_visible",type=bool) is False
    finally:
        page.close(); app.processEvents()


@pytest.mark.parametrize("label,action_id", [
    ("Remix This Image…","remix"),
    ("Animate This Image…","animate_this_image"),
])
def test_ingest_inspector_actions_keep_inspected_source_and_visible_busy_refusal(
    behavior_page,tmp_path,monkeypatch,label,action_id,
):
    import qt_app.ingest_page as ingest_module
    from qt_app import generation_workflow,video_generation_workflow

    app,_automation,state=behavior_page
    incoming=tmp_path/"incoming"; incoming.mkdir()
    state.settings.ingest_directory=str(incoming)
    monkeypatch.setattr(
        ingest_module.IngestPage,"_start_conflict_preparation",lambda self:None,
    )
    page=ingest_module.IngestPage(state,defer_expensive_initialization=True)
    first=incoming/"inspected.png"; second=incoming/"checked.png"
    _synthetic_image(first); _synthetic_image(second)
    opened=Mock(); notice=Mock(); unavailable=Mock()
    monkeypatch.setattr(
        generation_workflow if action_id=="remix" else video_generation_workflow,
        "open_generation_workspace" if action_id=="remix" else "open_video_generation_workspace",
        opened,
    )
    monkeypatch.setattr(ingest_module,"show_operation_in_progress",notice)
    monkeypatch.setattr(ingest_module.QMessageBox,"information",unavailable)
    actions=page.inspector_actions.menu().actions()
    action=next(item for item in actions if item.text()==label)
    try:
        assert [item.text() for item in actions if not item.isSeparator()]==[
            "Choose How to Change This Image…",
            "Edit Image Data…","Resize This Image…","Remix This Image…",
            "Animate This Image…","Create Generation Setup from Image…",
        ]
        assert not hasattr(page,"image_setup_button")
        assert not page.inspector_actions.isEnabled()
        page.current_path=first; page.selected={second}
        page._refresh_inspector_actions()
        assert page.inspector_actions.isEnabled()
        assert not page.inspector_setup_action.isEnabled()
        action.trigger()
        if action_id=="remix":
            opened.assert_called_once_with(page,paths=(first,),remix=True)
        else:
            opened.assert_called_once_with(page,source_path=first)
        assert page.selected=={second}

        page.current_path=None; page._refresh_inspector_actions()
        assert not page.inspector_actions.isEnabled()
        action.trigger(); assert opened.call_count==1

        page.current_path=second; page._batch_task=object()
        page._refresh_inspector_actions()
        action.trigger(); assert opened.call_count==1
        notice.assert_called_once_with(
            page,"Finish or stop the current Ingest batch before opening image work",
        )
        page._batch_task=None
        action.trigger(); assert opened.call_count==2
        if action_id=="remix":
            assert opened.call_args.kwargs["paths"]==(second,)
        else:
            assert opened.call_args.kwargs["source_path"]==second
        first.unlink()
        page.current_path=first; page._refresh_inspector_actions()
        action.trigger(); assert opened.call_count==2
        assert unavailable.call_args.args[1]=="Inspected image unavailable"
    finally:
        page.close(); app.processEvents()


def test_ingest_gallery_reflows_after_summary_resizes_its_viewport(
    behavior_page,tmp_path,monkeypatch,
):
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QColor,QImage
    from PySide6.QtTest import QTest
    import qt_app.ingest_page as ingest_module

    app,_automation,state=behavior_page
    incoming=tmp_path/"incoming"; incoming.mkdir()
    state.settings.ingest_directory=str(incoming)
    monkeypatch.setattr(
        ingest_module.IngestPage,"_start_conflict_preparation",lambda self:None,
    )
    ui_settings=QSettings(str(tmp_path/"ingest-reflow-ui.ini"),QSettings.IniFormat)
    ui_settings.setValue("ingest/summary_visible",False)
    page=ingest_module.IngestPage(
        state,defer_expensive_initialization=True,ui_settings=ui_settings,
    )
    page.resize(1400,720); page.width=lambda:1400
    page.show(); app.processEvents()
    try:
        paths=[]
        for index in range(12):
            path=incoming/f"ingest-{index:02d}.png"
            image=QImage(8,8,QImage.Format_ARGB32)
            image.fill(QColor("#4b5137")); assert image.save(str(path))
            paths.append(path)
        page.images=list(paths)
        page._sync_empty_inventory_presentation()
        assert page.review_panel.isHidden()
        full_columns=page.gallery_columns()
        page.selected={paths[1]}
        page.gallery.set_paths(
            paths,columns=full_columns,
            card_width=page.settings.gallery_card_width,
            show_marks=True,selected=page.selected,
        )
        page.cards=page.gallery.cards
        page._last_gallery_columns=full_columns
        card_ids={path:id(card) for path,card in page.cards.items()}

        page.current_path=paths[0]
        page.toggle_summary()
        QTest.qWait(50)

        assert not page.review_panel.isHidden()
        assert ui_settings.value("ingest/summary_visible",type=bool) is True
        assert page.gallery_columns()<full_columns
        assert page.gallery._columns==page.gallery_columns()
        assert card_ids=={path:id(card) for path,card in page.cards.items()}
        assert page.selected=={paths[1]}
    finally:
        page.close(); app.processEvents()


def test_ingest_populated_summary_fits_minimum_wide_pane(
    behavior_page,tmp_path,monkeypatch,
):
    from PySide6.QtCore import QSettings
    import qt_app.ingest_page as ingest_module

    app,_automation,state=behavior_page
    incoming=tmp_path/"incoming"; incoming.mkdir()
    state.settings.ingest_directory=str(incoming)
    monkeypatch.setattr(
        ingest_module.IngestPage,"_start_conflict_preparation",lambda self:None,
    )
    ui_settings=QSettings(str(tmp_path/"ingest-wide-ui.ini"),QSettings.IniFormat)
    ui_settings.setValue("ingest/summary_visible",True)
    page=ingest_module.IngestPage(
        state,defer_expensive_initialization=True,ui_settings=ui_settings,
    )
    page.resize(1400,720); page.width=lambda:1400
    selected=incoming/"ingest_missing.png"; _synthetic_image(selected)
    page.images=[selected]
    page.current_path=selected
    page._sync_empty_inventory_presentation()
    page.image_name.setText(page.current_path.name)
    page.recommendation.setText(
        "Review missing Image Knowledge before choosing the next action."
    )
    page.readiness_details.setText(
        "The image has source evidence and still needs a confirmed Description."
    )
    page.sdxl_summary.setText(
        "solo  •  outdoors  •  detailed background  •  looking at viewer"
    )
    page.plain_summary.setText(
        "A detailed synthetic Description remains available at the narrow pane width."
    )
    page.source_summary.setText(
        "Image Knowledge record, TXT sidecar, and embedded Metadata inspected."
    )
    page.show(); page.update_responsive_layout(); app.processEvents()
    page.splitter.setSizes((1040,360)); app.processEvents()
    try:
        assert not page.review_panel.isHidden()
        assert page.review_scroll.viewport().width()>=360
        assert page.review_scroll.horizontalScrollBar().maximum()==0
        assert page.review_scroll.widget().width()<=page.review_scroll.viewport().width()
        assert page.image_name.width()<=page.review_scroll.widget().width()
        assert page.inspect_tabs.width()<=page.review_scroll.widget().width()
        assert page.image_name.text()=="ingest_missing.png"
        assert page.plain_summary.text().endswith("narrow pane width.")
        assert page.plain_summary.hasHeightForWidth()
        assert page.plain_summary.sizePolicy().hasHeightForWidth()
        assert page.plain_summary.heightForWidth(240)>(
            page.plain_summary.fontMetrics().height()
        )
        assert page.plain_summary.height()>=(
            page.plain_summary.heightForWidth(page.plain_summary.width())
        )

        pane_width=page.review_panel.width()
        page.current_path=Path("second.png")
        page.image_name.setText(page.current_path.name)
        page.update_responsive_layout(); app.processEvents()
        assert page.current_path==Path("second.png")
        assert page.review_panel.width()==pane_width

        page.toggle_summary(); app.processEvents()
        assert page.review_panel.isHidden()
        assert ui_settings.value("ingest/summary_visible",type=bool) is False
        page.toggle_summary(); app.processEvents()
        page.splitter.setSizes((1040,360)); app.processEvents()
        assert not page.review_panel.isHidden()
        assert ui_settings.value("ingest/summary_visible",type=bool) is True
        assert page.review_scroll.horizontalScrollBar().maximum()==0
    finally:
        page.close(); app.processEvents()


def test_onboarding_sync_preserves_staged_automation_controls(behavior_page):
    app,page,state=behavior_page
    page.behavior_general_threshold.setValue(.55)
    page.library_check_subfolders.setChecked(False)
    page.evidence_intake_auto.setChecked(False)
    app.processEvents()
    assert page.save_behavior.isEnabled()
    assert page.save_library_check_policy.isEnabled()
    assert page.save_evidence_intake.isEnabled()

    state.settings.wd_general_threshold=.45
    state.settings.include_subfolders=True
    page.sync_reusable_settings(); app.processEvents()

    assert page.behavior_general_threshold.value()==pytest.approx(.55)
    assert not page.library_check_subfolders.isChecked()
    assert not page.evidence_intake_auto.isChecked()
    assert page.save_behavior.isEnabled()
    assert page.save_library_check_policy.isEnabled()
    assert page.save_evidence_intake.isEnabled()
    assert "staged" in page.behavior_status.text().casefold()
    assert "staged" in page.library_check_status.text().casefold()
    assert "staged" in page.evidence_intake_status.text().casefold()


def test_onboarding_sync_refreshes_clean_automation_controls(behavior_page):
    app,page,state=behavior_page
    state.settings.wd_general_threshold=.45
    state.settings.include_subfolders=False
    state.settings.auto_import_source_evidence=False

    page.sync_reusable_settings(); app.processEvents()

    assert page.behavior_general_threshold.value()==pytest.approx(.45)
    assert not page.library_check_subfolders.isChecked()
    assert not page.evidence_intake_auto.isChecked()
    assert not page.save_behavior.isEnabled()
    assert not page.save_library_check_policy.isEnabled()
    assert not page.save_evidence_intake.isEnabled()


@pytest.mark.parametrize("size",[(1600,900),(1100,650)])
def test_policy_save_actions_stay_outside_scrolling_editors(behavior_page,size):
    from PySide6.QtCore import QPoint,QRect
    app,page,state=behavior_page
    page.tabs.setCurrentWidget(page.fact_expansion_tab)
    page.resize(*size)
    for section,tabs,save in (
        ("ai",page.behavior_detail_tabs,page.save_behavior),
        ("organization",page.organization_detail_tabs,page.save_organization_policy),
    ):
        page.policy_sections.setCurrentIndex(page.policy_section_indexes[section])
        for index in range(tabs.count()):
            tabs.setCurrentIndex(index); app.processEvents()
            scroll=tabs.currentWidget()
            assert not scroll.isAncestorOf(save)
            for end in (0,scroll.verticalScrollBar().maximum()):
                scroll.verticalScrollBar().setValue(end); app.processEvents()
                assert save.isVisible()
                assert page.rect().contains(QRect(save.mapTo(page,QPoint()),save.size()))
                assert scroll.horizontalScrollBar().maximum()==0,(section,index,scroll.size(),scroll.widget().minimumSizeHint())
    state.settings.save.assert_not_called()


def test_prepare_fingerprint_default_is_staged_and_failure_keeps_choice(behavior_page):
    app,page,state=behavior_page
    assert page.behavior_prepare_fingerprints.isChecked()
    page.behavior_prepare_fingerprints.setChecked(False)
    page.behavior_detail_tabs.setCurrentIndex(0)
    page.open_function("automation.organization")
    page.open_function("automation.behavior.ai")
    assert not page.behavior_prepare_fingerprints.isChecked()
    assert state.settings.ingest_create_duplicate_fingerprints is True
    assert page.save_behavior.isEnabled()
    state.settings.save.side_effect=OSError("test save failure")
    with patch("qt_app.automation_page.QMessageBox.warning"):
        assert not page._save_behavior_settings()
    assert state.settings.ingest_create_duplicate_fingerprints is True
    assert not page.behavior_prepare_fingerprints.isChecked()
    state.settings.save.side_effect=None
    assert page._save_behavior_settings()
    assert state.settings.ingest_create_duplicate_fingerprints is False
    page._refresh_behavior_settings()
    assert not page.behavior_prepare_fingerprints.isChecked()
    state.begin_long_operation.assert_not_called()


def test_behavior_presets_preserve_explicit_fingerprint_default():
    policy=AutomationBehaviorPolicy(ingest_create_duplicate_fingerprints=False,prepare_read_external_evidence=False)
    for preset in ("review","analyze","maximum"):
        staged=policy.workflow_preset(preset,tag_ready=True,description_ready=True,enabled_tag_models=2)
        assert not staged.ingest_create_duplicate_fingerprints
        assert not staged.prepare_read_external_evidence


def test_prepare_reuse_default_reaches_shared_dialog(behavior_page):
    from qt_app.preparation_controls import PreparationControls
    app,page,state=behavior_page
    page.behavior_prepare_reuse_value.setValue(3)
    page.behavior_prepare_reuse_unit.setCurrentIndex(page.behavior_prepare_reuse_unit.findData("months"))
    assert state.settings.prepare_ai_skip_unit=="days"
    assert page._save_behavior_settings()
    controls=PreparationControls(state.settings)
    try:
        assert controls.options().skip_ai_unit=="months"
        assert controls.options().maximum_ai_age_seconds==90*86400
    finally:
        controls.close()


def test_prepare_evidence_default_has_separate_trigger_and_verified_save(behavior_page):
    from qt_app.preparation_controls import PreparationControls
    app,page,state=behavior_page
    state.settings.auto_import_source_evidence=True
    page.open_function("automation.prepare")
    page.behavior_prepare_read_external.setChecked(False)
    assert state.settings.prepare_read_external_evidence is True
    assert state.settings.auto_import_source_evidence is True
    assert page.save_behavior.isEnabled()
    state.settings.save.side_effect=OSError("test write failure")
    with patch("qt_app.automation_page.QMessageBox.warning"):
        assert not page._save_behavior_settings()
    assert state.settings.prepare_read_external_evidence is True
    assert not page.behavior_prepare_read_external.isChecked()
    state.settings.save.side_effect=None
    assert page._save_behavior_settings()
    assert state.settings.prepare_read_external_evidence is False
    assert state.settings.auto_import_source_evidence is True
    controls=PreparationControls(state.settings,inline_options=False)
    assert not controls.read_external.isChecked()
    controls.deleteLater()
    state.begin_long_operation.assert_not_called()


def test_exact_settings_search_keeps_policy_drafts_and_never_starts_jobs(behavior_page):
    app,page,state=behavior_page
    page.behavior_prepare_votes.setValue(4)
    page.show(); app.processEvents()
    nav=page.settings_navigation
    nav.search.setText("Reuse matching AI results amount")
    app.processEvents()
    assert nav.section_list.count()==1
    nav.section_list.setCurrentRow(0); app.processEvents()
    assert nav.current_section=="prepare"
    assert page.behavior_prepare_reuse_value.hasFocus()
    assert page.behavior_prepare_votes.value()==4
    state.settings.save.assert_not_called()
    state.begin_long_operation.assert_not_called()
    for function_id,section,control in (
        ("automation.after_checks","after_checks",page.behavior_auto_wd),
        ("automation.tag_thresholds","thresholds",page.behavior_general_threshold),
        ("automation.library_checks.scope","libraries",page.library_check_subfolders),
        ("automation.description_ignores","ai",page.description_exclusions_button),
        ("automation.prepare.fingerprints","prepare",page.behavior_prepare_fingerprints),
    ):
        assert page.open_function(function_id)
        app.processEvents()
        assert nav.current_section==section
        assert control.isVisible() and control.hasFocus()
        assert page.behavior_prepare_votes.value()==4
    state.settings.save.assert_not_called()


def test_knowledge_pack_handoff_selects_shared_tools_without_starting_import(behavior_page):
    app,page,state=behavior_page
    with patch("qt_app.knowledge_pack_actions.import_pack") as imported:
        assert page.open_function("knowledge_packs")
        app.processEvents()
        assert page.import_knowledge_pack_button.isVisible()
        imported.assert_not_called()
        page.import_knowledge_pack_button.click()
        imported.assert_called_once_with(page)
    state.settings.save.assert_not_called()
