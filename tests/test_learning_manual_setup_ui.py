"""Manual-only authoring/Help/temp recipe save;no Root,models or private data."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox,QMessageBox,QPushButton,QWidget
from shiboken6 import isValid
from core.generation_recipes import load_recipe
from core.background_jobs import BackgroundJobManager
from qt_app.generation_manual_setup_dialog import ManualGenerationSetupDialog
from test_generation_manual_setup_ui import _ImmediateJobs
from test_learning_focused_help_ui import library,wait_for,capture

@pytest.fixture(autouse=True)
def no_resource_execution(qt_test_scope,monkeypatch):
    import qt_app.generation_manual_setup_dialog as ui
    import core,core.ai_evaluation as engine
    def forbidden(*a,**k):pytest.fail('No real resource/model/evaluation execution in G23A')
    monkeypatch.setattr(ui,'choose_registered_setup_resource',forbidden)
    for target in (core,engine):
        for name in ('AIBaselineEvaluator','PeakResourceSampler','local_ai_resource_snapshot'):monkeypatch.setattr(target,name,forbidden)
    for name in ('_gpu_process_bytes','_process_rss_bytes'):monkeypatch.setattr(engine,name,forbidden)


def make(scope,tmp_path,jobs=None,**kwargs):
    jobs=jobs or _ImmediateJobs();parent=scope.show(QWidget(),size=(260,140));store=tmp_path/'explicit-recipe-store'
    d=scope.show(ManualGenerationSetupDialog(jobs,store,parent=parent,**kwargs),size=(1000,760))
    return d,jobs,store

def draft(d):
    QTest.keyClicks(d.name,'Synthetic rainy setup');QTest.keyClicks(d.part_fields['scene'],'rainy blue street')
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe is not None and d.save_button.isEnabled()

def state(d):
    return (d.name.text(),tuple((k,v.text()) for k,v in d.part_fields.items()),d.negative_choice.isChecked(),d.negative.toPlainText(),d.size_choice.isChecked(),d.width_spin.value(),d.height_spin.value(),deepcopy(d.recipe),d.preview.toPlainText(),d.status.text(),d._operation_id,deepcopy(d._operation_recipe),d._save_attempt,d.save_in_progress,d.saved_path)

def open_reading(d,library):
    if d.help_button._help_dialog is None or not d.help_button._help_dialog.isVisible():QTest.mouseClick(d.help_button,Qt.LeftButton)
    guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]

def saved(d,store):
    wait_for(lambda:not d.isVisible());assert d.saved_path is not None
    assert load_recipe(d.saved_path)==d.recipe and list((store/'recipes').glob('*.json'))==[d.saved_path]
    assert not d._save_timer.isActive() and not d.save_activity.active


def test_manual_article_exact_section_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads((Path(__file__).resolve().parents[1]/'resources/learning/bundled_topics.json').read_text(encoding='utf-8'));a=next(a for a in j['topics'] if a['topic_id']=='learning:generation-setup-authoring')
    assert a['body']==SECTION_HELP['generation-setup-authoring'] and LEARNING_CONTEXT_TOPICS['generation-setup-authoring']==a['topic_id']
    assert a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    for phrase in ('Finish Saved Setup','checked and blank','not a full request replacement','No refused Save or Close is replayed','no file exists'):
        assert phrase in a['body']

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_manual_help_preserves_review_then_failure_retry_saved_reload(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,jobs,store=make(qt_test_scope,tmp_path,_ImmediateJobs(failures=1));sentinel=tmp_path/'unrelated-synthetic.txt';sentinel.write_bytes(b'unchanged')
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert not d.save_button.isEnabled()
    draft(d);before=state(d);group=theme+'-manual'
    if entry=='f1':capture(d,group,'01_reviewed_source_free_draft');d.activateWindow();d.part_fields['scene'].setFocus();wait_for(d.part_fields['scene'].hasFocus);QTest.keyClick(d.part_fields['scene'],Qt.Key_F1)
    else:QTest.mouseClick(d.help_button,Qt.LeftButton)
    wait_for(lambda:d.help_button._help_dialog is not None)
    if entry=='f1':capture(d.help_button._help_dialog,group,'02_exact_manual_guide')
    guide,reading=open_reading(d,library);reader=reading._reader
    assert reading._context=='generation-setup-authoring' and reading._current.topic.topic_id=='learning:generation-setup-authoring'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'03_qualified_find_save')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close();assert state(d)==before and jobs.calls==0
    if entry=='f1':capture(d,group,'04_review_preserved')
    QTest.keyClicks(d.part_fields['scene'],' at night');assert d.recipe is None and not d.save_button.isEnabled() and not d.preview.isVisible()
    QTest.mouseClick(d.review_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.isVisible() and 'not confirmed saved' in d.status.text() and jobs.calls==1 and not (store/'recipes').exists()
    operation=d._operation_id;assert operation and not d._save_timer.isActive() and not d.save_activity.active
    if entry=='f1':capture(d,group,'05_save_failure_retry')
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert jobs.calls==2 and d._operation_id==operation and sentinel.read_bytes()==b'unchanged'

@pytest.mark.parametrize('theme',['dark','light'])
def test_settings_only_and_blank_negative_survive_help_then_save(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,jobs,store=make(qt_test_scope,tmp_path);QTest.keyClicks(d.name,'Synthetic settings only');QTest.mouseClick(d.advanced_toggle,Qt.LeftButton)
    d.setup_scroll.ensureWidgetVisible(d.negative_choice);d.negative_choice.setFocus();QTest.keyClick(d.negative_choice,Qt.Key_Space)
    d.setup_scroll.ensureWidgetVisible(d.size_choice);d.size_choice.setFocus();QTest.keyClick(d.size_choice,Qt.Key_Space);d.width_spin.setValue(832);d.height_spin.setValue(1216)
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe['prompt_parts']==[] and d.recipe['negative_prompt']=='' and d.recipe['settings']=={'width':832,'height':1216}
    before=state(d);capture(d,theme+'-advanced','01_settings_only_review')
    guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();assert state(d)==before
    d.setup_scroll.ensureWidgetVisible(d.negative_choice);capture(d,theme+'-advanced','02_blank_negative_intent')
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert jobs.calls==1

@pytest.mark.parametrize('theme',['dark','light'])
def test_note_failed_save_refuses_setup_write_without_operation_mutation(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic authoring note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and jobs.calls==0 and not store.exists()
    save=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')))
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and jobs.calls==0
    capture(reading,theme+'-note','01_failed_note_refuses_setup_save')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);assert d.isVisible() and jobs.calls==0
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert jobs.calls==1 and library[0].note('learning:generation-setup-authoring')=='Synthetic authoring note'

@pytest.mark.parametrize('route',['close','reject','accept','done','escape'])
def test_manual_result_refusal_preserves_unsaved_draft(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic retained reading')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='done':d.done(7)
    elif route=='escape':d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and jobs.calls==0 and not store.exists()
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);d.reject();assert not d.isVisible() and jobs.calls==0

@pytest.mark.parametrize('theme',['dark','light'])
def test_real_manual_help_search_return_precedes_setup_write(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();topics=help_guide_topics([('synthetic:manual','Synthetic setup','## Save\n\nReview then save.','synthetic:G23A')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic reading drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held);d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog;QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.mouseClick(d.save_button,Qt.LeftButton)
        assert d.isVisible() and state(d)==before and jobs.calls==0 and not store.exists();capture(search,theme+'-search','01_save_waits_for_reading_return')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert jobs.calls==0 and state(d)==before
        QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert jobs.calls==1
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        d.reject()

@pytest.mark.parametrize('theme',['dark','light'])
def test_real_io_save_busy_elapsed_activity_and_physical_return(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();jobs=BackgroundJobManager(limits={'io':1})
    def check(**kwargs):entered.set();assert release.wait(10);assert not kwargs['should_cancel']()
    d,_,store=make(qt_test_scope,tmp_path,jobs,pre_save_check=check);draft(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set);assert d.save_in_progress and not d.isEnabled() and (not isValid(guide) or not guide.isVisible()) and d.save_activity.active
        wait_for(lambda:'Elapsed 1s' in d.status.text());phase=d.save_activity._phase;QTest.qWait(130)
        if d.save_activity._motion_enabled():assert d.save_activity._phase!=phase
        assert 'One local setup' in d.status.text();capture(d,theme+'-busy','01_pending_local_save')
        d.close();d.reject();d.save_reviewed();QTest.keyClick(d.name,Qt.Key_F1);assert d.isVisible() and d.save_in_progress and len(jobs.jobs)==1 and (not isValid(guide) or not guide.isVisible())
        release.set();saved(d,store);assert jobs.shutdown(wait=True,timeout=2)
    finally:
        release.set();wait_for(lambda:d._task is None);assert jobs.shutdown(wait=True,timeout=2)

@pytest.mark.parametrize('theme',['dark','light'])
def test_known_published_save_waits_for_late_reading_without_republish(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();jobs=BackgroundJobManager(limits={'io':1})
    def check(**kwargs):entered.set();assert release.wait(10)
    d,_,store=make(qt_test_scope,tmp_path,jobs,pre_save_check=check);draft(d)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set)
        # Defensive component interleaving,not a claimed reachable busy UI entry.
        reading=show_learning_library(d,topic_id='learning:generation-setup-authoring');wait_for(lambda:reading._task is None and reading._reader is not None);reading._reader.close();reading.note.setPlainText('Synthetic late note')
        release.set();wait_for(lambda:d._task is None and d.saved_path is not None);assert d.isVisible() and 'Setup saved' in d.status.text() and d.save_button.text()=='Finish Saved Setup'
        assert load_recipe(d.saved_path)==d.recipe and len(list((store/'recipes').glob('*.json')))==1 and not d._save_timer.isActive() and not d.setup_scroll.isEnabled()
        capture(d,theme+'-published','01_saved_but_reading_unsettled')
        QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.isVisible() and len(jobs.jobs)==1
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert len(jobs.jobs)==1 and jobs.shutdown(wait=True,timeout=2)
    finally:
        release.set();wait_for(lambda:d._task is None);assert jobs.shutdown(wait=True,timeout=2)


def test_unconfirmed_acknowledgement_retry_recognizes_same_published_recipe(qt_test_scope,tmp_path,monkeypatch):
    import qt_app.generation_manual_setup_dialog as ui
    original=ui.save_named_recipe;calls=[]
    def lost(*a,**k):
        path=original(*a,**k);calls.append(path)
        if len(calls)==1:raise ValueError('synthetic acknowledgement lost after publication')
        return path
    monkeypatch.setattr(ui,'save_named_recipe',lost);d,jobs,store=make(qt_test_scope,tmp_path);draft(d);QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.isVisible() and 'not confirmed saved' in d.status.text() and jobs.calls==1;files=list((store/'recipes').glob('*.json'));assert len(files)==1 and load_recipe(files[0])==d.recipe;operation=d._operation_id;before=files[0].read_bytes()
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d,store);assert jobs.calls==2 and calls==[files[0],files[0]] and d._operation_id==operation and d.saved_path.read_bytes()==before


def test_synthetic_specialized_subclass_keeps_existing_save_without_manual_help(qt_test_scope,tmp_path):
    class SyntheticSpecializedSetup(ManualGenerationSetupDialog):pass
    jobs=_ImmediateJobs();d=qt_test_scope.show(SyntheticSpecializedSetup(jobs,tmp_path),size=(1000,760));assert not d._manual_learning and not hasattr(d,'help_button') and not hasattr(d,'save_activity')
    draft(d);QTest.mouseClick(d.save_button,Qt.LeftButton);assert not d.isVisible() and load_recipe(d.saved_path)==d.recipe and jobs.calls==1
