"""Category creation reading/result authority with metadata and memory callbacks only."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import ast,json,os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont,QFontDatabase,QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QMessageBox
from shiboken6 import isValid

from qt_app.category_workspace import CategoryCreationDialog
from test_learning_focused_help_ui import library,capture,wait_for
from test_learning_model_file_review_ui import open_library
from test_learning_model_selector_guards_ui import Reading


@pytest.fixture
def source_app(monkeypatch):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):monkeypatch.setenv('QT_QPA_PLATFORM','windows')
    return QApplication.instance() or QApplication([])


@contextmanager
def actor(scope,theme='dark'):
    from qt_app.theme import apply_theme
    apply_theme(scope.app,theme,False)
    session=SimpleNamespace(all_categories=lambda:[SimpleNamespace(id='parent')],path_label=lambda _: 'Appearance / Eyes')
    d=CategoryCreationDialog(session,initial_name='Highlights',initial_parent_id='parent')
    requests=[];results=[]
    d.create_requested.connect(lambda name,parent:requests.append((name,parent)))
    d.finished.connect(results.append)
    scope.show(d,size=(760,360));scope.settle(2)
    try:yield SimpleNamespace(d=d,requests=requests,results=results)
    finally:
        if isValid(d):
            for child in d.findChildren(Reading):child.refuse=False;child.close()
            for lib in d.findChildren(QDialog):
                if lib.property('collectigenLearningLibraryOwner') and hasattr(lib,'_note_baseline'):lib._note_baseline=lib.note.toPlainText()
            d._saving=False;d.close();scope.settle(2)


@pytest.mark.parametrize('route',['create','reject','close','escape','done_reject'])
def test_reading_refusal_precedes_create_or_close_without_replay(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        d=o.d;r=Reading(d);r.show()
        def invoke():
            if route=='create':QTest.mouseClick(d.create_button,Qt.LeftButton)
            elif route=='reject':d.reject()
            elif route=='close':d.close()
            elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
            else:d.done(QDialog.Rejected)
        invoke();assert d.isVisible() and not o.requests and not o.results
        assert d.name.text()=='Highlights' and d.parent_choice.currentData()=='parent'
        r.refuse=False;r.close();assert not o.requests and not o.results
        invoke()
        if route=='create':assert o.requests==[('Highlights','parent')]
        else:assert o.results==[QDialog.Rejected]


@pytest.mark.parametrize('mutation',['name','parent','saving','closed','reentrant'])
def test_recheck_after_reading_prevents_changed_or_nested_create(qt_test_scope,monkeypatch,mutation):
    from qt_app import learning_help_search
    with actor(qt_test_scope) as o:
        d=o.d
        def settle(_):
            if mutation=='name':d.name.setText('Changed')
            elif mutation=='parent':d.parent_choice.setCurrentIndex(0)
            elif mutation=='saving':d.set_saving()
            elif mutation=='closed':
                from shiboken6 import delete
                delete(d)
            else:d._request_create()
            return True
        with monkeypatch.context() as m:
            m.setattr(learning_help_search,'close_learning_libraries',settle);d._request_create()
        assert o.requests==([('Highlights','parent')] if mutation=='reentrant' else [])


@pytest.mark.parametrize('route',['accept','reject','close','escape','done_accept','done_reject'])
def test_saving_blocks_all_result_paths_until_exact_return(qt_test_scope,route):
    with actor(qt_test_scope) as o:
        d=o.d;d.set_saving()
        if route=='accept':d.accept()
        elif route=='reject':d.reject()
        elif route=='close':d.close()
        elif route=='escape':QTest.keyClick(d,Qt.Key_Escape)
        else:d.done(QDialog.Accepted if route=='done_accept' else QDialog.Rejected)
        assert d.isVisible() and not o.results and not o.requests and d._saving
        d.finish('category-1','Appearance / Eyes / Highlights')
        assert d.created_category()==('category-1','Appearance / Eyes / Highlights')
        assert o.results==[QDialog.Accepted] and not d.isVisible()


@pytest.mark.parametrize('retry',['finish','accept','done_accept','close'])
def test_known_saved_return_precedes_actual_reading_veto_and_never_recreates(qt_test_scope,retry):
    with actor(qt_test_scope) as o:
        d=o.d;QTest.mouseClick(d.create_button,Qt.LeftButton);d.set_saving();r=Reading(d);r.show()
        d.finish('category-1','Appearance / Eyes / Highlights')
        assert d._creation_returns==[('category-1','Appearance / Eyes / Highlights')]
        assert d.created_category()==d._creation_returns[0] and not d._saving
        assert d.isVisible() and not o.results and d.create_button.text()=='Finish' and d.create_button.isEnabled()
        assert 'Category saved' in d.status.text() and not d.name.isEnabled() and not d.parent_choice.isEnabled()
        QTest.mouseClick(d.create_button,Qt.LeftButton);assert len(o.requests)==1 and not o.results
        r.refuse=False;r.close();assert not o.results
        if retry=='finish':QTest.mouseClick(d.create_button,Qt.LeftButton)
        elif retry=='accept':d.accept()
        elif retry=='done_accept':d.done(QDialog.Accepted)
        else:d.close()
        assert o.results==[QDialog.Rejected if retry=='close' else QDialog.Accepted]
        d.accept();d.done(QDialog.Rejected);d.finish('category-1','Appearance / Eyes / Highlights')
        assert len(o.results)==1 and len(o.requests)==1 and len(d._creation_returns)==2


def test_synchronous_memory_save_completes_once_during_create_signal(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d
        def save(*_):d.set_saving();d.finish('category-1','Appearance / Eyes / Highlights')
        d.create_requested.connect(save);d.accepted.connect(d.accept)
        QTest.mouseClick(d.create_button,Qt.LeftButton)
        assert o.requests==[('Highlights','parent')] and o.results==[QDialog.Accepted]
        assert not d._requesting and not d._completing


def test_duplicate_saved_callback_does_not_finish_or_submit_again(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;d.set_saving();r=Reading(d);r.show();value=('category-1','Appearance / Eyes / Highlights')
        d.finish(*value);r.refuse=False;r.close();d.finish(*value)
        assert d.isVisible() and not o.results and not o.requests and d.created_category()==value
        QTest.mouseClick(d.create_button,Qt.LeftButton);assert o.results==[QDialog.Accepted] and not o.requests


def test_blank_submission_and_idle_accept_cannot_manufacture_creation(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;d.name.setText('   ');d._request_create();d.accept();d.done(QDialog.Accepted)
        assert not o.requests and not o.results and d.created_category() is None and d.isVisible()
        d.name.setText('Top level example');d.parent_choice.setCurrentIndex(0);QTest.mouseClick(d.create_button,Qt.LeftButton)
        assert o.requests==[('Top level example',None)]


def test_save_failure_preserves_draft_and_allows_explicit_retry(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;QTest.mouseClick(d.create_button,Qt.LeftButton);d.set_saving();d.set_error('Synthetic save failure;review current state')
        assert d.name.text()=='Highlights' and d.parent_choice.currentData()=='parent'
        assert d.create_button.isEnabled() and d.name.isEnabled() and not o.results
        QTest.mouseClick(d.create_button,Qt.LeftButton);assert len(o.requests)==2
        d.set_saving();d.finish('category-1','Appearance / Eyes / Highlights');assert len(o.results)==1


@pytest.mark.parametrize('returned',[('other','Other path'),('',''),(None,'Invalid')])
def test_contradictory_return_is_retained_and_cannot_restart_or_replace(qt_test_scope,returned):
    with actor(qt_test_scope) as o:
        d=o.d;d.set_saving();r=Reading(d);r.show();d.finish('category-1','Appearance / Eyes / Highlights')
        d.finish(*returned);d.set_error('Late error');d.set_saving()
        assert d.created_category()==('category-1','Appearance / Eyes / Highlights') and d._creation_returns[-1]==returned
        assert d._completion_conflict and not d.create_button.isEnabled() and 'needs review' in d.status.text()
        r.refuse=False;r.close();d._request_create();d.accept();assert not o.requests and not o.results
        d.close();assert o.results==[QDialog.Rejected]


def test_invalid_first_return_and_late_return_after_close_are_retained(qt_test_scope):
    with actor(qt_test_scope) as o:
        d=o.d;d.set_saving();d.finish(None,'invalid');assert d._creation_returns==[(None,'invalid')]
        assert d.created_category() is None and not d.create_button.isEnabled();d._request_create();assert not o.requests
        d.close();d.finish('category-1','Known late path');assert len(o.results)==1 and len(d._creation_returns)==2


def test_learning_note_save_then_deliberate_create_keeps_exact_draft(qt_test_scope,library,monkeypatch):
    with actor(qt_test_scope) as o:
        d=o.d;guide,lib=open_library(d,library);lib._reader.close()
        QTest.mouseClick(lib.notes_button,Qt.LeftButton);QTest.keyClicks(lib.note,'Synthetic Category guidance note')
        monkeypatch.setattr(QMessageBox,'warning',lambda *args:QMessageBox.Cancel)
        QTest.mouseClick(d.create_button,Qt.LeftButton);assert lib._note_dirty() and not o.requests
        QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
        assert not o.requests;QTest.mouseClick(d.create_button,Qt.LeftButton)
        assert o.requests==[('Highlights','parent')]


def test_exact_topic_source_and_authority_boundary():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    from tests.test_learning_bundled_topics import _assert_source_boundary,_defines_source_symbol
    topic=next(t for t in json.loads(Path('resources/learning/bundled_topics.json').read_bytes())['topics'] if t['topic_id']=='learning:category-creation')
    assert topic['body']==SECTION_HELP['category-creation'] and LEARNING_CONTEXT_TOPICS['category-creation']==topic['topic_id']
    _assert_source_boundary(topic)
    for ref in topic['source'].split('; '):
        path,symbol=ref.split('::');assert _defines_source_symbol(Path(path).read_text(encoding='utf-8-sig'),symbol)


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_category_guide_and_saved_completion(source_app,qt_test_scope,library,theme):
    if os.environ.get('LRN_FOCUS_CAPTURE_DIR'):assert QGuiApplication.platformName()=='windows'
    font=QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf');assert font>=0
    qt_test_scope.app.setFont(QFont(QFontDatabase.applicationFontFamilies(font)[0],10))
    try:
        with actor(qt_test_scope,theme) as o:
            d=o.d;group=theme+'-category';capture(d,group,'01_draft')
            QTest.keyClick(d.name,Qt.Key_F1);wait_for(lambda:d.help_button._help_dialog is not None and d.help_button._help_dialog.isVisible())
            guide=d.help_button._help_dialog;capture(guide,group,'02_help');guide.close()
            guide,lib=open_library(d,library);reader=lib._reader
            assert lib._context=='category-creation' and lib._current.topic.topic_id=='learning:category-creation'
            capture(reader,group,'03_article');bar=reader.guide.verticalScrollBar();page=0
            while bar.value()<bar.maximum():
                assert page<12;bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15);capture(reader,group,f'03_article_scroll_{page:02d}');page+=1
            QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'pending');QTest.keyClick(reader.find_text,Qt.Key_Return)
            assert reader.guide.textCursor().hasSelection();capture(reader,group,'04_find');reader.close();capture(lib,group,'05_library')
            QTest.mouseClick(lib.buttons.button(QDialogButtonBox.Close),Qt.LeftButton);wait_for(lambda:not lib.isVisible());guide.close()
            QTest.mouseClick(d.create_button,Qt.LeftButton);d.set_saving();capture(d,group,'06_saving')
            d.set_error('Synthetic save failure. Review the name and parent, then try again.');capture(d,group,'07_failure')
            QTest.mouseClick(d.create_button,Qt.LeftButton);d.set_saving();r=Reading(d);r.show();d.finish('category-1','Appearance / Eyes / Highlights');capture(d,group,'08_saved_reading_hold')
            assert d.created_category()==('category-1','Appearance / Eyes / Highlights') and d.isVisible()
            r.refuse=False;r.close();QTest.mouseClick(d.create_button,Qt.LeftButton);assert o.results==[QDialog.Accepted] and len(o.requests)==2
    finally:assert QFontDatabase.removeApplicationFont(font)
