from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.category_base_relationships import (  # noqa: E402
    category_base_compatibility_payload,
    category_base_relationship_index,
)
from core.category_registry import CategoryRecord, CategoryRegistry  # noqa: E402
from core.default_sync import resolve_effective_tag_defaults  # noqa: E402
from core.knowledge_engine import FoundationKnowledge  # noqa: E402
from core.knowledge_relationships import KnowledgeRelationship  # noqa: E402
from core.relationship_store import RelationshipStore  # noqa: E402
from core.reusable_modifier_projection import (  # noqa: E402
    reusable_modifier_compatibility_index,
)
from core.scoped_constraint_projection import (  # noqa: E402
    scoped_constraint_compatibility_index,
)
from core.tag_database import TagDatabase, TagRecord  # noqa: E402
from core.tag_alias_relationships import (  # noqa: E402
    tag_alias_compatibility_index,
)
from core.tag_relationship_compatibility import (  # noqa: E402
    tag_relationship_compatibility_payload,
)
from core.tag_semantic_relationships import (  # noqa: E402
    tag_semantic_relationship_index,
)


DEFAULTS = ROOT / "data" / "defaults"
PRE_RETIREMENT_REF = "b3287b18"
TAG_LAYER_NAMES = (
    "foundation_tags.json",
    "community_tags.json",
    "promoted_tags.json",
)
# 2026-09-09: reviewed removal of arm/hand height and decorative-blush
# guarantees changes only arm_up, arms_up, blush_stickers, raised_fist and salute.
# Their exact before/after compatibility fields were compared against 822a4892.
# BUG-212: only caret_q_caret and sitting_split lose one unsupported implication.
# f122d825: restore black_leather_jacket implications, hand_in_panties and
# platform_footwear aliases, and subject_background category. Exact snapshots
# against f122d825^ differ only by those three projected Tags and one category.
# C4 adds five reviewed Anohana/Nagatoro alias values without changing counts.
# C4 final defaults: approved aliases/categories, ten feral conflicts and removed
# unsupported animal-focus, crop-top, drawer and parted-lips guarantees.
# Exact projected fields were compared with 369e60c1 before refreshing this pin.
EXPECTED_SUMMARY: dict[str, Any] = {
    "digest": "1e9ac044ce7822e5a6fbd115ce5695f11c31efe99578812785c96bb962c05982",
    "projected_tag_count": 12628,
    "category_count": 264,
    "field_counts": {
        "aliases": 8103,
        "parent": 5910,
        "attributes": 1653,
        "implies": 1402,
        "allowed_modifier_groups": 149,
        "conflicts": 85
    }
}
EXPECTED_PRE_RETIREMENT_SUMMARY: dict[str, Any] = {
    "digest": "f4d921d064894ac8c63140e1d0e21ab02b87756338628d6d36c89d72a71f3db4",
    "projected_tag_count": 12148,
    "category_count": 259,
    "field_counts": {
        "aliases": 8094,
        "parent": 5444,
        "attributes": 1182,
        "implies": 1408,
        "allowed_modifier_groups": 138,
        "conflicts": 69,
    },
}
REVIEWED_BASELINE_DIFFERENCES = (
    "tags:bandaid",
    "tags:black_border",
    "tags:fire",
    "tags:foundation_hair",
    "tags:long_hair",
    "tags:penis_in_panties",
    "tags:pink_blood",
    "tags:short_hair",
)


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain one JSON object.")
    return payload


def _effective_records(
    payloads: Iterable[dict[str, Any]],
) -> tuple[dict[str, Any], ...]:
    values = tuple(payloads)
    promoted = values[-1]
    effective = resolve_effective_tag_defaults(
        (
            (
                item
                for item in payload.get("tags", ())
                if isinstance(item, dict)
            )
            for payload in values
        ),
        removed_tag_ids=promoted.get("removed_tag_ids", ()),
        merged_tag_ids=dict(promoted.get("merged_tag_ids") or {}),
    )
    return effective.tags


def _tag_values(record: TagRecord) -> dict[str, Any]:
    values: dict[str, Any] = {}
    if record.aliases:
        values["aliases"] = list(record.aliases)
    if record.parent_id:
        values["parent"] = record.parent_id
    if record.attributes:
        values["attributes"] = list(record.attributes)
    if record.implies:
        values["implies"] = list(record.implies)
    if record.allowed_modifier_groups:
        values["allowed_modifier_groups"] = list(record.allowed_modifier_groups)
    if record.conflicts:
        values["conflicts"] = list(record.conflicts)
    return values


def _category_values(record: CategoryRecord) -> dict[str, str]:
    return {
        "base_tag_id": record.base_tag_id,
        "base_tag_policy": record.base_tag_policy,
    }


def _snapshot(
    tag_records: Iterable[TagRecord],
    category_records: Iterable[CategoryRecord],
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "tags": {
            record.id: values
            for record in sorted(tag_records, key=lambda item: item.id)
            if (values := _tag_values(record))
        },
        "categories": {
            record.id: _category_values(record)
            for record in sorted(category_records, key=lambda item: item.id)
        },
    }


def current_snapshot() -> dict[str, Any]:
    tag_payloads = tuple(_read_json(DEFAULTS / name) for name in TAG_LAYER_NAMES)
    tag_view = TagDatabase(
        ROOT / "tests" / "fixtures" / "__missing_historical_tags__.json"
    )
    tag_view.tags = {
        str(item.get("id") or ""): TagRecord.from_dict(item)
        for item in _effective_records(tag_payloads)
        if str(item.get("id") or "")
    }
    tag_view._rebuild_lookup()
    categories = CategoryRegistry(
        DEFAULTS / "categories.json",
        ROOT / "tests" / "fixtures" / "__missing_historical_categories__.json",
    )
    foundation = FoundationKnowledge(
        DEFAULTS / "modifiers.json", DEFAULTS / "concepts.json"
    )
    relationships = tuple(
        RelationshipStore(DEFAULTS / "relationships.json").relationships.values()
    )
    semantic_index = tag_semantic_relationship_index(relationships)
    alias_index = tag_alias_compatibility_index(relationships)
    modifier_index = reusable_modifier_compatibility_index(
        tag_view,
        relationships,
        categories=categories,
        foundation=foundation,
    )
    constraint_index = scoped_constraint_compatibility_index(relationships)
    category_index = category_base_relationship_index(relationships)
    projected_tags = (
        TagRecord.from_dict(
            tag_relationship_compatibility_payload(
                record,
                relationships,
                tags=tag_view,
                categories=categories,
                foundation=foundation,
                alias_index=alias_index,
                semantic_index=semantic_index,
                modifier_index=modifier_index,
                constraint_index=constraint_index,
            )
        )
        for record in tag_view.tags.values()
    )
    projected_categories = (
        CategoryRecord.from_dict(
            category_base_compatibility_payload(record, category_index),
            source="historical_output_audit",
        )
        for record in categories.categories.values()
    )
    return _snapshot(projected_tags, projected_categories)


def baseline_snapshot(ref: str = PRE_RETIREMENT_REF) -> dict[str, Any]:
    def git_json(relative: str) -> dict[str, Any]:
        completed = subprocess.run(
            ["git", "show", f"{ref}:{relative}"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        payload = json.loads(completed.stdout.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"Historical {relative} must contain one JSON object.")
        return payload

    payloads = tuple(
        git_json(f"data/defaults/{name}") for name in TAG_LAYER_NAMES
    )
    tag_view = TagDatabase(
        ROOT / "tests" / "fixtures" / "__missing_historical_baseline_tags__.json"
    )
    tag_view.tags = {
        str(item.get("id") or ""): TagRecord.from_dict(item)
        for item in _effective_records(payloads)
        if str(item.get("id") or "")
    }
    tag_view._rebuild_lookup()
    category_payload = git_json("data/defaults/categories.json")
    categories = CategoryRegistry(
        DEFAULTS / "categories.json",
        ROOT / "tests" / "fixtures" / "__missing_historical_baseline_categories__.json",
    )
    categories.categories = {
        record.id: record
        for record in (
            CategoryRecord.from_dict(item, source="historical_output_baseline")
            for item in category_payload.get("categories", ())
            if isinstance(item, dict)
        )
    }
    foundation = FoundationKnowledge(
        DEFAULTS / "modifiers.json", DEFAULTS / "concepts.json"
    )
    relationship_payload = git_json("data/defaults/relationships.json")
    relationships = tuple(
        KnowledgeRelationship.from_dict(item)
        for item in relationship_payload.get("relationships", ())
        if isinstance(item, dict)
    )
    semantic_index = tag_semantic_relationship_index(relationships)
    alias_index = tag_alias_compatibility_index(relationships)
    modifier_index = reusable_modifier_compatibility_index(
        tag_view,
        relationships,
        categories=categories,
        foundation=foundation,
    )
    constraint_index = scoped_constraint_compatibility_index(relationships)
    category_index = category_base_relationship_index(relationships)
    projected_tags = (
        TagRecord.from_dict(
            tag_relationship_compatibility_payload(
                record,
                relationships,
                tags=tag_view,
                categories=categories,
                foundation=foundation,
                alias_index=alias_index,
                semantic_index=semantic_index,
                modifier_index=modifier_index,
                constraint_index=constraint_index,
            )
        )
        for record in tag_view.tags.values()
    )
    projected_categories = (
        CategoryRecord.from_dict(
            category_base_compatibility_payload(record, category_index),
            source="historical_output_baseline",
        )
        for record in categories.categories.values()
    )
    return _snapshot(projected_tags, projected_categories)


def snapshot_summary(snapshot: dict[str, Any]) -> dict[str, Any]:
    encoded = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    field_counts = {
        field: sum(field in values for values in snapshot["tags"].values())
        for field in (
            "aliases",
            "parent",
            "attributes",
            "implies",
            "allowed_modifier_groups",
            "conflicts",
        )
    }
    return {
        "digest": hashlib.sha256(encoded).hexdigest(),
        "projected_tag_count": len(snapshot["tags"]),
        "category_count": len(snapshot["categories"]),
        "field_counts": field_counts,
    }


def _differences(
    current: dict[str, Any], baseline: dict[str, Any]
) -> tuple[str, ...]:
    differences = []
    for collection in ("tags", "categories"):
        current_values = current[collection]
        baseline_values = baseline[collection]
        for stable_id in sorted(set(current_values) | set(baseline_values)):
            if current_values.get(stable_id) != baseline_values.get(stable_id):
                differences.append(f"{collection}:{stable_id}")
    return tuple(differences)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check relationship-derived old-reader output against the reviewed "
            "pre-retirement baseline."
        )
    )
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--verify-baseline-ref",
        action="store_true",
        help="Also compare the stored baseline with its Git source checkpoint.",
    )
    args = parser.parse_args()
    current = current_snapshot()
    summary = snapshot_summary(current)
    print(json.dumps(summary, sort_keys=True))
    if (args.check or args.verify_baseline_ref) and summary != EXPECTED_SUMMARY:
        print("Historical relationship-output summary is out of date.")
        return 1
    if args.verify_baseline_ref:
        baseline = baseline_snapshot()
        baseline_summary = snapshot_summary(baseline)
        differences = _differences(current, baseline)
        if (
            baseline_summary != EXPECTED_PRE_RETIREMENT_SUMMARY
            or differences != REVIEWED_BASELINE_DIFFERENCES
        ):
            print(json.dumps(baseline_summary, sort_keys=True))
            print(
                "Historical relationship-output baseline differs: "
                + ", ".join(differences[:10])
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
