# Language-training CUDA artifact boundary

TRN-13A4, 2026-11-05: targeted research of one documented PyTorch cu130
channel, following the unchanged A2/A3 candidate. No environment is installed
or qualified. No trainer, GPU, driver or model was accessed.

Product fit: distinguish a solvable Python dependency graph from an acquirable
native training environment, reusing published artifacts and stock parsing
without changing the application, active model or user data.

## Frozen scope and evidence

A3 selects Torch2.14.0, TorchVision0.29.2 and xformers0.0.35. The
[official previous-version instructions](https://pytorch.org/get-started/previous-versions/)
document Torch2.14.0 with TorchVision0.29.0 on cu130, among other channels.
That is a different pair from A3; it is evidence for a separate candidate
comparison, not permission to replace its pins. No other channel was searched.
[Unsloth's Windows instructions](https://unsloth.ai/docs/get-started/install/windows-installation)
also require compatible native dependencies; their sample output is not proof
for this proposed tuple or hardware.

The [original receipt](patches/TRN-13A4-cu130-artifacts.json) pins three successful,
bounded official index snapshots and the A3/candidate/managed pyvenv identities.
The standard HTML and packaging wheel parsers inspected exact package versions
and Windows x86-64 Python3.11/compatible ABI tags. No trainer or wheel code was imported.

| Exact A3 request on cu130 | Metadata observation | Disposition |
| --- | --- | --- |
| Torch2.14.0 | One `torch-2.14.0+cu130-cp311-cp311-win_amd64.whl` link, declared SHA-256 and HTTP200 HEAD with1,990,587,822bytes | Artifact metadata candidate only; payload hash not verified, no download/import/kernel proof |
| TorchVision0.29.2 | No matching Windows/Python3.11 wheel in the successful retained channel snapshot | Exact selected-channel artifact gap |
| xformers0.0.35 | A5 corrects generic Python tags: the listed py39-none-win_amd64 wheel is packaging-compatible | Original absence claim withdrawn; native compatibility remains unqualified |

Correction2026-11-05: [A5 standard-tag comparison](LLM_PAIRED_ARTIFACT_COMPARISON.md)
withdraws the xformers absence claim. The original hand-written filter missed
generic Python tags;the immutable original receipt/snapshots remain retained.
The table reflects the corrected interpretation,not newly published artifacts.

Indexes: [Torch](https://download.pytorch.org/whl/cu130/torch/),
[TorchVision](https://download.pytorch.org/whl/cu130/torchvision/) and
[xformers](https://download.pytorch.org/whl/cu130/xformers/).
The Torch index explicitly links the publisher's download-r2.pytorch.org mirror.
An initial same-origin-only guard stopped before HEAD; after inspecting that
exact retained official link/hash, only that explicit mirror was additionally
allowed. The same snapshot was reused. No arbitrary host fallback or wheel body
read occurred. These are timestamped index observations, not a claim that all
channels, future releases or PyPI lack those package versions.

The Torch HEAD size plus A2's model metadata gives a partial acquisition subtotal
of3,493,888,150bytes. This omits all other dependencies and installed/unpacked
disk needs. It neither proves the proposed4GiB budget fits nor changes that
budget. Installed memory, available headroom and kernel compatibility remain
unmeasured. The published wheel hash is recorded as declared, never as a locally
verified payload identity.

## Decision and resume point

The unchanged A3 graph is not admitted as an exact cu130 environment. Preserve
the graph, the remaining TorchVision artifact gap and the separate stock-pilot gate;
do not install, retry a different channel, change versions or unload models from
this packet. No supported tuple or execution readiness is established.

Next narrow source action: resolve a separate channel-specific stock graph for
the [A5 publisher-pair proposal](LLM_PAIRED_ARTIFACT_COMPARISON.md),without
overwriting A2/A3. It must bind exact
target artifacts/licenses/sizes before acquisition or native import. Package
metadata alone cannot close tokenizer/masks, train/save/fresh-reload/evaluation,
owned stop/resume/cleanup or the separately required exact pilot authority.

This research creates no software/module version, binary or public runtime
consumer. Actual Training host/public composition and signed update gates remain
with their existing owners. C3A, retained fixtures, native/private source, Root
and Reader holds are unchanged; independent work can continue.
