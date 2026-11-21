# Resolution workflow

`AI-02` in the [roadmap](ROADMAP.md) owns C10. `EDIT-01` reuses the derivative
boundary below; this checkpoint does not close the broader editing/version-manager
scope. The earlier packaged alpha does not contain these Unreleased changes.

## Product fit and authority

Review current pixel dimensions in Ingest and Dataset, then create deliberate
resize versions through one shared dialog. Reuse gallery selection, the shared
job coordinator, stable source reads, verified writes and ordinary Ingest transfer.
Keep resolution preferences separate from Image Knowledge, technical quality,
review decisions, training readiness and source generator dimensions.

## Implemented candidate

- **Resize choices and model availability:** Simple Resize uses Lanczos on CPU;
  AI Upscale uses a local ESRGAN 4x Safetensors model; Generative upscale opens
  a separate source-bound Generate draft and never dispatches a Resize job or
  falls back to Lanczos. Choose Model and Get Upscaler Models remain visible beside
  the selected model; an exact local file path and Choose File are one nearby
  disclosure away. Get Upscaler Models opens the shared optional-download window;
  Check Model & Runtime performs protected-path validation and
  the existing read-only ESRGAN inspection in coordinated background work. It
  distinguishes compatible, unsupported, unchecked and runtime-unavailable states;
  Preview checks the exact model and runtime without requiring Check first.
  Model weights remain optional downloads; none are bundled in the application.

  The compact empty-model review was exercised from Dataset's inspected-image
  guided-detail entry in both themes with synthetic data. At 1220 × 850 inside
  the 1080p review, Preview is visible without scrolling; exact file controls
  remain one disclosure away. Four ordered captures per theme, including the
  expanded expert controls and return, report no geometry issues at
  `.tmp/ui-review/20260927-ai-model-density-04-dark/guided_detail/` and
  `.tmp/ui-review/20260927-ai-model-density-04-light/guided_detail/`. These do
  not establish live-model execution or novice comprehension. An earlier
  capture attempt aborted in native Qt during Dataset refresh before reaching
  the changed controls, so process-lifetime stability remains open.

- **Approved optional upscaler acquisition:** One Get Upscaler Models window is
  available beside the manual and automatic AI model controls, in Setup's AI
  Models section, the upscaler-only shared picker, and Models' Local Models ribbon.
  It explains intended tasks, tradeoffs, size, source, license and destination.
  Review is read-only; Download & Add to Models explicitly authorizes guarded
  acquisition and registry registration. Existing copies can be verified and
  registered offline. Other local ESRGAN accepts compatible Safetensors variants
  in place without copying them or inferring their license from their filename.
  Use Model remains a separate explicit selection; Setup and Models only install.
  Model installation and runtime readiness are separate states. Missing runtime
  recovery points to Setup and the supported launcher; no automatic runtime
  install, resize, or policy enablement follows model installation.
  Reuse `model_workspace` staged acquisition/no-clobber publication/recovery,
  the canonical resource registry, shared picker and job coordinator. Interrupted
  attempts retain receipts; retry can register an already published exact file.
  No second inventory, background folder scan or pickle loader is introduced.

### Optional model choices and provenance

The catalog in `core/resolution_models.py` pins full provider revisions, SHA-256,
byte sizes and terms. Task suggestions reflect source-described intended uses,
not a quality ranking or a promise that community popularity predicts results.

| Choice | Suggested starting task | Download | Terms / source |
| --- | --- | --- | --- |
| Real-ESRGAN x4plus | General images; compare texture against the original | 66,857,836 bytes | BSD-3; [Comfy-Org repack](https://huggingface.co/Comfy-Org/Real-ESRGAN_repackaged/tree/ea19b4cd14f85a5b914eee8aa7ff77bc371039a0) of Xintao Wang's model |
| Real-ESRGAN Anime6B | Anime and drawn illustrations; smaller six-block model | 17,888,780 bytes | BSD-3; [wkrettek conversion](https://huggingface.co/wkrettek/real-esrgan-models/tree/d1679e8f2d87472deb367f6f2914afe114a4ccb2) |
| Remacri | General/detail alternative; author aims for less smoothing | 33,467,822 bytes | **Noncommercial, CC-BY-NC-SA-4.0**; [FoolhardyVEVO model](https://openmodeldb.info/models/4x-Remacri), [OzzyGT conversion](https://huggingface.co/OzzyGT/4xRemacri/tree/491a1c74ca8f575e8c803fe2340a67170070ac98) |

Lanczos remains the model-free resampling choice. All AI choices can invent detail.
The user's authorized local inventory found general/anime `.pth` files and two
distinct compatible Remacri Safetensors variants in Forge's ESRGAN folder. Local
variants retain exact file identities; they are not asserted equivalent to the
catalog artifact. No user image was inspected or resized.

Community/A1111/Forge candidates [UltraSharp](https://openmodeldb.info/models/4x-UltraSharp),
[NMKD Siax](https://openmodeldb.info/models/4x-NMKD-Siax-CX), and
[AnimeSharp](https://openmodeldb.info/models/4x-AnimeSharp) were reviewed but are not
download entries: their reviewed primary artifacts are `.pth`. Safe conversion,
exact derived-artifact qualification and source terms must precede admission.
The current custom-file route accepts only supported 4x RRDB Safetensors.
An offline ZIP exporter and weight bundling are not implemented; users can
transfer a downloaded Safetensors file and verify/add it offline.

### Other implemented behavior

- **2026-09-16 Ingest access correction (`BUG-238`):** Resolution review and
  resizing accept the explicitly configured absolute Ingest folder even when
  it is outside named libraries. Unknown paths still fail with Setup guidance;
  Local Only has its own refusal and takes precedence inside Ingest. Redirected
  paths cannot widen Ingest access. Preview/execution keep content-safety and
  current-setting checks, and protected versions must remain outside Ingest.
  This improves incoming-image review through the shared core access check and
  derivative workflow while preserving original bytes, privacy and recovery.

- **2026-09-16 approved separation:** Review Resolution opens an 820 × 520
  dimension-only window. **Continue to Resize…** opens a dedicated resize window
  for the same selection, with manual options, preview/create and Saved Versions.
  Back to Dimensions (including Escape) retains the resize draft for reopening.
  Rules & Automation opens the separate policy/automation settings window.
  Redundant summaries and Show Next Step buttons are removed; each form keeps
  its own scope, effects, status and direct actions. The shared services retain
  original protection, content-safety guards, cancellation, verified-model
  automation and normal unreviewed Ingest transfer. Settings keeps explicit AI
  model selection and Load Saved Versions for qualifying a saved manual result.

- **2026-09-16 inspection feedback (`BUG-238`):** Opening the selected-image
  workspace loads dimensions automatically through the same freshness-checked
  cache as gallery filtering. Loading, completion, unavailable counts and retry
  appear in the dialog; **Refresh Dimensions** repeats the read-only check.
  Dimension-only inspection accepts blurred images in accessible named libraries
  without revealing pixels. Local Only and unregistered paths outside the
  explicitly configured Ingest folder remain blocked;
  preview/execution retain the content-safety guard. Dataset clears its completed
  scan message without erasing another operation's status, and periodic checks
  do not queue more refreshes while inspection is busy. This improves resolution
  review using the shared inspector, cache and coordinator while preserving
  original files, image visibility, resize permission and recovery boundaries.

- **Inspect Dimensions** is the read-only entry for an image selection, with
  dimension results separate from executable plans. **Resize Images** follows
  options, exact preview, then create. Its Saved Versions section and the separate
  policy/automation settings window retain drafts and existing authority. This
  `UX-01` presentation refinement preserves the `AI-02` processing/recovery
  contract and awaits one consolidated user workflow review.

- **Rules & Automation → Resolution Policy & Automatic Resizing** owns independent
  lower/upper source MP cutoffs and target MP values. Equality is within range.
  Targets retain aspect ratio with integer rounding; previews show exact dimensions.
- Ingest and Dataset combine the **Resolution** filter with existing scope and
  filters, showing counted Below/Within/Above Preferred and Dimensions Unavailable
  states. Decoding and incremental stat/cache work run through shared jobs. Policy
  saves reclassify current scope; periodic background freshness checks detect
  replaced files without decoding unchanged pixels on the UI thread.
- **Review Resolution** and shared image context actions open the same selected
  image/batch dialog. Inspection supports the full known scope; one reviewed
  mutation batch is bounded to 500 images and 40 MP per decoded source/output.
- Manual Lanczos CPU resizing previews the source/target, scale, exact adapter
  revision, format, destination, metadata/knowledge effects, space estimate and
  cancellation/recovery boundary. GPU is not used; time is honestly unbenchmarked.
  Increasing dimensions does not establish recovered detail or improved quality.
- Single-frame RGB/RGBA/L/LA PNG, JPEG and WebP sources can produce lossless PNG
  versions. Format conversion is explicit. Animated/multi-frame, palette, higher
  precision and other unsupported inputs retain inspection but refuse mutation.
- A native ESRGAN RRDBNet 4x adapter accepts explicit local Safetensors weights.
  It uses CollectiGen's managed Torch/Safetensors runtime, strict bounded tensor
  headers/key/shape validation, full model SHA-256, versioned semantics, fixed
  128-pixel tiles with 32-pixel overlap, shared GPU admission/reclamation and
  cancellation between tiles. No Forge imports, pickle/TorchScript loading,
  model-supplied code, implicit downloads or Spandrel dependency are used.
  AI input is RGB/RGBA, at most 2.5 MP because its native 4x intermediate is
  bounded to 40 MP; final dimensions are exact aspect-preserving resampling.
  AI output carries a review-required lineage marker and unreviewed status;
  inherited source facts do not establish the accuracy of invented detail.
- Each direction of automatic resizing is off by default and requires
  an explicit protected version destination. Source/policy/permission/destination
  guards run again before each publication; existing derivatives are skipped.
  Automatic AI upscale additionally requires a verified manual result and the
  exact saved model/runtime identity. Results can return through normal explicit
  Ingest copy/move review. Terminal summaries and saved-version recovery remain
  accessible; page shutdown cancels/detaches work and suppresses late dialogs.

## Derivative and recovery contract

`core/image_derivatives.py` is the shared original-preserving version store.
It captures exact source/family hashes and stale identities, policy, dimensions,
semantic settings and adapter revision in the preview fingerprint. A verified
matching completed version can be reused; forced rerun gets a distinct identity.
No operation replaces an original. Protected versions must remain separate from
active collection/storage roots. Original-replacement/backup-manager operations
remain with `EDIT-01`.

One private staging directory contains an exact protected source family, resized
PNG, linked TXT/Image Knowledge and a receipt. Every write receives read-back
verification; output pixels, dimensions, mode, alpha, ICC and textual generator
metadata are checked. Source/family identity and permission are rechecked before
no-overwrite publication of the whole directory. A failed/cancelled item cannot
publish a partial family, and prior completed items remain durable. Restart
recovery verifies complete manifest membership, source identities and output
bytes; missing/damaged/unexpected data remains unavailable for review.

Orientation is applied to actual pixels; EXIF dimension tags are refreshed.
Exact source evidence remains in the protected original. Generator text and
unknown Image Knowledge fields survive. The derivative sidecar retains confirmed
facts, adds portable parent SHA-256/ordered recipe lineage, and invalidates old
file/projection/standard-metadata checks. External XMP remains exact source
evidence in the protected family rather than claiming old pixel regions describe
the new version. Result image/TXT/JSON are the normal transferable family, with
fingerprint-based filenames so a selected batch has distinct Ingest destinations.

Undo hides a verified retained version reversibly; Restore republishes it after
verification. An already imported copy uses normal Ingest Undo. No automatic
retention or deletion of completed versions occurs. Load Saved Versions provides
bounded restart access; recovery reports problems rather than overwriting them.

The selected-image Dataset → Resize handoff now leads from a verified faithful
version to a copy-only Ingest review without requiring Ingest to have opened
earlier. Cancelling the review retains a visible exact-selection retry; the
actual copy still uses a fresh guarded preview, and the original protected
version remains in Saved Versions. Newly created derivatives carrying source
annotations enter Ingest unreviewed while retaining confirmed facts and exact
lineage; a new recipe fingerprint prevents reuse of an older reviewed result
for the same source and target. This does not rewrite historical derivatives.
The latest imported family has a contextual Review Added Images action even
when the current preparation-stage filter hides it. Its state-readiness scan
participates in deferred shutdown and completes before the page is destroyed.
Synthetic focused checks and the ordered dark 1080p journey captures are in
`.tmp/ui-review/20260926-faithful-resize-ingest-05/`; no live import, model
quality or human-comprehension conclusion follows. The later protected-result
return guard pins the Saved Versions receipt and exact transferable family
through Ingest preview, cancellation and retry. A fresh preview refuses
changed receipt or members; mutation after preview is refused before copy
Apply. Historical versions whose sidecar says reviewed stay available for
Saved Versions recovery and Undo/Restore, but Add Results Through Ingest names
the need for a new resized version from the original. The blocked Ingest review
shows an error and recovery action, not an empty file/action table. Synthetic
changed-retry and success routes are captured under
`.tmp/ui-review/20260926-faithful-changed-02/` and
`.tmp/ui-review/20260926-faithful-receipt-01/`; no live-library or model-quality
qualification follows.

## Forge reference and AI qualification

User-approved source-only inspection covered Forge's `upscaler.py`,
`postprocessing_upscale.py` and `esrgan_model.py`: reference behaviors include
separate resampling/model adapters, target rounding, repeated model passes,
optional crop, process-local caching and fallback model downloads. CollectiGen
does not depend on that private installation and does not inherit its downloads,
crop defaults or cache/completion semantics. The user separately approved a
bounded inventory of existing upscaler model names/configuration on 2026-09-15.
The user then authorized hash/loading of `remacri_original.safetensors` and two
small synthetic GPU tests. Both passed, using the native adapter and existing
managed dependencies, with no downloads. Exact model SHA-256:
`ac3e6cc5b5740c308e7f1f484da7030ae5bd0c1d33433cffcefc42e03704a036`.
The inspected model is F32 RRDBNet, 64 features, 23 blocks, growth 32,
16,697,987 parameters, old sequential key format. No private images/prompts
were inspected. Other `.pth` models remain unsupported by this deliberately
Safetensors-only adapter. Lanczos is never presented as an AI model.

The development `.venv` uses CPython 3.14.5 and cannot load the installed
CPython-3.13 Torch binary. This was diagnosed without replacing packages.
The documented application launcher runtime, CPython 3.13.15, successfully
imports Torch 2.7.0+cu128, Safetensors 0.8.0 and NumPy 2.2.5 with CUDA available.
The qualification driver uses that existing launcher runtime through a bounded
subprocess; ordinary project checks continue using the repository interpreter.

## Verification ledger

### Ingest access correction — 2026-09-16

- Owned changes: the access helper in `core/resolution_workflow.py`, shared
  guard integration in `qt_app/resolution_dialog.py`, synthetic regressions in
  `tests/test_resolution_workflow_ui.py`, the `--ingest-access` visual mode and
  affected changelog/roadmap/UI/bug/workflow documents. Existing purpose-specific
  dialog changes were already dirty and are preserved; checks exercise that
  integrated working tree without claiming ownership of those earlier edits.
- Planner preview recognized all four executable paths and selected 138 modules.
  Its generic `core/*.py` rule also flags a full checkpoint. Bounded dependency
  review limits this additive helper to the resolution guard; shared startup,
  model execution, persistence formats and derivative implementation did not
  change. The five focused modules below cover affected access, policy, dialog,
  automation and original-preserving publication. This is not full-suite or
  release qualification; no scale or GPU check was warranted by this change.
- **70 focused checks passed in 2.93 seconds** in the final five-module run:
  `test_resolution_workflow_ui`, `test_resolution_dialog`,
  `test_resolution_automation`, `test_resolution_policy` and
  `test_image_derivatives`. The initial five-module run had 69 passes and
  one failure because an older mock registry omitted `profiles`, now consulted
  before the blur guard. The corrected synthetic registry and explicit protected
  destination passed all 14 workflow UI tests in 1.55 seconds. Final self-review
  added unavailable-storage handling to preview; all five modules were then
  rerun against the integrated working tree. Tests used the project interpreter with
  plugin autoload disabled and Qt offscreen. Its runtime needed sandbox escalation
  because it could not start inside the sandbox; no dependency was changed.
- New coverage includes unregistered configured Ingest inspection, blurred-image
  preview refusal, exact 40 x 20 to 80 x 40 preview/create, unchanged originals,
  normal Ingest-result forwarding, changed Ingest permission before execution,
  blank/relative settings, sibling-prefix and parent-traversal refusal, Local Only
  precedence, protected-output overlap, unavailable-storage feedback and simulated
  Windows reparse rejection.
- `tools/resolution_visual.py --inspection-only --ingest-access --output
  .tmp/ui-review/ingest-resolution-access-20260916-final` passed five captures with no
  geometry issues: loading, completed Ingest dimensions, unknown path, Local Only
  refusal and light-theme completion. All five images were inspected for readable
  copy and visible controls. The retained `report.json` records source/runtime
  provenance. Error transitions use the production core guard with synthetic
  roots; loading is staged. No user library, image or setting was inspected.
- Documentation audit passed for all five owned documents; bug status validation
  and `git diff --check` passed. The existing dialog work continued changing in
  the shared checkout during this task; final checks cover its integrated state
  at execution time and no other owner's changes were staged or committed.
- **Scoped commit validation:** The access-only candidate was reconstructed on
  `721bb294`, excluding the unrelated window separation and model-selection work.
  The same five focused modules passed **69 tests in 2.87 seconds** against the
  candidate modules and baseline tests via an explicit import projection. Exact
  source/test hashes are retained in `.tmp/ingest-access-commit/verification.json`.
  Its visual runner passed five inspected captures at
  `.tmp/ui-review/ingest-resolution-scoped-commit-20260916`; the supplemental
  `scoped-source-manifest.json` records the candidate module/runner hashes because
  the generic report otherwise fingerprints the shared working tree. The scoped
  test supports both existing and separately edited dialog layouts. No version
  bump is required for this local task commit; the Unreleased entry is retained.
- **Best steps for testing:** Restart the development app, select one ordinary
  incoming image and open Review Resolution. Expect dimensions immediately, then
  Continue to Resize should allow a manual preview with a protected destination
  outside Ingest. Blurred images still require the existing content-safety review
  before resize preview. Live acceptance remains open. The user authorized a
  scoped local commit for this correction; no package or publication is included.

### Purpose-specific windows — 2026-09-16

- **Latest method/model feedback:** The final focused six-module run passed
  **45 tests in 2.83 seconds**, including the three-choice execution guard,
  preserved model choice, nearby picker/manage controls and explicit read-only
  runtime checks (compatible, unavailable, unsupported and protected-path cases).
  This current-checkout result also includes concurrently authored Ingest access
  regression cases; their core guard and documentation changes are preserved,
  not claimed as this task's authorship. Shared files therefore have mixed owners.
  Latest layout evidence is `.tmp/ui-review/resolution-model-choices-20260916/report.json`:
  twelve passing views, including all three choices, empty AI model selection,
  generative-unavailable state and automation's local model controls. The new
  model/method views were visually inspected. Earlier unchanged inspection
  loading/retry/light evidence remains applicable. No real model was downloaded,
  bundled, installed or run; check-state tests use synthetic model/runtime replies.
  For the UI review, choose AI Upscale and confirm its picker, Add / Find Models
  and Check Model & Runtime actions are visibly associated with the field.

- Owned boundary: `qt_app/resolution_dialog.py`, its two focused test modules,
  `tools/resolution_visual.py` and the affected roadmap/UI/changelog documents.
  The starting checkout was clean. This is the approved `AI-02` presentation
  refinement, using the existing dimension, derivative, settings and job services.
- Planner preview selected 135 modules through broad resolution, shell and
  tooling mappings, with no unknown paths or full-checkpoint requirement.
  Direct review bounded checks to the changed dialog, its model/folder consumers,
  dialog command routing and automatic-resize handoff. No shared shell, processing,
  settings persistence, migration or scale implementation changed.
- **35 tests passed in 2.55 seconds:** `tests/test_resolution_dialog.py`,
  `tests/test_resolution_workflow_ui.py`, `tests/test_folder_locations_ui.py`,
  `tests/test_model_selection_consumers.py`, `tests/test_resolution_automation.py`
  and `tests/test_dialog_commands.py`, using the repository interpreter and
  synthetic profiles. Coverage includes direct navigation, selection/guard and
  Ingest forwarding, retained drafts, busy gates, Escape/close behavior, local
  command scope, preview/create/recovery and the verified AI automation model.
  A new Escape regression exposed recursive close handling; the corrected
  lifecycle passed before this final run.
- Final visual evidence: `.tmp/ui-review/resolution-separated-inspection-20260916-reviewed/report.json`
  (four loading/result/retry/light captures) and
  `.tmp/ui-review/resolution-separated-workflows-20260916-reviewed/report.json`
  (ten settings/resize/preview/result captures). Both reports pass with zero
  geometry issues and retain source/runtime/runner provenance. Visual review
  confirmed readable controls; create/recover stay below the scrollable options
  and preview, and the runner checks that Create is fully visible. These are
  supported-1080p synthetic layouts, not live-library or output-quality acceptance.
- **Best steps for testing:** Restart the development app and open Review
  Resolution for a small selection. Expect only dimensions and refresh; Continue
  to Resize opens a separate window. Change a manual target, use Back to Dimensions,
  and Continue again: the target and selection should remain. Check that Rules &
  Automation opens only Policy/Automatic Resizing, while Saved Versions belongs
  with resize. No image creation or automatic permission change is needed to
  judge this layout. Broader `AI-02` workflow/quality acceptance remains open;
  no local commit, package or publication is included in this follow-up.

### BUG-238 inspection feedback — 2026-09-16

- **58 focused tests passed:** the initial six-module run passed 57 checks in
  18.86 seconds (`test_resolution_workflow_ui`, `test_resolution_dialog`,
  `test_resolution_filter`, `test_resolution_policy`, `test_resolution_automation`,
  `test_gallery_filters`). After adding cancellation, unregistered-library and
  next-step assertions, the only changed module, `test_resolution_workflow_ui`,
  passed all seven checks in 1.13 seconds; the other 51 remain valid.
  Commands used the project interpreter with `-m pytest -q`, plugin autoload
  disabled and Qt offscreen. An earlier command named a nonexistent test module
  and collected no tests; the corrected inventory above completed successfully.
- Coverage includes automatic loading through the public workspace opener,
  reuse of filter-populated cache without decoding, changed-source refresh,
  access failure and retry, cancellation without partial result publication,
  blurred-image dimension reporting while resize remains blocked, Local Only
  and unregistered rejection, busy recheck coalescing, and Dataset completion
  clearing without overwriting other activity. No live library was read.
- The planner recognized every owned executable path but selected 238 modules
  through broad Dataset/tooling mappings, with no full-checkpoint requirement.
  The bounded source change does not modify Dataset projection, shared shell,
  resize execution or cache implementation. The six modules above are focused
  affected-boundary evidence, not full-suite or release qualification.
- `tools/resolution_visual.py --inspection-only --output
  .tmp/ui-review/bug-238-inspection-20260916` passed four supported-1080p captures:
  loading, completed dimensions, failed/retry and light-theme completion. All
  images were visually inspected with no clipping, overlap or hidden actions.
  The report retains source/runtime identity. Busy/error captures stage synthetic
  UI state; worker transitions are verified by the behavior tests above.
- **Remaining user check:** Restart the development app, select the below-cutoff
  images, and open Review Resolution. Expect dimensions without another click,
  a completed summary and Refresh Dimensions. Refresh should return to a completed
  state; the Dataset footer should clear its dimension-scan text after the next
  freshness check. Blurred images stay blurred. No resize is required for this pass.
  The user authorized the local resolution-inspection commit on 2026-09-16;
  the user workflow check and broader `AI-02` quality review remain open.

### Optional upscaler acquisition verification — 2026-09-16

- Change/check map: `core/resolution_models.py` owns pinned catalog and explicit
  download/register or offline verify/register; `qt_app/resolution_models_dialog.py`
  owns one acquisition/selection UI. Direct consumers are resolution manual and
  automatic settings, DependencyDialog, ModelSelectorDialog and ModelWorkspaceDialog.
  Checks cover consent, exact download identity, offline reuse, custom local
  variants, stale registry, protected roots, cancellation, runtime-unavailable
  state, selection preservation/application, busy gating and the shared service's
  no-clobber/recovery behavior. Public-source manifest includes the new code,
  tests and visual runner. Existing derivative/automation execution is unchanged.
- Planner preview `.tmp/upscaler-test-plan.json` selected 112 modules and a full
  checkpoint through coarse Setup/shell mappings. Bounded dependency review
  selected the nine acquisition/resolution/model/command modules instead; no
  shared shell, training guidance engine or setup installer was changed. Final
  `.tmp/upscaler-tests-final.xml`: **103 passed, 5 deselected**. Three relevant
  Setup layout/navigation cases also pass in `.tmp/upscaler-setup-tests.xml`.
  Final declaration-preservation and error-presentation refinements pass the
  24 affected checks in `.tmp/upscaler-final-selection-tests.xml`; other evidence
  is retained for unchanged boundaries. These final refinements do not change
  the captured layout.
  The five excluded training-goal stale-configuration cases fail in unchanged
  TrainingCandidateGoalDialog behavior. An earlier broad Setup module run ended
  with a Qt access violation during fixture teardown; this is not full-suite
  evidence. Old route assertions were updated for the new catalog.
- All three pinned public downloads passed shared staged acquisition, byte-count,
  SHA-256 and native-header checks. The launcher runtime executed each on an
  8×6 synthetic RGBA source, producing 32×24 with preserved alpha. Evidence is in
  `.tmp/upscaler-qualification-20260916/inference.json` and
  `additional-inference.json`. The project Python's optional-runtime import failed
  with WinError 126; using the supported portable launcher runtime passed without
  installing anything. The UI retains an actionable unavailable state for that case.
- Synthetic visual reports: `.tmp/ui-review/upscaler-acquisition-20260916-final2/report.json`
  covers 14 catalog, readiness/error, local-file, Setup, picker and Models states;
  `.tmp/ui-review/resolution-upscaler-entry-20260916-final/report.json` covers 12
  resolution/automation states. Captures were inspected for readable guidance,
  fixed actions, clipping and consistent entry points. No real library image was
  opened, modified or used for qualification; model directories were inspected
  only under the user's explicit later authorization.
- **Best steps for testing:** Restart through `Start_CollectiGen.bat`. Open Get
  Upscaler Models from Setup, compare the three task descriptions and Remacri's
  license, then use an existing local Safetensors via Other local ESRGAN or
  download one reviewed catalog model to a chosen folder. In Resize → AI Upscale,
  Choose Model should list it without another download. Verify model/runtime and
  preview a disposable image; judge detail, edges and texture yourself. Closing
  the catalog after installation must refresh the picker without changing the
  previously applied choice. Automatic resizing must remain off unless separately
  enabled. Subjective quality, user workflow acceptance and packaged release
  qualification remain open; no local milestone commit or publication is inferred.

### Earlier C10 checkpoint

Final evidence and retained earlier checks:

- Resolution policy/inspection: 29 focused checks passed (0.80 seconds), including
  enabled/disabled thresholds, invalid settings, orientation, stale cache,
  unreadable and multi-frame sources, cancellation and 10,000-record no-decode
  filtering/reclassification. Later integration checks retain their own evidence.
- Derivative and dialog checks include stale family before/after
  transform, exact original/sidecar/raw-text preservation, alpha, oriented JPEG,
  full destination, collision, restart, Undo/Restore, chaining refusal, batch
  partial failure, complete protected manifest, unknown-file refusal, stale
  settings and actual two-result normal Ingest transfer with retained lineage.
- Final integrated checkpoint: **127 passed in 8.67 seconds**. Command:
  `.venv/Scripts/python.exe -m pytest tests/test_image_derivatives.py tests/test_resolution_dialog.py tests/test_resolution_filter.py tests/test_resolution_policy.py tests/test_resolution_ai.py tests/test_resolution_automation.py tests/test_ingest_import.py tests/test_background_jobs.py tests/test_ingest_selection_responsiveness.py tests/test_dataset_batch_responsiveness.py tests/test_ingest_gallery_projection.py tests/test_dataset_workflow_cache_scopes.py tests/test_settings_navigation.py tests/test_test_suites.py -q`.
  The seven AI-specific checks include a tiny synthetic network executed under
  the launcher runtime. Five automatic-work tests verify disabled/revoked
  permission, exact AI model forwarding, changed model refusal and shutdown.
- The existing planner's broad page mappings selected over 200 modules. Direct
  dependency review limited this checkpoint to resolution, source-family
  transfer, shared jobs, gallery scope, settings navigation and planner consumers;
  no training, generation execution, or knowledge-rule engines were modified.
- Five final dark-theme supported-1080p dialog states pass in
  `logs/c10-resolution-20260915-final/report.json`; the first capture caught a title-case
  button-label issue, corrected before the passing run. Reports retain runner,
  source/environment fingerprint and application-version provenance. The final
  seven-page 1080p smoke pass also passed with zero layout issues in
  `logs/c10-shell-20260915-final/report.json` (19.09 s startup and 16.12 s capture).
- Actual 10,000-file synthetic scale qualification passed in
  `logs/c10-scale-20260915-b/report.json`: initial scan 10,000 decodes / 39.37 s;
  unchanged pass zero decodes / 3.02 s; one replaced file one decode / 3.02 s;
  filtering 10,000 records zero decodes / 0.059 s. These tiny PNG fixtures prove
  incremental/cache/filter behavior, not full-size photographic decode throughput.
  The initial fixture construction hit NTFS's per-file hardlink limit before
  measurement; the successful run uses independent tiny PNG files.
- Approved Remacri GPU qualification passed in
  `logs/c10-ai-remacri-20260915-a/report.json`: 64×48 → 128×96 (7.69 s) and
  145×81 → 290×162 (1.09 s), including multi-tile inference, preserved alpha/raw
  text/source bytes, verified output, restart, reuse and Undo/Restore. The later
  filename-only integration correction is covered by final derivative and
  two-result Ingest tests; it does not invalidate the unchanged AI inference
  evidence. These timings are small synthetic observations, not a general ETA.

The C10 implementation is ready for one consolidated user workflow review.
`AI-02` stays unchecked until that review passes. No release/package,
live-user-file mutation, subjective output-quality or private-data proof is claimed.

## Best steps for testing

1. Start through `Start_CollectiGen.bat`. In Rules & Automation, open Resolution
   Policy, try independent lower/upper cutoffs, then verify Ingest/Dataset state
   counts and the Resolution filter combined with another existing filter.
2. Select a small disposable image set, choose Review Resolution, inspect exact
   dimensions, and preview/create a Lanczos version. Verify original protection,
   cancellation, Load Saved Versions after restart, Undo/Restore and normal
   Add Results Through Ingest with retained captions/knowledge.
3. Choose native AI upscale and the qualified local Remacri Safetensors model.
   Use an RGB/RGBA source below 2.5 MP, compare the output visually for invented
   detail, seams and alpha edges, and confirm it returns unreviewed through Ingest.
4. Only if desired, enable one automatic direction with a separate version folder.
   Verify the other stays off, changing/disabling permission stops queued work,
   unchanged results reuse safely and an existing derivative never chains itself.
   Disable the switches after the test unless you want this behavior retained.

`EDIT-01`/C11 is the next related implementation after this derivative boundary
passes review. Its broader edit/backup/version-manager criteria remain unchecked;
recommend Sol / high for bounded components and Astra / high for cross-workflow
recovery coordination under the execution policy. Do not start it before the
applicable C9/C10 boundary review is stable.
