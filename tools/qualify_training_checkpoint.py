"""Generated state round trip and pinned resume-counter experiment.

Uses separate owned processes and complete selected software inventories.
Tiny generated tensors test serialization/continuation, not SDXL quality or
training compatibility. No application consumes this diagnostic as admission.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import runpy
import sys
import textwrap
from types import ModuleType, SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CODE = ('training_checkpoint.py', 'training_process.py', 'training_process_windows.py',
    'training_source_io.py', 'training_file_inventory.py', 'training_verification.py', 'background_jobs.py')
STATE = 'generated-step00000001-state'
EXPECTED_PROGRESS = (
    (2, 2, 2, 1, False, 1, 0, 0, 1), (2, 2, 2, 1, True, 2, -2, -2, 0),
    (2, 1, 4, 2, False, 1, 0, 0, 1), (2, 1, 4, 2, True, 1, 0, 0, 1),
    (8, 2, 4, 1, False, 0, 0, 0, 1), (8, 2, 4, 1, True, 0, 2, 2, 1))
PROGRESS_FIELDS = ('batches_per_epoch', 'accumulation', 'maximum_steps', 'saved_step',
    'skip_until_initial_step', 'epoch_to_start', 'initial_step', 'global_step', 'loop_epochs_remaining')


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_progress(rows):
    expected = [{**dict(zip(PROGRESS_FIELDS, row)), 'saved_step_preserved': False} for row in EXPECTED_PROGRESS]
    if canonical(rows) != canonical(expected):
        raise ValueError('checkpoint_progress_observation_changed')
    return rows


def verify_code_inputs(inputs, capture):
    if any(capture(item.path) != item for item in inputs):
        raise ValueError('checkpoint_experiment_code_changed')


def code_bundle():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        for name, raw in [('__init__.py', b''), *((name, (ROOT / 'core' / name).read_bytes()) for name in CODE)]:
            archive.writestr(zipfile.ZipInfo('_collectigen_checkpoint/' + name, (1980, 1, 1, 0, 0, 0)), raw)
    return stream.getvalue()


def progress_cases(raw, catalog):
    """Execute only reviewed counter statements from the exact pinned source.

    The full module is never imported or executed. Hash admission precedes
    decoding/compilation; line selections belong to this exact source revision.
    """
    if (catalog.get('source_revision') != '6721028c79ee85a78b3a06dfd8954dae310a1cce'
            or sha(raw) not in catalog['files']['train_network.py']):
        raise ValueError('checkpoint_progress_source_changed')
    lines = raw.decode('utf-8').splitlines(True)
    first = textwrap.dedent(''.join(lines[1427:1471]))
    second = textwrap.dedent(''.join(lines[1511:1516]))
    code = compile(first + '\n' + second, '<pinned-generated-resume-counters>', 'exec')
    rows = []
    for batches, accumulation, maximum, saved in ((2, 2, 2, 1), (2, 1, 4, 2), (8, 2, 4, 1)):
        for skip in (False, True):
            args = SimpleNamespace(initial_epoch=None, initial_step=None, max_train_steps=maximum,
                gradient_accumulation_steps=accumulation, skip_until_initial_step=skip, resume='generated-state')
            scope = {'args': args, 'steps_from_state': saved, 'math': math,
                'train_dataloader': range(batches), 'accelerator': SimpleNamespace(num_processes=1),
                'logger': SimpleNamespace(info=lambda *a: None, warning=lambda *a: None)}
            exec(code, scope)
            epochs = math.ceil(maximum / math.ceil(batches / accumulation))
            rows.append({'batches_per_epoch': batches, 'accumulation': accumulation,
                'maximum_steps': maximum, 'saved_step': saved, 'skip_until_initial_step': skip,
                'epoch_to_start': scope['epoch_to_start'], 'initial_step': scope['initial_step'],
                'global_step': scope['global_step'], 'loop_epochs_remaining': max(0, epochs - scope['epoch_to_start']),
                'saved_step_preserved': scope['global_step'] == saved})
    return {'source_sha256': sha(raw), 'fragments_sha256': sha((first + '\n' + second).encode('utf-8')),
        'cases': validate_progress(rows), 'resume_ready': False}


def worker(request_path):
    request = json.loads(Path(request_path).read_bytes())
    package = ModuleType('_collectigen_checkpoint')
    package.__path__ = [request['bundle'] + '/_collectigen_checkpoint']
    sys.modules[package.__name__] = package
    checkpoint = importlib.import_module(package.__name__ + '.training_checkpoint')
    process = importlib.import_module(package.__name__ + '.training_process')
    probe = runpy.run_path(request['probe'])
    work = Path.cwd()
    previous = Path(request['previous']) if request.get('previous') else None
    read_files = (Path(__file__).absolute(), Path(request['bundle']), Path(request['probe']))
    if previous:
        read_files += (previous / STATE / 'model.safetensors',)
    sys.path[:0] = [request['site']]
    guard = probe['install_guard'](work.parent,
        (request['site'], sys.base_prefix, *((previous,) if previous else ())),
        read_files=read_files, generated_state_files=(work / STATE / 'model.safetensors',),
        read_only_tensor_files=(previous / STATE / 'model.safetensors',) if previous else (),
        profile='local-processing-v1', diagnostic_site_packages=request['site'])
    result = {'schema_version': 1, 'phase': request['phase'], 'status': 'held',
        'execution_ready': False, 'selected_training_started': False, 'full_sdxl_resume_verified': False}
    try:
        probe['check_local_connectivity']()
        torch = importlib.import_module('torch')
        np = importlib.import_module('numpy')
        random = importlib.import_module('random')
        Accelerator = importlib.import_module('accelerate').Accelerator
        # CPU arithmetic isolates restore semantics from GPU precision/quality.
        accelerator = Accelerator(cpu=True)
        guard.clear()  # Optional import probes are distinct from state access.
        torch.set_num_threads(2)
        random.seed(42 if previous is None else 1234)
        np.random.seed(42 if previous is None else 1234)
        torch.manual_seed(42 if previous is None else 1234)
        # Real SDXL has initialized CUDA before resume. Initialize RNG resources
        # here too, before load_state, so queued lazy seeds cannot mask restore.
        if torch.cuda.is_available():
            torch.cuda.get_rng_state_all()
        model = torch.nn.Linear(4, 2)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=0)
        scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=1, gamma=.9)
        model, optimizer, scheduler = accelerator.prepare(model, optimizer, scheduler)

        def normalized(value):
            if torch.is_tensor(value):
                return {'tensor': str(value.dtype), 'shape': list(value.shape),
                    'sha256': sha(value.detach().cpu().contiguous().numpy().tobytes())}
            if isinstance(value, np.ndarray):
                return {'array': str(value.dtype), 'shape': list(value.shape), 'sha256': sha(value.tobytes())}
            if isinstance(value, (tuple, list)):
                return [normalized(item) for item in value]
            if isinstance(value, dict):
                return {str(key): normalized(item) for key, item in value.items()}
            return value

        def snapshot():
            return {key: sha(canonical(normalized(value))) for key, value in {
                'model': accelerator.unwrap_model(model).state_dict(), 'optimizer': optimizer.state_dict(),
                'scheduler': scheduler.state_dict(), 'python_rng': random.getstate(), 'numpy_rng': np.random.get_state(),
                'torch_rng': torch.get_rng_state(), 'cuda_rng': torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
                'accelerator_step': accelerator.step}.items()}

        def update():
            with accelerator.accumulate(model):
                x = torch.randn(2, 4) * random.random() + float(np.random.random())
                loss = model(x).square().mean()
                accelerator.backward(loss)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
            if not torch.isfinite(loss).item():
                raise ValueError('checkpoint_control_loss_invalid')
            return float(loss.detach().item())

        if previous is None:
            update()
            before = snapshot()
            def position_hook(models, weights, output):
                (Path(output) / 'train_state.json').write_bytes(canonical({'current_epoch': 1, 'current_step': 1}))
            accelerator.register_save_state_pre_hook(position_hook)
            accelerator.save_state(str(work / STATE))
            if snapshot() != before:
                raise ValueError('checkpoint_control_save_changed_state')
            rows, _ = process.TrainingRunJournal(work.parent).read()
            plan = rows[0]['details']['plan']
            binding = {'run_id': plan['run_id'], 'process_sha256': plan['process_fingerprint'],
                'preview_sha256': plan['preview_fingerprint']}
            completion = checkpoint.record_save_completion(work, STATE, binding, step=1, epoch=1)
            digest = checkpoint.seal_checkpoint(work, STATE, binding, step=1, epoch=1, completion_sha256=completion)
            result.update(binding=binding, receipt_sha256=digest, saved=before)
        else:
            expected = request['expected']
            checkpoint.inspect_checkpoint(previous, STATE, expected['binding'],
                expected_receipt_sha256=expected['receipt_sha256'])
            selected = previous / STATE
            fault = request['phase'] if request['phase'] != 'restore' else None
            if fault:
                # Deliberately damaged copies of our just-generated control;
                # the retained checkpoint is never changed or re-sealed.
                selected = work / STATE
                selected.mkdir()
                for name, bound in checkpoint.FILES.items():
                    (selected / name).write_bytes(process._read(previous / STATE / name, limit=bound))
                if fault == 'restore_rng_missing':
                    (selected / 'random_states_0.pkl').unlink()
                elif fault in {'restore_optimizer_corrupt', 'restore_scheduler_corrupt'}:
                    target = 'optimizer.bin' if fault == 'restore_optimizer_corrupt' else 'scheduler.bin'
                    (selected / target).write_bytes(b'generated invalid serialization')
                else:
                    raise ValueError('checkpoint_control_unknown_fault')
            loaded = False
            try:
                accelerator.load_state(str(selected))
                loaded = True
            except Exception:
                if fault not in {'restore_optimizer_corrupt', 'restore_scheduler_corrupt'}:
                    raise
            if fault:
                expected_hold = (loaded and snapshot() != expected['saved']) if fault == 'restore_rng_missing' else not loaded
                if not expected_hold or guard:
                    raise ValueError('checkpoint_control_fault_not_detected')
                result.update(status='generated_fault_detected', load_state_returned=loaded,
                    continuation_started=False, denials=sorted(guard))
                probe['check_local_connectivity']()
                (work / 'control-result.json').write_bytes(canonical(result))
                return 0
            before = snapshot()
            if before != expected['saved']:
                result['restore_mismatches'] = sorted(key for key in before if before[key] != expected['saved'][key])
                raise ValueError('checkpoint_control_restore_changed_state')
            result['restored'] = before
        loss = update()
        result.update(next_loss=loss, continued=snapshot())
        if previous and (result['continued'] != request['expected']['continued'] or loss != request['expected']['next_loss']):
            raise ValueError('checkpoint_control_continuation_changed')
        probe['check_local_connectivity']()
        if guard:
            raise ValueError('checkpoint_control_file_boundary')
        result.update(status='generated_control_passed', connectivity_verified=True)
    except BaseException as exc:
        result.update(reason='checkpoint_control_failed', failure_site=probe['failure_site'](exc, request['site']))
        import re
        if re.fullmatch(r'checkpoint_[a-z_]{1,100}', str(exc)):
            result['reason'] = str(exc)
    result['denials'] = sorted(guard)
    (work / 'control-result.json').write_bytes(canonical(result))
    if request['phase'] == 'save' and result['status'] == 'generated_control_passed':
        # Deterministic abrupt writer exit AFTER retained save/report publication.
        os._exit(7)
    return 0 if result['status'] == 'generated_control_passed' else 2


def qualify(options):
    sys.path.insert(0, str(ROOT))
    from core.background_jobs import BackgroundJobManager
    from core.training_preflight import ContainedRuntimeQualificationService
    from core.training_process import ProcessInput, _read, _write_new
    from core.training_verification import verified_receipt_hashes
    from core import training_checkpoint as checkpoint
    root = options.work_root.absolute()
    root.mkdir(exist_ok=False)
    jobs = BackgroundJobManager()
    preflight = ContainedRuntimeQualificationService()
    owner = preflight.process
    report = {'schema_version': 1, 'status': 'held', 'execution_ready': False,
        'selected_training_started': False, 'full_sdxl_resume_verified': False,
        'native_modules_observed': False, 'compute': 'cpu', 'control_model': 'generated-linear-4x2'}
    try:
        inspection, template, prepared, receipt = preflight.preflight(options.source, options.environment,
            root, jobs, profile=options.profile, prepare=True, python_base=options.python_base)
        if template is None or not inspection.probe_ready:
            raise ValueError('checkpoint_runtime_held')
        report['preflight_receipt_sha256'] = [sha(canonical(receipt))]
        source = Path(prepared['source']) / 'train_network.py'
        source_raw = _read(source, limit=1024**2)
        catalog_path = ROOT / 'tools/training_runtime_sources.json'
        report['progress'] = progress_cases(source_raw, json.loads(catalog_path.read_bytes()))
        bundle = root / 'checkpoint-code.zip'
        _write_new(bundle, code_bundle())
        guarded = tuple(ProcessInput.capture(path) for path in (
            Path(__file__), ROOT / 'tools/training_runtime_probe.py', catalog_path, source,
            bundle, *(ROOT / 'core' / name for name in CODE)))
        worker_path, probe_path = root / 'checkpoint-worker.py', root / 'runtime-probe.py'
        _write_new(worker_path, _read(Path(__file__), limit=1024**2))
        _write_new(probe_path, _read(ROOT / 'tools/training_runtime_probe.py', limit=1024**2))
        verify_code_inputs(guarded, ProcessInput.capture)
        previous, expected = None, None
        for phase in ('save', 'restore', 'restore_rng_missing', 'restore_optimizer_corrupt', 'restore_scheduler_corrupt'):
            verify_code_inputs(guarded, ProcessInput.capture)
            request = root / (phase + '-request.json')
            _write_new(request, canonical({'phase': phase, 'bundle': str(bundle),
                'probe': str(probe_path), 'site': inspection.site_packages,
                'previous': str(previous) if previous else None, 'expected': expected}))
            extra = tuple(previous / STATE / name for name in checkpoint.FILES) + (
                previous / (STATE + '.collectigen.json'), previous / (STATE + '.collectigen.save-returned.json')) if previous else ()
            plan = owner.prepare(root, phase,
                (inspection.interpreter, '-I', '-S', '-B', '-X', 'utf8', str(worker_path), '--worker', str(request)),
                inputs=(worker_path, request, bundle, probe_path, source, catalog_path, *extra),
                inventories=tuple((item.root, item.manifest_path) for item in template.inventories),
                preview_fingerprint=inspection.fingerprint, environment_profile='local-processing-v1', timeout_seconds=600)
            result = owner.execute(plan, plan.fingerprint, jobs)
            expected_status, expected_exit = ('failed', 7) if phase == 'save' else ('exited_unverified', 0)
            if not result.tree_stopped or result.status != expected_status or result.exit_code != expected_exit:
                raise ValueError('checkpoint_control_process_held')
            checks = json.loads(_read(plan.destination / 'work/control-result.json'))
            receipts = verified_receipt_hashes(plan)
            expected_check = 'generated_fault_detected' if phase.startswith('restore_') else 'generated_control_passed'
            if checks.get('status') != expected_check or len(receipts) != 3 or checks.get('denials'):
                raise ValueError('checkpoint_control_evidence_held')
            report[phase] = checks
            report[phase + '_input_receipts'] = receipts
            if phase == 'save':
                previous, expected = plan.destination / 'work', checks
                report['recovery'] = checkpoint.assess_recovery(plan, result.journal_tip, STATE,
                    expected_receipt_sha256=checks['receipt_sha256'], process_service=owner)
            elif phase == 'restore' and (checks['restored'] != expected['saved'] or checks['continued'] != expected['continued'] or checks['next_loss'] != expected['next_loss']):
                raise ValueError('checkpoint_control_comparison_held')
        final, _, _, receipt = preflight.preflight(options.source, options.environment, root, jobs, profile=options.profile)
        report['preflight_receipt_sha256'].append(sha(canonical(receipt)))
        if final != inspection:
            raise ValueError('checkpoint_runtime_changed')
        verify_code_inputs(guarded, ProcessInput.capture)
        report.update(status='generated_state_control_passed', resume_blocker='pinned_trainer_progress_not_preserved')
    except (OSError, ValueError, RuntimeError, InterruptedError) as exc:
        report['reason'] = 'checkpoint_experiment_held'
        import re
        if re.fullmatch(r'checkpoint_[a-z_]{1,100}', str(exc)):
            report['reason'] = str(exc)
    finally:
        jobs.shutdown()
    _write_new(root / 'result.json', canonical(report))
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report['status'] == 'generated_state_control_passed' else 2


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--worker':
        return worker(sys.argv[2])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--environment', type=Path, required=True)
    parser.add_argument('--python-base', type=Path, required=True)
    parser.add_argument('--profile', default='kohya-uv-45088f04')
    parser.add_argument('--work-root', type=Path, required=True, help='Fresh generated-only workspace')
    return qualify(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
