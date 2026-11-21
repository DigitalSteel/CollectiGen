"""Source choices and real temporary Learning; no Dataset/history/TXT writer."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading

ENTRIES=[('rejected_tag','generated-tag','Generated previously unnecessary Tag'),('conflict_rule','generated-rule','Generated accepted conflict'),('missing_search','generated-search','Generated hidden search')]


def make(scope,entries=None):
    from qt_app.dataset_page import _ExceptionDialog
    d=_ExceptionDialog(ENTRIES if entries is None else entries);scope.show(d,size=(760,430));return d


def check(d,index):
    item=d.tree.topLevelItem(index);rect=d.tree.visualItemRect(item);QTest.mouseClick(d.tree.viewport(),Qt.LeftButton,pos=QPoint(8,rect.center().y()));assert item.checkState(0)==Qt.Checked


def choices(d):return tuple((d.tree.topLevelItem(i).data(0,Qt.UserRole),d.tree.topLevelItem(i).checkState(0)) for i in range(d.tree.topLevelItemCount()))


def action(d,text):return next(b for b in d.findChildren(QPushButton) if b.text()==text)


def settle(g,l):
    if l._note_dirty():QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None)
    assert not l._note_dirty();l.close()
    if isValid(g):g.close()


def test_exact_exception_guide_and_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in d['topics'] if t['topic_id']=='learning:remembered-exceptions')
    assert t['body']==SECTION_HELP['remembered-exceptions'] and LEARNING_CONTEXT_TOPICS['remembered-exceptions']==t['topic_id']
    for word in ['Unchecked','derived training TXT','separate hidden-search','partial-result','Save Note','Forget Checked Decisions','deliberately retry','canonical conflict rule']:assert word in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_exact_reading_and_checked_choice(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=make(qt_test_scope);group=theme+'-reading';assert d.selected()==[] and d.choice_summary.text()=='0 checked for forgetting; 3 kept.';capture(d,group,'01_unchecked_choices')
    assert d.tree.fontMetrics().horizontalAdvance(ENTRIES[0][2])+12<=d.tree.columnWidth(1)
    check(d,0);check(d,2);before=choices(d);assert d.selected()==[('rejected_tag','generated-tag'),('missing_search','generated-search')]
    assert [d.tree.topLevelItem(i).text(0) for i in range(3)]==['Forget','Keep','Forget'] and d.choice_summary.text()=='2 checked for forgetting; 1 kept.'
    d.activateWindow();d.tree.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_exception_guide')
    g,l=reading(d,library);reader=l._reader;assert l._context=='remembered-exceptions'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'derived training TXT');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_caption_consequence')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);settle(g,l);assert choices(d)==before
    capture(d,group,'04_same_checked_choices');received=[]
    QTimer.singleShot(0,lambda:QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton));result=d.exec()
    if result==QDialog.Accepted:received.extend(d.selected())
    assert received==[('rejected_tag','generated-tag'),('missing_search','generated-search')]


@pytest.mark.parametrize('outcome',['empty','cancel'])
def test_empty_or_cancel_delivers_no_forgetting(qt_test_scope,outcome):
    d=make(qt_test_scope)
    if outcome=='cancel':check(d,1)
    QTimer.singleShot(0,lambda:QTest.mouseClick(action(d,'Cancel' if outcome=='cancel' else 'Forget Checked Decisions'),Qt.LeftButton));result=d.exec()
    requests=d.selected() if result==QDialog.Accepted else []
    assert requests==[] and result==(QDialog.Rejected if outcome=='cancel' else QDialog.Accepted)


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_plain_guide_settles_before_dialog_result(qt_test_scope,result):
    d=make(qt_test_scope);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;assert g.isVisible()
    d.done(result);assert d.result()==result and not d.isVisible() and (not isValid(g) or not g.isVisible())


def test_long_decision_label_retains_full_identity_tooltip(qt_test_scope):
    label='Generated long remembered decision '+('review this exact synthetic label; '*20)
    d=make(qt_test_scope,[('missing_search','generated-long-key',label)]);item=d.tree.topLevelItem(0)
    assert item.text(1)==item.toolTip(1)==label and item.toolTip(2)=='Hidden search result'
    check(d,0);assert d.selected()==[('missing_search','generated-long-key')]


@pytest.mark.parametrize('route',['apply','done-accepted','cancel','done-rejected','close'])
def test_note_refuses_completion_before_receiver_and_deliberate_retry(qt_test_scope,library,monkeypatch,route):
    d=make(qt_test_scope);check(d,1);before=choices(d);received=[];d.accepted.connect(lambda:received.append(('accepted',tuple(d.selected()))));d.rejected.connect(lambda:received.append(('rejected',())))
    g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated note is not permission to forget.');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    run={'apply':lambda:QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton),'done-accepted':lambda:d.done(QDialog.Accepted),'cancel':lambda:QTest.mouseClick(action(d,'Cancel'),Qt.LeftButton),'done-rejected':lambda:d.done(QDialog.Rejected),'close':d.close}[route]
    run();assert not received and d.isVisible() and choices(d)==before
    settle(g,l);assert not received;run();assert received==[('accepted',(('conflict_rule','generated-rule'),))] if route in ['apply','done-accepted'] else received==[('rejected',())]


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_note_scope_and_accepted_retry(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d=make(qt_test_scope);check(d,0);check(d,1);before=choices(d);received=[];d.accepted.connect(lambda:received.append(tuple(d.selected())))
    g,l=reading(d,library);l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton);QTest.keyClicks(l.note,'Generated private reading note;image and search recovery differ.');capture(l,theme+'-note','01_reading_note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton);assert not received and choices(d)==before
    settle(g,l);assert not received;capture(d,theme+'-note','02_deliberate_retry_choices');QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton);assert received==[(('rejected_tag','generated-tag'),('conflict_rule','generated-rule'))]


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_help_search_refuses_choice_without_replay(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);d=make(qt_test_scope);check(d,2);before=choices(d);received=[];d.accepted.connect(lambda:received.append(tuple(d.selected())))
    g,l=reading(d,library);l._reader.close();l.close();entered,release=Event(),Event();topics=help_guide_topics([('generated:decisions','Generated decisions','## Decisions\n\nReview separate recovery.','synthetic:G35A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search return')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'decisions');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-search','01_delayed_decision_search')
        QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton);assert not received and choices(d)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not received;capture(d,theme+'-search','02_no_choice_replay');g.close();QTest.mouseClick(action(d,'Forget Checked Decisions'),Qt.LeftButton);assert received==[(('missing_search','generated-search'),)]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
