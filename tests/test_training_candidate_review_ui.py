from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QMessageBox

from core import ImageRecord,LibraryImageIdentity,TagDatabase,TrainingCandidateSelectionService,TrainingGoal,TrainingPermissionDisposition,TrainingPlanDraftStore
from qt_app.training_candidate_plan_dialog import CandidateFixAction,CandidateFixRequest,TrainingCandidatePlanDialog
from qt_app.training_candidate_review import TrainingCandidateReviewSession


def _session(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox,"question",lambda *_args,**_kwargs:QMessageBox.Yes)
    monkeypatch.setattr("qt_app.training_candidate_plan_dialog.question_with_learning",lambda *_args,**_kwargs:QMessageBox.Yes)
    path=tmp_path/"image.png"
    Image.new("RGB",(640,768),"green").save(path)
    record=ImageRecord(path); record.annotation.sdxl_tags=["solo"]
    record.modified=True; record.save_sidecar(force=True)
    knowledge=TagDatabase(tmp_path/"knowledge.json")
    identity=LibraryImageIdentity("synthetic",path.name)
    service=TrainingCandidateSelectionService(knowledge)
    plan=service.plan((path,),TrainingGoal("Teach solo",base_model_id="model:synthetic"),identities={path:identity})
    plan=service.apply_permission_disposition(plan,TrainingPermissionDisposition("proceed","Synthetic review.",True))
    store=TrainingPlanDraftStore(tmp_path/"drafts.json")
    dialog=TrainingCandidatePlanDialog(plan,draft_store=store,can_fix=True)
    page=SimpleNamespace(
        dataset=SimpleNamespace(identity_for_path=lambda _path:identity),
        _shutdown_requested=False,_training_candidate_task=None,
        _training_candidate_plan=plan,
        state=SimpleNamespace(knowledge=knowledge,begin_long_operation=Mock(return_value=(True,"")),
                             finish_long_operation=Mock(),update_long_operation=Mock()),
        characters=None,categories=None,pool=object(),
        cancel_projection_button=Mock(),update_selection_controls=Mock(),
        _storage_readable=Mock(return_value=True),
        _storage_scope_ready=Mock(return_value=True),
        _run_data_editor_dialog=Mock(),
    )
    queued=[]
    monkeypatch.setattr("qt_app.training_candidate_review.start_qt_delivery_task",lambda _pool,task:queued.append(task))
    session=TrainingCandidateReviewSession(page,dialog)
    dialog.show(); app.processEvents()
    return app,page,dialog,session,queued,path,identity


def _close(app,dialog,session):
    if session.task is not None:
        session.task.cancel(); session.task.run()
    dialog.close(); app.processEvents()


def test_refresh_cancel_holds_package_and_draft_until_exact_retry(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        prior=dialog.plan
        assert prior.package_ready
        assert "Ready to preview" in dialog.workflow_context.labels["readiness"].text()
        QTest.mouseClick(dialog.refresh_candidate_button,Qt.LeftButton)
        assert len(queued)==1 and dialog._review_busy
        assert not dialog.package_button.isEnabled() and not dialog.save_draft_button.isEnabled()
        QTest.keyClick(dialog,Qt.Key_Escape)
        assert dialog.isVisible()
        QTest.mouseClick(dialog.cancel_refresh_button,Qt.LeftButton)
        queued.pop(0).run()
        assert dialog.plan is prior and dialog._refresh_required
        assert "Blocked until" in dialog.workflow_context.labels["readiness"].text()
        assert "Refresh it before continuing" in (
            dialog.workflow_context.labels["next_step"].text()
        )
        assert not dialog.package_button.isEnabled() and not dialog.save_draft_button.isEnabled()
        # Even an empty search result must not strand a pending refresh.
        QTest.keyClicks(dialog.candidate_search,"no matching image")
        QTest.keyClick(dialog.candidate_search,Qt.Key_Return)
        assert dialog._selected_candidate() is None
        QTest.mouseClick(dialog.next_action,Qt.LeftButton)
        assert len(queued)==1
        queued.pop(0).run()
        assert not dialog._refresh_required
        assert dialog._selected_candidate().stable_id==identity.key
        assert dialog.plan.frozen_scope==prior.frozen_scope
        assert dialog.package_button.isEnabled() and dialog.save_draft_button.isEnabled()
        assert page._training_candidate_task is None
    finally:_close(app,dialog,session)


@pytest.mark.parametrize("change",("dataset","plan","shutdown","late_cancel","context"))
def test_obsolete_refresh_delivery_retains_prior_plan_and_hold(tmp_path,monkeypatch,change):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        prior=dialog.plan
        QTest.mouseClick(dialog.refresh_candidate_button,Qt.LeftButton)
        task=queued.pop(0)
        result=task.callable(lambda *_:None,lambda:False)
        if change=="dataset":page.dataset=object()
        elif change=="plan":dialog.plan=replace(prior,source_label="Changed plan")
        elif change=="shutdown":page._shutdown_requested=True
        elif change=="late_cancel":task.cancel()
        elif change=="context":
            page.state.knowledge.add_known_tag("new context",category="uncategorized")
            page.state.knowledge.save()
        expected=dialog.plan
        task.signals.complete.emit(result)
        assert dialog.plan is expected
        assert dialog._refresh_required and not dialog.package_button.isEnabled()
        assert not dialog._review_busy
    finally:_close(app,dialog,session)


def test_refresh_checks_entire_cached_storage_scope_before_source_reads(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        page._storage_readable.return_value=False
        inspect=Mock(side_effect=AssertionError("Source read before storage authority"))
        monkeypatch.setattr(TrainingCandidateSelectionService,"_inspect_image",inspect)
        QTest.mouseClick(dialog.refresh_candidate_button,Qt.LeftButton)
        queued.pop(0).run()
        inspect.assert_not_called()
        assert dialog._refresh_required and "not locally readable" in dialog.refresh_status.text()
    finally:_close(app,dialog,session)


def test_typed_fixes_route_without_interpreting_issue_prose(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        from core.training_candidate_selection import TrainingPlanIssue
        candidate=dialog.plan.candidates[0]
        title="Misleading setup wording "*30
        issue=TrainingPlanIssue("profile_missing_description","caution",title,"", "Arbitrary prose")
        dialog.plan=replace(dialog.plan,candidates=(replace(candidate,issues=(issue,)),))
        dialog._refresh_plan_views(identity.key)
        row=dialog.tree.topLevelItem(0).child(0).child(0)
        dialog.tree.setCurrentItem(row)
        assert dialog._selected_fix_action()==CandidateFixAction.DESCRIPTIONS
        assert dialog.fix_candidate_button.text()=="Edit Descriptions…"
        assert dialog.selected_finding_summary.isVisible()
        assert dialog.selected_finding_summary.toPlainText()==f"Caution: {title}"
        assert dialog.selected_finding_summary.height()<=88
        assert row.toolTip(0)==title
        request=Mock(); dialog.fix_requested.disconnect(session.request); dialog.fix_requested.connect(request)
        QTest.mouseClick(dialog.fix_candidate_button,Qt.LeftButton)
        request.assert_called_once_with(CandidateFixRequest(identity.key,CandidateFixAction.DESCRIPTIONS))
        permission=dialog.tree.topLevelItem(0).child(3)
        dialog.tree.setCurrentItem(permission)
        assert not dialog.selected_finding_summary.isVisible()
        assert not dialog.selected_finding_summary.toPlainText()
        QTest.mouseClick(dialog.fix_candidate_button,Qt.LeftButton)
        assert dialog.tabs.currentIndex()==2 and not queued
    finally:_close(app,dialog,session)


def test_held_storage_never_opens_editor_or_changes_scope(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        prior=dialog.plan
        page._storage_scope_ready.return_value=False
        QTest.mouseClick(dialog.fix_candidate_button,Qt.LeftButton)
        assert not queued and dialog.plan is prior
        page._run_data_editor_dialog.assert_not_called()
        page._storage_scope_ready.assert_called_once_with((path,),write=True,action="edit Image Knowledge",feedback_parent=dialog)
    finally:_close(app,dialog,session)


def test_pending_refresh_close_requires_explicit_discard(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        dialog.require_evidence_refresh("Refresh needs retry")
        monkeypatch.setattr(QMessageBox,"question",lambda *_args,**_kwargs:QMessageBox.No)
        monkeypatch.setattr("qt_app.training_candidate_plan_dialog.question_with_learning",lambda *_args,**_kwargs:QMessageBox.No)
        QTest.mouseClick(dialog.close_button,Qt.LeftButton)
        assert dialog.isVisible() and dialog._refresh_required
        monkeypatch.setattr(QMessageBox,"question",lambda *_args,**_kwargs:QMessageBox.Yes)
        monkeypatch.setattr("qt_app.training_candidate_plan_dialog.question_with_learning",lambda *_args,**_kwargs:QMessageBox.Yes)
        QTest.mouseClick(dialog.close_button,Qt.LeftButton)
        assert not dialog.isVisible() and dialog._discard_refresh_confirmed
    finally:_close(app,dialog,session)


def test_layer_header_activation_selects_finding_without_opening_an_editor(tmp_path,monkeypatch):
    app,page,dialog,session,queued,path,identity=_session(tmp_path,monkeypatch)
    try:
        layer=dialog.tree.topLevelItem(0).child(2)
        dialog.tree.setCurrentItem(layer)
        assert not dialog.selected_finding_summary.isVisible()
        assert not dialog.fix_candidate_button.isEnabled()
        dialog.tree.itemActivated.emit(layer,0)
        assert dialog.tree.currentItem() is layer.child(0)
        assert dialog.selected_finding_summary.isVisible()
        dialog.tree.setCurrentItem(dialog.tree.topLevelItem(0))
        assert not dialog.selected_finding_summary.toPlainText()
        dialog.candidate_search.setText("no matching candidate")
        dialog._filter_candidates()
        assert dialog.tree.topLevelItemCount()==0
        assert not dialog.selected_finding_summary.isVisible()
        assert not dialog.selected_finding_summary.toPlainText()
        assert not queued
        page._run_data_editor_dialog.assert_not_called()
    finally:_close(app,dialog,session)
