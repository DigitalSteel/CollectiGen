from __future__ import annotations

from contextlib import ExitStack

import copy
from contextlib import contextmanager
import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable
from types import SimpleNamespace

from .annotation import ImageAnnotation
from .batch_preparation import BatchPreparationService
from .ai_interrogation import _preparation_record
from .image_record import ImageRecord
from .operation_journal import JournalOperation, OperationJournal
from .history_configuration import HistoryConfigurationError, path_key
from .history_versions import HistoryError
from .image_knowledge_history import HistoryWriteInterrupted
from .preferred_caption_preparation import (
    PreferredCaptionPreparationApplyResult,
    PreferredCaptionPreparationService,
)


CONFIDENCE_PRESETS = {
    "conservative": {
        "label": "Conservative",
        "minimum_tag_votes": 3,
        "external_evidence_vote": True,
        "description": (
            "Requires at least three votes before a known, conflict-free Tag "
            "can be confirmed. Each distinct current AI tagger counts "
            "once; matching typed TXT/Metadata together add one vote."
        ),
    },
    "balanced": {
        "label": "Balanced",
        "minimum_tag_votes": 2,
        "external_evidence_vote": True,
        "description": (
            "Requires at least two votes before a known, conflict-free Tag can "
            "be confirmed. Each distinct current AI tagger counts once; "
            "matching typed TXT/Metadata together add one vote."
        ),
    },
    "permissive": {
        "label": "Permissive — one model",
        "minimum_tag_votes": 1,
        "external_evidence_vote": False,
        "description": (
            "Warning: one current AI model may confirm a known Tag. "
            "TXT/Metadata alone cannot confirm it."
        ),
    },
}


class PreparationStaleError(RuntimeError):
    """A preparation transaction no longer matches current Image Knowledge."""


@dataclass(frozen=True)
class PreparationOptions:
    """The visible, shared choices for one preparation run."""

    read_external_evidence: bool = True
    suggest_sdxl_tags: bool = True
    suggest_plain_language: bool = True
    # ``apply_safe_facts`` remains a compatibility input for callers saved
    # before tag confirmation and preferred-description preparation became
    # independently configurable. New callers should set the two explicit
    # options below.
    apply_safe_facts: bool | None = None
    confirm_safe_tags: bool | None = None
    prepare_preferred_descriptions: bool | None = None
    skip_ai_value: int = 7
    skip_ai_unit: str = "days"
    force_all_ai: bool = False
    allow_memory_pressure: bool = False  # Reviewed task choice, never a saved default.
    confidence_preset: str = "balanced"
    minimum_tag_votes: int | None = None
    count_external_evidence_vote: bool | None = None

    @property
    def maximum_ai_age_seconds(self) -> float:
        multiplier={"hours":3600,"days":86400,"months":30*86400}.get(self.skip_ai_unit,86400)
        return float(max(1,int(self.skip_ai_value))*multiplier)

    @property
    def normalized_confidence_preset(self) -> str:
        value=str(self.confidence_preset or "balanced").strip().casefold()
        configured=(
            self.tag_agreement_requirement(),
            self.uses_external_evidence_vote,
        )
        if value in CONFIDENCE_PRESETS:
            policy=CONFIDENCE_PRESETS[value]
            if configured==(
                int(policy["minimum_tag_votes"]),
                bool(policy["external_evidence_vote"]),
            ):
                return value
        for key,policy in CONFIDENCE_PRESETS.items():
            if configured==(
                int(policy["minimum_tag_votes"]),
                bool(policy["external_evidence_vote"]),
            ):
                return key
        return "custom"

    def tag_agreement_requirement(self, _configured_minimum: int=1) -> int:
        if self.minimum_tag_votes is not None:
            return max(1,min(99,int(self.minimum_tag_votes)))
        value=str(self.confidence_preset or "balanced").strip().casefold()
        policy=CONFIDENCE_PRESETS.get(value,CONFIDENCE_PRESETS["balanced"])
        return int(policy["minimum_tag_votes"])

    @property
    def uses_external_evidence_vote(self) -> bool:
        if self.count_external_evidence_vote is not None:
            return bool(self.count_external_evidence_vote)
        value=str(self.confidence_preset or "balanced").strip().casefold()
        policy=CONFIDENCE_PRESETS.get(value,CONFIDENCE_PRESETS["balanced"])
        return bool(policy["external_evidence_vote"])

    @property
    def allows_single_model_promotion(self) -> bool:
        return self.tag_agreement_requirement()==1

    @property
    def confirms_safe_tags(self) -> bool:
        if self.confirm_safe_tags is not None:
            return bool(self.confirm_safe_tags)
        return True if self.apply_safe_facts is None else bool(self.apply_safe_facts)

    @property
    def prepares_preferred_descriptions(self) -> bool:
        if self.prepare_preferred_descriptions is not None:
            return bool(self.prepare_preferred_descriptions)
        return True if self.apply_safe_facts is None else bool(self.apply_safe_facts)

    @property
    def has_automated_application(self) -> bool:
        return self.confirms_safe_tags or self.prepares_preferred_descriptions


@dataclass
class PreparationImageOutcome:
    image: Path
    expected_ai_passes: int = 0
    tag_model_passes: int = 0
    description_model_passes: int = 0
    ai_passes_skipped: int = 0
    safe_tags_applied: int = 0
    conflicts_held: int = 0
    preferred_description_applied: bool = False
    review_required: bool = False
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False

    @property
    def completed_ai_passes(self) -> int:
        return self.tag_model_passes+self.description_model_passes

    @property
    def status(self) -> str:
        if self.conflicts_held:
            return "conflicted"
        satisfied=self.completed_ai_passes+self.ai_passes_skipped
        if self.errors:
            return "partial" if satisfied or self.preferred_description_applied else "failed"
        if self.cancelled and satisfied<self.expected_ai_passes:
            return "partial"
        if self.expected_ai_passes and not self.completed_ai_passes and self.ai_passes_skipped:
            return "skipped"
        return "completed"

    def detail(self) -> str:
        parts=[]
        if self.completed_ai_passes:
            parts.append(f"{self.completed_ai_passes:,} AI pass(es) completed")
        if self.ai_passes_skipped:
            parts.append(f"{self.ai_passes_skipped:,} current pass(es) reused")
        if self.safe_tags_applied:
            parts.append(f"{self.safe_tags_applied:,} agreed Tag(s) confirmed")
        if self.conflicts_held:
            parts.append(f"{self.conflicts_held:,} conflict(s) held for review")
        if self.preferred_description_applied:
            parts.append("preferred Description updated")
        if self.review_required:
            parts.append("review findings available")
        if self.cancelled and (
            self.completed_ai_passes+self.ai_passes_skipped<self.expected_ai_passes
        ):
            parts.append("cancelled before every requested pass finished")
        if self.errors:
            parts.append("; ".join(dict.fromkeys(self.errors)))
        return "; ".join(parts) or "No changes were needed."

    def as_dict(self) -> dict:
        return {
            "image":str(self.image),"status":self.status,"detail":self.detail(),
            "expected_ai_passes":self.expected_ai_passes,
            "tag_model_passes":self.tag_model_passes,
            "description_model_passes":self.description_model_passes,
            "ai_passes_skipped":self.ai_passes_skipped,
            "safe_tags_applied":self.safe_tags_applied,
            "conflicts_held":self.conflicts_held,
            "preferred_description_applied":self.preferred_description_applied,
            "review_required":self.review_required,
            "errors":list(self.errors),"cancelled":self.cancelled,
        }


@dataclass
class PreparationRunResult:
    images: int = 0
    external_updates: int = 0
    tag_model_passes: int = 0
    description_model_passes: int = 0
    ai_passes_skipped: int = 0
    safe_tags_applied: int = 0
    conflicts_held: int = 0
    preferred_descriptions_applied: int = 0
    preferred_descriptions_held: int = 0
    operation_id: str = ""
    changes_recorded: int = 0
    resumed: bool = False
    review_paths: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False
    outcomes: list[PreparationImageOutcome] = field(default_factory=list)
    history_operation_id: str = ""
    history_coverage: list[dict] = field(default_factory=list)
    history_interrupted: bool = False

    def outcome_counts(self) -> dict[str,int]:
        counts={key:0 for key in ("completed","partial","skipped","conflicted","failed")}
        for outcome in self.outcomes:
            counts[outcome.status]=counts.get(outcome.status,0)+1
        return counts

    def summary_lines(self) -> list[str]:
        lines=[
            (
                f"Prepared {self.images:,} image(s): {self.external_updates:,} "
                f"inward TXT/Metadata evidence refresh(es), "
                f"{self.tag_model_passes + self.description_model_passes:,} AI "
                f"model pass(es), and {self.ai_passes_skipped:,} fresh AI "
                "pass(es) skipped."
            ),
            (
                f"Applied {self.safe_tags_applied:,} safely agreed Tag(s) "
                f"and {self.preferred_descriptions_applied:,} attributable "
                "preferred description update(s)."
            ),
            (
                f"Held {self.conflicts_held:,} Tag conflict(s) and "
                f"{self.preferred_descriptions_held:,} description decision(s) "
                "for review."
            ),
            "Raw source and AI evidence was preserved; ambiguous findings were not confirmed, and source TXT, Metadata, and image files were not rewritten.",
        ]
        if self.cancelled:
            lines.insert(0,(
                "Preparation stopped; completed image changes were kept. Review saved history before starting another preparation."
                if self.history_operation_id else
                "Paused safely after completed image changes were kept. Choose Prepare again with the same scope and choices to resume."
            ))
        elif self.resumed:
            lines.insert(0,"Resumed the prior matching preparation transaction safely.")
        if self.history_interrupted:
            lines.insert(0,"Saved-history preparation stopped. Completed changes were retained; review the affected image and recover its saved history before continuing.")
        counts=self.outcome_counts()
        lines.insert(1,(
            f"Per-image outcomes: {counts['completed']:,} completed, "
            f"{counts['partial']:,} partial, {counts['skipped']:,} skipped, "
            f"{counts['conflicted']:,} conflicted, and {counts['failed']:,} failed."
        ))
        return lines

    def as_page_result(self) -> dict:
        return {
            "processed":self.images,
            "skipped":self.ai_passes_skipped,
            "errors":list(self.errors),
            "summary_lines":self.summary_lines(),
            "review_paths":list(self.review_paths),
            "preparation_operation_id":self.operation_id,
            "preparation_changes_recorded":self.changes_recorded,
            "preparation_resumed":self.resumed,
            "history_operation_id":self.history_operation_id,
            "history_coverage":list(self.history_coverage),
            "history_interrupted":self.history_interrupted,
            "preferred_descriptions_applied":self.preferred_descriptions_applied,
            "cancelled":self.cancelled,
            "outcomes":[outcome.as_dict() for outcome in self.outcomes],
            "outcome_counts":self.outcome_counts(),
        }


@dataclass
class PreparationUndoResult:
    operation_id: str = ""
    changed: int = 0


def _backend_identity(backend) -> dict:
    if backend is None:
        return {}
    provider=getattr(backend,"evidence_identity",None)
    if callable(provider):
        try:
            identity=provider()
        except Exception:
            identity=None
        if isinstance(identity,dict):
            normalized=copy.deepcopy(identity)
            settings=normalized.get("settings")
            if isinstance(settings,dict):
                settings.pop("execution_provider",None)
            return normalized
    return {
        "model_id":str(getattr(backend,"model_id","") or type(backend).__name__),
        "model_revision":str(getattr(backend,"model_revision","") or ""),
        "kind":str(getattr(backend,"kind","") or ""),
    }


def _canonical_digest(value) -> str:
    payload=json.dumps(
        value,sort_keys=True,separators=(",",":"),ensure_ascii=False,default=str,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class _PreparationCaptureContext:
    """Per-run committed receipts; never mutable state on a shared producer."""
    def __init__(self, context):
        self.context = context
        self.version_ids = []
        self.error = ""
        self.interrupted = False

    def __getattr__(self, name):
        return getattr(self.context, name)

    @contextmanager
    def locked(self, image):
        try:
            with self.context.locked(image):
                yield
        except Exception as exc:
            self.error = str(exc)
            self.interrupted = isinstance(exc, HistoryWriteInterrupted)
            raise

    def write(self, *args, **kwargs):
        before = self.store.current_head(self.entity)
        result = self.context.write(*args, **kwargs)
        # Called inside the canonical writer's original configuration/history
        # locks. Return a reference only after the durable commit succeeded.
        head = self.store.current_head(self.entity)
        if head is not None and head != before and head.operation_id == self.operation_id and head.origin in {"save", "restore"}:
            if head.version_id not in self.version_ids:
                self.version_ids.append(head.version_id)
        return result


class UnifiedPreparationService:
    """Run the same evidence, AI, and safe-fact preparation on any page scope."""

    def __init__(
        self,
        knowledge,
        ai_service,
        *,
        preferred_caption_service: PreferredCaptionPreparationService | None = None,
        journal: OperationJournal | None = None,
    ) -> None:
        self.knowledge=knowledge
        self.ai_service=ai_service
        self.preferred_caption_service=preferred_caption_service
        self.journal=journal

    OPERATION_KIND="unified_image_preparation"
    UNDO_KIND="unified_image_preparation_undo"
    POLICY_ID="unified_preparation_confidence"
    POLICY_VERSION=2

    def run(
        self,
        images: Iterable[str | Path],
        options: PreparationOptions,
        *,
        tag_backends=(),
        description_backend=None,
        minimum_tag_agreement: int = 1,
        progress: Callable[[int,int,str],None] | None = None,
        should_cancel: Callable[[],bool] | None = None,
        history_operation=None,
    ) -> PreparationRunResult:
        """Own memory-pressure permission for this preparation call only."""
        selected = tuple(tag_backends) if options.suggest_sdxl_tags else ()
        description = description_backend if options.suggest_plain_language else None
        with ExitStack() as lifetime:
            seen = set()
            for backend in (*selected, *(() if description is None else (description,))):
                if id(backend) in seen:
                    continue
                seen.add(id(backend))
                setter = getattr(backend, "set_runtime_memory_override", None)
                if callable(setter):
                    # Register before setup: a setter that changes state and then
                    # raises must still revoke its task's permission. ExitStack
                    # also attempts every cleanup if another cleanup raises.
                    lifetime.callback(setter, False)
                    setter(bool(options.allow_memory_pressure))
            return self._run_task(
                images, options, tag_backends=selected,
                description_backend=description,
                minimum_tag_agreement=minimum_tag_agreement,
                progress=progress, should_cancel=should_cancel,
                history_operation=history_operation,
            )

    def _run_task(
        self,
        images: Iterable[str | Path],
        options: PreparationOptions,
        *,
        tag_backends=(),
        description_backend=None,
        minimum_tag_agreement: int = 1,
        progress: Callable[[int,int,str],None] | None = None,
        should_cancel: Callable[[],bool] | None = None,
        history_operation=None,
    ) -> PreparationRunResult:
        paths=list(dict.fromkeys(Path(value) for value in images))
        should_cancel=should_cancel or (lambda:False)
        tag_backends=list(tag_backends) if options.suggest_sdxl_tags else []
        description_backend=(
            description_backend if options.suggest_plain_language else None
        )
        preferred=(
            self.preferred_caption_service
            if options.prepares_preferred_descriptions else None
        )
        evidence_units=len(paths) if options.read_external_evidence else 0
        tag_units=self.ai_service.work_units(len(paths),tag_backends)
        if tag_backends:
            tag_units+=len(paths)*(1+int(options.confirms_safe_tags))
        description_units=(
            self.ai_service.work_units(len(paths),[description_backend])
            if description_backend is not None else 0
        )
        preferred_units=(2*len(paths)) if preferred is not None else 0
        total=max(1,evidence_units+tag_units+description_units+preferred_units)
        current=0
        result=PreparationRunResult(images=len(paths))
        admitted, attempted = {}, set()
        native_kwargs = {}
        if history_operation is not None:
            result.history_operation_id = history_operation.operation_id
            # Per-run state only; a shared AI/preferred service never stores an
            # active context or retargets a subsequent operation.
            def context_for(image):
                key = path_key(image)
                attempted.add(key)
                context = history_operation.context_for(image)
                if context is None or context.operation_id != result.history_operation_id:
                    raise HistoryError("Preparation requires its exact admitted history context.")
                if key not in admitted:
                    admitted[key] = _PreparationCaptureContext(context)
                return admitted[key]
            native_kwargs = {"history_operation": SimpleNamespace(operation_id=result.history_operation_id, context_for=context_for)}
        expected_ai_passes=len(tag_backends)+int(description_backend is not None)
        outcomes={
            path:PreparationImageOutcome(
                image=path,expected_ai_passes=expected_ai_passes,
            )
            for path in paths
        }
        required_stages = {name for name, enabled in (("external", options.read_external_evidence), ("tags", bool(tag_backends)),
                           ("description", description_backend is not None), ("preferred", preferred is not None)) if enabled}
        completed_stages = {path: set() for path in paths}
        operation_id=""
        if self.journal is not None and history_operation is None:
            signature=self._run_signature(
                paths,options,tag_backends,description_backend,
                minimum_tag_agreement,
            )
            operation=self._resumable_operation(signature)
            self.recover_interrupted(exclude={operation.id} if operation else set())
            if operation is not None:
                operation_id=operation.id
                result.resumed=True
            else:
                operation_id=self.journal.begin(
                    self.OPERATION_KIND,
                    expected=len(paths),
                    reason="Prepare image evidence, AI results, and safe facts",
                    metadata={
                        "signature":signature,
                        "paths":sorted(str(path.resolve()) for path in paths),
                        "options":asdict(options),
                        "confidence_preset":options.normalized_confidence_preset,
                        "tag_agreement":options.tag_agreement_requirement(
                            minimum_tag_agreement
                        ),
                        "external_evidence_vote":(
                            options.uses_external_evidence_vote
                        ),
                        "confirm_safe_tags":options.confirms_safe_tags,
                        "prepare_preferred_descriptions":(
                            options.prepares_preferred_descriptions
                        ),
                        "policy_id":self.POLICY_ID,
                        "policy_version":self.POLICY_VERSION,
                        "writes":"image_knowledge_only",
                    },
                )
            result.operation_id=operation_id

        def record_mutation(
            image: Path,before: dict,after: dict,sidecar_existed: bool,reason: str,
        ) -> None:
            if history_operation is not None or self.journal is None or not operation_id or before==after:
                return
            self.journal.append_change(
                operation_id,item=str(image),before=before,after=after,
                reason=reason,
                metadata={"sidecar_existed":bool(sidecar_existed)},
            )

        def report(offset: int,prefix: str=""):
            def stage(index: int,_total: int,name: str):
                if should_cancel():
                    raise InterruptedError("Preparation cancelled safely")
                label=f"{prefix}: {name}" if prefix and name else prefix or name
                if progress is not None:
                    progress(min(total,offset+max(0,int(index))),total,label)
            return stage

        try:
            if options.read_external_evidence:
                preparation=BatchPreparationService(self.knowledge)
                for index,path in enumerate(paths,1):
                    if should_cancel():
                        raise InterruptedError("Preparation cancelled safely")
                    if history_operation is not None:
                        _preparation_record(path, native_kwargs["history_operation"])
                    item=preparation.assess(path)
                    if item.error:
                        result.errors.append(f"{path.name}: {item.error}")
                        outcomes[path].errors.append(str(item.error))
                    else:
                        try:
                            changed=preparation.apply(
                                item,
                                prepare_from_txt=True,
                                remember_evidence=True,
                                fill_gaps_from_metadata=False,
                                knowledge=self.knowledge,
                                mutation_callback=record_mutation,
                                **native_kwargs,
                            )
                        except Exception as exc:
                            if history_operation is not None and isinstance(exc, (HistoryError, HistoryConfigurationError, InterruptedError)):
                                raise
                            result.errors.append(f"{path.name}: {exc}")
                            outcomes[path].errors.append(str(exc))
                        else:
                            result.external_updates+=int(bool(changed))
                            completed_stages[path].add("external")
                    if progress is not None:
                        progress(index,total,f"Reading TXT and Metadata: {path.name}")
                current=evidence_units

            maximum_age=(
                0.0 if options.force_all_ai else options.maximum_ai_age_seconds
            )
            if tag_backends:
                tag_result=self.ai_service.analyze_taggers(
                    paths,tag_backends,self.knowledge,report(current,"AI Tags"),
                    force=options.force_all_ai,
                    auto_merge=options.confirms_safe_tags,
                    minimum_agreement=options.tag_agreement_requirement(
                        minimum_tag_agreement
                    ),
                    allow_single_model_promotion=(
                        options.allows_single_model_promotion
                    ),
                    count_external_evidence_vote=(
                        options.uses_external_evidence_vote
                    ),
                    run_mode="forced" if options.force_all_ai else "preparation",
                    maximum_age_seconds=maximum_age,
                    should_cancel=should_cancel,
                    mutation_callback=record_mutation,
                    **native_kwargs,
                )
                result.tag_model_passes=tag_result.processed
                result.ai_passes_skipped+=tag_result.skipped_existing
                result.safe_tags_applied=tag_result.auto_merged
                result.conflicts_held=tag_result.conflicts_held
                result.review_paths.extend(tag_result.review_paths)
                result.errors.extend(tag_result.errors)
                for path,item in tag_result.image_results.items():
                    outcome=outcomes.setdefault(path,PreparationImageOutcome(path))
                    outcome.tag_model_passes+=item.processed
                    outcome.ai_passes_skipped+=item.skipped_existing
                    outcome.safe_tags_applied+=item.auto_merged
                    outcome.conflicts_held+=item.conflicts_held
                    outcome.review_required=outcome.review_required or item.review_required
                    outcome.errors.extend(item.errors)
                    if not item.errors and not tag_result.cancelled and not getattr(tag_result, "history_interrupted", False):
                        completed_stages[path].add("tags")
                result.cancelled=tag_result.cancelled
                result.history_interrupted=history_operation is not None and bool(getattr(tag_result, "history_interrupted", False))
                current+=tag_units

            if description_backend is not None and not result.cancelled and not result.history_interrupted:
                description_result=self.ai_service.analyze_batch(
                    paths,description_backend,self.knowledge,
                    report(current,"AI Descriptions"),
                    force=options.force_all_ai,
                    run_mode="forced" if options.force_all_ai else "preparation",
                    maximum_age_seconds=maximum_age,
                    should_cancel=should_cancel,
                    mutation_callback=record_mutation,
                    return_partial_on_cancel=True,
                    **native_kwargs,
                )
                result.description_model_passes=description_result.processed
                result.ai_passes_skipped+=description_result.skipped_existing
                result.review_paths.extend(description_result.review_paths)
                result.errors.extend(description_result.errors)
                for path,item in description_result.image_results.items():
                    outcome=outcomes.setdefault(path,PreparationImageOutcome(path))
                    outcome.description_model_passes+=item.processed
                    outcome.ai_passes_skipped+=item.skipped_existing
                    outcome.review_required=outcome.review_required or item.review_required
                    outcome.errors.extend(item.errors)
                    if not item.errors and item.processed + item.skipped_existing:
                        completed_stages[path].add("description")
                result.cancelled=description_result.cancelled
                result.history_interrupted=history_operation is not None and bool(getattr(description_result, "history_interrupted", False))
                current+=description_units

            if preferred is not None and not result.cancelled and not result.history_interrupted:
                if history_operation is None:
                    preferred.recover_interrupted()
                preview=preferred.preview(
                    paths,progress=report(current,"Checking safe descriptions"),
                    should_cancel=should_cancel,
                    **native_kwargs,
                )
                current+=len(paths)
                if preview.cancelled:
                    result.cancelled=True
                else:
                    applied: PreferredCaptionPreparationApplyResult=preferred.apply(
                        preview,progress=report(current,"Applying safe descriptions"),
                        should_cancel=should_cancel,
                        mutation_callback=record_mutation,
                        **native_kwargs,
                    )
                    result.preferred_descriptions_applied=applied.changed
                    result.preferred_descriptions_held=(
                        applied.held+applied.stale+applied.failed
                    )
                    result.cancelled=applied.cancelled
                    result.history_interrupted=history_operation is not None and bool(getattr(applied, "history_interrupted", False))
                    result.errors.extend(
                        f"{item.image.name}: {item.error}"
                        for item in applied.items
                        if item.status in {"failed", "interrupted"} and item.error
                    )
                    for item in applied.items:
                        outcome=outcomes.setdefault(
                            item.image,PreparationImageOutcome(item.image),
                        )
                        if item.status=="changed":
                            outcome.preferred_description_applied=True
                        elif item.status in {"failed", "interrupted"} and item.error:
                            outcome.errors.append(item.error)
                        if item.status not in {"failed", "interrupted", "not_processed", "stale"}:
                            completed_stages[item.image].add("preferred")
                current+=len(paths)
        except (HistoryError, HistoryConfigurationError) as exc:
            if history_operation is None:
                if self.journal is not None and operation_id:
                    self.journal.finish(operation_id,"failed",message=str(exc))
                raise
            result.history_interrupted = True
            result.errors.append(str(exc))
        except InterruptedError:
            result.cancelled=True
        except Exception as exc:
            if self.journal is not None and operation_id:
                self.journal.finish(operation_id,"failed",message=str(exc))
            raise

        result.review_paths=list(dict.fromkeys(result.review_paths))
        review_set=set(result.review_paths)
        for path,outcome in outcomes.items():
            outcome.review_required=outcome.review_required or path in review_set
            outcome.cancelled=result.cancelled
        result.outcomes=[outcomes[path] for path in paths]
        if history_operation is not None:
            for path in paths:
                key = path_key(path)
                context = admitted.get(key)
                finished = required_stages.issubset(completed_stages[path])
                coverage = {"image": str(path), "operation_id": result.history_operation_id, "status": "held" if key in attempted else ("unprocessed" if result.cancelled or result.history_interrupted else "unchanged"), "version_ids": []}
                if context is not None:
                    # Receipts were frozen while the canonical commit's locks
                    # were still held. Cancellation/revocation must not cause
                    # new history or source reads merely to report the result.
                    coverage.update(entity_id=context.entity.entity_id, version_ids=list(context.version_ids),
                                    status="interrupted" if context.interrupted else (
                                        "held" if context.error or outcomes[path].errors else (
                                            ("complete" if finished else "partial") if context.version_ids else (
                                                "unchanged" if finished else "unprocessed"))))
                    result.history_interrupted = result.history_interrupted or context.interrupted
                    if context.error:
                        coverage["error"] = context.error
                result.history_coverage.append(coverage)
                if coverage["status"] in {"held", "interrupted", "unprocessed", "partial"}:
                    outcomes[path].errors.append(coverage.get("error") or "Preparation did not finish this image's admitted saved-history work.")
        if self.journal is not None and operation_id:
            snapshot=self.journal.store_snapshot([
                outcome.as_dict() for outcome in result.outcomes
            ])
            self.journal.finish(
                operation_id,"cancelled" if result.cancelled else "complete",
                message=(
                    "Paused safely; rerun the same scope and choices to resume."
                    if result.cancelled else "Preparation completed."
                ),
                result={
                    "snapshot":snapshot,
                    "counts":result.outcome_counts(),
                    "review_count":len(result.review_paths),
                    "error_count":len(result.errors),
                    "cancelled":result.cancelled,
                },
            )
            operation=self._operation(operation_id)
            result.changes_recorded=self._undoable_image_count(operation)
            self.journal.prune()
        if progress is not None and not result.cancelled and not result.history_interrupted:
            progress(total,total,"Preparation complete")
        return result

    def undo(self, operation_id: str) -> PreparationUndoResult:
        if self.journal is None:
            raise ValueError("Preparation recovery is unavailable.")
        operation=self._operation(operation_id)
        if (
            operation.kind!=self.OPERATION_KIND
            or operation.status not in {"complete","cancelled"}
            or not operation.changes
        ):
            raise ValueError("That preparation batch is not available to undo.")

        prepared=[]
        for image,changes in self._group_changes(operation).items():
            initial=self.journal.load_snapshot(changes[0]["before"])
            states=[initial]
            for change in changes:
                states.append(self.journal.load_snapshot(change["after"]))
            try:
                current=self._current_snapshot(image)
            except Exception as exc:
                raise PreparationStaleError(
                    f"{image.name} is unavailable and cannot be checked before undo."
                ) from exc
            if current==initial:
                continue
            if current not in states[1:]:
                raise PreparationStaleError(
                    f"{image.name} changed after this batch, so it cannot be undone automatically."
                )
            prepared.append((
                image,current,initial,
                bool(changes[0]["metadata"].get("sidecar_existed",True)),
            ))

        undo_id=self.journal.begin(
            self.UNDO_KIND,expected=len(prepared),
            reason=f"Undo unified preparation batch {operation_id}",
            metadata={"restores":operation_id,"writes":"image_knowledge_only"},
        )
        restored=[]
        try:
            for image,current,initial,sidecar_existed in prepared:
                self.journal.append_change(
                    undo_id,item=str(image),before=current,after=initial,
                    reason="Undo unified image preparation",
                    metadata={"sidecar_existed":True},
                )
                self._restore(image,initial,sidecar_existed=sidecar_existed)
                restored.append((image,current))
        except Exception as exc:
            rollback_errors=[]
            for image,current in reversed(restored):
                try:
                    self._restore(image,current,sidecar_existed=True)
                except Exception as rollback_exc:
                    rollback_errors.append(f"{image.name}: {rollback_exc}")
            message=str(exc)
            if rollback_errors:
                message+="; automatic recovery also failed: "+"; ".join(rollback_errors)
            self.journal.finish(undo_id,"failed",message=message)
            raise RuntimeError(message) from exc
        self.journal.finish(undo_id,"complete")
        self.journal.finish(operation_id,"undone")
        self.journal.prune()
        return PreparationUndoResult(undo_id,len(restored))

    def recover_interrupted(self, *, exclude: set[str] | None=None) -> list[str]:
        if self.journal is None:
            return []
        excluded=set(exclude or ())
        recovered=[]
        for operation in self.journal.operations():
            if (
                operation.id in excluded
                or operation.kind!=self.OPERATION_KIND
                or operation.status!="applying"
            ):
                continue
            safe=self._operation_matches_current_state(operation)
            self.journal.finish(
                operation.id,"cancelled" if safe else "failed",
                message=(
                    "Recovered interrupted preparation; completed writes were kept."
                    if safe else
                    "Recovery stopped because current Image Knowledge diverged from the journal."
                ),
            )
            recovered.append(operation.id)
        return recovered

    def _run_signature(
        self,paths,options,tag_backends,description_backend,minimum_tag_agreement,
    ) -> str:
        return _canonical_digest({
            "paths":sorted(str(path.resolve()) for path in paths),
            "options":asdict(options),
            "tag_backends":[_backend_identity(value) for value in tag_backends],
            "description_backend":_backend_identity(description_backend),
            "tag_agreement":options.tag_agreement_requirement(minimum_tag_agreement),
            "policy_id":self.POLICY_ID,
            "policy_version":self.POLICY_VERSION,
        })

    def _resumable_operation(self, signature: str) -> JournalOperation | None:
        if self.journal is None:
            return None
        matches=[
            operation for operation in self.journal.operations()
            if operation.kind==self.OPERATION_KIND
            and operation.status in {"applying","cancelled"}
            and operation.metadata.get("signature")==signature
        ]
        if not matches:
            return None
        operation=matches[-1]
        if self._operation_matches_current_state(operation):
            return operation
        if operation.status=="applying":
            self.journal.finish(
                operation.id,"failed",
                message="Image Knowledge diverged before preparation could resume.",
            )
        return None

    def _operation_matches_current_state(self, operation: JournalOperation) -> bool:
        try:
            for image,changes in self._group_changes(operation).items():
                states=[]
                for change in changes:
                    states.append(self.journal.load_snapshot(change["before"]))
                    states.append(self.journal.load_snapshot(change["after"]))
                if self._current_snapshot(image) not in states:
                    return False
        except Exception:
            return False
        return True

    def _undoable_image_count(self, operation: JournalOperation) -> int:
        changed=0
        try:
            for image,changes in self._group_changes(operation).items():
                initial=self.journal.load_snapshot(changes[0]["before"])
                current=self._current_snapshot(image)
                if current!=initial:
                    changed+=1
        except Exception:
            return 0
        return changed

    @staticmethod
    def _group_changes(operation: JournalOperation) -> dict[Path,list[dict]]:
        grouped={}
        for change in operation.changes:
            grouped.setdefault(Path(change["item"]),[]).append(change)
        return grouped

    def _operation(self, operation_id: str) -> JournalOperation:
        if self.journal is None:
            raise ValueError("Preparation recovery is unavailable.")
        operation=next(
            (item for item in self.journal.operations() if item.id==operation_id),
            None,
        )
        if operation is None:
            raise ValueError("The requested preparation operation is unavailable.")
        return operation

    @staticmethod
    def _current_snapshot(image: Path) -> dict:
        if not image.is_file():
            raise FileNotFoundError(f"{image.name} is unavailable.")
        return ImageRecord(image).annotation.to_dict()

    @staticmethod
    def _restore(image: Path,snapshot: dict,*,sidecar_existed: bool) -> None:
        sidecar=image.with_suffix(".tags.json")
        if not sidecar_existed:
            sidecar.unlink(missing_ok=True)
            return
        record=ImageRecord(image,auto_load=False)
        record.annotation=ImageAnnotation.from_dict(copy.deepcopy(snapshot),image.name)
        record.loaded=True
        record.modified=True
        record.save_sidecar(force=True)
        if ImageRecord(image).annotation.to_dict()!=snapshot:
            raise RuntimeError(
                f"{image.name} could not be restored to its exact prior Image Knowledge."
            )
