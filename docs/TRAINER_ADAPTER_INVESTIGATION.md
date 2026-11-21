# Local trainer adapter investigation

**Owner:** `TRN-03`; implementation: `TRN-04`; evidence consumer: `MOD-02`.
**Date:** 2026-09-06. **Status:** Investigation complete; no executable adapter.

## Decision and product fit

**Connectivity clarification, 2026-09-08:** processing runs on the user's GPU/CPU,
with normal internet access for setup and user-chosen supported features. No
app/trainer firewall or comprehensive broker isolation is required. The
[accepted execution contract](TRAINING_APPCONTAINER.md#accepted-local-processing-contract)
governs current admission; older restricted-test evidence does not prescribe
production network policy. `TRN-06` records future user-controlled network workers
or clusters; it does not expand the first adapter's single-GPU scope.

Use a separately owned, revision-pinned **sd-scripts process** as the first
implementation target, limited initially to **SDXL 1.0 base, ordinary LoRA,
one local GPU, and safe tensor output**. Connect directly to the training
script; do not drive kohya_ss's Gradio UI or import its training engine into
CollectiGen. Keep **OneTrainer manual/export-only** until its additional
configuration, geometry, offline and lifecycle gates below pass in a separately
approved extension. Neither tool is currently a supported CollectiGen runner.

This improves the image-to-training handoff by retaining the frozen selection,
complete Image Knowledge, selective package captions and lineage. Reuse
`TrainingCandidateSelectionService`, `TrainingConfiguration`,
`TrainingPackageService`, Setup, the `PERF-03` coordinator and the shared
[MOD-01 resource foundation](MODEL_RESOURCE_REGISTRY.md). The user retains launch, transformation,
automation and recovery authority. A successful training job will still not
prove that its output meets a creative goal.

The bounded first adapter should offer one explainable configuration and
searchable expert controls, not reproduce thousands of trainer controls. Its
readiness must hold when a neutral promise cannot be honored. Manual `TRN-01`
packages remain useful offline with an absent, incompatible or unverified
trainer. No developer directory becomes an application runtime dependency.

## Scope, snapshots and evidence strength

Only committed source and public upstream documentation were inspected. No
trainer, trainer parser, model, user configuration, dataset or private logs were
loaded or executed; no dependencies were installed. Both development copies
and the sd-scripts submodule had zero tracked changes. Untracked user state was
excluded. Git safety exceptions were command-scoped, with no configuration edit.

| Source | Inspected identity | Observation |
| --- | --- | --- |
| kohya_ss | `45088f04af78e11cec5407ff4652ea3ed2c14422`, 2026-07-10 | GUI/frontend snapshot; Apache-2.0 in `LICENSE.md` |
| Its sd-scripts gitlink and actual submodule | `6721028c79ee85a78b3a06dfd8954dae310a1cce`, 2026-06-16 | Matching identities; v0.11.1 history; Apache-2.0 in `LICENSE.md` |
| OneTrainer | `41ddeff34f7a6701ddb62a0e04a805ab40b461bf`, 2026-07-11 | Train config version 11, concept version 2; AGPL-3.0 in `LICENSE.txt` |
| CollectiGen baseline | `6819618c`, v0.95.0-alpha.1 | Candidate manifest version 5; neutral configuration version 1; manual package adapter remains unchanged |

Current official pages were read on the date above. They are mutable
observations, not independently pinned newer source revisions. The
[sd-scripts overview](https://github.com/kohya-ss/sd-scripts#supported-models)
lists SD, SDXL, SD3/3.5, FLUX.1, Lumina, HunyuanImage-2.1 and Anima with
method-specific limits. The
[OneTrainer overview](https://github.com/Nerogar/OneTrainer#features) advertises
more families, including video; its local enums are more granular than that
summary. The
[kohya_ss headless documentation](https://github.com/bmaltais/kohya_ss#remote--ssh-use---headless)
explicitly confirms the overwrite change identified in local source. Its
offline GUI-shell claim does not establish offline model loading or training.

The [sd-scripts dataset guide](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md)
and [OneTrainer Concepts guide](https://github.com/Nerogar/OneTrainer/wiki/Concepts)
describe repeats and text transformations. Their caption-variation and caching
semantics must be tested separately; matching option names do not prove
equivalent exposure distributions. Attempts to fetch raw README URLs and a
guessed CLI wiki URL were unavailable; conclusions use the successful official
pages and the pinned source below instead.

Evidence levels are deliberately separate: **source-declared**, **synthetic
serialization checked**, **installed parser checked**, **execution checked**,
and **outcome evaluated**. This milestone establishes only the first two.

## Capability and risk matrix

The identifiers in the Evidence column link to the exact source index below.

| Boundary | kohya_ss / sd-scripts | OneTrainer | CollectiGen consequence |
| --- | --- | --- | --- |
| Configuration | GUI form/preset schema differs from training TOML; CLI settings flatten TOML sections into argparse namespace. Dataset JSON/TOML has datasets and subsets. [S1](#s1-sd-scripts-arguments-and-datasets) | JSON config, optional preset and dotted overrides; migrations and permissive conversion may retain defaults or ignore fields. [O1](#o1-onetrainer-configuration-and-cli) | Own strict allowlists, explicit defaults, version checks and loss reports; never feed neutral JSON directly to a trainer. |
| Invocation | `sdxl_train_network.py` builds arguments and calls a trainer; Accelerate can launch it without GUI. [S2](#s2-sd-scripts-training-and-saving) | `scripts/train.py --config-path ...` constructs the trainer directly. Callback/command pickle arguments are declared but not consumed by this script. [O1](#o1-onetrainer-configuration-and-cli) | Use explicit argument arrays, sterile working directory/environment and closed stdin. No UI scraping, native prompts or invented RPC. Runtime non-interactivity remains a gate. |
| Collision | GUI headless bypasses overwrite confirmation; script save writes directly to the output name. Config-export no-clobber is unrelated to model-output protection. [K1](#k1-kohya-frontend) [S1](#s1-sd-scripts-arguments-and-datasets) [S2](#s2-sd-scripts-training-and-saving) | `prevent_overwrites` is UI validation; the CLI final save does not enforce it. [O2](#o2-onetrainer-lifecycle-and-output) | Atomically reserve a fresh private workspace/output destination, verify staged results, publish without replacement. Changed/colliding destinations hold for a new decision. |
| Dataset identity | Directory subsets or fine-tuning metadata; repeats, regularization and validation controls do not carry the CollectiGen source manifest. [S1](#s1-sd-scripts-arguments-and-datasets) | Directory concepts, STANDARD/VALIDATION/PRIOR_PREDICTION, repeats or sampling and loss weights. No per-image source/knowledge/lineage authority. [O3](#o3-onetrainer-concepts-and-transforms) | Materialize only the exact approved package scope; preserve ordered IDs, roles, hashes, captions and full companion manifest separately. Never scan the original library recursively. |
| Image transformations | Aspect buckets and `bucket_no_upscale`; turning off random crop does not guarantee zero crop. SDXL verifies bucket-step geometry. [S1](#s1-sd-scripts-arguments-and-datasets) [S2](#s2-sd-scripts-training-and-saving) | Resolution override and jitter settings feed a ScaleCropImage pipeline; no exact native never-crop/never-upscale switch was established. Its MGDS implementation was not inspected. [O3](#o3-onetrainer-concepts-and-transforms) | Preserve package pixels; any training resize/crop requires exact preview/consent or a hold. The default neutral `crop_policy=none` cannot silently mean center crop. |
| Progress | tqdm and Accelerate trackers, including local TensorBoard or optional remote logging. No stable JSON process protocol established. [S2](#s2-sd-scripts-training-and-saving) | In-process callbacks expose steps/epochs; CLI creates default callbacks. stdout/tqdm and optional TensorBoard remain. [O2](#o2-onetrainer-lifecycle-and-output) | Capture bounded local evidence. Show unknown totals, elapsed time and last observed progress; never invent percentages from log silence. |
| Stop and pause | GUI kills child processes. No supported pause/IPC checkpoint command found on the selected CLI path. [K1](#k1-kohya-frontend) | In-process commands support stop/save/backup, but not pause, and are not connected to the CLI child. KeyboardInterrupt can suppress final save. [O1](#o1-onetrainer-configuration-and-cli) [O2](#o2-onetrainer-lifecycle-and-output) | Pause unavailable initially. Distinguish cancellation requested, observed termination and interrupted output. OS signal/process-tree behavior needs Windows testing. |
| Recovery | Accelerate state directories and optional network weights; local `resume` loads state, remote resume can download. Saving state is separate from final weights. [S1](#s1-sd-scripts-arguments-and-datasets) [S3](#s3-sd-scripts-checkpoints-and-loading) | INTERNAL backups include optimizer/EMA/progress/config. Auto-resume chooses a workspace backup and may substitute its path for a base/LoRA/embedding input. [O2](#o2-onetrainer-lifecycle-and-output) | A checkpoint is a versioned recovery input, never a replacement base-model identity. No automatic latest-backup choice; bind exact input, job and checkpoint identity. |
| Offline behavior | Tokenizers fall back to remote model IDs if cache is incomplete; upload/remote tracking/remote resume are optional pathways. [S3](#s3-sd-scripts-checkpoints-and-loading) | HF loading/login and dataset download stages exist; CLI may load CWD `secrets.json` implicitly. [O1](#o1-onetrainer-configuration-and-cli) [O4](#o4-onetrainer-loading-and-dependencies) | Resolve all required local components first; disable network-capable options and ambient credentials. Environment flags alone are not a proven containment boundary. Missing resources return to Setup. |
| Output and precision | Save format, save precision, mixed precision, network type and base loading are separate options. Weights may include trainer metadata but no CollectiGen verification receipt. [S1](#s1-sd-scripts-arguments-and-datasets) [S2](#s2-sd-scripts-training-and-saving) | Output format namespace, train/fallback/output/LoRA dtypes are separate; revision/config metadata is optional. [O2](#o2-onetrainer-lifecycle-and-output) [O5](#o5-onetrainer-family-and-format-declarations) | Do not infer loader or recovery support from an output extension. Verify safe metadata, tensor structure, hashes and expected lineage before registration. |
| Environment and hardware | Separate Python/Accelerate/Torch stack; pinned and unpinned requirements, editable local package. [S4](#s4-sd-scripts-dependencies) | Backend-specific requirements and editable Git dependencies, including MGDS/Diffusers. [O4](#o4-onetrainer-loading-and-dependencies) | Record the resolved environment as well as repository SHA. No shared app venv, auto-update or dependency installation on launch. No audited VRAM/time threshold or quality guarantee exists. |

## Model and method evidence for MOD-02

These are source observations keyed to the snapshots above, not executable
CollectiGen recipes or claims that every cross-product of options works.

| Trainer evidence | Family/method observation | Dataset and capability boundary |
| --- | --- | --- |
| sd-scripts README and SDXL entry point | SD 1.x/2.x, SDXL, SD3/3.5, FLUX.1, Lumina, HunyuanImage-2.1, Anima; LoRA; fine-tuning with documented exceptions; textual inversion limited to SD/SDXL | SDXL 1.0 LoRA is this investigation's concrete translation target. Family-specific tokenizers, companion weights and training scripts remain separate evidence. |
| OneTrainer ModelType enum and setup registration | SD families, Cascade/Wuerstchen, PixArt, Flux, Sana, HunyuanVideo, HiDream, Chroma, Qwen, Anima, Krea2, Z-Image, Ernie and Ideogram declarations; per-family method lists restrict LoRA/full/embedding availability | Exact SDXL target is `STABLE_DIFFUSION_XL_10_BASE` with `LORA`; `KOHYA_LORA` is one output namespace option, not a universal required format. |
| SDXL captions | sd-scripts owns two CLIP tokenizers and a trainer-specific max-length/chunk interpretation | Neutral `max_tokens=225` is an unmeasured request. Do not translate it blindly to model context or assume equally weighted chunks. |
| Anima and video | Catalog awareness and earlier caption research remain useful | This milestone adds no Anima recipe, video dataset schema, execution or quality claim. `MOD-02`, `VID-01` and `TRN-02` keep their existing ownership. |

Store future catalog records with trainer/source revision, family/version,
method, dataset rules, components, source URL, observed date, evidence level and
supersession status. Unavailable or stale online evidence must not disable
local package preparation.

## Neutral-manifest translation and losses

The source is the actual `TRN-01` candidate manifest and its strict
`TrainingConfiguration` reader, with the package verifier remaining the future
execution input boundary. The research probe never changes that production
schema or declares a package ready. Every configuration section/field receives
a disposition; the entire manifest is retained, including future evidence.

| Neutral request | sd-scripts preview | OneTrainer preview | Required decision or preserved loss |
| --- | --- | --- | --- |
| Family/version, output kind, base ID | Select SDXL LoRA entry point; resource resolution held | SDXL base enum + LORA; resource resolution held | Base hash/revision must resolve through MOD-01; other family/method/version combinations emit no configuration. |
| Batch, accumulation, LR, epochs, repeats | Numeric CLI/dataset fields | Numeric config/concept fields | Value preservation does not prove equal optimizers, exposure weighting or step counts. Partial batches and repeat/epoch behavior need installed tests. |
| Seed | CLI seed | Concept seed | OneTrainer concept seed is only an approximation of a training RNG request; no cross-device reproducibility promise. |
| Resolution, buckets, no upscale, no crop | Dataset settings with geometry holds | String resolution, aspect buckets; no-upscale mapping unverified | Exact image effects must be previewed and measured before execution; square + no upscale also holds in sd-scripts. |
| Caption projection, prefix/trigger/class | Retain package caption once, no added prefix/shuffle/wildcards | Same sidecar source, no added prefix/shuffle | Full Image Knowledge stays in its canonical source store; the companion manifest retains its fingerprint and projection decisions. Do not prune facts or apply a prefix twice. |
| Token limit, variants | Untranslated tokenizer request; canonical-only | Same, with distinct cache/variation semantics | Actual tokenizer lengths, truncation, weighting and caption rotation remain controlled experiment gates. |
| Training/validation/holdout/excluded roles | Training-only subset; remaining exact IDs retained | Training-only concept; remaining exact IDs retained | Neither random validation splitting nor prior-prediction concepts are an automatic equivalent. Evaluation roles remain held until supported exactly. |
| Precision | Mixed precision request | Train dtype request | Output precision, component/LoRA weight precision and fallback behavior require separate visible settings. |
| Goal, permission, source/evidence hashes, profile/version, decisions | Companion manifest | Companion manifest | These are CollectiGen authorities, not trainer config fields. Preserve unknown evidence; reject unknown configuration instead of dropping it. |
| Rank, alpha, optimizer, scheduler, trained modules, checkpoint policy | Tool-specific, not present in neutral schema | Tool-specific, not present in neutral schema | The preview must name new recipe settings and reasons. No implicit optimizer or rank makes a plan execution-ready. |

**Proof:** [research probe](../tools/training_adapter_probe.py) and
[synthetic tests](../tests/test_training_adapter_probe.py) build current core
manifests from generated temporary images. Nineteen checks cover both adapters,
three precision requests, role isolation, prefix preservation, unknown evidence,
strict unknown-setting rejection, unsupported families/methods/versions,
geometry holds and TOML/JSON serialization/read-back. All 19 passed on
2026-09-06. Only fragments with synthetic path markers are generated in memory;
OneTrainer concepts are embedded in its native top-level configuration shape.
The fragments are deliberately incomplete and must never be launched; output
namespace and storage precision are explicit holds, not accepted trainer defaults. No trainer parser
round trip, OS-process test, output readability or output-quality test is implied.

## Proposed adapter contract v1

The contract is a design for `TRN-04`, not a new runtime API in this milestone.

| Record | Required contents and rules |
| --- | --- |
| Adapter identity | Adapter ID/version, exact trainer and submodule revision, resolved environment fingerprint, OS/backend support, tested family/version/method and output tuples. Dirty, unknown or mismatched installations are unverified. |
| Capabilities | Independently declare config translation, base/component loading, output formats/dtypes, progress, cancellation, checkpoint creation, resume, offline readiness and evaluation support. No capability is inferred from another. |
| Preview | Exact verified package and manifest hashes; ordered image/role/caption identities; resource hashes and local bindings; loss dispositions; explicit effective settings/defaults; config bytes and argument array; environment/CWD policy; output reservation; estimates and permissions. Hash the complete preview. |
| Confirmation | User approves that preview and its consequences. Source/config/resource/environment/destination changes invalidate it. Automation can prepare plans or act within explicit supported saved authority; development-agent permission never authorizes an app training run. |
| Job | Shared coordinator ID, GPU lease, adapter/process identity, phases and last observed progress, local bounded/redacted logs, timeout and shutdown policy, exact input/config fingerprints and recovery receipt. Do not treat PID alone as durable ownership. |
| Checkpoint | Distinct checkpoint ID, file inventory/hashes, originating base/component IDs, dataset/config/adapter/environment fingerprints, steps and completeness evidence. Full trusted trainer-state loading may involve unsafe serialization; it needs a separate explicitly approved recovery boundary, not metadata-only inspection. |
| Result | Expected output type/namespace, safe header/tensor structure, output hash and size, job/config/manifest identities, parent resource hashes, checkpoint/sample/log references. Register only after verified non-replacing publication. Interrupted or partial output stays unregistered. |

Operations should separate `inspect_installation`, `describe_capabilities`,
`preview_configuration`, `validate_local_inputs`, `submit_confirmed_job`,
`observe`, `request_cancel`, `inspect_checkpoint` and `verify_result`. Pure
translation does not install dependencies or load weights. Read-only discovery
does not make a selected installation trusted to execute.

Initial managed execution must use argument arrays with `shell=False`, closed
stdin, a separate job working directory and an explicitly constructed environment.
The [accepted local-processing contract](TRAINING_APPCONTAINER.md#accepted-local-processing-contract)
keeps normal internet connectivity available; no app/trainer firewall or general
broker-isolation proof is required. Continue to reject unreviewed executable
network/optimizer modules and unsupported recipe settings for compatibility.
Remote identifiers may be resolved through the shared acquisition/resource
services into verified local inputs under the user's chosen setup policy.
Supported tracking, sharing or remote-checkpoint features require their own
capability and data-scope choices, not a blanket network prohibition. Expert
controls cannot silently bypass input fidelity, output safety or Local Only rules.

Qualify local loading and the supported recipe's operation with installed
resources when disconnected. Missing requirements may trigger user-authorized
automatic acquisition and resume preparation; absent connectivity leaves a
recoverable wait or offline-import path. No unrequested remote processing or
untracked mutation of a running job's inputs is allowed. For OneTrainer additionally
prevent ambient `secrets.json` pickup with a sterile CWD or an explicit empty,
adapter-owned secrets configuration; never inspect or inherit user secrets.

Output reservations and trainer scratch/cache state belong under a fresh,
app-owned job directory, separate from source images and registered resources.
Disable destructive retention of prior jobs. Retry creates a new attempt;
checkpoint selection is explicit and tied to the original job. A crash between
verification, publication and registration must be reconciled from a durable
receipt without rerunning training or registering twice.

## Plain-language workflow sketches

1. **Prepare Training** starts with the existing goal, selected images, caption
   profile and package. Show three independent facts: data readiness, trainer
   support and this machine's readiness. Preserve the selection and editor
   route when any prerequisite is missing.
2. **Choose a Trainer** routes installation/resource issues to canonical Setup.
   Show “Manual Package Available” until a tested local installation and exact
   base/component set are ready. Detection is read-only and does not update it.
3. **Review Settings** shows a concise goal/configuration summary, transformation
   consequences and holds. **Advanced Settings** exposes searchable effective
   values, recommendations, provenance and overrides. Offer correction for an
   unsupported crop rather than silently changing framing.
4. **Review Training** shows exact roles/counts, captions, output location,
   storage/VRAM/time estimates with unknowns, and save/stop consequences.
   The explicit **Start Training** action submits the unchanged confirmed plan.
5. **Training** uses shared activity and GPU ownership. Separate preparation,
   model loading, caching, training and output verification; show elapsed time
   during quiet phases. **Stop Training** explains whether unsaved work may be
   lost. Do not show a functional **Pause** until the trainer supports it.
6. **Recover Training** names the interrupted attempt, last verified checkpoint,
   reusable work and changes since that checkpoint. Offer a new attempt or an
   explicitly compatible checkpoint; never silently resume the latest folder.
7. **Training Finished** links the verified output to its data, parents and
   settings. Offer reviewed evaluation and later `GEN-08` prompt planning;
   generation remains a separate action.

Keep exact lists paged, logs bounded and hashing/parsing off the Qt thread.
Reuse cached verified resources only while their identity checks remain valid.
Measure complete flows at 10,000 images, including time to a usable preview,
required human decisions, cancellation and recovery. Shared coordinator pause
of a Python worker does not pause a child trainer; GPU ownership lasts until
the child process tree is observed stopped.

Machine guidance reuses Setup's detected CPU/RAM/GPU/backend/driver and free
space, with adapter/model-specific measurements. Show unknown when no applicable
measurement exists. Recommend a feasible method/batch/precision with the
tradeoff explained, retain expert overrides, and distinguish startup/warm-up
from steady training. OOM recovery must propose a new reviewed configuration,
not silently change resolution, captions or precision. No general VRAM number
or “best quality” preset is established by this audit.

## Connection versus incorporation

| Function | Chosen boundary | Reason and deferred alternative |
| --- | --- | --- |
| Selection, knowledge and preparation | Existing CollectiGen core | Reuse source authority, projection and verified package writing. Trainer dataset libraries cannot replace these contracts. |
| Configuration | CollectiGen-owned small versioned translator | No GUI presets or permissive config objects as application state. Library incorporation offers little benefit relative to dependencies/schema drift. |
| Training and GPU lifecycle | Separately installed sd-scripts child process first | Isolate PyTorch/runtime upgrades. An in-process training engine would couple failures, imports and dependencies to the application. |
| Validation and tokenization | Future isolated trainer-specific probe behind an explicit gate | Static config serialization is useful now; actual tokenizer/exposure and outcome validation cannot be inferred. No automatic sample generation. |
| Checkpoints | Trainer creates; CollectiGen records and selects verified recovery inputs | Copying trainer save/load internals would increase compatibility and unsafe-deserialization risk. |
| Output identity and lineage | Shared MOD-01 foundation | Retain safe-format inspection and parent/manifest links; trainer names/metadata supplement hashes. Do not create another model registry. |
| OneTrainer advanced methods | Manual handoff until separately qualified | Broader model coverage does not offset unverified offline, geometry, permissive-schema and CLI control semantics. |

No third-party implementation is copied or redistributed here. Future bundling
must inventory exact licenses/notices and transitive dependencies; the
Apache-2.0 source license is not a model-weight license. OneTrainer's AGPL-3.0
and dependency terms require review of the actual proposed incorporation or
distribution before adopting it. A process connection is an engineering
boundary, not a blanket licensing exemption. Preserve attribution even for a
user-selected external installation. Optional component packs and trainer
environments remain distinct from the portable app runtime.

## Managed trainer installation

The 2026-09-08 user decision extends TRN-04's remaining Setup acceptance to a
guided managed-install option, alongside existing installations and manual export.
Reuse canonical Setup, optional components, the installed-resource authority,
machine detection and the shared coordinator. A goal-led recommendation selects
an exactly qualified trainer/Python/backend/dependency combination in a separate
environment; neither the trainer GUI nor its engine joins the CollectiGen runtime.

Preview supported model/methods, versions, source/hash and license evidence,
download size, storage and machine fit before acquisition under the user's chosen
installation/automation policy. Verify staging and read-back, interrupted or
cancelled acquisition, rollback/repair, health checks and verified offline component
packs. Reuse the installed environment offline. An applicable user-selected
automatic setup policy may fetch missing requirements and continue preparation;
without that authority, show the setup choice. Preserve existing installations
and exact job inputs rather than upgrading them during a running job.
Expert settings and manual export remain readily accessible. Resource acquisition,
installation health, execution compatibility and output quality remain separate
facts. No managed installer is implemented or download authorized by this contract;
the first supported recipe must pass its runtime/offline gates first.

## Implementation scope and gates

The first `TRN-04` follow-through now implements the
[read-only SDXL LoRA trainer review](TRAINING_ADAPTER_PREVIEW.md) from verified
packages, including explicit recipe settings, complete neutral-field treatments,
exact captions/roles and input guards. This independently useful review step
does not qualify a parser/runtime or enable training. The remaining gates below
still apply; the broader execution item remains open.

The [internal process owner](TRAINING_PROCESS_OWNERSHIP.md) now supplies synthetic
Windows process-tree, reservation, cancellation and durable recovery evidence.
Its managed log is an opaque bounded digest/count summary; it does not persist
raw child output, command arguments or selected input paths. This qualification
does not cover an installed trainer, native GUI prompts,
checkpoint loading, output registration or the final launch interface.

The [isolated parser qualification](TRAINING_RUNTIME_QUALIFICATION.md) now
validates the strict scalar proposal and has exercised the pinned installed
parser against four generated configurations and all 198 effective defaults/
destinations under the explicitly selected Kohya uv metadata profile. Source
and process receipts are bound. Optional full environment/base-Python inventories
now detect code and directory drift at launch/exit boundaries; system DLLs,
drivers, native loaded-code identity and selected local model loading remain unqualified.
The pinned source's tokenizer cache fallback is explicitly recorded under the
local-resource gate; missing components use the selected Setup/acquisition policy
before their verified local consumption.
This satisfies a bounded
parser exercise within gate 2, not its exact image effects or the broader runtime
and launch gates. No model, dataset or tokenizer was constructed.

Input verification during owned process execution now runs in helpers inside
the trainer's Windows Job. The controller can cancel or time out a stuck input
read without waiting on that read; helper death is covered by the existing
active receipt, GPU hold and recovery boundary. Exact phase-receipt hashes bind
the result. This closes the controlled input-read stall cases in gate 3, while
standalone preflight I/O, native identity and real-device/trainer qualification
remain explicit gaps. No application launch is enabled by this internal result.

The inventory-bound parser now pauses at a nonce/request-bound ready barrier
while the parent observes its live native module paths through owned process
handles. Selected parser/launcher files are matched to the verified inventories;
the hidden Windows console host and other outside-root module files remain
unverified OS dependencies. Aggregate evidence is bound to parser checks and
the terminal journal. This advances the native-resolution part of gate 3 at one
observed point; it does not qualify loaded memory, future imports, drivers or
real training. Standalone preflight now uses project-interpreter helpers under
the same process/recovery owner, with bounded memory results and exact receipts.
Selected-source/software reads during inspection, snapshotting and preparation
can no longer block controller cancellation. Final reinspection is contained as
well; partial work never enables a parser or training launch. Local companion
component binding and selected local tokenizer/model qualification remain next under
`TRN-04`, with separate model-loading authority.

`TRN-03` accepts the **sd-scripts managed-process design for the first SDXL LoRA
implementation**, with OneTrainer deferred and manual export preserved. This
is a development scope decision, not a claim of tested execution or permission
to run training. `TRN-04` must not mark an adapter ready until these gates pass:

1. Complete the bounded **MOD-01 foundation**: verified local base/component
   identity and safe output identity, locations, compatibility and lineage.
   This bounded foundation is implemented by the shared registry; compatibility
   remains explicitly unverified and attributed lineage is not a job receipt.
   `PERF-03` supplies shared coordination; external process ownership/recovery
   and executed-output provenance still need work under `TRN-04`. Preserve
   `DATA-01`/`OFF-01` throughout.
2. Build a strict, versioned effective-config preview, exact role partition and
   image/caption transformation report. In an explicitly approved isolated
   environment, run installed parser serialize/read-back tests with no model
   loading. Reject silent defaulting, unknown values and incompatible versions.
3. Use a **synthetic fake trainer process** to exercise non-interactivity,
   unexpected prompts, occupied output, reservation races, paths with Unicode,
   stale inputs, GPU contention, cancellation/shutdown, process-tree death,
   full disk, lost workspaces and recovery at every publication phase.
4. Qualify exact local input consumption, user-directed acquisition/integrations,
   no implicit data sharing or ambient credential use, safe output inspection
   and the no-crop/no-upscale contract. Verify installed-resource operation while
   disconnected separately; a warm cache or parser success is insufficient.
   The [generated tokenizer experiment](TRAINING_RUNTIME_QUALIFICATION.md#generated-local-tokenizer-semantics)
   now measures exact unweighted two-encoder caption effects. The
   [selected-tokenizer binding](TRAINING_RUNTIME_QUALIFICATION.md#selected-local-tokenizer-binding)
   adds a narrow scalar CLIP profile, explicit current component identity and
   before/after stale guards. Its complete installed-runtime check used only
   generated component fixtures. Actual model/encoder pairing, selected model/VAE loading
   and operation with installed resources while disconnected remain unqualified.
   Comprehensive OS network isolation is no longer an admission requirement under
   the accepted local-processing contract.
   The [full model-layout check](TRAINING_RUNTIME_QUALIFICATION.md#full-model-layout-before-loading)
   now derives all 2,513 checkpoint/248 VAE shapes through public meta-tensor
   constructors and conversion round trips, then checks a narrow pinned shape
   profile during the existing component identity pass. Its generated dictionary
   supplier does not exercise real safetensors loading or numerical compatibility.
   The [generated tensor decoding check](TRAINING_RUNTIME_QUALIFICATION.md#generated-local-tensor-decoding)
   adds actual CPU decoding of bounded generated file snapshots, exact F16/BF16/
   F32 bytes and missing/corrupt holds. The
   [complete generated SDXL loading check](TRAINING_RUNTIME_QUALIFICATION.md#complete-generated-sdxl-loading)
   now assembles all four CPU components and applies a distinct standalone VAE
   through explicit pinned constructors/conversions and bounded native byte
   decoding. Every generated tensor value is verified before and after override.
   Selected learned weights, numerical/encoder compatibility and local operation
   with installed resources while disconnected retain their separate gates;
   native path/mmap loading is not used by that generated experiment.
   The [generated dataset image/caption experiment](TRAINING_RUNTIME_QUALIFICATION.md#generated-dataset-image-and-caption-effects)
   now exercises actual DreamBooth construction, bucketing and batch reads.
   It verifies fixed RGB/normalization/caption/exposure cases and records
   bucket edge crop, distinct conditioning coordinates, alpha loss and raw-TXT
   fallback/truncation. These observations belong to this existing gate;
   the non-executable preview already holds exact effects as unverified.
   Binding an actual verified package and enforcing each selected image policy
   remain required before the geometry/caption/alpha hold can be cleared.
5. Before actual model loading/training or downloads, obtain that separate
   concrete authority and use synthetic/licensed controlled data. Measure
   progress, cancellation, checkpoint resume, resource use and output format
   against the exact environment. Retain failures and unmeasured quality.
6. Verify the supported 1080p setup/preview/held/running/interrupted/completed
   states, shared shell and 10,000-image flow. An eventual runnable alpha needs
   its full named release, packaging and independent clean-install gates.

The beginner path should begin with a fresh job and an explicitly reviewed
LoRA recipe; checkpoint resume, text-encoder training, validation sampling,
other families/methods, multiple GPUs and OneTrainer require their own proven
capabilities before enabling them. They remain owned by existing `TRN-04`,
`TRN-02`, `MOD-02` and `VID-01` criteria, not separate competing backlogs.

**Reviewed but not planned here:** modifying either trainer, upstream issue
submission, vendoring its engine, running private-data experiments, and rebuilding
the alpha for this internal research checkpoint. The prior v0.95 candidate
remains the runnable distribution. These are trainer integration constraints,
not newly reproduced CollectiGen defects; `BUG_BACKLOG.md` remains untouched.

## Pinned source index

Links identify the inspected committed bytes; line references belong to those
snapshots. The source observations above are not assurances about newer builds.

### K1: Kohya frontend

[common_gui.py](https://github.com/bmaltais/kohya_ss/blob/45088f04af78e11cec5407ff4652ea3ed2c14422/kohya_gui/common_gui.py#L170)
lines 170–211 bypass overwrite prompts in headless mode;
[class_command_executor.py](https://github.com/bmaltais/kohya_ss/blob/45088f04af78e11cec5407ff4652ea3ed2c14422/kohya_gui/class_command_executor.py#L126)
lines 126–185 start the process and kill its children. The committed `.gitmodules`
and gitlink establish the selected sd-scripts source separately from GUI version.

### S1: sd-scripts arguments and datasets

[args.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/args.py#L1122)
lines 1122–1186 read/write TOML; 1189 onward separates local/remote resume;
65–172, 226–288 and 367–430 define optimizer, precision, tokens and logging.
[config_util.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/config_util.py#L46)
lines 46–131 define dataset/subset fields, captions, repeats, buckets and geometry.

### S2: sd-scripts training and saving

[sdxl_train_network.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/sdxl_train_network.py#L29)
lines 29–48 validate caching/bucket interactions; 175 onward is the CLI entry.
[train_network.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/train_network.py#L876)
lines 876–896 save/upload/remove outputs; 1050 onward dynamically imports the
network module; 1378–1382 resume state; 1509–1535 publish logging/progress;
1683, 1829 and 1847–1848 save checkpoints. These are not a stable process RPC.

### S3: sd-scripts checkpoints and loading

[checkpoint_io.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/checkpoint_io.py#L232)
lines 232–285 save state and optionally remove older state/upload it.
[strategy_base.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/strategy_base.py#L52)
lines 52–67 fall back from local tokenizer cache to model IDs.
[strategy_sdxl.py](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/strategy_sdxl.py#L18)
lines 18–37 define the two tokenizers and max-length handling.

### S4: sd-scripts dependencies

[requirements.txt](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/requirements.txt)
pins Accelerate 1.6.0, Transformers 4.54.1, Diffusers 0.32.1 and TOML 0.10.2,
with unpinned packages and editable installation; it does not describe an
already resolved machine environment. The snapshot `LICENSE.md` is Apache-2.0.

### O1: OneTrainer configuration and CLI

[train.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/scripts/train.py#L15)
lines 15–58 show config/preset/overrides, implicit secrets, callbacks and exit.
[BaseConfig.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/config/BaseConfig.py#L66)
lines 66–140 migrate and convert known fields permissively.
[TrainConfig.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/config/TrainConfig.py#L591)
lines 591–607 declare version 11; 951–997 find backups and pack concepts;
1011–1279 declare defaults including distinct dtypes and LoRA settings.

### O2: OneTrainer lifecycle and output

[GenericTrainer.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/trainer/GenericTrainer.py#L102)
lines 102–121 handle backup substitution/HF login; 416–517 save backup/periodic
outputs; 638–641, 687–690 and 831–875 handle stop/progress/final saving.
[TrainCommands.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/commands/TrainCommands.py#L32)
lines 32–78 declare in-process commands.
[validation.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/ui/validation.py)
contains UI overwrite checks; CLI saving must not rely on them.

### O3: OneTrainer concepts and transforms

[ConceptConfig.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/config/ConceptConfig.py)
lines 9–125 define image/text transforms; 144–152 version 2; 187–200
concept roles, seeds, balancing and variations.
[DataLoaderText2ImageMixin.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/dataLoader/mixin/DataLoaderText2ImageMixin.py#L66)
lines 66–121 include dataset download and prompt-source/selection stages;
154–205 and 380–425 build geometry and ScaleCropImage processing.

### O4: OneTrainer loading and dependencies

[HFModelLoaderMixin.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/modelLoader/mixin/HFModelLoaderMixin.py#L51)
lines 51–107 and 193–264 load local/remote weights and configs.
[requirements-global.txt](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/requirements-global.txt)
includes editable Diffusers/MGDS sources. Backend-specific requirements are
separate; `LICENSE.txt` is AGPL-3.0. No dependencies were resolved in this audit.

### O5: OneTrainer family and format declarations

[ModelType.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/enum/ModelType.py)
lines 7–50 declare families, 193–209 methods, 219–277 output formats and
317–324 PEFT types.
[ModelFormat.py](https://github.com/Nerogar/OneTrainer/blob/41ddeff34f7a6701ddb62a0e04a805ab40b461bf/modules/util/enum/ModelFormat.py#L4)
lines 4–42 distinguish output namespaces. Enum presence does not prove a
successful run or compatibility with any particular downstream generator.
