from __future__ import annotations

import json
import time
from contextlib import contextmanager
from dataclasses import replace

import pytest

from core import CategoryRegistry, FoundationKnowledge, TagDatabase, TagRecord
from core.allowed_dimension_policy import (
    DEFAULT_ALLOWED_DIMENSION_COMPILER,DEFAULT_ALLOWED_DIMENSION_SOURCE,
    DIRECT_ALLOWED_DIMENSION_REVIEW_SOURCE,
    REVIEWED_ALLOWED_DIMENSION_AUTHORITY,
    AllowedDimensionPolicyService,AllowedDimensionPolicyUpdate,
    AllowedDimensionValueScope,VALUE_SCOPE_ALL,VALUE_SCOPE_ALL_EXCEPT,
    VALUE_SCOPE_ONLY,
    allowed_dimension_none_relationship_id,allowed_dimension_relationship_id,
    build_default_allowed_dimension_relationships,
    load_reviewed_default_allowed_dimension_relationships,
)
from core.knowledge_relationships import (
    ALLOWED_DIMENSION,
    ALLOWED_DIMENSION_STATE,
    NO_ALLOWED_DIMENSIONS,
    SPECIFICITY,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.paths import DEFAULTS_DIR
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
from core.relationship_store import RelationshipStore, validate_relationships


def _service(tmp_path, *,bound=False):
    default_path = tmp_path / "default-relationships.json"
    default_path.write_text(
        '{"schema_version": 1, "relationships": []}\n', encoding="utf-8",
    )
    user_path = tmp_path / "relationships.json"
    user_path.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "future_top": {"kept": True},
                "relationships": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json",
    )
    tags = TagDatabase(tmp_path / "tags.json",rule_pair_admission=RulePairAdmission(tmp_path) if bound else None)
    hoodie = tags.add_known_tag("hoodie", category="clothing_tops")
    composed = tags.add_known_tag("blue hoodie", category="clothing_tops")
    composed.parent_id = hoodie.id
    explicit = tags.add_known_tag("reviewed garment", category="clothing_tops")
    explicit.allowed_modifier_groups = ["pattern", "future_dimension"]
    explicit.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "reviewed_fixture",
        "reviewed_at": "2026-08-07T12:00:00+00:00",
        "future_note": {"kept": True},
    }
    tags.save()
    foundation = FoundationKnowledge(
        DEFAULTS_DIR / "modifiers.json", DEFAULTS_DIR / "concepts.json",
    )
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )
    return (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        composed,
        explicit,
        default_path,
        user_path,
    )


@pytest.mark.parametrize("action",["apply","restore","recover"])
def test_bound_allowed_details_refuses_pending_before_any_work(tmp_path,monkeypatch,action):
    service,tags,_,_,hoodie,_,_,_,user_path=_service(tmp_path,bound=True)
    before={p:p.read_bytes() for p in (tags.path,user_path)}
    pending=service.rule_pair_admission.pending_root
    pending.mkdir(); (pending/"opaque").write_bytes(b"pending recovery")
    for name in ("_apply_admitted","_restore_admitted"):
        monkeypatch.setattr(service,name,lambda *_a,**_k:pytest.fail("Work started before admission"))
    monkeypatch.setattr(AllowedDimensionPolicyService,"_recover_interrupted_admitted",
        classmethod(lambda *_a,**_k:pytest.fail("Recovery enumerated before admission")))
    with pytest.raises(RuleConversionAdmissionError,match="pending"):
        if action=="apply":service.apply({hoodie.id:("modifier_color",)})
        elif action=="restore":service.restore(None)
        else:AllowedDimensionPolicyService.recover_interrupted(tmp_path)
    assert {p:p.read_bytes() for p in before}==before
    assert not (tmp_path/"backups").exists()


def test_allowed_details_readback_and_return_retain_exact_binding(tmp_path,monkeypatch):
    service,tags,_,_,hoodie,_,_,_,user_path=_service(tmp_path,bound=True)
    admission=service.rule_pair_admission
    original_admit=RulePairAdmission.admit; depth=0
    @contextmanager
    def tracked(binding):
        nonlocal depth
        with original_admit(binding):
            depth+=1
            try:yield
            finally:depth-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    original_refresh=AllowedDimensionPolicyService._refresh_relationship_indexes
    def checked_refresh(owner):
        assert depth>0
        assert owner.tags.rule_pair_admission==admission
        return original_refresh(owner)
    monkeypatch.setattr(AllowedDimensionPolicyService,"_refresh_relationship_indexes",checked_refresh)
    before={p:p.read_bytes() for p in (tags.path,user_path)}
    result=service.apply({hoodie.id:("modifier_color",)})
    assert depth==0 and service.workspace.tags.rule_pair_admission==admission
    service.restore(result)
    # Policy Undo restores semantic state, not original JSON formatting.
    assert depth==0 and {p:json.loads(p.read_bytes()) for p in before}=={
        p:json.loads(raw) for p,raw in before.items()}
    original_path=tags.path
    service.workspace.user_store.path=tmp_path/"foreign"/"relationships.json"
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Allowed Details"):
        service.apply({hoodie.id:("modifier_color",)})
    assert not service.workspace.user_store.path.exists()
    service.workspace.user_store.path=user_path
    tags.path=tmp_path/"different.json"
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Allowed Details"):
        service.apply({hoodie.id:("modifier_color",)})
    assert not tags.path.exists()
    tags.path=original_path
    tags.rule_pair_admission=None
    with pytest.raises(RuleConversionAdmissionError,match="Reopen Allowed Details"):
        service.apply({hoodie.id:("modifier_color",)})


def test_allowed_dimension_validation_and_legacy_projection(tmp_path):
    active = KnowledgeRelationship(
        "allowed.color",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
    )
    duplicate = KnowledgeRelationship(
        "allowed.color.duplicate",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
    )
    none = KnowledgeRelationship(
        "allowed.none",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
            RelationshipEndpoint(
                ALLOWED_DIMENSION_STATE, NO_ALLOWED_DIMENSIONS, "No allowed details",
            ),
        ),
    )

    assert not validate_relationships((active,))
    codes = {
        issue.code for issue in validate_relationships((active, duplicate, none))
    }
    assert {
        "duplicate_allowed_dimension_slot",
        "allowed_dimension_state_conflict",
    } <= codes

    scoped = KnowledgeRelationship(
        "allowed.animal.pattern",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "animal", "animal"),
            RelationshipEndpoint("modifier_dimension", "modifier_pattern", "Pattern"),
            RelationshipEndpoint("tag", "striped", "striped"),
        ),
        details=(("value_scope", "only"),),
    )
    malformed_all = KnowledgeRelationship(
        "allowed.animal.pattern.malformed",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "animal", "animal"),
            RelationshipEndpoint("modifier_dimension", "modifier_pattern", "Pattern"),
            RelationshipEndpoint("tag", "striped", "striped"),
        ),
        details=(("value_scope", "all"),),
    )
    assert not validate_relationships((scoped,))
    assert {issue.code for issue in validate_relationships((malformed_all,))}=={
        "invalid_allowed_dimension",
    }
    branch_scoped=KnowledgeRelationship(
        "allowed.animal.pattern.branch",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag","animal","animal"),
            RelationshipEndpoint("modifier_dimension","modifier_pattern","Pattern"),
            RelationshipEndpoint(
                "category","fabric_patterns","Fabric patterns",
                {"allowed_scope_role":"selection"},
            ),
            RelationshipEndpoint(
                "tag","striped","striped",
                {"allowed_scope_role":"exception"},
            ),
        ),
        details=(("value_scope","only"),),
    )
    duplicate_branch=replace(
        branch_scoped,
        id="allowed.animal.pattern.duplicate-branch",
        endpoints=(*branch_scoped.endpoints,branch_scoped.endpoints[2]),
    )
    assert not validate_relationships((branch_scoped,))
    assert {issue.code for issue in validate_relationships((duplicate_branch,))}=={
        "duplicate_endpoint","invalid_allowed_dimension",
    }

    tags = TagDatabase(tmp_path / "tags.json")
    set_policy = tags.add_known_tag("set policy", category="other")
    set_policy.allowed_modifier_groups = ["modifier_color", "future_dimension"]
    no_policy = tags.add_known_tag("no policy", category="other")
    no_policy.allowed_modifier_groups = []
    registry = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=(ALLOWED_DIMENSION,),
    )
    assert len(registry.for_tag(set_policy.id)) == 2
    none_record = registry.for_tag(no_policy.id)[0]
    assert none_record.endpoints[1].kind == ALLOWED_DIMENSION_STATE
    assert none_record.source == "tag.relations.allowed_modifier_groups"


def test_default_allowed_dimension_compiler_separates_direct_and_compatible_review(
    tmp_path,
):
    tags = TagDatabase(tmp_path / "tags.json")
    reviewed_none = tags.add_known_tag("reviewed none", category="other")
    reviewed_none.allowed_modifier_groups = []
    reviewed_none.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "reviewed_fixture",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    ambiguous_family = tags.add_known_tag("ambiguous family", category="other")
    ambiguous_family.allowed_modifier_groups = ["modifier_color"]
    ambiguous_family.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "reviewed_fixture",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    direct_family = tags.add_known_tag("direct family", category="other")
    direct_family.allowed_modifier_groups = ["modifier_color", "size"]
    direct_family.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": DIRECT_ALLOWED_DIMENSION_REVIEW_SOURCE,
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    reverse_review = tags.add_known_tag("reverse review", category="other")
    reverse_review.allowed_modifier_groups = ["modifier_color"]
    reverse_review.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "qt_knowledge_editor_modifier_view",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    missing_review = tags.add_known_tag("missing review", category="other")
    missing_review.allowed_modifier_groups = []
    migrated = tags.add_known_tag("migrated none", category="other")
    migrated.allowed_modifier_groups = []
    migrated.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "legacy_migration",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }

    compiled = build_default_allowed_dimension_relationships(tags)

    assert len(compiled) == 3
    relationship = next(
        item for item in compiled
        if item.id == allowed_dimension_none_relationship_id(reviewed_none.id)
    )
    assert relationship.id == allowed_dimension_none_relationship_id(reviewed_none.id)
    assert relationship.source == DEFAULT_ALLOWED_DIMENSION_SOURCE
    assert relationship.layer == "default"
    assert relationship.reviewed
    assert relationship.endpoints[1].kind == ALLOWED_DIMENSION_STATE
    assert relationship.endpoints[1].id == NO_ALLOWED_DIMENSIONS
    assert dict(relationship.details) == {
        "policy_mode": "explicit_none",
        "review_source": "reviewed_fixture",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
        "compatibility_projection": "tag.relations.allowed_modifier_groups",
        "default_compiler": DEFAULT_ALLOWED_DIMENSION_COMPILER,
    }
    assert ambiguous_family.allowed_modifier_groups == ["modifier_color"]
    assert reviewed_none.allowed_modifier_groups == []
    family_records = tuple(
        item for item in compiled
        if item.source_endpoint is not None
        and item.source_endpoint.id == direct_family.id
    )
    assert tuple(item.target_endpoints[0].id for item in family_records) == (
        "modifier_color", "size",
    )
    assert tuple(dict(item.details) for item in family_records) == (
        {
            "policy_mode": "explicit_set",
            "canonical_family_id": "modifier_color",
            "policy_order": "0",
            "value_scope": "unreviewed",
            "review_source": DIRECT_ALLOWED_DIMENSION_REVIEW_SOURCE,
            "reviewed_at": "2026-08-11T12:00:00+00:00",
            "compatibility_projection": "tag.relations.allowed_modifier_groups",
            "default_compiler": DEFAULT_ALLOWED_DIMENSION_COMPILER,
        },
        {
            "policy_mode": "explicit_set",
            "canonical_family_id": "size",
            "policy_order": "1",
            "value_scope": "unreviewed",
            "review_source": DIRECT_ALLOWED_DIMENSION_REVIEW_SOURCE,
            "reviewed_at": "2026-08-11T12:00:00+00:00",
            "compatibility_projection": "tag.relations.allowed_modifier_groups",
            "default_compiler": DEFAULT_ALLOWED_DIMENSION_COMPILER,
        },
    )
    assert reverse_review.id not in {
        item.source_endpoint.id
        for item in compiled
        if item.source_endpoint is not None
    }


def test_shipped_allowed_dimension_defaults_use_retained_canonical_authority(
    tmp_path,
):
    from core.default_sync import load_effective_tag_defaults
    from core.relationship_workspace import RelationshipWorkspaceService

    effective = load_effective_tag_defaults(DEFAULTS_DIR)
    tag_path = tmp_path / "tags.json"
    tag_path.write_text(
        json.dumps(
            {
                "schema_version": TagDatabase.SCHEMA_VERSION,
                "tags": list(effective.tags),
                "merge_rules": [],
                "removed_tag_ids": sorted(effective.removed_tag_ids),
                "merged_tag_ids": effective.merged_tag_ids,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    tags = TagDatabase(tag_path)
    stored = RelationshipStore(DEFAULTS_DIR / "relationships.json")
    retained = load_reviewed_default_allowed_dimension_relationships(
        tags, stored.relationships.values(),
    )
    compiled = retained

    assert build_default_allowed_dimension_relationships(tags) == ()
    assert len(compiled) == 10
    assert all(
        dict(item.details).get("reviewed_authority")
        == REVIEWED_ALLOWED_DIMENSION_AUTHORITY
        for item in compiled
    )
    assert {
        item.source_endpoint.id
        for item in compiled
        if item.source_endpoint is not None
        and item.target_endpoints[0].kind == ALLOWED_DIMENSION_STATE
    } == {
        "4_toes",
        "bee_girl",
        "furry_female",
        "raccoon_girl",
        "see_through_leotard",
        "tiger_stripes",
    }
    assert {
        (item.source_endpoint.id, item.target_endpoints[0].id)
        for item in compiled
        if item.source_endpoint is not None
        and item.target_endpoints[0].kind == "modifier_dimension"
    } == {
        ("bandaid", "modifier_color"),
        ("fire", "size"),
        ("penis_in_panties", "size"),
        ("penis_in_panties", "state"),
    }
    assert all(
        item.disabled
        for item in compiled
        if item.target_endpoints[0].kind == "modifier_dimension"
    )
    for source_id in ("eyeliner", "eyeshadow", "fire", "lipstick"):
        reviewed_color = stored.relationships[
            allowed_dimension_relationship_id(source_id, "modifier_color")
        ]
        assert dict(reviewed_color.details)["default_compiler"] == (
            "reviewed_tag_semantic_audit_v1"
        )
    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags, kinds=(ALLOWED_DIMENSION,),
    )
    assert legacy.relationships == ()
    workspace = RelationshipWorkspaceService(
        DEFAULTS_DIR / "relationships.json", tmp_path / "relationships.json",
    )
    assessment = workspace.assess_legacy_migration(legacy)
    assert assessment.legacy_total == 0
    assert assessment.already_represented == 0
    assert assessment.additions == ()

    tags.tags["fire"].allowed_modifier_groups=["size","state"]
    with pytest.raises(ValueError,match="lacks matching active canonical authority"):
        load_reviewed_default_allowed_dimension_relationships(
            tags,stored.relationships.values(),
        )


def test_allowed_dimension_resolver_prefers_relationships_and_inherits(tmp_path):
    (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    default = KnowledgeRelationship(
        "hoodie.allowed.color",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", hoodie.id, hoodie.display),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
        source="shipped_default",
        layer="default",
    )
    default_store = RelationshipStore(default_path)
    default_store.replace((default,))
    default_store.save_verified()
    hoodie.allowed_modifier_groups = ["modifier_pattern"]
    tags.save()
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )

    direct = service.effective_for_tag(hoodie.id)
    inherited = service.effective_for_tag(composed.id)

    assert direct.groups == ("modifier_color",)
    assert direct.authority == "canonical_default"
    assert inherited.groups == direct.groups
    assert inherited.source_kind == "inherited"
    assert inherited.source_tag_id == hoodie.id


def test_compiled_no_details_default_resolves_and_returns_after_user_reset(
    tmp_path,
):
    (
        _service_before_default,
        tags,
        categories,
        foundation,
        hoodie,
        _composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    hoodie.allowed_modifier_groups = []
    hoodie.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": "reviewed_fixture",
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    tags.save()
    default_store = RelationshipStore(default_path)
    default_store.replace(build_default_allowed_dimension_relationships(tags))
    default_store.save_verified()
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )

    shipped = service.effective_for_tag(hoodie.id)
    assert shipped.authority == "canonical_default"
    assert shipped.groups == ()
    changed = service.apply(
        {hoodie.id: ("modifier_color",)},
        expected_fingerprints={hoodie.id: shipped.record_fingerprint},
    )
    assert changed.resolutions[0].authority == "canonical_user"
    assert changed.resolutions[0].groups == ("modifier_color",)

    reset = service.apply(
        {hoodie.id: None},
        expected_fingerprints={
            hoodie.id: changed.resolutions[0].record_fingerprint,
        },
    )

    assert reset.resolutions[0].authority == "canonical_default"
    assert reset.resolutions[0].groups == ()
    reloaded = TagDatabase(tags.path).tags[hoodie.id]
    assert reloaded.allowed_modifier_groups is None
    assert "allowed_modifier_groups_provenance" not in reloaded.relation_extras


def test_compiled_family_membership_stays_unreviewed_until_user_scopes_it(
    tmp_path,
):
    (
        _service_before_default,
        tags,
        categories,
        foundation,
        hoodie,
        _composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    hoodie.allowed_modifier_groups = ["modifier_color"]
    hoodie.relation_extras["allowed_modifier_groups_provenance"] = {
        "source": DIRECT_ALLOWED_DIMENSION_REVIEW_SOURCE,
        "reviewed_at": "2026-08-11T12:00:00+00:00",
    }
    tags.save()
    default_store = RelationshipStore(default_path)
    default_store.replace(build_default_allowed_dimension_relationships(tags))
    default_store.save_verified()
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )

    shipped = service.effective_for_tag(hoodie.id)
    assert shipped.authority == "canonical_default"
    assert shipped.groups == ("modifier_color",)
    assert shipped.scope_for("modifier_color").needs_review
    assert not shipped.allows_value("modifier_color", "blue")
    audit = {
        (entry.tag_id, entry.family_id): entry
        for entry in service.audit_entries()
    }
    assert audit[(hoodie.id, "modifier_color")].needs_review

    changed = service.apply(
        {
            hoodie.id: AllowedDimensionPolicyUpdate(
                ("modifier_color",),
                (AllowedDimensionValueScope("modifier_color", VALUE_SCOPE_ALL),),
            ),
        },
        expected_fingerprints={hoodie.id: shipped.record_fingerprint},
    )
    assert changed.resolutions[0].allows_value("modifier_color", "blue")
    reset = service.apply(
        {hoodie.id: None},
        expected_fingerprints={
            hoodie.id: changed.resolutions[0].record_fingerprint,
        },
    )
    assert reset.resolutions[0].authority == "canonical_default"
    assert reset.resolutions[0].scope_for("modifier_color").needs_review
    assert not reset.resolutions[0].allows_value("modifier_color", "blue")


def test_allowed_dimension_foundation_fallback_rejects_classification_only(tmp_path):
    (
        service,
        tags,
        _categories,
        _foundation,
        _hoodie,
        _composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    pants=tags.add_known_tag("pants",category="clothing_bottoms")
    anatomy=tags.add_known_tag("6 arms",category="appearance_body")
    anatomy.concept_id="body"
    alcohol=tags.add_known_tag("alcohol",category="objects")
    alcohol.concept_id="object"
    tags.save()
    service=AllowedDimensionPolicyService(
        tags,_categories,_foundation,
        default_path=default_path,user_path=user_path,
    )

    assert service.effective_for_tag(pants.id).authority=="foundation"
    assert service.effective_for_tag(anatomy.id).source_kind=="none"
    assert service.effective_for_tag(alcohol.id).source_kind=="none"
    pattern_ids={entry.tag_id for entry in service.base_entries(group="modifier_pattern")}
    assert pants.id in pattern_ids
    assert anatomy.id not in pattern_ids
    assert alcohol.id not in pattern_ids


def test_allowed_dimension_inheritance_uses_canonical_broader_tag(tmp_path):
    default_path=tmp_path/"defaults"/"relationships.json"
    default_path.parent.mkdir(parents=True)
    RelationshipStore(default_path).save_verified()
    user_path=tmp_path/"user"/"relationships.json"
    categories=CategoryRegistry(
        DEFAULTS_DIR/"categories.json",tmp_path/"user"/"categories.json",
    )
    tags=TagDatabase(tmp_path/"user"/"tags.json")
    stale=tags.add_known_tag("stale base",category="other")
    canonical=tags.add_known_tag("canonical base",category="other")
    composed=tags.add_known_tag("composed",category="other")
    stale.allowed_modifier_groups=["modifier_color"]
    canonical.allowed_modifier_groups=["modifier_pattern"]
    composed.parent_id=stale.id
    tags.save()
    relationship=KnowledgeRelationship(
        "specificity.composed.canonical",SPECIFICITY,
        (
            RelationshipEndpoint("tag",composed.id,composed.display),
            RelationshipEndpoint("tag",canonical.id,canonical.display),
        ),
        layer="user",
    )
    store=RelationshipStore(user_path)
    store.replace((relationship,)); store.save_verified()
    service=AllowedDimensionPolicyService(
        tags,categories,
        FoundationKnowledge(
            DEFAULTS_DIR/"modifiers.json",DEFAULTS_DIR/"concepts.json",
        ),
        default_path=default_path,user_path=user_path,
    )

    inherited=service.effective_for_tag(composed.id)

    assert inherited.source_kind=="inherited"
    assert inherited.source_tag_id==canonical.id
    assert inherited.groups==("modifier_pattern",)


def test_allowed_dimension_evidence_review_retains_only_the_exact_family_scope(
    tmp_path,
):
    (
        service,
        tags,
        _categories,
        _foundation,
        hoodie,
        _composed,
        explicit,
        _default_path,
        _user_path,
    ) = _service(tmp_path)

    pattern_entries = {
        entry.tag_id: entry
        for entry in service.base_entries(group="modifier_pattern")
    }
    assert pattern_entries[hoodie.id].evidence_status == "needs_review"
    assert pattern_entries[hoodie.id].evidence_label == "Value scope needs review"
    assert pattern_entries[explicit.id].needs_evidence_review
    assert "does not record whether" in pattern_entries[explicit.id].evidence_reason

    striped=tags.add_known_tag("striped",category="modifier_pattern"); tags.save()

    service.apply(
        {explicit.id:AllowedDimensionPolicyUpdate(
            tuple(explicit.allowed_modifier_groups or ()),(
                AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ONLY,(striped.id,)),
                AllowedDimensionValueScope("future_dimension"),
            ),
        )},
        expected_fingerprints={
            explicit.id: service.effective_for_tag(explicit.id).record_fingerprint,
        },
        operation="reverse_compatibility_batch",
        tag_operations={explicit.id: "retain"},
        review_source="qt_modifier_compatibility_workspace",
        modifier_tag_id="foundation_striped",
        reviewed_family_id="modifier_pattern",
    )

    pattern = {
        entry.tag_id: entry
        for entry in service.base_entries(group="modifier_pattern")
    }[explicit.id]
    future = {
        entry.tag_id: entry
        for entry in service.base_entries(group="future_dimension")
    }[explicit.id]
    assert not pattern.needs_evidence_review
    assert pattern.evidence_label == "Reviewed canonical family"
    assert future.needs_evidence_review
    assert future.evidence_label == "Value scope needs review"
    assert tags.tags[explicit.id].allowed_modifier_groups == [
        "modifier_pattern", "future_dimension",
    ]
    records = service.workspace.user_store.relationships.values()
    assert {
        dict(record.details).get("reviewed_family_id")
        for record in records
        if record.source_endpoint is not None
        and record.source_endpoint.id == explicit.id
    } == {"modifier_pattern"}


def test_allowed_dimension_policy_audit_lists_direct_owners_and_exact_scopes(
    tmp_path,
):
    (
        _service_before_tags,
        tags,
        categories,
        foundation,
        hoodie,
        composed,
        compatibility,
        default_path,
        user_path,
    ) = _service(tmp_path)
    inherited = tags.add_known_tag("pattern hoodie", category="clothing_tops")
    inherited.parent_id = hoodie.id
    tags.add_known_tag("pants", category="clothing_bottoms")
    tags.save()
    service = AllowedDimensionPolicyService(
        tags, categories, foundation,
        default_path=default_path, user_path=user_path,
    )
    service.apply({
        hoodie.id: AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),
            (AllowedDimensionValueScope("modifier_pattern", VALUE_SCOPE_ALL),),
        ),
        composed.id: (),
    })

    entries = service.audit_entries()
    by_key = {(entry.tag_id, entry.family_id): entry for entry in entries}

    broad = by_key[(hoodie.id, "modifier_pattern")]
    assert broad.scope_mode == VALUE_SCOPE_ALL
    assert not broad.needs_review
    assert broad.authority == "canonical_user"
    assert by_key[(composed.id, "")].scope_mode == "none"
    assert not by_key[(composed.id, "")].needs_review
    assert inherited.id not in {entry.tag_id for entry in entries}

    compatibility_rows = [
        entry for entry in entries if entry.tag_id == compatibility.id
    ]
    assert {entry.family_id for entry in compatibility_rows} == {
        "modifier_pattern", "future_dimension",
    }
    assert all(entry.needs_review for entry in compatibility_rows)
    assert all(entry.scope_mode == "unreviewed" for entry in compatibility_rows)

    pants_rows = [entry for entry in entries if entry.display == "pants"]
    assert pants_rows
    assert all(entry.authority == "foundation" for entry in pants_rows)
    assert all(entry.needs_review for entry in pants_rows)
    assert len({entry.stable_id for entry in entries}) == len(entries)


def test_allowed_dimension_apply_saves_canonical_policy_without_projection(tmp_path):
    (
        service,
        tags,
        _categories,
        _foundation,
        _hoodie,
        _composed,
        explicit,
        _default_path,
        user_path,
    ) = _service(tmp_path)
    before = service.effective_for_tag(explicit.id)
    assert before.authority == "compatibility"

    result = service.apply(
        {explicit.id: ("modifier_color", "future_dimension")},
        expected_fingerprints={explicit.id: before.record_fingerprint},
        backup_root=tmp_path / "backups",
    )

    stored = RelationshipStore(user_path)
    assert stored.extras["future_top"] == {"kept": True}
    records = tuple(
        relationship
        for relationship in stored.relationships.values()
        if relationship.kind == ALLOWED_DIMENSION
    )
    assert {
        relationship.endpoints[1].id
        for relationship in records
        if not relationship.disabled
    } == {"modifier_color", "future_dimension"}
    saved = TagDatabase(tags.path).tags[explicit.id]
    assert saved.allowed_modifier_groups is None
    assert "allowed_modifier_groups_provenance" not in saved.relation_extras
    assert json.loads(result.manifest_path.read_text(encoding="utf-8"))["status"] == (
        "complete"
    )
    current = service.effective_for_tag(explicit.id)
    assert current.authority == "canonical_user"
    assert current.groups == ("modifier_color", "future_dimension")


def test_allowed_dimension_reset_preview_is_exact_and_non_mutating(tmp_path):
    (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        composed,
        explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    pants=tags.add_known_tag("pants",category="clothing_bottoms")
    tags.save()
    default=KnowledgeRelationship(
        "hoodie.allowed.color",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag",hoodie.id,hoodie.display),
            RelationshipEndpoint("modifier_dimension","modifier_color","Color"),
        ),
        source="shipped_default",layer="default",
    )
    default_store=RelationshipStore(default_path)
    default_store.replace((default,)); default_store.save_verified()
    service=AllowedDimensionPolicyService(
        tags,categories,foundation,
        default_path=default_path,user_path=user_path,
    )
    current={
        tag_id:service.effective_for_tag(tag_id).record_fingerprint
        for tag_id in (hoodie.id,composed.id,pants.id)
    }
    service.apply(
        {
            hoodie.id:("modifier_pattern",),
            composed.id:("modifier_material",),
            pants.id:("modifier_color",),
        },
        expected_fingerprints=current,
    )
    relationship_before=user_path.read_bytes()
    tags_before=tags.path.read_bytes()

    default_preview=service.effective_after_reset(hoodie.id)
    inherited_preview=service.effective_after_reset(composed.id)
    foundation_preview=service.effective_after_reset(pants.id)
    unset_preview=service.effective_after_reset(explicit.id)

    assert default_preview.authority=="canonical_default"
    assert default_preview.groups==("modifier_color",)
    assert inherited_preview.source_kind=="inherited"
    assert inherited_preview.source_tag_id==hoodie.id
    assert inherited_preview.groups==("modifier_pattern",)
    assert foundation_preview.authority=="foundation"
    assert foundation_preview.groups
    assert unset_preview.source_kind=="none"
    assert relationship_before==user_path.read_bytes()
    assert tags_before==tags.path.read_bytes()

    compatibility_before=service.effective_for_tag(explicit.id)
    cleared=service.apply(
        {explicit.id:None},
        expected_fingerprints={
            explicit.id:compatibility_before.record_fingerprint,
        },
    )
    assert cleared.resolutions[0].source_kind=="none"
    assert TagDatabase(tags.path).tags[explicit.id].allowed_modifier_groups is None
    restored=service.restore(cleared)
    assert restored.resolutions[0].authority=="compatibility"
    assert restored.resolutions[0].groups==(
        "modifier_pattern","future_dimension",
    )


def test_allowed_dimension_explicit_none_overrides_default_and_restore_is_exact(tmp_path):
    (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        _composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    default = KnowledgeRelationship(
        "hoodie.allowed.color",
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", hoodie.id, hoodie.display),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
        source="shipped_default",
        layer="default",
        extras={"future_default": {"kept": True}},
    )
    default_store = RelationshipStore(default_path)
    default_store.replace((default,))
    default_store.save_verified()
    default_before = default_path.read_bytes()
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )
    before = service.effective_for_tag(hoodie.id)

    changed = service.apply(
        {hoodie.id: ()},
        expected_fingerprints={hoodie.id: before.record_fingerprint},
    )

    assert default_path.read_bytes() == default_before
    assert service.effective_for_tag(hoodie.id).groups == ()
    assert TagDatabase(tags.path).tags[hoodie.id].allowed_modifier_groups is None
    user_records = tuple(RelationshipStore(user_path).relationships.values())
    assert any(
        relationship.endpoints[1].kind == ALLOWED_DIMENSION_STATE
        and not relationship.disabled
        for relationship in user_records
    )
    assert any(
        relationship.id == default.id and relationship.disabled
        for relationship in user_records
    )

    restored = service.restore(changed)

    assert not RelationshipStore(user_path).relationships
    assert TagDatabase(tags.path).tags[hoodie.id].allowed_modifier_groups is None
    assert restored.resolutions[0].groups == ("modifier_color",)
    assert restored.resolutions[0].authority == "canonical_default"


def test_allowed_dimension_rejects_stale_tag_or_relationship_authority(tmp_path):
    (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        _composed,
        _explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    competing = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )
    current = competing.effective_for_tag(hoodie.id)
    competing.apply(
        {hoodie.id: ("modifier_color",)},
        expected_fingerprints={hoodie.id: current.record_fingerprint},
    )

    with pytest.raises(RuntimeError, match="changed after this review opened"):
        service.apply({hoodie.id: ("modifier_pattern",)})


def test_allowed_dimension_fails_closed_for_self_cycle_and_reserved_id_collision(
    tmp_path,
):
    (
        service,
        tags,
        categories,
        foundation,
        hoodie,
        _composed,
        explicit,
        default_path,
        user_path,
    ) = _service(tmp_path)
    loop = tags.add_known_tag("policy loop", category="other")
    loop.parent_id = loop.id
    tags.save()
    assert "cycle" in service.effective_for_tag(loop.id).blocked_reason.casefold()

    collision = KnowledgeRelationship(
        allowed_dimension_relationship_id(hoodie.id, "modifier_color"),
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", explicit.id, explicit.display),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
        source="user_review",
        layer="user",
    )
    store = RelationshipStore(user_path)
    store.replace((collision,))
    store.save_verified()
    service = AllowedDimensionPolicyService(
        tags,
        categories,
        foundation,
        default_path=default_path,
        user_path=user_path,
    )

    with pytest.raises(ValueError, match="already in use"):
        service.apply({hoodie.id: ("modifier_color",)})


@pytest.mark.parametrize("bound",[False,True])
def test_allowed_dimension_failed_readback_restores_both_files(tmp_path, monkeypatch,bound):
    (
        service,
        tags,
        _categories,
        _foundation,
        hoodie,
        _composed,
        _explicit,
        _default_path,
        user_path,
    ) = _service(tmp_path,bound=bound)
    tag_before = tags.path.read_bytes()
    relationship_before = user_path.read_bytes()
    original_payload = TagDatabase._payload

    def corrupt_readback(database):
        payload = original_payload(database)
        if database is not tags:
            payload["corrupt_readback"] = {"unexpected": True}
        return payload

    monkeypatch.setattr(TagDatabase, "_payload", corrupt_readback)
    with pytest.raises(RuntimeError, match="read-back verification"):
        service.apply(
            {hoodie.id: ("modifier_color",)},
            backup_root=tmp_path / "backups",
        )

    assert tags.path.read_bytes() == tag_before
    assert user_path.read_bytes() == relationship_before
    manifest = next((tmp_path / "backups").glob("*/recovery.json"))
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == "restored"


def test_allowed_dimension_startup_recovery_restores_exact_files(tmp_path):
    tag_path = tmp_path / "tags.json"
    relationship_path = tmp_path / "relationships.json"
    tag_path.write_bytes(b"new tags")
    relationship_path.write_bytes(b"new relationships")
    backup = tmp_path / "backups" / "relationship-allowed-dimensions" / "pending"
    backup.mkdir(parents=True)
    (backup / "0_relationships.json").write_bytes(b"old relationships")
    (backup / "1_tags.json").write_bytes(b"old tags")
    manifest = {
        "status": "pending",
        "files": [
            {
                "target": str(relationship_path.resolve()),
                "backup": "0_relationships.json",
                "existed": True,
            },
            {
                "target": str(tag_path.resolve()),
                "backup": "1_tags.json",
                "existed": True,
            },
        ],
    }
    (backup / "recovery.json").write_text(json.dumps(manifest), encoding="utf-8")

    restored = AllowedDimensionPolicyService.recover_interrupted(tmp_path)

    assert restored == (backup / "recovery.json",)
    assert relationship_path.read_bytes() == b"old relationships"
    assert tag_path.read_bytes() == b"old tags"


def test_allowed_dimension_value_scopes_round_trip_and_filter_exact_reverse_view(tmp_path):
    service,tags,_categories,_foundation,hoodie,composed,_explicit,_default_path,_user_path=_service(tmp_path)
    blue=tags.add_known_tag("blue",category="modifier_color")
    brown=tags.add_known_tag("brown",category="modifier_color")
    striped=tags.add_known_tag("striped",category="modifier_pattern")
    checkered=tags.add_known_tag("checkered",category="modifier_pattern")
    tags.save()
    current=service.effective_for_tag(hoodie.id)
    update=AllowedDimensionPolicyUpdate(
        ("modifier_color","modifier_pattern"),(
            AllowedDimensionValueScope("modifier_color",VALUE_SCOPE_ALL_EXCEPT,(brown.id,)),
            AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ONLY,(striped.id,)),
        ),
    )
    service.apply({hoodie.id:update},expected_fingerprints={hoodie.id:current.record_fingerprint})
    policy=service.effective_for_tag(hoodie.id)
    assert policy.allows_value("modifier_color",blue.id)
    assert not policy.allows_value("modifier_color",brown.id)
    assert policy.allows_value("modifier_pattern",striped.id)
    assert not policy.allows_value("modifier_pattern",checkered.id)
    inherited=service.effective_for_tag(composed.id)
    assert inherited.source_tag_id==hoodie.id
    assert inherited.allows_value("modifier_color",blue.id)
    assert not inherited.allows_value("modifier_color",brown.id)
    assert inherited.allows_value("modifier_pattern",striped.id)
    assert {entry.tag_id for entry in service.base_entries(group="modifier_pattern",value_id=striped.id)}=={hoodie.id}
    assert not service.base_entries(group="modifier_pattern",value_id=checkered.id)

    with pytest.raises(ValueError,match="not a reviewed member"):
        service.apply({
            hoodie.id:AllowedDimensionPolicyUpdate(
                ("modifier_pattern",),(
                    AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ONLY,(blue.id,)),
                ),
            )
        })


def test_allowed_dimension_branch_scopes_are_dynamic_nested_and_exact(tmp_path):
    (
        _service_before_categories,tags,categories,foundation,hoodie,composed,
        _explicit,default_path,user_path,
    )=_service(tmp_path)
    fabrics=categories.add("Fabric patterns",parent_id="modifier_pattern")
    novelty=categories.add("Novelty",parent_id=fabrics.id)
    marks=categories.add("Surface marks",parent_id="modifier_pattern")
    striped=tags.add_known_tag("striped",category=fabrics.id)
    plaid=tags.add_known_tag("plaid",category=fabrics.id)
    stars=tags.add_known_tag("stars",category=novelty.id)
    spotted=tags.add_known_tag("spotted",category=marks.id)
    plain=tags.add_known_tag("plain pattern",category="modifier_pattern")
    tags.save()
    service=AllowedDimensionPolicyService(
        tags,categories,foundation,default_path=default_path,user_path=user_path,
    )
    service.apply({hoodie.id:AllowedDimensionPolicyUpdate(
        ("modifier_pattern",),(
            AllowedDimensionValueScope("modifier_pattern",VALUE_SCOPE_ALL),
        ),
    )})
    before=service.effective_for_tag(hoodie.id)
    update=AllowedDimensionPolicyUpdate(
        ("modifier_pattern",),(
            AllowedDimensionValueScope(
                "modifier_pattern",VALUE_SCOPE_ONLY,
                (spotted.id,),(fabrics.id,),(striped.id,),(novelty.id,),
            ),
        ),
    )
    result=service.apply(
        {hoodie.id:update},
        expected_fingerprints={hoodie.id:before.record_fingerprint},
    )
    policy=service.effective_for_tag(hoodie.id)
    assert service.allows_value(policy,"modifier_pattern",plaid.id)
    assert not service.allows_value(policy,"modifier_pattern",striped.id)
    assert not service.allows_value(policy,"modifier_pattern",stars.id)
    assert service.allows_value(policy,"modifier_pattern",spotted.id)
    assert not service.allows_value(policy,"modifier_pattern",plain.id)
    inherited=service.effective_for_tag(composed.id)
    assert inherited.source_tag_id==hoodie.id
    assert service.allows_value(inherited,"modifier_pattern",plaid.id)

    relationship=service.workspace.user_store.relationships[
        allowed_dimension_relationship_id(hoodie.id,"modifier_pattern")
    ]
    assert [
        (endpoint.kind,endpoint.id,endpoint.extras.get("allowed_scope_role"))
        for endpoint in relationship.endpoints[2:]
    ]==[
        ("category",fabrics.id,"selection"),
        ("category",novelty.id,"exception"),
        ("tag",spotted.id,"selection"),
        ("tag",striped.id,"exception"),
    ]

    service.restore(result)
    restored=service.effective_for_tag(hoodie.id)
    assert restored.scope_for("modifier_pattern").mode==VALUE_SCOPE_ALL
    service.apply({hoodie.id:update})
    store=RelationshipStore(user_path)
    relationship=store.relationships[
        allowed_dimension_relationship_id(hoodie.id,"modifier_pattern")
    ]
    endpoints=tuple(
        replace(
            endpoint,
            extras={**endpoint.extras,"future_scope_hint":{"kept":True}},
        ) if endpoint.kind=="tag" and endpoint.id==striped.id else endpoint
        for endpoint in relationship.endpoints
    )
    store.replace(
        replace(item,endpoints=endpoints)
        if item.id==relationship.id else item
        for item in store.relationships.values()
    ); store.save_verified()
    service=AllowedDimensionPolicyService(
        tags,categories,foundation,default_path=default_path,user_path=user_path,
    )
    service.apply({hoodie.id:update})
    saved=service.workspace.user_store.relationships[relationship.id]
    striped_endpoint=next(
        endpoint for endpoint in saved.endpoints
        if endpoint.kind=="tag" and endpoint.id==striped.id
    )
    assert striped_endpoint.extras["future_scope_hint"]=={"kept":True}
    future=tags.add_known_tag("herringbone",category=fabrics.id); tags.save()
    reloaded=AllowedDimensionPolicyService(
        tags,categories,foundation,default_path=default_path,user_path=user_path,
    )
    assert reloaded.allows_value(
        reloaded.effective_for_tag(hoodie.id),"modifier_pattern",future.id,
    )


def test_allowed_dimension_branch_scope_rejects_conflicting_or_foreign_refs(tmp_path):
    service,tags,categories,_foundation,hoodie,*_rest=_service(tmp_path)
    branch=categories.add("Pattern branch",parent_id="modifier_pattern")
    unrelated=categories.add("Unrelated branch",parent_id="objects")
    separate=categories.add("Separate pattern family",parent_id="modifier_pattern")
    separate.extras["reusable_modifier_family"]=True; categories.save_user()
    striped=tags.add_known_tag("striped",category=branch.id); tags.save()
    service=AllowedDimensionPolicyService(
        tags,categories,service.foundation,
        default_path=service.workspace.default_store.path,
        user_path=service.workspace.user_store.path,
    )
    with pytest.raises(ValueError,match="conflicting decisions"):
        service.apply({hoodie.id:AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),(
                AllowedDimensionValueScope(
                    "modifier_pattern",VALUE_SCOPE_ONLY,(striped.id,),(),
                    (striped.id,),(),
                ),
            ),
        )})
    with pytest.raises(ValueError,match="not a descendant branch"):
        service.apply({hoodie.id:AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),(
                AllowedDimensionValueScope(
                    "modifier_pattern",VALUE_SCOPE_ONLY,(),(unrelated.id,),
                ),
            ),
        )})
    with pytest.raises(ValueError,match="not a descendant branch of this collection"):
        service.apply({hoodie.id:AllowedDimensionPolicyUpdate(
            ("modifier_pattern",),(
                AllowedDimensionValueScope(
                    "modifier_pattern",VALUE_SCOPE_ONLY,(),(separate.id,),
                ),
            ),
        )})


def test_allowed_dimension_inventory_is_bounded_for_twenty_thousand_tags(
    tmp_path, monkeypatch,
):
    (
        service,
        tags,
        _categories,
        _foundation,
        _hoodie,
        _composed,
        _explicit,
        _default_path,
        _user_path,
    ) = _service(tmp_path)
    tags.tags = {
        f"base_{index:05d}": TagRecord(
            id=f"base_{index:05d}",
            display=f"base {index:05d}",
        )
        for index in range(20_000)
    }
    tags.tags["striped"]=TagRecord(
        id="striped",display="striped",category="modifier_pattern",
    )
    tags._rebuild_lookup()
    default_store = RelationshipStore(_default_path)
    default_store.replace(
        KnowledgeRelationship(
            f"base_{index:05d}.allowed.pattern",
            ALLOWED_DIMENSION,
            (
                RelationshipEndpoint(
                    "tag", f"base_{index:05d}", f"base {index:05d}",
                ),
                RelationshipEndpoint(
                    "modifier_dimension", "modifier_pattern", "Pattern",
                ),
            ),
            source="scale_fixture",
            layer="default",
            details=(("value_scope","all"),),
        )
        for index in range(20_000)
    )
    default_store.save_verified(backup_root=tmp_path/"relationship-backups")
    service = AllowedDimensionPolicyService(
        tags,
        _categories,
        _foundation,
        default_path=_default_path,
        user_path=_user_path,
    )

    started = time.perf_counter()
    entries = service.base_entries(group="modifier_pattern")
    elapsed = time.perf_counter() - started

    assert len(entries) == 20_000
    assert entries[-1].tag_id == "base_19999"
    assert elapsed < 4.0
    started=time.perf_counter()
    exact_entries=service.base_entries(
        group="modifier_pattern",value_id="striped",
    )
    exact_elapsed=time.perf_counter()-started
    assert len(exact_entries)==20_000
    assert exact_elapsed<4.0

    label_calls=[]
    modifier_group_label=service.foundation.modifier_group_label
    monkeypatch.setattr(
        service.foundation,"modifier_group_label",
        lambda family_id,categories:(
            label_calls.append(family_id)
            or modifier_group_label(family_id,categories)
        ),
    )
    started=time.perf_counter()
    audit_entries=service.audit_entries()
    audit_elapsed=time.perf_counter()-started
    assert len(audit_entries)==20_000
    assert audit_entries[-1].tag_id=="base_19999"
    assert all(entry.scope_mode==VALUE_SCOPE_ALL for entry in audit_entries)
    assert label_calls==["modifier_pattern"]
    assert audit_elapsed<4.0
