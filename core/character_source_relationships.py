from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Iterable, Mapping

from .knowledge_relationships import (
    ADAPTATION_OF,
    PART_OF,
    SEQUEL_TO,
    KnowledgeRelationship,
    RelationshipEndpoint,
)
from .relationship_store import RelationshipStore, validate_relationships


PART_OF_ENDPOINT_KIND = "character_source"
PART_OF_SOURCE_KINDS = frozenset({"work"})
PART_OF_TARGET_KINDS = frozenset({"franchise", "world"})

SEQUEL_TO_ENDPOINT_KIND = "character_source"
SEQUEL_TO_SOURCE_KINDS = frozenset({"work"})
SEQUEL_TO_TARGET_KINDS = frozenset({"work"})

ADAPTATION_OF_ENDPOINT_KIND = "character_source"
ADAPTATION_OF_SOURCE_KINDS = frozenset({"work"})
ADAPTATION_OF_TARGET_KINDS = frozenset({"work"})


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _fingerprint(relationship: KnowledgeRelationship) -> str:
    payload = json.dumps(
        relationship.to_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256(payload).hexdigest()


def part_of_relationship_id(work_id: str, target_id: str) -> str:
    digest = sha256(f"{work_id}\x1f{target_id}".encode("utf-8")).hexdigest()[:20]
    return f"{PART_OF}.{digest}"


def _is_part_of(relationship: KnowledgeRelationship) -> bool:
    return (
        relationship.kind == PART_OF
        and relationship.directed
        and len(relationship.endpoints) >= 2
        and relationship.endpoints[0].kind == PART_OF_ENDPOINT_KIND
        and relationship.endpoints[1].kind == PART_OF_ENDPOINT_KIND
    )


def active_part_of_records(
    relationships: Iterable[KnowledgeRelationship],
) -> tuple[KnowledgeRelationship, ...]:
    """Reviewed, enabled Part Of authority only; disabled records stay inert."""

    return tuple(
        relationship
        for relationship in relationships
        if _is_part_of(relationship)
        and relationship.reviewed
        and not relationship.disabled
    )


def part_of_index(
    relationships: Iterable[KnowledgeRelationship],
) -> dict[str, tuple[KnowledgeRelationship, ...]]:
    index: dict[str, list[KnowledgeRelationship]] = {}
    for relationship in active_part_of_records(relationships):
        index.setdefault(relationship.endpoints[0].id, []).append(relationship)
    return {
        key: tuple(sorted(values, key=lambda item: item.id))
        for key, values in index.items()
    }


def reviewed_part_of_target(
    index: Mapping[str, Iterable[KnowledgeRelationship]], work_id: str,
) -> str:
    """The single reviewed franchise/world target, or empty when absent/ambiguous.

    Deliberately forward-only. There is no member listing, reverse appearance,
    cast inheritance or graph search here.
    """

    targets = tuple(dict.fromkeys(
        relationship.endpoints[1].id
        for relationship in index.get(str(work_id), ())
    ))
    return targets[0] if len(targets) == 1 else ""


def _effective_records(
    default_path: str | Path, user_path: str | Path,
) -> dict[str, KnowledgeRelationship]:
    effective = dict(RelationshipStore(default_path).relationships)
    effective.update(RelationshipStore(user_path).relationships)
    return effective


def _assert_no_cycle(
    records: Iterable[KnowledgeRelationship], work_id: str, target_id: str,
) -> None:
    edges: dict[str, set[str]] = {}
    for relationship in active_part_of_records(records):
        edges.setdefault(relationship.endpoints[0].id, set()).add(
            relationship.endpoints[1].id
        )
    pending = list(edges.get(target_id, ()))
    visited: set[str] = set()
    while pending:
        current = pending.pop()
        if current == work_id:
            raise ValueError(
                "Part Of would create a cycle between Character Sources."
            )
        if current in visited:
            continue
        visited.add(current)
        pending.extend(edges.get(current, ()))
    if work_id == target_id:
        raise ValueError("A Character Source cannot be part of itself.")


def _revised_record(
    current: KnowledgeRelationship | None,
    *,
    relationship_id: str,
    work_id: str,
    work_name: str,
    target_id: str,
    target_name: str,
) -> KnowledgeRelationship:
    extras = copy.deepcopy(current.extras) if current is not None else {}
    history = [
        copy.deepcopy(item)
        for item in extras.get("character_source_relationship_history", ())
        if isinstance(item, Mapping)
    ]
    if current is not None:
        history.append(
            {
                "changed_at": _utc_now(),
                "relationship": current.to_dict(),
                "relationship_fingerprint": _fingerprint(current),
            }
        )
    if history:
        extras["character_source_relationship_history"] = history
    return KnowledgeRelationship(
        id=relationship_id,
        kind=PART_OF,
        endpoints=(
            RelationshipEndpoint(PART_OF_ENDPOINT_KIND, work_id, work_name),
            RelationshipEndpoint(PART_OF_ENDPOINT_KIND, target_id, target_name),
        ),
        directed=True,
        scope="any",
        label="Part Of",
        reviewed=True,
        source="character_record_edit",
        details=(("reviewed_at", _utc_now()),),
        version=(current.version + 1) if current is not None else 1,
        layer="user",
        disabled=False,
        extras=extras,
    )


def stage_reviewed_part_of(
    default_path: str | Path,
    user_path: str | Path,
    *,
    work_id: str,
    work_name: str,
    work_kind: str,
    target_id: str,
    target_name: str,
    target_kind: str,
) -> tuple[dict[str, Any], str]:
    """Stage one reviewed work-to-franchise/world Part Of record.

    The focused writer rejects invalid, unknown, self, duplicate, dangling and
    cyclic endpoints; stores the record in the canonical user relationship
    store; and returns the exact store payload for a verified transaction.
    """

    work_id = str(work_id)
    target_id = str(target_id)
    if not work_id or not target_id:
        raise ValueError("Part Of requires two known Character Source records.")
    if work_id == target_id:
        raise ValueError("A Character Source cannot be part of itself.")
    if work_kind not in PART_OF_SOURCE_KINDS:
        raise ValueError(
            "Part Of starts from a Character Source classified as work."
        )
    if target_kind not in PART_OF_TARGET_KINDS:
        raise ValueError(
            "Part Of links a work to an existing franchise or world."
        )

    effective = _effective_records(default_path, user_path)
    active = active_part_of_records(effective.values())
    if any(
        relationship.endpoints[0].id == work_id
        and relationship.endpoints[1].id == target_id
        for relationship in active
    ):
        raise ValueError(
            "This work is already reviewed as part of that franchise or world."
        )
    _assert_no_cycle(effective.values(), work_id, target_id)

    matching = sorted(
        (
            relationship
            for relationship in effective.values()
            if _is_part_of(relationship)
            and relationship.endpoints[0].id == work_id
            and relationship.endpoints[1].id == target_id
        ),
        key=lambda item: item.id,
    )
    preferred_id = part_of_relationship_id(work_id, target_id)
    current = next(
        (item for item in matching if item.id == preferred_id),
        matching[0] if matching else None,
    )
    relationship_id = current.id if current is not None else preferred_id
    record = _revised_record(
        current,
        relationship_id=relationship_id,
        work_id=work_id,
        work_name=str(work_name),
        target_id=target_id,
        target_name=str(target_name),
    )

    user_store = RelationshipStore(user_path)
    user_store.relationships[relationship_id] = record
    staged = dict(effective)
    staged[relationship_id] = record
    issues = validate_relationships(staged.values())
    if issues:
        raise ValueError(" ".join(issue.message for issue in issues[:3]))
    return user_store.payload(), relationship_id


def sequel_to_relationship_id(work_id: str, target_id: str) -> str:
    digest = sha256(f"{work_id}\x1f{target_id}".encode("utf-8")).hexdigest()[:20]
    return f"{SEQUEL_TO}.{digest}"


def _is_sequel_to(relationship: KnowledgeRelationship) -> bool:
    return (
        relationship.kind == SEQUEL_TO
        and relationship.directed
        and len(relationship.endpoints) >= 2
        and relationship.endpoints[0].kind == SEQUEL_TO_ENDPOINT_KIND
        and relationship.endpoints[1].kind == SEQUEL_TO_ENDPOINT_KIND
    )


def active_sequel_to_records(
    relationships: Iterable[KnowledgeRelationship],
) -> tuple[KnowledgeRelationship, ...]:
    """Reviewed, enabled Sequel To authority only; disabled records stay inert."""

    return tuple(
        relationship
        for relationship in relationships
        if _is_sequel_to(relationship)
        and relationship.reviewed
        and not relationship.disabled
    )


def sequel_to_index(
    relationships: Iterable[KnowledgeRelationship],
) -> dict[str, tuple[KnowledgeRelationship, ...]]:
    index: dict[str, list[KnowledgeRelationship]] = {}
    for relationship in active_sequel_to_records(relationships):
        index.setdefault(relationship.endpoints[0].id, []).append(relationship)
    return {
        key: tuple(sorted(values, key=lambda item: item.id))
        for key, values in index.items()
    }


def reviewed_sequel_target(
    index: Mapping[str, Iterable[KnowledgeRelationship]], work_id: str,
) -> str:
    """The single reviewed predecessor work, or empty when absent/ambiguous.

    Deliberately forward-only. There is no prequel listing, reverse sequence,
    cast inheritance or graph search here.
    """

    targets = tuple(dict.fromkeys(
        relationship.endpoints[1].id
        for relationship in index.get(str(work_id), ())
    ))
    return targets[0] if len(targets) == 1 else ""


def _assert_no_sequel_cycle(
    records: Iterable[KnowledgeRelationship], work_id: str, target_id: str,
) -> None:
    edges: dict[str, set[str]] = {}
    for relationship in active_sequel_to_records(records):
        edges.setdefault(relationship.endpoints[0].id, set()).add(
            relationship.endpoints[1].id
        )
    pending = list(edges.get(target_id, ()))
    visited: set[str] = set()
    while pending:
        current = pending.pop()
        if current == work_id:
            raise ValueError(
                "Sequel To would create a cycle between Character Source works."
            )
        if current in visited:
            continue
        visited.add(current)
        pending.extend(edges.get(current, ()))
    if work_id == target_id:
        raise ValueError("A Character Source cannot be a sequel to itself.")


def _revised_sequel_record(
    current: KnowledgeRelationship | None,
    *,
    relationship_id: str,
    work_id: str,
    work_name: str,
    target_id: str,
    target_name: str,
) -> KnowledgeRelationship:
    extras = copy.deepcopy(current.extras) if current is not None else {}
    history = [
        copy.deepcopy(item)
        for item in extras.get("character_source_relationship_history", ())
        if isinstance(item, Mapping)
    ]
    if current is not None:
        history.append(
            {
                "changed_at": _utc_now(),
                "relationship": current.to_dict(),
                "relationship_fingerprint": _fingerprint(current),
            }
        )
    if history:
        extras["character_source_relationship_history"] = history
    return KnowledgeRelationship(
        id=relationship_id,
        kind=SEQUEL_TO,
        endpoints=(
            RelationshipEndpoint(SEQUEL_TO_ENDPOINT_KIND, work_id, work_name),
            RelationshipEndpoint(SEQUEL_TO_ENDPOINT_KIND, target_id, target_name),
        ),
        directed=True,
        scope="any",
        label="Sequel To",
        reviewed=True,
        source="character_record_edit",
        details=(("reviewed_at", _utc_now()),),
        version=(current.version + 1) if current is not None else 1,
        layer="user",
        disabled=False,
        extras=extras,
    )


def stage_reviewed_sequel_to(
    default_path: str | Path,
    user_path: str | Path,
    *,
    work_id: str,
    work_name: str,
    work_kind: str,
    target_id: str,
    target_name: str,
    target_kind: str,
) -> tuple[dict[str, Any], str]:
    """Stage one reviewed work-to-work Sequel To record.

    The focused writer rejects non-work, unknown, self, duplicate, dangling and
    cyclic endpoints; stores the record in the canonical user relationship
    store; and returns the exact store payload for a verified transaction. Work
    order is the caller's reviewed statement: the first endpoint is the later
    work, the second its earlier work.
    """

    work_id = str(work_id)
    target_id = str(target_id)
    if not work_id or not target_id:
        raise ValueError("Sequel To requires two known Character Source records.")
    if work_id == target_id:
        raise ValueError("A Character Source cannot be a sequel to itself.")
    if work_kind not in SEQUEL_TO_SOURCE_KINDS:
        raise ValueError(
            "Sequel To starts from a Character Source classified as work."
        )
    if target_kind not in SEQUEL_TO_TARGET_KINDS:
        raise ValueError(
            "Sequel To links a work to a different existing work."
        )

    effective = _effective_records(default_path, user_path)
    active = active_sequel_to_records(effective.values())
    if any(
        relationship.endpoints[0].id == work_id
        and relationship.endpoints[1].id == target_id
        for relationship in active
    ):
        raise ValueError(
            "This work is already reviewed as a sequel to that work."
        )
    _assert_no_sequel_cycle(effective.values(), work_id, target_id)

    matching = sorted(
        (
            relationship
            for relationship in effective.values()
            if _is_sequel_to(relationship)
            and relationship.endpoints[0].id == work_id
            and relationship.endpoints[1].id == target_id
        ),
        key=lambda item: item.id,
    )
    preferred_id = sequel_to_relationship_id(work_id, target_id)
    current = next(
        (item for item in matching if item.id == preferred_id),
        matching[0] if matching else None,
    )
    relationship_id = current.id if current is not None else preferred_id
    record = _revised_sequel_record(
        current,
        relationship_id=relationship_id,
        work_id=work_id,
        work_name=str(work_name),
        target_id=target_id,
        target_name=str(target_name),
    )

    user_store = RelationshipStore(user_path)
    user_store.relationships[relationship_id] = record
    staged = dict(effective)
    staged[relationship_id] = record
    issues = validate_relationships(staged.values())
    if issues:
        raise ValueError(" ".join(issue.message for issue in issues[:3]))
    return user_store.payload(), relationship_id


def adaptation_of_relationship_id(work_id: str, target_id: str) -> str:
    digest = sha256(f"{work_id}\x1f{target_id}".encode("utf-8")).hexdigest()[:20]
    return f"{ADAPTATION_OF}.{digest}"


def _is_adaptation_of(relationship: KnowledgeRelationship) -> bool:
    return (
        relationship.kind == ADAPTATION_OF
        and relationship.directed
        and len(relationship.endpoints) >= 2
        and relationship.endpoints[0].kind == ADAPTATION_OF_ENDPOINT_KIND
        and relationship.endpoints[1].kind == ADAPTATION_OF_ENDPOINT_KIND
    )


def active_adaptation_of_records(
    relationships: Iterable[KnowledgeRelationship],
) -> tuple[KnowledgeRelationship, ...]:
    """Reviewed, enabled Adaptation Of authority only; disabled records stay inert."""

    return tuple(
        relationship
        for relationship in relationships
        if _is_adaptation_of(relationship)
        and relationship.reviewed
        and not relationship.disabled
    )


def adaptation_of_index(
    relationships: Iterable[KnowledgeRelationship],
) -> dict[str, tuple[KnowledgeRelationship, ...]]:
    index: dict[str, list[KnowledgeRelationship]] = {}
    for relationship in active_adaptation_of_records(relationships):
        index.setdefault(relationship.endpoints[0].id, []).append(relationship)
    return {
        key: tuple(sorted(values, key=lambda item: item.id))
        for key, values in index.items()
    }


def reviewed_adaptation_target(
    index: Mapping[str, Iterable[KnowledgeRelationship]], work_id: str,
) -> str:
    """The single reviewed source work, or empty when absent/ambiguous.

    Deliberately forward-only. There is no adaptation listing, reverse source,
    cast inheritance or graph search here.
    """

    targets = tuple(dict.fromkeys(
        relationship.endpoints[1].id
        for relationship in index.get(str(work_id), ())
    ))
    return targets[0] if len(targets) == 1 else ""


def _assert_no_adaptation_cycle(
    records: Iterable[KnowledgeRelationship], work_id: str, target_id: str,
) -> None:
    edges: dict[str, set[str]] = {}
    for relationship in active_adaptation_of_records(records):
        edges.setdefault(relationship.endpoints[0].id, set()).add(
            relationship.endpoints[1].id
        )
    pending = list(edges.get(target_id, ()))
    visited: set[str] = set()
    while pending:
        current = pending.pop()
        if current == work_id:
            raise ValueError(
                "Adaptation Of would create a cycle between Character Source works."
            )
        if current in visited:
            continue
        visited.add(current)
        pending.extend(edges.get(current, ()))
    if work_id == target_id:
        raise ValueError("A Character Source cannot be an adaptation of itself.")


def _revised_adaptation_record(
    current: KnowledgeRelationship | None,
    *,
    relationship_id: str,
    work_id: str,
    work_name: str,
    target_id: str,
    target_name: str,
) -> KnowledgeRelationship:
    extras = copy.deepcopy(current.extras) if current is not None else {}
    history = [
        copy.deepcopy(item)
        for item in extras.get("character_source_relationship_history", ())
        if isinstance(item, Mapping)
    ]
    if current is not None:
        history.append(
            {
                "changed_at": _utc_now(),
                "relationship": current.to_dict(),
                "relationship_fingerprint": _fingerprint(current),
            }
        )
    if history:
        extras["character_source_relationship_history"] = history
    return KnowledgeRelationship(
        id=relationship_id,
        kind=ADAPTATION_OF,
        endpoints=(
            RelationshipEndpoint(ADAPTATION_OF_ENDPOINT_KIND, work_id, work_name),
            RelationshipEndpoint(ADAPTATION_OF_ENDPOINT_KIND, target_id, target_name),
        ),
        directed=True,
        scope="any",
        label="Adaptation Of",
        reviewed=True,
        source="character_record_edit",
        details=(("reviewed_at", _utc_now()),),
        version=(current.version + 1) if current is not None else 1,
        layer="user",
        disabled=False,
        extras=extras,
    )


def stage_reviewed_adaptation_of(
    default_path: str | Path,
    user_path: str | Path,
    *,
    work_id: str,
    work_name: str,
    work_kind: str,
    target_id: str,
    target_name: str,
    target_kind: str,
) -> tuple[dict[str, Any], str]:
    """Stage one reviewed work-to-work Adaptation Of record.

    The focused writer rejects non-work, unknown, self, duplicate, dangling and
    cyclic endpoints; stores the record in the canonical user relationship
    store; and returns the exact store payload for a verified transaction. Work
    order is the caller's reviewed statement: the first endpoint is the
    adaptation, the second the work it adapts.
    """

    work_id = str(work_id)
    target_id = str(target_id)
    if not work_id or not target_id:
        raise ValueError("Adaptation Of requires two known Character Source records.")
    if work_id == target_id:
        raise ValueError("A Character Source cannot be an adaptation of itself.")
    if work_kind not in ADAPTATION_OF_SOURCE_KINDS:
        raise ValueError(
            "Adaptation Of starts from a Character Source classified as work."
        )
    if target_kind not in ADAPTATION_OF_TARGET_KINDS:
        raise ValueError(
            "Adaptation Of links a work to a different existing work."
        )

    effective = _effective_records(default_path, user_path)
    active = active_adaptation_of_records(effective.values())
    if any(
        relationship.endpoints[0].id == work_id
        and relationship.endpoints[1].id == target_id
        for relationship in active
    ):
        raise ValueError(
            "This work is already reviewed as an adaptation of that work."
        )
    _assert_no_adaptation_cycle(effective.values(), work_id, target_id)

    matching = sorted(
        (
            relationship
            for relationship in effective.values()
            if _is_adaptation_of(relationship)
            and relationship.endpoints[0].id == work_id
            and relationship.endpoints[1].id == target_id
        ),
        key=lambda item: item.id,
    )
    preferred_id = adaptation_of_relationship_id(work_id, target_id)
    current = next(
        (item for item in matching if item.id == preferred_id),
        matching[0] if matching else None,
    )
    relationship_id = current.id if current is not None else preferred_id
    record = _revised_adaptation_record(
        current,
        relationship_id=relationship_id,
        work_id=work_id,
        work_name=str(work_name),
        target_id=target_id,
        target_name=str(target_name),
    )

    user_store = RelationshipStore(user_path)
    user_store.relationships[relationship_id] = record
    staged = dict(effective)
    staged[relationship_id] = record
    issues = validate_relationships(staged.values())
    if issues:
        raise ValueError(" ".join(issue.message for issue in issues[:3]))
    return user_store.payload(), relationship_id
