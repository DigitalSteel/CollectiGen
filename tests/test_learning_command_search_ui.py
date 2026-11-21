"""Generated commands/fake consumers only; no actual shell, catalog or job."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QPushButton,QVBoxLayout
from shiboken6 import isValid
from qt_app import command_bar as ui
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@pytest.fixture
def safe(monkeypatch):
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    return NS(calls=[],ready=True,dialog=None)


def show(scope,h,kind='action'):
    command=ui.UiCommand('generated','Generated Review','Review',callback=lambda:h.calls.append((h.dialog.result(),h.dialog.isVisible())),enabled=lambda:h.ready,reason='Select generated work first.',context='Generated',description='Review generated work separately.',reveal=kind=='reveal',search_scope=kind=='scope')
    d=ui.CommandSearchDialog([command],'Generated',query='Generated');h.dialog=d;scope.show(d,size=(700,480));return d,command


def note(d,fixture):
    guide,lib=reading(d,fixture);lib._reader.close();lib.note.setPlainText('Generated command note');return guide,lib


def settle(guide,lib):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert not lib._note_dirty();lib.close();guide.close()


def test_exact_command_guide_and_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());t=next(t for t in d['topics'] if t['topic_id']=='learning:command-search')
    assert t['body']==SECTION_HELP['command-search'] and LEARNING_CONTEXT_TOPICS['command-search']==t['topic_id']
    for text in ['Action','Show Location','Search workspace','Unavailable','Save Note','deferred','once','No match','does not run it']:assert text in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('kind',['action','reveal','scope'])
def test_visible_reading_returns_to_one_accepted_dispatch(qt_test_scope,library,safe,theme,kind):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d,c=show(qt_test_scope,h,kind);group=theme+'-'+kind
    assert ('Search workspace' if kind=='scope' else 'Location' if kind=='reveal' else 'Action') in d.results.item(0).text()
    assert d.open_button.text()==('Show Location' if kind=='reveal' else 'Open')
    capture(d,group,'01_command_kind');before=(d.search.text(),d.results.currentItem().data(Qt.UserRole),d.detail.text())
    d.activateWindow();d.search.setFocus();QTest.keyClick(d,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);capture(d.help_button._help_dialog,group,'02_exact_command_guide')
    guide,lib=reading(d,library);assert lib._context=='command-search';reader=lib._reader
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Show Location');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text();capture(reader,group,'03_find_consequence')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close()
    assert (d.search.text(),d.results.currentItem().data(Qt.UserRole),d.detail.text())==before and not h.calls
    QTest.mouseClick(d.open_button,Qt.LeftButton);wait_for(lambda:len(h.calls)==1);assert h.calls==[(QDialog.Accepted,False)]
    d.activate_current();d.accept();qt_test_scope.settle();assert len(h.calls)==1


@pytest.mark.parametrize('route',['open','enter','activate','accept','done','reject','close','escape'])
def test_note_refuses_completion_and_never_queues_dispatch(qt_test_scope,library,safe,route):
    h=safe;d,c=show(qt_test_scope,h);g,l=note(d,library);finished=[];d.finished.connect(finished.append)
    if route=='open':QTest.mouseClick(d.open_button,Qt.LeftButton)
    elif route=='enter':QTest.keyClick(d.search,Qt.Key_Return)
    elif route=='activate':d.activate_current()
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':d.activateWindow();QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    qt_test_scope.settle();assert d.isVisible() and not finished and not h.calls and not d._dispatch_scheduled
    settle(g,l);qt_test_scope.settle();assert not h.calls
    QTest.mouseClick(d.open_button,Qt.LeftButton);wait_for(lambda:len(h.calls)==1);assert finished==[QDialog.Accepted]


def test_reading_opened_after_preflight_refuses_accept_and_timer(qt_test_scope,library,safe):
    h=safe;d,c=show(qt_test_scope,h);read=[]
    def available():
        if not read:read.append(note(d,library))
        return True
    c.enabled=available;d.activate_current();qt_test_scope.settle();assert d.isVisible() and not h.calls and not d._dispatch_scheduled
    c.enabled=lambda:True;settle(*read[0]);qt_test_scope.settle();assert not h.calls
    QTest.mouseClick(d.open_button,Qt.LeftButton);wait_for(lambda:len(h.calls)==1)


def test_existing_gate_rechecks_after_close_without_replay(qt_test_scope,safe):
    h=safe;d,c=show(qt_test_scope,h);d.finished.connect(lambda _result:setattr(h,'ready',False));QTest.mouseClick(d.open_button,Qt.LeftButton);qt_test_scope.settle()
    assert d.result()==QDialog.Accepted and not d.isVisible() and not h.calls and d._dispatch_scheduled
    h.ready=True;d.activate_current();qt_test_scope.settle();assert not h.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_empty_and_unavailable_offer_recovery_without_activation(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;d,c=show(qt_test_scope,h);h.ready=False;d.refresh_results();assert not d.open_button.isEnabled() and d.detail.text()==c.reason
    capture(d,theme+'-states','01_unavailable_reason');QTest.keyClick(d.search,Qt.Key_Return);assert not h.calls
    d.search.setText('No matching generated command');assert not d.open_button.isEnabled() and 'shorter phrase' in d.detail.text();capture(d,theme+'-states','02_empty_recovery')
    QTest.mouseClick(d.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);qt_test_scope.settle();assert not h.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_dialog_controller_reveals_without_running_source(qt_test_scope,safe,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);h=safe;parent=QDialog();layout=QVBoxLayout(parent);source=QPushButton('Generated Review');source.clicked.connect(lambda:h.calls.append('source'));layout.addWidget(source)
    controller=ui.DialogCommandController(parent,'Generated dialog',[ui.UiCommand('generated','Generated Review','Review',source=source)],groups=['Review']);qt_test_scope.show(parent,size=(900,500));controller.open_search(query='Generated Review');d=controller._search_dialog
    assert 'does not run it' in d.scope.text() and d.open_button.text()=='Show Location';capture(d,theme+'-controller','01_local_reveal_scope');QTest.mouseClick(d.open_button,Qt.LeftButton);qt_test_scope.settle();assert not h.calls and parent.isVisible()
    capture(parent,theme+'-controller','02_revealed_source');QTest.mouseClick(source,Qt.LeftButton);assert h.calls==['source']


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_guide_search_refuses_and_returns_without_queued_command(qt_test_scope,library,monkeypatch,safe,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    apply_theme(qt_test_scope.app,theme,False);h=safe;d,c=show(qt_test_scope,h);guide,lib=reading(d,library);lib._reader.close();lib.close();entered,release=Event(),Event()
    topics=help_guide_topics([('synthetic:commands','Generated commands','## Commands\n\nReview.','synthetic:G30A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated guide-search return')
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'Commands');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert 'Elapsed 1' in search.activity_scope.text() and search.activity.active;capture(search,theme+'-search','01_delayed_guide_search')
        QTest.mouseClick(d.open_button,Qt.LeftButton);assert not h.calls and not d._dispatch_scheduled and d.isVisible();release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert not h.calls;capture(d,theme+'-search','02_no_replayed_command')
        QTest.mouseClick(d.open_button,Qt.LeftButton);wait_for(lambda:len(h.calls)==1)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
