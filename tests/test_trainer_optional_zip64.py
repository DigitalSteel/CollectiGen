"""Small standard ZIP64 trailers; generated software only, no native runs."""
import io
import struct
import zipfile

import pytest

from core import trainer_environment_pack as module
from core.trainer_environment import TrainerEnvironmentError, TrainerEnvironmentService
from core.trainer_environment_pack import TrainerEnvironmentPack
from test_trainer_environment_pack import packed, _rewrite


EOCD = struct.Struct('<4s4H2LH')
END64 = struct.Struct('<4sQ2H2L4Q')
LOCATOR = struct.Struct('<4sLQL')


def classic_zip(comment=b''):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr('one.py', b'VALUE = 1\n')
        archive.writestr('two.py', b'VALUE = 2\n')
        archive.comment = comment
    return stream.getvalue()


def eocd_offset(raw):
    return raw.rfind(b'PK\x05\x06')


def with_zip64(raw, *, sentinels=()):
    """Insert standard ZIP64 metadata without changing any member bytes."""
    end = eocd_offset(raw)
    fields = list(EOCD.unpack_from(raw, end))
    _, disk, directory_disk, disk_count, count, size, start, _ = fields
    assert disk == directory_disk == 0 and disk_count == count
    assert start + size == end
    record = END64.pack(b'PK\x06\x06', 44, 45, 45, 0, 0, count, count, size, start)
    locator = LOCATOR.pack(b'PK\x06\x07', 0, end, 1)
    if 'count' in sentinels:
        fields[3] = fields[4] = 0xFFFF
    if 'size' in sentinels:
        fields[5] = 0xFFFFFFFF
    if 'start' in sentinels:
        fields[6] = 0xFFFFFFFF
    return raw[:end] + record + locator + EOCD.pack(*fields) + raw[end + EOCD.size:]


def check(raw):
    stream = io.BytesIO(raw)
    module._check_zip_directory(stream, len(raw))
    assert stream.tell() == 0


@pytest.mark.parametrize('layout', ['classic', 'optional', 'sentinel'])
@pytest.mark.parametrize('comment', [b'', b'generated archive comment'])
def test_tiny_standard_layouts_preserve_readable_members(layout, comment):
    raw = classic_zip(comment)
    if layout != 'classic':
        raw = with_zip64(raw, sentinels=('count', 'size', 'start') if layout == 'sentinel' else ())
    check(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.comment == comment
        assert archive.namelist() == ['one.py', 'two.py']
        assert archive.read('one.py') == b'VALUE = 1\n'
        assert archive.read('two.py') == b'VALUE = 2\n'


def test_optional_zip64_has_exact_torch_style_76_byte_trailer_without_sentinels():
    original = classic_zip()
    raw = with_zip64(original)
    end = eocd_offset(raw)
    fields = EOCD.unpack_from(raw, end)
    assert fields[3] == fields[4] == 2
    assert fields[5] < 0xFFFFFFFF and fields[6] < 0xFFFFFFFF
    assert fields[5] + fields[6] == end - 76
    assert len(raw) == len(original) + 76
    assert END64.unpack_from(raw, end - 76)[1] == 44
    assert LOCATOR.unpack_from(raw, end - 20)[2] == end - 76
    check(raw)


@pytest.mark.parametrize('sentinel', ['count', 'size', 'start'])
def test_zip64_supports_one_overflow_field_with_other_ordinary_values(sentinel):
    check(with_zip64(classic_zip(), sentinels=(sentinel,)))


@pytest.mark.parametrize('field', ['count', 'size', 'start'])
def test_each_ordinary_eocd_field_must_agree_with_zip64(field):
    raw = bytearray(with_zip64(classic_zip()))
    end = eocd_offset(raw)
    values = list(EOCD.unpack_from(raw, end))
    if field == 'count':
        values[3] += 1
        values[4] += 1
    else:
        values[{'size': 5, 'start': 6}[field]] += 1
    EOCD.pack_into(raw, end, *values)
    with pytest.raises(TrainerEnvironmentError):
        check(raw)


@pytest.mark.parametrize('fault', ['signature', 'disk', 'multiple_disks', 'record_before', 'record_after', 'record_outside'])
def test_malformed_zip64_locator_is_rejected(fault):
    raw = bytearray(with_zip64(classic_zip()))
    offset = eocd_offset(raw) - LOCATOR.size
    values = list(LOCATOR.unpack_from(raw, offset))
    if fault == 'signature':
        values[0] = b'BAD!'
    elif fault == 'disk':
        values[1] = 1
    elif fault == 'multiple_disks':
        values[3] = 2
    else:
        values[2] += {'record_before': -1, 'record_after': 1, 'record_outside': len(raw)}[fault]
    LOCATOR.pack_into(raw, offset, *values)
    with pytest.raises(TrainerEnvironmentError):
        check(raw)


@pytest.mark.parametrize('fault', ['signature', 'short_size', 'extended_size', 'disk', 'directory_disk', 'entry_count'])
def test_malformed_zip64_end_record_is_rejected(fault):
    raw = bytearray(with_zip64(classic_zip()))
    offset = eocd_offset(raw) - LOCATOR.size - END64.size
    values = list(END64.unpack_from(raw, offset))
    if fault == 'signature':
        values[0] = b'BAD!'
    elif fault == 'short_size':
        values[1] = 43
    elif fault == 'extended_size':
        values[1] = 45
    else:
        values[{'disk': 4, 'directory_disk': 5, 'entry_count': 6}[fault]] += 1
    END64.pack_into(raw, offset, *values)
    with pytest.raises(TrainerEnvironmentError):
        check(raw)


@pytest.mark.parametrize('gap', ['before_record', 'before_locator', 'before_eocd'])
def test_zip64_requires_adjacent_directory_record_locator_and_eocd(gap):
    raw = with_zip64(classic_zip())
    end = eocd_offset(raw)
    record = end - 76
    insertion = {'before_record': record, 'before_locator': end - 20, 'before_eocd': end}[gap]
    changed = bytearray(raw[:insertion] + b'X' + raw[insertion:])
    if gap == 'before_record':
        # Keep the locator truthful: only the directory-to-record adjacency fails.
        struct.pack_into('<Q', changed, eocd_offset(changed) - 20 + 8, record + 1)
    with pytest.raises(TrainerEnvironmentError):
        check(changed)


def test_missing_locator_is_rejected_when_legacy_fields_require_zip64():
    raw = with_zip64(classic_zip(), sentinels=('count', 'size', 'start'))
    end = eocd_offset(raw)
    with pytest.raises(TrainerEnvironmentError):
        check(raw[:end - 20] + raw[end:])


@pytest.mark.parametrize('layout', ['classic', 'optional', 'sentinel'])
@pytest.mark.parametrize('limit', ['count', 'directory', 'archive'])
def test_directory_and_archive_limits_apply_to_every_layout(monkeypatch, layout, limit):
    raw = classic_zip()
    if layout != 'classic':
        raw = with_zip64(raw, sentinels=('count', 'size', 'start') if layout == 'sentinel' else ())
    if limit == 'count':
        monkeypatch.setattr(module, 'MAX_FILES', 0)
    elif limit == 'directory':
        monkeypatch.setattr(module, 'MAX_CENTRAL_DIRECTORY_BYTES', 1)
    else:
        monkeypatch.setattr(module, 'MAX_BYTES', 1)
        monkeypatch.setattr(module, 'MAX_MANIFEST_BYTES', 0)
    with pytest.raises(TrainerEnvironmentError, match='bound'):
        check(raw)


@pytest.mark.parametrize('tail', [b'extra', b'\x00', b'PK\x05\x06'])
def test_optional_zip64_does_not_allow_unaccounted_trailing_bytes(tail):
    raw = with_zip64(classic_zip())
    with pytest.raises(TrainerEnvironmentError):
        check(raw + tail)


def test_optional_zip64_offline_pack_round_trip_requires_fresh_health_and_activation(packed, tmp_path):
    pack, original, archive, calls = packed
    original_bytes = archive.read_bytes()
    optional = tmp_path / 'optional-zip64.zip'
    optional.write_bytes(with_zip64(original_bytes))
    before = len(calls)
    info = pack.inspect(optional)
    assert info.profile_sha256 == pack.service.profile.sha256
    assert info.byte_count == pack.service.profile.byte_count
    assert len(calls) == before
    service = TrainerEnvironmentService(tmp_path / 'imported', pack.service.profile,
                                        health_probe=pack.service.health_probe)
    imported = TrainerEnvironmentPack(service).import_pack(optional)
    assert len(calls) == before + 1
    assert imported.generation_id != original.generation_id
    assert imported.health_inventory_sha256 != original.health_inventory_sha256
    assert service.status().state == 'not_selected' and not imported.execution_ready
    service.activate(imported.generation_id)
    assert len(calls) == before + 2 and service.status().state == 'installed'
    assert pack.service.status().generation.generation_id == original.generation_id
    assert archive.read_bytes() == original_bytes


@pytest.mark.parametrize('fault', ['hash', 'traversal'])
def test_optional_trailer_does_not_bypass_pack_member_checks(packed, tmp_path, fault):
    pack, original, archive, calls = packed
    changed = tmp_path / 'invalid-optional.zip'
    def edit(entries):
        if fault == 'traversal':
            return [*entries, (zipfile.ZipInfo('../escape.py'), b'generated invalid member')]
        item, data = entries[-1]
        return [*entries[:-1], (item, b'x' * len(data))]
    _rewrite(archive, changed, edit)
    changed.write_bytes(with_zip64(changed.read_bytes()))
    before = len(calls)
    with pytest.raises(TrainerEnvironmentError):
        pack.import_pack(changed, activate=True)
    assert len(calls) == before
    assert pack.service.status().generation.generation_id == original.generation_id
    assert not (tmp_path / 'escape.py').exists()
