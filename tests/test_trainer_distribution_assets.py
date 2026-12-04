"""Shipped trainer inputs retain qualified bytes, attribution and export membership."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess

import pytest

from core.trainer_environment import TrainerProfile
from core.trainer_runtime_catalog import RuntimeSoftwareCatalog

ROOT = Path(__file__).resolve().parents[1]


def test_git_delivery_preserves_native_qualified_source_bytes():
    """A passing local profile must also survive Git checkout and source export."""
    if not (ROOT / '.git').exists():
        pytest.skip('An exported source tree has no Git index')
    from core import training_anima as anima, training_validation as validation
    profile = json.loads(anima.DEFAULT_QUALIFICATION.read_bytes())
    expected = {path.relative_to(ROOT).as_posix(): profile['code_sha256'][role]
                for role, path in anima.QUALIFICATION_CODE.items()}
    evidence = json.loads(validation.EVIDENCE_FILE.read_bytes())
    expected.update(evidence['owned_code_sha256'])
    expected['core/training_validation.py'] = evidence['evaluator_sha256']
    expected['core/training_validation_worker.py'] = evidence['worker_sha256']
    inventory = json.loads((ROOT / 'tools/training_distribution_assets.json').read_bytes())
    expected.update({row['path']: row['sha256'] for row in inventory['files']})
    for path, digest in expected.items():
        result = subprocess.run(['git', 'show', ':' + path], cwd=ROOT,
                                capture_output=True, check=True)
        assert hashlib.sha256(result.stdout).hexdigest() == digest, path


def test_portable_training_inventory_checks_reviewed_bytes_before_runtime(tmp_path):
    powershell = shutil.which('powershell.exe')
    if powershell is None:
        pytest.skip('Windows PowerShell package check is unavailable')

    package = tmp_path / 'synthetic-package'
    package.mkdir()
    required = (
        'data/runtime/python/python.exe', 'qt_main.py', 'data/runtime/exiftool/exiftool.exe',
        'Start_CollectiGen.bat', 'CollectiGen.ico', 'assets/brand/collectigen.ico',
        'assets/brand/collectigen-mark.svg', 'assets/brand/raster/collectigen-mark-256.png',
        'release_contract.py', 'portable-package.json', 'THIRD_PARTY_COMPONENTS.json',
        'WINDOWS_PREREQUISITES.md', 'Prerequisites/README.md', 'version.py',
        'tools/Apply-PendingUpdate.ps1', 'tools/Audit-PublicComponents.py',
        'tools/Install-WindowsPrerequisite.ps1', 'tools/Test-WindowsPrerequisites.ps1',
        'tools/Verify-ReleaseDownload.ps1', 'tools/public-components.json',
    )
    for name in required:
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'synthetic')
    (package / 'version.py').write_text('VERSION = "0.0.0"\n', encoding='utf-8')
    asset_names = (
        'trainer_runtime_profile.json', 'trainer_runtime_catalog.json',
        'training_execution_profile.json', 'training_execution_qualification.json',
        'training_execution_tensor_specs.json', 'training_execution_worker.py',
        'training_runtime_sources.json', 'training_sdxl_layout.json',
        'training_dataset_package.json', 'training_runtime_probe.py',
        'training_verification_worker.py', 'training_preflight_worker.py',
        'training_restricted_stage_worker.py', 'training_restricted_loading_probe.py',
        'training_dataset_profile_worker.py', 'training_tokenizer_profile_worker.py',
        'training_local_components_worker.py', 'training_execution_readiness_worker.py',
        'trainer_runtime_health_worker.py', 'training_anima_qualification.json',
        'training_anima_native_evidence.json', 'training_validation_profile.json',
        'training_validation_evidence.json',
    )
    paths = ['tools/' + name for name in asset_names]
    rows = []
    for name in paths:
        target = package / name
        target.write_bytes(b'reviewed synthetic bytes')
        rows.append({'path': name, 'bytes': target.stat().st_size,
                     'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    inventory = {'schema_version': 1, 'kind': 'reviewed_training_distribution_assets',
                 'files': rows}
    inventory_path = package / 'tools/training_distribution_assets.json'
    inventory_path.write_text(json.dumps(inventory), encoding='utf-8')
    (package / 'tools/public-source-manifest.json').write_text(
        json.dumps({'files': ['tools/training_distribution_assets.json', *paths]}), encoding='utf-8')

    def check():
        return subprocess.run(
            [powershell, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
             '-File', str(ROOT / 'tools/Test-PortablePackage.ps1'), '-PackageRoot', str(package)],
            capture_output=True, text=True, timeout=30,
        ).stderr

    assert 'canonical notes' in check()  # The synthetic inventory passed the early package gate.
    (package / paths[0]).write_bytes(b'changed')
    assert 'differs from reviewed bytes' in check()
    (package / paths[0]).write_bytes(b'reviewed synthetic bytes')
    rows[0]['path'] = 'tools/../redirected.json'
    inventory_path.write_text(json.dumps(inventory), encoding='utf-8')
    assert 'Unsafe, duplicate or nonpublic' in check()


def test_shipped_assets_match_reviewed_public_content_and_runtime_catalog():
    manifest = json.loads((ROOT / 'tools/training_distribution_assets.json').read_bytes())
    exported = set(json.loads((ROOT / 'tools/public-source-manifest.json').read_bytes())['files'])
    assert manifest['schema_version'] == 1
    assert manifest['base_model_included'] is False
    assert len(manifest['files']) == 143
    seen = set()
    for row in manifest['files']:
        name = row['path']
        assert name not in seen and name in exported
        seen.add(name)
        selected = ROOT / name
        assert selected.resolve().is_relative_to(ROOT.resolve())
        raw = selected.read_bytes()
        assert len(raw) == row['bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256'], name
    profile = TrainerProfile.from_dict(json.loads((ROOT / 'tools/trainer_runtime_profile.json').read_bytes()))
    catalog = RuntimeSoftwareCatalog.from_dict(json.loads((ROOT / 'tools/trainer_runtime_catalog.json').read_bytes()))
    assert profile.sha256 == manifest['runtime_profile_sha256']
    assert catalog.fingerprint == manifest['runtime_catalog_sha256']
    assert catalog.payload()['source']['revision'] == '6721028c79ee85a78b3a06dfd8954dae310a1cce'
    assert catalog.payload()['source']['license']['id'] == 'Apache-2.0'
    for row in catalog.source_files:
        raw = (ROOT / 'tools/trainer-sources/sd-scripts' / row['path']).read_bytes()
        assert len(raw) == row['size_bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256']
    assert 'licenses/sdxl-tokenizer-source-LICENSE.md' in seen
    assert 'tools/trainer-sources/sd-scripts/LICENSE.md' in seen


def test_shipped_tokenizer_and_source_membership_has_no_unreviewed_payloads():
    manifest = json.loads((ROOT / 'tools/training_distribution_assets.json').read_bytes())
    reviewed = {r['path'] for r in manifest['files']}
    for folder in ('tools/trainer-sources/sd-scripts', 'tools/trainer-tokenizers/sdxl'):
        actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob('*') if p.is_file()}
        assert actual == {name for name in reviewed if name.startswith(folder + '/')}
    assert not any(Path(name).suffix.casefold() in {'.safetensors', '.bin', '.pkl', '.pickle'} for name in reviewed)


def test_shipped_execution_profile_binds_qualified_scope_and_current_worker():
    from dataclasses import asdict
    from core import training_execution_plan as authority
    from core.training_adapter_preview import SdxlLoraRecipe
    from core.training_process import _bytes
    from core.training_runtime_contract import ADAPTER_ID, ADAPTER_VERSION, SOURCE_REVISION

    manifest = json.loads((ROOT / 'tools/training_distribution_assets.json').read_bytes())
    reviewed = {row['path'] for row in manifest['files']}
    exported = set(json.loads((ROOT / 'tools/public-source-manifest.json').read_bytes())['files'])
    required = {'tools/training_execution_profile.json', 'tools/training_execution_qualification.json',
        'tools/training_execution_tensor_specs.json', 'tools/training_execution_worker.py'}
    assert required <= reviewed & exported
    raw = authority.PROFILE_FILE.read_bytes()
    # This independent reviewed pin prevents a regenerated asset inventory from
    # accidentally broadening the actual qualified recipe or source authority.
    assert hashlib.sha256(raw).hexdigest() == '4d189fadcb124d05cb621456e202101f665af7ea1bc1ab652ee22e3ad9b639a0'
    profile = authority.qualified_profile()
    assert raw == _bytes(profile)
    assert profile['base_id'] == 'sha256:31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b'
    assert profile['recipe_policy'] == {'ranks': [32], 'mixed_precision': ['bf16'],
        'output_precision': ['fp16'], 'gradient_checkpointing': [True]}
    qualification = profile['qualification']
    authority._qualification(qualification)
    assert qualification['profile'] == 'sdxl-base-1.0-lora-windows-cu128-v1'
    assert (qualification['adapter_id'], qualification['adapter_version'], qualification['source_revision']) == (
        ADAPTER_ID, ADAPTER_VERSION, SOURCE_REVISION)
    assert qualification['runtime_profile'] == 'kohya-uv-45088f04'

    evidence_raw = (ROOT / 'tools/training_execution_qualification.json').read_bytes()
    evidence = authority._strict_json(evidence_raw)
    assert evidence_raw == _bytes(evidence)
    assert hashlib.sha256(evidence_raw).hexdigest() == qualification['evidence_sha256']
    assert evidence['schema_version'] == 1 and evidence['kind'] == 'qualified_local_sdxl_lora_execution'
    assert evidence['base_id'] == profile['base_id']
    assert evidence['current_source_comparison_sha256'] == '17abe9515e835dc84aa45c6e8d0f53d431b3a0a98253dedb6eac42147758bcdb'
    assert evidence['observations']['nine_final_state_roles_equal'] is True
    assert evidence['observations']['final_loss_equal'] is True
    assert evidence['observations']['generated_image_data'] is True
    current = evidence['requalification_2026_09_17']
    assert current['baseline_comparison']['all_nine_equal'] is True
    assert current['baseline_comparison']['final_loss_equal'] is True
    assert len(current['baseline_comparison']['matching_state_roles']) == 9
    assert all(current['baseline_comparison']['matching_state_roles'].values())
    assert current['baseline_comparison']['tree_stopped'] is True
    assert current['trial_stopped'] is True and current['trial_tree_stopped'] is True
    assert current['trial_steps'] == 2
    assert evidence['owned_code_sha256'] == qualification['owned_code_sha256']
    assert evidence['worker_sha256'] == qualification['worker_sha256']
    assert evidence['runtime_profile_sha256'] == manifest['runtime_profile_sha256']
    assert evidence['runtime_catalog_sha256'] == manifest['runtime_catalog_sha256']
    assert set(qualification['owned_code_sha256']) == set(authority.OWNED_CODE)
    for name, path in authority.OWNED_CODE.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == qualification['owned_code_sha256'][name], name
    assert hashlib.sha256(authority.WORKER.read_bytes()).hexdigest() == qualification['worker_sha256']

    specs_raw = (ROOT / 'tools/training_execution_tensor_specs.json').read_bytes()
    specs = authority._strict_json(specs_raw)
    assert specs_raw == _bytes(specs)
    assert len(specs) == evidence['observations']['verified_tensor_specs'] == 2166
    assert hashlib.sha256(specs_raw).hexdigest() == profile['tensor_specs_sha256']
    for tensor in specs.values():
        assert set(tensor) == {'shape', 'dtype'} and tensor['dtype'] in {'F16', 'BF16'}
        assert type(tensor['shape']) is list and len(tensor['shape']) <= 8
        assert all(type(size) is int and 0 < size <= 1_000_000 for size in tensor['shape'])
    # Invoke production constants and schema/hash checks without selected user
    # paths, native software, model weights, subprocesses or a GPU.
    authority._profile({'qualification': qualification,
        'resources': {'base': {'id': profile['base_id']}},
        'recipe': {'proposal': asdict(SdxlLoraRecipe()), 'configuration': {'mixed_precision': 'bf16'}},
        'result_binding': {'tensor_specs': specs}})
