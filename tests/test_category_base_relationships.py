from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from core.category_base_relationships import (
    CATEGORY_BASE_MEMBER_SCOPE_DESCENDANTS,
    CATEGORY_BASE_MEMBER_SCOPE_DIRECT,
    DEFAULT_CATEGORY_BASE_COMPILER,
    REVIEWED_CATEGORY_BASE_AUTHORITY,
    category_base_relationship_index,
    category_base_relationship_id,
    direct_category_base_authority,
    load_reviewed_default_category_base_relationships,
    stage_category_base_change,
)
from core.category_registry import (
    CategoryRecord,
    CategoryRegistry,
    exact_category_anchor_ids,
)
from core.conflict_rules import ConflictRuleEngine
from core.default_sync import load_effective_tag_defaults
from core.knowledge_relationships import (
    CATEGORY_BASE,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore, validate_relationships
from core.relationship_workspace import RelationshipWorkspaceService
from core.tag_database import TagDatabase


DEFAULTS = Path("data/defaults")


def _effective_tags(tmp_path: Path) -> TagDatabase:
    effective = load_effective_tag_defaults(DEFAULTS)
    path = tmp_path / "tags.json"
    path.write_text(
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
    return TagDatabase(path)


def test_category_base_relationship_id_is_stable_for_category() -> None:
    assert category_base_relationship_id("hair") == category_base_relationship_id("hair")
    assert category_base_relationship_id("hair") != category_base_relationship_id("ears")


def test_shipped_category_base_loader_requires_canonical_reviewed_authority(
    tmp_path: Path,
) -> None:
    tags = TagDatabase(tmp_path / "tags.json")
    base = tags.add_known_tag("hair", category="appearance")
    categories = CategoryRegistry(tmp_path / "defaults.json", tmp_path / "user.json")
    categories.categories = {
        "hair": CategoryRecord(
            "hair", "Hair", base_tag_id=base.id, base_tag_policy="own",
        ),
        "unset": CategoryRecord("unset", "Unset", base_tag_policy="none"),
    }
    relationship = KnowledgeRelationship(
        id=category_base_relationship_id("hair"),
        kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category", "hair", "Hair"),
            RelationshipEndpoint("tag", base.id, base.display),
        ),
        directed=True,
        scope="organization",
        label="Hair Category Base Tag",
        reviewed=True,
        source="legacy compiler",
        details=(("policy", "own"), ("default_compiler", DEFAULT_CATEGORY_BASE_COMPILER)),
        layer="default",
    )

    loaded = load_reviewed_default_category_base_relationships(
        categories, tags, (relationship,),
    )

    assert len(loaded) == 1
    relationship = loaded[0]
    assert relationship.id == category_base_relationship_id("hair")
    assert relationship.kind == CATEGORY_BASE
    assert tuple(endpoint.id for endpoint in relationship.endpoints) == ("hair", base.id)
    assert relationship.scope == "organization"
    assert dict(relationship.details) == {
        "member_scope": CATEGORY_BASE_MEMBER_SCOPE_DIRECT,
        "policy": "own",
        "reviewed_authority": REVIEWED_CATEGORY_BASE_AUTHORITY,
    }

    categories.categories["hair"] = CategoryRecord(
        "hair", "Hair", parent_id="appearance",
    )
    assert load_reviewed_default_category_base_relationships(
        categories, tags, loaded,
    )[0].target_endpoints[0].id == base.id

    categories.categories["hair"] = CategoryRecord(
        "hair", "Hair", parent_id="appearance", base_tag_policy="own",
    )
    with pytest.raises(ValueError, match="own policy without a Base Tag"):
        load_reviewed_default_category_base_relationships(
            categories, tags, loaded,
        )

    categories.categories["hair"] = CategoryRecord(
        "hair", "Hair", parent_id="appearance",
    )
    categories.categories["broken"] = CategoryRecord(
        "broken", "Broken", base_tag_id="missing", base_tag_policy="own",
    )
    with pytest.raises(ValueError, match="lack canonical authority"):
        load_reviewed_default_category_base_relationships(
            categories, tags, (relationship,),
        )


def test_canonical_category_base_owns_projection_and_fails_closed_on_ambiguity(
    tmp_path: Path,
) -> None:
    tags = TagDatabase(tmp_path / "tags.json")
    projected = tags.add_known_tag("projected base", category="objects")
    canonical = tags.add_known_tag("canonical base", category="objects")
    record = CategoryRecord(
        "objects", "Objects", base_tag_id=projected.id, base_tag_policy="own",
    )
    relationship = KnowledgeRelationship(
        id=category_base_relationship_id(record.id),
        kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category", record.id, record.name),
            RelationshipEndpoint("tag", canonical.id, canonical.display),
        ),
        directed=True,
        scope="organization",
        reviewed=True,
        source="test",
        details=(("policy", "own"),),
    )

    direct = direct_category_base_authority(
        record, category_base_relationship_index((relationship,)),
    )
    assert (direct.base_tag_id, direct.policy, direct.represented, direct.ambiguous) == (
        canonical.id, "own", True, False,
    )
    assert direct.member_scope == CATEGORY_BASE_MEMBER_SCOPE_DESCENDANTS
    assert not direct.scope_reviewed

    scoped = direct_category_base_authority(
        record,
        category_base_relationship_index((replace(
            relationship,
            details=(("policy", "own"), ("member_scope", "direct")),
        ),)),
    )
    assert scoped.member_scope == CATEGORY_BASE_MEMBER_SCOPE_DIRECT
    assert scoped.scope_reviewed

    invalid_scope = direct_category_base_authority(
        record,
        category_base_relationship_index((replace(
            relationship,
            details=(("policy", "own"), ("member_scope", "branch")),
        ),)),
    )
    assert invalid_scope.ambiguous and not invalid_scope.base_tag_id
    categories = CategoryRegistry(
        tmp_path / "categories.default.json", tmp_path / "categories.user.json",
    )
    categories.categories = {record.id: record}
    categories.configure_category_base_authority((relationship,))
    assert categories.get(record.id).base_tag_id == projected.id
    registry_direct = categories.direct_category_base(record.id)
    assert registry_direct.base_tag_id == canonical.id

    disabled = replace(
        relationship, disabled=True, details=(("policy", "none"),),
    )
    suppressed = direct_category_base_authority(
        record, category_base_relationship_index((disabled,)),
    )
    assert (suppressed.base_tag_id, suppressed.policy, suppressed.ambiguous) == (
        "", "none", False,
    )

    duplicate = replace(relationship, id="category_base.duplicate")
    ambiguous = direct_category_base_authority(
        record, category_base_relationship_index((relationship, duplicate)),
    )
    assert ambiguous.ambiguous and not ambiguous.base_tag_id
    assert any(
        issue.code == "duplicate_category_base"
        for issue in validate_relationships((relationship, duplicate))
    )


def test_category_base_change_stages_user_authority_and_projection_policy(
    tmp_path: Path,
) -> None:
    tags = TagDatabase(tmp_path / "tags.json")
    first = tags.add_known_tag("first base", category="objects")
    second = tags.add_known_tag("second base", category="objects")
    category = CategoryRecord(
        "objects", "Objects", base_tag_id=first.id, base_tag_policy="own",
    )
    default = KnowledgeRelationship(
        id=category_base_relationship_id(category.id),
        kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category", category.id, category.name),
            RelationshipEndpoint("tag", first.id, first.display),
        ),
        directed=True,
        scope="organization",
        reviewed=True,
        source="test default",
        details=(("policy", "own"),),
        layer="default",
    )

    changed, changed_ids = stage_category_base_change(
        category, tags.tags, {default.id: default}, {},
        policy="own", base_tag_id=second.id,
    )
    override = changed[default.id]
    assert changed_ids == (default.id,)
    assert override.layer == "user" and not override.disabled
    assert override.target_endpoints[0].id == second.id
    assert dict(override.details)["member_scope"] == CATEGORY_BASE_MEMBER_SCOPE_DIRECT

    cleared, _ = stage_category_base_change(
        category, tags.tags, {default.id: default}, changed,
        policy="none", previous_base_tag_id=second.id,
    )
    disabled = cleared[default.id]
    assert disabled.disabled
    assert dict(disabled.details)["policy"] == "none"


def test_shipped_category_bases_are_canonical_and_cover_legacy_compatibility(
    tmp_path: Path,
) -> None:
    tags = _effective_tags(tmp_path)
    categories = CategoryRegistry(
        DEFAULTS / "categories.json", tmp_path / "categories.json",
    )
    stored = RelationshipStore(DEFAULTS / "relationships.json")
    reviewed = load_reviewed_default_category_base_relationships(
        categories, tags, stored.relationships.values(),
    )

    assert len(reviewed) == 98
    assert all(
        dict(item.details).get("reviewed_authority")
        == REVIEWED_CATEGORY_BASE_AUTHORITY
        for item in reviewed
    )
    assert all(
        "default_compiler" not in dict(item.details)
        for item in reviewed
    )
    scope_counts = {
        scope:sum(dict(item.details).get("member_scope")==scope for item in reviewed)
        for scope in (
            CATEGORY_BASE_MEMBER_SCOPE_DIRECT,
            CATEGORY_BASE_MEMBER_SCOPE_DESCENDANTS,
        )
    }
    assert scope_counts == {
        CATEGORY_BASE_MEMBER_SCOPE_DIRECT:86,
        CATEGORY_BASE_MEMBER_SCOPE_DESCENDANTS:12,
    }
    categories.configure_category_base_authority(reviewed)
    children: dict[str, set[str]] = {}
    for category in categories.categories.values():
        children.setdefault(str(category.parent_id or ""), set()).add(category.id)
    ancestor_source_ids = set()
    for item in reviewed:
        source = item.source_endpoint
        if source is None:
            continue
        pending = list(children.get(source.id, ()))
        if pending:
            ancestor_source_ids.add(source.id)
    assert len(ancestor_source_ids) == 12
    legacy_relationships = tuple(
        replace(
            item,
            details=tuple(
                pair for pair in item.details if pair[0] != "member_scope"
            ),
        )
        for item in reviewed
    )
    legacy_categories = CategoryRegistry(
        DEFAULTS / "categories.json", tmp_path / "legacy-categories.json",
    )
    legacy_categories.configure_category_base_authority(legacy_relationships)
    anchors = exact_category_anchor_ids(
        categories.categories.values(), tags.tags.values(),
    )
    before = {
        record.id:tags.effective_base_tag(
            record,legacy_categories,derived_anchors=anchors,
        )
        for record in tags.tags.values()
    }
    after = {
        record.id:tags.effective_base_tag(
            record,categories,derived_anchors=anchors,
        )
        for record in tags.tags.values()
    }
    assert after == before

    legacy = KnowledgeRelationshipRegistry.from_legacy(
        tags,
        categories=categories,
        conflicts=ConflictRuleEngine.load(DEFAULTS / "conflicts.json"),
    )
    workspace = RelationshipWorkspaceService(
        DEFAULTS / "relationships.json", tmp_path / "relationships.json",
    )
    assessment = workspace.assess_legacy_migration(legacy)
    assert assessment.legacy_total == 20_997
    assert assessment.already_represented == 20_997
    assert assessment.additions == ()
