# Train workflow presentation contract

Roadmap owner: `UI-06T` under `UI-06`. Status: frozen implementation contract,
2026-11-17; no new model or training method qualified by this document.

## One workflow, distinct targets and methods

Train is the workflow module, not an SDXL utility. Model family/version and
training method are independent dimensions. Show both in the current scope:
for example, “SDXL 1.0 · LoRA” or “Anima Base v1.0 · LoRA”. Use “Full fine-tune”
for `full_fine_tune`, not “LoRA” as a synonym for all training. Existing portable
`TrainingConfiguration.OUTPUT_KINDS` already defines `lora`, `full_fine_tune`
and `embedding`; preserve that schema instead of adding a second method store.

A supported configuration is exact family/version + method + adapter/version,
with applicable recipe/resource requirements and current evidence. A known
family, a selectable output kind or an installed trainer does not imply that
combination can execute. Unknown support must never become an enabled Start.

The selected package remains immutable. Its target, method and configuration
come from the original reviewed plan. If a target/method needs changing, preserve
the current draft/package and route to its planning owner for a new reviewed
configuration. Incompatible values require explicit review; never silently
translate, discard expert settings, overwrite a package or reuse old readiness.

## Shared steps and model-specific content

| Step | Shared user decision | Existing authority | Model/method differences |
| --- | --- | --- | --- |
| Target | What do I want to train, and how? | Reviewed plan/configuration, canonical Models identity | Family/version, method, base/components, adapter and recipe |
| Data | Which examples and captions will be used? | Verified package, exact role membership and caption projection | Required formats, dimensions/buckets, conditioning and caption constraints |
| Configure | Which recommended settings should I review? | Original configuration and adapter preview | Supported options, defaults/reasons, exact overrides and translation losses |
| Readiness | What is missing, incompatible or uncertain? | Current resource/software/adapter checks | Trainer revision/environment, components, precision and measured-fit evidence |
| Prepare | What will be created, where, and with what consequences? | Existing preparation worker/job and guarded writer | Exact preparation format, workspace, resource/disk needs and supported caching |
| Review | What finished, and how can I reopen or recover it? | Verified receipts, history, original recovery | Prepared artifacts versus actual training output, supported resume/restore |

These steps describe the shared information hierarchy; they do not require six
modal windows, six mandatory confirmations or a new workflow engine. Reuse the
current controls and original handlers. A package may enter at Data because its
target is already frozen. Keep its target/method context visible throughout.

Each recipe supplies only its relevant fields, explanations, supported actions,
current requirements and evidence. Do not put SDXL-specific fields in a generic
required form or show all model families' buttons at once. Expert options and
exact emitted configuration remain accessible one disclosure away. Essential
blockers, consequences and the current next action stay visible outside details.

## Readiness, resources and output semantics

Distinguish package validity, preparation completion, trainer compatibility,
model/component readiness, machine fit and actual execution qualification.
Neither a successful package check nor preparation means ready to train.
Display named unsupported/unknown/export-only states and a useful existing
alternative. Never offer a generic “Train anyway” bypass for unsupported recipes.

LoRA and full fine-tuning cannot share assumed memory, disk, duration,
checkpoint/resume or output-verification guarantees. Use the recipe's actual
resource evidence; absent measurement is visible uncertainty. An embedding is
also a separate output method, not an invented LoRA variant. DoRA/LyCORIS or
other methods require their own supported adapter/recipe decision before being
offered as executable capabilities; this milestone does not add those methods.

Saved entries show a readable name, family/method when evidenced, meaningful
phase and one primary Review action. Preserve exact identifiers, paths,
configuration, resource fingerprints, provenance and original recovery receipts
in Details. Do not infer an absent method/family from a filename or label.
Preparation completion says “Training has not started”; actual training results
retain their own verified completion and registration semantics.

## Current reuse and qualification boundaries

Inspected baseline: public `8d305b4085c43306b7325e36fd7c3f76ae70067b`.

- `core/training_configuration.py`: portable target family/version, output kind,
  adapter identity, recommendations and exact overrides already exist.
- `core/training_adapter_preview.py`: `require_supported_configuration` admits
  SDXL 1.0 ordinary LoRA only and preserves manual handoff otherwise.
- `core/training_anima.py`: separate exact Anima resource contract, preview,
  preparation and result owners; `TRN-10` retains its own qualification/acceptance.
- `suite_core/manager/krea_training_review.py`: current package review, checks,
  SDXL preparation and Anima/manual handoff. Recompose presentation, not its
  original worker/session/receipt authority.
- `qt_app/training_history_dialog.py`: original selected-record identities,
  pagination, retained-result custody, recovery and read-only consumers.
- `suite_core/train/surface.py`: family-neutral module entry, package and saved
  preparation/review navigation; Manager remains management-only.

UI-06T validates the shared structure with the qualified SDXL preparation route,
plus source-level unsupported/full-fine-tune and existing other-family branches.
That proves extension boundaries and honest presentation, not real full fine-
tuning, embeddings, Anima/Krea model execution or hardware suitability. No new
catalog, store, updater, queue, arbitrary plug-in runner or trainer wrapper.

## Acceptance for adding a later supported recipe

1. Bind existing family/version, method, adapter and exact resource identities.
2. Supply requirements, supported settings/default explanations, resource evidence,
   preparation/result semantics and recovery limits through the owning services.
3. Reuse the shared goal/data/readiness/action/progress/result surfaces; add a
   model-specific control only for a real requirement the existing controls lack.
4. Verify exact configuration and incompatible-target invalidation without
   changing other recipes or losing original saved work.
5. Qualify actual execution/output/reopen/Cancel/recovery independently, then
   deliver through Train's existing signed package route. A renderer test cannot
   establish execution support.

## Milestone limits

The immediate milestone improves preparation/review and saved continuation.
It does not implement new training methods, replace the UI toolkit, perform real
training, alter Organizer's planning authority or close broader UI-06 reviews.
User comprehension is reviewer-heuristic until actual retained user feedback.
