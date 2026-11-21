"""Chooser-only generated profile/preview and real temporary Learning; no writer."""
from dataclasses import dataclass,replace
from types import SimpleNamespace as NS
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QMessageBox,QPushButton
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


@dataclass(frozen=True)
class Profile:
    profile_id:str
    name:str
    version:int=1
    description:str='Generated projection;no file access.'
    target_model_family:str='Generated target'
    target_model_version:str='fixture'
    caption_strategy:str='confirmed facts'
    maximum_content_rating:str='explicit'
    separator:str=', '
    fail:bool=False
    def with_maximum_content_rating(self,rating):return replace(self,maximum_content_rating=rating)
    def project(self,annotation,characters,knowledge):
        if self.fail:raise RuntimeError('Generated preview unavailable')
        selected=annotation.facts[:1] if self.profile_id.startswith('user.') else annotation.facts
        decisions=[NS(action='emit' if f in selected else 'omit',source_value=f,output=f if f in selected else '',source='Generated confirmed fact',reason='Generated explicit strategy') for f in annotation.facts]
        return NS(render=lambda separator:separator.join(selected),decisions=decisions)


class Store:
    def __init__(self):
        self.values=[Profile('builtin.generated','All generated facts'),Profile('user.generated','My concise strategy',version=3)]
        self.profiles_by_id={'user.generated':self.values[1]};self.loads=0;self.saved=0
    def all_profiles(self):return tuple(self.values)
    def resolve(self,identity):return next(p for p in self.values if p.profile_id==identity)
    def load(self):self.loads+=1


@pytest.fixture
def owner(qt_test_scope):
    from qt_app.dataset_page import _TrainingTXTExportDialog
    store=Store();annotation=NS(facts=('generated blue eyes','generated silver hair'))
    d=_TrainingTXTExportDialog(NS(annotation=annotation),None,NS(),'safe',profile_store=store)
    qt_test_scope.show(d,size=(960,700));yield NS(d=d,store=store,annotation=annotation,scope=qt_test_scope)
    if isValid(d):
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        d._settle_learning_reading();d.reject()


class Reading(QDialog):
    def __init__(self,parent,marker='collectigenLearningLibraryOwner'):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def action(d,text):return next(b for b in d.findChildren(QPushButton) if b.text()==text)


def choose(d,index):
    d.profile_choice.setFocus();QTest.keyClick(d.profile_choice,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(d.profile_choice,Qt.Key_Down)
    assert d.profile_choice.currentIndex()==index


def snapshot(d):return (d.profile_choice.currentData(),d.selected_profile(),d.preview.toPlainText(),tuple(tuple(d.explanations.topLevelItem(i).text(c) for c in range(5)) for i in range(d.explanations.topLevelItemCount())))


def test_exact_training_txt_profile_topic_and_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in cohort['topics'] if t['topic_id']=='learning:training-txt-profile')
    assert topic['body']==SECTION_HELP['training-txt-profile'] and LEARNING_CONTEXT_TOPICS['training-txt-profile']==topic['topic_id']
    for term in ['first selected image only','maximum content rating','independent','already saved','does not export','whole batch','backup','Image Knowledge','not Undo Profile Save','deliberately retry','does not repeat']:assert term in topic['body'],term


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_profile_choice_exact_f1_library_find_and_return(owner,library,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;before_facts=owner.annotation.facts
    assert len(d.findChildren(QShortcut))==1
    assert d.selected_profile().maximum_content_rating=='safe' and 'generated silver hair' in d.preview.toPlainText()
    capture(d,theme+'-profile-guide','01_first_image_projection')
    choose(d,1);before=snapshot(d)
    assert before[0]=='user.generated' and before[1].version==3 and 'v3' in d.profile_choice.currentText()
    assert d.preview.toPlainText()=='generated blue eyes' and d.explanations.topLevelItem(1).text(0)=='Omit'
    assert owner.annotation.facts==before_facts
    d.activateWindow();d.profile_choice.setFocus();wait_for(d.profile_choice.hasFocus)
    QTest.keyClick(d.profile_choice,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    g=d.help_button._help_dialog;assert g.windowTitle()=='Training TXT Profile Choice Help'
    capture(g,theme+'-profile-guide','02_exact_profile_choice_guide')
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    l=library[1][-1];r=l._reader;assert l._context=='training-txt-profile'
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'first selected image only');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert 'Match ' in r.find_status.text();capture(r,theme+'-profile-guide','03_find_first_image_boundary')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton)
    l.close();g.close();assert snapshot(d)==before and not owner.store.saved
    capture(d,theme+'-profile-guide','04_same_chosen_profile_returned')


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['accept','done','reject','close','escape','manager'])
def test_reading_refuses_result_and_manager_before_any_call(owner,monkeypatch,marker,route):
    import qt_app.dataset_page as ui
    d=owner.d;choose(d,1);child=Reading(d,marker);before=snapshot(d);results=[];managers=[]
    d.finished.connect(results.append);monkeypatch.setattr(ui,'ExportProfileManagerDialog',lambda *a,**k:managers.append(a))
    if route=='done':d.done(QDialog.Accepted)
    elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
    elif route=='manager':QTest.mouseClick(d.manage_profiles_button,Qt.LeftButton)
    else:getattr(d,route)()
    assert d.isVisible() and child.isVisible() and not results and not managers and snapshot(d)==before
    # Explicit local choice remains available even while reading refuses effects.
    choose(d,0);assert d.selected_profile().profile_id=='builtin.generated'
    child.refuse=False;child.close();QTest.qWait(25);assert not results and not managers
    d.reject();assert results==[QDialog.Rejected]


@pytest.mark.parametrize('theme',['dark','light'])
def test_real_note_refusal_then_deliberate_continue(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme,False);d=owner.d;choose(d,1);before=snapshot(d);g,l=reading(d,library);l._reader.close()
    l.note.setPlainText('Generated Training TXT profile note');results=[];d.accepted.connect(lambda:results.append(d.selected_profile()))
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    capture(l,theme+'-profile-note','01_unsaved_independent_note')
    QTest.mouseClick(action(d,'Continue…'),Qt.LeftButton);assert not results and d.isVisible() and snapshot(d)==before
    QTest.mouseClick(l.save_note_button,Qt.LeftButton);wait_for(lambda:l._task is None and not l._note_dirty());l.close();g.close();QTest.qWait(25)
    assert not results;capture(d,theme+'-profile-note','02_deliberate_continue_ready')
    QTest.mouseClick(action(d,'Continue…'),Qt.LeftButton)
    assert len(results)==1 and results[0].profile_id=='user.generated' and results[0].maximum_content_rating=='safe' and not owner.store.saved


@pytest.mark.parametrize('theme',['dark','light'])
def test_saved_manager_choice_is_independent_of_chooser_cancel(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.dataset_page as ui
    apply_theme(owner.scope.app,theme,False);d=owner.d;calls=[]
    class Manager(QDialog):
        def __init__(self,*a,**k):super().__init__(d);calls.append(k['current_profile_id'])
        def exec(self):
            owner.store.values[1]=replace(owner.store.values[1],version=4,name='My saved revision')
            owner.store.profiles_by_id['user.generated']=owner.store.values[1];owner.store.saved+=1;return QDialog.Accepted
        def selected_profile_id(self):return 'user.generated'
    monkeypatch.setattr(ui,'ExportProfileManagerDialog',Manager)
    QTest.mouseClick(d.manage_profiles_button,Qt.LeftButton)
    assert calls==['builtin.generated'] and owner.store.saved==1 and owner.store.loads==1
    assert d.selected_profile().version==4 and d.profile_choice.currentData()=='user.generated'
    capture(d,theme+'-profile-manager','01_known_independent_profile_result')
    QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
    assert owner.store.saved==1 and owner.store.values[1].version==4 and len(calls)==1


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_help_search_refuses_manager_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    import qt_app.dataset_page as ui
    import qt_app.learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    apply_theme(owner.scope.app,theme,False);d=owner.d;choose(d,1);before=snapshot(d);managers=[]
    monkeypatch.setattr(ui,'ExportProfileManagerDialog',lambda *a,**k:managers.append(a))
    topics=help_guide_topics([('generated:profile','Generated profile','## Profile\n\nFirst image.','synthetic:G37A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Generated delayed search')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in g.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=g._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'profile');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-profile-search','01_delayed_profile_search')
        QTest.mouseClick(d.manage_profiles_button,Qt.LeftButton);assert not managers and snapshot(d)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(25);assert not managers
        g.close();capture(d,theme+'-profile-search','02_no_manager_replay')
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)


@pytest.mark.parametrize('result',[QDialog.Accepted,QDialog.Rejected])
def test_plain_guide_settles_before_result(owner,result):
    d=owner.d;QTest.mouseClick(d.help_button,Qt.LeftButton);g=d.help_button._help_dialog;assert g.isVisible()
    d.done(result);assert d.result()==result and not d.isVisible() and (not isValid(g) or not g.isVisible())


def test_empty_and_unavailable_preview_do_not_claim_batch_export(owner):
    d=owner.d;owner.annotation.facts=();choose(d,1)
    assert 'produces no training TXT' in d.preview.toPlainText()
    owner.store.values[0]=replace(owner.store.values[0],fail=True);choose(d,0)
    assert d.preview.toPlainText()=='Preview unavailable: Generated preview unavailable'
    assert d.explanations.topLevelItemCount()==0 and not owner.store.saved
