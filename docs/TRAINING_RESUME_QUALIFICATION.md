# Generated training continuation qualification

**Owner:** `TRN-04`. **Status:** generated SDXL continuation qualified.

The explicit `sd-scripts-6721028-generated-resume-v1` adapter corrects the
[pinned resume defects](TRAINING_RUNTIME_QUALIFICATION.md#retained-state-recovery-and-pinned-resume-blockers)
inside an owned diagnostic process. It does not modify the installed trainer
or enable an application training action. Its source revision, allowed source
hashes and patch identity are distinct from package versions and Git HEAD.

The correction keeps progress in optimizer-step units, derives an exact epoch
and batch offset, and uses a separately seeded epoch permutation. A private
DataLoader generator isolates iterator creation from training randomness.
Dataset bucket reconstruction happens before fetching the epoch's first image
and preserves Python's training random-number state. Skipped sampler entries
are omitted from the continuation iterator. The supported generated experiment
uses one process, zero loader workers and fixed image/caption preparation.
Random augmentation, caption dropout, cached features, validation/sampling,
distributed execution and arbitrary recipes are not qualified by this result.

The generated continuation profile also selects the trainer's existing
`console_log_simple` option.
The installed Rich console handler consumes global Python randomness while
creating hyperlink IDs, including after Accelerate records RNG state. A
generated call trace reproduced this save/continuation mismatch; plain logging
preserves RNG state across the actual save. Logging remains enabled. This is
a versioned adapter compatibility requirement, not a change to the app's UI.

The existing trainer still performs SDXL computation, gradient accumulation,
optimizer/scheduler updates and Accelerate state serialization/restoration.
The adapter corrects the saved global counter and retains one exclusive state
directory per checkpoint, including the final optimizer step. It does not invoke
the trainer's state rotation or duplicate final-state save. The existing
[checkpoint envelope and process recovery](TRAINING_PROCESS_OWNERSHIP.md)
own completion markers, stable identities, receipts and retained-state checks.
No optimizer/RNG data is deserialized by the controller.

`tools/qualify_training_resume.py` compares an uninterrupted generated run with
fresh processes continuing at optimizer step one (mid-epoch) and step two (an
epoch boundary). The four-image, accumulation-two, three-step SDXL experiment
compares exact image/caption pairing, base weights, model/optimizer/scheduler
state, Python/NumPy/CPU/CUDA random-number states, Accelerator accumulation,
VAE latents, sampled noise, timesteps, predictions, losses and subsequent
weights. Named optimizer parameter bindings, tensor devices/layouts and gradient
fingerprints before clipping and updating make positional slot mistakes and
backward drift observable. All 1,444 LoRA parameters must have finite gradients;
every synchronized update must change both model and optimizer state, with exact
save-to-next-batch continuity. Generated base components reuse the existing full
[SDXL loop fixture](TRAINING_RUNTIME_QUALIFICATION.md#generated-native-trainer-loop-and-weights-only-checkpoints).
This is reproducibility evidence, not trained-model quality evidence.

Initial GPU controls restored model/optimizer/RNG state and reproduced the first
two forward passes exactly, but separate resumes diverged from each other after
the optimizer update. The diagnostic now requests deterministic Torch algorithms,
selects deterministic cuDNN behavior, disables its benchmarking and sets
`CUBLAS_WORKSPACE_CONFIG=:4096:8` before
CUDA initialization. Exact comparisons remain required; no numerical tolerance
is used to conceal drift. Both complete-inventory SDXL continuations now match
the uninterrupted reference exactly through the final update. These settings qualify continuation on the
stated runtime and GPU; they are not a global application performance policy.

The optional `--cpu-control` uses a tiny generated Linear model and synthetic
cumulative dataset shuffling with the real Accelerate loader, optimizer and
state calls. It records fetched examples as well as processed batches, including
the loader's one-batch lookahead, to verify omission of the skipped prefix.
CUDA is hidden only from that CPU diagnostic process. Its passing
status is separate from SDXL qualification and never sets
`generated_sdxl_resume_verified`. It can expose loader/counter/state defects
while the GPU is occupied; it cannot substitute for the SDXL comparison.

Both modes retain normal network connectivity and use local TCP controls. They
access no selected images or learned weights and make no external requests.
All staged public trainer sources, worker/request/code bundle and selected
checkpoint members are process inputs. The selected trainer environment and
base Python retain complete inventories and three input receipts per process.
Original code identities and frozen diagnostic copies remain stable across
phases; final preflight rechecks source/package evidence. The diagnostics do
not observe native modules and do not replace the prior native qualification.
Application admission, selected-resource compatibility and output registration
remain separate work under the roadmap parent.

**Verified 2026-09-09:** `.tmp/trn-04-resume/sdxl-02/result.json` passes all three
phases on the pinned Kohya uv profile (Python 3.11.14, Torch 2.7.0+cu128,
RTX 5060 Ti). The reference processes all four generated images once in its
first epoch. Mid-epoch and epoch-boundary resumes match its exact remaining
image order, nine state-role hashes, gradients, predictions, losses and weights.
All six retained state saves pass the existing envelope checks; all three input
receipts per phase, stopped-process checks and final reinspection pass without
file denials. Peak allocated GPU memory is about 8.40 GiB at 64×64 input.
This does not establish production-resolution fit or trained output quality.

Final CPU development controls also pass exact continuation and the 7/5/3
reference/mid-epoch/next-epoch fetch counts. They use owned generated processes
and exact public source/checkpoint inputs, without complete software inventories;
they are supporting loader evidence, not a second runtime qualification.
There are **321 passing affected regressions** and
**29 passing tooling/public-source/encoding checks**.
`evidence.json` beside the run directory indexes source hashes, test XML and
retained runtime evidence, including the earlier held controls. Structural
checks introduce no new documentation findings; the owned commit projection
retains the existing `KM-02` archive-route finding and seven unrelated unmapped
test modules. Independent review findings were addressed; no manual UI test or
application version change is useful for this internal milestone.

Phase reports have an exact schema and carry the original source revision/hash,
patched-source hash, adapter profile, strict configuration and state-role hashes.
Malformed, overbroad or mismatched evidence cannot pass the controller's checks.

Run either diagnostic with the required project interpreter, explicit
`--source`, `--environment`, `--python-base`, `--profile` and a fresh
`--work-root` under an existing generated-only parent. A report is written to
`result.json`; failures retain their workspaces. Use `--cpu-control` only for
the CPU experiment. The SDXL experiment retains the existing 8 GiB free-GPU
capacity requirement.

Product fit: preserve costly local training progress using shared process,
input-verification and checkpoint services, while preserving Image Knowledge,
user-selected scope, normal connectivity and separate launch authority.


## Prerequisite and checkpoint compatibility binding

**Verified internal scope, 2026-09-09:** admission v3 composes current package,
recipe, component and native tokenizer prerequisite evidence with
`collectigen.sdxl-continuation-binding-v1`. It does not execute the selected
recipe or enable resume. The exact generated source/patch identity, 25 compute
module identities (explicit reviewed LF/CRLF variants), checkpoint profile,
sampler/data-loader/logging policy and numerical settings are bound separately
from the application version. Numerical policy includes Torch threads, TF32,
cuDNN and CUBLAS settings. The generated result retains its original 64px BF16,
rank/alpha, caption, accumulation, step-count, runtime and GPU scope.

The current semantic contract contains the selected package/caption/recipe and
configuration fingerprints, component binding, registry revision, base/optional
VAE identities, runtime profile, current inspection and complete software
inventory summaries. Canonical equality excludes fresh probe nonces and receipt
hashes; the outer admission still binds the complete fresh runtime report.
Inspection and inventory digests contain local filesystem identities, so copying
an installation or changing its files may hold compatibility. No cross-machine,
driver/GPU or arbitrary-recipe continuation is established. Historical generated
proof is not a substitute for current native/selected-resource execution proof.

`core/training_continuation.py` adds an exclusive companion only as part of an
original owned save: the existing save-returned marker and schema-1 layout
receipt seal first, then `<checkpoint>.collectigen.continuation.json` binds that
receipt, original run/process/preview identity and complete semantic contract.
The owner must retain both returned receipt digests independently; reading the
expected digest from a neighboring file is not admission. This helper is not
yet an application writer or launcher. Existing state receipts cannot be
retrofitted. Failure or cancellation between the two publications retains the
original state and any integrity evidence, without claiming resume eligibility.
No automatic cleanup, checkpoint discovery or repair is performed.

Compatibility checks validate the small canonical companion and exact expected
contract before hashing opaque optimizer/RNG payloads. Recovery then reuses the
original stopped-process/journal reconciliation and one five-file integrity
inspection, with companion read-back afterwards. Unknown fields, altered
profiles/settings/recipes/resources/software, foreign writers, missing or torn
companions, and stale digests hold. No state is unpickled or loaded.
`continuation_contract_compatible` means only this exact prerequisite comparison;
`selected_recipe_resume_verified`, `resume_ready`, output registration and
application execution remain false.

The focused generated regression run passes **144 tests**, including real
Windows process recovery, semantic mismatches before payload access, legacy
state, and interrupted publication. Evidence lives under
`.tmp/trn-04-continuation/`. The passing GPU result remains historical evidence
with SHA-256 `72bf4967a6527d63d36286d72bbb8f4aaf34746de1750431a6ea64c071d7db24`;
its compute files are unchanged. This composition required no repeated GPU run,
selected weights/images, download, UI check or application version increment.

The following contained hooks now consume this contract. Their qualification
is separate from the earlier generated SDXL experiment. User-directed
acquisition, current native/device/selected-resource checks, verified output
registration and application setup/launch remain roadmap acceptance criteria.

## Host job compatibility after image-reader yielding

The rescan/editor milestone extends the shared host job manager with an explicit
read-only yield opt-in and progress reasons. TrainingProcessService retains its
ordinary GPU admission, cancellation, held-capacity and original-process
recovery path; trainer jobs never opt in and block foreground reader handoff.
The focused process and reader suite passes 47 checks before the pin update;
the final gate also covers both IO writers and GPU trainers blocking handoff.
The final focused process, foreground, continuation and admission gate passes
145 checks. The exact new LF/CRLF manager hashes are admitted alongside the
prior pair.
No source is omitted from checking and arbitrary edits remain held.

This is reviewed host-orchestration compatibility, not new trainer-compute or
GPU qualification. The contained trainer does not import this coordinator.
The historical generated result digest and all native, selected-recipe,
application-writer and device-portability limits remain unchanged. The profile's
code digest changes intentionally: earlier saved contracts stay held and are
never silently rewritten, resealed or promoted. No selected images, weights,
checkpoint payloads, downloads or GPU experiment were needed for this review.

## Contained save/load hooks and retained journal

`core/training_continuation_execution.py` resolves the prerequisite contract
into an exact schedule, full epoch batch count, dataset-order identity,
prepared source/catalog/patch digests and four hook implementation digests.
The original 25 compute files and qualified trainer patch remain unchanged.
This internal profile supports one ordinary Accelerate process, zero loader
workers, constant-rate AdamW, fixed preparation and explicit step saves. The
maximum step must be a multiple of the save interval, with at most 1,000
checkpoints. The pinned trainer calls the patched step-save hook only on those
multiples; the final hook disables its duplicate end-of-training state save.

`core/training_continuation_hooks.py` checks the actual trainer arguments,
Accelerator mode, numerical policy and loader length. The fresh worker configures
CUBLAS before importing Torch and deterministic settings before CUDA initializes.
The registered load pre-hook verifies the explicitly anchored checkpoint and
companion before Accelerate deserializes optimizer/RNG state. The after-load
callback compares nine typed state fingerprints, including named optimizer
bindings, before allowing any dataset reconstruction or fetch. The first epoch
and skip must match the restored optimizer step; later epochs must advance in
order, and saves must match the selected epoch and synchronized update.
Completed runs cannot be selected as a continuation.

State inspection and Accelerate's subsequent open are distinct operations.
This diagnostic assumes an owned, stopped, single-writer checkpoint directory;
it does not claim an atomic OS lock across deserialization. The post-load state
comparison and contained process input receipts are additional checks. Current
selected-resource and application execution qualification remains necessary.

Each save creates a fresh directory, verifies that serialization leaves live
state unchanged, seals the existing completion/layout/continuation receipts,
then publishes a bounded hash-chain entry in `checkpoint-events`. This journal
is separate from the existing process-state journal. After verifying that the
whole process tree stopped, the controller anchors the valid prefix on normal
exit, failure, cancellation or interrupted-owner recovery. Torn or unpublished
later records remain held; an earlier explicitly anchored checkpoint stays
usable. Anchor publication is idempotent after a controller crash, verifies
read-back and never overwrites different evidence. No automatic latest selection,
checkpoint adoption, deletion or restart occurs.

`tools/qualify_training_hooks.py` uses generated CPU data and a tiny Linear model
with the pinned trainer's actual resume helper and Accelerate state APIs. It
executes the exact staged patch, binds complete source, hook-code, environment
and base-Python inventories, and compares uninterrupted, mid-epoch and
epoch-boundary runs. Separate stopped-writer and torn-tail controls exercise
recovery into new processes. Normal/failed exits retain three input receipts;
cancellation retains its two launch receipts and explicitly makes no after-exit
input-verification claim. The controller inspects every completed checkpoint
without unpickling it. Local TCP checks retain normal connectivity; no external
requests, selected images or learned weights are used.

The CPU-only controls keep `generated_sdxl_hooks_verified`,
`selected_recipe_resume_verified`, `execution_ready` and `resume_ready` false.
The earlier SDXL result covers the unchanged compute correction; it does not
qualify these new hooks on GPU or authorize application launch. Product fit:
preserve local training progress through shared process, verification and
checkpoint services while retaining user scope, Image Knowledge and explicit
resource, recovery and launch authority.

The current generated CPU result, focused fault checks, affected-check report,
source/runner identities and unchanged historical GPU evidence are indexed in
`.tmp/trn-04-hooks/evidence.json`. This is an internal milestone, with no UI,
new selected-resource access, installation changes or application version bump.

## Model registry/configuration compatibility — 2026-09-15

Current continuation: the 2026-09-17 BUG-284 qualification below supersedes the
earlier absence of fresh native proof for this compatibility boundary.

The approved model-integration continuation adds managed-pack identity parsing
to the shared registry and optional portable companion advice to neutral
training configurations. Existing single-file SDXL resolution and empty-guidance
serialization are preserved. Executable trainer preview/admission/preparation
and worker argument creation refuse companion sets until an adapter explicitly
supports them. Manual packages retain the exact selections as evidence.

Synthetic registry, recovery, configuration/package and worker tests cover the
changed boundaries. The first admission run correctly held changed source pins;
only reviewed LF/CRLF variants for the registry, its new managed-identity helper
and configuration reader are added to `CODE_HASHES`. No source is omitted and
arbitrary edits remain held. The profile digest intentionally changes, so prior
admission/contracts must be regenerated through their normal checks; no saved
contract is silently resealed. Historical compute/quality/device evidence is
unchanged and does not qualify these changes on real models or hardware.
The current verification ledger is [requested chunks](REQUESTED_CHUNKS_VERIFICATION.md).

## Host compatibility after retained AI memory cleanup

### BUG-284 native compatibility requalification — 2026-09-17

The user explicitly approved a marked isolated candidate after direct profile
repinning was rejected. Five reviewed changes cover registry/configuration
integration, continuation compatibility and stricter input guards; numerical
training code remains unchanged. The fresh four-step SDXL baseline completes
verification and registration with the same final loss and all nine final state
hashes as the prior qualified baseline. The separate two-step measured trial
stops at its reviewed step limit and confirms process-tree death. Neither uses
private data. The original candidate receipts and profile remain unchanged.

After these checks, the application qualification and asset inventory were
updated together. Published continuation comments now describe completed proof;
all executable statements are identical to the executed candidate. Both source
hash maps remain in the aggregate evidence. Profile SHA-256 is
`4d189fadcb124d05cb621456e202101f665af7ea1bc1ab652ee22e3ad9b639a0`;
evidence SHA-256 is
`709e6c8a2f26747b5b17aff97c1d90e19c0163822aeab768be3393237b3903fd`.
The recipe scope is unchanged and prior contracts are not resealed. The 134
focused execution/continuation/trial/asset checks pass. This does not qualify
other bases, held-out evaluation, Anima, output quality or new native resumes.
See [Training experiments](TRAINING_EXPERIMENTS_IMPLEMENTATION.md).

### Earlier C4 host compatibility

The C4 alpha adds an opt-in retained-AI cleanup callback to the host job manager.
Training acquires its ordinary GPU slot, releases retained AI memory, then checks
the original root, lease and recovery guards before creating a native process.
A cleanup failure launches nothing and releases the admitted slot. The contained
worker, native compute, recipe, tensor expectations and historical GPU results
are unchanged.

The user approved the exact host compatibility update on 2026-09-13. The cleanup,
admission, foreground-reader and real synthetic Windows cancellation/recovery
checks pass (52 checks). Continuation admits only the reviewed LF/CRLF hashes of
`background_jobs.py` and `training_process.py`. The execution profile binds those
files and the updated continuation pin list; its evidence and asset inventory
are refreshed together. Arbitrary source changes and stale saved contracts remain
held. This is host compatibility, not a new GPU qualification or launch approval.

## Generated SDXL qualification of contained hooks

`tools/qualify_training_hooks.py --mode sdxl` now exercises the contained hooks
through the real pinned `SdxlNetworkTrainer.train` loop. The ordinary `cpu` mode
remains the default. `core/training_sdxl_hook_experiment.py` observes the shared
Runtime after its actual load and save checks; it never substitutes diagnostic
save callbacks for the production hooks. The original 25 compute files, four
hook implementation files and exact trainer patch remain unchanged.

The generated fixture binds four distinct image/caption pairs, 64px geometry,
fixed preparation, BF16, rank 32/alpha 16, AdamW at 0.0001, accumulation two and
three optimizer steps. A dataset proxy records every actual fetch, including
the loader's lookahead, and delegates epoch reconstruction to the real dataset.
Every image must match its caption and generated pixels. Full SDXL base hashes
remain unchanged, all 1,444 LoRA parameters have finite gradients, and every
update changes model and optimizer state. Typed model, optimizer, named parameter
bindings, scheduler, Python/NumPy/CPU/CUDA RNG and Accelerator state must match
across fresh reference and resumed processes, together with losses, latents,
noise, gradients, weight observations and exact fetch suffixes. Independently
read journal states must agree with the worker's saved-state observations;
process-specific receipt and journal hashes are verified within their own run.

The seven-process GPU control passes uninterrupted, mid-epoch, epoch-boundary,
torn-writer recovery and cancellation recovery, retaining 12 sealed checkpoints.
The controller preserves the valid journal prefix after each stopped outcome.
Normal/failed exits retain three exact input receipts; cancellation retains two
launch receipts and makes no after-exit input-verification claim. Complete code,
source, environment and base-Python inventories and final reinspection remain
required. Local connectivity remains available, with no external requests or
selected images/learned weights. A separate fresh CPU reference/resume comparison
also passes after extracting the shared worker's CPU helper.

The first GPU attempt completed its three updates but remained held because the
trainer appends its module directory to Python's import path. The patch had been
staged outside the diagnostic's admitted directories. The unchanged patch now
lives inside the already inventoried `frozen-code` directory. An isolated
namespace-import regression reproduces the denied case and verifies the corrected
placement with no denial; the fresh GPU control passes without broadening access.
The failed attempt is retained, never promoted into successful qualification.

Evidence is indexed in `.tmp/trn-04-sdxl-hooks/evidence.json`. These results apply
to the generated 64px BF16 profile on the recorded RTX 5060 Ti, at about 8.4 GiB
peak allocation. They do not prove production-resolution fit, output quality,
device portability or learned-resource compatibility. Only the controller sets
`generated_sdxl_hooks_verified` after all comparisons, stopped-process checks and
final reinspection pass. Workers and CPU controls keep that flag false;
selected-recipe readiness and application launch remain unqualified. No UI,
installation or application version changes are included. Product fit: preserve costly local training
progress using shared process, checkpoint and verification services while
retaining Image Knowledge, exact user scope and separate recovery/launch authority.
