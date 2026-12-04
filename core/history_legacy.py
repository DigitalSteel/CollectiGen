"""Explicit, bounded admission of proven legacy Image Knowledge history.

Most older path-only records cannot prove image identity and remain unavailable.
This module never discovers journals, guesses identity from bytes, or rewrites a
legacy journal. Imports form separate historical branches, not current heads.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from .annotation import ImageAnnotation, SCHEMA_VERSION
from .history_versions import HistoryEntityRef, HistoryError, HistoryStore, MAX_SNAPSHOT_BYTES, _reject_reparse
from .operation_journal import OperationJournal, _canonical_bytes
from .image_knowledge_history import _admitted_guard


MAX_LEGACY_JOURNAL_BYTES = 4 * 1024 * 1024
MAX_LEGACY_EVENTS = 10000
MAX_LEGACY_CHANGES = 100
MAX_LEGACY_PAYLOAD_BYTES = 32 * 1024 * 1024


def _strict_json(raw):
    def object_pairs(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise HistoryError("Duplicate legacy JSON keys are ambiguous evidence.")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=object_pairs)


@dataclass(frozen=True)
class LegacyAdmissionRequest:
    journal: Path
    journal_digest: str
    operation_id: str
    entity: HistoryEntityRef


@dataclass(frozen=True)
class LegacyAdmission:
    status: str
    reason: str
    before_version: str = ""
    after_version: str = ""
    coverage: tuple[str, ...] = ()
    provenance: str = ""


class LegacyHistoryAdmission:
    def __init__(self, store: HistoryStore, *, authority_guard=None):
        self.store = store
        self.authority_guard = authority_guard

    def _events(self, request):
        scope = self.store.scope
        scope.validate()
        path = Path(request.journal).absolute()
        if not (path.is_relative_to(scope.zone_root) or path.is_relative_to(scope.library_root)):
            raise HistoryError("Legacy journal is outside the explicitly admitted source/storage zone.")
        _reject_reparse(path)
        if not re.fullmatch(r"[0-9a-f]{64}", request.journal_digest):
            raise HistoryError("Legacy journal requires its exact admitted digest.")
        with path.open("rb") as stream:
            raw = stream.read(MAX_LEGACY_JOURNAL_BYTES + 1)
        if len(raw) > MAX_LEGACY_JOURNAL_BYTES:
            raise HistoryError("Legacy journal exceeds bounded admission; no partial import was made.")
        if hashlib.sha256(raw).hexdigest() != request.journal_digest:
            raise HistoryError("Legacy journal changed since admission.")
        lines = raw.splitlines()
        if len(lines) > MAX_LEGACY_EVENTS or (raw and not raw.endswith(b"\n")):
            raise HistoryError("Legacy event bound/truncated journal prevents complete admission.")
        events = []
        for line in lines:
            event = _strict_json(line)
            if not isinstance(event, dict) or type(event.get("schema_version")) is not int or event.get("schema_version") != 1:
                raise HistoryError("Unsupported legacy journal schema.")
            if event.get("operation_id") == request.operation_id:
                events.append(event)
        return path, events

    def _payload(self, journal, digest):
        _reject_reparse(journal.snapshot_root)
        if not re.fullmatch(r"[0-9a-f]{64}", str(digest)):
            raise HistoryError("Invalid legacy snapshot digest.")
        _reject_reparse(journal.snapshot_root / (digest + ".json"))
        return journal.load_verified_snapshot(digest, max_bytes=MAX_SNAPSHOT_BYTES)

    @staticmethod
    def _convert(value, kind, *, existed=True):
        if not existed:
            return None, ("record-absence",), "imported-structured"
        if kind == "tag_edit":
            if not isinstance(value, dict) or set(value) != {"tags", "rejected", "confirmed_absent", "export_excluded"} or any(not isinstance(items, list) or any(not isinstance(item, str) for item in items) for items in value.values()):
                raise HistoryError("Legacy partial Tag snapshot coverage is unsupported.")
            projected = {"schema_version": SCHEMA_VERSION, "sdxl_tags": value["tags"],
                         "confirmed_absent": value["confirmed_absent"], "export_excluded": value["export_excluded"],
                         "source": {"rejected_tags": value["rejected"]}}
            return _canonical_bytes(projected), ("tags", "absence", "exclusion"), "imported-partial"
        if kind == "image_identity_correction":
            if not isinstance(value, dict) or set(value) != {"annotation", "raw_text"} or not isinstance(value["raw_text"], str):
                raise HistoryError("Legacy identity-correction snapshot is unsupported.")
            raw = value["raw_text"].encode("utf-8")
            annotation = _strict_json(raw)
            if annotation != value["annotation"]:
                raise HistoryError("Legacy raw/annotation evidence contradicts itself.")
            provenance = "imported-raw-verified"
        else:
            annotation, raw, provenance = value, _canonical_bytes(value), "imported-structured"
        if not isinstance(annotation, dict) or type(annotation.get("schema_version")) is not int or annotation.get("schema_version") != SCHEMA_VERSION or not isinstance(annotation.get("image"), str):
            raise HistoryError("Legacy annotation schema is not supported for restoration.")
        if ImageAnnotation.from_dict(annotation, annotation["image"]).to_dict() != annotation:
            raise HistoryError("Legacy annotation would lose unsupported facts during parsing.")
        return raw, ("image-knowledge-record",), provenance

    def admit(self, request: LegacyAdmissionRequest, *, cancelled=lambda: False) -> LegacyAdmission:
        published = []
        try:
            with _admitted_guard(self.authority_guard), self.store.locked():
                self.store._ready()
                image = self.store.validate_entity(request.entity)
                path, events = self._events(request)
                begins = [event for event in events if event.get("event") == "begin"]
                if len(begins) != 1:
                    raise HistoryError("Legacy operation is missing or duplicated.")
                begin = begins[0]
                kind = begin.get("kind")
                if kind not in {"unified_image_preparation", "image_tag_batch", "tag_edit", "image_identity_correction"}:
                    raise HistoryError("This legacy kind retains its specialized recovery handler; import is unavailable.")
                terminal = [event for event in events if event.get("event") in {"complete", "cancelled", "undone", "failed"}]
                if len(terminal) != 1 or terminal[0]["event"] != "complete":
                    raise HistoryError("Legacy operation has no proven completed item boundary.")
                # These legacy writers can journal intent before saving. Only
                # their uninterrupted successful completion grammar establishes
                # committed after values; cancellation/undo is not a receipt.
                if events[0] is not begin or events[-1] is not terminal[0] or any(event.get("event") not in {"begin", "change", "complete"} for event in events):
                    raise HistoryError("Legacy operation chronology is contradictory or unsupported.")
                timestamps = [datetime.fromisoformat(event.get("at", "")) for event in events]
                if any(stamp.tzinfo is None for stamp in timestamps) or timestamps != sorted(timestamps):
                    raise HistoryError("Legacy operation timestamp sequence is reversed or unproven.")
                sequences = [event.get("sequence") for event in events]
                if any(value is not None for value in sequences) and (any(type(value) is not int for value in sequences) or any(left >= right for left, right in zip(sequences, sequences[1:]))):
                    raise HistoryError("Legacy operation event sequence is reversed or unproven.")
                if kind == "unified_image_preparation":
                    result = terminal[0].get("result", {})
                    if not isinstance(result, dict) or type(result.get("error_count")) is not int or result["error_count"] != 0 or result.get("cancelled") is not False:
                        raise HistoryError("Legacy preparation lacks an error-free committed completion receipt.")
                if kind == "image_identity_correction":
                    raise HistoryError("Legacy identity correction can roll back after journaling; its specialized recovery handler retains authority without a committed item receipt.")
                changes = [event for event in events if event.get("event") == "change" and event.get("item") == str(image)]
                if not changes or len(changes) > MAX_LEGACY_CHANGES:
                    raise HistoryError("Legacy item coverage is absent or exceeds its bound.")
                journal = OperationJournal(path)
                first, last, seen, payload_bytes = None, None, set(), 0
                for change in changes:
                    if cancelled():
                        return LegacyAdmission("cancelled", "No partial legacy selection was admitted.")
                    # Identity proof is checked BEFORE any referenced blob read.
                    metadata = change.get("metadata", {})
                    if not isinstance(metadata, dict):
                        raise HistoryError("Legacy metadata has an unsupported shape.")
                    proof = metadata.get("history_entity", {})
                    if proof != {"scope_key": self.store.scope.key, "entity_id": request.entity.entity_id, "source_token": request.entity.source_token}:
                        raise HistoryError("Legacy path-only identity is unproven; matching bytes cannot supply continuity.")
                    if self.store.scope.image(change["item"]) != image:
                        raise HistoryError("Legacy item points outside the admitted entity.")
                    fingerprint = hashlib.sha256(_canonical_bytes(change)).hexdigest()
                    if fingerprint in seen:
                        continue
                    seen.add(fingerprint)
                    before = self._payload(journal, change.get("before"))
                    after = self._payload(journal, change.get("after"))
                    payload_bytes += len(_canonical_bytes(before)) + len(_canonical_bytes(after))
                    if payload_bytes > MAX_LEGACY_PAYLOAD_BYTES:
                        raise HistoryError("Legacy payloads exceed the aggregate admission budget.")
                    if last and last[2].get("after") != change.get("before"):
                        raise HistoryError("Legacy per-image changes have contradictory continuity.")
                    last = (before, after, change)
                    if first is None:
                        first = last
                metadata = first[2].get("metadata", {})
                if kind in {"unified_image_preparation", "image_tag_batch"} and not isinstance(metadata.get("sidecar_existed"), bool):
                    raise HistoryError("Legacy original record presence is unknown.")
                before, before_coverage, provenance = self._convert(first[0], kind, existed=metadata.get("sidecar_existed", True))
                after, after_coverage, provenance_after = self._convert(last[1], kind)
                reference = hashlib.sha256(_canonical_bytes([request.journal_digest, request.operation_id, request.entity.entity_id])).hexdigest()
                before_id, after_id = "legacy_before_" + reference, "legacy_after_" + reference
                operation = "legacy_" + hashlib.sha256(_canonical_bytes([request.journal_digest, request.operation_id])).hexdigest()
                if cancelled():
                    return LegacyAdmission("cancelled", "No partial legacy selection was admitted.")
                # Revalidate the exact source before publishing retained history.
                self._events(request)
                for raw, coverage, version_id, parent, source_at, quality in (
                    (before, before_coverage, before_id, "", begin.get("at", ""), provenance),
                    (after, after_coverage, after_id, before_id, last[2].get("at", ""), provenance_after),
                ):
                    existing = self.store._find(kind="imported-version", entity=request.entity.entity_id, version=version_id)
                    snapshot = self.store.snapshot(request.entity, raw)
                    if existing:
                        if existing.get("snapshot") != snapshot or existing.get("parent_id") != parent:
                            raise HistoryError("Existing legacy import conflicts with its immutable source.")
                        continue
                    self.store._record_version(request.entity, snapshot, operation_id=operation, parent_id=parent,
                                               origin="imported", version_id=version_id, operation_kind=kind,
                                               reason=str(begin.get("reason", "")), provenance=quality,
                                               source_timestamp=source_at if isinstance(source_at, str) else "",
                                               legacy_reference=reference, legacy_operation_id=request.operation_id, coverage=list(coverage))
                    published.append(version_id)
                return LegacyAdmission("admitted", "Original timestamps/provenance retained; current authority is unchanged.", before_id, after_id, after_coverage, provenance_after)
        except (HistoryError, ValueError, OSError, TypeError, KeyError) as exc:
            return LegacyAdmission("interrupted" if published else "unavailable", str(exc), before_version=published[0] if published else "")
