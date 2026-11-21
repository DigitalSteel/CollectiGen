"""Private bounded native removal execution; no parent retirement authority.

Reserve before admitting image contexts. A saved reservation is never replayed:
lost outcome publication is reconciled through selected native observations.
Receipts stay in the owning image-history zone, not application-global storage.
"""
from dataclasses import asdict, dataclass
from copy import deepcopy
from uuid import uuid4

from .history_versions import HistoryEntityRef, HistoryError, read_record, record_token
from .history_workflow import HistoryCaptureOperation
from .image_record import ImageRecord
from .image_tag_batch import image_tag_batch_fingerprint
from .image_tag_removal import (
    ImageTagRemovalApplyItem, ImageTagRemovalApplyResult, ImageTagRemovalEvidence,
    ImageTagRemovalPreview,
)
from .tag_removal_continuation import (
    RemovalChildOutcomeReference, RemovalShardReference, _HASH, _ID, _digest,
)


@dataclass(frozen=True)
class RemovalChildExecutionReference:
    shard: RemovalShardReference
    child_operation_id: str
    attempt_id: str
    execution_sha256: str


class RemovalChildExecutor:
    """One explicitly selected child; never resolve peers or roll back a batch."""

    def __init__(self, continuation, removal_service):
        self.continuation, self.removal = continuation, removal_service

    def _paths(self, shard, child_id):
        store = self.continuation
        # Reuse the zone's checked outcome path and exact identity validation.
        parent = store._outcome_path(shard, child_id, child_id).parent.parent
        return parent / "execution-reserved.json", parent / "execution-admitted.json"

    def execute(self, shard, child_id, reviewed_preview, *, cancelled=lambda: False, progress=None):
        """Run once after caller review, retaining cancellation and partial saves.

        This only executes one zone-local child. The caller still owns all-peer
        review, current retirement-plan admission and deliberate user approval.
        """
        store = self.continuation
        # The UI can retain/change its review object while worker admission runs.
        # Native apply must consume this owned snapshot, not caller-owned lists.
        reviewed_preview = deepcopy(reviewed_preview)
        intent = store.load(shard)["intent"]
        child = store._child(intent, child_id)
        images = tuple(store.store.scope.image(store.store.scope.library_root / locator)
            for locator in child["locators"])
        if (not isinstance(reviewed_preview, ImageTagRemovalPreview) or not reviewed_preview.ready
                or [target.stable_id for target in reviewed_preview.targets] != intent["target_ids"]
                or len(reviewed_preview.items) != len(images)
                or any(store.store.scope.image(item.image) != image
                    for item, image in zip(reviewed_preview.items, images))):
            raise HistoryError("Review the exact prepared child and selected Tag identities before removal.")
        operation = HistoryCaptureOperation(store.configuration, images,
            operation_id=child_id, operation_kind="image_tag_removal",
            reason="Remove explicitly selected confirmed Tags", cancelled=cancelled)
        if any(descriptor.token != store.descriptor.token or descriptor.scope().key != shard.scope_key
                for descriptor in operation.members.values()):
            raise HistoryError("The child no longer belongs to its exact prepared history zone.")
        reserved, admitted = self._paths(shard, child_id)
        attempt = uuid4().hex
        reservation = {"schema_version": 1, "kind": "tag_removal_child_reservation",
            "parent_id": shard.parent_id, "scope_key": shard.scope_key,
            "intent_sha256": shard.intent_sha256, "child_operation_id": child_id,
            "attempt_id": attempt}
        with store._guard():
            store._load(shard)
            store._publish(reserved, reservation)
            if store._read_payload(reserved) != reservation:
                raise HistoryError("Execution reservation changed. Preserve this attempt; do not repeat it.")
        members = []
        for image, preview in zip(images, reviewed_preview.items):
            context = operation.context_for(image)
            with context.locked(image):
                if context.store.has_pending(context.entity):
                    raise HistoryError("This child needs exact-image history recovery before removal.")
                raw = read_record(image.with_suffix(".tags.json"))
                fingerprint = image_tag_batch_fingerprint(image)
                values = self.removal._target_values(ImageRecord(image), set(intent["target_ids"]))
                status = "will_remove" if values else "already_absent"
                if (fingerprint != preview.fingerprint or status != preview.status
                        or tuple(values) != preview.values):
                    raise HistoryError("Image Knowledge changed after review. Preserve the reserved attempt.")
                head = context.store.current_head(context.entity)
                members.append({"locator": image.relative_to(store.store.scope.library_root).as_posix(),
                    "entity": asdict(context.entity), "record_token": record_token(raw),
                    "head_version_id": head.version_id if head else "",
                    "fingerprint": fingerprint, "preview_status": status})
        body = {**reservation, "kind": "tag_removal_child_execution",
            "reservation_sha256": _digest(reservation), "members": members}
        reference = RemovalChildExecutionReference(shard, child_id, attempt, _digest(body))
        with store._guard():
            store._load(shard)
            if store._read_payload(reserved) != reservation:
                raise HistoryError("Execution reservation changed before admission.")
            store._publish(admitted, {**body, "execution_sha256": reference.execution_sha256})
            self._load(reference)
        # No receipt/settings lock remains held while native image locks execute.
        result = self.removal.apply(reviewed_preview, history_operation=operation,
            should_cancel=cancelled, progress=progress)
        outcome = store.record_child_outcome(shard, child_id, result, attempt_id=attempt)
        return reference, outcome, result

    def load(self, reference):
        with self.continuation._guard():
            return self._load(reference)

    def open_selected(self, shard, child_id):
        """Open this named child, never choose an inferred latest execution."""
        store = self.continuation
        with store._guard():
            store._child(store._load(shard)["intent"], child_id)
            _, admitted = self._paths(shard, child_id)
            payload = store._read_payload(admitted)
            if not isinstance(payload, dict):
                raise HistoryError("This reserved child has no admitted execution; review it without replay.")
            reference = RemovalChildExecutionReference(shard, child_id,
                payload.get("attempt_id"), payload.get("execution_sha256"))
            self._load(reference)
            return reference

    def _load(self, reference):
        store = self.continuation
        if (not isinstance(reference, RemovalChildExecutionReference)
                or type(reference.attempt_id) is not str or not _ID.fullmatch(reference.attempt_id)
                or type(reference.execution_sha256) is not str or not _HASH.fullmatch(reference.execution_sha256)):
            raise HistoryError("Choose the exact admitted child execution reference.")
        intent = store._load(reference.shard)["intent"]
        child = store._child(intent, reference.child_operation_id)
        reserved, admitted = self._paths(reference.shard, reference.child_operation_id)
        reservation = store._read_payload(reserved)
        expected = {"schema_version": 1, "kind": "tag_removal_child_reservation",
            "parent_id": reference.shard.parent_id, "scope_key": reference.shard.scope_key,
            "intent_sha256": reference.shard.intent_sha256,
            "child_operation_id": reference.child_operation_id, "attempt_id": reference.attempt_id}
        payload = store._read_payload(admitted)
        if not isinstance(payload, dict):
            raise HistoryError("Execution admission is unavailable. Preserve the reserved attempt.")
        body = {key: value for key, value in payload.items() if key != "execution_sha256"}
        if (not isinstance(reservation, dict) or type(reservation.get("schema_version")) is not int
                or type(body.get("schema_version")) is not int
                or reservation != expected or set(payload) != {*expected, "reservation_sha256", "members", "execution_sha256"}
                or any(body.get(key) != value for key, value in expected.items() if key != "kind")
                or body.get("kind") != "tag_removal_child_execution"
                or body.get("reservation_sha256") != _digest(expected)
                or payload.get("execution_sha256") != reference.execution_sha256
                or _digest(body) != reference.execution_sha256
                or not isinstance(body.get("members"), list)
                or len(body["members"]) != len(child["locators"])):
            raise HistoryError("Execution evidence changed or is malformed. Preserve its records.")
        for locator, member in zip(child["locators"], body["members"]):
            if (not isinstance(member, dict) or set(member) != {"locator", "entity", "record_token",
                    "head_version_id", "fingerprint", "preview_status"} or member["locator"] != locator
                    or type(member["preview_status"]) is not str
                    or member["preview_status"] not in {"will_remove", "already_absent"}
                    or type(member["fingerprint"]) is not str
                    or not _HASH.fullmatch(member["fingerprint"])
                    or type(member["record_token"]) is not str
                    or (member["record_token"] != "missing" and not _HASH.fullmatch(member["record_token"]))
                    or type(member["head_version_id"]) is not str
                    or (member["head_version_id"] and not _ID.fullmatch(member["head_version_id"]))):
                raise HistoryError("Execution member has invalid scope or observations.")
            entity = member["entity"]
            if (not isinstance(entity, dict) or set(entity) != {"scope_key", "entity_id", "locator", "source_token"}
                    or entity["scope_key"] != reference.shard.scope_key or entity["locator"] != locator
                    or type(entity["entity_id"]) is not str or not _ID.fullmatch(entity["entity_id"])
                    or type(entity["source_token"]) is not str or not _HASH.fullmatch(entity["source_token"])):
                raise HistoryError("Execution entity belongs to different image authority.")
        return payload

    def reconcile(self, reference):
        """Observe selected native commits; never bind, recover, replay or undo.

        A reservation without admitted entity observations is held. A partially
        completed child retains unfinished members for a separate fresh review.
        """
        store = self.continuation
        payload = self.load(reference)
        path = store._outcome_path(reference.shard, reference.child_operation_id, reference.attempt_id)
        outcome = None
        with store._guard():
            if path.exists():
                existing = store._read_payload(path)
                outcome = RemovalChildOutcomeReference(reference.shard, reference.child_operation_id,
                    reference.attempt_id, existing.get("outcome_sha256", "") if isinstance(existing, dict) else "")
                store._load_outcome(outcome)
        if outcome is not None:
            observed = store.load_child_outcome(outcome)
            for item in observed["items"]:
                if item["evidence"] is None:
                    continue  # Retained unfinished member, never completion proof.
                values = item["evidence"]
                proof = ImageTagRemovalEvidence(entity=HistoryEntityRef(**values["entity"]),
                    **{key: value for key, value in values.items() if key != "entity"})
                self.removal.verify_evidence(store.configuration, store.descriptor, proof,
                    store.load(reference.shard)["intent"]["target_ids"])
            self.load(reference)
            store.load_child_outcome(outcome)
            return outcome
        intent = store.load(reference.shard)["intent"]
        result = ImageTagRemovalApplyResult(history_operation_id=reference.child_operation_id)
        for member in payload["members"]:
            entity = HistoryEntityRef(**member["entity"])
            image = store.store.scope.image(store.store.scope.library_root / member["locator"])
            with store.configuration.write_guard(store.descriptor, path=image), store.store.locked(image):
                store.store.validate_entity(entity)
                if store.store.has_pending(entity):
                    raise HistoryError("This saved child needs exact-image history recovery, not replay.")
                raw = read_record(image.with_suffix(".tags.json"))
                head = store.store.current_head(entity)
                token, head_id = record_token(raw), head.version_id if head else ""
                absent = not self.removal._target_values(ImageRecord(image), set(intent["target_ids"]))
                unchanged = token == member["record_token"] and head_id == member["head_version_id"]
                committed = ""
                if unchanged:
                    status = "already_absent" if member["preview_status"] == "already_absent" and absent else "not_processed"
                    if status == "already_absent" and image_tag_batch_fingerprint(image) != member["fingerprint"]:
                        raise HistoryError("Originally absent image changed after child admission.")
                else:
                    if (not absent or head is None or head.operation_id != reference.child_operation_id
                            or head.origin != "save" or head.operation_kind != "image_tag_removal"
                            or head.provenance != "native" or head.restored_from
                            or store.store.payload(entity, head.snapshot) != raw
                            or member["preview_status"] != "will_remove"):
                        raise HistoryError("Saved image state is ambiguous or changed; review it without replay.")
                    parent = store.store.version(entity, head.parent_id)
                    if record_token(store.store.payload(entity, parent.snapshot)) != member["record_token"]:
                        raise HistoryError("Removal before-state no longer matches the admitted image.")
                    if parent.version_id != member["head_version_id"]:
                        if (parent.operation_id != reference.child_operation_id
                                or parent.origin not in {"baseline", "observed-current"}
                                or parent.operation_kind != "image_tag_removal" or parent.provenance != "native"
                                or parent.parent_id != member["head_version_id"]):
                            raise HistoryError("Removal history chain differs from the admitted before-state.")
                    status, committed = "changed", head.version_id
                evidence = (ImageTagRemovalEvidence(entity, reference.child_operation_id,
                    token, head_id, committed) if status != "not_processed" else None)
                latest = store.store.current_head(entity)
                if (read_record(image.with_suffix(".tags.json")) != raw
                        or (latest.version_id if latest else "") != head_id
                        or store.store.validate_entity(entity) != image or store.store.has_pending(entity)):
                    raise HistoryError("Image authority changed during saved-outcome observation; review it without replay.")
                result.items.append(ImageTagRemovalApplyItem(image, status, version_id=committed,
                    evidence=evidence, error="Needs a fresh reviewed removal attempt." if evidence is None else ""))
        self.load(reference)
        return store.record_child_outcome(reference.shard, reference.child_operation_id, result,
            attempt_id=reference.attempt_id)
