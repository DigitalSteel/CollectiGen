#!/usr/bin/env python3
"""Fail-closed whole-vocabulary coverage and review-queue audit for KM-04."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.default_sync import (
    load_effective_tag_defaults,
    load_tag_default_compilation_source,
)
from core.relationship_store import RelationshipStore, validate_relationships
from core.reviewed_tag_semantics import (
    PLACEHOLDER_NOTES,
    load_reviewed_tag_identity_resolutions,
    load_reviewed_tag_semantic_audits,
    reviewed_tag_retirement_plan,
    reviewed_tag_restoration_plan,
)
from core.tag_collection import normalize_tag


STALE_REVIEW_NOTE_PHRASES = (
    "pending merge review",
    "pending a recoverable merge review",
    "pending recoverable merge review",
    "pending recoverable comparison",
    "pending explicit identity review",
    "until the recoverable merge workflow",
    "while identity review is pending",
    "pending recoverable retirement",
    "pending stable-history comparison",
    "until its stable identity can be merged",
    "retired compatibility",
    "retired name",
    "retired wording",
)


def _collect_stale_review_notes(tags):
    """Find live notes that still describe a completed review or retirement."""
    return tuple(
        sorted(
            normalize_tag(str(tag.get("display") or ""))
            for tag in tags
            if any(
                phrase in str(tag.get("notes") or "").lower()
                for phrase in STALE_REVIEW_NOTE_PHRASES
            )
        )
    )


def _collect_existence_review_status(audits):
    """Separate historical candidates from explicit case-by-case dispositions."""
    candidates: set[str] = set()
    dispositions: dict[str, dict[str, str]] = {}
    issues: list[str] = []
    valid_actions = {
        "add_canonical",
        "add_as_alias",
        "already_alias",
        "already_merged",
        "already_present",
        "do_not_add",
        "retire_candidate",
    }
    for audit in audits:
        selection = audit.get("selection", {})
        declared_retirement = [
            normalize_tag(str(value))
            for value in selection.get("retirement_candidates", ())
            if normalize_tag(str(value))
        ]
        if len(declared_retirement) != len(set(declared_retirement)):
            issues.append("Existence retirement-candidate list contains duplicates.")
        dispositioned_retirement = set()
        for value in selection.get("existence_review_candidates", ()):
            if not isinstance(value, str) or not normalize_tag(value):
                issues.append("Existence-review candidate is not a Tag name.")
                continue
            candidates.add(normalize_tag(value))
        for row in selection.get("existence_dispositions", ()):
            if not isinstance(row, dict):
                issues.append("Existence disposition is not a structured record.")
                continue
            candidate = normalize_tag(str(row.get("candidate") or ""))
            action = str(row.get("action") or "")
            target = normalize_tag(str(row.get("target") or ""))
            reason = str(row.get("reason") or "").strip()
            targetless_actions = {"do_not_add", "retire_candidate"}
            target_required = action not in targetless_actions
            if (
                not candidate
                or action not in valid_actions
                or not reason
                or (target_required and not target)
                or (action in targetless_actions and target)
            ):
                issues.append(
                    "Existence disposition is incomplete or has an unknown action."
                )
                continue
            if candidate in dispositions:
                issues.append(
                    f"Existence-review candidate has duplicate dispositions: {candidate}."
                )
                continue
            dispositions[candidate] = {"action": action}
            if target:
                dispositions[candidate]["target"] = target
            if action == "retire_candidate":
                dispositioned_retirement.add(candidate)
        if set(declared_retirement) != dispositioned_retirement:
            issues.append(
                "Existence retirement-candidate list does not match its "
                "retirement dispositions."
            )
    unexpected = sorted(set(dispositions) - candidates)
    if unexpected:
        issues.append(
            "Existence dispositions do not match historical candidates: "
            + ", ".join(unexpected[:10])
        )
    unresolved = candidates - set(dispositions)
    return candidates, dispositions, unresolved, issues


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check complete effective Tag coverage and unresolved review queues."
    )
    parser.add_argument("--check", action="store_true", help="Fail on unexplained drift.")
    parser.add_argument(
        "--merge-report",
        action="store_true",
        help="Print each recoverable merge-review pair and its current identities.",
    )
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    defaults = ROOT / "data" / "defaults"
    effective = load_effective_tag_defaults(defaults)
    issues = list(effective.findings)
    live = {
        normalize_tag(str(record.get("display") or "")): record
        for record in effective.tags
    }
    if len(live) != len(effective.tags):
        issues.append("Effective vocabulary has duplicate normalized canonical names.")

    audits = load_reviewed_tag_semantic_audits(
        ROOT / "tools" / "tag-semantic-audits"
    )
    decisions = [
        decision
        for audit in audits
        for decision in audit.get("decisions", ())
    ]
    decision_names = [normalize_tag(str(item.get("tag") or "")) for item in decisions]
    if len(set(decision_names)) != len(decision_names):
        issues.append("Reviewed semantic decisions repeat a normalized Tag name.")

    corrections = {
        normalize_tag(str(item.get("tag") or "")): normalize_tag(
            str(item.get("canonical_name") or "")
        )
        for item in decisions
        if item.get("canonical_name")
    }
    resolutions = load_reviewed_tag_identity_resolutions(
        ROOT / "tools" / "tag-identity-reviews" / "km04_identity_reconciliation_001.json"
    )
    approved_name_redirects = {
        name: str(item["canonical"])
        for item in resolutions
        if item["decision"] == "merge_approved"
        for name in item["tags"]
        if name != item["canonical"]
    }
    accounted_decisions = {
        approved_name_redirects.get(
            corrections.get(name, name), corrections.get(name, name)
        )
        for name in decision_names
    }
    historical = load_tag_default_compilation_source(
        defaults,
        include_removed_tag_ids=effective.removed_tag_ids,
    )
    historical_by_name = {
        normalize_tag(str(record.get("display") or "")): record
        for record in historical.tags
    }
    retirement_plan = reviewed_tag_retirement_plan(historical.tags, audits)
    retirement_names = set(retirement_plan.values())
    restoration_plan = reviewed_tag_restoration_plan(historical.tags, audits)
    restoration_names = set(restoration_plan.values())
    for stable_id, name in restoration_plan.items():
        if str(live.get(name, {}).get("id") or "") != stable_id:
            issues.append(f"Reviewed restoration is not live at its stable ID: {name}.")
    live_accounted_decisions = accounted_decisions - retirement_names
    unresolved_decisions = sorted(live_accounted_decisions - set(live))
    if unresolved_decisions:
        issues.append(
            "Reviewed decisions do not resolve to live Tags: "
            + ", ".join(unresolved_decisions[:10])
        )

    unexpected_live_retirements = sorted(retirement_names & set(live))
    if unexpected_live_retirements:
        issues.append(
            "Approved retirements remain live: "
            + ", ".join(unexpected_live_retirements[:10])
        )
    missing_retirement_tombstones = sorted(
        set(retirement_plan) - set(effective.removed_tag_ids)
    )
    if missing_retirement_tombstones:
        issues.append(
            "Approved retirements lack stable-ID tombstones: "
            + ", ".join(missing_retirement_tombstones[:10])
        )

    generated = set(live) - live_accounted_decisions
    copyright_sources = {
        name for name in generated if live[name].get("category") == "copyright_series"
    }
    foundation = {
        name for name in generated if str(live[name].get("id") or "") == "foundation_hair"
    }
    unexpected = sorted(generated - copyright_sources - foundation)
    if unexpected:
        issues.append(
            "Live Tags lack reviewed or generated-source accounting: "
            + ", ".join(unexpected[:10])
        )

    placeholders = sorted(
        name
        for name, record in live.items()
        if not str(record.get("notes") or "").strip()
        or str(record.get("notes") or "").strip() in PLACEHOLDER_NOTES
    )
    if placeholders:
        issues.append("Live Tags retain placeholder notes: " + ", ".join(placeholders[:10]))
    stale_review_notes = _collect_stale_review_notes(effective.tags)
    if stale_review_notes:
        issues.append(
            "Live Tags retain stale review or retirement language: "
            + ", ".join(stale_review_notes[:10])
        )

    merge_pairs: list[tuple[str, str]] = []
    merge_rows: list[tuple[str, tuple[str, str], str]] = []
    unresolved_merge_names: set[str] = set()
    for audit in audits:
        for review in audit.get("identity_reviews", ()):
            if review.get("decision") != "merge_candidate":
                continue
            pair = tuple(
                sorted(
                    corrections.get(
                        normalize_tag(str(value)), normalize_tag(str(value))
                    )
                    for value in review.get("tags", ())
                )
            )
            if len(pair) != 2:
                issues.append("Recoverable merge review does not contain exactly two Tags.")
                continue
            merge_pairs.append(pair)
            merge_rows.append(
                (
                    str(audit.get("cohort_id") or ""),
                    pair,
                    str(review.get("reason") or ""),
                )
            )
            resolution = next(
                (
                    item
                    for item in resolutions
                    if tuple(sorted(item["tags"])) == tuple(sorted(pair))
                ),
                None,
            )
            if resolution is None or resolution["decision"] != "merge_approved":
                unresolved_merge_names.update(
                    value
                    for value in pair
                    if value not in live and value not in retirement_names
                )
    if len(set(merge_pairs)) != len(merge_pairs):
        issues.append("Recoverable merge-review pairs are duplicated.")
    if unresolved_merge_names:
        issues.append(
            "Merge-review names do not resolve to live Tags: "
            + ", ".join(sorted(unresolved_merge_names)[:10])
        )

    resolution_by_pair = {tuple(sorted(item["tags"])): item for item in resolutions}
    candidate_pairs = set(merge_pairs)
    missing_resolutions = sorted(candidate_pairs - set(resolution_by_pair))
    unexpected_resolutions = sorted(set(resolution_by_pair) - candidate_pairs)
    if missing_resolutions:
        issues.append(
            "Merge candidates lack deliberate dispositions: "
            + ", ".join(" / ".join(pair) for pair in missing_resolutions[:10])
        )
    if unexpected_resolutions:
        issues.append(
            "Identity dispositions do not match merge candidates: "
            + ", ".join(" / ".join(pair) for pair in unexpected_resolutions[:10])
        )
    resolution_counts = {
        decision: sum(item["decision"] == decision for item in resolutions)
        for decision in ("merge_approved", "keep_separate", "compatibility_only")
    }
    for item in resolutions:
        if item.get("canonical") and item["canonical"] not in live:
            issues.append(
                f"Approved merge canonical endpoint is not live: {item['canonical']}"
            )
        if (
            item.get("compatibility_tag")
            and item["compatibility_tag"] not in live
            and item["compatibility_tag"] not in retirement_names
        ):
            issues.append(
                "Compatibility-only endpoint is not live: "
                + str(item["compatibility_tag"])
            )
    for item in resolutions:
        if item["decision"] != "merge_approved":
            continue
        canonical_name = str(item["canonical"])
        donor_name = next(name for name in item["tags"] if name != canonical_name)
        donor = historical_by_name.get(donor_name)
        survivor = live.get(canonical_name)
        if donor is None or survivor is None:
            issues.append(
                f"Approved merge cannot resolve historical donor or live survivor: {donor_name} -> {canonical_name}."
            )
            continue
        donor_id = str(donor.get("id") or "")
        survivor_id = str(survivor.get("id") or "")
        if donor_id not in effective.removed_tag_ids:
            issues.append(f"Approved merge donor is not removed: {donor_name}.")
        if effective.merged_tag_ids.get(donor_id) != survivor_id:
            issues.append(
                f"Approved merge redirect drifted: {donor_name} -> {canonical_name}."
            )

    (
        existence_names,
        existence_dispositions,
        unresolved_existence,
        existence_issues,
    ) = _collect_existence_review_status(audits)
    issues.extend(existence_issues)
    for candidate, disposition in existence_dispositions.items():
        action = disposition["action"]
        target = disposition.get("target")
        if target and target not in live:
            issues.append(
                "Existence disposition target is not a live canonical Tag: "
                f"{candidate} -> {target}."
            )
        if (
            action in {"add_canonical", "already_present"}
            and candidate not in live
        ):
            issues.append(
                "Canonical existence disposition is not a live Tag: "
                f"{candidate}."
            )
        if action in {"add_as_alias", "already_alias"} and target in live:
            target_aliases = {
                normalize_tag(str(value))
                for value in live[target].get("aliases", [])
            }
            if candidate not in target_aliases:
                issues.append(
                    "Alias existence disposition is not owned by its target: "
                    f"{candidate} -> {target}."
                )
        if action == "already_merged" and candidate in live:
            issues.append(
                "Already-merged existence disposition remains a live "
                "canonical Tag: "
                f"{candidate}."
            )
        if action == "do_not_add" and candidate in live:
            issues.append(
                "Do-not-add existence disposition unexpectedly names a live Tag: "
                f"{candidate}."
            )
        if action == "retire_candidate" and candidate in live and candidate not in restoration_names:
            issues.append(
                "Applied retirement remains a live Tag: "
                f"{candidate}."
            )
        if action == "retire_candidate" and candidate not in retirement_names | restoration_names:
            issues.append(
                "Retirement disposition lacks an applied stable-ID retirement: "
                f"{candidate}."
            )
    existence_action_counts = {
        action: sum(
            item["action"] == action for item in existence_dispositions.values()
        )
        for action in (
            "add_canonical",
            "add_as_alias",
            "already_alias",
            "already_merged",
            "already_present",
            "do_not_add",
            "retire_candidate",
        )
    }
    unresolved_live_existence = unresolved_existence & set(live)

    relationships = RelationshipStore(defaults / "relationships.json")
    relationship_issues = validate_relationships(relationships.relationships.values())
    issues.extend(item.message for item in relationship_issues)
    retirement_endpoint_ids = set(retirement_plan) | {
        str(source)
        for source, target in effective.merged_tag_ids.items()
        if str(target) in retirement_plan
    }
    retired_relationship_ids = sorted(
        relationship.id
        for relationship in relationships.relationships.values()
        if any(
            endpoint.kind == "tag" and endpoint.id in retirement_endpoint_ids
            for endpoint in relationship.endpoints
        )
    )
    if retired_relationship_ids:
        issues.append(
            "Live relationships retain retired Tag endpoints: "
            + ", ".join(retired_relationship_ids[:10])
        )

    summary = (
        f"{len(live):,} live Tags: {len(live_accounted_decisions):,} live reviewed identities "
        f"from {len(decision_names):,} historical reviewed decisions, "
        f"{len(copyright_sources):,} generated Copyright/Series sources, and "
        f"{len(foundation):,} foundation record; {len(placeholders):,} placeholder notes; "
        f"{len(stale_review_notes):,} stale review notes; "
        f"{len(merge_pairs):,} merge candidates with {len(resolutions):,} deliberate "
        f"dispositions ({resolution_counts['merge_approved']:,} merge-approved, "
        f"{resolution_counts['keep_separate']:,} kept separate, "
        f"{resolution_counts['compatibility_only']:,} compatibility-only); "
        f"{len(existence_names):,} historical existence-review candidates, "
        f"{len(existence_dispositions):,} explicitly dispositioned "
        f"({existence_action_counts['add_canonical']:,} added canonical, "
        f"{existence_action_counts['add_as_alias']:,} added as alias, "
        f"{existence_action_counts['already_alias']:,} already an alias, "
        f"{existence_action_counts['already_merged']:,} already merged, "
        f"{existence_action_counts['already_present']:,} already present, "
        f"{existence_action_counts['do_not_add']:,} deliberately not added, "
        f"{len(retirement_plan):,} applied retirements, {len(restoration_plan):,} reviewed restorations), "
        f"{len(unresolved_existence):,} without an explicit disposition "
        f"({len(unresolved_live_existence):,} live, "
        f"{len(unresolved_existence-unresolved_live_existence):,} not shipped); "
        f"{len(relationships.relationships):,} valid saved relationships"
    )
    if issues:
        print("Effective Tag vocabulary audit failed: " + " ".join(issues[:5]))
        return 1
    print("Effective Tag vocabulary audit is current: " + summary + ".")
    if options.merge_report:
        for index, (cohort_id, pair, reason) in enumerate(merge_rows, 1):
            resolution = resolution_by_pair.get(tuple(sorted(pair)), {})
            identities = []
            for name in pair:
                record = live.get(name) or historical_by_name[name]
                aliases = ", ".join(str(value) for value in record.get("aliases", ()))
                state = (
                    "live" if name in live
                    else "retired" if name in retirement_names
                    else "merged donor"
                )
                identities.append(
                    f"{name} [{record.get('id')} | {record.get('category')} | "
                    f"{state} | aliases: {aliases or 'none'}]"
                )
            print(
                f"{index:03d}. {' <> '.join(identities)}\n"
                f"     cohort: {cohort_id}\n"
                f"     candidate reason: {reason}\n"
                f"     disposition: {resolution.get('decision', 'pending')}"
                + (
                    f" -> {resolution.get('canonical')}"
                    if resolution.get("canonical")
                    else ""
                )
                + (
                    f" ({resolution.get('compatibility_tag')} remains compatibility-only)"
                    if resolution.get("compatibility_tag")
                    else ""
                )
                + f"\n     resolution reason: {resolution.get('reason', 'not reviewed')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
