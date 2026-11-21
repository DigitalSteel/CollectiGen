# Approved workflow clarity pass — 2026-09-15

Owner: ongoing `UX-01`; approved direction from `UI-06` in [ROADMAP.md](ROADMAP.md).
The user approved this bounded implementation before repeating feature acceptance.
That approval does not close feature parents, authorize real jobs or a release,
or qualify the disposable prototype's final browser revision. The subsequent
**commit and continue** instruction authorizes the local milestone commit and
dependency-safe continuation; it is not a passing user comprehension report.

Product fit: make selection, model/method, destination, readiness and next action
understandable through existing generation, training and resolution plans. Reuse
the shared picker and current services; preserve exact evidence, original files,
deliberate execution and recovery.

For the current combined review, use the [consolidated acceptance walkthrough](#consolidated-acceptance-walkthrough--2026-09-16).
Earlier dated walkthroughs below retain their evidence and explain individual
slices; they are not additional sessions to repeat.

## Change-to-check map

| Owned boundary | Checks and limits |
| --- | --- |
| Passive `qt_app/workflow_context.py` and generation/training/resolution consumers | Plain-text projection, current-state updates and affected 1080p layouts. No I/O or new plan authority. |
| `qt_app/generation_dialog.py`, `qt_app/model_selector_dialog.py` | Generation dialog, selector and model-selection-consumer tests; source preservation, pending/cancel/apply, expert disclosure, preflight and result handoff. |
| `qt_app/training_candidate_plan_dialog.py` | Candidate-plan and candidate-review UI tests; selected/matching scope, profile/model, blockers and draft destination. |
| `qt_app/resolution_dialog.py` | Resolution-dialog and resolution-workflow UI tests; method, preview invalidation, busy state, originals and result handoff. |
| Roadmap, design, investigation, changelog and this ledger | Scoped documentation audit and whitespace check. |

The planner preview selected 224 modules through coarse domain mappings. The
presentation-only boundary warrants the focused consumer tests above and affected
dialog visual states. Unchanged core, navigation, training runtimes and resize
engines do not require those unrelated suites. The prior 141 performance checks
and 1k/10k Review scale evidence remain valid; the failed cold Dataset gate stays
open. No new performance claim or release qualification is made by this pass.

## Verification

**Implemented, with user comprehension review open.** 83 distinct focused tests
pass across the affected modules; reruns below replace earlier evidence rather
than adding to the count.

| Check | Result and receipt |
| --- | --- |
| Generation dialog, model selector, model-selection consumers | Initial integrated 32 passed; final generation module 20 passed after adding one submission/cancellation test (33 distinct combined). `.tmp/ui06-clarity-20260915/generation-models-final.xml` and `generation-progress-final.xml`. |
| Training candidate plan and review UI | 43 passed in 7.93s after removing scope inference from the source label. Worker-owned command: `.venv/Scripts/python.exe -m pytest tests/test_training_candidate_plan_ui.py tests/test_training_candidate_review_ui.py -q`. |
| Resolution dialog and workflow UI | 7 passed; final three workflow checks passed after destination/reveal wording correction. `.tmp/ui06-clarity-20260915/resolution-final.xml` and `resolution-summary-final.xml`. |
| Generation visuals | 9 views, zero detected layout issues; `generation-visual-final/report.json`. Includes guided/expert request, review, advanced, connection, verified, submitting, cancelling and cancelled states. |
| Training visuals | Existing scoped runner captured 42 views, zero detected layout issues; `training-visual/report.json`. |
| Selector visuals | 4 views, zero detected layout issues; `selector-visual-final/report.json`. Initial custom harness omitted registered Segoe UI fonts; that invalid rendering was corrected, not treated as an app defect or pass. |
| Resolution visuals | 5 views, zero detected layout issues; `resolution-visual-final/report.json`. Existing runner now selects canonical command groups instead of hidden tab indexes. |

Visual receipt paths are relative to `.tmp/ui06-clarity-20260915/`. These 60
synthetic captures use isolated profiles and record source/runner provenance.
Primary visual inspection covered generation, pending model selection, training
goal/review and resize preview. Automated layout checks do not prove that a
person understands the workflow.

Independent review found two new-summary issues: submission was called a check,
and cancellation did not refresh the next action. Both are corrected and covered
by synthetic progress transitions. Source/prompt evidence and pending/committed
model authority remain unchanged. Scope labels use typed scope in the goal
dialog and the exact saved source label in the plan review; no authority is
inferred from label text. The new widget is mapped in the affected-test planner.

Commit preparation repaired the missing existing SwarmUI-runtime test mapping
in that same planner; all 25 suite-index tests pass. Metadata-only checkpoint
`.tmp/test-checkpoints/0f32c6b0aa88/report.json` passes its source/knowledge and
whitespace guards. It is not a new application-suite run: the coarse combined
249-module selection is covered proportionally by the retained focused ledgers,
not claimed complete. The initial checkpoint was blocked only by that missing
test mapping. Application version remains unchanged for this local task commit;
no distributable or separately versioned runnable checkpoint was requested.

## Best steps for testing

**User response — 2026-09-16:** “they seem fine for now, I will test more when
the features are closer to completion.” The current clarity candidate is
provisionally acceptable for continued implementation. The walkthrough below
is retained for later testing, not an immediate request to repeat it. This
does not claim measured novice timing or complete feature acceptance. Continue
the bounded `GEN-09` saved-request Setup return, retaining the existing
planning, execution and privacy authorities.

**Consolidated current-source review — 2026-09-16.** This incorporates the later
collection, saved-recommendation, seed-choice and consistency corrections below.
Use the development app from `Start_CollectiGen.bat`, not the older private alpha.
Use a small disposable, non-protected image set. These current entry points
supersede older walkthrough references to the hidden Prepare for training and
Generate images tabs. Each step is a clarity check; report the exact screen,
expected next action and observed result if anything is unclear.

1. **Training scope and return.** Open Dataset → Training → Training
   Collections, create a collection, and add a few Dataset images with Add to
   Collection. Build Training Data should use the full saved membership. Cancel
   the goal dialog and retry: the same collection stays selected. Confirm the
   goal, model/profile and intended output are understandable.
2. **Expert settings and saved advice.** In the candidate review, open Training
   Setup → Configure Handoff. Change Image Repeats or Epochs with a reason, and
   also change the output name or seed. Restore Saved Recommendation should
   preview exact changes and reasons. Cancel once; the edits stay. Restore, use
   the settings, then save and reopen the draft: recommended values return while
   the output name, seed and image scope remain your choices. No run is needed.
3. **Generation and model choice.** In Dataset, select an image, then choose
   **Use Image Settings…** from its Generate ribbon section to open Generate.
   Check scope, committed model and result destination. Cancel a pending model
   choice and confirm the current choice remains. Change an expert setting and
   use Specific Seed `0`; save/reload should retain both. Random Seed should
   retain its chosen number until deliberately rerolled. Same Seed is available
   only when the source recorded one. Use Show Next Step with the keyboard: it
   reveals/focuses the next decision without executing it. In Review, removing
   one resource should retain the others and require preparation again.
4. **Dimensions and resize preview.** Open Review Resolution and confirm that
   dimensions load with visible status. Continue to Resize opens Resize Images
   directly. Preview Simple Resize (Lanczos); identify the method, dimensions,
   protected version folder and destination. Create Resized Versions is at the
   lower-right and is a separate deliberate action. There is no Show Next Step
   control in this window. Previewing should not change the original.

Across these steps, use the keyboard to reach the primary action and return from
Cancel. Report unreadable/truncated information, lost focus or an unclear
consequence. If practical, record time spent reaching the reviewable plan and
where you needed help; automated focus/action counts are not novice timing.

Optional adjacent checks in the same session: review collection automatic rules
and ignored members, Models folder-preview/registration placement, filtered-empty
Review Center and saved confidence, and Rules actions beside their own lists.
The [consistency audit](UI_CONSISTENCY_AUDIT_2026_09.md#best-steps-for-testing)
retains their expected behavior. Passing this clarity review does not itself
accept provider acquisition, live generation, resizing recovery or every feature
criterion; record only the checks actually performed against their owner ledgers.

### Next-chunk selection evidence — 2026-09-16

Starting source: `bdbb64d0`, clean checkout. The backlog validator reports 241
entries, 21 open records, 220 resolved and zero status/placement errors. All 21
open records are fixed candidates awaiting verification or checkpoint handling;
there is no entry with the canonical Open status. Accepted C1 administration
remains separate from the still-unreviewed slices in mixed records.

The roadmap and a bounded independent review found no documented implementation
gap before this consolidated review. Retain the recorded focused and synthetic
evidence below; it is not a fresh application test run or human acceptance.
Specific review findings route to `UX-01` and their existing feature owner.
`GEN-09` continuation remains behind its recorded C9/Models review dependencies;
its partial implementation is not authority to skip those gates. No parent is
completed by this selection audit.

Change-to-check map: this ledger and the roadmap board/selection note affect
coordination and review instructions only. The planner selects documentation
checks, zero test modules, no visual scope and no full checkpoint. Validate links,
roadmap extraction and whitespace; expand to application checks only if a
concrete reported defect leads to code changes. No new job, download, protected
data inspection, commit or release is part of this documentation update.

Fresh verification: the two-document link/structure audit passes with zero
broken links or duplicate paragraphs; `UI-06` roadmap extraction and
`git diff --check` pass. Application tests were not rerun for documentation-only
changes. At that selection handoff both documents were unstaged. The user's
subsequent **commit** instruction includes these planning corrections in the
local `GEN-09` Setup-return milestone; deferred feature reviews remain open.

### Earlier clarity-pass handoff context

This is one consolidated comprehension review, not a request to install models,
run generation/training or repeat earlier hardware qualification. Report any
point where the selected scope or next action is still unclear. Those findings
stay with `UX-01`; bounded UI follow-up routing is Sol/medium under the execution
policy, escalating only for a concrete authority/design ambiguity. Parent feature
acceptance remains open. The later
[Dataset performance continuation](PERFORMANCE_ARCHITECTURE.md#2026-09-15-cold-dataset-background-preparation)
passes its bounded cold-opening gate; the subsequent
[Rules continuation](PERFORMANCE_ARCHITECTURE.md#2026-09-15-cold-rules-conflict-list)
records conflict-list and shared-progress corrections with their separate
performance limits. The whole-app performance gate and comprehension review
remain open. The user has
authorized a local commit; packaging, pushes and releases remain separate.

## Collection-first continuation — 2026-09-16

The user's comprehension feedback supersedes the direct selected-image training
entry as the primary route. `TRN-07` owns collection storage/rules/ignored state;
`UX-01` owns presentation under `UI-06`. This is an approved extension of those
owners, not a duplicate feature or a passing manual acceptance report.

Product fit: collect useful training images first, then prepare goal-specific
training data and hand it to existing compatible trainer flows. Reuse the
collection store, Dataset selection and cached Image Knowledge projection,
protected viewer, background coordinator and training planner. Keep image facts,
source files, trainer capability checks, frozen plans and exact recovery intact.

### Change-to-check map

| Boundary | Selected verification |
| --- | --- |
| `core/concept_groups.py`, `core/collection_rules.py` | Old-schema reads, schema upgrade/recovery, stale writer/group/evidence, changed image, immutable capture, cancellation, ignore/restore, manual retention, unknown fields, 10,000 cached rule matches. |
| Collection dialog | Explicit preview/save, automatic refresh, incomplete-source hold/retry, draft guards, ignore/restore bytes, paging and frozen handoff; affected 1080p states. |
| Dataset/gallery/ribbon | Exact clicked/selected path forwarding, read-only source membership, stale selection/library guards, protected viewing and canonical command route. |
| Training goal/review | Collection full membership, intended LoRA/fine-tune/embedding, profile recommendations and guidance mismatch; existing review consumers. |
| Test routing/docs | Suite-index tests, targeted documentation audit and whitespace. |

The existing planner remains deliberately broad for shared Dataset/gallery paths;
the recorded `.tmp/collection-workflow-20260916/plan.json` is a preview, not an
instruction to run unrelated application domains. The previous package 10,000-pair
gate and navigation performance evidence remain valid for their unchanged inputs.
This continuation does not qualify native fine-tuning, trainer execution, a
distribution build, or normal-app comprehension. Version remains unchanged for
this development review; no distributable checkpoint was requested.

### Behavior and limits

- Existing stable concept IDs and schema-1 collections remain readable. Schema 2
  stores rules and ignored identities using the existing recoverable transaction.
- Automatic rules read confirmed tag sources and reviewed typed Descriptions from
  the current cache. All/any applies to individual include terms; any exclusion
  wins automatic matching. Manual additions override rules; ignored identities
  override automatic matching until explicitly restored or added again.
- Refresh occurs when opening/reloading the collection and before Build Training
  Data. This is not a continuously running watcher. Missing, paused, unindexed or
  out-of-scope libraries and stale results keep prior membership and block handoff.
- Restore verifies identity and bytes and creates manual membership. Replacement
  bytes require explicit re-add from Dataset. Ignoring an image never deletes it.
- Matching is bounded to 50,000 cached images, persistence to 500 collections and
  50,000 total included/ignored identities, and explicit add batches to 5,000.
  Source hashing runs in cancellable workers. Paged UI does not render every row.

### Final automated evidence

**156 distinct focused checks pass**, combining the latest applicable receipts
below. Superseded runs are not added to that count. All receipt paths are relative
to `.tmp/collection-workflow-20260916/`.

| Check | Evidence |
| --- | --- |
| Durable collection storage, exact restore, schema upgrade and interrupted rule publication | 25 passed, `final-store.xml` (6.53 s). Includes stale source/group, mutated preview, replacement bytes, unknown fields, before/after recovery and unchanged-refresh no-op. |
| Rule matching | 11 passed, `final-ui-rules.xml`. Includes 10,000 cached images, ALL/ANY per term, exact word boundaries, excluded/missing/unloaded/out-of-scope libraries, incomplete evidence and cancellation. |
| Collection controls and real-store end-to-end flow | 25 passed, `review-ui.xml` (1.72 s). Includes preview→save→remove→restore→Build, paged rows, visible View action, draft/cancel/failure guards and a concurrent change between apply and reload. |
| Dataset bridge | 7 passed, `final-storage-dataset.xml`; includes exact context selection, independent Dataset-scope guard and protected preview reuse. |
| Ribbon and shared gallery | 11 + 6 passed, `final-core-entrypoints.xml`; exact command scope and readable-but-not-writable source behavior. |
| Training goal and candidate review | 35 + 11 passed, `core-goal.xml`; unchanged after that receipt, including profile-specific recommendations and output-intent mismatch refusal. |
| Test routing | 25 passed, `integration.xml`; unchanged after that receipt. |
| Supported-1080p captures | 7 views, zero detected layout issues, `visual-review/report.json`; collection states at 1040×760 and training goal at 1000×900. Includes source/runner/version provenance. |

Primary visual inspection covered Included Images, Ignored Images, rule results
and training goal. Earlier captures exposed a clipped origin header and an overly
tall rules panel; these were corrected before the final receipt. Review also
corrected word-boundary matching, missing-library/scope handling, mutable preview
publication and the publication/reload race. The passing synthetic checks do not
prove a person understands the controls or that a trainer executes this intent.

The consolidated comprehension review above remains open. Unchanged generation
and resolution steps need not be repeated if already reviewed successfully.
`TRN-07` and `UI-06` remain unchecked; `UX-01` remains ongoing. On 2026-09-16 the
user explicitly requested committing this checkpoint and continuing the next
batch. That authorizes the local commit without claiming an unreported passing
comprehension review. The preceding
training-package cancellation milestone is already committed as `d19b098b`.
The shared checkout also advanced to the independent history-planning commit
`d7c75135`; its documentation was preserved. No unrelated dirty changes were
absorbed into this collection extension. The first metadata-only checkpoint
became stale while the final ledger was being written; the subsequent metadata
checkpoint passed after edits settled without rerunning unaffected tests. Its stdout is retained
in `checkpoint-review.log`; its knowledge-only status does not claim completion
of the planner's conservative 238-module/full-checkpoint selection.

## Journey-preservation continuation — 2026-09-16

**Scope:** `UI-06` / ongoing `UX-01`, `BUG-234`, `BUG-235` and the incidental
`BUG-236` wording correction. This is the
dependency-safe approved clarity continuation after C2a's automated candidate,
not a new feature parent or a claim that pending user acceptance passed.
Starting checkout: clean `1e156993`. The user's subsequent 2026-09-16 commit
request authorizes one local checkpoint, without a version bump or distribution.
The consolidated workflow review remains open.

Product fit: let a user move between collection, goal and exact generation
request without losing context or silently changing settings. Reuse the existing
collection store, Dataset frozen handoff, generation plan, model guidance and
job services; preserve source evidence, explicit launch, cancellation and Ingest
return. One bounded worker audited the collection route and implemented its
return correction; the coordinator integrated and reviewed the whole change.

### Change-to-check map

| Owned paths | Behavior and selected checks |
| --- | --- |
| `qt_app/generation_dialog.py`, `tests/test_generation_dialog.py` | Zero/unspecified/out-of-range saved request round trips; edit only changed controls; guided/expert preservation; six keyboard next-step states; existing preflight, source and recovery regressions. Direct consumers: generation planning/workflow, model selection and guidance tests. |
| `qt_app/concept_group_dialog.py`, `qt_app/dataset_page.py`, their concept/plan UI tests | Same collection and paging after goal Cancel; frozen full membership on acceptance; no work on cancel; shutdown/stale scope/reentrant guards. |
| `tools/generation_visual.py` | Existing nine dialog states plus zero/unspecified, keyboard next-step and disclosed advanced-value states in an isolated profile. |
| `qt_app/resolution_dialog.py`, existing SwarmUI changelog entry | Text-only correction of two pre-existing design-language failures; exact `test_design_language.py` gate. No resolution behavior or layout changes. |
| Changelog, roadmap, backlog, investigation and this ledger | Current collection-first entry points, bug ownership, exact remaining criteria, documentation/link and status audits, whitespace. |

The initial generation planner preview selects 69 modules through the broad
generation/shell mappings; the final complete owned-path preview in `plan.json`
selects 242 modules with no unknown paths. Only the owning
dialog/controller and direct handoff checks apply. This continuation changes no
package writer, library cache, navigation shell, trainer or runtime adapter, so
it does not repeat the whole application or C2a scale gate. Synthetic test and
capture runtimes are machine evidence, not human time-to-reviewable-plan.

### Evidence

New capture and JUnit receipts are under `.tmp/ui06-journeys-20260916/`; worker
checks are recorded with their exact commands below. The initial `reproduction.xml` retains
three failures before the sampling correction; the subsequent pass follows a
source correction, not an unexplained same-input retry.

- `generation-guidance.xml`: 68 passing tests covering the generation dialog,
  neutral planning, model-selection consumers and model-guidance UI. Includes
  the existing novice recommendation → expert override → restore regression.
- `generation-final.xml`: 31 passing dialog and Dataset-generation handoff
  checks after final presentation adjustments. Its 24 dialog checks supersede
  the corresponding earlier results; these receipts contain **75 distinct
  passing generation/guidance checks**, not 99.
- `generation-visual-final/report.json`: 12 captured states, zero detected
  layout issues. Primary inspection confirms visible zero/unspecified values
  and the explicit saved-value notice above the simple sampling fields.
  The runner also verifies keyboard focus without plan change or execution.
- Worker command `.venv/Scripts/python.exe -B -m pytest
  tests/test_concept_group_dialog.py tests/test_training_candidate_plan_ui.py -q`:
  **64 passed in 6.89 s**. After a timer/cleanup-only change to the real-modal
  regression, that exact test passed again in **0.94 s**, replacing its prior
  evidence. The remaining 63 tests and application code were unchanged.
- `collection-visual/report.json`: three captured states, zero detected layout
  issues. The real goal modal is cancelled between captures; the same collection
  returns on page 2 of 2 with 101 unchanged members, Build focus and no planning
  task. Primary inspection confirms the restored scope and focused action.
- `wording-final.xml`: **13 passed in 28.59 s** after the two `BUG-236`
  corrections. The combined fresh/reused focused ledger therefore covers
  **152 distinct passing checks**. Documentation/link and bug-status audits plus
  `git diff --check` pass; the final audit outputs are `documentation-final.log`
  and `backlog-final.json`.

The worker inadvertently started a coarse owned-only checkpoint. Its final
`.tmp/test-checkpoints/d273d9716a01/report.json` is **stale**, not passing or
current evidence. Its design-language log `027.log` exposed `BUG-236` before
correction: the resolution label and overlong existing SwarmUI release note.
Both are confirmed in starting HEAD; the bounded correction preserves their
meaning. No results from that stale broad run count toward this handoff and no
full-suite completion is claimed. Source edits after its snapshot explain the
stale status; retain the failed wording checks and their corrected receipt.

Prior collection storage/rule, frozen-plan and 10,000-image evidence remains in
the collection-first section above for its unchanged code. It is not counted
as a fresh full-suite run. The generation and collection boundaries together
have **139 distinct passing focused checks** and **15 captured states**, with
primary visual inspection of the changed sampling and collection-return states.
Only the affected captures were repeated; no real image/model data or runtime
execution was used.

### Best steps for testing this continuation

Use this as the beginning of the existing consolidated comprehension review;
do not repeat already accepted generation or resolution steps without a finding.

1. Open **Dataset → Training → Training Collections…**, select a populated
   collection and choose **Build Training Data…**. Cancel the goal dialog.
   Expect the same collection, same member page and Build focus. Try again and
   proceed: the review must use the full collection, even when Dataset has a
   different selection. Stop at candidate review; no training run is needed.
2. In generation planning, choose **Specific Seed** and enter `0`. Save and
   reload the plan, then change only the goal or prompt.
   Seed remains `0` and untouched values remain
   unchanged. Review the exact diff in Review/Advanced.
3. Activate **Show Next Step…** using the keyboard. Expect the relevant control
   to be visible and focused, with no connection check, submission or Ingest
   transfer until you explicitly activate that action. Report any remaining
   point where scope, consequence or next action is unclear.

Automated correction evidence does not prove comprehension, live generator
output, trainer execution or complete accessibility. The configuration-wide
restore gap and runtime-setup return remain explicitly dispositioned in the
[current journey audit](INTEGRATED_WORKFLOW_INVESTIGATION.md#current-journey-audit--2026-09-16).
`UI-06` and affected feature review gates remain open. The next useful boundary
is this one user workflow review; bounded feedback stays under `UX-01`, routed
Sol / Medium unless it reveals a material authority/design ambiguity.

## Seed-choice follow-up — 2026-09-16

The user requested **Same Seed**, **Specific Seed** and **Random Seed** after
reviewing the generation entry point. This is the same `UI-06` / `UX-01`
continuation, with request semantics owned by `GEN-08`; prior uncommitted
collection and wording corrections are preserved.

Product fit: make seed reuse and variation accessible through the existing
neutral plan, with immutable source metadata, exact saved choices, deliberate
preflight/submission and normal Ingest lineage intact.

Change-to-check map: `core/generation_planning.py` resolves explicit seed choices
and updates only matching single-seed stage references; generation-planning tests
cover source preservation, range/zero validation, distinct and multiseed stages,
choice persistence and reroll. `qt_app/generation_dialog.py` presents the choices
without expert disclosure, invalidates prepared requests and blocks invalid seed
submission; dialog tests cover loaded-source restoration, missing source, exact
random save/load, unrelated edits and invalid input. Existing execution, Dataset
handoff and model-selection consumers form the affected integration boundary.
`tools/generation_visual.py` adds normal-view Specific and Random captures.

The initial planner maps these paths to 137 modules and a full-checkpoint flag
through coarse shared-core/tooling rules. This is an additive method on the
existing immutable generation plan with local dialog callers; no schema,
shared startup, runtime adapter or other workflow changes warrant that expansion.
The selected focused checks and generation captures cover its direct consumers.

**Behavior:** a recorded source seed, including zero, defaults to Same Seed.
Without one, Same Seed is disabled with an explanation; choose Specific Seed or
Random Seed. Selecting Random Seed resolves a supported number immediately and
shows it. **New Random Seed** always changes that current number. Save/load,
view changes, prompt edits, preflight and retry retain it; it is not rerolled at
submission. Specific Seed remains distinct even when its number happens to equal
the source seed. Advanced seed edits invalidate stale choice labels. Distinct
stage seeds remain inspectable and retain the existing adapter refusal instead
of being silently flattened.

Receipts are under `.tmp/ui06-seeds-20260916/`. The initial combined run retained
96 passes and four failures; those exposed a test insertion error and missing
handling of the planner's validation exception, both corrected before the final
dialog run. A new adapter test initially expected the wrong return type from
revalidation; its assertion was corrected to the existing session contract.
These initial receipts remain diagnostic history, not final passing evidence.

**Final evidence:** 101 distinct focused checks pass across planning, dialog,
execution, Dataset generation handoff and model-selection consumers. Reuse the
unchanged passing cases from `seed-checks.xml`, replace the dialog with the
30-pass `dialog-reviewed.xml`, and use the 20 unchanged execution passes from
`execution-final.xml` plus the corrected new case in `adapter-final.xml`.
`visual-reviewed/report.json` contains 15 synthetic captures with zero layout
findings; Same Seed, Random Seed and missing-source views were inspected.
The missing-source capture explicitly shows and settles the dialog before
capture; the earlier unshown-widget capture is superseded.
The final four-document structural/link audit and `git diff --check` pass.
No live generation, full-suite or release result is claimed. Prior collection
and wording evidence remains applicable to its unchanged inputs. The user's
2026-09-16 commit request authorizes this combined local checkpoint; broader
manual acceptance remains open.

**Best steps for testing:** in generation planning, confirm the three labels
are visible without Show Expert Settings. Choose Specific Seed and enter `0`,
then Random Seed and note its number. Save/reload and edit a prompt: the random
number should remain unchanged. Use New Random Seed to change it, then Same Seed
to return to the image's recorded number. An image with no recorded seed should
explain why Same Seed is unavailable. No live generation is needed for this
focused extension of the existing consolidated review.

## Saved training recommendation — 2026-09-16

Selected chunk: finish the configuration-wide restoration gap under the already
approved `UI-06` / `UX-01` clarity direction. Starting checkout `5637c4d3` was
clean. A bounded audit found the independent bug corrections already implemented;
their recorded normal-app gates remain open. Accepted C1 backlog administration
is separate. This task adds no commit, installation, execution or release authority.

Product fit: let a user recover the saved training advice after expert edits,
using the same immutable configuration, candidate plan, validation and draft
store. Preserve selection, Image Knowledge, model identity, permissions, exact
evidence and deliberate training execution. Everything here uses synthetic data
and works without network or machine inspection.

### Change-to-check map

| Owned paths / consumers | Selected checks and expansion trigger |
| --- | --- |
| `core/training_configuration.py` | Pure saved-snapshot restoration, supported version/order/scope/value validation, immutable original and preservation of nonrecommended settings. Expand only if serialization or schema changes. |
| `qt_app/training_candidate_plan_dialog.py` | Exact diff, accessible details, cancel/apply, outer cancellation, stale-preview refusal, unavailable snapshot, local validation and exact untouched values. Direct consumers are candidate selection, model guidance UI and saved drafts. |
| `tests/test_training_configuration.py`, `tests/test_training_candidate_plan_ui.py` | Focused regressions, full supported seed range, historical saved advice, exact small learning rate, explicit plan application and draft reload. |
| `tools/training_recommendation_visual.py` | Synthetic light/dark saved, edited, preview, restored, missing-snapshot and precision-limited states. No shared-shell changes justify a seven-page/full visual run. |
| Roadmap, design, investigation, backlog, changelog, this ledger and creation map | Targeted structural/link audit, backlog consistency, map validation and whitespace review. |

The planner maps the initial core/dialog/test scope plus the existing visual
entry point to 221 modules and a full-checkpoint flag through coarse domain
rules. The dedicated new runner maps to 67 tooling modules, with no unknown
paths. Neither reflects this additive, local configuration method's actual
consumer boundary. Use the focused ledger below; do not call it full-suite or
release qualification. No schema, storage writer, trainer adapter or shared
startup behavior changed.

### Delivered behavior

**Restore Saved Recommendation…** opens an exact before/after table with the
saved profile, scope and per-setting reason. Selecting a row exposes its complete
values and explanation through keyboard-accessible read-only detail. Restore
Saved Values changes only the settings draft; Use These Settings applies it via
the existing candidate-plan service. Cancel at either level preserves its
parent. A changed-during-preview draft requires a new preview.

The operation restores all fields owned by the saved recommendation and clears
their override reason. It preserves model identity, output name, trigger/class
terms, seed, evidence, image scope and permission review. Missing, malformed or
unsupported snapshots disable restoration with an explanation. Fresh advice
remains the separate Models & Guidance route in the training goal. This action
does not discover hardware, contact a provider, acquire resources or start a job.

`BUG-239` was found in the same settings boundary: the old dialog reconstructed
untouched values from rounded/clamped controls. The correction tracks rendered
values and changes only edited fields, displays exact retained precision-limited
values and supports the entire existing unsigned 32-bit seed range. A restored
small learning rate therefore survives unrelated edits and saved-draft reload.

### Verification and limits

Evidence is retained under `.tmp/ui06-handoff-restore-20260916/`.
Core-worker command, with plugin autoload disabled:
`.venv/Scripts/python.exe -B -m pytest tests/test_training_configuration.py -q`
passed **46 tests in 2.82 s**. The pure core implementation and tests were
reviewed during integration; the worker owned only those two files.

`focused.xml` records the candidate dialog, model-guidance UI, saved drafts and
candidate selection: **93 passes and one focus failure**. The restored settings
were correct, but closing the nested preview left the parent window inactive.
`modal-final.xml` retains a second failure proving that event pumping alone did
not fix it. Activating the parent before focusing Use These Settings corrected
the behavior; `dialog-final.xml` records **42 passing dialog tests in 6.15 s**.
Retain the 52 unchanged neighboring passes from the initial run; the final
dialog result replaces its 41 earlier passes and failed case.

An independent read-only review found no actionable issues in the core, UI,
regressions or synthetic runner. Final keyboard checks also cover cancellation
return focus and full selected-row reasons. `dialog-reviewed.xml` contains
**43 passing tests in 7.20 s**, replacing `dialog-final.xml` and adding the
explicit apply → save draft → reload integration case. Alongside the 46 core
checks and 52 unchanged neighboring passes, this is **141 distinct training
checks**. No worker or earlier run is double-counted.

`integration-wording.xml` retains the passing save/reload check and 12 passing
design-language checks plus one pre-existing changelog failure. The failed
595-character Resolution bullet is present in starting HEAD; splitting its two
topics preserves all claims and is recorded under `BUG-236`.
`wording-final.xml` passes that exact corrected check. The combined final ledger
therefore covers **154 distinct passing checks**.

`visual-final-source/report.json` contains **12 light/dark captures with zero
layout findings**, application version `0.99.0-alpha.1`, base Git revision,
runner hash, source fingerprint and runtime identity. All final images match
the inspected `visual-reviewed` images byte-for-byte; prior candidate captures
remain historical. Scope/status, exact changes, selected-row detail, missing
snapshot, precision notice and fixed actions were inspected at supported 1080p.
This is synthetic layout/interaction evidence, not a live trainer or user
comprehension result. The seven-document structural/link audit passes with zero
broken links; the backlog audit and navigation map (196 targets, zero errors)
pass. Whitespace review passes. No full-suite or release gate is claimed.

### Best steps for testing

Add this short check to the existing consolidated clarity review:

1. From a training collection, Build Training Data and open Training Setup →
   Configure Handoff. Change Image Repeats or Epochs and give a reason;
   also change the output name or seed.
2. Choose Restore Saved Recommendation. Check the exact changed values and
   reasons, then Cancel: the edits should remain. Open it again and restore:
   recommended values return, while your output name and seed stay unchanged.
3. Use These Settings, save the training draft and reopen it. The same restored
   settings and image scope should remain. Cancelling the outer settings window
   instead must leave the plan untouched. No training run is needed.

The bounded implementation is complete; subjective comprehension and the wider
feature acceptance gates remain open under `UI-06`. The next dependency-safe
boundary is this consolidated workflow review and any bounded feedback under
`UX-01` (Sol / Medium). No new feature, package or live-data task is started.
The user's subsequent 2026-09-16 commit request authorizes the local source
milestone together with the collection layout continuation below.

## Training collection action placement — 2026-09-16

User-requested continuation of `UI-06` / `UX-01`, tracked as `BUG-240` under
the existing `TRN-07` collection workflow. Preserve the earlier uncommitted
saved-recommendation changes. Product fit: make collection creation and the
training-plan handoff follow Ingest's start-left/finish-right direction, reusing
shared buttons, empty states, collection storage, membership rules and the
existing plan signal. Exact Dataset selection, Image Knowledge, stale-write
guards, recovery and deliberate training execution remain separate authorities.

### Change-to-check map

| Owned paths / consumers | Checks and expansion trigger |
| --- | --- |
| `qt_app/concept_group_dialog.py`, `tests/test_concept_group_dialog.py` | Start/finish placement, empty/load failure, required name, local cancel, exact selection counts, busy/dirty/stale guards, membership/rules and plan-return behavior. Expand only if shared services or handoff semantics change. |
| `tools/training_collections_visual.py` | Real synthetic store and background jobs; eight states in both themes at a 1040×760 dialog within supported 1080p. No live profile or library access. |
| Existing collection store/rules and candidate-plan UI | Retain focused core/rule tests and direct downstream dialog coverage; no new schema or storage writer. |
| Roadmap, design, backlog, changelog, this ledger and creation map | Targeted documentation/backlog/navigation audits and whitespace review. |

The source/test planner maps to 67 modules across collection and shared-shell
domains; the new runner maps to 67 tooling modules, with no unknown paths or
full-checkpoint flag. Those coarse mappings exceed this local dialog change.
Run the affected behavior and specialized visual runner, not a shared-shell,
full-suite, packaging or trainer-execution gate.

### Delivered behavior

Create Collection is the primary top-left action. Build Training Data is the
primary bottom-right continuation, visible for saved collections and enabled
only when the existing membership/readiness/draft checks pass. Close stays on
the left. Create/save, selected-member changes and Save Rules finish at the
right of their own sections; Save Rules stays outside scrolling content.

Before creation, a shared empty panel replaces the inactive editor and member
table. Saved empty collections explain how to add images; irrelevant pagination
and zero-selection actions stay hidden. Short action labels retain exact counts
in nearby scope text and tooltips. Cancel Changes restores the saved details or
prior collection without a write; creation requires a name and focuses it.
Loading and failed loading remain distinct from an empty collection store.

### Verification and limits

Evidence: `.tmp/ui06-collections-layout-20260916/`. The initial dialog run
retains five failures caused by assertions on deliberately moved/shortened
copy and 21 passes. Updated assertions check the new labels and retained exact
counts. `focused.xml` records **108 passes** across the complete collection
dialog, collection store, collection rules and candidate-plan UI tests.

Visual inspection found selection guidance centering vertically away from the
creation form while membership tabs were hidden. Explicit top alignment fixes
it. `final.xml` records **29 dialog and three product-wording passes** after
that correction. Reuse the 79 unchanged core/rule/downstream passes: **111
distinct passing checks** for this continuation, without double-counting reruns.

`visual-reviewed/report.json` records **16 captures, zero geometry findings**,
source/runner/version identity and synthetic provenance. Representative final
empty, create, create-and-add, saved-empty, selected, unsaved, automatic-rule and
ignored-member states were visually reviewed across light/dark themes. Initial
captures remain historical. A read-only independent review found no actionable
issues in action placement, cancellation, recovery or the plan handoff. The
final adjustment changes only selection-label sizing/alignment.

The six-document structural/link audit passes. The backlog audit has zero
errors, navigation validation resolves 203 targets with zero errors, and
`git diff --check` passes. The index was empty at implementation handoff.

This is synthetic layout and interaction evidence, not a normal-app subjective
acceptance, live-library check, hardware/trainer run or rebuilt alpha. The wider
UI audit is coordinated separately with disjoint application-file ownership.
The user's subsequent 2026-09-16 commit request authorizes one local source
milestone for this continuation and saved recommendations. The separate broad
UI audit remains outside this commit; no distribution or release is authorized.

### Best steps for testing

1. Open Training Collections and use Create Collection at the top left. Enter
   a name, cancel once, then create it. The empty collection should explain how
   to add images; Build Training Data should remain disabled until it has members.
2. Select images in Dataset and use Add to Collection. Confirm the exact image
   count, then add them using the action at the bottom right of the member area.
   Editing details should disable continuation until saved or cancelled.
3. Use Build Training Data at the bottom right. Cancel the next dialog and
   confirm the same collection is still selected. No training run is needed.

Fold this into the existing consolidated `UI-06` workflow review. Parent and
feature acceptance gates remain open; this continuation starts no new feature.

## Consolidated acceptance walkthrough — 2026-09-16

This groups the remaining manual checks for the 14 open findings after C1
reconciliation. It is a review plan, not a passing review or completion of all
feature parents. Use the current development app and a small disposable image
set, test records and output location. Keep real training, downloads, generation
and resizing outside this review. No screenshots or private content need to be
shared. The previously accepted C1 behavior does not need another review.

### 1. Restart, navigation, inspection and Ingest counts

1. Let startup settle; visit Dataset and Ingest, then close and reopen unchanged
   twice. Completed statuses should be reused; necessary work should explain
   its reason and show truthful progress. Visit Dashboard, Ingest, Dataset,
   Review Center, Rules & Automation, Tag Encyclopedia and Setup in both
   directions. The ribbon must follow the page and navigation must remain usable.
2. Select a disposable Dataset image. Use **Review Resolution**, then
   **Inspect Dimensions**: look for loading, result or an actionable retry, an
   opened dimensions report, and removal of only the completed inspection's
   activity from the footer. Leave unrelated active work visible.
3. In Ingest, compare stage totals, a filtered subset and selected images.
   Totals belong in stage tabs; the preparation summary must name the actual
   action scope. **Select Page** and **Select All** must retain different scopes
   without repeating the same total throughout the controls.

Owners: `BUG-207`, `BUG-238`, and only `BUG-224`'s later count-consolidation
slice. Retain the [performance lifecycle evidence](PERFORMANCE_ARCHITECTURE.md#2026-09-16-coordinated-performance-completion-review)
and each finding's inspection/footer/count regressions. This small review does
not establish large-library timing, training-package throughput or resize quality.

### 2. Collection, saved training settings and setup clarity

1. Open Dataset's Training Collections. **Create Collection…** starts at the
   top left. Cancel creation once, then create a test collection; empty-state
   guidance should explain membership and **Build Training Data…** should be
   disabled until members exist. Add selected test images using **Add to
   Collection…** and check the count. Unsaved detail edits must block
   continuation until saved or cancelled.
2. Use **Build Training Data…**, cancel its next decision, and confirm the same
   collection/member page and Build focus return. Retry to candidate review:
   scope must use the collection's saved membership rather than a different
   Dataset selection. No trainer run is needed.
3. Follow the [saved-recommendation steps](#saved-training-recommendation--2026-09-16)
   once: change recommendation-owned settings and an unrelated output name or
   seed; preview restoration, cancel once, then restore. Save/reopen the draft
   and confirm exact restored values, preserved unrelated choices and scope.
   The extreme-precision cases remain automated evidence; do not construct them
   by editing files manually.
4. Open guided trainer setup far enough to review the beginner action,
   alternatives and full license details. **Set this up for me** should be easy
   to find, with readable review/details and a clear return path. Stop before
   approving acquisition or installation.

Owners: `BUG-240`, `BUG-235`, `BUG-239`, `BUG-237`. Retain the collection,
recommendation and guided-setup focused tests/captures recorded in their
findings. Installation, execution, hardware fit and output quality stay separate.

### 3. Saved generation request and keyboard guidance

1. Open a generation plan, choose **Specific Seed**, enter `0`, and save/reopen
   it. Change only the goal or prompt and confirm the seed stays zero and other
   sampling settings remain unchanged. For an existing disposable saved plan
   with unspecified or advanced values, those values must remain visibly
   preserved; automated round-trip cases cover values unavailable to simple controls.
2. Use **Show Next Step…** by keyboard. It should reveal and focus the relevant
   decision without changing the plan, contacting a generator or submitting work.

Owner: `BUG-234`. Exact zero, unspecified and out-of-range values retain their
automated saved-request coverage. This review does not qualify live generation
or result return to Ingest. The separate GEN-09 runtime review remains deferred.

### 4. Ordering, rules and later Tag-edit corrections

1. In **Arrange Caption Order…**, move a compatible same-Parent category/Tag
   across output groups, testing above and below insertion. Confirm selection
   stays visible; cancel a move and try an incompatible one to check unchanged
   state and explanation. Exercise Undo/Redo and save/reopen the test ordering.
2. In Rules & Automation, check policy Save remains outside scrolling content.
   Compare fingerprint and reuse-age defaults through Dataset and Image Data's
   shared preparation dialog. In conflict authoring, check one selected-rule
   form, understandable matching modes/examples and Any/All exceptions, and
   consistent staged Tag-chip editing. Cancel without applying unrelated rules.
3. Remember a discovered test Tag with its category, then return to Review
   Center. Its review category and unrelated completed work should remain;
   refresh should affect only matching paths.
4. Exercise the later repeated-focus/**Save Tag** correction: one short edit
   must not open overlapping save/rename reviews or leave the app unresponsive.
   For a test Character Identity/Source Tag lacking a typed record, open
   Character Knowledge and verify reviewed setup or an explicit ambiguous-match
   decision. Check **Use Selected Source** names the selected result and
   **Create New Source** names the typed result. Test cancellation and search
   Enter without an unintended source save. Keep Tag and image saves separate.

Owners: `BUG-221`, `BUG-220`, `BUG-219`, `BUG-217`, and the later `BUG-208` /
`BUG-068` slices. Retain their ordering, rule/default, vocabulary-refresh,
reentrancy and character/source regressions and captures. Do not repeat the
C1-accepted earlier source-creation or Image Data save/reopen journey.

Record pass/fail by journey and ID, the action order, and any confusing choice,
lost selection, stale activity or repeatable stall. An issue stays with its
existing owner; do not infer that any crash has BUG-207's earlier cause. Only
explicit results close the matching manual gate. Preparing this walkthrough
requires document/link and coverage checks, not rerunning unchanged app tests.

## Generation source access — 2026-09-16

`BUG-252`, owned by `GEN-08` / `UX-01`, removes the source-entry dead end.
Product fit: selected-image planning reuses the canonical generation workspace,
preserves source evidence and identity, and leaves remote execution and Ingest
sharing boundaries intact. Local Only means local storage without sharing or
uploads; it does not exclude local application working data or local generation.
Thumbnail blur stays a display choice. This user clarification supersedes the
previous source-role hold without authorizing hosted inspection of user data.

Change-to-check map: `qt_app/generation_workflow.py` and its direct workflow
tests own this correction; the privacy/UI contracts, changelog and bug log record
its meaning. Selection and Image Data entries share the same fix. Check ordinary,
Local Only and unclassified fixtures with blur on/off; preserve raw source and
default-unselected knowledge, detect changed bytes, and keep submission review.
Use direct workflow/planning/dialog tests, execution transport/backend guards,
and Ingest boundary-consent tests. The planner selected 75 modules through its
broad shell mapping; no shared shell or renderer changed, so this ledger retains
focused evidence instead. Additional gates apply only if these boundaries fail.

Consistency review: reuse Dataset selection, the existing generation dialog,
and the existing Ingest transfer review. No new dialog, command, reveal, or
library-role change is required. Capture the actual entry into the planner at
supported 1080p in both themes, using synthetic image evidence only.

Verification results and capture provenance are retained under
`.tmp/generation-source-access/`: **146 checks passed** in
`local-only-final.xml` across workflow, planning, dialog, execution and Ingest
import tests. Six synthetic source-entry captures in `final-views/report.json`
passed geometry checks and visual inspection in light/dark themes. The initial
capture harness lacked explicit font registration; its unreadable captures are
superseded by the final run using registered Segoe UI fonts. Documentation and
backlog status audits passed; `git diff --check` passed. The initial expanded record-entry fixture
incorrectly kept an unsaved in-memory state after writing its sidecar; reloading
the fixture fixes that test setup. This was not an application failure. Final
checks supersede that attempt. Real images and GPU generation were not used;
this correction does not qualify a new runtime or complete the parent roadmap.

## Generation model-choice clarity — 2026-09-17

`BUG-254` (`GEN-08` / `UX-01`) responds to the confusing Resource role dropdown.
Product fit: make main-model and optional-component decisions explicit using the
shared `MOD-01` selector, existing request revisions and Review removal owner.
Source evidence, exact model verification and adapter preflight remain unchanged.

Request now shows Choose Main Model beside its current selection, plus a labelled
optional section with Add LoRA, Choose VAE, short explanations and selected
additions. Review / Remove Models navigates to the existing selected-resource
table. Choosing another VAE replaces earlier VAE selections, retaining checkpoints
and multiple LoRAs. Less common roles and manual generator names are expert
controls. Showing expert controls changes no values; keyboard guidance reveals
the manual field when the picker is unavailable. The default 1000x860 dialog
keeps normal model actions and their summaries visible at supported 1080p.

Change-to-check map: `qt_app/generation_dialog.py` owns the actions and summaries;
`tests/test_generation_dialog.py` verifies typed picker dispatch/cancel, expert
visibility, busy gates, VAE replacement and save/reload; the existing generation
workflow tests cover its callers. The shared browser/registry is unchanged.
The canonical generation visual harness covers the affected request/review and
keyboard states. The conservative planner selected 142 modules without a full
checkpoint gate; checks were limited to the affected boundary.

Verification: 73 generation UI/workflow tests passed. Final synthetic visual
report `.tmp/generation-model-actions-20260917/visual-03/report.json` contains 22
passing captures; normal model actions in dark/light and expert/Review states
were inspected. An initial harness run mixed retained-job history into its
fresh-request keyboard-focus check; that fixture now clears history before the
fresh-request assertion. No runtime connection, model execution, real model
inventory or Local Only content was accessed. This is a source fix, not a release
or broad `GEN-08` acceptance claim.

User acceptance: after restarting the development app, choose a main model,
optionally add a LoRA or choose a VAE, and use Review / Remove Models to check
the set. The purpose of each action and the current selections should now be
clear without operating the expert component dropdown.

## Generation workflow audit — 2026-09-17

`BUG-255` through `BUG-257` improve the complete request, connection, exact model,
saved-plan, submission, retained recovery, Ingest and outcome-review journey.
Product fit: reuse the neutral plan, shared model selector, job/receipt services,
Ingest preview and verified transfer history; preserve exact source evidence,
explicit submission, unreviewed Ingest results and recovery copies.

The closest mature workflows are the shared model selector and Add Images
preview. Generation now supplies its exact role/family and transfer authority to
those owners. The justified difference is source preservation: generated results
must be copied into Ingest because retained recovery and outcome verification
still need the originals. Ordinary Add Images copy/move choices are unchanged.
The existing preview explains the blocked move; no second transfer service was
introduced. Retained generation output is working/recovery state, not an
additional user-configured backup folder.

Change-to-check map: `generation_dialog` owns connection/binding invalidation,
busy request gates, preflight snapshots and history intent; its focused tests
cover those transitions and terminal-to-new-request guidance. `generation_workflow`,
Models and training callers retain exact declarations and inject normal transfer
history. `generation_execution.record_outcome` verifies that history before
accepting reviewed observations. `ingest_import` and its page entry point preserve
the retained source; their tests cover ordinary transfers plus copy-only results.
No registry, receipt or persisted request schema changed. The planner's initial
77-module recommendation included broad core/shell suites and a full-checkpoint
flag; bounded consumer review justified the seven affected modules below instead
of unrelated shell/full-suite execution. No release, migration or scale gate is
claimed. The final planner preview and scope are retained in the local checkpoint.

Verification: **205 tests passed** in `tests/test_generation_dialog.py`,
`tests/test_generation_workflow.py`, `tests/test_generation_execution.py`,
`tests/test_generation_planning.py`, `tests/test_training_workflow_controller.py`,
`tests/test_model_workspace_ui.py`, and `tests/test_ingest_import.py`.
Evidence: `.tmp/generation-workflow-audit-20260917/final-tests.xml`.
The real shared job/receipt path uses a synthetic generator transport and exercises
submission, hiding/reopening, offline retained recovery, source-preserving normal
Ingest transfer and reviewed outcome. Negative tests reject stale preflight,
ambiguous dispatch without a deliberate choice, retained/hardlinked result paths,
untracked/undone/wrong-source/wrong-purpose transfers and changed lineage.

The 26 captures in `.tmp/generation-workflow-audit-20260917/visual-02/report.json`
pass geometry checks. Keyboard next-step and pending connection states, plus
copy/blocked-move Ingest previews in light/dark, were visually inspected.
The earlier model-actions harness cleared retained history to isolate a fresh
request. This audit confirmed a real navigation defect and removes that workaround:
new-request keyboard guidance now passes with history present. An intermediate
integration fixture lacked the new `preserve_source` argument; updating that fake
to exercise the same production contract restored the full green journey.

Limits: no user library, real models or Local Only data was read, and no live
runtime generation was repeated. The earlier isolated stock-SwarmUI qualification
remains separate evidence. Existing SD1/SDXL single-checkpoint adapter support is
unchanged; selecting a LoRA or VAE still does not establish execution support.
This source fix does not complete `GEN-08` or `GEN-09` or create a distributable.
One optional acceptance walkthrough remains: restart the development app, check
the connection, enter model details and bind, prepare/submit a supported request,
reopen its result and copy it to Ingest, then review that imported copy.
