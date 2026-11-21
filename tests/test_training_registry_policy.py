from copy import deepcopy
import ctypes as C
from ctypes import wintypes as W
import os
import json
from pathlib import Path
import runpy
import shutil
from types import SimpleNamespace

import pytest

from core import training_appcontainer as ac
from core import training_offline_policy as base
from core import training_registry_policy as policy
from core import training_restricted_loading as loading
from core import training_restricted_loading_contract as contract
from core.training_process import TrainingProcessError, _bytes, _sha
from tests import test_training_appcontainer as common
from tests import test_training_offline_policy as lpac_tests
from tests.test_training_restricted_loading import report_fixture
from tests.training_startup_fixture import executable, library_bytes
from core.background_jobs import BackgroundJobManager
from core.training_process import TrainingProcessService

NATIVE = pytest.mark.skipif(os.name != 'nt' or not common.RUNTIME or
    os.environ.get('COLLECTIGEN_TEST_REGISTRY_LOADING') != '1',
    reason='Explicit public runtime and registry-read generated qualification opt-in required')


@pytest.mark.parametrize('attributes', [True, False, 0, 1, 3, 8, 0x14, 0x84, -1, 4.0])
def test_registry_attributes_never_admit_disabled_or_unexpected_authority(attributes):
    with pytest.raises(TrainingProcessError): policy.token_record('a'*64, attributes)


@pytest.mark.parametrize('attributes', [4, 5, 6, 7])
def test_registry_enabled_attributes_are_retained_exactly(attributes):
    value = policy.token_record('a'*64, attributes)
    assert policy.validate_token(value, 'a'*64)['capabilities'][0]['attributes'] == attributes


@pytest.mark.parametrize('fault', ['extra', 'missing', 'capability', 'name', 'sid', 'count', 'lpac', 'bool'])
def test_registry_token_rejects_additional_capabilities_and_substituted_identity(fault):
    value = policy.token_record('a'*64, 4)
    if fault == 'extra': value['capabilities'].append(dict(value['capabilities'][0]))
    elif fault == 'missing': value['capabilities'].clear()
    elif fault == 'capability': value['capabilities'][0]['sid'] = 'S-1-15-3-1'
    elif fault == 'name': value['capabilities'][0]['name'] = 'lpacCom'
    elif fault == 'sid': value['sid_sha256'] = 'b'*64
    elif fault == 'count': value['capability_count'] = 0
    elif fault == 'lpac': value['least_privileged'] = False
    else: value['capability_count'] = True
    with pytest.raises(TrainingProcessError): policy.validate_token(value, 'a'*64)


def bound_policy(monkeypatch):
    profile = SimpleNamespace(validate=lambda: None, sid=8, created={'sid':'generated'},
        plan=SimpleNamespace(fingerprint='a'*64))
    monkeypatch.setattr(base, 'loopback_exempt', lambda sid: False)
    audit = policy.LoadingPolicy(profile)
    token = policy.token_record(_sha(b'generated'), 4)
    audit.root_tokens = [token, token]; audit.member_tokens = (token, token)
    return audit


@pytest.mark.parametrize('phase', base.BOUNDARIES)
def test_registry_exemption_at_any_boundary_prevents_a_complete_receipt(monkeypatch, phase):
    audit = bound_policy(monkeypatch)
    for previous in base.BOUNDARIES[:base.BOUNDARIES.index(phase)]: audit.check(previous)
    monkeypatch.setattr(base, 'loopback_exempt', lambda sid: True)
    with pytest.raises(TrainingProcessError): audit.check(phase)
    with pytest.raises(TrainingProcessError): audit.receipt()


def report(monkeypatch):
    value, _ = report_fixture()
    audit = bound_policy(monkeypatch)
    for phase in base.BOUNDARIES: audit.check(phase)
    token = audit.root_tokens[0]
    audit.member_tokens = (token,)
    value.update(schema_version=3, profile=contract.REGISTRY_PROFILE,
        process_fingerprint='a'*64, tokens=[token], root_token_checks=[token, token],
        least_privileged_policy=audit.receipt())
    return value, token


@pytest.mark.parametrize('fault', ['valid','old_schema','old_profile','zero_policy','missing_policy',
    'network_capability','tokens','policy_tokens','missing_boundary','numeric_false','authority','policy_shape'])
def test_registry_report_cannot_transfer_readiness_or_substitute_other_profiles(monkeypatch, fault):
    value, token = report(monkeypatch); value = deepcopy(value)
    if fault == 'valid':
        assert contract.validate_report(value, expected=deepcopy(value), token=token) == value
        return
    if fault == 'old_schema': value['schema_version'] = 2
    elif fault == 'old_profile': value['profile'] = contract.LPAC_PROFILE
    elif fault == 'zero_policy': value['least_privileged_policy']['policy'] = base.PROFILE
    elif fault == 'missing_policy': value.pop('least_privileged_policy')
    elif fault == 'network_capability': value['least_privileged_policy']['member_tokens'][0]['capabilities'][0]['sid'] = 'S-1-15-3-1'
    elif fault == 'tokens': value['tokens'][0]['capability_count'] = 0
    elif fault == 'policy_tokens': value['least_privileged_policy']['root_tokens'][0]['capabilities'][0]['attributes'] = 7
    elif fault == 'missing_boundary': value['least_privileged_policy']['boundaries'].pop()
    elif fault == 'numeric_false': value['offline_execution_verified'] = 0
    elif fault == 'policy_shape': value['least_privileged_policy'] = None
    else: value['least_privileged_policy']['broker_isolation_verified'] = True
    with pytest.raises((ValueError, TrainingProcessError)):
        contract.validate_report(value, expected=value, token=token)


@pytest.mark.parametrize('lpac,registry', [(False,True),(1,True),(True,1),(True,None)])
def test_registry_policy_choice_is_validated_before_software_inspection(monkeypatch, lpac, registry):
    service = loading.ContainedRestrictedLoadingService()
    monkeypatch.setattr(service.helpers, 'preflight', lambda *a,**k: pytest.fail('Validate policy before inspection'))
    with pytest.raises(TrainingProcessError):
        service.qualify(None,None,None,None,None,least_privileged=lpac,registry_read=registry)


@pytest.mark.parametrize('fault', ['valid','count','size','pointer','sid_size','sid','attributes'])
def test_native_token_buffer_is_bounded_and_exact(monkeypatch, fault):
    profile = SimpleNamespace(created={'sid':'generated'})
    monkeypatch.setattr(ac, 'token_profile', lambda *a,**k:{'appcontainer':True,'capability_count':1,
        'sid':'generated','low_integrity':True,'least_privileged':True})
    closed = []; visited = []
    def open_token(process,access,result):
        C.cast(result,C.POINTER(W.HANDLE))[0] = 123
        return True
    def information(token,kind,raw,maximum,result):
        assert kind == 30 and maximum == 4096
        offset = policy.TokenGroups.groups.offset
        end = offset + C.sizeof(base.SidAndAttributes)
        C.cast(result,C.POINTER(W.DWORD))[0] = 4097 if fault == 'size' else end + 48
        W.DWORD.from_buffer(raw).value = 2 if fault == 'count' else 1
        row = base.SidAndAttributes.from_buffer(raw,offset)
        row.sid = C.addressof(raw) + (0 if fault == 'pointer' else end)
        row.attributes = 0x14 if fault == 'attributes' else 4
        raw[end+1] = bytes([11 if fault == 'sid_size' else 10])
        return True
    api = {'advapi32':SimpleNamespace(OpenProcessToken=open_token,GetTokenInformation=information,
        IsValidSid=lambda address:visited.append(address) or True),
        'kernel32':SimpleNamespace(CloseHandle=lambda token:closed.append(token.value))}
    monkeypatch.setattr(policy,'_apis',lambda:api)
    monkeypatch.setattr(ac,'_sid_text',lambda *a:'wrong' if fault == 'sid' else policy.CAPABILITY_SID)
    if fault == 'valid': assert policy.observe(1,profile) == policy.token_record(_sha(b'generated'),4)
    else:
        with pytest.raises(TrainingProcessError): policy.observe(1,profile)
    assert closed == [123]
    if fault in ('count','size','pointer','sid_size'): assert not visited


@pytest.mark.parametrize('fault',['valid','api','count','null','sid','length'])
def test_derivation_copies_only_the_exact_application_sid_and_releases_sdk_arrays(monkeypatch,fault):
    group = C.create_string_buffer(b'g'*48); application = C.create_string_buffer(b'a'*48)
    groups = (W.LPVOID*1)(C.addressof(group)); capabilities = (W.LPVOID*1)(C.addressof(application))
    freed = []
    def derive(name,group_rows,group_count,cap_rows,cap_count):
        assert name == policy.CAPABILITY
        C.cast(group_rows,C.POINTER(C.POINTER(W.LPVOID)))[0] = C.cast(groups,C.POINTER(W.LPVOID))
        C.cast(group_count,C.POINTER(W.DWORD))[0] = 1
        if fault != 'null': C.cast(cap_rows,C.POINTER(C.POINTER(W.LPVOID)))[0] = C.cast(capabilities,C.POINTER(W.LPVOID))
        C.cast(cap_count,C.POINTER(W.DWORD))[0] = 5 if fault == 'count' else 1
        return fault != 'api'
    def free(pointer):
        address = C.cast(pointer,W.LPVOID).value if not isinstance(pointer,int) else pointer
        freed.append(address)
        if address in (C.addressof(group),C.addressof(application)): C.memset(address,0,48)
    api = {'kernelbase':SimpleNamespace(DeriveCapabilitySidsFromName=derive),
        'advapi32':SimpleNamespace(IsValidSid=lambda sid:True,GetLengthSid=lambda sid:44 if fault == 'length' else 48),
        'kernel32':SimpleNamespace(LocalFree=free)}
    monkeypatch.setattr(policy,'_apis',lambda:api)
    monkeypatch.setattr(ac,'_sid_text',lambda api,pointer:'wrong' if fault == 'sid' else policy.CAPABILITY_SID)
    if fault == 'valid': assert policy.derive() == b'a'*48
    else:
        with pytest.raises((TrainingProcessError,OSError)): policy.derive()
    expected = [C.addressof(group),C.addressof(groups)]
    if fault != 'null': expected += ([] if fault == 'count' else [C.addressof(application)]) + [C.addressof(capabilities)]
    assert freed == expected


@pytest.mark.parametrize('schema,profile,success',[(3,contract.REGISTRY_PROFILE,True),
    (2,contract.LPAC_PROFILE,False),(1,contract.PROFILE,False),(3.0,contract.REGISTRY_PROFILE,False),
    (3,contract.LPAC_PROFILE,False)])
def test_registry_cli_requires_its_own_complete_schema_without_fallback(tmp_path,monkeypatch,schema,profile,success):
    cli = runpy.run_path(str(loading.runtime.ROOT/'tools/qualify_restricted_loading.py'))
    calls = []
    class Service:
        def qualify(self,*args,**kwargs):
            calls.append(kwargs)
            return {'status':'generated_restricted_loading_checked',
                'generated_model_loading_in_appcontainer_verified':True,
                'schema_version':schema,'profile':profile},tmp_path
    monkeypatch.setattr(cli['loading'],'ContainedRestrictedLoadingService',Service)
    args = ['--least-privileged','--registry-read']
    for name in ('source','environment','python-base','work-root','report'): args += ['--'+name,str(tmp_path/name)]
    assert cli['main'](args) == (0 if success else 2)
    assert len(calls) == 1 and calls[0]['registry_read'] is calls[0]['least_privileged'] is True
    assert (tmp_path/'report').exists() is success


def test_registry_cli_rejects_grant_without_lpac_before_creating_service(tmp_path,monkeypatch):
    cli = runpy.run_path(str(loading.runtime.ROOT/'tools/qualify_restricted_loading.py'))
    monkeypatch.setattr(cli['loading'],'ContainedRestrictedLoadingService',lambda:pytest.fail('Reject first'))
    args = ['--registry-read']
    for name in ('source','environment','python-base','work-root','report'): args += ['--'+name,str(tmp_path/name)]
    with pytest.raises(SystemExit): cli['main'](args)


@NATIVE
@pytest.mark.skipif(os.environ.get('COLLECTIGEN_TEST_REGISTRY_ASYNCIO') is None,
    reason='Explicit host/runtime asyncio expectation required')
def test_native_registry_stdlib_import_compares_ordinary_and_exact_candidate(tmp_path):
    expected = os.environ['COLLECTIGEN_TEST_REGISTRY_ASYNCIO']
    assert expected in ('ready','access_denied')
    jobs = BackgroundJobManager(); results = []
    try:
        for registry in (False,True):
            workspace = ac.AppContainerWorkspace(tmp_path,'registry' if registry else 'ordinary')
            stage = workspace.directory/'runtime'
            shutil.copytree(Path(common.RUNTIME),stage,dirs_exist_ok=True)
            probe = workspace.directory/'inputs/imports.py'
            probe.write_text('''import importlib,json,sys
from pathlib import Path
rows=[]
for name in ('socket','_overlapped','asyncio.coroutines'):
    try:
        importlib.import_module(name)
        row={'module':name,'status':'imported'}
    except BaseException as error:
        row={'module':name,'status':'held','error_kind':type(error).__name__,
            'winerror':getattr(error,'winerror',None),'errno':getattr(error,'errno',None)}
    rows.append(row)
Path('imports.json').write_text(json.dumps({'python_version':list(sys.version_info[:3]),'imports':rows}),encoding='utf-8')
''',encoding='utf-8')
            selected = (probe,stage/'python.exe',stage/'DLLs/_overlapped.pyd',
                stage/'Lib/asyncio/__init__.py',stage/'Lib/asyncio/windows_events.py',Path(__file__),Path(policy.__file__))
            before = {path:_sha(path.read_bytes()) for path in selected}
            service = TrainingProcessService(); owners = []
            plan = service.prepare(workspace.directory/'runs','imports',
                (str(stage/'python.exe'),'-I','-S','-B',str(probe)),inputs=selected,
                preview_fingerprint=_sha(_bytes({'registry_read':registry,'expected_asyncio':expected})),timeout_seconds=30)
            with ac.AppContainerProfile(workspace,plan) as profile:
                profile.grant_staging(stage); profile.grant_staging(workspace.directory/'inputs')
                audit = policy.LoadingPolicy(profile) if registry else None
                def backend(name):
                    owner = policy.WindowsRegistryReadJob(name,profile,audit) if registry else ac.WindowsAppContainerJob(name,profile)
                    owners.append(owner); return owner
                service.backend = backend
                result = service.execute(plan,plan.fingerprint,jobs)
                assert result.status == 'exited_unverified' and result.exit_code == 0 and result.tree_stopped
                assert len(owners) == 1 and len(owners[0].token_checks) == 2
                data = json.loads((plan.destination/'work/imports.json').read_bytes())
                rows = [{'module':name,'status':'imported'} for name in ('socket','_overlapped','asyncio.coroutines')]
                if registry and expected == 'access_denied':
                    rows[1:] = [{'module':name,'status':'held','error_kind':'PermissionError','winerror':10013,'errno':13}
                        for name in ('_overlapped','asyncio.coroutines')]
                assert data['imports'] == rows
                if audit:
                    assert [row['boundary'] for row in audit.boundaries] == list(base.BOUNDARIES[:3])
                    with pytest.raises(TrainingProcessError): audit.receipt()
                results.append({'registry_read':registry,'observations':data,'root_tokens':owners[0].token_checks,
                    'boundaries':audit.boundaries if audit else [],'process_fingerprint':plan.fingerprint})
            assert (workspace.directory/ac.DELETED).is_file() and not jobs.active()
            assert before == {path:_sha(path.read_bytes()) for path in selected}
        (tmp_path/'asyncio-controls.json').write_bytes(_bytes({'expected_asyncio':expected,'results':results,
            'full_loading_verified':False,'offline_execution_verified':False,'execution_ready':False}))
    finally: jobs.shutdown()


@NATIVE
def test_generated_dll_read_load_and_missing_controls_have_exact_results(tmp_path):
    jobs = BackgroundJobManager(); results = []
    try:
        for registry in (False,True):
            for operation,missing,expected in (('read',False,0),('load_library',False,0),('load_library',True,126)):
                workspace = ac.AppContainerWorkspace(tmp_path,('registry' if registry else 'ordinary')+'-'+str(len(results)))
                stage = workspace.directory/'runtime'
                library = stage/'generated.dll'; library.write_bytes(library_bytes())
                probe = stage/'probe.exe'; probe.write_bytes(executable(operation,
                    stage/'missing.dll' if missing else library,explicit_directory=False))
                before = {path:_sha(path.read_bytes()) for path in (library,probe)}
                service = TrainingProcessService()
                plan = service.prepare(workspace.directory/'runs','dll',(str(probe),),
                    inputs=(probe,library,Path(__file__),Path(policy.__file__),Path(executable.__code__.co_filename)),
                    preview_fingerprint=_sha(_bytes({'policy':policy.PROFILE if registry else ac.PROFILE,
                        'operation':operation,'missing':missing})),timeout_seconds=20)
                owners = []
                with ac.AppContainerProfile(workspace,plan) as profile:
                    profile.grant_staging(stage)
                    audit = policy.LoadingPolicy(profile) if registry else None
                    def backend(name):
                        owner = policy.WindowsRegistryReadJob(name,profile,audit) if registry else ac.WindowsAppContainerJob(name,profile)
                        owners.append(owner); return owner
                    service.backend = backend
                    result = service.execute(plan,plan.fingerprint,jobs)
                    assert result.status == ('failed' if missing else 'exited_unverified')
                    assert result.exit_code == expected and result.tree_stopped
                    assert len(owners) == 1 and len(owners[0].token_checks) == 2
                    results.append({'registry_read':registry,'operation':operation,'missing':missing,
                        'exit_code':result.exit_code,'tree_stopped':True,'root_tokens':owners[0].token_checks})
                assert (workspace.directory/ac.DELETED).is_file()
                assert before == {path:_sha(path.read_bytes()) for path in before}
        assert not jobs.active()
        (tmp_path/'dll-controls.json').write_bytes(_bytes({'results':results,'execution_ready':False}))
    finally: jobs.shutdown()


@NATIVE
def test_native_registry_root_child_preserve_lpac_file_controls(tmp_path,monkeypatch):
    monkeypatch.setattr(base,'LoadingPolicy',policy.LoadingPolicy)
    monkeypatch.setattr(base,'WindowsLpacJob',policy.WindowsRegistryReadJob)
    lpac_tests.test_lpac_root_and_child_deny_default_package_access_with_live_positive_control(tmp_path,monkeypatch)


@NATIVE
def test_native_registry_root_child_network_file_and_recovery_controls(tmp_path,monkeypatch):
    audits = []
    class Owner(policy.WindowsRegistryReadJob):
        def __init__(self,name,profile):
            audit = policy.LoadingPolicy(profile); audits.append(audit)
            super().__init__(name,profile,audit)
        def close(self):
            audit = self.loading_policy
            if len(audit.boundaries) == 4 and self.active() == 0 and self.poll() == 0:
                audit.check('after_exit')
            super().close()
    monkeypatch.setattr(ac,'WindowsAppContainerJob',Owner)
    generator = common.staged.__wrapped__(tmp_path)
    staged = next(generator)
    try: common.exercise_native_network_files(staged,tmp_path,
        expected_network=[{'error':10013,'stage':'socket'}]*4)
    finally:
        with pytest.raises(StopIteration): next(generator)
    assert len(audits) == 1
    (tmp_path/'registry-network-policy.json').write_bytes(_bytes(audits[0].receipt()))


@NATIVE
@pytest.mark.parametrize('failure',['cancel','observer'])
def test_native_registry_cancel_or_observer_failure_stops_tree(tmp_path,monkeypatch,failure):
    audits = []
    def owner(name,profile):
        audit = policy.LoadingPolicy(profile); audits.append(audit)
        return policy.WindowsRegistryReadJob(name,profile,audit)
    monkeypatch.setattr(ac,'WindowsAppContainerJob',owner)
    generator = common.staged.__wrapped__(tmp_path); staged = next(generator)
    try: common.test_failed_or_cancelled_start_stops_owned_tree_and_cleans_profile(staged,failure,monkeypatch)
    finally:
        with pytest.raises(StopIteration): next(generator)
    assert len(audits) == 1
    with pytest.raises(TrainingProcessError): audits[0].receipt()
