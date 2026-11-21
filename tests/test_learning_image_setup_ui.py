"""Image setup reading/callback source checks;generated records,text and temp stores only."""
from copy import deepcopy
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import json
import pytest
from PySide6.QtCore import Qt,QPoint,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QPushButton,QMessageBox,QDialogButtonBox
from shiboken6 import isValid
from core.annotation import GenerationRecord
from core.generation_recipes import load_recipe
from core.background_jobs import BackgroundJobManager
from qt_app.generation_image_setup_dialog import ImageGenerationSetupDialog,_SavedTextPartDialog
from qt_app.generation_dialog import GenerationDialog
from test_generation_manual_setup_ui import _ImmediateJobs
from test_learning_focused_help_ui import library,wait_for,capture

@pytest.fixture(autouse=True)
def no_image_or_resource_execution(qt_test_scope,monkeypatch):
    import qt_app.generation_image_setup_dialog as ui
    import core,core.ai_evaluation as engine,core.generation_image_suggestions as suggestions
    def forbidden(*a,**k):pytest.fail('No image/model/provider/resource execution in G23B1')
    monkeypatch.setattr(ui,'QImageReader',forbidden)
    monkeypatch.setattr(suggestions,'suggest_image_setup_parts',forbidden)
    for target in (core,engine):
        for name in ('AIBaselineEvaluator','PeakResourceSampler','local_ai_resource_snapshot'):monkeypatch.setattr(target,name,forbidden)
    for name in ('_gpu_process_bytes','_process_rss_bytes'):monkeypatch.setattr(engine,name,forbidden)


def make(scope,tmp_path,*,owner=True,jobs=None,current=None,records=False):
    jobs=jobs or _ImmediateJobs();store=tmp_path/'explicit-image-recipe-store'
    fragments=({'id':'text','text':'synthetic blue street','label':'Synthetic description','group':'prompt_fragment','reviewed':True,'included':False},)
    if owner:
        parent=scope.show(GenerationDialog(jobs,storage_root=store,source_record=None,source_identity={'synthetic':'image-A'},knowledge_fragments=fragments,source_current_provider=current),size=(1000,900))
        parent._draft_timer.stop();parent._draft_saved_digest=parent.plan.digest
        parent.source_records=(GenerationRecord(width=832,height=1216,steps=24,raw={'synthetic':'unchanged'}),) if records else ()
        parent.start_setup_from_image();d=parent._image_setup_dialog;d.resize(960,880)
    else:
        parent=scope.show(QWidget(),size=(260,140));d=scope.show(ImageGenerationSetupDialog((),fragments,parent=parent),size=(960,880))
    assert d.suggestion_source is None and d._source_preview_task is None and not d.suggest_button.isEnabled()
    assert d.source_preview.viewer.image_label.text() == "No image"
    assert "Saved text and recorded settings still work" in d.source_preview_note.text()
    return parent,d,jobs,store


def draft(d):
    QTest.keyClicks(d.name,'Synthetic image setup')
    tree=d.text_tree;tree.setFocus();tree.setCurrentItem(tree.topLevelItem(0));QTest.keyClick(tree,Qt.Key_Space)
    assert tree.topLevelItem(0).checkState(0)==Qt.Checked
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe is not None and d.save_button.isEnabled()


def state(d):
    return (d.name.text(),deepcopy(d.recipe),d.notes,d.review_status.text(),d.save_button.isEnabled(),d.saved_path,deepcopy(d._suggestion_candidates),d._source_preview_task,d._suggestion_task,tuple((k,c.isChecked(),d._part_text(k)) for k,c in d.part_checks.items()))


def open_reading(d,library):
    if d.help_button._help_dialog is None or not isValid(d.help_button._help_dialog) or not d.help_button._help_dialog.isVisible():QTest.mouseClick(d.help_button,Qt.LeftButton)
    guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def finish_parent(parent):
    if isinstance(parent,GenerationDialog):
        parent._draft_saved_digest=parent.plan.digest
        if parent._shutdown_requested and not parent.has_active_background_work():parent.resume_after_cancelled_shutdown()
        parent.reject()


def saved(parent,d,store):
    wait_for(lambda:not d.save_in_progress and d.saved_path is not None)
    assert load_recipe(d.saved_path)==d.recipe and list((store/'recipes').glob('*.json'))==[d.saved_path]
    assert not d._save_timer.isActive() and not d.save_activity.active
    assert not d.isVisible()
    if isinstance(parent,GenerationDialog):assert parent._image_setup_dialog is None and not parent.has_active_background_work()


def test_image_article_exact_context_and_qualified_scope():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'));a=next(a for a in j['topics'] if a['topic_id']=='learning:generation-setup-from-image')
    assert a['body']==SECTION_HELP['generation-setup-from-image'] and LEARNING_CONTEXT_TOPICS['generation-setup-from-image']==a['topic_id']
    assert a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    for text in ('Edit Selected Text as Prompt Part','uncertain','owning Generate workspace','Finish Saved Setup','not proof of a saved file'):assert text in a['body']

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_image_help_retains_review_then_owner_save_reload(qt_test_scope,library,tmp_path,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);source=deepcopy(parent.plan.to_dict());group=theme+'-image'
    if entry=='f1':
        capture(d,group,'01_reviewed_image_text');d.activateWindow();d.name.setFocus();wait_for(d.name.hasFocus);QTest.keyClick(d.name,Qt.Key_F1)
    else:QTest.mouseClick(d.help_button,Qt.LeftButton)
    wait_for(lambda:d.help_button._help_dialog is not None)
    if entry=='f1':capture(d.help_button._help_dialog,group,'02_exact_image_guide')
    guide,reading=open_reading(d,library);reader=reading._reader
    assert reading._context=='generation-setup-from-image' and reading._current.topic.topic_id=='learning:generation-setup-from-image'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'03_qualified_find_save')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close()
    assert state(d)==before and jobs.calls==0 and parent.plan.to_dict()==source
    QTest.keyClicks(d.name,' revised');assert d.recipe is None and not d.save_button.isEnabled();QTest.mouseClick(d.review_button,Qt.LeftButton)
    if entry=='f1':capture(d,group,'04_review_after_reading')
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);assert jobs.calls==1 and parent.plan.to_dict()==source;finish_parent(parent)

@pytest.mark.parametrize('route',['save','close','reject','accept','done','escape'])
def test_image_reading_refusal_precedes_save_or_task_cancel(qt_test_scope,library,tmp_path,monkeypatch,route):
    parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic retained image note')
    class Pending:
        def __init__(self):self.cancelled=0
        def cancel(self):self.cancelled+=1
    preview,suggest=Pending(),Pending();d._source_preview_task=preview;d._suggestion_task=suggest;before=state(d)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(7)
    elif route=='escape':d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and preview.cancelled==suggest.cancelled==0 and jobs.calls==0 and not store.exists()
    d._source_preview_task=d._suggestion_task=None
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);assert jobs.calls==0;d.reject();finish_parent(parent)

@pytest.mark.parametrize('theme',['dark','light'])
def test_image_failed_note_save_retains_review_before_callback(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic image note')
    original=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')));QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and jobs.calls==0 and not store.exists();capture(reading,theme+'-note','01_failed_note_refuses_setup_save')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);assert jobs.calls==0;QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);finish_parent(parent)

@pytest.mark.parametrize('theme',['dark','light'])
def test_image_help_search_physical_return_precedes_callback(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();topics=help_guide_topics([('synthetic:image','Synthetic setup','## Save\n\nReview then save.','synthetic:G23B1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic search drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held);parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d);before=state(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog;QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and jobs.calls==0;capture(search,theme+'-search','01_reading_search_drain')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert jobs.calls==0;QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        finish_parent(parent)

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('shutdown',[False,True])
def test_image_real_io_busy_and_owner_shutdown_delivers_saved_outcome(qt_test_scope,library,tmp_path,monkeypatch,theme,shutdown):
    from qt_app.theme import apply_theme
    import core.generation_saved_work as writer
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();original=writer.save_named_recipe;jobs=BackgroundJobManager(limits={'io':1})
    def held(*a,**k):entered.set();assert release.wait(10);return original(*a,**k)
    monkeypatch.setattr(writer,'save_named_recipe',held);parent,d,_,store=make(qt_test_scope,tmp_path,jobs=jobs);draft(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set);assert d.save_in_progress and not d.isEnabled() and (not isValid(guide) or not guide.isVisible())
        wait_for(lambda:'Elapsed 1s' in d.review_status.text());phase=d.save_activity._phase;QTest.qWait(130)
        if d.save_activity._motion_enabled():assert d.save_activity._phase!=phase
        d.close();d.reject();d._save_reviewed();QTest.keyClick(d.name,Qt.Key_F1);assert d.isVisible() and len(jobs.jobs)==1 and d._save_timer.isActive()
        if shutdown:assert not parent.request_background_shutdown() and parent._shutdown_requested
        capture(d,theme+('-shutdown' if shutdown else '-busy'),'01_pending_save')
        release.set();saved(parent,d,store);assert len(jobs.jobs)==1 and jobs.shutdown(wait=True,timeout=2)
    finally:
        release.set();wait_for(lambda:not d.save_in_progress and not parent.has_active_background_work());assert jobs.shutdown(wait=True,timeout=2);finish_parent(parent)

@pytest.mark.parametrize('theme',['dark','light'])
def test_image_known_published_outcome_waits_for_late_reading_without_republish(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    import core.generation_saved_work as writer
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();original=writer.save_named_recipe;jobs=BackgroundJobManager(limits={'io':1})
    def held(*a,**k):entered.set();assert release.wait(10);return original(*a,**k)
    monkeypatch.setattr(writer,'save_named_recipe',held);parent,d,_,store=make(qt_test_scope,tmp_path,jobs=jobs);draft(d);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set)
        # Defensive component interleaving,not a reachable disabled-control route.
        reading=show_learning_library(d,topic_id='learning:generation-setup-from-image');wait_for(lambda:reading._task is None and reading._reader is not None);reading._reader.close();reading.note.setPlainText('Synthetic late image note')
        release.set();wait_for(lambda:d.saved_path is not None);assert d.isVisible() and d.save_button.text()=='Finish Saved Setup' and 'Setup saved' in d.review_status.text() and not d.task_tabs.isEnabled() and load_recipe(d.saved_path)==d.recipe
        capture(d,theme+'-published','01_saved_reading_unsettled');QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(jobs.jobs)==1
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);assert len(jobs.jobs)==1
    finally:
        release.set();wait_for(lambda:not d.save_in_progress and not parent.has_active_background_work());assert jobs.shutdown(wait=True,timeout=2);finish_parent(parent)

@pytest.mark.parametrize('published',[False,True])
def test_image_deliberate_retry_preserves_operation_and_single_file(qt_test_scope,library,tmp_path,monkeypatch,published):
    import core.generation_saved_work as writer
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,'dark',False);original=writer.save_named_recipe;attempts=[]
    def uncertain(*a,**k):
        attempts.append(k['operation_id'])
        if len(attempts)==1:
            if published:original(*a,**k)
            raise ValueError('synthetic storage/acknowledgement failure')
        return original(*a,**k)
    monkeypatch.setattr(writer,'save_named_recipe',uncertain);parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d);QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.isVisible() and 'not confirmed saved' in d.review_status.text() and not d._save_timer.isActive();files=list((store/'recipes').glob('*.json'));assert len(files)==int(published);before=files[0].read_bytes() if files else None
    capture(d,'dark-retry-'+str(published),'01_unconfirmed_save_review');QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);assert len(attempts)==2 and attempts[0]==attempts[1]
    if published:assert d.saved_path.read_bytes()==before
    finish_parent(parent)

@pytest.mark.parametrize('stage',['before_dispatch','inside_worker'])
def test_image_stale_source_refuses_without_publication(qt_test_scope,library,tmp_path,stage):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,'dark',False);identity={'synthetic':'image-A'};parent,d,jobs,store=make(qt_test_scope,tmp_path,current=lambda:dict(identity));draft(d)
    if stage=='inside_worker':
        def changed(_key,prepare,done,failed=None):
            identity['synthetic']='image-B'
            try:prepare()
            except ValueError as error:failed(str(error))
        parent._run=changed
    else:identity['synthetic']='image-B'
    QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.isVisible() and not d.save_button.isEnabled() and 'selected image changed' in d.review_status.text() and not d._save_timer.isActive() and not list((store/'recipes').glob('*.json'))
    capture(d,'dark-stale-'+stage,'01_stale_source_refusal');d.reject();finish_parent(parent)


def test_image_callback_absence_returns_proposal_only(qt_test_scope,library,tmp_path):
    parent,d,jobs,store=make(qt_test_scope,tmp_path,owner=False);draft(d);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.result_payload()==d.recipe and d.saved_path is None and not store.exists() and jobs.calls==0

@pytest.mark.parametrize('theme',['dark','light'])
def test_image_advanced_saved_copy_and_recorded_settings_survive_reading(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);parent,d,jobs,store=make(qt_test_scope,tmp_path,records=True);draft(d);source=deepcopy(d.records[0].to_dict());fragments=deepcopy(d.fragments)
    def edit():
        editor=d.findChildren(_SavedTextPartDialog)[-1];editor.edited_text.selectAll();QTest.keyClicks(editor.edited_text,'synthetic future character');QTest.keyClick(editor.purpose,Qt.Key_Home);QTest.mouseClick(editor.use_button,Qt.LeftButton)
    QTimer.singleShot(0,edit);QTest.mouseClick(d.edit_saved_text_button,Qt.LeftButton)
    assert d._part_text('character')=='synthetic future character' and d.part_checks['character'].isChecked() and d.text_tree.topLevelItem(0).checkState(0)==Qt.Unchecked
    bar=d.task_tabs.tabBar();QTest.mouseClick(bar,Qt.LeftButton,pos=bar.tabRect(2).center());assert d.models_scroll.isVisible()
    d.models_scroll.ensureWidgetVisible(d.include_sampling)
    if not d.include_sampling.isChecked():
        d.include_sampling.setFocus();QTest.keyClick(d.include_sampling,Qt.Key_Space)
    assert d.include_sampling.isChecked()
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe is not None and d.recipe['settings']['width']==832;before=state(d);capture(d,theme+'-advanced','01_recorded_settings_and_authored_copy')
    guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();assert state(d)==before and d.records[0].to_dict()==source and d.fragments==fragments
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);assert d.fragments==fragments;finish_parent(parent)

@pytest.mark.parametrize('theme',['dark','light'])
def test_image_fabricated_uncertain_candidate_use_discard_is_separate_from_reading(qt_test_scope,library,tmp_path,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);parent,d,jobs,store=make(qt_test_scope,tmp_path);draft(d)
    # Fabricated candidate preparation only;no engine or image call.
    token=object();d._suggestion_task=token;part=SimpleNamespace(kind='scene',text='synthetic uncertain mist',source_label='Synthetic analysis',model_id='fixture-only')
    d._suggestion_complete(token,SimpleNamespace(proposals=(part,)));assert d._part_text('scene')=='' and len(d._suggestion_candidates)==1
    before=state(d);capture(d,theme+'-candidate','01_uncertain_candidate_unapplied');guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();assert state(d)==before
    d.suggestions_scroll.ensureWidgetVisible(d.use_suggestion_button);QTest.mouseClick(d.use_suggestion_button,Qt.LeftButton);assert d._part_text('scene')=='synthetic uncertain mist' and d.part_checks['scene'].isChecked() and d.recipe is None
    QTest.mouseClick(d.discard_suggestion_button,Qt.LeftButton);assert not d._suggestion_candidates and d._part_text('scene')=='synthetic uncertain mist'
    QTest.mouseClick(d.review_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(parent,d,store);finish_parent(parent)
