from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from core.background_jobs import BackgroundJobManager
from core import training_runtime_qualification as runtime
from core import training_tokenizer_contract as contract
from core import training_selected_tokenizers as selected
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_runtime_qualification import installation


@pytest.mark.skipif(os.name != 'nt', reason='Windows owned process')
@pytest.mark.parametrize('fault', ('unbound_success', 'network', 'handled_network', 'cache_read',
                                  'cache_directory', 'cache_mkdir', 'cache_write',
                                  'model', 'process', 'crash', 'cancel', 'deadline'))
def test_tokenizer_phase_cannot_hide_boundary_failures_or_promote_unbound_result(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / 'generated_parser_contract.py'
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding='utf-8') +
        f'\nPYTHON_VERSIONS = {{{sys.version_info[:2]!r}}}\n', encoding='utf-8')
    monkeypatch.setattr(runtime, 'PYTHON_VERSIONS', {sys.version_info[:2]})
    # Fake public packages isolate the boundary test from installed ML software.
    site = environment / 'Lib/site-packages'
    (site / 'transformers.py').write_text('class CLIPTokenizer: pass\n', encoding='utf-8')
    (source / 'library/strategy_sdxl.py').write_text('class SdxlTokenizeStrategy: pass\n', encoding='utf-8')
    tokenizer_contract = tmp_path / 'generated_tokenizer_contract.py'
    effects = {
        'network': 'import socket; socket.socket()',
        'handled_network': 'import socket\ntry: socket.socket()\nexcept PermissionError: pass',
        'cache_read': "(work/'cache'/'missing.json').read_bytes()",
        'cache_directory': "list((work/'cache').iterdir())",
        'cache_mkdir': "(work/'cache'/'unexpected').mkdir()",
        'cache_write': "(work/'cache'/'unexpected.json').write_text('unexpected')",
        'model': "(work/'absent.safetensors').read_bytes()",
        'process': "import subprocess; subprocess.Popen(['unexpected.exe'])",
        'crash': "raise RuntimeError('synthetic private exception marker')",
        'cancel': "(work/'ready').write_text('ready'); import time; time.sleep(120)",
        'deadline': "(work/'ready').write_text('ready'); import time; time.sleep(120)",
    }
    effect = effects.get(fault, 'pass')
    tokenizer_contract.write_text('def probe_generated_tokenizers(t, s, work):\n    ' +
        effect.replace('\n', '\n    ') + '\n    return ' + repr(contract.expected_report()) + '\n', encoding='utf-8')
    # Deliberately unbound ACK demonstrates that a child success is insufficient.
    protocol = tmp_path / 'generated_protocol.py'
    protocol.write_text("def wait_for_observation(*a): return 'a'*64\n", encoding='utf-8')
    request = {'schema_version': 4, 'nonce': 'a' * 32, 'source_revision': runtime.SOURCE_REVISION,
        'source': str(source), 'site_packages': str(site), 'contract': str(parser_contract),
        'tokenizer_contract': str(tokenizer_contract),
        'runtime_roots': {'environment': str(Path(sys.executable).parents[1]), 'python_base': sys.base_prefix},
        'native_observation': {'mapping': 'unused-generated-only', 'protocol': str(protocol)}}
    request_path = tmp_path / 'request.json'
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, 'run', (sys.executable, '-I', '-S', '-B', str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, tokenizer_contract, protocol, request_path),
        preview_fingerprint='b' * 64, timeout_seconds=2 if fault == 'deadline' else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / 'work/ready').exists()) if fault == 'cancel' else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked['status'] == 'held' and not checked['execution_ready']
    assert checked['tokenizer_checks'] is None and checked['synthetic_tokenizers_verified'] is False
    artifact = plan.destination / 'work/parser-result.json'
    if fault in {'cancel', 'deadline'}:
        assert not artifact.exists()
        assert result.status == ('cancelled' if fault == 'cancel' else 'failed')
    else:
        value = json.loads(artifact.read_bytes())
        if fault == 'unbound_success':
            assert value['tokenizer_checks'] == contract.expected_report()
            assert value['reason'] == 'synthetic_parser_and_tokenizers_only'
            assert checked['reason'] == 'parser_evidence_invalid'
        else:
            assert value['tokenizer_checks'] is None and value['checks'] is None
            assert value['status'] == 'held'
            if fault == 'handled_network': assert value['reason'] == 'tokenizer_boundary_failed'
        assert b'synthetic private exception marker' not in artifact.read_bytes()
    for path in (plan.destination / 'events').glob('*.json'):
        assert b'synthetic private exception marker' not in path.read_bytes()
    assert not list((plan.destination / 'work/cache').iterdir())


@pytest.mark.parametrize('fault', ('success', 'tokenizers', 'native_hash', 'runtime_change',
    'native_profile', 'native_controls', 'old_packet', 'network_denial', 'parser_file_denial'))
@pytest.mark.parametrize('schema', (4, 5, 15))
def test_parent_binds_both_check_sets_and_clears_authority_on_every_hold(installation, tmp_path, monkeypatch, fault, schema):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = TrainingProcessService().prepare(root, 'run', (sys.executable, '-c', 'pass'),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    # Controller-verification unit fixture, not a real native/process claim.
    destination = plan.destination
    destination.mkdir()
    (destination / 'events').mkdir()
    request = {'schema_version': schema, 'nonce': 'a' * 32}
    selected_binding = {'component_binding_sha256': 'a' * 64,
                        'slots': [{'role': role, 'identity': contract.fixture_identity(contract.fixture_files(role))} for role in (1, 2)]}
    if schema in {5, 15}:
        request['selected_tokenizers'] = {'binding': selected_binding}
    if schema == 15:
        request['environment_profile'] = 'local-processing-v1'
    checks = {'cases': [{'requested_sha256': runtime._sha(runtime._bytes(config)), 'effective_sha256': 'b' * 64}
                        for config in runtime.synthetic_configurations()],
              'parser_destinations': 198, 'defaults_sha256': 'c' * 64, 'unknown_cli_rejected': True}
    value = {'schema_version': 1, 'nonce': request['nonce'], 'request_sha256': runtime._sha(runtime._bytes(request)),
        'source_revision': runtime.SOURCE_REVISION, 'status': 'parser_checked',
        'reason': 'synthetic_parser_and_tokenizers_only', 'checks': checks, 'execution_ready': False,
        'python_version': '3.11.14', 'denied_operation': 'none', 'failure_site': '',
        'blocked_operations': [], 'software_roots_checked': True,
        'native_observation_sha256': 'd' * 64, 'tokenizer_checks': contract.expected_report()}
    selected_report = {'schema_version': 1, 'kind': 'sdxl_selected_tokenizer_check', 'profile': selected.PROFILE,
        'binding': selected_binding, 'case_set_sha256': selected.digest(contract.cases()),
        'checks': contract.expected_report()['checks'], 'model_compatibility_verified': False,
        'offline_execution_verified': False, 'execution_ready': False}
    if schema in {5, 15}:
        value.update(reason='selected_tokenizers_and_synthetic_captions_only', selected_tokenizer_checks=selected_report)
    if schema == 15:
        value.update(reason='native_selected_tokenizers_and_synthetic_captions_only',
            environment_profile='local-processing-v1', local_processing_checks=runtime.native_connectivity_checks(15))
        if fault == 'native_profile': value['environment_profile'] = 'diagnostic-offline-v1'
        if fault == 'native_controls': value['local_processing_checks']['loopback_after_tokenization'] = 1
        if fault == 'old_packet': value.pop('local_processing_checks')
        if fault == 'network_denial': value['blocked_operations'] = ['socket.__new__']
        if fault == 'parser_file_denial': value['blocked_operations'] = ['external_or_model_read_denied']
    if fault == 'tokenizers': value['tokenizer_checks']['checks'][0]['cases'][0]['output_sha256'] = 'e' * 64
    result = SimpleNamespace(status='exited_unverified', exit_code=0, tree_stopped=True,
                             destination=destination, journal_tip='f' * 64)
    rows = [{'details': {'plan': json.loads(runtime._bytes(TrainingProcessService._receipt(plan))) }},
            {'state': result.status, 'details': {'exit_code': 0, 'tree_stopped': True,
             'input_verification_sha256': ['1' * 64, '2' * 64, '3' * 64], 'native_observation_sha256': 'd' * 64}}]
    monkeypatch.setattr(TrainingRunJournal, 'read', lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, 'verified_receipt_hashes', lambda *a: ['1' * 64, '2' * 64, '3' * 64])
    monkeypatch.setattr(runtime, '_read', lambda *a, **k: runtime._bytes(value))
    observed = []
    def verify(plan, request, combined, digest):
        observed.append(deepcopy(combined))
        expected = {'parser': checks, 'tokenizers': contract.expected_report()}
        if schema in {5, 15}: expected['selected_tokenizers'] = selected_report
        if schema == 15: expected['local_processing'] = runtime.native_connectivity_checks(15)
        assert combined == expected
        if fault == 'native_hash': raise ValueError('stale_observation')
        return {'synthetic_unit_only': True}
    monkeypatch.setattr(runtime, 'verify_observation', verify)
    # Source-tree binding has separate real-manifest tests; this unit seam
    # isolates the combined parser/tokenizer/observation authority decision.
    monkeypatch.setattr(runtime, 'verify_selected_tokenizer_source_inventory', lambda *a, **k: None)
    fake_plan = SimpleNamespace(destination=destination, fingerprint=plan.fingerprint, inventories=(True,))
    if schema in {5, 15}:
        fake_plan.inventories = (True, True, True)
    if schema == 15:
        fake_plan.schema_version = 3
        fake_plan.environment_profile = 'local-processing-v1'
    monkeypatch.setattr(TrainingProcessService, '_receipt', lambda *a: rows[0]['details']['plan'])
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert not checked['execution_ready'] and not checked['runtime_code_verified']
    if fault in {'tokenizers', 'native_hash'} or (schema == 15 and fault in {'native_profile', 'native_controls', 'old_packet', 'network_denial'}):
        assert checked['status'] == 'held'
        assert checked['tokenizer_checks'] is None and checked['synthetic_tokenizers_verified'] is False
        if schema in {5, 15}:
            assert checked['selected_tokenizer_checks'] is None and checked['selected_tokenizer_behavior_verified'] is False
        if schema == 15:
            assert checked['native_selected_tokenizer_behavior_verified'] is False
            assert checked['local_processing_checks'] is None
        return
    assert len(observed) == 1 and checked['synthetic_tokenizers_verified']
    if schema == 15:
        assert checked['native_selected_tokenizer_behavior_verified'] is True
        assert checked['training_started'] is False
    if fault == 'runtime_change':
        monkeypatch.setattr(service, 'verify_result', lambda *a: checked)
        monkeypatch.setattr(service, 'inspect', lambda *a, **k: replace(inspection, blockers=('changed',)))
        owner = SimpleNamespace(execute=lambda *a, **k: result)
        held, _ = service.execute_prepared(inspection, fake_plan, request, None, process_service=owner)
        assert held['reason'] == 'runtime_changed' and held['tokenizer_checks'] is None
        assert held['synthetic_tokenizers_verified'] is False
        if schema in {5, 15}:
            assert held['selected_tokenizer_behavior_verified'] is False and held['selected_tokenizer_checks'] is None
        if schema == 15:
            assert held['native_selected_tokenizer_behavior_verified'] is False
            assert held['local_processing_checks'] is None


def test_standalone_runtime_controller_bootstrap_avoids_application_state(tmp_path):
    script = tmp_path / 'generated_bootstrap.py'
    script.write_text('import runpy,sys\n' +
        f'runpy.run_path({str(runtime.ROOT / "tools/qualify_training_runtime.py")!r})\n' +
        "assert not any(n=='core' or n=='version' or n.endswith(('.annotation','.settings','.external_write_transaction')) for n in sys.modules)\n" +
        "assert not any(n.startswith(('torch','transformers','PIL')) for n in sys.modules)\n", encoding='utf-8')
    result = subprocess.run([sys.executable, '-I', '-S', '-B', str(script)],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    assert result.returncode == 0, result.stderr
