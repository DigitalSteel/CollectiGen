# Language-training stock adapter and dataset contract

TRN-13A1, 2026-11-04. This is a research/design deliverable under TRN-13A.
No application, trainer, compatible environment or supported hardware tuple is
qualified. The original [language-training plan](LLM_TRAINING_PLAN.md) and
TRN-13A execution requirement remain authoritative and open.

## Adapter decision and dependency evidence

Retain the existing preference for code-based Unsloth Core as the first SFT +
QLoRA candidate, with stock TRL/PEFT as an independent control and portable export
route. This is an admission candidate, not a measured performance winner.
Do not automate Unsloth Desktop/Studio or introduce a training engine.
[Official Windows documentation](https://unsloth.ai/docs/get-started/install/windows-installation)
distinguishes Core's Conda, Docker and WSL routes from its UI products. First
candidate: an isolated native Windows x86-64 Python 3.11 environment. Docker/WSL,
other OS/GPU families and distributed training require distinct admission.

[Unsloth 2026.11.1 package metadata](https://pypi.org/pypi/unsloth/2026.11.1/json)
declares Apache-2.0 and these direct bounds. The research snapshot records exact
response identities; the observed latest versions are not a compatible lock.

| Dependency | Core 2026.11.1 bound | Latest observed | Disposition |
| --- | --- | --- | --- |
| Torch | >=2.4.0, <2.15.0 | 2.15.0 | Outside bound |
| Transformers | >=4.52.4, <=5.17.0, with named exclusions | 5.22.1 | Outside bound |
| TRL | >=0.18.2, <=1.15.0, excluding0.19.0 | 1.17.1 | Outside bound |

Reference TRL 1.15.0 is within the direct TRL bound. Its pinned
[SFTConfig source](https://github.com/huggingface/trl/blob/v1.15.0/trl/trainer/sft_config.py)
contains max_length, packing, eval_packing, completion_only_loss and
assistant_only_loss. This is static API evidence, not a full dependency solution.
[Versioned TRL documentation](https://huggingface.co/docs/trl/v0.29.0/en/sft_trainer)
explains conversational/prompt-completion loss modes and template-mask needs;
the selected version must prove exact rendering/masks before execution. The
[PEFT quantization guide](https://huggingface.co/docs/peft/developer_guides/quantization)
separates quantized-base preparation from LoRA adaptation. Existing GGUF inference
files are not automatically a training source.

Observe PEFT0.21.2, bitsandbytes0.50.2, Transformers5.22.1 and Torch2.15.0 only
as reference metadata. Do not combine these latest versions into a proposed
working environment. Core/TRL metadata reports Apache licensing, bitsandbytes
MIT, and Torch a composite license expression; exact wheels, bundled dependencies,
model and dataset permissions still need their own review. The pinned Unsloth
main commit is a source reference, not proof that it produced a PyPI wheel.

## Proposed data and loss boundary

| Authority | Required immutable fields and behavior |
| --- | --- |
| Project | Stable project/task ID, goal, rubric, constraints, draft revision and selected run; no image-collection or Image Knowledge identity for text. |
| Raw sources | Explicitly selected source IDs, raw byte hashes, permission disposition and preserved unknown fields; generated fixtures for assistant work. No library crawl, private chat import or Local Only access. |
| Example projection | Stable example/conversation/group IDs, transform revision, explicit role/content or prompt/completion mapping, exclusions and reversible corrections. Plain text needs a separate reviewed objective. |
| Splits | Frozen seed and group/source partition, duplicate/near-duplicate disposition, immutable train/validation/test IDs and fingerprints; no automatic reshuffle or held-out leakage on resume. |
| Model | Exact base repository/revision and all shard/config hashes, tokenizer revision/files, special tokens and template hash; license/access disposition and qualified architecture. No model name alone or silent remote-code trust. |
| Token/loss plan | Exactly one template application, explicit EOS/padding, training sequence length independent of deployment context, actual rendered token counts, per-token loss labels/masks, truncation/exclusion and packing boundaries. No inherited trainer defaults. |
| Conversational SFT | Explicit assistant-loss policy. Prove template-generated assistant spans and nonempty supervised labels. Preserve tool-call structure as data without executing tools; unsupported roles/templates block rather than flatten silently. |
| Prompt/completion SFT | Explicit completion-only or full-sequence objective, consistent with selected user intent. Validate prompt boundary, EOS and masked tokens after exact tokenizer/template processing. |
| Packing | Initially off for the qualification recipe; any enabled packing must prove masks, boundaries and held-out equivalence. Record padding/truncation decisions and prohibit silent data loss. |

These fields define a contract to implement after parent A admission. They do
not claim that a parser, tokenizer, dataset package or model adapter exists.

## Existing consumers and reuse limits

| Existing source | Reuse and unmet requirement |
| --- | --- |
| core/dependencies.py::DependencyService; Setup consumers in qt_app/pages.py | Existing installation/repair and explicit resource decisions. Needs a separate locked language environment and import/kernel/readiness evidence; never install into CollectiGen's managed project/runtime environment. |
| core/model_resource_registry.py | Retain one resource/location authority. Exact language base shards, tokenizer/template and text adapters need an admitted extension, not a parallel catalog. |
| core/background_jobs.py::BackgroundJobManager | Existing observed resource work and execution scope. Admission must preserve accepted outcome custody, cancellation and GPU-use policy; no second scheduler. |
| core/training_process.py::TrainingProcessService | Existing process inventory/journal, owned Windows job and stop/recovery primitives. File explicitly says synthetic-qualified, with no real application trainer entry; its process exit is not a verified training result. |
| core/training_execution_preparation.py | Currently prepares exact SDXL launches. Language readiness cannot reuse image packages/tokenizers/recipe validation unchanged. |
| core/training_run_recovery.py | Existing saved review/process reconstruction; imports SDXL recipe and image package services. Language checkpoints need their own verified binding before adoption. |
| core/training_workspace.py | Existing collection/draft catalog and return patterns. Language projects need an explicit kind; no relabeling image collections. |

## Exact resume point and acceptance gates

Supported execution tuples: **none**. The RTX5060Ti16GB from the original plan
is an initial candidate, not a model-size ceiling or measured fit. No installed
model, dataset, driver, available VRAM or process was inspected here.

Before an exact pilot request, resolve and hash a complete compatible wheel and
native-runtime lock, including Unsloth Zoo, Triton Windows, CUDA/driver/GPU
architecture and build tools. Select exact licensed model/tokenizer/template
commits and generated dataset projection/splits. Freeze precision/quantization,
adapter targets/rank, optimizer/scheduler, sequence length, batch/accumulation,
seed, output paths, step/time/memory/disk budget, held-out rubric and recovery
expectations. Direct constraints above are necessary, not sufficient.

Separately authorized stock execution must prove import/kernel/quantization,
train, verified save, fresh-process base-plus-adapter reload, identical held-out
evaluation, bounded stop, checkpoint/resume-state identity and cleanup of owned
processes. Preserve optimizer/scheduler/RNG/data progress for resume; an inference
adapter alone does not prove exact continuation. Capture measured memory peaks
through evaluation/save and report poor or inconclusive quality honestly.

Reject incompatible locks, unsupported masks, missing model shards, invalid
permissions, split leakage, OOM, unconfirmed writes or cleanup ambiguity. Do not
retry automatically, reduce quality settings, unload another model, replace the
user's active model, publish to a hub or launch remote/cloud work. Retain partial
outputs and the last verified checkpoint with exact failure/resume identity.

TRN-13A remains open until its original stock proof and supported-tuple criteria
are satisfied. B/C dependencies are not made ready by this research child.
No software/module version, binary, updater or README release change is justified.
The actual public Training host remains unbound under the existing delivery row.
