# Generation exploration and finishing

Approved implementation: 2026-09-17. Owners: GEN-05/GEN-06/GEN-07/GEN-08,
MOD-02, EDIT-02 and VID-03. Broad parent acceptance remains separate.

## Product fit and scope

Connect alternatives, comparison, selected-result finishing, reusable recipes,
reference-guided repair and video derivatives inside Generate. Reuse immutable
GenerationPlan, exact resources, the shared job coordinator, verified receipts,
protected previews and source-preserving Ingest. No source image facts are
inferred from a generation, and no model is silently substituted or downloaded.

The closest mature workflows are Generate's request/review/result path and
Ingest's selected-item preview and explicit transfer. Batch review authorizes
only its frozen candidates; failed or uncertain execution never silently retries.

## Change-to-check map

- Coordinator: new core/generation_experiments.py and generation_recipes.py;
  new Qt experiment/recipe dialogs and generation_dialog.py integration;
  focused new core/UI tests, existing generation workflow/shutdown checks.
- Reference/repair worker: conditioning and masks, their direct execution
  consumer and mask/reference dialogs/tests. No other execution changes.
- Finishing worker: faithful video processing/worker, image/video finishing
  services and dialogs, result/preview entry points and focused tests.
- Integration: planner preview on all exact owned paths; synthetic complete
  journeys, cancellation/recovery and save/reopen; affected 1080p captures.
  A broader gate is triggered only by changed shared shell/authority or a
  demonstrated regression. No live library, Local Only, installation or GPU
  qualification is part of these checks.
- Docs: roadmap, applicable UI contract, changelog and navigation map; structural
  audit, map validation and diff check before a narrow local commit.

## Implemented workflow

- Alternatives: 1–32 independent candidates, or distinct values for one selected
  comparison axis (seed, steps, guidance, Remix strength, prompts or LoRA weight).
  Review all pending candidates; submit sequentially; pause after the current
  result, cancel, reorder pending entries, retain favorites and reopen groups.
  Reconciliation uses exact plan identity and digest; ambiguous jobs stay unknown.
  Retry requires current confirmed failed/cancelled job evidence and creates a
  fresh plan. Neither a saved row label nor reopening grants execution permission.
  Before any result exists, empty preview and finishing tools stay out of the
  default view. Missing parent generator/model readiness has a visible handoff
  and return to the same saved group; it never bypasses candidate review.
- Choose: compare up to four verified results with protected previews, retain
  favorite choices, reuse selected settings, or send selected outputs to Ingest.
- Finish: selected winners share one retained chooser. Faithful Lanczos resize
  reuses DerivativeStore with exact generation-source verification and creates
  separate versions. Saved final-size goals prefill the chooser. Generative
  refinement starts a source-bound Remix at native dimensions and strength 0.25;
  final-size stages still require normal model/memory/output-plan review.
- References and repair: up to four exact PNG references on the supported Swarm
  Reference Only path; rectangle/ellipse painting; bounded, exact-source mask
  import/export; retained brush, feather, protected-region and undo behavior.
- Recipes: resource identities/weights, sampling and finishing settings, reviewed
  before application. Prompt templates require opt-in when saving and applying.
  No source plan, Image Knowledge, raw source metadata or local paths are saved.
  Masks/references stay attached to the current draft; source-dependent settings
  apply only when their recorded source hashes match.
- Video: extract an observed frame into a separate PNG, Remix or animate it with
  typed frame provenance, and trim a constant-cadence silent clip into a separate
  verified MP4. Ingest receives exact derived-clip lineage and needs-review status.

## Verification and review

The final planner preview (`.tmp/generation-exploration-final-plan.json`) selects
203 modules through generation/shared-shell and broad derivative/training routing
and flags a full checkpoint, with no unknown source paths. Selected direct
consumer checks cover changed adapters, candidate persistence/controller,
recipes, masks/references, derivative transactions, video decoding/processing,
workflow handoff and shutdown. Unrelated shell modules do not broaden this task;
this is affected-boundary evidence, not a full-suite or release claim.

- 132 tests passed across conditioning/execution, masks, experiments, recipes,
  references and finishing, including shared image derivative transactions.
- 104 integration tests passed across GenerationDialog, workflow, Remix,
  reference selection and image shutdown before the final additional
  multi-winner handoff test. These runs overlap and are not summed.
- 73 final integration tests passed across multi-winner finishing, source-bound
  refinement, video finishing/frame handoff, video output processing and shutdown.
- Synthetic exploration captures: `.tmp/ui-review/generation-exploration-20260917-reviewed/report.json`
  reports 10 passing dark/light views. Parent workflow capture:
  `.tmp/ui-review/generate-section-20260917-exploration-final/report.json` reports
  23 passing views. Inspected comparison, recipe, image finishing, request, mask
  and video layouts for readable controls, scrolling and fixed actions. Reports
  retain source/runner identities; later non-layout identity guards are covered
  by focused tests. No normal profile or live media was used.
- Self-review corrected failed-save authorization, uncertain retries,
  same-plan/different-digest reconciliation, duplicate comparison values,
  foreign-group candidates, and invalid winner-upscale handoff before commit.
- Navigation validation passed: 5 reference maps, 372 unique targets, no errors.
  The four-document audit passed with no broken links or duplicate paragraphs;
  the final Git whitespace check passed. The source checkpoint leaves unrelated
  training notes unstaged and does not claim live generator qualification.

## Acceptance boundary

Automated checks use synthetic sources and fake generation responses. They do
not qualify output quality, new models, runtime hardware fit or VRAM estimates.
The new batch is bounded and sequential; each candidate still passes the exact
adapter's ordinary readiness checks. Faithful resizing adds pixels, not detail.
Comparison currently varies one parameter and previews up to four results;
multi-axis contact sheets are not implemented. Reference Only does not provide
independent identity/style control. Semantic segmentation and regional prompt
execution remain unavailable. Video trim currently requires constant cadence;
audio, end-frame controls, loops and true clip continuation are not implemented.
Frame provenance is carried by explicit finishing handoffs; manually reopening
a loose extracted PNG does not infer provenance from arbitrary nearby files.

One consolidated user walkthrough: create three alternatives or guidance values,
pause/resume, reopen the group, compare/favorite a winner, then choose faithful
finish or generative refinement and send the verified result to Ingest. Confirm
originals remain intact. Reapply a saved setup with prompts off, import an
exact-source mask, and use Finish Video to extract/trim a supported verified clip.
Only subjective usability and real installed-model output need user acceptance.

## Repository checkpoint

Starting revision: 43d1b5bb. Preserve unrelated untracked
docs/TRAINING_EXPERIMENTS_IMPLEMENTATION.md. Project Python launch requires
sandbox escalation. This is a development source checkpoint; no version bump,
package, push, tag or release is implied. Broad roadmap parents stay open.

Model-dependent identity/style references, semantic segmentation, regional
prompt execution and video continuation require exact supported adapters.
Unavailable mappings must be explained rather than approximated silently.

## Approved usability integration follow-up

2026-09-17: user approved the audit's concrete corrections and connected UI pass.
Improve discovery and continuity using the same plans, receipts, shared protected
previews, Setup and Ingest. No new execution adapter or source-data authority.

Change-to-check map (starting at 092e3bda):
- Coordinator owns GenerationDialog/Workflow: Results & Queue home, unified
  single-result finishing, additive reference cards, named setup integration and
  plain action language. Check existing dialog/workflow/source/shutdown tests
  plus focused usability regressions and synthetic 1080p states.
- Alternatives worker owns experiment core/dialog and new saved-work browser:
  current LoRA choices, protected result cards, named groups and setups, bounded
  local discovery and explicit import/export. Focus persistence, stale data,
  privacy, selection and sequential-execution tests.
- Finishing worker owns image/video finishing dialogs and bounded video helper:
  per-winner sizing, aspect lock/presets, previews, saved derivatives, visual trim
  selection and extracted-frame Ingest handoff. Check exact lineage, recovery,
  cancellation and direct UI consumers with synthetic media.
- Integration owns video/image workflow handoffs, documentation/navigation and
  consolidated affected tests. Preview all owned test paths; broaden only for a
  changed shared boundary or demonstrated regression. Preserve unrelated
  docs/TRAINING_EXPERIMENTS_IMPLEMENTATION.md. No live data/GPU or downloads.

Status: implemented and automated verification passed; consolidated user
acceptance remains open.

Delivered:
- Results & Queue holds recent jobs, preview, finishing and Ingest actions.
  Readiness uses Check Generator, Check Model and Check Reviewed Request;
  endpoint configuration remains in Setup with technical details collapsed.
- Named group/setup browsing scans at most 256 directory entries and displays
  at most 40 recent items; invalid files remain unavailable. Explicit transfers
  preserve existing destinations, including a competing publication. Existing
  loose setup files enter through Import File and retain the normal change preview.
- Current exact LoRA identities refresh after draft changes. Protected result
  thumbnails share nearby use/compare/finish/Ingest actions; favorite clicks during
  thumbnail work cannot display an unsaved choice.
- Additional references append and expose protected previews with Replace/Remove.
  Single results and selected alternatives share per-winner dimension restoration,
  aspect lock, bounded scale presets, previews and exact saved-version recovery.
- Video controls synchronize numeric frames, sliders and observed times. Saved
  frames/trims reverify their receipts and source; changing controls clears the
  selected saved result. Keep Extracted Frame prepares a bounded no-clobber
  unreviewed sidecar and rechecks the entire source/frame/sidecar family before
  normal source-preserving Ingest admission. Busy Ingest retains the work for retry.
  Closing finishing suppresses a late completed handoff.

Consistency review: the closest mature patterns are the shared protected image
preview, normal Ingest import preview, retained Generation drafts and Setup return.
The new saved-work browser is a bounded selector for existing plans/recipes, not
a new plan store or execution queue. Video keeps frame/timeline controls because
its temporal lineage differs from image dimensions. All transformations retain
originals and require normal review before library admission.

Evidence on 2026-09-17:
- Final focused command passed **220 tests in 22 modules**: generation dialog,
  references, workflow, image shutdown, usability, experiments and experiment UI,
  saved work and browser, image finishing and UI, recipes and recipe UI, video
  finishing and UI, video handoff/shutdown, shared generation shutdown, Generate
  page, output UI, Remix UI and test planner.
- Planner `.tmp/generation-usability-final-plan.json`: 206 modules, no unknown
  paths. Generic `core/*.py` sets the conservative full-checkpoint flag and tool
  changes add broad tooling coverage. The narrow source/UI/storage boundary was
  checked with the exact modules above; this is not a full-suite or release run.
- `.tmp/ui-review/generation-usability-20260917-reviewed/report.json`: 20 passing
  views across results/readiness, alternatives, named groups/setups, recipe preview
  and image/video finishing in both themes. Inspected result actions, readable
  protected preview footer, named selectors and synchronized trim controls.
- `.tmp/ui-review/generate-section-usability-20260917-card-review/report.json`:
  25 passing states, including inspected reference-card scrolling, protection,
  Replace/Remove and shared neighboring model/setup/image/video paths.
- Navigation map validation: 5 maps, 381 targets, no errors. No live user media,
  generator execution, downloads or new model qualification in this pass.
- Documentation audit passed for all five owned documents with no broken links
  or duplicate paragraphs. Final self-review additionally prevents cancelled
  thumbnail reads from automatically restarting until a new selection.
  Its 18-test experiment/workflow/shutdown follow-up passed, including one new
  regression (221 distinct focused tests across the retained runs). The
  cancellation-only change does not alter the inspected layout states.

One consolidated acceptance pass: reopen a recent image result; finish it and
reopen the saved version; compare two alternatives and switch winners/sizes;
save/reapply a named setup; append/replace/remove a reference; then extract a
frame or trim a verified video, reopen that finish and review it in Ingest.
Expect original sources to remain intact and outputs to need review. Actual
installed-model quality, hardware fit and subjective workflow clarity remain
unqualified by these synthetic checks.

## First-run continuity and guidance follow-up — 2026-09-17

Product fit: help a new user resume a draft, resolve the actual readiness blocker,
find indexed models and choose a valid finishing action. Reuse canonical plans,
the saved-work selector, model registry, runtime validation and Ingest admission;
draft recovery and configuration never grant execution authority.

Change-to-check map: image dialog/page/workflow and saved-work storage/browser
own draft continuity, seed defaults, readiness focus and retrieval; focused dialog,
workflow, shutdown, page and saved-work tests cover their direct consumers.
The model/finishing worker owns selector/browser and image finishing core/UI plus
their four focused test modules. The video worker owns guided runtime preferences
and video draft close/replacement guards plus video setup/UI/handoff/shutdown
tests. Use isolated synthetic profiles and affected 1080p captures in both themes.
Additional checks are triggered by a changed shared shutdown/navigation contract,
a failing direct consumer, or a new file needing navigation/packaging mapping.
No live libraries, model execution, downloads or release qualification are in scope.
Unrelated training work remains outside staging and verification.

Implemented the approved follow-up under GEN-08/UI-06, MOD-01, EDIT-02 and
VID-03. Image recovery slots use canonical save transactions and exact read-back
tokens. Source-bound drafts retain their first snapshot, incomplete numeric or
Advanced edits cannot be silently discarded, and app shutdown drains background
work before final draft review. Open/Resume callbacks cannot reopen a picker during
shutdown. Resumed image drafts expose exact-source reconnection; changed pixels or
Image Knowledge remain blocked. Extracted video frames still reopen through their
verified video result to retain frame provenance. Source-free drafts retain one
random seed without changing loaded/source seeds.

Saved-work pages cap displayed rows and file reads, preserve the prior view on
cancel/failure and traverse beyond the former 256-entry boundary. Search clearly
continues across folder pages. Models clear contextual filters after indexing and
show Unknown compatibility on cards. Faithful finishing keeps the source ratio;
native-size generative refinement remains a reviewed Remix. Video setup remembers
local paths/limits separately, with visible Browse and Save/Reload actions and
Save/Discard/Cancel guards for draft replacement and close.

Self-review also corrected a saved-plan token race: the parsed plan and its
optimistic save token now come from the same bounded stable bytes. This is an
in-scope GEN-08 persistence correction, verified with a competing-file replacement
fixture. No external execution authority or source evidence is inferred from it.

Consistency review: reuse the existing protected Source panel, canonical
transaction recovery and saved-work selector. Drafts resume work, setups reuse
settings and groups compare alternatives. Video keeps its dedicated runtime
configuration because image connection settings cannot describe the qualified
native video runtime; it remains a guided block inside the retained video draft.

Evidence:
- `.tmp/generation-first-run-integrated-final.txt`: **247 passing tests in 21
  affected modules**, covering image plans/drafts/workflows/shutdown, references,
  saved work, models, finishing, and video setup/handoff/shutdown. Final saved-state
  and copy changes passed a 77-test affected follow-up and a 25-test readiness/page
  follow-up. Counts overlap and are not a full-suite claim.
- `.tmp/generation-first-run-final-plan.json`: 218 conservatively selected modules,
  no unknown paths; generic core/shared-shell mappings set the full-checkpoint flag.
  The exact affected modules above cover this bounded change. The separate Training
  coordinator owns the combined shell smoke after its integration; that result is
  not claimed here.
- `.tmp/ui-review/generate-first-run-20260917-final/report.json`: 28 passing
  synthetic states. `.tmp/ui-review/generation-first-run-saved-20260917/report.json`:
  22 passing states. `.tmp/ui-review/generation-continuity-20260917/report.json`:
  four passing recovered-draft states. Inspected final-size focus, light/dark video
  setup, draft search, recovered-source action and faithful finishing. Later short
  readiness copy corrects the source-attached wording without changing geometry.
- Documentation audit: five owned documents, zero broken links/duplicate
  paragraphs. Navigation map: five references, 388 targets, zero errors.

Best steps for testing: edit and close an image draft, resume it and reconnect its
original Remix image; enter a large or incomplete final size and use Show Next
Step; find a newly indexed companion with Unknown compatibility; try native-size
refinement; then save video setup and cancel/complete a dirty-draft close. Expected:
work remains recoverable, blockers identify the next decision, original sources
remain intact and generated results still require Ingest review. Live model
quality/hardware qualification, release packaging and subjective user acceptance
remain outside this synthetic follow-up.

## Resource-aware beginner guidance — 2026-09-17

Approved follow-up: connect live resource facts to generation guidance, offer
reviewable goal-based presets, distinguish sequential variation count from batch
size, classify memory failures with deliberate recovery, and label disk budgets
explicitly. Product fit: prevent avoidable oversized/competing work while retaining
canonical plans, exact model/companion checks, shared GPU scheduling and ordinary
Ingest return. Estimates never become measured-fit or output-quality claims.

Change-to-check map: one worker owns image adapter resource observations/admission
and pure shared memory/OOM helpers plus focused core/execution tests; another owns
video resource checks/UI and sequential variation presentation plus their direct
tests. The coordinator owns image goal presets, recommendation and recovery UI,
integration, documentation, navigation/manifest entries and affected synthetic
visual evidence. New helper interfaces will be reviewed before wiring consumers.
Source is clean at 70798b91. Use only synthetic fixtures; no live generator/model
execution or user media. Additional gates trigger on scheduler changes, shared
shutdown changes, a failing direct consumer, or exact publication inventory changes.

Implemented the approved pass through the existing plan, output guidance, adapters
and receipt services. Quick Preview applies the reviewed native-sized output and
skips finishing; Balanced adds faithful final resize; Final Output preserves the
reviewed detail preference. Prompts, seed, model/companions and sampling settings
stay intact. The preset preview is advisory until normal exact request preflight.
The 32-pixel-aligned family regression confirms Quick Preview never silently adds
a resize stage. Current free VRAM appears in image/video preparation with an
observation time, remains distinct from an unknown exact peak, and clears when its
draft/connection changes. Both workers reclaim retained AI through the existing
GPU coordinator and reobserve before sending. Measured zero blocks send; unknown
or positive free memory is never relabeled as proven fit.

Memory failure receipts reach image UI even when the worker raises. Terminal
notifications use a copied progress object and the exact known receipt ID; they
do not rewrite manager state. Queued cancellation with the UI observer is proven
unsubmitted. Corrupt receipt reads preserve the terminal notification and require
normal recovery. The image recovery action preserves the draft and receipt and
requires stopped/unsubmitted evidence. Native video classifies exact failed
history and offers a deliberate review within its existing temporal bounds.
No error automatically changes settings or retries. Alternatives explicitly run
one at a time; Video Setup explicitly labels its disk-space threshold.

Consistency review reused the mature image preview/apply and receipt recovery
patterns. Video retains its stricter native graph/temporal authority. Self-review
fixed stale observations, late video completion repainting, misleading base-stage
wording, and the distinction between skipping finishing and reducing base-pass
memory. The integration test's synchronous-close expectation was stale after
draft autosave; it now waits for the retained draft to close and cannot hide an
earlier assertion behind a cleanup modal.

Verification (synthetic only):

- Final root image/output/draft/shutdown/refinement/coordinator run: **109 passed**;
  `.tmp/generation-resource-root-final.xml`.
- Exact image execution, memory helper and then-current output UI run: **79 passed**.
  The later preset alignment/UI changes were covered by the 109-test final run.
- Final video adapter/UI/setup/shutdown/handoff worker run: **56 passed**.
- Final video execution, alternatives, workflow integration and output UI run:
  **40 passed**; `.tmp/generation-resource-integration-final.xml`.
- Explicit source inventory/import checks: **2 passed**. Navigation validation:
  425 targets, zero errors (two explicitly owned new paths allowed before staging).
- Final affected 1080p visual pass: **14 views, zero reported layout issues**,
  `.tmp/generation-resource-guidance-03/report.json`. Inspected goal/preset,
  memory, stopped/unknown recovery, sequential alternatives and video Setup in
  dark/light themes; scroll and fixed action areas remain usable.
- Planner `.tmp/generation-resource-final-plan.json` mapped 215 modules and smoke
  through broad generation/shell rules, with no unknown paths. Focused direct
  consumers above were selected under the verification ladder; this is not a
  full-suite, release, model-output or native-memory qualification claim.

Remaining boundaries: the shipped generation recipes still lack exact qualified
peak-memory requirements, so positive free memory cannot promise an OOM-free run.
No time/storage estimates, adapter expansion, live generation, user media or Local
Only inspection occurred. Headless callers that omit a job observer retain the
preexisting queued-cancellation recovery limitation; the ordinary UI path is
covered. Application version stays 0.99.0-alpha.1 with Unreleased notes; this is a
local source checkpoint, not a rebuilt distributable. Parent manual/hardware
acceptance remains open.

Best steps for testing: in Generate, select an installed compatible model and a
final size, compare Quick Preview against Balanced before applying, and confirm
the expected base/final canvas. Prepare normally and inspect the dated free-memory
reading; changing the request must clear it. Open Alternatives and Compare and
confirm the count clearly means sequential jobs. In video Setup, confirm disk
space and GPU memory are distinct. Do not deliberately provoke OOM; its recovery
paths were exercised with synthetic failures.

## Resource costs, comparison grids and regional prompts — 2026-09-17

User-approved follow-up under MOD-02 and GEN-05/06/08. Product fit: make the
computational cost and spatial intent of a request reviewable through the existing
plan, exclusive queue, exact adapter receipts and unreviewed Ingest handoff.
The mature patterns reused are output preview/apply, saved candidate groups,
source-bound mask editing and recipe diffs. No alternate scheduler or catalog.

Change-to-check map: the coordinator owns resource helpers, image execution and
transport observation bounds, output guidance/main workspace and their direct
checks; one worker owns two-axis candidate creation and the standalone regional
editor, then reviews integration/recipe retention; a separate worker owns the
explicitly authorized isolated video-pack qualification and bounded pack fixes.
Only synthetic inputs are used. Source/runtime/model inventory is confined to the
previously qualified video dependencies. No user library or Local Only inspection,
downloads, updates, publication or release build is included.

Implemented image workflows:

- **Lower Memory** previews an actual smaller diffusion canvas (half the current
  conservative pixel budget) plus faithful final resizing. It preserves model,
  prompts, seed and sampling. Reduced work can reduce detail/composition quality;
  neither this preset nor positive free VRAM proves fit. Preview/apply/reopen and
  exact aspect alignment are checked.
- Successful receipts optionally retain execution/verification duration, local
  retained bytes and bounded whole-device memory observations. Readiness uses
  matching computational settings, bound resources, reported capability/GPU
  fingerprints and finishing. Seed-only changes can reuse an observation; prompt,
  shape, companion, sampler or connection changes cannot. Queue ranges sum each
  independently matched candidate; missing evidence leaves the total unknown.
  See [cost scope and limits](GENERATION_OUTPUT_GUIDANCE.md#observed-request-costs).
- Two-axis grids freeze at most 32 distinct Cartesian candidates, with saved
  row/column labels and exact membership checks on reopen. Jobs still run one at
  a time. The existing comparison supports up to four selected verified results;
  it is not a rendered/exportable full contact sheet.
- **Place Regional Prompts** edits up to two non-overlapping normalized rectangles
  with separate literal text, strength and an exact base canvas. Native SDXL
  admission requires managed Swarm Comfy and its regional parameter contract.
  Other families, Remix/guidance combinations and generative refinement remain
  blocked for this extension; faithful final resizing is supported. Global and
  regional influence is fixed at 0.5 and disclosed. Unknown keys, malformed values,
  unsupported prompt markup and stale canvases are rejected. A changed canvas has
  explicit rebase/remove recovery; malformed saved layouts can be rebuilt or
  cleared without changing the original on Cancel.
- Recipe previews disclose retained regional text/rectangles and any new global
  prompt/canvas combination. No recipe silently moves or clears rectangles.

Native rectangle source reviewed at Swarm commit
`d8be0f949b602495616d15574b7b8a9504e4b711`:
`src/Utils/PromptRegion.cs`, `WorkflowGenerator.CreateConditioning` and
`T2IParamTypes.GlobalRegionFactor`. The native parameter intentionally omits 0.5
from metadata (`IgnoreIf`) and the workflow uses that same default. Verification
still requires exact rendered prompt, owned job/request/region digests and model
identity. Raw prompt directives remain forbidden; only the typed renderer emits
the reviewed rectangle syntax. Synthetic translation/return checks do not prove
placement fidelity or qualify other native workflows.

Integration review corrected malformed-region editor recovery, exposed regions
retained by recipes, and bounded advisory stream observations to a 250 ms socket
timeout / 64 KiB response rather than the normal 15-second API limits. Regional
sketches preserve canvas aspect; numeric controls retain precision without
displaying unnecessary trailing zeros.

Acceptance still open: exact process/request peak calibration and machine-specific
fit limits; subjective Generate/compare/finish/Ingest and Problems repair quality;
independent identity/style references and semantic segmentation (new exact
resources/adapter recipes); video end-frame, learned loops, continuation and audio
(VID-04 dependencies, absent from the pinned Wan TI2V-5B graph). Reference Only is
general visual guidance, not independent identity/style control. A reversed video
is not a learned seamless loop. These are explicit remaining owners, not hidden
or inert UI controls. The separately authorized isolated video qualification is
tracked under VID-03; it is not part of this image source checkpoint.

Verification for the image implementation:

- `.tmp/generation-followups-verification.xml`: 122 focused execution, resource,
  experiment UI, recipe, output UI and shutdown checks passed. Earlier missing
  `QDialog`/enum errors in the new handoff were fixed before this passing run.
- `.tmp/generation-followups-small-focused.xml`: 41 output-planner, experiment,
  regional validation/editor and exact public-source checks passed. An earlier
  oversized public-source selection was stopped and replaced with exact tests;
  it is not full-suite evidence.
- Final resource-history review added rejection of non-object rows: all ten
  resource helper checks passed in `.tmp/generation-followups-final-review.xml`.
  That combined run also exposed an in-progress unrelated media-test suite
  registration. Its owner reconciled the mapping; the final refinement/resource
  and planner checks passed all 52 tests in
  `.tmp/generation-followups-review-final.xml`.
- `.tmp/generation-followups-resource-02/report.json`: 16 light/dark captures
  passed, with smaller-base and matching-history states inspected. Regional
  editor evidence is `.tmp/ui-review/generation-regions-20260917-d/report.json`:
  eight inspected light/dark empty, populated, portrait and stale-canvas states.
- Final grid review caught a 1073-pixel client height that would crowd a Windows
  1080p desktop. Creation options now scroll while count/errors, review, consent
  and actions stay visible. The final 17 experiment UI tests passed;
  `.tmp/ui-review/generation-grid-20260917-d/report.json` passed 22 captures,
  including actual 1500 by 900 grid and empty states, inspected after the fix.
- Navigation validation: 459 targets, zero errors. Changed documentation audit
  passed. The coarse impact planner selects 218 modules; focused evidence covers
  the changed boundaries without asserting a full suite or release qualification.

Best steps for testing (one consolidated workflow after automated completion):

1. In Generate, select a supported model and desired final size. Preview Lower
   Memory, then apply and reopen the draft. Confirm the smaller base and faithful
   final size are understandable, and prompts/model/seed remain as reviewed.
2. Build a small two-setting comparison, review its row/column candidates, run
   only the reviewed group and compare selected results. Finish a preferred result
   and send it to Ingest; it should remain unreviewed with exact lineage. Check
   Readiness on a matching request, then a changed request, for honest estimates.
3. For a new SDXL image, place two regional descriptions and review the sketch.
   Change canvas or apply a recipe, then use the explicit rebase/remove recovery.
   Judge placement and quality on ordinary non-private test inputs. Do not
   deliberately provoke OOM; failure/recovery paths have synthetic coverage.

Coordinate this comprehension check with the existing Training guardrail walkthrough
in `TRAINING_GENERATION_COMPLETION.md`; normal quality acceptance is still separate
from the automated evidence. No image live generation was performed for this slice.

The subsequent shared Help review found a clipped custom-painted empty sketch on
a square canvas. The label now wraps with padding; four regional UI tests and
eight captures in `.tmp/ui-review/generation-regions-20260917-e/report.json` passed,
including inspected square light/dark states. A final count sentence uses plain
`Regions: N` wording. The candidate retry button now says **Prepare Selected Retries**
and explains that retained jobs are checked before candidates return to pending
for fresh review; it never submits immediately. The coordinated Generate/Training
workspace matrix and UI-language checks passed (`generation-followups-copy-matrix.xml`).
Shared Help routes and their tests remain owned by the app-wide Help task.

## Isolated offline video follow-up — 2026-09-17

The user separately authorized copying the configured Comfy runtime and already
installed Wan dependencies, then one short synthetic clip with networking disabled
for the copied test interpreter. Scope excludes downloads, updates, user libraries,
Local Only data and redistribution. This continues the existing VID-03 selected-pack
owner; the discovered closure defects are fixed within that incomplete qualification.

The original selected pack contained 31,540 files and 25,193,871,009 bytes. Official
publication and verification succeeded in 888.4 seconds; its retained manifest is
`755a6b91927066222f8b2c69c6ad17a45da53e487ddf3b60122b415b7d55a5ad`.
The old 20,000-file/8 MiB manifest limits could not admit this reviewed embedded
runtime. The bounded service now allows 60,000 files and a 64 MiB manifest, with
linear-time parent-path collision membership checks. Byte, path, stale-input,
no-clobber, hash-verification and recovery requirements remain in place.

Independent startup found real selector omissions before video submission:
`comfy_api`, `comfy_execution`, `comfy_config`, `middleware`, three top-level helper
modules, the exact nested `comfy_api/input` source-code package, the installed
public `certifi/cacert.pem` bundle, migration files and stock server route assets.
The latter use exact installed vendor documentation/template paths and frontend
asset types, with debug maps excluded. Selection includes those code/data
dependencies without admitting ordinary input trees or private keys. The runtime
pins its SQLite database, user, input, output and temporary paths to the owned
test workspace. Synthetic tests verify both inclusion and continued exclusions.
The selector prunes spaced, hyphenated and underscored Local Only folder names.
The isolated qualification helper checks allowed directories for Windows reparse
points before descending, preserving the same path boundary during copy repairs.
The exact installed UMT5 checkpoint embeds its SentencePiece data; the reviewed
Wan path needs no separate
tokenizer download. Its local UMT5 configuration JSON was already selected.

The initial test guard also needed a correction: replacing `subprocess.Popen`
broke `asyncio`'s Windows subclass at import. The corrected guard preserves that
class while audit hooks reject child launches. Socket/DNS guards and a unique
Windows outbound rule apply to the copied interpreter; rule names and executable
scope are validated. Failed attempts retained reports and confirmed owned-process
stop/rule removal. These tests do not alter global firewall profiles or other apps.

The corrected pack published and passed the service's staged and final-folder
verification: 43,818 selected files, 25,704,315,677 selected bytes, 1,414.9 seconds
for selection/publication, manifest SHA-256
`132fdb57c61f55084e8813884cf9edec97150b6fb9188d10b8c877f4062ce4e8`.
The separate execution copy passed full comparison against that manifest: all
43,818 selected files and 25,704,315,677 bytes matched. Its only extra files were
the two exact task-owned network guards; no generated bytecode was retained.
The isolated T2V check passed: one synthetic 512 by 288 clip at 24 fps, nine frames,
seed 173. The native job completed in 381.11 seconds; qualification startup,
execution, verification and runtime/firewall cleanup took 514.4 seconds, excluding
pack/copy verification. The resulting H.264 MP4 is 15,498 bytes, SHA-256
`4d85cc80290a5e3bff67e494862ebb4dd09bef156a41be2fbee00ae54447bdf2`.
All nine frames fully decoded, the owned runtime stopped, and the exact temporary
firewall rule was removed. Retained proof is
`.tmp/generation-offline-20260917/qualification-report-v2.json`, together with
`execution-v2-reverification.json` and `pack-v2-report.json`.
Before submission, the copied-interpreter import-path probe confirmed all four
`sys.path` entries resolve inside the execution copy, with no original installed
source/runtime entries (`copied-import-path-probe.json` in the task artifact folder).

Independent cleanup checks confirmed no copied-interpreter process or test firewall
rule remained, with all firewall profiles enabled (`post-cleanup-audit.json`). The
coordinator retained hash-verified copies of both manifests under
`retained-pack-manifests/`, the reports, runtime/job receipts and synthetic clip,
then removed only the three test-created pack/execution copies. Their 119,180 files
occupied 76,635,336,328 bytes; `temporary-copy-cleanup.json` confirms all three
folders are absent. Original installed runtimes and model files were untouched.

The manifest must retain `independently_offline_qualified=false` while broader
runtime closure and attribution gates remain unresolved. One pinned graph on this
machine cannot establish arbitrary Comfy workflows, clean-Windows portability or
redistribution clearance. This offline run covered T2V only; the earlier approved
I2V live result remains separate evidence. Machine-specific peak calibration and
consolidated user output-quality acceptance remain open. The corrected inventory
has 154 package metadata records (30 without a license declaration), 564 native
binary files and three model
licenses recorded as NOASSERTION; those observations are not legal conclusions.

The final video-only impact preview (`.tmp/generation-video-final-plan.json`)
mapped every owned path but conservatively selected 152 modules. All 36 focused
pack, selector and qualification checks passed
(`.tmp/generation-offline-20260917/focused-tests.xml`); eight pack-UI and
exact public-source checks passed (`.tmp/generation-video-pack-ui-public.xml`).
Thirty test-routing checks passed (`.tmp/generation-video-test-routing.xml`).
Existing image UI evidence remains valid: this follow-up changes no Qt layout.
Navigation validation covered 478 targets with no errors. These are affected
checks, not a full-suite, packaging or distribution qualification.

## Exact resource applicability follow-up — 2026-09-17

Owned defects: BUG-289 (stale or insufficiently attributed memory evidence and
Readiness), BUG-290 (Lower Memory can enlarge an already-small draft). Product
fit: existing GenerationPlan preview/apply, Readiness, frozen execution receipts
and normal unreviewed Ingest handoff remain the workflow and recovery owners.
Closest mature pattern is the existing reviewed output-goal change: show current
and proposed dimensions, preserve inputs until Apply, invalidate preflight after
changes, and resume the exact saved draft with a fresh connection/resource check.

The standalone synthetic Remix test correction updates the actionable source
reconnection assertion and explicitly discards incomplete synthetic drafts during
scope cleanup. It does not change production save/close or source behavior.
Training owns the separate BUG-282 combined-process lifecycle investigation.

Verification: **160 focused tests passed** in
`.tmp/agent-checkpoints/generation-resource-applicability/final-focused.xml`
(resource guard, output planner, execution, output UI, Remix UI and draft UI).
This includes exact-evidence admission after a resource change between review
and send, proven-unsubmitted recovery, verified output/reopen and normal unreviewed
Ingest; small, asymmetric and minimum canvases preserve settings until Apply and
round-trip through saved drafts. Unknown evidence stays a deliberate reviewed
choice; positive observed free memory never becomes a fit promise.

The final 20 synthetic light/dark captures passed in
`.tmp/ui-review/generation-resource-applicability-20260917-b/report.json`.
Stale and zero-free Readiness states were inspected, along with unchanged-size
Lower Memory layout from the preceding capture; no clipping or action overlap
was found. Visual review removed duplicate stale-state wording and aligned
recovery text with the visible **Check Reviewed Request** action.

The checkpoint folder retains the change-to-check map and planner preview.
The coarse planner selected 219 modules with no unknown paths; focused evidence
does not claim full-suite coverage. Earlier failures remain recorded: an initial
new calibration fixture exposed implicit first-pass stage handling (corrected),
and a new UI test captured its baseline before the safety acknowledgment changed
the draft (fixture corrected). An earlier execution subset accidentally included
two Qt cases during Training's slot; it was disclosed and its concurrent evidence
is not relied on. The final 160-test run and captures ran in the released slot.
The coordinator's final stable 15-module lifecycle-prefix gate passed 308 tests
in one process, native exit 0, with no changed source inputs; its receipt is
`.tmp/bug282/integrated-final-coordinator-01.json`. This includes overlapping Qt
coverage, not 308 additional independent tests. Shared docs remain coordinator-owned.
No new native execution, hardware calibration or live-library review is authorized
or implied. The exact calibration boundary is documented in
`GENERATION_OUTPUT_GUIDANCE.md`; remaining full-workflow acceptance belongs to the
coordinator's consolidated review after all implementation milestones are complete.

### Next calibration proposal (not executed or authorized)

Retained synthetic evidence selects the already qualified image path: SwarmUI
`0.9.8.3.GIT-d8be0f94`, SDXL checkpoint
`JANKUTrainedChenkinNoobai_v777.safetensors`, full-file identity
`sha256:0317d1faafacaa3dedd431a8359e8125fea7e9cfcd55f122f002adcd82b43770`,
tensor identity `62ee704f68a76410df9bf7299d3a0990404338d7ec44bdca4dae5658ec53ee57`.
These are historical identities read from
`.tmp/gen09-stock-live-20260917/prepared.json` and its qualification report,
not a current installed-runtime inventory or permission to inspect those files.
Use the retained synthetic request: 512×512, seed 170917, eight Euler steps,
normal scheduler, CFG 5, no companions/refinement/resize, batch one. Freeze and
review its full existing synthetic prompt/payload rather than inventing a
profile shared by other requests.

Source implementation still needed, before GPU work:

1. Build a bounded native identity/measurement bridge for the image backend and
   connect it to `SwarmLocalAdapter.memory_evidence_provider`. Independently
   identify the actual backend process, loaded runtime/dependency artifacts,
   checkpoint bytes, GPU and driver; reported versions/names are not proof.
2. Record process-attributed device memory over model load, diffusion, decoding
   and verified completion, including allocator reserve and non-allocator use.
   Prove instrumentation coverage, timestamp/cadence and competing-process
   attribution. Allocator-only readings or periodic whole-device samples remain
   incomplete. First perform a no-generation feasibility probe: if the Windows
   driver/runtime cannot attribute this reliably, stop without submitting work
   and retain the limitation; do not mislabel that probe as calibration.
3. Add bounded local evidence persistence with schema, measurement hash,
   freshness, identity-change invalidation and explicit applicability review.
   No saved plan, recipe or imported recommendation becomes a trusted provider.
   Synthetic tests must cover interrupted/partial measurements, native identity
   changes, cold/warm residency, reclaim, cancellation, stale/future results,
   competing processes and read-back/recovery before live qualification.

A later authority request should name this runtime/model and permit only its
read-only inventory plus an isolated test-process instrumentation arrangement.
Do not modify or stop the user's running server, install/update dependencies,
copy model weights or inspect libraries/Local Only data. If instrumentation
requires an isolated runtime copy exceeding the proposed 512 MiB test-artifact
budget, return the concrete dependency size/arrangement for review first.

After that feasibility gate, propose at most two sequential executions of the
same reviewed synthetic request (cold and warm), no automatic retry, five minutes
per request and 15 minutes total wall time. Cap test outputs/measurement logs at
512 MiB (raw measurement log at 32 MiB); disk figures are ceilings, not estimates
of VRAM. Stop on identity mismatch, ambiguous attribution, competing GPU work,
missing coverage, OOM, resource pressure or timeout. Cancel only the owned job;
an uncertain server stop blocks further runs and requires the existing recovery
path. Dispose only owned test processes/instrumentation and restore owned
configuration from verified copies; retain the compact manifest, measurements,
receipt and verified synthetic output for review. Real process peak qualification
and subjective image quality remain separate from the completed source fixes.

## Retained memory evidence source continuation — 2026-09-17

This continues GEN-11/MOD-02 from `ffa29852`. Product fit: exact request memory
evidence uses the existing generation receipt, Readiness, queued revalidation,
recovery and unreviewed Ingest authorities. The closest mature pattern is the
existing verified-result receipt and reviewed output-guidance flow. There is no
new registry, page or layout; adapter construction now receives a lazy evidence
provider. Settings retained ownership of the separate Models UI work and its Qt
window; generation Qt checks began only after the explicit slot release.

Implemented source: `generation_memory_evidence.py` validates bounded raw traces
and independently supplied typed attestations; `GenerationExecutionService`
retains raw evidence with exact receipt/request/output stale guards and existing
backup/atomic/read-back behavior. Unknown fields and unqualified records survive
unchanged. The default verifier is unavailable and performs no native or history
IO. Injected synthetic fixture proofs are test authority only; source code does
not claim actual process telemetry or independently attested loaded artifacts.

Coordinator review added aggregate work bounds before output hashing: at most
16 matching jobs and 64 MiB image/sidecar/raw bytes. Remaining-budget handle reads
also reject post-stat file growth. A bound failure makes the whole review
unavailable. The provider revalidates native identity and every retained trace;
saved qualification flags cannot become admission authority.

Checkpoint: `.tmp/agent-checkpoints/generation-memory-evidence/` retains the
change-to-check map, 153-module coarse planner preview (zero unknown paths),
focused results and final owned hashes. **152 focused tests passed** in
`final-focused-v2.xml`: the new pure evidence suite, existing execution suite and
existing output UI suite, including receipt publication/recovery, aggregate
job/byte bounds, post-stat growth refusal, changed-output Ingest protection and
the constructor-only provider check. No visual recapture was needed because no
layout or visible controls changed. An initial oversized synthetic
parameter lacked a short pytest ID, causing Windows fixture-name setup errors;
the IDs were corrected. A new aggregate-size fixture initially dropped Windows
file attributes; preserving those attributes fixed its two test-only failures.
Earlier failing XML remains retained. These were fixture problems, not native
runtime results. The final Qt run occurred after Settings released the slot and
returned exit zero; the slot was returned to the coordinator immediately afterward.
No live model/runtime/process inventory, server connection, instrumentation,
generation, download, library or Local Only access occurred.

Remaining work is the actual native verifier/measurement implementation and its
separately authorized platform feasibility/calibration, described in the proposal
above. The user subsequently approved repository implementation of an optional
read-only Swarm companion; that separate source work does not grant installation,
live-runtime access or process-memory qualification. This consumer slice closes
only the persistence/validation/wiring portion of proposal item 3. It does not
close GEN-11, the hardware-fit envelope or the consolidated full-workflow review.

## Aspect, base/final sizing and observed memory continuation — 2026-09-18

Product fit: generation now presents aspect choices, custom dimensions, width/height
swap and model-family base-size guidance beside the requested final output. The
existing output planner, recipe, Readiness and finishing authorities remain the
owners; selecting a size does not grant compatibility or execution readiness.
The closest mature pattern is the existing reviewed output recommendation. Base
pixels stay explicit, exact aspect/alignment failures stay held, and the supported
refinement label accurately describes refinement at generation size followed by
resize. Anima refinement remains unavailable. Qualified matching memory history
shows sample count and observed min/max; it is not a prediction or native telemetry
qualification. Admission still uses the highest qualified peak plus reserve.

The bounded ten-module planner selection was reduced from its coarse 174-module
expansion to the affected guidance, recipe, memory and UI consumers. Retained
evidence covers **217 distinct affected passing tests**: 215 passes in
`.tmp/generation-sizing-final-20260918.xml`, its one corrected UI fixture in
`.tmp/generation-sizing-ui-final-20260918.xml`, and the added clipping regression
in the final **30 passing UI checks** at
`.tmp/generation-sizing-ui-clipping-final.xml`. The first failure was a synthetic
adapter missing capabilities, corrected without an application-source change.

The final `.tmp/ui-review/generation-sizing-final-20260918/report.json` records
16 synthetic 1760×920 dark/light states: square/portrait/custom sizes, finishing,
held Anima refinement with recovery details, unknown memory and qualified observed
range. Visual review found clipped recovery text in the earlier capture; a concise
summary and expandable scrolling details fixed it, with an explicit height and
full-details regression. No live model/runtime, GPU execution, user data or new
memory qualification was used. Broader GEN-11 execution/calibration and the complete
workflow acceptance remain open.

## Durable prompt collection and reviewed Swarm import — 2026-09-18

Product fit: reusable prompt presets now follow one Create/Import → Collection →
Open → Preview → Apply → Save/Reopen draft workflow. The mature saved-work browser,
canonical `PromptPreset`, generation draft and job/recovery owners are reused.
Collection saves are distinct from **Save in This Draft** and from full Saved
Setups. Cancelling the editor preserves explicitly confirmed collection writes;
later collection corrections never rewrite a saved generation snapshot.

Setup/Models onboarding opens the same preset importer, with separate explicit
consent for the combined Swarm user-data response, including preset prompts.
The reader checks the enrolled pinned revision, bounded account identity and
binding before/after reads. It projects only presets and opaque source/account
fingerprints; unselected source data is not persisted and artwork is never fetched.
Transport is bounded to 2 MiB, preset projection to 1 MiB/256 rows, selected import
to 32 rows and each canonical preset to 64 KiB. Source identity includes the exact
author/title and enrolled server/account/revision, not a guessed display name.

Native presets retain schema 1. Imported schema 2 enforces per-side Keep,
literal Replace/Append or qualified single `{value}` Compose semantics. The
conservative translation accepts ordinary text and strictly parsed supported
scalar values. Dynamic/weighted/regional syntax, model bindings and unknown
source fields stay inert evidence. Applying a supported subset requires explicit
omission acknowledgement and independently selected settings. An imported preset
never expands a different local wildcard catalog. Future valid versions remain
visible/exportable but unavailable for application.

Same-content imports preserve local corrections as no-ops. Changed source content
offers Keep Local, reviewed Update or a separate Copy. Each operation is rederived
from fresh source and current destination; a recomputed review digest cannot change
the authorized payload. The collection uses exact loaded digests, contained paths,
a process lock, no-clobber creation, retained preimages/intents, verified publication
and discoverable recovery. Recovery recognizes completed writes or releases an
unwritten intent for fresh review; it does not overwrite later edits or replay
source actions. Source failures mid-batch retain completed outcomes. Prompt-bearing
journals stay beside the collection, outside aggregate onboarding receipts.

The connected test exposed an existing caller defect: a full unchanged request
included immutable source references in `GenerationPlan.revise`. The caller now
submits only actual request differences and rejects results if the parent draft
changed while the editor was open. Draft and parent-shutdown consumers retain
their existing ownership. The initial failing Qt run stalled in fixture cleanup
because a test patched a nonexistent draft-loss hook; the actual cleanup hook was
corrected. No interrupted run is counted as a completed suite.

Verification is affected-boundary synthetic evidence, not full-suite, live import,
runtime qualification or broad workflow acceptance. Preset artwork, shared view
modes and arbitrary Swarm workflows remain open alongside the broader Models and
Generation milestones. No live user preset, library, model, runtime or Local Only
data was read; the source contract came from pinned public Swarm Git objects.

The coarse root planner selected 206 modules with no unknown paths. Direct
dependency review narrowed this to the collection/translation/source/import UI,
onboarding launcher and Generate draft/shutdown consumers; shared shell behavior
did not change. **127 distinct focused checks passed**, combining the retained
64-case core report `.tmp/preset-core-20260918-review.xml` with
`.tmp/preset-root-first.xml`, `.tmp/preset-ui-final.xml`,
`.tmp/preset-generation-consumers.xml`, `.tmp/preset-core-integration-final.xml`
and `.tmp/preset-ui-polish-final.xml`. The later reports supersede affected earlier
inputs without double-counting their overlapping cases. **104 tooling checks**
passed in `.tmp/preset-routing-final.xml`; an initial mistyped tooling module
selected no tests and is not evidence.

Final `.tmp/ui-review/preset-connected-final-20260918/report.json` records
20 synthetic 1480×920 dark/light collection/import/editor/conflict states.
The related onboarding entry's 22-state regression report is
`.tmp/ui-review/preset-onboarding-entry-20260918/report.json`. Both passed their
geometry checks; populated collection, consent/held state, exact composition,
changed-source review and onboarding entry were visually inspected. Review found
technical IDs crowding names and raw JSON obscuring the decision: names now use
ID tooltips, and readable changes precede optional technical details. Application
preview authority did not change. Preset collection housekeeping no longer appears
as unsupported user files.

## Shared preset browser continuation — 2026-09-18

The preset editor and durable collection now use the shared resource browser's
Cards, Thumbnails, List and Details List, density and view preferences. Logical
name groups derive from slash-separated preset names; they are not storage
folders. Collection search retains bounded canonical paging, and group/sort
controls apply to the loaded page. Draft browsing pages the in-memory presets.
Cards use bounded plain-text prompt summaries from already validated preset
payloads; browsing does not resolve wildcards or discover artwork.

The closest mature workflow is Models' shared resource browser. Preset-specific
differences are logical name groups, prompt/settings summaries and an explicit
Open Selected in Editor action. Draft Presets and Edit Preset occupy separate
full-width tabs. Selection and presentation changes preserve the current editor;
opening another preset checks pending text and application choices. Preview and
Apply retain their existing authority, and collection saves remain independent
of the current generation request. Generate passes its canonical settings owner
through to the editor and collection; absent settings means session-only views.

Product fit: reusable authored/imported presets become easier to recognize and
compare without adding another preset store, settings owner or apply path.
Verification passes **174 distinct affected cases**, retaining
`.tmp/preset-browser-settings-v1.xml` (169 cases),
`.tmp/preset-browser-root-journey-v1.xml` (four connected cases) and
`.tmp/preset-browser-settings-tooltip-v2.xml` (73 affected cases, including one
new hostile-markup regression). Later results supersede matching earlier cases;
their totals are not additive. The final format-label clarification retains
eight direct cases in `.tmp/preset-browser-root-format-v3.xml`. The first tooltip
review found that raw imported markup could enter Qt hover text; the existing
escaped-tooltip helper now preserves literal names/prompts without resource loads.

Final synthetic reports pass **34 supported-1080p states** across both themes:
`.tmp/ui-review/preset-browser-v2-20260918/report.json` covers 22 preset states and
`.tmp/ui-review/preset-shared-model-v1-20260918/report.json` covers 12 shared Models
states. Material cards, thumbnails, grouped/dense layouts, editor preview and
collection details were inspected. The first preset capture exposed a title-case
label mismatch; final captures include its correction and clarify format support
instead of presenting schema numbers as preset revisions. No artwork is loaded.

The root planner selected 284 coarse modules with no unknown paths and a full
checkpoint flag. Bounded dependency review selected canonical collection/preset,
shared browser/preferences, import, model selector and connected draft consumers;
this evidence is not a full-suite or release claim. No live preset/library access,
artwork qualification or consolidated workflow acceptance is claimed here.

The affected routing, source-manifest, navigation and roadmap tooling checks
pass **104 cases** in `.tmp/preset-browser-tooling-v1.xml`.

## SwarmUI generation preset interoperability and composition — 2026-09-26

**Selected local-file slice (2026-09-26):** Generate > Saved Setups now offers
**Create from SwarmUI Preset** separately from native CollectiGen file import.
It reads one explicitly chosen, bounded title-keyed JSON export, then lets the
user choose one source preset. The default preview names literal prompt text,
negative text, supported size/sampling values and the number of held fields;
an optional disclosure shows exact omissions. Dynamic prompt syntax and source
model/LoRA/VAE names are not interpreted as executable identities. Preview
artwork is not loaded. One chosen preset opens the shared editable Generation
Setup composer; save rechecks the exact source file and publishes only the
reviewed canonical setup. A further explicit choice can review applying it to
a separate saved draft. The original file and an existing request stay intact.
Changed-file refusal, refresh retaining authored text, cancellation/invalid
input, core translation and real visible-entry synthetic Qt routes are covered
by focused tests. Dark supported-1080p captures show the source choice, preview,
editor, save review and separate draft without geometry problems. The 2026-09-27
continuation records only the selected preset object, source-file hash,
translator decisions and held fields as local evidence bound to the exact saved
setup bytes. **Review Import Details** reopens a compact summary and optional
exact values after the original file is removed. An interrupted publication
retries its operation without duplicate setup creation; a newly accepted source
uses a new operation ID. Native CollectiGen setup export excludes this local
record, and missing or changed evidence never grants authority or blocks the
canonical setup. Dark and light connected 1080p routes show the saved detail
reopen and separate reviewed apply without geometry issues at
`.tmp/ui-review/20260927-swarm-evidence-dark-03/` and
`.tmp/ui-review/20260927-swarm-evidence-light-03/`. Source dialect
qualification is a translator target, not proof of which unversioned SwarmUI
installation exported the file. At that checkpoint, multi-preset composition
and exact resource matching were still open; the continuations below narrow
those gaps. Translated SwarmUI export, round-trip, live-account import and real
generator execution are not claimed.

**Disposition: implement under `GEN-12`; current behavior is partial.** The existing
CollectiGen Swarm importer brings a conservative plain-prompt/scalar subset into
the distinct Prompt Preset collection. It holds model/LoRA references and
unsupported/dynamic syntax inert, and does not create a full Generation Setup or
export one as a SwarmUI preset. The existing Generation Setup can instead save
authored prompt parts, exact components and selected settings and deliberately
apply them through a diff to a new Generate request. That route can reach SwarmUI
only as a freshly checked CollectiGen generation request, not as a directly
transferred SwarmUI preset.

**Reviewed local export continuation (2026-09-29):** Saved Setups → Export
Selected now reviews format and included choices before choosing a new file.
Prompt sharing is explicitly opt-in in either format. CollectiGen export retains
the chosen reusable setup fields and excludes local import evidence. SwarmUI
export uses the title-keyed, string-valued dialect at public source
`e2c35f354dd9411b64037e18abf319927260609d`, verified against the local public
source checkout. It supports the existing importer's literal prompt and basic
sampling intersection, including absent versus empty negative text, exact
guidance precision and paired image size. The default review stays concise;
full exported JSON is optional expert detail.

This first slice blocks model-bound, Remix, staged/finishing and unsupported
syntax setups rather than silently discarding their behavior. Native export is
the recovery route. Registry names are not qualified receiver-side Swarm names;
resource-preserving translation remains open. Publication rechecks the exact
reviewed saved setup, uses create-only writes, verifies returned bytes, preserves
existing destinations and reports possible file existence after failed read-back.
No account access, upload, model-file read or generator execution is performed.

Product fit: reusable generation settings complement identified-image and
training-data workflows without creating another setup store or changing image
facts. The existing browser, coordinated worker and shared disclosure patterns
are reused; saved setup, local evidence, request application and export remain
separate authorities. Human comprehension and receiver-runtime qualification
remain open; this does not complete GEN-12.

The inspected local SwarmUI source was commit
`e2c35f354dd9411b64037e18abf319927260609d` (2026-09-24); CollectiGen's
enrolled preset reader is pinned to
`ec823c3f750ce9b5103e623f3ad9918d02b8ddde`. This is a compatibility
qualification gap, not an observed live-account failure. Only public source and
docs were inspected, not user presets. At the inspected revision,
[`T2IPreset.cs`](https://github.com/mcmonkeyprojects/SwarmUI/blob/e2c35f354dd9411b64037e18abf319927260609d/src/Text2Image/T2IPreset.cs)
models a title, description, optional preview and string-valued `param_map`;
the [preset UI](https://github.com/mcmonkeyprojects/SwarmUI/blob/e2c35f354dd9411b64037e18abf319927260609d/src/wwwroot/js/genpage/gentab/presets.js)
supports ordered active presets, duplicate/edit/import/export and control
overlays. The [official API documentation](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/APIRoutes/BasicAPIFeatures.md)
documents preset creation/export and account-data retrieval; the
[prompt syntax guide](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Features/Prompt%20Syntax.md)
shows dynamic constructs that must not be interpreted as ordinary literal text.
These source observations require version-specific fixtures before translated
round-trip support is claimed. Prefer selected local JSON interchange first;
live account access and sharing remain separate explicit authorities.

Product fit: novice users get one selected-preset review and a clear next action;
experts can assemble style LoRAs, character text and task settings as ordered
blocks without a second store. Preserve source evidence and unknown fields,
show exact resource/override/loss consequences, and keep save, request apply,
runtime check, execution and export as separate user decisions. Test file-only
offline import, supported-subset export/reimport, conflicts, task-inapplicable
fields and missing exact resources before any live workflow claim. No automatic
publishing, model download or generator submission is in scope.

**Exact local resource continuation (2026-09-28):** For one reviewed source
preset, optional main-model and VAE rows expose their original names beside
the existing exact registered-resource picker. No filename or family heuristic
selects a copy. A selected role/ID/SHA-256 is retained as local import evidence
only while that exact row is in the canonical saved setup; the receipt remains
bound to its bytes and native export excludes the source evidence. Saved
details describe the choice at save, not current availability or adapter
compatibility. LoRA lists and weights, encoder and refiner syntax, ordered
multi-preset resource conflicts and translated SwarmUI export remain open at
that checkpoint.
Source, exact matching and authored setup are labeled as separate tasks in
the same composer; expert settings retain their existing disclosure. Dark
and light synthetic real-entry routes reach a separately saved draft without
reading a live account or changing the source file.

**Ordered-resource continuation (2026-09-28):** A reviewed combination now
shows at most two optional resource-matching rows. When contributors name
different main models or VAEs, the user first chooses which preset's inert
reference to use (or leaves it unmatched), then independently chooses an exact
registered copy. Even identical source names do not establish identity; the
chosen contributing preset is recorded. Changing the source choice clears its
old exact match, while reaccepting the unchanged combination retains it.
Local evidence records the selected preset, original source value and exact
role/ID/hash, and is validated against the saved canonical setup. Older
composition evidence still opens; native export omits this local record.
The synthetic Generate-entry route resolves a checkpoint conflict and a shared
VAE name, saves, reopens source details and applies to a separate draft in
both themes. The VAE picker visibly exposes compatibility-unknown choices;
this is not a claim of runnable adapter compatibility. LoRA list/weight
semantics, encoder/refiner syntax, task applicability, translated SwarmUI
export/round-trip, live account import and human comprehension remain open.

**GEN-12 local LoRA import contract:** The pinned SwarmUI revision
`e2c35f354dd9411b64037e18abf319927260609d` registers separate ordered lists
for model names, model weights, text-encoder weights and section confinement.
Its list decoder accepts comma and multiline separators and removes empty
items. The ComfyUI workflow consumes weights by index and defaults missing
model weights to 1 and missing encoder weights to the model weight. It also
has distinct dynamic and section-scoped paths. Those defaults and scopes can
change the meaning of a partial list, so the first CollectiGen import slice
uses the following bounded subset.
[Pinned list decoder](https://github.com/mcmonkeyprojects/SwarmUI/blob/e2c35f354dd9411b64037e18abf319927260609d/src/Text2Image/T2IParamSet.cs#L208)
[Pinned parameter definitions](https://github.com/mcmonkeyprojects/SwarmUI/blob/e2c35f354dd9411b64037e18abf319927260609d/src/Text2Image/T2IParamTypes.cs#L701-L712)
[Pinned ComfyUI loader](https://github.com/mcmonkeyprojects/SwarmUI/blob/e2c35f354dd9411b64037e18abf319927260609d/src/BuiltinExtensions/ComfyUIBackend/WorkflowGenerator.cs#L408-L480)

- Implement one selected local preset with a nonempty comma-separated
  `loras` list and explicit, same-length `loraweights`. When
  `loratencweights` is absent, display that each encoder weight follows its
  model weight. When present, require the full corresponding list. Validate
  each finite strength with the existing setup weight rules. Refuse the
  stack as a unit on empty tokens, duplicate source names, invalid weights,
  alternate separators or section confinement. Preserve the original
  fields as inert evidence. Keep ordered multi-preset LoRA composition and
  translated export separate.
- Use the existing exact registry picker for each row and the shared setup
  composer for ordering and strengths. A name provides context for a
  deliberate match. Every mapped row requires its chosen LoRA ID and SHA-256.
  Duplicate selected identities hold the imported stack because the setup
  cannot represent repeated applications of the same resource. Save the
  original source ordinal, names, strengths and chosen identities as local
  evidence bound to the saved recipe. Recheck the source before Save.
- Accept with a generated two-LoRA fixture that demonstrates order, distinct
  strengths, encoder inheritance and exact matching between similarly named
  resources. Exercise malformed list refusal, missing or duplicate matches,
  stale source and retry. Reopen saved evidence and apply the setup to a
  separate draft, checking the ordered IDs and both weights. The Manager
  source export should exercise the same contract through Generate. These
  checks require only synthetic files. Runtime and signed package
  qualification retain their separate gates.

The first source-review step now renders the ordered names, original model
and text-encoder strengths and any inheritance in the existing Source Details
disclosure. Unsupported stacks show a reason there. This is read-only
preview evidence. The saved evidence format and setup resource selection are
unchanged. The focused parser and offscreen dialog suites passed 102 tests,
including a visible disclosure check with two ordered synthetic LoRAs. Exact
registry matching, ordered saved application, Manager export and 1080p
journey review remain open.

The saved setup contract now accepts a complete ordered list of exact LoRA
matches and checks each ID, digest and pair of strengths against the canonical
recipe. It rejects incomplete or duplicate matches and any strength the
composer would round beyond three decimal places. A synthetic two-LoRA test
saved and reopened that evidence, applied the setup to a separate draft and
verified both strengths in source order. Existing import receipts retain
their original format when no LoRA matches are recorded. The exact registry
picker now uses this save contract.
Model Matches prompts for each source LoRA in order and adds the stack to
Reusable Setup only after all choices are accepted. Cancelling the second
picker leaves the draft unchanged. A retry through visible controls saved
both exact choices and strengths and reopened their source evidence, using
synthetic picker results. The source bytes stayed unchanged. Manager export
remain open for installed qualification.

The dark synthetic Generate journey used the real model registry and
selector with two generated local LoRAs. It reopened the saved import details
after the source file was removed, applied the setup to a separate draft,
and closed with the draft saved. The request retained both exact IDs in source
order with their distinct model and encoder strengths. Twelve offscreen
captures reported no geometry issues. The model selector's content still
uses its generic heading, with the source name and stack position in the
window title. The picker now repeats the name and position in its existing
intro. The light-theme journey passed with twelve geometry-clean captures.
Both picker captures show the source name and position above the model list.
The separate model-selector artwork close test failed with both the changed
and baseline selector. It concerns the import-plan artwork child, outside
this setup route. Installed Manager checks remain open.
Light capture report `.tmp/ui-review/swarm-lora-context-light-20261108/report.json`,
SHA-256 `c93d5c3b614c22e5dc341ba82ccbd243d6b40306cde26758fe2e22af93ff48bc`.
Dark capture report `.tmp/ui-review/swarm-lora-journey-20261108/report.json`,
SHA-256 `80ccd5e40bbb5c5ff1b4ade2fb61f31e897ccbf703be91f1dfef6c7002ca01a7`.

Source Details now explains a precision hold before any exact LoRA picker
opens. Trailing zeroes stay valid. A held stack leaves the preset's other
reviewable choices available. The parser and offscreen dialog suites passed
107 cases.

## Character and Outfit-derived setup suggestions — 2026-09-26

**Co-observed starter addition — 2026-09-27:** The guided image-evidence review
can now propose one small, removable appearance or clothing starter when its
exact owner assignments occurred together in at least two distinct eligible
images. It uses the existing captured sources and save recheck, not marginal
per-tag counts or image-wide prose. Reviewed conflicting looks with no chosen
focus withhold the starter. Individual suggestions, descriptions, exact source
examples, manual prompt parts and resource choices remain optional paths in the
same composer. Explicit Use copies checked text; Review and Save and later
request application remain separate. This does not discover an Outfit record,
prove a universally compatible look or add durable per-trait provenance.
Synthetic Character/Outfit real-entry starter-to-saved-draft routes pass in both
themes; real-library responsiveness and human comprehension remain open.

The user request to reuse recurring Character appearance tags/descriptions and
assemble outfit presets maps to the existing guided `GEN-13` route: choose a
canonical Character or Outfit, explicitly include libraries, find suggested
details, select/edit prompt parts, save a Generation Setup, then separately use
it in a new image draft or keep it for later. A clothing-focused setup is not
a newly discovered canonical Outfit. Exact repeated 2–4-word description
excerpts remain image-wide suggestions, not semantic paraphrase clusters or
confirmed owner traits. Current look branches require reviewed unconditional
same-owner conflicts; conditional exceptions and unnamed full-outfit discovery
are not inferred. Saved setups retain authored prompt parts, not per-trait
supporting-image provenance. Counts describe observed evidence, not confidence
or identity. Human novice/expert acceptance and real-library responsiveness
remain open; this is a reconciliation of existing scope, not a new owner.

**Exact recurring clothing groups — 2026-09-27:** After reviewing a Character
or Outfit's selected image scope, the user may explicitly use a suggested
clothing group assigned together to one owner occurrence in at least two
distinct images. The short list keeps each member separate for editable Outfit
prompt text and shows distinct-image support; optional individual suggestions
and exact look focus remain available. Divergent duplicate copies, ambiguous
Outfit links, and multiple different owner sets within one image do not
establish group support. Long or unsafe sets are omitted whole rather than
truncated into a fictitious partial outfit. This exact-set rule misses partially
tagged variants and does not discover, name, create, or confirm a canonical
Outfit. The existing frozen-source recheck still guards save; no per-trait
provenance is stored in the source-free setup.

**Optional source-image inspection — 2026-09-27:** For a highlighted suggestion,
Evidence and Customize now offers up to three captured supporting copies by
library and filename. View Source Image opens the shared protected image viewer
in a read-only child, leaving the authored setup and selected detail in place.
Its exact library identity, readability and image/sidecar fingerprints must
still match before any pixel decode; a changed source shows Find Suggested
Details recovery without silently switching copies. The bounded examples are
not an exhaustive support list, an owner-region claim or portable provenance.
Synthetic Character and Outfit real-entry routes pass through preview, reviewed
save and separate Generate draft; the Character route also holds a changed
sidecar, refreshes and continues. Twenty-six ordered dark captures under
`.tmp/ui-review/20260927-character-source-preview-05/` are geometry-clean.
The selected 10,000-sidecar synthetic qualification passed in 18.595 s source
discovery with cancellation and stale-save refusal. Real-library responsiveness
and human novice/expert understanding remain open.

**Disposition: partial `GEN-13` implementation; acceptance remains open.** A
selected canonical Character or Outfit now enters an included-library suggestion
review from Tag Encyclopedia. Current structured sidecars are read without
source writes; suggestions separate per-owner tags from image-wide text, expose
distinct-image support and coverage, and copy only checked details into editable
parts of the canonical setup composer. A source recheck holds stale saves. A
synthetic visible Character and Outfit journeys reach separate saved Generate
drafts; multi-subject, shared-outfit, variant and stale-source tests pass.
The bounded shortlist now reserves recurrence-ranked space for owner tags,
image-wide context and descriptions, then fills remaining places by support;
one-off owner tags cannot bury a frequently repeated description. Descriptions
now also yield bounded exact 2–4-word excerpts when the same literal wording
occurs in at least two eligible distinct images, even if whole entries differ.
Review retains up to three original source sentences, keeps excerpts image-wide
and unchecked, and suppresses an identical excerpt when assigned owner evidence
already covers all its supporting images. Negated or uncertain clauses are
omitted rather than converted into positive claims. This is literal recurrence,
not semantic paraphrase matching or a confirmed Character/Outfit fact;
image-wide wording can concern another subject. Users choose and edit what goes
into the canonical setup.
An additional reviewed placement control now shows each candidate's target
prompt part. Image-wide confirmed tags and literal description excerpts still
start as Other prompt text; users can deliberately place them in Character
traits, Outfit details, or another part without upgrading their image-wide
evidence to an owner-specific fact. Direct owner-assigned candidates retain
their fixed part. Synthetic real-entry Character and Outfit routes exercise
both types through save and separate draft application, without source writes.
An optional disclosed **Focus on a look** choice now narrows the same reviewed
sources to a named Outfit assigned on exactly one selected Character occurrence,
or to an exact appearance/clothing detail assigned to the selected Character
or Outfit occurrence. The shared Outfit route can use any wearer with that
single precise outfit assignment. Image-wide tags and descriptions on those
eligible images remain context, not owner facts. Missing tags and failure to
co-occur are not treated as contradictions. Switching focus clears prior
suggestion checks while preserving authored setup text; All observed details
restores the default report. The bounded focus menu and one active report reuse
the initial source capture without another disk scan, and exact save recheck
remains unchanged. Human understanding remains open.
The initial conflicting-look slice uses only positive per-owner assignments
and reviewed, enabled, unconditional same-character System Knowledge constraints
to identify incompatible branches. A branch descendant such as very long hair
must stay with its long-hair branch. Count distinct supporting images for each
alternative and disclose owner occurrences containing both incompatible branches
as unresolved, rather than turning missing tags, image-wide text or descriptions
into opposites. Conditional allowances and accepted image exceptions require
separate policy qualification; skip them rather than announcing a false conflict.
Capture and recheck the exact relationship/policy authorities before saving any
setup that used an alternative. The current implementation qualifies unconditional
reviewed same-owner conflict rules, excludes ambiguous/accepted-exception
occurrences, and offers each supported branch in the existing optional focus
menu while keeping All observed details as default. It is not a claim that each
branch defines a complete look. Conditional policies and broader semantic
conflict classification remain unimplemented.
The saved version-3 setup holds selected prompt parts, not durable per-trait
source provenance; portable export must not imply that evidence is embedded.
The source-matched selected-10,000-sidecar rerun with excerpt extraction at
`.tmp/scale/character-suggestions-10000-excerpts-20260926-02/report.json`
passed cancellation and stale-save refusal: discovery 78.445 s, suggestion
aggregation 0.412 s and exact source recheck 2.704 s. The repeated-description
fixture exercises excerpt aggregation, but the one-machine discovery time is
still too long for a responsive large selected-library review.
The follow-up source reader uses a four-slot read-only fingerprint window
inside each checked library. SQLite checks, annotation parsing, candidate
ranking and publication remain ordered on the coordinated review worker;
all scoped row fingerprints still enter the exact save recheck. The window
does not cross a library boundary, so Stop after one library cannot open the
next. It does not read beyond the selected image limit and waits for running
file calls to finish on cancellation or failure. The unchanged source-matched
10,000-sidecar qualifier passed twice at
`.tmp/scale/character-suggestions-10000-prefetch-20260926-01/report.json`
and `.tmp/scale/character-suggestions-10000-prefetch-20260926-02/report.json`:
discovery was 19.104 s and 18.384 s, aggregation 0.368 s and 0.367 s, and
exact source recheck 2.406 s and 2.345 s. Cancellation and changed-sidecar
save refusal passed in both runs. Focused tests additionally cover the four-read
ceiling, ordered evidence, stop, scope limit, missing sidecar and same-size,
restored-mtime mutation. The comparison is one-machine synthetic evidence,
not a guarantee of live-library speed or human comprehension of progress.
The final callback-thread correction keeps caller cancellation checks on the
review worker and uses a worker-local stop signal for the file reads. Its
source-matched rerun at
`.tmp/scale/character-suggestions-10000-prefetch-event-20260926-01/report.json`
passed at 18.617 s discovery, 0.401 s aggregation and 2.429 s recheck.
The checked-only federation guard was rerun against that same source at
`.tmp/scale/character-federation-prefetch-event-20260926-01/report.json`:
one checked source took 0.015 s with 10,000 unchecked indexed rows, and the
unchecked index was forbidden from opening or decoding.

The 2026-09-28 source-read safety correction inventories selected image
families in bounded 256-row, enumeration-aware batches before scheduling the
four sidecar-fingerprint workers. An unavailable family is excluded from
candidate evidence and captured as a metadata/availability observation, not
as a fabricated missing sidecar or exact content hash. Discovery, Save recheck
and example preview guard current provider state before sidecar bytes or pixels
are opened; an availability transition holds Save or preview for a fresh
suggestion review, while a genuinely missing sidecar retains its separate
exact `exists: false` check. Synthetic cached-unavailable, three Windows
remote-attribute variants, enumeration-only recall, local-to-remote recheck,
missing-sidecar, cancellation, ordering and batching tests pass. The
source-matched selected 10,000-sidecar rerun at
`.tmp/qualify-gen13-read-20260928-02/report.json` passed with 18.881 s
discovery and 4.238 s recheck; the checked-only guard at
`.tmp/qualify-gen13-federation-20260928-02/report.json` left 10,000 unchecked
rows unopened. These are synthetic one-machine results, not live-library
speed, provider-race elimination or human-comprehension proof. The extended
federation qualifier then passed with 10,000 selected sidecars plus 10,000
unchecked index rows in one synthetic run at
`.tmp/qualify-gen13-federation-mixed-10000-20260928-01/report.json`:
19.657 s selected discovery, 0.161 s suggestion aggregation and 4.548 s
exact recheck. The unchecked index was forbidden from opening or decoding;
the runner's original one-selected default and a small mixed-scope case also
passed. Fixture creation was timed separately. This closes the combined
synthetic-scope check, not representative live-library responsiveness,
long-review progress/Stop comprehension or human novice/expert acceptance.
Ten-thousand-image aggregation passes in memory. The indexed reader now streams
bounded batches so cancellation and the selected-scope limit can stop before a
full index decode; a real temporary SQLite/sidecar test preserves scoped reads
and stale-save refusal. The separate synthetic 10,000-image qualification at
`.tmp/scale/character-suggestions-10000-20260926-03/report.json` passed on
2026-09-26 with image-matched sidecars: fixture publication 16.351 s, indexed
current-sidecar discovery 99.892 s, aggregation 0.211 s, and exact source
recheck 3.545 s. Cancellation and changed-sidecar refusal passed. A prior
image-matched run took 95.777 s for discovery; an earlier run with sidecars
carrying a shared image name measured 26.284 s. The two faithful runs indicate
an uncomfortably long source review, and neither establishes a responsive
real-library path. The final receipt records application, Git, runner and
source identities. These are one-machine measurements, not a speed guarantee
or live-library evidence.

The real multi-library `FederatedDatasetIndex` previously had no stream, so
this dialog fell back to materializing `all_records()` for every active library
before filtering the checked scope. It now validates the checked IDs, streams
only those indexes, opens their fresh-row connections lazily, and uses a
selected-library evidence token. An empty or invalid explicit selection never
broadens to every library; unchecked index changes no longer hold a setup that
did not use them. A delegated iterator is closed on cancellation or scope-limit
failure. The synthetic two-library receipt at
`.tmp/scale/character-federation-10000-20260926-01/report.json` confirms
one checked source was discovered in 0.029 s with 10,000 indexed rows in an
unchecked active library; guards forbid opening or decoding that unchecked
index. This measures selected-scope exclusion, not a 10,000-source review.
The current source-matched selected-library rerun at
`.tmp/scale/character-suggestions-10000-federation-update-20260926-01/report.json`
still took 93.259 s for discovery (aggregation 0.209 s, source recheck
3.285 s). The visible-control Character and Outfit journeys were recaptured
with the real synthetic federation at
`.tmp/ui-review/20260926-character-federation-02/`; both reached separately
saved Generate drafts without geometry issues in 18 captures.

A changed canonical owner/tag revision holds save until Find rereads that owner
and image evidence in place without losing edited setup text. Still needed:
selected 10,000-sidecar responsiveness investigation/optimization and human
novice/expert acceptance, including whether visible progress and Stop are
understandable during a long review.
The 2026-09-26 save-to-use continuation labels all rows as suggestions, noting
that a directly assigned trait may have one supporting image while a literal
recurring description excerpt requires more than one. After canonical save, a
visible choice either keeps the setup in the shared browser or opens that saved
path for reviewed application in a separate new Generate draft. Leaving the
still-open Tag Details uses its existing save/close guard first; neither choice
applies a setup or runs a generator without the later review. Five connected
synthetic Character/Outfit variants and the focused setup UI tests pass;
`.tmp/ui-review/20260926-character-use-now-06/` contains the direct route,
including a saved-choice widget grab and geometry-clean review/application
captures. Live-library speed and human novice/expert comprehension remain open.
`GEN-12` SwarmUI preset round-trip is separate.
Existing reviewed Tags/Descriptions and canonical Character/Outfit records can
shortlist source images, but a flattened image-wide cache does not establish
which subject wears an outfit or owns an appearance trait. A Character–Outfit
association likewise does not mean every appearance of that outfit is the
selected character. Candidate frequency must count distinct eligible images
in an explicitly selected scope, then separate confirmed owner-specific facts
from mere image-wide co-occurrence and description excerpts. Show the numerator,
eligible denominator, ambiguous/unavailable/stale counts and conflicting
variants. Missing evidence is not a negative finding; duplicated images must
not inflate apparent support.

The route starts from a Character or Outfit, offers a compact **Suggest a
Generation Setup** action, then a review of identity or clothing candidates.
Scene, pose and style are optional and do not become identity traits. Experts
can inspect source counts and excerpts, modify every selected part and add exact
models, LoRAs and settings through the existing composer. Save to the same
Generation Setup store, then separately apply to Generate with fresh resource
and readiness checks. Revalidate source identity before saving while retaining
the user's edits. This is reusable prompt guidance, not a write to Image
Knowledge, System Knowledge, Character/Outfit ownership or a promise that the
generated character will match. Test multi-subject ownership, reused outfits,
contradictory appearances, 10,000-image bounded discovery, stale sources and
visible novice/expert save/apply/recovery before acceptance.

## Protected video model storage — 2026-09-18

Product fit: Video now uses the canonical model registry, storage policy,
capacity review, execution leases and successful-use service to prepare the exact
Wan model, text encoder and VAE. Archive originals, independent Keep Warm choices,
raw generation evidence and unreviewed Ingest return retain their existing authority.
This candidate does not complete VID-03 or broad MOD-01 acceptance.

Prepare Model Storage captures exact selected registry locations and runtime
settings. Preview verifies the pinned recipe and shows the complete copy and
least-used cleanup consequences; Prepare Models creates one dedicated owner.
Use Prepared Models returns fresh bound state, then the parent separately starts
the runtime. Setup and model choices remain locked while that owner is retained.
Tiered storage cannot use the legacy manual start path. Closing during copying
requests cooperative cancellation and stays attached until the worker finishes.
Recover Model Preparation reads the chosen exact owner even when status fails;
explicit recovery, unstarted discard and owned stop never adopt an old process
or resubmit a video job. A never-reserved interrupted intent can be closed only
after canonical lease checks, without changing registry protections.
Reopening a bound, unstarted preparation restores its exact source, interpreter,
workspace, port and model bindings while preserving the current clip prompt.
That display projection reads anchored ownership metadata only; Start still
revalidates current files, and changed library boundaries hold the operation.

The closest mature pattern is Anima model preparation: shared capacity text,
exact complete-set review, visible retained state and guarded recovery. The
necessary difference is lifetime: the dedicated Comfy runtime keeps one
reservation across clips and idle gaps. A separate Windows supervisor owns the
process tree; stop requires positive terminal evidence and a fresh exact named
Job check showing zero processes. Missing process IDs, controller exit, corrupt
evidence and uncertain startup do not release inputs. Ambient credentials and
unrelated environment paths are excluded from retained launch metadata.

The loader contract pins 15 public source files at Comfy commit
ee71d5c4993f29086b27fde1629a945ae48425bf. Its original bootstrap restricts stock
model lookups to the exact three verified paths and exposes an owned nonce-bound
identity endpoint. This is an implemented CollectiGen extension, not a stock API.
Only the fixed registered Wan triple is admitted; a family label or caller-supplied
qualification flag is insufficient. The issuer preserves selected Archive sources
when Fast locations are added. Current validation may hash those large inputs
repeatedly; latency optimization remains separate from correctness evidence.

Successful-use admission is retained before upload/submission for each distinct
clip attempt. Exact native history, complete decoding, lineage and persisted
read-back must agree before counting. Recovery reuses the original admission;
tracking disable/reset, cancellation, failure, manual runtimes and uncertain
outputs never gain successful counts. An optional usage-write failure keeps the
verified output usable and records retry_pending. A crash before admission-token
persistence stays uncounted rather than acquiring a later tracking epoch.

Evidence: lifecycle checks pass 38 distinct cases: 24 cases including interrupted-
intent/missing-receipt/race cases (.tmp/comfy-orphan-lifecycle-v1.xml). Two affected
issuer-to-lifecycle single/tiered cases pass again in
.tmp/comfy-orphan-issuer-v1.xml; the other 21 issuer cases retain their unchanged
.tmp/comfy-video-issuer-v1.xml evidence. The earlier runtime/supervisor checks and
one separately authorized tiny Windows child/grandchild fixture retain their
exact recorded proof; all fixture processes stopped. Adapter/execution/final-size
checks pass 63 cases in .tmp/video-successful-use-v1.xml. Another 14 lifecycle
projection cases pass in .tmp/comfy-bound-config-v1.xml without probing source
or model files. The final parent, preparation dialog, setup and shutdown checks
pass 54 cases in .tmp/video-storage-integrated-v4.xml; this replaces earlier UI
evidence after connected recovery fixes. Navigation, public-source inventory and
test-routing checks pass 92 cases in .tmp/video-storage-tooling-v1.xml. The map
validates 796 targets with zero errors; the four-document audit passes.

Final synthetic 1080p visual evidence passes 22 states in
.tmp/ui-review/video-runtime-storage-20260918-v3/report.json. All 22 preceding v2
views were inspected, then all eight affected parent/child state views were
inspected again after replacing internal state labels with Ready to Start and
Needs Recovery. Wrapped model paths and the retained locator no longer clip;
exact least-used victims, cleanup consequences and fixed recovery actions remain
visible. Initial clipping reports remain retained as superseded evidence.

No real Comfy execution has run with this new loader/supervisor. The historical
September 17 I2V/T2V/offline results remain historical and were not rerun or
rehash-qualified. Complete runtime/dependency closure, redistribution attribution,
machine peak calibration and one consolidated output-quality review remain open.
No install, download, live user-model read, GPU run, publication or release was
performed for this candidate.

## Protected runtime qualification preparation — 2026-09-18

Product fit: the protected Video storage candidate needs current runtime evidence,
rather than applying an older successful clip to a different loader and process
owner. This preparation reuses the canonical selected-pack, request, runtime and
model identities; it does not create another model inventory or readiness flag.

The source-only qualification helper prepares an inert plan from explicit selected
metadata and compares a supplied report with that exact plan. Its contract binds
the pinned loader source, bootstrap, supervisor, interpreter, selected pack,
three-model recipe and request. Referenced source/model/runtime paths are data;
planning does not follow them. The future execution protocol names required
closure, native readiness, representative output, owned cleanup and resource
evidence, with their remaining access/execution authority boundaries.

A matching metadata report proves only that its declared identities agree.
It cannot establish that the reported work happened, grant execution permission,
clear attribution, or set runtime/offline qualification. Historical, incomplete
or mismatched evidence remains unsuitable for the new protected runtime.
Installed-resource inspection, selected copying, downloads or installation,
native I2V/T2V and distribution remain separate actions requiring their existing
explicit authority. The completed historical fixture is not rerun by this tool.

Maintainer commands (explicit synthetic JSON inputs only):

```powershell
.\.venv\Scripts\python.exe tools/qualify_protected_video.py plan --selection selection.json --runtime runtime.json --request request.json --output plan.json
.\.venv\Scripts\python.exe tools/qualify_protected_video.py check --plan plan.json --report report.json
```

`selection.json` is a canonical selected-pack manifest; `request.json` is one
versioned VideoGenerationRequest. Runtime metadata uses schema
`collectigen.protected-video-runtime-selection.v1`, with `config`,
`source_prefix`, `python_sha256`, `model_manifest` and `runtime_fingerprint`.
These are supplied declarations, not a discovery mechanism. Default/help is
inert; artifact output creates one new file, refuses overwrite/linked paths and
checks readback. See the synthetic test fixture for the complete input shape.
Reports contain the exact plan digest/binding and retained digest/size declarations
for every required evidence category; matching reports return only
`compatible_metadata_only`, with all three authority/qualification flags false.

Verification: 25 synthetic helper checks pass in
`.tmp/protected-video-plan-v2.xml`; 50 focused routing/public-inventory checks
pass in `.tmp/protected-video-root-tooling-v1.xml`. The root planner selected 168
coarse modules and a full-checkpoint flag because routing/public inventory also
changed. The checks cover those exact boundaries; this is not complete suite or
runtime qualification. No Qt state, live resource or historical fixture changed.
