"""Schema-13 generated conditioning routing and receipt boundaries.

Fixtures are generated packages and generated child modules only.  The tests
exercise authority transport, not a trainer, selected model, cache, or user
dataset.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from core import training_conditioning_contract as conditioning
from core import training_dataset_binding as binding
from core import training_dataset_preparation as preparation
from core import training_model_pairing_contract as pairing
from core import training_runtime_qualification as runtime
from core.background_jobs import BackgroundJobManager
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_model_pairing_runtime import (
    _journal, _parser_checks, _prepared_plan, pairing_package,
)
from test_training_preflight import fixture_base
from test_training_runtime_qualification import installation


def _request(tmp_path):
    package, selection = pairing_package(tmp_path)
    selected = {
        'package': str(tmp_path / 'owned-replica'), 'binding': preparation.binding(selection),
        'summary': preparation.assess_manifest(package.manifest),
        'code_bundle': str(tmp_path / 'conditioning-code.zip'),
    }
    return {'schema_version': 13, 'nonce': 'a' * 32, 'dataset_preparation': selected,
            'model_pairing': {'caption_limit': 75}, 'conditioning': True}


def _result_value(request, checks, preparation_checks, pairing_checks, conditioning_checks):
    return {
        'schema_version': 1, 'nonce': request['nonce'],
        'request_sha256': runtime._sha(runtime._bytes(request)),
        'source_revision': runtime.SOURCE_REVISION, 'status': 'parser_checked',
        'reason': 'generated_encoder_conditioning_only', 'checks': checks,
        'execution_ready': False, 'python_version': '3.11.14',
        'denied_operation': 'none', 'failure_site': '', 'blocked_operations': [],
        'software_roots_checked': True, 'native_observation_sha256': 'd' * 64,
        'dataset_preparation_checks': preparation_checks,
        'model_pairing_checks': pairing_checks,
        'conditioning_checks': conditioning_checks,
    }


def test_schema13_preflight_binds_conditioning_replica_bundle_and_three_inventories(installation, tmp_path, monkeypatch):
    from core import training_preflight as preflight
    _, source, environment, root, _ = installation
    base = fixture_base(installation, tmp_path)
    catalog = source / 'generated-catalog.json'
    catalog.write_bytes(runtime.CATALOG.read_bytes())
    monkeypatch.setattr(runtime, 'CATALOG', catalog)
    package, selection = pairing_package(tmp_path)
    memory = preparation.SelectionMemory(selection)
    jobs = BackgroundJobManager()
    try:
        inspection, plan, request, receipt = preflight.ContainedRuntimeQualificationService().preflight(
            source, environment, root, jobs, prepare=True, python_base=base,
            selected_dataset={'memory': memory.descriptor, 'binding': preparation.binding(selection),
                              'summary': preparation.assess_manifest(package.manifest)},
            model_pairing={'caption_limit': 75}, conditioning=True)
        assert inspection.probe_ready and request['schema_version'] == 13
        assert request['conditioning'] is True and request['model_pairing'] == {'caption_limit': 75}
        assert len(plan.inventories) == 3 and plan.timeout_seconds == 300
        from core.training_source_loader import VERIFIER_MODULES
        captured = {item.path: item.sha256 for item in plan.inputs}
        for name in VERIFIER_MODULES:
            verifier = runtime.ROOT / 'core' / (name + '.py')
            assert captured[str(verifier)] == hashlib.sha256(verifier.read_bytes()).hexdigest()
        assert Path(request['dataset_preparation']['code_bundle']).read_bytes() == runtime.dataset_preparation_bundle()
        assert Path(request['model_pairing_bundle']).read_bytes() == runtime.model_pairing_bundle()
        assert {request['model_pairing_bundle'], request['model_pairing_catalog']} <= {item.path for item in plan.inputs}
        assert plan.inventories[2].root == request['dataset_preparation']['package']
        assert str(package.destination).encode() not in runtime._bytes(request)
        assert str(package.destination).encode() not in runtime._bytes(receipt)
    finally:
        memory.close()
        jobs.shutdown()


@pytest.mark.parametrize('fault', ('success', 'nonce', 'preparation', 'pairing', 'conditioning',
                                  'authority', 'extra', 'unbound_native'))
def test_schema13_requires_one_exact_atomic_native_receipt(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checks = _parser_checks()
    preparation_checks = preparation.expected_report(request['dataset_preparation'])
    pairing_checks = pairing.expected_report(request['dataset_preparation'], request['model_pairing'])
    conditioning_checks = conditioning.expected_report(request['dataset_preparation'], request['model_pairing'])
    value = _result_value(request, checks, preparation_checks, pairing_checks, conditioning_checks)
    if fault == 'nonce':
        value['nonce'] = 'b' * 32
    elif fault == 'preparation':
        value['dataset_preparation_checks'] = deepcopy(preparation_checks)
        value['dataset_preparation_checks']['binding']['package_fingerprint'] = '0' * 64
    elif fault == 'pairing':
        value['model_pairing_checks'] = deepcopy(pairing_checks)
        value['model_pairing_checks']['caption_limit'] = 150
    elif fault == 'conditioning':
        value['conditioning_checks'] = deepcopy(conditioning_checks)
        value['conditioning_checks']['vector_width'] = 1
    elif fault == 'authority':
        value['conditioning_checks'] = deepcopy(conditioning_checks)
        value['conditioning_checks']['forward_pass_verified'] = True
    elif fault == 'extra':
        value['conditioning_checks'] = {**conditioning_checks, 'private': 'generated marker'}
    elif fault == 'unbound_native':
        value['native_observation_sha256'] = 'e' * 64
    result = SimpleNamespace(status='exited_unverified', exit_code=0, tree_stopped=True,
                             destination=plan.destination, journal_tip='f' * 64)
    _journal(monkeypatch, plan, result)
    parser_result = plan.destination / 'work' / 'parser-result.json'
    monkeypatch.setattr(runtime, '_read', lambda path, **_: runtime._bytes(value)
                        if Path(path) == parser_result else pytest.fail(path))
    observed = []
    def verify(_, __, combined, ___):
        observed.append(deepcopy(combined))
        assert combined == {'parser': checks, 'dataset_preparation': preparation_checks,
                            'model_pairing': pairing_checks, 'conditioning': conditioning_checks}
        return {'generated_unit_only': True}
    monkeypatch.setattr(runtime, 'verify_observation', verify)
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint,
                                inventories=(True, True, True))
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked['execution_ready'] is False
    if fault == 'success':
        assert observed and checked['status'] == 'parser_checked'
        assert checked['package_preparation_verified'] is True
        assert checked['generated_model_pairing_verified'] is True
        assert checked['generated_encoder_conditioning_verified'] is True
        assert checked['conditioning_checks'] == conditioning_checks
        assert not any(checked[key] for key in ('runtime_code_verified', 'execution_ready'))
        return
    assert not observed and checked['status'] == 'held'
    assert checked['dataset_preparation_checks'] is checked['model_pairing_checks'] is checked['conditioning_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is checked['generated_encoder_conditioning_verified'] is False


@pytest.mark.parametrize('fault', ('null', 'preparation', 'pairing', 'conditioning'))
def test_schema13_exit2_requires_all_nested_receipts_null(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    value = _result_value(
        request, None,
        None if fault != 'preparation' else preparation.expected_report(request['dataset_preparation']),
        None if fault != 'pairing' else pairing.expected_report(request['dataset_preparation'], request['model_pairing']),
        None if fault != 'conditioning' else conditioning.expected_report(request['dataset_preparation'], request['model_pairing']))
    value.update(status='held', reason='conditioning_failed', checks=None, native_observation_sha256='')
    result = SimpleNamespace(status='failed', exit_code=2, tree_stopped=True,
                             destination=plan.destination, journal_tip='f' * 64)
    _journal(monkeypatch, plan, result, native='')
    parser_result = plan.destination / 'work' / 'parser-result.json'
    monkeypatch.setattr(runtime, '_read', lambda path, **_: runtime._bytes(value)
                        if Path(path) == parser_result else pytest.fail(path))
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint,
                                inventories=(True, True, True))
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked['dataset_preparation_checks'] is checked['model_pairing_checks'] is checked['conditioning_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is checked['generated_encoder_conditioning_verified'] is False
    assert checked['status'] == 'held'
    assert checked['reason'] == ('conditioning_failed' if fault == 'null' else 'parser_evidence_invalid')


@pytest.mark.parametrize('fault, reason', (
    ('original_changed', 'package_changed_after_preparation'),
    ('conditioning_invalid', 'conditioning_held'),
))
def test_conditioning_facade_autoenables_pairing_and_revokes_all_outer_authorities(tmp_path, monkeypatch, fault, reason):
    package, selection = pairing_package(tmp_path)
    summary = preparation.assess_manifest(package.manifest)
    service = binding.ContainedDatasetPreparationService()
    checks = []
    def check(*args, **kwargs):
        checks.append('check')
        state = 'package_unavailable_or_changed' if fault == 'original_changed' and len(checks) > 1 else 'admitted'
        return preparation.profile_report(preparation.binding(selection), summary if state == 'admitted' else None, state)
    destination = tmp_path / 'prepared'; destination.mkdir()
    def qualify(*args, **kwargs):
        descriptor, pairing_request = kwargs['selected_dataset'], kwargs['model_pairing']
        assert kwargs['conditioning'] is True and pairing_request == {'caption_limit': 75}
        report = {
            'status': 'parser_checked', 'package_preparation_verified': True,
            'dataset_preparation_checks': preparation.expected_report(descriptor),
            'generated_model_pairing_verified': True,
            'model_pairing_checks': pairing.expected_report(descriptor, pairing_request),
            'generated_encoder_conditioning_verified': True,
            'conditioning_checks': conditioning.expected_report(descriptor, pairing_request),
        }
        if fault == 'conditioning_invalid':
            report['conditioning_checks']['vector_width'] = 1
        return report, destination
    monkeypatch.setattr(service, 'check', check)
    monkeypatch.setattr(service, 'qualify', qualify)
    report, _ = service.prepare_package(package, SdxlLoraRecipe(), 'unused', 'unused', 'unused',
                                        tmp_path / 'runs', None, generated_conditioning=True)
    assert report['status'] == 'held' and report['reason'] == reason
    assert report['package_preparation_verified'] is False
    assert report['generated_model_pairing_verified'] is False
    assert report['generated_encoder_conditioning_verified'] is False


def test_schema13_source_reinspection_revokes_all_three_authorities(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checked = {**inspection.summary(), 'status': 'parser_checked',
        'reason': 'generated_encoder_conditioning_only', 'checks': _parser_checks(),
        'dataset_preparation_checks': preparation.expected_report(request['dataset_preparation']),
        'model_pairing_checks': pairing.expected_report(request['dataset_preparation'], request['model_pairing']),
        'conditioning_checks': conditioning.expected_report(request['dataset_preparation'], request['model_pairing']),
        'package_preparation_verified': True, 'generated_model_pairing_verified': True,
        'generated_encoder_conditioning_verified': True,
        'execution_ready': False, 'runtime_code_verified': False}
    result = SimpleNamespace(status='exited_unverified', exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip='f' * 64)
    monkeypatch.setattr(service, 'verify_result', lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, 'inspect', lambda *a, **k: replace(inspection, blockers=('changed',)))
    held, _ = service.execute_prepared(inspection, plan, request, None,
        process_service=SimpleNamespace(execute=lambda *a, **k: result))
    assert held['status'] == 'held' and held['reason'] == 'runtime_changed'
    assert held['dataset_preparation_checks'] is held['model_pairing_checks'] is held['conditioning_checks'] is None
    assert held['package_preparation_verified'] is held['generated_model_pairing_verified'] is held['generated_encoder_conditioning_verified'] is False
    assert held['execution_ready'] is held['runtime_code_verified'] is False


def _pairing_bundle(path, effect):
    source = """def expected_report(dataset_request, pairing_request):
    return {}
def validate_report(value, dataset_request, pairing_request):
    return value
"""
    conditioning_source = """def expected_report(dataset_request, pairing_request):
    return {}
def validate_report(value, dataset_request, pairing_request):
    return value
def probe_conditioning(model_module, torch, safetensors, model_catalog, tokenizer_class, strategy_class, encoding_class, config_module, entry_module, dataset_module, size_module, np, Image, dataset_request, pairing_request, work):
    %s
    return {'model_pairing_checks': {'dataset_preparation_checks': {}}, 'generated_fixture_only': True}
""" % effect.replace('\n', '\n    ')
    with ZipFile(path, 'x', compression=ZIP_DEFLATED) as archive:
        archive.writestr('_collectigen_pairing/__init__.py', b'')
        archive.writestr('_collectigen_pairing/training_model_pairing_contract.py', source)
        archive.writestr('_collectigen_pairing/training_conditioning_contract.py', conditioning_source)
        archive.writestr('_collectigen_pairing/training_model_loading_contract.py',
                         'def filenames(): return ()\n')


def _preparation_bundle(path):
    with ZipFile(path, 'x', compression=ZIP_DEFLATED) as archive:
        archive.writestr('_collectigen_preparation/__init__.py', b'')
        archive.writestr('_collectigen_preparation/training_dataset_preparation.py',
                         'def expected_report(request): return {}\n')


@pytest.mark.skipif(os.name != 'nt', reason='Windows owned process')
@pytest.mark.parametrize('fault', ('unbound_success', 'network', 'handled_network', 'cache_read',
                                  'model_read', 'crash', 'cancel', 'deadline'))
def test_schema13_child_boundary_failures_revoke_all_authorities(installation, tmp_path, monkeypatch, fault):
    """Generated child only: faults must never yield a bound schema-13 receipt."""
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / 'generated_parser_contract.py'
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding='utf-8') +
        '\nPYTHON_VERSIONS = {' + repr(sys.version_info[:2]) + '}\n', encoding='utf-8')
    monkeypatch.setattr(runtime, 'PYTHON_VERSIONS', {sys.version_info[:2]})
    site = environment / 'Lib' / 'site-packages'
    library = source / 'library'
    for name in ('config_util.py', 'dataset.py', 'sdxl_model_util.py', 'sdxl_train_util.py'):
        (library / name).write_text('# generated fixture\n', encoding='utf-8')
    (library / 'strategy_sdxl.py').write_text(
        'class SdxlTokenizeStrategy: pass\nclass SdxlTextEncodingStrategy: pass\n', encoding='utf-8')
    (library / 'sdxl_train_network.py').write_text('class SdxlNetworkTrainer: pass\n', encoding='utf-8')
    for name in ('torch.py', 'numpy.py'):
        (site / name).write_text('# generated fixture\n', encoding='utf-8')
    (site / 'transformers.py').write_text('class CLIPTokenizer: pass\n', encoding='utf-8')
    (site / 'safetensors').mkdir()
    (site / 'safetensors' / '__init__.py').write_text('# generated\n', encoding='utf-8')
    (site / 'safetensors' / 'torch.py').write_text('# generated\n', encoding='utf-8')
    (site / 'PIL').mkdir()
    (site / 'PIL' / '__init__.py').write_text('# generated\n', encoding='utf-8')
    (site / 'PIL' / 'Image.py').write_text('# generated\n', encoding='utf-8')
    effects = {
        'network': 'import socket; socket.socket()',
        'handled_network': 'import socket\ntry: socket.socket()\nexcept PermissionError: pass',
        'cache_read': "(work / 'cache' / 'missing.json').read_bytes()",
        'model_read': "(work / 'unselected.safetensors').read_bytes()",
        'crash': "raise RuntimeError('synthetic private exception marker')",
        'cancel': "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
        'deadline': "(work / 'ready').write_text('ready')\nimport time; time.sleep(120)",
    }
    prep_bundle, pairing_bundle = tmp_path / 'generated-preparation.zip', tmp_path / 'generated-pairing.zip'
    _preparation_bundle(prep_bundle)
    _pairing_bundle(pairing_bundle, effects.get(fault, 'pass'))
    protocol = tmp_path / 'generated_protocol.py'
    protocol.write_text("def wait_for_observation(*args): return 'a' * 64\n", encoding='utf-8')
    selected = _request(tmp_path)['dataset_preparation']
    request = {
        'schema_version': 13, 'nonce': 'a' * 32, 'source_revision': runtime.SOURCE_REVISION,
        'source': str(source), 'site_packages': str(site), 'contract': str(parser_contract),
        'dataset_preparation': {**selected, 'code_bundle': str(prep_bundle)},
        'model_pairing': {'caption_limit': 75}, 'model_pairing_bundle': str(pairing_bundle),
        'model_pairing_catalog': str(tmp_path / 'generated-catalog.json'), 'conditioning': True,
        'runtime_roots': {'environment': str(Path(sys.executable).parents[1]), 'python_base': sys.base_prefix},
        'native_observation': {'mapping': 'generated-unit-only', 'protocol': str(protocol)},
    }
    Path(request['model_pairing_catalog']).write_text('{}', encoding='utf-8')
    request_path = tmp_path / 'request.json'
    request_path.write_bytes(runtime._bytes(request))
    process, jobs = TrainingProcessService(), BackgroundJobManager()
    plan = process.prepare(root, 'run', (sys.executable, '-I', '-S', '-B', str(runtime.PROBE), str(request_path)),
        inputs=(runtime.PROBE, parser_contract, prep_bundle, pairing_bundle, Path(request['model_pairing_catalog']),
                protocol, request_path), preview_fingerprint='b' * 64,
        timeout_seconds=2 if fault == 'deadline' else 20)
    try:
        result = process.execute(plan, plan.fingerprint, jobs,
            should_cancel=(lambda: (plan.destination / 'work' / 'ready').exists()) if fault == 'cancel' else None)
        assert result.tree_stopped and not jobs.active()
    finally:
        jobs.shutdown()
    checked = service.verify_result(service.inspect(source, environment), plan, result, request)
    assert checked['status'] == 'held' and checked['execution_ready'] is False
    assert checked['dataset_preparation_checks'] is checked['model_pairing_checks'] is checked['conditioning_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is checked['generated_encoder_conditioning_verified'] is False
    artifact = plan.destination / 'work' / 'parser-result.json'
    if fault in {'cancel', 'deadline'}:
        assert (plan.destination / 'work' / 'ready').exists() and not artifact.exists()
        assert result.status == ('cancelled' if fault == 'cancel' else 'failed')
        return
    assert artifact.exists()
    value = json.loads(artifact.read_bytes())
    if fault == 'unbound_success':
        assert value['status'] == 'parser_checked' and value['conditioning_checks'] is not None
        assert checked['reason'] == 'parser_evidence_invalid'
    else:
        assert value['status'] == 'held'
        assert value['dataset_preparation_checks'] is value['model_pairing_checks'] is value['conditioning_checks'] is None
        assert value['reason'] == {
            'network': 'network_or_process_denied', 'handled_network': 'conditioning_boundary_failed',
            'cache_read': 'external_or_model_read_denied', 'model_read': 'external_or_model_read_denied',
            'crash': 'conditioning_failed',
        }[fault]
    assert b'synthetic private exception marker' not in artifact.read_bytes()
