# Output size guidance contract

## Accepted resolution and finishing presentation — 2026-09-18

The user prefers the supplied SwarmUI resolution selector and optional
refine/upscale organization. Revise CollectiGen's existing output controls around
an explicit **Aspect Ratio** selector (common landscape/portrait ratios, Square
and Custom), a clearly labelled size/side-length control and an always-visible
exact **width × height** result. Define which side the size control changes;
changing orientation or ratio must not silently change its meaning. Keep custom
width/height and aspect lock available. Show any adapter alignment/rounding and
distinguish the first-pass canvas from the requested final output.

Present **Refine** and **Upscale** as optional, independently understandable
sections with enabled state and a concise summary while collapsed. List only
qualified choices as executable; explain missing model/adapter requirements and
route to the canonical selector or setup. Keep faithful resizing, generative
upscaling and refinement distinct, show stage order and final dimensions, and
preserve expert controls plus draft values when a section is disabled. Reuse the
existing output planner and GenerationPlan authority; presentation changes do
not grant a new backend capability or silently change prompts, seeds or resources.

Treat desired final resolution as the user's goal. When it exceeds the selected
model/version's evidenced first-pass working range, automatically present a
recommended smaller base canvas plus qualified finishing stages, with a concise
reason and the exact resulting pixels. The user's Anima and SDXL examples motivate
this guidance; they do not establish a universal hard size ceiling or a rule that
every checkpoint needs refinement. Prefer exact model evidence, label conservative
family guidance, and keep unknown profiles honest. Separate image-quality/canvas
guidance from measured memory availability. Suggest refinement only when its
supported stage and purpose fit the request; a faithful resize is not generated
detail, and a generative upscale must not be promised by an unavailable adapter.
Show the plan automatically as the model, ratio, final size or finishing choices
change, preserve expert overrides, and use the existing explicit preview/apply
boundary before changing the request. Unsupported plans offer model/resource
setup or a supported alternative instead of silently enlarging the base pass.

The accepted continuation also includes learning **expected peak VRAM** from
qualified completed execution observations. Present a range, evidence level,
confidence/freshness and headroom against current measured availability for the
whole proposed request and its sequential/concurrent stages. Inputs include exact
model/companions, dimensions, batch behavior, precision/quantization, backend and
adapter versions, attention/offload options, and refinement/upscale stages; video
retains temporal settings. Do not add sequential stage peaks as if all allocations
were concurrent, or omit concurrently resident resources. Hardware/runtime changes
invalidate incompatible observations. Missing sensors or contaminated samples
remain unknown; failed or interrupted runs do not establish a successful peak.

Retain bounded local resource measurements and relevant setting fingerprints
through the existing receipt/profiling owners. A qualified successful run can
refine its exact measured profile and a separately labelled estimate for similar
requests. Similar-setting extrapolation is **Estimated**, never **Measured**, and
must expose its basis and uncertainty. This requires a separately verified
estimator extension to the stricter existing exact-context contract below; do not
relabel today's whole-device samples or shape-only history as qualified peaks.
Do not introduce extra prompt/image retention or upload usage data for this work.
Record explicit OOM outcomes as failed-boundary evidence without automatic retry.
Warn about plausible overrun or narrow headroom and offer a smaller base canvas,
sequential batches or supported lower-memory settings through preview/apply.
Estimates are advisory and cannot guarantee fit or become an unsupported hard
admission block; retain existing qualified live-resource and recovery checks.

This accepted UI continuation belongs to the existing generation output owner;
qualify ratio/orientation/custom edits, model/backend changes, missing stages,
preview/apply round trips and both supported 1080p themes before the consolidated
generation workflow review. The supplied image demonstrates resolution choices;
the refine/upscale direction is the user's preference, not evidence that those
controls were visible in that image. The bounded implementation below does not
complete all accepted finishing adapters or the calibrated memory estimator.

### Image sizing continuation — 2026-09-18

Generate now derives common aspect choices and final-size options from canonical
pixel dimensions, with orientation swap and Custom edits. Generation pixels and
final pixels are visible together. Local advice updates without a registry,
network or GPU read; explicit Preview performs current model/readiness review,
and Apply alone changes the generator canvas. Draft and Saved Setup reloads
reconstruct the selectors from their dimensions and retain the goal preset.

The image-specific `plan_image_output_resolution`, `exact_image_base` and
`image_size_choices` share the admitted adapter's stricter 64-pixel alignment,
2048-per-side generation limit and bounded exact-aspect finishing. An unsupported
ratio is held with a correction path; no crop, padding or looser family alignment
is silently substituted. General and video advice remain separate.

The ordinary finishing choices distinguish **Resize without adding detail ·
Lanczos** from **Refine at generation size, then resize**. The latter still needs
the existing exact SD1/SDXL native-refinement contract; Anima remains held with
faithful resizing and model/setup recovery available. This does not add an
AI-upscaling adapter or final-resolution diffusion.

Readiness shows minimum/maximum observed process peaks and sample count only for
qualified exact-request records. The range is retained history, not a prediction;
admission still uses the highest qualified peak plus the existing reserve and
fresh uncontended resource observation. Before qualification, required peak
memory remains unknown. The unavailable-by-default native verifier and future
similar-setting calibration contract are unchanged.

## Existing output planning and execution contract

Checked 2026-09-17. This is advisory evidence for the shared GenerationPlan,
not a second plan, job, resource, or execution authority. The pure
`core/generation_output_guidance.py` entry point is
`plan_output_resolution(final_width, final_height, *, model_evidence,
installed_stages, detail_preference, modality='image', machine=None,
fit_evidence=None, frame_count=None, fps=None, refine=False,
goal_preset='final_output', request_context=None, current_base=None)`.

The caller supplies an exact selected `resource_id` (`sha256:` plus the full
digest), `catalog_id`, version, `verified=True`, and
`evidence_kind='exact_model'`. A folder name or family hint gives no
model-specific sizing claim. Verified family evidence permits a conservative
family-sized canvas; declared family and configured-folder fallbacks remain
visibly advisory and cannot grant execution readiness. Every proposed stage separately needs an
installed, supported adapter and exact model resource where applicable;
missing stages return a direct setup/qualification action. The result keeps
`final` and `base` dimensions separate and reports `can_execute` only for the
declared shape and installed stages. The existing GenerationPlan must still
perform its normal resource, adapter, source, stale-state, and submit checks.

General advisory planning may approximate the first-pass aspect near the known
model's working area. The executable image projection now requires exact aspect
and admitted alignment. The explicit `faithful` preference requests a separate
resize stage. The general `generative` proposal requires separately admitted
detail-generation capability; the current UI implements only the native
refinement-plus-resize contract below. An unavailable stage remains a proposal,
not an execution promise. Image finishing never substitutes for video stages.

Image goal presets are explicit preview/apply choices. **Lower Memory** halves
the first-pass pixel budget of the smaller of the current draft and conservative
family canvas (down to a 64×64 minimum), preserves
alignment and the reviewed exact final aspect, and uses faithful final resizing.
The displayed base matches the applied base. It can reduce detail/composition
quality and remains an unmeasured lower-work option, never a memory-fit guarantee.
**Quick Preview** keeps
the conservative model canvas and skips finishing; its smaller final output is
shown before Apply. It does not reduce the first pass's memory use or change
sampling settings. **Balanced** retains the requested final pixels using faithful
resize when needed. **Final Output** honors the chosen faithful/generative detail
preference through separately checked stages. None silently changes prompts,
seeds, model/companions, sampler, scheduler or step count. Qualified video recipes
retain their own temporal/canvas limits rather than borrowing image presets.

Implemented image refinement uses the selected exact main model with Swarm's
explicit `PostApply` method. Both diffusion canvases pass the same conservative
family budget. A reviewed control fraction and total step budget determine the
actual second-pass steps; zero effective steps are rejected. Swarm uses the base
seed plus one, retained in execution lineage. Larger final canvases use a
separate faithful Lanczos resize after the refined PNG verifies. This improves
detail at the model-sized canvas; it does not claim to generate new detail at
the enlarged final size. Switching to an independently selected refiner remains
a separate exact-resource binding capability. The raw returned refined PNG,
base metadata, final pixels and complete plan remain separately identifiable.

For video, an explicit faithful final-output goal uses a bounded silent MP4
resize after native verification. Preserve aspect using fit and centered black
padding, retain every observed frame time, and verify the derivative before
Ingest. Generative video upscaling is not implied by this faithful stage.

The bounded initial profiles are deliberately narrow:

| Exact catalog ID/version | Advisory first-pass area | Evidence and limit |
| --- | --- | --- |
| `stabilityai/sdxl-base-1.0` / `1.0` | Around 1024², aligned to 64 | [Stability AI SDXL base card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) and [Diffusers SDXL guide](https://huggingface.co/docs/diffusers/main/using-diffusers/sdxl) document the base/refiner structure and 1024 default. A refiner is a separate stage, not assumed to be installed. |
| `black-forest-labs/flux.1-dev` / `1` | 1024² default, aligned to 32 | [BFL FLUX.1 dev card](https://huggingface.co/black-forest-labs/FLUX.1-dev) demonstrates 1024² generation. [SwarmUI's model guide](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Model%20Support.md) documents broader resolution flexibility up to about 2 MP for its integration; this planner chooses the conservative example area, not a hard model ceiling. |
| `circlestone-labs/anima-base-v1.0` / `Base-v1.0` | 1024² default, aligned to 32 | [Anima model card](https://huggingface.co/circlestone-labs/Anima) reports operation between 512² and 1536². Its broad range is not a quality or memory guarantee for arbitrary aspect ratios. |
| `wan-ai/wan2.2-ti2v-5b` / `TI2V-5B` | 1280×704 or 704×1280, video only | [Wan2.2 official repository](https://github.com/Wan-Video/Wan2.2) documents TI2V-5B as 720P/24 FPS T2V and I2V. The planner keeps 4n+1 frame-count validation and 24 FPS guidance separate from image size. Other final video sizes need a separately qualified video resize/upscale stage; an aspect mismatch also needs an explicit crop/pad decision. |

[AUTOMATIC1111's Hires. fix documentation](https://github.com/AUTOMATIC1111/stable-diffusion-webui/wiki/Features#hires-fix)
describes lower-resolution composition followed by upscale and a second
img2img detail pass; [SwarmUI basic usage](https://github.com/mcmonkeyprojects/SwarmUI/blob/master/docs/Basic%20Usage.md#using-a-refiner--upscaling-images)
likewise exposes refinement/upscale as explicit controls. These are workflow
precedents, not proof that CollectiGen's selected adapter can run a particular
stage. Faithful resize changes pixels without inventing detail; generative
upscale may reinterpret detail and can introduce errors. No path guarantees
artifact-free results.

VRAM guidance has three evidence levels. **Measured** requires independently
qualified, complete successful request-process measurements with no competing
GPU work. Exact computational inputs (including seed, prompts, companions,
conditioning, precision/offload options and finishing), native runtime artifacts,
hardware/driver identity and every stage must match. Reported Swarm capability
and GPU hashes alone do not verify that identity. **Estimated** requires that
same verified context plus a stated basis, remains provisional and never grants
or refuses admission. Otherwise the status is **unknown**. Legacy shape-only
records and sampled whole-device use remain history, not qualified peaks.

Qualified profiles must have an aware timestamp within 30 days. Current free
memory requires valid measured byte counts and an adapter receipt timestamp
within 30 seconds; absent, future, stale and nonfinite observations are unknown.
This timestamp does not guarantee the native sensor's refresh interval. A
comparison needs explicit current absence of competing work. The highest
applicable measured peak, plus a reserve of at least 1.5 GiB or 20%, may report
`limited`; positive free memory never reports fit. A fresh measured zero-free
reading also blocks admission, independently of any peak profile.
[Forge's memory-management implementation](https://github.com/lllyasviel/stable-diffusion-webui-forge/blob/main/backend/memory_management.py)
shows why model residency, offloading and VAE behavior can affect peak use;
a model-family-only VRAM constant would be misleading.

The image UI now observes free VRAM from an already-connected Swarm adapter during
output preview and request preparation. Offline preview remains available. Native
video preparation reads its qualified single CUDA device. Ambiguous, malformed
or unavailable observations remain unknown. Observations carry a timestamp, are
invalidated when their request/connection changes, and remain separate from frozen
request/capability fingerprints. Both execution paths use the existing exclusive
GPU coordinator and AI-runtime reclaim hook, then read memory again before sending
work. A measured zero-free reading blocks submission. The shipped generation
recipes do not yet have exact peak requirements; positive free memory therefore
does not establish fit, and this implementation cannot promise to prevent OOM.

Exact failed receipts classify explicit memory exhaustion without automatic retry.
Image terminal notifications deliver the durable receipt even when the background
worker raised; queued-before-start cancellation remains proven unsubmitted. The
UI retains the draft and offers review of smaller base work and competing memory
use; uncertain server outcomes require recovery/stopped evidence first. Video
recovery keeps the qualified 4n+1 frame count and 49-frame ceiling. Alternative
counts mean sequential jobs, with one image per job. No unmeasured time/storage
estimate is presented. Video Setup's configured minimum free GiB is explicitly
**disk space**, distinct from GPU memory.

Product fit: desired output size is captured first, the shared model-guidance
and GenerationPlan authorities remain in place, and unavailable stages keep a
reviewable recovery action. Generated outputs still enter Ingest as unreviewed
results with exact lineage through the established handoff.

### Observed request costs

Completed image receipts now retain optional elapsed execution/verification time,
retained-file bytes and bounded whole-device memory samples. Sampling uses the
existing session, at most 120 attempts, five-second spacing during stream events,
and a 250 ms socket timeout / 64 KiB response limit. Missing observations never
fail a job. Device names and raw server responses are discarded; only a bounded
identity hash is retained. These samples can miss transient peaks and include
other applications; they are not process peaks or qualified admission limits.

Readiness matches the exact computational payload except seed, all bound resources,
finishing and reported generator capability fingerprint, plus reported GPU identity.
Prompt/input changes invalidate reuse. Up to 256 retained observations are considered
within the existing bounded history reader. Matching runs yield observed time and
retained-file ranges; changed or unknown configurations stay unknown. These are
same-reported-configuration observations, not independent proof of native runtime
binary identity. Queue estimates require a match for every pending candidate and
sum those individual ranges; one base measurement is never extrapolated across
changed steps, prompts or LoRA weights. Queue wait, runtime startup, server copies
and temporary disk space are excluded. No range promises quality, disk sufficiency
or OOM-free execution. Exact peak calibration remains an open MOD-02 qualification.

### Remaining native calibration boundary

The shipped Swarm connection has no independently qualified native runtime or
hardware/driver attestation provider. Its request memory requirement therefore
stays unknown. A saved plan, recipe, recommendation, arbitrary imported record,
or whole-device sample cannot provide that authority. Source and synthetic
checks do not close this hardware gate.

A subsequent separately authorized calibration should inventory only the chosen
runtime/model dependencies, bind their full identities and the selected GPU and
driver, then use one isolated synthetic exact request at a reviewed conservative
canvas. Record process-attributed allocated/reserved memory through load,
diffusion, decoding and finishing; retain measurement cadence, missing-sample
and competing-process evidence, full completion and verified output identity.
Failure, incomplete coverage, unsupported process attribution or competing work
retains an unqualified observation. Do not deliberately provoke OOM, generalize
across settings or promote a single whole-device maximum. Recheck identity,
freshness and resource conditions at admission; separately assess output quality.
No benchmark, runtime launch, install or download is authorized by this protocol.

### Retained process-evidence consumer

`core/generation_memory_evidence.py` implements the bounded consumer contract,
not native instrumentation. `GenerationMemoryEvidenceProvider` uses an explicitly
supplied `NativeMemoryVerifier`; its default verifier returns unavailable without
history, process, runtime-file, socket or GPU access. The existing image adapter
construction wires this lazy provider from `GenerationExecutionService`. Both
Readiness and queued revalidation use the established `assess_resources` path.

`record_memory_evidence(job_id, measurement, expected_receipt_digest=...)` retains
raw evidence only against an exact verified receipt, request and output. It uses
the existing receipt lock, optimistic stale guards, `.previous.json` backup,
atomic publication and exact read-back; it does not create another registry or
model-storage location. At most eight records fit in a job, each no larger than
512 KiB with at most 2,048 raw events, under the existing 8 MiB receipt ceiling.
Unknown schemas/fields and unqualified observations remain raw history. Changed
JSON types, invalid numeric values and oversized records are refused. No stored
`qualified` or `identity_verified` assertion grants admission.

The initial supported trace consists of begin/load/diffusion/decode/finish/end
phase records with strictly increasing elapsed times and monotonic process-wide
high-water counters, no resets, gaps, dropped events or competing GPU work, and
one request/runtime/device/process identity. Completion, output binding, wall and
elapsed time, all-allocation coverage and measurement provenance must be checked
again by a trusted verifier. A typed current attestation binds the exact trace
hash, loaded runtime/hardware/driver identities and current backend incarnation;
the consumer never reconstructs that attestation from JSON. Allocator-only or
polled whole-device measurements cannot satisfy this contract. Synthetic injected
attestations prove only consumer behavior, not real Windows telemetry feasibility.

History review first bounds all matching evidence-bearing jobs (maximum 16) and
the aggregate exact image/sidecar/raw-output verification size (64 MiB) before
reading output content. Bounded handle reads enforce the remaining total even
if files grow after the initial stat checks. Exceeding any bound makes the whole
review unavailable; no partial optimistic profile is selected. Current identity
drift during a multi-record review similarly invalidates the entire review.
Malformed or changed evidence stays outside admission; image recovery does not
silently repair, delete or qualify it.

The optional read-only Swarm companion has separately approved repository-source
work, but no companion installation or live access follows from this consumer.
Actual native loaded-artifact attestation, process-wide high-water instrumentation,
platform feasibility and qualified measurement issuance remain unimplemented.
They need their own source contract and later narrow runtime/model/process/GPU
authority before the bounded calibration proposal can run.
