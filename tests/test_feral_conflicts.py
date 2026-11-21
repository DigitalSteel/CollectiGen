from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest

from core.annotation import ImageAnnotation
from core.conflict_rules import ConflictRuleEngine
from core.default_sync import load_effective_tag_defaults
from core.knowledge_relationships import KnowledgeRelationship, KnowledgeRelationshipRegistry
from core.relationship_evaluator import RelationshipEvaluator
from core.image_record import ImageRecord
from core.tag_database import TagDatabase


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "body.feral_vs_"
FERAL = ("feral", "feral female", "feral male")
FURRY = ("furry", "furry female", "furry male", "furry hybrid")
HUMANOID = ("kemonomimi", "cat girl", "cat boy", "dog girl", "dog boy",
            "fox girl", "fox boy", "wolf girl", "wolf boy")


@pytest.fixture(scope="module")
def evaluator(tmp_path_factory):
    effective = load_effective_tag_defaults(ROOT / "data/defaults")
    path = tmp_path_factory.mktemp("feral-defaults") / "tags.json"
    path.write_text(json.dumps({"schema_version": TagDatabase.SCHEMA_VERSION,
                                "tags": list(effective.tags)}), encoding="utf-8")
    tags = TagDatabase(path)
    payload = json.loads((ROOT / "data/defaults/relationships.json").read_text(encoding="utf-8"))
    return RelationshipEvaluator(KnowledgeRelationshipRegistry(
        (KnowledgeRelationship.from_dict(item) for item in payload["relationships"]), tags=tags,
    ))


@pytest.fixture
def engine(evaluator, monkeypatch):
    monkeypatch.setattr("core.relationship_evaluator.active_relationship_evaluator", lambda *_a, **_k: evaluator)
    result = ConflictRuleEngine.load(ROOT / "data/defaults/conflicts.json")
    result.rules = [rule for rule in result.rules if rule.id.startswith(PREFIX)]
    assert len(result.rules) == 10
    return result


def record(tmp_path, tags):
    result = ImageRecord(tmp_path / "synthetic.png", auto_load=False)
    result.loaded = True
    result.annotation = ImageAnnotation("synthetic.png")
    result.annotation.sdxl_tags = list(tags)
    return result


@pytest.mark.parametrize("feral,other", product(FERAL, FURRY + HUMANOID))
def test_single_subject_body_types_conflict_without_mutation(engine, tmp_path, feral, other):
    image = record(tmp_path, ["solo", feral, other])
    before = image.annotation.to_dict()
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert not matches[0].ambiguous
    assert set(matches[0].found_tags) == {feral, other}
    assert image.annotation.to_dict() == before


@pytest.mark.parametrize("tags", [
    ["feral", "feral female"], ["feral", "feral male"],
    ["furry", "furry female", "furry hybrid"],
    ["feral", "anthropomorphic"], ["feral female", "anthropomorphic"],
    ["feral", "animal ears", "wolf ears", "wolf tail", "body fur", "all fours"],
    ["feral", "wolf"], ["feral", "feral with kemonomimi"],
    ["feral", "animal focus"], ["feral female", "animal focus"],
    ["feral", "animal"],
    ["feral with kemonomimi", "kemonomimi"],
    ["feral", "furry with furry"], ["feral", "furry with non-furry"],
    ["feral", "furrification"],
    ["kemonomimi", "wolf girl"], ["cat girl", "dog girl"],
])
def test_compatible_broad_specific_anatomy_and_scene_tags(engine, tmp_path, tags):
    assert engine.evaluate(record(tmp_path, ["solo", *tags])) == []


@pytest.mark.parametrize("subject", ["2girls", "multiple characters", ""])
def test_unowned_multiple_or_unknown_subjects_are_ambiguous(engine, tmp_path, subject):
    matches = engine.evaluate(record(tmp_path, [subject, "feral female", "furry female"]))
    assert len(matches) == 1
    assert matches[0].ambiguous


def test_separate_owners_and_same_owner_conflicts(engine, tmp_path):
    image = record(tmp_path, ["2girls"])
    first = image.annotation.add_character(role="subject")
    second = image.annotation.add_character(role="subject")
    first.tags["appearance"] = ["feral female"]
    second.tags["appearance"] = ["furry female"]
    assert engine.evaluate(image) == []
    first.tags["appearance"].append("furry hybrid")
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert matches[0].character_slot == first.slot
    assert not matches[0].ambiguous


def test_screenshot_combination_undo_and_explicit_exception(engine, tmp_path):
    image = record(tmp_path, ["1girl", "solo", "feral", "feral female", "wolf girl"])
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert not matches[0].ambiguous
    assert set(matches[0].found_tags) == {"feral", "feral female", "wolf girl"}
    image.annotation.sdxl_tags.remove("wolf girl")
    assert engine.evaluate(image) == []
    image.annotation.sdxl_tags.append("wolf girl")
    assert len(engine.evaluate(image)) == 1
    image.annotation.source["accepted_conflict_rules"] = [matches[0].rule.id]
    assert engine.evaluate(image) == []
    assert len(engine.evaluate(image, include_accepted=True)) == 1


def test_existing_aliases_use_canonical_furry_branch(engine, tmp_path):
    matches = engine.evaluate(record(tmp_path, ["solo", "feral female", "furry girl"]))
    assert len(matches) == 1
    assert not matches[0].ambiguous
