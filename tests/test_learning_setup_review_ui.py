"""Synthetic setup-application review; no registry,resource or Models writes."""
from pathlib import Path
from types import ModuleType,SimpleNamespace
from threading import Event
import copy,os,sys,json
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit,QPushButton,QDialogButtonBox,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,tmp_path,monkeypatch,*,callback=True):
    from core.paths import USER_DATA_DIR
    from core.annotation import GenerationResource
    from core.generation_planning import GenerationPlan
    from core.generation_recipes import make_recipe
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    repo=Path(__file__).resolve().parents[1];assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve() and USER_DATA_DIR.resolve().is_relative_to(repo)
    forbidden_calls=[]
    def forbidden(*a,**k):forbidden_calls.append('Models');raise AssertionError('Actual Models/resource/registry/location execution forbidden')
    models=ModuleType('qt_app.model_workspace_dialog');models.ExactModelCopyDialog=forbidden;monkeypatch.setitem(sys.modules,'qt_app.model_workspace_dialog',models)
    def resource(char,role,name):return GenerationResource(id='sha256:'+char*64,role=role,name=name,hashes={'sha256':char*64},compatibility=['SDXL'])
    old=resource('c','checkpoint','Synthetic old checkpoint');extra=resource('b','lora','Synthetic retained LoRA')
    chosen=resource('a','checkpoint','Synthetic new checkpoint');vae=resource('d','vae','Synthetic VAE')
    current=GenerationPlan.create(None).revise({'positive_prompt':'Current synthetic words','negative_prompt':'Current avoid','steps':20,'resources':[old.to_dict(),extra.to_dict()]})
    saved=GenerationPlan.create(None).revise({'positive_prompt':'Saved synthetic words','negative_prompt':'Saved avoid','steps':35,'model_hash':'a'*64,'resources':[chosen.to_dict(),vae.to_dict()]})
    recipe=make_recipe('Synthetic reviewed setup',saved,include_prompts=True);rows=((chosen.id,'checkpoint',chosen.name),(vae.id,'vae',vae.name));calls=[];holder={}
    def locate():
        assert 'd' in holder,'No callback at construction'
        calls.append(holder['d'].selected_recoverable_resource())
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent parent request',parent);layout.addWidget(draft)
    d=GenerationRecipeDialog(recipe,current,resource_notes=('Two synthetic exact components are unavailable.',),recoverable_resources=rows,locate_exact=locate if callback else None,parent=parent);holder['d']=d
    assert not calls and not forbidden_calls
    d.setModal(True);scope.show(parent,size=(400,180));scope.show(d,size=(850,450));results=[];d.finished.connect(results.append)
    return SimpleNamespace(d=d,parent=parent,draft=draft,current=current,original=current.to_dict(),recipe=recipe,recipe_before=copy.deepcopy(recipe),rows=rows,calls=calls,forbidden=forbidden_calls,results=results,scope=scope)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    assert not o.forbidden and o.current.to_dict()==o.original and o.recipe==o.recipe_before and o.draft.text()=='Independent parent request'
    if isValid(o.d):o.d.reject()
    o.parent.close()


def state(o):
    d=o.d
    return (id(d.selected_plan),d.selected_plan.to_dict(),d.prompts.isChecked(),d.selected_recoverable_resource(),
        d.preview.toPlainText(),d.exact.toPlainText(),d.show_exact.isChecked(),d.location_saved,d.location_boundary.text(),
        d.apply_button.isEnabled(),d.locate_exact_button.isEnabled(),d.resource_notes.text(),d.isVisible(),d.result(),
        tuple(o.results),tuple(o.calls),o.current.to_dict(),copy.deepcopy(o.recipe),o.draft.text())


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


def read(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def opt_in_prompts(d):
    # Stock checkbox hit region is its indicator/text,not the full stretched row.
    d.activateWindow();d.prompts.setFocus();wait_for(d.prompts.hasFocus)
    assert not d.prompts.isChecked();QTest.keyClick(d.prompts,Qt.Key_Space)
    assert d.prompts.isChecked() and d.selected_plan.request.positive_prompt=='Saved synthetic words'


def test_exact_setup_review_body_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-setup-review')
    assert a['body']==SECTION_HELP['generation-setup-review']==json.loads(Path('docs/LEARNING_SETUP_REVIEW_PLAN.json').read_bytes())['new_guide']['body']
    assert LEARNING_CONTEXT_TOPICS['generation-setup-review']==a['topic_id']


@pytest.mark.parametrize('method',['apply','_locate_exact'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_setup_review_intents_refuse_before_refresh_callback_or_result(owner,method,marker):
    child=Reading(owner.d,marker);before=state(owner);assert getattr(owner.d,method)() is None
    assert state(owner)==before
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('method',['accept','reject','done','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_setup_review_completion_retains_owned_reading(owner,method,marker):
    child=Reading(owner.d,marker);before=state(owner)
    if method=='done':owner.d.done(QDialog.Accepted)
    else:getattr(owner.d,method)()
    assert state(owner)==before
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_setup_review_f1_full_guide_and_exact_choices_retained(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);group=theme+'-setup-review-guide'
    assert d.height()<=450 and not d.prompts.isChecked();capture(d,group,'01_default_review')
    assert 'Synthetic retained LoRA' in d.preview.toPlainText() and d.selected_plan.request.positive_prompt=='Current synthetic words'
    scroll(d.preview,d,group,'01_review_extent')
    opt_in_prompts(d);d.missing_resource_choice.setCurrentIndex(1);QTest.mouseClick(d.show_exact,Qt.LeftButton)
    assert d.height()<=620 and d.exact.isVisible() and 'sha256:' in d.exact.toPlainText()
    before=state(owner);capture(d,group,'02_exact_prompt_opt_in')
    d.activateWindow();d.prompts.setFocus();wait_for(d.prompts.hasFocus);QTest.keyClick(d.prompts,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Apply Generation Setup Help'
    scroll(guide.guide,guide,group,'03_help');guide.close();guide,lib=read(d,library);assert lib._context=='generation-setup-review'
    r=lib._reader;scroll(r.guide,r,group,'04_reader');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(r.find_text,'separately confirmed Models');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
    r.close();lib.close();guide.close();assert state(owner)==before
    QTest.mouseClick(d.apply_button,Qt.LeftButton);assert owner.results==[QDialog.Accepted]
    assert d.selected_plan.request.positive_prompt=='Saved synthetic words' and d.selected_plan.request.steps==35


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['apply','locate','cancel'])
def test_failed_note_holds_review_intent_until_explicit_retry(owner,library,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);opt_in_prompts(d);d.missing_resource_choice.setCurrentIndex(1)
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Independent setup-review note')
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic setup-review note unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(owner)
    def choose():
        if action=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
        elif action=='locate':QTest.mouseClick(d.locate_exact_button,Qt.LeftButton)
        else:QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
    choose();assert state(owner)==before
    group=theme+'-setup-review-'+action;capture(lib,group,'01_failed_note_holds_intent')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-setup-review')=='Independent setup-review note';QTest.qWait(40);assert state(owner)==before
    lib.close();guide.close();capture(d,group,'02_deliberate_retry_ready');choose()
    if action=='apply':assert owner.results==[QDialog.Accepted] and d.selected_plan.request.positive_prompt=='Saved synthetic words'
    elif action=='cancel':assert owner.results==[QDialog.Rejected]
    else:assert not owner.results and owner.calls==[(owner.rows[1][0],owner.rows[1][1])] and d.isVisible()


@pytest.mark.parametrize('theme',['dark','light'])
def test_recorded_location_outcome_survives_cancel_without_request_apply(owner,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);group=theme+'-setup-review-location'
    d.missing_resource_choice.setCurrentIndex(1);QTest.mouseClick(d.locate_exact_button,Qt.LeftButton);assert owner.calls==[(owner.rows[1][0],owner.rows[1][1])]
    # Presentation-only returned outcome;no Models dialog or registry executes.
    d.mark_location_saved();d.set_location_rechecking(True)
    assert not d.apply_button.isEnabled() and not d.locate_exact_button.isEnabled();capture(d,group,'01_recorded_location_rechecking')
    d.set_location_rechecking(False);d.set_resource_review(('Synthetic location recheck completed;readiness remains separate.',),recoverable_resources=owner.rows[:1])
    assert d.location_saved and 'does not undo' in d.location_boundary.text();capture(d,group,'02_recorded_location_retained')
    QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
    assert owner.results==[QDialog.Rejected] and d.location_saved and owner.current.to_dict()==owner.original


def test_missing_location_callback_remains_noop(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch,callback=False)
    try:before=state(o);assert o.d._locate_exact() is None;assert state(o)==before
    finally:o.d.reject();o.parent.close()


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['apply','locate'])
def test_delayed_setup_review_help_holds_intent_without_replay(owner,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False)
    topics=help_guide_topics([('generated:review','Synthetic review','## Review\n\nRead first.','synthetic:G56A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-setup-review-search-'+action;capture(search,group,'01_waiting_search')
        before=state(owner);button=d.apply_button if action=='apply' else d.locate_exact_button
        QTest.mouseClick(button,Qt.LeftButton);assert state(owner)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(40);assert state(owner)==before
        capture(d,group,'02_deliberate_retry_ready');QTest.mouseClick(button,Qt.LeftButton)
        if action=='apply':assert owner.results==[QDialog.Accepted]
        else:assert owner.calls==[(owner.rows[0][0],owner.rows[0][1])] and not owner.results
    finally:release.set()


def test_setup_review_constructor_previews_only_synthetic_plans(qt_test_scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.generation_planning import GenerationPlan
    from core.generation_recipes import make_recipe
    from qt_app.generation_recipe_dialog import GenerationRecipeDialog
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('No Models/resource/location/callback execution during setup review admission')
    models=ModuleType('qt_app.model_workspace_dialog');models.ExactModelCopyDialog=forbidden
    monkeypatch.setitem(sys.modules,'qt_app.model_workspace_dialog',models)
    current=GenerationPlan.create(None).revise({'positive_prompt':'Current synthetic words','steps':20})
    saved=current.revise({'positive_prompt':'Saved synthetic words','steps':35})
    recipe=make_recipe('Synthetic reviewed setup',saved,include_prompts=True)
    original=current.to_dict();before=copy.deepcopy(recipe)
    d=GenerationRecipeDialog(recipe,current,resource_notes=('Synthetic unavailable main model',),
        recoverable_resources=(('sha256:'+'a'*64,'checkpoint','Synthetic checkpoint'),),locate_exact=forbidden)
    try:
        assert not d.isVisible() and not calls and not d.prompts.isChecked()
        assert d.selected_plan.request.steps==35 and d.selected_plan.request.positive_prompt=='Current synthetic words'
        assert 'Steps: 20 → 35' in d.preview.toPlainText()
        assert current.to_dict()==original and recipe==before and not d.location_saved
    finally:d.reject();qt_test_scope.app.processEvents()
    assert not calls
