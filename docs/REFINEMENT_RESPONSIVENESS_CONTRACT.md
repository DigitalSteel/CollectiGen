# FLOW-04B1D correction contract

2026-10-28; planning deliverable at `571ef1bd`. No tests, UI sessions or application
changes belong to this Plan. [The pinned outcome evaluation](IMAGE_REFINEMENT_OUTCOME_EVALUATION.md)
establishes conditional UI starvation under injected latency, not slow ordinary
storage. FLOW-04B1-F3 is the single owner of that gap. C3A stays blocked.

Product fit: let a user review an exact image fact and save it without losing
feedback, draft scope, original evidence or recovery. Reuse the native snapshot,
coordinated job manager, window progress footer and guarded image writer.

## Reuse decision and concrete gaps

Inspected owners, pinned by the accompanying planning receipt:

- `core/relation_native_snapshot.py`: NativeRefinementSnapshot/FrozenPayload
  already detach full inputs, exact occurrences, participants and source identity;
  capture validates native stores within semantic admission. It has no detached
  cancellable request boundary; its filesystem reads currently run in the caller.
- `qt_app/image_data_editor.py`: prepared context is a real production seam;
  `_active_refinement_snapshot` and `_review_active_tag_details` synchronously
  observe/reobserve before staging. `_save_record` mixes Qt decisions, draft
  normalization, stale recovery and canonical record.save. It cannot be submitted
  wholesale to a worker. `reject` only checks discard; it lacks commit custody.
- `qt_app/dataset_page.py`: existing editor preparation uses AsyncCallTask and a
  generation/view token to reject obsolete delivery. Reuse that result-generation
  pattern. The generic AsyncCallTask lacks this workflow's safe cancellation.
- `qt_app/workers.py`: CoordinatedCallTask and manager execution scopes provide
  stock delivery and physical job ownership. Its `cancel()` unobserves; do not use
  that operation for a write whose final result must remain owned.
- `qt_app/job_progress.py`: bind_job_progress/WindowJobProgress already provide
  phase, elapsed, queue wait, moving unknown-total activity and manager cancellation
  without detaching observation. Reuse them before creating new progress widgets.
- `core/image_record.py`: canonical save guards loaded/current sidecar identity,
  repeats the guard before writing, uses no-clobber first creation, read-back and
  history-context locking. `core/image_record_recovery.py` remains the stale/merge
  authority; Qt remains responsible for consequential choices.
- `qt_app/status_notifications.py`, `qt_app/components.py`, `qt_app/modal_feedback.py`:
  retain shared status/disclosure and Feedback. F2 was queued insertion timing,
  so no theme rewrite. F1 scope/action clarity stays part of the next visible review.

Smallest stock path is coordinated IO jobs with the existing window footer,
immutable commands/results and current transaction services. No new scheduler,
thread pool, persistence format, global busy system or retry framework. Unmet
requirements justify only request extraction, scoped task/custody integration and
missing tests. Do not pump UI events to disguise synchronous waits.

## FLOW-04B1R: read observation and exact-choice delivery

Implement first; owned homes are the native snapshot adapter and Image Editor's
refinement route, plus focused snapshot/editor tests. Freeze exact hunks against
the dirty checkout before coding; preserve unrelated owners. Single coordinator.

1. Extract a versioned detached observation request from the current draft and
   loaded authority: exact image/sidecar loaded identity, source identity, full
   annotation and original raw/unknown fields, loaded participant bytes/digests,
   native admission binding, graph/policy/lifecycle inputs, rejection/negative
   decisions and a monotonically changing editor generation. Paths are explicit
   authorized participants, never discovered by scanning a profile or cache.
2. Keep Qt and mutable live catalogs on their owner thread. Worker receives only
   detached values and the canonical scoped admission capability; it performs
   filesystem observation/validation and pure planning through the existing native
   adapter rules. Prove the admission capability's worker-thread ownership and
   drain semantics before transferring it; a matching object reference alone is
   insufficient. Split extraction from observation without weakening type,
   incarnation, profile, default-pair or parent-identity checks. Prove that input
   extraction/getters do not hide filesystem waits; measure bounded CPU extraction.
3. Bind the exact IO task and visible scope/phase before start. Disable conflicting
   editor mutations while observing. Cancel requests cooperative stop, retains the
   observer/custody until drained, and discards late results by generation.
   Close requests cancellation and explains any physical drain; do not destroy
   callbacks or invent normal Close completion while a job still owns inputs.
4. Deliver choices on the UI thread only if generation, draft and all authority
   bindings still match. Exact occurrence starts unselected when ambiguous. Give
   the empty selector a visible instruction. Evaluate Review Details versus Set
   Context emphasis with actual F1 captures; change only demonstrated competing
   emphasis, preserving context commands and keyboard access.
5. Add Specific starts a second asynchronous revalidation, freezes the selected
   occurrence/detail, then stages on the owner thread only if the complete snapshot
   and current decisions still match. Cancellation, stale/failure or old delivery
   stages nothing. Never reuse the first observation as write admission.

Read exit: controlled worker barrier permits Qt heartbeat/input and advancing
elapsed/activity before release; Cancel/Close drains without staging; stale
source/target/graph/policy/image and rapid reentry cannot apply old results;
failure offers an explicit fresh Review Details attempt. Existing scoped Undo/
Save/reopen remains valid. Review actual light/dark start/wait/decision/refusal/
completion/Close states under `image-review-specific-detail`. Do not call a
characterization asserting zero ticks a responsiveness regression pass.

## FLOW-04B1S: guarded save command and commit custody

After R's editor task/custody integration is verified; serial work on the same
editor owner. Initial scope is the declared image_knowledge_only refinement
source route. Ordinary caption/metadata export, queue Save and Next and other
editor callers retain their current behavior and explicit unqualified status.

UI preflight retains identity/conflict and consequential recovery dialogs, then
freezes a fully normalized annotation, original loaded sidecar fingerprint,
history binding, image identity, current draft generation and native authority
revisions into a save command. Include all unknown/raw fields. Do not send the
live editor or its ImageRecord into a worker. Worker owns a separate canonical
record loaded from the explicit image path, verifies that its original authority
matches the command and invokes the existing guarded sidecar/history writer.
Identity synchronization must be complete and validated against the frozen
authority before admission; bypassing synchronization or forcing a save is not
an acceptable shortcut. If canonical services cannot consume the detached command,
extract the smallest core adapter with parity tests rather than a second writer.

Before commit, Cancel leaves the current draft unsaved. At the final admission
checkpoint, enter non-interruptible commit custody: disable cancellation, explain
that Close waits for verified completion/recovery, and keep the observer/task
alive. Manager shutdown/drain must preserve that same custody. Do not unobserve,
cancel a partial write, retry an uncertain write or publish success on dispatch.
Publish current writer result/fingerprint/history identity and verified read-back
as an immutable receipt. UI marks saved and accepts only after receipt matches
the frozen draft and exact write. Stale goes to existing recovery choice; other
failure retains draft and diagnostic evidence. Recovery writes need the same
worker/custody split before this route can claim recovery responsiveness.

Save exit: delayed preflight and commit keep Qt painting/input/elapsed/activity
alive; cancel-before-commit writes nothing; Close-during-commit retains ownership;
stale races preserve newer bytes; first creation cannot clobber a competitor;
fault injection proves old/new authority and history recovery, including unknown
fields and unchanged image/TXT/metadata. Failure followed by explicit retry uses
a fresh request only after verified no-write/recovery disposition. Verify saved
scoped facts through fresh native reload and normal Close. No packaged claim.

## Checks, recovery and completion

R selects existing `tests/test_relation_native_snapshot.py`,
`tests/test_relation_native_editor_ui.py`, `tests/test_tag_active_refinement.py`
and new affected asynchronous cases. Use focused cases from
`tests/test_job_progress_ui.py` and `tests/test_background_execution_scope.py`
only where integration changes their contract. S adds affected cases in
`tests/test_image_record_recovery.py`, `tests/test_image_save_confirmation_ui.py`
and `tests/test_image_data_editor_first_save.py`, plus deterministic pre/post
commit barrier/fault cases. Preview the planner on actual owned hunks; unrelated
dirty work does not trigger a full suite. No concurrent recovery/migration runs.

Each implementation records exact source/runtime/capture/result pins and updates
only affected navigation/contracts. Apply UI-review's New User Workflow Test and
receipt validator; full acceptance requires passing delayed and visible states,
not this Plan. Before any deployment/export, freeze a narrow reversible patch and
hash-verified rollback for that exact target, perform required focused checks,
deploy only the scoped source candidate, then smoke Save/reload/Close/recovery.
No retained fixture is a rollback target. No implementation, deployment, version,
public export or release occurs in D. Native/packaged acceptance stays separate.

D exits with this one contract and ready R/S children, not additional planning
rounds. Next narrow action: implement R with detached observation and stock task
progress; defer S until the shared read custody is verified. All C3A, failed
startup, Root/Reader/probe, Local Only and retained-fixture exclusions persist.
