"""ASSIST-08 reproducibility explanation and approval-gated variation drafts.

Reuses GEN-05 saved-request model/input-reference readiness, GEN-08 recorded
recipe fields and MOD-01 exact admitted resource identity. Every comparison is
read-only; an accepted substitution creates a separate variation draft only
after exact approval, preserving the original saved request and receipt.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from assist05 import fixture as assist_fixture

from . import fixture
from .store import StoreError, VariationDraftStore

FIELDS = ("model", "companion", "loras", "engine", "seed", "settings", "input_reference")
SETINGS_KEYS = ("steps", "cfg_scale", "sampler", "scheduler", "width", "height")


class Assist08Error(RuntimeError):
    pass


def _load(root: Path, name: str) -> dict:
    return json.loads((root / name).read_bytes().decode("utf-8"))


def _admitted(root: Path) -> dict:
    return _load(root, "admitted_resources.json")


def _requests(root: Path) -> list[dict]:
    return _load(root, "requests.json")["requests"]


def _receipts(root: Path) -> dict:
    return _load(root, "receipts.json")["receipts"]


def _scope(root: Path, scope: dict | None) -> dict:
    live = fixture.load_scope(root)
    binding = {key: live[key] for key in assist_fixture.SCOPE_KEYS}
    if scope is not None and any(scope.get(key) != value for key, value in binding.items()):
        raise Assist08Error("The selected scope does not match the live scope. Nothing was written.")
    if fixture.session_expired(live):
        raise Assist08Error("The selected approval session expired. Nothing was written.")
    if live.get("cancelled"):
        raise Assist08Error("The user cancelled this review. Nothing was written.")
    return binding


def _resource_match(root: Path, recorded: Any, role: str, field: str) -> dict:
    """Compare a recorded resource field with MOD-01 exact admitted resources."""
    if recorded is None or recorded == "" or recorded == [] or recorded == {}:
        return {"field": field, "status": "missing_evidence", "recorded": recorded,
                "reason": f"No recorded {field} identity was preserved in the saved request.",
                "next_step": "Inspect the original Generate request or saved receipt before claiming reproducibility."}

    if isinstance(recorded, list):
        if role == "lora":
            results = [_one_resource(root, item, "lora", field) for item in recorded]
            statuses = {r["status"] for r in results}
            merged = "exact_match" if statuses == {"exact_match"} else (
                "ambiguous" if "ambiguous" in statuses else (
                    "missing_evidence" if "missing_evidence" in statuses else "substitution_candidate"))
            return {"field": field, "status": merged, "recorded": recorded, "items": results,
                    "reason": "Per-LoRA identity comparison against admitted resources.",
                    "next_step": "Resolve each non-exact LoRA before claiming an exact replay."}
        return {"field": field, "status": "missing_evidence", "recorded": recorded,
                "reason": "Unsupported recorded list shape.", "next_step": "Inspect the saved request."}
    return _one_resource(root, recorded, role, field)


def _one_resource(root: Path, recorded: Any, role: str, field: str) -> dict:
    if not isinstance(recorded, dict):
        return {"field": field, "status": "missing_evidence", "recorded": recorded,
                "reason": "Recorded resource is not a structured identity.",
                "next_step": "Inspect the saved request."}
    resources = [r for r in _admitted(root)["resources"]
                 if r.get("role") == role and r.get("admitted") is True and r.get("verification") == "verified"]
    rid = recorded.get("resource_id")
    name = recorded.get("name")
    compat = recorded.get("compat_class")
    if isinstance(rid, str) and rid.startswith("sha256:"):
        exact = [r for r in resources if r["resource_id"] == rid]
        if len(exact) == 1:
            return {"field": field, "status": "exact_match", "recorded": recorded,
                    "resource_id": rid, "name": exact[0].get("name"),
                    "evidence": ["MOD-01:admitted_exact_resource_id", "MOD-01:verified"]}
        if len(exact) > 1:
            return {"field": field, "status": "ambiguous", "recorded": recorded,
                    "reason": "Conflicting admitted identities for the same exact resource ID.",
                    "next_step": "Resolve the resource registry before any replay."}
        candidates = [r for r in resources
                      if r.get("substitution_eligible") is True
                      and (compat is None or r.get("compat_class") == compat)
                      and r.get("family") == recorded.get("family", compat)]
        if len(candidates) == 1:
            c = candidates[0]
            return {"field": field, "status": "substitution_candidate", "recorded": recorded,
                    "candidate_resource_id": c["resource_id"], "candidate_name": c.get("name"),
                    "candidate_role": role, "compat_class": c.get("compat_class"),
                    "reason": "Recorded exact resource ID is not admitted; one admitted same-family resource is available as a substitution.",
                    "next_step": "Accept the substitution explicitly to create a separate variation draft; never claim an exact replay."}
        if len(candidates) > 1:
            return {"field": field, "status": "ambiguous", "recorded": recorded,
                    "candidate_resource_ids": [c["resource_id"] for c in candidates],
                    "reason": "Multiple admitted same-family resources could substitute; no exact identity is established.",
                    "next_step": "Select one exact admitted resource ID before proposing a variation."}
        return {"field": field, "status": "missing_evidence", "recorded": recorded,
                "reason": "Recorded exact resource ID is not admitted and no compatible admitted substitute exists.",
                "next_step": "Admit the exact recorded resource or supply a valid substitute."}
    if isinstance(name, str) and name:
        named = [r for r in resources if r.get("name") == name]
        if len(named) > 1:
            return {"field": field, "status": "ambiguous", "recorded": recorded,
                    "candidate_resource_ids": [r["resource_id"] for r in named],
                    "reason": "GEN-05: the recorded name matches multiple admitted identities; no filename or name heuristic can resolve it.",
                    "next_step": "Select one exact resource ID before claiming reproducibility."}
        if len(named) == 1:
            c = named[0]
            return {"field": field, "status": "substitution_candidate", "recorded": recorded,
                    "candidate_resource_id": c["resource_id"], "candidate_name": c.get("name"),
                    "candidate_role": role, "compat_class": c.get("compat_class"),
                    "reason": "Name-only resolution is not an exact MOD-01 identity; one admitted resource matches the name.",
                    "next_step": "Accept the named substitute explicitly to create a separate variation draft."}
        return {"field": field, "status": "missing_evidence", "recorded": recorded,
                "reason": "GEN-05: the recorded name resolves to no admitted resource.",
                "next_step": "Restore the exact model identity or choose an admitted resource explicitly."}
    return {"field": field, "status": "missing_evidence", "recorded": recorded,
            "reason": "No exact resource ID or name was recorded.",
            "next_step": "Inspect the saved request before claiming reproducibility."}


def _compare_engine(root: Path, recorded: Any) -> dict:
    base = _resource_match(root, recorded, "engine", "engine")
    if base["status"] == "exact_match" and isinstance(recorded, dict):
        engines = [r for r in _admitted(root)["resources"] if r.get("role") == "engine"]
        exact = [r for r in engines if r["resource_id"] == recorded["resource_id"]]
        if exact and exact[0].get("engine_version") != recorded.get("engine_version"):
            return {"field": "engine", "status": "substitution_candidate", "recorded": recorded,
                    "candidate_resource_id": exact[0]["resource_id"],
                    "candidate_name": exact[0].get("name"),
                    "reason": "Recorded engine version differs from the admitted runtime version.",
                    "next_step": "Accept the engine version substitution explicitly as a variation draft."}
    return base


def _compare_seed(recorded: Any) -> dict:
    if isinstance(recorded, bool) or recorded is None or recorded == "":
        return {"field": "seed", "status": "missing_evidence", "recorded": recorded,
                "reason": "No recorded seed was preserved; exact replay cannot be asserted.",
                "next_step": "Read the saved request or receipt for the exact seed."}
    if isinstance(recorded, int) and recorded >= 0:
        return {"field": "seed", "status": "exact_match", "recorded": recorded,
                "evidence": ["GEN-08:recorded_seed"]}
    return {"field": "seed", "status": "missing_evidence", "recorded": recorded,
            "reason": "Recorded seed is malformed.", "next_step": "Inspect the saved request."}


def _compare_settings(root: Path, recorded: Any) -> dict:
    admitted = _admitted(root).get("admitted_settings") or {}
    if not isinstance(recorded, dict) or not recorded:
        return {"field": "settings", "status": "missing_evidence", "recorded": recorded,
                "reason": "No recorded generation settings were preserved.",
                "next_step": "Read the saved request or receipt for the exact settings."}
    missing = [key for key in SETINGS_KEYS if key not in recorded]
    if missing:
        return {"field": "settings", "status": "missing_evidence", "recorded": recorded,
                "missing_keys": missing,
                "reason": "Incomplete recorded settings: " + ", ".join(missing) + ".",
                "next_step": "Recover the missing settings from the saved request before claiming exactness."}
    differences = {key: {"recorded": recorded[key], "admitted": admitted[key]}
                   for key in SETINGS_KEYS if key in admitted and recorded[key] != admitted[key]}
    if recorded == admitted:
        return {"field": "settings", "status": "exact_match", "recorded": recorded,
                "evidence": ["GEN-08:recorded_settings", "MOD-01:admitted_settings"]}
    return {"field": "settings", "status": "substitution_candidate", "recorded": recorded,
            "differences": differences,
            "reason": "Recorded settings differ from the admitted runtime settings.",
            "next_step": "Accept the settings substitution explicitly to create a separate variation draft."}


def _compare_input_reference(root: Path, recorded: Any) -> dict:
    if recorded is None or recorded == {}:
        return {"field": "input_reference", "status": "missing_evidence", "recorded": recorded,
                "reason": "GEN-05: no saved input-reference identity was recorded.",
                "next_step": "Select a local PNG to compare before claiming an exact source match."}
    if not isinstance(recorded, dict):
        return {"field": "input_reference", "status": "missing_evidence", "recorded": recorded,
                "reason": "Malformed input reference.", "next_step": "Inspect the saved request."}
    known = _admitted(root).get("input_references") or []
    exact = [r for r in known if r.get("sha256") == recorded.get("sha256")]
    if exact:
        return {"field": "input_reference", "status": "exact_match", "recorded": recorded,
                "evidence": ["GEN-05:exact_saved_input_reference"]}
    return {"field": "input_reference", "status": "missing_evidence", "recorded": recorded,
            "reason": "GEN-05: saved input reference cannot be verified against admitted evidence.",
            "next_step": "Compare a selected local PNG through GEN-05 before claiming an exact replay."}


def _compare(root: Path, request: dict) -> list[dict]:
    return [
        _resource_match(root, request.get("model"), "checkpoint", "model"),
        _resource_match(root, request.get("companion"), "companion", "companion"),
        _resource_match(root, request.get("loras"), "lora", "loras"),
        _compare_engine(root, request.get("engine")),
        _compare_seed(request.get("seed")),
        _compare_settings(root, request.get("settings")),
        _compare_input_reference(root, request.get("input_reference")),
    ]


def _substitutions(comparisons: list[dict]) -> list[dict]:
    options = []
    for row in comparisons:
        if row["status"] == "substitution_candidate":
            if "candidate_resource_id" in row:
                options.append({"field": row["field"], "resource_id": row["candidate_resource_id"],
                                "name": row.get("candidate_name"), "reason": row["reason"]})
            elif row["field"] == "settings":
                options.append({"field": "settings", "admitted": _SETTINGS_REPLACE, "reason": row["reason"]})
    return options


_SETTINGS_REPLACE = "admitted_settings"


def _verdict(comparisons: list[dict]) -> tuple[str, dict]:
    statuses = {row["status"] for row in comparisons}
    missing = [row["field"] for row in comparisons if row["status"] == "missing_evidence"]
    ambiguous = [row["field"] for row in comparisons if row["status"] == "ambiguous"]
    subs = [row["field"] for row in comparisons if row["status"] == "substitution_candidate"]
    if missing:
        verdict = "missing_evidence"
        explanation = ("Exact reproducibility cannot be established: " + ", ".join(missing)
                       + " lacks recorded or admitted evidence. Missing evidence is never treated as a negative match or a substitution.")
    elif ambiguous:
        verdict = "ambiguous"
        explanation = ("Exact reproducibility is ambiguous: " + ", ".join(ambiguous)
                       + " has multiple admitted identities or candidates. Resolve the exact identity before any replay.")
    elif subs:
        verdict = "substitution_required"
        explanation = ("This request is not exactly reproducible: " + ", ".join(subs)
                       + " requires an explicit substitution. Accepting one creates a separate variation draft and preserves the original.")
    else:
        verdict = "exact_reproducible"
        explanation = ("Exact reproducibility is supported: recorded model, companion, LoRA, engine, seed, settings and input reference "
                       "all match admitted resources and settings. No substitution is needed and nothing was written.")
    return verdict, {"missing_evidence": missing, "ambiguous": ambiguous, "substitution_fields": subs}


def _clean_explain(root: Path, request: dict, scope: dict, fp: dict) -> dict:
    comparisons = _compare(root, request)
    verdict, groups = _verdict(comparisons)
    lines = []
    for row in comparisons:
        lines.append(f"{row['field']}: {row['status']}: {row.get('reason', 'Exact admitted identity match.')}")
    if groups["missing_evidence"]:
        summary = ("Exact reproducibility cannot be established: " + ", ".join(groups["missing_evidence"])
                   + " lacks recorded or admitted evidence. Missing evidence is never treated as a negative match or a substitution.")
    elif groups["ambiguous"]:
        summary = ("Exact reproducibility is ambiguous: " + ", ".join(groups["ambiguous"])
                   + " has multiple admitted identities or candidates. Resolve the exact identity before any replay.")
    elif groups["substitution_fields"]:
        summary = ("This request is not exactly reproducible: " + ", ".join(groups["substitution_fields"])
                   + " requires an explicit substitution. Accepting one creates a separate variation draft and preserves the original.")
    else:
        summary = ("Exact reproducibility is supported: recorded model, companion, LoRA, engine, seed, settings and input reference "
                   "all match admitted resources and settings. No substitution is needed and nothing was written.")
    return {
        "request_id": request["request_id"],
        "receipt_id": request["receipt_id"],
        "case": request.get("case"),
        "verdict": verdict,
        "exact_match": verdict == "exact_reproducible",
        "reproducible": verdict == "exact_reproducible",
        "field_comparisons": comparisons,
        **groups,
        "substitutions": _substitutions(comparisons),
        "evidence_sources": ["GEN-05:saved-request-readiness", "GEN-08:recorded-recipe", "MOD-01:exact-admitted-resource-identity"],
        "explanation": [summary] + lines,
        "manual_next_step": ("Review the original saved request and admitted resources in Generate before any submission."
                             if verdict != "exact_reproducible" else "No substitution required; user confirmation is still required before submission."),
        "request_sha256": fp["request_sha256"],
        "receipt_sha256": fp["receipt_sha256"],
        "source_fingerprint": fp["source_fingerprint"],
        "scope_binding": scope,
        "write_count": 0,
    }


def explain(root: Path, request_id: str, scope: dict | None = None) -> dict:
    root = Path(root).resolve()
    binding = _scope(root, scope)
    request = next((r for r in _requests(root) if r["request_id"] == request_id), None)
    if request is None:
        raise Assist08Error("Unknown generation request id")
    fp = fixture.request_fingerprint(root, request_id)
    fp["source_fingerprint"] = fixture.source_fingerprint(root)
    return _clean_explain(root, request, binding, fp)


def list_requests(root: Path, scope: dict | None = None) -> dict:
    root = Path(root).resolve()
    binding = _scope(root, scope)
    fp = fixture.source_fingerprint(root)
    rows = []
    for request in _requests(root):
        rf = fixture.request_fingerprint(root, request["request_id"])
        rf["source_fingerprint"] = fp
        info = _clean_explain(root, request, binding, rf)
        rows.append({"request_id": request["request_id"], "receipt_id": request["receipt_id"],
                     "case": request.get("case"), "verdict": info["verdict"],
                     "exact_match": info["exact_match"],
                     "missing_evidence": info["missing_evidence"], "ambiguous": info["ambiguous"],
                     "substitution_fields": info["substitution_fields"]})
    return {"requests": rows, "source_fingerprint": fp, "scope_binding": binding, "write_count": 0}


def preview(root: Path, request_id: str, substitution: Any, scope: dict | None = None) -> dict:
    root = Path(root).resolve()
    binding = _scope(root, scope)
    info = explain(root, request_id, binding)
    if info["verdict"] == "exact_reproducible":
        raise Assist08Error("No substitution needed: this recipe is exactly reproducible. Nothing was written.")
    if info["verdict"] in ("missing_evidence", "ambiguous"):
        raise Assist08Error("Cannot propose a substitution from missing or ambiguous evidence. Nothing was written.")

    sub = substitution if isinstance(substitution, dict) else {"resource_id": substitution}
    if "field" not in sub and "resource_id" in sub:
        matches = [s for s in info["substitutions"] if s.get("resource_id") == sub["resource_id"]]
        if len(matches) != 1:
            raise Assist08Error("Accepted substitution is not an offered admitted candidate. Nothing was written.")
        sub = dict(matches[0])
    field = sub.get("field")
    offered = [s for s in info["substitutions"] if s.get("field") == field]
    if len(offered) != 1 or (sub.get("resource_id") and sub["resource_id"] != offered[0].get("resource_id")):
        raise Assist08Error("Accepted substitution is not an offered admitted candidate. Nothing was written.")

    request = next(r for r in _requests(root) if r["request_id"] == request_id)
    store = VariationDraftStore(root)
    state = store.load()
    draft_id = f"var-{request_id}-{len(state['drafts']) + 1}"
    recorded = request.get(field)
    old_id = recorded.get("resource_id") if isinstance(recorded, dict) else None
    substitution_record = {
        "field": field, "from": old_id, "to": offered[0]["resource_id"],
        "name": offered[0].get("name"), "reason": offered[0]["reason"],
        "accepted_by_user": True,
    }
    recipe = deepcopy(request)
    if field == "model":
        recipe["model"] = {"name": offered[0].get("name"), "resource_id": offered[0]["resource_id"],
                           "compat_class": recorded.get("compat_class") if isinstance(recorded, dict) else None,
                           "readiness": "accepted_substitution"}
    elif field == "engine":
        recipe["engine"] = {"name": offered[0].get("name"), "resource_id": offered[0]["resource_id"],
                            "engine_version": _admitted_engine_version(root, offered[0]["resource_id"])}
    elif field == "settings":
        recipe["settings"] = deepcopy(_admitted(root)["admitted_settings"])
    else:
        recipe[field] = {"name": offered[0].get("name"), "resource_id": offered[0]["resource_id"]}

    draft = {
        "draft_id": draft_id, "kind": "variation_draft",
        "parent_request_id": request_id, "parent_receipt_id": request["receipt_id"],
        "parent_request_sha256": info["request_sha256"], "parent_receipt_sha256": info["receipt_sha256"],
        "substitutions": [substitution_record], "recipe": recipe,
        "lineage": {
            "origin": "assist08.variation_draft",
            "source_request_id": request_id, "source_receipt_id": request["receipt_id"],
            "original_preserved": True, "reproducibility_verdict": info["verdict"],
            "admitted_resource_ids": [offered[0]["resource_id"]],
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "effects": {"variation_draft_only": True, "generation_submit": False,
                    "training_job": False, "install": False, "overwrite_original": False},
    }
    approved_diff = {"op": "create_variation_draft", "draft_id": draft_id,
                      "parent_request_id": request_id, "parent_receipt_id": request["receipt_id"],
                      "substitutions": [substitution_record], "store_path": "reproducibility_store.json"}
    expected_fingerprints = {
        "request_sha256": info["request_sha256"], "receipt_sha256": info["receipt_sha256"],
        "source_fingerprint": info["source_fingerprint"], "store_digest": store.store_digest(),
    }
    token_body = {"approved_diff": approved_diff, "scope": binding,
                  "expected_fingerprints": expected_fingerprints, "write_count": 1}
    approval_token = fixture.sha256(token_body)
    application = {"application_key": fixture.sha256({"draft_id": draft_id, "scope": binding,
                                                     "expected_fingerprints": expected_fingerprints}),
                    "draft_id": draft_id, "approval_token": approval_token,
                    "effects": draft["effects"], "source_fingerprint": info["source_fingerprint"]}
    return {"tool": "organizer.generation.reproducibility_preview", "state": "ok",
            "request_id": request_id, "draft": draft, "approved_diff": approved_diff,
            "approval_token": approval_token, "expected_fingerprints": expected_fingerprints,
            "application": application, "scope": binding, "effects": draft["effects"],
            "original_preserved": True, "write_count": 0}


def _admitted_engine_version(root: Path, resource_id: str) -> str:
    for r in _admitted(root)["resources"]:
        if r["resource_id"] == resource_id:
            return r.get("engine_version", "")
    return ""


def apply_approved(root: Path, proposal: dict, approval: str, scope: dict | None = None,
                   fault_id=None) -> dict:
    root = Path(root).resolve()
    binding = _scope(root, scope)
    store = VariationDraftStore(root)
    try:
        outcome = store.apply(
            proposal["draft"], proposal["application"], approval=approval, scope=binding,
            source_fingerprint=proposal["expected_fingerprints"]["source_fingerprint"],
            expected_fingerprints=proposal["expected_fingerprints"], fault_id=fault_id)
    except StoreError as exc:
        return {"tool": "organizer.generation.reproducibility_apply_approved", "state": "hold",
                "reason": str(exc), "error_type": type(exc).__name__, "write_count": 0,
                "original_preserved": True, "store_digest": store.store_digest()}
    return {"tool": "organizer.generation.reproducibility_apply_approved", "state": "ok",
            "original_preserved": True, **outcome}


def reopen(root: Path) -> dict:
    """Reopen the canonical store fresh and verify every variation draft's lineage."""
    root = Path(root).resolve()
    store = VariationDraftStore(root)
    state = store.reopen()
    requests = {r["request_id"]: r for r in _requests(root)}
    receipts = _receipts(root)
    fp = fixture.source_fingerprint(root)
    verified = True
    for draft in state["drafts"]:
        parent = requests.get(draft["parent_request_id"])
        receipt = receipts.get(draft["parent_receipt_id"])
        if parent is None or receipt is None:
            verified = False
            continue
        if (fixture.sha256(parent) != draft["parent_request_sha256"]
                or fixture.sha256(receipt) != draft["parent_receipt_sha256"]
                or receipt["request_id"] != draft["parent_request_id"]
                or receipt["request_sha256"] != draft["parent_request_sha256"]):
            verified = False
    return {"tool": "organizer.generation.reproducibility_reopen", "state": "ok",
            "store_digest": state["store_digest"], "drafts": state["drafts"],
            "applications": state["applications"], "lineage_verified": verified,
            "original_preserved": True, "source_fingerprint": fp, "write_count": 0}


def undo(root: Path) -> dict:
    root = Path(root).resolve()
    store = VariationDraftStore(root)
    try:
        result = store.undo()
    except StoreError as exc:
        return {"tool": "organizer.generation.reproducibility_undo", "state": "hold",
                "reason": str(exc), "error_type": type(exc).__name__, "write_count": 0,
                "original_preserved": True, "store_digest": store.store_digest()}
    return {"tool": "organizer.generation.reproducibility_undo", "state": "ok",
            "result": result, "original_preserved": True, "write_count": 1}
