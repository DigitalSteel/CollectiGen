"""Synthetic new/saved Add Images reading;no files transferred or discarded."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
from dataclasses import replace
import copy,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QLineEdit,QVBoxLayout,QPushButton,QMessageBox,QPlainTextEdit
from shiboken6 import isValid
from test_learning_focused_help_ui import wait_for,capture,library
from threading import Event

ROLES=('saved','import','fixed')

def make(scope,tmp_path,m,role,*,batch='remaining',count=1,blocked='',boundary=True):
    from core.paths import USER_DATA_DIR
    from core import ingest_add_batch as batch_data,ingest_import as imports,verified_transfer as transfers
    from core.library_profiles import LibraryProfile,LibraryRole,LibraryBoundaryDecision
    from qt_app.ingest_add_batch_dialog import SavedAddBatchDialog
    from qt_app.ingest_import_dialog import IngestImportPreviewDialog
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo) and USER_DATA_DIR.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual intake/store/transfer service forbidden')
    for module,name in [(batch_data,'AddBatchIntentStore'),(imports,'IngestImportPlanningService'),(imports,'VerifiedTransferEngine'),(transfers,'VerifiedTransferEngine')]:m.setattr(module,name,forbidden)
    source_root=tmp_path/'synthetic-source';destination=tmp_path/'synthetic-ingest'
    source_profile=LibraryProfile('synthetic-source','Synthetic source',str(source_root),LibraryRole.NETWORK_SHARED.value)
    dest_profile=LibraryProfile('synthetic-ingest','Synthetic Ingest',str(destination),LibraryRole.LOCAL_ONLY.value)
    items=[]
    for i in range(count):
        source=source_root/f'synthetic-{i:03}.png';members=tuple(transfers.TransferMember(p,destination/p.name,size,1) for p,size in [(source,12),(source.with_suffix('.tags.json'),3)])
        cp=transfers.VerifiedTransferPlan(source,destination,members,'copy','refuse',15,1000,preserve_source=True)
        mp=replace(cp,mode='copy_remove',preserve_source=False)
        items.append(imports.IngestImportItem(source,destination,cp,mp,source_profile))
    duplicate=source_root/'synthetic-duplicate.png'
    items.append(imports.IngestImportItem(duplicate,destination,source_profile=source_profile,duplicate_of=destination/duplicate.name))
    plan=imports.IngestImportPlan(destination,source_root,True,items,(source_root/'synthetic-unsupported.bin',),dest_profile,LibraryBoundaryDecision(True,True,'Synthetic complete-family boundary confirmation') if boundary else None)
    if blocked=='empty':plan.items=[];plan.errors=('Synthetic preview unavailable;retry through owner',)
    elif blocked=='copy':plan.copy_errors=('Synthetic copy held',)
    elif blocked=='move':plan.move_errors=('Synthetic move held',)
    elif blocked=='both':plan.copy_errors=('Synthetic copy held',);plan.move_errors=('Synthetic move held',)
    states={'remaining':['completed','remaining'],'completed':['completed','completed'],'held':['completed','held','remaining']}[batch]
    saved_items=tuple(batch_data.AddBatchItemState('synthetic-'+str(i),i,source_root/f'saved-{i}.png',destination/f'saved-{i}.png','synthetic-fingerprint',(),state,reason='Synthetic recorded '+state) for i,state in enumerate(states))
    saved=batch_data.AddBatchState('synthetic-operation',1,'synthetic-group','move',destination,source_root,True,'synthetic-ingest',saved_items)
    inputs=(saved,plan);before=copy.deepcopy(inputs)
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent synthetic owner draft',parent);layout.addWidget(draft)
    d=SavedAddBatchDialog(saved,parent) if role=='saved' else IngestImportPreviewDialog(plan,parent,fixed_action='move' if role=='fixed' else None)
    results=[];d.finished.connect(results.append)
    action=d.review_button if role=='saved' else d.add_button
    return SimpleNamespace(d=d,parent=parent,draft=draft,inputs=inputs,before=before,calls=calls,results=results,action=action,role=role,scope=scope)

def finish(o):
    assert o.inputs==o.before and not o.calls and o.draft.text()=='Independent synthetic owner draft'
    if isValid(o.d):o.d.reject()
    o.parent.close()

@pytest.mark.parametrize('role',ROLES)
def test_ingest_review_constructors_are_synthetic(qt_test_scope,tmp_path,monkeypatch,role):
    o=make(qt_test_scope,tmp_path,monkeypatch,role)
    try:assert not o.d.isVisible() and not o.calls and o.inputs==o.before
    finally:finish(o)

@contextmanager
def actor(scope,tmp_path,m,role,theme='dark',**kwargs):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);o=make(scope,tmp_path,m,role,**kwargs)
    o.d.setModal(True);scope.show(o.parent,size=(400,180));scope.show(o.d,size=(o.d.width(),o.d.height()))
    try:yield o
    finally:finish(o)

def state(o):
    d=o.d
    exact=d.findChild(QPlainTextEdit) if o.role=='saved' else None
    fields=(d.choice,exact.toPlainText(),exact.isVisible()) if o.role=='saved' else (d.action(),d.boundary_confirmed(),d.preview_page,d.tree.currentItem().data(0,Qt.UserRole) if d.tree.currentItem() else None,d.exact_paths.toPlainText(),d.exact_paths.isVisible(),d.action_combo.isEnabled(),d.add_button.isEnabled())
    return fields,d.isVisible(),QDialog.result(d),tuple(o.results),copy.deepcopy(o.inputs),o.draft.text()

class Reading(QDialog):
    def __init__(self,parent):
        super().__init__(parent);self.setProperty('collectigenLearningLibraryOwner',True);self.refuse=True;self.show()
    def closeEvent(self,event):
        if self.refuse:event.ignore()
        else:super().closeEvent(event)

def edit(o):
    if o.role=='saved':
        b=next(b for b in o.d.findChildren(QPushButton) if b.text()=='Show Exact Saved Files')
        QTest.mouseClick(b,Qt.LeftButton);assert o.d.findChild(QPlainTextEdit).isVisible();return
    d=o.d
    assert not d.add_button.isEnabled();d.boundary_confirmation.setChecked(True)
    if o.role=='import':d.action_combo.setFocus();QTest.keyClick(d.action_combo,Qt.Key_End)
    else:assert d.action()=='move' and not d.action_combo.isEnabled()
    d.tree.setCurrentItem(d.tree.topLevelItem(1));d.show_exact_paths.setFocus();QTest.keyClick(d.show_exact_paths,Qt.Key_Space)
    assert d.exact_paths.isVisible() and 'Source remains unchanged' in d.exact_paths.toPlainText() and d.add_button.isEnabled()

@pytest.mark.parametrize('role',ROLES)
def test_owner_help_preserves_add_method_scope_and_intent(qt_test_scope,tmp_path,monkeypatch,role,theme='dark'):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,theme) as o:
        d=o.d;group=theme+'-ingest-review-'+role;capture(d,group,'01_default');edit(o);capture(d,group,'02_reviewed');before=state(o)
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog;assert guide.windowTitle()==d.windowTitle()+' Help'
        guide.close();assert state(o)==before
        child=Reading(d);QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(20);assert state(o)==before
        QTest.mouseClick(o.action,Qt.LeftButton);assert o.results==[QDialog.Accepted] and not o.calls
        if role=='saved':assert d.choice=='review'
        else:assert d.action()=='move'

@pytest.mark.parametrize('choice,batch',[('discard','remaining'),('finish','completed')])
def test_saved_alternate_choice_waits_before_assignment(qt_test_scope,tmp_path,monkeypatch,choice,batch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved','light',batch=batch) as o:
        b=getattr(o.d,choice+'_button');assert b.isVisible();before=state(o);child=Reading(o.d)
        QTest.mouseClick(b,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.qWait(20);assert state(o)==before
        capture(o.d,'light-ingest-review-branches','saved-'+choice)
        QTest.mouseClick(b,Qt.LeftButton);assert o.d.choice==choice and o.results==[QDialog.Accepted] and not o.calls

def test_held_saved_family_has_no_retry_or_discard(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'saved','light',batch='held') as o:
        assert all(not b.isVisible() for b in [o.d.review_button,o.d.discard_button,o.d.finish_button])
        capture(o.d,'light-ingest-review-branches','saved-held')
        close=o.d.findChild(QDialogButtonBox).button(QDialogButtonBox.Close);before=state(o);child=Reading(o.d)
        QTest.mouseClick(close,Qt.LeftButton);assert state(o)==before
        child.refuse=False;child.close();QTest.mouseClick(close,Qt.LeftButton);assert o.results==[QDialog.Rejected] and o.d.choice==''

@pytest.mark.parametrize('blocked',['copy','move','both','empty'])
def test_import_action_specific_readiness_is_preserved(qt_test_scope,tmp_path,monkeypatch,blocked):
    with actor(qt_test_scope,tmp_path,monkeypatch,'import','light',blocked=blocked) as o:
        d=o.d;d.boundary_confirmation.setChecked(True)
        assert d.add_button.isEnabled()==(blocked=='move')
        if blocked=='empty':assert not d.tree.isVisible() and not d.action_combo.isVisible() and 'No images' in d.summary.text()
        else:
            d.action_combo.setCurrentIndex(1);assert d.add_button.isEnabled()==(blocked=='copy')
        capture(d,'light-ingest-review-branches','action-held-'+blocked);assert not o.results and not o.calls

def test_import_page_and_exact_family_survive_reading(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'import','dark',count=250) as o:
        d=o.d;assert d.tree.topLevelItemCount()==250 and d.next_button.isVisible()
        QTest.mouseClick(d.next_button,Qt.LeftButton);assert d.tree.topLevelItemCount()==1 and '251–251 of 251' in d.preview_page_label.text()
        QTest.mouseClick(d.show_exact_paths,Qt.LeftButton);before=state(o)
        QTest.mouseClick(d.help_button,Qt.LeftButton);d.help_button._help_dialog.close();assert state(o)==before
        capture(d,'dark-ingest-review-branches','last-page-duplicate')
        QTest.mouseClick(d.previous_button,Qt.LeftButton);assert d.tree.topLevelItemCount()==250 and o.inputs==o.before

def test_ingest_review_guide_matches_its_owned_topic():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    content=json.loads(Path('resources/learning/bundled_topics.json').read_bytes());topic=next(t for t in content['topics'] if t['topic_id']=='learning:ingest-import-review')
    assert topic['body']==SECTION_HELP['ingest-import-review']==json.loads(Path('docs/LEARNING_REVIEW_GUIDES_EDITORIAL.json').read_bytes())['topics']['learning:ingest-import-review']['body']
    assert LEARNING_CONTEXT_TOPICS['ingest-import-review']==topic['topic_id']


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def open_library(d,library):
    QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


@pytest.mark.parametrize('theme',['dark','light'])
def test_shared_ingest_guide_returns_exact_review(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'import',theme) as o:
        d=o.d;edit(o);before=state(o);group=theme+'-ingest-review-guide'
        d.activateWindow();o.action.setFocus();wait_for(o.action.hasFocus);QTest.keyClick(o.action,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()=='Preview Add Images Help'
        scroll(guide.guide,guide,group,'01_help');guide.close();guide,lib=open_library(d,library)
        assert lib._context=='ingest-import-review';r=lib._reader;scroll(r.guide,r,group,'02_reader')
        QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Completed receipts')
        QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
        r.close();lib.close();guide.close();assert state(o)==before


def test_import_representative_failed_note_requires_explicit_retry(qt_test_scope,tmp_path,monkeypatch,library):
    with actor(qt_test_scope,tmp_path,monkeypatch,'import','dark') as o:
        d=o.d;edit(o);guide,lib=open_library(d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic independent intake review note')
        save=library[0].save_note
        def fail(*a,**k):raise OSError('Synthetic intake review note unavailable')
        monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(o)
        QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
        capture(lib,'dark-ingest-review-note','01_failed_note_holds_result')
        monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
        wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:ingest-import-review')=='Synthetic independent intake review note'
        lib.close();guide.close();QTest.qWait(30);assert state(o)==before
        capture(d,'dark-ingest-review-note','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
        assert o.results==[QDialog.Accepted] and not o.calls


def test_import_representative_delayed_search_cancels_without_replay(qt_test_scope,tmp_path,monkeypatch):
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    with actor(qt_test_scope,tmp_path,monkeypatch,'import','light') as o:
        d=o.d;edit(o);topics=help_guide_topics([('generated:review','Synthetic review','## Review\n\nRead first.','synthetic:G61A')])
        monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
        def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
        monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
        try:
            QTest.keyClicks(search.query,'review');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
            assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
            capture(search,'light-ingest-review-search','01_waiting_search');before=state(o)
            QTest.mouseClick(o.action,Qt.LeftButton);assert state(o)==before
            release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(30);assert state(o)==before
            capture(d,'light-ingest-review-search','02_explicit_retry_ready');QTest.mouseClick(o.action,Qt.LeftButton)
            assert o.results==[QDialog.Accepted] and not o.calls
        finally:release.set()
