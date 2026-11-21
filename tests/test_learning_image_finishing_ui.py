"""Source-only finishing reading tests; real source/pixel operations forbidden."""
from pathlib import Path
from types import SimpleNamespace
import os
import copy,json
from threading import Event
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QPushButton,QMessageBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture

METHODS=['inspect_winner','preview_finish','load_saved_versions','preview_original_image',
         'preview_saved_image','create_version','send_to_ingest','refine_winner']


def make(scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import generation_finishing_dialog as ui
    repo=Path(__file__).resolve().parents[1];root=(tmp_path/'synthetic-finishing').resolve()
    assert root.is_relative_to(repo) and not root.exists()
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    paths=[root/('gen-'+c*32)/'result.png' for c in ['a','b']];calls=[];cancelled=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual finishing/source/receipt/pixel/job dispatch forbidden')
    for name in ['execute_generation_finish','discover_generation_finishes','inspect_generation_finish_source',
                 'preview_generation_finish','verified_generation_refinement','verify_generation_finish',
                 'read_stable_training_source','CoordinatedCallTask']:monkeypatch.setattr(ui,name,forbidden)
    jobs=SimpleNamespace(submit_observed=forbidden,cancel=cancelled.append)
    d=ui.GenerationFinishingDialog(jobs,root,paths,forbidden,settings=SimpleNamespace(gallery_blur_unknown=True))
    assert d._task is None and not calls and not root.exists()
    scope.show(d,size=(820,800))
    return SimpleNamespace(d=d,scope=scope,root=root,paths=paths,calls=calls,cancelled=cancelled)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    assert not o.calls and not o.root.exists()
    if isValid(o.d):o.d.close()


def state(o):
    d=o.d
    return (d.winner.currentIndex(),d.final_width.value(),d.final_height.value(),d.scale_preset.currentIndex(),
            copy.deepcopy(d._source_details),copy.deepcopy(d._size_by_source),copy.deepcopy(d._preview),
            copy.deepcopy(d._finished),copy.deepcopy(d._versions),copy.deepcopy(d._selected_version_fingerprint),
            d._task,d._closing,d._finished_close,d._timer.isActive(),d.status.text(),d.isVisible(),tuple(o.calls),tuple(o.cancelled))


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.closes=0;self.show()
    def closeEvent(self,event):
        self.closes+=1
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


def read(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def note(d,library):
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    lib.note.setFocus();QTest.keyClicks(lib.note,'Independent finishing reading note')
    return guide,lib


def save_note(lib,library):
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:image-finishing')=='Independent finishing reading note'


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def test_exact_finishing_body_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:image-finishing')
    assert a['body']==SECTION_HELP['image-finishing'] and LEARNING_CONTEXT_TOPICS['image-finishing']==a['topic_id']
    assert a['body']==json.loads(Path('docs/LEARNING_IMAGE_FINISHING_PLAN.json').read_bytes())['new_guide']['body']


@pytest.mark.parametrize('method',METHODS)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_finishing_operations_refuse_before_effects(owner,method,marker):
    d=owner.d;child=Reading(d,marker);before=state(owner)
    assert getattr(d,method)() is None and state(owner)==before and child.closes==1
    child.refuse=False;child.close();QTest.qWait(20);assert state(owner)==before


@pytest.mark.parametrize('method',['accept','reject','done','closeEvent'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_finishing_results_and_close_refuse_before_completion(owner,method,marker):
    d=owner.d;events=[];d.finished.connect(events.append);child=Reading(d,marker);before=state(owner)
    if method=='done':d.done(QDialog.Accepted)
    elif method=='closeEvent':
        event=QCloseEvent();d.closeEvent(event);assert not event.isAccepted()
    else:getattr(d,method)()
    assert state(owner)==before and not events and child.closes==1
    child.refuse=False;child.close();QTest.qWait(20);assert state(owner)==before


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_finishing_f1_full_guide_return_and_sizes_retained(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.final_width.setValue(640);d.final_height.setValue(320)
    before=state(owner);group=theme+'-finishing-guide';capture(d,group,'01_finishing_choices')
    d.activateWindow();d.final_width.setFocus();wait_for(d.final_width.hasFocus);QTest.keyClick(d.final_width,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Image Finishing Help'
    scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=read(d,library);assert lib._context=='image-finishing'
    r=lib._reader;scroll(r.guide,r,group,'03_reader');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(r.find_text,'Close Finishing again');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
    r.close();lib.close();guide.close();assert state(owner)==before and not owner.root.exists()


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_holds_visible_inspect_and_close_until_explicit_close(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);guide,lib=note(d,library);original=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic finishing note unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);prompts=[]
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:prompts.append('warning') or QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=state(owner);QTest.mouseClick(d.inspect_button,Qt.LeftButton);assert state(owner)==before
    assert not d.close() and d.isVisible() and not d._closing
    capture(lib,theme+'-finishing-note','01_failed_note_holds_intents')
    monkeypatch.setattr(library[0],'save_note',original);save_note(lib,library);QTest.qWait(80)
    assert d.isVisible() and not d._closing and not owner.calls
    lib.close();guide.close();capture(d,theme+'-finishing-note','02_note_saved_owner_retained')
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert not d.isVisible() and d._finished_close


@pytest.mark.parametrize('theme',['dark','light'])
def test_terminal_note_refusal_stops_polling_and_explicit_retry_finishes_once(owner,library,monkeypatch,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);guide,lib=note(d,library);events=[];d.background_work_finished.connect(lambda:events.append('terminal'))
    prompts=[];monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:prompts.append('warning') or QMessageBox.Cancel)
    task=SimpleNamespace(job_id='synthetic-finishing-job');d._task=task;d._update_actions()
    assert d.cancel_button.isEnabled();QTest.mouseClick(d.cancel_button,Qt.LeftButton)
    assert owner.cancelled==[task.job_id] and lib._note_dirty()
    assert d.request_background_shutdown() is True
    assert owner.cancelled==[task.job_id,task.job_id] and d._timer.isActive() and not events
    # Simulate only the coordinator terminal callback; no worker/service runs.
    d._failed(task,'Synthetic finishing cancellation completed')
    assert d._closing and not d._finished_close and d.isVisible() and not d._timer.isActive()
    assert not events and d.close_button.isEnabled() and not d.inspect_button.isEnabled()
    assert 'Close Finishing again' in d.status.text();n=len(prompts);assert n==1
    QTest.qWait(180);assert len(prompts)==n and not events
    capture(lib,theme+'-finishing-terminal','01_terminal_note_retained')
    save_note(lib,library);QTest.qWait(180)
    assert d.isVisible() and not d._finished_close and not d._timer.isActive() and not events
    lib.close();guide.close();capture(d,theme+'-finishing-terminal','02_explicit_close_ready')
    QTest.mouseClick(d.close_button,Qt.LeftButton)
    assert not d.isVisible() and d._finished_close and not d._timer.isActive() and events==['terminal']


def test_active_close_waits_for_controlled_drain_and_finished_fast_path(owner):
    d=owner.d;events=[];d.background_work_finished.connect(lambda:events.append('terminal'))
    task=SimpleNamespace(job_id='synthetic-finishing-job');d._task=task;d._update_actions()
    assert not d.close() and d._closing and d.isVisible() and not d._finished_close and not events
    assert owner.cancelled==[task.job_id]
    d._failed(task,'Synthetic drain complete');assert d._finished_close and not d.isVisible() and events==['terminal']
    event=QCloseEvent();d.closeEvent(event);assert event.isAccepted() and events==['terminal']


def test_ordinary_selection_queues_guarded_inspection_without_replay(owner):
    d=owner.d;child=Reading(d,'collectigenLearningLibraryOwner');d.final_width.setValue(640)
    d.winner.setCurrentIndex(1);QTest.qWait(50)
    assert d.winner.currentIndex()==1 and d.final_width.value()==640 and not owner.calls and child.closes==1
    child.refuse=False;child.close();QTest.qWait(60);assert not owner.calls


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_finishing_help_search_holds_inspect_and_close_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False);topics=help_guide_topics([('generated:finish','Synthetic finish','## Finish\n\nRead first.','synthetic:G53A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'finish');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();capture(search,theme+'-finishing-search','01_waiting_search')
        QTest.mouseClick(d.inspect_button,Qt.LeftButton);assert not owner.calls and not d._closing
        assert not d.close() and d.isVisible() and not d._closing
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(60)
        assert not owner.calls and d.isVisible() and not d._closing
        capture(d,theme+'-finishing-search','02_deliberate_close_ready');QTest.mouseClick(d.close_button,Qt.LeftButton);assert not d.isVisible()
    finally:release.set()


def test_finishing_constructor_uses_only_explicit_nonexistent_owned_paths(qt_test_scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import generation_finishing_dialog as ui
    repo=Path(__file__).resolve().parents[1]
    root=(tmp_path/'synthetic-finishing').resolve()
    assert root.is_relative_to(repo) and not root.exists()
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    paths=[root/('gen-'+c*32)/'result.png' for c in ['a','b']]
    calls=[]
    def forbidden(*args,**kwargs):
        calls.append('forbidden')
        raise AssertionError('G53A constructor must not inspect pixels,receipts,services or dispatch work')
    for name in ['execute_generation_finish','discover_generation_finishes',
                 'inspect_generation_finish_source','preview_generation_finish',
                 'verified_generation_refinement','verify_generation_finish',
                 'read_stable_training_source','CoordinatedCallTask']:
        monkeypatch.setattr(ui,name,forbidden)
    jobs=SimpleNamespace(submit_observed=forbidden,cancel=forbidden)
    d=ui.GenerationFinishingDialog(jobs,root,paths,forbidden,
        settings=SimpleNamespace(gallery_blur_unknown=True))
    try:
        assert d.paths==tuple(paths) and d.storage_root==root
        assert d.winner.count()==2 and d._task is None
        assert not d._source_details and not d._finished and not d._versions
        assert not root.exists() and not any(p.exists() for p in paths)
        assert d.image_preview.path is None and not d.isVisible() and not calls
    finally:
        # No work was dispatched; ordinary existing Close needs no cancellation.
        d.close()
        qt_test_scope.app.processEvents()
    assert not calls and not root.exists()
