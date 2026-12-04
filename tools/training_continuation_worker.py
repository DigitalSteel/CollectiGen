"""Standalone generated CPU/SDXL hook control; never accepts user images or weights."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import random
import runpy
import sys
import time
from types import ModuleType, SimpleNamespace


def run(request):
    package = ModuleType('_collectigen_hooks')
    package.__path__ = [request['code']]
    sys.modules[package.__name__] = package
    hooks = importlib.import_module(package.__name__ + '.training_continuation_hooks')
    execution = importlib.import_module(package.__name__ + '.training_continuation_execution')
    process = importlib.import_module(package.__name__ + '.training_process')
    mode = request.get('mode', 'cpu')
    if mode not in ('cpu', 'sdxl'):
        raise ValueError('continuation_generated_mode_invalid')
    sdxl = importlib.import_module(package.__name__ + '.training_sdxl_hook_experiment') if mode == 'sdxl' else None
    expected_settings = {**execution.FIXED, 'network_dim': 32, 'network_alpha': 16.0, 'learning_rate': .001,
        'mixed_precision': 'no', 'gradient_checkpointing': True, 'max_train_steps': 3,
        'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    if sdxl:
        expected_settings.update(mixed_precision='bf16', learning_rate=.0001)
    order = sdxl.dataset_identity() if sdxl else execution.digest(['generated-order', 0, 1, 2, 3])
    if (process._bytes(request['contract']['settings']) != process._bytes(expected_settings)
            or request['contract']['epoch_batches'] != 4
            or request['contract']['dataset_order_sha256'] != order
            or request['fault'] not in ('none', 'torn_tail', 'cancel')):
        raise ValueError('continuation_generated_fixture_changed')
    hooks.prepare_environment()
    if not sdxl:
        os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    sys.path[:0] = [request['source'], request['site']]
    work = Path.cwd()
    previous = request['previous']
    previous_root = Path(previous['destination']) if previous else None
    previous_name = None
    if previous:
        previous_name = execution.anchored_checkpoint(**previous, contract=request['contract'])['name']
    probe = runpy.run_path(request['probe'])
    original = (Path(request['source']) / 'train_network.py').read_bytes()
    patched = Path(request['patch']).read_bytes()
    if execution.source_identity(original, request['catalog'], patched) != request['contract']['prepared_source']:
        raise ValueError('continuation_prepared_source_changed')
    guard = probe['install_guard'](work.parent,
        (request['source'], request['site'], request['code'], sys.base_prefix, *((previous_root,) if previous else ())),
        read_files=(Path(__file__).absolute(), Path(request['patch']), Path(request['probe']),
            *((previous_root / 'work' / previous_name / 'model.safetensors',) if previous else ())),
        generated_state_files=tuple(work / f'training-step{i:08d}-state/model.safetensors' for i in range(1, 4)),
        read_only_tensor_files=(previous_root / 'work' / previous_name / 'model.safetensors',) if previous else (),
        profile='local-processing-v1', diagnostic_site_packages=request['site'])
    result = {'status': 'held', 'scope': 'generated-' + mode + '-hook-control', 'execution_ready': False,
        'selected_recipe_resume_verified': False, 'generated_sdxl_hooks_verified': False}
    try:
        probe['check_local_connectivity']()
        torch = importlib.import_module('torch')
        hooks.configure_torch(torch)
        np = importlib.import_module('numpy')
        plan = process.TrainingRunJournal(work.parent).read()[0][0]['details']['plan']
        binding = {'run_id': plan['run_id'], 'process_sha256': plan['process_fingerprint'], 'preview_sha256': plan['preview_fingerprint']}
        runtime_type = sdxl.Runtime if sdxl else hooks.Runtime
        runtime = runtime_type(work, binding, request['contract'], torch, np, previous=previous,
            **({'fault': request['fault']} if sdxl else {}))
        # Execute the exact staged patch, already compared with the original and catalog.
        spec = importlib.util.spec_from_file_location('train_network', request['patch'])
        module = importlib.util.module_from_spec(spec)
        module._collectigen_resume = runtime
        sys.modules['train_network'] = module
        spec.loader.exec_module(module)
        guard.clear()
        if sdxl:
            result.update(sdxl.run(importlib.import_module('sdxl_train_network'),
                importlib.import_module('library.sdxl_model_util'), importlib.import_module('library.strategy_sdxl'),
                importlib.import_module('transformers'), importlib.import_module('PIL.Image'),
                importlib.import_module('toml'), request['model_catalog'], runtime))
        else:
            result.update(run_cpu(request, torch, np, runtime, module, guard, work, previous_root, previous_name, execution, process))
        probe['check_local_connectivity']()
        if guard:
            raise ValueError('continuation_file_boundary')
    except BaseException as exc:
        result.update(status='held', reason='continuation_worker_failed', failure_site=probe['failure_site'](exc, request['site']) or guard.failure_site)
        if str(exc).startswith('continuation_') and len(str(exc)) < 120:
            result['reason'] = str(exc)
    result['denials'] = sorted(guard)
    (work / 'hook-result.json').write_bytes(process._bytes(result))
    return 0 if result['status'] == 'generated_' + mode + '_hooks_passed' else 2


def run_cpu(request, torch, np, runtime, module, guard, work, previous_root, previous_name, execution, process):
    previous = request['previous']
    args = SimpleNamespace(**request['contract']['settings'], save_state=True,
        resume=str(previous_root / 'work' / previous_name) if previous else None, resume_from_huggingface=False,
        console_log_file=None, console_log_level='INFO')
    importlib.import_module('library.utils').setup_logging(args, reset=True)
    random.seed(42); np.random.seed(42); torch.manual_seed(42)
    accelerator = importlib.import_module('accelerate').Accelerator(cpu=True, mixed_precision='no', gradient_accumulation_steps=2)
    fetches = []
    class Dataset(torch.utils.data.Dataset):
        def __init__(self): self.values, self.epoch = list(range(4)), 0
        def __len__(self): return 4
        def set_current_epoch(self, epoch):
            while self.epoch < epoch:
                self.epoch += 1; random.seed(42 + self.epoch); random.shuffle(self.values)
        def __getitem__(self, index):
            fetches.append({'epoch': self.epoch - 1, 'index': index, 'example': self.values[index]})
            return self.values[index]
    loader = runtime.dataloader(torch, args, accelerator, Dataset(), batch_size=1,
        shuffle=True, num_workers=0, persistent_workers=False)
    model = torch.nn.Linear(4, 2)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=0)
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda _: 1.)
    model, optimizer, loader, scheduler = accelerator.prepare(model, optimizer, loader, scheduler)
    step = execution.anchored_checkpoint(**previous, contract=request['contract'])['step'] if previous else 0
    epoch_start, skip, _ = runtime.position(step, 4, 2, 3)
    def save_position(models, weights, folder):
        (Path(folder) / 'train_state.json').write_bytes(process._bytes({'current_step': step, 'current_epoch': epoch + 1}))
    accelerator.register_save_state_pre_hook(save_position)
    # The same pinned helper used by train_network invokes the registered pre-hook.
    guard.clear()
    module.args_util.resume_from_local_or_hf_if_specified(accelerator, args)
    runtime.after_load(accelerator, model, optimizer, scheduler)
    batches, saves = [], []
    for epoch in range(epoch_start, 2):
        runtime.begin_epoch(epoch, skip if epoch == epoch_start else 0)
        for example in loader:
            with accelerator.accumulate(model):
                row = {'example': int(example.item()), 'epoch': epoch, 'before': runtime.current()}
                x = torch.randn(2, 4) * random.random() + float(np.random.random()) + example.item()
                loss = model(x).square().mean()
                row.update(input_sha256=hashlib.sha256(x.detach().numpy().tobytes()).hexdigest(), loss=float(loss.detach().item()))
                batches.append(row)
                accelerator.backward(loss); optimizer.step(); scheduler.step(); optimizer.zero_grad(set_to_none=True)
            if accelerator.sync_gradients:
                step += 1
                saved = runtime.save_state(args, accelerator, step)
                saves.append(saved)
                if step == 1 and request['fault'] == 'torn_tail':
                    (runtime.journal.folder / '0001.json').write_bytes(b'{')
                    os._exit(19)
                if step == 1 and request['fault'] == 'cancel':
                    process._write_new(work / 'cancel-ready.json', process._bytes({'step': step, 'journal_tip': runtime.tip}))
                    while True: time.sleep(.1)
            if step == 3: break
    return dict(status='generated_cpu_hooks_passed', binding=runtime.binding, batches=batches, fetches=fetches,
        saves=saves, final_state=runtime.current(), journal_tip=runtime.tip, load_calls=runtime.load_calls,
        contract_sha256=execution.digest(request['contract']))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Use only an explicit generated request.')
    raise SystemExit(run(json.loads(Path(sys.argv[1]).read_bytes())))
