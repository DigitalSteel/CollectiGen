"""Source-synthetic collection versions and Train draft/review owner for ASSIST-04.

Nothing here reads a real library, image pixel, model, adapter or signed
artefact. The two collection versions are authored records with exact candidate
identities and captions so a client can select one version explicitly, preview
the handoff, and carry its exact source snapshot into a reviewable Train draft.

The mutable draft/handoff state lives in a separate approval-gated store so the
source export handoff and the Train draft owner can be verified independently.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from assist05 import fixture as assist_fixture

# The same user-selected scope contract ASSIST-05/06 use unchanged.
SCOPE = dict(assist_fixture.SCOPE)
SCOPE.update({
    "schema_version": 1,
    "cancelled": False,
    "cancelled_proposal": None,
})

FIXTURE_ID = "assist04-synthetic-train-draft-preparation-v1"
SOURCE_REVISION = "assist04-fixture-rev-1"
SOURCE_VERSION = "lib-src-v3"
CURRENT_VERSION_ID = "coll-v2"
SUPERSEDED_VERSION_ID = "coll-v1"
COLLECTION_ID = "coll-synthetic-01"
COLLECTION_NAME = "winter-portrait-study"

TRAIN_COMPONENT = "collectigen.train"
TRAIN_VERSION = "0.4.6-alpha.1"
TRAIN_REVIEW_OWNER = "TrainingPlanDraftStore"
MANAGER_COMPONENT = "collectigen.suite-manager"
MANAGER_SETUP_ACTION = "manager.component.setup"

GOAL_TEXT = (
    "Include moonlit silver-haired portraits and winter scenery. "
    "Exclude low-resolution duplicate captures. "
    "Balance across seasons and between portrait versus scenery."
)

# Candidate identities mirror the curated version from the ASSIST-06 surface.
# `source_sha256` is an identity digest, never image pixels.
CANDIDATES = [
    ("stable-cand-0001", "cand-0001", "network-shared", "Moonlit silver-haired portrait in winter light."),
    ("stable-cand-0002", "cand-0002", "cloud-synced", "Second moonlit silver-haired winter portrait."),
    ("stable-cand-0003", "cand-0003", "removable-archive", "Winter scenery under a pale sky."),
    ("stable-cand-0010", "cand-0010", "removable-archive", "Moonlit winter scenery."),
    ("stable-cand-0009", "cand-0009", "network-shared", "Manually retained moonlit portrait."),
]


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def sha256(raw: bytes) -> str:
    return assist_fixture.sha256(raw)


def _digest(value: object) -> str:
    return sha256(canonical(value))


def _candidate(stable_id: str, identity: str, role: str, caption: str) -> dict:
    return {
        "stable_id": stable_id,
        "identity": identity,
        "library_role": role,
        "source_sha256": "sha256:" + hashlib.sha256(identity.encode("utf-8")).hexdigest(),
        "caption": caption,
        "caption_sha256": sha256(caption.encode("utf-8")),
    }


def _version(version_id: str, version: str, source_version: str, status: str,
             members: list[str]) -> dict:
    body = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "version_id": version_id,
        "collection": {
            "id": COLLECTION_ID,
            "collection_name": COLLECTION_NAME,
            "collection_version": version,
        },
        "status": status,
        "source_version": source_version,
        "goal": GOAL_TEXT,
        "selection_scope": {
            "library_id": SCOPE["library_id"],
            "cohort_id": SCOPE["cohort_id"],
            "destination_id": SCOPE["destination_id"],
            "frozen_selection": list(members),
            "not_processed": [],
        },
        "candidates": [_candidate(*entry) for entry in CANDIDATES if entry[1] in members],
        "cancelled": False,
    }
    return {**body, "plan_fingerprint": _digest(body)}


# v1 is retained and explicitly selectable but superseded; v2 is the reviewed
# current version. A client must pick one version id explicitly.
VERSIONS = [
    _version(SUPERSEDED_VERSION_ID, "coll-v1", "lib-src-v2", "superseded",
             ["cand-0001", "cand-0004", "cand-0005"]),
    _version(CURRENT_VERSION_ID, "coll-v2", SOURCE_VERSION, "reviewed-current",
             ["cand-0001", "cand-0002", "cand-0003", "cand-0010", "cand-0009"]),
]


def collections() -> dict:
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"],
        "destination_id": SCOPE["destination_id"],
        "versions": VERSIONS,
    }


def train_install() -> dict:
    """Synthetic installation status only; never an installed component read."""
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "component_id": TRAIN_COMPONENT,
        "software_version": TRAIN_VERSION,
        "installed": True,
        "review_owner": TRAIN_REVIEW_OWNER,
        "note": "Synthetic availability flag for the handoff preview only.",
    }


def empty_train_store() -> dict:
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "drafts": [],
        "handoffs": [],
    }


SOURCE_FILES = ("collections.json",)


def source_digests(root: Path) -> dict[str, str]:
    """Digests of the immutable Organizer export handoff source only.

    The Train availability flag is a prerequisite, not source, and is checked
    separately so a missing Train routes to Manager setup rather than being
    mistaken for a stale source.
    """
    return {name: sha256((Path(root).resolve() / name).read_bytes())
            for name in SOURCE_FILES}


def source_fingerprint(root: Path) -> str:
    """One digest binding the exact selected source for review and recheck."""
    return _digest(source_digests(root))


def build(root: Path) -> Path:
    """Create a fresh ASSIST-04 fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    export = collections()
    train = train_install()
    store = empty_train_store()
    (root / "collections.json").write_bytes(canonical(export))
    (root / "train.json").write_bytes(canonical(train))
    (root / "train_store.json").write_bytes(canonical(store))
    (root / "scope.json").write_bytes(canonical(SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "source_version": SOURCE_VERSION,
        "note": "Synthetic collection versions and a Train availability flag only. "
                "No real library, image pixel, model, adapter or signed artefact.",
        "collections_sha256": _digest(export),
        "train_sha256": _digest(train),
        "train_store_sha256": _digest(store),
        "version_ids": [version["version_id"] for version in VERSIONS],
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root
