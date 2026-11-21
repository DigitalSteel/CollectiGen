# LRN-01G43A2 - Partial recycle-family receipt evaluation

2026-10-30;based on 90d80f74. [Prior boundary](LEARNING_DUPLICATE_REVIEW_CUSTODY_FIX.md).
[Frozen inputs,observations and exact evaluation source](patches/LRN-01G43A2-receipt-evaluation.json).

Product fit:retain every known completed family and distinguish uncertainty from
unattempted work after an interrupted accepted batch. Reuse canonical recycle
service and stock coordinator;preserve transfer journals,recovery and image facts.

## Frozen scope and execution

Previous goal turn made progress with G43A1. G43A2 is the next ready independent
safety child;single coordinator,no delegation. Freeze nine source identities and
three cases before execution. Actual parent constructor and original _apply_recycle
worker run with generated canonical fingerprints and two no-IO family adapters.
The report has empty groups and manually supplied choices;apply is private setup,
not a visible recycle-preview journey. No normal profile,image,scan,history,
decision/recycle writer,journal,transfer,recovery,Root/native or actual reset runs.

Wrap only the submitted JobProgress instance's update method. After first adapter
success and moved append,publish original progress then hold at that exact boundary.
Confirm the first generated completion and retained write observer,then request
manager cancellation,refuse second frozen authority,or return an ambiguous second-
family acknowledgement error. Release the same hold once and compare worker return,
one-shot manager observer,Qt delivery and owner changed/status/warnings. Finally
restore the instance method and physically drain every owned manager. No process
or task remains. Three cases passed first run in2.78s;these are diagnostic deficiency
reproductions,not functional or native acceptance.

## Discriminating results

| Boundary | Generated facts | Terminal/owner result | Disposition |
| --- | --- | --- | --- |
| Manager cancellation | First family returned success;second unattempted | cancelled,no manager result;Qt cancelled;zero owner changed identities | Known first receipt lost |
| Frozen authority refusal | First family returned success;second unattempted | failed,no manager result;Qt failed;zero owner changed identities | Known first receipt lost |
| Second ambiguous acknowledgement | First success;second outcome uncertain | complete,first identity preserved;owner reports Moved1/1 need attention | Known first retained;warning wrongly says some families were not moved |

G43A1 correctly keeps owner/observer visible and gives honest global uncertainty
for the first two cases. It does not reconstruct exact known-family receipts.
Do not describe every error as receipt loss:the third case preserves first-family
identity/count. Its warning treats an ambiguous exception as a no-move result;
an exception alone cannot prove unchanged or rolled-back files. All observed
effects are generated memory facts;no actual movement/corruption was reproduced.

Stock-source review explains the difference. BackgroundJobManager sets job.result
only for complete state and clears it after one-shot observers. CoordinatedCallTask
emits cancelled with no payload;querying historical job.result later cannot recover
the aggregate. RecycleBinService.apply_recycle returns a saved RecycleRecord after
canonical success. Recycle Bin's legacy orphan batch already returns completed/
errors/cancelled explicitly,but uses another worker path. These are reuse evidence,
not permission to change coordinator semantics or duplicate the canonical writer.

The always-on New User Workflow review records the third-case warning under
BUG-329:state=ambiguous generated second-family acknowledgement;severity=high
result/recovery authority;disposition=G43A2A. No screenshot or full novice/visual
acceptance is claimed from this diagnostic run. Existing G43A1 known-result and
search-cancellation evidence stays pinned and qualified at its original level.

## G43A2A frozen correction criteria

G43A2 Evaluate is complete within the frozen boundary;the preserve-receipts outcome
is not done. G43A2A implements after this evidence and before G43B guidance.
Own duplicate batch orchestration/result accounting and exact UI presentation,
plus focused generated regressions. Reuse stock services and documented standard
result/thread primitives first;inspect any applicable existing batch result owner
before adding a helper. Identify each real gap before custom work. No generic
coordinator-result retention change,writer/journal/transfer redesign or history
class edits are justified by this evaluation.

Required invariants:retain each returned-success identity/count exactly once;
separate attempted-but-unconfirmed from not-attempted families;preserve error and
recovery-required evidence. Cancellation/currentness before a later invocation
must not erase earlier successes. InterruptedError or an exception from inside
an invoked writer remains uncertain unless the canonical owner supplies stronger
evidence. Never infer zero,unchanged,not moved or rollback from missing aggregate.
No automatic retry or silent batch continuation across a currentness refusal.

The owner must receive an immutable final accounting after physical worker return
even if the normal stock terminal signal is cancelled/failed. Preserve G43A1
pending completion custody and ordinary read-only search detach. Apply known
success report/badge/changed refresh once;show unknown/unattempted/recovery scope
without fabricating moved counts. Do not silently retry or re-run changed input.
If acknowledgement or result rendering itself fails,retain known receipt and error
instead of reverting to a false no-change message.

Freeze the exact change-to-check map before code:two-family cancellation and
currentness after first completion;ambiguous second failure;all-success;first-
family refusal;recovery-required;external cancellation after final return;Close/
Escape/done/write-cancel custody;unchanged read-only search and sibling history.
Use no-IO adapters/stock task,exact known/uncertain/unattempted sets and physical
drain assertions. Required affected Windows source result states,source patch
inverse/forward,docs/journey/map and full owned-diff review. Do not qualify actual
image/transfer/native/recovery/package behavior from those component tests.

## Continuity and remaining gates

No application-code changes in this checkpoint. BUG-329 now has bounded generated
reproduction;G43A2A is next. No new corpus/article/census acceptance:193 roles=
9 infrastructure+41 joins+2 legacy+2 holds+1 reviewed-open+138 initial reviews;
58 topics/rev37/51 contexts unchanged. Full LRN/G/H stay active.

C3A blocked;retained fixtures,G16/G31,Root/Reader,Local Only and actual resets
untouched. Clean composition/shared Pack/private completeness/native/package/
recovery gates still prohibit deployment/export/push/CI;none attempted. Existing
updater result retained without repeated polling in this run.
