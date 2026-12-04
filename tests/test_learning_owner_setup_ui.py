"""Owner setup Help/save against generated temporary Knowledge;no real libraries or pixels."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from shiboken6 import isValid
from core.character_database import CharacterDatabase
from core.background_jobs import BackgroundJobManager
from core.generation_recipes import load_recipe
from test_generation_character_setup_ui import _saved_owner_dialog,_source,_dialog,_Dataset,_show_task,_choose
from test_learning_focused_help_ui import library,wait_for,capture

@pytest.fixture(autouse=True)
def only_explicit_synthetic_sources(qt_test_scope,tmp_path,monkeypatch):
    import qt_app.generation_character_setup_dialog as ui
    import qt_app.generation_manual_setup_dialog as manual
    import core,core.ai_evaluation as engine
    original_db=ui.CharacterDatabase;original_tag=ui.TagDatabase;original_fingerprint=ui._path_fingerprint
    def scoped(path):assert Path(path).resolve().is_relative_to(tmp_path.resolve()),'Knowledge/source path escaped generated test scope'
    def db(path,*a,**k):scoped(path);return original_db(path,*a,**k)
    def tag(path,*a,**k):scoped(path);return original_tag(path,*a,**k)
    def fingerprint(path,*a,**k):scoped(path);return original_fingerprint(path,*a,**k)
    def forbidden(*a,**k):pytest.fail('No image/model/provider/resource execution in G23C1')
    monkeypatch.setattr(ui,'CharacterDatabase',db);monkeypatch.setattr(ui,'TagDatabase',tag);monkeypatch.setattr(ui,'_path_fingerprint',fingerprint);monkeypatch.setattr(ui,'SuggestionSourcePreviewDialog',forbidden);monkeypatch.setattr(manual,'choose_registered_setup_resource',forbidden)
    for target in (core,engine):
        for name in ('AIBaselineEvaluator','PeakResourceSampler','local_ai_resource_snapshot'):monkeypatch.setattr(target,name,forbidden)
    for name in ('_gpu_process_bytes','_process_rss_bytes'):monkeypatch.setattr(engine,name,forbidden)


def make(scope,tmp_path,kind,*,dataset=None,empty=False):
    d,db,owner=_saved_owner_dialog(scope,tmp_path,kind,dataset=dataset,with_details=not empty);d.resize(980,900)
    assert not d._manual_learning and d._setup_learning and d.registry is None
    paths=(db.series_path,db.characters_path,db.outfits_path,db.relationship_path,db.data_dir/'tags.json',db.default_relationship_path)
    return d,db,owner,{p:p.read_bytes() if p.exists() else None for p in paths}


def unchanged(snapshot):
    assert all((p.read_bytes() if p.exists() else None)==before for p,before in snapshot.items())


def draft(d,kind):
    tree=d.saved_tree;row=next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount()) if tree.topLevelItem(i).data(0,Qt.UserRole).kind==kind)
    tree.setFocus();tree.setCurrentItem(row);QTest.keyClick(tree,Qt.Key_Space);assert row.checkState(0)==Qt.Checked
    QTest.mouseClick(d.use_saved_button,Qt.LeftButton);assert d.task_tabs.currentWidget() is d.edit_scroll and d._saved_details_used
    field=d.part_fields[kind];field.setFocus();QTest.keyClicks(field,', fixture authored correction');QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe is not None and d.save_button.isEnabled()


def state(d):
    return (d.name.text(),tuple((k,f.text()) for k,f in d.part_fields.items()),deepcopy(d.recipe),d.preview.toPlainText(),d.status.text(),d.save_button.isEnabled(),d._operation_id,deepcopy(d._operation_recipe),d._save_attempt,d.save_in_progress,d.saved_path,d._source_capture,d._source_session,d._review_task,d._saved_details_used,d._image_details_used,d._saved_detail_fingerprints,tuple((d.saved_tree.topLevelItem(i).text(1),d.saved_tree.topLevelItem(i).checkState(0)) for i in range(d.saved_tree.topLevelItemCount())),d._scope(),d.task_tabs.currentWidget())


def open_reading(d,library):
    guide=d.help_button._help_dialog
    if guide is None or not isValid(guide) or not guide.isVisible():QTest.mouseClick(d.help_button,Qt.LeftButton)
    guide=d.help_button._help_dialog;QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton);wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None);return guide,library[1][-1]


def saved(d):
    wait_for(lambda:not d.isVisible());assert d.saved_path is not None and load_recipe(d.saved_path)==d.recipe
    assert list((Path(d.storage_root)/'recipes').glob('*.json'))==[d.saved_path] and not d._save_timer.isActive() and not d.save_activity.active


def test_owner_article_exact_role_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    j=json.loads(Path('resources/learning/bundled_topics.json').read_text(encoding='utf-8'));a=next(a for a in j['topics'] if a['topic_id']=='learning:generation-setup-from-owner')
    assert a['body']==SECTION_HELP['generation-setup-from-owner'] and LEARNING_CONTEXT_TOPICS['generation-setup-from-owner']==a['topic_id']
    assert a['review_state']=='reviewed-source' and a['license']=='CC-BY-SA-4.0'
    assert 'learning:generation-setup-authoring' in a['links']
    for text in ('Retained words alone','Saved Details','Source coverage','Finish Saved Setup','unused image suggestions'):assert text in a['body']

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('entry',['button','f1'])
def test_visible_owner_help_retains_source_review_then_canonical_save(qt_test_scope,library,tmp_path,kind,theme,entry):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);group=theme+'-'+kind
    if entry=='f1' and (theme,kind) in [('dark','character'),('light','outfit')]:capture(d,group,'00_saved_owner_choices')
    draft(d,kind);before=state(d)
    if entry=='f1':
        capture(d,group,'01_reviewed_owner_setup');d.activateWindow();d.name.setFocus();wait_for(d.name.hasFocus);QTest.keyClick(d.name,Qt.Key_F1)
    else:QTest.mouseClick(d.help_button,Qt.LeftButton)
    wait_for(lambda:d.help_button._help_dialog is not None)
    if entry=='f1':capture(d.help_button._help_dialog,group,'02_exact_owner_guide')
    guide,reading=open_reading(d,library);reader=reading._reader;assert reading._context=='generation-setup-from-owner' and reading._current.topic.topic_id=='learning:generation-setup-from-owner'
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Save');QTest.keyClick(reader.find_text,Qt.Key_Return);assert 'Match ' in reader.find_status.text()
    if entry=='f1':capture(reader,group,'03_qualified_find_save')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());reading.close();guide.close();assert state(d)==before and d.jobs.calls==0;unchanged(snapshot)
    field=d.part_fields[kind];field.setFocus();QTest.keyClicks(field,', extra choice');assert d.recipe is None and not d.save_button.isEnabled();QTest.mouseClick(d.review_button,Qt.LeftButton)
    if entry=='f1':capture(d,group,'04_review_after_reading')
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert d.jobs.calls==1 and d.recipe['prompt_parts'][0]['kind']==kind;unchanged(snapshot)

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('route',['save','close','reject','accept','done','escape'])
def test_owner_note_refusal_precedes_search_cancel_and_session_clear(qt_test_scope,library,tmp_path,monkeypatch,kind,route):
    d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic retained owner note')
    class Pending:
        def __init__(self):self.cancelled=0
        def cancel(self):self.cancelled+=1
    task=Pending();session=object();d._review_task=task;d._source_session=session;before=state(d);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(7)
    elif route=='escape':d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and task.cancelled==0 and d.jobs.calls==0 and not (Path(d.storage_root)/'recipes').exists();unchanged(snapshot)
    QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);assert d.jobs.calls==0 and d._source_session is session;d.reject();assert task.cancelled==1 and d._source_session is None

@pytest.mark.parametrize('kind,theme',[('character','dark'),('outfit','light')])
def test_owner_failed_note_save_refuses_publication(qt_test_scope,library,tmp_path,monkeypatch,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);before=state(d);guide,reading=open_reading(d,library);reading._reader.close();QTest.mouseClick(reading.notes_button,Qt.LeftButton);QTest.keyClicks(reading.note,'Synthetic owner note')
    original=library[0].save_note;monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note failure')));QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and d.jobs.calls==0;capture(reading,theme+'-note-'+kind,'01_failed_note_retains_setup')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);assert d.jobs.calls==0;QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(snapshot)

@pytest.mark.parametrize('theme',['dark','light'])
def test_owner_help_search_physical_return_precedes_save(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as ui
    from core.learning_help_catalog import help_guide_topics
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);entered,release=Event(),Event();topics=help_guide_topics([('synthetic:owner','Synthetic owner setup','## Save\n\nReview then save.','synthetic:G23C1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic drain')
    monkeypatch.setattr(ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(ui,'search_help_guides',held);d,db,owner,snapshot=make(qt_test_scope,tmp_path,'character');draft(d,'character');before=state(d);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog;QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and d.jobs.calls==0;capture(search,theme+'-search','01_search_drain')
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert d.jobs.calls==0;QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(snapshot)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)
        d.reject()

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_owner_real_io_busy_scope_activity_and_physical_return(qt_test_scope,library,tmp_path,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);jobs=BackgroundJobManager(limits={'io':1});d.jobs=jobs;entered,release=Event(),Event();check=d.pre_save_check
    def held(**kw):entered.set();assert release.wait(10);check(**kw)
    d.pre_save_check=held;QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set);assert d.save_in_progress and not d.isEnabled() and (not isValid(guide) or not guide.isVisible());wait_for(lambda:'Elapsed 1s' in d.status.text());phase=d.save_activity._phase;QTest.qWait(130)
        if d.save_activity._motion_enabled():assert phase!=d.save_activity._phase
        d.close();d.reject();d.save_reviewed();QTest.keyClick(d.name,Qt.Key_F1);assert d.isVisible() and len(jobs.jobs)==1 and d._save_timer.isActive();capture(d,theme+'-busy-'+kind,'01_pending_owner_save')
        release.set();saved(d);unchanged(snapshot)
    finally:release.set();wait_for(lambda:d._task is None);assert jobs.shutdown(wait=True,timeout=2)

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_owner_known_publication_locks_every_authored_task_until_finish(qt_test_scope,library,tmp_path,monkeypatch,kind,theme):
    from qt_app.theme import apply_theme
    from qt_app.learning_help_search import show_learning_library
    apply_theme(qt_test_scope.app,theme,False);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);jobs=BackgroundJobManager(limits={'io':1});d.jobs=jobs;entered,release=Event(),Event();check=d.pre_save_check
    def held(**kw):entered.set();assert release.wait(10);check(**kw)
    d.pre_save_check=held;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set)
        # Defensive component interleaving,not reachable through disabled busy controls.
        reading=show_learning_library(d,topic_id='learning:generation-setup-from-owner');wait_for(lambda:reading._task is None and reading._reader is not None);reading._reader.close();reading.note.setPlainText('Synthetic late owner note');release.set();wait_for(lambda:d.saved_path is not None)
        assert d.isVisible() and d.save_button.text()=='Finish Saved Setup' and not d.name.isEnabled() and not d.task_tabs.isEnabled() and not d._save_timer.isActive() and load_recipe(d.saved_path)==d.recipe
        for field in d.part_fields.values():assert not field.isEnabled()
        capture(d,theme+'-published-'+kind,'01_saved_all_authoring_locked');QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(jobs.jobs)==1
        QTest.mouseClick(reading.save_note_button,Qt.LeftButton);wait_for(lambda:reading._task is None);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert len(jobs.jobs)==1;unchanged(snapshot)
    finally:release.set();wait_for(lambda:d._task is None);assert jobs.shutdown(wait=True,timeout=2)

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('published',[False,True])
def test_owner_uncertain_save_retry_preserves_operation_and_single_artifact(qt_test_scope,library,tmp_path,monkeypatch,kind,published):
    import qt_app.generation_manual_setup_dialog as manual
    original=manual.save_named_recipe;calls=[]
    def uncertain(*a,**k):
        calls.append(k['operation_id'])
        if len(calls)==1:
            if published:original(*a,**k)
            raise ValueError('synthetic storage/acknowledgement failure')
        return original(*a,**k)
    monkeypatch.setattr(manual,'save_named_recipe',uncertain);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.isVisible() and 'not confirmed saved' in d.status.text() and not d._save_timer.isActive();files=list((Path(d.storage_root)/'recipes').glob('*.json'));assert len(files)==int(published);before=files[0].read_bytes() if files else None
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert calls[0]==calls[1] and len(calls)==2
    if published:assert d.saved_path.read_bytes()==before
    unchanged(snapshot)

@pytest.mark.parametrize('kind',['character','outfit'])
def test_generated_owner_edit_blocks_save_until_refresh_without_losing_correction(qt_test_scope,library,tmp_path,kind):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,'dark',False)
    d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);text=d.part_fields[kind].text();current=CharacterDatabase(db.data_dir);records=current.characters if kind=='character' else current.outfits;records[owner.id].plain_language.append('Synthetic changed saved detail');current.save();guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();QTest.mouseClick(d.save_button,Qt.LeftButton)
    assert d.saved_path is None and d.part_fields[kind].text()==text and not d.save_button.isEnabled() and 'Refresh Saved Details' in d.status.text();capture(d,'dark-stale-'+kind,'01_stale_owner_retains_authored_text')
    QTest.mouseClick(d.refresh_saved_button,Qt.LeftButton);assert d.part_fields[kind].text()==text;QTest.mouseClick(d.review_button,Qt.LeftButton);before={p:p.read_bytes() if p.exists() else None for p in snapshot};QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(before)

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_owner_advanced_settings_and_manual_fallback_preserve_reading(qt_test_scope,library,tmp_path,kind,theme):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind,empty=True);_show_task(d,'Edit Setup');QTest.keyClicks(d.part_fields[kind],'Synthetic manual owner words');QTest.mouseClick(d.advanced_toggle,Qt.LeftButton);qt_test_scope.app.processEvents();d.edit_scroll.ensureWidgetVisible(d.size_choice,0,24);QTest.qWait(20);d.size_choice.setFocus();QTest.keyClick(d.size_choice,Qt.Key_Space)
    for spin,value in [(d.width_spin,'832'),(d.height_spin,'1216')]:
        d.edit_scroll.ensureWidgetVisible(spin,0,24);QTest.qWait(20);assert d.edit_scroll.viewport().rect().contains(spin.mapTo(d.edit_scroll.viewport(),spin.rect().center()));spin.setFocus();QTest.keyClick(spin,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(spin,value);QTest.keyClick(spin,Qt.Key_Tab)
    QTest.mouseClick(d.review_button,Qt.LeftButton);assert d.recipe['settings']=={'width':832,'height':1216};d.edit_scroll.ensureWidgetVisible(d.size_choice,0,24);QTest.qWait(20);assert d.edit_scroll.viewport().rect().contains(d.width_spin.mapTo(d.edit_scroll.viewport(),d.width_spin.rect().center()));before=state(d);capture(d,theme+'-advanced-'+kind,'01_manual_and_optional_settings')
    guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();assert state(d)==before;QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(snapshot)


def test_generated_used_image_stale_copy_and_scope_require_fresh_review(qt_test_scope,library,tmp_path):
    path,sidecar=_source(tmp_path);d=_dialog(qt_test_scope,tmp_path,path);d.resize(980,900);QTest.mouseClick(d.find_button,Qt.LeftButton);assert d._source_capture is not None;_choose(d,'silver hair');QTest.mouseClick(d.use_details_button,Qt.LeftButton);d.part_fields['character'].setText('silver hair, synthetic independent braid');QTest.mouseClick(d.review_button,Qt.LeftButton);text=d.part_fields['character'].text();before=state(d);guide,reading=open_reading(d,library);reading._reader.close();reading.close();guide.close();assert state(d)==before
    payload=json.loads(sidecar.read_text(encoding='utf-8'));payload['plain_language'].append('Synthetic new evidence');sidecar.write_text(json.dumps(payload),encoding='utf-8');QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.saved_path is None and not d.save_button.isEnabled() and d.part_fields['character'].text()==text
    QTest.mouseClick(d.find_button,Qt.LeftButton);assert d.part_fields['character'].text()==text;QTest.mouseClick(d.review_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d)


def test_optional_unused_generated_image_scan_does_not_bind_saved_record_save(qt_test_scope,library,tmp_path):
    path,sidecar=_source(tmp_path);d,db,owner,snapshot=make(qt_test_scope,tmp_path,'character',dataset=_Dataset(path));draft(d,'character');_show_task(d,'Image Suggestions');QTest.mouseClick(d.find_button,Qt.LeftButton);assert d._source_capture is not None and not d._image_details_used;sidecar.write_bytes(sidecar.read_bytes()+b' ');QTest.mouseClick(d.review_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(snapshot)

@pytest.mark.parametrize('kind',['character','outfit'])
@pytest.mark.parametrize('failure',['removed','unreadable'])
def test_generated_owner_unavailable_refresh_preserves_words_and_requires_restoration(qt_test_scope,library,tmp_path,kind,failure):
    d,db,owner,snapshot=make(qt_test_scope,tmp_path,kind);draft(d,kind);words=d.part_fields[kind].text();path=db.characters_path if kind=='character' else db.outfits_path;original=path.read_bytes()
    if failure=='removed':
        current=CharacterDatabase(db.data_dir);records=current.characters if kind=='character' else current.outfits;records.pop(owner.id);current.save()
    else:path.write_text('{ synthetic unreadable owner',encoding='utf-8')
    d.refresh_saved_details();assert not d._saved_owner_ready and d.part_fields[kind].text()==words;QTest.mouseClick(d.review_button,Qt.LeftButton);assert not d.save_button.isEnabled() and not (Path(d.storage_root)/'recipes').exists()
    path.write_bytes(original);QTest.mouseClick(d.refresh_saved_button,Qt.LeftButton);assert d._saved_owner_ready and d.part_fields[kind].text()==words;QTest.mouseClick(d.review_button,Qt.LeftButton);before={p:p.read_bytes() if p.exists() else None for p in snapshot};QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);unchanged(before)
