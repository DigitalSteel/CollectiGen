"""Original record projection and selection over the original panel, synthetic IO.

No real relationship/default/profile read, writer, image or native bootstrap.
"""
import ast,copy,json
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QSignalBlocker,QItemSelectionModel,Qt
from PySide6.QtTest import QTest
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def records(original_panel,tmp_path):
    from core.tag_database import TagRecord
    from core import ORDER_GROUPS,ORDER_GROUP_LABELS
    from qt_app.components import IncrementalResultRow
    o=original_panel;p=o.p
    t=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    ns={'__package__':'qt_app','__name__':'qt_app._record_projection_test','json':json,'QSignalBlocker':QSignalBlocker,'QItemSelectionModel':QItemSelectionModel,'QTimer':__import__('PySide6.QtCore',fromlist=['QTimer']).QTimer,'_join':lambda values:', '.join(values or []),'ORDER_GROUP_LABELS':ORDER_GROUP_LABELS,'DEFAULTS_DIR':tmp_path/'explicit-default-adapter','RELATIONSHIPS_PATH':tmp_path/'explicit-relationships-adapter.json','announce_accessibly':lambda *a:None}
    def constraints(tags,record_id,*,default_path,user_path):
        assert default_path.is_relative_to(tmp_path) and user_path.is_relative_to(tmp_path)
        return ()  # No file opened. Explicit read adapter, not actual constraints.
    ns['effective_constraint_tag_ids']=constraints
    selection=p.tag_list.selectionModel();selection.currentChanged.disconnect(p.show_tag)
    selection.selectionChanged.disconnect(p._tag_selection_changed)
    for name in ['_load_tag_record_into_editor','show_tag','_restore_tag_selection','_tag_relationship_changed','selected_tag_ids','_tag_selection_changed']:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-record-method','exec'),ns)
        setattr(p,name,MethodType(ns[name],p))
    selection.currentChanged.connect(p.show_tag)
    selection.selectionChanged.connect(p._tag_selection_changed)
    p._tag_editor_record_lock_id=''
    o.signal_trace=[]
    def observe(kind):
        o.signal_trace.append((kind,p.tag_model.stable_id(p.tag_list.currentIndex()),tuple(p.selected_tag_ids()),p.current_tag_id))
    selection.currentChanged.connect(lambda *_:observe('current'))
    selection.selectionChanged.connect(lambda *_:observe('selection'))
    p.categories.path_label=lambda value:'Synthetic Category'
    p.categories.path_ids=lambda value:(value,)
    p.categories.effective_color=lambda value:('',None)
    p.categories.effective_sensitivity=lambda value:('',None,'none')
    p.tags.find=lambda value:next((r for r in p.tags.tags.values() if r.display.casefold()==str(value).casefold()),None)
    p.tags.legacy_conflict_ids=lambda record_id:()
    def fill(combo,category):
        combo.clear();combo.addItem('Synthetic Category',category);combo.setCurrentIndex(0)
    p._fill_category_combo=fill
    p._set_tag_reuse_feedback=lambda *a,**k:None;p._effective_conflict_summary=lambda record_id:'Synthetic read adapter; no constraint file accessed.'
    for name in ['_refresh_tag_composition','_refresh_tag_consumer_restriction','_refresh_tag_identity','_update_tag_meaning_review_path','_update_tag_broader_review_path']:setattr(p,name,lambda *a,**k:None)
    p._load_tag_examples=lambda record:None;p._flush_inline_character_editor=lambda:True
    p._tag_alias_service=None;p._tag_alias_error='';p._tag_semantic_service=None;p._tag_semantic_error='';p._modifier_composition_service=None;p._modifier_composition_error=''
    a=TagRecord.from_dict({'id':'a','display':'Synthetic Alpha','category':'synthetic','aliases':['Raw Alpha alias'],'notes':'Alpha reusable meaning','seen_count':12,'ordering':{'group':ORDER_GROUPS[0],'priority':3,'reviewed':True},'content_sensitivity':{'minimum_rating':'general','classification_status':'reviewed','content_flags':['synthetic flag']},'provenance':[{'source':'synthetic_evidence','unknown_source_detail':{'retained':True}}],'future_record_field':{'retained':[1,2,3]}})
    b=TagRecord.from_dict({'id':'b','display':'Synthetic Beta','category':'synthetic','aliases':['Raw Beta alias'],'notes':'Beta reusable meaning','ordering':{'group':ORDER_GROUPS[0],'priority':5,'reviewed':True},'future_record_field':{'retained':'Beta'}})
    p.tags.tags={a.id:a,b.id:b};p._tag_record_map=lambda:p.tags.tags
    before={k:copy.deepcopy(r.to_dict()) for k,r in p.tags.tags.items()}
    p.tag_model.set_rows([IncrementalResultRow(r.id,(r.display,'Synthetic Category','Synthetic')) for r in [a,b]])
    p._load_tag_record_into_editor(a,load_examples=False)
    p._restore_tag_selection(('a',))
    o.a=a;o.b=b;o.before=before;o.read_namespace=ns
    yield o
    assert {k:r.to_dict() for k,r in p.tags.tags.items()}==before


def click_record(o,stable_id):
    index=o.p.tag_model.index_for_id(stable_id)
    o.p.tag_list.scrollTo(index)
    QTest.mouseClick(o.p.tag_list.viewport(),Qt.LeftButton,pos=o.p.tag_list.visualRect(index).center())


@pytest.mark.parametrize('authority',['canonical','unavailable','error'])
def test_original_record_projection_preserves_raw_evidence_and_read_only_fallback(records,authority):
    o=records;p=o.p
    def read_alias(record_id):
        if authority=='error':raise OSError('Synthetic alias authority unavailable')
        return NS(aliases=('Canonical Alpha alias',))
    def read_semantic(record_id):
        if authority=='error':raise RuntimeError('Synthetic semantic authority unavailable')
        return NS(parent_id='',implies=())
    def read_composition(record_id):
        if authority=='error':raise ValueError('Synthetic composition authority unavailable')
        return NS(values=(),fingerprints=lambda:{'synthetic':'retained'})
    if authority!='unavailable':
        p._tag_alias_service=NS(effective_for_tag=read_alias)
        p._tag_semantic_service=NS(effective_for_tag=read_semantic)
        p._modifier_composition_service=NS(effective_for_tag=read_composition)
    p._load_tag_record_into_editor(o.a,load_examples=False)
    assert p.current_tag_id=='a' and p.tag_name.text()==o.a.display and p.tag_notes.toPlainText()==o.a.notes
    assert p.tag_priority.value()==3 and p.tag_content_flags.text()=='synthetic flag'
    assert tuple(p.tag_aliases.values())==(('Canonical Alpha alias',) if authority=='canonical' else ('Raw Alpha alias',))
    assert not p._loading_tag_editor and not p._tag_save_pending and not o.submissions
    if authority!='canonical':
        assert p._tag_alias_service is None and p._tag_semantic_service is None
        assert p.tag_parent._read_only_reason
    assert o.a.to_dict()==o.before['a']


def test_real_stable_selection_projects_requested_record_without_submission(records):
    o=records;click_record(o,'b')
    assert o.p.current_tag_id=='b' and o.p.tag_name.text()==o.b.display,o.signal_trace[-8:]
    assert o.p.tag_notes.toPlainText()==o.b.notes and not o.submissions


def test_independent_character_hold_restores_original_record_selection(records):
    o=records;o.p._flush_inline_character_editor=lambda:False
    click_record(o,'b')
    assert o.p.current_tag_id=='a' and o.p.tag_model.stable_id(o.p.tag_list.currentIndex())=='a'
    assert not o.submissions and o.p.tag_name.text()==o.a.display
    assert 'Character Knowledge' in o.p.tag_save_status.text()


def test_same_stable_row_selection_does_not_reproject_pending_notes(records):
    o=records;click_record(o,'b')
    o.p.tag_notes.setPlainText('Retained pending Beta note')
    click_record(o,'b')
    assert o.p.current_tag_id=='b' and o.p.tag_notes.toPlainText()=='Retained pending Beta note'
    assert o.p._tag_save_pending and not o.submissions


def test_multiple_selection_keeps_single_record_controls_disabled(records):
    o=records;index=o.p.tag_model.index_for_id('b')
    QTest.mouseClick(o.p.tag_list.viewport(),Qt.LeftButton,Qt.ControlModifier,pos=o.p.tag_list.visualRect(index).center())
    assert set(o.p.selected_tag_ids())=={'a','b'}
    assert not o.p.tag_editor_tabs.isEnabled() and not o.submissions


@pytest.mark.parametrize('theme',['light','dark'])
def test_pending_draft_and_reading_preserve_selection_then_fresh_click_projects(records,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=records;p=o.p;apply_theme(o.scope.app,theme)
    r=Reading(o.root)
    p.tag_notes.setFocus();QTest.keyClicks(p.tag_notes,' additional retained draft')
    draft=p.tag_notes.toPlainText();assert p._tag_save_pending
    click_record(o,'b')
    assert not o.submissions and p.current_tag_id=='a' and p.tag_notes.toPlainText()==draft
    assert p.tag_model.stable_id(p.tag_list.currentIndex())=='a'
    r.hide();capture(o.root,theme+'-original-tag-record','01_retained_alpha_draft');r.show()
    r.refuse=False;r.close();QTest.qWait(60);assert not o.submissions and p.current_tag_id=='a'
    # No save callable is run. Discard this fabricated draft through the original
    # projection before testing fresh selection; it is not saved/readback proof.
    p._load_tag_record_into_editor(o.a,load_examples=False)
    click_record(o,'b');assert p.current_tag_id=='b' and not o.submissions
    capture(o.root,theme+'-original-tag-record','02_fresh_beta_selection')
