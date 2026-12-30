"""Review evidence into bounded, editable Character/Outfit setup proposals.

Read-only. Every candidate is attributed to one reviewed owner in one
user-selected scope. Generated pixels/prompts, popularity, stale/unreviewed
rows, Local Only libraries and image-wide co-occurrence are excluded from
support and reported separately. Absent evidence is reported as a gap, never
as a negative fact.

The approved diff is written only by assist05.store.RecordStore.apply.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from pathlib import Path

from assist05 import fixture as assist_fixture
from assist05.proposals import _binding, _check_scope
from assist05.store import RecordStore

from . import fixture

EVIDENCE_FILE = "reviewed_evidence.json"
FIELDS = ("identity_traits", "outfit_items", "description", "scene", "pose", "style")
LIST_FIELDS = {"identity_traits", "outfit_items"}


def _evidence(root: Path) -> dict:
    value = json_loads((Path(root).resolve() / EVIDENCE_FILE).read_bytes())
    if type(value) is not dict or value.get("schema_version") != 1:
        raise ValueError("Invalid reviewed-evidence scope.")
    if type(value.get("rows")) is not list:
        raise ValueError("Reviewed-evidence rows must be a list.")
    return value


def json_loads(raw: bytes) -> object:
    import json
    return json.loads(raw.decode("utf-8"))


def _exclusion(row: dict, scope: dict) -> str | None:
    binding = _binding(scope)
    if row.get("origin") in fixture.NON_KNOWLEDGE_ORIGINS:
        return "non_knowledge_origin:" + str(row["origin"])
    if row.get("origin") != fixture.ADMITTED_ORIGIN:
        return "not_reviewed_image_origin"
    if row.get("state") != fixture.ADMITTED_STATE:
        return "not_reviewed_state:" + str(row.get("state"))
    if row.get("library_role") in fixture.EXCLUDED_ROLES:
        return "library_outside_scope:" + str(row.get("library_role"))
    if row.get("library_role") not in fixture.ELIGIBLE_ROLES:
        return "ineligible_library_role:" + str(row.get("library_role"))
    if row.get("library_id") != binding["library_id"]:
        return "library_not_selected"
    if row.get("cohort_id") != binding["cohort_id"]:
        return "cohort_not_selected"
    return None


def admit(root: Path, scope: dict | None = None) -> dict:
    """Partition rows into owner-attributed support, image-wide context and exclusions."""
    scope = scope or assist_fixture.load_scope(root)
    store = RecordStore(root)
    _check_scope(store.load(), scope)
    evidence = _evidence(root)
    admitted, image_wide, excluded = [], [], []
    reasons: dict[str, int] = defaultdict(int)
    for row in evidence["rows"]:
        reason = _exclusion(row, scope)
        if reason:
            excluded.append({"image_id": row.get("image_id"), "reason": reason})
            reasons[reason] += 1
            continue
        if not isinstance(row.get("owner_id"), str) or not row["owner_id"].strip():
            image_wide.append({
                "image_id": row["image_id"], "field": row.get("field"),
                "text": row.get("text"), "source_type": row.get("source_type"),
                "attribution": "image-wide only; never counted as owner support",
            })
            continue
        admitted.append(row)
    return {
        "admitted": admitted,
        "image_wide": image_wide,
        "excluded": excluded,
        "exclusion_reasons": dict(sorted(reasons.items())),
        "scope": _binding(scope),
    }


def list_owners(root: Path, scope: dict | None = None) -> dict:
    """Read-only inventory of in-scope canonical Character/Outfit records."""
    store = RecordStore(root)
    before = store.store_digest()
    scope = scope or assist_fixture.load_scope(root)
    records = store.load()
    _check_scope(records, scope)
    partition = admit(root, scope)
    owners = []
    for record in records:
        if record.get("record_kind") not in ("character", "outfit"):
            continue
        mine = [row for row in partition["admitted"] if row["owner_id"] == record["id"]]
        owners.append({
            "id": record["id"], "record_kind": record["record_kind"],
            "name": record["name"],
            "eligible_images": len({row["image_id"] for row in mine}),
            "reviewed_rows": len(mine),
            "fields_with_evidence": sorted({row["field"] for row in mine}),
        })
    result = {
        "schema_version": 1, "tool": "organizer.setup.list_owners",
        "source_synthetic": True, "owners": owners,
        "image_wide_context_count": len(partition["image_wide"]),
        "excluded_evidence_count": len(partition["excluded"]),
        "scope": _binding(scope), "write_count": 0,
    }
    if store.store_digest() != before:
        raise RuntimeError("Proposal phase changed the store.")
    return result


def _normalize(text: str) -> str:
    return " ".join(str(text).split()).casefold()


def _candidate(rowset: list[dict], field: str, eligible: int) -> list[dict]:
    buckets: dict[str, list[dict]] = defaultdict(list)
    for row in rowset:
        if row.get("field") == field and isinstance(row.get("text"), str) and row["text"].strip():
            buckets[_normalize(row["text"])].append(row)
    result = []
    for rows in buckets.values():
        images = sorted({row["image_id"] for row in rows})
        primary = rows[0]["text"]
        texts = sorted({row["text"] for row in rows}, key=lambda value: (value != primary, value))
        result.append({
            "text": texts[0],
            "source_types": sorted({row["source_type"] for row in rows}),
            "supporting_images": len(images),
            "eligible_images": eligible,
            "examples": images[:5],
            "selected": False,
        })
    result.sort(key=lambda row: (-row["supporting_images"], row["text"]))
    return result


def _selection(texts: list[dict], wanted: list[str] | None) -> list[str]:
    if wanted is None:
        return [texts[0]["text"]] if texts else []
    normalized = {_normalize(text): text for text in wanted}
    return [row["text"] for row in texts if _normalize(row["text"]) in normalized]


def build_proposal(root: Path, owner_id: str, scope: dict | None = None,
                   selection: dict | None = None) -> dict:
    """Build one owner's candidate setup. Strictly read-only; zero writes."""
    store = RecordStore(root)
    before = store.store_digest()
    records = store.load()
    scope = scope or assist_fixture.load_scope(root)
    _check_scope(records, scope)
    record = next((item for item in records if item.get("id") == owner_id), None)
    if record is None or record.get("record_kind") not in ("character", "outfit"):
        raise ValueError("Choose a canonical Character or Outfit for a setup proposal.")
    partition = admit(root, scope)
    mine = [row for row in partition["admitted"] if row["owner_id"] == owner_id]
    eligible = len({row["image_id"] for row in mine})

    candidates: dict[str, list[dict]] = {}
    selected: dict[str, list[str]] = {}
    for field in FIELDS:
        rows = _candidate(mine, field, eligible)
        candidates[field] = rows
        chosen = _selection(rows, (selection or {}).get(field))
        selected[field] = chosen
        for row in rows:
            row["selected"] = row["text"] in chosen

    conflicts = []
    for field in FIELDS:
        variants = [row for row in candidates[field] if row["supporting_images"] > 0]
        if len(variants) > 1:
            conflicts.append({
                "field": field,
                "status": "conflicting_variants",
                "variants": [{"text": row["text"], "supporting_images": row["supporting_images"]}
                             for row in variants],
                "guidance": "Select one variant; conflicting text is never merged into confirmed knowledge.",
            })

    gaps = []
    for field in FIELDS:
        if not candidates[field]:
            gaps.append({
                "field": field, "supporting_images": 0, "eligible_images": eligible,
                "status": "gap", "absent_is_not_negative": True,
                "guidance": "No reviewed evidence for this owner and field; absence is not a negative claim.",
            })

    changes = []
    for field in FIELDS:
        target = fixture.RECORD_FIELD[field]
        current_value = record.get(target)
        if field in LIST_FIELDS:
            new_value = list(selected[field])
        else:
            new_value = " ".join(selected[field]).strip()
        if new_value == current_value or (not new_value and not current_value):
            continue
        changes.append({
            "record_id": owner_id, "field": target,
            "old": current_value, "new": new_value,
            "candidate_field": field,
        })

    # Reuse the ASSIST-05 binding: the token commits to the exact diff and the
    # user-selected library/cohort/destination/session together.
    binding = _binding(scope)
    approval_token = hashlib.sha256(
        assist_fixture.canonical({"changes": changes, "scope": binding})).hexdigest()

    result = {
        "schema_version": 1,
        "tool": "organizer.setup.propose",
        "source_synthetic": True,
        "owner": {"id": owner_id, "record_kind": record["record_kind"], "name": record["name"]},
        "eligible_images": eligible,
        "identity_traits": candidates["identity_traits"],
        "outfit_items": candidates["outfit_items"],
        "description_excerpts": candidates["description"],
        "optional": {
            "scene": candidates["scene"], "pose": candidates["pose"], "style": candidates["style"],
        },
        "editable_selections": selected,
        "gaps": gaps,
        "conflicts": conflicts,
        "image_wide_context": partition["image_wide"],
        "excluded_evidence": partition["excluded"],
        "exclusion_reasons": partition["exclusion_reasons"],
        "evidence_boundaries": {
            "supporting_image_count_is_distinct_images": True,
            "eligible_denominator_is_owner_scoped": True,
            "absent_evidence_is_not_negative_evidence": True,
            "generated_pixels_prompts_and_popularity_excluded": True,
            "image_wide_occurrence_not_attributed_to_owner": True,
            "authored_owner_text_is_not_image_support": True,
        },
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
