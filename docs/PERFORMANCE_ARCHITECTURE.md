# Performance architecture and regression contract

**Roadmap owner:** [`PERF-01`](ROADMAP.md)

**Related contracts:** `UX-01`, completed `PERF-02`/`PERF-03`, `DATA-01`

**Audit date:** 2026-08-29

This document records the architecture findings and performance guardrails for
CollectiGen's whole-application responsiveness audit. It is not a second
backlog: priority and completion remain in `docs/ROADMAP.md`, and each measured
failure becomes one deduplicated `docs/BUG_BACKLOG.md` entry under its owning
workflow. No Local Only library content was inspected for this audit.

## 2026-09-16 coordinated performance completion review

Product fit: finish the measured collection-to-training performance investigation
and qualify current navigation through the shared package services and job
coordinator. Preserve source authority, exact captions, all publication and
recovery checks, and the user's normal-app acceptance boundary. Only generated
synthetic data is inspected.

The checked `PERF-01` baseline is an ongoing contract, not a claim that every
later performance report is closed. This continuation owns the current C2a
investigation and reconciles its remaining evidence with `BUG-207`; accepted
training (`TRN-04`) and the separate collection usability review stay separate.

Change-to-check map:

- `tools/profile_training_package.py` and its focused tests: add a bounded,
  deterministic training-resolution JPEG/PNG/WebP corpus while preserving the
  existing tiny-PNG default. Record source and sidecar preservation, corpus
  composition, phase counts, timings and code/runtime provenance. Run ordinary
  and cProfile measurements separately, without concurrent verification load.
- No package optimization is selected before the representative profile
  identifies its cause. Any later package-path edit requires exact comparison,
  direct-consumer checks and the existing real 10k package gate. The passing
  558-check caption-matcher checkpoint remains evidence for unchanged code;
  profiler-only edits do not invalidate that package correctness qualification.
- Current `Dataset`, gallery and training dialogs changed after the last
  navigation receipt. Run the existing isolated 10k/20k navigation gate once
  against current sources. Its conservative planner selects 217 modules;
  this measured audit does not claim to rerun those unrelated behavioral suites.
- Validate owned documentation links, roadmap routing, backlog structure and
  whitespace. No release, native training or Local Only inspection is included.

Completion requires representative package attribution, disposition of any
measured redundant work, current bounded navigation evidence, and one
consolidated normal-app comprehension/lifecycle review. A passing synthetic
profile cannot substitute for that last review or establish universal package
throughput.

Evidence under `.tmp/perf01-completion-20260916/`:

- `representative.json` and `representative.prof` cover 27 generated RGB images:
  nine each of JPEG, PNG and WebP, balanced across 512x512, 1024x768 and
  1536x1024. Total source bytes: 24,191,453. The 1024 target is plan configuration;
  this package preserves original image dimensions and source bytes.
- Ordinary fixture generation takes 3.056 s; candidate planning 2.444 s,
  preview 0.552 s and publication 3.514 s (6.510 s for those three application
  phases). Total harness wall time is 9.665 s. Sampled process working-set peak
  is 320,753,664 bytes, including fixture generation and interpreter state.
- There are 108 image inspections and caption projections, 216 candidate source
  reads, 54 transform source reads, three candidate revalidations, and one each
  of staged and published verification. Inspection takes 2.116 s, including
  0.561 s of candidate source reads; projection takes 0.651 s. These inclusive
  spans overlap and must not be summed. The final receipt audit is separate.
- The separate CPU profile attributes material remaining time to decoding
  (including WebP) and verified publication. Both runs preserve every image and
  sidecar hash. This evidence does not justify dropping decode or a validation
  phase, caching unverified image facts, or claiming universal throughput.
  Prior measured redundant source-path and matcher work is already corrected.
  Four focused profiler checks pass, including both complete corpus modes and
  restoration of instrumentation after an exception.
- `navigation/qt_navigation_profile.json`: the current uninstrumented 10k pass
  has a 179.915 ms maximum cold gap. The 20k run fails on Dataset's cold
  background-to-UI completion gap: 278.125 ms against 250 ms, with 1,013.889 ms
  usable completion. All warm, queue/card, cancellation and exception checks
  pass. Preserve this failure; it is not replaced by a later diagnostic pass.
- `dataset-trace/` exits with code 1 before its final receipt, without a Python
  traceback; its running receipt is incomplete, not passing evidence.
  `dataset-trace-durable/` completes with incremental spans in
  `dataset-trace-events.jsonl`. That instrumented sample does not reproduce the
  failed bound. Dataset's digest parsing/encoding take 161.77/133.85 ms on the
  worker; UI materialization takes 186.05 ms, including 143.58 ms for binding.
- `dataset-cprofile/` also exits before its final report, but retains the
  requested worker/UI profiles. `dataset-ui.prof` identifies three shared
  command-controller refreshes and ribbon rebuilds in one page materialization.
  Source review confirms placeholder removal and insertion expose transient
  stack indexes before the explicit refresh. This is evidenced redundant work;
  it does not establish that it alone caused the original 278 ms sample or the
  unexplained diagnostic process exits.

The correction extends the change-to-check map to the lazy page-replacement
block in `qt_app/main_window.py` and focused shared-command lifecycle checks.
Replace the placeholder atomically, preserve the active page, and refresh its
canonical ribbon once. Retain current command authority, selection, delayed
page preparation and cancellation. Verify focused shell/Dataset consumers,
fresh isolated 10k/20k navigation and the seven-page supported-1080p smoke gate.
No package code changes; the retained real 10k package qualification remains
valid and is not needlessly repeated for this shell correction.

Final automated results:

- `shell-tests.xml`: 81 checks pass in 55.97 s across shared commands, command
  bar, secondary commands, Dataset preparation and delivery, workers, navigation
  icons, settings navigation and deferred editor delivery. The new real-stack
  cases verify one final command context, no transient context, preserved active
  or inactive selection, correct later navigation and idempotent page reuse.
- `routing-tests.xml`: all 25 test-routing checks pass; the new profiler module
  is registered in the tooling suite. Together with its four focused checks,
  **110 distinct checks pass**. The shell planner's 63-module conservative
  selection is not claimed in full. Independent review found no blocker in
  selection, command authority, QObject ownership or late delivery.
- `navigation-final/qt_navigation_profile.json`: **all declared checks pass at
  both 10k and 20k**, in isolated processes with the final application source
  fingerprint `a25428a2b9dfcc067a324e1b93a1d8040133cea46667c9ddc6819899b6ffffa7`.
  Dataset cold feedback takes 5.89/7.29 ms, usable completion 664.14/770.63 ms,
  and maximum cold gaps 155.70/179.57 ms. All-page warm maxima are
  61.87/84.06 ms. Warm work reuse, bounded rows/queues, cancellation, coverage
  and uncaught-exception checks pass. These are bounded samples; neither they
  nor the ribbon fix explain the earlier diagnostic process exits.
- The first visual run fails its activity-strip clearing assertion, before
  completing the report. `visual-activity-failure.json` reproduces zero active
  jobs with one stale polled **Checking local components** display; invoking
  the canonical snapshot sync immediately clears both label and progress.
  `qt_visual_test.py` now syncs the shell after draining fixture jobs and before
  beginning its exclusive activity checks. The 250 ms polling timer, actual
  application behavior, assertion and threshold remain unchanged. The exact
  failure is retained in `visual/` and `visual-diagnostic/`.
- `visual-support-tests.xml`: 41 status-footer and visual-tooling checks pass in
  5.76 s. These are additional to the 110 above: **151 distinct checks pass**.
  This test-harness correction does not invalidate the final navigation report.
- `visual-final/report.json`: all seven supported-1080p main pages pass with
  zero detected layout issues. Primary inspection covers Dataset and Setup,
  including the correct ribbon context and active-background-work presentation.
  The corrected fixture retains the original activity-state assertions.

The representative package investigation has a bounded disposition: retain the
now-measured decode/source/publication work and the prior verified reductions;
do not add an unproven cache or launch another native training measurement.
The package path is unchanged by the shell fix. Historical Setup/resource and
native-training timings retain their documented scope and limitations.
The current C2a automated work is ready for consolidated normal-app review.
`BUG-207` stays open until that
review passes; the continuing `PERF-01` contract remains applicable afterward.

Best steps for the remaining performance review (one session):

1. After ordinary startup/status work finishes, open Dataset and Ingest, close
   the app, then reopen unchanged twice. Completed statuses should be reused;
   any genuine required check should name its reason and remain cancellable.
2. Visit Dashboard, Ingest, Dataset, Review, Rules, Knowledge and Setup, then
   return through them. Verify the ribbon belongs to the selected page, usable
   controls appear promptly, and long work shows truthful progress without
   freezing navigation. Open and close the ordinary inspector/editor and menus.
3. On an intended disposable image, save and reopen one correction, then use
   its existing Undo/recovery path if desired. Verify selection, saved knowledge
   and unrelated completed statuses remain stable while background work runs.

Report pass/fail and any displayed job/reason only; no private images, prompts,
paths, caches or library inspection are requested. A renewed native failure or
repeatable stall is an in-scope `BUG-207` finding to attribute from its exact
action order. Collection workflow comprehension and generation/resolution
feature acceptance remain in their existing owners, not additional PERF tests.

## 2026-09-16 caption-rule matching during package preparation

Continuation after `21408abd`, under C2a / `PERF-01` / `BUG-207`.
Product fit: prepare collection images for training with less repeated caption
work. Reuse the shared Automation projection engine; preserve complete Image
Knowledge, rule explanations, source authority and recoverable publication.
Only generated synthetic fixtures are inspected.

Change-to-check map:

- `core/automation_rules.py`: normalize candidate tags once per rule search and
  prepare a matcher once per recursive search branch, before trying its unused
  tags. Keep preparation local to that branch; no cross-image or cross-call
  result cache. Empty/exhausted branches perform no matcher preparation.
- `tests/test_automation_matching.py`: compare the frozen prior matcher against
  adversarial/generated inputs and complete package manifests. Cover binding
  backtracking, display spelling, duplicate tag indices, rule order, live rule
  and variable edits, and bounded preparation work.
- Direct export/profile, rule repair/migration, reusable-value, authority,
  preparation and training candidate/draft/package consumers. No UI, schema,
  source-reader or transaction change; retain their unaffected prior evidence.
- The planner selects Automation/core-smoke conservatively (17 modules before
  the new test exists). The actual consumer ledger follows the call sites,
  including caption and package consumers beyond that mapping. Its coarse
  `full_at_checkpoint` flag is not a full-suite completion claim.
- The real 10,000-pair gate is required because the shared matcher changes
  caption projection throughout large training-package construction. Retain
  exact membership/artifacts, source preservation, stale/corruption refusal,
  cancellation and scratch bounds. No new visual or manual check is useful.

The initial controlled 100-pair profile attributes 1.462 seconds to rule
projection and 1.703 seconds to image inspection, of which source reading is
the dominant cost. It does not justify skipping image decoding or any of the
three package revalidations. The optimization therefore stays within rule
matching. Final measurements and checks follow.

Controlled synthetic evidence is under `.tmp/package-projection-20260916/`:

- `before.json` / `before.prof` and `isolated-final.json` /
  `isolated-final.prof`: ordinary complete runtime is 8.191 versus 6.492 seconds
  (21% lower in this single comparison). Separate cProfile runs attribute rule
  projection to 1.462 versus 0.880 seconds (40% lower), with 26,400 versus 13,200
  matcher preparations/template normalizations. Retain the timing caveat:
  complete wall time also includes variable filesystem costs, and this is a
  small synthetic corpus, not a universal or large-library speed guarantee.
- Both profiles retain 400 image inspections, 1,100 stable source reads,
  16,000 rule searches and three candidate revalidations. The source-reader
  cumulative times are effectively unchanged (2.066 / 2.083 seconds).
- `after.json` is an intermediate implementation before the exhausted-branch
  guard. `final.json` overlaps the tail of a consumer-test run and is supporting
  evidence only; the isolated final run is the comparison used above.
- `consumers.xml`: 542 affected checks pass in 144.74 seconds across 18 modules:
  export profiles; projection repair; rule-intent migration; reusable-value
  authority; Automation repository, ownership and conflict projection; Image
  Knowledge initialization; unified preparation; derived refresh; typed Image
  Knowledge; external evidence; candidate selection/refresh; plan drafts;
  package construction; dataset preparation; caption review. These loaded the
  implementation before its final exhausted-branch short circuit; retain their
  unaffected evidence and cover that added branch with the focused checks below.
- The independent worker's final `tests/test_automation_matching.py` run passes
  15 checks in 2.40 seconds. Eight explicit adversarial cases and 100 generated
  comparisons retain exact DFS results. Complete optimized/reference candidate
  and package manifests match, along with explicit captions, rule explanations,
  artifact comparison and pre-plan image/sidecar byte preservation. Empty and
  exhausted searches perform no unnecessary preparation; 512 nonmatching tags
  require one preparation. Rule/variable edits between calls remain visible.
- `scale.xml`: the real 10,000-pair gate passes in 673.77 seconds. Planning,
  preview and apply take 174.970 / 63.971 / 407.785 seconds. Cancellation reaches
  callback 64 in 2.498 seconds (second callback 0.000523 seconds; maximum gap
  0.934 seconds). Corrupted-caption refusal takes 15.489 seconds. Scratch remains
  143,562,958 bytes. Exact membership/artifacts, source preservation and all
  refusal/cancellation checks pass. The xunit2 `record_property` warning remains
  nonfatal and the metrics are present in the XML.
- Total: 558 distinct affected checks pass. The 10k run qualifies exactness and
  scale; it does not prove universal throughput or sub-250-ms cancellation.

Next dependency-safe C2a work: profile the retained image inspection/source-read
cost on a representative synthetic JPEG/PNG/WebP corpus at training resolutions
(Sol/high), before proposing reuse or another optimization. The tiny PNG fixture
does not establish where that broader workload spends its time. Keep collection
usability and normal-app acceptance open; this internal change needs no new
manual review and does not close broader `BUG-207`.

## 2026-09-16 training-source path inspection

Continuation after collection commit `d3d8d553`, under the already recorded
C2a package-cost follow-up (`PERF-01` / `BUG-207`). Product fit: prepare selected
collection images for training with less repeated filesystem work. Reuse the
shared stable-source reader while preserving exact bytes, source authority,
publication checks and recoverable transactions. Synthetic fixtures only.

Change-to-check map:

- `core/training_source_io.py`: use one non-following stat snapshot for each
  ancestor's existence, symlink mode and Windows reparse attributes. Retain every
  before/open/after ancestry walk, opened-handle/path identity comparison and
  source hash. No cross-file or cross-phase cache. Missing paths remain allowed
  for prospective destinations; permission/inspection errors fail closed.
- `tests/test_training_source_io.py`: exact stable bytes, bounded probe count,
  real symlink and parent symlink refusal, simulated Windows reparse attributes,
  permission errors and a parent changing during reading.
- Direct package/candidate/draft and shared generation, model, folder, collection,
  resolution and trainer-path consumers; the 10,000-image package gate retains
  source preservation, artifact exactness, corrupt-caption refusal, cancellation
  and scratch bounds. No UI/layout change warrants a new visual run.
- The planner selects 172 modules through the training/tooling mapping. The
  direct-consumer ledger and named scale gate are this change's proportional
  evidence; unrelated model execution, UI and release gates are not claimed.

Controlled 100-pair measurements are retained under
`.tmp/package-throughput-20260916/`: `before.json`/`before.prof` and
`after.json`/`after.prof`. Ordinary complete runtime falls from 9.942 to 7.851 s
in this comparison (21%). Separately profiled ancestry checks retain exactly
3,300 calls, while Windows link probes fall from 31,420 to 5,020 and existence
probes from 28,745 to 2,345: 52,800 redundant probes are removed. Stat/fstat and
the three candidate revalidations are retained. This is one controlled synthetic
comparison, not a universal throughput guarantee or closure of broader BUG-207.

Final evidence under that same directory:

- `consumers.xml`: **546 checks pass in 84.25 s**, covering the source reader,
  package/candidate/draft paths, trainer environment/pack, inventory, checkpoints,
  source loader, Windows file identities, model/workspace/provider paths, folder
  locations, generation, resolution and collections. `source-reader-final.xml`
  replaces the eight direct-reader checks after strengthening their no-extra-probe
  assertion (8 passed in 0.62 s); it is not added again to the total.
- `scale.xml`: the real **10,000-pair gate passes in 714.89 s**. Planning,
  preview and apply take 191.043 / 74.555 / 423.579 s. Cancellation reaches
  callback 64 in 2.345 s; second callback 0.001066 s, maximum observed gap
  0.893 s. Corrupted-caption refusal takes 14.085 s; scratch is 143,562,958 bytes.
  Exact membership, source preservation, image/caption inventory and cancellation
  all pass. The pytest warning concerns xunit2 property formatting; its metrics
  are present in the XML and it is not a failed test.
- **547 distinct checks** therefore cover this checkpoint. The larger run is
  an exactness/scale qualification, not the controlled before/after comparison;
  complete publication remains costly. It does not establish a universal speedup
  or a sub-250-ms cancellation guarantee.
- Documentation/backlog structure and whitespace checks pass. Metadata checkpoint
  stdout is retained in `checkpoint-final.log`; its knowledge-only result does
  not mean all 172 conservatively selected modules ran. The owned application
  change is five lines in the shared path guard; no layout, schema, app-version,
  native execution, download or distribution change was needed.

Independent review confirms symlink, dangling-link and Windows reparse decisions
still come from non-following metadata. Errors other than missing paths are not
suppressed, and all opened-handle/endpoint checks remain. No new manual check is
useful for this internal result. Collection and normal-app comprehension gates
remain separate. The next dependency-safe C2a measurement is the retained
candidate revalidation's image decoding and caption projection, with an exact
manifest comparison before considering any reuse (Sol/high). Never remove an
apply-time revalidation merely because it is expensive.

## 2026-09-15 training-package cancellation

Continuation after `2b15d350`, under the existing `PERF-01` / C2a package-cost
follow-up. Product fit: stop an unwanted package check sooner through the shared
package and frozen-plan validators. Keep exact image/caption identities, complete
validation, source neutrality, immutable plans and publication/recovery guards.
This uses generated fixtures only and neither launches training nor reads a user
library. The accepted `TRN-04` workflow and outstanding feature reviews stay
separate.

Change-to-check map:

- `core/training_package.py`: poll between manifest read, decode, canonical
  encoding, hash and validation phases; poll every 128 visited nodes in the
  source-neutral walk, including scalars. Pass cancellation into the existing
  candidate validator. The already-current apply branch catches verification
  cancellation and returns its existing `cancelled` result without a write.
- `core/training_plan_drafts.py`: optional keyword-only cancellation checkpoints
  around detached copying, each frozen source and candidate, grouped validations,
  hashing and the final source-neutral walk. Default callers retain complete
  validation and detached ownership. No persisted schema or fingerprint changes.
- Direct package/draft tests and package-effects, duplicate-evidence,
  execution-preparation and package-UI consumers cover the affected boundary.
  The real generated 10k package gate retains exactness, artifact inventory,
  cancellation, corrupted-caption refusal and recovery. It also records the
  second callback and maximum callback gap before cancellation.
- The conservative planner selects 172 modules. This bounded change uses the
  direct/consumer ledger and named scale gate; it does not claim those unrelated
  modules or a full application gate. No layout changes warrant new visuals.
  Prior navigation measurements remain evidence for their unchanged boundary,
  not a fresh whole-source qualification.

Evidence is retained under `.tmp/package-continuation-20260915/`:

- `baseline.json` binds an ordinary 100-pair run and a separate cProfile run.
  Ordinary completion is 9.465 seconds. The trace confirms repeated source
  revalidation remains substantial; this change removes none of its guards and
  makes no package-throughput improvement claim.
- `cancel-before.json` and `cancel-after.json` use the same generated 1,000-pair
  package. Reaching cancellation callback 64 falls from 1.359 to 0.190 seconds;
  the manifest remains byte-identical. The second callback moves from 1.359
  seconds to 0.000485 seconds because it now precedes manifest reading. This
  measures earlier cancellation opportunities, not faster complete validation.
- `consumers.xml`: 68 checks pass in 29.31 seconds.
- Worker-owned package/draft modules: 55 checks pass in 13.34 seconds. These
  include interruption within frozen/candidate validation, unchanged input and
  package bytes, default behavior and tamper rejection. Independent review finds
  no validation, schema, fingerprint or ownership regression.
- `scale.xml`: the real 10,000-pair gate passes in 743.68 seconds. Cancellation
  reaches callback 64 in **2.373 seconds**, with the second poll at 0.001018
  seconds and the largest observed interval before cancellation at **0.849
  seconds**. Exact membership, captions, artifact inventory, source protection,
  corrupted-caption refusal and bounded scratch all pass. The older 14.166-second
  cancellation observation is historical; the controlled same-package comparison
  is the 1k evidence above. Planning/preview/apply take 206.129/91.063/423.381
  seconds in this run; substantial complete-package throughput remains open.
- The source/knowledge/whitespace checkpoint
  `.tmp/test-checkpoints/4a08f60dc5bf/report.json` passes in metadata-only mode,
  with no knowledge changes. It does not represent the planner's 172 modules;
  the separate **124-check** ledger above is this change's application evidence.
  Documentation structure/link validation passes for the four owned documents.

JSON parsing/encoding, deepcopy and individual hash/validation phases still run
to completion before their next poll. This is not a universal sub-250-ms
cancellation guarantee. No private package, native training, hardware performance
or broader `BUG-207` closure is claimed. No new manual package check is useful.
The next independent C2a measurement is candidate source revalidation and
package publication cost attribution (Sol/high), retaining every identity and
recovery check. The user's subsequent concept-first direction takes the next
workflow correction under `UX-01` / `TRN-07`; it is not a passing feature review.

## 2026-09-15 isolate conflict test lifetimes

Continuation after compatibility-allocation commit `42d58df1`, under `BUG-207` /
`PERF-01`. Product fit: make the existing Rules/relationship verification reliable
by ending test-owned Qt lifetimes and restoring application presentation state.
Reuse `qt_test_scope`; application code, user data, selection, authority and
recovery boundaries do not change.

Change-to-check map: opt `tests/test_conflict_rule_workspace_ui.py` and
`tests/test_automation_conflict_projection.py` into the existing per-test scope.
The former leaves dialogs/editors and changes application theme/font; the latter
retains parentless harness widgets and pages through Python callback cycles.
The scope stops child timers, deletes only new QObject roots, and restores
palette/font/style/stylesheet. Native popup children retain their Qt ownership.
No shared-helper or product lifetime workaround is introduced. Application font
registrations remain process-global; that is not an established crash mechanism.

The planner selects the two edited test modules; the directly affected following
relationship UI module and original combined order supply the regression gate.
No application navigation or visual rerun is needed for these test-only edits.
Source, runner and environment fingerprints still match the passing 10k/20k
navigation receipts from the previous section.

Synthetic evidence under `.tmp/qt-teardown-20260915/`:

- `combined-trace.log` reproduces the native access violation in the original
  five-module order. `ownership.jsonl` reaches the large dialog's root-destroyed
  signal but never returns from deferred deletion. This locates the failure in
  child-tree disposal without claiming a particular native child is defective.
- Each preceding module alone followed by the two relationship UI tests passes
  16 checks (`conflict-prefix.xml`, `projection-prefix.xml`). Both preceding
  modules together fail (`both-prefix.log`). Scoping only the conflict-editor
  module still fails (`owned-prefix.log`); both modules scoped pass all 30 checks
  in 7.62 seconds (`both-owned-prefix.xml`). These are controlled isolation
  changes, not unchanged retries to obtain a pass.
- The original five modules, followed by the existing cleanup-helper checks,
  pass **79 checks in 47.24 seconds** (`final-combined.xml`). The original test
  assertions and dialog disposal remain intact. Independent source review found
  no fixture-ordering or mock-lifetime blocker.

This corrects the reproduced combined-order test-isolation failure. It does not
establish a fix for the earlier normal-app native crash or close all `BUG-207`
acceptance. Keep the normal-app comprehension/lifecycle review as the next
consolidated gate; no extra manual check is useful for these test-only changes.
If a distinct native failure recurs, capture its exact order/ownership boundary
before proposing another correction (Sol/high). No package or release is made.

## 2026-09-15 allocate compatibility sources only when present

Continuation after staged-copy commit `65055694`, under `BUG-207` / `PERF-01`.
Product fit: open Rules using the existing canonical relationship inventory with
less allocation pressure. Rule identity, legacy-source disclosure, disabled
history, explicit editing and verified persistence remain unchanged.

Change-to-check map: `core/relationship_workspace.py` no longer creates an empty
compatibility-source set for every typed relationship. The existing match loop
already creates sets on demand; default and scoped display rows still use the
same lookups and exact authority matching. The 20k synthetic regression checks
bounded source-set allocation, sorted multi-source disclosure and canonical
rows without legacy evidence. Direct workspace, conflict projection/editor and
universal-workspace/modifier consumers are the affected checks. The conservative
planner selects 90 modules; this narrower evidence ledger does not claim that
broader suite. No UI rendering, schema, collector-policy or write-path changes.

Evidence under `.tmp/rules-allocation-20260915/`:

- `rules-trace/correlation.json` reproduces a 330.458 ms Rules gap. A 261.76 ms
  worker garbage collection overlaps it, with the captured stack at the eager
  compatibility-set comprehension. Main-thread conflict population takes
  3.09 ms and capability completion 0.27 ms, rejecting those callbacks as the
  explanation for this occurrence. The worker capability check overlaps the
  pause but its active-job label alone never established causation.
- After removing the eager allocation, the uninstrumented
  `qualification/qt_navigation_profile.json` **passes every declared check at
  both 10k and 20k in isolated processes**. Rules preparation gaps are
  95.852/124.645 ms, compared with the retained 398.834 ms failed 20k sample.
  Encyclopedia preparation gaps are 196.443/207.289 ms. Maximum cold gaps across
  all pages are 231.156/234.928 ms; maximum warm callbacks are 96.264/110.125 ms.
  Ownership, queue/card bounds, cancellation, page coverage and exceptions pass.
  These are fresh bounded samples, not a guarantee against every intermittent
  pause or proof that the broader `BUG-207` acceptance is complete.
- `core-focused.xml` passes all 43 relationship, conflict editor and async
  projection checks in 8.84 seconds.
- The initial combined five-module test process aborts with a native access
  violation in `test_relationship_workspace_ui.py::_dispose_dialog`, while
  disposing the large-endpoint search dialog. Its final JUnit receipt is absent;
  that run is incomplete and is not counted as passing. Isolated consumer
  qualification and the exact teardown finding must remain distinct from the
  passing performance report.
- The failed target passes alone (2.65 seconds); its complete UI module passes
  all 17 checks in 33.249 seconds (`relationship-workspace-ui-full.xml`). Source
  review confirms that its teardown already deletes only the QObject root and
  leaves completer popups parent-owned. There is no established lifetime cause
  or reason for a speculative cleanup change. These isolated passes do not
  explain or clear the combined-order native failure.
- `modifier-consumer.xml` passes 14 checks in 6.11 seconds. Together with the
  43 direct and 17 universal-workspace checks, **74 distinct affected tests pass
  in focused groups**. The repeated isolated target is not counted twice.

The consolidated normal-app comprehension review remains open. This optimization
adds no useful new manual check or package/release boundary. The next bounded
`BUG-207` follow-up, if the native failure recurs, is an exact combined-order
reproduction with QObject ownership tracing (Sol/high); no additional unchanged
navigation retry is warranted by the passing qualification.

## 2026-09-15 compact Tags during workspace preparation

Continuation after diagnostic commit `5dc536fa`, under `BUG-207` / `PERF-01`.
Product fit: prepare the existing editable Category Workspace with less transient
memory, reusing its detached-copy storage and authority refreshes. Live knowledge,
saved schema, explicit edits, undo, stale guards and recovery are unchanged.

Change-to-check map:

- `core/tag_order_workspace.py` applies a per-copy preparation callback only to
  the Tag mapping. Category and Pattern copies retain their prior behavior.
- `core/workspace_record_storage.py` can leave `relation_extras` mutable during
  early compaction. This is the only dictionary that the subsequent authority
  passes edit in place; projection lists are replaced. Final existing compaction
  still shares an empty `relation_extras` after those passes finish. Ordinary
  callers retain the original default behavior; nonempty fields stay detached.
- Storage and full-roundtrip projection oracles cover exact payloads, unknown
  provenance, live-record isolation, copy aliases, writable authority fields and
  compaction before the first authority refresh. Existing Category/order/rebase
  and cold Encyclopedia tests cover edits, history, save/recovery, stale state
  and preparation delivery. Independent review found no authority/alias blocker;
  its empty-provenance integration follow-up passes with the real refreshes.
- The planner selects 90 coarse core/knowledge modules. The affected tests below
  form this checkpoint's ledger; unrelated modules and the broader full-suite
  gate are not claimed. No rendering, UI copy, collector policy, saved data or
  persistence procedure changes. Prior seven-page visuals cover the unchanged
  layout; they are not relabeled as a fresh-source visual run.

All new evidence uses synthetic fixtures under
`.tmp/encyclopedia-allocation-20260915/`:

- Before the change, `allocation-trace` records a **233.048 ms worker garbage
  collection inside staged Tag deepcopy** (nested list/dictionary copies).
  That instrumented sample passes at 237.056 ms but does not clear earlier
  failures. It identifies a concrete allocation boundary to improve.
- `copy-allocation.json` compares the same 5,000 synthetic records and verifies
  every resulting payload. Peak traced copy allocation falls from 6,107,208 to
  2,587,320 bytes (**58% lower**). Empty list identities fall from 40,000 to one.
  This measures transient staged copies, not whole-application RAM or a latency
  guarantee. The source records and authority provenance stay separate.
- `storage.xml`: 8 checks pass in 4.00 seconds. `consumers.xml`: 139 checks pass
  in 51.99 seconds. `empty-authority.xml`: one additional integration check passes
  in 0.66 seconds. **148 distinct affected checks pass.**
- The uninstrumented `qualification/qt_navigation_profile.json` contains fresh
  isolated 10k and 20k runs with fixed application sources. **Every 10k check
  passes.** Encyclopedia's preparation gap is 188.881 ms at 10k and 217.312 ms
  at 20k; its warm gaps are 39.183/48.775 ms. Ownership, bounded queues/cards,
  cancellation and exception checks pass at both scales.
- **The aggregate qualification fails:** the 20k Rules preparation gap is
  398.834 ms, with the capability-check job active in the snapshot. That
  snapshot does not establish the cause. Keep this receipt alongside the prior
  passing Rules samples; do not call the wider responsiveness issue resolved
  or retry unchanged inputs simply to obtain a pass.

This is an independently useful memory-reduction checkpoint with exact semantic
verification, not `BUG-207` closure. The next dependency-safe investigation is
phase-correlated Rules/capability completion and collection attribution at 20k
(Sol/high), using the failed receipt above. No new manual check is useful for
this internal change; the consolidated comprehension review remains open.

## 2026-09-15 navigation failure diagnostics

Continuation after scoped Rules commit `316e5430`, under `BUG-207` / `PERF-01`.
Product fit: make large-library responsiveness failures diagnosable using the
existing synthetic navigation harness. Application behavior, knowledge authority,
recovery transactions and collector policy are unchanged.

Change-to-check map: only `tools/Profile-QtNavigation.py` and its direct progress
tests change. An owned single-scale run now records Python failures as failed,
preserves any existing provenance/partial evidence, re-raises the original
exception and restores the caller's exception hook. Qt callback errors retain
their original diagnostics as well as the existing failure-type list. Parsing
and output-ownership rejection remain outside that receipt path; native process
termination is not claimed to be catchable. Verify injected RuntimeError,
SystemExit, KeyboardInterrupt, occupied-output protection and diagnostic
delegation, plus the workflow-evidence consumer. The conservative planner selects
65 tooling modules; unrelated training/tooling suites add no coverage for this
boundary. The separate affected-check ledger is used because the checkpoint
planner cannot express that selection. No application UI suite is invalidated
by this error-reporting change; existing navigation receipts retain their original
runner fingerprint and must not be relabeled as runs of the new runner.

Retained synthetic evidence is under `.tmp/navigation-stability-20260915/`:

- `correlated-trace` reproduces a 326.508 ms Encyclopedia gap in phase 3, before
  the sensitivity loader. Its parser call overlaps a different 182.56 ms gap;
  this rejects sensitivity parsing as the explanation for this occurrence.
- `workspace-trace` adds constructor, copy and garbage-collection spans. It
  records a 203.69 ms worker collection inside the 251.188 ms Encyclopedia gap,
  and a separate 195.50 ms collection during staged-record copying. This
  establishes collection as a contributor, not a complete allocation-level
  cause for every retained failure. Both instrumented runs fail qualification;
  neither replaces the earlier uninstrumented 20k failure. No parser rewrite,
  global collector change or speculative authority optimization was applied.
- `visual-exit-diagnostic/launcher.json` records exit 0 in 47.479 seconds.
  Its `run/report.json` passes seven supported-1080p main pages with zero layout
  findings; separately captured stderr is empty and exit instrumentation records
  normal shutdown. The original incomplete run is not reproduced or explained.
- Direct failure-injection tests pass (7 checks, 0.23 seconds). Independent
  review finds no output-ownership or exception-restoration blocker. The final
  combined run, `profiler-consumers.xml`, passes all 25 direct and evidence-consumer
  checks in 10.33 seconds. The three-document structural audit and whitespace
  check also pass.

The next dependency-safe `BUG-207` investigation is allocation attribution around
Category Workspace preparation, using the retained GC intervals and the existing
detached-record/authority boundary (Sol/high). A narrower optimization needs
exact record-equivalence and cancellation/stale-state evidence before timing
qualification. The ordinary comprehension review remains open. No additional
manual check is useful for the profiler fix, and no package or release is made.

## 2026-09-15 scoped conflict inventory

Continuation after Setup commit `09196ba0`, under `BUG-207` / `PERF-01`.
Product fit: open the diagnostic conflict list with the same exact rules,
disabled history and compatibility authority while avoiding unrelated browse
work. Reuse the canonical registry and relationship workspace; no saved
knowledge, migration, editor or recovery transaction changes.

Change-to-check map:

- `core/knowledge_relationships.py`: an explicit relationship-only consumer
  may omit the unused full Tag-name index. Default query consumers retain it;
  this opt-out does not promise fallback alias lookup. Relationship records and
  fingerprints remain identical.
- `core/relationship_workspace.py`: construct semantic representative indexes
  only for the supplied legacy kinds, retaining every typed ID and the existing
  entailment-to-specificity fallback. Legacy conflict sources also retain the
  scoped-constraint index. Optional `kinds` limits final display rows, after
  authority matching; omitted kinds retain the exhaustive workspace.
- `qt_app/conflict_rule_workspace.py`: its scoped legacy inventory opts out of
  name indexing and requests only scoped-constraint display rows. It still
  consumes the same canonical services and explicit user edit path.
- Focused registry, relationship workspace, conflict editor and async projection
  checks pass: `focused.xml` has 47 passes (9.17 seconds); two added workspace
  equivalence checks pass separately (0.66 seconds). Universal-workspace UI and
  modifier-composition consumers pass 31 checks (39.67 seconds, `consumers.xml`).
  **80 distinct checks pass.** Exact cross-kind IDs, disabled/personal rows,
  compatibility projections, default alias precedence, cancellation, stale
  delivery and unchanged fingerprints are covered. An independent review found
  no equivalence blocker. The conservative planner selects 141 modules; this
  read-only optimization uses the affected checks above, not full-suite claims.

Receipts below are under `.tmp/navigation-stability-20260915/` and use synthetic
data only. The initial `trace` run shows 68 ms total navigation-icon painting
and 15 ms command-icon pixmaps, with no single call above 17 ms. Icon caching
was reviewed but not planned: that evidence does not justify a rendering rework.
The `event-profile` diagnostic exposes the unnecessary full Tag-name index and
all-kind semantic/display projection in the scoped Rules list. Its profiler
overhead makes its elapsed times unsuitable as qualification results.

After omitting only name indexing, `no-name-index` exits with code 1 during
representative tabs and leaves a running/incomplete report, without a traceback.
The diagnostic run with fault handling (`no-name-index-diagnostic`) completes
and retains failed limits; it does not explain or clear the earlier process exit.

After the full scoped-inventory change, `scoped-inventory/qt_navigation_profile.json`
**passes every 10k navigation gate**. Rules first callback/gap are
207.390/149.470 ms; list completion is 249.566 ms with a **142.550 ms** gap;
warm callback/gap are 102.076/51.938 ms. Encyclopedia's preparation gap is
203.459 ms. Application sources stayed fixed during qualification.

The declared larger-scale check, `scoped-inventory-20k/qt_navigation_profile.json`,
passes Rules (223.636/144.033 ms first callback/gap; 245.953 ms list completion
with a **107.292 ms** gap). It **fails** the whole-navigation bound on Tag
Encyclopedia's 310.182 ms gap during sensitivity-review preparation (phase 4).
All warm callbacks/gaps and the ownership, queue/card bounds, cancellation and
uncaught-exception checks pass. Do not count the passing 10k sample as broad
stability or close `BUG-207`; the 20k failure remains open.

Two subsequent bounded diagnostics investigated distinct hypotheses rather
than retrying for qualification. `encyclopedia-trace` measures the sensitivity
proposal loader at 354.230 ms and review-view calculation at 470.602 ms, both
on the worker; main completion/materialization total 123.589 ms. It does not
reproduce the phase-4 pause. `placeholder-trace` then measures all 18 loading
progress callbacks at 0.915 ms combined, maximum 0.544 ms, rejecting the
unbatched-placeholder repaint hypothesis. Both instrumented runs pass, but
neither clears the earlier uninstrumented failure. Large JSON parsing remains
only a candidate: the maximum 220.946 ms `json.loads` call was measured across
the whole scenario, not attributed to the failing phase. Do not make a parser,
worker scheduling or rendering change from that aggregate alone. The next
bounded investigation needs phase-correlated main/worker timings for the
intermittent Encyclopedia gap (Sol/medium), retaining each outcome.

The seven-page visual smoke (`visual-smoke`) exits with code 1 after writing
Dashboard, Ingest and Dataset captures, before completing its report. This is
incomplete evidence, not a pass or proof of an application regression. It is
retained alongside the earlier unexplained profile exit. The existing user
comprehension walkthrough remains open; no package or release was produced.
The affected Rules selection/loading/retry capture completes independently:
`visual-rules/report.json` passes all three supported-1080p states with zero
layout findings. This qualifies those views, not the unfinished seven-page run.
The four-document structural audit and owned whitespace check pass. This
independently useful Rules optimization is verified for the authorized local
milestone commit. No additional manual check is needed for the
exact-output optimization; the existing comprehension review is unchanged.

## 2026-09-15 Setup inventory delivery

Continuation after Rules/shared-status commit `fc1df54f`, under `BUG-207` /
`PERF-01`. Product fit: keep Setup responsive while showing installed component
readiness, reusing its existing dependency service, coordinator and canonical
component manager. Saved configuration, model identity, explicit installation,
export verification and pending-edit authority remain unchanged.

Change-to-check map:

- `qt_app/pages.py`: compute offline component-pack availability in the existing
  inventory worker; consume that result and the populated service on delivery.
  The panel's capability-change signal updates AI readiness once using its own
  current service, avoiding a second inventory and duplicate control refresh.
- `qt_app/dependency_dialog.py`: accept an optional prepared availability Boolean
  during refresh. An explicit later refresh still probes current availability;
  export execution retains its independent existing verification.
- Direct checks cover worker preparation, supplied false results, default
  refresh, same-service delivery and dirty AI draft retention. Existing Setup,
  dependency removal and operation-queue consumers cover neighboring behavior.
- The planner selects 95 setup-ai/shell-ui modules. The changed delivery boundary
  warrants those focused consumers, ten component visual states and the existing
  synthetic 10k navigation gate; no dependency/recovery implementation changed.

The bounded source-only trace is retained at
`.tmp/setup-navigation-20260915/trace/qt_navigation_profile.json`, with
`events.json` and `stacks.json` in its parent directory. Setup construction took
91.780 ms; its warm inventory-delivery callback took **300.340 ms**. Main-thread
samples attribute this to offline component-pack package metadata inspection,
then the zero-argument capability signal creating a new dependency service and
repeating inventory. This supersedes the initial constructor-only hypothesis.

Fresh uninstrumented navigation evidence:
`.tmp/setup-navigation-20260915/navigation/qt_navigation_profile.json`.
Setup cold callback is **262.002 ms** with a **234.126 ms** maximum event-loop
gap; warm callback is **20.005 ms** with a **14.150 ms** gap. Setup passes the
existing cold-gap and warm callback/gap limits, replacing the preceding
321.307 ms warm callback / 315.320 ms gap. Sources stayed fixed during the run.

**The whole-navigation gate still fails:** Tag Encyclopedia records a
259.354 ms preparation gap and Rules & Automation a 317.344 ms preparation
gap. The earlier passing Rules sample remains historical evidence, not stable
qualification across runs. All warm callbacks/gaps pass; no uncaught errors,
duplicate warm jobs, unbounded queues/cards or cancellation regression appears.
Do not repeat unchanged timing runs merely to obtain a pass or close `BUG-207`.
Next dependency-safe work is bounded
tracing of these existing preparation/delivery paths, starting with Rules'
larger failure (Sol/medium; escalate concrete shared-authority ambiguity).

Verification receipts in `.tmp/setup-navigation-20260915/`:

- `consumers.xml`: **188 passed in 99.51 seconds**, covering the complete
  `test_setup_polish`, `test_dependency_removal` and `test_setup_operation_queue`
  modules before the additional signal regression test.
- `tests/test_setup_responsiveness.py`: **16 passed in 4.30 seconds**, including
  the worker/delivery/probe regressions. These add to, not duplicate, the 188.
- The additional real Setup signal-delivery regression in `test_setup_polish`
  passes independently (1.80 seconds): exactly one callback with the prepared
  service, no new service/probe, and the dirty draft retained. **205 distinct
  checks pass** across the combined Setup milestone.
- `visual-components-current/report.json`: **10 supported-1080p states passed**,
  zero layout findings. Primary inspection confirms readable status/action rows.
  The first visual attempt stopped on two outdated section-title expectations;
  `fc1df54f` already contains the current Application & Metadata / AI Models
  labels. Only those fixture expectations changed; layout assertions remain.

This is an independently useful automated Setup correction; broader timing
stability and the existing consolidated comprehension walkthrough remain open.
The user authorized this separate local milestone commit. Four-document
structural validation and the owned whitespace check pass; source-fingerprint
read-back still matches the retained navigation receipt. Reuse the 205-check
ledger instead of replaying the planner's 95-module selection, which cannot
represent this focused evidence with its coarse checkpoint dependency keys.
No package or release was produced.

## 2026-09-15 cold Rules conflict list

Continuation after Dataset commit `2e4ac3e2`, under `BUG-207` / `PERF-01`.
Product fit: keep Rules & Automation available while preparing its diagnostic
conflict list, reusing the shared job coordinator and canonical conflict
workspace. The worker returns immutable display rows with exact relationship
IDs; editing, disabled history, migration recovery and image-fact authority
remain with their existing owners.

Change-to-check map:

- `qt_app/automation_page.py`: defer only conflict-list projection. Knowledge
  identity, loaded bytes, relationship revision and relevant saved-source file
  signatures guard adoption. Reject late owners and retry changed sources once;
  continued changes or read failure expose Retry. A stale queued editor request
  stops for a fresh user choice. Refresh preserves exact selected rule identity,
  search and lifecycle filters. Closing cancels the observer and rejects delivery.
  On first opening, defer worker submission until the page's initial paint has
  returned, so CPU preparation does not compete with first layout/painting.
- `tools/Profile-QtNavigation.py`: include conflict-list readiness when it remains
  pending after initial navigation, retaining both completion time and heartbeat
  gaps. Attribute its active background owner by name.
- `qt_app/conflict_rule_workspace.py`: optional checkpoint between legacy
  inventory calculation and canonical workspace matching. The worker checks
  cancellation and allows a 10 ms scheduling interval there; existing authoring
  callers omit it and retain the same result and behavior. Direct helper/editor
  tests cover the added checkpoint. The planner's shell-ui selection adds no
  new boundary beyond those affected tests.
- Planner preview selected automation and shell-ui (72 modules); the concrete
  boundary warrants focused projection lifecycle, existing Rules/editor/command
  consumers, three affected 1080p states and the same synthetic 10k navigation
  profile. No core authority or recovery algorithm changed.

Focused verification: **113 distinct passes** (14 projection/freshness/cancel/
delivery tests plus 99 existing consumer and profiler checks). The latter receipt
is `.tmp/automation-cold-20260915/consumers-complete.xml`. Two existing Dataset
handoff fixtures expected redundant page creation despite already owning an open
page; their assertions now require reuse and retain the exact destination/scope
checks. These were stale expectations from `2e4ac3e2`, not new application fixes.
After the phase checkpoint, the 13 projection tests and 14 canonical conflict
editor tests pass together (27 total, 5.86 seconds). The focused disabled-history
consumer also passes with an added exact-selection-across-refresh assertion;
these replace overlapping evidence rather than adding duplicate passes.
The final projection file passes 14 checks in 1.11 seconds, adding a real page
paint-order check: hidden pages start no conflict worker, first paint admits one
task, and closing before first paint admits none.

The three-state visual receipt is
`.tmp/automation-cold-20260915/visual-final/report.json`: normal Rules selection,
conflict-list loading and retry, with zero detected layout findings. Primary
inspection verified the retry list is empty and Edit unavailable. An earlier
capture used synchronous test initialization and is superseded, not counted.
User comprehension acceptance for the preceding UI milestone remains open.

Initial navigation receipt: `.tmp/automation-cold-20260915/navigation/qt_navigation_profile.json`.
Rules cold callback is 485.872 ms with a 344.539 ms heartbeat gap (previous
493.301 ms gap); warm handler is 70.336 ms with a later 342.404 ms gap. This
**fails** the 250 ms responsiveness limit. That run also records independent
Tag Encyclopedia (286.484 ms) and Setup (251.048 ms) cold gaps. Dataset remains
below the limit at 197.079 ms. Background ownership alone is not a passing gate.
Targeted tracing (`navigation-trace` and `timing-events.json` in that receipt
directory) attributes 338.733 ms to worker preparation and only 7.238 ms to UI
row delivery. No JSON call exceeded the 5 ms diagnostic threshold during that
preparation. The worker's two existing calculation phases now have the
cooperative checkpoint above; no relationship records or aliases are pruned.
The checkpoint-only receipt (`navigation-checkpoint`) still fails, with a
433.821 ms Rules cold gap. Source-only main-thread sampling in
`navigation-trace-checkpoint` then identifies repeated synchronous repaint
during `_sync_job_activity` / `set_progress_bar`, including nested navigation
icon painting. This corrects the initial worker-only attribution: row delivery
is about 7 ms, but shared status painting contributes while preparation runs.

The additional owned boundary is `qt_app/components.py:set_progress_bar`:
group range/value/format/tooltip setters while updates are suspended, then
restore the owner's prior paint state. Signals, values, unknown-progress text
and cancellation wiring remain intact. The planner selects shell-ui; the
specific regression radius warrants status-footer and Ingest progress tests
(44 passes, `progress.xml`) plus the seven-page smoke and affected activity
visuals. These 44 add to the prior 113, for **157 distinct passing checks**.
The fresh shared-shell smoke passes all seven 1080p pages, and activity-progress
visuals pass nine states (known/unknown progress, concurrent tasks, themes and
editor preparation/error), both with zero detected layout issues. Receipts:
`shell-visual/report.json` and `activity-visual/report.json` under the same
directory. This supplies the previously missing seven-page result without
claiming a cause for the earlier smoke process exit. Alongside the three Rules
states above, this milestone retains **19 affected visual states**.
`navigation-progress` confirms paint batching alone is insufficient: Rules'
first transition still has a 411.780 ms gap, while its subsequent preparation
completion phase is 64.605 ms with a 42.940 ms gap. This motivates separating
first paint from worker admission, rather than treating that report as a pass.
`navigation-first-paint` then records 198.338 ms first feedback and a 149.866 ms
initial gap, followed by 424.708 ms preparation completion with a 266.398 ms
gap. It still fails; the warm Rules gap is 41.465 ms. Source review of the
sampled status path also finds one render per changed job plus a repeated final
render. `qt_app/main_window.py` now updates the whole coordinator snapshot and
renders its completed state once, including clearing the last finished task.
Direct single-owner notifications retain immediate rendering. This extends the
same status ownership tests and existing shell/activity visual gate; it does
not alter admission, execution, progress totals or cancellation authority.
The final status-footer file passes 23 checks (1.56 seconds), including one new
complete-snapshot/empty-state regression; **158 distinct checks** pass across
the combined milestone. Existing visuals retain the same final widget state;
the added first-paint and snapshot scheduling boundaries are checked directly
and in the subsequent real navigation run. The profiler now explicitly gates
warm heartbeat gaps below 250 ms as well as warm callback durations below
200 ms, so delayed warm paints cannot hide behind a short handler duration.

**Final bounded result:**
`.tmp/automation-cold-20260915/navigation-coalesced/qt_navigation_profile.json`.
Rules first feedback is 217.724 ms (initial heartbeat gap 155.921 ms); subsequent
conflict-list completion is 446.433 ms with a maximum gap of **242.504 ms**,
below the 250 ms limit and replacing the preceding milestone's 493.301 ms cold
gap. Warm Rules navigation is **87.558 ms**, with a **50.777 ms** heartbeat gap.
This qualifies the measured Rules opening, not faster total cold completion:
the foreground shell becomes available while the list finishes separately.
All prepared pages have named owners and pass the cold responsiveness bound;
no uncaught exceptions, duplicate warm jobs, queue/card growth or cancellation
regression was observed. Application sources stayed fixed during the run.

**The whole-navigation gate remains failed on Setup:** cold callback 282.275 ms
with a 255.780 ms gap; warm callback 321.307 ms with a 315.320 ms gap. Tag
Encyclopedia passes in this final sample, while its earlier threshold failures
remain recorded above. Next dependency-safe work is the existing `BUG-207` /
`PERF-01` Setup navigation boundary (Sol/medium for bounded tracing/correction;
escalate any authority or shared-lifecycle ambiguity). Do not infer a Setup
cause from the Rules trace or close the parent performance/normal-app gates.

Repository boundary: Dataset milestone is committed as `2e4ac3e2`; this Rules
and shared-status continuation is authorized for a separate local milestone commit.
All current dirty paths belong to this continuation. Source-fingerprint read-back
matches the final navigation receipt, and the five-document structural audit and
whitespace check pass. The checkpoint planner's broad shell selection cannot
represent the retained focused evidence without replaying unrelated modules;
retain the explicit 158-check ledger above rather than claim a new full checkpoint.
No version bump, package,
push or release was performed. The previous UI comprehension walkthrough
remains the consolidated manual review; these automated performance checks
do not supply that acceptance.

## 2026-09-15 cold Dataset background preparation

Continuation after `c84ea5da`, under `BUG-207` / `PERF-01`. Product fit:
opening Dataset keeps visible navigation responsive by reusing the shared
loading placeholder and job coordinator. The page retains its own Character,
Category and workflow services, existing recovery locks and readiness-cache
authority; no image scan, knowledge promotion or model execution is added.

Change-to-check map:

- `qt_app/dataset_page.py`: load page-owned services and calculate the initial
  readiness context in a worker, then consume the prepared context once.
  Knowledge identity/loaded bytes/relationship revision, merge-rule inputs,
  ignored-text policy and relevant saved-source signatures guard adoption.
  A changing input rebuilds once, then holds for retry if still changing.
  Existing Character initialization/recovery may create files; it is retained
  and never bypassed by treating an old context as current.
- `core/image_workflow_state.py`: an optional checkpoint between shared-context
  calculation stages lets the Dataset worker check cancellation and yield the
  interpreter. Existing callers and fingerprint bytes are unchanged. Moving
  CPU work to a thread alone did not keep Qt heartbeats responsive: a wall-clock
  diagnostic measured 657 ms in the worker and 120 ms in UI materialization,
  with a 370 ms heartbeat gap. Thread IDs confirmed that preparation ran on the
  worker and widgets remained on the main thread. The new checkpoints address
  that remaining contention without changing readiness authority.
  The first phase-level checkpoints still measured a 371 ms Dataset gap.
  Direct aggregate timing then isolated 161 ms JSON parsing plus 139 ms JSON
  serialization inside one 339 ms knowledge-digest call. The final correction
  also yields between those two operations, preserving the exact digest bytes.
  Actual Qt-session tracing then measured 180 ms parsing and 175 ms encoding
  on the worker, but the 1 ms yield did not reliably dispatch the 10 ms Qt
  heartbeat between them. The final worker checkpoint allows a 10 ms scheduling
  interval; this trades a small bounded first-open latency for UI responsiveness.
- `qt_app/main_window.py`: Dataset loading progress, cancellation, stale and
  late delivery rejection, and cold command handoffs. The normal direct
  constructor remains available to existing callers.
- Focused preparation/first-binding and main-window lifecycle tests, existing
  Dataset restart/source/cache-scope checks, followed by the same isolated
  10k navigation gate. The runner now explicitly measures Dataset's background
  preparation through UI completion, as it already does for Review and
  Knowledge, retaining input-to-usable-result latency and event-loop gaps.
- The planner selected 215 modules for these two broad UI files. Unchanged
  workflows retain the preceding milestone's evidence; this bounded change
  does not rerun unrelated application or training suites.

Focused checks: 128 distinct passes across preparation (19), window lifecycle
and queued commands (10), Dataset restart/source/cache scopes (50), existing
command consumers (47), and profiler progress (2). Results compose fresh and
unchanged evidence; repeated modules do not add to the count. Receipts are under
`.tmp/dataset-cold-20260915/`: `focused.xml` retains 50 unaffected Dataset passes;
`checkpoints.xml` replaces preparation/source/cache evidence with 35 passes,
and `preparation-final.xml` verifies the final 19 preparation checks including
the parse/serialization boundary (`preparation-scheduling.xml` repeats those
19 checks after the scheduling-interval correction);
`consumers.xml` retains 46 passes and `source-handoff-final.xml` replaces its
single intermediate-source assertion failure (two tests, one overlapping).
Window worker command: `.venv/Scripts/python.exe -m pytest
tests/test_dataset_page_preparation_window.py -q` (10 passed in 1.01 s).
Independent review found no remaining authority/recovery defect.

The first navigation attempt was rejected by the runner because application
source changed during execution. `navigation-final/qt_navigation_profile.json`
is a valid pre-checkpoint result: Dataset feedback 8 ms / usable completion
818 ms / maximum gap 391 ms, so that revision still failed. It also reproduced
a separate Rules & Automation cold gap of 441 ms and one warm sample of
397 ms. Diagnostic cProfile attributes the cold Rules cost to synchronous
`conflict_workspace_entries` in `AutomationPage.refresh` (762 ms profiled),
mainly legacy relationship and conflict-workspace projection. The second
wall-clock diagnostic's warm maximum was 78 ms, so the slower warm sample is
not assigned a new cause. These diagnostics are not passing timing gates.
The Rules cold finding extends the existing systematic `BUG-207` / `PERF-01`
scope and remains a follow-up; no Rules behavior was changed in this milestone.

Final timing receipt: `navigation-scheduling/qt_navigation_profile.json`.
**Dataset's affected gate passes:** first feedback 6.261 ms, background-to-usable
completion 860.600 ms, maximum cold heartbeat gap 204.552 ms (limit 250 ms),
and warm navigation 74.916 ms (limit 200 ms). This replaces the 688.178 ms
pre-handoff cold gap without claiming a faster total first-open completion.
All prepared pages have named owners and responsive shells; no uncaught
exceptions, extra warm-navigation jobs, unbounded cards/queues or cancellation
regression were observed.

**The whole-navigation report remains failed**, because the independent Rules
& Automation cold gap is 493.301 ms. Its warm handler is 74.722 ms, but a later
349.704 ms heartbeat gap remains unassigned; do not equate the passing handler
duration with a fully qualified Rules interaction. The next dependency-safe
implementation is the same `BUG-207` / `PERF-01` Rules cold projection boundary
identified above (Sol/medium for the bounded fix, with escalation for authority
design ambiguity). No full performance closure, release or user-comprehension
acceptance is implied by Dataset's passing result.

Affected visuals pass: `dataset-visual/report.json` contains 13 supported-1080p
and narrow Dataset/consumer states with zero detected layout findings. Primary
inspection covered Browse and Focused review. The broader seven-page smoke
ended with exit 1 after Dashboard, Ingest and Dataset captures; its
`visual/report.json` remains `running`, with no completed result or captured
exception. Do not count that broad attempt as passed or assign its cause to
this change without further evidence. It remains a qualification limitation.
The targeted Dataset layout check completes the affected visual boundary.

The earlier consolidated clarity/comprehension review remains open in
`WORKFLOW_CLARITY_VERIFICATION.md`; this internal responsiveness correction
requires no additional manual checklist. The user authorized the scoped local
Dataset milestone commit after reviewing this handoff. No unrelated
dirty paths were present, and no version bump, package, push or release was made.

## 2026-09-15 Review dependency reuse and cold Dataset follow-up

Current coordinated continuation of `BUG-207` / `PERF-01`, starting at
`6de5df97`. Product fit: shorten repeated Review refresh and first Dataset
opening through the existing question cache, workflow service and coordinator,
preserving Image Knowledge, explicit decisions, source validation and recovery.

Change-to-check map:

- `core/image_questions.py`: resolve each unregistered image identity once,
  share that identity with fingerprinting, and retain complete dependency IDs
  beside the existing cached questions. Rebuildable cache version 5 binds the
  dependency payload and questions to their source/knowledge fingerprint and
  digest. Missing, malformed, incomplete, altered or old entries rebuild;
  authority changes during a fresh calculation hold that image. Queue reload,
  resolved/ignored decisions and missing-queue repair retain their existing
  transactional authority. No image, sidecar, TXT or Metadata write is added.
- `tests/test_derived_refresh.py`, existing Review outcome tests and
  `tools/Profile-LargeLibrary.py`: fresh-versus-cached dependency equivalence,
  exact changed-image work, corruption, source/rule/knowledge changes, restart,
  cancellation, queue repair and unchanged source/cache bytes. The scale gate
  now counts dependency calculations separately from Review phase image counts.
- Cold Dataset binding: the existing isolated 10k navigation runner reproduced
  a 715.045 ms event-loop gap (250 ms gate), with a 735.819 ms Dataset callback.
  Warm handlers pass, at a 54.082 ms maximum. Worker cProfile attribution finds
  duplicate readiness-context construction and synchronous Character loading;
  this is not an image scan. The duplicate binding computation is the first
  bounded correction. The integrated follow-up removes the second context
  calculation and passes 34 restart and 16 source/cache-scope checks. Its
  non-profiled navigation gate still fails at a 688.178 ms maximum cold gap;
  warm handlers pass at 58.314 ms. Do not claim the 250 ms gate is solved.

Fresh receipts are under `.tmp/c2a-completion-20260915/`. The 1k initial run
used main-thread cProfile; separate worker profiling attributed 0.571 seconds
to repeated identity resolution and 0.367 seconds to dependency calculation
in its warm Review phase. These are diagnostic samples, not independent
additive totals or a hardware performance guarantee.

| Synthetic case | 1k initial sample | 1k after | 10k after |
| --- | ---: | ---: | ---: |
| Prime review/dependency state | 2.893 s | 1.415 s | 13.024 s |
| Warm broad no-op | 1.673 s | 0.489 s | 4.524 s |
| Broad check after one authority change | 1.716 s | 0.530 s | 4.879 s |

Both new scale gates pass: zero warm dependency calculations, exactly one
after one changed authority row, zero warm source/cache/Review writes, exact
one-row derived publication and one coalesced job for 100 identical events.
The earlier same-fixture 10k warm sample was 11.182 seconds; retain its dated
source and instrumentation separately. Full review-queue reconciliation,
source fingerprint reads and durable dependency transactions still execute.

Verification so far: 86 refresh/diagnostic/outcome checks, four existing
question-behavior checks, the scale-runner regression and both synthetic scale
receipts pass. The ten new dependency/identity checks are included in the 86,
not additional unique coverage. The planner's 185-module conservative mapping
was narrowed to these affected services and their direct consumers; no full
application test-suite result is claimed.

The independent package audit confirms that request-local caption reuse and
phase instrumentation already exist. Retain the 2026-09-13 695.60-second/1.516-GB
ordinary 10k package measurement and its separate exactness/cancellation and
Setup/native receipts below. Those values are prior evidence, not a new
current-HEAD benchmark. Repeating native training solely to refine timing is
not justified. Stage/published verification and source revalidation remain
necessary authority boundaries, not removable duplicate work by default.

`BUG-207` remains open. Cold opening, full process startup, further
per-service/GUI tracing and remaining package/setup throughput are not closed
by Review reuse. Pending product, provider, hardware and release reviews stay
separate; a commit alone cannot close them.

The user's subsequent attempted workflow review found that actions and
selections were hard to understand. The coordinated priority now moves to the
`UI-06` clarity proposal and affected `UX-01` presentation before repeating
feature acceptance tests. After the bounded clarity pass, the user authorized
the verified local milestone commit and continuation. Cold Dataset opening is
the next reproducible follow-up; no full-performance closure, private-data
inspection or live-model authorization is inferred.

## 2026-09-15 refresh diagnostics and connection reuse

The next C2a slice continues `BUG-207`/`PERF-01` after model integration commit
`c3d6b29e`. Accepted C1 behavior remains accepted; this is an independently useful
internal refresh measurement/correction, not whole-application performance closure.

Product fit: make repeated image-result refresh explainable and cheaper through
the existing coordinator and disposable Dataset index, preserving exact Image
Knowledge, source signatures, cancellation, checkpoint durability and recovery.

Change-to-check map:

- `core/derived_refresh.py` and `core/refresh_diagnostics.py`: bounded correlation
  from event/request through coalescing, scope selection, queue wait and phase
  work. Synthetic exact/generic/dependency events, warm reuse, failure, Cancel and
  visible-work deferral verify association and content exclusion.
- `core/dataset_index.py`: an optional caller-owned connection for exact rule
  reads removes one connection setup per trusted row. The SELECT, file signatures,
  rules/payload digests and decoder are unchanged. Verify valid, stale and
  tampered records; retain existing per-library failures and committed batches.
- `tools/Profile-LargeLibrary.py`: retain the real synthetic AUT-04 no-op,
  one-authority-change and 100-event coalescing invariants. Add per-phase receipts
  and measured index connections; rule lookups must open zero new connections.
  Dependency coverage still deliberately uses durable 64-image transactions.
- `tools/test_evidence.py`, `BUG-230`: source fingerprints must not walk working
  defaults. Use exact public allowlist entries, refuse private promotion files
  before lookup, and fingerprint the versioned model catalog. Synthetic guards
  reject attempts to enumerate/stat/open private or unlisted defaults.

Diagnostics are in memory: at most 32 exposed jobs, 32 distinct request groups
and eight scope samples per trace, with explicit overflow counts. Existing job
history retains its own bounded limit. Only fixed action/change/reason codes,
generated UUIDs, counts and durations are returned. Free-form causes, errors,
names, paths, Tags, prompts and payloads never enter these receipts. Exporting a
real user's diagnostics is not authorized by this development task.

The trace counts attempted phase work separately from committed derived cache
rows. `derivation_reused` does not imply that review/dependency/workflow phases
were skipped. Unmeasured Metadata reads/writes, source-stat probes, compatibility
work within other services and GUI-thread delays are absent, not reported as
zero. Queue timing begins at the coordinator request; earlier event-handler work
is outside that interval. These receipts do not claim end-to-end startup timing.

### Measured result and verification

| Synthetic journey | 1,000 images before | 1,000 images after | 10,000 images after |
| --- | ---: | ---: | ---: |
| Prime review/dependency state | 2.158 s | 1.627 s | 16.860 s |
| Warm broad no-op | 1.622 s | 1.152 s | 11.182 s |
| Broad check after one authority-row change | 1.723 s | 1.161 s | 13.767 s |
| 100 duplicate exact events | 0.098 s | 0.087 s | 0.284 s |

These are single local samples, not universal speed claims. Both final scales
pass the existing source-preservation, zero-no-op-write, exactly-one-changed-row
and one-job-for-100-events gates. Warm rule reads open zero additional
connections. Total index connections are 19 at 1k and 160 at 10k: the remaining
count includes one connection per deliberate 64-image dependency transaction.
The 10k warm trace measures cache-read calls at 1.666 s, review at 8.005 s,
dependency maintenance at 0.418 s and workflow-proof validation at 0.094 s.
Review is the next evidenced investigation target; a derivation receipt alone
does not authorize skipping it.

Receipts are under `.tmp/requested-chunks-20260915/`:

- `c2a-baseline-1000.json`, `c2a-final-1000-02.json` and
  `c2a-final-10000.json` retain timing, counts and source identities.
- `c2a-initial.xml`: 129 affected refresh/authority/helper tests passed.
  `c2a-final-lifecycle.xml`: nine affected cancel/coalescing/hold cases passed.
- `c2a-consumers.xml`: 75 index/restart/scoped-cache/foreground-reader checks passed.
- `c2a-evidence-tools.xml`: 36 tooling/evidence checks passed; the later exact
  public-default path refinements pass five source-fingerprint cases in
  `c2a-source-boundary.xml`. The corrected profiler gate passes its focused case
  in `c2a-profiler-final.xml`.
- `c2a-diagnostics-final.xml`: all 15 helper/integration cases passed. This includes
  two new malformed list/dict dependency-kind cases: the diagnostic reason path
  initially raised instead of retaining conservative scope; normalizing it with
  the existing string convention fixes that narrow branch. The correction is
  outside the profiler's direct requests/image-event paths, so the two completed
  scale receipts remain valid affected-boundary evidence without a whole replay.
- Final prepared allowlist fixture 06 verifies 1,497 source files and 1,499
  inventoried non-self files with zero scan findings. It is not a distribution or
  private source-completeness qualification. Source modules and new tests are
  explicitly routed; the suite inventory covers 394 modules, not a full test run.

The knowledge-only checkpoint `.tmp/test-checkpoints/7a176a93c977/report.json`
records four passing checks but an overall **stale** result: another owner's
`qt_visual_test.py` changed during that shared-checkout snapshot. The owned C2a
inputs did not change during it. Retain the explicit focused ledger above;
do not represent this as a passing full checkpoint or retest unrelated UI work.

A 10,000-image baseline was rejected by the source-change guard during
implementation; it is not valid comparative evidence. The initial new scale
assertion incorrectly treated all index connections as rule-lookup connections;
a 100-image probe exposed legitimate dependency-batch connections. The corrected
gate measures rule-lookup connections directly and retains every original
correctness/write/deduplication assertion.

Remaining C2a work includes complete startup and first-use page timings, earlier
handler work, per-service source/read counts, GUI blocked intervals and the
separate retained training-package/setup cost investigation. No whole-store
migration, model execution, user-library scan or new package is part of this slice.
No new manual check is useful for this internal connection/diagnostic slice.
Previously recorded workflow, real-provider, hardware and release gates stay open.
The next dependency-safe C2a outcome is measured review-phase reuse, with
Astra/High for the proof/authority analysis and a bounded worker only if useful.

## 2026-09-13 systematic scan diagnosis proposal

The user initially reported that recent merge/organization/search fixes help,
but several actions still trigger long scans. The existing C1 acceptance of
layout, Summary, reorganization/Undo, progress/Cancel, source creation, Tag
persistence, editor recovery and two unchanged restarts remains valid for those
specific checks. On 2026-09-13 the consolidated normal-app review found the
application much more acceptable and no workflow felt broken. That qualitative
acceptance does not close BUG-207's recurring-scan optimization work, establish
a measured startup budget, or identify the older native Qt6Gui mechanism. The
requested private alpha remains pending this review; AI runtime reuse addresses
model loading, not derived-result scan amplification.

Product fit: make image correction, organization and preparation predictably
incremental through the existing job coordinator, disposable Dataset index,
dependency coverage and verified authority owners. Preserve exact Image
Knowledge, stale guards, external-change detection, cancellation and recovery.
The user subsequently authorized targeted implementation and visible real-app
diagnosis, with no full-library inspection scan. This is the active bounded
PERF-01/BUG-207 milestone; a whole-store migration remains unjustified.

The reported triggers are startup, Ingest preparation filters, Dataset sections
and filters, and Review Center Apply. Separate native accessibility faults in
Image Data and Encyclopedia were reproduced and corrected under BUG-223; the
2026-09-13 normal-app gate accepts both surfaces without the reported crash.
Cancelling the automatic startup check exposed empty Dataset galleries despite
saved checking counts; the browse-only cancellation correction has focused
synthetic evidence and accepted normal-app use. Minor slowdowns remain a
`PERF-01`/BUG-207 optimization concern rather than a claim that every startup
or first-use journey is now measured fast.

### Current source findings

- `DerivedRefreshCoordinator._knowledge_changed` accepts narrow invalidation
  only with complete supported dependency metadata and Tag IDs. An incomplete
  or generic event selects all images. That conservative fallback is necessary
  when impact is unknown, but it must identify the exact missing contract and
  initiating action rather than collapsing every case into the same message.
- Before correction, a grouped derived refresh called `DatasetIndex.records_by_path()` even for a
  small selected set. A missing snapshot makes `all_records()` select and decode
  all image rows. This is a confirmed scope-to-read amplification path; its
  contribution to the user's elapsed time still needs measurement.
  A count-only synthetic probe confirms 1,000/10,000 rows materialized and
  3,000/30,000 JSON decodes on that bulk cache-miss path. The existing one-image
  `cached_record()` lookup materializes one row and performs three decodes at
  both sizes. This isolates API complexity, not end-to-end scan duration.
  The candidate now uses `records_for_paths(previous_needed, connection)`:
  two requested rows require six JSON decodes at either scale, without creating
  the full snapshot. Ten index checks and six focused refresh, cancellation
  and commit-failure checks pass; whole-workflow timing remains unqualified.
  A final refinement fetches previous rows only when they are needed for
  aggregate replacement. Trusted derivations and manager-held validated rows
  require no previous-row decoding. All 52 derived-refresh regressions pass.
- Ingest filter discovery previously cancelled an active status scan and
  repeated its covered paths. It now joins that work and adopts stable results
  before checking newly requested missing paths. Explicit Cancel clears queued
  discovery. This is guarded by a synthetic held-worker test that checks each
  image is assessed once, rather than a fragile timing-only assertion.
- Cancelling after completed inventory validation previously erased the
  browse-only proof level. The candidate retains `validated_cancelled`, permits
  only already verified readable paths, and keeps every write held until Resume.
  Dataset projects known results and labels unchecked results as paused; Cancel
  launches no classification or derived followup. Unvalidated cancelled files
  remain unreadable. The new state is ephemeral, not a persisted schema change.
- Review group/related Apply and cleanup-rule disable previously performed the
  verified transaction on the GUI thread. Their existing service now runs in
  a worker, with busy state before execution, duplicate-click protection and
  adoption on GUI completion. Recovery and stale-write checks remain owned by
  the existing service.
  Alias impact checks now build their read-only preview in a cancellable worker
  from a worker-local vocabulary snapshot, then show the existing confirmation
  on the GUI thread. No write runs before that confirmation.
- Dataset now retains up to eight exact filter results. The lookup runs inside
  the worker because its durable source token may access SQLite; it does not
  add a potentially blocking source check to the GUI. A hit avoids both the
  readiness-map copy and catalog traversal. Source/memory tokens, readiness
  owner/revision, page source generation and filter specification form the key;
  selected scopes bypass reuse. Synthetic A-to-B-to-A filtering over 10k rows
  proves two traversals and copies rather than three, with external-change,
  revision, cancellation and eviction regressions. First-use classification
  and normal-app timings still require their own evidence.
- Federated readable-path discovery creates whole-scope lists; refresh then
  creates additional sets/lists and resolves a manager for each path. Reuse a
  grouped immutable scope snapshot rather than rediscovering library ownership.
- A reusable workflow row can still need semantic-proof validation, including
  outcome and caption projection work. Distinguish a direct cache hit, an
  expensive compatibility check and a recomputation in performance accounting.
- More concretely, a derived-refresh row counted as `reused` still participates
  in review-queue work, dependency maintenance and workflow-proof reads. The
  existing counter proves reuse of one phase, not a cheap end-to-end cache hit.
  Give those downstream phases their own validated input revisions and skip a
  phase only when its independent proof is current.
- Some page consumers amplify an otherwise narrow change through authority
  reloads, cancellation/restart of active status scans, repeated context
  fingerprints and broad card updates. Verified save services should return a
  prepared delta/authority snapshot; consumers should adopt it and extend an
  active checkpoint with exact new invalidations. Preserve full reload for
  external/unverified changes and recovery.
- Shared scheduler counters and aggregate cache-miss reasons already exist.
  They do not yet give one durable, content-free causal chain from user action
  through invalidation, scope expansion, queued work and actual reads/writes.

### Proposed implementation sequence

1. **Explain one complete action.** Extend existing job/refresh diagnostics with
   a correlation token, action code, semantic change class, requested scope
   count, final scope count and an explicit expansion reason code. Record queue
   wait, phase duration, direct hits, compatibility checks, recomputed rows,
   rows decoded, source-stat probes, Metadata reads, writes, checkpoint commits
   and GUI-thread blocked intervals. Keep bounded history and a visible
   explanation for a long refresh. Report images separately from phase work
   units. Use synthetic traces first; inspection of any real private data or
   diagnostics retains its separate narrow authorization boundary.

2. **Make narrow work narrow throughout.** Add bounded requested-path record
   reads to the existing SQLite index and reuse grouped scope snapshots. Carry
   a typed change description from verified save through every consumer:
   presentation-only, image evidence, Tag identity/policy, relationships, rules
   and genuinely global algorithm changes. Extend existing reverse dependency
   and missing-coverage handling; no new parallel cache authority. Unknown
   coverage repairs only its affected subset and retains its progress. Preserve
   explicit full-scope fallback for genuinely global effects or failed proof.
   Compile shared semantic context once per authority revision and retain
   per-phase receipts, so reuse in the derivation phase does not secretly repeat
   review, dependency or caption work. Do not equate “trusted derivation” with
   “all phases current”; that distinction requires direct correctness tests.

3. **Prove complete journeys and prevent recurrence.** Reproduce each reported
   trigger with synthetic 1,000/10,000/50,000-image libraries and existing large
   vocabulary fixtures. Exercise cold/warm opening, one-image and one-Tag edits,
   merges, categories, rules, cancellation, restart and external file changes.
   Gate operation counts as well as wall time: a selected edit must not decode
   unrelated full-library rows, unchanged restart must not repeat completed
   semantic/Metadata work, and a burst of changes must coalesce without losing
   scope. Compare outputs with a clean full recomputation as an oracle. Retain
   existing 250 ms foreground limits, stale-result rejection, recovery and
   checkpoint durability. End with one consolidated normal-app review of the
   exact formerly slow actions.

### Data architecture decision

Targeted architectural enforcement is justified; replacing all JSON/SQLite
storage is not yet justified. Dataset already has rebuildable SQLite indexes,
requested-row APIs, per-image revisions and bounded durable checkpoints. The
first correction should use those facilities consistently, separate semantic
change from presentation/administrative change, and make scope expansion
auditable. Shared immutable authority snapshots should retain their current
verified writer and recovery boundary.

Measure full System Knowledge reload/serialization separately. Only if action
traces show that repeated whole-authority JSON parsing or verified saving remains
a dominant cost after eliminating duplicate work should a separate design
review consider a transactional journal or indexed authoritative store. Such a
change needs explicit authority/format decisions, forward-compatible import and
export, migration, rollback, external-writer and recovery qualification; it is
not part of the proposed first milestone.

## Completion result

The bounded audit completed on 2026-08-29. The original findings below are
retained as the baseline and regression rationale, not as a competing planning
backlog. The completed correction established these durable boundaries:

- `BackgroundJobManager` keeps queued requests as bounded data, starts worker
  threads only after admission, applies foreground priority and exclusivity,
  prunes completed history, exposes bounded diagnostic counters, and cancels
  queued or orphaned work without late publication. Static architecture tests
  inventory the audited Qt-pool adapters and reject new raw worker/executor use
  or direct file/decode work in top-level navigation handlers.
- Review, Ingest, Dataset, Rules & Automation, Tag Encyclopedia, and Setup now
  defer hidden, dependency, relationship, conflict, or catalog-wide work until
  the relevant surface is visible. Tag Encyclopedia prepares immutable non-Qt
  state through the shared coordinator, reuses matching relationship stores and
  identity/index fingerprints, and incrementally materializes its Qt-only view.
- Dataset refresh obtains cached rows once, writes changed rows in batches, and
  publishes one aggregate detail rebuild. Galleries create only the visible
  page incrementally; the representative 10,000-image gate materialized 96
  cards. Repeated Image Knowledge export synchronizes identity before
  projection and avoids unchanged second writes.
- Duplicate comparison has separate 4,000,000 candidate and 20,000,000 visual
  probe budgets, cooperative cancellation every 256 probes, bounded rejected
  evidence, and explicit density truncation reasons. Its final 10,000-image
  ordinary, unchanged, single-change, dense-exact, same-band, cancellation,
  time, and memory gate passed.

The final schema-2 navigation report at
`logs/perf01-navigation-final7-cancel-key-20260829/qt_navigation_profile.json`
passed at 10,000 and 20,000 synthetic records. The maximum warm handler was
30.723 ms and the maximum cold event-loop gap was 235.320 ms. The longest cold
transition, 9.236 seconds of Tag Encyclopedia preparation, ran behind truthful
named progress while the shell remained responsive. Every top-level page and
representative inner tab was covered; warm navigation did not resubmit work;
queues, threads, history, and gallery cards stayed bounded; contention
cancellation stayed below 250 ms; and no Python or Qt exception escaped.

The final large-library report at
`logs/perf01-large-library-final4-cancel-key-20260829.json` passed with 10,000 images,
20,000 Tags, and 10,000 review tasks. Unchanged authority initialization took
0.069 seconds with zero writes, one changed authority row rebuilt exactly one
row, unchanged typed and IMGK-05 projections made zero writes, the incremental
IMGK-05 pass changed exactly 100 expected rows, and all four representative
caption strategies produced distinct valid output. The full supported-1080p
visual gate at `logs/perf01-qt-visual-final4-cancel-key-20260829/` passed all 179 views with
zero layout, missing-view, or unexpected-view issues.

The final monolithic repository run completed 2,690 passing tests and one
expected skip. One documentation-placement check correctly caught `BUG-155`'s
premature Resolved status before an authorized checkpoint; the reporter then
confirmed the live application was materially improved and authorized the
verified local milestone commit on 2026-08-30. `BUG-155` and the included
bounded-duplicate `BUG-161` correction are resolved in that checkpoint. The
other failure was the already observed suite-contention sample for
the unmodified 0.2-second Ingest attention-index ceiling; the operation-count
guard proved that no unrelated image state was read and the exact test passed
on its immediate fresh-process retry. This is an environment-invalid timing
sample under the policy below, not a functional or complexity failure and not a
reason to weaken the focused interaction budget.

### 2026-09-08 completed move refresh

`BUG-207` / `PERF-01` maintenance: a completed Ingest library/folder move
publishes its recorded source and destination paths. The shell checks only
affected included libraries; the worker retains unrelated cached rows and
counts and limits initialization/read work to the affected readable families.
An exact move event never expands to repair unrelated dependency coverage.
Ordinary library checks retain conservative recovery, and a scoped pass never
sets a whole-library initialization marker. Folder inventory remains necessary
for current membership/storage state; this is not a constant-time filesystem
claim. One terminal Dataset reset replaces the intermediate-plus-terminal
pair. Previously queued work is not discarded or represented as caused by
the move. Verified transfer, journal, consent and Undo services are unchanged.

Synthetic coverage verifies exact event and profile/path scope, retained
unrelated rows/counts, 10,000 cached rows without image reads, no unrelated
initialization or automatic AI, and ordinary evidence/recovery behavior.
The normal-app move review remains pending under the existing bug owner.

### 2026-09-03 action-path maintenance audit

A renewed section-by-section audit followed reports of sluggish buttons and
apply actions. Navigation itself remained healthy; the privacy-safe final
10,000/20,000-record profile at
`logs/perf-regression-audit-20260903-final/qt_navigation_profile.json` passes
with a 30.275 ms maximum warm handler and 187.450 ms maximum cold event-loop
gap. Its 9.011-second longest cold preparation remains backgrounded behind a
named responsive shell. No Local Only content was inspected.

The audit instead isolated action-path I/O and repeated projections. Dataset
batch apply/Undo, Ingest inspection/review marking, Review single-Tag saves,
Character autosave, and Problems recovery now perform file or service work off
the interface thread with immediate status, stale-result protection, recovery,
and safe close behavior. Review queue/family projections, Category Workspace,
Tag Palette, and embedded gallery paging now reuse generation-keyed indexes or
append only the new bounded delta. Synthetic regressions exercise held 150–300
ms storage and 20,000 Tags/tasks while enforcing 50–200 ms initiating-handler
budgets.

A same-day `BUG-013` recurrence showed Dataset Quick Review counting one stale
cached Metadata description that disappeared when its editor opened. Dataset
now loads the current source report with selected-image inspection in the
background, filters the saved cache through the shared source-freshness rule,
rejects superseded selection results, and reuses the accepted report at editor
handoff. This both aligns the count with the editor and removes the former
synchronous Metadata reread from **Open Quick Review**. The repository-planned
802-test Dataset/Ingest, review-safety, and shell/UI gate passes.

The first monolithic run completed 2,888 passes and exposed three deterministic
integration expectations: one Knowledge test predated intentional typeahead
debouncing, the page-level Qt adapter inventory rejected the added starts, and
the Problems regression lacked suite ownership. The corrections route the new
jobs through one shared delivery helper without growing the audited page-level
adapter baseline, wait for deliberate debounce, and assign the recovery tests
to `storage-recovery`; their combined exact rerun passes. The final clean
monolithic rerun passes all 2,891 tests in one process. The complete focused
cross-application gate passes 242 tests, and the inspected seven-page
supported-1080p smoke pass reports zero layout issues.

Three lower-priority complexity watchpoints were not measured above the defect
threshold: broad Rules & Automation post-action rebuilds, Tag Encyclopedia
per-selection relationship/character scans, and Review alias preflight's
complete Dataset materialization. They are not open bugs on static evidence
alone. A future report or profile should measure timing and operation counts,
then enrich the audit with a focused bug only if it reproduces; the same
generation, background-work, and action-budget contract applies.

## 2026-09-07 restart-scan audit

`BUG-207` / `PERF-01` / `PERF-03` own the newer workflow-cache maintenance
following the supplied repeated Dataset scan report. This audit used source
and synthetic fixtures only. The exact unchanged live-library cache miss was
not reproduced; fresh page/index instances restore unchanged statuses. The
report must not be presented as a proven missing-cache or deadlock cause.

The 2026-09-08 user restart check failed: opening Dataset reclassified all
9,630 images. A new synthetic cross-page sequence reproduces a concrete
collision missed by the initial isolated-page tests: Ingest adds automatic
preparation policy to its context, but both pages replaced the sole row keyed
by image path. Persist one current row per `(path, cache_scope)` for Dataset
and Ingest; context revisions replace their own slot so storage stays bounded.
All reads and cache-miss counts select the owning scope. File changes, removal
and authority refresh still invalidate every scope for that image.

The additive local table upgrade runs inside a serialized transaction and
retains each legacy row in both slots. Its original context and signatures
still gate reuse, and its exact JSON (including unknown fields and any existing
automatic completion marker) is preserved. This does not change the broader
index/evidence generation or portable Image Knowledge schema. Failed upgrade
rolls back and can retry; already-overwritten results may need one rebuild.
Scan progress retains the aggregate cache reason even when other footer
messages update. Live unchanged-restart review remains required for this
corrected candidate; no private library was inspected.

Verification: 226 affected tests pass, covering fresh Dataset pages after an
Ingest write, real unchanged startup, both scoped readers, bounded retention,
source/context rejection, automatic-completion safeguards and interrupted
checkpoints. Six targeted checks include concurrent legacy upgrade, injected
upgrade-failure rollback/retry and 10,000 legacy rows restored in both scopes
in 0.313 seconds without image probes. The synthetic 1700 x 1040 Dataset
cache-reason capture is inspected in `.tmp/restart-scope-20260908/`. A broader
run was stopped in unrelated editor tests; no complete-suite result is claimed.

| Automatic work | Restart reuse / required work | Audit disposition |
| --- | --- | --- |
| Dataset status and preparation-stage filters | Signature/context-matched SQLite workflow rows | Fix lost bounded checkpoints, administrative invalidation and omitted character relationships; add aggregate miss reasons and page restart tests. |
| Ingest readiness | Signature-validated local workflow rows | Retain completed read-only checks on cancel/failure; do not equate display status with automatic-preparation completion. |
| Library inventory | Directory enumeration and file size/timestamp validation | Necessary external-change/storage detection; retained unchanged record rows avoid parsing image data again. |
| Managed Image Knowledge / schema upgrades | Per-image authority, rule/job and schema checkpoints | Existing changed-input, interrupted-resume and no-Metadata-reread tests retained; no new ordinary unchanged full reread established. |
| Automatic AI | Exact per-image/model/settings completion evidence | Existing skip/resume remains authoritative. Workflow cache may skip this eligibility path only after an explicit successful automatic-preparation completion. |
| Content ratings | Durable saved evidence primed from the validated Dataset index; visible-page requests | No automatic full-library reread found; retain source-freshness and fail-safe protections plus existing sensitivity-scope tests. |
| Vocabulary discovery | Compare saved Tag counts with acknowledged/queued decisions in background | A bounded indexed comparison still runs; acknowledged names avoid repeated example/suggestion work. No image/Metadata reread or measured new defect established. |

Dataset and Ingest checkpoints use the same core helper, committing at most
64 pending status records per batch. Safe cancellation or an ordinary worker
exception flushes the remaining completed records; abrupt process loss can
repeat the current uncommitted batch. Expected image/TXT/JSON signatures still
reject changed results and cache write failures retain usable memory with a
warning. These checkpoints are disposable, never portable authority.

Workflow dependency hashing canonicalizes loaded Tag JSON and omits only
`seen_count`, `first_seen`, and `last_seen`; all other and unknown fields remain
dependencies. Effective default/user character relationships join the existing
character-file identity because they can change training-caption health. The
first run under this corrected identity may rebuild status once. Ingest adds
an explicit automatic-preparation marker only after successful, uncancelled
initialization and AI eligibility work; unmarked status still serves display.

Reviewed but not planned here: Ingest/Dataset cache collision under equal
folders is possible with manually altered/legacy invalid settings, but current
Setup rejects overlapping roles; no supported configuration reproduction was
found. Broader semantic dependency narrowing and Category Base dependency
coverage need a demonstrated workflow difference before further changes.
An explicit Ingest **Scan Again** can replace a completed automatic-preparation
marker with a read-only status row, causing a later eligibility recheck. This
conservative manual-recheck behavior is retained here: durable per-image AI
completion still prevents repeated inference, and generic status must never
certify unperformed automatic work.

Verification is maintained in `tests/test_dataset_restart_scan_reuse.py` and
the affected Dataset, Ingest, authority-initialization, health and sensitivity
tests. The consolidated gate passed 378 tests; final Ingest trust/source-guard
changes passed 73 focused checks, and the held Dataset cache-reason visual
passed its separate test. One unrelated image-editor assertion was excluded
from the consolidated gate because another task changed its presentation.
The seven-page synthetic 1080p smoke check reported zero layout issues; the
new cache-reason state was also inspected. Artifacts are retained under
`.tmp/restart-cache-visual-20260907/` (`report.json` and
`dataset-cache-visual.json`). The user's unchanged-restart review remains
pending with the owning roadmap maintenance entry. No real library timing is
inferred from synthetic cache measurements.

## 2026-09-09 avoidable-rescan audit

Owner: `BUG-207` under `PERF-01`, with `PERF-03` / `AUT-04` shared job and
cache contracts. This is source-audit evidence and acceptance detail, not a
separate backlog. The user reports 20+ minute repeated scans blocking Prepare.
Screenshots establish derived refresh followed by full Dataset classification;
the user confirmed Prepare had not run. They do not establish the initiating
event, a deadlock, or the time spent in each phase. No personal library, logs,
Local Only material, Metadata or image pixels were inspected.

Product fit: preserve completed preparation status and let the user continue
collecting/preparing images through the shared coordinator and disposable index,
while retaining exact source/knowledge validity, confirmed facts and recovery.

### Native restoration and repeated-restart continuation

#### 2026-09-12 update-compatible conflict receipts

Product fit: keep completed image organization/preparation status available
through startup, Ingest and Dataset using the shared disposable index and
semantic receipts, preserving source validity, confirmed Image Knowledge and
recovery boundaries. This extends `BUG-207` / `PERF-01` / `AUT-04`.

The user reports 47,490 phase units in **Refresh current image results**
(five phases per image), approximately half an hour, and additional page
classification after restart. They changed a conflict rule and preparation
defaults before closing, with no scan running then. Source inspection identifies
an independent reproducible upgrade defect: `1361a7b5` added the historical
subject-clue defaults to every serialized conflict rule. Both rule fingerprints
and semantic guards changed despite identical default evaluation. Git revision,
application version and source-code timestamps are not inputs to those keys.

Canonical cache serialization now omits only the exact historical clue policy,
using a fixed historical literal so future default changes remain detectable.
Custom policies and unknown fields remain fingerprinted. Old compact and
intervening explicit-default receipts are accepted only against their respective
complete hard/scoped contracts and corresponding relationship digests. Installing
this correction does not bump cache versions, erase rows, or change image facts.
Actual rule/source changes and incomplete or damaged receipts remain guarded.

The focused test first reproduced a different fingerprint for unchanged legacy
versus editable default clues. Verification covers both persisted formats,
scoped and legacy proofs, rejection of custom/future defaults, unrelated-image
reuse after a real scoped conflict edit, real shipped-rule startup with completed
Review dependency coverage, fresh processes with different hash seeds, and
actual Dataset/Ingest cache restoration. The normal-app report remains open
until the user checks the updated source app through both pages and another
unchanged restart. Synthetic evidence does not identify private cache contents.

Final proportional gate: **231 passed in 90.10 seconds** across
`test_conflict_policy`, `test_workflow_semantic_proof`,
`test_image_authority_initialization`, `test_derived_refresh`,
`test_dataset_restart_scan_reuse`, `test_dataset_workflow_cache_scopes`, and
`test_workflow_sensitivity_reuse`. The Dataset upgrade case verifies zero
image assessments during one compatible-receipt validation and no status job
on the following restart. The five changed documentation files pass the
structural audit with zero broken links. Independent read-only review and the
owned diff whitespace check pass. The user authorized its local source commit
on 2026-09-12; normal-app restart review remains open. This is not a packaged
update or full release qualification. At commit wrap-up, the checkpoint runner's
tracked-change union also includes concurrent Settings/Automation work and its
coarse planner cannot express the already-reviewed seven-module boundary.
Retain the unchanged 231-test gate and the independent documentation checks;
do not treat that tooling limitation as permission to replay unrelated suites.

Separate source-audit watchpoint: Image Question cache knowledge signatures
include file timestamps. Replacing identical knowledge files can miss that
lower-level cache during an otherwise requested Review recheck. It does not
itself enqueue startup work and is not established as this report's initiating
cause. Keep its legacy-receipt compatibility and measurement under this owner;
do not introduce a cache-format reset as an incidental correction.

#### Earlier native restoration evidence

The shared reader-yield manager also required an exact training host-source
pin update. [Compatibility evidence](TRAINING_RESUME_QUALIFICATION.md#host-job-compatibility-after-image-reader-yielding)
retains non-yieldable trainer ownership, original source checking, historical
GPU evidence and all separate qualification limits; older contracts remain held.

The long workbench module explicitly uses the existing per-test Qt ownership
scope after an intermittent final-modal event-filter/wrapper failure. The
modal case passed alone; with test-owned window/timer cleanup, all 102 module
cases pass in 106.87 s. The real modal still runs, pre-existing Qt objects are
preserved, and application tooltip/dialog behavior is unchanged.

The current historical-relationship output audit is reconciled to f122d825:
its parent reproduces the old digest exactly; the only current additions are
three projected Tags (black_leather_jacket, hand_in_panties, platform_footwear)
and the subject_background category. Historical pre-retirement evidence remains
unchanged. This updates audit expectations, not shipped knowledge.

Legacy Setup integration fixtures now include persisted-state restoration,
execute the real save/result path through the existing deterministic worker
harness, and verify both adopted and freshly reopened relationship authority.
Dedicated deferred-save/performance tests retain the asynchronous boundary;
no immediate-save assumption or stale pre-save service instance is required.

The final export-import gate also checks the explicit source allowlist: all
eleven new shared modules and regression files from this milestone are included.
This is local source-export validation, not publication or release approval.

- **Final editor timing follow-up:** One full-run opening measurement exceeded
  the unchanged 250 ms bound (308 ms); isolated and complete-module reruns
  passed. Synthetic profiling identified a duplicate initial pending-list
  render. Defer that render until related suggestions are ready, retaining
  descriptions and final Tag content. The same fixture now asserts one pending
  render and two conflict evaluations replace three; 79 affected editor,
  related/retired Tag and image-fact checks pass. A later checkpoint measured
  256 ms; the identity-lookup follow-up now resolves each name once within one
  conflict evaluation, including unknown names. Scope, ownership, exceptions
  and conflict results are still evaluated independently. The next evaluation
  resolves current knowledge again. The synthetic editor profile drops from
  778,167 to 634,041 function calls; 79 focused editor/conflict checks pass with
  the 250 ms target unchanged. This closes that measured lookup opportunity,
  while the separately recorded BUG-208 event-loop latency remains open.
  The final Setup module also exposed retained Qt widget state: a late editor
  assertion failed and the next editor constructor crashed. Three neighboring
  editor cases pass independently. The module now uses the existing per-test
  Qt ownership scope, as the workbench module does; production behavior and
  layout assertions remain unchanged. All 151 module checks pass in 74.36 s,
  and independent review confirms cleanup preserves pre-existing widgets and
  restores application style state without masking the case assertions.

The subsequent BUG-207 report repeats after all background work finishes.
Authorized native-app inspection confirmed the running source checkout and
continuing task progress; its Tasks table hid cause and phase behind counts.
It did not expose the initiating cache reason. No private data or cache was read.

Restoration can reactivate an archived typed relationship and change the old
global workflow guard. Scope supported tag relationships through all saved
positive/negative/pending roots and outgoing implication/hierarchy closure;
keep unsupported policies global. Startup's separate derived-result guard now
uses that computation's own semantic receipt, never a later readiness receipt.
Rebind only startup-validated, unchanged catalog/result/authority checkpoints
in 64-image transactions, preserving dependency coverage and cancellation.
Select only requested paths; do not materialize unrelated stale result JSON.
Dataset's deferred cache validation retains immediate source receipt comparison
before reuse and reports validation progress instead of implying classification.

Legacy retirement archives without IDs generated random IDs on every load.
Derive stable fallback IDs from exact normalized legacy payloads, preserve
repeated occurrences and explicit IDs, and leave files unchanged on read.
Separate-process synthetic checks cover fingerprint stability, duplicate
recovery entries, unknown fields and subsequent ordinary verified save.
This defect is not established in the user's current data. Missing old semantic
proofs and changed hard policies still require assessment; no blanket library
invalidation or cache-format bump is introduced by installing these additions.
The task table now retains the refresh cause and phase alongside counts.

Evidence: isolated cache/restart gate 187 passed before the subsequent archive
and task-detail additions; full synthetic Review completion and three reopen
cycles pass, legacy reload/subprocess coverage 6 passed, task UI coverage 22
passed. Final integrated verification and native repeated-restart acceptance
remain open. These results do not close the broader bug or latency gates.

The follow-up live check used the project development interpreter, not the
bundled runtime used in the initial report. Two startup checks avoided the large
derived-result refresh, but opening Dataset then reassessed all 9,631 images.
Its visible task confirmed per-image assessment after a shared-context mismatch;
no library files or caches were inspected. A legacy proof whose original global
relationship guard changed cannot certify an unrelated row until its first
assessment saves the scoped proof. Completion followed by an unchanged Dataset
reopen/restart remains the acceptance check; startup success alone is insufficient.

The required checkpoint also exposed repeated category label resolution in the
20,000-Tag Allowed Details audit. Cache each family label for one inventory call;
the existing 4-second guards remain and the regression asserts one lookup for
the shared family. The focused policy module passes 21 checks. This QA-03/PERF-01
maintenance does not change reviewed policy or broaden library scan scope.

The completed live Dataset assessment took about 18m39s. After it finished,
two consecutive app restarts and Dashboard-to-Dataset navigation restored all
9,631 statuses (9,572 partial, 59 complete), populated the gallery and returned
Tasks to zero without another classification or large derived refresh. These
checks used the project interpreter; bundled-runtime equivalence remains
unclaimed. The normal startup file-signature check still occurs. No library
files or private caches were inspected. This closes the reported unchanged-
restart reproduction in the inspected source app, not the unreported editor
Save/reopen/Undo or live restoration checks in the combined review.

A further bounded-query regression selected two images from 513 saved status
rows: validation fetched all 513 before the correction, and exactly two after.
Fetch requested paths in at most 256-row batches, close each read before
foreground yielding, and propagate cancellation before fetching the next batch.
The combined semantic-proof, Dataset restart/scope and gallery checks pass 80
cases. No cache schema or source-freshness guard changes.

A synthetic 1,000-record profile using public defaults measured 4.24s and found
duplicate export projection between health and training readiness plus repeated
automation-source stat checks. This does not reproduce the live image/source IO
cost or establish its cause. Record export-result reuse as remaining PERF-01
optimization; shared engine memoization needs a freshness contract before change.
The proven whole-library cache fetch was corrected in this milestone instead.

QA-03 audit snapshots now include committed vocabulary correction f122d825:
14,488 live Tags, 33,260 relationships, 21,079 aliases and 20,983 represented
legacy alias relationships. Exact no-issue and historical-source checks remain;
no reviewed knowledge or classification policy was changed by these test edits.

The final seven-page supported-1080p smoke has zero layout findings. The
synthetic offscreen renderer uses installed system fonts (`QT_QPA_FONTDIR`)
so missing-font box glyphs do not become false application layout failures.

The worker-adapter inventory now explicitly records seven Knowledge page
starts: the two additions are sequential verified Tag save and failure-only
authority reload, bounded to one pending save per page by shared operation
admission, immutable requests, existing pool limits and close guards. Recovery
retains the widget draft. The retired-suggestion UI fixture now supplies its
own synthetic archive/guidance; restored shipped vocabulary does not define
its expected historical replacement. All six retirement-dialog checks pass.

The 84-function reviewed-semantics test module exceeded the checkpoint's
300-second process budget while continuing through cases, without an assertion
failure. Repeated public-default fixture loading/serialization cost about 1.3s
per call. A module-local immutable JSON fixture removes that repeated work;
each call still creates independent storage and mutable Tag records (measured
1.643s first setup, 0.572s reuse, with mutation isolation checked). The combined
checkpoint explicitly allows 900 seconds per process for this large audit.
This changes test preparation, not application knowledge or runtime policy.

### Implemented and verified boundary

- Terminal derived notifications retain every attempted readable image path.
  More than 50 paths no longer becomes `scope=all`, and the path list is not
  truncated. A genuinely broad check still reports its real scope.
- A derived-only index rewrite preserves saved workflow rows whose complete
  image/TXT/sidecar size and timestamp signatures still match. Their own
  surface and context continue to govern reuse; ordinary authority invalidation
  is unchanged. There is no cache schema or context-version change requiring
  an upgrade-wide rebuild.
- The worker reads compact saved-workflow proofs using bounded 256-path SQLite
  queries and validates file-family signatures. Dataset retains an existing
  readiness value only if its complete current context and serialized value
  match that proof. It never restores an absent value or overwrites newer UI
  state from a delayed event. Missing, corrupt, unavailable, changed-context
  and changed-file proofs fail closed for their exact affected paths. Detailed
  inspection caches still invalidate separately. Genuine shared-context changes
  remain conservative until the dependency work below is implemented.
- Synthetic evidence: 257 affected checks pass before final bounded-reader
  refinement; the final 71-test directly affected gate also passes, including one additional
  corrupt-cache/scoping regression. A 10,000-path notification reaches Dataset intact and preserves all
  10,000 existing statuses plus an unrelated row without scheduling assessment.
  Changed TXT, context mismatch, different current value, cache absence,
  cancellation and unavailable/corrupt cache cases are covered. Four supported
  Dataset layout views report zero issues in
  `.tmp/refresh-scope-20260909-dataset/report.json`.

Continuation verification: the combined 16-module regression gate passes
363 tests; after the final bounded legacy-query refinement, all 78 directly
affected Dataset/cache/federation tests pass. The initial commit's isolated
checkpoint passed its affected checks at
`.tmp/refresh-checkpoint/.tmp/test-checkpoints/87289b19f15f/report.json`.
The earlier shared-checkout attempt is retained as stale evidence because
other authorized tasks were editing source during execution. The stale
Description assertion and root-test planner omission were corrected before
that commit. Five-document structural audit and whitespace checks pass.
These synthetic gates do not measure the user's real library or close the
remaining sensitivity/admission acceptance criteria.

### Trigger and disposition matrix

| Trigger / code evidence | Finding and disposition | Required regression or preserved guard |
| --- | --- | --- |
| `DerivedRefreshCoordinator._finished` -> `DatasetPage.derived_results_changed` | **Fixed:** notification length previously changed semantic scope and discarded exact paths. | 51+ and 10,000 paths, exact last path, no unrelated status invalidation. |
| Broad/no-op derived pass -> same Dataset callback | **Fixed where validity is proven:** checked/reused results previously invalidated every status. | File-family + current full context + current-value equality; no late snapshot installation. |
| `DatasetIndex.put` during derived refresh | **Corrected across managed writes:** preserve source-matched workflow rows for unchanged managed results. Explicit put/invalidation advances durable per-image revisions so older workers cannot republish stale readiness. | Preserve unchanged Dataset and Ingest checkpoints without making an unperformed automatic-preparation step complete; changed files and explicit invalidation still reject both. |
| Cached-ready -> inventory-ready -> final startup callbacks in `main_window.py`, each calling `DatasetPage.set_dataset` | **Corrected in the continuation:** repeated binding of the same Dataset, root/scope and context retains active classification, selection and memory-only status. Exact validation misses are recorded before the next binding; matching saved projections distinguish no-op index rewrites from real changes. | Compare actual included scope, input/context revisions and exact changes, not only object identity; unchanged three-phase startup must retain its current statuses and active valid work. |
| `ImageWorkflowStateService.context_fingerprint`, `DatasetPage.refresh_system_knowledge`, `IngestPage.refresh_system_knowledge` | **Corrected where complete proof exists:** versioned per-image semantic proofs retain unaffected statuses across ordinary context edits. Missing/oversized/unknown proofs and changed hard evaluator/rule/typed-relationship contracts remain conservative. | Persist per-image dependency validity and rebind proven unaffected checkpoints across context revisions. New relationships need absence/coverage dependencies, not just previously emitted findings. Preserve compatibility with existing saved contexts. |
| Category sensitivity -> `KnowledgePage._routine_change_saved` -> `knowledge_data_changed` | **Corrected:** category sensitivity leaves the global context and publishes exact category/rating scope. Dataset and Ingest invalidate matching confirmed inputs with guarded legacy recovery. | Use the indexed affected-image sensitivity scope to invalidate only required saved and in-memory workflow rows, then check the necessary visible/filter scope. |
| Tag sensitivity -> indexed content-safety refresh | **Corrected:** exact rating dependencies update readiness on both pages as well as protective previews. Failed/cancelled lookup holds affected or unknown visible readiness and recovers lazily without starting a library rescan. | A sensitivity change that introduces/removes a rating conflict must update affected readiness while unrelated statuses survive. Never weaken protective preview behavior or confirm new image facts. |
| Incomplete dependency coverage / lookup failure -> `DerivedRefreshCoordinator._dependency_images` | **Corrected in the continuation:** refresh known matches plus only rows without coverage. A failed index repair remains within its own library; known nonmatches in other libraries survive. The strict full-coverage query remains available to callers that require it. | Combine known affected images with only unknown-coverage images; repair that coverage incrementally, distinguish unavailable from missing, retain completed progress, and publish an aggregate reason. |
| Ingest Recheck -> `_scan_complete` | **Corrected in the continuation:** restored valid status was followed by an unconditional all-image classification. Recheck now submits only paths missing from the validated saved results. | Current and V2 synthetic caches perform zero assessments; a changed sidecar queues exactly one image. |
| `AppState.refresh_persistent_data` after vocabulary maintenance | **Corrected:** suppress the generic reload event only when complete effective semantic snapshots agree; real or unavailable changes retain conservative notification. | Compare before/after semantic authority; no event for a no-op reload, exact structured deltas where available, conservative recovery for real unclassified changes. |
| Dataset search/filter projection -> `_start_workflow_filter_scan(..., defer_if_busy=True)` | **Corrected:** opted-in read-only status workers yield at safe checkpoints and resume the same job/progress. GUI admission waits at most 100 ms, then preserves the existing busy/retry response; writes and AI are not preempted. | One-image Prepare during background status checking must reach the existing safe checkpoint and proceed; retain precise interrupted scope and completed checkpoints, with honest active/waiting/cancel feedback. Do not preempt authorized image writes or AI. |
| Review finalization in `ImageQuestionService.queue_for_images` | **Corrected:** pending legacy suggestions are indexed once per transaction. Review/dependency/proof finalization exposes advancing phases and dependency writes are grouped in 64-image batches. | Index pending legacy suggestions by image once after the transaction reload; preserve outcomes/transactions; count visits at 10,000 images and large queues; report actual finalization work and safe cancellation boundaries. No claim that this measured the user's 20 minutes. |
| Concurrent `ImageWorkflowState.CACHE_VERSION` 2 -> 3 working-tree change | **Guarded compatibility added in the continuation:** V2 already stores missing-Description findings and confirmed/pending content flags. The read-only adapter corrects the ready state from those facts, preserves pending-review priority and rejects ambiguous payloads. Dataset and Ingest recognize only V2 contexts reconstructed from otherwise identical current inputs; current file signatures and Ingest preparation policy still gate reuse. Future versions are not implicitly compatible. | V2/current-context restart and Ingest Recheck; missing and non-useful Descriptions; pending review; malformed flags; changed source/context; no-op derived proofs of adapted states. Preserve authority and the automatic-preparation marker without inventing completed work. |
| Unchanged restart, one changed family, observation counters and JSON formatting | **Existing protections retained:** per-surface workflow checkpoints, exact signatures, semantic knowledge digests and managed job/rule fingerprints provide reuse; Git revision/application version alone is not a key. | Existing restart, source-readiness, managed initialization and cache-scope tests; do not invalidate caches just because this fix was installed or a commit changed. |
| Blur/reveal/theme changes, indexed rating scope, exact moves/editor saves | **Existing scoped paths retained:** display settings repaint, rating lookup targets indexed matches, named moves preserve exact source/destination paths, and editor saves invalidate exact families. | Existing sensitivity, protected-preview, move-scope, no-op edit and late-result tests. Coverage gaps above remain explicit. |
| New/unseen files, changed inputs, unsupported/corrupt cache, explicit source/AI reprocess | **Necessary work, with limits:** only missing/changed/affected results may run. A real all-image dependency change or absent/corrupt disposable cache can require broad validation, but does not authorize forced Metadata/AI or loss of completed independent stages. | Explain why, preserve and reuse every valid checkpoint, bound and cancel work, recover only the failed scope, and leave ordinary local work usable. |

### Completion and next acceptance boundary

The identified dependency/lifecycle corrections now have automated evidence.
BUG-207 remains open for the consolidated native-app review, not because every
future global computation can be eliminated. Complete semantic proof is
required: older/incomplete cache rows, real source changes, changed hard
rule/evaluator/typed-relationship contracts and incompatible cache/scoring
semantics may require fresh readiness computation. No AI preparation is rerun
merely to refresh readiness, and no unperformed stage is promoted to complete.

Product fit: Dataset and Ingest retain unaffected readiness through shared
persisted workflow proofs and exact revision guards; foreground preparation
yields opted-in readers while preserving progress, user pause, Image Knowledge
authority and completion decisions. Proofs cover negative/unknown candidate,
source and decision names, confirmed identity outcomes, referenced outfits,
ignored sentences and the actual default output projection. Strict JSON hashes
match across fresh processes. Per-proof field/node/text/depth limits and lookup
LRU limits (8,192 names; 128 confirmed plans) bound malformed or diverse input.
No cache schema-version bump or wholesale row deletion is introduced; additive
disposable invalidation metadata rejects late writes and stale earlier batches.

Verification: 272 integrated checks pass across 13 modules; later affected
checkpoint/reader/restart/Ingest checks pass 68, sensitivity failure/cancel
checks pass 23, and GUI admission checks pass 10. The final deferred-editor,
queue and Ingest freshness gate passes 65. Editor callbacks return before the
modal loop, consume their one-shot envelope and recheck lifetime, selection,
source and generation, releasing obsolete preparation contexts after nested
Tag edits. Independent callback-lifetime review found no remaining defect.
No private or Local Only material was inspected. These are proportional
candidate gates, not full-suite or release qualification.

Final combined integration passes 45 footer, notification and foreground-reader
checks. The seven-page synthetic 1080p smoke captures report zero layout issues
at `.tmp/bug-completion/smoke-final-20260909/`; native interaction review remains
the acceptance boundary.

Next dependency-safe step is the combined BUG-207/208 normal-app review:
unchanged restart and save/reopen; one image change; Tag/category rating edits;
Prepare during a status scan; advancing finalization; and pause/cancel/shutdown.
Record affected/reused counts and visible feedback, not only throughput.
A 20-minute unchanged full-library pass still fails the gate. The user chose
the verified Tag-save candidate first, leaving its remaining latency finding
open; no incremental canonical-index redesign is authorized in this milestone.

## 2026-09-09 dialog-opening audit

`BUG-208` extends `BUG-077`'s shared-component invariant. TagChip remove buttons
and TagChipEditor status labels set visibility before layout insertion while
parentless. Every enabled control briefly emitted a top-level Show. Unlike
post-action inventory checks, a synchronous Qt event filter reproduces the
construction defect: 24 controls produce 24 window Shows, and a prepared
56-Tag Image Data editor produces 57. Immediate parent ownership removes all
57 in both light and dark/color-blind runs.

The same construction check reproduced and corrected parentless page subtitles
and empty-state titles (24 unintended Shows each).

The bounded related audit also found appearance previews, embedded Character
editors and Dataset issue-action groups detached before deleteLater; they now
remain hidden, disabled children until deletion. Tag Details and linked-Tag
navigation emitted currentChanged and explicitly rebound the form again;
selection signal blocking preserves one deliberate bind for changed and same
identities. Footer rows now start with an owner before delayed attachment, and
layout events tolerate the separately owned action layout being deleted before
the queued row cleanup. Moving-panel cancellation and recovery tests remain
required; the owner-destruction callbacks are retained because embedded panels
can close while the containing window survives.

Product fit: make repeated image/Tag correction responsive using shared chips,
previews and footers while retaining confirmed knowledge, pending edit refusal,
selection and existing verified save/recovery authority. No private library,
image content or user knowledge was inspected.

Synthetic evidence and readable light/dark 1600 x 900 editor captures are in
`.tmp/dialog-opening-20260909/`. The runner records application version, source
hashes, runner hash and Git revision. Its before comparison executes the
committed tag_editor module only in the isolated process, retaining all other
current source; it never rewrites the checkout. Construction timings without
the event observer are separate from the instrumented window-count runs.
These are headless synthetic timings, not native Windows or storage timings.
Remaining whole-file verified Tag saves, post-create form refreshes and normal
Windows review stay under BUG-208; no claim that all latency is resolved.

Verification: 79 final interaction/Tag-creation/appearance/footer checks pass;
145 adjacent editor-queue and Knowledge workbench checks pass. The final
seven-page 1080p smoke report at `.tmp/dialog-opening-smoke-20260909-final/`
reports zero layout issues, and light/dark editor captures were inspected.
Documentation audit and diff whitespace checks pass. Ordinary Windows review
is still required for first/repeated Image Data opening, add/remove/undo and
Save/reopen, plus Tag Details, linked-Tag navigation and Colors previews.

The next remaining editor-performance boundary is BUG-208's existing verified
Tag-save/return work under PERF-01: immutable transaction preparation, bounded
feedback, stale rejection and rollback/read-back gates. Its dependencies are
existing shared job coordination and verified persistence; neither is replaced
by this UI correction. Recommended routing: GPT-6 Astra / High for that
mutable authority boundary. The user authorized this bounded local commit on
2026-09-09; that authorization does not claim unreported Windows checks or
complete the broader save-latency owner. Unrelated status-refresh and training
work remains outside this commit.

Pre-commit checkpoint evidence is retained at
`.tmp/dialog-commit-checkpoint/.tmp/test-checkpoints/649f980f718f/report.json`.
The conservative domain gate stops at the unrelated shipped allowed-dimension
snapshot: it expects 33,264 relationships but finds 33,257, with no domain
issues and all other 18 counters matching. The identical test fails on the
untouched `7e37e83e` base in `.tmp/dialog-commit-baseline/`; this UI commit
changes no knowledge data, audit implementation or snapshot expectation.
Disposition: retain the pre-existing snapshot mismatch for QA-03 maintenance;
do not fold knowledge changes into this editor fix or claim the broad gate
passed. Focused editor verification and the existing visual evidence govern
this bounded local commit; this is not release qualification.

## 2026-09-09 verified Tag-save continuation

### 2026-09-12 recorded character correction

Product fit: shorten new-character identification and correction using the
shared Tag editor, cached evidence index, derived-refresh coordinator, and
verified character/Tag writers. Preserve exact source evidence, reviewed
identity, image staging, stale guards, and recovery.

The authorized recording is 402.8 seconds. Sampled frames show an existing
uncategorized Tag at 0s, overlapping rename/Other Name review at 90s, an
unresponsive save at 120s and 180s, character/source creation around 300–330s,
and a large derived refresh at 390s. The supplied clip does not show the initial
image preparation, so no AI runtime timing is inferred from it. No private
library, cache, image, or knowledge file was inspected.

Confirmed source causes are the generic category-save knowledge event and
shared presentation refresh clearing page-wide readiness on a global context
change. A modal preflight can also reenter save before a worker exists.
The candidate adds scoped page notifications and exact Ingest completion,
name-index impact for new identities, save-preflight exclusion, and temporary
dialog completion for related fields. Existing identity review and storage
transactions remain authoritative. The recording's final 48,180 counter is five
refresh phases per image; it must not be reported as an image count.

Verification and the consolidated normal-app review remain tracked by
BUG-068/207/208 and the KUX-02 continuation in the roadmap. This is source
work. The user authorized its local commit on 2026-09-12; the normal-app review remains open. No package, version bump, or release is included.


Final verification ledger for the recorded-flow candidate (synthetic fixtures):
- Tag save/adoption, identity impact, background optional-alias refresh and
  page dependency tests: 98 passed in 29.85 s.
- Character creation/linking, Other Names, rename and invalid-close paths:
  22 passed in 20.41 s. The earlier integrated eight-module run had 264 passes
  and five outdated fixture/expectation failures; all five pass on focused
  rerun. Unaffected save/recovery/restart results are retained.
- Exact Dataset caption-preview refresh and page delivery: 38 passed in 1.60 s;
  unrelated previews and frozen scope survive exact out-of-scope results.
- Six-flow responsiveness gate: 20,000 Tags and 10,000 cached images, 1.31–1.65 s
  per flow, maximum event-loop gap 219.96 ms against the unchanged 250 ms limit.
  This measures synthetic creation flow, not real image inference speed.
- Seven-page 1080p smoke: seven captures, zero layout issues; light/dark Tag
  Details captures fit 980 × 720. Run artifacts and provenance are under
  `.tmp/character-workflow-video/` (`responsiveness`, `page-smoke`, `visual`).

Pure typed-character creation/linking publishes exact Tag dependencies. The
optional character-name alias also resolves cached name impact in a background
worker, includes former owners, and rejects stale snapshots before publication.
No routine exact event rereads the live library or starts AI inference.

One normal-app replay remains: correct name/category/Other Names together and
Save Tag, complete Character Knowledge/source creation, then save or cancel the
originating image. Confirm responsive controls, retained selection and status,
and no unrelated full-library refresh. This is the next BUG-068/207/208 review
gate; do not mark the recurrence complete from synthetic evidence alone.

Separate source finding, reviewed but not planned in this Tag-edit milestone:
Dataset's existing same-binding `set_dataset` preview invalidation also passes a
changed-path subset to a full-scope API. The exact Tag-result path above now has
its own intersection-aware API; the separate library-rebinding behavior remains
with BUG-207 for a targeted reproduction and correction.

### Earlier Tag-save evidence

The user chose review of the verified candidate first on 2026-09-09, keeping
remaining measured latency open. A general incremental creation path would
need atomic publication across identity, aliases, category-derived anchors,
modifier/semantic projections and five palette indexes; no such redesign is
included in this milestone.

Product fit: faster image and reusable-Tag correction reuses verified Tag and
relationship storage, the shared image editor, cached evidence queries and
Category Workspace recovery. Image Knowledge staging, exact source receipts,
unknown fields, stale rejection, read-back and rollback remain authoritative.
No private library data was inspected; every fixture is synthetic.

Tag Details now snapshots one proposed record and the exact loaded Tag,
relationship, Category and Foundation receipts. Background work performs the
existing single-file or relationship-group verified transaction and prepares
detached canonical authority. The plain-record adapter overrides only its
private writer's load; shared save/save_verified/rollback methods are unchanged.
The UI preserves stable authority object identities when adopting that result.
Concurrent-source changes reject stale results; failures reload authority in
the worker and retain the widget draft. Close guards, submission/setup cleanup
and once-only release prevent losing a draft or leaving an operation reserved.
A durable success followed by a UI error stays reported as saved.

Only an originating image editor requests a full palette. Rename, Other Name,
category and ordering impact reads the disposable index in the same worker,
using detached identities and before/after evidence-generation checks. A final
GUI generation check degrades changed coverage to unavailable without another
library scan or a failed-save claim. Normal creation inserts one visible Tag
row; image-origin creation stages once without rebinding the hidden form.
Closing Tag Details uses the existing background workspace refresh and skips
its rebuild when the exact saved-input snapshot is unchanged. The read-time
Tag loader drops only temporary outer JSON list references as records are
constructed; nested unknown values and provenance remain intact.

The same 20,000-Tag / 56-confirmed-Tag / seven-pending-finding /
10,000-cached-image fixture previously took 2.516 seconds to save and return.
The coordinated quiet run takes 1.167 seconds, dispatches the save in 2.82 ms,
and refreshes the source editor once in 92.34 ms; it performs zero cached-image
usage scans for creation. Its maximum uninstrumented event-loop gap is
247.74 ms. Retained concurrent-work runs measured 265–303 ms with worker GC
pauses, so the responsiveness margin is narrow and must not be generalized as
a whole-application or contention pass. The separately profiled run includes
instrumentation overhead and is not budget evidence. Artifacts, exact source
and runner fingerprints are in `.tmp/bug-completion/async-tag-create.json`,
`async-tag-create-contended.json` and `test_async_tag_profile.py`.

Verification so far: 124 Tag editor/workbench checks, 326 affected storage,
Category, relationship and palette checks, eight cached-impact checks, and
24 final close/retry/creation/visual checks pass. Readable light/dark Saving,
retained-draft failure and Saved captures at the application's 1080p dialog
size are under `.tmp/bug-completion/visual-20260909-155556/`. Later final gates
are recorded with BUG-208. The final save/impact/recovery gate passes 50 checks,
and the affected
close/creation/rename/category workbench gate passes 31. Terminal workspace
callbacks are disconnected once, the initial palette receipt is released,
and dialog callers release consumed preparation contexts before exec; these
prevent retaining obsolete full-vocabulary graphs. Palette preparation failure
uses the existing presentation fallback and cannot turn a verified write into
a failed-save claim. Final synthetic rerun after these changes measures
1.277 seconds save-and-return, 2.88 ms dispatch, 104.55 ms source refresh and
282.04 ms maximum event gap; its retained report is
`.tmp/bug-completion/async-tag-create-final-contended.json`. The quiet-run
numbers above describe the earlier observed checkpoint, not a final-source
latency pass. Native Windows and ordinary-library review remain open together
with BUG-207; this evidence does not resolve unreported checks.

QA-03 snapshot maintenance: the prior 33,264/33,257 mismatch is traced to seven
reviewed relationship removals in BUG-211 and BUG-212 (two specificity and
five entailment records), plus the explicit `^q^` Related Tags hold added by
BUG-212. The four audit snapshots now
reflect the reviewed removals and Related Tags hold, retaining their other
applicable exact counters and empty-issues checks. No knowledge data or audit
implementation changed in this snapshot correction.

## 2026-09-07 image-interaction audit

The subsequent dialog-construction recurrence is recorded in the
[2026-09-09 dialog-opening audit](#2026-09-09-dialog-opening-audit).

`BUG-208` records the measured `PERF-01` / `PERF-03` follow-up. Ingest now uses
the shared prepared Image Data context and worker-decoded preview. Selection
admits one active inspection plus the latest pending selection; cancellation
skips remaining phases, while generation, source and knowledge tokens reject
obsolete completion/errors. Dataset retains its existing queued cancellation
and additionally stops between record/evidence/workflow phases. A Metadata
call already in progress remains indivisible. Gallery selection continues to
reuse card widgets; no new card-rebuild cause was found.

The editor performs one initial confirmed/pending render and applies each
new chip's initial state during construction. Palette preparation resolves
each category path once. Nested Tag saves reuse the live canonical semantic
service, refresh the source once and preserve unsaved image edits. First-use
Tag Details waits for prepared page construction, with cancellation that
detaches the request and never resurrects a closed image editor.

Successful create-and-stage skips hidden form/example loads and all-image
usage auditing. The Category Workspace is temporarily held while the shared
coordinator builds a detached session from saved registries; it never reads
mutable live records or publishes authority from a worker. Exact before/after
input snapshots include default/user Tag, category, pattern, relationship,
foundation and character dependencies. UI adoption rechecks inputs and live
owners, preserves pending changes, coalesces superseding saves, and offers
Retry on failure. Shutdown discards late results. The Tag's verified save
and the image's staged Save/Cancel boundary are unchanged.

Synthetic 20,000-Tag, 56-confirmed/7-pending and 10,000-cached-image evidence
at `.tmp/tag-create-perf/` measures 7.98–9.54 s before and 2.14–2.52 s after for
create/save/return. The two workspace rebuilds, four post-create form binds,
two cached-record queries and duplicate source refreshes disappear. Remaining
whole-file verified serialization and palette work still exceed the 250 ms
slice target; `BUG-208` stays open for that measured remainder. These figures
are synthetic timings, not a claim about the user's private library. Focused
regressions are `test_image_interaction_performance.py` and
`test_tag_creation_performance.py`, with neighboring editor/gallery, category,
Tag recovery, first-use and supported-1080p checks.

Final verification: 521 tests passed in the 528-test affected run; six
in-scope failures were corrected and the final 74-test focused gate passes,
including the populated editor's 250 ms opening bound. The remaining broader
failure is a separate raw-thread inventory mismatch for existing training
infrastructure, recorded in `BUG-208`. Seven synthetic 1080p pages report no
layout issues. Inspected editor and loading/retry captures are retained under
`.tmp/image-interaction-tag-layout-20260907/` and
`.tmp/image-interaction-states-20260907-final2/`; nine workspace tests also
pass after holding its top-level actions during refresh. The shell report is
`.tmp/image-interaction-smoke-20260907/report.json`.

The 2026-09-07 TRN-04 admission milestone reconciles that separate static
inventory omission. `training_file_inventory.py` already uses four hashing
workers, at most eight pending tasks and 1 MiB read buffers, with abort and
drain on failure. `training_process.py` owns one bounded opaque-output
reader per admitted process, joined/drained before verified completion.
The architecture inventory now names both existing implementations;
their focused inventory/process cancellation tests remain authoritative.
This changes no worker behavior or UI latency claim. The remaining
BUG-208 product work stays with its existing owner.

## Decision summary

The baseline codebase was not generally missing background work. It already had useful
foundations: one resource-aware CPU/I/O/GPU coordinator, a capped Qt thread
pool, cache-first Dataset startup, incremental SQLite indexes, restart-safe
checkpoints, asynchronous thumbnails, and bounded gallery cards. The DUP-01
responsiveness correction is consistent with those foundations.

The audit's main performance risk was that those mechanisms did not yet form
one enforced architecture. Many page and dialog workers started directly on
Qt's global pool, independently of the shared coordinator. Cold page widget
construction and several full-catalog projections executed synchronously
on the Qt thread. Some incremental cache-update paths can also repeat
whole-cache or per-tag scans inside a per-image loop. Adding more threads would
not correct those problems and could make contention less predictable.

The completed correction followed this staged architecture:

1. instrument UI-thread latency and work ownership first;
2. make one app-owned work gateway mandatory for non-trivial background work;
3. make pages paint a usable shell before deferred data preparation and bounded
   Qt-only construction;
4. make cached projections incrementally maintainable and batch-aware; and
5. use process parallelism only for measured, pure Python CPU kernels with
   immutable, serializable inputs.

This does **not** justify a wholesale Qt, Python, SQLite, model/view, or asyncio
rewrite. The existing service, cache, authority, recovery, and bounded-gallery
boundaries are valuable and should be retained.

## Why the application caps Qt workers at four

`qt_main.py` caps `QThreadPool.globalInstance()` at
`min(4, idealThreadCount - 1)`, with a one-thread minimum. The explicit reason
in the code is to leave capacity for painting and input and to prevent an
unbounded mix of thumbnail, rating, inspection, and page workers from
saturating the host. `BackgroundJobManager` separately applies the same
four-worker ceiling to its CPU resource.

That is a reasonable conservative default, but four is a heuristic rather than
a universal optimum:

- the Qt pool and core coordinator are separate scheduling domains, so each can
  admit four CPU workers at the same time;
- some jobs create their own nested executors;
- Python CPU work that retains the GIL gains no multicore throughput from more
  threads, while Pillow, hashing, I/O, and native libraries may release the GIL;
- four can underuse a high-core machine for a proven parallel native kernel,
  yet still oversubscribe a smaller machine when independent pools overlap.

Keep the present cap until unified admission control and contention profiles
exist. Then replace the magic ceiling with one app-wide concurrency budget that
reserves foreground capacity, classifies workload behavior, and can apply
different measured limits to I/O, GIL-releasing CPU, pure Python CPU, GPU,
visible foreground, and low-priority thumbnail work. Do not simply raise the
current cap.

Qt documents that its global `QThreadPool` defaults to the platform's ideal
thread count and may be limited with `setMaxThreadCount`; that default does not
coordinate Python's GIL, nested pools, application authority, or foreground
priority. Python documents threads as appropriate for overlapping I/O, while
separate processes are the normal way to bypass the GIL for pure Python
CPU-bound work.

## Evidence levels

Use these labels in performance triage:

- **Measured defect:** reproducible timing or resource evidence exceeds an
  accepted interaction budget. Log or enrich a focused bug.
- **Confirmed architecture gap:** control flow demonstrably violates an
  existing ownership, thread-affinity, cancellation, or bounded-work contract,
  even if its wall-clock impact varies by machine. Plan the correction under
  `PERF-01` or the owning bug.
- **Complexity risk:** static evidence shows an avoidable unbounded or repeated
  `O(N)`, `O(N log N)`, or worse path, but representative timings are not yet
  stable. Add instrumentation or a synthetic gate before claiming user impact.

The 2026-08-29 synthetic Qt-navigation attempt deliberately invalidated its own
report because relevant checkout sources changed while it ran. No timing from
that run is evidence. This is the expected provenance behavior and the profile
must be rerun against one stable source fingerprint.

## Current strengths to preserve

- `core/background_jobs.py` classifies CPU, I/O, and GPU work, limits each
  resource, deduplicates matching keys, supports observers and cooperative
  cancellation, and performs bounded shutdown.
- managed library work restores saved rows first, validates incrementally in a
  worker, and checkpoints completed image or batch work.
- the Dataset index uses rebuildable local SQLite state rather than treating a
  shared database as authority; normalized Tag evidence supports indexed
  cross-page queries.
- galleries bound card materialization and decode thumbnails asynchronously.
- DUP-01 now prepares scope off the Qt thread, uses bounded fingerprint workers,
  and routes perceptual candidates through a compact band index rather than an
  unconditional all-pairs comparison.
- existing profiles cover 10,000-image/task and 20,000-Tag boundaries, cache
  reuse, interruption/resume, galleries, and several derived workflows.

## Prioritized findings

### A. Shared coordination is optional — confirmed architecture gap, high

At audit time, 25 Qt modules acquire `QThreadPool.globalInstance()` or another
page-owned pool, and the shared worker wrappers have many direct call sites.
These include bounded thumbnails and one-image inspection, but also file I/O,
CPU analysis, previews, batch decisions, and writes. Reserving a visible job in
`AppState.begin_long_operation()` does not make the subsequent `QRunnable`
consume the same coordinator lane.

Consequences:

- app-wide CPU/I/O limits and exclusivity are not app-wide;
- matching work may not deduplicate across pages;
- shutdown, progress, result freshness, and cancellation semantics vary by
  wrapper and call site; and
- DUP-01, thumbnails, page scans, content-safety work, or dialogs can contend
  even when the coordinator believes it has reserved foreground capacity.

The correction is one mandatory work gateway, not one giant exclusive queue.
Every request declares a resource class, stable deduplication key, foreground
or background priority, cancellation checkpoint, progress/heartbeat behavior,
recovery class, and result-freshness epoch. The gateway owns executor lanes,
queue backpressure, shutdown, and bounded history. Pages observe results and
apply small presentation changes on the Qt thread.

Approved exceptions should be narrow and testable: visible-page thumbnail
decoding and single-record prefetch may use a dedicated low-priority lane, but
they still need viewport-generation cancellation, a global concurrency budget,
and no authority writes.

### B. Page and tab lifecycle can monopolize the Qt thread — measured symptom
and confirmed gap, high

`TagManagerWindow.change_page()` paints a placeholder, manually processes one
event slice, and then calls `_ensure_page()` synchronously. `_ensure_page()`
constructs the entire QWidget tree for the selected page before navigation can
complete. This matches open `BUG-155`'s live five-second **Not Responding**
symptom. Qt widgets must be created on the GUI thread, so moving the complete
constructor to a worker is not a valid fix.

Adopt a three-stage page lifecycle:

1. synchronously create and paint a minimal named shell;
2. prepare immutable non-Qt data through the shared gateway; and
3. populate heavy Qt-only sections incrementally in short, cancellable slices,
   prioritizing the visible tab and stopping when the user navigates away.

Warm revisits should reuse the page and its current projection unless an exact
generation changed. Hidden tabs should not eagerly build expensive controls or
reload registries merely because their parent page opened. Manual
`processEvents()` is a temporary presentation bridge, not a scheduling
primitive; Qt explicitly discourages it in favor of returning to the normal
event loop or moving long work out of the GUI thread.

### C. Incremental cache updates can repeat whole-catalog work — complexity
risk, high

`DatasetManager.replace_cached()` rebuilds example/source details for every Tag
touched by one changed row. Each rebuild scans all `validated_records`. The
managed refresh worker calls the cache update once per completed image. This can
approach changed images × Tags per image × indexed images.

A second path is possible when a cached image lacks an in-memory validated row:
`cache_managed_record()` obtains `records_by_path()`, which materializes and
deserializes the entire SQLite image snapshot. `DatasetIndex.put()` invalidates
that snapshot on every write, so a broad per-image update can repeatedly rebuild
it.

Add a batch cache API that obtains prior rows once, updates rows and exact
per-Tag aggregates transactionally, and reconciles source/example details once
per batch. Alternatively, mark touched aggregates dirty and rebuild them once
after the batch. A changed image must never cause a complete row-map load or a
full validated-record scan per Tag.

This is not yet labeled a measured bug because a stable representative changed-
record profile has not been recorded.

### D. Mutable System Knowledge is read across worker boundaries — confirmed
architecture gap, high correctness and performance risk

Tag and Category registries reload mutable dictionaries in place. Background
classification and preview workers can retain references to those registries
while UI actions reload or mutate them. The GIL does not provide a coherent
authority snapshot and adding locks around isolated dictionary operations would
not make a multi-object decision atomic.

Workers should consume an immutable, generation-stamped snapshot or an indexed
read transaction. Authority reload and writes remain serialized through their
existing verified owner. A result applies only if the relevant generation still
matches; otherwise it is discarded or recomputed. This reduces races, stale
mixed decisions, repeated defensive reloads, and unpredictable lock contention.

### E. Cancellation and queue backpressure are inconsistent — confirmed gap,
medium

`AsyncCallTask.cancel()` discards a result but cannot interrupt the callable.
`ProgressCallTask` has no cancellation contract. `CancelableProgressCallTask`
works only when every service checks its predicate at useful safe points.
Meanwhile `BackgroundJobManager` starts one Python thread per submitted job,
including queued jobs waiting for capacity, and retains completed job metadata
without an explicit pruning policy.

The gateway should keep queued requests as data rather than sleeping threads,
start only admitted work, distinguish **detach result** from **request safe
stop**, and bound completed history. Cancellation latency is workload-specific,
but every job must name and test its next safe checkpoint. Close and navigation
tests must prove that cancelled/detached work cannot publish a late UI result or
unauthorized write.

### F. Full-catalog interactive projections remain on the Qt thread —
complexity risk, medium to high

Dataset filtering materializes a path-to-record map and scans every image,
joining all Tags and Descriptions into a new search string for each query.
Ingest copies and sorts the complete visible catalog before slicing one page.
The debounce delays repeated calls but does not reduce the work of one call.

The v0.89.0-alpha.1 gate reproduced a narrower `BUG-155` recurrence: Complete
stage filtering routed availability twice per image, and Dataset attempted
readiness-cache restoration without any index to restore. The correction
uses one exact scoped availability snapshot, shares immutable default states,
and skips absent-index restoration while clearing the prior context. Library
configuration rejects overlapping roots; unavailable and unchecked startup
entries retain their holds, and action preflights remain authoritative. This
removes the measured redundant work without completing the broader indexed
search/projection work below.

Keep generation-keyed, normalized search and sort projections in the Dataset
index or in a reusable in-memory view. Query or update the projection in a
cancellable background job and apply only the page of stable IDs on the Qt
thread. Cache the Ingest ordering until a relevant image state, content-safety
state, sort mode, or inventory generation changes. Preserve exact selection,
page, safety filtering, and freshness disclosure.

The v0.94 alpha maintenance slice chooses a reusable in-memory view, avoiding
an additional database migration. Qualify unchanged normalized-row reuse over
repeated 10k queries, one Ingest ordering over 100 paging/selection callbacks,
same-size state replacement invalidation and stale/cancelled query refusal.
Use the existing 250 ms Qt stall boundary, not an invented tighter ceiling.
Record-cache reuse also checks the committed SQLite evidence revision, including
commits by another index instance; a failed revision read never authorizes cache
reuse. Search performs this revision check in its worker, closing the pre-commit
invalidation window while keeping the UI's result guard entirely in memory.
The navigation profiler reports flushed phase/count progress between measured
work; this feedback does not alter measurement scope, budgets or gate results.
The full visual runner's selected-image wait must also yield Python execution
between Qt event deliveries. Repeated `QTest.qWait` calls can starve a background
Python worker between filesystem operations and manufacture a timeout. The
v0.94 export diagnostic reproduced this with 366 source-file existence checks:
5.896 seconds under `qWait(40)` versus 0.004 seconds under `time.sleep(.04)`.
The corrected inspector wait keeps its original ten-second deadline and exact
result/failure checks. Instrumented diagnostics never qualify a release.
The same audit found three projections of one selected record/profile across
readiness, output health and preview. **Reviewed but not planned in this batch:**
sharing a per-assessment projection remains a potential risk-H optimization;
it was not the demonstrated timeout cause and needs exact-result equivalence
coverage before changing those shared services.

Do not replace the existing paged gallery with widgets for every record. Qt's
model/view guidance supports incremental `canFetchMore()`/`fetchMore()` for
large models, but the current measured 96-card gallery remains appropriate
until rendering or selection evidence justifies a model conversion.

### G. Bounded duplicate output does not bound all candidate evaluation —
complexity risk, medium

DUP-01 bounds accepted relations, but reviewed-distinct exact-hash buckets can
scan many prior members before finding an allowed edge, and visual routing can
collect and sort a dense candidate set before an accepted relation reaches the
output cap. The current ordinary profile is useful evidence but does not cover
adversarial same-band or all-reviewed-distinct inventories.

Add a candidate-evaluation budget and cancellation checkpoint independent of
accepted output count. A scope that exceeds the proven density bound should
return an honest **too dense / narrow the scope or similarity range** result
rather than appear hung or silently omit exact matches. Preserve exact-byte and
exact-pixel semantics when designing that limit.

### H. Other bounded algorithmic risks — complexity risk, medium

- cloud-conflict inventory compares each conflict-named sibling with every
  image in its folder; pre-index family prefixes per parent so the pass is
  linear in entries plus images;
- managed checkpoint lookups filter by job and rules fingerprints without a
  matching composite index; use `EXPLAIN QUERY PLAN` and representative row
  counts before adding one; and
- startup and refresh callbacks still include registry/file parsing on the Qt
  thread in a few paths; the UI-latency trace must attribute these rather than
  assuming all post-paint work is harmless.

## Target work model

```text
user input / startup event
          |
          v
Qt-thread command adapter -- validates scope, captures immutable generations
          |
          v
shared work gateway -- dedupe key, priority, CPU/I/O/GPU class, backpressure
          |
          +--> I/O / native-GIL-releasing thread lanes
          +--> measured pure-Python process lane (only where justified)
          +--> GPU lane
          |
          v
immutable result + source generations + progress/cancel/recovery outcome
          |
          v
short queued Qt-thread apply -- reject stale result, update bounded model/page
```

Threads remain the default for file, SQLite, subprocess, Pillow, and native
library work when measurement shows they keep the GUI responsive. A process
pool is an optimization boundary only for deterministic pure Python kernels
that are expensive enough to repay startup and serialization cost. Such jobs
must not receive live QObjects, SQLite connections, mutable AppState services,
or authority writers. Windows process-spawn, packaged-runtime startup,
cancellation, crash recovery, memory duplication, and result validation must be
part of the gate.

Do not add asyncio merely to obtain background execution. CollectiGen already
has a Qt event loop and predominantly local file/CPU workloads; a second event
loop would add integration complexity without correcting synchronous QWidget
construction, GIL-bound CPU work, missing backpressure, or repeated catalog
scans.

## Measurement and budgets

Use monotonic clocks and provenance-bound reports. A privacy-safe trace may
record only stable UI role/action IDs, cold/warm state, callback phase, active
job owner/resource, queue depth, pool active/limit counts, duration, event-loop
delay, query/file/process counts, cache hit/reuse, result count, and peak
materialized rows/cards. Never record paths, filenames, prompts, Tag values,
Descriptions, pixels, Metadata, Image Knowledge, or other Local Only content.

The existing roadmap budgets remain authoritative:

- visible feedback should reach the next event-loop opportunity;
- any repeatable Qt-thread stall of at least 250 ms is a finding;
- an ordinary local action taking at least one second must first return a usable
  shell with honest named progress; and
- `BUG-155` requires ordinary warm navigation handlers below 200 ms.

Add tighter action-specific p50/p95 budgets only after stable cold and warm
baselines. Report UI-thread work separately from time waiting for background
completion. End-to-end throughput cannot excuse a blocked event loop, and a
fast synthetic no-op cannot excuse work duplication under contention.

Recommended instrumentation:

- a development/test-only UI action span with stable role and phase IDs;
- an event-loop delay sentinel posted from outside the GUI thread and observed
  on the GUI thread, with bounded samples rather than verbose logs;
- shared-gateway queue/admission/completion counters and bounded diagnostic
  snapshots;
- SQLite statement/query-plan and filesystem/subprocess counters in synthetic
  fixtures; and
- source, runner, dependency, application-version, Git-revision, and environment
  fingerprints on every persisted performance report.

Qt's `QElapsedTimer` uses a monotonic clock and is appropriate for Qt-side
intervals. Python's `time.perf_counter()` remains suitable for core/profile
code. Do not use wall-clock timestamps to enforce latency budgets.

## Required regression gates

### Journey evidence and report composition

The 2026-09-04 [workflow efficiency audit](WORKFLOW_EFFICIENCY_AUDIT.md)
distinguishes the completed performance baseline from remaining journey and
evidence-composition work under `UX-01`/`PERF-01`. Retain existing correctness,
cache, recovery, and cancellation assertions. A generic profiler completion
must not imply that unmeasured latency or workflow coverage passed.

- Reports consumed as performance gates name each required check, measured
  value and unit, applicable limit, sample count, scale, environment, and
  pass/fail or explicitly not-measured/not-applicable outcome. Required missing
  or failed checks fail the gate. Apply the existing responsiveness limits;
  tighter p50/p95 ceilings need repeated cold/warm baselines and a reason.
- Compose existing full and focused evidence explicitly. The large-library QA
  preset's pure-rule microprofile does not replace the coordinated
  `--aut04-only` gate; the full visual matrix does not include the separate
  `--training-candidate-plan` matrix. Declare the relevant required scopes and
  reject missing, failed, or stale reports instead of requiring every runner
  to contain every feature.
- Add bounded input-driven journeys for search/selection, remaining-exception
  review, correction and return, training preparation, and interruption. Record
  input-to-feedback and usable-result times, event-loop gaps, work/row bounds,
  and human interventions under manual and authorized automated policies. Use
  the audit's synthetic journey charter and existing Qt tests/services.
- Compare relevant source, runner, dependency/environment, and feature scope
  identities when consuming evidence. Preserve Git revision as provenance;
  unrelated documentation-only commits should not by themselves invalidate
  unchanged application evidence. Historical evidence remains labelled and
  cannot silently satisfy a changed candidate's gate.
- Run affected journeys during development and compose the complete required
  set at `QA-02`. Do not add telemetry, inspect private usage, or turn every
  local edit into a full application/release run.

The v0.89 private-alpha slice adds `tools/workflow_evidence.py`. Declare each
required scope with `--required-scope` and supply its JSON as
`--report SCOPE=PATH`; `--output-json PATH` retains the composition result.
Supported scopes are `full_visual`, `training_candidate`, `navigation`,
`large_scale` and `aut04`. The large profiler now emits schema-v2 named checks
and exits nonzero when a required bound fails. Its background completion
durations do not masquerade as GUI stalls. The focused training UI tests also
drive candidate search, paging, direct finding jumps and override return at
10,000 and 20,000 candidates, asserting 100-row and one-preview bounds. Those
checks covered the v0.89 candidate-review journey; the next slice adds the
cross-workspace handoff and incremental editor return described below.

The v0.90 `tools/Profile-TrainingJourney.py --output <new-directory>` gate runs
14 declared synthetic checks and emits `training-journey.json`. Add it to the
composer as required scope `training_journey`. Two linked UI legs exercise the
real indexed Dataset stage/search/selection/planning route and the canonical
Image Knowledge-only save → incremental return → existing draft → ready package
preview route. Modal text inputs and environmental callbacks are supplied by
the test; the source save, refresh, draft store and package services stay real.
The gate records input-to-progress (<250 ms) and search-to-usable-result
(<1,000 ms), plus automated journey durations separately from interaction
latency. Exact 10,000/20,000-candidate tests enforce 100 rows, one preview,
retained page/draft, linear split-group reuse and only one changed source read.
Cancellation, late/stale deliveries, shared-context changes, typed findings and
explicit discard are required checks. Test-module hashes join source, runner
and runtime identity; skipped, missing, duplicate, failed, stale or over-budget
evidence cannot pass. Full visual/navigation/scale/AUT-04 gates remain separate.
Human decision burden and complete-library throughput are not measured by this
synthetic gate; broader automation/exception journeys remain under `UX-01`.

### Static architecture checks

- reject new direct page-level `QThreadPool.start()`, raw worker-thread, or
  executor use outside an explicit gateway/approved bounded adapter allowlist;
- reject filesystem, subprocess, SQLite, image decode, or registry reload calls
  in known UI navigation/filter/selection handlers unless an action-specific
  budgeted exception is documented; and
- require every non-trivial job to declare resource, dedupe, cancellation,
  freshness, progress, and shutdown behavior.

### Whole-application responsiveness

- stable cold and warm top-level page and representative inner-tab transitions
  at 10,000 and 20,000 synthetic image records;
- representative menus, selectors, search, filter, sort, paging, selection,
  inspector switching, editor handoffs, save/refresh, and back/forward paths;
- the same interaction set while duplicate comparison, thumbnails, content
  safety, Dataset filtering, and one I/O job contend; and
- pass/fail on UI-thread blocked intervals and next-event-loop feedback, not
  only total action duration.

### Scheduler and lifecycle

- a request storm proves bounded queued threads, queue depth, and retained job
  history;
- matching work deduplicates across pages while distinct jobs obey one combined
  resource budget;
- visible work receives priority without corrupting or abandoning an admitted
  transaction; and
- cancel, detach, navigation, and close cannot publish a late result or write,
  and restart retains only explicitly recoverable work.

### Cache and query scale

- update 10,000 changed cached records with realistic Tags per image and assert
  no per-record complete `records_by_path()` load or per-Tag full validated-row
  scan;
- repeated 10,000-record Dataset typeahead/filter and 100 Ingest pager or
  selection updates reuse one normalized projection and keep every Qt-thread
  slice below the roadmap threshold;
- checkpoint queries at 10,000 and 20,000 rows record an expected query plan and
  bounded cold/warm time; and
- a 10,000-image flat cloud-conflict fixture demonstrates near-linear candidate
  routing without hydrating file content.

### DUP-01 adversarial scale

- same-band perceptual hashes, large exact-hash buckets, and current-content
  reviewed-distinct decisions must obey candidate, cancellation-latency, time,
  and memory bounds at 10,000 records; and
- profiler pass/fail must include explicit budgets, not correctness and cache
  reuse alone.

Performance timing gates are environment-sensitive. Use generous regression
ceilings, repeated samples, and operation-count/complexity assertions together.
A single overloaded CI runner may invalidate a timing sample, but it must not
turn a failed query-count, blocked-thread, stale-result, or materialization bound
into a pass.

## New-feature review checklist

Before merging a feature that adds work or a high-cardinality view, answer all
of these in its design or tests:

- What is the maximum ordinary and scale-fixture scope?
- Which work runs on the Qt thread, and what is its p95 slice budget?
- Which shared resource lane admits the rest, with what key and priority?
- Does cancellation stop work, detach only the observer, or preserve a durable
  transaction? Where is the next safe checkpoint?
- Which immutable authority and cache generations does the request consume, and
  how is a stale result rejected?
- What prevents repeated full scans, sorts, parsing, subprocess launches,
  widgets-per-record, and unbounded result materialization?
- What does cold, warm, changed-one, interrupted, contention, unavailable/shared
  storage, and shutdown behavior look like?
- Which synthetic profile and focused regression enforce the answer?

## Authoritative research basis

- [Qt: Threads and QObjects](https://doc.qt.io/qt-6/threads-qobject.html) — GUI
  objects remain on the main thread; cross-thread results should use queued
  event delivery.
- [Qt for Python: QThreadPool](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThreadPool.html)
  — global-pool defaults, worker limits, active counts, and low-level ownership.
- [Qt: QCoreApplication](https://doc.qt.io/qt-6/qcoreapplication.html#processEvents)
  — manual `processEvents()` is discouraged in favor of returning to the normal
  event loop or moving long operations out of the GUI thread.
- [Qt: QAbstractItemModel](https://doc.qt.io/qt-6/qabstractitemmodel.html) and
  [model/view performance guidance](https://doc.qt.io/qt-6/model-view-programming.html#performance-optimization-for-large-amounts-of-data)
  — models are GUI-thread objects, background results must be queued, and large
  datasets may populate incrementally with `canFetchMore()`/`fetchMore()`.
- [Qt: QElapsedTimer](https://doc.qt.io/qt-6/qelapsedtimer.html) — monotonic
  interval measurement.
- [Python 3.13: threading and the GIL](https://docs.python.org/3.13/library/threading.html#gil-and-performance-considerations)
  — threads overlap I/O, while pure Python CPU work does not gain ordinary
  multicore bytecode execution under the default GIL build.
- [Python 3.13: concurrent futures](https://docs.python.org/3.13/library/concurrent.futures.html#processpoolexecutor)
  — processes bypass the GIL but require picklable inputs/results and an
  importable main module.


## 2026-09-10 duplicate-refresh follow-up

`BUG-208` / `PERF-01`: the user requested further performance optimization
following positive ongoing app testing. Profiling used only synthetic Tags,
findings and cached image records; no private collection was inspected.

A nested System Knowledge refresh now defers both intermediate pending-Tag
renders. If related calculation fails, stale related suggestions and their
actions are cleared and current direct findings render before the error
propagates. The existing related-suggestion refresh publishes the single final
list, preserving selection, focus and scroll through the shared chip surface.
Description rendering and current conflict/identity review still occur. The
same final-render rule applies to ordinary suggestion refresh. Tag Details
uses a selected combo item's stable category ID only when it still exists
and its path label matches the active category authority; nonempty
edited text still uses the existing category-name resolver, and an empty combo
performs no search. Selected identity is no longer replaced by another category
that happens to have the same label.

In the 20,000-Tag / 56-confirmed-Tag / seven-pending-finding /
10,000-cached-image synthetic flow, profiling shows three pending renders
reduced to one and six conflict checks reduced to four. An uninstrumented
comparison measured source-editor refresh at 91.98 ms before and 85.86 ms after.
Category-name searches in the profiled flow dropped from 54 to two.
Save/return and background completion still vary with GC; the measured complete
flow was 4.65 s before and 4.96 s after, with maximum event gaps of 375 ms and
507 ms respectively. These samples establish less duplicate editor work, not
an end-to-end speedup or a passed 250 ms whole-flow budget. The profiling run's
instrumented wall times are not budget evidence.

The baseline report/runner are retained under
`.tmp/perf-followup-baseline/.tmp/complete-flow/`; candidate reports/runner are
under `.tmp/perf-followup/.tmp/render-reuse/`. Reports record source and runner
fingerprints. Regression checks assert one final pending render for nested
and ordinary refresh, retained selected findings, and zero name searches for
100 reads of a selected category, with typed/empty/unknown text and replaced
category authority coverage.

The record-layout experiment was rejected: compact sensitivity/ordering/Tag
records reduced memory and save time, but moved collection into longer
background-refresh pauses (roughly 0.53–0.64 s). No slotted-record, global GC,
canonical-index or persistence changes are included. The remaining background
workspace/GC finding stays with BUG-208 rather than becoming a new backlog.

Product fit: faster image and Tag correction reuses the shared pending-Tag
surface and category chooser. Confirmed Image Knowledge, unsaved descriptions,
verified storage, exact source checks and recovery retain their authority.

## 2026-09-10 TRN-04 completion and snapshot ownership review

The user requires BUG-208 to be resolved before TRN-04 closes. This supersedes
the earlier option to accept the training milestone with editor latency open.
The 250 ms responsiveness bound remains unchanged. Native training evidence
does not qualify editor responsiveness or complete the remaining application gate.

The safe candidate defers unused Tag-chip state/removal controls and limits
workspace relationship projection roundtrips to canonical owners. The constraint
projection uses endpoint IDs and needs no name-index rebuild. Mixed-owner tests
compare against a full serialization oracle, preserve unrelated inline facts and
unknown provenance, and show only five owner conversions among 2,000 unrelated
Tags. The existing 118 workspace/relationship checks pass. This is a reduction
in redundant work, not a full-flow latency pass.

Five predeclared populated-editor measurements before/after the chip change
remove 230 widgets (1,170 to 940), reduce median construction from 156.83 to
143.86 ms and the slowest sample from 204.43 to 156.97 ms. The 39-test editor
module passes with the original opening assertion. Retain the earlier 319.49 ms
full-checkpoint failure and all previous failures; these smaller probes do not
replace the pending full gate or prove why its timing varied.

The synthetic 20,000-Tag / 10,000-cached-image flow still exposes long collector
pauses. Full reload can overlap 80,000 TagRecord objects: live authority, the old
staged workspace, the new detached database and its new staged copy. A generation-2
scan of the live graphs can exceed 400 ms while collecting zero objects.

| Experiment | Complete flow | Maximum event gap | Disposition |
| --- | --- | --- | --- |
| Chip candidate, flow31 | 5.28 s | 546 ms | Latency remains open |
| Scoped projection candidate, flow35 | 5.11 s | 456 ms | Exploratory; briefly overlapped focused tests |
| Projection plus palette sort, flow36 | 5.06 s | 859 ms | Sort experiment rejected |
| Verified-create workspace rebase, flow39 | 2.29 s | 290 ms | Experimental; ownership contract incomplete |
| Rebase plus palette sort, flow40 | 2.45 s | 368 ms | Still fails; sort experiment rejected |

Evidence: `.tmp/trn-04-completion/chip-controls-29/`, `bug208-flow-31.log`,
`workspace-projections-35.log`, and the corresponding isolated runners/reports
under `.tmp/q19/.tmp/bug208-flow-31/`, `bug208-flow-35/`, `bug208-flow-36/`,
`bug208-flow-39/` and `bug208-flow-40/`. The corrected allocation diagnostic is
`bug208-graphs-34`; diagnostic 33 failed its observer and is not valid graph
evidence. Instrumented timings are not budget evidence. The rebase source and
its hashes are retained in `.tmp/trn-04-completion/rebase-experiment-41/` and
are not integrated into the application candidate.

### Proposed next boundary: explicit snapshot ownership

**Authorized by the user on 2026-09-10.** This continuation extends the
existing PERF-01/BUG-208 owner to explicit prepared/active/retired snapshot
ownership and verified per-record updates. A candidate cannot mutate shared
staged records before adoption. Adoption must recheck the exact source bytes,
predecessor identity/generation, clean state and history, then transfer ownership
once; stale callbacks and retired snapshots must reject edits, undo/redo and
save. Failure preserves the predecessor, draft, selection and recovery state.
Sharing mutable live TagRecords with staged records is prohibited. If safe
transfer cannot cover a consumer, use an immutable baseline with explicit
clone-on-first-write overlays, rather than implicit sharing.

First qualify the measured create/save/return path; then cover edits, renames,
relationship/category changes and deliberate full-reload fallback. Incremental
results must match independently full-reloaded alias, semantic, modifier,
constraint, category-anchor and palette authorities. Unexpected source files,
identities, removal/merge changes or unsupported projections fall back without
partial adoption. Preserve exact unknown fields, serialized write receipts,
backup/read-back/rollback and Image Knowledge review authority. Keep the
existing verified writer until any replacement independently passes its gates.

Acceptance requires cold and repeated 20,000-Tag flows below the existing
250 ms event-gap bound, bounded live-object growth, no full-vocabulary copies
for the qualified single-record path, stale/fault/undo/retry/shutdown tests,
affected 1080p views and the outstanding complete application checkpoint.
Keep the required normal-app review explicit. Do not resolve BUG-208 or close
TRN-04 from the promising prototype timings alone.

Product fit: make repeated image and Tag correction fast through the shared
editor, canonical knowledge services and workspace, preserving user-controlled
automation, staged edits, exact saved evidence and recovery.


### Authorized implementation progress: ownership and allocation qualification

The isolated implementation now transfers a clean staged workspace after a
verified plain Tag creation. Prepared snapshots permit trusted derived-view
reads; only the active owner may mutate, undo/redo or save. Activation checks
source bytes, predecessor generation/state, clean history and distinct maps,
then retires the predecessor. Stale results use the full saved-authority reload.
Live Tag records remain separate from staged records. Session-owned record
references must not be mutated outside the session API; the lifecycle is not
an assertion that every exposed Python object is intrinsically immutable.

Review found and corrected a stale-construction hole: a supplied registry could
have loaded old content before the constructor recorded newer disk bytes. Fast
rebase eligibility now requires actual load receipts for Tags, relationships,
Category/Pattern user and default files, and Foundation modifiers/concepts.
Missing or mismatched receipts disable rebase. Pattern loading now records the
same exact fingerprints already available on the other authorities. Seventeen
lifecycle/oracle checks cover this boundary, mutation during preparation,
activation races, single use, retired access, undo/redo/save and complex inline
identity/relationship/category-anchor parity with a full reload. Integrated
save/UI checks passed 50 tests before the added source-receipt guards.

The adjacent BUG-068 filter correction also preserves bounded row insertion:
shared query/category/order matching keeps a new nonmatching Tag out of the
list without resetting it. The existing no-reset gate exposed an over-broad
refresh in the first correction. All 34 affected creation checks passed after
reconciling these requirements (`filtered-row-46.log`).

The complete-flow performance gate is still **open**. All measurements below
retain the original 250 ms bound; successful isolated samples are not closure.

| Follow-up | Evidence and disposition |
| --- | --- |
| Guarded lifecycle, flow49 | Three in-process samples failed; retained failed pytest frames can affect later samples, so fresh processes were added |
| Fresh-process baseline50 | First-save gaps 266–283 ms; repeat gaps 116–125 ms; all three sequences fail |
| Compact Tag/Sensitivity/Ordering records, layout50 | First gaps 115–117 ms; repeat gaps 241/247/251 ms; two sequences pass and one fails; candidate only |
| Compact frozen endpoints, layout51 | Repeat gaps 234/245/326 ms; no reliable improvement; restored exact original endpoint source |
| Native Qt event loop, flow53 | Replaced harness polling sleeps with a bounded native event loop; repeat gaps 228/229/298 ms; one sequence still fails |
| Incremental Tag JSON decoding, flow55 | Three fresh processes with six consecutive saves each; 16 of 18 flows below 250 ms, later failures 270/277 ms; still unqualified |

The loader candidate uses the standard JSON decoder for root keys and each
value, converting one top-level Tag entry at a time. This avoids retaining a
complete raw Tag array while building a second typed collection. The ordinary
JSON format, verified writer and backups/read-back/recovery remain intact.
Oracle checks cover nested unknown data, malformed/trailing JSON, last-key and
stable-ID behavior, failed-load authority preservation, exact bytes and saved
roundtrips. Review also corrected retention of a superseded duplicate `tags`
array; weak-reference checks ensure its typed records are released before the
replacement is decoded. These are correctness checks, not a latency waiver.

Evidence is retained under `.tmp/trn-04-completion/` (`snapshot-integration-48.log`,
`stream-load-54.log`, `stream-load-56.log`) and `.tmp/q19/.tmp/` (`bug208-flow-49`,
`bug208-layout-50`, `bug208-layout-51`, `bug208-gc-site-52`,
`bug208-native-loop-53`, `bug208-stream-55`). No global collector policy was
changed. The next bounded candidate reduces empty-container allocation only
inside detached staged records, with materialization before edits and explicit
history/live isolation checks. TRN-04 and BUG-208 remain open until final
integration, full-flow qualification and the existing review gates pass.

### Verified-create adoption and qualified complete flows

The shared-empty staged-record candidate passed 122 integrated correctness
checks, including independent writable copies, history and live isolation.
Its first complete-flow sample still reached 280 ms. A diagnostic located the
remaining collector scans while constructing a new full live Tag collection;
those failed timings remain retained in `bug208-qualified-62-sample0.log` and
`flow-gc-63.json`. No collector settings or responsiveness limits changed.

The integrated plain-create path now returns only a verified immutable save
receipt from the worker. On the owner thread it builds a private database map
with one new Tag and the same unchanged live records. Existing canonical
services read those unchanged records without mutating them; only the new Tag
receives inherited ordering. No live records cross the save-worker boundary,
and mutable live records remain separate from staged workspace records.
Preparation yields between canonical-service stages and every 256 palette
entries. The UI drains steps for an 8 ms batch budget, then schedules the next
batch through an owned timer. Each individual step still contributes to the
whole-flow event-gap gate. Completion, failure and shutdown dispose the timer
and generator. Exact disk/source receipts and live map/revision are checked
before preparation and again before adoption. Existing verified storage,
backup, read-back, rollback and conservative reload paths remain in use.

A synchronous first prototype reduced total flow time but reached 489 ms in
one UI callback (`bug208-delta-64.log`); it was rejected. The bounded candidate
then passed six flows (`bug208-delta-65.log`). After cleanup, source guard and
asynchronous test corrections, 51 UI/save checks passed in 22.67 s
(`bug208-adoption-integration-68.log`). Twelve independent adoption tests passed
in 0.76 s, covering full-reload alias/semantic parity, unknown fields, unchanged
record identity, separate maps, stale sources before/after queued phases and
abandoned-candidate isolation. Current record-copy support is for the three
slotted dataclasses; future subclasses with extra dynamic state need an
explicit copy contract. Shared empty containers enforce ordinary supported
operations, not arbitrary Python base-descriptor bypasses.

Frozen-source qualification `snapshot-qualification-69/result.json` contains
three fresh processes, six complete flows each, with unchanged before/after
source fingerprints. All 18 flows passed the original 250 ms bound:

| Sample | Maximum UI pause | Complete flow range |
| --- | --- | --- |
| 0 | 188.35 ms | 1.37–1.65 s |
| 1 | 180.33 ms | 1.38–1.59 s |
| 2 | 186.78 ms | 1.40–1.61 s |

Each flow uses 20,000 Tags, 56 confirmed image Tags, seven pending findings and
10,000 cached image records. It preserves the unsaved image description and
source annotation, performs no image-library scan or sidecar write, reuses
unchanged live record identity and retires the replaced staged predecessor.
The measured complete path improves from the retained 5.28 s baseline to
1.37–1.65 s; timings describe this generated fixture and environment only.

Integration receipt `snapshot-integration-70/receipt.json` records exact file
copies and confirms 32 unrelated dirty paths were preserved. Full application,
affected supported-1080p visual and required normal-app review gates remain
open. BUG-208 and TRN-04 remain open until those gates and final reconciliation
pass. The version and release state are unchanged; no alpha is published.

The integrated snapshot source also passes the six-flow gate inside complete
checkpoint `b3f4837c2bb4`: maximum event gap 171.36 ms, complete flows
1.36–1.55 s, with every predecessor retired and unchanged live identity retained.
Its 223 passing modules do not constitute a complete application pass: the gate
then detected normalized line endings in the isolated trainer source closure.
The main source still matches all 43 native qualification hashes; exact copying
corrected the candidate, and all four distribution-asset/encoding checks pass.
Checkpoint `56c7e6b0d540` separately retains the earlier tokenizer text-scan
false positive. The encoding guard now requires the exact pinned byte-vocabulary
hashes instead of treating those tokenizer keys as prose. No tokenizer bytes,
training profile or responsiveness threshold changed.

Fresh full visual run `final-visual-80` then exposed a 360-pixel Ingest Summary
viewport with 386-pixel contents after the persistent-pane baseline update.
This supported-1080p layout correction remains with `BUG-215` / `UX-01`, and
blocks the joined application gate without changing snapshot ownership scope.
All run paths above are under `.tmp/trn-04-completion/`, except checkpoint
reports under `.tmp/q70/.tmp/test-checkpoints/`. Full visual, complete application
and normal-app review still must finish before BUG-208 or TRN-04 closes.

Final visual qualification `final-visual-89/report.json` now passes all 193
expected views with zero layout or inventory findings in 347.907 seconds.
The application/runner fingerprint remains unchanged after capture. Windows
offscreen captures explicitly register Segoe UI regular/bold fonts, verify
ordinary glyph support and record font hashes; the earlier fontless captures
are not typography evidence. Selection fixtures wait for matching selected,
record and report identities before testing their Summary. Phase checkpoints
retain completed captures and rendering provenance if a later phase fails.
The native header checker uses the active Qt style's margin; a regression
accepts ResizeToContents and still rejects a deliberately clipped header.
The earlier four one-pixel padding warnings remain in `final-visual-86`.

The final matrix also verifies the BUG-215 Ingest wrapping and both galleries'
viewport resize corrections. Twenty-five focused tests preserve wrapped-text
height, card identities, selections and persistent Summary choices. Inspected
editor/new-Tag, category, Ingest/Dataset and training-plan captures are readable
at their supported sizes. Complete automated and required normal-app gates
remain open; the successful visual pass does not close BUG-208 or TRN-04.

### Constructor headroom continuation — 2026-09-10

Complete checkpoint `77eea41b9721` retained an 86-module pass followed by a
272.929 ms populated-editor constructor against the original 250 ms bound.
The other 38 checks passed. `editor-constructor-106` profiles that same original
module context: the editor creates 940 child widgets, scans every Tag for
category anchors, and refreshes the character panel three times. Profiled time
includes instrumentation overhead and is diagnostic evidence only.

The correction uses the already-published identity index to find candidate
category anchors, then applies the unchanged exhaustive exact-name/category
rule to those candidates. Ambiguous canonical names, aliases and cross-category
matches retain their prior meaning; category edits are read afresh and Tag
publication updates the shared index. No per-editor anchor cache is added.
The constructor omits two intermediate character renders and retains the
complete synchronous refresh after findings are populated. All first-frame
controls and the 56 confirmed / 7 pending / 80 available Tags remain present.

All 65 affected knowledge/editor and 21 layout/character tests pass. The new
oracle rejects a full Tag scan and compares ambiguous, aliased, cross-category
and edited inputs with the exhaustive rule. `editor-constructor-108/result.json`
records three fresh complete 39-test module passes with stable source hashes:
186.638, 169.953 and 169.925 ms. No threshold changed. Fresh complete-flow,
visual and full-checkpoint gates plus the required normal-app review remain
open; the earlier readable visual matrix predates this constructor change.
Product fit: make Image Knowledge editing faster through shared identity and
editor services while preserving visible facts, user edits and recovery.

The frozen `final-source-110` continuation passes all 18 fresh complete flows
in `snapshot-qualification-110/result.json`: 1.548–1.802 seconds per edit and
238.113 ms maximum event gap. The refreshed `final-visual-111/report.json`
passes all 193 expected views with no layout or inventory issues in 429.133
seconds. Its unchanged fingerprint is
`fb385df3fdc0691133a84c111468bc8b1139cc335065c9699fc1a7bc76daf9de`;
the character and Tag-editing captures were inspected. The exact public-source
overlay review passes 305 owned / 299 public files with no findings.

Complete checkpoint `f536f2bae1cd` passed 179 modules, including all 39 image
interaction checks and 103 Knowledge workbench cases, before a native Qt crash
in Setup test teardown. Diagnostic `setup-teardown-113.log` reproduces it after
the autosave behavior assertion passes: the test scope independently deletes
parented combo popups and menus, then crashes deleting their Knowledge page.
The test helper now discovers only new parentless ownership roots and lets Qt
destroy each child tree. `scope.show(dialog)` explicitly admits parented dialogs;
pre-existing owners and unregistered lazy popups remain untouched. The root-only
correction passes all 151 original Setup cases (`setup-scope-115.log`); the final
helper, including explicit parented-dialog ownership, passes all 155 combined
helper/Setup cases (`qt-scope-116.log`). Full-checkpoint qualification continues. This is a test
lifecycle correction, not evidence of an application teardown defect. The full
checkpoint and consolidated normal-app review remain open.

### Repeated-creation allocation headroom — 2026-09-10

Complete checkpoint `f68bb247321b` passed 217 modules, including the constructor,
Knowledge workbench and all 151 Setup cases, then retained a 278.524 ms pause
in the fifth of six 20,000-Tag / 10,000-cached-image creation flows. All ownership,
draft, source-annotation and no-sidecar-write assertions passed. The original
250 ms limit remains unchanged. Diagnostic traces 121 and 126 identify full
ownership-index rebuilding, temporary category sort keys, duplicate palette
rendering and per-name palette allocations as collection pressure; instrumented
timings are diagnostic evidence only.

The guarded plain-create path now copies the published ownership maps, extends
only the verified new record and detaches mutable conflict sets. Canonical alias
authority, display precedence, conflicts and revision checks retain the complete
rebuild semantics; other mutations retain the existing rebuild. Stable sorting
passes preserve category and palette ordering, including ties. The palette keeps
the first exact-name owner directly and allocates an extra list only for repeated
names, preserving every ambiguous match. Empty alias records avoid unnecessary
containers. Image Data renders the final refreshed palette once. No process-wide
GC policy or verified JSON writer was changed.

Focused checks pass: 109 adoption/category checks, 79 projection/editor checks,
four expanded canonical-alias cases and 99 final palette/identity/adoption checks.
Oracles compare index results and ambiguous/tied ordering with the prior complete
algorithms; live-state isolation and selected pending Tags remain covered.
Five fresh processes on source 124 passed 30 flows but left a 232.034 ms maximum
pause, motivating the traced palette allocation correction. Final source 129
retains all 212 qualified trainer source/asset hash checks. On that source,
`snapshot-qualification-130/result.json` passes all 30 complete flows in five
fresh processes with stable before/after fingerprints: 1.439–1.732 seconds per
flow and 208.274 ms maximum pause. Independent semantic review found no material
correctness issue. Visual and full-checkpoint evidence must pass before the
normal-app review.
Product fit: accelerate repeated Image Knowledge corrections through shared
indexes and editors while preserving user drafts, identity authority and recovery.

The refreshed `final-visual-131/report.json` passes all 193 expected views with
zero layout or inventory issues in 450.352 seconds. The palette, new-Tag controls
and populated character panel were inspected directly. The complete checkpoint
and consolidated normal-app review remain open.

### Constructor styling and unfiltered palette follow-up — 2026-09-10

Full checkpoint `d7bf60046e17` passed 86 modules, then retained a 260.035 ms
populated-editor opening against the unchanged 250 ms limit; its other 39
checks passed. Diagnostic 136 confirms the expected single final refreshes
and first-frame content. Its instrumented profile attributes 48 ms to the
20,000-entry generic palette filter and 63 ms to 144 stylesheet applications;
these instrumented values are diagnostic, not acceptance timings. The ordinary
shared All view now skips irrelevant per-entry filter predicates while retaining
exact ordering, total count and current present-Tag membership. A 24-case oracle
covers override modes, categories, queries, conflict modes, favorites and recents,
each across three changing image memberships. All 24 cases pass. Chip styling
was reviewed with an equivalent 143-chip synthetic tree: moving initial style
application before child construction saved about 5 ms, insufficient to justify
another source change. `editor-constructor-139/result.json` passes three fresh
complete 64-case editor modules with unchanged source hashes and opening times
208.106, 185.096 and 210.770 ms. Complete-flow, visual, full-checkpoint and required
normal-app qualification remain open.

Frozen source 140 retains all 212 qualified trainer hashes. The subsequent
`snapshot-qualification-141/result.json` passes 30 complete flows across five
fresh processes with stable before/after fingerprints: 1.581–1.855 seconds and
215.195 ms maximum pause, against the unchanged 250 ms limit.

The refreshed visual run 142 stopped at 22 captures when a generated Ingest
fixture read `current_record.annotation` before inspection completed. Its old
loop only polled whether any report existed and used Qt waits that could starve
Python worker progress. The visual-only correction waits for the exact selected
path, matching record/report and an idle inspection task, yielding Python time
between Qt event deliveries. Timeout raises a diagnostic state instead of
continuing with missing/stale data; the .20-second selection assertion remains
unchanged. Five Qt helper checks pass, including a delayed-worker/stale-record
regression. This does not establish an application defect. Failed visual evidence
is retained; application source and constructor/flow evidence are unchanged.

The corrected visual runner passes all 193 expected views in
`final-visual-145/report.json`, with zero layout/inventory issues in 462.097
seconds. The affected palette capture was inspected. Source fingerprint:
`72aa4bda9ad5977126f95eb3003559062ee50d70b469185c0e8ce2a0e8692a7d`;
runner SHA-256: `3514845a46fa33425ed4c7d41aa9e245bfde361b718e4e2fe8473f42e257e1e9`.
Complete-suite and normal-app review remain open.


## Full checkpoint editor and package evidence — 2026-09-11

Checkpoint `287d6e0d4292` passes the 64-case editor module and all six complete
Tag-creation flows: 1.462–1.720 seconds, with a 185.471 ms maximum pause against
the unchanged 250 ms bound. Knowledge Workbench (103 checks) and Setup (151)
also pass. This is current integrated evidence for both BUG-208 timing gates;
normal-app review and the complete-suite gate remain open.

The generated 10,000-image package check passes in 1119.26 seconds. Retained
`.tmp/trn-04-completion/scale-148-timings.json` records 273.30 seconds planning,
159.85 seconds preview, 643.33 seconds applying, and 16.11 seconds cancellation
verification. This establishes bounded functional behavior, not acceptable
interactive speed. Bulk package throughput/cancellation latency remains with
PERF-01; it is not silently closed by this run. Source binding for a separate
full-catalog tokenizer prerequisite stopped the suite after 321 passing modules;
see the [qualification correction](TRAINING_RUNTIME_QUALIFICATION.md#full-catalog-tokenizer-source-binding--2026-09-11).
The correction changes no editor, UI fixture or visual-runner input, so visual145
and the constructor/flow evidence remain valid for their tested boundaries.


## Complete application checkpoint passed — 2026-09-11

Checkpoint `.tmp/q70/.tmp/test-checkpoints/97ab305a9db8/report.json` passes all
354 canonical test modules, all structural checks and exact before/after source
stability. Both full-catalog tokenizer preparations and source-tree rejection
regressions pass. The editor's 64-case module passes; the six complete editing
flows take 1.554–1.786 seconds with a 195.402 ms maximum pause (unchanged 250 ms
bound). The generated 10,000-image package/recovery module passes in 1117.217
seconds, with a 13.982-second cancellation check; PERF-01 retains the throughput
follow-up. Aggregate receipts are retained as `flow-156-timings.json`,
`scale-156-timings.json` and `complete-checkpoint-162.json` under
`.tmp/trn-04-completion/`.

Visual145, constructor139, flow141 and exact GPU/portable evidence remain valid
for their tested boundaries; all 212 qualified source/asset hash checks passed
on freeze155 and no application code changed afterward. Current main differs
from the frozen test source only in owned documentation/agent-policy edits;
these receive deterministic documentation checks and explicit source comparison,
not a new full suite. Consolidated normal-app review remains required before
closing BUG-208/TRN-04 and making the authorized local commit. This does not
close other C1 ownership or qualify/publish an alpha package.

## C1-C3 package profiling — 2026-09-11

The reusable private `tools/profile_training_package.py` runner generates its
own image/sidecar fixtures and measures ordinary, cProfile and tracemalloc runs
separately. It records source/runner/runtime identity and refuses to overwrite
evidence. Its 100-pair baseline found 1,200 caption projections across four
candidate-plan constructions. Candidate planning now supplies one request-local
projection to readiness and TXT health, reducing that count to 400. Missing or
unreadable TXT no longer triggers a projection just to report its absence.
Every new request still recomputes from the current record, knowledge and profile;
source hashing, package verification, stale guards and recovery are unchanged.

The single ordinary 100-pair comparison improves from 8.510 to 7.461 seconds;
candidate revalidation falls from 3.556 to 2.458 seconds. The separate traced
peaks remain approximately 14.55 MB; no memory improvement is claimed. Baseline
`baseline-100-final.json` predates the optimization and records synthetic input
identity but lacks the later runner's code fingerprint. The after report binds
its source, and `docstring-evidence-reconciliation.json` proves the subsequent
health-service edit changed only its parameter documentation. These limitations
are retained under `.tmp/training-package-profile/` and `.tmp/c1-c3-review/`.

The unchanged real 10,000-pair correctness/cancellation/recovery gate passes in
797.194 seconds, versus the earlier 1,117.217-second checkpoint. Fresh phases:
201.769 seconds planning, 95.214 preview and 466.705 apply. Verification reaches
the same 64th cancellation callback in 14.166 seconds, so cancellation latency
has not improved. Truncated-caption rejection preserves the package and prevents
execution preparation. The joined 10,000-record UI projection also passes in
2.374 seconds, including a 47 ms preview interaction; native execution is stubbed
in that separate UI test. Both results are recorded in
`.tmp/c1-c3-review/scale-and-joined.xml` (two checks, 800.61 seconds total).

This is a measured reduction in redundant package work, not a claim of fast
large-dataset preparation or GPU throughput. The old 720.30-second preparation
and 1,186.66-second joined receipts do not contain a Setup/training breakdown;
the additional measurements below retain that distinction.

The private `tools/profile_training_execution_phases.py` utility now measures
the retained generated four-image, four-step qualification with canonical
Setup, readiness, execution and result services. The first existing-software
adoption records 473.569 seconds of Setup health. Its 141.675-second native
process total includes verification helpers, overlapping the separately
recorded 69.306 seconds of owned-input verification; do not add those values or
interpret the native total as only the primary health process. This is
existing-software adoption, not a managed installation
or download benchmark. The driver then failed at resource saving because its
new output folder was absent; this is retained as failed evidence in
`.tmp/c1-c3-review/execution-phase-01/`, not a successful training result.
The corrected continuation uses a fresh output workspace and revalidates the
retained health through canonical resource saving. It keeps the failed report
immutable, records the recovery-journal append, and reports prior and current
source identities separately without claiming a reconstructed old core
fingerprint.

The continuation in `execution-phase-02/` completes and registers the verified
LoRA at step 4 in 714.951 seconds, with 1,203,335,496 bytes of new disk use
(not a RAM measurement). Fresh inclusive phases are 78.508 seconds resource
saving, 21.748 resource resolution, 243.008 workflow preparation, and 157.069
result finishing. Result verification occurs inside registration, so nested
phase totals must not be added. The original profiler incorrectly grouped
three verification helpers into its 189.151-second training-process total.
`phase-profile-interpretation.json` binds that immutable report and records the
correction. A filesystem-timestamp proxy from the running event to the worker's
final result write is approximately 111.4 seconds, including startup, model
loading, training and saving; it omits final cleanup and is neither an exact
process duration nor GPU-only timing. The original `checkpoint_count: 0` is
the count of resumable recovery choices, not final output checkpoints.

The profiler now labels verification helpers separately and records verified
checkpoint step and resume-choice count distinctly; its nested-process smoke
check passes. These reporting corrections change no application behavior and
do not invalidate the completed generated training result. The earlier native
timings retain their stated limitations instead of being rewritten. Ordinary
10,000-pair peak working-set measurement remains for the exact candidate gate;
no extra native training replay is justified solely to refine this timing
estimate. Setup/resource/result verification is a substantial measured cost,
but its identity and recovery checks are preserved.

**C2 exact-candidate measurement — 2026-09-13:** The retained source
`09c9b1ed` 10,000-pair ordinary package run completed in 695.60 seconds with a
process-lifetime peak working set of 1,516,249,088 bytes. This is the current
candidate measurement, not a GPU-throughput claim or a replacement for the
separate correctness, cancellation, recovery, Setup, and training evidence.

## 2026-09-13 implementation commit boundary

The user authorized committing the completed C4/C4a maintenance and concurrent
UI/Tag fixes before alpha construction. Product fit: improve repeated preparation,
library navigation and Knowledge editing through shared caches, runtime ownership
and editors, preserving explicit image decisions and existing recovery.

Integrated source review retains the recorded focused performance, native-crash,
UI and Character-record evidence. It also corrects first-run benchmarking to
release resident AI models before cold GPU work; both direct ownership checks
pass. The final reviewed defaults remove two unsupported specificity links and
add three explicit semantic holds, preserving independent garment/container facts.
The change-focused knowledge review accepts 21 changed and 120 directly affected
records with zero pending receipts or structural findings.

This is an implementation checkpoint, not a qualified distributable. The
interrupted canonical run remains incomplete; its recorded failures and valid
unaffected evidence must be reconciled before the exact alpha gates pass.
BUG-068's new automatic-record normal-app check and AI-04's complete acceptance
remain open. The latest private-knowledge promotion/exclusion proposal still
requires approval and current-version validation. No package, publication or
new performance guarantee is implied by the local commit.
