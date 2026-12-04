from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image
import pytest

from core import (
    ExternalWriteDecision,ImageRecord,LibraryImageIdentity,TagDatabase,
    TrainingCandidateSelectionService,TrainingGoal,TrainingPackageService,
    TrainingPermissionDisposition,
)


def _app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _ready_plan(tmp_path: Path):
    image=tmp_path/"library"/"sample.png"
    image.parent.mkdir(parents=True)
    Image.new("RGBA",(768,896),(40,80,120,220)).save(image)
    record=ImageRecord(image)
    record.annotation.sdxl_tags=["hero","portrait"]
    record.modified=True; record.save_sidecar(force=True)
    service=TrainingCandidateSelectionService(TagDatabase(tmp_path/"tags.json"))
    plan=service.plan(
        (image,),TrainingGoal(
            "Teach hero",kind="character",base_model_id="sha256:"+"a"*64,
        ),identities={image:LibraryImageIdentity("personal",image.name)},
    )
    return service.apply_permission_disposition(
        plan,TrainingPermissionDisposition(
            "proceed","Reviewed this exact synthetic scope.",True,
        ),
    )


def test_reference_inspection_pages_all_frozen_candidates_and_large_details(monkeypatch, tmp_path):
    from copy import deepcopy
    from dataclasses import replace
    from tests.test_model_training_reference import reference_fixture
    from qt_app.training_package_dialog import TrainingPackageResultDialog
    app = _app(monkeypatch)
    _, _, result, _ = reference_fixture(tmp_path)
    manifest = deepcopy(result.verification.manifest)
    candidate = manifest["candidate_plan"]["candidates"][0]
    manifest["candidate_plan"]["candidates"] = [dict(candidate, stable_id=f"synthetic-{i}",
        caption="x" * 20000 + "Exact tail") for i in range(101)]
    verification = replace(result.verification, manifest=manifest)
    dialog = TrainingPackageResultDialog(replace(result, verification=verification), reference_inspection=True)
    try:
        dialog.show(); app.processEvents()
        assert dialog.reference_rows.topLevelItemCount() == 50
        chunks = [dialog.reference_details.toPlainText()]
        while dialog.reference_text_next.isEnabled():
            dialog.reference_text_next.click(); chunks.append(dialog.reference_details.toPlainText())
        assert "Exact tail" in "".join(chunks)
        dialog.reference_next.click(); dialog.reference_next.click()
        assert dialog.reference_rows.topLevelItemCount() == 1
        assert dialog.reference_rows.topLevelItem(0).text(0) == "synthetic-100"
        assert not dialog.reference_next.isEnabled()
        assert dialog.action == "" and not hasattr(dialog, "trainer_preview_button")
    finally:
        dialog.close(); app.processEvents()


def test_destination_dialog_requires_existing_parent_and_safe_new_name(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_package_dialog import TrainingPackageDestinationDialog

    dialog=TrainingPackageDestinationDialog("Hero LoRA")
    try:
        dialog.show(); app.processEvents()
        assert dialog.package_name.text()=="Hero-LoRA-training-package"
        assert not dialog.preview_button.isEnabled()
        dialog.parent_folder.setText(str(tmp_path))
        app.processEvents()
        assert dialog.preview_button.isEnabled()
        assert dialog.destination==tmp_path/"Hero-LoRA-training-package"
        dialog.package_name.setText("../unsafe")
        app.processEvents()
        assert not dialog.preview_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_package_plan_dialog_exposes_exact_contents_and_privacy_gate(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from qt_app.training_package_dialog import TrainingPackagePlanDialog

    candidate_plan=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    decision=ExternalWriteDecision.from_values(
        backup_enabled=False,privacy_confirmation_required=True,
        privacy_message="Synthetic Local Only crossing",
    )
    plan=TrainingPackageService(TagDatabase(tmp_path/"tags.json")).preview(
        candidate_plan,parent/"hero-package",decision=decision,
    )
    dialog=TrainingPackagePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert not dialog.build_button.isEnabled()
        assert not dialog.recover_button.isVisible()
        assert dialog.tree.accessibleName()=="Exact training package contents"
        assert dialog.tree.topLevelItemCount()>=6
        assert plan.items[0].image_path in dialog.tree.topLevelItem(0).text(2)
        assert str(tmp_path) not in dialog.manifest_preview.toPlainText()
        labels=" ".join(
            label.text().casefold() for label in dialog.findChildren(QLabel)
        )
        assert "target crop and bucket" in labels
        dialog.privacy_confirmation.setChecked(True)
        app.processEvents()
        assert dialog.build_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()


def test_candidate_plan_exposes_package_handoff_only_when_gate_is_ready(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_candidate_plan_dialog import TrainingCandidatePlanDialog

    plan=_ready_plan(tmp_path)
    dialog=TrainingCandidatePlanDialog(plan)
    try:
        dialog.show(); app.processEvents()
        assert dialog.package_button.isEnabled()
        requested=[]
        dialog.package_requested.connect(lambda:requested.append(dialog.plan))
        dialog._continue_to_package()
        assert requested==[plan] and dialog.isVisible()
        assert dialog.action!="package"
        assert dialog.plan is plan
    finally:
        dialog.close(); app.processEvents()


def test_package_preview_busy_or_shutdown_starts_nothing(monkeypatch,tmp_path):
    import qt_app.dataset_page as dataset_module
    plan=_ready_plan(tmp_path)
    fake=SimpleNamespace(_shutdown_requested=False,
        state=SimpleNamespace(begin_long_operation=Mock(return_value=(False,"Synthetic active work"))),
        _notify_background_work_finished=Mock())
    notice=Mock()
    monkeypatch.setattr(dataset_module,"show_operation_in_progress",notice)
    assert dataset_module.DatasetPage._start_training_package_preview(fake,plan,tmp_path/"output") is False
    assert "Finish the active operation" in fake._training_package_start_error
    notice.assert_called_once()
    fake.state.begin_long_operation.reset_mock()
    fake._shutdown_requested=True
    assert dataset_module.DatasetPage._start_training_package_preview(fake,plan,tmp_path/"output") is False
    fake.state.begin_long_operation.assert_not_called()


def test_package_plan_blocks_new_build_while_recovery_is_pending(
    monkeypatch,tmp_path,
):
    app=_app(monkeypatch)
    from qt_app.training_package_dialog import TrainingPackagePlanDialog

    candidate_plan=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    plan=TrainingPackageService(TagDatabase(tmp_path/"tags.json")).preview(
        candidate_plan,parent/"hero-package",
    )
    receipt=parent/f".hero-package.collectigen-{'a'*32}.recovery.json"
    dialog=TrainingPackagePlanDialog(plan,recovery_receipt=receipt)
    try:
        dialog.show(); app.processEvents()
        assert dialog.recover_button.isVisible()
        assert dialog.recover_button.property("primary") is True
        assert dialog.build_button.isHidden()
        assert not dialog.build_button.isEnabled()
        dialog._recover()
        assert dialog.action=="recover"
    finally:
        dialog.close(); app.processEvents()


def test_result_dialog_never_implies_training_ran(monkeypatch,tmp_path):
    app=_app(monkeypatch)
    from PySide6.QtWidgets import QLabel
    from core.training_package import TrainingPackageResult
    from qt_app.training_package_dialog import TrainingPackageResultDialog

    candidate_plan=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(candidate_plan,parent/"hero-package")
    result=service.apply(plan,plan.decision.execution())
    dialog=TrainingPackageResultDialog(result)
    try:
        dialog.show(); app.processEvents()
        text=" ".join(label.text() for label in dialog.findChildren(QLabel) if label.isVisible())
        assert "Package created and verified" in text
        assert "No trainer or model was installed" in text
        assert "Review Trainer Settings" in text
        assert result.verification.package_fingerprint not in text
        assert not dialog.details_panel.isVisible()
        dialog.details_button.click(); app.processEvents()
        assert dialog.details_panel.isVisible()
        text=" ".join(label.text() for label in dialog.findChildren(QLabel) if label.isVisible())
        assert result.verification.package_fingerprint in text
        assert "tokenizer" in text
        dialog.details_button.click(); app.processEvents()
        assert not dialog.details_panel.isVisible()
        assert dialog.verify_button.isEnabled()
        assert dialog.compare_button.isEnabled()
        assert not dialog.recover_button.isVisible()
    finally:
        dialog.close(); app.processEvents()

    receipt=tmp_path/"exact-recovery.json"
    interrupted=TrainingPackageResult(
        "recovery_required",parent/"pending-package",recovery_receipt=receipt,
        issues=("Publication interrupted.",),
    )
    dialog=TrainingPackageResultDialog(interrupted)
    try:
        dialog.show(); app.processEvents()
        text=" ".join(label.text() for label in dialog.findChildren(QLabel) if label.isVisible())
        assert "Review this recovery receipt again" in text
        assert dialog.recover_button.text()=="Review Recovery Again"
        assert dialog.recover_button.isVisible()
        assert str(receipt) not in text
        dialog.details_button.click(); app.processEvents()
        text=" ".join(label.text() for label in dialog.findChildren(QLabel) if label.isVisible())
        assert str(receipt) in text
        assert "Publication interrupted." in text
        assert dialog.recover_button.isVisible()
        assert not dialog.trainer_preview_button.isEnabled()
    finally:
        dialog.close(); app.processEvents()

    rollback=TrainingPackageResult(
        "recovery_required",parent/"pending-rollback",recovery_receipt=receipt,
        issues=("Incomplete marker-owned staging can be rolled back.",),
        recovery_phase="staging",
    )
    dialog=TrainingPackageResultDialog(rollback,candidate_plan_available=False)
    try:
        dialog.show(); app.processEvents()
        assert dialog.recover_button.isVisible() and dialog.recover_button.isEnabled()
        assert dialog.recover_button.text()=="Remove Incomplete Staging"
        assert not dialog.saved_drafts_button.isVisible()
        assert "Source images and Image Knowledge stay unchanged" in dialog.guidance.text()
        assert "no package will be published" in dialog.guidance.text()
        dialog.recover_button.click()
        assert dialog.action=="recover"
    finally:
        dialog.close(); app.processEvents()


def test_dataset_package_preview_rechecks_policy_before_apply(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    candidate_plan=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(candidate_plan,parent/"hero-package")

    class Dialog:
        action="build"
        privacy_confirmed=True

        def __init__(self,*_args,**_kwargs):
            pass

        @staticmethod
        def exec():
            return dataset_module.QDialog.Accepted

    monkeypatch.setattr(dataset_module,"TrainingPackagePlanDialog",Dialog)
    start=Mock()
    fake=SimpleNamespace(
        _finish_training_package_task=Mock(),_training_package_plan=None,
        _shutdown_requested=False,_training_package_service=service,
        _training_package_write_decision=Mock(return_value=(plan.decision,())),
        _start_training_package_apply=start,header=Mock(),
        _notify_background_work_finished=Mock(),
    )

    dataset_module.DatasetPage._training_package_preview_complete(fake,plan)

    start.assert_called_once()
    assert start.call_args.args[0] is plan
    execution=start.call_args.args[1]
    assert execution.decision_fingerprint==plan.decision.fingerprint()
    assert execution.privacy_confirmed


def test_package_return_pins_selected_receipt_instead_of_latest_sibling(
    monkeypatch,tmp_path,
):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    candidate_plan=_ready_plan(tmp_path)
    parent=tmp_path/"exports"; parent.mkdir()
    service=TrainingPackageService(TagDatabase(tmp_path/"tags.json"))
    plan=service.preview(candidate_plan,parent/"hero-package")
    selected=parent/"selected.recovery.json"
    later=parent/"later.recovery.json"
    monkeypatch.setattr(service,"recovery_receipts",lambda *_a,**_k:(selected,later))
    seen=[]

    class Dialog:
        action=""
        def __init__(self,_plan,_parent,*,recovery_receipt):
            seen.append(recovery_receipt)
        def exec(self):
            return 0

    monkeypatch.setattr(dataset_module,"TrainingPackagePlanDialog",Dialog)
    fake=SimpleNamespace(
        _finish_training_package_task=Mock(),_training_package_plan=None,
        _training_package_recovery_return=(selected,plan.destination,plan.candidate_manifest),
        _shutdown_requested=False,_training_package_service=service,
        header=Mock(),_notify_background_work_finished=Mock(),
    )
    dataset_module.DatasetPage._training_package_preview_complete(fake,plan)
    assert seen==[selected]
    assert fake._training_package_recovery_return[0]==selected

    fake._training_package_recovery_return=(parent/"missing.recovery.json",plan.destination,plan.candidate_manifest)
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)
    dataset_module.DatasetPage._training_package_preview_complete(fake,plan)
    assert seen==[selected]
    assert fake._training_package_recovery_return is None
    notice.assert_called_once()
    notice.reset_mock()
    dataset_module.DatasetPage._training_package_preview_complete(fake,plan)
    assert seen==[selected]
    assert "Review the interrupted package first" in notice.call_args.args[1]


def test_changed_rebuilt_plan_holds_recovery_before_destination_review(monkeypatch,tmp_path):
    _app(monkeypatch)
    import qt_app.dataset_page as dataset_module

    candidate_plan=_ready_plan(tmp_path)
    staged=dict(candidate_plan.to_manifest_dict())
    staged["plan_fingerprint"]="0"*64
    fake=SimpleNamespace(
        _training_package_recovery_return=(
            tmp_path/"held.recovery.json",tmp_path/"exports"/"package",staged,
        ),
        header=Mock(),_notify_background_work_finished=Mock(),
    )
    monkeypatch.setattr(
        dataset_module,"TrainingPackageDestinationDialog",
        lambda *_a,**_k: pytest.fail("Changed plan opened destination review"),
    )
    notice=Mock()
    monkeypatch.setattr(dataset_module.QMessageBox,"information",notice)
    dataset_module.DatasetPage._choose_training_package_destination(fake,candidate_plan)
    assert fake._training_package_recovery_return is None
    assert "differs" in fake.header.set_status.call_args.args[0]
    fake._notify_background_work_finished.assert_called_once()
    notice.assert_called_once()


def test_cancelled_read_only_package_preview_discards_late_result_and_failure(monkeypatch):
    from qt_app import dataset_page as dataset_module
    from qt_app.workers import CancelableProgressCallTask

    task=CancelableProgressCallTask(lambda _progress,_cancelled: None)
    task.cancel()
    dialog=Mock()
    warning=Mock()
    monkeypatch.setattr(dataset_module,"TrainingPackagePlanDialog",dialog)
    monkeypatch.setattr(dataset_module.QMessageBox,"warning",warning)
    for delivery in ("complete","failed"):
        page=SimpleNamespace(
            _training_package_task=task,_training_package_stage="preview",
            _training_package_plan=object(),_finish_training_package_task=Mock(),
            header=Mock(),_notify_background_work_finished=Mock(),
        )
        if delivery=="complete":
            dataset_module.DatasetPage._training_package_preview_complete(
                page,SimpleNamespace(cancelled=False),
            )
        else:
            dataset_module.DatasetPage._training_package_failed(
                page,"Collection source check cancelled.",
            )
        page._finish_training_package_task.assert_called_once_with()
        assert page._training_package_plan is None
        assert "preview cancelled safely" in page.header.set_status.call_args.args[0]
        page._notify_background_work_finished.assert_called_once_with()
    dialog.assert_not_called()
    warning.assert_not_called()


def test_late_cancel_discards_read_only_package_result_but_not_apply_receipt(monkeypatch,tmp_path):
    from qt_app import dataset_page as dataset_module
    from qt_app.workers import CancelableProgressCallTask

    task=CancelableProgressCallTask(lambda _progress,_cancelled: None)
    task.cancel()
    shown=[]
    monkeypatch.setattr(
        dataset_module,"TrainingPackageResultDialog",
        lambda result,_parent,**_kwargs: shown.append(result) or SimpleNamespace(action="",exec=Mock()),
    )
    result=SimpleNamespace(
        status="recovery_required",verification=None,
        destination=tmp_path/"package",recovery_receipt=tmp_path/"recovery.json",
    )
    for stage in ("verify","recovery_preview","apply"):
        page=SimpleNamespace(
            _training_package_task=task,_training_package_stage=stage,
            _finish_training_package_task=Mock(),_shutdown_requested=False,
            header=Mock(),_notify_background_work_finished=Mock(),
        )
        dataset_module.DatasetPage._training_package_result_complete(page,result)
        page._finish_training_package_task.assert_called_once_with()
        page._notify_background_work_finished.assert_called_once_with()
        assert len(shown)==(1 if stage=="apply" else 0)
    assert shown==[result]
