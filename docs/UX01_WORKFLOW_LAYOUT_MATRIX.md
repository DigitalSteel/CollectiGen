# UX-01 cross-application workflow and layout matrix

Date: 2026-09-04

Roadmap owner: `UX-01`

The [2026-09-15 command surface review](UI_COMMAND_SURFACE_REVIEW.md) supplements
this baseline with the shared compact command bar, contextual command/settings
search, primary-action retention and single command ownership audit.

Purpose: consolidated handoff evidence for the later `QA-02` general workflow
and layout review

This matrix joins the three pre-`QA-02` UX polish sweeps into one application-
level view. It is code-informed and uses only repository-owned source,
synthetic fixtures, focused behavior tests, and guarded visual-test output. It
does not inspect Local Only data and does not replace the final clean-package,
accessibility, scale, recovery, or unfamiliar-user gates in `QA-02`.

The subsequent [workflow efficiency audit](WORKFLOW_EFFICIENCY_AUDIT.md) reuses
these captures and the separate training-package matrix to identify remaining
journey, information-hierarchy, automation-choice, and test-composition work.
This matrix records the implemented baseline; its layout pass is not proof of
low manual effort or complete end-to-end responsiveness. The remaining slices
are recorded under `UX-01` and the `PERF-01`/`QA-02` contracts in the roadmap.

## Workspace matrix

The Training and Generate entries extend the original baseline on 2026-09-17.
Their focused evidence does not extend the historical full-matrix results below.

| Workspace | Leading state and primary action | Command ownership and handoffs | Geometry and continuity | Empty, loading, error, and recovery | Current evidence |
| --- | --- | --- | --- | --- | --- |
| **Dashboard** | Library status leads to one contextual next action. Library-wide downstream changes use **Review Downstream Updates…**. | Owns orientation and library-wide recommendations; routes setup to Setup, review work to Review Center, image work to Dataset, and intake to Ingest. | A scrolling summary preserves the selected library while cards and background status update. | Distinguishes no library, checking, cached, cancelled, failed, partial, and ready states without presenting stale content as current. | `tests/test_dashboard.py`; seven-page visual matrix. |
| **Ingest** | Counted **Unprepared**, **Partially Prepared**, and **Complete** stages establish the next action. Preparation leads until Complete; selected Complete images expose **Move to…**. | Owns incoming-image discovery, preparation, and the protected Move to Library preview. Routes policy changes to Rules & Automation and completed library work to Dataset. | The gallery and inspector adapt below the supported narrow threshold; selection and stage survive the switch. Long-running work remains in the shared activity strip. | Makes empty intake, startup checking, preparation attention, held moves, collisions, and cancellation explicit. Move previews preserve sources until the confirmed operation succeeds. | `tests/test_ingest_move.py`, `tests/test_move_to_library.py`, and focused Ingest/move visuals. |
| **Dataset** | The same three preparation stages govern hierarchy; preparation leads before Complete, while completed selections expose dataset and training actions. | Owns library image selection and dataset preparation. Routes image corrections through the universal editor, queued decisions to Review Center, knowledge context to Tag Encyclopedia, and reusable behavior to Rules & Automation. | Wide mode uses gallery/inspector; narrow mode uses explicit **Inspect Image** and **Back to Images** routes without losing image or selection context. | Names no-library, empty-filter, loading, held, read-only, stale, and operation-failure states, with the next safe action at the owning surface. | `tests/test_dataset_page.py`, `tests/test_preparation_workflow.py`, and responsive Dataset visuals. |
| **Training** | The selected collection or saved plan leads through candidate review, configuration, readiness, explicit launch, and Run History. Preset previews explain supported settings and workload before applying them. | Dataset owns collection membership; Training owns frozen candidates, packages, trials, runs, and held-out validation. Registered results route to Generate for visual comparison; model prerequisites use shared Models. | Tabbed candidate evidence and configuration preserve the exact scope and staged edits. Background preparation and run status retain cancellation and saved history. | Empty scope, unsupported native settings, stale plans, missing resources, and interrupted runs expose concrete recovery. Save/reopen and package checks retain lineage and user overrides; held-out MSE is explicitly separate from image quality. | `tests/test_training_workspace.py`, `tests/test_training_candidate_plan_ui.py`, `tests/test_training_validation_ui.py`; focused evidence in [Training implementation](TRAINING_EXPERIMENTS_IMPLEMENTATION.md). |
| **Review Center** | Queue scope and **Conflicts & Guided Checks** lead; the visible finding supplies the exact decision actions. | Owns saved review decisions, not source editing or reusable policy. Routes source-image correction to Dataset/editor, reusable behavior to Rules & Automation, and System Knowledge work to Tag Encyclopedia. | List/detail splitters preserve queue and finding context. First-open preparation paints a lightweight shell before materializing heavy content. | Provides empty queues, preparation/loading, dismissed work, stale findings, preparation errors, and retry/recovery without leaving an obsolete decision active. | `tests/test_review_center_polish.py`; seven-page visual matrix. |
| **Tag Encyclopedia** | Category/tag scope leads to System Knowledge maintenance; when actionable results exist, **Review Safe Fixes…** is primary. | Owns categories, canonical tags, relationships, aliases, and reviewed System Knowledge. Routes per-image correction to Dataset and reusable automation to Rules & Automation. | Vertical and horizontal splitters retain context; focused editors and exact safe-fix previews are bounded, scrollable dialogs. | First-open preparation, empty reports, discovery-only cleanup, stale maintenance results, blocked saves, and refresh/retry states remain distinct. | `tests/test_knowledge_workbench.py`, `tests/test_knowledge_curator.py`, and focused Knowledge visuals. |
| **Rules & Automation** | Tabs separate Rules, Reusable Values & Tags, and Behavior & Policies; the current policy or rule supplies the scoped primary action. | Sole owner of reusable rules and behavioral policy. Typed handoffs open the exact function or policy instead of duplicating controls on image pages or Setup. | Scrolling/tabbed policy surfaces retain the selected function and pending-edit guard when entered from another workspace. | Names unavailable settings, legacy/default repair, validation failures, read-only state, and recovery before permitting a save. | `tests/test_automation_ownership.py`; seven-page visual matrix. |
| **Setup** | **Guided Setup** leads first-run work; storage, appearance, AI capabilities, components, and updates remain explicit prerequisites or optional choices. | Owns installation and environment prerequisites, not reusable behavior. Routes detailed policy to Rules & Automation and returns to the invoking setup context. | Tabbed, scrolling setup surfaces use the compact form of the same status/action and recovery components used by full workspaces. Unsaved-leave confirmation can restore navigation selection. | Distinguishes unavailable, optional, ready, read-only, interrupted, failed, and recoverable component/update states. | `tests/test_setup_polish.py`, `tests/test_setup_ui.py`, and seven-page visual matrix. |
| **Generate** | Media choice, retained draft and readiness lead to **Start New Image…** or **Start New Video…**; exact requests require review before submission. | Owns new images, source-bound Remix/repair, generative upscale and qualified short silent video. Setup owns prerequisites; verified outputs return to Ingest unreviewed with lineage. | Separate drafts survive media switching. Request tabs and bounded candidate setup scroll; results, consent and recovery remain reachable. | Missing models/connections show next actions. Stale inputs, changed regional canvases, OOM, interrupted jobs and failed Ingest handoffs retain explicit recovery; uncertain jobs never retry automatically. | `tests/test_generation_page.py`, `tests/test_generation_output_ui.py`, `tests/test_generation_experiment_ui.py`; `GENERATION_EXPLORATION_IMPLEMENTATION.md` and `TRAINING_GENERATION_COMPLETION.md`. |

## Cross-workspace route matrix

Generation addition, 2026-09-17: the main Generate section retains separate image
and video drafts. Image requests use output preview/apply, exact readiness,
reviewed submission, Results & Queue and unreviewed Ingest return. Context-image
Remix and Problems repair carry exact source lineage into the same workspace.
Two-setting candidate grids keep setup scrollable with count, consent and actions
visible at 1500 by 900; see `GENERATION_EXPLORATION_IMPLEMENTATION.md` for focused
evidence and the remaining quality, memory-fit and video-closure boundaries.

| Journey | State authority and primary action | Handoff and return context | Dialog and recovery contract | Regression evidence |
| --- | --- | --- | --- | --- |
| First run and no library | Dashboard explains the missing prerequisite; Setup owns **Guided Setup** and library configuration. | Dashboard → Setup → the selected operational workspace. Navigation is restored if unsaved Setup changes block departure. | Routine setup stays inline and scrollable; consequential storage or component choices receive an exact preview/confirmation. | Dashboard and Setup behavior tests; shell visual matrix. |
| Intake, prepare, and organize | Ingest owns preparation and selected-image **Move to…**. The preview names exact source families, destination, readiness, holds, collisions, and required Local Only confirmation. | Ingest → protected Move preview → named library → Dataset. Cancel returns to the same selected sources without copying bytes. | Missing organization values skip that level by default; optional named fallback is Off. Later known levels continue, and multiple values at one level form one deterministic composite folder. | Move/preparation tests and the focused two-view move-preview visual gate. |
| Correct one image | Dataset or Review Center identifies the image; the universal editor owns staged Image Knowledge changes and Save. | Dashboard/Review Center → Dataset/editor → refreshed originating context. Stable image identity is preserved across the route. | Validation and save failures stay in the fixed action/status region; cancel/discard preserves source and raw evidence. | Dataset, editor, review-handoff, and authority tests. |
| Maintain System Knowledge | Tag Encyclopedia owns scanning and exact safe-fix preview; Dashboard surfaces downstream impact after committed changes. | Tag Encyclopedia → safe-fix preview → Dashboard downstream review → affected Dataset/editor work when needed. | Empty and discovery-only reports remain honest; stale results require refresh. No provisional evidence is silently promoted to confirmed fact. | Knowledge workbench/curator tests and focused maintenance visuals. |
| Change reusable behavior | Rules & Automation owns the reusable rule or policy even when another page detects the need. | Contextual page → typed exact function/policy → return to the invoking workflow with the relevant scope intact. | Invalid or unavailable policy remains blocked with inline recovery; pending edits are not silently discarded. | Automation ownership and route tests. |
| Recover from interrupted or failed work | The workspace that owns the operation displays its durable state; the shared activity strip reports bounded progress and cancellation. | Retry returns to the canonical owner rather than creating a second command surface. | Routine status is inline. High-consequence decisions, exact previews, data-authority boundaries, and unsafe continuation remain modal and parented to the active window. | Page-focused recovery tests; visual empty/error states where registered. |

## Dialog, focus, and command rules

| Review dimension | Consolidated result |
| --- | --- |
| Navigation and return context | All seven page names remain visible at the default supported width; intentionally narrow saved widths retain full-label tooltips and accessible names. Typed cross-page routes select the owning page and exact function. |
| Primary-action hierarchy | Each workspace exposes one dominant current next action. Selection actions appear only with a valid scope; ellipses signal a further decision or preview. |
| Command ownership | Image facts belong to Dataset/editor, review decisions to Review Center, System Knowledge to Tag Encyclopedia, reusable behavior to Rules & Automation, and prerequisites to Setup. Contextual links do not duplicate the underlying command. |
| Default disclosure | Routine work remains inline. Advanced or technical detail is inspectable behind Help, tooltips, tabs, menus, or disclosure without hiding the current consequence. |
| Selection and state handoff | Page routes carry stable image/function identity where supported. Narrow gallery/inspector transitions and background refresh preserve the active selection instead of rebuilding the working set. |
| Parenting and modality | Consequential decisions, protected previews, conflicts, and unsafe continuation use application-modal or window-modal dialogs parented to the active owner. Routine success and progress do not interrupt. |
| Focus and keyboard exit | Dialogs retain a visible logical focus path and a Cancel/Close route; Escape follows the non-destructive exit. Navigation is restored when a leave guard cancels a page change. |
| Density, scrolling, splitters, and paging | Supported 1080p is the base. Long pages scroll; list/detail and gallery/inspector workspaces use bounded, remembered splitters or deliberate narrow-mode switching; large result sets use the existing bounded gallery/list paths. |
| Empty, loading, error, and recovery placement | The owning workspace states what is current, what remained unchanged, and the next safe action. A stale or failed result cannot masquerade as a ready one. |
| Compact versus full workflows | Setup uses compact prerequisite cards and embedded scrolling; operational work opens the canonical full workspace, editor, or protected preview instead of recreating it in Setup. |

## Findings reconciled by the polish sweeps

- The Move to Library preview now prioritizes destination, readiness, the exact
  family table, and the unchanged Local Only decision instead of presenting a
  dense wall of equivalent text (`BUG-202`).
- Organization no longer injects an `Unsorted` directory by default. A named
  fallback is optional and disabled until deliberately enabled; missing values
  keep the image at the nearest resolved parent while later levels continue.
- Dashboard again names the downstream-update review action explicitly.
- System Knowledge maintenance promotes review only when the report contains
  actionable or discovery-only cleanup and keeps scanning secondary.
- The shared navigation rail derives its default from the longest page label
  and preserves full-label tooltips when a saved narrow width is intentional.
- The universal editor now distinguishes incomplete work from an optional
  refresh: incomplete images show **Prepare Image…**, while complete images
  show secondary **Re-run Preparation…** with refresh-specific menu actions and
  an accessible explanation that current Image Knowledge remains in place.
- A clean single-image editor shows disabled **No Changes to Save** without
  primary emphasis. Staging an edit promotes enabled **Save Changes**; a clean
  review queue uses **Next** and advances without writing an unchanged record.

No additional cross-page ownership, clipping, or stranded-control defect was
found in the code-informed consolidation. New evidence discovered during the
final `QA-02` journeys must still be triaged in `docs/BUG_BACKLOG.md`; this
matrix is not permission to waive a reproducible defect.

## Not yet completed by this handoff

The following remain explicit `QA-02` work and must not be inferred from the
automated evidence above:

- an unfamiliar-user walkthrough on a clean supported machine;
- a keyboard-only journey and direct screen-reader/high-contrast audit;
- current 100%, 150%, and 200% scaling inspection across applicable light,
  dark, and color-blind states;
- the final clean-package full visual matrix and justified extended-resolution
  states;
- controlled fatal-startup/unhandled-exception diagnostics and safe-restart
  rehearsal; and
- the complete offline, upgrade, large-scale, recovery, packaging, and release
  gates named by `QA-02`.

This document is therefore a ready input to `QA-02`, not evidence that `QA-02`
or the ongoing `UX-01` contract is complete.

## Verification recorded for this handoff

- `tests/test_unified_preparation.py`: 37 passed.
- Focused neighboring editor/save refresh regressions: 3 passed.
- `tests/test_design_language.py`: 10 passed.
- Targeted documentation archival audit: passed with no broken links or
  duplicate paragraphs.
- Full guarded supported-1080p matrix: 183 views, zero layout findings, with
  the final report at
  `logs/qt_ui_visuals/ux01-editor-save-state-final/report.json`.
