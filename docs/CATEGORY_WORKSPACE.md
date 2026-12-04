# Category Workspace contract

**Roadmap owner:** `CATUX-01`
**Status:** Completed on 2026-07-21 after the approved v0.16.0 implementation checkpoint and verified high-contrast, accessibility, and direct Windows Narrator follow-up.

This feature contract extends the shared [UI and data design contract](UI_AND_DATA_DESIGN.md). The shared contract governs future reuse; this document records only Category Workspace-specific relationships, behavior, and evidence.

## One workspace, two relationships

The Categories page has one shared search, selection, transaction session,
inspector, and recovery boundary. **Category Structure** changes semantic
parentage and direct SDXL Tag membership. **Caption Sequence** changes
output-group position and relative sibling order. Neither view may present one
relationship as the other, and both resolve to the same stable category and tag
IDs. Under the later `KUX-02` evolution, every validated System Knowledge-only
operation commits automatically. High-impact structure and ordering retain their
preview/temporary-workspace decisions, not a persistent manual-save queue.

The page extends `CategoryRegistry`, `TagDatabase`, `PatternRegistry`, and the
existing caption-order session. It must not introduce a page-local schema.
Category reparenting, merges, creation/deletion, tag removal, and caption ordering
retain complete impact preview or temporary arrangement boundaries. Confirming
the preview or closing a changed arrangement starts one recoverable System
Knowledge transaction immediately. A completed valid membership drop, confirmed
picker, or validated routine category-property commit uses the same boundary,
and Undo/Redo saves its inverse/forward change.
Routine properties include name, color policy, own color, description, and the
future typed Default Base SDXL Tag; semantic parent remains structural. Image
Knowledge, captions, Metadata, raw evidence, and images remain unchanged.
Projection and file-organization work belongs to Rules & Automation as a
separate previewed operation.

The shared Category creation form may be opened from a staged workflow such as
startup vocabulary intake. It accepts the Category name and searchable semantic
parent, then stays open until this workspace's automatic transaction either
verifies the stable record or reloads clean live state after failure. A verified
stable ID returns to the originating workflow without closing, resetting, or
saving that workflow's separate decisions. Cancelling either boundary never
reports or implies that the other boundary was saved.

Category Workspace may calculate and disclose how many TXT/Metadata projections
or organization outcomes could be stale, but saving System Knowledge never
writes or queues them. Direct post-save **Update Captions**, **Update Metadata**,
and **Review Organization** choices are replaced by at most one quiet handoff to
Automation. Automation owns scope preview, explicit submission, progress,
cancellation, stale guards, backup/read-back verification, and recovery for any
TXT, embedded Metadata, or file-location mutation.

## Interaction and layout

- Keep shared search, **Move**, **Actions**, **Undo**, and **Redo** in stable locations. Do not restore a manual **Save Changes** gate, separate permanent move-button row, or category-editor row.
- The semantic tree supports category-on-category reparenting and draggable
  category-accented tag chips. Clicking a chip inspects the same tag; dropping it
  on a category automatically saves direct membership for the complete stable-ID
  selection. Holding the drag over a collapsed category for 650 ms expands its
  children; leaving cancels that pending expansion and expansion is never a drop.
- The sequence tree orders selected sibling categories or tags by dragging them before another row. Numeric priorities remain a compatibility detail, not the primary interaction.
- Right-click mirrors selection-sensitive actions. Keyboard access and existing shortcuts remain available without constraining the mouse layout.
- The inspector owns details, direct-membership chips, effective inheritance text, provenance summary, and contextual image examples. Counts and rendering are bounded so a vocabulary above 10,000 tags does not create one widget per tag. Every bound discloses the exact matching and shown counts instead of silently truncating results.
- The Own color hex field retains a compact live swatch. Its accessible name and
  tooltip state the exact hex value and whether that stored color is selected or
  inactive under another policy; color never replaces the adjacent text value.
- Multiple structural selections disclose their category/tag count in the existing status region. Single-record commands are unavailable until one record is selected, and merge is available only when the complete selection contains compatible categories.
- Category destination choices reuse one searchable stable-ID path selector, including an explicit top-level destination where valid. Deep indentation retains a readable name column while tooltips and the inspector preserve the complete path.

## Inheritance

Child categories without an explicit choice inherit caption ordering and select **Parent color, lighter by depth** by default, including older records that predate the policy field. Other supported color policies are **Own color**, **Use parent color**, and **No color**. Effective color resolves dynamically from the nearest ancestor with an own color. The derived lightness adjustment is deterministic, preserves hue, increases by semantic depth, and is bounded; it is presentation rather than stored authority. Reparenting recomputes effective order and color in the staged view. Explicit reviewed ordering and color-policy choices remain child overrides.

## Contextual examples

The inspector uses `EmbeddedGallery`, which is the compact wrapper around the shared `ImageCardGrid`. It therefore retains the normal content-safety policy, image status borders, editor/context-menu behavior, thumbnail work, and responsive reflow. Results come from the active cached library index in background work:

- a selected tag matches its canonical name and aliases;
- a selected category matches tags assigned directly or anywhere below it;
- selected direct-member chips override the category context: one chip uses its
  exact canonical/alias set, multiple chips require every selected tag and say
  so in the gallery header, and clearing the chips restores category examples;
- selection generations reject stale background results;
- no-library, loading, no-match, error, count, bounded **Show More**, and responsive states remain explicit;
- **Open in Dataset** appears only for one exact selected-tag filter currently
  supported by Dataset; category and multi-tag contexts hide it.

Matches are contextual evidence only. They do not confirm a tag, category, character, or source relationship on an image.

## Save, merge, and recovery

A single transaction session owns categories, disabled shipped-category IDs, tags,
removed-tag tombstones, reusable patterns, and ordering changes. Merge preview
counts child references, tags, and patterns before confirmation. Tag removal is
also high-impact work: its preview freezes the exact stable-ID selection, names
representative tags, and counts incoming base, implication, and conflict links.
For an unused identity, confirmation detaches those links and records tombstones
without changing images or Rules & Automation. When confirmed Image Knowledge
still uses the identity, the blocked state offers one explicit remove-everywhere
preview. Only that deliberate path may remove the selected facts from every
affected authoritative sidecar, and System Knowledge removal follows only after
the complete journaled, stale-checked, verified image batch succeeds. Raw
evidence, TXT, Metadata, source images, file locations, unrelated facts, and
Rules & Automation remain unchanged. Structural health findings retain typed issue and
affected-record identities so review can reveal the implicated category or SDXL
Tag without changing data. Automatic save rejects duplicate siblings, cycles, missing
parents, and dangling category references; guards against files changed since
the session opened; backs up every affected Knowledge file; writes atomically;
reloads and compares the complete forward-compatible records and tombstones; and
restores the prior files after any failure. The workspace then reloads that
verified live state so a stale transaction cannot loop. Unknown category and pattern fields
survive edits. Schema-v7 Knowledge Packs carry category overrides, color
policies, disabled-default decisions, and complete removed-vocabulary lifecycle
transitions. Import changes only the removal-owned Base Tag fields and rebuilds
the recovery archive around unrelated destination-local Category data.

When the native System Knowledge store is bound to rule-conversion admission,
Category Workspace holds that same exclusion from before stale validation and
backup through every participant write, rollback, read-back and saved-state
publication. Detached reloads retain the binding; direct interrupted recovery
and the workspace's own recovery entry refuse an unresolved rule-conversion
receipt before restoring any Knowledge file. This does not enable cross-store
rule conversion or change the Image Knowledge/training-caption boundary.

## Forward Learning Library links

The workspace exposes the stable topic ID `system-knowledge.category-workspace`. `LRN-01` may later resolve that ID and narrower concept IDs to installed offline topics. CATUX-01 does not add a duplicate Help panel or treat instructional links as System Knowledge authority.

## Cross-task handoff

- The first `KUX-02`/`BUG-046` slice removes tag rows from the semantic navigator,
  retains stable tag context through its owning category and inspector, replaces
  whole-state undo copies with record-scoped copy-on-write history, and limits
  Caption Sequence expansion to explicit 100-row continued-fetch increments.
  Focused 10,050- and 20,000-tag tests enforce the 200 ms staging/expansion/fetch
  ceiling. User review accepted this bounded `v0.19.5` slice, including the
  restored text-backed Own color preview. `KUX-02` still owns extracting the
  reusable custom result model and replacing the permanent Sequence view with
  inline caption placement plus an explicit temporary whole-sequence
  arrangement mode.
- The `KUX-02` Tags-scope slice hands every stable ID in a previewed multi-tag
  **Change Category…** selection to one `change_tag_categories()` checkpoint.
  This workspace remains the sole undo/save/recovery boundary; the Tags scope
  does not loop through immediate per-record saves or write image projections.
- The next `KUX-02` slice embeds this workspace in the category-centered
  **Categories and Tags** surface. One search reveals tags through their owning
  category. Direct-membership chips provide exact Ctrl/Shift selection and
  right-click, double-click, keyboard, and visible-button actions. Tag Details
  opens as a focused popup only when the staged category session is clean;
  category batch changes continue in this session as one stable-ID checkpoint.
- Caption sequence uses the same session but is no longer a permanent sibling
  tab. **Arrange Caption Order…** temporarily presents the ordering tree and move
  controls, then returns them to the category canvas without creating a second
  save, undo, or recovery authority.
- `KUX-02` also owns any future category-scoped Dataset handoff after Dataset can represent an exact category-plus-descendants filter. The current workspace deliberately exposes that handoff only for exact tags.
- `PERF-03` owns moving contextual evidence queries from page-local background scans with stale-generation rejection to shared cancellable, deduplicated, cached gallery jobs.
- `LRN-01` owns resolving the stable topic ID into installed offline wiki content. Character/source identity mapping remains with `BUG-022`, `KM-03`, and `KM-04`, not category membership.

## KUX-02 automatic-assignment evolution

The completed `CATUX-01` evidence below records the staged save boundary that
shipped in v0.16.0. The unified `KUX-02` workbench deliberately evolves routine
tag membership without rewriting that historical checkpoint. Completing a valid
chip drop or confirming **Change Category…** saves the complete stable-ID
selection automatically as one Category Workspace transaction. The same stale
guards, backups, multi-file atomic write, read-back comparison, and exact rollback
remain mandatory. Saving, saved, retryable failure, and restored-prior-state
outcomes appear inline. Undo and Redo persist complete inverse/forward
transactions automatically; they do not create a hidden dirty session.

Verified routine membership writes run outside the UI thread while conflicting
window interaction is temporarily disabled and the inline **Saving** state remains
visible. Completion restores focus and refreshes only the semantic tree, affected
direct chips/counts/examples, and the shared in-memory tag records. It emits a
typed membership notification rather than the broad Knowledge change path, so
content-safety caches, existing image cards, Review Center, and the hidden legacy
tag result model are not rebuilt. Automatically saved high-impact structure or
ordering retains the broader application notification because its relationship
scope can be wider.

Routine category-property writes use the same background stale guard, recovery
manifest, read-back, rollback, and saved Undo/Redo contract, but write only the
category user layer after proving no tag, removal, or reusable-pattern mutation is
mixed in. Unchanged tag and pattern files retain their bytes and timestamps, and
copy-on-write history keeps this path bounded at 20,000 tags. Completion preserves
the current global query, source category, expansion state, and tree scroll
position rather than redirecting to the destination or first row.

This automatic boundary includes tag membership, validated category properties,
other validated record-local links, and each confirmed structural action owned by
`KUX-02`. Category merges, semantic reparenting, tag/category removal, and
creation retain explicit impact previews; whole-sequence ordering remains a
temporary arrangement transaction that saves on close. None accumulates behind
a persistent manual save. Projections and external files remain explicit
Automation jobs. Image Knowledge, captions, Metadata, raw evidence, and image
files remain outside this transaction.

`BUG-056` closes the stale mixed-model gap. Automatic save failure keeps or
restores the prior verified Knowledge files, reloads those live records into a
clean transaction session, and explains that the action was not applied. It does
not retain a poisoned in-memory change or invite repeated manual save attempts.

**Delete Category…** is a high-impact previewed lifecycle action available from the
selected category's right-click menu and the matching visible **Actions** menu.
Its preview names the category and exact direct child-category, SDXL Tag, and
reusable-pattern counts. For a nested category, every direct member is promoted
to its semantic parent; descendants remain attached to their promoted direct
children. Top-level deletion requires an explicit valid replacement category,
and **Uncategorized** cannot be deleted. The action rejects sibling-name
collisions and stale or cyclic destinations before mutation, records a disabled-
default tombstone for shipped categories, then saves automatically with the same
persisted Undo/Redo/recovery boundary as merge and semantic reparenting.

The current `BUG-047` candidate exercises the actual custom-MIME Qt drag path,
including complete multi-selection, stale-member rejection, empty targets,
valid category targets, retained source-category context, and current-category
no-ops. Valid moves save through the existing multi-file Category Workspace
recovery transaction and retain persisted Undo/Redo history. Live pointer review
remains pending before the bug entry and bounded checkpoint can close.

The `KUX-02` canvas keeps routine organization visible and occasional structural
properties focused. Category name, semantic parent, color policy, own color, and
description no longer consume the persistent inspector; **Edit Category
Details…** opens the one existing form from both the tree's right-click menu and
the keyboard-focusable **Actions** menu. Valid name, color-policy, own-color, and
description commits save automatically with inline saving/saved/error state;
closing the form flushes a valid pending edit. Semantic-parent changes remain a
separately confirmed high-impact decision, then save automatically as their own
complete transaction.

The focused editor presents that authority by user goal rather than as one flat
list of stored fields. **Basics** owns the name, clearly labelled **Parent
category**, and description. **Reusable values** explains that designation
collects reviewed Tags from the category and all descendants but does not itself
grant compatibility to any Base Tag. **Base meaning**, **Content sensitivity**,
and **Appearance** each keep their policy, dependent value, and effective result
together; dependent controls appear only for the selected policy. A protected
system role is presented as a read-only status and system location, not as an
unexplained disabled input. Destructive or uncommon member-inheritance repair is
progressively disclosed under **Advanced maintenance** and retains its existing
preview and automatic-save recovery boundary. The dialog uses one vertical
scroll boundary at supported 1080p so every section and the close action remain
reachable without horizontal scrolling.

The global workspace search discovers categories and tags across the hierarchy;
it is not the only way to narrow a category's direct chips. A separate
alias-aware **Filter direct SDXL Tags in _category_…** field searches the complete
direct membership before the 200-chip presentation bound. It discloses exact
matching, shown, and total counts, clears when category context changes, and does
not change the selected category, saved authority, or contextual examples.

The same category inspector exposes a visible **Add Tag…** action with the
selected category as its explicit destination. Its bounded stable-ID picker
searches canonical names and aliases across all System Knowledge tags, shows
current category paths, and moves the complete selected existing-tag set through
the same automatic membership transaction. Already-present records are labelled
and unavailable for duplicate addition. If no exact or alias-equivalent record
exists, **Create New Tag…** carries the query and destination into the established
explicit-create editor; ignored, tombstoned, or ambiguous identities stop for
explanation rather than being recreated. A conflicting automatic save disables
this separate write authority with a visible reason
and preserves the intended destination/query for retry (`BUG-055`).

Advanced tag lifecycle commands follow the same exact-selection grammar as tag
moves. **Remove from System Knowledge…** is available from chip right-click and
the matching Actions menu and saves after its impact confirmation. It remains a
System Knowledge-only action for unused tags. If confirmed images still use the
selection, the explicit **Remove from All Images…** branch previews and verifies
that separate Image Knowledge correction before continuing; no background image
removal occurs, and any incomplete outcome keeps the reusable records.
**Always Ignore Tag…** uses the same selection but hands one verified write to
the user Rules & Automation layer; it keeps the reusable tag record and is
disabled while a System Knowledge save is active. The confirmation distinguishes
future managed-scan suppression from immediate image changes and states that raw
evidence remains preserved.

Future `KM-03` relationship expansion adds an optional bounded **Default Base
SDXL Tag** picker to those focused details. It is a typed category-to-tag family
relationship, not the semantic parent and not a category/tag merge. The preview
must disclose direct versus explicitly requested descendant scope, affected
members, existing tag-level exceptions, and conflicts before the automatic
category transaction saves it.

## CATUX-01 completion evidence

- Focused Category Workspace and caption-order transaction set: 26 passed.
- Full application suite: 336 passed.
- Full 1080p visual matrix: 69 views, zero reported layout issues, including the ordinary and synthetic 30-level nested-category inspectors and dark, color-blind, and dedicated black/white/yellow high-contrast states.
- Synthetic 10,050-tag state materializes at most 200 direct-membership chips and 1,000 filtered tree tag rows.
- Covered: default nested order/color inheritance including mixed policies, dynamic depth variants, staged undo/redo/save, stable cross-view selection including selected-record reservation inside the 1,000-row bound, honest bounded-result counts, compatible multi-selection gating, searchable/top-level move destinations, typed health navigation, a readable 30-level Unicode hierarchy, cycle and duplicate rejection including cross-branch merge collisions, merge reference reassignment, default tombstones, nested and top-level unknown-field retention across every saved Knowledge file, Knowledge Pack round trip, shared gallery canonical/alias/category filtering and stale-result rejection, chip drag and keyboard activation, compact menus, and the prior standalone caption-sequence contract.
- A simulated third-file write failure restores categories, tags, and patterns byte-for-byte and marks the recovery manifest restored.
- User review accepted the checkpoint on 2026-07-21.
- The accessibility follow-up gives the structural tree and persistent controls explicit names/descriptions, supplies accessible text for direct-member tag rows, emits alert events for staged structural actions and recovery commands, and keeps shared transparent/disabled button labels readable against a high-contrast system palette. Its 25 focused Category Workspace/Caption Sequence checks pass.
- Direct Windows Narrator review passed on 2026-07-21, including the control and row names, focus path, and staged edit, undo, and redo announcements. No CATUX-01 acceptance gate remains open.
- The 2026-08-05 `BUG-103` bounded-performance correction removes 200 redundant
  empty inner-frame stylesheet resets from a 200-chip category appearance
  refresh. Both established 10,050- and 20,000-Tag staging cases remain below
  the 200 ms ceiling in the complete accumulated run; 71 focused tests and all
  1,239 application tests pass without changing appearance, accessibility,
  automatic-save recovery, membership bounds, or gallery behavior.
