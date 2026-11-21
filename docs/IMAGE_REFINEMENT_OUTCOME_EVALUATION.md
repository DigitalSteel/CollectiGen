# FLOW-04B1 additional outcome evidence

2026-10-28; base `73309ff3`. Source-component evaluation only. Product fit:
exercise explicit review choices and recovery using the existing editor, native
authority fixture, footer and guarded sidecar writer. Preserve raw evidence,
image bytes, exact scope and user save authority; no application source changes.

## Completed bounded outcome

Six additional synthetic checks pass in each theme: dark 6.35 seconds; light
6.12 seconds. Keep Original, Skip Review and Cancel are each reached through
public Review Details, leave no draft/sidecar/image change and permit normal Qt
window Close. A changed consumer-policy file refuses Add Specific, shows the
footer warning and exposes the exact changed-source/Reload reason through the
visible More Status control. Close succeeds without resetting that disposable
stale store. Existing four-participant and positive Undo/Save/reopen evidence
from [FLOW-04B](IMAGE_REFINEMENT_VISIBLE_EVALUATION.md) remains reusable; it was
not rerun merely to increase counts.

Initial dark run: five passed, one assertion failed. The test incorrectly expected
the full refusal reason in the condensed footer label. Source inspection of
`qt_app/status_notifications.py` and `qt_app/components.py` located the existing
More Status disclosure; the revised test clicks it and checks the visible full
reason. Initial source/runner/log/XML/captures are retained, not overwritten.
This corrects the test's assumption; it does not establish that hiding the next
action in a disclosure is optimal novice feedback.

## Discriminating delay result

At the actual `capture_live_refinement` and `record.save` call boundaries, inject
250 ms of latency before calling the original implementation. A 10 ms Qt timer
receives zero callbacks during either wait in both themes. Snapshot waits measured
250.41/250.14 ms (dark/light); save waits measured 250.28/250.33 ms. These are
deliberately injected timings, not measured normal storage latency or proof that
an ordinary save is slow. The source calls both boundaries synchronously from UI
handlers; the experiment establishes missing event-loop service under slow I/O.
No painting/input responsiveness, moving activity, elapsed feedback or safe
in-flight cancellation has been qualified. The pending Save capture still shows
Unsaved changes/Save Changes without a saving phase. Completed save closes and
reopens cleanly; that does not remedy the wait.

FLOW-04B1-F3 (medium, confirmed conditional responsiveness gap) owns this finding.
Do not solve it by pumping events around a write or moving a live Qt-bound record
to an arbitrary worker. Read cancellation and non-interruptible commit/Close
have different safety boundaries. Failure/retry qualification remains open.

## Reviewer heuristic and disposition

Inspected exactly: dark and light no-op decision, dark expanded refusal, dark
save-before-wait. Other retained captures are unreviewed. The same related-Tag
dialog layout keeps Add Specific/Keep/Skip/Cancel grouped and original-preserving
language explicit. The empty occurrence selector has keyboard focus and Add
Specific is disabled until an exact choice; it has no visible field label or
placeholder. Record that ambiguity under existing FLOW-04B-F1 rather than invent
a second scope-clarity owner. The root Set Context emphasis remains unqualified.
The refusal detail is legible at 1080p and supplies Reload; the condensed warning
requires More Status for the actionable reason, retained under F1's review.
No clipping/overlap was observed in these four states; full keyboard/scaling and
ordered novice acceptance remain incomplete. This is not a novice study.

FLOW-04B-F2 is explained by production zero-delay Feedback insertion: after
ordinary queued layout work settles, the new test sees Feedback in both themes,
and both inspected decision captures show it. No theme correction is justified.

## Next narrow step and limits

FLOW-04B1D is a one-time correction contract: inspect existing prepared-context,
background job/progress, save transaction and Close/recovery owners. Freeze
separate read and save implementation children, exact immutable inputs/results,
stale guards, cancellation/commit gates and proportional failure/retry checks.
Read work must remain cancellable before staging; Close during commit must retain
custody and explain any wait. Reuse stock services first. Do not repeat unchanged
delay characterization or claim passing characterization means responsiveness.
F1 remains an explicit visual acceptance issue to resolve alongside that work.

The receipt stays partial and the stock journey validator must return incomplete.
Planner expansion to shell-ui is coarse; no runtime source changed, so only these
six new boundary/outcome checks were justified. No version/build/deploy/public
push applies to this isolated evaluation. C3A and all retained fixtures remain
untouched; no Root/Reader, failed startup route, native probe or shared cache was
accessed. FLOW-02/07B/08C/10B retain their recorded technical holds. Codex update
check: up_to_date 26.1023.50603/build22391; no competing active milestone owner.
