# Guided language-model training

Planning baseline: 2026-11-04. Canonical scope, priority and completion belong
to `TRN-13` and its children in [the roadmap](ROADMAP.md). This document defines
the proposed connected workflow; it claims no installed or working LLM trainer.

## Outcome and scope

Help a user choose a goal, prepare examples, set up a compatible local trainer,
review an explained configuration, train, compare results and use the selected
model. Small task specialists are a primary use case, not a hardware or product
ceiling. Larger general-purpose/domain models and higher-capability machines
use the same workflow with independently qualified recipes.

Product fit: extend collection/preparation/training with a language-model path,
reusing model identity, Setup, jobs, history and recovery. Keep text evidence
separate from Image Knowledge, preserve original data and user decisions, and
never replace the currently used model automatically.

Proposed home: **Training → Language models**, alongside image training and
Merge. Setup owns environment installation/repair, Models owns resources, and
the training workspace keeps the user's goal, dataset, draft and return context.
This is a proposed module capability within the existing workspace, not a second
application, model catalog, scheduler or generic trainer framework rewrite.

## Guided user journey

| Step | User sees and decides | Saved result / recovery |
| --- | --- | --- |
| Choose a goal | Examples: classify descriptions, extract structured fields, follow a response format, code in a domain, adopt a writing style, or adapt a broader assistant. Define success with representative examples. Explain when prompting or document retrieval better addresses the need. | Named task/project with goal, target behavior, constraints and comparison rubric; reusable for several experiments. |
| Choose model and method | Recommend compatible models for the goal and detected hardware. Explain quality/resource tradeoffs and known, supported and ready states. Compare small specialist and larger-model routes without hiding advanced choices. | Exact base revision, tokenizer/template, license, method and recipe; missing resources become actionable setup steps. |
| Prepare examples | Import selected conversations, instruction/answer records or text; map fields, preview rendered examples, correct or exclude records and review quality warnings. | Versioned dataset draft, unchanged originals, reversible edits, split and source lineage. |
| Set up training | Show missing tools/resources, proposed environment location, downloads/storage/licenses and changes. One approved setup plan runs the dependency chain, reports progress and returns to the draft. Existing compatible installations can be selected. | Isolated pinned environment and readiness receipt; resumable acquisition, failed-stage repair and retained draft. No repeated terminal work for the normal supported route. |
| Review and try | Plain-language presets explain memory, training length and risks. Advanced settings show exact supported values and changes from recommendation. Offer a bounded trial with explicit budget before a longer run. | Frozen dataset/configuration and deliberate trial or full-run request; unsupported values block with an explanation. |
| Train | Show current stage, steps/tokens, elapsed time, measured memory, loss/evaluation, checkpoint status, cautious ETA and Stop. Explain loading/compilation before progress can be estimated. | Durable job and logs, verified checkpoints, explicit failed/stopped/unknown outcomes; compatible resume is a reviewed new action. |
| Compare and use | Compare the base, checkpoints and other task adapters on identical held-out examples. Inspect failures and general ability regressions. Choose a result, clone a run or revise data. | Registered adapter/checkpoint with exact base binding, evaluation and lineage; test in a compatible local runtime or export. Never activate or overwrite the user's current model silently. |

Every step supports Save and return; delayed operations show feedback and preserve
drafts. The primary action advances the current goal. Follow shared 1080p,
keyboard, theme, Help and novice/expert conventions in
[UI and data design](UI_AND_DATA_DESIGN.md). Define a language-training journey
in `docs/UI_JOURNEYS.json` during implementation; compare the mature Training
plan/package/recovery flow. Design review and actual visible acceptance remain
separate from component tests.

## Hardware and capability coverage

Avoid fixed model-size limits. Admission is a versioned capability tuple:
OS, GPU architecture/count/topology, VRAM per device, system RAM/free disk,
driver/runtime, exact model architecture/revision, precision/quantization,
method, sequence length, batch/accumulation, optimizer, adapter targets and
checkpoint/evaluation requirements. Do not add VRAM across devices as if it
were automatically one usable pool. Shared memory/offload is not dedicated VRAM.

| Coverage track | Planned capability and qualification boundary |
| --- | --- |
| Consumer single GPU | First complete SFT + QLoRA recipe; small specialist models, then larger models that demonstrably fit. The user's RTX 5060 Ti 16 GB is an initial target, not a ceiling. |
| Larger single GPU | LoRA at higher precision, larger bases, longer sequences and higher throughput, each with measured headroom and quality evidence. |
| Multiple local GPUs | Qualify supported distributed/sharded training, device selection, per-device memory, collective failure, cancellation, checkpoint publication and restart; reuse stock trainer/distribution tooling. |
| Full-parameter training | Plan for capable hardware through a distinct qualified method; include optimizer/gradient/activation memory, storage and restart costs. Never infer it from successful adapter training. |
| Other OS/GPU families and remote workers | Per-backend qualification and explicit supported/export-only states. Remote execution follows `TRN-06`/`OFF-01` transfer and custody rules; cloud spending is a separate decision. |
| Other objectives | Preference optimization, continued pretraining and multimodal LLMs have separate data/loss/evaluation contracts and later capability decisions. They are not implied by SFT or image-training support. |

Recommendations distinguish documented estimates from measured fit. A bounded
calibration binds to the actual recipe and yields observed peak memory and
throughput, including evaluation/save peaks and other GPU use. It does not
guarantee all later lengths fit. Queue against existing resource admission;
do not unload unrelated models, lower quality settings or retry OOM silently.
Persist training sequence length separately from the model's supported and
deployment context; short-sequence training proves no long-context retention.

## Dataset and experiment contracts

The first import formats are local JSONL conversations and instruction/answer
records with explicit field mapping. Plain text can be staged for review; it
must not be silently converted into instruction examples. Arbitrary document
extraction, synthetic example generation and direct chat-provider imports are
later adapters, not prerequisite feature claims.

The language dataset package must carry stable example/conversation/source IDs,
content fingerprints, schema/transform revisions, rights/permission disposition,
train/validation/test membership, seed/grouping, exact tokenizer/template,
rendered token counts, EOS/padding rules, truncation/packing decisions and loss
masks. Preserve raw source and unknown valid fields separately from the selected
training projection. Extend versioned contracts rather than pretending text
records are image-caption packages or giving text an Image Knowledge identity.

Validate role order, empty or malformed answers, duplicates and conflicting
labels, length/outliers, language/task imbalance, trainable-token coverage and
optional sensitive-data warnings. Group splits by conversation/source/task as
appropriate before derived examples are made; detect exact and near-duplicate
leakage without claiming detection is complete. Preview which assistant or
completion tokens receive loss, template special tokens and any discarded
content. No silent truncation, tool/reasoning-format conversion or packing.
First recipes may explicitly hold unsupported tool/reasoning records.

Users can maintain multiple focused task projects, reuse a reviewed dataset
version, train several adapters against one base, compare experiments and keep
independent winners. Different base revisions require independent bindings.
Evaluation includes task metrics where appropriate (e.g. schema validity,
classification F1 or exact match), held-out examples and a small regression
set; loss alone cannot establish usefulness. Freeze rubric, baseline, budget,
minimum useful improvement and unacceptable regressions before the pilot.
Report inconclusive or worse results honestly. A smaller model is not assumed
better merely because the task is focused.

## Reuse evidence and missing boundaries

Inspected repository sources on 2026-11-04:

| Existing owner | Reuse and concrete gap |
| --- | --- |
| `core/training_workspace.py`, `qt_app/training_page.py` navigation map | Existing collection/draft workspace and return patterns. Its catalog kinds are currently collections/drafts; add an explicit language project rather than repurposing image collections. UI source still needs focused inspection before implementation. |
| `core/training_workflow.py` | Existing readiness/preparation/selection handoff. It imports image-specific services; reuse lifecycle concepts and shared seams, not unmodified execution readiness. |
| `core/training_execution_preparation.py` | Explicitly prepares SDXL with image packages/tokenizers/runtime contract. A language-specific adapter must supply its own exact dataset/model/environment binding. |
| `core/training_presets.py` | Explained recommendations, preview and workload patterns. Image exposures/buckets do not calculate language-token workload. |
| `core/model_resource_registry.py` | Existing portable identity and local-location authority. Its roles and single-resource representation need a compatible extension for language bases, multi-shard manifests, tokenizer/config/template and adapters; no parallel registry. |
| `core/model_workflow_guidance.py`, `docs/MODEL_WORKFLOW_KNOWLEDGE.md` | Versioned evidence, recommendation and compatibility states. Extend image-oriented schemas and applicability for language methods rather than relabeling existing recipes. |
| `TRN-04`, `TRN-08`, `TRN-09`, `TRN-11`, `TRN-06`, `AI-05` | Reuse run/recovery, comparison, measurement and provider boundaries where compatible. Existing first-party LoRA work is SDXL/Anima, not LLM execution; LM Studio integration is inference, not a trainer. |

Keep language parsing, splitting, recipe validation, reconciliation and execution
contracts in `core/`; Qt presents choices and coordinates. Inspect actual Setup,
resource/job/process/checkpoint consumers before assigning final source paths.
No new application entrypoint or ownership-map rewrite is justified by this plan.

## Trainer choice and setup strategy

Prefer a qualified stock trainer over a new optimizer/training engine. Compare
Unsloth Core with Transformers/TRL + PEFT/bitsandbytes for the first SFT recipe.
Provisional preference: Unsloth where it demonstrates a useful memory/throughput
benefit and a stable automatable boundary; retain portable data/config export.
Do not automate another product's UI when a supported code/CLI boundary suffices.

Official sources reviewed 2026-11-04, not pinned release qualifications:

- [Unsloth requirements](https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements)
  describes Windows and RTX 50-series support and minimum memory guidance.
- [Windows installation](https://unsloth.ai/docs/get-started/install/windows-installation)
  describes native Windows, Docker and WSL paths. Choose one supported path per
  recipe; advertised availability is not proof of unattended installation or recovery.
- [TRL SFTTrainer](https://huggingface.co/docs/trl/sft_trainer) documents SFT,
  conversational data, packing and assistant/completion loss controls.
- [PEFT quantization](https://huggingface.co/docs/peft/developer_guides/quantization)
  explains quantized-base adapter training; this is distinct from quantized
  inference. An existing GGUF download is not assumed to be a training source.
- [Unsloth Core license](https://github.com/unslothai/unsloth/blob/main/LICENSE)
  must be frozen with the chosen source; separately review dependencies, model
  and dataset terms, gated access and redistribution rights.

Before custom orchestration, freeze exact revisions/licenses and prove the
smallest authorized stock path: generated data → native train → save/reload →
held-out inference → stop/cleanup. This planning request authorizes none of
those executions or downloads. No stock pilot has run. Only after that evidence
choose the adapter and record unmet stock requirements: guided setup return,
reproducible dataset/config custody, application jobs/recovery and verified
registry/evaluation handoff. Do not rebuild stock capabilities.

Setup uses a separate managed environment or explicitly selected external one;
never install into CollectiGen's own interpreter or change unrelated trainers.
Preview versions, sources/hashes, licenses, disk/cache/temporary/output demand,
network effects and recovery. Review remote scripts/custom model code rather
than executing repository content on import. Approved bounded setup can proceed
through all named dependencies without repeated confirmations; new effects need
new authority. Verify imports, GPU kernels, quantization, trainer and writable
destinations before readiness. Preserve offline operation once provisioned.

## Results, privacy and recovery

Checkpoint metadata binds base, tokenizer/template, dataset/splits, method,
adapter targets, trainer/runtime and optimizer/scheduler/RNG state. Distinguish
an adapter usable for inference from a checkpoint capable of exact resume.
Verify outputs before registration and retain partial/unknown outcomes after
crash or disconnect. Stop and exit must drain owned processes; no automatic
restart after uncertain admission. Keep last verified checkpoints on disk-full,
OOM and interrupted publication; recovery does not overwrite source data.

The first result route loads the verified base plus adapter in its qualified
local evaluation runtime. Export includes provenance and compatibility guidance.
Merging, GGUF conversion and LM Studio/Ollama import each need their own exact
conversion/runtime proof and memory/storage budget, and must not overwrite the
original base. Trained adapters remain separate from image LoRAs in selectors.

Local processing is the default. No automatic upload, telemetry containing
training content, hub publication, library crawl or provider-chat extraction.
Gate credentials and external tracking explicitly. Local Only remains outside
Codex inspection without separate narrow permission, even for debugging;
implementation uses synthetic fixtures. Application privacy settings must govern
future authorized local datasets without turning the assistant's access limits
into a blanket product prohibition. Inspect prompt-bearing errors/logs and
exports for accidental disclosure before offering diagnostic sharing.

## Delivery and acceptance

The roadmap owns the sequence `TRN-13A` through `TRN-13G`. A–F form the first
connected local SFT workflow. G expands qualified capability; it is explicitly
planned scope, not a hardcoded 16 GB limit or a promise that every method works.
Freeze per-slice source ownership and checks only when selected for implementation.

First release acceptance: from the real Training entry, a novice defines a task,
prepares generated examples, completes reviewed tool setup, saves/reopens the
draft, chooses a compatible recommendation, launches a bounded run, sees progress,
stops and resumes where supported, compares held-out base/adapted results and
registers/reloads or exports a verified result. Exercise malformed data, split
leakage, unsupported templates, insufficient memory/disk, missing/gated resources,
setup interruption, source/config drift, OOM, crash, restart and failed publication.
Show accessible expert overrides on the same records, not a separate workflow.

Require deterministic contract tests, affected existing image-training regression
checks, measured native train/save/reload/evaluation/drain evidence, goal-led
1080p journey review and applicable package/offline/upgrade/recovery checks. Retain
versions, synthetic inputs, metrics and failed evidence. Complete the connected
workflow before one consolidated user acceptance request. Source tests do not
establish native, packaged or novice acceptance. Larger/distributed/full-training
tracks independently repeat their affected gates and prove per-device cleanup.

Planning-only validation: structural documentation checks, roadmap extraction
and owned-diff whitespace review. No application tests, installs, model loads,
training or runnable release/version change is required by this document.
