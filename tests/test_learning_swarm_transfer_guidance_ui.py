"""G103F definitions for integrated root S5; no Swarm/private-file actors."""
import importlib
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QFileDialog,QMessageBox

from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


ROLES={
    "package":("swarm_companion_package_dialog","SwarmCompanionPackageDialog","swarm-companion-package"),
    "backup":("swarm_configuration_backup_dialog","SwarmConfigurationBackupDialog","swarm-configuration-backup"),
    "metadata":("swarm_model_import_dialog","SwarmModelImportDialog","swarm-model-metadata"),
    "folders":("swarm_model_paths_dialog","SwarmModelPathsDialog","swarm-model-folders"),
    "setup":("swarm_onboarding_dialog","SwarmOnboardingDialog","swarm-existing-setup"),
    "presets":("swarm_preset_import_dialog","SwarmPresetImportDialog","swarm-preset-import"),
}


@pytest.fixture(params=list(ROLES))
def owner(qt_test_scope,monkeypatch,request):
    kind=request.param
    filename,classname,context=ROLES[kind]
    module=importlib.import_module("qt_app."+filename)
    cls=getattr(module,classname)
    forbidden_calls=[]
    cancels=[]
    def forbidden(*a,**k):
        forbidden_calls.append("actor")
        pytest.fail("Swarm/file/configuration/transfer actor reached in reading fixture")
    class ForbiddenService:
        def __getattr__(self,name):return forbidden
    service=ForbiddenService()
    registry=NS(snapshot=forbidden)
    jobs=NS(cancel=lambda job_id:cancels.append(job_id))
    # Stub passive registered-choice refresh before its constructor timer exists.
    if kind=="metadata":monkeypatch.setattr(cls,"_load",lambda self:None)
    if kind=="setup":monkeypatch.setattr(cls,"refresh_after_child",lambda self:True)
    if hasattr(module,"CancelableProgressCallTask"):
        monkeypatch.setattr(module,"CancelableProgressCallTask",forbidden)
    for method in ("getExistingDirectory","getOpenFileName","getSaveFileName"):
        monkeypatch.setattr(QFileDialog,method,forbidden)
    if kind in {"package","backup"}:d=cls(None,service=service,configured=True)
    elif kind=="folders":d=cls(None,service=service,model_registry=registry,jobs=jobs)
    elif kind=="presets":d=cls(jobs,service=service)
    else:d=cls(registry,jobs,service=service)
    qt_test_scope.show(d,size=(min(max(d.width(),900),1500),min(max(d.height(),700),900)))
    results=[]
    d.finished.connect(results.append)
    yield NS(d=d,kind=kind,context=context,results=results,scope=qt_test_scope,
             forbidden=forbidden_calls,cancels=cancels,service=service)
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()
    d._task=None
    QDialog.done(d,QDialog.Rejected)
    assert not forbidden_calls


def test_close_refusal_preserves_original_owner_and_never_replays(owner):
    o=owner
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    before=(getattr(o.d,"_closing",None),getattr(o.d,"_closed",None),getattr(o.d,"selected_import_choice",None))
    o.d.close()
    assert not o.results and o.d.isVisible() and r.isVisible()
    assert before==(getattr(o.d,"_closing",None),getattr(o.d,"_closed",None),getattr(o.d,"selected_import_choice",None))
    r.refuse=False
    r.close()
    assert not o.results
    o.d.reject()
    assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize("owner",["metadata","folders","setup","presets"],indirect=True)
def test_parent_close_is_not_acknowledged_when_reading_refuses(owner):
    r=Reading(owner.d,"collectigenLearningLibraryOwner")
    continued=[]
    assert owner.d.request_parent_close(lambda:continued.append("retired")) is False
    assert not continued and not owner.results and not owner.d._closing
    assert owner.d._close_parent is None
    r.refuse=False
    r.close()
    assert not continued and not owner.results
    assert owner.d.request_parent_close(lambda:continued.append("unused-immediate")) is True
    assert owner.results==[QDialog.Rejected] and not continued


def test_all_fresh_operator_entries_settle_reading_before_any_service_or_picker(owner):
    methods={
        "package":[("_choose_parent",()),("_choose_existing",()),("preview_package",()),("create_package",()),("verify_package",()),("review_recovery",())],
        "backup":[("_choose_file",("settings",)),("review_backup",()),("create_backup",()),("load_backups",()),("prepare_recovery",()),("_choose_recovery_parent",()),("_choose_recovery_copy",()),("review_recovery",()),("create_recovery",()),("verify_recovery",()),("review_coverage",()),("verify_selected",()),("compare_selected",()),("open_selected",())],
        "metadata":[("_reload_choices",()),("_find_sources",()),("_read_metadata",()),("_apply",()),("_show_raw_details",())],
        "folders":[("load_current",()),("_add_folder",("synthetic",)),("propose_collectigen_folders",()),("review_changes",()),("review_restore",()),("check_recovery",()),("apply_changes",())],
        "setup":[("_read",()),("_locate",()),("_make_preview",()),("_apply",()),("_review_receipts",())],
        "presets":[("read_source",()),("preview_selected",()),("apply_review",())],
    }
    class Counted(Reading):
        attempts=0
        def closeEvent(self,event):
            self.attempts+=1
            super().closeEvent(event)
    r=Counted(owner.d,"collectigenLearningLibraryOwner")
    for method,args in methods[owner.kind]:
        before=r.attempts
        getattr(owner.d,method)(*args)
        assert r.attempts>before,method+" must reach reading refusal, not an unrelated early exit"
        assert not owner.forbidden and not owner.results and r.isVisible()
    r.refuse=False
    r.close()
    assert not owner.forbidden and not owner.results


@pytest.mark.parametrize("owner",["setup"],indirect=True)
def test_setup_child_handoffs_do_not_escape_reading_guard(owner):
    r=Reading(owner.d,"collectigenLearningLibraryOwner")
    handoffs=[]
    owner.d.registration_requested.connect(lambda *args:handoffs.append("registration"))
    owner.d.metadata_requested.connect(lambda *args:handoffs.append("metadata"))
    owner.d.presets_requested.connect(lambda *args:handoffs.append("presets"))
    for button in (owner.d.register,owner.d.metadata,owner.d.presets):button.click()
    assert not handoffs and not owner.results
    r.refuse=False
    r.close()
    assert not handoffs


def test_existing_cancel_stays_reachable_and_close_does_not_cancel_early(owner):
    d=owner.d
    task=NS(job_id="synthetic-job",cancel=lambda:owner.cancels.append("synthetic-job"))
    d._task=task
    if owner.kind=="folders":d._cancel_enabled=True
    d._update_actions()
    r=Reading(d,"collectigenLearningLibraryOwner")
    d.reject()
    assert d._task is task and not owner.cancels and not owner.results
    button=d.cancel_button if owner.kind in {"package","backup"} else d.stop_button if owner.kind=="folders" else d.stop
    assert button.isEnabled()
    button.click()
    assert owner.cancels==["synthetic-job"] and not owner.results
    r.refuse=False
    r.close()
    d._task=None  # A fake producer returned; no real task/host was created.


def test_source_replacement_during_note_close_cannot_adopt_new_service(owner):
    d=owner.d
    original=d.service
    class Changed(QDialog):
        def closeEvent(self,event):
            d.service=object()
            event.accept()
    r=Changed(d)
    r.setProperty("collectigenLearningLibraryOwner",True)
    r.show()
    d.reject()
    assert not owner.results and d.isVisible()
    d.service=original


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
    assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_swarm_owner_exact_f1_full_extent_and_return(owner,library,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=owner
    apply_theme(o.scope.app,theme)
    group=theme+"-"+o.kind
    capture(o.d,group,"01_source_owner_no_private_data")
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
