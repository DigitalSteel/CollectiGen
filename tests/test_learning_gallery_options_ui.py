"""Actual modal options helper;visible synthetic choices and private reading fixtures."""
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QTimer,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton
from PySide6.QtTest import QTest
from shiboken6 import isValid
from qt_app.duplicate_preflight_dialog import _gallery_duplicate_options
from test_learning_distinct_history_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture


def modal(action):
    errors=[];finished=[]
    def visit():
        d=QApplication.activeModalWidget()
        try:
            assert d is not None and hasattr(d,'include_similar_check')
            d.finished.connect(finished.append);action(d)
        except BaseException as e:
            errors.append(e)
            if d is not None:QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,visit)
    result=_gallery_duplicate_options()
    if errors:raise errors[0]
    assert len(finished)==1
    return result


def values(d):return d.include_similar_check.isChecked(),float(d.lower_similarity.value()),float(d.upper_similarity.value())
def check(d):QTest.mouseClick(next(b for b in d.findChildren(QPushButton) if b.text()=='Check for Duplicates'),Qt.LeftButton)
def cancel(d):QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
def visual(d):
    c=d.include_similar_check;QTest.mouseClick(c,Qt.LeftButton,pos=QPoint(10,c.height()//2))
    assert c.isChecked() and d.lower_similarity.isEnabled()
def edit(spin,text):
    spin.setFocus();QTest.keyClick(spin,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(spin,text);QTest.keyClick(spin,Qt.Key_Tab)


def full_scroll(d,group,prefix):
    browser=d.guide;d.activateWindow();d.raise_()
    # Stock keyboard selection now returns to cursor zero; the Qt document
    # margin may remain above the first heading without concealing content.
    d.topics.setFocus();QTest.keyClick(d.topics,Qt.Key_End);QTest.keyClick(d.topics,Qt.Key_Home)
    browser.setFocus();wait_for(browser.hasFocus);QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);QTest.qWait(20)
    bar=browser.verticalScrollBar();previous=-1;pages=0
    assert browser.textCursor().position()==0
    assert 0<=browser.cursorRect().top()<browser.viewport().height()
    assert 0<=bar.value()<=browser.document().documentMargin(),(group,prefix,'first heading must be visible',bar.value())
    while True:
        value=bar.value();assert value>previous
        if pages:assert value<=previous+browser.viewport().height()
        capture(d,group,prefix+'_'+str(pages+1).zfill(2))
        if value==bar.maximum():break
        previous=value;QTest.keyClick(bar,Qt.Key_PageDown);QTest.qWait(15);pages+=1;assert pages<40


def test_exact_options_topic_context_and_corpus():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in c['topics'] if t['topic_id']=='learning:gallery-duplicate-options')
    assert t['body']==SECTION_HELP['gallery-duplicate-options'] and LEARNING_CONTEXT_TOPICS['gallery-duplicate-options']==t['topic_id']
    assert set(t['links'])<={t['topic_id'] for t in c['topics']}
    for word in ['95 to 100','70 and 100','both endpoints','not replayed','Save Note','incoming-to-Dataset','actual reset']:
        assert word.lower() in t['body'].lower(),word


@pytest.mark.parametrize('advanced',[False,True])
@pytest.mark.parametrize('finish',['check','cancel','escape'])
def test_real_modal_default_advanced_and_exact_return(qt_test_scope,advanced,finish):
    expected=[]
    def action(d):
        assert values(d)==(False,95.,100.) and not d.lower_similarity.isEnabled()
        if advanced:
            visual(d)
            edit(d.lower_similarity,'70');edit(d.upper_similarity,'80')
            assert values(d)==(True,70.,80.)
            edit(d.lower_similarity,'100');assert 70<=d.lower_similarity.value()<=d.upper_similarity.value()<=100
            edit(d.lower_similarity,'70');assert values(d)==(True,70.,80.)
        expected.append(values(d))
        if finish=='check':check(d)
        elif finish=='cancel':cancel(d)
        else:QTest.keyClick(d,Qt.Key_Escape)
    result=modal(action);assert result==(expected[0] if finish=='check' else None)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['check','cancel','escape','close','accept','reject','done'])
def test_reading_refuses_modal_result_without_replay(qt_test_scope,marker,route):
    def action(d):
        visual(d);before=values(d);results=[];d.finished.connect(results.append)
        child=Reading(d,marker)
        actions={'check':lambda:check(d),'cancel':lambda:cancel(d),'escape':lambda:QTest.keyClick(d,Qt.Key_Escape),'close':d.close,'accept':d.accept,'reject':d.reject,'done':lambda:d.done(QDialog.Accepted)}
        actions[route]();assert d.isVisible() and child.isVisible() and not results and values(d)==before
        child.refuse=False;child.close();QTest.qWait(20);assert not results and d.isVisible()
        cancel(d)
    assert modal(action) is None


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_options_f1_library_find_return(qt_test_scope,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False)
    def action(d):
        group=theme+'-options-guide';assert sum(s.key().toString()=='F1' for s in d.findChildren(QShortcut))==1
        before=values(d);capture(d,group,'01_exact_default');visual(d)
        edit(d.lower_similarity,'80');assert values(d)==(True,80.,100.);before=values(d);capture(d,group,'02_visual_range')
        d.activateWindow();d.raise_();d.setFocus();wait_for(d.hasFocus);QTest.keyClick(d,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog;capture(g,group,'03_exact_guide')
        full_scroll(g,group,'03_scroll_help')
        QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        l=library[1][-1];assert l._context=='gallery-duplicate-options';r=l._reader
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'both endpoints');QTest.keyClick(r.find_text,Qt.Key_Return)
        assert 'Match ' in r.find_status.text();capture(r,group,'04_find_endpoints')
        r.find_text.clear();full_scroll(r,group,'04_scroll_library')
        QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
        l.close();g.close();assert values(d)==before;capture(d,group,'05_same_options');cancel(d)
    assert modal(action) is None


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_save_retains_options_then_explicit_check(qt_test_scope,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);accepted=[]
    def action(d):
        QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        l=library[1][-1];l._reader.close();QTest.mouseClick(l.notes_button,Qt.LeftButton)
        assert l.note.isVisible();QTest.keyClicks(l.note,'Generated gallery-options note');before=values(d);results=[];d.finished.connect(results.append)
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        real=library[0].save_note
        def fail(*a,**k):raise OSError('Generated note save refusal')
        monkeypatch.setattr(library[0],'save_note',fail);QTest.mouseClick(l.save_note_button,Qt.LeftButton)
        wait_for(lambda:l._task is None);assert l._note_dirty() and 'failed' in l.status.text()
        capture(l,theme+'-options-note','01_failed_note');check(d);assert not results and d.isVisible() and values(d)==before
        monkeypatch.setattr(library[0],'save_note',real);QTest.mouseClick(l.save_note_button,Qt.LeftButton)
        wait_for(lambda:l._task is None and not l._note_dirty())
        assert library[0].note('learning:gallery-duplicate-options')=='Generated gallery-options note'
        l.close();g.close();QTest.qWait(20);assert not results
        capture(d,theme+'-options-note','02_deliberate_retry');accepted.append(values(d));check(d)
    assert modal(action)==accepted[0]


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_options_completion(qt_test_scope,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event()
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:options','Generated options','## Range\n\nCandidates.','synthetic:G45A')]))
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated Help cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held)
    def action(d):
        QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
        try:
            QTest.keyClicks(search.query,'options');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
            capture(search,theme+'-options-search','01_pending_help');before=values(d);results=[];d.finished.connect(results.append)
            check(d);assert not results and values(d)==before and d.isVisible()
            release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20);assert not results
            g.close();capture(d,theme+'-options-search','02_deliberate_cancel');cancel(d)
        finally:
            release.set()
            if isValid(search):wait_for(lambda:search._task is None)
    try:assert modal(action) is None
    finally:release.set()
