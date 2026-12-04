# SDXL LoRA trainer review

**Owner:** `TRN-04`. **Status:** Package-to-trainer review and the separate qualified local-execution handoff are implemented for the exact supported profile below; the preview itself remains read-only. **Source observation:** 2026-09-10.

## Product fit and entry point

Model-guided manual packages may retain optional `model_guidance` evidence in
the existing neutral configuration: catalog/recipe identity, typed companion
slots, exact selected identities and their review states. Configurations without
this field serialize unchanged. The currently admitted single-checkpoint SDXL
adapter refuses companion sets before preview translation, admission or worker
argument creation; an advice record cannot silently add executable resources.

This workflow carries the user's goal, reviewed image scope, exact captions
and base-model identity from a completed training package into an explainable
trainer proposal. It reuses `TrainingPackageService`, strict neutral
configuration, the shared model registry, coordinated I/O and the existing
paged exact-text widget. It preserves complete Image Knowledge, immutable
package files, explicit recipe choices and future launch/recovery authority.

After creating or verifying a training package, choose **Review Trainer
Settings…**. The review separates package integrity, exact base identity,
compatibility, tokenizer/geometry requirements and machine readiness. It shows
the goal and exact training/validation/holdout/excluded counts. Overview first
shows the image/caption task, separate verification states and unresolved
decisions. **Review Images & Captions** opens the exact packaged images, using
**Needs image review** when effect holds are present; selecting a row reveals
its unchanged caption. **Show All Readiness Checks** retains every technical
requirement one disclosure away. Select a readiness row to read its complete
explanation and next action without relying on hover. Unknown future checks
remain named in the default overview rather than silently disappearing.

**Recipe** exposes bounded rank, alpha, saved-weight precision and gradient
checkpointing. These are an unmeasured starting proposal, not a recommended
quality or machine preset. Editing clears all previous proposal/detail views;
**Update Preview** must recheck inputs. Recipe edits are session-local and do
not alter the saved neutral configuration. To change a package setting, return
to Training Setup and build a new immutable package.

Changing the target model family, version or base identity in Training
Setup refreshes goal-dependent split recommendations over the same inspected
candidate scope. Explicit roles and exclusions, invalid-override blockers,
frozen duplicate observations and applicable permission review remain intact.
This projection neither reads nor changes source files. The package handoff
still performs full source and plan reinspection before writing; existing
packages remain immutable. This is the `TRN-01` `BUG-205` maintenance contract.

**Images & Captions** searches exact IDs, package paths, roles and effect
explanations with 100 visible rows per page. **Needs image review** filters
package-specific holds; **Reference match only** and **Outside training** keep
reference predictions and evaluation scope distinct. Selecting an image puts
its effects and required review ahead of the unchanged caption and verified
file/caption hashes, using bounded exact-text pages. Evaluation images remain
listed separately. **Settings & Differences** accounts for every
neutral field and exposes complete requested/proposed values and reasons on
selection. **Configuration Detail** contains the private TOML/JSON proposal,
adapter/source identity and package/preview fingerprints.

## Evidence and scope

The first proposal targets **SDXL 1.0 ordinary UNet-only LoRA**, using sd-scripts
source revision `6721028c79ee85a78b3a06dfd8954dae310a1cce`. A missing target version
remains a visible confirmation requirement. Other families, versions and
training methods receive no proposal and retain the manual package path.

The source declarations were checked directly in the committed
[training entry point](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/train_network.py),
[shared arguments](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/args.py),
[dataset schema](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/library/config_util.py)
and [LoRA module](https://github.com/kohya-ss/sd-scripts/blob/6721028c79ee85a78b3a06dfd8954dae310a1cce/networks/lora.py).
No trainer/parser was imported or executed. Declared options and synthetic
serialization do not establish installed parser compatibility, model loading,
selected local execution, image effects or training quality.

`collectigen.sd-scripts-sdxl-lora-preview` version 2 is a proposal identity.
Its `execution_ready` property is always false. It produces in-memory text,
with no launch command, output reservation, dataset-config file, tokenizer
mapping, checkpoint state or execution receipt. It cannot authorize a future
runner. The proposal is deliberately incomplete and is labeled accordingly.

## Input and stale-state contract

`SdScriptsSdxlLoraPreviewService.preview()` accepts a prior package verification
as an expected snapshot. It validates safe bounded relative inventory paths,
rejects duplicate paths and unavailable/cloud-placeholder files, and captures
file/directory identity. It then runs the existing full package verifier and
requires both the expected package fingerprint and complete manifest to match.
A fabricated valid flag, incomplete cached inventory or edited caption cannot
replace fresh verification.

Only after package verification does the service resolve its exact base through
`ModelResourceRegistry`. Missing or unknown bases stay held rather than being
guessed. The expected package states and resolved base state are checked again
after all image assessment and fingerprint projection, before returning.
Package verification and hashing run off the Qt thread with
cooperative cancellation. Closing waits for the read-only worker to finish its
safe boundary and discards late results.

The preview holds immutable strings, bytes represented as text, tuples and
frozen recipe/image/setting/requirement records. Its fingerprint binds adapter
version, source revision, complete manifest hash, recipe, resolved base status,
local binding/file state, serialized proposals, reference-profile digest and
every per-image assessment in the exact manifest order. These are verification
snapshots; any future publication or launch must perform its own fresh checks.

## Translation and explicit choices

| Request or choice | Current treatment |
| --- | --- |
| Epochs, accumulation, learning rate, seed, repeats and batch size | Preserve numeric values in named fields; exposure/step behavior remains unverified |
| Compute precision | `float32` maps to `mixed_precision=no`; FP16/BF16 remain separate requests |
| Saved weights | Explicit safetensors plus `fp16`, `bf16` or `float`; independent of compute precision |
| Network | Fixed `networks.lora`, explicit rank/alpha and UNet-only flag; no arbitrary module input |
| Optimizer/schedule | Explicit AdamW and constant schedule; parser/runtime defaults still require qualification |
| Memory/process proposal | Explicit gradient-checkpointing choice; full-precision VAE; no latent cache; zero data-loader subprocesses and no persistent workers |
| Save/recovery proposal | Final weights only; no periodic checkpoints, saved optimizer state or resume capability |
| Captions | Exact package sidecar once; no second trigger/class prefix, shuffle, wildcard or image augmentation |
| Token limit | Retained requirement; no invented `max_token_length` mapping or caption truncation |
| Resolution/buckets/crop/upscale | Bind finite generated reference predictions to verified pairs, expose crop/upscale conflicts, and hold unmeasured cases and actual trainer equivalence |
| Roles | Training-only directory proposal; preserve validation, holdout and excluded identities separately |
| Goal, permission, profile, source/evidence and decisions | Retain the complete verified companion manifest; do not convert them into trainer authority |

The starting rank 32/alpha 16 is editable within rank 4–128 and alpha 1–rank.
Those bounds define this proposal's supported input surface, not universal
LoRA limits. Fixed module/optimizer/scheduler names are not free-form code or
plugin entry points. No option name grants executable support by itself.
The shared [strict scalar contract](TRAINING_RUNTIME_QUALIFICATION.md) now checks
the proposal before emission, including exact types and supported fields. Its
separate internal parser exercise does not remove this review's runtime holds.

## Package-specific image policy references

`core/training_package_effects.py` is a pure projection used only after the
existing package verification. Profile `package-image-policy-reference-v1`
reuses the [generated image/caption experiment](TRAINING_RUNTIME_QUALIFICATION.md#generated-dataset-image-and-caption-effects).
It performs no new I/O, inference, source discovery, trainer import or write.
The package fingerprint, complete manifest and per-artifact image/caption hashes
remain the authority for which bytes and roles the assessment describes.

The profile deliberately matches only the seven measured geometry cases at
target resolution 1024 with the matching bucket/upscale settings. It does not
extrapolate the bucket algorithm to other sizes. Known odd-dimension cases show
expected removed left/top/right/bottom pixels separately from SDXL conditioning
coordinates. A no-crop request holds any predicted removal. The reusable policy
check holds enlargement on either axis when upscaling is disallowed. Allowed
resizing is still described as changing pixels; it proves neither quality nor
pixel preservation. Centered-crop mapping remains held even when an informative
reference geometry is available.

RGB PNG handling is the only pixel-format reference. Other modes/formats and
retained color profiles stay unmeasured. Alpha-bearing artifacts always require
a supported treatment: package preservation/permission does not authorize the
trainer's observed alpha loss. Validation and holdout rows are outside training
and cannot acquire a training pass or inflate training hold counts. Exact
one-line package captions retain their text; defensive trim/multiline checks
do not introduce tokenizer or encoding authority.

**Reference match only** means that a finite generated example has the same
geometry/settings and reveals no represented policy conflict. It does not
mean that this selected package has run through a trainer or that its pixels,
caption encoding, repeats, batches, model compatibility or local execution
are verified. Unknown cases remain in **Needs image review**. A recipe change
clears all prior results, and a package change during projection invalidates
the whole preview rather than retaining partial image assessments.

The dataset JSON now makes bucket bounds/step, alpha-mask disablement, caption
dropout disablement and other non-null reference controls explicit. These are
proposals whose exact parser/default mapping now has a separate
[fixed generated-package qualification](TRAINING_RUNTIME_QUALIFICATION.md#generated-package-dataset-parser-and-batches).
That internal receipt does not verify the currently selected package/runtime or
remove **Dataset configuration needs verification** from this preview. The
[package-specific preparation service](TRAINING_RUNTIME_QUALIFICATION.md#package-specific-pixel-preserving-preparation)
now supplies a separate internal check for a bounded, pixel-preserving subset;
this UI does not invoke or consume it. Package, recipe and runtime checks remain
required per invocation. The earlier source-only and direct-constructor statements
describe the evidence available at those respective milestones.

The separate [generated encoder input-wiring check](TRAINING_RUNTIME_QUALIFICATION.md#generated-dataset-and-encoder-input-wiring)
now joins native dataset tokens and generated encoder embedding tables.
It does not establish selected-model compatibility or change preview holds.
The later [generated numerical conditioning gate](TRAINING_RUNTIME_QUALIFICATION.md#generated-numerical-encoder-and-sdxl-conditioning)
checks independent F64 references against generated CPU F32 encoder and
conditioning values. It also leaves selected-resource and launch holds intact.
The [recipe-bound prerequisite admission service](TRAINING_RUNTIME_QUALIFICATION.md#recipe-bound-local-prerequisite-admission)
now joins exact package/resource choices, complete tokenizer structure and
generated native tokenization with final freshness checks. This preview
does not invoke or consume that receipt; learned-model, configuration
execution and launch holds remain. The accepted local-processing contract below
supersedes the earlier general network-isolation prerequisite.

## Privacy, bounds and remaining gates

This workflow writes no image, knowledge, model registry, package, trainer config
or output file. Proposal text can include local package/model paths and remains
private in memory; it is not a portable export. Source models are inspected only
through the existing explicit registry identity. No directory discovery,
installation, download, trainer import, GPU process or network request follows.

Preview scope is bounded to 50,000 included images and their recorded artifacts.
Hashing, verification and search-key preparation use the shared I/O coordinator;
Qt instantiates only a page of image rows. Tests distinguish real generated
package verification from the 50,000-row pure effect projection and 10,000-row
UI scale fixtures. Five generated 1080p-compatible states cover readiness,
crop/transparency review, reference match, evaluation scope and stale recipe.
Long captions/settings use the existing paged exact-text view without losing
their full stored strings.

The separate **Prepare Local Training** handoff now joins this proposal to
`TRN-04`'s [qualified application workflow](TRAINING_RUNTIME_QUALIFICATION.md).
Its installed profile admits only the exact official SDXL 1.0 base, rank-32
UNet LoRA, BF16 training, FP16 output and gradient checkpointing through the
pinned Windows runtime. Preparation validates selected software/resources,
local device fit and exact package effects before a distinct confirmed Start.
The [process owner](TRAINING_PROCESS_OWNERSHIP.md) retains cancellation,
shutdown, checkpoint recovery and verified result/lineage boundaries. Unavailable
profiles, incompatible models or recipes remain explicit; manual packages
continue to work without installation or execution authority.

The user's 2026-09-08 [connectivity clarification](TRAINING_APPCONTAINER.md#accepted-local-processing-contract)
removes network-denial proof as a production prerequisite. Normal internet
access supports user-directed or policy-authorized automatic setup and data/model
acquisition while processing stays local. This read-only preview still performs
no acquisition or launch itself; the preparation workflow coordinates
those actions through shared Setup/resources and retain data-sharing authority.
