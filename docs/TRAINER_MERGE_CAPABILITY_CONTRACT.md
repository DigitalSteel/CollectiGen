# Trainer Merge file capability contract

Review boundary for [TRN-12](ROADMAP.md); extends the
[initial foundation](TRAINER_MERGE_FOUNDATION.md). Source/component evidence only,
2026-10-15. No Merge UI or production family execution is enabled. This contract
is ready for independent review before a Trainer Merge workspace consumes it.

## Sources and reuse

`core/training_merge_files.py` reuses the canonical
`core/model_resource_registry.py::inspect_model_resource` with its validated-header
observer, `_header` and strict `_json`. Inspection hashes the entire explicit
selected file with progress and cancellation, but never loads tensor values.
This is metadata interpretation plus identity verification, not a header-only IO
or architecture-compatibility claim. Existing path-redirect guards, stable source
reads and `core/training_process.py::_write_new` supply exclusive/readback-verified
file publication. No installed resource inventories or user libraries were read.

Inspected 2026-10-15, moving upstream `main`, not pinned runtime dependencies:

- [Anima guide](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md)
  documents `networks.lora_anima`.
  [Anima network](https://github.com/kohya-ss/sd-scripts/blob/main/networks/lora_anima.py)
  uses linear down/up weights with alpha/rank scaling. Its zero-alpha fallback
  is deliberately held here; no implicit fallback is performed.
- [Krea 2 guide](https://github.com/kohya-ss/musubi-tuner/blob/main/docs/krea2.md)
  documents `networks.lora_krea2`.
  [Krea module](https://github.com/kohya-ss/musubi-tuner/blob/main/src/musubi_tuner/networks/lora_krea2.py)
  delegates ordinary linear LoRA with `lora_unet` prefix to
  [generic network](https://github.com/kohya-ss/musubi-tuner/blob/main/src/musubi_tuner/networks/lora.py).
  The explicit package-qualified module spelling is also recognized.
- [sd-scripts license](https://github.com/kohya-ss/sd-scripts/blob/main/LICENSE.md)
  and [Musubi license section](https://github.com/kohya-ss/musubi-tuner#license)
  were inspected; applicable ordinary network code is described as Apache-2.0.
  No upstream implementation was copied or installed. Specific model/adapter
  licenses remain an independent unresolved production admission requirement.

The unmet gap is independent Merge preflight and safe output/provenance outside
training-run/recovery admission. Existing SDXL checkpoint export does not combine
arbitrary adapters; installing ComfyUI nodes or running real models is outside
this slice. Small generated safetensors exercise the existing stock reader/writer
through the new missing decisions, not a parallel tensor serialization library.

## Callable boundary

- `inspect_merge_file(path, progress, should_cancel) -> MergeFile`: one explicit
  safetensors file, strict container validation, SHA-256 and raw validated header,
  declared family/base identity, normalized target/rank/dimension rows and issues.
  Unknown source metadata remains in the exact header. No filename-based detection.
- `preflight_merge(paths, destination, operation, strengths, ...) -> MergePreflight`:
  no writes; frozen choices/identities, deterministic fingerprint, issues and
  warnings, output ranks/data size/precision, free/required disk. The destination
  is a **new output bundle directory**, not an existing model filename. RAM peak
  remains unknown; this bounded CPU implementation needs no GPU allocation.
- `execute_component_merge(plan, reviewed_fingerprint, ...) -> output Path`:
  requires exact current review, reinspects/rechecks sources and disk, combines
  only the admitted small ordinary linear format, writes a new bundle and verifies
  output. It is explicitly named a component entry point, not production admission.
- `review_component_output(folder) -> status`: read-only exact recovery review.
  Only matching prepared/completion provenance and output hash produce a complete
  component result. It never repairs, overwrites, registers or automatically retries.

`component_ready` means metadata/structural and bounded-resource checks passed;
it does not establish finite payloads, architecture truth, license rights, quality,
native-loader acceptance or production readiness. Explicit warnings retain those
limits. Tensor values and strictly positive alpha are checked before any write.

## Per-operation matrix

| Operation | Anima | Krea 2 | Other / cross-family |
| --- | --- | --- | --- |
| Combine ordinary linear LoRAs | Small-file component path tested | Small-file component path tested | Held |
| Blend checkpoints | Held: no qualified checkpoint mapping | Held: no qualified checkpoint mapping | Held |
| Bake LoRAs into checkpoint | Held: no qualified target mapping | Held: no qualified target mapping | Held |

Production status remains **unqualified for every cell**. The original
`training_merge.capability` query remains fail-closed; file `component_ready`
must not replace production admission or be presented as native family support.

Accepted component inputs: two to four distinct-content safetensors files with
the same known `ss_network_module` family declaration, matching full 64-hex
`ss_new_sd_model_hash` declarations, identical target names/dimensions and paired
`lora_unet_*.lora_down.weight`, `.lora_up.weight`, scalar `.alpha`. Only F32
linear matrices with no network-argument extensions are admitted. Rank may differ;
weighted deltas concatenate without compression and output alpha equals new rank.

Reject missing/contradictory family/base evidence, duplicate inputs, missing/extra
tensors, unequal target sets, unsupported scaling/network arguments, convolution,
split layouts, BF16/FP16/quantized or mixed precision, nonfinite values, nonpositive
alpha, overflow and oversized work. Component bounds: 256 KiB per input/output,
4,096 elements per matrix/target/concatenated factor, and bounded output data.
Shape matching never proves model compatibility. RAW-to-Turbo inference guidance
does not admit RAW/Turbo checkpoint blending or mixed-base adapter combination.

## Output, provenance and interruption

Reserve the new bundle by exclusive directory creation; never reuse an existing
folder or input alias. Write `prepared.json`, then `merged.safetensors`, verify
the output hash, and write `complete.json` last. Each file uses exclusive create,
flush/fsync and readback through the existing training writer. Originals are read
only and rechecked after computation. No overwrite, backup migration or registry
mutation is needed because all output authority is new and local to this bundle.

The model embeds component qualification/profile and full merge provenance.
Provenance records family/base **declarations**, input content identities and all
original metadata, exact strengths, operation, output and accumulation precision,
and recipe profile. Completion additionally binds the output content identity.
No original paths are copied into portable provenance. Unknown original metadata
is retained per input rather than falsely assigned as merged model metadata.

Cancellation is checked during inspection, target processing, before reservation,
and during publication/readback. Before reservation it leaves no output folder.
During save or disk failure, stop usable-result admission and retain prepared/
partial evidence plus best-effort `interrupted.json`; never delete unknown bytes.
A crash without that marker remains uncertain until read-only recovery review.
Choose a new name for retry. Recovery never promotes an interrupted result even
if a full-looking model file exists. This retention is the current safe cleanup
policy; automatic discard/resume is not implemented or qualified.

## Review evidence and next gate

The owned generated-fixture tests are in
`tests/test_training_experiments_merge.py`. They exercise both family declarations,
mixed ranks/signed strengths and numerical saved output, originals/provenance,
preflight and stale-input holds, capacity/precision, cancellation before/during
save, disk-full partial evidence, output reservation races and output/receipt
tampering. No real model, training, inference, install or download was used.

Fresh component result: **63 passed**, no failures/skips, project interpreter;
`.tmp/trainer-merge-20261015/file-component-contract-63.xml`. Frozen source/test/result
pins: `.tmp/trainer-merge-20261015/contract-review-pins.json`. The planner still selects 240 modules via a coarse
core/training rule; exact tests are justified because no existing application
entry imports the new disconnected leaves. Parent integration owns broader gates.

Before UI implementation, independently review family/format inference and its
limits, file authority/stale guards, bounded memory/disk decisions, provenance,
interruption semantics and disabled production admission. Then consume this
contract in an owned Trainer Merge workspace with ordinary goal-led actions,
technical details disclosed, explicit holds and no repeated interim user QA.
Real entry/1080p/delayed/recovery journey evidence and packaged execution remain
separate future gates. This review boundary adds no user-permission requirement.
