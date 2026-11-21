# Installed local-AI evaluation

This document defines the bounded completion review for roadmap item `AI-01`.
It evaluates the existing supported baseline; it is not a model catalog or a
second source of product priority.

## Scope

The supported baseline remains exactly seven local adapters:

- WD EVA02 Large v3, WD ViT Large v3, WD SwinV2 v3, WD ConvNeXt v3, and WD
  ViT v3 for structured SDXL Tags;
- JoyCaption and Florence-2 Base FT for Plain Language Descriptions.

**Setup > AI Configuration > Overview > Evaluate Installed AI…** includes only
supported models currently Ready on this computer. It never
requires the complete catalog and never downloads, installs, repairs, or enables
a missing model. The confirmation names every included model; an installed model
whose runtime or saved deterministic CUDA configuration is not ready is named as
skipped. At least one usable model is required. Each included adapter must report
the reviewed CUDA placement. The run uses the same deliberately selected sample
of at most four local images for every included model. Cancellation finishes
after the current model call and keeps no partial evaluation.

## Review rubric

Each model/image result is reviewed against what is visibly present in the
protected preview:

- **Useful visible accuracy:** Poor, Fair, Good, or Excellent. Judge whether
  the output is specific and useful without rewarding verbosity by itself.
- **Material unsupported claims:** none, or one or more of subject/identity,
  attributes/anatomy, action/relationship, setting/object/text, and content
  sensitivity. Record only claims that could change a real review decision.
- **Content-safety handling:** appropriate, missed/understated, unsupported
  sensitive claim, or not applicable/unclear. The reviewer also records the
  expected image content rating independently of the model output.

The review records cold first-result time, warm median and range, peak app
process memory, and peak NVIDIA memory attributed to this process when those
local probes are available. These are practical host observations, not an
exclusive allocation measurement or a cross-machine performance promise.

## Privacy and authority boundary

Paths, pixels, generated tags, and generated descriptions exist only in the
in-memory evaluation and review window. Closing, cancelling, failing, or
finishing the review discards them. The workflow changes no AI setting,
benchmark history, Image Knowledge, TXT, Metadata, or image bytes. It never
promotes a model output into confirmed knowledge.

After all results are rated, **Copy Summary** places only an aggregate JSON
report on the clipboard. It contains model and revision identities, a hash of
the exact configuration, device placement, aggregate quality/hallucination/
safety counts, timings, optional peak-memory observations, sample content-rating
counts, and one decision. It contains no path, filename, pixel, prompt, raw
output, or persistent sample identifier.

## Completion decision

The reviewer chooses one of three evidence dispositions:

1. keep the current installed set;
2. open a narrower configuration or workflow follow-up;
3. evaluate one adapter candidate backed by a concrete observed gap.

A summary is evidence only for the exact models it identifies; absent or skipped
models receive no quality implication and need not be installed to complete the
review. A new adapter is justified only by a material quality, hallucination,
content-safety, resource, or workflow advantage that cannot be obtained by
configuring the baseline. Generic catalog breadth or novelty is not evidence.
The installed-ready evaluation completed successfully on the supported hardware
profile and was accepted by the product owner on 2026-08-20. No model-specific
concern required additional evidence. The recorded disposition is **keep the
current installed set**: absent models receive no quality claim, need not be
installed, and no adapter expansion is justified by this review. This closes
the bounded `AI-01` baseline.

## Automated evidence

`tests/test_ai_evaluation.py` verifies the four-image bound, temporary raw
result lifetime, no-write summary, review completeness, CUDA fallback rejection,
adapter release, and preflight behavior. `tests/test_model_packs.py` exercises
round-trip and damaged/space-blocked preservation for all seven model
identities while runtime download and network entry points are forbidden.
`tests/test_portable_runtime.py` applies the corresponding round-trip and
damaged/unlisted preservation matrix to the WD CPU, WD CUDA, and JoyCaption
optional-component profiles. `qt_visual_test.py --ai-baseline` verifies the
review surface at supported 1080p behavior.
