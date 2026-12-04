"""Synthetic ownership and coverage checks for detached setup suggestions."""
import json
import os
from dataclasses import replace
from pathlib import Path
from threading import Barrier, Lock, enumerate as active_threads, get_ident
from types import SimpleNamespace

import pytest

from core.annotation import CharacterAnnotation, ImageAnnotation
from core.character_database import CharacterRecord, OutfitRecord
from core.dataset_index import DatasetIndex
import core.generation_character_suggestions as suggestion_module
from core.generation_character_suggestions import (
    SuggestionFocus, SuggestionImage, SuggestionSourceRef, load_suggestion_sources,
    recheck_suggestion_preview_source, recheck_suggestion_sources,
    suggest_character_outfit_setup,
    suggestion_focus_options, reviewed_look_alternatives,
    saved_owner_setup_details,
)
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT, SPECIFICITY, KnowledgeRelationship,
    KnowledgeRelationshipRegistry, RelationshipEndpoint,
)
from core.library_storage import (
    LibraryStorageInspector, WINDOWS_FILE_ATTRIBUTE_OFFLINE,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,
)
from core.relationship_evaluator import RelationshipEvaluator


def image(name, *, characters=(), tags=(), description=(), sha=None,
          library="library-a", state="current"):
    annotation = ImageAnnotation(image=name, characters=list(characters),
                                 sdxl_tags=list(tags), plain_language=list(description))
    return SuggestionImage(sha or name, library, name, annotation, state)


def report(owner_kind, owner_id, images, **kwargs):
    return suggest_character_outfit_setup(
        owner_kind, owner_id, images,
        included_library_ids=("library-a",),
        representative_names=("Selene",) if owner_kind == "character" else ("Winter coat",),
        **kwargs,
    )


def candidate(result, text, source_type):
    return next(row for row in result.suggestions
                if row.text == text and row.source_type == source_type)


def test_saved_owner_details_keep_authored_sources_separate_from_image_support():
    character = CharacterRecord(
        "character-a", "Selene", sdxl_tags=["silver hair", "silver hair"],
        plain_language=["Silver-haired traveler beside a lake"],
        original_style_tags=["watercolor"],
    )
    outfit = OutfitRecord(
        "outfit-a", "Travel Coat", sdxl_tags=["blue travel coat"],
        plain_language=["Embroidered sleeves in winter"], style_tags=["soft lighting"],
    )
    assert [(row.kind, row.text, row.source) for row in
            saved_owner_setup_details("character", character)] == [
        ("character", "silver hair", "Saved tag"),
        ("other", "Silver-haired traveler beside a lake", "Saved description"),
        ("style", "watercolor", "Saved style tag"),
    ]
    assert [(row.kind, row.text, row.source) for row in
            saved_owner_setup_details("outfit", outfit)] == [
        ("outfit", "blue travel coat", "Saved tag"),
        ("other", "Embroidered sleeves in winter", "Saved description"),
        ("style", "soft lighting", "Saved style tag"),
    ]


def _look_evaluator(**changes):
    constraint = KnowledgeRelationship(
        "hair.length", SCOPED_CONSTRAINT,
        (RelationshipEndpoint("tag", "short", "short hair"),
         RelationshipEndpoint("tag", "long", "long hair")),
        directed=False, scope="same_character", label="Hair length",
    )
    constraint = replace(constraint, **changes)
    refinement = KnowledgeRelationship(
        "hair.very_long", SPECIFICITY,
        (RelationshipEndpoint("tag", "very_long", "very long hair"),
         RelationshipEndpoint("tag", "long", "long hair")),
        scope="same_character",
    )
    return RelationshipEvaluator(KnowledgeRelationshipRegistry((constraint, refinement)))


def _look_owner(*details, slot=1, owner="selene", outfits=(), group="appearance"):
    return CharacterAnnotation(slot=slot, character_id=owner, outfit_ids=list(outfits),
                               tags={group: list(details)})


def _look_groups(images, *, owner_kind="character", owner_id="selene", evaluator=None,
                 **kwargs):
    return reviewed_look_alternatives(
        owner_kind, owner_id, images, included_library_ids=("library-a",),
        evaluator=evaluator or _look_evaluator(), qualified_relationship_ids=("hair.length",),
        **kwargs,
    )


@pytest.mark.parametrize("same_image", (False, True))
def test_reviewed_alternatives_compare_owner_occurrences_not_flattened_images(same_image):
    short = _look_owner("short hair")
    long = _look_owner("long hair", "very long hair", slot=2)
    sources = ((image("both", characters=(short, long), description=("Two shown looks",)),) if same_image else
               (image("short", characters=(short,)), image("long", characters=(long,))))
    before = tuple(row.annotation.to_dict() for row in sources)
    group, = _look_groups(sources)
    assert group.relationship_id == "hair.length"
    assert group.label == "Hair length"
    assert [(branch.root_id, branch.supporting_images) for branch in group.branches] == [
        ("short", 1), ("long", 1),
    ]
    assert group.unresolved_images == 0
    focused = report("character", "selene", sources,
                     focus=SuggestionFocus("reviewed_branch", "long", "hair.length"),
                     evaluator=_look_evaluator(), qualified_relationship_ids=("hair.length",))
    assert focused.eligible_images == 1
    assert {row.text for row in focused.suggestions if row.source_type == "owner_tag"} == {
        "long hair", "very long hair",
    }
    if same_image:
        assert candidate(focused, "Two shown looks", "description").kind == "other"
    assert tuple(row.annotation.to_dict() for row in sources) == before


def test_reviewed_alternatives_do_not_invent_opposites_or_split_refinements():
    assert _look_groups((
        image("long", characters=(_look_owner("long hair"),)),
        image("very-long", characters=(_look_owner("very long hair"),)),
        image("unknown", characters=(_look_owner("blue eyes"),)),
    )) == ()
    assert _look_groups((
        image("short", characters=(_look_owner("short hair"),)),
        image("other", characters=(_look_owner("long hair", owner="mira"),)),
        image("global", tags=("Selene", "long hair"), description=("long hair",)),
    )) == ()
    assert _look_groups((image("two-subjects", characters=(
        _look_owner("short hair"), _look_owner("long hair", owner="mira", slot=2),
    )),)) == ()


def test_reviewed_alternatives_count_conflicting_occurrence_without_using_it():
    sources = (
        image("short", characters=(_look_owner("short hair"),)),
        image("long", characters=(_look_owner("long hair"),)),
        image("contradictory", characters=(_look_owner("short hair", "long hair"),)),
    )
    group, = _look_groups(sources)
    assert group.unresolved_images == 1
    assert [branch.supporting_images for branch in group.branches] == [1, 1]
    focused = report("character", "selene", sources,
                     focus=SuggestionFocus("reviewed_branch", "short", "hair.length"),
                     evaluator=_look_evaluator(), qualified_relationship_ids=("hair.length",))
    assert focused.eligible_images == 1


@pytest.mark.parametrize("accepted", ("hair.length", {"rule_id": "legacy-hair"},
                                      {"id": "other-accepted-rule"}))
def test_reviewed_alternatives_conservatively_exclude_accepted_exception_images(accepted):
    accepted_image = image("accepted", characters=(_look_owner("short hair"),))
    accepted_image.annotation.source["accepted_conflict_rules"] = [accepted]
    sources = (
        image("short", characters=(_look_owner("short hair"),)),
        image("long", characters=(_look_owner("long hair"),)), accepted_image,
    )
    group, = _look_groups(sources)
    assert group.unresolved_images == 1
    assert [branch.supporting_images for branch in group.branches] == [1, 1]
    focused = report("character", "selene", sources,
                     focus=SuggestionFocus("reviewed_branch", "short", "hair.length"),
                     evaluator=_look_evaluator(), qualified_relationship_ids=("hair.length",))
    assert focused.eligible_images == 1


def test_reviewed_outfit_alternatives_keep_shared_wearers_and_skip_ambiguous_outfits():
    sources = (
        image("first", characters=(_look_owner("short hair", outfits=("coat",), group="clothing"),)),
        image("second", characters=(_look_owner("long hair", owner="mira", outfits=("coat",),
                                                group="clothing"),)),
        image("ambiguous", characters=(_look_owner("short hair", outfits=("coat", "dress"),
                                                   group="clothing"),)),
        image("appearance", characters=(_look_owner("short hair", outfits=("coat",)),)),
    )
    group, = _look_groups(sources, owner_kind="outfit", owner_id="coat")
    assert group.unresolved_images == 1
    assert [branch.supporting_images for branch in group.branches] == [1, 1]
    focused = report("outfit", "coat", sources,
                     focus=SuggestionFocus("reviewed_branch", "short", "hair.length"),
                     evaluator=_look_evaluator(), qualified_relationship_ids=("hair.length",))
    assert focused.eligible_images == 1


def test_reviewed_alternatives_deduplicate_support_and_ignore_unavailable_or_unchecked_sources():
    short = _look_owner("short hair")
    sources = (
        image("first", characters=(short,), sha="same"),
        image("copy", characters=(short,), sha="same"),
        image("stale", characters=(short,), state="stale"),
        image("other-library", characters=(short,), library="library-b"),
        image("long", characters=(_look_owner("long hair"),)),
    )
    group, = _look_groups(sources)
    assert [branch.supporting_images for branch in group.branches] == [1, 1]
    assert group.branches[0].examples == ("first",)


def test_reviewed_alternatives_keep_divergent_same_identity_unresolved():
    sources = (
        image("copy-short", characters=(_look_owner("short hair"),), sha="same"),
        image("copy-long", characters=(_look_owner("long hair"),), sha="same"),
        image("clean-short", characters=(_look_owner("short hair"),)),
        image("clean-long", characters=(_look_owner("long hair"),)),
    )
    group, = _look_groups(sources)
    assert [branch.supporting_images for branch in group.branches] == [1, 1]
    assert group.unresolved_images == 1


@pytest.mark.parametrize("changes", (
    {"reviewed": False}, {"disabled": True}, {"scope": "image"},
    {"extras": {"allow_when": {"logic": "any", "conditions": [
        {"kind": "reviewed_exception_tags", "tag_ids": ["exception"]},
    ]}}},
    {"endpoints": (RelationshipEndpoint("tag", "long"), RelationshipEndpoint("tag", "very_long"))},
))
def test_reviewed_alternatives_refuse_unqualified_or_nested_constraints(changes):
    evaluator = _look_evaluator(**changes)
    sources = (image("short", characters=(_look_owner("short hair"),)),
               image("long", characters=(_look_owner("long hair"),)))
    assert _look_groups(sources, evaluator=evaluator) == ()
    with pytest.raises(ValueError, match="unavailable"):
        report("character", "selene", sources,
               focus=SuggestionFocus("reviewed_branch", "long", "hair.length"),
               evaluator=evaluator, qualified_relationship_ids=("hair.length",))


def test_reviewed_alternatives_require_explicit_qualification_and_honor_bounds():
    sources = (image("short", characters=(_look_owner("short hair"),)),
               image("long", characters=(_look_owner("long hair"),)))
    assert reviewed_look_alternatives("character", "selene", sources,
                                     included_library_ids=("library-a",),
                                     evaluator=_look_evaluator(), qualified_relationship_ids=()) == ()
    with pytest.raises(ValueError, match="unavailable"):
        report("character", "selene", sources,
               focus=SuggestionFocus("reviewed_branch", "short", "hair.length"))
    with pytest.raises(InterruptedError):
        _look_groups(sources, should_cancel=lambda: True)
    with pytest.raises(ValueError, match="bounded"):
        _look_groups(sources, max_images=1)


def test_character_counts_owner_appearance_without_claiming_other_subject_tags():
    selected = CharacterAnnotation(slot=1, character_id="selene",
                                   tags={"appearance": ["blue eyes", "silver hair"]})
    other = CharacterAnnotation(slot=2, character_id="mira",
                                tags={"appearance": ["green eyes"]})
    result = report("character", "selene", (
        image("one", characters=(selected, other), tags=("Selene",),
              description=("Two people beneath a streetlight",)),
        image("two", characters=(selected,), tags=("Selene",)),
    ))
    assert result.eligible_images == result.owner_assigned_images == 2
    assert candidate(result, "blue eyes", "owner_tag").supporting_images == 2
    assert not any(row.text == "green eyes" for row in result.suggestions)
    assert candidate(result, "Two people beneath a streetlight", "description").kind == "other"


def test_unassigned_image_wide_tags_are_cooccurrence_not_character_traits():
    result = report("character", "selene", (
        image("ambiguous", tags=("Selene", "red coat", "green eyes")),
    ))
    assert (result.eligible_images, result.owner_assigned_images,
            result.ambiguous_images) == (1, 0, 1)
    assert candidate(result, "green eyes", "image_tag").kind == "other"
    assert not any(row.source_type == "owner_tag" for row in result.suggestions)


def test_flat_tagged_character_images_offer_unchecked_context_not_owner_starter():
    sources = (
        image("one", tags=("Selene", "silver hair", "blue eyes"),
              description=("A moonlit river behind Selene",)),
        image("two", tags=("Selene", "silver hair", "blue eyes"),
              description=("A moonlit river behind Selene",)),
    )
    result = report("character", "selene", sources)
    assert result.starter_proposal is None
    assert result.owner_assigned_images == 0
    ideas = {row.text: row for row in result.image_context_ideas}
    assert ideas["silver hair"].supporting_images == 2
    assert ideas["blue eyes"].supporting_images == 2
    assert any(row.source_type in {"description", "description_excerpt"}
               and "moonlit river" in row.text.lower() for row in ideas.values())
    assert all(row.eligible_images == 2 for row in ideas.values())
    assert all(row.source_type != "owner_tag" for row in ideas.values())


def test_context_shortlist_excludes_known_multi_owner_and_duplicate_copies():
    first = CharacterAnnotation(slot=1, character_id="selene")
    other = CharacterAnnotation(slot=2, character_id="mira")
    sources = (
        image("solo-one", tags=("Selene", "silver hair")),
        image("solo-two", tags=("Selene", "silver hair")),
        image("mixed", characters=(first, other), tags=("Selene", "silver hair")),
        image("copy-a", sha="same", tags=("Selene", "silver hair")),
        image("copy-b", sha="same", tags=("Selene", "black hair")),
    )
    result = report("character", "selene", sources)
    assert result.eligible_images == 4
    assert result.context_excluded_images == 2
    assert [(row.text, row.supporting_images) for row in result.image_context_ideas] == [
        ("silver hair", 2),
    ]


def test_context_source_examples_match_filtered_supporters_after_late_duplicates():
    first = CharacterAnnotation(slot=1, character_id="selene")
    other = CharacterAnnotation(slot=2, character_id="mira")
    def with_source(source):
        return replace(source, source_ref=SuggestionSourceRef(
            "library-a", source.image_id, f"/synthetic/{source.label}",
            source.label, (1,), {},
        ))
    sources = tuple(map(with_source, (
        image("mixed", characters=(first, other), tags=("Selene", "silver hair"),
              description=("Silver hair beside a moonlit river",)),
        image("duplicate-first", sha="duplicate", tags=("Selene", "silver hair"),
              description=("Silver hair beside a moonlit river",)),
        image("solo-one", tags=("Selene", "silver hair"),
              description=("Silver hair beside a moonlit river",)),
        image("solo-two", tags=("Selene", "silver hair"),
              description=("Silver hair beside a moonlit river",)),
        image("duplicate-last", sha="duplicate", tags=("Selene", "silver hair"),
              description=("Silver hair beside a moonlit river",)),
    )))
    result = report("character", "selene", sources)
    idea = next(row for row in result.image_context_ideas if row.text == "silver hair")
    assert idea.supporting_images == 2
    assert idea.examples == ("solo-one", "solo-two")
    assert tuple(ref.label for ref in idea.source_refs) == idea.examples
    description = next(row for row in result.image_context_ideas
                       if row.source_type == "description")
    assert description.supporting_images == 2
    assert description.source_examples == (
        "solo-one: Silver hair beside a moonlit river",
        "solo-two: Silver hair beside a moonlit river",
    )


def test_context_shortlist_requires_recurring_text_after_exclusions():
    first = CharacterAnnotation(slot=1, character_id="selene")
    other = CharacterAnnotation(slot=2, character_id="mira")
    result = report("character", "selene", (
        image("solo", tags=("Selene", "red cape")),
        image("mixed", characters=(first, other), tags=("Selene", "red cape")),
    ))
    assert not result.image_context_ideas
    assert candidate(result, "red cape", "image_tag").supporting_images == 2


def test_outfit_is_not_restricted_to_one_character_and_multiple_outfits_hold_clothing():
    first = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                                tags={"clothing": ["fur collar"]})
    second = CharacterAnnotation(slot=1, character_id="mira", outfit_ids=["coat"],
                                 tags={"clothing": ["fur collar"]})
    uncertain = CharacterAnnotation(slot=1, character_id="mira", outfit_ids=["coat", "dress"],
                                    tags={"clothing": ["red ribbon"]})
    result = report("outfit", "coat", (
        image("one", characters=(first,), tags=("Winter coat",)),
        image("two", characters=(second,), tags=("Winter coat",)),
        image("three", characters=(uncertain,), tags=("Winter coat",)),
    ))
    assert result.eligible_images == 3
    assert result.owner_assigned_images == 2
    assert result.ambiguous_images == 1
    assert candidate(result, "fur collar", "owner_tag").supporting_images == 2
    assert not any(row.text == "red ribbon" for row in result.suggestions)


def test_recurring_clothing_groups_require_one_owner_occurrence_and_distinct_images():
    coat = CharacterAnnotation(slot=1, character_id="selene",
                               tags={"clothing": ["Blue coat", "silver trim"]})
    other = CharacterAnnotation(slot=2, character_id="mira",
                                tags={"clothing": ["blue coat", "silver trim"]})
    split = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"clothing": ["blue coat"]})
    split_other = CharacterAnnotation(slot=2, character_id="selene",
                                      tags={"clothing": ["silver trim"]})
    sources = (
        image("one", sha="a" * 64, characters=(coat, other)),
        image("copy", sha="a" * 64, characters=(coat,)),
        image("two", characters=(coat,)),
        image("split", characters=(split, split_other)),
    )
    result = report("character", "selene", sources)
    assert len(result.clothing_groups) == 1
    group = result.clothing_groups[0]
    assert group.details == ("Blue coat", "silver trim")
    assert group.complete_set
    assert (group.supporting_images, group.eligible_images) == (2, 3)
    assert "split" not in group.examples


def test_starter_proposal_uses_coassigned_owner_details_not_marginal_counts():
    silver = CharacterAnnotation(slot=1, character_id="selene",
                                 tags={"appearance": ["silver hair"]})
    blue = CharacterAnnotation(slot=1, character_id="selene",
                               tags={"appearance": ["blue eyes"]})
    separate = report("character", "selene", (
        image("one", characters=(silver,)), image("two", characters=(silver,)),
        image("three", characters=(blue,)), image("four", characters=(blue,)),
    ))
    assert separate.starter_proposal.details in (("silver hair",), ("blue eyes",))
    assert len(separate.starter_proposal.details) == 1
    together = CharacterAnnotation(slot=1, character_id="selene",
                                   tags={"appearance": ["silver hair", "blue eyes"]})
    combined = report("character", "selene", (
        image("one", characters=(together,)), image("two", characters=(together,)),
        image("three", characters=(silver,)),
    ))
    assert combined.starter_proposal.details == ("blue eyes", "silver hair")
    assert (combined.starter_proposal.supporting_images,
            combined.starter_proposal.eligible_images) == (2, 3)


def test_outfit_starter_excludes_ambiguous_and_divergent_owner_copies():
    coat = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                               tags={"clothing": ["blue coat", "silver trim"]})
    ambiguous = CharacterAnnotation(slot=1, character_id="selene",
                                    outfit_ids=["coat", "dress"],
                                    tags={"clothing": ["red cape"]})
    other = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                                tags={"clothing": ["green coat"]})
    result = report("outfit", "coat", (
        image("one", characters=(coat,), sha="one"),
        image("two", characters=(coat,)),
        image("ambiguous", characters=(ambiguous,)),
        image("copy-a", characters=(coat,), sha="divergent"),
        image("copy-b", characters=(other,), sha="divergent"),
    ))
    assert result.starter_proposal.details == ("blue coat", "silver trim")
    assert result.starter_proposal.supporting_images == 2
    assert "red cape" not in result.starter_proposal.details


def test_uneven_clothing_tags_offer_shared_details_without_claiming_complete_outfit():
    base = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["travel"],
                               tags={"clothing": ["blue coat", "silver trim"]})
    extra = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["travel"],
                                tags={"clothing": ["blue coat", "silver trim", "boots"]})
    other = CharacterAnnotation(slot=2, character_id="mira", outfit_ids=["other"],
                                tags={"clothing": ["blue coat", "red scarf"]})
    sources = (image("first", characters=(base, other)),
               image("second", characters=(extra,)),
               image("copy", sha="second", characters=(extra,)))
    for kind, owner in (("character", "selene"), ("outfit", "travel")):
        result = report(kind, owner, sources)
        assert len(result.clothing_groups) == 1
        group = result.clothing_groups[0]
        assert group.details == ("blue coat", "silver trim")
        assert (group.supporting_images, group.eligible_images) == (2, 2)
        assert not group.complete_set
        assert set(group.examples) == {"first", "second"}


def test_shared_clothing_review_bounds_vocabulary_and_counts_distinct_images():
    sources = tuple(image(
        f"look-{index}", characters=(CharacterAnnotation(
            slot=1, character_id="selene",
            tags={"clothing": ["blue coat", f"detail {index}"]},
        ),),
    ) for index in range(60))
    result = report("character", "selene", sources)
    assert result.eligible_images == 60
    assert result.clothing_vocabulary_limited
    assert result.clothing_groups == ()


def test_ten_thousand_uneven_clothing_images_keep_shared_support_bounded():
    sources = (image(
        f"look-{index}", characters=(CharacterAnnotation(
            slot=1, character_id="selene",
            tags={"clothing": ["blue coat", "silver trim", "boots" if index % 2 else "red scarf"]},
        ),),
    ) for index in range(10_000))
    result = report("character", "selene", sources)
    shared = next(group for group in result.clothing_groups
                  if group.details == ("blue coat", "silver trim") and not group.complete_set)
    assert (shared.supporting_images, shared.eligible_images) == (10_000, 10_000)
    assert len(result.clothing_groups) <= 8


def test_clothing_group_excludes_divergent_duplicate_and_ambiguous_outfit_assignment():
    coat = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                               tags={"clothing": ["blue coat", "silver trim"]})
    divergent = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                                    tags={"clothing": ["red coat", "silver trim"]})
    ambiguous = CharacterAnnotation(slot=1, character_id="mira",
                                    outfit_ids=["coat", "dress"],
                                    tags={"clothing": ["blue coat", "silver trim"]})
    sources = (
        image("one", sha="a" * 64, characters=(coat,)),
        image("divergent", sha="a" * 64, characters=(divergent,)),
        image("two", characters=(coat,)),
        image("ambiguous", characters=(ambiguous,)),
    )
    assert report("character", "selene", sources).clothing_groups == ()
    assert report("outfit", "coat", sources).clothing_groups == ()
    absent_duplicate = (
        image("one", sha="a" * 64, characters=(coat,)),
        image("missing-owner", sha="a" * 64),
        image("two", characters=(coat,)),
    )
    assert report("character", "selene", absent_duplicate).clothing_groups == ()
    shared = CharacterAnnotation(slot=1, character_id="mira", outfit_ids=["coat"],
                                 tags={"clothing": ["blue coat", "silver trim"]})
    assert len(report("outfit", "coat", (image("two", characters=(coat,)),
                                           image("three", characters=(shared,)))).clothing_groups) == 1


def test_clothing_groups_skip_long_sets_instead_of_suggesting_a_truncated_outfit():
    long = CharacterAnnotation(slot=1, character_id="selene",
                               tags={"clothing": [f"detail {index}" for index in range(13)]})
    result = report("character", "selene", (
        image("one", characters=(long,)), image("two", characters=(long,)),
    ))
    assert result.clothing_groups == ()
    assert result.long_clothing_images == 2
    long_member = CharacterAnnotation(slot=1, character_id="selene",
                                      tags={"clothing": ["blue coat", "silver trim", "x" * 257]})
    result = report("character", "selene", (
        image("three", characters=(long_member,)), image("four", characters=(long_member,)),
    ))
    assert result.clothing_groups == ()
    assert result.long_clothing_images == 2


def test_duplicate_identity_does_not_inflate_support_or_denominator():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["silver hair"]})
    result = report("character", "selene", (
        image("copy one", sha="a" * 64, characters=(owner,)),
        image("copy two", sha="a" * 64, characters=(owner,)),
    ))
    assert result.duplicate_copies == 1
    assert result.eligible_images == 1
    assert candidate(result, "silver hair", "owner_tag").supporting_images == 1


def test_scope_stale_unavailable_and_cancel_are_explicit():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["blue eyes"]})
    result = report("character", "selene", (
        image("current", characters=(owner,)),
        image("stale", characters=(owner,), state="stale"),
        SuggestionImage("unavailable", "library-a", "unavailable", None, "unavailable"),
        image("excluded", characters=(owner,), library="library-b"),
    ))
    assert (result.eligible_images, result.stale_images,
            result.unavailable_images) == (1, 1, 1)
    assert candidate(result, "blue eyes", "owner_tag").eligible_images == 1
    try:
        report("character", "selene", (image("one"),), should_cancel=lambda: True)
    except InterruptedError:
        pass
    else:
        raise AssertionError("Cancellation must stop suggestion analysis")


def test_conflicting_variants_remain_separate_and_absence_is_not_an_opposite():
    blue = CharacterAnnotation(slot=1, character_id="selene",
                               tags={"appearance": ["blue eyes"]})
    green = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["green eyes"]})
    result = report("character", "selene", (
        image("one", characters=(blue,)),
        image("two", characters=(green,)),
        image("three", characters=(blue,)),
    ))
    assert candidate(result, "blue eyes", "owner_tag").supporting_images == 2
    assert candidate(result, "green eyes", "owner_tag").supporting_images == 1
    assert len(result.suggestions) == 2


def test_named_outfit_focus_filters_exact_character_occurrences_not_whole_images():
    coat = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                               tags={"appearance": ["blue eyes"], "clothing": ["blue coat"]})
    dress = CharacterAnnotation(slot=2, character_id="selene", outfit_ids=["dress"],
                                tags={"appearance": ["green eyes"], "clothing": ["red dress"]})
    mixed = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat", "dress"],
                                tags={"clothing": ["uncertain ribbon"]})
    sources = (
        image("both", characters=(coat, dress), description=("Two looks are shown",)),
        image("coat", characters=(coat,)),
        image("dress", characters=(dress,)),
        image("uncertain", characters=(mixed,)),
    )
    before = tuple(row.annotation.to_dict() for row in sources)
    options = suggestion_focus_options("character", "selene", sources,
                                       included_library_ids=("library-a",))
    selected = next(option for option in options.options
                    if option.focus == SuggestionFocus("character_outfit", "coat"))
    assert selected.supporting_images == 2
    result = report("character", "selene", sources, focus=selected.focus)
    assert result.eligible_images == result.owner_assigned_images == 2
    assert candidate(result, "blue eyes", "owner_tag").supporting_images == 2
    assert not any(row.text in {"green eyes", "red dress", "uncertain ribbon"}
                   for row in result.suggestions)
    assert tuple(row.annotation.to_dict() for row in sources) == before


def test_owner_detail_focus_needs_exact_assigned_occurrence_and_keeps_shared_outfit():
    selected = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                                   tags={"clothing": ["fur collar", "blue coat"]})
    other_wearer = CharacterAnnotation(slot=1, character_id="mira", outfit_ids=["coat"],
                                       tags={"clothing": ["fur collar", "silver trim"]})
    ambiguous = CharacterAnnotation(slot=1, character_id="mira", outfit_ids=["coat", "dress"],
                                    tags={"clothing": ["fur collar", "red ribbon"]})
    other_subject = CharacterAnnotation(slot=2, character_id="mira", outfit_ids=["coat"],
                                        tags={"clothing": ["fur collar"]})
    sources = (
        image("one", characters=(selected,)),
        image("two", characters=(other_wearer,)),
        image("ambiguous", characters=(ambiguous,)),
        image("other-subject", characters=(CharacterAnnotation(
            slot=1, character_id="selene", outfit_ids=["coat"],
            tags={"clothing": ["plain coat"]}), other_subject)),
    )
    focus = SuggestionFocus("owner_detail", "fur collar", "clothing")
    outfit = report("outfit", "coat", sources, focus=focus)
    assert outfit.eligible_images == 3
    assert candidate(outfit, "fur collar", "owner_tag").supporting_images == 3
    assert not any(row.text == "red ribbon" for row in outfit.suggestions)
    character = report("character", "selene", sources, focus=focus)
    assert character.eligible_images == 1
    assert not any(row.text == "silver trim" for row in character.suggestions)


def test_focus_cannot_be_established_by_image_wide_or_other_owner_tags():
    selected = CharacterAnnotation(slot=1, character_id="selene",
                                   tags={"appearance": ["silver hair"]})
    other = CharacterAnnotation(slot=2, character_id="mira",
                                tags={"appearance": ["blue eyes"]})
    sources = (image("one", characters=(selected, other), tags=("Selene", "blue eyes")),)
    focus = SuggestionFocus("owner_detail", "blue eyes", "appearance")
    assert report("character", "selene", sources, focus=focus).eligible_images == 0
    options = suggestion_focus_options("character", "selene", sources,
                                       included_library_ids=("library-a",))
    assert focus not in {option.focus for option in options.options}


def test_recurring_descriptions_survive_many_one_off_owner_tags():
    common_description = "silver-haired traveler in a quiet forest"
    images = []
    for number in range(4):
        owner = CharacterAnnotation(
            slot=1, character_id="selene",
            tags={"appearance": [f"one-off detail {number}-{index}" for index in range(25)]},
        )
        images.append(image(f"portrait-{number}", characters=(owner,),
                            description=(common_description,)))
    result = report("character", "selene", images)
    assert len(result.suggestions) == 80
    assert result.omitted_suggestions > 0
    assert candidate(result, common_description, "description").supporting_images == 4
    assert result.suggestions[0].text == common_description


def test_shortlist_retains_description_when_many_owner_tags_have_more_support():
    owner = CharacterAnnotation(
        slot=1, character_id="selene",
        tags={"appearance": [f"frequent trait {index}" for index in range(85)]},
    )
    images = [image(f"portrait-{number}", characters=(owner,),
                    description=("familiar windswept expression",) if number < 3 else ())
              for number in range(4)]
    result = report("character", "selene", images)
    assert len(result.suggestions) == 80
    assert result.omitted_suggestions >= 6
    assert candidate(result, "familiar windswept expression", "description").supporting_images == 3


def test_differently_worded_descriptions_offer_exact_excerpt_with_source_sentences():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["blue eyes"]})
    result = report("character", "selene", (
        image("one", characters=(owner,), description=("Selene has silver hair in the garden",)),
        image("two", characters=(owner,), description=("A portrait with silver hair at night",)),
        image("two copy", sha="two", characters=(owner,),
              description=("Another portrait with silver hair",)),
    ))
    excerpt = candidate(result, "silver hair", "description_excerpt")
    assert excerpt.kind == "other"
    assert excerpt.supporting_images == 2
    assert excerpt.eligible_images == 2
    assert excerpt.examples == ("one", "two")
    assert any("Selene has silver hair" in source for source in excerpt.source_examples)
    assert any("portrait with silver hair" in source for source in excerpt.source_examples)


def test_exact_excerpt_does_not_duplicate_stronger_owner_assignment():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["silver hair"]})
    result = report("character", "selene", (
        image("one", characters=(owner,), description=("Silver hair beside a window",)),
        image("two", characters=(owner,), description=("A portrait of silver hair",)),
    ))
    assert candidate(result, "silver hair", "owner_tag").supporting_images == 2
    assert not any(row.text.casefold() == "silver hair" and
                   row.source_type == "description_excerpt" for row in result.suggestions)


def test_description_excerpt_is_image_wide_for_character_and_shared_outfit():
    first = CharacterAnnotation(slot=1, character_id="selene", outfit_ids=["coat"],
                                tags={"clothing": ["fur collar"]})
    second = CharacterAnnotation(slot=2, character_id="mira", outfit_ids=["coat"],
                                 tags={"clothing": ["fur collar"]})
    sources = (
        image("one", characters=(first, second),
              description=("Two people with embroidered sleeves outside",)),
        image("two", characters=(second,),
              description=("A traveler with embroidered sleeves indoors",)),
    )
    outfit = report("outfit", "coat", sources)
    excerpt = candidate(outfit, "embroidered sleeves", "description_excerpt")
    assert excerpt.kind == "other"
    assert excerpt.supporting_images == 2
    character = report("character", "selene", sources)
    assert not any(row.text == "embroidered sleeves" and
                   row.source_type == "description_excerpt" for row in character.suggestions)


def test_negated_or_uncertain_descriptions_do_not_emit_positive_excerpts():
    owner = CharacterAnnotation(slot=1, character_id="selene")
    result = report("character", "selene", (
        image("one", characters=(owner,),
              description=("She does not have blue eyes, perhaps red hair",)),
        image("two", characters=(owner,),
              description=("A person without blue eyes and maybe red hair",)),
    ))
    assert not any(row.source_type == "description_excerpt" for row in result.suggestions)


def test_excerpt_budget_does_not_drop_later_confirmed_description_units():
    owner = CharacterAnnotation(slot=1, character_id="selene")
    descriptions = tuple(f"distinct sentence {number}" for number in range(9))
    result = report("character", "selene", (
        image("one", characters=(owner,), description=descriptions),
    ))
    assert candidate(result, descriptions[-1], "description").supporting_images == 1


def test_ten_thousand_distinct_owner_images_remain_bounded_to_short_list():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["silver hair"]})
    images = (image(f"portrait-{number}", characters=(owner,))
              for number in range(10_000))
    result = report("character", "selene", images)
    assert result.eligible_images == 10_000
    assert candidate(result, "silver hair", "owner_tag").supporting_images == 10_000
    assert len(result.suggestions) == 1


def test_ten_thousand_uneven_appearance_sets_keep_starter_bounded():
    images = (image(
        f"portrait-{number}", characters=(CharacterAnnotation(
            slot=1, character_id="selene",
            tags={"appearance": ["silver hair", f"ornament {number}"]},
        ),),
    ) for number in range(10_000))
    result = report("character", "selene", images)
    assert result.starter_proposal.details == ("silver hair",)
    assert result.starter_proposal.supporting_images == 10_000


def test_exact_source_examples_keep_library_identity_with_same_filenames_and_duplicate_hashes():
    owner = CharacterAnnotation(slot=1, character_id="selene",
                                tags={"appearance": ["silver hair"]})
    def source(library, path, image_id):
        ref = SuggestionSourceRef(library, f"{library}:portrait.png", path,
                                  "portrait.png", (1, 2), {"synthetic": True})
        return SuggestionImage(image_id, library, "portrait.png",
                               ImageAnnotation(image="portrait.png", characters=[owner]),
                               source_ref=ref)
    first = source("library-a", "C:/synthetic/a/portrait.png", "hash-a")
    second = source("library-b", "C:/synthetic/b/portrait.png", "hash-b")
    duplicate = source("library-b", "C:/synthetic/b/copy/portrait.png", "hash-a")
    result = suggest_character_outfit_setup(
        "character", "selene", (first, second, duplicate),
        included_library_ids=("library-a", "library-b"),
    )
    detail = candidate(result, "silver hair", "owner_tag")
    assert detail.supporting_images == 2 and result.duplicate_copies == 1
    assert [(ref.library_id, ref.path) for ref in detail.source_refs] == [
        ("library-a", first.source_ref.path), ("library-b", second.source_ref.path),
    ]


class _Connection:
    def close(self):
        pass


class _Index:
    def __init__(self, rows):
        self.rows = rows
        self.token = ("synthetic", 1)

    def evidence_snapshot_token(self):
        return self.token

    def all_records(self):
        return self.rows

    def connect(self):
        return _Connection()

    def get_if_fresh(self, path, _db):
        return next((row for row in self.rows if row.path == str(path)), None)


class _Dataset:
    scope_library_ids = ("library-a",)

    def __init__(self, index):
        self.index = index

    def identity_for_path(self, path):
        return SimpleNamespace(library_id="library-a", key="library-a:" + Path(path).name)

    def storage_availability(self, _path):
        return SimpleNamespace(readable=True)

    def library_availability(self, _library_id):
        return "current"


def _indexed_sources(tmp_path, count):
    index = DatasetIndex(tmp_path / "library", tmp_path / "cache")
    paths = []
    for number in range(count):
        path = tmp_path / "library" / f"portrait-{number}.png"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"synthetic image")
        annotation = ImageAnnotation(
            image=path.name,
            characters=[CharacterAnnotation(slot=1, character_id="selene")],
            plain_language=["A silver-haired traveler"],
        )
        path.with_suffix(".tags.json").write_text(
            json.dumps(annotation.to_dict()), encoding="utf-8",
        )
        index.put(path, ["Selene"])
        paths.append(path)
    return _Dataset(index), paths


def test_fingerprint_prefetch_is_bounded_and_keeps_row_order(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 6)
    original = suggestion_module._path_fingerprint
    barrier = Barrier(4)
    lock = Lock()
    active = 0
    peak = 0
    started = 0

    def traced(path):
        nonlocal active, peak, started
        with lock:
            active += 1
            started += 1
            peak = max(peak, active)
            first_window = started <= 4
        try:
            if first_window:
                barrier.wait(timeout=5)
            return original(path)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", traced)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert peak == 4 and active == 0
    assert [source.label for source in sources] == [path.name for path in paths]
    assert [path for path, _signature, _fingerprint in capture.source_fingerprints] == [
        str(path) for path in paths
    ]


def test_prefetch_calls_cancellation_callback_only_on_review_thread(tmp_path):
    dataset, _paths = _indexed_sources(tmp_path, 6)
    review_thread = get_ident()
    callback_calls = []

    def should_cancel():
        callback_calls.append(get_ident())
        return False

    sources, _capture = load_suggestion_sources(
        dataset, ("library-a",), should_cancel=should_cancel,
    )
    assert len(sources) == 6
    assert callback_calls and set(callback_calls) == {review_thread}


def test_fingerprint_prefetch_does_not_read_beyond_scope_limit(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 6)
    original = suggestion_module._path_fingerprint
    read_paths = []

    def traced(path):
        read_paths.append(path)
        return original(path)

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", traced)
    with pytest.raises(ValueError, match="bounded analysis limit"):
        load_suggestion_sources(dataset, ("library-a",), max_images=1)
    assert set(read_paths).issubset({paths[0].with_suffix(".tags.json")})


def test_fingerprint_prefetch_stops_without_scheduling_later_rows(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 7)
    original = suggestion_module._path_fingerprint
    read_paths = []
    cancelled = [False]

    def traced(path):
        read_paths.append(path)
        return original(path)

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", traced)
    with pytest.raises(InterruptedError):
        load_suggestion_sources(
            dataset, ("library-a",), should_cancel=lambda: cancelled[0],
            progress=lambda position, _total: cancelled.__setitem__(0, position >= 1),
        )
    assert set(read_paths).issubset({path.with_suffix(".tags.json")
                                     for path in paths[:4]})
    assert not any(thread.name.startswith("setup-evidence-read")
                   for thread in active_threads())


def test_fingerprint_prefetch_closes_workers_after_read_failure(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 6)
    original = suggestion_module._path_fingerprint

    def traced(path):
        if path == paths[0].with_suffix(".tags.json"):
            raise OSError("synthetic fingerprint failure")
        return original(path)

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", traced)
    with pytest.raises(OSError, match="synthetic fingerprint failure"):
        load_suggestion_sources(dataset, ("library-a",))
    assert not any(thread.name.startswith("setup-evidence-read")
                   for thread in active_threads())


def test_prefetched_same_size_restored_mtime_change_is_stale(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 1)
    sidecar = paths[0].with_suffix(".tags.json")
    original = suggestion_module._path_fingerprint

    def change_after_fingerprint(path):
        fingerprint = original(path)
        stat = path.stat()
        changed = path.read_bytes().replace(b"silver-haired", b"golden-haired")
        assert len(changed) == stat.st_size
        path.write_bytes(changed)
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        return fingerprint

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", change_after_fingerprint)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert sources[0].state == "stale"
    monkeypatch.setattr(suggestion_module, "_path_fingerprint", original)
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        recheck_suggestion_sources(dataset, capture)


def test_prefetched_missing_sidecar_stays_unavailable_and_is_rechecked(tmp_path):
    path = tmp_path / "portrait.png"
    path.write_bytes(b"synthetic image")
    path.with_suffix(".txt").write_text("legacy caption", encoding="utf-8")
    index = DatasetIndex(tmp_path, tmp_path / "cache")
    index.put(path, ["Selene"])
    dataset = _Dataset(index)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert sources[0].state == "unavailable"
    recheck_suggestion_sources(dataset, capture)
    path.with_suffix(".tags.json").write_text(
        json.dumps(ImageAnnotation(image=path.name).to_dict()), encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        recheck_suggestion_sources(dataset, capture)


def test_cached_unreadable_source_is_excluded_without_sidecar_bytes(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 2)
    original_availability = dataset.storage_availability
    blocked = {paths[0]}
    dataset.storage_availability = lambda path: (
        SimpleNamespace(readable=False, state="online_only") if Path(path) in blocked
        else original_availability(path)
    )
    original_fingerprint = suggestion_module._path_fingerprint

    def only_local(path):
        assert path != paths[0].with_suffix(".tags.json")
        return original_fingerprint(path)

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", only_local)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert [source.state for source in sources] == ["unavailable", "current"]
    assert capture.source_fingerprints[0][2]["observation"] == "unavailable"
    recheck_suggestion_sources(dataset, capture)
    blocked.clear()
    with pytest.raises(ValueError, match="availability changed"):
        recheck_suggestion_sources(dataset, capture)


@pytest.mark.parametrize("attribute", (
    WINDOWS_FILE_ATTRIBUTE_OFFLINE,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN,
    WINDOWS_FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,
))
def test_online_only_sidecar_is_partial_coverage_without_hydration(tmp_path, monkeypatch, attribute):
    dataset, paths = _indexed_sources(tmp_path, 2)
    sidecar = paths[0].with_suffix(".tags.json")
    blocked = {sidecar: attribute}
    monkeypatch.setattr(
        suggestion_module, "LibraryStorageInspector",
        lambda: LibraryStorageInspector(attribute_reader=lambda path: blocked.get(path, 0)),
    )
    original_fingerprint = suggestion_module._path_fingerprint

    def only_local(path):
        assert path != sidecar
        return original_fingerprint(path)

    monkeypatch.setattr(suggestion_module, "_path_fingerprint", only_local)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert [source.state for source in sources] == ["unavailable", "current"]
    recheck_suggestion_sources(dataset, capture)
    blocked.clear()
    with pytest.raises(ValueError, match="availability changed"):
        recheck_suggestion_sources(dataset, capture)


def test_source_becoming_online_only_holds_save_and_preview_before_bytes(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 1)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    source = sources[0].source_ref
    assert source is not None
    blocked = {paths[0].with_suffix(".tags.json")}
    monkeypatch.setattr(
        suggestion_module, "LibraryStorageInspector",
        lambda: LibraryStorageInspector(
            attribute_reader=lambda path: WINDOWS_FILE_ATTRIBUTE_OFFLINE if path in blocked else 0,
        ),
    )
    monkeypatch.setattr(
        suggestion_module, "_path_fingerprint",
        lambda _path: pytest.fail("online-only sidecar was read"),
    )
    with pytest.raises(ValueError, match="unavailable"):
        recheck_suggestion_sources(dataset, capture)
    with pytest.raises(ValueError, match="unavailable"):
        recheck_suggestion_preview_source(
            dataset, capture, source, selected_library_ids=("library-a",),
        )


def test_enumeration_only_recall_flag_excludes_sidecar(tmp_path, monkeypatch):
    dataset, paths = _indexed_sources(tmp_path, 1)
    sidecar = paths[0].with_suffix(".tags.json")
    original_scandir = suggestion_module.LibraryStorageInspector._enumerated_family_state
    original_fingerprint = suggestion_module._path_fingerprint

    def enumerated(self, images):
        result = original_scandir(self, images)
        result.attributes[sidecar] = WINDOWS_FILE_ATTRIBUTE_RECALL_ON_OPEN
        return result

    monkeypatch.setattr(LibraryStorageInspector, "_enumerated_family_state", enumerated)
    monkeypatch.setattr(
        suggestion_module, "_path_fingerprint",
        lambda _path: pytest.fail("enumeration-only sidecar was read"),
    )
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert sources[0].state == "unavailable"
    assert capture.source_fingerprints[0][2]["observation"] == "unavailable"
    recheck_suggestion_sources(dataset, capture)
    monkeypatch.setattr(suggestion_module, "_path_fingerprint", original_fingerprint)


def test_source_availability_inventory_is_batched_not_per_image(tmp_path, monkeypatch):
    dataset, _paths = _indexed_sources(tmp_path, 513)
    original = LibraryStorageInspector.inspect_images
    batch_sizes = []

    def counted(self, images, **kwargs):
        paths = tuple(images)
        batch_sizes.append(len(paths))
        return original(self, paths, **kwargs)

    monkeypatch.setattr(LibraryStorageInspector, "inspect_images", counted)
    sources, _capture = load_suggestion_sources(dataset, ("library-a",))
    assert len(sources) == 513
    assert batch_sizes == [256, 256, 1]


def test_source_capture_rechecks_exact_sidecar_and_keeps_index_scope(tmp_path):
    path = tmp_path / "portrait.png"
    path.write_bytes(b"synthetic image")
    annotation = ImageAnnotation(
        image=path.name,
        characters=[CharacterAnnotation(slot=1, character_id="selene",
                                        tags={"appearance": ["blue eyes"]})],
        file_identity={"sha256": "a" * 64},
    )
    sidecar = path.with_suffix(".tags.json")
    sidecar.write_text(json.dumps(annotation.to_dict()), encoding="utf-8")
    dataset = _Dataset(_Index([SimpleNamespace(path=str(path), sidecar_exists=True)]))
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert sources[0].state == "current"
    assert sources[0].image_id == "a" * 64
    recheck_suggestion_sources(dataset, capture)
    sidecar.write_text(json.dumps({**annotation.to_dict(), "plain_language": ["new detail"]}),
                       encoding="utf-8")
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        recheck_suggestion_sources(dataset, capture)


def test_source_preview_checks_exact_current_copy_without_rescanning_all_sources(tmp_path):
    dataset, paths = _indexed_sources(tmp_path, 2)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    detail = candidate(report("character", "selene", sources),
                       "A silver-haired traveler", "description")
    source = detail.source_refs[0]
    assert recheck_suggestion_preview_source(
        dataset, capture, source, selected_library_ids=("library-a",)
    ) == paths[0]
    with pytest.raises(ValueError, match="outside the checked"):
        recheck_suggestion_preview_source(
            dataset, capture, source, selected_library_ids=(),
        )
    with pytest.raises(ValueError, match="no longer belongs"):
        recheck_suggestion_preview_source(
            dataset, capture, replace(source, path=str(tmp_path / "other.png")),
            selected_library_ids=("library-a",),
        )
    with pytest.raises(ValueError, match="not in the reviewed"):
        recheck_suggestion_preview_source(
            dataset, capture, replace(source, image_fingerprint=(0,)),
            selected_library_ids=("library-a",),
        )
    paths[0].with_suffix(".tags.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        recheck_suggestion_preview_source(
            dataset, capture, source, selected_library_ids=("library-a",),
        )


def test_source_capture_refuses_index_or_scope_change(tmp_path):
    path = tmp_path / "portrait.png"
    path.write_bytes(b"synthetic image")
    path.with_suffix(".tags.json").write_text(
        json.dumps(ImageAnnotation(image=path.name).to_dict()), encoding="utf-8")
    dataset = _Dataset(_Index([SimpleNamespace(path=str(path), sidecar_exists=True)]))
    _, capture = load_suggestion_sources(dataset, ("library-a",))
    dataset.index.token = ("synthetic", 2)
    with pytest.raises(ValueError, match="Indexed Image Knowledge changed"):
        recheck_suggestion_sources(dataset, capture)
    dataset.index.token = ("synthetic", 1)
    dataset.scope_library_ids = ()
    with pytest.raises(ValueError, match="included library scope changed"):
        recheck_suggestion_sources(dataset, capture)


def test_real_index_stream_respects_scope_limit_and_rechecks_sidecar(tmp_path, monkeypatch):
    index = DatasetIndex(tmp_path / "library", tmp_path / "cache")
    paths = []
    for library in ("library-b", "library-a", "library-a"):
        folder = tmp_path / library
        folder.mkdir(exist_ok=True)
        path = folder / f"portrait-{len(paths)}.png"
        path.write_bytes(b"synthetic image")
        annotation = ImageAnnotation(
            image=path.name,
            characters=[CharacterAnnotation(slot=1, character_id="selene",
                                            tags={"appearance": ["silver hair"]})],
        )
        path.with_suffix(".tags.json").write_text(
            json.dumps(annotation.to_dict()), encoding="utf-8")
        index.put(path, ["Selene"])
        paths.append(path)

    class ScopedDataset(_Dataset):
        def identity_for_path(self, path):
            return SimpleNamespace(library_id=Path(path).parent.name,
                                   key=str(Path(path)))

    dataset = ScopedDataset(index)
    monkeypatch.setattr(index, "all_records", lambda: pytest.fail("full index read"))
    with pytest.raises(ValueError, match="bounded analysis limit"):
        load_suggestion_sources(dataset, ("library-a",), max_images=1)
    sources, capture = load_suggestion_sources(dataset, ("library-a",))
    assert len(sources) == 2
    assert all(source.state == "current" for source in sources)
    recheck_suggestion_sources(dataset, capture)
    sidecar = paths[1].with_suffix(".tags.json")
    value = json.loads(sidecar.read_text(encoding="utf-8"))
    value["plain_language"] = ["new reviewed description"]
    sidecar.write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(ValueError, match="Image Knowledge changed"):
        recheck_suggestion_sources(dataset, capture)
