"""ASSIST-07: report training-collection readiness without writing anything.

The five readiness dimensions are organized from the real
``core.training_dataset_analysis`` assessment of the exact saved members. This
layer adds representative identity-bound evidence, explicit uncertainty and
concrete membership-edit suggestions, plus an explicit route back to the
ASSIST-06 curation surface. Reviews, listings, revisits and reopening are
strictly read-only.
"""
from __future__ import annotations

import json
from pathlib import Path

from assist05 import fixture as assist_fixture
from core.training_candidate_selection import TrainingCandidate, TrainingImageEvidence
from core.training_dataset_analysis import analyze_training_candidates

from . import fixture

VERSIONS_ID = "organizer.train.readiness_versions"
REVIEW_ID = "organizer.train.readiness_review"
REVISE_ID = "organizer.train.readiness_revise_route"
REOPEN_ID = "organizer.train.readiness_reopen"


class Assist07Error(ValueError):
    pass


class UnknownVersion(Assist07Error):
    pass


class InvalidSource(Assist07Error):
    pass


class StaleVersion(Assist07Error):
    pass


class SessionExpired(Assist07Error):
    pass


class Cancelled(Assist07Error):
    pass


GUARANTEES = {
    "zero_writes": True,
    "no_pixel_inspection": True,
    "no_model_or_adapter_read": True,
    "no_install": True,
    "no_training_job": True,
    "no_generate_draft": True,
    "exact_collection_identity_bound": True,
    "membership_edits_are_a_separate_route": True,
    "no_quality_score_claim": True,
}

DIMENSIONS = ("subject", "captions", "coverage", "variation", "split_leakage")

_FINDING_DIMENSIONS = {
    "literal_goal_coverage_distribution": ("subject", "coverage"),
    "filename_leakage_distribution": ("subject",),
    "caption_projection_diversity": ("captions", "variation"),
    "repeated_caption_projection": ("captions", "variation"),
    "split_role_distribution": ("coverage",),
    "byte_identical_split_groups": ("split_leakage", "variation"),
    "source_video_split_groups": ("split_leakage",),
    "independent_split_groups_limited": ("split_leakage",),
    "split_group_override": ("split_leakage",),
    "technical_distribution": ("variation", "coverage"),
}

_STOPWORDS = frozenset({
    "include", "exclude", "and", "the", "a", "an", "across", "between",
    "versus", "balance", "low", "resolution", "captures", "stated", "goal",
})


def _load(root: Path, name: str) -> dict:
    return json.loads((Path(root).resolve() / name).read_bytes().decode("utf-8"))


def _scope(root: Path) -> dict:
    return assist_fixture.load_scope(root)


def _live(root: Path) -> dict:
    return _load(root, "readiness_collections.json")


def _check_session(root: Path) -> dict:
    scope = _scope(root)
    if assist_fixture.session_expired(scope):
        raise SessionExpired("The selected approval session has expired. Re-select and re-review. Nothing was written.")
    if scope.get("cancelled"):
        raise Cancelled("The user cancelled this review. Nothing was written.")
    return scope


def _check_source(root: Path) -> None:
    """Bind the review to the exact saved source file recorded at build time."""
    manifest = _load(root, "manifest.json")
    recorded = manifest.get("collections_sha256")
    current = fixture.source_digests(root)["readiness_collections.json"]
    if recorded != current:
        raise InvalidSource("The saved collection source changed after review. Nothing was written.")


def _version(root: Path, version_id: str | None) -> dict:
    _check_source(root)
    if not version_id:
        raise UnknownVersion("Select one saved synthetic collection version explicitly. Nothing was read or written.")
    version = next((item for item in _live(root)["versions"]
                    if item["version_id"] == version_id), None)
    if version is None:
        raise UnknownVersion("No saved synthetic collection version with that id. Nothing was read or written.")
    body = {key: value for key, value in version.items() if key != "plan_fingerprint"}
    if fixture._digest(body) != version["plan_fingerprint"]:
        raise InvalidSource("The saved version no longer matches its plan fingerprint. Nothing was written.")
    if version["status"] != "reviewed-current":
        raise StaleVersion("That collection version is not the reviewed current version.")
    return version


def _summary(version: dict) -> dict:
    return {
        "version_id": version["version_id"],
        "collection": dict(version["collection"]),
        "source_version": version["source_version"],
        "status": version["status"],
        "member_kind": version["member_kind"],
        "goal": dict(version["goal"]),
        "member_count": len(version["members"]),
        "frozen_selection": list(version["selection_scope"]["frozen_selection"]),
        "plan_fingerprint": version["plan_fingerprint"],
    }


def versions(root: Path) -> dict:
    """List the saved synthetic collection versions and their goals (read-only)."""
    _check_session(root)
    export = _live(root)
    return {
        "tool": VERSIONS_ID,
        "schema_version": 1,
        "state": "ready",
        "write_count": 0,
        "source_digests": fixture.source_digests(root),
        "version_ids": [item["version_id"] for item in export["versions"]],
        "versions": [_summary(item) for item in export["versions"]],
        "guarantees": GUARANTEES,
    }


def _candidate(member: dict) -> TrainingCandidate:
    raw = member["source_sha256"].split(":", 1)[-1]
    evidence = TrainingImageEvidence(
        size=len(raw), mtime_ns=0, sha256=raw, format="synthetic", mode="RGB",
        width=int(member["width"]), height=int(member["height"]), frame_count=1,
        exif_orientation=1, has_alpha=False, has_color_profile=False,
    )
    return TrainingCandidate(
        image=Path(member["stable_id"]),
        stable_id=member["stable_id"],
        source_identity={"identity": member["identity"], "source_sha256": member["source_sha256"]},
        evidence=evidence,
        decision="include",
        role=member["role"],
        decision_reason="source-synthetic frozen membership",
        caption=member["caption"],
        caption_sha256=member["caption_sha256"],
        exact_duplicate_group=member["exact_duplicate_group"],
    )


def _goal_words(text: str) -> set[str]:
    words = set()
    current = []
    for char in text.lower():
        if char.isalpha() or char.isdigit():
            current.append(char)
        else:
            if current:
                words.add("".join(current))
                current = []
    if current:
        words.add("".join(current))
    return words - _STOPWORDS


def _representative(version: dict, goal_words: set[str]) -> tuple[list[dict], int, list[dict]]:
    evidence, covered, gaps = [], 0, []
    for member in version["members"]:
        caption_words = _goal_words(member["caption"])
        matched = sorted(caption_words & goal_words)
        if matched:
            covered += 1
        else:
            gaps.append(member["stable_id"])
        evidence.append({
            "stable_id": member["stable_id"],
            "identity_sha256": member["source_sha256"],
            "caption_sha256": member["caption_sha256"],
            "caption": member["caption"],
            "role": member["role"],
            "goal_terms_in_caption": matched,
            "exact_duplicate_group": member["exact_duplicate_group"] or None,
        })
    return evidence, covered, gaps


def _blank_dimension() -> dict:
    return {"status": "observed", "summary": "", "evidence": [], "finding_codes": []}


def _finding_dict(item, dimensions: dict) -> dict:
    codes = [item.code]
    base = item.code.rsplit(".", 1)[0]
    if base not in codes:
        codes.append(base)
    return {
        "code": item.code,
        "category": item.category,
        "level": item.level,
        "summary": item.summary,
        "reason": item.reason,
        "affected_count": item.affected_count,
        "denominator": item.denominator,
        "stable_ids": list(item.stable_ids),
        "evidence": list(item.evidence),
        "suggested_edit": item.direct_fix,
        "dimensions": sorted({dim for code in codes for dim in _FINDING_DIMENSIONS.get(code, ())}),
    }


def _revise_route(version: dict) -> dict:
    return {
        "component_id": fixture.REVISION_COMPONENT,
        "action": fixture.REVISION_ACTION,
        "reason": "MembershipRevisionRequired",
        "version_id": version["version_id"],
        "note": "Review is zero-write. Revise membership through the ASSIST-06 "
                "curation surface, then re-review the newly saved version.",
    }


def review(root: Path, version_id: str | None) -> dict:
    """Report readiness for one exact saved version; write nothing."""
    scope = _check_session(root)
    version = _version(root, version_id)
    candidates = tuple(_candidate(member) for member in version["members"])
    goal_words = _goal_words(version["goal"]["text"])
    analysis = analyze_training_candidates(
        candidates,
        goal=version["goal"],
        scope_fingerprint=fixture.source_fingerprint(root),
        profile_provenance={
            "source_synthetic": True, "fixture": fixture.FIXTURE_ID,
            "software_version": fixture.TRAIN_VERSION,
        },
    )
    representative, covered, gaps = _representative(version, goal_words)
    findings = [_finding_dict(item, {}) for item in analysis.findings]
    dimensions = {name: _blank_dimension() for name in DIMENSIONS}
    for item in findings:
        for name in item["dimensions"]:
            dimensions[name]["finding_codes"].append(item["code"])

    total = len(version["members"])
    dimensions["subject"].update({
        "summary": f"{covered} of {total} captions carry a literal term from the stated goal.",
        "evidence": [{"stable_id": value, "reason": "no literal goal term in caption"} for value in gaps],
        "status": "caution" if gaps else "observed",
    })
    dimensions["captions"].update({
        "summary": "Exact caption projection and term co-occurrence are measured; no quality score is inferred.",
        "evidence": [{"stable_id": e["stable_id"], "caption_sha256": e["caption_sha256"]}
                     for e in representative],
    })
    dimensions["coverage"].update({
        "summary": "Role distribution is compared with the 80/10/10 training/validation/holdout target.",
        "evidence": [f"role={role}" for role in sorted(_role_counts(version).items())],
    })
    dimensions["variation"].update({
        "summary": "Aspect and shorter-edge buckets are bounded distribution evidence, not visual-diversity scores.",
        "evidence": next((item["evidence"] for item in findings
                          if item["code"] == "technical_distribution"), []),
    })
    dimensions["split_leakage"].update({
        "summary": "Byte-identical and same-source groups spanning roles are reported as possible leakage.",
        "evidence": [e for e in representative if e["exact_duplicate_group"]],
    })

    suggested = []
    for item in findings:
        if item["suggested_edit"] and item["stable_ids"]:
            suggested.append({
                "finding_code": item["code"],
                "edit": item["suggested_edit"],
                "target_stable_ids": item["stable_ids"],
                "route": _revise_route(version),
            })
    if gaps and not any(item["finding_code"] == "literal_goal_coverage_distribution" for item in suggested):
        suggested.append({
            "finding_code": "literal_goal_coverage_distribution",
            "edit": "Re-caption or replace members whose captions have no literal goal term.",
            "target_stable_ids": gaps,
            "route": _revise_route(version),
        })

    needs_revision = any(item["level"] == "caution" for item in findings) or bool(gaps)
    return {
        "tool": REVIEW_ID,
        "schema_version": 1,
        "state": "revise" if needs_revision else "ready",
        "write_count": 0,
        "collection": _summary(version),
        "scope": {key: scope[key] for key in assist_fixture.SCOPE_KEYS},
        "dimensions": dimensions,
        "findings": findings,
        "representative_evidence": representative,
        "uncertainty": {
            "level": "caution" if needs_revision else "observed",
            "limitations": list(analysis.limitations),
            "note": "Source-synthetic identities, captions and dimensions; "
                    "no quality score, pixels, visual diversity or causal correlation were measured.",
        },
        "suggested_edits": suggested,
        "revise_route": _revise_route(version),
        "split_rule": analysis.to_dict()["split_rule"],
        "source_digests": fixture.source_digests(root),
        "assessment_provenance": {
            "service": "core.training_dataset_analysis.analyze_training_candidates",
            "source_synthetic": True,
            "pixels_inspected": False,
            "model_read": False,
        },
        "guarantees": GUARANTEES,
    }


def _role_counts(version: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for member in version["members"]:
        counts[member["role"]] = counts.get(member["role"], 0) + 1
    return counts


def revise_route(root: Path, version_id: str | None) -> dict:
    """Return the explicit membership-revision route; write nothing."""
    version = _version(root, version_id)
    return {
        "tool": REVISE_ID,
        "schema_version": 1,
        "state": "route",
        "write_count": 0,
        "route": _revise_route(version),
        "collection": _summary(version),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }


def reopen(root: Path) -> dict:
    """Read back the review store fresh to prove no review wrote anything."""
    _check_session(root)
    return {
        "tool": REOPEN_ID,
        "schema_version": 1,
        "state": "ready",
        "write_count": 0,
        "store": _load(root, "readiness_store.json"),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }
