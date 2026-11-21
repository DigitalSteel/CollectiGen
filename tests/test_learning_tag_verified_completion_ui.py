"""Original verified completion with synthetic adopted records; no real writer."""
import ast,copy,json
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from shiboken6 import isValid
from test_learning_tag_task_delivery_ui import delivery,start
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel
from test_learning_tag_details_factory_ui import Reading
from test_learning_focused_help_ui import capture
from test_learning_guided_review_completion_ui import guided_source_font

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def completed(delivery,tmp_path,request):
    from core import OrderImpact,OrganizationProfile,DownstreamChangeClassification,classify_system_knowledge_change
    from core.tag_database import TagRecord
    from core.tag_record_save import TagSaveImpact
    o=delivery;p=o.p;kind=getattr(request,'param','notes')
    store=p.tags;old_map=store.tags;old_bytes=store._loaded_bytes
    o.returns=[];o.classifications=[];o.changed_scopes=[];o.sensitivity_events=[];o.row_updates=[]
    p.order_workspace=None;p.downstream_updates=None
    p.downstream_change_classified=NS(emit=lambda value:o.classifications.append(value))
    p.content_sensitivity_changed=NS(emit=lambda value:o.sensitivity_events.append(value))
    p._changed=lambda *a,**kw:o.changed_scopes.append(kw)
    p._update_selected_tag_row=lambda record,**kw:o.row_updates.append((record.id,record.notes))
    t=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes());owner=next(n for n in t.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage');node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_record_downstream_classification')
    ns={'DownstreamChangeClassification':DownstreamChangeClassification}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-downstream-publication','exec'),ns)
    setattr(type(p),'_record_downstream_classification',ns['_record_downstream_classification'])
    p._prepare_tag_save.__func__.__globals__.update(OrderImpact=OrderImpact,OrganizationProfile=OrganizationProfile,
        classify_system_knowledge_change=classify_system_knowledge_change,KnowledgePage=type(p),isValid=isValid)
    if kind=='rating':
        p.tag_notes.setPlainText(o.a.notes)
        p.tag_sensitivity.setCurrentIndex(p.tag_sensitivity.findData('sensitive'))
    else:p.tag_notes.setPlainText('Synthetic completed notes')
    captured=[];original_start=p._start_tag_record_save
    p._start_tag_record_save=lambda req,verified,**kw:captured.append((req,verified)) or True
    assert p._prepare_tag_save(auto=True,on_saved=lambda record:o.returns.append(record))
    p._start_tag_record_save=original_start
    o.request,o.complete=captured[0]
    payload=json.loads(o.request.record.record_json)
    new_map=dict(old_map);new_map[payload['id']]=TagRecord.from_dict(payload)
    saved_bytes=json.dumps({'synthetic_verified_result':True,'record':payload}).encode()
    relationship_bytes=b'{"synthetic_verified_relationships":true}'
    owned=[]
    for path,raw in [(o.request.record.path,saved_bytes),(o.request.authorities.relationship_user,relationship_bytes)]:
        assert path.resolve().is_relative_to(tmp_path.resolve()) and not path.exists()
        path.write_bytes(raw);owned.append(path)
    o.result=NS(database=NS(_loaded_bytes=saved_bytes,tags=new_map),services=NS(synthetic=True),relationship_bytes=relationship_bytes,
        record_id='a',impact=TagSaveImpact(),record_change=NS(synthetic_rebase=True))
    def adapter(incoming):
        assert incoming is o.request;o.worker_calls.append(incoming);return o.result
    o.namespace['save_tag_details']=adapter
    def adopt(database,services):
        assert database is o.result.database and services is o.result.services
        o.adoptions.append((database,services));store.tags=database.tags;store._loaded_bytes=database._loaded_bytes
    p._adopt_tag_save_authority=adopt
    o.kind=kind;o.original_map=old_map
    try:yield o
    finally:
        # Fixture reference cleanup, not an application reset/rollback claim.
        store.tags=old_map;store._loaded_bytes=old_bytes
        for path in owned:
            assert path.resolve().is_relative_to(tmp_path.resolve())
            path.unlink()


@pytest.mark.parametrize('completed',['notes','rating'],indirect=True)
def test_verified_completion_publishes_correct_scope_and_adopted_record_once(completed):
    o=completed;p=o.p
    assert start(o) and not o.returns
    task=o.pool.tasks[0];task.run()
    assert p._tag_save_outcome is True and not p._tag_save_pending
    assert o.returns==[p.tags.tags['a']] and o.returns[0] is not o.a
    assert o.returns[0].to_dict()['future_record_field']==o.before['a']['future_record_field']
    assert o.returns[0].provenance==o.a.provenance
    assert len(o.classifications)==1
    actual_kind=o.classifications[0].change_kind
    expected_kind='tag_details' if o.kind=='notes' else 'content_sensitivity_only'
    assert actual_kind==expected_kind
    assert p._last_downstream_classification is o.classifications[0] and o.classifications[0].affected_tag_ids==('a',)
    assert p._pending_tag_workspace_rebase==(p.category_workspace.session,o.result.record_change,o.result.database._loaded_bytes)
    if o.kind=='notes':assert o.changed_scopes[0]['dependency_kind']=='tag_policy' and o.returns[0].notes=='Synthetic completed notes'
    else:assert not o.changed_scopes and o.sensitivity_events
    task.signals.complete.emit(o.result);assert len(o.returns)==1 and len(o.classifications)==1 and len(o.finishes)==1


def test_late_independent_reading_keeps_admitted_completion_without_closing_reader(completed):
    o=completed;assert start(o);r=Reading(o.root)
    o.pool.tasks[0].run()
    assert len(o.returns)==1 and o.p._tag_save_outcome is True and r.isVisible()
    actual_kind=o.classifications[0].change_kind
    assert actual_kind=='tag_details'
    r.refuse=False;r.close()


def test_consumer_failure_preserves_adopted_known_result_without_writer_retry(completed):
    o=completed
    def fail(*a,**kw):raise RuntimeError('Synthetic consumer refresh unavailable')
    o.p._changed=fail
    assert start(o);o.pool.tasks[0].run()
    assert o.p._tag_save_outcome is True and not o.p._tag_save_pending
    assert o.p.tags.tags['a'].notes=='Synthetic completed notes' and not o.returns
    assert 'saved' in o.p.tag_save_status.text().lower() and 'attention' in o.p.tag_save_status.text().lower()
    assert len(o.pool.tasks)==1 and len(o.finishes)==1


@pytest.mark.parametrize('theme',['light','dark'])
def test_original_completed_source_feedback_uses_adopted_scope(completed,guided_source_font,theme):
    from qt_app.theme import apply_theme
    o=completed;apply_theme(o.scope.app,theme)
    assert start(o);o.pool.tasks[0].run()
    assert len(o.returns)==1
    actual_kind=o.classifications[0].change_kind
    assert actual_kind=='tag_details'
    assert o.p.tags.tags['a'].notes=='Synthetic completed notes'
    capture(o.root,theme+'-tag-verified-completion','01_adopted_synthetic_result')
