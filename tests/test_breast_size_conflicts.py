from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.annotation import ImageAnnotation
from core.conflict_rules import ConflictRuleEngine
from core.image_record import ImageRecord
from core.knowledge_relationships import KnowledgeRelationship, KnowledgeRelationshipRegistry
from core.relationship_evaluator import RelationshipEvaluator


ROOT = Path(__file__).resolve().parents[1]
RULE_ID = "body.breast_size.contrary"


@pytest.fixture
def engine(monkeypatch):
    payload = json.loads((ROOT / "data/defaults/relationships.json").read_text(encoding="utf-8"))
    relationships = [KnowledgeRelationship.from_dict(item) for item in payload["relationships"]
                     if item["id"] == RULE_ID]
    assert len(relationships) == 1, "Shipped breast-size conflict rule is missing"
    evaluator = RelationshipEvaluator(KnowledgeRelationshipRegistry(relationships))
    monkeypatch.setattr("core.relationship_evaluator.active_relationship_evaluator", lambda *_a, **_k: evaluator)
    return ConflictRuleEngine.load(ROOT / "data/defaults/conflicts.json")


def record(tmp_path, tags):
    result = ImageRecord(tmp_path / "synthetic.png", auto_load=False)
    result.loaded = True
    result.annotation = ImageAnnotation("synthetic.png")
    result.annotation.sdxl_tags = list(tags)
    return result


@pytest.mark.parametrize("subject", ["1girl", "solo"])
def test_single_subject_sizes_are_a_definite_diagnostic(engine, tmp_path, subject):
    image = record(tmp_path, [subject, "medium breasts", "large breasts", "breasts"])
    before = image.annotation.to_dict()
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert matches[0].rule.id == RULE_ID
    assert not matches[0].ambiguous
    assert set(matches[0].found_tags) == {"medium breasts", "large breasts"}
    assert image.annotation.to_dict() == before
    image.annotation.sdxl_tags.remove("medium breasts")
    assert engine.evaluate(image) == []
    image.annotation.sdxl_tags.append("medium breasts")
    assert len(engine.evaluate(image)) == 1


@pytest.mark.parametrize("subject", ["2girls", "1girl, 1boy", ""])
def test_unowned_sizes_need_ownership_review(engine, tmp_path, subject):
    image = record(tmp_path, subject.split(", ") + ["medium breasts", "large breasts"])
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert matches[0].ambiguous


def test_separate_subjects_can_have_different_sizes(engine, tmp_path):
    image = record(tmp_path, ["2girls"])
    first = image.annotation.add_character(role="subject")
    second = image.annotation.add_character(role="subject")
    first.tags["appearance"] = ["medium breasts"]
    second.tags["appearance"] = ["large breasts"]
    assert engine.evaluate(image) == []
    first.tags["appearance"].append("large breasts")
    matches = engine.evaluate(image)
    assert len(matches) == 1
    assert matches[0].character_slot == first.slot
    assert not matches[0].ambiguous


@pytest.mark.parametrize("size", ["small breasts", "medium breasts", "huge breasts", "gigantic breasts"])
def test_other_size_tiers_and_explicit_exception(engine, tmp_path, size):
    image = record(tmp_path, ["solo", "large breasts", size])
    assert len(engine.evaluate(image)) == 1
    image.annotation.source["accepted_conflict_rules"] = [RULE_ID]
    assert engine.evaluate(image) == []
    assert len(engine.evaluate(image, include_accepted=True)) == 1
