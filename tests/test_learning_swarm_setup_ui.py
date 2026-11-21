"""Local Swarm Help/read/save with generated exports only; no live source/model."""
from copy import deepcopy
from pathlib import Path
from threading import Event
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton,QMessageBox
from shiboken6 import isValid
from core.background_jobs import BackgroundJobManager
from core.generation_recipes import load_recipe
from test_swarm_setup_file_ui import _file,_composition_file,_show,_click_scrolled_control,_Jobs
from test_learning_focused_help_ui import library,wait_for,capture
from qt_app import swarm_setup_file_dialog as ui

@pytest.fixture(autouse=True)
def synthetic_only(tmp_path,monkeypatch):
    original=ui.read_swarm_setup_file
    def scoped(path,**kw):
        assert Path(path).resolve().is_relative_to(tmp_path.resolve())
        return original(path,**kw)
    monkeypatch.setattr(ui,'read_swarm_setup_file',scoped)
    monkeypatch.setattr(ui,'choose_registered_setup_resource',lambda *a,**k:pytest.fail('actual resource picker excluded'))

def make(scope,tmp,monkeypatch,theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    path=_file(tmp);d=_show(scope,tmp,monkeypatch,path);d.resize(1000,900)
    _click_scrolled_control(d,d.use_preset_button)
    QTest.mouseClick(d.review_button,Qt.LeftButton)
    assert d.recipe and d._setup_learning and not d._manual_learning
    return d,path

def reading(d,fixture):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:fixture[1] and fixture[1][-1]._task is None and fixture[1][-1]._reader is not None)
    return guide,fixture[1][-1]

def state(d):
    return (deepcopy(d.recipe),d._operation_recipe,d._operation_id,d._operation_source_marker,d._applied_review,d._source_review,tuple(d._composition_keys),deepcopy(d._composition_choices),d._closing,d._source_task,tuple((k,v.text()) for k,v in d.part_fields.items()))

def saved(d):
    wait_for(lambda:not d.isVisible());assert load_recipe(d.saved_path)==d.recipe
    assert list((Path(d.storage_root)/'recipes').glob('*.json'))==[d.saved_path]
    assert not d._save_timer.isActive() and not d._source_timer.isActive()

@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_swarm_help_find_return_then_saved_reload(qt_test_scope,library,tmp_path,monkeypatch,theme):
    d,path=make(qt_test_scope,tmp_path,monkeypatch,theme);before=state(d);raw=path.read_bytes()
    capture(d,theme+'-help','01_reviewed_local_import')
    d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    assert d.help_button._help_dialog.topics.currentText()=='Import SwarmUI presets'
    capture(d.help_button._help_dialog,theme+'-help','02_reused_generate_guide')
    guide,lib=reading(d,library);assert lib._context=='generate' and lib._current.topic.topic_id=='learning:generation'
    reader=lib._reader;QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'Swarm');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert 'Match ' in reader.find_status.text();capture(reader,theme+'-help','03_existing_article_find')
    QTest.mouseClick(next(b for b in reader.findChildren(QPushButton) if b.accessibleName()=='Return to Learning Library'),Qt.LeftButton);wait_for(lambda:not isValid(reader) or not reader.isVisible());lib.close();guide.close();assert state(d)==before
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert path.read_bytes()==raw

@pytest.mark.parametrize('route',['save','close','reject','accept','done','escape'])
def test_note_veto_precedes_marker_and_source_cancel(qt_test_scope,library,tmp_path,monkeypatch,route):
    d,path=make(qt_test_scope,tmp_path,monkeypatch);guide,lib=reading(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Retain synthetic import note')
    before=state(d);calls=d.jobs.calls;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    if route=='save':QTest.mouseClick(d.save_button,Qt.LeftButton)
    elif route=='done':d.done(9)
    elif route=='escape':d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_Escape)
    else:getattr(d,route)()
    assert d.isVisible() and state(d)==before and d.jobs.calls==calls and d.saved_path is None
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);assert d.jobs.calls==calls
    d.reject()

@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('route',['stop','close','reject','accept','done','escape'])
def test_real_source_read_retains_observer_until_physical_return(qt_test_scope,library,tmp_path,monkeypatch,theme,route):
    from qt_app.theme import apply_theme
    apply_theme(qt_test_scope.app,theme,False);path=_file(tmp_path);raw=path.read_bytes();jobs=BackgroundJobManager(limits={'io':1});entered,release=Event(),Event();original=ui.read_swarm_setup_file
    def held(*a,**k):entered.set();assert release.wait(10);return original(*a,**k)
    monkeypatch.setattr(ui,'read_swarm_setup_file',held);monkeypatch.setattr(ui.QFileDialog,'getOpenFileName',lambda *a,**k:(str(path),'JSON'))
    d=qt_test_scope.show(ui.SwarmSetupFileDialog(jobs,tmp_path/'recipes'),size=(1000,900))
    if theme=='light' and route=='stop':monkeypatch.setattr(d.source_activity,'_motion_enabled',lambda:False)
    try:
        QTest.mouseClick(d.choose_file_button,Qt.LeftButton);wait_for(entered.is_set);task=d._source_task;wait_for(lambda:'Elapsed 1s' in d.file_status.text());assert d.source_activity.active and d.source_activity.isVisible()
        phase=d.source_activity._phase;QTest.qWait(130)
        if d.source_activity._motion_enabled():assert phase!=d.source_activity._phase
        if theme=='light' and route=='stop':assert not d.source_activity._timer.isActive()
        if route=='close':capture(d,theme+'-read','00_reading_selected_file')
        if route=='stop':QTest.mouseClick(d.stop_file_button,Qt.LeftButton)
        elif route=='done':d.done(7)
        elif route=='escape':d.activateWindow();d.name.setFocus();QTest.keyClick(d.name,Qt.Key_Escape)
        else:getattr(d,route)()
        assert d.isVisible() and d._source_task is task and len(jobs.jobs)==1
        if route=='close':capture(d,theme+'-read','01_stopping_waits_for_physical_return')
        d.save_reviewed();d._read_file(path);assert len(jobs.jobs)==1 and d._source_task is task
        release.set();wait_for(lambda:d._source_task is None);assert not d._source_timer.isActive() and not d.source_activity.active and path.read_bytes()==raw
        if route=='stop':assert d.isVisible() and not d._closing;d.reject()
        else:wait_for(lambda:not d.isVisible())
    finally:release.set();wait_for(lambda:d._source_task is None);assert jobs.shutdown(wait=True,timeout=2)

def test_source_read_launch_failure_can_retry(qt_test_scope,library,tmp_path,monkeypatch):
    class Failing(_Jobs):
        def submit_observed(self,*a,**k):raise RuntimeError('synthetic launch failure')
    path=_file(tmp_path);d=qt_test_scope.show(ui.SwarmSetupFileDialog(Failing(),tmp_path/'saved'),size=(1000,900));d._read_file(path)
    assert d._source_task is None and not d._source_timer.isActive() and 'could not start' not in d.file_status.text() and 'synthetic launch failure' in d.file_status.text()
    d.jobs=_Jobs();d._read_file(path);assert d._source_review and not d.source_activity.active

@pytest.mark.parametrize('theme',['dark','light'])
def test_confirmed_save_late_note_locks_all_tabs_finish_once(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.learning_help_search import show_learning_library
    d,path=make(qt_test_scope,tmp_path,monkeypatch,theme);jobs=BackgroundJobManager(limits={'io':1});d.jobs=jobs;entered,release=Event(),Event();original=d.pre_save_check
    def held(**kw):entered.set();assert release.wait(10);original(**kw)
    d.pre_save_check=held;monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    try:
        QTest.mouseClick(d.save_button,Qt.LeftButton);wait_for(entered.is_set);wait_for(lambda:'Elapsed 1s' in d.status.text());assert d.save_in_progress
        d.close();d.reject();d.save_reviewed();assert len(jobs.jobs)==1
        capture(d,theme+'-save','01_pending_local_save')
        # Defensive component interleaving; busy visible controls cannot open reading.
        lib=show_learning_library(d,context='generate');wait_for(lambda:lib._task is None and lib._reader is not None);lib._reader.close();lib.note.setPlainText('Synthetic late note');release.set();wait_for(lambda:d.saved_path is not None)
        assert d.isVisible() and not d.task_tabs.isEnabled() and not d.name.isEnabled() and not d._save_timer.isActive()
        capture(d,theme+'-save','02_known_saved_all_tabs_locked')
        QTest.mouseClick(d.save_button,Qt.LeftButton);assert len(jobs.jobs)==1
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert len(jobs.jobs)==1
    finally:release.set();wait_for(lambda:d._task is None);assert jobs.shutdown(wait=True,timeout=2)

@pytest.mark.parametrize('published',[False,True])
def test_uncertain_import_retry_keeps_one_operation_and_file(qt_test_scope,library,tmp_path,monkeypatch,published):
    d,path=make(qt_test_scope,tmp_path,monkeypatch);original=ui.save_named_recipe;calls=[]
    def uncertain(*a,**k):
        calls.append(k['operation_id'])
        if len(calls)==1:
            if published:original(*a,**k)
            raise ValueError('synthetic lost save acknowledgement')
        return original(*a,**k)
    monkeypatch.setattr(ui,'save_named_recipe',uncertain);QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.saved_path is None and d.isVisible();marker=d._operation_source_marker
    QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d);assert len(calls)==2 and calls[0]==calls[1] and d._operation_source_marker==marker

@pytest.mark.parametrize('theme',['dark','light'])
def test_composition_conflicts_and_stale_source_preserve_reading(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.generation_saved_work import read_recipe_import_evidence
    apply_theme(qt_test_scope.app,theme,False);path=_composition_file(tmp_path);d=_show(qt_test_scope,tmp_path,monkeypatch,path);d.resize(1000,900)
    QTest.mouseClick(d.compose_toggle,Qt.LeftButton);QTest.mouseClick(d.add_block_button,Qt.LeftButton);d.preset_choice.setCurrentIndex(2);QTest.mouseClick(d.add_block_button,Qt.LeftButton)
    assert not d.use_composition_button.isEnabled();capture(d,theme+'-composed','01_unresolved_setting_choices')
    for field,key in [('steps','Style'),('negative_prompt','Character')]:
        c=d._conflict_controls[field];c.setFocus();QTest.keyClick(c,Qt.Key_End if key=='Style' else Qt.Key_Down)
        if c.currentData()!=key:c.setCurrentIndex(next(i for i in range(c.count()) if c.itemData(i)==key))
    _click_scrolled_control(d,d.use_composition_button);d.part_fields['other'].setFocus();QTest.keyClicks(d.part_fields['other'],', authored fixture choice');QTest.mouseClick(d.review_button,Qt.LeftButton)
    before=state(d);guide,lib=reading(d,library);lib._reader.close();lib.close();guide.close();assert state(d)==before
    # Generated source changes; independent authored text must survive reacceptance.
    import json
    payload=json.loads(path.read_text(encoding='utf-8'));payload['Character']['param_map']['prompt']='changed fixture';path.write_text(json.dumps(payload),encoding='utf-8')
    text=d.part_fields['other'].text();QTest.mouseClick(d.save_button,Qt.LeftButton);assert d.saved_path is None and 'changed' in d.status.text().lower();capture(d,theme+'-composed','02_stale_source_retains_authored_words')
    _click_scrolled_control(d,d.refresh_file_button);_click_scrolled_control(d,d.use_composition_button);assert d.part_fields['other'].text()==text;QTest.mouseClick(d.review_button,Qt.LeftButton);QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d)
    evidence=read_recipe_import_evidence(d.storage_root,d.saved_path)['import'];assert [row['key'] for row in evidence['selected_presets']]==['Character','Style'] and evidence['choices']['steps']=='Style'

@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_and_search_return_precede_import_save(qt_test_scope,library,tmp_path,monkeypatch,theme):
    import qt_app.learning_help_search as help_ui
    from core.learning_help_catalog import help_guide_topics
    d,path=make(qt_test_scope,tmp_path,monkeypatch,theme);guide,lib=reading(d,library);lib._reader.close();lib.note.setPlainText('Synthetic note requiring save');original=library[0].save_note
    monkeypatch.setattr(library[0],'save_note',lambda *a,**k:(_ for _ in ()).throw(ValueError('synthetic note write failure')));QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel);before=state(d);calls=d.jobs.calls;QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and d.jobs.calls==calls
    capture(lib,theme+'-note','01_failed_note_retains_import')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);lib.close()
    entered,release=Event(),Event();topics=help_guide_topics([('synthetic:swarm','Synthetic local file','## Save\n\nReview then save.','synthetic:G23D1')])
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('synthetic search return')
    monkeypatch.setattr(help_ui,'bundled_help_topics',lambda:topics);monkeypatch.setattr(help_ui,'search_help_guides',held)
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'save');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.mouseClick(d.save_button,Qt.LeftButton);assert state(d)==before and d.jobs.calls==calls
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());assert state(d)==before and d.jobs.calls==calls
        QTest.mouseClick(d.save_button,Qt.LeftButton);saved(d)
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)

@pytest.mark.parametrize('theme',['dark','light'])
def test_real_saved_setup_entry_to_keep_for_later(qt_test_scope,library,tmp_path,monkeypatch,theme):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from qt_app.theme import apply_theme
    from qt_app.generation_saved_work_dialog import SavedGenerationWorkDialog
    apply_theme(qt_test_scope.app,theme,False);path=_file(tmp_path);raw=path.read_bytes();monkeypatch.setattr(ui.QFileDialog,'getOpenFileName',lambda *a,**k:(str(path),'JSON'))
    home=qt_test_scope.show(SavedGenerationWorkDialog(_Jobs(),tmp_path/'saved','recipes'),size=(1100,900));errors=[];seen=[]
    def interact():
        active=QApplication.activeModalWidget()
        try:
            if isinstance(active,ui.SwarmSetupFileDialog):
                seen.append(active);capture(active,theme+'-entry','01_source_empty')
                QTest.mouseClick(active.choose_file_button,Qt.LeftButton);active.preset_choice.setFocus();QTest.keyClick(active.preset_choice,Qt.Key_Down)
                _click_scrolled_control(active,active.use_preset_button);QTest.mouseClick(active.review_button,Qt.LeftButton);capture(active,theme+'-entry','02_reviewed_from_saved_home');QTest.mouseClick(active.save_button,Qt.LeftButton)
                QTimer.singleShot(20,interact)
            elif isinstance(active,QMessageBox):
                capture(active,theme+'-entry','03_saved_keep_for_later');QTest.mouseClick(next(b for b in active.buttons() if b.text()=='Keep for Later'),Qt.LeftButton)
            else:raise AssertionError('Expected actual local import modal')
        except BaseException as exc:
            errors.append(exc)
            if active:active.reject()
    QTimer.singleShot(20,interact);QTest.mouseClick(home.swarm_setup_button,Qt.LeftButton)
    assert not errors,errors;assert len(seen)==1 and seen[0].saved_path.exists() and home.isVisible() and path.read_bytes()==raw
    assert load_recipe(seen[0].saved_path)==seen[0].recipe
