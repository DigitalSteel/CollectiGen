"""Evidence-backed tag and description judgments with separate decisions."""
from __future__ import annotations

from pathlib import Path

from . import fixture, provider as provider_mod
from .store import RecordStore, ScopeMismatch, SessionExpired


# Local Only and unclassified libraries are outside ordinary agent scope.
IN_SCOPE_ROLES = {"network-shared", "cloud-synced", "removable-archive"}
EXCLUDED_ROLES = {"local-only"}


def _scope(record: dict) -> str:
    role = record.get("library_role")
    if role in IN_SCOPE_ROLES:
        return "in_scope"
    return "excluded"


def _binding(scope: dict) -> dict:
    """The stable, user-selected part of a scope that every action binds to."""
    return {key: scope[key] for key in fixture.SCOPE_KEYS}


def _check_scope(records: list[dict], scope: dict) -> None:
    if fixture.session_expired(scope):
        raise SessionExpired("The selected approval session has expired. Reload, re-select and re-review.")
    binding = _binding(scope)
    if scope.get("session_id") != fixture.SCOPE["session_id"]:
        raise ScopeMismatch("The selected approval session does not match this fixture. Nothing was read or written.")
    record_keys = ("library_id", "cohort_id", "destination_id")
    eligible = [r for r in records if _scope(r) == "in_scope"]
    if not eligible:
        return
    wrong = [r["id"] for r in eligible
             if any(r.get(key) != binding[key] for key in record_keys)]
    if wrong:
        raise ScopeMismatch(
            "Selected library, cohort, destination or session does not bind these records: "
            + ", ".join(sorted(wrong)) + ". Nothing was read or written."
        )


def list_incomplete(root: Path, scope: dict | None = None) -> dict:
    """Read-only listing from a stock client's point of view."""
    records = RecordStore(root).load()
    scope = scope or fixture.load_scope(root)
    _check_scope(records, scope)
    in_scope, excluded = [], []
    for record in records:
        if _scope(record) == "excluded":
            excluded.append({"id": record["id"], "reason": "Local Only library is outside ordinary agent scope."})
            continue
        reasons = []
        if not record.get("tags"):
            reasons.append("missing tag")
        if not str(record.get("description", "")).strip():
            reasons.append("blank description")
        in_scope.append({
            "id": record["id"],
            "library_role": record["library_role"],
            "image_sha256": record["image_sha256"],
            "library_id": record.get("library_id"), "cohort_id": record.get("cohort_id"),
            "destination_id": record.get("destination_id"),
            "static_reasons": reasons or ["no missing or blank field; pixel review still required"],
            "needs_pixel_review": True,
        })
    return {
        "schema_version": 1,
        "tool": "organizer.ingest.list_incomplete",
        "in_scope": in_scope,
        "scope_excluded": excluded,
        "scope": _binding(scope),
        "write_count": 0,
    }


def _field_decision(field: str, record: dict, judgement) -> dict:
    evidence = {
        **judgement.evidence,
        "concept": judgement.concept,
        "confidence": judgement.confidence,
        "features": judgement.features,
        "judgment_reason": judgement.reason,
    }
    base = {"record_id": record["id"], "field": field,
            "image_sha256": record["image_sha256"], "evidence": evidence,
            "library_id": record.get("library_id"), "cohort_id": record.get("cohort_id"),
            "destination_id": record.get("destination_id")}
    if judgement.abstain:
        return {**base, "decision": "abstain", "old": record.get(field),
                "new": None, "reason": "Ambiguous visible identity; abstained on " + field + "."}
    proposed = judgement.tag if field == "tags" else judgement.description
    current = record.get(field)
    normalized_current = [current] if isinstance(current, str) else current
    normalized_proposed = [proposed] if isinstance(proposed, str) else proposed
    if normalized_current == normalized_proposed:
        return {**base, "decision": "skip", "old": current, "new": None,
                "reason": "Current " + field + " already matches the visible pixels."}
    return {**base, "decision": "change", "old": current, "new": proposed,
            "reason": ("Visible pixels support a different " + field
                       + "; proposed replacement is evidence-backed.")}


def build_proposals(root: Path, vision: provider_mod.VisionProvider, harness: str,
                    scope: dict | None = None) -> dict:
    """Return tag and description proposals. Strictly read-only; zero writes."""
    store = RecordStore(root)
    before_digest = store.store_digest()
    records = store.load()
    scope = scope or fixture.load_scope(root)
    _check_scope(records, scope)
    binding = _binding(scope)
    fingerprints = store.fingerprints()

    field_proposals = []
    reviewed, unresolved_records = [], []
    for record in records:
        if _scope(record) == "excluded":
            continue
        image = store.root / record["path"]
        judgement = vision.judge(image)
        reviewed.append({"record_id": record["id"], "concept": judgement.concept,
                         "abstain": judgement.abstain})
        decided = []
        for field in ("tags", "description"):
            decided.append(_field_decision(field, record, judgement))
        field_proposals.extend(decided)
        if all(p["decision"] == "abstain" for p in decided):
            unresolved_records.append(record["id"])

    changes = [{"record_id": p["record_id"], "field": p["field"],
                "old": p["old"], "new": p["new"]}
               for p in field_proposals if p["decision"] == "change"]
    # The approval token binds the exact diff AND the user-selected scope, so
    # neither the fields nor the library/cohort/destination can be swapped in.
    token_input = fixture.canonical({"changes": changes, "scope": binding})
    import hashlib
    approval_token = hashlib.sha256(token_input).hexdigest()

    counts = {
        "reviewed": len(reviewed),
        "changed": sum(p["decision"] == "change" for p in field_proposals),
        "skipped": sum(p["decision"] == "skip" for p in field_proposals),
        "unresolved": sum(p["decision"] == "abstain" for p in field_proposals),
        "unresolved_records": len(unresolved_records),
        "scope_excluded": sum(_scope(r) == "excluded" for r in records),
    }
    result = {
        "schema_version": 1,
        "tool": "organizer.ingest.propose_correction",
        "source_synthetic": True,
        "qualification": provider_mod.qualification_record(vision, harness),
        "reviewed_records": reviewed,
        "field_proposals": field_proposals,
        "approved_diff": changes,
        "approval_token": approval_token,
        "scope": binding,
        "expected_fingerprints": fingerprints,
        "store_digest_before": before_digest,
        "counts": counts,
        "write_count": 0,
    }
    if store.store_digest() != before_digest:
        raise RuntimeError("Proposal phase changed the store.")
    return result
