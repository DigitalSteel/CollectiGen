"""Exact original save preparation, immutable request, no writer/result execution."""
import ast,copy,json
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from PySide6.QtCore import QSignalBlocker
from PySide6.QtTest import QTest
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def prepared(records,tmp_path,monkeypatch):
    from core import TagCollection,default_order_group,effective_tag_sensitivity
    from core.tag_collection import normalize_tag
    from core.tag_database import TagDatabase
    from core.knowledge_relationships import SPECIFICITY,ENTAILMENT
    from core import tag_record_save as backend
    from core.tag_record_save import TagDetailsSaveRequest,TagRecordSaveRequest,TagSaveAuthorities,TagSaveImpact,TagSaveImpactRequest
    o=records;p=o.p
    def forbidden(*args,**kwargs):pytest.fail('Unexpected actual writer, recovery, creation or automation execution')
    monkeypatch.setattr(backend,'save_tag_details',forbidden)
    monkeypatch.setattr(backend,'save_tag_record',forbidden)
    namespace=dict(locals());namespace.update(__package__='qt_app',__name__='qt_app._request_preparation_test',copy=copy,json=json,_csv=lambda value:[v.strip() for v in value.replace('\n',',').split(',') if v.strip()],active_automation_engine=forbidden,ConfirmedTagIdentityService=forbidden,review_removed_identities=forbidden)
    tree=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    for name in ['_prepare_tag_save','_tag_save_problem']:
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-save-preparation','exec'),namespace)
        setattr(p,name,MethodType(namespace[name],p))
    p.tags.path=tmp_path/'synthetic-tags.json'
    p.tags._loaded_bytes=json.dumps({'schema_version':2,'tags':[r.to_dict() for r in p.tags.tags.values()],'future_envelope':{'retained':True}},ensure_ascii=False).encode()
    p.tags.rule_pair_admission=None
    for name in ['_alias_authority_enabled','_modifier_composition_authority_enabled','_allowed_dimension_authority_enabled','_scoped_constraint_authority_enabled','_semantic_authority_enabled']:setattr(p.tags,name,False)
    p.tags._record_payload=MethodType(TagDatabase._record_payload,p.tags)
    p.tags.conflicting_name=lambda values,exclude_id=None:None
    p.tags._app_relationship_workspace=None
    p._tag_aliases=lambda record:tuple(record.aliases)
    p._selected_category_id=lambda:p.tag_category.currentData()
    paths=[tmp_path/name for name in ['category-default.json','category-user.json','modifiers.json','concepts.json','relationships-default.json','relationships-user.json']]
    p.categories.default_path,p.categories.user_path=paths[:2]
    p.categories._loaded_source_fingerprints={path:None for path in paths[:2]}
    p.foundation=NS(modifiers_path=paths[2],concepts_path=paths[3],_loaded_source_fingerprints={path:None for path in paths[2:4]})
    p._relationship_workspace=NS(default_store=NS(path=paths[4],_loaded_bytes=b'{"synthetic":"default"}'),user_store=NS(path=paths[5],_loaded_bytes=b'{"synthetic":"user"}'))
    p.state=NS(dataset=NS(index=None));p._active_tag_source_editor=None
    admissions=[]
    def admit(request,verified,*,auto):
        assert isinstance(request,TagDetailsSaveRequest)
        admissions.append((request,verified,auto));p._tag_save_task=object();return True
    p._start_tag_record_save=admit
    o.admissions=admissions;o.authority_paths=paths;o.expected_bytes=p.tags._loaded_bytes
    o.payload_projector=p.tags._record_payload
    p.tag_notes.setPlainText('Synthetic request notes')
    assert p._tag_save_pending
    yield o
    assert not p.tags.path.exists()  # Actual writer never executed.


def test_original_preparation_binds_immutable_request_and_preserves_raw_record(prepared):
    from core.tag_record_save import TagSaveAuthorities
    o=prepared;p=o.p
    assert p._prepare_tag_save(auto=True) and len(o.admissions)==1
    request,callback,auto=o.admissions[0];payload=json.loads(request.record.record_json)
    assert payload['id']=='a' and payload['notes']=='Synthetic request notes'
    assert payload['future_record_field']==o.before['a']['future_record_field']
    assert payload['provenance']==o.before['a']['provenance']
    assert request.record.path==p.tags.path and request.record.expected_bytes is o.expected_bytes
    assert request.mode=='record' and request.record.created is False
    assert request.authorities==TagSaveAuthorities(*o.authority_paths,
        b'{"synthetic":"default"}',b'{"synthetic":"user"}',
        tuple((path,None) for path in o.authority_paths[:4]))
    assert request.prepare_palette is False and request.impact is None and request.prepare_live_delta is False
    assert callable(callback)
    with pytest.raises(FrozenInstanceError):request.mode='aliases'
    frozen=request.record.record_json;p.tag_notes.setPlainText('Later local edit')
    assert request.record.record_json==frozen and o.a.to_dict()==o.before['a']


@pytest.mark.parametrize('blocker',['reading','active-task','empty-name','empty-category','workspace','collision'])
def test_original_preparation_refuses_missing_or_held_authority_without_submission(prepared,blocker):
    o=prepared;p=o.p;r=None
    if blocker=='reading':r=Reading(o.root)
    elif blocker=='active-task':p._tag_save_task=object()
    elif blocker=='empty-name':p.tag_name.clear()
    elif blocker=='empty-category':p._selected_category_id=lambda:''
    elif blocker=='workspace':p._relationship_workspace=None
    else:
        p.tag_name.setText(o.b.display);p.tags.conflicting_name=lambda *a,**k:o.b
    assert not p._prepare_tag_save(auto=True) and not o.admissions
    assert o.a.to_dict()==o.before['a']
    if r is not None:
        r.refuse=False;r.close();QTest.qWait(60);assert not o.admissions


def test_final_field_drift_refuses_assembled_request_and_keeps_new_local_text(prepared):
    o=prepared;p=o.p
    def drift(record):
        payload=o.payload_projector(record)
        p.tag_notes.setPlainText('Changed while request was assembled')
        return payload
    p.tags._record_payload=drift
    assert not p._prepare_tag_save(auto=True) and not o.admissions
    assert p.tag_notes.toPlainText()=='Changed while request was assembled'
    assert o.a.to_dict()==o.before['a']
