from copy import deepcopy
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from core import training_appcontainer as ac
from core import training_offline_policy as policy
from core.background_jobs import BackgroundJobManager
from core.training_process import TrainingProcessError, TrainingProcessService, _bytes, _sha
from tests.test_training_appcontainer import DiagnosticObserver

RUNTIME = os.environ.get('COLLECTIGEN_TEST_APPCONTAINER_RUNTIME')
NATIVE = pytest.mark.skipif(os.name != 'nt' or not RUNTIME, reason='Explicit public Python runtime required for native LPAC qualification')
FIXTURE = Path(__file__).with_name('training_lpac_fixture.py')


def fake_api(monkeypatch, sids=(), *, error=0, count=None, null=False, invalid=(), free_fail=False):
    array = (policy.SidAndAttributes * max(1,len(sids)))(*[policy.SidAndAttributes(value,0) for value in sids])
    freed = []
    def query(length, rows):
        C.cast(length,C.POINTER(W.DWORD))[0] = len(sids) if count is None else count
        if not null: C.cast(rows,C.POINTER(C.POINTER(policy.SidAndAttributes)))[0] = C.cast(array,C.POINTER(policy.SidAndAttributes))
        return error
    def free(heap, flags, pointer):
        freed.append(C.cast(pointer,W.LPVOID).value if not isinstance(pointer,int) else pointer)
        return not free_fail
    api = {'firewallapi':SimpleNamespace(NetworkIsolationGetAppContainerConfig=query),
        'kernel32':SimpleNamespace(GetProcessHeap=lambda:77,HeapFree=free),
        'advapi32':SimpleNamespace(IsValidSid=lambda sid:bool(sid) and sid not in invalid,
                                  EqualSid=lambda one,two:one == two)}
    monkeypatch.setattr(policy,'_apis',lambda:api)
    return array,freed


@pytest.mark.parametrize('sids,expected',[((),False),((9,10),False),((8,),True),((8,8),True)])
def test_native_config_membership_keeps_other_sids_private_and_frees_all_memory(monkeypatch,sids,expected):
    array,freed = fake_api(monkeypatch,sids)
    assert policy.loopback_exempt(8) is expected
    assert freed == [*sids,C.addressof(array)]


@pytest.mark.parametrize('fault',['error','null','invalid','free'])
def test_native_config_failure_never_becomes_clean_policy(monkeypatch,fault):
    array,freed = fake_api(monkeypatch,(9,),error=5 if fault == 'error' else 0,
        null=fault == 'null',invalid=(9,) if fault == 'invalid' else (),free_fail=fault == 'free')
    with pytest.raises(TrainingProcessError): policy.loopback_exempt(8)
    assert freed == ([] if fault == 'null' else [9,C.addressof(array)])


def test_native_config_oversize_and_noninteger_bounds_refuse_before_sid_access(monkeypatch):
    api = {'advapi32':SimpleNamespace(IsValidSid=lambda *_:pytest.fail('Bound first'))}
    for count in (True,-1,policy.MAX_EXEMPTIONS+1,1.0):
        with pytest.raises(TrainingProcessError): policy._exempt(count,object(),8,api)


@pytest.mark.parametrize('error',[0,5])
def test_invalid_native_count_cleanup_never_traverses_unbounded_buffer(monkeypatch,error):
    array,freed = fake_api(monkeypatch,(9,),count=policy.MAX_EXEMPTIONS+1,error=error)
    with pytest.raises(TrainingProcessError): policy.loopback_exempt(8)
    assert freed == [C.addressof(array)]


@pytest.mark.parametrize('change',[{'least_privileged':False},{'capability_count':1},{'sid':'other'},
    {'low_integrity':False},{'appcontainer':False}])
def test_lpac_token_mismatch_never_qualifies(monkeypatch,change):
    monkeypatch.setattr(ac,'token_profile',lambda *a,**k:{'appcontainer':True,'capability_count':0,
        'sid':'expected','low_integrity':True,'least_privileged':True,**change})
    with pytest.raises(TrainingProcessError): policy.require_lpac(123,'expected')


def bound_policy(monkeypatch):
    profile = SimpleNamespace(validate=lambda:None,sid=8,created={'sid':'expected'},plan=SimpleNamespace(fingerprint='a'*64))
    monkeypatch.setattr(policy,'loopback_exempt',lambda sid:False)
    value = policy.LoadingPolicy(profile)
    token = {'profile':ac.PROFILE,'appcontainer':True,'capability_count':0,
        'sid_sha256':_sha(b'expected'),'low_integrity':True,'policy':policy.PROFILE,'least_privileged':True,
        'token_control':policy.TOKEN_CONTROL}
    value.root_tokens = [token,token]; value.member_tokens = (token,token)
    return value


@pytest.mark.parametrize('phase',policy.BOUNDARIES)
def test_exemption_or_unavailable_host_policy_stops_at_every_boundary(monkeypatch,phase):
    audit = bound_policy(monkeypatch)
    for previous in policy.BOUNDARIES[:policy.BOUNDARIES.index(phase)]: audit.check(previous)
    monkeypatch.setattr(policy,'loopback_exempt',lambda sid:True)
    with pytest.raises(TrainingProcessError,match='exemption'): audit.check(phase)
    with pytest.raises(TrainingProcessError,match='incomplete'): audit.receipt()


@pytest.mark.parametrize('fault',['order','missing','changed','numeric_false','lpac','tokens','authority','binding'])
def test_policy_receipts_reject_omission_reordering_and_substitution(monkeypatch,fault):
    audit = bound_policy(monkeypatch)
    if fault == 'order':
        with pytest.raises(TrainingProcessError,match='order'): audit.check('before_resume')
        return
    for phase in policy.BOUNDARIES: audit.check(phase)
    value = deepcopy(audit.receipt())
    if fault == 'missing': value['boundaries'].pop()
    elif fault == 'changed': value['boundaries'][2]['loopback_exempt'] = True
    elif fault == 'numeric_false': value['boundaries'][0]['loopback_exempt'] = 0
    elif fault == 'lpac': value['root_tokens'][0]['least_privileged'] = False
    elif fault == 'tokens': value['member_tokens'].pop()
    elif fault == 'authority': value['broker_isolation_verified'] = True
    else: value['process_fingerprint'] = 'b'*64
    with pytest.raises(TrainingProcessError): policy.validate_receipt(value,'a'*64,_sha(b'expected'),2)


def test_lpac_creation_and_root_checks_preserve_separate_base_evidence(monkeypatch):
    audit = bound_policy(monkeypatch); audit.root_tokens = []
    owner = object.__new__(policy.WindowsLpacJob)
    owner.loading_policy = audit; owner.profile = audit.profile
    owner.all_packages_policy = W.DWORD(1); owner.process = 123; owner.token_checks = []
    base_token = {'base':'token'}; lpac_token = {'lpac':'token'}
    monkeypatch.setattr(ac.WindowsAppContainerJob,'creation_attributes',lambda self:((0x20009,'capabilities'),))
    monkeypatch.setattr(ac.WindowsAppContainerJob,'spawn_suspended',lambda self,*args:self.token_checks.append(base_token))
    monkeypatch.setattr(ac.WindowsAppContainerJob,'resume',lambda self:self.token_checks.append(base_token))
    monkeypatch.setattr(policy,'require_lpac',lambda process,sid:lpac_token)
    attributes = owner.creation_attributes()
    assert attributes[0] == (0x20009,'capabilities')
    assert attributes[1][0] == 0x2000f and attributes[1][1].value == 1
    owner.spawn_suspended((),None,{})
    owner.resume()
    assert owner.token_checks == [base_token,base_token]
    assert audit.root_tokens == [lpac_token,lpac_token]
    assert [row['boundary'] for row in audit.boundaries] == list(policy.BOUNDARIES[:3])


@pytest.mark.parametrize('member_count',[True,-1,0,9,10**9])
def test_receipt_binding_is_bounded_before_allocating_token_rows(member_count):
    with pytest.raises(TrainingProcessError): policy.validate_receipt({},'a'*64,'b'*64,member_count)


@pytest.mark.parametrize('fault',['valid','ordinary','positive_denied','api','size','privilege','granted','status'])
def test_package_access_controls_require_successful_api_and_exact_positive_result(monkeypatch,fault):
    descriptors = []; released = []; handles = []
    def duplicate(token,access,security,level,kind,result):
        assert (token,access,security,level,kind) == (123,8,None,2,2)
        C.cast(result,C.POINTER(W.HANDLE))[0] = 456
        return True
    def convert(text,revision,result,size):
        assert revision == 1 and size is None
        descriptors.append(text); C.cast(result,C.POINTER(W.LPVOID))[0] = len(descriptors)
        return True
    def access(descriptor,token,desired,mapping,privileges,size,granted,allowed):
        assert token.value == 456 and desired == 1
        good = len(descriptors) == 2
        if fault == 'ordinary': good = True
        elif fault == 'positive_denied': good = False
        C.cast(size,C.POINTER(W.DWORD))[0] = 4097 if fault == 'size' else 8
        W.DWORD.from_buffer(privileges).value = int(fault == 'privilege')
        C.cast(granted,C.POINTER(W.DWORD))[0] = 2 if fault == 'granted' else int(good)
        C.cast(allowed,C.POINTER(W.BOOL))[0] = 2 if fault == 'status' else int(good)
        return fault != 'api'
    api = {'advapi32':SimpleNamespace(DuplicateTokenEx=duplicate,
        ConvertStringSecurityDescriptorToSecurityDescriptorW=convert,AccessCheck=access),
        'kernel32':SimpleNamespace(LocalFree=lambda value:released.append(value.value),
            CloseHandle=lambda value:handles.append(value.value))}
    monkeypatch.setattr(policy,'_token_apis',lambda:api)
    sid = 'S-1-15-2-1-2-3-4-5-6-7'
    if fault in ('valid','ordinary'):
        assert policy.token_package_access(123,sid) is (fault == 'valid')
        assert descriptors == ['O:SYG:SYD:(A;;0x1;;;WD)(A;;0x1;;;'+package+')' for package in ('S-1-15-2-1',sid)]
    else:
        with pytest.raises((OSError,TrainingProcessError)): policy.token_package_access(123,sid)
    assert handles == [456] and released == list(range(1,len(descriptors)+1))


@NATIVE
@pytest.mark.skipif(os.environ.get('COLLECTIGEN_TEST_LPAC_READY') != '1',
    reason='Full LPAC fixture requires a separately passing staged-interpreter startup gate')
def test_lpac_root_and_child_deny_default_package_access_with_live_positive_control(tmp_path,monkeypatch):
    shared = tmp_path/'generated-shared'; shared.mkdir()
    source = shared/'resource.txt'; source.write_bytes(b'generated shared resource')
    # Grant only this newly generated tree to ordinary AppContainers. Never
    # alter installed resources, exemptions, firewall policy or user libraries.
    ac._grant_owned_directory(shared,'S-1-15-2-1',writable=False)
    jobs = BackgroundJobManager()
    evidence = []
    native_errors = []
    for name in ('require_lpac','loopback_exempt'):
        function = getattr(policy,name)
        def checked(*args,_function=function,_name=name,**kwargs):
            try: return _function(*args,**kwargs)
            except BaseException as error:
                native_errors.append((_name,repr(error)))
                raise
        monkeypatch.setattr(policy,name,checked)
    try:
        for lpac in (False,True):
            workspace = ac.AppContainerWorkspace(tmp_path,'lpac' if lpac else 'ordinary')
            shutil.copytree(Path(RUNTIME),workspace.directory/'runtime',dirs_exist_ok=True)
            probe = workspace.directory/'inputs'/FIXTURE.name; shutil.copyfile(FIXTURE,probe)
            config = workspace.directory/'inputs'/'config.json'
            config.write_bytes(_bytes({'shared':str(source)}))
            service = TrainingProcessService()
            plan = service.prepare(workspace.directory/'runs','probe',
                (str(workspace.directory/'runtime/python.exe'),'-I','-S','-B',str(probe),str(config),'root'),
                inputs=(probe,config),preview_fingerprint=_sha(_bytes({'lpac':lpac})),timeout_seconds=30)
            class Observer:
                checked = False
                def poll(self,plan,owner,cancel):
                    work = plan.destination/'work'
                    if self.checked or not all((work/(role+'.json')).exists() for role in ('root','child')): return
                    tokens = owner.observe_tokens()
                    assert 2 <= len(tokens) <= 8
                    rows = [json.loads((work/(role+'.json')).read_bytes()) for role in ('root','child')]
                    # The public runtime launcher may add observed intermediary
                    # processes. Require both fixture roles and verify every token.
                    assert {row['pid'] for row in rows} <= owner.process_ids()
                    assert all(row['shared_access'] is (not lpac) for row in rows)
                    self.checked = True
                    (work/'continue').write_bytes(b'generated')
                def finish(self,plan):
                    assert self.checked
                    return _sha(b'generated LPAC access controls')
            observer = Observer()
            diagnostic = DiagnosticObserver(observer)
            with ac.AppContainerProfile(workspace,plan) as profile:
                profile.grant_staging(workspace.directory/'runtime')
                profile.grant_staging(workspace.directory/'inputs')
                audit = policy.LoadingPolicy(profile) if lpac else None
                service.backend = lambda name: policy.WindowsLpacJob(name,profile,audit) if lpac else ac.WindowsAppContainerJob(name,profile)
                result = service.execute(plan,plan.fingerprint,jobs,running_observer=diagnostic)
                assert result.status == 'exited_unverified' and result.exit_code == 0, (result.message,diagnostic.errors,native_errors)
                assert result.tree_stopped and observer.checked
                if audit:
                    audit.check('after_exit'); evidence.append(audit.receipt())
            assert (workspace.directory/ac.DELETED).is_file()
        assert not jobs.active() and source.read_bytes() == b'generated shared resource'
        (tmp_path/'lpac-evidence.json').write_bytes(_bytes({'ordinary_access_allowed':True,
            'lpac_access_denied':True,'root_and_child_observed':True,'policy':evidence[0]}))
    finally:
        jobs.shutdown()


@NATIVE
def test_native_minimal_interpreter_startup_records_exact_lpac_readiness_or_hold(tmp_path):
    expected = os.environ.get('COLLECTIGEN_TEST_LPAC_STARTUP','ready')
    assert expected in ('ready','access_denied')
    jobs = BackgroundJobManager(); results = []
    try:
        for lpac in (False,True):
            workspace = ac.AppContainerWorkspace(tmp_path,'lpac' if lpac else 'ordinary')
            shutil.copytree(Path(RUNTIME),workspace.directory/'runtime',dirs_exist_ok=True)
            service = TrainingProcessService()
            plan = service.prepare(workspace.directory/'runs','startup',
                (str(workspace.directory/'runtime/python.exe'),'-I','-S','-B','-c',
                 "open('ready','wb').write(b'generated')"),
                inputs=(),preview_fingerprint=_sha(_bytes({'minimal_lpac_startup':lpac})),timeout_seconds=20)
            controls = []
            class OrdinaryControl(ac.WindowsAppContainerJob):
                def resume(self):
                    controls.append(ac.token_profile(self.process,include_lpac=True)['least_privileged'])
                    super().resume()
            with ac.AppContainerProfile(workspace,plan) as profile:
                profile.grant_staging(workspace.directory/'runtime')
                audit = policy.LoadingPolicy(profile) if lpac else None
                service.backend = lambda name:policy.WindowsLpacJob(name,profile,audit) if lpac else OrdinaryControl(name,profile)
                result = service.execute(plan,plan.fingerprint,jobs)
                assert result.tree_stopped and not jobs.active(),result.message
                ready = plan.destination/'work/ready'
                if lpac and expected == 'access_denied':
                    assert result.status == 'failed' and result.exit_code == 0xC0000022,result.message
                    assert not ready.exists()
                    assert [row['boundary'] for row in audit.boundaries] == list(policy.BOUNDARIES[:3])
                    assert len(audit.root_tokens) == 2 and all(row['least_privileged'] is True for row in audit.root_tokens)
                    with pytest.raises(TrainingProcessError): audit.receipt()
                else:
                    assert result.status == 'exited_unverified' and result.exit_code == 0,result.message
                    assert ready.read_bytes() == b'generated'
                if not lpac: assert controls == [False]
                results.append({'least_privileged_requested':lpac,'status':result.status,'exit_code':result.exit_code,
                    'tree_stopped':result.tree_stopped,'ready_marker':ready.exists(),
                    'root_tokens':audit.root_tokens if audit else [],'boundaries':audit.boundaries if audit else []})
            assert (workspace.directory/ac.DELETED).is_file()
        (tmp_path/'startup-evidence.json').write_bytes(_bytes({'schema_version':1,
            'status':'lpac_staged_interpreter_access_denied_before_ready' if expected == 'access_denied' else 'minimal_startup_checked',
            'controls':results,'full_lpac_loading_verified':False,'offline_execution_verified':False,'execution_ready':False}))
    finally:
        jobs.shutdown()
