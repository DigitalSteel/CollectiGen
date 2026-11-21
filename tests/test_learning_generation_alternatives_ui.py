"""Owned temporary candidate groups and reading; no generator/receipt/image jobs."""
from pathlib import Path
from types import SimpleNamespace as NS,ModuleType
from threading import Event
import copy,json,os,sys
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import isValid
from test_generation_experiment_ui import Owner,ImmediateTask
from test_learning_focused_help_ui import library,wait_for,capture

METHODS=['create_group','open_group','open_exact_group','reorder','prepare_group','start_group','retry_selected','reconcile',
         'compare_selected','use_selected','finish_selected','ingest_selected','reject','closeEvent']


def make(scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from core.generation_execution import GenerationExecutionService
    from qt_app import generation_experiment_dialog as ui
    repo=Path(__file__).resolve().parents[1];root=(tmp_path/'synthetic-alternatives').resolve()
    assert root.is_relative_to(repo) and not root.exists()
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    forbidden_calls=[];tasks=[]
    def forbidden(*a,**k):forbidden_calls.append('forbidden');raise AssertionError('Real service/retained source/child browser forbidden in G52A')
    for name in ['history','recover','verified_output_paths','submit']:monkeypatch.setattr(GenerationExecutionService,name,forbidden)
    browser=ModuleType('qt_app.generation_saved_work_dialog');browser.SavedGenerationWorkDialog=forbidden
    monkeypatch.setitem(sys.modules,'qt_app.generation_saved_work_dialog',browser)
    class OwnedTask(ImmediateTask):
        def __init__(self,jobs,name,call,**kwargs):
            assert name in ['Save generation alternatives','Save candidate favorite','Save candidate order','Open exact generation alternatives'],name
            tasks.append(name);super().__init__(jobs,name,call,**kwargs)
        def start(self):
            # Real completion is asynchronous. Queue the reused synthetic task so
            # Favorite's itemChanged signal finishes before refresh clears items.
            QTimer.singleShot(0,super().start)
    monkeypatch.setattr(ui,'CoordinatedCallTask',OwnedTask)
    owner=Owner(root);d=ui.GenerationExperimentDialog(owner)
    assert d.service.root==root and not root.exists() and not tasks and not forbidden_calls
    scope.show(d,size=(1200,850))
    return NS(d=d,owner=owner,root=root,tasks=tasks,forbidden=forbidden_calls,scope=scope)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    if isValid(o.d):o.d.reject()
    assert not o.forbidden


def build(o):
    d=o.d;d.group_name.setFocus();QTest.keyClicks(d.group_name,'Synthetic reviewed choices')
    d.count.setValue(2);QTest.mouseClick(d.build,Qt.LeftButton);wait_for(lambda:d._task is None and d.path is not None)
    assert d.path.resolve().is_relative_to(o.root) and d.path.exists() and d.workspaces.currentIndex()==1
    from core.generation_experiments import load_experiment
    saved,digest=load_experiment(d.path);assert saved==d.experiment and digest==d.digest
    return saved


def state(o):
    d=o.d
    return (copy.deepcopy(d.experiment),d.path,d.digest,copy.deepcopy(d.prepared),copy.deepcopy(d.review_identity),
        d._running,d._pause,d._cancel_requested,d._task,d._job,d._row_id,d._creating_backup,d.workspaces.currentIndex(),
        d.group_name.text(),d.values.toPlainText(),d.axis.currentData(),d.status.text(),d.isVisible(),
        tuple(d.tree.topLevelItem(i).checkState(0) for i in range(d.tree.topLevelItemCount())),
        tuple(x['id'] for x in d.selected()),d.path.read_bytes() if d.path else None,tuple(o.tasks))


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
        old=bar.value();bar.setValue(min(bar.maximum(),old+max(1,int(bar.pageStep()*.8))));QTest.qWait(15)
        assert bar.value()>old and n<40


def test_exact_alternatives_body_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-alternatives')
    assert a['body']==SECTION_HELP['generation-alternatives'] and LEARNING_CONTEXT_TOPICS['generation-alternatives']==a['topic_id']
    for phrase in ['32 candidates','current group choice','Cancel Current Work','no refused action is replayed']:assert phrase in a['body']


def test_canonical_service_constructor_uses_only_owned_empty_root(owner):
    assert not owner.root.exists() and not owner.tasks and not owner.d.experiment and owner.d._thumb_task is None


@pytest.mark.parametrize('method',METHODS)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_fifteen_boundary_command_cases_refuse_before_effects(owner,monkeypatch,method,marker):
    from qt_app import generation_experiment_dialog as ui
    build(owner);d=owner.d;calls=[];original=ui.close_learning_libraries
    def settle(*a):calls.append('settle');return original(*a)
    monkeypatch.setattr(ui,'close_learning_libraries',settle)
    child=Reading(d,marker);before=state(owner)
    if method=='open_exact_group':result=d.open_exact_group(d.path,d.digest,d.experiment['id']);assert result is False
    elif method=='reorder':result=d.reorder(1)
    elif method=='closeEvent':
        event=QCloseEvent();result=d.closeEvent(event);assert not event.isAccepted()
    else:result=getattr(d,method)()
    if method!='open_exact_group':assert result is None
    assert calls==['settle'] and state(owner)==before and not owner.forbidden
    child.refuse=False;child.close();QTest.qWait(20);assert state(owner)==before and calls==['settle']


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_alternatives_f1_full_read_and_advanced_form_retained(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.group_name.setFocus();QTest.keyClicks(d.group_name,'Unsaved group form')
    d.axis.setCurrentIndex(d.axis.findData('steps'));d.values.setPlainText('12\n18');before=state(owner);group=theme+'-alternatives-guide'
    capture(d,group,'01_create_form');d.activateWindow();d.group_name.setFocus();wait_for(d.group_name.hasFocus);QTest.keyClick(d.group_name,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Generation Alternatives Help'
    scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=read(d,library);assert lib._context=='generation-alternatives';r=lib._reader
    scroll(r.guide,r,group,'03_reader');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'current group choice');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
    r.close();lib.close();guide.close();assert state(owner)==before
    d.column_axis.setCurrentIndex(d.column_axis.findData('cfg_scale'));d.column_values.setPlainText('4\n6')
    capture(d,group,'04_two_setting_grid');assert '4' in d.grid_summary.text() and not owner.root.exists()
    bar=d.setup_scroll.verticalScrollBar();bar.setValue(bar.maximum());QTest.qWait(20)
    capture(d,group,'05_two_setting_form_bottom')


@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_refuses_visible_favorite_and_hide_then_deliberate_retry(owner,monkeypatch,library,theme):
    from qt_app.theme import apply_theme
    from core.generation_experiments import load_experiment
    build(owner);d=owner.d;apply_theme(owner.scope.app,theme,False);guide,lib=read(d,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Independent alternatives reading note')
    original=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note destination unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    before=d.path.read_bytes();changes=[];d.tree.itemChanged.connect(lambda _item,column:changes.append(column))
    d.tree.setCurrentItem(d.tree.topLevelItem(0),0);QTest.keyClick(d.tree,Qt.Key_Space)
    assert changes==[0] and d.tree.topLevelItem(0).checkState(0)==Qt.Unchecked
    assert d.experiment['candidates'][0]['favorite'] is False and d.path.read_bytes()==before
    assert not d.close() and d.isVisible();d.reject();assert d.isVisible()
    group=theme+'-alternatives-note';capture(lib,group,'01_failed_note_restores_checkbox_holds_hide')
    monkeypatch.setattr(library[0],'save_note',original);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-alternatives')=='Independent alternatives reading note';lib.close();guide.close();QTest.qWait(20)
    assert d.isVisible() and d.path.read_bytes()==before
    QTest.keyClick(d.tree,Qt.Key_Space);wait_for(lambda:d._task is None)
    assert load_experiment(d.path)[0]['candidates'][0]['favorite'] is True
    assert d.tree.topLevelItem(0).checkState(0)==Qt.Checked;capture(d,group,'02_deliberate_favorite_saved_readback')
    QTest.mouseClick(d.close_button,Qt.LeftButton);assert not d.isVisible()


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_help_search_refuses_group_creation_until_retry(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False);topics=help_guide_topics([('generated:alternatives','Synthetic group','## Group\n\nRead before create.','synthetic:G52A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'group');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-alternatives-search';capture(search,group,'01_waiting_search')
        QTest.mouseClick(d.build,Qt.LeftButton);assert not d.experiment and not owner.tasks and not owner.root.exists()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20);guide.close();assert not d.experiment
        build(owner);capture(d,group,'02_deliberate_group_saved_readback')
    finally:release.set()


def test_pause_cancel_shutdown_remain_available_with_unsaved_reading(owner,library):
    build(owner);d=owner.d;guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Unsaved cancellation note')
    before=d.path.read_bytes();d._running=True;d._job=NS(id='synthetic-owned-job',state='running');d.refresh_actions()
    assert d.pause.isEnabled() and d.cancel.isEnabled();QTest.mouseClick(d.pause,Qt.LeftButton);assert d._pause and lib._note_dirty()
    QTest.mouseClick(d.cancel,Qt.LeftButton);assert owner.owner.cancelled==['synthetic-owned-job'] and d._cancel_requested
    d.request_shutdown();assert owner.owner.cancelled==['synthetic-owned-job','synthetic-owned-job']
    assert lib._note_dirty() and d.path.read_bytes()==before and d.isVisible()
    capture(d,'alternatives-cancel','01_controlled_cancel_available_while_reading')
    d._job=None;d._running=False;QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty());lib.close();guide.close()


def test_group_save_failure_restores_previous_group_then_retry_saves(owner,monkeypatch):
    from qt_app import generation_experiment_dialog as ui
    from core.generation_experiments import load_experiment
    old=build(owner);d=owner.d;path=d.path;raw=path.read_bytes();original=ui.save_experiment
    def fail(*a,**k):raise OSError('Synthetic group destination unavailable')
    monkeypatch.setattr(ui,'save_experiment',fail)
    tab=d.workspaces.tabBar();QTest.mouseClick(tab,Qt.LeftButton,pos=tab.tabRect(0).center());QTest.mouseClick(d.build,Qt.LeftButton);wait_for(lambda:d._task is None)
    assert d.experiment==old and d.path==path and path.read_bytes()==raw and 'Synthetic group destination' in d.status.text()
    capture(d,'alternatives-save-failure','01_previous_group_retained')
    monkeypatch.setattr(ui,'save_experiment',original);QTest.mouseClick(d.build,Qt.LeftButton);wait_for(lambda:d._task is None and d.path!=path)
    assert load_experiment(d.path)[0]==d.experiment and path.read_bytes()==raw;capture(d,'alternatives-save-failure','02_deliberate_new_group_saved')


def test_exact_group_pointer_stale_refusal_keeps_current_group(owner):
    old=build(owner);d=owner.d;before=d.path.read_bytes()
    assert d.open_exact_group(d.path,'0'*64,d.experiment['id']) is True
    wait_for(lambda:d._task is None)
    assert d.experiment==old and d.path.read_bytes()==before and 'changed' in d.status.text()
