"""Qualify an approved official SDXL base with generated images and real recovery.

No downloads, existing model-folder discovery or application launch promotion.
Each resolution gets fresh owned processes, an uninterrupted baseline and two
explicitly selected checkpoint continuations. Retain every result on failure.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
import stat
import time
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import training_checkpoint as checkpoint
from core import training_continuation as continuation
from core import training_continuation_execution as execution
from core import training_reference_experiment as reference
from core.training_process import ProcessInput, _bytes, _read, _write_new
from core.training_tokenizer_files import TOKENIZER_FILES, files_identity, read_slot
from tools.qualify_training_hooks import generated_contract, stage_patch, final_inspection


STORAGE_BUDGET = 32 * 1024**3
PHASE_RESERVE = 12 * 1024**3


def storage_usage(resources, qualification_root):
    """Count only explicitly selected public resources and generated test roots."""
    from core.training_source_io import _assert_unredirected
    total, count = 0, 0
    roots = [Path(resources).absolute(), Path(qualification_root).absolute()]
    if any(root.is_relative_to(other) for root, other in ((roots[0], roots[1]), (roots[1], roots[0]))):
        raise ValueError('reference_storage_roots_overlap')
    for root in roots:
        _assert_unredirected(root)
        for folder, directories, files in os.walk(root, followlinks=False):
            _assert_unredirected(Path(folder))
            for name in directories:
                _assert_unredirected(Path(folder) / name)
            for name in files:
                path = Path(folder) / name
                _assert_unredirected(path)
                info = path.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError('reference_storage_file_type_changed')
                total += info.st_size
                count += 1
                if count > 200_000:
                    raise ValueError('reference_storage_inventory_bound')
    return total


def write_report(path, value):
    from core.training_source_io import _assert_unredirected, _identity
    from core.training_process import _state
    raw = _bytes(value)
    if len(raw) > 4 * 1024**2:
        raise ValueError('reference_report_size_bound')
    _assert_unredirected(path)
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
        expected = _identity(os.fstat(handle.fileno()))
    if _state(path) != expected or _read(path, limit=4 * 1024**2) != raw:
        raise ValueError('reference_report_readback_failed')


def reference_contract(inspection, template, prepared_source, options):
    generated = generated_contract(inspection, template, prepared_source,
        environment=options.environment, python_base=options.python_base, mode='sdxl')
    selected = generated['prerequisite']['selection']
    selected['base_id'] = 'sha256:' + reference.BASE_SHA256
    selected['component_binding_sha256'] = execution.digest({
        'base': selected['base_id'], 'tokenizers': [files_identity(read_slot(options.resources / name))
            for name in ('tokenizer', 'tokenizer_2')]})
    return execution.resolved_contract(generated['prerequisite'], generated['settings'], 4,
        reference.dataset_identity(options.resolution), prepared_source)


def check_reference(value, plan, contract, start):
    required = {'status', 'scope', 'execution_ready', 'quality_measured', 'binding',
        'base_sha256', 'resolution', 'tokenizers', 'auxiliary_tensors', 'batches', 'fetches',
        'saves', 'outputs', 'base_hashes', 'device', 'saved_states', 'final_state',
        'journal_tip', 'load_calls', 'contract_sha256', 'denials'}
    if (type(value) is not dict or set(value) != required
            or value['status'] != 'learned_sdxl_reference_passed'
            or value['scope'] != 'learned-sdxl-generated-data-reference'
            or value['execution_ready'] is not False or value['quality_measured'] is not False
            or value['binding'] != checkpoint.binding_for(plan)
            or value['base_sha256'] != reference.BASE_SHA256
            or reference.dataset_identity(value['resolution']) != contract['dataset_order_sha256']
            or value['contract_sha256'] != execution.digest(contract)
            or value['denials'] != [] or type(value['load_calls']) is not int
            or value['load_calls'] != int(start > 0)
            or len(value['batches']) != (3 - start) * 2 or len(value['fetches']) != 7 - start * 2
            or len(value['saves']) != 3 - start or len(value['outputs']) != 1):
        raise ValueError('reference_worker_report_changed')
    reference.check_tokenizer_binding(value['tokenizers'], contract)
    rows = execution.CheckpointJournal(plan.destination, checkpoint.binding_for(plan), contract).read(
        2 - start, value['journal_tip'])
    if value['saved_states'] != [row['state'] for row in rows]:
        raise ValueError('reference_saved_states_changed')
    previous = value['batches'][0]['before']
    for row, saved, step in zip(rows, value['saves'], range(start + 1, 4)):
        expected = {key: row[key] for key in ('name', 'step', 'epoch', 'proof')}
        expected['journal_tip'] = execution.digest(row)
        if saved != expected or row['step'] != step:
            raise ValueError('reference_checkpoint_changed')
        continuation.inspect_checkpoint(plan.destination / 'work', row['name'], checkpoint.binding_for(plan),
            contract['prerequisite'], **row['proof'])
        execution.state_hashes(row['state'])
        if any(row['state'][role] == previous[role] for role in ('model', 'optimizer')):
            raise ValueError('reference_optimizer_no_update')
        previous = row['state']
    execution.state_hashes(value['final_state'])
    if any(value['final_state'][role] != previous[role] for role in ('model', 'optimizer', 'optimizer_binding')):
        raise ValueError('reference_final_checkpoint_changed')
    for index, (batch, fetch) in enumerate(zip(value['batches'], value['fetches']), start * 2):
        execution.state_hashes(batch['before'])
        if (batch['example'] != fetch['example'] or batch['epoch'] != index // 4
                or fetch['epoch'] != index // 4 or type(batch['loss']) is not float
                or not math.isfinite(batch['loss']) or batch['loss'] <= 0
                or any(not checkpoint._hash(batch[key]) for key in ('latents', 'noise'))):
            raise ValueError('reference_batch_changed')
        for name in ('gradients', 'update_gradients'):
            gradient = batch[name]
            if (set(gradient) != {'values', 'layout', 'sync', 'present'} or gradient['present'] != 1444
                    or gradient['sync'] is not bool(index % 2)
                    or not checkpoint._hash(gradient['values']) or not checkpoint._hash(gradient['layout'])):
                raise ValueError('reference_gradient_changed')
    output = value['outputs'][0]
    if output['filename'] != 'generated-training.safetensors' or len(output['tensor_specs']) != 2166:
        raise ValueError('reference_output_changed')
    from core.model_resource_registry import inspect_model_resource, _json
    observed = {}
    def header(raw):
        tensors = _json(raw)
        tensors.pop('__metadata__', None)
        observed.update({name: {'shape': row['shape'], 'dtype': row['dtype']} for name, row in tensors.items()})
    inspected = inspect_model_resource(plan.destination / 'work' / output['filename'], header_observer=header)
    if (inspected.resource_id != 'sha256:' + output['sha256'] or inspected.size != output['bytes']
            or observed != output['tensor_specs'] or any(not name.startswith('lora_unet_') or row['dtype'] != 'F16'
                for name, row in observed.items())):
        raise ValueError('reference_output_readback_changed')


def compare(reference_result, resumed, step):
    if (resumed['load_calls'] != 1 or resumed['batches'] != reference_result['batches'][step * 2:]
            or resumed['fetches'] != reference_result['fetches'][step * 2:]
            or resumed['saved_states'] != reference_result['saved_states'][step:]
            or resumed['final_state'] != reference_result['final_state']
            or resumed['base_hashes'] != reference_result['base_hashes']
            or resumed['auxiliary_tensors'] != reference_result['auxiliary_tensors']
            or resumed['tokenizers'] != reference_result['tokenizers']
            or resumed['outputs'][0]['weights_sha256'] != reference_result['outputs'][0]['weights_sha256']
            or resumed['outputs'][0]['tensor_specs'] != reference_result['outputs'][0]['tensor_specs']):
        raise ValueError('reference_resume_comparison_changed')


def qualify(options):
    from core.background_jobs import BackgroundJobManager
    from core.training_preflight import ContainedRuntimeQualificationService
    from core.training_file_inventory import SoftwareInventoryService
    from core.training_verification import verified_receipt_hashes
    from core import training_runtime_qualification as qualification
    from core.training_resume_adapter import patch_source

    root = options.work_root.absolute()
    root.mkdir(exist_ok=False)
    service, jobs = ContainedRuntimeQualificationService(), BackgroundJobManager()
    report = {'schema_version': 1, 'status': 'held', 'scope': 'learned-sdxl-generated-data-reference',
        'resolution': options.resolution, 'phases': {}, 'execution_ready': False, 'quality_measured': False}
    try:
        continuation.check_profile_code()
        if (shutil.disk_usage(root).free < PHASE_RESERVE
                or storage_usage(options.resources, root.parent) + PHASE_RESERVE > STORAGE_BUDGET):
            raise ValueError('reference_storage_held')
        print('learned SDXL reference: verifying installed software', flush=True)
        inspection, template, prepared, receipt = service.preflight(options.source, options.environment, root, jobs,
            profile=options.profile, prepare=True, python_base=options.python_base)
        if template is None or not inspection.probe_ready:
            raise ValueError('reference_runtime_held')
        report['preflight_receipts'] = [execution.digest(receipt)]
        catalog = json.loads(_read(qualification.CATALOG))
        source = Path(prepared['source'])
        original = _read(source / 'train_network.py', limit=1024**2)
        patch = patch_source(original, catalog).encode('utf-8')
        contract = reference_contract(inspection, template, execution.source_identity(original, catalog, patch), options)
        _write_new(root / 'continuation-contract.json', _bytes(contract))
        code = root / 'frozen-code'
        code.mkdir()
        names = tuple(dict.fromkeys((*continuation.CODE_HASHES, *execution.implementation_identity(),
            'training_reference_experiment.py', 'training_reference_loading.py', 'training_reference_tokenizers.py',
            'training_tokenizer_files.py')))
        owned = tuple(ROOT / 'core' / name for name in names)
        originals = tuple(ProcessInput.capture(path) for path in (*owned, Path(__file__),
            ROOT / 'tools/training_reference_worker.py', qualification.PROBE, qualification.CATALOG,
            qualification.MODEL_LOADING_CATALOG))
        for path in owned:
            _write_new(code / path.name, _read(path))
        patch_path = stage_patch(code, patch)
        worker, probe = root / 'worker.py', root / 'probe.py'
        _write_new(worker, _read(ROOT / 'tools/training_reference_worker.py'))
        _write_new(probe, _read(qualification.PROBE))
        inventories = [(item.root, item.manifest_path) for item in template.inventories]
        for name, folder in (('code', code), ('source', source)):
            inventory = SoftwareInventoryService().capture(folder)
            manifest = root / (name + '-inventory.json')
            SoftwareInventoryService.save(inventory, manifest)
            inventories.append((str(folder), str(manifest)))
        resources = (options.resources / 'sd_xl_base_1.0.safetensors',
            *(options.resources / slot / name for slot in ('tokenizer', 'tokenizer_2') for name, _ in TOKENIZER_FILES))
        baseline = prior = None
        for phase, sequence in (('reference', None), ('mid_epoch', 0), ('epoch_boundary', 1)):
            for item in originals:
                if ProcessInput.capture(item.path) != item:
                    raise ValueError('reference_original_code_changed')
            previous, extra = None, []
            if sequence is not None:
                previous = {**deepcopy(prior), 'sequence': sequence}
                row = execution.anchored_checkpoint(**previous, contract=contract)
                old = Path(previous['destination'])
                work = old / 'work'
                extra = [*(work / row['name'] / member for member in checkpoint.FILES),
                    work / (row['name'] + '.collectigen.json'), work / (row['name'] + '.collectigen.save-returned.json'),
                    continuation._companion(work, row['name']), old / 'checkpoint-anchor.json',
                    old / 'checkpoint-events/header.json',
                    *(old / f'checkpoint-events/{i:04d}.json' for i in range(sequence + 1))]
            request = {'code': str(code), 'source': str(source), 'site': inspection.site_packages,
                'patch': str(patch_path), 'probe': str(probe), 'catalog': catalog,
                'model_catalog': json.loads(_read(qualification.MODEL_LOADING_CATALOG, limit=1024**2)),
                'contract': contract, 'previous': previous, 'resolution': options.resolution,
                'resources': str(options.resources.absolute())}
            request_path = root / (phase + '.json')
            _write_new(request_path, _bytes(request))
            plan = service.process.prepare(root, phase,
                (inspection.interpreter, '-I', '-S', '-B', '-X', 'utf8', str(worker), str(request_path)),
                inputs=(worker, request_path, patch_path, probe, *resources, *extra), inventories=tuple(inventories),
                preview_fingerprint=execution.digest(contract), environment_profile='local-processing-v1', timeout_seconds=2400)
            print(f'learned SDXL {options.resolution}px: starting {phase}', flush=True)
            used = storage_usage(options.resources, root.parent)
            if used + PHASE_RESERVE > STORAGE_BUDGET or shutil.disk_usage(root).free < PHASE_RESERVE:
                raise ValueError('reference_storage_held')
            storage = {'budget_bytes': STORAGE_BUDGET, 'before_bytes': used, 'peak_observed_bytes': used}
            report.setdefault('storage', {})[phase] = storage
            last_check = 0.0
            def storage_cancel():
                nonlocal last_check
                if time.monotonic() - last_check < 2:
                    return False
                last_check = time.monotonic()
                try:
                    current = storage_usage(options.resources, root.parent)
                    storage['peak_observed_bytes'] = max(current, storage['peak_observed_bytes'])
                    return current > STORAGE_BUDGET - 2 * 1024**3 or shutil.disk_usage(root).free < 2 * 1024**3
                except (OSError, ValueError):
                    return True
            outcome = service.process.execute(plan, plan.fingerprint, jobs, should_cancel=storage_cancel)
            phase_report = {'process_state': outcome.status, 'tree_stopped': outcome.tree_stopped,
                'exit_code': outcome.exit_code}
            report['phases'][phase] = phase_report
            child = plan.destination / 'work/reference-result.json'
            if child.is_file():
                phase_report['checks'] = json.loads(_read(child, limit=4 * 1024**2))
            if not outcome.tree_stopped or outcome.status != 'exited_unverified' or outcome.exit_code != 0:
                raise ValueError('reference_worker_held')
            phase_report['input_receipts'] = verified_receipt_hashes(plan)
            checked = phase_report['checks']
            check_reference(checked, plan, contract, sequence + 1 if sequence is not None else 0)
            anchor = execution.anchor_stopped(plan, outcome.journal_tip, contract, process_service=service.process)
            phase_report['anchor_sha256'] = anchor
            if baseline is None:
                baseline = checked
                prior = {'destination': str(plan.destination), 'binding': checkpoint.binding_for(plan),
                    'anchor_sha256': anchor}
            else:
                compare(baseline, checked, sequence + 1)
        final = final_inspection(service, options, root, jobs, inspection)
        report['preflight_receipts'].append(execution.digest(final))
        for item in originals:
            if ProcessInput.capture(item.path) != item:
                raise ValueError('reference_original_code_changed')
        report.update(status='learned_sdxl_reference_verified',
            source_sha256={Path(item.path).name: item.sha256 for item in originals})
    except (OSError, ValueError, RuntimeError, InterruptedError, KeyError, TypeError, AttributeError) as exc:
        import traceback
        report['reason'] = str(exc) if str(exc).startswith(('reference_', 'continuation_')) and len(str(exc)) < 120 else 'reference_qualification_held'
        report['failure_sites'] = [{'file': Path(frame.f_code.co_filename).name, 'line': line}
            for frame, line in traceback.walk_tb(exc.__traceback__)]
    finally:
        jobs.shutdown()
    write_report(root / 'result.json', report)
    print(json.dumps({'status': report['status'], 'reason': report.get('reason'), 'phases': list(report['phases'])}))
    return 0 if report['status'] == 'learned_sdxl_reference_verified' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'environment', 'python-base', 'work-root', 'resources'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--resolution', type=int, choices=reference.RESOLUTIONS, required=True)
    parser.add_argument('--profile', default='kohya-uv-45088f04')
    raise SystemExit(qualify(parser.parse_args()))
