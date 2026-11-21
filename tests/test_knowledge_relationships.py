from __future__ import annotations

from types import SimpleNamespace

from core.character_database import CharacterRecord, OutfitRecord, SeriesRecord
from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.knowledge_relationships import (
    ADVISORY_ASSOCIATION,
    ASSOCIATED_CHARACTER,
    CATEGORY_BASE,
    CHARACTER_SOURCE,
    ENTAILMENT,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    MODIFIER_VALUE,
    SCOPED_CONSTRAINT,
    SPECIES_TRAIT,
    SPECIFICITY,
    VERSION_OF,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.tag_database import TagDatabase


def _tags(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    records = {
        name: tags.add_known_tag(name, category="test")
        for name in (
            "hair",
            "long hair",
            "very long hair",
            "short hair",
            "Example Source",
            "Example Hero",
            "Example Outfit",
        )
    }
    return tags, records


def test_registry_fingerprint_serializes_immutable_relationships_once(monkeypatch):
    relationship = KnowledgeRelationship(
        id="test.cached.fingerprint",
        kind=ENTAILMENT,
        endpoints=(
            RelationshipEndpoint("tag", "first", "first"),
            RelationshipEndpoint("tag", "second", "second"),
        ),
        directed=True,
    )
    registry = KnowledgeRelationshipRegistry((relationship,))
    original = KnowledgeRelationship.to_dict
    calls = []

    def counted(self):
        calls.append(self.id)
        return original(self)

    monkeypatch.setattr(KnowledgeRelationship, "to_dict", counted)

    first = registry.fingerprint()
    second = registry.fingerprint()

    assert first == second and len(first) == 64
    assert calls == [relationship.id]


def test_registry_adapts_tag_relationships_without_writing(tmp_path):
    tags, records = _tags(tmp_path)
    records["hair"].aliases = ["head hair"]
    records["very long hair"].parent_id = records["long hair"].id
    records["very long hair"].implies = [records["hair"].id]
    records["very long hair"].attributes = ["length_very_long"]
    records["short hair"].conflicts = [records["long hair"].id]
    tags.save()
    before = tags.path.read_bytes()

    registry = KnowledgeRelationshipRegistry.from_legacy(tags)

    assert tags.path.read_bytes() == before
    assert registry.resolve_tag_id("head hair") == records["hair"].id
    assert {item.kind for item in registry.for_tag("very long hair")} >= {
        SPECIFICITY,
        ENTAILMENT,
        MODIFIER_VALUE,
    }
    alias = next(item for item in registry.relationships if item.kind == IDENTITY_ALIAS)
    assert alias.source_endpoint == RelationshipEndpoint("alias_text", "head hair", "head hair")
    constraint = next(
        item for item in registry.relationships if item.source == "tag.relations.conflicts"
    )
    assert constraint.kind == SCOPED_CONSTRAINT
    assert not constraint.directed


def test_legacy_registry_can_skip_tag_name_index_without_changing_records(tmp_path, monkeypatch):
    tags, records = _tags(tmp_path)
    records["hair"].aliases = ["head hair"]
    records["short hair"].conflicts = [records["long hair"].id]

    full = KnowledgeRelationshipRegistry.from_legacy(tags)

    def unexpected_identity_names(_record):
        raise AssertionError("browse-only registry must not build tag-name index")

    monkeypatch.setattr(tags, "identity_names", unexpected_identity_names)
    browse_only = KnowledgeRelationshipRegistry.from_legacy(
        tags, build_tag_name_index=False,
    )

    assert browse_only.relationships == full.relationships
    assert browse_only.fingerprint() == full.fingerprint()
    assert any(
        item.kind == IDENTITY_ALIAS and item.source_endpoint.label == "head hair"
        for item in browse_only.relationships
    )
    assert any(item.kind == SCOPED_CONSTRAINT for item in browse_only.relationships)


def test_registry_default_tag_name_index_keeps_fallback_alias_precedence():
    first = SimpleNamespace(
        id="first", display="First", aliases=["Shared Alias"],
        parent_id="", implies=[], attributes=[], allowed_modifier_groups=None,
        conflicts=[],
    )
    second = SimpleNamespace(
        id="second", display="Second", aliases=["shared alias"],
        parent_id="", implies=[], attributes=[], allowed_modifier_groups=None,
        conflicts=[],
    )
    tags = SimpleNamespace(tags={first.id: first, second.id: second})

    indexed = KnowledgeRelationshipRegistry((), tags=tags)
    browse_only = KnowledgeRelationshipRegistry(
        (), tags=tags, build_tag_name_index=False,
    )

    assert indexed.resolve_tag_id("first") == first.id
    assert indexed.resolve_tag_id("SHARED ALIAS") == first.id
    assert browse_only.resolve_tag_id("shared alias") is None


def test_registry_adapts_category_bases_and_conflict_families(tmp_path):
    tags, records = _tags(tmp_path)
    categories = SimpleNamespace(
        categories={
            "hair_length": SimpleNamespace(
                id="hair_length",
                name="Hair Length",
                base_tag_id=records["hair"].id,
                base_tag_policy="own",
            )
        }
    )
    conflicts = ConflictRuleEngine(
        [
            ConflictRule(
                "hair_length",
                ["short hair", "long hair", "missing legacy tag"],
                scope="same_character",
                label="Hair Length",
            )
        ]
    )

    registry = KnowledgeRelationshipRegistry.from_legacy(
        tags, categories=categories, conflicts=conflicts
    )

    category = next(item for item in registry.relationships if item.kind == CATEGORY_BASE)
    assert category.source_endpoint == RelationshipEndpoint(
        "category", "hair_length", "Hair Length"
    )
    constraint = next(item for item in registry.relationships if item.source == "conflict_rule")
    assert constraint.scope == "same_character"
    assert {endpoint.kind for endpoint in constraint.endpoints} == {
        "tag",
        "unresolved_tag",
    }


def test_registry_adapts_character_source_outfit_and_tag_bridges(tmp_path):
    tags, records = _tags(tmp_path)
    source = SeriesRecord(
        "example_source",
        "Example Source",
        knowledge_tag={"tag_id": records["Example Source"].id, "status": "reviewed"},
    )
    hero = CharacterRecord(
        "example_hero",
        "Example Hero",
        series_id=source.id,
        knowledge_tag={"tag_id": records["Example Hero"].id, "status": "reviewed"},
        tag_associations=[
            {"tag": "long hair", "status": "observed", "confidence": 0.5},
            {
                "tag": "hair",
                "status": "reviewed",
                "relationship_kind": SPECIES_TRAIT,
            },
        ],
    )
    variant = CharacterRecord(
        "example_hero_form",
        "Example Hero Form",
        series_id=source.id,
        base_character_id=hero.id,
        variant_type="form",
    )
    outfit = OutfitRecord(
        "example_outfit",
        "Example Outfit",
        character_ids=[hero.id],
        series_id=source.id,
        knowledge_tag={"tag_id": records["Example Outfit"].id, "status": "reviewed"},
    )
    characters = SimpleNamespace(
        series={source.id: source},
        characters={hero.id: hero,variant.id: variant},
        outfits={outfit.id: outfit},
    )

    registry = KnowledgeRelationshipRegistry.from_legacy(
        tags, characters=characters, include_advisory=True
    )

    assert len([item for item in registry.relationships if item.kind == ENTITY_TAG]) == 3
    assert len([item for item in registry.relationships if item.kind == CHARACTER_SOURCE]) == 3
    assert len(
        [item for item in registry.relationships if item.kind == ASSOCIATED_CHARACTER]
    ) == 1
    version=next(item for item in registry.relationships if item.kind==VERSION_OF)
    assert version.source_endpoint.id==variant.id
    assert version.target_endpoints[0].id==hero.id
    assert dict(version.details)["variant_type"]=="form"
    species=[item for item in registry.relationships if item.kind==SPECIES_TRAIT]
    assert len(species)==1
    assert species[0].target_endpoints[0].id==records["hair"].id
    assert all(
        item.target_endpoints[0].id!=records["long hair"].id
        for item in species
    )
    advisory = next(
        item for item in registry.relationships if item.kind == ADVISORY_ASSOCIATION
    )
    assert not advisory.reviewed
    assert advisory.target_endpoints[0].id == records["long hair"].id


def test_registry_ids_and_queries_are_deterministic(tmp_path):
    tags, records = _tags(tmp_path)
    records["very long hair"].parent_id = records["long hair"].id

    first = KnowledgeRelationshipRegistry.from_legacy(tags)
    second = KnowledgeRelationshipRegistry.from_legacy(tags)

    assert first.relationships == second.relationships
    source = RelationshipEndpoint(
        "tag", records["very long hair"].id, "very long hair"
    )
    outgoing = first.outgoing(source, kinds=(SPECIFICITY,))
    assert len(outgoing) == 1
    assert outgoing[0].target_endpoints == (
        RelationshipEndpoint("tag", records["long hair"].id, "long hair"),
    )
