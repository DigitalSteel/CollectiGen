from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from core import training_validation as v
from core import training_validation_worker as worker
from core.training_process import _bytes, _directory, ProcessInput, TrainingProcessPlan
from core.training_process import TrainingProcessService
from core.training_process_windows import WindowsTrainingJob
from core.background_jobs import BackgroundJobManager
from core.training_result import VerifiedTrainingResult


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _fixture(tmp_path, monkeypatch, *, role='validation'):
    package = tmp_path / 'package'
    package.mkdir()
    image = package / 'image.png'; image.write_bytes(b'fixture-image')
    caption = package / 'caption.txt'; caption.write_bytes(b'synthetic caption\n')
    model = tmp_path / 'model.safetensors'; model.write_bytes(b'synthetic-model')
    base = tmp_path / 'base.safetensors'; base.write_bytes(b'synthetic-base')
    tokenizers = []
    for index in (1, 2):
        slot = tmp_path / f'tokenizer-{index}'
        slot.mkdir()
        name = 'vocab.json'
        (slot / name).write_bytes(f'synthetic-tokenizer-{index}'.encode())
        tokenizers.append({'path': str(slot), 'files': {name: _sha(slot / name)},
                           'identity': f'clip-files-v1:{index:064x}'})
    manifest = {'artifacts': [
        {'kind': 'image', 'path': 'image.png', 'sha256': _sha(image),
         'transform': {'output_dimensions': [64, 64]}},
        {'kind': 'caption', 'path': 'caption.txt', 'sha256': _sha(caption)}],
        'package_plan': {'items': [{'stable_id': 'synthetic-01', 'role': role,
            'image_path': 'image.png', 'caption_path': 'caption.txt'}]},
        'training_configuration': {'schema_version': 1}}
    package_result = SimpleNamespace(valid=True, package_fingerprint='a' * 64, manifest=manifest)
    monkeypatch.setattr(v.TrainingPackageService, 'verify', lambda self, *a, **k: package_result)
    plan = SimpleNamespace(fingerprint='b' * 64, preview_fingerprint='c' * 64,
        destination=tmp_path)
    receipt = {'package_fingerprint': 'a' * 64, 'output': {'relative_path': model.name,
        'resource_id': 'sha256:' + _sha(model)}}
    verified = VerifiedTrainingResult(plan, SimpleNamespace(), b'{}', 'd' * 64, _bytes(receipt))
    monkeypatch.setattr(v.SdxlTrainingResultService, 'verify', lambda self, *a, **k: verified)
    contract = {'result_binding': {'package_path': str(package), 'package_fingerprint': 'a' * 64},
        'resources': {'base': {'path': str(base), 'id': 'sha256:' + _sha(base)},
                      'tokenizers': tokenizers},
        'recipe': {'configuration': {}, 'source_revision': 'synthetic-source',
                   'runtime_profile': 'synthetic-runtime'},
        'review': {'trainer_arguments': {'mixed_precision': 'bf16'}}}
    return plan, contract, verified, package_result, base, model


def test_request_binds_exact_validation_role_and_stopped_result(tmp_path, monkeypatch):
    plan, contract, verified, _, _, _ = _fixture(tmp_path, monkeypatch)
    request = v.request_for_verified(plan, contract, verified)
    assert request['metric'] == 'epsilon_denoising_mse'
    assert request['quality_claim'] == 'none'
    assert request['model_origin'] == {'kind': 'verified_final_result',
                                       'receipt_sha256': verified.receipt_sha256}
    assert request['cases'][0]['timesteps'] == [250, 750]
    assert request['cases'][0]['seed'] == v.request_for_verified(plan, contract, verified)['cases'][0]['seed']
    assert request['model_sha256'] == _sha(tmp_path / 'model.safetensors')


def test_empty_validation_is_unavailable(tmp_path, monkeypatch):
    plan, contract, verified, package, _, _ = _fixture(tmp_path, monkeypatch, role='training')
    assert v.available(package) is False
    with pytest.raises(v.TrainingValidationError, match='validation_split_empty'):
        v.request_for_verified(plan, contract, verified)


def test_anchored_checkpoint_export_is_distinct_exact_source(tmp_path, monkeypatch):
    from core import training_checkpoint_export as checkpoint
    plan, contract, verified, _, _, model = _fixture(tmp_path, monkeypatch)
    export = checkpoint.CheckpointExport(model, _sha(model), 'e' * 64, 5, 'f' * 64)
    previous = {'anchor_sha256': '1' * 64, 'step': 5}
    seen = []
    def recheck(*args, **kwargs):
        seen.append(kwargs['confirmed_selection'])
        return export
    monkeypatch.setattr(checkpoint, 'export_checkpoint', recheck)
    request = v.request_for_checkpoint_export(plan, contract, previous, export)
    assert seen == [v._digest(previous)]
    assert request['model_origin'] == {'kind': 'anchored_checkpoint_export',
        'receipt_sha256': export.receipt_sha256, 'step': 5}
    monkeypatch.setattr(checkpoint, 'export_checkpoint', lambda *a, **k:
        checkpoint.CheckpointExport(model, '0' * 64, export.receipt_sha256, 5, export.source_sha256))
    with pytest.raises(v.TrainingValidationError, match='validation_checkpoint_export_changed'):
        v.request_for_checkpoint_export(plan, contract, previous, export)


@pytest.mark.parametrize('changed', ['image', 'model', 'base', 'tokenizer'])
def test_changed_input_refused(tmp_path, monkeypatch, changed):
    plan, contract, verified, _, base, model = _fixture(tmp_path, monkeypatch)
    paths = {'image': tmp_path / 'package/image.png', 'model': model, 'base': base,
             'tokenizer': tmp_path / 'tokenizer-1/vocab.json'}
    paths[changed].write_bytes(b'changed')
    if changed == 'image':
        # The canonical package verifier is the authority for image bytes.
        monkeypatch.setattr(v.TrainingPackageService, 'verify', lambda self, *a, **k:
            SimpleNamespace(valid=False, package_fingerprint='', manifest={}))
    with pytest.raises(v.TrainingValidationError):
        v.request_for_verified(plan, contract, verified)


def test_report_source_recheck_rejects_model_change(tmp_path, monkeypatch):
    plan, contract, verified, _, _, model = _fixture(tmp_path, monkeypatch)
    request = v.request_for_verified(plan, contract, verified)
    v._current_inputs(request)
    model.write_bytes(b'changed-after-evaluation')
    with pytest.raises(v.TrainingValidationError, match='validation_resource_changed'):
        v._current_inputs(request)


def test_per_image_measurements_are_finite_complete_and_exact_order():
    request = {'timesteps': [250, 750], 'cases': [{'stable_id': 'a'}, {'stable_id': 'b'}]}
    values = worker.evaluate_values(request, lambda case: (1.0, 2.0) if case['stable_id'] == 'a' else (3.0, 4.0))
    assert v.validate_measurements(request, values) == 2.5
    with pytest.raises(v.TrainingValidationError):
        v.validate_measurements(request, values[::-1])
    with pytest.raises(ValueError, match='nonfinite'):
        worker.evaluate_values(request, lambda case: (1.0, float('nan')))


def test_no_native_profile_is_launch_barrier(monkeypatch):
    monkeypatch.setattr(v, 'PROFILE_FILE', Path('unused-absent-validation-profile.json'))
    assert v.qualified_profile() is None
    with pytest.raises(v.TrainingValidationError, match='validation_native_unqualified'):
        v.TrainingValidationService().prepare(None, None, None, root='unused', name='unused',
            interpreter='unused', source_root='unused', source_inventory='unused',
            environment_root='unused', environment_inventory='unused',
            python_base_root='unused', python_base_inventory='unused', package_inventory='unused')


def test_prepare_binds_original_software_and_exact_request(tmp_path, monkeypatch):
    plan, contract, verified, _, _, _ = _fixture(tmp_path, monkeypatch)
    interpreter = tmp_path / 'python.exe'; interpreter.write_bytes(b'synthetic-python')
    plan.command = (str(interpreter),)
    roots = {}
    contract['process'] = {'inventories': []}
    for purpose in ('source_inventory', 'environment_inventory', 'python_base_inventory', 'package_inventory'):
        root = tmp_path / purpose if purpose != 'package_inventory' else tmp_path / 'package'
        root.mkdir(exist_ok=True)
        manifest = root / 'software-inventory.json'; manifest.write_bytes(purpose.encode())
        roots[purpose] = (root, manifest)
        contract['process']['inventories'].append({'purpose': purpose, 'root': str(root),
            'manifest_path': str(manifest), 'manifest_sha256': _sha(manifest)})
    monkeypatch.setattr(v, 'qualified_profile', lambda: {'profile': v.PROFILE})
    monkeypatch.setattr(v, '_qualification_matches_request', lambda *args: None)
    monkeypatch.setattr(v.TrainingConfiguration, 'from_dict',
        lambda value: SimpleNamespace(max_caption_tokens=75))
    monkeypatch.setattr(v, 'retain_prepared', lambda prepared: prepared)
    captured = []
    class Process:
        def prepare(self, *args, **kwargs):
            captured.append((args, kwargs))
            return SimpleNamespace(fingerprint='e' * 64)
    service = v.TrainingValidationService(process=Process())
    kwargs = {'root': tmp_path, 'name': 'heldout-a', 'interpreter': interpreter,
        'source_root': roots['source_inventory'][0], 'source_inventory': roots['source_inventory'][1],
        'environment_root': roots['environment_inventory'][0], 'environment_inventory': roots['environment_inventory'][1],
        'python_base_root': roots['python_base_inventory'][0], 'python_base_inventory': roots['python_base_inventory'][1],
        'package_inventory': roots['package_inventory'][1]}
    prepared = service.prepare(plan, contract, verified, **kwargs)
    assert prepared.request['native']['max_caption_tokens'] == 75
    assert prepared.request['qualification'] == 'product'
    assert prepared.request_sha256 == _sha(prepared.request_path)
    assert captured[0][1]['preview_fingerprint'] == v._digest(prepared.request)
    assert Path(prepared.request['model_path']) in set(map(Path, captured[0][1]['inputs']))
    with pytest.raises(v.TrainingValidationError, match='validation_interpreter_changed'):
        service.prepare(plan, contract, verified, **{**kwargs, 'interpreter': tmp_path / 'other.exe'})


def test_receipt_requires_exact_process_identity_and_finite_mean(tmp_path, monkeypatch):
    request = {'cases': [{'stable_id': 'a'}], 'timesteps': [250, 750], 'qualification': 'product'}
    plan = SimpleNamespace(destination=tmp_path, fingerprint='a' * 64)
    prepared = v.PreparedValidation(plan, tmp_path / 'request.json', 'b' * 64, request)
    (tmp_path / 'work').mkdir()
    value = {'schema_version': 1, 'kind': 'sdxl_heldout_validation_result',
        'profile': v.PROFILE, 'request_sha256': prepared.request_sha256,
        'qualification': 'product',
        'process_fingerprint': plan.fingerprint, 'metric': 'epsilon_denoising_mse',
        'timesteps': [250, 750], 'values': [{'stable_id': 'a', 'mse_by_timestep': [1.0, 3.0]}],
        'mean_mse': 2.0, 'elapsed_seconds': 1.25, 'peak_cuda_memory_bytes': 1024}
    (tmp_path / 'work' / v.RESULT_NAME).write_bytes(_bytes(value))
    reservation = {'process_fingerprint': plan.fingerprint}
    monkeypatch.setattr(v.TrainingProcessService, '_receipt', lambda selected: reservation)
    rows = [{'state': 'reserved', 'details': {'plan': reservation.copy(),
             'fingerprint': v._digest(reservation)}},
            {'state': 'exited_unverified', 'details': {'tree_stopped': True, 'exit_code': 0}}]
    monkeypatch.setattr(v, 'TrainingRunJournal', lambda path: SimpleNamespace(read=lambda: (rows, 'c' * 64)))
    rechecked = []
    monkeypatch.setattr(v, '_current_inputs', rechecked.append)
    outcome = SimpleNamespace(tree_stopped=True, status='exited_unverified', exit_code=0, journal_tip='c' * 64)
    assert v.read_retained_report(prepared, outcome.journal_tip)['mean_mse'] == 2.0
    assert rechecked == []
    with monkeypatch.context() as changed:
        journal_tips = iter(('c' * 64, 'd' * 64))
        changed.setattr(v, 'TrainingRunJournal', lambda path:
            SimpleNamespace(read=lambda: (rows, next(journal_tips))))
        with pytest.raises(v.TrainingValidationError, match='validation_process_changed'):
            v.read_retained_report(prepared, outcome.journal_tip)
    with pytest.raises(v.TrainingValidationError, match='validation_process_changed'):
        v.read_retained_report(prepared, 'e' * 64)
    assert v.read_report(prepared, outcome)['mean_mse'] == 2.0
    assert rechecked == [request]
    rows[0]['details']['plan']['process_fingerprint'] = 'd' * 64
    with pytest.raises(v.TrainingValidationError, match='validation_process_changed'):
        v.read_report(prepared, outcome)
    rows[0]['details']['plan'] = reservation.copy()
    for details in ({'tree_stopped': True, 'exit_code': 1}, {'tree_stopped': False, 'exit_code': 0}):
        rows[-1]['details'] = details
        with pytest.raises(v.TrainingValidationError, match='validation_process_changed'):
            v.read_report(prepared, outcome)
    rows[-1]['details'] = {'tree_stopped': True, 'exit_code': 0}
    value['mean_mse'] = float('nan')
    (tmp_path / 'work' / v.RESULT_NAME).write_bytes(b'{}')
    with pytest.raises(v.TrainingValidationError):
        v.read_report(prepared, outcome)
    outcome.tree_stopped = False
    with pytest.raises(v.TrainingValidationError, match='validation_process_unverified'):
        v.read_report(prepared, outcome)


def test_candidate_review_restores_without_product_authority(tmp_path):
    executable = tmp_path / 'python.exe'; executable.write_bytes(b'synthetic-executable')
    request_path = tmp_path / 'heldout-b.validation-request.json'
    request = {'qualification': 'candidate_only', 'cases': [{'stable_id': 'synthetic'}]}
    request_path.write_bytes(_bytes(request))
    plan = TrainingProcessPlan('1' * 32, str(tmp_path), _directory(tmp_path), 'heldout-b',
        (str(executable), '-I', '-S', '-B', '-X', 'utf8', str(v.WORKER), str(request_path)),
        (ProcessInput.capture(executable), ProcessInput.capture(request_path)),
        v._digest(request))
    retained = v.retain_prepared(v.PreparedValidation(plan, request_path, _sha(request_path), request, True))
    restored = v.restore_prepared(retained.review_path, retained.review_sha256)
    assert restored == retained and restored.candidate
    with pytest.raises(v.TrainingValidationError, match='validation_candidate_not_product'):
        v.TrainingValidationService().execute(restored, object(), confirmed_fingerprint=plan.fingerprint)
    request_path.write_bytes(b'{}')
    with pytest.raises(v.TrainingValidationError, match='validation_review_request_changed'):
        v.restore_prepared(retained.review_path, retained.review_sha256)


def test_isolated_worker_bootstraps_its_exact_environment_before_core_imports(tmp_path):
    """The real -I -S entry path must reach invocation validation, without a GPU."""
    import subprocess
    import sys
    code = (
        "import runpy; worker=runpy.run_path(" + repr(str(v.WORKER)) + "); "
        "worker['run']('unused.json', native_runner=lambda request: None)"
    )
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-X', 'utf8', '-c', code],
        cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert 'validation_worker_invocation_invalid' in result.stderr
    assert 'ModuleNotFoundError' not in result.stderr


def test_numerical_policy_precedes_dependencies_that_can_initialize_cuda(monkeypatch):
    import builtins
    from core import training_continuation_hooks as hooks
    from core import training_validation_worker as worker
    configured = []
    torch = object()
    monkeypatch.setattr(hooks, 'prepare_environment', lambda: None)
    monkeypatch.setattr(hooks, 'configure_torch', lambda actual: configured.append(actual))
    original = builtins.__import__
    class NativeBoundary(Exception):
        pass
    def selected_import(name, *args, **kwargs):
        if name == 'numpy':
            return object()
        if name == 'torch':
            return torch
        if name in {'transformers', 'diffusers', 'library', 'networks'}:
            assert configured == [torch], 'A dependency reached CUDA before numerical policy'
            raise NativeBoundary()
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', selected_import)
    with pytest.raises(NativeBoundary):
        worker._native_values({'native': {'environment_root': 'synthetic-env', 'source_root': 'synthetic-source'}})


def test_qualifier_cli_uses_candidate_owner_and_retains_no_product_claim(tmp_path, monkeypatch, capsys):
    from tools import qualify_training_validation as qualifier
    plan = SimpleNamespace(command=(str(tmp_path / 'python.exe'),), fingerprint='a' * 64)
    monkeypatch.setattr(qualifier, 'restore_review', lambda *a: (plan, {'process': {'inventories': []}}))
    monkeypatch.setattr(qualifier, '_stopped', lambda plan: (object(), object()))
    monkeypatch.setattr(qualifier, '_model', lambda *a: object())
    monkeypatch.setattr(qualifier, '_inventories', lambda contract: {})
    seen = []
    prepared = SimpleNamespace(plan=SimpleNamespace(fingerprint='b' * 64, timeout_seconds=1200),
        request={'cases': [{'stable_id': 'synthetic-a'}, {'stable_id': 'synthetic-b'}], 'timesteps': [250, 750],
                 'model_origin': {'kind': 'anchored_checkpoint_export'}},
        review_path=tmp_path / 'retained.json', review_sha256='c' * 64)
    class Service:
        def prepare_candidate(self, *a, **k):
            seen.append('prepare_candidate'); return prepared
        def run_candidate(self, *a, **k):
            seen.append('run_candidate')
            return v.TrainingValidationOutcome('candidate_complete', '', report={
                'values': [{'stable_id': 'synthetic'}], 'mean_mse': 0.25,
                'elapsed_seconds': 2.0, 'peak_cuda_memory_bytes': 1024})
    options = SimpleNamespace(review=tmp_path / 'review.json', review_sha='d' * 64,
        root=tmp_path, name='heldout-c')
    assert qualifier.run_candidate(options, service=Service(), jobs=object()) == 0
    assert seen == ['prepare_candidate', 'run_candidate']
    printed = capsys.readouterr().out
    assert 'candidate_only' not in printed and '"product_readiness":false' in printed
    assert str(prepared.review_path).replace('\\', '\\\\') in printed


def test_native_profile_requires_exact_canonical_candidate_evidence(tmp_path, monkeypatch):
    evidence_path = tmp_path / 'training_validation_evidence.json'
    profile_path = tmp_path / 'training_validation_profile.json'
    monkeypatch.setattr(v, 'EVIDENCE_FILE', evidence_path)
    monkeypatch.setattr(v, 'PROFILE_FILE', profile_path)
    h = 'a' * 64
    worker_sha, evaluator_sha = _sha(v.WORKER), _sha(v.__file__)
    evidence = {'schema_version': 1, 'kind': 'sdxl_heldout_validation_native_evidence',
        'profile': v.PROFILE, 'worker_sha256': worker_sha, 'evaluator_sha256': evaluator_sha,
        'owned_code_sha256': {name: _sha(path) for name, path in v.OWNED_NATIVE_CODE.items()},
        'source_revision': 'synthetic-source', 'runtime_profile': 'synthetic-runtime',
        'source_inventory_sha256': h, 'environment_inventory_sha256': h,
        'python_base_inventory_sha256': h, 'package_fingerprint': h,
        'base_sha256': h, 'output_sha256': h, 'request_sha256': h,
        'process_fingerprint': h, 'process_journal_tip': h,
        'input_verification_sha256': [h] * 3, 'report_sha256': h,
        'candidate_status': 'candidate_complete', 'qualification': 'candidate_only',
        'tree_stopped': True, 'sample_count': 2, 'timesteps': [250, 750],
        'mean_mse': 0.5, 'elapsed_seconds': 1.0, 'peak_cuda_memory_bytes': 1024,
        'negative_cases': {key: True for key in ('empty_split', 'changed_model',
            'changed_package', 'changed_tokenizer', 'nonfinite_measurement',
            'corrupt_report', 'cancelled_tree_stopped')}}
    evidence_path.write_bytes(_bytes(evidence))
    profile = {'schema_version': 1, 'kind': 'sdxl_heldout_validation_qualification',
        'profile': v.PROFILE, 'worker_sha256': worker_sha, 'evaluator_sha256': evaluator_sha,
        'native_evidence_sha256': _sha(evidence_path)}
    profile_path.write_bytes(_bytes(profile))
    assert v.qualified_profile()['native_evidence'] == evidence
    evidence['negative_cases']['changed_model'] = False
    evidence_path.write_bytes(_bytes(evidence))
    profile['native_evidence_sha256'] = _sha(evidence_path)
    profile_path.write_bytes(_bytes(profile))
    with pytest.raises(v.TrainingValidationError, match='validation_native_evidence_invalid'):
        v.qualified_profile()


def test_qualifier_evidence_draft_stays_non_admitting(tmp_path, monkeypatch, capsys):
    from tools import qualify_training_validation as qualifier
    work = tmp_path / 'run' / 'work'; work.mkdir(parents=True)
    (work / v.RESULT_NAME).write_bytes(b'synthetic-retained-report')
    native = {key: 'a' * 64 for key in ('source_inventory_sha256',
        'environment_inventory_sha256', 'python_base_inventory_sha256')}
    native.update(source_revision='synthetic-source', runtime_profile='synthetic-runtime')
    request = {'native': native, 'package_fingerprint': 'a' * 64,
        'base_sha256': 'a' * 64, 'model_sha256': 'b' * 64}
    owned = [v.WORKER, Path(v.__file__), *v.OWNED_NATIVE_CODE.values()]
    prepared = SimpleNamespace(candidate=True, request=request, request_sha256='c' * 64,
        plan=SimpleNamespace(destination=work.parent, fingerprint='d' * 64,
            inputs=tuple(SimpleNamespace(path=str(path), sha256=_sha(path)) for path in owned)))
    report = {'values': [{}, {}], 'timesteps': [250, 750], 'mean_mse': 0.5,
        'elapsed_seconds': 1.0, 'peak_cuda_memory_bytes': 1024}
    outcome = v.TrainingValidationOutcome('candidate_complete', '',
        SimpleNamespace(journal_tip='e' * 64), report)
    monkeypatch.setattr(qualifier, 'restore_prepared', lambda *a: prepared)
    monkeypatch.setattr(qualifier, 'TrainingValidationService', lambda: SimpleNamespace(recover=lambda item: outcome))
    monkeypatch.setattr(qualifier, 'verified_receipt_hashes', lambda plan: ['f' * 64] * 3)
    assert qualifier.evidence_draft(SimpleNamespace(review='x', review_sha='a' * 64)) == 0
    value = json.loads(capsys.readouterr().out)
    assert value['candidate_status'] == 'candidate_complete'
    assert value['negative_cases']['changed_model'] is False
    assert value['sample_count'] == 2 and value['report_sha256'] == _sha(work / v.RESULT_NAME)


def test_canonical_validation_role_package_byte_tamper_is_refused(tmp_path):
    from PIL import Image
    from core import (CandidateOverride, ImageRecord, LibraryImageIdentity, TagDatabase,
        TrainingCandidateSelectionService, TrainingGoal, TrainingPackageService,
        TrainingPermissionDisposition)
    images, identities = [], {}
    for index in range(4):
        image = tmp_path / 'library' / f'synthetic-{index}.png'
        image.parent.mkdir(parents=True, exist_ok=True)
        Image.new('RGB', (768, 896), (index * 20, 40, 80)).save(image)
        record = ImageRecord(image)
        record.annotation.sdxl_tags = ['hero', f'pose_{index}']
        record.modified = True; record.save_sidecar(force=True)
        images.append(image)
        identities[image] = LibraryImageIdentity('personal', image.name)
    selection = TrainingCandidateSelectionService(TagDatabase(tmp_path / 'tags.json'))
    candidate = selection.plan(images, TrainingGoal('Teach hero', kind='character',
        base_model_id='sha256:' + 'a' * 64), identities=identities)
    candidate = selection.apply_permission_disposition(candidate,
        TrainingPermissionDisposition('proceed', 'Synthetic reviewed scope.', True))
    overrides = {item.stable_id: CandidateOverride('include', 'Synthetic held-out review.',
        'validation' if index >= 2 else 'training')
        for index, item in enumerate(candidate.candidates)}
    candidate = TrainingCandidateSelectionService.apply_overrides(candidate, overrides)
    service = TrainingPackageService(TagDatabase(tmp_path / 'tags.json'))
    parent = tmp_path / 'exports'; parent.mkdir()
    preview = service.preview(candidate, parent / 'heldout-package')
    assert preview.ready, preview.issues
    published = service.apply(preview, preview.decision.execution())
    assert published.verification.valid
    verification = service.verify(published.destination)
    cases = v._cases(verification, 'a' * 64)
    assert len(cases) == 2
    model = tmp_path / 'model.safetensors'; model.write_bytes(b'synthetic-model')
    base = tmp_path / 'base.safetensors'; base.write_bytes(b'synthetic-base')
    request = {'package_path': str(published.destination),
        'package_fingerprint': verification.package_fingerprint,
        'training_process_fingerprint': 'a' * 64, 'cases': list(cases),
        'model_path': str(model), 'model_sha256': _sha(model),
        'base_path': str(base), 'base_sha256': _sha(base), 'tokenizers': []}
    v._current_inputs(request)
    target = published.destination / cases[0]['image_path']
    target.write_bytes(b'altered-synthetic-validation-image')
    assert not service.verify(published.destination).valid
    with pytest.raises(v.TrainingValidationError, match='validation_package_changed'):
        v._current_inputs(request)


@pytest.mark.skipif(os.name != 'nt', reason='Windows process-tree owner')
def test_candidate_cancel_stops_owned_synthetic_child_tree(tmp_path):
    """Structural evaluator-service cancellation; no model/GPU work executes."""
    fixture = Path(__file__).with_name('training_process_fixture.py')
    root = tmp_path / 'evaluation-jobs'; root.mkdir()
    request_path = root / 'heldout-c.validation-request.json'
    request = {'qualification': 'candidate_only', 'kind': 'synthetic-evaluator-payload'}
    request_path.write_bytes(_bytes(request))
    process = TrainingProcessService(); jobs = BackgroundJobManager()
    plan = process.prepare(root, 'heldout-c', (sys.executable, '-I', '-S', str(fixture), 'child'),
        inputs=(fixture, request_path), preview_fingerprint=v._digest(request), timeout_seconds=30)
    prepared = v.PreparedValidation(plan, request_path, _sha(request_path), request, True)
    results = []
    thread = threading.Thread(target=lambda: results.append(v.TrainingValidationService(
        process=process).run_candidate(prepared, jobs, confirmed_fingerprint=plan.fingerprint)), daemon=True)
    try:
        thread.start()
        deadline = time.monotonic() + 15
        while not (plan.destination / 'work' / 'child.pid').exists() and time.monotonic() < deadline:
            time.sleep(.02)
        assert (plan.destination / 'work' / 'child.pid').exists()
        assert WindowsTrainingJob.active_named(plan.owner_name) >= 2
        jobs.cancel(jobs.active()[0].id)
        thread.join(15)
        assert not thread.is_alive()
        assert len(results) == 1 and results[0].status == 'cancelled'
        assert results[0].process.tree_stopped
        assert WindowsTrainingJob.active_named(plan.owner_name) == 0
    finally:
        jobs.shutdown(wait=False)
