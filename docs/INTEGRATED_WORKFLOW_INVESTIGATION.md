# Integrated workflow clarity investigation

**Owner:** `UI-06`, with presentation implementation under ongoing `UX-01` in
[ROADMAP.md](ROADMAP.md). **Review dates:** 2026-09-15 and 2026-09-16.
**Status:** Bounded clarity direction approved by the user on 2026-09-15;
production presentation candidate implemented under ongoing `UX-01`. The
2026-09-17 research continuation below is a proposal, not implemented behavior
or acceptance of the broader `UI-06` investigation.

## Problem and product fit

The user attempted the current workflow tests but could not clearly understand
what they were doing or selecting. Automated layout and service checks do not
establish that these workflows are understandable. The remaining feature
reviews stay open; the next review should assess a clearer complete journey,
not repeat the same checklist over unchanged confusing controls.

Product fit: connect selected images and concepts to reviewed training,
generation and resizing plans using the existing selection, resource registry,
guidance, plan, job and recovery services. Make scope and consequences visible
while preserving exact source evidence, deliberate execution and Ingest return.

## Current entry points and authority

The collection-first continuation changes the primary training route. Current
Dataset command homes are:

| Group | Commands | Existing owner |
| --- | --- | --- |
| Training | Training Collections; Add to Collection; Resume Training Draft; Review Caption Rules | Dataset controller, concept groups, training draft/plan/package services |
| Generate | Use Image Settings; Open Generate | Selected-image settings handoff and canonical resumable Generate workspace |

These are alternative entry points, not mandatory sequential steps. Build Training
Data belongs to the selected collection and uses its full saved membership. The old
**Prepare for training** and **Generate images** widgets still provide handler
and state bindings but are removed from visible tabs by
`qt_app/workspace_commands.py`. A prototype must retain current ribbon routing.

- `core/concept_groups.py`: explicit memberships and frozen plan handoff.
- `core/model_selection.py` and the resource registry: exact chosen resource;
  role, family, installed identity, compatibility and readiness stay separate.
- `core/generation_planning.py`: source evidence and revised neutral request.
- `qt_app/generation_dialog.py`: guidance, resource selection, changes/loss,
  advanced request, deliberate execution, recovery and Ingest return.
- Training candidate dialogs and services: exact selected/matching scope,
  caption preview, frozen draft, package and separately admitted execution.
- Resolution policy/derivative services: pixel dimensions, protected originals,
  preview, operation recovery and normal Ingest handoff.

## Primary-source comparison

The sources below were reviewed on 2026-09-15 from their current default-branch
documentation. Branch URLs are mutable; this is dated design evidence, not an
exact runtime compatibility qualification or an installation test.

| Source | Useful pattern | CollectiGen interpretation and failure to avoid |
| --- | --- | --- |
| [SwarmUI overview](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Why%20Use%20Swarm.md) and [generation API](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/APIRoutes/T2IAPI.md) | Friendly generation controls, grouped parameters, progress previews and output events | Keep exact payload and result identity attached to the saved request; expert access must not require routine prompt/model re-entry in SwarmUI. Installation remains separately confirmed. |
| [OneTrainer Quick Start](https://github.com/Nerogar/OneTrainer/blob/master/docs/QuickStartGuide.md) | Presets followed by editable settings; concepts and prompt sources; run workspace for samples/backups | Present reusable recommendations over CollectiGen's own frozen plans. Trainer workspace files do not become a second concept, result or recovery authority. |
| [kohya_ss README](https://github.com/bmaltais/kohya_ss/blob/master/README.md) | Saved configuration and path defaults reduce repeated setup | Import/export through versioned adapters with explicit loss and readiness. Headless or overwrite options do not authorize unattended changes. |

## Proposed interaction contract

Every plan starts with five plain-language answers:

1. **Using:** which exact images or concept snapshot, with count and inspectable
   membership; selected versus all matching images is an explicit choice.
2. **Model:** the committed friendly name and role, plus a separate pending
   choice in the picker. **Use Model** applies it; Cancel preserves the current
   model. Exact identity, location and compatibility remain inspectable.
3. **Result:** what will be created or changed, how many outputs, destination,
   original preservation and review state. Resizing is not generation.
4. **Ready or blocked:** the specific missing requirement and its recovery
   action, preserving the draft while visiting Setup or Models.
5. **Next:** one primary step whose label describes its consequence. Planning,
   saving and choosing a model never launch a job.

Beginner and expert views present the same plan object. Expert disclosure shows
all supported settings, exact request/export, provenance, loss, override diff
and restore-to-recommendation. Switching the view must not replace the plan,
selection, model or settings. No new catalog, prompt store, concept store,
job queue or results gallery is proposed.

```mermaid
flowchart LR
  A[Dataset ribbon or image action] --> B[Scope and intended result]
  B --> C[Model and recommendation]
  C --> D[Review exact changes and readiness]
  D -->|Blocked| E[Existing Setup or Models]
  E -->|Return with draft| D
  D -->|Explicit launch| F[Existing job and recovery]
  F --> G[Verified result]
  G --> H[Ingest: unreviewed with lineage]
  D --> I[Save draft or neutral export]
```

The training route ends at a frozen plan/package and its existing separately
admitted training run. Generated model outputs register in the model registry;
they are not image Ingest items. Subsequent generated images return to Ingest.

## Image-origin choices

| Goal | Meaning | Current disposition |
| --- | --- | --- |
| Resize / faithful upscale | Change pixel dimensions through the admitted resize adapter; preserve the original | Reuse `AI-02`; clearly identify method and output dimensions. |
| Restore detail | A model may invent or alter detail | `EDIT-02` investigation; do not offer as an already-qualified action. |
| Close variation | Generate a new image related to the source | Plan under `GEN-08`; execution requires an admitted input/strength adapter. |
| Substantial transformation | Change content according to an explicit goal | Separate `EDIT-02`/`GEN-11` admission; no generic quality-level slider. |

## Review and implementation disposition

- **Approved implement under UX-01:** persistent scope/result summary, visible
  committed/pending resource choice, a clear plan-local next action and draft
  return context. First qualify the shared pattern, then use it in each existing
  dialog; this is not approval to replace the whole application shell.
- **Retain:** current Training/Generate ribbon ownership and shared model picker.
- **Narrow:** beginner recipes to exact admitted resource/adapter combinations;
  preserve unavailable states instead of recommending unsupported execution.
- **Reject:** separate expert data models, duplicated catalogs, hidden resource
  substitution, automatic launch on selection and result promotion past Ingest.
- **Existing feature owners:** `GEN-09` saved-request return and runtime controls,
  `GEN-10` installation/update recovery, `GEN-11` hardware admission, `EDIT-01`
  general derivative recovery, `EDIT-02` restoration/transformation qualification.

The disposable synthetic prototype is at
`.tmp/c2a-completion-20260915/ui06/index.html`; its companion `QA.md` records the
review boundary. Browser checks observed model cancel/apply, retained model and
30-step override after switching to beginner view, Setup return retaining the
blocked request, frozen-concept Training Drafts destination, and Lanczos
2048 x 1365 output returning to Ingest unreviewed. No browser script errors
were logged during those interactions. Layout was inspected at 1920 x 1040
and 1280 x 900 with no document-level horizontal overflow.

Final preview corrections remove unrelated controls, label simulated outcomes,
and replace the Setup alert with an inline note. A rendering loop in that final
preview revision was corrected by guarding unchanged text updates; both scripts
pass syntax checks, but the stalled browser connection prevented final browser
re-verification. Do not treat that revision as browser-qualified. Full keyboard,
novice timing, restore-to-recommendation, large-library UI and production
workflow acceptance remain open. No real jobs or user-library data were used.

The user approved making the concrete clarity pass the next implementation
milestone before repeating feature acceptance. That decision supersedes the
earlier ordering hold for these bounded presentation changes. The production
candidate uses the existing Qt dialogs and a passive shared summary, not the
disposable HTML prototype. Its separate [verification ledger](WORKFLOW_CLARITY_VERIFICATION.md)
records affected tests, captured states and the consolidated user walkthrough.
Specific confusing screens remain triage input. Feature acceptance and remaining
investigation measurements stay open; approval does not claim those completed.

## Current journey audit — 2026-09-16

The next dependency-safe chunk is the existing approved clarity continuation,
after the automated C2a candidate. Other feature acceptance and current-source
packaging still require user review. This audit uses current production controls
and synthetic fixtures; the earlier disposable prototype is historical evidence.

| Journey | Current route and decisions | Retained authority and recovery |
| --- | --- | --- |
| Beginner training | Dataset → Training Collections → select a saved collection → Build Training Data → review goal/profile/intended output → candidate review → save a draft | The entire saved collection is frozen; unrelated Dataset selection is not substituted. Cancelling the goal returns to the same collection with Build focused. Training is a separate deliberate action. |
| Expert training | Same goal and scope → Models & Guidance → preview → expert settings and reason → Restore Recommendation or explicitly use settings → same candidate review | Guidance restoration is already implemented and tested. Candidate inclusion overrides have their own Use Recommendation action. Neither implies that all package settings can be reset from Configure Training Handoff. |
| Beginner generation | Selected image or new goal → prompts/model → Show Next Step → connection/binding → review → preflight | Six synthetic next-step states focus the appropriate existing control without executing it. Missing connection/model requirements stay visible; this audit does not enroll or start a runtime. |
| Expert generation | Same request → Show Expert Settings or Advanced → deliberate change → review exact diff → save/load or export | Zero, unspecified and out-of-range saved sampling values survive unrelated edits. Only edited fields change; immutable source evidence stays intact. Unknown or unsupported settings still require adapter preflight. |

**Observed interaction counts:** the generation keyboard regression exercises six
next-step activations (connection check, model binding, review acknowledgement,
preflight, submission and Ingest handoff), with zero activations of those target
actions and zero plan changes caused by navigation. The collection return test
exercises cancel and retry without reselecting the collection or re-entering its
saved membership. These are controlled action counts, not a timed novice study,
whole-journey click minimum, or evidence that runtime setup needs no user input.

**Disposition:** implement the bounded `BUG-234` request-preservation and
`BUG-235` collection-return corrections under `UX-01` and their existing feature
owners. Retain the same canonical plans, shared model picker, explicit execution
and Ingest return. Narrow this candidate to current planning and review; no new
trainer, runtime management or recommendation authority is introduced.

**Remaining UI-06 boundaries:** novice/expert comprehension and human
time-to-reviewable-plan remain unmeasured. Large-library behavior retains the
existing collection bounds and C2a evidence, without a new complete journey-scale
claim. The configuration-wide restoration gap is now implemented as the
[saved-recommendation continuation](WORKFLOW_CLARITY_VERIFICATION.md#saved-training-recommendation--2026-09-16)
under `UI-06` / `UX-01`: Configure Training Handoff previews the exact saved,
versioned settings before restoring its local draft. Fresh machine/model advice
remains a separate Models & Guidance decision. Normal-app comprehension remains
open; the earlier guidance-preview restoration alone did not satisfy this gap.
`GEN-09` continues to own
saved-request return through runtime setup. These are explicit remaining parent
criteria, not failures hidden by the current focused checks.

The [current verification and single walkthrough](WORKFLOW_CLARITY_VERIFICATION.md#journey-preservation-continuation--2026-09-16)
separates automated correction evidence from the remaining user review. `UI-06`
and the affected feature parents remain unchecked.

## Model-aware Generate and AI Setup research — 2026-09-17

**Scope and evidence:** source-only comparison against CollectiGen `a2a20e26`,
installed SwarmUI source `d8be0f949b602495616d15574b7b8a9504e4b711`
(2026-09-16), and the official sources linked below, reviewed 2026-09-17.
Forge Neo is a separate fork, not proof of the user's installed Forge version.
Mutable upstream documentation is design evidence, not local execution proof.
No user model files, library, prompts, profiles or Local Only data were inspected;
no live hash lookup, downloads or generation were performed.

Product fit: make image analysis, model selection and image creation understandable
through shared Setup, Models, guidance, prompt editing, plan, job and recovery
services. Keep exact evidence and user overrides, and return new image outputs
to Ingest unreviewed with lineage. The closest mature patterns are the existing
Models cards/selector, image tag editor, Setup navigator and Ingest handoff.

### Findings from other tools and current implementation

| Evidence | Useful pattern and proposed application |
| --- | --- |
| [A1111 features](https://github.com/AUTOMATIC1111/stable-diffusion-webui/wiki/Features) | Extra-network cards, masked editing with crop context, and a separate high-resolution refinement stage suggest a connected model browser, Paint Area remix, and explicit upscale method. A pixel-preserving outside-mask contract must be qualified separately. |
| [Forge's multi-component selector](https://github.com/lllyasviel/stable-diffusion-webui-forge/discussions/1050) and [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/blob/neo/README.md) | Make VAE/text-encoder components understandable as part of a model setup. Reusable presets can hold settings and selected components; their applicability must still be checked when the model changes. |
| [Swarm model support](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Model%20Support.md) and [model APIs](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/APIRoutes/ModelsAPI.md) | Architecture, compatibility class, preferred dimensions, titles, triggers and usage hints make selection more useful. CollectiGen should distinguish reported compatibility from a qualified adapter instead of treating a family label as proof. |
| [Swarm prompt syntax](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Features/Prompt%20Syntax.md) and [autocompletions](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Features/Autocompletions.md) | Combine searchable prompt chips, prose, trigger suggestions and reusable prompt fragments. Preserve both authored and resolved prompts when wildcards/presets expand; do not make prompt text into confirmed Image Knowledge. |

Current-source audit:

| Foundation already present | Gap to address |
| --- | --- |
| `core/model_resource_registry.py`, `core/model_selection.py`, `qt_app/model_selector_dialog.py`: exact full-file identities, role declarations, folders/cards, favorites/recent and family filtering | Family declarations are flat strings, with exact case-insensitive filtering. Add architecture, derivative/variant and packaging facets plus role-specific compatibility; unknown stays distinct from incompatible. |
| `core/model_workflow_guidance.py`, `data/model_workflow_baseline.json`: versioned recipes, explicit companion bindings, user overrides and restore recommendation | Anima Base companions are catalogued but not assessed; the checked-in baseline has no Flux recipe. Add qualified variant-specific setup recipes and reviewable companion resolution, not guessed defaults. |
| `core/model_provider_evidence.py`, `core/model_workspace.py`, `qt_app/model_workspace_dialog.py`: explicit full-SHA Civitai lookup, unique file-hash matching, cached attributed evidence and manual attachment | Add an action on a selected registered model that pre-fills its identity. Cards do not yet integrate provider artwork or normalized settings recommendations; current provider parsing deliberately downloads no images. |
| `core/generation_execution.py`: admitted local SD1/SDXL checkpoint execution | Selected external VAEs, LoRAs and other companions are rejected. Anima/Flux, image-to-image, masked editing and generative upscale require adapter work and their own qualification. Browsing support must not advertise these as executable. |
| `qt_app/pages.py`: separate tag/description settings and Components & Downloads → Local Generation | The broad “Installed AI Status” summary covers tags/descriptions only. “AI Tag Models and Generation” and generic runtime wording confuse analysis with image creation. Present readiness by purpose. |

### Proposed model organization and recommendations

Keep **Models, LoRAs, VAEs** as the first browser scope, with encoders disclosed
when a chosen model requires them. Offer virtual family collections such as
SDXL, Flux.1, Flux.2 and Anima, alongside the existing folder view. These browser
collections are filters over registered locations; the designated family
destinations below govern new acquisitions without copying existing files.
Retain derivative labels, such as Illustrious, separately from architecture;
retain task, variant, quantization and bundled-versus-split packaging separately.

Default additions to **Compatible with this model**, with visible **Show all**
and **Compatibility unknown** choices. Compatibility needs a role-specific rule,
not identical family text: a shared VAE may serve multiple architectures while
a LoRA can depend on a particular backbone or variant. Display provider claims,
local corrections and qualified support distinctly.

Selecting a model should show a **Recommended setup**: main model, VAE, text
encoder(s), dimensions and suggested sampling values. Each component is **Built
in**, **Selected**, **Missing**, or **Not assessed**. Auto-fill only an unambiguous
verified installed resource admitted by the exact recipe/adapter. Explain a
missing component and link to the existing acquisition workflow; selection must
not initiate a download. Preserve deliberate overrides, show changes on model
switch, and offer Restore Recommendation. An incompatible pinned override needs
resolution rather than silent replacement. Save exact resources and recipe
version with the request.

“Best settings” should mean an appropriate starting recipe with evidence, not a
universal family preset. The [Anima creator card](https://huggingface.co/circlestone-labs/Anima)
specifies Qwen3 0.6B Base and Qwen-Image VAE, but distinguishes Base/Aesthetic
from Turbo: its Base guidance uses 30–50 steps and CFG 4–5, while Turbo uses
8–12 steps and CFG 1. The [official ComfyUI Flux.1 tutorial](https://docs.comfy.org/tutorials/flux/flux-1-text-to-image)
distinguishes split components from packaged checkpoints. This is why companion
requirements and sampling defaults must follow the exact variant and packaging.
Hard compatibility requirements constrain user choices; soft creator advice,
user preferences and hardware fit remain separate. Successful execution alone
does not demonstrate output quality.

### Hash-based Civitai enrichment

SwarmUI's model metadata editor obtains a hash, finds a Civitai version, and
offers model metadata. See its [model browser implementation](https://github.com/mcmonkeyprojects/SwarmUI/blob/d8be0f949b602495616d15574b7b8a9504e4b711/src/wwwroot/js/genpage/gentab/models.js).
Its tensor hash is not the registry's whole-file SHA-256; preserve that distinction
rather than substituting shortened/tensor hashes as exact file authority.

CollectiGen already has the stronger full-file lookup foundation. Proposed flow:

1. **Find metadata on Civitai** on a selected model uses its existing verified
   full-file identity and explains the optional outbound lookup. An explicit
   opt-in can cover a bounded selection or future refresh policy; do not silently
   send every discovered model hash. No model file upload is required.
2. Match the returned file's full SHA-256, retaining model/version/file identity,
   source and retrieval date. A filename or short hash is not sufficient.
3. Preview title, author, base-model claim, trigger words, description and terms.
   Keep user corrections separate. Provider information must not rewrite model
   bytes or promote a claim into tested compatibility.
4. Cache locally for offline browsing. Preserve useful cached evidence on no
   match, changed listings or service failure. Any bulk refresh is bounded,
   cancellable and reports unmatched entries individually.
5. Treat artwork as separately opted-in remote content subject to existing
   content controls. Treat sample-image parameters as examples, not authoritative
   recommended settings. Trigger words become selectable prompt suggestions.

The [Civitai model-version API](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/model-versions.md)
supports hash lookup and bulk lookup of up to 100 full SHA-256 hashes; a bulk
response can omit unmatched files. These are documented capabilities, not calls
made during this investigation. A hash match identifies bytes; it does not prove
the accuracy of the associated description or compatibility claim.

### Purpose-based Setup and terminology

The supplied Setup screenshot is consistent with `qt_app/pages.py`: its current
AI overview describes tag and description models, while the generator lives in
another subsection. Use the user's intended operation as the main distinction,
not mutually exclusive technical labels such as “detection AI” versus
“generative AI.” A captioner generates text but belongs to image analysis; a
diffusion upscaler generates pixels but is used to enlarge an image.

Proposed **AI Tools & Models** Setup categories:

| Category | Purpose and controls | Meaning of its output |
| --- | --- | --- |
| **Analyze Images** | Suggest tags, write descriptions, and supported detection/recognition tasks; per-task model choices and analysis settings | Suggestions/evidence follow the existing knowledge review policy; image pixels are not edited. |
| **Generate & Remix** | Image generator connection and model requirements for new images, whole-image variations and Paint Area editing | Creates a new image, retaining its source, prompt, mask and other lineage where applicable. |
| **Upscale & Restore** | Method, output dimensions, upscaler model and applicable generator requirements | **Resize** changes dimensions without an AI model. **AI upscale** estimates detail and may alter it. **Generative upscale** permits prompted reinterpretation/detail changes. Restoration is explicit, not a hidden step. |
| **Hardware & Model Memory** | Shared device choice, measured capacity, residency and resource limits | Shared infrastructure with readiness/evaluation reported per task, not a global “AI ready” badge. |

Suggested copy changes: “AI Tag Models and Generation” → **Tag Analysis Models**;
“AI Tag generation” → **Suggest tags**; description inference → **Write
descriptions**; reserve **Generate images** for pixel creation. Label evaluation
actions by scope, such as **Compare tag and description models**, so analysis
benchmarks cannot be mistaken for generation quality or generation readiness.

Each task card should show separate facts for **Files installed**, **Connection
checked** where relevant, **Ready for this task**, and **Selected default**.
Use task-specific summaries, such as “Tag analysis ready; image generation needs
a model.” Default selection is not readiness, and installation is not adapter
support. Explain the actual blocker with a return-to-draft action.

Keep Components & Downloads as the shared acquisition/maintenance owner; route
each task card to its filtered existing controls. Shared resources are indexed
once and can appear in multiple purpose views. Generative upscale can use the
same generator configured for Generate & Remix; do not configure it twice.
This grouping adds no separate cache or backup directory requirement. Ordinary
resize remains available from its existing image workflow without generator setup.

### Model locations belong with AI setup

The user's storage follow-up is supported by current source:
`qt_app/pages.py` registers **AI model files folder** under Libraries & Storage,
while `qt_app/model_workspace_dialog.py` has separate model Storage controls.
Consolidate the model-location decision in **AI Tools & Models → Model Locations**,
using those existing settings and indexing services. Libraries & Storage retains
image libraries, image workflow destinations and the designated backup controls.
This is a control-placement proposal, not a file migration or a second settings
store. Existing settings keys and saved paths should survive the move.

Explain three different decisions directly:

- **Existing model folders:** where files already live; add a folder, preview
  discovery, and register selected files in place. Indexing does not copy files
  or automatically make a generator see them.
- **New model destinations:** where future explicitly acquired files go. Use
  designated base-family destinations with role subfolders and visible resolved
  paths. Changing a destination does not move existing files.
- **Generator access:** whether the chosen runtime sees that exact file and
  recognizes the intended role. Show an explicit mapping/setup action when
  needed; a registry match alone is insufficient.

For each configured location show its purpose, actual path, tool ownership,
availability, last scan, bounded model counts and any required next action.
Distinguish a missing folder, an unindexed folder, registered files, unknown
resource types and files unavailable to the current generator. Expose scan
progress/cancel, retry and stale-file recovery through the shared job service.
Removing a location from the index must be distinct from deleting files; retain
exact identities and surviving duplicate locations. Separate whole-file hashing
from a cheap discovery preview so large folders do not freeze Setup.

Offer role guidance at the point of choosing a destination:

| Role shown to the user | Explanation |
| --- | --- |
| **Main models** | The checkpoint or diffusion model used to create images; some packages include companions and some need separate files. |
| **LoRAs** | Optional additions that modify a compatible main model; store and select separately from the main model. |
| **VAEs** | Components that convert between an image and the generator's internal representation; use only a compatible one when it is not bundled. |
| **Text encoders** | Components that interpret the prompt; model families may need one or more specific encoders. |
| **Upscalers** | Models for increasing resolution or restoration; the method and backend determine compatibility. |
| **Analysis models** | Tagging, description and detection resources, often managed as a multi-file component rather than a generation checkpoint. |

**User-requested family separation:** SDXL resources must not be deposited in
Flux destinations. Configure family-first destinations, with role folders inside
each family. An illustrative layout under the user's chosen model root is:

| Destination | Contents |
| --- | --- |
| `SDXL/Main Models`, `SDXL/LoRAs`, `SDXL/VAEs` | Resources classified for SDXL; retain derivative labels such as Illustrious in the registry and permit subfolders where useful. |
| `Flux.1/Main Models`, `Flux.1/LoRAs`, `Flux.1/VAEs`, `Flux.1/Text Encoders` | Flux.1 resources; keep Flux.2 in its own equivalent family destination. |
| `Anima/Main Models`, `Anima/LoRAs`, `Anima/VAEs`, `Anima/Text Encoders` | Anima-specific resources, retaining variant requirements. |
| `Shared/VAEs`, `Shared/Text Encoders` | Components verified or explicitly declared to serve more than one family, stored once and referenced by their compatible setups. |
| `Upscalers`, `Analysis`, `Unclassified` | Resources without an appropriate diffusion-family destination; use purpose/architecture subfolders when needed. Unknown family must not be guessed. |

These are proposed CollectiGen destination labels, not a claim that each backend
accepts these exact folder names. Show the actual path and generator mapping;
resolve backend-specific requirements explicitly before offering that destination.
Do not create empty folders on a settings-page visit. During an authorized
acquisition, resolve the exact family/role destination, show it before download,
and create only the needed directories. Allow user-selected existing destinations
while validating declared family/role conflicts. A provider base label is useful
evidence but cannot silently override conflicting local classification.

Existing shared model trees remain indexable in place. A separate **Organize
existing models** action would preview exact moves, conflicts, disk requirements
and affected backend references, retain recovery and require its own deliberate
application; this investigation performs no moves. Family browser collections
remain useful across both designated and older locations. Managed analysis
components retain their manifest/layout and recovery rules. Keep model roots
separate from image libraries and protected backups, as the existing workspace
already requires; use the designated backup policy for applicable settings and
recovery records rather than asking the user to invent extra backup directories.

**User-requested folder fallback:** a configured family destination is also an
explicit organizational hint for generation recommendations. Prefer deliberate
user settings, then applicable exact-model/version recipes and verified metadata;
when those are absent, offer a conservative family starting preset from the
configured location. Label its origin **Suggested from folder location** and
allow correction or rejection. Use the Setup mapping of a folder to a family,
not substring guesses from arbitrary names. For files indexed in multiple
locations, conflicting family hints require resolution rather than whichever
path was scanned first. More specific evidence that conflicts with the folder
must be surfaced and must not silently replace overrides or relocate the file.
Keep the fallback limited to soft starting settings: it cannot establish
architecture, variant, companion compatibility, or adapter readiness, nor choose
a Turbo/Dev/Schnell-specific recipe without additional evidence. Record the
recommendation source in the draft and show any proposed change if better
metadata arrives later.

**Video uses the same structure:** qualify the illustrative family paths above
under `Images/`; use `Video/<family>/<role>` for video resources, while retaining
`Shared/` for components used by more than one family or modality. The same
registry, selected-model metadata lookup, location mapping and recommendation
provenance apply. Avoid a separate video catalog or duplicate shared encoders.
Record supported tasks independently, including text-to-video, image-to-video
and other editing/conditioning capabilities only where evidenced. Duration,
frame count, frame rate, dimensions and resource guidance belong to an exact
video recipe; placement in a video folder is only a labeled fallback hint.
Existing `VID-01` and its execution owners retain adapter, temporal evidence,
source-frame lineage and qualification requirements. Including video in the
organization design does not advertise executable video generation or enlarge
the first Models/LoRAs/VAEs implementation into a video-runtime milestone.

### Connected Generate experience and disposition

**Generation-section design requirement — user confirmed 2026-09-17:** account
for video when building this section, not only when organizing model storage.
The shared workspace must support a media type and task capability rather than
assume every request has one still-image input and one still-image result.
Reuse canonical image and video contracts for drafts, resource selection, jobs,
recovery and lineage. Adapt controls to supported inputs and outputs: image or
reference-frame conditioning, duration/frame-rate/frame-count relationships,
motion guidance, resource estimates and playable video previews where admitted.
Keep unsupported controls unavailable with a useful explanation. Switching
media/task must preserve the existing draft and expose incompatible settings
instead of silently discarding them. Review this extensibility in the initial
Generate design; enabling video execution still follows the existing video
implementation and qualification gates. This confirms a design constraint,
not approval of every feature proposed in this investigation.

Carry the user's requested persistent **Generate** section forward as a proposal
under `UI-06`/`UX-01`: **New Image**, **Remix**, and **Upscale** operate on the same
draft, jobs and results. Dashboard supplies status and necessary recovery, not a
duplicate navigation button. Right-click **Remix** sends the exact source and
available generation evidence into a draft, preserving another unfinished draft.
Missing source metadata stays unknown. Prompt chips reuse the image tag editor's
search vocabulary without converting prompts into confirmed image tags.

**Paint Area** adds brush/erase, undo/redo, zoom, invert, feather and crop context,
with mask/source persistence. Define protected pixels and the feather boundary
explicitly and test them. Results support comparison, same/new-seed iteration,
remix/upscale chaining and the existing verified Ingest handoff. Neither a UI
button nor a retained neutral-plan field proves executable editing support.

Proposed delivery order, retaining canonical roadmap dependencies:

1. **Implement candidate for review — Models and clear Setup:** `MOD-01`,
   `MOD-02`, `UI-06`/`UX-01` own family-aware browsing, selected-model metadata
   lookup, purpose labels/readiness, consolidated model locations/indexing, and
   reviewable companion/setup suggestions.
   Preserve the user's first browser scope: Models/LoRAs/VAEs; presets/wildcards
   follow. This is the recommended first coherent proposal, not a claim that
   upstream adapter prerequisites are complete.
2. **Narrow — connected creation and editing:** `GEN-08`, generation execution
   owners and `EDIT-02` own persistent drafts, source handoff, masks and supported
   generative upscale. `AI-02` retains faithful resize. Each newly offered model
   family/method requires its own admitted executable path and recovery evidence.
3. **Reviewed but not yet planned for implementation:** richer partial presets,
   wildcards with resolved-prompt capture, reference/pose/depth conditioning,
   outpainting, and small parameter-comparison batches. These need separate
   capability and interaction review rather than being appended to the first
   model-browser milestone. Comparison tools should follow reliable generation.
4. **Reject:** automatic model downloads on selection, file/folder names as
   compatibility proof, universal “best” CFG/VAE values, silent override changes,
   a second model catalog, and “faithful” AI wording that guarantees unchanged
   content when the selected algorithm cannot guarantee it.

**Product-review boundary:** review the proposed purpose categories, family-aware
model setup and connected Generate route before production restructuring. This
document is the reviewable result; it does not close `UI-06`, approve every
candidate feature, or request user testing of an incomplete workflow. A later
implementation must exercise missing/offline/conflicting metadata, bundled and
split models, ambiguous/missing companions, model-switch overrides, draft return,
and unsupported-task readiness with synthetic fixtures. Affected 1080p/keyboard
states and one complete supported create/remix/upscale-to-Ingest journey require
their owning verification and user acceptance. No application tests or live
qualification are claimed by this documentation-only continuation.
