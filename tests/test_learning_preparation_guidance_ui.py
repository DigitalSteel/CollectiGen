"""G103B synthetic source components; run only in root LRN final validation.

No inference, hardware observation, actual Add check/recovery, user image read,
reset, normal Root/Reader or retained fixture is permitted by these definitions.
"""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton,QDialog,QMessageBox,QTreeWidget,QWidget

from core import AppSettings
from core.organization_history_scope import AddRecoveryResult,InterruptedAddReceipt
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import read,scroll
from test_learning_guided_review_completion_ui import guided_source_font


def forbidden(*args,**kwargs):
    pytest.fail("Inference, hardware observation or actual recovery is forbidden")


def cleanup_readers(d):
    for r in d.findChildren(Reading):
        r.refuse=False
        r.close()


@pytest.fixture
def ai_review(qt_test_scope,monkeypatch):
    from qt_app import ai_run_dialog as m
    from qt_app import ai_runtime_controls as runtime
    calls=[]
    state=NS(knowledge=NS(),ai=NS(),
             begin_long_operation=lambda *a,**k:calls.append("begin") or (True,""),
             update_long_operation=lambda *a,**k:None,
             finish_long_operation=lambda *a,**k:None,
             request_long_operation_cancel=lambda *a:calls.append("cancel"))
    pool=NS(start=lambda task:calls.append("dispatch"))
    monkeypatch.setattr(m,"configured_wd_backends",lambda settings:[])
    monkeypatch.setattr(m,"configured_plain_language_backend",lambda settings:None)
    monkeypatch.setattr(m,"ai_estimate_text",lambda *a,**k:"Synthetic estimate; no machine observation")
    monkeypatch.setattr(m,"UnifiedPreparationService",lambda *a,**k:NS(run=forbidden))
    monkeypatch.setattr(runtime,"observe_preparation_memory",forbidden)
    monkeypatch.setattr(runtime,"review_preparation_memory_override",forbidden)
    d=m.RunAIDialog(state,AppSettings(),[Path("synthetic-one.png")],owner="synthetic",
                    pool=pool,journal=NS(),history_opener=lambda *a:calls.append("history"))
    monkeypatch.setattr(d,"_ensure_capabilities",lambda:True)
    qt_test_scope.show(d,size=(980,760))
    finished=[]
    d.finished.connect(finished.append)
    yield NS(d=d,scope=qt_test_scope,calls=calls,finished=finished,state=state)
    cleanup_readers(d)
    d._task=None
    QDialog.done(d,QDialog.Rejected)


@pytest.fixture
def prepare_result(qt_test_scope):
    from qt_app.preparation_result_dialog import PreparationResultDialog
    result={"processed":2,"outcome_counts":{"completed":1,"failed":1},
            "summary_lines":["Synthetic original Prepare outcome"],
            "review_paths":["synthetic-one.png"],
            "outcomes":[{"image":"synthetic-one.png","status":"failed","detail":"Synthetic failure"},
                        {"image":"synthetic-two.png","status":"completed","detail":"Synthetic saved result"}]}
    d=PreparationResultDialog(result)
    qt_test_scope.show(d,size=(980,760))
    finished=[]
    d.finished.connect(finished.append)
    yield NS(d=d,scope=qt_test_scope,finished=finished)
    cleanup_readers(d)
    QDialog.done(d,QDialog.Rejected)


def recovery_records(tmp_path,status="completed"):
    records=[]
    for index in range(2):
        operation_id="op_"+str(index+1)*32
        receipt=InterruptedAddReceipt(operation_id,"synthetic-add-group","copy",
            ((tmp_path/f"source-{index}.png",tmp_path/"incoming"/f"source-{index}.png","b"*64),))
        records.append(AddRecoveryResult(operation_id,"synthetic-add-group","copy",status,receipt))
    return tuple(records)


@pytest.fixture
def add_recovery(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import ingest_page as m
    owner=QWidget()
    owner._batch_task=None
    owner.state=NS(moves=NS(inspect_add_recovery=forbidden,recover_add=forbidden),
                   begin_long_operation=forbidden)
    owner._startup_add_recovery_results=recovery_records(tmp_path)
    shown=[]
    def show_component(d):
        qt_test_scope.show(d,size=(820,600))
        shown.append(d)
        return QDialog.Rejected
    monkeypatch.setattr(m._AddRecoveryReviewDialog,"exec",show_component)
    m.IngestPage._review_add_recovery(owner)
    d=shown[0]
    finished=[]
    d.finished.connect(finished.append)
    yield NS(d=d,scope=qt_test_scope,finished=finished,owner=owner)
    cleanup_readers(d)
    d.recovery_busy=False
    QDialog.done(d,QDialog.Rejected)
    owner.close()


def test_exact_ai_prepare_and_add_recovery_guides_have_distinct_authorities():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    topics=json.loads(Path("resources/learning/bundled_topics.json").read_bytes())["topics"]
    for context in ("run-ai-review","preparation-results","add-images-recovery"):
        topic=next(t for t in topics if t["topic_id"]=="learning:"+context)
        assert topic["body"]==SECTION_HELP[context]
        assert LEARNING_CONTEXT_TOPICS[context]==topic["topic_id"]
        assert topic["contexts"]==[context]
        assert all(s in topic["body"] for s in ("Save Note","2026-11-01","unqualified"))


@pytest.mark.parametrize("action",["start","review","history","retry","memory"])
def test_refused_ai_reading_precedes_new_work_and_handoff(ai_review,action):
    o=ai_review
    d=o.d
    d.result_data=NS(review_paths=tuple(d.images),cancelled=False,history_interrupted=False,
                     images=1,outcomes=(NS(image=d.images[0],status="failed"),))
    d._history_target=(tuple(d.images),"synthetic-history")
    r=Reading(d,"collectigenLearningLibraryOwner")
    if action=="start":d._start()
    elif action=="review":d._review()
    elif action=="history":d._open_history()
    elif action=="retry":d._open_failed_retry()
    else:d._retry_memory_request(d._options())
    assert not o.calls and not o.finished
    assert not d.review_requested and d.review_paths_requested==()
    assert d._latest_retry_dialog is None and r.isVisible()
    r.refuse=False
    r.close()
    assert not o.calls and not o.finished


def test_ai_source_or_options_changed_during_note_close_cannot_start(ai_review):
    o=ai_review
    class Change(QDialog):
        def closeEvent(self,event):
            o.d.force.setChecked(True)
            event.accept()
    r=Change(o.d)
    r.setProperty("collectigenLearningLibraryOwner",True)
    r.show()
    o.d._start()
    assert not o.calls and o.d._task is None


def test_ai_scope_admission_cannot_retarget_a_reading_guarded_start(ai_review):
    o=ai_review
    def changed(paths,owner):
        owner.images=(Path("other-synthetic.png"),)
        return True
    o.d.scope_admission=changed
    # Establish the fixture's original callback before exercising its mutation.
    o.d._ai_source_origin=o.d._ai_reading_source()
    o.d._start()
    assert not o.calls and o.d._task is None


def test_pending_ai_cancellation_does_not_wait_for_independent_reading(ai_review):
    o=ai_review
    task=NS(cancel=lambda:o.calls.append("task-cancel"))
    o.d._task=task
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    o.d.reject()
    assert o.calls==["cancel","task-cancel"] and not o.finished
    assert o.d._task is task and r.isVisible()


@pytest.mark.parametrize("action",["recheck","retry","override"])
def test_temporary_reading_hold_does_not_stale_memory_request(ai_review,action):
    o=ai_review
    panel=o.d.memory_hold
    panel.hold("Synthetic memory hold",o.d.settings,o.d._options(),
               scope_description="one synthetic image",retry=forbidden,is_current=lambda:True,
               before_action=o.d._settle_ai_reading)
    original=panel._request
    Reading(o.d,"collectigenLearningLibraryOwner")
    if action=="recheck":panel._recheck()
    else:panel._retry(action=="override")
    assert panel._request is original
    assert panel.recheck.isEnabled() and panel.retry.isEnabled() and panel.override.isEnabled()
    assert not o.calls


@pytest.mark.parametrize("owner",["prepare_result","ai_review"])
def test_refused_result_review_does_not_set_return_intent(request,owner):
    o=request.getfixturevalue(owner)
    if owner=="ai_review":o.d.result_data=NS(review_paths=tuple(o.d.images))
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    o.d._review()
    assert not o.finished and not o.d.review_requested
    r.refuse=False
    r.close()
    assert not o.finished and not o.d.review_requested
    o.d._review()
    assert o.finished==[QDialog.Accepted] and o.d.review_requested


def test_prepare_return_cannot_substitute_changed_review_scope(prepare_result):
    o=prepare_result
    class Change(QDialog):
        def closeEvent(self,event):
            o.d.review_paths=(Path("other-synthetic.png"),)
            event.accept()
    r=Change(o.d)
    r.setProperty("collectigenLearningSearchOwner",True)
    r.show()
    o.d._review()
    assert not o.finished and not o.d.review_requested


def test_busy_add_recovery_and_refused_reading_cannot_finish(add_recovery):
    o=add_recovery
    o.d.recovery_busy=True
    o.d.accept()
    o.d.reject()
    assert not o.finished
    o.d.recovery_busy=False
    r=Reading(o.d,"collectigenLearningLibraryOwner")
    o.d.accept()
    assert not o.finished and o.d.accepted_recovery_item is None
    r.refuse=False
    r.close()
    assert not o.finished
    o.d.reject()
    assert o.finished==[QDialog.Rejected]


@pytest.mark.parametrize("owner",["ai_review","prepare_result","add_recovery"])
def test_failed_real_note_save_keeps_return_intent_unset_until_deliberate_retry(request,library,monkeypatch,owner):
    o=request.getfixturevalue(owner)
    d=o.d
    if owner=="ai_review":d.result_data=NS(review_paths=tuple(d.images))
    context={"ai_review":"run-ai-review","prepare_result":"preparation-results","add_recovery":"add-images-recovery"}[owner]
    guide,lib=read(d,library)
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic failed-save "+context+" note"
    QTest.keyClicks(lib.note,note)
    monkeypatch.setattr(QMessageBox,"warning",lambda *a,**k:QMessageBox.Cancel)
    save_note=library[0].save_note
    def fail(*a,**k):raise OSError("Synthetic note store failure")
    monkeypatch.setattr(library[0],"save_note",fail)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None)
    action=d.accept if owner=="add_recovery" else d._review
    action()
    assert lib._note_dirty() and not o.finished
    if owner=="add_recovery":assert d.accepted_recovery_item is None
    else:assert not d.review_requested
    monkeypatch.setattr(library[0],"save_note",save_note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note("learning:"+context)==note
    lib.close()
    guide.close()
    assert not o.finished
    action()
    assert o.finished==[QDialog.Accepted]


@pytest.mark.parametrize("change_source",[False,True])
def test_actual_add_report_return_keeps_the_original_accepted_history_item(qt_test_scope,tmp_path,monkeypatch,change_source):
    from qt_app import ingest_page as m
    owner=QWidget()
    owner._batch_task=None
    owner.state=NS(moves=NS())
    owner._startup_add_recovery_results=recovery_records(tmp_path)
    opened=[]
    monkeypatch.setattr(m,"open_organization_history",lambda *a,**k:opened.append(k))
    def choose(d):
        rows=d.findChild(QTreeWidget)
        rows.setCurrentItem(rows.topLevelItem(0))
        def after_return(result):
            rows.setCurrentItem(rows.topLevelItem(1))
            if change_source:owner.state=NS(moves=NS())
        d.finished.connect(after_return)
        d.accept()
        return d.result()
    monkeypatch.setattr(m._AddRecoveryReviewDialog,"exec",choose)
    m.IngestPage._review_add_recovery(owner)
    expected=[] if change_source else [{"operation_targets":(owner._startup_add_recovery_results[0].operation_id,),"group_id":"synthetic-add-group"}]
    assert opened==expected
    owner.close()


@pytest.mark.parametrize("owner",["ai_review","prepare_result","add_recovery"])
@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_exact_f1_offline_note_save_and_return(request,library,guided_source_font,owner,theme):
    from qt_app.theme import apply_theme
    o=request.getfixturevalue(owner)
    d=o.d
    context={"ai_review":"run-ai-review","prepare_result":"preparation-results","add_recovery":"add-images-recovery"}[owner]
    apply_theme(o.scope.app,theme)
    group=theme+"-"+context
    capture(d,group,"01_source_component_entry")
    d.activateWindow()
    d.help_button.setFocus()
    wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    assert d.help_button._help_dialog.windowModality()==(Qt.NonModal if owner=="ai_review" else Qt.WindowModal)
    d.help_button._help_dialog.close()
    guide,lib=read(d,library)
    assert lib._context==context and lib._current.topic.topic_id=="learning:"+context
    scroll(lib._reader.guide,lib._reader,group,"02_full_guide")
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+context+" independent note"
    QTest.keyClicks(lib.note,note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note("learning:"+context)==note
    capture(lib,group,"03_saved_note")
    lib.close()
    guide.close()
    assert not o.finished
    d.reject()
    assert o.finished==[QDialog.Rejected]
