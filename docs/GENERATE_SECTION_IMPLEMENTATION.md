# Generate section implementation — 2026-09-17

User approval: coordinate implementation of the integrated workflow proposal,
including video-aware design. Owners remain `UI-06`/`UX-01`, `MOD-01`/`MOD-02`,
generation planning/execution and the existing editing/video follow-ups.

Product fit: connect model discovery and setup to persistent image/video-capable
generation drafts using the existing registry, guidance, prompt vocabulary, jobs,
lineage and verified Ingest handoff. Preserve exact source evidence and overrides.

## Change-to-check map

| Internal work | Owned paths and direct consumers | Checks and additional gates |
| --- | --- | --- |
| Model locations/family foundation | `core/model_organization.py`, `core/model_workspace.py`, `core/folder_locations.py`, `qt_app/folder_locations.py`; acquisition and Setup consumers | Synthetic destination, classification, conflict, stale-save and folder UI tests; no actual model moves or acquisitions. |
| Persistent Generate and contextual Remix | `qt_app/generation_page.py`, `qt_app/generation_workflow.py`, `qt_app/generation_dialog.py`, shell/gallery entry points | Draft/source/Setup-return, prompt editor and navigation tests; fresh shell smoke and focused 1080p Generate evidence. |
| Setup, model browser and metadata integration | `qt_app/pages.py`, model selector/workspace, selection helpers | Setup navigation and storage ownership; exact selected-hash query, cached/offline/consent, family filters; affected 1080p evidence. |
| Further executable creation/editing | Existing generation/editing/video adapter owners | Determine exact admitted capability before exposing execution. New inputs, masks, companions and output types require their own source, cancellation, verification and recovery checks. |

Closest mature UI: existing Models cards/selector, image tag editor, Setup
navigator and Ingest return. Reuse those controls and authorities. Persistent
Generate is an additional shell workspace, so the shell smoke gate applies.
Model discovery and online enrichment remain deliberate; development checks use
synthetic fixtures and do not inspect user models, images or Local Only data.

## Progress and remaining gates

### Current integrated continuation (supersedes historical checkpoint limits)

On 2026-09-17 the separately authorized synthetic Wan2.2 TI2V-5B T2V and I2V
jobs both completed and passed full 49-frame H.264/MP4 decoding at 1280×704,
24 FPS. Whole qualification job elapsed times were 383.37s and 519.73s;
native runtime prompt times were 304.49s and 441.08s. The owned process stopped
after both jobs; an exact PID query confirmed its absence. Retained evidence:
`.tmp/generate-section/wan-live-20260917-120155/qualification-summary.json`,
the per-job receipts, runtime log and five-second resource samples.

Sampled peak device memory was 15,872 MiB on the 16 GiB RTX 5060 Ti. This is
whole-device sampling, includes other resident display/application memory and
can miss short peaks; it is not a process peak or an OOM-free promise. The
minimum observed free disk was 174,839,050,240 bytes. First-frame inspection
found the requested synthetic blue cube and the preserved I2V source scene;
this is not consolidated temporal/output-quality acceptance.

The corrected runtime pins its bootstrap, explicit database/user/input/output/
temporary/cache roots, source and three model identities. Earlier UUID HTTP400
was rejected before native queue admission; canonical UUID wire IDs now retain
the same internal job identity. Original approved model acquisition completed
with full hashes; no further models or runtime updates were installed.

Problems now hands its selected image and recorded reason into a repair draft.
Repair approaches offer painted-area repair, light touch-up, rework and loose
reference guidance. Results return to Ingest unreviewed; the original Problems
entry is not automatically replaced or resolved. ControlNet selections survive
mode switches as inactive draft choices. Source controls scroll within the
1080p workspace.

Image and video drafts now drain real asynchronous work and exact submitted
jobs during app shutdown. An idle owned video runtime is also stopped. Failed
stop retains ownership and supports deliberate retry; a declined app close
restores editing without restarting jobs. Loaded video requests preserve
unexposed values; fractional FPS/unmapped fields remain inspect/save-only.
PNG orientation that would differ from native loading is rejected with a
correction action; JPEG/WebP conversion retains exact original/derived lineage.

BUG-272: one atomic process-wide reservation now permits only one owned Video
runtime across retained drafts. It is reserved before launch and released only
after confirmed process exit. If post-launch bookkeeping and cleanup both fail,
the matching draft retains the exact child handle, blocks preparation and offers
Stop Runtime retry. Native jobs use the shared serial GPU resource. This does not
govern external applications or promise OOM-free execution. Final runtime, UI,
failure recovery and pack checks: 76 passed in
`.tmp/generate-section/final-runtime-recovery-pack-02.xml`.

Integrated evidence: 223 affected tests in
`.tmp/generate-section/continued-final-06.xml`; follow-up final-video timeline
tampering and GPU qualification boundaries passed 17 checks; pack entry and
draft lifecycle follow-ups passed 37 checks. These overlap and are not a summed
unique-test count. Final synthetic 1080p capture has 23 states with no detected
geometry issues in `.tmp/generate-section/visual-final-08/report.json`; protected
source/crop and the normal offline pack builder entry were visually reviewed.
The final builder, connected pack export UI and native failure recovery passed
33 checks in `.tmp/generate-section/final-resource-recovery-pack-01.xml`.
Native OOM/disk-full histories retain exact failed evidence. Local output ENOSPC
retains an uncertain receipt and recovers the exact output without resubmission.

Final video resize, protected crop preview and offline selected-file pack now
have connected UI/service paths. The normal pack builder rechecks reviewed source,
runtime and model identities and selects bounded runtime files; an actual synthetic
builder-to-preview/export/verification test passes. No installed runtime was
enumerated or copied for this verification. Parent VID-03 remains open through consolidated output-quality review;
independent offline execution is not proven by verified installed files alone.

- Starting checkout: clean `689713ca`; earlier `a2a20e26` generation safety
  evidence remains valid for unchanged code only.
- User approved implementation; research review no longer blocks this scope.
- Two independent implementation workers: model locations and persistent
  Generate. Coordinator owns integration, Setup/browser/provider work, docs,
  final verification and scoped local commits.
- The original checkpoint made no downloads or runtime changes. The current
  continuation separately acquired the three approved models and performed the
  two approved synthetic jobs above. No runtime update, publication or release.
- Parent acceptance remains open. The original first-scope deferrals for presets,
  wildcards, outpainting and guidance were superseded by the approved continuation.

## Implemented scope

- Generate is the primary navigation home; Dashboard no longer duplicates it.
  Independent drafts retain state across navigation. Right-click Remix uses the
  clicked image and available generation evidence. Shared Tag suggestions append
  only to the chosen prompt; they never write Image Knowledge.
- Source-bound Remix, painted-area editing and generative upscale use one
  request/review/job path. Source PNG/JPEG is bounded to 4 MiB and 16,777,216
  pixels. SD1/SDXL adapter parameters and dimensions must pass preflight.
  Masks survive mode changes and save/reopen, with source/hash binding,
  brush/erase, undo/redo, clear/invert, zoom/fit and inward feather.
- Masked generation retains raw-result.png and a protected-pixel composite;
  exact source/mask identity, compositing version and generator evidence travel
  with the unreviewed result. Preview and Ingest recheck the retained receipt
  and output bytes. No cancellation/retry path silently resubmits.
- Setup separates analysis, generation, upscaling and Model Locations. Existing
  settings and indexed files remain in place. Destination templates distinguish
  Images/Video, family and role plus Shared, Analysis, Upscalers and Unclassified.
  Video cannot fall back into a legacy image destination. Alias and modality
  conflicts require correction rather than an arbitrary recommendation.
- Models retain cards/folders, family alias filtering and exact provider claims.
  Selected-hash Civitai lookup opens the existing cache/consent workflow without
  contacting the provider automatically. Local names and declarations remain
  separate. Recommendations preserve explicit values; a family folder or a
  provider repository alone cannot select an exact variant recipe.

New reusable owners: core/model_organization.py, model_setup_recommendations.py,
generation_inputs.py and generation_masks.py. Qt adds generation_page.py and
generation_mask_dialog.py, reusing existing registry, guidance, jobs, plan
storage, gallery dispatch and Ingest transactions.

## Continued combined milestone implementation — 2026-09-17

The user subsequently requested completion of both the Training and Generation
milestones, including the remaining named features, followed by a combined bug,
UI and workflow review. The earlier deferred list below describes the original
checkpoint, not the current authorized implementation scope. Training and the
combined coordinator own shared shell, test harness, public source manifest and
the final staging window; this task owns Generation integration.

Current change-to-check map: generation masks/execution → crop input identity,
protected full-size compositing and retained raw output; planning/dialog/workflow
→ independent iteration identities, verified-result reuse and successful-only
Training handoff; model selection/discovery → exact cached tensor matching,
contextual compatibility and provider trigger suggestions. Pure prompt templates
and typed video contracts have their own focused tests; neither establishes live
execution support. Existing source privacy, explicit submission and ordinary
unreviewed Ingest boundaries remain unchanged.

Implemented continuation: Paint Area crop context with saved padding, bounded
generator canvas and full-source compositing; contextual LoRA/VAE compatibility
views with Unknown/Show All recovery; explicit selected-model discovery in SwarmUI;
same/new-seed independent iteration and verified-result Remix/upscale handoffs;
model requirement summaries and selectable exact-hash provider trigger words;
successful-only `on_opened(dialog)` for Training handoff. Pure preset/wildcard
resolution and versioned rational video timing/request contracts are present;
their UI/backend integration is now present, with continued qualification below.

### Continuing verification and live boundary

The continuation adds explicit preset/wildcard editing, exact Swarm companion
binding and output verification, protected previews, canvas expansion, typed
video drafts and native Comfy execution/recovery, and desired final-size guidance.
Final size is separate from the diffusion canvas. A reviewed faithful Lanczos
stage preserves the raw generator PNG and records both identities. Generative
PostApply refinement now reuses the exact main model within its canvas budget,
records effective second-pass steps and seed, and faithfully resizes the verified
refined output to a larger final canvas when requested. The actual diffusion
canvas has a conservative family-area limit, including the smaller crop canvas
for Paint Area. This limit does not promise GPU memory fit or checkpoint quality.

Earlier continuation evidence (overlapping sets, not additive): 109 image execution,
conditioning, component and output-processing checks; 74 registry/acquisition
checks including exact FP8 byte bounds; 27 native runtime/transport/adapter checks;
37 video-draft/protected mask UI checks and 21 synthetic visual states in
`.tmp/generate-section-video-mask-review-20260917/report.json`. Current integrated
checks and separately authorized live results are recorded above. No full-suite claim.

The user separately approved acquisition of exactly three pinned official Wan
resources and two bounded synthetic video jobs. All 18,144,966,705 bytes were
verified and published without clobbering existing files into the Wan2.2 role
folders below the designated model root. The UMT5 download exposed missing FP8
inspection support; standard byte-width support was added and the verified stage
recovered without a second download. Exact identities are retained in the local
acquisition receipts and `.tmp/generate-section/wan-acquisition-result.json`.

The first isolated runtime attempt exposed a serious launcher defect: Comfy's
legacy database migration attempted to rename its installation-level database
even with an explicit base directory. The rename failed because the database was
in use; the owned test process was stopped. No database inspection was authorized
or performed by the agent. The T2V submission returned HTTP 400 and the I2V
connection failed after shutdown; no playable output was accepted. Evidence is
retained in `.tmp/generate-section/wan-live-20260917-113320`.

The corrected launcher explicitly selects database, user, input, output, temp
and cache locations, disables installation bytecode writes and fingerprints
startup/database source. Independent review covered inherited cache overrides and
late implicit model-config loading; the replacement live tests above passed.
The combined coordinator owns consolidated review and final staging. Earlier
checkpoint statements below describe the original commit only.

Verification so far: 117 affected tests passed in
`.tmp/generate-section/continued-core.xml`. Earlier crop/mask/UI subset: 57 passed;
these overlap and are not additive. Worker model-selection checks: 36 passed;
exact model discovery: 12 passed; prompt template contracts: 10 passed; temporal
contracts: 16 passed. These earlier subsets are superseded for changed paths by
the integrated evidence above. Preset UI, native video workspace, exact component
mapping, outpainting, ControlNet/reference guidance and authorized live video
qualification are implemented. The final shared workflow review and consolidated
user acceptance remain separate from these automated checks. A compact recovery checkpoint is retained at
`.tmp/agent-checkpoints/generate-section-implementation/checkpoint.md`.

## Original checkpoint verification and limits

- Integrated generation checks: 186 passed in
  `.tmp/generate-section/generation-final-02.xml` (nine affected modules).
- Models/provider/guidance/folder/Swarm UI checks: 167 passed in
  `.tmp/generate-section/models-setup-final.xml`. Changed Setup routes/storage:
  13 passed in `setup-final.xml`. Final affected draft/page/folder/navigation
  checks: 105 passed in `final-ui-integration.xml`; these overlap the earlier
  checks and are not an additional unique-test total.
- Final folder/stale-input guard subset: 17 passed in `final-guards.xml`.
  Navigation map validation: 272 targets, zero errors with the concurrently
  reviewed Training paths explicitly allowed before their separate commit.
- Focused UI captures: `.tmp/generate-section/visual-03/report.json`, 16 states,
  no geometry issues. Inspected source preview, mask overlay, light upscale,
  model locations and selected-hash metadata. Final affected captures supplement
  these after small page/result-preview integration changes:
  `.tmp/generate-section/visual-04/report.json`, 16 states, no geometry issues.
- Shared shell: `.tmp/generate-section/shell-02/report.json`, nine pages including
  concurrent Training, no geometry issues. The prior shell-01 failed an
  intermittent activity-strip assertion; unchanged assertion passed on rerun.
  Diagnostics were added; its underlying cause is not established as fixed.
- Broad Setup runs hit Qt event-loop teardown access violations. Focused changed
  Setup route/storage tests are used instead; no full-suite pass is claimed.
  The planner's 110/230-module fallback overselects shell consumers; this ledger's
  explicit behavior map, focused tests and shell capture are the chosen boundary.
- Separate Training work shares shell/roadmap/map files and is excluded from this
  task's commit through exact intermediate content; its own task owns acceptance.

No new live generation, model acquisition, runtime update, private-library read,
file relocation or release occurred. New img2img/masked/upscale transport is
synthetically verified, not live-qualified. Execution remains limited to the
installed supported local SD1/SDXL adapter; LoRA/VAE browsing does not imply those
overrides or Anima/Flux/video execution are admitted. Video temporal controls and
execution, crop context, outpainting, controls, presets and wildcards remain at
their separate roadmap gates. Parent milestones and subjective acceptance stay
open; this is a source implementation checkpoint, not a packaged release.

## Consolidated acceptance walkthrough

1. Open Generate, create two drafts, switch sections and return. Confirm prompts,
   model choices and seed choices remain independent.
2. Right-click a non-private test image in Ingest or Dataset, choose Remix, edit
   prompt chips and amount of change. Paint a mask, switch mode and return, then
   save/reopen the plan from the same source. The mask and exact settings remain.
3. Review Setup's AI Tools & Models tabs and preview a family folder layout.
   Saving destinations must not move current files. Check Models cards/family
   hints and selected-hash metadata lookup without enabling an unwanted lookup.
4. With a supported local generator, review/prepare one chosen test request,
   inspect its verified result and send it to Ingest. It must arrive unreviewed
   with source/model lineage; masked output must preserve protected pixels.
