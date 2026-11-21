"""Production batch dispatch with fake nested writers/admissions;no catalog I/O."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import core.relationship_batch as m


OPERATIONS=(m.SET_BROADER_TAG,m.ADD_ALSO_MEANS,m.REMOVE_ALSO_MEANS,m.SET_REUSABLE_VALUE_SCOPE,
            m.REMOVE_REUSABLE_COLLECTION,m.RESET_REUSABLE_POLICY,m.CREATE_CONTRARY_SET)


@pytest.fixture
def producer(monkeypatch):
    def make(operation=m.SET_BROADER_TAG,mode='success',*,prior=None):
        events=[];writes=[];receipts=[];depth=[0]
        errors={name:RuntimeError('Synthetic '+name+' failure') for name in ('enter','writer','reload','exit')}
        @contextmanager
        def admission(*args):
            events.append('enter')
            if mode=='enter':raise errors['enter']
            depth[0]+=1
            try:yield
            finally:
                depth[0]-=1;events.append('exit')
                if mode in ('exit','reload+exit','writer+exit'):raise errors['exit']
        native=NS(tag_ids=('tag-one',),manifest_path=Path('D:/Synthetic/relationship-manifest.json'))
        def writer(name,*,manifest=False):
            def write(*args,**kwargs):
                assert depth[0]==1;events.append('write');writes.append((name,args,kwargs))
                if mode in ('writer','writer+exit'):raise errors['writer']
                return native.manifest_path if manifest else native
            return write
        service=object.__new__(m.RelationshipBatchService);service.tags=object()
        service.semantic=NS(_admission=admission,apply=writer('semantic.apply'))
        service.allowed=NS(_admission=admission,apply=writer('allowed.apply'),restore=writer('allowed.restore'))
        relationship=NS(id='relationship-one')
        service.workspace=NS(_admission=admission,save_override=writer('workspace.save',manifest=True),
            reset_override=writer('workspace.reset',manifest=True),effective=(relationship,))
        monkeypatch.setattr(m,'relationship_fingerprint',lambda value:'synthetic-current-fingerprint')
        def reload():
            assert depth[0]==1;events.append('reload')
            if mode in ('reload','reload+exit'):raise errors['reload']
        service._reload_services=reload
        # Observe the real private production branch's returned DTO,without
        # intercepting its nested writer return or pretending to write files.
        for name in ('_apply_admitted','_undo_admitted'):
            original=getattr(service,name)
            def capture(*args,_original=original,**kwargs):
                value=_original(*args,**kwargs);receipts.append(value);events.append('receipt');return value
            monkeypatch.setattr(service,name,capture)
        if operation in (m.SET_BROADER_TAG,m.ADD_ALSO_MEANS,m.REMOVE_ALSO_MEANS):
            payload=('synthetic-forward','synthetic-inverse');undo_payload='synthetic-inverse'
        elif operation==m.CREATE_CONTRARY_SET:
            payload=(relationship,None,prior);undo_payload=(relationship.id,prior)
        else:payload='synthetic-policy';undo_payload=native
        rows=(m.RelationshipBatchRow('tag-one','Synthetic Tag','Before','After'),)
        plan=m.RelationshipBatchPlan(operation,'Synthetic relationship change',rows,payload,((relationship.id,'missing'),))
        original_result=m.RelationshipBatchResult(operation,('tag-one',),native.manifest_path,m.RelationshipBatchUndo(operation,undo_payload))
        def invoke(action):
            return (service.apply(plan,backup_root=Path('D:/Synthetic/Backups')) if action=='apply' else
                    service.undo(original_result,backup_root=Path('D:/Synthetic/Backups')))
        return NS(service=service,plan=plan,original_result=original_result,native=native,events=events,
                  writes=writes,receipts=receipts,errors=errors,depth=depth,invoke=invoke)
    return make


def test_apply_preserves_produced_receipt_before_reload_failure(producer):
    o=producer(mode='reload')
    with pytest.raises(RuntimeError) as caught:o.invoke('apply')
    assert o.receipts,'The private producer must return its actual DTO before the following reload can fail.'
    assert type(caught.value) is m.RelationshipBatchCompletionError
    assert caught.value.result is o.receipts[0]


@pytest.mark.parametrize('operation',OPERATIONS)
@pytest.mark.parametrize('action',['apply','undo'])
def test_success_preserves_same_result_writer_arguments_and_admission_order(producer,operation,action):
    o=producer(operation);value=o.invoke(action)
    assert value is o.receipts[0] and type(value) is m.RelationshipBatchResult
    assert value.operation==operation and value.tag_ids==('tag-one',) and value.manifest_path==o.native.manifest_path
    assert o.events==['enter','write','receipt','reload','exit'] and o.depth==[0]
    assert len(o.writes)==1 and o.writes[0][2]['backup_root']==Path('D:/Synthetic/Backups')
    if action=='apply' and operation in (m.SET_REUSABLE_VALUE_SCOPE,m.REMOVE_REUSABLE_COLLECTION,m.RESET_REUSABLE_POLICY):
        assert o.writes[0][2]['expected_fingerprints']=={'relationship-one':'missing'}
        assert o.writes[0][2]['operation']=='relationship_workbench_batch'
        assert o.writes[0][2]['review_source']=='relationship_workbench'


@pytest.mark.parametrize('operation',OPERATIONS)
@pytest.mark.parametrize('action',['apply','undo'])
@pytest.mark.parametrize('mode',['reload','exit','reload+exit'])
def test_post_return_failure_carries_exact_result_and_cause_without_retry(producer,operation,action,mode):
    o=producer(operation,mode)
    with pytest.raises(RuntimeError) as caught:o.invoke(action)
    error=caught.value
    assert type(error) is m.RelationshipBatchCompletionError and error.action==action
    assert error.result is o.receipts[0] and error.result.operation==operation
    assert error.result.manifest_path==o.native.manifest_path and len(o.writes)==1
    assert error.__cause__ is o.errors['exit' if 'exit' in mode else 'reload']
    assert o.events==['enter','write','receipt','reload','exit'] and o.depth==[0]
    assert 'Do not repeat' in str(error)
    if mode=='reload+exit':assert error.__cause__.__context__ is o.errors['reload']


@pytest.mark.parametrize('operation',OPERATIONS)
@pytest.mark.parametrize('action',['apply','undo'])
@pytest.mark.parametrize('mode',['enter','writer','writer+exit'])
def test_failure_before_return_never_fabricates_receipt(producer,operation,action,mode):
    o=producer(operation,mode)
    with pytest.raises(RuntimeError) as caught:o.invoke(action)
    assert caught.value is o.errors['exit' if 'exit' in mode else mode]
    assert not o.receipts and not hasattr(caught.value,'result') and 'reload' not in o.events
    assert len(o.writes)==(0 if mode=='enter' else 1) and o.depth==[0]
    if mode=='writer+exit':assert caught.value.__context__ is o.errors['writer']


@pytest.mark.parametrize('action',['apply','undo'])
def test_contrary_prior_override_uses_original_save_branch(producer,action):
    prior=NS(id='original-user-relationship')
    o=producer(m.CREATE_CONTRARY_SET,prior=prior);value=o.invoke(action)
    assert o.writes[0][0]=='workspace.save' and value is o.receipts[0]
    if action=='undo':assert o.writes[0][1][0] is prior
    assert o.writes[0][2]['compatibility_tags'] is o.service.tags


@pytest.mark.parametrize('kind',['unchanged','unsupported'])
def test_no_writable_plan_keeps_original_value_error_without_receipt(producer,kind):
    from dataclasses import replace
    o=producer()
    o.plan=replace(o.plan,rows=() if kind=='unchanged' else o.plan.rows,
                   operation='unsupported' if kind=='unsupported' else o.plan.operation)
    with pytest.raises(ValueError) as caught:o.service.apply(o.plan)
    assert not o.receipts and not o.writes and not hasattr(caught.value,'result')
