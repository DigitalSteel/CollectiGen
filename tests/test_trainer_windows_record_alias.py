"""Generated Windows RECORD aliases; no acquired software or native execution."""
import base64
import csv
import hashlib
import io
import time
from types import SimpleNamespace
import zipfile

import pytest

from core.trainer_environment import TrainerEnvironmentError
from core.trainer_environment_pack import _entry as check_pack_entry
from core.trainer_runtime_assembly import _Assembler


VERSION = '0.22.0+cu128'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record_digest(raw):
    return 'sha256=' + base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b'=').decode('ascii')


def wheel_bytes(*, name='torchvision', version=VERSION, aliases='windows', edit=None, backslash_zip=False):
    dist = name + '-' + version + '.dist-info'
    files = [
        (name + '/__init__.py', b'# generated package; never imported\n'),
        (name + '/ops/boxes.py', b'# generated software fixture\n'),
        (dist + '/METADATA', f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()),
        (dist + '/WHEEL', b'Wheel-Version: 1.0\nRoot-Is-Purelib: false\nTag: cp311-cp311-win_amd64\n'),
        (dist + '/LICENSE', b'Generated distribution license: preserve exact bytes.\n'),
        (name + '/licenses/NOTICE.txt', b'Generated bundled software notice.\r\n'),
    ]
    record_path = dist + '/RECORD'
    rows = [[path, record_digest(raw), str(len(raw))] for path, raw in files]
    rows.append([record_path, '', ''])
    for index, row in enumerate(rows):
        if aliases == 'windows' or aliases == 'mixed' and index % 2 == 0:
            row[0] = row[0].replace('/', '\\')
    if edit is not None:
        edit(rows)
    stream = io.StringIO(newline='')
    csv.writer(stream, lineterminator='\n').writerows(rows)
    files.append((record_path, stream.getvalue().encode('utf-8')))
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as package:
        for index, (path, raw) in enumerate(files):
            if backslash_zip and index == 0:
                # ZipInfo's constructor normalizes os.sep on Windows. Override
                # it afterward so the actual local/central names stay invalid.
                info = zipfile.ZipInfo(path)
                info.filename = info.orig_filename = path.replace('/', '\\')
                package.writestr(info, raw)
                continue
            package.writestr(path, raw)
    raw = archive.getvalue()
    assert len(raw) < 64 * 1024
    return raw, dict(files)


def wheel_reader(tmp_path, raw, *, name='torchvision', version=VERSION):
    filename = f'{name}-{version}-cp311-cp311-win_amd64.whl'
    archive = tmp_path / filename
    archive.write_bytes(raw)
    artifact = {'kind': 'wheel', 'name': name, 'version': version,
        'filename': filename, 'url': 'https://example.invalid/' + filename,
        'bytes': len(raw), 'sha256': sha(raw), 'license': 'Synthetic fixture license',
        'license_metadata_url': 'https://example.invalid/license'}
    # Exercise the real wheel/member parser without an acquisition or whole
    # runtime assembly. Fixture size and the parser's member bound stay finite.
    budget = SimpleNamespace(limit=1024**2, cancel=None, deadline=time.monotonic() + 30,
                             check=lambda *_args: None)
    reader = _Assembler(None, tmp_path / 'software', budget, None)
    return reader, archive, artifact


@pytest.mark.parametrize('aliases', ['windows', 'mixed', 'slash'])
def test_exact_torchvision_record_aliases_preserve_archive_metadata_and_licenses(tmp_path, aliases):
    raw, files = wheel_bytes(aliases=aliases)
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    reader.wheel(archive, artifact)
    assert archive.read_bytes() == raw
    prefix = 'environment/Lib/site-packages/'
    installed = {row['path']: row for row in reader.files}
    assert set(installed) == {prefix + name for name in files}
    assert not reader.excluded
    for name, expected in files.items():
        path = prefix + name
        assert reader.root.joinpath(path).read_bytes() == expected
        assert installed[path]['sha256'] == sha(expected)
        assert installed[path]['size_bytes'] == len(expected)
        assert installed[path]['source_url'] == artifact['url']
    for name in ('torchvision-' + VERSION + '.dist-info/LICENSE', 'torchvision/licenses/NOTICE.txt'):
        assert installed[prefix + name]['role'] == 'license'
    evidence = {row['archive_path']: row for row in reader.archive_files}
    assert set(evidence) == set(files)
    record = 'torchvision-' + VERSION + '.dist-info/RECORD'
    assert evidence[record]['sha256'] == sha(files[record])
    assert ('\\' in files[record].decode()) == (aliases != 'slash')
    assert all('\\' not in row['archive_path'] and '\\' not in row['path'] for row in reader.archive_files)


def test_slash_and_windows_aliases_cannot_repeat_the_same_record_member(tmp_path):
    def duplicate(rows):
        path, digest, size = rows[0]
        rows.append([path.replace('\\', '/'), digest, size])
    raw, _ = wheel_bytes(edit=duplicate)
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    with pytest.raises(TrainerEnvironmentError, match='repeats files'):
        reader.wheel(archive, artifact)
    assert not reader.root.exists()
    assert archive.read_bytes() == raw


@pytest.mark.parametrize('path', [
    r'..\escape.py', r'torchvision\..\escape.py', r'\absolute.py',
    r'\\server\share\escape.py', r'C:\escape.py', r'C:escape.py',
    r'torchvision\CON', r'torchvision\NUL.txt', r'torchvision\COM1.py',
    r'torchvision\module.py:stream', r'torchvision\\module.py',
    r'torchvision\.\module.py', r'torchvision\folder.\module.py',
    '/absolute.py', '../escape.py',
])
def test_record_alias_normalization_never_accepts_unsafe_paths(tmp_path, path):
    def replace_name(rows):
        rows[0][0] = path
    raw, _ = wheel_bytes(edit=replace_name)
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    with pytest.raises(TrainerEnvironmentError):
        reader.wheel(archive, artifact)
    assert not reader.root.exists()
    assert not (tmp_path / 'escape.py').exists()


@pytest.mark.parametrize('name,version', [
    ('torch', VERSION), ('TorchVision', VERSION),
    ('torchvision', '0.22.0'), ('torchvision', '0.22.0+cu126'),
    ('torchvision', '0.23.0+cu128'),
])
def test_windows_record_exception_does_not_extend_to_other_packages_or_versions(tmp_path, name, version):
    # Both artifact and METADATA agree, isolating the exact alias exception.
    raw, _ = wheel_bytes(name=name, version=version)
    reader, archive, artifact = wheel_reader(tmp_path, raw, name=name, version=version)
    with pytest.raises(TrainerEnvironmentError):
        reader.wheel(archive, artifact)
    assert not reader.root.exists()


@pytest.mark.parametrize('fault', ['missing_member', 'unlisted_member', 'missing_record_self'])
def test_normalized_record_still_requires_exact_archive_membership(tmp_path, fault):
    def mismatch(rows):
        if fault == 'missing_member':
            rows.pop(0)
        elif fault == 'unlisted_member':
            rows[0][0] = r'torchvision\not-in-archive.py'
        else:
            rows.pop()
    raw, _ = wheel_bytes(edit=mismatch)
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    with pytest.raises(TrainerEnvironmentError, match='exact archive membership'):
        reader.wheel(archive, artifact)
    assert not reader.root.exists()


@pytest.mark.parametrize('fault', ['hash', 'size'])
def test_normalized_record_still_verifies_actual_member_hash_and_size(tmp_path, fault):
    def mismatch(rows):
        if fault == 'hash':
            rows[0][1] = record_digest(b'different generated source')
        else:
            rows[0][2] = str(int(rows[0][2]) + 1)
    raw, _ = wheel_bytes(edit=mismatch)
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    with pytest.raises(TrainerEnvironmentError, match='hash differs|exact SHA-256 or size'):
        reader.wheel(archive, artifact)
    assert not reader.files and not reader.archive_files
    assert archive.read_bytes() == raw


def test_backslash_zip_member_is_rejected_even_when_record_alias_matches(tmp_path):
    raw, _ = wheel_bytes(backslash_zip=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as generated:
        assert generated.infolist()[0].orig_filename == r'torchvision\__init__.py'
    reader, archive, artifact = wheel_reader(tmp_path, raw)
    with pytest.raises(TrainerEnvironmentError):
        reader.wheel(archive, artifact)
    assert not reader.root.exists()
    assert archive.read_bytes() == raw


@pytest.mark.parametrize('raw_name', [r'package\module.py', 'package/module.py\x00ignored'])
def test_pack_rejects_raw_names_hidden_by_zipinfo_normalization(raw_name):
    # Model the original/normalized pair exposed by ZIP parsing, independently
    # of the host's os.sep. The canonical control entry is otherwise acceptable.
    info = zipfile.ZipInfo('package/module.py')
    check_pack_entry(info)
    info.orig_filename = raw_name
    assert info.orig_filename != info.filename
    with pytest.raises(TrainerEnvironmentError):
        check_pack_entry(info)
