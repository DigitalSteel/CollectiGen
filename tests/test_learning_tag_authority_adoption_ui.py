"""Exact original authority adoption through controlled completion; no actual writer."""
import ast
from pathlib import Path
from types import MethodType,SimpleNamespace as NS
import pytest
from test_learning_tag_verified_completion_ui import completed
from test_learning_tag_task_delivery_ui import delivery,start
from test_learning_tag_request_preparation_ui import prepared
from test_learning_original_tag_record_ui import records
from test_learning_original_tag_panel_ui import original_panel

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('incoming_revision',[1,12])
@pytest.mark.parametrize('optional_services',[False,True])
def test_original_authority_adoption_keeps_live_identity_and_binds_completion_once(completed,incoming_revision,optional_services):
    o=completed;p=o.p;live=p.tags;categories=p.categories;foundation=p.foundation
    originals=[(obj,dict(obj.__dict__)) for obj in (live,categories,foundation)]
    original_adopter=p._adopt_tag_save_authority
    source=ast.parse((ROOT/'qt_app/knowledge_page.py').read_bytes())
    owner=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='KnowledgePage')
    node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name=='_adopt_tag_save_authority')
    namespace={}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'exact-original-inline-authority-adoption','exec'),namespace)
    p._adopt_tag_save_authority=MethodType(namespace[node.name],p)
    live._relationship_signature_revision=7
    database=o.result.database
    database.__dict__.update({**live.__dict__,'tags':database.tags,'_loaded_bytes':database._loaded_bytes,
        '_relationship_signature_revision':incoming_revision,'_categories':NS(**categories.__dict__)})
    database._categories.synthetic_adopted_category=True
    snapshot=NS(**foundation.__dict__);snapshot.synthetic_adopted_foundation=True
    workspace=NS(tags=database)
    def service():return NS(tags=database,workspace=workspace,categories=database._categories,foundation=snapshot)
    services={'foundation_snapshot':snapshot,'relationship_workspace':workspace,
        'tag_alias_service':service() if optional_services else None,
        'tag_semantic_service':service() if optional_services else None}
    o.result.services=services
    p._tag_view_cache=object()
    try:
        assert start(o);task=o.pool.tasks[0];task.run()
        assert p._tag_save_outcome is True and not p._tag_save_pending
        assert p.tags is live and p.categories is categories and p.foundation is foundation
        assert categories.synthetic_adopted_category and foundation.synthetic_adopted_foundation
        assert live._categories is categories and database._categories is categories
        assert live.tags is database.tags and live._loaded_bytes is database._loaded_bytes
        assert live._relationship_signature_revision==max(7,incoming_revision)+1
        assert workspace.tags is live and live._app_relationship_workspace is workspace
        for name in ('tag_alias_service','tag_semantic_service'):
            value=services[name]
            assert getattr(p,'_'+name) is value and getattr(live,'_app_'+name) is value
            if value is not None:
                assert value.tags is live and value.workspace.tags is live
                assert value.categories is categories and value.foundation is foundation
        assert p._tag_view_cache is None
        assert len(o.returns)==1 and o.returns[0] is live.tags['a']
        assert o.returns[0].to_dict()['future_record_field']==o.before['a']['future_record_field']
        revision=live._relationship_signature_revision
        task.signals.complete.emit(o.result)
        assert live._relationship_signature_revision==revision
        assert len(o.returns)==1 and len(o.classifications)==1 and len(o.finishes)==1
    finally:
        # Restore test-owned in-memory objects before inherited fixture teardown.
        # This is not an application reset, rollback or recovery qualification.
        for obj,values in originals:obj.__dict__.clear();obj.__dict__.update(values)
        p._adopt_tag_save_authority=original_adopter
