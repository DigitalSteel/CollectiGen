"""Detached AI Tag choices; no actual service, acquisition, settings or model run."""
from types import SimpleNamespace as NS
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton,QLabel
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading
from core import WD_TAGGER_MODELS,WD_EVA02_MODEL
from core.dependencies import WD_SETUP_PRESETS


class Service:
    def __init__(self):self.queries=[]
    def wd_component_name(self,model):return 'generated:'+model
    def component(self,name):self.queries.append(name);return NS(installed=name=='generated:'+WD_EVA02_MODEL)


def forbid_real_service(monkeypatch):
    import qt_app.dependency_dialog as ui
    def forbidden(*a,**k):raise AssertionError('Real DependencyService forbidden in G40A')
    monkeypatch.setattr(ui.DependencyService,'__init__',forbidden)


@pytest.fixture(autouse=True)
def no_real_service(monkeypatch):forbid_real_service(monkeypatch)


def make(scope,models=None,votes=1):
    from qt_app.dependency_dialog import WdSetupSelectionDialog
    service=Service();d=WdSetupSelectionDialog(service,models if models is not None else [WD_EVA02_MODEL],votes);scope.show(d,size=(940,700));return NS(d=d,service=service,scope=scope)


@pytest.fixture
def owner(qt_test_scope):
    o=make(qt_test_scope);yield o
    if isValid(o.d):
        for c in o.d.findChildren(Reading):c.refuse=False;c.close()
        o.d._settle_learning_reading();o.d.reject()


class Reading(QDialog):
    def __init__(self,parent,marker):super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def preset(d,index):
    d.preset.setFocus();QTest.keyClick(d.preset,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(d.preset,Qt.Key_Down)
    assert d.preset.currentIndex()==index


def toggle(control):QTest.mouseClick(control,Qt.LeftButton,pos=QPoint(8,control.height()//2))
def state(d):return (d.selected_configuration(),d.summary.text(),tuple((k,c.isChecked()) for k,c in d.model_checks.items()),d.consensus.minimum(),d.consensus.maximum(),d.continue_button.isEnabled())


def test_exact_wd_setup_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in cohort['topics'] if t['topic_id']=='learning:wd-setup-choice')
    assert topic['body']==SECTION_HELP['wd-setup-choice'] and LEARNING_CONTEXT_TOPICS['wd-setup-choice']==topic['topic_id'] and set(topic['links'])<={t['topic_id'] for t in cohort['topics']}
    for term in ['Nothing is downloaded or run here','not a settings save','One selected model','independent multi-model','not a fresh benchmark','does not replay','actual download']:assert term in topic['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_preset_exact_f1_library_find_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;preset(d,d.preset.findData('balanced'));before=state(d)
    assert len(d.findChildren(QShortcut))==1 and d.continue_button.property('primary')
    capture(d,theme+'-wd-guide','01_balanced_choices')
    d.activateWindow();d.preset.setFocus();wait_for(d.preset.hasFocus);QTest.keyClick(d.preset,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None);g=d.help_button._help_dialog
    capture(g,theme+'-wd-guide','02_exact_choice_guide');QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);l=library[1][-1];r=l._reader;assert l._context=='wd-setup-choice'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not a settings save');QTest.keyClick(r.find_text,Qt.Key_Return);assert 'Match ' in r.find_status.text();capture(r,theme+'-wd-guide','03_find_acquisition_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);l.close();g.close();assert state(d)==before
    capture(d,theme+'-wd-guide','04_same_configuration_returned');assert len(owner.service.queries)==len(WD_TAGGER_MODELS)


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['continue','done','reject','close','escape'])
def test_reading_refuses_result_without_replay(owner,marker,route):
    d=owner.d;c=Reading(d,marker);before=state(d);results=[];d.finished.connect(results.append)
    if route=='continue':QTest.mouseClick(d.continue_button,Qt.LeftButton)
    elif route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    else:getattr(d,route)()
    assert not results and d.isVisible() and c.isVisible() and state(d)==before
    preset(d,d.preset.findData('balanced'));changed=state(d);assert changed!=before
    c.refuse=False;c.close();QTest.qWait(25);assert not results and state(d)==changed
    QTest.mouseClick(d.continue_button,Qt.LeftButton);assert results==[QDialog.Accepted]


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_continue(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;preset(d,d.preset.findData('balanced'));before=state(d);g,l=reading(d,library);l._reader.close();l.note.setPlainText('Generated model-choice reading note');results=[];d.accepted.connect(lambda:results.append(d.selected_configuration()))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);capture(l,theme+'-wd-note','01_unsaved_note');QTest.mouseClick(d.continue_button,Qt.LeftButton);assert not results and state(d)==before
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25);assert not results
    capture(d,theme+'-wd-note','02_deliberate_continue_ready');QTest.mouseClick(d.continue_button,Qt.LeftButton);assert results==[before[0]]


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_choice_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);d=owner.d;before=state(d);results=[];d.finished.connect(results.append)
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('generated:wd','Generated model choice','## Models\n\nReview.','synthetic:G40A')]));entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated search cancellation')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'models');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100);assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-wd-search','01_delayed_search')
        QTest.mouseClick(d.continue_button,Qt.LeftButton);assert not results and state(d)==before;release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not results;g.close();capture(d,theme+'-wd-search','02_no_choice_replay')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('key',list(WD_SETUP_PRESETS))
def test_preset_ids_and_votes_return_only_explicit_choice(owner,key):
    d=owner.d;preset(d,d.preset.findData(key));ids,votes,label=d.selected_configuration();spec=WD_SETUP_PRESETS[key]
    assert set(ids)==set(spec.model_ids) and votes==spec.consensus_minimum and label==spec.label
    results=[];d.accepted.connect(lambda:results.append(d.selected_configuration()));QTest.mouseClick(d.continue_button,Qt.LeftButton);assert results==[(ids,votes,label)]


@pytest.mark.parametrize('theme',['dark','light'])
def test_custom_empty_and_status_labels(owner,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;labels=[x.text() for x in d.findChildren(QLabel)];assert 'Installed' in labels and 'Download required' in labels
    for c in d.model_checks.values():
        if c.isChecked():toggle(c)
    assert not d.continue_button.isEnabled() and d.selected_configuration()[0]==() and d.preset.currentData()=='custom';assert d.summary.text()=='No models selected. Choose at least one model to continue.';capture(d,theme+'-wd-custom','01_no_models_continue_disabled')
    for c in list(d.model_checks.values())[:2]:toggle(c)
    d.consensus.setFocus();QTest.keyClick(d.consensus,Qt.Key_Up);assert d.consensus.maximum()==2 and d.consensus.value()==2
    capture(d,theme+'-wd-custom','02_custom_votes_and_status');assert len(d.selected_configuration()[0])==2


def test_unknown_initial_ids_fallback_and_vote_clamp(qt_test_scope):
    o=make(qt_test_scope,['unknown'],99);assert o.d.selected_configuration()[0]==(WD_EVA02_MODEL,) and o.d.consensus.value()==1;o.d.close()


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_plain_guide_settles_before_result(owner,result):
    d=owner.d;QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;d.done(result);assert d.result()==result and not d.isVisible() and (not isValid(g) or not g.isVisible())
