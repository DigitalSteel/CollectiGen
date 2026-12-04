"""Generated SDXL observations around the real continuation hooks, never app launch."""
from __future__ import annotations

import math
import os
from pathlib import Path
import time

from . import training_loop_contract as loop
from . import training_continuation_execution as execution
from .training_continuation_hooks import Runtime as HookRuntime
from .training_resume_experiment import CAPTIONS, COLORS, gradient_state
from .training_process import _bytes, _write_new
from .training_unet_step_contract import state_hash


def dataset_identity():
    return execution.digest({'profile': 'generated-sdxl-hook-data-v1', 'resolution': 64,
        'captions': CAPTIONS, 'colors': COLORS, 'repeats': 1, 'shuffle_caption': False})


class Runtime(HookRuntime):
    """Observe verified hooks without replacing their save/load behavior."""
    def __init__(self, *args, fault='none', **kwargs):
        super().__init__(*args, **kwargs)
        self.fault = fault
        self.models, self.bases = {}, {}
        self.batches, self.fetches, self.saves, self.weights = [], [], [], []

    def dataloader(self, torch, args, accelerator, dataset, **kwargs):
        owner = self
        class ObservedDataset:
            def __len__(self): return len(dataset)
            def __getattr__(self, name): return getattr(dataset, name)
            def __getitem__(self, index):
                if not owner.ready:
                    raise ValueError('continuation_fetch_before_load_check')
                batch = dataset[index]
                owner.fetches.append({'epoch': owner.sampler.epoch, 'index': index,
                    'example': checked_example(batch, torch)})
                return batch
        return super().dataloader(torch, args, accelerator, ObservedDataset(), **kwargs)

    def after_load(self, accelerator, network, optimizer, scheduler):
        super().after_load(accelerator, network, optimizer, scheduler)
        self.bases = {role: state_hash(model.state_dict(), self.torch) for role, model in self.models.items()}
        original_backward, original_step = accelerator.backward, optimizer.step
        def backward(*args, **kwargs):
            value = original_backward(*args, **kwargs)
            self.batches[-1]['gradients'] = gradient_state(accelerator, network, self.torch)
            return value
        def step(*args, **kwargs):
            self.batches[-1]['update_gradients'] = gradient_state(accelerator, network, self.torch)
            return original_step(*args, **kwargs)
        accelerator.backward, optimizer.step = backward, step

    def save_state(self, args, accelerator, step):
        saved = super().save_state(args, accelerator, step)
        self.saves.append(saved)
        print(f'generated SDXL hooks: retained step {step}', flush=True)
        if step == 1 and self.fault == 'torn_tail':
            _write_new(self.journal.folder / '0001.json', b'{')
            os._exit(19)
        if step == 1 and self.fault == 'cancel':
            _write_new(self.work / 'cancel-ready.json', _bytes({'step': step, 'journal_tip': self.tip}))
            while True: time.sleep(.1)
        return saved


def checked_example(batch, torch):
    captions = batch['captions']
    if type(captions) is not list or len(captions) != 1 or captions[0] not in CAPTIONS:
        raise ValueError('continuation_image_caption_changed')
    index = CAPTIONS.index(captions[0])
    expected = torch.tensor(COLORS[index], dtype=torch.float32).div(255).sub(.5).div(.5)
    expected = expected.reshape(1, 3, 1, 1).expand(1, 3, 64, 64)
    if batch['images'].dtype != torch.float32 or not torch.equal(batch['images'].cpu(), expected):
        raise ValueError('continuation_image_caption_changed')
    return index


def run(entry, model_module, strategy_module, transformers, image_module, toml, catalog, runtime):
    torch, work = runtime.torch, runtime.work
    loop.checked_catalog(catalog)
    loop.resource_gate(work)
    device = loop.device_gate(torch)
    torch.cuda.reset_peak_memory_stats(0)
    args = loop.generated_arguments(entry, image_module, toml, work)
    for key, value in runtime.contract['settings'].items():
        setattr(args, key, value)
    args.save_state = True
    if runtime.previous:
        row = execution.anchored_checkpoint(**runtime.previous, contract=runtime.contract)
        args.resume = str(Path(runtime.previous['destination']) / 'work' / row['name'])
    for index in (2, 3):
        image_module.new('RGB', (64, 64), COLORS[index]).save(work / 'generated-images' / f'{index}.png')
        (work / 'generated-images' / f'{index}.txt').write_text(CAPTIONS[index], encoding='utf-8')
    tokenizers, _ = loop._write_tokenizers(transformers.CLIPTokenizer, work)
    strategy = loop._strategy(strategy_module.SdxlTokenizeStrategy, tokenizers, 75)

    class GeneratedTrainer(entry.SdxlNetworkTrainer):
        def get_tokenize_strategy(self, args): return strategy

        def load_target_model(self, args, weight_dtype, accelerator):
            print('generated SDXL hooks: constructing full components', flush=True)
            runtime.models.update(loop._generated_models(model_module, torch, catalog))
            self.load_stable_diffusion_format, self.logit_scale, self.ckpt_info = True, None, None
            return model_module.MODEL_VERSION_SDXL_BASE_V1_0, [runtime.models['encoder_1'], runtime.models['encoder_2']], runtime.models['vae'], runtime.models['unet']

        def on_step_start(self, args, accelerator, network, text_encoders, unet, batch, weight_dtype, is_train=True):
            super().on_step_start(args, accelerator, network, text_encoders, unet, batch, weight_dtype, is_train)
            loop.require_checkpointing(accelerator.unwrap_model(unet))
            unwrapped = accelerator.unwrap_model(network)
            if (unwrapped.text_encoder_loras or len(unwrapped.unet_loras) != 722
                    or len(list(unwrapped.parameters())) != 1444
                    or any(p.dtype != torch.float32 or not p.requires_grad for p in unwrapped.parameters())
                    or any(p.requires_grad or p.grad is not None for model in runtime.models.values() for p in model.parameters())):
                raise ValueError('continuation_training_scope_changed')
            runtime.batches.append({'example': checked_example(batch, torch), 'before': runtime.current(),
                'epoch': runtime.sampler.epoch, 'accumulator_step': accelerator.step})

        def encode_images_to_latents(self, *args):
            value = super().encode_images_to_latents(*args)
            if list(value.shape) != [1, 4, 8, 8] or not torch.isfinite(value).all().item():
                raise ValueError('continuation_latents_invalid')
            runtime.batches[-1]['latents'] = state_hash({'latents': value}, torch)
            return value

        def get_noise_pred_and_target(self, *args, **kwargs):
            value = super().get_noise_pred_and_target(*args, **kwargs)
            if any(not torch.isfinite(t).all().item() for t in value[:2]):
                raise ValueError('continuation_noise_invalid')
            runtime.batches[-1]['noise'] = state_hash({'prediction': value[0], 'target': value[1], 'timestep': value[2]}, torch)
            return value

        def process_batch(self, *args, **kwargs):
            value = super().process_batch(*args, **kwargs)
            loss = float(value.detach().item())
            if not math.isfinite(loss) or loss <= 0: raise ValueError('continuation_loss_invalid')
            runtime.batches[-1]['loss'] = loss
            return value

        def _save_model(self, **kwargs):
            # Weights-only serialization remains covered by the existing loop gate.
            runtime.weights.append({'step': kwargs['steps'], 'hash': state_hash(kwargs['unwrapped_nw'].state_dict(), torch)})

    GeneratedTrainer().train(args)
    if runtime.bases != {role: state_hash(model.state_dict(), torch) for role, model in runtime.models.items()}:
        raise ValueError('continuation_base_weights_changed')
    device['peak_allocated_bytes'] = torch.cuda.max_memory_allocated(0)
    return {'status': 'generated_sdxl_hooks_passed', 'binding': runtime.binding,
        'batches': runtime.batches, 'fetches': runtime.fetches, 'saves': runtime.saves,
        'weights': runtime.weights, 'base_hashes': runtime.bases, 'device': device,
        'saved_states': [row['state'] for row in runtime.journal.read(runtime.sequence - 1, runtime.tip)],
        'final_state': runtime.current(), 'journal_tip': runtime.tip, 'load_calls': runtime.load_calls,
        'contract_sha256': execution.digest(runtime.contract)}
