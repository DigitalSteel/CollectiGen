#!/usr/bin/env python3
"""Fail-closed shipped Allowed Details and composition audit for KM-04."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from core.allowed_dimension_policy import (  # noqa: E402
    SCOPE_ROLE_KEY,
    SCOPE_ROLE_SELECTION,
    VALUE_SCOPE_ONLY,
    VALUE_SCOPE_UNREVIEWED,
)
from core.category_registry import CategoryRegistry  # noqa: E402
from core.default_sync import load_effective_tag_defaults  # noqa: E402
from core.knowledge_engine import FoundationKnowledge  # noqa: E402
from core.knowledge_relationships import (  # noqa: E402
    ALLOWED_DIMENSION,
    ALLOWED_DIMENSION_STATE,
    MODIFIER_VALUE,
    NO_ALLOWED_DIMENSIONS,
)
from core.relationship_store import RelationshipStore  # noqa: E402
from core.reviewed_tag_semantics import (  # noqa: E402
    REVIEWED_TAG_SEMANTICS_COMPILER,
    load_reviewed_tag_semantic_audits,
)
from core.tag_collection import normalize_tag  # noqa: E402


DEFAULTS = ROOT / "data" / "defaults"
AUDITS = ROOT / "tools" / "tag-semantic-audits"

COMPLETE_ORDINARY_COLOR_IDS = frozenset(
    {
        "aqua",
        "foundation_black",
        "foundation_blue",
        "brown",
        "foundation_green",
        "grey",
        "orange",
        "pink",
        "purple",
        "foundation_red",
        "foundation_white",
        "yellow",
    }
)


def audit_allowed_dimension_policies() -> tuple[dict[str, Any], tuple[str, ...]]:
    effective = load_effective_tag_defaults(DEFAULTS)
    tags = {str(item["id"]): item for item in effective.tags}
    names: dict[str, list[str]] = {}
    for tag_id, item in tags.items():
        name = normalize_tag(str(item.get("display") or ""))
        if name:
            names.setdefault(name, []).append(tag_id)
    categories = CategoryRegistry(
        DEFAULTS / "categories.json",
        ROOT / ".missing-policy-audit-categories.json",
    )
    foundation = FoundationKnowledge(
        DEFAULTS / "modifiers.json", DEFAULTS / "concepts.json"
    )
    relationships = tuple(
        RelationshipStore(DEFAULTS / "relationships.json").relationships.values()
    )
    issues: list[str] = []

    def canonical_family(value: str) -> str:
        return foundation.canonical_modifier_group(str(value), categories)

    def canonical_value_id(endpoint: Any) -> str:
        if endpoint.kind == "tag" and endpoint.id in tags:
            return str(endpoint.id)
        name = normalize_tag(str(endpoint.label or endpoint.id))
        owners = tuple(names.get(name, ()))
        if len(owners) != 1:
            issues.append(
                f"Modifier endpoint {endpoint.kind}:{endpoint.id!r} does not "
                "resolve to one live stable Tag."
            )
            return ""
        return owners[0]

    active_allowed = tuple(
        relationship
        for relationship in relationships
        if relationship.kind == ALLOWED_DIMENSION and not relationship.disabled
    )
    disabled_allowed = tuple(
        relationship
        for relationship in relationships
        if relationship.kind == ALLOWED_DIMENSION and relationship.disabled
    )
    normalized_owners: dict[tuple[str, str], list[str]] = {}
    allowed_values: dict[tuple[str, str, str], list[str]] = {}
    active_by_source: dict[str, list[str]] = {}
    explicit_none_count = 0
    explicit_none_conflict_count = 0
    active_unreviewed_relationships = 0
    active_unreviewed = 0
    for relationship in active_allowed:
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        if source is None or source.kind != "tag" or source.id not in tags:
            issues.append(
                f"Allowed Details relationship {relationship.id!r} has no live Tag owner."
            )
            continue
        active_by_source.setdefault(source.id, []).append(relationship.id)
        if not relationship.reviewed:
            active_unreviewed_relationships += 1
            issues.append(
                f"Active Allowed Details relationship {relationship.id!r} "
                "is not reviewed."
            )
        if (
            len(targets) == 1
            and targets[0].kind == ALLOWED_DIMENSION_STATE
            and targets[0].id == NO_ALLOWED_DIMENSIONS
        ):
            explicit_none_count += 1
            family = NO_ALLOWED_DIMENSIONS
        elif targets and targets[0].kind == "modifier_dimension":
            family = canonical_family(targets[0].id)
            details = dict(relationship.details)
            mode = str(details.get("value_scope") or VALUE_SCOPE_UNREVIEWED)
            if mode == VALUE_SCOPE_UNREVIEWED:
                active_unreviewed += 1
                issues.append(
                    f"Active Allowed Details relationship {relationship.id!r} "
                    "still has an unreviewed value scope."
                )
            elif mode != VALUE_SCOPE_ONLY:
                issues.append(
                    f"Active shipped Allowed Details relationship {relationship.id!r} "
                    f"uses broad value scope {mode!r}."
                )
            if len(targets) < 2:
                issues.append(
                    f"Active Allowed Details relationship {relationship.id!r} "
                    "does not name an exact supported value."
                )
            for endpoint in targets[1:]:
                role = str(
                    endpoint.extras.get(SCOPE_ROLE_KEY) or SCOPE_ROLE_SELECTION
                )
                value_id = canonical_value_id(endpoint)
                if endpoint.kind != "tag" or role != SCOPE_ROLE_SELECTION:
                    issues.append(
                        f"Active Allowed Details relationship {relationship.id!r} "
                        "is not an exact selected-Tag policy."
                    )
                if value_id:
                    allowed_values.setdefault(
                        (source.id, family, value_id), []
                    ).append(relationship.id)
        else:
            family = "unsupported"
            issues.append(
                f"Allowed Details relationship {relationship.id!r} has an unsupported shape."
            )
        normalized_owners.setdefault((source.id, family), []).append(
            relationship.id
        )

    for relationship in active_allowed:
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        if (
            source is not None
            and len(targets) == 1
            and targets[0].kind == ALLOWED_DIMENSION_STATE
            and targets[0].id == NO_ALLOWED_DIMENSIONS
            and len(active_by_source.get(source.id, ())) != 1
        ):
            explicit_none_conflict_count += 1
            issues.append(
                f"Explicit no-details relationship {relationship.id!r} is not "
                "the Base Tag's only active Allowed Details policy."
            )

    duplicate_family_count = 0
    for key, relationship_ids in normalized_owners.items():
        if len(relationship_ids) > 1:
            duplicate_family_count += 1
            issues.append(
                f"Tag/family {key!r} has more than one active Allowed Details "
                f"record: {', '.join(sorted(relationship_ids))}."
            )

    active_compositions = tuple(
        relationship
        for relationship in relationships
        if relationship.kind == MODIFIER_VALUE and not relationship.disabled
    )
    unreviewed_composition_count = 0
    composition_keys: dict[tuple[str, str, str], list[str]] = {}
    for relationship in active_compositions:
        if not relationship.reviewed:
            unreviewed_composition_count += 1
            issues.append(
                f"Active Modifier Value relationship {relationship.id!r} is not reviewed."
            )
        details = dict(relationship.details)
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        base_id = str(details.get("base_tag_id") or "")
        family = canonical_family(
            str(details.get("modifier_dimension_id") or "")
        )
        if (
            source is None
            or source.kind != "tag"
            or source.id not in tags
            or base_id not in tags
            or len(targets) != 1
            or not family
        ):
            issues.append(
                f"Modifier Value relationship {relationship.id!r} has incomplete "
                "stable compound authority."
            )
            continue
        value_id = canonical_value_id(targets[0])
        if value_id:
            composition_keys.setdefault(
                (base_id, family, value_id), []
            ).append(relationship.id)

    missing_composition_count = 0
    for key, relationship_ids in allowed_values.items():
        compositions = composition_keys.get(key, ())
        if len(relationship_ids) != 1 or not compositions:
            missing_composition_count += 1
            issues.append(
                f"Allowed Details value {key!r} resolves through "
                f"{len(relationship_ids)} policies and {len(compositions)} exact "
                "compositions."
            )
    composition_only_count = sum(
        key not in allowed_values for key in composition_keys
    )

    color_values_by_base: dict[str, set[str]] = {}
    for base_id, family, value_id in allowed_values:
        if family == "modifier_color":
            color_values_by_base.setdefault(base_id, set()).add(value_id)
    complete_color_family_ids = tuple(
        sorted(
            base_id
            for base_id, value_ids in color_values_by_base.items()
            if COMPLETE_ORDINARY_COLOR_IDS <= value_ids
        )
    )
    teal_owners = tuple(names.get("teal", ()))
    teal_id = teal_owners[0] if len(teal_owners) == 1 else ""
    if not teal_id:
        issues.append(
            "The complete ordinary color-family invariant cannot resolve one live teal Tag."
        )
    missing_teal_complete_color_family_count = 0
    if teal_id:
        for base_id in complete_color_family_ids:
            if teal_id not in color_values_by_base[base_id]:
                missing_teal_complete_color_family_count += 1
                issues.append(
                    f"Complete ordinary color family {base_id!r} omits the reviewed teal value."
                )

    audits = load_reviewed_tag_semantic_audits(AUDITS)
    retirement_items = tuple(
        (audit, item)
        for audit in audits
        for item in audit.get("allowed_dimension_retirements", ())
    )
    by_id = {relationship.id: relationship for relationship in relationships}
    disabled_retirement_count = 0
    superseded_retirement_count = 0
    for audit, item in retirement_items:
        relationship_id = str(item["relationship_id"])
        relationship = by_id.get(relationship_id)
        if relationship is None:
            issues.append(
                f"Reviewed policy retirement {relationship_id!r} is missing."
            )
            continue
        details = dict(relationship.details)
        if (
            relationship.disabled
            and details.get("operation") == "reviewed_policy_retirement"
            and details.get("retirement_cohort_id") == audit.get("cohort_id")
        ):
            disabled_retirement_count += 1
        elif (
            not relationship.disabled
            and details.get("default_compiler")
            == REVIEWED_TAG_SEMANTICS_COMPILER
            and details.get("audit_cohort_id") == audit.get("cohort_id")
        ):
            superseded_retirement_count += 1
        else:
            issues.append(
                f"Reviewed policy retirement {relationship_id!r} is neither "
                "disabled history nor its audited replacement."
            )

    summary = {
        "relationship_count": len(relationships),
        "allowed_dimension_count": len(active_allowed) + len(disabled_allowed),
        "active_allowed_dimension_count": len(active_allowed),
        "disabled_allowed_dimension_count": len(disabled_allowed),
        "explicit_none_count": explicit_none_count,
        "explicit_none_conflict_count": explicit_none_conflict_count,
        "active_unreviewed_relationship_count": active_unreviewed_relationships,
        "active_unreviewed_scope_count": active_unreviewed,
        "normalized_duplicate_family_count": duplicate_family_count,
        "allowed_value_path_count": len(allowed_values),
        "modifier_value_count": len(active_compositions),
        "unreviewed_modifier_value_count": unreviewed_composition_count,
        "missing_exact_composition_count": missing_composition_count,
        "conservative_composition_only_count": composition_only_count,
        "complete_ordinary_color_family_count": len(complete_color_family_ids),
        "missing_teal_complete_color_family_count": (
            missing_teal_complete_color_family_count
        ),
        "reviewed_retirement_count": len(retirement_items),
        "disabled_retirement_count": disabled_retirement_count,
        "superseded_retirement_count": superseded_retirement_count,
    }
    return summary, tuple(issues)


def main() -> int:
    summary, issues = audit_allowed_dimension_policies()
    print(json.dumps(summary, indent=2, sort_keys=True))
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}", file=sys.stderr)
        return 1
    print("Allowed Details policies are exact, fully reviewed, and composition-closed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
