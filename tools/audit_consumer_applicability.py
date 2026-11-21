from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.default_sync import load_effective_tag_defaults  # noqa: E402
from core.knowledge_relationships import (  # noqa: E402
    ASSOCIATED_CHARACTER,
    CHARACTER_SOURCE,
    CURRENT_RELATIONSHIP_KINDS,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    OTHER_APPEARANCE,
    SPECIES_TRAIT,
    VERSION_OF,
)
from core.relationship_store import RelationshipStore  # noqa: E402
from core.reviewed_tag_semantics import (  # noqa: E402
    load_reviewed_tag_identity_resolutions,
    load_reviewed_tag_semantic_audits,
)
from core.tag_collection import normalize_tag  # noqa: E402


MATRIX_PATH = ROOT / "tools" / "km05-consumer-applicability-matrix.json"
DEFAULTS_DIR = ROOT / "data" / "defaults"
IDENTITY_REVIEW_PATH = (
    ROOT / "tools" / "tag-identity-reviews" / "km04_identity_reconciliation_001.json"
)
AUDIT_DIR = ROOT / "tools" / "tag-semantic-audits"
EXPECTED_CONSUMERS = {
    "search_organization",
    "image_identification",
    "maximal_image_knowledge",
    "training_projection",
    "generation_prompt_planning",
    "import_compatibility",
}
IDENTITY_BOUND_KINDS = {
    ENTITY_TAG,
    CHARACTER_SOURCE,
    ASSOCIATED_CHARACTER,
    OTHER_APPEARANCE,
    VERSION_OF,
    SPECIES_TRAIT,
}


class ConsumerApplicabilityAuditError(RuntimeError):
    pass


def _load_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ConsumerApplicabilityAuditError(f"{path} must contain one JSON object.")
    return value


def _matrix(path: Path, root: Path) -> dict[str, Any]:
    payload = _load_object(path)
    if payload.get("schema_version") != 1 or payload.get("roadmap_id") != "KM-05":
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability matrix has an unsupported schema or roadmap ID."
        )
    if payload.get("status") != "decision_memo_only_not_runtime_authority":
        raise ConsumerApplicabilityAuditError(
            "The KM-05 proposal must not present itself as current runtime authority."
        )
    consumers = payload.get("consumers")
    if not isinstance(consumers, dict) or set(consumers) != EXPECTED_CONSUMERS:
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability matrix does not cover the six KM-05 consumers."
        )
    modes = {str(value) for value in payload.get("modes", ())}
    states = {str(value) for value in payload.get("current_states", ())}
    if not modes or not states:
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability matrix needs decision and current-state vocabularies."
        )

    rows = payload.get("relationship_defaults")
    if not isinstance(rows, list):
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability relationship defaults must be a list."
        )
    indexed: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ConsumerApplicabilityAuditError(
                "Every consumer-applicability relationship row must be an object."
            )
        kind = str(row.get("kind") or "")
        if not kind or kind in indexed:
            raise ConsumerApplicabilityAuditError(
                f"Consumer-applicability relationship kind is missing or repeated: {kind!r}."
            )
        if not str(row.get("policy_owner") or "").strip():
            raise ConsumerApplicabilityAuditError(
                f"Consumer-applicability relationship {kind!r} has no policy owner."
            )
        paths = row.get("evidence_paths")
        if not isinstance(paths, list) or not paths:
            raise ConsumerApplicabilityAuditError(
                f"Consumer-applicability relationship {kind!r} needs implementation evidence."
            )
        for value in paths:
            relative = Path(str(value))
            if relative.is_absolute() or ".." in relative.parts or not (root / relative).is_file():
                raise ConsumerApplicabilityAuditError(
                    f"Consumer-applicability evidence path is invalid: {value!r}."
                )
        applicability = row.get("applicability")
        if not isinstance(applicability, dict) or set(applicability) != EXPECTED_CONSUMERS:
            raise ConsumerApplicabilityAuditError(
                f"Consumer-applicability relationship {kind!r} does not cover every consumer."
            )
        for consumer, decision in applicability.items():
            if not isinstance(decision, dict):
                raise ConsumerApplicabilityAuditError(
                    f"Relationship {kind!r} consumer {consumer!r} needs a decision object."
                )
            if str(decision.get("mode") or "") not in modes:
                raise ConsumerApplicabilityAuditError(
                    f"Relationship {kind!r} consumer {consumer!r} has an unknown mode."
                )
            if str(decision.get("current_state") or "") not in states:
                raise ConsumerApplicabilityAuditError(
                    f"Relationship {kind!r} consumer {consumer!r} has an unknown current state."
                )
        indexed[kind] = row
    if set(indexed) != set(CURRENT_RELATIONSHIP_KINDS):
        missing = sorted(set(CURRENT_RELATIONSHIP_KINDS) - set(indexed))
        extra = sorted(set(indexed) - set(CURRENT_RELATIONSHIP_KINDS))
        raise ConsumerApplicabilityAuditError(
            "Consumer-applicability kinds do not match the current registry; "
            f"missing={missing}, extra={extra}."
        )

    patterns = payload.get("tag_patterns")
    if not isinstance(patterns, list) or not patterns:
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability matrix needs representative Tag patterns."
        )
    pattern_ids: set[str] = set()
    inventory_keys: set[str] = set()
    for pattern in patterns:
        if not isinstance(pattern, dict):
            raise ConsumerApplicabilityAuditError(
                "Every consumer-applicability Tag pattern must be an object."
            )
        pattern_id = str(pattern.get("pattern") or "")
        inventory_key = str(pattern.get("inventory_key") or "")
        if not pattern_id or pattern_id in pattern_ids or not inventory_key:
            raise ConsumerApplicabilityAuditError(
                "Consumer-applicability Tag patterns need unique IDs and inventory keys."
            )
        if not str(pattern.get("policy_owner") or "").strip() or not str(
            pattern.get("rule") or ""
        ).strip():
            raise ConsumerApplicabilityAuditError(
                f"Consumer-applicability Tag pattern {pattern_id!r} is incomplete."
            )
        pattern_ids.add(pattern_id)
        inventory_keys.add(inventory_key)
    cases = payload.get("representative_cases")
    if not isinstance(cases, list) or len(cases) < 8:
        raise ConsumerApplicabilityAuditError(
            "The consumer-applicability matrix needs representative privacy-safe cases."
        )
    case_ids: set[str] = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ConsumerApplicabilityAuditError(
                "Every representative consumer-applicability case must be an object."
            )
        case_id = str(case.get("case_id") or "")
        expected = case.get("expected")
        if (
            not case_id
            or case_id in case_ids
            or not str(case.get("pattern") or "").strip()
            or not isinstance(expected, dict)
            or set(expected) != EXPECTED_CONSUMERS
            or any(str(mode) not in modes for mode in expected.values())
        ):
            raise ConsumerApplicabilityAuditError(
                f"Representative consumer-applicability case is incomplete: {case_id!r}."
            )
        relationship_kind = str(case.get("relationship_kind") or "")
        if relationship_kind:
            row = indexed.get(relationship_kind)
            if row is None or any(
                str(expected[consumer])
                != str(row["applicability"][consumer]["mode"])
                for consumer in EXPECTED_CONSUMERS
            ):
                raise ConsumerApplicabilityAuditError(
                    f"Representative case {case_id!r} disagrees with its relationship default."
                )
        case_ids.add(case_id)
    return {**payload, "_inventory_keys": inventory_keys}


def _existence_disposition_counts(audits: tuple[dict[str, Any], ...]) -> Counter[str]:
    valid_actions = {
        "add_canonical",
        "add_as_alias",
        "already_alias",
        "already_merged",
        "already_present",
        "do_not_add",
        "retire_candidate",
    }
    counts: Counter[str] = Counter()
    candidates: set[str] = set()
    dispositioned: set[str] = set()
    for audit in audits:
        selection = audit.get("selection")
        if not isinstance(selection, dict):
            continue
        for value in selection.get("existence_review_candidates", ()):
            candidate = normalize_tag(str(value or ""))
            if candidate:
                candidates.add(candidate)
        for item in selection.get("existence_dispositions", ()):
            if not isinstance(item, dict):
                continue
            candidate = normalize_tag(str(item.get("candidate") or ""))
            action = str(item.get("action") or "").strip()
            if candidate and action:
                if action not in valid_actions:
                    raise ConsumerApplicabilityAuditError(
                        f"Existence candidate {candidate!r} has unknown action {action!r}."
                    )
                if candidate in dispositioned:
                    raise ConsumerApplicabilityAuditError(
                        f"Existence candidate {candidate!r} has more than one disposition."
                    )
                dispositioned.add(candidate)
                counts[action] += 1
    unresolved = candidates - dispositioned
    unexpected = dispositioned - candidates
    if unresolved:
        raise ConsumerApplicabilityAuditError(
            "Existence-review candidates remain unresolved: "
            + ", ".join(sorted(unresolved)[:10])
        )
    if unexpected:
        raise ConsumerApplicabilityAuditError(
            "Existence dispositions do not match the candidate inventory: "
            + ", ".join(sorted(unexpected)[:10])
        )
    counts["candidates"] = len(candidates)
    counts["unresolved"] = len(unresolved)
    return counts


def audit(
    root: Path = ROOT,
    *,
    matrix_path: Path | None = None,
    defaults_dir: Path | None = None,
    identity_review_path: Path | None = None,
    audit_dir: Path | None = None,
) -> dict[str, Any]:
    root = Path(root).resolve()
    matrix_path = Path(matrix_path or root / "tools" / MATRIX_PATH.name)
    defaults_dir = Path(defaults_dir or root / "data" / "defaults")
    identity_review_path = Path(
        identity_review_path
        or root
        / "tools"
        / "tag-identity-reviews"
        / IDENTITY_REVIEW_PATH.name
    )
    audit_dir = Path(audit_dir or root / "tools" / "tag-semantic-audits")
    policy = _matrix(matrix_path, root)

    effective = load_effective_tag_defaults(defaults_dir)
    relationships = tuple(
        RelationshipStore(
            defaults_dir / "relationships.json", cache_parsed=True
        ).relationships.values()
    )
    counts_by_kind = Counter(item.kind for item in relationships)
    active = tuple(item for item in relationships if item.reviewed and not item.disabled)
    active_counts_by_kind = Counter(item.kind for item in active)
    disabled_counts_by_kind = Counter(item.kind for item in relationships if item.disabled)
    active_unreviewed = tuple(
        item.id for item in relationships if not item.disabled and not item.reviewed
    )

    resolutions = load_reviewed_tag_identity_resolutions(identity_review_path)
    resolution_counts = Counter(str(item["decision"]) for item in resolutions)
    audits = load_reviewed_tag_semantic_audits(audit_dir)
    existence_counts = _existence_disposition_counts(audits)

    identity_bound_tag_ids = {
        endpoint.id
        for relationship in active
        if relationship.kind in IDENTITY_BOUND_KINDS
        for endpoint in relationship.endpoints
        if endpoint.kind == "tag"
    }
    explicit_usage_class_tags = sum(
        bool(record.get("usage_class") or record.get("consumer_applicability"))
        for record in effective.tags
    )
    explicit_relationship_applicability = sum(
        bool(
            item.extras.get("consumer_applicability")
            or dict(item.details).get("consumer_applicability")
        )
        for item in relationships
    )
    inventory = {
        "live_tags": len(effective.tags),
        "active_identity_aliases": active_counts_by_kind[IDENTITY_ALIAS],
        "merge_review_candidates": len(resolutions),
        "compatibility_only_identities": resolution_counts["compatibility_only"],
        "identity_bound_tag_ids": len(identity_bound_tag_ids),
        "explicit_usage_class_tags": explicit_usage_class_tags,
        "existence_do_not_add": existence_counts["do_not_add"],
        "existence_retire_candidate": existence_counts["retire_candidate"],
    }
    missing_inventory = sorted(policy["_inventory_keys"] - set(inventory))
    if missing_inventory:
        raise ConsumerApplicabilityAuditError(
            "Tag-pattern inventory keys are not implemented: "
            + ", ".join(missing_inventory)
        )

    state_counts: Counter[str] = Counter()
    gaps: list[str] = []
    for row in policy["relationship_defaults"]:
        for consumer, decision in row["applicability"].items():
            state = str(decision["current_state"])
            state_counts[state] += 1
            if state == "gap":
                gaps.append(f"{row['kind']}:{consumer}")

    relationship_shape_counts: Counter[str] = Counter()
    for relationship in active:
        target_kinds = "+".join(endpoint.kind for endpoint in relationship.target_endpoints)
        relationship_shape_counts[f"{relationship.kind}:target={target_kinds or 'none'}"] += 1

    matrix_bytes = matrix_path.read_bytes()
    relationship_bytes = (defaults_dir / "relationships.json").read_bytes()
    report = {
        "schema_version": 1,
        "roadmap_id": "KM-05",
        "policy_version": policy["policy_version"],
        "policy_fingerprint": sha256(matrix_bytes).hexdigest(),
        "relationship_fingerprint": sha256(relationship_bytes).hexdigest(),
        "inventory": inventory,
        "relationship_count": len(relationships),
        "active_relationship_count": len(active),
        "disabled_relationship_count": sum(disabled_counts_by_kind.values()),
        "active_unreviewed_relationship_count": len(active_unreviewed),
        "counts_by_kind": dict(sorted(counts_by_kind.items())),
        "active_counts_by_kind": dict(sorted(active_counts_by_kind.items())),
        "disabled_counts_by_kind": dict(sorted(disabled_counts_by_kind.items())),
        "relationship_shape_counts": dict(sorted(relationship_shape_counts.items())),
        "merge_dispositions": dict(sorted(resolution_counts.items())),
        "existence_dispositions": dict(sorted(existence_counts.items())),
        "explicit_relationship_applicability_records": (
            explicit_relationship_applicability
        ),
        "representative_case_count": len(policy["representative_cases"]),
        "consumer_decision_counts": dict(sorted(state_counts.items())),
        "implementation_gaps": sorted(gaps),
    }
    if effective.findings:
        raise ConsumerApplicabilityAuditError(
            "Effective Tag defaults have unresolved findings: "
            + " ".join(effective.findings[:3])
        )
    if active_unreviewed:
        raise ConsumerApplicabilityAuditError(
            "Active relationships remain unreviewed: " + ", ".join(active_unreviewed[:10])
        )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Inventory KM-05 Tag/relationship patterns and validate the proposed "
            "consumer-applicability decision matrix."
        )
    )
    parser.add_argument(
        "--check", action="store_true", help="Fail on matrix or inventory drift."
    )
    parser.add_argument("--json", action="store_true", help="Print the complete JSON report.")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = audit(ROOT)
    except (ConsumerApplicabilityAuditError, OSError, RuntimeError, ValueError) as error:
        print(f"KM-05 consumer-applicability audit failed: {error}", file=sys.stderr)
        return 1
    if options.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        inventory = report["inventory"]
        print(
            f"KM-05 inventory: {inventory['live_tags']:,} live Tags, "
            f"{report['relationship_count']:,} relationships "
            f"({report['active_relationship_count']:,} active), "
            f"{inventory['active_identity_aliases']:,} aliases, "
            f"{inventory['merge_review_candidates']:,} merge-review dispositions, "
            f"{inventory['compatibility_only_identities']:,} compatibility-only terms."
        )
        print(
            f"Applicability proposal: {len(report['implementation_gaps'])} current gaps, "
            f"{report['consumer_decision_counts'].get('partial', 0)} partial paths, "
            f"{report['consumer_decision_counts'].get('deferred_to_roadmap', 0)} "
            "generation-planning decisions deferred to their recorded roadmap owner."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
