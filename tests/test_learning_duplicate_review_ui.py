"""Generated duplicate-review Help/reading boundaries;no actual scans or image writes."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
import test_duplicate_review_write_custody_ui as custody
import qt_app.duplicate_finder_dialog as ui
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading
from test_learning_distinct_history_ui import Reading


@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    o=custody.make(qt_test_scope,monkeypatch)
    try:yield o
    finally:
        o.release.set();assert o.manager.shutdown(wait=True,timeout=2)
        for c in o.d.findChildren(Reading):c.refuse=False;c.close()
        if isValid(o.d):o.d._settle_learning_reading()
        custody.cleanup(o)


def state(o):
    d=o.d
    return (d.scope.currentData(),d._folder,d.left_choice.currentData(),d.right_choice.currentData(),tuple(d._selected),tuple(o.attempts),tuple(o.changed),tuple(o.finished))


def test_exact_duplicate_review_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in c['topics'] if t['topic_id']=='learning:duplicate-review')
    assert t['body']==SECTION_HELP['duplicate-review'] and LEARNING_CONTEXT_TOPICS['duplicate-review']==t['topic_id']
    assert set(t['links'])<={x['topic_id'] for x in c['topics']}
    for term in ['candidate evidence','Cancel is the default','Frozen Training','Not attempted','does not prove','does not replay','Save Note','complete-family']:
        assert term in t['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_duplicate_f1_library_find_return(owner,library,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);before=state(o)
    assert sum(x.key().toString()=='F1' for x in d.findChildren(QShortcut))==1
    capture(d,theme+'-duplicate-guide','01_review_entry');d.activateWindow();d.scope.setFocus();wait_for(d.scope.hasFocus);QTest.keyClick(d.scope,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog;capture(g,theme+'-duplicate-guide','02_exact_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton);wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);l=library[1][-1];assert l._context=='duplicate-review';r=l._reader
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Not attempted');QTest.keyClick(r.find_text,Qt.Key_Return);assert 'Match ' in r.find_status.text();capture(r,theme+'-duplicate-guide','03_find_accounting')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close();assert state(o)==before;capture(d,theme+'-duplicate-guide','04_same_review')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['search','folder','resolve','mark','preview','apply','history','menu','cancel','reject','done','close','escape'])
def test_reading_refuses_before_intent_handoff_cleanup(owner,monkeypatch,marker,route):
    o=owner;d=o.d;before=state(o);c=Reading(d,marker);effects=[]
    monkeypatch.setattr(ui.QFileDialog,'getExistingDirectory',lambda *a:effects.append('folder') or '')
    d._restore_task=NS(cancel=lambda:effects.append('restore'));d._details_task=NS(cancel=lambda:effects.append('details'));d._preview_tasks=[NS(cancel=lambda:effects.append('preview'),is_finished=lambda:False)]
    actions={'search':d.start_search,'folder':d._choose_folder,'resolve':d._resolve_current_choices,'mark':d._mark_distinct,'preview':d._preview_recycle,'apply':lambda:d._apply_recycle(((o.second,NS()),),False),'history':d._open_distinct_history,'menu':lambda:d._image_menu('left'),'cancel':d.cancel_work,'reject':d.reject,'done':lambda:d.done(QDialog.Rejected),'close':d.close,'escape':lambda:QTest.keyClick(d,Qt.Key_Escape)}
    actions[route]();assert d.isVisible() and c.isVisible() and d._task is None and not effects and not o.warnings and state(o)==before
    c.refuse=False;c.close();QTest.qWait(25);assert not effects and not o.attempts and not o.finished
    d._restore_task=None;d._details_task=None;d._preview_tasks=[]


@pytest.mark.parametrize('name',['Edit Image Data…','Organize…','Open Image','Open File Location','Copy File Path'])
def test_menu_activation_rechecks_reading(owner,monkeypatch,name):
    o=owner;d=o.d;effects=[];menu=d._image_menu('left');assert menu is not None
    d.edit_requested.connect(lambda p:effects.append(('edit',p)));d.organize_requested.connect(lambda p:effects.append(('organize',p)))
    monkeypatch.setattr(ui.QDesktopServices,'openUrl',lambda url:effects.append(('open',url.toString())))
    c=Reading(d,'collectigenLearningLibraryOwner');QApplication.clipboard().setText('Generated unchanged clipboard')
    action=next(a for a in menu.actions() if a.text()==name);action.trigger();assert not effects and QApplication.clipboard().text()=='Generated unchanged clipboard'
    c.refuse=False;c.close();QTest.qWait(20);assert not effects
    action.trigger()
    if name=='Copy File Path':assert QApplication.clipboard().text()==str(o.first.path)
    else:assert len(effects)==1
    menu.close()


@pytest.mark.parametrize('mode',['','training','preflight'])
def test_modes_retain_exact_help_and_resolution_authority(qt_test_scope,monkeypatch,mode):
    o=custody.make(qt_test_scope,monkeypatch,mode)
    try:
        assert o.d.training_mode==(mode=='training')
        assert o.d.resolve.isHidden()==(mode=='training') and o.d.history.isHidden()==(mode=='training')
        assert o.d.scope.isEnabled()==(mode=='')
        QTest.mouseClick(o.d.help_button,Qt.LeftButton);assert o.d.help_button._help_dialog is not None and not o.attempts
    finally:
        o.d._settle_learning_reading();custody.cleanup(o)


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_mark(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated duplicate-review note');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-duplicate-note','01_unsaved_note')
    QTest.mouseClick(d.resolve,Qt.LeftButton);assert not o.attempts and d._task is None
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert not o.attempts
    custody.start(o);custody.finish(o);assert o.attempts==['mark'] and o.saved==[o.report];capture(d,theme+'-duplicate-note','02_deliberate_mark_result')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_help_refuses_write_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:duplicates','Generated duplicates','## Compare\n\nReview.','synthetic:G43B')]))
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated Help cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'duplicates');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-duplicate-search','01_delayed_help')
        QTest.mouseClick(d.resolve,Qt.LeftButton);assert not o.attempts and d._task is None;release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not o.attempts;g.close()
        custody.start(o);custody.finish(o);assert o.attempts==['mark'];capture(d,theme+'-duplicate-search','02_deliberate_result_only')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('theme',['dark','light'])
def test_late_reading_retains_known_write_result(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    o=owner;d=o.d;apply_theme(o.scope.app,theme,False);custody.start(o);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated note after accepted mark');monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-duplicate-late','01_late_note')
    custody.finish(o);assert o.saved==[o.report];d.close();assert d.isVisible() and not o.finished and o.attempts==['mark']
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert o.saved==[o.report] and o.attempts==['mark'];capture(d,theme+'-duplicate-late','02_known_result_retained');QTest.mouseClick(d.close_button,Qt.LeftButton);assert o.finished==[QDialog.Rejected]


def test_defensive_reading_during_mark_confirmation_prevents_submission(owner):
    o=owner;children=[]
    def confirm():
        box=QApplication.activeModalWidget();assert isinstance(box,QMessageBox);children.append(Reading(o.d,'collectigenLearningLibraryOwner'));QTest.mouseClick(next(b for b in box.buttons() if b.text()=='Mark Distinct'),Qt.LeftButton)
    QTimer.singleShot(0,confirm);QTest.mouseClick(o.d.resolve,Qt.LeftButton);assert not o.attempts and o.d._task is None
    children[0].refuse=False;children[0].close();QTest.qWait(20);assert not o.attempts


def test_folder_return_rechecks_reading_before_path_intent(owner,monkeypatch):
    o=owner;children=[]
    def choose(*a):children.append(Reading(o.d,'collectigenLearningLibraryOwner'));return 'generated-folder'
    monkeypatch.setattr(ui.QFileDialog,'getExistingDirectory',choose);o.d._choose_folder();assert o.d._folder is None
    children[0].refuse=False;children[0].close();QTest.qWait(20);assert o.d._folder is None


def test_preview_completion_refuses_new_confirmation_without_replay(owner):
    o=owner;d=o.d;c=Reading(d,'collectigenLearningSearchOwner');d._recycle_context=(o.second,)
    d._recycle_preview_ready((o.first,(),()))
    assert d._task is None and d._recycle_context is None and not o.attempts and not o.warnings
    c.refuse=False;c.close();QTest.qWait(20);assert not o.attempts and 'deliberately review' in d.search_status.text()
