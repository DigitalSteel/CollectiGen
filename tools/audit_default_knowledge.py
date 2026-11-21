from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.category_registry import CategoryRegistry, exact_category_anchor_ids
from core.consumer_policies import ConsumerPolicyResolver, TRAINING_PROJECTION
from core.default_sync import load_effective_tag_defaults
from core.knowledge_engine import FoundationKnowledge, SuggestionEngine
from core.knowledge_relationships import (
    ADVISORY_ASSOCIATION,
    ALLOWED_DIMENSION,
    ALLOWED_DIMENSION_STATE,
    ASSOCIATED_CHARACTER,
    CATEGORY_BASE,
    ENTAILMENT,
    ENTITY_TAG,
    IDENTITY_ALIAS,
    MODIFIER_ROLE,
    MODIFIER_VALUE,
    NO_ALLOWED_DIMENSIONS,
    SCOPED_CONSTRAINT,
    SPECIFICITY,
)
from core.modifier_role_decisions import modifier_role_resolutions
from core.pattern_registry import PatternRegistry
from core.relationship_store import RelationshipStore
from core.reviewed_tag_semantics import (
    load_reviewed_tag_identity_resolutions,
    load_reviewed_tag_semantic_audits,
)
from core.scoped_constraint_projection import (
    validate_shipped_conflict_rule_member_projections,
)
from core.tag_alias_relationships import publish_tag_alias_storage_authority
from core.tag_collection import normalize_tag
from core.tag_database import TagDatabase, TagRecord
from core.tag_semantic_relationships import (
    effective_tag_semantic_links_from_index,
    tag_semantic_relationship_index,
)


def _configure_utf8_console() -> None:
    """Keep report-only Unicode evidence printable in Windows terminals."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if not callable(reconfigure):
            continue
        try:
            reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


IDENTITY_REVIEW_PATH = (
    ROOT
    / "tools"
    / "tag-identity-reviews"
    / "km04_identity_reconciliation_001.json"
)
SEMANTIC_AUDIT_DIR = ROOT / "tools" / "tag-semantic-audits"
SEMANTIC_KINDS = (SPECIFICITY, ENTAILMENT, ADVISORY_ASSOCIATION)
SEMANTIC_HOLD_FIELDS = {
    "Broader Tag": SPECIFICITY,
    "Also Means": ENTAILMENT,
    "Related Tags": ADVISORY_ASSOCIATION,
    "relationships": "relationship_bundle",
}
TRAINING_HOLD_FIELDS = {"Training Projection", "Training Output"}


def _effective_tag_database(defaults: Path, records: list[dict]) -> TagDatabase:
    """Build one read-only effective Tag view without creating a user store."""

    categories = CategoryRegistry(
        defaults / "categories.json",
        defaults / "__audit_no_user_categories__.json",
    )
    database = TagDatabase(defaults / "__audit_no_user_tags__.json")
    database._categories = categories
    database.tags = {
        record.id: record
        for item in records
        for record in (TagRecord.from_dict(item),)
    }
    database._rebuild_lookup()
    return database


def _descendant_category_ids(categories: CategoryRegistry, category_id: str) -> set[str]:
    result = set()
    pending = [str(category_id)]
    while pending:
        parent_id = pending.pop()
        for record in categories.categories.values():
            if record.parent_id == parent_id and record.id not in result:
                result.add(record.id)
                pending.append(record.id)
    result.discard(str(category_id))
    return result


def _category_path(categories: CategoryRegistry, category_id: str) -> list[str]:
    result = []
    seen = set()
    current = categories.categories.get(str(category_id))
    while current is not None and current.id not in seen:
        result.append(current.name)
        seen.add(current.id)
        current = categories.categories.get(str(current.parent_id or ""))
    return list(reversed(result))


def _category_base_candidates(
    database: TagDatabase,
    categories: CategoryRegistry,
    semantic_index,
) -> list[dict]:
    """Return exact identity candidates without canonical Category Base authority."""

    derived = exact_category_anchor_ids(
        categories.categories.values(), database.tags.values(),
    )
    candidates = []
    for category in categories.categories.values():
        direct = categories.direct_category_base(category.id)
        if direct.represented or direct.ambiguous or direct.policy == "own":
            continue
        direct_tags = {
            record.id: record
            for record in database.tags.values()
            if record.category == category.id
        }
        matching_ids = set()
        stable_match = database.tags.get(category.id)
        if stable_match is not None and stable_match.category == category.id:
            matching_ids.add(stable_match.id)
        matching_ids.update(
            owner_id
            for owner_id in database.identity_owner_ids(category.name)
            if owner_id in direct_tags
        )
        derived_id = str(derived.get(category.id) or "")
        if derived_id:
            matching_ids.add(derived_id)
        if len(matching_ids) != 1:
            continue
        candidate_id = next(iter(matching_ids))
        candidate = direct_tags.get(candidate_id)
        if candidate is None:
            continue
        category_key = normalize_tag(category.name)
        if candidate.id == category.id:
            basis = "stable_id"
        elif normalize_tag(candidate.display) == category_key:
            basis = "exact_canonical_name"
        elif category_key in {
            normalize_tag(alias) for alias in database.effective_aliases(candidate)
        }:
            basis = "declared_alias"
        else:
            continue
        descendants = _descendant_category_ids(categories, category.id)
        descendant_tags = [
            record for record in database.tags.values()
            if record.category in descendants
        ]
        tag_specific_bases = sum(
            bool(
                effective_tag_semantic_links_from_index(
                    record, semantic_index,
                ).parent_id
            )
            for record in (*direct_tags.values(), *descendant_tags)
            if record.id != candidate.id
        )
        effective_id, effective_source, _policy = categories.effective_base_tag(
            category.id, derived_anchors=derived,
        )
        target_unchanged = (
            effective_id == candidate.id and effective_source == category.id
        )
        candidates.append({
            "category_id": category.id,
            "category": category.name,
            "category_path": _category_path(categories, category.id),
            "candidate_tag_id": candidate.id,
            "candidate_tag": candidate.display,
            "match_basis": basis,
            "current_policy": direct.policy,
            "before": (
                "Derived exact-canonical-name fallback; no direct canonical "
                "Category Base relationship."
                if target_unchanged else
                "No direct or derived Category Base target; the exact stable-ID "
                "or declared-alias match is review evidence only."
            ),
            "after": (
                "One reviewed canonical Category Base relationship with the "
                +(
                    "same effective Tag target."
                    if target_unchanged else
                    "proposed exact Tag target."
                )
            ),
            "effective_target_unchanged": target_unchanged,
            "direct_member_count": len(direct_tags),
            "affected_direct_member_count": (
                len(direct_tags) - int(candidate.id in direct_tags)
            ),
            "descendant_member_count": len(descendant_tags),
            "tag_specific_base_override_count": tag_specific_bases,
            "downstream_effects": [
                (
                    "Would replace derived name matching with portable, "
                    "recoverable reviewed Category Base authority."
                    if target_unchanged else
                    "Would establish a new reviewed Category Base used by "
                    "members without a Tag-specific Broader Tag."
                ),
                "Existing Tag-specific Broader Tags would remain authoritative.",
                "Would not imply that every member is an image fact or rewrite "
                "Image Knowledge.",
            ],
            "authority": "review_required",
        })
    return sorted(
        candidates,
        key=lambda item: (normalize_tag(item["category"]), item["category_id"]),
    )


def _identity_collisions(database: TagDatabase) -> tuple[list[dict], int, int]:
    """Return every effective multi-owner name, including masked aliases."""

    owners: dict[str, set[str]] = {}
    for key, owner_ids in database._display_name_owners.items():
        owners.setdefault(key, set()).update(owner_ids)
    for key, owner_ids in database._canonical_alias_owners.items():
        owners.setdefault(key, set()).update(owner_ids)

    collisions = []
    for key, owner_ids in owners.items():
        if len(owner_ids) < 2:
            continue
        label = database._canonical_alias_labels.get(key, key)
        records = []
        for owner_id in sorted(owner_ids):
            record = database.tags.get(owner_id)
            records.append({
                "id": owner_id,
                "tag": record.display if record is not None else "",
                "category": record.category if record is not None else "",
                "ownership": (
                    "canonical_name"
                    if record is not None
                    and normalize_tag(record.display) == key
                    else "other_name"
                ),
            })
        collisions.append({
            "name": label,
            "normalized_name": key,
            "owners": records,
            "before": (
                "One effective identity name is claimed by multiple stable "
                "Tag identities, so exact lookup must fail closed."
            ),
            "after": (
                "Review the complete identities and either keep them separate "
                "with distinct names, move the Other Name to one owner, or use "
                "the recoverable duplicate-Tag merge workflow."
            ),
            "authority": "review_required",
            "downstream_effects": [
                "Would restore one unambiguous owner for exact name lookup, "
                "search, and vocabulary intake.",
                "Would not merge by lexical similarity or rewrite Image "
                "Knowledge.",
            ],
        })
    missing_live_owner_count = sum(
        not owner_ids.intersection(database.tags)
        for owner_ids in owners.values()
    )
    return (
        sorted(collisions, key=lambda item: item["normalized_name"]),
        missing_live_owner_count,
        len(owners),
    )


def _identity_disposition_rows(resolutions) -> list[dict]:
    """Explain prior duplicate review without turning it into new authority."""

    rows = []
    for item in resolutions:
        decision = str(item["decision"])
        if decision == "merge_approved":
            after = (
                f"{item['canonical']} is the reviewed canonical identity; the "
                "other stable identity is a redirecting historical donor and "
                "its name resolves to the survivor."
            )
            effect = (
                "Exact lookup converges on one stable survivor while donor IDs "
                "remain recoverable compatibility references."
            )
        elif decision == "keep_separate":
            after = (
                "The two meanings remain separate reviewed identities; neither "
                "name is inferred to be an alias of the other."
            )
            effect = (
                "Both meanings remain independently addressable and no identity "
                "redirect or alias is inferred."
            )
        else:
            after = (
                f"{item['compatibility_tag']} remains governed by the reviewed "
                "compatibility/lifecycle decision rather than becoming an "
                "automatic identity merge."
            )
            effect = (
                "Historical lookup compatibility is preserved without treating "
                "the ambiguous label as unattended semantic authority."
            )
        rows.append({
            "tags": list(item["tags"]),
            "decision": decision,
            **(
                {"canonical": item["canonical"]}
                if item.get("canonical") else {}
            ),
            **(
                {"compatibility_tag": item["compatibility_tag"]}
                if item.get("compatibility_tag") else {}
            ),
            "reason": item["reason"],
            "before": (
                "The prior vocabulary audit raised these two names as one "
                "possible duplicate-identity pair."
            ),
            "after": after,
            "authority": "reviewed",
            "downstream_effects": [
                effect,
                "The identity decision does not confirm, remove, or rewrite any "
                "Image Knowledge fact.",
            ],
        })
    return sorted(
        rows,
        key=lambda item: tuple(normalize_tag(value) for value in item["tags"]),
    )


def _semantic_relationship_inventory(
    database: TagDatabase,
    relationships,
) -> dict:
    """Summarize effective semantic authority without expanding its graph."""

    semantic = tuple(
        relationship for relationship in relationships
        if relationship.kind in SEMANTIC_KINDS
    )
    active = tuple(
        relationship for relationship in semantic
        if relationship.reviewed and not relationship.disabled
    )
    active_counts = Counter(item.kind for item in active)
    active_origin_counts = Counter(item.source for item in active)
    active_sources: dict[str, set[str]] = {
        kind: set() for kind in SEMANTIC_KINDS
    }
    source_targets: dict[str, set[str]] = {}
    path_scopes: dict[
        tuple[str, str, str], dict[str, set[str]]
    ] = {}
    missing_endpoints = []
    for relationship in active:
        source = relationship.source_endpoint
        if source is not None and source.kind == "tag":
            active_sources[relationship.kind].add(source.id)
        for endpoint in relationship.endpoints:
            if endpoint.kind == "tag" and endpoint.id not in database.tags:
                missing_endpoints.append({
                    "relationship_id": relationship.id,
                    "kind": relationship.kind,
                    "endpoint_id": endpoint.id,
                })
        if source is None or source.kind != "tag":
            continue
        for target in relationship.target_endpoints:
            if target.kind != "tag":
                continue
            if relationship.kind == SPECIFICITY:
                source_targets.setdefault(source.id, set()).add(target.id)
            path = path_scopes.setdefault(
                (relationship.kind, source.id, target.id),
                {"scopes": set(), "relationship_ids": set()},
            )
            path["scopes"].add(relationship.scope)
            path["relationship_ids"].add(relationship.id)

    ambiguous_parent_sources = [
        {
            "source_id": source_id,
            "source_tag": (
                database.tags[source_id].display
                if source_id in database.tags else ""
            ),
            "target_ids": sorted(target_ids),
            "authority": "invalid_ambiguous_authority",
        }
        for source_id, target_ids in source_targets.items()
        if len(target_ids) > 1
    ]
    overlaps = []
    for (kind, source_id, target_id), values in path_scopes.items():
        if len(values["scopes"]) < 2:
            continue
        source = database.tags.get(source_id)
        target = database.tags.get(target_id)
        overlaps.append({
            "relationship_kind": kind,
            "source_id": source_id,
            "source_tag": source.display if source is not None else "",
            "target_id": target_id,
            "target_tag": target.display if target is not None else "",
            "scopes": sorted(values["scopes"]),
            "relationship_ids": sorted(values["relationship_ids"]),
            "status": "reviewed_same_path_with_distinct_scope",
            "authority": "reviewed",
        })
    return {
        "canonical_semantic_record_count": len(active),
        "canonical_semantic_record_counts": {
            kind: active_counts[kind] for kind in SEMANTIC_KINDS
        },
        "canonical_semantic_origin_counts": dict(sorted(
            active_origin_counts.items(),
        )),
        "canonical_semantic_source_counts": {
            kind: len(active_sources[kind]) for kind in SEMANTIC_KINDS
        },
        "canonical_semantic_target_path_count": sum(
            len(item.target_endpoints) for item in active
        ),
        "disabled_semantic_record_count": sum(
            item.disabled for item in semantic
        ),
        "active_unreviewed_semantic_record_count": sum(
            not item.reviewed and not item.disabled for item in semantic
        ),
        "semantic_missing_endpoints": sorted(
            missing_endpoints,
            key=lambda item: (
                item["kind"], item["relationship_id"], item["endpoint_id"],
            ),
        ),
        "semantic_missing_endpoint_count": len(missing_endpoints),
        "semantic_ambiguous_parent_sources": sorted(
            ambiguous_parent_sources,
            key=lambda item: item["source_id"],
        ),
        "semantic_ambiguous_parent_source_count": len(
            ambiguous_parent_sources
        ),
        "scoped_semantic_overlaps": sorted(
            overlaps,
            key=lambda item: (
                item["relationship_kind"], item["source_id"],
                item["target_id"],
            ),
        ),
        "scoped_semantic_overlap_count": len(overlaps),
    }


def _semantic_review_holds(audits) -> list[dict]:
    """Expose prior non-promotion decisions as evidence, never suggestions."""

    rows = []
    for audit in audits:
        cohort_id = str(audit["cohort_id"])
        for hold in audit.get("holds", ()):
            field = str(hold.get("field") or "")
            kind = SEMANTIC_HOLD_FIELDS.get(field)
            if kind is None:
                continue
            if kind == SPECIFICITY:
                effect = (
                    "No Broader Tag inheritance or opt-in broader-Tag export "
                    "path is added."
                )
            elif kind == ENTAILMENT:
                effect = (
                    "No always-true Also Means expansion is added."
                )
            elif kind == ADVISORY_ASSOCIATION:
                effect = (
                    "No Usually Related suggestion path is added."
                )
            else:
                effect = (
                    "No unspecified semantic or advisory path is added."
                )
            candidates = [
                str(value) for value in hold.get("candidates", ())
                if str(value).strip()
            ]
            rows.append({
                "family": cohort_id,
                "subject": str(hold["subject"]),
                "field": field,
                "relationship_kind": kind,
                "candidates": candidates,
                "reason": str(hold["reason"]),
                "before": (
                    "The reviewed audit compared this subject with the named "
                    "candidate facts."
                ),
                "after": (
                    "The candidates remain separate facts and no canonical "
                    "relationship is created from this evidence."
                ),
                "authority": "reviewed_hold",
                "downstream_effects": [
                    effect,
                    "The hold does not confirm, remove, or rewrite any Image "
                    "Knowledge fact.",
                ],
            })
    return sorted(
        rows,
        key=lambda item: (
            item["relationship_kind"], item["family"],
            normalize_tag(item["subject"]),
        ),
    )


def _scoped_constraint_inventory(
    database: TagDatabase,
    relationships,
    conflict_rules_path: Path,
) -> dict:
    """Describe canonical constraints and their projection-free rule shims."""

    constraints = tuple(
        relationship for relationship in relationships
        if relationship.kind == SCOPED_CONSTRAINT
    )
    active = tuple(
        relationship for relationship in constraints
        if relationship.reviewed and not relationship.disabled
    )
    scope_counts = Counter(item.scope for item in active)
    origin_counts = Counter(item.source for item in active)
    missing_endpoints = []
    pair_owners: dict[tuple[str, str], list[str]] = {}
    authorities = []
    endpoint_count = 0
    for relationship in active:
        endpoints = []
        endpoint_ids = []
        for endpoint in relationship.endpoints:
            if endpoint.kind != "tag":
                continue
            record = database.tags.get(endpoint.id)
            if record is None:
                missing_endpoints.append({
                    "relationship_id": relationship.id,
                    "endpoint_id": endpoint.id,
                })
            endpoints.append({
                "id": endpoint.id,
                "tag": record.display if record is not None else endpoint.label,
            })
            endpoint_ids.append(endpoint.id)
        endpoint_count += len(endpoint_ids)
        for pair in combinations(sorted(set(endpoint_ids)), 2):
            pair_owners.setdefault(pair, []).append(relationship.id)
        authorities.append({
            "id": relationship.id,
            "family": relationship.label or relationship.id,
            "scope": relationship.scope,
            "endpoints": endpoints,
            "direct_pair_count": len(tuple(combinations(endpoint_ids, 2))),
            "reason": dict(relationship.details).get("reason", ""),
            "source": relationship.source,
            "authority": "reviewed",
            "semantics": (
                "The endpoint branches are contrary only for the same "
                f"applicable {relationship.scope.replace('_', ' ')} context; "
                "different owners or contexts remain valid."
            ),
            "downstream_effects": [
                "May create an explained diagnostic review when multiple "
                "branches match the same applicable context.",
                "Does not remove a Tag automatically; reviewed per-image "
                "exceptions remain separate authority.",
                "Does not confirm, remove, or rewrite any Image Knowledge fact.",
            ],
        })

    duplicate_pairs = [
        {
            "endpoint_ids": list(pair),
            "relationship_ids": sorted(owner_ids),
            "authority": "invalid_duplicate_pair_authority",
        }
        for pair, owner_ids in pair_owners.items()
        if len(owner_ids) > 1
    ]
    payload = json.loads(conflict_rules_path.read_text(encoding="utf-8"))
    rule_count = validate_shipped_conflict_rule_member_projections(
        payload, database, relationships, require_retired=True,
    )
    raw_rules = payload.get("rules", payload.get("conflicts", ()))
    rule_scopes = Counter(
        str(item.get("scope") or "image")
        for item in raw_rules if isinstance(item, dict)
    )
    rule_severities = Counter(
        str(item.get("severity") or "warning")
        for item in raw_rules if isinstance(item, dict)
    )
    shim_relationship_ids = {
        str(item.get("relationship_id") or "")
        for item in raw_rules if isinstance(item, dict)
        and str(item.get("relationship_id") or "")
    }
    rule_shims = sorted(
        (
            {
                "id": str(item.get("id") or ""),
                "relationship_id": str(item.get("relationship_id") or ""),
                "label": str(item.get("label") or ""),
                "scope": str(item.get("scope") or "image"),
                "severity": str(item.get("severity") or "warning"),
                "relation": str(
                    item.get("relation") or "mutually_exclusive"
                ),
                "notes": str(item.get("notes") or ""),
                "projection_members_retired": "tags" not in item,
                "authority": "canonical_relationship_shim",
            }
            for item in raw_rules if isinstance(item, dict)
        ),
        key=lambda item: item["id"],
    )
    return {
        "constraint_authorities": sorted(
            authorities, key=lambda item: (item["scope"], item["id"]),
        ),
        "constraint_authority_count": len(active),
        "constraint_scope_counts": {
            scope: scope_counts[scope]
            for scope in ("image", "same_character", "same_object", "any")
        },
        "constraint_origin_counts": dict(sorted(origin_counts.items())),
        "constraint_endpoint_count": endpoint_count,
        "constraint_direct_pair_count": len(pair_owners),
        "disabled_constraint_count": sum(item.disabled for item in constraints),
        "active_unreviewed_constraint_count": sum(
            not item.reviewed and not item.disabled for item in constraints
        ),
        "constraint_missing_endpoints": sorted(
            missing_endpoints,
            key=lambda item: (item["relationship_id"], item["endpoint_id"]),
        ),
        "constraint_missing_endpoint_count": len(missing_endpoints),
        "constraint_duplicate_direct_pairs": sorted(
            duplicate_pairs, key=lambda item: tuple(item["endpoint_ids"]),
        ),
        "constraint_duplicate_direct_pair_count": len(duplicate_pairs),
        "diagnostic_rule_shim_count": rule_count,
        "diagnostic_rule_shims": rule_shims,
        "projection_free_diagnostic_rule_shim_count": sum(
            isinstance(item, dict) and "tags" not in item for item in raw_rules
        ),
        "canonical_constraint_without_shim_count": (
            len(active) - len(shim_relationship_ids)
        ),
        "diagnostic_rule_scope_counts": {
            scope: rule_scopes[scope]
            for scope in ("image", "same_character", "same_object", "any")
        },
        "diagnostic_rule_severity_counts": {
            severity: rule_severities[severity]
            for severity in ("error", "warning")
        },
    }


def _constraint_review_holds(audits) -> list[dict]:
    """Keep reviewed conflict non-promotion decisions explicit and scoped."""

    rows = []
    for audit in audits:
        cohort_id = str(audit["cohort_id"])
        for hold in audit.get("holds", ()):
            if str(hold.get("field") or "") != "Contrary Values":
                continue
            rows.append({
                "family": cohort_id,
                "subject": str(hold["subject"]),
                "candidates": [
                    str(value) for value in hold.get("candidates", ())
                    if str(value).strip()
                ],
                "reason": str(hold["reason"]),
                "before": (
                    "The audit compared these values as a possible contrary "
                    "family."
                ),
                "after": (
                    "No canonical constraint is created without a reviewed "
                    "owner/context scope that excludes valid coexistence."
                ),
                "authority": "reviewed_hold",
                "downstream_effects": [
                    "The diagnostic engine will not flag this pair from the "
                    "held evidence alone.",
                    "The hold does not confirm, remove, or rewrite any Image "
                    "Knowledge fact.",
                ],
            })
    return sorted(
        rows,
        key=lambda item: (item["family"], normalize_tag(item["subject"])),
    )


def _modifier_policy_inventory(
    database: TagDatabase,
    categories: CategoryRegistry,
    foundation: FoundationKnowledge,
    relationships,
    audits,
) -> dict:
    """Inventory canonical modifier authority and lexical migration evidence."""

    issues = []
    active_roles = tuple(
        relationship for relationship in relationships
        if relationship.kind == MODIFIER_ROLE and not relationship.disabled
    )
    disabled_roles = tuple(
        relationship for relationship in relationships
        if relationship.kind == MODIFIER_ROLE and relationship.disabled
    )
    try:
        roles = modifier_role_resolutions(
            relationships, categories=categories,
        )
    except ValueError as exc:
        roles = {}
        issues.append(str(exc))

    missing_role_tags = sorted(
        resolution.tag_id for resolution in roles.values()
        if resolution.tag_id not in database.tags
    )
    for tag_id in missing_role_tags:
        issues.append(
            f"Active Modifier Role decision references missing Tag {tag_id!r}."
        )

    definitions = foundation.modifier_group_definitions(
        database, categories, roles,
    )
    category_backed_counts = Counter()
    explicit_role_counts = Counter()
    for record in database.tags.values():
        resolution = roles.get(record.id)
        if resolution is not None:
            if not resolution.is_ordinary:
                explicit_role_counts[resolution.family_id] += 1
            continue
        family_id = str(
            categories.modifier_family_source(record.category) or ""
        )
        if family_id:
            category_backed_counts[family_id] += 1

    role_families = []
    for family_id in categories.reusable_modifier_family_ids():
        values = definitions.get(family_id, ())
        role_families.append({
            "family_id": family_id,
            "family": foundation.modifier_group_label(family_id, categories),
            "active_value_count": len(values),
            "category_backed_value_count": category_backed_counts[family_id],
            "explicit_modifier_role_count": explicit_role_counts[family_id],
        })

    canonical_name_owners: dict[str, list[str]] = {}
    for record in database.tags.values():
        canonical_name_owners.setdefault(
            normalize_tag(record.display), [],
        ).append(record.id)

    def canonical_value_id(endpoint) -> str:
        if endpoint.kind == "tag" and endpoint.id in database.tags:
            return str(endpoint.id)
        owners = tuple(canonical_name_owners.get(
            normalize_tag(endpoint.label or endpoint.id), (),
        ))
        if len(owners) == 1:
            return owners[0]
        issues.append(
            f"Modifier endpoint {endpoint.kind}:{endpoint.id!r} does not "
            "resolve to one live stable Tag."
        )
        return ""

    active_allowed = tuple(
        relationship for relationship in relationships
        if relationship.kind == ALLOWED_DIMENSION and not relationship.disabled
    )
    disabled_allowed = tuple(
        relationship for relationship in relationships
        if relationship.kind == ALLOWED_DIMENSION and relationship.disabled
    )
    allowed_policy_counts = Counter()
    active_allowed_source_counts = Counter()
    allowed_value_keys: dict[tuple[str, str, str], list[str]] = {}
    allowed_owner_keys: dict[tuple[str, str], list[str]] = {}
    explicit_none_count = 0
    active_unreviewed_allowed_count = 0
    for relationship in active_allowed:
        active_allowed_source_counts[relationship.source] += 1
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        if source is None or source.kind != "tag" or source.id not in database.tags:
            issues.append(
                f"Allowed Details relationship {relationship.id!r} has no live Tag owner."
            )
            continue
        if not relationship.reviewed:
            active_unreviewed_allowed_count += 1
            issues.append(
                f"Active Allowed Details relationship {relationship.id!r} is not reviewed."
            )
        if (
            len(targets) == 1
            and targets[0].kind == ALLOWED_DIMENSION_STATE
            and targets[0].id == NO_ALLOWED_DIMENSIONS
        ):
            explicit_none_count += 1
            family_id = NO_ALLOWED_DIMENSIONS
        elif targets and targets[0].kind == "modifier_dimension":
            family_id = foundation.canonical_modifier_group(
                targets[0].id, categories,
            )
            mode = str(dict(relationship.details).get("value_scope") or "unreviewed")
            if mode != "only":
                issues.append(
                    f"Active Allowed Details relationship {relationship.id!r} "
                    f"does not use exact selected-value scope: {mode!r}."
                )
            if len(targets) < 2:
                issues.append(
                    f"Active Allowed Details relationship {relationship.id!r} "
                    "does not name an exact supported value."
                )
            for endpoint in targets[1:]:
                value_id = canonical_value_id(endpoint)
                if endpoint.kind != "tag":
                    issues.append(
                        f"Allowed Details relationship {relationship.id!r} "
                        "does not select a stable Tag endpoint."
                    )
                if value_id:
                    allowed_value_keys.setdefault(
                        (source.id, family_id, value_id), [],
                    ).append(relationship.id)
        else:
            family_id = "unsupported"
            issues.append(
                f"Allowed Details relationship {relationship.id!r} has an unsupported shape."
            )
        allowed_policy_counts[family_id] += 1
        allowed_owner_keys.setdefault((source.id, family_id), []).append(
            relationship.id
        )

    duplicate_allowed_owner_count = sum(
        len(relationship_ids) > 1
        for relationship_ids in allowed_owner_keys.values()
    )
    for key, relationship_ids in allowed_owner_keys.items():
        if len(relationship_ids) > 1:
            issues.append(
                f"Tag/family {key!r} has more than one active Allowed Details record."
            )

    active_values = tuple(
        relationship for relationship in relationships
        if relationship.kind == MODIFIER_VALUE and not relationship.disabled
    )
    disabled_values = tuple(
        relationship for relationship in relationships
        if relationship.kind == MODIFIER_VALUE and relationship.disabled
    )
    value_record_counts = Counter()
    value_source_counts = Counter()
    value_keys: dict[tuple[str, str, str], list[str]] = {}
    compatibility_value_endpoints = []
    active_unreviewed_value_count = 0
    for relationship in active_values:
        value_source_counts[relationship.source] += 1
        if not relationship.reviewed:
            active_unreviewed_value_count += 1
            issues.append(
                f"Active Modifier Value relationship {relationship.id!r} is not reviewed."
            )
        details = dict(relationship.details)
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        base_id = str(details.get("base_tag_id") or "")
        family_id = foundation.canonical_modifier_group(
            str(details.get("modifier_dimension_id") or ""), categories,
        )
        if (
            source is None or source.kind != "tag"
            or source.id not in database.tags or base_id not in database.tags
            or len(targets) != 1 or not family_id
        ):
            issues.append(
                f"Modifier Value relationship {relationship.id!r} has incomplete "
                "stable compound authority."
            )
            continue
        value_id = canonical_value_id(targets[0])
        if not value_id:
            continue
        value_record_counts[family_id] += 1
        value_keys.setdefault((base_id, family_id, value_id), []).append(
            relationship.id
        )
        if targets[0].kind != "tag" or targets[0].id != value_id:
            value = database.tags[value_id]
            compatibility_value_endpoints.append({
                "relationship_id": relationship.id,
                "compound_tag_id": source.id,
                "compound_tag": database.tags[source.id].display,
                "base_tag_id": base_id,
                "family_id": family_id,
                "legacy_endpoint_kind": targets[0].kind,
                "legacy_endpoint_id": targets[0].id,
                "canonical_value_tag_id": value_id,
                "canonical_value_tag": value.display,
                "authority": "reviewed_exact_compatibility_resolution",
                "before": (
                    "The reviewed canonical composition retains a legacy literal "
                    "endpoint that resolves exactly to one stable Tag."
                ),
                "after": (
                    "Runtime semantics already use the same unique stable Tag; "
                    "no representation rewrite is proposed by this report."
                ),
                "downstream_effects": [
                    "The exact composition remains available to Tag Details and generation.",
                    "No Tag, Allowed Details policy, or Image Knowledge fact changes.",
                ],
            })

    missing_composition_keys = sorted(
        key for key in allowed_value_keys if key not in value_keys
    )
    for key in missing_composition_keys:
        issues.append(
            f"Allowed Details value {key!r} has no exact Modifier Value composition."
        )
    composition_only_keys = sorted(
        key for key in value_keys if key not in allowed_value_keys
    )

    family_ids = sorted(
        (set(allowed_policy_counts) | set(value_record_counts))
        - {NO_ALLOWED_DIMENSIONS},
        key=lambda family_id: (
            foundation.modifier_group_label(family_id, categories).casefold(),
            family_id,
        ),
    )
    policy_families = [{
        "family_id": family_id,
        "family": foundation.modifier_group_label(family_id, categories),
        "active_allowed_dimension_count": allowed_policy_counts[family_id],
        "allowed_value_path_count": sum(
            key[1] == family_id for key in allowed_value_keys
        ),
        "modifier_value_count": value_record_counts[family_id],
        "unique_modifier_value_path_count": sum(
            key[1] == family_id for key in value_keys
        ),
        "composition_only_path_count": sum(
            key[1] == family_id for key in composition_only_keys
        ),
    } for family_id in family_ids]

    retirements = tuple(
        (audit, item)
        for audit in audits
        for item in audit.get("allowed_dimension_retirements", ())
    )
    by_id = {relationship.id: relationship for relationship in relationships}
    disabled_retirement_count = 0
    superseded_retirement_count = 0
    for audit, item in retirements:
        relationship = by_id.get(str(item["relationship_id"]))
        if relationship is None:
            issues.append(
                f"Reviewed Allowed Details retirement {item['relationship_id']!r} is missing."
            )
        elif relationship.disabled:
            disabled_retirement_count += 1
        elif (
            relationship.reviewed
            and str(dict(relationship.details).get("audit_cohort_id") or "")
            == str(audit.get("cohort_id") or "")
        ):
            superseded_retirement_count += 1
        else:
            issues.append(
                f"Reviewed Allowed Details retirement {relationship.id!r} "
                "is neither disabled history nor its audited replacement."
            )

    legacy_inventory = foundation.legacy_modifier_inventory(
        database, categories, roles,
    )
    legacy_rows = []
    legacy_group_counts: dict[str, Counter] = {}
    legacy_group_values: dict[str, set[str]] = {}
    legacy_group_suggestions: dict[str, set[str]] = {}
    for candidate in legacy_inventory.candidates:
        current = (
            candidate.effective_family_id
            or "ordinary Tag with no reviewed modifier-family role"
        )
        suggestions = list(candidate.suggested_family_ids)
        if candidate.requires_review:
            before = (
                f"Current runtime authority: {current}. Exact legacy literal "
                "matches are migration evidence only."
            )
            after = (
                "No authority changes unless a person records one exact "
                "Retain Modifier Role, Change Family, or Keep Ordinary decision."
            )
            authority = "review_required"
        else:
            before = (
                f"Current runtime authority: {current}; the lexical match is "
                "non-authoritative corroborating evidence."
            )
            after = "No change is proposed because canonical Category authority already resolves the role."
            authority = "canonical_category_role"
        row = {
            "family": ", ".join(candidate.legacy_groups),
            "tag_id": candidate.tag_id,
            "tag": candidate.display,
            "category_id": candidate.category_id,
            "category": candidate.category_label,
            "status": candidate.status,
            "current_family_id": candidate.current_family_id,
            "current_family": candidate.current_family_label,
            "effective_family_id": candidate.effective_family_id,
            "effective_family": candidate.effective_family_label,
            "suggested_family_ids": suggestions,
            "suggested_families": list(candidate.suggested_family_labels),
            "legacy_matches": [{
                "value_id": match.value_id,
                "value": match.display,
                "legacy_family": match.group,
                "sources": list(match.sources),
            } for match in candidate.matches],
            "ambiguity_reasons": list(candidate.ambiguity_reasons),
            "source_fingerprint": candidate.fingerprint,
            "requires_review": candidate.requires_review,
            "authority": authority,
            "before": before,
            "after": after,
            "review_options": [
                {
                    "decision": "retain_modifier_role",
                    "semantics": (
                        "Record one reviewed explicit Modifier Role using the "
                        +(
                            "exact suggested stable family: " + ", ".join(suggestions)
                            if suggestions else
                            "stable reusable family selected during review; no family is inferred"
                        ) + "."
                    ),
                },
                {
                    "decision": "change_family",
                    "semantics": (
                        "Record one reviewed explicit Modifier Role to the exact "
                        "stable reusable family selected during review."
                    ),
                },
                {
                    "decision": "keep_ordinary",
                    "semantics": (
                        "Record the explicit Ordinary state so lexical evidence "
                        "cannot classify this stable Tag as a modifier value."
                    ),
                },
            ] if candidate.requires_review else [],
            "downstream_effects": [
                "A retained or changed role would affect reusable modifier-value choices only after review.",
                "Keep Ordinary would preserve the ordinary Tag policy editor and block lexical fallback.",
                "No option creates a Tag, composition, Allowed Details policy, or Image Knowledge fact.",
            ],
        }
        legacy_rows.append(row)
        for group in candidate.legacy_groups:
            counts = legacy_group_counts.setdefault(group, Counter())
            counts["candidate_count"] += 1
            counts[candidate.status] += 1
            counts["review_required_count"] += int(candidate.requires_review)
            legacy_group_suggestions.setdefault(group, set()).update(suggestions)
        for match in candidate.matches:
            legacy_group_values.setdefault(match.group, set()).add(match.value_id)

    legacy_groups = [{
        "legacy_family": group,
        "matched_candidate_count": counts["candidate_count"],
        "matched_legacy_value_count": len(legacy_group_values[group]),
        "category_backed_count": counts["category_backed"],
        "review_required_count": counts["review_required_count"],
        "family_mismatch_count": counts["family_mismatch"],
        "suggested_stable_family_ids": sorted(legacy_group_suggestions[group]),
    } for group, counts in sorted(legacy_group_counts.items())]
    role_candidates = [
        row for row in legacy_rows if row["requires_review"]
    ]

    return {
        "canonical_modifier_role_count": len(active_roles),
        "disabled_modifier_role_count": len(disabled_roles),
        "explicit_ordinary_modifier_role_count": sum(
            resolution.is_ordinary for resolution in roles.values()
        ),
        "canonical_modifier_role_missing_tag_count": len(missing_role_tags),
        "category_backed_modifier_value_count": sum(
            len(values) for values in definitions.values()
        ),
        "canonical_modifier_role_families": role_families,
        "canonical_modifier_role_family_count": len(role_families),
        "canonical_allowed_dimension_count": len(active_allowed) + len(disabled_allowed),
        "active_allowed_dimension_count": len(active_allowed),
        "disabled_allowed_dimension_count": len(disabled_allowed),
        "explicit_no_allowed_dimensions_count": explicit_none_count,
        "active_unreviewed_allowed_dimension_count": active_unreviewed_allowed_count,
        "duplicate_allowed_dimension_owner_count": duplicate_allowed_owner_count,
        "allowed_value_path_count": len(allowed_value_keys),
        "canonical_modifier_value_count": len(active_values),
        "disabled_modifier_value_count": len(disabled_values),
        "active_unreviewed_modifier_value_count": active_unreviewed_value_count,
        "unique_modifier_value_path_count": len(value_keys),
        "missing_exact_modifier_composition_count": len(missing_composition_keys),
        "composition_only_modifier_value_count": len(composition_only_keys),
        "reviewed_allowed_dimension_retirement_count": len(retirements),
        "disabled_allowed_dimension_retirement_count": disabled_retirement_count,
        "superseded_allowed_dimension_retirement_count": superseded_retirement_count,
        "canonical_allowed_dimension_source_counts": dict(sorted(Counter(
            relationship.source
            for relationship in (*active_allowed, *disabled_allowed)
        ).items())),
        "active_allowed_dimension_source_counts": dict(sorted(
            active_allowed_source_counts.items()
        )),
        "modifier_value_source_counts": dict(sorted(value_source_counts.items())),
        "canonical_modifier_policy_families": policy_families,
        "canonical_modifier_policy_family_count": len(policy_families),
        "modifier_value_compatibility_endpoints": sorted(
            compatibility_value_endpoints,
            key=lambda item: item["relationship_id"],
        ),
        "modifier_value_compatibility_endpoint_count": len(
            compatibility_value_endpoints
        ),
        "legacy_modifier_total_value_count": legacy_inventory.total_legacy_values,
        "legacy_modifier_matched_value_count": legacy_inventory.matched_legacy_values,
        "legacy_modifier_unmatched_value_count": legacy_inventory.unmatched_legacy_values,
        "legacy_modifier_shared_value_count": legacy_inventory.shared_legacy_values,
        "legacy_modifier_match_count": len(legacy_rows),
        "legacy_modifier_matches": legacy_rows,
        "legacy_modifier_family_groups": legacy_groups,
        "legacy_modifier_family_group_count": len(legacy_groups),
        "modifier_role_candidates": role_candidates,
        "modifier_role_candidate_count": len(role_candidates),
        "modifier_role_candidate_status_counts": dict(sorted(Counter(
            row["status"] for row in role_candidates
        ).items())),
        "modifier_policy_issues": issues,
        "modifier_policy_issue_count": len(issues),
    }


def _related_collection_inventory(
    database: TagDatabase,
    categories: CategoryRegistry,
    relationships,
    semantic_holds,
    defaults: Path,
) -> dict:
    """Rank shipped advisory evidence without promoting co-occurrence."""

    active_related = tuple(
        relationship for relationship in relationships
        if relationship.kind == ADVISORY_ASSOCIATION
        and not relationship.disabled
    )
    disabled_related = tuple(
        relationship for relationship in relationships
        if relationship.kind == ADVISORY_ASSOCIATION
        and relationship.disabled
    )
    issues = []
    related_authorities = []
    for relationship in active_related:
        endpoints = relationship.endpoints
        missing = sorted({
            endpoint.id for endpoint in endpoints
            if endpoint.kind == "tag" and endpoint.id not in database.tags
        })
        if not relationship.reviewed:
            issues.append(
                f"Usually Related relationship {relationship.id!r} is not reviewed."
            )
        if missing:
            issues.append(
                f"Usually Related relationship {relationship.id!r} has missing "
                f"Tag endpoints: {', '.join(missing)}."
            )
        related_authorities.append({
            "relationship_id": relationship.id,
            "endpoints": [{
                "tag_id": endpoint.id,
                "tag": (
                    database.tags[endpoint.id].display
                    if endpoint.id in database.tags else endpoint.label
                ),
            } for endpoint in endpoints],
            "scope": relationship.scope,
            "source": relationship.source,
            "authority": "reviewed" if relationship.reviewed else "unreviewed",
            "semantics": (
                "Advisory discovery context only; never an implied image fact, "
                "automatic confirmation, conflict, organization rule, or projection."
            ),
        })

    characters_path = defaults / "characters.json"
    outfits_path = defaults / "outfits.json"
    character_payload = json.loads(characters_path.read_text(encoding="utf-8"))
    outfit_payload = json.loads(outfits_path.read_text(encoding="utf-8"))
    characters = tuple(
        item for item in character_payload.get("characters", ())
        if isinstance(item, dict) and item.get("id") and item.get("name")
    )
    outfits = tuple(
        item for item in outfit_payload.get("outfits", ())
        if isinstance(item, dict) and item.get("id") and item.get("name")
    )
    character_source = (
        dict(character_payload.get("source") or {})
        if isinstance(character_payload.get("source"), dict) else {}
    )
    character_fingerprint = sha256(characters_path.read_bytes()).hexdigest()
    representative_links: dict[str, list[str]] = {}
    for relationship in relationships:
        source = relationship.source_endpoint
        targets = relationship.target_endpoints
        if (
            relationship.kind == ENTITY_TAG
            and relationship.reviewed and not relationship.disabled
            and source is not None and source.kind == "character"
            and len(targets) == 1 and targets[0].kind == "tag"
        ):
            representative_links.setdefault(source.id, []).append(targets[0].id)

    evidence_rows = []
    evidence_families = []
    source_counts = Counter()
    status_counts = Counter()
    top_category_counts = Counter()
    blocking_reason_counts = Counter()
    missing_target_count = 0
    ambiguous_target_count = 0
    missing_representative_count = 0
    existing_member_count = 0
    out_of_scope_count = 0
    example_reference_count = 0
    question_profile_count = 0
    question_profile_row_count = 0
    eligible_top_categories = {"Appearance", "Apparel", "Style"}

    for character in sorted(
        characters,
        key=lambda item: (normalize_tag(item["name"]), str(item["id"])),
    ):
        associations = tuple(
            item for item in character.get("tag_associations", ())
            if isinstance(item, dict) and str(item.get("tag") or "").strip()
        )
        if not associations:
            continue
        question_profile_indexes = set()
        for index, association in enumerate(associations):
            try:
                qualifies = (
                    int(association.get("sample_count") or 0) >= 5
                    and float(association.get("rate") or 0.0) >= 0.75
                    and float(association.get("lift") or 0.0) >= 3.0
                    and float(association.get("confidence") or 0.0) >= 0.45
                )
            except (TypeError, ValueError):
                issues.append(
                    f"Character {character['id']!r} has malformed aggregate "
                    f"evidence at index {index}."
                )
                continue
            if qualifies:
                question_profile_indexes.add(index)
        question_profile_indexes = set(sorted(question_profile_indexes)[:12])
        question_profile_count += int(bool(question_profile_indexes))
        question_profile_row_count += len(question_profile_indexes)
        character_id = str(character["id"])
        linked_ids = tuple(dict.fromkeys(representative_links.get(character_id, ())))
        if len(linked_ids) > 1:
            issues.append(
                f"Character {character_id!r} has more than one reviewed "
                "representative Tag."
            )
            representative = None
        elif linked_ids:
            representative = database.tags.get(linked_ids[0])
        elif character_id in database.tags:
            representative = database.tags[character_id]
        else:
            identity_ids = {
                owner_id
                for value in (character["name"], *character.get("aliases", ()))
                for owner_id in database.identity_owner_ids(str(value))
            }
            representative = (
                database.tags.get(next(iter(identity_ids)))
                if len(identity_ids) == 1 else None
            )
        if (
            representative is not None
            and categories.effective_semantic_role(representative.category)
            != "character_identity"
        ):
            representative = None
        if representative is None:
            missing_representative_count += len(associations)
        current_members = {
            owner_id
            for value in character.get("sdxl_tags", ())
            for owner_id in database.identity_owner_ids(str(value))
        }
        family_rows = []
        for association_index, association in enumerate(associations):
            evidence_name = str(association["tag"])
            target_ids = tuple(database.identity_owner_ids(evidence_name))
            if not target_ids:
                missing_target_count += 1
                target_id = ""
                target = None
            elif len(target_ids) > 1:
                ambiguous_target_count += 1
                target_id = ""
                target = None
            else:
                target_id = target_ids[0]
                target = database.tags.get(target_id)
            category_path = (
                _category_path(categories, target.category)
                if target is not None else []
            )
            top_category = category_path[0] if category_path else "Unresolved"
            top_category_counts[top_category] += 1
            in_scope = top_category in eligible_top_categories
            if not in_scope:
                out_of_scope_count += 1
            existing = bool(target_id and target_id in current_members)
            existing_member_count += int(existing)
            examples = association.get("examples", ())
            if not isinstance(examples, (list, tuple)):
                examples = ()
            example_reference_count += len(examples)
            source = str(association.get("source") or "unattributed")
            status = str(association.get("status") or "unreviewed")
            source_counts[source] += 1
            status_counts[status] += 1

            blockers = []
            if representative is None:
                blockers.append("No live representative Character Identity Tag.")
            if target is None:
                blockers.append("The observed name does not resolve to one live stable Tag.")
            if not in_scope:
                blockers.append(
                    "The target is outside the Appearance, Apparel, or Style collection scope."
                )
            if not examples:
                blockers.append("No representative image references are preserved.")
            blockers.extend((
                "The aggregate cache has no source fingerprint, capture time, or current local-library scope.",
                "The aggregate does not separate character-wide evidence from outfit-specific evidence.",
                "No durable accepted/rejected collection decision is attached to this observation.",
            ))
            for reason in blockers:
                blocking_reason_counts[reason] += 1

            row = {
                "family": f"character:{character_id}",
                "owner_kind": "character_wide",
                "character_id": character_id,
                "character": str(character["name"]),
                "representative_tag_id": representative.id if representative else "",
                "representative_tag": representative.display if representative else "",
                "target_tag_id": target_id,
                "target_tag": target.display if target is not None else evidence_name,
                "target_category_path": category_path,
                "observations": int(association.get("observations") or 0),
                "sample_count": int(association.get("sample_count") or 0),
                "rate": float(association.get("rate") or 0.0),
                "lift": float(association.get("lift") or 0.0),
                "confidence": float(association.get("confidence") or 0.0),
                "source": source,
                "source_status": status,
                "source_file_fingerprint": character_fingerprint,
                "source_collection": character_source,
                "representative_examples": list(examples),
                "already_in_collection": existing,
                "eligible_collection_scope": in_scope,
                "current_question_profile_evidence": (
                    association_index in question_profile_indexes
                ),
                "authority": "legacy_ranked_evidence_only",
                "blocking_reasons": blockers,
                "before": (
                    "Historical aggregate co-occurrence evidence only; no "
                    "reviewed collection membership or Usually Related authority."
                ),
                "after": (
                    "No change. A future current-library review may add the exact "
                    "stable target to this character collection after preserving "
                    "scope, examples, and a durable decision."
                ),
                "downstream_effects": [
                    (
                        "This aggregate currently contributes to advisory Character identity question ranking."
                        if association_index in question_profile_indexes else
                        "This aggregate does not meet the current Character identity question-profile threshold."
                    ),
                    "Ranking does not confirm the target on any image.",
                    "The observation does not create a general Usually Related relationship.",
                    "No Character Knowledge collection, System Knowledge, or Image Knowledge is changed.",
                ],
            }
            family_rows.append(row)

        family_rows.sort(key=lambda item: (
            -item["confidence"], -item["observations"], -item["lift"],
            normalize_tag(item["target_tag"]), item["target_tag_id"],
        ))
        for rank, row in enumerate(family_rows, start=1):
            row["rank_within_collection"] = rank
        evidence_rows.extend(family_rows)
        evidence_families.append({
            "family": f"character:{character_id}",
            "character_id": character_id,
            "character": str(character["name"]),
            "representative_tag_id": representative.id if representative else "",
            "evidence_count": len(family_rows),
            "eligible_scope_count": sum(
                row["eligible_collection_scope"] for row in family_rows
            ),
            "maximum_confidence": max(
                (row["confidence"] for row in family_rows), default=0.0,
            ),
            "question_profile_evidence_count": sum(
                row["current_question_profile_evidence"] for row in family_rows
            ),
            "authority": "legacy_ranked_evidence_only",
            "candidate_count": 0,
        })

    related_holds = [
        item for item in semantic_holds
        if item["relationship_kind"] == ADVISORY_ASSOCIATION
    ]
    collection_candidates = []
    related_candidates = []
    return {
        "canonical_usually_related_authorities": related_authorities,
        "canonical_usually_related_count": len(active_related),
        "disabled_usually_related_count": len(disabled_related),
        "active_unreviewed_usually_related_count": sum(
            not relationship.reviewed for relationship in active_related
        ),
        "reviewed_usually_related_hold_count": len(related_holds),
        "usually_related_candidates": related_candidates,
        "usually_related_candidate_count": len(related_candidates),
        "shipped_character_count": len(characters),
        "shipped_outfit_count": len(outfits),
        "character_collection_member_count": sum(
            len(item.get("sdxl_tags", ())) for item in characters
        ),
        "outfit_collection_member_count": sum(
            len(item.get("sdxl_tags", ())) for item in outfits
        ),
        "legacy_character_association_owner_count": len(evidence_families),
        "legacy_character_association_count": len(evidence_rows),
        "legacy_character_association_source_counts": dict(sorted(source_counts.items())),
        "legacy_character_association_status_counts": dict(sorted(status_counts.items())),
        "legacy_character_association_top_category_counts": dict(sorted(
            top_category_counts.items()
        )),
        "legacy_character_association_missing_target_count": missing_target_count,
        "legacy_character_association_ambiguous_target_count": ambiguous_target_count,
        "legacy_character_association_missing_representative_count": (
            missing_representative_count
        ),
        "legacy_character_association_existing_member_count": existing_member_count,
        "legacy_character_association_eligible_scope_count": sum(
            row["eligible_collection_scope"] for row in evidence_rows
        ),
        "legacy_character_association_out_of_scope_count": out_of_scope_count,
        "legacy_character_association_example_reference_count": example_reference_count,
        "legacy_character_association_question_profile_count": question_profile_count,
        "legacy_character_association_question_profile_row_count": (
            question_profile_row_count
        ),
        "legacy_character_association_evidence": evidence_rows,
        "legacy_character_association_families": evidence_families,
        "legacy_character_association_blocking_reason_counts": dict(sorted(
            blocking_reason_counts.items()
        )),
        "collection_suggestion_candidates": collection_candidates,
        "collection_suggestion_candidate_count": len(collection_candidates),
        "related_collection_issues": issues,
        "related_collection_issue_count": len(issues),
    }


def _training_projection_inventory(
    defaults: Path,
    database: TagDatabase,
    relationships,
    semantic_audits,
    *,
    identity_dispositions,
    category_base_candidates,
    semantic_candidates,
    semantic_holds,
    constraint_holds,
    modifier_inventory,
    related_collection_inventory,
) -> dict:
    """Trace audited Knowledge classes to current training behavior.

    The KM-05 matrix remains a decision memo. Reviewed records compiled into
    ``consumer_policies.json`` are runtime policy authority, while the caption
    projector's implemented paths determine whether a mode currently changes
    output. This report keeps those layers separate and never opens an image or
    renders a caption.
    """

    resolver = ConsumerPolicyResolver.from_paths(
        defaults / "consumer_policies.json",
    )
    policy_records = [
        record for record in resolver.records
        if record.consumer == TRAINING_PROJECTION
    ]
    exact_exclusion_records = [
        record for record in policy_records
        if record.selector_type in {"tag", "compatibility_term"}
        and record.mode == "exclude_from_consumer"
        and record.reviewed and not record.disabled
    ]
    exact_tag_policies = {
        record.selector_id: record
        for record in policy_records
        if record.selector_type == "tag"
        and record.reviewed and not record.disabled
    }

    matrix_path = ROOT / "tools" / "km05-consumer-applicability-matrix.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    matrix_defaults = {
        str(item["kind"]): item
        for item in matrix.get("relationship_defaults", ())
    }
    active_counts = Counter(
        relationship.kind for relationship in relationships
        if relationship.reviewed and not relationship.disabled
    )
    semantic_hold_counts = Counter(
        item["relationship_kind"] for item in semantic_holds
    )
    semantic_candidate_counts = Counter(
        item["relationship_kind"] for item in semantic_candidates
    )

    runtime_contracts = {
        IDENTITY_ALIAS: (
            "Tag ordering canonicalizes reviewed aliases by default; a profile "
            "may explicitly preserve source spelling.",
            "A reviewed identity decision changes canonical spelling or exact "
            "restricted-term handling, never the confirmed fact.",
        ),
        CATEGORY_BASE: (
            "Category Base is not traversed by the caption projector and cannot "
            "add the base Tag to output.",
            "Approval changes organization and inherited policy only; training "
            "output stays unchanged unless a separate Broader Tag is reviewed.",
        ),
        SPECIFICITY: (
            "The default keep-most-specific profile can omit a redundant "
            "confirmed broader Tag for one owned subject. The opt-in "
            "include-broader profile can emit reviewed ancestors for that same "
            "owned subject.",
            "Approval makes the target eligible for those named hierarchy "
            "profiles; it does not confirm the target in Image Knowledge.",
        ),
        ENTAILMENT: (
            "The reviewed conditional policy exists, but the current caption "
            "projector does not traverse Also Means relationships.",
            "Approval alone does not change output; a later named training "
            "profile must implement and explain entailment expansion.",
        ),
        ADVISORY_ASSOCIATION: (
            "Usually Related is excluded from training projection and is not "
            "traversed by the caption projector.",
            "Approval could support review suggestions but would still not add "
            "a training token automatically.",
        ),
        SCOPED_CONSTRAINT: (
            "The owner-aware hierarchy path holds contrary values for review "
            "instead of choosing or deleting one; broader constraint coverage "
            "remains partial.",
            "A reviewed constraint can explain a held projection conflict but "
            "cannot rewrite or remove either confirmed Image Knowledge fact.",
        ),
        MODIFIER_ROLE: (
            "Modifier Role classifies reusable values; it is not a direct "
            "caption token or relationship traversal.",
            "Approval changes reusable-family classification only. A separate "
            "reviewed composition and named profile are required for output.",
        ),
        MODIFIER_VALUE: (
            "The canonical composition graph is available to editors, but the "
            "caption projector does not directly traverse Modifier Value "
            "relationships.",
            "A reviewed composition remains explanatory until an explicit "
            "training automation/profile combines confirmed scoped inputs.",
        ),
        ALLOWED_DIMENSION: (
            "Allowed Details governs which reusable compositions may be built; "
            "it never emits a value or base Tag.",
            "Approval changes composition policy only and has no direct caption "
            "effect.",
        ),
        ASSOCIATED_CHARACTER: (
            "Associated-character and legacy collection evidence are excluded "
            "from training output; only explicitly confirmed character/outfit "
            "facts enter a selected profile.",
            "A reviewed collection member remains organizational knowledge and "
            "does not become a per-image or training fact.",
        ),
    }
    class_inputs = (
        {
            "class": "identity and aliases",
            "kind": IDENTITY_ALIAS,
            "reviewed_evidence_count": len(identity_dispositions),
            "review_candidate_count": 0,
            "review_hold_count": 0,
        },
        {
            "class": "Category Base",
            "kind": CATEGORY_BASE,
            "reviewed_evidence_count": 0,
            "review_candidate_count": len(category_base_candidates),
            "review_hold_count": 0,
        },
        {
            "class": "Broader Tag",
            "kind": SPECIFICITY,
            "reviewed_evidence_count": 0,
            "review_candidate_count": semantic_candidate_counts[SPECIFICITY],
            "review_hold_count": semantic_hold_counts[SPECIFICITY],
        },
        {
            "class": "Also Means",
            "kind": ENTAILMENT,
            "reviewed_evidence_count": 0,
            "review_candidate_count": semantic_candidate_counts[ENTAILMENT],
            "review_hold_count": semantic_hold_counts[ENTAILMENT],
        },
        {
            "class": "Usually Related",
            "kind": ADVISORY_ASSOCIATION,
            "reviewed_evidence_count": 0,
            "review_candidate_count": semantic_candidate_counts[
                ADVISORY_ASSOCIATION
            ],
            "review_hold_count": semantic_hold_counts[ADVISORY_ASSOCIATION],
        },
        {
            "class": "Contrary Values",
            "kind": SCOPED_CONSTRAINT,
            "reviewed_evidence_count": 0,
            "review_candidate_count": 0,
            "review_hold_count": len(constraint_holds),
        },
        {
            "class": "Modifier Role",
            "kind": MODIFIER_ROLE,
            "reviewed_evidence_count": modifier_inventory[
                "legacy_modifier_match_count"
            ],
            "review_candidate_count": modifier_inventory[
                "modifier_role_candidate_count"
            ],
            "review_hold_count": 0,
        },
        {
            "class": "Modifier Value",
            "kind": MODIFIER_VALUE,
            "reviewed_evidence_count": modifier_inventory[
                "modifier_value_compatibility_endpoint_count"
            ],
            "review_candidate_count": 0,
            "review_hold_count": 0,
        },
        {
            "class": "Allowed Details",
            "kind": ALLOWED_DIMENSION,
            "reviewed_evidence_count": modifier_inventory[
                "reviewed_allowed_dimension_retirement_count"
            ],
            "review_candidate_count": 0,
            "review_hold_count": 0,
        },
        {
            "class": "Related / Character collection evidence",
            "kind": ASSOCIATED_CHARACTER,
            "reviewed_evidence_count": related_collection_inventory[
                "legacy_character_association_count"
            ],
            "review_candidate_count": related_collection_inventory[
                "collection_suggestion_candidate_count"
            ],
            "review_hold_count": 0,
        },
    )

    issues = []
    class_rows = []
    policy_mode_by_kind = {}
    for item in class_inputs:
        kind = item["kind"]
        decision = resolver.resolve(
            TRAINING_PROJECTION,
            relationship_kind=kind,
        )
        policy_mode_by_kind[kind] = decision.mode
        memo = matrix_defaults.get(kind, {})
        memo_decision = dict(memo.get("applicability", {})).get(
            TRAINING_PROJECTION, {}
        )
        memo_mode = str(memo_decision.get("mode") or "")
        if decision.failed_closed:
            issues.append(
                f"Training policy for {kind!r} failed closed: {decision.explanation}"
            )
        if not memo_mode:
            issues.append(
                f"KM-05 decision memo has no training mode for {kind!r}."
            )
        elif decision.mode != memo_mode:
            issues.append(
                f"Training policy for {kind!r} resolves to {decision.mode!r}, "
                f"not the decision-memo mode {memo_mode!r}."
            )
        current_behavior, accepted_effect = runtime_contracts[kind]
        class_rows.append({
            **item,
            "active_canonical_relationship_count": active_counts[kind],
            "policy_mode": decision.mode,
            "policy_record_id": decision.record_id,
            "policy_failed_closed": decision.failed_closed,
            "decision_memo_current_state": str(
                memo_decision.get("current_state") or ""
            ),
            "policy_owner": str(memo.get("policy_owner") or ""),
            "current_runtime_behavior": current_behavior,
            "accepted_candidate_effect": accepted_effect,
            "image_knowledge_effect": (
                "None. Projection remains a named selective view of confirmed "
                "facts and never writes back to Image Knowledge."
            ),
        })

    candidate_effects = []
    for item in category_base_candidates:
        candidate_effects.append({
            "family": " / ".join(item["category_path"]),
            "candidate_type": CATEGORY_BASE,
            "source_id": item["category_id"],
            "source": item["category"],
            "target_id": item["candidate_tag_id"],
            "target": item["candidate_tag"],
            "policy_mode": policy_mode_by_kind[CATEGORY_BASE],
            "before": item["before"],
            "after": item["after"],
            "training_before": (
                "No canonical Category Base edge is available to consumers."
            ),
            "training_after": (
                "The reviewed Category Base would remain excluded from training "
                "projection; no caption token would be added or removed."
            ),
            "authority": "review_required",
            "downstream_effects": [
                "Organization and inherited reusable policy may change after review.",
                "Training output and Image Knowledge remain unchanged.",
            ],
        })
    for item in semantic_candidates:
        candidate_effects.append({
            "family": item["family"],
            "candidate_type": item["relationship_kind"],
            "source_id": item["source_id"],
            "source": item["source_tag"],
            "target_id": item["target_id"],
            "target": item["target_tag"],
            "policy_mode": policy_mode_by_kind[item["relationship_kind"]],
            "before": item["before"],
            "after": item["after"],
            "training_before": (
                "No reviewed hierarchy path connects this source and target."
            ),
            "training_after": (
                "The default keep-most-specific profile could suppress a "
                "duplicate confirmed broader target, while the explicit "
                "include-broader profile could add it for the same owned "
                "subject. Neither path confirms the target in Image Knowledge."
            ),
            "authority": "review_required",
            "downstream_effects": [
                "Only the selected named hierarchy policy may change caption output.",
                "Image Knowledge remains unchanged.",
            ],
        })
    for item in modifier_inventory["modifier_role_candidates"]:
        candidate_effects.append({
            "family": item["family"],
            "candidate_type": MODIFIER_ROLE,
            "source_id": item["tag_id"],
            "source": item["tag"],
            "target_id": ",".join(item["suggested_family_ids"]),
            "target": ", ".join(item["suggested_families"]),
            "policy_mode": policy_mode_by_kind[MODIFIER_ROLE],
            "before": item["before"],
            "after": item["after"],
            "training_before": (
                "The lexical legacy match has no training authority."
            ),
            "training_after": (
                "A reviewed role would classify reusable composition choices "
                "but would not emit the detached value; a separate reviewed "
                "composition and named profile remain required."
            ),
            "authority": "review_required",
            "downstream_effects": [
                "Reusable-family classification may change after review.",
                "Training output and Image Knowledge remain unchanged.",
            ],
        })
    candidate_effects.sort(key=lambda item: (
        item["candidate_type"], item["family"],
        normalize_tag(item["source"]), item["source_id"],
    ))

    training_holds = []
    for audit in semantic_audits:
        family = str(audit["cohort_id"])
        for hold in audit.get("holds", ()):
            field = str(hold.get("field") or "")
            if field not in TRAINING_HOLD_FIELDS:
                continue
            subject = str(hold["subject"])
            record = database.find(subject)
            exact_policy = exact_tag_policies.get(record.id if record else "")
            training_holds.append({
                "family": family,
                "subject": subject,
                "subject_tag_id": record.id if record else "",
                "field": field,
                "candidates": [
                    str(value) for value in hold.get("candidates", ())
                    if str(value).strip()
                ],
                "reason": str(hold["reason"]),
                "exact_training_policy_record_id": (
                    exact_policy.id if exact_policy is not None else ""
                ),
                "exact_training_policy_mode": (
                    exact_policy.mode if exact_policy is not None else ""
                ),
                "before": (
                    "A reviewed semantic audit evaluated this subject and the "
                    "listed possible output tokens."
                ),
                "after": (
                    "The hold creates no relationship or runtime output rule. "
                    "The current exporter may emit the confirmed subject under "
                    "its selected profile, but it does not manufacture the "
                    "listed candidates from this hold."
                ),
                "authority": "reviewed_hold_not_runtime_policy",
                "downstream_effects": [
                    "Candidate tokens remain excluded from automatic expansion.",
                    "Any source-level omission or composition rule still needs "
                    "an exact reviewed training-profile policy.",
                    "No Image Knowledge fact is added, removed, or rewritten.",
                ],
            })
    training_holds.sort(key=lambda item: (
        item["family"], normalize_tag(item["subject"]), item["field"],
    ))

    follow_ups = [
        {
            "id": "exact_training_hold_policy",
            "owner": "TRN-02",
            "finding": (
                f"{len(training_holds)} reviewed training-specific holds have "
                "no exact runtime Tag policy."
            ),
            "suggestion": (
                "Review them as one goal/profile-scoped batch before deciding "
                "which sources are omitted, retained, or combined; do not turn "
                "audit prose into unattended global rules."
            ),
        },
        {
            "id": "entailment_projection",
            "owner": "TRN-02",
            "finding": (
                "Also Means resolves to conditional_projection, but the current "
                "caption projector does not traverse entailment."
            ),
            "suggestion": (
                "Evaluate explicit goal/profile-specific entailment expansion "
                "with visible relationship paths and token-budget effects."
            ),
        },
        {
            "id": "modifier_projection",
            "owner": "TRN-02",
            "finding": (
                "Modifier Value and Allowed Details authority is available, but "
                "the caption projector does not consume it directly."
            ),
            "suggestion": (
                "Keep detached values prohibited and test only explicit scoped "
                "composition/combination outcomes in named profiles."
            ),
        },
        {
            "id": "consumer_policy_handoff",
            "owner": "TRN-02",
            "finding": (
                "The reviewed policy registry and the caption projector are "
                "separate runtime layers; output behavior is implemented by "
                "profile code rather than by resolving every policy record."
            ),
            "suggestion": (
                "A future training implementation should resolve and display "
                "the exact policy record without weakening the current profile, "
                "owner-scope, content-rating, or explicit exclusion controls."
            ),
        },
    ]

    return {
        "training_projection_audit_mode": "report_only_no_caption_generation",
        "training_projection_image_scan_count": 0,
        "training_projection_caption_render_count": 0,
        "training_projection_write_count": 0,
        "training_policy_record_count": len(policy_records),
        "training_exact_restriction_count": len(exact_exclusion_records),
        "training_decision_memo_status": str(matrix.get("status") or ""),
        "training_projection_classes": class_rows,
        "training_projection_class_count": len(class_rows),
        "training_projection_candidate_effects": candidate_effects,
        "training_projection_candidate_effect_count": len(candidate_effects),
        "training_projection_candidate_mode_counts": dict(sorted(Counter(
            item["policy_mode"] for item in candidate_effects
        ).items())),
        "training_projection_review_holds": training_holds,
        "training_projection_review_hold_count": len(training_holds),
        "training_projection_review_hold_family_count": len({
            item["family"] for item in training_holds
        }),
        "training_projection_review_hold_field_counts": dict(sorted(Counter(
            item["field"] for item in training_holds
        ).items())),
        "training_projection_review_hold_exact_policy_count": sum(
            bool(item["exact_training_policy_record_id"])
            for item in training_holds
        ),
        "training_projection_follow_ups": follow_ups,
        "training_projection_follow_up_count": len(follow_ups),
        "training_projection_issues": issues,
        "training_projection_issue_count": len(issues),
    }


def audit(
    defaults: Path | None = None,
    *,
    apply: bool = False,
) -> dict:
    """Report conservative suggestions against current canonical authority.

    This historical audit used to write ``community_tags.json`` and treated
    retired inline parent/implication projections as live authority. Canonical
    relationships and the reviewed semantic compiler now own those decisions,
    so this compatibility entry point is permanently report-only.
    """

    if apply:
        raise ValueError(
            "Direct default-audit apply is retired. Review changes through the "
            "canonical KM-03/KM-04 relationship and semantic-audit workflows."
        )
    defaults = Path(defaults or ROOT / "data" / "defaults")
    effective = load_effective_tag_defaults(defaults)
    records = [dict(item) for item in effective.tags]
    database = _effective_tag_database(defaults, records)
    categories = database._categories
    foundation = FoundationKnowledge(
        defaults / "modifiers.json", defaults / "concepts.json",
    )
    patterns = PatternRegistry(
        defaults / "patterns.json",
        defaults / "__audit_no_user_patterns__.json",
    )
    engine = SuggestionEngine(foundation, patterns, database)
    relationships = tuple(
        RelationshipStore(defaults / "relationships.json").relationships.values()
    )
    publish_tag_alias_storage_authority(database, relationships)
    categories.configure_category_base_authority(relationships)
    semantic_index = tag_semantic_relationship_index(relationships)
    category_base_candidates = _category_base_candidates(
        database, categories, semantic_index,
    )
    category_base_authorities = [
        categories.direct_category_base(category_id)
        for category_id in categories.categories
    ]
    (
        identity_collisions,
        missing_identity_owner_count,
        identity_name_count,
    ) = _identity_collisions(database)
    identity_resolutions = load_reviewed_tag_identity_resolutions(
        IDENTITY_REVIEW_PATH,
    )
    identity_dispositions = _identity_disposition_rows(identity_resolutions)
    identity_disposition_counts = Counter(
        item["decision"] for item in identity_dispositions
    )
    semantic_inventory = _semantic_relationship_inventory(
        database, relationships,
    )
    semantic_audits = load_reviewed_tag_semantic_audits(SEMANTIC_AUDIT_DIR)
    semantic_holds = _semantic_review_holds(semantic_audits)
    constraint_inventory = _scoped_constraint_inventory(
        database, relationships, defaults / "conflicts.json",
    )
    constraint_holds = _constraint_review_holds(semantic_audits)
    modifier_inventory = _modifier_policy_inventory(
        database, categories, foundation, relationships, semantic_audits,
    )
    related_collection_inventory = _related_collection_inventory(
        database, categories, relationships, semantic_holds, defaults,
    )
    semantic_hold_counts = Counter(
        item["relationship_kind"] for item in semantic_holds
    )
    audited_semantic_evidence_counts = Counter(
        str(item.get("kind") or "")
        for audit_record in semantic_audits
        for item in audit_record.get("relationships", ())
    )
    compiled_audit_semantic_counts = Counter(
        relationship.kind for relationship in relationships
        if relationship.kind in SEMANTIC_KINDS
        and relationship.reviewed
        and not relationship.disabled
        and relationship.source == "CollectiGen reviewed Tag semantic audit"
    )

    changes = []
    semantic_candidates = []
    family_candidates = []
    missing_generics = Counter()
    for record in database.tags.values():
        tag = str(record.display or "").strip()
        if not tag:
            continue
        suggestion = engine.suggest(tag, include_similar=False)
        current_category = str(record.category or "uncategorized")
        if suggestion.generic_tag:
            missing_generics[suggestion.generic_tag] += 1
        if suggestion.pattern_id.startswith("known-family:"):
            if current_category == "uncategorized":
                family_candidates.append({
                    "tag": tag,
                    "category": suggestion.category,
                    "confidence": round(suggestion.confidence, 3),
                    "reason": suggestion.reason,
                    "generic": suggestion.generic_tag,
                })
            continue
        trusted = (
            suggestion.confidence >= 0.95
            and suggestion.category in categories.categories
        )
        if not trusted:
            continue

        changed_fields = []
        proposed_category = current_category
        if current_category == "uncategorized":
            if current_category != suggestion.category:
                proposed_category = suggestion.category
                changed_fields.append(
                    f"category: {current_category} -> {suggestion.category}"
                )
        if proposed_category != suggestion.category:
            continue

        if suggestion.concept_id and not record.concept_id:
            changed_fields.append(f"concept: {suggestion.concept_id}")
        for key, value in suggestion.properties.items():
            if key not in record.properties:
                changed_fields.append(f"property: {key}={value}")

        if suggestion.parent_id and suggestion.parent_id != record.id:
            parent = database.tags.get(suggestion.parent_id)
            category_path = set(categories.path_ids(proposed_category))
            parent_category = parent.category if parent else ""
            if parent and parent_category not in category_path | {proposed_category}:
                parent_suggestion = engine.suggest(
                    parent.display, include_similar=False,
                )
                if (
                    parent_suggestion.confidence >= 0.95
                    and not parent_suggestion.pattern_id.startswith("known-family:")
                ):
                    parent_category = parent_suggestion.category
            if parent and (
                parent_category == proposed_category
                or parent_category in category_path
            ):
                links = effective_tag_semantic_links_from_index(
                    record, semantic_index,
                )
                if not links.parent_id:
                    changed_fields.append(
                        "Broader Tag review: "
                        f"Not set -> {suggestion.parent_id}"
                    )
                    semantic_candidates.append({
                        "family": (
                            suggestion.pattern_id
                            or suggestion.category
                            or "pattern_evidence"
                        ),
                        "relationship_kind": SPECIFICITY,
                        "source_id": record.id,
                        "source_tag": tag,
                        "target_id": parent.id,
                        "target_tag": parent.display,
                        "scope": "any",
                        "confidence": round(suggestion.confidence, 3),
                        "basis": suggestion.reason,
                        "before": "No active canonical Broader Tag.",
                        "after": (
                            f"One reviewed Broader Tag: {tag} -> "
                            f"{parent.display}."
                        ),
                        "authority": "review_required",
                        "downstream_effects": [
                            "Would make the broader target available to related-"
                            "Tag traversal and reviewed semantic inheritance.",
                            "Could affect effective Base/Allowed Details "
                            "inheritance and opt-in broader-Tag export without "
                            "replacing the source Tag.",
                            "Would not confirm a Tag on an image or rewrite "
                            "Image Knowledge.",
                        ],
                    })

        if changed_fields:
            downstream_effects = []
            if any(field.startswith("category:") for field in changed_fields):
                downstream_effects.append(
                    "Would change Tag Encyclopedia organization and inherited "
                    "Category Base or Allowed Details policy."
                )
            if any(
                field.startswith(("concept:", "property:"))
                for field in changed_fields
            ):
                downstream_effects.append(
                    "Would change reusable pattern classification and future "
                    "Knowledge suggestions."
                )
            if any(
                field.startswith("Broader Tag review:")
                for field in changed_fields
            ):
                downstream_effects.append(
                    "Would change related-Tag discovery and reviewed semantic "
                    "inheritance."
                )
            downstream_effects.append(
                "Would not confirm a Tag on an image or rewrite Image Knowledge."
            )
            changes.append({
                "id": record.id,
                "tag": tag,
                "fields": changed_fields,
                "confidence": round(suggestion.confidence, 3),
                "basis": (
                    suggestion.pattern_id
                    or suggestion.concept_id
                    or suggestion.reason
                ),
                "authority": "review_required",
                "downstream_effects": downstream_effects,
            })

    changes.sort(key=lambda item: (normalize_tag(item["tag"]), item["id"]))
    family_candidates.sort(
        key=lambda item: (normalize_tag(item["tag"]), item["category"]),
    )
    semantic_candidates.sort(
        key=lambda item: (
            item["family"], normalize_tag(item["source_tag"]),
            item["target_id"],
        ),
    )
    semantic_candidate_counts = Counter(
        item["relationship_kind"] for item in semantic_candidates
    )
    training_projection_inventory = _training_projection_inventory(
        defaults,
        database,
        relationships,
        semantic_audits,
        identity_dispositions=identity_dispositions,
        category_base_candidates=category_base_candidates,
        semantic_candidates=semantic_candidates,
        semantic_holds=semantic_holds,
        constraint_holds=constraint_holds,
        modifier_inventory=modifier_inventory,
        related_collection_inventory=related_collection_inventory,
    )
    return {
        "mode": "report only",
        "authority": "effective canonical System Knowledge",
        "legacy_apply_available": False,
        "tags_scanned": len(database.tags),
        "canonical_relationships_scanned": len(relationships),
        "effective_default_findings": list(effective.findings),
        "canonical_name_count": len(database._display_name_owners),
        "active_identity_alias_count": sum(
            relationship.kind == IDENTITY_ALIAS
            and relationship.reviewed
            and not relationship.disabled
            for relationship in relationships
        ),
        "effective_alias_count": sum(
            len(database.effective_aliases(record))
            for record in database.tags.values()
        ),
        "tags_with_effective_aliases": sum(
            bool(database.effective_aliases(record))
            for record in database.tags.values()
        ),
        "identity_name_count": identity_name_count,
        "identity_name_without_live_owner_count": missing_identity_owner_count,
        "identity_collisions": identity_collisions,
        "identity_collision_count": len(identity_collisions),
        "identity_review_dispositions": identity_dispositions,
        "identity_review_candidate_count": len(identity_dispositions),
        "identity_review_disposition_counts": {
            decision: identity_disposition_counts[decision]
            for decision in (
                "merge_approved", "keep_separate", "compatibility_only",
            )
        },
        **semantic_inventory,
        "reviewed_semantic_evidence_count": sum(
            audited_semantic_evidence_counts.values()
        ),
        "reviewed_semantic_evidence_counts": {
            kind: audited_semantic_evidence_counts[kind]
            for kind in SEMANTIC_KINDS
        },
        "reviewed_semantic_evidence_deduplicated_count": sum(
            audited_semantic_evidence_counts[kind]
            - compiled_audit_semantic_counts[kind]
            for kind in SEMANTIC_KINDS
        ),
        "reviewed_semantic_evidence_deduplicated_counts": {
            kind: (
                audited_semantic_evidence_counts[kind]
                - compiled_audit_semantic_counts[kind]
            )
            for kind in SEMANTIC_KINDS
        },
        "semantic_candidates": semantic_candidates,
        "semantic_candidate_count": len(semantic_candidates),
        "semantic_candidate_counts": {
            kind: semantic_candidate_counts[kind]
            for kind in SEMANTIC_KINDS
        },
        "semantic_candidate_family_count": len({
            item["family"] for item in semantic_candidates
        }),
        "semantic_review_holds": semantic_holds,
        "semantic_review_hold_count": len(semantic_holds),
        "semantic_review_hold_counts": {
            kind: semantic_hold_counts[kind]
            for kind in (*SEMANTIC_KINDS, "relationship_bundle")
        },
        "semantic_review_hold_family_count": len({
            item["family"] for item in semantic_holds
        }),
        **constraint_inventory,
        "reviewed_constraint_evidence_count": sum(
            len(audit_record.get("constraints", ()))
            for audit_record in semantic_audits
        ),
        "constraint_candidates": [],
        "constraint_candidate_count": 0,
        "constraint_review_holds": constraint_holds,
        "constraint_review_hold_count": len(constraint_holds),
        "constraint_review_hold_family_count": len({
            item["family"] for item in constraint_holds
        }),
        **modifier_inventory,
        **related_collection_inventory,
        **training_projection_inventory,
        "categories_scanned": len(categories.categories),
        "canonical_category_base_count": sum(
            authority.represented and not authority.ambiguous
            and authority.policy == "own"
            and authority.base_tag_id in database.tags
            for authority in category_base_authorities
        ),
        "ambiguous_category_base_count": sum(
            authority.ambiguous for authority in category_base_authorities
        ),
        "missing_category_base_target_count": sum(
            authority.policy == "own"
            and authority.base_tag_id not in database.tags
            for authority in category_base_authorities
        ),
        "category_base_candidates": category_base_candidates,
        "category_base_candidate_count": len(category_base_candidates),
        "category_base_unchanged_target_count": sum(
            item["effective_target_unchanged"]
            for item in category_base_candidates
        ),
        "category_base_new_target_count": sum(
            not item["effective_target_unchanged"]
            for item in category_base_candidates
        ),
        "changes": changes,
        "change_count": len(changes),
        "family_candidates": family_candidates,
        "family_candidate_count": len(family_candidates),
        "missing_generics": [
            {"tag": tag, "support": support}
            for tag, support in sorted(
                missing_generics.items(), key=lambda item: (-item[1], item[0])
            )
        ],
    }


def main() -> int:
    _configure_utf8_console()
    parser = argparse.ArgumentParser(
        description=(
            "Report conservative category and semantic suggestions against the "
            "effective canonical shipped Tag vocabulary."
        )
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Retired compatibility option; direct default writes are refused.",
    )
    parser.add_argument(
        "--details",
        type=int,
        default=40,
        help="Maximum change and candidate rows to print.",
    )
    args = parser.parse_args()
    if args.apply:
        parser.error(
            "--apply is retired; review changes through the canonical "
            "KM-03/KM-04 workflows"
        )
    report = audit()
    summary = {
        key: value for key, value in report.items()
        if key not in {
            "changes", "family_candidates", "missing_generics",
            "category_base_candidates", "identity_collisions",
            "identity_review_dispositions",
            "semantic_candidates", "semantic_review_holds",
            "semantic_missing_endpoints", "semantic_ambiguous_parent_sources",
            "scoped_semantic_overlaps",
            "constraint_authorities", "constraint_candidates",
            "diagnostic_rule_shims",
            "constraint_review_holds", "constraint_missing_endpoints",
            "constraint_duplicate_direct_pairs",
            "canonical_modifier_role_families",
            "canonical_modifier_policy_families",
            "modifier_value_compatibility_endpoints",
            "legacy_modifier_matches", "legacy_modifier_family_groups",
            "modifier_role_candidates", "modifier_policy_issues",
            "canonical_usually_related_authorities",
            "usually_related_candidates",
            "legacy_character_association_evidence",
            "legacy_character_association_families",
            "collection_suggestion_candidates", "related_collection_issues",
            "training_projection_classes",
            "training_projection_candidate_effects",
            "training_projection_review_holds",
            "training_projection_follow_ups", "training_projection_issues",
        }
    }
    print(json.dumps(summary, indent=2))
    for key in (
        "identity_collisions", "identity_review_dispositions", "changes",
        "semantic_candidates", "semantic_review_holds",
        "semantic_missing_endpoints", "semantic_ambiguous_parent_sources",
        "scoped_semantic_overlaps", "category_base_candidates",
        "constraint_authorities", "constraint_candidates",
        "diagnostic_rule_shims",
        "constraint_review_holds", "constraint_missing_endpoints",
        "constraint_duplicate_direct_pairs",
        "canonical_modifier_role_families",
        "canonical_modifier_policy_families",
        "modifier_value_compatibility_endpoints",
        "legacy_modifier_matches", "legacy_modifier_family_groups",
        "modifier_role_candidates", "modifier_policy_issues",
        "canonical_usually_related_authorities",
        "usually_related_candidates",
        "legacy_character_association_evidence",
        "legacy_character_association_families",
        "collection_suggestion_candidates", "related_collection_issues",
        "training_projection_classes",
        "training_projection_candidate_effects",
        "training_projection_review_holds",
        "training_projection_follow_ups", "training_projection_issues",
        "family_candidates", "missing_generics",
    ):
        print(f"\n{key}:")
        print(json.dumps(
            report[key][:max(0, args.details)], indent=2, ensure_ascii=False,
        ))
    return 1 if (
        report["effective_default_findings"]
        or report["modifier_policy_issues"]
        or report["related_collection_issues"]
        or report["training_projection_issues"]
    ) else 0


if __name__ == "__main__":
    raise SystemExit(main())
