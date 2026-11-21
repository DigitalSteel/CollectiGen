# FLOW-01B1A bound typed preparation drafts

Source-component prerequisite completed 2026-10-28 against 5e63e533. Typed
preparation registration previously saved a companion and immutable version but
left the ordinary canonical draft's collection_version empty. The existing UI
reopen path therefore could not recover collection context from that draft using
its ordinary binding. This finite core outcome is split from B1's visible wiring.

Product fit: make one typed preparation intent readable by the existing bound
draft workflow, retaining the exact collection evidence and the single canonical
writer. No recipe selection, exporter, execution registry or storage system is
added.

TrainingPlanDraftStore.save_manifest now accepts an optional collection_version
using its existing validator and the same atomic draft/companion transaction.
If both companion and version are provided, their exact version IDs must agree
before payload mutation or writing. ProfileCompanionDraftStore.save_preparation
passes its already validated immutable version to that public seam. Reopened
ordinary drafts now retain that same version; typed reload still validates the
companion and refuses execution readiness. Default save_manifest calls preserve
legacy unbound schema. Historical unbound companions remain readable; no data is
migrated or rewritten automatically.

Three new regressions verify exact ordinary/typed reopen agreement, rejection
of a different **valid** collection-version companion before any file change,
and the unchanged legacy default. Eleven existing companion cases and 32 direct
canonical draft regressions also pass: **46 focused tests**, zero failures.
Existing stale/Cancel/unsupported-intent and writer-rollback assertions remain
active. All files are synthetic and profile-isolated; QApplication construction
is explicitly denied. The tests used the same authorized filesystem capability
needed for canonical no-replace hard-link publication, without a fallback writer.

The planner conservatively selected 241 modules/full-checkpoint because the
shared draft store is affected. The changed seam is a validated optional input
to save_manifest; direct companion/store tests cover its consumers and default
compatibility. No runnable checkpoint or unrelated UI change is being qualified,
so that coarse plan is retained without claiming a 241-module/full-suite pass.
Visible UI, final package/intent association, delayed/stale/recovery journeys and
packaged acceptance stay with B1/B. No newly completed training workflow is claimed.

The shared draft-store file already contained unrelated dirty changes and the
companion source was already untracked. Only finite owned source deltas are
retained in [the patch](patches/FLOW-01B1A-bound-companion.patch); those whole
baseline files are not absorbed into the commit. New regression tests, affected
navigation reference, roadmap and pinned evidence accompany that artifact.
The stock reverse patch check succeeds. Exact preimages are retained under
`.tmp/flow01b1a-bound-companion-20261028`; restore only after matching current
postimage pins, preserving unrelated work. No recovery or rollback was performed.

Navigation validation introduces no new diagnostics; 683 existing errors remain
after explicit task-owned source/test allowances, versus 684 in the baseline.
No unrelated navigation repair was included. No application/package deployment,
version change, public export/push, model/backend or Root/Reader trial occurred.
Clean public integration remains a separate prerequisite; private dirty source
must not be exported wholesale. C3A and retained fixtures remain untouched.
Next narrow action: B1's explicit typed profile/review/save/reopen UI connection,
now reusing the bound canonical draft rather than inventing another store.
