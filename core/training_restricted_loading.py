"""Compose staged generated loading, restricted ownership and fresh receipts."""
from __future__ import annotations
import os
from pathlib import Path
from uuid import uuid4

from . import training_appcontainer as ac
from . import training_offline_policy as offline_policy
from . import training_registry_policy as registry_policy
from . import training_wfp as wfp
from . import training_wfp_policy as wfp_policy
from . import training_runtime_staging as staging
from . import training_restricted_loading_contract as contract
from . import training_runtime_qualification as runtime
from .training_file_inventory import SoftwareInventoryService
from .training_native_observation import NativeModuleObserver, verify_observation
from .training_preflight import ContainedRuntimeQualificationService, PreflightReply
from .training_process import TrainingProcessService, TrainingProcessError, TrainingRunJournal, _bytes, _sha, _read, _write_new

STAGE_WORKER = runtime.ROOT/'tools/training_restricted_stage_worker.py'
PROBE = runtime.ROOT/'tools/training_restricted_loading_probe.py'
FALSE_FLAGS = contract.FALSE_FLAGS


def same_packet(value, expected):
    # Python equality treats True as 1. JSON wire versions and counts must not.
    return type(value) is dict and _bytes(value) == _bytes(expected)


class StageReply(PreflightReply):
    bytes_message = 'Staging verified software and generated components'
    def decode(self,value,plan):
        if type(value) is not dict: raise ValueError('restricted_stage_reply')
        originals = {row['role']:row['manifest_sha256'] for row in self.request['originals']}
        if self.request['operation'] == 'restricted_recheck':
            if not same_packet(value,{'schema_version':1,'status':'originals_checked','originals':originals}): raise ValueError('restricted_recheck_reply')
        else:
            fields = {'schema_version','profile','binding','binding_sha256','staged','request','request_sha256','status'}
            if set(value) != fields or value['status'] != 'staged' or value['profile'] != contract.PROFILE or type(value['schema_version']) is not int or value['schema_version'] != 1:
                raise ValueError('restricted_stage_reply')
            bound = value['binding']
            if type(bound) is not dict: raise ValueError('restricted_stage_binding')
            expected_binding = {'profile':contract.PROFILE,'source_revision':runtime.SOURCE_REVISION,
                'originals':originals,'source':bound.get('source'),
                'source_files_sha256':_sha(_bytes(self.request['source_files'])),
                'code':{row['name']:row['sha256'] for row in self.request['code']},
                'models':dict(runtime.model_loading.FIXTURE_SHA256)}
            if bound != expected_binding or type(bound['source']) is not str or not runtime.SHA.fullmatch(bound['source']) or value['binding_sha256'] != _sha(_bytes(bound)):
                raise ValueError('restricted_stage_binding')
            child = contract.validate_request(value['request'])
            if child['nonce'] != self.request['nonce'] or child['staging_binding_sha256'] != value['binding_sha256'] or value['request_sha256'] != _sha(_bytes(child)):
                raise ValueError('restricted_stage_request')
            if type(value['staged']) is not list or any(type(row) is not dict for row in value['staged']) or [row.get('role') for row in value['staged']] != ['environment','python_base','inputs']:
                raise ValueError('restricted_stage_roles')
            for row in value['staged']:
                if set(row) != {'role','schema_version','inventory_sha256','files','directories','bytes','scope'} or type(row['schema_version']) is not int or row['schema_version'] != 1 or row['scope'] != 'explicit_software_directory' or type(row['inventory_sha256']) is not str or not runtime.SHA.fullmatch(row['inventory_sha256']):
                    raise ValueError('restricted_stage_inventory')
                if any(type(row[key]) is not int or not 0 <= row[key] <= maximum for key,maximum in (('files',200000),('directories',200000),('bytes',staging.MAX_BYTES))):
                    raise ValueError('restricted_stage_inventory')
        return (value,)


class RestrictedObserver:
    def __init__(self,request,software,work):
        self.native = NativeModuleObserver(request,software,barrier=contract.FileBarrier(work))
        self.tokens = None
        self.root_checks = None
    def poll(self,plan,owner,cancel):
        if self.tokens is None and self.native.barrier.read(0) is not None:
            self.tokens = owner.observe_tokens()
            if not self.tokens or len(owner.token_checks) != 2: raise TrainingProcessError('Restricted process token evidence is missing.')
            self.root_checks = tuple(owner.token_checks)
        self.native.poll(plan,owner,cancel)
    def finish(self,plan):
        if not self.tokens: raise TrainingProcessError('Restricted process tokens were not observed.')
        return self.native.finish(plan)
    def close(self): self.native.close()


def _close_owned(observer, profile, wfp_owner, backend):
    """Keep policy/profile recovery reachable even when observer shutdown fails.

    Nested finally blocks also retain original errors in the exception chain.
    An unknown live tree retains its profile lease and persistent blocks.
    """
    cleanup = deleted = None
    try:
        observer.close()
    finally:
        try:
            if not profile.owner_active:
                try:
                    if wfp_owner is not None:
                        if backend.transaction_uncertain:
                            backend.close()
                            backend = wfp.WindowsBackend()
                            backend.bind(wfp_owner.plan)
                            wfp_owner.backend = backend
                        deleted = wfp_owner.cleanup()
                    cleanup = profile.cleanup()
                finally:
                    profile.close()
        finally:
            if backend is not None:
                backend.close()
    return cleanup, deleted


class ContainedRestrictedLoadingService:
    def __init__(self):
        self.helpers = ContainedRuntimeQualificationService()
        self.process = TrainingProcessService()
        self.profile = None

    def qualify(self,source,environment,python_base,root,jobs,*,profile='kohya-uv-45088f04',should_cancel=None,progress=None,least_privileged=False,registry_read=False,wfp_candidate=False):
        if (any(type(value) is not bool for value in (least_privileged,registry_read,wfp_candidate))
                or ((registry_read or wfp_candidate) and not least_privileged) or (registry_read and wfp_candidate)):
            raise TrainingProcessError('Choose an explicit restricted loading policy.')
        policy_module = registry_policy if registry_read else offline_policy
        root = Path(os.path.abspath(root))
        software_paths = tuple(Path(os.path.abspath(path)) for path in (source,environment,python_base))
        if any(root.is_relative_to(path) for path in software_paths): raise TrainingProcessError('Keep restricted work outside selected software.')
        options = {'should_cancel':should_cancel,'progress':progress}
        inspection,prepared,parser,first_receipt = self.helpers.preflight(*software_paths[:2],root,jobs,
            profile=profile,prepare=True,python_base=software_paths[2],synthetic_model_loading=True,**options)
        if prepared is None or not inspection.probe_ready: raise TrainingProcessError('Resolve trainer prerequisites before restricted qualification.')
        workspace = ac.AppContainerWorkspace(root,'restricted-'+uuid4().hex)
        input_root = Path(parser['source']).parent
        originals = [{'role':role,'root':row.root,'manifest':row.manifest_path,'manifest_sha256':row.manifest_sha256}
                     for role,row in zip(('environment','python_base'),prepared.inventories)]
        code = [(input_root/name,name) for name in (runtime.MODEL_LOADING_BUNDLE,runtime.MODEL_LOADING_CATALOG.name,runtime.PROBE.name)]
        code.append((PROBE,PROBE.name))
        request = {'schema_version':1,'nonce':uuid4().hex,'operation':'restricted_stage',
            'workspace':str(workspace.directory),'workspace_identity':list(workspace.identity),
            'workspace_children':{name:list(identity) for name,identity in workspace.children.items()},
            'originals':originals,'source':parser['source'],
            'source_files':sorted([{'name':Path(item.path).relative_to(Path(parser['source'])).as_posix(),'bytes':item.state[2],'sha256':item.sha256}
                for item in prepared.inputs if Path(item.path).is_relative_to(Path(parser['source']))],key=lambda row:row['name']),
            'code':[{'path':str(path),'name':name,'sha256':_sha(_read(path,32*1024**2))} for path,name in code]}
        extra = (Path(staging.__file__),Path(contract.__file__),Path(ac.__file__),PROBE)
        staged,stage_receipt = self.helpers._run(request,root,jobs,worker=STAGE_WORKER,extra_code=extra,
            reply_type=StageReply,timeout_seconds=staging.MAX_SECONDS,**options)
        child = staged['request']; inputs = workspace.directory/'inputs'
        if _read(inputs/'restricted-request.json') != _bytes(child): raise TrainingProcessError('Staged request changed.')
        expected_paths = {'source':str(inputs/'source'),'model_inputs':str(inputs/'models'),
            'code_bundle':str(inputs/runtime.MODEL_LOADING_BUNDLE),'catalog':str(inputs/runtime.MODEL_LOADING_CATALOG.name),
            'guard':str(inputs/runtime.PROBE.name)}
        if any(child[key] != value for key,value in expected_paths.items()) or child['source_revision'] != runtime.SOURCE_REVISION:
            raise TrainingProcessError('Staged input scope changed.')
        inventories = []
        for role in ('environment','python_base','inputs'):
            folder = inputs if role == 'inputs' else workspace.directory/'runtime'/role
            manifest = workspace.directory/(role+'-inventory.json')
            captured = SoftwareInventoryService.load(folder,manifest)
            expected = next(row for row in staged['staged'] if row['role'] == role)
            if expected != {'role':role,**captured.summary()}: raise TrainingProcessError('Staged inventory receipt changed.')
            inventories.append((role,captured,manifest))
        if child['runtime_roots'] != {role:item.root for role,item,_ in inventories[:2]}: raise TrainingProcessError('Staged runtime scope changed.')
        command = (str(workspace.directory/'runtime/python_base/python.exe'),'-I','-S','-B',str(inputs/PROBE.name),str(inputs/'restricted-request.json'))
        policy_inputs = (Path(offline_policy.__file__),) if least_privileged else ()
        if registry_read:
            policy_inputs += (Path(registry_policy.__file__),Path(ac.__file__),Path(contract.__file__),Path(__file__))
        if wfp_candidate:
            policy_inputs += tuple(Path(module.__file__) for module in (wfp,wfp_policy,registry_policy,ac,contract))+(Path(__file__),)
        preview_binding = _sha(_bytes({'staging':staged['binding_sha256'],'policy':wfp.POLICY if wfp_candidate else policy_module.PROFILE})) if least_privileged else staged['binding_sha256']
        plan = self.process.prepare(workspace.directory/'runs','loading',command,
            inputs=(inputs/PROBE.name,inputs/'restricted-request.json',*policy_inputs),
            inventories=[(item.root,manifest) for _,item,manifest in inventories],
            preview_fingerprint=preview_binding,timeout_seconds=600,should_cancel=should_cancel)
        observer = RestrictedObserver(child,[(role,item) for role,item,_ in inventories[:2]],plan.destination/'work')
        self.profile = ac.AppContainerProfile(workspace,plan)
        policy = policy_module.LoadingPolicy(self.profile) if least_privileged and not wfp_candidate else None
        wfp_backend = wfp_owner = wfp_job = wfp_installed = wfp_deleted = None
        created = _sha(_bytes(self.profile.created)); cleanup = None
        try:
            if wfp_candidate:
                wfp_backend = wfp.WindowsBackend()
                wfp_owner = wfp.Owner(self.profile,wfp_backend)
                wfp_installed = wfp_owner.install()
            for name in ('runtime','inputs'):
                count = sum(len(item.files)+len(item.directories) for role,item,_ in inventories if (role == 'inputs') == (name == 'inputs'))
                self.profile.grant_staging(workspace.directory/name,max_entries=min(200000,count+2))
            def create_process(name):
                nonlocal wfp_job
                if wfp_candidate:
                    wfp_job = wfp_policy.WindowsWfpJob(name,self.profile,wfp_owner)
                    return wfp_job
                return (registry_policy.WindowsRegistryReadJob(name,self.profile,policy)
                    if registry_read else offline_policy.WindowsLpacJob(name,self.profile,policy)
                    if policy is not None else ac.WindowsAppContainerJob(name,self.profile))
            self.process.backend = create_process
            result = self.process.execute(plan,plan.fingerprint,jobs,running_observer=observer,should_cancel=should_cancel)
            if policy is not None and result.status == 'exited_unverified' and result.exit_code == 0 and result.tree_stopped:
                policy.check('after_exit')
            if wfp_job is not None and result.status == 'exited_unverified' and result.exit_code == 0 and result.tree_stopped:
                wfp_job.check('after_exit')
        finally:
            cleanup,wfp_deleted = _close_owned(observer,self.profile,wfp_owner,wfp_backend)
        if result.status != 'exited_unverified' or result.exit_code != 0 or not result.tree_stopped:
            raise TrainingProcessError('Restricted loading did not finish; retain its owned recovery workspace.')
        measured = contract.read_packet(plan.destination/'work/restricted-result.json')
        checks = contract.validate_checks(measured['checks'])
        expected = {'schema_version':1,'profile':contract.PROFILE,'nonce':child['nonce'],
            'request_sha256':_sha(_bytes(child)),'checks':checks,'process_fingerprint':plan.fingerprint,
            'native_observation_sha256':_sha(_bytes(observer.native.receipt))}
        if not same_packet(measured,expected): raise TrainingProcessError('Restricted result binding changed.')
        native = verify_observation(plan,child,checks,measured['native_observation_sha256'])
        rows,tip = TrainingRunJournal(plan.destination).read()
        if tip != result.journal_tip or rows[-1]['details']['native_observation_sha256'] != measured['native_observation_sha256']:
            raise TrainingProcessError('Restricted process receipt changed.')
        recheck = {'schema_version':1,'nonce':uuid4().hex,'operation':'restricted_recheck','originals':originals}
        _,last_receipt = self.helpers._run(recheck,root,jobs,worker=STAGE_WORKER,extra_code=extra,
            reply_type=StageReply,timeout_seconds=600,**options)
        final,_,_,final_receipt = self.helpers.preflight(*software_paths[:2],root,jobs,profile=profile,**options)
        if final != inspection: raise TrainingProcessError('Original trainer inspection changed.')
        if cleanup != {'schema_version':1,'profile':ac.PROFILE,'created_sha256':created,'profile_deleted':True} or _read(workspace.directory/ac.CREATED) != _bytes(self.profile.created) or _read(workspace.directory/ac.DELETED) != _bytes(cleanup):
            raise TrainingProcessError('Restricted profile cleanup is unverified.')
        report = {'schema_version':1,'profile':contract.PROFILE,'status':'generated_restricted_loading_checked',
            'generated_model_loading_in_appcontainer_verified':True,'staging':staged,'native_observation':native,
            'checks':checks,'native_observation_sha256':measured['native_observation_sha256'],
            'process_fingerprint':plan.fingerprint,'journal_tip':tip,
            'input_verification_sha256':runtime.verified_receipt_hashes(plan),
            'appcontainer_created_sha256':created,'appcontainer_deleted_sha256':_sha(_bytes(cleanup)),
            'tokens':list(observer.tokens),'root_token_checks':list(observer.root_checks),
            'helper_receipt_sha256':[_sha(_bytes(value)) for value in (first_receipt,stage_receipt,last_receipt,final_receipt)],
            **{name:False for name in FALSE_FLAGS}}
        if policy is not None:
            report.update(schema_version=3 if registry_read else 2,
                profile=contract.REGISTRY_PROFILE if registry_read else contract.LPAC_PROFILE,
                least_privileged_policy=policy.receipt())
        if wfp_candidate:
            report.update(schema_version=4,profile=contract.WFP_PROFILE,
                least_privileged_policy=wfp_policy.loading_receipt(wfp_job,wfp_installed,wfp_deleted))
        if report['input_verification_sha256'] != rows[-1]['details']['input_verification_sha256']:
            raise TrainingProcessError('Restricted input verification receipts changed.')
        token = (wfp_policy.validate_token(observer.root_checks[0],_sha(self.profile.created['sid'].encode())) if wfp_candidate
            else registry_policy.validate_token(observer.root_checks[0],_sha(self.profile.created['sid'].encode()))
            if registry_read else ac.require_token({'appcontainer':True,'capability_count':0,
                'sid':self.profile.created['sid'],'low_integrity':True},self.profile.created['sid']))
        contract.validate_report(report,expected=report,token=token)
        _write_new(workspace.directory/'qualification.json',_bytes(report))
        saved = runtime._json(_read(workspace.directory/'qualification.json'))
        return contract.validate_report(saved,expected=report,token=token),workspace.directory
