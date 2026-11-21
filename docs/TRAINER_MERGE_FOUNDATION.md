# Trainer Merge foundation

Owner: [TRN-12](ROADMAP.md). Inspection: 2026-10-15, source base
`71b414cd`, shared dirty checkout. This is an implementation boundary and evidence
ledger, not a competing backlog. Manager's first release remains the priority.

## Scope and architecture decision

Add a separate **Merge** workspace within Trainer, independent of Prepare/Run/
Evaluate and not a training-job prerequisite or standalone application. Existing
`qt_app/training_page.py::TrainingPage` owns those three stages;
`core/training_workspace.py::TrainingWorkspace` is a read-only collections/drafts
catalog. Neither should become the numerical engine. Reusable operations belong
in `core/training_merge.py`, with future explicit family/format adapters for
Anima and Krea 2. No UI entry or real-file execution is connected in this slice.

Product fit: help users reuse compatible model/adapter work within Trainer,
reusing model identity, process/recovery and evaluation owners while preserving
original files, provenance and the user's separate execution/sharing choices.

## Research and reuse checkpoint

Inspected existing owners:

- `core/training_checkpoint_export.py`: exact SDXL recovery-LoRA export, guarded
  no-clobber writing/readback; not general checkpoint conversion or merging.
- `core/training_anima.py`: exact separate Base v1.0 DiT-only training adapter;
  its qualification does not qualify merging or arbitrary variants.
- `core/training_workspace.py`, `qt_app/training_page.py`: catalog/navigation
  boundary. Reuse this application home, not training execution admission.
- [Anima/Krea2 training gap plan](ANIMA_KREA2_TRAINING_GAP_PLAN.md): existing
  dataset/configuration/process owners and family-specific training gaps.

Upstream pages and license files inspected 2026-10-15 (moving `main`, not pinned
implementation dependencies; no source copied, installed or executed):

- [Official Krea 2](https://github.com/krea-ai/krea-2): RAW-trained LoRAs are
  intended for Turbo inference. This does not establish arbitrary RAW/Turbo
  checkpoint blending or every third-party adapter layout. Its
  [code license](https://github.com/krea-ai/krea-2/blob/main/LICENSE.md) is Apache-2.0;
  exact model/artifact licensing must be checked separately.
- [Community adapter merger](https://github.com/cyberdeliaAI/comfyui-krea2-merge):
  advertised mixed-rank concatenation, 2–4 adapters; inspected
  [MIT license](https://github.com/cyberdeliaAI/comfyui-krea2-merge/blob/main/LICENSE).
- [Community checkpoint/baking converter](https://github.com/tritant/ComfyUI_Krea2_ModelMerger_Converter_int8_int4):
  reference only; inspected [Apache-2.0 license](https://github.com/tritant/ComfyUI_Krea2_ModelMerger_Converter_int8_int4/blob/main/LICENSE).
- [Anima training guide](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md):
  training reference, not direct cross-family adapter conversion evidence.

Smallest stock path: existing exporter cannot perform these three operations.
Upstream node installation and real-model execution are outside this slice's
authority; native input/output/cleanup proof remains blocked at that boundary.
Only the missing pure algebra and fail-closed capability query were implemented.
No custom loader, writer, worker, UI, acquisition or scheduler was added.

## Initial arithmetic-only checkpoint and verification map

The following records the first checkpoint. The subsequent
[file capability contract](TRAINER_MERGE_CAPABILITY_CONTRACT.md) extends it with
explicit real-file inspection/preflight and bounded generated-fixture publication;
its component path does not confer production family qualification.

`core/training_merge.py` has no application consumers or filesystem access.
It implements convex checkpoint-tensor blending, mixed-rank concatenation with
explicit per-input alpha/rank/strength, and additive adapter baking for tiny
linear matrices. Concatenated output alpha equals its rank; no SVD compression
or quality promise is implied. Signed strengths are supported. Immutable tuple
inputs are preserved; invalid/nonfinite/oversized shapes and overflow hold.
Cancellation is cooperative between bounded computations and before return;
it is not production worker cancellation or restart recovery.

All arithmetic is standard-library binary64, capped at 4,096 elements per input,
target and concatenated factor, at most four adapters. This is a mathematical
foundation, **not** production BF16/FP16/FP32 kernels or a memory/VRAM estimate.
The project interpreter has no NumPy; the initial NumPy-based test collection
failed and was replaced without installing anything. The current code has no
optional runtime dependency. No quantization, DoRA, rsLoRA, convolution mapping,
file decoding or real family admission is provided.

| Family | Blend checkpoints | Combine LoRAs | Bake LoRAs |
| --- | --- | --- | --- |
| Anima | Unqualified | Unqualified | Unqualified |
| Krea 2 | Unqualified | Unqualified | Unqualified |
| Other / cross-family | Unsupported | Unsupported | Unsupported |

The capability query returns these explicit holds; it cannot authorize work.
Future family adapters must resolve exact format/version, architecture and target
mapping, provenance, alpha/scaling conventions and supported operations before
calling tensor kernels. Matching shapes or a family label alone is insufficient.

Fresh component evidence: **36 passed**, project interpreter, synthetic matrices,
`.tmp/trainer-merge-20261015/component-stdlib.xml`. Tests cover mixed rank and
negative coefficients, equivalent baking, preserved inputs, malformed matrices,
overflow, rank growth, cancellation and the capability holds. The sandbox profile
guard initially failed resolving the checkout; narrow escalation ran the existing
guard successfully. Failed NumPy collection remains in `component.xml`.
Planner preview selected 240 modules through coarse training impact rules; exact
tests were used because the disconnected leaf has no application consumers.
No UI, packaged, real-model, scale or native execution acceptance is claimed.

Structural documentation audit passed with zero broken links/duplicate paragraphs;
TRN-12 roadmap extraction passes. `git diff --check` passes for touched existing
documents. Navigation validation was run with exact new-file allowances and a
process-scoped Git safe-directory override (no global settings changed). It reports
630 errors for other, already-untracked mapped targets in this shared checkout;
none name this slice's three new files. All four new mapped definitions pass the
validator's AST definition check independently. Full navigation validation remains
blocked on parent integration of the other lanes. Log:
`.tmp/trainer-merge-20261015/navigation.txt`. Release changelog integration is left
to the parent so this lane does not change active release inputs.

## Remaining acceptance boundary

Before enabling production work, qualify reviewed family/format adapters, safe
metadata-only inspection, exact input identities and stale guards; reject
cross-architecture mixing unless separately qualified. Preview output precision,
rank growth, estimated RAM/VRAM and free disk with honest unknowns. Require a
new output; reject input aliases/redirects and existing destinations. Reuse the
existing guarded publication/readback and local process/recovery authorities
rather than writing through this mathematical module.

Retain input/output hashes, family/format/version, exact weights/alpha/scaling,
recipe/runtime and unknown source metadata in provenance. Prove cancellation,
OOM/disk-full/crash cleanup, retained partial-output recovery and readback before
registering a result. Unknown or partial results never become usable artifacts.

The Merge workspace should first explain the three goals, selected scope and
compatibility with one clear next action; expose technical controls on demand.
Reuse Models selection, existing job/resource decisions and Training evaluation.
Add a goal-led UI journey and review real entry, delayed progress, result and
recovery at supported 1080p before source acceptance; qualify actual packaged
execution separately. Do not ask for repeated interim builds.

Guided concept transfer is distinct: curate generated style/character/pose images,
then train a new target-family LoRA using existing collections, tagging, duplicate
detection, dataset export and evaluation. Preserve generation provenance and
concept-appropriate diversity. No validated direct SDXL-to-Anima/Krea 2 adapter
converter is established here. No generation or training was started.

Repository handoff: additive source/tests/document and narrow existing-document
hunks only; no staging/commit by this delegated lane. Parent owns integration,
roadmap reconciliation and final verification. No Manager window, shared progress,
root lifecycle, packaging, signing, publication or real-model files changed.
