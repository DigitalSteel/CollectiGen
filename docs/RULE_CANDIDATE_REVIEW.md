# Automation and conflict rule candidate review

**Status:** Proposed for maintainer review on 2026-07-18. Nothing in this
document is active, promoted, or approved.

This review supports the completed [`AUT-03`](ROADMAP.md) rule authority and the
layering/promotion work in [`KM-04`](ROADMAP.md). If approved, candidates still
need to enter the private reviewed-default promotion workflow described in
[`KNOWLEDGE_RELEASE_POLICY.md`](KNOWLEDGE_RELEASE_POLICY.md). This document is
evidence and a decision record, not a competing backlog or rule store.

## Decision rule

Prefer the more detailed tag only when all of these are true:

1. The detailed tag semantically entails the broad tag. Removing the broad tag
   must not remove a separate fact.
2. The words refer to the same kind of thing. A suffix match alone is never
   evidence of a relationship.
3. The target detailed tag exists in the known vocabulary, or a reviewed
   wildcard expansion proves that it will exist.
4. The rule is deterministic and idempotent. Ownership or taxonomy ambiguity
   makes it review-gated rather than automatic.
5. Existing user decisions remain authoritative. A locally disabled shipped
   rule is not silently reintroduced through a new family.

For example, `blue fire` entails `fire`. By contrast, `depth of field` does not
describe a kind of `field`; `on bed` does not replace the object tag `bed`; and
`arms behind back` does not replace the body-part tag `back`. Those are lexical
collisions, not broad/specific relationships.

## Evidence inspected

- Shipped rules: 7 value lists, 15 fixed merges, 28 wildcard rules, and 15
  combination rules.
- Local rules: 3 value lists, 5 fixed merges, 5 combination rules, 2 disabled
  shipped rules, and no local wildcard or ignore rules.
- Known vocabulary: 10,929 SDXL Tags; 4,936 have positive local usage counts.
- Local library cache: 9,537 image records with no cached read errors. The cache
  was current during this review. A new direct network-sidecar scan exceeded the
  bounded audit time, so image-level co-occurrence evidence below comes from the
  current local cache rather than a newly completed full network pass.
- Existing engine behavior, rule audit, conflict ownership handling, promotion
  contract, and current default/user layering.

The cache found only 11 uncovered suffix-shaped co-occurrences, each on one
image. That is useful for discovering examples but too sparse to establish a
rule by frequency. Semantic review remains the deciding evidence.

## Proposed automation package

The immediately promotable package below contains 12 rule definitions. A
deterministic audit exercised 53 representative inputs, including every existing
color-item base, every new base, all wildcard families, repeated application,
and the fixed merge. All 53 passed with no duplicate, missing-variable,
confidence, or idempotence issue.

### A. Consolidate existing rules without changing their meaning

| Decision | Wildcard/value list | Removes | Confidence | Notes |
| --- | --- | --- | --- | --- |
| Approve | `{color} {ordinary colorable item}` | `{ordinary colorable item}` | 0.98 automatic | Replaces 18 separate ordinary color-item rules. List: shirt, pants, hoodie, dress, skirt, sweater, bodysuit, leggings, uniform, jacket, coat, gloves, boots, socks, scarf, shoes, cape, cloak. |
| Approve | `{color} {sensitive colorable item}` | `{sensitive colorable item}` | 0.98 automatic, sensitive | Replaces the bikini and swimsuit rules while preserving their safety classification. |
| Approve | `{color} {questionable colorable item}` | `{questionable colorable item}` | 0.98 automatic, questionable | Replaces the bra and panties rules while preserving their safety classification. |
| Approve | `{animal} ears` | `animal ears` | 0.99 automatic | Retains the existing species-ear wildcard without an unnecessary second-level feature variable. |
| Approve | `{animal} tail` | `animal tail`, `tail` | 0.99 automatic | One wildcard now handles both existing animal-tail precedence and the proposed generic-tail precedence. |
| Approve | `{color} skin` | `skin`, `colored skin` | 0.98 automatic | Replaces the two identical-pattern rules with one multi-remove rule. |

The consolidation must also remove the two current animal-ear/animal-tail
combination rules. They duplicate the wildcard behavior exactly. The material
jacket rule remains separate because it expresses a different modifier family.

### B. Extend reviewed value lists

Add these bases to `ordinary colorable item`, after verifying every generated
colored form against the vocabulary during promotion:

`choker`, `crop top`, `leotard`, `pantyhose`, `hairband`, `bowtie`, `necktie`,
`camisole`, `sailor collar`, `apron`, `robe`, `vest`.

The rule editor/promotion validator should omit expansions whose detailed target
does not exist. A template must not invent a tag merely because its words sound
plausible.

### C. New detailed-precedence candidates

The placeholder-based rows below are wildcard rules, not separate fixed-rule
features. Where a proposed behavior overlaps an existing rule, the package
replaces both with one wildcard family.

| Recommendation | Rule | Result | Confidence | Reason |
| --- | --- | --- | --- | --- |
| Approve | `{color} fire` + `fire` | keep `{color} fire` | 0.98 automatic | Colored fire entails fire; `blue fire + fire` also appeared in cached usage. |
| Approve | `single {single hairstyle}` + `{single hairstyle}` | keep detailed tag | 0.98 automatic | `single hairstyle = hair bun, braid`; count-specific form entails the generic style. |
| Approve | `{twintails modifier} twintails` + `twintails` | keep detailed tag | 0.98 automatic | `twintails modifier = low, short, uneven`; all known forms entail twintails. |
| Approve | `{fingernail modifier} fingernails` + `fingernails` | keep detailed tag | 0.98 automatic | `fingernail modifier = sharp, long, very long`; all known forms entail fingernails. |
| Approve | `{teeth modifier} teeth` + `teeth` | keep detailed tag | 0.98 automatic | `teeth modifier = sharp, clenched, round, buck`; replaces the existing fixed `sharp teeth` rule and the proposed fixed `clenched teeth` rule with one family. `Brushing teeth` is excluded because it is an action, not the same descriptive role. |
| Approve | `pointy ears` + `long pointy ears` | keep `long pointy ears` | 0.98 automatic | The detailed tag strictly entails pointy ears. |

### D. Compositional modifier merging

The desired behavior is broader than precedence. Compatible detail tags should
be able to compose:

`shirt` + `brown shirt` + `leather shirt` → `brown leather shirt`

The general candidate shape is:

```json
{
  "remove": [
    "{composable item}",
    "{color} {composable item}",
    "{material} {composable item}"
  ],
  "replace": "{color} {material} {composable item}",
  "confidence": 0.85,
  "requires_review": true
}
```

Approve this as a rule design, but do not promote it as an unconstrained active
wildcard yet. Independent `{color}`, `{material}`, and `{composable item}` lists
form a Cartesian product and the current engine will create the rendered target
without checking that it is known. Local vocabulary inspection found material
variants for pants, skirt, bodysuit, jacket, gloves, and boots, but only one
known color/material/item triple: `black leather jacket`. It did not contain
`leather shirt` or `brown leather shirt`; `brown shirt` was observed seven times.
A public community-source query returned no usable evidence for the requested
shirt terms, so it is not being treated as support for inventing them.

Safe implementation should therefore generate or activate only reviewed
expansions whose exact composite target exists. With current data, the first
concrete candidate is:

`jacket` + `black jacket` + `leather jacket` → `black leather jacket`

The local vocabulary recorded 232 uses of `black jacket`, 1 of `leather jacket`,
and 16 of `black leather jacket`; the generic `jacket` vocabulary record exists
but currently has no positive local usage count.

The review UI should show the source tags, exact target, vocabulary status,
library count, and affected-image examples. A maintainer may separately approve
a genuinely new composite vocabulary tag, but creating a rule must not add one
implicitly. After more verified targets exist, the fixed rules can be generated
from one wildcard template without displaying or storing duplicate semantics.

### E. Hold for review rather than automate

| Candidate | Disposition | Why |
| --- | --- | --- |
| `light blue hair` + `blue hair` | Review-gated | Likely detail hierarchy, but color taxonomies may treat these as separate bins and ownership can differ. Seen once in the cache. |
| `very dark skin` + `dark skin` | Review-gated | Likely intensity hierarchy, but the same taxonomy/ownership concern applies. Seen once. |
| `very long hair` + `long hair` | Approved hierarchy direction; implementation pending | The reviewed target makes `very long hair` more specific than `long hair`, keeps both valid Image Knowledge facts, and lets a concise training profile use **Keep Most Specific**. Do not change the shipped conflict until the typed relationship migration, owner-aware evaluator, projection trace, and regression batch land together. |
| `arm/back/shoulder tattoo` + `tattoo` | Review-gated | Location detail may coexist across different subjects or body regions; each appeared once. |
| `seductive smile` + `smile` | Review-gated | `Seductive` is subjective and may refer to a different subject. Seen once. |
| Any breast-size merge | Excluded from this package | The local profile explicitly disabled the shipped small- and large-breast merges. Do not recreate that behavior through a wildcard. |

### F. Explicitly rejected lexical matches

Do not create rules for `on bed/bed`, `on couch/couch`, `depth of field/field`,
`arms behind back/back`, or similar suffix matches. The shorter word represents a
different semantic role. Also hold `body freckles/freckles` and
`hair ribbon/ribbon`: their community meanings and possible separate referents
need vocabulary evidence, not word-shape reasoning.

## Proposed diagnostic conflict package

Conflict rules flag review; they never rewrite image data.

| Recommendation | Conflict | Scope/severity | Notes |
| --- | --- | --- | --- |
| Approve expansion | Female exact counts: `1girl` through `5girls`, plus `6+girls` | image/error | Extend the current 1–4 rule. `multiple girls` is not an exact count and stays outside this mutual-exclusion group. |
| Approve expansion | Male exact counts: `1boy` through `5boys`, plus `6+boys` | image/error | Extend the current 1–4 rule. |
| Approve new | Other-subject exact counts: `1other`, `2others`, `3others`, `4others`, `6+others` | image/error | Different exact counts cannot both be correct. No known `5others` tag was found. |
| Approve new | `solo` against each 5/6+ girl/boy count and each 2+/6+ other count | image/error | Use separate pair rules; one large mutual-exclusion group would incorrectly make the plural counts conflict with one another. |
| Approve new | `1girl` vs `multiple girls`; `1boy` vs `multiple boys` | image/error | Exact one and explicitly multiple cannot both be correct. |
| Review | Flat/small/medium/large/huge/gigantic breasts | same character/warning | Diagnostic only. It does not reinstate the locally disabled merge rules. Multiple-character ownership and accepted exceptions remain valid. |
| Review | `open mouth` vs `closed mouth` | same character/warning | Contradictory for one subject, valid across multiple subjects; uncertain ownership must remain review-only. |
| Review expansion | Add `medium hair` to the existing hair-length conflict | same character/warning | Requires a vocabulary decision together with the long/very-long hierarchy question. |
| Review | Animal-tail species | same character/warning | Mirror the current ear-species diagnostic; hybrids, multiple tails, and separate subjects require exceptions/ownership review. |

Before expanding the count rules, update the conflict engine's single-subject
test. It currently recognizes only 2–4 girls/boys and broad `multiple` tags; it
does not recognize 5/6+ counts or plural `other` counts. Without that companion
change, some same-character findings could be labeled as certain when ownership
is actually ambiguous.

## Existing defects and cleanup gates

- The shipped `holding {held_item}` wildcard currently never matches. Template
  normalization changes the placeholder name to `held item`, while the value
  list remains keyed as `held_item`. This is logged as
  [`BUG-010`](BUG_BACKLOG.md) and must be fixed before relying on that rule.
- New value-list names in this proposal use spaces, not underscores, so they work
  with the current matcher. The underlying matcher should still be fixed rather
  than making this an undocumented naming convention.
- Existing review-gated combination rules can render detailed targets that are
  absent from the vocabulary. Promotion should validate actual expansions and
  reject or withhold missing targets.
- The two animal combination rules should be deleted only in the same reviewed
  change that retains their wildcard replacements, avoiding a behavior gap.
- No candidate should overwrite a local rule, disabled-default marker, or
  accepted conflict exception.

## Maintainer review checklist

- [ ] Approve or reject the three safety-preserving color-item families and each
  new ordinary item base.
- [ ] Approve or reject each new detailed-precedence family/fixed merge.
- [ ] Approve the target-validated compositional rule design and review the
  concrete `black leather jacket` expansion; do not infer unsupported shirt
  composites from word order alone.
- [ ] Decide the held color, skin intensity, hair-length, tattoo, smile, and
  breast-size holds explicitly.
- [ ] Approve or reject each conflict expansion and its ownership scope.
- [ ] Fix and regress `BUG-010` before promoting the holding wildcard.
- [ ] Generate the exact working-versus-default diff in the private promotion
  tool; validate vocabulary targets, duplicates, IDs, confidence, safety labels,
  and user-disabled defaults.
- [ ] Preview affected image counts and examples before applying anything; then
  run focused rule/conflict tests and the relevant full gate before an approved
  commit.
