# Character and outfit tag-bridge audit

## Native recovery admission refresh — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: bridge public setup/safe-link/reviewed-link
operations and direct recovery now acquire native pair admission before the
Character Knowledge lock and retain it through terminal receipt, reload and
return. The immutable background setup request carries the same binding into
detached loading and delegated record creation. Foreign or changed profiles are
held before work; an interrupted setup keeps the saved Tag and editor usable.
Final bridge/delegated-record checks pass 93 cases; eight focused native setup
checks cover bound creation and visible hold/retry. These are component and
transaction checks, not live acceptance or new shell-entry evidence. See the
[cross-section evidence ledger](UI_USABILITY_AUDIT_2026-09-23.md)
for ownership and limits. Standalone Character writers/recovery, legacy receipt
integrity, cross-phase retirement and production conversion remain unqualified.

**Roadmap owners:** `KUX-02`, `BUG-022`, `KM-03`, `KM-04`, and `DATA-01`

**Audit date:** 2026-07-22; role-separation refresh 2026-07-23; collection and
composite-decision refresh 2026-08-06; semantic-note refresh 2026-08-17

**Status:** The report-first shipped-default audit and the bounded three-role
default deduplication are complete. Character Source, Character Identity, and
Character Outfit now have distinct tag categories; all 3,216 shipped typed
records have one unique role-compatible candidate. Reviewed links, local
collision review, direct linked-record editing/creation, and source/character/
outfit Tag Details implement steps 2–4 and the explicit-review portion of step 6
without changing Image Knowledge. The compatibility-removal candidate removes
the separate visible browser and passes 67 affected workbench/category checks,
all 484 automated tests, and the complete 102-view supported-1080p matrix with
zero reported layout issues. Direct inspection covers the consolidated Tag
Encyclopedia scopes, Automation Rules, and role-aware Character Knowledge
state; live user confirmation remains the final checkpoint for this slice.
The later `BUG-022` startup/default-vocabulary continuation retains all 3,216
role bridges. Its reviewed manifest resolves the 26 exact broader-identity
candidates without using parentheses as authority: 8 become named outfit
collections and 18 remain Character Identity variations (8 ascensions, 8 class
variants, and 2 forms) with an explicit broader-character relationship.
The current `KM-04` continuation makes canonical `entity_tag` records decisive
for representative source/character/outfit Tags while retaining
`knowledge_tag` as an old-reader projection. The following continuation also
makes Character Source, Associated Character, Version Of, Other Appearance, and
Species / Trait canonical relationships decisive while retaining typed source,
association, and version fields as old-reader projections.

The `KM-04` semantic-note refresh matches 2,628 effective Character Identity
Tags and 127 Character Outfit Tags to current typed records by stable identity
or exact normalized name. It supplies source-, owner-, and variant-aware usage
notes without projecting those typed relationships into broad Tag entailments.
The 151 unlinked community records are reviewed separately: 130 generic
costume/uniform concepts move to ordinary visual Categories, `mod3 (girls'
frontline)` becomes an Alternate, eight duplicate spellings enter recoverable
merge review, and the remaining exceptions retain conservative exact-identity
notes. This refresh changes no Image Knowledge or typed record ownership.

## Question

Can the separate visible Characters/Character Sources/Outfits Knowledge browser
be replaced by tag-centered editing, with a canonical character or outfit SDXL
Tag as the entry point and exact deduplication of the existing parallel records?

## Scope and privacy boundary

The audit read only the repository's shipped `data/defaults/characters.json`,
`outfits.json`, `series.json`, and `community_tags.json`. It normalized names with
the same `normalize_tag()` boundary used by the application and compared each
preferred name plus declared aliases against preferred tag names plus declared
tag aliases.

No active library, image, sidecar, Metadata, cache, user-authored character,
outfit, tag, or Knowledge Pack record was inspected. A future user-layer audit
must run locally inside the application and report aggregate preview counts; it
must not make private records development input.

## Results

| Record set | Total | One exact tag | No exact tag | Multiple exact tags |
| --- | ---: | ---: | ---: | ---: |
| Characters | 2,653 | 2,653 | 0 | 0 |
| Outfits | 102 | 102 | 0 | 0 |
| Character Sources | 461 | 461 | 0 | 0 |

Every source match resolves only through `copyright_series` (**Character
Source**), every character match through `character_identity`, and every
official named outfit match through `character_outfit`. The three tag-ID sets
are disjoint and have the same counts as their typed stores.

Additional integrity checks found:

- zero normalized preferred-name or alias collisions between character records;
- zero normalized preferred-name, alias, or SDXL Tag collisions between outfit
  records;
- zero cross-role tag claims;
- zero dangling outfit-to-character IDs;
- zero dangling character-to-source IDs; and
- zero dangling outfit-to-source IDs.

The `BUG-022` startup follow-up also verifies reviewed alias coverage for the
reported BNA example. `brand new animal` now declares `BNA` as a Character
Source alias, `kagemori michiru` declares source-scoped short name `Michiru`, and
the canonical Character Identity Tag declares the exact reviewed alias `michiru
(bna)`. The short name is not installed as a global Tag alias because source
scope is part of its disambiguating evidence.

## Composite default follow-up

`tools/audit_character_vocabulary.py` reads only shipped defaults and never
writes them. It finds 26 Character Identity records whose balanced trailing
groups leave an exact broader identity in the same typed Character Source,
including the four reported Abigail Williams swimsuit/ascension/outfit cases.
Each row includes the composite and base stable IDs, source ID, and untouched
qualifier groups.

That is sufficient relationship evidence for review, not for an unattended
classification change. The explicit `character_variant_reviews.json` manifest
records the reviewed result. Eight exact official outfit names now represent
outfit collections linked to their base characters. Eight ascensions, eight
class variants, and two forms remain distinct Character Identity collections
with `base_character_id` and `variant_type`. Every exact composite Tag is
preserved, receives the reviewed broader Tag, and has an explicit named
representative link. The audit also removes the representative name from the
component `sdxl_tags` of every shipped outfit and the one remaining shipped
character self-duplicate; zero shipped typed collections now repeat their
representative as a component. No image-facing store is read or written.

The startup/default continuation passes all 1,286 automated tests. A targeted
1200×700 dark/color-blind startup-intake capture keeps **Decide Later** on the
exact, composite, ambiguous, and ordinary parenthetical rows; only the exact
source-aware identity discloses a canonical **Suggested: ...** target, and the
layout has no observed clipping.

The 2026-08-06 collection/default refresh passes all 1,294 automated tests in
one process. Three bounded 900×680 dark/color-blind Character Knowledge captures
cover potential outfits, an explicit class-variation relationship, and an empty
outfit component collection with no observed clipping. Live review remains the
current checkpoint.

The refresh found one earlier import artifact: stable character
`classified_crypto` and outfit `crypto_apex_legends` both represented the known
character tag `crypto (apex legends)`. New shipped defaults retain the character
stable ID and canonical tag, carry forward the declared aliases, and remove only
the duplicate shipped outfit. Default synchronization does not delete an
existing local outfit record; an old-role local link remains a visible bridge
review item.

The earlier shipped Character Source layer had no source tags. The refresh adds
one source-category tag per typed source using the same stable source ID,
preferred name, and declared aliases. This is a reviewed shipped System
Knowledge vocabulary migration, not an assertion that any source tag occurs on
an image. Typed source records remain authoritative behind reviewed links.

## Decision

Use a tag-centered UI and an explicit stable-ID bridge, not display-text
flattening:

1. A source's canonical **Character Source** tag becomes its visible Knowledge
   entry point.
2. A base character's canonical **Character Identity** tag becomes its visible
   Knowledge entry point.
3. An official or user-authored named outfit's exact **Character Outfit** tag
   becomes its visible entry point. Ascensions, class variants, and forms remain
   **Character Identity** tags linked to a broader character.
4. Known characters and outfits share one typed collection model: the linked
   record owns component SDXL Tags, descriptions, appearance/style knowledge,
   stable relationships, provenance, and forward-compatible fields. Its
   reviewed canonical `entity_tag` relationship is the optional named
   representative, not a component or an alias derived from component tags;
   `knowledge_tag` remains an atomic old-reader projection until the `KM-04`
   retirement gate.
5. Tag Details conditionally shows those linked fields and relationships.
6. Associated character identity tags appear as linked chips on an outfit, and
   the inverse potential-outfit chips are editable from the character. The
   association is descriptive: it does not confirm a wearer on an image, restrict
   who may wear the outfit, or automatically append the character tag.
7. Character Sources remain typed linked records. The simple UI exposes one
   reviewed **Character Source SDXL Tag** whose stable ID
   resolves back to the authoritative source record; richer property/work
   relationships remain progressive disclosure under the existing origin
   contract.
8. The role-defining category records are protected semantic anchors. Their
   presentation and inherited base/sensitivity/color details remain editable,
   while deletion, disablement, merge-away, and reparenting are rejected.
   Compatible descendants inherit the role. The protected **Alternate** child
   explicitly stops inheritance with the `ordinary` role because its members
   describe a significantly unusual character/outfit presentation and are not
   names.

## Deduplication contract

Automatic linking is allowed only when one of these conditions identifies one
compatible target:

- an already stored stable source/character/outfit-to-tag relationship;
- an exact normalized preferred-name match; or
- an exact declared-alias match with compatible Character Source and relationship
  type.

All three also require exact role compatibility: source, character, and outfit
records cannot claim tags from another role category even when their display
text matches.

Automatic linking is forbidden for fuzzy or near-name similarity, a same-name
identity from another source, conflicting aliases, one-to-many candidates, and
unreviewed composite outfit or version/form inference. Those cases remain
previewed review items under `BUG-022` and `KM-03`.

Linking never discards the typed record. Any later consolidation must preserve:

- character, outfit, source, and tag stable IDs;
- exact SDXL Tags and declared aliases;
- provenance, confidence, reviewed decisions, user overrides, and tombstones;
- unknown forward-compatible fields;
- Knowledge Pack and portable image references;
- a compatibility lookup for legacy IDs; and
- rollback data sufficient to restore every pre-migration record and link.

Non-conflicting aliases and relationships may be unioned after preview. A
reviewed field is never replaced merely because another layer has a value.

## Required implementation sequence

1. Add a read-only bridge report for shipped and local user layers with linked,
   missing, ambiguous, conflicting, and unchanged counts across sources,
   characters, and outfits.
2. Add explicit source/character/outfit-to-tag stable links without removing
   existing stores or UI compatibility paths.
3. Route matching tag chips into Tag Details sections for identity, Character
   Source, associations, descriptions, provenance, and outfits.
4. Add outfit-side linked character identity chips and exact navigation in both
   directions.
5. Verify existing character assignment, discovery, Review Center, export,
   destination routing, generation selection, Knowledge Packs, defaults, and
   universal-editor behavior against the bridged records.
6. Preview local-layer collisions and require review for every non-exact source,
   character, or outfit case.
7. Remove the separate visible Characters tab only after full bridge coverage,
   compatibility fallback, rollback, scale, accessibility, and 1080p evidence
   pass.

No step may rewrite Image Knowledge, captions, Metadata, TXT, or image files.

The first report-only checkpoint implemented the non-mutating portion of step 1:
exact preferred-name and declared-alias candidates inside **Character Identity**
were shown as candidates, while missing, one-to-many, and duplicate-claim cases remain
reviewable. The shipped result is 2,660 ready characters, 95 ready outfits,
one missing character tag, no ambiguous or conflicting claims, and 461 retained
Character Sources.

The role-separation refresh supersedes those shipped counts without changing the
local review contract: it yields 461 ready sources, 2,661 ready characters, and
94 ready outfits, with no shipped missing, ambiguous, conflicting, or duplicate
claims. The 2026-08-06 reviewed composite decision supersedes only that role
distribution—461 sources, 2,653 identities, and 102 outfits—while keeping the
3,216 total and zero shipped review errors. Synthetic wrong-role, collision,
and 20,000-tag cases remain required.

The bounded writable candidate adds `knowledge_tag` as a separate reviewed
stable-ID relation on source, character, and outfit records; it does not reuse
statistical appearance `tag_associations`. Stored reviewed links are authoritative
across later display-name changes. Exact unambiguous candidates remain **Ready to
link** until a person confirms the complete report, after which the bridge writes
only files containing reviewed relationship changes. It preserves unknown fields
and forward schema versions, rejects stale files, creates a timestamped recovery
snapshot, performs atomic writes and semantic read-back, recovers interrupted
transactions, and rolls all affected source/character/outfit files back together
on any failure. Tag Details displays only these persisted relationships and
navigates linked typed records by stable ID.

The reviewed-collision continuation lets a person resolve a missing, ambiguous,
or conflicting local record against one existing Character Identity SDXL Tag.
Its preview identifies the chosen typed record, exact tag, and every unlinked
competitor currently claiming that tag. One transaction stores the reviewed
winner and stable-ID `reviewed_exclusions` on those competitors; the losing
records, sources, aliases, provenance, unknown fields, and portable IDs remain
intact and visibly require another tag. An existing reviewed owner blocks a
silent transfer. The exclusion decision participates in the same stale-file,
backup, atomic-write, read-back, recovery, and rollback boundary as the link.

Focused compatibility evidence proves that adding reviewed links does not change
export projection or character-question results and that reviewed links plus
exclusions survive Knowledge Pack export/import. Guided review and Category
Workspace regression suites remain compatible. Direct linked-record editing is
now present; typed-record creation, the remaining cross-page/common-shell
evidence, and final compatibility-tab removal remain open. Seventeen focused bridge tests, 79 bridge/workbench/guided-
review/category compatibility tests, all 445 automated tests, and the complete
95-view 1080p matrix pass; the updated selected-record bridge state was inspected
directly with no layout issue.

The v0.25.0 continuation replaces Tag Details' compatibility-tab redirect with a
focused automatic editor for the selected reviewed typed record. Character and
outfit fields retain their stable typed IDs and source/association meanings;
reviewed outfit associations are presented as Character Identity tag chips and
resolved back to character IDs. Legacy unlinked associations remain visible and
preserved. A dedicated record-edit service rejects stale files, snapshots the
target Character Knowledge file, writes atomically, verifies semantic read-back,
and restores the exact prior file on failure. It explicitly preserves the
reviewed `knowledge_tag` link and unknown fields. Fifty-three combined record-edit,
bridge, and workbench checks, all 453 automated tests, and the complete 96-view
1080p matrix pass; the new focused editor was inspected directly with no layout
issue. Direct typed-record creation, remaining downstream/common-shell evidence,
and final compatibility-tab removal remain open.

The next KUX-02 continuation adds explicit source, character, and outfit creation
behind one existing unlinked tag in the corresponding Character Source,
Character Identity, or Character Outfit category. The tag pre-fills the typed
preferred name but remains an independent stable record. Character Source,
identity type, aliases, reusable descriptions, associated/style tags, notes, and
outfit-to-character relations retain their typed schemas; reviewed associated
character chips resolve back to stable typed IDs. The service refuses stale tag
or typed files, an existing reviewed owner, exact canonical/declared-alias
typed-record candidates, invalid relationships, and duplicate typed identity.
It generates one stable record ID and originally created one reviewed
`knowledge_tag` link. The later `KM-04` authority continuation now creates the
canonical `entity_tag` record and that old-reader projection in the same backup,
atomic-write, semantic read-back, recovery, and rollback boundary. It does not
create or rename tags or change any image-facing data. The remaining
downstream/common-shell evidence and final compatibility-tab removal remain
open.

Live v0.26.0 review then found that the focused character editor did not expose
the inverse of the typed outfit-to-character relation. `BUG-062` originally kept
`outfit.character_ids` authoritative while requiring **Associated outfits** to
render as reviewed outfit SDXL Tag chips in the character editor. Adding or
removing a chip resolves the exact typed outfit and updates its stable character
association through the same stale, backup, read-back, recovery, and rollback
boundary. It must not become generic character tag text or an image-level outfit
assignment.

Live review also identified the absent Character Source tag bridge (`BUG-063`).
Character Source schema version 3 now preserves one optional reviewed
`knowledge_tag` relationship. The report-first bridge compares source canonical
names and declared aliases only with Copyright/Series tags, distinguishes
missing/ambiguous/duplicate claims, and includes the source file in the same
stale, recovery, atomic-write, semantic read-back, and rollback boundary. The
focused character editor selects the reviewed source chip, resolves it back to
the typed `series_id` projection, and routes unowned candidates to source-link review. It
does not flatten the source record or assign a copyright tag to an image.

The clarified target is tag-owned presentation: a reviewed character SDXL Tag
shows one Source SDXL Tag and its Outfit SDXL Tags, and those canonical tag names
are the visible identities throughout selection and editing. Typed source and
outfit records remain linked behind them only where stable IDs, provenance,
aliases, or richer fields still require the compatibility schema. A typed/tag
name mismatch is reported for review and cannot produce a second visible choice
or an automatic rename.

The canonical character-tag spelling provides useful candidate evidence.
Balanced trailing parenthetical groups are inspected from right to left: the
last group can identify Character Source, while a preceding group can identify
an outfit or variant. For example, `applejack (equestria girls)` proposes the
existing source tag `equestria girls`; `artoria pendragon (alter swimsuit rider)
(fate)` proposes `fate` as source plus an existing outfit tag for the preceding
group. The bridge may auto-link only exact, unique, role-compatible
canonical/declared-alias matches with reviewed typed owners. Missing,
ambiguous, conflicting, nested, or role-incompatible candidates remain visible
report outcomes. The parser cannot rename or create tags and cannot assign an
inferred relationship to an image. The ordinary editor applies only candidates
that already have one reviewed compatible typed owner; an unreviewed exact source
still routes to the bridge rather than silently creating authority.

The bridge action follows the report status. A **Missing SDXL Tag** row offers
the shared reviewed **Create and Link Tag…** path plus a clearly separate search
for a differently named existing role-compatible Tag. **Ambiguous** and
**Conflicting** rows compare and choose existing identities; **Ready to link**
rows save the verified proposal; **Linked** rows expose no correction action. An
existing-only picker with zero results must explain these valid next steps and
cannot be the terminal result of generic **Review Selected Link…**. Creation and
linking keep their System Knowledge and Character Knowledge transactions
independent, preserve tombstone/collision/stale guards, and return to the same
bridge filter, selection, focus, and scroll after success or cancellation.

The focused character Relationships tab now contains only the reviewed Source
and Outfit tag relationships plus their legacy/review status. General typed tag
text, reusable descriptions, and tendency/source notes remain under **Notes &
Sources**, keeping the relationship workflow and explicit Create/Cancel controls
fully visible at the supported 900-by-680 dialog size.

At the updated v0.26.0 candidate, 68 focused character-edit, bridge, and workbench
checks and all 474 automated tests pass. The complete 100-view 1080p matrix
reports zero layout issues after direct inspection of source-link review and the
focused character/outfit edit and creation states. Transient tag-link validators
are released during dialog teardown, and the Windows Qt test processes exit
normally without the former `python.exe` memory-error popup.

The role-separation continuation makes inherited category role the exact type
boundary for every bridge row, picker, creation path, linked label, and
parenthetical-name suggestion. Tag Details can create or edit a Character Source,
character, or named outfit record inline in its conditional Character Knowledge
tab; preferred name and aliases remain shared tag fields. The exact-tag gallery
appears below Basics instead of requiring a Character Knowledge reference-image
command. Tag Details is bounded to the active monitor and scrolls oversized tab
content internally; embedded typed-record editors no longer contribute their
standalone dialog size to the parent window. Shipped source tags are generated
deterministically from the typed source vocabulary, official named outfits move
to Character Outfit, and the one synthetic Crypto duplicate is consolidated as
described above. A deterministic default audit and synthetic scale checks require
all 3,216 shipped typed records to resolve uniquely while legacy user records are
preserved for review. No image-facing store or file participates. One hundred
seven focused category-role, character-edit, bridge, and workbench checks and
all 482 automated tests pass; the complete 104-view supported-1080p matrix
reports zero layout issues after direct inspection of source creation, the
inline outfit editor, the Basics gallery, protected category details, and a
preserved wrong-role legacy conflict.

The compatibility-removal continuation verifies step 5 against the unchanged
typed registries, then removes only the separate visible list/form editor.
Retained optional character ownership context, guided review, export projection,
character-question generation, Knowledge Packs, defaults, and the universal
editor still consume
the same stable source, character, and outfit records. Role-compatible tags in
the category canvas open those records inline, and their exact-tag Basics gallery
replaces the old reference-image command. Knowledge Health now routes **Open
Categories** to the unified canvas instead of relying on the removed tab's
position (`BUG-064`). No typed record, tag, schema, image fact, or external file
is deleted or rewritten by this presentation change.

The later `BUG-022` image-authority continuation also removes the universal
editor's singleton Type / Known character / Known outfit form. Confirmed
Character Identity, Character Source, and Character Outfit Tags now drive the
grouped image view; reviewed bridge links can offer missing stable Tags without
creating an owner, and multiple identities remain **Ownership not specified**.
Legacy `CharacterAnnotation` records survive as lossless optional ownership/role
context and are not rewritten by an unrelated ordinary save.

The final candidate evidence is 67 passing affected workbench/category checks,
all 484 automated tests passing, and a complete 102-view supported-1080p matrix
with zero reported layout issues. Direct inspection covered Categories and
Tags, Knowledge health, Automation Rules, and role-aware Character Knowledge
states. Live user confirmation remains the final acceptance step for the
compatibility-browser removal; the separate KUX-02 selection-history, saved-view,
and final cross-scope-shell criteria remain open.

The later `KM-04` representative-link continuation makes canonical
`entity_tag` records authoritative without flattening the typed collections.
One cached layered index supplies Character Tag review, Character-aware Image
Knowledge, related suggestions, Tag Details and the embedded source/character/
outfit editor, Category and ordering tools, and duplicate-Tag lifecycle work.
Canonical disabled or unreviewed history suppresses a stale `knowledge_tag`
projection, and competing active targets resolve to no representative. The
bridge and linked-record creation save `relationships.json` and the projection
under one stale guard, backup, semantic read-back, rollback, and pending-
manifest recovery boundary. `knowledge_tag` remains an old-reader and exact
historical/portable projection; source, associated-character, version, and
trait relationship migration was the next open row under `KM-04`.
The candidate passes 174 focused core/recovery/scale checks and five exact Qt
behavior cases. A bounded 900-by-680 canonical-only record-editor capture has
no controls outside the window; unreadable offscreen glyphs remain covered by
the exact Qt text/state assertions rather than visual inference.

The following `KM-04` cross-entity continuation adds one layered cached resolver
for Character Source, Associated Character, Version Of, Other Appearance, and
Species / Trait. Canonical presence suppresses stale typed projections even
when disabled or unreviewed, and conflicting single-target authority fails
closed. The focused editor exposes Version Of through a reviewed Character
Identity Tag and writes changed source, association, and version records with
their `series_id`, `character_ids`, `base_character_id`, and variation-type
projections in one stale-guarded recovery transaction. Unrelated autosaves keep
unresolved authority and projections intact and do not repeatedly revise
unchanged relationships. The universal workspace discloses projected Character
relationships read-only and hands them to Tag Details or Character Tag review;
Other Appearance and Species / Trait remain canonical-only writers whose
owner-scoped suggestions require image review. Observed tendencies never become
Species / Trait authority, and the retired folder-question path can no longer
create an unlinked typed character or source.

The final focused gate passes all 80 exact resolver, transaction, suggestion,
question, and Qt workspace checks plus all 20 public-source/documentation
checks. Normal Windows captures of the 900-by-680 Character Relationships tab
and 1,120-by-720 read-only Version Of workspace report no layout issue and were
inspected directly. The wider boundary reached 346 passing tests before the
independently reproducible resolved-`BUG-068` invalid-details regression and an
unchanged canonical-rename modal prevented completion; neither path reads or
writes this cross-entity authority.

At the v0.23.0 writable-link checkpoint, twelve focused bridge checks plus the
focused workbench suite covered exact/alias
readiness, persisted links, missing/wrong-category/fuzzy rejection, ambiguity,
duplicate claims, same-name/different-source identities, outfit associations,
unknown-field round trips, stale rejection, two-file rollback, and the no-write
boundary, interrupted recovery, and a 20,000-tag/2,755-identity bounded report.
The compatibility UI remained because steps 5–7 and their full scale,
accessibility, visual, downstream, and local-layer evidence are not complete.
All 439 automated tests passed, and the full 95-view 1080p visual matrix plus the
post-recovery-change seven-page startup smoke pass report zero layout issues
after direct inspection of both the review and linked Tag Details states.

## Verification gates

- synthetic same-name/different-source characters remain distinct;
- base character, outfit, and version/form composite tags do not merge;
- exact aliases link once without duplicating search or caption output;
- missing and one-to-many candidates stay unchanged and reviewable;
- associated-character chips navigate by stable ID and never confirm image facts;
- character assignment and export remain byte/semantic compatible where no user
  change was requested;
- migration interruption and stale-file changes roll back without losing either
  store;
- default updates, overrides, disabled defaults, and Knowledge Packs round-trip;
- all 3,216 shipped source/identity/outfit role records and a synthetic
  20,000-tag vocabulary stay responsive; and
- keyboard, screen-reader, long/Unicode, light/dark/high-contrast, and supported
  1080p states pass before the old browser is removed.

**Recommended reasoning effort:** Extra high, because the UI simplification is
straightforward but the compatibility bridge affects stable identity, defaults,
portable references, discovery, export, and rollback.
