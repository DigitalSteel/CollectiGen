"""G103G source definitions; execute only in the integrated root S5.

Real source constructors, fabricated typed results and temporary synthetic data.
No trainer/model/probe/acquisition/export/registration/recovery actor executes.
These fixtures do not establish normal-entry or native/package acceptance.
"""
import importlib
import inspect
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QFileDialog,QMessageBox

from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


ROLES={
    "adapter":("training_adapter_preview_dialog","TrainingAdapterPreviewDialog","training-adapter-review",False),
    "goal":("training_candidate_plan_dialog","TrainingCandidateGoalDialog","training-goal-planning",False),
    "candidate":("training_candidate_plan_dialog","TrainingCandidatePlanDialog","training-candidate-planning",False),
    "configuration":("training_candidate_plan_dialog","TrainingConfigurationDialog","training-configuration",True),
    "execution-setup":("training_execution_setup_dialog","TrainingExecutionSetupDialog","training-execution-preparation",False),
    "experiments":("training_experiments_dialog","TrainingExperimentsDialog","training-experiments",False),
    "package-comparison":("training_package_dialog","TrainingPackageComparisonDialog","training-package-comparison",True),
    "package-destination":("training_package_dialog","TrainingPackageDestinationDialog","training-package-destination",True),
    "package-plan":("training_package_dialog","TrainingPackagePlanDialog","training-package-plan",True),
    "package-result":("training_package_dialog","TrainingPackageResultDialog","training-package-result",True),
    "package-reference":("training_package_dialog","TrainingPackageResultDialog","training-package-result",True),
    "recovery-finder":("training_page","TrainingRecoveryFinderDialog","training-package-recovery-finder",True),
    "run":("training_run_dialog","TrainingRunDialog","training-run-review",False),
    "software":("training_setup_dialog","TrainingSetupDialog","training-software-setup",False),
    "resources":("training_setup_resources_dialog","TrainingSetupResourcesDialog","training-saved-resources",False),
    "txt-destination":("training_txt_export_dialog","TrainingTXTExportDestinationDialog","training-txt-destination",True),
    "txt-plan":("training_txt_export_dialog","TrainingTXTExportPlanDialog","training-txt-export-plan",True),
    "registration":("training_workflow_controller","_RegistrationReview","training-lora-registration",False),
}


def candidate_plan(tmp_path):
    # Reuse a pure preview recipe over one newly generated synthetic image and
    # its own temporary Knowledge. This never builds/publishes a package.
    from test_training_package_ui import _ready_plan
    return _ready_plan(tmp_path)


@pytest.fixture(params=list(ROLES))
def owner(qt_test_scope,tmp_path,monkeypatch,request):
    kind=request.param
    filename,classname,context,modal=ROLES[kind]
    module=importlib.import_module("qt_app."+filename)
    cls=getattr(module,classname)
    calls=[]
    def forbidden(*a,**k):
        calls.append("forbidden")
        pytest.fail("Training/model/file/probe/publication actor reached in reading fixture")
    class ForbiddenService:
        recovery_required=False
        def __getattr__(self,name):return forbidden
    service=ForbiddenService()
    registry=NS(snapshot=forbidden)
    jobs=NS(cancel=forbidden)
    for method in ("getOpenFileName","getSaveFileName","getExistingDirectory"):
        monkeypatch.setattr(QFileDialog,method,forbidden)
    if hasattr(module,"CoordinatedCallTask"):
        monkeypatch.setattr(module,"CoordinatedCallTask",forbidden)
    from core.training_package import TrainingPackageResult,TrainingPackageVerification,TrainingPackageComparison
    manifest={"candidate_plan":{"candidates":[],"goal":{"text":"Synthetic retained goal"}},
              "package_plan":{"items":[]},"training_configuration":{}}
    verification=TrainingPackageVerification(tmp_path/"unopened-package",True,
        package_fingerprint="a"*64,manifest=manifest)
    with monkeypatch.context() as construction:
        # Drop only constructor timers; explicit source handlers remain real.
        construction.setattr(QTimer,"singleShot",lambda *a,**k:None)
        if kind=="resources":construction.setattr(cls,"_start",lambda *a,**k:None)
        if kind=="adapter":
            d=cls(verification,registry,jobs,service=service)
        elif kind=="goal":
            from core import ExportProfileStore
            d=cls(1,ExportProfileStore(tmp_path/"profiles.json"),"explicit",jobs=jobs)
        elif kind in {"candidate","configuration"}:
            plan=candidate_plan(tmp_path)
            d=cls(plan,jobs=jobs)
        elif kind=="execution-setup":
            from test_training_execution_setup_dialog import package
            d=cls(package(),registry,object(),jobs,service=service)
        elif kind=="experiments":
            from test_training_experiments_ui import Index
            d=cls(Index(()),jobs,tmp_path/"drafts.json")
        elif kind=="package-comparison":
            d=cls(TrainingPackageComparison(True,verification,verification))
        elif kind=="package-destination":
            d=cls("Synthetic manual package",initial_parent=tmp_path)
        elif kind=="package-plan":
            from core import TagDatabase
            from core.training_package import TrainingPackageService
            plan=TrainingPackageService(TagDatabase(tmp_path/"tags.json")).preview(
                candidate_plan(tmp_path),tmp_path/"new-package")
            d=cls(plan)
        elif kind in {"package-result","package-reference"}:
            result=TrainingPackageResult("failed",tmp_path/"unopened-package",
                issues=("Synthetic original result; no package operation executed.",))
            if kind=="package-reference":
                result=TrainingPackageResult("completed",verification.destination,verification=verification)
            d=cls(result,reference_inspection=kind=="package-reference")
        elif kind=="recovery-finder":d=cls()
        elif kind=="run":
            from test_training_run_dialog import prepared
            plan,contract=prepared(tmp_path,images=1)
            d=cls(plan,contract,jobs,registry,expected_registry="a"*64,service=service)
        elif kind=="software":
            from test_training_setup_dialog import Profile,OVERVIEW
            controller=NS(supports=lambda action:False,prepare=forbidden,apply=forbidden)
            d=cls(Profile(),jobs,goal_summary="Synthetic SDXL LoRA goal",
                machine_fit_summary="No hardware observation performed.",controller=controller,overview=OVERVIEW)
        elif kind=="resources":
            d=cls(service,{"synthetic":"reference"},tmp_path/"selection.json",jobs)
            d._loaded((None,"a"*64))
        elif kind=="txt-destination":
            from core import ExternalWritePolicy,EXTERNAL_WRITE_BACKUP_ALWAYS,LibraryProfileRegistry
            d=cls(ExternalWritePolicy(EXTERNAL_WRITE_BACKUP_ALWAYS,str(tmp_path/"backups")),LibraryProfileRegistry(()))
        elif kind=="txt-plan":
            from test_training_txt_export_ui import _plan
            plan,_=_plan(tmp_path)
            d=cls(plan)
        elif kind=="registration":
            d=cls(registry,"sha256:"+"a"*64,jobs,None)
            d.revision="a"*64
            d.message.setText("Synthetic registry review: exact original revision.")
            d.register.setEnabled(True)
        else:raise AssertionError(kind)
    qt_test_scope.show(d,size=(min(max(d.width(),820),1500),min(max(d.height(),620),900)))
    results=[]
    d.finished.connect(results.append)
    yield NS(d=d,kind=kind,context=context,modal=modal,results=results,calls=calls,scope=qt_test_scope)
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    for name in ("_timer","_queue_timer"):
        timer=getattr(d,name,None)
        if timer is not None:timer.stop()
    QDialog.done(d,QDialog.Rejected)
    assert not calls


def test_reading_refusal_precedes_owner_intent_and_close(owner):
    d=owner.d
    before=(getattr(d,"action",None),getattr(d,"_closing",None),getattr(d,"_close_requested",None))
    r=Reading(d,"collectigenLearningLibraryOwner")
    d.close()
    assert d.isVisible() and r.isVisible() and not owner.results
    assert before==(getattr(d,"action",None),getattr(d,"_closing",None),getattr(d,"_close_requested",None))
    r.refuse=False
    r.close()
    assert not owner.results
    d.reject()
    assert owner.results==[QDialog.Rejected]


def test_registered_fresh_methods_reach_reading_guard_before_any_operator(owner):
    # The durable source map is mirrored here by class-level handler intent,
    # never loaded from a local authoring artifact at test execution time.
    entries={
        "adapter":["_refresh","_review_images","_prepare_local_training","_select_image"],
        "goal":["_model_guidance","_clear_guidance"],
        "candidate":["_edit_caption_candidate","_activate_candidate_fix","_request_candidate_refresh","_edit_override","_use_recommendation","_apply_overrides","_record_permission_disposition","_configure_handoff","_activate_next_action","_save_draft","_close_requested","_continue_to_package"],
        "configuration":["_choose_local_model","_restore_recommendation","_preview_preset"],
        "execution-setup":["_prepare","_recover","_review","_manual"],
        "experiments":["refresh","_apply_filters","_clear_filters","_prepare_training","_request_page","_open","_save_annotation","_compare","_evaluate","_clone","_guard_unsaved","request_shell_close"],
        "package-destination":["_browse","_accept"],"package-plan":["_build","_recover"],
        "package-result":["_choose"],"package-reference":["_choose"],
        "recovery-finder":["_review_selected"],
        "run":["_start","_recover","_resume","_retry_verification","_export_checkpoint","_register","_plan_generation"],
        "software":["_return_to_preparation","prepare_action","_confirm","_use_candidate","_manual","_choose_existing","_choose_import","_choose_repair","_choose_export"],
        "resources":["_choose","_save"],"txt-destination":["_continue","_configure"],
        "txt-plan":["_export","_restore"],"registration":["_confirm"],
        "package-comparison":["accept"],
    }
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=Counted(owner.d,"collectigenLearningLibraryOwner")
    for name in entries[owner.kind]:
        action=getattr(owner.d,name)
        args=[] if name=="accept" else [None for p in inspect.signature(action).parameters.values()
              if p.default is inspect.Parameter.empty and p.kind in
              {inspect.Parameter.POSITIONAL_ONLY,inspect.Parameter.POSITIONAL_OR_KEYWORD}]
        before=r.attempts
        action(*args)
        assert r.attempts>before,name+" must reach reading refusal rather than an unrelated early exit"
        assert not owner.calls and not owner.results and r.isVisible()
    r.refuse=False
    r.close()
    assert not owner.calls and not owner.results


@pytest.mark.parametrize("owner",["registration"],indirect=True)
def test_registration_reading_cannot_emit_consent_or_replay_it(owner):
    emitted=[]
    owner.d.confirmed.connect(emitted.append)
    r=Reading(owner.d,"collectigenLearningLibraryOwner")
    owner.d._confirm()
    assert not emitted and not owner.results
    r.refuse=False
    r.close()
    assert not emitted
    owner.d._confirm()
    assert emitted==["a"*64] and owner.results==[QDialog.Accepted]
    owner.d._confirm()
    assert emitted==["a"*64]


@pytest.mark.parametrize("owner",["registration"],indirect=True)
def test_changed_registration_revision_during_note_close_never_emits_consent(owner):
    emitted=[]
    owner.d.confirmed.connect(emitted.append)
    class Changed(QDialog):
        def closeEvent(self,event):
            owner.d.revision="b"*64
            event.accept()
    reader=Changed(owner.d)
    reader.setProperty("collectigenLearningLibraryOwner",True)
    reader.show()
    owner.d._confirm()
    assert not emitted and not owner.results and owner.d.isVisible()


@pytest.mark.parametrize("owner",["package-destination"],indirect=True)
def test_folder_picker_return_cannot_adopt_changed_package_choices(owner,monkeypatch,tmp_path):
    before=owner.d.parent_folder.text()
    def changed(*a,**k):
        owner.d.package_name.setText("different-user-choice")
        return str(tmp_path/"unadopted-parent")
    monkeypatch.setattr(QFileDialog,"getExistingDirectory",changed)
    owner.d._browse()
    assert owner.d.parent_folder.text()==before and not owner.results


@pytest.mark.parametrize("owner",["experiments"],indirect=True)
def test_reading_exit_from_annotation_question_is_not_save_or_discard(owner,monkeypatch):
    import qt_app.training_experiments_dialog as module
    proceeded=[]
    monkeypatch.setattr(owner.d,"_annotation_dirty",lambda:True)
    # The shared reading exit returns No; it must not fall through to Save in
    # this Save/Discard/Cancel prompt even though Yes/No prompts use that value.
    monkeypatch.setattr(module,"question_with_learning",lambda *a,**k:QMessageBox.No)
    assert owner.d._guard_unsaved(lambda:proceeded.append("leave")) is False
    assert not proceeded and owner.d._pending_navigation is None
    assert not owner.calls and not owner.results


@pytest.mark.parametrize("owner",["candidate"],indirect=True)
@pytest.mark.parametrize("route",["button","f1"])
def test_unfinished_plan_confirmation_reading_is_not_discard_consent(owner,monkeypatch,route):
    owner.d._refresh_required=True
    opened=[]
    monkeypatch.setattr(owner.d.help_button,"show_help",lambda:opened.append(owner.context))
    def read_instead(prompt):
        owner.scope.show(prompt)
        if route=="button":
            button=next(b for b in prompt.buttons() if b.text().replace("&","")=="Read Guide…")
            QTest.mouseClick(button,Qt.LeftButton)
        else:
            prompt.activateWindow()
            prompt.defaultButton().setFocus()
            wait_for(prompt.defaultButton().hasFocus)
            QTest.keyClick(prompt.defaultButton(),Qt.Key_F1)
        return QDialog.Rejected
    monkeypatch.setattr(QMessageBox,"exec",read_instead)
    owner.d.reject()
    assert opened==[owner.context] and not owner.results
    assert owner.d._refresh_required and not owner.d._discard_refresh_confirmed
    owner.d._refresh_required=False  # Fixture cleanup only, no acceptance claim.


def test_failed_note_save_then_readback_and_deliberate_return(owner,library,monkeypatch):
    o=owner
    guide,lib=read(o.d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+o.context+" independent reading note"
    QTest.keyClicks(lib.note,note)
    monkeypatch.setattr(QMessageBox,"warning",lambda *a,**k:QMessageBox.Cancel)
    save=library[0].save_note
    def fail(*a,**k):raise OSError("Synthetic note store failure")
    monkeypatch.setattr(library[0],"save_note",fail)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None)
    o.d.reject()
    assert lib._note_dirty() and not o.results and o.d.isVisible()
    monkeypatch.setattr(library[0],"save_note",save)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note(lib._current.topic.topic_id)==note
    lib.close()
    guide.close()
    assert not o.results
    o.d.reject()
    assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_training_owner_exact_f1_entire_guide_and_return(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.kind
    capture(o.d,group,"01_synthetic_source_owner")
    o.d.activateWindow()
    o.d.help_button.setFocus()
    wait_for(o.d.help_button.hasFocus)
    QTest.keyClick(o.d.help_button,Qt.Key_F1)
    wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
    assert o.d.help_button._help_dialog.windowModality()==(Qt.WindowModal if o.modal else Qt.NonModal)
    o.d.help_button._help_dialog.close()
    guide,lib=read(o.d,library)
    assert lib._context==o.context
    article=("training-goal-plan" if o.kind in {"adapter","goal","candidate","configuration"}
             else "training-manual-package" if o.kind.startswith("package-") or o.kind=="recovery-finder"
             else "training-local-setup" if o.kind in {"software","resources","execution-setup"}
             else "training-txt-export" if o.kind.startswith("txt-")
             else "training-run-and-recovery" if o.kind=="run"
             else "training-experiment-history" if o.kind=="experiments"
             else "training-result-registration")
    assert lib._current.topic.topic_id=="learning:"+article
    # One full-body capture per immutable article/theme; every owner still
    # exercises its own actual F1, exact context and article join/return.
    if o.kind in {"candidate","package-plan","software","txt-plan","run","experiments","registration"}:
        scroll(lib._reader.guide,lib._reader,group,"02_entire_applicable_guide")
    else:capture(lib._reader,group,"02_applicable_article_join")
    lib._reader.close()
    lib.close()
    guide.close()
    assert not o.results
    o.d.reject()
    assert o.results==[QDialog.Rejected]
