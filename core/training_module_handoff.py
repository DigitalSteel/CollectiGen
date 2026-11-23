"""Train-owned Dataset draft handoff through the existing authenticated route.

A handoff carries only the saved draft identity. Authenticated workspace
admission grants access; the Train-owned catalog re-resolves that exact
identity before any saved-draft review opens.
"""
from pathlib import Path
import re

from core.training_workspace import TrainingWorkspace

_DRAFT_ID = re.compile(r'draft\.[0-9a-f]{32}')
_FINGERPRINT = re.compile('[0-9a-f]{64}')


def draft_descriptor(value):
    """Validate saved draft identity only; never a path or manifest copy."""
    if (type(value) is not dict or set(value) != {'draft_id', 'fingerprint'}
            or type(value['draft_id']) is not str or not _DRAFT_ID.fullmatch(value['draft_id'])
            or type(value['fingerprint']) is not str or not _FINGERPRINT.fullmatch(value['fingerprint'])):
        raise ValueError('exact_saved_training_handoff_required')
    return dict(value)


def training_catalog(workspace_root):
    """Reopen the Train-owned catalog for one authenticated workspace."""
    root = Path(workspace_root)
    if not root.is_absolute() or '..' in root.parts:
        raise ValueError('canonical_training_workspace_required')
    return TrainingWorkspace(
        concept_store_path=root / 'concept_groups.json',
        draft_store_path=root / 'training' / 'training-plan-drafts.json',
    )


def resolve_draft(workspace_root, descriptor):
    """Resolve the exact saved identity in the Train-owned catalog."""
    value = draft_descriptor(descriptor)
    return training_catalog(workspace_root).resolve_draft(value['draft_id'], value['fingerprint'])


def saved_drafts(workspace_root):
    """List the saved drafts the Train-owned catalog already holds.

    Manager offers only these saved identities for an explicit handoff; no
    caller-supplied path, manifest or arbitrary file is admitted.
    """
    from core.training_plan_drafts import TrainingPlanDraftStore

    catalog = training_catalog(workspace_root)
    return tuple(TrainingPlanDraftStore(catalog.draft_store_path).all_drafts())
