"""Original ordinary created row and saved-edit mode; synthetic storage only."""
import ast,json
from types import MethodType,SimpleNamespace as NS
from pathlib import Path
import pytest
from PySide6.QtCore import QSignalBlocker,QItemSelectionModel
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font
from test_learning_tag_created_delivery_ui import created_chain
from test_learning_tag_task_delivery_ui import delivery
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_tag_creation_performance import _finish_tag_save

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_created_row_selection_and_edit_mode(created_chain,theme,guided_source_font):
    source_return=False
    from core import tag_record_save as backend
    from core import OrderImpact,OrganizationProfile,DownstreamChangeClassification,classify_system_knowledge_change
    o=created_chain;p=o.p;live=o.live;before=dict(live.tags);expected_bytes=live._loaded_bytes
    _,services=backend.load_tag_save_authority(live.path,o.request.authorities,prepared_database=live,rule_pair_admission=live.rule_pair_admission)
    for name,value in services.items():setattr(p,'_'+name,value)
    p._loading_tag_editor=True;p.current_tag_id='';p._tag_ordering_reviewed=False;p._tag_ordering_edited=False
    p.tag_name.setText('Fresh Learning Source Tag');p.tag_notes.setPlainText('Synthetic created-form notes')
    for editor in (p.tag_aliases,p.tag_parent,p.tag_implies):editor.set_values(())
    p.tag_category.clear();p.tag_category.addItem('Created Canonical','created_category')
    p._tag_relationship_dirty_fields.clear();p._loading_tag_editor=False;p._tag_save_pending=True
    p.order_workspace=None;p.downstream_updates=None
    scopes=[];classifications=[];rows=[];returns=[];refreshes=[]
    p._changed=lambda *a,**kw:scopes.append(kw)
    p.downstream_change_classified=NS(emit=classifications.append)
    p.content_sensitivity_changed=NS(emit=lambda value:None)
    reader=QWidget(o.root) if source_return else None
    if reader is not None:reader.prepare_system_knowledge_refresh=lambda palette,saved:refreshes.append((palette,saved))
    p._active_tag_source_editor=reader
    namespace=p._prepare_tag_save.__func__.__globals__
    namespace.update(OrderImpact=OrderImpact,OrganizationProfile=OrganizationProfile,classify_system_knowledge_change=classify_system_knowledge_change,KnowledgePage=type(p),isValid=isValid,QSignalBlocker=QSignalBlocker,QItemSelectionModel=QItemSelectionModel,
        active_automation_engine=lambda tags:NS(is_evidence_rejected=lambda name:False))
    tree=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_save_tag','_record_downstream_classification'):
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        ns=namespace if name=='_save_tag' else {'DownstreamChangeClassification':DownstreamChangeClassification}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-created-form-method','exec'),ns)
        if name=='_save_tag':p._save_tag=MethodType(ns[name],p)
        else:setattr(type(p),name,ns[name])
    from core import ORDER_GROUP_LABELS,effective_tag_sensitivity
    from core.category_registry import exact_category_anchor_ids
    from qt_app.components import IncrementalResultRow
    from qt_app.confidence import STATUS_COLORS
    from qt_app.theme import apply_theme
    row_namespace=dict(ORDER_GROUP_LABELS=ORDER_GROUP_LABELS,effective_tag_sensitivity=effective_tag_sensitivity,
        exact_category_anchor_ids=exact_category_anchor_ids,IncrementalResultRow=IncrementalResultRow,STATUS_COLORS=STATUS_COLORS,QSignalBlocker=QSignalBlocker)
    for name in ('_update_selected_tag_row','_category_path_label','_category_exists','_tag_search_text','_tag_matches_filters','_tag_result_row','_tag_names','_set_tag_editor_creation_mode'):
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-created-row-mode','exec'),row_namespace)
        value=row_namespace[name]
        if name=='_tag_matches_filters':setattr(type(p),name,value)
        else:setattr(p,name,MethodType(value,p))
    apply_theme(o.scope.app,theme)
    p._set_tag_editor_creation_mode(True)
    resets=[];p.tag_model.modelReset.connect(lambda:resets.append(True))
    original_start=p._start_tag_record_save
    def start(request,verified,**kw):
        o.request=request
        return original_start(request,verified,**kw)
    p._start_tag_record_save=start
    try:
        capture(o.root,theme+'-tag-created-row','00_create_ready')
        p.tag_create_button.click()
        assert p._tag_save_task is not None
        assert o.request.record.created and o.request.prepare_live_delta
        assert o.request.prepare_palette==source_return
        assert live.tags==before and live._loaded_bytes==expected_bytes and not returns
        task=o.pool.tasks[0];task.run();_finish_tag_save(p)
        assert p._tag_save_outcome is True and not p._tag_save_pending
        assert not returns
        record=live.tags[p.current_tag_id]
        assert record.display=='Fresh Learning Source Tag' and record.notes=='Synthetic created-form notes'
        assert record.ordering.group=='scene' and record.ordering.priority==217
        assert all(live.tags[key] is value for key,value in before.items())
        assert len(classifications)==1 and classifications[0].change_kind=='tag_created'
        assert scopes[0]['dependency_kind']=='tag_identity'
        assert not refreshes and not resets
        selected=p.selected_tag_ids()
        assert selected==[record.id] or selected==(record.id,)
        assert p.tag_model.stable_id(p.tag_list.currentIndex())==record.id
        assert p.tag_model.index_for_id(record.id).isValid()
        assert p.tag_editor_tabs.tabBar().isVisible() and not p.tag_create_button.isVisible()
        assert 'Scene' in p.tag_order_summary.text()
        capture(o.root,theme+'-tag-created-row','01_saved_created_row')
        if source_return:assert refreshes[0][0] is not None and refreshes[0][1]==o.request.record.path.read_bytes()
        assert p.tag_save_status.text().startswith('SDXL Tag created.')
        saved=json.loads(o.request.record.path.read_bytes())
        assert any(r['id']==record.id for r in saved['tags']) and saved['future_tag_root']
        task.signals.complete.emit(o.backend_results[0])
        assert not returns and len(classifications)==1 and len(o.finishes)==1
    finally:
        p._active_tag_source_editor=None
        if reader is not None:reader.close()
