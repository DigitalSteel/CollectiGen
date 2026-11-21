"""Private selected terminal-save observation before startup adoption.

No participant, receipt, pending reference or shared authority is changed here.
The application recovery owner must retain its exclusive gate and revalidate
these observations before any later adoption/reference release. This is not a
replay command or a liveness lease for an executing worker.
"""
from __future__ import annotations

from dataclasses import dataclass
import os

from .category_retirement import (
    CategoryRetirementHold, _OP, _SHA, _json_bytes, _load, _reconstruct_retirement_source_pin, _sha,
    classify_category_retirement, source_pin,
)
from .category_retirement_handoff import _configure_application_bundle
from .knowledge_write_admission import (
    KnowledgeWriteAdmission, MAX_RECEIPT_BYTES, _checked_path, _read,
)


@dataclass(frozen=True)
class CompletedRetirementResume:
    """Detached saved authority plus exact observations; no later write grant."""

    operation_id: str
    plan_sha256: str
    receipt_sha256: str
    source_sha256: str
    source_paths: tuple
    session: object


def prepare_completed_retirement_resume(
    recipe, operation_id: str, *, expected_plan_sha256: str,
    expected_receipt_sha256: str,
) -> CompletedRetirementResume:
    """Inspect only a named terminal attempt using the native owner's recipe.

    The recipe may be a freshly constructed, recovery-disabled native workspace;
    its current state is not installed into the application. Schema-1 attempts
    whose source layout changed (including archive-dependent inputs) stay held.
    Pending/all-after saves require a different explicit reconciliation path.
    """
    if (not isinstance(operation_id, str) or not _OP.fullmatch(operation_id)
            or not isinstance(expected_plan_sha256, str) or not _SHA.fullmatch(expected_plan_sha256)
            or not isinstance(expected_receipt_sha256, str) or not _SHA.fullmatch(expected_receipt_sha256)):
        raise CategoryRetirementHold("Choose an exact valid retirement attempt and its reviewed fingerprints.")
    recipe._require_active_ownership("inspect a completed retirement")
    root = recipe.live_tags.path.parent
    admission = recipe.live_tags.rule_pair_admission
    if admission is None or not admission.owns(recipe.live_tags.path, "knowledge"):
        raise CategoryRetirementHold("Completed retirement inspection needs the exact native authority binding.")
    reference = admission.pending_root / f"category-retirement.{operation_id}.json"
    expected_reference = _json_bytes({"schema_version": 1, "kind": "category_retirement_reference",
        "operation_id": operation_id, "plan_sha256": expected_plan_sha256})
    sources = tuple(recipe._reload_source_paths())

    def verify():
        _checked_path(admission.pending_root, directory=True, required=True)
        with os.scandir(admission.pending_root) as entries:
            names = []
            for entry in entries:
                names.append(entry.name)
                if len(names) > 1:
                    raise CategoryRetirementHold("Other pending work prevents completed retirement inspection.")
        if names != [reference.name] or _read(reference, MAX_RECEIPT_BYTES) != expected_reference:
            raise CategoryRetirementHold("The selected retirement reference changed; preserve the saved attempt.")
        state = classify_category_retirement(root, operation_id,
            expected_plan_sha256=expected_plan_sha256)
        if state.outcome != "complete" or state.receipt_sha256 != expected_receipt_sha256:
            raise CategoryRetirementHold("Choose the exact terminal retirement receipt; do not replay this save.")
        _, raw, value = _load(root, operation_id)
        # Classification and reload are separate bounded reads; pin both.
        if _sha(raw) != expected_receipt_sha256:
            raise CategoryRetirementHold("The terminal receipt changed during inspection.")
        if _reconstruct_retirement_source_pin(root, sources, value["plan"]["participants"]) != value["plan"]["source_sha256"]:
            raise CategoryRetirementHold("The original source recipe or unwritten Knowledge changed; keep this attempt held.")
        return value

    with KnowledgeWriteAdmission(root).locked():
        if KnowledgeWriteAdmission(root)._inspect_pending_locked():
            raise CategoryRetirementHold("Linked Knowledge recovery prevents completed retirement inspection.")
        value = verify()
        saved_pin = source_pin(sources)
        if recipe.characters is not None:
            # Even recovery-disabled Character loading creates its directory.
            # Refuse a missing owner instead of creating it during observation.
            _checked_path(recipe.characters.data_dir, directory=True, required=True)
        prepared = recipe.prepare_detached_reload()
        if prepared is None:
            raise CategoryRetirementHold("Saved Knowledge changed while loading the completed retirement.")
        _, fresh = prepared
        fresh = _configure_application_bundle(recipe, fresh)
        if tuple(fresh._reload_source_paths()) != sources:
            raise CategoryRetirementHold("The loaded source layout differs; keep this completed attempt held.")
        targets = set(value["plan"]["target_ids"])
        if (targets.intersection(fresh.live_tags.tags)
                or not targets.issubset(fresh.live_tags.removed_tag_ids)
                or not fresh._rebase_source_receipts_match() or fresh.has_changes):
            raise CategoryRetirementHold("Loaded Knowledge does not match the completed retirement.")
        verify()
        if (source_pin(sources) != saved_pin
                or tuple(recipe._reload_source_paths()) != sources
                or tuple(fresh._reload_source_paths()) != sources
                or KnowledgeWriteAdmission(root)._inspect_pending_locked()):
            raise CategoryRetirementHold("Saved authority changed during completed retirement inspection.")
        return CompletedRetirementResume(operation_id, expected_plan_sha256,
            expected_receipt_sha256, saved_pin, sources, fresh)
