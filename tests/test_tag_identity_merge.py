from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest

import core.tag_identity_merge as merge_module
from core.automation_rule_conversion import RulePairAdmission, RuleConversionAdmissionError
from core import (
    CategoryRegistry,
    CharacterDatabase,
    ConfirmedTagIdentityService,
    TagDatabase,
    TagIdentityMergeService,
)
from core.annotation import ImageAnnotation
from core.knowledge_relationships import (
    CATEGORY_BASE,
    ENTITY_TAG,
    ENTAILMENT,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.category_base_relationships import category_base_relationship_id
from core.relationship_store import RelationshipStore
from core.tag_alias_relationships import publish_tag_alias_storage_authority
from core.tag_semantic_relationships import effective_tag_semantic_links


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _stores(tmp_path):
    defaults = tmp_path / "defaults"
    user = tmp_path / "user"
    _write(defaults / "categories.json", {
        "schema_version": 5,
        "categories": [
            {"id": "appearance", "name": "Appearance", "parent_id": None},
            {"id": "eyes", "name": "Eyes", "parent_id": "appearance", "base_tag_id": "donor", "base_tag_policy": "own"},
            {"id": "other", "name": "Other", "parent_id": None},
            {
                "id": "character_identity",
                "name": "Character Identity",
                "parent_id": None,
                "semantic_role": "character_identity",
                "protected": True,
            },
        ],
    })
    _write(user / "categories.json", {"schema_version": 5, "categories": []})
    _write(user / "tags.json", {"schema_version": 5, "tags": [], "merge_rules": []})
    _write(defaults / "relationships.json", {
        "schema_version": 1,
        "relationships": [],
    })
    _write(user / "relationships.json", {
        "schema_version": 1,
        "relationships": [],
    })
    categories = CategoryRegistry(defaults / "categories.json", user / "categories.json")
    tags = TagDatabase(user / "tags.json")
    characters = CharacterDatabase(user)
    return defaults, user, categories, tags, characters


def test_bound_identity_merge_refuses_pending_conversion_before_backup(tmp_path):
    _defaults, user, categories, tags, _characters = _stores(tmp_path)
    survivor = tags.add_known_tag("blue eyes", category="eyes")
    donor = tags.add_known_tag("azure eyes", category="eyes")
    tags.save()
    admission = RulePairAdmission(user.resolve())
    bound_tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    service = TagIdentityMergeService(bound_tags, categories)
    before = {path: path.read_bytes() for path in (
        bound_tags.path, categories.user_path, user / "relationships.json",
    )}
    admission.pending_root.mkdir()
    (admission.pending_root / "unreviewed.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        service.apply(survivor.id, (donor.id,), resolutions={})

    assert not (user / "backups" / "tag-identity-merge").exists()
    assert {path: path.read_bytes() for path in before} == before


def test_bound_identity_merge_holds_exclusion_through_rollback(tmp_path, monkeypatch):
    _defaults, user, categories, tags, _characters = _stores(tmp_path)
    survivor = tags.add_known_tag("blue eyes", category="eyes")
    donor = tags.add_known_tag("azure eyes", category="eyes")
    tags.save()
    admission = RulePairAdmission(user.resolve())
    bound_tags = TagDatabase(admission.knowledge_path, rule_pair_admission=admission)
    service = TagIdentityMergeService(bound_tags, categories)
    before = {path: path.read_bytes() for path in (
        bound_tags.path, categories.user_path, user / "relationships.json",
    )}
    original_admit = RulePairAdmission.admit
    original_atomic_json = merge_module._atomic_json
    original_atomic_bytes = merge_module._atomic_bytes
    depth = 0
    saw_tag_write = saw_rollback = False

    @contextmanager
    def tracked_admit(bound):
        nonlocal depth
        with original_admit(bound):
            depth += 1
            try:
                yield
            finally:
                depth -= 1

    def fail_after_tag_write(path, payload):
        nonlocal saw_tag_write
        assert depth > 0
        if path == categories.user_path:
            raise OSError("synthetic category write failure")
        if path == bound_tags.path:
            saw_tag_write = True
        return original_atomic_json(path, payload)

    def restore_under_exclusion(path, content):
        nonlocal saw_rollback
        assert depth > 0
        if path == bound_tags.path and content == before[bound_tags.path] and saw_tag_write:
            saw_rollback = True
        return original_atomic_bytes(path, content)

    monkeypatch.setattr(RulePairAdmission, "admit", tracked_admit)
    monkeypatch.setattr(merge_module, "_atomic_json", fail_after_tag_write)
    monkeypatch.setattr(merge_module, "_atomic_bytes", restore_under_exclusion)
    with pytest.raises(OSError, match="synthetic category write failure"):
        service.apply(survivor.id, (donor.id,), resolutions={})

    assert depth == 0 and saw_tag_write and saw_rollback
    assert {path: path.read_bytes() for path in before} == before


def test_duplicate_merge_reassigns_references_and_preserves_image_identity(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("blue eyes", category="eyes")
    donor = tags.add_known_tag("azure eyes", category="eyes")
    dependent = tags.add_known_tag("bright eyes", category="eyes")
    dependent.parent_id = donor.id
    categories.get("eyes").base_tag_id = donor.id
    categories.get("eyes").source = "user"
    category_base=KnowledgeRelationship(
        category_base_relationship_id("eyes"),CATEGORY_BASE,
        (
            RelationshipEndpoint("category","eyes","Eyes"),
            RelationshipEndpoint("tag",donor.id,donor.display),
        ),
        directed=True,scope="organization",reviewed=True,
        source="test",layer="user",details=(("policy","own"),),
    )
    _write(
        user/"relationships.json",
        {
            "schema_version":1,
            "relationships":[category_base.to_dict()],
        },
    )
    characters.load()
    characters.add_character(
        "Hero",
        knowledge_tag={
            "tag_id": donor.id,
            "status": "reviewed",
            "basis": "test",
        },
    )
    characters.add_character(
        "Reviewer",
        knowledge_tag={
            "status": "reviewed_exclusions",
            "excluded_tag_ids": [donor.id],
            "basis": "test",
        },
    )
    tags.save()
    categories.save_user()
    characters.save()
    annotation = ImageAnnotation(
        "example.png",
        sdxl_tags=["azure eyes"],
        tag_identities={"azure eyes": donor.id},
    )

    result = TagIdentityMergeService(tags, categories, characters).apply(
        survivor.id,
        (donor.id,),
        resolutions={},
    )

    restored = TagDatabase(tags.path)
    restored_categories = CategoryRegistry(categories.default_path, categories.user_path)
    restored_characters = CharacterDatabase(user)
    assert donor.id not in restored.tags
    assert restored.resolve_tag_id(donor.id) == survivor.id
    assert donor.id in restored.removed_tag_ids
    restored_relationships=RelationshipStore(user/"relationships.json")
    publish_tag_alias_storage_authority(
        restored,restored_relationships.relationships.values(),
    )
    assert restored.find("azure eyes").id == survivor.id
    aliases=[
        relationship for relationship in restored_relationships.relationships.values()
        if relationship.kind=="identity_alias" and not relationship.disabled
    ]
    assert any(
        relationship.source_endpoint.label=="azure eyes"
        and relationship.target_endpoints[0].id==survivor.id
        for relationship in aliases
    )
    assert restored.tags[dependent.id].parent_id == survivor.id
    stored_categories=json.loads(
        categories.user_path.read_text(encoding="utf-8")
    )
    stored_eyes=next(
        item for item in stored_categories["categories"]
        if item["id"]=="eyes"
    )
    assert stored_categories["schema_version"]==CategoryRegistry.SCHEMA_VERSION
    assert "base_tag_id" not in stored_eyes
    assert "base_tag_policy" not in stored_eyes
    effective_relationships=dict(
        RelationshipStore(_defaults/"relationships.json").relationships,
    )
    effective_relationships.update(
        RelationshipStore(user/"relationships.json").relationships,
    )
    restored_categories.configure_category_base_authority(
        effective_relationships.values(),
    )
    restored_base=restored_categories.direct_category_base("eyes")
    assert restored_base.policy=="own" and restored_base.base_tag_id==survivor.id
    assert restored_characters.characters["hero"].knowledge_tag["tag_id"] == survivor.id
    assert restored_characters.characters["reviewer"].knowledge_tag[
        "excluded_tag_ids"
    ] == [survivor.id]
    assert json.loads((result.backup_directory / "recovery.json").read_text(encoding="utf-8"))["status"] == "complete"

    resolution = ConfirmedTagIdentityService(restored).require_existing(
        annotation.all_structured_tags(),
        stored_ids=annotation.tag_identities,
        confirmation=False,
    )
    assert resolution.stable_ids == (survivor.id,)
    assert annotation.sdxl_tags == ["azure eyes"]
    assert annotation.tag_identities == {"azure eyes": donor.id}


def test_duplicate_merge_projects_effective_canonical_entity_tag_authority(tmp_path):
    _defaults,user,categories,tags,characters=_stores(tmp_path)
    survivor=tags.add_known_tag("blue eyes",category="eyes")
    donor=tags.add_known_tag("azure eyes",category="eyes")
    hero=characters.add_character("Canonical Hero")
    retired=characters.add_character(
        "Retired Link",
        knowledge_tag={"tag_id":donor.id,"status":"reviewed","basis":"legacy"},
    )
    relationships=(
        KnowledgeRelationship(
            id="hero_entity_tag",kind=ENTITY_TAG,
            endpoints=(
                RelationshipEndpoint("character",hero.id,hero.name),
                RelationshipEndpoint("tag",donor.id,donor.display),
            ),layer="user",source="test",
        ),
        KnowledgeRelationship(
            id="retired_entity_tag",kind=ENTITY_TAG,
            endpoints=(
                RelationshipEndpoint("character",retired.id,retired.name),
                RelationshipEndpoint("tag",donor.id,donor.display),
            ),layer="user",source="test",disabled=True,
        ),
    )
    store=RelationshipStore(user/"relationships.json")
    store.replace(relationships)
    store.save_verified(backup_root=tmp_path/"relationship-setup")
    tags.save(); characters.load()

    TagIdentityMergeService(tags,categories,characters).apply(
        survivor.id,(donor.id,),resolutions={},
    )

    reloaded=CharacterDatabase(user)
    assert reloaded.entity_tag_id("character",hero.id)==survivor.id
    assert reloaded.characters[hero.id].knowledge_tag["tag_id"]==survivor.id
    assert reloaded.entity_tag_id("character",retired.id)==""
    assert reloaded.characters[retired.id].knowledge_tag=={}
    stored = json.loads((user / "characters.json").read_text(encoding="utf-8"))
    stored_by_id = {item["id"]: item for item in stored["characters"]}
    assert "knowledge_tag" not in stored_by_id[hero.id]
    assert "knowledge_tag" not in stored_by_id[retired.id]


def test_duplicate_merge_remaps_canonical_constraint_without_live_projection(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("blue eyes", category="eyes")
    donor = tags.add_known_tag("azure eyes", category="eyes")
    contrary = tags.add_known_tag("red eyes", category="eyes")
    donor.conflicts = [contrary.id]
    contrary.conflicts = [donor.id]
    tags.save()
    relationship = KnowledgeRelationship(
        id="constraint.eye_color",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", donor.id, donor.display),
            RelationshipEndpoint("tag", contrary.id, contrary.display),
        ),
        directed=False,
        scope="same_character",
        source="user_review",
        layer="user",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
        extras={"future_marker": {"keep": True}},
    )
    store = RelationshipStore(user / "relationships.json")
    store.replace((relationship,))
    store.save_verified(backup_root=tmp_path / "relationship-setup")

    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    assert plan.canonical_relationship_ids == (relationship.id,)
    result = service.apply(survivor.id, (donor.id,), resolutions={})

    restored = TagDatabase(tags.path)
    remapped = RelationshipStore(user / "relationships.json").relationships[
        relationship.id
    ]
    assert [(item.kind, item.id) for item in remapped.endpoints] == [
        ("tag", survivor.id),
        ("tag", contrary.id),
    ]
    assert remapped.version == relationship.version + 1
    assert remapped.layer == "user"
    assert remapped.source == "tag_identity_merge"
    assert remapped.extras["future_marker"] == {"keep": True}
    assert remapped.extras["identity_merge"]["previous_endpoints"] == [
        item.to_dict() for item in relationship.endpoints
    ]
    assert restored.tags[survivor.id].conflicts == []
    assert restored.tags[contrary.id].conflicts == []
    manifest = json.loads(
        (result.backup_directory / "recovery.json").read_text(encoding="utf-8")
    )
    assert "relationships.json" in {
        Path(item["target"]).name for item in manifest["files"]
    }


def test_duplicate_merge_retires_canonical_relationship_that_collapses_to_self(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    survivor.conflicts = [donor.id]
    donor.conflicts = [survivor.id]
    tags.save()
    relationship = KnowledgeRelationship(
        id="constraint.duplicate_pair",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", survivor.id, survivor.display),
            RelationshipEndpoint("tag", donor.id, donor.display),
        ),
        directed=False,
        scope="same_character",
        source="user_review",
        layer="user",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    store = RelationshipStore(user / "relationships.json")
    store.replace((relationship,))
    store.save_verified(backup_root=tmp_path / "relationship-setup")

    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    assert plan.retired_relationship_ids == (relationship.id,)
    service.apply(
        survivor.id,
        (donor.id,),
        resolutions={},
    )

    restored = TagDatabase(tags.path)
    retired = RelationshipStore(user / "relationships.json").relationships[
        relationship.id
    ]
    assert retired.disabled is True
    assert [(item.kind, item.id) for item in retired.endpoints] == [
        ("tag", survivor.id),
        ("merged_tag", donor.id),
    ]
    assert retired.extras["identity_merge"]["action"] == (
        "retired_collapsed_relationship"
    )
    assert restored.tags[survivor.id].conflicts == []


def test_duplicate_merge_keeps_valid_remainder_of_multi_member_constraint(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    third = tags.add_known_tag("third value", category="eyes")
    survivor.conflicts = [donor.id, third.id]
    donor.conflicts = [survivor.id, third.id]
    third.conflicts = [survivor.id, donor.id]
    tags.save()
    relationship = KnowledgeRelationship(
        id="constraint.multi_member",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", survivor.id, survivor.display),
            RelationshipEndpoint("tag", donor.id, donor.display),
            RelationshipEndpoint("tag", third.id, third.display),
        ),
        directed=False,
        scope="same_character",
        source="user_review",
        layer="user",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    store = RelationshipStore(user / "relationships.json")
    store.replace((relationship,))
    store.save_verified(backup_root=tmp_path / "relationship-setup")

    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    assert plan.retired_relationship_ids == ()
    service.apply(survivor.id, (donor.id,), resolutions={})

    remapped = RelationshipStore(user / "relationships.json").relationships[
        relationship.id
    ]
    assert remapped.disabled is False
    assert [(item.kind, item.id) for item in remapped.endpoints] == [
        ("tag", survivor.id),
        ("tag", third.id),
    ]
    assert remapped.extras["identity_merge"]["action"] == (
        "deduplicated_remapped_endpoints"
    )
    restored = TagDatabase(tags.path)
    assert restored.tags[survivor.id].conflicts == []
    assert restored.tags[third.id].conflicts == []


def test_duplicate_merge_creates_user_override_for_remapped_default_relationship(tmp_path):
    defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    related = tags.add_known_tag("related", category="other")
    tags.save()
    default_relationship = KnowledgeRelationship(
        id="default.advisory",
        kind="advisory_association",
        endpoints=(
            RelationshipEndpoint("tag", donor.id, donor.display),
            RelationshipEndpoint("tag", related.id, related.display),
        ),
        directed=False,
        scope="any",
        source="shipped",
        layer="default",
        extras={"future_default": "preserved"},
    )
    default_store = RelationshipStore(defaults / "relationships.json")
    default_store.replace((default_relationship,))
    default_store.save_verified(backup_root=tmp_path / "relationship-setup")
    default_bytes = (defaults / "relationships.json").read_bytes()

    TagIdentityMergeService(tags, categories, characters).apply(
        survivor.id,
        (donor.id,),
        resolutions={},
    )

    assert (defaults / "relationships.json").read_bytes() == default_bytes
    override = RelationshipStore(user / "relationships.json").relationships[
        default_relationship.id
    ]
    assert override.layer == "user"
    assert override.source == "tag_identity_merge"
    assert [(item.kind, item.id) for item in override.endpoints] == [
        ("tag", survivor.id),
        ("tag", related.id),
    ]
    assert override.extras["future_default"] == "preserved"


def test_duplicate_merge_retires_semantic_duplicate_without_live_projection(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    contrary = tags.add_known_tag("contrary", category="other")
    donor.conflicts = [contrary.id]
    contrary.conflicts = [donor.id]
    tags.save()
    existing = KnowledgeRelationship(
        id="constraint.existing_survivor",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", survivor.id, survivor.display),
            RelationshipEndpoint("tag", contrary.id, contrary.display),
        ),
        directed=False,
        scope="same_character",
        source="user_review",
        layer="user",
    )
    projected = KnowledgeRelationship(
        id="constraint.projected_donor",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", donor.id, donor.display),
            RelationshipEndpoint("tag", contrary.id, contrary.display),
        ),
        directed=False,
        scope="same_character",
        source="user_review",
        layer="user",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    store = RelationshipStore(user / "relationships.json")
    store.replace((existing, projected))
    store.save_verified(backup_root=tmp_path / "relationship-setup")

    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    assert plan.retired_relationship_ids == (existing.id,)
    assert set(plan.canonical_relationship_ids) == {existing.id, projected.id}
    service.apply(survivor.id, (donor.id,), resolutions={})

    relationships = RelationshipStore(user / "relationships.json").relationships
    assert relationships[existing.id].disabled is True
    assert relationships[existing.id].extras["identity_merge"][
        "superseded_by_relationship_id"
    ] == projected.id
    assert relationships[projected.id].disabled is False
    assert {item.id for item in relationships[projected.id].endpoints} == {
        survivor.id,
        contrary.id,
    }
    restored = TagDatabase(tags.path)
    assert restored.tags[survivor.id].conflicts == []
    assert restored.tags[contrary.id].conflicts == []


def test_duplicate_merge_uses_canonical_semantics_not_stale_inline_projection(tmp_path):
    _defaults,user,categories,tags,characters=_stores(tmp_path)
    survivor=tags.add_known_tag("canonical",category="eyes")
    donor=tags.add_known_tag("duplicate",category="eyes")
    stale=tags.add_known_tag("stale relation",category="other")
    implied=tags.add_known_tag("canonical meaning",category="other")
    survivor.parent_id=stale.id
    donor.implies=[stale.id]
    tags.save()
    disabled_parent=KnowledgeRelationship(
        id="specificity.disabled_survivor",kind=SPECIFICITY,
        endpoints=(
            RelationshipEndpoint("tag",survivor.id,survivor.display),
            RelationshipEndpoint("tag",stale.id,stale.display),
        ),
        layer="user",disabled=True,
    )
    canonical_implies=KnowledgeRelationship(
        id="entailment.donor",kind=ENTAILMENT,
        endpoints=(
            RelationshipEndpoint("tag",donor.id,donor.display),
            RelationshipEndpoint("tag",implied.id,implied.display),
        ),
        layer="user",
    )
    store=RelationshipStore(user/"relationships.json")
    store.replace((disabled_parent,canonical_implies)); store.save_verified()
    service=TagIdentityMergeService(tags,categories,characters)

    plan=service.preview(survivor.id,(donor.id,))

    assert "parent_id" not in {item.key for item in plan.conflicts}
    service.apply(survivor.id,(donor.id,),resolutions={})
    restored=TagDatabase(tags.path)
    assert restored.tags[survivor.id].parent_id is None
    assert restored.tags[survivor.id].implies==[]
    effective=effective_tag_semantic_links(
        restored.tags[survivor.id],
        RelationshipStore(user/"relationships.json").relationships.values(),
    )
    assert effective.implies==(implied.id,)


def test_duplicate_merge_blocks_relationship_overlap_with_different_conditions(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    related = tags.add_known_tag("related", category="other")
    tags.save()
    existing = KnowledgeRelationship(
        id="advisory.character_scope",
        kind="advisory_association",
        endpoints=(
            RelationshipEndpoint("tag", survivor.id, survivor.display),
            RelationshipEndpoint("tag", related.id, related.display),
        ),
        directed=False,
        scope="any",
        source="user_review",
        layer="user",
        extras={"condition": {"owner": "character"}},
    )
    donor_relationship = KnowledgeRelationship(
        id="advisory.object_scope",
        kind="advisory_association",
        endpoints=(
            RelationshipEndpoint("tag", donor.id, donor.display),
            RelationshipEndpoint("tag", related.id, related.display),
        ),
        directed=False,
        scope="any",
        source="user_review",
        layer="user",
        extras={"condition": {"owner": "object"}},
    )
    store = RelationshipStore(user / "relationships.json")
    store.replace((existing, donor_relationship))
    store.save_verified(backup_root=tmp_path / "relationship-setup")
    before_tags = tags.path.read_bytes()
    before_relationships = (user / "relationships.json").read_bytes()

    with pytest.raises(ValueError, match="different reviewed details or conditions"):
        TagIdentityMergeService(tags, categories, characters).preview(
            survivor.id,
            (donor.id,),
        )

    assert tags.path.read_bytes() == before_tags
    assert (user / "relationships.json").read_bytes() == before_relationships


def test_merge_requires_explicit_choices_for_incompatible_reviewed_fields(tmp_path):
    _defaults, _user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="other")
    survivor.properties["meaning"] = "survivor meaning"
    donor.properties["meaning"] = "donor meaning"
    survivor.content_sensitivity.classification_status = "reviewed"
    survivor.content_sensitivity.minimum_rating = "general"
    donor.content_sensitivity.classification_status = "reviewed"
    donor.content_sensitivity.minimum_rating = "sensitive"
    tags.save()
    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    conflict_keys = {conflict.key for conflict in plan.conflicts}
    assert {"category", "property:meaning", "content_sensitivity"}.issubset(conflict_keys)
    before = tags.path.read_bytes()

    with pytest.raises(ValueError, match="Resolve every reviewed field conflict"):
        service.apply(survivor.id, (donor.id,), resolutions={})
    assert tags.path.read_bytes() == before

    service.apply(
        survivor.id,
        (donor.id,),
        resolutions={
            "category": survivor.id,
            "property:meaning": donor.id,
            "content_sensitivity": donor.id,
        },
    )
    restored = TagDatabase(tags.path)
    assert restored.tags[survivor.id].category == "eyes"
    assert restored.tags[survivor.id].properties["meaning"] == "donor meaning"
    assert restored.tags[survivor.id].content_sensitivity.minimum_rating == "sensitive"


def test_merge_requires_one_character_owner_and_preserves_losing_record(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("hero", category="character_identity")
    donor = tags.add_known_tag("hero alternate", category="character_identity")
    characters.add_character(
        "Hero A",
        knowledge_tag={"tag_id": survivor.id, "status": "reviewed"},
    )
    characters.add_character(
        "Hero B",
        knowledge_tag={"tag_id": donor.id, "status": "reviewed"},
    )
    tags.save()
    characters.save()
    service = TagIdentityMergeService(tags, categories, characters)
    plan = service.preview(survivor.id, (donor.id,))
    conflict = next(item for item in plan.conflicts if item.key == "character_owner:Character Identity")
    keep_id = next(choice.key for choice in conflict.choices if "Hero A" in choice.label)

    service.apply(
        survivor.id,
        (donor.id,),
        resolutions={conflict.key: keep_id},
    )

    restored = CharacterDatabase(user)
    kept = restored.characters[keep_id]
    losing = next(record for record in restored.characters.values() if record.id != keep_id)
    assert kept.knowledge_tag["tag_id"] == survivor.id
    assert losing.knowledge_tag["status"] == "reviewed_exclusions"
    assert survivor.id in losing.knowledge_tag["excluded_tag_ids"]
    assert losing.knowledge_tag["previous_reviewed_link"]["tag_id"] == donor.id


def test_merge_rejects_character_role_and_ordinary_tag_mix(tmp_path):
    _defaults, _user, categories, tags, characters = _stores(tmp_path)
    identity = tags.add_known_tag("hero", category="character_identity")
    ordinary = tags.add_known_tag("hero descriptor", category="other")
    tags.save()

    with pytest.raises(ValueError, match="incompatible Character"):
        TagIdentityMergeService(tags, categories, characters).preview(
            identity.id,
            (ordinary.id,),
        )


def test_merge_rejects_stale_system_knowledge_without_writing(tmp_path):
    _defaults, _user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    tags.save()
    service = TagIdentityMergeService(tags, categories, characters)
    payload = json.loads(tags.path.read_text(encoding="utf-8"))
    payload["external_change"] = True
    _write(tags.path, payload)

    with pytest.raises(RuntimeError, match="changed while the duplicate merge was open"):
        service.apply(survivor.id, (donor.id,), resolutions={})
    assert json.loads(tags.path.read_text(encoding="utf-8"))["external_change"] is True


def test_merge_rejects_stale_canonical_relationships_without_writing(tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    tags.save()
    service = TagIdentityMergeService(tags, categories, characters)
    relationship_path = user / "relationships.json"
    payload = json.loads(relationship_path.read_text(encoding="utf-8"))
    payload["external_change"] = True
    _write(relationship_path, payload)

    with pytest.raises(RuntimeError, match="changed while the duplicate merge was open"):
        service.apply(survivor.id, (donor.id,), resolutions={})
    assert json.loads(relationship_path.read_text(encoding="utf-8"))[
        "external_change"
    ] is True


def test_merge_preserves_unrelated_preexisting_dangling_relationships(tmp_path):
    _defaults, _user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes")
    donor = tags.add_known_tag("duplicate", category="eyes")
    unrelated = tags.add_known_tag("legacy composite", category="other")
    unrelated.implies = ["blue_shirt", "striped_shirt", "blue_shirt"]
    tags.save()

    TagIdentityMergeService(tags, categories, characters).apply(
        survivor.id,
        (donor.id,),
        resolutions={},
    )

    restored = TagDatabase(tags.path)
    assert donor.id not in restored.tags
    assert restored.resolve_tag_id(donor.id) == survivor.id
    assert restored.tags[unrelated.id].implies == [
        "blue_shirt",
        "striped_shirt",
        "blue_shirt",
    ]


def test_merge_restores_every_file_when_atomic_write_fails(monkeypatch, tmp_path):
    _defaults, user, categories, tags, characters = _stores(tmp_path)
    survivor = tags.add_known_tag("canonical", category="eyes", seen_count=2)
    donor = tags.add_known_tag("duplicate", category="eyes", seen_count=3)
    tags.save()
    before = {
        path: path.read_bytes()
        for path in (
            tags.path,
            user / "relationships.json",
            categories.user_path,
            characters.series_path,
            characters.characters_path,
            characters.outfits_path,
        )
    }
    original_atomic_json = merge_module._atomic_json

    def fail_category_write(path, payload):
        if path == categories.user_path:
            raise OSError("synthetic category write failure")
        original_atomic_json(path, payload)

    monkeypatch.setattr(merge_module, "_atomic_json", fail_category_write)
    with pytest.raises(OSError, match="synthetic category write failure"):
        TagIdentityMergeService(tags, categories, characters).apply(
            survivor.id,
            (donor.id,),
            resolutions={},
        )

    assert {path: path.read_bytes() for path in before} == before
    manifests = tuple(
        (user / "backups" / "tag-identity-merge").glob("*/recovery.json")
    )
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text(encoding="utf-8"))["status"] == "restored"


def test_interrupted_merge_recovery_restores_relationship_store(tmp_path):
    _defaults, user, _categories, _tags, _characters = _stores(tmp_path)
    relationship_path = user / "relationships.json"
    original = relationship_path.read_bytes()
    backup = user / "backups" / "tag-identity-merge" / "pending"
    backup.mkdir(parents=True)
    (backup / "0_relationships.json").write_bytes(original)
    _write(backup / "recovery.json", {
        "status": "pending",
        "files": [{
            "target": str(relationship_path.resolve()),
            "backup": "0_relationships.json",
            "existed": True,
        }],
    })
    relationship_path.write_text('{"schema_version": 1, "relationships": [}\n')

    restored = TagIdentityMergeService.recover_interrupted(user)

    assert restored == [backup]
    assert relationship_path.read_bytes() == original
    assert json.loads((backup / "recovery.json").read_text(encoding="utf-8"))[
        "status"
    ] == "restored"


def test_identity_merge_recovery_refuses_pending_conversion_without_restore(tmp_path):
    _defaults, user, _categories, _tags, _characters = _stores(tmp_path)
    target = user / "tags.json"
    original = target.read_bytes()
    backup = user / "backups" / "tag-identity-merge" / "pending"
    backup.mkdir(parents=True)
    (backup / "0_tags.json").write_bytes(b"previous knowledge")
    manifest_path = backup / "recovery.json"
    _write(manifest_path, {
        "status": "pending",
        "files": [{
            "target": str(target.resolve()),
            "backup": "0_tags.json",
            "existed": True,
        }],
    })
    admission = RulePairAdmission(user.resolve())
    admission.pending_root.mkdir()
    (admission.pending_root / "unreviewed.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RuleConversionAdmissionError, match="recovery is pending"):
        TagIdentityMergeService.recover_interrupted(user)

    assert target.read_bytes() == original
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["status"] == "pending"


def test_interrupted_merge_recovery_rejects_unsafe_targets(tmp_path):
    _defaults, user, _categories, _tags, _characters = _stores(tmp_path)
    backup = user / "backups" / "tag-identity-merge" / "pending"
    _write(backup / "recovery.json", {
        "status": "pending",
        "files": [{
            "target": str((tmp_path / "outside.json").resolve()),
            "backup": "0_tags.json",
            "existed": True,
        }],
    })
    (backup / "0_tags.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="unsafe target"):
        TagIdentityMergeService.recover_interrupted(user)
