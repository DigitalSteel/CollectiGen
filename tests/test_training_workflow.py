from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
import pytest

from core import training_workflow as workflow
from core.training_process import _bytes
from test_training_execution_preparation import _fixture


@pytest.mark.parametrize('name,valid', [('水彩 LoRA', True), ('a'*80, True), ('café-01', True),
    ('a'*81, False), ('CON.txt', False), ('bad\\name', False), ('line\nbreak', False),
    ('trailing.', False), ('', False)])
def test_run_names_match_the_windows_ui_contract(tmp_path,name,valid):
    selected={key:str(tmp_path) for key in workflow.FIELDS-{'run_name','checkpoint_interval'}}
    selected.update(run_name=name,checkpoint_interval=0)
    if valid: assert workflow._request(selected)['run_name']==name
    else:
        with pytest.raises(ValueError):workflow._request(selected)


def case(tmp_path, monkeypatch, *, status='exited_unverified', stopped=True):
    fixture = _fixture(tmp_path, monkeypatch)
    (fixture['source'] / 'train_network.py').write_bytes(b'synthetic original source')
    request = {key: str(value) for key,value in {
        'source_root': fixture['source'], 'environment_root': fixture['environment'].environment_root,
        'python_base_root': fixture['environment'].python_base_root, 'python': fixture['environment'].python,
        'tokenizers_root': fixture['native'].parent.parent / 'tokens',
        'output_root': fixture['run_root']}.items()}
    request.update(run_name='generated-run',checkpoint_interval=0)
    calls=[]
    profile=workflow.authority.qualified_profile()
    monkeypatch.setattr(workflow, '_assets', lambda *args: (profile, fixture['environment'].qualification_evidence,fixture['tensor_specs']))
    monkeypatch.setattr(workflow, 'SOURCE_CATALOG', fixture['profile_path'])
    monkeypatch.setattr(workflow, 'patch_source', lambda raw,catalog:'synthetic generated patch')
    plan=SimpleNamespace(fingerprint='a'*64,destination=fixture['run_root']/'readiness')
    prepared=SimpleNamespace(plan=plan)
    receipt={'path':str(fixture['native']),'sha256':'b'*64}
    outcome=SimpleNamespace(status=status,tree_stopped=stopped,message='Generated readiness result')
    def native_prepare(*args,**kwargs): calls.append(('native_prepare',args,kwargs));return prepared
    def native_execute(*args,**kwargs):
        calls.append(('native_execute',args,kwargs))
        return outcome,receipt if status=='exited_unverified' and stopped else None
    native=SimpleNamespace(prepare=native_prepare,execute=native_execute,process=SimpleNamespace())
    joined=SimpleNamespace(admission={'generated':'admission'},resolved={'generated':'resolved'},device_observation={'generated':'device'})
    def select(*args,**kwargs):calls.append(('select',args,kwargs));return joined
    final=object()
    def prepare(*args,**kwargs):calls.append(('execution_prepare',args,kwargs));return final
    service=workflow.TrainingWorkflowService(object(),readiness=native,
        preparation_root=tmp_path / "app-preparation",
        selection=SimpleNamespace(select=select),preparation=SimpleNamespace(prepare=prepare))
    return fixture,request,service,calls,final,receipt


def run(value,**kwargs):
    fixture,request,service,*_=value
    return service.prepare(fixture['package'],fixture['registry'],fixture['recipe'],request,**kwargs)


def test_prepares_exact_selected_scope_without_training_or_registration(tmp_path,monkeypatch):
    value=case(tmp_path,monkeypatch)
    fixture,request,service,calls,final,_=value
    monkeypatch.setattr('core.training_execution.TrainingExecutionService.execute',lambda *a,**k:pytest.fail('Training launch'))
    assert run(value) is final
    assert [row[0] for row in calls]==['native_prepare','native_execute','select','execution_prepare']
    assert calls[1][1][1]=='a'*64
    selected=calls[2][1][3]
    assert selected.base.resource_id==fixture['selection'].base.resource_id
    assert selected.registry_revision==fixture['registry_revision']
    assert calls[-1][2]['expected_registry']==fixture['registry_revision']
    assert calls[-1][1][-1]=='generated-run'
    assert service.recovery_required is False
    assert not (fixture['run_root']/'generated-run').exists()
    assert (service.last_preparation_root/'selection.json').read_bytes()==_bytes(request)
    assert fixture['source'].joinpath('train_network.py').read_bytes()==b'synthetic original source'


@pytest.mark.parametrize('status,stopped,held',[('failed',True,False),('held',False,False),('stopping',False,True),('recovery_required',True,True)])
def test_failed_or_live_readiness_cannot_prepare_execution(tmp_path,monkeypatch,status,stopped,held):
    value=case(tmp_path,monkeypatch,status=status,stopped=stopped)
    with pytest.raises(ValueError,match='readiness did not pass'):run(value)
    assert [row[0] for row in value[3]]==['native_prepare','native_execute']
    assert value[2].recovery_required is held


@pytest.mark.parametrize('fault',['name','relative','interval','occupied','overlap','unknown','cancel'])
def test_invalid_or_cancelled_request_never_starts_native_check(tmp_path,monkeypatch,fault):
    value=case(tmp_path,monkeypatch)
    fixture,request,service,calls,*_=value
    if fault=='name':request['run_name']='CON'
    elif fault=='relative':request['python']='relative/python.exe'
    elif fault=='interval':request['checkpoint_interval']=True
    elif fault=='occupied':(fixture['run_root']/'generated-run').mkdir()
    elif fault=='overlap':request['output_root']=str(fixture['source'])
    elif fault=='unknown':request['automatic_download']=True
    with pytest.raises((ValueError,InterruptedError)):
        run(value,should_cancel=lambda:fault=='cancel')
    assert calls==[]
    assert service.last_preparation_root is None


def test_resume_reuses_original_native_evidence(tmp_path,monkeypatch):
    value=case(tmp_path,monkeypatch)
    prior,contract={'generated':'checkpoint'},{'generated':'contract'}
    assert run(value,previous=prior,resume_contract=contract,native_receipt=value[-1]) is value[4]
    assert [row[0] for row in value[3]]==['select','execution_prepare']
    assert value[3][0][2]['resume_contract']==contract
    assert value[3][-1][2]['previous']==prior


def test_resume_without_exact_evidence_is_held_before_io(tmp_path,monkeypatch):
    value=case(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='Resume requires'):run(value,previous={'generated':True})
    assert value[3]==[] and value[2].last_preparation_root is None


def test_live_readiness_requires_stopped_recovery_before_retry(tmp_path,monkeypatch):
    value=case(tmp_path,monkeypatch,status='stopping',stopped=False)
    with pytest.raises(ValueError):run(value)
    service=value[2]
    with pytest.raises(ValueError,match='previous readiness process'):run(value)
    monkeypatch.setattr(workflow,'TrainingRunJournal',lambda path:SimpleNamespace(read=lambda:([], 'c'*64)))
    service.readiness.process.recover=lambda *args:SimpleNamespace(tree_stopped=True)
    assert service.recover_preparation() is True
    assert service.recovery_required is False


def test_unqualified_application_profile_holds_before_selected_io(tmp_path,monkeypatch):
    monkeypatch.setattr(workflow.authority,'qualified_profile',lambda:None)
    with pytest.raises(ValueError,match='reviewed execution profile'):
        workflow._assets(object(),object())
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('fault',[None,'evidence','specs','worker','recipe'])
def test_installed_execution_assets_are_exact_before_selected_checks(tmp_path,monkeypatch,fault):
    from dataclasses import replace
    fixture=_fixture(tmp_path,monkeypatch)
    evidence=fixture['environment'].qualification_evidence
    assert evidence.is_relative_to(tmp_path)
    specs=tmp_path/'tensor-specs.json';specs.write_bytes(_bytes(fixture['tensor_specs']))
    monkeypatch.setattr(workflow,'EVIDENCE',evidence)
    monkeypatch.setattr(workflow,'TENSOR_SPECS',specs)
    recipe=fixture['recipe']
    if fault=='evidence':evidence.write_bytes(b'changed generated qualification')
    elif fault=='specs':specs.write_bytes(_bytes({'changed':{'shape':[1],'dtype':'F16'}}))
    elif fault=='worker':
        altered=tmp_path/'changed-synthetic-worker.py'
        altered.write_bytes(b'changed generated worker')
        monkeypatch.setattr(workflow.authority,'WORKER',altered)
    elif fault=='recipe':recipe=replace(recipe,rank=64)
    if fault:
        with pytest.raises((ValueError,RuntimeError)):
            workflow._assets(fixture['package'],recipe)
    else:
        profile,selected_evidence,selected_specs=workflow._assets(fixture['package'],recipe)
        assert selected_evidence==evidence
        assert selected_specs==fixture['tensor_specs']
        assert profile['base_id']==fixture['selection'].base.resource_id


def test_control_files_are_disjoint_from_run_root_and_prepared_source(tmp_path, monkeypatch):
    value = case(tmp_path, monkeypatch)
    run(value)
    arguments = value[3][-1][1]
    environment, control, output = arguments[6], arguments[8], arguments[9]
    assert not control.is_relative_to(output) and not output.is_relative_to(control)
    assert not control.is_relative_to(environment.prepared_patch.parent)
    assert not environment.prepared_patch.parent.is_relative_to(control)
    assert environment.prepared_patch.is_file()
    assert control.parent == value[2].last_preparation_root
