# UI goal restart checkpoint — 2026-09-29

Paused at the user's request to update and restart Codex. This is a recoverable
work-in-progress checkpoint, not a completed UI milestone or release.

## Resumed outcome

The user resumed after updating Codex. The fixture failures below were resolved:
create the synthetic image before saving its sidecar; follow the real Dataset
Training ribbon (goal pages are removed by workspace command mounting); freeze
the byte baseline after ordinary scan-added identities. The slice passed 82
focused tests and a separate light-theme journey with six geometry-clean captures
per theme. Current evidence and limits are in
`UI_USABILITY_AUDIT_2026-09-23.md` under Dataset caption-rule review. The sections
below retain the original pause state for context; they are not current test
results. Wider UI and literal-rule publication goals remain incomplete.

## Repository and execution state

- Checkout: `D:\CollectiGen-Dev`, branch previously `codex/trn-01-goal-plan`;
  recheck the branch and status on resumption. Current HEAD observed:
  `b55d939f` (Restore checkpoint suite admission and refine agent continuity).
- No live subagents remain. Focused pytest process/session `38443` completed
  with exit code 1; no pending operation requires supervision.
- Five task-owned WIP paths are preserved, unstaged and uncommitted:
  `core/automation_rules.py`, `qt_app/training_caption_projection_widget.py`,
  `tests/test_training_caption_projection.py`,
  `tests/test_caption_rule_review_journey_ui.py`, and `docs/UI_JOURNEYS.json`.
  This checkpoint is an additional task-owned document. Do not reset these.
- Broad UI goal is paused, not completed. Resume only on the user's request.
  No push, tag, distribution, private-library inspection, or release occurred.

## Current slice and product fit

Dataset's existing caption-rule review should help identify and prepare images
for training without changing confirmed Image Knowledge or source files.
The WIP uses the existing Dataset workspace, correction editor and final
profile-aware TXT export. It does not introduce a general-purpose rule tool or
claim that this diagnostic is a final caption preview.

Implemented but not fully qualified:

- Shorter introductory copy and visible checked-scope/result/problem summary.
- Named Rule Effects and Read Problems tasks rather than unreadable failures
  hidden in a footer; bounded problem paging and exact-image correction entry.
- Advanced view filters behind Customize Filters, with visible Clear Filters
  when active and retry over the original frozen scope.
- Optional `automatic_only` argument on AutomationEngine.preview; this screen
  requests automatic-only effects, matching its promise. Default behavior of
  other callers is preserved.
- Added component tests and a new synthetic real-shell visible-control journey.
  The journey manifest remains planned, with no claimed captures or completion.

## Evidence and known failures

Latest exact command (project interpreter, elevated sandbox for executable access):

` .\.venv\Scripts\python.exe -m pytest tests/test_training_caption_projection.py tests/test_caption_rule_review_journey_ui.py -q `

Result: **20 passed, 2 failed**, 19.96 seconds, pytest fixture run `pytest-11976`.
The earlier component-only revision passed 20 tests, but its inputs changed;
do not reuse that result as qualification for current sources.

1. `test_automatic_rule_preview_omits_rules_requiring_review` attempts to save a
   sidecar before creating `synthetic.png`. Create a valid synthetic image first,
   then rerun and verify actual automatic-only semantics.
2. `test_dataset_caption_rule_review_failure_filters_retry_and_return` locates
   Prepare for training in `page.workflow_tabs`, but the label belongs to the
   separate goal tabs (`dataset_page.py` near line 1509). Follow the correct
   visible tab bar; do not bypass the route via private handlers.

These failures occurred in fixtures before the claimed behavior was verified;
they do not establish that the remaining route passes. No current dark/light
1080p captures have been produced or reviewed for this slice.
`git diff --check` passed (only normal LF/CRLF notices).

## Resume in this order

1. Recheck git status/HEAD, goal, and process state; preserve unrelated edits.
   Read this checkpoint, the owned diff, and relevant project skills/contracts.
2. Correct the two fixture setup/navigation failures and rerun the two focused
   modules. Fix only evidenced in-scope issues in the connected journey.
3. Preview the test planner on all owned source and test paths. Run justified
   adjacent automation matching/conflict and correction checks; document any
   broad coarse-map selection instead of claiming full-suite coverage.
4. Run the new journey sequentially in dark and light with fresh capture folders
   using `COLLECTIGEN_CAPTION_RULE_CAPTURE_DIR` and
   `COLLECTIGEN_CAPTION_RULE_THEME`. Inspect start, partial result, read problem,
   advanced filter, successful retry, export cancellation and Dataset return.
   Verify exact selection, unchanged synthetic images/sidecars and no TXT writes.
5. Reconcile the journey manifest, relevant usability audit, user-facing
   changelog and any defect owner. Validate manifest and affected navigation map
   if adding test ownership. Self-review full owned diff and diff whitespace.
6. Make a narrow local commit only after the current slice is qualified. Do not
   mark the broad UI goal complete. Continue dependency-safe roadmap work only
   after the user resumes, respecting the training-data focus.

## Wider continuity

Previous completed safety slices included Category Workspace conversion
recovery guards, duplicate Tag merge guards, and pairing reviewed training
captions with verified package images. Treat those as prior retained context;
verify current commits/docs before relying on exact completion claims.

Earlier bounded Astra findings: literal-rule conversion should show exact
profile-aware caption consequences before publication. Its full Save remains
blocked by remaining writer coverage, publication lease, production publisher
and restart recovery; a detached rule projection is not a final export preview.
Do not relax those authority boundaries to finish the current display work.

All ongoing work must preserve novice clarity, accessible expert customization,
named tasks instead of dense unrelated scrolling, consistency, explicit scope,
actionable errors, selection, knowledge and recovery. Local Only remains outside
inspection; use synthetic fixtures. No manual user acceptance is requested for
this unfinished slice.
