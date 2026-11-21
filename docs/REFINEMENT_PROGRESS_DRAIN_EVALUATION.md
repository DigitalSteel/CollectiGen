# FLOW-04B1R2A physical-drain progress component

2026-10-28; base `01ef5b52`. R2 was split before coding: R2A fixes the stock
progress binding's optional physical-drain retention; R2B connects the editor.
This is an internal source component, not completed refinement/novice/package
acceptance. No installed application or distributed artifact was deployed.

Product fit: keep phase, exact operation scope, elapsed time and moving activity
visible until the original worker is physically finished. Reuse WindowJobProgress,
CoordinatedCallTask and BackgroundExecutionScope; create no pool or scheduler.

## Source correction and checks

`bind_job_progress` / `WindowJobProgress.attach` accept an optional nonblocking
`drain_guard`, normally the exact read scope's `physically_drained` predicate.
Without it existing behavior is unchanged. With it, a terminal result retains
the existing footer and original operation title while showing Finishing
background cleanup, elapsed and unknown-total activity. Cancellation is disabled
after the terminal boundary. Another task cannot take that progress owner until
physical drain; afterward the timer/activity stop and the widgets clear.

This guard does not defer a result callback, intercept Close or preserve an
editor's draft by itself. R2B must explicitly retain the observer, owner and
pending result until the same scope drains, then apply generation/current-draft
checks. Never call CoordinatedCallTask.cancel to unobserve a result that remains
in custody. A scope must cover the exact owned operation, not unrelated jobs.

Final runs: **10 passed in dark (2.77 s), 10 passed in light (2.81 s)**: four new
cases plus six existing progress tests in each run. A controlled callback barrier
holds real worker cleanup after terminal complete/failed/cancelled delivery. New
cases assert retained scope, progress, disabled Cancel, advancing elapsed/activity,
refusal of a competing owner, physical-drain clearing and UI-thread-only guard
invocation. Invalid noncallable guards fail without claiming a task. Existing
unknown/measured progress, queued work, cancellation/failure and competing-owner
tests remain passing. No filesystem recovery or write operation is involved.
The exact HEAD-plus-owned-hunks source candidate also passes these 10 cases
(2.67 s), loaded explicitly by a pinned candidate runner. This separately checks
the source being committed without absorbing the unrelated ETA/queue-time hunks.

Initial run had three assertion failures: the test incorrectly expected QProgressBar
range 0/0; this design uses a separate activity widget and explicit unknown-total
text. Corrected the assertion against the existing component contract, retaining
initial test/source evidence and logs. Actual capture review then found cleanup
had lost the original task title; corrected the owned component and reran both
themes on that final source. Earlier captures/results remain separate evidence.

## Review and remaining integration

Reviewer heuristic inspected final complete-cleanup-retained captures in both
themes at 1920x1080. The fixed footer groups the operation/cleanup phase with
Elapsed 1s, unknown total and activity; disabled Cancel distinguishes the terminal
cleanup state. Text is legible without clipping/overlap in these states, using the
same established model-review progress layout. No decorative or new action row
was added. The generic fixture body says Foreground model review while its test
job is Review image details; this is component evidence, not an authentic editor
journey or a demonstrated production wording defect. Full ordered completion,
keyboard/scaling, human comprehension and actual editor states remain unreviewed.
The `image-review-specific-detail` receipt must therefore remain partial.

Backlog comparison found BUG-312's Reader/Root cleanup precedent; it owns another
process/window, so it is not reopened or claimed fixed here. F3's read consumer
integration stays under R2B. One further integration boundary is explicit:
`_stage_add_related_suggestions` calls `_prepare_confirmed_tag_values`, which can
show consequential conflict/identity dialogs before its final `revalidate` callback.
Merely observing asynchronously before this call would weaken the final freshness
guard. R2B must preserve the after-decision revalidation boundary through an
explicit continuation; do not substitute a cached pre-dialog observation.

## Source/recovery/publication boundary

Only drain-guard hunks are owned in the shared progress file. Preexisting ETA and
queue-time hunks remain untouched and unstaged. The exact original shared source,
owned forward patch and hash-pinned inverse-checkable recovery artifact are
retained in `.tmp/flow04b1r2a-20261028`; tests ran after applying the scoped source
candidate in this development checkout. Source recovery must reverse only the
owned patch, preserving other owners' changes. No native fixture is a target.
Reversing the patch on a disposable copy restored the exact original file bytes,
including unrelated hunks. The live shared source was not reverted for this check.

No real editor caller opts in yet. No application version/runnable checkpoint,
public export or release claim follows: current source tests depend on the shared
execution-scope foundation whose public source closure is still unqualified.
Next R2B integrates detached requests, retained delivery/Close and final staging
continuation, with delayed/failure/retry/cancellation and both-theme journey checks.
C3A, retained fixtures, failed startup path, Root/Reader/probes and shared caches
stayed untouched. App check: up_to_date 26.1023.50603/build22391.
