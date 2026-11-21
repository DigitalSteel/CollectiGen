# Training section implementation — 2026-09-17

User-approved implementation under `UI-06` / `UX-01`, coordinated with the
Generation milestone's `MOD-01` / `MOD-02` work. The [roadmap](ROADMAP.md)
retains priority and acceptance authority.

Product fit: carry Dataset collections into persistent training work using the
existing draft, package, model, Setup, run and recovery owners. Collection
creation and membership stay in Dataset. Exact source snapshots, reviewed
configuration, explicit launch and verified result lineage remain unchanged.

## Change-to-check map

| Owned boundary | Direct consumers and selected checks |
| --- | --- |
| New Training workspace and collection/draft entry | Synthetic Training page tests; Dataset collection handoff and saved-draft tests; affected light/dark 1080p states. |
| Shared training controller and retained run/result access | Controller tests for one owner, reopen, shutdown, recovery and deliberate Generate handoff. Existing execution qualification is reused only for unchanged runtime inputs. |
| Coordinated shell navigation and command routing | Navigation/command tests and the shell smoke capture gate, triggered by a new primary page. The generation coordinator released shared shell/Dataset files before the Training integration. |
| Models and Setup continuity | Shared selector and Setup remain generation-task owned; Training reuses their services and preserves draft state. Model discovery never grants trainer compatibility. |
| Documentation and navigation references | Documentation audit, roadmap read-back, codebase-map validation and diff checks. |

Closest mature workflows: Dataset collections and candidate/package reviews,
the shell-owned TrainingWorkflowController, Models browser and persistent
Generate. Training composes these rather than introducing a second collection,
model, configuration, scheduler or run authority.

## Scope and review boundary

Complete collection selection, existing saved-plan/configuration/package flow,
shared model/setup access, retained runs/recovery and verified-result handoff.
New trainer adapters, video training, live user-data training, resource downloads,
publication and distribution are outside this implementation.

## Implemented behavior

- Training is primary page 8, following Generate at page 7; existing page indices
  remain stable. Dataset keeps collection creation, membership and rules.
- A background, 100-row catalog reads the canonical collections/drafts stores.
  Search, empty/error states, exact selected-record rechecks and cancellation
  never inspect the selected images or grant training readiness by themselves.
  Deferred Dataset startup rechecks the same saved identity again on delivery;
  changed/deleted records remain held. Cancelling a pending start invalidates
  its exact request, so a later Dataset-ready callback cannot start it.
- Dataset Build Training Data enters Training. Static collections use their
  reviewed snapshot; automatic-rule collections use the existing Dataset
  refresh before handoff. Draft resume preserves its exact original scope.
- The canonical candidate review lives in a bounded Training pane with fixed
  goal, task navigation and completion actions; long setup details scroll inside
  their task. Exact provenance and draft differences remain in Manifest Preview.
  Leaving the page, opening Models or opening Trainer Setup preserves its unsaved
  settings. Save Draft persists through the existing store for application
  restart. One active review prevents conflicting Dataset plan ownership.
- Hidden retained reviews keep the same evidence-refresh identity checks;
  removed/replaced reviews and changed Dataset scope still reject late results.
- Training's Resources/History ribbon uses shared Models, Setup and run history.
  Live review selection focuses existing controller-owned reviews, without
  creating a second run or launching anything. Preparation cancel and app close
  preserve existing Dataset/process recovery and wait for embedded draft saves.

## Verification and remaining review

### Bounded candidate-review layout — 2026-09-30

The whole-review scroll container is replaced by a zero-margin host for the same
canonical dialog. Training Setup owns its content scroller, with Configure
Handoff outside it. Candidate search, paging, correction and Continue/Close stay
visible; task switching retains selection and setup scroll position. A compact
goal/source/count header and one next action replace repeated context. The full
context, base-model identity and detailed draft differences remain in Manifest
Preview; failed-save and changed-evidence notices remain visible. Save Draft is
the same explicit action in the fixed completion row. Ownership, late-result
guards and all package/source authorities are unchanged. Current evidence is
recorded in the usability audit; the older whole-review-scroller evidence below
is historical, not proof of the new layout.

### Destination-cancel continuity — 2026-09-30

The canonical candidate review now requests destination selection before
finishing. Cancel retains the exact dialog, session and pending choices;
service/policy construction or queue refusal releases its reservation and
offers a deliberate retry beside the review. Successful submission alone
retires it, then registers the existing selected-saved-draft retry context.
The same request contract serves embedded Training and modal Dataset consumers.
No plan is reconstructed or automatically saved; source and publication checks
remain in TrainingPackageService. Connected synthetic evidence and remaining
acceptance are recorded in the UI usability audit.

### Interrupted package recovery continuation — 2026-09-29

The exact result review distinguishes incomplete staging removal from publishing
verified staged data and finalizing a published receipt. Cleanup names unchanged
source images and Image Knowledge and leads back to Saved Training Drafts with
no plan selected or automatically built. The service rechecks the reviewed phase
before mutation; the rebuilt-plan publication route pins staged_complete.
Changed phases offer fresh read-only recovery review. Existing staging ownership,
parent/destination, redirect, source and manifest checks remain authoritative.
Dark/light connected cancellation, cleanup and saved-draft return evidence is
retained in the UI usability audit and dataset-collection-to-training journey;
live interruption and human comprehension remain unqualified.

Synthetic checks only; no user library, Local Only material, installed model,
trainer download or live training was inspected or executed.

- Initial affected suite: **131 passed** across page/catalog/controller,
  shared shutdown, candidate plan, collection, command and navigation tests
  (`.tmp/training-section-focused-01.txt`).
- Hidden-review/correction integration: **49 passed** across page/bridge,
  candidate correction journeys, command and shared shutdown tests
  (`.tmp/training-section-focused-02.txt`).
- Final scroll/ribbon/icon suite: **33 passed**
  (`.tmp/training-section-final-ui-tests.txt`). These runs overlap and are not
  additive test counts or a full-suite claim.
- Final recovery review: **95 passed** across page, candidate/package UI,
  collection and shared-shutdown checks
  (`.tmp/training-section-final-recovery.txt`). This adds explicit coverage for
  package progress/cancel visibility, Dataset-load failure and embedded-save
  shutdown. Declining shutdown restores the visible run-review refresh timer.
- Final catalog/continuity suite: **38 passed** across the catalog, page and
  handoff bridge (`.tmp/training-section-final-catalog-continuity.txt`), including
  deferred changed/deleted records, cancelled pending starts and unrelated
  saved-work checks occupying the page when Dataset becomes ready.
- A final continuity run caught the new empty-selector placeholder leaving
  the first open review unselected and a redundant cancel-status call dropping
  its explanation. Both were corrected; the exact follow-up has **16 passed**
  (`.tmp/training-section-final-continuity-02.txt`).
- Focused visual: **17 captures**, light/dark, all reported geometry checks pass
  in `.tmp/training-section-visual-20260917-final/report.json`. The retained review
  fits a 1500 x 900 content area, has no horizontal scrollbar, and Save Draft,
  Continue to Package and Close are reachable by scrolling. Earlier a3's 12px
  height overflow was fixed with the retained scroll container. The coordinator
  inspected populated and retained-review captures; the worker also inspected
  empty, draft, error and open-run states. Final capture includes the explicit
  empty-review placeholder and corrected selected-run behavior.
- Documentation audit passes with zero broken links/duplicate paragraphs;
  navigation-map validation passes with zero errors.
- Planner previews overselect unrelated application domains (174–245 modules).
  Exact affected tests above follow the reviewed dependency boundary instead;
  unchanged training runtime/package qualification is not rerun or re-claimed.

- Shared shell smoke: `.tmp/generate-section/shell-02/report.json` covers all
  **nine primary pages** at 1920 x 1040 with zero reported geometry issues. The
  generation coordinator supplied this common gate; Training's coordinator
  inspected the Training shell capture. The first shell attempt hit an
  intermittent activity-strip assertion; the unchanged assertion passed on
  retry, and the generation ledger retains that unresolved harness limitation.

Source self-review and the independent Training lifecycle review are complete;
their actionable findings were fixed and exercised above. Training integrates
on Generate dependency commit `fc4df518`; its separately reviewed source changes
form a scoped local checkpoint. Generation-owned behavior is not certified by
the Training checks. Application version remains unchanged:
this is an Unreleased source milestone, not a runnable distribution checkpoint.

One consolidated comprehension walkthrough remains after integration: create or
choose a Dataset collection; enter Training; edit/save/reopen a draft; visit
Models/Trainer Setup and return to the exact review; open existing run history
and its recovery/result review. Live GPU execution, output quality and any new
adapter qualification are separate evidence boundaries.

## Execution-owned model preparation — 2026-09-18

The exact Anima Base-v1.0 training owner now uses canonical storage policy/cache
preparation and retains input protection through process and result consumers.
Readiness does not copy. Prepare Exact Run admits the complete exact set; Start
still separately requires the reviewed plan and current native qualification.
Open Preparation/Retry return to an already frozen run rather than allocating a
second one. A busy GPU can retry that same protected plan. Uncertain launch state
cannot be cleared merely because its journal or directory is absent. Explicit
Discard Preparation leaves files intact and releases only safely closed consumers.

Optional successful-use history is recorded only after exact result verification,
using the immutable first admission token; trial results and merely selected inputs
are excluded. Usage preference failures never confer native execution authority.
[Connected storage evidence and limits](C6_C7_VERIFICATION.md#protected-fast-preparation-and-usage-placement--2026-09-18)
own the affected checks and synthetic UI review. Current code fingerprints can
invalidate the previous native qualification; no new live trial or hardware claim
is made. Manual workflow review remains consolidated with the broader milestone.
