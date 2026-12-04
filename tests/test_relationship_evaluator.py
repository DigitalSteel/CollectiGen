from __future__ import annotations

import time

from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.default_sync import sync_promoted_defaults
from core.image_record import ImageRecord
from core.paths import DEFAULTS_DIR
from core.relationship_evaluator import RelationshipEvaluator
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase


def _evaluator():
    store = RelationshipStore("data/defaults/relationships.json")
    return RelationshipEvaluator(
        KnowledgeRelationshipRegistry(store.relationships.values())
    )


def test_hair_hierarchy_keeps_most_specific_value():
    result = _evaluator().keep_most_specific(
        ("long_hair", "very_long_hair", "absurdly_long_hair"),
        scope="same_character",
    )

    assert result.tag_ids == ("absurdly_long_hair",)
    assert not result.conflicts
    assert {item.tag_id: item.action for item in result.decisions} == {
        "long_hair": "omitted",
        "very_long_hair": "omitted",
        "absurdly_long_hair": "emitted",
    }
    assert len(next(item for item in result.decisions if item.tag_id == "long_hair").relationship_path) == 2


def test_relationship_projection_is_bounded_for_cold_and_warm_ten_thousand_images():
    started = time.perf_counter()
    evaluator = _evaluator()
    cold = tuple(
        evaluator.keep_most_specific(
            ("long_hair", "very_long_hair", "absurdly_long_hair"),
            scope="same_character",
        ).tag_ids
        for _ in range(10_000)
    )
    cold_elapsed = time.perf_counter() - started

    started = time.perf_counter()
    warm = tuple(
        evaluator.keep_most_specific(
            ("long_hair", "very_long_hair", "absurdly_long_hair"),
            scope="same_character",
        ).tag_ids
        for _ in range(10_000)
    )
    warm_elapsed = time.perf_counter() - started

    assert set(cold) == {("absurdly_long_hair",)}
    assert warm == cold
    assert cold_elapsed < 5.0
    assert warm_elapsed < 3.0


def test_hair_hierarchy_holds_contrary_same_character_values():
    result = _evaluator().keep_most_specific(
        ("short_hair", "very_long_hair"), scope="same_character"
    )

    assert result.tag_ids == ("short_hair", "very_long_hair")
    assert len(result.conflicts) == 1
    assert {branch for branch, _matches in result.conflicts[0].branch_matches} == {
        "short_hair",
        "long_hair",
    }
    assert {item.action for item in result.decisions} == {"held"}


def test_hair_constraints_do_not_cross_owner_scope():
    evaluator = _evaluator()

    short = evaluator.keep_most_specific(("short_hair",), scope="same_character")
    long = evaluator.keep_most_specific(("long_hair",), scope="same_character")

    assert not short.conflicts
    assert not long.conflicts


def test_medium_hair_is_a_separate_contrary_branch():
    result = _evaluator().keep_most_specific(
        ("medium_hair", "absurdly_long_hair"), scope="same_character"
    )

    assert result.conflicts
    assert {branch for branch, _matches in result.conflicts[0].branch_matches} == {
        "medium_hair",
        "long_hair",
    }


def test_subject_count_constraints_use_canonical_image_scoped_families():
    evaluator = _evaluator()

    exact_count = evaluator.keep_most_specific(("1girl", "3girls"), scope="image")
    other_exact_count = evaluator.keep_most_specific(
        ("1other", "5others"), scope="image"
    )
    solo_group = evaluator.keep_most_specific(("solo", "multiple_boys"), scope="image")
    solo_other_group = evaluator.keep_most_specific(
        ("solo", "multiple_others"), scope="image"
    )
    solo_focus = evaluator.keep_most_specific(("solo", "solo_focus"), scope="image")
    solo_mixed_group = evaluator.keep_most_specific(
        ("solo", "multiple_characters"), scope="image"
    )
    gender_focus = evaluator.keep_most_specific(
        ("female_focus", "male_focus"), scope="image"
    )
    bathing_gender = evaluator.keep_most_specific(
        ("mixed_sex_bathing", "same_sex_bathing"), scope="image"
    )
    compatible = evaluator.keep_most_specific(("2girls", "2boys"), scope="image")
    wrong_scope = evaluator.keep_most_specific(
        ("1girl", "3girls"), scope="same_character"
    )

    assert [item.relationship_id for item in exact_count.conflicts] == [
        "subject_count.female.exact.contrary"
    ]
    assert [item.relationship_id for item in other_exact_count.conflicts] == [
        "subject_count.other.exact.contrary"
    ]
    assert [item.relationship_id for item in solo_group.conflicts] == [
        "subject_count.solo.contrary.multiple_boys"
    ]
    assert [item.relationship_id for item in solo_mixed_group.conflicts] == [
        "subject_count.solo.contrary.multiple_characters"
    ]
    assert [item.relationship_id for item in solo_other_group.conflicts] == [
        "subject_count.solo.contrary.multiple_others"
    ]
    assert [item.relationship_id for item in solo_focus.conflicts] == [
        "subject_count.solo.contrary.solo_focus"
    ]
    assert [item.relationship_id for item in gender_focus.conflicts] == [
        "subject_focus.gender.contrary"
    ]
    assert [item.relationship_id for item in bathing_gender.conflicts] == [
        "subject_relationship.bathing_gender.contrary"
    ]
    assert not compatible.conflicts
    assert not wrong_scope.conflicts


def test_subject_count_conflict_rules_preserve_ids_and_use_canonical_families(
    tmp_path,
):
    engine = ConflictRuleEngine.load("data/defaults/conflicts.json")
    expected = {
        "female_exact_subject_count": "subject_count.female.exact.contrary",
        "male_exact_subject_count": "subject_count.male.exact.contrary",
        "other_exact_subject_count": "subject_count.other.exact.contrary",
        "solo_2girls": "subject_count.solo.contrary.2girls",
        "solo_3girls": "subject_count.solo.contrary.3girls",
        "solo_4girls": "subject_count.solo.contrary.4girls",
        "solo_5girls": "subject_count.solo.contrary.5girls",
        "solo_6_plus_girls": "subject_count.solo.contrary.6+girls",
        "solo_2boys": "subject_count.solo.contrary.2boys",
        "solo_3boys": "subject_count.solo.contrary.3boys",
        "solo_4boys": "subject_count.solo.contrary.4boys",
        "solo_5boys": "subject_count.solo.contrary.5boys",
        "solo_6_plus_boys": "subject_count.solo.contrary.6+boys",
        "solo_2others": "subject_count.solo.contrary.2others",
        "solo_3others": "subject_count.solo.contrary.3others",
        "solo_4others": "subject_count.solo.contrary.4others",
        "solo_5others": "subject_count.solo.contrary.5others",
        "solo_6_plus_others": "subject_count.solo.contrary.6+others",
        "solo_multiple_girls": "subject_count.solo.contrary.multiple_girls",
        "solo_multiple_boys": "subject_count.solo.contrary.multiple_boys",
        "solo_multiple_others": "subject_count.solo.contrary.multiple_others",
        "solo_multiple_characters": (
            "subject_count.solo.contrary.multiple_characters"
        ),
        "solo_solo_focus": "subject_count.solo.contrary.solo_focus",
        "gender_focus": "subject_focus.gender.contrary",
        "shared_bathing_gender": (
            "subject_relationship.bathing_gender.contrary"
        ),
    }

    assert {
        rule.id: rule.relationship_id
        for rule in engine.rules
        if rule.id in expected
    } == expected

    image = tmp_path / "subject-count.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["1girl", "3girls"]
    matches = [
        match
        for match in engine.evaluate(record)
        if match.rule.id == "female_exact_subject_count"
    ]
    assert len(matches) == 1
    assert matches[0].found_tags == ["1girl", "3girls"]

    record.annotation.source["accepted_conflict_rules"] = [
        "female_exact_subject_count"
    ]
    assert not [
        match
        for match in engine.evaluate(record)
        if match.rule.id == "female_exact_subject_count"
    ]


def test_remaining_conflict_rule_families_use_canonical_scope_and_stable_ids(
    tmp_path,
):
    engine = ConflictRuleEngine.load("data/defaults/conflicts.json")
    expected = {
        "animal_ear_species_same_character": (
            "appearance.animal_ear_species.contrary"
        ),
        "rating": "content_rating.contrary",
    }

    assert {
        rule.id: rule.relationship_id
        for rule in engine.rules
        if rule.id in expected
    } == expected
    assert all(rule.relationship_id for rule in engine.rules)

    image = tmp_path / "canonical-conflict-families.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["general", "explicit"]
    rating_matches = [
        match for match in engine.evaluate(record) if match.rule.id == "rating"
    ]
    assert len(rating_matches) == 1
    assert rating_matches[0].found_tags == ["general", "explicit"]

    record.annotation.source["accepted_conflict_rules"] = ["rating"]
    assert not [
        match for match in engine.evaluate(record) if match.rule.id == "rating"
    ]

    record.annotation.source["accepted_conflict_rules"] = []
    record.annotation.sdxl_tags = []
    character = record.annotation.add_character(role="subject")
    character.tags["appearance"] = ["cat ears", "dog ears"]
    ear_matches = [
        match
        for match in engine.evaluate(record)
        if match.rule.id == "animal_ear_species_same_character"
    ]
    assert len(ear_matches) == 1
    assert ear_matches[0].character_slot == character.slot
    assert ear_matches[0].found_tags == ["cat ears", "dog ears"]

    split_image = tmp_path / "separate-animal-ear-owners.png"
    split_image.write_bytes(b"synthetic")
    split = ImageRecord(split_image)
    first = split.annotation.add_character(role="subject")
    first.tags["appearance"] = ["cat ears"]
    second = split.annotation.add_character(role="background")
    second.tags["appearance"] = ["dog ears"]
    assert not [
        match
        for match in engine.evaluate(split)
        if match.rule.id == "animal_ear_species_same_character"
    ]


def test_animal_ear_constraint_preserves_separate_character_owners():
    evaluator = _evaluator()

    combined = evaluator.conflicts(
        ("cat_ears", "dog_ears"), scope="same_character"
    )
    first_owner = evaluator.conflicts(("cat_ears",), scope="same_character")
    second_owner = evaluator.conflicts(("dog_ears",), scope="same_character")
    wrong_scope = evaluator.conflicts(("cat_ears", "dog_ears"), scope="image")

    assert [item.relationship_id for item in combined] == [
        "appearance.animal_ear_species.contrary"
    ]
    assert not first_owner
    assert not second_owner
    assert not wrong_scope


def test_multiple_characters_has_a_shipped_stable_subject_count_identity():
    foundation = TagDatabase("data/defaults/foundation_tags.json")

    record = foundation.find("multiple characters")

    assert record is not None
    assert record.id == "multiple_characters"
    assert record.category == "image_subject_count"
    assert record.concept_id == "subject_count"
    assert record.properties == {"subject_kind": "all", "count": "multiple"}


def test_conflict_rules_load_against_the_effective_shipped_tag_layer(tmp_path):
    sync_promoted_defaults(DEFAULTS_DIR, tmp_path)
    tags = TagDatabase(tmp_path / "tags.json")

    engine = ConflictRuleEngine.load(
        DEFAULTS_DIR / "conflicts.json",
        tags=tags,
    )

    assert not engine.relationship_error
    assert all(rule.relationship_id for rule in engine.rules)
    assert engine.effective_tags(
        next(rule for rule in engine.rules if rule.id == "solo_multiple_characters")
    ) == ["solo", "multiple characters"]


def test_active_evaluator_ignores_unrelated_tag_saves_but_reloads_inline_hierarchy(
    tmp_path,monkeypatch,
):
    import core.paths as paths_module
    import core.relationship_evaluator as evaluator_module

    defaults=tmp_path/"defaults"; defaults.mkdir()
    user=tmp_path/"user"; user.mkdir()
    (defaults/"relationships.json").write_text(
        '{"schema_version":1,"relationships":[]}\n',encoding="utf-8",
    )
    monkeypatch.setattr(paths_module,"DEFAULTS_DIR",defaults)
    monkeypatch.setattr(paths_module,"RELATIONSHIPS_PATH",user/"relationships.json")
    monkeypatch.setattr(evaluator_module,"_ACTIVE_EVALUATOR_CACHE",None)

    tags=TagDatabase(user/"tags.json")
    broader=tags.add_known_tag("synthetic broader",category="objects")
    specific=tags.add_known_tag("synthetic specific",category="objects")
    specific.parent_id=broader.id
    tags._rebuild_lookup(); tags.save()

    first=evaluator_module.active_relationship_evaluator(tags)
    assert broader.id in first.broader_paths(specific.id)

    unrelated=tags.add_known_tag("unrelated saved tag",category="objects")
    unrelated.aliases=["fresh unrelated alias"]
    tags._rebuild_lookup(); tags.save()
    second=evaluator_module.active_relationship_evaluator(tags)
    assert second is first
    assert second.registry.resolve_tag_id("fresh unrelated alias")==unrelated.id

    specific.parent_id=None; tags._rebuild_lookup(); tags.save()
    third=evaluator_module.active_relationship_evaluator(tags)
    assert third is not first
    assert broader.id not in third.broader_paths(specific.id)


def test_image_conflict_consumer_does_not_fall_back_to_stale_rule_tags(tmp_path):
    tags = TagDatabase(tmp_path / "tags.json")
    solo = tags.add_known_tag("solo", category="subject_count")
    group = tags.add_known_tag("group", category="subject_count")
    group.display = "crowd"
    group.aliases = ["group"]
    tags._rebuild_lookup()
    relationship = KnowledgeRelationship(
        id="test.subject.count",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", solo.id, "solo"),
            RelationshipEndpoint("tag", group.id, "group"),
        ),
        directed=False,
        scope="image",
    )
    rule = ConflictRule(
        "stable_rule_id",
        ["solo", "2girls"],
        relationship_id=relationship.id,
    )
    engine = ConflictRuleEngine(
        [rule],RelationshipEvaluator(
            KnowledgeRelationshipRegistry([relationship],tags=tags)
        )
    )
    image = tmp_path / "changed-constraint.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)

    record.annotation.sdxl_tags = ["solo", "2girls"]
    assert engine.effective_tags(rule) == ["solo", "crowd"]
    assert not engine.evaluate(record)

    record.annotation.sdxl_tags = ["solo", "crowd"]
    matches = engine.evaluate(record)
    assert len(matches) == 1
    assert matches[0].rule.id == "stable_rule_id"
    assert matches[0].found_tags == ["solo", "crowd"]


def test_disabled_image_constraint_fails_closed_without_flat_fallback(tmp_path):
    relationship = KnowledgeRelationship(
        id="test.disabled.subject.count",
        kind=SCOPED_CONSTRAINT,
        endpoints=(
            RelationshipEndpoint("tag", "solo", "solo"),
            RelationshipEndpoint("tag", "2girls", "2girls"),
        ),
        directed=False,
        scope="image",
        disabled=True,
    )
    rule = ConflictRule(
        "stable_rule_id",
        ["solo", "2girls"],
        relationship_id=relationship.id,
    )
    engine = ConflictRuleEngine(
        [rule],RelationshipEvaluator(KnowledgeRelationshipRegistry([relationship]))
    )
    image = tmp_path / "disabled-constraint.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    record.annotation.sdxl_tags = ["solo", "2girls"]

    assert engine.effective_tags(rule) == []
    assert engine.found_tags(record.annotation.sdxl_tags,rule) == []
    assert not engine.evaluate(record)


def _record_with_character_hair(tmp_path, *values):
    image = tmp_path / "hair.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    character = record.annotation.add_character(role="subject")
    character.tags["appearance"] = list(values)
    return record


def test_legacy_conflict_consumer_uses_reviewed_hair_branches(tmp_path):
    engine = ConflictRuleEngine.load("data/defaults/conflicts.json")

    compatible = _record_with_character_hair(
        tmp_path,
        "long hair",
        "very long hair",
        "absurdly long hair",
    )
    assert not [
        item
        for item in engine.evaluate(compatible)
        if item.rule.id == "hair_length_same_character"
    ]

    contrary = _record_with_character_hair(
        tmp_path,
        "short hair",
        "absurdly long hair",
    )
    matches = [
        item
        for item in engine.evaluate(contrary)
        if item.rule.id == "hair_length_same_character"
    ]
    assert len(matches) == 1
    assert matches[0].character_slot == 1
    assert matches[0].found_tags == ["short hair", "absurdly long hair"]


def test_legacy_conflict_consumer_preserves_owner_boundaries(tmp_path):
    image = tmp_path / "two-characters.png"
    image.write_bytes(b"synthetic")
    record = ImageRecord(image)
    first = record.annotation.add_character(role="subject")
    first.tags["appearance"] = ["short hair"]
    second = record.annotation.add_character(role="background")
    second.tags["appearance"] = ["very long hair"]

    engine = ConflictRuleEngine.load("data/defaults/conflicts.json")
    assert not [
        item
        for item in engine.evaluate(record)
        if item.rule.id == "hair_length_same_character"
    ]


def test_typed_conflict_store_failure_does_not_restore_flat_false_conflicts(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "core.relationship_evaluator.active_relationship_evaluator",
        lambda: (_ for _ in ()).throw(ValueError("synthetic damaged relationship store")),
    )
    engine = ConflictRuleEngine.load("data/defaults/conflicts.json")
    record = _record_with_character_hair(tmp_path, "long hair", "very long hair")

    assert "synthetic damaged relationship store" in engine.relationship_error
    assert not [
        item
        for item in engine.evaluate(record)
        if item.rule.id == "hair_length_same_character"
    ]

    image = tmp_path / "subject-count.png"
    image.write_bytes(b"synthetic")
    subject_count = ImageRecord(image)
    subject_count.annotation.sdxl_tags = ["1girl", "3girls"]
    assert not [
        item
        for item in engine.evaluate(subject_count)
        if item.rule.id == "female_exact_subject_count"
    ]


def test_conflict_evaluation_resolves_each_name_once_without_reusing_later_state(tmp_path, monkeypatch):
    from collections import Counter

    original_engine = ConflictRuleEngine.load("data/defaults/conflicts.json")
    original_rule = next(rule for rule in original_engine.rules
                         if rule.id == "female_exact_subject_count")
    engine = ConflictRuleEngine([
        ConflictRule(f"copy_{index}", [], scope=original_rule.scope,
                     relationship_id=original_rule.relationship_id)
        for index in range(64)
    ], original_engine.relationship_evaluator)
    record = ImageRecord(tmp_path / "synthetic.png", auto_load=False)
    record.annotation.sdxl_tags = ["1girl", "synthetic alternate", "synthetic unknown"]
    registry = engine.relationship_evaluator.registry
    original_resolve = registry.resolve_tag_id
    alternate = {"id": "1girl"}
    calls = Counter()

    def resolve(value):
        calls[value] += 1
        return alternate["id"] if value == "synthetic alternate" else original_resolve(value)

    monkeypatch.setattr(registry, "resolve_tag_id", resolve)
    assert engine.evaluate(record) == []
    assert calls == Counter({"1girl": 1, "synthetic alternate": 1, "synthetic unknown": 1})

    # The same input names must be resolved again after System Knowledge changes.
    alternate["id"] = "3girls"
    calls.clear()
    matches = engine.evaluate(record)
    assert len(matches) == 64
    assert all(match.found_tags == ["1girl", "synthetic alternate"] for match in matches)
    assert calls == Counter({"1girl": 1, "synthetic alternate": 1, "synthetic unknown": 1})

    # A later image edit cannot inherit a prior conflict result.
    record.annotation.sdxl_tags = ["synthetic alternate"]
    calls.clear()
    assert engine.evaluate(record) == []
    assert calls == Counter({"synthetic alternate": 1})
