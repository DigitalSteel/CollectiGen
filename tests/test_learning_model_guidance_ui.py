"""Model planning reading over canonical synthetic metadata; no updates or runs."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import copy,json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QFileDialog

from core.model_workflow_guidance import ModelWorkflowGuidanceService, GenerationConfigurationRecommendation
from qt_app.model_workflow_guidance_dialog import ModelWorkflowGuidanceDialog
from tests.test_model_workflow_guidance_ui import machine,registry,MODEL_ID,ADAPTER,GENERATION_ADAPTER
from tests.test_learning_ingest_import_review_ui import Reading
from tests.test_learning_ingest_import_review_ui import scroll,open_library
from test_learning_focused_help_ui import library,wait_for,capture


@contextmanager
def actor(scope,tmp_path,m,mode='training',theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    service=ModelWorkflowGuidanceService();calls=[]
    def forbidden(*a,**k):
        calls.append('forbidden');raise AssertionError('Actual knowledge/model/file operation forbidden')
    for name in ['apply_update_file','preview_update_file','reconcile_update','source_file_fingerprint']:
        m.setattr(service,name,forbidden)
    m.setattr(QFileDialog,'getOpenFileName',forbidden)
    current=GenerationConfigurationRecommendation.from_request(width=896,height=1152,steps=28,cfg_scale=None,sampler='',scheduler='')
    d=ModelWorkflowGuidanceDialog(service,machine(),registry_snapshot=registry(),
        verified_resource_ids=(MODEL_ID,),available_adapters=(ADAPTER,),
        available_generation_adapters=(GENERATION_ADAPTER,),
        current_generation_configuration=current if mode=='generation' else None,
        workflow_kind=mode,allow_workflow_switch=mode=='training',image_count=12)
    scope.show(d,size=(920,720));d.goal.setText('Create a reviewed synthetic studio portrait' if mode=='generation' else 'Teach this character across varied settings')
    d.base_model_id.setText(MODEL_ID)
    try:yield d,calls
    finally:
        for child in d.findChildren(QDialog):
            if isinstance(child,Reading):child.refuse=False;child.close()
        d.reject();assert not calls


def build(d,scope):
    QTest.mouseClick(d.preview_button,Qt.LeftButton);scope.settle(2)
    assert d.plan is not None and d.use_button.isEnabled()


@pytest.mark.parametrize('mode',['training','generation'])
def test_guidance_synthetic_plan_without_selection(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as (d,calls):
        build(d,qt_test_scope)
        assert d.selected_configuration() is None and d.selected_generation_configuration() is None
        assert d.isVisible() and not calls


@pytest.mark.parametrize('mode',['training','generation'])
def test_reading_refusal_precedes_accepted_configuration(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as (d,calls):
        build(d,qt_test_scope);child=Reading(d)
        QTest.mouseClick(d.use_button,Qt.LeftButton)
        assert d.isVisible() and d.result()==QDialog.Rejected
        assert d.selected_configuration() is None and d.selected_generation_configuration() is None
        assert d.selected_profile() is None
        child.refuse=False;child.close();QTest.qWait(20)
        assert d.isVisible() and d.selected_configuration() is None and d.selected_generation_configuration() is None
        QTest.mouseClick(d.use_button,Qt.LeftButton)
        assert d.result()==QDialog.Accepted and not d.isVisible()
        assert (d.selected_generation_configuration() is not None) if mode=='generation' else (d.selected_configuration() is not None)


def state(d):
    return (d.goal.text(),d.base_model_id.text(),copy.deepcopy(d.resource_bindings),
        d.plan,d.configuration(),d.selected_configuration(),d.selected_generation_configuration(),
        d.selected_profile(),d._generation_restore_requested,d._pending_update_path,
        d._pending_update_fingerprint,d._pending_update_source_fingerprint,
        d._knowledge_recovery_pending,d.update_status.text())


@pytest.mark.parametrize('intent',['preview','restore','resources','companion',
    'choose_update','preview_update','apply_update','recover'])
def test_reading_holds_planning_and_knowledge_intent(qt_test_scope,tmp_path,monkeypatch,intent):
    mode='generation' if intent=='restore' else 'training'
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as (d,calls):
        build(d,qt_test_scope)
        d._pending_update_path=tmp_path/'synthetic-unread-update.json'
        d._pending_update_fingerprint='synthetic-existing-token'
        d._pending_update_source_fingerprint='synthetic-incoming-token'
        before=state(d);child=Reading(d)
        action={'preview':d.build_preview,'restore':d.restore_recommendation,
            'resources':d._open_required_resources,'companion':d._choose_companion,
            'choose_update':d._choose_update_file,
            'preview_update':lambda:d.preview_update_path('synthetic-unread-input.json'),
            'apply_update':d._apply_update_file,'recover':d._recover_update}[intent]
        action();assert state(d)==before and not calls
        child.refuse=False;child.close();QTest.qWait(20)
        assert state(d)==before and not calls # No update/file action is replayed.


@pytest.mark.parametrize('mode',['training','generation'])
def test_goal_draft_stays_independent_of_reading(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as (d,calls):
        build(d,qt_test_scope);child=Reading(d);before=d.goal.text()
        d.goal.setText(before+' revised')
        assert d.goal.text().endswith(' revised') and d.plan is None and not calls
        child.refuse=False;child.close();QTest.qWait(20)
        assert d.plan is None and d.selected_configuration() is None and d.selected_generation_configuration() is None


@pytest.mark.parametrize('route',['accept','reject','window','done'])
def test_guidance_completion_holds_reading(qt_test_scope,tmp_path,monkeypatch,route):
    with actor(qt_test_scope,tmp_path,monkeypatch) as (d,calls):
        build(d,qt_test_scope);before=state(d);child=Reading(d)
        def action():
            if route=='window':return d.close()
            if route=='done':return d.done(QDialog.Rejected)
            return getattr(d,route)()
        action();assert d.isVisible() and state(d)==before
        child.refuse=False;child.close();QTest.qWait(20)
        assert d.isVisible() and state(d)==before
        action();assert not d.isVisible() and not calls


def test_reading_precedes_companion_close_and_selection(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as (d,calls):
        build(d,qt_test_scope);requests=[]
        # A controlled child hold proves selection is not copied before drain.
        child=SimpleNamespace(isVisible=lambda:True,
            request_parent_close=lambda continuation:requests.append(continuation) or False)
        d._companion_dialog=child;reading=Reading(d)
        QTest.mouseClick(d.use_button,Qt.LeftButton)
        assert not requests and d.selected_configuration() is None and d.isVisible()
        reading.refuse=False;reading.close();QTest.mouseClick(d.use_button,Qt.LeftButton)
        assert len(requests)==1 and d.selected_configuration() is None and d.isVisible()
        # No callback replay in this fixture;actual companion drain is unqualified.
        d._companion_dialog=None


def test_companion_return_waits_before_parent_binding_change(qt_test_scope,tmp_path,monkeypatch):
    import qt_app.model_companion_workflow as workflow
    with actor(qt_test_scope,tmp_path,monkeypatch) as (d,calls):
        callbacks=[]
        def no_snapshot():raise AssertionError('Companion registry projection forbidden while reading holds')
        d.registry=SimpleNamespace(snapshot=no_snapshot);d.jobs=object()
        child=SimpleNamespace(request='synthetic-request',isVisible=lambda:False)
        def open_review(*a,**k):callbacks.append(k['on_guidance_choices']);return child
        monkeypatch.setattr(workflow,'open_companion_review',open_review)
        d._open_required_resources();assert len(callbacks)==1
        before=state(d);reading=Reading(d)
        assert callbacks[0](SimpleNamespace(request='synthetic-request')) is False
        assert state(d)==before and not calls
        reading.refuse=False;reading.close();QTest.qWait(20)
        assert state(d)==before


def test_model_guidance_article_matches_owned_help():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(t for t in d['topics'] if t['topic_id']=='learning:model-workflow-guidance')
    assert t['body']==SECTION_HELP['model-workflow-guidance']
    assert LEARNING_CONTEXT_TOPICS['model-workflow-guidance']==t['topic_id']
    for text in ['Catalog awareness is not executable support','dated model-workflow evidence',
        'does not download','not a plan','No reading refusal is replayed','Native and installed-package behavior remain unqualified']:
        assert text in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_guidance_help_reader_note_preserves_plan(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'training',theme) as (d,calls):
        build(d,qt_test_scope);before=state(d);group=theme+'-model-guidance-training'
        capture(d,group,'01_owner_preview')
        d.activateWindow();d.goal.setFocus();wait_for(d.goal.hasFocus);QTest.keyClick(d.goal,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help'
        scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='model-workflow-guidance';reader=lib._reader
        scroll(reader.guide,reader,group,'03_reader')
        QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Catalog awareness')
        QTest.keyClick(reader.find_text,Qt.Key_Return);assert reader.guide.textCursor().hasSelection()
        reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
        QTest.keyClicks(lib.note,'Synthetic independent model planning note');QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:model-workflow-guidance')=='Synthetic independent model planning note'
        capture(lib,group,'04_saved_note');lib.close();guide.close();assert state(d)==before and not calls
        capture(d,group,'05_exact_plan_return')


@pytest.mark.parametrize('theme',['dark','light'])
def test_guided_generation_help_preserves_request_draft(qt_test_scope,tmp_path,monkeypatch,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'generation',theme) as (d,calls):
        build(d,qt_test_scope);before=state(d);group=theme+'-model-guidance-generation'
        capture(d,group,'01_guided_recommendation')
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';guide.close()
        assert state(d)==before and not calls
        d.customize_model_set.setChecked(True)
        capture(d,group,'02_customization_retained')
        QTest.mouseClick(d.help_button,Qt.LeftButton);d.help_button._help_dialog.close()
        assert state(d)==before and not calls
