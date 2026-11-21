# Language-training cu130 dependency resolution

TRN-13A6 research result, 2026-11-05. This is a separate Windows CPython 3.11
package graph for the A5 proposal. The A2/A3/A5 inputs are unchanged. This
result does not admit an installed environment, trainer or supported tuple.

Product fit: give guided Training setup a defensible, accelerator-specific
candidate while preserving the application environment, active model and user
data. Reuse the stock resolver and existing resource/process owners.

## Resolution and exact source routing

The initial cu130-first route exposed the CUDA index to all dependencies.
The installed uv0.9.4 resolver found no usable NumPy wheel through that route:
the first index containing NumPy hid the usable PyPI candidates. This is an
index-routing failure, not evidence against the paired Torch artifacts. The
exact failed command, diagnostics and identities remain in the owned receipt.

One changed-input run used uv's documented
[explicit package indexes](https://docs.astral.sh/uv/concepts/indexes/#pinning-a-package-to-an-index).
An isolated scratch project bound only Torch, TorchVision and xformers to
cu130; all other packages used PyPI. No unsafe cross-index matching, version
fallback or alternate CUDA channel was enabled. The six A2 base-version pins,
Windows CPython3.11 target, wheel-only rule, A3 upload cutoff and55second bound
were preserved. The separate A5 proposal adds accelerator artifact constraints
and selects the publisher's TorchVision0.29.0 pair rather than A3's0.29.2.

The [hashed candidate](patches/TRN-13A6-windows-cu130-candidate.txt) resolves86
packages. [The exact receipt](patches/TRN-13A6-cu130-resolution.json) preserves
the scratch input, version/source annotations, raw output hash and both run
outcomes. Only invocation/dependency comments were removed from the candidate.
The three selected A5 wheel hashes occur in their exact cu130 package blocks;
the other five A2 direct wheel hashes remain in their PyPI blocks. The only
version changes from A3 are Torch's cu130 local version and TorchVision's paired
version. xformers retains its version and changes its index. NumPy uses PyPI.

The scoped resolver completed in about2.4seconds; its owned cache contains
53,832,954bytes across358files, with no .whl-named file observed. Cache shape and
generated distribution hashes do not prove locally verified wheel payloads.
No package or Python installation, environment activation, model acquisition,
trainer import or GPU execution occurred. Prior evidence and managed pyvenv
configuration pins are unchanged.

## Remaining gate and delivery

Build the exact target-wheel acquisition, license and size inventory from this
candidate next. A resolver graph can list multiple distributions per version;
it does not prove the full acquisition/unpacked disk budgets, native imports,
driver/kernels, tokenizer/template/loss masks or actual model behavior. Do not
install from this research file or rerun the unchanged comparison.

Parent A remains open until separately authorized stock train/save/fresh reload/
evaluate/stop/checkpoint/cleanup and the original supported-tuple criteria pass.
No runtime consumer, module/version, binary or installation is delivered by
this private research. Existing actual Training host/composition/signing/package
and C3A/private/native/Root/Reader/fixture boundaries remain in force.
