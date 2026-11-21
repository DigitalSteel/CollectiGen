"""Generated-only staging and result-authority fault tests; no native profiles."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import runpy

import pytest

from core import training_appcontainer as ac
from core import training_file_inventory as inventory
from core import training_restricted_loading as loading
from core import training_restricted_loading_contract as contract
from core import training_runtime_staging as staging
from core.training_process import TrainingProcessError, _bytes, _sha


@pytest.fixture
def stage_request(tmp_path, monkeypatch):
    workspace = ac.AppContainerWorkspace(tmp_path,'owned')
    originals = []
    for role in ('environment','python_base'):
        root = tmp_path/role
        (root/'empty').mkdir(parents=True)
        (root/'nested').mkdir()
        (root/'nested'/'雪.txt').write_bytes(b'generated software')
        item = inventory.SoftwareInventoryService().capture(root)
        manifest = tmp_path/(role+'.json')
        inventory.SoftwareInventoryService.save(item,manifest)
        originals.append({'role':role,'root':str(root),'manifest':str(manifest),'manifest_sha256':item.fingerprint})
    source = tmp_path/'source'; source.mkdir()
    raw = b'# generated pinned source stand-in\n'
    (source/'probe.py').write_bytes(raw)
    code = []
    for name in (staging.runtime.MODEL_LOADING_BUNDLE,staging.runtime.MODEL_LOADING_CATALOG.name,
                 staging.runtime.PROBE.name,'training_restricted_loading_probe.py'):
        path = tmp_path/name
        content = staging.runtime.MODEL_LOADING_CATALOG.read_bytes() if name == staging.runtime.MODEL_LOADING_CATALOG.name else b'# generated helper'
        path.write_bytes(content)
        code.append({'path':str(path),'name':name,'sha256':_sha(content)})
    # Exercise actual orchestration and inventory reads, with tiny generated
    # component bytes instead of allocating seven GiB in a unit test.
    monkeypatch.setattr(staging.models,'fixture_blocks',lambda catalog,role: iter((role.encode(),)))
    monkeypatch.setattr(staging.models,'FIXTURE_BYTES',{role:len(role) for role in ('base','vae')})
    monkeypatch.setattr(staging.models,'FIXTURE_SHA256',{role:_sha(role.encode()) for role in ('base','vae')})
    return {'schema_version':1,'nonce':'a'*32,'operation':'restricted_stage',
        'workspace':str(workspace.directory),'workspace_identity':list(workspace.identity),
        'workspace_children':{name:list(identity) for name,identity in workspace.children.items()},
        'originals':originals,'source':str(source),'source_files':[{'name':'probe.py','bytes':len(raw),'sha256':_sha(raw)}],
        'code':code}


def decode(stage_request,value):
    reply = object.__new__(loading.StageReply); reply.request = stage_request
    return reply.decode(value,None)[0]


def test_staging_copies_exact_bytes_separate_identities_and_binds_child(stage_request):
    assert staging.validate_stage_request(stage_request) is stage_request
    result = staging.stage(stage_request)
    assert decode(stage_request,result) == result
    workspace = Path(stage_request['workspace'])
    for row in stage_request['originals']:
        original = inventory.SoftwareInventoryService.load(row['root'],row['manifest'])
        staged = inventory.SoftwareInventoryService.load(workspace/'runtime'/row['role'],workspace/(row['role']+'-inventory.json'))
        assert [(n,s[2],h) for n,s,h in original.files] == [(n,s[2],h) for n,s,h in staged.files]
        assert original.root_identity != staged.root_identity
        assert original.files[0][1][:2] != staged.files[0][1][:2]
        assert inventory.SoftwareInventoryService().capture(original.root) == original
    assert result['request']['staging_binding_sha256'] == _sha(_bytes(result['binding']))
    assert result['binding']['source_files_sha256'] == _sha(_bytes(stage_request['source_files']))
    again = {key:stage_request[key] for key in ('schema_version','nonce','originals')}
    again['operation'] = 'restricted_recheck'
    assert decode(again,staging.recheck(again))['status'] == 'originals_checked'
    with pytest.raises(ValueError,match='not_empty'):
        staging.stage(stage_request)


@pytest.mark.parametrize('fault',['schema_bool','extra','roles','duplicate_source','relative_source','source_escape',
    'bytes_bool','code_escape','nonce','identity_bool','children','overlap','manifest_relative'])
def test_stage_request_rejects_invalid_authority_before_reads(stage_request,monkeypatch,fault):
    value = deepcopy(stage_request)
    if fault == 'schema_bool': value['schema_version'] = True
    elif fault == 'extra': value['surprise'] = True
    elif fault == 'roles': value['originals'].reverse()
    elif fault == 'duplicate_source': value['source_files'] *= 2
    elif fault == 'relative_source': value['source'] = 'relative'
    elif fault == 'source_escape': value['source_files'][0]['name'] = '../outside.py'
    elif fault == 'bytes_bool': value['source_files'][0]['bytes'] = True
    elif fault == 'code_escape': value['code'][0]['name'] = '../outside.py'
    elif fault == 'nonce': value['nonce'] = 'g'*32
    elif fault == 'identity_bool': value['workspace_identity'][0] = True
    elif fault == 'children': value['workspace_children'].pop('inputs')
    elif fault == 'overlap': value['source'] = value['workspace']
    elif fault == 'manifest_relative': value['originals'][0]['manifest'] = 'relative'
    monkeypatch.setattr(staging,'_directory',lambda *a: pytest.fail('Invalid request must fail before reads'))
    with pytest.raises((ValueError,inventory.FileInventoryError)):
        staging.stage(value)


@pytest.mark.parametrize('fault',['source_bytes','source_membership','code_bytes','manifest','workspace_child'])
def test_staging_rejects_changed_prepared_inputs(stage_request,fault):
    if fault == 'source_bytes': (Path(stage_request['source'])/'probe.py').write_bytes(b'changed')
    elif fault == 'source_membership': (Path(stage_request['source'])/'extra.py').write_bytes(b'changed')
    elif fault == 'code_bytes': Path(stage_request['code'][0]['path']).write_bytes(b'changed')
    elif fault == 'manifest': Path(stage_request['originals'][0]['manifest']).write_bytes(b'{}')
    else:
        path = Path(stage_request['workspace'])/'inputs'
        path.rename(path.with_name('old-inputs')); path.mkdir()
    with pytest.raises(ValueError,match='changed'):
        staging.stage(stage_request)


@pytest.mark.parametrize('fault',['binding','source_binding','model_binding','code_binding','request_nonce',
    'roles','inventory_bool','inventory_bound','inventory_scope','schema_bool','extra'])
def test_stage_reply_refuses_forged_evidence(stage_request,fault):
    value = staging.stage(stage_request)
    if fault == 'binding': value['binding'] = None
    elif fault == 'source_binding': value['binding']['source_files_sha256'] = 'b'*64
    elif fault == 'model_binding': value['binding']['models']['base'] = 'b'*64
    elif fault == 'code_binding': value['binding']['code'][stage_request['code'][0]['name']] = 'b'*64
    elif fault == 'request_nonce': value['request']['nonce'] = 'b'*32
    elif fault == 'roles': value['staged'].reverse()
    elif fault == 'inventory_bool': value['staged'][0]['files'] = True
    elif fault == 'inventory_bound': value['staged'][0]['bytes'] = staging.MAX_BYTES+1
    elif fault == 'inventory_scope': value['staged'][0]['scope'] = 'selected_resources'
    elif fault == 'schema_bool': value['schema_version'] = True
    else: value['extra'] = True
    with pytest.raises(ValueError): decode(stage_request,value)


@pytest.mark.parametrize('fault',['stale_source','membership','target_changed','cancel','prior_target','overlap','relative_escape'])
def test_copy_fails_closed_and_leaves_recoverable_partial_work(tmp_path,fault):
    source = tmp_path/'source'; source.mkdir()
    (source/'a.txt').write_bytes(b'generated bytes')
    original = inventory.SoftwareInventoryService().capture(source)
    destination = tmp_path/'copy'
    if fault == 'stale_source': (source/'a.txt').write_bytes(b'changed')
    elif fault == 'prior_target': destination.mkdir()
    elif fault == 'overlap': destination = source/'copy'
    elif fault == 'relative_escape': original = replace(original,files=(('../escape',*original.files[0][1:]),))
    def progress(done,total,message):
        if fault == 'membership': (source/'new.txt').write_bytes(b'changed')
        elif fault == 'target_changed': (destination/'a.txt').write_bytes(b'changed')
    with pytest.raises((ValueError,FileExistsError,InterruptedError,inventory.FileInventoryError)):
        staging.copy_inventory(original,destination,should_cancel=lambda: fault == 'cancel',progress=progress)
    assert (source/'a.txt').read_bytes() == (b'changed' if fault == 'stale_source' else b'generated bytes')
    assert not (tmp_path/'escape').exists()


def report_fixture():
    token = {'profile':ac.PROFILE,'appcontainer':True,'capability_count':0,'sid_sha256':'c'*64,'low_integrity':True}
    value = {'schema_version':1,'profile':contract.PROFILE,'status':'generated_restricted_loading_checked',
        'generated_model_loading_in_appcontainer_verified':True,'staging':{'trusted_parent_fixture':True},
        'native_observation':{'process_count':1},'native_observation_sha256':'d'*64,
        'checks':contract.expected_checks(),'process_fingerprint':'e'*64,'journal_tip':'f'*64,
        'input_verification_sha256':[c*64 for c in '123'],'appcontainer_created_sha256':'4'*64,
        'appcontainer_deleted_sha256':'5'*64,'tokens':[token],'root_token_checks':[token,token],
        'helper_receipt_sha256':[c*64 for c in '6789'],**{key:False for key in contract.FALSE_FLAGS}}
    return value,token


@pytest.mark.parametrize('key',['schema_version','staging','native_observation','native_observation_sha256','checks',
    'process_fingerprint','journal_tip','input_verification_sha256','appcontainer_created_sha256',
    'appcontainer_deleted_sha256','tokens','root_token_checks','helper_receipt_sha256',*contract.FALSE_FLAGS])
def test_final_result_cannot_substitute_parent_evidence(key):
    expected,token = report_fixture()
    assert contract.validate_report(expected,expected=deepcopy(expected),token=token) == expected
    value = deepcopy(expected); value[key] = True
    with pytest.raises(ValueError,match='binding'):
        contract.validate_report(value,expected=expected,token=token)


@pytest.mark.parametrize('fault',['capability','sid','missing_root','missing_member','duplicate_receipt','missing_helper','numeric_false'])
def test_final_result_validates_finite_authority_even_with_matching_parent_fixture(fault):
    value,token = report_fixture(); value = deepcopy(value)
    if fault == 'capability': value['tokens'][0]['capability_count'] = 1
    elif fault == 'sid': value['tokens'][0]['sid_sha256'] = 'b'*64
    elif fault == 'missing_root': value['root_token_checks'].pop()
    elif fault == 'missing_member': value['native_observation']['process_count'] = 2
    elif fault == 'duplicate_receipt': value['input_verification_sha256'][1] = value['input_verification_sha256'][0]
    elif fault == 'missing_helper': value['helper_receipt_sha256'].pop()
    else: value['execution_ready'] = 0
    with pytest.raises(ValueError): contract.validate_report(value,expected=value,token=token)


def test_file_barrier_roundtrip_and_existing_packet_is_never_overwritten(tmp_path):
    barrier = contract.FileBarrier(tmp_path)
    assert barrier.read(0) is None
    barrier.write(0,{'generated':'ready'})
    barrier.write(1,{'generated':'ack'})
    assert barrier.read(0) == {'generated':'ready'} and barrier.read(1) == {'generated':'ack'}
    with pytest.raises(ValueError): barrier.write(0,{'changed':True})
    assert barrier.read(0) == {'generated':'ready'}
    with pytest.raises(ValueError): barrier.path(True)
    barrier.close()


@pytest.mark.parametrize('fault',['noncanonical','truncated','oversize','hardlink','directory','pending'])
def test_file_barrier_rejects_incomplete_or_unsafe_packets(tmp_path,fault):
    barrier = contract.FileBarrier(tmp_path); path = barrier.path(0)
    if fault == 'pending':
        path.with_name(path.name+'.pending').write_bytes(b'{')
        assert barrier.read(0) is None
        with pytest.raises(FileExistsError): barrier.write(0,{})
        return
    if fault == 'directory': path.mkdir()
    else:
        path.write_bytes({'noncanonical':b'{ }','truncated':b'{','oversize':b' '* (contract.MAX_PACKET+1)}.get(fault,b'{}'))
        if fault == 'hardlink': os.link(path,tmp_path/'linked')
    with pytest.raises((ValueError,OSError)): barrier.read(0)


@pytest.mark.parametrize('bound',[True,0,-1,200001,1.5,None])
def test_acl_bound_rejected_before_permission_changes(tmp_path,monkeypatch,bound):
    monkeypatch.setattr(ac,'_apis',lambda: pytest.fail('Invalid bounds cannot change permissions'))
    with pytest.raises(TrainingProcessError,match='bounded'):
        ac._grant_owned_directory(tmp_path,'unused',writable=False,max_entries=bound)


def test_staging_acl_entry_limit_is_enforced_before_mutation(tmp_path,monkeypatch):
    (tmp_path/'a').write_bytes(b'a'); (tmp_path/'b').write_bytes(b'b')
    monkeypatch.setattr(ac,'_apis',lambda: pytest.fail('No ACL mutation after a failed inventory walk'))
    with pytest.raises(TrainingProcessError,match='size'):
        ac._grant_owned_directory(tmp_path,'unused',writable=False,max_entries=1)


def test_guard_allows_only_explicit_read_only_generated_tensors(tmp_path):
    work = tmp_path/'work'; inputs = tmp_path/'inputs'; work.mkdir(); inputs.mkdir()
    allowed = inputs/'allowed.safetensors'; other = inputs/'other.safetensors'
    allowed.write_bytes(b'generated'); other.write_bytes(b'generated')
    code = '''import runpy,sys
from pathlib import Path
guard,work,inputs = sys.argv[1:]
work,inputs = Path(work),Path(inputs)
allowed,other = inputs/'allowed.safetensors',inputs/'other.safetensors'
install = runpy.run_path(guard)['install_guard']
install(work,(inputs,),read_files=(allowed,),read_only_tensor_files=(allowed,))
assert allowed.read_bytes() == b'generated'
for path,mode in ((allowed,'wb'),(other,'rb')):
    try: path.open(mode)
    except PermissionError: pass
    else: raise AssertionError('unexpected access')
(work/'result.txt').write_bytes(b'generated result')
'''
    result = subprocess.run([sys.executable,'-I','-S','-B','-c',code,str(staging.runtime.PROBE),str(work),str(inputs)],capture_output=True,text=True,timeout=20)
    assert result.returncode == 0, result.stderr
    assert allowed.read_bytes() == other.read_bytes() == b'generated'
    assert (work/'result.txt').read_bytes() == b'generated result'


@pytest.mark.parametrize('fault',['success','held','incomplete','existing_report'])
def test_standalone_command_has_exact_scope_and_path_free_failures(tmp_path,monkeypatch,capsys,fault):
    cli = runpy.run_path(str(staging.runtime.ROOT/'tools/qualify_restricted_loading.py'))
    report = tmp_path/'report.json'; calls = []
    class FakeService:
        def qualify(self,*args,**kwargs):
            calls.append((args,kwargs))
            if fault == 'held': raise OSError('synthetic private error marker')
            return {'status':'generated_restricted_loading_checked',
                    'generated_model_loading_in_appcontainer_verified':fault != 'incomplete'},tmp_path/'owned'
    monkeypatch.setattr(cli['loading'],'ContainedRestrictedLoadingService',FakeService)
    arguments = []
    for name in ('source','environment','python-base','work-root'):
        arguments += ['--'+name,str(tmp_path/name)]
    arguments += ['--report',str(report)]
    if fault == 'existing_report':
        report.write_bytes(b'original')
        with pytest.raises(SystemExit): cli['main'](arguments)
        assert not calls and report.read_bytes() == b'original'
        return
    assert cli['main'](arguments) == (0 if fault == 'success' else 2)
    args,kwargs = calls[0]
    assert args[:4] == tuple(tmp_path/name for name in ('source','environment','python-base','work-root'))
    assert kwargs['profile'] == 'kohya-uv-45088f04' and callable(kwargs['progress'])
    assert not args[-1].active()
    output = capsys.readouterr()
    assert 'synthetic private error marker' not in output.out+output.err
    assert report.exists() == (fault == 'success')


def test_standalone_help_avoids_application_profile_initialization():
    result = subprocess.run([sys.executable,'-I','-S','-B',str(staging.runtime.ROOT/'tools/qualify_restricted_loading.py'),'--help'],capture_output=True,text=True,timeout=20)
    assert result.returncode == 0, result.stderr
    assert '--python-base' in result.stdout and 'per-user Windows profile' in ' '.join(result.stdout.split())


def test_recheck_and_loaded_packets_reject_boolean_wire_versions():
    expected = {'schema_version':1,'status':'originals_checked','originals':{'environment':'a'*64,'python_base':'b'*64}}
    stage_request = {'operation':'restricted_recheck','originals':[{'role':role,'manifest_sha256':digest} for role,digest in expected['originals'].items()]}
    assert decode(stage_request,expected) == expected
    forged = {**expected,'schema_version':True}
    assert forged == expected  # The precise Python equality trap being closed.
    with pytest.raises(ValueError): decode(stage_request,forged)
    assert not loading.same_packet(forged,expected)
    assert loading.same_packet(json.loads(_bytes(expected)),expected)


@pytest.mark.parametrize('fault',['valid','legacy_profile','missing_policy','exemption','sid','numeric_version','authority'])
def test_lpac_report_requires_exact_policy_and_never_accepts_legacy_substitution(fault):
    from core import training_offline_policy as policy
    value,token = report_fixture()
    lpac_token = {**token,'policy':policy.PROFILE,'least_privileged':True,'token_control':policy.TOKEN_CONTROL}
    value.update(schema_version=2,profile=contract.LPAC_PROFILE,least_privileged_policy={
        'schema_version':1,'policy':policy.PROFILE,'process_fingerprint':value['process_fingerprint'],
        'sid_sha256':token['sid_sha256'],
        'boundaries':[{'boundary':phase,'loopback_exempt':False} for phase in policy.BOUNDARIES],
        'root_tokens':[lpac_token,lpac_token],'member_tokens':[lpac_token],
        'host_policy_unchanged_assumption':True,'broker_isolation_verified':False,
        'offline_execution_verified':False,'execution_ready':False})
    if fault == 'valid':
        assert contract.validate_report(value,expected=deepcopy(value),token=token) == value
        return
    if fault == 'legacy_profile': value['profile'] = contract.PROFILE
    elif fault == 'missing_policy': value.pop('least_privileged_policy')
    elif fault == 'exemption': value['least_privileged_policy']['boundaries'][3]['loopback_exempt'] = True
    elif fault == 'sid': value['least_privileged_policy']['sid_sha256'] = 'b'*64
    elif fault == 'numeric_version': value['schema_version'] = 2.0
    else: value['least_privileged_policy']['offline_execution_verified'] = True
    with pytest.raises((ValueError,TrainingProcessError)):
        contract.validate_report(value,expected=value,token=token)


@pytest.mark.parametrize('lpac_result',[False,True])
def test_lpac_cli_refuses_legacy_result_without_retry(tmp_path,monkeypatch,capsys,lpac_result):
    cli = runpy.run_path(str(staging.runtime.ROOT/'tools/qualify_restricted_loading.py'))
    calls = []
    class Service:
        def qualify(self,*args,**kwargs):
            calls.append(kwargs)
            return {'status':'generated_restricted_loading_checked',
                'generated_model_loading_in_appcontainer_verified':True,
                'schema_version':2 if lpac_result else 1,
                'profile':contract.LPAC_PROFILE if lpac_result else contract.PROFILE},tmp_path
    monkeypatch.setattr(cli['loading'],'ContainedRestrictedLoadingService',Service)
    arguments = ['--least-privileged']
    for name in ('source','environment','python-base','work-root','report'):
        arguments += ['--'+name,str(tmp_path/name)]
    assert cli['main'](arguments) == (0 if lpac_result else 2)
    assert len(calls) == 1 and calls[0]['least_privileged'] is True
    assert (tmp_path/'report').exists() is lpac_result


def test_loading_observer_checks_tokens_once_while_native_ack_is_pending():
    from types import SimpleNamespace
    calls = []
    observer = object.__new__(loading.RestrictedObserver)
    observer.tokens = None; observer.root_checks = None
    observer.native = SimpleNamespace(barrier=SimpleNamespace(read=lambda slot:{'ready':True}),
        receipt=None,poll=lambda *args:calls.append('native'))
    owner = SimpleNamespace(observe_tokens=lambda:calls.append('tokens') or ('member',),token_checks=['root','root'])
    observer.poll(None,owner,None); observer.poll(None,owner,None)
    assert calls == ['tokens','native','native']
    assert observer.root_checks == ('root','root')
