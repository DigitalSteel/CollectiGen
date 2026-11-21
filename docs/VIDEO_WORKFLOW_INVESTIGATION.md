# Video workflow investigation

**Owner:** [VID-01 / C5](ROADMAP.md). **Evidence date:** 2026-09-14.
**State:** Investigation complete; product direction and VID-02 through VID-05
scope accepted by the user on 2026-09-14. Production implementation remains open.
No video feature, codec, installed adapter or live generation is qualified here.

## Recommended decision

Implement a short, silent **image-to-video and text-to-video workflow using
Wan2.2 TI2V-5B through a separately owned local ComfyUI runtime**. Image-to-video
comes first in the journey because it reuses collected/generated images. Both
intents must reach playable verified results before the implementation milestone
is handed off. Do not require broad image-generator or model-catalog completion
when a bounded shared service can satisfy the exact dependency.

Product fit: extend collected images and reviewed knowledge into short videos
through the existing resource registry, goal planning, shared jobs and recovery,
preserving exact source evidence, temporal scope and image/model lineage.

Accepted roadmap sequence: `VID-02` temporal foundation, then `VID-03` complete
Wan workflow. Evaluate LTX separately under `VID-04`; clip-training admission
under `VID-05`. The user accepted these scopes on 2026-09-14. They remain
unchecked production/admission work with their recorded dependencies and gates;
this decision does not start implementation, install models or execute jobs.
Retain all four within the pre-v1 boundary until completed, narrowed or
explicitly reviewed but not planned.

The initial scope permits one local GPU job at a time: one selected image or
one text goal produces one short silent result. Qualification covers both
intents in separate sequential jobs, then bounded serial batches after the
single-result paths pass. It includes prerequisite acquisition under chosen policy,
configuration review, output playback/comparison and restart/cancel recovery.
It excludes audio, arbitrary video editing, clip extension and video training.
Those exclusions apply to this first implementation, not an unrecorded decision
to remove them from the roadmap.

## Evidence and version boundary

The following remote code HEADs were read with `git ls-remote` on 2026-09-14.
They identify investigation snapshots, not installed or admitted runtimes.
Web documentation is a dated observation and may evolve separately from code.

| Component | Observed exact code revision | Role |
| --- | --- | --- |
| [Wan2.2](https://github.com/Wan-Video/Wan2.2/tree/42bf4cfaa384bc21833865abc2f9e6c0e67233dc) | `42bf4cfaa384bc21833865abc2f9e6c0e67233dc` | Model publisher inference reference |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI/tree/b00584967778871f329c2d31190a5e9b767b8366) | `b00584967778871f329c2d31190a5e9b767b8366` | Proposed external graph executor |
| [LTX-2](https://github.com/Lightricks/LTX-2/tree/a95ab856bf29407b6b066ede0abe1846050db56c) | `a95ab856bf29407b6b066ede0abe1846050db56c` | LTX-2.5 pipelines/trainer reference |
| [musubi-tuner](https://github.com/kohya-ss/musubi-tuner/tree/e0cbd8f3dfe38365b10f8bc790b980f8894e8ba1) | `e0cbd8f3dfe38365b10f8bc790b980f8894e8ba1` | Separate Wan training candidate |

Wan's upstream TI2V-5B model repository was observed at
[`921dbaf3f1674a56f47e83fb80a34bac8a8f203e`](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/tree/921dbaf3f1674a56f47e83fb80a34bac8a8f203e).
Comfy's repackaged transformer is separately identified at
[`e291a0da71012f6b8453da2150845153edf0cd92`](https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/blob/e291a0da71012f6b8453da2150845153edf0cd92/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors).
These layouts are not interchangeable identities. Production admission must
resolve every model, encoder, VAE, workflow template, codec and runtime dependency
to immutable revisions and full artifact hashes, record their licenses, and
verify their actual bytes. No model artifact was downloaded or locally hashed.
LTX weight revisions, template hashes and complete runtime locks remain
unresolved admission inputs, rather than implied by a family/version name.

## Dated capability and decision matrix

All entries below describe publisher/tool documentation, not CollectiGen
support. **Catalog evidence** exists for every row; **CollectiGen video data
preparation, training and generation are unimplemented** for every row.
Evidence about one variant or tool cannot establish a neighboring capability.

| Exact family / variant | Generation and conditioning evidence | Training / data evidence | Proposed disposition |
| --- | --- | --- | --- |
| Wan2.2 `TI2V-5B` | One 5B model supports T2V and single-image I2V; 720p/24fps publisher target. Native Comfy graph uses matching Wan2.2 VAE and UMT5 encoder. | Generation availability is not a 5B trainer contract. No admitted trainer in CollectiGen. | First local generation candidate, `VID-03`. |
| Wan2.2 `T2V-A14B`, `I2V-A14B` | Separate high/low-noise experts; 480p/720p paths. Comfy also documents a 14B first/last-frame example; do not generalize that to TI2V-5B. | Musubi documents experimental Wan2.2 **14B** LoRA tasks and expert/timestep distinctions. Its VAE differs from 5B's. | Higher-resource variants and first/last conditioning outside starter scope. |
| Wan2.1 `T2V-1.3B`, `FLF2V-14B`, `VACE` | Older small T2V option; distinct first/last and editing/control models. These are not Wan2.2 TI2V capabilities. | Musubi separately documents Wan2.1 tasks. | Keep attributed alternatives; no automatic downgrade or generic V2V claim. |
| Wan2.2 `S2V-14B`, `Animate-14B` | Audio-conditioned generation and character animation/replacement are separate tasks with separate inputs. | Driving-video processing is not general clip-training support. | Outside first silent workflow; retain for explicit later scope review. |
| LTX-2.5 22B, in LTX-2 repository | Official pipelines cover T2V, I2V, V2V and audio/retake paths; frame-indexed image conditioning permits keyframe workflows. Earlier LTX-2/2.3 layouts require distinct evidence. | Publisher supplies LoRA/full fine-tuning infrastructure; it requires separate hardware, dataset and runtime admission. | `VID-04` second-family qualification; `VID-05` training candidate, not default on this GPU. |
| HunyuanVideo-1.5 8.3B | Documented 480p/720p T2V/I2V and separate super-resolution variants; publisher lists 14GB with offloading and Linux reference requirements. | Publisher released training and LoRA code. | Reviewed alternative, not selected for first implementation; Windows qualification and model terms remain separate. |

Primary evidence: [Wan2.2 model publisher](https://github.com/Wan-Video/Wan2.2/blob/main/README.md),
[native Comfy Wan workflows](https://docs.comfy.org/tutorials/video/wan/wan2_2),
[Wan2.1](https://github.com/Wan-Video/Wan2.1/blob/main/README.md),
[Musubi Wan training](https://github.com/kohya-ss/musubi-tuner/blob/main/docs/wan.md),
[LTX-2.5 model card](https://huggingface.co/Lightricks/LTX-2.5),
[LTX pipelines](https://github.com/Lightricks/LTX-2/blob/main/packages/ltx-pipelines/README.md),
[LTX trainer](https://github.com/Lightricks/LTX-2/blob/main/packages/ltx-trainer/README.md),
[HunyuanVideo-1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5).

The newer [Wan-Animate-2](https://github.com/Wan-Video/Wan-Animate-2)
is a separate image-plus-driving-video motion-transfer candidate. It does not
replace the selected I2V/T2V model, and its publisher's Comfy integration remains
an open item. Keep it outside the 16GB starter scope. The Comfy 14B I2V tutorial
also contains loader prose referring to T2V files: resolve the actual pinned
workflow and matching I2V artifacts at admission, not that ambiguous prose.

### Tool connection and licensing decision

Prefer an external ComfyUI graph/API adapter over incorporating inference code.
Its native workflow is the concrete first Wan path; preserve exact graph data
and map only the admitted nodes/settings. SwarmUI remains a future facade over
qualified backend capabilities. Forge/A1111 and SD.Next image contracts do not
establish video parity. Existing kohya_ss/sd-scripts and OneTrainer integration
does not establish Wan/LTX training support; Musubi and LTX trainer are distinct
admission candidates. The design must provide manual neutral export when
readiness fails; video export is not implemented today. A failed connection
must never switch engine or install a hidden runtime.

Keep engine licensing separate from weights, encoders, codecs and generated
outputs. Wan2.2 publishes Apache-2.0 terms; LTX publishes an
[LTX-2.x community license](https://github.com/Lightricks/LTX-2/blob/main/LICENSE)
with commercial and redistribution conditions. Hunyuan has its own
[model terms](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5/blob/main/LICENSE).
The first workflow should acquire user-selected dependencies rather than bundle
models. Redistribution or selectively incorporating code needs exact component
review; an external process is not an exemption from applicable terms.
[FFmpeg's build/license conditions](https://ffmpeg.org/legal.html) also vary with
enabled components. No redistribution or commercial-use clearance is claimed.

## Machine-aware first workflow

Read-only observations on this host: RTX 5060 Ti, **16,311 MiB total / 9,723 MiB
free VRAM**, driver 616.92; **63.3 GiB RAM**, **189.70 GiB free on D:**. Free space
and memory are transient. No processes were stopped, model folders enumerated,
tool configurations read or GPU workload started. These OS observations do not
prove an installed-ready recipe, compatible Torch build or useful output.

The native [Comfy Wan guide](https://docs.comfy.org/tutorials/video/wan/wan2_2)
says the 5B workflow should fit 8GB with native offload. Wan's standalone
publisher CLI documents a 24GB path. These are different implementations,
not contradictory measured limits. The inference is that native Comfy TI2V-5B
is plausible on this 16GB card; qualification must prove it. Do not promise
the standalone CLI fits or infer throughput from the existing caption benchmark.

Proposed first calibration: one synthetic image and one text goal, landscape
1280x704, 24fps, 49 frames (about 2.04 seconds), batch one, native offloading,
matching 5B VAE and the published FP8 UMT5 recipe. Validate allowed geometry,
frame-count alignment and sampler settings against the pinned graph before
running; these settings are proposed test inputs, not a tested preset. Then
compare a 121-frame run if capacity permits. Display both requested seconds and
actual frame count/duration; never change fps as a disguised quality/speed fix.
Record loading, denoising, decode, encode and verification timing separately,
peak VRAM/RAM, storage and user-reviewed motion/identity quality.

The three published Comfy starter weight files total approximately **18.15 GB
decimal**, before runtime, temporary downloads and outputs: roughly 10GB
transformer, 6.74GB encoder and 1.41GB VAE. Resolve exact sizes during acquisition.
Reserve staging plus final bytes if promotion needs a copy; reuse verified
existing resources via `MOD-01`. Never download the entire upstream repository
merely because the selected workflow needs three files.

For comparison, the [official LTX Comfy node project](https://github.com/Lightricks/ComfyUI-LTXVideo)
documents a 32GB+ VRAM / 100GB+ disk baseline. The LTX trainer documents separate
low-memory and larger-memory configurations. Optimizations do not prove a
particular 16GB recipe. LTX remains a qualification alternative with its own
resource plan, not an automatic substitute or a request to buy hardware.

| Machine / transient condition | Proposed guidance |
| --- | --- |
| This 16GB CUDA device, recipe/resources qualified | Offer short Wan I2V/T2V, explain offload/latency uncertainty and preserve expert settings. |
| Constrained free VRAM / competing job | Queue through shared jobs; offer a reviewed smaller plan only if qualified. Recheck before launch. |
| Larger CUDA GPU / matching measured recipe | Offer longer clips or an admitted higher-capability model with measured tradeoffs; do not equate capacity with quality. |
| CPU-only, unsupported backend, unknown capacity | Preserve neutral planning/export; local execution unavailable until a tested recipe exists. No cloud fallback. |
| Low disk, missing model, incompatible runtime | Show exact requirement and canonical Setup/acquisition action; retain the user's plan. |
| Stale measurements or changed model/runtime | Mark estimates stale and offer bounded calibration; do not reset overrides. |

## Proposed neutral temporal contract

Version as a media extension, **`collectigen.video-proposal.v1`**, separate from
existing image schemas and the current training manifest. These names are design
fields, not new production serializers. Unknown fields round-trip; an unknown
schema/capability remains inspectable/exportable but cannot execute. Do not
migrate image sidecars or modify source image facts during video introduction.

| Record | Minimum contract and invariants |
| --- | --- |
| Source asset | Stable asset ID, immutable full-file hash, byte length, stream ID, exact raw metadata payload, format/probe provenance, privacy disposition. Locations are replaceable references, not identities. |
| Timing | Integer PTS plus rational time base, stream start offset, duration, frame count and nominal/average fps as separate observations. Preserve VFR timestamps; do not infer time solely from frame number/fps. Reject ambiguous presentation order pending explicit normalization. |
| Derived frame / clip | Source asset + stream + presentation timestamp/ordinal + decoder identity + transform digest + output hash. A crop, resize, trim, resample or transcode creates a derivative with an explicit mapping to the source timeline. |
| Knowledge | Confirmed/proposed/rejected evidence, source and reviewer, subject/track owner, and whole-clip/frame/half-open interval scope. Occlusion, shot changes and uncertainty remain explicit. Frame facts do not become clip-wide facts; source-image identity evidence does not confirm generated frames. |
| Captions | Versioned projection profile, exact selected intervals, ordered segments, target/method applicability, projection loss report, omitted/uncertain evidence. Preserve full source knowledge and all distinct confirmed facts. |
| Conditioning | Typed start/end/reference frame or audio/pose/control asset, source digest, requested timeline position, strength, transform and capability version. Unsupported conditioning blocks that plan; never silently drop it. |
| Request | New/variation/reproduction intent; source state digest; exact prompts/negative prompts; goal/motion/camera text; seeds; model/resource hashes; width/height; fps; frames; audio policy; ordered stages; template/adapter/runtime versions; overrides; full translation/loss report; expected output and storage budget. |
| Training manifest | Source clip identities and ranges, source-to-sample temporal mapping, caption profile, target/method versions, split groups, transforms, conditioning, repeats/weights, cache provenance and expected model lineage. Still-image examples remain explicitly images. |
| Output receipt | Job/attempt/remote prompt IDs; request, template, source and resource digests; exact returned metadata; verified file/stream/timing/decoder facts; source/model/training lineage; verification state and recovery journal. |

Preserve PTS rather than DTS for presentation order. For a 90kHz source with
PTS `[9000,12003,18009]`, normalized seconds are
`[0,1001/30000,3003/30000]`: the third frame is not simply `2/fps`.
Duration requires the final frame's duration or validated stream endpoint,
not just its timestamp. Still-image orientation, aspect fit/crop, color space,
alpha compositing and resampling are explicit transforms with preview; a start
image remains unchanged. Frame interpolation is a distinct generated derivative.

Temporal consistency is an outcome to evaluate, not a metadata assertion:
compare subject identity, motion continuity, flicker, geometry and shot cuts.
Reference/track associations stay proposals until reviewed. Training split
groups connect the same source clip, overlapping segments, extracted frames,
derivatives and known duplicate/re-encode relationships transitively. Default
to holding connected groups in one split; disclose deliberate overrides and
unknown cross-source similarity instead of claiming leakage-free data.

## Adapter, job and recovery proposal

Reuse `GenerationResource`, `GenerationStage`, `GenerationInput` and loss
vocabulary from [the generation contract](GENERATION_ADAPTER_AUDIT.md).
Extend the neutral request owner `GEN-08` and readiness owner `GEN-05`; use
`GEN-06`'s external-adapter boundary and `PERF-03`'s jobs. No second scheduler,
model registry, setup wizard or image-data writer. The video asset companion
uses shared authority/recovery services; the disposable search/preview index
never becomes the only home of temporal knowledge.

An admitted adapter advertises exact tasks, input types, frame/geometry bounds,
code/runtime and node versions, quantization, output streams, cancellation scope
and genuine resume support. Export maps every setting to supported, translated,
approximated, untranslated or unsupported. Retain the original request/graph;
loss that changes intent requires a reviewed plan before execution.

[Comfy server routes](https://docs.comfy.org/development/comfyui-server/comms_routes)
provide prompt submission, node capability inspection, queue/history and live
messages. Persist the local attempt before submission and returned prompt ID
before presenting a running state. A lost acknowledgement means **submission
uncertain**, not permission to repeat it. Reconcile only the owned job; never
enumerate other users' histories/media as a recovery shortcut.

The observed [server source](https://github.com/Comfy-Org/ComfyUI/blob/b00584967778871f329c2d31190a5e9b767b8366/server.py)
includes job-specific cancellation routes, while older adapters may expose only
an interrupt of the current workflow. Probe and qualify the exact behavior.
Use ID-scoped cancellation where proven; an older global interrupt requires
exclusive owned runtime/job proof. Never interrupt somebody else's work.
Server/node cache reuse does not establish mid-denoising resume.

| Event | Required result |
| --- | --- |
| Pending cancel | Remove only owned pending request; keep request and cancellation receipt. |
| Running cancel, OOM, disk full, process crash | Stop/contain owned work, retain logs/journal and partial artifacts, register nothing incomplete; show stopped/failed and a deliberate retry. |
| App restart / disconnect | Reattach to the same verified runtime and job if it exists; otherwise reconcile unknown state. Never auto-submit a duplicate. |
| Changed source/template/model or lost workspace | Invalidate affected execution proof, preserve old plan, offer replan/recovery; never apply stale results to a new source. |
| Completed message | Enter verification; a message, filename, thumbnail or nonzero length is insufficient. |
| Corrupt/partial output, unexpected stream, escaped path, collision | Quarantine owned candidate, report reason, preserve evidence and existing destination; no registration. |
| Verified result / repeated completion | Reserve destination, verify then promote with journal/read-back; register idempotently by attempt/request/output identity. Recovery must repair or roll back each interrupted phase. |

Output verification requires a contained regular file (no path traversal,
symlink/reparse escape or unexpected external reference), full-file hash, exact
request identity, expected video/audio stream policy, decoded dimensions,
timestamps/frame count/duration within the explicit recipe tolerance, bounded
full decode through the end, and safe playback. A metadata-only probe cannot
prove decodability. Use time/memory/output limits on the decoder, allowlisted
local inputs and no network media resolution. [ffprobe](https://ffmpeg.org/ffprobe.html)
can inspect streams/frames, but interval seeking is not proof of exact frame
selection or full-file integrity. Full decode remains an implementation gate.

## Bounded storage, offline operation and migration

Metadata listing is paged (proposal: at most 100 visible rows), with one active
preview decoder and a byte-bounded LRU cache. Do not decode every clip while
filtering or expose all frames as independent library images. Incremental
fingerprints/receipts key source, transform, decoder and semantic recipe;
compatible app updates must not invalidate all clips.

At 1280x720, 121 RGB8 frames consume **334,540,800 bytes (319.04 MiB)** before
tensor/decoder overhead. Two buffers are about 638 MiB per clip; a batch of ten
would exceed 6 GiB if all decoded buffers were retained. Use sequential batches
and streaming decode. Reserve compressed output plus temporary decoded/cache,
encoding, dependency staging and recovery budgets; compressed MP4 size alone is
not a safe space estimate. FP16/float tensors can cost more. These are arithmetic
bounds, not measured peaks or a guaranteed encoded bitrate.

Missing models, codecs or runtimes get an exact acquisition preview with sizes,
hashes, destination, source/license and retry/staging requirements. After
installation, local plans, help, playback and execution work offline with the
qualified dependency pack; stale web advice stays visible as stale. Internet
connectivity is permitted for deliberate setup/enrichment and does not grant
upload permission. No firewall or broker-isolation gate is introduced.

Existing image records round-trip untouched. Video collections require an
additive versioned media schema and separately qualified migration/recovery
before import. Unknown media versions remain opaque, not flattened to images.
Local Only remains excluded from agent inspection; future application services
must preserve its boundaries in derivatives, thumbnails, logs and manifests.

## Beginner and expert workflow sketches

1. **Choose a goal.** Select an image and choose Animate Image, or choose New
   Video and enter a text goal. Show the exact selection, source thumbnail,
   desired subject motion and optional camera motion. No facts are auto-confirmed.
2. **Review the recommended plan.** Show model, silent output, approximately
   two-second starting clip, resolution and expected resources, with the reason
   it fits the machine. Missing prerequisites link directly to Setup. The source
   transform preview offers fit/crop with visible consequences.
3. **Inspect or adjust.** Expert details expose the same plan's seed, frame
   count/fps, geometry, sampler, offload, supported conditioning and translation
   report. Save a named configuration; Restore Recommendation reverses edits
   without touching the source. Unsupported controls explain the missing capability.
4. **Review acquisition and run.** Show destination, resource/storage checks,
   permitted setup actions and exact submission. User-selected automation may
   join those steps; it never changes the plan or bypasses readiness.
5. **Compare results.** Play source/result and two attempted clips with aligned
   seek/play controls, mute/status disclosure and lineage. Retain/retry/export
   acts on the exact result; failures explain recovery. Returning to Dataset or
   an image editor preserves selection and original Image Knowledge.

The user accepted the scope and follow-up IDs on 2026-09-14, completing C5's
product review. A later
`VID-03` manual review covers I2V identity/motion, T2V usefulness, playback and
the normal cancellation/restart experience in one consolidated pass. There is
no useful application clicking test for this research-only milestone.

## Executed experiments and remaining gates

[test_video_contract_proposal.py](../tests/test_video_contract_proposal.py)
is a self-contained executable design model with fabricated metadata and
verification receipts. It imports no product media service and performs no
media/process/network I/O. It is deliberately **not** a production validator.

| Experiment | What it can establish | What it cannot establish |
| --- | --- | --- |
| Rational/VFR time, invalid timestamp inputs | Exact proposed timing arithmetic and refusal rules | Actual decoder timestamps, codecs or seek behavior |
| Caption scope and raw/unknown-field round-trip | Frame/proposal exclusion and retained synthetic values | A media migration or real knowledge writer |
| 10,000 linked metadata records | Transitive split conflict detection in the design model | Perceptual duplicate detection or application latency |
| 100,000 lazy records, 100-row cap, cancellation | Bounded model consumption | Qt scrolling, process cancellation or persistent cursors |
| Hardware/storage/stale-recipe scenarios | Explanation states and preserved custom choices | Real model memory fit, performance or creative quality |
| Corrupt/partial/mismatched output receipts, crash/OOM/disk/cancel | No modeled registration until every gate passes | Codec validation, physical faults, atomic writes or actual idempotent transactions |
| Restart/unknown submission/source change | Proposed reconcile/reattach/stale decisions | Live server recovery or mid-generation resume |

Verification map: this memo + linked model contract + C5/VID roadmap text use
documentation audit and targeted roadmap read-back; the new test module uses
only its focused pytest run. `tools/test_suites.py plan` selected that one
module, no application suite or visual gate. Existing unrelated roadmap edits
do not enlarge this scope. No code, schema, dependencies or release inputs in
the application changed; existing image test evidence need not be replayed.

Fresh verification on 2026-09-14: **37 focused tests passed in 0.13 seconds**;
the three-document audit passed with zero broken links and zero duplicate
paragraphs; `VID-01` through `VID-05` passed targeted roadmap read-back;
`git diff --check` passed. The tests remain design evidence only.
All production gates remain with the accepted IDs: physical acquisition rollback, actual decoder/codec
faults, output promotion recovery, Windows/CUDA/runtime compatibility,
end-to-end I2V/T2V, scale/latency measurements and subjective output review.
Source checkpoint for this investigation: `d8cc4065`, with the pre-existing
unrelated roadmap paragraph relocation preserved. After accepting the direction,
the user authorized a scoped local C5 commit. Push and release remain separate.
