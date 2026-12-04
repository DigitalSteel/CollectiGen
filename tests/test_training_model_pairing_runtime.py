"""Schema-12 generated model-pairing routing and receipt boundaries.

All packages, receipts and process plans are generated test fixtures.  The
owned child-boundary cases invoke only generated child modules; no test reads
user images, models, tokenizers, caches, or trainer installations.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from core import training_dataset_preparation as preparation
from core import training_model_loading_contract as loading
from core import training_model_pairing_contract as pairing_contract
from core import training_runtime_qualification as runtime
from core import training_dataset_binding as binding
from core.background_jobs import BackgroundJobManager
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_process import TrainingProcessService, TrainingRunJournal
from test_training_preflight import fixture_base
from test_training_runtime_qualification import installation
from training_adapter_fixtures import adapter_package


def _parser_checks():
    return {
        'cases': [
            {'requested_sha256': runtime._sha(runtime._bytes(config)), 'effective_sha256': 'b' * 64}
            for config in runtime.synthetic_configurations()
        ],
        'parser_destinations': 198, 'defaults_sha256': 'c' * 64,
        'unknown_cli_rejected': True,
    }


def pairing_package(tmp_path, *, base=None, captions=(('hero',), ('villain',), ('hero',))):
    result, _, _ = adapter_package(
        tmp_path, count=3, roles=('training', 'training', 'holdout'),
        image_specs=(('RGB', (1024, 1024), 'PNG'),) * 3,
        caption_tags=captions,
        update_config={
            'target_model_version': '1.0', 'base_model_id': base or 'sha256:' + loading.FIXTURE_SHA256['base'],
            'repeats': 3, 'epochs': 1, 'batch_size': 2, 'max_caption_tokens': 75,
            'caption_prefix_policy': 'trigger', 'trigger_term': 'café',
        })
    package = result.verification
    assert package and package.valid
    selection = {
        'root': str(package.destination), 'package_fingerprint': package.package_fingerprint,
        'manifest_sha256': preparation.digest(package.manifest), 'recipe': asdict(SdxlLoraRecipe()),
    }
    return package, selection


def _request(tmp_path):
    package, selection = pairing_package(tmp_path)
    selected = {
        'package': str(tmp_path / 'owned-replica'), 'binding': preparation.binding(selection),
        'summary': preparation.assess_manifest(package.manifest),
        'code_bundle': str(tmp_path / 'pairing-code.zip'),
    }
    return {'schema_version': 12, 'nonce': 'a' * 32, 'dataset_preparation': selected,
            'model_pairing': {'caption_limit': 75}}


def _result_value(request, checks, preparation_checks, pairing_checks):
    return {
        'schema_version': 1, 'nonce': request['nonce'],
        'request_sha256': runtime._sha(runtime._bytes(request)),
        'source_revision': runtime.SOURCE_REVISION, 'status': 'parser_checked',
        'reason': 'generated_model_pairing_only', 'checks': checks,
        'execution_ready': False, 'python_version': '3.11.14',
        'denied_operation': 'none', 'failure_site': '', 'blocked_operations': [],
        'software_roots_checked': True, 'native_observation_sha256': 'd' * 64,
        'dataset_preparation_checks': preparation_checks,
        'model_pairing_checks': pairing_checks,
    }


def _prepared_plan(root, inspection):
    plan = TrainingProcessService().prepare(root, 'run', (sys.executable, '-c', 'pass'),
        inputs=(), preview_fingerprint=inspection.fingerprint)
    plan.destination.mkdir()
    (plan.destination / 'events').mkdir()
    return plan


def _journal(monkeypatch, plan, result, *, native='d' * 64):
    rows = [
        {'details': {'plan': json.loads(runtime._bytes(TrainingProcessService._receipt(plan)))}},
        {'state': result.status, 'details': {'exit_code': result.exit_code, 'tree_stopped': True,
         'input_verification_sha256': ['1' * 64], 'native_observation_sha256': native}},
    ]
    monkeypatch.setattr(TrainingRunJournal, 'read', lambda *a: (rows, result.journal_tip))
    monkeypatch.setattr(runtime, 'verified_receipt_hashes', lambda *a: ['1' * 64])
    monkeypatch.setattr(TrainingProcessService, '_receipt', lambda *a: rows[0]['details']['plan'])


def test_schema12_preflight_plan_binds_replica_pairing_bundle_and_catalog(installation, tmp_path, monkeypatch):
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
            model_pairing={'caption_limit': 75})
        assert inspection.probe_ready and request['schema_version'] == 12
        assert request['model_pairing'] == {'caption_limit': 75}
        assert len(plan.inventories) == 3 and plan.timeout_seconds == 300
        assert Path(request['dataset_preparation']['code_bundle']).read_bytes() == runtime.dataset_preparation_bundle()
        assert Path(request['model_pairing_bundle']).read_bytes() == runtime.model_pairing_bundle()
        assert Path(request['model_pairing_catalog']).read_bytes() == runtime.MODEL_LOADING_CATALOG.read_bytes()
        assert {request['model_pairing_bundle'], request['model_pairing_catalog']} <= {item.path for item in plan.inputs}
        assert plan.inventories[2].root == request['dataset_preparation']['package']
        assert str(package.destination).encode() not in runtime._bytes(request)
        assert str(package.destination).encode() not in runtime._bytes(receipt)
    finally:
        memory.close()
        jobs.shutdown()


@pytest.mark.parametrize('fault', ('success', 'nonce', 'preparation', 'pairing', 'authority', 'extra', 'unbound_native'))
def test_schema12_requires_one_exact_atomic_native_receipt(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checks = _parser_checks()
    preparation_checks = preparation.expected_report(request['dataset_preparation'])
    pairing_checks = pairing_contract.expected_report(request['dataset_preparation'], request['model_pairing'])
    value = _result_value(request, checks, preparation_checks, pairing_checks)
    if fault == 'nonce':
        value['nonce'] = 'b' * 32
    elif fault == 'preparation':
        value['dataset_preparation_checks'] = deepcopy(preparation_checks)
        value['dataset_preparation_checks']['binding']['package_fingerprint'] = '0' * 64
    elif fault == 'pairing':
        value['model_pairing_checks'] = deepcopy(pairing_checks)
        value['model_pairing_checks']['caption_limit'] = 150
    elif fault == 'authority':
        value['model_pairing_checks'] = deepcopy(pairing_checks)
        value['model_pairing_checks']['model_compatibility_verified'] = True
    elif fault == 'extra':
        value['model_pairing_checks'] = {**pairing_checks, 'private': 'generated marker'}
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
                            'model_pairing': pairing_checks}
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
        assert checked['dataset_preparation_checks'] == preparation_checks
        assert checked['model_pairing_checks'] == pairing_checks
        assert not any(checked[key] for key in ('runtime_code_verified', 'execution_ready'))
        return
    assert not observed and checked['status'] == 'held'
    assert checked['dataset_preparation_checks'] is None and checked['model_pairing_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is False


@pytest.mark.parametrize('fault', ('null', 'preparation', 'pairing'))
def test_schema12_exit2_requires_both_nested_receipts_null(installation, tmp_path, monkeypatch, fault):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    value = _result_value(
        request, None,
        None if fault != 'preparation' else preparation.expected_report(request['dataset_preparation']),
        None if fault != 'pairing' else pairing_contract.expected_report(request['dataset_preparation'], request['model_pairing']))
    value.update(status='held', reason='model_pairing_failed', checks=None, native_observation_sha256='')
    result = SimpleNamespace(status='failed', exit_code=2, tree_stopped=True,
                             destination=plan.destination, journal_tip='f' * 64)
    _journal(monkeypatch, plan, result, native='')
    parser_result = plan.destination / 'work' / 'parser-result.json'
    monkeypatch.setattr(runtime, '_read', lambda path, **_: runtime._bytes(value)
                        if Path(path) == parser_result else pytest.fail(path))
    fake_plan = SimpleNamespace(destination=plan.destination, fingerprint=plan.fingerprint,
                                inventories=(True, True, True))
    checked = service.verify_result(inspection, fake_plan, result, request)
    assert checked['dataset_preparation_checks'] is None and checked['model_pairing_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is False
    if fault == 'null':
        assert checked['status'] == 'held' and checked['reason'] == 'model_pairing_failed'
    else:
        assert checked['status'] == 'held' and checked['reason'] == 'parser_evidence_invalid'


@pytest.mark.parametrize('fault, reason', (
    ('original_changed', 'package_changed_after_preparation'),
    ('pairing_invalid', 'model_pairing_held'),
))
def test_pairing_facade_revokes_on_original_change_or_invalid_pairing(tmp_path, monkeypatch, fault, reason):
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
        descriptor, pairing = kwargs['selected_dataset'], kwargs['model_pairing']
        report = {'status': 'parser_checked', 'package_preparation_verified': True,
                  'dataset_preparation_checks': preparation.expected_report(descriptor),
                  'generated_model_pairing_verified': fault != 'pairing_invalid',
                  'model_pairing_checks': pairing_contract.expected_report(descriptor, pairing)}
        if fault == 'pairing_invalid':
            report['model_pairing_checks']['caption_limit'] = 150
        return report, destination
    monkeypatch.setattr(service, 'check', check)
    monkeypatch.setattr(service, 'qualify', qualify)
    report, _ = service.prepare_package(package, SdxlLoraRecipe(), 'unused', 'unused', 'unused',
                                        tmp_path / 'runs', None, generated_model_pairing=True)
    assert report['status'] == 'held' and report['reason'] == reason
    assert report['package_preparation_verified'] is False
    assert report['generated_model_pairing_verified'] is False


def test_pairing_admission_rejects_wrong_generated_base_before_package_check(tmp_path, monkeypatch):
    package, _ = pairing_package(tmp_path, base='sha256:' + '0' * 64)
    service = binding.ContainedDatasetPreparationService()
    monkeypatch.setattr(service, 'check', lambda *a, **k: pytest.fail('Checked an invalid generated pairing base'))
    with pytest.raises(ValueError, match='exact generated base identity'):
        service.prepare_package(package, SdxlLoraRecipe(), 'unused', 'unused', 'unused',
                                tmp_path / 'runs', None, generated_model_pairing=True)


def test_pairing_admission_rejects_unsupported_caption_before_package_check(tmp_path, monkeypatch):
    package, _ = pairing_package(tmp_path, captions=(('hero',), ('unsupported',), ('hero',)))
    service = binding.ContainedDatasetPreparationService()
    monkeypatch.setattr(service, 'check', lambda *a, **k: pytest.fail('Unsupported caption reached preflight'))
    with pytest.raises(ValueError, match='model_pairing_caption_scope_changed'):
        service.prepare_package(package, SdxlLoraRecipe(), 'unused', 'unused', 'unused',
                                tmp_path / 'runs', None, generated_model_pairing=True)


def test_schema12_source_reinspection_revokes_both_authorities(installation, tmp_path, monkeypatch):
    service, source, environment, root, _ = installation
    inspection = service.inspect(source, environment)
    plan = _prepared_plan(root, inspection)
    request = _request(tmp_path)
    checked = {**inspection.summary(), 'status': 'parser_checked',
        'reason': 'generated_model_pairing_only', 'checks': _parser_checks(),
        'dataset_preparation_checks': preparation.expected_report(request['dataset_preparation']),
        'model_pairing_checks': pairing_contract.expected_report(request['dataset_preparation'], request['model_pairing']),
        'package_preparation_verified': True, 'generated_model_pairing_verified': True,
        'execution_ready': False, 'runtime_code_verified': False}
    result = SimpleNamespace(status='exited_unverified', exit_code=0, tree_stopped=True,
        destination=plan.destination, journal_tip='f' * 64)
    monkeypatch.setattr(service, 'verify_result', lambda *a: deepcopy(checked))
    monkeypatch.setattr(service, 'inspect', lambda *a, **k: replace(inspection, blockers=('changed',)))
    held, _ = service.execute_prepared(inspection, plan, request, None,
        process_service=SimpleNamespace(execute=lambda *a, **k: result))
    assert held['status'] == 'held' and held['reason'] == 'runtime_changed'
    assert held['dataset_preparation_checks'] is held['model_pairing_checks'] is None
    assert held['package_preparation_verified'] is held['generated_model_pairing_verified'] is False
    assert held['execution_ready'] is held['runtime_code_verified'] is False


def _pairing_bundle(path, effect):
    source = """def expected_report(dataset_request, pairing_request):
    return {}
def validate_report(value, dataset_request, pairing_request):
    return value
def probe_pairing(model_module, torch, safetensors, model_catalog, tokenizer_class, strategy_class, config_module, entry_module, dataset_module, np, Image, dataset_request, pairing_request, work):
    %s
    return {'dataset_preparation_checks': {}, 'generated_fixture_only': True}
""" % effect.replace('\n', '\n    ')
    with ZipFile(path, 'x', compression=ZIP_DEFLATED) as archive:
        archive.writestr('_collectigen_pairing/__init__.py', b'')
        archive.writestr('_collectigen_pairing/training_model_pairing_contract.py', source)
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
def test_schema12_child_boundary_failures_revoke_both_authorities(installation, tmp_path, monkeypatch, fault):
    """Run only generated child modules; an apparent child success remains unbound."""
    service, source, environment, root, _ = installation
    parser_contract = tmp_path / 'generated_parser_contract.py'
    parser_contract.write_text(runtime.CONTRACT.read_text(encoding='utf-8') +
        '\nPYTHON_VERSIONS = {' + repr(sys.version_info[:2]) + '}\n', encoding='utf-8')
    monkeypatch.setattr(runtime, 'PYTHON_VERSIONS', {sys.version_info[:2]})
    site = environment / 'Lib' / 'site-packages'
    library = source / 'library'
    for name in ('config_util.py', 'dataset.py', 'sdxl_model_util.py'):
        (library / name).write_text('# generated fixture\n', encoding='utf-8')
    (library / 'strategy_sdxl.py').write_text('class SdxlTokenizeStrategy: pass\n', encoding='utf-8')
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
        'schema_version': 12, 'nonce': 'a' * 32, 'source_revision': runtime.SOURCE_REVISION,
        'source': str(source), 'site_packages': str(site), 'contract': str(parser_contract),
        'dataset_preparation': {**selected, 'code_bundle': str(prep_bundle)},
        'model_pairing': {'caption_limit': 75}, 'model_pairing_bundle': str(pairing_bundle),
        'model_pairing_catalog': str(tmp_path / 'generated-catalog.json'),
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
    assert checked['dataset_preparation_checks'] is None and checked['model_pairing_checks'] is None
    assert checked['package_preparation_verified'] is checked['generated_model_pairing_verified'] is False
    artifact = plan.destination / 'work' / 'parser-result.json'
    if fault in {'cancel', 'deadline'}:
        assert (plan.destination / 'work' / 'ready').exists() and not artifact.exists()
        assert result.status == ('cancelled' if fault == 'cancel' else 'failed')
        return
    assert artifact.exists()
    value = json.loads(artifact.read_bytes())
    if fault == 'unbound_success':
        assert value['status'] == 'parser_checked' and value['model_pairing_checks'] is not None
        assert checked['reason'] == 'parser_evidence_invalid'
    else:
        assert value['status'] == 'held'
        assert value['dataset_preparation_checks'] is value['model_pairing_checks'] is None
        assert value['reason'] == {
            'network': 'network_or_process_denied', 'handled_network': 'model_pairing_boundary_failed',
            'cache_read': 'external_or_model_read_denied', 'model_read': 'external_or_model_read_denied',
            'crash': 'model_pairing_failed',
        }[fault]
    assert b'synthetic private exception marker' not in artifact.read_bytes()
