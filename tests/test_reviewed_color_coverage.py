from __future__ import annotations

import json
from pathlib import Path

from core.default_sync import load_effective_tag_defaults
from core.related_tag_suggestions import RelatedTagSuggestionService
from core.relationship_store import RelationshipStore
from core.tag_database import TagDatabase


ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = ROOT / "data" / "defaults"
AUDIT = ROOT / "tools" / "tag-semantic-audits" / (
    "km04_semantic_color_variants_20260908.json"
)


def _cohort() -> dict:
    return json.loads(AUDIT.read_text(encoding="utf-8"))


def _effective_tags(tmp_path: Path):
    effective = load_effective_tag_defaults(DEFAULTS)
    assert not effective.findings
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
    return effective, TagDatabase(path)


def test_reviewed_color_cohort_is_live_scoped_and_preserves_existing_tags(tmp_path):
    cohort = _cohort()
    effective, tags = _effective_tags(tmp_path)
    by_id = {record["id"]: record for record in effective.tags}

    decisions = [item for item in cohort["decisions"] if item.get("add")]
    assert len(decisions) == cohort["selection"]["new_stable_tag_count"] == 416
    assert len({item["id"] for item in decisions}) == len(decisions)
    for item in decisions:
        record = by_id[item["id"]]
        assert record["display"] == item["tag"]
        assert record["category"] == item["category"]
        assert record["notes"] == item["notes"]
        assert record.get("aliases", []) == item["aliases"] == []
        assert item["tag"] not in {"aqua", "blue", "brown", "green", "grey", "orange", "pink", "purple", "red", "white", "yellow", "teal"}

    existing = [
        entry
        for family in cohort["selection"]["reviewed_families"]
        for entry in family.get("existing", [])
    ]
    assert len(existing) == 130
    assert {entry["id"] for entry in existing} <= by_id.keys()
    assert not {item["id"] for item in decisions} & effective.removed_tag_ids

    # The reviewed correction in f122d825 restores these distinct concepts;
    # sneaker variants remain separate live identities.
    restored = {
        "aqua_footwear", "black_footwear", "blue_footwear", "brown_footwear",
        "cross_laced_footwear", "fur_trimmed_footwear", "gold_footwear",
        "green_footwear", "grey_footwear", "multicolored_footwear",
        "orange_footwear", "pink_footwear", "purple_footwear", "red_footwear",
        "toeless_footwear", "two_tone_footwear", "white_footwear",
        "winged_footwear", "yellow_footwear", "holding_footwear", "santa_boots",
    }
    assert restored <= by_id.keys()
    assert not restored & effective.removed_tag_ids
    assert tags.find("blue sneakers").id == "blue_sneakers"
    assert tags.find("pink sneakers").id == "pink_sneakers"

    sneaker_colors = set(cohort["selection"]["palette"])
    for color in sneaker_colors:
        tag = tags.find(f"{color} sneakers")
        assert tag is not None
        assert tag.id == f"{color.replace('-', '_')}_sneakers"

    promoted = json.loads(
        (DEFAULTS / "promoted_tags.json").read_text(encoding="utf-8")
    )
    for stable_id in restored:
        assert "retirement_guidance" not in by_id[stable_id]

    for record in promoted["tags"]:
        guidance = record.get("retirement_guidance") or {}
        for alternative in guidance.get("alternatives", ()):
            if str(alternative.get("label", "")).endswith(" sneakers"):
                assert alternative["tag_id"] == alternative["label"].replace(" ", "_")
                assert alternative["tag_id"] in by_id


def test_reviewed_color_relationships_are_exact_and_do_not_invent_siblings(tmp_path):
    cohort = _cohort()
    effective, tags = _effective_tags(tmp_path)
    relationships = RelationshipStore(DEFAULTS / "relationships.json").relationships.values()
    specificity = {
        tuple(endpoint.id for endpoint in relation.endpoints): relation
        for relation in relationships
        if relation.kind == "specificity"
    }
    modifier_values = {
        relation.source_endpoint.id: relation
        for relation in relationships
        if relation.kind == "modifier_value"
    }
    allowed_dimensions = {
        (
            relation.source_endpoint.id,
            dict(relation.details).get("canonical_family_id"),
        ): relation
        for relation in relationships
        if relation.kind == "allowed_dimension"
    }
    service = RelatedTagSuggestionService(tags)
    palette = set(cohort["selection"]["palette"])
    added = {item["tag"] for item in cohort["decisions"] if item.get("add")}

    for item in cohort["relationships"]:
        source = tags.find(item["source"])
        target = tags.find(item["targets"][0])
        relation = specificity[(source.id, target.id)]
        assert relation.directed and relation.reviewed and not relation.disabled
        assert dict(relation.details)["audit_cohort_id"] == cohort["cohort_id"]

    base_by_compound = {
        item["tag"]: (item["base"], item["value"])
        for item in cohort["modifier_values"]
    }
    for name in added:
        suggestions = {item.display for item in service.suggest([name], max_depth=1)}
        assert not suggestions & palette
        base, color = base_by_compound[name]
        assert base in suggestions
        compound = tags.find(name)
        modifier = modifier_values[compound.id]
        modifier_details = dict(modifier.details)
        assert modifier_details["modifier_dimension_id"] == "modifier_color"
        assert modifier_details["base_tag_id"] == tags.find(base).id
        assert tags.find(color).id in {
            endpoint.id for endpoint in modifier.target_endpoints
        }
        allowed = allowed_dimensions[(tags.find(base).id, "modifier_color")]
        allowed_values = {endpoint.label for endpoint in allowed.target_endpoints}
        assert color in allowed_values
        assert not {sibling for sibling in added if sibling.endswith(" " + base) and sibling != name} & suggestions

    assert not any(
        relation.kind == "specificity"
        and tuple(endpoint.id for endpoint in relation.endpoints)
        in {("demon_girl", "demon"), ("demon_boy", "demon")}
        for relation in relationships
    )
    assert any(
        relation.kind == "specificity"
        and tuple(endpoint.id for endpoint in relation.endpoints) == ("demon", "monster")
        for relation in relationships
    )
