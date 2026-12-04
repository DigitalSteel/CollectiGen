from __future__ import annotations

import json
from contextlib import contextmanager

import pytest

from core import CategoryRegistry, FoundationKnowledge, TagDatabase
from core.allowed_dimension_policy import (
    AllowedDimensionValueScope,
    VALUE_SCOPE_ALL,
)
from core.paths import DEFAULTS_DIR
from core.knowledge_relationships import SCOPED_CONSTRAINT
from core.relationship_batch import RelationshipBatchService
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError


def _service(tmp_path, *,bound=False):
    default_path = tmp_path / "defaults" / "relationships.json"
    default_path.parent.mkdir(parents=True)
    default_path.write_text(
        json.dumps({"schema_version": 1, "relationships": []}) + "\n",
        encoding="utf-8",
    )
    user_path = tmp_path / "relationships.json"
    tags = TagDatabase(tmp_path / "tags.json",rule_pair_admission=RulePairAdmission(tmp_path) if bound else None)
    first = tags.add_known_tag("striped shirt", category="clothing_tops")
    second = tags.add_known_tag("checked shirt", category="clothing_tops")
    broad = tags.add_known_tag("shirt", category="clothing_tops")
    meaning = tags.add_known_tag("top", category="clothing_tops")
    tags.save()
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    foundation = FoundationKnowledge(
        DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json",
    )
    service = RelationshipBatchService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )
    return service, tags, first, second, broad, meaning


def test_semantic_batch_previews_holds_applies_once_and_undoes(tmp_path):
    service, tags, first, second, broad, _meaning = _service(tmp_path)

    plan = service.plan_set_broader_tag(
        (first.id, second.id, broad.id), broad.id,
    )

    assert len(plan.changed_rows) == 2
    assert len(plan.held_rows) == 1
    assert "cannot be broader than itself" in plan.held_rows[0].reason
    result = service.apply(plan)
    assert tags.effective_parent_id(first.id) == broad.id
    assert tags.effective_parent_id(second.id) == broad.id
    assert len(result.tag_ids) == 2

    service.undo(result)
    assert tags.effective_parent_id(first.id) == ""
    assert tags.effective_parent_id(second.id) == ""


def test_also_means_batch_keeps_each_tags_existing_meanings(tmp_path):
    service, tags, first, second, _broad, meaning = _service(tmp_path)
    previous = tags.add_known_tag("garment", category="clothing_tops")
    first.implies = [previous.id]
    tags.save()
    service = RelationshipBatchService(
        tags,
        service.categories,
        service.foundation,
        default_path=service.default_path,
        user_path=service.user_path,
    )

    result = service.apply(
        service.plan_also_means((first.id, second.id), meaning.id)
    )

    assert tags.effective_implies(first.id) == (previous.id, meaning.id)
    assert tags.effective_implies(second.id) == (meaning.id,)
    service.undo(result)
    assert tags.effective_implies(first.id) == (previous.id,)
    assert tags.effective_implies(second.id) == ()


def test_setting_broader_removes_redundant_also_means_and_undo_restores_it(
    tmp_path,
):
    service, tags, first, _second, broad, _meaning = _service(tmp_path)
    first.implies = [broad.id]
    tags.save()
    service = RelationshipBatchService(
        tags,
        service.categories,
        service.foundation,
        default_path=service.default_path,
        user_path=service.user_path,
    )

    plan = service.plan_set_broader_tag((first.id,), broad.id)
    assert "duplicate Also Means" in plan.changed_rows[0].reason
    result = service.apply(plan)
    assert tags.effective_parent_id(first.id) == broad.id
    assert tags.effective_implies(first.id) == ()

    service.undo(result)
    assert tags.effective_parent_id(first.id) == ""
    assert tags.effective_implies(first.id) == (broad.id,)


@pytest.mark.parametrize("bound",[False,True])
def test_reusable_collection_batch_uses_one_policy_transaction_and_undo(tmp_path,monkeypatch,bound):
    service, tags, first, second, _broad, _meaning = _service(tmp_path,bound=bound)
    depth=0
    if bound:
        original_admit=RulePairAdmission.admit
        @contextmanager
        def tracked(binding):
            nonlocal depth
            with original_admit(binding):
                depth+=1
                try:yield
                finally:depth-=1
        monkeypatch.setattr(RulePairAdmission,"admit",tracked)
        original_reload=service._reload_services
        def checked_reload():
            assert depth>0 and tags.rule_pair_admission is not None
            original_reload()
            assert service.allowed.rule_pair_admission==tags.rule_pair_admission
        monkeypatch.setattr(service,"_reload_services",checked_reload)
    family_id = service.foundation.canonical_modifier_group(
        "modifier_pattern", service.categories,
    )
    scope = AllowedDimensionValueScope(family_id, VALUE_SCOPE_ALL)

    plan = service.plan_reusable_collection(
        (first.id, second.id), family_id, scope=scope,
    )
    result = service.apply(plan)

    assert set(result.tag_ids) == {first.id, second.id}
    for tag_id in result.tag_ids:
        policy = service.allowed.effective_for_tag(tag_id)
        assert family_id in policy.groups
        assert policy.scope_for(family_id).mode == VALUE_SCOPE_ALL

    service.undo(result)
    for tag_id in (first.id, second.id):
        assert service.allowed.effective_for_tag(tag_id).layer != "user"
    assert depth==0


def test_reusable_batch_pending_refuses_before_apply_or_undo(tmp_path,monkeypatch):
    service,tags,first,second,_,_=_service(tmp_path,bound=True)
    family=service.foundation.canonical_modifier_group("modifier_pattern",service.categories)
    plan=service.plan_reusable_collection((first.id,second.id),family,
        scope=AllowedDimensionValueScope(family,VALUE_SCOPE_ALL))
    result=service.apply(plan)
    paths=(tags.path,service.allowed.workspace.user_store.path)
    before={p:p.read_bytes() for p in paths}
    pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    monkeypatch.setattr(service,"_apply_admitted",lambda *_a,**_k:pytest.fail("Apply began"))
    monkeypatch.setattr(service,"_undo_admitted",lambda *_a,**_k:pytest.fail("Undo began"))
    with pytest.raises(RuleConversionAdmissionError):service.apply(plan)
    with pytest.raises(RuleConversionAdmissionError):service.undo(result)
    assert {p:p.read_bytes() for p in paths}==before


@pytest.mark.parametrize("operation",["broader","also_means","remove_also_means"])
def test_semantic_batch_retains_admission_through_reload_and_pending_undo(tmp_path,monkeypatch,operation):
    service,tags,first,_,broad,meaning=_service(tmp_path,bound=True)
    if operation=="remove_also_means":
        service.apply(service.plan_also_means((first.id,),meaning.id))
    plan=(service.plan_set_broader_tag((first.id,),broad.id) if operation=="broader"
        else service.plan_also_means((first.id,),meaning.id,remove=operation=="remove_also_means"))
    original_admit=RulePairAdmission.admit; depth=0
    @contextmanager
    def tracked(binding):
        nonlocal depth
        with original_admit(binding):
            depth+=1
            try: yield
            finally: depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_reload=service._reload_services
    def checked_reload():
        assert depth>0
        original_reload()
        assert service.semantic.workspace.tags.rule_pair_admission==tags.rule_pair_admission
    monkeypatch.setattr(service,"_reload_services",checked_reload)
    result=service.apply(plan)
    service.undo(result)
    assert depth==0
    before={p:p.read_bytes() for p in (tags.path,service.user_path)}
    pending=tags.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
    monkeypatch.setattr(service,"_apply_admitted",lambda *_a,**_k:pytest.fail("Apply started"))
    monkeypatch.setattr(service,"_undo_admitted",lambda *_a,**_k:pytest.fail("Undo started"))
    with pytest.raises(RuleConversionAdmissionError): service.apply(plan)
    with pytest.raises(RuleConversionAdmissionError): service.undo(result)
    assert {p:p.read_bytes() for p in before}==before and depth==0


@pytest.mark.parametrize("bound",[False,True])
def test_contrary_set_projects_all_pairs_and_undoes_as_one_set(tmp_path,monkeypatch,bound):
    service, tags, first, second, broad, _meaning = _service(tmp_path,bound=bound)
    depth=0
    if bound:
        original=RulePairAdmission.admit
        @contextmanager
        def tracked(owner):
            nonlocal depth
            with original(owner):
                depth+=1
                try:yield
                finally:depth-=1
        monkeypatch.setattr(RulePairAdmission,"admit",tracked)
        original_reload=service._reload_services
        def checked_reload():
            assert depth>0
            original_reload()
            assert service.workspace.rule_pair_admission==tags.rule_pair_admission
        monkeypatch.setattr(service,"_reload_services",checked_reload)
    plan = service.plan_contrary_set(
        (first.id, second.id, broad.id), label="Shirt alternatives",
    )

    assert "3 pairs" in plan.title
    result = service.apply(plan)
    relationship = next(
        item for item in service.workspace.effective
        if item.id == result.undo.payload[0]
    )
    assert relationship.kind == SCOPED_CONSTRAINT
    assert {item.id for item in relationship.endpoints} == {
        first.id, second.id, broad.id,
    }
    assert not relationship.disabled
    assert all(tags.tags[tag_id].conflicts == [] for tag_id in result.tag_ids)

    service.undo(result)
    assert not any(
        item.id == relationship.id and not item.disabled
        for item in service.workspace.effective
    )
    assert all(tags.tags[tag_id].conflicts == [] for tag_id in result.tag_ids)
    assert depth==0
    if bound:
        before={p:p.read_bytes() for p in (tags.path,service.user_path)}
        pending=tags.rule_pair_admission.pending_root
        pending.mkdir(); (pending/"opaque").write_bytes(b"pending")
        for method in ("_apply_admitted","_undo_admitted"):
            monkeypatch.setattr(service,method,lambda *_a,**_k:pytest.fail("Batch work started"))
        with pytest.raises(RuleConversionAdmissionError):service.apply(plan)
        with pytest.raises(RuleConversionAdmissionError):service.undo(result)
        assert {p:p.read_bytes() for p in before}==before


def test_batch_apply_refuses_stale_system_knowledge(tmp_path):
    service, tags, first, _second, broad, _meaning = _service(tmp_path)
    plan = service.plan_set_broader_tag((first.id,), broad.id)
    external = TagDatabase(tags.path)
    external.add_known_tag("new external tag", category="clothing_tops")
    external.save()

    with pytest.raises(RuntimeError, match="changed after"):
        service.apply(plan)


def test_contrary_set_blocks_quadratic_projection_explosion(tmp_path):
    service, tags, *_rest = _service(tmp_path)
    tag_ids = []
    for index in range(101):
        tag_ids.append(
            tags.add_known_tag(
                f"exclusive value {index}", category="clothing_tops",
            ).id
        )

    with pytest.raises(ValueError, match="5,050 pair projections"):
        service.plan_contrary_set(tag_ids)
