# FLOW-04B1R2B2QS enrolled catalog scale evaluation

2026-10-28; source base `7b781da8`. Bounded Evaluate outcome; no application
source changed, no UI was launched and no prior small-fixture suite was repeated.
Product fit: find foreground work that can still interrupt an exact fact review,
while preserving native snapshot/identity/evidence boundaries and recovery.

## Frozen checks and results

Reused the original generated native-profile fixture, enrollment, native stores,
request/observer, snapshot/planner and related-suggestion services. Each catalog
adds unrelated Tags to the original four-Tag reviewed footwear example, retaining
two exact occurrences, three graph rows and one Category. Unknown fields remain.
Two samples per case measure wall time; the foreground maximum budget is 250 ms,
reusing `test_prepared_large_vocabulary_editor_opens_within_interaction_budget`
in `tests/test_editor_queue_performance.py`. That existing test uses 20,000 Tags.
The initial 1k/10k measurements were extended to that established scale after
10k approached the budget; completed cases were not rerun.

| Total Tags | Request preparation maximum | Choice projection maximum | Observation maximum | Snapshot bytes | Foreground gate |
| --- | --- | --- | --- | --- | --- |
| 1,004 | 16.12 ms | 9.38 ms | 12.27 ms | 200,220 | Pass for this fixture |
| 10,004 | 158.47 ms | 99.72 ms | 111.95 ms | 1,928,226 | Pass for individual components |
| 20,004 | 428.17 ms | 201.58 ms | 247.97 ms | 3,858,226 | **Fail** |

At 20,004 Tags, preparation samples were 246.54/428.17 ms and projection samples
146.82/201.58 ms. Their per-sample arithmetic sums are 393.36/629.75 ms; these are
component accounting, not measured end-to-end UI freezes or a novice journey.
Request preparation alone exceeds the frozen budget. Host load was not controlled,
two samples are not a p95 study, and the fixture has minimal sparse relationships.

Every case retained original/native snapshot equality and the reviewed modifier-
preserving result white footwear + white boots. No truncation, participant error
or functional assertion failed. Script exit zero means the evaluation completed;
`foreground_gate_pass=false` at 20k is an actual failed qualification criterion.

Related `suggest` calls in this sparse fixture were 0.19–0.35 ms. This does not
qualify full editor `_refresh_suggestions`, dense graphs, preference saves or their
IO latency. No preference save, QWidget/QApplication, installed target, native
Root/Reader process, model or user library was exercised.

## Discriminating profile and next correction

Separate cProfile runs are diagnostic, not budget timings. The preparation profile
shows whole lifecycle serialization and two canonical FrozenPayload JSON validation
walks. Choice projection decodes the whole 3.86 MB payload eight times while
obtaining inputs/occurrences and planning the two choices. The small actual review
input remains bounded, but unrelated enrolled identity evidence grows the payload.
Do not remove evidence or weaken validators just to improve the measurement.

Next FLOW-04B1R2B2QP implements a bounded foreground representation: reuse existing
immutable native/lifecycle representations and worker-prepared typed projections,
preserving the full canonical snapshot and exact participant/incarnation/default-
pair/unknown-field bindings. Investigate those existing immutable types before
choosing a cache or new serializer. No mutable shared decode cache, validator-bound
relaxation, stale loaded-byte shortcut, evidence pruning or new scheduler.
Exit: the 20k foreground preparation and actual delivery path meet the established
250 ms budget with native parity, stale/cancel/current-binding guards and exact
read-back/source evidence. Run only affected checks; keep larger/dense cases and
unmeasured lifecycle states explicit rather than inferring universal scale support.

Q remains partial for full refresh/preference costs, F1, ordered light/dark
keyboard/scaling review and owner shutdown/Close. Source observation is still not
atomic freshness at staging; Save remains S. Those criteria were not marked passed
by these component measurements. No runtime/deployment/version/public push is
appropriate for this evaluation-only checkpoint. C3A and retained fixtures stayed
untouched; failed startup, Root/Reader/probes and shared-cache restrictions remain.
The supported app check was up_to_date 26.1023.50603/build22391; no competing active
milestone owner was found. A shell quoting failure before the 20k dispatch is
retained separately; it did not execute a fixture or replace measured results.
