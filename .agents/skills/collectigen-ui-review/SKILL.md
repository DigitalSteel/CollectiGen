---
name: collectigen-ui-review
description: Review any changed or inspected CollectiGen Qt screen for goal-led novice clarity, non-cluttering expert access, cross-section consistency, focused synthetic 1080p evidence, and one manual boundary. Use for Qt behavior, layout changes, or normal UI inspection; not document-only work, browser pages, or live-library inspection.
---

# CollectiGen UI review

Use the changed workflow and its acceptance criteria to select evidence. Read
only the relevant [UI design contract](../../../docs/UI_AND_DATA_DESIGN.md)
sections, including [command placement](../../../docs/UI_AND_DATA_DESIGN.md#ribbon-command-placement-and-reuse)
when commands move, and the [verification ladder](../../../docs/CODEX_EXECUTION_POLICY.md#verification-ladder).
Resolve these links from this repository skill's installed location.

## Timing and scope

Follow [milestone execution](../../../docs/CODEX_EXECUTION_POLICY.md#milestone-plan-execute-validate).
Plan affected states up front; perform UI runs, captures and journey validation
in the single final validation phase after the connected implementation is ready.
Source/layout review during implementation does not authorize interim test runs.
The always-on New User Workflow Test applies when that final testing occurs.
Fix only frozen-criterion failures; record independent findings in the canonical
roadmap instead of starting another implementation/capture cycle.

## Choose the smallest meaningful review

Map owned changes to screens, states, direct shared consumers, and expected
behavior. Reuse a fresh map and unchanged evidence. Review scope, readiness,
consequences, and the next action from the user's point of view. Check relevant
empty/populated, loading, unavailable, error, result, and recovery states rather
than mechanically capturing every possible combination.
Inspect the full scroll extent for unrelated tasks or independent Save authorities
buried below one another. Give those tasks named navigation and keep each task's
actions/status reachable; do not replace a long mixed page with tiny disclosures
that hide redundant text. Verify search or contextual entry lands on the right
task without losing another draft.

For every UI change or inspection, identify the affected goal-led journey in
`docs/UI_JOURNEYS.json`; add one when a new user goal or materially new route has
no owner, then validate the manifest with `tools/ui_journey_contract.py`.
Start from the real application surface, follow visible controls, and verify the
visible result plus the owning saved authority. Calls to private handlers,
injected completion callbacks, direct tab/index selection, or fixture-only state
may prepare a component test but do not count as end-to-end journey evidence.
Review both a first-time-user route and an advanced customization route over the
same draft/authority. The default route must keep one understandable next action;
advanced options stay discoverable and one disclosure away, but must not crowd
or overwhelm the default surface. Applying, restoring, or cancelling advanced
choices preserves the ordinary route and return context.
Keep the entry `planned` or `partial` until its declared visible-control tests,
runner, and captures actually pass. A passing journey is required before calling
its user-visible workflow complete; an ordinary local component change need not
claim an unaffected journey.

During ordinary UI tests or screenshot inspection, also compare the screen with
its closest mature CollectiGen workflow. Look for inconsistent hierarchy,
spacing, action placement, component choice, wording, status/recovery placement,
unclear scope/state/next action, hidden correction, duplicated actions, or
advanced controls that overwhelm the default route. Fix frozen-criterion failures; route independent
other confirmed findings to their existing owner, a proposed stable ID, or a
reviewed/not-planned disposition. A layout departure needs a user-facing reason;
do not ignore visible drift because the current assertion passes, and do not
silently expand the task.

For command changes, check one visible home and one dispatch, busy/disabled
gates, keyboard access, current menus, selection/draft preservation, and visible
cancellation. Reuse shared components and the current transaction authority.

## Synthetic checks and captures

- Use focused behavior tests for decisions/state transitions and the existing
  synthetic visual harness for layout. Never launch against the user's normal
  profile or inspect Local Only images, names, metadata, or indexes.
- Preview source impact using `tools/test_suites.py plan` with explicit paths.
  Discover current visual switches in `qt_visual_test.py` or its `--help`;
  do not invent a generic screen selector. Reuse specialized `tools/*_visual.py`
  harnesses when the affected contract owns one.
- Run with the project interpreter. For example, an Ingest-inspector change
  may use the following command after verifying that scope still applies:

```powershell
& '.\.venv\Scripts\python.exe' -B qt_visual_test.py --ingest-inspector --output .tmp/ui-review/RUN-ID
```

Use a new run-specific output directory instead of the literal `RUN-ID`.
The harness creates isolated synthetic profiles. Run one focused scope at a time;
the main runner rejects combining focused switches with each other or `--full`.
Running without a scope switch runs the seven-page smoke pass: use it for shared shell/navigation
changes. Reserve `--full` for cross-application UI/lifecycle or required final
gates, and `--extended` for demonstrated multi-resolution risk.

Inspect the exact report and generated images. Check clipping, overlap, wrapping,
scrolling, fixed actions/status, readability, focus, and the affected themes at
supported 1080p. A passing geometry report alone does not prove usable interaction
or subjective clarity. Retain report/capture paths and runner/source/version
identity; never overwrite prior evidence or assume an old capture matches.
If geometry traversal of a still-open modal causes a later native Qt failure,
isolate the traversal in a separate capture process from the continuing
visible-control route. Record both results and keep the lifetime finding open;
screenshots alone are not an automated geometry pass, and a route that passes
without the traversal is not proof that the native failure is fixed.

For goal-led evidence, inspect the ordered start, decision, result, and recovery
captures as one journey. Confirm that a first-time user can identify the goal,
scope, current state, next action, and completion without implementation
vocabulary. Record component/geometry evidence separately from journey evidence.

## Finish one coherent review

Resolve in-scope defects and rerun only invalidated checks. Separate automated
behavior, inspected visual evidence, and unverified live/hardware/subjective
behavior in the handoff. If meaningful manual risk remains, provide one short
prioritized walkthrough with expected results; otherwise say no manual check is
useful. Screenshots and synthetic checks do not establish live-library acceptance.

This skill never grants data access, data mutation, publication, or commit
authority. Use the existing privacy, recovery, and review boundaries.
