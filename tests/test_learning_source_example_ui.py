"""Generated-image source preview reading; no actual libraries or native Root."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
import hashlib,json,os
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QLineEdit,QMessageBox,QPushButton,QVBoxLayout
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture


def make(scope,tmp_path,monkeypatch,relation='owner_tag'):
    from core.paths import USER_DATA_DIR
    from qt_app import gallery
    from qt_app.generation_character_setup_dialog import SuggestionSourcePreviewDialog
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    # Explicit component fallback policy;no global identity resolver or actual ratings.
    monkeypatch.setattr(gallery,'_content_safety_policy',None)
    monkeypatch.setattr(gallery,'_library_identity_resolver',None)
    path=tmp_path/'generated-example.png';assert not path.exists()
    pixels=QImage(128,96,QImage.Format_RGB32);pixels.fill(QColor('#477b99'));assert pixels.save(str(path))
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent authored setup',parent);layout.addWidget(draft)
    scope.show(parent,size=(500,240))
    preview=SuggestionSourcePreviewDialog(path,label='Synthetic supporting example',source_type=relation,
        settings=NS(gallery_blur_unknown=True),parent=parent)
    preview.setModal(True);scope.show(preview,size=(760,650));results=[];preview.finished.connect(results.append)
    return NS(preview=preview,parent=parent,draft=draft,path=path,hash=hashlib.sha256(path.read_bytes()).hexdigest(),results=results,scope=scope)


def unchanged(o):
    assert o.draft.text()=='Independent authored setup'
    assert hashlib.sha256(o.path.read_bytes()).hexdigest()==o.hash


def read(o,library):
    p=o.preview;QTest.mouseClick(p.help_button,Qt.LeftButton);guide=p.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    return guide,library[1][-1]


def full_scroll(browser,host,group,prefix):
    QTest.keyClick(browser,Qt.Key_Home,Qt.ControlModifier);bar=browser.verticalScrollBar();n=0
    while True:
        capture(host,group,f'{prefix}_{n:02d}');n+=1
        if bar.value()==bar.maximum():break
        old=bar.value();bar.setValue(min(bar.maximum(),old+max(1,int(bar.pageStep()*.8))));QTest.qWait(15)
        assert bar.value()>old and n<35


def test_reused_owner_body_and_corpus_unchanged():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-setup-from-owner')
    assert SECTION_HELP['generation-setup-from-owner']==a['body']
    assert 'View Source Image' in a['body'] and 'image previews' in a['body']


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('relation',['owner_tag','image_wide'])
def test_visible_preview_f1_read_return_protection_and_deliberate_close(qt_test_scope,tmp_path,monkeypatch,library,theme,relation):
    from qt_app.theme import apply_theme
    o=make(qt_test_scope,tmp_path,monkeypatch,relation);p=o.preview;apply_theme(qt_test_scope.app,theme,False)
    group=theme+'-source-example-'+relation;capture(p,group,'01_protected_example')
    view=p.protected_preview;assert view.path==o.path and view._requires_blur and not view._temporarily_revealed
    relation_text=p.layout().itemAt(1).widget().text()
    assert ('assigned to the selected' if relation=='owner_tag' else 'not confirmed for this') in relation_text
    p.activateWindow();p.close_button.setFocus();wait_for(p.close_button.hasFocus);QTest.keyClick(p.close_button,Qt.Key_F1)
    wait_for(lambda:p.help_button._help_dialog is not None);guide=p.help_button._help_dialog
    assert guide.windowTitle()=='Character or Outfit Setup Help'
    if relation=='owner_tag':full_scroll(guide.guide,guide,group,'02_help')
    else:capture(guide,group,'02_help_00')
    guide.close();guide,lib=read(o,library);assert lib._context=='generation-setup-from-owner';reader=lib._reader
    if relation=='owner_tag':full_scroll(reader.guide,reader,group,'03_reader')
    else:capture(reader,group,'03_reader_00')
    QTest.keyClick(reader.guide,Qt.Key_F,Qt.ControlModifier);QTest.keyClicks(reader.find_text,'supporting examples');QTest.keyClick(reader.find_text,Qt.Key_Return)
    assert reader.guide.textCursor().hasSelection();reader.close();lib.close();guide.close()
    unchanged(o);assert not o.results and p.isVisible()
    QTest.mouseClick(view.reveal_button,Qt.LeftButton);assert view._temporarily_revealed
    capture(p,group,'04_temporarily_revealed')
    p.prepare_for_privacy_capture();assert not view._temporarily_revealed and view._requires_blur
    capture(p,group,'05_privacy_reprotected')
    QTest.mouseClick(p.close_button,Qt.LeftButton);assert not p.isVisible() and o.results==[QDialog.Accepted];unchanged(o)


@pytest.mark.parametrize('route',['button','accept','reject','done','close'])
@pytest.mark.parametrize('theme',['dark','light'])
def test_failed_note_refuses_every_preview_result_without_replay(qt_test_scope,tmp_path,monkeypatch,library,theme,route):
    from qt_app.theme import apply_theme
    o=make(qt_test_scope,tmp_path,monkeypatch);p=o.preview;apply_theme(qt_test_scope.app,theme,False)
    guide,lib=read(o,library);lib._reader.close()
    QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Synthetic supporting-example reading note')
    original=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic note destination unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None)
    if route=='button':QTest.mouseClick(p.close_button,Qt.LeftButton)
    elif route=='accept':p.accept()
    elif route=='reject':p.reject()
    elif route=='done':p.done(QDialog.Accepted)
    else:p.close()
    assert p.isVisible() and not o.results and lib._note_dirty();unchanged(o)
    group=theme+'-source-example-note-'+route;capture(lib,group,'01_failed_note_holds_preview')
    monkeypatch.setattr(library[0],'save_note',original)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-setup-from-owner')=='Synthetic supporting-example reading note'
    lib.close();guide.close();QTest.qWait(20);assert p.isVisible() and not o.results
    capture(p,group,'02_note_saved_preview_still_open')
    QTest.mouseClick(p.close_button,Qt.LeftButton);assert not p.isVisible() and o.results==[QDialog.Accepted];unchanged(o)


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_help_search_holds_preview_result_until_deliberate_retry(qt_test_scope,tmp_path,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from core.learning_help_catalog import help_guide_topics
    from qt_app import learning_help_search as helper
    o=make(qt_test_scope,tmp_path,monkeypatch);p=o.preview;apply_theme(qt_test_scope.app,theme,False)
    topics=help_guide_topics([('generated:example','Synthetic example','## Supporting example\n\nRead source authority.','synthetic:G50A')])
    monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics);entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held)
    QTest.mouseClick(p.help_button,Qt.LeftButton);guide=p.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'example');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text()
        group=theme+'-source-example-search';capture(search,group,'01_waiting_search')
        QTest.mouseClick(p.close_button,Qt.LeftButton);assert p.isVisible() and not o.results;unchanged(o)
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());QTest.qWait(20)
        assert p.isVisible() and not o.results;guide.close();capture(p,group,'02_search_settled_no_replay')
        QTest.mouseClick(p.close_button,Qt.LeftButton);assert not p.isVisible() and o.results==[QDialog.Accepted];unchanged(o)
    finally:release.set()
