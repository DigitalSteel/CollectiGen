# F11 — Explicit Automation and matching-image source qualification

F11's bounded source qualification is complete: ten distinct cases pass and
eight current light/dark captures were inspected. The application source is
unchanged. The fix is in test lifetime and deferred-dispatch assertions, not
production Tag Details or transaction behavior. Whole native/destination/data
effects and novice acceptance remain separate existing gates.

## Diagnosed boundary and permanent harness correction

The old test pumped Qt platform events inside the finishing driver after the
original Tag Details dialog had synchronously emitted Accepted. Production
deliberately queues the matching-image destination with QTimer.singleShot(0)
after completion. The test both re-entered event processing before its exec
caller unwound and expected that deferred destination inside the same driver.
It could remain waiting in exec despite a hidden, already-finished dialog.

The decisive failed receipt records driver_entered=true, driver_returned=true
and finished=[1] before the modal deadline. Its second result, Rejected, was
issued by watchdog cleanup. Separately, the earlier post-modal Category refresh
proves that run had already returned from exec before its fixture-wide watchdog
expired. These facts supersede the speculative early-timer diagnosis. No Qt
internal flag-reset defect or production closure defect is asserted.

The inherited matching test now asserts synchronous delivery in the driver,
returns to the owning exec caller, then processes the queued destination and
checks exactly one handoff. Close still dispatches none. The new F11 harness
rejects platform pumping while an active owner has already delivered, scopes
its deadline to the modal call, and records driver/finished/returned phases.
Qt callback exceptions fail the test. An attempted future regression fails
with an actionable assertion instead of an indefinite retest campaign.

## Frozen results and inspected states

Four conflict cases cover reading refusal, no automatic retry after reading,
Close without Automation dispatch and explicit stable-ID/origin dispatch once.
Four matching cases cover a retained proposal, late reading refusal, explicit
retry versus Close and delivery after actual accepted completion. Two negative
cases preserve a retained proposal when its scope or source changes. Original
post-modal Category refresh is included. No actual rule or image job is run.

The final proof combines nine affected cases and the one light-Close case whose
post-return assertion also changed. Only failed/fix-invalidated cases reran;
F08-F10 and broad/native campaigns were not repeated. Earlier failed and
interrupted attempts are retained without promotion. A bounded read-only
gpt-6-astra/high source consultation confirmed the misplaced watchdog and
callback boundary; it ran no tests and made no edits.

Eight 980x650 source frames fit within 1080p in both themes. The full matching
status explains that Continue opens review and Close leaves without opening it;
More Status exposes the shortened footer. The persistent Help and action/footer
placement reuse the existing Tag Details factory. Conflict action injection and
the blank synthetic field panel are explicitly labelled harness content. These
frames are not evidence for the original full panel or destination workspace.
The matching continuation competes visually with the generic primary Save Tag;
this remains the existing UX-01/G86C combined action/outcome hierarchy finding,
not a new implementation detour. No additional production finding is inferred
from synthetic blank content or the injected conflict button.

## Limits, authority and next action

Product fit: explicit review authority remains separate from reusable Tag and
image drafts. Original guards and canonical source handlers are reused. The
source qualification does not imply saved rules, image effects, complete native
entry/destination, packaged/DPI/AT or independent novice acceptance. The journey
review stays partial for those states and existing action/outcome hierarchy.
No manual acceptance request blocks independent source progress.

All pinned production dependencies equal clean HEAD; unrelated dirty native
wrappers and user edits are excluded. C3A stays blocked, retained fixtures stay
untouched, and no Root/Reader/probe/GPU/model trial, private/default/Local Only
access, actual reset/recovery, deployment, public export, push or CI occurs.
There is no runnable artifact or release-version change. The source checkpoint
contains only tests, contracts/evidence and affected navigation. Next existing
source row is F12 independent appearance; F11's retained modal stall is resolved.
