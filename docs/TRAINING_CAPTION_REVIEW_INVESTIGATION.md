# Goal-aware training caption investigation

Date: 2026-09-06. Roadmap owners: `TRN-02` and `TRN-05`.

## Decision and product fit

**Narrow the feature to explainable caption inspection. Do not ship a training
utility score or automatic tag ranking.** The available evidence supports
reporting what a named projection did, its declared model/goal context, exact
caption text, and concrete review questions. It does not calibrate a prediction
of training success for this user's images, base model or method.

This improves the transition from robust Image Knowledge to training data by
reusing frozen candidate plans, the shared projection and package-caption
renderers, protected image previews and canonical source editors. Source facts,
selection, manual overrides and existing recovery authority remain unchanged.
The roadmap owns priority and completion; this memo is an investigation record.

`TRN-05` implements that bounded read-only decision. Semantic utility prediction,
automatic fact pruning, universal optimum caption length, and a default
paraphrase-rotation policy are **reviewed but not planned** on this evidence.
Current manual export remains usable offline without model weights, tokenizers
or a trainer. Tool adapters and execution retain `TRN-03`/`TRN-04` ownership.

## Primary evidence and its applicability

Sources were read on 2026-09-06. The model identifiers below are explicit model
card versions, not verification of any locally installed weights. Upstream
`main` and wiki pages are mutable observations. Attempts to retrieve commit
identities through the public APIs were unavailable; no exact trainer revision
has been verified. Therefore these sources guide the investigation but cannot
activate a production adapter or model preset.

| Evidence | Applicable conclusion | Limit |
| --- | --- | --- |
| [SDXL 1.0 base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) and [SDXL paper](https://arxiv.org/abs/2307.01952) | SDXL uses two text encoders. A family label alone cannot establish the effective training text pipeline. | Architecture does not establish a caption ranking for a particular fine-tune. |
| [SDXL tokenizer configuration](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/raw/main/tokenizer/tokenizer_config.json) | The published CLIP tokenizer configuration has a 77-position model limit. | This is not a universal caption cutoff: trainer chunking and both encoders must be checked. Words, characters and comma-separated Tags are not model tokens. |
| [Anima model card](https://huggingface.co/circlestone-labs/Anima) | Anima-Base v1.0 is the stated LoRA training base. Its training used Tags, natural language and mixed captions. The card distinguishes Base, Aesthetic and Turbo; even quality-tag guidance differs by version. | Generation-prompt advice is not a measured fine-tuning recipe. A custom Anima label in CollectiGen does not verify model or trainer support. |
| [sd-scripts Anima training documentation](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md) | The documented Qwen3 and T5 tokenizer limits are separate options, both defaulting to 512 in the observed document. | Those limits belong to this documented training path; they cannot be copied into every Anima workflow. |
| [sd-scripts dataset configuration](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md) | With `enable_wildcard`, multiline captions select one line randomly. Fixed sections, shuffling, dropout, separators and repeats have separate semantics. | File syntax must not be emitted until the exact adapter, cache interaction, selection policy and effective weighting are verified. |
| [OneTrainer Concepts documentation](https://github.com/Nerogar/OneTrainer/wiki/Concepts) | Text augmentation, kept tags and dropout are configurable; variation is described at an epoch boundary. | This is not proof that OneTrainer consumes the same variant file or sampling schedule as sd-scripts. The wiki's general benefit claims are not calibration for our corpus. |

We infer that caption advice must be conditional on family **and version**, the
selected base, goal, caption strategy, text-encoder/tokenizer path and trainer
configuration. We do not infer that Anima needs longer training captions, that
SDXL needs fewer facts, or that one trainer's supported syntax transfers to the
other. Hardware detection can establish available memory and installed
resources; it cannot establish image fidelity or caption usefulness. Future
guided setup must reuse Setup and applicable measured runs, disclose tradeoffs,
and preserve expert overrides instead of inventing quality settings here.

## Component model and vocabulary

The shipped foundation already records exact profile identity/fingerprint,
source and knowledge fingerprints, frozen candidate scope, inclusion/role
decisions, and per-fact projection decisions. Dataset Evidence separately
reports repeated captions, measured term co-occurrence, source-name overlap,
resolution/aspect distributions and duplicate/split cautions. Reuse those
observations rather than create a second analyzer or convert them into scores.

| Proposed signal | Disposition and language |
| --- | --- |
| Specificity, aliases and implication redundancy | Show an existing projection's exact supporting Tag, relationship path and owner. No new semantic redundancy judgment. A broad valid fact remains useful for search and alternate profiles. |
| Ownership and contradictions | Show recorded owner/source and held/omitted reasons; use canonical source review for actual corrections. A caption omission is not evidence that a fact is false. |
| Goal coverage, semantic diversity, discriminative value and unwanted correlations | Retain literal and distribution observations as review sets. Goal-specific questions are prompts for the user, not detected defects or causal conclusions. |
| Dataset frequency, balance and repeated captions | Reuse Dataset Evidence and exact denominators. Neither rarity nor commonness establishes utility; repeated identity or class words can be deliberate. |
| Length/token budget | Show exact paged text and character extent; show requested token budget separately. Exact tokenizer use is unavailable for the current manual adapter. No approximate token count or automatic truncation. |
| Filename, source, quality/style conventions and boilerplate | A matching string is a provenance review prompt. A style term may be the goal; a source convention may be intentional conditioning. No generic deletion list. |
| Evidence reliability and representative-image consistency | Preserve existing source review and the protected image preview. The text inspector does not inspect pixels or promote AI evidence. |
| Completeness, AI confidence, rating, ordering or popularity | Keep their original meanings. Never use these as a training utility score or silently change source authority. |

`Caption Review` is an observation over the **currently selected frozen
candidate**. The runtime component receives that candidate, goal, profile and
configuration. It reads no libraries, metadata, models or network sources and
has no persistence or apply operation. It computes the intended package caption
through the existing renderer and shows the stored projection trace. If a
stored caption hash differs, the context reports the discrepancy instead of
presenting it as verified evidence. Prefixes and class terms belong to package
configuration; they need not have per-image fact records.

Useful vocabulary: **recorded fact**, **source / owner**, **projection
treatment**, **caption output**, **reason**, **declared target**, **not
measured**, **manual review question**. Avoid **good/bad Tags**, **optimized**,
**high confidence**, or a numbered quality grade.

## Representative comparison and bounded experiment

The reproducible harness is
[training_caption_experiment.py](../tools/training_caption_experiment.py), with
a checked-in [synthetic corpus](../tests/fixtures/training_caption_experiment.json).
It uses the actual `ImageAnnotation` and `ExportProfile.project` implementations.
Compare the current SDXL Tags-only v6 profile with a research-only mixed-caption
profile labelled Anima-Base v1.0. The latter is deliberately **not a built-in
preset or verified training integration**. Both receive the same full facts.

The corpus spans concise/verbose text, common/rare concepts, character, outfit,
style, product, action and general goals, multiple owners, Unicode/multilingual
facts, aliases, omission/combination, confirmed-absent contradictions, boilerplate
and misleading literal goal terms. These are declared synthetic fact/text
shapes, not a representative visual training dataset. The harness records exact
captions, profile snapshots, per-fact decisions and pre/post knowledge hashes.
It is designed to expose destructive projections and misleading measurement
claims, not to estimate a model's quality.

The Description comparison has two arms with equal scheduled exposures per
synthetic image: one canonical caption versus one-at-a-time seeded selection
among the canonical caption and separately declared accurate paraphrases.
Alternatives are never concatenated. Semantic IDs and owner labels are fixture
assertions; they do not prove image grounding or semantic equivalence of prose.
Counterfactual controls must reject changed declared facts/owners and detect
invalid canonical captions. Duplicate weighting is a declared scheduling
control, not perceptual duplicate detection or a trainer run.

Measure reproducibility, exact projection/fact preservation, lexical wording
diversity, selected caption identity and scheduled exposure counts. **Concept
fidelity, image fidelity, actual prompt flexibility, leakage, overfitting,
target tokenizer use and effective trainer weighting remain unmeasured.** No
trainer/model execution or resource download is authorized by this experiment.
Running an unvalidated trainer would not resolve those limits safely.

The completed structural run uses corpus fingerprint
`075f3314b8712af662177d1891fc8e5b831c77a938255b5a8b6c8099ce1e5e1e`.
All 16 cases preserve their source facts under both profiles. The two-image
Description subset schedules six exposures in each arm, three per image;
the observed distinct caption texts are two canonical versus three rotated.
Both wrong-fact/owner controls are rejected by actual declared-ID checks,
and counterfactual tests refuse a falsely labelled valid negative control.
Seven focused harness tests pass. These figures measure this synthetic schedule
only; the increase in wording variety is not evidence of training benefit.

Recommendation: retain the current canonical-caption default. Do not expose
rotation in the manual adapter. Reconsider an explicit opt-in only after an
accepted versioned adapter proves one-variant-per-exposure handling, fixed
trigger/class terms, seed, cache behavior and unchanged intended image weight.
Before recommending a quality benefit, compare equal-compute runs on a reviewed
visual corpus, with fixed base/encoder/tokenizer/trainer revisions, multiple
seeds, held-out concepts/wording, blinded image/concept fidelity review, leakage
and overfitting checks. Report uncertainty and failures; text similarity or VLM
fluency cannot substitute for these outcomes.

## Examples and UI sketch

For a character goal, `shirt` and `blue striped shirt` may both be valid source
facts. A named most-specific projection may emit the latter while its decision
trace shows the former's omission, exact supporting Tag and actual wearer.
Both facts stay in Image Knowledge for search, identification and other
profiles. The interface offers source inspection for factual corrections; it
does not call the broader fact a removal candidate.

For a style goal, repeated `watercolor` can be intentional while repeated
`red wall` may deserve contrasting examples. Frequency alone decides neither.
For two subjects, the same Tag under different owners must remain separately
inspectable even when the caption renderer combines text. A Unicode fact is
shown exactly; it is never reduced to an English word count and scored absent.

```text
Caption Review — selected frozen image
Goal and declared profile/target
Review question appropriate to the goal
[Show Image] [Open Image Knowledge…]             [Show Context]
Package caption — exact text, paged when long
Recorded Fact | Source / Owner | Treatment | Caption Output
Selected fact's exact reason and supporting relationship
Image Knowledge unchanged                         Fact Page 1
```

The same canonical protected image preview remains in Candidates. Context
discloses complete goal/profile/scope identities and measurement limitations.
Opening source review is optional and does not imply that a projection omission
needs correction. Existing profile and handoff controls retain their authority.
Empty, refreshing and stale states clear the previous image's text and actions.
Cancelled plans disclose that only processed candidates were inspected.

## Performance, storage and verification boundary

No new schema, persistent cache, model dependency or saved authority is needed.
Formatting is lazy for the selected image; each fact page materializes at most
50 rows, and exact text is shown in 4,096-character pieces. No selection-wide
scan runs merely to open this view. Existing frozen source/hash/profile and
editor-return guards remain the authority; source revalidation belongs to the
existing planner/package boundary.

Required checks cover exact package-renderer equality, owner/relationship
separation, unknown tokenizers and targets, hash mismatch disclosure, 20,000
decision paging without iteration, Unicode/long text, empty/stale/busy states,
keyboard Enter behavior, configuration changes and canonical correction return.
The alpha retains the existing full source, exact exported suite, 1080p visual,
journey, navigation, large-library, AUT-04 and independent portable gates.
Results and completion are recorded in the live roadmap, not inferred from the
existence of this memo or from synthetic lexical diversity.
