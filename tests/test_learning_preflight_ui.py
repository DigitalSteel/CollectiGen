"""Exact preflight guide/reading joins;generated owners and no actual scans."""
from types import SimpleNamespace as NS
from threading import Event
from pathlib import Path
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from PySide6.QtTest import QTest
from shiboken6 import isValid
import test_duplicate_preflight_custody_ui as outer
from test_learning_distinct_history_ui import Reading
from test_learning_rule_intent_ui import reading
from test_learning_focused_help_ui import library,wait_for,capture


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    p=outer.make(qt_test_scope,monkeypatch)
    try:yield p
    finally:outer.cleanup(p)


def snapshot(p):
    d=p.d
    return (d._pending_action,d.prepared,d.report,d._task,d._task_phase,d._closed,
            d._report_current,tuple(p.finished),tuple(p.o.attempts),d._freshness_timer.isActive())


def ready(p):
    d=p.d;d.prepared=NS(scope=NS(id='generated-currentness'));d.report=NS(groups=(object(),))
    d._report_current=True


def test_exact_preflight_corpus_and_source_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(t for t in c['topics'] if t['topic_id']=='learning:duplicate-preflight')
    assert t['body']==SECTION_HELP['duplicate-preflight'] and LEARNING_CONTEXT_TOPICS['duplicate-preflight']==t['topic_id']
    assert set(t['links'])<={x['topic_id'] for x in c['topics']}
    for term in ['incoming-to-Dataset','does not filter','not no matches','Resume Check','Save Note','does not replay','accepted nested','complete-family','do not establish']:
        assert term in t['body'],term


def test_initial_reading_refusal_leaves_deliberate_resume_available(owner,monkeypatch):
    p=owner;d=p.d;calls=[];d.prepared=NS(scope=NS(id='generated-resume'))
    monkeypatch.setattr(d,'_start_search',lambda prepared:calls.append(prepared))
    c=Reading(d,'collectigenLearningLibraryOwner');assert d.retry_button.isHidden()
    d.start_check();assert not d.retry_button.isHidden() and d._task is None and not calls
    c.refuse=False;c.close();QTest.qWait(20);assert not calls
    QTest.mouseClick(d.retry_button,Qt.LeftButton);assert calls==[d.prepared]
    d.prepared=None


@pytest.mark.parametrize('purpose',['preparation','gallery'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_f1_library_find_return(qt_test_scope,monkeypatch,library,purpose,theme):
    from qt_app.theme import apply_theme
    p=outer.make(qt_test_scope,monkeypatch,purpose);d=p.d
    try:
        # Guide entry precedes nested review; the shared custody fixture creates
        # that child eagerly, so hide it rather than competing for native focus.
        p.o.d.hide();d._review_dialog=None
        apply_theme(p.scope.app,theme,False);before=snapshot(p)
        assert sum(s.key().toString()=='F1' for s in d.findChildren(QShortcut))==2 # outer and nested review
        assert (d.continue_button is None)==(purpose=='gallery')
        group=theme+'-'+purpose+'-guide';capture(d,group,'01_preflight_entry')
        d.activateWindow();d.raise_();d.setFocus();wait_for(d.hasFocus);QTest.keyClick(d,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog
        capture(g,group,'02_exact_guide')
        QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        l=library[1][-1];assert l._context=='duplicate-preflight';r=l._reader
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Resume Check');QTest.keyClick(r.find_text,Qt.Key_Return)
        assert 'Match ' in r.find_status.text();capture(r,group,'03_find_resume')
        QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
        l.close();g.close();assert snapshot(p)==before;capture(d,group,'04_same_preflight')
    finally:outer.cleanup(p)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['start','cancel','continue','review','validate','handoff','edit','organize','accept','reject','done','close','escape'])
def test_reading_refuses_before_intent_task_or_handoff(owner,monkeypatch,marker,route):
    p=owner;d=p.d;ready(p);effects=[]
    d._task=NS(cancel=lambda:effects.append('cancel'));d._task_phase='generated-held';d._pending_action='generated-no-replay'
    monkeypatch.setattr(d,'_dataset_page',lambda:effects.append('dataset') or None)
    c=Reading(d,marker);before=snapshot(p)
    actions={'start':d.start_check,'cancel':d.cancel_work,'continue':d.continue_preparation,'review':d.open_review,
             'validate':lambda:d._validate_currentness('continue'),'handoff':d._open_review_current,
             'edit':lambda:d._edit_requested('generated-no-access'),'organize':lambda:d._organize_requested('generated-no-access'),
             'accept':d.accept,'reject':d.reject,'done':lambda:d.done(QDialog.Accepted),'close':d.close,'escape':lambda:QTest.keyClick(d,Qt.Key_Escape)}
    actions[route]();assert snapshot(p)==before and not effects and d.isVisible()
    c.refuse=False;c.close();QTest.qWait(20);assert snapshot(p)==before and not effects
    d._task=None;d._task_phase='';d._pending_action='';d.prepared=None;d.report=None


@pytest.mark.parametrize('action',['continue','review'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_currentness_delivery_discards_refused_pending_action(owner,action,marker):
    p=owner;d=p.d;ready(p);d._pending_action=action;d._task=object();d._task_phase='currentness'
    c=Reading(d,marker);d._currentness_ready(('generated-currentness',True))
    assert d._task is None and not d._pending_action and d._report_current and not p.finished and d._review_dialog is p.o.d
    c.refuse=False;c.close();QTest.qWait(20);assert not p.finished and d._review_dialog is p.o.d and not d._pending_action
    d.prepared=None;d.report=None


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_completion(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    p=owner;d=p.d;apply_theme(p.scope.app,theme,False);g,l=reading(d,library);l._reader.close()
    l.note.setPlainText('Generated preflight note');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    capture(l,theme+'-preflight-note','01_unsaved_note');d.close();assert not p.finished and not d._closed
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty())
    l.close();g.close();QTest.qWait(20);assert not p.finished
    capture(d,theme+'-preflight-note','02_retry_ready');d.close();assert p.finished==[QDialog.Rejected] and not p.o.attempts


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_help_search_refuses_cancel_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    p=owner;d=p.d;apply_theme(p.scope.app,theme,False)
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:preflight','Generated preflight','## Resume\n\nReview.','synthetic:G44B')]))
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated Help cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    cancelled=[];d._task=NS(cancel=lambda:cancelled.append(True));d._task_phase='generated-readonly'
    try:
        QTest.keyClicks(search.query,'preflight');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        capture(search,theme+'-preflight-search','01_delayed_search');d.cancel_work();assert not cancelled and d._task is not None
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20);assert not cancelled
        g.close();d.cancel_work();assert cancelled==[True] and d._task is None
        capture(d,theme+'-preflight-search','02_deliberate_cancel')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        d._task=None;d._task_phase=''
