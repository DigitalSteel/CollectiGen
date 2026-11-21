"""Owned development worker: official learned SDXL and generated images only."""
from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys
from types import ModuleType


def run(request):
    package = ModuleType('_collectigen_reference')
    package.__path__ = [request['code']]
    sys.modules[package.__name__] = package
    def owned(name): return importlib.import_module(package.__name__ + '.' + name)
    hooks, execution, process = (owned(name) for name in
        ('training_continuation_hooks', 'training_continuation_execution', 'training_process'))
    reference = owned('training_reference_experiment')
    resolution = request['resolution']
    expected_settings = {**execution.FIXED, 'network_dim': 32, 'network_alpha': 16.0,
        'learning_rate': .0001, 'mixed_precision': 'bf16', 'gradient_checkpointing': True,
        'max_train_steps': 3, 'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    if (request['contract']['settings'] != expected_settings
            or request['contract']['epoch_batches'] != 4
            or request['contract']['dataset_order_sha256'] != reference.dataset_identity(resolution)
            or request['contract']['prerequisite']['selection']['base_id'] != 'sha256:' + reference.BASE_SHA256):
        raise ValueError('reference_request_changed')
    hooks.prepare_environment()
    sys.path[:0] = [request['source'], request['site']]
    work, previous = Path.cwd(), request['previous']
    prior_root = Path(previous['destination']) if previous else None
    prior_name = execution.anchored_checkpoint(**previous, contract=request['contract'])['name'] if previous else None
    probe = runpy.run_path(request['probe'])
    original = (Path(request['source']) / 'train_network.py').read_bytes()
    patched = Path(request['patch']).read_bytes()
    if execution.source_identity(original, request['catalog'], patched) != request['contract']['prepared_source']:
        raise ValueError('reference_prepared_source_changed')
    base = Path(request['resources']) / 'sd_xl_base_1.0.safetensors'
    old_model = prior_root / 'work' / prior_name / 'model.safetensors' if previous else None
    guard = probe['install_guard'](work.parent,
        (request['source'], request['site'], request['code'], request['resources'], sys.base_prefix,
         *((prior_root,) if previous else ())),
        read_files=(Path(__file__).absolute(), Path(request['patch']), Path(request['probe']), base,
            *((old_model,) if previous else ())),
        generated_tensor_files=(work / 'generated-training.safetensors',),
        generated_state_files=tuple(work / f'training-step{i:08d}-state/model.safetensors' for i in range(1, 4)),
        read_only_tensor_files=(base, *((old_model,) if previous else ())),
        profile='local-processing-v1', diagnostic_site_packages=request['site'])
    result = {'status': 'held', 'scope': 'learned-sdxl-generated-data-reference',
        'execution_ready': False, 'quality_measured': False}
    try:
        probe['check_local_connectivity']()
        torch = importlib.import_module('torch')
        hooks.configure_torch(torch)
        np = importlib.import_module('numpy')
        plan = process.TrainingRunJournal(work.parent).read()[0][0]['details']['plan']
        binding = {'run_id': plan['run_id'], 'process_sha256': plan['process_fingerprint'],
            'preview_sha256': plan['preview_fingerprint']}
        runtime = reference.Runtime(work, binding, request['contract'], torch, np,
            resolution=resolution, previous=previous)
        spec = importlib.util.spec_from_file_location('train_network', request['patch'])
        module = importlib.util.module_from_spec(spec)
        module._collectigen_resume = runtime
        sys.modules['train_network'] = module
        spec.loader.exec_module(module)
        guard.clear()
        result.update(reference.run(importlib.import_module('sdxl_train_network'),
            importlib.import_module('library.sdxl_model_util'), importlib.import_module('library.strategy_sdxl'),
            importlib.import_module('transformers'), importlib.import_module('safetensors.torch'),
            importlib.import_module('PIL.Image'), importlib.import_module('toml'),
            request['model_catalog'], runtime, request['resources']))
        probe['check_local_connectivity']()
        if guard:
            raise ValueError('reference_file_boundary')
    except BaseException as exc:
        result.update(status='held', reason='reference_worker_failed',
            error_type=type(exc).__name__, failure_site=probe['failure_site'](exc, request['site']) or guard.failure_site)
        if str(exc).startswith(('reference_', 'continuation_', 'model_loading_')) and len(str(exc)) < 120:
            result['reason'] = str(exc)
    result['denials'] = sorted(guard)
    (work / 'reference-result.json').write_bytes(process._bytes(result))
    return 0 if result['status'] == 'learned_sdxl_reference_passed' else 2


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Use one explicit approved reference request.')
    raise SystemExit(run(json.loads(Path(sys.argv[1]).read_bytes())))
