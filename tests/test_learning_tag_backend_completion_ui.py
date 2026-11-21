"""Original backend through original completion, on fresh synthetic files only."""
import ast,json,copy
from dataclasses import replace
from pathlib import Path
from types import MethodType
import pytest
from core.tag_record_save import save_tag_details as real_details,save_tag_record as real_record,tag_save_authority_is_current as real_current
from core.automation_rule_conversion import RulePairAdmission
from test_tag_record_save import _details_authorities
from test_learning_tag_verified_completion_ui import completed
from test_learning_tag_task_delivery_ui import delivery,start
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def backend_chain(completed,tmp_path,monkeypatch):
    from core import tag_record_save as backend
    o=completed;p=o.p;fresh=tmp_path/'explicit-backend';fresh.mkdir()
    authorities=_details_authorities(fresh)
    path=fresh/'user'/'tags.json';assert not path.exists()
    payload=json.loads(o.request.record.expected_bytes)
    original=(json.dumps(payload,ensure_ascii=False)+'\n').encode();path.write_bytes(original)
    request=replace(o.request,record=replace(o.request.record,path=path,expected_bytes=original,rule_pair_admission=RulePairAdmission(path.parent)),authorities=authorities)
    o.receipts=[]
    def record_save(incoming):
        value=real_record(incoming);o.receipts.append(value);return value
    monkeypatch.setattr(backend,'save_tag_record',record_save)
    monkeypatch.setattr(backend,'save_tag_details',real_details)
    o.request=request;o.original_bytes=original;o.original_payload=copy.deepcopy(payload);o.backend_results=[]
    originals=[(obj,dict(obj.__dict__)) for obj in (p.tags,p.categories,p.foundation)]
    old_adopter=p._adopt_tag_save_authority
    source=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_adopt_tag_save_authority');namespace={}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'original-inline-adoption','exec'),namespace)
    p._adopt_tag_save_authority=MethodType(namespace[node.name],p)
    def save(incoming):
        assert incoming is request and incoming.record.path.resolve().is_relative_to(fresh.resolve())
        value=real_details(incoming);o.backend_results.append(value);return value
    o.namespace['save_tag_details']=save
    monkeypatch.setattr(backend,'tag_save_authority_is_current',real_current)
    try:yield o
    finally:
        # Test-owned reference cleanup only; no application reset or recovery.
        for obj,values in originals:obj.__dict__.clear();obj.__dict__.update(values)
        p._adopt_tag_save_authority=old_adopter


@pytest.mark.parametrize('completed',['notes','rating'],indirect=True)
def test_original_backend_readback_backup_adoption_and_completion(backend_chain):
    o=backend_chain;p=o.p;live=p.tags
    assert start(o);task=o.pool.tasks[0];task.run()
    assert p._tag_save_outcome is True and len(o.backend_results)==1
    result=o.backend_results[0];saved=o.request.record.path.read_bytes()
    assert result.database._loaded_bytes==saved and real_current(result.database,result.services)
    assert len(o.receipts)==1
    backup=o.receipts[0].backup_path
    assert backup.resolve().is_relative_to(o.request.record.path.parent.resolve())
    assert (backup/('0_'+o.request.record.path.name)).read_bytes()==o.original_bytes
    manifest=json.loads((backup/'recovery.json').read_bytes())
    assert manifest['status']=='complete'
    payload=json.loads(saved)
    assert payload['future_envelope']==o.original_payload['future_envelope']
    untouched=lambda data:next(r for r in data['tags'] if r['id']=='b')
    assert untouched(payload)==untouched(o.original_payload)
    assert p.tags is live and p.tags.tags['a'] is o.returns[0]
    assert o.returns[0].to_dict()['future_record_field']==o.before['a']['future_record_field']
    expected='tag_details' if o.kind=='notes' else 'content_sensitivity_only'
    assert o.classifications[0].change_kind==expected
    task.signals.complete.emit(result)
    assert len(o.returns)==1 and len(o.classifications)==1 and len(o.finishes)==1


def test_original_backend_stale_source_refuses_before_write_or_backup(backend_chain):
    o=backend_chain;path=o.request.authorities.category_user
    path.write_bytes(path.read_bytes()+b' ')
    before=set(o.request.record.path.parent.iterdir())
    with pytest.raises(RuntimeError,match='sources changed'):real_details(o.request)
    assert o.request.record.path.read_bytes()==o.original_bytes
    # Stock admission retains its lock file even after refusing stale input.
    # That is not a Tag backup or a data mutation; do not remove the lock.
    assert set(o.request.record.path.parent.iterdir())-before=={o.request.record.path.parent/'.knowledge-write.lock'}
    assert not (o.request.record.path.parent/'backups').exists()
    assert not o.backend_results and not o.returns and not o.pool.tasks
