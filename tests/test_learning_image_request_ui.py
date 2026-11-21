"""Source-free image-request reading with only owned temporary plan persistence."""
from pathlib import Path
from types import SimpleNamespace as NS
from threading import Event
import copy,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QFileDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from test_generation_character_setup_ui import _Jobs as ImmediateJobs
from test_learning_focused_help_ui import library,wait_for,capture

METHODS=['_choose_save','_choose_load','_choose_export','_choose_setup','save_recipe','load_recipe',
         'check_connection','bind_local_model','find_selected_model','prepare_request','submit_reviewed','_check_model_readiness']


class OwnedJobs(ImmediateJobs):
    def submit_observed(self,name,call,listener,**kwargs):
        assert name in ['Generation dialog: autosave','Generation dialog: save','Generation dialog: export','Generation dialog: load'],name
        return super().submit_observed(name,call,listener,**kwargs)


def make(scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    import core.generation_execution as execution
    import core.generation_saved_work as saved
    from qt_app.generation_dialog import GenerationDialog
    repo=Path(__file__).resolve().parents[1];root=(tmp_path/'synthetic-request').resolve()
    assert root.is_relative_to(repo) and not root.exists()
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    def forbidden(*a,**k):raise AssertionError('Actual execution/model/connection boundary forbidden in G51A')
    monkeypatch.setattr(execution,'GenerationExecutionService',forbidden);monkeypatch.setattr(execution,'SwarmLocalAdapter',forbidden)
    original=saved.new_draft_path
    def checked(path):assert Path(path).resolve()==root;return original(path)
    monkeypatch.setattr(saved,'new_draft_path',checked)
    jobs=OwnedJobs();d=GenerationDialog(jobs,storage_root=root,registry=None,source_record=None,source_identity={},
        source_current_provider=None,source_image_provider=None,source_image_bytes=None,settings=NS(),prompt_knowledge=None,
        characters=(),outfits=(),knowledge_fragments=(),ingest_history=None,swarm_preset_service=None)
    assert d._draft_path.resolve().is_relative_to(root) and not root.exists() and jobs.calls==0
    scope.show(d,size=(1100,880))
    return NS(d=d,root=root,jobs=jobs,scope=scope)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    d=o.d
    if isValid(d):
        # Fixture teardown only:all paths are owned,no backend work exists.
        d._draft_timer.stop();d._draft_saved_digest=d.plan.digest;d._draft_save_error=False
        d._sync_advanced_json_from_plan(force=True);d.reject()


def state(d):
    return (copy.deepcopy(d.plan.to_dict()),d.tabs.currentIndex(),d.positive.toPlainText(),d.advanced_json.toPlainText(),
            d._generation,d._shutdown_requested,d.manual_connection.isChecked(),d.status.text(),
            d.prepared,d.binding,dict(d._pending),d._draft_close_pending,d._draft_close_workspace)


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,e):
        if self.refuse:e.ignore()
        else:super().closeEvent(e)


def read(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def tab(d,index):
    bar=d.tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(index).center());assert d.tabs.currentIndex()==index


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        old=bar.value();bar.setValue(min(bar.maximum(),old+max(1,int(bar.pageStep()*.8))));QTest.qWait(15)
        assert bar.value()>old and n<40


def test_exact_image_request_article_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-request')
    assert a['body']==SECTION_HELP['generation-request'] and LEARNING_CONTEXT_TOPICS['generation-request']==a['topic_id']
    for phrase in ['automatic draft saving','Save Note','prepared result','no refused action is replayed']:assert phrase.casefold() in a['body'].casefold()


def test_constructor_has_only_explicit_owned_source_free_authority(owner):
    d=owner.d;assert d.plan.source is None and d.registry is None and not owner.root.exists()
    assert d._draft_timer.isActive() and d.tabs.count()==5 and not d._pending


@pytest.mark.parametrize('method',METHODS)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_twelve_preflights_precede_named_effects_and_never_replay(owner,monkeypatch,method,marker):
    d=owner.d;calls=[]
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:calls.append('save picker') or ('',''))
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a,**k:calls.append('open picker') or ('',''))
    child=Reading(d,marker);before=state(d);assert getattr(d,method)() is None
    assert state(d)==before and not calls and owner.jobs.calls==0 and not owner.root.exists()
    child.refuse=False;child.close();QTest.qWait(20)
    assert state(d)==before and not calls and owner.jobs.calls==0 and not owner.root.exists()


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_image_request_f1_full_guide_return_and_advanced_draft(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);group=theme+'-image-request-guide'
    d.positive.setFocus();QTest.keyClicks(d.positive,'Synthetic image request');before=state(d)
    capture(d,group,'01_request_draft');d.activateWindow();d.positive.setFocus();wait_for(d.positive.hasFocus)
    QTest.keyClick(d.positive,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;assert guide.windowTitle()=='Image Request Help';scroll(guide.guide,guide,group,'02_help')
    guide.close();guide,lib=read(d,library);assert lib._context=='generation-request';reader=lib._reader
    scroll(reader.guide,reader,group,'03_reader')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'automatic draft');QTest.keyClick(reader.find_text,Qt.Key_Return);assert reader.guide.textCursor().hasSelection()
    reader.close();lib.close();guide.close();assert state(d)==before
    tab(d,2);d.advanced_json.setFocus();QTest.keyClick(d.advanced_json,Qt.Key_End,Qt.ControlModifier);QTest.keyClicks(d.advanced_json,' ')
    advanced=d.advanced_json.toPlainText();capture(d,group,'04_advanced_draft');tab(d,0)
    assert d.positive.toPlainText()=='Synthetic image request' and d.advanced_json.toPlainText()==advanced
    assert d._draft_timer.isActive() and d.prepared is None and d.adapter is None


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('route',['save','export'])
def test_failed_note_holds_named_file_action_then_canonical_retry_readback(owner,monkeypatch,library,theme,route):
    from qt_app.theme import apply_theme
    from core.generation_planning import load_plan
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.positive.setFocus();QTest.keyClicks(d.positive,'Owned saved request')
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic request reading note')
    original=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note destination unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    target=owner.root/(route+'-request.json');calls=[]
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:calls.append('picker') or (str(target),''))
    QTest.mouseClick(d.more_draft_actions_button,Qt.LeftButton)
    action=d.save_button if route=='save' else d.export_button;QTest.mouseClick(action,Qt.LeftButton)
    assert not calls and not target.exists();group=theme+'-image-request-note-'+route;capture(lib,group,'01_failed_note_refuses_named_action')
    monkeypatch.setattr(library[0],'save_note',original)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-request')=='Synthetic request reading note';lib.close();guide.close();QTest.qWait(20)
    assert not target.exists() and not calls
    QTest.mouseClick(action,Qt.LeftButton);wait_for(lambda:target.exists() and not d._pending)
    assert calls==['picker'] and load_plan(target).request.positive_prompt=='Owned saved request'
    assert d.adapter is None and d.prepared is None;capture(d,group,'02_canonical_file_readback')


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_holds_named_save_until_deliberate_retry(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False);topics=help_guide_topics([('generated:request','Synthetic request','## Request\n\nRead before named action.','synthetic:G51A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    calls=[];monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:calls.append('picker') or ('',''))
    try:
        QTest.keyClicks(search.query,'request');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-image-request-search';capture(search,group,'01_waiting_search')
        d._choose_save();assert not calls
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20);guide.close();assert not calls
        d._choose_save();assert calls==['picker'];capture(d,group,'02_deliberate_retry_picker_cancelled')
    finally:release.set()


def test_existing_autosave_continues_independently_of_unsaved_reading(owner,library):
    from core.generation_planning import load_plan
    d=owner.d;d.positive.setFocus();QTest.keyClicks(d.positive,'Draft autosaves independently')
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    lib.note.setFocus();QTest.keyClicks(lib.note,'Unsaved independent reading note')
    assert d._draft_timer.interval()==5000 and d._draft_timer.isActive()
    wait_for(lambda:d._draft_path.exists() and not d._pending)
    assert load_plan(d._draft_path).request.positive_prompt=='Draft autosaves independently'
    assert lib._note_dirty() and d.isVisible() and 'Draft saved locally' in d.draft_status.text()
    capture(d,'image-request-autosave','01_autosaved_while_reading_note_unsaved')
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close()


def test_named_save_failure_keeps_request_until_deliberate_canonical_retry(owner,monkeypatch):
    from core.generation_planning import load_plan
    d=owner.d;d.positive.setFocus();QTest.keyClicks(d.positive,'Retained after failed named save')
    target=owner.root/'retry-request.json';monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(target),''))
    original=d._save_path
    def fail(*a,**k):raise OSError('Synthetic named destination unavailable')
    monkeypatch.setattr(d,'_save_path',fail)
    QTest.mouseClick(d.more_draft_actions_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton)
    wait_for(lambda:not d._pending);assert not target.exists() and 'Synthetic named destination' in d.status.text()
    assert d.positive.toPlainText()=='Retained after failed named save'
    capture(d,'image-request-save-failure','01_failed_named_save_keeps_draft')
    monkeypatch.setattr(d,'_save_path',original);QTest.mouseClick(d.save_button,Qt.LeftButton)
    wait_for(lambda:target.exists() and not d._pending)
    assert load_plan(target).request.positive_prompt=='Retained after failed named save'
    assert 'read-back check' in d.status.text();capture(d,'image-request-save-failure','02_deliberate_saved_readback')
