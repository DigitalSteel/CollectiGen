"""Normal-connectivity process plans and generated-only loading evidence."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_runtime_qualification as runtime
from core import training_model_loading_contract as loading
from core.training_process import (LEGACY_ENVIRONMENT, LOCAL_ENVIRONMENT,
    TrainingProcessError, TrainingProcessService, TrainingRunJournal, _bytes, _sha)
from test_training_process import setup
from test_training_runtime_qualification import installation
from test_training_model_loading_runtime import parser_checks, result_value


def local_checks():
    return {'environment_profile': LOCAL_ENVIRONMENT, 'offline_overrides_absent': True,
        'loopback_before_import': True, 'loopback_after_loading': True}


def test_legacy_fingerprint_and_receipt_remain_unchanged(setup):
    service, _, make, _ = setup
    plan = make()
    for version in (1, 2):
        historical = replace(plan, schema_version=version)
        value = asdict(historical)
        value.pop('environment_profile')
        if version == 1:
            value.pop('inventories')
        assert historical.fingerprint == _sha(_bytes(value))
        assert 'environment_profile' not in service._receipt(historical)
    native = replace(plan, schema_version=3, environment_profile=LOCAL_ENVIRONMENT)
    native.validate()
    assert native.fingerprint != plan.fingerprint
    assert service._receipt(native)['environment_profile'] == LOCAL_ENVIRONMENT
    service._validate_receipt(json.loads(_bytes(service._receipt(native))))
    assert service._environment(native.destination)["HF_HUB_OFFLINE"] == "1"


@pytest.mark.parametrize('version', ([], {}, True, None, '3', 4))
def test_malformed_recovery_version_is_a_controlled_hold(setup, version):
    service, _, make, _ = setup
    plan = make(environment_profile=LOCAL_ENVIRONMENT)
    receipt = json.loads(_bytes(service._receipt(plan)))
    receipt['schema_version'] = version
    with pytest.raises(TrainingProcessError, match='version or fields'):
        service._validate_receipt(receipt)


@pytest.mark.parametrize('profile', (True, None, '', 'future-v1', {}, LEGACY_ENVIRONMENT))
def test_invalid_or_substituted_native_profile_cannot_launch_or_recover(setup, profile):
    service, jobs, make, root = setup
    plan = make(environment_profile=LOCAL_ENVIRONMENT)
    changed = replace(plan, environment_profile=profile)
    with pytest.raises(TrainingProcessError, match='environment'):
        service.execute(changed, changed.fingerprint, jobs)
    assert not plan.destination.exists() and not jobs.active()
    receipt = json.loads(_bytes(service._receipt(plan)))
    receipt['environment_profile'] = profile
    with pytest.raises(TrainingProcessError, match='environment'):
        service._validate_receipt(receipt)


@pytest.mark.skipif(os.name != 'nt', reason='Windows process ownership')
def test_native_environment_and_recovery_preserve_authority(setup, monkeypatch):
    for name in ('HF_TOKEN', 'HTTPS_PROXY', 'COLLECTIGEN_SYNTHETIC_SECRET',
                 'HF_HUB_OFFLINE', 'HF_DATASETS_OFFLINE', 'TRANSFORMERS_OFFLINE'):
        monkeypatch.setenv(name, 'synthetic-do-not-inherit')
    service, jobs, make, _ = setup
    plan = make('environment', environment_profile=LOCAL_ENVIRONMENT)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == 'exited_unverified' and result.tree_stopped and not jobs.active()
    environment = json.loads((plan.destination / 'work/environment.json').read_bytes())
    assert not {'HF_TOKEN', 'HTTPS_PROXY', 'COLLECTIGEN_SYNTHETIC_SECRET',
        'HF_HUB_OFFLINE', 'HF_DATASETS_OFFLINE', 'TRANSFORMERS_OFFLINE'} & environment.keys()
    assert environment['HF_HUB_DISABLE_TELEMETRY'] == '1'
    assert environment['HOME'] == str(plan.destination / 'work/home')
    rows, tip = TrainingRunJournal(plan.destination).read()
    assert rows[0]['details']['plan']['environment_profile'] == LOCAL_ENVIRONMENT
    assert len(rows[-1]['details']['input_verification_sha256']) == 3
    recovered = service.recover(plan.destination, tip)
    assert recovered.status == 'exited_unverified' and recovered.journal_tip == tip


@pytest.mark.skipif(os.name != 'nt', reason='Windows process ownership')
@pytest.mark.parametrize('mode', ('failure', 'orphan', 'wait'))
def test_native_failure_deadline_and_descendants_retain_unverified_outputs(setup, mode):
    service, jobs, make, _ = setup
    plan = make(mode, environment_profile=LOCAL_ENVIRONMENT, timeout_seconds=.8 if mode == 'wait' else 6)
    result = service.execute(plan, plan.fingerprint, jobs)
    assert result.status == 'failed' and result.tree_stopped and not jobs.active()
    assert service.recover(plan.destination, result.journal_tip).status == 'failed'


@pytest.mark.skipif(os.name != 'nt', reason='Windows process ownership')
@pytest.mark.parametrize('profile', (LEGACY_ENVIRONMENT, LOCAL_ENVIRONMENT))
def test_guard_network_and_owned_child_compatibility_preserves_file_scope(tmp_path, profile):
    root = tmp_path / 'jobs'
    root.mkdir()
    script = tmp_path / 'generated_probe.py'
    script.write_text('''import json, pathlib, runpy, subprocess, sys
probe = runpy.run_path(sys.argv[1])
work = pathlib.Path.cwd()
profile = sys.argv[2]
denials = probe['install_guard'](work.parent, (sys.base_prefix, pathlib.Path(sys.executable).parent), profile=profile)
results = {}
for name, action in (
    ('network', probe['check_local_connectivity'] if profile == 'local-processing-v1' else lambda: __import__('socket').socket().close()),
    ('child', lambda: subprocess.run([sys.executable, '-I', '-S', '-c', 'pass'], check=True, timeout=5)),
    ('external_read', lambda: pathlib.Path(sys.argv[3]).read_bytes()),
    ('external_write', lambda: pathlib.Path(sys.argv[3]).write_bytes(b'wrong')),
    ('model_read', lambda: (work / 'unselected.safetensors').read_bytes()),
):
    try:
        action()
        results[name] = 'allowed'
    except PermissionError:
        results[name] = 'denied'
(work / 'results.json').write_text(json.dumps(results))
''', encoding='utf-8')
    outside = tmp_path / 'generated-private-marker.txt'
    outside.write_bytes(b'generated outside read scope')
    service, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = service.prepare(root, 'run', (sys.executable, '-I', '-S', '-B', str(script),
        str(runtime.PROBE), profile, str(outside)), inputs=(script, runtime.PROBE),
        environment_profile=profile, preview_fingerprint='a' * 64)
    try:
        result = service.execute(plan, plan.fingerprint, jobs)
        assert result.status == 'exited_unverified', result
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    results = json.loads((plan.destination / 'work/results.json').read_bytes())
    allowed = 'allowed' if profile == LOCAL_ENVIRONMENT else 'denied'
    assert results == {'network': allowed, 'child': allowed, 'external_read': 'denied',
        'external_write': 'denied', 'model_read': 'denied'}
    assert outside.read_bytes() == b'generated outside read scope'


@pytest.mark.parametrize('fault', ('success', 'old_packet', 'profile', 'connectivity',
    'boolean', 'selected_weights', 'native_hash', 'input_receipt', 'exit', 'live_tree',
    'external_write_denied', 'external_or_model_read_denied', 'external_directory_denied', 'socket.__new__', 'subprocess.Popen'))
def test_native_loading_receipt_requires_exact_process_connectivity_and_model_evidence(installation, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, 'run', (sys.executable, '-c', 'pass'),
        preview_fingerprint=inspection.fingerprint, environment_profile=LOCAL_ENVIRONMENT)
    request = {'schema_version': 14, 'nonce': 'a' * 32, 'environment_profile': LOCAL_ENVIRONMENT}
    plan.destination.mkdir()
    (plan.destination / 'events').mkdir()
    checks, model_checks = parser_checks(), loading.expected_report()
    value = result_value(request, checks, model_checks)
    value.update(reason='generated_native_model_loading_only', environment_profile=LOCAL_ENVIRONMENT,
        local_processing_checks=local_checks())
    if fault == 'old_packet':
        value.pop('environment_profile')
        value.pop('local_processing_checks')
    elif fault == 'profile':
        value['environment_profile'] = LEGACY_ENVIRONMENT
    elif fault == 'connectivity':
        value['local_processing_checks']['loopback_after_loading'] = False
    elif fault == 'boolean':
        value['local_processing_checks']['loopback_before_import'] = 1
    elif fault == 'selected_weights':
        value['model_loading_checks'] = {**model_checks, 'selected_model_weights_loaded': True}
    elif fault == 'native_hash':
        value['native_observation_sha256'] = 'e' * 64
    elif fault in {'external_write_denied', 'external_or_model_read_denied', 'external_directory_denied', 'socket.__new__', 'subprocess.Popen'}:
        value['blocked_operations'] = [fault]
    result = SimpleNamespace(status='exited_unverified', exit_code=1 if fault == 'exit' else 0,
        tree_stopped=fault != 'live_tree', destination=plan.destination, journal_tip='f' * 64)
    hashes = ['1' * 64, '2' * 64, '3' * 64]
    rows = [{'details': {'plan': json.loads(_bytes(TrainingProcessService._receipt(plan)))}},
        {'state': result.status, 'details': {'exit_code': 0, 'tree_stopped': True,
            'input_verification_sha256': hashes[:2] if fault == 'input_receipt' else hashes,
            'native_observation_sha256': 'd' * 64}}]
    monkeypatch.setattr(TrainingRunJournal, 'read', lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, 'verified_receipt_hashes', lambda *a: hashes)
    monkeypatch.setattr(runtime, '_read', lambda *a, **k: _bytes(value))
    observed = []
    def verify(_, __, combined, ___):
        observed.append(deepcopy(combined))
        assert combined == {'parser': checks, 'model_loading': model_checks, 'local_processing': local_checks()}
        return {'synthetic_unit_only': True}
    monkeypatch.setattr(runtime, 'verify_observation', verify)
    fake = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint,
        schema_version=3, environment_profile=LOCAL_ENVIRONMENT, inventories=(True, True))
    monkeypatch.setattr(TrainingProcessService, '_receipt', lambda *a: rows[0]['details']['plan'])
    report = service.verify_result(inspection, fake, result, request)
    assert report['execution_ready'] is False and report['training_started'] is False
    assert report['remaining_gates'] == list(runtime.NATIVE_REMAINING_GATES)
    accepted = fault in {'success', 'external_write_denied', 'external_or_model_read_denied', 'external_directory_denied'}
    assert report['generated_native_model_loading_verified'] is accepted
    assert bool(observed) is accepted
    if not accepted:
        assert report['status'] == 'held' and report['model_loading_checks'] is None


def test_changed_final_inspection_clears_native_loading_authority(installation, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, 'run', (sys.executable, '-c', 'pass'),
        preview_fingerprint=inspection.fingerprint, environment_profile=LOCAL_ENVIRONMENT)
    plan = SimpleNamespace(**{**plan.__dict__, 'inventories': (True, True), 'destination': plan.destination, 'fingerprint': plan.fingerprint})
    request = {'schema_version': 14, 'environment_profile': LOCAL_ENVIRONMENT}
    report = {**inspection.summary(), 'status': 'parser_checked',
        'synthetic_model_loading_verified': True, 'generated_native_model_loading_verified': True,
        'model_loading_checks': loading.expected_report(), 'local_processing_checks': local_checks()}
    monkeypatch.setattr(service, 'verify_result', lambda *a: deepcopy(report))
    owner = SimpleNamespace(execute=lambda *a, **k: None)
    held, _ = service.execute_prepared(inspection, plan, request, None, process_service=owner,
        reinspect=lambda: replace(inspection, blockers=('changed',)))
    assert held['reason'] == 'runtime_changed' and held['model_loading_checks'] is None
    assert held['local_processing_checks'] is None
    assert not held['synthetic_model_loading_verified'] and not held['generated_native_model_loading_verified']
