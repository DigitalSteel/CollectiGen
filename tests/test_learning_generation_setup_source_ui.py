"""First setup source decision over explicit metadata;no catalog or image IO."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import json
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import generation_setup_source_dialog as owner
from test_learning_setup_export_review_ui import Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_category_creation_ui import source_app
from test_learning_model_file_review_ui import open_library


def records():
    character=SimpleNamespace(id='synthetic-character',name='Silver Fox',aliases=('bright fox',))
    outfit=SimpleNamespace(id='synthetic-outfit',name='Blue Coat',aliases=('azure coat',))
    return SimpleNamespace(characters={character.id:character},outfits={outfit.id:outfit},character_label=lambda identity:'Silver Fox / Synthetic World')


@contextmanager
def actor(scope,provider=None):
    d=owner.GenerationSetupSourceDialog(records() if provider is None else provider);results=[];d.finished.connect(results.append)
    scope.show(d,size=(620,360))
    try:yield SimpleNamespace(d=d,results=results,scope=scope)
    finally:
        if isValid(d):
            for child in d.findChildren(QDialog):
                if hasattr(child,'refuse'):child.refuse=False;child.close()
                if hasattr(child,'_note_baseline'):child._note_baseline=child.note.toPlainText()
            d.close();scope.settle(2)


def choose(d,kind):
    getattr(d,kind).click()
    if kind!='manual':d.identity.setCurrentIndex(1)


@pytest.mark.parametrize('route',['accept','reject','done-accept','done-reject','close','escape'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_all_results_wait_for_reading_and_deliver_once(qt_test_scope,route,marker):
    with actor(qt_test_scope) as o:
        r=Reading(o.d,marker)
        def complete():
            if route.startswith('done'):o.d.done(QDialog.Accepted if route=='done-accept' else QDialog.Rejected)
            elif route=='escape':QTest.keyClick(o.d,Qt.Key_Escape)
            else:getattr(o.d,route)()
        complete();assert o.d.isVisible() and not o.results
        r.refuse=False;r.close();complete()
        assert len(o.results)==1
        o.d.accept();o.d.reject();assert len(o.results)==1


@pytest.mark.parametrize('kind',['character','outfit'])
def test_source_refusal_precedes_lazy_read_and_preserves_previous_rows(qt_test_scope,kind):
    calls=[]
    def load():calls.append(True);return records()
    with actor(qt_test_scope,load) as o:
        before=(o.d.identity.count(),o.d.identity.currentData(),o.d.note.text())
        r=Reading(o.d,'collectigenLearningLibraryOwner');getattr(o.d,kind).click()
        assert not calls and o.d.source_kind=='manual'
        assert before==(o.d.identity.count(),o.d.identity.currentData(),o.d.note.text())
        r.refuse=False;r.close();getattr(o.d,kind).click()
        assert calls==[True] and o.d.source_kind==kind


@pytest.mark.parametrize('late',['reading','destroy','provider','choice'])
def test_raw_provider_return_precedes_late_projection_decision(qt_test_scope,late):
    value=records();state={};calls=[]
    def load():
        calls.append(True);d=state['d']
        if late=='reading':Reading(d,'collectigenLearningLibraryOwner')
        elif late=='destroy':delete(d)
        elif late=='provider':d._load_characters=lambda:records()
        else:d.manual.click()
        return value
    with actor(qt_test_scope,load) as o:
        state['d']=o.d;o.d.character.click()
        assert o.d._source_returns==((load,value),) and not o.results and calls==[True]
        if late=='destroy':assert not isValid(o.d);return
        assert o.d.source_kind=='manual'
        if late=='provider':assert o.d._characters is None
        else:assert o.d._characters is value


@pytest.mark.parametrize('kind',['character','outfit'])
def test_exact_choice_is_required_and_frozen_only_at_final_result(qt_test_scope,kind):
    with actor(qt_test_scope) as o:
        getattr(o.d,kind).click();o.d.accept();assert not o.results
        assert not o.d.buttons.button(QDialogButtonBox.Ok).isEnabled()
        o.d.identity.setCurrentIndex(1);expected=o.d.identity.currentData();source=o.d.characters
        o.d.identity.setEditText('Unsupported custom identity');o.d.accept();assert not o.results
        o.d.identity.setCurrentIndex(0);o.d.identity.setCurrentIndex(1);o.d.accept()
        assert o.results==[QDialog.Accepted] and o.d.selected_identity==expected
        o.d.manual.click();o.d._characters=records()
        assert o.d.source_kind==kind and o.d.selected_identity==expected and o.d.characters is source


@pytest.mark.parametrize('change',['identity','provider','records','reentrant'])
def test_final_reading_rechecks_current_choice_and_reentrance(qt_test_scope,monkeypatch,change):
    from qt_app import learning_help_search as helper
    with actor(qt_test_scope) as o:
        choose(o.d,'character');calls=[]
        def settle(_):
            calls.append(True)
            if change=='identity':o.d.identity.setCurrentIndex(0)
            elif change=='provider':o.d._load_characters=lambda:records()
            elif change=='records':o.d._characters.characters.clear()
            else:o.d.accept()
            return True
        monkeypatch.setattr(helper,'close_learning_libraries',settle);o.d.accept()
        assert len(calls)==1 and bool(o.results)==(change=='reentrant')
        if change in ['identity','records']:
            assert not o.d.buttons.button(QDialogButtonBox.Ok).isEnabled()
        if change=='records':
            assert 'Choose a current' in o.d.note.text()


def test_provider_cannot_complete_its_own_pending_source_decision(qt_test_scope):
    state={}
    def load():state['d'].reject();return records()
    with actor(qt_test_scope,load) as o:
        state['d']=o.d;o.d.character.click()
        assert not o.results and o.d.source_kind=='character'


def test_guide_body_context_authority_and_prior_topics_are_exact():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from test_learning_bundled_topics import _assert_source_boundary
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());a=c['topics'][-1]
    assert a['topic_id']=='learning:generation-setup-source'
    assert a['body']==SECTION_HELP['generation-setup-source']==json.loads(Path('docs/LEARNING_GENERATION_SETUP_SOURCE_PLAN.json').read_bytes())['children']['LRN-01G73A']['new_guide']['body']
    assert LEARNING_CONTEXT_TOPICS['generation-setup-source']==a['topic_id'];_assert_source_boundary(a)
    prior=json.loads(Path('.tmp/lrn-full/g73/preimage/resources/learning/bundled_topics.json').read_bytes());assert c['topics'][:-1]==prior['topics']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_manual_identity_help_library_and_return(source_app,qt_test_scope,library,theme):
    from qt_app.theme import apply_theme
    with actor(qt_test_scope) as o:
        d=o.d;apply_theme(qt_test_scope.app,theme,False);group=theme+'-setup-source'
        capture(d,group,'01_manual');d.manual.setFocus();QTest.keyClick(d.manual,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;guide.resize(900,500);qt_test_scope.settle(2);capture(guide,group,'02_help');guide.close()
        guide,lib=open_library(d,library);reader=lib._reader;reader.resize(900,500);qt_test_scope.settle(2)
        assert lib._current.topic.topic_id=='learning:generation-setup-source'
        bar=reader.guide.verticalScrollBar();bar.setValue(0);n=0
        while True:
            capture(reader,group,f'03_article_{n:02d}');n+=1
            if bar.value()==bar.maximum():break
            bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'manual');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find');reader.close();qt_test_scope.settle(2);lib.resize(900,500);qt_test_scope.settle(2);capture(lib,group,'05_library')
        lib.close();guide.close();wait_for(lambda:not isValid(lib) or not lib.isVisible())
        complete_visible_choices(o,group)


def complete_visible_choices(o,group):
    d=o.d;d.activateWindow();wait_for(d.isActiveWindow)
    QTest.mouseClick(d.character,Qt.LeftButton,pos=QPoint(8,d.character.height()//2));assert d.source_kind=='character'
    d.identity.setFocus();wait_for(d.identity.hasFocus);d.identity.showPopup();view=d.identity.view();index=d.identity.model().index(1,0)
    o.scope.settle(3);wait_for(lambda:view.isVisible() and not view.visualRect(index).isEmpty())
    QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(index).center());o.scope.settle(2)
    assert d.selected_identity=='synthetic-character';capture(d,group,'06_character')
    QTest.mouseClick(d.outfit,Qt.LeftButton,pos=QPoint(8,d.outfit.height()//2));assert d.source_kind=='outfit';d.identity.setFocus();QTest.keyClick(d.identity,Qt.Key_Down);o.scope.settle(2)
    assert d.selected_identity=='synthetic-outfit';capture(d,group,'07_outfit')
    QTest.mouseClick(d.buttons.button(QDialogButtonBox.Ok),Qt.LeftButton)
    assert o.results==[QDialog.Accepted] and d.source_kind=='outfit'


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_identity_choices_and_result(source_app,qt_test_scope,theme):
    from qt_app.theme import apply_theme
    with actor(qt_test_scope) as o:
        apply_theme(qt_test_scope.app,theme,False);capture(o.d,theme+'-setup-source','01_current_manual');complete_visible_choices(o,theme+'-setup-source')


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('state',['empty','unavailable'])
def test_visible_optional_source_failure_keeps_manual(source_app,qt_test_scope,theme,state):
    from qt_app.theme import apply_theme
    calls=[]
    def load():
        calls.append(True)
        if state=='unavailable':raise OSError('Synthetic source unavailable')
        return SimpleNamespace(characters={},outfits={},character_label=lambda _:None)
    with actor(qt_test_scope,load) as o:
        apply_theme(qt_test_scope.app,theme,False)
        QTest.mouseClick(o.d.character,Qt.LeftButton,pos=QPoint(8,o.d.character.height()//2));o.scope.settle(2)
        assert calls==[True] and not o.d.buttons.button(QDialogButtonBox.Ok).isEnabled()
        assert ('Tag Encyclopedia' if state=='empty' else 'could not be read') in o.d.note.text()
        capture(o.d,theme+'-setup-source','08_'+state)
        QTest.mouseClick(o.d.manual,Qt.LeftButton,pos=QPoint(8,o.d.manual.height()//2))
        QTest.mouseClick(o.d.buttons.button(QDialogButtonBox.Ok),Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and o.d.source_kind=='manual' and calls==[True]


def test_isolated_note_save_then_deliberate_continue(qt_test_scope,library,monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    with actor(qt_test_scope) as o:
        guide,lib=open_library(o.d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic first setup decision note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a:QMessageBox.Cancel);o.d.accept();assert not o.results
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.results;lib.close();guide.close();o.d.accept();assert o.results==[QDialog.Accepted] and o.d.source_kind=='manual'
