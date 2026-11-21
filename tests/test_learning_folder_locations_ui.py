"""Real shared folder widget in isolated source hosts; no user paths or native Root."""
from pathlib import Path
from types import SimpleNamespace as NS
from copy import deepcopy
from threading import Event
import json,os
import pytest
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut,QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox,QPushButton,QVBoxLayout,QMainWindow
from shiboken6 import isValid
from core.settings import AppSettings
from core.model_resource_registry import ModelResourceRegistry
from core.folder_locations import APP_FOLDERS
from qt_app.folder_locations import FolderLocationsWidget,FolderLocationsDialog
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_rule_intent_ui import reading


def construct(scope,tmp_path,monkeypatch,kind='modal'):
    from core.paths import USER_DATA_DIR
    repo=Path(__file__).resolve().parents[1];root=(tmp_path/'synthetic-folders').resolve()
    assert root.is_relative_to(repo) and not root.exists()
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    for name in ['OneDrive','OneDriveCommercial','OneDriveConsumer']:monkeypatch.delenv(name,raising=False)
    root.mkdir();settings_path=root/'settings.json';registry=ModelResourceRegistry(root/'registry.json')
    settings=AppSettings();settings.library_profiles=[];settings.history_storage={};settings.structured_history_storage={}
    for key,_ in APP_FOLDERS:setattr(settings,key,str(root/key))
    original_save=settings.save
    settings.save=lambda:original_save(settings_path) # Canonical writer;explicit owned file.
    host=FolderLocationsDialog() if kind=='modal' else QMainWindow()
    host.setWindowTitle('Synthetic '+kind+' storage tasks')
    widget=FolderLocationsWidget(settings,host,registry=registry,resolution_path=root/'resize.json',
        settings_path=settings_path,task_navigation=True)
    if kind=='modal':
        host.editor=widget;layout=QVBoxLayout(host);layout.addWidget(widget)
        buttons=QDialogButtonBox(QDialogButtonBox.Close);buttons.rejected.connect(host.reject);layout.addWidget(buttons)
    else:
        host.setCentralWidget(widget)
        # Root owns F1 for embedded pages. Use its stock nearest-focus relay in
        # this standalone source host;this does not execute or qualify Root.
        from qt_app.components import show_focused_context_help
        relay=QShortcut(QKeySequence('F1'),host)
        relay.activated.connect(lambda:show_focused_context_help(widget,QApplication.focusWidget()))
        host._source_help_relay=relay
    for field in widget.fields.values():
        if field.text():assert Path(field.text()).resolve().is_relative_to(root),field.accessibleName()
    assert not settings.library_profiles and not settings.history_storage and not settings.structured_history_storage
    scope.show(host,size=(1080,840))
    return NS(host=host,w=widget,settings=settings,path=settings_path,registry=registry,root=root,scope=scope,kind=kind)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=construct(qt_test_scope,tmp_path,monkeypatch);yield o
    cleanup(o,monkeypatch)


def cleanup(o,monkeypatch):
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.Discard)
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Discard)
    if isValid(o.w):
        for child in o.w.findChildren(Reading):child.refuse=False;child.close()
        o.w.reload() # Synthetic paths only;discard owned fixture drafts during teardown.
    if isValid(o.host):o.host.close()


class Reading(QDialog):
    def __init__(self,parent,marker):
        super().__init__(parent);self.setProperty(marker,True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)


def snapshot(o):
    w=o.w
    return (deepcopy({g:w._group_values(g) for g in w.groups}),w.task_nav.currentRow(),
        tuple(w.group_status[g].text() for g in w.groups),o.path.read_bytes() if o.path.exists() else None)


def button(w,group,text):return next(b for b in w.groups[group].findChildren(QPushButton) if b.text()==text)
def task(w,index):
    w.window().activateWindow();w.task_nav.setFocus();wait_for(w.task_nav.hasFocus)
    QTest.keyClick(w.task_nav,Qt.Key_Home)
    for _ in range(index):QTest.keyClick(w.task_nav,Qt.Key_Down)
    assert w.task_nav.currentRow()==index
def enter(field,text):field.setFocus();QTest.keyClick(field,Qt.Key_A,Qt.ControlModifier);QTest.keyClicks(field,text)


def test_exact_folder_overview_and_prior_specific_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());a=next(t for t in c['topics'] if t['topic_id']=='learning:folder-locations')
    assert LEARNING_CONTEXT_TOPICS['folder-locations']==a['topic_id'] and a['body']==SECTION_HELP['folder-locations']
    assert LEARNING_CONTEXT_TOPICS['fast-storage']=='learning:fast-storage'
    for phrase in ['share Save Model Settings','not one transaction','only that group','not zero I/O','No refused action is replayed']:assert phrase in a['body']


def test_real_widget_constructor_has_only_explicit_synthetic_paths(owner):
    assert len(owner.w.groups)==6 and owner.w.task_nav.count()==7
    assert owner.w.task_nav.currentRow()==0 and not owner.path.exists() and not owner.registry.path.exists()


def test_reading_settlement_does_not_close_unrelated_window_guide(owner):
    other=Reading(owner.host,'collectigenLearningLibraryOwner')
    try:
        assert owner.w._settle_learning_reading() and other.isVisible()
    finally:other.refuse=False;other.close()


@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
@pytest.mark.parametrize('route',['save','discard','leave','folder','model-root','template'])
def test_six_guards_precede_effects_and_require_retry(owner,monkeypatch,marker,route):
    import qt_app.folder_locations as ui
    w=owner.w;w.fields['ingest_directory'].setText(str(owner.root/'changed-incoming'))
    w.family_root.setText(str(owner.root/'model-root'));calls=[]
    monkeypatch.setattr(ui.QFileDialog,'getExistingDirectory',lambda *a,**k:calls.append('picker') or '')
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:calls.append('question') or QMessageBox.Cancel)
    child=Reading(w,marker);before=snapshot(owner)
    def dispatch():
        if route=='save':return w.save_group('app')
        if route=='discard':return w.reload_group('app')
        if route=='leave':return w.confirm_leave()
        if route=='folder':return w.choose('ingest_directory')
        if route=='model-root':return w.choose_family_root()
        return w.stage_family_template()
    result=dispatch();assert snapshot(owner)==before and not calls
    if route in ['save','leave']:assert result is False
    child.refuse=False;child.close();QTest.qWait(20);assert snapshot(owner)==before and not calls
    dispatch()
    if route=='save':assert owner.path.exists() and owner.settings.ingest_directory.endswith('changed-incoming')
    elif route=='discard':assert w.fields['ingest_directory'].text()==owner.settings.ingest_directory
    elif route=='leave':assert calls==['question']
    elif route in ['folder','model-root']:assert calls==['picker']
    else:assert w.family_destinations.rows() and not (owner.root/'model-root').exists()


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);QTest.qWait(15);assert browser.textCursor().position()==0
    bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        old=bar.value();bar.setValue(min(bar.maximum(),old+max(1,int(bar.pageStep()*.8))));QTest.qWait(15)
        assert bar.value()>old and n<30


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('kind',['modal','embedded'])
def test_visible_overview_specific_f1_full_read_and_retained_tasks(qt_test_scope,tmp_path,monkeypatch,library,theme,kind):
    from qt_app.theme import apply_theme
    o=construct(qt_test_scope,tmp_path,monkeypatch,kind);w=o.w;apply_theme(qt_test_scope.app,theme,False)
    try:
        enter(w.fields['ingest_directory'],str(o.root/'pending-incoming'));before=snapshot(o)
        group=theme+'-'+kind+'-folders-guide';capture(o.host,group,'01_ordinary_task_draft')
        o.host.activateWindow();w.fields['ingest_directory'].setFocus();wait_for(w.fields['ingest_directory'].hasFocus)
        QTest.keyClick(w.fields['ingest_directory'],Qt.Key_F1);wait_for(lambda:w.help_button._help_dialog is not None)
        guide=w.help_button._help_dialog;assert guide.windowTitle()=='Folder Locations Help'
        if kind=='modal':scroll(guide.guide,guide,group,'02_overview')
        else:capture(guide,group,'02_overview_00')
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
        wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
        lib=library[1][-1];assert lib._context=='folder-locations';r=lib._reader
        if kind=='modal':scroll(r.guide,r,group,'03_library')
        else:capture(r,group,'03_library_00')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'not one transaction');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
        r.close();lib.close();guide.close();assert snapshot(o)==before
        task(w,5);w.storage_policy.mode.setFocus();wait_for(w.storage_policy.mode.hasFocus)
        QTest.keyClick(w.storage_policy.mode,Qt.Key_End)
        assert w.storage_policy.mode.currentData()=='tiered'
        capture(o.host,group,'04_advanced_storage_draft')
        QTest.keyClick(w.storage_policy.mode,Qt.Key_F1)
        wait_for(lambda:w.storage_policy.help_button._help_dialog is not None)
        specific=w.storage_policy.help_button._help_dialog;assert specific.windowTitle()=='Fast Storage Help'
        capture(specific,group,'05_specific_fast_storage');specific.close()
        task(w,0);assert w.fields['ingest_directory'].text().endswith('pending-incoming') and not o.path.exists()
        assert w.storage_policy.mode.currentData()=='tiered' and 'models' in w.dirty_groups()
    finally:cleanup(o,monkeypatch)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('kind',['modal','embedded'])
def test_visible_note_failure_guard_canonical_save_retry_readback(qt_test_scope,tmp_path,monkeypatch,library,theme,kind):
    from qt_app.theme import apply_theme
    o=construct(qt_test_scope,tmp_path,monkeypatch,kind);w=o.w;apply_theme(qt_test_scope.app,theme,False)
    try:
        expected=str(o.root/'new-incoming');enter(w.fields['ingest_directory'],expected)
        guide,lib=reading(w,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);assert lib.note.isVisible()
        enter(lib.note,'Synthetic folder reading note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        original_note=library[0].save_note
        def fail(*a,**k):raise OSError('Synthetic note destination unavailable')
        monkeypatch.setattr(library[0],'save_note',fail)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
        before=snapshot(o);save=button(w,'app','Save Storage Folders');discard=button(w,'app','Discard Changes')
        QTest.mouseClick(save,Qt.LeftButton);QTest.mouseClick(discard,Qt.LeftButton)
        assert snapshot(o)==before and not o.path.exists() and w.confirm_leave() is False
        if kind=='modal':assert not o.host.close() and o.host.isVisible()
        group=theme+'-'+kind+'-folders-note';capture(lib,group,'01_failed_note_refuses_intent')
        monkeypatch.setattr(library[0],'save_note',original_note)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:folder-locations')=='Synthetic folder reading note'
        lib.close();guide.close();QTest.qWait(20);assert not o.path.exists()
        original_settings=o.settings.save
        def fail_settings(*a,**k):raise OSError('Synthetic settings file unavailable')
        monkeypatch.setattr(o.settings,'save',fail_settings)
        QTest.mouseClick(save,Qt.LeftButton)
        assert not o.path.exists() and o.settings.ingest_directory!=expected
        assert w.fields['ingest_directory'].text()==expected and 'Nothing was saved' in w.group_status['app'].text()
        capture(o.host,group,'02_settings_failure_keeps_draft')
        monkeypatch.setattr(o.settings,'save',original_settings)
        QTest.mouseClick(save,Qt.LeftButton)
        assert AppSettings.load(o.path).ingest_directory==expected
        assert not w.dirty_groups() and 'Folders saved' in w.group_status['app'].text()
        capture(o.host,group,'03_canonical_saved_readback')
        # A later discard reloads only its own draft and is not Undo Save.
        enter(w.fields['ingest_directory'],str(o.root/'discarded-incoming'))
        w.fields['output_root'].setText(str(o.root/'pending-resize'))
        QTest.mouseClick(discard,Qt.LeftButton)
        assert w.fields['ingest_directory'].text()==expected
        assert w.fields['output_root'].text().endswith('pending-resize')
        assert AppSettings.load(o.path).ingest_directory==expected
        capture(o.host,group,'04_group_discard_preserves_other_draft')
    finally:cleanup(o,monkeypatch)


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_search_refuses_storage_save_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    import qt_app.learning_help_search as helper
    o=owner;w=o.w;apply_theme(o.scope.app,theme,False)
    enter(w.fields['ingest_directory'],str(o.root/'pending-search-incoming'));before=snapshot(o)
    topics=help_guide_topics([('generated:folders','Synthetic folders','## Save\n\nGroup authority.','synthetic:G49A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic folder search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(w.help_button,Qt.LeftButton);guide=w.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'folders');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
        capture(search,theme+'-folders-search','01_waiting_search')
        QTest.mouseClick(button(w,'app','Save Storage Folders'),Qt.LeftButton);assert snapshot(o)==before and not o.path.exists()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20)
        assert not o.path.exists();guide.close()
        QTest.mouseClick(button(w,'app','Save Storage Folders'),Qt.LeftButton)
        assert AppSettings.load(o.path).ingest_directory.endswith('pending-search-incoming')
        capture(o.host,theme+'-folders-search','02_deliberate_saved_readback')
    finally:release.set()


@pytest.mark.parametrize('theme',['dark','light'])
def test_public_incoming_folder_factory_visible_save_and_help(owner,monkeypatch,theme):
    from qt_app.folder_locations import open_folder_locations
    from qt_app.theme import apply_theme
    o=owner;apply_theme(o.scope.app,theme,False);errors=[];completed=[]
    expected=str(o.root/'factory-incoming')
    def drive():
        dialog=QApplication.activeModalWidget()
        try:
            assert isinstance(dialog,FolderLocationsDialog)
            w=dialog.editor;assert dialog.windowTitle()=='Setup · Incoming Images'
            assert w.groups['app'].isVisible() and all(not g.isVisible() for k,g in w.groups.items() if k!='app')
            assert w.help_button.isVisible() and dialog.width()<=1920 and dialog.height()<=1080
            capture(dialog,theme+'-folders-public-factory','01_incoming_only_entry')
            QTest.mouseClick(w.help_button,Qt.LeftButton);guide=w.help_button._help_dialog
            assert guide.windowTitle()=='Folder Locations Help';guide.close()
            enter(w.fields['ingest_directory'],expected)
            QTest.mouseClick(button(w,'app','Save Storage Folders'),Qt.LeftButton)
            assert AppSettings.load(o.path).ingest_directory==expected
            capture(dialog,theme+'-folders-public-factory','02_saved_incoming_only')
            box=next(b for b in dialog.findChildren(QDialogButtonBox) if b.parentWidget() is dialog)
            QTest.mouseClick(box.button(QDialogButtonBox.Close),Qt.LeftButton)
            completed.append('saved and closed')
        except Exception as exc:errors.append(repr(exc))
        finally:
            if dialog is not None and isValid(dialog) and dialog.isVisible():
                dialog.editor.reload();dialog.reject()
    QTimer.singleShot(0,drive)
    open_folder_locations(o.host,settings=o.settings,registry=o.registry,resolution_path=o.root/'resize.json',
        focus='ingest_directory',focus_group_only=True)
    assert not errors,errors
    assert completed==['saved and closed'] and AppSettings.load(o.path).ingest_directory==expected
