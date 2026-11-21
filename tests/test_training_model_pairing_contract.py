"""Validation-only coverage for the generated model-pairing aggregate.

These stdlib tests exercise request/report scope and tamper rejection. They do
not simulate native tensors, model loading, tokenizer behavior, or numeric
pairing; those remain the contained installed-runtime experiment.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from core import training_dataset_preparation as preparation
from core import training_model_pairing_contract as contract


def _dataset_request(limit=75):
    summary = {
        'training_images': 2, 'evaluation_images': 0, 'repeats': 3, 'epochs_planned': 1,
        'epoch_exposures': 6, 'batch_size': 2, 'epoch_batches': 3, 'partial_batches': 0,
        'holds': {}, 'pixel_samples': 6 * 1024 * 1024,
        'pair_counts_sha256': '1' * 64, 'configuration_sha256': '2' * 64,
        'artifact_inventory_sha256': '3' * 64, 'dataset_sha256': '4' * 64,
        'blueprint_sha256': '5' * 64,
    }
    binding = {'profile': preparation.PROFILE, 'package_fingerprint': '6' * 64,
               'manifest_sha256': '7' * 64, 'location_sha256': '8' * 64,
               'recipe_sha256': '9' * 64, 'policy_sha256': 'a' * 64}
    request = {'package': 'C:/generated/package', 'binding': binding, 'summary': summary,
               'code_bundle': 'C:/generated/pairing-code.zip'}
    return request, {'caption_limit': limit}


def test_expected_report_is_path_free_and_binds_dataset_recipe_and_limits():
    dataset, pairing = _dataset_request(150)
    report = contract.expected_report(dataset, pairing)

    assert report == contract.validate_report(deepcopy(report), dataset, pairing)
    assert report['dataset_binding'] == dataset['binding']
    assert report['caption_limit'] == 150
    assert report['paired_token_exposures'] == report['paired_embedding_exposures'] == 12
    assert report['dataset_preparation_checks'] == preparation.expected_report(dataset)
    assert report['generated_model_pairing_verified']
    assert all(report[name] is False for name in (
        'selected_dataset_verified', 'selected_model_weights_loaded',
        'model_compatibility_verified', 'forward_pass_verified',
        'offline_execution_verified', 'execution_ready'))
    raw = contract.tokens.canonical(report)
    assert b'C:/generated' not in raw and 'café'.encode('utf-8') not in raw


def test_logical_admission_and_memory_envelopes_share_only_aggregate_evidence():
    dataset, pairing = _dataset_request()
    logical = {name: dataset[name] for name in ('binding', 'summary')}
    memory = dict(logical, memory={'mapping': 'generated-memory'})
    assert contract.expected_report(logical, pairing) == contract.expected_report(dataset, pairing)
    assert contract.expected_report(memory, pairing) == contract.expected_report(dataset, pairing)
    for request in (logical, memory, dict(dataset, unknown=True)):
        with pytest.raises(ValueError, match='model_pairing_dataset_request_invalid'):
            contract._dataset_request(request, native=True)


@pytest.mark.parametrize('fault', ('shape', 'dtype', 'device'))
def test_token_arrays_require_exact_shape_and_cpu_int64_before_embedding(fault):
    from types import SimpleNamespace
    torch = SimpleNamespace(int64=object())
    tensor = SimpleNamespace(shape=(1, 1, 77), dtype=torch.int64,
                             device=SimpleNamespace(type='cpu'), tolist=lambda: [[[1] * 77]])
    if fault == 'shape': tensor.shape = (1, 77)
    if fault == 'dtype': tensor.dtype = object()
    if fault == 'device': tensor.device.type = 'cuda'
    with pytest.raises(ValueError, match='token_layout_changed'):
        contract._values(tensor, [1, 1, 77], torch, 'token_layout_changed')


@pytest.mark.parametrize('fault', (
    'extra', 'authority', 'limit', 'recipe', 'configuration', 'pairs', 'tokenizer',
    'encoder', 'model', 'dataset_receipt', 'model_receipt', 'count',
))
def test_report_tampering_or_false_authority_is_rejected(fault):
    dataset, pairing = _dataset_request()
    report = contract.expected_report(dataset, pairing)
    if fault == 'extra': report['caption'] = 'café, hero'
    if fault == 'authority': report['model_compatibility_verified'] = True
    if fault == 'limit': report['caption_limit'] = 225
    if fault == 'recipe': report['dataset_binding']['recipe_sha256'] = 'b' * 64
    if fault == 'configuration': report['dataset_fingerprints']['configuration_sha256'] = 'c' * 64
    if fault == 'pairs': report['dataset_fingerprints']['pair_counts_sha256'] = 'd' * 64
    if fault == 'tokenizer': report['generated_tokenizers'][1]['identity'] = report['generated_tokenizers'][0]['identity']
    if fault == 'encoder': report['encoders'][1]['hidden_size'] = 768
    if fault == 'model': report['generated_model']['base_sha256'] = 'e' * 64
    if fault == 'dataset_receipt': report['dataset_preparation_checks']['package_preparation_verified'] = False
    if fault == 'model_receipt': report['model_loading_checks']['generated_model_weights_loaded'] = False
    if fault == 'count': report['paired_embedding_exposures'] -= 1
    with pytest.raises(ValueError, match='model_pairing_report_changed'):
        contract.validate_report(report, dataset, pairing)


@pytest.mark.parametrize('field, value, error', (
    ('caption_limit', True, 'model_pairing_request_invalid'),
    ('caption_limit', 76, 'model_pairing_request_invalid'),
    ('unknown', 75, 'model_pairing_request_invalid'),
))
def test_pairing_request_is_strict(field, value, error):
    dataset, pairing = _dataset_request()
    if field == 'unknown':
        pairing['unknown'] = value
    else:
        pairing[field] = value
    with pytest.raises(ValueError, match=error):
        contract.expected_report(dataset, pairing)


@pytest.mark.parametrize('fault', ('holds', 'binding', 'summary', 'path', 'code_bundle'))
def test_dataset_request_requires_schema11_admission_shape(fault):
    dataset, pairing = _dataset_request()
    if fault == 'holds': dataset['summary']['holds'] = {'crop': 1}
    if fault == 'binding': dataset['binding'].pop('recipe_sha256')
    if fault == 'summary': dataset['summary'].pop('blueprint_sha256')
    if fault == 'path': dataset['package'] = ''
    if fault == 'code_bundle': dataset['code_bundle'] = ''
    with pytest.raises(ValueError, match='model_pairing_dataset_|dataset_admission_held'):
        contract.expected_report(dataset, pairing)


def test_encoder_configuration_rejection_uses_generated_stdlib_standins(monkeypatch):
    dtype = object()
    torch = type('Torch', (), {'float32': dtype})
    monkeypatch.setattr(contract.model_loading, 'checked_catalog', lambda value: value)
    monkeypatch.setattr(contract.model_loading, 'fixture_rows', lambda catalog, role: [
        (key, (), 0, 2, 0.5) for *_, key in contract.ENCODERS
    ])

    class Model:
        def __init__(self, hidden, layers, heads, activation, *, vocab=49408):
            self.config = type('Config', (), {
                'vocab_size': vocab, 'hidden_size': hidden, 'num_hidden_layers': layers,
                'num_attention_heads': heads, 'hidden_act': activation,
                'max_position_embeddings': 77, 'projection_dim': hidden,
            })()
            self.weight = type('Weight', (), {
                'shape': (49408, hidden), 'device': type('Device', (), {'type': 'cpu'})(),
                'dtype': dtype,
            })()

        def get_input_embeddings(self):
            return type('Embeddings', (), {'weight': self.weight})()

    models = {name: Model(hidden, layers, heads, activation)
              for name, _, hidden, layers, heads, activation, _ in contract.ENCODERS}
    assert set(contract._check_model(models, torch, {})) == {1, 2}
    models['encoder_2'].config.vocab_size = 49407
    with pytest.raises(ValueError, match='model_pairing_encoder_configuration_changed'):
        contract._check_model(models, torch, {})


@pytest.mark.parametrize('fault, error', (
    ('base', 'model_pairing_base_identity_changed'),
    ('limit', 'model_pairing_caption_limit_changed'),
    ('caption', 'model_pairing_caption_scope_changed'),
    ('admission', 'dataset_admission_changed'),
))
def test_native_scope_is_rejected_before_tokenizer_or_large_model_creation(tmp_path, monkeypatch, fault, error):
    from test_training_dataset_preparation import package_fixture
    package, selection = package_fixture(tmp_path,
        base_model_id='sha256:' + contract.model_loading.FIXTURE_SHA256['base'], max_caption_tokens=75)
    manifest = deepcopy(package.manifest)
    if fault == 'base': manifest['training_configuration']['target']['base_model_id'] = 'sha256:' + 'b' * 64
    artifacts = {row['path']: row for row in manifest['artifacts']}
    for item in manifest['package_plan']['items']:
        if item['role'] == 'training':
            artifacts[item['caption_path']]['package_caption'] = 'unsupported' if fault == 'caption' else 'café, hero'
    summary = preparation.assess_manifest(manifest)
    if fault == 'admission': summary['configuration_sha256'] = 'a' * 64
    request = {'package': str(package.destination), 'code_bundle': 'unused.zip',
               'binding': preparation.binding(selection), 'summary': summary}
    monkeypatch.setattr(preparation, 'read_manifest', lambda *a: manifest)
    monkeypatch.setattr(contract, '_write_tokenizers', lambda *a: pytest.fail('Out-of-scope inputs reached tokenizer creation'))
    with pytest.raises(ValueError, match=error):
        contract.probe_pairing(*([None] * 11), request,
                               {'caption_limit': 150 if fault == 'limit' else 75}, tmp_path)
