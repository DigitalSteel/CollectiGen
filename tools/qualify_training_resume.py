"""Compare generated SDXL continuation at mid-epoch and epoch boundaries."""
from __future__ import annotations

import argparse
import importlib
import io
import json
import math
from pathlib import Path
import runpy
import sys
from types import ModuleType
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.qualify_training_checkpoint import canonical, sha, verify_code_inputs


def code_paths():
    from core.training_runtime_qualification import TRAINING_LOOP_CODE
    from tools.qualify_training_checkpoint import CODE
    return tuple(dict.fromkeys((*TRAINING_LOOP_CODE, *(ROOT / 'core' / name for name in CODE),
        ROOT / 'core/training_resume_adapter.py', ROOT / 'core/training_resume_experiment.py')))


def bundle():
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as archive:
        for name, raw in [('__init__.py', b''), *((path.name, path.read_bytes()) for path in code_paths())]:
            info = zipfile.ZipInfo('_collectigen_resume/' + name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    return result.getvalue()


def worker_source():
    raw = Path(__file__).read_text(encoding='utf-8')
    target = 'ROOT = Path(__file__).resolve().parents[1]\nsys.path.insert(0, str(ROOT))\nfrom tools.qualify_training_checkpoint import canonical, sha, verify_code_inputs'
    if raw.count('\n' + target + '\n') != 1:
        raise ValueError('resume_worker_bootstrap_changed')
    raw = raw.replace(target,
        'import hashlib\ndef canonical(value):\n    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")\ndef sha(raw):\n    return hashlib.sha256(raw).hexdigest()', 1)
    compile(raw, '<owned-resume-worker>', 'exec')
    return raw.encode('utf-8')


def compare(reference, restored, step):
    if (type(step) is not int or step not in (1, 2)
            or reference['status'] != 'generated_resume_phase_passed'
            or restored['status'] != 'generated_resume_phase_passed'
            or restored['configuration'] != reference['configuration']
            or restored['profile'] != reference['profile']
            or restored['base_hashes'] != reference['base_hashes']
            or restored['restored'] != reference['saves'][str(step)]['state']
            or restored['batches'] != reference['batches'][step * 2:]
            or ('fetches' in reference and restored.get('fetches') != reference['fetches'][step * 2:])
            or restored['final_state'] != reference['final_state']
            or restored['weights'] != [row for row in reference['weights'] if row['step'] > step]
            or set(restored['saves']) != {str(i) for i in range(step + 1, 4)}
            or any(restored['saves'][key]['state'] != reference['saves'][key]['state'] for key in restored['saves'])):
        raise ValueError('resume_continuation_changed')
    return True


def validate_phase(value, step, cpu, patched_sha256):
    """Versioned diagnostic evidence; no application admission is granted."""
    from core.training_resume_adapter import PROFILE, REVISION, SOURCE_HASHES
    from core.training_checkpoint import _binding, _hash
    common = {'schema_version', 'status', 'profile', 'configuration', 'base_hashes', 'saves',
        'batches', 'weights', 'execution_ready', 'selected_training_started', 'final_state',
        'binding', 'source_revision', 'source_sha256', 'patched_source_sha256', 'denials'}
    common |= {'fetches', 'full_sdxl_resume_verified'} if cpu else {'device', 'learned_resource_compatibility_verified'}
    if step:
        common.add('restored')
    state_keys = {'model', 'optimizer', 'optimizer_binding', 'scheduler', 'python_rng', 'numpy_rng', 'torch_rng', 'cuda_rng', 'accelerator_step'}
    def state(row):
        return type(row) is dict and set(row) == state_keys and all(_hash(item) for item in row.values())
    try:
        if (type(cpu) is not bool or type(step) is not int or step not in (0, 1, 2)
                or type(value) is not dict or set(value) != common or type(value['schema_version']) is not int
                or value['schema_version'] != 1 or value['status'] != 'generated_resume_phase_passed'
                or value['profile'] != PROFILE or value['source_revision'] != REVISION
                or value['source_sha256'] not in SOURCE_HASHES or not _hash(patched_sha256)
                or value['patched_source_sha256'] != patched_sha256 or value['denials'] != []
                or any(value[key] is not False for key in ('execution_ready', 'selected_training_started',
                    'full_sdxl_resume_verified' if cpu else 'learned_resource_compatibility_verified'))
                or not state(value['final_state']) or (step and not state(value['restored']))):
            raise ValueError
        _binding(value['binding'])
        config = {'cpu_order_control': True} if cpu else {'images': 4, 'accumulation': 2,
            'maximum_steps': 3, 'seed': 42, 'workers': 0, 'random_augmentation': False, 'console_log_simple': True,
            'deterministic_algorithms': True, 'cublas_workspace_config': ':4096:8',
            'cudnn_benchmark': False, 'cudnn_deterministic': True}
        if canonical(value['configuration']) != canonical(config):
            raise ValueError
        bases = value['base_hashes']
        if type(bases) is not dict or set(bases) != (set() if cpu else {'unet', 'encoder_1', 'encoder_2', 'vae'}) or not all(_hash(v) for v in bases.values()):
            raise ValueError
        if type(value['batches']) is not list or len(value['batches']) != (3 - step) * 2:
            raise ValueError
        for index, row in enumerate(value['batches'], step * 2):
            if (type(row) is not dict or set(row) != ({'example', 'epoch', 'before', 'accumulator_step', 'noise', 'loss'} | (set() if cpu else {'latents', 'gradients', 'update_gradients'}))
                    or type(row['example']) is not int or not 0 <= row['example'] < 4
                    or type(row['epoch']) is not int or row['epoch'] != index // 4
                    or type(row['accumulator_step']) is not int or row['accumulator_step'] != (index + 1) % 4
                    or not state(row['before']) or not _hash(row['noise'])
                    or (not cpu and not _hash(row['latents']))
                    or type(row['loss']) is not float or not math.isfinite(row['loss']) or row['loss'] <= 0):
                raise ValueError
            if not cpu:
                for key in ('gradients', 'update_gradients'):
                    grad = row[key]
                    if (type(grad) is not dict or set(grad) != {'values', 'layout', 'sync', 'present'}
                            or not _hash(grad['values']) or not _hash(grad['layout'])
                            or type(grad['present']) is not int or grad['present'] != 1444
                            or grad['sync'] is not bool(index % 2)):
                        raise ValueError
        saves = value['saves']
        if type(saves) is not dict or set(saves) != {str(i) for i in range(step + 1, 4)}:
            raise ValueError
        for key, row in saves.items():
            if (type(row) is not dict or set(row) != {'name', 'step', 'epoch', 'state', 'receipt_sha256', 'completion_sha256'}
                    or type(row['step']) is not int or row['step'] != int(key)
                    or type(row['epoch']) is not int or row['epoch'] != math.ceil(int(key) / 2)
                    or row['name'] != f'generated-training-step{int(key):08d}-state'
                    or not state(row['state']) or not _hash(row['receipt_sha256']) or not _hash(row['completion_sha256'])):
                raise ValueError
        previous_state = value['restored'] if step else value['batches'][0]['before']
        for offset, saved_step in enumerate(range(step + 1, 4)):
            first, second = value['batches'][offset * 2:offset * 2 + 2]
            saved_state = saves[str(saved_step)]['state']
            for role in ('model', 'optimizer', 'optimizer_binding'):
                if first['before'][role] != previous_state[role] or second['before'][role] != first['before'][role]:
                    raise ValueError
            if (any(saved_state[role] == first['before'][role] for role in ('model', 'optimizer'))
                    or saved_state['optimizer_binding'] != first['before']['optimizer_binding']):
                raise ValueError
            previous_state = saved_state
        if any(value['final_state'][role] != previous_state[role] for role in ('model', 'optimizer', 'optimizer_binding')):
            raise ValueError
        expected_steps = list(range(step + 1, 4)) + ([] if cpu else [3])
        if (type(value['weights']) is not list or len(value['weights']) != len(expected_steps)
                or any(type(row) is not dict or set(row) != {'step', 'hash'} or type(row['step']) is not int
                    or row['step'] != expected or not _hash(row['hash']) for row, expected in zip(value['weights'], expected_steps))):
            raise ValueError
        if cpu:
            fetches = value['fetches']
            if type(fetches) is not list or len(fetches) != 7 - step * 2:
                raise ValueError
            for index, row in enumerate(fetches, step * 2):
                if (type(row) is not dict or set(row) != {'epoch', 'index', 'example'}
                        or any(type(v) is not int for v in row.values()) or row['epoch'] != index // 4
                        or not 0 <= row['index'] < 4 or not 0 <= row['example'] < 4):
                    raise ValueError
        else:
            device = value['device']
            if (type(device) is not dict or set(device) != {'index', 'capability', 'total_bytes', 'free_before_bytes', 'peak_allocated_bytes'}
                    or any(type(device[key]) is not int for key in ('index', 'total_bytes', 'free_before_bytes', 'peak_allocated_bytes'))
                    or device['index'] != 0 or not 8 * 1024**3 <= device['free_before_bytes'] <= device['total_bytes'] <= 1024**4
                    or not 0 < device['peak_allocated_bytes'] <= device['total_bytes']
                    or type(device['capability']) is not list or len(device['capability']) != 2
                    or any(type(n) is not int or not 0 <= n <= 99 for n in device['capability'])):
                raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError('resume_report_invalid') from None
    return value


def worker(request_path):
    request = json.loads(Path(request_path).read_bytes())
    import os
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    if request.get('cpu_control'):
        os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    package = ModuleType('_collectigen_resume')
    package.__path__ = [request['bundle'] + '/_collectigen_resume']
    sys.modules[package.__name__] = package
    adapter = importlib.import_module(package.__name__ + '.training_resume_adapter')
    experiment = importlib.import_module(package.__name__ + '.training_resume_experiment')
    process = importlib.import_module(package.__name__ + '.training_process')
    checkpoint = importlib.import_module(package.__name__ + '.training_checkpoint')
    probe = runpy.run_path(request['probe'])
    work = Path.cwd()
    raw = (Path(request['source']) / 'train_network.py').read_bytes()
    patched = adapter.patch_source(raw, request['source_catalog'])
    runtime = adapter.Runtime(None, None)
    sys.path[:0] = [request['source'], request['site']]
    generated = tuple(work / f'generated-training-step{i:08d}-state/model.safetensors' for i in range(1, 4))
    generated += (work / 'generated-training-state/model.safetensors',)
    previous = Path(request['previous']) if request.get('previous') else None
    guard = probe['install_guard'](work.parent,
        (request['source'], request['site'], sys.base_prefix, *((previous,) if previous else ())),
        read_files=(Path(__file__).absolute(), Path(request['bundle']), Path(request['probe']),
            *((previous / request['checkpoint'] / 'model.safetensors',) if previous else ())),
        generated_state_files=generated,
        read_only_tensor_files=(previous / request['checkpoint'] / 'model.safetensors',) if previous else (),
        profile='local-processing-v1', diagnostic_site_packages=request['site'])
    result = {'status': 'held', 'execution_ready': False, 'selected_training_started': False}
    try:
        rows, _ = process.TrainingRunJournal(work.parent).read()
        plan = rows[0]['details']['plan']
        request['binding'] = {'run_id': plan['run_id'], 'process_sha256': plan['process_fingerprint'],
            'preview_sha256': plan['preview_fingerprint']}
        if previous:
            checkpoint.inspect_checkpoint(previous, request['checkpoint'], request['previous_binding'],
                expected_receipt_sha256=request['expected']['receipt_sha256'])
        probe['check_local_connectivity']()
        module = ModuleType('train_network')
        module.__file__ = str(Path(request['source']) / 'train_network.py')
        module._collectigen_resume = runtime
        sys.modules['train_network'] = module
        exec(compile(patched, module.__file__, 'exec'), module.__dict__)
        entry = importlib.import_module('sdxl_train_network')
        torch = importlib.import_module('torch')
        guard.clear()
        if request.get('cpu_control'):
            result = experiment.run_cpu(torch, importlib.import_module('numpy'), work, runtime, request)
        else:
            result = experiment.run(entry, importlib.import_module('library.sdxl_model_util'),
                importlib.import_module('library.strategy_sdxl'), importlib.import_module('transformers'),
                torch, importlib.import_module('numpy'), importlib.import_module('PIL.Image'),
                importlib.import_module('toml'), request['model_catalog'], work, runtime, request)
        result.update(schema_version=1, binding=request['binding'], source_revision=adapter.REVISION,
            source_sha256=sha(raw), patched_source_sha256=sha(patched.encode('utf-8')))
        probe['check_local_connectivity']()
        if guard:
            raise ValueError('resume_file_boundary')
    except BaseException as exc:
        result.update(status='held', reason='resume_experiment_failed',
            failure_site=probe['failure_site'](exc, request['site']) or guard.failure_site)
        import re
        if re.fullmatch(r'(resume|unet_step|full_model)_[a-z_]{1,100}', str(exc)):
            result['reason'] = str(exc)
    result['denials'] = sorted(guard)
    (work / 'resume-result.json').write_bytes(canonical(result))
    return 0 if result['status'] == 'generated_resume_phase_passed' else 2


def qualify(options):
    from core.background_jobs import BackgroundJobManager
    from core.training_preflight import ContainedRuntimeQualificationService
    from core.training_process import ProcessInput, _read, _write_new
    from core.training_verification import verified_receipt_hashes
    from core import training_runtime_qualification as qualification
    from core import training_checkpoint as checkpoint
    from core.training_resume_adapter import PROFILE, patch_source
    root = options.work_root.absolute()
    root.mkdir(exist_ok=False)
    service, jobs = ContainedRuntimeQualificationService(), BackgroundJobManager()
    report = {'schema_version': 1, 'status': 'held', 'profile': PROFILE, 'cpu_control': options.cpu_control,
        'generated_sdxl_resume_verified': False, 'execution_ready': False,
        'selected_training_started': False, 'native_modules_observed': False,
        'learned_resource_compatibility_verified': False, 'phases': {}}
    try:
        inspection, template, prepared, receipt = service.preflight(options.source, options.environment,
            root, jobs, profile=options.profile, prepare=True, python_base=options.python_base)
        if template is None or not inspection.probe_ready:
            raise ValueError('resume_runtime_held')
        report['preflight_receipts'] = [sha(canonical(receipt))]
        archive, worker_path, probe_path = root / 'resume-code.zip', root / 'resume-worker.py', root / 'runtime-probe.py'
        source = Path(prepared['source']) / 'train_network.py'
        patched_sha256 = sha(patch_source(_read(source, limit=1024**2),
            json.loads(_read(qualification.CATALOG))).encode('utf-8'))
        guard_paths = (*code_paths(), Path(__file__), ROOT / 'tools/qualify_training_checkpoint.py',
            qualification.PROBE, qualification.CATALOG, qualification.MODEL_LOADING_CATALOG, source)
        guarded = tuple(ProcessInput.capture(path) for path in guard_paths)
        _write_new(archive, bundle())
        # Worker bootstrap is standalone: do not import tools from the checkout.
        _write_new(worker_path, worker_source())
        _write_new(probe_path, _read(qualification.PROBE))
        frozen = tuple(ProcessInput.capture(path) for path in (archive, worker_path, probe_path))
        previous, reference = None, None
        for phase, step in (('reference', 0), ('resume_mid_epoch', 1), ('resume_next_epoch', 2)):
            verify_code_inputs((*guarded, *frozen), ProcessInput.capture)
            expected = reference['saves'][str(step)] if reference else None
            request = {'phase': phase, 'cpu_control': options.cpu_control, 'bundle': str(archive), 'probe': str(probe_path),
                'source': prepared['source'], 'site': inspection.site_packages,
                'source_catalog': json.loads(_read(qualification.CATALOG)),
                'model_catalog': json.loads(_read(qualification.MODEL_LOADING_CATALOG, limit=1024**2)),
                'previous': str(previous) if previous else None, 'expected': expected}
            extra = ()
            if previous:
                name = expected['name']
                request.update(checkpoint=name, previous_binding=reference['binding'], base_hashes=reference['base_hashes'])
                extra = (*tuple(previous / name / member for member in checkpoint.FILES),
                    previous / (name + '.collectigen.json'), previous / (name + '.collectigen.save-returned.json'))
            request_path = root / (phase + '.json')
            _write_new(request_path, canonical(request))
            plan = service.process.prepare(root, phase,
                (inspection.interpreter, '-I', '-S', '-B', '-X', 'utf8', str(worker_path), '--worker', str(request_path)),
                inputs=(worker_path, archive, probe_path, request_path,
                    *(Path(item.path) for item in template.inputs if Path(item.path).is_relative_to(Path(prepared['source']))), *extra),
                inventories=tuple((item.root, item.manifest_path) for item in template.inventories),
                preview_fingerprint=inspection.fingerprint, environment_profile='local-processing-v1', timeout_seconds=1200)
            outcome = service.process.execute(plan, plan.fingerprint, jobs)
            checks = json.loads(_read(plan.destination / 'work/resume-result.json'))
            report['phases'][phase] = checks
            if outcome.status != 'exited_unverified' or outcome.exit_code != 0 or not outcome.tree_stopped:
                raise ValueError('resume_process_held')
            receipts = verified_receipt_hashes(plan)
            if len(receipts) != 3 or checks['status'] != 'generated_resume_phase_passed' or checks['denials']:
                raise ValueError('resume_evidence_held')
            validate_phase(checks, step, options.cpu_control, patched_sha256)
            report[phase + '_receipts'] = receipts
            for saved in checks['saves'].values():
                checkpoint.inspect_checkpoint(plan.destination / 'work', saved['name'], checks['binding'],
                    expected_receipt_sha256=saved['receipt_sha256'])
            if reference is None:
                reference, previous = checks, plan.destination / 'work'
            else:
                compare(reference, checks, step)
                if checks['patched_source_sha256'] != reference['patched_source_sha256']:
                    raise ValueError('resume_adapter_changed')
        final, _, _, receipt = service.preflight(options.source, options.environment, root, jobs, profile=options.profile)
        report['preflight_receipts'].append(sha(canonical(receipt)))
        if final != inspection:
            raise ValueError('resume_runtime_changed')
        verify_code_inputs((*guarded, *frozen), ProcessInput.capture)
        report['status'] = 'generated_cpu_resume_passed' if options.cpu_control else 'generated_sdxl_resume_passed'
        report['generated_sdxl_resume_verified'] = not options.cpu_control
    except (OSError, ValueError, RuntimeError, InterruptedError) as exc:
        report['reason'] = 'resume_qualification_held'
        import traceback
        report['failure_sites'] = [{'file': Path(frame.f_code.co_filename).name, 'line': line}
            for frame, line in traceback.walk_tb(exc.__traceback__)]
        import re
        if re.fullmatch(r'resume_[a-z_]{1,100}', str(exc)):
            report['reason'] = str(exc)
    finally:
        jobs.shutdown()
    _write_new(root / 'result.json', canonical(report))
    print(json.dumps({'status': report['status'], 'reason': report.get('reason'),
        'phases': {key: {'status': value['status'], 'reason': value.get('reason')} for key, value in report['phases'].items()}}))
    return 0 if report['status'] in {'generated_cpu_resume_passed', 'generated_sdxl_resume_passed'} else 2


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--worker':
        return worker(sys.argv[2])
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'environment', 'python-base', 'work-root'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--profile', default='kohya-uv-45088f04')
    parser.add_argument('--cpu-control', action='store_true', help='Exercise only the CPU loader/state control, without SDXL or CUDA')
    return qualify(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
