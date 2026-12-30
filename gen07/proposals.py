"""Review evidence into bounded, approval-gated generation outcome learnings.

Read-only until an exact approval is applied. One learning records *observed
generation utility* for one exact saved request and generated result identity.
It carries sample size, uncertainty, version/freshness and a knowledge boundary
that keeps it separate from reviewed tag definitions, Image Knowledge, training
utility and community usage. No universal 'good tag' score is ever proposed.

The approved diff is written only by assist05.store.RecordStore.apply.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from assist05 import fixture as assist_fixture
from assist05.proposals import _binding, _check_scope
from assist05.store import RecordStore

from . import fixture


class Gen07Error(ValueError):
    pass


class UnknownResult(Gen07Error):
    pass


class LocalOnlyNotRead(Gen07Error):
    pass


class InvalidOutcome(Gen07Error):
    pass


class InvalidReason(Gen07Error):
    pass


class ForbiddenKnowledgeTarget(Gen07Error):
    pass


# Never target a confirmed-knowledge field with a GEN-07 outcome diff.
FORBIDDEN_FIELDS = frozenset({
    "sdxl_tags", "tags", "plain_language_description", "description",
    "system_knowledge", "image_knowledge", "training_utility",
    "community_usage", "good_tag_score",
})
LEARNING_FIELD = "outcome_learning"


def canonical(value: object) -> bytes:
    return assist_fixture.canonical(value)


def _records(records: list[dict]) -> list[dict]:
    return [r for r in records if r.get("record_kind") == "generation_outcome_learning"]


def _find(records: list[dict], result_id: str) -> dict:
    record = next((r for r in records
                   if r["evidence"]["result"]["result_id"] == result_id), None)
    if record is None:
        raise UnknownResult("No recorded generation result with that id. Nothing was read or written.")
    if record.get("library_role") in fixture.EXCLUDED_ROLES:
        raise LocalOnlyNotRead(
            "That result is in a Local Only or unclassified library, outside ordinary "
            "agent scope. Nothing was read or written."
        )
    if record.get("library_role") not in fixture.ELIGIBLE_ROLES:
        raise LocalOnlyNotRead("That result is not in an eligible named library. Nothing was read or written.")
    return record


def _guard_diff(changes: list[dict]) -> None:
    for change in changes:
        if change["field"] in FORBIDDEN_FIELDS:
            raise ForbiddenKnowledgeTarget(
                "A generation outcome learning cannot target confirmed knowledge: "
                + change["field"] + ". Nothing was written."
            )


def _uncertainty(samples: dict, freshness: str) -> dict:
    count = int(samples.get("count", 0))
    distinct = int(samples.get("distinct_results", 0))
    basis = []
    if count < 3:
        basis.append("fewer_than_three_recorded_samples")
    if distinct and distinct < count:
        basis.append("repeated_output_identity")
    if freshness != "current":
        basis.append("evidence_" + str(freshness))
    return {
        "level": "high" if basis else "low",
        "basis": basis,
        "sample_size": count,
        "distinct_results": distinct,
        "is_not_confirmed_knowledge": True,
    }


def _reasons(outcome: str, reasons) -> list[dict]:
    if reasons is None:
        return []
    if not isinstance(reasons, list):
        raise InvalidReason("Reasons must be a list of structured reason objects.")
    allowed = set(fixture.REASON_CODES[outcome])
    result = []
    for item in reasons:
        if isinstance(item, str):
            item = {"code": item}
        if not isinstance(item, dict) or not isinstance(item.get("code"), str):
            raise InvalidReason("Each reason needs a string code.")
        code = item["code"].strip()
        if code not in allowed:
            raise InvalidReason("Reason code is not defined for outcome " + outcome + ": " + code)
        detail = item.get("detail", "")
        if not isinstance(detail, str):
            raise InvalidReason("A reason detail must be a string.")
        result.append({"code": code, "detail": detail})
    return result


def _lineage(evidence: dict) -> dict:
    request = evidence["request"]
    plan = request["prepared"]["plan"]["request"]
    result = evidence["result"]
    output = result["output"]
    return {
        "request": request,
        "request_sha256": evidence["request_sha256"],
        "result": result,
        "result_sha256": evidence["result_sha256"],
        "model": {"name": plan["model"], "hash": plan["model_hash"]},
        "resource": {"id": plan["resource_id"], "hash": plan["resource_hash"]},
        "adapter": {"id": plan["adapter"], "version": plan["adapter_version"]},
        "prompt": {"text": plan["prompt"],
                   "sha256": assist_fixture.sha256(canonical(plan["prompt"]))},
        "settings": {"values": plan["settings"],
                     "sha256": assist_fixture.sha256(canonical(plan["settings"]))},
        "output": {"sha256": output["sha256"], "bytes": output["bytes"],
                   "format": output["format"]},
        "samples": evidence["samples"],
    }


KNOWLEDGE_BOUNDARIES = {
    "stores_observed_generation_utility": True,
    "is_not_reviewed_tag_definition": True,
    "is_not_image_knowledge": True,
    "is_not_training_utility": True,
    "is_not_community_usage": True,
    "system_knowledge_write": False,
    "universal_good_tag_score": False,
    "no_exact_replay_claim_from_identity_match": True,
}


def list_results(root: Path, scope: dict | None = None) -> dict:
    """Read-only inventory of recorded results with a saved request."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    records = _records(store.load())
    _check_scope(store.load(), scope)
    in_scope, excluded = [], []
    for record in records:
        if record.get("library_role") in fixture.EXCLUDED_ROLES:
            excluded.append({
                "id": record["id"],
                "reason": "Local Only or unclassified library is outside ordinary agent scope.",
            })
            continue
        evidence = record["evidence"]
        plan = evidence["request"]["prepared"]["plan"]["request"]
        in_scope.append({
            "id": record["id"],
            "result_id": evidence["result"]["result_id"],
            "request_id": evidence["request"]["request_id"],
            "request_sha256": evidence["request_sha256"],
            "result_sha256": evidence["result_sha256"],
            "model_hash": plan["model_hash"],
            "adapter": {"id": plan["adapter"], "version": plan["adapter_version"]},
            "evidence_freshness": evidence["evidence_freshness"],
            "sample_size": evidence["samples"]["count"],
            "already_recorded": record.get(LEARNING_FIELD) is not None,
        })
    result = {
        "schema_version": 1, "tool": "organizer.generation.list_results",
        "source_synthetic": True, "in_scope": in_scope, "scope_excluded": excluded,
        "scope": _binding(scope), "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Listing changed the store.")
    return result


def show_evidence(root: Path, result_id: str, scope: dict | None = None) -> dict:
    """Show the exact saved request and generated result evidence. Read-only."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    loaded = store.load()
    _check_scope(loaded, scope)
    record = _find(_records(loaded), result_id)
    evidence = record["evidence"]
    result = {
        "schema_version": 1, "tool": "organizer.generation.show_evidence",
        "source_synthetic": True,
        "result_id": evidence["result"]["result_id"],
        "request_id": evidence["request"]["request_id"],
        "evidence": evidence,
        "request_sha256": evidence["request_sha256"],
        "result_sha256": evidence["result_sha256"],
        "guarantees": {
            "saved_request_shown_exactly": True,
            "generated_result_shown_exactly": True,
            "no_bytes_reread": True,
            "no_generator_executed": True,
            "no_exact_replay_claim": True,
        },
        "scope": _binding(scope), "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Evidence read changed the store.")
    return result


def record_outcome(root: Path, result_id: str, outcome: str, reasons=None,
                   review_note: str = "", scope: dict | None = None) -> dict:
    """Build a reviewed outcome learning proposal. Strictly read-only."""
    if outcome not in fixture.OUTCOMES:
        raise InvalidOutcome("Outcome must be one of useful, failed or mixed.")
    if not isinstance(review_note, str):
        raise InvalidOutcome("A review note must be a string.")
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    loaded = store.load()
    _check_scope(loaded, scope)
    record = _find(_records(loaded), result_id)
    evidence = record["evidence"]
    normalized = _reasons(outcome, reasons)
    learning = {
        "schema_version": 1,
        "outcome": outcome,
        "reasons": normalized,
        "review_note": review_note,
        "lineage": _lineage(evidence),
        "assessment": {
            "sample_size": evidence["samples"]["count"],
            "uncertainty": _uncertainty(evidence["samples"], evidence["evidence_freshness"]),
            "version": evidence["schema_version"],
            "source_revision": evidence["source_revision"],
            "freshness": evidence["evidence_freshness"],
            "captured_at": evidence["captured_at"],
        },
        "knowledge_boundaries": dict(KNOWLEDGE_BOUNDARIES),
        "review": {
            "reviewer": "agent-reviewed",
            "apply_tool": "organizer.generation.apply_approved",
            "source_synthetic": True,
        },
    }
    current = record.get(LEARNING_FIELD)
    changes = [] if current == learning else [{
        "record_id": record["id"], "field": LEARNING_FIELD,
        "old": current, "new": learning,
    }]
    _guard_diff(changes)
    binding = _binding(scope)
    approval_token = hashlib.sha256(
        assist_fixture.canonical({"changes": changes, "scope": binding})).hexdigest()
    result = {
        "schema_version": 1,
        "tool": "organizer.generation.record_outcome",
        "source_synthetic": True,
        "result_id": evidence["result"]["result_id"],
        "request_id": evidence["request"]["request_id"],
        "request_sha256": evidence["request_sha256"],
        "result_sha256": evidence["result_sha256"],
        "outcome": outcome,
        "reasons": normalized,
        "learning": learning,
        "knowledge_boundaries": dict(KNOWLEDGE_BOUNDARIES),
        "system_knowledge_writes": [],
        "forbidden_fields": sorted(FORBIDDEN_FIELDS),
        "approved_diff": changes,
        "approval_token": approval_token,
        "scope": binding,
        "expected_fingerprints": store.fingerprints(),
        "store_digest_before": before,
        "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Proposal phase changed the store.")
    return result
