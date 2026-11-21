# Review workflow refinement

Owner: ongoing [UX-01](ROADMAP.md). This is the Review portion of the
2026-09-17 coordinated generation/training UI maintenance.

Product fit: make knowledge review easier to continue using the existing Review
queue, canonical image editor, protected examples and decision services, while
preserving explicit fact authority, exact lineage and recovery.

## Scope and coordination

Generation and Training confirm that generated outputs return to Ingest
unreviewed; literal prompts and regional instructions are not confirmed facts.
Training configurations and versioned caption projections do not rewrite Image
Knowledge. Ingest/Dataset owns admission and library handoffs; Encyclopedia owns
reusable vocabulary; Dashboard retains its existing Review routes. No new queue,
training-readiness score or automatic review authority is introduced here.

Closest mature workflow: Ingest/Dataset selection and filtered-empty guidance.
Reuse Review's existing PageHeader, EmptyStatePanel, bounded queue, protected
preview, exact selection and transaction-local actions. Keep older projection
records accessible for history rather than making them the normal route for
new training work. Supporting commands retain their current ribbon bindings.

## Change-to-check map

- `qt_app/review_page.py`: queue selection/drafts on reload, filter recovery,
  historical outcome protection, evidence-confidence display, missing-image
  dispatch, failed-decision feedback and lifecycle copy.
  Direct consumers are Review's decision panels and existing shell handoffs.
- `tests/test_review_center_stability.py`: synthetic regression coverage for
  these states; existing Review polish, multi-selection, responsiveness and
  incremental-outcome modules cover neighboring authority/recovery behavior.
- Focused synthetic 1080p captures: populated, filtered-empty, genuinely empty,
  historical, and image-question states in light and dark themes. No live media.
- Planner preview selected 98 shell UI modules and smoke because of the broad
  `qt_app` rule. This page-only change uses the direct Review modules plus
  secondary-workspace command checks and focused captures. Shared shell edits
  would trigger seven-page smoke; core transaction changes would trigger the
  corresponding failure/recovery gates. Neither is planned.
- No prior evidence is claimed as verification of the new implementation.

## Verification and acceptance

Implementation is complete. Generation confirmed the handoff contracts and
delegated exact shared-document hunks back to this owner. Dashboard, Ingest,
Training and Encyclopedia confirmed no Review API or source ownership overlap.

- **90 focused tests passed** with the project Python interpreter in
  `.tmp/review-tests-20260917-e`: `test_review_center_stability.py`,
  `test_review_center_polish.py`, `test_review_multi_selection.py`,
  `test_review_center_responsiveness.py`, `test_review_queue_incremental_outcomes.py`
  and `test_secondary_workspace_commands.py` under `tests/`.
- The final layout preserves usable search width in the real shell. The final
  paging regression also follows the selected question when new arrivals move
  it onto another page; both are included in the final verification.
- The first run found a shared-editor draft reset omission plus fixture and
  compatibility expectations. Those were corrected; the final run includes
  Ctrl-deselection, removed-question reload, invalidated proposal, later-page
  handoff, failed rejection, noise dismissal/restore and busy controls.
- **18 synthetic light/dark captures passed** with zero detected issues in
  `.tmp/ui-review/review-workflow-20260917-e/report.json`. The retained runner is
  `.tmp/review-workflow-visual.py`. It uses the existing capture/inspection tools,
  an isolated profile and a synthetic image, covering empty, no selection,
  filtered-empty, single/shared answer, image evidence, history and busy states,
  plus the real application shell at 1920x1080. The report records version,
  source fingerprint, Git revision, runner hash and environment identity.
- Independent read-only code review found no blocking authority regression.
  Rendered evidence was inspected for action placement, wrapping, selection,
  filter recovery and protected-image context. Supporting Reload/Recheck
  commands retain the shell ribbon home; no shared command registration changed.
- Documentation audit and bug-status placement pass; zero broken links and no
  new duplicate paragraphs. The six reported duplicates are existing history
  outside the Review hunks. Full intended diff and whitespace checks pass.
- `BUG-288` records the queue continuity/history/recovery defects; the existing
  `BUG-242` records unavailable-confidence correction. No new subsystem owner,
  schema, transaction or navigation entry point was introduced.

This is a source-only local commit, not a build/release or full-suite claim.
Application version remains `0.99.0-alpha.1`; no runnable release was requested.
Concurrent Generation and other workspace changes remain separately owned.
Live-library and subjective acceptance remain unverified; no live or Local Only
content was inspected, no model was run, and no generated output was admitted.

## Best steps for testing

Include these in one consolidated generation/training workflow review:

1. In Review, select a non-first question or compatible Tag questions, choose an
   answer without saving, then Reload Queue. Unchanged questions retain the
   exact selection and answer; changed or removed evidence invalidates it.
2. Filter until no matches remain, then Clear Filters. The current status stays
   selected. Inspect Completed History and Dismissed Questions; queue-noise
   dismissal is absent, and deliberate restoration remains available.
3. From an ordinary generated result already in Ingest, inspect its Image Data
   and Review questions as appropriate. Confirm that prompt evidence is distinct
   from confirmed facts and that caption review remains in Training. Judge the
   wording and route clarity; automated tests already cover save failures.
