"""Original source return into actual ImageDataEditor; fresh synthetic data only."""
import ast,json
from types import MethodType,SimpleNamespace as NS
from pathlib import Path
import pytest
from PySide6.QtCore import QSignalBlocker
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
def test_original_saved_tag_returns_to_pending_image_editor(created_chain,theme,guided_source_font,tmp_path,monkeypatch):
    source_return=True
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
    p._update_selected_tag_row=lambda record,**kw:rows.append((record.id,kw))
    p._set_tag_editor_creation_mode=lambda value:None  # Explicit presentation observer.
    reader=make_source_editor(o,tmp_path,monkeypatch,theme)
    p._active_tag_source_editor=reader
    namespace=p._prepare_tag_save.__func__.__globals__
    namespace.update(OrderImpact=OrderImpact,OrganizationProfile=OrganizationProfile,classify_system_knowledge_change=classify_system_knowledge_change,KnowledgePage=type(p),isValid=isValid,
        active_automation_engine=lambda tags:NS(is_evidence_rejected=lambda name:False))
    tree=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ('_save_tag','_record_downstream_classification'):
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        ns=namespace if name=='_save_tag' else {'DownstreamChangeClassification':DownstreamChangeClassification}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'original-created-form-method','exec'),ns)
        if name=='_save_tag':p._save_tag=MethodType(ns[name],p)
        else:setattr(type(p),name,ns[name])
    original_start=p._start_tag_record_save
    def start(request,verified,**kw):
        o.request=request
        return original_start(request,verified,**kw)
    p._start_tag_record_save=start
    try:
        def accept(record):
            returns.append(record)
            assert reader.complete_system_tag_creation(record.id)
        assert p.save_tag(on_saved=accept)
        assert o.request.record.created and o.request.prepare_live_delta
        assert o.request.prepare_palette==source_return
        assert live.tags==before and live._loaded_bytes==expected_bytes and not returns
        task=o.pool.tasks[0];task.run();_finish_tag_save(p)
        assert p._tag_save_outcome is True and not p._tag_save_pending
        assert len(returns)==1 and returns[0] is live.tags[p.current_tag_id]
        record=returns[0]
        assert record.display=='Fresh Learning Source Tag' and record.notes=='Synthetic created-form notes'
        assert record.ordering.group=='scene' and record.ordering.priority==217
        assert all(live.tags[key] is value for key,value in before.items())
        assert len(classifications)==1 and classifications[0].change_kind=='tag_created'
        assert scopes[0]['dependency_kind']=='tag_identity'
        assert not rows
        assert reader._prepared_system_knowledge_refresh is None
        assert record.display in reader.current_tags
        assert 'fresh learning source tag' in reader.tag_palette._known_keys
        assert reader.prose.toPlainText()=='Retain this unsaved synthetic description.'
        assert reader.record.annotation.to_dict()==reader._source_annotation_before
        assert reader.record.image_path.read_bytes()==reader._source_image_before
        assert not reader.record.sidecar_path.exists() and not reader._source_save_calls
        assert len(reader._source_refresh_calls)==1
        reader.resize(1600,900);reader.show();o.scope.app.processEvents()
        capture(reader,theme+'-tag-source-return','01_pending_image_editor')
        assert p.tag_save_status.text().startswith('SDXL Tag created.')
        saved=json.loads(o.request.record.path.read_bytes())
        assert any(r['id']==record.id for r in saved['tags']) and saved['future_tag_root']
        task.signals.complete.emit(o.backend_results[0])
        assert len(returns)==1 and len(classifications)==1 and len(o.finishes)==1
    finally:
        p._active_tag_source_editor=None
        if reader is not None:
            from PySide6.QtWidgets import QDialog
            QDialog.done(reader,QDialog.Rejected);reader.deleteLater();o.scope.app.processEvents()


def make_source_editor(o,tmp_path,monkeypatch,theme):
    from core import ImageRecord,CharacterDatabase,AutomationEngine,RelatedTagSuggestionService
    from core.tag_palette_index import prepare_tag_palette_index
    from qt_app import image_data_editor as module
    from qt_app.theme import apply_theme
    from PySide6.QtGui import QImage
    from unittest.mock import Mock
    apply_theme(o.scope.app,theme)
    fresh=tmp_path/'explicit-image-source';fresh.mkdir()
    image=fresh/'synthetic.png';preview=QImage(16,16,QImage.Format_RGB32);preview.fill(0xff446688);assert preview.save(str(image))
    record=ImageRecord(image);record.annotation.sdxl_tags=['Untouched Tag']
    characters=CharacterDatabase(fresh/'characters',recover_interrupted=False)
    engine=AutomationEngine({},knowledge=o.live)
    monkeypatch.setattr(module,'active_automation_engine',lambda knowledge:AutomationEngine({},knowledge=knowledge))
    # Constructor startup recovery is outside this source-return criterion.
    monkeypatch.setattr(module.ImageRecordRecoveryService,'recover_pending',lambda *a,**kw:False)
    categories=o.live._categories
    related=RelatedTagSuggestionService(o.live,categories,characters)
    context=module.PreparedImageDataEditorContext(categories,engine,related,prepare_tag_palette_index(o.live,categories))
    editor=module.ImageDataEditor(record,knowledge=o.live,characters=characters,allow_ai=False,prepared_context=context,preview_image=preview)
    editor.prose.setPlainText('Retain this unsaved synthetic description.')
    editor._source_annotation_before=record.annotation.to_dict();editor._source_image_before=image.read_bytes();editor._source_save_calls=[]
    def forbid(*a,**kw):editor._source_save_calls.append(True);pytest.fail('Image record save excluded during reusable Tag return')
    monkeypatch.setattr(record,'save',forbid)
    monkeypatch.setattr(editor.tag_palette,'_rebuild_knowledge_index',Mock(side_effect=AssertionError('Consume original worker-prepared palette')))
    editor._source_refresh_calls=[];refresh=editor.refresh_system_knowledge
    def actual_refresh():editor._source_refresh_calls.append(True);return refresh()
    monkeypatch.setattr(editor,'refresh_system_knowledge',actual_refresh)
    return editor
