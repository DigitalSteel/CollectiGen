# Dashboard workflow integration

Date: 2026-09-17. Owner: ongoing `UX-01` in [ROADMAP.md](ROADMAP.md).

Product fit: explain the collection → training → generation → Ingest cycle
and prioritize actionable library notices. Reuse canonical navigation,
`StatusActionPanel`, `DisclosureButton`, saved runtime snapshots and existing
review/recovery dispatch; no second job store, readiness authority or automatic
execution is introduced.

## Scope and coordination

The Training, Generation, Ingest/Dataset, Settings, Rules & Automation,
Tag Encyclopedia and Review task owners were contacted. Their primary workspace
routes remain stable. Dataset owns collection membership; Training owns package,
run and evaluation review; Generate owns image/video drafts, jobs and results;
verified outputs return through Ingest unreviewed with exact lineage. Runtime
availability and catalog awareness do not establish request readiness.

Generation confirms the user rejected Dashboard launch buttons duplicating the
sidebar. The guide is explanatory, not another navigation grid. Existing hidden
generation compatibility controls remain because retained integration tests and
callers still reference them; they are not exposed as new commands.

## Change-to-check map

| Owned paths | Behavior and consumers | Selected checks |
| --- | --- | --- |
| `qt_app/pages.py`, DashboardPage only | Notice ordering and keyboard order, runtime state/saved observation, optional diagnostics, lifecycle guide; shell signal consumers unchanged | `tests/test_dashboard.py`, `tests/test_swarm_runtime_ui.py`, existing Dashboard durable-job recovery test |
| `tests/test_dashboard.py` | Synthetic notice priority, disclosure state, runtime transitions and exact dispatch | Focused module in an isolated pytest process |
| `tools/dashboard_visual.py` | Synthetic empty, attention, ready, busy, offline and diagnostic layouts | Affected light/dark 1080p captures and visual inspection |
| This ledger, Dashboard section of `UI_AND_DATA_DESIGN.md`, scoped roadmap/changelog and shell navigation row | Scope, evidence, authority and consolidated acceptance boundary | Documentation audit, roadmap read-back, navigation validator and `git diff --check` |

Planner preview selected 196 modules because Dashboard shares `pages.py` with
Setup and the tool lives under `tools/`. Bounded source review justifies the
selected direct tests instead. No shared shell registration, theme, schema,
storage writer or execution contract changes, so the full application matrix,
live runtime work and release qualification are not triggered. No prior test
result is claimed as new evidence. Other task edits remain outside this scope.

## Consistency review

The mature Library status / Guided Tag Review panels remain the comparison.
One primary library action remains. Storage, related-update and vocabulary
notices precede optional review/runtime guidance; keyboard order follows that
presentation. Runtime repair/check/update controls stay beside the affected
connection. The existing shared disclosure reveals exact saved diagnostics
without sending a check. SwarmUI is explicitly scoped to image generation;
Training and video retain their own setup. Connection observations name their
saved/check-time authority even when the snapshot says Ready or Busy.

The workflow guide uses plain labels and wrapping text, with no buttons or
invented readiness counts. It explains that users may enter at any stage and
generation does not require first training a model. Runtime detail is rendered
as plain text, so diagnostic markup cannot become unintended links or styling.

## Evidence and remaining boundary

Fresh evidence:

- `tests/test_dashboard.py`: **21 passed**, including notice/keyboard order,
  retained disclosure choice, stale runtime-detail replacement, plain-text
  rendering, read-only disclosure and original recommendations/recovery.
- `tests/test_swarm_runtime_ui.py`: **37 passed**. The final layout adjustment
  only moved the disclosure within its action row and restored recovery-button
  alignment; it did not change the checked runtime routing or snapshot logic.
- `tests/test_generation_execution.py::test_dashboard_job_reopen_durable_recovery_and_normal_ingest`:
  **1 passed**, exercising retained job reopening, recovery and Ingest handoff.
- `tools/dashboard_visual.py --output .tmp/ui-review/dashboard-20260917-v2`:
  **10 captures, zero reported issues**. Final empty, attention, ready, workflow
  guide, busy-with-details and offline states cover light/dark at 1680 × 900
  content size within a 1080p display. Final screenshots were inspected for
  notice hierarchy, text wrapping, action alignment and disclosure readability.
  The exact `report.json` records app `0.99.0-alpha.1`, Git base
  `1576517df728f567203dca28380805a886b2353d`, runner hash
  `42d68070385145a492646c2747a083eeb59936b5f2e8091fc5d392d384ab1594`, source
  fingerprint and runtime identity. Concurrent unrelated task changes mean
  this is scoped Dashboard evidence, not a complete checkout certification.
- Documentation audit: four owned/affected documents, zero broken links or
  duplicate paragraphs. `git diff --cached --check` passes.
- Navigation validation: five references, 459 unique targets, zero errors.
  The first attempt correctly rejected this task's then-untracked ledger and
  Generation's new region references. The final run includes staged Dashboard
  files and explicitly names Generation's known new files for path/symbol
  validation only; it does not certify their implementation.

The initial new tests called a nonexistent `QtTestScope.own` method; they were
corrected to the actual scope-owned top-level widget lifecycle, then passed.
The first visual pass exposed a stretched recovery button and tight guide
headings; final captures retain the corrected alignment/spacing.

No application-version increment is needed for this local source commit; no
distributable checkpoint was requested. Other tasks' Setup, Generation, Review
and Encyclopedia work remains separately owned. No live library or Local Only
content was inspected. Live training/generation quality and normal-profile
acceptance are not established by these checks; `UX-01` stays open.

## Best steps for testing

One comprehension pass after restarting from the updated source:

1. On Dashboard, check that any pending storage/review notice is easy to find
   before optional guidance. Its action should open the existing review/setup.
2. Open Dashboard Help with F1 for the workspace guide, then use the sidebar to continue a saved Training
   or Generate workflow. Confirm that the distinction between Dataset
   collections, Training, Generate and unreviewed Ingest results is clear.
3. Expand and collapse Connection Details. Confirm that the saved check time
   and SwarmUI-only scope are clear, without interpreting Ready as permission
   to run Training, video or an unchecked generation request.

## User feedback: optional Tag actions and Help placement

The user reported that Review Tag Names and Review Last Tag Update looked
inconsistent and did not explain why they appeared. They also requested that
the bottom workflow guide move into Help. This supersedes the initial canvas
guide placement and detached recovery-button layout above, under the same
ongoing `UX-01` owner; no separate data or discovery change is needed.

The two optional notices now use the same `StatusActionPanel` and 260-pixel
action rail as Library status / Guided Tag Review. They share **Optional Tag
review and recovery**, which disappears when both sources are absent. Each
panel hides independently. **Review Tag Names…** explains its discovered-name
count and unsaved vocabulary decisions; names left for later may recur.
**View Tag Recovery…** explains that previous image Tag work has a saved
recovery record. It does not imply new pending work. Both retain their original
signals and confirmation/recovery owners, and rendering starts no work.

**How the workspaces fit together** is removed from the canvas and retained in
the existing Dashboard Help/F1 text, along with fuller explanations of both
optional notices. Shared Help routing is unchanged. The app-wide Help owner
was notified of the exact labels, routing and constraints.

Follow-up change-to-check map: DashboardPage-only presentation, direct tests,
existing visual harness and scoped documentation; no service/schema change.
The planner remains coarse (196 modules), so run only affected Dashboard and
onboarding notice checks. Fresh results: **22 Dashboard tests + 2 onboarding
notice tests pass**. Visibility transitions (neither/name-only/recovery-only/
both), action dispatch, shared layout, keyboard order and Help reopen pass.
An initial new test incorrectly required the same Help object after closing;
it now checks the existing create-on-reopen behavior and retained content.

Final evidence: `.tmp/ui-review/dashboard-tag-notices-20260917-v1/report.json`
records **14 captures, zero issues**, with application/runtime/source/runner
identity. Inspected combined and recovery-only panels plus Dashboard Help in
light/dark themes. No live data was read. Existing runtime/job behavior is
unchanged and retains the earlier focused evidence. The remaining user check
is subjective clarity of the optional reasons and Help placement after restart.

## User feedback: sidebar order and Generate icon

The sidebar now presents Dashboard, Ingest, Dataset, Review Center, Tag
Encyclopedia, Generate, Training, Rules & Automation, then Setup. This keeps
configuration destinations below the creation workspaces as requested. A
palette-aware wand with sparkles replaces Generate's image-frame glyph; Dataset
keeps its stacked images. Compact mode retains full tooltips and accessible names.

Product fit: improve navigation through existing workspaces, reusing the shared
navigation delegate/icon engine while preserving page, draft and recovery
identities. Change-to-check map: `main_window.py` navigation construction/mode
dispatch, `navigation_icons.py`, their direct navigation tests, and scoped docs.
No page content or execution changes. The planner selected 98 modules; bounded
consumer inspection selects navigation/design checks, workspace commands,
Training navigation, Generate page tests, and the required shell smoke pass.

Canonical `PAGE_NAMES` and stack indices remain unchanged. `PageNavigationList`
preserves existing `setCurrentRow/currentRow` workflow calls as canonical page
indices; Qt item/model rows remain visual positions. Shell dispatch consumes
`pageChanged`, not raw `currentRowChanged`. This compatibility boundary prevents
existing Setup/Training/Generate callers from silently opening another page.
Mouse and keyboard movement translate through each item's explicit page ID;
Setup's declined leave restores both the correct page and its visual selection.

Fresh verification: **8 navigation/design checks and 43 Training/Generate/
workspace-command checks pass**. A new test initially assumed Qt's first-item
click must emit a change even though showing the list selected it already; the
test now explicitly clears selection before exercising the complete route set.
No product fix or retry without changed input was needed for that test issue.

Visual evidence: `.tmp/ui-review/sidebar-order-20260917-v1/report.json` records
the **nine-page 1920 × 1040 smoke pass, zero layout issues**.
`.tmp/ui-review/sidebar-modes-20260917-v2/report.json` records **four light/dark,
expanded/compact captures, zero issues**, with source/runner/runtime identity.
The retained runner is `.tmp/sidebar_modes_visual.py`; exact native sidebar
captures were inspected for order and distinct Generate/Dataset glyphs.
The first supplementary capture used an offscreen runner without Windows fonts;
its unreadable labels invalidated that visual evidence. The corrected runner
loads and checks Segoe UI before rendering; the v2 captures supersede v1.
Documentation structure and the navigation ownership map validate without errors.
The existing changelog product-language check also passes after separating the
sidebar refinement into its own concise bullet (52 focused checks in total).
The Help task owns its separate concurrent guide extraction and was notified
of the new order. Other task edits are excluded from this local source change.
