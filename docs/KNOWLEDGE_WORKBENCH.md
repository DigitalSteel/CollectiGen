# Unified Tag Encyclopedia workbench

Roadmap owner: `KUX-02`

## Training and Generation workflow refinement — 2026-09-17

The Encyclopedia remains reusable System Knowledge. Training caption profiles
select from confirmed image facts, and Generate consumes deliberately chosen
prompt terms; neither promotes reusable vocabulary into confirmed image facts.
Keep this distinction in page guidance alongside exact save boundaries: Category
edits save automatically, Tag Details uses **Save Tag**, and linked Character
Knowledge retains automatic saving in its own editor.

Pressing Enter on one exact Tag name or alias opens existing Tag Details within
the current review scope, retaining its category and selection for return.
Partial or ambiguous searches remain browsing decisions. The active category
Actions menu and Tag right-click menu copy only explicitly selected preferred
names, one per line, with no knowledge or prompt mutation. Empty filtered search
and History restoration clear stale controls and examples; recovery errors stay
visible beside the retry action. Evidence and the consolidated user walkthrough
are in [the refinement ledger](TAG_ENCYCLOPEDIA_WORKFLOW_REFINEMENT.md).

## Why this is a distinct task

`CATUX-01` owns semantic category structure, caption sequence, staged category
changes, and category color policy. `KUX-02` owns the repeated interaction shell
around every large System Knowledge collection. Category Workspace is the first
compatible slice, not a reason to force SDXL Tags, people, relationships, and
health findings into the category data model.

The visible application destination and page title are **Tag Encyclopedia**.
This user-facing name reflects the tag-centered organization without renaming
the underlying **System Knowledge** authority or narrower concepts such as
Image Knowledge, Character Knowledge, System Knowledge maintenance, and
Knowledge Packs.

The earlier Knowledge page already contained valuable editors and safe handoffs,
but each top-level tab rebuilds its own search, result list, selection behavior,
commands, and save language. The SDXL Tag view caps 11,000-plus records at 1,000
materialized tree items; Categories mixes a staged Caption Sequence with an
immediate editor; people and reusable sets use another list/form/save pattern;
relationships and health use action-specific tables. Related records therefore
feel like separate destinations even when the user's task is one continuous
search, review, or correction.

## Recommended workspace

Use one persistent workbench frame:

1. A compact command row contains one global search, one adjacent **Review**
   selector, **History** for Back/Forward and recent views, one **New** menu, and
   one **Knowledge Actions** menu. Automatic-save state belongs in the page
   header, not among the commands.
2. A secondary filter row contains removable status/facet chips, saved review
   views, and an explicit result count. Advanced filters open in a bounded panel
   instead of occupying the full row permanently.
3. The main area uses an adaptive list/details layout. At supported 1080p widths,
   results remain beside the inspector; narrower layouts show results or details
   as a focused page with a clear Back action.
4. One selected stable record opens its appropriate inspector. Multiple selected
   records replace the inspector header with a contextual action bar that states
   the exact count and previews any batch consequence.
5. Cross-entity links—category, base tag, character source, rule, health
   finding, and affected image references—open the matching record without losing
   the prior query and selection. Back/forward selection history restores that
   context.

The entity scopes should be short and task-oriented: **All**, **Tags**,
**Categories**, **People & sets**, **Relationships**, and **Review**. They are
scopes over one workbench rather than independent pages with unrelated controls.
The existing specialist editors remain entity-specific inside the inspector.

### Unified Categories scope

The Categories scope must remove the persistent duplication between the
**Category Structure** tree, **Caption Sequence** tree, and direct-membership
chips. Use one category-only navigator beside one contextual inspector:

- The navigator expresses semantic category parentage and does not materialize
  every direct SDXL Tag as a duplicate child row. A tag search reveals its
  owning category and focuses the same stable tag in the inspector's bounded
  chip collection.
- Direct-membership chips are the authoritative visible membership editor.
  They remain searchable, incrementally rendered, count-disclosing, selectable,
  and draggable to an explicit category destination without becoming a second
  category tree. A completed valid drop saves one atomic membership transaction
  automatically and reports saving, saved, or recoverable error state. Hovering
  a collapsed category for 650 ms expands its children without committing a
  drop; leaving cancels the expansion timer.
- Direct-chip selection owns the inspector's contextual evidence. No chip
  selection retains category-plus-descendant examples. One chip switches the
  shared gallery to canonical-or-alias matches for that exact tag; multiple
  chips use and visibly name an **all selected tags** intersection. Clearing
  restores category context, and stale background work from an older selection
  cannot replace it. The Dataset handoff remains available only for one exact
  tag until Dataset can faithfully express category or multi-tag filters
  (`BUG-050`).
- The inspector exposes caption output group and relative before/after placement
  alongside category identity, semantic parent, and color policy. Its compact
  summary states both relationships without implying they are the same. The
  editable Own color retains its compact live swatch plus exact accessible hex
  text, including an explicit inactive state under inherited/no-color policies.
- Whole-sequence work opens an explicit temporary **Arrange caption order**
  drawer or mode using the same records and staged transaction. It is not a
  second permanently live tab or widget tree. Reparenting, membership changes,
  and caption reordering use distinct labelled actions; one ambiguous drag must
  never change more than one relationship.
- Inspector-only edits update the selected record and affected derived labels
  rather than rebuilding the navigator, sequence arrangement, membership chips,
  or unchanged contextual evidence. This Categories design is part of the
  `BUG-046` scale correction as well as the shared-workbench consolidation.

## Large-result behavior

Search and filters operate over stable core records and return a total count,
facets, and a bounded result window. The UI must not silently stop at 1,000 rows.
Use a Qt item model and proxy filtering where measurement supports it; implement
incremental `canFetchMore`/`fetchMore` batches for result sets that should not be
materialized at once. A visible **Load more** or continued-fetch row communicates
what is loaded, and selection is stored by stable ID rather than row number.

Rows should be scan-friendly rather than spreadsheet-dense by default: primary
name, entity type or category path, one meaningful status, and a small count when
useful. Full provenance and infrequent fields belong in the inspector. Offer a
compact density option for expert review, but never make color the only status.

## Find, review, create, and edit

- **Find:** global contains-search, entity scopes, removable filters, recent and
  saved views, exact counts, keyboard focus shortcut, and durable query context.
- **Review:** first-class queues such as needs category, duplicate candidates,
  unreviewed ordering, relationship conflicts, safety/source issues, and recently
  changed records. Review opens the real editor or canonical workflow rather than
  a second implementation. A relationship queue states the exact missing or
  conflicting semantic anchor and why it matters; absence of optional fields is
  not itself a defect. Existing reviewed category anchors and inheritance resolve
  deterministic member relationships automatically without per-tag writes.
  A category with exactly one reviewed direct tag whose normalized canonical
  name equals the category name derives that tag as its effective anchor; an
  explicit reviewed base overrides it. Compatible color and modifier variants
  inherit that anchor and do not become separate missing-relationship findings.
  Zero or multiple exact candidates become one grouped category-level proposal.
  Strong candidate category anchors are grouped into one previewed decision with
  complete affected scope, while genuinely ambiguous cases remain individual
  review questions and an explicit reviewed not-required outcome is available.
  AI, external, or name-based evidence may rank a proposal but never confirms
  System Knowledge without the established review authority.
- **Create:** one **New** menu adapts to the current entity and selection. Creating
  a child category or related record carries the valid parent context visibly;
  partial typing never creates durable knowledge.
- **Edit:** validated existing-record fields—including routine category name,
  color policy, own color, description, and the future typed Default Base SDXL
  Tag—ordinary tag-membership moves, and typed record-local links save
  automatically, with consistent **Saving**,
  **Saved**, validation, and storage-error states. The completed drop, picker
  confirmation, or field commit is the transaction boundary; Undo and Redo save
  its complete inverse/forward transaction instead of creating hidden unsaved
  work. Writes that exceed the interaction budget run outside the UI thread
  while conflicting input is disabled. Routine membership completion invalidates
  only affected category/tag records and examples; it does not rebuild Review,
  image cards, content-safety state, or hidden compatibility results. Category
  merges, category creation/deletion, semantic reparenting, whole-sequence ordering,
  projection-affecting work, and other high-impact structural changes retain an
  explicit previewed staged boundary. In the Tags scope, mouse and keyboard
  Ctrl/Shift multi-selection exposes one **Change Category…** action for the
  complete selected set. It uses the shared bounded searchable stable-ID
  category-path picker, summarizes the affected count and current categories,
  and, after confirmation, writes one atomic recoverable Category Workspace
  transaction with stale-state protection, backup/read-back verification, and
  exact rollback; it never loops through unrelated single-record saves or
  silently applies only to the current row (`BUG-043`).
- **Project and organize:** Knowledge changes reusable System Knowledge only.
  Writing or regenerating adjacent TXT, embedded Metadata, or image file
  locations belongs to Automation as a separate previewed and explicitly
  submitted job with progress, cancellation, verification, and recovery.
  Knowledge may show affected counts and offer one handoff, but saving a tag or
  category never performs or silently queues those external mutations.
- **Relate:** linked IDs are selectable objects, not dead text. Opening a category,
  character, base tag, or rule preserves a navigation trail back to the
  originating record.

## Commands and visual language

Keep the most common primary action visible. Put selection-sensitive secondary
commands in both a right-click menu and a keyboard-focusable **Actions** menu;
the two menus must have matching availability and explanations. A contextual
selection bar replaces rows of permanently visible bulk buttons. Destructive,
cross-entity, or high-impact commands always preview scope and recovery.

The embedded Category Workspace does not repeat the page-wide search or expose
generic floating Move/Actions controls. Its selected-category header shows one
primary **Add Tag...** action and one scope-labelled, keyboard-focusable
**Actions** menu; right-click mirrors that menu. Edit Tag, Change Category,
Arrange Caption Order, lifecycle, and structure operations live in that shared
command state instead of separate persistent buttons. The direct-membership
search remains visible because it is attached to and explicitly filters only
the selected category's tag list. Exiting a review queue uses the page's
canonical **Review** selector rather than a second Show All control.

First navigation builds only the visible category workbench. Hidden Tag Details
and whole Caption Sequence models remain unmaterialized until their edit or
arrange workflows open, and the initial saved-view/context refresh yields to the
next Qt event turn. Reopening the page reuses those models and current stable-ID
context instead of repeating page-wide initialization.

With no selected or restored item, both eager and prepared construction leave
the category inspector unselected. Its **Find a Tag** and **Browse Categories**
actions focus the existing shared search and category tree, respectively;
category-specific membership controls and examples stay hidden until a choice.
Restored query, review filter and stable-ID selection take precedence over this
first-entry guidance. The expert tree and menus remain in the same workbench.

Tag lifecycle commands preserve a visible authority split. **Remove from System
Knowledge…** deletes the selected reusable records only, detaches previewed
incoming stable-ID tag links, and records a local tombstone so a removed shipped
record does not reappear during default synchronization. It remains in the
Category Workspace staged Undo/Reset/Save boundary and leaves Image Knowledge,
captions, Metadata, raw evidence, image files, and Automation rules untouched.
**Always Ignore Tag…** keeps the tag record and writes one exact deduplicated
user Automation rule per selected tag through a verified transaction; its
preview explains that automatic refresh and future managed evidence intake
suppress matching TXT/Metadata/AI findings before review while retaining raw
evidence and confirmed Image Knowledge. The command is unavailable during a structural staged transaction.
Both commands use the complete stable-ID chip selection and appear in matching
right-click and keyboard-focusable Actions menus.

Use restrained surfaces, consistent spacing, text-plus-icon status badges,
visible focus, purposeful empty states, and a sticky inspector header that names
the selected entity and save state. Cards are appropriate for Review summaries
and saved views, not for turning thousands of records into oversized tiles.
Loading placeholders must preserve layout instead of causing the inspector to
jump. Long and multilingual names elide in rows while their exact value remains
available to tooltips and accessibility APIs.

## Architecture and evidence

Core services continue to own storage, parsing, relationships, analysis, and
transactions. The Qt layer supplies reusable query/result models, stable-ID
selection, the adaptive workbench frame, inspector routing, and command surfaces.
No page-local schema, secondary database, or alternate category/tag editor is
introduced.

Before broad migration, benchmark current query construction, 1,000-row widget
materialization, selection refresh, and memory at current scale. Validate the
chosen model with at least 20,000 mixed synthetic records, incremental filtering,
rapid selection, and no-op refresh. Interaction evidence must cover keyboard and
screen readers, exact focus restoration, multi-selection, errors, zero results,
long/Unicode records, and supported 1080p light/dark/high-contrast and
color-blind states.

## Delivery sequence

The first `BUG-046` slice began from `18d0713`: Category Structure is now a
category-only semantic navigator, tag search retains the stable tag inspector
while focusing its owner, staged undo history copies only records an operation
can mutate, and the existing Caption Sequence view fetches 100 tag rows per
explicit increment. Synthetic 10,050- and 20,000-tag regressions enforce the
sub-200 ms staging, first-expansion, and continued-fetch handlers. This is the
responsive compatibility boundary for the later reusable result model; it does
not complete the unified workbench or its temporary arrangement mode. Live user
review accepted this bounded `v0.19.5` slice on 2026-07-21, including the
restored text-backed Own color preview.

The second slice starts from `8bbd461` and supplies the reusable incremental
result model for SDXL Tags first. It exposes 200 stable-ID rows per explicit
fetch, exact counts, selection restoration, extended mouse/keyboard selection,
and a contextual count/action bar. `BUG-043` reuses the shared bounded category
path picker and Category Workspace session: preview discloses mixed current
categories, destination, affected/no-op scope, and the later Save Changes
boundary before staging the complete selection as one undoable checkpoint.
Live review found that an unselected current row could remain in the active
single-record inspector beside a multiple selection. The correction keeps the
current row in the highlighted stable-ID set, makes single-record fields
unavailable for a multiple selection, names the exact frozen tags in preview,
and blocks staging while a single-record save is pending. Single-record field
autosave does not participate in that structural batch.
The 20,000-row model checks and expanded 87-view matrix are current; live user
review accepted the corrected BUG-043 slice on 2026-07-21.

The third slice starts from `0f8a228` and removes the separate visible SDXL Tags
and Categories pages. One **Categories and Tags** surface now owns persistent
search, creation, staged-state review, and Category Structure. Matching tags are
revealed as direct-membership chips in their owning category. Those chips keep an
exact stable-ID Ctrl/Shift selection for one previewed category batch, while tag
settings open in the established autosaving editor as a focused popup. The popup
is unavailable during a staged category transaction, preserving the immediate
tag-field and staged category write authorities without duplicating either one.
The permanent Caption Sequence tab is replaced by a temporary **Arrange Caption
Order…** tool backed by the same staged session, Undo, Save, and recovery boundary.
People, Relationships, Health/review views, navigation history, and saved views
remain later `KUX-02` work.

### Tag-centered characters and outfits

The current `KUX-02` sequence removes the need for a separate visible Characters,
Character Sources, and Outfits browser without flattening those meanings into
plain tag text. Category role is authoritative: **Character Source** contains
source tags, **Character Identity** contains canonical character tags, and
**Character Outfit** contains named outfit tags. The
role-compatible tag is the entry point and Tag Details conditionally shows its
linked typed fields and cross-role relationships. An outfit association remains
descriptive rather than a wearer restriction or an instruction to add the
character tag to every image containing that outfit.

The three role-defining categories are protected semantic anchors. Their safe
presentation and inherited-policy details remain customizable, but they cannot
be deleted, merged away, disabled, or reparented. Compatible child categories
inherit the role automatically; protected **Alternate** explicitly stops that
inheritance and remains an ordinary descriptive collection. Tag behavior
therefore follows the category graph rather than a separate character/outfit
checkbox or a hard-coded list of category names.

A repository-default audit begun on 2026-07-22 found the prior shared identity
bucket held 2,660 character and 95 outfit tags while all 461 typed Character
Sources lacked source tags. The role-separation candidate adds one deduplicated
source tag per shipped source, moves official named outfits to their own category,
and consolidates the one synthetic character/outfit duplicate while retaining
the character stable ID. The result is 461 sources, 2,661 characters, and 94
outfits with exactly one role-compatible tag each. This makes an exact-link bridge
preferable to another top-level UI, but is not evidence that display-name
flattening is safe. Local missing, same-name/different-source, composite, alias,
and one-to-many cases remain previewed review outcomes.
The later reviewed composite decision preserves the 3,216-record total while
superseding that distribution with 2,653 Character Identity and 102 Character
Outfit records.

Automatic deduplication is limited to stored stable relationships and exact
canonical/declared-alias matches with compatible source and relationship type.
Fuzzy, lexical, source-conflicting, and meaning-level candidates require review.
The bridge preserves character/outfit/source stable IDs, exact tags, aliases,
provenance, overrides, unknown fields, portable references, and compatibility
lookups; it never rewrites Image Knowledge or turns a reusable association into a
confirmed per-image fact. UI consolidation belongs to `KUX-02`, candidate
classification to `BUG-022`/`KM-03`, and any schema or default-layer migration to
`KM-04`/`DATA-01`.

The aggregate evidence, exact-match boundary, migration sequence, and verification
gates are recorded in the [character and outfit tag-bridge
audit](CHARACTER_TAG_BRIDGE_AUDIT.md).

The first bridge checkpoint was deliberately read-only. A pure service
evaluates exact preferred names and declared aliases only within **Character
Identity**, preserves every typed and tag stable ID, and marks missing,
one-to-many, or duplicate-claim cases for review. The unified canvas exposes that
report under **More > Review Character Tag Links…** through a model-backed
200-row incremental table with Character Source and outfit association context.
The current writable candidate distinguishes persisted **Linked** relationships
from exact **Ready to link** candidates. After explicit confirmation it adds a
separate reviewed `knowledge_tag` stable-ID relationship to each safe source,
character, or outfit record through one stale-guarded, backup-protected, read-
back-verified transaction that writes only changed typed files. It preserves
unknown fields and forward schema versions, recovers interruptions, and rolls
all affected source/character/outfit files back together on failure. It does not
create or merge tags, infer fuzzy/composite matches, or rewrite image-facing
data.

Tag Details now conditionally shows persisted typed records, Character Source,
identity/alias/description/evidence summaries, associated outfits, and outfit-
side associated characters with stable-ID navigation. The existing Characters
tab remains the compatibility editor while direct editing parity, local
collision review, downstream compatibility, scale, accessibility, and visual
gates are completed; hiding it now would still remove capability.

The reviewed-collision continuation keeps that compatibility boundary while
making local ambiguity actionable. **Review Selected Link…** searches only the
existing Character Identity vocabulary through the shared bounded stable-ID
picker. Its confirmation names the chosen record/tag and every unlinked competing
record; the verified two-file transaction stores the reviewed winner and durable
stable-ID exclusions for the competitors. It never silently transfers an already
reviewed owner, creates a tag, merges typed records, or changes image-facing data.
Those decisions round-trip through Knowledge Packs, while export and character-
question output remain unchanged by the bridge relation itself.

The next direct-editing slice keeps Tag Details open and replaces its redirect
into the compatibility Characters tab. **Edit Linked Record…** opens one focused
autosaving editor for the selected reviewed character or outfit record. Character
identity, Character Source, aliases, reusable descriptions, associated/style
SDXL Tags, origin, creator, and outfit notes remain typed Character Knowledge;
they do not flatten into the tag record. Reviewed outfit-to-character relations
are selected as Character Identity SDXL Tag chips and resolved back to stable
typed character IDs. Existing associations whose characters do not yet have a
reviewed tag link remain visible and preserved instead of being discarded or
pretended to be tags.

Each validated edit is one record-local automatic transaction with stale-file
rejection, a recovery backup, atomic replacement, semantic read-back, and exact
rollback. The reviewed `knowledge_tag` relationship and unknown future fields
are explicitly invariant. The editor returns to the same Tag Details relationship
and refreshes only Character Knowledge presentation; it never renames the SDXL
Tag, assigns an image fact, or rewrites captions, Metadata, TXT, raw evidence, or
image files.

The direct-creation continuation makes an existing unlinked role-compatible SDXL
Tag the required entry point. Tag Details offers one matching action: **Create
Character Source Record…**, **Create Character Record…**, or **Create Outfit
Record…**. It opens the focused typed editor above the same tag, whose display
name pre-fills the typed preferred
name, while Character Source, identity type, aliases, reusable descriptions,
associated/style SDXL Tags, origin, creator, outfit notes, and outfit-to-character
relations retain their existing typed fields. Reviewed associated character tag
chips resolve back to stable character IDs. Creation is explicit rather than an
autosave of partial input; when accepted, it generates one stable typed-record
ID and stores one reviewed `knowledge_tag` relation to the existing entry tag.

The `BUG-068` September follow-up shortens this existing workflow. Image-editor
**Create New Tag…** opens the shared creation form directly; after verified
creation and successful image staging it returns automatically to that image.
Character creation keeps Source on the Identity tab. Its bounded source search
offers **Create Source and Use** for a new exact name, or an explicit missing
source-record action for an existing compatible Tag. These use the existing
confirmed-identity and typed-record writers. A saved source remains reusable
if character editing is cancelled; a typed-source failure preserves a verified
Tag and reports a retry/review path. Existing typed matches, wrong roles,
removed identities and stale state retain their explicit review or recovery
holds. No source/character workflow saves an image or rewrites raw evidence.

The creation service rejects stale tag or Character Knowledge files, an existing
reviewed tag owner, an exact canonical/declared-alias typed-record candidate,
invalid Character Sources or associated characters, and duplicate typed
identities before writing. Possible existing matches return to **Review Character
Tag Links…** instead of creating another identity. A successful creation uses a
timestamped recovery backup, atomic replacement, semantic read-back, and exact
rollback. The typed-record writer does not create or rename the SDXL Tag, assign an image fact, or
rewrite captions, Metadata, TXT, raw evidence, or image files. Remaining
downstream/common-shell evidence stays on the compatibility path, so final
Characters-tab removal remains open.

Character-to-outfit editing uses the same typed inverse rather than another tag
list. The focused character editor shows **Potential outfits** as reviewed
outfit SDXL Tag chips. Each selected tag must resolve to exactly one reviewed
typed outfit record; adding or removing it updates that outfit's stable
`character_ids` relation in one automatic Character Knowledge transaction.
Legacy associated outfits without a reviewed tag remain visible and preserved,
and unresolved or multiply owned tags return to bridge review rather than being
stored as free text. The relation describes a reviewed native/default outfit; it
does not assign a wearer or outfit to any image (`BUG-062`).

Characters and outfits use one collection contract. The typed record contains
the reusable component SDXL Tags, descriptions, appearance/style knowledge,
relationships, and provenance; an optional reviewed `knowledge_tag` is the
canonical named representative and entry point, not another component. This is
why component Tags never participate in representative-name matching. An
official or original character/outfit is authored the same way: create its name
Tag in the Character Identity or Character Outfit role category, create/link the
typed collection, then edit the Tags that describe it. Character Source and
provenance distinguish origin. The protected role categories type direct Tags
and compatible descendants automatically, while protected **Alternate** stops
inheritance and remains descriptive vocabulary for unusually different
presentations.

Character Source now uses the reviewed tag bridge rather than a name-only
dropdown. Character Source schema version 3 keeps the typed record authoritative
and adds one optional reviewed stable-ID relationship to an existing
Copyright/Series SDXL Tag. The report-first bridge includes sources alongside
characters and outfits, and the focused character editor shows one **Character
Source tag** chip resolved back to the source's stable typed ID. A copyright tag
without exactly one reviewed source owner routes to source-link review; it is
never copied into generic associated tags or treated as an image fact. Existing
unlinked `series_id` relationships stay visible and preserved while source-tag
candidates are reviewed (`BUG-063`, `KM-04`, `DATA-01`).

The reviewed character SDXL Tag is therefore the visible owner of both
relationships: one Source SDXL Tag and zero or more Outfit SDXL Tags. Their
canonical tag names are what the user searches, selects, and sees. Typed source
and outfit records can remain behind the tag links for stable IDs, provenance,
aliases, and richer fields, but they do not create a second visible source/outfit
name system. Name mismatches or missing links are bridge-review work, not
free-text associations or silent record renames (`BUG-062`, `BUG-063`).

Canonical character-tag names can seed those links. Balanced trailing
parenthetical groups are analyzed from right to left: the final group is a
Character Source candidate, while an earlier group can be an outfit/variant
candidate. Thus `applejack (equestria girls)` can propose the existing
`equestria girls` source tag, and `artoria pendragon (alter swimsuit rider)
(fate)` can propose existing `fate` and outfit tags. These are evidence
candidates, not string-authoritative assignments. Only one exact reviewed
canonical/declared-alias resolution per role may link automatically; missing,
ambiguous, conflicting, nested, or role-incompatible candidates stay in bridge
review. The parser neither changes the character tag nor creates new source or
outfit tags and never confirms the relationships on an image.

At the updated v0.26.0 candidate, 68 focused character-edit, bridge, and
workbench checks and all 474 automated tests pass. The complete 100-view 1080p
matrix reports zero layout issues. Direct inspection accepts source-link review
and the focused character/outfit edit and creation dialogs. The character
Relationships tab contains the actual Source and Outfit tag links, while general
typed descriptions and free-text fields live under **Notes & Sources**, keeping
the explicit Create/Cancel controls reachable at supported 1080p. Dialog teardown
releases transient tag-link validators so Windows Qt test processes exit normally
without the former `python.exe` memory-error popup.

The role-separation continuation adds direct Character Source creation and
editing to that same inspector and restricts every picker, bridge row, creation
action, and parenthetical-name candidate to its inherited role category.
Source-, character-, and outfit-only fields edit inline in the conditional
**Character Knowledge** tab; the shared tag name and aliases are not repeated in
another popup. The Character Source and association fields use stable SDXL Tag
chips, including on outfit records. Exact matching images use the shared gallery
directly below **Basics**, where the former blank area provides the evidence
context without a separate **Find Reference Images** command. The focused Tag
Details window derives its initial size from the active monitor's work area and
uses one outer scroll boundary; the gallery and embedded typed-record editors
therefore cannot force the bottom action below the screen at supported scaling.
The shipped candidate has 461 source, 2,661 identity, and 94 outfit tags for
3,216 typed records, with no missing, ambiguous, conflicting, or cross-role
claims. Local legacy links with an old role are preserved as review findings;
they are never silently reassigned or deleted. This migration changes System
Knowledge defaults only and never changes an image-facing fact or file.

The compatibility-removal continuation then removes the separate visible
Characters/series/outfits browser and its independent list/form/manual-save
authority. Character Source, Character Identity, and Character Outfit categories
plus their role-compatible tags are the only discoverable entry points in
Knowledge; the conditional inspector edits the same typed records through the
reviewed stable links. The typed registries remain available to image character
assignment, guided review, export projection, destination/routing, Knowledge
Packs, defaults, and the universal image editor, so removing the browser does not
remove or migrate those downstream meanings. Knowledge Health's **Open
Categories** command targets the category canvas by identity rather than the old
tab position (`BUG-064`). The final consolidation candidate passes 67 focused
workbench/category checks, all 484 automated tests, and the complete 102-view
supported-1080p matrix with zero reported layout issues; the consolidated
Categories and Tags, Knowledge health, Automation Rules, and role-aware
Character Knowledge states were also inspected directly. Live user
confirmation closes this character compatibility-browser slice, but the broader
KUX-02 selection-history, saved-view, and final cross-scope shell work remains
open.

The navigation-continuity continuation makes the primary Categories and Tags
canvas a durable workspace. **Back** and **Forward** restore the global query,
built-in or named review view, selected stable category/tag, and selected direct
tag chips without depending on row positions. **Save Current View...** stores a
machine-local name, query, and built-in review filter in the existing Qt UI
settings file; the review selector reopens it, while **More > Recent Views**
offers the bounded recent context trail. Editing a saved query detaches to its
underlying built-in filter so the saved definition is not silently overwritten.
Deleting a saved view changes UI convenience state only. No saved or recent
view becomes System Knowledge, and none writes Image Knowledge, captions,
Metadata, TXT, raw evidence, or image files. `KUX-02` remains open for the
remaining Knowledge-health/Automation handoffs and final cross-scope shell
evidence. The approved `v0.29.0` checkpoint passes 37 focused workbench tests,
66 neighboring Category Workspace/Setup checks, all 489 automated tests, and
the seven-page supported-1080p smoke matrix with zero reported layout issues;
the updated command row was inspected directly.

Once the static maintenance destination is removed, the category-and-tag canvas
is the sole visible Tag Encyclopedia workspace. It is therefore embedded
directly beneath the page header rather than wrapped in a one-item tab bar.
This presentation change reclaims vertical space without changing stable
navigation context, the Category Workspace, or the real multi-tab Tag Details
editor.

The first consolidation removes the separate **Rule relationships** tab rather
than treating a static read-only summary as a peer encyclopedia destination.
Its diagnostic image-conflict inventory moves to Automation's Rules area while
operational transform rules stay with their existing owner. Tag Details
continues to own stable base, implication, modifier, alias, and conflict
semantics for the selected tag. Diagnostic conflicts remain image-review rules:
they never combine facts or shorten a caption, and concrete matches belong in
Review Center. Deduplication, specificity, suppression, and tag combination are
lossy training-projection policies owned by Automation.

Built-in **Needs organization**, **Sensitivity review**, and **Missing
relationships** views filter the category tree and direct tag chips by stable
ID, retain the current global query, report exact counts, and refresh after
automatic System Knowledge saves. The static **Knowledge health** tab is
removed. Rescans, maintenance summaries, and previewed safe fixes use Tag
Encyclopedia's **Knowledge Actions > Review Safe Fixes…** destination, while
organization and sensitivity decisions remain in their dedicated review views.
Opening the destination uses a stable Knowledge-owned function ID and typed
scope, preserves the originating query and stable selection for an in-page
return, and never runs a job implicitly. Legacy Automation handoffs redirect to
that same destination without constructing Rules & Automation. **Review Safe
Fixes...** first builds a non-mutating report and fingerprints the System
Knowledge store, discovery intake, and shipped review authorities. A changed
authority discards the report and requires another scan. Only a separate
**Apply Checked Fixes** action writes selected records through one backup-first,
read-back-verified System-Knowledge/discovery transaction. All maintenance
navigation and competing Knowledge writes stay locked while its worker is
active, and application shutdown drains the bounded scan or non-cancellable
write before closing. The relocation preserves the registries, analyzers,
findings, stable identities, and review views, and never changes Image
Knowledge, captions, Metadata, TXT, raw evidence, or image files.

The original v0.30.0 candidate passed 38 focused Tag
Encyclopedia/Automation checks, all 490 automated tests, and the complete
103-view supported-1080p matrix with zero reported layout issues. The direct
canvas, then-current Automation maintenance destination, and safe-fix review were inspected
directly. Live user review passed on 2026-07-23, completing `KUX-02` in the
approved v0.30.0 checkpoint.

Free-text relationship chips commit a non-empty value on Enter, their visible
add action, or ordinary focus completion, so accepted aliases do not remain
indistinguishable from unsaved input. Their removal affordance is a labelled
**Remove** button with the exact relationship and value in its tooltip and
accessible name; the former unexplained glyph is not used (`BUG-058`).

The existing **Shared subject** selector is not an acceptable ordinary
relationship. A specific tag instead chooses one stable-ID **Base SDXL Tag**:
`blue shirt` specializes `shirt`, and `blue tail` specializes `tail`. Modifier
values such as `blue` remain separately typed attributes. The base tag's retained
foundation classification or category supplies the allowed modifier policy and
reusable-form preview, so users do not choose a second overlapping abstract
concept. Because the base relationship already entails the base tag, the same
tag is hidden from the ordinary additional-implies list rather than shown twice.
An unset base stays unset, and none of these relationships adds a caption tag or
confirms an Image Knowledge fact.

A category may separately declare one stable **Base SDXL Tag** for its member
family. This is not semantic parentage and does not merge the category with the
tag. For example, **Holding** may reference `holding`; members such as
`holding spoon` then have reviewable family context that they specialize or
imply `holding`. A child category inherits its semantic parent's effective base
by default, but can select its own existing tag or explicitly stop inheritance.
An otherwise-unset member tag automatically uses that effective base for family
and reusable-form context without persisting it as an explicit tag relationship.
Tag Details can promote the current member tag as its category anchor; that
anchor does not inherit itself. Explicit tag bases remain visible overrides, and
inherited relationship cycles resolve to a review state. The anchor tag is
excluded, tag-level exceptions remain visible, and conflicts
become health findings. Deduplication may use this family context to group and
rank candidates, but never merges fuzzy names automatically.

Category content sensitivity follows the same explicit policy: inherit the
semantic parent's effective rating by default, choose one reviewed general,
sensitive, questionable, or explicit minimum, or intentionally remain
unclassified. A tag-specific reviewed rating wins; the effective category
rating is only the fallback for otherwise-unclassified member tags. An
intentionally unclassified tag is an explicit exception and does not inherit a
category rating. Both
effective values name their owning category in text, and reparenting recomputes
them rather than copying resolved values into every descendant.

Category field autosave follows the control's interaction semantics. Deliberate
choices such as a policy or rating save immediately, while a category name is a
complete text value and saves only when editing finishes or focus leaves the
field. A debounce must never commit a partially typed category name.

Concrete category-value pickers stay actionable regardless of the current
policy. Selecting or dropping one Base SDXL Tag automatically selects **Use
selected base tag**, while choosing a color automatically selects **Own color**.
The base relationship prompt is **Select one SDXL Tag**; a person does not have
to preselect a policy merely to open either chooser.

An automatic Category Workspace write owns its exact session until the UI has
processed success or failure. Worker completion alone does not make the workspace
idle. During that gap, reload, discard, navigation, conflicting edits, and window
close remain blocked; ordinary clicks cannot cancel or replace the transaction.

Tag relationship controls must represent their actual authority rather than
sharing one plain-text appearance. Aliases are free-text tokens. More-general,
implied, and conflicting SDXL Tags are stable-ID references selected from bounded
search and displayed as category-aware chips. Attributes are reviewed modifier
values constrained by the selected base tag's effective modifier policy. The
editor separates **How this tag is derived** (Base SDXL Tag and the modifier
values that form the current tag) from the optional **Reusable variations**
policy (which stable modifier dimensions may specialize this exact tag). The
effective Base SDXL Tag is the prominent relationship: render its shared,
category-aware Tag chip and state whether it is an explicit override, inherited
from a named category, the current category Base Tag, unavailable, or invalid.
The optional override remains secondary. A tag's reuse policy inherits from its
base/category by default or uses an explicit reviewed selection or an explicit
no-modifiers policy. Always show one compact **Reusable variations** editor so
an empty policy is distinguishable from a missing or broken control. The editor
shows the effective stable modifier families, their explicit/default/inherited
source, a reset-to-inherited action, and the reusable-form preview only on
request. A reviewed modifier value also exposes the compatible base Tags by
resolving those bases' same canonical policies; editing that reverse-looking
view updates the base policies rather than creating a second relationship. A
composed Tag inherits the effective policy from its Base Tag. A modifier value
that composes the current Tag never silently grants permission to reuse that
modifier dimension, or vice versa.

The reverse compatibility inventory is an on-demand review workspace, never part
of ordinary Tag Details construction. It loads direct canonical policy owners in
background work, labels canonical relationship, inline compatibility,
foundation, migrated, or missing-provenance authority, and excludes inherited/
composed duplicates. Results use one searchable, source-filterable incremental
model with exact shown/total counts; they are not materialized as one chip widget
per Tag. Its evidence column treats exact reviewed canonical/foundation family
authority as substantiated and leaves inline compatibility, migrated,
unreviewed, or differently scoped reverse-batch families under **Needs evidence
review**. This is a storage-evidence audit, not a category or semantic guess.
**Retain as Reviewed** records that the exact displayed family should stay;
**Remove Selected** removes it. Adding, retaining, and removing stay staged
inside this temporary audit window and update the same layered
`allowed_dimension` authority that Tag Details uses. Selecting one policy shows
its stable ID, Category, complete current family set, authority, provenance,
evidence reason, and staged outcome without relying on a tooltip. **Review and
Save** opens a bounded exact preview of every affected stable ID, decision, and
current/resulting family set; only **Apply Exact Batch** crosses the transaction
boundary. A reverse review records the exact family ID, so other families
preserved on the same Base Tag do not become reviewed implicitly. One
stale-guarded transaction saves that relationship layer plus the old-reader
`allowed_modifier_groups` projection, verifies both semantically, and does not
invalidate unrelated galleries or content-rating work. If any staged Base Tag
becomes unavailable, preview and save fail closed instead of silently applying
a subset. **Undo Staged Changes**
restores the pre-dialog selection, while **Undo Last Saved Batch** restores the
exact prior canonical records, inline projection, and provenance when no newer
policy change has made that snapshot stale. A failed write restores both files
and live state, interrupted startup restores the pending transaction, and
application close remains blocked until an active batch finishes.

The Relationships surface uses progressive named groups rather than one flat
form: **Names and aliases**, **How this tag is derived**, **Reusable
variations**, and **Semantic links** for implications and conflicts. **Meaning &
Usage** is a separate reviewed group on Basics with a concise definition and optional
community-usage guidance; it is not buried in relationship controls or conflated
with free-form notes. Proposed definitions retain their source, freshness, and
review status until accepted. The reviewed concise definition is also available
from shared Tag-chip hover, keyboard tooltip, and accessible descriptions; a
generic provenance sentence such as "Community-confirmed reusable vocabulary"
is not a definition. Notes remain a general text area for information that is
not reusable reviewed meaning. Training usefulness and generation
usefulness are separate conditional assessments owned by `TRN-02` and `GEN-07`;
neither is a universal property of the spelling nor an unexplained single score.
The editor rejects unknown, duplicate, self, cyclic, and stale references before
autosave and preserves a real unset reusable-concept state through unrelated
edits. The internal foundation concept remains compatibility/advanced data for
base tags or abstract pattern classes; it is not converted blindly into an SDXL
Tag or exposed as a competing relationship. This correction is tracked as
`BUG-048` under `KUX-02` and `DATA-01`.

The workbench is tag-centered, not tag-only. A real SDXL Tag is the normal
clickable identity for reusable prompt vocabulary and owns or links its category,
base/broader tag, implications, conflicts, ordering, safety, examples, and any
character/outfit record. The shared chip interaction may also render aliases or
modifier values, but it labels their type and never pretends they are independent
SDXL Tags. Character Sources, provenance, category nodes, notes, abstract pattern
classes, and per-image assignments remain typed relationships behind the tag.
Shipped-data evidence prevents blind flattening: 39 of 60 foundation concepts
have one exact tag-name match, while 21 do not; 33 of 100 modifier values have one
exact match, 67 have none, and four are ambiguous. Exact safe bridges may reuse
tag IDs, while absent or ambiguous values retain their typed form for review.

Tag chips use one interaction grammar in every workbench surface. Click selects
or inspects, double-click or Enter opens routine Tag Details, and right-click
opens the same advanced commands available from the visible, keyboard-focusable
Actions control. A category drop means **move category membership** and saves one
atomic Category Workspace transaction after the drop completes. A drop onto a
labelled Base Tag, additional implication, conflict, character, or outfit target means **create a
typed stable-ID link** and does not remove the tag from its category or source.
The highlighted target names that consequence before the drop; invalid targets
reject with an explanation. Dragging a member of a compatible multi-selection
acts on the complete selection with an exact count, never an implicit subset.
Bounded searchable pickers remain the equivalent precise and accessible route.
Routine moves and links report saving, saved, or recoverable error state; Undo
and Redo persist their inverse/forward transactions automatically.

The current `BUG-047`/`BUG-048` candidate supplies this interaction for direct
category membership and tag-to-tag relationships. Category drag/drop preserves
the complete stable-ID selection and source-category working context, then routes
through the same automatic Category Workspace transaction as the visible picker.
The Tag Details popup now
uses free-text alias tokens, one Base SDXL Tag chip/picker, reviewed modifier
values, and category-aware implied/conflicting tag chips; internal foundation
classification remains preserved but is no longer a competing ordinary field.
Relationship graphs reject missing, self, duplicate, overlapping, or cyclic
references before save. The temporary Tag Details popup batches related name,
category, Other Name, and notes corrections until **Save Tag** or guarded close;
Character Knowledge retains its separate validated automatic transaction.
Tag saving uses a stale guard, recovery backup,
read-back comparison, and exact rollback. A failed Category Workspace transaction
reloads the verified live authority rather than retaining a stale manual retry
state (`BUG-056`). A successful Tag Details category save also refreshes the
currently selected category inspector from that live authority, so the source
chip and counts update immediately without changing navigation or restarting
contextual examples (`BUG-057`).

`BUG-049` restores the tag lifecycle actions lost during the category-centered
consolidation. Selected chips now expose exact multi-selection **Remove from
System Knowledge…** and **Always Ignore Tag…** commands through both advanced
menus. Removal previews names and incoming relationship cleanup, then saves one
automatic Category Workspace transaction; its persisted tag IDs prevent shipped
default synchronization from recreating removed records. Always Ignore creates
deduplicated exact user rules in one stale-guarded, backed-up, read-back-verified
write and does not remove the reusable record or change image data immediately.

The main category inspector prioritizes direct SDXL Tag chips, their compact
caption controls, and examples. The occasional name, semantic-parent, color, and
description form is available as **Edit Category Details…** from both category
right-click and the visible, keyboard-focusable **Actions** menu. It is a focused
view of the existing Category Workspace session, not a duplicated category
editor. Valid name, color-policy, own-color, and description changes save
automatically through the scoped category transaction. Semantic-parent changes
retain their consequence preview, then save automatically with persisted Undo.
The focused editor leads with Basics and Appearance. It keeps the effective Base
Tag and source/scope, sensitivity source or unclassified state, and reusable
collection status visible while the exact policy editors and previewed
relationship repair sit behind one named disclosure. A reviewed Category Base
candidate or Review Category Base handoff opens the policy controls directly;
missing Base selection also reveals the control beside its validation feedback.
The disclosure changes presentation only, not autosave or recovery authority.

Every newly visible tag/category evidence set also enters the shared content-
rating coordinator. Persisted unchanged-image ratings are reused after restart
and cheaply freshness-validated; completion repaints the existing cards without
rebuilding the workbench. A real Unknown result remains protected, but a card
must not display a checking explanation unless that bounded validation is
actually pending.

Double-click or Enter on a contextual example opens the universal image-data
editor without navigating away from Knowledge. Closing or saving returns to the
same query, category expansion, tag/chip selection, gallery page, active image,
and scroll context. **Open in Dataset…** remains the separately labelled
navigation action; an editor request must never invoke that handoff implicitly.

Category right-click and the matching visible **Actions** menu also expose
**Delete Category…** as a previewed automatic operation. Nested deletion promotes
direct child categories, direct tags, and reusable patterns to the deleted
category's parent; top-level deletion requires an explicit replacement. It never
deletes tags or image facts, never silently flattens deeper descendants, and keeps
shipped-category removal stable through the existing disabled-default layer.

The global workbench search retains its cross-category discovery role. The
direct-membership inspector provides a separate alias-aware local filter so a
person can narrow hundreds of chips without leaving the selected category. It
searches the complete direct set before bounded rendering, reports matching,
shown, and total counts, and leaves saved state and examples unchanged.

The same inspector exposes a visible **Add Tag…** action even when the selected
category is empty. This is a destination-scoped relationship picker rather than
another tag list: it searches canonical names and aliases across the complete
System Knowledge vocabulary, shows each result's current category path, labels
records already in the destination, and can move one or more exact stable-ID
records here through the existing automatic membership transaction. A no-match
query may continue to **Create New Tag…** with the name and category prefilled,
but exact, alias-equivalent, ambiguous, ignored, or tombstoned identities are
resolved or explained instead of recreated. The action remains visible but
explains why it is unavailable while a conflicting save is active. Neither
moving nor creating reusable vocabulary
asserts anything about an image or rewrites external projections (`BUG-055`).

1. Let `CATUX-01` establish the shared staged-change and synchronized-selection
   boundary without absorbing unrelated Knowledge entities.
2. Extract the reusable search/filter/result/selection/inspector shell and migrate
   SDXL Tags first, because its hidden 1,000-row cap is the clearest scale problem.
3. Migrate people/sets while preserving their core registries and direct
   tag-centered editing.
4. Keep semantic relationships in Tag Details; move operational rule and
   diagnostic-conflict administration to Automation and concrete image findings
   to Review Center.
5. Recast System Knowledge health as saved review views and facets in the same
   category-and-tag canvas, with deterministic maintenance using its own
   Knowledge-owned review-before-apply destination.
6. Remove the superseded relationship/health tabs and other per-tab scaffolding
   only after routing, state preservation, scale, accessibility, and visual
   evidence pass.
