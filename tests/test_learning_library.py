"""Synthetic learning content and private state only; no normal profile."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
import socket
import sqlite3
import struct
import zipfile

import pytest

from core.learning_library import (LearningLibrary, export_pack, inspect_pack,
    parse_cohort, read_pack_file, write_pack_file, bundled_cohort)


def payload(cohort='synthetic:shipped', revision='1', topic_id='learning:shipped', **extra):
    topic = dict(topic_id=topic_id, revision=revision, title='Metadata recovery',
        body='Keep the original evidence. Review recovery before retry.',
        kind='troubleshooting', source='synthetic:tests', license='synthetic-only',
        author='Synthetic author', reviewer='Synthetic reviewer', as_of='2026-10-28',
        synonyms=['sidecar'], tags=['metadata'], applicability=[['Synthetic tool', '1']],
        links=[], contexts=['dataset'], review_state='review-needed')
    value = dict(schema_version=1, cohort_id=cohort, revision=revision,
                 as_of='2026-10-28', license='synthetic-only', topics=[topic])
    value.update(extra)
    return json.dumps(value).encode()


def imported(library, cohort='synthetic:community', revision='1', topic_id='community:one'):
    return library.preview_import(export_pack(parse_cohort(payload(cohort, revision, topic_id))))


def test_offline_envelope_roundtrip_preserves_raw_future_fields_and_provenance(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No network'))
    raw = payload(future_optional={'unknown': 'preserved'})
    cohort = parse_cohort(raw)
    restored = inspect_pack(export_pack(cohort))
    assert restored.raw == raw and restored.articles[0].topic == cohort.articles[0].topic
    assert restored.articles[0].origin == 'imported; review claims unverified'
    assert restored.articles[0].review_state == 'review-needed'


@pytest.mark.parametrize('change', [
    {'schema_version': True}, {'schema_version': 2}, {'topics': []},
    {'cohort_id': '../unsafe'}, {'as_of': '2026-1-1'},
])
def test_invalid_envelopes_refused(change):
    with pytest.raises(ValueError):
        parse_cohort(payload(**change))


@pytest.mark.parametrize('raw', [b'{"schema_version":1,"schema_version":1}',
    b'{"value":NaN}', b'\xff', b'[' * 70 + b']' * 70])
def test_hostile_json_refused_before_topic_use(raw):
    with pytest.raises(ValueError):
        parse_cohort(raw)


def test_pack_refuses_tamper_aliases_links_duplicates_and_unknown_members():
    valid = export_pack(parse_cohort(payload()))
    with zipfile.ZipFile(BytesIO(valid)) as original:
        entries = {name: original.read(name) for name in original.namelist()}
    variants = [
        [('manifest.json', entries['manifest.json']), ('topics.json', entries['topics.json'] + b' ')],
        [('manifest.json', entries['manifest.json']), ('../topics.json', entries['topics.json'])],
        [('manifest.json', entries['manifest.json']), ('TOPICS.JSON', entries['topics.json'])],
        [('topics.json', entries['topics.json']), ('topics.json', entries['topics.json'])],
        [('manifest.json', entries['manifest.json']), ('other.json', b'{}')],
    ]
    for rows in variants:
        stream = BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            for name, data in rows:
                archive.writestr(name, data)
        with pytest.raises(ValueError):
            inspect_pack(stream.getvalue())
    stream = BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        link = zipfile.ZipInfo('topics.json')
        link.create_system = 3
        link.external_attr = (0o120777 << 16)
        archive.writestr('manifest.json', entries['manifest.json'])
        archive.writestr(link, entries['topics.json'])
    with pytest.raises(ValueError, match='Unsafe'):
        inspect_pack(stream.getvalue())


def test_damaged_deflate_stream_is_an_ordinary_pack_refusal():
    damaged = bytearray(export_pack(parse_cohort(payload())))
    with zipfile.ZipFile(BytesIO(damaged)) as archive:
        offset = archive.getinfo('manifest.json').header_offset
    name_len, extra_len = struct.unpack_from('<HH', damaged, offset + 26)
    compressed_start = offset + 30 + name_len + extra_len
    damaged[compressed_start] = 0x07  # reserved DEFLATE block type
    with pytest.raises(ValueError, match='Unreadable'):
        inspect_pack(bytes(damaged))


def test_import_update_export_and_scoped_recovery_preserve_later_user_state(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    p1 = imported(lib)
    assert lib.import_reviewed(p1)
    assert not lib.import_reviewed(imported(lib))
    p2 = imported(lib, revision='2')
    lib.save_note('community:one', 'Private note before import')
    lib.bookmark('community:one', '1')
    lib.record_read('community:one', '1')
    assert lib.import_reviewed(p2)
    lib.save_note('community:one', 'Later Unicode ß private note', expected='Private note before import')
    lib.bookmark('community:one', '2')
    lib.record_read('community:one', '2')
    notes, marks, history = lib.note('community:one'), lib.bookmarks(), lib.history()
    recovery = lib.preview_rollback('synthetic:community')
    assert recovery.current_revision == '2' and recovery.previous_revision == '1'
    archive = export_pack(lib.cohorts()[1])
    assert b'Later Unicode' not in inspect_pack(archive).raw
    lib.rollback_import('synthetic:community', expected_generation=lib.generation)
    reopened = LearningLibrary(tmp_path, parse_cohort(payload()))
    assert reopened.find('community:one', '1') is not None
    assert reopened.find('community:one', '2') is None
    assert reopened.note('community:one') == notes
    assert reopened.bookmarks() == marks and reopened.history() == history


def test_protected_shipped_topics_and_same_revision_conflict_are_refused(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    for cohort, identity in [('synthetic:shipped', 'community:one'), ('other', 'learning:shipped')]:
        with pytest.raises(ValueError, match='trusted'):
            imported(lib, cohort=cohort, topic_id=identity)
    lib.import_reviewed(imported(lib))
    changed = json.loads(payload('synthetic:community', '1', 'community:one'))
    changed['topics'][0]['body'] = 'Changed bytes for the same named revision.'
    preview = lib.preview_import(export_pack(parse_cohort(json.dumps(changed).encode())))
    with pytest.raises(ValueError, match='Conflicting'):
        lib.import_reviewed(preview)
    assert lib.find('community:one', '1').topic.body.startswith('Keep')


def test_stale_preview_and_forged_digest_do_not_change_authority(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    first, stale = imported(lib), imported(lib, cohort='second', topic_id='community:two')
    lib.import_reviewed(first)
    generation = lib.generation
    with pytest.raises(ValueError, match='changed'):
        lib.import_reviewed(stale)
    with pytest.raises(ValueError, match='Changed'):
        lib.import_reviewed(replace(first, digest='0' * 64))
    assert lib.generation == generation
    assert lib.find('community:two', '1') is None


def test_cross_cohort_identity_collision_is_checked_again_on_rollback(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.import_reviewed(imported(lib, cohort='a', topic_id='shared:x'))
    lib.import_reviewed(imported(lib, cohort='a', revision='2', topic_id='only:a'))
    lib.import_reviewed(imported(lib, cohort='b', topic_id='shared:x'))
    before = lib.generation
    with pytest.raises(ValueError, match='conflict'):
        lib.rollback_import('a', expected_generation=before)
    assert lib.generation == before
    assert lib.find('only:a', '2') is not None


def test_combined_index_count_and_storage_bounds_are_atomic(tmp_path, monkeypatch):
    from core import learning_library as library
    from core import learning_topic_search as search
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.import_reviewed(imported(lib))
    pending = imported(lib, cohort='another', topic_id='community:two')
    monkeypatch.setattr(search, 'MAX_TOPICS', 2)
    with pytest.raises(ValueError, match='count'):
        lib.import_reviewed(pending)
    assert lib.generation == 1
    monkeypatch.setattr(search, 'MAX_TOPICS', 40000)
    monkeypatch.setattr(library, 'MAX_STORED_REVISIONS', 1)
    with pytest.raises(ValueError, match='storage'):
        lib.import_reviewed(pending)
    assert lib.generation == 1


def test_sql_failure_rolls_back_pack_content_and_activation_without_touching_notes(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.save_note('learning:shipped', 'Keep this exact note')
    with sqlite3.connect(lib.database) as db:
        db.execute("CREATE TRIGGER fail_import BEFORE INSERT ON active_cohorts BEGIN SELECT RAISE(ABORT,'synthetic fault'); END")
    with pytest.raises(sqlite3.IntegrityError):
        lib.import_reviewed(imported(lib))
    with sqlite3.connect(lib.database) as db:
        assert db.execute('SELECT COUNT(*) FROM cohorts').fetchone()[0] == 0
    assert lib.generation == 0 and lib.note('learning:shipped') == 'Keep this exact note'


def test_stored_content_tamper_is_retained_and_refused_not_silently_rebuilt(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.import_reviewed(imported(lib))
    with sqlite3.connect(lib.database) as db:
        db.execute('UPDATE cohorts SET raw=?', (payload('changed', topic_id='changed:one'),))
    with pytest.raises(ValueError, match='changed'):
        lib.cohorts()
    assert lib.generation == 1


def test_history_is_bounded_and_notes_are_literal(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    for _ in range(1002):
        lib.record_read('learning:shipped', '1')
    assert len(lib.history(1000)) == 1000
    lib.save_note('learning:shipped', '<literal> ß')
    assert lib.note('learning:shipped') == '<literal> ß'
    with pytest.raises(ValueError):
        lib.save_note('learning:shipped', 'x' * 65537)
    assert lib.note('learning:shipped') == '<literal> ß'


def test_selected_export_is_atomic_guarded_and_retains_exact_recovery(tmp_path):
    path = tmp_path/'transfer.learning.zip'
    first = export_pack(parse_cohort(payload()))
    second = export_pack(parse_cohort(payload(revision='2')))
    assert write_pack_file(path, first, expected_digest=None) is None
    with pytest.raises(ValueError, match='changed'):
        write_pack_file(path, second, expected_digest=None)
    assert read_pack_file(path) == first
    backup = write_pack_file(path, second, expected_digest=sha256(first).hexdigest())
    assert backup.read_bytes() == first and read_pack_file(path) == second
    write_pack_file(path, backup.read_bytes(), expected_digest=sha256(second).hexdigest())
    assert read_pack_file(path) == first


def test_export_replace_failure_keeps_old_file_and_unique_backup(tmp_path, monkeypatch):
    from core import learning_library as library
    path = tmp_path/'transfer.learning.zip'
    first = export_pack(parse_cohort(payload()))
    path.write_bytes(first)
    monkeypatch.setattr(library.os, 'replace', lambda *args: (_ for _ in ()).throw(OSError('synthetic replace failure')))
    with pytest.raises(OSError, match='synthetic'):
        write_pack_file(path, export_pack(parse_cohort(payload(revision='2'))), expected_digest=sha256(first).hexdigest())
    assert path.read_bytes() == first
    backups = list(tmp_path.glob('*.previous'))
    assert len(backups) == 1 and backups[0].read_bytes() == first
    assert not list(tmp_path.glob('*.tmp'))


def test_shipped_asset_loads_through_canonical_parser_without_a_user_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('No network'))
    content = bundled_cohort()
    assert content.revision == '104' and len(content.articles) == 163
    assert {article.review_state for article in content.articles} == {'reviewed-source'}
    lib = LearningLibrary(tmp_path, content)
    assert lib.articles() == content.articles


def test_stale_note_draft_is_refused_without_losing_either_text(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.save_note('learning:shipped', 'First writer')
    with pytest.raises(ValueError, match='Note changed'):
        lib.save_note('learning:shipped', 'Stale writer draft')
    assert lib.note('learning:shipped') == 'First writer'
    lib.save_note('learning:shipped', 'Reviewed new text', expected='First writer')
    assert lib.note('learning:shipped') == 'Reviewed new text'


def test_exact_shipped_export_can_be_reviewed_as_no_change_without_replacing_trust(tmp_path):
    lib = LearningLibrary(tmp_path, parse_cohort(payload()))
    lib.save_note('learning:shipped', 'Private note stays here')
    preview = lib.preview_import(export_pack(lib.bundled))
    assert preview.already_active
    assert not lib.import_reviewed(preview)
    assert lib.generation == 0 and lib.note('learning:shipped') == 'Private note stays here'
    assert lib.bundled.articles[0].origin == 'bundled'


def test_file_transfer_to_a_fresh_offline_profile_excludes_personal_state(tmp_path):
    sender = LearningLibrary(tmp_path/'sender', parse_cohort(payload()))
    sender.import_reviewed(imported(sender))
    sender.save_note('community:one', 'Sender-only private note')
    sender.bookmark('community:one', '1')
    sender.record_read('community:one', '1')
    raw = export_pack(sender.cohorts()[1])
    receiver = LearningLibrary(tmp_path/'receiver', parse_cohort(payload()))
    assert receiver.import_reviewed(receiver.preview_import(raw))
    assert receiver.cohorts()[1].raw == sender.cohorts()[1].raw
    assert receiver.note('community:one') == '' and not receiver.bookmarks() and not receiver.history()


def test_complete_library_admits_40000_and_retains_authority_after_40001_refusal(tmp_path):
    content = bundled_cohort()
    lib = LearningLibrary(tmp_path, content)
    envelope = json.loads(payload('scale:cohort', topic_id='scale:topic'))
    template = envelope['topics'][0]
    envelope['topics'] = [dict(template, topic_id=f'scale:{number:05d}')
                          for number in range(40000 - len(content.articles))]
    cohort = parse_cohort(json.dumps(envelope).encode())
    lib.import_reviewed(lib.preview_import(export_pack(cohort)))
    assert len(lib.articles()) == 40000
    lib.save_note('learning:recovery', 'Preserve this state during a refused update.')
    envelope['revision'] = '2'
    envelope['topics'].append(dict(template, topic_id='scale:extra'))
    preview = lib.preview_import(export_pack(parse_cohort(json.dumps(envelope).encode())))
    with pytest.raises(ValueError, match='count'):
        lib.import_reviewed(preview)
    assert lib.generation == 1 and lib.cohorts()[1].revision == '1'
    assert lib.note('learning:recovery') == 'Preserve this state during a refused update.'
