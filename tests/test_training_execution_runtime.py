from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
import json

toml = SimpleNamespace(dumps=json.dumps, loads=json.loads)

from core import training_execution_runtime as runtime
from core.training_configuration import TrainingConfiguration, recommended_training_configuration
from core.training_progress import TrainingProgressWriter, read_progress
from core.training_process import _read, _bytes


def selected(tmp_path):
    config = replace(recommended_training_configuration(target_model_family='SDXL', included_count=1, profile_token_budget=75), target_resolution=512, override_reason='Generated test')
    manifest = {'training_configuration': config.to_dict(), 'package_plan': {'items': [
        {'role': 'training', 'image_path': 'images/training/one.png', 'caption_path': 'images/training/one.txt'}]},
        'artifacts': [{'path': 'images/training/one.png', 'transform': {'output_dimensions': [512, 512]}},
                      {'path': 'images/training/one.txt', 'package_caption': 'generated square'}]}
    settings = {**runtime.execution.FIXED, 'network_dim': 32, 'network_alpha': 16.,
        'learning_rate': .0001, 'mixed_precision': 'bf16', 'gradient_checkpointing': True,
        'max_train_steps': 3, 'gradient_accumulation_steps': 2, 'seed': 123, 'save_every_n_steps': 1}
    contract = {'package': {'path': str(tmp_path / 'package')},
        'resources': {'base': {'path': str(tmp_path / 'approved-base.safetensors')}},
        'recipe': {'configuration': {'output_name': 'selected-output', 'save_precision': 'fp16',
                                     'max_train_epochs': 99, 'save_state': False}},
        'continuation': {'contract': {'settings': settings}, 'previous': None}}
    return manifest, contract


def test_execution_uses_resolved_schedule_and_preserves_package(tmp_path):
    manifest, contract = selected(tmp_path)
    entry = SimpleNamespace(setup_parser=lambda: SimpleNamespace(parse_args=lambda args: SimpleNamespace()))
    work = tmp_path / 'work'
    work.mkdir()
    before = deepcopy((manifest, contract))
    args = runtime.prepare_arguments(entry, work, contract, manifest, toml)
    assert args.max_train_steps == 3 and args.max_train_epochs is None
    assert args.seed == 123 and args.save_state is True and args.resume is None
    assert args.output_name == 'selected-output' and args.no_half_vae and args.sdpa
    assert (manifest, contract) == before
    assert not (tmp_path / 'package').exists()
    dataset = toml.loads(Path(args.dataset_config).read_text(encoding='utf-8'))
    assert dataset['datasets'][0]['subsets'][0]['image_dir'] == str(tmp_path / 'package/images/training')
    assert dataset['datasets'][0]['resolution'] == 512
    with pytest.raises((ValueError, OSError)):
        runtime.prepare_arguments(entry, work, contract, manifest, toml)


def test_resume_uses_only_the_explicit_anchored_checkpoint(tmp_path, monkeypatch):
    manifest, contract = selected(tmp_path)
    previous = {'destination': str(tmp_path / 'earlier'), 'binding': {'run_id': 'a'},
                'anchor_sha256': 'a' * 64, 'sequence': 1, 'name': 'training-step00000002-state',
                'step': 2, 'epoch': 1, 'checkpoint_receipt_sha256': 'b' * 64, 'continuation_receipt_sha256': 'c' * 64}
    contract['continuation']['previous'] = previous
    calls = []
    def checkpoint(**kwargs):
        calls.append(kwargs)
        return {'name': previous['name'], 'step': previous['step'], 'epoch': previous['epoch'],
            'proof': {key: previous[key] for key in ('checkpoint_receipt_sha256', 'continuation_receipt_sha256')}}
    monkeypatch.setattr(runtime.execution, 'anchored_checkpoint', checkpoint)
    entry = SimpleNamespace(setup_parser=lambda: SimpleNamespace(parse_args=lambda args: SimpleNamespace()))
    work = tmp_path / 'work'
    work.mkdir()
    args = runtime.prepare_arguments(entry, work, contract, manifest, toml)
    assert args.resume == str(tmp_path / 'earlier/work/training-step00000002-state')
    expected = {key: previous[key] for key in ('destination', 'binding', 'anchor_sha256', 'sequence')}
    assert calls == [{**expected, 'contract': contract['continuation']['contract']}] * 2


def test_dataset_identity_changes_when_order_or_configuration_changes(tmp_path):
    manifest, contract = selected(tmp_path)
    first = runtime.dataset_identity(contract['package']['path'], manifest)
    manifest['training_configuration'] = replace(TrainingConfiguration.from_dict(manifest['training_configuration']), repeats=2).to_dict()
    assert runtime.dataset_identity(contract['package']['path'], manifest) != first


def finished_runtime(tmp_path):
    owner = runtime.Runtime.__new__(runtime.Runtime)
    owner.work = tmp_path
    owner.binding = {'process_sha256': 'a' * 64, 'preview_sha256': 'b' * 64}
    owner.execution_contract = {'result_binding': {'expected_final_step': 3, 'expected_final_epoch': 2,
        'expected_checkpoint_sequence': 1, 'output_relative_path': 'work/output.safetensors'}}
    owner.output = {'sha256': 'c' * 64, 'bytes': 100}
    owner.last_checkpoint = {'step': 3}
    owner.completed_steps, owner.sequence, owner.tip, owner.loss = 3, 2, 'd' * 64, .1
    owner.sampler = SimpleNamespace(epoch=1)
    owner.progress = TrainingProgressWriter(tmp_path, 'a' * 64, 'b' * 64, 3)
    row = {'name': 'training-step00000003-state', 'step': 3, 'epoch': 2,
        'proof': {'checkpoint_receipt_sha256': 'e' * 64, 'continuation_receipt_sha256': 'f' * 64},
        'state': {'model': '1' * 64, 'optimizer': '2' * 64}}
    owner.journal = SimpleNamespace(read=lambda sequence, tip: [row])
    owner.current = lambda: deepcopy(row['state'])
    return owner, row


def test_final_receipt_is_bound_to_checkpoint_state_and_completed_progress(tmp_path):
    owner, row = finished_runtime(tmp_path)
    result = owner.finish()
    progress, tip = read_progress(tmp_path, 'a' * 64, 'b' * 64)
    assert result['progress_tip'] == tip and progress['state'] == 'completed'
    assert result['checkpoint_sequence'] == 1 and result['model_state_sha256'] == row['state']['model']
    assert _read(tmp_path / 'training-result.json') == _bytes(result)


@pytest.mark.parametrize('fault', ['output', 'checkpoint', 'steps', 'sequence', 'state', 'epoch'])
def test_incomplete_or_changed_training_never_writes_success(tmp_path, fault):
    owner, row = finished_runtime(tmp_path)
    if fault == 'output': owner.output = None
    elif fault == 'checkpoint': owner.last_checkpoint = None
    elif fault == 'steps': owner.completed_steps = 2
    elif fault == 'sequence': owner.sequence = 3
    elif fault == 'state': owner.current = lambda: {'model': '0' * 64}
    elif fault == 'epoch': row['epoch'] = 1
    with pytest.raises(ValueError, match='training_execution_final'):
        owner.finish()
    assert not (tmp_path / 'training-result.json').exists()
    assert not (tmp_path / 'training-progress.json').exists()
