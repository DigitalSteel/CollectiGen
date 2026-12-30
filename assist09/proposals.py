"""ASSIST-09: compare checkpoints against the original goal, abstaining when
the qualified comparison is unavailable, then carry one exact selected
checkpoint into a Generate draft only on exact approval.

Review, checkpoint listing and reopening are zero-write. Comparison uses one
shared held-out prompt/seed/settings identity; ties, absent samples, settings
mismatches and changed checkpoints never produce a ranking or overwrite a prior
result. No sample, pixel, adapter or model is read or invented here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assist05 import fixture as assist_fixture
from . import fixture
from .store import (Abstain, ApprovalRequired, Cancelled, CheckpointChanged,
                    ForbiddenEffect, GenerateDraftStore, PartialFailure,
                    ResultChanged, ScopeMismatch, SessionExpired, StoreError)

CHECKPOINTS_ID = "organizer.train.compare_checkpoints"
REVIEW_ID = "organizer.train.compare_review"
PREVIEW_ID = "organizer.train.compare_preview"
APPLY_ID = "organizer.train.compare_apply_approved"
REOPEN_ID = "organizer.train.compare_reopen"


class Assist09Error(ValueError):
    pass


class UnknownCheckpoint(Assist09Error):
    pass


class InvalidComparison(Assist09Error):
    pass


class NotReviewed(Assist09Error):
    pass


class InvalidProposal(Assist09Error):
    pass


GUARANTEES = {
    "zero_writes_through_review": True,
    "no_real_samples_invented": True,
    "no_pixel_or_model_read": True,
    "same_held_out_prompts_samples_settings": True,
    "ties_abstain": True,
    "absent_samples_abstain": True,
    "changed_checkpoint_abstains": True,
    "one_draft_at_most_once": True,
    "no_job_submit_or_install": True,
    "dependency_named_not_faked": True,
}


def _load(root: Path, name: str) -> dict:
    return json.loads((Path(root).resolve() / name).read_bytes().decode("utf-8"))


def _load_path(path) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def _scope(root: Path) -> dict:
    return assist_fixture.load_scope(root)


def _check_session(root: Path) -> dict:
    scope = _scope(root)
    if assist_fixture.session_expired(scope):
        raise SessionExpired("The selected approval session has expired. Nothing was written.")
    if scope.get("cancelled"):
        raise Cancelled("The user cancelled this decision. Nothing was written.")
    return scope


def _digest(value: object) -> str:
    return fixture._digest(value)


def _held_out_identity(export: dict) -> str:
    return fixture.held_out_identity(export["evaluation"])


def _dependency(export: dict) -> dict:
    dependency = dict(export["trn08"])
    dependency["held_out_identity"] = _held_out_identity(export)
    return dependency


def checkpoints(root: Path) -> dict:
    """List registered checkpoint identities and name the TRN-08 dependency."""
    _check_session(root)
    export = _load(root, "checkpoints.json")
    result = {
        "tool": CHECKPOINTS_ID,
        "schema_version": 1,
        "state": "hold",
        "reason": "ComparisonDependencyUnavailable",
        "write_count": 0,
        "checkpoint_ids": [item["checkpoint_id"] for item in export["checkpoints"]],
        "checkpoints": [
            {
                "checkpoint_id": item["checkpoint_id"],
                "label": item["label"],
                "registered": item["registered"],
                "base_model_id": item["base_model_id"],
                "seed": item["seed"],
                "lineage": item["lineage"],
                "settings_sha256": item["settings_sha256"],
                "identity_fingerprint": item["identity_fingerprint"],
            }
            for item in export["checkpoints"]
        ],
        "evaluation": {
            "held_out_prompts": export["evaluation"]["held_out_prompts"],
            "seeds": export["evaluation"]["seeds"],
            "sample_count": export["evaluation"]["sample_count"],
            "held_out_identity": _held_out_identity(export),
            "goal": dict(export["evaluation"]["goal"]),
        },
        "dependency": _dependency(export),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }
    return result


def _selected(root: Path, checkpoint_ids) -> tuple[dict, list[dict]]:
    export = _load(root, "checkpoints.json")
    if not checkpoint_ids:
        raise UnknownCheckpoint("Select at least one explicitly registered checkpoint id.")
    selected = []
    for checkpoint_id in checkpoint_ids:
        item = next((entry for entry in export["checkpoints"]
                     if entry["checkpoint_id"] == checkpoint_id), None)
        if item is None or not item.get("registered"):
            raise UnknownCheckpoint("No registered checkpoint with that id. Nothing was read or written.")
        selected.append(item)
    if len({item["checkpoint_id"] for item in selected}) != len(selected):
        raise UnknownCheckpoint("Checkpoint ids must be distinct.")
    return export, selected


def _hold(root: Path, reason: str, detail: str, checkpoint_ids) -> dict:
    export = _load(root, "checkpoints.json")
    return {
        "tool": REVIEW_ID,
        "schema_version": 1,
        "state": "hold",
        "reason": reason,
        "abstain": True,
        "abstention_reasons": [reason],
        "detail": detail,
        "write_count": 0,
        "selected_checkpoint_ids": list(checkpoint_ids),
        "dependency": _dependency(export),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }


def review(root: Path, checkpoint_ids, comparison_path) -> dict:
    """Compare selected checkpoints on one shared held-out grid, or abstain."""
    _check_session(root)
    export, selected = _selected(root, checkpoint_ids)
    ids = [item["checkpoint_id"] for item in selected]
    if not comparison_path:
        return _hold(root, "ComparisonUnavailable",
                     export["trn08"]["missing_contract"], ids)

    record = _load_path(comparison_path)
    dependency = export["trn08"]
    if (record.get("source_kind") != dependency["source_kind"]
            or record.get("candidate_sha256") != dependency["candidate_sha256"]):
        return _hold(root, "ComparisonProvenanceMismatch",
                     "The supplied record is not bound to the qualified local TRN-08 candidate.", ids)
    if record.get("evaluation_identity") != _held_out_identity(export):
        return _hold(root, "HeldOutIdentityMismatch",
                     "The supplied record was not produced on this held-out prompt/seed/settings grid.", ids)

    observations = {item["checkpoint_id"]: item
                    for item in record.get("observations", [])}
    abstention: list[str] = []
    explanations = []
    for item in selected:
        observation = observations.get(item["checkpoint_id"])
        entry = {
            "checkpoint_id": item["checkpoint_id"],
            "label": item["label"],
            "lineage": item["lineage"],
            "identity": {
                "base_model_id": item["base_model_id"],
                "identity_fingerprint": item["identity_fingerprint"],
                "lineage": item["lineage"],
                "summary": observation.get("summary") if observation else None,
            },
            "flexibility": {
                "settings_sha256": item["settings_sha256"],
                "on_common_settings": bool(observation) and
                observation.get("comparison_identity") == item["settings_sha256"],
            },
            "samples": observation.get("sample_count", 0) if observation else 0,
            "result_sha256": observation.get("result_sha256") if observation else None,
        }
        if not observation or entry["samples"] <= 0:
            abstention.append("AbsentSamples")
            entry["abstain"] = True
            entry["reason"] = "No held-out samples for this checkpoint on the common grid."
        elif not entry["flexibility"]["on_common_settings"]:
            abstention.append("SettingsMismatch")
            entry["abstain"] = True
            entry["reason"] = "The observation used different generation settings."
        else:
            entry["abstain"] = False
        explanations.append(entry)

    comparable = [entry for entry in explanations if not entry["abstain"]]
    if len(comparable) >= 2:
        signatures = {(entry["result_sha256"], entry["identity"]["summary"])
                      for entry in comparable}
        if len(signatures) == 1:
            abstention.append("Tie")
    if len(comparable) < 2 and len(selected) > 1:
        abstention.append("InsufficientComparableEvidence")

    conflicts = [
        {"field": diff.get("field"), "value": diff.get("value"), "kind": diff.get("kind"),
         "note": "Recorded difference; not a model-quality judgment."}
        for diff in record.get("differences", [])
    ]
    winner = None
    if not abstention and len(comparable) == 2:
        winner = comparable[0]["checkpoint_id"]

    result = {
        "tool": REVIEW_ID,
        "schema_version": 1,
        "state": "hold" if abstention else "ready",
        "abstain": bool(abstention),
        "abstention_reasons": sorted(set(abstention)),
        "write_count": 0,
        "selected_checkpoint_ids": ids,
        "explanations": explanations,
        "conflicting_evidence": conflicts,
        "winner": winner,
        "comparison": {
            "held_out_identity": _held_out_identity(export),
            "sample_count": export["evaluation"]["sample_count"],
            "goal": dict(export["evaluation"]["goal"]),
            "result_sha256s": [entry["result_sha256"] for entry in explanations],
        },
        "provenance": {
            "source_synthetic": True,
            "samples_are_real": bool(record.get("samples_are_real", False)),
            "candidate_sha256": dependency["candidate_sha256"],
            "landing_task": dependency["landing_task"],
            "landing_status": dependency["landing_status"],
            "note": "Identity/lineage comparison only; no model output was rated.",
        },
        "dependency": _dependency(export),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }
    result["review_fingerprint"] = _digest({
        key: result[key] for key in ("selected_checkpoint_ids", "explanations",
                                     "conflicting_evidence", "winner", "abstention_reasons")
    })
    return result


def preview(root: Path, review_path, checkpoint_id: str) -> dict:
    """Build the exact approval-gated handoff for one selected checkpoint."""
    _check_session(root)
    review_result = _load_path(review_path)
    if review_result.get("tool") != REVIEW_ID:
        raise InvalidProposal("Not an ASSIST-09 comparison review. Nothing was written.")
    if review_result.get("abstain"):
        raise Abstain("The comparison abstains; no checkpoint may be carried forward. Nothing was written.")
    if review_result.get("state") != "ready" or not review_result.get("winner"):
        raise NotReviewed("No non-abstaining comparison with a selected checkpoint. Nothing was written.")
    if checkpoint_id != review_result["winner"]:
        raise UnknownCheckpoint("Only the exact selected checkpoint may be carried forward.")
    export, selected = _selected(root, [checkpoint_id])
    item = selected[0]
    binding = {
        "tool": APPLY_ID,
        "schema_version": 1,
        "scope": {key: _scope(root)[key] for key in assist_fixture.SCOPE_KEYS},
        "checkpoint_id": item["checkpoint_id"],
        "checkpoint_fingerprint": item["identity_fingerprint"],
        "review_fingerprint": review_result["review_fingerprint"],
        "result_fingerprint": fixture.source_fingerprint(root),
        "effects": {
            "draft_count": 1, "source_writes": 0, "training_job": False,
            "generation_submit": False, "install": False, "worker_launch": False,
        },
    }
    token = _digest(binding)
    return {
        "tool": PREVIEW_ID,
        "schema_version": 1,
        "state": "ready",
        "write_count": 0,
        "binding": binding,
        "approval_token": token,
        "selected_checkpoint": {
            "checkpoint_id": item["checkpoint_id"],
            "label": item["label"],
            "identity_fingerprint": item["identity_fingerprint"],
        },
        "destination": {
            "component_id": fixture.GENERATE_COMPONENT,
            "software_version": fixture.GENERATE_VERSION,
            "kind": "reviewable_generate_draft",
        },
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }


def apply_approved(root: Path, proposal: dict, approval: str) -> dict:
    """Carry one exact selected checkpoint into one Generate draft."""
    if proposal.get("abstain"):
        raise Abstain("The comparison abstains; no draft may be opened.")
    binding = proposal.get("binding")
    if not isinstance(binding, dict) or binding.get("tool") != APPLY_ID:
        raise InvalidProposal("Not an approved ASSIST-09 handoff.")
    requested_effects = binding.get("effects") or {}
    if requested_effects.get("training_job") or requested_effects.get("generation_submit") \
            or requested_effects.get("install"):
        raise ForbiddenEffect("This handoff opens a draft only; no job, submission or install. Nothing was written.")
    if approval != proposal.get("approval_token") or \
            _digest(binding) != proposal["approval_token"]:
        raise ApprovalRequired("No exact approval for this handoff. Nothing was written.")
    store = GenerateDraftStore(root)
    checkpoint_id = binding["checkpoint_id"]
    token = proposal["approval_token"]
    draft_id = "draft." + hashlib.sha256(
        fixture.canonical({"approval_token": token, "checkpoint_id": checkpoint_id})
    ).hexdigest()[:32]
    key = "application." + token[:32]
    draft = {
        "draft_id": draft_id,
        "checkpoint_id": checkpoint_id,
        "checkpoint_fingerprint": binding["checkpoint_fingerprint"],
        "review_fingerprint": binding["review_fingerprint"],
        "component_id": fixture.GENERATE_COMPONENT,
        "kind": "reviewable_generate_draft",
        "source_synthetic": True,
    }
    application = {
        "application_key": key,
        "approval_token": token,
        "checkpoint_id": checkpoint_id,
        "draft_id": draft_id,
        "scope": dict(binding["scope"]),
    }
    return store.open_once(
        draft, application, approval=token,
        scope=binding["scope"], result_fingerprint=binding["result_fingerprint"],
        checkpoint_id=checkpoint_id, checkpoint_fingerprint=binding["checkpoint_fingerprint"],
        effects=binding["effects"],
    )


def reopen(root: Path) -> dict:
    _check_session(root)
    store = GenerateDraftStore(root)
    return {
        "tool": REOPEN_ID,
        "schema_version": 1,
        "state": "ready",
        "write_count": 0,
        "store": store.reopen(),
        "source_digests": fixture.source_digests(root),
        "guarantees": GUARANTEES,
    }
