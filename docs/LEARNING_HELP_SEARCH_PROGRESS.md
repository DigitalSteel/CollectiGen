# LRN-01C — Delayed local Help search progress

Frozen 2026-10-29 UTC. Parent: [LRN-01](ROADMAP.md). Implement/Evaluate,
source candidate; current roadmap chat owns this bounded outcome. The prior
LRN-01B milestone is complete; no competing active CollectiGen owner was shown
by the compact chat inventory and the shared index was empty at entry.

## Reuse and frozen boundary

`LearningHelpSearchDialog` already owns one AsyncCallTask, cancellation, stale
delivery and physical Close drain. `WindowJobProgress` requires coordinated
manager jobs and cannot directly own this existing AsyncCallTask. Reuse its
stock `IndeterminateActivityBar`, a Qt monotonic elapsed timer and the existing
poll callback for presentation only. Do not add another worker or job owner.

Publish phase and actual guide scope before dispatch. Show elapsed time and
unknown-total activity during work, cancellation and Close drain; never show a
fake percentage. A newer query must not mislabel the older draining task.
Keep existing query/result/original-guide authority, retry and Close semantics.

Frozen checks: deliberately delayed shared-Help component search in both themes;
responsive input/painting; elapsed advance and stock activity motion (or stock
reduced-motion behavior); cancel while physically held; cancellation drain;
failed search and visible retry; successful completion and original reading;
Close while physically held then ordinary retirement. Capture the affected
states at 880×650 logical pixels and pin source/test/artifact identities.
Retain exact guarded forward/inverse patch recovery. Run existing Help search,
catalog and LRN-01B direct consumers. No full-suite or root entry is needed for
this dialog-local correction; planner shell fallback does not broaden authority.

Owned: this document, exact new test, guarded source delta and narrow
roadmap/journey/navigation/changelog documentation. Existing untracked source
and unrelated work are not adopted. No C3A work, retained-fixture read/write,
new probe, Root/Reader trial, live library, Local Only, download or deployment.
Version/export/package qualification stays separate from a guarded candidate.

Product fit: make offline guidance search understandable while it waits or
stops, preserving read-only content and the original cancellation/recovery owner.

## Results and next action

Frozen source-candidate outcome passed. Exact source/test identities and guarded
recovery are in [the source receipt](patches/LRN-01C-source-review.json) and
[the owned delta](patches/LRN-01C-help-progress.patch). The preimage equals the
LRN-01B candidate; scratch forward/inverse application verifies exact bytes.
The entire existing untracked search implementation is not staged or adopted.

Final project-interpreter runs:

- `pytest -q tests/test_learning_help_progress_ui.py tests/test_learning_help_provenance_ui.py tests/test_learning_help_search_ui.py tests/test_learning_help_catalog.py`:
  **21 passed in 16.46 s**, `accepted-1x.xml`.
- The new progress module at `QT_SCALE_FACTOR=1.5`: **3 passed**,
  `accepted-150.xml`. These overlap the first run; do not sum as unique cases.
- 28 inspected current captures at 880×650 logical pixels in both themes,
  actual offscreen ratios 1.0 and 1.5. All geometry issue lists are empty.
  Evidence is under `.tmp/lrn01c-help-progress/accepted-1x/` and `accepted-150/`.
- Existing navigation baseline debt remains; no added semantic diagnostics
  against the retained LRN-01B result with exact owned/untracked allowances.

The delayed route uses the actual shared Help footer, a held original search
worker, real monotonic elapsed advance to at least 1 s, responsive input/painting
and stock activity behavior. Cancel keeps activity visible until the held task
physically exits. Failure keeps the query and original guide; visible Search
retries successfully, opens the original content and returns with selection and
provenance intact. Ordinary Close remains visible while held, then retires after
release. A separate replacement test proves that old scope persists through
physical retirement, stale results do not appear and only the next actual task
uses the newly selected guide scope. No private completion callback substitutes
for the visible route. Tests release their own synthetic gates in finalizers.

Initial passes/captures are retained. Heuristic review prompted two owned copy
corrections: remove redundant Searching text in favor of an explicit Cancel/query
choice, and distinguish stopping the current task from stopping a prior task
for a requested replacement. Final runs above follow those source changes.
No failed source check was hidden or retried unchanged.

## New User Workflow Test

Coordinator heuristic review, not a novice study or independent reviewer. Reuse
UI design sections Design from the user's job and authority, States/accessibility/
layout, Shared component rule and Consistency review. Closest mature presentation:
WindowJobProgress uses the same stock indeterminate activity and elapsed scope,
while the original ContextHelpDialog retains read-only topic/search navigation.

Reviewed every start, search, cancel-drain, cancelled, unavailable, completed and
Close-drain capture in both themes/scales; full-size stopping/Close images were
also inspected. Purpose and next action remain local read-only search; phase,
guide scope and elapsed time explain the wait. The unknown-total bar is activity,
not measured completion. Cancel/query controls stay beside the request; Open
Guide remains a separate deliberate read action beside Close. Stopping explains
physical cleanup after logical cancellation; Close explicitly waits and disables
query/search decisions. Completion hides activity, names selection/Open Guide,
and preserves the original instructions. Unavailability offers explicit retry
without automatic work, lost query or invented results.

Visual-clutter finding: the additional label/bar appear only during work; idle
search stays compact. Feedback is adjacent to status/results; both themes keep
query, results, excerpt and fixed footer reachable, with no clipping/overlap in
reviewed captures. The optional Guide Details stays secondary. Stock reduced-
motion policy is reused; the test checks whichever animation policy the actual
style exposes. No separate physical display/reduced-motion configuration is
claimed. Keyboard original-guide/provenance consumers pass alongside this route.

The broader journey receipt intentionally remains partial for normal-root/F1,
CJK/font and package states. The delayed-phase fields now carry actual captured
phase/scope/activity/elapsed and passing test pins; the review validator must not
upgrade that into those unexecuted states. Source/component review of this change
passed its frozen criteria, while the Learning Library parent remains open.

## Selection record, publication boundary and next action

App update check: 26.1023.51421/build22530 reported up to date. Compact read-only
chat inventory showed this roadmap chat active and no second active CollectiGen
chat in its returned list. HEAD at entry was 15831a68 with empty index. Current
queue check retained FLOW-01B1S's recovered-source hold, SUITE-07B's no-probe
original-entry hold and SUITE-08C's same-owner relay blocker (`selection.txt`).
LRN-01B was completed; LRN-01C was the ready independent headline, with no native
technical dependency. C3A's exact hold and retained fixtures were not reopened.

No normal installation, package, source export/push or public CI is claimed:
private/mixed full-source closure remains unresolved, so this guarded delta
cannot be promoted by adopting all existing untracked code. No version bump is
appropriate for a guarded source candidate that is not a runnable distribution.
No manual testing is requested before that promotion boundary is ready.

Next narrow action: **LRN-01D**, a finite plan for the first reviewed offline
instructional topic cohort using the existing immutable topic/Help owners.
Current per-guide author/reviewer/license/date values are explicitly unrecorded;
freeze exact evidence and unknown dispositions before any content publication.
Full `find-local-workspace-help` acceptance remains partial under normal-entry,
font/script and package limits; do not reinterpret component evidence as release
or human acceptance. Use the existing UI design and New User Workflow review.
