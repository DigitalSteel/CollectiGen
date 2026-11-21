from __future__ import annotations

import json
import time
import zipfile
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from core.knowledge_pack import (
    KnowledgePackContentFinding,
    KnowledgePackExportPlan,
    KnowledgePackImportPlan,
    KnowledgePackRecordDecision,
    KnowledgePackRemovalDecision,
    KnowledgePackRelationshipDecision,
    KnowledgePackRuleEffect,
    export_knowledge_pack,
    import_knowledge_pack,
    plan_knowledge_pack_export,
    plan_knowledge_pack_import,
    recover_interrupted_knowledge_pack_imports,
)
from core import CategoryRegistry, CategoryWorkspaceSession, MergeRule, TagDatabase, TagRecord
from core.automation_rule_conversion import RulePairAdmission,RuleConversionAdmissionError
from core.knowledge_promotion import KnowledgePromotionService
from core.knowledge_relationships import (
    ALLOWED_DIMENSION,
    ADVISORY_ASSOCIATION,
    ASSOCIATED_CHARACTER,
    CATEGORY_BASE,
    CHARACTER_SOURCE,
    ENTAILMENT,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    MODIFIER_ROLE,
    MODIFIER_VALUE,
    OTHER_APPEARANCE,
    SCOPED_CONSTRAINT,
    SPECIES_TRAIT,
    SPECIFICITY,
    VERSION_OF,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from core.modifier_composition import modifier_composition_relationship_id
from core.modifier_role_decisions import (
    RETAIN_MODIFIER_ROLE,
    modifier_role_relationship_id,
)
from core.allowed_dimension_policy import allowed_dimension_relationship_id
from core.category_base_relationships import category_base_relationship_id
from core.relationship_store import RelationshipStore, load_effective_relationship_registry
from core.tag_semantic_relationships import effective_tag_semantic_links
from core.removed_tag_pack import (
    parse_portable_removed_archives,
    prepare_removed_archive_import,
)
from core.consumer_policies import (
    EXACT_RELATIONSHIP,EXACT_TAG,SEARCH_ORGANIZATION,ConsumerPolicyRecord,
    consumer_policy_record_id,
)


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _portable_envelope_fingerprint(payload: dict) -> str:
    value = dict(payload)
    value.pop("fingerprint", None)
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def _relationship_payload(*relationships: KnowledgeRelationship) -> dict:
    return {
        "schema_version": 1,
        "relationships": [item.to_dict() for item in relationships],
    }


def _role(*, layer: str = "user", source: str = "reviewed") -> KnowledgeRelationship:
    return KnowledgeRelationship(
        modifier_role_relationship_id("large"),
        MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag", "large", "large"),
            RelationshipEndpoint("category", "modifier_size", "Sizes"),
        ),
        source=source,
        layer=layer,
        details=(("decision", RETAIN_MODIFIER_ROLE),),
        extras={"future_record": {"kept": True}},
    )


def _value(*, layer: str = "user", source: str = "reviewed") -> KnowledgeRelationship:
    return KnowledgeRelationship(
        modifier_composition_relationship_id("blue_hoodie", "modifier_color"),
        MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
            RelationshipEndpoint("tag", "blue", "blue"),
        ),
        source=source,
        layer=layer,
        details=(("modifier_dimension_id", "modifier_color"),),
    )


def _allowed(
    *, layer: str = "default", source: str = "shipped", disabled: bool = False
) -> KnowledgeRelationship:
    return KnowledgeRelationship(
        allowed_dimension_relationship_id("hoodie", "modifier_color"),
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
        source=source,
        layer=layer,
        disabled=disabled,
    )


def _scoped_allowed(*,layer: str="user",source: str="reviewed") -> KnowledgeRelationship:
    return KnowledgeRelationship(
        allowed_dimension_relationship_id("blue_hoodie","modifier_color"),
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag","blue_hoodie","blue hoodie"),
            RelationshipEndpoint("modifier_dimension","modifier_color","Color"),
            RelationshipEndpoint(
                "category","modifier_color","Colors",
                {"allowed_scope_role":"selection"},
            ),
            RelationshipEndpoint(
                "tag","blue","blue",
                {"allowed_scope_role":"exception","future_scope_hint":{"kept":True}},
            ),
        ),
        source=source,
        layer=layer,
        details=(("value_scope","only"),),
    )


def _removal_relationship(*, layer: str = "default", source: str = "shipped") -> KnowledgeRelationship:
    return KnowledgeRelationship(
        "entailment.blue_hoodie",
        ENTAILMENT,
        (
            RelationshipEndpoint("tag", "blue", "blue"),
            RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
        ),
        directed=True,
        source=source,
        layer=layer,
    )


def _all_non_modifier_relationships() -> tuple[KnowledgeRelationship, ...]:
    return (
        KnowledgeRelationship(
            "alias.azure",
            IDENTITY_ALIAS,
            (
                RelationshipEndpoint("alias_text", "azure", "azure"),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "specificity.blue_hoodie",
            SPECIFICITY,
            (
                RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
                RelationshipEndpoint("tag", "hoodie", "hoodie"),
            ),
            layer="user",
            source="reviewed",
            scope="same_object",
        ),
        KnowledgeRelationship(
            "entailment.blue_hoodie",
            ENTAILMENT,
            (
                RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "advisory.blue_hoodie",
            ADVISORY_ASSOCIATION,
            (
                RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
                RelationshipEndpoint("tag", "large", "large"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "category_base.other",
            CATEGORY_BASE,
            (
                RelationshipEndpoint("category", "other", "Other"),
                RelationshipEndpoint("tag", "hoodie", "hoodie"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "constraint.blue_large",
            SCOPED_CONSTRAINT,
            (
                RelationshipEndpoint("tag", "blue", "blue"),
                RelationshipEndpoint("tag", "large", "large"),
            ),
            directed=False,
            scope="same_object",
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "entity_tag.hero",
            ENTITY_TAG,
            (
                RelationshipEndpoint("character", "hero", "Hero"),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "character_source.hero",
            CHARACTER_SOURCE,
            (
                RelationshipEndpoint("character", "hero", "Hero"),
                RelationshipEndpoint("character_source", "source_main", "Main Work"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "associated_character.coat",
            ASSOCIATED_CHARACTER,
            (
                RelationshipEndpoint("outfit", "hero_coat", "Hero Coat"),
                RelationshipEndpoint("character", "hero", "Hero"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "other_appearance.hero",
            OTHER_APPEARANCE,
            (
                RelationshipEndpoint("character", "hero", "Hero"),
                RelationshipEndpoint("character_source", "source_other", "Other Work"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "version.hero_alt",
            VERSION_OF,
            (
                RelationshipEndpoint("character", "hero_alt", "Hero Alt"),
                RelationshipEndpoint("character", "hero", "Hero"),
            ),
            layer="user",
            source="reviewed",
        ),
        KnowledgeRelationship(
            "species.hero",
            SPECIES_TRAIT,
            (
                RelationshipEndpoint("character", "hero", "Hero"),
                RelationshipEndpoint("tag", "large", "large"),
            ),
            scope="same_character",
            layer="user",
            source="reviewed",
        ),
    )


def _root(root: Path) -> None:
    _write(
        root / "data" / "defaults" / "foundation_tags.json",
        {
            "schema_version": 5,
            "tags": [
                {"id": "large", "display": "large", "category": "modifier_size"},
                {"id": "blue_hoodie", "display": "blue hoodie", "category": "other"},
                {"id": "blue", "display": "blue", "category": "modifier_color"},
                {"id": "hoodie", "display": "hoodie", "category": "other"},
            ],
            "merge_rules": [],
        },
    )
    _write(
        root / "data" / "defaults" / "categories.json",
        {
            "schema_version": 4,
            "categories": [
                {"id": "modifier_size", "name": "Sizes"},
                {"id": "modifier_color", "name": "Colors"},
                {"id": "other", "name": "Other"},
            ],
        },
    )
    _write(
        root / "data" / "defaults" / "relationships.json",
        _relationship_payload(_allowed()),
    )
    _write(
        root / "data" / "user" / "tags.json",
        {"schema_version": 5, "tags": [], "merge_rules": []},
    )


def _removal_root(
    root: Path, *, related_note: str = "", relationship_detail: str = ""
) -> None:
    _root(root)
    defaults = root / "data" / "defaults"
    user = root / "data" / "user"
    tag_payload = json.loads((defaults / "foundation_tags.json").read_text(encoding="utf-8"))
    shipped = {
        item["id"]: TagRecord.from_dict(item)
        for item in tag_payload["tags"]
    }
    related = shipped["blue"]
    related.parent_id = "blue_hoodie"
    related.notes = related_note
    _write(
        user / "tags.json",
        {
            "schema_version": 7,
            "tags": [shipped["blue_hoodie"].to_dict(), related.to_dict()],
            "merge_rules": [],
            "removed_tag_ids": [],
            "removed_tag_archives": [],
            "merged_tag_ids": {},
        },
    )
    categories = json.loads((defaults / "categories.json").read_text(encoding="utf-8"))
    other = next(item for item in categories["categories"] if item["id"] == "other")
    other["base_tag_id"] = "blue_hoodie"
    other["base_tag_policy"] = "own"
    _write(defaults / "categories.json", categories)
    relationship = _removal_relationship()
    if relationship_detail:
        relationship = replace(
            relationship,
            details=(("destination_policy", relationship_detail),),
        )
    _write(
        defaults / "relationships.json",
        _relationship_payload(relationship),
    )


def _remove_blue_hoodie(root: Path) -> str:
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    categories = CategoryRegistry(
        root / "data" / "defaults" / "categories.json",
        root / "data" / "user" / "categories.json",
    )
    session = CategoryWorkspaceSession(tags, categories)
    session.remove_tags(("blue_hoodie",), reason="Portable lifecycle fixture")
    session.save()
    return next(iter(tags.active_removed_archives())).id


def test_modifier_relationship_patch_exports_previews_and_applies_together(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    disabled = replace(_allowed(), layer="user", source="reviewed", disabled=True)
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(_role(), _value(), disabled),
    )

    pack = export_knowledge_pack(source, source / "modifier-pack.zip")
    with zipfile.ZipFile(pack) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        relationships = json.loads(archive.read("data/user/relationships.json"))
    assert manifest["schema_version"] == 8
    assert manifest["content_rating_boundary"] == "explicit"
    assert manifest["content_rating_review"]["method"] == "conservative_explicit"
    assert len(relationships["base_fingerprints"]) == 3
    assert relationships["relationships"][0].get("layer") == "user"

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    assert {item.kind for item in plan.relationship_decisions} == {
        MODIFIER_ROLE,
        MODIFIER_VALUE,
        ALLOWED_DIMENSION,
    }
    assert {item.outcome for item in plan.relationship_decisions} == {
        "add",
        "disable_default",
    }

    result = import_knowledge_pack(destination, pack, plan=plan)
    assert result["relationships"] == {
        "added": 2,
        "overridden": 0,
        "disabled_defaults": 1,
        "already_present": 0,
        "conflicts": 0,
    }
    store = RelationshipStore(destination / "data" / "user" / "relationships.json")
    assert set(store.relationships) == {
        _role().id,
        _value().id,
        disabled.id,
    }
    assert store.relationships[_role().id].extras["future_record"] == {"kept": True}
    recovery = Path(result["backup"]["path"]) / "recovery.json"
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"] == "complete"


def test_category_base_pack_adapter_preserves_compatibility_and_retires_live_projection(
    tmp_path,
):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    _root(source); _root(destination)
    category={"id":"custom_group","name":"Custom group"}
    _write(
        source/"data"/"user"/"categories.json",
        {
            "schema_version":CategoryRegistry.SCHEMA_VERSION,
            "categories":[category],"disabled_default_ids":[],
        },
    )
    relationship=KnowledgeRelationship(
        category_base_relationship_id("custom_group"),CATEGORY_BASE,
        (
            RelationshipEndpoint("category","custom_group","Custom group"),
            RelationshipEndpoint("tag","blue","blue"),
        ),
        directed=True,scope="organization",reviewed=True,
        source="reviewed",layer="user",
        details=(("policy","own"),("member_scope","descendants")),
    )
    _write(
        source/"data"/"user"/"relationships.json",
        _relationship_payload(relationship),
    )

    pack=export_knowledge_pack(source,source/"category-base.zip")
    with zipfile.ZipFile(pack) as archive:
        portable=json.loads(archive.read("data/user/categories.json"))
    exported=portable["categories"][0]
    assert exported["base_tag_id"]=="blue"
    assert exported["base_tag_policy"]=="own"

    plan=plan_knowledge_pack_import(destination,pack)
    assert plan.can_apply
    result=import_knowledge_pack(destination,pack,plan=plan)
    stored=json.loads(
        (destination/"data"/"user"/"categories.json").read_text(
            encoding="utf-8",
        )
    )
    imported=next(
        item for item in stored["categories"] if item["id"]=="custom_group"
    )
    assert stored["schema_version"]==CategoryRegistry.SCHEMA_VERSION
    assert "base_tag_id" not in imported
    assert "base_tag_policy" not in imported
    categories=CategoryRegistry(
        destination/"data"/"defaults"/"categories.json",
        destination/"data"/"user"/"categories.json",
    )
    relationships=load_effective_relationship_registry(
        default_path=destination/"data"/"defaults"/"relationships.json",
        user_path=destination/"data"/"user"/"relationships.json",
    )
    categories.configure_category_base_authority(
        relationships.relationships,
    )
    direct_base=categories.direct_category_base("custom_group")
    assert direct_base.policy=="own" and direct_base.base_tag_id=="blue"
    assert direct_base.member_scope=="descendants" and direct_base.scope_reviewed


def test_category_base_pack_adapter_deduplicates_after_projection(tmp_path):
    root=tmp_path/"source"
    _root(root)
    defaults_path=root/"data"/"defaults"/"categories.json"
    defaults=json.loads(defaults_path.read_text(encoding="utf-8"))
    other=next(item for item in defaults["categories"] if item["id"]=="other")
    other["base_tag_id"]="blue"
    other["base_tag_policy"]="own"
    _write(defaults_path,defaults)
    relationship=KnowledgeRelationship(
        category_base_relationship_id("other"),CATEGORY_BASE,
        (
            RelationshipEndpoint("category","other","Other"),
            RelationshipEndpoint("tag","blue","blue"),
        ),
        directed=True,scope="organization",reviewed=True,
        source="reviewed",layer="default",details=(("policy","own"),),
    )
    _write(
        root/"data"/"defaults"/"relationships.json",
        _relationship_payload(_allowed(),relationship),
    )
    _write(
        root/"data"/"user"/"categories.json",
        {
            "schema_version":CategoryRegistry.SCHEMA_VERSION,
            "categories":[{"id":"other","name":"Other"}],
            "disabled_default_ids":[],
        },
    )

    pack=export_knowledge_pack(root,root/"deduplicated-category-base.zip")
    with zipfile.ZipFile(pack) as archive:
        assert "data/user/categories.json" not in archive.namelist()


def test_scoped_allowed_values_round_trip_through_knowledge_pack(tmp_path):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    _root(source); _root(destination)
    relationship=_scoped_allowed()
    _write(
        source/"data"/"user"/"relationships.json",
        _relationship_payload(relationship),
    )

    pack=export_knowledge_pack(source,source/"scoped-allowed.zip")
    plan=plan_knowledge_pack_import(destination,pack)
    assert plan.can_apply
    assert [(item.kind,item.outcome) for item in plan.relationship_decisions]==[
        (ALLOWED_DIMENSION,"add"),
    ]
    import_knowledge_pack(destination,pack,plan=plan)
    stored=RelationshipStore(
        destination/"data"/"user"/"relationships.json"
    ).relationships[relationship.id]
    assert [(endpoint.kind,endpoint.id) for endpoint in stored.endpoints]==[
        ("tag","blue_hoodie"),
        ("modifier_dimension","modifier_color"),
        ("category","modifier_color"),
        ("tag","blue"),
    ]
    assert [
        endpoint.extras.get("allowed_scope_role")
        for endpoint in stored.endpoints[2:]
    ]==["selection","exception"]
    assert stored.endpoints[3].extras["future_scope_hint"]=={"kept":True}
    assert dict(stored.details)["value_scope"]=="only"


def test_current_schema_carries_every_canonical_relationship_kind(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    for root in (source,):
        _write(
            root / "data" / "user" / "series.json",
            {
                "schema_version": 1,
                "series": [
                    {"id": "source_main", "name": "Main Work", "aliases": []},
                    {"id": "source_other", "name": "Other Work", "aliases": []},
                ],
            },
        )
        _write(
            root / "data" / "user" / "characters.json",
            {
                "schema_version": 1,
                "characters": [
                    {"id": "hero", "name": "Hero", "series_id": "source_main"},
                    {"id": "hero_alt", "name": "Hero Alt", "series_id": "source_main"},
                ],
            },
        )
        _write(
            root / "data" / "user" / "outfits.json",
            {
                "schema_version": 1,
                "outfits": [
                    {
                        "id": "hero_coat",
                        "name": "Hero Coat",
                        "series_id": "source_main",
                        "character_ids": ["hero"],
                    }
                ],
            },
        )
    relationships = _all_non_modifier_relationships()
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(*relationships),
    )

    pack = export_knowledge_pack(source, source / "all-relationships.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert plan.can_apply
    assert {item.kind for item in plan.relationship_decisions} == {
        IDENTITY_ALIAS,
        SPECIFICITY,
        ENTAILMENT,
        ADVISORY_ASSOCIATION,
        CATEGORY_BASE,
        SCOPED_CONSTRAINT,
        ENTITY_TAG,
        CHARACTER_SOURCE,
        ASSOCIATED_CHARACTER,
        OTHER_APPEARANCE,
        VERSION_OF,
        SPECIES_TRAIT,
    }
    result = import_knowledge_pack(destination, pack, plan=plan)
    assert result["relationships"]["added"] == len(relationships)
    stored = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    )
    assert set(stored.relationships) == {item.id for item in relationships}
    assert (
        destination / "data" / "user" / "characters.json"
    ).is_file()
    assert (
        destination / "data" / "user" / "outfits.json"
    ).is_file()
    repeated = plan_knowledge_pack_import(destination, pack)
    assert repeated.can_apply
    assert {item.outcome for item in repeated.relationship_decisions} == {
        "already_present"
    }


def test_export_fails_closed_for_a_future_relationship_without_adapter_decision(
    tmp_path,
):
    root = tmp_path / "source"
    _root(root)
    future = KnowledgeRelationship(
        "future.blue",
        "future_relationship",
        (
            RelationshipEndpoint("tag", "blue", "blue"),
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
        ),
        layer="user",
        source="future_plugin",
    )
    _write(
        root / "data" / "user" / "relationships.json",
        _relationship_payload(future),
    )

    with pytest.raises(ValueError, match="explicit registry and authority-matrix"):
        export_knowledge_pack(root, root / "future.zip")


def test_older_relationship_patch_schema_cannot_claim_new_relationship_kinds(tmp_path):
    root = tmp_path / "app"
    _root(root)
    relationship = next(
        item
        for item in _all_non_modifier_relationships()
        if item.kind == ENTAILMENT
    )
    payload = _relationship_payload(relationship)
    payload["base_fingerprints"] = {relationship.id: "missing"}
    pack = tmp_path / "schema-six-entailment.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "tagmanager_knowledge_pack",
                    "schema_version": 6,
                    "scope": "user_layer_patch",
                    "content_rating_boundary": "explicit",
                }
            ),
        )
        archive.writestr("data/user/relationships.json", json.dumps(payload))

    plan = plan_knowledge_pack_import(root, pack)

    assert not plan.can_apply
    assert plan.relationship_decisions[0].outcome == "hold"
    assert "schema 6" in plan.relationship_decisions[0].reason


def test_alias_relationship_collision_holds_the_whole_pack(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    relationship = next(
        item
        for item in _all_non_modifier_relationships()
        if item.kind == IDENTITY_ALIAS
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )
    _write(
        destination / "data" / "user" / "tags.json",
        {
            "schema_version": 7,
            "tags": [{"id": "azure_owner", "display": "azure", "category": "other"}],
            "merge_rules": [],
        },
    )

    pack = export_knowledge_pack(source, source / "alias-collision.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert not plan.can_apply
    assert plan.relationship_decisions[0].outcome == "hold"
    assert "already owned" in plan.relationship_decisions[0].reason


def test_exact_local_relationship_semantics_deduplicate_across_stable_ids(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    relationship = next(
        item
        for item in _all_non_modifier_relationships()
        if item.kind == SPECIFICITY
    )
    local = replace(relationship, id="local.specificity")
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )
    policy=ConsumerPolicyRecord(
        consumer_policy_record_id(
            EXACT_RELATIONSHIP,relationship.id,SEARCH_ORGANIZATION,
        ),
        EXACT_RELATIONSHIP,relationship.id,SEARCH_ORGANIZATION,
        "discover_related","Reviewed exact relationship search use.",
        layer="user",reviewed=True,
    )
    _write(
        source/"data"/"user"/"consumer_policies.json",
        {"schema_version":1,"layer":"user","policies":[policy.to_dict()]},
    )
    _write(
        destination / "data" / "user" / "relationships.json",
        _relationship_payload(local),
    )

    pack = export_knowledge_pack(source, source / "semantic-dedup.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert plan.can_apply
    assert plan.relationship_decisions[0].outcome == "already_present"
    assert "local stable ID" in plan.relationship_decisions[0].reason
    policy_decision=next(
        item for item in plan.record_decisions if item.kind=="consumer_policy"
    )
    assert policy_decision.stable_id==consumer_policy_record_id(
        EXACT_RELATIONSHIP,local.id,SEARCH_ORGANIZATION,
    )
    assert policy_decision.outcome=="add"

    result=import_knowledge_pack(destination,pack,plan=plan)
    imported_policy=json.loads(
        (destination/"data"/"user"/"consumer_policies.json").read_text(encoding="utf-8")
    )["policies"][0]
    assert imported_policy["selector"]["id"]==local.id
    assert result["relationships"]["already_present"] == 1
    assert set(
        RelationshipStore(
            destination / "data" / "user" / "relationships.json"
        ).relationships
    ) == {local.id}


def test_semantic_pack_materializes_compatibility_but_retires_live_projection(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    custom = TagRecord("custom_semantic", "custom semantic", category="other")
    implied = TagRecord("implied_semantic", "implied semantic", category="other")
    _write(
        source / "data" / "user" / "tags.json",
        {
            "schema_version": TagDatabase.SCHEMA_VERSION,
            "tags": [
                custom.to_dict(
                    include_parent_projection=False,
                    include_implies_projection=False,
                ),
                implied.to_dict(),
            ],
            "merge_rules": [],
        },
    )
    parent_relationship = KnowledgeRelationship(
        "specificity.custom_semantic",
        SPECIFICITY,
        (
            RelationshipEndpoint("tag", custom.id, custom.display),
            RelationshipEndpoint("tag", "hoodie", "hoodie"),
        ),
        directed=True,
        reviewed=True,
        source="reviewed",
        layer="user",
    )
    implication_relationship = KnowledgeRelationship(
        "entailment.custom_semantic",
        ENTAILMENT,
        (
            RelationshipEndpoint("tag", custom.id, custom.display),
            RelationshipEndpoint("tag", implied.id, implied.display),
        ),
        directed=True,
        reviewed=True,
        source="reviewed",
        layer="user",
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(parent_relationship, implication_relationship),
    )

    pack = export_knowledge_pack(source, source / "semantic-storage.zip")
    with zipfile.ZipFile(pack) as archive:
        exported = json.loads(archive.read("data/user/tags.json"))
    exported_custom = next(
        item for item in exported["tags"] if item["id"] == custom.id
    )
    assert exported_custom["relations"]["parent"] == "hoodie"
    assert exported_custom["relations"]["implies"] == [implied.id]

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    import_knowledge_pack(destination, pack, plan=plan)
    stored = json.loads(
        (destination / "data" / "user" / "tags.json").read_text(encoding="utf-8")
    )
    stored_custom = next(item for item in stored["tags"] if item["id"] == custom.id)
    assert stored["schema_version"] == TagDatabase.SCHEMA_VERSION
    assert "parent" not in stored_custom["relations"]
    assert "implies" not in stored_custom["relations"]
    imported = TagDatabase(destination / "data" / "user" / "tags.json")
    imported_relationships = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    )
    effective = effective_tag_semantic_links(
        imported.tags[custom.id], imported_relationships.relationships.values(),
    )
    assert effective.parent_id == "hoodie"
    assert effective.implies == (implied.id,)


def test_constraint_pack_materializes_old_reader_view_but_retires_live_projection(
    tmp_path,
):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    dull = TagRecord("custom_dull", "custom dull", category="other")
    glossy = TagRecord("custom_glossy", "custom glossy", category="other")
    future = TagRecord("future_finish", "future finish", category="other")
    dull.conflicts = [glossy.id, future.id]
    glossy.conflicts = [dull.id]
    _write(
        source / "data" / "user" / "tags.json",
        {
            "schema_version": TagDatabase.SCHEMA_VERSION,
            "tags": [dull.to_dict(), glossy.to_dict(), future.to_dict()],
            "merge_rules": [],
        },
    )
    constraint = KnowledgeRelationship(
        "constraint.custom_finish",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", dull.id, dull.display),
            RelationshipEndpoint("tag", glossy.id, glossy.display),
        ),
        directed=False,
        scope="same_object",
        reviewed=True,
        source="reviewed",
        layer="user",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(constraint),
    )

    pack = export_knowledge_pack(source, source / "constraint-storage.zip")
    with zipfile.ZipFile(pack) as archive:
        exported = json.loads(archive.read("data/user/tags.json"))
    exported_by_id = {item["id"]: item for item in exported["tags"]}
    assert exported_by_id[dull.id]["relations"]["conflicts"] == [
        future.id, glossy.id,
    ]
    assert exported_by_id[glossy.id]["relations"]["conflicts"] == [dull.id]

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    import_knowledge_pack(destination, pack, plan=plan)
    stored = json.loads(
        (destination / "data" / "user" / "tags.json").read_text(encoding="utf-8")
    )
    stored_by_id = {item["id"]: item for item in stored["tags"]}
    assert stored["schema_version"] == TagDatabase.SCHEMA_VERSION
    assert stored_by_id[dull.id]["relations"]["conflicts"] == [future.id]
    assert "conflicts" not in stored_by_id[glossy.id]["relations"]


def test_reusable_modifier_pack_materializes_compatibility_but_retires_live_projection(
    tmp_path,
):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    colored_hoodie = TagRecord(
        "custom_colored_hoodie",
        "custom colored hoodie",
        category="other",
        attributes=["future_finish:matte"],
    )
    hoodie = TagRecord(
        "custom_policy_hoodie", "custom policy hoodie", category="other"
    )
    future_value = TagRecord(
        "future_finish:matte", "future finish matte", category="other"
    )
    value_relationship = KnowledgeRelationship(
        modifier_composition_relationship_id(
            colored_hoodie.id, "modifier_color"
        ),
        MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag", colored_hoodie.id, colored_hoodie.display),
            RelationshipEndpoint("tag", "blue", "blue"),
        ),
        source="reviewed",
        layer="user",
        details=(("modifier_dimension_id", "modifier_color"),),
    )
    allowed_relationship = KnowledgeRelationship(
        allowed_dimension_relationship_id(hoodie.id, "modifier_color"),
        ALLOWED_DIMENSION,
        (
            RelationshipEndpoint("tag", hoodie.id, hoodie.display),
            RelationshipEndpoint("modifier_dimension", "modifier_color", "Color"),
        ),
        source="reviewed",
        layer="user",
        details=(
            ("review_source", "portable_test"),
            ("modifier_tag_id", ""),
            ("reviewed_at", "2026-08-19T12:00:00+00:00"),
            ("operation", "manual_policy_edit"),
        ),
    )
    _write(
        source / "data" / "user" / "tags.json",
        {
            "schema_version": TagDatabase.SCHEMA_VERSION,
            "tags": [
                colored_hoodie.to_dict(),
                hoodie.to_dict(
                    include_allowed_modifier_groups_projection=False,
                ),
                future_value.to_dict(),
            ],
            "merge_rules": [],
        },
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(value_relationship, allowed_relationship),
    )

    pack = export_knowledge_pack(source, source / "reusable-modifier-storage.zip")
    with zipfile.ZipFile(pack) as archive:
        exported = json.loads(archive.read("data/user/tags.json"))
    exported_by_id = {item["id"]: item for item in exported["tags"]}
    assert exported_by_id[colored_hoodie.id]["relations"]["attributes"] == [
        "blue",
        "future_finish:matte",
    ]
    assert exported_by_id[hoodie.id]["relations"][
        "allowed_modifier_groups"
    ] == ["modifier_color"]
    assert exported_by_id[hoodie.id]["relations"][
        "allowed_modifier_groups_provenance"
    ] == {
        "source": "portable_test",
        "modifier_tag_id": "",
        "reviewed_at": "2026-08-19T12:00:00+00:00",
        "operation": "manual_policy_edit",
        "authority": "relationships.json",
    }

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply, (
        plan.issues,
        [(item.stable_id, item.outcome, item.reason) for item in plan.record_decisions],
        [
            (item.stable_id, item.outcome, item.reason)
            for item in plan.relationship_decisions
        ],
    )
    import_knowledge_pack(destination, pack, plan=plan)
    stored = json.loads(
        (destination / "data" / "user" / "tags.json").read_text(encoding="utf-8")
    )
    stored_by_id = {item["id"]: item for item in stored["tags"]}
    assert stored["schema_version"] == TagDatabase.SCHEMA_VERSION
    assert stored_by_id[colored_hoodie.id]["relations"]["attributes"] == [
        "future_finish:matte"
    ]
    assert "modifier_value_provenance" not in stored_by_id[
        colored_hoodie.id
    ]["relations"]
    assert "allowed_modifier_groups" not in stored_by_id[hoodie.id]["relations"]
    assert "allowed_modifier_groups_provenance" not in stored_by_id[
        hoodie.id
    ]["relations"]
    imported_relationships = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    ).relationships
    assert value_relationship.id in imported_relationships
    assert allowed_relationship.id in imported_relationships


def test_pack_uses_one_combined_historical_tag_relationship_view(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    composed = TagRecord(
        "custom_complete",
        "custom complete",
        category="other",
        attributes=["future_finish:matte"],
    )
    composed.conflicts = ["future_conflict"]
    future_value = TagRecord(
        "future_finish:matte", "future finish matte", category="other"
    )
    future_conflict = TagRecord(
        "future_conflict", "future conflict", category="other"
    )
    _write(
        source / "data" / "user" / "tags.json",
        {
            "schema_version": TagDatabase.SCHEMA_VERSION,
            "tags": [
                composed.to_dict(
                    include_parent_projection=False,
                    include_implies_projection=False,
                    include_allowed_modifier_groups_projection=False,
                ),
                future_value.to_dict(),
                future_conflict.to_dict(),
            ],
            "merge_rules": [],
        },
    )
    relationships = (
        KnowledgeRelationship(
            "specificity.custom_complete",
            SPECIFICITY,
            (
                RelationshipEndpoint("tag", composed.id, composed.display),
                RelationshipEndpoint("tag", "hoodie", "hoodie"),
            ),
            directed=True,
            source="reviewed",
            layer="user",
        ),
        KnowledgeRelationship(
            "entailment.custom_complete",
            ENTAILMENT,
            (
                RelationshipEndpoint("tag", composed.id, composed.display),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            directed=True,
            source="reviewed",
            layer="user",
        ),
        KnowledgeRelationship(
            modifier_composition_relationship_id(
                composed.id, "modifier_color"
            ),
            MODIFIER_VALUE,
            (
                RelationshipEndpoint("tag", composed.id, composed.display),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            source="reviewed",
            layer="user",
            details=(("modifier_dimension_id", "modifier_color"),),
        ),
        KnowledgeRelationship(
            allowed_dimension_relationship_id(composed.id, "modifier_color"),
            ALLOWED_DIMENSION,
            (
                RelationshipEndpoint("tag", composed.id, composed.display),
                RelationshipEndpoint(
                    "modifier_dimension", "modifier_color", "Color"
                ),
            ),
            source="reviewed",
            layer="user",
            details=(
                ("review_source", "combined_historical_fixture"),
                ("modifier_tag_id", ""),
                ("reviewed_at", "2026-08-19T16:00:00+00:00"),
                ("operation", "manual_policy_edit"),
            ),
        ),
        KnowledgeRelationship(
            "constraint.custom_complete",
            SCOPED_CONSTRAINT,
            (
                RelationshipEndpoint("tag", composed.id, composed.display),
                RelationshipEndpoint("tag", "large", "large"),
            ),
            directed=False,
            scope="same_object",
            source="reviewed",
            layer="user",
            details=(("compatibility_projection", "tag.relations.conflicts"),),
        ),
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(*relationships),
    )

    pack = export_knowledge_pack(source, source / "combined-history.zip")
    with zipfile.ZipFile(pack) as archive:
        exported = json.loads(archive.read("data/user/tags.json"))
    portable = next(
        item for item in exported["tags"] if item["id"] == composed.id
    )
    assert portable["relations"] == {
        "parent": "hoodie",
        "attributes": ["blue", "future_finish:matte"],
        "implies": ["blue"],
        "allowed_modifier_groups": ["modifier_color"],
        "allowed_modifier_groups_provenance": {
            "source": "combined_historical_fixture",
            "modifier_tag_id": "",
            "reviewed_at": "2026-08-19T16:00:00+00:00",
            "operation": "manual_policy_edit",
            "authority": "relationships.json",
        },
        "conflicts": ["future_conflict", "large"],
    }

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    import_knowledge_pack(destination, pack, plan=plan)
    stored = json.loads(
        (destination / "data" / "user" / "tags.json").read_text(
            encoding="utf-8"
        )
    )
    live = next(item for item in stored["tags"] if item["id"] == composed.id)
    assert live["relations"] == {
        "attributes": ["future_finish:matte"],
        "conflicts": ["future_conflict"],
    }
    imported_relationships = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    ).relationships
    assert set(imported_relationships) == {item.id for item in relationships}


def test_base_matched_override_and_exact_reimport_are_explained(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    shipped = replace(
        next(
            item
            for item in _all_non_modifier_relationships()
            if item.kind == SPECIFICITY
        ),
        layer="default",
        source="shipped",
    )
    for root in (source, destination):
        _write(
            root / "data" / "defaults" / "relationships.json",
            _relationship_payload(shipped, _allowed()),
        )
    reviewed = replace(shipped, layer="user", source="reviewed_override")
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(reviewed),
    )
    pack = export_knowledge_pack(source, source / "override-pack.zip")

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    assert plan.relationship_decisions[0].outcome == "override"
    result = import_knowledge_pack(destination, pack, plan=plan)
    assert result["relationships"]["overridden"] == 1

    repeated = plan_knowledge_pack_import(destination, pack)
    assert repeated.can_apply
    assert repeated.relationship_decisions[0].outcome == "already_present"
    unchanged = import_knowledge_pack(destination, pack, plan=repeated)
    assert unchanged["relationships"]["already_present"] == 1
    assert unchanged["backup"]["path"] == ""


def test_removed_vocabulary_archive_transfers_and_restores_exact_semantics(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source, related_note="Source-only note")
    _removal_root(
        destination,
        related_note="Destination note stays local",
        relationship_detail="keep",
    )
    archive_id = _remove_blue_hoodie(source)

    pack = export_knowledge_pack(source, source / "removed-vocabulary.zip")
    with zipfile.ZipFile(pack) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        tags_patch = json.loads(archive.read("data/user/tags.json"))
    assert manifest["schema_version"] == 8
    assert len(tags_patch["removed_tag_archives"]) == 1
    assert tags_patch["removed_tag_archives"][0]["fingerprint"]

    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    assert plan.summary_dict()["removed_tag_archives"] == 1
    assert plan.removal_decisions == (
        KnowledgePackRemovalDecision(
            archive_id,
            "blue hoodie",
            ("blue_hoodie",),
            "add",
            "Add this complete removed-vocabulary recovery batch.",
        ),
    )

    result = import_knowledge_pack(destination, pack, plan=plan)
    assert result["removed_vocabulary"]["added"] == 1
    imported_tags = TagDatabase(destination / "data" / "user" / "tags.json")
    imported_categories = CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    )
    imported_relationships = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    )
    assert "blue_hoodie" in imported_tags.removed_tag_ids
    assert imported_tags.tags["blue"].parent_id is None
    assert imported_tags.tags["blue"].notes == "Destination note stays local"
    assert imported_categories.get("other").base_tag_id == ""
    assert imported_relationships.relationships[_removal_relationship().id].disabled
    assert dict(
        imported_relationships.relationships[_removal_relationship().id].details
    )["destination_policy"] == "keep"
    repacked = export_knowledge_pack(destination, destination / "repacked-removal.zip")
    with zipfile.ZipFile(repacked) as archive:
        repacked_tags = json.loads(archive.read("data/user/tags.json"))
    assert (
        repacked_tags["removed_tag_archives"][0]["fingerprint"]
        == tags_patch["removed_tag_archives"][0]["fingerprint"]
    )

    restoration = CategoryWorkspaceSession(imported_tags, imported_categories)
    restoration.restore_tags(("blue_hoodie",), source="portable_pack_test")
    restoration.save()

    restored_tags = TagDatabase(destination / "data" / "user" / "tags.json")
    restored_categories = CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    )
    restored_relationships = load_effective_relationship_registry(
        default_path=destination / "data" / "defaults" / "relationships.json",
        user_path=destination / "data" / "user" / "relationships.json",
    )
    assert restored_tags.tags["blue_hoodie"].display == "blue hoodie"
    assert restored_tags.tags["blue"].parent_id == "blue_hoodie"
    assert restored_tags.tags["blue"].notes == "Destination note stays local"
    assert restored_categories.get("other").base_tag_id == "blue_hoodie"
    restored_relationship = next(
        item for item in restored_relationships.relationships
        if item.id == _removal_relationship().id
    )
    assert not restored_relationship.disabled
    assert dict(restored_relationship.details)["destination_policy"] == "keep"
    assert not restored_tags.removed_tag_archives[archive_id].active


def test_current_default_removal_restores_destination_shipped_revision(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    _remove_blue_hoodie(source)
    defaults_path = destination / "data" / "defaults" / "foundation_tags.json"
    defaults_payload = json.loads(defaults_path.read_text(encoding="utf-8"))
    changed = next(item for item in defaults_payload["tags"] if item["id"] == "blue_hoodie")
    changed["display"] = "modern blue hoodie"
    changed["aliases"] = ["blue hoodie"]
    _write(defaults_path, defaults_payload)
    user_path = destination / "data" / "user" / "tags.json"
    user_payload = json.loads(user_path.read_text(encoding="utf-8"))
    user_payload["tags"] = [
        TagRecord.from_dict(changed).to_dict()
        if item["id"] == "blue_hoodie" else item
        for item in user_payload["tags"]
    ]
    _write(user_path, user_payload)

    pack = export_knowledge_pack(source, source / "current-default.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    assert plan.can_apply
    import_knowledge_pack(destination, pack, plan=plan)
    tags = TagDatabase(user_path)
    categories = CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    )
    restoration = CategoryWorkspaceSession(tags, categories)
    restoration.restore_tags(("blue_hoodie",))
    restoration.save()

    assert TagDatabase(user_path).tags["blue_hoodie"].display == "modern blue hoodie"


def test_removed_vocabulary_dependencies_follow_exact_identity_remaps(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    source_tags = TagDatabase(source / "data" / "user" / "tags.json")
    source_related = TagRecord(
        "source_related", "shared related", category="other", parent_id="blue_hoodie"
    )
    source_tags.tags[source_related.id] = source_related
    source_tags.tags["custom_removed"] = TagRecord(
        "custom_removed",
        "custom removed",
        category="other",
        attributes=["source_related", "future_finish:matte"],
    )
    source_tags._rebuild_lookup()
    source_tags.save()
    remapped_relationship = KnowledgeRelationship(
        "entailment.remapped-removal",
        ENTAILMENT,
        (
            RelationshipEndpoint("tag", "source_related", "shared related"),
            RelationshipEndpoint("tag", "blue_hoodie", "blue hoodie"),
            RelationshipEndpoint("tag", "blue", "blue"),
        ),
        directed=True,
        source="reviewed",
        layer="user",
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(remapped_relationship),
    )
    destination_tags = TagDatabase(destination / "data" / "user" / "tags.json")
    destination_related = TagRecord(
        "destination_related",
        "shared related",
        category="other",
        parent_id="blue_hoodie",
    )
    destination_tags.tags[destination_related.id] = destination_related
    destination_tags._rebuild_lookup()
    destination_tags.save()
    _write(
        source / "data" / "user" / "categories.json",
        {
            "schema_version": 5,
            "categories": [
                {
                    "id": "source_group",
                    "name": "Shared group",
                    "base_tag_id": "blue_hoodie",
                    "base_tag_policy": "own",
                }
            ],
        },
    )
    _write(
        destination / "data" / "user" / "categories.json",
        {
            "schema_version": 5,
            "categories": [
                {
                    "id": "destination_group",
                    "name": "Shared group",
                    "base_tag_id": "blue_hoodie",
                    "base_tag_policy": "own",
                }
            ],
        },
    )
    source_categories = CategoryRegistry(
        source / "data" / "defaults" / "categories.json",
        source / "data" / "user" / "categories.json",
    )
    removal = CategoryWorkspaceSession(source_tags, source_categories)
    removal.remove_tags(
        ("blue_hoodie", "custom_removed"), reason="Portable lifecycle fixture"
    )
    removal.save()

    pack = export_knowledge_pack(source, source / "remapped-removal.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert plan.can_apply
    assert ("source_related", "destination_related") in plan.removal_tag_remap
    assert ("source_group", "destination_group") in plan.removal_category_remap
    import_knowledge_pack(destination, pack, plan=plan)
    imported = TagDatabase(destination / "data" / "user" / "tags.json")
    assert "source_related" not in imported.tags
    assert imported.tags["destination_related"].parent_id is None
    imported_relationship = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    ).relationships[remapped_relationship.id]
    assert [item.id for item in imported_relationship.endpoints] == [
        "destination_related",
        "blue",
    ]
    assert imported_relationship.extras["tag_removal"]["previous_endpoints"][0][
        "id"
    ] == "destination_related"
    imported_categories = CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    )
    assert imported_categories.get("destination_group").base_tag_id == ""
    assert imported_categories.get("source_group") is None

    categories = CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    )
    restoration = CategoryWorkspaceSession(imported, categories)
    restoration.restore_tags(("blue_hoodie", "custom_removed"))
    restoration.save()
    restored = TagDatabase(destination / "data" / "user" / "tags.json")
    assert restored.tags["destination_related"].parent_id == "blue_hoodie"
    assert restored.tags["custom_removed"].attributes == [
        "destination_related",
        "future_finish:matte",
    ]
    restored_relationship = RelationshipStore(
        destination / "data" / "user" / "relationships.json"
    ).relationships[remapped_relationship.id]
    assert [item.id for item in restored_relationship.endpoints] == [
        "destination_related",
        "blue_hoodie",
        "blue",
    ]
    assert CategoryRegistry(
        destination / "data" / "defaults" / "categories.json",
        destination / "data" / "user" / "categories.json",
    ).get("destination_group").base_tag_id == "blue_hoodie"


def test_removed_vocabulary_ambiguous_dependency_remap_is_a_hold(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    source_tags = TagDatabase(source / "data" / "user" / "tags.json")
    source_tags.tags["source_related"] = TagRecord(
        "source_related", "ambiguous related", category="other", parent_id="blue_hoodie"
    )
    source_tags._rebuild_lookup()
    source_tags.save()
    destination_tags = TagDatabase(destination / "data" / "user" / "tags.json")
    for stable_id in ("first_local", "second_local"):
        destination_tags.tags[stable_id] = TagRecord(
            stable_id, "ambiguous related", category="other", parent_id="blue_hoodie"
        )
    destination_tags._rebuild_lookup()
    destination_tags.save()
    _remove_blue_hoodie(source)
    pack = export_knowledge_pack(source, source / "ambiguous-removal.zip")

    plan = plan_knowledge_pack_import(destination, pack)

    assert not plan.can_apply
    assert plan.removal_decisions[0].outcome == "hold"
    assert "matches multiple local identities" in plan.removal_decisions[0].reason


@pytest.mark.parametrize(
    "failure",
    ["identity_collision", "lifecycle_drift", "relationship_drift", "archive_id_reuse"],
)
def test_removed_vocabulary_preview_holds_destination_conflicts(tmp_path, failure):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    source_archive_id = _remove_blue_hoodie(source)
    destination_tags = TagDatabase(destination / "data" / "user" / "tags.json")
    if failure == "identity_collision":
        collision = TagRecord("local_collision", "local collision", category="other")
        collision.aliases = ["blue hoodie"]
        destination_tags.tags[collision.id] = collision
    elif failure == "lifecycle_drift":
        destination_tags.tags["blue"].parent_id = "hoodie"
    elif failure == "relationship_drift":
        relationship_path = destination / "data" / "defaults" / "relationships.json"
        relationship_payload = json.loads(relationship_path.read_text(encoding="utf-8"))
        relationship_payload["relationships"][0]["endpoints"][1] = {
            "kind": "tag", "id": "hoodie", "label": "hoodie"
        }
        _write(relationship_path, relationship_payload)
    else:
        local_archive_id = _remove_blue_hoodie(destination)
        destination_tags = TagDatabase(destination / "data" / "user" / "tags.json")
        local_archive = destination_tags.removed_tag_archives.pop(local_archive_id)
        local_archive.id = source_archive_id
        local_archive.reason = "Different local removal"
        destination_tags.removed_tag_archives[source_archive_id] = local_archive
    if failure not in {"relationship_drift", "archive_id_reuse"}:
        destination_tags._rebuild_lookup()
    if failure != "relationship_drift":
        destination_tags.save()

    pack = export_knowledge_pack(source, source / "held-removal.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert not plan.can_apply
    assert plan.removal_decisions[0].outcome == "hold"
    expected = {
        "identity_collision": "collides",
        "archive_id_reuse": "different local removal archive",
    }.get(failure, "changed locally")
    assert expected in plan.removal_decisions[0].reason
    with pytest.raises(ValueError, match="hold"):
        import_knowledge_pack(destination, pack, plan=plan)


def test_removed_vocabulary_archive_reimport_is_idempotent(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    _remove_blue_hoodie(source)
    pack = export_knowledge_pack(source, source / "repeat-removal.zip")
    first = plan_knowledge_pack_import(destination, pack)
    import_knowledge_pack(destination, pack, plan=first)

    repeated = plan_knowledge_pack_import(destination, pack)
    assert repeated.can_apply
    assert repeated.removal_decisions[0].outcome == "already_present"
    result = import_knowledge_pack(destination, pack, plan=repeated)
    assert result["removed_vocabulary"]["already_present"] == 1
    assert result["backup"]["path"] == ""


def test_schema_six_rejects_tampered_or_incomplete_removal_archives(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    _remove_blue_hoodie(source)
    original = export_knowledge_pack(source, source / "valid-removal.zip")
    damaged = source / "damaged-removal.zip"
    with zipfile.ZipFile(original) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    tags_patch = json.loads(members["data/user/tags.json"])
    tags_patch["removed_tag_archives"][0]["reason"] = "tampered"
    members["data/user/tags.json"] = json.dumps(tags_patch).encode("utf-8")
    with zipfile.ZipFile(damaged, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)

    with pytest.raises(ValueError, match="fingerprint validation"):
        plan_knowledge_pack_import(destination, damaged)

    unauthorized = source / "unauthorized-removal.zip"
    tags_patch = json.loads(members["data/user/tags.json"])
    envelope = tags_patch["removed_tag_archives"][0]
    relationship_id = next(iter(envelope["relationships_after"]))
    envelope["relationships_after"][relationship_id]["unauthorized_field"] = "change"
    envelope["fingerprint"] = _portable_envelope_fingerprint(envelope)
    members["data/user/tags.json"] = json.dumps(tags_patch).encode("utf-8")
    with zipfile.ZipFile(unauthorized, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    with pytest.raises(ValueError, match="outside reviewed Tag-removal"):
        plan_knowledge_pack_import(destination, unauthorized)

    unrelated_endpoint = source / "unrelated-endpoint-removal.zip"
    with zipfile.ZipFile(original) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    tags_patch = json.loads(members["data/user/tags.json"])
    envelope = tags_patch["removed_tag_archives"][0]
    relationship_id = next(iter(envelope["relationships_after"]))
    envelope["relationships_after"][relationship_id]["endpoints"][0]["id"] = "hoodie"
    envelope["fingerprint"] = _portable_envelope_fingerprint(envelope)
    members["data/user/tags.json"] = json.dumps(tags_patch).encode("utf-8")
    with zipfile.ZipFile(unrelated_endpoint, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    with pytest.raises(ValueError, match="changes unrelated endpoints"):
        plan_knowledge_pack_import(destination, unrelated_endpoint)

    incomplete = source / "incomplete-removal.zip"
    tags_patch["removed_tag_archives"] = []
    members["data/user/tags.json"] = json.dumps(tags_patch).encode("utf-8")
    with zipfile.ZipFile(incomplete, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    with pytest.raises(ValueError, match="complete recovery archive"):
        plan_knowledge_pack_import(destination, incomplete)


def _track_pack_admission(monkeypatch):
    depth=[0]
    original=RulePairAdmission.admit
    @contextmanager
    def tracked(binding):
        with original(binding):
            depth[0]+=1
            try:yield
            finally:depth[0]-=1
    monkeypatch.setattr(RulePairAdmission,"admit",tracked)
    return depth


def test_pack_import_and_direct_recovery_refuse_pending_rule_conversion(tmp_path,monkeypatch):
    from core import knowledge_pack as module
    source=tmp_path/"source"; destination=tmp_path/"destination"
    _root(source); _root(destination)
    _write(source/"data"/"user"/"relationships.json",_relationship_payload(_role()))
    pack=export_knowledge_pack(source,source/"synthetic.zip")
    plan=plan_knowledge_pack_import(destination,pack)
    assert plan.can_apply
    user=destination/"data"/"user"
    before={path:path.read_bytes() for path in user.iterdir() if path.is_file()}
    admission=RulePairAdmission(user)
    admission.pending_root.mkdir()
    pending=admission.pending_root/"opaque"; pending.write_bytes(b"pending")
    monkeypatch.setattr(module,"_import_knowledge_pack_admitted",lambda *_a,**_k:pytest.fail("Import entered before admission"))
    monkeypatch.setattr(module,"_recover_interrupted_knowledge_pack_imports_admitted",lambda *_a:pytest.fail("Recovery enumerated before admission"))
    with pytest.raises(RuleConversionAdmissionError):import_knowledge_pack(destination,pack,plan=plan)
    with pytest.raises(RuleConversionAdmissionError):recover_interrupted_knowledge_pack_imports(destination)
    assert not (destination/"backups"/"knowledge-pack-import").exists()
    assert pending.read_bytes()==b"pending"
    assert {path:path.read_bytes() for path in user.iterdir()
            if path.is_file() and path.name!=".knowledge-write.lock"}==before


def test_pack_admission_binds_actual_destination_not_another_profile(tmp_path):
    source=tmp_path/"source"; destination=tmp_path/"destination"
    _root(source); _root(destination)
    _write(source/"data"/"user"/"relationships.json",_relationship_payload(_role()))
    pack=export_knowledge_pack(source,source/"synthetic.zip")
    plan=plan_knowledge_pack_import(destination,pack)
    other=RulePairAdmission(tmp_path/"other-profile")
    other.pending_root.mkdir(parents=True)
    (other.pending_root/"opaque").write_bytes(b"other pending")
    actual=RulePairAdmission(destination/"data"/"user")
    with actual.admit():
        result=import_knowledge_pack(destination,pack,plan=plan)
    assert result["relationships"]["added"]==1
    assert recover_interrupted_knowledge_pack_imports(destination)==()


@pytest.mark.parametrize("existing_output",[False,True])
def test_pack_export_review_and_publication_refuse_pending_conversion(tmp_path,monkeypatch,existing_output):
    from core import knowledge_pack as module
    root=tmp_path/"app"; _root(root)
    plan=plan_knowledge_pack_export(root)
    output=root/"selected.zip"
    if existing_output:output.write_bytes(b"existing selected output")
    admission=RulePairAdmission(root/"data"/"user")
    admission.pending_root.mkdir()
    (admission.pending_root/"opaque").write_bytes(b"pending")
    monkeypatch.setattr(module,"_portable_export_snapshot",lambda *_a:pytest.fail("Snapshot entered before admission"))
    with pytest.raises(RuleConversionAdmissionError):plan_knowledge_pack_export(root)
    with pytest.raises(RuleConversionAdmissionError):export_knowledge_pack(root,output,plan=plan)
    assert output.exists()==existing_output
    if existing_output:assert output.read_bytes()==b"existing selected output"


def test_pack_export_retains_actual_source_lease_through_zip_publication(tmp_path,monkeypatch):
    from core import knowledge_pack as module
    root=tmp_path/"app"; _root(root)
    _write(root/"data"/"user"/"relationships.json",_relationship_payload(_role()))
    other=RulePairAdmission(tmp_path/"other-profile")
    other.pending_root.mkdir(parents=True)
    (other.pending_root/"opaque").write_bytes(b"other pending")
    depth=_track_pack_admission(monkeypatch)
    captured=[]; published=[]
    snapshot=module._portable_export_snapshot
    def guarded_snapshot(*args):
        assert depth[0]>0
        captured.append(True)
        return snapshot(*args)
    monkeypatch.setattr(module,"_portable_export_snapshot",guarded_snapshot)
    write=zipfile.ZipFile.write
    def guarded_archive_write(archive,*args,**kwargs):
        assert depth[0]>0
        published.append(True)
        return write(archive,*args,**kwargs)
    monkeypatch.setattr(zipfile.ZipFile,"write",guarded_archive_write)
    actual=RulePairAdmission(root/"data"/"user")
    with actual.admit():
        plan=plan_knowledge_pack_export(root)
        output=export_knowledge_pack(root,root/"published.zip",plan=plan)
    assert depth[0]==0 and captured and published
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        manifest=json.loads(archive.read("manifest.json"))
        assert manifest["content_rating_boundary"]==plan.content_rating_boundary
        assert "data/user/relationships.json" in manifest["files"]


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failure", ["write", "verify", "source", "publish"])
def test_export_failure_preserves_selected_destination(tmp_path, monkeypatch, existing, failure):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"
    if existing: output.write_bytes(b"previous pack")
    def fail(*_a, **_k): raise RuntimeError("injected export failure")
    if failure == "write": monkeypatch.setattr(zipfile.ZipFile, "write", fail)
    elif failure == "verify": monkeypatch.setattr(module, "_verify_export_archive", fail)
    elif failure == "source": monkeypatch.setattr(module, "_verify_export_snapshot_current", fail)
    else:
        monkeypatch.setattr(module.os, "replace" if existing else ("rename" if module.os.name == "nt" else "link"), fail)
    with pytest.raises(RuntimeError, match="injected"):
        export_knowledge_pack(root, output)
    assert output.exists() == existing
    if existing: assert output.read_bytes() == b"previous pack"
    assert not list(root.glob(".collectigen-pack-*"))


@pytest.mark.parametrize("existing", [False, True])
def test_export_refuses_destination_changed_during_staging(tmp_path, monkeypatch, existing):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"
    if existing: output.write_bytes(b"previous pack")
    verify = module._verify_export_archive
    def changed(*args):
        verify(*args)
        output.write_bytes(b"external writer")
    monkeypatch.setattr(module, "_verify_export_archive", changed)
    with pytest.raises(RuntimeError, match="destination changed"):
        export_knowledge_pack(root, output)
    assert output.read_bytes() == b"external writer"


def test_export_absent_publication_refuses_last_moment_race(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"
    method = "rename" if module.os.name == "nt" else "link"
    publish = getattr(module.os, method)
    def race(source, destination):
        output.write_bytes(b"raced-in file")
        return publish(source, destination)
    monkeypatch.setattr(module.os, method, race)
    with pytest.raises(FileExistsError): export_knowledge_pack(root, output)
    assert output.read_bytes() == b"raced-in file"


@pytest.mark.parametrize("existing", [False, True])
def test_export_atomically_publishes_verified_pack(tmp_path, existing):
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"
    if existing: output.write_bytes(b"previous pack")
    assert export_knowledge_pack(root, output) == output
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("manifest.json"))
        assert set(archive.namelist()) == {"manifest.json", *manifest["files"]}
    assert not list(root.glob(".collectigen-pack-*"))


def test_export_rejects_managed_source_and_nonregular_destinations(tmp_path):
    root = tmp_path / "app"; _root(root)
    source = root / "data" / "user" / "tags.json"
    before = source.read_bytes()
    with pytest.raises(RuntimeError, match="Knowledge and recovery"):
        export_knowledge_pack(root, source)
    assert source.read_bytes() == before
    with pytest.raises(RuntimeError, match="regular ZIP"):
        export_knowledge_pack(root, root)
    alias = root / "unused" / ".." / "data" / "user" / "new.zip"
    with pytest.raises(RuntimeError, match="Knowledge and recovery"):
        export_knowledge_pack(root, alias)
    assert not (root / "data" / "user" / "new.zip").exists()


def test_export_rejects_hardlinked_source_destination(tmp_path):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    source = root / "data" / "user" / "tags.json"
    output = root / "alias.zip"
    module.os.link(source, output)
    before = source.read_bytes()
    with pytest.raises(RuntimeError, match="Knowledge source"):
        export_knowledge_pack(root, output)
    assert source.read_bytes() == output.read_bytes() == before


@pytest.mark.parametrize("corruption", ["duplicate", "payload"])
def test_export_exact_archive_verification(tmp_path, monkeypatch, corruption):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"; output.write_bytes(b"previous pack")
    verify = module._verify_export_archive
    def corrupt(staged, work, manifest):
        if corruption == "duplicate":
            with zipfile.ZipFile(staged, "a") as archive, pytest.warns(UserWarning):
                archive.writestr("manifest.json", b"wrong payload")
        else:
            with zipfile.ZipFile(staged) as archive:
                contents = {name: archive.read(name) for name in archive.namelist()}
            contents["manifest.json"] = b"{}"
            with zipfile.ZipFile(staged, "w") as archive:
                for name, payload in contents.items(): archive.writestr(name, payload)
        verify(staged, work, manifest)
    monkeypatch.setattr(module, "_verify_export_archive", corrupt)
    with pytest.raises(RuntimeError, match="verification|reviewed contents"):
        export_knowledge_pack(root, output)
    assert output.read_bytes() == b"previous pack"


def test_export_rejects_source_mutation_after_archive_build(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"; output.write_bytes(b"previous pack")
    verify = module._verify_export_archive
    def mutate(*args):
        verify(*args)
        source = root / "data" / "user" / "tags.json"
        source.write_bytes(source.read_bytes() + b" ")
    monkeypatch.setattr(module, "_verify_export_archive", mutate)
    with pytest.raises(RuntimeError, match="Knowledge changed"):
        export_knowledge_pack(root, output)
    assert output.read_bytes() == b"previous pack"


def test_export_rejects_parent_identity_change(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    output = root / "selected.zip"; output.write_bytes(b"previous pack")
    identity = module._export_parent_identity
    calls = []
    def changed(path):
        calls.append(path)
        return identity(path) if len(calls) == 1 else ("changed parent",)
    monkeypatch.setattr(module, "_export_parent_identity", changed)
    with pytest.raises(RuntimeError, match="destination changed"):
        export_knowledge_pack(root, output)
    assert output.read_bytes() == b"previous pack"


def test_export_rejects_redirected_output(tmp_path):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    original = root / "original.zip"; original.write_bytes(b"previous pack")
    output = root / "redirect.zip"
    try: output.symlink_to(original)
    except OSError: pytest.skip("Windows symbolic link creation is unavailable")
    with pytest.raises(RuntimeError, match="redirected"):
        export_knowledge_pack(root, output)
    assert original.read_bytes() == b"previous pack"


def test_shared_pack_action_reports_admission_refusal_without_success(tmp_path,monkeypatch):
    from unittest.mock import Mock
    from qt_app import knowledge_pack_actions as action
    source=tmp_path/"source"; destination=tmp_path/"destination"
    _root(source); _root(destination)
    _write(source/"data"/"user"/"relationships.json",_relationship_payload(_role()))
    pack=export_knowledge_pack(source,source/"synthetic.zip")
    admission=RulePairAdmission(destination/"data"/"user")
    admission.pending_root.mkdir()
    (admission.pending_root/"opaque").write_bytes(b"pending")
    # Synthetic destination and accepted review are component setup, not a
    # visible-control journey or permission to use the checkout's live stores.
    monkeypatch.setattr(action,"__file__",str(destination/"qt_app"/"knowledge_pack_actions.py"))
    monkeypatch.setattr(action.QFileDialog,"getOpenFileName",lambda *_a,**_k:(str(pack),"ZIP"))
    dialog=Mock(); dialog.exec.return_value=True
    monkeypatch.setattr(action,"KnowledgePackImportDialog",Mock(return_value=dialog))
    failed=Mock(); completed=Mock()
    monkeypatch.setattr(action.QMessageBox,"critical",failed)
    monkeypatch.setattr(action.QMessageBox,"information",completed)
    parent=object()
    action.import_pack(parent)
    assert failed.call_count==1
    assert failed.call_args.args[:2]==(parent,"Import not confirmed")
    assert "recovery is pending" in failed.call_args.args[2]
    completed.assert_not_called()
    assert not (destination/"backups"/"knowledge-pack-import").exists()


@pytest.mark.parametrize("stage",["review","publication"])
def test_shared_export_action_reports_pending_without_success(tmp_path,monkeypatch,stage):
    from unittest.mock import Mock
    from qt_app import knowledge_pack_actions as action
    root=tmp_path/"app"; _root(root)
    _write(root/"data"/"user"/"relationships.json",_relationship_payload(_role()))
    output=root/"selected.zip"; output.write_bytes(b"existing selected output")
    admission=RulePairAdmission(root/"data"/"user")
    def pending():
        admission.pending_root.mkdir()
        (admission.pending_root/"opaque").write_bytes(b"pending")
    if stage=="review":pending()
    def choose_output(*_a,**_k):
        if stage=="publication":pending()
        return str(output),"ZIP"
    monkeypatch.setattr(action,"__file__",str(root/"qt_app"/"knowledge_pack_actions.py"))
    monkeypatch.setattr(action.QFileDialog,"getSaveFileName",choose_output)
    dialog=Mock(); dialog.exec.return_value=True
    monkeypatch.setattr(action,"KnowledgePackExportDialog",Mock(return_value=dialog))
    failed=Mock(); completed=Mock()
    monkeypatch.setattr(action.QMessageBox,"critical",failed)
    monkeypatch.setattr(action.QMessageBox,"information",completed)
    action.export_pack(object())
    assert failed.call_count==1
    expected="Could not inspect custom knowledge" if stage=="review" else "Export failed"
    assert failed.call_args.args[1]==expected
    assert "recovery is pending" in failed.call_args.args[2]
    assert output.read_bytes()==b"existing selected output"
    completed.assert_not_called()


def test_removed_vocabulary_import_failure_rolls_back_every_lifecycle_file(
    monkeypatch, tmp_path
):
    from core import knowledge_pack as module

    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _removal_root(source)
    _removal_root(destination)
    _remove_blue_hoodie(source)
    pack = export_knowledge_pack(source, source / "removed-rollback.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    paths = tuple(
        destination / "data" / "user" / name
        for name in ("tags.json", "categories.json", "relationships.json")
    )
    before = {path: path.read_bytes() if path.exists() else None for path in paths}
    depth=_track_pack_admission(monkeypatch)
    original = module._atomic_bytes
    failed = False

    def fail_relationship_write(path, payload):
        nonlocal failed
        assert depth[0]>0
        if path == paths[-1] and not failed:
            failed = True
            raise OSError("forced removed-vocabulary relationship failure")
        original(path, payload)

    monkeypatch.setattr(module, "_atomic_bytes", fail_relationship_write)
    with pytest.raises(OSError, match="forced removed-vocabulary"):
        import_knowledge_pack(destination, pack, plan=plan)

    assert {
        path: path.read_bytes() if path.exists() else None for path in paths
    } == before
    recovery = next(
        (destination / "backups" / "knowledge-pack-import").glob("*/recovery.json")
    )
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"] == "restored"
    assert depth[0]==0


@pytest.mark.parametrize("failure", ["local_override", "default_drift", "missing_dependency"])
def test_relationship_preview_holds_unsafe_authority_changes(tmp_path, failure):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    relationship = _role() if failure == "local_override" else replace(
        _allowed(), layer="user", source="reviewed", disabled=True
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )
    pack = export_knowledge_pack(source, source / "unsafe-pack.zip")

    if failure == "local_override":
        conflicting = replace(_role(), source="different_local_review")
        _write(
            destination / "data" / "user" / "relationships.json",
            _relationship_payload(conflicting),
        )
    elif failure == "default_drift":
        drifted = replace(_allowed(), source="new_shipped_revision")
        _write(
            destination / "data" / "defaults" / "relationships.json",
            _relationship_payload(drifted),
        )
    else:
        tags_path = destination / "data" / "defaults" / "foundation_tags.json"
        tags = json.loads(tags_path.read_text(encoding="utf-8"))
        tags["tags"] = [item for item in tags["tags"] if item["id"] != "hoodie"]
        _write(tags_path, tags)

    plan = plan_knowledge_pack_import(destination, pack)
    assert not plan.can_apply
    assert any(item.outcome == "hold" for item in plan.relationship_decisions)
    with pytest.raises(ValueError, match="hold"):
        import_knowledge_pack(destination, pack, plan=plan)


def test_damaged_local_relationship_store_blocks_preview_without_sanitizing(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(_role()),
    )
    pack = export_knowledge_pack(source, source / "damaged-local.zip")
    damaged_path = destination / "data" / "user" / "relationships.json"
    relationship = _role().to_dict()
    _write(
        damaged_path,
        {"schema_version": 1, "relationships": [relationship, relationship]},
    )
    before = damaged_path.read_bytes()

    with pytest.raises(ValueError, match="duplicate ID"):
        plan_knowledge_pack_import(destination, pack)

    assert damaged_path.read_bytes() == before


def test_import_rejects_stale_pack_and_local_authority(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(_role()),
    )
    pack = export_knowledge_pack(source, source / "stale-pack.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    with zipfile.ZipFile(pack, "a") as archive:
        archive.writestr("future.json", "{}")
    with pytest.raises(RuntimeError, match="changed after preview"):
        import_knowledge_pack(destination, pack, plan=plan)

    pack = export_knowledge_pack(source, source / "authority-pack.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    _write(
        destination / "data" / "user" / "categories.json",
        {"schema_version": 4, "categories": []},
    )
    with pytest.raises(RuntimeError, match="Local or shipped knowledge changed"):
        import_knowledge_pack(destination, pack, plan=plan)


def test_relationship_dependencies_follow_exact_cross_install_identity_remaps(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    _write(
        source / "data" / "user" / "tags.json",
        {
            "schema_version": 5,
            "tags": [
                {"id": "source_silky", "display": "silky", "category": "other"}
            ],
            "merge_rules": [],
        },
    )
    _write(
        destination / "data" / "user" / "tags.json",
        {
            "schema_version": 5,
            "tags": [
                {"id": "local_silky", "display": "silky", "category": "other"}
            ],
            "merge_rules": [],
        },
    )
    relationship = KnowledgeRelationship(
        modifier_role_relationship_id("source_silky"),
        MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag", "source_silky", "silky"),
            RelationshipEndpoint("category", "modifier_size", "Sizes"),
        ),
        layer="user",
        details=(("decision", RETAIN_MODIFIER_ROLE),),
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )
    pack = export_knowledge_pack(source, source / "identity-remap.zip")

    plan = plan_knowledge_pack_import(destination, pack)

    assert plan.can_apply
    imported = plan.imported_relationships[0]
    assert imported.id == modifier_role_relationship_id("local_silky")
    assert imported.endpoints[0].id == "local_silky"
    import_knowledge_pack(destination, pack, plan=plan)
    store = RelationshipStore(destination / "data" / "user" / "relationships.json")
    assert imported.id in store.relationships


def test_cross_entity_relationships_follow_series_character_and_outfit_remaps(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    _write(
        source / "data" / "user" / "series.json",
        {"schema_version": 1, "series": [{"id": "source_series", "name": "Shared Work"}]},
    )
    _write(
        destination / "data" / "user" / "series.json",
        {"schema_version": 1, "series": [{"id": "local_series", "name": "Shared Work"}]},
    )
    _write(
        source / "data" / "user" / "characters.json",
        {
            "schema_version": 1,
            "characters": [
                {"id": "source_hero", "name": "Hero", "series_id": "source_series"}
            ],
        },
    )
    _write(
        destination / "data" / "user" / "characters.json",
        {
            "schema_version": 1,
            "characters": [
                {"id": "local_hero", "name": "Hero", "series_id": "local_series"}
            ],
        },
    )
    _write(
        source / "data" / "user" / "outfits.json",
        {
            "schema_version": 1,
            "outfits": [
                {
                    "id": "source_coat",
                    "name": "Coat",
                    "series_id": "source_series",
                    "character_ids": ["source_hero"],
                }
            ],
        },
    )
    _write(
        destination / "data" / "user" / "outfits.json",
        {
            "schema_version": 1,
            "outfits": [
                {
                    "id": "local_coat",
                    "name": "Coat",
                    "series_id": "local_series",
                    "character_ids": ["local_hero"],
                }
            ],
        },
    )
    relationships = (
        KnowledgeRelationship(
            "entity.hero",
            ENTITY_TAG,
            (
                RelationshipEndpoint("character", "source_hero", "Hero"),
                RelationshipEndpoint("tag", "blue", "blue"),
            ),
            layer="user",
        ),
        KnowledgeRelationship(
            "source.hero",
            CHARACTER_SOURCE,
            (
                RelationshipEndpoint("character", "source_hero", "Hero"),
                RelationshipEndpoint("character_source", "source_series", "Shared Work"),
            ),
            layer="user",
        ),
        KnowledgeRelationship(
            "outfit.hero",
            ASSOCIATED_CHARACTER,
            (
                RelationshipEndpoint("outfit", "source_coat", "Coat"),
                RelationshipEndpoint("character", "source_hero", "Hero"),
            ),
            layer="user",
        ),
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(*relationships),
    )

    pack = export_knowledge_pack(source, source / "entity-remap.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert plan.can_apply
    by_kind = {item.kind: item for item in plan.imported_relationships}
    assert by_kind[ENTITY_TAG].endpoints[0].id == "local_hero"
    assert by_kind[CHARACTER_SOURCE].endpoints[1].id == "local_series"
    assert by_kind[ASSOCIATED_CHARACTER].endpoints == (
        RelationshipEndpoint("outfit", "local_coat", "Coat"),
        RelationshipEndpoint("character", "local_hero", "Hero"),
    )

    _write(
        destination / "data" / "user" / "relationships.json",
        _relationship_payload(
            KnowledgeRelationship(
                "entity.hero",
                ENTITY_TAG,
                (
                    RelationshipEndpoint("character", "local_hero", "Hero"),
                    RelationshipEndpoint("tag", "large", "large"),
                ),
                layer="user",
            )
        ),
    )
    held = plan_knowledge_pack_import(destination, pack)
    assert not held.can_apply
    assert next(
        decision
        for decision in held.relationship_decisions
        if decision.stable_id == "entity.hero"
    ).outcome == "hold"
    assert next(
        decision
        for decision in held.record_decisions
        if decision.kind == "character"
    ).outcome == "hold"


def test_ambiguous_character_source_identity_holds_dependent_relationships(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    _write(
        source / "data" / "user" / "series.json",
        {"schema_version": 1, "series": [{"id": "source_series", "name": "Shared Work"}]},
    )
    _write(
        source / "data" / "user" / "characters.json",
        {
            "schema_version": 1,
            "characters": [
                {"id": "source_hero", "name": "Hero", "series_id": "source_series"}
            ],
        },
    )
    _write(
        destination / "data" / "user" / "series.json",
        {
            "schema_version": 1,
            "series": [
                {"id": "first_series", "name": "Shared Work"},
                {"id": "second_series", "name": "Shared Work"},
            ],
        },
    )
    relationship = KnowledgeRelationship(
        "source.hero",
        CHARACTER_SOURCE,
        (
            RelationshipEndpoint("character", "source_hero", "Hero"),
            RelationshipEndpoint("character_source", "source_series", "Shared Work"),
        ),
        layer="user",
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )

    pack = export_knowledge_pack(source, source / "ambiguous-source.zip")
    plan = plan_knowledge_pack_import(destination, pack)

    assert not plan.can_apply
    assert plan.relationship_decisions[0].outcome == "hold"
    assert "matches multiple local records" in plan.relationship_decisions[0].reason


@pytest.mark.parametrize("failure",["write","readback"])
def test_import_failure_restores_every_changed_store(monkeypatch, tmp_path,failure):
    from core import knowledge_pack as module

    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    user_tag = {"id": "silky", "display": "silky", "category": "other"}
    _write(
        source / "data" / "user" / "tags.json",
        {"schema_version": 5, "tags": [user_tag], "merge_rules": []},
    )
    relationship = KnowledgeRelationship(
        modifier_role_relationship_id("silky"),
        MODIFIER_ROLE,
        (
            RelationshipEndpoint("tag", "silky", "silky"),
            RelationshipEndpoint("category", "modifier_size", "Sizes"),
        ),
        layer="user",
        details=(("decision", RETAIN_MODIFIER_ROLE),),
    )
    _write(
        source / "data" / "user" / "relationships.json",
        _relationship_payload(relationship),
    )
    policy=ConsumerPolicyRecord(
        consumer_policy_record_id(EXACT_TAG,"silky",SEARCH_ORGANIZATION),
        EXACT_TAG,"silky",SEARCH_ORGANIZATION,"canonicalize_identity",
        "Reviewed rollback policy.",layer="user",reviewed=True,
    )
    _write(
        source/"data"/"user"/"consumer_policies.json",
        {"schema_version":1,"layer":"user","policies":[policy.to_dict()]},
    )
    pack = export_knowledge_pack(source, source / "rollback-pack.zip")
    plan = plan_knowledge_pack_import(destination, pack)
    tags_path = destination / "data" / "user" / "tags.json"
    before = tags_path.read_bytes()
    depth=_track_pack_admission(monkeypatch)
    original = module._atomic_bytes
    failed = False

    def fail_relationship_write(path, payload):
        nonlocal failed
        assert depth[0]>0
        if failure=="write" and path == destination / "data" / "user" / "relationships.json" and not failed:
            failed = True
            raise OSError("forced relationship write failure")
        original(path, payload)

    monkeypatch.setattr(module, "_atomic_bytes", fail_relationship_write)
    fingerprint = module._file_fingerprint
    def fail_exact_state_verification(path):
        nonlocal failed
        value = fingerprint(path)
        if failure == "readback" and path == tags_path and value != sha256(before).hexdigest() and not failed:
            failed = True
            raise RuntimeError("forced read-back verification failure")
        return value
    monkeypatch.setattr(module, "_file_fingerprint", fail_exact_state_verification)
    error,message=(OSError,"forced relationship") if failure=="write" else (RuntimeError,"read-back verification")
    with pytest.raises(error, match=message):
        import_knowledge_pack(destination, pack, plan=plan)

    assert tags_path.read_bytes() == before
    assert not (destination / "data" / "user" / "relationships.json").exists()
    assert not (destination / "data" / "user" / "consumer_policies.json").exists()
    recovery = next(
        (destination / "backups" / "knowledge-pack-import").glob("*/recovery.json")
    )
    assert json.loads(recovery.read_text(encoding="utf-8"))["status"] == "restored"
    assert depth[0]==0


def test_startup_recovery_restores_pending_pack_transaction(tmp_path,monkeypatch):
    root = tmp_path / "app"
    _root(root)
    target = root / "data" / "user" / "tags.json"
    original = target.read_bytes()
    policy_target=root/"data"/"user"/"consumer_policies.json"
    _write(policy_target,{"schema_version":1,"layer":"user","policies":[]})
    original_policy=policy_target.read_bytes()
    target.write_text("changed", encoding="utf-8")
    policy_target.write_text("changed",encoding="utf-8")
    backup = root / "backups" / "knowledge-pack-import" / "pending"
    backup.mkdir(parents=True)
    (backup / "0_tags.json").write_bytes(original)
    (backup/"1_consumer_policies.json").write_bytes(original_policy)
    _write(
        backup / "recovery.json",
        {
            "schema_version": 2,
            "status": "pending",
            "files": [
                {
                    "target": str(target.resolve()),
                    "backup": "0_tags.json",
                    "existed": True,
                    "expected_before": sha256(original).hexdigest(),
                    "expected_after": sha256(b"changed").hexdigest(),
                },
                {
                    "target":str(policy_target.resolve()),
                    "backup":"1_consumer_policies.json",
                    "existed":True,
                    "expected_before": sha256(original_policy).hexdigest(),
                    "expected_after": sha256(b"changed").hexdigest(),
                },
            ],
        },
    )

    depth=_track_pack_admission(monkeypatch)
    from core import knowledge_pack as module
    original_atomic=module._atomic_bytes
    def guarded_write(path,payload):
        assert depth[0]>0
        original_atomic(path,payload)
    monkeypatch.setattr(module,"_atomic_bytes",guarded_write)
    with RulePairAdmission(root/"data"/"user").admit():
        restored = recover_interrupted_knowledge_pack_imports(root)
    assert depth[0]==0

    assert restored == (backup / "recovery.json",)
    assert target.read_bytes() == original
    assert policy_target.read_bytes()==original_policy
    assert json.loads(restored[0].read_text(encoding="utf-8"))["status"] == "restored"


def _synthetic_verified_recovery(root, name="pending"):
    backup = root / "backups" / "knowledge-pack-import" / name
    backup.mkdir(parents=True)
    entries = []; before = {}
    for index, filename in enumerate(("tags.json", "categories.json", "relationships.json")):
        target = root / "data" / "user" / filename
        if index == 1: target.write_bytes(b'{"categories":[]}\n')
        original = target.read_bytes() if target.exists() else None
        before[target] = original
        backup_name = f"{index}_{filename}"
        if original is not None: (backup / backup_name).write_bytes(original)
        after = f"interrupted import {index}".encode()
        target.write_bytes(after)
        entries.append({"target":str(target), "backup":backup_name,
                        "existed":original is not None,
                        "expected_before":sha256(original).hexdigest() if original is not None else "missing",
                        "expected_after":sha256(after).hexdigest()})
    receipt = backup / "recovery.json"
    _write(receipt, {"schema_version":2, "status":"pending", "files":entries})
    return receipt, before


@pytest.mark.parametrize("fault", ["legacy", "future", "duplicate", "bool", "digest", "backup", "unsafe", "divergence"])
def test_recovery_invalid_last_participant_never_restores_earlier_files(tmp_path, monkeypatch, fault):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, _before = _synthetic_verified_recovery(root)
    manifest = json.loads(receipt.read_bytes())
    if fault == "legacy": manifest["schema_version"] = 1
    elif fault == "future": manifest["schema_version"] = 3
    elif fault == "duplicate": manifest["files"].append(dict(manifest["files"][0]))
    elif fault == "bool": manifest["files"][-1]["existed"] = "false"
    elif fault == "digest": manifest["files"][-1]["expected_after"] = "unverified"
    elif fault == "backup": (receipt.parent / manifest["files"][1]["backup"]).write_bytes(b"altered backup")
    elif fault == "unsafe": manifest["files"][-1]["backup"] = "../outside.json"
    else: Path(manifest["files"][-1]["target"]).write_bytes(b"newer user change")
    _write(receipt, manifest)
    current = {Path(item["target"]):Path(item["target"]).read_bytes() for item in manifest["files"]}
    monkeypatch.setattr(module, "_atomic_bytes", lambda *_a:pytest.fail("Recovery wrote before complete preflight"))
    with pytest.raises(RuntimeError): recover_interrupted_knowledge_pack_imports(root)
    assert {path:path.read_bytes() for path in current} == current
    assert json.loads(receipt.read_bytes())["status"] == "pending"


def test_recovery_preflights_all_receipts_and_refuses_overlap(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, _before = _synthetic_verified_recovery(root, "a")
    other = receipt.parent.parent / "b"; other.mkdir()
    manifest = json.loads(receipt.read_bytes())
    for item in manifest["files"]:
        if item["existed"]:
            (other / item["backup"]).write_bytes((receipt.parent / item["backup"]).read_bytes())
    _write(other / "recovery.json", manifest)
    monkeypatch.setattr(module, "_atomic_bytes", lambda *_a:pytest.fail("Overlapping recovery wrote"))
    with pytest.raises(RuntimeError, match="Overlapping"):
        recover_interrupted_knowledge_pack_imports(root)
    manifest["schema_version"] = 1
    _write(other / "recovery.json", manifest)
    with pytest.raises(RuntimeError, match="verified before state"):
        recover_interrupted_knowledge_pack_imports(root)


@pytest.mark.parametrize("change", ["overlap", "complete"])
def test_recovery_never_adopts_replaced_later_receipt_after_batch_preflight(tmp_path, monkeypatch, change):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root, "a")
    other = receipt.parent.parent / "b"; other.mkdir()
    target = root / "data" / "user" / "patterns.json"; target.write_bytes(b"pending patterns")
    second = other / "recovery.json"
    _write(second, {"schema_version":2,"status":"pending","files":[{
        "target":str(target),"backup":"patterns.json","existed":False,
        "expected_before":"missing","expected_after":sha256(target.read_bytes()).hexdigest()}]})
    original = module._atomic_json
    def replace_later(path, payload):
        original(path, payload)
        if path == receipt and payload.get("status") == "restored":
            changed = json.loads(second.read_bytes())
            if change == "complete": changed["status"] = "complete"
            else:
                first = list(before)[0]
                (other / "older.json").write_bytes(b"older state")
                changed["files"] = [{"target":str(first),"backup":"older.json","existed":True,
                    "expected_before":sha256(b"older state").hexdigest(),
                    "expected_after":sha256(first.read_bytes()).hexdigest()}]
            _write(second, changed)
    monkeypatch.setattr(module, "_atomic_json", replace_later)
    with pytest.raises(RuntimeError, match="after batch preflight"):
        recover_interrupted_knowledge_pack_imports(root)
    assert {path:path.read_bytes() if path.exists() else None for path in before} == before
    assert target.read_bytes() == b"pending patterns"


@pytest.mark.parametrize("fault", ["second_write", "finalize"])
def test_interrupted_restore_restarts_without_rewriting_restored_participants(tmp_path, monkeypatch, fault):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    original = module._atomic_bytes
    writes = []; failed = False
    def interrupted(path, payload):
        nonlocal failed
        if path in before: writes.append(path)
        if not failed and ((fault == "second_write" and path == list(before)[1]) or (fault == "finalize" and path == receipt)):
            failed = True
            raise OSError("interrupted restore")
        original(path, payload)
    monkeypatch.setattr(module, "_atomic_bytes", interrupted)
    with pytest.raises(module.KnowledgePackRecoveryHold, match="interrupted restore") as failure:
        recover_interrupted_knowledge_pack_imports(root)
    assert isinstance(failure.value.__cause__, OSError)
    assert list(before)[0].read_bytes() == before[list(before)[0]]
    assert json.loads(receipt.read_bytes())["status"] == "pending"
    writes.clear()
    assert recover_interrupted_knowledge_pack_imports(root) == (receipt,)
    assert list(before)[0] not in writes
    assert {path:path.read_bytes() if path.exists() else None for path in before} == before
    assert recover_interrupted_knowledge_pack_imports(root) == ()


def test_recovery_detects_later_target_change_after_partial_restore(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    targets = list(before); original = module._atomic_bytes
    def concurrent_change(path, payload):
        original(path, payload)
        if path == targets[0]: targets[1].write_bytes(b"newer user change")
    monkeypatch.setattr(module, "_atomic_bytes", concurrent_change)
    with pytest.raises(RuntimeError, match="during recovery"):
        recover_interrupted_knowledge_pack_imports(root)
    assert targets[0].read_bytes() == before[targets[0]]
    assert targets[1].read_bytes() == b"newer user change"
    assert targets[2].exists()
    assert json.loads(receipt.read_bytes())["status"] == "pending"


def test_restore_reports_success_when_final_receipt_was_published_before_error(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    original = module._atomic_json
    def post_publication_error(path, payload):
        original(path, payload)
        if path == receipt and payload.get("status") == "restored":
            raise OSError("error after receipt publication")
    monkeypatch.setattr(module, "_atomic_json", post_publication_error)
    assert recover_interrupted_knowledge_pack_imports(root) == (receipt,)
    assert {path:path.read_bytes() if path.exists() else None for path in before} == before
    assert recover_interrupted_knowledge_pack_imports(root) == ()


def test_pack_atomic_write_does_not_follow_preexisting_predictable_temporary_path(tmp_path):
    from core import knowledge_pack as module
    target = tmp_path / "tags.json"
    old_temporary = target.with_suffix(".json.tmp")
    old_temporary.write_bytes(b"unrelated temporary file")
    module._atomic_bytes(target, b"verified new bytes")
    assert target.read_bytes() == b"verified new bytes"
    assert old_temporary.read_bytes() == b"unrelated temporary file"
    assert not list(tmp_path.glob(".tags.json-*.tmp"))


@pytest.mark.parametrize("redirect", ["backup", "target"])
def test_recovery_redirect_refuses_before_any_write(tmp_path, monkeypatch, redirect):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    path = (receipt.parent / "1_categories.json") if redirect == "backup" else list(before)[1]
    saved = path.read_bytes(); other = root / "unrelated.json"; other.write_bytes(saved)
    path.unlink()
    try: path.symlink_to(other)
    except OSError: pytest.skip("Windows symbolic link creation is unavailable")
    monkeypatch.setattr(module, "_atomic_bytes", lambda *_a:pytest.fail("Redirected recovery wrote"))
    with pytest.raises(RuntimeError, match="redirected"):
        recover_interrupted_knowledge_pack_imports(root)
    assert list(before)[0].read_bytes() != before[list(before)[0]]
    assert other.read_bytes() == saved


def test_new_import_refuses_verified_pending_recovery_before_planning(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    monkeypatch.setattr(module, "plan_knowledge_pack_import", lambda *_a:pytest.fail("Import planned over pending recovery"))
    with pytest.raises(RuntimeError, match="Complete recovery"):
        import_knowledge_pack(root, root / "not-read.zip")
    assert json.loads(receipt.read_bytes())["status"] == "pending"
    assert all(path.exists() for path in before)


def test_native_startup_holds_legacy_pack_recovery_before_later_recovery_or_sync(tmp_path, monkeypatch):
    from core import app_state, consumer_policies
    from core.knowledge_pack import KnowledgePackRecoveryHold
    from qt_main import _startup_failure
    root = tmp_path / "app"; _root(root)
    receipt, before = _synthetic_verified_recovery(root)
    legacy = json.loads(receipt.read_bytes()); legacy["schema_version"] = 1
    _write(receipt, legacy)
    monkeypatch.setattr(app_state, "APP_ROOT", root)
    monkeypatch.setattr(app_state, "USER_DATA_DIR", root / "data" / "user")
    monkeypatch.setattr(consumer_policies, "recover_interrupted_consumer_policy_writes",
                        lambda *_a, **_k:pytest.fail("Startup continued past unsafe pack recovery"))
    with pytest.raises(KnowledgePackRecoveryHold, match="verified before state") as failure:
        app_state._load_knowledge()
    diagnostic = _startup_failure(failure.value)
    assert diagnostic.reason_code == "knowledge-pack-recovery-held"
    assert diagnostic.recovery_location == str(root / "backups" / "knowledge-pack-import")
    assert all(path.exists() for path in before)
    assert json.loads(receipt.read_bytes())["status"] == "pending"


@pytest.mark.parametrize("published", [False, True])
def test_import_completion_failure_uses_durable_receipt_status(tmp_path, monkeypatch, published):
    from core import knowledge_pack as module
    source = tmp_path / "source"; destination = tmp_path / "destination"
    _root(source); _root(destination)
    _write(source / "data" / "user" / "tags.json",
           {"schema_version":5,"tags":[{"id":"custom","display":"custom","category":"other"}],"merge_rules":[]})
    pack = export_knowledge_pack(source, source / "pack.zip")
    tags = destination / "data" / "user" / "tags.json"; before = tags.read_bytes()
    original = module._atomic_json
    def completion_failure(path, payload):
        if payload.get("status") == "complete":
            if published: original(path, payload)
            raise OSError("completion receipt failure")
        original(path, payload)
    monkeypatch.setattr(module, "_atomic_json", completion_failure)
    if published:
        result = import_knowledge_pack(destination, pack)
        assert "backup" in result
    else:
        with pytest.raises(OSError, match="completion receipt failure"):
            import_knowledge_pack(destination, pack)
    receipt = next((destination / "backups" / "knowledge-pack-import").glob("*/recovery.json"))
    assert json.loads(receipt.read_bytes())["status"] == ("complete" if published else "restored")
    assert (tags.read_bytes() == before) is (not published)
    assert recover_interrupted_knowledge_pack_imports(destination) == ()


def test_import_corrupt_readback_holds_instead_of_overwriting_uncertain_data(tmp_path, monkeypatch):
    from core import knowledge_pack as module
    source = tmp_path / "source"; destination = tmp_path / "destination"
    _root(source); _root(destination)
    _write(source / "data" / "user" / "tags.json",
           {"schema_version":5,"tags":[{"id":"custom","display":"custom","category":"other"}],"merge_rules":[]})
    pack = export_knowledge_pack(source, source / "pack.zip")
    tags = destination / "data" / "user" / "tags.json"
    original = module._atomic_bytes
    def corrupt(path, payload): original(path, payload + b" " if path == tags else payload)
    monkeypatch.setattr(module, "_atomic_bytes", corrupt)
    with pytest.raises(RuntimeError, match="Knowledge changed since"):
        import_knowledge_pack(destination, pack)
    uncertain = tags.read_bytes(); assert uncertain.endswith(b" ")
    receipt = next((destination / "backups" / "knowledge-pack-import").glob("*/recovery.json"))
    assert json.loads(receipt.read_bytes())["status"] == "pending"
    with pytest.raises(RuntimeError, match="Knowledge changed since"):
        recover_interrupted_knowledge_pack_imports(destination)
    assert tags.read_bytes() == uncertain
    with pytest.raises(RuntimeError): import_knowledge_pack(destination, pack)
    assert tags.read_bytes() == uncertain


def test_all_relationship_defaults_layer_and_restore_without_copying_old_values(tmp_path):
    root = tmp_path / "app"
    _root(root)
    default_path = root / "data" / "defaults" / "relationships.json"
    user_path = root / "data" / "user" / "relationships.json"
    specificity = replace(
        next(
            item
            for item in _all_non_modifier_relationships()
            if item.kind == SPECIFICITY
        ),
        layer="default",
        source="shipped",
    )
    default_records = (
        _role(layer="default", source="shipped"),
        _value(layer="default", source="shipped"),
        _allowed(),
        specificity,
    )
    _write(default_path, _relationship_payload(*default_records))

    fresh = load_effective_relationship_registry(
        default_path=default_path, user_path=user_path
    )
    assert {item.kind for item in fresh.relationships} == {
        MODIFIER_ROLE,
        MODIFIER_VALUE,
        ALLOWED_DIMENSION,
        SPECIFICITY,
    }

    user_records = tuple(
        replace(item, layer="user", source="local_review", disabled=True)
        for item in default_records
    )
    _write(user_path, _relationship_payload(*user_records))
    overridden = load_effective_relationship_registry(
        default_path=default_path, user_path=user_path
    )
    assert all(item.layer == "user" and item.disabled for item in overridden.relationships)

    _write(user_path, _relationship_payload())
    restored = load_effective_relationship_registry(
        default_path=default_path, user_path=user_path
    )
    assert all(item.layer == "default" and not item.disabled for item in restored.relationships)


def test_promotion_carries_all_three_modifier_relationship_kinds_to_defaults(tmp_path):
    root = tmp_path / "app"
    _root(root)
    defaults = root / "data" / "defaults"
    for filename, payload in (
        ("community_tags.json", {"schema_version": 1, "tags": []}),
        (
            "promoted_tags.json",
            {
                "schema_version": 1,
                "tags": [],
                "merge_rules": [],
                "removed_tag_ids": [],
                "merged_tag_ids": {},
            },
        ),
        ("concepts.json", {"schema_version": 1, "concepts": []}),
        ("modifiers.json", {"schema_version": 1, "groups": {}}),
        (
            "tag_appearance.json",
            {
                "schema_version": 1,
                "revision": 0,
                "categories": {},
                "tags": {},
                "rules": [],
            },
        ),
    ):
        _write(defaults / filename, payload)
    disabled = replace(_allowed(), layer="user", source="reviewed", disabled=True)
    _write(
        root / "data" / "user" / "relationships.json",
        _relationship_payload(_role(), _value(), disabled),
    )

    service = KnowledgePromotionService(root)
    candidates = [item for item in service.candidates() if item.kind == "relationship"]
    assert len(candidates) == 3
    assert service.validate(candidates) == []

    service.apply(candidates)

    promoted = RelationshipStore(defaults / "relationships.json")
    assert {item.kind for item in promoted.relationships.values()} == {
        MODIFIER_ROLE,
        MODIFIER_VALUE,
        ALLOWED_DIMENSION,
    }
    assert all(item.layer == "default" for item in promoted.relationships.values())


def test_legacy_v4_pack_remains_importable(tmp_path):
    root = tmp_path / "app"
    _root(root)
    pack = tmp_path / "legacy.zip"
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "tagmanager_knowledge_pack",
                    "schema_version": 4,
                    "scope": "user_additions_only",
                }
            ),
        )
        archive.writestr(
            "data/user/tags.json",
            json.dumps(
                {
                    "schema_version": 5,
                    "tags": [
                        {"id": "legacy_tag", "display": "legacy tag", "category": "other"}
                    ],
                    "merge_rules": [],
                }
            ),
        )

    plan = plan_knowledge_pack_import(root, pack)
    assert plan.can_apply and plan.content_rating_boundary == "legacy_unrated"
    result = import_knowledge_pack(root, pack, plan=plan)
    assert result["tags"]["added"] == 1


def test_empty_lower_v5_content_boundary_is_verified_from_exact_contents(tmp_path):
    root = tmp_path / "app"
    _root(root)
    pack = tmp_path / "lower-boundary.zip"
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "tagmanager_knowledge_pack",
                    "schema_version": 5,
                    "scope": "user_layer_patch",
                    "content_rating_boundary": "general",
                }
            ),
        )
        archive.writestr(
            "data/user/tags.json",
            json.dumps({"schema_version": 5, "tags": [], "merge_rules": []}),
        )

    plan = plan_knowledge_pack_import(root, pack)

    assert plan.can_apply
    assert plan.content_rating_boundary == "general"
    assert not plan.content_findings


def test_lower_content_boundary_holds_when_reviewed_tag_requires_more(tmp_path):
    root = tmp_path / "app"
    _root(root)
    pack = tmp_path / "understated-boundary.zip"
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "tagmanager_knowledge_pack",
                    "schema_version": 5,
                    "scope": "user_layer_patch",
                    "content_rating_boundary": "general",
                }
            ),
        )
        archive.writestr(
            "data/user/tags.json",
            json.dumps(
                {
                    "schema_version": 5,
                    "tags": [
                        {
                            "id": "reviewed_explicit",
                            "display": "reviewed explicit",
                            "category": "other",
                            "content_sensitivity": {
                                "minimum_rating": "explicit",
                                "classification_status": "reviewed",
                                "classification_confidence": 1.0,
                            },
                        }
                    ],
                    "merge_rules": [],
                }
            ),
        )

    plan = plan_knowledge_pack_import(root, pack)

    assert not plan.can_apply
    assert plan.content_findings[0].rating == "explicit"
    assert any("understates" in issue and "Explicit" in issue for issue in plan.issues)
    with pytest.raises(ValueError, match="hold"):
        import_knowledge_pack(root, pack, plan=plan)


def test_reviewed_export_authors_lower_boundary_and_exact_rule_effect(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "destination"
    _root(source)
    _root(destination)
    tags = TagDatabase(source / "data" / "user" / "tags.json")
    shipped = json.loads(
        (source / "data" / "defaults" / "foundation_tags.json").read_text(
            encoding="utf-8"
        )
    )
    tags.tags = {
        item["id"]: TagRecord.from_dict(item) for item in shipped["tags"]
    }
    blue = tags.tags["blue"]
    blue.content_sensitivity.minimum_rating = "general"
    blue.content_sensitivity.classification_status = "reviewed"
    blue.content_sensitivity.classification_confidence = 1.0
    teal = tags.add_known_tag("teal", category="modifier_color")
    teal.content_sensitivity.minimum_rating = "sensitive"
    teal.content_sensitivity.classification_status = "reviewed"
    teal.content_sensitivity.classification_confidence = 1.0
    tags.merge_rules["rule_teal_blue"] = MergeRule(
        "rule_teal_blue", ["teal", "blue"], "teal",
        scope="same_character", enabled=True, require_review=True,
        description="Reviewed teal combination",
    )
    tags.save()

    export_plan = plan_knowledge_pack_export(source)

    assert export_plan.can_export
    assert export_plan.content_rating_boundary == "sensitive"
    assert {item.rating for item in export_plan.content_findings} == {
        "general", "sensitive"
    }
    effect = next(
        item for item in export_plan.rule_effects
        if item.stable_id == "rule_teal_blue"
    )
    assert effect.action == "Add rule"
    assert "Sources: teal + blue" in effect.consequence
    assert "scope: same character" in effect.consequence
    assert "review requirement: required" in effect.consequence

    pack = export_knowledge_pack(
        source, source / "reviewed-lower.zip", plan=export_plan
    )
    with zipfile.ZipFile(pack) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["content_rating_boundary"] == "sensitive"
    assert manifest["content_rating_review"] == {
        "version": 1,
        "method": "exact_portable_content",
        "finding_count": 2,
        "conservative_unknown_count": 0,
    }

    import_plan = plan_knowledge_pack_import(destination, pack)
    assert import_plan.can_apply, (
        import_plan.issues,
        [
            (item.stable_id, item.outcome, item.reason)
            for item in import_plan.record_decisions
        ],
        import_plan.relationship_decisions,
    )
    rule = next(
        item for item in import_plan.record_decisions
        if item.stable_id == "rule_teal_blue"
    )
    assert "Sources: teal + blue" in rule.consequence
    assert "scope: same character" in rule.consequence


def test_unreviewed_portable_content_keeps_export_boundary_explicit(tmp_path):
    root = tmp_path / "app"
    _root(root)
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    tags.add_known_tag("unreviewed custom tag", category="modifier_color")
    tags.save()

    plan = plan_knowledge_pack_export(root)

    assert plan.content_rating_boundary == "explicit"
    finding = next(
        item for item in plan.content_findings
        if item.label == "unreviewed custom tag"
    )
    assert "conservative Explicit boundary" in finding.basis


def test_export_review_keeps_each_distinct_unresolved_rule_identity(tmp_path):
    root = tmp_path / "app"
    _root(root)
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    tags.merge_rules["rule_unknowns"] = MergeRule(
        "rule_unknowns",
        ["unknown source one", "unknown source two"],
        "unknown target",
        description="Unresolved rule references",
    )
    tags.save()

    plan = plan_knowledge_pack_export(root)

    assert plan.content_rating_boundary == "explicit"
    assert {
        finding.label for finding in plan.content_findings
        if finding.stable_id.startswith("rule:rule_unknowns:")
    } == {"unknown source one", "unknown source two", "unknown target"}


def test_reviewed_export_plan_rejects_changed_system_knowledge(tmp_path):
    root = tmp_path / "app"
    _root(root)
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    tags.add_known_tag("first custom tag", category="modifier_color")
    tags.save()
    plan = plan_knowledge_pack_export(root)
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    tags.add_known_tag("later custom tag", category="modifier_color")
    tags.save()

    with pytest.raises(RuntimeError, match="changed after the export review"):
        export_knowledge_pack(root, root / "stale.zip", plan=plan)


def test_export_review_rejects_authority_change_during_snapshot(
    monkeypatch, tmp_path,
):
    import core.knowledge_pack as knowledge_pack_module

    root = tmp_path / "app"
    _root(root)
    tags = TagDatabase(root / "data" / "user" / "tags.json")
    tags.add_known_tag("first custom tag", category="modifier_color")
    tags.save()
    original = knowledge_pack_module._content_review

    def mutate_after_review(*args, **kwargs):
        result = original(*args, **kwargs)
        changed = TagDatabase(root / "data" / "user" / "tags.json")
        changed.add_known_tag("concurrent custom tag", category="modifier_color")
        changed.save()
        return result

    monkeypatch.setattr(
        knowledge_pack_module, "_content_review", mutate_after_review
    )

    with pytest.raises(RuntimeError, match="changed while the export review"):
        plan_knowledge_pack_export(root)


def test_import_dialog_is_bounded_and_pages_relationship_decisions(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog

    app = QApplication.instance() or QApplication([])
    decisions = tuple(
        KnowledgePackRelationshipDecision(
            f"role.{index}",
            MODIFIER_ROLE,
            f"Tag {index}",
            "hold" if index == 0 else "add",
            "Review required" if index == 0 else "New relationship",
        )
        for index in range(201)
    )
    plan = KnowledgePackImportPlan(
        str(tmp_path / "pack.zip"),
        "pack",
        "authority",
        5,
        "explicit",
        (("relationships", 201),),
        decisions,
    )

    dialog = KnowledgePackImportDialog(plan)
    dialog.show()
    app.processEvents()

    assert dialog.model.loaded_count == 200
    assert dialog.model.total_count == 201
    assert dialog.load_more.isVisible()
    assert not dialog.apply_button.isEnabled()
    assert "Canonical relationships: 201" in dialog.contents.text()
    assert dialog.width() <= dialog.screen().availableGeometry().width()
    assert dialog.height() <= dialog.screen().availableGeometry().height()
    assert not dialog.table.horizontalScrollBar().isVisible()
    dialog.close()


def test_export_dialog_discloses_boundary_and_pages_exact_rule_effects(
    monkeypatch, tmp_path,
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.knowledge_pack_dialog import KnowledgePackExportDialog

    app = QApplication.instance() or QApplication([])
    effects = tuple(
        KnowledgePackRuleEffect(
            f"rule_{index}",
            f"Rule {index}",
            "Add rule",
            f"Sources: source {index} → Target: target {index}; scope: any; enabled; review required.",
        )
        for index in range(201)
    )
    plan = KnowledgePackExportPlan(
        "authority",
        "sensitive",
        (("merge_rules", 201),),
        (
            KnowledgePackContentFinding(
                "tag_sensitive", "Sensitive Tag", "sensitive",
                "reviewed Tag sensitivity",
            ),
        ),
        effects,
    )

    dialog = KnowledgePackExportDialog(plan)
    dialog.show()
    app.processEvents()

    assert dialog.model.loaded_count == 200
    assert dialog.model.total_count == 202
    assert dialog.load_more.isVisible()
    assert dialog.export_button.isEnabled()
    assert "Sensitive" in dialog.boundary.text()
    assert dialog.model.index(0, 3).data() == "reviewed Tag sensitivity"
    assert dialog.model.index(1, 3).data().startswith("Sources: source 0")
    assert dialog.width() <= dialog.screen().availableGeometry().width()
    assert dialog.height() <= dialog.screen().availableGeometry().height()
    assert not dialog.table.horizontalScrollBar().isVisible()
    dialog.close()


def test_import_dialog_pages_non_relationship_record_decisions(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog

    app = QApplication.instance() or QApplication([])
    decisions = tuple(
        KnowledgePackRecordDecision(
            f"tag_{index}",
            "tag",
            f"Tag {index}",
            "hold" if index == 0 else "add",
            "Review required" if index == 0 else "New reviewed record",
        )
        for index in range(201)
    )
    plan = KnowledgePackImportPlan(
        str(tmp_path / "pack.zip"),
        "pack",
        "authority",
        8,
        "explicit",
        (("tags", 201),),
        (),
        record_decisions=decisions,
    )

    dialog = KnowledgePackImportDialog(plan)
    dialog.show()
    app.processEvents()

    assert dialog.model.loaded_count == 200
    assert dialog.model.total_count == 201
    assert dialog.load_more.isVisible()
    assert not dialog.apply_button.isEnabled()
    assert "Custom Tags: 201" in dialog.contents.text()
    assert "201 portable records" in dialog.summary.text()
    assert "1 hold" in dialog.summary.text()
    assert not dialog.table.horizontalScrollBar().isVisible()
    dialog.close()


def test_relationship_import_preview_remains_bounded_for_twenty_thousand_records(tmp_path):
    root = tmp_path / "app"
    count = 20_000
    tags = [
        {"id": f"tag_{index:05d}", "display": f"Tag {index:05d}", "category": "modifier_size"}
        for index in range(count)
    ]
    _write(
        root / "data" / "defaults" / "foundation_tags.json",
        {"schema_version": 5, "tags": tags, "merge_rules": []},
    )
    _write(
        root / "data" / "defaults" / "categories.json",
        {
            "schema_version": 4,
            "categories": [{"id": "modifier_size", "name": "Sizes"}],
        },
    )
    _write(
        root / "data" / "defaults" / "relationships.json",
        _relationship_payload(),
    )
    relationships = [
        KnowledgeRelationship(
            modifier_role_relationship_id(f"tag_{index:05d}"),
            MODIFIER_ROLE,
            (
                RelationshipEndpoint("tag", f"tag_{index:05d}", f"Tag {index:05d}"),
                RelationshipEndpoint("category", "modifier_size", "Sizes"),
            ),
            layer="user",
            details=(("decision", RETAIN_MODIFIER_ROLE),),
        )
        for index in range(count)
    ]
    relationship_payload = _relationship_payload(*relationships)
    relationship_payload["base_fingerprints"] = {
        item.id: "missing" for item in relationships
    }
    pack = tmp_path / "large-pack.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "tagmanager_knowledge_pack",
                    "schema_version": 7,
                    "scope": "user_layer_patch",
                    "content_rating_boundary": "explicit",
                }
            ),
        )
        archive.writestr(
            "data/user/relationships.json", json.dumps(relationship_payload)
        )
        archive.writestr(
            "data/user/tags.json",
            json.dumps({"schema_version": 7, "tags": [], "merge_rules": []}),
        )

    started = time.perf_counter()
    plan = plan_knowledge_pack_import(root, pack)
    elapsed = time.perf_counter() - started

    assert plan.can_apply
    assert len(plan.relationship_decisions) == count
    assert elapsed < 10.0


def test_removed_vocabulary_preview_and_dialog_page_twenty_thousand_batches(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from qt_app.knowledge_pack_dialog import KnowledgePackImportDialog

    root = tmp_path / "app"
    _root(root)
    count = 20_000
    envelopes = []
    for index in range(count):
        stable_id = f"removed_{index:05d}"
        envelope = {
            "schema_version": 1,
            "id": f"archive_{index:05d}",
            "removed_at": "2026-08-07T12:00:00+00:00",
            "source": "scale_fixture",
            "reason": "Scale fixture",
            "removed_tags": [
                {"id": stable_id, "display": f"Removed {index:05d}", "category": "other"}
            ],
            "recovery_kinds": {stable_id: "archived_user"},
            "related_tags_before": {},
            "related_tags_after": {},
            "categories_before": {},
            "categories_after": {},
            "relationships_before": {},
            "relationships_after": {},
            "relationship_recovery_kinds": {},
            "relationship_file_existed": False,
            "extras": {},
        }
        envelope["fingerprint"] = _portable_envelope_fingerprint(envelope)
        envelopes.append(envelope)
    tags_payload = {
        "schema_version": 7,
        "tags": [],
        "removed_tag_ids": [
            f"removed_{index:05d}" for index in range(count)
        ],
        "removed_tag_archives": envelopes,
        "merged_tag_ids": {},
    }

    started = time.perf_counter()
    parsed = parse_portable_removed_archives(tags_payload)
    preparation = prepare_removed_archive_import(root, parsed)
    elapsed = time.perf_counter() - started
    assert len(preparation.decisions) == count
    assert all(item.outcome == "add" for item in preparation.decisions)
    assert elapsed < 10.0

    plan = KnowledgePackImportPlan(
        str(tmp_path / "pack.zip"),
        "pack",
        "authority",
        6,
        "explicit",
        (("removed_tag_archives", count),),
        (),
        removal_decisions=preparation.decisions,
    )
    app = QApplication.instance() or QApplication([])
    started = time.perf_counter()
    dialog = KnowledgePackImportDialog(plan)
    dialog.show()
    app.processEvents()
    elapsed = time.perf_counter() - started

    assert dialog.model.total_count == count
    assert dialog.model.loaded_count == 200
    assert dialog.model.has_more
    assert "Removed vocabulary batches: 20,000" in dialog.contents.text()
    assert elapsed < 10.0
    dialog.close()
