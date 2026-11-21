"""Generated-only schema-16 parent receipts and owned-child fault checks."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import zipfile

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_runtime_qualification as runtime
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import TrainingProcessError, TrainingProcessService, TrainingRunJournal
from test_training_runtime_qualification import installation
from test_training_model_loading_runtime import parser_checks, result_value
from test_training_unet_step import _report


@pytest.mark.parametrize('fault', ('success', 'native_hash', 'profile', 'controls', 'old_packet',
    'network_denial', 'parser_file_denial', 'receipts', 'base_changed', 'output_changed', 'held', 'held_checks', 'runtime_changed', 'tree'))
def test_schema16_binds_generated_steps_without_granting_training(installation, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    prepared = TrainingProcessService().prepare(root, 'run', (sys.executable, '-c', 'pass'),
        inputs=(), preview_fingerprint=inspection.fingerprint, environment_profile='local-processing-v1')
    prepared.destination.mkdir()
    (prepared.destination / 'events').mkdir()
    plan = SimpleNamespace(destination=prepared.destination, fingerprint=prepared.fingerprint,
        schema_version=3, environment_profile='local-processing-v1', inventories=(True, True))
    request = {'schema_version': 16, 'nonce': 'a' * 32, 'environment_profile': 'local-processing-v1'}
    checks, steps = parser_checks(), _report()
    value = result_value(request, checks, None)
    value.pop('model_loading_checks')
    value.update(unet_step_checks=deepcopy(steps), reason='generated_unet_lora_step_only',
        environment_profile='local-processing-v1', local_processing_checks=runtime.native_connectivity_checks(16))
    if fault == 'profile': plan.environment_profile = 'diagnostic-offline-v1'
    if fault == 'controls': value['local_processing_checks']['loopback_after_optimizer'] = 1
    if fault == 'old_packet': value.pop('unet_step_checks')
    if fault == 'network_denial': value['blocked_operations'] = ['socket.__new__']
    if fault == 'parser_file_denial': value['blocked_operations'] = ['external_or_model_read_denied']
    if fault == 'base_changed': value['unet_step_checks']['checks'][0]['base_after_sha256'] = '0' * 64
    held = fault in {'held', 'held_checks'}
    if held:
        value.update(status='held', reason='unet_step_gpu_capacity_held', checks=None,
            local_processing_checks=None, native_observation_sha256='',
            unet_step_checks=None if fault == 'held' else steps)
    result = SimpleNamespace(status='failed' if held else 'exited_unverified', exit_code=2 if held else 0,
        tree_stopped=fault != 'tree', destination=plan.destination, journal_tip='f' * 64)
    receipts = ['1' * 64, '2' * 64, '3' * 64] if fault != 'receipts' else ['1' * 64]
    rows = [{'details': {'plan': json.loads(runtime._bytes(TrainingProcessService._receipt(prepared)))}},
        {'state': result.status, 'details': {'exit_code': result.exit_code, 'tree_stopped': result.tree_stopped,
            'input_verification_sha256': receipts, 'native_observation_sha256': value['native_observation_sha256']}}]
    monkeypatch.setattr(TrainingProcessService, '_receipt', lambda *a: rows[0]['details']['plan'])
    monkeypatch.setattr(TrainingRunJournal, 'read', lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, 'verified_receipt_hashes', lambda *a: receipts)
    monkeypatch.setattr(runtime, '_read', lambda *a, **k: runtime._bytes(value))
    def outputs(actual, work):
        assert actual == steps and work == plan.destination / 'work'
        if fault == 'output_changed': raise ValueError('changed_generated_output')
    monkeypatch.setattr(runtime, 'verify_unet_outputs', outputs)
    observed = []
    def verify(_, __, combined, ___):
        assert combined == {'parser': checks, 'unet_step': steps, 'local_processing': runtime.native_connectivity_checks(16)}
        observed.append(True)
        if fault == 'native_hash': raise ValueError('stale_native')
        return {'synthetic_unit_only': True}
    monkeypatch.setattr(runtime, 'verify_observation', verify)
    checked = service.verify_result(inspection, plan, result, request)
    assert checked['execution_ready'] is False and checked['selected_training_started'] is False
    assert 'training_started' not in checked  # Generated optimizer activity is explicit in its own report.
    if fault in {'success', 'parser_file_denial', 'runtime_changed'}:
        assert checked['generated_unet_lora_step_verified'] and len(observed) == 1
        assert checked['unet_step_checks'] == steps
        if fault == 'runtime_changed':
            monkeypatch.setattr(service, 'verify_result', lambda *a: deepcopy(checked))
            owner = SimpleNamespace(execute=lambda *a, **k: result)
            checked, _ = service.execute_prepared(inspection, plan, request, None, process_service=owner,
                reinspect=lambda: replace(inspection, blockers=('changed',)))
        else:
            return
    assert checked['status'] == 'held' and checked['generated_unet_lora_step_verified'] is False
    assert checked['unet_step_checks'] is None and checked['local_processing_checks'] is None


@pytest.mark.parametrize('options', ({}, {'prepare': True}, {'prepare': True, 'python_base': 'base', 'synthetic_tokenizers': True},
    {'prepare': True, 'python_base': 'base', 'selected_tokenizers': {}},
    {'prepare': True, 'python_base': 'base', 'native_model_loading': True}))
def test_unet_selection_requires_exclusive_prepared_software(installation, options):
    _, source, environment, root, _ = installation
    with pytest.raises(TrainingProcessError, match='generated GPU step'):
        ContainedRuntimeQualificationService().preflight(source, environment, root, None,
            synthetic_unet_step=True, **options)


@pytest.mark.skipif(os.name != 'nt', reason='Windows process ownership')
@pytest.mark.parametrize('fault', ('unbound_success', 'network', 'cache', 'stack_source', 'model_read', 'handled_read', 'public_site',
    'capacity', 'late_capacity', 'precision', 'crash', 'cancel', 'deadline'))
def test_schema16_generated_child_holds_faults_and_keeps_connectivity(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    contract = tmp_path / 'parser.py'
    contract.write_text(runtime.CONTRACT.read_text(encoding='utf-8') + '\nPYTHON_VERSIONS = {' + repr(sys.version_info[:2]) + '}\n', encoding='utf-8')
    site = environment / 'Lib/site-packages'
    (site / 'torch.py').write_text('# generated fake\n', encoding='utf-8')
    if fault == 'public_site':
        (site / 'torch.py').write_text("def attempt(work):\n    try:\n        (work / 'unselected.safetensors').read_bytes()\n    except PermissionError: pass\n", encoding='utf-8')
    (site / 'safetensors').mkdir()
    (site / 'safetensors/__init__.py').write_text('', encoding='utf-8')
    (site / 'safetensors/torch.py').write_text('', encoding='utf-8')
    (source / 'library').mkdir(exist_ok=True)
    (source / 'library/__init__.py').write_text('', encoding='utf-8')
    (source / 'library/sdxl_original_unet.py').write_text('', encoding='utf-8')
    (source / 'networks').mkdir()
    (source / 'networks/__init__.py').write_text('', encoding='utf-8')
    (source / 'networks/lora.py').write_text('', encoding='utf-8')
    effect = {
        'network': 'import socket\ns = socket.socket(); s.bind(("127.0.0.1", 0)); s.close()',
        'cache': '(work / "cache" / "generated.txt").write_text("generated")',
        'stack_source': 'import traceback; traceback.format_stack()',
        'late_capacity': 'raise ValueError("unet_step_gpu_capacity_held")',
        'model_read': '(work / "unselected.safetensors").read_bytes()',
        'handled_read': 'try: (work / "unselected.safetensors").read_bytes()\nexcept PermissionError: pass',
        'public_site': 'args[3].attempt(work)',
        'crash': 'raise RuntimeError("synthetic exception marker")',
        'cancel': '(work / "ready").write_text("ready")\nimport time; time.sleep(120)',
        'deadline': '(work / "ready").write_text("ready")\nimport time; time.sleep(120)',
    }.get(fault, 'pass')
    gate = ('raise ValueError("unet_step_gpu_capacity_held")' if fault == 'capacity' else
        'raise ValueError("unet_step_cuda_precision_unavailable")' if fault == 'precision' else 'pass')
    code = 'def filenames(): return ()\ndef device_gate(torch):\n    ' + gate + '\ndef probe_steps(*args):\n    work = args[-1]\n    ' + effect.replace('\n', '\n    ') + '\n    return ' + repr(_report()) + '\n'
    bundle = tmp_path / 'unet.zip'
    with zipfile.ZipFile(bundle, 'w') as archive:
        archive.writestr('_collectigen_unet_step/__init__.py', '')
        archive.writestr('_collectigen_unet_step/training_unet_step_contract.py', code)
    catalog = tmp_path / 'generated-unet-catalog.json'; catalog.write_bytes(b'{}')
    protocol = tmp_path / 'protocol.py'; protocol.write_text("def wait_for_observation(*a): return 'a' * 64\n", encoding='utf-8')
    request = {'schema_version': 16, 'nonce': 'a' * 32, 'source_revision': runtime.SOURCE_REVISION,
        'source': str(source), 'site_packages': str(site), 'contract': str(contract),
        'unet_step_bundle': str(bundle), 'unet_step_catalog': str(catalog),
        'environment_profile': 'local-processing-v1',
        'runtime_roots': {'environment': str(Path(sys.executable).parents[1]), 'python_base': sys.base_prefix},
        'native_observation': {'mapping': 'generated-unit-only', 'protocol': str(protocol)}}
    request_path = tmp_path / 'request.json'; request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, 'run', (sys.executable, '-I', '-S', '-B', str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, contract, bundle, catalog, protocol, request_path),
        environment_profile='local-processing-v1', preview_fingerprint='b' * 64,
        timeout_seconds=2 if fault == 'deadline' else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / 'work/ready').exists()) if fault == 'cancel' else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert not checked['generated_unet_lora_step_verified'] and checked['status'] == 'held'
    artifact = plan.destination / 'work/parser-result.json'
    if fault in {'cancel', 'deadline'}:
        assert (plan.destination / 'work/ready').exists() and not artifact.exists()
        assert result.status == ('cancelled' if fault == 'cancel' else 'failed')
        return
    value = json.loads(artifact.read_bytes())
    assert b'synthetic exception marker' not in artifact.read_bytes()
    if fault in {'unbound_success', 'network', 'cache', 'stack_source'}:
        assert value['unet_step_checks'] is not None and value['status'] == 'parser_checked'
        assert value['local_processing_checks'] == runtime.native_connectivity_checks(16)
    else:
        assert value['unet_step_checks'] is None and value['status'] == 'held'
        assert value['reason'] == {'model_read': 'external_or_model_read_denied',
            'handled_read': 'unet_step_boundary_failed', 'public_site': 'unet_step_boundary_failed', 'capacity': 'unet_step_gpu_capacity_held', 'late_capacity': 'unet_step_gpu_capacity_held',
            'precision': 'unet_step_cuda_precision_unavailable', 'crash': 'unet_step_failed'}[fault]
        if fault == 'public_site':
            assert value['failure_site'] == 'torch:3'
            assert b'unselected.safetensors' not in artifact.read_bytes()


@pytest.mark.parametrize('fault', ('success', 'size', 'hash', 'missing', 'directory'))
def test_retained_generated_outputs_require_exact_stable_files(tmp_path, fault):
    value = _report()
    for filename, row in zip(runtime.unet_step.filenames(), value['checks']):
        raw = ('generated-' + filename).encode('ascii')
        (tmp_path / filename).write_bytes(raw)
        row.update(output_bytes=len(raw), output_sha256=runtime._sha(raw))
    path = tmp_path / runtime.unet_step.filenames()[0]
    if fault == 'size': path.write_bytes(path.read_bytes() + b'changed')
    if fault == 'hash': path.write_bytes(b'x' * path.stat().st_size)
    if fault in {'missing', 'directory'}: path.unlink()
    if fault == 'directory': path.mkdir()
    if fault == 'success':
        runtime.verify_unet_outputs(value, tmp_path)
    else:
        with pytest.raises((ValueError, OSError, TrainingProcessError)):
            runtime.verify_unet_outputs(value, tmp_path)
