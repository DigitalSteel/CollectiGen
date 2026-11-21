# LRN-01G5 — preserve Learning state in plain section-dialog owners

Frozen 2026-10-29. Source inspection corrects G4's inventory: all three section
dialogs already call help_button.setShortcut("F1"). Absence of focus_scope is
not absence of a local shortcut. Do not add duplicate F1 handlers. Actual native
execution remains unqualified; the earlier inventory artifacts stay historical.

A separate safety gap is present: Regional Prompts inherits plain QDialog;
Review Library Media inherits VideoIngestDialog → QDialog. Their Help can own a
Learning Library, but they do not inherit G2's completion gate. Models already
inherits FeedbackEnabledDialog through ModelResourceDialog. Reproduce the plain
owner boundary with synthetic state before accepting this defect theory.

If reproduced, extract the exact existing done(result) gate into a minimal
LearningOwnerDialog base, retaining QDialog and the existing lazy marked-child
adapter. FeedbackEnabledDialog inherits it; the two plain source owner bases
use it without adding Feedback UI. No scheduler, event filter, completion replay,
new persistence or task cancellation protocol. Keep VideoIngestDialog's existing
work lifecycle and explicit QDialog.reject calls unchanged; test that dispatch
through the inherited virtual done respects the Learning child.

Owned source: minimal dialog_lifetime.py, the gate extraction in modal_feedback.py,
generation_regions_dialog.py and video_ingest_dialog.py inheritance only. The
existing synthetic owner factory may accept an explicit class for reusable tests.
Check all normal result routes including Qt-base accept/reject, direct/nested
owners, no-Library behavior/dependencies/UI, unsaved Cancel/Save/retry and pending
read/write/failure physical return. Retain failed evidence and inspect affected
synthetic warning/draft states. Native classes/Root/Reader are AST evidence only;
no normal profile, live media/model state, shared cache, Local Only or retained
fixture inspection. Preserve foreign Video source edits and source owners.

Product fit: Learning notes remain recoverable through instructional section
owners while their existing result, workflow and UI authority stay intact.
Full LRN/G/H, context inventory, native/shared-shell and package/export gates
remain incomplete. C3A stays blocked; no probes or new native trials.

## Source result

The synthetic plain QDialog baseline emitted Accepted despite its child note
refusal. G2's exact gate is now in the minimal shared base, inherited by Feedback
and the two plain source hierarchies. The frozen run has 79 passes in 60.37
seconds: normal and explicit Qt result dispatch, direct/nested notes, visible
Cancel/Save/retry, physical read/write return, failed saves, no-Library result/
dependency/UI behavior and current G2/G3/Feedback regressions. Actual native
owners and existing section shortcuts have structural evidence only.

Thirty-two current dark/light captures have zero geometry findings: 18 new or
changed captures were inspected; 14 match earlier inspected G2 pixels. The actual
warning retains the draft on Cancel; storage is verified before deliberate result
retry. See the [source receipt](patches/LRN-01G5-source-review.json). Exact scratch
source recovery preserves foreign Video work and restores new-file absence; it
does not qualify native runtime rollback. Continue broader status/warning/
advanced-term coverage; do not reopen the nonexistent section-F1 source gap.
