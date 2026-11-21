# Visual tag-ordering workspace

Roadmap owner: `SYSK-02`

## Goal

Replace direct numeric-priority editing as the ordinary workflow with a visual,
relative ordering workspace. A user should understand where a tag will appear,
move it relative to its neighbors, preview the consequences, and save without
inventing or maintaining priority numbers.

The existing deterministic System Knowledge order remains the authority. The
workspace edits that policy; it does not introduce a second ordering schema.

## Recommended interaction

Open **Knowledge > Caption Order** as a dedicated window or full workspace. Show
the effective caption sequence as collapsible lanes:

1. Rating
2. Image style
3. Subject count
4. Character Source and character identity
5. Subject traits
6. Outfit
7. Action
8. Scene
9. Other

Each lane contains category rows, and expanding a category shows its tags in
effective order. Rows display the name, category path, source of the position
(**Inherited**, **Category order**, or **Tag override**), and a small drag handle.
Search, category filters, and **Overrides Only** make a vocabulary of more than
10,000 tags manageable; the interface must use incremental or virtualized rows
instead of creating every widget at once.

Dragging has predictable scope:

- Moving a category reorders the category policy within its lane and affects
  every inheriting tag.
- Moving a tag creates or changes only that tag's reviewed override.
- Dropping a tag on **Use Category Order** removes its override and restores
  inheritance.
- Moving an item into another lane requires confirmation because it changes the
  semantic output group, not merely its position.
- Dropping beside a category with the same Parent, or a Tag in the same category,
  also supports a different output group through that confirmation. Place it
  before or after the target according to the drop indicator, then reveal the
  selected moved row. Cancel leaves the staged order unchanged. A different
  Parent/category remains outside the relative-move scope and receives a short
  visible explanation; ordering never reparents categories or changes membership.
- Multi-selection can move a contiguous or filtered set together, with the
  affected count visible before the drop is accepted.

A fixed **Current caption preview** should use representative selected tags and
update live while rows move. **Undo**, **Redo**, and **Reset to Saved** apply to
the staged session. Nothing is persisted until **Save Order**.

## Internal ranking

Keep numeric ranks as a private serialization and compatibility detail. After a
drop, the service assigns deterministic sparse ranks within the affected lane or
category. When no gap remains, it renumbers that bounded sibling set in one
operation. The user never types or needs to interpret these numbers.

Equal-ranked inherited tags retain the existing alphabetical canonical
tie-breaker. Stable IDs, aliases, subject ownership, provenance, reviewed/default
layering, and category inheritance remain unchanged. A saved move records the
scope and neighboring stable IDs in provenance so later default updates can be
reconciled without relying only on an old integer.

Advanced inspection may show the generated rank in a tooltip or details panel,
but the ordinary tag and category editors should link to **Change Order…** rather
than foregrounding a spin box.

## Save and impact preview

**Save Order** first presents an impact summary:

- category policies and tag overrides that will change;
- approximate affected Image Knowledge records and stale TXT/Metadata
  projections;
- examples of before/after caption order;
- local overrides that could conflict with a future default update;
- consumers that are unaffected.

Saving changes System Knowledge only. The completion dialog then offers only
actions supported by the impact analysis:

- **Update Captions…** — preview and synchronize selected or all affected TXT
  projections using the existing backed-up, stale-guarded batch workflow;
- **Update Metadata…** — separately preview embedded projection changes;
- **Review Organization…** — appear only when the active organization profile
  explicitly uses tag order to choose or arrange a route.

Current folder organization uses explicit levels such as rating, Character
Source, character, outfit, and species. Merely reordering caption tags does not
change those routes, so the app must say **No folder changes** rather than offer
an irrelevant reorganization. If a future organization profile adds a
priority-dependent choice such as “use first matching subject trait,” that
dependency must be explicit and its proposed moves must use the normal preview,
fallback, journal, rollback, and read-back safeguards.

## Scale, safety, and accessibility

- Load collapsed lanes and category summaries first; fetch tag rows on demand.
- Preserve selection, expansion, filters, and scroll position after a move.
- Support keyboard move up/down, move to start/end, inheritance reset, and undo;
  drag-and-drop cannot be the only interaction.
- Announce the item, old position, new position, and scope to assistive tools.
- Do not use color as the only indication of group or inherited/overridden state.
- Warn before moving thousands of inherited tags through a category change.
- Save atomically, validate the resulting total order, read it back, and restore
  the previous Knowledge files on failure.
- Never rewrite confirmed facts, raw evidence, captions, Metadata, or files as a
  side effect of saving the ordering policy.

## Acceptance evidence

- Focused service tests for insertion, sparse-rank exhaustion, bounded
  renumbering, inheritance reset, cross-lane confirmation, undo, deterministic
  reload, default/user layering, and interrupted-save recovery.
- Interaction tests for mouse and keyboard reordering, filtered/multi-selection,
  search, expansion preservation, and inaccessible drop prevention.
- Impact tests proving caption/Metadata projections are offered separately and
  folder reorganization is offered only for a real organization dependency.
- A 10,000-tag responsiveness profile and relevant 1080p light, dark,
  color-blind, long-name, Unicode, and high-override visual states.

## Implementation status

The `SYSK-02` implementation is complete after user review.
It adds the staged core session, stable-neighbor provenance, bounded sparse-rank
regeneration, undo/redo/reset, explicit cross-group confirmation, and a
backup-first two-file save transaction with deterministic read-back and
interrupted-save restoration. The native **Categories > Caption Sequence** view is
embedded as the Categories tab's lazy-loaded default rather than opening a separate
window. It presents collapsed output-group/category lanes, loads tag rows on demand, searches and filters
overrides, supports drag/drop plus keyboard/button equivalents, previews a
representative caption, and hands caption and Metadata updates to the existing
reconciliation workflow as separate choices. Ordinary explicit-level folder
profiles report **No folder changes**. Lane labels explicitly identify output
groups, category rows show only their own names, and the context column shows the
parent category rather than repeating the row's complete path. **Change Order…**
navigates directly to this view; the existing editor remains under **Category
Details** until `CATUX-01` consolidates both. Because an embedded staged session no
longer blocks other application navigation, Save Order also refuses to overwrite
tag/category files changed after the session began.

The first synthetic scale profile used 10,001 tags in one category. The collapsed
workspace created no tag-row widgets; a broad search materialized the bounded
first 1,000 rows in 0.063 seconds. Contiguous or filtered rows in one sibling
scope now move as one stable block, preserve their selection after refresh, undo
through one checkpoint, and report the affected count, old/new positions, and
scope; mixed or cross-scope selections cannot move. Impact analysis now counts
exact indexed consumers through canonical and alias names, carries that path set
into the separate caption/Metadata handoffs, distinguishes zero from unavailable
index evidence, and suppresses irrelevant actions. Validated current
organization profiles use explicit levels and remain unaffected; unknown flags
cannot opt into an unsupported order-dependent route. Keyboard interaction now
has an explicit tab path and Alt+I inheritance reset; controls and tree rows
expose names, descriptions, scope, and text-based inherited/override states, and
staged selection, move, inheritance, undo, redo, and reset results emit
assistive-technology alerts. The full visual matrix includes deterministic
nested long-name, unbroken-name, and multilingual coverage. All 324 application
tests, 13 focused workspace checks, and the 67-view full 1080p visual matrix pass
with no reported layout issues. Automated acceptance evidence and user review
are complete.
