"""G103H definitions for the single integrated S5.

Real source constructors with unqualified fabricated temporal metadata and no
media bytes. Decoder, runtime, model, transfer, finishing and pack actors are
forbidden. No real Local Only material or retained fixture is used.
"""
import importlib
import inspect
from copy import deepcopy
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
    "pack":("video_dependency_pack_dialog","VideoDependencyPackDialog","video-resource-preparation"),
    "finishing":("video_finishing_dialog","VideoFinishingDialog","video-finishing"),
    "generation":("video_generation_dialog","VideoGenerationDialog","video-generation-workspace"),
    "transfer":("video_ingest_dialog","VideoIngestDialog","video-review-transfer"),
    "browser":("video_ingest_dialog","VideoIngestDialog","video-review-transfer"),
    "preview":("video_preview_dialog","VideoPreviewDialog","video-review-preview"),
    "runtime":("video_runtime_preparation_dialog","VideoRuntimePreparationDialog","video-resource-runtime"),
}


def temporal_asset():
    from core.video_generation import Rational,TemporalTiming,VideoSourceAsset
    timing=TemporalTiming(Rational(1,24),0,4,Rational(24,1),Rational(24,1),4,(0,1,2,3))
    return VideoSourceAsset("video:synthetic-guidance","a"*64,100,"1",timing,
        {},{"width":64,"height":64},"synthetic-unqualified")


@pytest.fixture(params=list(ROLES))
def owner(qt_test_scope,tmp_path,monkeypatch,request):
    kind=request.param
    filename,classname,context=ROLES[kind]
    module=importlib.import_module("qt_app."+filename)
    cls=getattr(module,classname)
    calls=[]
    cancels=[]
    def forbidden(*a,**k):
        calls.append("forbidden")
        pytest.fail("Decoder/runtime/model/media/transfer/pack actor reached in reading fixture")
    class ForbiddenService:
        def __getattr__(self,name):return forbidden
    service=ForbiddenService()
    jobs=NS(cancel=lambda job_id:cancels.append(job_id))
    registry=NS(snapshot=lambda:({"resources":{}},"synthetic-registry"))
    from core.library_profiles import LibraryProfileRegistry
    settings=NS(external_write_backup_mode="off",external_write_backup_directory="",
                library_registry=lambda:LibraryProfileRegistry())
    for method in ("getOpenFileName","getSaveFileName","getExistingDirectory"):
        monkeypatch.setattr(QFileDialog,method,forbidden)
    if hasattr(module,"CoordinatedCallTask"):monkeypatch.setattr(module,"CoordinatedCallTask",forbidden)
    if hasattr(module,"VideoExecutionService"):monkeypatch.setattr(module,"VideoExecutionService",lambda *a,**k:service)
    with monkeypatch.context() as construction:
        construction.setattr(QTimer,"singleShot",lambda *a,**k:None)
        if kind=="generation":construction.setattr(cls,"_apply_local_setup",lambda self:None)
        if kind=="pack":d=cls(jobs,settings,service=service,selection_builder=forbidden)
        elif kind=="finishing":
            # Pure typed request and temporal metadata; no video file exists.
            from core.video_generation import Rational,VideoGenerationRequest
            req=VideoGenerationRequest(task="t2v",model_resource_id="sha256:"+"a"*64,
                positive_prompt="synthetic",negative_prompt="",goal="Source guidance",
                motion="none",camera="still",width=64,height=64,frame_count=4,fps=Rational(24,1),seed=1)
            d=cls(jobs,tmp_path/"unopened.mp4",temporal_asset(),req,
                allowed_root=tmp_path,storage_root=tmp_path,verified_source=forbidden,settings=settings)
        elif kind=="generation":
            d=cls(jobs,registry,settings,tmp_path,adapter_factory=forbidden,verify_output=forbidden)
        elif kind in {"transfer","browser"}:
            state=NS(jobs=jobs,begin_long_operation=forbidden,finish_long_operation=forbidden)
            d=cls(state,tmp_path,service=service if kind=="transfer" else None,
                receipt_path=tmp_path/"unopened-receipt.json" if kind=="transfer" else None,
                source_path=tmp_path/"unopened.mp4" if kind=="transfer" else None)
        elif kind=="preview":
            d=cls(tmp_path/"unopened.mp4",temporal_asset(),allowed_root=tmp_path,
                frame_source=forbidden,settings=settings)
        else:
            from test_video_runtime_preparation_ui import config
            d=cls(jobs,registry,settings,config=config(tmp_path),storage_root=tmp_path,
                service_factory=forbidden)
    for timer in d.findChildren(QTimer):
        if timer.parent() is d:timer.stop()
    qt_test_scope.show(d,size=(min(max(d.width(),820),1500),min(max(d.height(),620),900)))
    results=[]
    if kind=="generation":d.workspace_closed.connect(lambda:results.append(QDialog.Rejected))
    else:d.finished.connect(results.append)
    yield NS(d=d,kind=kind,context=context,results=results,calls=calls,cancels=cancels,
             service=service,scope=qt_test_scope)
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    for timer in d.findChildren(QTimer):
        if timer.parent() is d:timer.stop()
    if kind=="preview" and not d._finished_close:d._finish_close()
    elif not results:QDialog.done(d,QDialog.Rejected)
    assert not calls


def assert_returned(o):
    wait_for(lambda:o.results==[QDialog.Rejected])
    assert not o.d.isVisible()


def test_close_refusal_precedes_hide_shutdown_or_retirement(owner):
    d=owner.d
    fields=("_closing","_closed","_shutdown_requested","_finished_close")
    before=tuple(getattr(d,name,None) for name in fields)
    r=Reading(d,"collectigenLearningLibraryOwner")
    d.close()
    assert d.isVisible() and r.isVisible() and not owner.results
    assert before==tuple(getattr(d,name,None) for name in fields)
    r.refuse=False
    r.close()
    assert not owner.results
    d.reject()
    assert_returned(owner)


def test_fresh_actions_reach_reading_guard_before_any_actor(owner):
    methods={
        "pack":["choose_selection","load_selection_file","build_runtime_selection","choose_destination_parent","preview_pack","publish_pack","verify_pack","recover_pack"],
        "finishing":["load_saved_finishes","preview_clip","extract_frame","trim_clip","_emit_frame","send_frame_to_ingest","send_trim_to_ingest"],
        "generation":["preview_video_output_plan","_browse_runtime","save_local_setup","reload_local_setup","choose_source","attach_source","choose_model","preview_setup","prepare_model_storage","recover_model_storage","start_runtime","prepare_video","submit_video","recover_job","preview_video","finish_video","send_to_ingest","_guard_draft_loss","save_draft","load_draft","new_draft","close_workspace","open_dependency_pack","_choose_draft_to_load"],
        "transfer":["load_page","_play","preview_transfer","_copy"],
        "browser":["load_page","_play","preview_transfer","_copy"],
        "preview":["seek_to_index","toggle_playback"],
        "runtime":["preview","prepare","read_status","_mutate_retained","use_prepared"],
    }
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    reader=Counted(owner.d,"collectigenLearningLibraryOwner")
    for name in methods[owner.kind]:
        method=getattr(owner.d,name)
        args=[None for p in inspect.signature(method).parameters.values()
              if p.default is inspect.Parameter.empty and p.kind in
              {inspect.Parameter.POSITIONAL_ONLY,inspect.Parameter.POSITIONAL_OR_KEYWORD}]
        before=reader.attempts
        method(*args)
        assert reader.attempts>before,name+" must reach reading refusal, not another early exit"
        assert not owner.calls and not owner.results and reader.isVisible()
    reader.refuse=False
    reader.close()
    assert not owner.calls and not owner.results


@pytest.mark.parametrize("owner",["runtime"],indirect=True)
def test_verified_prepared_selection_is_retained_without_rechecking_on_return(owner,monkeypatch):
    d=owner.d
    status=NS(state="synthetic-prepared")
    lifecycle=object()
    config=deepcopy(d.config)
    d._lifecycle,d._status,d._display_config=lifecycle,status,config
    d._pending_prepared=(lifecycle,status,deepcopy(config),d.retained_locator)
    monkeypatch.setattr(d,"_run",lambda *a,**k:pytest.fail("Completed verification replayed"))
    r=Reading(d,"collectigenLearningLibraryOwner")
    d._finish_prepared_selection()
    assert d._pending_prepared is not None and not owner.results
    assert d.selected_config is None and d.selected_status is None
    r.refuse=False
    r.close()
    assert not owner.results
    d.use_prepared()
    assert owner.results==[QDialog.Accepted] and d.selected_config==config
    d.use_prepared()
    assert owner.results==[QDialog.Accepted]


@pytest.mark.parametrize("owner",["runtime"],indirect=True)
def test_changed_prepared_status_cannot_inherit_verification(owner):
    d=owner.d
    old=NS(state="synthetic-prepared")
    d._lifecycle=object()
    d._status=NS(state="synthetic-changed")
    d._display_config=deepcopy(d.config)
    d._pending_prepared=(d._lifecycle,old,deepcopy(d.config),d.retained_locator)
    d._finish_prepared_selection()
    assert d._pending_prepared is None and not owner.results and d.selected_config is None


@pytest.mark.parametrize("owner",["transfer"],indirect=True)
def test_original_transfer_result_can_enter_browser_mode_without_stale_guide_hold(owner,monkeypatch,tmp_path):
    d=owner.d
    d._plan=NS(synthetic=True)
    d.copy_button.setEnabled(True)
    monkeypatch.setattr(QTimer,"singleShot",lambda *a,**k:None)
    def returned(label,operation,complete,**kwargs):
        # Never call operation: this is only the original callback's UI mode
        # transition, not a transfer/write/receipt verification result.
        complete(NS(status="transferred",message="Synthetic original return",
                    issues=(),destination=tmp_path/"unopened-destination.mp4"))
    monkeypatch.setattr(d,"_run",returned)
    d._copy()
    assert d.service is None and d._instruction_source()==d._instruction_origin
    assert d._instruction_allowed() and not owner.calls and not owner.results


@pytest.mark.parametrize("owner",["generation","runtime"],indirect=True)
@pytest.mark.parametrize("route",["button","f1"])
def test_custom_consent_reading_is_neither_save_discard_nor_runtime_consent(owner,monkeypatch,route):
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
    if owner.kind=="generation":
        monkeypatch.setattr(owner.d,"_draft_dirty",lambda:True)
        assert owner.d._confirm_draft_loss_choice()=="cancel"
    else:assert owner.d._confirm("Synthetic preparation","No operation executes.") is False
    assert opened==[owner.context] and not owner.results and not owner.calls


def test_source_change_during_note_close_never_retires_another_owner(owner):
    attr={"pack":"service","finishing":"asset","generation":"settings",
          "transfer":"state","browser":"state","preview":"asset","runtime":"registry"}[owner.kind]
    original=getattr(owner.d,attr)
    class Changed(QDialog):
        def closeEvent(self,event):
            setattr(owner.d,attr,object())
            event.accept()
    reader=Changed(owner.d)
    reader.setProperty("collectigenLearningLibraryOwner",True)
    reader.show()
    owner.d.reject()
    assert owner.d.isVisible() and not owner.results
    setattr(owner.d,attr,original)


@pytest.mark.parametrize("owner",["pack","finishing","generation","transfer","runtime"],indirect=True)
def test_existing_cancel_remains_available_while_reading_refuses_close(owner):
    d=owner.d
    task=NS(job_id="synthetic-job",cancel=lambda:owner.cancels.append("synthetic-job"))
    d._task=task
    if owner.kind=="generation":d._task_cancelable=True
    r=Reading(d,"collectigenLearningLibraryOwner")
    action={"pack":getattr(d,"cancel_background_work",None),"finishing":getattr(d,"cancel_work",None),
            "generation":getattr(d,"cancel_current_step",None),"transfer":getattr(d,"_cancel",None),
            "runtime":getattr(d,"cancel_work",None)}[owner.kind]
    action()
    if owner.kind=="runtime":
        assert d._cancel.is_set() and not owner.cancels
    else:
        assert owner.cancels==["synthetic-job"]
    assert not owner.results and r.isVisible()
    r.refuse=False
    r.close()
    d._task=None  # Fake producer returned; no native work was created.


@pytest.mark.parametrize("owner",["preview"],indirect=True)
def test_playback_pause_is_not_blocked_by_unsaved_reading(owner):
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=Counted(owner.d,"collectigenLearningLibraryOwner")
    owner.d._playing=True
    owner.d.toggle_playback()
    assert not owner.d._playing and r.attempts==0 and r.isVisible()
    assert not owner.calls and not owner.results
    r.refuse=False
    r.close()


@pytest.mark.parametrize("owner",["runtime"],indirect=True)
def test_owned_stop_can_reach_its_consent_without_discarding_reading(owner,monkeypatch):
    class Status:
        state="submitted"
        def __getattr__(self,name):return ()
    prompts=[]
    owner.d._status=Status()
    monkeypatch.setattr(owner.d,"_confirm",lambda title,text:prompts.append(title) or False)
    r=Reading(owner.d,"collectigenLearningLibraryOwner")
    owner.d.stop_owned_runtime()
    assert prompts==["Stop Owned Runtime?"] and r.isVisible()
    assert not owner.calls and not owner.results  # Consent declined; no stop actor.
    r.refuse=False
    r.close()


def test_failed_note_save_then_readback_and_deliberate_return(owner,library,monkeypatch):
    o=owner
    guide,lib=read(o.d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+o.context+" independent note"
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
    assert_returned(o)


@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_video_owner_exact_f1_article_and_return(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.kind
    capture(o.d,group,"01_source_owner_no_media_or_runtime")
    o.d.activateWindow()
    o.d.help_button.setFocus()
    wait_for(o.d.help_button.hasFocus)
    QTest.keyClick(o.d.help_button,Qt.Key_F1)
    wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
    assert o.d.help_button._help_dialog.windowModality()==Qt.NonModal
    o.d.help_button._help_dialog.close()
    guide,lib=read(o.d,library)
    article=("video-resources-and-packs" if o.kind in {"pack","runtime"}
             else "video-review-and-transfer" if o.kind in {"preview","transfer","browser"}
             else "video-finishing-workflow" if o.kind=="finishing" else "video-generation-workflow")
    assert lib._context==o.context and lib._current.topic.topic_id=="learning:"+article
    if o.kind in {"pack","transfer","finishing","generation"}:
        scroll(lib._reader.guide,lib._reader,group,"02_entire_applicable_guide")
    else:capture(lib._reader,group,"02_applicable_article_join")
    lib._reader.close()
    lib.close()
    guide.close()
    assert not o.results
    o.d.reject()
    assert_returned(o)
