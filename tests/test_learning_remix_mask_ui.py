"""Generated in-memory Remix mask reading; no actual image or source lookup."""
from pathlib import Path
from types import SimpleNamespace
import os,json,copy,hashlib
from threading import Event
import pytest
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QImage,QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLineEdit,QPushButton,QMessageBox,QFileDialog,QDialogButtonBox
from shiboken6 import isValid
from test_learning_focused_help_ui import library,wait_for,capture

METHODS=['import_mask_bytes','export_mask_bytes','choose_import_mask','choose_export_mask','apply_mask']


def make(scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import gallery,generation_mask_dialog as ui
    repo=Path(__file__).resolve().parents[1];assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve() and USER_DATA_DIR.resolve().is_relative_to(repo)
    calls=[]
    def forbidden(*a,**k):calls.append('lookup');raise AssertionError('No actual source/global identity lookup')
    monkeypatch.setattr(gallery,'_content_safety_policy',None);monkeypatch.setattr(gallery,'_library_identity_resolver',forbidden)
    parent=QDialog();layout=QVBoxLayout(parent);draft=QLineEdit('Independent Remix draft',parent);layout.addWidget(draft)
    pixels=QImage(96,64,QImage.Format_RGB32);pixels.fill(QColor('#487b9d'))
    d=ui.GenerationMaskDialog(pixels,parent=parent,source_path=None,settings=SimpleNamespace(gallery_blur_unknown=True))
    d.setModal(True);scope.show(parent,size=(400,180));scope.show(d,size=(1180,760));results=[];d.finished.connect(results.append)
    return SimpleNamespace(d=d,parent=parent,draft=draft,pixels=pixels,source=d.source_bytes,source_hash=hashlib.sha256(d.source_bytes).hexdigest(),calls=calls,results=results,scope=scope,root=tmp_path)


@pytest.fixture
def owner(qt_test_scope,tmp_path,monkeypatch):
    o=make(qt_test_scope,tmp_path,monkeypatch);yield o
    assert not o.calls and o.draft.text()=='Independent Remix draft' and hashlib.sha256(o.d.source_bytes).hexdigest()==o.source_hash
    if isValid(o.d):o.d.close()
    o.parent.close()


def paint(o):
    d=o.d;d.source_protection.reveal_temporarily();assert d.canvas.editable
    d.canvas.set_scale(4);d.brush_size.setValue(12)
    QTest.mouseClick(d.canvas,Qt.LeftButton,pos=QPoint(192,128));QTest.qWait(160)
    assert d.canvas.mask.pixelColor(48,32).red()>0


def state(o):
    d=o.d
    return (d.canvas.mask.copy(),[x.copy() for x in d._undo],[x.copy() for x in d._redo],d.feather.value(),
        d.crop_context.isChecked(),d.crop_padding.value(),d.canvas.scale,d.canvas.shape,d.canvas.erase,
        d._payload,d.result(),d.isVisible(),tuple(o.results),d.status.text(),d.source_bytes,o.draft.text())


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
        bar.setValue(min(bar.maximum(),bar.value()+max(1,bar.pageStep()-24)));QTest.qWait(15)


def test_exact_mask_body_and_current_cohort():
    from qt_app.help_content import SECTION_HELP
    from qt_app.learning_help_search import LEARNING_CONTEXT_TOPICS
    c=json.loads(Path('resources/learning/bundled_topics.json').read_bytes())
    a=next(x for x in c['topics'] if x['topic_id']=='learning:generation-mask')
    assert a['body']==SECTION_HELP['generation-mask']==json.loads(Path('docs/LEARNING_REMIX_MASK_PLAN.json').read_bytes())['new_guide']['body']
    assert LEARNING_CONTEXT_TOPICS['generation-mask']==a['topic_id']


@pytest.mark.parametrize('method',METHODS)
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_mask_intents_refuse_before_payload_picker_history_or_file(owner,monkeypatch,method,marker):
    d=owner.d;paint(owner);child=Reading(d,marker);before=state(owner);pickers=[]
    def forbidden(*a,**k):pickers.append('picker');raise AssertionError('Picker reached before reading settlement')
    monkeypatch.setattr(QFileDialog,'getOpenFileName',forbidden);monkeypatch.setattr(QFileDialog,'getSaveFileName',forbidden)
    if method=='export_mask_bytes':
        with pytest.raises(ValueError,match='Finish reading'):d.export_mask_bytes()
    elif method=='import_mask_bytes':assert d.import_mask_bytes(b'invalid-but-unread') is None
    else:assert getattr(d,method)() is None
    assert state(owner)==before and not pickers
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('method',['accept','reject','done','close'])
@pytest.mark.parametrize('marker',['collectigenLearningLibraryOwner','collectigenLearningSearchOwner'])
def test_mask_completion_waits_for_owned_reading(owner,method,marker):
    d=owner.d;paint(owner);child=Reading(d,marker);before=state(owner)
    if method=='done':d.done(QDialog.Accepted)
    else:getattr(d,method)()
    assert state(owner)==before
    child.refuse=False;child.close();QTest.qWait(30);assert state(owner)==before


@pytest.mark.parametrize('theme',['dark','light'])
def test_visible_mask_f1_full_guide_return_preserves_drawing_and_protection(owner,library,theme):
    from qt_app.theme import apply_theme
    from core.generation_masks import validate_mask_payload
    d=owner.d;apply_theme(owner.scope.app,theme,False);group=theme+'-mask-guide'
    capture(d,group,'01_protected_generated_source');paint(owner);d.feather.setValue(4);d.crop_context.setChecked(True);d.crop_padding.setValue(8);QTest.qWait(180)
    before=state(owner);capture(d,group,'02_authored_mask')
    d.activateWindow();d.brush_size.setFocus();wait_for(d.brush_size.hasFocus);QTest.keyClick(d.brush_size,Qt.Key_F1)
    wait_for(lambda:d.help_button._help_dialog is not None);guide=d.help_button._help_dialog;assert guide.windowTitle()=='Paint Area for Remix Help'
    scroll(guide.guide,guide,group,'03_help');guide.close();guide,lib=read(d,library);assert lib._context=='generation-mask'
    r=lib._reader;scroll(r.guide,r,group,'04_reader');QTest.keyClick(r.guide,Qt.Key_F,Qt.ControlModifier)
    QTest.keyClicks(r.find_text,'Inward feather');QTest.keyClick(r.find_text,Qt.Key_Return);assert r.guide.textCursor().hasSelection()
    r.close();lib.close();guide.close();assert state(owner)==before
    d.prepare_for_privacy_capture();assert not d.canvas.editable and d.source_protection._requires_blur
    capture(d,group,'05_reprotected_mask');d.source_protection.reveal_temporarily();QTest.mouseClick(d.apply_button,Qt.LeftButton)
    assert owner.results==[QDialog.Accepted];validate_mask_payload(d.result_payload(),source_bytes=owner.source)


@pytest.mark.parametrize('theme',['dark','light'])
@pytest.mark.parametrize('action',['apply','export','import','cancel'])
def test_failed_note_holds_mask_intent_then_explicit_owned_retry(owner,library,monkeypatch,theme,action):
    from qt_app.theme import apply_theme
    from core.generation_masks import import_mask_document,validate_mask_payload
    d=owner.d;apply_theme(owner.scope.app,theme,False);paint(owner);path=owner.root/'owned-exact.cgmask.json'
    if action=='import':path.write_bytes(d.export_mask_bytes())
    picks=[]
    def picker(*a,**k):picks.append('picker');return str(path),'CollectiGen mask'
    monkeypatch.setattr(QFileDialog,'getOpenFileName',picker);monkeypatch.setattr(QFileDialog,'getSaveFileName',picker)
    guide,lib=read(d,library);lib._reader.close();QTest.mouseClick(lib.notes_button,Qt.LeftButton);lib.note.setFocus();QTest.keyClicks(lib.note,'Independent mask reading note')
    save=library[0].save_note
    def fail(*a,**k):raise OSError('Synthetic mask note unavailable')
    monkeypatch.setattr(library[0],'save_note',fail);monkeypatch.setattr(QMessageBox,'warning',lambda *a,**k:QMessageBox.Cancel)
    QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None);before=state(owner)
    def choose():
        if action=='apply':QTest.mouseClick(d.apply_button,Qt.LeftButton)
        elif action=='export':QTest.mouseClick(d.export_button,Qt.LeftButton)
        elif action=='import':QTest.mouseClick(d.import_button,Qt.LeftButton)
        else:QTest.mouseClick(d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel),Qt.LeftButton)
    choose();assert state(owner)==before and not picks and path.exists()==(action=='import')
    group=theme+'-mask-'+action;capture(lib,group,'01_failed_note_holds_intent')
    monkeypatch.setattr(library[0],'save_note',save);QTest.mouseClick(lib.save_note_button,Qt.LeftButton);wait_for(lambda:lib._task is None and not lib._note_dirty())
    assert library[0].note('learning:generation-mask')=='Independent mask reading note';QTest.qWait(40);assert state(owner)==before and not picks
    lib.close();guide.close();capture(d,group,'02_deliberate_retry_ready');choose()
    if action=='apply':assert owner.results==[QDialog.Accepted];validate_mask_payload(d.result_payload(),source_bytes=owner.source)
    elif action=='cancel':assert owner.results==[QDialog.Rejected] and d.result_payload() is None
    elif action=='export':
        assert picks==['picker'] and not owner.results;validate_mask_payload(import_mask_document(path.read_bytes(),owner.source),source_bytes=owner.source)
        assert 'exported' in d.status.text();capture(d,group,'03_owned_export_readback')
    else:assert picks==['picker'] and not owner.results and 'imported' in d.status.text();capture(d,group,'03_owned_import_review')


def test_owned_mask_document_roundtrip_collision_and_wrong_source_preserve_draft(owner,monkeypatch):
    from qt_app import generation_mask_dialog as ui
    from core.generation_masks import import_mask_document
    d=owner.d;paint(owner);raw=d.export_mask_bytes();path=owner.root/'owned-roundtrip.cgmask.json'
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(path),'mask'))
    QTest.mouseClick(d.export_button,Qt.LeftButton);assert path.read_bytes()==raw
    before=d.canvas.mask.copy();history=len(d._undo);QTest.mouseClick(d.export_button,Qt.LeftButton)
    assert path.read_bytes()==raw and d.canvas.mask==before and len(d._undo)==history and 'already exists' in d.status.text()
    with pytest.raises(ValueError):d.import_mask_bytes(b'invalid mask document')
    assert d.canvas.mask==before and len(d._undo)==history
    other=QImage(96,64,QImage.Format_RGB32);other.fill(QColor('red'));wrong=ui._image_png(other)
    with pytest.raises(ValueError):import_mask_document(raw,wrong)
    assert d.canvas.mask==before and path.read_bytes()==raw
    imported=owner.root/'wrong-source.cgmask.json';payload=json.loads(raw);payload['payload']['source_sha256']='0'*64;imported.write_text(json.dumps(payload))
    monkeypatch.setattr(QFileDialog,'getOpenFileName',lambda *a,**k:(str(imported),'mask'))
    QTest.mouseClick(d.import_button,Qt.LeftButton);assert 'failed' in d.status.text() and d.canvas.mask==before and len(d._undo)==history


@pytest.mark.parametrize('theme',['dark','light'])
def test_delayed_mask_help_search_holds_apply_without_replay(owner,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app import learning_help_search as helper
    from core.learning_help_catalog import help_guide_topics
    from core.generation_masks import validate_mask_payload
    d=owner.d;apply_theme(owner.scope.app,theme,False);paint(owner)
    topics=help_guide_topics([('generated:mask','Synthetic mask','## Mask\n\nRead before Apply.','synthetic:G55A')]);monkeypatch.setattr(helper,'bundled_help_topics',lambda:topics)
    entered,release=Event(),Event()
    def held(*a,**k):entered.set();assert release.wait(10);assert not k['should_continue']();raise InterruptedError('Synthetic search cancelled')
    monkeypatch.setattr(helper,'search_help_guides',held);QTest.mouseClick(d.help_button,Qt.LeftButton);guide=d.help_button._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Search all local Help guides'),Qt.LeftButton);search=guide._learning_search_dialog
    try:
        QTest.keyClicks(search.query,'mask');QTest.keyClick(search.query,Qt.Key_Return);wait_for(entered.is_set);QTest.qWait(1100)
        assert search.activity.active and 'Elapsed 1' in search.activity_scope.text();group=theme+'-mask-search';capture(search,group,'01_waiting_search')
        before=state(owner);QTest.mouseClick(d.apply_button,Qt.LeftButton);assert state(owner)==before
        release.set();wait_for(lambda:not isValid(search) or not search.isVisible());guide.close();QTest.qWait(40);assert state(owner)==before
        capture(d,group,'02_explicit_apply_ready');QTest.mouseClick(d.apply_button,Qt.LeftButton)
        assert owner.results==[QDialog.Accepted];validate_mask_payload(d.result_payload(),source_bytes=owner.source)
    finally:release.set()


def test_mask_constructor_uses_generated_pixels_without_source_lookup(qt_test_scope,tmp_path,monkeypatch):
    from core.paths import USER_DATA_DIR
    from qt_app import gallery,generation_mask_dialog as ui
    repo=Path(__file__).resolve().parents[1]
    assert tmp_path.resolve().is_relative_to(repo)
    assert USER_DATA_DIR.resolve()==Path(os.environ['TAG_MANAGER_PYTEST_USER_DATA_DIR']).resolve()
    assert USER_DATA_DIR.resolve().is_relative_to(repo)
    lookups=[]
    def forbidden(*a,**k):lookups.append('forbidden');raise AssertionError('No actual source/global identity lookup in mask admission')
    monkeypatch.setattr(gallery,'_content_safety_policy',None)
    monkeypatch.setattr(gallery,'_library_identity_resolver',forbidden)
    pixels=QImage(96,64,QImage.Format_RGB32);pixels.fill(QColor('#487b9d'));before=pixels.copy()
    d=ui.GenerationMaskDialog(pixels,source_path=None,settings=SimpleNamespace(gallery_blur_unknown=True))
    try:
        assert not d.isVisible() and not d.canvas.editable and d.source_protection.path is None
        assert d.source_protection._requires_blur and d._payload is None and not d._undo and not d._redo
        assert d.canvas.mask.pixelColor(0,0).red()==0 and d.canvas.source.size()==pixels.size()
        assert pixels==before and not lookups
    finally:d.close();qt_test_scope.app.processEvents()
    assert not lookups
