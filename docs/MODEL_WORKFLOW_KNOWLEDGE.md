# Model knowledge and guided media workflows

**Status:** The offline training/generation guidance candidates and Dataset
handoff are implemented; the consolidated novice walkthrough remains open.
Guidance does not widen model, video, trainer, or generator execution support.
**Roadmap owners:** `MOD-02` and `VID-01`, coordinated with `MOD-01`, `LRN-01`,
`TRN-01` through `TRN-04`, and `GEN-05` through `GEN-08`.
**Direction recorded:** 2026-09-04. [ROADMAP.md](ROADMAP.md) owns priority,
dependencies, acceptance, and completion.

## Implemented guidance candidate — 2026-09-15

Training guardrail update (2026-09-17): current local starting points follow the
admitted adapter contract, with exact model/runtime checks still required.
Anima begins at 256px and batch one; its catalog research resolution does not
authorize a larger local run. SDXL preparation retains its 1024px target,
aspect-ratio buckets, no package crop/upscale and batch limits. Its lower-memory
choice reduces simultaneous images; it cannot silently introduce an unsupported
resolution. Both choices show their full settings diff before Apply. Existing
external/expert plans remain editable and clearly labeled.

The Training workload summary counts only training-role images, explains
exposures, epochs, batch and accumulation, and leaves exact SDXL optimizer steps
unknown until per-bucket batching is known. Anima accounts for accumulation
flushed each epoch. The local Anima starting-point preview bounds epochs by its
2,000-step contract without asserting convergence. Broad family time/VRAM guesses
are no longer presented as evidence. SDXL timing trials can retain exact-run
process memory samples, a lower bound that can miss peaks and shared/offloaded
memory. Missing telemetry and Anima memory remain unknown; neither observation
grants fit, quality, launch or automatic retry authority.

The Models workspace's **Plan for a Model…** loads a dated public baseline for
SDXL 1.0, Anima Base-v1.0, Krea 2 RAW and Wan2.2 TI2V-5B. SDXL and Anima supply
materially different versioned caption/configuration recipes; Krea and video
awareness retain their evidenced limitations. The baseline distinguishes dated
moving references from immutable revisions. These priorities follow the
accepted coverage direction below; catalog awareness never admits a new adapter.
Anima Base is the concrete next image recipe/adapter qualification candidate
under `TRN-03`/`TRN-04`, with pinned runtime/components, target caption validation,
loading and controlled execution gates still required. Krea 2 RAW/Turbo stays
distinct from FLUX.1 Krea. Wan execution remains under `VID-02`–`VID-05`.

Guidance reuses Setup's GPU/storage detection, CPU/RAM observations, the shared
job coordinator and exact model registry identities. It shows detected capacity,
estimated resource choices, stale measurement fingerprints, insufficient/unknown
resources and missing adapter evidence separately. Same-goal synthetic low/high
memory machines receive explained different batch/accumulation settings. No
training-time measurement, output quality or creative equivalence is invented.
Experts can inspect, edit and restore the same configuration; hardware refresh
does not silently reset their choices. A neutral preview remains useful for
manual handoff even when its runnable readiness is blocked.

The shared dialog now separates **Training** and **Generation** guidance. The
generation candidate covers only the already admitted
`collectigen.swarmui.t2i.v1` neutral one-image SDXL request shape. Its 1024-pixel
starting dimensions come from the reviewed SDXL model source; 20 steps is labeled
as CollectiGen's existing neutral request default rather than model evidence. CFG scale,
sampler and scheduler stay unset until an exact local runtime probe supplies
them. Storage, RAM and VRAM fit remain unmeasured and cannot produce a machine-
ready claim. Accepting the recommendation returns a transient request patch; the
generation plan still owns prompts, resources, seed, saved settings, preparation
and deliberate submission. Other catalog families remain guidance-only until an
exact generation recipe and adapter are admitted.

Per-record `companion_requirements` give each companion a stable slot, registry
role, family, variant, exact revision or explicit unpinned revision note,
applicable workflow, necessity, evidence state
and accepted full-file SHA-256 or canonical pack-SHA-256 identities. The UI accepts only explicit registry IDs
for those slots. Selection, fresh identity verification and catalog
compatibility remain separate states: an accepted hash can establish the
catalog match, but it cannot establish a current adapter/runtime preflight.
An admitted exact hash pins catalog applicability independently of loose display
labels, while an explicit conflicting registry variant or version holds the
selection for review. Legacy string `required_companions` remain readable and descriptive; they never
become runnable evidence through name inference.

To apply guidance to real selected images, start **Dataset → Plan Training
Dataset → Models & Guidance…**. The accepted exact caption profile and complete
configuration return together before the existing background candidate service
projects the frozen selection. Confirmed Image Knowledge is unchanged. Changing
goal, kind, profile/version, target version or model identity invalidates the
guided preview while retaining expert settings for a new review. **Use Manual
Profile** is the deliberate exit from guidance. Video awareness cannot be
applied to the image candidate planner. The resulting ordinary plan/draft and
package remain the authoritative reusable handoff, with existing permission,
source freshness and adapter preflight gates intact.

**Sources & Updates** displays attribution and exposes a validated local JSON
update preview. The shipped baseline is immutable. Explicit application creates
or updates a separate private overlay using a process lock, source/destination
fingerprints, unique before/after receipts and verified atomic publication.
Unknown fields and user notes/overrides survive supported updates; stale and
same-date conflicting records remain held. Unsupported schemas or changed
preview inputs do not publish. No update contacts its recorded URLs or changes
Image/System Knowledge. This version does not include automatic online refresh
or a new live-model calibration workload.

Interrupted local updates retain their exact before/after copies and receipt.
**Recover / Reload Knowledge** compares those bytes with the saved overlay,
reconciles a proven applied or unchanged outcome, and reloads the same dialog's
targets and source evidence. Recovery finalizes only the receipt; it never
replaces a newer or unknown catalog. New receipts record whether a prior overlay
existed; ambiguous legacy absence, malformed evidence and conflicting attempts
remain held for review. Receipt inspection is bounded to 64 receipts, 256 folder
entries and 8 KiB per receipt, with guarded before/after catalog reads.

An uncertain update invalidates the old plan. Recovery retains expert choices
but requires a fresh preview before use. Repeating an unchanged update also
reloads saved knowledge, preventing disk and in-memory recommendations from
diverging. These controls reuse the existing overlay, writer lock and recovery
copies; the shipped baseline and Image Knowledge remain unchanged (`BUG-291`).

The 2026-09-18 recovery check passes 111 focused guidance, Models UI and direct
Generation guidance cases (`.tmp/bug-291-affected-final.log`), plus six
final-source synthetic captures (`.tmp/bug-291-visual-final/report.json`).
The coordinator verified the five owned hashes and inspected affected states.
The Models Help entry/state-preservation check and corrected unrelated
Generation adapter test fixture pass together (two cases,
`.tmp/bug-291-coordinator-ui.xml`); two guide captures pass and were inspected
at `.tmp/bug-291-help-final/report.json`. The broader earlier run's stale fake
constructor failure is corrected in `1dc0d194`; no full-suite result is claimed.

Evidence and the remaining user gate: [C6–C7 verification](C6_C7_VERIFICATION.md).

## Product outcome

Users should be able to state what they want to train or generate, choose an
image or video target, and use accumulated Image Knowledge to get a compatible,
reproducible dataset and an understandable training or generation plan.
CollectiGen should explain and automate supported preparation, configuration,
and handoffs under the user's chosen policy, while making manual changes easy.
The beginner path should prevent avoidable mistakes, detect unmet requirements
early, and offer recovery. It must show uncertainty and unsupported operations
honestly rather than promise a successful creative or training outcome.

## Ownership and reusable knowledge

| Owner | Responsibility |
| --- | --- |
| `MOD-01` | One installed-resource inventory, model hashes/identity, locations, compatibility and lineage |
| `MOD-02` | Versioned evidence about model families/versions, generation processes, training methods, dataset requirements, and tested workflow recipes, including models not installed locally |
| `LRN-01` | Offline explanations, worked examples and contextual Help derived from the same applicable evidence |
| `TRN-01` / `TRN-02` | Goal-specific candidate selection, caption/data projections, reproducible packages, and investigation of training utility |
| `TRN-03` / `TRN-04` | Trainer-boundary investigation, accepted adapters, and controlled training execution |
| `GEN-05` / `GEN-08` / `GEN-06` / `GEN-07` | Readiness, prompt/workflow planning, accepted generator execution, and reviewed outcome evidence |
| `VID-01` | Video-specific feasibility, media/data/adapter contract, and an explicit implementation proposal |

Model/workflow intelligence is attributed guidance. It cannot redefine System
Knowledge taxonomy or confirm facts about an image. Reuse stable model/resource
identities; do not create another installed-model catalog or training engine.
Recipes reference named versioned caption profiles and preserve the full
reviewed Image Knowledge from which those projections are derived.

`MOD-02` records should include:

- Family and exact applicable model/version/revision, modality and task, required
  resources, format/runtime constraints, and the evidence for compatibility.
- Supported or unverified generation processes and conditioning inputs;
  applicable training methods such as adaptation or full fine-tuning only where
  evidenced; required image/clip organization, captions, token handling,
  resolution/aspect/crop or temporal requirements, validation/split strategy,
  and output/lineage expectations.
- Hardware/resource estimates with their assumptions; recipe defaults, editable
  choices, explanations, preflight checks and concrete limitations. Separate
  documented requirements from tested recipes and uncertain suggestions.
- Primary source references, applicable licenses/attribution, reviewer and
  as-of date, recipe/schema version, adapter/tool/runtime versions, validation
  evidence, conflicts, and current/stale/unknown/unsupported status. Keep local
  notes and deliberate overrides separate from imported updates.

Choose catalog coverage by demonstrated user interest/adoption, useful workflow
coverage, evidence quality, and feasible local operation. Popularity guides
investigation; it does not establish quality or verified support. Maintain a
dated coverage matrix instead of a permanent list claiming all popular models.
Distinguish **known in the catalog**, **supported by a tested adapter**, and
**ready on this machine** throughout the UI.

Ship a useful offline baseline and permit validated, versioned updates or file
imports. Optional source checks remain deliberate and cacheable, with source
freshness visible. Unavailable internet must not disable installed guidance or
local plans. Validate update schemas, preserve unknown fields and user choices,
and use existing import/recovery mechanisms. `OFF-01`, `DATA-01`, and the
[knowledge authority contract](KNOWLEDGE_ARCHITECTURE.md) apply.

The additive schema keeps version-1 catalogs readable. Validated updates retain
local `user_notes`, `user_overrides`, top-level unknown record fields, and
unknown nested recipe/configuration/companion fields keyed by companion slot.
Known public evidence still comes from the accepted update, and the existing
date-conflict, source fingerprint, locking, read-back and recovery mechanics are
unchanged.

**Product fit:** this extends the same goal-led workspace from dataset training
to a reviewable generation request, reuses Setup, registry and generation-plan
authorities, and preserves explicit selection, unknown compatibility and
deliberate execution boundaries.

## Model collection to runnable workflow

User direction recorded on 2026-09-10: build on `MOD-01`'s one resource identity
and location registry to organize the user's entire model collection. Search
checkpoints, LoRAs, VAEs, encoders and companions by role, family, tags, notes,
source and readiness. Preserve full-hash identity across duplicate paths and
link resources to their source models, datasets and generated outputs.

Optional discovery adapters should support browsing and exact-version links
from Hugging Face and Civitai. Civitai supports reverse hash lookup; Hugging Face
discovery uses repository search or a known repository, revision and file,
with exact file identity checks rather than an assumed global reverse-hash API.
Only send local hashes under the user's chosen enrichment policy. Primary API
entry points checked on 2026-09-10 are the
[Hugging Face Hub API](https://huggingface.co/docs/hub/api) and
[Civitai developer reference](https://developer.civitai.com/site/reference).
The public [SwarmUI model code](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/src/Text2Image/T2IModel.cs)
and [metadata lookup flow](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/src/wwwroot/js/genpage/utiltab.js)
are implementation references. Its safetensors tensor-payload hash and shortened
AutoV3 lookup are distinct from a full-file SHA-256. Store algorithm and value
explicitly; retain full-file identity as the resource authority, and never treat
a short/provider hash as proof of identical file bytes. Use bounded background
hashing, cancellation, batched provider lookups where supported, and cached
attributed results. Modification times can invalidate a cache but cannot prove
content identity. Keep metadata and local corrections separate from original
weight files by default, with fill-missing/diff review for source updates.
Do not make another tool's private settings or database a new authority.
Retain attributed source
descriptions, examples, trigger words, companion requirements, recommended
settings and terms with version/freshness and confidence. User corrections and
notes survive updates. Public claims are advice, not tested compatibility or
confirmed Image Knowledge; format and hash checks alone do not prove a model
safe to execute or useful for the requested creative goal.

Setup stores machine-local download destinations: one default with optional
role/family overrides and multiple existing discovery folders. Include
checkpoints, LoRAs, VAEs, text/vision encoders, embeddings, control models,
upscalers and video companions as applicable to supported adapters. Keep these
machine-local paths out of portable model knowledge. Existing tool
folders can be indexed without reorganizing them. Prefer compatible resource
reuse; preview chosen files, destination, disk requirements and tool-reference
changes. Download/import, registration, moving existing resources, configuring
tools and starting a job remain explicit steps that the user's automation
policy may join where supported. Use verified staging, cancellation, retry and
recovery. Changed folder defaults never silently move files. Offline/unavailable
locations remain visible without blocking usable local resources.

The goal-led planner consumes this collection and `MOD-02` evidence to recommend
the exact model/variant, compatible LoRAs/companions, trainer/generator adapter,
caption profile and hardware-fitting settings. Explain missing prerequisites
and allow deliberate acquisition and configuration through canonical Setup.
Keep expert controls nearby, preserve overrides and show an honest unsupported
state instead of substituting a different model or sending local work to a cloud
service. This section defines planned behavior, not current implementation.

## Model coverage priorities

User direction recorded on 2026-09-10: retain SDXL 1.0 as the reproducible first
training baseline while prioritizing current SDXL checkpoints/finetunes,
Anima and Krea 2 for the next supported-model bundle. Do not make the first qualified
model the permanent default recommendation. Distinguish the model best suited
to a goal from the subset currently executable on this machine; preserve
explicit user choices and show unsupported targets without silently replacing
them with SDXL 1.0.

Primary references checked on 2026-09-10: the
[Anima model card](https://huggingface.co/circlestone-labs/Anima) distinguishes
Base for LoRA training from Aesthetic and Turbo generation variants, and lists
separate text-encoder and VAE resources. Its advice about captions, conditioning
and trainable components needs exact versioned recipes. The upstream
[sd-scripts Anima training documentation](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md)
is an investigation input, not proof that CollectiGen's pinned SDXL runtime can
execute Anima. These links are dated discovery evidence; admission requires a
reviewed immutable revision and the applicable model/runtime/fault gates.

The [official Krea 2 repository](https://github.com/krea-ai/krea-2), checked on
2026-09-10, provides local inference and distinguishes RAW training from Turbo
generation. Evaluate exact variants, companion components, training tools and
their tested LoRA interchange; keep the separately published FLUX.1 Krea model
distinct. A hosted Krea service is not required by this local-model direction.
Retain source and weight license identities independently.

The existing trainer investigation records other image-model candidates,
including FLUX, SD3/3.5, Qwen, Z-Image, Chroma, HiDream, Lumina, HunyuanImage,
Sana and PixArt. It does not commit every candidate to an implementation or a
rollout order. Prioritize useful goal/hardware coverage with current evidence;
video remains separately scoped by `VID-01`. Training, generation, caption
guidance, installed readiness and tested compatibility remain distinct states.

## Tool connection versus incorporated functions

The dated [trainer adapter investigation](TRAINER_ADAPTER_INVESTIGATION.md)
records `TRN-03`'s source snapshots, model/method evidence, loss-aware synthetic
previews and accepted first implementation boundary: SDXL LoRA through a
separately owned sd-scripts process. OneTrainer remains manual/export-only
pending its additional gates. This is investigation evidence for `MOD-02`, not
an installed recipe, executable adapter or quality claim.

Investigations compare SwarmUI, ComfyUI, Forge/AUTOMATIC1111, SD.Next,
kohya_ss/sd-scripts, OneTrainer, and further tools justified by the target
coverage. These names are candidates, not claims about current model support.
Record exact revisions and official evidence when the investigation starts.

Evaluate each needed capability separately: discovery, dataset transforms,
caption/config export, workflow construction, training, inference, progress,
cancel/resume, output verification and registration. Compare:

1. Reproducible export/manual handoff.
2. A documented local API or managed external CLI/process.
3. A selectively incorporated library/function behind the same adapter contract.

An optional first-party executor is a fourth, narrower outcome: CollectiGen
owns the model-family recipe and job lifecycle in an isolated local worker while
using pinned lower-level libraries such as PyTorch, Diffusers or Accelerate.
It is not a promise to implement every model family or eliminate all upstream
dependencies. Compare it against the already qualified external adapter on the
same reviewed inputs and base-model identity, disclosing any exact conversion
and resource differences: feature coverage and translation loss,
output quality, complete-job time, peak GPU/system memory, installation/offline
cost, cancellation, uncertain-start/restart recovery, output verification and
maintenance. Admit only an exact family, version and task after a practical
benefit is demonstrated without losing the shared request/package, model,
lineage, Ingest and recovery contracts. A negative comparison is a valid
reviewed-not-planned result; keep the external adapter and manual export.
Build this evidence separately for SDXL/Anima image generation (`GEN-14`),
SDXL/Anima image LoRA training (`TRN-11`), H3 video generation (`VID-12`) and
conditionally H3 video/audio LoRA training (`VID-13`), never by assuming one
engine's qualification transfers to another method or model derivative.
Keep a capability ledger across new-image, Remix, inpainting, enhancement,
text-to-video, image-to-video, continuation, image LoRA and video training:
show the currently qualified external path, first-party status and manual
export for each exact family/method. These roadmap pilots test the approach;
later families receive stable follow-up IDs only after their own evidence.
Product fit: a selected image, clip or frozen dataset can reach a reviewed
result through one CollectiGen plan and recovery path, while exact model,
tool, source and output authority remains visible and reversible.

The decision matrix must assess version stability, fidelity/loss, offline
installation and updates, dependency isolation, GPU/memory/process ownership,
recovery, testability, maintenance cost, and license/redistribution/attribution
requirements. A local development copy is reference material, not permission to
ship its code or a runtime dependency. Do not duplicate functions already owned
by the shared CollectiGen services, scrape another GUI, or hide an embedded
runtime behind a failed connection. Incorporation needs a concrete accepted
capability, compatible licensing, a bounded dependency plan, and its own tests.

The existing [generation adapter contract](GENERATION_ADAPTER_AUDIT.md) and
`TRN-03`/`TRN-04` previews, explicit execution, identity, cancellation and recovery
boundaries still apply. Discovery may recognize a supported local installation;
connecting, starting it, downloading prerequisites, submitting jobs or enabling
remote access retains the documented user authority. A reviewed workflow may
bundle its compatible planned steps; a catalog recipe alone cannot authorize
them. Manual export remains useful when an adapter is absent or incompatible.

## Beginner workflow and verification

### Machine-aware recommendations

Match the user's intended result to the capabilities of their particular
machine and installed tools. Reuse Setup's hardware/dependency detection,
`MOD-01` resource identities, existing cancellable benchmarks, and the shared
job coordinator. Extend these services when needed; do not add another setup
wizard, hardware inventory, settings store, or scheduler.

- Build a local capability profile from detected CPU, RAM, GPU/backend,
  dedicated/shared memory, driver/runtime, available storage, installed models
  and adapter capabilities. Record unknown/unsupported observations honestly.
  Distinguish stable hardware capacity from current free memory and competing
  jobs; check transient availability again before execution. Keep machine
  observations local by default and do not inspect private media to obtain them.
- Ask for only the goal and material constraints not already known: intended
  output, target/model preference, and the user's priority among turnaround,
  resource use and desired fidelity. Suggest one justified starting
  configuration with a small set of useful alternatives and their consequences.
  Translate supported batch size, resolution, precision/quantization, memory
  offloading, training method and other adapter settings into practical choices.
  A larger GPU or a faster benchmark does not establish better output quality.
- Combine model/method requirements, tested recipe evidence and applicable local
  measurements. Label detected facts, estimates and measured results separately;
  record device, model/revision, adapter/runtime, settings and measurement age.
  Optional short calibration uses installed-ready capabilities and synthetic or
  separately authorized inputs, with disclosed resource cost and cancellation.
  The existing Tag/Description benchmark measures speed, not training quality
  or generation fidelity, and cannot establish performance for another workload.
- Stage a complete recommendation before application: explain why it fits this
  goal/machine, expected resource/time ranges, quality tradeoffs and uncertainties,
  missing prerequisites and exact settings changed. Retain a CPU, smaller-model,
  lower-resource or export-only alternative only when that workflow supports it.
  A change that compromises the intended result needs an explicit explanation
  and user choice, rather than being described as an equivalent automatic fix.
- Keep the same underlying configuration available to beginners and experts.
  Let users inspect every supported advanced option, edit a recommendation,
  save a named configuration and restore its recommended baseline. Preserve
  explicit custom settings and the user's chosen automation level. Changing
  goals, hardware, tools or model versions may offer a fresh comparison; it must
  not silently reset choices, enable AI or trigger installation/execution.
- `MOD-02` owns derived recommendations; Setup owns machine prerequisites,
  Rules & Automation owns reusable behavior, and the training/generation plan
  owns its exact run settings. Revalidate resource availability and compatibility
  before launch. Memory exhaustion or changed capacity offers a recoverable
  revised plan with its tradeoffs, preserving the failed plan and job identity.

Acceptance includes synthetic CPU-only, constrained/high-memory GPU,
unknown/unsupported backend, low-storage, competing-job, stale-measurement and
hardware-change cases; matching/nonmatching recipe versions; and custom-setting
preservation. Demonstrate that materially different machines receive explained
different configurations for the same goal, while unsupported combinations stay
honest. The novice walkthrough must reach a valid preview without understanding
low-level engine settings, then make and reverse an expert change through the
same configuration. This is planned guidance, not a claim that the current
onboarding benchmark already covers training and generation.

### Guided plan and result

The shared UI should guide goal → target/model/method → available local
capabilities → suitable data/captions → explainable settings and preflight →
exact plan → deliberate run → verified results and next action. Reuse Dataset,
the universal editor, model workspace, shared jobs and contextual Help. Carry
the selected images, Image Knowledge, target/profile versions, overrides and
lineage through the whole path; do not require users to recreate configuration
inside every external tool for a supported integrated workflow.

Keep one clear next action, plain-language compatible defaults, optional expert
details, and direct fixes for unmet requirements. If several tools are valid,
explain the practical differences and allow a choice. A model-family label must
not silently authorize settings intended for another checkpoint or runtime.

Use synthetic fixtures for source/update conflicts, unsupported combinations,
stale recipes, model-not-installed states, offline availability, exact profile
and config round trips, and novice goal-to-plan journeys. Use current adapter
capability probes and small controlled validation only when that execution is
authorized. Record measured outcomes and limitations; neither a model-card
entry nor a successful config export proves training or generation support.

## Video investigation boundary

The dated [2026-09-14 video investigation](VIDEO_WORKFLOW_INVESTIGATION.md)
records Wan/LTX capability evidence, current-machine constraints, proposed
temporal records and adapter recovery, executable synthetic design experiments,
and the accepted `VID-02` through `VID-05` scopes. The direction is a complete
short silent Wan2.2 TI2V-5B I2V/T2V path through native local ComfyUI, followed
by separate LTX and video-training admission. The user accepted this direction
on 2026-09-14, completing `VID-01`; production implementation remains open.
This adds no executable or installed video capability.

**2026-09-27 expansion decision.** The user prioritized MiniMax H3 after the
first Wan workflow, then separate LTX 2.5 and HunyuanVideo 1.5 qualification.
`VID-06`, `VID-04` and `VID-07` respectively own those paths in the roadmap.
The current Wan-specific Comfy adapter and protected runtime do not execute
another family by changing a model selector. Each family needs an exact graph,
companions, runtime/codec evidence, hardware measurements, cancellation and
recovery, and verified Ingest return. H3's native audio and the user's Dasiwa
hybrid INT4 checkpoint require separate exact evidence; do not silently drop
audio or infer derivative compatibility from the official H3 recipe.

The user requested a fuller video plan on 2026-09-10. Make image-to-video and
text-to-video explicit first-workflow candidates. Prioritize image-to-video's
use of collected/generated images and their knowledge/lineage, while planning
text-to-video through the same goal, resource and job services. Investigate
[Wan](https://github.com/Wan-Video/Wan2.2) and
[LTX](https://docs.ltx.io/open-source-model/usage-guides/image-to-video) as initial
local-runtime candidates; these primary references were checked on that date,
not pinned or qualified for CollectiGen execution. Do not wait for every image
model integration before conducting this bounded video investigation.

Plan machine-aware duration, resolution, frame-rate and preview/final tradeoffs;
explicit motion/camera guidance; starting-image transformations; and result
playback, comparison and lineage. Assess start/end frames, reference consistency,
clip extension and optional audio as separately evidenced capabilities. Keep
generation independent of later video-training support. The first accepted
implementation must join deliberate prerequisite acquisition, review, local
execution, cancellation/stopped recovery and verified playable outputs. Test
short generated clips, unavailable/unsupported combinations, insufficient
VRAM/storage, corrupt/partial outputs and bounded batch/preview behavior.

`VID-01` must determine which image-to-video, text-to-video, video-to-video and
video-training workflows have feasible supported boundaries, without assuming
every named tool implements them. Specify clips, source images/frames, timing,
frame rate, duration, temporal order, spatial transforms and conditioning;
include audio only where a chosen workflow requires an explicit decision.
Do not flatten a time-dependent clip into independent images or apply one
frame's confirmed facts to the complete clip.

The decision memo must cover time-scoped annotations/captions, clip and derived
frame identities, temporal consistency, duplicate/split leakage, neutral
requests/manifests, verified outputs and lineage, storage/decoding costs,
bounded previews, cancellation/recovery, offline packs and migration effects.
Separate awareness/advice, data preparation, training, and generation support
in its capability matrix. Use synthetic clips or metadata-only fixtures and
record what was actually exercised.

The exit is a recommended bounded first workflow, explicit supported/unsupported
scope, data/adapter contracts, UI sketches, dependency and verification plan,
and implement/narrow/reviewed-but-not-planned decisions in the roadmap. Create
stable implementation IDs for accepted production work before claiming support;
the investigation does not itself implement video handling or postpone it to an
unstated release.

### Guidance reading before selection and update intent - 2026-10-30

ModelWorkflowGuidanceDialog uses stock model-workflow-guidance Help and reading
settlement before new preview/restore,companion/file handoff,knowledge-file
preview/apply/recovery,returned bindings and completion. Accepted configuration
fields are copied only after reading and companion-close admission;refused
reading never replays. Ordinary drafts remain independent. See
[G63A source evidence](LEARNING_MODEL_GUIDANCE.md). Synthetic ordering/read-only
baseline evidence does not qualify actual updates,reconciliation,child drain,
model execution,parents,native/package/private or data recovery. Service authority
and existing exact-source checks remain unchanged.

## Krea 2 immutable inference-source research — 2026-11-05

[MOD-02R1 packet](KREA2_SOURCE_QUALIFICATION.md) anchors official code at db3984fb
and distinguishes dated model-card claims from static code and actual execution.
RAW/Turbo examples require explicit settings;generic CLI defaults are not variant
recipes. Separate conditioning/VAE/dependency identities need qualification.
Existing baseline,caption/prompt choices,resource estimates and adapter-unavailable
status remain unchanged. This is private research,not shipped knowledge or support.

## Krea 2 training-example boundary research — 2026-11-05

[MOD-02R2 comparison](KREA2_TRAINING_BOUNDARY.md) pins one official Diffusers
example and maps exact caption/dataset,validation,output,resume/retention and
transfer behavior to existing trainer contracts. Direct folder/package use is
not admitted;per-image captions and strict owned recovery need an explicit
loss-aware proposal. Current catalog/defaults/SDXL adapter remain unchanged.
