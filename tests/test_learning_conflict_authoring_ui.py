"""Exact source authoring reading;generated service and temporary Learning."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_conflict_authoring_lifetime import make
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def state(d):
    return (d.current,d.label_edit.text(),d.members.values(),d.scope_choice.currentData(),d.enabled_check.isChecked(),d.single_subject_tags.values(),d.single_count_tags.values(),d.multiple_subject_tags.values(),d.exception_tags.values(),d.allow_logic.currentData(),d.exception_tag_logic.currentData(),d.owner_separation.isChecked(),d.subject_count_enabled.isChecked(),d.subject_minimum.value(),d.subject_maximum.value(),d.changed,d._saved_relationship_id)


def settle(g,l):
    if l._note_dirty():QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None)
    assert not l._note_dirty();l.close();g.close()


def test_exact_authoring_guide_and_retained_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in d['topics'] if t['topic_id']=='learning:conflict-authoring')
    assert t['body']==SECTION_HELP['conflict-authoring'] and LEARNING_CONTEXT_TOPICS['conflict-authoring']==t['topic_id']
    for word in ['Any pair','Use This List','Subject Clues','OR','AND','confirmed','Reset Personal Override','Finish Saved Rule','Finish Reset','More Status','deliberately retry','image facts']:assert word in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_exact_reading_preserves_draft_and_save(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch);group=theme+'-reading';before=state(d)
    capture(d,group,'01_ready_authoring');d.activateWindow();d.label_edit.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_authoring_guide')
    g,l=reading(d,library);reader=l._reader;assert l._context=='conflict-authoring'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Finish Saved Rule');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_saved_completion')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);settle(g,l);assert state(d)==before and not s.calls
    capture(d,group,'04_retained_draft');QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and d.changed and d._completed and d.result()==QDialog.Accepted
    assert s.calls[0][1].label=='Generated reviewed colors';d._save();assert len(s.calls)==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_advanced_choices_and_reading_preserve_same_rule(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');group=theme+'-advanced'
    QTest.mouseClick(d.subject_toggle,Qt.LeftButton);qt_test_scope.settle();d.editor_scroll.ensureWidgetVisible(d.restore_subject_defaults);QTest.mouseClick(d.restore_subject_defaults,Qt.LeftButton)
    d.editor_scroll.ensureWidgetVisible(d.exceptions_toggle);QTest.mouseClick(d.exceptions_toggle,Qt.LeftButton);qt_test_scope.settle()
    d.editor_scroll.ensureWidgetVisible(d.subject_count_enabled);QTest.mouseClick(d.subject_count_enabled,Qt.LeftButton,pos=QPoint(8,d.subject_count_enabled.height()//2))
    assert d.subject_count_enabled.isChecked() and d.allow_logic.isEnabled()
    d.editor_scroll.ensureWidgetVisible(d.allow_logic);d.allow_logic.setFocus();QTest.keyClick(d.allow_logic,Qt.Key_Down)
    d.editor_scroll.ensureWidgetVisible(d.subject_minimum);d.subject_minimum.setFocus();QTest.keyClick(d.subject_minimum,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(d.subject_minimum,'2')
    d.subject_maximum.setFocus();QTest.keyClick(d.subject_maximum,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(d.subject_maximum,'4');assert d.allow_logic.currentData()=='all' and d.subject_count_enabled.isChecked()
    d.editor_scroll.ensureWidgetVisible(d.subject_maximum);qt_test_scope.settle();capture(d,group,'01_reviewed_conditions');before=state(d);g,l=reading(d,library);settle(g,l);assert state(d)==before and not s.calls
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and d.current.id=='generated.conflict' and d._completed
    policy=s.calls[0][1].extras['allow_when'];assert policy['logic']=='all' and policy['conditions'][0]['minimum']==2 and policy['conditions'][0]['maximum']==4


@pytest.mark.parametrize('route',['save','reset','done','reject','close'])
def test_visible_note_refuses_before_effect_and_deliberate_retry(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated note:reusable policy is separate from image truth.')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);prompts=[];monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:prompts.append(a) or QMessageBox.Yes);before=state(d)
    action={'save':d._save,'reset':d._reset_override,'done':lambda:d.done(QDialog.Accepted),'reject':d.reject,'close':d.close}[route];action();assert not s.calls and not prompts and not d._completed and state(d)==before
    settle(g,l);assert not s.calls;action();assert d._completed
    if route in ['save','reset']:assert len(s.calls)==1 and len(prompts)==int(route=='reset')
    else:assert not s.calls


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('effect',['save','reset'])
def test_visible_known_result_reading_then_finish_never_rewrites(qt_test_scope,library,tmp_path,monkeypatch,theme,effect):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch,mode='user');notes=[];group=theme+'-'+effect+'-finish'
    def hold():
        g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated note holds known result.');notes.append((g,l))
    s.hook=hold;s.refresh_failure=True;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);monkeypatch.setattr(ui.QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
    if effect=='reset':d.details_toggle.setChecked(True);d.editor_scroll.ensureWidgetVisible(d.reset_button);QTest.mouseClick(d.reset_button,Qt.LeftButton)
    else:QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.changed and d._saved_once and not d._completed and len(s.calls)==1;capture(notes[0][1],group,'01_reading_holds_known_result')
    footer=d._status_footer_bindings[0].footer;wait_for(lambda:footer.context_summary.isVisible());QTest.mouseClick(footer.details_button,Qt.LeftButton);wait_for(d.save_status.isVisible);capture(d,group,'02_full_known_result')
    label='Finish Saved Rule' if effect=='save' else 'Finish Reset';assert d.save_button.text()==label
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and not d._completed;settle(*notes[0]);assert len(s.calls)==1
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert d._completed and d.result()==QDialog.Accepted and len(s.calls)==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_help_search_refuses_save_without_replay(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);d,s,ui=make(qt_test_scope,tmp_path,monkeypatch);g,l=reading(d,library);l._reader.close();l.close();entered,release=Event(),Event()
    topics=help_guide_topics([('generated:policy','Generated policy','## Policy\n\nReview saved authority.','synthetic:G34B')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated physical return')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'policy');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-search','01_delayed_authoring_search')
        before=state(d);QTest.mouseClick(d.save_button,Qt.LeftButton);assert not s.calls and state(d)==before and not d._completed
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not s.calls;capture(d,theme+'-search','02_no_save_replay');g.close();QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(s.calls)==1 and d._completed
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
