# FLOW-01B1H review and retry action emphasis

Source correction complete 2026-10-28 against 0be95e68. This independent
B-HIER-01 correction was split from typed companion integration before coding;
the task scope and preimages are retained in the result receipt. Typed companion
work remains FLOW-01B1, and the connected parent stays incomplete.

The existing review buttons now share one state-driven emphasis decision. A
required Review Permission/Setup/Evidence action is primary while present; Save
Draft is primary after a failed save; package preview becomes primary when the
plan is ready. Busy/disabled actions are not emphasized. Successful save clears
retry emphasis. Existing permission/package enablement, writers, draft/collection
authority, visible actions and recovery semantics are unchanged.

Product fit: make the current instruction and visible next action agree without
adding buttons or concealing useful preview/save choices. The change reuses the
existing primary style and canonical button lifecycle.

Four focused tests pass on the final source: existing next-action routing,
background draft-save delivery, failed-save recovery, and the real isolated
Organizer shell save/retry/reopen/package route. Added assertions verify required
review emphasis, failed-save priority, restored review priority and final package
readiness priority. An initial four-test run passed; self-review then retained
the original workflow-context call location and recalculated emphasis after
package enablement. The final changed-source four-test run passed in 30.65s.
No unexplained unchanged-input retry or broader-suite pass is claimed.

Final dark 1920x1080 plan-review and failed-save captures were inspected. Review
Permission is now blue next to its instruction, with package secondary; the retry
state makes Save Draft blue while preserving the plan and permission action.
The goal, frozen collection scope and disclosed evidence remain visible. Reviewer
heuristic evaluation finds the specific competing-primary cue corrected in those
states; this is not a novice study. Existing spacing and advanced details are
preserved. Light/theme scaling, deliberately delayed states, full keyboard order,
typed completion and complete stale/recovery journey review remain open under B.
The earlier partial journey receipt is not relabeled as accepted.

The canonical source preimage matches maintainer HEAD after line-ending
normalization, so the actual 18-line UI source delta can be committed directly.
The shell test was already untracked; its finite added assertions are retained
in the [patch artifact](patches/FLOW-01B1H-hierarchy.patch), without committing its
whole baseline. The artifact also records the UI delta for exact recovery/review.
Preimage backups and before/after pins are in the task evidence directory. Recovery
must match current postimage before restoring only those owned bytes; no rollback
or user-data recovery was performed.

No distributed package/version/profile was changed. This is a local source
checkpoint tested through the synthetic Organizer entry, not an installed release
or newly qualified public export. Publication remains held on clean allowlisted
integration and the connected workflow's outstanding UI gates; do not export the
shared dirty checkout wholesale. No Root/Reader, model/backend or retained-fixture
operation occurred. Next: FLOW-01B1's exact typed preparation save/reopen integration.
