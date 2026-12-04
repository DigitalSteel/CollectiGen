"""Pure, change-focused review receipts for shipped System Knowledge.

This module deliberately knows nothing about files, Git, user layers, or runtime
authority.  A caller supplies two already-materialized catalogs and optional
review receipts.  The result says which changed records need a human semantic
review; it never promotes a fact or mutates System Knowledge.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any


RECORD_KINDS = ("tag", "character", "outfit", "source")
_COLLECTION_KEYS = {
    "tag": ("tag", "tags"),
    "character": ("character", "characters"),
    "outfit": ("outfit", "outfits"),
    "source": ("source", "sources", "series"),
}
_VOLATILE_REVIEW_KEYS = frozenset(
    {"reviewed_at", "reviewedAt", "review_timestamp", "last_reviewed_at", "lastReviewedAt"}
)
_COMPLETENESS_ASPECTS = (
    "identity", "description", "aliases_search", "relationships_scope",
    "evidence", "training_use",
)
_IMPLICIT_EXTERNAL_ENDPOINT_KINDS = frozenset(
    {"category", "concept", "alias_text", "modifier_role", "modifier_value", "pattern", "constraint", "allowed_dimension_state", "modifier_dimension"}
)


def _canonical(value: Any) -> Any:
    """Return a JSON-safe copy while excluding only known review timestamps."""

    if isinstance(value, Mapping):
        return {
            str(key): _canonical(item)
            for key, item in sorted(value.items(), key=lambda item: str(item[0]))
            if str(key) not in _VOLATILE_REVIEW_KEYS
        }
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, set):
        return sorted((_canonical(item) for item in value), key=_json_key)
    return value


def _json_key(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _fingerprint(value: Any) -> str:
    payload = json.dumps(
        _canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _kind(value: Any) -> str:
    value = str(value or "").strip().lower()
    return {
        "tags": "tag", "characters": "character", "outfits": "outfit",
        "sources": "source", "series": "source", "character_source": "source",
    }.get(value, value)


def _records(catalog: Mapping[str, Any]) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, str]]]:
    result: dict[tuple[str, str], dict[str, Any]] = {}
    issues: list[dict[str, str]] = []
    for kind, keys in _COLLECTION_KEYS.items():
        values: Any = None
        for key in keys:
            if key in catalog:
                values = catalog[key]
                break
        if values is None:
            continue
        if isinstance(values, Mapping):
            iterable = []
            for record_id, value in values.items():
                item = dict(value) if isinstance(value, Mapping) else {"value": value}
                item.setdefault("id", str(record_id))
                iterable.append(item)
        elif isinstance(values, list):
            iterable = values
        else:
            issues.append({"code": "malformed_collection", "kind": kind})
            continue
        for value in iterable:
            if not isinstance(value, Mapping):
                issues.append({"code": "malformed_record", "kind": kind})
                continue
            record_id = str(value.get("id") or "").strip()
            if not record_id:
                issues.append({"code": "missing_id", "kind": kind})
                continue
            key = (kind, record_id)
            if key in result:
                issues.append({"code": "duplicate_id", "kind": kind, "id": record_id})
                continue
            result[key] = _canonical(dict(value))
    return result, issues


def _normalized_identity(value: Any) -> str:
    """Match the stable, whitespace-insensitive lookup surface without guessing meaning."""

    return " ".join(str(value or "").casefold().split())


def _tag_identity_issues(records: Mapping[tuple[str, str], Mapping[str, Any]]) -> list[dict[str, str]]:
    owners: dict[str, set[str]] = defaultdict(set)
    for (kind, record_id), record in records.items():
        if kind != "tag":
            continue
        values = [record.get("display")]
        if isinstance(record.get("aliases"), list):
            values.extend(record["aliases"])
        for value in values:
            identity = _normalized_identity(value)
            if identity:
                owners[identity].add(record_id)
    return [
        {"code": "tag_identity_collision", "identity": identity, "ids": ",".join(sorted(ids))}
        for identity, ids in sorted(owners.items()) if len(ids) > 1
    ]


def _endpoint(value: Any) -> tuple[str, str] | None:
    if not isinstance(value, Mapping):
        return None
    kind = _kind(value.get("kind") or value.get("record_kind") or value.get("entity_kind"))
    record_id = str(value.get("id") or value.get("record_id") or value.get("entity_id") or "").strip()
    return (kind, record_id) if kind and record_id else None


def _external_endpoints(catalog: Mapping[str, Any]) -> tuple[set[tuple[str, str]], list[dict[str, str]]]:
    values = catalog.get("external_endpoints", ())
    if values is None:
        return set(), []
    if isinstance(values, Mapping):
        values = [
            {"kind": key.split(":", 1)[0], "id": key.split(":", 1)[1]}
            for key in values if ":" in str(key)
        ]
    if not isinstance(values, (list, tuple)):
        return set(), [{"code": "malformed_external_endpoints"}]
    result: set[tuple[str, str]] = set()
    issues: list[dict[str, str]] = []
    for index, value in enumerate(values):
        endpoint = _endpoint(value)
        if endpoint is None:
            issues.append({"code": "malformed_external_endpoint", "index": str(index)})
        else:
            result.add(endpoint)
    return result, issues


def _relationship_graph(
    catalog: Mapping[str, Any], records: Mapping[tuple[str, str], dict[str, Any]], external: set[tuple[str, str]],
) -> tuple[dict[tuple[str, str], set[tuple[str, str]]], list[dict[str, str]], dict[tuple[str, str], set[str]], dict[tuple[str, str], list[dict[str, Any]]]]:
    graph: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    relation_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    relation_payloads: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    issues: list[dict[str, str]] = []
    relationships = catalog.get("relationships", ())
    if not isinstance(relationships, list):
        if relationships:
            issues.append({"code": "malformed_relationships"})
        return graph, issues, relation_ids, relation_payloads
    for index, relationship in enumerate(relationships):
        if not isinstance(relationship, Mapping):
            issues.append({"code": "malformed_relationship", "index": str(index)})
            continue
        raw_endpoints = relationship.get("endpoints", ())
        if not isinstance(raw_endpoints, list):
            issues.append({"code": "malformed_relationship_endpoints", "index": str(index)})
            continue
        endpoints = [endpoint for value in raw_endpoints if (endpoint := _endpoint(value))]
        if len(endpoints) != len(raw_endpoints) or len(endpoints) < 2:
            issues.append({"code": "malformed_relationship_endpoint", "index": str(index)})
            continue
        relationship_id = str(relationship.get("id") or f"relationship:{index}")
        for endpoint in endpoints:
            if endpoint in records:
                relation_ids[endpoint].add(_fingerprint(relationship))
                relation_payloads[endpoint].append(_canonical(dict(relationship)))
                graph[endpoint].update(
                    other for other in endpoints if other != endpoint and other in records
                )
            elif endpoint not in external and endpoint[0] not in _IMPLICIT_EXTERNAL_ENDPOINT_KINDS:
                issues.append({"code": "dangling_reference", "kind": endpoint[0], "id": endpoint[1], "relationship_id": relationship_id})
    for key in relation_payloads:
        relation_payloads[key].sort(key=_json_key)
    return graph, issues, relation_ids, relation_payloads


def _inline_dependencies(
    record: Mapping[str, Any], known: set[tuple[str, str]], *, owner: tuple[str, str],
) -> tuple[set[tuple[str, str]], list[dict[str, str]]]:
    """Find explicit stable-ID references without guessing from ordinary text."""

    dependencies: set[tuple[str, str]] = set()
    direct = {
        "series_id": "source", "source_id": "source", "base_character_id": "character",
        "character_ids": "character", "character_id": "character", "tag_id": "tag",
        "parent_id": "tag", "implies": "tag", "attributes": "tag", "conflicts": "tag",
    }
    issues: list[dict[str, str]] = []
    for field, kind in direct.items():
        value = record.get(field)
        values = value if isinstance(value, list) else (value,)
        for item in values:
            candidate = (kind, str(item or "").strip())
            if not candidate[1]:
                continue
            if candidate in known:
                dependencies.add(candidate)
            else:
                issues.append({
                    "code": "dangling_inline_reference", "owner_kind": owner[0],
                    "owner_id": owner[1], "field": field, "kind": kind,
                    "id": candidate[1],
                })
    relations = record.get("relations")
    if isinstance(relations, Mapping):
        nested, nested_issues = _inline_dependencies(relations, known, owner=owner)
        dependencies.update(nested)
        issues.extend(nested_issues)
    knowledge_tag = record.get("knowledge_tag")
    if isinstance(knowledge_tag, Mapping):
        nested, nested_issues = _inline_dependencies(knowledge_tag, known, owner=owner)
        dependencies.update(nested)
        issues.extend(nested_issues)
    return dependencies, issues


def _catalog(catalog: Mapping[str, Any]) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[tuple[str, str], set[tuple[str, str]]], dict[tuple[str, str], set[str]], dict[tuple[str, str], list[dict[str, Any]]], list[dict[str, str]]]:
    if not isinstance(catalog, Mapping):
        return {}, {}, {}, {}, [{"code": "malformed_catalog"}]
    records, issues = _records(catalog)
    issues.extend(_tag_identity_issues(records))
    external, external_issues = _external_endpoints(catalog)
    graph, relation_issues, relation_ids, relation_payloads = _relationship_graph(catalog, records, external)
    issues.extend(relation_issues)
    issues.extend(external_issues)
    known = set(records)
    for key, record in records.items():
        dependencies, inline_issues = _inline_dependencies(record, known, owner=key)
        issues.extend(inline_issues)
        for dependency in dependencies - {key}:
            graph[key].add(dependency)
            graph[dependency].add(key)
    return records, graph, relation_ids, relation_payloads, issues


def _dependencies(
    key: tuple[str, str], graph: Mapping[tuple[str, str], set[tuple[str, str]]], records: Mapping[tuple[str, str], dict[str, Any]],
) -> list[dict[str, str]]:
    return [
        {"kind": kind, "id": record_id, "fingerprint": _fingerprint(records[(kind, record_id)])}
        for kind, record_id in sorted(graph.get(key, ()))
        if (kind, record_id) in records
    ]


def _record_fingerprints(
    records: Mapping[tuple[str, str], dict[str, Any]], relation_ids: Mapping[tuple[str, str], set[str]],
) -> dict[tuple[str, str], str]:
    """Hash the full record and every direct canonical relationship row."""

    return {
        key: _fingerprint({"record": record, "relationships": sorted(relation_ids.get(key, ()))})
        for key, record in records.items()
    }


def _receipt_fingerprint(action: str, before: str, after: str, dependencies: list[dict[str, str]]) -> str:
    return _fingerprint({"action": action, "before": before, "after": after, "dependencies": dependencies})


def _receipt_index(reviews: Iterable[Mapping[str, Any]]) -> tuple[dict[tuple[str, str, str], Mapping[str, Any]], list[dict[str, str]]]:
    result: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    issues: list[dict[str, str]] = []
    for index, receipt in enumerate(reviews):
        if not isinstance(receipt, Mapping):
            issues.append({"code": "malformed_review", "index": str(index)})
            continue
        kind, record_id = _kind(receipt.get("kind") or receipt.get("record_kind")), str(receipt.get("id") or receipt.get("record_id") or "").strip()
        action = str(receipt.get("action") or "").strip()
        key = (kind, record_id, action)
        if kind not in RECORD_KINDS or not record_id or action not in {"add", "edit", "remove", "affected"}:
            issues.append({"code": "malformed_review", "index": str(index)})
        elif key in result:
            issues.append({"code": "duplicate_review", "kind": kind, "id": record_id, "action": action})
        else:
            result[key] = receipt
    return result, issues


def _review_status(
    row: dict[str, Any], receipt: Mapping[str, Any] | None, evidence: Mapping[str, Any],
) -> tuple[str, str | None]:
    if receipt is None:
        return "pending", "missing_review"
    rationale = receipt.get("rationale")
    completeness = receipt.get("completeness")
    required_rationale = {"collection", "identification_description", "search", "preparation"}
    if (
        not isinstance(rationale, Mapping)
        or not required_rationale.issubset(rationale)
        or any(not str(rationale[aspect] or "").strip() for aspect in required_rationale)
        or not isinstance(completeness, Mapping)
    ):
        return "pending", "malformed_review"
    for aspect in _COMPLETENESS_ASPECTS:
        item = completeness.get(aspect)
        if not isinstance(item, Mapping) or item.get("status") not in {"complete", "not_applicable"} or not str(item.get("explanation") or "").strip():
            return "pending", "incomplete_review"
    if str(receipt.get("fingerprint") or "") != row["review_fingerprint"]:
        return "pending", "stale_review"
    references = receipt.get("evidence_refs")
    if not isinstance(references, list) or not references:
        return "pending", "missing_evidence_ref"
    for reference in references:
        if not isinstance(reference, Mapping) or not str(reference.get("id") or "").strip() or not str(reference.get("fingerprint") or "").strip():
            return "pending", "malformed_evidence_ref"
        current = evidence.get(str(reference["id"]))
        if current is None:
            return "pending", "evidence_unavailable"
        if str(current) != str(reference["fingerprint"]):
            return "pending", "stale_evidence"
    decision = str(receipt.get("decision") or "").strip()
    if decision == "approved":
        return "reused", None
    if decision in {"hold", "rejected"}:
        return "pending", decision
    return "pending", "malformed_review"


def _completeness_template() -> dict[str, dict[str, str]]:
    return {
        aspect: {
            "status": "complete|not_applicable",
            "explanation": "State the record-specific review or why it does not apply.",
        }
        for aspect in _COMPLETENESS_ASPECTS
    }


def _receipt_has_stale_evidence(receipt: Mapping[str, Any], evidence: Mapping[str, Any]) -> bool:
    references = receipt.get("evidence_refs")
    if not isinstance(references, list) or not references:
        return False
    return any(
        isinstance(reference, Mapping)
        and str(reference.get("id") or "")
        and evidence.get(str(reference.get("id"))) != reference.get("fingerprint")
        for reference in references
    )


def _issue_identity(issue: Mapping[str, Any]) -> str:
    """Compare diagnostics without volatile positions or labels."""

    return _json_key({
        key: value for key, value in issue.items()
        if key not in {"index"}
    })


def evaluate_changes(
    before_catalog: Mapping[str, Any], after_catalog: Mapping[str, Any], reviews: Iterable[Mapping[str, Any]] = (),
) -> dict[str, list[dict[str, Any]]]:
    """Compare two supplied catalogs and classify only changed/directly affected records.

    Catalogs are JSON-friendly mappings containing record collections named
    ``tags``, ``characters``, ``outfits``, and optionally ``sources``/``series``;
    relationships use typed ``endpoints``.  Optional ``evidence_fingerprints``
    maps a cited evidence ID to its current fingerprint.  The returned lists
    contain no unchanged catalog records.
    """

    before, before_graph, before_relations, before_relation_payloads, before_issues = _catalog(before_catalog)
    after, after_graph, after_relations, after_relation_payloads, after_issues = _catalog(after_catalog)
    before_fingerprints = _record_fingerprints(before, before_relations)
    after_fingerprints = _record_fingerprints(after, after_relations)
    receipts, receipt_issues = _receipt_index(reviews)
    baseline_issues: list[dict[str, Any]] = [*before_issues]
    issues: list[dict[str, Any]] = [*after_issues, *receipt_issues]
    baseline_issue_keys = {_issue_identity(issue) for issue in baseline_issues}
    changed: list[dict[str, Any]] = []
    changed_keys: set[tuple[str, str]] = set()
    for key in sorted(set(before) | set(after)):
        before_fingerprint = before_fingerprints.get(key, "")
        after_fingerprint = after_fingerprints.get(key, "")
        if before_fingerprint == after_fingerprint:
            continue
        action = "add" if key not in before else "remove" if key not in after else "edit"
        graph = after_graph if key in after else before_graph
        records = after if key in after else before
        dependencies = _dependencies(key, graph, records)
        row = {
            "kind": key[0], "id": key[1], "action": action,
            "before_fingerprint": before_fingerprint, "after_fingerprint": after_fingerprint,
            "dependencies": dependencies,
            "before_record": copy.deepcopy(before.get(key)),
            "after_record": copy.deepcopy(after.get(key)),
            "before_relationships": copy.deepcopy(before_relation_payloads.get(key, [])),
            "after_relationships": copy.deepcopy(after_relation_payloads.get(key, [])),
        }
        row["review_fingerprint"] = _receipt_fingerprint(action, before_fingerprint, after_fingerprint, dependencies)
        changed.append(row)
        changed_keys.add(key)

    relation_changed = {
        key for key in set(before_relations) | set(after_relations)
        if before_relations.get(key, set()) != after_relations.get(key, set())
    }
    impacted = set(relation_changed)
    for key in changed_keys:
        impacted.update(before_graph.get(key, ()))
        impacted.update(after_graph.get(key, ()))
    affected: list[dict[str, Any]] = []
    for key in sorted(impacted - changed_keys):
        record = after.get(key, before.get(key))
        if record is None:
            continue
        before_fingerprint = before_fingerprints.get(key, "")
        after_fingerprint = after_fingerprints.get(key, "")
        dependencies = _dependencies(key, after_graph if key in after else before_graph, after if key in after else before)
        row = {
            "kind": key[0], "id": key[1], "action": "affected",
            "before_fingerprint": before_fingerprint, "after_fingerprint": after_fingerprint,
            "dependencies": dependencies,
            "before_record": copy.deepcopy(before.get(key)),
            "after_record": copy.deepcopy(after.get(key)),
            "before_relationships": copy.deepcopy(before_relation_payloads.get(key, [])),
            "after_relationships": copy.deepcopy(after_relation_payloads.get(key, [])),
        }
        row["review_fingerprint"] = _receipt_fingerprint("affected", before_fingerprint, after_fingerprint, dependencies)
        affected.append(row)

    evidence = after_catalog.get("evidence_fingerprints", {}) if isinstance(after_catalog, Mapping) else {}
    evidence = evidence if isinstance(evidence, Mapping) else {}
    existing_rows = {(row["kind"], row["id"]) for row in [*changed, *affected]}
    evidence_impacted = {
        (kind, record_id)
        for (kind, record_id, _action), receipt in receipts.items()
        if _receipt_has_stale_evidence(receipt, evidence)
        and (kind, record_id) in after
        and (kind, record_id) not in existing_rows
    }
    for key in sorted(evidence_impacted):
        dependencies = _dependencies(key, after_graph, after)
        fingerprint = after_fingerprints[key]
        row = {
            "kind": key[0], "id": key[1], "action": "affected",
            "before_fingerprint": fingerprint, "after_fingerprint": fingerprint,
            "dependencies": dependencies,
            "before_record": copy.deepcopy(before.get(key)),
            "after_record": copy.deepcopy(after.get(key)),
            "before_relationships": copy.deepcopy(before_relation_payloads.get(key, [])),
            "after_relationships": copy.deepcopy(after_relation_payloads.get(key, [])),
        }
        row["review_fingerprint"] = _receipt_fingerprint("affected", fingerprint, fingerprint, dependencies)
        affected.append(row)
    reused: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    for row in [*changed, *affected]:
        if (row["kind"], row["id"]) in evidence_impacted:
            pending.append({
                **row, "reason": "stale_evidence",
                "required_completeness": _completeness_template(),
            })
            continue
        status, reason = _review_status(row, receipts.get((row["kind"], row["id"], row["action"])), evidence)
        if status == "reused":
            reused.append(row)
        else:
            pending.append({
                **row,
                "reason": reason,
                "required_completeness": _completeness_template(),
            })
    return {
        "changed": changed,
        "affected": affected,
        "reused": reused,
        "pending": pending,
        "issues": issues,
        "baseline_issues": baseline_issues,
        "new_issues": [
            issue for issue in issues
            if _issue_identity(issue) not in baseline_issue_keys
        ],
    }
