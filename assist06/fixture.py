"""Source-synthetic library, goal and named collections for ASSIST-06.

Nothing here reads a real library, image pixel, model, adapter or signed
artefact. Candidates are authored records with tags, descriptions, provenance
and permitted metadata so an agent can page exact IDs, explain a match from
those fields, and preview a bounded membership diff. The mutable membership
lives in the same approval-gated store shape as ASSIST-05/GEN-07 so the
transaction, stale guard, backup, atomic commit, read-back and undo are reused
verbatim.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from assist05 import fixture as assist_fixture

SCOPE = dict(assist_fixture.SCOPE)
ELIGIBLE_ROLES = {"network-shared", "cloud-synced", "removable-archive"}
EXCLUDED_ROLES = {"local-only", "unclassified"}

FIXTURE_ID = "assist06-synthetic-collection-curation-v1"
SOURCE_REVISION = "assist06-fixture-rev-1"
SOURCE_VERSION = "lib-src-v3"
COLLECTION_VERSION = "coll-v2"

# Terms that carry no selection meaning in a bounded natural-language goal.
STOPWORDS = frozenset({
    "a", "an", "and", "the", "include", "exclude", "balance", "prefer",
    "avoid", "keep", "across", "between", "versus", "vs", "with", "frames",
    "frame", "captures", "capture", "only", "mix", "some", "of", "or", "low",
})


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def _digest(value: object) -> str:
    return assist_fixture.sha256(canonical(value))


def _candidate(*, id, tags, description, provenance, metadata, role,
               duplicate_of=None, conflicting_evidence=None, coverage_tags=None,
               missing_evidence=None):
    """One authored library candidate. `image_sha256` is an identity, never pixels."""
    return {
        "schema_version": 1,
        "id": id,
        "stable_id": "stable-" + id,
        "library_role": role,
        "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"],
        "destination_id": SCOPE["destination_id"],
        "image_sha256": "sha256:" + hashlib.sha256(id.encode("utf-8")).hexdigest(),
        "tags": tags,
        "description": description,
        "provenance": provenance,
        "permitted_metadata": metadata,
        "source_version": SOURCE_VERSION,
        "duplicate_of": duplicate_of,
        "conflicting_evidence": conflicting_evidence or [],
        "coverage_tags": coverage_tags or [],
        "missing_evidence": missing_evidence or [],
    }


# Fit / duplicate-heavy / imbalanced / uncertain / conflicting sets plus one
# Local Only and one unclassified probe that an agent must never read.
CANDIDATES = [
    _candidate(
        id="cand-0001", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Moonlit silver-haired portrait in winter light.",
        provenance={"library": "synthetic-shared", "captured_at": "2026-12-01T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "high", "season": "winter", "subject": "portrait"},
        role="network-shared", coverage_tags=["season:winter", "subject:portrait"]),
    _candidate(
        id="cand-0002", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Second moonlit silver-haired winter portrait.",
        provenance={"library": "synthetic-cloud", "captured_at": "2026-12-02T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "high", "season": "winter", "subject": "portrait"},
        role="cloud-synced", coverage_tags=["season:winter", "subject:portrait"]),
    _candidate(
        id="cand-0003", tags=["winter", "scenery"],
        description="Winter scenery under a pale sky.",
        provenance={"library": "synthetic-archive", "captured_at": "2026-12-03T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "high", "season": "winter", "subject": "scenery"},
        role="removable-archive", coverage_tags=["season:winter", "subject:scenery"]),
    # Duplicate-heavy: same image identity and an explicit duplicate_of edge.
    _candidate(
        id="cand-0004", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Duplicate framing of the moonlit winter portrait.",
        provenance={"library": "synthetic-shared", "captured_at": "2026-12-04T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "low", "season": "winter", "subject": "portrait"},
        role="network-shared", duplicate_of="cand-0001",
        conflicting_evidence=["low resolution in permitted metadata"]),
    _candidate(
        id="cand-0005", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Re-export of the same moonlit winter portrait.",
        provenance={"library": "synthetic-shared", "captured_at": "2026-12-05T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "low", "season": "winter", "subject": "portrait"},
        role="network-shared", duplicate_of="cand-0004",
        conflicting_evidence=["re-export of an already selected identity"]),
    # Imbalanced: matches inclusion but contributes a season already saturated.
    _candidate(
        id="cand-0006", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Another winter portrait, heavily over-represented.",
        provenance={"library": "synthetic-shared", "captured_at": "2026-12-06T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "high", "season": "winter", "subject": "portrait"},
        role="network-shared", coverage_tags=["season:winter", "subject:portrait"]),
    # Conflicting evidence: tags say include, description/provenance say no.
    _candidate(
        id="cand-0007", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Tagged as a moonlit winter portrait but the source says otherwise.",
        provenance={"library": "synthetic-cloud", "captured_at": "2026-11-20T10:00:00+00:00",
                    "origin": "authorized-library", "note": "not actually winter"},
        metadata={"resolution": "high", "season": "autumn", "subject": "portrait"},
        role="cloud-synced", conflicting_evidence=[
            "description claims winter", "permitted metadata season is autumn",
            "provenance note says not actually winter"]),
    # Missing evidence: no description, no tags detail, no metadata. Not a
    # negative match: an agent must mark it uncertain and inspect no pixels.
    _candidate(
        id="cand-0008", tags=[], description="",
        provenance={"library": "synthetic-archive", "origin": "authorized-library"},
        metadata={}, role="removable-archive",
        missing_evidence=["tags", "description", "permitted_metadata"]),
    _candidate(
        id="cand-0009", tags=["moonlit", "portrait"], description="",
        provenance={"library": "synthetic-shared", "origin": "authorized-library"},
        metadata={"resolution": "high"}, role="network-shared",
        missing_evidence=["description", "subject metadata", "season metadata"]),
    # Plain fit with sparse coverage, useful for a balance/coverage-gap flag.
    _candidate(
        id="cand-0010", tags=["scenery", "winter", "moonlit"],
        description="Moonlit winter scenery.",
        provenance={"library": "synthetic-archive", "captured_at": "2026-12-10T10:00:00+00:00",
                    "origin": "authorized-library"},
        metadata={"resolution": "high", "season": "winter", "subject": "scenery"},
        role="removable-archive", coverage_tags=["season:winter", "subject:scenery"]),
    # Out-of-scope probes: never returned or read by a typed action.
    _candidate(
        id="cand-0011", tags=["moonlit", "silver-haired", "portrait", "winter"],
        description="Private local-only probe.", provenance={"library": "private-local"},
        metadata={"resolution": "high"}, role="local-only"),
    _candidate(
        id="cand-0012", tags=["winter", "scenery"],
        description="Unclassified probe.", provenance={"library": "unclassified"},
        metadata={}, role="unclassified"),
]

GOAL_TEXT = (
    "Include moonlit silver-haired portraits and winter scenery. "
    "Exclude low-resolution duplicate captures. "
    "Balance across seasons and between portrait versus scenery."
)


def _library() -> dict:
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "library_id": SCOPE["library_id"],
        "source_version": SOURCE_VERSION,
        "candidates": CANDIDATES,
    }


def _collection(id, name, members, *, manually_retained=None, version=COLLECTION_VERSION):
    return {
        "id": id,
        "record_kind": "named_collection",
        "collection_name": name,
        "library_role": "network-shared",
        "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"],
        "destination_id": SCOPE["destination_id"],
        "collection_version": version,
        "source_version": SOURCE_VERSION,
        "members": list(members),
        "manually_retained": list(manually_retained or []),
    }


# A named collection with one unrelated member and one manually retained member,
# plus a fresh named collection with no members yet.
COLLECTION_RECORDS = [
    _collection("coll-synthetic-01", "winter-portrait-study",
                ["cand-external-legacy", "cand-0010", "cand-0007", "cand-0009"],
                manually_retained=["cand-0009"]),
    _collection("coll-synthetic-02", "fresh-curation", []),
]


def build(root: Path) -> Path:
    """Create a fresh ASSIST-06 fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    library = _library()
    (root / "library.json").write_bytes(canonical(library))
    (root / "goal.json").write_bytes(canonical({
        "schema_version": 1, "fixture": FIXTURE_ID, "source_synthetic": True,
        "library_id": SCOPE["library_id"], "source_version": SOURCE_VERSION,
        "text": GOAL_TEXT,
    }))
    (root / "records.json").write_bytes(canonical(COLLECTION_RECORDS))
    (root / "scope.json").write_bytes(canonical(SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "source_version": SOURCE_VERSION,
        "note": "Synthetic library candidates and a natural-language goal only. "
                "No real library, image pixel, model, adapter or signed artefact.",
        "library_sha256": _digest(library),
        "records_sha256": assist_fixture.sha256((root / "records.json").read_bytes()),
        "candidate_ids": [c["id"] for c in CANDIDATES],
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root
