# UI consistency audit — 2026-09-16

Owner: ongoing `UX-01`, with `UI-06`, `MOD-01`, `GEN-08`, `REV-02`, and
existing feature owners retaining their implementation and acceptance criteria.
This is an audit and correction ledger, not a second backlog.

## Product fit and scope

Make the route from collecting and reviewing images to choosing models,
preparing training data, and generating or resizing images easier to follow.
Reuse the existing ribbon, status footer, empty-state panel, registry, plans,
review queue, and recovery services. Preserve source evidence, explicit
decisions, selected scope, cancellation, and separate execution permission.

The user requested a broad UI audit and correction pass, using Ingest and
Dataset as reference patterns: start near the upper-left, complete the scoped
operation near the lower-right, show the next useful decision, keep supporting
commands in their established home, and use short, natural language.
Read the current design contract rather than treating the reference pages as
perfect or moving every field-local control into a footer.

Only repository source, tests, shipped/synthetic fixtures, and isolated UI
captures were inspected. No normal profile, user library, Local Only content,
model inventory, provider request, training run, or generation run was used.
No download, distribution, or publication is part of this authority. The user's
subsequent commit request authorizes one local audit milestone commit.

Training Collections and the saved-recommendation editor remain owned by the
concurrent task **Identify and coordinate next tasks**. Its reviewed evidence is
linked from [the collection ledger](WORKFLOW_CLARITY_VERIFICATION.md#training-collection-action-placement--2026-09-16).
Those edits were preserved rather than repeated.

## Coverage and disposition

| Surface | Inspection and outcome |
| --- | --- |
| Dashboard | Main-page capture, shared status/action pattern and source reviewed. Shortened Guided Tag Review guidance; retained library status as the leading decision. |
| Ingest | Reference source and empty-state main capture reviewed; preparation and completed-selection routing retained. No changes in this pass. |
| Dataset | Reference source and main capture reviewed; Training/Generate ribbon handoffs and exact-selection scope retained. No changes in this pass. |
| Review Center | Queue filtering, confidence rendering and empty state audited. Corrected misleading filtered-empty guidance and fabricated reviewed confidence; focused synthetic states verify both. |
| Tag Encyclopedia and image editor | Source review of category/detail and staged image-edit authority plus main-page capture. Existing specialized editors and visible action routes retained; no new data-edit workflow introduced. |
| Rules & Automation | Main-page layout and source review cover rule ownership, selection actions and policy routing. Add/Suggest start the merge/ignore section; Edit/Delete and suggestions stay beside that list, above the separate conflict-rule section. |
| Setup and onboarding | Main page, guided entry, folder/settings source and contextual capture reviewed. Simplified checklist and resize guidance and benchmark count wording. Optional component installation remains a separate reviewed action. |
| Models | Folder registration, notes, selector/provider/planning/storage routes reviewed. Folder registration follows its preview at lower-right; notes Save follows its fields; preview file list and introductory wording are readable without JSON terminology. |
| Generation | Request, resources, Review, expert fields and plan readiness reviewed. Fixed silent loss of a resource with the same file hash in another role; added explicit selected-resource removal and preparation invalidation. |
| Resolution and upscaler setup | Inspect/resize/settings routes reviewed. Create Resized Versions is the lower-right primary action. Both save entries name the actual shared settings scope. Advanced generative resizing remains honestly unavailable. |
| Training Collections and goal/configuration | Coordinated with the existing owner. Reused its collection creation, membership, recommendation, busy/error and handoff checks; no duplicate implementation. |
| Training package and history | Destination, preview, selected history, empty, unavailable and paging states reviewed. Simplified package explanations; one useful history empty panel; Open Selected is the rightmost completion action. |
| Training setup/run/restore | Source review of saved setup, advanced disclosure, explicit launch, checkpoint selection and recovery. Kept preparation, execution, verification and registration separate. No live execution proof claimed. |
| Supporting preparation/duplicates/recycle dialogs | Bounded source review of status, exact scope and recovery entry points. Recycle Bin confirmations and results use labelled counts instead of programmer plural notation, with focused tests and captures. Existing guards and user decisions retained; complete recovery/scale matrices were not rerun. |

This coverage spans every top-level section and the recent model, generation,
resolution, collection and training workflows. It is not a claim that every
secondary dialog permutation, hardware path, keyboard sequence or live-library
state has been exercised. Human comprehension and full feature acceptance stay
open under their existing owners.

## Corrections and command homes

| Finding | Correction and preserved boundary |
| --- | --- |
| Same model bytes selected in different generation roles silently lose the first role | Preserve distinct roles and multiple LoRAs. Checkpoint remains the singleton replacement. Exact duplicate companion selection leaves the current choice intact. |
| No ordinary control to remove a generation companion | Review offers Remove Selected Resource. Remove only that row; retain source evidence and other resources; invalidate prepared execution. Removing a checkpoint clears its current binding. |
| Resolved Review Center tasks display 100% confidence | Reviewed status remains separate from the saved evidence estimate. Missing estimates say No estimate. |
| Default queue-quality filtering hides pending questions without a useful explanation | Label Queue Quality and explain the All Queue Quality route when Meaningful Decisions hides every pending question. |
| Resize completion sits at the left | Create Resized Versions follows the preview at lower-right with primary styling. |
| Two resolution save labels imply narrower transactions than they perform | Both say Save Resolution Settings; settings guidance explicitly names preferred dimensions and automatic resizing as the shared save scope. |
| Models registration precedes its preview, while notes Save fills a form row | Keep discovery in the ribbon, registration below the folder preview, and Save at the lower-right of Notes. Preserve handlers, busy gates and registry checks. |
| Selecting a model replaces the visible folder preview but leaves old registration available | Clear the pending preview on row selection so registration cannot commit a different scope from the displayed details. |
| Merge/ignore rule actions appear below the separate conflict-rule table | Put Add/Suggest above the merge/ignore list and selected-rule controls below it. Keep suggestion decisions in that same section and conflict actions with the conflict list. |
| Training History repeats empty messages and shows useless paging | Use the shared empty panel, hide unavailable paging and selection detail, and distinguish an unreadable list from an empty list. Keep Refresh above and Open Selected at lower-right. |
| Training/setup/model copy exposes implementation prose | Replace phrases such as atomically publish one immutable package and bounded queue with the user action and consequence. Keep exact technical data in its detail view. |

## Change-to-check map

- `AGENTS.md` and the canonical UI contract: require a mature-workflow comparison
  and [focused consistency review](UI_AND_DATA_DESIGN.md#consistency-review-for-new-or-changed-workflows)
  for future new or substantially changed UI. This makes existing placement and
  wording rules part of design/self-review and records lessons about empty states,
  save scope, confidence and capture fidelity. Documentation checks apply; this
  follow-up changes no application behavior or prior test evidence.
- `qt_app/pages.py`: copy only; Setup, Dashboard and design-language tests,
  with changed Setup/Dashboard captures. Benchmark text uses counts without
  programmer plural notation; processing and model choices are unchanged.
- `qt_app/model_workspace_dialog.py`: local layout/copy and its direct Models
  tests; folder preview/notes captures in both themes. No shared ribbon changes.
- `qt_app/training_history_dialog.py`: empty/error/paging and action layout;
  history tests cover selection, failure, stale snapshots, background work,
  and forget preserving target files. Capture empty, selected and failure states.
- `qt_app/training_package_dialog.py`: copy only; package UI tests retain
  destination validation, privacy, collision and recovery gates; capture
  destination and preview in both themes.
- `qt_app/generation_dialog.py`: resource editing and direct selection consumers;
  generation tests and Request/Review captures, including active-work gating.
- `qt_app/resolution_dialog.py`: action alignment/save-scope copy; direct
  resolution tests and resize/settings captures, including cross-pane save scope.
- `qt_app/review_page.py`: source-confidence display and filtered-empty guidance;
  direct Review Center tests and synthetic pending/resolved/no-estimate states.
- `qt_app/automation_page.py`: local rule command placement; direct Automation
  ownership/selection tests and light/dark inventory/suggestion captures. The
  additional planner preview selected 75 modules; only affected tests ran.
- `qt_app/recycle_bin_dialog.py`: count wording only; six direct UI checks and
  four synthetic recovery views. Its planner selected 64 modules; the direct
  scope is sufficient for copy changes. `qt_visual_test.py` now obtains the
  deletion message from the real action, declining it before any deletion,
  instead of reproducing old wording in the capture fixture.

Planner previews were inspected. Their coarse mappings selected 242 modules
for the initial primary path set, 72 for Models, and 145 for the worker's
generation/resolution paths. Focused module processes and an explicit evidence
ledger are appropriate for these boundaries; this does not certify the full
suite. A new core, shared shell/theme, migration, live-write, or recovery change
would trigger its own broader gate. None was introduced by this pass.

## Evidence and limitations

Evidence lives under `.tmp/ui-audit-20260916/` and the exact worker report paths
recorded below. Reports retain runtime, source and runner identity; captures
use synthetic profiles. Initial evidence remains identified as initial when a
later edit invalidates its affected view.

- Initial seven-page smoke: `main-pages/report.json`, seven captures, zero
  reported geometry issues; all seven inspected. Later affected screens have
  dedicated captures rather than reusing these as proof of their final state.
- Primary behavior: 17 final history, 6 package, 158 Setup, 18 Dashboard, 13
  design-language, and 19 final Models tests passed in separate processes.
- Initial combined run: one stale empty-message assertion, then a Windows Qt
  access violation during fixture teardown. The assertion was updated to
  verify the new empty panel and disabled removal. Module-isolated checks
  passed; the combined-process teardown failure is retained as a limitation,
  not silently treated as a successful rerun.
- Models integration initially found five stale assertions expecting no
  configuration after changed guidance inputs. Current behavior dates to
  `d3d8d553`, before this task: show a fresh baseline, retain prior overrides,
  and block Continue until the user reviews guidance. The test now verifies
  all three, current model/family/version and the visible explanation.
- Final primary visual report: `primary-final/report.json`, 20 light/dark
  captures, zero geometry findings. Inspected folder preview, notes, history
  empty/selected/error, package destination/preview and Setup/Dashboard views.
  Final History evidence supersedes its six views after correcting an error
  message that still implied a running check and the empty page after external
  list shrink: `training_history_dialog-reviewed.xml` (17 passed) and
  `history-reviewed-visual/report.json` (eight captures, zero geometry findings).
  `model_workspace_ui-reviewed.xml` (19 passed) adds the stale-preview regression;
  clearing that state does not change the captured model layouts.
- Generation: `.tmp/ui-review/generation-resource-removal-20260916-dark-a2/report.json`,
  17 captures. Resolution: `.tmp/ui-review/resolution-save-scope-20260916-a1/report.json`,
  13 captures. Both report no geometry findings; affected light/dark views were
  inspected. The worker's 60 affected checks passed, then 32 Generation tests
  passed after adding an active-work assertion. A final 45 Generation and
  design-language checks passed after the count wording and capture-theme fix;
  reruns overlap and are not additional independent cases. The final report
  supersedes `generation-resource-removal-20260916-a1`, whose initial capture
  labelled dark had not applied the theme. Actual dark/light views were inspected.
- Review Center: 43 focused stability/polish checks passed. Four inspected
  light/dark noise-only/completed-confidence captures and source identity are in
  `.tmp/review-center-ui-20260916-03/report.json`.
- Rules: 101 focused ownership, multi-delete and conflict-projection checks
  passed. `.tmp/automation-rules-layout-20260916-04/report.json` has three
  supported-1080p views and zero geometry findings. Two inspected dark/light
  suggestion views are in `.tmp/automation-rules-suggestions-20260916-03/report.json`.
- Recycle Bin: six checks passed in `recycle-copy-reviewed.xml`; two earlier
  runs exposed old case-sensitive wording assertions, which were corrected.
  `recycle-reviewed-visual/report.json` contains four views with zero geometry
  findings; the confirmation and orphan report were inspected. It supersedes
  `recycle-visual/report.json`, whose confirmation fixture duplicated old text.
- Documentation links/structure, backlog status and whitespace checks passed.
  The user's subsequent commit request authorizes the local audit checkpoint;
  the coordinated task's source, tests and documentation retain separate commit
  ownership. No full-suite, live execution,
  performance, distribution or human-comprehension certification is claimed.

## Best steps for testing

Use one consolidated walkthrough after the coordinated changes:

1. In Models, preview a small folder, find the registration action after the
   preview, select a model and save a note. Check that the next action is clear.
2. In Generation, select resources, remove one in Review and confirm the rest
   remain. A changed resource list must require preparation again.
3. In Resolution, preview a resize and find Create Resized Versions at the
   lower-right. In settings, both save entries must clearly cover both panes.
4. In Review Center, check a filtered-empty queue and completed history: the
   UI should explain hidden questions and never turn reviewed into 100% evidence.
5. In Rules, add or select a merge/ignore rule, then inspect merge suggestions.
   Each action should clearly belong to its nearby list, separate from conflicts.
6. Continue the existing Training Collections create/add/build walkthrough,
   inspect the package destination/preview and open Training History. Confirm
   the starting point and next action are understandable without technical help.

These are comprehension/interaction checks, not authority for automatic
downloads, model execution, source edits, or accepting every feature gate.
