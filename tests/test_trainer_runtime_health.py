"""Installation checks using generated software and injected processes only."""
from copy import deepcopy
from dataclasses import asdict
import hashlib
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from core import trainer_runtime_health as health
from core.training_process import (ProcessInput, TrainingProcessResult, TrainingProcessService,
                                   TrainingRunJournal, _write_new)
from core.training_verification import PHASES
from tools import trainer_runtime_health_worker as worker


VERSIONS = {'torch': '2.7.1', 'transformers': '4.44.2', 'safetensors': '0.5.3'}
ORIGINS = {'torch': 'environment/Lib/site-packages/torch/__init__.py',
    'torch._C': 'environment/Lib/site-packages/torch/_C.pyd',
    'transformers': 'environment/Lib/site-packages/transformers/__init__.py',
    'safetensors': 'environment/Lib/site-packages/safetensors/__init__.py',
    'safetensors._safetensors_rust': 'environment/Lib/site-packages/safetensors/_safetensors_rust.pyd',
    'sdxl_train_network': 'source/sdxl_train_network.py'}


def software(tmp_path):
    root = tmp_path / 'software'
    files = {path: b'# generated, never executed' for path in ORIGINS.values()}
    files.update({'python/python.exe': b'generated non-executable interpreter', 'python/Lib/os.py': b'# generated stdlib',
                  'source/LICENSE': b'generated attribution'})
    for name, version in VERSIONS.items():
        files[f'environment/Lib/site-packages/{name}-{version}.dist-info/METADATA'] = (
            f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n').encode()
    records = []
    for name, raw in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        records.append({'path': name, 'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'role': {'python': 'python', 'source': 'trainer', 'environment': 'dependency'}[name.split('/')[0]],
            'source_url': 'https://example.org/generated-software', 'license': 'generated-test'})
    profile = health.TrainerProfile.from_dict({'schema_version': 1, 'profile_id': 'generated-portable-runtime',
        'python': {'version': '3.11.14', 'executable': 'python/python.exe', 'source_url': 'https://example.org/python',
                   'source_sha256': 'a' * 64, 'license': 'Python'},
        'trainer': {'name': 'sd-scripts', 'revision': 'b' * 40, 'source_url': 'https://example.org/source',
                    'source_sha256': 'b' * 64, 'license': 'Apache-2.0'},
        'backend': {'name': 'torch', 'version': '2.7.1', 'platform': 'win_amd64'}, 'files': records})
    return root, profile


def native_result(request, plan, profile):
    return {'schema_version': 1, 'kind': health.RESULT_KIND, 'process_fingerprint': plan.fingerprint,
        'request_sha256': health.digest(request), 'profile_sha256': profile.sha256, 'python_version': '3.11.14',
        'packages': dict(VERSIONS), 'module_origins': dict(ORIGINS),
        'parser': {'module': 'sdxl_train_network', 'arguments': [], 'parsed': True},
        'cuda': {'available': False} if request['software']['observe_cuda'] else None, 'denials': []}


class FakeProcess:
    """Produces genuine journal/input receipt shapes, without spawning anything."""
    def __init__(self, profile, *, status='exited_unverified', stopped=True, alter=None, raises=False, active=False):
        self.profile, self.status, self.stopped, self.alter, self.raises = profile, status, stopped, alter, raises
        self.backend = SimpleNamespace(active_named=lambda _: active)
        self.calls = []

    def execute(self, plan, fingerprint, jobs, *, should_cancel=None):
        self.calls.append((plan, fingerprint, jobs, should_cancel))
        assert fingerprint == plan.fingerprint
        assert plan.command[1:6] == health.FLAGS and len(plan.command) == 8
        assert plan.environment_profile == 'local-processing-v1'
        assert should_cancel is None or not should_cancel()
        if self.raises: raise RuntimeError('arbitrary private exception must not escape')
        if self.status != 'exited_unverified' or not self.stopped:
            return TrainingProcessResult(self.status, plan.destination, 'generated', 1, self.stopped)
        (plan.destination / 'work').mkdir(parents=True)
        (plan.destination / 'events').mkdir()
        journal = TrainingRunJournal(plan.destination)
        receipt = TrainingProcessService._receipt(plan)
        tip = journal.append('reserved', {'plan': receipt, 'fingerprint': health.digest(receipt)}, '')
        tip = journal.append('starting', {}, tip)
        tip = journal.append('running', {}, tip)
        request = health.strict(Path(plan.command[-1]).read_bytes())
        native = native_result(request, plan, self.profile)
        if self.alter: self.alter(native, request, plan)
        _write_new(plan.destination / 'work/health-result.json', health.canonical(native))
        hashes = []
        for index, phase in enumerate(PHASES, 1):
            nonce = f'{index:032x}'
            selected = {'schema_version': 1, 'nonce': nonce, 'phase': phase, 'process_fingerprint': plan.fingerprint,
                        'inputs': [asdict(item) for item in plan.inputs], 'inventories': [asdict(item) for item in plan.inventories]}
            value = {'schema_version': 1, 'nonce': nonce, 'phase': phase, 'process_fingerprint': plan.fingerprint,
                     'request_sha256': health.digest(selected), 'status': 'verified'}
            _write_new(plan.destination / ('verification-' + phase + '.json'), health.canonical(value))
            hashes.append(health.digest(value))
        tip = journal.append('exited_unverified', {'exit_code': 0, 'tree_stopped': True,
            'input_verification_sha256': hashes}, tip)
        return TrainingProcessResult('exited_unverified', plan.destination, 'generated', 0, True, tip)


def fixture(tmp_path, **options):
    root, profile = software(tmp_path)
    runs = tmp_path / 'runs'; runs.mkdir()
    process = FakeProcess(profile, **options)
    jobs = object()
    return health.TrainerRuntimeHealthService(jobs, runs, process=process), root, profile, process, jobs


def test_callback_produces_bound_installation_only_stopped_readback(tmp_path):
    service, root, profile, process, jobs = fixture(tmp_path)
    observation = service(root, profile)
    result = service.last_result
    assert observation.healthy and result.status == 'healthy'
    assert process.calls[0][2] is jobs
    record = health.strict(result.receipt_path.read_bytes())
    assert hashlib.sha256(result.receipt_path.read_bytes()).hexdigest() == result.receipt_sha256
    assert record['software_before_sha256'] == record['software_after_sha256']
    assert record['request']['software']['profile_sha256'] == profile.sha256
    assert len(record['input_verification_sha256']) == 3
    assert record['process_journal_tip'] == result.outcome.journal_tip
    assert record['native']['cuda'] == {'available': False}
    assert 'readiness' not in record and 'execution_ready' not in record
    assert ProcessInput.capture(result.plan.command[-1]) == result.plan.inputs[-1]
    TrainingProcessService._verify_inputs(result.plan)


@pytest.mark.parametrize('status,stopped,wanted', [
    ('held', False, 'held'), ('cancelled', True, 'cancelled'), ('failed', True, 'failed'),
    ('interrupted', True, 'interrupted'), ('stopping', False, 'recovery_required'),
    ('exited_unverified', False, 'recovery_required'), ('failed', False, 'recovery_required')])
def test_non_success_never_publishes_health(tmp_path, status, stopped, wanted):
    service, root, profile, _, _ = fixture(tmp_path, status=status, stopped=stopped)
    result = service.check(root, profile)
    assert not result.health.healthy and result.status == wanted and result.receipt_path is None


def test_exception_after_process_invocation_retains_unknown_ownership(tmp_path):
    service, root, profile, _, _ = fixture(tmp_path, raises=True)
    result = service.check(root, profile)
    assert result.status == 'recovery_required' and not result.health.healthy
    assert 'private' not in result.health.details
    assert Path(result.plan.command[-1]).exists()


def test_cancellation_before_launch_and_during_final_check(tmp_path):
    service, root, profile, process, _ = fixture(tmp_path)
    service.should_cancel = lambda: True
    assert service.check(root, profile).status == 'cancelled'
    assert process.calls == []
    cancelled = False
    service.should_cancel = lambda: cancelled
    def stop(*_):
        nonlocal cancelled
        cancelled = True
    process.alter = stop
    result = service.check(root, profile)
    assert result.status == 'cancelled' and not result.health.healthy and result.receipt_path is None
    assert (result.plan.destination / 'work/health-result.json').exists()


@pytest.mark.parametrize('fault', ['profile', 'request', 'fingerprint', 'python', 'packages', 'origin',
    'native', 'parser', 'parser_boolean', 'denials', 'cuda', 'extra'])
def test_malformed_or_stale_native_result_rejected(tmp_path, fault):
    def alter(value, *_):
        if fault == 'profile': value['profile_sha256'] = 'f' * 64
        elif fault == 'request': value['request_sha256'] = 'f' * 64
        elif fault == 'fingerprint': value['process_fingerprint'] = 'f' * 64
        elif fault == 'python': value['python_version'] = '3.12.1'
        elif fault == 'packages': value['packages']['torch'] = '2.0.0'
        elif fault == 'origin': value['module_origins']['torch'] = 'source/sdxl_train_network.py'
        elif fault == 'native': value['module_origins']['torch._C'] = ORIGINS['torch']
        elif fault == 'parser': value['parser']['arguments'] = ['--train_data_dir', 'arbitrary']
        elif fault == 'parser_boolean': value['parser']['parsed'] = 1
        elif fault == 'denials': value['denials'] = ['file-read']
        elif fault == 'cuda': value['cuda'] = {'available': 'yes'}
        else: value['execution_ready'] = True
    service, root, profile, _, _ = fixture(tmp_path, alter=alter)
    result = service.check(root, profile)
    assert result.status == 'failed' and not result.health.healthy and result.receipt_path is None
    assert (result.plan.destination / 'work/health-result.json').exists()


def test_software_change_and_live_named_owner_rejected(tmp_path):
    service, root, profile, process, _ = fixture(tmp_path)
    process.alter = lambda *_: (root / ORIGINS['torch']).write_bytes(b'changed software')
    result = service.check(root, profile)
    assert not result.health.healthy and result.status == 'failed'
    second = tmp_path / 'second'; second.mkdir()
    service, root, profile, _, _ = fixture(second, active=True)
    assert not service(root, profile).healthy


def test_relocated_identical_software_requires_fresh_local_receipt(tmp_path):
    service, root, profile, process, _ = fixture(tmp_path)
    first = service.check(root, profile)
    relocated = tmp_path / 'relocated'; shutil.copytree(root, relocated)
    second = service.check(relocated, profile)
    assert first.health.healthy and second.health.healthy and len(process.calls) == 2
    assert first.plan.fingerprint != second.plan.fingerprint and first.receipt_sha256 != second.receipt_sha256
    one, two = (health.strict(item.receipt_path.read_bytes()) for item in (first, second))
    assert one['request']['software']['profile_sha256'] == two['request']['software']['profile_sha256']
    assert one['software_after_sha256'] != two['software_after_sha256']
    assert one['request']['software']['root'] != two['request']['software']['root']


@pytest.mark.parametrize('fault', ['command', 'worker', 'code', 'inventory', 'profile', 'contract_index', 'network', 'root'])
def test_request_cannot_choose_arbitrary_commands_roots_or_code(tmp_path, fault):
    service, root, profile, _, _ = fixture(tmp_path)
    _, request = service._prepare(root, profile)
    if fault == 'command': request['process']['command'][1] = '-c'
    elif fault == 'worker': request['process']['inputs'][1]['path'] = str(root / 'source/sdxl_train_network.py')
    elif fault == 'code': request['process']['inputs'][-1]['slot'] = 'core/arbitrary.py'
    elif fault == 'inventory': request['process']['inventories'][0]['root'] = str(root.parent)
    elif fault == 'profile': request['software']['profile_sha256'] = True
    elif fault == 'contract_index': request['process']['contract_input_index'] = 1
    elif fault == 'network': request['process']['environment_profile'] = 'diagnostic-offline-v1'
    else: request['workspace']['root'] = str(root / 'source')
    with pytest.raises(ValueError): health.validate_request(request)


def fake_native(root, *, cuda=False):
    parsed = []
    modules = {name: SimpleNamespace(__file__=str(root / path)) for name, path in ORIGINS.items()}
    for name, version in VERSIONS.items(): modules[name].__version__ = version
    modules['torch'].cuda = SimpleNamespace(is_available=lambda: cuda, current_device=lambda: 0,
        get_device_properties=lambda _: SimpleNamespace(name='Generated GPU', major=8, minor=9, total_memory=8 * 1024**3))
    modules['torch'].version = SimpleNamespace(cuda='12.8')
    modules['sdxl_train_network'].setup_parser = lambda: SimpleNamespace(parse_args=lambda arguments: parsed.append(arguments))
    def distribution(path):
        name, version = path.name.removesuffix('.dist-info').rsplit('-', 1)
        return SimpleNamespace(metadata={'Name': name}, version=version)
    system = SimpleNamespace(base_prefix=str(root / 'python'), executable=str(root / 'python/python.exe'), version_info=(3, 11, 14))
    return modules, distribution, system, parsed


@pytest.mark.parametrize('observe_cuda,cuda', [(False, False), (True, False), (True, True)])
def test_native_seam_checks_parser_and_reports_optional_actual_cuda(tmp_path, observe_cuda, cuda):
    service, root, profile, _, _ = fixture(tmp_path)
    service.observe_cuda = observe_cuda
    plan, request = service._prepare(root, profile)
    modules, distribution, system, parsed = fake_native(root, cuda=cuda)
    value = worker.observe(request, profile, plan.fingerprint, health, importer=modules.__getitem__,
                           distribution_at=distribution, system=system)
    assert parsed == [[]] and value['packages'] == VERSIONS
    assert value['cuda'] is None if not observe_cuda else value['cuda']['available'] is cuda


@pytest.mark.parametrize('fault', ['base', 'executable', 'python', 'metadata', 'module_version', 'origin', 'missing_native'])
def test_injected_native_seam_rejects_wrong_interpreter_versions_or_origins(tmp_path, fault):
    service, root, profile, _, _ = fixture(tmp_path)
    plan, request = service._prepare(root, profile)
    modules, distribution, system, parsed = fake_native(root)
    if fault == 'base': system.base_prefix = str(root)
    elif fault == 'executable': system.executable = str(root / 'environment/python.exe')
    elif fault == 'python': system.version_info = (3, 10, 14)
    elif fault == 'metadata': distribution = lambda _: SimpleNamespace(metadata={'Name': 'unrelated'}, version='1')
    elif fault == 'module_version': modules['torch'].__version__ = '1'
    elif fault == 'origin': modules['torch'].__file__ = str(root.parent / 'arbitrary.py')
    else: modules['torch._C'].__file__ = str(root / 'environment/Lib/site-packages/torch/missing.pyd')
    with pytest.raises(ValueError):
        worker.observe(request, profile, plan.fingerprint, health, importer=modules.__getitem__,
                       distribution_at=distribution, system=system)
    assert parsed == []


def test_metadata_is_bounded_exact_and_unchanged(tmp_path):
    _, root, profile, _, _ = fixture(tmp_path)
    selected = root / 'environment/Lib/site-packages/torch-2.7.1.dist-info/METADATA'
    selected.write_bytes(b'Name: torch\nVersion: altered\n')
    with pytest.raises(ValueError, match='metadata_changed'): health.packages_from_profile(root, profile)


def test_worker_main_uses_fixed_invocation_before_request_or_native(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(worker, 'bootstrap', lambda: SimpleNamespace(fixed_invocation=lambda argv, path: called.append((argv, path)) or False))
    monkeypatch.setattr(worker, 'run', lambda *_: pytest.fail('invalid invocation reached worker'))
    assert worker.main() == 2 and len(called) == 1


def test_real_reconstruction_rejects_reserved_request_substitution(tmp_path):
    service, root, profile, process, jobs = fixture(tmp_path)
    plan, request = service._prepare(root, profile)
    process.execute(plan, plan.fingerprint, jobs)
    bridge = worker.bootstrap()
    from core import training_process as process_module
    rebuilt = bridge.reconstruct_plan(request, plan.command[-1], process_module,
        work=plan.destination / 'work', interpreter=plan.command[0], worker=health.WORKER)
    assert rebuilt == plan
    altered = deepcopy(request); altered['software']['observe_cuda'] = False
    with pytest.raises(ValueError):
        bridge.reconstruct_plan(altered, plan.command[-1], process_module,
            work=plan.destination / 'work', interpreter=plan.command[0], worker=health.WORKER)


def test_worker_failure_is_bounded_and_never_writes_success(tmp_path, monkeypatch):
    service, root, profile, _, _ = fixture(tmp_path)
    plan, _ = service._prepare(root, profile)
    (plan.destination / 'work').mkdir(parents=True)
    bridge = worker.bootstrap()
    from core import training_process as process_module
    observed_bridge = SimpleNamespace(owned=lambda name: process_module if name == 'training_process' else None)
    monkeypatch.setattr(worker, '_FAILURE_CONTEXT', (observed_bridge, plan, process_module._directory(plan.destination / 'work')))
    monkeypatch.setattr(worker, 'bootstrap', lambda: SimpleNamespace(fixed_invocation=lambda *_: True))
    def fail(_): raise RuntimeError('private arbitrary path or prompt')
    monkeypatch.setattr(worker, 'run', fail)
    monkeypatch.setattr(worker.sys, 'argv', [str(health.WORKER), plan.command[-1]])
    assert worker.main() == 2
    raw = (plan.destination / 'work/health-failure.json').read_bytes()
    assert b'private' not in raw and len(raw) < 1024
    value = health.strict(raw)
    assert value['process_fingerprint'] == plan.fingerprint and value['code'] == 'runtime_failed'
    assert not (plan.destination / 'work/health-result.json').exists()


@pytest.mark.parametrize('fault', ['verification', 'journal_tip', 'journal_receipt'])
def test_health_requires_exact_stopped_journal_and_contained_verification(tmp_path, fault):
    service, root, profile, process, _ = fixture(tmp_path)
    original = process.execute
    def execute(*args, **kwargs):
        outcome = original(*args, **kwargs)
        if fault == 'verification':
            path = outcome.destination / 'verification-after-exit.json'
            value = health.strict(path.read_bytes()); value['request_sha256'] = 'f' * 64
            path.write_bytes(health.canonical(value))
        elif fault == 'journal_tip':
            outcome = TrainingProcessResult(outcome.status, outcome.destination, outcome.message, 0, True, 'f' * 64)
        else:
            path = outcome.destination / 'events/003.json'
            value = health.strict(path.read_bytes()); value['details']['input_verification_sha256'][0] = 'f' * 64
            path.write_bytes(health.canonical(value))
            outcome = TrainingProcessResult(outcome.status, outcome.destination, outcome.message, 0, True, health.digest(value))
        return outcome
    process.execute = execute
    result = service.check(root, profile)
    assert result.status == 'failed' and not result.health.healthy and result.receipt_path is None


@pytest.mark.parametrize('deny', [False, True])
def test_complete_worker_path_uses_exact_guard_and_never_clears_denials(tmp_path, monkeypatch, deny):
    from core import training_process as process_module
    service, root, profile, _, _ = fixture(tmp_path)
    plan, request = service._prepare(root, profile)
    (plan.destination / 'work').mkdir(parents=True)
    (plan.destination / 'events').mkdir()
    receipt = TrainingProcessService._receipt(plan)
    TrainingRunJournal(plan.destination).append('reserved', {'plan': receipt, 'fingerprint': health.digest(receipt)}, '')
    actual_bridge = worker.bootstrap()
    bridge = SimpleNamespace(prepare_owned=lambda path, *_, **__: actual_bridge.source_loader().reserved_request(
        path, command=plan.command, work=plan.destination / 'work')[0],
        owned=lambda name: {'trainer_runtime_health': health, 'training_process': process_module}[name],
        reconstruct_plan=lambda req, path, process, **_: actual_bridge.reconstruct_plan(req, path, process,
            work=plan.destination / 'work', interpreter=plan.command[0], worker=health.WORKER))
    monkeypatch.setattr(worker, 'bootstrap', lambda: bridge)
    monkeypatch.setattr(worker, '_FAILURE_CONTEXT', None)
    monkeypatch.setattr(worker.sys, 'base_prefix', str(root / 'python'))
    monkeypatch.setattr(worker.sys, 'executable', str(root / 'python/python.exe'))
    monkeypatch.setattr(worker.sys, 'path', list(worker.sys.path))
    guards, connections = [], []
    def install_guard(workspace, read_roots, **kwargs):
        guards.append((workspace, read_roots, kwargs))
        return {'file-read'} if deny else set()
    monkeypatch.setattr(worker.runpy, 'run_path', lambda _: {'install_guard': install_guard,
        'check_local_connectivity': lambda: connections.append(True)})
    modules, distribution, system, parsed = fake_native(root)
    native = worker.observe
    monkeypatch.setattr(worker, 'observe', lambda req, selected, fingerprint, contract:
        native(req, selected, fingerprint, contract, importer=modules.__getitem__, distribution_at=distribution, system=system))
    if deny:
        with pytest.raises(ValueError, match='native_result_invalid'): worker.run(plan.command[-1])
        assert not (plan.destination / 'work/health-result.json').exists()
    else:
        assert worker.run(plan.command[-1]) == 0
        value = health.strict((plan.destination / 'work/health-result.json').read_bytes())
        assert health.validate_native_result(value, request, plan.fingerprint, profile) is value
    assert parsed == [[]] and connections == [True, True]
    workspace, roots, options = guards[0]
    assert workspace == plan.destination
    assert roots == (root / 'source', root / 'python', root / 'environment', health.ROOT / 'core')
    assert options == {'read_files': tuple(Path(item.path) for item in plan.inputs),
        'profile': 'local-processing-v1', 'diagnostic_site_packages': str(root / 'environment/Lib/site-packages')}


def test_health_keeps_large_software_profile_with_manifest_bound(tmp_path):
    service, root, original, _process, _jobs = fixture(tmp_path)
    payload=original.payload()
    raw=b'# generated attribution-bound profile fixture'
    for index in range(40):
        name=f'source/generated_{index}.py'
        (root/name).write_bytes(raw)
        payload['files'].append({'path':name,'size_bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'role':'trainer',
            'source_url':'https://example.org/generated-software','license':'generated-'+'x'*7000})
    profile=health.TrainerProfile.from_dict(payload)
    assert len(health.canonical(profile.payload()))>256*1024
    process=FakeProcess(profile);service.process=process
    result=service.check(root,profile)
    assert result.health.healthy and len(process.calls)==1
    request=health.strict(Path(result.plan.command[-1]).read_bytes())
    profile_row=next(row for row in request['process']['inputs'] if row['purpose']=='profile')
    assert Path(profile_row['path']).read_bytes()==health.canonical(profile.payload())
    assert profile_row['sha256']==profile.sha256


def test_retained_health_is_reverified_read_only_without_native_relaunch(tmp_path):
    service,root,profile,process,_=fixture(tmp_path)
    result=service.check(root,profile)
    raw=result.receipt_path.read_bytes();before=result.receipt_path.stat().st_mtime_ns
    request=health.strict(raw)['request']
    verified=service.verify_retained(root,profile,result.plan,request,result.outcome,result.receipt_sha256)
    assert verified.receipt_sha256==result.receipt_sha256 and verified.health.healthy
    assert len(process.calls)==1 and result.receipt_path.read_bytes()==raw
    assert result.receipt_path.stat().st_mtime_ns==before


@pytest.mark.parametrize('fault',['software','receipt','location','active'])
def test_retained_health_rejects_drift_and_active_owner_without_relaunch(tmp_path,fault):
    service,root,profile,process,_=fixture(tmp_path)
    result=service.check(root,profile);request=health.strict(result.receipt_path.read_bytes())['request']
    if fault=='software':(root/'python/Lib/os.py').write_bytes(b'changed generated source')
    if fault=='receipt':result.receipt_path.write_bytes(b'{}')
    if fault=='location':root=tmp_path/'different-software'
    if fault=='active':process.backend.active_named=lambda _:True
    with pytest.raises((RuntimeError,ValueError,OSError)):
        service.verify_retained(root,profile,result.plan,request,result.outcome,result.receipt_sha256)
    assert len(process.calls)==1
