"""Exact preview and shared reading only;no compatibility writer or parent execution."""
from pathlib import Path
from types import SimpleNamespace as NS
from threading import Event
import json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QMessageBox,QPushButton
from shiboken6 import delete,isValid
from qt_app import learning_help_search as helper
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_setup_export_review_ui import Reading,read,scroll
from test_learning_guided_review_completion_ui import guided_source_font

TOPIC='learning:modifier-batch-preview';CONTEXT='modifier-batch-preview'

def choose(d,row):
    index=d.model.index(row,0)
    QTest.mouseClick(d.tree.viewport(),Qt.LeftButton,pos=d.tree.visualRect(index).center())
    assert [i.row() for i in d.tree.selectionModel().selectedRows()]==[row]

def rows(count=351):
    from qt_app.browse_components import IncrementalResultRow
    decisions=('Allow exact value','Confirm exact value','Exclude exact value')
    return tuple(IncrementalResultRow(f'synthetic-{i}',(f'Synthetic Base {i:03}',f'synthetic-{i}','Synthetic Category',decisions[i%3],'Current exact scope','Reviewed result scope'),'Synthetic current/result policy details','Synthetic exact staged row') for i in range(count))

@pytest.fixture
def owner(qt_test_scope,monkeypatch):
    from core.paths import USER_DATA_DIR
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(Path(__file__).resolve().parents[1])
    from qt_app import knowledge_page as ui
    calls=[]
    def forbidden(*a,**kw):calls.append(True);pytest.fail('No actual KnowledgePage,outer compatibility review or policy writer')
    monkeypatch.setattr(ui.KnowledgePage,'__init__',forbidden)
    monkeypatch.setattr(ui.ModifierCompatibilityDialog,'__init__',forbidden)
    original=rows();d=ui.ModifierCompatibilityBatchPreviewDialog(original,group_label='Synthetic group',modifier_label='Synthetic modifier')
    finished=[];d.finished.connect(finished.append);qt_test_scope.show(d,size=(1080,640))
    yield NS(d=d,original=original,finished=finished,ui=ui,scope=qt_test_scope)
    assert not calls
    if isValid(d):
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        delete(d)

def test_exact_guide_and_identity():
    from qt_app.help_content import MODIFIER_BATCH_PREVIEW_HELP,section_help
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    cohort=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic=next(x for x in cohort['topics'] if x['topic_id']==TOPIC)
    assert topic['body']==MODIFIER_BATCH_PREVIEW_HELP==section_help(CONTEXT)
    assert topic['contexts']==[CONTEXT] and LEARNING_CONTEXT_TOPICS[CONTEXT]==TOPIC
    for text in ('200 rows','Selecting a row','Apply Exact Batch','Undo Last Saved Batch','Save Note','CollectiGen source snapshot dated 2026-10-31'):
        assert text in topic['body']

def test_original_rows_paging_and_full_batch_result(owner):
    d=owner.d;assert d.model.rowCount()==200 and d.model.total_count==351
    choose(d,7);QTest.mouseClick(d.load_more,Qt.LeftButton)
    assert d.model.rowCount()==351 and not d.load_more.isVisible()
    assert tuple(d.model._rows)==owner.original
    QTest.mouseClick(d.apply_button,Qt.LeftButton);d.accept()
    assert owner.finished==[QDialog.Accepted] and len(d._batch_original_rows)==351

@pytest.mark.parametrize('route',['apply','back','accept','reject','done-accept','done-reject','escape','close','load'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_reading_refusal_preserves_exact_preview_until_retry(owner,route,marker):
    d=owner.d;choose(d,4);r=Reading(d,marker);before=d._batch_context()
    def act():
        if route=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
        elif route=='back':QTest.mouseClick(d.back_button,Qt.LeftButton)
        elif route=='accept':d.accept()
        elif route=='reject':d.reject()
        elif route.startswith('done-'):d.done(QDialog.Accepted if route=='done-accept' else QDialog.Rejected)
        elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        elif route=='close':d.close()
        else:QTest.mouseClick(d.load_more,Qt.LeftButton)
    act();assert not owner.finished and d.isVisible() and d._batch_context()==before
    assert 'Finish or save' in d.reading_status.text()
    r.refuse=False;r.close();assert not owner.finished and d.model.rowCount()==200
    act()
    assert owner.finished==([] if route=='load' else [QDialog.Accepted if route in ('apply','accept','done-accept') else QDialog.Rejected])
    if route=='load':assert d.model.rowCount()==351

@pytest.mark.parametrize('mutation',['rows','heading','summary','authority','headers','model'])
def test_stale_batch_cannot_return_apply_but_can_go_back(owner,mutation):
    d=owner.d
    if mutation=='rows':d.model.set_rows(rows(1))
    elif mutation=='heading':d.setWindowTitle('Different modifier')
    elif mutation=='summary':d.summary.setText('A different batch')
    elif mutation=='authority':d.authority.setText('Different authority')
    elif mutation=='headers':d.model.headers=('Changed',)*6
    else:
        from qt_app.browse_components import IncrementalResultModel
        replacement=IncrementalResultModel(d.model.headers,parent=d);replacement.set_rows(owner.original);d.model=replacement;d.tree.setModel(replacement)
    d.accept();assert not owner.finished and 'original exact batch' in d.reading_status.text()
    d.reject();assert owner.finished==[QDialog.Rejected]

@pytest.mark.parametrize('mutation',['rows','selection','heading','reentry'])
def test_changes_during_reading_require_deliberate_current_decision(owner,monkeypatch,mutation):
    d=owner.d;original=helper.close_learning_libraries;called=[]
    def close(parent):
        if parent is d and not called:
            called.append(True)
            if mutation=='rows':d.model.set_rows(rows(2))
            elif mutation=='selection':choose(d,3)
            elif mutation=='heading':d.setWindowTitle('Changed during reading')
            else:d.accept()
        return original(parent)
    monkeypatch.setattr(helper,'close_learning_libraries',close);d.accept()
    assert owner.finished==([QDialog.Accepted] if mutation=='reentry' else [])
    if mutation!='reentry':assert 'changed while reading' in d.reading_status.text()

def test_empty_preview_cannot_apply_or_accept_unknown_result(owner):
    d=owner.ui.ModifierCompatibilityBatchPreviewDialog((),group_label='Synthetic',modifier_label='Empty')
    out=[];d.finished.connect(out.append);owner.scope.show(d,size=(1080,640))
    try:
        assert not d.apply_button.isEnabled() and 'no exact staged changes' in d.reading_status.text()
        d.accept();d.done(9);assert not out
        d.reject();assert out==[QDialog.Rejected]
    finally:delete(d)

@pytest.mark.parametrize('failed_save',[False,True])
@pytest.mark.parametrize('action',['apply','back','load'])
def test_actual_notes_hold_intent_and_preserve_preview(owner,monkeypatch,library,failed_save,action):
    d=owner.d;guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    QTest.keyClicks(lib.note,'Synthetic exact compatibility review note');save=library[0].save_note
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    if failed_save:
        def unavailable(*a,**kw):raise OSError('Synthetic note save unavailable')
        monkeypatch.setattr(library[0],'save_note',unavailable);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    button={'apply':d.apply_button,'back':d.back_button,'load':d.load_more}[action]
    QTest.mouseClick(button,Qt.LeftButton)
    assert not owner.finished and d.model.rowCount()==200 and lib._note_dirty()
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();assert not owner.finished and d.model.rowCount()==200
    QTest.mouseClick(button,Qt.LeftButton)
    assert owner.finished==([] if action=='load' else [QDialog.Accepted if action=='apply' else QDialog.Rejected])
    assert tuple(d.model._rows)==owner.original

def test_pending_help_search_cannot_replay_apply(owner,monkeypatch):
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;entered,release=Event(),Event()
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:help_guide_topics([('synthetic:batch','Synthetic batch','## Batch\n\nReview.','synthetic:G82A')]))
    def held(*a,**kw):
        entered.set();assert release.wait(10);assert not kw['should_continue']();raise InterruptedError('Synthetic Help search stopped')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'batch');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set)
        d.accept();assert not owner.finished
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();assert not owner.finished
        d.accept();assert owner.finished==[QDialog.Accepted]
    finally:
        release.set()
        if isValid(search):wait_for(lambda:search._task is None)

@pytest.mark.parametrize('theme',['light','dark'])
def test_batch_help_offline_find_return(owner,library,theme,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d;choose(d,4);before=d._batch_context();group=theme+'-modifier-batch-guide'
    capture(d,group,'01_preview');d.activateWindow();d.tree.setFocus();QTest.keyClick(d.tree,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None)
    guide=d.help_button._help_dialog;scroll(guide.guide,guide,group,'02_guide');guide.close();guide,lib=read(d,library)
    assert lib._context==CONTEXT and lib._current.topic.topic_id==TOPIC
    r=lib._reader;scroll(r.guide,r,group,'03_offline');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'Selecting a row');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();capture(r,group,'04_find')
    QTest.mouseClick(next(b for b in r.findChildren(QPushButton) if 'Return' in b.text()),Qt.LeftButton);lib.close();guide.close();assert d._batch_context()==before
    capture(d,group,'05_return')

@pytest.mark.parametrize('theme',['light','dark'])
@pytest.mark.parametrize('mode',['loaded','empty','refused'])
def test_batch_visible_states(owner,theme,mode,guided_source_font):
    from qt_app.theme import apply_theme
    apply_theme(owner.scope.app,theme);d=owner.d
    if mode=='loaded':QTest.mouseClick(d.load_more,Qt.LeftButton)
    elif mode=='empty':
        d=owner.ui.ModifierCompatibilityBatchPreviewDialog((),group_label='Synthetic group',modifier_label='Empty synthetic batch');owner.scope.show(d,size=(1080,640))
    else:
        Reading(d,'collectigenLearningLibraryOwner');d.accept();assert not owner.finished
    try:capture(d,theme+'-modifier-batch-state',mode)
    finally:
        if mode=='empty':delete(d)
