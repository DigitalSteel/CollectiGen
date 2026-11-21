from __future__ import annotations

import json
from dataclasses import replace

from core import (
    CharacterDatabase,
    ImageAnnotation,
    RelatedTagSuggestionService,
    TagDatabase,
)
from core.knowledge_relationships import (
    ADVISORY_ASSOCIATION,OTHER_APPEARANCE,SPECIES_TRAIT,
    KnowledgeRelationship,RelationshipEndpoint,
)
from core.relationship_store import RelationshipStore


class _CategoryBases:
    def __init__(self, values=()):
        self.values = dict(values)

    def effective_base_tag(self, category_id):
        base_id = self.values.get(category_id, "")
        return base_id, category_id if base_id else None, "selected" if base_id else "none"


def test_category_anchors_use_indexed_candidates_without_scanning_unrelated_tags(tmp_path):
    from types import SimpleNamespace
    from core import TagRecord
    from core.category_registry import CategoryRecord, exact_category_anchor_ids

    knowledge=TagDatabase(tmp_path/'tags.json')
    records=[
        TagRecord(id='unique',display='hair_color',category='hair'),
        TagRecord(id='duplicate-one',display='Eyes',category='eyes'),
        TagRecord(id='duplicate-two',display='eyes',category='eyes'),
        TagRecord(id='alias-only',display='Different Name',category='alias',aliases=['Alias Category']),
        TagRecord(id='cross-one',display='Shared',category='cross-one'),
        TagRecord(id='cross-two',display='shared',category='cross-two'),
    ]
    records.extend(TagRecord(id=f'unrelated-{index}',display=f'Unrelated {index}',category='hair') for index in range(1000))
    knowledge.tags={record.id:record for record in records}
    knowledge._rebuild_lookup()
    categories=SimpleNamespace(categories={record.id:record for record in (
        CategoryRecord('hair','Hair Color'), CategoryRecord('eyes','Eyes'),
        CategoryRecord('alias','Alias Category'), CategoryRecord('cross-one','Shared'),
        CategoryRecord('cross-two','Shared'),
    )})
    service=RelatedTagSuggestionService(knowledge,categories)

    class IndexedOnly(dict):
        def values(self):
            raise AssertionError('A suggestion pass must not rescan every Tag for category anchors')

    def check(expected):
        assert exact_category_anchor_ids(categories.categories.values(),records)==expected
        original=knowledge.tags
        knowledge.tags=IndexedOnly(original)
        try:
            assert service.suggest(())==()
            assert service._derived_category_anchors==expected
        finally:
            knowledge.tags=original

    check({'hair':'unique','cross-one':'cross-one','cross-two':'cross-two'})
    # Category edits are read directly; published Tag edits update the shared
    # identity index. Neither path can retain a stale per-editor anchor cache.
    categories.categories['hair'].name='New Name'
    check({'cross-one':'cross-one','cross-two':'cross-two'})
    records[0].display='new_name'
    records[2].display='Different Eyes'
    knowledge._rebuild_lookup()
    check({'hair':'unique','eyes':'duplicate-one','cross-one':'cross-one','cross-two':'cross-two'})


def _knowledge(tmp_path, *names):
    knowledge = TagDatabase(tmp_path / "tags.json")
    records = {
        name: knowledge.add_known_tag(name, category="test")
        for name in names
    }
    return knowledge, records


def test_related_tags_offer_only_independent_reviewed_facts(tmp_path):
    knowledge, records = _knowledge(
        tmp_path, "blue striped shirt", "shirt", "blue", "striped shirt"
    )
    composite = records["blue striped shirt"]
    composite.parent_id = records["shirt"].id
    composite.attributes = [records["blue"].id]
    composite.implies = [records["striped shirt"].id]

    suggestions = RelatedTagSuggestionService(knowledge).suggest([composite.display])

    assert [item.display for item in suggestions] == ["shirt", "striped shirt"]
    by_name = {item.display: item for item in suggestions}
    assert by_name["shirt"].relationship_label == "Broader Tag"
    assert by_name["striped shirt"].relationship_label == "Also Means"
    assert "blue" not in by_name
    assert by_name["shirt"].path_label == "blue striped shirt \u2192 shirt"
    assert all(item.direct and item.scope == "Image-wide" for item in suggestions)


def test_deprecated_broad_bangs_remains_a_parent_without_becoming_a_suggestion(
    tmp_path,
):
    from core.consumer_policies import ConsumerPolicyResolver,ConsumerPolicyStore
    from core.paths import DEFAULTS_DIR

    knowledge,records=_knowledge(tmp_path,"parted bangs","bangs")
    parted=records["parted bangs"]
    bangs=records["bangs"]
    del knowledge.tags[bangs.id]
    bangs.id="foundation_bangs"
    knowledge.tags[bangs.id]=bangs
    parted.parent_id=bangs.id
    knowledge._rebuild_lookup()
    policies=ConsumerPolicyResolver((
        ConsumerPolicyStore(
            DEFAULTS_DIR/"consumer_policies.json",expected_layer="default",
        ),
    ))

    service=RelatedTagSuggestionService(
        knowledge,consumer_policy_resolver=policies,
    )
    suggestions=service.suggest([parted.display])

    assert service.semantic_relationships.effective_for_tag(parted.id).parent_id==bangs.id
    assert "bangs" not in {suggestion.display for suggestion in suggestions}


def test_skull_does_not_treat_bone_as_a_broader_image_fact(tmp_path):
    knowledge, records = _knowledge(tmp_path, "skull", "bone")

    service = RelatedTagSuggestionService(knowledge)
    suggestions = service.suggest([records["skull"].display])

    assert service.semantic_relationships.effective_for_tag(
        records["skull"].id
    ).parent_id == ""
    assert "bone" not in {suggestion.display for suggestion in suggestions}


def test_exact_broad_relationship_exceptions_do_not_manufacture_second_facts(
    tmp_path,
):
    knowledge, records = _knowledge(
        tmp_path,
        "lily pad",
        "leaf",
        "reflective water",
        "reflective liquid",
        "breath",
        "steam",
        "eyewear on head",
        "object on head",
    )
    service = RelatedTagSuggestionService(knowledge)

    for specific, broader in (
        ("lily pad", "leaf"),
        ("reflective water", "reflective liquid"),
        ("breath", "steam"),
        ("eyewear on head", "object on head"),
    ):
        assert service.semantic_relationships.effective_for_tag(
            records[specific].id
        ).parent_id == records[broader].id
        suggestions = service.suggest([records[specific].display])
        assert broader not in {
            suggestion.display for suggestion in suggestions
        }


def test_firefly_taxonomy_does_not_expand_to_broader_animal_facts(tmp_path):
    knowledge, records = _knowledge(
        tmp_path, "firefly", "beetle", "insect", "animal"
    )
    service = RelatedTagSuggestionService(knowledge)

    assert service.semantic_relationships.effective_for_tag(
        records["firefly"].id
    ).parent_id == records["beetle"].id
    assert service.semantic_relationships.effective_for_tag(
        records["beetle"].id
    ).parent_id == records["insect"].id
    assert service.semantic_relationships.effective_for_tag(
        records["insect"].id
    ).parent_id == records["animal"].id

    suggestions = service.suggest([records["firefly"].display], max_depth=3)

    assert {"beetle", "insect", "animal"}.isdisjoint(
        suggestion.display for suggestion in suggestions
    )
    beetle_suggestions = {
        suggestion.display
        for suggestion in service.suggest(
            [records["beetle"].display], max_depth=2,
        )
    }
    assert "insect" in beetle_suggestions
    assert "animal" not in beetle_suggestions


def test_bug_and_insect_paths_do_not_manufacture_animal_facts(tmp_path):
    from core.fact_expansion_policy import DeterministicFactExpansionPolicy

    knowledge, records = _knowledge(
        tmp_path, "bug", "insect", "butterfly", "yellow butterfly", "animal"
    )
    service = RelatedTagSuggestionService(knowledge)
    safe_add = DeterministicFactExpansionPolicy(enabled=True, max_depth=3)

    # Keep the exact taxonomy, including useful intermediate suggestions.
    for specific, broader in (
        ("bug", "animal"),
        ("insect", "animal"),
        ("butterfly", "insect"),
        ("yellow butterfly", "butterfly"),
    ):
        assert service.semantic_relationships.effective_for_tag(
            records[specific].id
        ).parent_id == records[broader].id

    for confirmed in (
        ["bug"],
        ["insect"],
        ["butterfly"],
        ["yellow butterfly"],
        ["bug", "insect", "butterfly", "yellow butterfly"],
    ):
        annotation = ImageAnnotation("synthetic.png")
        annotation.sdxl_tags = list(confirmed)
        before = annotation.to_dict()
        suggestions = service.suggest(confirmed, annotation=annotation, max_depth=3)
        assert "animal" not in {item.display for item in suggestions}, confirmed
        assert "animal" not in {item.display for item in safe_add.eligible(suggestions)}
        assert annotation.to_dict() == before

    annotation = ImageAnnotation("synthetic.png")
    annotation.sdxl_tags = ["bug", "insect", "animal"]
    before = annotation.to_dict()
    service.suggest(annotation.sdxl_tags, annotation=annotation, max_depth=3)
    assert annotation.to_dict() == before  # Never prune an already-confirmed fact.

    assert "insect" in {
        item.display for item in service.suggest(["butterfly"], max_depth=3)
    }


def test_related_tags_do_not_offer_canonical_or_inline_modifier_fragments(
    tmp_path,
):
    from core import CategoryRegistry
    from core.knowledge_relationships import (
        MODIFIER_VALUE,
        KnowledgeRelationship,
        RelationshipEndpoint,
    )
    from core.paths import DEFAULTS_DIR

    knowledge, records = _knowledge(
        tmp_path, "white flower", "flower", "white", "stale color"
    )
    composite = records["white flower"]
    flower = records["flower"]
    white = records["white"]
    stale = records["stale color"]
    white.category = stale.category = "modifier_color"
    composite.parent_id = flower.id
    composite.attributes = [stale.id]
    user_path = tmp_path / "relationships.json"
    relationship = KnowledgeRelationship(
        "modifier.white_flower.color",
        MODIFIER_VALUE,
        (
            RelationshipEndpoint("tag", composite.id, composite.display),
            RelationshipEndpoint("tag", white.id, white.display),
        ),
        details=(("modifier_dimension_id", "modifier_color"),),
    )
    user_path.write_text(
        json.dumps(
            {"schema_version": 2, "relationships": [relationship.to_dict()]}
        )
        + "\n",
        encoding="utf-8",
    )
    categories = CategoryRegistry(
        DEFAULTS_DIR / "categories.json", tmp_path / "categories.json"
    )
    suggestions = RelatedTagSuggestionService(knowledge, categories).suggest(
        [composite.display]
    )

    assert [item.display for item in suggestions] == ["flower"]
    assert suggestions[0].relationship_label == "Broader Tag"
    assert not {"white", "stale color"} & {
        item.display for item in suggestions
    }


def test_related_tags_do_not_revive_inline_modifier_fragments_when_relationships_are_damaged(
    tmp_path,
):
    knowledge, records = _knowledge(tmp_path, "colored hoodie", "blue")
    records["colored hoodie"].attributes = [records["blue"].id]
    (tmp_path / "relationships.json").write_text("{damaged", encoding="utf-8")

    service = RelatedTagSuggestionService(knowledge)
    suggestions = service.suggest([records["colored hoodie"].display])

    assert suggestions == ()
    assert service.semantic_relationship_error


def test_related_tags_suppress_inherited_category_base_but_keep_explicit_broader_paths(tmp_path):
    from core.tag_semantic_relationships import TagSemanticRelationshipService

    knowledge, records = _knowledge(
        tmp_path, "blue striped shirt", "striped shirt", "shirt", "clothing"
    )
    composite = records["blue striped shirt"]
    composite.category = "striped_shirts"
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["striped shirt"].parent_id = records["shirt"].id
    records["shirt"].implies = [records["clothing"].id]
    categories = _CategoryBases({"striped_shirts": records["striped shirt"].id})
    semantic_relationships = TagSemanticRelationshipService(
        knowledge,
        default_path=tmp_path / "default-relationships.json",
        user_path=tmp_path / "relationships.json",
    )

    suggestions = RelatedTagSuggestionService(
        knowledge,
        categories,
        semantic_relationships=semantic_relationships,
    ).suggest([composite.display], max_depth=2)

    by_name = {item.display: item for item in suggestions}
    assert "striped shirt" not in by_name
    assert by_name["shirt"].relationship_label == "Broader Tag"
    assert by_name["shirt"].support_label == "Direct"
    assert by_name["clothing"].relationship_label == "Broader Tag \u2192 Also Means"


def test_usually_related_is_visible_for_review_but_never_fact_expands(tmp_path):
    knowledge,records=_knowledge(tmp_path,"sun hat","sunlight","outdoors")
    advisory=KnowledgeRelationship(
        "advisory.sun-hat.sunlight",ADVISORY_ASSOCIATION,(
            RelationshipEndpoint("tag",records["sun hat"].id,"sun hat"),
            RelationshipEndpoint("tag",records["sunlight"].id,"sunlight"),
        ),directed=False,scope="advisory",reviewed=True,source="test",layer="user",
    )
    records["sunlight"].parent_id=records["outdoors"].id
    store=RelationshipStore(tmp_path/"relationships.json")
    store.replace((advisory,)); store.save_verified()

    suggestions=RelatedTagSuggestionService(knowledge).suggest(["sun hat"])
    by_name={item.display:item for item in suggestions}
    assert by_name["sunlight"].relationship_label=="Usually Related — Review Only"
    assert by_name["sunlight"].applicability_label=="Review only"
    assert by_name["sunlight"].policy_permits_review
    assert not by_name["sunlight"].policy_permits_fact_expansion
    assert "outdoors" not in by_name


def test_related_tags_use_canonical_category_base_over_stale_projection(tmp_path):
    from core import CategoryRegistry
    from core.category_base_relationships import category_base_relationship_id
    from core.knowledge_relationships import CATEGORY_BASE

    knowledge,records=_knowledge(
        tmp_path,"specific item","projected base","canonical base",
    )
    for record in records.values():record.category="family"
    defaults=tmp_path/"defaults"; defaults.mkdir()
    (defaults/"categories.json").write_text(json.dumps({
        "schema_version":2,
        "categories":[{
            "id":"family","name":"Family",
            "base_tag_id":records["projected base"].id,
            "base_tag_policy":"own",
        }],
    }),encoding="utf-8")
    categories=CategoryRegistry(
        defaults/"categories.json",tmp_path/"categories.json",
    )
    canonical=KnowledgeRelationship(
        id=category_base_relationship_id("family"),kind=CATEGORY_BASE,
        endpoints=(
            RelationshipEndpoint("category","family","Family"),
            RelationshipEndpoint(
                "tag",records["canonical base"].id,
                records["canonical base"].display,
            ),
        ),
        directed=True,scope="organization",reviewed=True,
        source="test",details=(("policy","own"),),layer="user",
    )
    store=RelationshipStore(tmp_path/"relationships.json")
    store.replace((canonical,)); store.save_verified()

    suggestions=RelatedTagSuggestionService(
        knowledge,categories,
    ).suggest([records["specific item"].display])

    assert suggestions==()

    disabled=replace(
        canonical,disabled=True,details=(("policy","none"),),
    )
    store.replace((disabled,)); store.save_verified()
    categories=CategoryRegistry(
        defaults/"categories.json",tmp_path/"categories.json",
    )
    assert RelatedTagSuggestionService(
        knowledge,categories,
    ).suggest([records["specific item"].display])==()


def test_related_tags_deduplicate_aliases_cycles_and_current_tags(tmp_path):
    knowledge, records = _knowledge(tmp_path, "specific", "base", "shared")
    records["specific"].aliases = ["specific alias"]
    knowledge._rebuild_lookup()
    records["specific"].parent_id = records["base"].id
    records["specific"].implies = [records["shared"].id]
    records["base"].implies = [records["shared"].id]
    records["shared"].implies = [records["specific"].id]

    suggestions = RelatedTagSuggestionService(knowledge).suggest(
        ["specific", "specific alias", "base"],
        max_results=1,
    )

    assert len(suggestions) == 1
    assert suggestions[0].display == "shared"
    assert suggestions[0].direct


def test_related_tags_preserve_structured_image_group_destinations(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "wide composition",
        "composition",
        "city street",
        "street",
        "oil painting",
        "painting",
        "red prop",
        "prop",
    )
    for specific, base in (
        ("wide composition", "composition"),
        ("city street", "street"),
        ("oil painting", "painting"),
        ("red prop", "prop"),
    ):
        records[specific].parent_id = records[base].id
    annotation = ImageAnnotation("sample.png")
    annotation.global_tags["composition"] = ["wide composition"]
    annotation.scene["location"] = ["city street"]
    annotation.visual_style.style_tags = ["oil painting"]
    annotation.custom_groups["foreground props"] = ["red prop"]

    suggestions = RelatedTagSuggestionService(knowledge).suggest(
        [],
        annotation=annotation,
    )

    by_name = {item.display: item for item in suggestions}
    assert (
        by_name["composition"].owner_kind,
        by_name["composition"].owner_group,
        by_name["composition"].scope,
    ) == ("global", "composition", "Image \u2014 Global \u2014 Composition")
    assert (
        by_name["street"].owner_kind,
        by_name["street"].owner_group,
        by_name["street"].scope,
    ) == ("scene", "location", "Image \u2014 Scene \u2014 Location")
    assert (
        by_name["painting"].owner_kind,
        by_name["painting"].owner_group,
        by_name["painting"].scope,
    ) == ("visual_style", "style_tags", "Image \u2014 Visual Style")
    assert (
        by_name["prop"].owner_kind,
        by_name["prop"].owner_group,
        by_name["prop"].scope,
    ) == (
        "custom_group",
        "foreground props",
        "Image \u2014 Custom \u2014 Foreground Props",
    )
    assert all(not item.owner_id for item in suggestions)

    filtered = RelatedTagSuggestionService(knowledge).suggest(
        [],
        annotation=annotation,
        relationship_roots=("city street",),
    )
    assert [(item.display, item.owner_kind, item.owner_group) for item in filtered] == [
        ("street", "scene", "location")
    ]

    annotation.sdxl_tags = ["street"]
    deduplicated = RelatedTagSuggestionService(knowledge).suggest(
        [],
        annotation=annotation,
    )
    assert "street" not in {item.display for item in deduplicated}


def test_related_tags_explain_absence_rejection_and_conflict_blocks(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "specific",
        "absent",
        "rejected",
        "conflicting",
        "current conflict",
    )
    records["specific"].implies = [
        records["absent"].id,
        records["rejected"].id,
        records["conflicting"].id,
    ]
    records["conflicting"].conflicts = [records["current conflict"].id]

    suggestions = RelatedTagSuggestionService(knowledge).suggest(
        ["specific", "current conflict"],
        confirmed_absent=["absent"],
        rejected_tags=[records["rejected"].id],
    )

    by_name = {item.display: item for item in suggestions}
    assert by_name["absent"].blocked_reason == "Confirmed absent on this image"
    assert by_name["rejected"].blocked_reason == "Previously rejected for this image"
    assert by_name["conflicting"].blocked_reason == (
        "Conflicts with confirmed tag: current conflict"
    )
    assert by_name["conflicting"].conflict_tag_ids == (
        records["current conflict"].id,
    )
    assert not any(item.eligible for item in suggestions)


def test_related_tags_use_canonical_constraint_scope_over_inline_projection(
    tmp_path,
):
    from core.constraint_resolver import EffectiveConstraintResolver
    from core.knowledge_relationships import (
        SCOPED_CONSTRAINT,
        KnowledgeRelationship,
        KnowledgeRelationshipRegistry,
        RelationshipEndpoint,
    )
    from core.relationship_evaluator import RelationshipEvaluator

    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
        "red shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["shirt"].conflicts = [records["red shirt"].id]
    relationship = KnowledgeRelationship(
        id="shirt.finish.contrary",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", records["shirt"].id, "shirt"),
            RelationshipEndpoint("tag", records["red shirt"].id, "red shirt"),
        ),
        directed=False,
        scope="same_object",
        details=(("compatibility_projection", "tag.relations.conflicts"),),
    )
    resolver = EffectiveConstraintResolver(
        knowledge,
        RelationshipEvaluator(
            KnowledgeRelationshipRegistry([relationship], tags=knowledge)
        ),
    )
    image_wide = RelatedTagSuggestionService(
        knowledge,
        constraint_resolver=resolver,
    ).suggest(["blue striped shirt","red shirt"])
    annotation = ImageAnnotation("sample.png")
    clean = annotation.add_object(
        identity_tag_id=records["blue striped shirt"].id,
        identity_tag=records["blue striped shirt"].display,
    )
    conflict = annotation.add_object(
        identity_tag_id=records["blue striped shirt"].id,
        identity_tag=records["blue striped shirt"].display,
    )
    conflict.tags = ["red shirt"]
    scoped = RelatedTagSuggestionService(
        knowledge,
        constraint_resolver=resolver,
    ).suggest([], annotation=annotation)

    assert next(item for item in image_wide if item.display == "shirt").eligible
    by_owner = {
        item.owner_id: item
        for item in scoped
        if item.display == "shirt"
    }
    assert by_owner[clean.id].eligible
    assert by_owner[conflict.id].blocked_reason == (
        "Conflicts with confirmed tag: red shirt"
    )


def _reviewed_character_relationships(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "Example Work",
        "Example Hero",
        "Example Rival",
        "Example Hero (winter)",
        "current conflict",
    )
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    source = characters.add_series("Example Work")
    hero = characters.add_character("Example Hero", series_id=source.id)
    rival = characters.add_character("Example Rival", series_id=source.id)
    outfit = characters.add_outfit(
        "Example Hero (winter)",
        character_ids=[hero.id],
        series_id=source.id,
    )
    source.knowledge_tag = {
        "tag_id": records["Example Work"].id,
        "status": "reviewed",
    }
    hero.knowledge_tag = {
        "tag_id": records["Example Hero"].id,
        "status": "reviewed",
    }
    rival.knowledge_tag = {
        "tag_id": records["Example Rival"].id,
        "status": "reviewed",
    }
    outfit.knowledge_tag = {
        "tag_id": records["Example Hero (winter)"].id,
        "status": "reviewed",
    }
    return knowledge, records, characters, source, hero, rival, outfit


def test_related_tags_preserve_character_and_outfit_owner_scope(tmp_path):
    (
        knowledge,
        records,
        characters,
        _source,
        hero,
        _rival,
        outfit,
    ) = _reviewed_character_relationships(tmp_path)
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(character_id=hero.id)
    assignment.outfit_ids = [outfit.id]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    by_name = {item.display: item for item in suggestions}
    assert set(by_name) == {
        "Example Hero",
        "Example Hero (winter)",
        "Example Work",
    }
    assert all(
        item.owner_id == assignment.id
        and item.scope == "Character 1 \u2014 Example Hero \u2014 Example Work"
        and item.source == "Reviewed Character Knowledge"
        for item in suggestions
    )
    assert by_name["Example Hero"].owner_group == "other"
    assert by_name["Example Work"].relationship_label == (
        "Reviewed Character Source"
    )
    assert by_name["Example Hero (winter)"].owner_group == "clothing"
    assert by_name["Example Hero (winter)"].path_label == (
        "Example Hero \u2192 Example Hero (winter)"
    )
    assert records["Example Hero"].id in by_name["Example Work"].path_ids


def test_canonical_species_and_other_appearance_relationships_only_suggest_review(tmp_path):
    (
        knowledge,records,characters,_source,hero,_rival,outfit,
    )=_reviewed_character_relationships(tmp_path)
    dragon=knowledge.add_known_tag("dragon",category="test")
    character_work_tag=knowledge.add_known_tag("Character Other Work",category="test")
    outfit_work_tag=knowledge.add_known_tag("Outfit Other Work",category="test")
    knowledge.save()
    character_work=characters.add_series("Character Other Work")
    outfit_work=characters.add_series("Outfit Other Work")
    character_work.knowledge_tag={"tag_id":character_work_tag.id,"status":"reviewed"}
    outfit_work.knowledge_tag={"tag_id":outfit_work_tag.id,"status":"reviewed"}
    characters.save()
    relationships=(
        KnowledgeRelationship(
            "hero_species",SPECIES_TRAIT,
            (RelationshipEndpoint("character",hero.id),RelationshipEndpoint("tag",dragon.id)),
            scope="same_character",source="test",layer="user",
        ),
        KnowledgeRelationship(
            "hero_other_work",OTHER_APPEARANCE,
            (RelationshipEndpoint("character",hero.id),RelationshipEndpoint("character_source",character_work.id)),
            source="test",layer="user",
        ),
        KnowledgeRelationship(
            "outfit_other_work",OTHER_APPEARANCE,
            (RelationshipEndpoint("outfit",outfit.id),RelationshipEndpoint("character_source",outfit_work.id)),
            source="test",layer="user",
        ),
    )
    store=RelationshipStore(characters.relationship_path)
    store.replace(relationships)
    characters.relationship_path.write_text(
        json.dumps(store.payload())+"\n",encoding="utf-8",
    )
    characters.load()

    character_annotation=ImageAnnotation("character.png")
    character_assignment=character_annotation.add_character(character_id=hero.id)
    character_suggestions=RelatedTagSuggestionService(
        knowledge,characters=characters,
    ).suggest([],annotation=character_annotation)
    by_name={item.display:item for item in character_suggestions}
    assert by_name["dragon"].relationship_label=="Reviewed Species / Trait"
    assert by_name["dragon"].owner_group=="appearance"
    assert by_name["Character Other Work"].relationship_label=="Reviewed Other Appearance"
    assert by_name["Character Other Work"].owner_id==character_assignment.id
    assert not character_annotation.characters[0].tags["appearance"]

    outfit_annotation=ImageAnnotation("outfit.png")
    outfit_assignment=outfit_annotation.add_character(role="subject")
    outfit_assignment.outfit_ids=[outfit.id]
    outfit_suggestions=RelatedTagSuggestionService(
        knowledge,characters=characters,
    ).suggest([],annotation=outfit_annotation)
    outfit_other=next(
        item for item in outfit_suggestions if item.display=="Outfit Other Work"
    )
    assert outfit_other.relationship_label=="Reviewed Other Appearance"
    assert outfit_other.owner_id==outfit_assignment.id


def test_related_tags_suppress_character_facts_already_confirmed_image_wide(
    tmp_path,
):
    (
        knowledge,
        records,
        characters,
        _source,
        hero,
        _rival,
        outfit,
    ) = _reviewed_character_relationships(tmp_path)
    records["Example Hero"].aliases = ["example hero alias"]
    records["Example Work"].aliases = ["example work alias"]
    records["Example Hero (winter)"].aliases = ["winter hero alias"]
    knowledge._rebuild_lookup()
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(character_id=hero.id)
    assignment.outfit_ids = [outfit.id]
    annotation.sdxl_tags = [
        "example hero alias",
        "example work alias",
        "winter hero alias",
    ]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    assert not {
        "Example Hero",
        "Example Work",
        "Example Hero (winter)",
    } & {item.display for item in suggestions}


def test_image_wide_outfit_tag_still_supports_missing_owner_scoped_source(
    tmp_path,
):
    (
        knowledge,
        records,
        characters,
        _source,
        _hero,
        _rival,
        outfit,
    ) = _reviewed_character_relationships(tmp_path)
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(role="subject")
    assignment.outfit_ids = [outfit.id]
    annotation.sdxl_tags = [records["Example Hero (winter)"].display]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    assert [item.display for item in suggestions] == ["Example Work"]
    assert suggestions[0].owner_id == assignment.id
    assert suggestions[0].relationship_label == "Reviewed Character Source"


def test_related_tags_keep_equal_targets_separate_by_character_owner(tmp_path):
    (
        knowledge,
        records,
        characters,
        _source,
        hero,
        rival,
        _outfit,
    ) = _reviewed_character_relationships(tmp_path)
    records["Example Work"].conflicts = [records["current conflict"].id]
    annotation = ImageAnnotation("sample.png")
    hero_assignment = annotation.add_character(character_id=hero.id)
    rival_assignment = annotation.add_character(character_id=rival.id)
    rival_assignment.tags["other"] = ["current conflict"]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)
    source_suggestions = [
        item for item in suggestions if item.display == "Example Work"
    ]

    assert len(source_suggestions) == 2
    by_owner = {item.owner_id: item for item in source_suggestions}
    assert by_owner[hero_assignment.id].eligible
    assert by_owner[rival_assignment.id].blocked_reason == (
        "Conflicts with confirmed tag: current conflict"
    )


def test_related_tags_preserve_character_semantic_group_and_owner_conflicts(
    tmp_path,
):
    knowledge, records = _knowledge(
        tmp_path,
        "large breasts",
        "breasts",
        "blue striped shirt",
        "shirt",
        "current conflict",
    )
    records["large breasts"].parent_id = records["breasts"].id
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["breasts"].conflicts = [records["current conflict"].id]
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    annotation = ImageAnnotation("sample.png")
    subject = annotation.add_character(role="subject")
    subject.tags["appearance"] = ["large breasts"]
    subject.tags["clothing"] = ["blue striped shirt"]
    rival = annotation.add_character(role="rival")
    rival.tags["appearance"] = ["large breasts"]
    rival.tags["other"] = ["current conflict"]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    breast_suggestions = [
        item for item in suggestions if item.display == "breasts"
    ]
    assert len(breast_suggestions) == 2
    by_owner = {item.owner_id: item for item in breast_suggestions}
    assert by_owner[subject.id].eligible
    assert by_owner[subject.id].owner_group == "appearance"
    assert by_owner[subject.id].scope == (
        "Character 1 \u2014 Subject \u2014 Appearance"
    )
    assert by_owner[subject.id].source == "Reviewed System Knowledge"
    assert by_owner[rival.id].owner_group == "appearance"
    assert by_owner[rival.id].blocked_reason == (
        "Conflicts with confirmed tag: current conflict"
    )
    shirt = next(item for item in suggestions if item.display == "shirt")
    assert shirt.owner_id == subject.id
    assert shirt.owner_group == "clothing"
    assert shirt.scope == "Character 1 \u2014 Subject \u2014 Clothing"

    filtered = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest(
        [],
        annotation=annotation,
        relationship_roots=("blue striped shirt",),
    )
    assert [(item.display, item.owner_id, item.owner_group) for item in filtered] == [
        ("shirt", subject.id, "clothing")
    ]


def test_related_tags_do_not_repeat_a_target_already_on_the_same_character(
    tmp_path,
):
    knowledge, records = _knowledge(tmp_path, "large breasts", "breasts")
    records["large breasts"].parent_id = records["breasts"].id
    characters = CharacterDatabase(tmp_path / "characters")
    characters.load()
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(role="subject")
    assignment.tags["appearance"] = ["large breasts"]
    assignment.tags["other"] = ["breasts"]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    assert not any(item.display == "breasts" for item in suggestions)


def test_object_related_tags_keep_exact_assignment_ownership_and_conflicts(tmp_path):
    knowledge, records = _knowledge(
        tmp_path,
        "blue striped shirt",
        "shirt",
        "red shirt",
    )
    records["blue striped shirt"].parent_id = records["shirt"].id
    records["shirt"].conflicts = [records["red shirt"].id]
    annotation = ImageAnnotation("sample.png")
    first = annotation.add_object(
        identity_tag_id=records["blue striped shirt"].id,
        identity_tag=records["blue striped shirt"].display,
    )
    second = annotation.add_object(
        identity_tag_id=records["blue striped shirt"].id,
        identity_tag=records["blue striped shirt"].display,
    )
    second.tags = ["red shirt"]

    suggestions = RelatedTagSuggestionService(knowledge).suggest(
        [], annotation=annotation
    )

    shirt_suggestions = [
        item for item in suggestions if item.display == "shirt"
    ]
    assert len(shirt_suggestions) == 2
    by_owner = {item.owner_id: item for item in shirt_suggestions}
    assert by_owner[first.id].eligible
    assert by_owner[first.id].owner_kind == "object"
    assert by_owner[first.id].owner_group == "tags"
    assert by_owner[first.id].scope == "Object 1 \u2014 blue striped shirt"
    assert by_owner[second.id].blocked_reason == (
        "Conflicts with confirmed tag: red shirt"
    )


def test_related_tags_require_reviewed_links_and_block_wrong_outfit_owner(tmp_path):
    (
        knowledge,
        _records,
        characters,
        _source,
        _hero,
        rival,
        outfit,
    ) = _reviewed_character_relationships(tmp_path)
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(character_id=rival.id)
    assignment.outfit_ids = [outfit.id]
    rival.series_id = ""
    rival.knowledge_tag["status"] = "suggested"

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    by_name = {item.display: item for item in suggestions}
    assert "Example Rival" not in by_name
    assert by_name["Example Hero (winter)"].blocked_reason == (
        "Assigned outfit is not reviewed for this character"
    )
    assert by_name["Example Work"].blocked_reason == (
        "Assigned outfit is not reviewed for this character"
    )


def test_related_outfit_assignment_can_explain_its_reviewed_source_without_owner_guessing(
    tmp_path,
):
    (
        knowledge,
        _records,
        characters,
        _source,
        _hero,
        _rival,
        outfit,
    ) = _reviewed_character_relationships(tmp_path)
    annotation = ImageAnnotation("sample.png")
    assignment = annotation.add_character(role="unidentified")
    assignment.outfit_ids = [outfit.id]

    suggestions = RelatedTagSuggestionService(
        knowledge, characters=characters
    ).suggest([], annotation=annotation)

    by_name = {item.display: item for item in suggestions}
    assert set(by_name) == {"Example Hero (winter)", "Example Work"}
    assert by_name["Example Work"].path_label == (
        "Example Hero (winter) \u2192 Example Work"
    )
    assert by_name["Example Work"].scope == (
        "Character 1 \u2014 Unidentified"
    )
