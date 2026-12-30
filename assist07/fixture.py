"""Source-synthetic saved collection versions for the ASSIST-07 readiness review.

Nothing here reads a real library, image pixel, model, adapter or signed
artefact. Each saved version carries an exact identity, its stated goal and a
frozen member list with identity digests and captions. Three versions exercise
the acceptance sets: a fit/balanced set, a duplicate-heavy set and an imbalanced
set. The assessment itself is delegated to the real
``core.training_dataset_analysis`` service; this module only authors records.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from assist05 import fixture as assist_fixture

SCOPE = dict(assist_fixture.SCOPE)
FIXTURE_ID = "assist07-synthetic-readiness-v1"
SOURCE_REVISION = "assist07-fixture-rev-1"
COLLECTION_ID = "coll-synthetic-01"
COLLECTION_NAME = "winter-portrait-study"
CURRENT_VERSION_ID = "coll-v2"
FIT_VERSION_ID = "coll-fit"

GOAL_TEXT = (
    "Include moonlit silver-haired portraits and winter scenery. "
    "Exclude low-resolution duplicate captures. "
    "Balance across seasons and between portrait versus scenery."
)

TRAIN_COMPONENT = "collectigen.train"
TRAIN_VERSION = "0.4.6-alpha.1"
MANAGER_COMPONENT = "collectigen.suite-manager"
MANAGER_SETUP_ACTION = "manager.component.setup"

REVISION_ACTION = "organizer.collection.curate_restate"
REVISION_COMPONENT = "collectigen.media-organizer"


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def sha256(raw: bytes) -> str:
    return assist_fixture.sha256(raw)


def _digest(value: object) -> str:
    return sha256(canonical(value))


def candidate(stable_id: str, caption: str, width: int, height: int, role: str,
              *, exact_group: str = "") -> dict:
    """One frozen member identity. No pixels: hashes bind identity/caption only."""
    identity = "identity:" + stable_id
    return {
        "stable_id": stable_id,
        "identity": identity,
        "source_sha256": "sha256:" + hashlib.sha256(identity.encode("utf-8")).hexdigest(),
        "caption": caption,
        "caption_sha256": sha256(caption.encode("utf-8")),
        "width": width,
        "height": height,
        "role": role,
        "exact_duplicate_group": exact_group,
        "library_role": "network-shared",
    }


# Fit/balanced set: distinct captions, mixed aspect ratios, spread roles.
_FIT_MEMBERS = [
    candidate("cand-0001", "Moonlit silver-haired portrait in winter light.", 768, 1024, "training"),
    candidate("cand-0002", "Second moonlit silver-haired winter portrait.", 800, 1024, "validation"),
    candidate("cand-0003", "Winter scenery under a pale sky.", 1024, 640, "training"),
    candidate("cand-0010", "Moonlit winter scenery at blue hour.", 1280, 720, "holdout"),
    candidate("cand-0009", "Manually retained moonlit portrait in snow.", 768, 1024, "training"),
]

# Duplicate-heavy set: three byte-identical identities and captions spanning
# training and validation, plus two independent members.
_DUP_MEMBERS = [
    candidate("cand-0001", "Moonlit portrait, duplicate capture alpha.", 768, 1024,
              "training", exact_group="exact:alpha"),
    candidate("cand-0002", "Moonlit portrait, duplicate capture alpha.", 768, 1024,
              "validation", exact_group="exact:alpha"),
    candidate("cand-0003", "Moonlit portrait, duplicate capture alpha.", 768, 1024,
              "training", exact_group="exact:alpha"),
    candidate("cand-0010", "Winter scenery under a pale sky.", 1024, 640, "training"),
    candidate("cand-0009", "Silver-haired portrait in winter light.", 800, 1024, "holdout"),
]

# Imbalanced set: every member is a portrait-shaped, near-identical caption.
_IMBALANCE_MEMBERS = [
    candidate("cand-0001", "Moonlit portrait of a silver-haired figure.", 600, 1000, "training"),
    candidate("cand-0002", "Moonlit portrait of a silver-haired figure.", 620, 1000, "validation"),
    candidate("cand-0003", "Moonlit portrait of a silver-haired figure.", 610, 1000, "training"),
    candidate("cand-0010", "Moonlit portrait of a silver-haired figure.", 640, 1020, "holdout"),
    candidate("cand-0009", "Moonlit portrait of a silver-haired figure.", 600, 1000, "training"),
]


def _version(version_id: str, version: str, source_version: str, status: str,
             members: list[dict], note: str) -> dict:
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
        "goal": {"text": GOAL_TEXT},
        "member_kind": note,
        "selection_scope": {
            "library_id": SCOPE["library_id"],
            "cohort_id": SCOPE["cohort_id"],
            "destination_id": SCOPE["destination_id"],
            "frozen_selection": [member["stable_id"] for member in members],
        },
        "members": members,
    }
    return {**body, "plan_fingerprint": _digest(body)}


VERSIONS = [
    _version(CURRENT_VERSION_ID, "coll-v2", "lib-src-v3", "reviewed-current",
             _FIT_MEMBERS, "fit-balanced"),
    _version("coll-dup", "coll-dup", "lib-src-v3", "reviewed-current",
             _DUP_MEMBERS, "duplicate-heavy"),
    _version("coll-imbalance", "coll-imbalance", "lib-src-v3", "reviewed-current",
             _IMBALANCE_MEMBERS, "imbalanced"),
]


def collections() -> dict:
    return {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_revision": SOURCE_REVISION,
        "source_synthetic": True,
        "library_id": SCOPE["library_id"],
        "cohort_id": SCOPE["cohort_id"],
        "destination_id": SCOPE["destination_id"],
        "versions": VERSIONS,
    }


def empty_store() -> dict:
    """Reviews are read-only: this store must never change during review."""
    return {"schema_version": 1, "fixture": FIXTURE_ID, "reviews": [], "revisions": []}


SOURCE_FILES = ("readiness_collections.json",)


def source_digests(root: Path) -> dict[str, str]:
    return {name: sha256((Path(root).resolve() / name).read_bytes())
            for name in SOURCE_FILES}


def source_fingerprint(root: Path) -> str:
    return _digest(source_digests(root))


def build(root: Path) -> Path:
    """Create a fresh ASSIST-07 fixture root; refuse to overwrite an existing one."""
    root = Path(root).resolve()
    if root.exists():
        raise FileExistsError(f"Fixture root already exists: {root}")
    root.mkdir(parents=True)
    export = collections()
    store = empty_store()
    (root / "readiness_collections.json").write_bytes(canonical(export))
    (root / "readiness_store.json").write_bytes(canonical(store))
    (root / "scope.json").write_bytes(canonical(assist_fixture.SCOPE))
    manifest = {
        "schema_version": 1,
        "fixture": FIXTURE_ID,
        "source_synthetic": True,
        "source_revision": SOURCE_REVISION,
        "source_version": "lib-src-v3",
        "note": "Saved synthetic collection versions only. No real library, pixels, "
                "model, adapter, vLLM or signed artefact.",
        "collections_sha256": _digest(export),
        "version_ids": [version["version_id"] for version in VERSIONS],
    }
    (root / "manifest.json").write_bytes(canonical(manifest))
    return root
