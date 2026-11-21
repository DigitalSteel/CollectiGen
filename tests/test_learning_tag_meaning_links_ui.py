"""Original Base override/Also Means pickers and canonical semantic save; synthetic."""
import ast,traceback
from pathlib import Path
from types import MethodType
import pytest
from PySide6.QtCore import QTimer,Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QPushButton
from qt_app.tag_relationship_editor import TagReferencePickerDialog
from test_learning_tag_basic_controls_ui import basics
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture,wait_for
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_identity_return_ui import retained_source
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def links(basics):
    o=basics;p=o.p;o.picker_errors=[];o.picks=[]
    ns=p._prepare_tag_save.__func__.__globals__
    owner=next(n for n in ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes()).body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_tag_relation_candidate_error','_tag_aliases'):
        n=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[n],type_ignores=[]),'original-semantic-validator-presenter','exec'),ns);setattr(p,name,MethodType(ns[name],p))
    # The ordinary constructor receives these same explicit authorities. Restore
    # their identity after the inherited fixture replaces its initial sentinels.
    for e in (p.tag_parent,p.tag_implies,p.tag_conflicts,p.tag_effective_base):e.knowledge=o.live;e.categories=p.categories
    p._load_tag_record_into_editor(o.live.tags[o.selected.id],load_examples=False)
    o.expected_parent=p._tag_semantic_service.effective_for_tag(o.selected.id).parent_id
    o.expected_implies=tuple(p._tag_semantic_service.effective_for_tag(o.selected.id).implies)
    assert not o.expected_parent and not o.expected_implies
    o.relationship_before=p._tag_semantic_service.workspace.user_store.path.read_bytes()
    o.other_before={k:r.to_dict() for k,r in o.live.tags.items() if k!=o.selected.id}
    watchdog=QTimer(p);watchdog.setSingleShot(True)
    def timeout():
        o.picker_errors.append('Synthetic picker driver timed out')
        for d in QApplication.topLevelWidgets():
            if isinstance(d,QDialog) and d.isVisible():QDialog.done(d,QDialog.Rejected)
    watchdog.timeout.connect(timeout);watchdog.start(15000)
    try:yield o
    finally:watchdog.stop();watchdog.deleteLater()


def task(o,field):
    p=o.p;i=next(i for i in range(p.tag_editor_tabs.count()) if p.tag_editor_tabs.tabText(i)=='Relationships')
    QTest.mouseClick(p.tag_editor_tabs.tabBar(),Qt.LeftButton,pos=p.tag_editor_tabs.tabBar().tabRect(i).center());o.scope.app.processEvents()
    target='Base & Composition' if field=='parent' else 'Meaning Links'
    i=next(i for i in range(p.tag_relationship_tasks.count()) if p.tag_relationship_tasks.tabText(i).replace('&&','&')==target)
    QTest.mouseClick(p.tag_relationship_tasks,Qt.LeftButton,pos=p.tag_relationship_tasks.tabRect(i).center());o.scope.app.processEvents()
    return getattr(p,'tag_'+field)


def choose(o,field,target='parent_tag',*,cancel=False,reading=False,capture_picker=False):
    editor=task(o,field)
    def drive():
        d=QApplication.activeModalWidget()
        try:
            assert isinstance(d,TagReferencePickerDialog)
            assert not d.allow_identity_creation and not d.model.index_for_id(o.selected.id).isValid()
            index=d.model.index_for_id(target);assert index.isValid()
            d.results.scrollTo(index);o.scope.app.processEvents()
            QTest.mouseClick(d.results.viewport(),Qt.LeftButton,pos=d.results.visualRect(index).center());o.scope.app.processEvents()
            assert d.model.stable_id(d.results.currentIndex())==target and d.choose_button.isEnabled()
            if capture_picker:capture(d,o.theme+'-meaning-links','00_original_picker')
            if reading:
                r=Reading(d)
                try:
                    d.choose_button.click();assert d.isVisible() and not editor.values() and len(o.pool.tasks)==0
                    r.refuse=False;r.close();o.scope.app.processEvents()
                    assert d.isVisible() and not editor.values()
                finally:r.refuse=False;r.close()
            if cancel:d.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel).click()
            else:d.choose_button.click();o.picks.append((field,target))
        except BaseException:
            o.picker_errors.append(traceback.format_exc(limit=4))
            if isinstance(d,TagReferencePickerDialog):QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);editor.add_button.click();o.scope.app.processEvents()
    assert not o.picker_errors,o.picker_errors


def finish(o,count,*,parent='',implies=()):
    from core import tag_record_save as backend
    assert len(o.pool.tasks)==count,(len(o.pool.tasks),o.p.tag_save_status.text())
    o.pool.tasks[-1].run();_finish_tag_save(o.p)
    assert o.p._tag_save_outcome is True and 'needs attention' not in o.p.tag_save_status.text(),o.p.tag_save_status.text()
    assert o.request.mode=='semantics'
    disk,services=backend.load_tag_save_authority(o.live.path,o.request.authorities,rule_pair_admission=o.live.rule_pair_admission)
    effective=services['tag_semantic_service'].effective_for_tag(o.selected.id)
    assert effective.parent_id==parent and tuple(effective.implies)==tuple(implies)
    assert tuple(o.p.tag_parent.values())==((parent,) if parent else ())
    assert tuple(o.p.tag_implies.values())==tuple(implies)
    assert disk.tags[o.selected.id].display==o.selected.display
    assert disk.tags[o.selected.id].to_dict()['future_record']==o.selected.to_dict()['future_record']
    assert {k:r.to_dict() for k,r in disk.tags.items() if k!=o.selected.id}==o.other_before
    assert o.p.current_tag_id==o.selected.id and o.p.tag_model.stable_id(o.p.tag_list.currentIndex())==o.selected.id
    assert len(o.backend_results)==len(o.finishes)==len(o.source._source_refresh_calls)==count
    assert len(o.classifications)==count and all(c.change_kind=='tag_relationships' for c in o.classifications)
    assert all(scope['dependency_kind']=='relationship' for scope in o.scopes)
    retained_source(o)


def save_button(o,d):
    next(b for b in d.findChildren(QPushButton) if b.text()=='Save Tag' and b.isVisible()).click()


def in_modal(o,scenario):
    p=o.p;errors=[];dialogs=[]
    def drive():
        d=p._active_tag_editor_dialog;dialogs.append(d)
        try:
            d.resize(980,650);d.show();scenario(d)
            next(b for b in d.findChildren(QPushButton) if b.text()=='Close' and b.isVisible()).click()
        except BaseException:
            errors.append(traceback.format_exc(limit=4));QDialog.done(d,QDialog.Rejected)
    QTimer.singleShot(0,drive);p._open_tag_details(o.selected.id,o.source)
    assert not errors,errors
    assert dialogs[0].result()==QDialog.Accepted
    retained_source(o)


@pytest.mark.parametrize('mode',['persistent','modal'])
@pytest.mark.parametrize('field',['parent','implies'])
def test_original_semantic_picker_add_remove_and_return(links,field,mode):
    o=links
    def scenario(d=None):
        choose(o,field)
        if d is not None:
            assert len(o.pool.tasks)==0 and o.live.path.read_bytes()==o.initial
            save_button(o,d)
        finish(o,1,parent='parent_tag' if field=='parent' else '',implies=('parent_tag',) if field=='implies' else ())
        editor=task(o,field);assert len(editor._chips)==1;editor._chips[0].remove_button.click()
        if d is not None:assert len(o.pool.tasks)==1;save_button(o,d)
        finish(o,2)
    if mode=='modal':in_modal(o,scenario)
    else:scenario()


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_combined_semantic_modal_saved_projection(links,theme,guided_source_font):
    from qt_app.theme import apply_theme
    from qt_app.components import window_status_footer
    o=links;o.theme=theme;apply_theme(o.scope.app,theme)
    def scenario(d):
        choose(o,'parent',capture_picker=True);choose(o,'implies',target='blue_tag')
        assert len(o.pool.tasks)==0
        capture(d,theme+'-meaning-links','01_pending_meaning')
        save_button(o,d);finish(o,1,parent='parent_tag',implies=('blue_tag',))
        wait_for(lambda:'Tag saved.' in window_status_footer(d).context_summary.completeText())
        capture(d,theme+'-meaning-links','02_saved_meaning')
    in_modal(o,scenario)


def test_original_semantic_picker_cancel_retains_source_without_save(links):
    o=links;choose(o,'implies',cancel=True)
    assert not o.p.tag_implies.values() and len(o.pool.tasks)==0 and not o.backend_results
    assert o.live.path.read_bytes()==o.initial and o.p._tag_semantic_service.workspace.user_store.path.read_bytes()==o.relationship_before
    retained_source(o)


def test_original_semantic_picker_reading_requires_deliberate_retry(links):
    o=links;choose(o,'parent',reading=True);finish(o,1,parent='parent_tag')
