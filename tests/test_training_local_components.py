from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

import pytest

from core import training_local_components as components
from core.background_jobs import BackgroundJobManager
from core.model_resource_registry import ModelResourceRegistry, inspect_model_resource
from core.training_process import TrainingProcessError, TrainingRunJournal
from core.training_process_windows import WindowsTrainingJob
from test_model_resource_registry import model_file

REAL_WORKER = components.WORKER


def tokenizer(path):
    path.mkdir()
    (path / 'vocab.json').write_text(json.dumps({'a': 0, 'b': 1, 'ab': 2}), encoding='utf-8')
    (path / 'merges.txt').write_text('#version: 0.2\na b\n', encoding='utf-8')
    (path / 'tokenizer_config.json').write_text(json.dumps({'tokenizer_class': 'DoNotImportSyntheticCode',
        'auto_map': {'AutoTokenizer': 'synthetic_private_module'}, 'unknown': 'synthetic-private-marker'}), encoding='utf-8')
    (path / 'special_tokens_map.json').write_text('{}', encoding='utf-8')
    (path / 'unselected.bin').write_bytes(b'never open synthetic-private-marker')
    return path


@pytest.fixture
def selection(tmp_path):
    models = tmp_path / 'synthetic models'
    models.mkdir()
    registry = ModelResourceRegistry(tmp_path / 'synthetic private' / 'registry.json')
    base = model_file(models / 'base.safetensors', metadata={'unknown': 'synthetic-private-marker'})
    inspected = inspect_model_resource(base)
    registry.register(inspected, role='checkpoint', family='SDXL', expected_registry=registry.snapshot()[1])
    first, second = tokenizer(tmp_path / 'synthetic tokenizer one'), tokenizer(tmp_path / 'synthetic tokenizer two')
    result = components.LocalComponentSelection(str(registry.path), registry.snapshot()[1],
        components.RegisteredModelSelection(inspected.resource_id, str(base)), str(first), str(second))
    return result


def test_explicit_four_file_binding_preserves_registry_and_never_claims_execution(selection, monkeypatch):
    registry_before = Path(selection.registry).read_bytes()
    original_open, original_os_open = Path.open, os.open
    permitted = {Path(selection.registry), ModelResourceRegistry(selection.registry).pending, Path(selection.base.path),
        *(Path(root) / name for root in (selection.tokenizer_1, selection.tokenizer_2) for name, _ in components.TOKENIZER_FILES)}
    opened = []
    def guard(function):
        def read(path, *args, **kwargs):
            assert Path(path) in permitted
            opened.append(Path(path))
            return function(path, *args, **kwargs)
        return read
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'open', guard(original_open))
        patch.setattr(os, 'open', guard(original_os_open))
        patch.setattr(os, 'scandir', lambda *a, **k: pytest.fail('No selected directory enumeration'))
        report = components.inspect_local_components(selection)
    assert report['status'] == 'inputs_checked' and report['local_inputs_verified']
    assert components.validate_report(report, selection, '') == report
    assert all(report[key] is False for key in components.FALSE_FLAGS)
    assert report['components']['vae'] == components._row('not_selected')
    assert report['components']['tokenizer_1'] == report['components']['tokenizer_2']
    raw = components._bytes(report)
    assert b'synthetic-private-marker' not in raw
    assert all(str(path).encode() not in raw for path in permitted)
    assert Path(selection.registry).read_bytes() == registry_before
    assert set(opened) == permitted


def test_optional_vae_reuses_exact_registered_role_and_location(selection):
    path = model_file(Path(selection.base.path).with_name('vae.safetensors'), payload=b'\1\2\3\4')
    registry = ModelResourceRegistry(selection.registry)
    inspected = inspect_model_resource(path)
    registry.register(inspected, role='vae', family='SDXL', expected_registry=registry.snapshot()[1])
    selected = replace(selection, registry_revision=registry.snapshot()[1],
        vae=components.RegisteredModelSelection(inspected.resource_id, str(path)))
    report = components.inspect_local_components(selected)
    assert report['status'] == 'inputs_checked'
    assert report['components']['vae']['identity'] == inspected.resource_id
    assert components.inspect_local_components(replace(selected, vae=selection.base))['components']['vae']['status'] == 'declaration_mismatch'


@pytest.mark.parametrize('change', ['bytes', 'missing', 'new_location', 'unregistered', 'family', 'registry_revision', 'registry_corrupt', 'pending'])
def test_model_and_registry_drift_have_distinct_holds(selection, change):
    expected = components.inspect_local_components(selection)['binding_sha256']
    selected = selection
    if change == 'bytes':
        model_file(Path(selection.base.path), payload=b'\2\3\4\5')
    elif change == 'missing':
        Path(selection.base.path).unlink()
    elif change == 'new_location':
        path = Path(selection.base.path).with_name('unregistered-copy.safetensors')
        shutil.copy2(selection.base.path, path)
        selected = replace(selection, base=replace(selection.base, path=str(path)))
    elif change == 'unregistered':
        selected = replace(selection, base=replace(selection.base, resource_id='sha256:' + '0' * 64))
    elif change == 'family':
        value = json.loads(Path(selection.registry).read_bytes())
        value['resources'][selection.base.resource_id]['declarations'][0]['family'] = 'other'
        Path(selection.registry).write_text(json.dumps(value), encoding='utf-8')
        selected = replace(selection, registry_revision=ModelResourceRegistry(selection.registry).snapshot()[1])
    elif change == 'registry_revision':
        selected = replace(selection, registry_revision='0' * 64)
    elif change == 'registry_corrupt':
        Path(selection.registry).write_bytes(b'{"schema_version":99}')
    else:
        ModelResourceRegistry(selection.registry).pending.write_bytes(b'pending opaque synthetic marker')
    report = components.inspect_local_components(selected, expected_binding=expected)
    assert report['status'] == 'held' and not report['local_inputs_verified']
    assert components.validate_report(report, selected, expected) == report
    statuses = {'bytes': 'changed', 'missing': 'unavailable', 'new_location': 'location_mismatch',
        'unregistered': 'unregistered', 'family': 'declaration_mismatch'}
    if change in statuses:
        assert report['components']['base']['status'] == statuses[change]
    else:
        assert report['registry_status'] == {'registry_revision': 'changed', 'registry_corrupt': 'unavailable', 'pending': 'recovery_required'}[change]
        assert all(row['status'] in {'not_checked', 'not_selected'} for row in report['components'].values())


@pytest.mark.parametrize('name,raw', [
    ('vocab.json', b'{"a":0,"a":1}'), ('vocab.json', b'{"a":0,"b":0}'),
    ('vocab.json', b'{"a":true}'), ('vocab.json', b'{"a":NaN}'),
    ('vocab.json', b'{}'), ('merges.txt', b'unsupported version\na b\n'),
    ('merges.txt', b'#version: 0.2\na b c\n'), ('merges.txt', b'\xff'),
    ('tokenizer_config.json', b'[]'), ('special_tokens_map.json', b'{"a":Infinity}'),
])
def test_invalid_tokenizer_layout_holds_without_loader_fallback(selection, name, raw):
    (Path(selection.tokenizer_1) / name).write_bytes(raw)
    report = components.inspect_local_components(selection)
    assert report['components']['tokenizer_1']['status'] == 'invalid_layout'
    assert report['components']['tokenizer_2']['status'] == 'identity_checked'
    assert report['status'] == 'held'


@pytest.mark.parametrize('fault', ['missing', 'directory', 'oversize'])
def test_unavailable_tokenizer_file_is_bounded(selection, monkeypatch, fault):
    path = Path(selection.tokenizer_1) / 'vocab.json'
    path.unlink()
    if fault == 'directory':
        path.mkdir()
    elif fault == 'oversize':
        with path.open('wb') as handle:
            handle.truncate(8 * 1024 * 1024 + 1)
    real_open = Path.open
    def opened(current, *args, **kwargs):
        assert current != path, 'Reject unavailable/oversize input before opening'
        return real_open(current, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', opened)
    assert components.inspect_local_components(selection)['components']['tokenizer_1']['status'] == 'unavailable'


@pytest.mark.parametrize('target', ['registry', 'tokenizer_file', 'tokenizer_folder'])
@pytest.mark.parametrize('attribute', [0x400, 0x1000, 0x40000, 0x400000])
def test_redirected_or_cloud_inputs_are_held_before_open(selection, monkeypatch, target, attribute):
    from types import SimpleNamespace
    selected = {'registry': Path(selection.registry), 'tokenizer_file': Path(selection.tokenizer_1) / 'vocab.json',
        'tokenizer_folder': Path(selection.tokenizer_1)}[target]
    original_stat, original_open, original_os_open = Path.stat, Path.open, os.open
    def file_stat(path, *args, **kwargs):
        state = original_stat(path, *args, **kwargs)
        if path == selected:
            return SimpleNamespace(st_mode=state.st_mode, st_size=state.st_size, st_file_attributes=attribute)
        return state
    def guard(function):
        def opened(path, *a, **k):
            assert not Path(path).is_relative_to(selected), 'Redirect or cloud source must not be opened'
            return function(path, *a, **k)
        return opened
    monkeypatch.setattr(Path, 'stat', file_stat)
    monkeypatch.setattr(Path, 'open', guard(original_open))
    monkeypatch.setattr(os, 'open', guard(original_os_open))
    report = components.inspect_local_components(selection)
    assert report['status'] == 'held'
    assert (report['registry_status'] if target == 'registry' else report['components']['tokenizer_1']['status']) == 'unavailable'


def test_recheck_binds_bytes_and_slot_order_without_freezing_unselected_files(selection):
    first = components.inspect_local_components(selection)
    (Path(selection.tokenizer_1) / 'unselected.bin').write_bytes(b'ignored change')
    assert components.inspect_local_components(selection, expected_binding=first['binding_sha256']) == first
    path = Path(selection.tokenizer_1) / 'vocab.json'
    path.write_text('{"b":0,"a":1,"ab":2}', encoding='utf-8')
    changed = components.inspect_local_components(selection, expected_binding=first['binding_sha256'])
    assert changed['status'] == 'held' and not changed['expected_binding_matches']
    assert changed['binding_sha256'] != first['binding_sha256']
    swapped = components.inspect_local_components(replace(selection, tokenizer_1=selection.tokenizer_2, tokenizer_2=selection.tokenizer_1))
    assert swapped['binding_sha256'] != changed['binding_sha256']
    same_root = components.inspect_local_components(replace(selection, tokenizer_2=selection.tokenizer_1))
    assert same_root['status'] == 'inputs_checked'  # Explicit roles may share CLIP file bytes.


@pytest.mark.parametrize('target', ['registry', 'model', 'tokenizer'])
def test_mid_check_mutation_cannot_become_current_binding(selection, monkeypatch, target):
    original = components._layout
    def change(blobs):
        original(blobs)
        path = {'registry': Path(selection.registry), 'model': Path(selection.base.path),
            'tokenizer': Path(selection.tokenizer_1) / 'vocab.json'}[target]
        path.write_bytes(path.read_bytes() + b' ')
    monkeypatch.setattr(components, '_layout', change)
    report = components.inspect_local_components(selection)
    assert report['status'] == 'held'
    if target == 'registry':
        assert report['registry_status'] == 'changed'
    else:
        assert report['components']['base' if target == 'model' else 'tokenizer_1']['status'] == 'changed'


@pytest.mark.parametrize('fault', ['extra', 'bool_schema', 'readiness', 'path', 'model', 'fingerprint', 'vae', 'counts', 'unchecked_identity'])
def test_controller_rejects_forged_or_private_report_content(selection, fault):
    report = deepcopy(components.inspect_local_components(selection))
    if fault == 'extra': report['private'] = selection.registry
    elif fault == 'bool_schema': report['schema_version'] = True
    elif fault == 'readiness': report['execution_ready'] = True
    elif fault == 'path': report['components']['tokenizer_1']['identity'] = selection.tokenizer_1
    elif fault == 'model': report['components']['base']['identity'] = 'sha256:' + '0' * 64
    elif fault == 'fingerprint': report['binding_sha256'] = '0' * 64
    elif fault == 'vae': report['components']['vae'] = report['components']['base']
    elif fault == 'counts': report['components']['tokenizer_1']['files'] = True
    else: report['components']['base']['status'] = 'unavailable'
    with pytest.raises(ValueError):
        components.validate_report(report, selection, '')


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job containment')
def test_contained_check_and_cli_only_read_selected_data_in_helper(selection, tmp_path, monkeypatch, capsys):
    root = tmp_path / 'control'
    root.mkdir()
    original_open, original_stat = Path.open, Path.stat
    def guarded(function):
        def invoke(path, *a, **k):
            assert not any(path.is_relative_to(selected) for selected in selection.roots()), 'Controller accessed selected data'
            return function(path, *a, **k)
        return invoke
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'open', guarded(original_open))
        patch.setattr(Path, 'stat', guarded(original_stat))
        jobs = BackgroundJobManager()
        try:
            report = components.ContainedLocalComponentService().check(selection, root, jobs)
            assert report['status'] == 'inputs_checked' and not jobs.active()
        finally:
            jobs.shutdown()
    run = next(root.glob('preflight-*'))
    rows, _ = TrainingRunJournal(run).read()
    assert rows[-1]['details']['preflight_receipt_sha256'] == report['preflight_receipt_sha256']
    for path in run.rglob('*'):
        if path.is_file():
            raw = path.read_bytes()
            assert b'synthetic-private-marker' not in raw
            assert all(str(item).encode() not in raw for item in selection.roots())
    from tools.qualify_local_components import main
    report_path = tmp_path / 'component-report.json'
    args = ['--registry', selection.registry, '--registry-revision', selection.registry_revision,
        '--base-id', selection.base.resource_id, '--base-file', selection.base.path,
        '--tokenizer-1', selection.tokenizer_1, '--tokenizer-2', selection.tokenizer_2,
        '--work-root', str(root), '--report', str(report_path), '--expected-binding', report['binding_sha256']]
    assert main(args) == 0
    assert json.loads(report_path.read_bytes())['status'] == 'inputs_checked'
    assert 'synthetic-private-marker' not in capsys.readouterr().out
    assert main(args) == 2  # No report overwrite.


@pytest.mark.parametrize('target', ['registry', 'base', 'tokenizer_1', 'tokenizer_2'])
def test_work_inside_selected_location_rejected_before_any_mutation(selection, monkeypatch, target):
    selected = Path(selection.base.path).parent if target == 'base' else Path(getattr(selection, target))
    if target == 'registry': selected = selected.parent
    root = selected.parent / 'unused' / '..' / selected.name
    service = components.ContainedLocalComponentService()
    monkeypatch.setattr(service.process, 'prepare', lambda *a, **k: pytest.fail('Work created inside selected data'))
    with pytest.raises(TrainingProcessError, match='outside'):
        service.check(selection, root, None)


@pytest.mark.skipif(os.name != 'nt', reason='Windows Job containment')
@pytest.mark.parametrize('target', ['registry', 'model', 'tokenizer'])
@pytest.mark.parametrize('action', ['cancel', 'deadline'])
def test_blocked_component_reads_stop_before_releasing_capacity(selection, tmp_path, monkeypatch, target, action):
    root = tmp_path / 'control'
    root.mkdir()
    ready = tmp_path / 'synthetic-ready'
    worker = tmp_path / 'generated_stalled_components.py'
    worker.write_text(f"import runpy,time,os\nfrom pathlib import Path\nw=runpy.run_path({str(REAL_WORKER)!r})\nm=w['components']\n"
        f"def stalled(*a,**k):\n    Path({str(ready)!r}).write_text(str(os.getpid()))\n    time.sleep(120)\n"
        + {'registry': "m.ModelResourceRegistry.snapshot=stalled\n", 'model': "m.inspect_model_resource=stalled\n",
            'tokenizer': "m._read_tokenizer_file=stalled\n"}[target]
        + "raise SystemExit(w['main']())\n", encoding='utf-8')
    monkeypatch.setattr(components, 'WORKER', worker)
    service, jobs, stop, errors = components.ContainedLocalComponentService(), BackgroundJobManager(), threading.Event(), []
    def run():
        try:
            service.check(selection, root, jobs, should_cancel=stop.is_set, timeout_seconds=2 if action == 'deadline' else 30)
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
        assert time.monotonic() - began < 9
        run_path = next(root.glob('preflight-*'))
        rows, _ = TrainingRunJournal(run_path).read()
        assert rows[-1]['state'] == ('cancelled' if action == 'cancel' else 'failed')
        assert rows[-1]['details']['tree_stopped']
        assert WindowsTrainingJob.active_named('Local\\CollectiGen.Trainer.' + rows[0]['details']['plan']['run_id']) == 0
        assert not (run_path / 'preflight-result.json').exists()
    finally:
        stop.set()
        jobs.shutdown()


@pytest.mark.parametrize('entry', ['training_local_components_worker.py', 'qualify_local_components.py'])
def test_isolated_registry_reader_does_not_import_application_or_writer(tmp_path, entry):
    script = tmp_path / 'generated_bootstrap.py'
    script.write_text('import runpy,sys\n'
        f'w=runpy.run_path({str(REAL_WORKER.with_name(entry))!r})\n'
        "assert not any(n=='core' or n=='version' or n.endswith(('.annotation','.settings','.external_write_transaction','.external_write_policy')) for n in sys.modules)\n"
        "assert not any(n.startswith(('torch','transformers','PIL')) for n in sys.modules)\n", encoding='utf-8')
    result = subprocess.run([sys.executable, '-I', '-S', '-B', str(script)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    assert result.returncode == 0, result.stderr
