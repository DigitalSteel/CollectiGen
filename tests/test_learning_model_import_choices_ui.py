"""Recorded-choice reading only; no receipt/model files or import operations."""
from contextlib import contextmanager
from pathlib import Path
import copy,json
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QFileDialog
from qt_app import model_import_plan_dialog as owners
from tests.test_learning_ingest_import_review_ui import Reading,scroll,open_library
from test_learning_focused_help_ui import library,wait_for,capture


@contextmanager
def actor(scope,tmp,m,role='saved',theme='dark',count=None):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False);calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('Actual import/receipt/file operation forbidden')
    for name in ['ModelImportPlanService','ImportReceiptStore','ModelImportPlanDialog']:m.setattr(owners,name,forbidden)
    m.setattr(QFileDialog,'getOpenFileName',forbidden)
    count=(2 if role=='saved' else 3) if count is None else count
    if role=='saved':
        inputs=[dict(source='Synthetic stored source '+str(i),status='Recorded; review remaining work',saved_ns=0,approval_id='synthetic-approval-'+str(i),error='') for i in range(count)]
        d=owners.SavedModelImportPicker(inputs)
    else:
        inputs=[dict(path=str(tmp/f'synthetic-model-{i:03}.safetensors'),role='checkpoint',family='synthetic-family',resource_id='synthetic-resource-'+str(i)) for i in range(count)]
        d=owners.SplitModelImportChoiceDialog(inputs)
    before=copy.deepcopy(inputs);scope.show(d,size=(d.width(),d.height()))
    if role=='saved' and count:d.imports.setCurrentItem(d.imports.topLevelItem(0))
    if role=='split' and count:d.files.topLevelItem(0).setCheckState(0,Qt.Checked)
    try:yield d,inputs
    finally:
        for child in d.findChildren(Reading):child.refuse=False;child.close()
        d.reject();assert inputs==before and not calls


@pytest.mark.parametrize('role,count',[('saved',0),('saved',2),('split',3),('split',205)])
def test_choice_constructors_use_only_supplied_metadata(qt_test_scope,tmp_path,monkeypatch,role,count):
    with actor(qt_test_scope,tmp_path,monkeypatch,role,count=count) as (d,inputs):
        assert d.isVisible() and d.result()==QDialog.Rejected
        if role=='saved':assert d.empty.isVisible()==(count==0)
        else:assert d.files.topLevelItemCount()==min(100,count)


@pytest.mark.parametrize('action',['review','browse','split'])
def test_reading_refusal_precedes_choice_publication(qt_test_scope,tmp_path,monkeypatch,action):
    with actor(qt_test_scope,tmp_path,monkeypatch,'split' if action=='split' else 'saved') as (d,inputs):
        draft=set(d.new_paths) if action=='split' else None;child=Reading(d)
        button=d.confirm if action=='split' else (d.browse if action=='browse' else d.open_selected)
        QTest.mouseClick(button,Qt.LeftButton)
        assert d.isVisible() and d.result()==QDialog.Rejected
        if action=='split':assert d.new_paths==draft
        else:assert d.selected_approval_id=='' and not d.browse_requested
        child.refuse=False;child.close();QTest.qWait(20)
        assert d.isVisible() and d.result()==QDialog.Rejected
        QTest.mouseClick(button,Qt.LeftButton)
        assert not d.isVisible() and d.result()==QDialog.Accepted
        if action=='split':assert d.new_paths==draft
        else:assert d.browse_requested==(action=='browse') and d.selected_approval_id==('synthetic-approval-0' if action=='review' else '')


@pytest.mark.parametrize('role',['saved','split'])
@pytest.mark.parametrize('route',['accept','reject','done','close'])
def test_all_completion_routes_respect_reading(qt_test_scope,tmp_path,monkeypatch,role,route):
    with actor(qt_test_scope,tmp_path,monkeypatch,role) as (d,inputs):
        child=Reading(d);finish=lambda: d.done(QDialog.Accepted) if route=='done' else getattr(d,route)()
        finish();assert d.isVisible() and d.result()==QDialog.Rejected
        child.refuse=False;child.close();assert d.isVisible();finish();assert not d.isVisible()


def test_split_paging_and_checks_remain_independent(qt_test_scope,tmp_path,monkeypatch):
    with actor(qt_test_scope,tmp_path,monkeypatch,'split',theme='light',count=205) as (d,inputs):
        child=Reading(d);draft=set(d.new_paths)
        QTest.mouseClick(d.following,Qt.LeftButton);assert d._page==1
        d.files.topLevelItem(1).setCheckState(0,Qt.Checked);draft.add(inputs[101]['path']);assert d.new_paths==draft
        QTest.mouseClick(d.following,Qt.LeftButton);assert d._page==2 and d.files.topLevelItemCount()==5 and not d.following.isEnabled()
        QTest.mouseClick(d.previous,Qt.LeftButton);assert d.files.topLevelItem(1).checkState(0)==Qt.Checked
        assert d.confirm.isEnabled();capture(d,'light-split-paging','01_draft_page')


def test_guide_matches_exact_context():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    d=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    topic=next(t for t in d['topics'] if t['topic_id']=='learning:model-import-choices')
    assert topic['body']==SECTION_HELP['model-import-choices'] and LEARNING_CONTEXT_TOPICS['model-import-choices']==topic['topic_id']
    from tests.test_learning_bundled_topics import _assert_source_boundary,_defines_source_symbol
    _assert_source_boundary(topic)
    for reference in topic['source'].split('; '):
        path,symbol=reference.split('::');assert _defines_source_symbol(Path(path).read_text(),symbol)
    for text in ['Review Selected Import','Browse Exact Plan','Create Separate Choice','never replayed','does not resume','CollectiGen source snapshot dated 2026-10-31']:assert text in topic['body']


def state(d,role):
    return (d.selected_approval_id,d.browse_requested,d.imports.currentItem()) if role=='saved' else (set(d.new_paths),d._page,d.files.currentItem())


@pytest.mark.parametrize('theme',['dark','light'])
def test_full_library_note_find_returns_saved_choice(qt_test_scope,tmp_path,monkeypatch,library,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,theme=theme) as (d,inputs):
        before=state(d,'saved');group=theme+'-saved';capture(d,group,'01_choice')
        d.activateWindow();d.imports.setFocus();wait_for(d.imports.hasFocus);QTest.keyClick(d.imports,Qt.Key_F1)
        wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';scroll(guide.guide,guide,group,'02_help');guide.close()
        guide,lib=open_library(d,library);assert lib._context=='model-import-choices';reader=lib._reader
        scroll(reader.guide,reader,group,'03_reader');QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier)
        QTest.keyClicks(reader.find_text,'never replayed');QTest.keyClick(reader.find_text,Qt.Key_Return);assert reader.guide.textCursor().hasSelection();reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic independent import choice note')
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert library[0].note('learning:model-import-choices')=='Synthetic independent import choice note';capture(lib,group,'04_note')
        lib.close();guide.close();assert state(d,'saved')==before;capture(d,group,'05_exact_return')


@pytest.mark.parametrize('theme',['dark','light'])
def test_split_help_returns_exact_draft(qt_test_scope,tmp_path,monkeypatch,theme):
    with actor(qt_test_scope,tmp_path,monkeypatch,'split',theme) as (d,inputs):
        before=state(d,'split');group=theme+'-split';capture(d,group,'01_choice')
        QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
        assert guide.windowTitle()==d.windowTitle()+' Help';guide.close();assert state(d,'split')==before;capture(d,group,'02_exact_return')
