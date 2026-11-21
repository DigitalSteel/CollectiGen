# Category management and default review

**Status:** `CATUX-01` working-tree consolidation candidate plus continuing
`KM-03`/`KM-04` investigation. On 2026-07-19 the user approved a deterministic
reviewed cleanup of shipped defaults; no user library was read or changed by
that audit, and ambiguous candidates remain unapplied. The current interaction,
inheritance, gallery, and transaction boundary is specified in the
[Category Workspace contract](CATEGORY_WORKSPACE.md).

**Roadmap ownership:** The ongoing `UX-01` contract owns the Knowledge management
experience, [`KM-03`](ROADMAP.md#p2--unified-intelligence-creation-and-training)
owns evidence-backed category discovery, and `KM-04` owns layered defaults,
overrides, restoration, and Knowledge Pack behavior. `SYSK-01` remains the
authority for category-owned output ordering. This note refines those existing
scopes rather than creating a separate backlog.

## Current problem

Before the current slice, the Categories view flattened the hierarchy into a
long path list and showed only its source beside each path. It had no direct
hierarchy navigation or descendant counts. The editor also asked users to check
a separate reviewed box after they had already changed output ordering. Broader
health filtering, structural impact previews, and evidence review remain open.

The completed `KUX-01` audit is a required starting point, not work to repeat. It
conservatively added 69 reviewed mappings and left 5,033 shipped tags unresolved
because broad community groupings were not sufficient fine-category authority.
Current database observations may produce suggestions, but frequency, proximity,
or a source category alone must not silently become a shipped semantic default.

## Current bounded implementation

- Knowledge now renders the existing stable parent IDs as a searchable,
  expandable category tree. Every node shows direct and descendant SDXL Tag
  counts; filtering retains the matching branch's ancestors, and the flat
  category paths remain in searchable selectors and tooltips. Protected
  system-role branches stay visually distinct without detaching editable
  descendants: a category such as Size or Print remains visibly nested beneath
  its actual Reusable Modifiers or Patterns parent, and only the locked rows are
  labelled **Protected**.
- Categories may store one optional validated `#RRGGBB` color through a picker,
  editable code, visible swatch, and clear action. The value is portable reusable
  metadata for future tag-chip work; this slice does not yet color tag text, and future use
  must retain textual/accessible category cues rather than relying on color.
- Tag and category output ordering becomes reviewed automatically only after the
  user deliberately changes the relevant group, priority, or inheritance
  control. Merely opening and saving an untouched record does not create false
  review evidence, and the redundant confirmation checkboxes are removed.
- Reusable concepts expose their allowed wildcard modifiers directly in tag
  Relationships. A central modifier-group priority orders the optional form—for
  example `[{color}] [{material}] shirt`—while reviewed value lists constrain
  recognition. This is compositional System Knowledge, not a second rule engine
  and not permission to invent unobserved per-image facts.
- `tools/audit_default_knowledge.py` scans all 10,865 shipped community tags in
  report-only mode by default. The approved run enriched 31 deterministic
  records: it corrected 15 unresolved category assignments, attached reviewed
  concepts/properties, and added obvious generic parent/implication relations.
  `light`, `backlighting`, and `sidelighting` now resolve to Lighting; all 16
  shipped bangs variants resolve to Appearance → Hair and point to the new
  reviewed generic `bangs` foundation record. A repeat run reports zero further
  deterministic changes.
- The same audit retains 423 unresolved lexical-family category candidates for
  review. It also reports possible missing generic names, but it does not add
  them automatically. Broad identity/category families, co-occurrence, and
  popularity never cross the reviewed-default gate.
- Startup **New SDXL Tag names found** review can create a genuinely missing
  Category without abandoning the current intake. The compact name/parent form
  reuses `CategoryWorkspaceSession` and its automatic backup, stale guard,
  semantic read-back, rollback, and clean-reload-on-failure transaction. Only a
  verified stable Category ID returns to the unchanged filtered selection and
  becomes the staged Category for those rows; **Save Decisions** remains a
  separate explicit Tag-intake boundary.

## Recommended management experience

`CATUX-01` now implements the first consolidated version of this experience in
the working tree: one staged Category Workspace replaces the old Category
Details/Caption Sequence split, direct membership uses the shared tag chips,
relative order uses neighbor drag/drop, contextual examples use the shared
gallery, and new children inherit caption order plus a dynamic lighter-by-depth
parent color by default. The full visual/accessibility/recovery gates and user
review remain open, so this section continues to describe the acceptance target
rather than declaring the roadmap item complete.

- Use a searchable, expandable category tree with breadcrumbs and useful
  expand/collapse controls. Preserve a flat filtered-results mode when it helps
  compare distant branches.
- Show direct and descendant tag counts, unresolved candidate counts, source or
  override state, description coverage, effective output group, and health state
  without forcing every detail into the first view.
- Filter by name/path, source/default/user override, output group, empty or
  overloaded categories, unresolved suggestions, duplicate/near-duplicate
  branches, and ordering-review state.
- Separate **Meaning and organization** from advanced **Caption order** controls.
  Explain inherited values and why changing them affects exported tag order.
- Let a selected category inspect its tags and review candidates, with direct
  handoff to the existing SDXL Tag editor rather than a second tag-editing model.
- Provide safe previewed operations for create, rename, move/reparent, merge, and
  retirement where supported. Preview affected tags, descendants, aliases,
  ordering, rules, defaults, overrides, and Knowledge Pack references before any
  write; preserve stable IDs whenever semantics have not changed.

## Default-category investigation

Run the deterministic audit over the current shipped defaults in report-only
mode first. Apply only the exact, reviewed subset after explicit approval; local
library evidence remains a separate opt-in analysis and is never mutated by the
shipped-default audit. Report:

- empty, extremely broad, and heavily imbalanced categories;
- duplicate or near-duplicate siblings and inconsistent naming/path depth;
- missing descriptions and unclear semantic boundaries;
- parent/child output-group or priority inconsistencies;
- reviewed tags whose present category conflicts with stronger reviewed aliases,
  relationships, or established patterns;
- unresolved tag clusters that have enough reviewed evidence to suggest a new or
  refined category, separated from clusters supported only by co-occurrence or
  external/community grouping;
- categories and mappings that appear obsolete, while retaining provenance and
  local corrections for explicit review.

Each suggestion should cite the facts used, confidence, affected tags and image
usage where available, collisions, and the before/after hierarchy. Suggestions
remain reviewable candidates. Only explicitly reviewed deterministic mappings may
enter shipped defaults or safe automation.

### Real-world usage evidence

The audit should not reason only from the shipped taxonomy. Use several clearly
separated evidence streams:

- an explicit, local-only analysis of tag frequency, category usage,
  co-occurrence, searches, reviewed corrections, overrides, and unresolved tags
  in representative real libraries;
- representative public vocabularies or datasets and enabled source adapters
  where their licenses, provenance, versions, and category meanings are suitable;
- current usability research into how people browse, filter, reorganize, and
  recover mistakes in large real-world tag or taxonomy managers;
- direct user review of proposed navigation and category changes using common,
  rare, ambiguous, multilingual, character, style, and content-sensitive tags.

Compare multiple datasets or clearly label single-library bias. Popularity and
co-occurrence may prioritize review and reveal missing groupings, but neither is
semantic authority: correlated tags can describe different concepts, dataset
habits can be biased, and external category systems may organize for purposes
that do not match CollectiGen. Show counts, representative sanitized examples,
source/version, uncertainty, and contrary evidence with each suggestion.

Keep offline/privacy boundaries explicit. Local usage analysis runs only when the
user requests it, remains on-device, does not introduce telemetry, and does not
copy private image evidence into shipped defaults or support artifacts. Remote
research or source refresh is optional and follows the existing source/provenance
contracts.

## Layering and compatibility

Default cleanup must follow `KM-04`: shipped suggestions sit beneath field-level
user overrides, restoring clears an override rather than copying stale defaults,
and disabled-default decisions remain deliberate tombstones. Renames, moves, and
merges must preserve or explicitly map stable IDs so tags, ordering, rules,
Knowledge Packs, and older user data do not become orphaned. Ambiguous mappings
stay unchanged and visible.

When a later shipped Tag still names a disabled default Category, default
synchronization preserves the tombstone and routes that Tag to the nearest active
ancestor in the shipped/user Category hierarchy, or to Uncategorized when no
active ancestor exists. It never recreates the deleted Category, and an explicit
per-Tag Category override remains authoritative. The Category Workspace compares
structural health at open and save time: unchanged historical issues remain
visible but do not block an unrelated edit, while any issue introduced or changed
by the current transaction still blocks the atomic save.

### Private development curation

An ordinary Knowledge edit should continue to write the user/working layer first,
even in the private checkout. Directly rewriting shipped defaults from the normal
editor would bypass portability, privacy, reference, provenance, backup, and diff
review gates. However, private development builds should make the next step clear:

- label a changed shipped category as a **Local override — default candidate**
  rather than the unexplained source **user**;
- show whether its portable value differs from the current shipped default and
  whether it is already queued, excluded, or promoted;
- provide a private-maintainer-only route to the existing reviewed Knowledge
  promotion workflow, with candidate selection, sanitized exact diff, validation,
  backup, and explicit apply;
- after promotion, distinguish a local record that exactly matches the promoted
  default from a remaining local override and offer safe reconciliation without
  discarding unrelated user knowledge;
- keep every promotion/developer control absent from public source and packaged
  end-user builds, which must continue to describe the same edit as **My override**.

The shared comparison surface uses choice language rather than provenance it
cannot prove. It calls rows **preserved differences**, places **Keep Current
Value** beside **Use Shipped Value**, classifies current-only, current-blank,
different, and hidden-local states, and keeps exact structured data behind an
on-demand technical disclosure. Search plus record-type and difference-type
filters support both narrow and broad review. **Close - Keep Current** is
the primary safe action; using shipped values remains a stale-guarded,
backup-first, read-back-verified operation for selected fields or complete
records.

In a private maintainer checkout, selecting ordinary differing fields also
offers **Review Selected for Future Defaults…**. Its candidate starts with the
current shipped record and overlays only the selected local fields before the
existing portability cleanup and complete-reference validation. This prevents a
broad local record from silently promoting unrelated edits. Removed-default and
other lifecycle changes stay in the complete private promotion review, where
their broader consequence can be validated explicitly. After a selected
promotion, default synchronization reconciles fields that now match while
preserving every unrelated local difference.

The 2026-08-10 live review supersedes that combined presentation while retaining
its authority and recovery guarantees. Default reconciliation now has two
separate tasks. **Restore shipped values** shows recent, explicitly tracked, or
otherwise meaningful reset candidates and uses plain **Reset setting** and
**Reset entire record** actions with exact consequences. Current-only records
with no shipped counterpart are not ordinary reset-to-blank choices. Older or
unclassified **preserved differences** remain available through a counted
advanced audit because their provenance cannot be proved; opening that audit
never implies that thousands of historical rows need decisions.

A private maintainer checkout separately offers **Propose local changes as
future defaults**. That workflow shows eligible selected local fields and their
release-candidate state without sharing the reset action row. It retains the
selected-field overlay, portability cleanup, complete-reference validation,
backup, and read-back transaction above. Search, bounded rendering, stable
selection, technical disclosure, public/private separation, rollback, and
restart recovery remain shared requirements rather than reasons to recombine the
two tasks.

The v0.79.3 implementation makes that split concrete. **Restore Shipped
Values…** defaults to differences whose shipped side has a real value; hidden
shipped records remain valid restore candidates. Current-only fields move behind
the counted **advanced audit**, display **No shipped value**, and cannot enable
an ordinary selected-setting reset. Selecting **Reset Entire Selected Records**
still means the complete record: the detail pane and final confirmation disclose
the additional field count and explicitly name any current-only values it will
remove. The separate private Knowledge Action opens the complete eligible
future-default candidate review directly; the public build continues to omit it.

Promotion writes approved portable records into `data/defaults/`; it does not
stage or create a Git commit. Version-control actions remain a separate explicitly
approved release step.

## Investigation acceptance criteria

1. Produce a reproducible baseline of category counts, hierarchy depth, tag
   distribution, descriptions, sources/overrides, ordering inheritance, health,
   and unresolved coverage using current data.
2. Prototype tree navigation, search/filters, tag/candidate inspection, and
   progressive disclosure of advanced ordering at supported 1080p.
3. Specify preview and recovery behavior for every supported structural edit,
   including collisions, descendants, defaults, and user overrides.
4. Generate a ranked, evidence-cited suggestion report combining reviewed
   knowledge with clearly separated local and public real-world usage evidence.
   Manually review a representative sample including common, rare, ambiguous,
   multilingual, character, style, and content-sensitive tags; measure false
   positives and dataset bias rather than optimizing only for coverage.
5. Approve terminology, default changes, and any migration separately before
   implementation. Verify focused behavior, full relevant tests, visual states,
   Knowledge Pack round trips, and deterministic default integrity.
6. In the private maintainer checkout, verify local-override/default-candidate
   status, exact promotion diff and validation, post-promotion reconciliation,
   public-export exclusion of developer controls, and separation from Git staging
   or commit actions.
