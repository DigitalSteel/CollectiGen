from __future__ import annotations

import json

import pytest

from core.annotation import ImageAnnotation
from core.conflict_policy import (
    ALLOW_ALL,
    ALLOW_ANY,
    CONFIRMED_OWNER_SEPARATION,
    REVIEWED_EXCEPTION_TAGS,
    SUBJECT_COUNT,
    ConflictAllowCondition,
    ConflictAllowPolicy,
    ConflictSubjectPolicy,
)
from core.conflict_rules import ConflictRule, ConflictRuleEngine
from core.image_record import ImageRecord
from core.knowledge_relationships import (
    SCOPED_CONSTRAINT,
    KnowledgeRelationship,
    KnowledgeRelationshipRegistry,
    RelationshipEndpoint,
)
from core.relationship_evaluator import RelationshipEvaluator
from core.conflict_policy import validate_unique_conflict_pairs
from core.tag_database import TagDatabase


def _relationship(scope="same_character", *, extras=None):
    return KnowledgeRelationship(
        "test.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", "red", "red"),
            RelationshipEndpoint("tag", "blue", "blue"),
        ),
        directed=False,
        scope=scope,
        label="Contrary colors",
        extras=dict(extras or {}),
    )


def _engine(relationship, policy=None, subject_matching=None):
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry((relationship,))
    )
    return ConflictRuleEngine(
        [
            ConflictRule(
                "legacy-rule-id",
                [],
                scope=relationship.scope,
                label=relationship.label,
                relationship_id=relationship.id,
                allow_when=policy or ConflictAllowPolicy(),
                subject_matching=subject_matching or ConflictSubjectPolicy(),
            )
        ],
        evaluator,
    )


def _record(tmp_path, name="image.png"):
    path = tmp_path / name
    path.write_bytes(b"synthetic")
    record = ImageRecord(path, auto_load=False)
    record.loaded = True
    record.annotation = ImageAnnotation(path.name)
    return record


def test_allow_when_policy_round_trips_explicit_any_all_and_bounds():
    policy = ConflictAllowPolicy(
        ALLOW_ALL,
        (
            ConflictAllowCondition(
                REVIEWED_EXCEPTION_TAGS,
                tag_ids=("two_tone", "multicolored"),
                tag_logic=ALLOW_ANY,
            ),
            ConflictAllowCondition(CONFIRMED_OWNER_SEPARATION),
            ConflictAllowCondition(
                SUBJECT_COUNT, minimum_subjects=2, maximum_subjects=4,
            ),
        ),
    )

    assert ConflictAllowPolicy.from_payload(policy.to_dict()) == policy
    assert policy.summary().startswith("All:")

    with pytest.raises(ValueError, match="Any or All"):
        ConflictAllowPolicy.from_payload({"logic": "maybe", "conditions": []})
    with pytest.raises(ValueError, match="maximum"):
        ConflictAllowPolicy.from_payload(
            {
                "logic": "any",
                "conditions": [
                    {"kind": SUBJECT_COUNT, "minimum": 4, "maximum": 2}
                ],
            }
        )


def test_canonical_conflict_validation_rejects_duplicate_pair_and_bad_policy():
    with pytest.raises(ValueError, match="same symmetric Tag pair"):
        validate_unique_conflict_pairs(
            "test.duplicate",
            ("red", "blue", "green"),
            (("test.existing", ("blue", "red")),),
        )
    with pytest.raises(ValueError, match="conditions must be a list"):
        ConflictAllowPolicy.from_payload(
            {"logic": "any", "conditions": "invalid"}
        )


def test_subject_matching_policy_preserves_legacy_defaults_and_strict_schema():
    policy = ConflictSubjectPolicy()

    assert policy.to_dict() == {
        "schema_version": 1,
        "single_tags": ["solo"],
        "count_tags": ["1girl", "1boy", "1other"],
        "multiple_tags": [
            "2girls", "3girls", "4girls", "2boys", "3boys", "4boys",
            "multiple girls", "multiple boys", "multiple characters", "group",
        ],
    }
    assert ConflictSubjectPolicy.from_payload(None) == policy
    assert ConflictSubjectPolicy.from_payload(policy.to_dict()) == policy
    normalized = ConflictSubjectPolicy.from_payload(
        {
            "schema_version": 1,
            "single_tags": [" Solo ", "solo"],
            "count_tags": [],
            "multiple_tags": [],
        }
    )
    assert normalized.single_tags == ("solo",)

    with pytest.raises(ValueError, match="schema version"):
        ConflictSubjectPolicy.from_payload({**policy.to_dict(), "schema_version": 2})
    with pytest.raises(ValueError, match="Unsupported subject matching field"):
        ConflictSubjectPolicy.from_payload({**policy.to_dict(), "future": []})
    with pytest.raises(ValueError, match="cannot overlap"):
        ConflictSubjectPolicy.from_payload(
            {
                "schema_version": 1,
                "single_tags": ["solo"],
                "count_tags": ["solo"],
                "multiple_tags": [],
            }
        )
    with pytest.raises(ValueError, match="exact tag names"):
        ConflictSubjectPolicy.from_payload(
            {
                "schema_version": 1,
                "single_tags": "solo",
                "count_tags": [],
                "multiple_tags": [],
            }
        )


def test_subject_matching_fallback_is_per_rule_and_never_suppresses(tmp_path):
    custom = ConflictSubjectPolicy(
        single_tags=("only character",), count_tags=(), multiple_tags=()
    )
    engine = ConflictRuleEngine(
        [
            ConflictRule(
                "custom", ["red", "blue"], scope="same_character",
                subject_matching=custom,
            ),
            ConflictRule("default", ["red", "blue"], scope="same_character"),
        ]
    )
    record = _record(tmp_path)
    record.annotation.sdxl_tags = ["red", "blue", "only character"]

    matches = {item.rule.id: item for item in engine.evaluate(record)}

    assert set(matches) == {"custom", "default"}
    assert not matches["custom"].ambiguous
    assert matches["default"].ambiguous


def test_subject_matching_custom_clues_and_empty_lists_affect_only_fallback(tmp_path):
    custom = ConflictSubjectPolicy(
        single_tags=("single clue",), count_tags=("one clue", "another count"),
        multiple_tags=("many clue",),
    )
    empty = ConflictSubjectPolicy(single_tags=(), count_tags=(), multiple_tags=())
    assert ConflictRuleEngine._single_subject(["single clue"], custom)
    assert ConflictRuleEngine._single_subject(["one clue"], custom)
    assert ConflictRuleEngine._single_subject(["one clue", "single clue"], custom)
    assert not ConflictRuleEngine._single_subject(
        ["one clue", "another count"], custom
    )
    assert not ConflictRuleEngine._single_subject(["single clue", "many clue"], custom)
    assert not ConflictRuleEngine._single_subject(["solo", "1girl"], empty)

    relationship = _relationship("same_character")
    engine = _engine(relationship, subject_matching=ConflictSubjectPolicy(
        single_tags=(), count_tags=(), multiple_tags=("solo",),
    ))
    record = _record(tmp_path)
    record.annotation.sdxl_tags = ["red", "blue", "solo"]
    assert engine.evaluate(record)[0].ambiguous

    character = record.annotation.add_character(role="subject")
    character.tags["appearance"] = ["red", "blue"]
    matches = engine.evaluate(record)
    assert len(matches) == 1
    assert matches[0].character_slot == character.slot
    assert not matches[0].ambiguous


def test_same_object_scope_preserves_confirmed_owner_boundaries(tmp_path):
    relationship = _relationship("same_object")
    engine = _engine(relationship)
    separate = _record(tmp_path, "separate.png")
    first = separate.annotation.add_object(identity_tag="first object")
    first.tags = ["red"]
    second = separate.annotation.add_object(identity_tag="second object")
    second.tags = ["blue"]

    assert engine.evaluate(separate) == []

    same = _record(tmp_path, "same.png")
    item = same.annotation.add_object(identity_tag="one object")
    item.tags = ["red", "blue"]
    matches = engine.evaluate(same)

    assert len(matches) == 1
    assert matches[0].object_slot == item.slot
    assert matches[0].owner_id == item.id
    assert not matches[0].ambiguous


def test_unowned_object_conflict_stays_ambiguous(tmp_path):
    relationship = _relationship("same_object")
    engine = _engine(relationship)
    record = _record(tmp_path)
    record.annotation.sdxl_tags = ["red", "blue"]

    matches = engine.evaluate(record)

    assert len(matches) == 1
    assert matches[0].ambiguous


def test_reviewed_exception_tag_suppresses_only_its_canonical_rule(tmp_path):
    relationship = _relationship("same_character")
    policy = ConflictAllowPolicy(
        ALLOW_ANY,
        (
            ConflictAllowCondition(
                REVIEWED_EXCEPTION_TAGS,
                tag_ids=("two_tone",),
            ),
        ),
    )
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry(
            (relationship,),
            tags=type(
                "Tags",
                (),
                {
                    "tags": {},
                    "find": lambda _self, value: type(
                        "Tag", (), {"id": str(value).replace(" ", "_")}
                    )(),
                },
            )(),
        )
    )
    engine = ConflictRuleEngine(
        [
            ConflictRule(
                "legacy-rule-id", [], scope="same_character",
                relationship_id=relationship.id, allow_when=policy,
            )
        ],
        evaluator,
    )
    record = _record(tmp_path)
    character = record.annotation.add_character(role="subject")
    character.tags["appearance"] = ["red", "blue", "two tone"]

    assert engine.evaluate(record) == []

    character.tags["appearance"] = ["red", "blue"]
    assert len(engine.evaluate(record)) == 1

    record.annotation.source["accepted_conflict_rules"] = [relationship.id]
    assert engine.evaluate(record) == []


def test_confirmed_owner_separation_can_allow_image_wide_family(tmp_path):
    relationship = _relationship("image")
    policy = ConflictAllowPolicy(
        conditions=(ConflictAllowCondition(CONFIRMED_OWNER_SEPARATION),)
    )
    engine = _engine(relationship, policy)
    record = _record(tmp_path)
    first = record.annotation.add_character(role="subject")
    first.tags["appearance"] = ["red"]
    second = record.annotation.add_character(role="background")
    second.tags["appearance"] = ["blue"]

    assert engine.evaluate(record) == []

    second.tags["appearance"] = ["red", "blue"]
    assert len(engine.evaluate(record)) == 1


def test_subject_count_alone_never_suppresses_unknown_same_owner_match(tmp_path):
    relationship = _relationship("same_character")
    policy = ConflictAllowPolicy(
        conditions=(
            ConflictAllowCondition(SUBJECT_COUNT, minimum_subjects=2),
        )
    )
    engine = _engine(relationship, policy)
    record = _record(tmp_path)
    record.annotation.sdxl_tags = ["red", "blue", "2girls"]

    matches = engine.evaluate(record)

    assert len(matches) == 1
    assert matches[0].ambiguous


def test_load_synthesizes_active_canonical_rules_without_legacy_shims(
    tmp_path, monkeypatch,
):
    tags = TagDatabase(tmp_path / "tags.json")
    red = tags.add_known_tag("red", category="other")
    blue = tags.add_known_tag("blue", category="other")
    tags.save()
    relationship = KnowledgeRelationship(
        "user.canonical.contrary",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", red.id, red.display),
            RelationshipEndpoint("tag", blue.id, blue.display),
        ),
        directed=False,
        scope="image",
        label="Canonical only",
        layer="user",
        source="user_review",
    )
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry((relationship,), tags=tags)
    )
    monkeypatch.setattr(
        "core.relationship_evaluator.active_relationship_evaluator",
        lambda *_args, **_kwargs: evaluator,
    )
    path = tmp_path / "conflicts.json"
    path.write_text(json.dumps({"schema_version": 3, "rules": []}), encoding="utf-8")

    engine = ConflictRuleEngine.load(path, tags=tags)

    assert [rule.id for rule in engine.rules] == [relationship.id]
    assert engine.effective_tags(engine.rules[0]) == ["red", "blue"]


def test_canonical_subject_matching_is_loaded_from_relationship_authority(
    tmp_path, monkeypatch,
):
    tags = TagDatabase(tmp_path / "tags.json")
    red = tags.add_known_tag("red", category="other")
    blue = tags.add_known_tag("blue", category="other")
    tags.save()
    subject_matching = ConflictSubjectPolicy(
        single_tags=("only character",), count_tags=(), multiple_tags=()
    )
    relationship = KnowledgeRelationship(
        "user.canonical.subject-matching",
        SCOPED_CONSTRAINT,
        (
            RelationshipEndpoint("tag", red.id, red.display),
            RelationshipEndpoint("tag", blue.id, blue.display),
        ),
        directed=False,
        scope="same_character",
        label="Canonical subject matching",
        layer="user",
        source="user_review",
        extras={"subject_matching": subject_matching.to_dict()},
    )
    evaluator = RelationshipEvaluator(
        KnowledgeRelationshipRegistry((relationship,), tags=tags)
    )
    monkeypatch.setattr(
        "core.relationship_evaluator.active_relationship_evaluator",
        lambda *_args, **_kwargs: evaluator,
    )
    path = tmp_path / "conflicts.json"
    path.write_text(json.dumps({"schema_version": 3, "rules": []}), encoding="utf-8")

    engine = ConflictRuleEngine.load(path, tags=tags)
    record = _record(tmp_path)
    record.annotation.sdxl_tags = ["red", "blue", "only character"]
    matches = engine.evaluate(record)

    assert engine.rules[0].subject_matching == subject_matching
    assert len(matches) == 1
    assert not matches[0].ambiguous


def test_subject_policy_extension_preserves_legacy_positional_rule_arguments():
    rule = ConflictRule("legacy", ["red", "blue"], "same_character", "", "mutually_exclusive",
                        "warning", "", "", ConflictAllowPolicy(), ("old-rule",))
    assert rule.legacy_ids == ("old-rule",)
    assert rule.subject_matching == ConflictSubjectPolicy()
