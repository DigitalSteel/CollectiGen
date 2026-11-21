"""G103A component definitions; execution belongs to root LRN final validation.

All candidate data and service outcomes are synthetic. No actual relationship
write, migration, reset, normal Root or retained fixture is exercised.
"""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QVBoxLayout

from qt_app.relationship_workspace import ModifierRoleDecisionDialog
from core.modifier_role_decisions import KEEP_ORDINARY, RETAIN_MODIFIER_ROLE
from test_learning_modifier_role_return_ui import report
from test_learning_evaluation_completion_ui import Reading
from test_learning_focused_help_ui import library, capture, wait_for
from test_learning_setup_export_review_ui import read, scroll
from test_learning_guided_review_completion_ui import guided_source_font


@pytest.fixture
def role(report):
    o=report
    candidate=NS(**vars(o.d.modifier_inventory.candidates[0]), suggested_family_ids=())
    d=ModifierRoleDecisionDialog(candidate, (("synthetic-family", "Synthetic Family"),), o.d)
    o.scope.show(d,size=(760,650))
    finished=[]
    d.finished.connect(finished.append)
    yield NS(d=d,scope=o.scope,finished=finished,parent=o,readers=[])
    # Cleanup is not an acceptance path or a writer.
    for child in d.findChildren(Reading):
        child.refuse=False
        child.close()
    QDialog.done(d,QDialog.Rejected)


def choose_ordinary(d):
    d.action.setCurrentIndex(d.action.findData(KEEP_ORDINARY))


def test_stock_help_window_modality_remains_opt_in(qt_test_scope):
    from qt_app.components import ContextHelpButton
    d=QDialog()
    layout=QVBoxLayout(d)
    ordinary=ContextHelpButton("Synthetic ordinary guide","Read-only guidance.",d)
    staged=ContextHelpButton("Synthetic staged guide","Read-only guidance.",d,window_modal=True)
    layout.addWidget(ordinary)
    layout.addWidget(staged)
    qt_test_scope.show(d,size=(540,260))
    guide=ordinary.show_help()
    assert guide.windowModality()==Qt.NonModal
    guide.close()
    guide=staged.show_help()
    assert guide.windowModality()==Qt.WindowModal
    guide.close()
    d.close()


def test_exact_migration_and_role_guides_use_one_root_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    data=json.loads(Path("resources/learning/bundled_topics.json").read_bytes())
    for context in ("relationship-migration-review", "modifier-role-decision"):
        topic=next(t for t in data["topics"] if t["topic_id"]=="learning:"+context)
        assert topic["body"]==SECTION_HELP[context]
        assert LEARNING_CONTEXT_TOPICS[context]==topic["topic_id"]
        assert topic["contexts"]==[context]
        assert topic["as_of"]=="2026-11-01" and topic["review_state"]=="reviewed-source"
        assert all(s in topic["body"] for s in ("Save Note", "System Knowledge", "unqualified", "2026-11-01"))


@pytest.mark.parametrize("route",["accept","reject","other"])
def test_refused_reading_close_cannot_complete_or_write(role,route):
    o=role
    choose_ordinary(o.d)
    reader=Reading(o.d,"collectigenLearningLibraryOwner")
    before=(o.d.action.currentData(),o.d.family.currentData())
    if route=="accept":o.d.accept()
    elif route=="reject":o.d.reject()
    else:o.d.done(77)
    assert not o.finished and reader.isVisible()
    assert (o.d.action.currentData(),o.d.family.currentData())==before
    assert not o.parent.cfg.calls
    reader.refuse=False
    reader.close()
    assert not o.finished  # Finishing reading does not replay the request.


@pytest.mark.parametrize("change",["choice","source","new-reader"])
def test_callback_change_during_reading_settlement_abandons_accept(role,change):
    o=role
    choose_ordinary(o.d)
    class ChangingReader(QDialog):
        def closeEvent(self,event):
            if getattr(self,"_changed",False):
                event.accept()
                return
            self._changed=True
            if change=="choice":
                o.d.action.setCurrentIndex(o.d.action.findData(RETAIN_MODIFIER_ROLE))
            elif change=="source":
                o.d.candidate.fingerprint="different-synthetic-fingerprint"
            else:
                Reading(o.d,"collectigenLearningSearchOwner")
            event.accept()
    reader=ChangingReader(o.d)
    reader.setProperty("collectigenLearningLibraryOwner",True)
    reader.show()
    o.d.accept()
    assert not o.finished and not o.parent.cfg.calls


def test_original_family_choices_are_pinned_but_cancel_is_available(role):
    o=role
    choose_ordinary(o.d)
    o.d.family.addItem("Later synthetic family","later-family")
    o.d.accept()
    assert not o.finished and "source changed" in o.d.reading_status.text()
    o.d.reject()
    assert o.finished==[QDialog.Rejected] and not o.parent.cfg.calls


def test_invalid_programmatic_accept_does_not_return_an_empty_decision(role):
    role.d.accept()
    assert not role.finished and not role.parent.cfg.calls
    assert "Choose a decision" in role.d.reading_status.text()


def test_real_failed_note_save_then_readback_and_deliberate_choice(role,library,monkeypatch):
    o=role
    choose_ordinary(o.d)
    guide,lib=read(o.d,library)
    assert guide.windowModality()==Qt.WindowModal
    assert QApplication.activeModalWidget() is guide
    assert lib._context=="modifier-role-decision"
    lib._reader.close()
    lib.notes_button.click()
    QTest.keyClicks(lib.note,"Synthetic independent role reading note")
    monkeypatch.setattr(QMessageBox,"warning",lambda *a,**k:QMessageBox.Cancel)
    save_note=library[0].save_note
    def fail(*a,**k):raise OSError("Synthetic note storage failure")
    monkeypatch.setattr(library[0],"save_note",fail)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None)
    o.d.accept()
    assert lib._note_dirty() and not o.finished and not o.parent.cfg.calls
    monkeypatch.setattr(library[0],"save_note",save_note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note("learning:modifier-role-decision")=="Synthetic independent role reading note"
    lib.close()
    guide.close()
    assert not o.finished
    o.d.accept()
    assert o.finished==[QDialog.Accepted] and not o.parent.cfg.calls


@pytest.mark.parametrize("owner",["report","role"])
@pytest.mark.parametrize("theme",["light","dark"])
def test_visible_f1_exact_offline_note_and_return(request,library,guided_source_font,owner,theme):
    from qt_app.theme import apply_theme
    o=request.getfixturevalue(owner)
    d=o.d
    apply_theme(o.scope.app,theme)
    group=theme+"-relationship-"+owner
    capture(d,group,"01_component_entry")
    d.activateWindow()
    d.help_button.setFocus()
    wait_for(d.help_button.hasFocus)
    QTest.keyClick(d.help_button,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
    assert d.help_button._help_dialog.windowModality()==Qt.WindowModal
    d.help_button._help_dialog.close()
    guide,lib=read(d,library)
    context="relationship-migration-review" if owner=="report" else "modifier-role-decision"
    assert lib._context==context and lib._current.topic.topic_id=="learning:"+context
    scroll(lib._reader.guide,lib._reader,group,"02_full_exact_guide")
    lib._reader.close()
    lib.notes_button.click()
    note="Synthetic "+context+" note"
    QTest.keyClicks(lib.note,note)
    lib.save_note_button.click()
    wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note("learning:"+context)==note
    capture(lib,group,"03_saved_independent_note")
    lib.close()
    guide.close()
    o.scope.settle(2)
    assert not o.finished
    assert not (o.cfg.calls if owner=="report" else o.parent.cfg.calls)
    d.reject()
    assert o.finished==[QDialog.Rejected]
