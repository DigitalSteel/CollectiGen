"""Detached native refinement reads; no Qt objects, catalog writers or scheduler.

Preparation inspects only already-loaded native values. Observation owns filesystem
reads and obtains its own canonical admission on the calling worker thread.
An observation is evidence, never permission to stage or save an image.
"""
from __future__ import annotations

from contextlib import nullcontext
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import Callable

from .relation_native_snapshot import NativeRefinementSnapshot, detach_live_inputs
from .relation_rule_service import FrozenPayload, RuleAdmissionError
from .knowledge_lifecycle import LifecycleEnvelope


@dataclass(frozen=True)
class ParticipantRead:
    label: str
    path: str
    digest: str


@dataclass(frozen=True, init=False)
class NativeObservationRequest:
    payload: FrozenPayload
    # Original typed envelopes are deeply immutable; serialization belongs to the worker.
    tag_lifecycle: LifecycleEnvelope | None
    category_lifecycle: LifecycleEnvelope | None
    participants: tuple[ParticipantRead, ...]
    authority_fingerprints: tuple[tuple[str, str], ...]
    admission_root: str | None
    default_pair: tuple[str, str, str, bytes | None] | None

    def __init__(self, *_args, **_kwargs):
        raise TypeError("Use prepare_native_observation with original native participants")


def _digest(raw):
    return sha256(raw).hexdigest() if raw is not None else 'missing'


def prepare_native_observation(knowledge, categories, semantic, policies, annotation,
                               *, source_id, source_value, extra_dependencies):
    """Detach loaded values without opening files, acquiring locks or constructing stores."""
    from .annotation import ImageAnnotation
    from .category_registry import CategoryRegistry
    from .confirmed_tag_identity import active_refinement_inputs, image_tag_occurrences
    from .consumer_policies import ConsumerPolicyResolver
    from .tag_database import TagDatabase
    from .tag_semantic_relationships import TagSemanticRelationshipService

    if not (isinstance(knowledge, TagDatabase) and isinstance(categories, CategoryRegistry)
            and isinstance(semantic, TagSemanticRelationshipService) and semantic.tags is knowledge
            and isinstance(policies, ConsumerPolicyResolver) and isinstance(annotation, ImageAnnotation)):
        raise RuleAdmissionError('Original native refinement participants are required')
    root = knowledge.path.parent.absolute()
    if categories.user_path.parent.absolute() != root or semantic.workspace.user_store.path.parent.absolute() != root:
        raise RuleAdmissionError('Refinement participants belong to different native profiles')
    admission = semantic.rule_pair_admission
    if (getattr(knowledge, 'rule_pair_admission', None) != admission
            or admission is not None and (not admission.owns(knowledge.path, 'knowledge')
                                          or semantic.workspace.user_store.path.absolute() != admission.root/'relationships.json')):
        raise RuleAdmissionError('Saved Knowledge binding changed; reopen before refinement')
    if policies.authority_error:
        raise RuleAdmissionError('Consumer policy authority is unavailable')
    participants = [ParticipantRead('tags', str(knowledge.path.absolute()), _digest(knowledge._loaded_bytes))]
    for index, (path, digest) in enumerate(categories._loaded_source_fingerprints.items()):
        participants.append(ParticipantRead('categories.'+str(index), str(Path(path).absolute()),
                                           digest.hex() if digest else 'missing'))
    for label, store in (('relationships.default', semantic.workspace.default_store),
                         ('relationships.user', semantic.workspace.user_store)):
        participants.append(ParticipantRead(label, str(store.path.absolute()), _digest(store._loaded_bytes)))
    for index, store in enumerate(policies.stores):
        participants.append(ParticipantRead('policy.'+str(index), str(store.path.absolute()), _digest(store._loaded_bytes)))
    context = getattr(knowledge, '_default_identity_context', None)
    default_pair = None
    if context is not None:
        from .default_tag_identity import document_revision
        tracking = Path(context.tracking_identity)
        if (context.tags_identity != str(knowledge.path.absolute()) or tracking.parent.absolute() != root
                or context.tags_revision != document_revision(knowledge._loaded_bytes)
                or context.generation != knowledge.default_identity_generation):
            raise RuleAdmissionError('Native default identity participant binding changed')
        default_pair = (context.tags_identity, context.tracking_identity, context.revision,
                        knowledge._loaded_bytes)
    graph = semantic.effective_relationships
    inputs = active_refinement_inputs(knowledge, categories, graph, source_id)
    occurrences = image_tag_occurrences(annotation, source_value)
    if not occurrences:
        raise RuleAdmissionError('No confirmed structured source occurrence is available')
    envelope = knowledge.lifecycle_envelope
    source_ref = envelope.active_reference(source_id) if envelope is not None else None
    if envelope is not None and source_ref is None:
        raise RuleAdmissionError('Source has no active native incarnation')
    category_envelope = categories.lifecycle_envelope
    if envelope is not None and category_envelope is not None:
        from .knowledge_lifecycle import validate_namespace_pair
        validate_namespace_pair(envelope, category_envelope)
    import json
    payload = FrozenPayload.capture(dict(
        interface_version=1, mode='native_live_refinement', source_id=source_id, source_value=source_value,
        inputs=detach_live_inputs(inputs), records={tid:knowledge.tags[tid].to_dict() for tid in inputs['displays']},
        graph=[row.to_dict() for row in graph], policies=[row.to_dict() for row in policies.records],
        source_incarnation=source_ref.payload() if source_ref is not None else None,
        lifecycle_status='enrolled' if envelope is not None else 'legacy_incarnation_unavailable',
        categories={cid:record.to_dict() for cid,record in categories.categories.items()},
        native_identity=dict(removed_ids=sorted(knowledge.removed_tag_ids), redirects=knowledge.merged_tag_ids,
            default_generation=knowledge.default_identity_generation,
            default_context_revision=getattr(context, 'revision', None),
            default_context_mappings=dict(getattr(context, 'mappings', {}))),
        image=annotation.to_dict(), occurrences=json.loads(json.dumps([asdict(row) for row in occurrences])),
        extra_dependencies=extra_dependencies))
    request = object.__new__(NativeObservationRequest)
    for key, value in dict(payload=payload, tag_lifecycle=envelope, category_lifecycle=category_envelope,
                           participants=tuple(participants),
                           authority_fingerprints=tuple(semantic._authority_fingerprints),
                           admission_root=str(admission.root) if admission is not None else None,
                           default_pair=default_pair).items():
        object.__setattr__(request, key, value)
    return request


def observe_native_request(request: NativeObservationRequest, *, checkpoint: Callable[[], bool] = lambda: True):
    """Read on the calling thread; cancellation never returns a partial snapshot.

    The checkpoint must be a nonblocking cancellation predicate, not a pausing
    wait: admission must not be held while waiting for a user to resume a job.
    """
    if type(request) is not NativeObservationRequest:
        raise RuleAdmissionError('A detached native observation request is required')
    def check():
        if not checkpoint():
            raise InterruptedError('Refinement observation cancelled before staging')
    def read(path):
        check()
        target = Path(path)
        raw = target.read_bytes() if target.exists() else None
        check()
        return raw
    check()
    if request.admission_root is not None:
        from .automation_rule_conversion import RulePairAdmission
        admission = RulePairAdmission(request.admission_root).admit(existing_directory=True)
    else:
        admission = nullcontext()
    with admission:
        check()
        for path, expected in request.authority_fingerprints:
            if _digest(read(path)) != expected:
                raise RuleAdmissionError('Shipped relationship authority changed; reload before refinement')
        participants = {}
        for item in request.participants:
            raw = read(item.path)
            if _digest(raw) != item.digest:
                raise RuleAdmissionError('Native participant changed; reload before refinement')
            parent = Path(item.path).parent.stat()
            participants[item.label] = dict(path=item.path, sha256=item.digest,
                                             parent_identity=[parent.st_dev, parent.st_ino])
        if request.default_pair is not None:
            from .default_tag_identity import pair_revision
            tags_path, tracking_path, revision, tags_raw = request.default_pair
            tracking = read(tracking_path)
            if pair_revision(tags_raw, tracking, tags_path, tracking_path) != revision:
                raise RuleAdmissionError('Native default identity pair changed; reload before refinement')
            parent = Path(tracking_path).parent.stat()
            participants['default_tracking'] = dict(path=tracking_path, sha256=_digest(tracking),
                                                    parent_identity=[parent.st_dev, parent.st_ino])
        check()
        row = request.payload.to_value()
        import json
        row['tag_lifecycle'] = (json.loads(request.tag_lifecycle.to_bytes())
                                if request.tag_lifecycle is not None else None)
        row['category_lifecycle'] = (json.loads(request.category_lifecycle.to_bytes())
                                     if request.category_lifecycle is not None else None)
        row['participants'] = participants
        check()
        snapshot = NativeRefinementSnapshot(FrozenPayload.capture(row))
        check()
        return snapshot
