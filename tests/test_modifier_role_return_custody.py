"""Real modifier producer with fake save_override;no catalog/admission/file writes."""
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from core.modifier_role_decisions import ModifierRoleDecisionService,ModifierRoleDecisionPreview,ModifierRoleDecisionResult,ModifierRoleDecisionCompletionError,KEEP_ORDINARY
from core.relationship_workspace import RelationshipWorkspaceService

@pytest.fixture
def producer(monkeypatch):
    def forbidden(*a,**k):pytest.fail('Actual relationship workspace write forbidden')
    monkeypatch.setattr(RelationshipWorkspaceService,'save_override',forbidden)
    cfg=NS(calls=[],on_save=None,on_verify=None)
    preview=ModifierRoleDecisionPreview('one',KEEP_ORDINARY,'','fp','expected',NS(id='role.one'),'Before','After',())
    raw=Path('D:/Synthetic/modifier-write.json')
    def save(*args,**kwargs):cfg.calls.append((args,kwargs));return cfg.on_save() if cfg.on_save else raw
    def resolutions():return cfg.on_verify() if cfg.on_verify else {'one':NS(decision=KEEP_ORDINARY,family_id='')}
    s=ModifierRoleDecisionService.__new__(ModifierRoleDecisionService)
    s.workspace=NS(save_override=save);s.categories=NS(reusable_modifier_family_ids=lambda:())
    s.inventory=lambda:NS(candidates=(NS(tag_id='one',fingerprint='fp'),));s.resolutions=resolutions
    return NS(s=s,preview=preview,raw=raw,cfg=cfg)


def test_original_write_return_is_verified_then_returned(producer):
    o=producer;r=o.s.apply(o.preview,backup_root='synthetic')
    assert r==ModifierRoleDecisionResult('role.one',KEEP_ORDINARY,'',o.raw) and r.manifest_path is o.raw
    assert len(o.cfg.calls)==1 and o.cfg.calls[0][1]=={'expected_fingerprint':'expected','backup_root':'synthetic'}

@pytest.mark.parametrize('failure',['raises','missing','wrong_action','wrong_family'])
def test_post_write_semantic_failure_carries_exact_write_return_and_original_cause(producer,failure):
    o=producer;error=ValueError('Synthetic read-back failure')
    def verify():
        if failure=='raises':raise error
        return {} if failure=='missing' else {'one':NS(decision='wrong' if failure=='wrong_action' else KEEP_ORDINARY,family_id='wrong' if failure=='wrong_family' else '')}
    o.cfg.on_verify=verify
    with pytest.raises(ModifierRoleDecisionCompletionError) as caught:o.s.apply(o.preview)
    exc=caught.value
    assert exc.write_return is o.raw and exc.verified_result is None and len(o.cfg.calls)==1
    assert (exc.relationship_id,exc.action,exc.family_id)==('role.one',KEEP_ORDINARY,'')
    assert exc.verification_error is exc.__cause__
    assert exc.__cause__ is error if failure=='raises' else isinstance(exc.__cause__,RuntimeError)


def test_unreturned_workspace_failure_is_not_fabricated_as_write_evidence(producer):
    o=producer;error=RuntimeError('Synthetic before return failure')
    def fail():raise error
    o.cfg.on_save=fail
    with pytest.raises(RuntimeError) as caught:o.s.apply(o.preview)
    assert caught.value is error and not isinstance(error,ModifierRoleDecisionCompletionError)
    assert len(o.cfg.calls)==1


def test_stale_candidate_stops_before_fake_save(producer):
    o=producer;o.s.inventory=lambda:NS(candidates=())
    with pytest.raises(RuntimeError,match='changed after'):o.s.apply(o.preview)
    assert not o.cfg.calls


def test_unexpected_raw_write_return_is_retained_without_promoting_verification(producer):
    o=producer;raw=object();o.cfg.on_save=lambda:raw;o.cfg.on_verify=lambda:{}
    with pytest.raises(ModifierRoleDecisionCompletionError) as caught:o.s.apply(o.preview)
    assert caught.value.write_return is raw and caught.value.verified_result is None
