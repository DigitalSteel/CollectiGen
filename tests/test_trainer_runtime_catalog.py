"""Portable content catalogs retain local confirmation and freshness checks."""
from copy import deepcopy
import os
from pathlib import Path

import pytest

from core.trainer_environment import TrainerEnvironmentError
from core.trainer_runtime_acquisition import RuntimeAcquisitionError, RuntimeAcquisitionPlan, TrainerRuntimeAcquisition
from core.trainer_runtime_assembly import TrainerRuntimeAssembly
from core.trainer_runtime_catalog import RuntimeSoftwareCatalog
from core.training_file_inventory import FileInventoryError, SoftwareInventoryService
from test_trainer_runtime_acquisition import acquire
from test_trainer_runtime_assembly import assemble, candidate


def catalog_for(value, source):
    inventory = SoftwareInventoryService.load(source, value.plan.payload()['source_inventory']['path'])
    return RuntimeSoftwareCatalog.from_plan(value.plan, [
        {'path': name, 'size_bytes': identity[2], 'sha256': sha} for name, identity, sha in inventory.files])


def relocated_source(source, destination):
    destination.mkdir(parents=True)
    for name in ('LICENSE.md', 'sdxl_train_network.py'):
        path = destination / name; path.write_bytes((source / name).read_bytes())
        os.utime(path, ns=(1700000000000000000, 1700000000000000000))
    return destination


def bound(catalog, root, source):
    return catalog.installation_plan(destination=root / 'artifacts', candidate_workspace=root / 'candidates',
        source_root=source, storage_budget_bytes=1024 ** 3, storage_scope='Synthetic local installation')


def test_catalog_has_no_local_paths_and_local_reviews_remain_distinct(tmp_path):
    value, _, source = candidate(tmp_path)
    catalog = catalog_for(value, source)
    assert str(tmp_path).encode() not in catalog._canonical
    first = bound(catalog, tmp_path / 'machine-a', source)
    second = bound(catalog, tmp_path / 'machine-b', tmp_path / 'copied-source')
    assert first.fingerprint != second.fingerprint
    assert first.payload()['catalog_sha256'] == second.payload()['catalog_sha256'] == catalog.fingerprint
    assert first.payload()['source_inventory'] is None and first.payload()['source_root'] == str(source)
    catalog.validate_plan(first); catalog.validate_plan(second)
    with pytest.raises(RuntimeAcquisitionError, match='Confirm'): second.confirm(first.fingerprint)


def test_two_roots_produce_identical_profiles_with_distinct_fresh_receipts(tmp_path, monkeypatch):
    value, downloaded, source = candidate(tmp_path)
    catalog = catalog_for(value, source)
    original = assemble(value, downloaded, source)
    copied = relocated_source(source, tmp_path / 'other-machine/source')
    plan = bound(catalog, tmp_path / 'other-machine', copied)
    portable_download, calls = acquire(TrainerRuntimeAcquisition(plan), offline_artifacts=downloaded.paths())
    assert not calls
    legacy_manifest = Path(value.plan.payload()['source_inventory']['path'])
    path_open = Path.open
    def no_developer_manifest(path, *args, **kwargs):
        assert path != legacy_manifest, 'Portable assembly read developer filesystem evidence'
        return path_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', no_developer_manifest)
    migrated = TrainerRuntimeAssembly(plan).assemble(portable_download, Path(plan.payload()['candidate_workspace']) / 'install',
        source_root=copied, catalog=catalog, confirmed_fingerprint=plan.fingerprint, storage_usage=lambda: 0)
    assert migrated.profile.sha256 == original.profile.sha256
    assert migrated.profile.payload() == original.profile.payload()
    assert migrated.manifest()['catalog_sha256'] == original.manifest()['catalog_sha256']
    assert migrated.manifest()['source_inventory_sha256'] != original.manifest()['source_inventory_sha256']
    assert migrated.manifest()['plan_fingerprint'] != original.manifest()['plan_fingerprint']
    local = SoftwareInventoryService.load(copied, migrated.software_root.parent / 'source-inventory.json')
    current = copied.stat()
    assert local.root_identity == (current.st_dev, current.st_ino)


def test_legacy_plan_accepts_identical_source_content_at_another_root(tmp_path):
    value, downloaded, source = candidate(tmp_path)
    original = assemble(value, downloaded, source)
    copied = relocated_source(source, tmp_path / 'copied-source')
    result = assemble(value, downloaded, copied, name='legacy-relocation')
    assert result.profile.sha256 == original.profile.sha256
    assert result.manifest()['source_inventory_sha256'] != original.manifest()['source_inventory_sha256']


@pytest.mark.parametrize('fault', ['artifact', 'source_hash', 'license', 'policy', 'traversal', 'collision', 'model_data'])
def test_changed_or_malformed_catalog_cannot_use_an_old_review(tmp_path, fault):
    value, downloaded, source = candidate(tmp_path)
    catalog = catalog_for(value, source); plan = bound(catalog, tmp_path / 'portable', source)
    payload = catalog.payload()
    if fault == 'artifact': payload['wheels'][0]['sha256'] = 'f' * 64
    elif fault == 'source_hash': payload['source']['files'][1]['sha256'] = 'f' * 64
    elif fault == 'license': payload['source']['license']['id'] = 'Different license'
    elif fault == 'policy': payload['headless_policy'] = 'unreviewed-policy'
    elif fault == 'traversal': payload['source']['files'][1]['path'] = '../escape.py'
    elif fault == 'model_data': payload['source']['files'].append({'path': 'weights.safetensors', 'size_bytes': 1, 'sha256': 'f' * 64})
    else: payload['source']['files'].append(deepcopy(payload['source']['files'][1]))
    with pytest.raises(TrainerEnvironmentError):
        changed = RuntimeSoftwareCatalog.from_dict(payload)
        TrainerRuntimeAssembly(plan).assemble(downloaded, Path(plan.payload()['candidate_workspace']) / 'install',
            source_root=source, catalog=changed, confirmed_fingerprint=plan.fingerprint, storage_usage=lambda: 0)
    assert not Path(plan.payload()['candidate_workspace']).exists()


@pytest.mark.parametrize('fault', ['changed_bytes', 'extra_file', 'wrong_root'])
def test_portable_source_selection_is_exact_and_current(tmp_path, fault, monkeypatch):
    value, downloaded, source = candidate(tmp_path)
    catalog = catalog_for(value, source); copied = relocated_source(source, tmp_path / 'source-b')
    plan = bound(catalog, tmp_path / 'portable', copied)
    artifacts, _ = acquire(TrainerRuntimeAcquisition(plan), offline_artifacts=downloaded.paths())
    selected = copied
    if fault == 'changed_bytes':
        path = copied / 'sdxl_train_network.py'; raw = path.read_bytes(); path.write_bytes(b'!' + raw[1:])
    elif fault == 'extra_file':
        unexpected = copied / 'unlisted.bin'; unexpected.write_bytes(b'never open this unlisted file')
        original_open = Path.open
        def guard(path, *args, **kwargs):
            assert path != unexpected, 'Unlisted source contents were opened'
            return original_open(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'open', guard)
    else: selected = source
    with pytest.raises((TrainerEnvironmentError, FileInventoryError)):
        TrainerRuntimeAssembly(plan).assemble(artifacts, Path(plan.payload()['candidate_workspace']) / 'install',
            source_root=selected, catalog=catalog, confirmed_fingerprint=plan.fingerprint, storage_usage=lambda: 0)


def test_source_change_after_capture_is_retained_as_failed_assembly(tmp_path):
    value, downloaded, source = candidate(tmp_path); changed = False
    def mutate(record):
        nonlocal changed
        if record.get('state') == 'assembling' and not changed:
            changed = True
            path = source / 'sdxl_train_network.py'
            raw = path.read_bytes(); path.write_bytes(raw)
            os.utime(path, ns=(1700000000000000000, 1700000000000000000))
    with pytest.raises(FileInventoryError, match='identity changed'):
        assemble(value, downloaded, source, progress=mutate)
    root = Path(value.plan.payload()['candidate_workspace']) / 'assembly'
    assert (root / 'failure.json').exists() and not (root / 'profile.json').exists()
