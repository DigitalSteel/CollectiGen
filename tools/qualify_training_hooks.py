"""Fresh-process generated CPU or SDXL save/resume hooks, failure and cancellation."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import training_checkpoint as checkpoint
from core import training_continuation as continuation
from core import training_continuation_execution as execution
from core.training_process import ProcessInput, _bytes, _read, _write_new


def cancellation_ready(destination):
    """Cancel only after the generated writer has returned from a verified save."""
    try:
        raw = _read(Path(destination) / 'work/cancel-ready.json', limit=256)
        value = json.loads(raw)
        if (type(value) is not dict or set(value) != {'step', 'journal_tip'} or _bytes(value) != raw
                or type(value['step']) is not int or value['step'] != 1 or not checkpoint._hash(value['journal_tip'])):
            return False
        entry = _read(Path(destination) / 'checkpoint-events/0000.json', limit=8192)
        return hashlib.sha256(entry).hexdigest() == value['journal_tip']
    except (OSError, ValueError, RuntimeError):
        return False


def cancelled_receipts(plan):
    """A stopped writer has two launch receipts; no after-exit claim is made."""
    hashes, nonces = [], set()
    for phase in ('before-create', 'before-resume'):
        raw = _read(plan.destination / ('verification-' + phase + '.json'), limit=4096)
        value = json.loads(raw)
        if (type(value) is not dict or set(value) != {'schema_version', 'nonce', 'phase', 'process_fingerprint', 'request_sha256', 'status'}
                or type(value['schema_version']) is not int or value['schema_version'] != 1
                or value['phase'] != phase or value['process_fingerprint'] != plan.fingerprint
                or value['status'] != 'verified' or _bytes(value) != raw
                or type(value['nonce']) is not str or len(value['nonce']) != 32
                or any(c not in '0123456789abcdef' for c in value['nonce']) or value['nonce'] in nonces):
            raise ValueError('continuation_cancel_receipts_changed')
        expected = {'schema_version': 1, 'nonce': value['nonce'], 'phase': phase,
            'process_fingerprint': plan.fingerprint, 'inputs': [asdict(item) for item in plan.inputs],
            'inventories': [asdict(item) for item in plan.inventories]}
        if value['request_sha256'] != execution.digest(expected):
            raise ValueError('continuation_cancel_receipts_changed')
        nonces.add(value['nonce']); hashes.append(hashlib.sha256(raw).hexdigest())
    return hashes


def check_worker(checked, plan, contract, start, *, mode='cpu'):
    if mode not in ('cpu', 'sdxl') or type(start) is not int or start not in (0, 1, 2):
        raise ValueError('continuation_worker_report_changed')
    extra = {'weights', 'base_hashes', 'device', 'saved_states'} if mode == 'sdxl' else set()
    if (type(checked) is not dict or set(checked) != {'status', 'scope', 'execution_ready', 'selected_recipe_resume_verified',
            'generated_sdxl_hooks_verified', 'binding', 'batches', 'fetches', 'saves', 'final_state', 'journal_tip',
            'load_calls', 'contract_sha256', 'denials'} | extra
            or checked['status'] != 'generated_' + mode + '_hooks_passed' or checked['scope'] != 'generated-' + mode + '-hook-control'
            or any(checked[key] is not False for key in ('execution_ready', 'selected_recipe_resume_verified', 'generated_sdxl_hooks_verified'))
            or checked['binding'] != checkpoint.binding_for(plan) or checked['contract_sha256'] != execution.digest(contract)
            or type(checked['load_calls']) is not int or checked['load_calls'] != int(start > 0)
            or checked['denials'] != [] or type(checked['saves']) is not list or len(checked['saves']) != 3 - start
            or type(checked['batches']) is not list or len(checked['batches']) != (3 - start) * 2
            or type(checked['fetches']) is not list or not (3 - start) * 2 <= len(checked['fetches']) <= (3 - start) * 2 + 1):
        raise ValueError('continuation_worker_report_changed')
    execution.state_hashes(checked['final_state'])
    journal = execution.CheckpointJournal(plan.destination, checkpoint.binding_for(plan), contract)
    rows = journal.read(len(checked['saves']) - 1, checked['journal_tip'])
    for index, (saved, row) in enumerate(zip(checked['saves'], rows), start + 1):
        expected = {key: row[key] for key in ('name', 'step', 'epoch', 'proof')}
        expected['journal_tip'] = execution.digest(row)
        if saved != expected or row['step'] != index:
            raise ValueError('continuation_worker_checkpoint_changed')
        continuation.inspect_checkpoint(plan.destination / 'work', row['name'], checkpoint.binding_for(plan),
            contract['prerequisite'], **row['proof'])
    batch_fields = {'input_sha256'} if mode == 'cpu' else {'noise', 'latents', 'accumulator_step', 'gradients', 'update_gradients'}
    for row in checked['batches']:
        if (type(row) is not dict or set(row) != {'example', 'epoch', 'before', 'loss'} | batch_fields
                or type(row['example']) is not int or not 0 <= row['example'] < 4
                or type(row['epoch']) is not int or not 0 <= row['epoch'] < 2
                or any(not checkpoint._hash(row[key]) for key in (('input_sha256',) if mode == 'cpu' else ('noise', 'latents')))
                or type(row['loss']) is not float):
            raise ValueError('continuation_worker_batch_changed')
        import math
        if not math.isfinite(row['loss']): raise ValueError('continuation_worker_loss_invalid')
        execution.state_hashes(row['before'])
    for row in checked['fetches']:
        if (type(row) is not dict or set(row) != {'epoch', 'index', 'example'}
                or any(type(value) is not int for value in row.values())
                or not 0 <= row['epoch'] < 2 or not 0 <= row['index'] < 4 or not 0 <= row['example'] < 4):
            raise ValueError('continuation_worker_fetch_changed')
    if mode == 'sdxl':
        check_sdxl(checked, rows, start)


def check_sdxl(value, journal_rows, start):
    """Require real GPU updates and exact saved-state observations, not no-op parity."""
    from core.training_loop_contract import ROLES
    try:
        bases = value['base_hashes']
        if type(bases) is not dict or set(bases) != set(ROLES) or not all(checkpoint._hash(v) for v in bases.values()):
            raise ValueError
        device = value['device']
        if (type(device) is not dict or set(device) != {'index', 'capability', 'total_bytes', 'free_before_bytes', 'peak_allocated_bytes'}
                or any(type(device[k]) is not int for k in ('index', 'total_bytes', 'free_before_bytes', 'peak_allocated_bytes'))
                or device['index'] != 0 or not 8 * 1024**3 <= device['free_before_bytes'] <= device['total_bytes'] <= 1024**4
                or not 0 < device['peak_allocated_bytes'] <= device['total_bytes']
                or type(device['capability']) is not list or len(device['capability']) != 2
                or any(type(n) is not int or not 0 <= n <= 99 for n in device['capability'])):
            raise ValueError
        if (type(value['saved_states']) is not list or value['saved_states'] != [row['state'] for row in journal_rows]
                or len(value['fetches']) != 7 - start * 2):
            raise ValueError
        for index, (batch, fetch) in enumerate(zip(value['batches'], value['fetches']), start * 2):
            if (batch['loss'] <= 0 or batch['epoch'] != index // 4 or fetch['epoch'] != index // 4
                    or batch['example'] != fetch['example'] or type(batch['accumulator_step']) is not int
                    or batch['accumulator_step'] != (index + 1) % 4):
                raise ValueError
            for role in ('gradients', 'update_gradients'):
                gradient = batch[role]
                if (type(gradient) is not dict or set(gradient) != {'values', 'layout', 'sync', 'present'}
                        or not checkpoint._hash(gradient['values']) or not checkpoint._hash(gradient['layout'])
                        or type(gradient['present']) is not int or gradient['present'] != 1444
                        or gradient['sync'] is not bool(index % 2)):
                    raise ValueError
        if value['fetches'][-1]['epoch'] != 1:
            raise ValueError
        previous = value['batches'][0]['before']
        for offset, saved in enumerate(value['saved_states']):
            first, second = value['batches'][offset * 2:offset * 2 + 2]
            for role in ('model', 'optimizer', 'optimizer_binding'):
                if first['before'][role] != previous[role] or second['before'][role] != previous[role]:
                    raise ValueError
            if (any(saved[role] == first['before'][role] for role in ('model', 'optimizer'))
                    or saved['optimizer_binding'] != previous['optimizer_binding']):
                raise ValueError
            previous = saved
        if any(value['final_state'][role] != previous[role] for role in ('model', 'optimizer', 'optimizer_binding')):
            raise ValueError
        steps = list(range(start + 1, 4)) + [3]
        if (type(value['weights']) is not list or len(value['weights']) != len(steps)
                or any(type(row) is not dict or set(row) != {'step', 'hash'} or type(row['step']) is not int
                    or row['step'] != step or not checkpoint._hash(row['hash']) for row, step in zip(value['weights'], steps))):
            raise ValueError
    except (KeyError, TypeError, ValueError, IndexError):
        raise ValueError('continuation_sdxl_evidence_changed') from None


def generated_contract(inspection, template, prepared_source, *, environment, python_base, mode="cpu"):
    """Explicit synthetic binding fixture, not selected/native admission proof."""
    from core.training_file_inventory import SoftwareInventoryService
    from core.training_runtime_contract import ADAPTER_ID, ADAPTER_VERSION
    from core.training_dataset_preparation import PROFILE as PACKAGE_PROFILE
    if (len(template.inventories) != 2 or Path(template.inventories[0].root) != Path(environment).absolute()
            or Path(template.inventories[1].root) != Path(python_base).absolute()):
        raise ValueError('continuation_software_roles_changed')
    inventories = {role: SoftwareInventoryService.load(item.root, item.manifest_path).summary()
        for role, item in zip(('environment', 'python_base'), template.inventories)}
    selected = {'adapter_id': ADAPTER_ID, 'adapter_version': ADAPTER_VERSION,
        'source_revision': continuation.REVISION, 'runtime_profile': inspection.profile,
        'package': {'profile': PACKAGE_PROFILE, **{key: execution.digest(['generated', key]) for key in
            ('package_fingerprint', 'manifest_sha256', 'location_sha256', 'recipe_sha256', 'policy_sha256')}},
        **{key: execution.digest(['generated', key]) for key in ('configuration_sha256', 'component_binding_sha256', 'registry_revision')},
        'base_id': 'sha256:' + execution.digest(['generated-base']), 'local_vae_override_id': None, 'caption_limit': 75}
    prerequisite = {'schema_version': 1, 'profile': continuation.PROFILE, 'continuation_profile': continuation.profile_contract(),
        'selection': selected, 'runtime': {'inspection_sha256': inspection.fingerprint,
            'software_inventories': inventories, 'environment_profile': 'local-processing-v1'}}
    settings = {**deepcopy(execution.FIXED), 'network_dim': 32, 'network_alpha': 16.0, 'learning_rate': .001,
        'mixed_precision': 'no', 'gradient_checkpointing': True, 'max_train_steps': 3,
        'gradient_accumulation_steps': 2, 'seed': 42, 'save_every_n_steps': 1}
    order = execution.digest(['generated-order', 0, 1, 2, 3])
    if mode == 'sdxl':
        from core.training_sdxl_hook_experiment import dataset_identity
        settings.update(mixed_precision='bf16', learning_rate=.0001)
        order = dataset_identity()
    elif mode != 'cpu':
        raise ValueError('continuation_generated_mode_invalid')
    return execution.resolved_contract(prerequisite, settings, 4, order, prepared_source)


def compare(reference, resumed, step, *, mode='cpu'):
    if (type(step) is not int or step not in (1, 2) or mode not in ('cpu', 'sdxl')
            or resumed['status'] != 'generated_' + mode + '_hooks_passed' or resumed['load_calls'] != 1
            or resumed['batches'] != reference['batches'][step * 2:]
            or resumed['fetches'] != reference['fetches'][step * 2:]
            or resumed['final_state'] != reference['final_state']):
        raise ValueError('continuation_' + mode + '_comparison_changed')
    if mode == 'sdxl' and (resumed['base_hashes'] != reference['base_hashes']
            or resumed['saved_states'] != reference['saved_states'][step:]
            or resumed['weights'] != [row for row in reference['weights'] if row['step'] > step]):
        raise ValueError('continuation_sdxl_comparison_changed')


def final_inspection(service, options, root, jobs, inspection):
    # A non-preparing reinspection accepts source/environment only. The prior
    # process receipts already bind the full environment and Python inventory.
    final, _, _, receipt = service.preflight(options.source, options.environment, root, jobs, profile=options.profile)
    if final != inspection:
        raise ValueError('continuation_runtime_changed')
    return receipt


def stage_patch(code, patch):
    # The trainer appends its own directory to sys.path before importing the
    # LoRA namespace. Keep that directory inside the complete code inventory
    # and the worker's existing read scope; do not broaden directory access.
    path = Path(code) / 'patched_train_network.py'
    _write_new(path, patch)
    return path


def qualify(options):
    from core.background_jobs import BackgroundJobManager
    from core.training_preflight import ContainedRuntimeQualificationService
    from core.training_file_inventory import SoftwareInventoryService
    from core.training_verification import verified_receipt_hashes
    from core import training_runtime_qualification as qualification
    from core.training_resume_adapter import patch_source
    mode = getattr(options, 'mode', 'cpu')
    if mode not in ('cpu', 'sdxl'): raise ValueError('continuation_generated_mode_invalid')
    root = options.work_root.absolute(); root.mkdir(exist_ok=False)
    service, jobs = ContainedRuntimeQualificationService(), BackgroundJobManager()
    report = {'schema_version': 1, 'status': 'held', 'scope': 'generated-' + mode + '-hook-control', 'phases': {},
        'execution_ready': False, 'selected_recipe_resume_verified': False, 'generated_sdxl_hooks_verified': False}
    try:
        continuation.check_profile_code()
        inspection, template, prepared, receipt = service.preflight(options.source, options.environment, root, jobs,
            profile=options.profile, prepare=True, python_base=options.python_base)
        if template is None or not inspection.probe_ready: raise ValueError('continuation_runtime_held')
        report['preflight_receipts'] = [execution.digest(receipt)]
        catalog = json.loads(_read(qualification.CATALOG))
        source = Path(prepared['source'])
        original = _read(source / 'train_network.py', limit=1024**2)
        patch = patch_source(original, catalog).encode('utf-8')
        source_evidence = execution.source_identity(original, catalog, patch)
        contract = generated_contract(inspection, template, source_evidence,
            environment=options.environment, python_base=options.python_base, mode=mode)
        code = root / 'frozen-code'; code.mkdir()
        owned_names = tuple(dict.fromkeys((*continuation.CODE_HASHES, *execution.implementation_identity(),
            *(('training_sdxl_hook_experiment.py',) if mode == 'sdxl' else ()))))
        owned_paths = tuple(ROOT / 'core' / name for name in owned_names)
        original_inputs = tuple(ProcessInput.capture(path) for path in (*owned_paths, Path(__file__),
            ROOT / 'tools/training_continuation_worker.py', qualification.PROBE, qualification.CATALOG,
            *((qualification.MODEL_LOADING_CATALOG,) if mode == 'sdxl' else ())))
        for path in owned_paths: _write_new(code / path.name, _read(path))
        patch_path = stage_patch(code, patch)
        worker, probe = root / 'worker.py', root / 'probe.py'
        _write_new(worker, _read(ROOT / 'tools/training_continuation_worker.py'))
        _write_new(probe, _read(qualification.PROBE))
        inventories = [(item.root, item.manifest_path) for item in template.inventories]
        for name, folder in (('code', code), ('source', source)):
            inventory = SoftwareInventoryService().capture(folder)
            manifest = root / (name + '-inventory.json'); SoftwareInventoryService.save(inventory, manifest)
            inventories.append((str(folder), str(manifest)))
        reference = previous_reference = previous_fault = previous_cancel = None
        phases = (('reference', None, 'none'), ('mid_epoch', 0, 'none'), ('epoch_boundary', 1, 'none'),
            ('torn_writer', None, 'torn_tail'), ('recover_torn_writer', 'fault', 'none'),
            ('cancelled_writer', None, 'cancel'), ('recover_cancelled_writer', 'cancel', 'none'))
        for phase, selection, fault in phases:
            for item in original_inputs:
                if ProcessInput.capture(item.path) != item: raise ValueError('continuation_original_code_changed')
            previous = None
            if selection is not None:
                previous = deepcopy(previous_fault if selection == 'fault' else previous_cancel if selection == 'cancel' else previous_reference)
                previous['sequence'] = selection if type(selection) is int else 0
            print('generated ' + mode + ' hooks: starting ' + phase, flush=True)
            request = {'mode': mode, 'code': str(code), 'source': str(source), 'site': inspection.site_packages,
                'patch': str(patch_path), 'probe': str(probe), 'catalog': catalog,
                'contract': contract, 'previous': previous, 'fault': fault}
            if mode == 'sdxl':
                request['model_catalog'] = json.loads(_read(qualification.MODEL_LOADING_CATALOG, limit=1024**2))
            extra = []
            if previous:
                row = execution.anchored_checkpoint(**previous, contract=contract)
                old = Path(previous['destination']); work = old / 'work'
                extra = [*(work / row['name'] / member for member in checkpoint.FILES),
                    work / (row['name'] + '.collectigen.json'), work / (row['name'] + '.collectigen.save-returned.json'),
                    continuation._companion(work, row['name']), old / 'checkpoint-anchor.json',
                    old / 'checkpoint-events/header.json',
                    *(old / f'checkpoint-events/{i:04d}.json' for i in range(previous['sequence'] + 1))]
            request_path = root / (phase + '.json'); _write_new(request_path, _bytes(request))
            plan = service.process.prepare(root, phase,
                (inspection.interpreter, '-I', '-S', '-B', '-X', 'utf8', str(worker), str(request_path)),
                inputs=(worker, request_path, patch_path, probe, *extra), inventories=tuple(inventories),
                preview_fingerprint=execution.digest(contract), environment_profile='local-processing-v1', timeout_seconds=1200 if mode == 'sdxl' else 600)
            cancel = (lambda: cancellation_ready(plan.destination)) if fault == 'cancel' else None
            outcome = service.process.execute(plan, plan.fingerprint, jobs, should_cancel=cancel)
            if not outcome.tree_stopped: raise ValueError('continuation_process_active')
            phase_report = {'process_state': outcome.status, 'tree_stopped': True, 'exit_code': outcome.exit_code}
            report['phases'][phase] = phase_report
            child_result = plan.destination / 'work/hook-result.json'
            if child_result.is_file():
                phase_report['checks'] = json.loads(_read(child_result, limit=4 * 1024**2))
            anchor_sha256 = execution.anchor_stopped(plan, outcome.journal_tip, contract, process_service=service.process)
            anchored = {'destination': str(plan.destination), 'binding': checkpoint.binding_for(plan),
                'anchor_sha256': anchor_sha256, 'sequence': 0}
            phase_report.update(anchor_sha256=anchor_sha256,
                input_receipts=verified_receipt_hashes(plan) if fault != 'cancel' else cancelled_receipts(plan),
                after_exit_inputs_verified=fault != 'cancel')
            if fault != 'none':
                expected_status = 'cancelled' if fault == 'cancel' else 'failed'
                if outcome.status != expected_status: raise ValueError('continuation_fault_not_observed')
                row = execution.anchored_checkpoint(**anchored, contract=contract)
                if row['step'] != 1: raise ValueError('continuation_fault_checkpoint_changed')
                if fault == 'cancel': previous_cancel = anchored
                else: previous_fault = anchored
                continue
            checked = phase_report['checks']
            if (outcome.status != 'exited_unverified' or outcome.exit_code != 0 or checked['status'] != 'generated_' + mode + '_hooks_passed'
                    or checked['denials'] or len(phase_report['input_receipts']) != 3):
                raise ValueError('continuation_worker_held')
            check_worker(checked, plan, contract, previous['sequence'] + 1 if previous else 0, mode=mode)
            if reference is None: reference, previous_reference = checked, anchored
            else: compare(reference, checked, previous['sequence'] + 1, mode=mode)
        receipt = final_inspection(service, options, root, jobs, inspection)
        report['preflight_receipts'].append(execution.digest(receipt))
        for item in original_inputs:
            if ProcessInput.capture(item.path) != item: raise ValueError('continuation_original_code_changed')
        report['status'] = 'generated_' + mode + '_hooks_verified'
        report['generated_sdxl_hooks_verified'] = mode == 'sdxl'
    except (OSError, ValueError, RuntimeError, InterruptedError, KeyError, TypeError, AttributeError) as exc:
        import traceback
        report['reason'] = str(exc) if str(exc).startswith('continuation_') and len(str(exc)) < 120 else 'continuation_qualification_held'
        report['failure_sites'] = [{'file': Path(frame.f_code.co_filename).name, 'line': line} for frame, line in traceback.walk_tb(exc.__traceback__)]
    finally:
        jobs.shutdown()
    _write_new(root / 'result.json', _bytes(report))
    print(json.dumps({'status': report['status'], 'reason': report.get('reason'), 'phases': list(report['phases'])}))
    return 0 if report['status'] == 'generated_' + mode + '_hooks_verified' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'environment', 'python-base', 'work-root'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--mode', choices=('cpu', 'sdxl'), default='cpu')
    parser.add_argument('--profile', default='kohya-uv-45088f04')
    raise SystemExit(qualify(parser.parse_args()))
