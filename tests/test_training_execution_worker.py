"""Synthetic fixed-worker seams; no native packages, learned weights, or GPU."""
from __future__ import annotations

import builtins
from copy import deepcopy
from dataclasses import asdict
import errno
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core import training_process as process
from core import training_tokenizer_files as token_files
from tools import training_execution_worker as worker


def digest(raw): return hashlib.sha256(raw).hexdigest()


def fixture(tmp_path, *, manifest_padding=0):
    """Real immutable process receipt around intentionally synthetic authority."""
    roots = {}
    for purpose in ('source', 'environment', 'python_base', 'package'):
        roots[purpose] = tmp_path / purpose
        roots[purpose].mkdir()
    (roots['environment'] / 'Lib/site-packages').mkdir(parents=True)
    interpreter = roots['environment'] / 'python.exe'; interpreter.write_bytes(b'synthetic interpreter')
    patch = tmp_path / 'train_network.py'; patch.write_text('# synthetic prepared patch\n', encoding='utf-8')
    (roots['source'] / 'train_network.py').write_bytes(b'# synthetic original\n')
    manifest = {'schema_version': 1, 'padding': 'x' * manifest_padding, 'artifacts': []}
    manifest_path = roots['package'] / 'collectigen-training-manifest.json'
    manifest_path.write_bytes(process._bytes(manifest))
    base = tmp_path / 'selected.safetensors'; base.write_bytes(b'synthetic opaque model bytes')
    token_root = tmp_path / 'tokenizers'; token_root.mkdir()
    input_sources = [(interpreter, 'python', '0'), (Path(worker.__file__), 'worker', '0'),
                     (patch, 'prepared_patch', '0'), (manifest_path, 'package_manifest', '0'),
                     (base, 'base_model', '0')]
    inventories = []
    for purpose, root in roots.items():
        inventory = tmp_path / (purpose + '-inventory.json')
        inventory.write_bytes(process._bytes({'synthetic': purpose}))
        row = process.ProcessInventory(str(root), str(inventory), digest(inventory.read_bytes()), 1, 1)
        inventories.append({'purpose': purpose + '_inventory', **asdict(row), 'inventory_sha256': row.manifest_sha256})
        input_sources.append((inventory, purpose + '_inventory', '0'))
    for name in ('training_runtime_probe.py', 'training_runtime_sources.json', 'training_sdxl_layout.json'):
        input_sources.append((worker.ROOT / 'tools' / name, 'owned_code', 'tools/' + name))
    tokenizers, report_rows = [], []
    for role, name in enumerate(('tokenizer', 'tokenizer_2'), 1):
        folder = token_root / name; folder.mkdir()
        files, blobs = {}, {}
        for filename, _ in token_files.TOKENIZER_FILES:
            path = folder / filename
            blobs[filename] = f'synthetic role {role} {filename}'.encode()
            path.write_bytes(blobs[filename]); files[filename] = digest(blobs[filename])
            input_sources.append((path, f'tokenizer_{role}_file', filename))
        tokenizers.append({'role': role, 'path': str(folder), 'files': files})
        report_rows.append({'role': role, 'identity': token_files.files_identity(blobs),
            'files': [{'name': filename, 'bytes': len(blobs[filename]), 'sha256': digest(blobs[filename])}
                      for filename, _ in token_files.TOKENIZER_FILES]})
    report = {'slots': report_rows}
    component = digest(process._bytes({'base': 'sha256:' + digest(base.read_bytes()),
                                      'tokenizers': [row['identity'] for row in report_rows]}))
    root = tmp_path / 'runs'; root.mkdir()
    destination = root / 'run'; destination.mkdir()
    work = destination / 'work'; work.mkdir()
    (destination / 'events').mkdir()
    path = tmp_path / 'execution-contract.json'
    rows, inputs = [], []
    for index, (source, purpose, slot) in enumerate(input_sources):
        captured = process.ProcessInput.capture(source); inputs.append(captured)
        rows.append({'index': index, 'purpose': purpose, 'slot': slot, 'path': captured.path,
                     'state': list(captured.state), 'sha256': captured.sha256})
    command = [str(interpreter), *worker.FLAGS, str(Path(worker.__file__).absolute()), str(path)]
    contract = {'workspace': {'root': str(root), 'root_identity': list(process._directory(root)), 'name': 'run'},
        'process': {'command': command, 'inputs': rows, 'contract_input_index': len(rows),
                    'inventories': inventories, 'environment_profile': process.LOCAL_ENVIRONMENT},
        'package': {'path': str(roots['package']), 'manifest_sha256': digest(manifest_path.read_bytes())},
        'resources': {'base': {'path': str(base), 'id': 'sha256:' + digest(base.read_bytes())},
            'vae': None, 'tokenizers': tokenizers, 'component_binding_sha256': component},
        'continuation': {'previous': None, 'contract': {'settings': {'max_train_steps': 3, 'save_every_n_steps': 2},
            'prepared_source': {'synthetic': 'source'},
            'prerequisite': {'selection': {'component_binding_sha256': component}}}},
        'result_binding': {'output_relative_path': 'work/trained.safetensors'}}
    path.write_bytes(process._bytes(contract))
    plan = process.TrainingProcessPlan('1' * 32, str(root), process._directory(root), 'run', tuple(command),
        (*inputs, process.ProcessInput.capture(path)), digest(path.read_bytes()), 60, 1024, 3,
        tuple(process.ProcessInventory(**{key: row[key] for key in ('root', 'manifest_path', 'manifest_sha256', 'file_count', 'byte_count')}) for row in inventories), process.LOCAL_ENVIRONMENT)
    plan.validate()
    journal = process.TrainingRunJournal(destination)
    receipt = json.loads(process._bytes(process.TrainingProcessService._receipt(plan)))
    journal.append('reserved', {'plan': receipt, 'fingerprint': digest(process._bytes(receipt))}, '')
    authority = SimpleNamespace(validate_contract_structure=lambda _: None,
        validate_worker_contract=lambda contract, candidate: candidate.fingerprint == plan.fingerprint or (_ for _ in ()).throw(ValueError()),
        MANIFEST_NAME=manifest_path.name, MAX_PACKAGE_MANIFEST=128 * 1024**2)
    loader = lambda name: {'training_process': process, 'training_execution_plan': authority}[name]
    options = {'owned_loader': loader, 'work': work, 'interpreter': str(interpreter), 'python_base': roots['python_base']}
    return SimpleNamespace(contract=contract, path=path, plan=plan, work=work, roots=roots,
        authority=authority, options=options, report=report, manifest=manifest)


def success(context, _):
    result = {'schema_version': 1, 'status': 'completed', 'process_fingerprint': context.plan.fingerprint,
              'execution_contract_sha256': context.plan.preview_fingerprint}
    process._write_new(context.work / 'training-result.json', process._bytes(result))
    return result


def test_reconstructed_plan_matches_full_reserved_identity(tmp_path):
    value = fixture(tmp_path)
    reconstructed = worker.reconstruct_plan(value.contract, value.path, process,
        work=value.work, interpreter=value.plan.command[0])
    assert reconstructed == value.plan
    assert reconstructed.fingerprint == value.plan.fingerprint


@pytest.mark.parametrize('fault', [None, 'name', 'step', 'epoch', 'checkpoint_receipt_sha256', 'continuation_receipt_sha256'])
def test_resume_projects_loader_arguments_and_checks_selected_proof(fault):
    selected = {'destination': 'generated/prior', 'binding': {'generated': 'binding'},
        'anchor_sha256': 'a' * 64, 'sequence': 0, 'name': 'training-step00000001-state', 'step': 1, 'epoch': 1,
        'checkpoint_receipt_sha256': 'b' * 64, 'continuation_receipt_sha256': 'c' * 64}
    row = {key: selected[key] for key in ('name', 'step', 'epoch')}
    row['proof'] = {key: selected[key] for key in ('checkpoint_receipt_sha256', 'continuation_receipt_sha256')}
    contract = {'continuation': {'previous': deepcopy(selected), 'contract': {'generated': 'contract'}}}
    calls = []
    def anchored_checkpoint(destination, binding, contract, anchor_sha256, sequence):
        calls.append((destination, binding, contract, anchor_sha256, sequence))
        return row
    if fault:
        contract['continuation']['previous'][fault] = 'changed'
        with pytest.raises(worker.WorkerError, match='previous_checkpoint_changed'):
            worker.previous_checkpoint(contract, SimpleNamespace(anchored_checkpoint=anchored_checkpoint))
    else:
        assert worker.previous_checkpoint(contract, SimpleNamespace(anchored_checkpoint=anchored_checkpoint)) == row
    assert len(calls) == 1


@pytest.mark.parametrize('fault', ['command', 'worker', 'cwd', 'root_identity', 'input_order', 'timeout', 'preview', 'input_size'])
def test_changed_request_or_reserved_plan_is_rejected(tmp_path, fault):
    value = fixture(tmp_path)
    contract = deepcopy(value.contract)
    options = {'work': value.work, 'interpreter': value.plan.command[0]}
    if fault == 'command': contract['process']['command'][1] = '-E'
    elif fault == 'worker': options['worker'] = tmp_path / 'other.py'
    elif fault == 'cwd': options['work'] = tmp_path
    elif fault == 'root_identity': contract['workspace']['root_identity'][1] += 1
    elif fault == 'input_order': contract['process']['inputs'][1]['index'] = 0
    else:
        path = value.plan.destination / 'events/000.json'
        row = json.loads(path.read_bytes())
        if fault == 'timeout': row['details']['plan']['timeout_seconds'] += 1
        elif fault == 'preview': row['details']['plan']['preview_fingerprint'] = 'f' * 64
        else: row['details']['plan']['inputs'][0]['size'] += 1
        path.write_bytes(process._bytes(row))
    with pytest.raises((worker.WorkerError, process.TrainingProcessError)):
        worker.reconstruct_plan(contract, value.path, process, **options)


def test_only_verified_native_result_can_return_success(tmp_path):
    value = fixture(tmp_path)
    assert worker.execute(value.path, native_runner=success, **value.options) == 0
    assert not (value.work / 'training-failure.json').exists()


@pytest.mark.parametrize('fault', ['exception', 'missing_file', 'mismatch', 'disk', 'cancel'])
def test_failed_worker_never_reports_success_and_keeps_checkpoint(tmp_path, fault):
    value = fixture(tmp_path)
    retained = value.work / 'retained-checkpoint.json'; retained.write_bytes(b'synthetic retained state')
    def failed(context, _):
        if fault == 'exception': raise RuntimeError('private prompt /private/path')
        if fault == 'disk': raise OSError(errno.ENOSPC, 'private path full')
        if fault == 'cancel': raise InterruptedError('private cancellation text')
        return {'status': 'completed', 'process_fingerprint': context.plan.fingerprint,
                'execution_contract_sha256': 'f' * 64 if fault == 'mismatch' else context.plan.preview_fingerprint}
    assert worker.execute(value.path, native_runner=failed, **value.options) == 2
    assert not (value.work / 'training-result.json').exists()
    record = json.loads((value.work / 'training-failure.json').read_bytes())
    assert set(record) == {'schema_version', 'kind', 'process_fingerprint', 'execution_contract_sha256', 'code', 'error_type'}
    assert record['process_fingerprint'] == value.plan.fingerprint
    assert 'private' not in json.dumps(record)
    assert retained.read_bytes() == b'synthetic retained state'


def test_profile_hold_happens_before_native_runner(tmp_path, monkeypatch):
    value = fixture(tmp_path)
    from core import training_execution_plan
    monkeypatch.setattr(training_execution_plan, "PROFILE_FILE", tmp_path / "absent-profile.json")
    assert training_execution_plan.qualified_profile() is None
    value.authority.validate_worker_contract = lambda contract, _: training_execution_plan._profile(contract)
    assert worker.execute(value.path, native_runner=lambda *_: pytest.fail('Native runner reached an unqualified profile'), **value.options) == 2


def test_failure_observation_does_not_write_to_replaced_work_directory(tmp_path):
    value = fixture(tmp_path)
    retained = value.work.with_name('retained-work')
    def failed(context, _):
        context.work.rename(retained)
        context.work.mkdir()
        raise RuntimeError('Synthetic directory replacement')
    assert worker.execute(value.path, native_runner=failed, **value.options) == 2
    assert not (value.work / 'training-failure.json').exists()
    assert not (retained / 'training-failure.json').exists()


def test_manifest_larger_than_four_mib_uses_shared_bounded_worker_limit(tmp_path):
    value = fixture(tmp_path, manifest_padding=5 * 1024**2)
    assert worker.execute(value.path, native_runner=success, **value.options) == 0


@pytest.mark.parametrize('raw', [b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}'])
def test_ambiguous_json_is_rejected(raw):
    with pytest.raises(ValueError): worker.strict_json(raw)


@pytest.mark.parametrize('fault', ['site_missing', 'python_base', 'tokenizer_roles', 'vae', 'tool_path', 'package'])
def test_explicit_locations_fail_closed(tmp_path, fault):
    value = fixture(tmp_path)
    contract = deepcopy(value.contract)
    base = value.roots['python_base']
    if fault == 'site_missing': (value.roots['environment'] / 'Lib/site-packages').rmdir()
    elif fault == 'python_base': base = tmp_path
    elif fault == 'tokenizer_roles': contract['resources']['tokenizers'].reverse()
    elif fault == 'vae': contract['resources']['vae'] = {'id': 'sha256:' + 'b' * 64, 'path': str(tmp_path / 'vae.safetensors')}
    elif fault == 'package': contract['package']['path'] = str(tmp_path)
    else:
        next(row for row in contract['process']['inputs'] if row['slot'] == 'tools/training_runtime_probe.py')['path'] = str(tmp_path / 'unowned.py')
    with pytest.raises((ValueError, RuntimeError, OSError)):
        worker.locations(contract, value.plan, value.manifest, process, python_base=base)


def test_checkpoint_guard_schedule_is_explicit_and_bounded(tmp_path):
    contract = {'continuation': {'contract': {'settings': {'max_train_steps': 5, 'save_every_n_steps': 2}}}}
    assert [path.parent.name for path in worker.state_files(contract, tmp_path)] == [
        'training-step00000002-state', 'training-step00000004-state', 'training-step00000005-state']
    contract['continuation']['contract']['settings'].update(max_train_steps=1001, save_every_n_steps=1)
    with pytest.raises(worker.WorkerError, match='checkpoint_bound'): worker.state_files(contract, tmp_path)


@pytest.mark.parametrize('fault', ['role_order', 'raw_hash', 'bytes', 'identity', 'component'])
def test_tokenizer_constructor_report_is_bound_to_exact_slots(tmp_path, fault):
    value = fixture(tmp_path)
    context = worker.locations(value.contract, value.plan, value.manifest, process, python_base=value.roots['python_base'])
    execution = SimpleNamespace(digest=lambda value: digest(process._bytes(value)))
    worker.tokenizer_binding(value.report, context, token_files, execution)
    report = deepcopy(value.report)
    if fault == 'role_order': report['slots'].reverse()
    elif fault == 'raw_hash': report['slots'][0]['files'][0]['sha256'] = 'f' * 64
    elif fault == 'bytes': report['slots'][0]['files'][0]['bytes'] += 1
    elif fault == 'identity': report['slots'][1]['identity'] = 'clip-files-v1:' + 'f' * 64
    else: context.contract['resources']['component_binding_sha256'] = 'f' * 64
    with pytest.raises(worker.WorkerError): worker.tokenizer_binding(report, context, token_files, execution)


class OutOfMemoryError(RuntimeError):
    """Synthetic torch.cuda.OutOfMemoryError without importing Torch."""


OutOfMemoryError.__module__ = 'torch.cuda'


@pytest.mark.parametrize('exception,code', [
    (MemoryError('secret'), 'out_of_memory'),
    (OutOfMemoryError('secret'), 'out_of_memory'),
    (OSError(errno.ENOSPC, 'secret'), 'workspace_unavailable'),
    (ModuleNotFoundError('secret'), 'resource_unavailable'),
    (ValueError('training_execution_nonfinite_loss'), 'nonfinite'),
    (ValueError('secret'), 'input_changed'), (RuntimeError('secret'), 'runtime_failed'),
    (InterruptedError('secret'), 'runtime_failed')])
def test_failure_categories_never_copy_exception_data(exception, code):
    row = worker.failure_record(exception)
    assert row['code'] == code and 'secret' not in json.dumps(row)
    if type(exception).__name__ == 'OutOfMemoryError':
        from qt_app.training_run_dialog import FIXES
        assert 'GPU memory use' in FIXES[row['code']]


def test_worker_bootstrap_remains_stdlib_only_and_owned(tmp_path, monkeypatch):
    original = builtins.__import__
    def checked(name, *args, **kwargs):
        assert name.split('.')[0] not in {'torch', 'numpy', 'PIL', 'PySide6', 'transformers'}, name
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', checked)
    loader = worker.source_loader()
    inputs = [asdict(process.ProcessInput.capture(worker.CORE / (name + '.py')))
        for name in loader.WORKER_MODULES['execution']]
    with loader.worker_package(worker.PACKAGE, worker.CORE, inputs, 'execution') as package:
        monkeypatch.setattr(worker, '_OWNED', package)
        authority = worker.owned('training_execution_plan')
        monkeypatch.setattr(authority, 'PROFILE_FILE', tmp_path / 'absent-profile.json')
        assert authority.qualified_profile() is None
        expected = set(authority.OWNED_CODE.values())
        continuation = worker.owned('training_continuation')
        assert all(Path(continuation.__file__).with_name(name) in expected for name in continuation.CODE_HASHES)
        for name, module in tuple(sys.modules.items()):
            if name.startswith(worker.PACKAGE + '.'):
                assert Path(module.__file__).resolve() in expected


@pytest.mark.parametrize('deny_during_training', [False, True])
def test_native_composition_uses_exact_guard_and_checks_it_before_success(tmp_path, monkeypatch, deny_during_training):
    value = fixture(tmp_path)
    captured, calls = {}, []
    monkeypatch.setattr(worker, 'verify_device', lambda *args: calls.append('actual device'))
    guard = set()
    for name in ('torch', 'numpy', 'PIL', 'transformers', 'safetensors'):
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setitem(sys.modules, 'train_network', None)
    monkeypatch.delitem(sys.modules, 'train_network')
    def install_guard(workspace, roots, **kwargs):
        captured.update(workspace=workspace, roots=roots, **kwargs)
        return guard
    probe = {'install_guard': install_guard, 'check_local_connectivity': lambda: calls.append('connectivity')}
    monkeypatch.setattr(worker.runpy, 'run_path', lambda path: probe if Path(path) == worker.ROOT / 'tools/training_runtime_probe.py' else pytest.fail('Unbound guard'))
    hooks = SimpleNamespace(prepare_environment=lambda: calls.append('prepare'), configure_torch=lambda _: calls.append('torch policy'))
    execution = SimpleNamespace(source_identity=lambda *_: value.contract['continuation']['contract']['prepared_source'],
        digest=lambda value: digest(process._bytes(value)))
    site = value.roots['environment'] / 'Lib/site-packages'
    natives = {name: SimpleNamespace(__file__=str(site / name.replace('.', '/') / '__init__.py'))
        for name in ('torch', 'numpy', 'PIL.Image', 'transformers', 'safetensors.torch', 'toml')}
    natives['transformers'].CLIPTokenizer = object()
    natives['transformers'].AddedToken = object()
    natives['safetensors.torch'].load = object()
    natives.update({name: SimpleNamespace(__file__=str(value.roots['source'] / (name.replace('.', '/') + '.py')))
        for name in ('sdxl_train_network', 'library.sdxl_model_util', 'library.strategy_sdxl')})
    def native_import(name):
        calls.append(name)
        assert name in natives, 'Unexpected native module dispatch'
        return natives[name]
    monkeypatch.setattr(worker.importlib, 'import_module', native_import)
    def load_models(module, torch, decoder, base, identity, catalog):
        assert module is natives['library.sdxl_model_util'] and torch is natives['torch']
        assert decoder is natives['safetensors.torch'].load
        assert base == Path(value.contract['resources']['base']['path'])
        assert identity == value.contract['resources']['base']['id'][7:]
        assert type(catalog) is dict
        calls.append('explicit model load')
        return {'synthetic': object()}, {'retained': 'auxiliary'}
    class Runtime:
        def __init__(self, work, binding, contract, manifest, torch, np, Image):
            assert manifest == value.manifest and torch is natives['torch']
            self.work, self.binding = work, binding
        def finish(self):
            result = {'status': 'completed', 'process_fingerprint': self.binding['process_sha256'],
                'execution_contract_sha256': self.binding['preview_sha256']}
            process._write_new(self.work / 'training-result.json', process._bytes(result))
            return result
    def run(entry, models, strategy, tensors, toml, runtime, tokenizers, load):
        assert tokenizers == ('role1', 'role2')
        assert load().keys() == {'synthetic'} and runtime.reference_auxiliary == {'retained': 'auxiliary'}
        if deny_during_training: guard.add('external_or_model_read_denied')
        return runtime.finish()
    modules = {'training_process': process, 'training_execution_plan': value.authority,
        'training_continuation_hooks': hooks, 'training_continuation_execution': execution,
        'training_model_loading_contract': SimpleNamespace(checked_catalog=lambda _: None),
        'training_execution_runtime': SimpleNamespace(Runtime=Runtime, run=run),
        'training_reference_tokenizers': SimpleNamespace(load_reference_tokenizers=lambda *_: (('role1', 'role2'), value.report)),
        'training_tokenizer_files': token_files,
        'training_reference_loading': SimpleNamespace(load_reference_models=load_models)}
    options = {**value.options, 'owned_loader': modules.__getitem__, 'native_runner': worker.native_run}
    assert worker.execute(value.path, **options) == (2 if deny_during_training else 0)
    assert (value.work / 'training-result.json').exists() is (not deny_during_training)
    assert captured['profile'] == 'local-processing-v1' and captured['workspace'] == value.work.parent
    base = Path(value.contract['resources']['base']['path'])
    assert base in captured['roots'] and base.parent not in captured['roots']
    assert value.roots['package'] in captured['roots']
    assert captured['read_only_tensor_files'] == (base,)
    assert captured['generated_tensor_files'] == (value.work / 'trained.safetensors',)
    assert captured['generated_state_files'] == worker.state_files(value.contract, value.work)
    assert 'explicit model load' in calls and calls.count('connectivity') == 2
    assert 'actual device' in calls


@pytest.mark.parametrize('fault', [None, 'unavailable', 'index', 'name', 'compute_capability', 'total_memory_bytes', 'torch_version', 'cuda_version'])
def test_selected_device_is_rechecked_inside_worker(tmp_path, fault):
    observation = {'device_type': 'cuda', 'cuda_index': 0, 'name': 'Generated GPU',
        'compute_capability': [12, 0], 'total_memory_bytes': 16 * 1024**3,
        'torch_version': '2.7.0+cu128', 'cuda_version': '12.8'}
    path = tmp_path / 'device.json'
    selected = deepcopy(observation)
    if fault in selected:
        selected[fault] = 'changed'
    path.write_bytes(process._bytes({'observation': selected}))
    context = SimpleNamespace(inputs={'device_receipt': {'path': str(path)}})
    torch = SimpleNamespace(__version__='2.7.0+cu128', version=SimpleNamespace(cuda='12.8'),
        cuda=SimpleNamespace(is_available=lambda: fault != 'unavailable',
            current_device=lambda: 1 if fault == 'index' else 0,
            get_device_properties=lambda _: SimpleNamespace(name='Generated GPU', major=12, minor=0,
                total_memory=16 * 1024**3)))
    if fault:
        with pytest.raises(worker.WorkerError, match='selected_device_changed'):
            worker.verify_device(torch, context, process)
    else:
        assert worker.verify_device(torch, context, process) == observation


def test_cli_offers_no_candidate_or_profile_override(capsys):
    assert worker.main(['worker.py', 'contract.json', '--unqualified']) == 2
    assert worker.main(['worker.py', 'contract.json']) == 2  # Ordinary pytest interpreter lacks the fixed isolated flags.
    assert 'fixed_worker_invocation_required' in capsys.readouterr().err


@pytest.mark.parametrize('extra_option', [None, '-O', '-E', '-u'])
def test_cli_compares_original_interpreter_arguments(monkeypatch, tmp_path, extra_option):
    path = str(tmp_path / 'contract.json')
    original = [str(Path(sys.executable).absolute()), *worker.FLAGS, str(Path(worker.__file__).absolute()), path]
    if extra_option: original.insert(1, extra_option)
    monkeypatch.setattr(sys, 'orig_argv', original)
    monkeypatch.setattr(sys, 'flags', SimpleNamespace(isolated=1, no_site=1, dont_write_bytecode=1, utf8_mode=1))
    calls = []
    monkeypatch.setattr(worker, 'execute', lambda selected: calls.append(selected) or 0)
    assert worker.main([worker.__file__, path]) == (2 if extra_option else 0)
    assert calls == ([] if extra_option else [path])


@pytest.mark.parametrize('launcher', ['venv', 'base', 'unrelated'])
def test_windows_venv_launcher_identity(monkeypatch, tmp_path, launcher):
    selected = str(tmp_path / 'contract.json')
    executable = str(tmp_path / 'env/Scripts/python.exe')
    base = tmp_path / 'python-base'
    monkeypatch.setattr(sys, 'executable', executable)
    monkeypatch.setattr(sys, 'base_prefix', str(base))
    original = {'venv': executable, 'base': str(base / 'python.exe'),
                'unrelated': str(tmp_path / 'other/python.exe')}[launcher]
    monkeypatch.setattr(sys, 'orig_argv', [original, *worker.FLAGS, str(Path(worker.__file__).absolute()), selected])
    monkeypatch.setattr(sys, 'flags', SimpleNamespace(isolated=1, no_site=1, dont_write_bytecode=1, utf8_mode=1))
    calls = []
    monkeypatch.setattr(worker, 'execute', lambda value: calls.append(value) or 0)
    assert worker.main([worker.__file__, selected]) == (2 if launcher == 'unrelated' else 0)
    assert calls == ([] if launcher == 'unrelated' else [selected])
