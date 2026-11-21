# Tag Encyclopedia workflow refinement — 2026-09-17

Owners: ongoing `UX-01`, extending completed `KUX-02`; current `UI-06`
Training/Generation integration remains with its existing owners.

## Scope and product fit

Make reusable vocabulary easier to find, understand, and deliberately reuse
alongside the new Training and Generate sections. Reuse the category canvas,
Tag Details, shared chips, saved views and history. Preserve System Knowledge,
confirmed image facts, selective training captions and literal generation
prompts as separate authorities; no new runtime or model-readiness claims.

Coordinated with Training, Generation, Ingest/Dataset, Settings and Rules tasks.
They report no Encyclopedia interface changes. Generation subsequently released
the exact roadmap/changelog/bug additions to this task for serial integration.
Dashboard and Review were also notified. Other tasks' dirty source remains
outside this scope; the index slot follows their explicit release.

## Change-to-check map

- Own `qt_app/knowledge_page.py`, `qt_app/category_workspace.py`, focused
  additions to `tests/test_knowledge_workbench.py`, this ledger and the affected
  `docs/KNOWLEDGE_WORKBENCH.md` contract section, plus exact BUG-287, KUX-02 and
  Unreleased additions in the shared backlog, roadmap and changelog.
- Direct consumers: encyclopedia category canvas, selected Tag actions,
  search/review/history, standalone Category Workspace and Tag Details help.
- Check exact selected-name copying without data mutation, cleared selection,
  current menu state and navigation persistence through focused workbench and
  Category Workspace tests. Preview the test planner before execution.
- Inspect synthetic 1080p light/dark populated, selection/action and filtered
  empty states. Use isolated profiles; no live library, Local Only, models,
  downloads, training, generation or external writes.
- No existing evidence is claimed for changed behavior. Broaden only for a
  demonstrated shared consumer failure, new persistence boundary or shell
  change; no shell registration or core schema changes are planned.

## Design and consistency review

The existing category canvas is the mature reference. Keep its contextual
Actions menu and stable-ID selection; copy only explicitly selected names using
the existing newline-separated convention. Keep reusable training/generation
guidance in the page help and a concise visible purpose line. Correct legacy
blanket autosave claims: Category edits save automatically, Tag Details uses
Save Tag, and Character Knowledge retains its own automatic save boundary.

## Verification and remaining acceptance

Implemented exact preferred-name/alias Enter navigation through existing Tag
Details, with the matching category/chip selected on return; one selected-name
copy operation in both canvas and chip menus; accurate save/workflow guidance;
`BUG-287` empty filtered inspector, example and review-action cleanup; and
visible selectable post-save refresh errors beside the existing retry action.
Ordinary typing does not open dialogs, and an ambiguous/partial/out-of-review
match remains a browsing decision. Copying preserves selection and does not
change knowledge, prompts or recovery handoffs.

Planner preview: `.tmp/tag-encyclopedia-plan.json` selected 172 modules across
knowledge and shell, with no unknown paths or full-checkpoint requirement.
That mapping exceeds this internal page change: no shared shell, storage,
relationships, model execution or core schema changed. Used the focused
verification ladder instead of certifying the coarse plan.

- `tests/test_category_workspace.py`: **96 passed**. Subsequent changes were
  limited to filtered empty state and label layout; the affected search/filter/
  navigation cases were rerun below, retaining unaffected transaction evidence.
- Workbench search, copy, actual exact-search dialog open/cancel, existing
  history/saved-view, review continuity, related search, matching-image handoff,
  save failure and recovery selection: **19 passed**, followed by **30 passed**
  across both modules after final behavior adjustments. The latter combines
  those 19 with 11 affected Category Workspace cases.
- The empty-history regression was extended to both sensitivity and missing
  relationships: **2 passed**, including no stale category-base action or
  retained-category summary. Counts above overlap; they are not additive.
- Eight synthetic populated, multi-selection, empty and recovery captures in
  dark/light themes: **zero layout issues**, directly inspected. Final report:
  `.tmp/ui-review/tag-encyclopedia-20260917-05/report.json`; selected action-menu
  captures are alongside it. The runner `.tmp/tag_encyclopedia_visual.py` uses
  the existing isolated workbench fixture and `qt_visual_test.capture`, at
  1660×930 for the page region inside supported 1080p. Report retains app version,
  revision, source and runner fingerprints. Early unqualified font captures and
  superseded empty-layout iterations remain separate directories.
- Documentation audit passed with no broken links; the existing duplicate
  paragraph report is not a new Encyclopedia contract. Bug status audit passed.
  Self-review and a bounded read-only reviewer found the stale review action,
  which is corrected and covered. No navigation-map update is required for
  these internal helpers.

The broad combined Knowledge/Category process aborted in existing modifier-slot
Qt construction with a Windows access violation. Its two earlier assertions
were a stale already-loaded Dataset handoff expectation and the changed save
status: both corrected and verified in focused batches. The current shell
explicitly dispatches directly when Dataset is already loaded; the test retains
exact edit and navigation assertions. No shell source was changed. The abort is
retained as a combined-process limitation under existing `BUG-282`, not claimed
as resolved or causally attributed to this change. No full-suite pass is claimed.

## Best steps for testing

One normal-app comprehension pass remains, after this complete source workflow:

1. In Tag Encyclopedia, search an exact Tag or alias and press Enter. Tag Details
   opens directly; close it and confirm the query, category and Tag stay selected.
2. Select several Tags, use **Actions > Copy Selected Tag Names**, and paste into
   a scratch text field. Only the chosen names should appear, one per line.
3. In **Review > Missing relationships**, enter a search with no matches. Old
   details/examples and category actions should disappear. Clear the search or
   use History to return; the prior valid scope should remain usable.

No user-library inspection, model access, training/generation, downloads or
publication occurred. Broader KUX/UI-06 human acceptance and release qualification
remain separate. Other tasks' dirty work is excluded from this checkpoint.
