from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from core import (
    AppSettings,CandidateOverride,ExportProfileStore,ImageRecord,
    LibraryImageIdentity,TagDatabase,TrainingCandidateSelectionService,
    TrainingGoal,TrainingPermissionDisposition,TrainingPlanDraftError,TrainingPlanDraftStore,
)
from core.export_profile import export_profile_by_id


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_concept_handoff_freezes_members_instead_of_current_dataset_selection(monkeypatch,tmp_path):
    _app(monkeypatch)
    from qt_app.dataset_page import DatasetPage
    from qt_app import dataset_page as module
    from core.concept_groups import group_fingerprint
    from PySide6.QtWidgets import QDialog
    from core.federated_dataset import LibraryImageIdentity
    concept={"id":"concept."+"a"*32,"name":"Mira","description":"Character study",
             "members":[{"library_id":"library-1","relative_path":"saved.png","image_sha256":"b"*64}]}
    goal=object(); profile=object(); configuration=object()
    view=SimpleNamespace(goal_text=Mock(),goal_kind=Mock(),exec=lambda:QDialog.Accepted,
        training_goal=lambda:goal,selected_profile=lambda:profile,selected_configuration=lambda:configuration)
    factory=Mock(return_value=view); monkeypatch.setattr(module,"TrainingCandidateGoalDialog",factory)
    dataset=SimpleNamespace(path_for_identity=lambda identity:tmp_path/identity.relative_path)
    fake=SimpleNamespace(_training_candidate_task=None,dataset=dataset,_dataset_scope_generation=2,
        export_profiles=object(),settings=SimpleNamespace(export_content_level="explicit"),
        _training_export_profile_id="profile",state=SimpleNamespace(jobs=object()),
        selected_paths=Mock(return_value=[tmp_path/"unrelated.png"]),_start_training_candidate_plan=Mock())
    assert DatasetPage.plan_concept_training(fake,concept)
    args,kwargs=fake._start_training_candidate_plan.call_args
    assert args==((tmp_path/"saved.png",),goal,profile)
    assert kwargs["guard_selection"] is False
    assert kwargs["identities"]=={tmp_path/"saved.png":LibraryImageIdentity("library-1","saved.png")}
    assert group_fingerprint(concept) in kwargs["source_label"]
    concept["members"].clear()
    assert len(kwargs["concept_group"]["members"])==1
    fake.selected_paths.assert_not_called()


def test_concept_handoff_cancel_keeps_collection_open_without_starting_a_plan(
    monkeypatch, tmp_path,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage
    from qt_app import dataset_page as module

    concept={"id":"concept."+"a"*32,"name":"Mira","description":"Character study",
             "members":[{"library_id":"library-1","relative_path":"saved.png","image_sha256":"b"*64}]}
    view=SimpleNamespace(goal_text=Mock(),goal_kind=Mock(),exec=lambda:QDialog.Rejected)
    monkeypatch.setattr(module,"TrainingCandidateGoalDialog",Mock(return_value=view))
    dataset=SimpleNamespace(path_for_identity=lambda identity:tmp_path/identity.relative_path)
    fake=SimpleNamespace(_training_candidate_task=None,dataset=dataset,_dataset_scope_generation=2,
        export_profiles=object(),settings=SimpleNamespace(export_content_level="explicit"),
        _training_export_profile_id="profile",state=SimpleNamespace(jobs=object()),
        _start_training_candidate_plan=Mock())

    assert not DatasetPage.plan_concept_training(fake,concept)
    fake._start_training_candidate_plan.assert_not_called()


@pytest.mark.parametrize("changed", ("shutdown", "scope"))
def test_concept_handoff_does_not_start_after_nested_goal_changes_context(
    monkeypatch, tmp_path, changed,
):
    _app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    from qt_app.dataset_page import DatasetPage
    from qt_app import dataset_page as module

    concept={"id":"concept."+"a"*32,"name":"Mira","description":"Character study",
             "members":[{"library_id":"library-1","relative_path":"saved.png","image_sha256":"b"*64}]}
    dataset=SimpleNamespace(path_for_identity=lambda identity:tmp_path/identity.relative_path)
    fake=SimpleNamespace(_training_candidate_task=None,dataset=dataset,_dataset_scope_generation=2,
        _shutdown_requested=False,export_profiles=object(),
        settings=SimpleNamespace(export_content_level="explicit"),
        _training_export_profile_id="profile",state=SimpleNamespace(jobs=object()),
        _start_training_candidate_plan=Mock())

    def accept_after_change():
        if changed == "shutdown":
            fake._shutdown_requested = True
        else:
            fake._dataset_scope_generation += 1
        return QDialog.Accepted

    view=SimpleNamespace(goal_text=Mock(),goal_kind=Mock(),exec=accept_after_change)
    monkeypatch.setattr(module,"TrainingCandidateGoalDialog",Mock(return_value=view))
    monkeypatch.setattr(module.QMessageBox,"information",Mock())

    assert not DatasetPage.plan_concept_training(fake,concept)
    fake._start_training_candidate_plan.assert_not_called()


def _image(path: Path,tag="solo") -> Path:
    path.parent.mkdir(parents=True,exist_ok=True)
    Image.new("RGB",(1024,1024),"black").save(path)
    record=ImageRecord(path)
    record.annotation.sdxl_tags=[tag]
    record.modified=True
    record.save_sidecar(force=True)
    return path


def test_goal_dialog_requires_plain_language_goal_and_exposes_profile_contract(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateGoalDialog,TrainingScopeChoice,TrainingScopeKind,
    )

    store=ExportProfileStore(tmp_path/"profiles.json")
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    dialog=TrainingCandidateGoalDialog(
        3,store,"explicit",current_profile_id=profile.profile_id,
        scope_choices=(
            TrainingScopeChoice(TrainingScopeKind.SELECTED,0,"No rows selected."),
            TrainingScopeChoice(TrainingScopeKind.MATCHING,3,"Current matching rows."),
        ),
    )
    try:
        dialog.show(); app.processEvents()
        assert not dialog.customize_panel.isVisible()
        assert dialog.customize_button.isVisible()
        dialog.customize_button.click(); app.processEvents()
        assert dialog.customize_panel.isVisible()
        assert not dialog.continue_button.isEnabled()
        labels="\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert dialog.scope_choice.currentData()==TrainingScopeKind.MATCHING
        assert dialog.scope_choice.itemText(0)=="Selected Images (0)"
        assert dialog.scope_choice.itemText(1)=="Matching Results (3)"
        assert not dialog.scope_choice.model().item(0).isEnabled()
        assert dialog.workflow_context.labels["using"].text()==(
            "Matching results: 3 across all result pages"
        )
        assert "Training Drafts" in dialog.workflow_context.labels["result"].text()
        assert "plain-language training goal" in (
            dialog.workflow_context.labels["readiness"].text()
        )
        dialog.goal_text.setText("Teach this character across varied settings")
        dialog.goal_kind.setCurrentIndex(
            dialog.goal_kind.findData("character")
        )
        dialog.target_version.setText("1.0")
        dialog.base_model_id.setText("model-registry:sdxl-base")
        app.processEvents()
        assert dialog.continue_button.isEnabled()
        assert dialog.selected_profile().profile_id==profile.profile_id
        goal=dialog.training_goal()
        assert goal.kind=="character"
        assert goal.text=="Teach this character across varied settings"
        assert goal.target_model_family=="SDXL"
        assert goal.target_model_version=="1.0"
        assert goal.base_model_id=="model-registry:sdxl-base"
        assert "SDXL tags only" in dialog.workflow_context.labels["model"].text()
        assert "model-registry:sdxl-base" in (
            dialog.workflow_context.labels["model"].text()
        )
        assert "Ready to build" in dialog.workflow_context.labels["readiness"].text()
        assert "Build the plan" in dialog.workflow_context.labels["next_step"].text()
        labels="\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert "does not write captions" in labels
    finally:
        dialog.close(); app.processEvents()


def test_collection_goal_dialog_names_full_membership_and_preserves_output_intent(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateGoalDialog,TrainingScopeChoice,TrainingScopeKind,
    )

    store=ExportProfileStore(tmp_path/"profiles.json")
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    dialog=TrainingCandidateGoalDialog(
        2,store,"explicit",current_profile_id=profile.profile_id,
        collection_name="Mira studies",
        scope_choices=(
            TrainingScopeChoice(
                TrainingScopeKind.SELECTED,2,"Frozen named Collection membership."
            ),
        ),
    )
    try:
        dialog.show(); app.processEvents()
        assert dialog.windowTitle()=="Build Training Data"
        assert dialog.continue_button.text()=="Review Training Data"
        assert dialog.scope_choice.itemText(0)=="Full Collection Membership (2)"
        assert dialog.workflow_context.labels["using"].text()==(
            "Collection “Mira studies”: 2 full member(s)"
        )
        assert "full Collection membership" in dialog.scope_detail.text()
        assert "Selected Images" not in dialog.scope_choice.itemText(0)
        dialog.goal_text.setText("Teach Mira's character identity")
        dialog.target_version.setText("1.0")
        dialog.base_model_id.setText("model-registry:sdxl-base")
        dialog.output_kind.setCurrentIndex(dialog.output_kind.findData("full_fine_tune"))
        app.processEvents()
        configuration=dialog.selected_configuration()
        assert configuration.output_kind=="full_fine_tune"
        assert configuration.base_model_id=="model-registry:sdxl-base"
        assert configuration.target_model_version=="1.0"
        assert "output_kind" in configuration.overridden_fields
        assert "User selected Full fine-tune" in configuration.override_reason
        assert "Intended output: Full fine-tune" in (
            dialog.workflow_context.labels["model"].text()
        )
        labels="\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert "compatible trainer must validate it later" in labels
        assert "does not write captions" in labels
    finally:
        dialog.close(); app.processEvents()


def test_goal_dialog_keeps_profile_specific_recommendations_when_output_changes(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateGoalDialog,TrainingScopeChoice,TrainingScopeKind,
    )

    profile=replace(
        export_profile_by_id("collectigen.sdxl.tags-only"),
        target_model_family="Flux",target_model_version="1.0",token_budget=77,
    )
    store=SimpleNamespace(
        all_profiles=lambda:(profile,),resolve=lambda _profile_id:profile,
    )
    dialog=TrainingCandidateGoalDialog(
        3,store,"explicit",current_profile_id=profile.profile_id,
        scope_choices=(TrainingScopeChoice(TrainingScopeKind.SELECTED,3),),
    )
    try:
        dialog.goal_text.setText("Teach a product concept")
        dialog.goal_kind.setCurrentIndex(dialog.goal_kind.findData("product"))
        dialog.output_kind.setCurrentIndex(dialog.output_kind.findData("embedding"))
        configuration=dialog.selected_configuration()
        assert configuration.target_resolution==768
        assert configuration.max_caption_tokens==77
        assert configuration.recommendation_scope.startswith(
            "collectigen.training-baseline-v1; Flux target; product goal; 3"
        )
        assert configuration.output_kind=="embedding"
        assert "output_kind" in configuration.overridden_fields
        assert "Embedding" in configuration.override_reason
    finally:
        dialog.close(); app.processEvents()


def test_goal_dialog_refuses_guidance_that_rewrites_selected_output(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QDialog
    import core.model_resource_registry as registry_module
    import qt_app.model_workspace_dialog as guidance_module
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateGoalDialog,TrainingScopeChoice,TrainingScopeKind,
    )

    class GuidanceDialog:
        def __init__(self,*_args,current_configuration,**_kwargs):
            assert current_configuration.output_kind=="full_fine_tune"
            self.selected_guidance=object()
            self.selected_guidance_configuration=replace(
                current_configuration,output_kind="lora",
            )

        def exec(self): return QDialog.Accepted

    monkeypatch.setattr(registry_module,"ModelResourceRegistry",lambda _path:object())
    monkeypatch.setattr(guidance_module,"ModelWorkspaceDialog",GuidanceDialog)
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    dialog=TrainingCandidateGoalDialog(
        2,ExportProfileStore(tmp_path/"profiles.json"),"explicit",
        current_profile_id=profile.profile_id,
        scope_choices=(TrainingScopeChoice(TrainingScopeKind.SELECTED,2),),
    )
    try:
        dialog.goal_text.setText("Teach an exact character")
        dialog.output_kind.setCurrentIndex(dialog.output_kind.findData("full_fine_tune"))
        dialog._model_guidance()
        assert dialog.output_kind.currentData()=="full_fine_tune"
        assert dialog._guided_configuration is None
        assert not dialog.continue_button.isEnabled()
        assert "did not confirm" in dialog.workflow_context.labels["readiness"].text()
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_separates_evidence_and_shows_exact_manifest(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLabel,QTextEdit
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    image=_image(tmp_path/"library"/"sample.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach solo"),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
        source_label="Explicit Dataset selection",
    )
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        labels="\n".join(label.text() for label in dialog.findChildren(QLabel))
        assert "No combined quality or confidence score" in labels
        assert "Current limits:" in labels
        assert dialog.tree.topLevelItemCount()==1
        row=dialog.tree.topLevelItem(0)
        assert row.text(0)=="sample.png"
        assert row.text(1)=="Include"
        assert row.text(2)=="Training (Recommended)"
        assert "Included because" in row.text(3)
        assert {
            row.child(index).text(0) for index in range(row.childCount())
        }=={
            "Image Knowledge completeness","Selected-profile readiness",
            "Source-file preflight","Source & permission evidence",
            "Training goal/dataset observations",
        }
        manifest=next(
            editor for editor in dialog.findChildren(QTextEdit)
            if editor.accessibleName()=="Source-neutral training plan manifest preview"
        )
        assert '"kind": "collectigen_training_candidate_plan"' in manifest.toPlainText()
        assert '"library_id": "personal"' in manifest.toPlainText()
        assert '"legal_permission_adjudicated": false' in manifest.toPlainText()
        assert str(tmp_path) not in manifest.toPlainText()
        assert dialog.permission_evidence.topLevelItemCount()==5
        assert "5 unknown evidence fields" in dialog.permission_summary.text()
        assert dialog.permission_evidence.accessibleName()==(
            "Training source and permission evidence"
        )
        assert dialog.training_setup.accessibleName()==(
            "Training handoff settings and evidence"
        )
        assert "package gate" in dialog.training_setup_summary.text().casefold()
        assert "manual package adapter" in dialog.training_setup_context.text().casefold()
        assert "caution" in dialog.training_setup_counts.text().casefold()
        assert "tokenizer unavailable" in dialog.training_setup.topLevelItem(2).text(2).casefold()
        assert dialog.training_setup.columnCount()==3
        dialog.training_setup.setCurrentItem(dialog.training_setup.topLevelItem(2))
        app.processEvents()
        assert "Canonical captions are preserved" in dialog.training_setup_why.text()
        assert "Review exact package captions" in dialog.training_setup_fix.text()
        dialog._refresh_training_setup()
        assert dialog.training_setup.currentItem().text(0)=="Captions / trigger / class"
        assert "Canonical captions are preserved" in dialog.training_setup_why.text()
        dialog.tabs.setCurrentIndex(3)
        dialog.training_setup.setFocus()
        QTest.keyClick(dialog.training_setup,Qt.Key_Down)
        assert dialog.training_setup.currentItem().text(0)=="Repeats / weighting"
        assert "Every training image" in dialog.training_setup_why.text()
        assert "effective image exposures" in dialog.resource_workload.text()
        assert "Package lower bound" in dialog.resource_storage.text()
        assert "Time:" in dialog.resource_limits.text()
        assert "GPU memory:" in dialog.resource_limits.text()
        assert "collectigen.training-resource-scope-v2" in dialog.resource_estimate.text()
        assert "\n• " in dialog.resource_estimate.text()
        assert dialog.workflow_context.labels["using"].text().startswith(
            "Source: Explicit Dataset selection • 1 frozen"
        )
        assert "SDXL tags only" in dialog.workflow_context.labels["model"].text()
        assert "Training Drafts" in dialog.workflow_context.labels["result"].text()
        assert "permission review remains" in (
            dialog.workflow_context.labels["readiness"].text()
        )
        assert dialog.workflow_context.labels["next_step"].text()==dialog.next_step.text()
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_exposes_split_rule_and_named_dataset_evidence(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    images=[]; identities={}
    for index,color in enumerate(("red","green","blue","yellow","purple")):
        path=tmp_path/"library"/f"sample-{index}.png"
        path.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(720+index,896),color).save(path)
        record=ImageRecord(path)
        record.annotation.sdxl_tags=["hero","same_background"]
        record.modified=True; record.save_sidecar(force=True)
        images.append(path)
        identities[path]=LibraryImageIdentity("personal",path.name)
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(images,TrainingGoal("Teach hero"),identities=identities)
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert [dialog.tabs.isTabVisible(index) for index in range(7)]==[
            True,False,True,True,False,False,True,
        ]
        dialog.details_button.click(); app.processEvents()
        assert all(dialog.tabs.isTabVisible(index) for index in range(7))
        dialog.details_button.click(); app.processEvents()
        assert not dialog.tabs.isTabVisible(4)
        tabs=[dialog.tabs.tabText(index) for index in range(dialog.tabs.count())]
        assert tabs==[
            "Candidates","Dataset Evidence","Source && Permission",
            "Training Setup","Manifest Preview","Similar Images","Caption Review",
        ]
        assert "collectigen.grouped-hash" in dialog.split_rule_detail.text()
        assert "seed" in dialog.split_rule_detail.text()
        assert dialog.dataset_evidence_summary.text().startswith(
            "Current plan roles"
        )
        rows=[
            dialog.dataset_evidence.topLevelItem(index)
            for index in range(dialog.dataset_evidence.topLevelItemCount())
        ]
        labels="\n".join(item.text(0) for item in rows)
        reasons="\n".join(item.text(3) for item in rows)
        assert "Split integrity" in labels
        assert "Balance" in labels
        assert "Diversity" in labels
        assert "Correlation" in labels
        assert "Perceptual similarity was not run" in reasons
        assert '"score":' not in dialog.manifest_preview.toPlainText().casefold()
        assert any("Validation (Recommended)"==(
            dialog.tree.topLevelItem(index).text(2)
        ) for index in range(dialog.tree.topLevelItemCount()))
        removed=identities[images[-1]].key
        dialog._overrides[removed]=CandidateOverride(
            "exclude","Remove this image from the current plan.","training",
        )
        dialog._apply_overrides(removed); app.processEvents()
        assert "4 active split group(s)" in dialog.dataset_evidence_summary.text()
        distribution=dialog.dataset_evidence.topLevelItem(0)
        assert distribution.text(2)=="4/4"
    finally:
        dialog.close(); app.processEvents()


def test_candidate_override_dialog_requires_reason(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import (
        TrainingCandidateOverrideDialog,
    )

    image=_image(tmp_path/"candidate.png")
    candidate=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan((image,),TrainingGoal("Teach solo")).candidates[0]
    dialog=TrainingCandidateOverrideDialog(candidate)
    try:
        dialog.show(); app.processEvents()
        assert not dialog.save_button.isEnabled()
        dialog.decision.setCurrentIndex(dialog.decision.findData("exclude"))
        dialog.role.setCurrentIndex(dialog.role.findData("holdout"))
        dialog.reason.setText("Keep this pose outside the training split.")
        app.processEvents()
        assert dialog.save_button.isEnabled()
        assert dialog.override()==CandidateOverride(
            "exclude","Keep this pose outside the training split.","holdout",
        )
    finally:
        dialog.close(); app.processEvents()


def test_training_configuration_dialog_exposes_safe_ranges_and_requires_override_reason(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog

    image=_image(tmp_path/"candidate.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan((image,),TrainingGoal("Teach solo"))
    dialog=TrainingConfigurationDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert dialog.save_button.isEnabled()
        assert (dialog.target_resolution.minimum(),dialog.target_resolution.maximum())==(
            256,2048,
        )
        assert (dialog.repeats.minimum(),dialog.repeats.maximum())==(1,100)
        dialog.repeats.setValue(3); app.processEvents()
        assert not dialog.save_button.isEnabled()
        assert "Record why" in dialog.issue.text()
        dialog.override_reason.setPlainText(
            "Increase exposure for this reviewed small selection."
        ); app.processEvents()
        assert dialog.save_button.isEnabled()
        dialog.base_model_id.setText("sha256:"+"a"*64)
        dialog.caption_policy.setCurrentIndex(
            dialog.caption_policy.findData("trigger_and_class")
        )
        dialog.trigger_term.setText("zxsolo")
        dialog.class_term.setText("person")
        app.processEvents()
        configuration=dialog.configuration()
        assert configuration.base_model_id.startswith("sha256:")
        assert configuration.caption_prefix_policy=="trigger_and_class"
        assert configuration.override_reason.startswith("Increase exposure")
    finally:
        dialog.close(); app.processEvents()


def test_training_preset_review_cancel_apply_and_outer_cancel(monkeypatch,tmp_path,qt_test_scope):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog,TrainingPresetPreviewDialog
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"))
    baseline=replace(plan.configuration,target_model_family="Anima",target_model_version="Base-v1.0",
        target_resolution=1024,batch_size=4,seed=123,output_name="keep-output",
        override_reason="External trainer settings.")
    plan=replace(plan,configuration=baseline,
        profile=replace(plan.profile,target_model_family="Anima",target_model_version="Base-v1.0"))
    dialog=TrainingConfigurationDialog(plan); qt_test_scope.show(dialog)
    assert dialog.save_button.text()=="Use for External Training"
    seen=[]
    def review(apply):
        modal=QApplication.activeModalWidget()
        assert isinstance(modal,TrainingPresetPreviewDialog)
        seen.append(modal.details.toPlainText())
        assert modal.changes.topLevelItemCount()>0
        modal.apply_button.click() if apply else modal.reject()
    QTimer.singleShot(0,lambda:review(False)); dialog.preview_preset_button.click()
    assert dialog.configuration()==baseline
    QTimer.singleShot(0,lambda:review(True)); dialog.preview_preset_button.click()
    result=dialog.configuration()
    assert result.target_resolution in {256,384,512} and result.batch_size==1
    assert result.seed==123 and result.output_name=="keep-output"
    assert result.base_model_id==baseline.base_model_id
    assert dialog.tabs.currentWidget() is dialog.workload_text
    assert "memory" in seen[-1].lower()
    assert dialog.save_button.isEnabled()
    dialog.reject()
    assert dialog.result()==QDialog.Rejected and plan.configuration==baseline


def test_training_preset_stale_review_does_not_overwrite_new_edit(monkeypatch,tmp_path,qt_test_scope):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"))
    dialog=TrainingConfigurationDialog(plan); qt_test_scope.show(dialog)
    def edit_during_review():
        dialog.output_name.setText("changed-after-preview")
        QApplication.activeModalWidget().accept()
    QTimer.singleShot(0,edit_during_review); dialog.preview_preset_button.click()
    assert dialog.configuration().output_name=="changed-after-preview"
    assert "changed during review" in dialog.issue.text()


def test_training_workload_excludes_heldout_images(monkeypatch,tmp_path,qt_test_scope):
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"a.png"),_image(tmp_path/"b.png")),TrainingGoal("Teach solo"))
    plan=replace(plan,candidates=tuple(replace(item,decision="include",role="training" if i==0 else "holdout")
        for i,item in enumerate(plan.candidates)))
    dialog=TrainingConfigurationDialog(plan); qt_test_scope.show(dialog)
    assert dialog._preset_preview("current").workload.training_images==1


def test_handoff_restore_preview_cancel_apply_and_outer_cancel(monkeypatch,tmp_path,qt_test_scope):
    from PySide6.QtCore import QTimer,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialog
    from qt_app.training_candidate_plan_dialog import (
        TrainingConfigurationDialog,TrainingRecommendationRestoreDialog,
    )
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"),
    )
    before=plan.to_manifest_dict()
    dialog=TrainingConfigurationDialog(plan)
    qt_test_scope.show(dialog)
    assert not dialog.restore_recommendation_button.isEnabled()
    dialog.repeats.setValue(3)
    dialog.batch_size.setValue(2)
    dialog.base_model_id.setText("sha256:"+"b"*64)
    dialog.output_name.setText("my-output")
    dialog.seed.setValue(4_294_967_295)
    dialog.trigger_term.setText("my-trigger")
    dialog.override_reason.setPlainText("A deliberate experiment.")
    edited=dialog.configuration()
    assert edited.seed==4_294_967_295
    assert dialog.restore_recommendation_button.isEnabled()
    observed=[]

    def preview(accept):
        modal=QApplication.activeModalWidget()
        if not isinstance(modal,TrainingRecommendationRestoreDialog):
            observed.append(None)
            if modal is not None: modal.reject()
            return
        rows=[tuple(modal.changes.topLevelItem(i).text(c) for c in range(4))
              for i in range(modal.changes.topLevelItemCount())]
        modal.changes.setFocus()
        QTest.keyClick(modal.changes,Qt.Key_End)
        observed.append((rows,modal.provenance.toPlainText(),modal.change_detail.toPlainText()))
        if accept: modal.restore_button.click()
        else: modal.reject()

    QTimer.singleShot(0,lambda:preview(False))
    dialog.restore_recommendation_button.click()
    assert dialog.configuration()==edited
    QApplication.processEvents()
    assert dialog.restore_recommendation_button.hasFocus()
    assert observed[0] is not None
    assert [row[0] for row in observed[0][0]]==["Repeats","Batch Size","Override Reason"]
    assert observed[0][0][0][1:3]==("3","1")
    assert edited.recommendation_scope in observed[0][1]
    assert "A deliberate experiment." in observed[0][2]
    QTimer.singleShot(0,lambda:preview(True))
    dialog.restore_recommendation_button.click()
    restored=dialog.configuration()
    assert restored.repeats==1 and restored.batch_size==1
    assert restored.seed==edited.seed and restored.base_model_id==edited.base_model_id
    assert restored.output_name==edited.output_name and restored.trigger_term==edited.trigger_term
    assert restored.recommendations==edited.recommendations
    assert not restored.override_reason
    assert dialog.save_button.isEnabled()
    assert not dialog.restore_recommendation_button.isEnabled()
    QApplication.processEvents()
    assert dialog.save_button.hasFocus()
    dialog.reject()
    assert dialog.result()==QDialog.Rejected
    assert plan.to_manifest_dict()==before


def test_handoff_restore_uses_saved_values_after_reload_and_preserves_precision(
    monkeypatch,tmp_path,qt_test_scope,
):
    from PySide6.QtWidgets import QDialog
    from core import TrainingConfiguration
    from qt_app import training_candidate_plan_dialog as ui
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"),
    )
    saved=replace(plan.configuration,recommendations=tuple(
        replace(item,value=0.000000001) if item.field=="learning_rate" else
        replace(item,value=7) if item.field=="epochs" else item
        for item in plan.configuration.recommendations
    ),epochs=18,learning_rate=0.0002,override_reason="Edited after advice.")
    loaded=TrainingConfiguration.from_dict(saved.to_dict())
    dialog=ui.TrainingConfigurationDialog(replace(plan,configuration=loaded))
    qt_test_scope.show(dialog)
    monkeypatch.setattr(ui.TrainingRecommendationRestoreDialog,"exec",lambda self:QDialog.Accepted)
    dialog.restore_recommendation_button.click()
    assert dialog.configuration().epochs==7
    assert dialog.configuration().learning_rate==0.000000001
    assert "display precision" in dialog.recommendation_status.text()
    assert "1e-09" in dialog.recommendation_status.text()
    dialog.output_name.setText("another-name")
    dialog.tabs.setCurrentIndex(1)
    assert dialog.configuration().learning_rate==0.000000001
    assert dialog.configuration().recommendations==saved.recommendations
    assert dialog.save_button.isEnabled()


def test_handoff_restore_unavailable_snapshot_and_stale_preview(monkeypatch,tmp_path,qt_test_scope):
    from PySide6.QtWidgets import QDialog
    from qt_app import training_candidate_plan_dialog as ui
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"),
    )
    unavailable=ui.TrainingConfigurationDialog(replace(plan,configuration=replace(
        plan.configuration,recommendations=(),
    )))
    qt_test_scope.show(unavailable)
    assert not unavailable.restore_recommendation_button.isEnabled()
    assert "unavailable" in unavailable.recommendation_status.text()
    assert not unavailable.save_button.isEnabled()
    dialog=ui.TrainingConfigurationDialog(plan)
    qt_test_scope.show(dialog)
    dialog.repeats.setValue(3)
    def changed_during_preview(_self):
        dialog.epochs.setValue(12)
        return QDialog.Accepted
    monkeypatch.setattr(ui.TrainingRecommendationRestoreDialog,"exec",changed_during_preview)
    dialog.restore_recommendation_button.click()
    assert dialog.configuration().repeats==3 and dialog.configuration().epochs==12
    assert "changed during review" in dialog.recommendation_status.text()


def test_handoff_unrelated_edit_preserves_exact_saved_values(monkeypatch,tmp_path,qt_test_scope):
    from qt_app.training_candidate_plan_dialog import TrainingConfigurationDialog
    _app(monkeypatch)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (_image(tmp_path/"candidate.png"),),TrainingGoal("Teach solo"),
    )
    configuration=replace(plan.configuration,learning_rate=0.000000001,
        seed=4_294_967_295,override_reason="Small experimental rate.")
    dialog=TrainingConfigurationDialog(replace(plan,configuration=configuration))
    qt_test_scope.show(dialog)
    assert dialog.configuration()==configuration
    dialog.output_name.setText("only-this-changed")
    assert dialog.configuration()==replace(configuration,output_name="only-this-changed")


def test_handoff_restoration_applies_to_same_plan_and_survives_draft_reload(
    monkeypatch,tmp_path,qt_test_scope,
):
    from qt_app import training_candidate_plan_dialog as ui
    _app(monkeypatch)
    image=_image(tmp_path/"candidate.png")
    identity=LibraryImageIdentity("synthetic","candidate.png")
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=service.plan((image,),TrainingGoal("Teach solo"),identities={image:identity})
    plan=service.apply_permission_disposition(plan,TrainingPermissionDisposition(
        "proceed","Reviewed this exact synthetic scope.",True,
    ))
    plan=service.apply_configuration(plan,replace(plan.configuration,repeats=3,
        override_reason="Experiment.",seed=4_294_967_295,output_name="keep-this-name"))
    dialog=ui.TrainingCandidatePlanDialog(plan)
    qt_test_scope.show(dialog)
    monkeypatch.setattr(ui.TrainingRecommendationRestoreDialog,"exec",lambda self:ui.QDialog.Accepted)
    def use_settings(settings):
        settings.restore_recommendation_button.click()
        assert settings.save_button.isEnabled()
        return ui.QDialog.Accepted
    monkeypatch.setattr(ui.TrainingConfigurationDialog,"exec",use_settings)
    dialog._configure_handoff()
    result=dialog.plan
    assert result.configuration.repeats==1 and not result.configuration.override_reason
    assert result.configuration.seed==4_294_967_295
    assert result.configuration.output_name=="keep-this-name"
    assert result.goal==plan.goal and result.candidates==plan.candidates
    assert result.permission_disposition==plan.permission_disposition
    path=tmp_path/"saved-drafts.json"
    TrainingPlanDraftStore(path).save_plan(result,"Restored draft")
    reloaded=TrainingPlanDraftStore(path).all_drafts()[0]
    assert reloaded.configuration()==result.configuration
    assert reloaded.permission_disposition()==result.permission_disposition


def test_permission_disposition_dialog_requires_reason_and_unknown_acknowledgement(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_candidate_plan_dialog import (
        TrainingPermissionDispositionDialog,
    )

    image=_image(tmp_path/"candidate.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan((image,),TrainingGoal("Teach solo"))
    dialog=TrainingPermissionDispositionDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert not dialog.save_button.isEnabled()
        dialog.status.setCurrentIndex(dialog.status.findData("proceed"))
        dialog.reason.setText("Reviewed the exact source scope for this use.")
        app.processEvents()
        assert not dialog.save_button.isEnabled()
        dialog.unknown_acknowledgement.setChecked(True); app.processEvents()
        assert dialog.save_button.isEnabled()
        assert dialog.disposition()==TrainingPermissionDisposition(
            "proceed","Reviewed the exact source scope for this use.",True,
        )
        labels="\n".join(
            label.text() for label in dialog.findChildren(QLabel)
        )
        assert "does not determine ownership" in labels
        assert "does not mean CollectiGen verified legal permission" in (
            dialog.unknown_acknowledgement.text()
        )
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_applies_override_and_saves_source_neutral_draft(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.training_candidate_plan_dialog as dialog_module

    image=_image(tmp_path/"library"/"sample.png")
    identity=LibraryImageIdentity("personal","sample.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach solo"),
        identities={image:identity},
    )
    store=TrainingPlanDraftStore(tmp_path/"user"/"training_plan_drafts.json")
    dialog=dialog_module.TrainingCandidatePlanDialog(
        plan,draft_store=store,
    )

    class OverrideDialog:
        def __init__(self,candidate,_parent):
            assert candidate.stable_id==identity.key

        def exec(self):
            return dialog_module.QDialog.Accepted

        def override(self):
            return CandidateOverride(
                "include","Use as an independent validation example.","validation",
            )

    class PermissionDialog:
        def __init__(self,permission_plan,_parent):
            assert permission_plan.permission_unknown_count==5

        def exec(self):
            return dialog_module.QDialog.Accepted

        def disposition(self):
            return TrainingPermissionDisposition(
                "proceed","Reviewed unknown evidence for this exact plan.",True,
            )

    monkeypatch.setattr(
        dialog_module,"TrainingCandidateOverrideDialog",OverrideDialog,
    )
    monkeypatch.setattr(
        dialog_module,"TrainingPermissionDispositionDialog",PermissionDialog,
    )
    monkeypatch.setattr(
        dialog_module.QInputDialog,"getText",
        lambda *_args,**_kwargs:("Hero validation draft",True),
    )
    try:
        dialog.show(); app.processEvents()
        dialog.tree.setCurrentItem(dialog.tree.topLevelItem(0))
        dialog._edit_override(); app.processEvents()
        assert dialog.plan.candidates[0].role=="validation"
        assert dialog.plan.candidates[0].user_override
        assert "User Override" in dialog.tree.topLevelItem(0).text(1)
        assert "validation example" in dialog.manifest_preview.toPlainText()
        assert "1 user override" in dialog.dataset_evidence_summary.text()

        dialog._record_permission_disposition(); app.processEvents()
        assert dialog.plan.permission_ready
        assert "future package permission gate satisfied" in (
            dialog.permission_summary.text()
        )
        assert "legal clearance" in dialog.permission_disposition_detail.text()

        dialog._save_draft(); app.processEvents()
        saved=store.all_drafts()
        assert len(saved)==1
        assert saved[0].overrides()[identity.key].role=="validation"
        assert saved[0].permission_disposition().status=="proceed"
        assert saved[0].configuration()==dialog.plan.configuration
        assert str(tmp_path) not in store.path.read_text(encoding="utf-8")

        dialog._use_recommendation(); app.processEvents()
        assert not dialog.plan.candidates[0].user_override
        assert dialog.plan.candidates[0].role=="training"
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_uses_background_delivery_for_production_draft_save(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.training_candidate_plan_dialog as dialog_module

    image=_image(tmp_path/"library"/"sample.png")
    identity=LibraryImageIdentity("personal","sample.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach solo"),identities={image:identity},
    )
    store=TrainingPlanDraftStore(tmp_path/"user"/"drafts.json")
    pool=object(); captured={}
    monkeypatch.setattr(
        dialog_module.QInputDialog,"getText",
        lambda *_args,**_kwargs:("Background draft",True),
    )
    monkeypatch.setattr(
        dialog_module,"start_qt_delivery_task",
        lambda used_pool,task:captured.update(pool=used_pool,task=task),
    )
    warning=Mock()
    monkeypatch.setattr(dialog_module.QMessageBox,"warning",warning)
    dialog=dialog_module.TrainingCandidatePlanDialog(
        plan,draft_store=store,task_pool=pool,
    )
    try:
        dialog._save_draft()
        assert captured["pool"] is pool
        assert dialog._draft_save_task is captured["task"]
        assert not dialog.close_button.isEnabled()

        captured["task"].run(); app.processEvents()

        assert not warning.called,warning.call_args
        assert dialog._draft_save_task is None
        assert dialog.close_button.isEnabled()
        assert store.all_drafts()[0].name=="Background draft"
    finally:
        dialog.close(); app.processEvents()


def test_failed_background_draft_save_keeps_plan_and_visible_retry(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    import qt_app.training_candidate_plan_dialog as dialog_module

    image=_image(tmp_path/"library"/"sample.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan((image,),TrainingGoal("Teach solo"))
    store=TrainingPlanDraftStore(tmp_path/"user"/"drafts.json")
    real_save=store.save_plan
    def fail_save(*_args,**_kwargs):
        raise TrainingPlanDraftError("Verified read-back failed")
    monkeypatch.setattr(store,"save_plan",fail_save)
    monkeypatch.setattr(dialog_module.QInputDialog,"getText",
                        lambda *_args,**_kwargs:("Retryable draft",True))
    captured={}
    monkeypatch.setattr(dialog_module,"start_qt_delivery_task",
                        lambda _pool,task:captured.update(task=task))
    monkeypatch.setattr(dialog_module.QMessageBox,"warning",Mock())
    dialog=dialog_module.TrainingCandidatePlanDialog(
        plan,draft_store=store,task_pool=object(),
    )
    try:
        dialog.show(); app.processEvents()
        dialog.save_draft_button.click()
        captured["task"].run(); app.processEvents()
        assert dialog._draft_save_task is None
        assert dialog.save_draft_button.isEnabled()
        assert "Verified read-back failed" in dialog.draft_status.text()
        assert "Save Draft to retry" in dialog.draft_status.text()
        assert dialog.plan is plan
        monkeypatch.setattr(store,"save_plan",real_save)
        dialog.save_draft_button.click()
        captured["task"].run(); app.processEvents()
        assert "Saved source-neutral draft" in dialog.draft_status.text()
        assert store.all_drafts()[0].name=="Retryable draft"
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_labels_video_groups_and_shows_guidance(monkeypatch,tmp_path):
    import hashlib
    from core.video_generation import DerivedFrameReference
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
    app=_app(monkeypatch)
    images=[]
    for index in range(2):
        image=tmp_path/f"frame-{index}.png"
        Image.new("RGB",(768+index,768),"blue").save(image)
        record=ImageRecord(image)
        record.annotation.sdxl_tags=["hero"]
        reference=DerivedFrameReference("synthetic-clip","a"*64,"0",index,index,
            "synthetic-decoder","b"*64,hashlib.sha256(image.read_bytes()).hexdigest())
        record.annotation.source={"kind":"verified_video_frame","source_asset_id":"synthetic-clip",
                                  "source_sha256":"a"*64}
        record.annotation.extra_fields["derived_frame"]=reference.to_dict()
        record.modified=True; record.save_sidecar(force=True)
        images.append(image)
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(images,TrainingGoal("Teach hero"))
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.resize(1440,900); dialog.show(); app.processEvents()
        assert "0 standalone, 0 byte-identical, 1 source-video" in dialog.dataset_evidence_summary.text()
        assert "grouped-video-lineage-v2" in dialog.split_rule_detail.text()
        text="\n".join(dialog.dataset_evidence.topLevelItem(row).text(column)
                       for row in range(dialog.dataset_evidence.topLevelItemCount()) for column in range(6))
        assert "Frames from a shared video" in text
        assert "other source videos" in text
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_shows_exact_group_override_leakage_warning(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    first=_image(tmp_path/"library"/"first.png")
    second=tmp_path/"library"/"second.png"; second.write_bytes(first.read_bytes())
    record=ImageRecord(second); record.annotation.sdxl_tags=["solo"]
    record.modified=True; record.save_sidecar(force=True)
    identities={
        first:LibraryImageIdentity("personal","first.png"),
        second:LibraryImageIdentity("personal","second.png"),
    }
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan((first,second),TrainingGoal("Teach solo"),identities=identities)
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog._overrides[identities[second].key]=CandidateOverride(
            "include","Reserve this exact copy deliberately.","validation",
        )
        dialog._apply_overrides(identities[second].key); app.processEvents()
        reasons="\n".join(
            dialog.dataset_evidence.topLevelItem(index).text(3)
            for index in range(dialog.dataset_evidence.topLevelItemCount())
        )
        assert "multiple included roles" in reasons
        assert "1 user override" in dialog.dataset_evidence_summary.text()
        roles={
            dialog.tree.topLevelItem(index).text(2)
            for index in range(dialog.tree.topLevelItemCount())
        }
        assert roles=={"Training (Recommended)","Validation (User Override)"}
    finally:
        dialog.close(); app.processEvents()


def test_plan_dialog_bounds_large_candidate_and_manifest_views(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem,QTextEdit
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    image=_image(tmp_path/"library"/"sample.png")
    one=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach solo"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
    )
    plan=replace(
        one,
        candidates=tuple(
            replace(one.candidates[0],stable_id=f"personal:sample-{index}.png")
            for index in range(501)
        ),
        frozen_scope=one.frozen_scope*501,
    )
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert dialog.tree.topLevelItemCount()==100
        assert not dialog.show_more_candidates.isHidden()
        dialog.show_more_candidates.click(); app.processEvents()
        assert dialog.tree.topLevelItemCount()==100
        assert dialog.candidate_page_choice.value()==2
        manifest=next(
            editor for editor in dialog.findChildren(QTextEdit)
            if editor.accessibleName()=="Source-neutral training plan manifest preview"
        )
        assert '"kind": "collectigen_training_candidate_plan_summary"' in (
            manifest.toPlainText()
        )
        assert '"preview_truncated": true' in manifest.toPlainText()
        assert '"candidates"' not in manifest.toPlainText()
        target=QTreeWidgetItem(); target.setData(0,Qt.UserRole,"personal:sample-500.png")
        dialog._focus_evidence_candidate(target); app.processEvents()
        assert dialog.tree.topLevelItemCount()==1
        assert dialog.candidate_page_choice.value()==6
        assert dialog.tree.currentItem().data(0,Qt.UserRole)=="personal:sample-500.png"
        assert dialog.tabs.currentIndex()==0
    finally:
        dialog.close(); app.processEvents()


@pytest.mark.parametrize("count",(10_000,20_000))
def test_large_training_review_search_jump_and_override_keep_frozen_scope(
    monkeypatch,tmp_path,count,
):
    """Drive real input widgets through a bounded review, including a distant finding."""
    app=_app(monkeypatch)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    image=_image(tmp_path/"library"/"sample.png")
    one=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (image,),TrainingGoal("Teach solo"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
    )
    candidates=tuple(replace(one.candidates[0],stable_id=f"personal:{index}",
                             caption=f"solo, example {index}") for index in range(count))
    plan=replace(one,candidates=candidates,frozen_scope=one.frozen_scope*count)
    created=[]
    original=TrainingCandidatePlanDialog._candidate_item
    monkeypatch.setattr(TrainingCandidatePlanDialog,"_candidate_item",staticmethod(
        lambda candidate:(created.append(candidate.stable_id),original(candidate))[1]
    ))
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert len(created)==dialog.CANDIDATE_PAGE_SIZE
        QTest.keyClicks(dialog.candidate_search,f"example {count-1}")
        QTest.keyClick(dialog.candidate_search,Qt.Key_Return)
        app.processEvents()
        assert dialog.isVisible()
        assert dialog.tree.topLevelItemCount()==1
        assert dialog._selected_candidate().stable_id==f"personal:{count-1}"
        assert dialog.plan is plan
        # A finding outside the filter clears only the view filter and renders one page.
        before=len(created)
        dialog._focus_candidate(f"personal:{count-101}")
        assert len(created)-before==dialog.CANDIDATE_PAGE_SIZE
        assert not dialog.candidate_search.text()
        assert dialog._selected_candidate().stable_id==f"personal:{count-101}"
        assert dialog.candidate_page_choice.value()==(count-101)//100+1
        selected=dialog._selected_candidate().stable_id
        dialog._overrides[selected]=CandidateOverride("include","Keep this reviewed example.","holdout")
        dialog._apply_overrides(selected)
        assert dialog._selected_candidate().stable_id==selected
        assert dialog._selected_candidate().role=="holdout"
        assert dialog.plan.frozen_scope==plan.frozen_scope
        assert dialog.plan.scope_fingerprint==plan.scope_fingerprint
        assert dialog.plan.count("include")==count
        assert dialog.tree.topLevelItemCount()<=100
        assert len(dialog.candidate_preview.visible_paths())==1
        dialog.candidate_filter.setCurrentIndex(dialog.candidate_filter.findData("overrides"))
        assert dialog.tree.topLevelItemCount()==1
        assert dialog._selected_candidate().stable_id==selected
        assert dialog.use_recommendation_button.isEnabled()
        # Returning to all candidates and a specific page keeps the scope intact.
        dialog.candidate_filter.setCurrentIndex(0)
        dialog.candidate_page_choice.setValue(count//100)
        assert dialog.tree.topLevelItemCount()==100
        assert dialog.plan.count("include")==count
        # A return to an existing large draft stays bounded and does not build
        # a full manifest merely to display its retained draft identity.
        dialog.draft=SimpleNamespace(name="Large saved draft")
        returned_id=dialog._selected_candidate().stable_id
        before=len(created)
        dialog.adopt_refreshed_plan(dialog.plan,returned_id)
        assert len(created)-before==100
        assert dialog._selected_candidate().stable_id==returned_id
        assert dialog.candidate_page_choice.value()==count//100
        QTest.keyClick(dialog.candidate_page_choice.lineEdit(),Qt.Key_Return)
        assert dialog.isVisible()
    finally:
        dialog.close(); app.processEvents()


def test_next_action_routes_permission_and_setup_without_authorizing_them(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
    image=_image(tmp_path/"sample.png")
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (image,),TrainingGoal("Teach solo"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
    )
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.next_action.click()
        assert dialog.tabs.currentIndex()==2
        assert not dialog.plan.permission_ready
        assert not dialog.package_button.isEnabled()
        dialog.plan=TrainingCandidateSelectionService.apply_permission_disposition(
            dialog.plan,TrainingPermissionDisposition("proceed","Reviewed this test scope.",True)
        )
        dialog._refresh_plan_views()
        dialog.next_action.click()
        assert dialog.tabs.currentIndex()==3
        assert not dialog.package_button.isEnabled()
        assert dialog.action==""
    finally:
        dialog.close(); app.processEvents()


def test_candidate_preview_uses_shared_content_protection_without_edit_authority(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtCore import QThreadPool
    from qt_app import gallery
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
    image=_image(tmp_path/"sample.png")
    plan=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json")).plan(
        (image,),TrainingGoal("Teach solo"),
        identities={image:LibraryImageIdentity("personal","sample.png")},
    )
    protected=[]
    def protect(path,card):
        protected.append(path)
        card.set_content_protection_required(True)
        card.set_content_blurred(True)
    monkeypatch.setattr(gallery,"_content_safety_policy",protect)
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        QThreadPool.globalInstance().waitForDone(5000); app.processEvents()
        card=dialog.candidate_preview.cards[str(image)]
        assert protected==[image]
        assert card._content_blurred
        assert card._content_protection_required
        assert not card.allow_data_edit
        assert dialog.plan is plan
    finally:
        dialog.close(); app.processEvents()


def test_dataset_training_plan_uses_only_ordered_selected_scope(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.training_candidate_plan_dialog import TrainingScopeKind

    first=_image(tmp_path/"library"/"first.png")
    second=_image(tmp_path/"library"/"second.png")
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    goal=TrainingGoal("Teach solo")
    planned=SimpleNamespace(cancelled=False)
    service=SimpleNamespace(plan=Mock(return_value=planned))

    class GoalDialog:
        def __init__(self,count,*_args,scope_choices=(),**_kwargs):
            assert count==2
            assert [(choice.kind,choice.count) for choice in scope_choices]==[
                (TrainingScopeKind.SELECTED,2),(TrainingScopeKind.MATCHING,2),
            ]

        def exec(self):
            return dataset_module.QDialog.Accepted

        def training_goal(self):
            return goal

        def selected_profile(self):
            return profile

        def selected_scope_kind(self):
            return TrainingScopeKind.SELECTED

    captured={}
    task=SimpleNamespace(signals=SimpleNamespace(
        progress=Mock(),complete=Mock(),cancelled=Mock(),failed=Mock(),
    ))

    def task_factory(call):
        captured["call"]=call
        return task

    monkeypatch.setattr(dataset_module,"TrainingCandidateGoalDialog",GoalDialog)
    monkeypatch.setattr(
        dataset_module,"TrainingCandidateSelectionService",
        lambda *_args,**_kwargs:service,
    )
    monkeypatch.setattr(
        dataset_module,"CancelableProgressCallTask",task_factory,
    )
    delivery=Mock()
    monkeypatch.setattr(dataset_module,"start_qt_delivery_task",delivery)
    monkeypatch.setattr(
        dataset_module.DatasetPage,"_storage_scope_ready",
        lambda *_args,**_kwargs:True,
    )
    monkeypatch.setattr(dataset_module.DatasetPage,"current_stage",lambda _self:"complete")
    identities={
        first:LibraryImageIdentity("personal","first.png"),
        second:LibraryImageIdentity("personal","second.png"),
    }
    fake=SimpleNamespace(
        selected_paths=Mock(return_value=[second,first]),filtered=[second,first],
        _dataset_scope_generation=0,
        _training_candidate_task=None,
        export_profiles=SimpleNamespace(),
        settings=AppSettings(export_content_level="explicit"),
        _training_export_profile_id="",
        dataset=SimpleNamespace(
            identity_for_path=lambda path:identities[path],
            explicit_scope_library_ids=(),
        ),
        state=SimpleNamespace(
            knowledge=TagDatabase(tmp_path/"tags.json"),
            begin_long_operation=Mock(return_value=(True,None)),
        ),
        characters=None,categories=None,header=Mock(),
        cancel_projection_button=Mock(),update_selection_controls=Mock(),
        _training_candidate_progress=Mock(),
        _training_candidate_complete=Mock(),
        _training_candidate_cancelled=Mock(),
        _training_candidate_failed=Mock(),
        pool=SimpleNamespace(start=Mock()),
        search=SimpleNamespace(text=lambda:""),
        state_filter=SimpleNamespace(currentData=lambda:"all"),
        projection_filter=SimpleNamespace(currentData=lambda:"all"),
    )
    fake._start_training_candidate_plan=lambda *args,**kwargs: (
        dataset_module.DatasetPage._start_training_candidate_plan(
            fake,*args,**kwargs
        )
    )

    dataset_module.DatasetPage.plan_selected_training_dataset(fake)
    returned=captured["call"](Mock(),Mock(return_value=False))

    assert returned is planned
    assert fake._training_candidate_scope==(
        str(second).casefold(),str(first).casefold(),
    )
    service.plan.assert_called_once()
    assert service.plan.call_args.args[:3]==((second,first),goal,profile)
    assert tuple(service.plan.call_args.kwargs["identities"])==(second,first)
    assert service.plan.call_args.kwargs["source_label"]==(
        "Explicit Dataset selection"
    )
    delivery.assert_called_once_with(fake.pool,task)


def _scope_page(tmp_path,selected,matching):
    identities={
        path:LibraryImageIdentity("personal",path.name)
        for path in (*selected,*matching)
    }
    selected_values=list(selected)
    query=["hero"]
    dataset=SimpleNamespace(
        explicit_scope_library_ids=(),
        identity_for_path=lambda path:identities[Path(path)],
    )
    page=SimpleNamespace(
        selected_paths=lambda:list(selected_values),filtered=list(matching),
        _training_candidate_task=None,_dataset_scope_generation=4,
        export_profiles=SimpleNamespace(),settings=AppSettings(export_content_level="explicit"),
        _training_export_profile_id="",dataset=dataset,
        search=SimpleNamespace(text=lambda:query[0]),
        state_filter=SimpleNamespace(currentData=lambda:"all"),
        projection_filter=SimpleNamespace(currentData=lambda:"all"),
        _start_training_candidate_plan=Mock(),
    )
    return page,selected_values,query,identities


def test_dataset_matching_scope_freezes_all_filtered_pages_without_changing_selection(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.training_candidate_plan_dialog import TrainingScopeKind

    selected=_image(tmp_path/"library"/"selected.png")
    matching=tuple(_image(tmp_path/"library"/f"match-{index}.png") for index in range(3))
    page,selected_values,_query,_identities=_scope_page(tmp_path,(selected,),matching)
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    planned=SimpleNamespace(cancelled=False)
    service=SimpleNamespace(plan=Mock(return_value=planned))
    captured={}
    task=SimpleNamespace(signals=SimpleNamespace(
        progress=Mock(),complete=Mock(),cancelled=Mock(),failed=Mock(),
    ))
    page.state=SimpleNamespace(
        knowledge=TagDatabase(tmp_path/"tags.json"),
        begin_long_operation=Mock(return_value=(True,None)),
    )
    page.characters=None; page.categories=None; page.header=Mock()
    page.cancel_projection_button=Mock(); page.update_selection_controls=Mock()
    page._training_candidate_progress=Mock(); page._training_candidate_complete=Mock()
    page._training_candidate_cancelled=Mock(); page._training_candidate_failed=Mock()
    page.pool=SimpleNamespace(start=Mock())

    class GoalDialog:
        def __init__(self,_count,*_args,scope_choices=(),**_kwargs):
            assert [(choice.kind,choice.count) for choice in scope_choices]==[
                (TrainingScopeKind.SELECTED,1),(TrainingScopeKind.MATCHING,3),
            ]
        def exec(self): return dataset_module.QDialog.Accepted
        def selected_scope_kind(self): return TrainingScopeKind.MATCHING
        def training_goal(self): return TrainingGoal("Teach matching hero")
        def selected_profile(self): return profile

    monkeypatch.setattr(dataset_module,"TrainingCandidateGoalDialog",GoalDialog)
    monkeypatch.setattr(dataset_module.DatasetPage,"current_stage",lambda _page:"complete")
    monkeypatch.setattr(dataset_module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True)
    def task_factory(call):
        captured["call"]=call
        return task

    monkeypatch.setattr(dataset_module,"TrainingCandidateSelectionService",lambda *_args,**_kwargs:service)
    monkeypatch.setattr(dataset_module,"CancelableProgressCallTask",task_factory)
    monkeypatch.setattr(dataset_module,"start_qt_delivery_task",Mock())
    page._start_training_candidate_plan=lambda *args,**kwargs: (
        dataset_module.DatasetPage._start_training_candidate_plan(page,*args,**kwargs)
    )

    dataset_module.DatasetPage.plan_training_dataset_scope(page)

    returned=captured["call"](Mock(),Mock(return_value=False))
    assert returned is planned
    assert service.plan.call_args.args[:3]==(matching,TrainingGoal("Teach matching hero"),profile)
    assert tuple(service.plan.call_args.kwargs["identities"])==matching
    assert service.plan.call_args.kwargs["source_label"]=="Explicit Dataset matching results"
    assert page._training_candidate_guard_selection is False
    assert page._training_candidate_scope_context["paths"]==tuple(str(path).casefold() for path in matching)
    assert selected_values==[selected]


@pytest.mark.parametrize("change",("query","library","ordered_paths"))
def test_dataset_scope_change_after_goal_choice_stops_worker_handoff(
    monkeypatch,tmp_path,change,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.training_candidate_plan_dialog import TrainingScopeKind

    first=_image(tmp_path/"library"/"first.png")
    second=_image(tmp_path/"library"/"second.png")
    page,selected_values,query,_identities=_scope_page(tmp_path,(first,second),(first,second))
    information=Mock()

    class GoalDialog:
        def __init__(self,*_args,**_kwargs): pass
        def exec(self):
            if change=="query": query[0]="different"
            elif change=="library": page.dataset=SimpleNamespace(explicit_scope_library_ids=())
            else: selected_values[:] = [second,first]
            return dataset_module.QDialog.Accepted
        def selected_scope_kind(self): return TrainingScopeKind.SELECTED
        def training_goal(self): return TrainingGoal("Teach hero")
        def selected_profile(self): return export_profile_by_id("collectigen.sdxl.tags-only")

    monkeypatch.setattr(dataset_module,"TrainingCandidateGoalDialog",GoalDialog)
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    monkeypatch.setattr(dataset_module.DatasetPage,"current_stage",lambda _page:"complete")
    monkeypatch.setattr(dataset_module.DatasetPage,"_storage_scope_ready",lambda *_args,**_kwargs:True)

    dataset_module.DatasetPage.plan_training_dataset_scope(page)

    page._start_training_candidate_plan.assert_not_called()
    information.assert_called_once()


def test_dataset_scope_choice_cancel_starts_no_background_work(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    image=_image(tmp_path/"library"/"one.png")
    page,_selected,_query,_identities=_scope_page(tmp_path,(image,),(image,))

    class GoalDialog:
        def __init__(self,*_args,**_kwargs): pass
        def exec(self): return dataset_module.QDialog.Rejected

    monkeypatch.setattr(dataset_module,"TrainingCandidateGoalDialog",GoalDialog)
    monkeypatch.setattr(dataset_module.DatasetPage,"current_stage",lambda _page:"complete")

    dataset_module.DatasetPage.plan_training_dataset_scope(page)

    page._start_training_candidate_plan.assert_not_called()
    assert page._training_candidate_task is None


def test_dataset_holds_completed_plan_when_selection_changed(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    original=_image(tmp_path/"original.png")
    replacement=_image(tmp_path/"replacement.png")
    information=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    dialog=Mock()
    monkeypatch.setattr(dataset_module,"TrainingCandidatePlanDialog",dialog)
    fake=SimpleNamespace(
        _training_candidate_scope=(
            str(original.resolve()).casefold(),
        ),
        _finish_training_candidate_task=Mock(),
        selected_paths=Mock(return_value=[replacement]),
        _training_candidate_plan=object(),
        _training_candidate_draft=None,
        _training_candidate_guard_selection=True,
        _shutdown_requested=False,header=Mock(),
        _notify_background_work_finished=Mock(),
    )
    plan=SimpleNamespace(cancelled=False)

    dataset_module.DatasetPage._training_candidate_complete(fake,plan)

    assert fake._training_candidate_plan is None
    information.assert_called_once()
    dialog.assert_not_called()
    fake._notify_background_work_finished.assert_called_once_with()


@pytest.mark.parametrize(
    ("mode","change"),
    (
        ("matching","query"),
        ("matching","paths"),
        ("matching","generation"),
        ("matching","dataset"),
        ("saved_draft","generation"),
        ("saved_draft","dataset"),
    ),
)
def test_dataset_late_training_plan_delivery_rejects_stale_scope_or_library(
    monkeypatch,tmp_path,mode,change,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.training_candidate_plan_dialog import TrainingScopeKind

    first=_image(tmp_path/"library"/"first.png")
    second=_image(tmp_path/"library"/"second.png")
    page,selected_values,query,_identities=_scope_page(
        tmp_path,(first,second),(first,second),
    )
    page._training_candidate_scope=tuple(str(path).casefold() for path in selected_values)
    page._training_candidate_dataset_context=(page.dataset,page._dataset_scope_generation)
    page._training_candidate_plan=object()
    saved_draft=object()
    page._training_candidate_draft=saved_draft
    page._training_candidate_guard_selection=False
    page._shutdown_requested=False
    page.header=Mock()
    page._finish_training_candidate_task=Mock()
    page._notify_background_work_finished=Mock()
    dialog=Mock()
    information=Mock()
    monkeypatch.setattr(dataset_module,"TrainingCandidatePlanDialog",dialog)
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    monkeypatch.setattr(dataset_module.DatasetPage,"current_stage",lambda _page:"complete")

    if mode=="matching":
        page._training_candidate_scope_context={
            "kind":TrainingScopeKind.MATCHING,"dataset":page.dataset,
            "generation":page._dataset_scope_generation,
            "view":dataset_module.DatasetPage._training_view_signature(page),
            "paths":tuple(str(path).casefold() for path in page.filtered),
        }
    else:
        # A resumed draft deliberately has no view context and selection guard is off.
        page._training_candidate_scope_context=None

    if change=="query":
        query[0]="different search"
    elif change=="paths":
        page.filtered[:]=[second,first]
    elif change=="generation":
        page._dataset_scope_generation+=1
    else:
        page.dataset=SimpleNamespace(explicit_scope_library_ids=())

    dataset_module.DatasetPage._training_candidate_complete(
        page,SimpleNamespace(cancelled=False),
    )

    assert page._training_candidate_plan is None
    assert page._training_candidate_draft is None
    page._finish_training_candidate_task.assert_called_once_with()
    page._notify_background_work_finished.assert_called_once_with()
    dialog.assert_not_called()
    information.assert_called_once()
    assert page.header.set_status.call_args.args == ("Training dataset scope changed",)


def test_dataset_resumes_only_the_saved_draft_scope(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    image=_image(tmp_path/"library"/"saved.png")
    identity=LibraryImageIdentity("personal","saved.png")
    plan=TrainingCandidateSelectionService(
        TagDatabase(tmp_path/"tags.json")
    ).plan(
        (image,),TrainingGoal("Teach saved concept"),
        export_profile_by_id("collectigen.sdxl.tags-only"),
        identities={image:identity},
        overrides={
            identity.key:CandidateOverride(
                "include","Keep as the saved validation example.","validation",
            )
        },
        source_label="Explicit Dataset selection",
    )
    store=TrainingPlanDraftStore(tmp_path/"user"/"drafts.json")
    draft=store.save_plan(plan,"Saved exact scope").draft

    class Picker:
        def __init__(self,drafts,_parent):
            assert drafts==(draft,)

        def exec(self):
            return dataset_module.QDialog.Accepted

        def selected_draft(self):
            return draft

    monkeypatch.setattr(dataset_module,"TrainingPlanDraftPickerDialog",Picker)
    storage=Mock(return_value=True)
    monkeypatch.setattr(dataset_module.DatasetPage,"_storage_scope_ready",storage)

    class Dataset:
        @staticmethod
        def path_for_identity(value):
            assert value==identity
            return image

    start=Mock()
    fake=SimpleNamespace(
        _training_candidate_task=None,training_plan_drafts=store,
        dataset=Dataset(),_training_export_profile_id="",
        _start_training_candidate_plan=start,
    )

    dataset_module.DatasetPage.resume_training_dataset_draft(fake)

    storage.assert_called_once()
    args=start.call_args.args
    kwargs=start.call_args.kwargs
    assert args[0]==(image,)
    assert args[1].text=="Teach saved concept"
    assert kwargs["identities"]=={image:identity}
    assert kwargs["overrides"]==draft.overrides()
    assert kwargs["guard_selection"] is False
    assert kwargs["draft"] is draft


def test_dataset_draft_resume_requires_loaded_dataset(monkeypatch):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    information=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",information)
    fake=SimpleNamespace(_training_candidate_task=None,dataset=None)

    dataset_module.DatasetPage.resume_training_dataset_draft(fake)

    information.assert_called_once()
    assert information.call_args.args[1]=="Dataset library unavailable"


def test_dataset_cancelled_training_plan_reports_no_write():
    from qt_app.dataset_page import DatasetPage

    fake=SimpleNamespace(
        _training_candidate_scope=(),
        _finish_training_candidate_task=Mock(),
        _training_candidate_plan=object(),header=Mock(),
        _notify_background_work_finished=Mock(),
    )
    plan=SimpleNamespace(cancelled=True)

    DatasetPage._training_candidate_complete(fake,plan)

    assert fake._training_candidate_plan is None
    assert "No files were changed" in fake.header.set_status.call_args.args[0]
    fake._notify_background_work_finished.assert_called_once_with()


@pytest.mark.parametrize("delivery", ("complete", "failed"))
def test_dataset_late_cancel_never_opens_plan_or_failure_warning(monkeypatch, delivery):
    from qt_app import dataset_page as dataset_module
    from qt_app.workers import CancelableProgressCallTask

    task=CancelableProgressCallTask(lambda _progress, _cancelled: None)
    task.cancel()
    fake=SimpleNamespace(
        _training_candidate_task=task,
        _finish_training_candidate_task=Mock(),
        _training_candidate_plan=object(),
        _training_candidate_draft=object(),
        header=Mock(),
        _notify_background_work_finished=Mock(),
    )
    warning=Mock()
    review=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"warning",warning)
    monkeypatch.setattr(dataset_module,"TrainingCandidatePlanDialog",review)

    if delivery=="complete":
        dataset_module.DatasetPage._training_candidate_complete(
            fake,SimpleNamespace(cancelled=False),
        )
    else:
        dataset_module.DatasetPage._training_candidate_failed(
            fake,"Collection resolution cancelled.",
        )

    fake._finish_training_candidate_task.assert_called_once_with()
    assert fake._training_candidate_plan is None
    assert fake._training_candidate_draft is None
    assert "cancelled safely" in fake.header.set_status.call_args.args[0]
    fake._notify_background_work_finished.assert_called_once_with()
    warning.assert_not_called()
    review.assert_not_called()


def test_dataset_shutdown_cancels_and_completes_actual_training_task(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    import qt_app.dataset_page as dataset_module
    from qt_app.workers import CancelableProgressCallTask

    image=_image(tmp_path/"library"/"candidate.png")
    identity=LibraryImageIdentity("personal","candidate.png")
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    profile=export_profile_by_id("collectigen.sdxl.tags-only")
    task=CancelableProgressCallTask(
        lambda progress,cancelled:service.plan(
            (image,),TrainingGoal("Teach solo"),profile,
            identities={image:identity},progress=progress,
            should_cancel=cancelled,
        )
    )
    state=SimpleNamespace(
        request_long_operation_cancel=Mock(),finish_long_operation=Mock(),
    )
    inactive=SimpleNamespace(has_active_background_work=Mock(return_value=False))
    fake=SimpleNamespace(
        _shutdown_requested=False,_training_candidate_task=task,state=state,
        image_identity_correction=inactive,
        training_caption_projection=inactive,
        _training_candidate_scope=(str(image).casefold(),),
        _training_candidate_plan=object(),
        selected_paths=Mock(return_value=[image]),
        cancel_projection_button=Mock(),update_selection_controls=Mock(),
        header=Mock(),_notify_background_work_finished=Mock(),
    )
    fake._finish_training_candidate_task=lambda: (
        dataset_module.DatasetPage._finish_training_candidate_task(fake)
    )
    task.signals.complete.connect(
        lambda plan:dataset_module.DatasetPage._training_candidate_complete(
            fake,plan
        )
    )
    dialog=Mock()
    monkeypatch.setattr(dataset_module,"TrainingCandidatePlanDialog",dialog)

    assert dataset_module.DatasetPage.request_background_shutdown(fake)
    state.request_long_operation_cancel.assert_called_once_with("dataset")
    task.run(); app.processEvents()

    assert fake._training_candidate_task is None
    assert fake._training_candidate_plan is None
    state.finish_long_operation.assert_called_once_with("dataset")
    dialog.assert_not_called()
    assert "No files were changed" in fake.header.set_status.call_args.args[0]
    fake._notify_background_work_finished.assert_called_once_with()
