# Generation adapter audit

CollectiGen stores exact raw generation metadata beside a parsed, generator-neutral `GenerationRecord` inside the authoritative Image Knowledge schema-v3 sidecar. The raw value is the regeneration reference of record. Parsing, indexing, display, and translation are derived conveniences and never replace or normalize it.

Roadmap status and priority are tracked under `GEN-01` through `GEN-08` in [ROADMAP.md](ROADMAP.md). This document defines the implemented `GEN-01` through `GEN-04` contract and the C8/C9 implementation and qualification checkpoint below; it is not a separate backlog.

## Accepted existing-tool onboarding investigation — 2026-09-18

Investigate a **Bring your existing setup** journey for users with ComfyUI,
Forge/A1111-compatible tools, SwarmUI, SD.Next or multiple installations. This
is a later investigation under `UI-06`, reusing `GEN-05`/`GEN-06` adapter and
`MOD-01` identity boundaries; it is not a claim of full current integration or
authority to inspect the user's installations, presets or workflows now.

Produce a version-qualified capability matrix and one practical path per setup:
what can be discovered after consent, reused in place, imported with review,
translated with explicit losses, submitted through an existing adapter, managed
through an optional companion, or kept as an external/manual step. Cover model
and companion paths, metadata, favorites, presets, authored workflows/graphs,
extensions/custom nodes, relevant preferences and shared storage. Classify
resource reuse, semantic translation and executable support separately. A model
being present in several tools is not several model identities; a custom-node
graph is not executable merely because its JSON imports successfully.

Preserve raw source workflows and unknown fields, existing installations and user
corrections. Show conflicts, exact proposed changes, requirements and recovery
before adoption; let users choose management scope per tool. Multiple backends
share the canonical inventory, resource coordination and output-to-Ingest flow.
Do not force migration to SwarmUI or install another backend when an existing
qualified adapter can fulfill the user's goal. Explain unavailable capabilities
and optional companion/setup paths honestly, without promising universal parity.

The investigation deliverable is a dependency-ordered implementation proposal,
synthetic representative setup cases and one consolidated product review before
new unqualified adapters or broader management scopes are implemented. Continue
currently admitted Models and generation work first. Live installation access,
downloads, external writes and user-data imports retain their ordinary explicit
authority boundaries.

## Implemented neutral contract

`GenerationRecord` retains its compatibility flat fields for existing readers and now contains forward-compatible typed nested values:

| Type | Contract |
| --- | --- |
| `GenerationResource` | Role, display name, hashes, source/version IDs, base-model compatibility, named weights, trigger words, provenance, extension extras, and unknown future fields. Roles cover checkpoints, UNets, text encoders, VAEs, LoRAs, embeddings, ControlNet models, upscalers, and extension-defined resources. |
| `GenerationStage` | Ordered first pass, hires, refiner, control, and post-processing data: prompts, multiple seeds, batch index/size, dimensions, sampling settings, resource links, durable inputs, extras, and unknown future fields. |
| `GenerationInput` | Init-image, mask, control-image, or future input kind with a durable reference, source node, strength, extras, and unknown future fields. |
| `GenerationSettingResult` | Source path, neutral path, retained value, explanation, and one of `supported`, `translated`, `approximated`, `untranslated`, or `unsupported`. |
| `GenerationTranslation` | A target-neutral request preview and complete loss report. Its `lossy` flag is true whenever approximation, untranslated data, or unsupported data remains. It does not submit a job or claim that target resources are installed. |

All nested serializers merge unknown future fields back before canonical known fields. Existing Image Knowledge schema-v3 records remain valid, and no second per-image schema or writer was introduced.

## Sanitized contract fixtures

Metadata-only fixtures live under `tests/fixtures/generation/`. Every name, ID, hash, prompt, and `asset://` reference is fabricated. The directory contains no images, private prompts, account identifiers, or machine-local paths.

| Fixture | Coverage |
| --- | --- |
| `forge_a1111.txt` | Forge/A1111 infotext, software/version identity, checkpoint/VAE/LoRA/embedding hashes, source/version IDs, compatibility, multiple seeds, hires, refiner, ControlNet input, ADetailer, and upscaler. |
| `sdnext.txt` | SD.Next identity, Flux/diffusers pipeline extras, detailer configuration, typed resources, and durable init-image/mask references. |
| `swarmui.json` | `sui_image_params`, checkpoint/VAE/LoRA/embedding/ControlNet metadata, batch coordinates, refiner, preset, backend/workflow identity, post-processing, and an unknown nested extension. |
| `comfyui_api.json` | API prompt graph traversal across checkpoint, UNet, dual text encoders, VAE, LoRA, ControlNet, latent upscale, two samplers/refiner, upscaler, output, durable image input, and an unknown extension node. |
| `comfyui_workflow.json` | Saved-workflow node/widget parsing with explicit approximation reports and unknown-node retention. |

Fixture tests load the exact source text or object into `raw`, parse a separate view, serialize through Image Knowledge, and verify that exact value and nested unknown fields survive.

## Adapter behavior

| Source | Neutral mapping | Loss behavior |
| --- | --- | --- |
| Automatic1111 / Forge | Parses infotext prompts, negative prompts, software/version identity, steps, sampler/scheduler, CFG, dimensions, seeds/subseeds, model/VAE/LoRA/embedding resources, hires/refiner, ControlNet, detailer, and unknown settings. | Known aliases and extension structures report their neutral targets. Unmapped extension values remain in `extras` and exact `raw`. |
| SD.Next | Detects the shared infotext family without assuming its extended settings use A1111 semantics; maps common resources/sampling, init/mask references, and recognized detailer stages. | Pipeline, backend, and future fields without a proven neutral meaning remain untranslated rather than guessed. |
| SwarmUI | Maps common `sui_image_params`, typed resources and hashes, LoRA weights, triggers, batch coordinates, ControlNet inputs, refiner, upscaler, preset, and backend/workflow identity. | Unknown nested extension keys remain path-addressed in `extras` and are reported untranslated. |
| ComfyUI | Traverses API prompt graphs and saved workflows for loaders, text encoders, samplers, latent size, multiple passes, LoRA/model patches, ControlNet, upscale/output stages, and durable image references while retaining node IDs. | Direct API inputs are translated. Saved-workflow widget positions and inferred stage roles are explicitly approximated. Unknown node class/type plus inputs remain intact and untranslated. |

Target assessment currently covers Forge/A1111, SD.Next, SwarmUI, and ComfyUI. Basic neutral scalar settings are supported; typed resources, stages, and durable inputs are translated when the target has a declared capability; extension parity and cross-engine post-processing can be approximated; unknown extras remain untranslated; and missing target capabilities are unsupported. A caller can therefore preview loss before any future “generate again” action.

## Authority and downstream boundary

- `annotation.py` owns serialization inside Image Knowledge schema v3.
- `generation_metadata.py` owns generator parsing and target loss assessment.
- `metadata_sync.py` reads exact embedded values and passes them unchanged to the parser.
- Qt displays parsed settings and exact raw values separately; it does not define another schema.
- Translating a record does not download resources, resolve network IDs, rewrite metadata, or submit a generation job.

Civitai remains optional external evidence through the bounded explicit lookup in `SRC-01`. Local resource identifiers and hashes can be retained without it; no embedded marketplace, broad search, or acquisition workflow is required. Regeneration-readiness inspection, generator connections, and outcome learning remain governed by downstream `GEN-05` through `GEN-08` roadmap tasks. `GEN-06` begins user-facing execution with explicit local Stable Diffusion-family connections through the existing Forge/A1111, SD.Next, SwarmUI, and ComfyUI adapter boundary. The neutral request and complete loss report remain available for manual export when no live connection is configured, healthy, or compatible; adding execution does not weaken explicit submission, offline-pack, model/resource identity, content-safety, output-verification, or Image Knowledge lineage requirements.

## Planned closed-loop execution boundary

### Generate integration extension — 2026-09-17

The primary Generate workspace adds source-conditioned SD1/SDXL first-pass
requests to the existing local Swarm adapter. Probe must advertise `initimage`
and `initimagecreativity`; painted editing also requires `maskimage`. A reviewed
variation carries one full-SHA source, explicit strength and dimensions. The
provider freezes bounded PNG/JPEG bytes; source identity, adapter and binding
are reconstructed before transport. Unsupported families, extra resources,
stages and unknown execution fields still fail closed.

Painted masks are full-resolution, versioned, source-bound grayscale PNGs.
Black means protected. Inward feather and output compositing preserve protected
decoded source pixels. Raw generator output remains separately hashed and
retained; sidecar lineage records both identities and the compositing operation.
Generative upscale is source-conditioned generation at explicit larger
dimensions, distinct from the existing dedicated upscaler/resize pipeline.
Result preview and Ingest reverify receipt and files. Source changes, missing
mask parameters, invalid dimensions and unresolved output state block reuse.

These paths have synthetic transport, persistence, recovery and UI evidence in
[the implementation ledger](GENERATE_SECTION_IMPLEMENTATION.md). They have not
received new live model qualification. No video, LoRA/VAE override or broader
family runtime support is implied by the shared resource browser.

### C8/C9 implementation checkpoint (2026-09-14)

Work is active on `GEN-05`, `GEN-08`, `GEN-06` and `GEN-07`. Product fit:
connect preserved generation evidence to deliberate planning and verified
results, reusing the neutral records, model registry, shared job coordinator
and normal Ingest while keeping reviewed image facts and recovery authoritative.
The change-to-check map covers new generation planning, local adapter execution,
outcome storage and the shared generation dialog, plus their explicit entry
points. Checks cover immutable source/loss, exact resource readiness, deterministic
reload, submission identity, cancellation/restart, verified output provenance,
outcome scope and affected 1080p states. Existing metadata and registry checks
cover direct consumers. No release/package or full-application gate is implied.
The user authorized one small local generation check with synthetic content and
an existing compatible model; no model download or private-image inspection is
authorized. This checkpoint does not yet establish completion or live support.

The working-tree implementation adds `generation_planning.py`,
`generation_execution.py`, `generation_transport.py`, one shared Qt dialog and
workflow entry points. Plans preserve raw/future/multi-stage values, expose three
intents and exact revisions, separate selected fragments from their deliberate
application, and group outfit associations independently from a chosen wearer.
Plan writes use process locking, stale file tokens, before/after recovery and
read-back; unknown future schema versions remain exportable but not editable.

The first adapter targets SwarmUI's official installed revision
`529b3b33a5d19f659fc2eb14947180d713c6b77f` (runtime `0.9.8.3.GIT-529b3b33`).
It probes session/version/server, parameter schema and a running local managed
Comfy backend, binds a selected safe tensor checkpoint using both full-file
SHA-256 and the separately computed cached Swarm tensor hash, and reconstructs
the entire request again immediately before submission. It never calls the
model-hash mutation endpoint, acquires a model, starts a generator from the UI,
uses a remote backend, or falls back to bundled inference. The WebSocket client
uses numeric loopback, no proxy/redirect/authentication, bounded frames and
messages, masked client frames, fragmented text and ping/close handling. It
requests one transient PNG without saving to generator history. Exact returned
Metadata, source request identity, dimensions and model tensor evidence must
match before the existing Image Knowledge writer initializes an unreviewed
result with lineage and no prompt-derived confirmed facts.

Each submission has a dedicated session, persistent claim and durable receipt.
Swarm interruption is limited to that session with `other_sessions=false`.
Unknown outcomes never resubmit automatically; recovery verifies retained events
only after a completed stream, or reconciles/stops the original session before
another explicit request. Proven pre-submission failures release only their own
claim. Exact verified image families use the existing Ingest copy/move preview
and transaction. Outcome review verifies the ingested bytes, request fingerprint,
raw Metadata digest and adapter/resource lineage. Re-review replaces the active
observation while retaining its history; one output cannot inflate sample size.
`MOD-02` supplies dated family context, not generation recipes or a claim of
checkpoint quality. Observed outcomes remain goal/model/adapter/version scoped.

| Capability decision | Export | External connection | Selective incorporation |
| --- | --- | --- | --- |
| SwarmUI, MIT, revision above | Preserved neutral request/loss | First bounded local SD1/SDXL image adapter; dependencies/models/GPU remain user-owned; explicit session recovery | No source/library incorporation; backend/model licenses remain independent |
| ComfyUI, GPL-3.0, inspected bundled version 0.3.59 without Git attestation | Exact graphs and unknown nodes retained | Future graph-faithful adapter; requires its own exact revision, capability/input/output and cancellation qualification | Not accepted; avoids extra dependency/update and distribution ownership |
| Forge/A1111 | Existing loss-aware neutral translation | Export/compatibility target; global state/interrupt and extension semantics need separate qualification | Not accepted; API-compatible names do not prove identical execution |
| SD.Next | Existing loss-aware neutral translation | Export/compatibility target; installed Swagger/version and pipeline semantics need separate qualification | Not accepted; maintenance and dependency isolation remain with the external tool |

Offline operation requires the selected server/backend/models to be installed;
catalog entries do not establish that. No tool upgrade, dependency acquisition,
model download or remote prompt transmission is included in this checkpoint.
The bounded adapter rejects prompt directives, external VAEs, LoRAs, embeddings,
unknown resources/settings, incompatible families, graph/input stages, ambiguous
or stale hashes, and non-lossless execution. Neutral export retains them.

**Live evidence and open review.** One authorized synthetic 512×512, eight-step
image returned from the identified local SwarmUI/Comfy backend, with matching
request identity, dimensions and tensor hash. The client treated Swarm's empty
final discard list as a discarded result and retained the job as outcome unknown.
That protocol check is corrected. The returned model name also omits the
`.safetensors` extension; verification now accepts that documented serialization
only with matching exact `sui_models` name and tensor hash. The returned synthetic
image and raw event remain in the isolated test directory. The user separately
authorized one retry. The original session was reconciled as stopped; its receipt
remains outcome unknown and its output was not promoted. The retry passed on
SwarmUI `0.9.8.3.GIT-529b3b33`: one 512×512, eight-step, fixed-seed SDXL image,
exact full-file/tensor checkpoint binding, completed WebSocket stream, raw
Metadata and request identity read-back, normal Ingest copy of the image/sidecar
family, and an isolated synthetic outcome/guidance round trip. No confirmed
prompt facts were created. The synthetic review is integration evidence, not a
user judgment of model quality. No automatic retry or downloads occurred.

Local evidence: `.tmp/c8-c9-live/qualification-report.json`, verified job
`gen-fe8e4e68f2674b0da044ce98ec3ccfa2`. The live server was started with loopback
binding and `--no_persist true`; generated test data and outcome records stay in
that disposable test tree. This qualifies the bounded SDXL path, not every
SD1/SDXL checkpoint, subjective quality, graphs, extra resources or video.

**Verification ledger.** The final six-module focused selection had 115 passes
and one public-export scan failure caused by a synthetic credential URL looking
like an email. The fixture now uses a localhost credential URL; the affected
public-export and execution modules passed all 43 tests. Together these results
cover all 116 selected checks, including 31 planning, 20 execution, 14 dialog and
three source-controller checks. Earlier unaffected direct-consumer evidence is
retained: 127 passes covering shared jobs, Ingest, model registry/workspace,
Setup navigation and test tooling, plus 175 core generation/Image Knowledge
checks. Overlapping checks are not added into a unique grand total. Four earlier
export failures from the not-yet-created visual runner were resolved by adding
the runner and the final passing public-export module.

The planner's generic page rules conservatively selected 244 modules; review
narrowed this to the changed generation boundaries and their direct consumers.
No release, migration or broad runtime change triggers a full-suite/package gate.
Seven-page shell smoke passed with zero issues, and five focused generation
views passed at a 1000×760 dialog size within supported 1080p. Font registration
and shared styling are explicit in `tools/generation_visual.py`; request and
verified-history captures were visually reviewed. Reports:
`.tmp/c8-c9-shell-smoke/report.json` and
`.tmp/c8-c9-visual-final-r2/report.json`. Documentation links and whitespace checks
pass. All evidence is for this implementation checkpoint, not a new release.

**Dataset navigation refinement (2026-09-14).** The accepted follow-up adds
parallel **Prepare for training** and **Generate images** tabs while preserving
the gallery, search and selection. Caption diagnostics open contextually as
**Review Caption Rules** from training preparation. Training shows Selected
Images versus Matching Results, delegates its frozen scope to the existing
planner, and resumes existing saved drafts. Generation explicitly distinguishes
selected references from a blank goal, holds pending/oversize scopes, and states
that image selection does not provide pixel conditioning. Verified training
output exposes **Generate with this model**; registry metadata loads through the
shared job coordinator and the plan retains the exact typed resource and lineage.
A LoRA remains unsupported by the bounded live adapter and available for export.

Change-to-check map: Dataset navigation/scope/return behavior, generation dialog
title, registered-resource handoff, and the training result action. The planner's
generic page mapping was reviewed in `.tmp/c8-c9-navigation-test-plan.json`;
direct caption/candidate/search and generation dialog checks first passed 101
tests. The final affected caption/navigation, automation ownership, training
controller, generation controller and generation dialog selection passed 101
tests in 15.83 seconds. Eleven Dataset responsive visual views passed with zero
issues in `.tmp/c8-c9-dataset-goals-visual-r2/report.json`; the initial capture's
only gate failure was the old eight-view inventory, updated to include the three
new goal/scope views. Final generation/selected-scope layout was visually reviewed.
Earlier core and live generation evidence remains valid: this refinement changes
navigation and plan construction, not the execution protocol. No new generation,
training, download, source-data edit, commit or release was performed.
The final portable-provenance review added bounded checks for absolute paths in
registered declarations/lineage, including future dictionary keys. Unsupported
provenance remains unchanged locally and the handoff provides Models review
guidance. All seven generation-controller checks passed after that refinement;
unaffected navigation and execution evidence is retained.

**Accepted concept-group extension (TRN-07), 2026-09-14.** Dataset's training
workspace now opens reusable named concepts and adds the exact selected images.
Users can edit the name/description, add or remove membership, and reuse an image
across concepts. Membership references library identities and captured hashes;
it does not move images or alter Image Knowledge, captions or source files.
Preparing a training plan uses the existing goal dialog and candidate planner,
checks every member before and after planning, and freezes the concept identity,
membership and source hashes. Later group edits leave that plan unchanged.
Missing, moved or replaced sources require review; no automatic relinking or
silent skipping occurs. This first scope is manual collection, without automatic
grouping, training launch or multi-concept training settings.

The shared job coordinator owns background reads/hashing and mutation lifetime;
the dialog pages groups and members, guards unsaved edits, and defers shutdown
until active saves settle. Storage uses byte-revision stale guards, a process
lock, exact before/after recovery receipts and verified atomic publication.
Recovery refuses to overwrite an unrelated third state. Bounds are 500 concepts,
50,000 total members, 5,000 selected additions per operation and 512 MiB per
source image. Product fit: reusable curation feeds the existing training workflow
while preserving image authority, selection, independent plans and recovery.

The reviewed change-to-check map covers concept persistence/recovery, exact
membership handoff, dialog lifecycle, Dataset selection and shared draft
consumers. The generic planner selected 206 modules; checks were narrowed to
those direct boundaries. Core/candidate/caption/draft/test-routing checks passed
107 tests; dialog checks passed 13 tests including a real background-manager/store
create and reload. Thirteen final supported-1080p Dataset/concept views passed
with zero issues in `.tmp/concept-groups-visual-final/report.json`; create and
membership views were visually inspected. Previous generation execution and
authorized live-test evidence remains valid. No further generation or training
was performed for this refinement.

Final integrated concept/core/dialog/candidate/caption/automation-ownership
verification passed 129 tests in 26.42 seconds. The source-export module's first
combined run passed 50 tests across concept and export checks but its determinism
case failed because a dialog layout edit overlapped the two snapshots. With
source edits settled, that exact case passed in 77.56 seconds; all other export
checks retain their passing evidence. This verifies the source allowlist and
export behavior, not a newly built distributable.

**Best steps for testing.** One consolidated user review remains:

1. In Dataset, switch between **Prepare for training**, **Review Caption Rules**
   and **Generate images**. Confirm the exact selection/search survives each
   return and training distinguishes selected images from matching results.
   Start a new generation goal, edit, save/reload and export; verify Unicode
   prompts and deliberate changes persist.
2. In **Prepare for training**, select a few test images and use **Add Selected
   to Concept**. Create a named concept, reuse an image in another concept, and
   remove a member. Prepare and save a training plan; edit the concept afterward
   and confirm the saved plan retains its original scope. Check that source
   images remain in place and membership is retained when reopening the dialog.
3. From a non-protected image's **Metadata → Generation**, compare reproduction
   and variation. Select/apply reviewed knowledge and character/outfit fragments;
   check the source stays unchanged and unsupported settings have an honest
   readiness/export explanation. A verified training result's **Generate with
   this model** should retain its resource identity and LoRA role without launch.
4. Review **Local Connection**, exact model binding, submission preview and
   retained job recovery. For a deliberately submitted result, use normal Ingest,
   then select the ingested file to record an outcome. Reopen the plan and confirm
   guidance reports the observation without silently changing prompts or facts.

C8/C9 and TRN-07 remain unchecked until that workflow review passes. The concept
review requires no additional live generation or training run.
The user authorized a local source commit on 2026-09-14. Application version
`0.99.0-alpha.1` and Unreleased notes remain unchanged by commit bookkeeping;
no new distributable, tag, push or publication is included in that authority.

The planned [model and workflow knowledge contract](MODEL_WORKFLOW_KNOWLEDGE.md)
supplies version-scoped guidance through `MOD-02` and defines `VID-01`'s video
investigation. `GEN-05`/`GEN-08` consume applicable evidence without conflating
catalog awareness, adapter support, and local readiness. `GEN-06` evaluates
documented external connections versus selectively incorporated functions per
capability, with fidelity, licensing, dependency, offline, maintenance and
recovery evidence. Preserve the initial external-adapter path below; expanding
or incorporating a capability requires a recorded decision, not hidden fallback.
No existing image metadata fixture establishes temporal/video support.

`GEN-08` owns a versioned generator-neutral request that is separate from both
the exact source payload and confirmed Image Knowledge. It supports exact
reproduction, a reviewed variation, or a new goal; records every deliberate
change; distinguishes compatibility facts, reviewed local guidance, outcome
evidence, and uncertain inference; and remains exportable without a live
generator. `GEN-05` resolves that request against `MOD-01` resource identities
and one probed target adapter before `GEN-06` can submit it. `GEN-07` consumes
only verified, re-ingested results and explicit review outcomes.

External adapters come before any bundled inference runtime. Current official
interfaces make SwarmUI a candidate for an approachable full-API path with
model/backend discovery and WebSocket progress, while ComfyUI provides the
structured workflow graph, queued prompt identity, capability routes, and live
execution messages needed for graph-faithful replay. Forge/A1111 and SD.Next
remain important compatibility targets through their documented common
request/API families. These are implementation hypotheses, not permanent
product rankings: each adapter must prove its exact version/capability probe,
request translation, cancellation/recovery behavior, resource resolution, and
output verification with sanitized fixtures before live support is claimed.
CollectiGen must never scrape another application's UI, assume that similarly
named settings are equivalent, or hide an in-process fallback behind a failed
external connection.

The accepted follow-ups keep this work in three testable ownership boundaries.
`GEN-09` enrolls and manages an existing SwarmUI control plane, including
compatible configuration, backends, model paths, process health, logs and the
Dashboard connection projection. `GEN-10` adds fresh verified deployment,
updates, repair/rollback, offline installation and manifest-bounded removal.
`GEN-11` adds hardware-safe repeatable recipes and admission. None moves
request, resource, job or result authority out of CollectiGen: `GEN-06` sends
the complete saved neutral request through SwarmUI's API and returns verified
outputs to normal Ingest; the SwarmUI web interface is an optional expert escape
hatch rather than a routine handoff. Existing-install enrollment is bounded and
disconnect is non-destructive; fresh deployment uses exact ownership/recovery
records and preserves models, outputs and shared data by default. Runtime
deployment and model acquisition stay separate.

The first `GEN-09`/`GEN-10` control-plane checkpoint now implements a canonical
`swarm_runtime.json` management record and projects it into both Setup and the
Dashboard. Setup > Components & Downloads has a dedicated Local Generation tab
for an explicit existing-install inspection/adoption preview, loopback endpoint,
health/reconnect, bounded launcher, update check/request, expert web escape hatch,
and non-destructive disconnect. A stopped but recognizable install can be
enrolled as Offline and later recover to Ready; invalid remote endpoints and
unrecognized folders are rejected. Fresh setup previews Git/.NET/storage,
source, MIT license, destination, model-library reuse, and the exact pinned
`0.9.8-Beta` commit `ec823c3f750ce9b5103e623f3ad9918d02b8ddde`
before cloning and verifying the checkout. First launch remains a separate
action because SwarmUI can acquire backend dependencies, and no model is selected
or downloaded implicitly.

This checkpoint does not complete either parent. `GEN-09` still needs exact
configuration/extension/local-change inventory, baseline backup, managed
model-path write/read-back, stop/restart/log controls, compatibility states,
active resource pressure, and live qualification of the saved-request journey.
`GEN-10` still needs verified backend/prerequisite acquisition, resumable and
offline packs, exact owned-file manifests, local-change and rollback analysis,
repair, post-update health/rollback, and manifest-bounded removal. Update requests
are blocked when the API reports active or waiting work; extension and backend
updates remain excluded from the ordinary server-update action.

### Model-folder setup and recovery — 2026-09-16

**Scope and product fit.** This C9a / `GEN-09` continuation connects existing
model folders to the saved-request generation journey through the canonical
runtime manager, Setup return, exact model binding, preflight and Ingest result
services. It adds no model catalog, model selection authority or generation queue.
The next implementation work was selected after reviewing the current backlog:
remaining open-section defects already have corrections awaiting acceptance.

**Delivered boundary.** Setup's **Model Folders…** reads exact current checkpoint,
LoRA, VAE, embedding, ControlNet, text-encoder and vision-encoder folders. Model
roots remain read-only. Users may append existing folders or edit exact values,
review before/after changes, then explicitly apply. The supported SwarmUI API
may create missing role directories and refresh model lists; the preview states
this. No model file is inspected, moved, downloaded or selected by this operation.
Output/data roots, download targets, credentials and unknown settings are outside
the write allowlist. Missing, redacted or unsupported settings fail closed.

The service saves an immutable baseline of projected folder values and a local
operation journal beside the canonical runtime record, verifies fresh server
identity, server-wide idle status and unchanged values, sends only changed
`paths.*` fields and reads them back. This baseline is **not** a full installation
or credentials backup. A dropped response remains uncertain; **Check Recovery**
compares current values without resending or automatically rolling back.
**Review Restore…** changes only that operation's roles when their current values
still match; later unrelated values are preserved. Recovery survives reopening
and record-only disconnect. A different enrollment cannot use the old operation.
The API has no compare-and-swap transaction: users must avoid concurrent external
settings edits during apply; fresh checks cannot eliminate that server-side gap.

**Consistency and ownership.** The closest mature pattern is saved training
recommendation review: explicit exact diff, bottom-right apply, no write on
cancel, and stale protection. This small settings transaction uses local
controls, the shared compact buttons and asynchronous workers. Setup owns the
entry point; the editor owns folder selection, review/apply and recovery. The
existing saved-request return owns the next generation step. An open operation
cannot be closed or dispatched twice while its worker is pending. Offline state
retains the recovery route and Close. No shared shell/navigation code changed.

**Change-to-check map.** `core/swarm_model_paths.py` and its focused tests cover
projection, narrow payloads, baseline/journal integrity, concurrency, identity,
stale input, interruption, read-back, restart and selective restore.
`qt_app/swarm_model_paths_dialog.py`, `qt_app/swarm_runtime_widget.py` and the
focused Qt tests cover explicit review/apply/cancel, stale draft invalidation,
busy locking, offline recovery and the actual asynchronous Setup journey.
Existing generation workflow/execution checks retain saved-request and Ingest
coverage. The planner's generic Qt/core/tooling rules overselect unrelated
training and shell modules; focused evidence is retained instead of calling it
a complete application checkpoint. The new files join the generation suite;
the public manifest includes the runtime modules and their focused tests.

**Verification:** 125 focused feature tests pass using retained unaffected
results and the final model-folder rerun: 18 service checks; 9 folder-UI checks;
18 existing runtime-UI checks; and 80 existing runtime, generation-workflow and
generation-execution checks. The integrated asynchronous test exercises actual
manager/service/Qt workers against a synthetic server, then apply, reopen,
selective restore, saved-plan return signaling and record-only disconnect.
The 78 public-source, test-planner, roadmap and design-language checks pass after
correcting the manifest dependency omissions (`BUG-246`) and replacing a synthetic
test email rejected by the existing privacy guard. The first two export failures
are retained as diagnostics. A later comparison observed this evidence document
changing between exports; that stale-source run is superseded by a frozen-source
rerun. The final export includes an isolated import of the
model-folder editor and collection-rule dependency. No scanner rule was weakened.

`tools/generation_visual.py --model-paths-only` passes ten dark/light captures
with no geometry findings in
`.tmp/ui-review/gen09-model-folders-20260916-03/report.json`; the affected states
were visually inspected. Earlier captures retain the pre-refinement evidence.
The report records application version `0.99.0-alpha.1`, base HEAD `14a47f3e`,
source fingerprint and runner hash. This is an Unreleased source milestone;
the existing alpha package/version is not a newly qualified runtime checkpoint.
Navigation validation passes (219 targets), the scoped documentation audit has
zero broken links, the backlog status gate passes, and whitespace checks pass.
The owned planner input and manual evidence ledger are retained in
`.tmp/agent-checkpoints/gen09-model-paths/`; broad full-suite/release gates were
not claimed. No unrelated checkout changes were present.

API contracts were checked against local SwarmUI
source revision `d8be0f949b602495616d15574b7b8a9504e4b711`, specifically
`src/WebAPI/AdminAPI.cs` and `src/Core/Settings.cs`. No live API, user settings,
model inventory or protected image data was accessed for implementation or tests.

**Consolidated user review (pending).** From a saved generation
plan, open Setup and an enrolled local SwarmUI. Review its installation and model
folders. Append one existing compatible checkpoint folder, review the exact diff,
cancel once, then review/apply and reopen to confirm the value. Return to the same
plan, check connection, select/bind the exact model, prepare and deliberately
generate; verify the result returns to Ingest unreviewed with source lineage.
Finally use Review Restore to restore only the folder change, check its exact
value, and disconnect if desired; models, outputs and settings stay intact.
Meaningful live compatibility/output-quality acceptance remains pending.

Full installation backup, exact extension/backend version and configuration
inventory, resource-pressure states and complete customized-installation live
qualification remain open under `GEN-09`. Fresh deployment/update rollback and
hardware-safe recipes remain separate `GEN-10` / `GEN-11` work. This milestone
does not qualify a new distributable or close those parents.

### Stock SwarmUI generation testing milestone — 2026-09-16

**Accepted scope.** The user selected: "Use stock SwarmUI for the next generation
milestone; leave advanced management open." This is a testable saved-request ->
Setup -> generation -> Ingest milestone using an already configured compatible
local runtime. Exact active startup/backend/extension inventory, full installation
recovery, fresh deployment, qualified updates and hardware-capacity admission
remain open under GEN-09/GEN-10/GEN-11. No companion is authorized or needed for
this smaller milestone, and those parent criteria have not been removed.

Product fit: preserve the user's request, exact model choice, progress, result
and lineage through one CollectiGen workflow. Reuse the shared generation
workspace, Setup runtime manager, role-aware model selector, saved plan,
background jobs, durable receipts and normal Ingest copy/review path. Closing a
running workspace retains its job; uncertain outcomes require deliberate
recovery, and imported output stays unreviewed.

**Automated readiness.** The original integrated 199-check run covers runtime
enrollment/health/start/lifecycle/disconnect guards, Setup return, save/reopen,
model and preparation invalidation, exact request preservation, explicit
submission, cancellation/failure, Dashboard hide/reopen, durable offline recovery
and normal Ingest lineage. The generator and images are synthetic. Existing
model-folder/configuration-backup evidence remains valid for unchanged services;
no live installation, output quality or GPU-capacity claim follows from it.
The current private alpha has not been rebuilt; test this development checkout.

**Best steps for testing — one consolidated pass:**

1. In Dashboard, choose **Plan or Resume Generation**. Load or create a small
   request using a compatible model already known to work in your SwarmUI.
   Choose a specific seed and note the prompt/settings. Save the plan and use
   its local-generator Setup action.
2. In Setup, explicitly connect the existing installation if needed and use
   **Check Connection**. Review Installation distinguishes saved, live and
   unavailable fields. **Return to Generation Plan** must retain the same
   prompt, seed, settings and source context. Check the request's connection,
   bind the exact model and prepare again; Setup alone must never submit.
3. Review the complete request and explicitly generate. Close or press Escape
   while it runs, then reopen from Dashboard. Expect the same job and progress,
   with no duplicate submission and no re-entry in SwarmUI's web interface.
4. Send the verified result to Ingest and review its normal copy preview.
   Confirm the imported image is unreviewed and retains generation lineage;
   its prompt must not silently become confirmed Image Knowledge.
5. Close the completed workspace. With the generator offline, reopen
   **Generation Work**, select the retained job and explicitly recover its
   verified result. Merely opening history must not start or resubmit anything.
6. If exercising runtime management, use stop/reconnect only while idle, then
   disconnect. The connection record should disappear while SwarmUI, model,
   output and configuration files remain. **Review Update**, when available,
   must explain the recovery hold and never update or restart the installation.

The subsequent [live qualification](#stock-workflow-live-qualification--2026-09-16)
passes the bounded API/backend and single-image journey. Broader machine
behavior, output quality and ordinary workflow comprehension remain user
acceptance boundaries. An
unsupported/missing backend must remain a visible block with the saved request
intact. Fresh installs, downloads, automatic rollback and safe-capacity recipes
are outside this testing milestone. The prior mixed-process full-shell Qt
failure remains an unresolved broader verification limitation.

### Stock workflow live qualification — 2026-09-16

**Scope and authority.** The user requested completion of the next milestone
and explicitly authorized one isolated live qualification with a synthetic
prompt/image and an existing compatible checkpoint, without downloads, updates
or access to their library or Local Only data. The running loopback server was
used directly; CollectiGen's working profile was not opened. An initial
sandbox-limited process/port check incorrectly suggested the server was stopped;
the user's correction and a direct permitted socket/API probe confirmed it was
running. No launcher, dependency installer or runtime update was executed.

Product fit: preserve one saved request, exact checkpoint, job, verified result
and unreviewed Ingest lineage through the existing generation, Setup, shared-job,
receipt and transfer services. Existing originals and recovery authority remain
intact. The closest mature UI pattern is retained-job recovery: perform the
check through shared background work, keep failure in the current workspace,
and make the next review action explicit.

**Delivered correction (`BUG-251`).** Send Verified Results to Ingest now
reloads the displayed receipt and rechecks its image/sidecar hashes before
handoff. Pending checks disable Send. Failure preserves the selected receipt,
blocks reuse and points to Recover Selected Job; recovery alone cannot accept
changed bytes. A selection change during the check refuses the late result.
Ordinary Ingest still owns preview, confirmation, copy and its stale guards.
This is not an atomic lock against external changes throughout handoff and copy.

**Live result.** The single fixed-seed, eight-step, 512×512 SDXL request passed
on SwarmUI `0.9.8.3.GIT-d8be0f94` with one running local backend and no competing
server work observed before submission. The existing checkpoint's full-file
and tensor identities were bound and rechecked. Real offscreen Qt generation,
Dashboard and Setup widgets ran in an isolated host with real job, receipt and
transfer services; the generator transport was live. The synthetic result
passed all eight connected stages:

1. Isolated enrollment and fresh health.
2. Exact saved-plan read-back, Setup navigation and return without submission.
3. Fresh connection, exact model rebinding and lossless request preparation.
4. Active-window hide and Dashboard reopen preserving the same job.
5. Completed live stream with verified image, Metadata and lineage.
6. Normal Ingest preview/copy, retained original, `needs_review`, exact job
   lineage, and zero confirmed Tags or Descriptions inferred from the prompt.
7. New workspace, retained history and explicit recovery while the test refused
   transport calls; the user's server was not stopped to simulate offline use.
8. Isolated connection-record removal with server, checkpoint and synthetic
   source/imported result preserved.

Evidence is `.tmp/gen09-stock-live-20260917/qualification-report.json`, with
the qualification script, exact prepared request, saved plan, durable receipt
and synthetic Ingest result beside it. Job:
`gen-f678e84d262c41c08791a60dccaae03c`. There was exactly one submission and no
automatic retry. The server was already running and remains running.

**Change-to-check map and review.** Owned implementation is
`core/generation_execution.py` and `qt_app/generation_dialog.py`; immediate
consumers are generation workflow, retained recovery, Dashboard entry and
ordinary Ingest. Direct dialog/execution regressions plus workflow/runtime/UI
modules pass **204 checks** in 15.60 seconds:
`.tmp/agent-checkpoints/gen09-stock-live/final-focused.xml`. This supersedes
the affected original 199-check evidence. Five targeted core/asynchronous
refusal checks also pass; they are included in the 204, not extra coverage.
The existing visual harness adds changed-result refusal and recovery guidance:
`.tmp/ui-review/gen09-stock-live-handoff-20260917-final/report.json` has
**18 views and zero geometry findings**; both changed-result themes were
visually inspected. The earlier capture revealed contradictory ready-state
guidance after refusal; the final capture and tests verify its correction.
Independent review confirmed the original stale-receipt gap is closed.

The planner selects 144 modules through broad core/shell/tooling rules. The
focused selection covers the changed service, dialog and direct consumers;
shared transfer, shell layout, startup, storage schemas and release inputs are
unchanged. Expand checks only for an observed consumer failure or a change to
those boundaries. Navigation references, backlog, roadmap and changelog are
reconciled; no application version change or distributable is implied.

During wrap-up, a concurrent task changed `qt_app/generation_workflow.py` after
the focused checks, visual report and live provenance were recorded. That
source-access change is excluded from this commit and its coverage claims.
Evidence applies to the task-owned change over `53e6de57`; the live request
used no source images. Preserve the concurrent working-tree edit separately.

**Completion boundary.** The bounded stock workflow's implementation and
authorized live technical qualification are complete. Ordinary full-shell
comprehension and subjective output review remain deferred user acceptance;
the existing mixed-process full-shell Qt failure remains a separate verification
limitation. This does not qualify every checkpoint, busy/concurrent hardware,
stop/restart, customized installations, advanced inventory/recovery, deployment,
updates or capacity admission. `GEN-09`, `GEN-10` and `GEN-11` stay unchecked.
Use the consolidated walkthrough above for the remaining normal-app review;
do not repeat setup/download or advanced-management work for this smaller
milestone. Further advanced management still requires its recorded architecture
decision; at that checkpoint no companion was approved or installed. Repository
implementation was subsequently approved on 2026-09-17 as recorded below;
installation and live access remain separate.

### Update recovery hold and remaining runtime boundary — 2026-09-16

Product fit: keep the saved generation request usable while preventing a runtime
source update with no verified restoration path. Reuse the canonical lifecycle
service, existing Setup/Dashboard update route and read-only report component.
Models, outputs, configuration, extensions and source files remain untouched.

**Current update behavior supersedes earlier update-request checkpoints.**
`BUG-249` blocks both source-update service entry points before any API call or
lifecycle intent. A clean checkout, managed enrollment label, saved configuration
backup or forged recovery flag cannot enable the action. Check Updates still
discovers reported changes; it is an explicit online operation and may cause
SwarmUI to fetch update information. Review Update displays the recovery hold
and the last reported summary without another probe. Stop and Restart retain
their fresh identity, idle and stale-record checks; Restart requests no source,
extension or backend update. Saved uncertain lifecycle outcomes remain available
for connection review and are not erased by this correction.

`BUG-250` also rejects update-discovery completion when the enrollment bytes or
timestamp changed during the request. Disconnect, endpoint changes and replaced
records survive the late response. The guard reuses the health-check fingerprint
and content comparison; it does not claim an operating-system atomic transaction.

The closest mature pattern is Installation/Compatibility Review: one existing
Setup command opens a plain-text, scrollable read-only report with Close. The
Dashboard and Setup command-search labels now say Review Update. Reviewing a
cached summary is available during server work or offline; it never substitutes
for permission to mutate the runtime. Return to the saved request remains
available, with its normal fresh connection, model binding and preflight gates.

**Remaining implementation boundary.** A bounded source-only audit of the
previously inspected SwarmUI checkout found no safe supported API for these
required facts. These are source-contract observations, not a live probe or a
claim about every SwarmUI release:

| Required fact | Source evidence | Current result |
| --- | --- | --- |
| Active settings, backend and data paths | `src/Program.cs:143-145,317,551-552,955-965` resolves command-line overrides; `src/WebAPI/AdminAPI.cs:21-40` exposes no resulting startup-path or PID route | Configured settings cannot prove active paths or process ownership |
| Exact backend versions | `src/WebAPI/BackendAPI.cs:53-75,219-232` serializes backend state, identity and features | No version field; modification count is not a software version |
| Activated extensions and their versions | `src/Core/ExtensionsManager.cs:11-16,96-109,245-268` builds the loaded list; `src/Core/Extension.cs:10-17` holds an optional version; hidden disabled-extension settings are omitted by `AdminAPI.cs:80-83` | Local folders/revisions cannot prove activation; update discovery is not an offline inventory |

The inspected source snapshot has no newly verified Git revision; this audit
was restricted to the named files under `D:/SwarmUI/src/`. No installed configuration,
runtime API, model, output, image, credential or Local Only content was read.

**Optional full-inventory architecture (repository implementation approved).** Preserve
the full GEN-09 criteria by adding an optional read-only SwarmUI companion,
developed in this repository and explicitly installed only after separate review.
It would expose a versioned, allowlisted inventory of the running server's
identity/process and active paths, loaded extensions and available backend
identity evidence. No prompts, logs, images, credentials, configuration contents
or arbitrary filesystem reads would be returned. Unknown backend identity stays
unknown until that exact backend adapter supplies evidence. A companion does not
grant stop/exclusive-writer proof or make backup/rollback safe by itself.

The approved architecture's implementation sequence is:
(1) the reviewed read-only companion contract and adapter qualification,
(2) an explicit installation recovery scope,
manifest and verified offline copy/restore workflow preserving user-owned data,
and (3) one complete saved-plan -> Setup -> generation -> unreviewed Ingest
walkthrough with clean/customized installations and failure/reconnect checks.
Updates stay blocked until GEN-10's exact target and rollback criteria also pass.
This is an architecture decision because it adds executable code inside SwarmUI;
the existing external-API adapter did not implicitly approve that expansion.
On 2026-09-17, during roadmap coordination, the user explicitly approved
repository implementation of this optional read-only companion. Installation,
live runtime access and qualification remain separately authorized actions.
Keep the allowlisted identity-only contract above: no prompts, images,
credentials, configuration contents or arbitrary filesystem reads. Unsupported
or unverifiable fields stay unavailable. This decision does not grant native
memory-peak qualification or installation backup/rollback authority.

**User-selected next testing milestone:** keep the stock API and qualify the
supported generation journey with these fields visibly unavailable. Exact
inventory/full recovery and the GEN-09 parent stay open. The consolidated
walkthrough above is the accepted smaller milestone. The later 2026-09-17
decision approves companion repository implementation only. No criteria were
dropped and no companion was installed.

**Verification.** 199 integrated runtime, Qt, saved-workflow and execution checks passed,
including adopted/managed records, changed/unavailable source, forged recovery
flags, public/private update entry points, retained stop/restart guards and
read-only online/busy/offline review with byte-identical enrollment and return,
plus stale update-discovery refusal and the verified-result-to-Ingest journey.
The 14-view report `.tmp/ui-review/gen09-update-review-20260916-01/report.json`
has no geometry findings; dark review and light offline Setup images were
inspected. Final document/public-source checks are retained in
`.tmp/agent-checkpoints/gen09-recovery-boundary/`.
The planner's broad generation/shell mapping is bounded by these affected
consumers; no full-suite, runtime execution or distributable qualification is
claimed. The prior mixed-process full-shell Qt failure remains unresolved.

### Optional read-only companion implementation — 2026-09-17

**Scope and authority.** The user approved repository implementation during
roadmap coordination. The optional extension source lives in
`integrations/swarmui/CollectiGenReadOnlyInventory/`, against public SwarmUI API
commit `d8be0f949b602495616d15574b7b8a9504e4b711`. After reviewing the tested source
candidate, the user separately approved bounded reads of existing build assemblies
and dependency metadata under `D:/SwarmUI` for offline compilation into this task's
temporary folder using installed dependencies. That authorization excludes
installation, downloads, restore, start/restart, live APIs and configuration or
user-data access. No companion has been installed by this work.

**Product fit.** Explicit Installation Review reuses the existing local transport
and enrollment guards to explain a connected runtime. The optional consumer
adds a bounded, session-incarnation/nonce/freshness-checked identity observation;
stock connection and generation continue when it is absent or unavailable.
The companion requires the server's read-settings, read-server-info and
view-backends permissions, actual loopback peer/local addresses and a local
host header, and rejects forwarded/browser-origin requests. It returns only
allowlisted process identity, effective public runtime path fields, loaded
extension reported versions/module IDs and backend-wrapper identities.

Responses are capped at 64 KiB and 64 entries per inventory. Paths are
display-only, never promoted into backup or write targets. Missing, partial,
oversized, incompatible, stale or mismatched observations are unavailable as a
whole. No prompts, images, logs, credentials, configuration contents or arbitrary
files are read. The extension overrides upstream's default metadata Git probe.
Native backend versions and source-byte identity remain unavailable; module IDs
and reported versions do not prove either. This grants no lifecycle, backup,
restore, update or memory-measurement authority.

**Verification.** 125 focused Python consumer/runtime checks and 34 authored C#
endpoint/serializer checks pass. The strict Python consumer also accepts the
actual synthetic harness response. The coordinator verified all 11 owned source
hashes against retained evidence. Test routing, privacy scanning and public-source
checks passed 40 tests; 16 navigation-tool checks and validation of 497 navigation
targets also pass. Evidence: `.tmp/swarm-companion-focused-final.xml`,
`.tmp/swarm-companion-contract/ce4508e4cf894b669592dd28fe6f785b/`,
`.tmp/companion-coordinator-tooling.xml` and
`.tmp/companion-navigation-tooling-final.xml`. The staged creation import-closure
check passes for 198 source/manifest inputs, excluding concurrent unstaged Models
work (`.tmp/companion-staged-import-closure.json`).

**Qualification boundary.** The offline C# harness compiles the authored extension
against explicit public-API stubs, not a real host assembly or real API dispatcher.
The existing plain-text report is reused; no new Qt layout or native UI execution
is claimed. Separately authorized direct compilation against the on-disk SwarmUI
0.9.8.3 assembly, product revision `d8be0f949b602495616d15574b7b8a9504e4b711`,
passes with unchanged companion source. Only the two required host DLLs and their
dependency/runtime metadata were read, with bounded/reparse checks; no host code
was executed. SDK 8.0.425/reference packs 8.0.31 were used. Newtonsoft.Json's
System.Runtime 6-to-8 reference unification produces a retained CS1701 warning;
only that warning is permitted, while all others remain errors. Host/reference
inputs are unchanged after compilation. Evidence:
`.tmp/swarm-companion-host/eed96508903d472094b1f5803102cbcd/`.
The user then separately authorized one reviewed isolated host-code fixture run.
`tools/qualify_swarm_companion_host.ps1` freezes source/assembly inputs behind an
approved preparation hash, copies an explicit managed-assembly allowlist into a
new task folder, and runs with synthetic accounts/data and its own loopback
listener. It never calls normal startup or the whole extension loader. The child
uses a 75-second cancellation deadline and a 90-second parent timeout with a
five-second cleanup grace; termination targets only its retained process handle.
Copied file inputs remain pinned through observed child exit. Directory ancestors
are checked but are not held against concurrent privileged replacement.

The one approved run passed 45 checks across 12 requests through real public
`PrepExtension`, companion registration and `API.HandleAsyncRequest`; the owned
process exited normally with code 0. Missing/invalid/denied sessions, additional
permissions, origin/forwarding, arbitrary keys, invalid nonce and GET were checked
alongside two valid requests. Eleven synthetic runner-policy checks and 23
coordinator routing checks also pass. The coordinator verified frozen source and
preparation identities; executable inputs did not change after qualification.
Evidence: `.tmp/swarm-companion-real-host/b58cba03ce3140ef9c4122356f123b1e/`,
including `approved-run-outcome.json` and the bounded aggregate result under
`run-73981c09392f426f97546e424272f22a/`. No existing server was contacted or changed.

This qualifies the isolated public preparation/registration/dispatch route only.
Normal whole-loader startup, installation, current-process identity, live
behavior, customized installations, native backends and memory instrumentation
remain open. Synthetic databases stayed inside the new task folder; raw logs,
request bodies and session credentials are not retained in the evidence report.
The upstream server parses requests before this handler,
so its body limits still apply even though the handler accepts only a bounded
nonce. This section does not complete GEN-09 or request partial-workflow manual
acceptance.

### Detached companion package service — 2026-09-18

Product fit: prepare exact, recoverable companion artifacts through the existing
bounded backup/publication primitives while keeping installed-host ownership and
runtime control separate. `core/swarm_companion_installation.py` adds a source-only
preview, detached materialization, reopen verification and recovery/removal preview.
It has no UI, host publisher, removal executor, startup or HTTP operation.

Issued one-shot previews bind exactly three companion source files and one DLL,
their independently supplied qualification, the canonical enrollment bytes and
source/destination ancestor identities. New local destinations must be outside
the enrolled installation/model/output roots and selected artifact folders.
Publication is no-clobber, with intent first, verified copies, completion last
and readback before an ownership receipt is issued. Limits are four artifacts,
16 MiB each/32 MiB total, 32 directory entries, 16 issued previews and 128 receipts
per service instance. Cancellation/failure retains incomplete output for review.

Reopen checks exact local bytes without original sources. Package JSON is only
claimed provenance, never runtime qualification or ownership authority. The
default qualification verifier is unavailable. Recovery preview admits only exact
unchanged files matching an independently retained issued receipt; altered,
unknown and untrusted entries are retained. At this source checkpoint, durable
receipt persistence and a production provider were unwired; the continuation
below supplies both. No
package or preview authorizes a later live install or deletion.

Verification: 69 focused synthetic tests pass (8.60 seconds, no skips), covering
the new service and unchanged reused backup helpers. They include a record from
the canonical synthetic runtime-adoption producer, forged/replayed previews,
links/collisions/replacement, space/size bounds, stale authority, cancellation,
missing/malformed markers, copy/readback/receipt races and offline recovery.
Evidence: `.tmp/swarm-companion-detached-final.xml` and
`.tmp/swarm-companion-detached-handoff.json`. Parent identities and file states
are checked around operations; this does not qualify hostile concurrent ancestor
replacement against held native directory handles. All fixtures are synthetic;
no installed runtime, configuration, model, image or Local Only data was read.
The coarse 78-module planner was narrowed to the two affected service/helper
modules; no full-suite, Qt, installed-host or complete GEN-09 claim is made.

### Pinned companion qualification and retained ownership — 2026-09-18

Product fit: connect the existing detached workflow to the reviewed candidate and
canonical recovery archive without granting installation or runtime authority.
`SwarmCompanionInstallation.for_manager(manager)` now provides the production
entry for qualified preview, materialization, fresh-instance verification and
recovery preview. Construction and reopen require no candidate or host reads.

The production provider accepts no caller-supplied manifest, proof key or verifier.
It pins the exact previously approved preparation, parent outcome, dispatch result,
DLL and repository source bytes; proof reads are bounded to 128 KiB each. The two
C# sources and DLL have isolated-dispatch qualification. The project file is
separately identified as reviewed packaging support, with normal-loader and
installation flags explicitly false. Missing or changed developer-retained
artifacts make new preparation unavailable; this is not a shipped component or
general runtime qualification. Legacy detached manifests can still receive
byte-only verification without acquiring new qualification claims.

Freshly issued receipts are independently retained as strict metadata in the
existing configuration-backup archive, under its existing OS lock. The reserved
`companion-receipts.json` is limited to 32 KiB and 16 records. Initial publication
is no-clobber; later appends retain earlier receipts through staged verified
replacement, stale guards and readback. Ordinary backup listing skips only the
exact valid metadata entry and keeps invalid or similarly named entries visible.
Disconnect/re-adoption cannot erase these receipts because they are not stored
in the replaceable enrollment record. Missing/corrupt records cannot be recreated
from package JSON; moved/copied packages do not inherit another path's ownership.
If receipt publication is unconfirmed, created files stay retained and the service
reports that uncertainty instead of inventing an in-memory ownership fallback.

Verification covers 92 distinct synthetic cases: 71 unchanged installation/backup
cases retained from `.tmp/swarm-companion-concrete-first.xml`, plus 21 final
qualification cases in `.tmp/swarm-companion-concrete-final.xml`. The opt-in
retained-artifact check is skipped by default and separately passed read-only
against the exact approved evidence/candidate (0.69 seconds), recorded in
`.tmp/swarm-companion-retained-readonly.xml`. Final six-file hashes and the
change-to-check map are in `.tmp/swarm-companion-concrete-handoff.json`.
No host code, live configuration, model, API, build or video execution occurred.
The coarse 79-module plan was narrowed to three directly affected core modules.
The Setup dialog continuation is recorded below; this service evidence makes no
installed-host completion claim.

### Detached companion package Setup workflow — 2026-09-18

Product fit: expose the existing qualified-package and retained-ownership services
through Local Generation (SwarmUI), preserving protected libraries, exact user
choices, recovery evidence and the separate runtime execution boundary.
**Companion Package…** opens one dialog using the already-displayed connection
state. Opening reads no candidate, host, enrollment or library content.

Choose a new detached folder, **Preview Package**, review its exact files and
qualification limits, then explicitly **Create Package**. The result shows its
exact folder and confirmed independent receipt. **Existing Package** supports
explicit reopen, **Verify Package** and read-only **Review Recovery** after a
restart or disconnect, including when the developer candidate is missing.
No installer, remover, startup or download action is added. Changed, unknown,
unowned and incomplete files remain retained. The project file remains reviewed
packaging material; normal-loader and installation qualification are still open.

The dialog reuses Configuration Backups' compact controls and cancellable
progress worker, with explicit preview/result state and a transaction close
guard. Existing model-workspace protection rejects library/backup overlap before
filesystem inspection. Destination changes invalidate previews; scheduling
failures return to idle, cancellation preserves files, and partial creation keeps
the exact attempted folder available for recovery review. Direct accept, done,
reject and close paths wait for the active operation to finish.

Verification: 58 focused UI cases pass (10 new dialog, 38 runtime and 10 backup
UI cases), recorded in `.tmp/swarm-companion-ui-first.xml`,
`.tmp/swarm-companion-runtime-ui.xml` and `.tmp/swarm-companion-backup-ui.xml`.
The real synthetic service/receipt journey covers preview, creation, restart,
disconnect, verification and recovery. Five final hashes and the scoped evidence
map are in `.tmp/swarm-companion-ui-handoff.json`. All 12 light/dark captures at
`.tmp/ui-review/swarm-companion-package-20260918-b/report.json` passed geometry
checks and were inspected; the earlier `-a` images are invalid visual evidence
because the test runner omitted font registration. Only the corrected captures
were repeated. These are synthetic checks, not current-host or full-suite proof.

The coordinator verified all five frozen file hashes, inspected representative
entry, preview, completion and recovery images, and reconciled the exact new
public-source paths and navigation entries (532 targets, zero errors). Setup and
Generate Help pass the workspace-routing test and six affected guide captures.
The 67 routing/public-source checks passed; the final deterministic double-export
comparison also passes (65.56 seconds, `.tmp/companion-ui-export-final.xml`).
Its first comparison failed only because the visual source changed between
exports; that failure is retained in `.tmp/companion-ui-integration.xml`, and
the exact case was repeated after all worker source files were frozen.

### Runtime observation labels — 2026-09-18

`BUG-292` clarifies the existing read-only report: companion effective paths are
current public-field observations, configured settings remain separately labelled,
and original launch arguments/initial resolution remain unverified. The old
blanket actual-startup-path unavailable lines could obscure a valid non-null
companion observation. This correction changes no parser, ABI, request, source
identity, backup target or lifecycle authority.

The non-null synthetic regression failed before correction. Both affected runtime
and companion modules now pass all 128 cases (9.48 seconds,
`.tmp/bug292-final.xml`). Coverage includes absent/stale/wrong-server responses,
configured/effective differences, settings failure and changed enrollment.
All 12 inventory captures pass at
`.tmp/ui-review/bug292-inventory-20260918-b/report.json`; the affected light/dark
observations and fallback states were inspected. The coordinator verified the
three owned hashes in `.tmp/bug292-handoff.json`. This is synthetic report
qualification only; no installed host, model, API or loader was exercised.

### Normal companion build and loader preparation — 2026-09-18

Product fit: prepare the optional inventory companion's genuine project and
loader requirements while reusing the existing qualification and receipt
services. Build, loaded-artifact, installation and recovery evidence remain
separate. Repository source preparation is implemented; runtime qualification
remains open.

The reviewed public SwarmUI commit is
`d8be0f949b602495616d15574b7b8a9504e4b711`.
[ExtensionsManager](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/Core/ExtensionsManager.cs)
shows that `PrepExtensions()` can instantiate every loaded extension subclass
and process deletion-marked extension directories. It is not a companion-only
probe. The smaller real `BuildExtension(folder, projFile)` route invokes Git and
the actual project build, then uses the private host-first extension load
context. It can delete the selected extension's `bin`/`obj` directories and reuse
a Release output keyed by only eight Git characters (or `unknown`), without
checking dirty source. Output existence alone does not prove successful build
or correspondence with the reviewed source.

The pinned [extension props](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/SwarmUI.extension.props)
import the committed [dependency props](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/SwarmUI.deps.props),
including native package references. Earlier direct-compiler managed references
do not establish a complete normal project build. The companion's library
project needs an explicit ASP.NET framework reference, previously supplied
separately to the direct compiler. A reviewed project change updates only its
support-material identity; it cannot broaden the earlier DLL execution proof.

The approved repository preparation takes only explicitly supplied detached
inputs, records exact identities and incomplete closure, and may publish only
a new no-clobber source packet. It must not discover installed roots, download
dependencies, evaluate imported build code, invoke subprocesses or expose an
execution mode. Source readiness never implies complete offline build inputs,
process containment, execution authorization or an observed loader result.
The previous one-run fixture grant is consumed. Any subsequent acquisition,
build or host-code execution needs its exact reviewable scope and authorization.
These fixture boundaries do not change the ordinary offline-first product policy.

Installed-root replacement and full recovery remain separate: define exact
managed files, independent ownership, excluded user state, credentials and
external stores, verified writer quiescence, pre-state and interrupted rollback
before implementation or qualification of that transaction. Existing detached
package receipts and selected-file backups are not full installation recovery.

Verification: 48 focused synthetic qualification/preparation tests pass in
6.42 seconds (`.tmp/gen09-loader-design-20260918/focused-final.xml`). The one
retained-artifact case was explicitly deselected; no earlier proof, host or DLL
was read. Old and new project-byte packages both create and reopen, preserving
the distinction between reviewed support and qualified artifacts. The earlier
test failure was an invalid ordering assumption about an unchanged file set;
the corrected test compares that set. Final five-file identities and the
change-to-check map are retained in the same directory's `handoff.json`.

The source-only CLI demonstration at
`.tmp/swarm-companion-loader-preparation/source-review-20260918/preparation.json`
contains seven verified source copies. Every build/runtime/authorization/loader/
installation flag remains false. The tool admits only explicit children of its
dedicated temporary input/output roots, ignores unlisted siblings and caller
manifests, preserves incomplete copies and refuses destination clobbering.
This is neither a normal project build nor installation qualification.

Coordinator integration adds explicit LF checkout rules for the hash-checked
companion C# and project files. Without them, Git's Windows newline conversion
could invalidate otherwise unchanged source pins. Their current bytes are
unchanged; the public-source newline regression covers this existing `GEN-09`
qualification boundary. All five worker hashes matched during integration;
planner routing, public import/allowlist checks and navigation validation pass.

### Recovery scope and selected evidence — 2026-09-18

Product fit: explain what a selected configuration archive can recover through
the existing backup and detached-receipt services, while keeping installation
inventory, ownership and replacement authority explicit. The existing Saved
Backups screen exposes an explicit review action; full installed recovery and
the parent runtime-management workflow remain open.

`core/swarm_recovery_scope.py` validates bounded, immutable declarations without
I/O. It rejects protected roots, overlapping targets, unsupported fields and
unclassified artifact selections. Caller-supplied privacy, ownership and runtime
labels remain claims. Even a declaration containing every role never grants
complete inventory, installation recovery readiness or mutation authority.

`SwarmConfigurationBackup.review_recovery_scope` reads only one explicitly
selected canonical archive and up to four selected independent companion
receipts. With no selected IDs it performs no filesystem or enrollment access.
It checks fixed archived files and bounded metadata, reuses the canonical
manifest validator with frozen marker bytes, and rechecks evidence and directory
identity before returning. Original configuration, recorded package directories,
enrollment, installed files and runtime APIs are not inspected. Cancellation
returns no partial success; changed or unavailable evidence has generic
diagnostics that do not expose supplied private values.

Archived-byte integrity and recorded detached ownership are separate
observations. Neither binds the declaration's installation reference or logical
targets, proves historical authenticity, nor establishes active installed
ownership. Reports retain the gaps in complete critical-state inventory,
credentials/database consistency, active paths, baseline, all-writer exclusion,
private storage/space, publication/rollback and fresh mutation authority.
Ancestor checks are not native held-directory protection against privileged
replacement. Existing configuration copy and source-update behavior is unchanged.

The two affected synthetic modules pass **104 tests in 3.72 seconds** at
`.tmp/gen09-recovery-scope-design-20260918/focused-frozen.xml`. Coverage includes
initial/final metadata growth, bounded secondary reads, frozen-reader allowlists,
archive and directory replacement, receipt bounds/corruption, cancellation,
no-selection I/O and unchanged default archive verification/copy paths. Four
source hashes and the change-to-check map are in that directory's `handoff.json`.
The core checks exercised no host, private artifact, prior execution proof, Qt
or full suite.

**Visible integration.** Configuration Backups > Saved Backups now offers
**Review Recovery Coverage** for the selected archive, including while
disconnected. The existing cancellable worker returns observed integrity,
credential privacy, uncovered installation state and the next action in the
current details pane. Opening or selecting a row does not run this review.
Retry clears prior evidence, and changed-selection completion cannot describe
another backup. **Prepare Recovery Files** remains the separate reviewed-copy
workflow; no installed restore or update action is enabled.

The same dialog is the consistency reference: selection, background work,
progress, cancellation and close gates are reused. The six local actions use
two rows and the details pane gets more space, keeping the result and next
action readable at supported 1080p. The Setup guide describes the exact route.
There is no new page, declaration editor or settings store.

The UI/Setup consumer modules pass **52 checks in 3.13 seconds**, including the
real synthetic service/worker sequence through backup creation, reopen, changed
originals, disconnection, coverage review and recovery-copy reopen. Help,
changelog and public-import integration add three passes in 22.54 seconds.
Evidence is in `.tmp/gen09-recovery-coverage-ui-20260918/`. All 18 final dialog
views pass at `.tmp/ui-review/gen09-recovery-coverage-20260918-final/report.json`;
the affected results/actions/themes were inspected. Four Setup Help captures
pass at `.tmp/ui-review/gen09-recovery-coverage-help-20260918-b/report.json`,
including the changed text at the end. Earlier captures prompted only the
details-space improvement and availability wording correction. No live or
manual acceptance is claimed; the consolidated full-workflow gate remains.

### Source candidate baseline and comparison — 2026-09-16

Product fit: keep a reviewable source baseline for an adopted SwarmUI so later
changes are visible beside its existing local generation controls. Reuse the
canonical inspection, enrollment record, stale-preview guard, Setup worker and
read-only Installation Review. Candidate folder revisions describe local Git
metadata; they do not prove activated extensions, running code or clean files.

**Delivered behavior.** Use Existing SwarmUI presents source observations in
its scrollable Show Details section before explicit confirmation. Enrollment
retains the normalized root revision and at most 100 immediate extension-folder
observations, with complete, partial or unavailable scan status. Source metadata
changes between review and enrollment invalidate the preview. Reopening Review
Installation compares saved/current revisions and added/removed candidates,
including offline. A partial or unavailable scan cannot establish absence;
unknown revisions cannot establish unchanged source. Old or malformed baseline
records show unavailable and require explicit re-enrollment to establish a new
baseline. Viewing the report never saves or refreshes that baseline.

The closest mature workflow is existing runtime adoption and installation
review: explicit confirmation owns connection writes, details remain scrollable,
and the later report is plain text and read-only. The existing confirmation now
has a descriptive Use Existing SwarmUI button and Cancel as its default. Root
tracked-file changes retain their existing separate check; extension working
files and activation remain unverified. No new store, background inventory,
extension action or runtime command is introduced.

**BUG-248 containment.** The old root revision reader accepted an unchecked
symbolic Git reference and unbounded metadata. The shared replacement reads
only bounded ordinary Git metadata, validates symbolic references and exact
40/64-digit hexadecimal revisions, and refuses unsafe redirects/links. Invalid
metadata yields unavailable, without exposing raw content. The same reader is
used by adoption, update guards and candidate extension inspection. It does not
execute Git configuration or search working-tree contents. The existing root
tracked-source check remains a separate guarded local Git operation.

**Authority and limits.** Only repository code and synthetic fixtures were used
in development and verification. No installed SwarmUI API/source/configuration,
model, output, image, secret or Local Only content was inspected. A source
baseline contains observations, not backed-up source bytes or an installation
rollback. Submodule/worktree Git marker files and redirected metadata remain
unavailable. Candidate discovery is capped at 1000 directory entries and 100
folders. An exact commit string read from metadata is not verification of commit
objects, activated code, extension compatibility or uncommitted extension files.
Normal filesystem checks cannot make the entire multi-file observation atomic.

**Change-to-check map.** The new source reader, canonical runtime adoption/review
and their Setup consumers are covered by safe-path/bounds, malformed/legacy
baseline, stale-preview, source-change and offline-reopen tests. A real Qt worker
journey reviews, saves, reopens and compares without writing the baseline.
Affected adoption details and installation comparison are captured in both
themes at supported 1080p. The new module/test are added to the existing public
allowlist and generation test routing; navigation points to the shared reader.
Planner broad selection is reviewed against these direct dependencies, with no
full-suite, live runtime, recovery or release qualification claim.

**Verification.** 144 distinct focused source/runtime/Qt/saved-plan checks are
covered across the final integrated run and affected adoption rerun. Forty-four
test-routing, roadmap and static UI-language checks passed. Self-review added
coverage for nested packed refs with absent loose directories, malformed
baseline field types, contradictory unavailable rows and mutated in-memory
previews. An unnecessary fixture-directory rename failed with Windows access
denied; the equivalent redirect test now creates a separate symlinked fixture
without moving a metadata directory, and the affected checks passed.

The final adoption report
`.tmp/ui-review/gen09-source-adoption-20260916-03/report.json` contains 16
dark/light states, including expanded details and visible partial/unavailable
qualifications. The installation report
`.tmp/ui-review/gen09-source-inventory-20260916-01/report.json` contains 10
states, including offline changed/added/removed candidates. Both have no
geometry findings; key confirmation/details and comparison images were
inspected. Later validation-only changes do not affect those rendered states.
Final document/navigation and public-source results are retained in
`.tmp/agent-checkpoints/gen09-source-baseline/checkpoint.md`. The prior
unresolved mixed-process full-shell Qt crash is unchanged and not claimed fixed.

**Consolidated acceptance boundary.** Continue the existing saved-plan -> Setup
-> explicit enrollment/start/reconnect -> return -> fresh model binding and
preparation -> explicit generation -> normal unreviewed Ingest path. Source
Details and later Installation Review now explain source changes along that
path. Full installation backup/recovery, exact active startup/backend/extension
inventory and live generation qualification remain open under GEN-09; the
private alpha has not been rebuilt.

### Guarded startup and recheck — 2026-09-16

Product fit: make the existing Start -> connection readiness -> saved generation
plan route reliable when a port is occupied or startup exceeds the automatic
checking interval. Reuse the canonical runtime manager, shared asynchronous
Setup worker, Dashboard status projection and existing return-to-plan action.
No runtime configuration, process tree, unknown service or user data is adopted.

**Delivered behavior.** Startup now freshly checks the enrolled runtime and
launcher, uses the endpoint currently shown in Setup, tests availability of the
exact IPv4 or IPv6 loopback port without
sending traffic, and serializes launch attempts. A direct launcher handle is
retained in this CollectiGen process across polling timeout, readiness and
manager recreation. Another Start cannot duplicate an active retained launcher.
Changed installation roots do not inherit another root's handle; a changed
endpoint explicitly identifies the retained launcher for the prior endpoint.
The launcher PID is distinguished from a server PID. Unknown handle state fails
closed. Command execution disables cmd AutoRun and rejects batch metacharacters
in the installation path.

Setup retains a parent-owned single-shot timer, stops polling a changed or
disconnected connection, and ends polling on ready, incompatible or attention
states. Timeout and failed checks leave Check Connection and return-to-plan
available. An early launcher exit reports its code. Port refusal starts nothing
and keeps the connection available for review. Opening or closing Setup never
kills the launcher. The closest mature pattern is existing Setup health and
lifecycle recovery: keep the status, consequence and next action beside the
canonical controls, with no new navigation or hidden restart action.

**Authority and limits.** Tests use only synthetic records, loopback socket
fixtures and inert batch files. No installed runtime/API, live configuration,
model, output, image or Local Only material was inspected. Retaining a direct
launcher does not identify descendants or prove their shutdown; handle state
is not durable across application exit. A port availability check cannot reserve
the socket through SwarmUI's later bind, and final filesystem checks are not an
atomic operating-system transaction. Exact startup overrides, full installation
backup/restore and live end-to-end qualification remain open in GEN-09.

**Change-to-check map.** Core runtime startup/health projections and their
direct Setup/Dashboard consumers are covered by focused core and Qt tests;
the existing runtime visual scope covers startup, timeout and Dashboard in
both themes. Saved-plan execution and Ingest contracts are unchanged; retained
evidence from the earlier generation-work ledger remains applicable. The
planner selects 143 modules and smoke/full-checkpoint flags through coarse
shared-page rules; this change does not alter shared shell navigation, themes,
components or unrelated pages. The bounded startup, connection and recovery
checks govern this local checkpoint, with no full-suite claim.

**Verification.** 110 focused runtime, Qt worker and saved-plan checks passed,
including real inert occupied/released IPv4 and IPv6 sockets and an inert batch
under a path containing spaces. Self-review added a regression for two records
sharing an installation after an exited launcher is replaced: the latest root
handle wins over an older record handle. Fifteen roadmap/static UI-language
contracts passed. The isolated runtime visual report
`.tmp/ui-review/gen09-startup-guard-20260916-02/report.json` contains 16 dark/light
views with no geometry findings; startup, timeout and Dashboard images were
inspected for readable state and accessible next actions. Final deterministic
documentation/navigation and public-source results are retained in
`.tmp/agent-checkpoints/gen09-startup-guard/checkpoint.md`. This is focused
evidence, not full-suite, live runtime or distributable qualification. The prior
unresolved mixed-process full-shell Qt crash is unchanged and not claimed fixed.

**Consolidated live boundary.** The existing saved-plan -> Setup -> Start or
Check Connection -> return -> fresh model binding/preparation -> explicit
generation -> verified normal Ingest review remains the milestone acceptance
path. Include a slow startup/recheck and confirm no second launcher appears.
Hardware/model execution and full installation recovery are not established by
synthetic checks; this source checkpoint does not rebuild the private alpha.

### Offline configuration recovery copies — 2026-09-16

Product fit: turn an existing selected-file configuration backup into usable,
verified recovery files without changing the adopted runtime. Reuse the same
archive/manifest authority, Setup maintenance entry, shared cancellable worker,
and explicit preview/create pattern. No live API, actual configuration, model,
image or Local Only data is needed for implementation or automated qualification.

**Delivered:** Configuration Backups > Saved Backups > Prepare Recovery Files
opens the new Recovery Files tab. Choose a private local parent folder or type
an exact new destination, review the archive identity, file roles, byte counts
and fingerprints, then explicitly Create Recovery Copy. Only `settings.fds`,
`backends.fds` and bounded recovery intent/completion evidence are created.
Existing folders are refused; copies are opaque, not parsed or executed. The
preview discloses possible credentials and the risk of synced/shared storage.
No runtime file, connection record, launch flag or original archive is replaced.

Verification works after closing/reopening the dialog and while disconnected:
select the same backup, choose the existing recovery folder and Verify Recovery
Copy. Open Recovery Folder performs fresh verification first. Changed, missing,
redirected, incomplete or mismatched copies cannot receive a verified result.
Cancellation and failures preserve the destination for inspection, and a final
manifest is published only after copies and archive freshness pass verification.
The destination remains visible in the UI after failure so it can be checked.

**Authority limit:** exact byte recovery does not prove active SwarmUI startup
configuration paths or a stopped/exclusive writer. Original-file replacement,
runtime startup and full installation restoration remain unsupported here.
GEN-09's full installation backup and exact unavailable inventory remain open;
GEN-10 deployment/rollback and GEN-11 admission are separate downstream work.

**Consistency and change-to-check map:** use Configuration Backups' existing
preview/create pattern and local progress/Cancel/Close footer. Recovery Files
is a local transaction tab; its source remains the selection in Saved Backups.
Changing either source or destination invalidates the preview. `core/` owns
bounded source/destination validation, no-clobber publication, verification and
failure state; Qt coordinates choices and presents reports without file writes.
Core tests own opaque bytes, offline reopen, stale/collision/redirection,
interruption and tampering. Real Qt-worker tests cover backup creation, changed
original comparison, disconnected recovery creation, reopened verification and
changed-copy refusal while originals stay unchanged.

The initial planner selected 143 modules and broad smoke/full-checkpoint gates
through the backup service's coarse suite mapping. This change adds no storage
schema migration, runtime control, shell navigation, or release artifact. Focused
backup/service/UI consumers, synthetic recovery states in both themes, navigation,
documentation and source-export checks govern this boundary. No full-suite claim.
Retain results in `.tmp/agent-checkpoints/gen09-recovery-copy/`.

**Evidence:** `feature-final.xml` records 58 passing core, real Qt-worker and
adjacent Setup checks. `contracts-final.xml` records 15 passing roadmap and
static product-language checks. Final visual reports at
`.tmp/ui-review/gen09-recovery-copy-20260916-02/report.json` and
`.tmp/ui-review/gen09-backup-regression-20260916-01/report.json` retain 28
dark/light captures with zero geometry findings. The preview, source selection,
incomplete recovery and existing-backup states were visually inspected.
Navigation validation covers 233 targets with zero errors; the four-document
audit reports no broken links. The separate final public-source/export result
is retained in `public-source-final.xml`.

Recovery creation and integration checks ran serially. Early core cancellation
fixture setup cancelled archive pre-verification before folder creation; the
fixture now targets the actual copy phase and proves intent-without-completion.
No production behavior was changed to satisfy that incorrect expectation.
Windows identity/reparse guards detect observed path changes, but do not provide
an atomic guarantee against an adversarial rename between a check and an OS
open/link. This is not full installation restoration or live compatibility proof.
The preceding milestone's mixed-process Qt crash remains unassigned; unrelated
full-shell lifecycle tests were not rerun for this dialog-only change.

**Best steps for testing:** combine this with the existing configuration backup
walkthrough. Select a complete backup, prepare recovery files in a new private
folder and review the exact scope before creating. Reopen while disconnected,
choose that recovery folder and verify it. Expect exact byte copies, an explicit
verified result, unchanged original files, and refusal to reuse an existing
folder as a creation destination. These files are for deliberate recovery review;
the action does not install or restore the runtime.

### Dashboard generation work and continuity — 2026-09-16

Product fit: move from generator readiness to an actual CollectiGen request,
retain its progress and result across workspace visits, and return verified
outputs to normal Ingest. Reuse the canonical generation dialog, shared job
manager, bounded durable receipts and existing Ingest preview. There is no
parallel job store or automatic submission, cancellation or recovery.

**Delivered:** Ready and Busy on the Dashboard open or resume CollectiGen
generation work. Other runtime states retain a Generation Work entry so a stopped
or incompatible runtime does not hide local results. SwarmUI web access remains
an expert action in Setup. All entry points share one window-owned generation
workspace; opening from another page preserves the current draft, job identity,
progress, cancellation and receipt. A new source/model request cannot overwrite
that workspace: it explains that the requested scope was not applied and must
be chosen again after finishing or closing the current workspace.

Close and Escape during submission or active generation hide the dialog while
completion observation continues. Reopening resumes the same workspace. Once
closed after completion, a new workspace reads the existing bounded local
history and presents retained jobs without contacting SwarmUI. Recover Selected
Job remains explicit: reconciliation can stop an uncertain owned server session
when an adapter is supplied. Verified local results can be recovered offline;
unverified outcomes never become Ingest-ready merely by opening history.

**Consistency and check map:** the closest mature workflow is the retained
generation request's Setup round trip. Reuse its window ownership and the
existing dialog command controller, local progress/cancel controls and exact
Ingest transaction. Dashboard adds a destination to its existing state action,
with a local-work fallback while runtime setup is unavailable. No new navigation
hierarchy is introduced. Source preparation remains bounded and duplicate
openings cannot create competing dialogs. Request/resource changes, submission,
recovery and import retain their distinct explicit decisions.

Owned UI paths are `qt_app/pages.py`, `qt_app/main_window.py`,
`qt_app/generation_workflow.py` and `qt_app/generation_dialog.py`. Direct checks
cover Dashboard dispatch, cross-page ownership, close/Escape during work,
retained completion, source-preparation failure and scope preservation. A real
shared-job/executor/Qt synthetic journey generates a fixture result, finishes
while hidden, resumes the same job, reopens offline history, explicitly recovers,
then uses normal Ingest preview and transfer. Exact lineage and unreviewed
Image Knowledge survive the copy; original generated files remain available.
Only the generator transport is simulated. Existing executor tests retain the
uncertain-outcome, cancellation and invalid-output boundaries.

The initial planner selected 173 modules with no unknown paths and an unrelated
AI-tab visual scope through coarse shell/generation rules. The shell change is
one signal connection; shared navigation, layout and theme foundations are
unchanged. Focused direct tests plus full Dashboard and affected dialog captures
in both themes qualify this boundary. Broaden only for an affected failure;
no full-suite claim. Evidence is retained in
`.tmp/agent-checkpoints/gen09-generation-work/` and the dedicated visual run.

**Evidence:** `feature-final-02.xml` records 124 passing direct checks, including
the complete synthetic job/reopen/recovery/Ingest journey. The final
`.tmp/ui-review/gen09-work-20260916-02/report.json` records 16 passing captures
with no geometry issues; Dashboard and active/history/result views were visually
inspected in both themes. Navigation validation reports 231 targets, zero errors.
The four-document audit reports no broken links.

The combined roadmap/design run aborted with a native Qt access violation while
constructing the unchanged Review page in
`test_help_menu_routes_to_each_workspace_and_retains_section_help`
(`qt_app/components.py:188`). Isolating that full-shell test in a separate
process passed; the other 24 contract checks passed separately. Retain this
mixed-process Qt lifecycle limitation: isolation does not establish a root cause
or a crash fix, and the aborted run is not passing evidence. The separate
results are `help-isolated.xml` and `contracts-isolated.xml`.
`public-source-final.xml` retains the final source-export gate independently.

**Best steps for testing:** use the development checkout and an already
configured compatible local runtime. From Dashboard choose Plan or Resume
Generation; review a small supported request, check connection, bind its exact
model, prepare and explicitly submit. Hide the workspace or press Escape while
running, then reopen from Dashboard and confirm the same request/progress.
After completion, send the verified result to Ingest and review the normal copy
preview; confirm it stays unreviewed with generation lineage. Finally close the
completed workspace and reopen Generation Work while the runtime is offline;
select the retained job and explicitly recover its verified local result.
No setup, submission or recovery should happen merely by opening the workspace.

**Acceptance boundary:** this is source-workflow qualification with synthetic
images and transport, not a live hardware/backend claim or a rebuilt alpha.
GEN-09 remains open for full installation backup, exact currently unavailable
inventory and live end-to-end qualification. GEN-10 deployment/rollback and
GEN-11 capacity admission are separate downstream work.

### Health compatibility and memory observations — 2026-09-16

Product fit: understand an enrolled generator's readiness, review an unsupported
API, recheck after correction, and return to the existing saved request. Reuse
the canonical runtime record, the executable adapter's probe, Setup/Dashboard
projection, existing report viewer, background workers and saved-plan return.
There is no second job queue, model substitution, automatic update or capacity
admission policy.

**Delivered:** the adapter distinguishes malformed required API responses and
missing allowlisted generation parameters from stopped/missing local backends
and retryable transport failures. Failed probes revoke prior capabilities before
model inspection/binding. Runtime health independently identifies the enrolled
server before classifying Incompatible; a ready local backend whose API cannot
be checked is Needs attention with a specific review/retry route. No guessed
semantic-version support range is used. Starting, disabled/missing backend,
offline and changed-identity states retain their separate meanings.

Setup and Dashboard share the same compatibility state and read-only review.
The Dashboard's Check Connection uses the existing Setup dispatch. A conclusive
incompatible or unavailable compatibility state ends startup polling and exposes
the review action; rechecking does not implicitly change runtime setup. Recovery
to Ready preserves the saved generation plan's separate exact-model/preflight
requirements. The existing expert SwarmUI action remains available.

Explicit health checks now independently sample global work and bounded memory
use. The saved projection includes only formatted numeric RAM and the first two
GPU memory observations, a remaining-device count and check time. No GPU name,
raw response, configuration or prompt is retained. Unavailable/invalid figures
stay explicit; failed/changed-connection checks clear old measurements rather
than presenting them as current. The UI says these observations do not estimate
request capacity. Recipe estimates and admission remain `GEN-11`.

**BUG-247:** a synthetic pending health probe previously recreated a disconnected
record as Ready and overwrote a changed endpoint. Both regression cases failed
before the fix. Exact original-record and byte-fingerprint checks now discard
stale completion; the newer record or absent record remains authoritative.
This guards concurrent completion without claiming an atomic compare-and-swap
against arbitrary external writes after the final check.

**Consistency and check map:** use the mature read-only installation report for
compatibility review and the existing Local Generation card/actions for status.
`core/generation_execution.py` and direct tests own typed compatibility and
capability revocation; `core/swarm_runtime.py` and direct tests own refresh,
identity, resource validation and stale completion. Setup/Dashboard tests own
review/recheck/startup, shared observations and one existing shell dispatch.
A real adapter+manager+Qt worker synthetic journey exercises incompatibility,
read-only review, corrected API recovery, retained request return, offline clear
and reopened state without runtime writes. Existing generation dialog/workflow
tests cover the connected request boundary. Focused visual captures include the
full Dashboard page plus Setup, read-only review and six states in both themes.

The initial planner selected 175 modules and broad AI-tab/full-checkpoint gates
through coarse page/generation rules. The shell edit only adds one existing
Setup dispatch; navigation foundations, shared layout/theme and other AI tabs
are unchanged. Apply focused evidence and retain no full-suite claim; broaden
only for a demonstrated affected dependency failure. Final results are retained
in `.tmp/agent-checkpoints/gen09-health-review/` and summarized below.

**Evidence:** `feature-final.xml` records **156 passing checks** across the
adapter, runtime manager, Setup/Dashboard, generation dialog and saved-plan
workflow. `contracts-final.xml` records **25 passing roadmap/design-language
checks**. `public-source-final.xml` retains the final public-source/export
regression result. The final planner still selects 175 modules and no unknown
paths; its broad gates are bounded by the map above. No full suite is claimed.

`.tmp/ui-review/gen09-health-20260916-03/report.json` records **30 light/dark
captures and zero geometry findings**, including the full Dashboard at 1500x900,
Setup at 1120x760 and fixed-close compatibility review. Affected captures were
visually inspected. Provenance includes base HEAD `4e99b07d`, source/runner hashes
and application version. Independent review found the unavailable-compatibility
startup retry gap; its corrected terminal transition is covered in the final
feature checks. Navigation validation passes with 228 targets; the backlog gate
passes. No unrelated changes were present.

For the existing consolidated live walkthrough, begin with Dashboard > Check
Connection. Confirm that Setup shows the same readiness, last-check time and
available memory figures. If compatibility is unavailable, use its read-only
review and explicitly recheck after correcting the runtime; do not alter a
working installation just to induce a failure. Continue through the saved plan's
fresh connection/binding/preparation and verified Ingest return. Live output,
performance and comprehension acceptance remains pending.

**Remaining boundary:** no live runtime/user/Local Only data was used. This
Unreleased source milestone retains version `0.99.0-alpha.1`, creates no package,
and does not close `GEN-09`. Complete installation recovery, exact unsupported
startup/backend/extension details and live saved-request-to-Ingest qualification
remain. Keep the existing consolidated live review pending rather than repeating
an intermediate manual gate. The next dependency-safe parent remains `GEN-09`;
fresh deployment/rollback and hardware admission remain `GEN-10` / `GEN-11`.

### Selected configuration backups and resource review — 2026-09-16

Product fit: protect an enrolled generator's explicitly selected configuration
while keeping generation requests, model ownership and recovery boundaries intact.
Reuse the canonical runtime record, existing Setup workspace, read-only report,
shared cancellable worker and verified-write helpers. This C9a / `GEN-09` slice
does not infer actual launch configuration from default folders: SwarmUI supports
`--settings_file`, `--backends_file` and `--data_dir` overrides that its API does
not report reliably.

**Delivered:** Setup > Local Generation > Configuration Backups provides explicit
file choice, exact review, local copy, reopen, verify, compare and verified-folder
open. Both files are opaque (including custom names/non-UTF-8 bytes), capped at
16 MiB each. The preview discloses possible credentials and private local storage
beside the enrollment record. Nothing is uploaded, parsed or restored into a
runtime. Copies contain neither model/image trees nor extensions/runtime files.
Single-file and ancestor redirection/hardlink checks, exact source/enrollment
freshness, exclusive creation, free-space/count limits, no-clobber publication,
read-back and a last-written completion manifest protect the bounded operation.
Cancellation/failure retains an identifiable incomplete archive. Offline/restarted
verification does not need enrollment; comparison requires the same enrollment.
There is no automatic cleanup, live restore or full-installation rollback claim.

Review Installation now adds independently unavailable resource/work sections:
process CPU usage ratio, host RAM, Nvidia GPU memory/temperature/utilization and
fresh global work counts. Units and bounded numeric fields are explicit. Actual
startup config locations, process identity, backend versions and exact extension
activation/revisions remain unavailable. Dashboard health/admission is unchanged.
Contracts were checked against installed SwarmUI source only; no live API,
configuration, models, logs, images or Local Only data was inspected.

**Consistency:** use the existing Model Folders explicit review/commit pattern
and read-only installation viewer. Configuration Backups belongs to Setup's
maintenance row, with per-operation actions in its dialog and a fixed progress,
Cancel and Close footer. Two tabs keep the exact-copy decision separate from
saved-copy inspection. Unlike folder restoration, these opaque files can contain
credentials and unsupported keys, so raw live replacement is deliberately absent.

**Change-to-check map:** new `core/swarm_configuration_backup.py` and its tests
own exact bytes, identities, bounds, fault/cancel and archive validation. New Qt
dialog/tests own explicit review, invalidation, real worker create/reopen/compare/
offline verify, disabled actions and cooperative cancellation. The runtime module
and tests own read-only resource projection; Setup/model-folder UI checks cover
the adjacent controls. Specialized generation captures cover affected themes and
states. Planner, manifest and exported-module imports cover new public-source
dependencies; scoped documentation/navigation checks cover the new entry point.
The initial coarse planner selected 143 modules and a full checkpoint; no shared
storage schema, shell navigation, runtime control or release artifact changed.
Use this focused ledger; broaden only for an observed affected dependency failure.

**Evidence:** `.tmp/agent-checkpoints/gen09-configuration-backup/feature-final.xml`
records **104 passing feature checks**, including real Qt workers and synthetic
source/enrollment mutation during copying. `tooling-reviewed.xml` records **54
passing planner/roadmap/design-language checks**. An initial tooling invocation
named a nonexistent test module and ran no tests; its receipt is retained and
superseded by the corrected invocation. Final public-source/export results are
retained in `public-source-final.xml`; its new isolated import exercises the
backup dialog from the explicit export. No full-suite coverage is claimed.
The final planner selected 154 modules, no unknown paths, and a coarse smoke/full
gate; the bounded change-to-check map above governs this source milestone.

The two final visual reports are
`.tmp/ui-review/gen09-configuration-backups-20260916-02/report.json` and
`.tmp/ui-review/gen09-resource-inventory-20260916-02/report.json`: **22 dark/light
captures, zero geometry findings**, with affected screenshots inspected. Source
and runner provenance, application version `0.99.0-alpha.1` and base HEAD
`f07147ad` are retained in the reports. Visual review corrected a missing Celsius
unit before the final feature run/captures. Navigation validation passes with
224 targets; changed ownership descriptions were reviewed against source.
There was no unrelated dirty work at the milestone boundary.

**Best steps for testing (one later consolidated live review, pending):** in
Setup > Local Generation, Review Installation and confirm available resource
units/unavailable explanations. Open Configuration Backups, choose the actual
settings and backend files for that launch, review their exact scope, create a
copy, close/reopen, then Verify Backup and Compare Originals. Expect exact saved
bytes and unchanged originals; Open Backup Folder requires fresh verification.
Repeat verification while SwarmUI is offline. Combine this with the preceding
saved-plan/model-folder/request-to-Ingest walkthrough, including selective folder
restore. Do not treat selected-file backup as live runtime restoration or full
installation recovery. Synthetic evidence does not establish live compatibility,
performance, output quality or manual acceptance.

Full installation backup, exact backend/extension/version inventory, compatibility
and resource-pressure admission, plus live request-to-Ingest qualification remain
open under `GEN-09`; `GEN-10`/`GEN-11` remain dependent future work. This is an
Unreleased source milestone, with no new distributable/version or publication.

### Read-only installation review — 2026-09-16

Product fit: let users understand the enrolled generator before changing its
setup. The existing `GEN-09` runtime manager supplies one explicit **Review
Installation…** action beside local diagnostics. It reuses the canonical
enrollment and identity guard, background task and read-only log-viewer pattern;
it creates no second configuration authority or installation inventory database.

The report labels live, saved and unavailable values separately.
Only supported, explicitly selected API fields can establish configured paths;
an installation's default Models/Output folders do not establish its current
configuration. Unsupported exact backend versions remain unavailable. Missing,
offline, permission-limited and changed-enrollment states retain an actionable
next step rather than presenting remembered values as a successful live check.
The report is displayed locally and is never saved or uploaded. Unknown fields,
credentials, raw settings/backend parameters, prompts, current model selection
and log contents do not belong in this inventory. No model/output directories
are enumerated, no settings are edited and no runtime action is submitted.

Protocol reference: SwarmUI's [Admin API source](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/src/WebAPI/AdminAPI.cs)
serializes `ListServerSettings` as `settings.paths.value.<field>.value`;
the selected `modelroot`, `outputpath` and `datapath` fields come from its
[settings contract](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/src/Core/Settings.cs).
The [backend API](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/APIRoutes/BackendAPI.md)
supplies backend type, status, enabled/load-model flags and feature names, but
does not establish exact backend versions. The documented local `src/Extensions`
location supplies only immediate folder names, with activation/version explicitly
unverified; redirected directories are refused. Local metadata remains available
offline. Reports cap backend/folder entries and text, disclose truncation, and
preserve partial results when an independent API section is unavailable.
Configuration-file discovery, extension activation/version proof and complete
runtime inventory remain outside this bounded checkpoint.

Change-to-check map: `core/swarm_runtime.py` and its tests own the bounded API
projection, identity/staleness guards and absence of writes. The runtime widget
and its tests own explicit dispatch, offline availability, busy refusal, literal
read-only text and close/reopen behavior. The existing visual harness covers
the new Setup action and populated/offline/unavailable review states in light
and dark, plus the affected existing lifecycle/log layout. The navigation map
adds only these two entry points. The planner selects 139 modules by broad
generation/shell mappings; the justified integration gate is the two runtime
modules and generation-workflow, settings-navigation and Dashboard consumers.
Broaden only for a changed shared interface or failed direct consumer.

Verification: the five affected modules passed **99 tests** in
`.tmp/gen09-review-final-tests.xml`. After final path-preservation and directory-scan
edge fixes, **49 runtime tests** passed in `.tmp/gen09-review-final-core.xml`;
the unchanged **51 UI/consumer tests** are retained (100 distinct tests total).
The inventory harness uses the actual report builder with synthetic
transport and extension folders, not handwritten report examples. Eight light/dark
inventory/Setup views and ten affected runtime/log views passed layout checks;
representative rendered states were inspected for readable labels, scrolling and
fixed Close controls. Reports are under
`.tmp/ui-review/gen09-inventory-verified-20260916/report.json` and
`.tmp/ui-review/gen09-inventory-runtime-final-20260916/report.json`.
Navigation validation passed (5 references, 214 targets); backlog validation
retains 14 open findings without missing status. This is affected-boundary
evidence, not a full-suite, live-runtime or hardware qualification.

The closest mature workflow is **View Local Logs…**: one local background read,
a bounded scrollable plain-text viewer and a fixed Close action. Review/log/open
actions share an inspection row; update/disconnect retain a separate maintenance
row so the new action does not compress unrelated controls. This is an
independently useful read-only slice. Backups, model-path writes and the complete
GEN-09 live request-to-Ingest/restore/disconnect qualification remain open, with
the previously deferred combined runtime review retained.

### Tracked source inventory and update guard — 2026-09-16

Product fit: protect a locally customized generator while preparing an explicit
generation connection. Reuse the canonical SwarmUI manager, adoption preview,
asynchronous Setup task and existing lifecycle guards; preserve user-owned
files, pending-outcome recovery and the separate request-to-Ingest authority.

`GEN-09` now reports clean, modified or unavailable tracked source during
existing-install review. The saved management record retains that aggregate
state, and adoption rechecks the preview without blocking the UI. The Git probe
checks staged and unstaged changes separately, suppresses external diff/text
conversion and filesystem-monitor commands, uses no optional index writes, and
discards command output. It does not enumerate untracked files or collect their
names, configuration values, model/output inventory or credentials. Missing
Git, an unverified checkout, errors and timeouts are unavailable, never clean.

An update rechecks source after the fresh server-wide work probe. Modified or
unavailable source refuses the request before saving pending intent or sending
an update. Stop/restart retain their existing authority. This is a bounded
tracked-source guard, not a backup, rollback or full configuration/extension
inventory. The runtime can still change after the check; no atomic filesystem
or server lock is claimed. Exact live update qualification remains open.

Change-to-check map: `core/swarm_runtime.py` owns inventory/adoption/update
checks; `qt_app/swarm_runtime_widget.py` presents the state and queues adoption;
their two test modules exercise source states, refusal and asynchronous UI
dispatch. `tools/generation_visual.py --adoption-only` covers the actual preview
wording in light/dark clean, modified and unavailable states. The planner's 139
modules/full-checkpoint fallback arise from broad mappings. Use the two runtime
modules plus generation-workflow, settings-navigation and Dashboard consumer
checks; broaden only for a failed direct consumer or changed shared interface.
The closest existing pattern is the same Setup adoption confirmation: Cancel
remains the default and enrollment stays separate from update permission.

Final evidence: **90 integrated tests pass** in
`.tmp/gen09-source-final-tests.xml`, covering the two runtime modules plus
generation workflow, settings navigation and Dashboard. Disposable Git fixtures
prove staged/unstaged changes, a worktree restored to HEAD with a still-modified
index, tracked versus untracked submodule changes, missing/error/timeout state,
repository redirects, refused content-conversion filters and stale adoption.
Fake runtime responses cover changes during the fresh global-work/source probes
with no update intent or send. The earlier 38/43 core and 47 consumer passes are
superseded where rerun, not added to the final total.

All **six light/dark adoption captures pass** with source/runner provenance in
`.tmp/ui-review/gen09-source-20260916-final/report.json`; modified/unavailable
previews were visually inspected for wrapping, readable scope and visible
Yes/Cancel with Cancel as default. Document links/structure, the strict backlog
status gate, exact 14-ID walkthrough coverage and whitespace are checked at
handoff. No public entry point or ownership relationship moved, so no navigation
map rewrite is needed. This is a local source checkpoint, not a runnable release;
the application version is unchanged.

Each silent Git call has a five-second timeout. Top-level worktree pointer-file
layouts and configured local content-conversion filters are deliberately
unavailable in this bounded implementation. Their presence does not prevent
enrollment, start, stop or restart; it prevents a CollectiGen update until source
can be verified. Full customized-installation/configuration and backup support
remain GEN-09/GEN-10 work.

The parallel documentation slice consolidates all 14 open findings into the
[current acceptance walkthrough](WORKFLOW_CLARITY_VERIFICATION.md#consolidated-acceptance-walkthrough--2026-09-16).
Its check map is ID coverage, current labels and links; old synthetic evidence
is retained rather than presented as a fresh manual pass. The user-deferred
GEN-09 live review remains one later session, including a customized checkout,
clean update, unchanged user files, saved request, Ingest return and disconnect.

### Runtime lifecycle and diagnostics — 2026-09-16

The dependency-ready continuation is C9a / `GEN-09`, following the recorded
provisional acceptance of the current flows. This coherent milestone adds idle
runtime control and recovery diagnostics; configuration inventory and backup
remain the next `GEN-09` implementation boundary. Neither `GEN-09` nor `GEN-10`
is complete.

Product fit: users can manage and diagnose the enrolled generator while their
saved generation request remains available. The existing runtime record,
loopback transport, background worker and Setup return are reused; models,
outputs, source evidence and configuration remain under their existing owners.

**Delivered behavior.** Setup offers Stop SwarmUI, Restart SwarmUI and View
Local Logs. Stop and restart require confirmation; restart requests a rebuild
of current code with no server, extension or backend update targets. All three
lifecycle writes, including Update, require a matching enrolled server identity
and fresh complete nonnegative integer server-wide work counters. Busy or unknown
work blocks the action. Older/unsupported global-status APIs fail closed rather
than falling back to an empty new-session queue. `BUG-244` records the corrected
stale/session-local update gate.

The canonical record retains intent before submission. An acknowledged request
is not reported as completed shutdown/restart, and a lost response never causes
automatic replay. Check Connection explicitly reconciles current health before
another action. Changed server identity requires Use Existing SwarmUI review;
the old identity/version/backend facts are preserved until that review. A
changed or disconnected record during the operation is not silently recreated.
No process-ID guessing or process killing is used.

Logs are fetched only after View Local Logs, displayed as bounded plain text in
a resizable read-only window, and never copied into the runtime record or sent
to a paste service. The local transport caps the response at 8 MiB; display is
limited to 100 entries per information/error/warning category, 2,000 characters
per message and 120,000 characters total. Logs can contain private paths/prompts;
the UI states that consequence before the displayed content. These tests use
fabricated messages exclusively.

**Protocol basis.** Official [SwarmUI Admin API documentation](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/APIRoutes/AdminAPI.md),
reviewed 2026-09-16, defines `GetGlobalStatus`, `ShutdownServer`,
`UpdateAndRestart` and `ListRecentLogMessages`. The global-status route is marked
non-final. Exact runtime compatibility remains a live qualification gate.

**Change-to-check and consistency review.** Owned executable paths are
`core/swarm_runtime.py`, `qt_app/swarm_runtime_widget.py`, their two existing test
modules and `tools/generation_visual.py`. Immediate consumers are Setup,
Dashboard snapshot projection and saved-generation-plan return. The test planner
selects 139 modules and a full-checkpoint fallback through broad shell/tooling
rules; the justified checks are the two runtime modules plus generation workflow,
settings navigation and Dashboard tests, with the affected runtime visual scope.
No shell or shared component implementation changed. The closest mature pattern
is the existing Setup runtime adoption/confirmation and saved-plan return:
controls remain beside their operation, long diagnostics scroll, Close remains
fixed, and busy/unknown/pending states disable actions. Splitting lifecycle and
maintenance into two short rows preserves width without adding navigation.

**Evidence.** All 73 focused tests pass in 2.16 seconds:
`tests/test_swarm_runtime.py`, `tests/test_swarm_runtime_ui.py`,
`tests/test_generation_workflow.py`, `tests/test_settings_navigation.py` and
`tests/test_dashboard.py`; retained result:
`.tmp/gen09-lifecycle-tests-final.xml`. The 10 affected light/dark runtime/log
captures pass with no geometry issues and were visually inspected:
`.tmp/ui-review/gen09-lifecycle-20260916-final/report.json`. The report retains
the source/runner fingerprints, environment and base revision `391ee944`.
Navigation validation passes (212 targets), backlog status passes, and the
updated roadmap remains unchecked. Documentation structure and whitespace
are checked separately at handoff. The initial focused run retained two fixture-expectation failures
(inconsistent synthetic server identity and a message substring), with 65 passes;
both were corrected without relaxing the production guard.

The user authorized this local milestone commit after the implementation
handoff. `BUG-244` is resolved; broader feature and live qualification gates
remain open. Concurrent usage-continuity edits to
`AGENTS.md`, `docs/CODEX_EXECUTION_POLICY.md`, `docs/CODEX_TASK_TEMPLATE.md` and
the separate roadmap policy paragraph are unrelated and preserved. Those
document changes do not alter the tested runtime/UI inputs or broaden this
candidate's verification scope; their separate checkpoint is `89f417ee`.

**Remaining and consolidated review.** The user deferred deeper testing until
features are closer to completion; retain one later GEN-09 session covering
idle stop/start/restart, busy refusal across sessions, unknown/lost replies,
logs, unchanged models/outputs, saved-plan return, complete image-to-Ingest and
non-destructive disconnect. No live profile/installation/logs were inspected or
mutated for this milestone. The separate status and mutation APIs cannot prevent
a different client from submitting work in the intervening instant; exclusive
runtime use and an exact live qualification remain necessary. Baseline backup,
configuration/extensions/local changes and model-path round trip, compatibility
and resource-pressure coverage remain open before the parent can be checked.

### Saved-request Setup return — 2026-09-16

The user provisionally accepted the current flows and deferred deeper testing
until features are closer to completion. This permits the bounded `GEN-09`
continuation without closing its parent or earlier feature gates.

Product fit: a blocked generation request can reach local generator setup and
return without re-entering prompts, settings, resources or image context. Reuse
the canonical `GenerationPlan` save/read-back path, shared I/O jobs, Setup's
SwarmUI manager and the existing source-current guard and readiness services.
No new request store, runtime manager, job queue or implicit execution is added.

**Delivered:** Local Connection offers **Save Plan and Open Setup…**. Cancelling,
failed/stale writes, pending Advanced edits or edits during the save keep the
request open. A successful exact save opens Setup's Local Generation section;
**Return to Generation Plan** restores the same dialog and original workspace.
Only one plan can wait in Setup; reopening generation returns to it. A missing
or unreadable management record does not lose the plan. The saved file also
uses the existing Load Plan route after restart; image-origin execution still
requires re-establishing the source's current identity under existing rules.

Returning preserves exact source/request evidence, model choices and deliberate
review decisions. It adopts only the configured loopback endpoint and clears
the old connection, exact-file binding and prepared request. Offline readiness
is recalculated; Check Local Connection, Bind Exact Local Model and Prepare
Reviewed Request remain explicit. Navigation never probes, downloads, starts a
server or submits a job. Active work cannot leave through this action. Setup's
existing separately confirmed controls retain their original authority.

**Consistency:** the closest mature pattern is collection-goal cancellation
returning to the same collection, combined with existing Save Plan and Setup
commands. Setup owns runtime actions; the generation dialog owns its request.
The save-and-leave action and Setup return sit at the right of their own
sections, with keyboard focus restored to the next connection check. The
explicit save is needed for restart recovery, rather than an additional store.

**Change-to-check map:** `qt_app/generation_dialog.py` owns exact save and
renewed readiness; `qt_app/generation_workflow.py` owns existing Setup routing
and dialog lifetime; `qt_app/swarm_runtime_widget.py` owns the visible return.
Their three focused test modules cover saved bytes, cancel/failure/edit-during-
save, active-work refusal, endpoint choice, repeated return and hidden-close
cleanup. `tests/test_generation_planning.py` covers the unchanged serialization
and source authority. `tools/generation_visual.py` adds isolated return states
in light/dark themes. The planner selects 137 modules through coarse generation,
shell and tooling rules; this local route does not change shell navigation,
runtime APIs, storage schema or shared components, so use focused evidence.
Broaden only for an observed shared-shell failure or a change to those owners.

Evidence: `.tmp/gen09-setup-return-20260916/`. The initial focused run retains
84 passes and four failures: acknowledgement clearing altered the exact plan,
and hidden-dialog close did not emit `finished`. Preserving the saved review
decision and explicitly detaching on close correct those paths. Independent
review additionally identified edits during asynchronous saving; the new guard
refuses the handoff and requests another save while preserving both versions.
`reviewed.xml` records 51 passing UI/workflow checks, alongside the unchanged
38 planning passes in `focused.xml`. Later final receipts supersede affected
checks without double-counting.

The first visual run failed because the synthetic Setup window took focus;
restoring the generation window in the harness corrected that fixture. Visual
inspection also moved the new action from Review to its intended Local
Connection home. `final.xml` records 64 passing UI/workflow and wording checks;
with the 38 unchanged planning passes, this is **102 distinct passing checks**.
`visual-reviewed/report.json` records **21 captures and zero geometry findings**,
with source/runner/version provenance. The four affected return/Setup captures
were visually inspected across light/dark themes. The five-document audit,
navigation map (209 targets, zero errors) and `git diff --check` pass.
Independent review confirmed both save defects corrected and found no further
material callback/lifecycle issue. Final evidence supersedes affected earlier
receipts; initial failures remain retained. This is focused synthetic evidence,
not a full suite, live runtime exercise or human-comprehension measurement.

**Remaining:** this slice is not a complete `GEN-09` control plane, live server
qualification or release. Exact inventory/backup, managed model paths,
stop/restart/logs, compatibility/resource-pressure states and the full live
request-to-Ingest journey remain. The user deferred manual review; retain a
later check of save → Setup → return → explicit readiness without repeating the
earlier clarity walkthrough now. The user's subsequent **commit** instruction
authorizes one local source milestone containing this slice and its planning,
verification and navigation documentation. Live actions, packaging and publication
remain outside that authorization; the application version is unchanged.

SwarmUI currently exposes image and video models through its generation stack,
but that is reusable infrastructure rather than blanket CollectiGen support.
`VID-02` or later video adapters may reuse the `GEN-09`/`GEN-10` runtime,
model-path, process, capability and job services only after an exact runtime/model/workflow
proves temporal request mapping, inputs, progress/cancellation, output retrieval,
Metadata, lineage, recovery and machine behavior. Image qualification does not
qualify video. Goal-first repeatable recipes remain owned by `GEN-08`/`MOD-02`:
they may use detected hardware and measurements to recommend a feasible
configuration while preserving full advanced payload visibility and avoiding
unsupported best-quality claims.

The control-plane value also includes preventing avoidable resource failures.
Admission combines exact request resources and dimensions/frame count with
precision/offload settings, live backend state, applicable measurements and
competing coordinated work. Beginner recipes use a measured safe envelope;
risky requests receive an explainable safer-settings diff, advanced overrides
remain explicit, and known unsupported or machine-destabilizing combinations
fail before submission. CollectiGen never silently degrades or automatically
retries altered settings. Out-of-memory/backend recovery retains the exact
request, diagnostics, uncertain-job state and partial-output evidence before it
offers a deliberate lower-memory retry.

Dashboard visibility is a projection of the same managed-runtime record. It
shows connection/backend health, exact versions, active work and pending-update
state, then routes Setup, start, job, reconnect, repair, compatibility, update
and logs actions to their existing owners. A clean compatible update may use a
single concise confirmation, but discovery never triggers installation and an
active job, local modifications, uncertain compatibility or weak rollback must
hold the update for detailed review. Completion requires post-update API,
backend and capability probes; failure keeps the prior version recoverable.

## Typed rectangular regional prompts — 2026-09-17

The SDXL first-pass adapter accepts an optional versioned rectangular prompt
specification from the canonical plan. Up to two non-overlapping, canvas-bound
rectangles are validated in `core/generation_regions.py`; unknown fields,
unsupported text markup and stale canvases fail before submission. Only its
renderer may add native `<region:...>` syntax after the literal-prompt guard.
The exact selected model must be SDXL, the managed Comfy backend must expose
`globalregionfactor`, and capability/source-contract fingerprints are retained.
This bounded extension admits new images and faithful final resizing; it rejects
Remix, Reference Only/ControlNet and generative refinement combinations.

The reviewed native source is Swarm
`d8be0f949b602495616d15574b7b8a9504e4b711`: `PromptRegion.cs` and
`WorkflowGenerator.CreateConditioning` build rectangular conditioning masks.
Global/region blend is explicitly fixed at 0.5; the native parameter's `IgnoreIf`
rule can omit that default from returned metadata. Exact prompt, region digest,
job/request identities and complete bound model set must still match. Alternate
factor values or changed native text cannot verify. The editor uses canvas-aspect
geometry and explicit rebase/remove recovery after size changes.

No extra model is acquired and no semantic segmentation is implied. Static native
source and synthetic round trips establish the bounded translation contract;
live placement quality remains unverified. Independent identity/style control
requires a separate resource-qualified adapter and is not inferred from general
Reference Only inputs. See the [implementation ledger](GENERATION_EXPLORATION_IMPLEMENTATION.md#resource-costs-comparison-grids-and-regional-prompts--2026-09-17).

## Earlier GEN-01 through GEN-04 verification evidence

- Eight dedicated fixture/adapter tests cover sanitization, exact raw retention, every resource role, staged inputs, graph traversal, nested unknown-field round trips, and all five loss statuses.
- The focused generation selection passes 12 tests, including the pre-existing metadata and Image Knowledge compatibility cases.
- The complete automated suite passes 102 tests. No Qt layout or lifecycle code changed, so a visual matrix was not required for this core/schema batch.
- `git diff --check` reports no whitespace errors. User review and explicit checkpoint approval were received after the implementation and verification report.

Official format and execution references reviewed for this contract: [SwarmUI repository](https://github.com/mcmonkeyprojects/SwarmUI), [SwarmUI API](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/API.md), [Stable Diffusion WebUI Forge repository](https://github.com/lllyasviel/stable-diffusion-webui-forge), [SD.Next parameters](https://github.com/vladmandic/sdnext/wiki/Parameters), [ComfyUI workflow specification](https://docs.comfy.org/specs/workflow_json), [ComfyUI local server routes](https://docs.comfy.org/development/comfyui-server/comms_routes), and [Civitai REST API reference](https://github.com/civitai/civitai/wiki/REST-API-Reference).
