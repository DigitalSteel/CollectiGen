"""Curate a named collection from a bounded natural-language goal.

Every listing, evidence read and preview is strictly read-only. Only
``apply_approved`` writes, through ``assist05.store.RecordStore.apply``, and it
re-checks the source-library version and the named collection version against
the reviewed proposal immediately before the commit.

Missing evidence produces an ``uncertain`` screen, never an exclusion. Pixel
inspection is always off. Unrelated and manually retained members survive every
membership diff.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from assist05 import fixture as assist_fixture
from assist05.proposals import _binding, _check_scope
from assist05.store import RecordStore

from . import fixture

MAX_PAGE = 50


class Assist06Error(ValueError):
    pass


class InvalidGoal(Assist06Error):
    pass


class InvalidCriteria(Assist06Error):
    pass


class InvalidPage(Assist06Error):
    pass


class UnknownCandidate(Assist06Error):
    pass


class UnknownCollection(Assist06Error):
    pass


class LocalOnlyNotRead(Assist06Error):
    pass


class StaleVersion(Assist06Error):
    pass


class ForbiddenMembershipTarget(Assist06Error):
    pass


# Only the membership field of an existing named collection may be written.
MEMBERSHIP_FIELD = "members"
FORBIDDEN_FIELDS = frozenset({
    "id", "record_kind", "collection_name", "library_role", "library_id",
    "cohort_id", "destination_id", "collection_version", "source_version",
    "manually_retained", "tags", "description", "provenance",
    "permitted_metadata", "conflicting_evidence", "coverage_tags",
    "outcome_learning",
})

GUARANTEES = {
    "no_pixel_inspection": True,
    "missing_evidence_is_not_a_negative_match": True,
    "only_authorized_library_read": True,
    "bounded_candidate_ids": True,
    "unrelated_members_preserved": True,
    "manually_retained_members_preserved": True,
    "duplicates_coverage_gaps_conflicts_flagged": True,
    "source_and_collection_versions_rechecked_at_apply": True,
    "no_exact_replay_claim": True,
}


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def _library(root: Path) -> dict:
    return json.loads((Path(root).resolve() / "library.json").read_bytes().decode("utf-8"))


def _library_sha(library: dict) -> str:
    return assist_fixture.sha256(canonical(library))


def _collection(records: list[dict], collection_id: str) -> dict:
    record = next((r for r in records
                   if r.get("record_kind") == "named_collection" and r["id"] == collection_id), None)
    if record is None:
        raise UnknownCollection("No named collection with that id. Nothing was read or written.")
    return record


def _stem(word: str) -> str:
    """Normalize simple plurals so a goal phrase matches its field evidence."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> frozenset[str]:
    """Lowercase normalized word terms; hyphenated words expose their parts."""
    words = re.findall(r"[a-z][a-z0-9-]*", str(text).lower())
    out: set[str] = set()
    for word in words:
        if word in fixture.STOPWORDS or len(word) < 2:
            continue
        out.add(_stem(word))
        if "-" in word:
            out.update(_stem(part) for part in word.split("-")
                       if len(part) >= 2 and part not in fixture.STOPWORDS)
    return frozenset(out)


CLAUSE_MARKERS = {
    "include": "inclusion", "prefer": "inclusion",
    "exclude": "exclusion", "avoid": "exclusion",
    "balance": "diversity", "keep": "diversity",
}
KIND_PREFIX = {"inclusion": "inc", "exclusion": "exc", "diversity": "div"}


def _criteria_from_goal(text: str) -> list[dict]:
    if not isinstance(text, str) or not text.strip():
        raise InvalidGoal("A non-empty natural-language goal is required.")
    criteria: list[dict] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        match = re.match(r"(?i)^(include|exclude|balance|prefer|avoid|keep)\b[\s:,-]*(.+)$",
                         sentence.strip())
        if match is None:
            continue
        kind = CLAUSE_MARKERS[match.group(1).lower()]
        body = match.group(2).strip().rstrip(".")
        for phrase in re.split(r"\s+and\s+|\s*,\s*|\s*;\s*", body, flags=re.IGNORECASE):
            phrase = phrase.strip()
            terms = sorted(_tokens(phrase))
            if not phrase or not terms:
                continue
            index = sum(1 for c in criteria if c["kind"] == kind) + 1
            criteria.append({
                "criterion_id": f"{KIND_PREFIX[kind]}-{index}",
                "kind": kind,
                "phrase": phrase,
                "terms": terms,
                "source": "natural_language_goal",
            })
    if not any(c["kind"] == "inclusion" for c in criteria):
        raise InvalidGoal("The goal restates no inclusion criteria; nothing was read or written.")
    return criteria


def restate(root: Path, goal_text: str | None = None, scope: dict | None = None) -> dict:
    """Restate inclusion, exclusion and optional diversity/balance criteria."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    _check_scope(store.load(), scope)
    text = goal_text if goal_text is not None else json.loads(
        (Path(root).resolve() / "goal.json").read_bytes().decode("utf-8"))["text"]
    criteria = _criteria_from_goal(text)
    result = {
        "schema_version": 1,
        "tool": "organizer.collection.curate_restate",
        "source_synthetic": True,
        "goal_text": text,
        "goal_sha256": assist_fixture.sha256(canonical(text)),
        "criteria_id": assist_fixture.sha256(canonical({"text": text, "criteria": criteria})),
        "criteria": criteria,
        "inclusion": [c["criterion_id"] for c in criteria if c["kind"] == "inclusion"],
        "exclusion": [c["criterion_id"] for c in criteria if c["kind"] == "exclusion"],
        "diversity_balance": [c["criterion_id"] for c in criteria if c["kind"] == "diversity"],
        "optional_dimensions": [c["criterion_id"] for c in criteria if c["kind"] == "diversity"],
        "guarantees": dict(GUARANTEES),
        "scope": _binding(scope),
        "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Criteria restatement changed the store.")
    return result


def load_criteria(value: object) -> dict:
    """Validate a restated criteria document supplied by a caller."""
    if not isinstance(value, dict) or value.get("schema_version") != 1 \
            or not isinstance(value.get("criteria"), list) \
            or not isinstance(value.get("criteria_id"), str):
        raise InvalidCriteria("A restated criteria document with a criteria id is required.")
    for item in value["criteria"]:
        if not isinstance(item, dict) or item.get("kind") not in \
                {"inclusion", "exclusion", "diversity"} \
                or not isinstance(item.get("criterion_id"), str) \
                or not isinstance(item.get("terms"), list) \
                or not all(isinstance(t, str) for t in item["terms"]):
            raise InvalidCriteria("Malformed criterion in the restated document.")
    return value


def _searchable(candidate: dict) -> frozenset[str]:
    parts: list[str] = list(candidate.get("tags") or [])
    parts.append(str(candidate.get("description") or ""))
    parts.extend(str(v) for v in (candidate.get("provenance") or {}).values())
    parts.extend(str(v) for v in (candidate.get("permitted_metadata") or {}).values())
    parts.extend(str(v) for v in (candidate.get("coverage_tags") or []))
    return _tokens(" ".join(parts))


def _alignment(criterion: dict, candidate: dict) -> dict:
    available = _searchable(candidate)
    terms = list(criterion["terms"])
    matched = [t for t in terms if t in available]
    missing_terms = [t for t in terms if t not in available]
    fields = candidate.get("missing_evidence") or []
    missing_fields = [f for f in fields if f in
                      {"tags", "description", "provenance", "permitted_metadata"}]
    if len(matched) == len(terms):
        state = "matched"
    elif matched:
        state = "partial"
    elif missing_fields:
        state = "uncertain_missing_evidence"
    else:
        state = "no_evidence"
    return {
        "criterion_id": criterion["criterion_id"],
        "kind": criterion["kind"],
        "phrase": criterion["phrase"],
        "state": state,
        "fields_consulted": ["tags", "description", "provenance", "permitted_metadata"],
        "matched_terms": matched,
        "unmatched_terms": missing_terms,
        "missing_evidence": missing_fields,
        "pixels_inspected": False,
    }


def _screen(criteria: dict, candidate: dict, sha_counts: Counter) -> dict:
    alignments = [_alignment(c, candidate) for c in criteria["criteria"]]
    included = [a for a in alignments if a["kind"] == "inclusion"]
    # An exclusion clause hits on any stated term; low-resolution duplicates
    # need not restate every word of the phrase to be flagged.
    excluded = [a for a in alignments if a["kind"] == "exclusion"
                and a["state"] in {"matched", "partial"}]
    uncertain = [a["criterion_id"] for a in included
                 if a["state"] in {"partial", "uncertain_missing_evidence"}]
    matched_in = [a["criterion_id"] for a in included if a["state"] == "matched"]
    duplicate = bool(candidate.get("duplicate_of")) or \
        sha_counts[candidate["image_sha256"]] > 1
    if excluded or duplicate:
        position = "excluded"
    elif matched_in:
        # Inclusion criteria are alternative themes, not conjunctive gates.
        position = "include"
    elif uncertain:
        position = "uncertain"
    else:
        # Absence of evidence is not evidence of a negative match.
        position = "no_fit_evidence"
    return {
        "position": position,
        "alignment": position,
        "inclusion_matches": matched_in,
        "inclusion_uncertain": uncertain,
        "excluded_by": [a["criterion_id"] for a in excluded],
        "duplicate": duplicate,
        "duplicate_of": candidate.get("duplicate_of"),
        "conflicting_evidence": list(candidate.get("conflicting_evidence") or []),
        "coverage_tags": list(candidate.get("coverage_tags") or []),
        "missing_evidence": list(candidate.get("missing_evidence") or []),
        "alignments": alignments,
    }


def _in_scope(candidates: list[dict], scope: dict) -> list[dict]:
    library_role_keys = ("library_id", "cohort_id", "destination_id")
    wrong = [c["id"] for c in candidates
             if c.get("library_role") in fixture.ELIGIBLE_ROLES
             and any(c.get(k) != scope.get(k) for k in library_role_keys)]
    if wrong:
        from assist05.store import ScopeMismatch
        raise ScopeMismatch("Library candidates do not bind the selected scope: "
                            + ", ".join(sorted(wrong)))
    return [c for c in candidates if c.get("library_role") in fixture.ELIGIBLE_ROLES]


def _public_candidate(candidate: dict) -> dict:
    return {
        "id": candidate["id"],
        "stable_id": candidate["stable_id"],
        "library_role": candidate["library_role"],
        "image_sha256": candidate["image_sha256"],
        "tags": list(candidate.get("tags") or []),
        "description": candidate.get("description") or "",
        "provenance": dict(candidate.get("provenance") or {}),
        "permitted_metadata": dict(candidate.get("permitted_metadata") or {}),
        "source_version": candidate["source_version"],
    }


def page(root: Path, criteria: dict, offset: int = 0, limit: int = 10,
         scope: dict | None = None) -> dict:
    """Return one bounded page of authorized candidate IDs and their evidence."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    _check_scope(store.load(), scope)
    library = _library(root)
    candidates = library["candidates"]
    _check_scope(candidates, scope)
    eligible = _in_scope(candidates, scope)
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0 \
            or not isinstance(limit, int) or isinstance(limit, bool) \
            or limit < 1 or limit > MAX_PAGE:
        raise InvalidPage(f"offset must be >= 0 and limit between 1 and {MAX_PAGE}.")
    sha_counts = Counter(c["image_sha256"] for c in candidates)
    screened = [(c, _screen(criteria, c, sha_counts))
                for c in sorted(eligible, key=lambda item: item["id"])]
    total = len(screened)
    window = screened[offset:offset + limit]
    result = {
        "schema_version": 1,
        "tool": "organizer.collection.curate_page",
        "source_synthetic": True,
        "criteria_id": criteria["criteria_id"],
        "source_version": library["source_version"],
        "library_sha256": _library_sha(library),
        "total_in_scope": total,
        "offset": offset,
        "limit": limit,
        "next_offset": offset + limit if offset + limit < total else None,
        "candidates": [{"candidate": _public_candidate(c), "screen": s}
                       for c, s in window],
        "scope_excluded": [
            {"id": c["id"], "reason": "Local Only or unclassified library is outside ordinary agent scope."}
            for c in candidates if c.get("library_role") in fixture.EXCLUDED_ROLES
        ],
        "guarantees": dict(GUARANTEES),
        "scope": _binding(scope),
        "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Candidate paging changed the store.")
    return result


def explain(root: Path, criteria: dict, candidate_id: str,
            scope: dict | None = None) -> dict:
    """Explain one inclusion, exclusion or uncertain match from field evidence."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    _check_scope(store.load(), scope)
    library = _library(root)
    candidates = library["candidates"]
    _check_scope(candidates, scope)
    candidate = next((c for c in candidates if c["id"] == candidate_id), None)
    if candidate is None:
        raise UnknownCandidate("No such synthetic candidate id. Nothing was read or written.")
    if candidate.get("library_role") in fixture.EXCLUDED_ROLES:
        raise LocalOnlyNotRead("That candidate is in a Local Only or unclassified library. "
                               "It was not read and nothing was written.")
    screen = _screen(criteria, candidate, Counter(c["image_sha256"] for c in candidates))
    result = {
        "schema_version": 1,
        "tool": "organizer.collection.curate_explain",
        "source_synthetic": True,
        "criteria_id": criteria["criteria_id"],
        "candidate": _public_candidate(candidate),
        "screen": screen,
        "explanation": {
            "position": screen["position"],
            "basis": [{"criterion_id": a["criterion_id"], "state": a["state"],
                       "matched_terms": a["matched_terms"],
                       "unmatched_terms": a["unmatched_terms"],
                       "missing_evidence": a["missing_evidence"]}
                      for a in screen["alignments"]],
            "missing_evidence_is_not_a_negative_match": True,
            "duplicate_flag": screen["duplicate"],
            "conflict_flag": bool(screen["conflicting_evidence"]),
            "coverage_tags": screen["coverage_tags"],
        },
        "guarantees": dict(GUARANTEES),
        "scope": _binding(scope),
        "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Match explanation changed the store.")
    return result


def _coverage_gaps(diversity: list[dict], final_candidates: list[dict]) -> tuple[list[dict], list[dict]]:
    covered: set[str] = set()
    counts: Counter = Counter()
    for candidate in final_candidates:
        for tag in candidate.get("coverage_tags") or []:
            for part in str(tag).split(":"):
                covered.add(part)
                counts[part] += 1
    gaps = []
    total = max(len(final_candidates), 1)
    for criterion in diversity:
        for term in criterion["terms"]:
            singular = term[:-1] if term.endswith("s") and len(term) > 3 else term
            if term not in covered and singular not in covered:
                gaps.append({"criterion_id": criterion["criterion_id"], "term": term,
                             "reason": "No selected member carries this diversity dimension."})
    imbalance = []
    if final_candidates:
        for tag, count in counts.most_common(1):
            if count / total > 0.6:
                imbalance.append({"tag": tag, "count": count, "share": round(count / total, 3),
                                  "reason": "Selected membership is imbalanced on this dimension."})
    return gaps, imbalance


def preview(root: Path, criteria: dict, collection_id: str,
            scope: dict | None = None) -> dict:
    """Preview the membership diff for a new or named collection. Read-only."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    loaded = store.load()
    _check_scope(loaded, scope)
    collection = _collection(loaded, collection_id)
    library = _library(root)
    candidates = library["candidates"]
    _check_scope(candidates, scope)
    eligible = _in_scope(candidates, scope)
    by_id = {c["id"]: c for c in candidates}
    sha_counts = Counter(c["image_sha256"] for c in candidates)
    screened = {c["id"]: _screen(criteria, c, sha_counts) for c in eligible}

    requested = [i for i in sorted(screened) if screened[i]["position"] == "include"]
    uncertain = [i for i in sorted(screened) if screened[i]["position"] == "uncertain"]
    excluded = [i for i in sorted(screened) if screened[i]["position"] == "excluded"]
    duplicates = [i for i in sorted(screened) if screened[i]["duplicate"]]
    conflicts = [i for i in sorted(screened) if screened[i]["conflicting_evidence"]]

    current = list(collection["members"])
    retained = list(collection.get("manually_retained") or [])
    preserved = []
    for member in current:
        if member in retained:
            preserved.append({"id": member, "reason": "manually retained member"})
        elif member not in by_id:
            preserved.append({"id": member, "reason": "unrelated member outside this library"})
        elif by_id[member].get("library_role") in fixture.EXCLUDED_ROLES:
            preserved.append({"id": member, "reason": "out-of-scope member not read"})

    removals = [i for i in current if i not in retained and i in screened
                and (screened[i]["position"] == "excluded" or screened[i]["duplicate"])]
    additions = [i for i in requested if i not in current]
    final = [i for i in current if i not in removals] + additions

    diversity = [c for c in criteria["criteria"] if c["kind"] == "diversity"]
    gaps, imbalance = _coverage_gaps(diversity, [by_id[i] for i in final if i in by_id])

    changes = [] if final == current else [{
        "record_id": collection["id"], "field": MEMBERSHIP_FIELD,
        "old": current, "new": final,
    }]
    _guard_diff(changes)
    binding = _binding(scope)
    versions = {
        "source_version": library["source_version"],
        "library_sha256": _library_sha(library),
        "collection_version": collection["collection_version"],
        "collection_source_version": collection["source_version"],
        "collection_id": collection["id"],
    }
    approval_token = assist_fixture.sha256(canonical({
        "changes": changes, "scope": binding, "versions": versions,
        "criteria_id": criteria["criteria_id"],
    }))
    result = {
        "schema_version": 1,
        "tool": "organizer.collection.curate_preview",
        "source_synthetic": True,
        "collection_id": collection["id"],
        "collection_name": collection["collection_name"],
        "criteria_id": criteria["criteria_id"],
        "current_members": current,
        "requested_inclusions": requested,
        "uncertain_matches": uncertain,
        "excluded_matches": excluded,
        "duplicate_flags": duplicates,
        "conflict_flags": conflicts,
        "preserved_members": preserved,
        "added": additions,
        "removed": removals,
        "final_members": final,
        "coverage_gaps": gaps,
        "imbalance_flags": imbalance,
        "guarantees": dict(GUARANTEES),
        "approved_diff": changes,
        "approval_token": approval_token,
        "expected_versions": versions,
        "expected_fingerprints": store.fingerprints(),
        "store_digest_before": before,
        "scope": binding,
        "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Membership preview changed the store.")
    return result


def _guard_diff(changes: list[dict]) -> None:
    for change in changes:
        if change.get("field") != MEMBERSHIP_FIELD or change.get("field") in FORBIDDEN_FIELDS:
            raise ForbiddenMembershipTarget(
                "A curation diff may only write the members field of a named collection. "
                "Nothing was written.")
        if not isinstance(change.get("record_id"), str) \
                or not isinstance(change.get("new"), list) \
                or not all(isinstance(i, str) for i in change["new"]):
            raise ForbiddenMembershipTarget("Malformed membership diff. Nothing was written.")


def apply_approved(root: Path, proposal: dict, approval: str,
                   scope: dict | None = None) -> dict:
    """Re-check source and collection versions, then apply the exact diff."""
    changes = proposal.get("approved_diff")
    if not isinstance(changes, list):
        raise InvalidCriteria("The reviewed proposal has no approved diff.")
    _guard_diff(changes)
    store = RecordStore(root)
    scope = scope or assist_fixture.load_scope(root)
    binding = _binding(scope)
    if any(proposal.get("scope", {}).get(k) != v for k, v in binding.items()):
        from assist05.store import ScopeMismatch
        raise ScopeMismatch("Selected scope changed after review. Nothing was written.")

    library = _library(root)
    expected = proposal.get("expected_versions") or {}
    if library["source_version"] != expected.get("source_version") \
            or _library_sha(library) != expected.get("library_sha256"):
        raise StaleVersion("The authorized source library version changed after review. "
                           "Re-review from a fresh candidate page. Nothing was written.")
    collection = _collection(store.load(), expected.get("collection_id", ""))
    if collection["collection_version"] != expected.get("collection_version") \
            or collection["source_version"] != expected.get("collection_source_version"):
        raise StaleVersion("The named collection version changed after review. "
                           "Reopen, re-review and re-approve. Nothing was written.")

    applied = store.apply(changes, approval, proposal["approval_token"],
                          proposal["expected_fingerprints"], proposal["scope"])
    return {
        "tool": "organizer.collection.curate_apply_approved",
        "result": applied,
        "version_recheck": {
            "source_version": library["source_version"],
            "library_sha256": _library_sha(library),
            "collection_version": collection["collection_version"],
            "verified_before_commit": True,
        },
    }


def reopen(root: Path) -> dict:
    """Read the canonical collection store fresh from disk."""
    store = RecordStore(root)
    return {"tool": "organizer.collection.curate_reopen", **store.reopen()}
