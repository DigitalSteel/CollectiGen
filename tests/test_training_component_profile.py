from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import runpy

import pytest

from core import training_component_profile as profile
from core import training_local_components as components
from core import training_model_layout as layout
from core.training_process import _bytes
from core.background_jobs import BackgroundJobManager
from test_training_local_components import selection
from training_component_fixtures import (FILES, alphabet_tokens, mutable_blobs,
    replace_json, replace_merges, replace_vocabulary,
    tokenizer_blobs, vocabulary, write_tokenizer)


def _merge_rows(blobs):
    return [tuple(row.split()) for row in blobs['merges.txt'].decode('utf-8').splitlines()[1:]]


@pytest.mark.parametrize('role', (1, 2))
def test_complete_generated_byte_bpe_profile_matches_and_keeps_slots_distinct(role):
    row = profile.inspect_tokenizer(tokenizer_blobs(role), role)
    assert row == {'status': 'matched', 'vocabulary_size': 49_408,
                   'merges': 48_894, 'context': 77, 'embedding_rows': 49_408}
    assert tokenizer_blobs(1)['vocab.json'] != tokenizer_blobs(2)['vocab.json']


@pytest.mark.parametrize(('fault', 'expected'), [
    ('overflow', 'unsupported_vocabulary'), ('gap', 'unsupported_vocabulary'),
    ('id_type', 'invalid_layout'), ('missing_alphabet', 'unsupported_vocabulary'),
    ('wrong_special', 'unsupported_tokenizer_special_ids'),
    ('wrong_config', 'unsupported_tokenizer_configuration'),
    ('config_directed_loader', 'unsupported_tokenizer_configuration'),
    ('extra_merge', 'unsupported_merges'), ('duplicate_merge', 'unsupported_merges'),
    ('unknown_operand', 'unsupported_merges'), ('wrong_rank', 'unsupported_merges'),
    ('output_absent', 'unsupported_merges'),
])
def test_complete_generated_profile_rejects_each_structural_mutation(fault, expected):
    blobs = mutable_blobs(1)
    vocab = vocabulary(blobs)
    rows = _merge_rows(blobs)
    if fault in {'overflow', 'gap'}:
        # A complete 49,408-entry map cannot have an in-range gap without an
        # out-of-range ID; exercise both names explicitly at that boundary.
        vocab[alphabet_tokens()[2]] = 49_408
        replace_vocabulary(blobs, vocab)
    elif fault == 'id_type':
        vocab[alphabet_tokens()[0]] = True
        replace_vocabulary(blobs, vocab)
    elif fault == 'missing_alphabet':
        del vocab[alphabet_tokens()[2]]
        replace_vocabulary(blobs, vocab)
    elif fault == 'wrong_special':
        vocab[alphabet_tokens()[0]] = 49_406
        vocab['<|startoftext|>'] = 0
        replace_vocabulary(blobs, vocab)
    elif fault == 'wrong_config':
        config = json.loads(blobs['tokenizer_config.json'])
        config['errors'] = 'strict'
        replace_json(blobs, 'tokenizer_config.json', config)
    elif fault == 'config_directed_loader':
        config = json.loads(blobs['tokenizer_config.json'])
        config['auto_map'] = {'AutoTokenizer': 'generated_not_loaded'}
        replace_json(blobs, 'tokenizer_config.json', config)
    elif fault == 'extra_merge':
        rows.append(rows[0])
        replace_merges(blobs, rows)
    elif fault == 'duplicate_merge':
        rows[1] = rows[0]
        replace_merges(blobs, rows)
    elif fault == 'unknown_operand':
        rows[0] = ('not_an_atom', rows[0][1])
        replace_merges(blobs, rows)
    elif fault == 'wrong_rank':
        # This output is a valid token from row zero, but it is referenced
        # before row zero makes it available.
        first = ''.join(rows[0])
        rows[0], rows[1] = (first, rows[1][1]), rows[0]
        replace_merges(blobs, rows)
    elif fault == 'output_absent':
        missing = ''.join(rows[0])
        identifier = vocab.pop(missing)
        # Preserve the preceding cardinality/ID checks so this reaches the
        # merge-closure guard rather than merely looking like a short vocab.
        vocab['unreachable_generated_token'] = identifier
        replace_vocabulary(blobs, vocab)
    assert profile.inspect_tokenizer(blobs, 1) == profile.empty_row(expected)


def _matched_header(raw, role, catalog):
    return {'status': 'matched', 'header_sha256': hashlib.sha256(raw).hexdigest(),
            'expected': layout.EXPECTED_COUNTS[role], 'actual': layout.EXPECTED_COUNTS[role],
            'missing': 0, 'unexpected': 0, 'shape_mismatch': 0, 'dtype_mismatch': 0}


def _full_selection(selection, tmp_path):
    first = write_tokenizer(tmp_path / 'generated tokenizer 1', 1)
    second = write_tokenizer(tmp_path / 'generated tokenizer 2', 2)
    return replace(selection, tokenizer_1=str(first), tokenizer_2=str(second))


def test_structural_simulation_profile_binds_full_generated_tokenizer_rows(selection, tmp_path, monkeypatch):
    """Structural simulation only: a mocked header is not native model proof."""
    selected = _full_selection(selection, tmp_path)
    expected = components.inspect_local_components(selected)['binding_sha256']
    monkeypatch.setattr(layout, 'analyze_header', _matched_header)
    report = profile.inspect_component_profile(selected, expected_binding=expected)
    assert report['status'] == 'component_profile_checked'
    assert report['component_profile_verified'] is True
    assert report['tokenizers'] == {'tokenizer_1': {'status': 'matched', **profile.MEASUREMENTS},
                                    'tokenizer_2': {'status': 'matched', **profile.MEASUREMENTS}}
    assert report['model_layout_check']['model_layout_verified'] is True
    assert all(report[name] is False for name in profile.FALSE_FLAGS)
    assert profile.validate_report(report, selected, expected) == report
    raw = _bytes(report)
    assert all(token not in raw for token in (alphabet_tokens()[0].encode('utf-8'),
                                               b'<|startoftext|>', b'auto_map'))


def test_structural_simulation_reinspection_holds_component_profile_after_tokenizer_drift(selection, tmp_path, monkeypatch):
    """Structural simulation only: verifies shared post-observation stale rejection."""
    selected = _full_selection(selection, tmp_path)
    expected = components.inspect_local_components(selected)['binding_sha256']
    monkeypatch.setattr(layout, 'analyze_header', _matched_header)
    original = profile.inspect_tokenizer
    changed = False
    def mutate_after_observation(blobs, role):
        nonlocal changed
        result = original(blobs, role)
        if role == 1 and not changed:
            changed = True
            path = Path(selected.tokenizer_1) / 'vocab.json'
            path.write_bytes(path.read_bytes() + b' ')
        return result
    monkeypatch.setattr(profile, 'inspect_tokenizer', mutate_after_observation)
    report = profile.inspect_component_profile(selected, expected_binding=expected)
    assert report['status'] == 'held' and not report['component_profile_verified']
    assert report['tokenizers'] == {'tokenizer_1': profile.empty_row(),
                                    'tokenizer_2': {'status': 'matched', **profile.MEASUREMENTS}}
    assert report['model_layout_check']['component_check']['components']['tokenizer_1']['status'] == 'changed'


@pytest.mark.parametrize('fault', ('authority', 'tokenizer_measurement', 'tokenizer_status', 'private_field', 'layout'))
def test_component_profile_validation_rejects_forged_rows_without_raw_tokenizer_content(selection, tmp_path, monkeypatch, fault):
    """Structural simulation only: report validation has no selected-file reads."""
    selected = _full_selection(selection, tmp_path)
    expected = components.inspect_local_components(selected)['binding_sha256']
    monkeypatch.setattr(layout, 'analyze_header', _matched_header)
    report = deepcopy(profile.inspect_component_profile(selected, expected_binding=expected))
    if fault == 'authority':
        report['component_profile_verified'] = False
    elif fault == 'tokenizer_measurement':
        report['tokenizers']['tokenizer_1']['merges'] = 1
    elif fault == 'tokenizer_status':
        report['tokenizers']['tokenizer_1']['status'] = 'not_checked'
    elif fault == 'private_field':
        report['tokenizers']['tokenizer_1']['vocab'] = vocabulary(tokenizer_blobs(1))
    else:
        report['model_layout_check']['model_layout_verified'] = False
    with pytest.raises(ValueError):
        profile.validate_report(report, selected, expected)


def test_profile_reports_held_when_a_shared_component_binding_is_not_current(selection, tmp_path, monkeypatch):
    """Structural simulation only: a stale reviewed binding cannot retain profile authority."""
    selected = _full_selection(selection, tmp_path)
    expected = components.inspect_local_components(selected)['binding_sha256']
    monkeypatch.setattr(layout, 'analyze_header', _matched_header)
    report = profile.inspect_component_profile(selected, expected_binding='0' * 64)
    assert report['status'] == 'held' and not report['component_profile_verified']
    # The bounded observations may be retained, but an unreviewed binding can
    # never turn them into profile authority.
    assert report['tokenizers'] == {'tokenizer_1': {'status': 'matched', **profile.MEASUREMENTS},
                                    'tokenizer_2': {'status': 'matched', **profile.MEASUREMENTS}}
    assert report['model_layout_check']['model_layout_verified'] is False
    assert profile.validate_report(report, selected, '0' * 64) == report


def test_generated_fixture_stays_under_explicit_named_file_bounds():
    for role in (1, 2):
        blobs = tokenizer_blobs(role)
        assert tuple(blobs) == FILES
        assert len(blobs['vocab.json']) <= 8 * 1024 * 1024
        assert len(blobs['merges.txt']) <= 4 * 1024 * 1024


@pytest.mark.skipif(os.name != 'nt', reason='Contained Windows component helper')
def test_contained_profile_keeps_selected_reads_off_controller_and_preserves_layout_hold(selection, tmp_path, monkeypatch):
    selected = _full_selection(selection, tmp_path)
    expected = components.inspect_local_components(selected)['binding_sha256']
    root = tmp_path / 'owned-profile-control'; root.mkdir()
    original_open, original_stat = Path.open, Path.stat
    def guard(function):
        def checked(path, *args, **kwargs):
            assert not any(path.is_relative_to(folder) for folder in selected.roots()), 'Controller read selected data'
            return function(path, *args, **kwargs)
        return checked
    jobs = BackgroundJobManager()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(Path, 'open', guard(original_open))
            patch.setattr(Path, 'stat', guard(original_stat))
            report = profile.ContainedComponentProfileService().check_profile(selected, root, jobs, expected_binding=expected)
        assert report['status'] == 'held' and not report['component_profile_verified']
        assert report['model_layout_check']['layouts']['base']['status'] == 'mismatch'
        assert all(row['status'] == 'matched' for row in report['tokenizers'].values())
        assert not jobs.active()
    finally:
        jobs.shutdown()
    for path in root.rglob('*'):
        if path.is_file():
            raw = path.read_bytes()
            assert b'synthetic-private-marker' not in raw
            assert all(str(folder).encode() not in raw for folder in selected.roots())


@pytest.mark.parametrize('flags', (['--component-profile'], ['--model-layout'],
    ['--component-profile', '--model-layout', '--expected-binding', 'a' * 64]))
def test_cli_rejects_missing_binding_or_ambiguous_profile_before_io(tmp_path, flags, capsys):
    cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'tools' / 'qualify_local_components.py'))
    args = ['--registry', str(tmp_path / 'registry'), '--registry-revision', 'a' * 64,
        '--base-id', 'sha256:' + 'b' * 64, '--base-file', str(tmp_path / 'base'),
        '--tokenizer-1', str(tmp_path / 'one'), '--tokenizer-2', str(tmp_path / 'two'),
        '--work-root', str(tmp_path / 'work'), '--report', str(tmp_path / 'report.json'), *flags]
    with pytest.raises(SystemExit) as stopped:
        cli['main'](args)
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert ('require --expected-binding' if len(flags) == 1 else 'not both') in error
    assert not (tmp_path / 'work').exists()
    assert not (tmp_path / 'report.json').exists()
