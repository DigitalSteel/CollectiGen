"""Original created-result task branch; fresh synthetic authority, no native pool."""
import ast,json
from dataclasses import replace
from pathlib import Path
from types import MethodType
import pytest
from core.tag_record_save import save_tag_details as real_details,save_tag_record as real_record,prepare_created_tag_adoption_steps as real_steps,prepare_created_tag_adoption as real_adopt,TagCreatedSaveDelta
from core.automation_rule_conversion import RulePairAdmission
from test_tag_created_adoption import _fixture,CREATED_ID
from test_tag_creation_performance import _finish_tag_save
from test_learning_tag_task_delivery_ui import delivery,start
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def created_chain(delivery,tmp_path,monkeypatch):
    from core import tag_record_save as backend
    o=delivery;p=o.p
    live,services,request,created=_fixture(tmp_path/'explicit-created')
    admission=RulePairAdmission(request.record.path.parent);live.rule_pair_admission=admission
    request=replace(request,record=replace(request.record,rule_pair_admission=admission))
    old=(p.tags,p.categories,p.foundation,p._adopt_tag_save_authority)
    p.tags=live;p.categories=live._categories;p.foundation=services['foundation_snapshot']
    original_bytes=live._loaded_bytes;unchanged=dict(live.tags);o.request=request;o.live=live;o.created=created;o.unchanged=unchanged;o.original_bytes=original_bytes;o.backend_results=[]
    monkeypatch.setattr(backend,'save_tag_record',real_record)
    monkeypatch.setattr(backend,'prepare_created_tag_adoption_steps',real_steps)
    source=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_adopt_tag_save_authority');namespace={}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'original-inline-adoption','exec'),namespace)
    p._adopt_tag_save_authority=MethodType(namespace[node.name],p)
    def save(incoming):
        assert incoming is o.request and incoming.record.path.resolve().is_relative_to(tmp_path.resolve())
        value=real_details(incoming);o.backend_results.append(value);return value
    o.namespace['save_tag_details']=save
    try:yield o
    finally:
        p.tags,p.categories,p.foundation,p._adopt_tag_save_authority=old


@pytest.mark.parametrize('palette',[False,True])
def test_original_created_task_adopts_incremental_receipt_once(created_chain,palette):
    o=created_chain;p=o.p;o.request=replace(o.request,prepare_palette=palette)
    before=o.live.tags;revision=o.live._relationship_signature_revision
    assert start(o);task=o.pool.tasks[0]
    delta=task.operation()
    assert isinstance(delta,TagCreatedSaveDelta) and CREATED_ID not in o.live.tags
    assert o.live.tags is before and o.live._loaded_bytes==o.original_bytes
    task.signals.complete.emit(delta);_finish_tag_save(p)
    assert p._tag_save_outcome is True and not p._tag_save_pending and p.isEnabled()
    assert p.tags is o.live and CREATED_ID in o.live.tags
    assert all(o.live.tags[key] is value for key,value in o.unchanged.items())
    assert o.live._relationship_signature_revision>revision
    assert len(o.completions)==1 and len(o.finishes)==1 and len(o.backend_results)==1
    result=o.completions[0]
    assert (result.palette_index is not None)==palette
    assert result.database._loaded_bytes==o.request.record.path.read_bytes()
    record=o.live.tags[CREATED_ID]
    assert record.to_dict()['future_record']==o.created['future_record']
    assert record.provenance==o.created['provenance']
    assert record.ordering.group=='scene' and record.ordering.priority==217
    backups=list((o.request.record.path.parent/'backups'/'tag-autosave').glob('*/0_tags.json'))
    assert len(backups)==1 and backups[0].read_bytes()==o.original_bytes
    assert json.loads((backups[0].parent/'recovery.json').read_bytes())['status']=='complete'
    task.signals.complete.emit(delta)
    assert len(o.completions)==1 and len(o.finishes)==1 and len(o.pool.tasks)==1


def test_created_receipt_refuses_newer_live_revision_without_replaying_writer(created_chain):
    o=created_chain;records=o.live.tags;revision=o.live._relationship_signature_revision
    delta=o.namespace['save_tag_details'](o.request)
    saved=o.request.record.path.read_bytes();o.live._relationship_signature_revision+=1
    with pytest.raises(RuntimeError,match='snapshot changed'):
        real_adopt(o.live,o.request,delta,expected_records=records,expected_revision=revision)
    assert o.live.tags is records and CREATED_ID not in o.live.tags
    assert o.request.record.path.read_bytes()==saved and len(o.backend_results)==1
    assert not o.pool.tasks and not o.completions
