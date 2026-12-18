import copy
import json
from pathlib import Path

import pytest

from core import manager_saved_work_compatibility as compatibility

FIXTURE = Path(__file__).with_name('fixtures') / 'saved-work-alpha2-alpha7.json'
PAIR = dict(component='collectigen.media-organizer',
            from_version='0.7.0-alpha.2', to_version='0.7.0-alpha.7')


def evidence():
    return json.loads(FIXTURE.read_text(encoding='utf-8'))


def complete():
    value = copy.deepcopy(evidence())
    value['unsupported'] = []
    return value


def evaluate(value, **overrides):
    return compatibility.evaluate(value, **{**PAIR, **overrides})


def test_exact_pair_with_closed_evidence_is_qualified():
    verdict = evaluate(complete())
    assert verdict.status == compatibility.QUALIFIED
    assert verdict.qualified
    assert [record.id for record in verdict.records] == [
        'image_annotation_sidecar', 'library_profile_registry', 'tag_store',
        'generation_prompt_preset']
    assert all(record.status == compatibility.QUALIFIED for record in verdict.records)
    assert verdict.unsupported == ()
    assert '0.7.0-alpha.2' in verdict.visible and '0.7.0-alpha.7' in verdict.visible


def test_packaged_pair_keeps_explicit_unsupported_cases():
    verdict = evaluate(evidence())
    assert verdict.status == compatibility.UNSUPPORTED
    assert not verdict.qualified
    text = ' '.join(verdict.unsupported)
    assert 'knowledge_lifecycle_enrollment' in text
    assert 'image_backup_receipts' in text
    assert 'unsupported' in verdict.visible


def test_evidence_for_another_pair_is_unknown():
    assert evaluate(complete(), from_version='0.7.0-alpha.3').status == compatibility.UNKNOWN
    assert evaluate(complete(), to_version='0.7.0-alpha.6').status == compatibility.UNKNOWN


def test_missing_required_record_is_unsupported():
    value = complete()
    value['records'] = [item for item in value['records'] if item['id'] != 'tag_store']
    verdict = evaluate(value)
    assert verdict.status == compatibility.UNSUPPORTED
    assert 'System Knowledge tag store' in verdict.reason


def test_failed_step_is_unsupported():
    value = complete()
    value['records'][0]['reverse'] = 'fail'
    verdict = evaluate(value)
    assert verdict.status == compatibility.UNSUPPORTED
    assert 'reverse' in verdict.reason


def test_schema_drift_is_unsupported_even_with_passing_steps():
    value = complete()
    value['records'][2]['schema_version'] = 12
    verdict = evaluate(value)
    assert verdict.status == compatibility.UNSUPPORTED
    assert 'schema 12' in verdict.reason


def test_unknown_record_type_is_refused():
    value = complete()
    extra = copy.deepcopy(value['records'][0])
    extra['id'] = 'mystery_record'
    value['records'].append(extra)
    verdict = evaluate(value)
    assert verdict.status == compatibility.UNSUPPORTED
    assert 'Unknown saved record type' in verdict.reason


def test_declared_migration_hold_is_refused():
    value = complete()
    value['unsupported'] = [{'id': 'application_migration_state',
                             'reason': 'no reversible migration'}]
    verdict = evaluate(value)
    assert verdict.status == compatibility.UNSUPPORTED
    assert 'application_migration_state' in verdict.reason


@pytest.mark.parametrize('mutation', [
    lambda value: value.update(extra=1),
    lambda value: value['pair'].update(platform=''),
    lambda value: value['records'][0].update(unknown_field=True),
    lambda value: value['records'][0].update(reader_sha256='xyz'),
    lambda value: value.__setitem__('schema', 2),
])
def test_malformed_evidence_fails_closed(mutation):
    value = complete()
    mutation(value)
    assert evaluate(value).status == compatibility.UNKNOWN


def test_components_without_a_contract_stay_unknown():
    verdict = compatibility.evaluate(complete(), component='collectigen.generate',
                                     from_version=PAIR['from_version'], to_version=PAIR['to_version'])
    assert verdict.status == compatibility.NOT_APPLICABLE
    assert not verdict.qualified


def test_loader_is_bounded_and_refuses_links_and_oversize(tmp_path):
    valid = tmp_path / 'valid.json'
    valid.write_text(json.dumps(complete()), encoding='utf-8')
    assert compatibility.load_evidence(valid)['schema'] == 1
    assert compatibility.load_evidence(tmp_path / 'missing.json') is None

    broken = tmp_path / 'broken.json'
    broken.write_text('{', encoding='utf-8')
    assert compatibility.load_evidence(broken) is None

    large = tmp_path / 'large.json'
    large.write_bytes(b' ' * (compatibility.MAX_EVIDENCE_BYTES + 1))
    assert compatibility.load_evidence(large) is None

    link = tmp_path / 'link.json'
    try:
        link.symlink_to(valid)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks are not available here')
    assert compatibility.load_evidence(link) is None


def test_visible_text_has_no_path_and_no_actions():
    verdict = evaluate(complete())
    text = verdict.visible
    assert ':\\' not in text and '/home' not in text and 'Users' not in text
    assert 'Rollback' not in text and 'Install' not in text


def test_supplied_evidence_summary_is_qualified_and_path_free(tmp_path):
    directory = compatibility.evidence_directory(tmp_path)
    directory.mkdir(parents=True)
    (directory / 'organizer.json').write_text(json.dumps(complete()), encoding='utf-8')
    text = compatibility.load_summaries(tmp_path, 'collectigen.media-organizer')
    assert text.startswith('Saved-data compatibility: qualified')
    assert str(tmp_path) not in text and 'Users' not in text


def test_supplied_evidence_reports_explicit_unsupported_cases(tmp_path):
    directory = compatibility.evidence_directory(tmp_path)
    directory.mkdir(parents=True)
    (directory / 'organizer.json').write_text(json.dumps(evidence()), encoding='utf-8')
    text = compatibility.load_summaries(tmp_path, 'collectigen.media-organizer')
    assert 'unsupported' in text
    assert 'knowledge_lifecycle_enrollment' in text


def test_no_evidence_or_broken_evidence_is_never_qualified(tmp_path):
    assert compatibility.load_summaries(tmp_path, 'collectigen.media-organizer') == compatibility.REASON_NOT_VERIFIED
    directory = compatibility.evidence_directory(tmp_path)
    directory.mkdir(parents=True)
    (directory / 'broken.json').write_text('{', encoding='utf-8')
    assert compatibility.load_summaries(tmp_path, 'collectigen.media-organizer') == compatibility.REASON_NOT_VERIFIED


def test_summary_ignores_other_components(tmp_path):
    directory = compatibility.evidence_directory(tmp_path)
    directory.mkdir(parents=True)
    (directory / 'organizer.json').write_text(json.dumps(complete()), encoding='utf-8')
    assert compatibility.load_summaries(tmp_path, 'collectigen.train') == compatibility.REASON_NOT_VERIFIED
