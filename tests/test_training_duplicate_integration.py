from dataclasses import replace
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image,PngImagePlugin
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import (
    ImageRecord,LibraryImageIdentity,TagDatabase,TrainingCandidateSelectionService,
    TrainingGoal,TrainingPermissionDisposition,TrainingPlanDraftStore,TrainingPackageService,
)
from core.duplicate_finder import DuplicateScope,duplicate_scope_item
from core.training_candidate_selection import CandidateOverride
from core.training_plan_drafts import validate_training_plan_manifest,TrainingPlanDraftError
from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog
from qt_app.training_candidate_review import TrainingCandidateReviewSession,training_duplicate_provider
from test_duplicate_finder_ui import _state


def _fixture(tmp_path):
    root=tmp_path/"library"; root.mkdir()
    first=root/"first.png"; second=root/"second.png"; third=root/"third.png"
    Image.new("RGB",(640,768),"green").save(first)
    info=PngImagePlugin.PngInfo(); info.add_text("source","synthetic alternate container")
    Image.new("RGB",(640,768),"green").save(second,pnginfo=info)
    Image.new("RGB",(640,768),"blue").save(third)
    images=(first,second,third)
    for image in images:
        record=ImageRecord(image); record.annotation.sdxl_tags=["hero"]
        record.modified=True; record.save_sidecar(force=True)
    state=_state(tmp_path,images); state.knowledge=TagDatabase(tmp_path/"tags.json")
    profile=state.settings.library_registry().profiles[0]
    identities={path:LibraryImageIdentity(profile.stable_id,path.name) for path in images}
    state.dataset.identity_for_path=lambda path:identities.get(path)
    scope=DuplicateScope("synthetic-training","Synthetic training",tuple(
        duplicate_scope_item(path,source_id=profile.stable_id,source_root=root,
                             source_label=profile.name,source_profile_id=profile.stable_id)
        for path in images
    ))
    state.duplicates.search(scope)
    service=TrainingCandidateSelectionService(state.knowledge,duplicate_evidence_provider=training_duplicate_provider(state))
    plan=service.plan(images,TrainingGoal("Teach hero",base_model_id="model:synthetic"),identities=identities)
    plan=service.apply_permission_disposition(plan,TrainingPermissionDisposition("proceed","Reviewed synthetic inputs.",True))
    return state,service,plan,scope,identities


def test_plan_carries_current_evidence_without_changing_split_rule_or_scope(tmp_path):
    state,service,plan,scope,identities=_fixture(tmp_path)
    snapshot=plan.analysis.duplicate_evidence
    assert snapshot.covered_count==3 and snapshot.missing_count==0
    assert {pair.kind for pair in snapshot.relations}=={"pixel_exact","similar"}
    assert all(group.evidence_kind=="independent" for group in plan.analysis.groups)
    assert all(item.decision=="include" for item in plan.candidates)
    second=plan.candidates[1]
    overridden=service.apply_overrides(plan,{second.stable_id:CandidateOverride("include","Intentional evaluation comparison.","validation")})
    finding=next(item for item in overridden.analysis.findings if item.code=="duplicate_evidence.pixel_exact")
    assert "1 cross" in finding.reason
    assert overridden.analysis.duplicate_evidence is snapshot
    assert overridden.frozen_scope==plan.frozen_scope
    assert overridden.permission_disposition==plan.permission_disposition
    encoded=json.dumps(overridden.to_manifest_dict())
    assert str(tmp_path) not in encoded
    validate_training_plan_manifest(overridden.to_manifest_dict())
    saved=TrainingPlanDraftStore(tmp_path/"drafts.json").save_plan(overridden,"Frozen related inputs")
    assert saved.draft.plan_manifest["dataset_analysis"]["duplicate_evidence"]==snapshot.to_dict()


def test_targeted_refresh_rechecks_cached_pairs_without_reading_unchanged_sources(tmp_path,monkeypatch):
    state,service,plan,scope,identities=_fixture(tmp_path)
    first=plan.candidates[0]
    Image.new("RGB",(640,768),"red").save(first.image)
    observed=[]; inspect=service._inspect_image
    monkeypatch.setattr(service,"_inspect_image",lambda path:(observed.append(path),inspect(path))[1])
    refreshed=service.refresh_candidates(plan,(first.stable_id,),expected_plan_fingerprint=plan.to_manifest_dict()["plan_fingerprint"])
    assert observed==[first.image]
    assert refreshed.analysis.duplicate_evidence.covered_count==2
    assert refreshed.analysis.duplicate_evidence.missing_count==1
    assert all(first.stable_id not in (pair.first_stable_id,pair.second_stable_id)
               for pair in refreshed.analysis.duplicate_evidence.relations)
    assert refreshed.frozen_scope==plan.frozen_scope
    assert refreshed.permission_disposition.status=="pending"


def test_model_identity_edit_retains_duplicate_snapshot_and_reviewed_roles(tmp_path,monkeypatch):
    state,service,plan,scope,identities=_fixture(tmp_path)
    candidate=plan.candidates[1]
    plan=service.apply_overrides(plan,{
        candidate.stable_id:CandidateOverride("include","Evaluation comparison.","validation"),
    })
    snapshot=plan.analysis.duplicate_evidence
    # Previously inspected diagnostics survive cache loss; changing the model
    # cannot silently run a new scan or replace those observations.
    state.duplicates.index.clear()
    monkeypatch.setattr(service,"duplicate_evidence_provider",Mock(side_effect=AssertionError("Cache reread")))
    configured=service.apply_configuration(plan,replace(plan.configuration,target_model_version="1.0"))
    assert configured.analysis.duplicate_evidence is snapshot
    assert configured.permission_disposition==plan.permission_disposition
    finding=next(item for item in configured.analysis.findings if item.code=="duplicate_evidence.pixel_exact")
    assert "1 cross" in finding.reason
    validate_training_plan_manifest(configured.to_manifest_dict())

    package=TrainingPackageService(state.knowledge)
    parent=tmp_path/"exports"; parent.mkdir()
    preview=package.preview(configured,parent/"updated-target")
    assert preview.ready,preview.issues
    result=package.apply(preview,preview.decision.execution())
    assert result.status=="created",result.issues
    assert result.verification.valid


def test_package_revalidates_sources_and_preserves_exact_snapshot_without_cache_dependency(tmp_path):
    state,service,plan,scope,identities=_fixture(tmp_path)
    package=TrainingPackageService(state.knowledge)
    parent=tmp_path/"exports"; parent.mkdir()
    preview=package.preview(plan,parent/"training")
    assert preview.ready
    # Cache availability cannot invalidate a previously inspected diagnostic
    # snapshot. Source bytes and Image Knowledge still revalidate normally.
    state.duplicates.index.clear()
    result=package.apply(preview,preview.decision.execution())
    assert result.status=="created",result.issues
    assert result.verification.valid
    manifest=json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["candidate_plan"]["dataset_analysis"]["duplicate_evidence"]==plan.analysis.duplicate_evidence.to_dict()
    changed=replace(plan.candidates[0].evidence,sha256="f"*64)
    invalid=replace(plan,candidates=(replace(plan.candidates[0],evidence=changed),*plan.candidates[1:]))
    with pytest.raises(TrainingPlanDraftError):validate_training_plan_manifest(invalid.to_manifest_dict())


def test_similarity_view_pages_pairs_and_routes_exact_candidates(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    state,service,plan,scope,identities=_fixture(tmp_path)
    from qt_app.training_duplicate_evidence_view import TrainingDuplicateEvidenceView
    monkeypatch.setattr(TrainingDuplicateEvidenceView,"PAGE_SIZE",1)
    dialog=TrainingCandidatePlanDialog(plan,can_fix=True)
    try:
        dialog.show(); dialog.tabs.setCurrentWidget(dialog.similarity_view); app.processEvents()
        view=dialog.similarity_view
        assert "3 of 3" in view.summary.text()
        assert view.tree.topLevelItemCount()==1 and view.next.isEnabled()
        QTest.mouseClick(view.next,Qt.LeftButton)
        pair=view._pairs[1]
        view.tree.setCurrentItem(view.tree.topLevelItem(0)); app.processEvents()
        QTest.mouseClick(view.second,Qt.LeftButton)
        assert dialog._selected_candidate().stable_id==pair.second_stable_id
        assert dialog.plan is plan
        dialog.tabs.setCurrentWidget(view)
        view.filter.setCurrentIndex(view.filter.findData("pixel_exact"))
        assert len(view._pairs)==1
        dialog.set_review_busy(True,"Synthetic refresh")
        assert not view.review.isEnabled()
        dialog.set_review_busy(False)
    finally:dialog.close(); app.processEvents()


@pytest.mark.parametrize("drift",("none","dataset_generation","storage","cancel_setup","real_comparison"))
def test_exact_comparison_handoff_preserves_plan_and_refuses_drift(tmp_path,monkeypatch,drift):
    app=QApplication.instance() or QApplication([])
    state,service,plan,scope,identities=_fixture(tmp_path)
    state.begin_long_operation=Mock(return_value=(True,"")); state.finish_long_operation=Mock(); state.update_long_operation=Mock()
    page=SimpleNamespace(dataset=state.dataset,settings=state.settings,state=state,
                         _dataset_scope_generation=0,_shutdown_requested=False,
                         _training_candidate_task=None,_training_candidate_plan=plan,
                         characters=None,categories=None,pool=object(),
                         cancel_projection_button=Mock(),update_selection_controls=Mock(),
                         _storage_readable=Mock(return_value=drift!="storage"))
    dialog=TrainingCandidatePlanDialog(plan,can_fix=True); queued=[]; opened=[]
    monkeypatch.setattr("qt_app.training_candidate_review.start_qt_delivery_task",lambda _pool,task:queued.append(task))
    class Comparison:
        report=object()
        def __init__(self,_state,_parent,*,frozen_scope):
            opened.append(frozen_scope)
        def exec(self):return 0
    if drift!="real_comparison":
        monkeypatch.setattr("qt_app.duplicate_finder_dialog.DuplicateFinderDialog",Comparison)
    else:
        from PySide6.QtCore import QTimer
        from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
        real_exec=DuplicateFinderDialog.exec
        def run_real(comparison):
            opened.append(comparison.frozen_scope)
            timer=QTimer(comparison); timer.setInterval(10)
            def close_ready():
                if comparison.report is not None and comparison._task is None:
                    timer.stop(); comparison.reject()
            timer.timeout.connect(close_ready); timer.start()
            QTimer.singleShot(0,comparison.search.click)
            QTimer.singleShot(10000,comparison.reject)
            return real_exec(comparison)
        monkeypatch.setattr(DuplicateFinderDialog,"exec",run_real)
    session=TrainingCandidateReviewSession(page,dialog)
    try:
        dialog.show(); dialog.tabs.setCurrentWidget(dialog.similarity_view); app.processEvents()
        QTest.mouseClick(dialog.similarity_view.review,Qt.LeftButton)
        assert len(queued)==1
        if drift=="dataset_generation":page._dataset_scope_generation+=1
        if drift=="cancel_setup":queued[0].cancel()
        queued.pop(0).run()
        if drift=="cancel_setup":
            assert not opened and not dialog._refresh_required and dialog.plan is plan
            assert dialog.package_button.isEnabled() and not dialog._review_busy
        elif drift not in {"none","real_comparison"}:
            assert not opened and dialog._refresh_required and dialog.plan is plan
            assert not dialog.similarity_view.review.isEnabled()
        else:
            assert tuple(item.path for item in opened[0].items)==tuple(item.image for item in plan.candidates)
            assert len(queued)==1 and dialog._refresh_required
            queued.pop(0).run()
            assert not dialog._refresh_required
            assert dialog.plan.frozen_scope==plan.frozen_scope
            assert dialog.plan.permission_disposition==plan.permission_disposition
    finally:
        dialog.set_review_busy(False); dialog._refresh_required=False
        dialog.close(); app.processEvents()


def test_frozen_duplicate_dialog_cannot_broaden_or_mutate_images_and_waits_for_cancel(tmp_path):
    app=QApplication.instance() or QApplication([])
    state,service,plan,scope,identities=_fixture(tmp_path)
    from qt_app.duplicate_finder_dialog import DuplicateFinderDialog
    dialog=DuplicateFinderDialog(state,frozen_scope=scope)
    try:
        dialog.show(); app.processEvents()
        assert dialog._build_scope_value(kind="included_libraries") is scope
        assert not dialog.scope.isEnabled() and not dialog.lower.isEnabled()
        assert not hasattr(dialog,"edit") and dialog.resolve.isHidden()
        assert dialog.left_choice_panel.isHidden() and dialog.right_choice_panel.isHidden()
        dialog._search_complete(state.duplicates.search(scope)); app.processEvents()
        menu=dialog._image_menu("left")
        actions=[action.text() for action in menu.actions()]
        assert "Edit Image Data…" not in actions and "Organize…" not in actions
        menu.deleteLater()
        dialog.edit_requested.connect(Mock(side_effect=AssertionError("frozen comparison emitted edit")))
        dialog._preview_recycle()
        task=Mock(); dialog._task=task
        dialog.reject(); task.cancel.assert_called_once()
        assert not dialog.isVisible()
    finally:dialog._task=None; dialog.close(); app.processEvents()
