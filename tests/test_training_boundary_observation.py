"""Synthetic boundary diagnostics: real audit decisions, no native imports."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import training_process as process
from tools import training_execution_worker as worker
from tools import training_runtime_probe as probe


OBSERVATION = 'training-boundary-observation.json'
DENIALS = {'external_write_denied', 'external_or_model_read_denied',
    'external_directory_denied', 'unknown_denial'}


@pytest.fixture
def context(tmp_path):
    work = tmp_path / 'run' / 'work'
    work.mkdir(parents=True)
    return SimpleNamespace(work=work, binding={
        'process_sha256': 'a' * 64, 'preview_sha256': 'b' * 64})


def read_observation(context):
    raw = process._read(context.work / OBSERVATION, limit=4096)
    value = json.loads(raw)
    assert set(value) == {'schema_version', 'kind', 'process_fingerprint',
        'execution_contract_sha256', 'denials', 'failure_site'}
    assert value['schema_version'] == 1
    assert value['kind'] == 'sdxl_training_boundary_observation'
    assert value['process_fingerprint'] == context.binding['process_sha256']
    assert value['execution_contract_sha256'] == context.binding['preview_sha256']
    assert type(value['denials']) is list and len(value['denials']) <= 4
    assert set(value['denials']) <= DENIALS
    assert len(set(value['denials'])) == len(value['denials'])
    assert raw == process._bytes(value)
    assert not (context.work / 'training-result.json').exists()
    return value


def capture_guard(context, tmp_path, monkeypatch, *, read_files=()):
    site = tmp_path / 'public-site'
    site.mkdir(exist_ok=True)
    callbacks = []
    monkeypatch.setattr(probe.sys, 'addaudithook', callbacks.append)
    guard = probe.install_guard(context.work.parent, (site,),
        read_files=read_files, profile='local-processing-v1',
        diagnostic_site_packages=str(site))
    assert len(callbacks) == 1
    return guard, callbacks[0], site


def handled_probe(site, callback, event, arguments):
    """Compile a generated public-package frame without importing that package."""
    source = (
        'def try_optional_probe(callback, event, arguments):\n'
        '    try:\n'
        '        callback(event, arguments)\n'
        '    except ProbeDenied:\n'
        '        return "fallback"\n'
        '    return "admitted"\n'
    )
    scope = {'__name__': 'torch.synthetic_boundary_probe',
        'ProbeDenied': probe.ProbeDenied}
    exec(compile(source, str(site / 'torch' / 'synthetic_boundary_probe.py'), 'exec'), scope)
    return scope['try_optional_probe'](callback, event, arguments)


@pytest.mark.parametrize('event,mode,denial', [
    ('open', 'rb', 'external_or_model_read_denied'),
    ('open', 'wb', 'external_write_denied'),
    ('os.scandir', None, 'external_directory_denied'),
])
def test_caught_real_audit_denial_retains_only_bound_sanitized_observation(
        context, tmp_path, monkeypatch, event, mode, denial):
    guard, callback, site = capture_guard(context, tmp_path, monkeypatch)
    unselected = tmp_path / 'unselected-location-never-opened'
    arguments = (str(unselected), mode, 0) if event == 'open' else (str(unselected),)
    assert handled_probe(site, callback, event, arguments) == 'fallback'
    assert guard == {denial}
    assert guard.failure_site == 'torch.synthetic_boundary_probe:3'

    writes = []
    def write_new(path, raw):
        writes.append(Path(path))
        process._write_new(path, raw)
    boundary_process = SimpleNamespace(_bytes=process._bytes, _write_new=write_new)
    worker.record_boundary_observation(context, guard, boundary_process)

    assert writes == [context.work / OBSERVATION]
    value = read_observation(context)
    assert value['denials'] == [denial]
    assert value['failure_site'] == 'torch.synthetic_boundary_probe:3'
    assert str(unselected) not in json.dumps(value)
    assert guard == {denial} and guard.failure_site == value['failure_site']


def test_exact_selected_read_does_not_admit_parent_discovery(context, tmp_path, monkeypatch):
    selected = tmp_path / 'selected-inputs' / 'chosen.txt'
    selected.parent.mkdir()
    selected.write_text('generated explicit input', encoding='utf-8')
    guard, callback, site = capture_guard(context, tmp_path, monkeypatch, read_files=(selected,))
    assert handled_probe(site, callback, 'open', (str(selected), 'rb', 0)) == 'admitted'
    assert not guard and guard.failure_site == ''
    assert handled_probe(site, callback, 'os.scandir', (str(selected.parent),)) == 'fallback'
    worker.record_boundary_observation(context, guard, process)
    assert read_observation(context)['denials'] == ['external_directory_denied']
    assert guard == {'external_directory_denied'}


@pytest.mark.parametrize('site', [
    'torch._dynamo.utils:42', 'accelerate.checkpointing:307', 'PIL.Image:25',
])
def test_allowlisted_public_package_sites_are_retained(context, site):
    guard = probe.GuardDenials({'external_or_model_read_denied'})
    guard.failure_site = site
    worker.record_boundary_observation(context, guard, process)
    assert read_observation(context)['failure_site'] == site


@pytest.mark.parametrize('site', [
    r'C:\generated\not-public\code.py:42', '/generated/not-public/code.py:42',
    'user_package.module:42', 'torch.module:42\nsecret-message',
    'torch.module:42 extra-message', 'torch/../module:42',
    'torch.module:not-a-line', 'torch.' + 'x' * 1000 + ':42', None,
])
def test_untrusted_failure_sites_do_not_reach_observation(context, site):
    guard = probe.GuardDenials({'external_directory_denied'})
    guard.failure_site = site
    worker.record_boundary_observation(context, guard, process)
    assert read_observation(context)['failure_site'] == ''
    assert guard.failure_site == site


def test_many_unrecognized_denials_collapse_without_path_or_message_leak(context):
    unknown = {f'generated-untrusted-target-{number:04d}' for number in range(1000)}
    guard = probe.GuardDenials(unknown | (DENIALS - {'unknown_denial'}))
    guard.failure_site = 'torch._dynamo.utils:42'
    original = set(guard)
    worker.record_boundary_observation(context, guard, process)
    value = read_observation(context)
    assert set(value['denials']) == DENIALS
    assert 'generated-untrusted-target' not in json.dumps(value)
    assert set(guard) == original


def test_occupied_observation_is_retained_without_success_authority(context):
    path = context.work / OBSERVATION
    original = b'previous observation retained exactly\n'
    path.write_bytes(original)
    guard = probe.GuardDenials({'external_write_denied'})
    try:
        worker.record_boundary_observation(context, guard, process)
    except FileExistsError:
        pass  # The caller may handle an exclusive-write failure observationally.
    assert path.read_bytes() == original
    assert guard == {'external_write_denied'}
    assert not (context.work / 'training-result.json').exists()
