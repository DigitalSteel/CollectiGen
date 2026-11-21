"""Detached native observation parity, authority drift and worker cancellation."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from pathlib import Path
import threading

import pytest

from core.refinement_observation_request import prepare_native_observation, observe_native_request
from tests.test_relation_native_snapshot import native_profile, capture


def prepare(profile):
    return prepare_native_observation(*profile, source_id='source', source_value='white footwear',
                                      extra_dependencies={'scope':'synthetic'})


@pytest.mark.parametrize('case', ['positive','missing_link','missing_compound','ambiguous'])
def test_detached_worker_matches_original_native_observation(tmp_path, case):
    profile=native_profile(tmp_path,case);expected=capture(profile)
    request=prepare(profile)
    with ThreadPoolExecutor(max_workers=1) as pool:
        observed=pool.submit(observe_native_request,request).result(timeout=5)
    assert observed==expected
    occurrence=observed.occurrences[0]
    assert observed.plan(occurrence,selected_id='boots',reviewed=True)==expected.plan(
        occurrence,selected_id='boots',reviewed=True)


def test_preparation_has_no_filesystem_reads_or_lock_admission(tmp_path, monkeypatch):
    profile=native_profile(tmp_path)
    def forbidden(*args,**kwargs):raise AssertionError('Filesystem/admission on preparation thread')
    with monkeypatch.context() as m:
        for name in ('read_bytes','exists','stat'):
            m.setattr(Path,name,forbidden)
        m.setattr(profile[2],'_admission',forbidden)
        m.setattr(profile[2],'_verify_authority',forbidden)
        request=prepare(profile)
    assert observe_native_request(request)==capture(profile)


def test_request_detaches_draft_catalog_and_unknown_fields(tmp_path):
    profile=native_profile(tmp_path);expected=capture(profile);request=prepare(profile)
    profile[-1].objects[0].tags.append('new local draft')
    profile[-1].source['wd']['unknown']['keep']=False
    profile[1].categories['footwear'].description='later catalog draft'
    assert observe_native_request(request)==expected
    assert observe_native_request(prepare(profile))!=expected
    with pytest.raises(FrozenInstanceError):request.admission_root='other'
    assert request.payload.to_value()['image']['source']['wd']['unknown']['keep'] is True


@pytest.mark.parametrize('participant', ['tags.json','categories.json','relationships.json','consumer_policies.json'])
def test_changed_native_participant_refuses_detached_delivery(tmp_path,participant):
    profile=native_profile(tmp_path);request=prepare(profile)
    path=tmp_path/'data/user'/participant;path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='changed'):observe_native_request(request)


def test_default_pair_parity_and_changed_tracking_hold(tmp_path):
    from core.default_tag_identity import admit_default_tag_identity
    profile=native_profile(tmp_path);knowledge=profile[0]
    tracking=knowledge.path.with_name('default_sync_tracking.json')
    tracking.write_text('{"records":{"tags":{}}}',encoding='utf-8')
    context=admit_default_tag_identity(knowledge._loaded_bytes,tracking.read_bytes(),
        tags_identity=str(knowledge.path.absolute()),tracking_identity=str(tracking.absolute()),
        required_ids=('source',),generation=knowledge.default_identity_generation)
    knowledge.bind_default_identity_context(context,pair_revision=context.revision)
    request=prepare(profile);assert observe_native_request(request)==capture(profile)
    tracking.write_bytes(tracking.read_bytes()+b' ')
    with pytest.raises(ValueError,match='pair changed'):observe_native_request(request)


def test_cancel_before_and_during_read_returns_no_snapshot(tmp_path):
    profile=native_profile(tmp_path);request=prepare(profile)
    before={p:p.read_bytes() for p in (tmp_path/'data/user').iterdir() if p.is_file()}
    with pytest.raises(InterruptedError):observe_native_request(request,checkpoint=lambda:False)
    calls=[]
    def checkpoint():calls.append(1);return len(calls)<5
    with pytest.raises(InterruptedError):observe_native_request(request,checkpoint=checkpoint)
    assert len(calls)==5
    assert {p:p.read_bytes() for p in before}==before


def test_worker_acquires_and_drains_original_admission_on_its_thread(tmp_path,monkeypatch):
    from contextlib import contextmanager
    from core.automation_rule_conversion import RulePairAdmission
    profile=native_profile(tmp_path);admission=RulePairAdmission(profile[0].path.parent)
    profile[0].rule_pair_admission=admission;profile[2].rule_pair_admission=admission
    request=prepare(profile);owner=threading.get_ident();threads=[]
    original=RulePairAdmission.admit
    @contextmanager
    def admitted(self,**kwargs):
        threads.append(('enter',threading.get_ident()))
        with original(self,**kwargs):yield
        threads.append(('exit',threading.get_ident()))
    monkeypatch.setattr(RulePairAdmission,'admit',admitted)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result=pool.submit(observe_native_request,request).result(timeout=5)
    assert result.occurrences[0].owner_id=='a'
    assert len(threads)==2 and threads[0][1]==threads[1][1]!=owner
    pending=admission.pending_root;pending.mkdir();(pending/'unknown').write_text('synthetic hold')
    with ThreadPoolExecutor(max_workers=1) as pool:
        with pytest.raises(RuntimeError):pool.submit(observe_native_request,request).result(timeout=5)


def test_replaced_binding_and_wrong_native_types_refuse_request(tmp_path):
    from core.automation_rule_conversion import RulePairAdmission
    profile=native_profile(tmp_path);profile[0].rule_pair_admission=RulePairAdmission(profile[0].path.parent)
    with pytest.raises(ValueError,match='binding changed'):prepare(profile)
    with pytest.raises(ValueError,match='Original native'):prepare_native_observation(
        object(),*profile[1:],source_id='source',source_value='white footwear',extra_dependencies={})


def test_admitted_cancellation_releases_canonical_lock_and_can_observe_afresh(tmp_path):
    from core.automation_rule_conversion import RulePairAdmission
    profile=native_profile(tmp_path);admission=RulePairAdmission(profile[0].path.parent)
    profile[0].rule_pair_admission=admission;profile[2].rule_pair_admission=admission
    request=prepare(profile);calls=[]
    def checkpoint():calls.append(1);return len(calls)<3
    with ThreadPoolExecutor(max_workers=1) as pool:
        with pytest.raises(InterruptedError):
            pool.submit(observe_native_request,request,checkpoint=checkpoint).result(timeout=5)
        observed=pool.submit(observe_native_request,prepare(profile)).result(timeout=5)
    assert observed==capture(profile)


def test_preparation_reuses_immutable_lifecycle_without_serializing(tmp_path, monkeypatch):
    from dataclasses import replace
    from core.knowledge_lifecycle import LifecycleEnvelope
    profile = native_profile(tmp_path)
    expected = capture(profile)
    def forbidden(*args):
        raise AssertionError('Lifecycle serialization on foreground')
    with monkeypatch.context() as m:
        m.setattr(LifecycleEnvelope, 'to_bytes', forbidden)
        request = prepare(profile)
    assert request.tag_lifecycle is profile[0].lifecycle_envelope
    assert request.category_lifecycle is profile[1].lifecycle_envelope
    # Replacing a loaded lifecycle is detected even without touching participant bytes.
    profile[0]._lifecycle_codec._envelope = replace(request.tag_lifecycle, extensions_json='{"future":true}')
    assert prepare(profile) != request
    assert observe_native_request(request) == expected


def test_worker_review_projection_is_immutable_detached_and_avoids_full_decode(tmp_path, monkeypatch):
    from core.relation_rule_service import FrozenPayload
    profile = native_profile(tmp_path)
    snapshot = observe_native_request(prepare(profile))
    original = FrozenPayload.to_value
    def guarded(payload):
        assert payload is not snapshot.payload, 'Full native payload decoded during foreground review'
        return original(payload)
    with monkeypatch.context() as m:
        m.setattr(FrozenPayload, 'to_value', guarded)
        inputs = snapshot.inputs()
        inputs['displays']['source'] = 'altered decoded view'
        assert snapshot.inputs()['displays']['source'] == 'white footwear'
        occurrence = snapshot.occurrences[0]
        assert snapshot.plan(occurrence, selected_id='boots', reviewed=True).after == ('white footwear', 'white boots')
    assert snapshot == capture(profile)
    with pytest.raises(FrozenInstanceError):
        snapshot._review = snapshot.payload
