# resolved-bug-114-taxonomy-2026-09-01 documentation history

Archived 2026-09-01. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="bug-114-history"></a>
<!-- collectigen-history:start bug:BUG-114 -->
### BUG-114 — Occupation Tags shared the Apparel > Uniform Category

- **Status:** Resolved
- **Reported:** 2026-08-11 during the first `KM-04` shipped-vocabulary
  Meaning & Usage audit
- **Area:** System Knowledge Categories, shipped community/promoted Tag
  layering, suggestion grouping, and training order
- **Severity:** Medium; no image fact or user override is corrupted, but the
  effective taxonomy presents occupations and character roles as garments and
  gives them outfit ordering and color, which can mislead Tag browsing,
  suggestions, and future projection logic
- **Observed:** Stable Category ID `subject_occupation` is currently named
  **Uniform**, lives under **Apparel**, and owns uniform-specific child
  Categories. The community layer nevertheless assigns 22 non-garment concepts
  such as `doctor`, `teacher`, `pilot`, `ninja`, `soldier`, and `warrior` to
  that same ID. The earlier source audit and changelog describe an
  **Occupation / Role** Category, but the effective shipped hierarchy has no
  independent Category with that meaning. Applying the new high-observation
  audit naively would also place `virtual youtuber` and `magical girl` under
  Apparel > Uniform.
- **Evidence and interpretation:** Exact current Category and effective-Tag
  inspection reproduced the collision without reading private System
  Knowledge. The licensed 2026-04-28 Danbooru wiki export, verified against
  SHA-256
  `a68a0da07dd233dafd3fe449af40a8687b1b8eb9cecfa912d10da78d31b3fb10`,
  confirms the 22 source meanings. Twenty-one are subject occupations or roles;
  `police` is broader and includes personnel, equipment, vehicles, places, and
  scenes, so Theme is the more accurate current Category. This is a stable-ID
  semantic collision between a garment Category and source classifications,
  not evidence that a uniform implies a person's occupation on an image.
- **Expected:** Preserve `subject_occupation` as the established Apparel >
  Uniform Category and its uniform children. Add a separate reviewed
  **Occupation / Role** Category outside Apparel, move evidence-supported role
  Tags there, place broader scene/theme concepts according to their actual
  meaning, and retain field-level personal overrides. Category membership must
  not assert a role, uniform, or other fact on an image.
- **Disposition:** Fixed within the active `KM-04` semantic-default audit rather
  than creating a new roadmap deliverable. A new top-level `subject_role`
  Category owns 21 reviewed source roles plus `virtual youtuber` and `magical
  girl`; `police` moves to Theme; true uniform Tags and uniform-specific child
  Categories remain under the original stable ID. All 24 moved roles/themes
  receive concise reviewed Meaning & Usage notes and source provenance.
- **Verification:** The checked semantic compiler verifies the exact 78-page
  combined audit source, useful non-boilerplate notes, Category identities,
  default drift, and canonical relationship/value endpoints. All 167 focused
  semantic, Allowed Details, modifier, Category Workspace, promotion/default,
  and public-source checks pass, followed by the complete 1,685-test repository
  gate in 543.22 seconds. The versioned documentation/source gate adds 30
  passing checks, and the full 175-view synthetic Qt matrix reports zero layout
  issues for `v0.80.0`.
- **Roadmap ID:** `KM-04`
- **Recommended reasoning effort:** High, because the correction must separate
  semantic role from outfit presentation without changing stable uniform
  identity, personal overrides, ordering authority, or image facts.
- **Checkpoint:** Approved `v0.80.0` `KM-04` Meaning & Usage checkpoint.


<!-- collectigen-history:end bug:BUG-114 -->

