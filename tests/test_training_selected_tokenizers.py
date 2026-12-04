from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import zipfile

import pytest

from core import training_selected_tokenizers as selected
from core import training_tokenizer_contract as generated
from core.training_tokenizer_files import read_slot, files_identity
from core.training_tokenizer_binding import ContainedTokenizerBindingService
from core import training_tokenizer_binding as binding_module
from core.training_process import TrainingProcessError, TrainingRunJournal
from core.training_local_components import inspect_local_components
from core.background_jobs import BackgroundJobManager
from core import training_preflight as preflight
from core import training_runtime_qualification as runtime
from test_training_runtime_qualification import installation
from test_training_preflight import fixture_base
from test_training_local_components import selection as components
from test_training_tokenizer_contract import doubles as generated_doubles


def doubles(fault):
    tokenizer, strategy = generated_doubles(fault)
    class LocalTokenizer(tokenizer):
        def __init__(self, **kwargs):
            assert kwargs.pop('errors') == 'replace'
            super().__init__(**kwargs)
    return LocalTokenizer, strategy


@pytest.fixture
def tokenizers(tmp_path):
    slots = []
    for role in (1, 2):
        folder = tmp_path / 'selected synthetic data' / str(role)
        folder.mkdir(parents=True)
        blobs = generated.fixture_files(role)
        for name, raw in blobs.items():
            (folder / name).write_bytes(raw)
        (folder / 'added_tokens.json').write_bytes(b'synthetic-private-marker-never-read')
        slots.append({'role': role, 'path': str(folder), 'identity': files_identity(blobs)})
    return {'binding_sha256': 'a' * 64, 'slots': slots}


@pytest.mark.parametrize('fault', ('success', 'class', 'fast', 'auto_map', 'path', 'added_tokens',
                                  'nested', 'max_bool', 'max_float', 'max_large', 'errors',
                                  'disagreement', 'special_map', 'bos', 'pad_missing', 'duplicate', 'nonfinite'))
def test_scalar_profile_holds_unsupported_configuration_without_discovery(tokenizers, monkeypatch, fault):
    folder = Path(tokenizers['slots'][0]['path'])
    raw = (folder / 'tokenizer_config.json').read_bytes()
    config = json.loads(raw)
    changes = {'class': {'tokenizer_class': 'private.Dynamic'}, 'fast': {'tokenizer_class': 'CLIPTokenizerFast'},
        'auto_map': {'auto_map': {'AutoTokenizer': 'private.Dynamic'}}, 'path': {'tokenizer_file': 'private.json'},
        'added_tokens': {'added_tokens_decoder': {}}, 'nested': {'bos_token': {'content': '<|startoftext|>'}},
        'max_bool': {'model_max_length': True}, 'max_float': {'model_max_length': 77.0},
        'max_large': {'model_max_length': 100000}, 'errors': {'errors': 'ignore'},
        'disagreement': {'pad_token': 'private-special'}}
    config.update(changes.get(fault, {}))
    (folder / 'tokenizer_config.json').write_text(json.dumps(config), encoding='utf-8')
    if fault in {'duplicate', 'nonfinite'}:
        (folder / 'tokenizer_config.json').write_bytes(b'{"model_max_length":77,"model_max_length":77}' if fault == 'duplicate' else b'{"value":NaN}')
    if fault == 'special_map': (folder / 'special_tokens_map.json').write_bytes(b'{}')
    if fault in {'bos', 'pad_missing'}:
        vocab = json.loads((folder / 'vocab.json').read_bytes())
        if fault == 'bos': vocab['<|startoftext|>'] = 49405
        else: del vocab['<synthetic-pad>']
        (folder / 'vocab.json').write_text(json.dumps(vocab), encoding='utf-8')
    # Fix identity after an intentional fixture change to isolate profile scope.
    if fault not in {'duplicate', 'nonfinite'}:
        tokenizers['slots'][0]['identity'] = files_identity(read_slot(folder))
    original = Path.open
    touched = []
    def opened(path, *args, **kwargs):
        if path.is_relative_to(folder):
            touched.append(path.name)
            assert path.name in dict(selected.TOKENIZER_FILES)
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', opened)
    if fault == 'success':
        assert selected.inspect_selection(tokenizers) == [selected.configuration(generated.fixture_files(role)) for role in (1, 2)]
    else:
        with pytest.raises(ValueError): selected.inspect_selection(tokenizers)
    assert 'added_tokens.json' not in touched


@pytest.mark.skipif(os.name != 'nt', reason='Windows bounded named memory')
def test_memory_selection_is_exact_and_stale_descriptor_cannot_be_reused(tokenizers):
    memory = selected.SelectionMemory(tokenizers)
    try:
        assert selected.read_selection(memory.descriptor) == tokenizers
        assert all(row['path'] not in json.dumps(memory.descriptor) for row in tokenizers['slots'])
        memory.mapping[0:1] = b' '
        with pytest.raises(ValueError, match='memory_changed'):
            selected.read_selection(memory.descriptor)
    finally:
        memory.close()
    for change in ({'length': True}, {'length': 300000}, {'mapping': 'private'}, {'sha256': 'changed'}):
        with pytest.raises(ValueError): selected.validate_descriptor({**memory.descriptor, **change})


@pytest.mark.parametrize('fault', ('success', 'swapped', 'specials', 'ids', 'float', 'shape', 'mutation', 'roles', 'list'))
def test_selected_actual_ids_are_checked_against_chunk_oracle_and_final_file_identity(tokenizers, fault):
    tokenizer, strategy = doubles(fault)
    if fault == 'success':
        report = selected.probe_selected_tokenizers(tokenizer, strategy, tokenizers)
        assert selected.validate_report(report, selected.binding(tokenizers)) == report
        assert len(report['checks']) == 6 and not report['execution_ready']
        for row in tokenizers['slots']:
            assert row['path'] not in json.dumps(report)
    else:
        with pytest.raises(ValueError): selected.probe_selected_tokenizers(tokenizer, strategy, tokenizers)


@pytest.mark.parametrize('fault', ('role', 'binding', 'binding_type', 'case', 'count', 'inconsistent_count', 'shape', 'extra', 'authority'))
def test_changed_selected_report_never_qualifies(tokenizers, fault):
    report = selected.probe_selected_tokenizers(*doubles('success'), tokenizers)
    if fault == 'role': report['checks'][0]['role'] = True
    if fault == 'binding': report['binding']['slots'].reverse()
    if fault == 'binding_type': report['binding']['slots'][0]['role'] = True
    if fault == 'case': report['checks'][0]['cases'][0]['case'] = 'private-caption'
    if fault == 'count': report['checks'][0]['cases'][0]['payload_tokens'] = 100000
    if fault == 'inconsistent_count': report['checks'][0]['cases'][1]['payload_tokens'] = 1
    if fault == 'shape': report['checks'][0]['shape'][1] = True
    if fault == 'extra': report['private'] = 'text'
    if fault == 'authority': report['model_compatibility_verified'] = True
    with pytest.raises(ValueError): selected.validate_report(report, selected.binding(tokenizers))


@pytest.mark.skipif(os.name != 'nt', reason='Windows contained helper')
def test_profile_controller_reads_no_selected_file_and_retains_only_aggregate(tokenizers, tmp_path, monkeypatch):
    root = tmp_path / 'control'
    root.mkdir()
    paths = [Path(row['path']) for row in tokenizers['slots']]
    original_open, original_stat = Path.open, Path.stat
    def guard(function):
        def call(path, *args, **kwargs):
            assert not any(path.is_relative_to(root) for root in paths), 'Controller touched selected input'
            return function(path, *args, **kwargs)
        return call
    jobs = BackgroundJobManager()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(Path, 'open', guard(original_open))
            patch.setattr(Path, 'stat', guard(original_stat))
            report = ContainedTokenizerBindingService().profile(tokenizers, root, jobs)
        assert report['status'] == 'profile_checked' and not jobs.active()
    finally:
        jobs.shutdown()
    for path in root.rglob('*'):
        if path.is_file():
            raw = path.read_bytes()
            assert b'synthetic-private-marker' not in raw
            assert all(str(folder).encode() not in raw for folder in paths)


@pytest.mark.skipif(os.name != 'nt', reason='Windows preflight and memory')
@pytest.mark.parametrize('native', (False, True))
def test_full_catalog_selected_preparation_fits_cap_and_keeps_paths_out_of_artifacts(installation, tmp_path, tokenizers, monkeypatch, native):
    _, source, environment, root, catalog = installation
    base = fixture_base(installation, tmp_path)
    values = json.loads(catalog.read_bytes())
    for index in range(111 - len(values['files'])):
        path = source / f'generated_{index}.py'
        path.write_bytes(b'# generated source\n')
        values['files'][path.name] = [runtime._sha(path.read_bytes())]
    catalog.write_text(json.dumps(values), encoding='utf-8')
    original_decode = preflight.decode_result
    def decode_with_code_substitution_check(value, request, helper_plan):
        for name in (runtime.SELECTED_TOKENIZER_BUNDLE, runtime.TOKENIZER_CONTRACT.name):
            changed = deepcopy(value)
            row = next(item for item in changed['plan']['inputs'] if Path(item['path']).name == name)
            row['sha256'] = '0' * 64
            with pytest.raises(ValueError, match='preflight_selected_tokenizer_code'):
                original_decode(changed, request, helper_plan)
        for fault in ('missing', 'extra', 'reordered', 'root', 'manifest', 'hash', 'count', 'bytes', 'input'):
            changed = deepcopy(value)
            inventories = changed['plan']['inventories']
            if fault == 'missing': inventories.pop()
            if fault == 'extra': inventories.append(deepcopy(inventories[-1]))
            if fault == 'reordered': inventories.reverse()
            if fault == 'root': inventories[-1]['root'] = str(tmp_path / 'unselected-source')
            if fault == 'manifest': inventories[-1]['manifest_path'] = str(tmp_path / 'unselected-manifest.json')
            if fault == 'hash': inventories[-1]['manifest_sha256'] = '0' * 64
            if fault == 'count': inventories[-1]['file_count'] += 1
            if fault == 'bytes': inventories[-1]['byte_count'] += 1
            if fault == 'input':
                changed['plan']['inputs'] = [item for item in changed['plan']['inputs']
                    if item['path'] != inventories[-1]['manifest_path']]
            with pytest.raises((ValueError, TrainingProcessError)):
                original_decode(changed, request, helper_plan)
        if native:
            for target, field, replacement in (('plan', 'schema_version', 2),
                    ('plan', 'environment_profile', 'diagnostic-offline-v1'),
                    ('request', 'schema_version', 5), ('request', 'schema_version', 14)):
                changed = deepcopy(value)
                changed[target][field] = replacement
                with pytest.raises((ValueError, TrainingProcessError)):
                    original_decode(changed, request, helper_plan)
        return original_decode(value, request, helper_plan)
    monkeypatch.setattr(preflight, 'decode_result', decode_with_code_substitution_check)
    memory, jobs = selected.SelectionMemory(tokenizers), BackgroundJobManager()
    try:
        inspection, plan, request, _ = preflight.ContainedRuntimeQualificationService().preflight(
            source, environment, root, jobs, prepare=True, python_base=base,
            selected_tokenizers={'memory': memory.descriptor, 'binding': selected.binding(tokenizers)},
            native_selected_tokenizers=native)
        assert len(inspection.source_files) == 111 and len(plan.inputs) <= 128
        assert request['schema_version'] == (15 if native else 5)
        assert plan.schema_version == (3 if native else 2)
        assert plan.environment_profile == ('local-processing-v1' if native else 'diagnostic-offline-v1')
        assert len(plan.inventories) == 3
        source_binding = plan.inventories[2]
        snapshot = Path(source_binding.root)
        inventory = runtime.SoftwareInventoryService.load(snapshot, source_binding.manifest_path)
        assert {relative: (state[2], digest) for relative, state, digest in inventory.files} == {
            relative: (Path(source, relative).stat().st_size, runtime._sha(Path(source, relative).read_bytes()))
            for relative in inspection.source_files}
        assert not any(Path(item.path).is_relative_to(snapshot) for item in plan.inputs)
        assert set(map(str, selected.input_paths(tokenizers))) <= {item.path for item in plan.inputs}
        archive_path = Path(request['selected_tokenizers']['code_bundle'])
        assert archive_path.read_bytes() == runtime.selected_tokenizer_bundle()
        with zipfile.ZipFile(io.BytesIO(archive_path.read_bytes())) as archive:
            assert len(archive.namelist()) == 5
            assert all(name.startswith('_collectigen_selected_probe/') and '..' not in name for name in archive.namelist())
        for path in root.rglob('*'):
            if path.is_file():
                raw = path.read_bytes()
                assert all(row['path'].encode() not in raw for row in tokenizers['slots'])
        assert not jobs.active()
        # A staged source change cannot retain verification authority, even
        # though catalog members are now represented by one process inventory.
        changed_source = snapshot / inspection.source_files[0]
        changed_source.write_bytes(changed_source.read_bytes() + b'\n# changed\n')
        with pytest.raises(TrainingProcessError, match='changed'):
            runtime.verify_selected_tokenizer_source_inventory(inspection, plan, request)
    finally:
        memory.close()
        jobs.shutdown()


@pytest.mark.skipif(os.name != 'nt', reason='Windows contained composition')
@pytest.mark.parametrize('fault', ('success', 'profile', 'runtime', 'after'))
def test_final_component_recheck_owns_combined_authority(components, tokenizers, tmp_path, monkeypatch, fault):
    components = replace(components, tokenizer_1=tokenizers['slots'][0]['path'], tokenizer_2=tokenizers['slots'][1]['path'])
    if fault == 'profile':
        Path(components.tokenizer_1, 'special_tokens_map.json').write_bytes(b'{}')
    initial = inspect_local_components(components)
    assert initial['status'] == 'inputs_checked'
    tokenizers['binding_sha256'] = initial['binding_sha256']
    service = ContainedTokenizerBindingService()
    destination = tmp_path / 'synthetic-runtime'
    destination.mkdir()
    calls = []
    def runtime_check(*args, **kwargs):
        calls.append(1)
        request = selected.read_selection(kwargs['selected_tokenizers']['memory'])
        assert request == tokenizers
        report = selected.probe_selected_tokenizers(*doubles('success'), request)
        if fault == 'after':
            Path(components.base.path).write_bytes(b'changed generated model')
        return {'status': 'held' if fault == 'runtime' else 'parser_checked',
                'selected_tokenizer_behavior_verified': fault != 'runtime',
                'selected_tokenizer_checks': report}, destination
    monkeypatch.setattr(service, 'qualify', runtime_check)
    root = tmp_path / 'control'
    root.mkdir()
    jobs = BackgroundJobManager()
    try:
        report, _ = service.qualify_selection(components, initial['binding_sha256'],
            tmp_path / 'source', tmp_path / 'env', tmp_path / 'base', root, jobs)
        assert not jobs.active()
    finally:
        jobs.shutdown()
    assert not report['execution_ready'] and not report['model_compatibility_verified']
    assert report['component_binding_verified'] == (fault == 'success')
    assert report['selected_tokenizer_behavior_verified'] == (fault == 'success')
    assert report['status'] == ('tokenizer_inputs_checked' if fault == 'success' else 'held')
    if fault == 'profile': assert not calls and report['reason'] == 'unsupported_tokenizer_configuration'
    if fault == 'after': assert report['reason'] == 'component_changed_after_probe'


@pytest.mark.skipif(os.name != 'nt', reason='Windows contained helper')
@pytest.mark.parametrize('action', ('cancel', 'deadline'))
def test_stalled_profile_is_stopped_before_capacity_releases(tokenizers, tmp_path, monkeypatch, action):
    root = tmp_path / 'control'
    root.mkdir()
    ready = tmp_path / 'generated-ready'
    worker = tmp_path / 'generated_profile_stall.py'
    worker.write_text('import runpy,time\nfrom pathlib import Path\n' +
        f'w=runpy.run_path({str(binding_module.WORKER)!r})\n' +
        f'def stalled(*a):\n    Path({str(ready)!r}).write_text("ready")\n    time.sleep(120)\n' +
        "w['selected'].inspect_selection=stalled\nraise SystemExit(w['main']())\n", encoding='utf-8')
    monkeypatch.setattr(binding_module, 'WORKER', worker)
    service, jobs, stop, errors = ContainedTokenizerBindingService(), BackgroundJobManager(), threading.Event(), []
    def run():
        try:
            service.profile(tokenizers, root, jobs, should_cancel=stop.is_set, timeout_seconds=2 if action == 'deadline' else 30)
        except TrainingProcessError as exc:
            errors.append(str(exc))
    began = time.monotonic()
    thread = threading.Thread(target=run, daemon=True)
    try:
        thread.start()
        while not ready.exists() and time.monotonic() - began < 8: time.sleep(.01)
        assert ready.exists()
        if action == 'cancel': stop.set()
        thread.join(6)
        assert not thread.is_alive() and len(errors) == 1 and not jobs.active()
        run_path = next(root.glob('preflight-*'))
        rows, _ = TrainingRunJournal(run_path).read()
        assert rows[-1]['details']['tree_stopped']
        assert not (run_path / 'preflight-result.json').exists()
    finally:
        stop.set()
        jobs.shutdown()


@pytest.mark.parametrize('entry', ('qualify_selected_tokenizers.py', 'training_tokenizer_profile_worker.py'))
def test_selected_entry_points_avoid_application_and_ml_imports(tmp_path, entry):
    script = tmp_path / 'generated_bootstrap.py'
    script.write_text('import runpy,sys\n' + f'runpy.run_path({str(runtime.ROOT / "tools" / entry)!r})\n' +
        "assert not any(n=='core' or n=='version' or n.endswith(('.annotation','.settings','.external_write_transaction')) for n in sys.modules)\n" +
        "assert not any(n.startswith(('torch','transformers','PIL')) for n in sys.modules)\n", encoding='utf-8')
    result = subprocess.run([sys.executable, '-I', '-S', '-B', str(script)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('fault', ('extra', 'missing', 'size', 'hash', 'directory'))
def test_source_inventory_requires_every_exact_catalog_member(installation, tmp_path, fault):
    service, source, environment, _, _ = installation
    inspection = service.inspect(source, environment)
    inventory = runtime.SoftwareInventoryService().capture(source)
    # The fixture source has only catalog members at the initial boundary.
    runtime._check_catalog_snapshot(inspection, inventory)
    if fault == 'directory':
        (source / 'unreviewed_package').mkdir()
        inventory = runtime.SoftwareInventoryService().capture(source)
    files = list(inventory.files)
    if fault == 'extra': files.append(('unreviewed.py', files[0][1], files[0][2]))
    if fault == 'missing': files.pop()
    if fault == 'size':
        name, state, digest = files[0]
        files[0] = (name, (*state[:2], state[2] + 1, *state[3:]), digest)
    if fault == 'hash': files[0] = (*files[0][:2], '0' * 64)
    with pytest.raises(TrainingProcessError, match='catalog_changed'):
        runtime._check_catalog_snapshot(inspection, replace(inventory, files=tuple(files)))
