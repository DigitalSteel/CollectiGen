"""Sealed, zone-owned preparation for the Remove Everywhere continuation.

This layer grants no image-write or retirement authority. A coordinator must
verify every participating shard before executing child operations, then retain
verified child outcomes and the separate retirement receipt. No production
continuation/restart command is enabled by merely preparing these receipts.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
from uuid import uuid4

from .history_versions import HistoryError, HistoryStore, _reject_reparse
from .history_workflow import MAX_CAPTURE_IMAGES
from .image_record import _atomic_write_text
from .operation_journal import _canonical_bytes

MAX_SHARD_IMAGES = 100_000
MAX_RECEIPT_BYTES = 16 * 1024 * 1024
_ID = re.compile(r"[0-9a-f]{32}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def _digest(value):
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _bounded_text(value, maximum):
    if type(value) is not str or not value:
        return False
    try:
        return len(value.encode("utf-8")) <= maximum
    except UnicodeError:
        return False


@dataclass(frozen=True)
class RemovalShardReference:
    parent_id: str
    scope_key: str
    intent_sha256: str


@dataclass(frozen=True)
class RemovalChildOutcomeReference:
    shard: RemovalShardReference
    child_operation_id: str
    attempt_id: str
    outcome_sha256: str


class RemovalContinuationStore:
    """Prepare/read one exact local-membership shard in its history zone.

    The supplied descriptor and anchor come from deliberate history admission.
    Sibling references are opaque scope keys only: source locators never leave
    their owning shard. Preparation is immutable, bounded and non-overwriting.
    """

    def __init__(self, configuration, descriptor, anchor):
        self.configuration = configuration
        self.descriptor = descriptor
        self.store = HistoryStore(descriptor.scope())
        self.anchor = self.store.scope.image(anchor)

    @contextmanager
    def _guard(self):
        with self.configuration.write_guard(self.descriptor, path=self.anchor):
            with self.store.locked():
                yield

    def _path(self, parent_id):
        if type(parent_id) is not str or not _ID.fullmatch(parent_id):
            raise HistoryError("Removal continuation needs an exact operation identity.")
        path = self.store.scope.history_root / "tag-removal-operations" / parent_id / "intent.json"
        _reject_reparse(path)
        if not path.resolve().is_relative_to(self.store.scope.history_root):
            raise HistoryError("Removal continuation escaped its private history zone.")
        return path

    def prepare(self, images, target_ids, retirement_expectation, *, parent_id=None, peer_scope_keys=()):
        """Seal local membership into children no larger than capture's limit.

        ``retirement_expectation`` is an opaque SHA-256 of the exact proposed
        System Knowledge change, not a captured global or image payload.
        """
        parent_id = uuid4().hex if parent_id is None else parent_id
        path = self._path(parent_id)
        if type(retirement_expectation) is not str or not _HASH.fullmatch(retirement_expectation):
            raise HistoryError("Pin the exact proposed Tag retirement before image work.")
        targets = tuple(target_ids)
        if (not targets or len(targets) > 1000
                or any(not _bounded_text(value, 512) for value in targets)
                or len(set(targets)) != len(targets)):
            raise HistoryError("Choose a bounded unique set of stable Tag identities.")
        peers = tuple(peer_scope_keys) or (self.store.scope.key,)
        if (len(peers) > 1000
                or any(type(value) is not str or not _HASH.fullmatch(value) for value in peers)
                or len(set(peers)) != len(peers) or self.store.scope.key not in peers):
            raise HistoryError("Pin every participating private history scope.")
        locators = []
        seen = set()
        for image in images:
            if len(locators) >= MAX_SHARD_IMAGES:
                raise HistoryError("Removal membership exceeds its bounded shard size.")
            member = self.store.scope.image(image)
            locator = member.relative_to(self.store.scope.library_root).as_posix()
            key = os.path.normcase(str(member))
            if key in seen or not _bounded_text(locator, 2048):
                raise HistoryError("Removal membership is duplicate or oversized.")
            seen.add(key); locators.append(locator)
        if not locators or self.anchor not in [self.store.scope.library_root / value for value in locators]:
            raise HistoryError("Removal membership must include the admitted anchor.")
        intent = {
            "parent_id": parent_id, "scope_key": self.store.scope.key,
            "configuration_token": self.descriptor.token,
            "target_ids": list(targets), "retirement_expectation": retirement_expectation,
            "peer_scope_keys": sorted(peers),
            "children": [{"operation_id": uuid4().hex,
                "locators": locators[offset:offset + MAX_CAPTURE_IMAGES]}
                for offset in range(0, len(locators), MAX_CAPTURE_IMAGES)],
        }
        self._validate_intent(intent)
        reference = RemovalShardReference(parent_id, self.store.scope.key, _digest(intent))
        payload = {"schema_version": 1, "kind": "tag_removal_continuation",
            "status": "prepared", "intent": intent, "intent_sha256": reference.intent_sha256}
        with self._guard():
            self._publish(path, payload)
            self._load(reference)
        return reference

    def _publish(self, path, payload):
        """Publish verified immutable bytes; a conflict never replaces evidence."""
        _reject_reparse(path)
        raw = _canonical_bytes(payload) + b"\n"
        if len(raw) > MAX_RECEIPT_BYTES:
            raise HistoryError("Removal continuation exceeds its receipt byte bound.")
        if path.exists():
            raise HistoryError("This removal receipt already exists. Review its saved receipt.")
        path.parent.mkdir(parents=True, exist_ok=True)
        staged = path.with_name(f".{path.stem}-{uuid4().hex}.tmp")
        _reject_reparse(staged)
        try:
            _atomic_write_text(staged, raw.decode("utf-8"))
            with staged.open("rb") as stream:
                staged_raw = stream.read(len(raw) + 1)
            if staged_raw != raw:
                raise HistoryError("Removal continuation staging failed read-back.")
            if os.name == "nt":
                os.rename(staged, path)
            else:
                os.link(staged, path)
            _reject_reparse(path)
            with path.open("rb") as stream:
                published_raw = stream.read(len(raw) + 1)
            if published_raw != raw:
                raise HistoryError("Removal continuation publication failed read-back. Preserve its records.")
        finally:
            staged.unlink(missing_ok=True)

    def load(self, reference):
        """Read only a selected receipt, holding changed/unknown authority."""
        with self._guard():
            return self._load(reference)

    def _load(self, reference):
        if (not isinstance(reference, RemovalShardReference)
                or reference.scope_key != self.store.scope.key
                or type(reference.intent_sha256) is not str or not _HASH.fullmatch(reference.intent_sha256)):
            raise HistoryError("Removal continuation reference belongs to different authority.")
        payload = self._read_payload(self._path(reference.parent_id))
        if (not isinstance(payload, dict) or type(payload.get("schema_version")) is not int
                or payload["schema_version"] != 1 or payload.get("kind") != "tag_removal_continuation"
                or payload.get("status") != "prepared" or set(payload) != {
                    "schema_version", "kind", "status", "intent", "intent_sha256"}):
            raise HistoryError("Removal continuation has an unsupported state. Preserve its records.")
        intent = payload["intent"]
        self._validate_intent(intent)
        if (not isinstance(intent, dict) or payload["intent_sha256"] != reference.intent_sha256
                or _digest(intent) != reference.intent_sha256
                or intent.get("parent_id") != reference.parent_id
                or intent.get("scope_key") != reference.scope_key
                or intent.get("configuration_token") != self.descriptor.token):
            raise HistoryError("Removal continuation changed after review. Preserve its records.")
        return payload

    def _read_payload(self, path):
        _reject_reparse(path)
        try:
            with path.open("rb") as stream:
                raw = stream.read(MAX_RECEIPT_BYTES + 1)
            if len(raw) > MAX_RECEIPT_BYTES:
                raise HistoryError("Removal continuation exceeds its receipt byte bound.")
            def unique(pairs):
                value = {}
                for key, item in pairs:
                    if key in value:
                        raise ValueError("Duplicate receipt field")
                    value[key] = item
                return value
            def invalid_constant(_value):
                raise ValueError("Non-JSON receipt number")
            payload = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)
        except (OSError, UnicodeError, ValueError, RecursionError) as error:
            raise HistoryError("Removal continuation is unavailable or malformed. Preserve its records.") from error
        return payload

    def _outcome_path(self, shard, child_operation_id, attempt_id):
        for value in (child_operation_id, attempt_id):
            if type(value) is not str or not _ID.fullmatch(value):
                raise HistoryError("Removal outcome needs exact child and attempt identities.")
        path = self._path(shard.parent_id).parent / "children" / child_operation_id / "outcomes" / f"{attempt_id}.json"
        _reject_reparse(path)
        if not path.resolve().is_relative_to(self.store.scope.history_root):
            raise HistoryError("Removal outcome escaped its private history zone.")
        return path

    @staticmethod
    def _child(intent, operation_id):
        child = next((value for value in intent["children"] if value["operation_id"] == operation_id), None)
        if child is None:
            raise HistoryError("This child is outside the prepared removal membership.")
        return child

    def record_child_outcome(self, reference, child_operation_id, result, *, attempt_id=None):
        """Retain native observations, not current image or retirement authority.

        No record is reread here: observations were captured under native image
        locks. A later deliberate review must freshly verify them. Missing
        receipts after a crash require reconciliation, never inferred success.
        """
        from .image_tag_removal import ImageTagRemovalApplyResult, ImageTagRemovalApplyItem, ImageTagRemovalEvidence
        attempt_id = uuid4().hex if attempt_id is None else attempt_id
        with self._guard():
            intent = self._load(reference)["intent"]
            child = self._child(intent, child_operation_id)
            if (not isinstance(result, ImageTagRemovalApplyResult) or result.operation_id
                    or result.history_operation_id != child_operation_id
                    or type(result.cancelled) is not bool or type(result.history_interrupted) is not bool
                    or not isinstance(result.items, list)
                    or len(result.items) != len(child["locators"])):
                raise HistoryError("Retain the exact native child outcome, including every prepared member.")
            items = []
            for locator, item in zip(child["locators"], result.items):
                if (not isinstance(item, ImageTagRemovalApplyItem)
                        or self.store.scope.image(item.image) != self.store.scope.image(self.store.scope.library_root / locator)
                        or (item.evidence is not None and not isinstance(item.evidence, ImageTagRemovalEvidence))):
                    raise HistoryError("Removal outcome does not match its exact prepared member.")
                if item.version_id != (item.evidence.committed_version_id if item.evidence is not None else ""):
                    raise HistoryError("Removal outcome disagrees with its committed version.")
                items.append({"locator": locator, "status": item.status, "error": item.error,
                    "evidence": asdict(item.evidence) if item.evidence is not None else None})
            body = {"schema_version": 1, "kind": "tag_removal_child_outcome",
                "parent_id": reference.parent_id, "scope_key": reference.scope_key,
                "intent_sha256": reference.intent_sha256, "child_operation_id": child_operation_id,
                "attempt_id": attempt_id, "cancelled": result.cancelled,
                "history_interrupted": result.history_interrupted, "items": items}
            self._validate_outcome(body, reference, child)
            saved = RemovalChildOutcomeReference(reference, child_operation_id, attempt_id, _digest(body))
            self._publish(self._outcome_path(reference, child_operation_id, attempt_id),
                {**body, "outcome_sha256": saved.outcome_sha256})
            self._load_outcome(saved)
        return saved

    def load_child_outcome(self, reference):
        """Reopen one exact selected attempt; no automatic latest-attempt choice."""
        with self._guard():
            return self._load_outcome(reference)

    def verify_child_outcome(self, reference, removal_service):
        """Recheck every member of one observed-complete selected attempt.

        Configuration and image locks are acquired by the existing verifier,
        after the receipt lock is released. Never nest distinct settings-lock
        factories. Sequential checks are not a globally frozen image snapshot,
        and this method grants no vocabulary-retirement authority.
        """
        from .history_versions import HistoryEntityRef
        from .image_tag_removal import ImageTagRemovalEvidence
        payload = self.load_child_outcome(reference)
        if (payload["cancelled"] or payload["history_interrupted"]
                or any(item["status"] not in {"changed", "already_absent"} for item in payload["items"])):
            raise HistoryError("This removal attempt did not complete every image. Review its completed changes and remaining work.")
        intent = self.load(reference.shard)["intent"]
        images = []
        for item in payload["items"]:
            values = item["evidence"]
            proof = ImageTagRemovalEvidence(entity=HistoryEntityRef(**values["entity"]),
                **{key: value for key, value in values.items() if key != "entity"})
            images.append(removal_service.verify_evidence(self.configuration, self.descriptor, proof, intent["target_ids"]))
        # Reject a changed receipt or configuration during sequential review.
        self.load_child_outcome(reference)
        return tuple(images)

    def _load_outcome(self, reference):
        if (not isinstance(reference, RemovalChildOutcomeReference)
                or type(reference.outcome_sha256) is not str or not _HASH.fullmatch(reference.outcome_sha256)):
            raise HistoryError("Removal outcome reference is unavailable or changed.")
        intent = self._load(reference.shard)["intent"]
        child = self._child(intent, reference.child_operation_id)
        payload = self._read_payload(self._outcome_path(reference.shard, reference.child_operation_id, reference.attempt_id))
        if not isinstance(payload, dict) or "outcome_sha256" not in payload:
            raise HistoryError("Removal outcome is malformed. Preserve its records.")
        body = {key: value for key, value in payload.items() if key != "outcome_sha256"}
        self._validate_outcome(body, reference.shard, child)
        if (body["attempt_id"] != reference.attempt_id or payload["outcome_sha256"] != reference.outcome_sha256
                or _digest(body) != reference.outcome_sha256):
            raise HistoryError("Removal outcome changed after review. Preserve its records.")
        return payload

    def _validate_outcome(self, body, reference, child):
        fields = {"schema_version", "kind", "parent_id", "scope_key", "intent_sha256",
            "child_operation_id", "attempt_id", "cancelled", "history_interrupted", "items"}
        if (set(body) != fields or type(body["schema_version"]) is not int or body["schema_version"] != 1
                or body["kind"] != "tag_removal_child_outcome" or body["parent_id"] != reference.parent_id
                or body["scope_key"] != reference.scope_key or body["intent_sha256"] != reference.intent_sha256
                or body["child_operation_id"] != child["operation_id"]
                or type(body["attempt_id"]) is not str or not _ID.fullmatch(body["attempt_id"])
                or type(body["cancelled"]) is not bool or type(body["history_interrupted"]) is not bool
                or not isinstance(body["items"], list) or len(body["items"]) != len(child["locators"])):
            raise HistoryError("Removal outcome has unsupported authority or bounds.")
        statuses = {"changed", "already_absent", "stale", "failed", "held", "interrupted", "not_processed"}
        for locator, item in zip(child["locators"], body["items"]):
            if (not isinstance(item, dict) or set(item) != {"locator", "status", "error", "evidence"}
                    or item["locator"] != locator or type(item["status"]) is not str or item["status"] not in statuses
                    or type(item["error"]) is not str or (item["error"] and not _bounded_text(item["error"], 4096))):
                raise HistoryError("Removal outcome member is malformed or outside its scope.")
            proof = item["evidence"]
            if item["status"] not in {"changed", "already_absent"}:
                if proof is not None:
                    raise HistoryError("Held removal members cannot claim verified evidence.")
                continue
            expected = {"entity", "child_operation_id", "record_token", "observed_head_version_id", "committed_version_id"}
            if not isinstance(proof, dict) or set(proof) != expected or proof["child_operation_id"] != child["operation_id"]:
                raise HistoryError("Completed removal member needs exact native observation evidence.")
            entity = proof["entity"]
            if (not isinstance(entity, dict) or set(entity) != {"scope_key", "entity_id", "locator", "source_token"}
                    or entity["scope_key"] != reference.scope_key
                    or any(type(entity[key]) is not str or not pattern.fullmatch(entity[key])
                        for key, pattern in (("entity_id", _ID), ("source_token", _HASH)))
                    or not _bounded_text(entity["locator"], 2048)
                    or Path(entity["locator"]).is_absolute()
                    or self.store.scope.image(self.store.scope.library_root / entity["locator"]) != self.store.scope.image(self.store.scope.library_root / locator)
                    or type(proof["record_token"]) is not str
                    or (proof["record_token"] != "missing" and not _HASH.fullmatch(proof["record_token"]))
                    or any(type(proof[key]) is not str or (proof[key] and not _ID.fullmatch(proof[key]))
                        for key in ("observed_head_version_id", "committed_version_id"))):
                raise HistoryError("Removal observation has invalid image/version authority.")
            if item["status"] == "changed":
                if (not proof["committed_version_id"] or proof["committed_version_id"] != proof["observed_head_version_id"]
                        or proof["record_token"] == "missing"):
                    raise HistoryError("Changed removal member needs its verified committed version.")
            elif proof["committed_version_id"]:
                raise HistoryError("Already-absent removal members cannot claim a new version.")
        if body["history_interrupted"] != any(item["status"] == "interrupted" for item in body["items"]):
            raise HistoryError("Removal outcome has contradictory recovery state.")

    def _validate_intent(self, intent):
        expected = {"parent_id", "scope_key", "configuration_token", "target_ids",
            "retirement_expectation", "peer_scope_keys", "children"}
        if not isinstance(intent, dict) or set(intent) != expected:
            raise HistoryError("Removal continuation intent has unsupported fields.")
        targets, peers, children = (intent[key] for key in ("target_ids", "peer_scope_keys", "children"))
        if (type(intent["parent_id"]) is not str or not _ID.fullmatch(intent["parent_id"])
                or intent["scope_key"] != self.store.scope.key
                or intent["configuration_token"] != self.descriptor.token
                or type(intent["retirement_expectation"]) is not str
                or not _HASH.fullmatch(intent["retirement_expectation"])
                or not isinstance(targets, list) or not 1 <= len(targets) <= 1000
                or any(not _bounded_text(value, 512) for value in targets)
                or len(set(targets)) != len(targets)
                or not isinstance(peers, list) or not 1 <= len(peers) <= 1000
                or any(type(value) is not str or not _HASH.fullmatch(value) for value in peers)
                or len(set(peers)) != len(peers) or self.store.scope.key not in peers
                or not isinstance(children, list) or not 1 <= len(children) <= MAX_SHARD_IMAGES):
            raise HistoryError("Removal continuation intent has invalid authority or bounds.")
        operations, members = set(), set()
        for child in children:
            if (not isinstance(child, dict) or set(child) != {"operation_id", "locators"}
                    or type(child["operation_id"]) is not str or not _ID.fullmatch(child["operation_id"])
                    or child["operation_id"] in operations
                    or not isinstance(child["locators"], list)
                    or not 1 <= len(child["locators"]) <= MAX_CAPTURE_IMAGES):
                raise HistoryError("Removal continuation child is duplicate or oversized.")
            operations.add(child["operation_id"])
            for locator in child["locators"]:
                if (not _bounded_text(locator, 2048) or Path(locator).is_absolute()):
                    raise HistoryError("Removal continuation has an invalid private locator.")
                image = self.store.scope.image(self.store.scope.library_root / locator)
                key = os.path.normcase(str(image))
                if key in members:
                    raise HistoryError("Removal continuation repeats an image member.")
                members.add(key)
        if len(members) > MAX_SHARD_IMAGES or os.path.normcase(str(self.anchor)) not in members:
            raise HistoryError("Removal continuation membership exceeds its admitted scope.")
