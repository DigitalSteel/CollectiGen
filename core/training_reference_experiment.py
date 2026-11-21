"""Approved learned SDXL reference qualification with generated training data.

This exercises the production continuation hooks and explicit component loader.
It is a development qualification, not an application launch permission.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

from . import training_continuation_execution as execution
from . import training_loop_contract as loop
from . import training_reference_loading as loading
from .training_continuation_hooks import Runtime as HookRuntime
from .training_process import _bytes, _read
from .training_resume_experiment import CAPTIONS, COLORS, gradient_state
from .training_unet_step_contract import state_hash


BASE_SHA256 = '31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b'
BASE_BYTES = 6938078334
RESOLUTIONS = (512, 1024)


def dataset_identity(resolution):
    if type(resolution) is not int or resolution not in RESOLUTIONS:
        raise ValueError('reference_resolution_unsupported')
    return execution.digest({'profile': 'reference-sdxl-generated-data-v1',
        'resolution': resolution, 'captions': CAPTIONS, 'colors': COLORS,
        'repeats': 1, 'shuffle_caption': False})


def check_tokenizer_binding(report, contract):
    slots = report.get('slots') if type(report) is dict else None
    if (type(slots) is not list or len(slots) != 2
            or any(type(row) is not dict or type(row.get('role')) is not int for row in slots)
            or [row.get('role') for row in slots] != [1, 2]
            or execution.digest({'base': 'sha256:' + BASE_SHA256,
                'tokenizers': [row.get('identity') for row in slots]})
                != contract['prerequisite']['selection']['component_binding_sha256']):
        raise ValueError('reference_tokenizer_binding_changed')


def checked_example(batch, torch, resolution):
    captions = batch['captions']
    if type(captions) is not list or len(captions) != 1 or captions[0] not in CAPTIONS:
        raise ValueError('reference_image_caption_changed')
    index = CAPTIONS.index(captions[0])
    expected = torch.tensor(COLORS[index], dtype=torch.float32).div(255).sub(.5).div(.5)
    expected = expected.reshape(1, 3, 1, 1).expand(1, 3, resolution, resolution)
    if batch['images'].dtype != torch.float32 or not torch.equal(batch['images'].cpu(), expected):
        raise ValueError('reference_image_caption_changed')
    return index


class Runtime(HookRuntime):
    def __init__(self, *args, resolution, **kwargs):
        super().__init__(*args, **kwargs)
        dataset_identity(resolution)
        self.resolution = resolution
        self.models, self.bases = {}, {}
        self.batches, self.fetches, self.saves, self.outputs = [], [], [], []

    def dataloader(self, torch, args, accelerator, dataset, **kwargs):
        owner = self
        class ObservedDataset:
            def __len__(self): return len(dataset)
            def __getattr__(self, name): return getattr(dataset, name)
            def __getitem__(self, index):
                if not owner.ready:
                    raise ValueError('reference_fetch_before_restore')
                batch = dataset[index]
                owner.fetches.append({'epoch': owner.sampler.epoch, 'index': index,
                    'example': checked_example(batch, torch, owner.resolution)})
                return batch
        return super().dataloader(torch, args, accelerator, ObservedDataset(), **kwargs)

    def after_load(self, accelerator, network, optimizer, scheduler):
        super().after_load(accelerator, network, optimizer, scheduler)
        self.bases = {role: state_hash(model.state_dict(), self.torch) for role, model in self.models.items()}
        backward, step = accelerator.backward, optimizer.step
        def observed_backward(*args, **kwargs):
            value = backward(*args, **kwargs)
            self.batches[-1]['gradients'] = gradient_state(accelerator, network, self.torch)
            return value
        def observed_step(*args, **kwargs):
            self.batches[-1]['update_gradients'] = gradient_state(accelerator, network, self.torch)
            return step(*args, **kwargs)
        accelerator.backward, optimizer.step = observed_backward, observed_step

    def save_state(self, args, accelerator, step):
        result = super().save_state(args, accelerator, step)
        self.saves.append(result)
        print(f'learned SDXL reference: retained step {step}', flush=True)
        return result


def run(entry, model_module, strategy_module, transformers, safetensors, image_module,
        toml, catalog, runtime, resources):
    from . import training_reference_tokenizers as tokenizers

    torch, work, resolution = runtime.torch, runtime.work, runtime.resolution
    loop.checked_catalog(catalog)
    device = loop.device_gate(torch)
    torch.cuda.reset_peak_memory_stats(0)
    base = Path(resources) / 'sd_xl_base_1.0.safetensors'
    if base.stat().st_size != BASE_BYTES:
        raise ValueError('reference_base_size_changed')
    args = loop.generated_arguments(entry, image_module, toml, work)
    for key, value in runtime.contract['settings'].items():
        setattr(args, key, value)
    args.save_state = True
    if runtime.previous:
        row = execution.anchored_checkpoint(**runtime.previous, contract=runtime.contract)
        args.resume = str(Path(runtime.previous['destination']) / 'work' / row['name'])
    for index, (caption, color) in enumerate(zip(CAPTIONS, COLORS)):
        image_module.new('RGB', (resolution, resolution), color).save(work / 'generated-images' / f'{index}.png')
        (work / 'generated-images' / f'{index}.txt').write_text(caption, encoding='utf-8')
    dataset = toml.loads(Path(args.dataset_config).read_text(encoding='utf-8'))
    dataset['datasets'][0]['resolution'] = resolution
    Path(args.dataset_config).write_text(toml.dumps(dataset), encoding='utf-8')
    selected, tokenizer_report = tokenizers.load_reference_tokenizers(
        transformers.CLIPTokenizer, transformers.AddedToken, resources)
    check_tokenizer_binding(tokenizer_report, runtime.contract)
    strategy = loop._strategy(strategy_module.SdxlTokenizeStrategy, selected, 75)

    auxiliary = {}
    class ReferenceTrainer(entry.SdxlNetworkTrainer):
        def get_tokenize_strategy(self, args): return strategy

        def load_target_model(self, args, weight_dtype, accelerator):
            print('learned SDXL reference: loading verified official components', flush=True)
            models, evidence = loading.load_reference_models(model_module, torch, safetensors.load,
                base, BASE_SHA256, catalog)
            runtime.models.update(models)
            auxiliary.update(evidence)
            for role, model in runtime.models.items():
                model.to(dtype=torch.float32 if role == 'vae' else torch.bfloat16)
                model.requires_grad_(False)
            runtime.models['unet'].set_use_sdpa(True)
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
                raise ValueError('reference_training_scope_changed')
            runtime.batches.append({'example': checked_example(batch, torch, resolution),
                'before': runtime.current(), 'epoch': runtime.sampler.epoch,
                'accumulator_step': accelerator.step})

        def encode_images_to_latents(self, *args):
            value = super().encode_images_to_latents(*args)
            if list(value.shape) != [1, 4, resolution // 8, resolution // 8] or not torch.isfinite(value).all().item():
                raise ValueError('reference_latents_invalid')
            runtime.batches[-1]['latents'] = state_hash({'latents': value}, torch)
            return value

        def get_noise_pred_and_target(self, *args, **kwargs):
            value = super().get_noise_pred_and_target(*args, **kwargs)
            if any(not torch.isfinite(t).all().item() for t in value[:2]):
                raise ValueError('reference_noise_invalid')
            runtime.batches[-1]['noise'] = state_hash({'prediction': value[0], 'target': value[1], 'timestep': value[2]}, torch)
            return value

        def process_batch(self, *args, **kwargs):
            value = super().process_batch(*args, **kwargs)
            loss = float(value.detach().item())
            if not math.isfinite(loss) or loss <= 0:
                raise ValueError('reference_loss_invalid')
            runtime.batches[-1]['loss'] = loss
            return value

        def _save_model(self, **kwargs):
            # Retain only the final weights; recovery uses the separate full-state saves.
            if kwargs['ckpt_name'] != 'generated-training.safetensors':
                return
            super()._save_model(**kwargs)
            path = work / kwargs['ckpt_name']
            raw = _read(path, limit=512 * 1024**2)
            saved = safetensors.load(raw)
            expected = kwargs['unwrapped_nw'].state_dict()
            if set(saved) != set(expected) or len(saved) != 2166:
                raise ValueError('reference_output_layout_changed')
            for name, tensor in saved.items():
                if (tensor.dtype != torch.float16 or not torch.isfinite(tensor).all().item()
                        or not torch.equal(tensor, expected[name].detach().to(device='cpu', dtype=torch.float16))):
                    raise ValueError('reference_output_readback_failed')
            runtime.outputs.append({'filename': path.name, 'bytes': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest(), 'weights_sha256': state_hash(expected, torch),
                'tensor_specs': {name: {'shape': list(t.shape), 'dtype': 'F16'} for name, t in saved.items()}})

    ReferenceTrainer().train(args)
    if runtime.bases != {role: state_hash(model.state_dict(), torch) for role, model in runtime.models.items()}:
        raise ValueError('reference_base_weights_changed')
    if len(runtime.outputs) != 1:
        raise ValueError('reference_final_output_missing')
    device['peak_allocated_bytes'] = torch.cuda.max_memory_allocated(0)
    return {'status': 'learned_sdxl_reference_passed', 'binding': runtime.binding,
        'base_sha256': BASE_SHA256, 'resolution': resolution, 'tokenizers': tokenizer_report,
        'auxiliary_tensors': auxiliary,
        'batches': runtime.batches, 'fetches': runtime.fetches, 'saves': runtime.saves,
        'outputs': runtime.outputs, 'base_hashes': runtime.bases, 'device': device,
        'saved_states': [row['state'] for row in runtime.journal.read(runtime.sequence - 1, runtime.tip)],
        'final_state': runtime.current(), 'journal_tip': runtime.tip, 'load_calls': runtime.load_calls,
        'contract_sha256': execution.digest(runtime.contract)}
