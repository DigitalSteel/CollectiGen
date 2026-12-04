"""Generated controller/receipt simulations, not native or learned-model proof."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from core import training_adapter_admission as admission
from core import training_component_profile as profile
from core import training_local_components as components
from core import training_model_layout as layout
from core import training_selected_tokenizers as selected
from core import training_tokenizer_contract as generated
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_process import _bytes, _sha
from test_training_dataset_preparation import package_fixture


def software_identity():
    return {'inspection_sha256': '8' * 64, 'software_inventories': {
        role: {'schema_version': 1, 'inventory_sha256': digit * 64,
               'files': 12, 'directories': 3, 'bytes': 1024, 'scope': 'explicit_software_directory'}
        for role, digit in (('environment', '6'), ('python_base', '7'))}}


def scenario(tmp_path):
    package, _ = package_fixture(tmp_path, max_caption_tokens=225)
    base_id = package.manifest['training_configuration']['target']['base_model_id']
    selection = components.LocalComponentSelection(str(tmp_path / 'private' / 'models.json'), 'a' * 64,
        components.RegisteredModelSelection(base_id, str(tmp_path / 'model-inputs' / 'synthetic-base.safetensors')),
        str(tmp_path / 'tokens' / 'one'), str(tmp_path / 'tokens' / 'two'))
    rows = {'base': components._row('identity_checked', base_id, 100, 1), 'vae': components._row('not_selected'),
        **{f'tokenizer_{role}': components._row('identity_checked', 'clip-files-v1:' + str(role) * 64, 1000, 4)
           for role in (1, 2)}}
    checked = components._report(rows, 'checked', '')
    expected = checked['binding_sha256']
    model_check = layout.layout_report(checked, selection, {'base': {
        'status': 'matched', 'header_sha256': 'b' * 64, 'expected': 2513, 'actual': 2513,
        'missing': 0, 'unexpected': 0, 'shape_mismatch': 0, 'dtype_mismatch': 0}, 'vae': layout.empty_row('not_selected')})
    component_check = profile.profile_report(model_check,
        {f'tokenizer_{role}': {'status': 'matched', **profile.MEASUREMENTS} for role in (1, 2)})
    component_check['preflight_receipt_sha256'] = 'c' * 64
    return package, selection, expected, component_check


def selected_report(binding):
    return {'schema_version': 1, 'kind': 'sdxl_selected_tokenizer_check', 'profile': selected.PROFILE,
        'binding': binding, 'case_set_sha256': selected.digest(generated.cases()),
        'checks': generated.expected_report()['checks'], 'model_compatibility_verified': False,
        'offline_execution_verified': False, 'execution_ready': False}


@pytest.mark.parametrize('fault', ('none', 'package_before', 'profile_before', 'package_after',
    'profile_after', 'runtime', 'legacy_runtime', 'tokenizer_binding', 'runtime_source',
    'runtime_authority', 'runtime_profile', 'connectivity', 'helper_binding',
    'missing_software', 'invalid_inventory', 'changed_code_after'))
def test_admission_joins_exact_phases_and_revokes_stale_or_forged_evidence(tmp_path, monkeypatch, fault):
    package, selection, expected, component = scenario(tmp_path)
    service = admission.ContainedAdapterAdmissionService()
    calls = []
    counts = {'package': 0, 'profile': 0}
    destination = tmp_path / 'result'; destination.mkdir()
    def package_check(value, summary, root, jobs, **options):
        counts['package'] += 1; calls.append('package')
        changed = fault == ('package_before' if counts['package'] == 1 else 'package_after')
        reason = 'package_unavailable_or_changed' if changed else 'admitted'
        return {**admission.dataset.profile_report(admission.dataset.binding(value), None if changed else summary, reason),
                'preflight_receipt_sha256': 'd' * 64}
    def component_check(*args, **kwargs):
        counts['profile'] += 1; calls.append('profile')
        result = deepcopy(component)
        if fault == ('profile_before' if counts['profile'] == 1 else 'profile_after'):
            result['tokenizers']['tokenizer_1'] = profile.empty_row('unsupported_merges')
            result.update(status='held', component_profile_verified=False)
        if fault == 'helper_binding': result['preflight_receipt_sha256'] = ''
        return result
    def qualify(*args, **kwargs):
        calls.append('runtime')
        assert kwargs['native_selected_tokenizers'] is True
        transported = selected.read_selection(kwargs['selected_tokenizers']['memory'])
        assert selected.binding(transported) == kwargs['selected_tokenizers']['binding']
        assert transported['binding_sha256'] == expected
        report = {'status': 'parser_checked', 'selected_tokenizer_behavior_verified': True,
            'software_inventory_verified': True, 'source_revision': admission.SOURCE_REVISION,
            'profile': 'kohya-uv-45088f04', 'runtime_code_verified': False, 'execution_ready': False,
            'selected_tokenizer_checks': selected_report(selected.binding(transported))}
        report.update(software_identity())
        report.update(native_selected_tokenizer_behavior_verified=True, training_started=False,
            environment_profile='local-processing-v1',
            local_processing_checks=components.runtime.native_connectivity_checks(15))
        if fault == 'runtime': report.update(status='held', selected_tokenizer_behavior_verified=False)
        if fault == 'legacy_runtime': report.pop('native_selected_tokenizer_behavior_verified')
        if fault == 'tokenizer_binding': report['selected_tokenizer_checks']['binding']['slots'].reverse()
        if fault == 'runtime_source': report['source_revision'] = '0' * 40
        if fault == 'runtime_authority': report['execution_ready'] = True
        if fault == 'runtime_profile': report['environment_profile'] = 'diagnostic-offline-v1'
        if fault == 'connectivity': report['local_processing_checks']['loopback_after_tokenization'] = 1
        if fault == 'missing_software': report.pop('software_inventories')
        if fault == 'invalid_inventory': report['software_inventories']['environment']['files'] = True
        if fault == 'changed_code_after':
            monkeypatch.setitem(admission.continuation.CODE_HASHES, 'training_checkpoint.py', ['0' * 64])
        return report, destination
    monkeypatch.setattr(service.packages, 'check', package_check)
    monkeypatch.setattr(service.components, 'check_profile', component_check)
    monkeypatch.setattr(service.runtime, 'qualify', qualify)
    args = (package, SdxlLoraRecipe(), selection, expected, tmp_path / 'source', tmp_path / 'environment',
            tmp_path / 'python', tmp_path / 'work', None)
    if fault in {'tokenizer_binding', 'runtime_source', 'runtime_authority', 'runtime_profile', 'connectivity',
                 'helper_binding', 'missing_software', 'invalid_inventory', 'changed_code_after'}:
        with pytest.raises(ValueError): service.admit_selection(*args)
        assert not (destination / 'adapter-admission.json').exists()
        return
    report, result = service.admit_selection(*args)
    assert all(report[name] is False for name in admission.FALSE_FLAGS)
    assert report['binding_sha256'] == _sha(_bytes(report['binding']))
    assert report['schema_version'] == report['binding']['schema_version'] == 3
    assert report['binding']['environment_profile'] == 'local-processing-v1'
    assert report['binding']['runtime_receipt_sha256'] == (_sha(_bytes(report['runtime_check'])) if fault == 'none' else None)
    assert report['binding']['caption_limit'] == 225 and report['binding']['local_vae_override_id'] is None
    assert str(package.destination).encode() not in _bytes(report)
    assert str(selection.registry).encode() not in _bytes(report)
    if fault == 'package_before':
        assert calls == ['package'] and result is None
    elif fault == 'profile_before':
        assert calls == ['package', 'profile'] and result is None
    else:
        assert calls == ['package', 'profile', 'runtime', 'profile', 'package'] and result == destination
        assert (destination / 'adapter-admission.json').read_bytes() == _bytes(report)
    assert report['adapter_component_admission_verified'] is (fault == 'none')
    assert report['continuation_profile_bound'] is (fault == 'none')
    if fault == 'none':
        assert report['binding']['continuation_contract_sha256'] == admission.continuation.digest(report['continuation_contract'])
        assert report['continuation_contract']['runtime']['software_inventories'] == software_identity()['software_inventories']
    else:
        assert report['continuation_contract'] is None and report['binding']['continuation_contract_sha256'] is None
    assert report['status'] == ('prerequisites_checked' if fault == 'none' else 'held')


@pytest.mark.parametrize('fault', ('base', 'family', 'version', 'output', 'caption_limit', 'recipe', 'fingerprint'))
def test_mismatched_package_or_recipe_stops_before_any_selected_file_read(tmp_path, monkeypatch, fault):
    package, selection, expected, _ = scenario(tmp_path)
    package = replace(package, manifest=deepcopy(package.manifest))
    config = package.manifest['training_configuration']
    recipe = SdxlLoraRecipe()
    if fault == 'base': config['target']['base_model_id'] = 'sha256:' + '0' * 64
    if fault == 'family': config['target']['model_family'] = 'other'
    if fault == 'version': config['target']['model_version'] = 'refiner'
    if fault == 'output': config['expected_output']['kind'] = 'full_fine_tune'
    if fault == 'caption_limit': config['captions']['max_tokens'] = 80
    if fault == 'recipe': recipe = replace(recipe, rank=0)
    if fault == 'fingerprint': package = replace(package, package_fingerprint='invalid')
    monkeypatch.setattr(Path, 'open', lambda *a, **k: pytest.fail('No selected read before binding'))
    monkeypatch.setattr(Path, 'stat', lambda *a, **k: pytest.fail('No selected stat before binding'))
    with pytest.raises(ValueError):
        admission.admission_request(package, recipe, selection, expected, 'kohya-uv-45088f04')


def test_every_recipe_and_explicit_vae_choice_changes_admission_binding(tmp_path):
    package, selection, expected, _ = scenario(tmp_path)
    recipe = SdxlLoraRecipe()
    def fingerprint(recipe=recipe, selection=selection):
        return _sha(_bytes(admission.admission_request(package, recipe, selection, expected, 'kohya-uv-45088f04')[2]))
    original = fingerprint()
    for modified in (replace(recipe, rank=64), replace(recipe, alpha=8), replace(recipe, output_precision='bf16'),
                     replace(recipe, gradient_checkpointing=False)):
        assert fingerprint(modified) != original
    override = replace(selection, vae=components.RegisteredModelSelection('sha256:' + '9' * 64, str(tmp_path / 'vae' / 'selected.safetensors')))
    assert fingerprint(selection=override) != original


def test_component_work_cannot_overlap_any_selected_source(tmp_path, monkeypatch):
    package, selection, expected, _ = scenario(tmp_path)
    service = admission.ContainedAdapterAdmissionService()
    monkeypatch.setattr(service.packages, 'check', lambda *a, **k: pytest.fail('No I/O for overlapping control root'))
    for forbidden in (*selection.roots(), package.destination, tmp_path / 'source', tmp_path / 'environment', tmp_path / 'python'):
        with pytest.raises(admission.TrainingProcessError):
            service.admit_selection(package, SdxlLoraRecipe(), selection, expected,
                tmp_path / 'source', tmp_path / 'environment', tmp_path / 'python', forbidden / 'nested', None)


@pytest.mark.parametrize('failure', (InterruptedError, admission.TrainingProcessError))
def test_interrupted_runtime_closes_tokenizer_memory_and_cannot_publish_admission(tmp_path, monkeypatch, failure):
    package, selection, expected, component = scenario(tmp_path)
    service = admission.ContainedAdapterAdmissionService()
    selected_input, summary, _ = admission.admission_request(package, SdxlLoraRecipe(), selection, expected, 'kohya-uv-45088f04')
    package_report = {**admission.dataset.profile_report(admission.dataset.binding(selected_input), summary, 'admitted'),
                      'preflight_receipt_sha256': 'd' * 64}
    monkeypatch.setattr(service.packages, 'check', lambda *a, **k: package_report)
    monkeypatch.setattr(service.components, 'check_profile', lambda *a, **k: component)
    original_memory = selected.SelectionMemory
    retained = []
    def capture_memory(value):
        memory = original_memory(value); retained.append(memory)
        return memory
    def interrupt(*args, **options):
        assert selected.read_selection(options['selected_tokenizers']['memory'])['binding_sha256'] == expected
        raise failure('Synthetic runtime interruption')
    monkeypatch.setattr(selected, 'SelectionMemory', capture_memory)
    monkeypatch.setattr(service.runtime, 'qualify', interrupt)
    with pytest.raises(failure):
        service.admit_selection(package, SdxlLoraRecipe(), selection, expected,
            tmp_path / 'source', tmp_path / 'environment', tmp_path / 'python', tmp_path / 'work', None)
    assert len(retained) == 1 and retained[0].mapping.closed
    assert not (tmp_path / 'work').exists()
