"""Public wheel layout regression; all archive content is generated here."""
import base64
import hashlib
from pathlib import Path
import time
from types import SimpleNamespace
import zipfile

import pytest

from core.trainer_runtime_assembly import _Assembler
from core.trainer_environment import TrainerEnvironmentError

MANUAL = 'data/share/man/man1/isympy.1'

def wheel(tmp_path, *, package='sympy', version='1.14.0', member=MANUAL, corrupt=False):
    dist = f'{package}-{version}.dist-info'
    page = f'{package}-{version}.data/{member}'
    files = {f'{package}/__init__.py': b'# synthetic software\n',
        f'{dist}/METADATA': f'Metadata-Version: 2.1\nName: {package}\nVersion: {version}\n'.encode(),
        f'{dist}/WHEEL': b'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
        f'{package}/parsing/latex/LICENSE.txt': b'Generated parser license',
        f'{dist}/licenses/LICENSE': b'Generated package license', page: b'Generated console manual'}
    record = ''.join(f'{name},sha256={base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=").decode()},{len(raw)}\n'
        for name, raw in files.items()) + f'{dist}/RECORD,,\n'
    files[f'{dist}/RECORD'] = record.encode()
    if corrupt: files[page] = b'Changed!! console manual'
    path = tmp_path / f'{package}-{version}-py3-none-any.whl'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items(): archive.writestr(name, raw)
    raw = path.read_bytes()
    artifact = {'kind':'wheel', 'name':package, 'version':version, 'filename':path.name,
        'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest(),
        'url':'https://example.org/'+path.name, 'license':'BSD-3-Clause'}
    output = tmp_path/'software'; output.mkdir()
    budget = SimpleNamespace(limit=1024**3, cancel=None, deadline=time.monotonic()+60, check=lambda *args: None)
    return _Assembler(None, output, budget, None), path, artifact, page

def test_exact_sympy_manual_is_hash_verified_and_both_licenses_remain(tmp_path):
    assembler, path, artifact, page = wheel(tmp_path)
    assembler.wheel(path, artifact)
    assert len(assembler.excluded) == 1
    excluded = assembler.excluded[0]
    assert excluded['artifact'] == path.name and excluded['archive_path'] == page
    assert excluded['reason'] == 'unused-console-manual-page'
    assert excluded['size_bytes'] == len(b'Generated console manual')
    assert excluded['sha256'] == hashlib.sha256(b'Generated console manual').hexdigest()
    assert not (assembler.root/excluded['path']).exists()
    retained = [row for row in assembler.files if row['role'] == 'license']
    assert len(retained) == 2
    assert all((assembler.root/row['path']).is_file() for row in retained)

@pytest.mark.parametrize('options', [
    {'member':'data/unrelated.dat'}, {'member':'headers/isympy.h'},
    {'package':'other'}, {'version':'1.15.0'},
    {'member':'data/share/man/man1/LICENSE'}])
def test_other_data_and_headers_remain_unsupported(tmp_path, options):
    assembler, path, artifact, _ = wheel(tmp_path, **options)
    with pytest.raises(TrainerEnvironmentError, match='data/header relocation'):
        assembler.wheel(path, artifact)

def test_excluded_manual_still_requires_matching_record_hash(tmp_path):
    assembler, path, artifact, _ = wheel(tmp_path, corrupt=True)
    with pytest.raises(TrainerEnvironmentError, match='RECORD'):
        assembler.wheel(path, artifact)