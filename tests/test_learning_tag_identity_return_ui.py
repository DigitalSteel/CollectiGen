"""Original preferred-name save/collision/return over explicit synthetic authority."""
import ast,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox,QPushButton
from test_learning_tag_basic_controls_ui import basics,finish
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]
NEW='Reviewed preferred name'


@pytest.fixture
def identity(basics,monkeypatch):
    o=basics;p=o.p;o.navigation=[];o.rename_prompts=[];o.rename_prompt_errors=[]
    ns=p._prepare_tag_save.__func__.__globals__
    ns.update(QMessageBox=QMessageBox,QTimer=QTimer)
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_review_alias_collision')
    exec(compile(ast.Module(body=[node],type_ignores=[]),'original-collision-review','exec'),ns)
    p._review_alias_collision=MethodType(ns[node.name],p)
    node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_offer_rename_image_update')
    exec(compile(ast.Module(body=[node],type_ignores=[]),'original-rename-image-offer','exec'),ns)
    offer=MethodType(ns[node.name],p)
    def original_offer(*args,**kwargs):
        def later():
            box=QApplication.activeModalWidget()
            try:
                assert isinstance(box,QMessageBox) and box.windowTitle()=='Update Tag name on images?'
                o.rename_prompts.append(box.text())
                assert 'count is not available' in box.text()
                assert 'No scan or write starts' in box.informativeText()
                assert box.defaultButton().text()=='Not Now'
                if getattr(o,'theme',None):capture(box,o.theme+'-tag-identity','02_optional_image_decision')
                next(b for b in box.buttons() if b.text()=='Not Now').click()
            except BaseException:
                o.rename_prompt_errors.append(traceback.format_exc(limit=4))
                if isinstance(box,QMessageBox):box.reject()
        QTimer.singleShot(0,later);return offer(*args,**kwargs)
    p._offer_rename_image_update=original_offer
    p._navigate_tag_reference=o.navigation.append
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    o.relationship_before=p._tag_alias_service.workspace.user_store.path.read_bytes()
    o.other_before={k:r.to_dict() for k,r in o.live.tags.items() if k!=o.selected.id}
    return o


def edit_name(o,value=NEW):
    e=o.p.tag_name;e.setFocus();e.selectAll();QTest.keyClicks(e,value)
    assert o.p._tag_save_pending
    QTest.keyClick(e,Qt.Key_Tab);o.scope.app.processEvents()


def retained_source(o):
    assert o.source.record.annotation.to_dict()==o.source._source_annotation_before
    assert o.source.record.image_path.read_bytes()==o.source._source_image_before
    assert o.source.prose.toPlainText()=='Retain this unsaved synthetic description.'
    assert not o.source.record.sidecar_path.exists() and not o.source._source_save_calls


def saved_identity(o):
    from core import tag_record_save as backend
    r=o.live.tags[o.selected.id]
    assert r.display==NEW and r.id==o.selected.id and o.request.mode=='aliases'
    assert o.p.current_tag_id==r.id and o.p.tag_model.stable_id(o.p.tag_list.currentIndex())==r.id
    assert r.to_dict()['future_record']==o.selected.to_dict()['future_record']
    assert any(p.get('action')=='canonical_rename' and p.get('previous_display')==o.selected.display for p in r.provenance)
    assert o.p._tag_alias_service.resolve(o.selected.display).owner_ids==(r.id,)
    assert o.p._tag_alias_service.resolve(NEW).owner_ids==(r.id,)
    disk,services=backend.load_tag_save_authority(o.live.path,o.request.authorities,rule_pair_admission=o.live.rule_pair_admission)
    assert disk.tags[r.id].display==NEW
    assert services['tag_alias_service'].resolve(o.selected.display).owner_ids==(r.id,)
    assert {k:v.to_dict() for k,v in disk.tags.items() if k!=r.id}==o.other_before
    assert len(o.backend_results)==len(o.finishes)==len(o.source._source_refresh_calls)==1
    assert len(o.rename_prompts)==1 and not o.rename_prompt_errors,o.rename_prompt_errors
    assert 'needs attention' not in o.p.tag_save_status.text(),o.p.tag_save_status.text()
    assert not o.navigation
    retained_source(o)


def test_original_persistent_name_finish_saves_stable_identity(identity):
    o=identity;edit_name(o);finish(o);saved_identity(o)


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_modal_name_save_and_source_return(identity,theme,guided_source_font):
    from qt_app.theme import apply_theme
    o=identity;p=o.p;o.theme=theme;apply_theme(o.scope.app,theme);errors=[];dialogs=[]
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(980,650);d.show();o.scope.app.processEvents();edit_name(o)
            assert len(o.pool.tasks)==0 and o.live.path.read_bytes()==o.initial
            capture(d,theme+'-tag-identity','00_pending_name')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible()).click()
            finish(o);saved_identity(o);capture(d,theme+'-tag-identity','01_saved_identity')
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:
            errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    timer=QTimer(p);timer.setSingleShot(True);timer.timeout.connect(lambda:QDialog.done(p._active_tag_editor_dialog,QDialog.Rejected) if p._active_tag_editor_dialog is not None else None);timer.start(15000);QTimer.singleShot(0,drive)
    try:p._open_tag_details(o.selected.id,o.source)
    finally:timer.stop();timer.deleteLater()
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    retained_source(o)


def test_original_name_refused_reading_retains_draft_without_replay(identity):
    o=identity;r=Reading(o.root)
    try:
        edit_name(o);assert len(o.pool.tasks)==0 and o.p.tag_name.text()==NEW
        assert o.live.path.read_bytes()==o.initial
        r.refuse=False;r.close();QTest.qWait(max(50,o.p._tag_save_timer.interval()*3))
        assert len(o.pool.tasks)==0
        # After the nested reader returns, make a fresh deliberate editor action
        # and finish with Return (no dependence on offscreen focus restoration).
        e=o.p.tag_name;QTest.mouseClick(e,Qt.LeftButton);e.selectAll()
        QTest.keyClicks(e,NEW);QTest.keyClick(e,Qt.Key_Return)
        finish(o);saved_identity(o)
    finally:r.refuse=False;r.close()


@pytest.mark.parametrize('choice',['Cancel','Inspect Current Owner','late-reading'])
def test_original_collision_decision_has_no_implicit_save_or_transfer(identity,choice):
    o=identity;p=o.p;target=next(r for r in o.live.tags.values() if r.id!=o.selected.id);errors=[];readers=[];seen=[]
    edit_name(o,target.display)
    # Persistent focus completion reports conflict inline; explicit Save opens
    # the stock decision. The navigation destination is an observed handoff,
    # not an unrelated second Tag editor or merge transaction.
    assert len(o.pool.tasks)==0
    def decide():
        box=QApplication.activeModalWidget()
        try:
            assert isinstance(box,QMessageBox) and box.windowTitle()=='Other Name already owned'
            seen.append(box.informativeText())
            assert target.id in seen[0] and o.selected.id in seen[0]
            assert not any(b.text()=='Move Other Name' for b in box.buttons())
            if choice=='late-reading':readers.append(Reading(o.root))
            text='Inspect Current Owner' if choice=='late-reading' else choice
            next(b for b in box.buttons() if b.text().replace('&','')==text).click()
        except BaseException:
            errors.append(traceback.format_exc(limit=4))
            if isinstance(box,QMessageBox):box.reject()
    QTimer.singleShot(0,decide)
    try:
        assert p.save_tag() is False
        o.scope.app.processEvents()
        assert not errors and len(seen)==1,errors
        assert o.navigation==([target.id] if choice=='Inspect Current Owner' else [])
        assert len(o.pool.tasks)==0 and not o.backend_results
        assert o.live.path.read_bytes()==o.initial
        assert p._tag_alias_service.workspace.user_store.path.read_bytes()==o.relationship_before
        assert p.tag_name.text()==target.display and p.current_tag_id==o.selected.id
        retained_source(o)
    finally:
        for r in readers:r.refuse=False;r.close()
    o.scope.app.processEvents()
    assert len(o.pool.tasks)==0
