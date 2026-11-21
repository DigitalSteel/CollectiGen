# KM-05 consumer-applicability audit

**Decision date:** 2026-08-19

**Scope:** Completed shipped System Knowledge after `KM-04` and `IMGK-05`

**Status:** Accepted architecture recommendation; runtime implementation is
separately owned by `KM-06`, `TRN-02`, `GEN-08`, and `GEN-07`.

## Decision

CollectiGen should keep one reviewed semantic graph and add a separate,
versioned **consumer-applicability policy**. A Tag or relationship can be true
and useful without being eligible for every consumer. Applicability must not be
stored as one universal quality score, one `allowed` boolean, or note-text
heuristics.

The policy has four levels, from most to least specific:

1. an exact relationship decision;
2. an exact Tag usage decision;
3. a default for the typed relationship kind; and
4. the consumer's fail-closed default.

Training and generation may narrow those decisions for one goal, dataset,
model, adapter, or prompt role. They may not broaden an organization-only or
compatibility-only record into an image fact. Search may remain broader than
training output, while maximal Image Knowledge continues to retain every
separately meaningful confirmed fact.

The checked proposal is
[`tools/km05-consumer-applicability-matrix.json`](../tools/km05-consumer-applicability-matrix.json).
It is decision evidence, not current runtime authority.

## Deterministic whole-graph inventory

`tools/audit_consumer_applicability.py --check` validates the proposal against
the complete compiled graph and the resolved `KM-04` identity/existence
reviews.

| Inventory | Result |
| --- | ---: |
| Live canonical Tags | 13,967 |
| Relationships | 32,295 |
| Active reviewed relationships | 32,289 |
| Disabled relationship history | 6 |
| Active unreviewed relationships | 0 |
| Reviewed aliases | 21,069 |
| Broader/specific relationships | 5,447 |
| Entailments | 1,409 |
| Modifier compositions | 1,187 |
| Active Allowed Details policies | 240 |
| Category Base organization anchors | 98 |
| Scoped constraints | 50 |
| Entity Tags / Character Sources / Associated Characters / Versions Of | 58 / 2,611 / 102 / 18 |
| Merge-review candidates | 139: 96 merged, 27 kept separate, 16 compatibility-only |
| Existence-review candidates | 517: all dispositioned, including 95 not added and 60 retired |
| Explicit Tag usage-class records | 0 |
| Explicit relationship consumer-applicability records | 0 |

Usually Related, Modifier Role, Other Appearance, and Species / Trait are
supported typed kinds but currently have no shipped default records. They still
need explicit defaults so adding the first reviewed record cannot silently
invent consumer behavior.

The 1,187 compositions include 1,185 Tag-valued slots and two literal modifier
values. Both shapes are composition evidence. Neither shape makes a detached
modifier an independent image fact.

The 16 compatibility-only identity dispositions are the current structured
inventory of ambiguous historical terms, including cases such as bare
`record`, `x`, and `poi`. They remain resolvable for historical lookup without
becoming active visual identities. The 95 **do not add** and 60 retirement
dispositions likewise remain review/recovery evidence rather than live
vocabulary. There is currently no structured way to distinguish a live
administrative, intrinsically nonvisual, or compatibility-only usage role;
inferring one from a note would be unstable. `KM-06` must add that reviewed
policy representation before any such live restrictions are automated.

## Representative decision matrix

| Pattern | Search / organization | Identification / maximal facts | Training projection | Generation planning | Import / compatibility |
| --- | --- | --- | --- | --- | --- |
| Canonical name and alias | Resolve both to one identity; search either name | Never add both names as facts | Emit the canonical form required by the profile | Use the canonical/model-supported form | Resolve exact historical spelling |
| Specific Tag and broader Tag | Discover in both directions with an explained path | A broader fact may be an opt-in missing-fact suggestion; retain both when separately confirmed | Profile may keep the specific value, include both, or preserve confirmed order | Choose terms for the goal/model without claiming either is mandatory | Preserve the typed edge |
| Also Means | Expand discovery | May suggest the independently meaningful entailed fact under the same owner/context | Include or omit by named profile | Use conditionally for the prompt goal | Preserve the typed edge |
| Usually Related | Show as related discovery | Review suggestion only; never safe-add or completeness credit | Relationship itself emits nothing | May inspire a reviewed choice | Preserve it without legacy projection |
| Modifier composition | Find the compound from base/value queries | Explain `white flower = flower + white`; do not suggest detached `white` | Profile may keep the compound or deliberately compose/decompose it | Prompt planner may use the compound or model-supported components | Reconstruct old-reader composition where required |
| Allowed Details | Filter or build valid reviewed combinations | Policy only; no value is present until separately evidenced | Constrains a composition rule, not a caption fact | Constrains prompt composition | Reconstruct explicit compatibility view |
| Category Base | Organize and explain the Category anchor | Never infer or suggest the base Tag from membership alone | Emits nothing | Emits nothing | Preserve the organization adapter |
| Contrary Values | Show the contrary branch when useful | Block or hold only within the applicable owner/context | Hold unresolved same-owner conflicts | Prevent incompatible positive choices; do not automatically create a negative prompt | Preserve exact scope |
| Character/source/outfit/form/species association | Join and navigate identities | Require exact owner and association semantics; a descriptive outfit association does not prove the wearer | Include only under the selected identity/profile policy | Use as reviewed planning context, not a mandatory trigger | Preserve typed entity IDs and adapters |
| Ambiguous compatibility term | Permit exact historical lookup with a warning | Do not offer as a visual fact | Do not emit | Do not prompt | Preserve raw evidence and resolution history |

The JSON proposal contains ten privacy-safe textual fixtures covering these
decisions. No user image, Metadata, prompt, or private System Knowledge is part
of the audit.

## Current implementation comparison

Across the 90 relationship-kind/consumer decisions, the audit records 52
aligned paths, 14 partial paths, 9 current gaps, and 15 generation-planning
decisions deliberately deferred to the existing generation roadmap.

The immediate correctness gap is inherited Category Base. Related Tags can
still display an inherited Category Base as a missing image fact even though
the canonical contract says Category membership is organization-only. Version
3 of safe expansion correctly refuses to auto-add it, but showing `sunlight →
light` as an image-identification suggestion still overstates the evidence.
This is tracked as `BUG-118` and belongs to `KM-06`.

Other gaps are capability gaps rather than corrupt data:

- Usually Related has no search or review-suggestion consumer yet. When records
  are added, they must remain review-only and never safe-add.
- Search canonicalizes aliases but does not yet offer explained traversal of
  specificity, entailment, or composition relationships.
- Training hierarchy handling is partial and primarily owner-scoped; it does
  not yet implement goal-aware entailment, composition, or Allowed Details
  choices. `TRN-02` must evaluate those choices rather than receiving a global
  default from this audit.
- Generation prompt planning does not exist yet. `GEN-08` owns deterministic
  prompt construction, while `GEN-07` owns model/checkpoint-specific observed
  usefulness.

No gap justifies changing current Tag definitions, merging another identity,
removing confirmed Image Knowledge, or rewriting historical training output.

## Schema and compatibility recommendation

`KM-06` should add a layered `consumer_policies.json` authority with stable,
versioned records shaped around:

- a subject selector: relationship kind, exact relationship ID, exact Tag ID,
  or reviewed Tag usage class;
- one consumer ID;
- one action such as canonicalize, discover, suggest for review, permit opt-in
  fact expansion, explain only, enforce a constraint, exclude, or defer to a
  named profile;
- exact owner/scope/context conditions where required;
- default, pack, or user layer; reviewed/disabled state; provenance and
  freshness; and
- forward-compatible unknown fields.

This is a policy registry rather than a six-column payload copied onto all
32,295 relationships. Relationship-kind defaults cover ordinary cases; exact
relationship or Tag records exist only for real exceptions. The resolver must
return the decision and its precedence/explanation path.

The existing semantic graph remains unchanged. Knowledge Packs should carry
known policy records in a new optional section and round-trip unknown future
records. Older packs simply lack the policy layer and use shipped fail-closed
defaults. Old readers continue to receive only the existing explicit
relationship compatibility projections; applicability must not manufacture a
new legacy Tag field.

## Migration and UI consequences

The initial migration should compile the reviewed defaults for all 15 current
relationship kinds and exact policy records for the 16 compatibility-only
historical terms. It must preview counts and differences, preserve user layers,
write with the existing stale guard/backup/read-back/rollback boundary, and
leave Tags, relationships, Image Knowledge, captions, TXT, Metadata, and raw
evidence byte-for-byte unchanged. No note-text classifier is permitted.

The first UI slice should:

- suppress Category Base from image-identification suggestions while retaining
  its organization explanation in Tag Encyclopedia;
- expose Usually Related as clearly advisory review suggestions only;
- show why a result is search-only, review-only, safe for opt-in fact expansion,
  composition-only, compatibility-only, or deferred to a profile;
- let search opt into aliases, broader/narrower concepts, entailments, or
  advisory neighbors with the exact path visible; and
- show restricted Tag usage roles in the Summary area, without moving Meaning
  & Usage notes back into the Relationships area.

Training/profile controls remain in the training/export workflow. Generation
prompt choices remain in `GEN-08`. The relationship editor may link to the
effective applicability policy, but it must not duplicate the policy in every
edge editor.

## Stable implementation ownership

- `KM-06`: policy schema/resolver, migration, search traversal, Related Tags
  enforcement, policy explanation UI, Knowledge Pack compatibility, and
  `BUG-118`.
- `TRN-02`: goal/dataset/model-specific training utility and projection choices
  derived from maximal Image Knowledge.
- `GEN-08`: goal-led prompt planning from reviewed facts, compatibility, and
  explicit user intent.
- `GEN-07`: observed model/checkpoint/adapter/prompt-role usefulness evidence.
- `AUT-07`: reusable Tag construction constrained by reviewed composition and
  applicability policy, without turning generated combinations into facts.

## Validation and unresolved cases

The audit fails closed when a future relationship kind lacks a six-consumer
decision, a representative case uses an unknown mode, an evidence path is
missing, an existence candidate lacks a disposition, an active relationship is
unreviewed, or the effective Tag graph has unresolved findings.

No identity or semantic review remains unresolved from `KM-04`. The remaining
questions are intentionally empirical and belong to their recorded owners:
which caption choices improve a stated training goal (`TRN-02`), which prompt
forms work with a particular model (`GEN-07`/`GEN-08`), and which reusable
combinations should be materialized (`AUT-07`).
