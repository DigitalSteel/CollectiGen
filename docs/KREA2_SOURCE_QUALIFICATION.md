# MOD-02R1 Krea 2 source qualification packet

Reviewed 2026-11-05. Private research evidence only; no model, adapter or shipped
knowledge update is qualified. The inspected official inference-code commit is
`db3984fbc6e13b34c0064990fc2d95ac64d00058`. Model cards remain dated moving
references; this packet does not pin or possess weight artifacts.

Product fit: distinguish target variants and required resources before future
training/generation guidance, retaining confirmed Image Knowledge, user choices
and the existing model identity, recipe and adapter owners.

## Primary evidence and meaning

| Evidence | Observed fact | Qualification limit |
| --- | --- | --- |
| [Official repository at the inspected commit](https://github.com/krea-ai/krea-2/tree/db3984fbc6e13b34c0064990fc2d95ac64d00058) | Publisher separates an undistilled RAW training base from distilled Turbo inference and recommends RAW-trained LoRAs for Turbo. | Publisher compatibility guidance, not a CollectiGen training result or tested LoRA interchange. |
| [RAW card](https://huggingface.co/krea/Krea-2-Raw) and [Turbo card](https://huggingface.co/krea/Krea-2-Turbo) | Public cards identify v1.0 and community-license access; anonymous pages expose a gated download decision. | No agreement accepted, credentials used or weights acquired. Exact weight revision/hash remains unbound. |
| [Pinned inference source](https://github.com/krea-ai/krea-2/blob/db3984fbc6e13b34c0064990fc2d95ac64d00058/inference.py) | CLI defaults are 28 steps, CFG 4.5, 1024 square and RAW; `main` forwards steps/guidance into sampling. Selecting Turbo does not rewrite these values. | An adapter must bind variant-specific settings explicitly; generic CLI defaults are not the publisher's variant examples. |
| [Pinned encoder](https://github.com/krea-ai/krea-2/blob/db3984fbc6e13b34c0064990fc2d95ac64d00058/encoder.py) and [autoencoder](https://github.com/krea-ai/krea-2/blob/db3984fbc6e13b34c0064990fc2d95ac64d00058/autoencoder.py) | Selected inference path uses Qwen3-VL-4B-Instruct conditioning and a Qwen-Image VAE, separately loaded by repository identifier. | No immutable companion revision is supplied to these loads; never infer that the main checkpoint alone is a complete local resource set. |
| [Pinned dependency declaration](https://github.com/krea-ai/krea-2/blob/db3984fbc6e13b34c0064990fc2d95ac64d00058/pyproject.toml) | Source declares Python >=3.12, torch >=2.9.0 and transformers 4.57.1, plus Diffusers and a CUDA wheel source mapping. | These declarations are not a CollectiGen environment, Windows qualification, memory measurement or installation instruction. No managed dependency was changed. |

The [pinned README](https://github.com/krea-ai/krea-2/blob/db3984fbc6e13b34c0064990fc2d95ac64d00058/README.md)
illustrates RAW inference with 52 steps/CFG 3.5, and Turbo with 8 steps/CFG 0,
constant mu 1.15 and a 2048-square example. These are inference examples, not
training hyperparameters, fit guarantees or automatic application defaults.
Do not transfer them to FLUX.1 Krea, quantized derivatives, another adapter or
all hardware. A future recipe must identify its exact implementation and
effective settings rather than mixing examples from different APIs.

Keep source-code license identity (Apache-2.0 in the official repository)
separate from the checkpoint's named Krea 2 Community License. This packet
records identities only; it makes no legal eligibility or deployment decision.

## Existing CollectiGen boundary

The tracked model-workflow baseline already represents RAW as a training target,
marks its adapter unavailable and retains dated moving primary references. The
existing prompt profiles distinguish RAW and Turbo and leave negative support
adapter-specific. Those settled decisions remain unchanged. This packet supplies
an immutable code anchor, explicit-default discrepancy and companion/dependency
questions; it does not silently edit catalog facts, measured resource estimates,
caption profiles or model/recipe defaults.

The current baseline's resource thresholds were not remeasured. Checkpoint byte
size or parameter count cannot establish available VRAM, peak working memory,
speed or output quality. Existing SDXL/Anima qualification priorities are retained;
research on Krea does not admit a new trainer or promote it over a qualified route.

## Concrete next qualification inputs

Before an implementation child may advertise execution, its existing owners
must freeze the exact RAW training checkpoint, separate Turbo validation target,
every companion/tokenizer revision, source/lockfile/runtime and permitted
acquisition/license custody. Resolve selected-file identities through MOD-01;
do not invent a second model catalog or use a repository name as a file hash.

TRN-03/TRN-04 must select and qualify one actual training implementation and its
caption/conditioning/optimizer/output contract; the official repository supplies
inference code and linked training tools, not a CollectiGen training adapter.
GEN-05/GEN-06/GEN-08 must separately qualify the exact inference/settings/output
path. Test same-fact caption derivation, cancellation, fault/recovery, provenance,
held/missing resources and RAW-to-Turbo LoRA validation at their admitted levels.
Downloads, model execution, hardware calibration and live/private-data use keep
their separate authority gates. No such operation was performed here.

Next bounded research action: inspect an immutable upstream training example and
map its required input/output/settings contract to the existing trainer owner,
without installing it or treating a successful source inspection as execution.
No new implementation or native-trial child is created by this packet.

## Delivery disposition

MOD-02R1 is complete at research/evidence level only. Adoption into the versioned
offline knowledge baseline or a runtime adapter needs its own reviewed producer,
source/export ownership and actual host/package route. Existing MOD-02, TRN and
GEN parents remain open. No runtime version, binary, signed update, release or
README asset change is manufactured for this private research deliverable.
