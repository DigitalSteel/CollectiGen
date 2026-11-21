"""Exact history reading before confirmation/task/preview cancellation; synthetic only."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
import test_distinct_history_custody_ui as custody
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@pytest.fixture
def owner(qt_test_scope,monkeypatch,tmp_path):
    o=custody.make(qt_test_scope,monkeypatch,tmp_path)
    try:yield o
    finally:
        for c in o.d.findChildren(Reading):c.refuse=False;c.close()
        if isValid(o.d):o.d._settle_learning_reading()
        custody.cleanup(o)


class Reading(QDialog):
    def __init__(self,parent,marker):super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def state(o):return (o.d._selected().key if o.d._selected() else None,o.d.reason.text(),o.d.table.rowCount(),o.d.remove.isEnabled(),tuple(o.store.attempts),tuple(o.changed))


def test_exact_distinct_history_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in c['topics'] if t['topic_id']=='learning:distinct-history')
    assert t['body']==SECTION_HELP['distinct-history'] and LEARNING_CONTEXT_TOPICS['distinct-history']==t['topic_id']
    assert set(t['links'])<={x['topic_id'] for x in c['topics']}
    for term in ['durable reviewed decisions','No image file','Cancel is the default','does not prove','does not replay','may still finish']:assert term in t['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_history_f1_library_find_return(owner,library,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);before=state(o);assert sum(x.key().toString()=='F1' for x in d.findChildren(QShortcut))==1
    capture(d,theme+'-distinct-guide','01_selected_history');d.activateWindow();d.table.setFocus();wait_for(d.table.hasFocus);QTest.keyClick(d.table,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog;capture(g,theme+'-distinct-guide','02_exact_history_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton);wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);l=library[1][-1];assert l._context=='distinct-history';r=l._reader
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'No image file');QTest.keyClick(r.find_text,Qt.Key_Return);assert 'Match ' in r.find_status.text();capture(r,theme+'-distinct-guide','03_find_exact_authority');QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close();assert state(o)==before;capture(d,theme+'-distinct-guide','04_same_selected_pair')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['remove','reject','done','close','escape'])
def test_reading_refuses_before_confirmation_preview_cancel_and_result(owner,marker,route):
    o=owner;d=o.d;before=state(o);c=Reading(d,marker);cancelled=[];d._preview_tasks=[type('GeneratedPreview',(),{'cancel':lambda self:cancelled.append(True)})()]
    if route=='remove':QTest.mouseClick(d.remove,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Rejected)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and c.isVisible() and not o.finished and not cancelled and d._task is None and state(o)==before
    c.refuse=False;c.close();QTest.qWait(25);assert not o.store.attempts and not o.finished and not cancelled
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert o.finished==[QDialog.Rejected] and cancelled==[True]


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_remove(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated distinct-history reading note');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-distinct-note','01_unsaved_reading')
    QTest.mouseClick(d.remove,Qt.LeftButton);assert not o.store.attempts and d._task is None and not o.changed
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert not o.store.attempts
    custody.remove(o);wait_for(o.store.entered.is_set);o.store.release.set();custody.settle(o);assert o.changed==['generated-1'] and o.store.attempts==['generated-1'];capture(d,theme+'-distinct-note','02_explicit_removal_result')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_removal_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:distinct','Generated history','## Marks\n\nReview.','synthetic:G42B')]));entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated Help cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'marks');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-distinct-search','01_delayed_help');QTest.mouseClick(d.remove,Qt.LeftButton);assert not o.store.attempts and d._task is None;release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not o.store.attempts;g.close()
        custody.remove(o);wait_for(o.store.entered.is_set);o.store.release.set();custody.settle(o);assert o.changed==['generated-1'] and len(o.store.attempts)==1;capture(d,theme+'-distinct-search','02_deliberate_result_only')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_late_reading_retains_known_result_and_does_not_replay(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);custody.remove(o);wait_for(o.store.entered.is_set);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated late note after accepted removal');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-distinct-late','01_late_independent_note')
    o.store.release.set();custody.settle(o);assert o.changed==['generated-1'] and 'mark removed' in d.outcome.text();d.close();assert d.isVisible() and not o.finished and o.store.attempts==['generated-1']
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert o.changed==['generated-1'] and o.store.attempts==['generated-1'];capture(d,theme+'-distinct-late','02_known_result_retained');QTest.mouseClick(d.close_button,Qt.LeftButton);assert o.finished==[QDialog.Rejected]


def test_defensive_reading_opened_during_confirmation_prevents_submission(owner):
    o=owner;children=[]
    def accept_with_new_reading():
        box=QApplication.activeModalWidget();assert isinstance(box,QMessageBox);children.append(Reading(o.d,'collectigenLearningLibraryOwner'));QTest.mouseClick(next(b for b in box.buttons() if b.text()=='Remove Mark'),Qt.LeftButton)
    QTimer.singleShot(0,accept_with_new_reading);QTest.mouseClick(o.d.remove,Qt.LeftButton);assert not o.store.attempts and o.d._task is None
    children[0].refuse=False;children[0].close();QTest.qWait(25);assert not o.store.attempts


def test_empty_history_still_has_exact_help(owner):
    o=owner;o.store.rows=();o.d._refresh();assert not o.d.remove.isEnabled();QTest.mouseClick(o.d.help_button,Qt.LeftButton);assert o.d.help_button._help_dialog is not None and not o.store.attempts
