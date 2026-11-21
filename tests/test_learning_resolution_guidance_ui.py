"""G103E source definitions; execute with the integrated root S5 only.

Empty image scopes, temporary settings/registry/notes and fake actors. No image
read/resize, acquisition, runtime probe, actual reset or recovery execution.
"""
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox

from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture(params=["inspection","resize","settings","models"])
def owner(qt_test_scope,tmp_path,monkeypatch,request):
    from core.model_resource_registry import ModelResourceRegistry
    from qt_app import resolution_dialog as resolution
    from qt_app import resolution_models_dialog as models
    calls=[]
    def forbidden(*a,**k):
        calls.append("forbidden")
        pytest.fail("Native/image/model operation is outside this reading fixture")
    jobs=NS(prepare_ai_exclusive_work=forbidden)
    registry=ModelResourceRegistry(tmp_path/"explicit-model-registry.json")
    for name in ("preview_upscaler","install_upscaler","verify_upscaler"):
        monkeypatch.setattr(models,name,forbidden)
    monkeypatch.setattr(models,"UPSCALERS",())
    monkeypatch.setattr(models,"CoordinatedCallTask",forbidden)
    monkeypatch.setattr(resolution,"CoordinatedCallTask",forbidden)
    monkeypatch.setattr(resolution,"execute_resize_batch",forbidden)
    if request.param=="models":
        d=models.UpscalerModelsDialog(registry,jobs)
        context="upscaler-models"
    else:
        d=resolution.ResolutionDialog(jobs,(),purpose=request.param,
            settings_file=tmp_path/"resolution.json",model_registry=registry,
            guard=forbidden,inspection_guard=forbidden)
        context="resolution-workflow"
    qt_test_scope.show(d,size=(min(max(d.width(),820),1500),min(max(d.height(),620),900)))
    results=[]
    d.finished.connect(results.append)
    yield NS(d=d,kind=request.param,context=context,results=results,calls=calls,scope=qt_test_scope)
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    QDialog.done(d,QDialog.Rejected)
    assert not calls


def test_close_refusal_preserves_dialog_and_no_delayed_return(owner):
    o=owner
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    o.d.close()
    assert o.d.isVisible() and not o.results and r.isVisible()
    if o.kind!="models":assert not o.d._closed
    else:assert not o.d._stop.is_set()
    r.refuse=False
    r.close()
    assert not o.results
    o.d.reject()
    assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize("owner",["resize"],indirect=True)
@pytest.mark.parametrize("handler",["_continue_to_resize","_continue_to_generate",
    "_choose_output","_choose_model","_choose_model_file","_manage_upscalers",
    "_check_model","save_policy","inspect","preview","execute","recover",
    "undo","restore","history","ingest"])
def test_fresh_resize_handlers_settle_reading_before_any_actor(owner,handler):
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=Counted(owner.d,"collectigenLearningLibraryOwner")
    before=(list(owner.d.plans),list(owner.d.results),owner.d._generation_handoff_pending)
    getattr(owner.d,handler)()
    assert r.attempts>0 and r.isVisible() and owner.d.isVisible()
    assert before==(owner.d.plans,owner.d.results,owner.d._generation_handoff_pending)
    assert not owner.results and not owner.calls
    r.refuse=False
    r.close()
    assert not owner.results and not owner.calls


@pytest.mark.parametrize("owner",["models"],indirect=True)
@pytest.mark.parametrize("handler",["_choose_folder","_choose_file","_open_source","_review","_install","_use"])
def test_fresh_upscaler_handlers_refuse_without_acquisition(owner,handler):
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=Counted(owner.d,"collectigenLearningLibraryOwner")
    getattr(owner.d,handler)()
    assert r.attempts>0 and not owner.results and not owner.calls
    assert owner.d.selected_path=="" and owner.d._pending_selection is None
    r.refuse=False
    r.close()


@pytest.mark.parametrize("owner",["models"],indirect=True)
def test_completed_verification_is_retained_until_deliberate_return(owner):
    d=owner.d
    d._verified_path="synthetic-unopened.safetensors"
    d._selection_origin=d._instruction_choice()
    r=Reading(d,"collectigenLearningLibraryOwner")
    spec={"path":"synthetic-unopened.safetensors","synthetic_receipt":"original"}
    d._accept_model(spec)
    assert d._pending_selection==spec and not owner.results and d.selected_path==""
    r.refuse=False
    r.close()
    assert not owner.results
    d._use()  # Returns retained result; verify_upscaler is forbidden in fixture.
    assert owner.results==[QDialog.Accepted] and d.selected_path==spec["path"]
    d._use()
    assert owner.results==[QDialog.Accepted]


@pytest.mark.parametrize("owner",["models"],indirect=True)
def test_changed_choice_cannot_inherit_completed_verification(owner):
    d=owner.d
    d._verified_path="synthetic-original.safetensors"
    d._selection_origin=d._instruction_choice()
    r=Reading(d,"collectigenLearningLibraryOwner")
    d._accept_model({"path":"synthetic-original.safetensors"})
    r.refuse=False
    r.close()
    d.destination.setText("synthetic-different.safetensors")
    assert d._pending_selection is None and d.selected_path==""
    assert not owner.results and not owner.calls


def test_cancel_stays_reachable_while_reading_refuses_retirement(owner):
    calls=[]
    task=NS(job_id="synthetic-job",cancel=lambda:calls.append("cancel"))
    owner.d.jobs.cancel=lambda job_id:calls.append(job_id)
    owner.d._task=task
    owner.d._update_actions()
    r=Reading(owner.d,"collectigenLearningLibraryOwner")
    owner.d.reject()
    assert owner.d._task is task and not calls and not owner.results
    owner.d.cancel_button.click()
    if owner.kind=="models":assert owner.d._stop.is_set() and not calls
    else:assert calls==["synthetic-job"]
    assert not owner.results
    r.refuse=False
    r.close()
    owner.d._task=None  # Fake producer physically returned; no real worker.


def test_failed_note_save_then_verified_note_and_return(owner,library,monkeypatch):
    o=owner
    guide,lib=read(o.d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+o.kind+" independent note"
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
def test_visible_resolution_modes_and_upscaler_exact_f1(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.kind
    capture(o.d,group,"01_source_owner")
    o.d.activateWindow()
    o.d.help_button.setFocus()
    wait_for(o.d.help_button.hasFocus)
    QTest.keyClick(o.d.help_button,Qt.Key_F1)
    wait_for(lambda:o.d.help_button._help_dialog is not None and o.d.help_button._help_dialog.isVisible())
    assert o.d.help_button._help_dialog.windowModality()==Qt.NonModal
    o.d.help_button._help_dialog.close()
    guide,lib=read(o.d,library)
    assert lib._context==o.context
    scroll(lib._reader.guide,lib._reader,group,"02_entire_guide")
    lib._reader.close()
    lib.close()
    guide.close()
    assert not o.results
    o.d.reject()
    assert o.results==[QDialog.Rejected]
