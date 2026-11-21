"""Companion reading over stored synthetic descriptors;no model operations."""
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from threading import Event
import copy,json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog

from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry
from core.model_companion_readiness import CompanionChoice,CompanionReadinessRequest,CompanionReadinessService
from core import training_anima as anima
from qt_app.model_companion_readiness_dialog import ModelCompanionReadinessDialog
from tests.test_model_storage_recommendations import synthetic_placement_snapshot
from tests.test_model_usage_ui import wait
from tests.test_learning_ingest_import_review_ui import Reading
from tests.test_learning_ingest_import_review_ui import scroll,open_library
from test_learning_focused_help_ui import library,wait_for,capture


@contextmanager
def actor(scope,tmp_path,m,mode='review',theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    snapshot=synthetic_placement_snapshot(tmp_path);choices=[]
    for slot,identity in [('main',anima.BASE_ID),('text_encoder',anima.QWEN_ID),('vae',anima.VAE_ID)]:
        record=snapshot['resources'][identity];declaration=record['declarations'][0]
        choices.append(CompanionChoice(slot,identity,record['locations'][0]['path'],declaration['role'],declaration['family']))
    if mode=='import':snapshot['resources']={}
    registry=ModelResourceRegistry(tmp_path/'synthetic-registry.json')
    registry._save(snapshot,registry.snapshot()[1]);original=registry.path.read_bytes()
    service=CompanionReadinessService(registry);forbidden_calls=[];published=[]
    def forbidden(*a,**k):
        forbidden_calls.append(True);raise AssertionError('Actual verification/preparation/acquisition/model write forbidden')
    for name in ['verify','requirements','resolver']:m.setattr(service,name,forbidden)
    m.setattr(registry,'_save',forbidden);m.setattr(registry,'resolve',forbidden)
    request=CompanionReadinessRequest(anima.BASE_ID,'training',anima.RESOURCE_PROFILE_ID,
        anima.RESOURCE_ADAPTER_ID,anima.SOURCE_REVISION,tuple(choices))
    def returned(report):published.append(('guidance',report));return True
    jobs=BackgroundJobManager()
    d=ModelCompanionReadinessDialog(registry,jobs,request.main_resource_id,service=service,
        initial_request=request,collect_for_import=mode=='import',
        on_guidance_choices=returned if mode=='guidance' else None)
    d.import_choices_selected.connect(lambda value:published.append(('import',value)))
    d.preparation_requested.connect(lambda value:published.append(('prepare',value)))
    d.acquisition_requested.connect(lambda value:published.append(('acquire',value)))
    scope.show(d,size=(1360,880));wait(scope,lambda:d._task is None and d.report is not None)
    item=next(d.rows.topLevelItem(i) for i in range(d.rows.topLevelItemCount()) if d.rows.topLevelItem(i).data(0,Qt.UserRole).slot=='text_encoder')
    d.rows.setCurrentItem(item)
    o=SimpleNamespace(d=d,jobs=jobs,service=service,registry=registry,request=request,
        published=published,forbidden=forbidden_calls,mode=mode)
    try:yield o
    finally:
        for child in d.findChildren(QDialog):
            if isinstance(child,Reading):child.refuse=False;child.close()
        d.reject();jobs.shutdown();scope.settle(2)
        assert registry.path.read_bytes()==original and not forbidden_calls


@pytest.mark.parametrize('mode',['review','import','guidance'])
def test_companion_metadata_constructor_and_projection(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as o:
        assert len(o.d.report.rows)==3 and not o.d.report.can_prepare
        assert o.d.report.qualification=='unknown' and not o.d.report.ready_to_run
        assert not o.published and not o.forbidden


@pytest.mark.parametrize('mode',['import','guidance'])
def test_reading_holds_before_companion_choice_publication(qt_test_scope,tmp_path,monkeypatch,mode):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode) as o:
        d=o.d;action=d.prepare if mode=='import' else d.return_to_guidance_button
        assert action.isVisible() and action.isEnabled();child=Reading(d)
        QTest.mouseClick(action,Qt.LeftButton)
        assert not o.published and d.isVisible() and not d._closing and not d._closed
        child.refuse=False;child.close();QTest.qWait(20)
        assert not o.published and d.isVisible()
        QTest.mouseClick(action,Qt.LeftButton)
        assert len(o.published)==1 and o.published[0][0]==mode and not d.isVisible()


def state(o):
    d=o.d
    return (d.request,d.report,d._token,d._selected_slot,d._task,d.changed,
        d._closing,d._closed,d._close_parent,d._selector,d._external_child,
        d.details.toPlainText(),tuple(o.published))


def supplied_eligibility(d):
    # Presentation/ordering only:does not issue a real verification capability.
    d.report=replace(d.report,review_id='synthetic-not-issued-verification',held=(),
        rows=tuple(replace(row,verification='verified') for row in d.report.rows))
    d._update_actions();assert d.report.can_prepare


@pytest.mark.parametrize('intent',['refresh','choose','verify','acquire','prepare'])
def test_reading_precedes_companion_resource_intent(qt_test_scope,tmp_path,monkeypatch,intent):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d
        if intent=='prepare':supplied_eligibility(d)
        button={'refresh':d.reload,'choose':d.locate,'verify':d.recheck,
            'acquire':d.acquire,'prepare':d.prepare}[intent]
        assert button.isEnabled();before=state(o);reading=Reading(d)
        QTest.mouseClick(button,Qt.LeftButton);assert state(o)==before and not o.forbidden
        reading.refuse=False;reading.close();QTest.qWait(20)
        assert state(o)==before and not o.forbidden
        if intent=='refresh':
            QTest.mouseClick(button,Qt.LeftButton);wait(qt_test_scope,lambda:d._task is None)
            assert d.report is not None and not o.published
        elif intent=='acquire':
            QTest.mouseClick(button,Qt.LeftButton)
            assert len(o.published)==1 and o.published[0][0]=='acquire' # signal collector only


@pytest.mark.parametrize('route',['button','window','parent','done'])
def test_companion_close_waits_before_flags(qt_test_scope,tmp_path,monkeypatch,route):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;before=state(o);reading=Reading(d);continued=[]
        def attempt():
            if route=='button':QTest.mouseClick(d.close_button,Qt.LeftButton)
            elif route=='window':d.close()
            elif route=='parent':assert not d.request_parent_close(lambda:continued.append(True))
            else:d.done(QDialog.Rejected)
        attempt();assert state(o)==before and d.isVisible() and not continued
        reading.refuse=False;reading.close();QTest.qWait(20)
        assert state(o)==before and d.isVisible()
        if route=='parent':assert d.request_parent_close(lambda:continued.append(True))
        else:attempt()
        assert not d.isVisible() and not continued


@pytest.mark.parametrize('late_reading',[False,True])
def test_companion_parent_drain_continuation_once(qt_test_scope,tmp_path,monkeypatch,late_reading):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            d=o.d;request=d.request;continued=[]
            def work(job):entered.set();assert release.wait(6);return None
            d._run('Synthetic recorded-context hold',work,lambda result:None)
            wait(qt_test_scope,entered.is_set);task=d._task;reading=Reading(d)
            assert not d.request_parent_close(lambda:continued.append(True))
            assert not d._closing and d._close_parent is None and not o.jobs.get(task.job_id).cancel_requested
            reading.refuse=False;reading.close();assert not d.request_parent_close(lambda:continued.append(True))
            assert d._closing and not d.help_button.isEnabled() and o.jobs.get(task.job_id).cancel_requested
            if late_reading:reading=Reading(d) # controlled late child,not a new visible Help entry
            release.set();wait(qt_test_scope,lambda:d._task is None)
            if late_reading:
                assert d.isVisible() and not d._closed and not continued
                reading.refuse=False;reading.close();QTest.qWait(20)
                assert d.isVisible() and not continued
                QTest.mouseClick(d.close_button,Qt.LeftButton)
            wait(qt_test_scope,lambda:not d.isVisible())
            assert continued==[True] and d.request==request
    finally:release.set()


def test_cancel_safely_does_not_wait_for_reading(qt_test_scope,tmp_path,monkeypatch):
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch,'review','light') as o:
            d=o.d;request=d.request
            def work(job):entered.set();assert release.wait(6);return None
            d._run('Synthetic cancellable resource context',work,lambda result:None)
            wait(qt_test_scope,entered.is_set);task=d._task;reading=Reading(d)
            QTest.mouseClick(d.stop,Qt.LeftButton)
            assert o.jobs.get(task.job_id).cancel_requested and reading.isVisible() and not d._closing
            release.set();wait(qt_test_scope,lambda:d._task is None)
            assert d.request==request and d.report is None and not o.published
            assert 'cancelled' in d.status.text().lower();reading.refuse=False;reading.close()
    finally:release.set()


def test_reading_precedes_controlled_external_child_close(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;closed=[];continued=[]
        class External(QDialog):
            def request_parent_close(self,continuation):closed.append(True);self.reject();return True
        child=External(d);child.show();d.track_external_child(child);reading=Reading(d)
        assert not d.request_parent_close(lambda:continued.append(True))
        assert not closed and not continued and d._external_child is child and not d._closing
        reading.refuse=False;reading.close()
        assert not d.request_parent_close(lambda:continued.append(True))
        wait(qt_test_scope,lambda:not d.isVisible())
        assert closed==[True] and continued==[True] and d._external_child is None


@pytest.mark.parametrize('source',['selector','provider'])
def test_already_accepted_companion_choice_is_retained(qt_test_scope,tmp_path,monkeypatch,source):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;old=next(c for c in d.request.choices if c.slot=='text_encoder')
        choice=replace(old,path=str(tmp_path/'synthetic-new-choice.safetensors'));reading=Reading(d)
        if source=='provider':assert d.refresh_after_child(choice)
        else:
            selected=SimpleNamespace(selected_resource_id=choice.resource_id,selected_path=choice.path,
                selected_role=choice.role,selected_family=choice.family)
            d._selector=selected;d._chosen(selected,choice.slot,d._profile_key(d.request))
        wait(qt_test_scope,lambda:d._task is None)
        assert next(c for c in d.request.choices if c.slot==choice.slot)==choice and d.changed
        assert reading.isVisible() and not o.published and not d.report.can_prepare
        reading.refuse=False;reading.close()


def test_late_preparation_handoff_requires_deliberate_retry(qt_test_scope,tmp_path,monkeypatch):
    from qt_app.model_companion_readiness_dialog import CompanionPreparationHandoff
    entered,release=Event(),Event()
    try:
        with actor(qt_test_scope,tmp_path,monkeypatch) as o:
            d=o.d;supplied_eligibility(d);report=d.report
            handoff=CompanionPreparationHandoff(report,'synthetic requirements',lambda:None)
            def work(job):entered.set();assert release.wait(6);return handoff
            d._run('Reviewing resource preparation eligibility',work,d._preparation_ready)
            wait(qt_test_scope,entered.is_set);QTest.qWait(1100);binding=d._window_job_progress;binding.refresh()
            assert 'Elapsed 1s' in binding.bar.accessibleDescription() and binding.activity.active and binding.timer.isActive()
            capture(d,'dark-companion-late','01_waiting_eligibility')
            reading=Reading(d);release.set();wait(qt_test_scope,lambda:d._task is None)
            assert not o.published and d.report is report and 'Finish reading' in d.status.text()
            capture(d,'dark-companion-late','02_reading_holds_handoff')
            reading.refuse=False;reading.close();QTest.qWait(20);assert not o.published
            # Explicit retry uses only memory-returning dependencies;no capability
            # issuance,actual requirements/resolver,model file or preparation run.
            memory=[]
            monkeypatch.setattr(o.service,'requirements',lambda r:memory.append('requirements') or 'synthetic requirements')
            monkeypatch.setattr(o.service,'resolver',lambda:memory.append('resolver') or (lambda:None))
            QTest.mouseClick(d.prepare,Qt.LeftButton);wait(qt_test_scope,lambda:d._task is None)
            assert memory==['requirements','resolver'] and len(o.published)==1 and o.published[0][0]=='prepare'
            capture(d,'dark-companion-late','03_explicit_memory_handoff')
    finally:release.set()


def test_failed_context_keeps_choices_and_requires_refresh_retry(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;request=d.request
        def fail(job):raise OSError('Synthetic companion context unavailable')
        d._run('Synthetic failed context read',fail,d._loaded);wait(qt_test_scope,lambda:d._task is None)
        assert d.request==request and d.report is None and 'Synthetic companion context unavailable' in d.status.text()
        reading=Reading(d);QTest.mouseClick(d.reload,Qt.LeftButton)
        assert d.report is None and d._task is None and not o.published
        reading.refuse=False;reading.close();QTest.qWait(20);assert d.report is None
        QTest.mouseClick(d.reload,Qt.LeftButton);wait(qt_test_scope,lambda:d._task is None)
        assert d.request==request and d.report is not None and not d.report.can_prepare


def test_companion_draft_controls_are_independent(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch) as o:
        d=o.d;reading=Reading(d)
        QTest.mouseClick(d.clear_choice,Qt.LeftButton)
        assert all(c.slot!='text_encoder' for c in d.request.choices) and reading.isVisible()
        d.goal.setCurrentIndex(d.goal.findData('generation'))
        assert d.request.workflow_kind=='generation' and reading.isVisible() and not o.published
        reading.refuse=False;reading.close()


def test_companion_guide_matches_owned_topic():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(t for t in d['topics'] if t['topic_id']=='learning:model-companion-resources')
    assert t['body']==SECTION_HELP['model-companion-resources']
    assert LEARNING_CONTEXT_TOPICS['model-companion-resources']==t['topic_id']
    for phrase in ['Use Choices in Import','Use Choices in Recommendation','not fresh proof',
        'Cancel Safely remains available','never replayed','Native and installed-package behavior remain unqualified']:
        assert phrase in t['body']


@pytest.mark.parametrize('theme',['dark','light'])
def test_companion_help_reader_note_returns_exact_choices(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'review',theme) as o:
        d=o.d;before=state(o);group=theme+'-companion-review';capture(d,group,'01_recorded_choices')
        d.activateWindow();d.rows.setFocus();wait_for(d.rows.hasFocus);QTest.keyClick(d.rows,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help'
        scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='model-companion-resources';reader=lib._reader
        scroll(reader.guide,reader,group,'03_reader');QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
        QTest.keyClicks(reader.find_text,'Cancel Safely');QTest.keyClick(reader.find_text,Qt.Key_Return)
        assert reader.guide.textCursor().hasSelection();reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic independent companion review note')
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:model-companion-resources')=='Synthetic independent companion review note'
        capture(lib,group,'04_saved_note');lib.close();guide.close();assert state(o)==before
        capture(d,group,'05_exact_choice_return')


@pytest.mark.parametrize('mode',['import','guidance'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_companion_choice_modes_help_return(qt_test_scope,tmp_path,monkeypatch,mode,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,mode,theme) as o:
        d=o.d;before=state(o);group=theme+'-companion-'+mode;capture(d,group,'01_mode_choices')
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';guide.close();assert state(o)==before
        capture(d,group,'02_exact_return')
