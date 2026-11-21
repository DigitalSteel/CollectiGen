# Ingest and Dataset handoff review

Roadmap owners: ongoing `UX-01` and integrated `UI-06` in [ROADMAP.md](ROADMAP.md).
Implementation date: 2026-09-17. This is a bounded maintenance ledger, not a new backlog.

## Product fit and coordination

Connect intake review and Dataset preparation to the dedicated Generate and Training
sections using the existing shared image editor, collection store, caption-rule review,
workspace navigation and verified import services. Preserve exact selection, immutable
plans, unreviewed generated lineage, source copies and transfer recovery.

Coordinated with the active Generation and Training milestone tasks. Generation keeps
image/video execution and outcomes; Training keeps configuration, resources and runs.
Settings, Rules & Automation and Tag Encyclopedia tasks were informed of these page
and command ownership boundaries. No persistent preferences or knowledge authority change.

## Changes and command homes

| User decision | Home and behavior |
| --- | --- |
| Review the latest successful image import | Ingest's contextual **Review Added Images…** action opens the exact returned image queue in the shared editor, even under other gallery filters. Existing selection, search and stage stay unchanged. A changed inventory or active import blocks admission rather than silently reviewing a subset. |
| Prepare or move a retained selection | Ingest describes selected images without inferring their readiness from the currently displayed stage. Stage/filter changes retain selections from elsewhere; their count remains visible and clearable even with no matching gallery results. |
| Create collections and save membership | Dataset's **Training** ribbon retains **Training Collections…** and **Add to Collection…**, including the existing image Actions menu. Build Training Data retains its canonical frozen-plan handoff. |
| Continue training work | Dataset's **Open Training** routes to the dedicated section, where saved plans, resources and runs already live. It is available without a current Dataset selection/library and honors the destination's current-review guards. Selection-dependent commands start disabled in the empty Dataset state. |
| Continue creation | Dataset's **Open Generate** routes to the persistent image/video workspace. **Use Image Settings…** keeps the existing bounded selected-reference planning behavior. Image pixels use the explicit **Remix This Image…** / **Animate This Image…** routes. |
| Return a video or extracted frame | Activate lazy Ingest before deferred typed admission. Guard pending duplicates, navigation changes and busy/unavailable states. Retain the result for retry and freeze exact receipt/source paths. Frames reuse source-preserving image import and exact video lineage verification. |

The closest mature workflows are the existing Ingest preparation review queue and
the dedicated Training/Generate saved-work pages. No new editor, saved-plan picker,
job state, image model or transfer service was created. A contextual import-result
action is deliberately beside the gallery; workspace launchers stay in the ribbon.
The hidden Dataset goal widgets remain handler/state owners used by that ribbon;
removing their implementation scaffolding would add unrelated risk without changing
the visible workflow.

## Change-to-check map

Owned source: `qt_app/ingest_page.py`, `qt_app/dataset_page.py`,
`qt_app/workspace_commands.py` (Dataset registration), and
`qt_app/video_generation_workflow.py`. Owned checks extend the existing import,
preparation, command and video-handoff modules. The affected navigation reference
is `collectigen-navigate/references/library.md`.

The planner preview for the page/command paths conservatively selected 261 modules,
including unrelated native training, setup and review suites; no unknown paths and
no full-checkpoint requirement. The video preview similarly selected 146 modules.
Direct-consumer review selected the focused checks below. Shared shell registration
requires the main-page smoke; local changed states require light/dark 1080p captures.
No storage schema, recovery engine, execution adapter or large-library algorithm changed,
so native training, migration, packaging and full-suite gates were not triggered.

## Verification

- 115 tests passed: `test_ingest_import`, `test_unified_preparation`,
  `test_workspace_commands`, `test_ingest_selection_responsiveness`,
  `test_ingest_gallery_projection`, and `test_training_workspace_navigation`.
- 59 tests passed: `test_video_generation_handoff`, `test_video_image_handoff`,
  `test_generation_workflow`, and `test_video_ingest_ui`.
- Main-page synthetic smoke: nine 1080p views, zero reported layout issues,
  `.tmp/ingest-dataset-20260917/smoke/report.json`.
- Final focused light/dark review: seven 1080p views, zero reported layout issues,
  `.tmp/ingest-dataset-20260917/handoffs-final/report.json`. Inspected populated
  Ingest, hidden-result selection, and Dataset command captures. The retained
  `.tmp/ingest-dataset-20260917/capture_handoffs.py` harness exercised the real
  filtered-page editor handoff and asserted exact queue and unchanged selection,
  search and stage. Final focused pytest rerun: 115 passed in 111.78 seconds.
- Documentation audit passed with no broken links or duplicated paragraphs.
  Navigation validation passed: five references, 446 targets, zero errors,
  explicitly allowing the four known new Training source/test files. An interim
  concurrent Settings map error was reported to its owner and corrected there.
  Task-owned source/test diff and whitespace review passed.

Evidence is synthetic and source-scoped. Active neighboring tasks retain their
unrelated dirty work and their own qualification. Application version remains
`0.99.0-alpha.1`; this source maintenance is not a new packaged checkpoint.

## Best steps for testing

1. Add images while Ingest has a restrictive search or another preparation stage.
   Use **Review Added Images…** and confirm the returned queue is correct; close
   it and confirm your gallery filter/selection remains intact.
2. In Dataset, add selected images to a collection and choose **Build Training Data…**.
   Continue its frozen plan in Training. Use **Open Training** / **Open Generate**
   to return to retained work without losing Dataset selection.
3. Return an existing verified video or extracted frame to Ingest before opening
   Ingest manually. Review the normal transfer preview; if busy, finish the current
   action and retry with the same retained result.

User comprehension and existing live-output/adapter acceptance remain open under
their milestone owners. This task does not run training/generation, inspect private
libraries, distribute a build or complete the broad `UX-01` / `UI-06` parents.
