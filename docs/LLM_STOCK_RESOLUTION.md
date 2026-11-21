# Language-training stock dependency resolution

TRN-13A3 research result, 2026-11-05. The frozen A1 contract and A2 pilot
candidate remain unchanged. This resolves a concrete dependency prerequisite;
it does not qualify an environment, trainer, GPU, model or supported tuple.

Product fit: make guided Training setup evidence-based by reusing a stock
resolver and existing resource/process owners without changing the application
environment, active model or user data. No custom resolver or training engine.

## Exact operation and result

Installed uv 0.9.4 (`88f519a3b`, 2025-10-18) ran its stock `pip compile` for
Windows/Python 3.11 against PyPI, using the six exact A2 pins, a fixed upload
cutoff of 2026-11-05T18:27:19Z, wheel-only candidates and generated hashes.
Configuration discovery, project sources, managed Python and Python downloads
were disabled. Inputs were named version requirements, not editable, VCS or
direct-source requirements. The owned cache/output directory was isolated.

[uv resolution](https://docs.astral.sh/uv/concepts/resolution/) documents this
platform/version-targeted stock path;
[Python selection](https://docs.astral.sh/uv/concepts/python-versions/) documents
the download guard. The installed CLI is the exact tested interface. Its first
argument check rejected redundant mutually exclusive no-build/only-binary flags
before resolution; that failed log/plan is retained. Removing no-build preserved
the wheel-only restriction. One actual resolution then succeeded in about3seconds.
No package pins changed and no dependency-failure retry was performed.

The [candidate](patches/TRN-13A3-windows-pypi-candidate.txt) contains86pinned
packages with distribution hashes. Only comment lines were removed from the
stock output; the original invocation/output and their hashes remain in the
[receipt](patches/TRN-13A3-stock-resolution.json). All six A2 versions and their
previous Windows wheel hashes occur in the output. All37previously unresolved
dependency names are covered after ordinary PEP503 name normalization; aliases
such as huggingface_hub/huggingface-hub are not counted as distinct packages.

Additional selected metadata includes Unsloth Zoo2026.11.2 and
Triton Windows3.9.0.post30. These are resolver results, not recommendations or
verified compatibility. The owned cache totals54,730,907bytes across358files,
with no .whl-named files observed. Cache shape is not proof of installed identity.
No package install, Python download, trainer/model import, model-weight access,
GPU execution or environment activation occurred. Managed pyvenv configuration
and the exact A1/A2 documents/receipt stayed unchanged.

## Remaining admission and delivery

This is a PyPI graph resolution, not the full native/CUDA artifact lock required
by parent TRN-13A. [The PyTorch integration guide](https://docs.astral.sh/uv/guides/integration/pytorch/)
distinguishes accelerator channels and local version suffixes. No CUDA channel,
driver/kernel or Blackwell readiness is established here. Generated hashes can
cover multiple distributions; select and inventory the exact target wheels,
licenses and sizes separately before acquiring or loading an environment.

Preserve A2's model/tokenizer/template/data and proposed budgets. Token boundaries,
loss masks, actual memory, quality, installed imports, saved adapter identity and
resumable state still need their own proof. Parent A remains open until separately
authorized exact stock train/save/fresh reload/evaluate/stop/recovery/cleanup.
Do not install or train from this candidate file, change quality settings or
unload another model to force a result. No supported execution tuple is admitted.

Research creates no module/version or binary and has no public runtime consumer.
Actual Training host/public composition and signed package delivery stay with
their existing owners. Native/private/C3A/Root/Reader/fixture boundaries remain.
Next action: resolve the separate CUDA artifact/channel and native/acquisition/
license boundary before preparing any stock-pilot decision; continue independent
work meanwhile rather than repeat this unchanged PyPI resolution.
