"""Prepare one reviewable Train collection draft from an explicitly selected
synthetic collection version.

Preview, version listing, verification, cancellation and reopen are strictly
read-only with respect to the Organizer export handoff and the Train draft
owner. Only ``apply_approved`` writes, and it revalidates the exact approval,
scope, session, source, collection version and Train availability immediately
before creating a single draft. A repeated approved request reuses that exact
draft instead of opening a second one. Installation and job start are never
performed here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assist05 import fixture as assist_fixture

from . import fixture
from .store import (ApprovalRequired, Cancelled, ScopeMismatch, SessionExpired,
                    StaleVersion, StoreError, TrainDraftStore, TrainMissing)

VERSIONS_ID = "organizer.train.prepare_versions"
PREVIEW_ID = "organizer.train.prepare_preview"
APPLY_ID = "organizer.train.prepare_apply_approved"
VERIFY_ID = "organizer.train.prepare_verify"
CANCEL_ID = "organizer.train.prepare_cancel"
REOPEN_ID = "organizer.train.prepare_reopen"


class Assist04Error(ValueError):
    pass


class InvalidProposal(Assist04Error):
    pass


class UnknownVersion(Assist04Error):
    pass


class InvalidSource(Assist04Error):
    pass


class ForbiddenEffect(Assist04Error):
    pass


class NoDraft(Assist04Error):
    pass


GUARANTEES = {
    "no_pixel_inspection": True,
    "no_install": True,
    "no_job_start": True,
    "no_worker_launch": True,
    "zero_writes_before_approval": True,
    "draft_opened_at_most_once": True,
    "exact_draft_verified_on_arrival": True,
    "source_preserved": True,
    "missing_train_routes_to_manager_setup": True,
    "no_exact_replay_claim": True,
}


def _digest(value: object) -> str:
    return fixture._digest(value)


def _load(root: Path, name: str) -> dict:
    return json.loads((Path(root).resolve() / name).read_bytes().decode("utf-8"))


def _scope(root: Path) -> dict:
    return assist_fixture.load_scope(root)


def _version(root: Path, version_id: str) -> dict:
    export = _load(root, "collections.json")
    version = next((item for item in export["versions"]
                    if item["version_id"] == version_id), None)
    if version is None:
        raise UnknownVersion("No selectable collection version with that id. Nothing was read or written.")
    body = {key: value for key, value in version.items() if key != "plan_fingerprint"}
    if _digest(body) != version["plan_fingerprint"]:
        raise InvalidSource("The selected version evidence does not match its fingerprint. Nothing was written.")
    return version


def _train(root: Path) -> dict:
    return _load(root, "train.json")


def manager_setup_route() -> dict:
    return {
        "component_id": fixture.MANAGER_COMPONENT,
        "action": fixture.MANAGER_SETUP_ACTION,
        "reason": "TrainMissing",
        "note": "Review Train setup in Suite Manager. This handoff performed no install and opened no draft.",
    }


def _review_binding(root: Path, version: dict, train: dict, scope: dict) -> dict:
    """The exact reviewed intent a token binds to, re-derived from disk on apply."""
    return {
        "tool": APPLY_ID,
        "schema_version": 1,
        "scope": {key: scope[key] for key in assist_fixture.SCOPE_KEYS},
        "version_id": version["version_id"],
        "collection_version": version["collection"]["collection_version"],
        "source_version": version["source_version"],
        "plan_fingerprint": version["plan_fingerprint"],
        "source_fingerprint": fixture.source_fingerprint(root),
        "destination": {
            "component_id": train["component_id"],
            "software_version": train["software_version"],
            "owner": train["review_owner"],
            "kind": "reviewable_training_collection_draft",
        },
        "effects": {
            "draft_count": 1,
            "handoff_count": 1,
            "source_writes": 0,
            "install": False,
            "job_start": False,
            "worker_launch": False,
            "pixels_inspected": False,
        },
    }


def _token(binding: dict) -> str:
    return _digest(binding)


def _handoff_key(token: str) -> str:
    return "handoff." + token[:32]


def _draft_id(token: str, version_id: str) -> str:
    return "draft." + hashlib.sha256(
        fixture.canonical({"approval_token": token, "version_id": version_id})
    ).hexdigest()[:32]


def _summary(version: dict) -> dict:
    return {
        "version_id": version["version_id"],
        "collection": dict(version["collection"]),
        "collection_version": version["collection"]["collection_version"],
        "source_version": version["source_version"],
        "status": version["status"],
        "goal": version["goal"],
        "candidate_count": len(version["candidates"]),
        "frozen_selection": list(version["selection_scope"]["frozen_selection"]),
        "plan_fingerprint": version["plan_fingerprint"],
        "cancelled": version["cancelled"],
    }


def versions(root: Path) -> dict:
    """List the explicitly selectable synthetic collection versions (read-only)."""
    _scope(root)
    store = TrainDraftStore(root)
    train = _train(root)
    export = _load(root, "collections.json")
    result = {
        "tool": VERSIONS_ID,
        "schema_version": 1,
        "state": "ready" if train.get("installed") else "hold",
        "write_count": 0,
        "store_digest": store.store_digest(),
        "version_ids": [item["version_id"] for item in export["versions"]],
        "versions": [_summary(item) for item in export["versions"]],
        "train": {
            "component_id": train["component_id"],
            "software_version": train["software_version"],
            "installed": bool(train.get("installed")),
            "review_owner": train["review_owner"],
        },
        "source_fingerprint": fixture.source_fingerprint(root),
        "guarantees": GUARANTEES,
    }
    if not train.get("installed"):
        result["reason"] = "TrainMissing"
        result["route"] = manager_setup_route()
    return result


def preview(root: Path, version_id: str | None) -> dict:
    """Preview scope, destination, prerequisites and effects; write nothing."""
    scope = _scope(root)
    if assist_fixture.session_expired(scope):
        raise SessionExpired("The selected approval session has expired. Re-select and re-review. Nothing was written.")
    if scope.get("cancelled"):
        raise Cancelled("The user cancelled this handoff. No draft was opened.")
    if not version_id:
        raise UnknownVersion("Select one synthetic collection version explicitly. Nothing was read or written.")
    version = _version(root, version_id)
    if version["status"] != "reviewed-current":
        raise StaleVersion("That collection version is superseded. Select the reviewed current version.")
    train = _train(root)
    store = TrainDraftStore(root)
    binding = _review_binding(root, version, train, scope)
    token = _token(binding)
    key = _handoff_key(token)
    already = any(item["handoff_key"] == key for item in store.handoffs())

    prerequisites = [
        {"code": "version_current", "status": "ok",
         "detail": f"{version_id} is the reviewed current collection version."},
        {"code": "session_live", "status": "ok",
         "detail": "The user-selected approval session is unexpired."},
        {"code": "scope_bound", "status": "ok",
         "detail": "Library, cohort, destination and session are bound to the user selection."},
        {"code": "source_intact", "status": "ok",
         "detail": "The source collection version matches its recorded plan fingerprint."},
        {"code": "train_installed", "status": "ok" if train.get("installed") else "fail",
         "detail": ("Train is available for the draft/review owner."
                    if train.get("installed") else "Train is not available; review setup in Manager.")},
        {"code": "handoff_unique", "status": "warn" if already else "ok",
         "detail": ("This exact handoff was already opened; a repeated approval reuses it."
                    if already else "No draft has been opened for this exact handoff.")},
    ]

    result = {
        "tool": PREVIEW_ID,
        "schema_version": 1,
        "state": "ready" if train.get("installed") else "hold",
        "write_count": 0,
        "store_digest": store.store_digest(),
        "selected_version": _summary(version),
        "scope": binding["scope"],
        "destination": binding["destination"],
        "prerequisites": prerequisites,
        "effects": binding["effects"],
        "source_fingerprint": binding["source_fingerprint"],
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }
    if not train.get("installed"):
        result["reason"] = "TrainMissing"
        result["route"] = manager_setup_route()
        result["binding"] = None
        result["approval_token"] = None
        result["note"] = "No approval token is offered while Train is missing."
        return result
    result["binding"] = binding
    result["approval_token"] = token
    result["expected_draft_id"] = _draft_id(token, version_id)
    result["confirmation"] = (
        "Approve this exact handoff only after reviewing the scope, destination, "
        "prerequisites and effects. Installation and job start remain separate decisions."
    )
    return result


def apply_approved(root: Path, proposal: object, approval: str) -> dict:
    """Open the reviewed draft at most once, after exact revalidation."""
    if not isinstance(proposal, dict) or not isinstance(proposal.get("binding"), dict):
        raise InvalidProposal("A reviewed preview proposal with its binding is required. Nothing was written.")
    binding: dict = proposal["binding"]
    version_id = binding.get("version_id")
    if not isinstance(version_id, str) or not version_id:
        raise InvalidProposal("The proposal does not name an exact collection version.")

    requested = proposal.get("requested_effects") or {}
    if isinstance(requested, dict) and any(requested.get(key) for key in ("install", "job_start", "worker_launch")):
        raise ForbiddenEffect("Installation, job start and worker launch are separate decisions. Nothing was written.")

    scope = _scope(root)
    version = _version(root, version_id)
    train = _train(root)
    fresh = _review_binding(root, version, train, scope)
    token = _token(fresh)

    if binding != fresh:
        if isinstance(binding.get("scope"), dict) and any(
                binding["scope"].get(key) != value for key, value in fresh["scope"].items()):
            raise ScopeMismatch("The selected scope changed after review. Nothing was written.")
        raise StaleVersion("The reviewed source, destination or effects changed after review. Nothing was written.")
    if approval != token:
        raise ApprovalRequired("No exact approval for this handoff. Nothing was written.")
    if assist_fixture.session_expired(scope):
        raise SessionExpired("The selected approval session has expired. Re-select and re-review. Nothing was written.")
    if scope.get("cancelled"):
        raise Cancelled("The user cancelled this handoff. No draft was opened.")
    if not train.get("installed"):
        raise TrainMissing(
            "Train is not available for this handoff. Review setup in Manager; nothing was written.",
            route=manager_setup_route(),
        )

    source = fixture.source_digests(root)
    key = _handoff_key(token)
    draft_id = _draft_id(token, version_id)
    draft_body = {
        "schema_version": 1,
        "draft_id": draft_id,
        "version_id": version_id,
        "collection": dict(version["collection"]),
        "collection_version": version["collection"]["collection_version"],
        "source_version": version["source_version"],
        "goal": version["goal"],
        "candidates": version["candidates"],
        "selection_scope": version["selection_scope"],
        "destination": fresh["destination"],
        "scope": fresh["scope"],
        "source_fingerprint": fresh["source_fingerprint"],
        "plan_fingerprint": version["plan_fingerprint"],
        "approval_token": token,
        "handoff_key": key,
        "source_snapshot": {
            "collections_sha256": source["collections.json"],
            "version_record": version,
        },
        "opened_once": True,
    }
    draft = {**draft_body, "fingerprint": _digest(draft_body)}
    handoff = {
        "handoff_key": key,
        "draft_id": draft_id,
        "approval_token": token,
        "version_id": version_id,
        "source_fingerprint": fresh["source_fingerprint"],
        "scope": fresh["scope"],
    }
    store = TrainDraftStore(root)
    result = store.open_once(
        draft, handoff, approval=approval, scope=scope,
        source_fingerprint=fresh["source_fingerprint"], version_id=version_id,
        train_component=fixture.TRAIN_COMPONENT,
    )
    return {"tool": APPLY_ID, "schema_version": 1, "route": None, **result}


def verify(root: Path, draft_id: str | None) -> dict:
    """Verify the exact draft on arrival and confirm the source is preserved."""
    if type(draft_id) is not str or not draft_id.startswith("draft."):
        raise NoDraft("An exact saved draft id is required for verification.")
    store = TrainDraftStore(root)
    current = store.load()
    draft = next((item for item in current["drafts"] if item["draft_id"] == draft_id), None)
    if draft is None:
        raise NoDraft("No saved draft with that exact id. Nothing was read or written.")

    body = {key: value for key, value in draft.items() if key != "fingerprint"}
    recomputed = _digest(body)
    handoffs = [item for item in current["handoffs"] if item["draft_id"] == draft_id]
    source_ok = draft.get("source_fingerprint") == fixture.source_fingerprint(root)
    live = _scope(root)
    scope_ok = all(draft.get("scope", {}).get(key) == live.get(key)
                   for key in assist_fixture.SCOPE_KEYS)
    fingerprint_ok = recomputed == draft["fingerprint"]
    once_ok = len(handoffs) == 1
    verified = fingerprint_ok and source_ok and scope_ok and once_ok
    return {
        "tool": VERIFY_ID,
        "schema_version": 1,
        "state": "verified" if verified else "mismatch",
        "verified": verified,
        "write_count": 0,
        "store_digest": store.store_digest(),
        "draft": draft,
        "fingerprint_recomputed": recomputed,
        "exact_draft_verified": fingerprint_ok,
        "handoff_count": len(handoffs),
        "handoff_opened_once": once_ok,
        "source_preserved": source_ok,
        "source_digests": fixture.source_digests(root),
        "scope_preserved": scope_ok,
        "guarantees": GUARANTEES,
    }


def cancel(root: Path, proposal: object) -> dict:
    """Record the user's cancellation in the user-owned approval session only.

    No draft, handoff, source record or Train store bytes are written.
    """
    if type(proposal) is not dict:
        raise InvalidProposal("A reviewed preview proposal is required to cancel.")
    fingerprint = _digest(proposal.get("binding") or proposal)
    scope_path = Path(root).resolve() / "scope.json"
    scope = _scope(root)
    scope["cancelled"] = True
    scope["cancelled_proposal"] = fingerprint
    scope_path.write_bytes(fixture.canonical(scope))
    store = TrainDraftStore(root)
    return {
        "tool": CANCEL_ID,
        "schema_version": 1,
        "state": "cancelled",
        "write_count": 0,
        "store_digest": store.store_digest(),
        "draft_count": len(store.drafts()),
        "source_writes": 0,
        "proposal_fingerprint": fingerprint,
        "note": "Cancellation is recorded in the user-selected approval session only; no draft was opened.",
        "guarantees": GUARANTEES,
    }


def reopen(root: Path) -> dict:
    """Read the canonical Train draft/review owner fresh from disk."""
    store = TrainDraftStore(root)
    return {
        "tool": REOPEN_ID,
        "schema_version": 1,
        "state": "ready",
        "write_count": 0,
        **store.reopen(),
        "source_fingerprint": fixture.source_fingerprint(root),
    }


def status(root: Path) -> dict:
    store = TrainDraftStore(root)
    return {
        "tool": REOPEN_ID,
        "schema_version": 1,
        "store_digest": store.store_digest(),
        "draft_count": len(store.drafts()),
        "handoff_count": len(store.handoffs()),
        "source_fingerprint": fixture.source_fingerprint(root),
        "write_count": 0,
    }


def undo(root: Path) -> dict:
    result = TrainDraftStore(root).undo()
    return {"tool": REOPEN_ID, "schema_version": 1, **result, "write_count": 1}
