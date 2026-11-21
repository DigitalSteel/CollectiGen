"""Connected current-record outcome presentation; generated authorities only."""
import ast,sys,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton
from test_learning_tag_basic_controls_ui import basics,finish
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_independent_appearance_ui import appearance,edit_color,show_colors,read
from test_learning_character_independent_save_ui import character_flow,select_character,edit,stored,value
from test_learning_independent_policy_save_ui import policy,allow_color,show_policy
from test_learning_tag_modifier_values_ui import slots
from test_learning_tag_create_dialog_ui import test_original_create_entry_modal_delivery_and_source_draft as create_case

ROOT=Path(__file__).resolve().parents[1]
pytestmark=pytest.mark.parametrize('theme',['light','dark'])


def configure(o,theme,monkeypatch):
    from qt_app.theme import apply_theme
    p=o.p;apply_theme(o.scope.app,theme);errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda k,v,t:errors.append(''.join(traceback.format_exception(k,v,t))))
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    ns=p._prepare_tag_save.__func__.__globals__
    for name in ['_remember_tag_independent_save','_refresh_tag_authority_status','_discard_unsaved_tag_changes']:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-outcome-presentation','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    return errors


def button(d,text):return next(b for b in d.findChildren(QPushButton) if b.text()==text and b.isVisible())


def modal(o,operation):
    p=o.p;errors=[];watch=QTimer(p);watch.setSingleShot(True)
    def fail():
        errors.append('Outcome presentation deadline')
        if p._active_tag_editor_dialog is not None:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected)
    def drive():
        d=p._active_tag_editor_dialog
        try:
            d.resize(1100,880);d.show();o.scope.app.processEvents();operation(d)
            for reader in d.findChildren(Reading):reader.refuse=False;reader.close()
            button(d,'Discard Tag Draft').click();button(d,'Close').click()
        except BaseException:errors.append(traceback.format_exc(limit=7));QDialog.done(d,QDialog.Rejected)
    watch.timeout.connect(fail);QTimer.singleShot(0,drive);watch.start(20000)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:watch.stop()
    assert not errors,errors


def pending(o):
    p=o.p;p.tag_notes.setPlainText('Independent ordinary Tag draft');p._tag_save_timer.stop()
    assert p._tag_save_pending


def summary(o,d,authority=None):
    o.p._refresh_tag_authority_status();o.scope.app.processEvents();text=d.tag_authority_summary.text()
    assert d.tag_authority_summary.isVisible() and 'Tag draft:' in text
    if authority:assert 'Saved independently:' in text and authority in text
    assert d.tag_authority_summary.textFormat()==Qt.PlainText
    return text


def test_ordinary_known_save_keeps_scope_and_full_details(basics,theme,monkeypatch,guided_source_font):
    o=basics;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);assert 'unsaved' in summary(o,d)
        action=button(d,'Save Tag');assert action.property('primary') is True
        QTest.mouseClick(action,Qt.LeftButton);finish(o)
        assert not p._tag_save_pending and 'no pending edits' in summary(o,d)
        assert p.tag_save_status.text().startswith('Tag saved.') and 'Image edits save separately' in p.tag_save_status.property('footerSummary')
        assert len(p.tag_save_status.text())>len('Tag saved.')
        capture(d,theme+'-ordinary','00_known_saved')
    modal(o,drive);assert not errors,errors


def test_appearance_saved_and_tag_draft_are_distinct(appearance,theme,monkeypatch,guided_source_font):
    o=appearance;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);e=show_colors(o,d);edit_color(o,e,'border','#446688')
        assert read(o)['tags'][o.selected.id]['border']=='#446688'
        assert 'unsaved' in summary(o,d,'Appearance') and button(d,'Save Tag').property('primary') is False
        assert button(d,'Save Tag').isEnabled() and not o.pool.tasks
        capture(d,theme+'-appearance','00_separate_saved')
    modal(o,drive);assert not errors,errors


def test_character_saved_and_tag_draft_are_distinct(character_flow,theme,monkeypatch,guided_source_font):
    o=character_flow;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);child=select_character(o);edit(o,child);child.timer.start(1);wait_for(lambda:len(o.character_tasks)==1)
        o.character_tasks[0].run();o.scope.app.processEvents()
        assert value(o,stored(o))=='Reviewed reusable fact'
        assert 'unsaved' in summary(o,d,'Character Knowledge') and button(d,'Save Tag').property('primary') is False
        button(d,'Discard Tag Draft').click();assert 'no pending edits' in summary(o,d,'Character Knowledge')
        capture(d,theme+'-character','00_saved_after_discard')
    modal(o,drive);assert not errors,errors


@pytest.mark.parametrize('slots',[{'base':False}],indirect=True)
def test_policy_saved_and_tag_draft_are_distinct(policy,theme,monkeypatch,guided_source_font):
    o=policy;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);allow_color(o)
        assert 'unsaved' in summary(o,d,'Allowed Details') and button(d,'Save Tag').property('primary') is False
        button(d,'Discard Tag Draft').click();show_policy(o);assert 'no pending edits' in summary(o,d,'Allowed Details')
        capture(d,theme+'-policy','00_saved_after_discard')
    modal(o,drive);assert not errors,errors


def test_discard_retains_saved_appearance_outcome(appearance,theme,monkeypatch,guided_source_font):
    o=appearance;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);e=show_colors(o,d);edit_color(o,e,'border','#446688');saved=o.profile.path.read_bytes()
        button(d,'Discard Tag Draft').click();show_colors(o,d)
        assert o.profile.path.read_bytes()==saved and 'no pending edits' in summary(o,d,'Appearance')
        assert 'Tag discard does not undo' in d.tag_authority_summary.text()
        capture(d,theme+'-discard','00_independent_outcome_retained')
    modal(o,drive);assert not errors,errors


def test_reading_refusal_keeps_draft_without_replay(basics,theme,monkeypatch,guided_source_font):
    o=basics;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o);r=Reading(d);QTest.mouseClick(button(d,'Save Tag'),Qt.LeftButton)
        assert not o.pool.tasks and 'unsaved' in summary(o,d)
        r.refuse=False;r.close();assert not o.pool.tasks and p._tag_save_pending
        capture(d,theme+'-reading','00_refused_no_replay')
    modal(o,drive);assert not errors,errors


def test_attention_and_uncertain_status_never_become_success(basics,theme,monkeypatch,guided_source_font):
    o=basics;p=o.p;errors=configure(o,theme,monkeypatch)
    def drive(d):
        pending(o)
        for text in ['Tag remains saved; its follow-up needs attention.','Save may have completed. Keep recovery evidence and review before retrying.']:
            p._set_tag_save_status(text,error=True)
            assert p.tag_save_status.text()==text and not p.tag_save_status.property('footerSummary')
            assert p.tag_save_status.objectName()=='errorLabel' and 'unsaved' in summary(o,d)
        assert not o.pool.tasks
        capture(d,theme+'-uncertain','00_caution_preserved')
    modal(o,drive);assert not errors,errors


def test_created_source_return_and_selection_clear_old_outcome(created_chain,tmp_path,monkeypatch,theme,guided_source_font):
    o=created_chain;p=o.p;errors=configure(o,theme,monkeypatch)
    create_case(o,tmp_path,monkeypatch,theme,guided_source_font)
    old=p.current_tag_id;p._remember_tag_independent_save('Appearance',old)
    assert p._tag_independent_outcomes=={'Appearance':True}
    p.current_tag_id='different-generated-record';p._refresh_tag_authority_status()
    assert not p._tag_independent_outcomes
    p._remember_tag_independent_save('Appearance',old);assert not p._tag_independent_outcomes
    assert not errors,errors
