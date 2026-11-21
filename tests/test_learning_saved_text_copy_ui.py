"""Synthetic saved-text modal; no source image or analysis authority."""
from pathlib import Path
import os,json
from threading import Event
from types import SimpleNamespace
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QLineEdit,QVBoxLayout,QTextEdit,QPushButton,QMessageBox,QDialogButtonBox
from shiboken6 import isValid
from qt_app.generation_image_setup_dialog import _SavedTextPartDialog
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import generation_image_setup_dialog as ui
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('No image/source/resource/analysis/parent construction in saved-text modal')
    for name in ['ImageGenerationSetupDialog','QImageReader','AsyncCallTask']:monkeypatch.setattr(ui,name,forbidden)
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent parent draft',parent);layout.addWidget(draft)
    d=_SavedTextPartDialog('Synthetic saved source words','Synthetic description',parent)
    assert not calls
    return SimpleNamespace(d=d,parent=parent,draft=draft,calls=calls,scope=scope)


def test_saved_text_constructor_uses_supplied_strings_only(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);d=o.d
    try:
        assert d.edited_text.toPlainText()=='Synthetic saved source words'
        assert d.purpose.count()==5 and d.purpose.currentData()=='character'
        assert d.use_button.isEnabled() and not d.isVisible() and not o.calls
        assert o.draft.text()=='Independent parent draft'
    finally:d.close();o.parent.close()


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);o.results=[];o.d.finished.connect(o.results.append)
    o.d.setModal(True);qt_test_scope.show(o.parent,size=(420,200));qt_test_scope.show(o.d,size=(640,390))
    yield o
    assert not o.calls and o.draft.text()=='Independent parent draft'
    if isValid(o.d):o.d.close()
    o.parent.close()


def original(d):
    return next(w for w in d.findChildren(QTextEdit) if w.accessibleName()=='Original saved image text')


def state(o):
    return (o.d.edited_text.toPlainText(),o.d.purpose.currentData(),original(o.d).toPlainText(),
            o.d.use_button.isEnabled(),o.draft.text(),o.d.isVisible(),tuple(o.results))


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


def scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def choose(o,action):
    if action=='use':QTest.mouseClick(o.d.use_button,Qt.LeftButton)
    elif action=='cancel':QTest.mouseClick(o.d.buttons.button(QDialogButtonBox.Cancel),Qt.LeftButton)
    else:o.d.close()


def test_saved_text_reuses_exact_installed_guide_without_content_change():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    t=next(x for x in c['topics'] if x['topic_id']=='learning:generation-setup-from-image')
    assert t['body']==SECTION_HELP['generation-setup-from-image'] and 'edits a copy' in t['body']
    assert LEARNING_CONTEXT_TOPICS['generation-setup-from-image']==t['topic_id']


@pytest.mark.parametrize('text,enabled',[('',False),('  ',False),('x'*4096,True),('x'*4097,False)])
def test_existing_copy_validation_and_purpose_remain(owner,text,enabled):
    d=owner.d;d.edited_text.setPlainText(text);assert d.use_button.isEnabled()==enabled
    assert original(d).isReadOnly() and original(d).toPlainText()=='Synthetic saved source words'
    assert [d.purpose.itemData(i) for i in range(d.purpose.count())]==['character','scene','pose','style','other']


@pytest.mark.parametrize('method',['accept','reject','done','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_copy_modal_result_refuses_before_draft_or_result_loss(owner,method,marker):
    d=owner.d;d.edited_text.setPlainText('Edited future scene');d.purpose.setCurrentIndex(1)
    child=Reading(d,marker);before=state(owner)
    if method=='done':d.done(QDialog.Accepted)
    else:getattr(d,method)()
    assert state(owner)==before and child.closes==1
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_saved_copy_f1_full_read_return_and_authored_purpose(owner,library,theme):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.edited_text.setPlainText('Authored future scene');d.purpose.setCurrentIndex(1)
    before=state(owner);group=theme+'-saved-copy-guide';capture(d,group,'01_edited_copy')
    d.activateWindow();d.edited_text.setFocus();wait_for(d.edited_text.hasFocus);QTest.keyClick(d.edited_text,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog
    assert guide.windowTitle()=='Create Generation Setup from Image Help'
    scroll(guide.guide,guide,group,'02_help');guide.close();guide,lib=read(d,library)
    assert lib._context=='generation-setup-from-image';r=lib._reader;scroll(r.guide,r,group,'03_reader')
    QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(r.find_text,'saved source stays unchanged');QTest.keyClick(r.find_text,Qt.Key_Return)
    assert r.guide.textCursor().hasSelection();r.close();lib.close();guide.close();assert state(owner)==before
    QTest.mouseClick(d.use_button,Qt.LeftButton);assert owner.results==[QDialog.Accepted] and not d.isVisible()
    assert d.edited_text.toPlainText()=='Authored future scene' and d.purpose.currentData()=='scene'


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['use','cancel','close'])
def test_failed_note_holds_copy_result_then_explicit_retry(owner,library,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.edited_text.setPlainText('Retained authored style');d.purpose.setCurrentIndex(3)
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton)
    lib.note.setFocus();QTest.keyClicks(lib.note,'Independent copy reading note');save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic copy note unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(owner)
    choose(owner,action);assert state(owner)==before
    group=theme+'-saved-copy-'+action;capture(lib,group,'01_failed_note_holds_result')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton)
    wait_for(lambda:lib._task is None and not lib._note_dirty());assert library[0].note('learning:generation-setup-from-image')=='Independent copy reading note'
    QTest.qWait(40);assert state(owner)==before;lib.close();guide.close();capture(d,group,'02_saved_note_explicit_retry_ready')
    choose(owner,action);assert not d.isVisible() and owner.results==[QDialog.Accepted if action=='use' else QDialog.Rejected]
    assert d.edited_text.toPlainText()=='Retained authored style' and d.purpose.currentData()=='style'


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_saved_copy_help_holds_result_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    d=owner.d;apply_theme(owner.scope.app,theme,False);d.edited_text.setPlainText('Retained search draft')
    topics=help_guide_topics([('generated:copy','Synthetic copy','## Copy\n\nRead first.','synthetic:G54A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'copy');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-saved-copy-search';capture(search,group,'01_waiting_search')
        QTest.mouseClick(d.use_button,Qt.LeftButton);assert not owner.results and d.isVisible()
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(40)
        assert not owner.results and d.edited_text.toPlainText()=='Retained search draft'
        capture(d,group,'02_explicit_use_ready');QTest.mouseClick(d.use_button,Qt.LeftButton);assert owner.results==[QDialog.Accepted]
    finally:release.set()


@pytest.mark.parametrize('case',['copy','cancel-replace'])
def test_existing_synthetic_parent_copy_and_cancel_contracts(qt_test_scope,monkeypatch,case):
    from qt_app import generation_image_setup_dialog as ui
    import test_generation_image_setup_ui as owning
    calls=[]
    def forbidden(*a,**k):calls.append('forbidden');raise AssertionError('No image/analysis/task dispatch in synthetic parent copy contract')
    monkeypatch.setattr(ui,'QImageReader',forbidden);monkeypatch.setattr(ui,'AsyncCallTask',forbidden)
    monkeypatch.setattr(ui.ImageGenerationSetupDialog,'_suggest_from_image',forbidden)
    if case=='copy':owning.test_saved_description_can_be_trimmed_into_character_part_without_duplicate(qt_test_scope)
    else:owning.test_saved_text_cancel_and_declined_replacement_keep_choices(qt_test_scope,monkeypatch)
    assert not calls
