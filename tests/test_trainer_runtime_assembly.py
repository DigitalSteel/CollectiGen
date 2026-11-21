"""Synthetic standalone tar/wheel assembly and retained-failure checks."""
import base64
from dataclasses import replace
import io
from pathlib import Path
import tarfile
import zipfile

import pytest

from core.trainer_runtime_acquisition import RuntimeAcquisitionPlan, TrainerRuntimeAcquisition
from core.trainer_runtime_assembly import TrainerRuntimeAssembly, _Names
from core.trainer_environment import TrainerEnvironmentError
from core.training_file_inventory import FileInventoryError, SoftwareInventoryService
from test_trainer_runtime_acquisition import acquire, digest, plan_data


def python_archive(extra=()):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz', format=tarfile.PAX_FORMAT) as archive:
        for name, raw in [('python/python.exe', b'Not an executable. Synthetic fixture only.'),
                          ('python/LICENSE.txt', b'Python license'),
                          ('python/Lib/os.py', b'# synthetic standard library'), *extra]:
            info = tarfile.TarInfo(name)
            if isinstance(raw, bytes):
                info.size = len(raw); archive.addfile(info, io.BytesIO(raw))
            else:
                info.type = raw[1]; info.linkname = 'python/python.exe'; archive.addfile(info)
    return buffer.getvalue()


def wheel_archive(extra=(), *, missing_record=False, corrupt_record=False, metadata_name='torch', special=None, wheel_tag='py3-none-any'):
    files = [('torch/__init__.py', b'# synthetic package'),
        ('torch-2.7.1.dist-info/METADATA', f'Metadata-Version: 2.1\nName: {metadata_name}\nVersion: 2.7.1\n'.encode()),
        ('torch-2.7.1.dist-info/WHEEL', f'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: {wheel_tag}\n'.encode()),
        ('torch-2.7.1.dist-info/LICENSE', b'Torch license'), *extra]
    record = []
    for name, raw in files:
        encoded = base64.urlsafe_b64encode(bytes.fromhex(digest(raw))).rstrip(b'=').decode()
        if corrupt_record and name == 'torch/__init__.py': encoded = 'A' * 43
        record.append(f'{name},sha256={encoded},{len(raw)}\n')
    if not missing_record:
        files.append(('torch-2.7.1.dist-info/RECORD', (''.join(record) + 'torch-2.7.1.dist-info/RECORD,,\n').encode()))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files:
            if special and name == special:
                info = zipfile.ZipInfo(name); info.create_system = 3; info.external_attr = 0o120777 << 16
                archive.writestr(info, raw)
            else: archive.writestr(name, raw)
    return buffer.getvalue()


def candidate(tmp_path, *, python=None, wheel=None):
    python = python or python_archive(); wheel = wheel or wheel_archive()
    source = tmp_path / 'source'; source.mkdir()
    (source / 'LICENSE.md').write_bytes(b'license')
    (source / 'sdxl_train_network.py').write_bytes(b'# synthetic trainer source; never executed')
    inventory = SoftwareInventoryService().capture(source)
    manifest = tmp_path / 'source-inventory.json'; SoftwareInventoryService.save(inventory, manifest)
    data = plan_data(tmp_path, python, wheel); data['source_inventory']['sha256'] = digest(manifest.read_bytes())
    plan = RuntimeAcquisitionPlan.from_dict(data)
    downloaded, _ = acquire(TrainerRuntimeAcquisition(plan), payloads={'python.tar.gz': python, 'torch-2.7.1-py3-none-any.whl': wheel})
    return TrainerRuntimeAssembly(plan), downloaded, source


def assemble(value, downloaded, source, name='assembly', **kwargs):
    return value.assemble(downloaded, Path(value.plan.payload()['candidate_workspace']) / name,
        source_root=source, confirmed_fingerprint=value.plan.fingerprint, storage_usage=lambda: 0, **kwargs)


def test_standalone_layout_has_exact_profile_attribution_and_no_activation(tmp_path):
    value, downloaded, source = candidate(tmp_path)
    result = assemble(value, downloaded, source)
    paths = {row['path'] for row in result.profile.files}
    assert {'python/python.exe', 'environment/Lib/site-packages/torch/__init__.py', 'source/sdxl_train_network.py'} <= paths
    assert result.profile.payload()['python']['executable'] == 'python/python.exe'
    assert result.profile.payload()['trainer']['source_sha256'] == result.manifest()['source_content_sha256']
    assert result.manifest()['declared_source_inventory_sha256'] == value.plan.payload()['source_inventory']['sha256']
    assert result.manifest()['source_sha256_meaning'] == 'canonical relative source content inventory'
    assert len(result.manifest()['remaining_gates']) == 3 and not (result.software_root.parent / 'active.json').exists()
    assert result.software_root.joinpath('source/sdxl_train_network.py').read_bytes() == source.joinpath('sdxl_train_network.py').read_bytes()
    with pytest.raises(FileExistsError): assemble(value, downloaded, source)


def test_headless_exclusions_retain_exact_identities_and_every_notice(tmp_path):
    python = python_archive([('python/Lib/test/fixture.txt', b'test'), ('python/Lib/test/NOTICE.txt', b'test notice'),
                             ('python/Lib/tkinter/dialog.py', b'GUI'), ('python/Lib/logo.png', b'public software image')])
    wheel = wheel_archive([('torch/tests/test_ops.py', b'test'), ('torch/tests/LICENSE.txt', b'test license'),
        ('torch/logo.png', b'public software sample'), ('torch-2.7.1.data/scripts/torchrun.exe', b'console launcher')])
    value, downloaded, source = candidate(tmp_path, python=python, wheel=wheel)
    result = assemble(value, downloaded, source); manifest = result.manifest()
    excluded = {row['archive_path']: row for row in manifest['excluded']}
    assert len(excluded) == 6 and all(len(row['sha256']) == 64 and row['reason'] for row in excluded.values())
    assert excluded['torch-2.7.1.data/scripts/torchrun.exe']['reason'] == 'unused-console-entry-point'
    assert result.software_root.joinpath('python/Lib/test/NOTICE.txt').read_bytes() == b'test notice'
    assert result.software_root.joinpath('environment/Lib/site-packages/torch/tests/LICENSE.txt').read_bytes() == b'test license'
    assert not any(row['path'].endswith('.png') for row in result.profile.files)


@pytest.mark.parametrize('name', ['../outside.py', '/outside.py', 'python/../outside.py', 'python/C:/escape.py', 'python/nul.txt', 'python/Case.py'])
def test_tar_rejects_traversal_reserved_or_colliding_paths(tmp_path, name):
    extra = [(name, b'bad')]
    if name == 'python/Case.py': extra.append(('python/case.py', b'collision'))
    value, downloaded, source = candidate(tmp_path, python=python_archive(extra))
    with pytest.raises(TrainerEnvironmentError): assemble(value, downloaded, source)
    assert not (tmp_path / 'outside.py').exists()
    assert (Path(value.plan.payload()['candidate_workspace']) / 'assembly/failure.json').is_file()


@pytest.mark.parametrize('kind', [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.GNUTYPE_SPARSE])
def test_tar_rejects_links_devices_and_sparse_entries(tmp_path, kind):
    value, downloaded, source = candidate(tmp_path, python=python_archive([('python/linked', ('type', kind))]))
    with pytest.raises(TrainerEnvironmentError): assemble(value, downloaded, source)


def test_bounded_pax_long_names_are_supported(tmp_path):
    path = 'python/Lib/' + 'long_' * 30 + '/module.py'
    value, downloaded, source = candidate(tmp_path, python=python_archive([(path, b'public source')]))
    result = assemble(value, downloaded, source)
    assert result.software_root.joinpath(path).read_bytes() == b'public source'


@pytest.mark.parametrize('fault', ['missing_record', 'corrupt_record', 'metadata', 'link', 'traversal', 'collision', 'data', 'bomb', 'foreign_tag'])
def test_wheel_rejects_incomplete_hashes_identity_links_and_unsafe_layout(tmp_path, fault):
    options = {}; extra = []
    if fault == 'missing_record': options['missing_record'] = True
    elif fault == 'corrupt_record': options['corrupt_record'] = True
    elif fault == 'metadata': options['metadata_name'] = 'different-package'
    elif fault == 'link': options['special'] = 'torch/__init__.py'
    elif fault == 'traversal': extra = [('../escape.py', b'bad')]
    elif fault == 'collision': extra = [('TORCH/__INIT__.py', b'bad')]
    elif fault == 'data': extra = [('torch-2.7.1.data/data/unknown.dat', b'unsupported data')]
    elif fault == 'bomb': extra = [('torch/zeros.dat', b'\0' * (2 * 1024 * 1024))]
    elif fault == 'foreign_tag': options['wheel_tag'] = 'cp311-cp311-manylinux_2_17_x86_64'
    value, downloaded, source = candidate(tmp_path, wheel=wheel_archive(extra, **options))
    with pytest.raises(TrainerEnvironmentError): assemble(value, downloaded, source)
    assert not (tmp_path / 'escape.py').exists()


def test_wheel_purelib_relocation_and_source_inventory_are_preserved(tmp_path):
    value, downloaded, source = candidate(tmp_path, wheel=wheel_archive([('torch-2.7.1.data/purelib/extra.py', b'public source')]))
    result = assemble(value, downloaded, source)
    assert result.software_root.joinpath('environment/Lib/site-packages/extra.py').read_bytes() == b'public source'
    assert any(row['archive_path'] == 'torch-2.7.1.data/purelib/extra.py' for row in result.manifest()['archive_files'])


def test_source_or_acquisition_changes_fail_before_ready_profile(tmp_path):
    value, downloaded, source = candidate(tmp_path)
    (source / 'sdxl_train_network.py').write_bytes(b'changed source')
    with pytest.raises(FileInventoryError): assemble(value, downloaded, source)
    assert not (Path(value.plan.payload()['candidate_workspace']) / 'assembly/profile.json').exists()


def test_changed_archive_is_rejected_and_retained(tmp_path):
    value, downloaded, source = candidate(tmp_path)
    downloaded.paths()['python.tar.gz'].write_bytes(b'changed archive')
    with pytest.raises(TrainerEnvironmentError): assemble(value, downloaded, source)
    assert downloaded.paths()['python.tar.gz'].read_bytes() == b'changed archive'


def test_cancel_preserves_partial_assembly_and_retry_uses_new_destination(tmp_path):
    value, downloaded, source = candidate(tmp_path); stop = False
    def progress(record):
        nonlocal stop
        if record.get('state') == 'assembling': stop = True
    with pytest.raises(InterruptedError): assemble(value, downloaded, source, cancel=lambda: stop, progress=progress)
    previous = Path(value.plan.payload()['candidate_workspace']) / 'assembly'
    assert (previous / 'failure.json').is_file() and not (previous / 'profile.json').exists()
    result = assemble(value, downloaded, source, name='explicit-retry')
    assert result.profile.files and (previous / 'software/python/python.exe').is_file()


def test_wrong_acquisition_plan_or_output_destination_cannot_assemble(tmp_path):
    value, downloaded, source = candidate(tmp_path)
    with pytest.raises(TrainerEnvironmentError, match='another'):
        assemble(value, replace(downloaded, plan_fingerprint='a' * 64), source)
    with pytest.raises(TrainerEnvironmentError, match='workspace'):
        value.assemble(downloaded, tmp_path / 'outside', source_root=source,
            confirmed_fingerprint=value.plan.fingerprint, storage_usage=lambda: 0)


def test_large_inventory_name_validation_is_bounded_without_filesystem_work():
    names = _Names()
    for index in range(10000): names.add(f'software/package_{index}/module.py')
    assert len(names.entries) == 10000
    with pytest.raises(TrainerEnvironmentError, match='collide'): names.add('software/package_9999')


def test_assembled_profile_reuses_environment_and_relocated_pack_health_gate(tmp_path):
    from core.trainer_environment import TrainerEnvironmentService, TrainerHealth
    from core.trainer_environment_pack import TrainerEnvironmentPack
    value, downloaded, source = candidate(tmp_path)
    result = assemble(value, downloaded, source)
    health_calls = []
    def health(root, profile):
        health_calls.append((root, profile.sha256))
        return TrainerHealth(True, 'Injected synthetic health only')
    first = TrainerEnvironmentService(tmp_path / 'managed-a', result.profile, health_probe=health)
    generation = first.install(result.software_root)
    pack = tmp_path / 'software-pack.zip'
    TrainerEnvironmentPack(first).export(generation.generation_id, pack)
    relocated = TrainerEnvironmentService(tmp_path / 'managed-b', result.profile, health_probe=health)
    imported = TrainerEnvironmentPack(relocated).import_pack(pack)
    assert len(health_calls) == 2 and health_calls[0][0] != health_calls[1][0]
    assert imported.profile_sha256 == result.profile.sha256 and imported.execution_ready is False
    assert not (relocated.root / 'active.json').exists()
