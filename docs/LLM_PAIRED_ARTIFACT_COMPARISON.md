# Language-training paired artifact comparison

TRN-13A5, 2026-11-05. This corrects an owned research interpretation and compares
a separate publisher-paired artifact proposal. A2/A3, their graph and the original
A4 receipt/index snapshots remain byte-exact. No environment or supported tuple
is admitted.

Product fit: remove a false blocker and prepare defensible guided Training setup
evidence using stock packaging rules, without changing installed software,
the active model, user data or process/recovery authority.

## Correction and exact metadata result

A4's hand-written target filter accepted CPython/ABI3 tags but excluded the
listed `xformers-0.0.35-py39-none-win_amd64.whl`. The standard
[packaging tag APIs](https://packaging.pypa.io/en/stable/tags.html), with explicit
CPython3.11/Windows x86-64 target parameters, accept that generic Python tag.
The original absence claim is withdrawn. Reusing the exact retained snapshots,
A3's target match counts are Torch1, TorchVision0 and xformers1. The original
TorchVision0.29.2 selected-channel gap remains; no other channel was searched.

[Exact evidence](patches/TRN-13A5-paired-metadata.json) records the packaging
version, retained input hashes and a separate comparison of the
[publisher's pair](https://pytorch.org/get-started/previous-versions/) with the
existing xformers version:

| Selected cu130 artifact proposal | Compatible packaging tag | Declared Torch requirement | HEAD bytes |
| --- | --- | --- | ---: |
| Torch2.14.0+cu130 | cp311-cp311-win_amd64 | Not applicable to itself | 1,990,587,822 |
| TorchVision0.29.0+cu130 | cp311-cp311-win_amd64 | torch==2.14.0 | 6,406,123 |
| xformers0.0.35 | py39-none-win_amd64 | torch>=2.10 | 4,800,048 |

Each selected PEP658 metadata sidecar was fetched from its exact publisher link,
bounded and SHA-256 verified against the retained index declaration. Its Name
and Version agree with the selected artifact. Both declared dependency specifiers
accept2.14.0+cu130 using the stock requirement/version parser. Torch's previous
HEAD size was reused; only the two new HEAD sizes were read. No wheel payload
was downloaded, hashed, unpacked or imported. Metadata licenses are recorded
as declarations, not clearance of the whole native runtime.

The three advertised wheel sizes plus A2's model metadata total3,505,094,321bytes.
This is a partial acquisition subtotal, omitting all other dependencies and
installed/unpacked disk needs. It does not prove the proposed4GiB budget fits,
change that budget, or establish memory/kernel/hardware compatibility.

## Remaining boundary and next action

Packaging-tag compatibility and three metadata requirements do not establish a
complete compatible native graph. This proposal changes A3's transitive
TorchVision choice and selects accelerator-specific artifacts; it must receive
its own exact channel-specific stock resolution before acquisition or import.
Keep all six A2 direct pins for that comparison unless new evidence justifies a
separate explicitly recorded proposal. Do not rewrite A2/A3 or call this a lock.

Tokenizer/template/mask proof, exact artifact/license/acquisition review,
native/kernel readiness and the separately required stock train/save/fresh
reload/evaluate/stop/checkpoint/cleanup authority remain open. No installation,
trainer run, GPU/driver/model inspection or current-model change occurred.

This private research creates no module/version, public runtime consumer or
binary. Actual Training host/composition/signing/package and C3A/private/native/
Root/Reader/fixture holds remain. Next action is the separate constrained stock
resolver comparison, not a pilot or another unchanged index campaign.
