"""Blocking staging primitives for a contained, generated-only qualification.

Never run selected-software reads on a UI/controller thread. New copies retain
separate identities; installed software is never patched or granted access.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import time

from . import training_file_inventory as inventory
from . import training_model_loading_contract as models
from . import training_runtime_qualification as runtime
from .training_process import _bytes, _sha, _write_new, _read, _directory
from .training_source_io import _assert_unredirected, _identity
from .training_restricted_loading_contract import PROFILE, validate_request

MAX_SECONDS = 1200
MAX_BYTES = 32 * 1024**3


def validate_stage_request(value):
    """Validate exact contained-helper authority before any selected read."""
    common = {'schema_version','nonce','operation','originals'}
    extra = {'workspace','workspace_identity','workspace_children','source','source_files','code'}
    if type(value) is not dict or value.get('operation') not in {'restricted_stage','restricted_recheck'} or set(value) != common | (extra if value['operation'] == 'restricted_stage' else set()) or type(value['schema_version']) is not int or value['schema_version'] != 1:
        raise ValueError('staging_request_schema')
    def sha(item):
        if type(item) is not str or not runtime.SHA.fullmatch(item): raise ValueError('staging_request_hash')
    def path(item):
        if type(item) is not str or not Path(item).is_absolute() or '\0' in item or len(item) > 32767 or str(Path(os.path.abspath(item))) != str(Path(item)):
            raise ValueError('staging_request_path')
    if type(value['nonce']) is not str or len(value['nonce']) != 32: raise ValueError('staging_request_nonce')
    sha(value['nonce']*2)
    rows = value['originals']
    if type(rows) is not list or len(rows) != 2 or any(type(row) is not dict or set(row) != {'role','root','manifest','manifest_sha256'} for row in rows) or [row['role'] for row in rows] != ['environment','python_base']:
        raise ValueError('staging_request_originals')
    for row in rows:
        path(row['root']); path(row['manifest']); sha(row['manifest_sha256'])
    if value['operation'] == 'restricted_recheck': return value
    path(value['workspace']); path(value['source'])
    def identity(item):
        if type(item) is not list or len(item) != 2 or any(type(part) is not int or part < 0 for part in item): raise ValueError('staging_request_identity')
    identity(value['workspace_identity'])
    children = value['workspace_children']
    if type(children) is not dict or set(children) != {'runtime','inputs','runs'}: raise ValueError('staging_request_children')
    for item in children.values(): identity(item)
    workspace = Path(value['workspace'])
    for item in (value['source'], *(row['root'] for row in rows)):
        if workspace.is_relative_to(item) or Path(item).is_relative_to(workspace): raise ValueError('staging_request_overlap')
    source = value['source_files']
    if type(source) is not list or not 1 <= len(source) <= 2000: raise ValueError('staging_request_source')
    for row in source:
        if type(row) is not dict or set(row) != {'name','bytes','sha256'} or type(row['bytes']) is not int or not 0 <= row['bytes'] <= 32*1024**2: raise ValueError('staging_request_source')
        inventory._relative(row['name']); sha(row['sha256'])
    names = [row['name'] for row in source]
    if names != sorted(names) or len({name.casefold() for name in names}) != len(names): raise ValueError('staging_request_source')
    code = value['code']
    wanted = {runtime.MODEL_LOADING_BUNDLE,runtime.MODEL_LOADING_CATALOG.name,runtime.PROBE.name,'training_restricted_loading_probe.py'}
    if type(code) is not list or len(code) != len(wanted) or any(type(row) is not dict or set(row) != {'path','name','sha256'} for row in code) or {row['name'] for row in code} != wanted:
        raise ValueError('staging_request_code')
    for row in code: path(row['path']); sha(row['sha256'])
    return value


def copy_inventory(original, destination, *, should_cancel=None, progress=None):
    """Exclusive byte copies with source handle checks and independent read-back."""
    destination = Path(destination).absolute(); source = Path(original.root)
    if destination.is_relative_to(source) or source.is_relative_to(destination): raise ValueError('staging_overlap')
    _assert_unredirected(destination.parent)
    destination.mkdir(exist_ok=False)
    deadline = time.monotonic() + MAX_SECONDS
    def control(): inventory._control(should_cancel, deadline)
    if original.byte_count > MAX_BYTES: raise ValueError('staging_byte_bound')
    for relative, _ in original.directories:
        inventory._relative(relative, directory=True)
        if relative != '.':
            control(); (destination/relative).mkdir()
    completed = 0
    for relative, state, expected in original.files:
        control(); inventory._relative(relative)
        original_path, target = source/relative, destination/relative
        if inventory._check_path(original_path) != state: raise ValueError('staging_source_changed')
        _assert_unredirected(target.parent)
        digest = hashlib.sha256(); count = 0
        with original_path.open('rb') as reader, target.open('xb') as writer:
            if _identity(os.fstat(reader.fileno())) != state: raise ValueError('staging_source_changed')
            while block := reader.read(1024**2):
                control(); count += len(block)
                if count > state[2] or writer.write(block) != len(block): raise ValueError('staging_copy_bound')
                digest.update(block)
            writer.flush(); os.fsync(writer.fileno())
            if _identity(os.fstat(reader.fileno())) != state: raise ValueError('staging_source_changed')
        if inventory._check_path(original_path) != state or count != state[2] or digest.hexdigest() != expected:
            raise ValueError('staging_source_changed')
        completed += count
        if progress: progress(completed, original.byte_count, 'Copying verified runtime bytes')
    # Complete membership and full-byte observations on both sides; a copied
    # path/hash list does not establish unchanged source or destination trees.
    actual = inventory.SoftwareInventoryService().capture(destination, should_cancel=should_cancel, progress=progress)
    if [(n,s[2],h) for n,s,h in actual.files] != [(n,s[2],h) for n,s,h in original.files] or [n for n,_ in actual.directories] != [n for n,_ in original.directories]:
        raise ValueError('staging_copy_changed')
    if inventory.SoftwareInventoryService().capture(source, should_cancel=should_cancel, progress=progress) != original:
        raise ValueError('staging_source_changed')
    return actual


def checked_originals(request):
    result = []
    for row in request['originals']:
        if _sha(_read(Path(row['manifest']), inventory.MAX_MANIFEST_BYTES)) != row['manifest_sha256']:
            raise ValueError('staging_original_manifest_changed')
        item = inventory.SoftwareInventoryService.load(row['root'],row['manifest'])
        result.append((row['role'],item))
    if tuple(role for role,_ in result) != ('environment','python_base'): raise ValueError('staging_original_roles')
    return result


def stage(request, *, progress=None):
    validate_stage_request(request)
    workspace = Path(request['workspace'])
    if list(_directory(workspace)) != request['workspace_identity']: raise ValueError('staging_workspace_changed')
    if any(list(_directory(workspace/name)) != request['workspace_children'][name] for name in ('runtime','inputs','runs')):
        raise ValueError('staging_workspace_changed')
    originals = checked_originals(request)
    total = sum(item.byte_count for _,item in originals) + sum(models.FIXTURE_BYTES.values())
    if total > MAX_BYTES or shutil.disk_usage(workspace).free < total + 10 * 1024**3: raise ValueError('staging_disk_capacity')
    inputs = workspace/'inputs'; run_root = workspace/'runtime'
    if any(list((workspace/name).iterdir()) for name in ('runtime','inputs','runs')): raise ValueError('staging_not_empty')
    for role,item in originals:
        copy_inventory(item,run_root/role,progress=progress)
    # Explicit pinned public source snapshot from the contained preflight.
    source = inventory.SoftwareInventoryService().capture(request['source'],progress=progress)
    if [{'name':name,'bytes':state[2],'sha256':digest} for name,state,digest in source.files] != request['source_files']:
        raise ValueError('staging_source_snapshot_changed')
    copy_inventory(source,inputs/'source',progress=progress)
    for row in request['code']:
        if '/' in row['name'] or '\\' in row['name']: raise ValueError('staging_code_name')
        raw = _read(Path(row['path']),32 * 1024**2)
        if _sha(raw) != row['sha256']: raise ValueError('staging_code_changed')
        _write_new(inputs/row['name'],raw)
    catalog = runtime._json(_read(inputs/runtime.MODEL_LOADING_CATALOG.name))
    models.checked_catalog(catalog)
    model_inputs = inputs/'models'; model_inputs.mkdir()
    for role,name in zip(('base','vae'),models.NAMES):
        digest = hashlib.sha256(); size = 0
        with (model_inputs/name).open('xb') as handle:
            for block in models.fixture_blocks(catalog,role):
                if handle.write(block) != len(block): raise ValueError('staging_generated_short_write')
                digest.update(block); size += len(block)
            handle.flush(); os.fsync(handle.fileno())
        if digest.hexdigest() != models.FIXTURE_SHA256[role] or size != models.FIXTURE_BYTES[role]: raise ValueError('staging_generated_identity')
    _write_new(model_inputs/models.NAMES[3],b'\x02\0\0\0\0\0\0\0{}')
    bound = {'profile':PROFILE,'source_revision':runtime.SOURCE_REVISION,
        'originals':{role:item.fingerprint for role,item in originals},
        'source':source.fingerprint,'source_files_sha256':_sha(_bytes(request['source_files'])),
        'code':{row['name']:row['sha256'] for row in request['code']},
        'models':dict(models.FIXTURE_SHA256)}
    child = validate_request({'schema_version':1,'profile':PROFILE,'nonce':request['nonce'],
        'source_revision':runtime.SOURCE_REVISION,'source':str(inputs/'source'),
        'runtime_roots':{role:str(run_root/role) for role,_ in originals},
        'model_inputs':str(model_inputs),'code_bundle':str(inputs/runtime.MODEL_LOADING_BUNDLE),
        'catalog':str(inputs/runtime.MODEL_LOADING_CATALOG.name),'guard':str(inputs/runtime.PROBE.name),
        'staging_binding_sha256':_sha(_bytes(bound))})
    _write_new(inputs/'restricted-request.json',_bytes(child))
    staged = []
    for role,folder in [('environment',run_root/'environment'),('python_base',run_root/'python_base'),('inputs',inputs)]:
        item = inventory.SoftwareInventoryService().capture(folder,progress=progress)
        inventory.SoftwareInventoryService.save(item,workspace/(role+'-inventory.json'))
        staged.append({'role':role,**item.summary()})
    return {'schema_version':1,'profile':PROFILE,'binding':bound,'binding_sha256':_sha(_bytes(bound)),
        'staged':staged,'request':child,'request_sha256':_sha(_bytes(child)),'status':'staged'}


def recheck(request, *, progress=None):
    validate_stage_request(request)
    for role,item in checked_originals(request):
        if inventory.SoftwareInventoryService().capture(item.root,progress=progress) != item: raise ValueError('staging_original_changed')
    return {'schema_version':1,'status':'originals_checked','originals':{role:item.fingerprint for role,item in checked_originals(request)}}
