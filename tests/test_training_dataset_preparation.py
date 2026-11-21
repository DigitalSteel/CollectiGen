"""Generated-only package admission, replica and contained helper checks."""
from dataclasses import asdict
import json
from pathlib import Path

import pytest

from core import training_dataset_preparation as selected
from core import training_dataset_binding as binding
from core.training_adapter_preview import SdxlLoraRecipe
from core.training_package import TrainingPackageService
from core.background_jobs import BackgroundJobManager
from training_adapter_fixtures import adapter_package
from test_training_runtime_qualification import installation


def package_fixture(tmp_path, *, size=(1024, 1024), mode='RGB', count=3, **options):
    result, _, _ = adapter_package(tmp_path, count=count,
        image_specs=((mode, size, 'PNG'),) * count,
        roles=('training',) * (count - 1) + ('holdout',),
        update_config={'target_model_version': '1.0', 'repeats': 3, 'epochs': 2, 'batch_size': 2, **options})
    package = result.verification
    selection = {'root': str(package.destination), 'package_fingerprint': package.package_fingerprint,
        'manifest_sha256': selected.digest(package.manifest), 'recipe': asdict(SdxlLoraRecipe())}
    return package, selection


def test_nested_configuration_admission_and_exact_replica(tmp_path):
    package, selection = package_fixture(tmp_path)
    report = binding.inspect_package(selection)
    assert report['status'] == 'admitted'
    assert report['summary']['epoch_exposures'] == 6
    assert report['summary']['epochs_planned'] == 2
    assert report['summary']['evaluation_images'] == 1
    replica = binding.prepare_replica(selection, report['summary'], tmp_path / 'replica')
    original = {p.relative_to(package.destination): p.read_bytes() for p in package.destination.rglob('*') if p.is_file()}
    assert {p.relative_to(replica): p.read_bytes() for p in replica.rglob('*') if p.is_file()} == original
    assert binding.verify_package(selection).manifest == package.manifest


@pytest.mark.parametrize('kind', ['manifest', 'artifact'])
def test_replica_refuses_growth_after_open_without_copying_extra_bytes(tmp_path, kind):
    package, selection = package_fixture(tmp_path)
    name = (selected.generated.MANIFEST if kind == 'manifest'
            else package.manifest['artifacts'][0]['path'])
    source = package.destination / name
    original_size = source.stat().st_size
    replica = tmp_path / 'replica'
    target = replica / name
    grew = False

    def grow_during_copy():
        nonlocal grew
        if not grew and target.exists():
            with source.open('ab') as handle:
                handle.write(b'unexpected growth')
            grew = True
        return False

    with pytest.raises(ValueError, match='dataset_replica_changed'):
        binding.prepare_replica(selection, selected.assess_manifest(package.manifest),
                                replica, should_cancel=grow_during_copy)
    assert grew
    assert target.stat().st_size == original_size


@pytest.mark.parametrize('size,mode,options,hold', [
    ((777, 513), 'RGB', {}, 'crop_conflict'),
    ((512, 768), 'RGBA', {}, 'alpha_loss'),
    ((2048, 2048), 'RGB', {}, 'pixel_preservation_unmeasured'),
    ((1024, 1024), 'RGB', {'allow_upscale': True}, 'dataset_recipe_unmeasured'),
    ((1024, 1024), 'RGB', {'batch_size': 8}, 'dataset_scope_exceeded'),
])
def test_policy_holds_do_not_create_a_replica(tmp_path, size, mode, options, hold):
    package, selection = package_fixture(tmp_path, size=size, mode=mode, **options)
    report = binding.inspect_package(selection)
    assert report['status'] == 'held' and report['summary']['holds'][hold]
    with pytest.raises(ValueError):
        binding.prepare_replica(selection, report['summary'], tmp_path / 'replica')
    assert not (tmp_path / 'replica').exists()


def test_work_budget_holds_before_copy(tmp_path, monkeypatch):
    package, selection = package_fixture(tmp_path)
    monkeypatch.setattr(selected, 'MAX_PIXEL_SAMPLES', 1024 * 1024)
    summary = selected.assess_manifest(package.manifest)
    assert summary['holds']['dataset_work_budget_exceeded']
    with pytest.raises(ValueError):
        binding.prepare_replica(selection, summary, tmp_path / 'replica')
    assert not (tmp_path / 'replica').exists()


@pytest.mark.parametrize('fault', ['source', 'expected_manifest', 'summary', 'added'])
def test_stale_package_or_admission_cannot_prepare(tmp_path, fault):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    if fault == 'source':
        (package.destination / package.manifest['package_plan']['items'][0]['caption_path']).write_text('changed\n', encoding='utf-8')
    elif fault == 'expected_manifest':
        selection['manifest_sha256'] = '0' * 64
    elif fault == 'summary':
        summary['epoch_exposures'] += 1
    else:
        (package.destination / 'unexpected.txt').write_text('generated', encoding='utf-8')
    with pytest.raises(ValueError):
        binding.prepare_replica(selection, summary, tmp_path / 'replica')
    assert not (tmp_path / 'replica').exists()


def test_dataset_verification_bounds_package_growth_after_manifest_read(tmp_path, monkeypatch):
    package, selection = package_fixture(tmp_path)
    size_budget = sum(row['size'] for row in package.manifest['artifacts'])
    monkeypatch.setattr(selected, 'MAX_PACKAGE_BYTES', size_budget)
    caption_path = package.destination / package.manifest['package_plan']['items'][0]['caption_path']
    verify = TrainingPackageService.verify
    observed = []

    def grow_before_verify(service, root, **kwargs):
        caption_path.write_bytes(b'x' * (size_budget + 1))
        result = verify(service, root, **kwargs)
        observed.extend(result.issues)
        return result

    monkeypatch.setattr(TrainingPackageService, 'verify', grow_before_verify)
    with pytest.raises(ValueError, match='package_unavailable_or_changed'):
        binding.verify_package(selection)
    assert any('byte limit exceeded' in issue for issue in observed), observed
    assert caption_path.stat().st_size == size_budget + 1


def test_contained_profile_does_not_read_selected_package_on_controller(tmp_path, monkeypatch):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    root = tmp_path / 'runs'; root.mkdir()
    original_open = Path.open
    def guarded_open(path, *args, **kwargs):
        assert not path.is_relative_to(package.destination), 'Controller read selected data'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', guarded_open)
    jobs = BackgroundJobManager()
    try:
        report = binding.ContainedDatasetPreparationService().check(selection, summary, root, jobs)
        assert not jobs.active()
    finally:
        jobs.shutdown()
    assert report['status'] == 'admitted'
    assert report['summary'] == summary
    assert report['selected_dataset_verified'] is report['execution_ready'] is False
    assert len(report['preflight_receipt_sha256']) == 64


@pytest.mark.parametrize('fault', ['selected', 'offline', 'epochs', 'counts', 'extra'])
def test_preparation_receipt_does_not_overclaim(tmp_path, fault):
    package, selection = package_fixture(tmp_path)
    request = {'binding': selected.binding(selection), 'summary': selected.assess_manifest(package.manifest)}
    report = selected.expected_report(request)
    if fault == 'selected': report['selected_dataset_verified'] = True
    elif fault == 'offline': report['offline_execution_verified'] = True
    elif fault == 'epochs': report['epochs_observed'] = 2
    elif fault == 'counts': report['paired_exposures'] = 7
    else: report['private'] = 'generated marker'
    with pytest.raises(ValueError): selected.validate_report(report, request)


@pytest.mark.parametrize('name', ['../outside.png', '/absolute.png', 'images/../outside.png',
    'images\\outside.png', 'images/outside.png:stream', 'images//outside.png'])
def test_manifest_paths_are_rejected_before_artifact_access(tmp_path, monkeypatch, name):
    package, selection = package_fixture(tmp_path)
    manifest = package.manifest
    manifest['artifacts'][0]['path'] = name
    selection['manifest_sha256'] = selected.digest(manifest)
    (package.destination / selected.generated.MANIFEST).write_bytes(selected.canonical(manifest))
    from PIL import Image
    monkeypatch.setattr(Image, 'open', lambda *a, **k: pytest.fail('Artifact access before path validation'))
    with pytest.raises(ValueError, match='dataset_path_invalid'):
        binding.verify_package(selection)


def test_image_header_budget_precedes_decode_and_shared_verifier(tmp_path, monkeypatch):
    package, selection = package_fixture(tmp_path)
    from PIL import Image
    class OversizedHeader:
        size = (8192, 8192)
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def load(self): pytest.fail('Decoded image outside the work budget')
    monkeypatch.setattr(Image, 'open', lambda *a: OversizedHeader())
    with pytest.raises(ValueError, match='dataset_scope_exceeded'):
        binding.verify_package(selection)


def test_cancelled_replica_refuses_before_creating_destination(tmp_path):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    replica = tmp_path / 'cancelled-replica'
    with pytest.raises(InterruptedError, match='verification was cancelled'):
        binding.prepare_replica(selection, summary, replica, should_cancel=lambda: True)
    assert not replica.exists()
    assert binding.verify_package(selection).manifest == package.manifest


def test_cancelled_replica_preserves_original_and_owned_partial(tmp_path):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    replica = tmp_path / 'cancelled-replica'

    def cancel():
        return (replica / selected.generated.MANIFEST).is_file()

    with pytest.raises(InterruptedError):
        binding.prepare_replica(selection, summary, replica, should_cancel=cancel)
    assert replica.is_dir()
    assert binding.verify_package(selection).manifest == package.manifest


@pytest.mark.parametrize('fault', ['bytes', 'membership'])
def test_copy_readback_rejects_changed_replica(tmp_path, monkeypatch, fault):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    from core.training_package import TrainingPackageService
    original = TrainingPackageService.verify
    replica = tmp_path / 'replica'
    def verify(service, destination, *args, **kwargs):
        if Path(destination) == replica:
            name = 'unexpected.txt' if fault == 'membership' else package.manifest['package_plan']['items'][0]['caption_path']
            (replica / name).write_text('generated changed data\n', encoding='utf-8')
        return original(service, destination, *args, **kwargs)
    monkeypatch.setattr(TrainingPackageService, 'verify', verify)
    with pytest.raises(ValueError, match='dataset_replica_changed'):
        binding.prepare_replica(selection, summary, replica)
    assert original(TrainingPackageService(), package.destination).valid


@pytest.mark.parametrize('fault', ['success', 'original_changed', 'native_held', 'admission_held'])
def test_facade_requires_current_original_and_native_receipt(tmp_path, monkeypatch, fault):
    package, selection = package_fixture(tmp_path)
    summary = selected.assess_manifest(package.manifest)
    service = binding.ContainedDatasetPreparationService()
    calls = []
    def check(*args, **kwargs):
        calls.append('check')
        reason = 'package_unavailable_or_changed' if (fault == 'original_changed' and len(calls) > 1) or fault == 'admission_held' else 'admitted'
        return selected.profile_report(selected.binding(selection), summary if reason == 'admitted' else None, reason)
    destination = tmp_path / 'prepared'; destination.mkdir()
    def qualify(*args, **kwargs):
        calls.append('native')
        descriptor = kwargs['selected_dataset']
        assert selected.read_selection(descriptor['memory']) == selection
        value = {'status': 'held' if fault == 'native_held' else 'parser_checked',
            'package_preparation_verified': fault != 'native_held',
            'dataset_preparation_checks': selected.expected_report(descriptor)}
        return value, destination
    monkeypatch.setattr(service, 'check', check)
    monkeypatch.setattr(service, 'qualify', qualify)
    original_open = Path.open
    def guarded_open(path, *args, **kwargs):
        assert not path.is_relative_to(package.destination), 'Controller read selected data'
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', guarded_open)
    report, _ = service.prepare_package(package, SdxlLoraRecipe(), 'unused', 'unused', 'unused', tmp_path / 'runs', None)
    assert calls == (['check'] if fault == 'admission_held' else ['check', 'native', 'check'])
    assert report['package_preparation_verified'] is (fault == 'success')
    assert not any(report[key] for key in ('selected_dataset_verified', 'model_compatibility_verified',
        'offline_execution_verified', 'runtime_code_verified', 'execution_ready'))
    if fault == 'original_changed':
        assert report['reason'] == 'package_changed_after_preparation'
        # The inner receipt is historical evidence about the immutable replica;
        # only the outer gate binds it to the current original package.
        assert report['runtime_check']['package_preparation_verified'] is True


def test_verifier_snapshot_binds_transitive_code_and_excludes_non_code(tmp_path, monkeypatch):
    import io
    import zipfile
    folder = tmp_path / 'core'; folder.mkdir()
    (folder / 'training_dataset_binding.py').write_text('# generated primary', encoding='utf-8')
    (folder / 'dependency.py').write_text('# generated dependency A', encoding='utf-8')
    (folder / 'private.json').write_text('generated excluded marker', encoding='utf-8')
    (tmp_path / 'version.py').write_text('VERSION="generated"', encoding='utf-8')
    monkeypatch.setattr(binding, '__file__', str(folder / 'training_dataset_binding.py'))
    first = binding.verification_bundle()
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert set(archive.namelist()) == {'_collectigen_package_code/training_dataset_binding.py',
            '_collectigen_package_code/dependency.py', 'version.py'}
        assert archive.read('_collectigen_package_code/dependency.py') == b'# generated dependency A'
    (folder / 'dependency.py').write_text('# generated dependency B', encoding='utf-8')
    assert first != binding.verification_bundle()


@pytest.mark.parametrize("oversized", ["dependency.py", "version.py"])
def test_verifier_snapshot_rejects_over_budget_source_before_open(tmp_path, monkeypatch, oversized):
    folder = tmp_path / "core"
    folder.mkdir()
    dependency = folder / "dependency.py"
    version = tmp_path / "version.py"
    dependency.write_bytes(b"#abc")
    version.write_bytes(b"#abc")
    rejected = dependency if oversized == dependency.name else version
    rejected.write_bytes(b"#abcdef")
    monkeypatch.setattr(binding, "__file__", str(folder / "training_dataset_binding.py"))
    monkeypatch.setattr(binding, "MAX_VERIFIER_SOURCE_BYTES", 6 if rejected == dependency else 10)
    original_open = binding.os.open

    def guard_open(path, *args, **kwargs):
        assert Path(path) != rejected
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(binding.os, "open", guard_open)
    with pytest.raises(ValueError, match="byte limit"):
        binding.verification_bundle()


def test_contained_preparation_binds_three_inventories_without_controller_package_reads(installation, tmp_path, monkeypatch):
    from core import training_preflight as preflight
    from core import training_runtime_qualification as runtime
    from test_training_preflight import fixture_base

    captured_inputs = []
    original_prepare = preflight.TrainingProcessService.prepare

    def capture_prepare(self, *args, **kwargs):
        captured_inputs.extend(kwargs["inputs"])
        return original_prepare(self, *args, **kwargs)

    monkeypatch.setattr(preflight.TrainingProcessService, "prepare", capture_prepare)
    _, source, environment, root, _ = installation
    base = fixture_base(installation, tmp_path)
    # The production catalog lives in the allowed project tools directory.
    # Keep the fixture catalog within one of this test's explicit read roots.
    catalog = source / 'generated-catalog.json'
    catalog.write_bytes(runtime.CATALOG.read_bytes())
    monkeypatch.setattr(runtime, 'CATALOG', catalog)
    package, selection = package_fixture(tmp_path)
    memory = selected.SelectionMemory(selection)
    jobs = BackgroundJobManager()
    original_open, original_stat = Path.open, Path.stat
    scopes = (source, environment, base, package.destination)
    def guarded(function):
        def invoke(path, *args, **kwargs):
            # The synthetic catalog is a controller-authored explicit code
            # input. Permit its own identity chain, never another selected file.
            if path == catalog or (function is original_stat and path in catalog.parents):
                return function(path, *args, **kwargs)
            assert not any(path.is_relative_to(scope) for scope in scopes), 'Controller inspected selected data/software'
            return function(path, *args, **kwargs)
        return invoke
    try:
        with monkeypatch.context() as guard:
            guard.setattr(Path, 'open', guarded(original_open))
            guard.setattr(Path, 'stat', guarded(original_stat))
            inspection, plan, request, receipt = preflight.ContainedRuntimeQualificationService().preflight(
                source, environment, root, jobs, prepare=True, python_base=base,
                selected_dataset={'memory': memory.descriptor, 'binding': selected.binding(selection),
                    'summary': selected.assess_manifest(package.manifest)})
        assert runtime.ROOT / 'core/training_source_loader.py' in captured_inputs
        assert inspection.probe_ready and request['schema_version'] == 11
        assert len(plan.inventories) == 3 and plan.timeout_seconds == 300
        assert Path(request['dataset_preparation']['code_bundle']).read_bytes() == runtime.dataset_preparation_bundle()
        replica = Path(request['dataset_preparation']['package'])
        assert replica != package.destination and plan.inventories[2].root == str(replica)
        assert all(preflight.SoftwareInventoryService.load(item.root, item.manifest_path).fingerprint == item.manifest_sha256 for item in plan.inventories)
        assert binding.verify_package(selection).manifest == package.manifest
        # Durable parser metadata contains only the owned replica and hashes.
        assert str(package.destination).encode() not in runtime._bytes(request)
        assert str(package.destination).encode() not in runtime._bytes(receipt)
        assert not jobs.active()
    finally:
        memory.close(); jobs.shutdown()
