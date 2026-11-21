# LRN-01G43A2A - Partial duplicate-recycle accounting source checkpoint

2026-10-30;based on 5ee70752. [Frozen criteria](LEARNING_DUPLICATE_PARTIAL_RECEIPT_EVALUATION.md).
[Pinned review](patches/LRN-01G43A2A-source-review.json);
[source recovery patch](patches/LRN-01G43A2A-integration.patch).

Product fit:keep reviewed duplicate-family outcomes understandable after a partial
batch. Reuse canonical Recycle Bin authority,stock coordinator/task/progress and
standard Future/Event;preserve exact facts,user choices and recovery boundaries.

## Ownership and reuse

BUG-329 reproduced known receipts lost after first success and misleading ambiguous
failure wording. Single primary owns core duplicate accounting,parent orchestration
and generated checks. Bounded read-only Astra/high review confirmed handoff risks;
primary integrated every finding. No worker edits. Frozen scope/check map and review
are retained under .tmp/lrn-full/g43a2a.

Stock manager assigns result only on complete;cancelled/failed delivery has no
aggregate. Canonical apply_recycle returns a saved record after success. Legacy
orphan batching uses another adapter;Knowledge review_safe_batch is domain-persisted
state,not this result channel. Smallest gap is immutable duplicate-family accounting
and a standard per-invocation Future finalized beside the accumulator. Copy primitive
ID/path/error strings;never retain mutable plans as final outcomes. No new scheduler,
writer,journal,storage or recovery engine. Future is not process-crash persistence.

Five parent methods change;two superseded terminal handlers removed. Four existing
custody tests adapt recycle receipt semantics. Raw unowned prefix/history exact;
16 pinned references unchanged,including canonical writers,transfer,manager/task,
currentness/history helpers. Keyed search unchanged. Accepted recycle writes are
unkeyed so each accepted invocation owns its receipt;shared-input/coordinator test
proves neither owner's Future can be bypassed by keyed coalescing.

## Accounting and failure boundary

Checkpoint/currentness precede invocation. Returned canonical callback success is
confirmed before progress;an invoked family without a receipt is unconfirmed,not
unchanged. Later cancellation/currentness/progress failure retains earlier success
and exact unattempted families. Ambiguous per-family errors preserve uncertainty;
recovery-required/InterruptedError stops further invocation. Generic per-family
errors preserve the prior continue policy with the next checkpoint/currentness.

The finally block publishes once. Nonblocking terminal reads distinguish verified
never-invoked from started-but-missing accounting. Parent acknowledges once,stores
outcome before fallible presentation,and independently attempts refresh,known-change
notification and settlement. Known paths notify once even if regroup/cache/badges/
render fails. Every error remains retained;Resolve is held until a successful fresh
render. No automatic retry or Close. All-success remains quiet. Exact counts and
family paths distinguish confirmed moved,unconfirmed and not attempted. Existing
G43A1 accepted-write custody/read-only detach stay intact. Callable return precedes
terminal observation;physical worker drain is independently verified.

## Verification and visual review

Final focused-04:127 passing checks in34.92s:13 core,32 accounting UI,39 prior
custody and43 sibling history. Coverage includes cancellation/currentness after
first success,ambiguous/recovery/InterruptedError,progress faults,duplicate identity,
never-started/missing receipt,two accepted owners,all terminal deliveries,duplicate
delivery,refresh/presentation/notification/settlement failures and fresh-render hold.
All generated managers physically drain. Every focused run passed;review additions
justified subsequent runs. Earlier logs/XML/visual01 remain retained. Final visual02
pins final source and records no traceback/callback error.

Six Windows source cases/10 inspected captures:dark/light cancellation,ambiguous
second invocation and refresh failure.1920x1080 logical,DPR2,Segoe UI10. Pending
scope,50percent/1of2 families/elapsed1s and fixed footer readable. Final outcomes
separate1/0/1,1/1/0 and2/0/0 counts. Refresh attention holds resolution and names fresh
search. Mature history custody/stock footer reused without another action panel.
Exact path details verified in focused checks. Existing weak light borders route
to UI-06/shared theme;generic Duplicate search prefix routes to G43B consistency.

Manual empty report/pair configuration and private recycle submission are component
evidence only. No normal entry/search/preview/protection/confirmation qualification.
No actual image,recycle,decision,reset or private operation. Real writer persistence,
process interruption,recovery,global Close,native/package/startup/saved-state/font/
accessibility and novice comprehension remain untested. Journey review is partial.
Coarse planner maps289 modules and full checkpoint;focused boundary checks are
proportional,not a full-suite or release claim. Source inverse/forward recovery
passes on five disposable normalized source files;not installed/user-file recovery.

Documentation and journey manifest checks pass. Owned navigation targets resolve;
full map retains680 preexisting errors with no new errors. Required reviewed
acceptance remains incomplete for explicitly untested connected/native states.

## Evaluation and next action

BUG-329 source corrected;G43A2A source implemented,Evaluate partial. G43A2 retains
actual-data/native/recovery acceptance. Freeze G43B's exact parent guidance/reading
methods and check map next;reuse existing Help/F1/Library/Find/Return,ordinary/frozen
modes and no-replay guards. No new C3A planning or runtime trial.

Corpus58 topics/rev37/51 contexts and census193=9 infrastructure+41 joins+2 legacy+
2 holds+1 reviewed-open+138 initial reviews unchanged. Full LRN/G/H active.
C3A blocked;fixtures,G16/G31,Root/Reader and Local Only untouched. Clean source
composition/shared Pack/private completeness/native/package/recovery gates retain
deployment/export/push/CI holds;none attempted. Supported update check confirms
26.1027.30824/build22943 up_to_date;one check at this review,no repeated polling.
