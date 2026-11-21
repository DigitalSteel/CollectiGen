# FLOW-04B1R2B2QD coordinator shutdown evaluation

2026-10-28; source `718ac7dd`. Bounded source-component Evaluate outcome; no
application code changed. Product fit: a shutdown request must not lose an exact
review result, abandon a preference write or claim saved image data that was only staged.

## Frozen scope and reuse

Reused original BackgroundJobManager.shutdown(wait=False), execution-scope physical
drain, CoordinatedCallTask, detached native observation, preference publication,
prepared native_editor/coordinated fixtures and the original Undo/discard/Close
controls. Tests use fresh four-Tag synthetic catalogs and explicit synthetic native
settings paths. No retained host, user library, shared cache or native Root/Reader
entry was exercised. No new scheduler, cancellation policy or writer was added.

Three cases run serially per theme; dark 3 passed in 4.80s, then light 3 passed in
4.72s. The fixture retains its coordinator until final shutdown(wait=True) confirms
all remaining owned threads have drained.

| Case | Observed result |
| --- | --- |
| Running detail read | Nonblocking shutdown reports incomplete drain; editor Close stays held while read is blocked. After release, cancellation produces no staged fact, the exact scope drains and original Close completes. |
| Running native preference publication | Shutdown marks the manager job cancelled, but the admitted writer completes. Its operation-local verified result survives manager cancellation; preferences read back exactly, then the original visible Discard confirmation permits Close. |
| Queued preference publication | An independent synthetic IO-capacity job keeps publication queued. Shutdown cancels that queued request without invoking the writer or changing settings. Its own scope drains; original Undo and Close work, then the separate capacity job is released and the whole test coordinator drains. |

All cases preserve original image and sidecar bytes. Read cancellation stages
nothing. The running-write case deliberately discards only its synthetic pending
image draft through the real QMessageBox Discard control, rather than injecting
_confirm_discard. It does not undo the separately admitted preference publication.
The queued case retains the staged image decision until explicit Undo. These are
independent authorities; coordinator cancellation alone is not evidence of write
rollback or nonpublication.

The running-write timer continues to deliver callbacks while awaiting release.
This establishes component event-loop liveness, not a throughput/latency benchmark.
The per-scope drain is intentionally distinct from another independent coordinator
job: closing one finished editor scope does not establish application-wide shutdown.

## Review and remaining boundary

Selected light busy-publication and queued-refusal captures were inspected at
1920x1080. The source editor retains visible progress/Close wording and disables
conflicting actions until its own drain; the queued result restores Undo/Save and
shows a review notice. The mature image identity-repair/editor pattern remains the
comparison. Previously registered Q/F1 action/occurrence guidance, QC-G1 selection
glyph and generic Close tooltip wording remain open; no new independent visual
finding or layout change was introduced. The existing goal-led detail-preference
journey stays partial, not promoted by these component shutdown cases.

Q still requires application-wide owner shutdown, complete ordered theme/keyboard/
scaling and F1 acceptance. No main-window owner/process-lifetime, packaged startup/
Close, native first-write or atomic staging qualification follows from this test.
Save remains S. The failed original-host Refresh Libraries route and native holds
were not retried. No hardware/manual criterion was silently marked passed.

Source, harness, case results and captures are pinned in the receipt. No deployed
artifact, version change, public export/push or CI run is appropriate for this
verification-only step. Existing mixed native dependency closure remains unqualified.
App check is up_to_date 26.1023.50603/build22391, and no competing active owner was
found. C3A, retained fixtures, Root/Reader/probes, Local Only and shared caches stayed
untouched. Next: Q's existing F1 retained-Close wording/action/occurrence review and
ordered keyboard/scaling evidence; do not repeat these passing coordinator cases
unless their inputs change or an application-wide shutdown check needs them.
