# Workflow efficiency and interface audit

**Date:** 2026-09-04
**Roadmap owners:** `UX-01`, `PERF-01`, and `QA-02`, with the feature owners below.
**Scope:** Documentation, current code, and explicitly requested synthetic alpha
test evidence. No application changes or new performance runs. Priority,
dependencies, acceptance, and completion remain in [ROADMAP.md](ROADMAP.md).

The v0.89.0-alpha.1 follow-up implements bounded candidate pages and direct
finding jumps, filename/caption filtering, one shared protected preview,
compact next-action guidance and independently composed release evidence.
The v0.90.0-alpha.1 follow-up completes canonical editor return, targeted
candidate refresh and the linked Dataset/correction journey qualification.
The v0.91.0-alpha.1 follow-up implements the grouped Dataset Summary, explicit
selected-versus-matching training scope, and no-index empty Complete fast path.
Its release qualification is recorded with the live `UX-01` bundle. Exact
saved-search storage, duplicate-evidence integration and automation grouping
retain their existing later owners; matching results reuse the present query
and training drafts retain their existing exact image identities.
The v0.92.0-alpha.1 batch implements the next bounded policy-impact diagnostic
inside the existing scoped Prepare dialog. It reuses current preferred-caption
assessment, shows planned steps separately from exact current Description
outcomes, and retains the existing save/run boundaries. New AI results remain
unknown. General image-exception decisions are narrowed to existing exact
batch and per-image services because shared labels do not establish compatible
authority. The live `UX-01` disposition records that evaluation and the qualified
candidate; no new policy or queue store is introduced. Source checkpoint
`685d6aad` passes 1,252 exported tests, 192 full plus 27 focused visual views,
27 bundled-runtime views and all six workflow evidence scopes. The initial
251.254 ms cold Ingest gap is retained alongside the unchanged complete
10k/20k confirmation: all 11 navigation checks pass with a 208.702 ms maximum
cold gap and 19.772 ms maximum warm callback. No budget was relaxed. The
verified unsigned portable candidate and its evidence are recorded in `UX-01`.
The v0.93.0-alpha.1 batch carries compatible existing duplicate evidence into
frozen training review: bounded cached observations with explicit current-hash
coverage, reviewed-distinct labels, pair filtering/paging and exact candidate
handoff. The canonical comparison can recheck the frozen scope and return to
current evidence without changing inclusion or split decisions. Pixel equality
and perceptual relations remain cautions; the existing byte-based split rule
is retained. Plan schema v5 preserves the source-neutral diagnostic snapshot
in drafts/packages while keeping v1–v4 drafts readable. Package revalidation
checks current source bytes against the frozen snapshot, independently of later
cache availability. Source checkpoint `43fdcc8a` is qualified as a local unsigned
candidate: 58 focused checks, 192 full and 26 training views, the complete journey,
10k/20k navigation, large-library/AUT-04 gates, strict six-scope composition and
independent portable verification pass. The development suite's stale schema
expectation was corrected and its complete five-test module passes. The export's
single loaded-run 239.376 ms attention-filter miss against 200 ms did not recur
in the unchanged complete 16-test module; both reports are retained. No acceptance
budget changed. The exact full-suite counts, package inventory and checksum are
recorded in `UX-01` and the retained candidate README.
The v0.94.0-alpha.1 batch implements the recorded `UX-01` / `PERF-01` risk-F
maintenance: reuse normalized Dataset search data in coordinated background
work, retain exact scope and source freshness, and cache Ingest ordering/counts
across paging and selection. The existing profiler gains phase progress while
retaining its timing budgets and gate definitions. The live roadmap records
the current qualification state; implementation alone does not prove the
large-library or portable candidate gates passed.
The candidate is now qualified from `1741f66f45bfc53a0715d0c4e071b56e118cb425`: 1,331 exported tests
pass with 5 private-maintainer skips; 192 full, 26 training and 5
preparation-impact exported views plus 31 bundled-runtime views have no layout
issues. All six workflow scopes and independent portable extraction pass.
The exported visual wait exposed a `BUG-071` harness starvation recurrence;
yielding Python work between Qt event deliveries fixes it without changing the
ten-second deadline, product behavior or failure diagnostics. The two failed
unchanged runs and separate instrumented traces remain preserved at the earlier
`69e758a3` export. All 18 focused workflow-evidence tests pass after correction.
The qualified navigation run records 206.253 ms maximum cold event-loop gap
and 21.798 ms maximum warm callback at 10k/20k. The exact candidate,
checksum, inventory, source-test corrections and remaining platform limits are
recorded in `UX-01` and `dist/candidates/v0.94.0-alpha.1/1741f66f/README.md`.

The original observations below remain historical evidence. The live `UX-01`
roadmap records qualified alpha slices and the remaining inspector, scope and
automation work.

The v0.91 source checkpoint's full repository run has 3,127 passes and one
20,000-tag allowed-detail audit timing miss (4.091 seconds; limit 4 seconds).
The unchanged isolated test then passes, as does its complete 21-test module
with other testing stopped. This is retained performance variability under
`PERF-01`, not a new reproduced application defect or authority to relax the
budget. The full 187-view and focused 22-view visual gates pass without layout
issues. The exact export now passes 1,235 tests with five intentional private-
maintainer skips, 187 full and 22 focused visual views, 15 journey checks and
all six required evidence scopes. Another 22 views pass on bundled Python.
Navigation first recorded a 251.933 ms cold Tag Encyclopedia gap against
250 ms; the unchanged complete confirmation passes with a 231.720 ms maximum.
Dataset's final cold gaps are 134.699/150.243 ms at 10k/20k, alongside operation
tests that forbid no-index empty Complete catalog work. Both reports remain
available. Large-library and AUT-04 gates confirm unchanged-work reuse, exact
incremental updates and event deduplication without broad writes.
The independently extracted unsigned portable candidate passes runtime,
component and complete payload verification. It is retained at
`dist/candidates/v0.91.0-alpha.1/b1b899b8/`; full evidence and remaining roadmap
scope are recorded in `UX-01`. This is current-host bundled-runtime validation,
not a fresh Windows or SmartScreen test.

## Goal and interpretation

CollectiGen should make collection, identification, robust Image Knowledge,
search, correction, dataset preparation, and eventual training/generation feel
like one fast local workflow. Users choose how manual or automatic supported
work is; optional internet gathering enriches the local path when desired and
available. A modern interface has a clear next action, stable responsive
controls, consistent layout, and readily accessible detail. At large scale,
success includes fewer necessary human decisions and quick exception handling.

The architecture already supports much of this. Preserve shared galleries and
editors, exact selection, coordinated jobs, saved rules, compatible bulk
decisions, Prepare results and remaining-review queues, Save and Next, offline
operation, and recoverable training packages. The opportunities are in joining
these capabilities and making their quality measurable, not adding parallel
editors, rule engines, or another global dashboard.

## Evidence reviewed and its limits

Reports below declare `synthetic_fixture: true` and `privacy_safe: true`. Local
Only labels in these fixtures simulate the product's privacy states; no real
Local Only images, records, or runtime libraries were inspected.

The 2026-09-05 exact alpha export (`b703036c`) refreshed 183 full views and 16
training views with zero layout findings. Direct inspection and runner review
also confirmed a harness limit: the selected-gallery and online-only Dataset
captures assign `filtered` rows directly. Their stage tab/count can therefore
disagree with the injected rows; this is not an application reproduction.
Retain those captures for layout/selection/storage-hold evidence. The existing
`PERF-01`/`UX-01` input-driven journey slice owns replacing such shortcuts where
stage correctness is claimed; actual filtering has separate behavior tests.

The same alpha qualification found a stale IMGK-05 profiler assertion. Current
format-6 default and context-aware profiles deliberately share rendered output,
so four unique profile identities do not imply four unique captions. The
`PERF-01` correction checks each strategy's facts, context, prose, exclusions,
and distinct identity instead. It validates the first synthetic image before
creating the remaining large fixture, then rechecks after incremental changes.
This is a test-tool correction, not an application or Image Knowledge defect.

| Report directory under `logs/` | Recorded identity | Recorded coverage |
| --- | --- | --- |
| `audit-full-ui-20260903-r14/` | v0.88.0-alpha.1; Git `009ef36cedb26d04486aea3e3a3fa3a0b5e1facc` | 182 views; zero layout findings |
| `qt_ui_visuals/ux01-editor-save-state-final/` | v0.88.0-alpha.2; Git `86da870c91b914d41dfc52aa76766e083162ec4d` | 183 views; zero layout findings |
| `qt_ui_visuals/20260904T153910394851Z-6484-9088c1bd/` | v0.88.0-alpha.2; Git `1c4ae915f89abefb35ef4448dc6ad9931ff3af71` | 16 focused training candidate/package views; zero layout findings |

Each directory contains `report.json` with source/runner fingerprints and exact
screen paths. These ignored artifacts are retained local evidence, not durable
public attachments. The observations and code references here remain useful if
the artifacts are later unavailable. A release must validate relevant source,
runner, environment, and required-scope identity before reusing a report.

Fifteen PNGs were directly inspected: the later Dataset, Review Center and
Automation base views; selected Dataset gallery; guided Tag review; Training
TXT export plan; editor Tag Palette; organization policy; shared Tag decision;
the earlier selected gallery, guided review and editor counterparts; and the
focused training candidate plan, advanced configuration, and exact package
preview. This is a qualitative sample, not a claim to have visually reviewed
all 381 recorded views. Runner phase durations are capture costs, not user
action latency. Synthetic solid-color images do not establish real-thumbnail
scanning efficiency or image-recognition quality.

Current source was checked at Git `06625a62` with the documentation changes from
this task and unrelated staged/unstaged `docs/BUG_BACKLOG.md` changes preserved.
The [workflow/layout matrix](UX01_WORKFLOW_LAYOUT_MATRIX.md), current contracts,
and open/resolved backlog entries were used to distinguish gaps from completed
work. No screenshot alone was treated as proof of a current application defect.

## Findings and dispositions

### v0.90.0-alpha.1 cold Dataset timing follow-up

Exact-export qualification at `1231d808` first measured a 264.467 ms cold
Dataset event-loop gap at 20,000 synthetic images against the unchanged 250 ms
budget. An isolated 20,000-image reproduction passed at 245.690 ms; a subsequent
complete 10,000/20,000-image confirmation passed all 11 navigation checks, with
a maximum cold gap of 241.382 ms and warm callback of 23.840 ms. All three
reports remain in the candidate evidence workspace; the passing confirmation
is the composition input, and the initial miss is not erased or averaged away.

Read-only comparison with `38a15043` found no new cardinality-dependent cold
Dataset work in this milestone. Existing empty-record/no-index Complete views
still build availability/readability collections and scan the full inventory
for stale state, filtering and stage counts before showing an empty result.
Disposition: retain this small timing margin as a `UX-01`/`PERF-01` follow-up,
with an empty Complete-state fast path to assess alongside the remaining
inspector/scope work. It is not a reproduced new application defect or grounds
to loosen the budget. Any later optimization must preserve indexed/checking
storage states, stage counts and immediate manual access, with operation-count
coverage as well as repeated cold timings.

### A. Make performance reports state exactly what passed

`tools/Profile-LargeLibrary.py::measure()` records best/median durations;
`main()` sets overall `status` to `passed` after selected profiles finish.
There are substantial correctness, recovery, cache, and operation-count
assertions. The missing boundary is explicit latency evaluation for all
operations that a consumer might assume the overall pass covers.

The default QA `automation` field tests at most 2,000 in-memory tag lists.
The separate `aut04_derived_profile` already exercises coordinated refresh,
event storms, warm/no-op/change invariants, and bounded completion. Similarly,
the 16-state training visual gate deliberately runs separately from `--full`.
These are valuable focused gates; the final evidence plan must compose them.

**Disposition:** Extend `PERF-01` maintenance acceptance and `QA-02` evidence
composition. Emit named measured checks, limits, applicability, and explicit
not-measured/not-applicable states; required failed or missing checks cannot
become a performance pass. Enforce existing limits and operation-count bounds;
derive tighter p50/p95 limits from repeated baselines. Reuse focused tools.

### B. Measure completed journeys and human effort

`tools/Profile-QtNavigation.py` has real navigation, heartbeat, materialization,
contention and cancellation gates. Its primary driver changes navigation rows
and representative tabs directly. `qt_visual_test.py` checks geometry and
expected states, with additional focused behavior assertions. Neither overall
pass alone proves that a user can efficiently finish search → correction →
training preparation through the ordinary controls.

**Disposition:** `PERF-01`/`UX-01` add a small role-driven journey suite, composed
by `QA-02`. Use actual Qt input, current fixtures and shared services; record
feedback/result latency, event-loop gaps, work reuse, keyboard path, exact
scope, and interventions. Cover manual, review-before-apply, and explicitly
authorized automatic paths without assuming every feature supports all modes.
Run affected journeys during development; the full release matrix remains a
separate gate. Do not create another broad test runner merely to rename tests.

### C. Make training review visual and lead with the next required decision

The focused `1080p_training_candidate_plan` image shows a long headline combining
selection readiness, seven counts, and package hold state, above five tabs and
a wide evidence tree. `1080p_training_candidate_configuration_advanced` gives
the entire compatibility explanation heading-sized emphasis. The package
preview displays internal transform identifiers in the ordinary table. Exact
information is present, but important decisions compete with implementation
detail. These are design observations, not measured usability failures.

Current `qt_app/training_candidate_plan_dialog.py` confirms a text-only
candidate tree, the compound summary in `_refresh_plan_views`, text `direct_fix`
values, and `_focus_evidence_candidate` routing to a tree row rather than a
corrective editor. `qt_app/dataset_page.py::_populate_image_inspector` likewise
keeps stable IDs and full paths in the routine Summary text. Ingest's grouped
summary under resolved `BUG-167` is an existing pattern to reuse.

**Disposition:** Extend remaining `UX-01` acceptance over the completed `TRN-01`
baseline. Use the shared paged gallery/list-detail components for visual
candidate review, compact counts, issue filters, and one contextual next action.
Put exact evidence, paths, transform IDs, and compatibility detail in accessible
nearby disclosures. Provide typed fix-and-return handoffs that preserve the
draft and refresh affected candidates from current authority. Keep readiness
layers separate; never remove a real blocker just to shorten the screen.

### D. Expose the effect of automation and review exceptions in compatible groups

The Rules & Automation screenshot opens on a large rule inventory; Behavior &
Policies has separate section-specific save semantics. Existing AI presets
preview changed settings, while related-Tag preferences save on change
(`qt_app/automation_page.py`). Review Center already shares exact unknown-Tag
decisions; `qt_app/review_page.py::_compatible_tag_selection` limits that
particular path to compatible pending `new_tag` questions. Guided review
deliberately reviews one image at a time. Neither finding means bulk review
or automation is absent.

**Disposition:** `UX-01` evaluates consistent, clearly disclosed policy editing
and a bounded preview of what a chosen policy would automate, queue for review,
leave untouched, or cannot run. Reuse `AUT-06` policy authority and `AUT-04`
incremental findings. Evaluate grouping compatible image exceptions with exact
membership, exclusions, per-image outcomes, undo and stale refusal. Preserve
`REV-03` single-image review and resolved `BUG-023`'s prohibition on inferred
general rules. Named policy snapshots are an evaluation option, not authority
to introduce another store or silently change autosave semantics.

### E. Carry search scope and existing duplicate evidence into training

The implemented Dataset planner begins from explicit selected image paths.
The broad `TRN-01` direction also names searches, saved views, folders, and
libraries; its bounded selected-image baseline is useful and complete.
`core/training_dataset_analysis.py` currently groups training splits using
byte-identical evidence and honestly leaves visual relationships unverified,
although `DUP-01` now supplies additional exact-pixel and perceptual evidence.

**Disposition:** `UX-01` evaluates an explicit scope picker that freezes the
current filter or saved scope into stable identities with an exact count, then
returns to the same search/draft after fixes. Integrate only current compatible
duplicate authority through `TRN-01`/`DUP-01`; unresolved similarity remains
reviewable caution, not permission to exclude images or merge split groups.
The existing `TRN-02` investigation owns goal-specific Tag utility; do not
invent another quality score or duplicate that planned research.

## Concrete journey charter

The v0.90 implementation adds typed canonical-editor return and a versioned
14-check synthetic journey gate (`tools/Profile-TrainingJourney.py`). Its
linked real Dataset and correction-return legs exposed two defects missed by
isolated screenshots: search Enter closed training review (`BUG-203`), and
indexed Dataset restoration attempted to hash mutable managers (`BUG-200`
follow-up). Both now have direct regressions. Image Knowledge-only correction
retains the exact draft and user decisions; failed refresh has retry/explicit
discard and a package hold. Synthetic 10,000/20,000-candidate checks cover
linear changed-image reuse and bounded return. This is measured wiring and
recovery evidence, not a human usability study or completion of the remaining
inspector, automation-policy and exception-grouping proposals.

Use fixed synthetic truth, mixed knowledge states, long captions, realistic
aspect ratios, and available/unavailable libraries. Start with bounded samples
for UI diagnosis and scale the indexed population to 10,000/20,000 records.

| Journey | Outcome and evidence to record |
| --- | --- |
| Search → select scope → training draft | Exact matching identities/count; selection survives handoff; no silent broadening; time to usable preview and bounded materialization |
| Prepare → review only remaining exceptions | Eligible work completes under the chosen policy; unresolved items remain explicit; interventions track genuine exceptions; source facts and human-review claims remain accurate |
| Correct → save/next → resume dataset | Keyboard and visible actions agree; no lost focus, query, selection or draft; one changed record invalidates only relevant work; undo and stale results behave correctly |
| Training finding → fix → refreshed plan → package | Canonical editor/duplicate/review handoff; revalidated membership and evidence; unchanged candidates reuse work; exact preview, cancellation and recovery remain available |
| Change automation choice → preview → run/cancel | Effective saved policy/current override and exact scope are apparent; bounded impact preview; cancellation/retry cannot publish stale results or broaden authority |
| Offline/unavailable source or component | Local manual search/review/preparation remains usable; optional capability explains unavailable/cached state; no unexpected network or install action |

Count page/dialog transitions, confirmations, repeated text entry and explicit
decisions alongside latency. Fixed synthetic cases can assert expected decisions
and zero unauthorized changes; subjective clarity and a novice's time-to-first-
useful-result require the already-planned unfamiliar-user review. No new
telemetry or private usage logs are needed. Aiming for fewer clicks must not
hide choice, remove accessible routes, or reward incorrect automatic changes.

## Sequencing and non-goals

The roadmap records the remaining slices: first strengthen the evidence tools
under `PERF-01`; then use that baseline for a coherent `UX-01` training-review
and correction journey. Evaluate automation/scope/duplicate handoffs with their
existing owners before implementation. The first evidence and correction-return
deliverables are now qualified in v0.90.0-alpha.1; the remaining inspector,
scope and cold-start headroom work follows them. Keep completed `AUT-*`, `PERF-03`,
`DUP-01`, and `TRN-01` baseline evidence; do not erase history or invent a new
umbrella project. `QA-02` consumes the results after its prerequisites are ready.

No blanket redesign, global AI autopilot, runtime cloud/Astra dependency,
mandatory new model download, fresh full visual run, or application rewrite is
planned by this audit. The owner confirmed `BUG-202` passed testing for the
previous release; a repeat is not required. Apparent older screenshot regressions are not new bugs: current
Dataset code hides the Training TXT filter outside Complete/legacy All, current
navigation preserves its labels, and the later editor capture already fixes
the unchanged Save state. New reproducible defects must still be deduplicated
before implementation.

The v0.95.0-alpha.1 bundle adds the roadmap's bounded `TRN-05` Caption Review
after the `TRN-02` investigation rejected an uncalibrated utility score. It
reuses the frozen plan, profile decisions, protected preview and canonical
editor-return path; source facts, selection and configuration keep their
existing authority. Exact text and fact paging, stale clearing and direct
source inspection passed the source/export, visual, journey and package gates.
This is explanation of existing evidence, not a measured training benefit.

The qualification record in the roadmap retains a single 20k Dataset cold-gap
miss (253.855 ms against 250 ms) and an unmodified passing repeat separately.
No deterministic Caption Review regression was found; existing cold-start
headroom remains a `PERF-01` observation. The large-library harness also runs
for a long period without phase output. Adding navigation-style phase progress
would improve diagnosis, but is reviewed rather than planned in this caption
bundle. This audit creates no competing completion or follow-up authority.
