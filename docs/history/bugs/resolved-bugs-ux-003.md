# resolved-bugs-ux-003 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="bug-142-history"></a>
<!-- collectigen-history:start bug:BUG-142 -->
### BUG-142 — Guided Tag Review exposes a dense decision workspace before a queue exists

- **Reported:** 2026-08-27 during first-alpha workflow review.
- **Area:** Guided Tag Review progressive disclosure, supported-1080p layout,
  and decision hierarchy.
- **Severity:** Medium; no Image Knowledge is changed incorrectly, but the empty
  dialog presents unrelated controls without explaining the intended sequence,
  and its known-value count can overlap the table under constrained layout.
- **Status:** Resolved
- **Observed:** The dialog eagerly loaded hundreds of known values and displayed
  proposed findings, identity type, six decisions, navigation, and an empty
  image panel before the user built a queue. The known-value count was placed
  below the expanding table, allowing it to paint across rows when compressed.
- **Expected:** Teach one sequence—choose a topic and scope, build a read-only
  queue, then review one image and record one decision. Hide the decision
  workspace until an item exists, keep counts above the data they describe, and
  distinguish primary outcomes from secondary repair or navigation actions.
- **Resolution:** The initial state is now one centered queue-building prompt.
  Known values load only for an active item; the review workspace replaces the
  prompt when the queue is ready; a rebuild hides stale controls; empty and
  completed queues have distinct messages; and the decision and secondary
  action rows have separate hierarchy. The known-value count is above its
  bounded result table.
- **Roadmap owner:** Completed `REV-03` guided review under the ongoing `UX-01`
  interaction and supported-1080p contract.
- **Verification:** The focused Qt regression proves the empty progressive-
  disclosure state, lazy known-value population, active-item transition,
  proposed-choice behavior, count-before-table layout, decision persistence,
  and Undo recovery.


<!-- collectigen-history:end bug:BUG-142 -->

<a id="bug-149-history"></a>
<!-- collectigen-history:start bug:BUG-149 -->
### BUG-149 — Guided Setup final Review still offers skip and continue-later actions

- **Reported:** 2026-08-28 during first-alpha Guided Setup review.
- **Area:** First-run final action hierarchy, resumable checkpoints, and
  completion semantics.
- **Severity:** Low; progress remains recoverable and no user data is at risk,
  but the last step presents three competing ways to leave after every choice
  has already been summarized.
- **Status:** Resolved
- **Observed:** Step 5 showed **Skip for Now**, **Save and Continue Later**,
  **Back**, and **Finish** together. The two resumable actions are useful while
  choices remain in progress, but on the final Review they make it unclear
  whether setup should be completed, deferred, or marked skipped.
- **Expected:** Final Review has one completion path: **Finish**. Keep **Back**
  for revisions and Feedback for reporting a problem. Hide skip and
  continue-later only on Review, restore them when navigating back to Steps
  1–4, and preserve close-window recovery without adding another visible
  completion choice.
- **Resolution:** Guided Setup now derives the action row from the current step.
  Step 5 shows Feedback, Back, and Finish; all earlier steps retain Skip for Now
  and Save and Continue Later. The durable status and checkpoint behavior are
  unchanged.
- **Roadmap owner:** Completed `ONB-01` under the ongoing `UX-01` progressive-
  disclosure and clear-action-hierarchy contract.
- **Verification:** Focused Qt coverage checks the exact final action set,
  Finish label, Back availability, Feedback visibility, and restoration of both
  resumable actions on Step 4. The supported-1080p onboarding visual captures
  the populated final Review state. All 258 affected onboarding, library,
  Setup, component, documentation, and versioning checks pass; the nine-view
  supported-1080p report has zero layout issues in
  `logs/qt_ui_visuals/20260828T173352454587Z-12248-84c714a6/report.json`.


<!-- collectigen-history:end bug:BUG-149 -->

<a id="bug-150-history"></a>
<!-- collectigen-history:start bug:BUG-150 -->
### BUG-150 — Dashboard presents current library status as a recommended action

- **Reported:** 2026-08-28 during first-alpha startup review.
- **Area:** Dashboard library state, background opening/checking activity, and
  contextual next-step hierarchy.
- **Severity:** Low; the status and button behavior are accurate, but the
  section heading assigns the wrong meaning to normal application state.
- **Status:** Resolved
- **Observed:** Dashboard placed a **Library view** status card beneath
  **Recommended action**. During initial Image Knowledge preparation the card
  reported **Checking libraries** and its disabled button said **Opening
  Libraries…**; no user decision was available, so calling the section a
  recommendation was misleading.
- **Expected:** Treat opening, checking, cached, unavailable, partial, and ready
  library information as current status. Name the included-library subject and
  keep a contextual action beside it only when a next step exists. Do not imply
  that ordinary background work or an existing library view is itself a
  recommendation.
- **Resolution:** The container is now **Library status** and its card subject is
  **Included libraries**. Existing state precedence, progress copy, cached
  browsing, recovery, and next-step routing are unchanged. Dashboard Help and
  accessibility descriptions now describe library state plus an available next
  step instead of an unconditional recommendation.
- **Roadmap owner:** Ongoing `UX-01`, retaining the `PERF-03` background-library
  availability and truthful-progress contract.
- **Verification:** Dashboard regressions cover the revised visible and
  accessible hierarchy across empty, configured, checking, cached, cancelled,
  failed, partial, empty-library, pending-review, and ready states. The focused
  dark supported-1080p design-language capture reproduces the checking state
  with zero layout issues in
  `logs/qt_ui_visuals/20260828T175400510082Z-41196-c0c7a288/report.json`.


<!-- collectigen-history:end bug:BUG-150 -->

