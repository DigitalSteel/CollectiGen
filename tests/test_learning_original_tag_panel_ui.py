"""Exact original Tag panel constructor; explicit synthetic dependencies only.

Full KnowledgePage/native bootstrap and actual record writes remain excluded.
"""
import ast
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from PySide6 import QtCore,QtWidgets
from PySide6.QtCore import QObject,Signal,Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget,QVBoxLayout,QScrollArea,QLabel,QPushButton,QMessageBox,QLineEdit
from shiboken6 import isValid,delete
from test_learning_tag_details_factory_ui import source_types,Reading
from test_learning_focused_help_ui import library,wait_for,capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


class GallerySignals(QObject):
    updated=Signal(object)
    def request(self,*args):pass


@pytest.fixture
def original_panel(qt_test_scope,tmp_path,monkeypatch):
    # Install exact synthetic appearance profile BEFORE any original widgets.
    from core.tag_appearance import TagAppearanceProfileStore,TagAppearanceResolver
    from qt_app import tag_editor,tag_appearance_editor
    store=TagAppearanceProfileStore(tmp_path/'synthetic-appearance.json');resolver=TagAppearanceResolver(store)
    accesses=[]
    for module in (tag_editor,tag_appearance_editor):
        monkeypatch.setattr(module,'default_tag_appearance_store',lambda:accesses.append('store') or store)
        monkeypatch.setattr(module,'default_tag_appearance_resolver',lambda:accesses.append('resolver') or resolver)
    from qt_app.components import BoundedSearchableComboBox,IncrementalResultModel
    from qt_app.tag_relationship_editor import TokenChipEditor,TagReferenceEditor,ModifierSlotEditor
    from qt_app.tag_appearance_editor import TagAppearanceEditor
    from qt_app.gallery import EmbeddedGallery
    from core import ORDER_GROUPS,ORDER_GROUP_LABELS,MIN_TAG_PRIORITY,MAX_TAG_PRIORITY
    namespace=source_types()
    namespace.update(locals())
    namespace['Signal']=Signal
    for qt in (QtCore,QtWidgets):namespace.update({name:getattr(qt,name) for name in dir(qt) if name.startswith('Q')})
    tree=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes())
    owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ['CurrentPageTabWidget','LayoutSizedWidget','FinishedEditingTextEdit']:
        node=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-layout','exec'),namespace)
    cls=namespace['KnowledgePage']
    names=['_build_tags','_flush_tag_save','_autosave_tag','_queue_tag_save','_queue_tag_name_save','_queue_tag_notes_save','_save_tag_control_change','save_tag','_set_tag_basics_row_visible','_show_tag_relationship_task','_reset_tag_editor_scroll','_set_tag_editor_creation_mode','_set_tag_save_status']
    for name in names:
        method=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[method],type_ignores=[]),'exact-original-panel-method','exec'),namespace)
        setattr(cls,name,namespace[name])
    p=cls();p.TAG_PAGE_SIZE=100
    p.tags=NS(tags={},find=lambda name:None);p.categories=NS(categories={},get=lambda value:None);p.characters=NS()
    p.category_workspace=NS(session=NS());p._loading_tag_editor=True;p._active_tag_editor_dialog=None
    p.current_tag_id='';p._tag_save_pending=False;p._tag_dialog_batch_edit=False
    for name in namespace['_TagDetailsDialog']._TASK_MARKERS:setattr(p,name,None)
    events=[]
    builder=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_build_tags')
    assigned={n.attr for n in ast.walk(builder) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='self' and isinstance(n.ctx,ast.Store)}
    loaded={n.attr for n in ast.walk(builder) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='self' and isinstance(n.ctx,ast.Load)}
    for name in sorted(loaded-assigned):
        if not hasattr(p,name):setattr(p,name,lambda *args,_name=name,**kwargs:events.append((_name,args)))
    p._tag_search_timer=QTimer(p);p._tag_search_timer.setSingleShot(True)
    p._tag_save_timer=QTimer(p);p._tag_save_timer.setSingleShot(True);p._tag_save_timer.setInterval(30);p._tag_save_timer.timeout.connect(p._flush_tag_save)
    p.gallery_status=GallerySignals(p)
    p.content_ratings_requested=NS(emit=lambda *a:None)
    p.gallery_status.request=lambda *a:None
    # All remaining non-owned service/selection/relationship callbacks are inert
    # sentinels. The original builder and stock field objects are unchanged.
    page=p._build_tags()
    assert isinstance(p.tag_name,QLineEdit) and isinstance(p.tag_aliases,TokenChipEditor)
    assert isinstance(p.tag_parent,TagReferenceEditor) and isinstance(p.tag_attributes,ModifierSlotEditor)
    assert isinstance(p.tag_appearance_editor,TagAppearanceEditor) and isinstance(p.tag_gallery,EmbeddedGallery)
    assert isinstance(p.tag_model,IncrementalResultModel)
    p.tag_scope_page=page
    p._category_staging_active=lambda:False;p._loading_tag_editor=False
    p.current_tag_id='synthetic-tag';p.tags.tags[p.current_tag_id]=NS(id=p.current_tag_id,display='Synthetic saved Tag')
    p._set_tag_editor_creation_mode(False)
    submissions=[]
    def prepare(*,auto,on_saved=None):
        submissions.append((p.tag_name.text(),p.tag_content_flags.text(),p.tag_notes.toPlainText()))
        p._tag_save_task=object();return True
    p._prepare_tag_save=prepare
    root=QWidget();layout=QVBoxLayout(root)
    layout.addWidget(QLabel('Original Tag panel construction and fields; fabricated stores, no actual saved/readback or native bootstrap.'))
    scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(page);layout.addWidget(scroll)
    qt_test_scope.show(root,size=(1600,900))
    yield NS(p=p,page=page,root=root,scroll=scroll,submissions=submissions,events=events,scope=qt_test_scope,appearance_accesses=accesses,classes=(TokenChipEditor,TagReferenceEditor,ModifierSlotEditor,TagAppearanceEditor,EmbeddedGallery))
    if isValid(root):
        for reader in root.findChildren(Reading):reader.refuse=False;reader.close()
        delete(root)
    if isValid(p):delete(p)


def test_original_builder_constructs_every_named_editor_and_exact_tabs(original_panel):
    o=original_panel;p=o.p
    assert o.appearance_accesses and p.tag_editor_panel is not o.page
    labels=[p.tag_editor_tabs.tabText(i) for i in range(p.tag_editor_tabs.count())]
    assert {'Basics','Relationships','Colors'}.issubset(labels)
    assert p.tag_gallery.cards=={} and not o.submissions
    assert p.tag_editor_panel.isAncestorOf(p.tag_name)
    assert not p.tag_create_button.isVisible()


@pytest.mark.parametrize('field',['name','flags','notes'])
def test_original_field_signals_hold_draft_and_deliberate_completion_submits_once(original_panel,field):
    o=original_panel;p=o.p;reader=Reading(o.root)
    widget={'name':p.tag_name,'flags':p.tag_content_flags,'notes':p.tag_notes}[field]
    widget.setFocus();QTest.keyClicks(widget,'Synthetic retained '+field)
    assert p._tag_save_pending
    p.tag_save_status.setFocus();widget.editingFinished.emit()
    assert not o.submissions and p._tag_save_pending and not p._tag_save_timer.isActive()
    reader.refuse=False;reader.close();QTest.qWait(60);assert not o.submissions
    widget.editingFinished.emit();assert len(o.submissions)==1 and p._tag_save_task is not None


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_panel_with_independent_notes_and_visible_field_completion(original_panel,library,guided_source_font,monkeypatch,theme):
    from qt_app.theme import apply_theme
    from qt_app.components import ContextHelpButton
    from qt_app.help_content import section_help
    o=original_panel;p=o.p;apply_theme(o.scope.app,theme)
    help=ContextHelpButton('Tag Details',section_help('tag-details'),o.root,learning_context='tag-details',focus_scope=o.page)
    help.show_help();guide=help._help_dialog
    QTest.mouseClick(next(b for b in guide.findChildren(QPushButton) if b.accessibleName()=='Open offline Learning Library'),Qt.LeftButton)
    wait_for(lambda:library[1] and library[1][-1]._task is None and library[1][-1]._reader is not None)
    lib=library[1][-1];lib._reader.close();lib.notes_button.click();lib.note.setPlainText('Synthetic original-panel note')
    monkeypatch.setattr(QMessageBox,'warning',lambda *a,**kw:QMessageBox.Cancel)
    p.tag_name.setFocus();QTest.keyClicks(p.tag_name,'Original field retained');p.tag_name.editingFinished.emit()
    assert p._tag_save_pending and not o.submissions
    lib.hide();guide.hide();capture(o.root,theme+'-original-tag-panel','01_original_panel_retained');guide.show();lib.show()
    lib.save_note_button.click();wait_for(lambda:lib._task is None and not lib._note_dirty())
    lib.close();guide.close();QTest.qWait(60);assert not o.submissions
    # Real field keyboard completion, not a replacement flush button.
    p.tag_name.setFocus();QTest.keyClick(p.tag_name,Qt.Key_Return)
    assert len(o.submissions)==1
    capture(o.root,theme+'-original-tag-panel','02_original_field_submitted')
