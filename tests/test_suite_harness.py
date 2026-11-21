"""Suite inventory drift and evidence-boundary regressions; no app/runtime launches."""
import copy
import json
from pathlib import Path

import pytest

from tools import suite_harness as harness
from tools.test_suites import plan_for_paths, suite_test_modules, validate_suite_manifest


@pytest.fixture
def catalog(tmp_path):
    payload=json.loads(harness.CATALOG.read_bytes())
    path=tmp_path/'catalog.json'
    def save():path.write_text(json.dumps(payload),encoding='utf-8');return path
    return payload,save


def test_current_suite_inventory_has_no_unowned_modules_components_or_journeys():
    assert validate_suite_manifest()==()
    report=harness.audit()
    assert report['errors']==[]
    assert report['status']=='passed' and report['areas']
    assert report['execution_status']=='not_run_by_audit'
    assert report['release_qualification']=='not_assessed'
    assert all(a['release_qualification']=='not_assessed' for a in report['areas'])


def test_each_harness_area_selects_actual_canonical_source_modules(monkeypatch):
    report=harness.audit()
    # Reuse this unchanged validated inventory while testing each area's plan.
    monkeypatch.setattr(harness,'audit',lambda *a,**k:report)
    for area in json.loads(harness.CATALOG.read_bytes())['areas']:
        result=harness.plan(area['id'])
        assert result['test_modules']
        assert result['source_command'][2:4]==['tools/test_suites.py','run']
        expected=sorted(set().union(*(set(suite_test_modules(s)) for s in area['suites'])))
        assert result['test_modules']==expected
        assert result['execution_status']=='not_run_by_plan'


@pytest.mark.parametrize('change,message',[
    (lambda p:p['areas'][0]['suites'].append('missing-domain'),'unknown named test suite'),
    (lambda p:p['areas'][0]['journeys'].append('missing-workflow'),'unknown UI journey'),
    (lambda p:p['areas'][1]['journeys'].append(p['areas'][0]['journeys'][0]),'multiple accountable areas'),
    (lambda p:p['aspects'].append('new-safety-boundary'),'Test aspect has no owner'),
    (lambda p:p['areas'][0]['roadmap_ids'].append('UNKNOWN-999'),'unknown roadmap owner'),
    (lambda p:p['areas'][0]['gates'][0]['harnesses'].append('tools/missing_harness.py'),'missing source definition'),
    (lambda p:p['areas'][0]['gates'][0]['harnesses'].append('../private.json'),'unsafe source reference'),
    (lambda p:p['areas'][0]['gates'][0]['harnesses'].append('data/user/index.json'),'outside first-party harness boundary'),
    (lambda p:p['areas'][0]['gates'][0]['harnesses'].append('tools/trainer-sources/runtime.py'),'runtime/private/vendor'),
])
def test_drift_and_unsafe_references_fail_closed(catalog,change,message):
    payload,save=catalog;change(payload)
    report=harness.audit(catalog=save())
    assert report['status']=='failed'
    assert any(message in e for e in report['errors'])


def test_new_component_cannot_be_silently_left_without_a_harness(monkeypatch):
    original=harness.component_manifests
    monkeypatch.setattr(harness,'component_manifests',lambda root:[*original(root),'suite_core/new-app/MODULE_MANIFEST.json'])
    report=harness.audit()
    assert 'Component has no harness area: suite_core/new-app/MODULE_MANIFEST.json' in report['errors']


def test_removing_a_registered_journey_is_a_coverage_failure(catalog):
    payload,save=catalog;removed=payload['areas'][0]['journeys'].pop()
    assert 'UI journey has no harness area: '+removed in harness.audit(catalog=save())['errors']


def test_removed_named_domain_and_area_are_detected(catalog):
    payload,save=catalog;payload['areas']=[a for a in payload['areas'] if a['id']!='learning']
    report=harness.audit(catalog=save())
    assert 'Named suite has no harness area: learning-library' in report['errors']


def test_fake_qualification_status_is_not_a_catalog_authority(catalog):
    payload,save=catalog
    payload['areas'][0]['gates'][0]['status']='passed'
    with pytest.raises(ValueError,match='gate fields invalid'):harness.audit(catalog=save())


def test_duplicate_json_key_is_not_silently_accepted(tmp_path):
    path=tmp_path/'bad.json';path.write_text('{"schema_version":1,"schema_version":2}')
    with pytest.raises(ValueError,match='duplicate JSON key'):harness.audit(catalog=path)


def test_incomplete_journeys_cannot_be_promoted_by_a_valid_inventory(capsys):
    report=harness.audit()
    pending=sum(report['journey_states'].get(s,0) for s in ('partial','planned'))
    if not pending:pytest.skip('All journey declarations now pass; audit still does not qualify a release')
    assert harness.main(['--require-journeys-passing','--json'])==1
    assert json.loads(capsys.readouterr().out)['required_journey_gate']=='incomplete'


def test_harness_sources_route_to_their_specific_suite():
    for path in ('tools/acceptance/runner.py','tools/acceptance/windows_accessibility.ps1','tools/suite_harness.py','tools/suite-harness.json',
                 'docs/UI_JOURNEYS.json','suite_core/manager/MODULE_MANIFEST.json'):
        result=plan_for_paths([path])
        assert 'acceptance-harness' in result['suites']
        assert not result['unknown_paths']


def test_invalid_area_does_not_select_an_arbitrary_suite():
    with pytest.raises(ValueError,match='exactly one known'):harness.plan('nonexistent')


def test_missing_live_recipes_and_fake_hardware_claims_remain_explicit(catalog,capsys):
    report=harness.audit()
    assert {g['area'] for g in report['harness_adaptation_gaps']} >= {'generation-image','models-ai','model-chat'}
    assert harness.main(['--require-executable-gates','--json'])==1
    assert json.loads(capsys.readouterr().out)['required_executor_gate']=='incomplete'
    payload,save=catalog
    area=next(a for a in payload['areas'] if a['id']=='model-chat')
    next(g for g in area['gates'] if g['level']=='hardware')['mode']='source_fixture'
    assert any('source fixture cannot be a hardware executor' in e for e in harness.audit(catalog=save())['errors'])
