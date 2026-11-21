# FLOW-01 connected collection handoff plan

Planning complete 2026-10-28 against 397cba1b. The connected workflow remains
incomplete. Select Organizer's existing Training > Prepare/Collections route
and its canonical saved training draft store as the preparation host; do not
invent a separate Trainer application or infer installed training support.
Use one synthetic SDXL LoRA preparation intent (`sd-scripts.sdxl-lora`) as the
bounded example, retaining missing-resource holds. No training run, model
acquisition, native trainer setup, live catalog or Local Only inspection.

Product fit: a collection choice should lead to one reproducible, reviewed
package and a resumable preparation draft. Reuse the current collection lease,
immutable version store, canonical package writer and existing Training shell.
Preserve captions, image facts, provenance and explicit export/privacy choices.

## Current source reconciliation

The [accepted API handoff](COLLECTION_TRAINING_HANDOFF.md) records version capture,
prepare/apply/recovery and typed companion persistence. The current navigation
and source show additional connected collection-bound draft/export behavior:
CollectionTrainingDraftStore holds the existing collection lease through the
single draft writer; DatasetPage restores exact collection context and delegates
package preparation/apply to collection_training_version. The Training shell
already exposes saved drafts, package inspection and interrupted-package recovery.
These owners must be reused, not replaced because the older API handoff calls
UI unconnected.

ProfileCompanionDraftStore.save_preparation saves an immutable version and exact
companion in the canonical draft store and reads both links back.
reload_preparation checks exact draft/version/collection/candidate agreement and
cancellation. Typed preparation is not installed-resource admission. Existing
collection shell tests cover save/bound-draft restore, while companion tests cover
typed save/reload. Those are distinct test boundaries; their presence does not
prove one visible reviewed-package-to-typed-draft completion route.

The exact remaining question is whether the current visible route preserves
the same frozen version, reviewed package identity and typed companion on saved
draft reopen, including stale/Cancel/recovery. No replacement writer or blanket
UI rework is justified before establishing that boundary.

## Frozen children and acceptance

FLOW-01A is an independent component evaluation, ready now. Use generated images,
collections, draft/version stores and package destinations under a fresh synthetic
task root. Reuse tests/test_training_profile_companions.py and the five pure
roundtrip/legacy/unbind/stale/recovery cases at the start of
tests/test_collection_training_drafts.py. Inspect their dependencies and planner
before running. Do not invoke that module's later legacy-dialog parameter cases
as pure evidence. Verify immutable version/plan binding, companion persistence,
saved/reopened choices, stale refusal, Cancel retention and original package
recovery. Record tested source pins, exact assertions and gaps; an unchanged
passing baseline needs no new helper or mirrored test. Fix only a demonstrated
owned component gap under a separately finite implementation boundary.

FLOW-01B is the dependent connected UI outcome after A. Start from the real
Organizer Training entry, choose a synthetic collection visibly, freeze/review
its version, review the canonical package, deliberately export, save the exact
preparation draft and reopen it from Saved Drafts. Preserve the original draft
when preview fails/cancels; changed collection/image/plan must hold rather than
silently recapture, downgrade or choose another receipt. Recovery selects the
original package receipt and current matching collection lease; no automatic
retry. Reconcile current UI before coding; implement only a demonstrated gap.

Use `dataset-collection-to-training` in UI_JOURNEYS.json and the mature Training
saved-draft/package journey. New User Workflow Test applies at each affected
visible state: goal/scope first, one primary action, saved versus pending state,
clear stage/elapsed/cancel feedback, honest blockers and expert controls disclosed
without crowding. Retain 1080p light/dark evidence for affected states, actual
visible/saved completion and explicit reviewer findings. Run the stock journey
review-evidence gate at its applicable level. Component-only assertions are not
novice or packaged acceptance. A later package checkpoint requires exact source,
rollback, startup/ordinary Close and release gates; no Root/Reader trial is
authorized by these children.

## Boundaries and evaluation of this plan

Owned implementation homes, if needed: core collection version/draft/profile
services and the existing Dataset/Training/package dialog consumers; no alternate
store or exporter. Any changed UI/contracts/tests require affected navigation and
journey reconciliation with owned hunks only. Current shared files are dirty;
their existence is neither absence of an owner nor authority to commit them whole.
Use current-source component qualification before assuming older receipts apply.

No tests, UI launch, screenshot review, package write, model run or data access
occurred in this planning item. Source and journey contracts were inspected only.
The pinned [receipt](patches/FLOW-01-plan.json) names inputs, checks and scope.
C3A, 08C, 07B application and 10B distribution holds remain separate. Next bounded
action is FLOW-01A; FLOW-02 needs the resulting package slice rather than a queued
label. Keep the FLOW-01 parent open until its connected acceptance passes.
