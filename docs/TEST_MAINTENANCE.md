# Test maintenance and knowledge review

This workflow extends [QA-03](ROADMAP.md) and the [execution policy](CODEX_EXECUTION_POLICY.md). It helps preserve collection, identification, Image Knowledge, search, and preparation behavior through the existing test planner and System Knowledge resolver. Tests use synthetic profiles; working user data and Local Only material remain outside the checkpoint's source scope.

## Suite-wide harness coverage

Use [the suite harness guide](SUITE_TEST_HARNESS.md) and
`tools/suite_harness.py` to validate accountable areas across canonical suites,
standalone components and goal-led UI journeys. The read-only audit checks
routing/reference integrity; partial/planned native, packaged, visual, recovery
and hardware acceptance stays with its original owner. A green inventory never
means those workflows executed. Use exact owned-path planning below for routine
changes, not an automatic whole-area/full-suite rerun. Timeout cleanup that cannot
be confirmed is a retained failed hold and stops further checks; do not retry the
test or infer descendant drain from the diagnostic child PID or root exit.

## Before an implementation commit

First map this task's owned changes to affected behavior and direct consumers,
exact selected checks, reusable evidence and its tested inputs, and any named
additional gate with its trigger. Bound inspection to these paths and dependencies.
Preview the planner before execution: in a shared checkout its tracked-change
selection can include another owner's work. Resolve that scope rather than testing
unrelated areas. Unknown paths and coarse impact rules need bounded dependency
review, not an automatic full run. Share this map with workers and combine their
valid results without repeating checks at handoff.

Use the local affected-check command once its selected scope fits that map:

```powershell
.\.venv\Scripts\python.exe -B tools\test_suites.py checkpoint
```

By default, tracked changes are included. In a shared checkout, use
`checkpoint --owned-only` with the complete task-owned path list; it selects
only those paths and records omitted tracked source changes separately. Protected
omissions are counted without publishing their names. The result does not certify
omitted work. Ownership is file-level, so mixed-owner hunks still need an explicit
evidence limitation and careful staging review. Neither mode discovers untracked
or ignored files: explicitly name new source/test files. New canonical tests need
a domain-suite assignment. Unknown selected paths or stale suite patterns block
execution. `plan` remains the inexpensive preview; review its exact selection.

```powershell
.\.venv\Scripts\python.exe -B tools\test_suites.py plan tools\example.py tests\test_example.py
.\.venv\Scripts\python.exe -B tools\test_suites.py checkpoint --owned-only tools\example.py tests\test_example.py
```

The command runs whitespace validation, affected pytest modules in separate processes, and applicable Markdown structural checks. The JSON report and process logs are retained under `.tmp/test-checkpoints/` in a fresh directory per attempt. It records the base commit, source hashes, runtime/environment identity, exact commands, failures, reused evidence, and remaining visual/release gates. It never stages, commits, changes knowledge, approves a release, or retries a failed test automatically.

Host pytest filters and automatically loaded third-party plugins are disabled so
they cannot silently skip cases or retry failures. Passing evidence is reused
only with matching test/dependency hashes, runtime packages, and environment
identity. Reports disclose the dependency mode, reasons, and exact paths.
Safely resolved static local imports can exclude unrelated Python modules;
fixtures, package initializers, test execution configuration, and shipped
resources still participate. Uncertain dynamic/file access and repository-audit
tests use a broad tracked-source fallback. Known missing, untracked, unsafe, or
unreadable local dependencies disable reuse. Broad fallback cannot discover
arbitrary runtime inputs; repository-audit reports explicitly disclose that
static imports were not analyzed. Name newly added dependencies explicitly and
use fresh checks when inputs fall outside the recorded snapshot. Full tracked
source snapshots remain in both ownership modes; omitted tracked dependencies
still participate in broad fingerprints and source-staleness checks.
The newest matching failure prevents reuse of an older pass. A same-input failure
followed by a pass is `needs_failure_review`, not a resolved failure. Source
changes during execution make the report stale, including changes outside the
owned selection; keep this conservative concurrency guard.

Use `--fresh` for a deliberate fresh run. `--timeout SECONDS` controls each process's timeout; a timeout stops its process tree and retains its log. This is focused evidence only. Visual scopes, manual risks, and the full private/public release, migration, recovery, package, and bug-triage gates still need their required evidence.

## Avoid repeated full-suite cycles

Use focused checks during implementation and one warranted integration gate
once the changed boundary is stable. Before a lengthy check, state why it is
needed and estimate duration from retained measurements when available. After
a failure, identify the actual defect, exercise its regression and affected
neighbors, then complete the coverage ledger using still-valid passes and
fresh evidence for affected or previously unrun modules. Retain failure
history and stale-source guards; an unexplained same-input failure/pass remains
unresolved. Do not weaken assertions or silently waive complete coverage.

Read coverage from the checkpoint JSON. `plan.test_modules` lists selected
modules. Compare it with the module arguments in `checks[].command` to find
selected modules without a recorded result. A row with `reused_from` cites a
prior result instead of a fresh run. An interrupted checkpoint can omit the
result of a module that already started. Keep every failed or missing result
visible in the coverage ledger and retain the original report.

Count elapsed time for fresh checks separately from reused records. A
reused check carries its original duration and does not run again. These
durations exclude checkpoint orchestration. Use an independently measured
wall clock for a complete-gate cost claim. See the [retained timing
comparison](patches/QA-03D-retained-cost-accounting.json) for a synthetic example.

The checkpoint now supports conservative dependency-aware reuse
(`tools/test_checkpoint.py`, `check_dependencies`). Its static path is deliberately
narrow: shared fixtures or dynamic application code can still require broad
fingerprints. A fallback or cache miss only limits reuse; it does not require
replaying the whole suite. If the planner or cache cannot express justified
scope/reuse, retain an honest focused evidence ledger and the smallest warranted
completion plan. Never omit owned source paths merely to force a smaller plan,
fabricate fingerprints, or hand-mark old checks as current. This tool improvement
does not retroactively qualify old receipts or promise whole-application savings.

For a complete candidate gate, choose the actual private or exported public
inventory first. Prefer the canonical shared-process
`tools/test_suites.py run full` command over launching every module separately.
It passes the complete canonical module list to pytest; bare recursive discovery
can accidentally collect non-test helpers in `tools/`. Per-module isolation remains useful for
focused checks and a demonstrated native/process-state boundary; it is not the
default way to run the entire release suite. If a named scale case needs an
isolated OS memory measurement, run that module once and pass every other
canonical module to the remaining process. Retain both outcomes,
the complete module accounting, runner/runtime identity, and unchanged exported
file hashes. This partition does not permit dropping cases or repeating the scale
case inside the remaining suite. Keep allocation profilers out of ordinary timing.

The 2026-09-11 C1-C3 cost review found 354 separate module processes in the earlier
75.0-minute private checkpoint. The 219 modules present in the new public export
accounted for 59.26 minutes of that historical time; the 135 intentionally omitted
private modules accounted for 15.74 minutes. The old real-package scale case alone
took 18.62 minutes, versus 13.29 minutes after the verified projection change.
These are measured historical costs, not a promised duration for the shared
process. The exact-public scale case subsequently passed in 695.60 seconds. The
user then explicitly requested change-focused verification; the broad remaining
run was stopped and is not a completed gate. Provisional marker positions map
to duplicate-grouping and Image Data editor performance checks; both passed in
isolation (13.16 seconds), which does not explain the combined-run failures. Prior
qualification, affected suites, and preflight checks remain reusable only where
relevant inputs match. The candidate still requires artifact/runtime/extraction
checks, not another scale run. Unqualified parallel Qt/recovery execution is not
introduced as a shortcut. Actual timings and remaining coverage belong in its receipt.

## Keep assertions useful

Change behavior, documentation, and corresponding regressions together. First decide whether a failure reveals an intended behavior change, an application defect, or a test-fixture defect. Preserve recovery, privacy, reference integrity, and exact raw-evidence assertions when updating presentation expectations.

Use small synthetic datasets for behavior tests. Keep shipped-catalog totals, stable identities, and lifecycle expectations in explicit reviewed-default/snapshot tests. Never regenerate expected totals from the implementation merely to make a test pass. Review the actual additions, edits, retirements, and downstream consequences.


Learning shipped identity expectations have one reviewed owner:
`tests/test_learning_bundled_topics.py` with the explicit
`tests/fixtures/learning_shipped_identity_snapshot.json`. Review additive/retired
topic IDs,exact context bindings and cohort metadata before updating that fixture;
tests never regenerate it from the implementation. Per-dialog tests retain their
own body,wording,link,context and behavior assertions without repeating global
totals. For an additive topic,run the snapshot/global coverage owner and changed
dialog checks;reuse unchanged evidence rather than rerunning every metadata/UI
test. See [ownership and evidence](LEARNING_COHORT_TEST_OWNERSHIP.md).

Widget tests can request the opt-in `qt_test_scope` fixture. `qt_test_scope.show(window)` uses the supported 1920x1080 viewport; alternate states must name their intended size. The scope provides bounded settling, restores application styles/palette/font, stops test-owned timers, and disposes test-owned windows without globally draining deferred deletion or deleting pre-existing windows. Parentless timers should be registered with `own_timer`. Apply the fixture to relevant test modules deliberately; it is not a blanket cleanup hook for the entire suite.

Window discovery owns only new parentless QObject roots. Qt owns their child
dialogs, menus and combo popups; the scope never independently drains those
native child windows. Use `qt_test_scope.show(dialog)` to explicitly register a
new dialog parented to a pre-existing window. Merely calling `dialog.show()`
does not transfer that ownership to the scope. Pre-existing windows and their
unregistered lazy popups remain untouched; explicitly registered descendants of
another owned root are disposed through that root.
Close handlers run for all owned roots before deferred deletion starts.
Application-defined owners are retired before plain Qt controls because hidden
parentless controls can still be referenced by their page's shutdown handler;
Qt's top-level enumeration order is not an ownership guarantee.

## Review shipped knowledge changes

Use the last reviewed knowledge/release commit as `--base` when reviewing changes already committed. The default `HEAD` covers current uncommitted edits only. The checkpoint reads shipped `data/defaults` and reviewed source evidence through the canonical effective Tag resolver; it does not read working System Knowledge or Image Knowledge.

```powershell
.\.venv\Scripts\python.exe -B tools\test_suites.py checkpoint --base BASE_COMMIT --knowledge-only
```

The generated `knowledge-review.json` contains concrete before/after Tag, Character, Outfit, and Character Source records, touching relationships, direct dependencies, and exact review fingerprints. Additions, edits, removals, directly affected neighbors, and stale cited evidence require review. Unchanged unrelated records are not placed back in the review queue. An identical baseline, shipped content, review receipts, cited sources, and resolver/review implementation reuse the verified knowledge report without rebuilding it; retained report content is hash-checked before reuse. Current, baseline, and newly introduced structural findings remain distinct, so correcting an existing issue does not resurrect it as a new failure. Existing findings remain visible for release triage.

For each pending record, explain its contribution to collection, identification/description, search, and preparation. Assess identity, description, useful search aliases, relationships/scope, evidence, and training use. Each aspect must be complete or explicitly not applicable with a record-specific explanation. Check distinctions from nearby concepts, source/character/outfit links, appropriate sensitivity/category, retirement replacements, preserved historical references, and effects on suggestions and training projections. More aliases, Tags, or fields are not automatically better; preserve useful precise knowledge without inventing facts or optimizing away confirmed Image Knowledge.

Supplemental receipts use a JSON object with `schema_version: 1` and a `reviews` list. Each receipt contains `kind`, `id`, `action`, `fingerprint` (the report's `review_fingerprint`), `decision`, all four named `rationale` fields, the six `completeness` assessments, and nonempty `evidence_refs` with source IDs and exact fingerprints. The supported rationale fields are `collection`, `identification_description`, `search`, and `preparation`. Each completeness assessment has `status` (`complete` or `not_applicable`) and a nonempty `explanation`. Evidence IDs are repository-relative reviewed cohort/identity/character-variant source paths. An `approved` receipt is reusable only when its record, action, before/after content, dependent identities, and cited evidence still match. Holds, rejections, malformed reviews, and missing/stale evidence remain pending.

```powershell
.\.venv\Scripts\python.exe -B tools\test_suites.py checkpoint --base BASE_COMMIT --knowledge-reviews tools\knowledge-change-reviews.json
```

Receipts are supplemental review evidence, not a second System Knowledge store or permission to manufacture factual correctness. Existing semantic cohorts, identity resolutions, and reviewed character/variant evidence retain authority. These operator receipts are not automatically exported. The tool does not populate approvals or factual rationales; use the reviewable report and relevant sources. Current structural issues (including unresolved baseline findings) or pending reviews prevent a knowledge-ready result, even when affected tests pass.

## Before release

Use the release's frozen source and named gates. Every fixed bug should have a reproducible regression and appropriate neighboring-workflow coverage. Reconcile open findings by severity and impact; unresolved privacy, data-loss, raw-evidence, recovery, security, or safe-use blockers must not ship. Retain crashes, hangs, timing failures, and their dispositions in the evidence. A collection of isolated passing reruns does not by itself resolve an unexplained combined-run failure.

Keep the release charter's scenarios tied to real supported workflows and changed boundaries. Reuse valid evidence only while relevant inputs remain unchanged, and rerun the named exact-export/runtime/package gates when producing an artifact. The checkpoint always reports `release_qualified: false`; release approval is a separate decision.

For asynchronous visual fixtures, wait for the exact selected record/report and
completed worker, with a bounded failure that reports the observed state. Pump
Qt events and yield Python execution while waiting for Python workers; repeated
`QTest.qWait()` alone can delay their progress. A fixed delay or a nonempty stale
report does not establish fixture readiness. Keep user-interaction timing gates
separate and unchanged when correcting fixture orchestration.
