# MOD-02R2 Krea 2 upstream training boundary

Reviewed 2026-11-05. Research only; the inspected example is not an admitted
CollectiGen trainer, export format or installed dependency. This supplements
[MOD-02R1](KREA2_SOURCE_QUALIFICATION.md) without changing its frozen evidence.

Product fit: preserve exact per-image captions, split roles, model identity and
recoverable run ownership when evaluating a future training integration. Reuse
TrainingConfiguration, TrainingPackageService, the model registry and shared
job/recovery owners rather than driving another application's UI.

## Exact source and inspection level

The inspected upstream revision is Diffusers
`2a9417c30ae556b8d8864ad2d5a6068d221dc871`:
[training example](https://github.com/huggingface/diffusers/blob/2a9417c30ae556b8d8864ad2d5a6068d221dc871/examples/dreambooth/train_dreambooth_lora_krea2.py)
and [accompanying guide](https://github.com/huggingface/diffusers/blob/2a9417c30ae556b8d8864ad2d5a6068d221dc871/examples/dreambooth/README_krea2.md).
Only source text and AST were read; nothing was imported, installed or run.
No weights, dataset, user image, credentials or existing run were accessed.

## Contract comparison and disposition

| Boundary | Inspected behavior | CollectiGen requirement before adoption |
| --- | --- | --- |
| Model roles | RAW is the training target; a separate validation model can be supplied, otherwise validation falls back to the training target. | Freeze RAW/Turbo as distinct exact resources; resolve all companions and intended validation authority separately. |
| Captions | Per-image captions use a dataset column. The folder-only branch opens directory entries as images and uses the shared instance prompt. | Do not point it at package `images/train`: CollectiGen emits image files and caption TXT sidecars together. Preserve exact item/caption identity through an explicit, loss-aware staging contract. |
| Roles and weighting | One training dataset is consumed; validation controls generate samples rather than honoring CollectiGen holdout roles. | Translate only selected training items; preserve excluded/validation/holdout decisions, exposures and their provenance. Do not infer a matching split or evaluate quality from generated samples alone. |
| Geometry and tokens | Bucket/crop, sequence-length and precision controls belong to this implementation. | Explain every translated, approximate or unsupported neutral setting; retain current caption text and require exact tokenizer/geometry qualification. No borrowing SDXL behavior by name. |
| Output custody | Output creation allows an existing directory; the example invokes a library LoRA saver and writes training state. | Controller must reserve and verify a fresh owned workspace and later verify actual artifacts before publication/registration. A save call is not output qualification. |
| Resume and retention | Resume can select a latest checkpoint or fall back to fresh work; optional retention removes older checkpoint directories. | No silent fresh-run fallback, fuzzy checkpoint choice or inherited deletion policy. Require exact stopped-run/checkpoint identities, compatible state and independently verified recovery. |
| Transfers and logs | Source exposes model/dataset loading, tracker selection and optional Hub publication. | Keep acquisition, telemetry and output sharing distinct from local compute permission. Do not copy example upload/tracker choices into a user job. |
| Process and cancellation | Training state uses Accelerate; optimizer-step progress is available in the loop. | Existing PERF-03 job/process owner still needs cancellation, descendant drain, exit classification, bounded status and recovery proof for this exact program. No graceful save, pause or resume guarantee is inferred. |

The observed fresh-run fallback concerns an empty latest-checkpoint selection;
this packet does not claim that every missing explicitly named checkpoint is
silently replaced.

The table describes source behavior, not a defect in the upstream example or a
failed CollectiGen job. No new bug is inferred merely because another trainer
uses a different contract.

## Existing supported path stays separate

The inspected public `training_adapter_preview.py` is explicitly an SDXL LoRA
proposal. Its family/recipe checks and `training_runtime_contract.py` adapter
identity remain unchanged. Do not relabel this Diffusers example as that adapter,
substitute its arguments or loosen its family/companion guards.

[Trainer preview](TRAINING_ADAPTER_PREVIEW.md) retains exact package validation
and explicit unmeasured recipe choices. [Process ownership](TRAINING_PROCESS_OWNERSHIP.md)
retains unused output workspaces, actual process custody and separately qualified
resume. The newer research does not reopen those settled boundaries or turn the
historical investigation's initial wording into current runtime status.

## Concrete adoption decision

Disposition: keep this example as an upstream research/manual reference; no
automatic translator, managed runner, adapter ID or executable recipe is admitted.
This is a bounded decision, not a new updater, trainer application or generic
adapter framework. Existing TRN-01 manual packages remain useful.

A later read-only export proposal under TRN-01/TRN-04 must first freeze a
deterministic selected-item/caption staging representation, an explicit loss
report for geometry/tokens/weights/roles and an exact separate validation target.
It must not mutate the immutable package or full Image Knowledge. It should
reject unsupported settings before emitting a command, without embedding tokens,
automatically acquiring resources, enabling publication or launching a process.
Only after that source contract is reviewed can an implementation child be
selected. Real execution keeps all model/runtime/ownership/recovery/hardware gates.

No training recipe defaults, catalog resources, environment or supported adapter
set changed. Performance, output quality, RAW-to-Turbo LoRA interchange and actual
checkpoint recovery remain untested. Normal connectivity is preserved; no new
firewall/broker prerequisite is introduced.

## Delivery

MOD-02R2 completes private research and its loss/authority comparison only.
Adoption belongs to existing versioned knowledge/recipe and actual consuming-host
owners. No binary, software version, signed update, release or download asset is
manufactured for research; MOD-02 and broader trainer/generation criteria stay open.
