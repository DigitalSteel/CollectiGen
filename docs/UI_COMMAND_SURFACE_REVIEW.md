# Application command surface review

Owner: ongoing `UX-01` in [ROADMAP.md](ROADMAP.md). This records the authorized
2026-09-15 implementation and evidence, not a separate backlog.

## Product fit

Make collection, image preparation, knowledge review and training/generation
handoffs easier to find through shared command presentation and offline search.
Reuse original controls/actions, SettingsNavigator and page context, preserving
selection, evidence, draft/save, confirmation, job and recovery authority.

## Accepted boundaries

### Complex windows and remaining command groups

The user authorized this extension on 2026-09-15 after the broad UI review.
Product fit: organize model setup, resolution work and reusable knowledge tools
through the shared ribbon while preserving exact selection, drafts, provider
consent, previews, execution and recovery in their existing owners.

- Models uses Local Models, Provider Evidence, Planning and Storage. Notes and
  Locations & Lineage remain local detail tabs; provider requests, registration,
  acquisition preview and cancellation remain next to their context.
- Resolution uses Inspect Dimensions, Resize Images, Policy, Automatic Resizing and Saved
  Versions. The result pane owns Ingest handoff and scoped Undo/Restore/Recover.
- Rules & Automation puts template discovery/building and Knowledge Pack
  import/export launchers in named ribbon groups. Selected-template editing,
  generation, policy review and recovery remain in the workbench.
- Tag Encyclopedia splits the mixed menu into discovery, relationships,
  maintenance, colors and saved views over the original dynamic actions.
- Review Center groups Reload Queue with Recheck Questions. Setup's Open Logs
  joins Help; feedback/export already have their single Help home, so the
  launcher-only Support & Diagnostics section retires.
- Short editors, duplicate comparison, training/generation confirmations and
  recovery dialogs retain their local transaction controls. Extra full ribbons
  for those reviewed surfaces are not planned in this milestone.

The reusable implementation and contributor rules are defined in
[Ribbon command placement and reuse](UI_AND_DATA_DESIGN.md#ribbon-command-placement-and-reuse).
Dialog command search reveals the owning section without executing commands;
it never imports the parent window's command registry.

### Shared shell

- A slim tab strip and one command row with labeled outline icons.
- The ribbon supplies the workspace title. Remove repeated large canvas titles
  and collapse empty headers while preserving context, actions, Help identity
  and footer status. Keep accessible names on the workspace containers.
  The title leads the command row on the left in bold, with a slim vertical
  divider separating it from the clickable commands.
- Primary start/finish actions remain on the main canvas:
  Prepare Images, Move, primary review starters, New Tag/Category, and
  training/generation execution starts retain visible workflow locations.
  A later user refinement moves the planning launchers into **Training** and
  **Generate**, replacing the two large Dataset goal panels. Training uses slim
  dividers between plan/draft, caption and concept commands. **Resume Training
  Draft** and **Manage Concepts** clarify purpose; routine actions remain
  visible. Tooltips and Help retain exact scope and planning guidance. Existing
  planners still own selection review, confirmation and execution.
- User review refinement: **Add Images…** belongs to Ingest's **Import** group,
  alongside external evidence, with no duplicate header or primary-search home.
  Both file/folder choices retain their original handlers and transfer previews.
- Ingest and Dataset consolidate stage, search and applicable detail/Resolution
  selectors in **Search & Filters** above the gallery. The original controls
  remain the state authorities; active chips remove individual refinements.
  **Clear All Filters** preserves the current stage and selection. Only
  **Review Resolution…** remains in the **Resolution** ribbon group, using the
  original scope provider and dialog. Choosing **All resolutions** clears only
  resolution. This supersedes the earlier resolution-filter ribbon placement.
- A moved supporting command loses its old visible primary home. Its original
  handler/state remains the authority. Search/keyboard/context shortcuts are
  alternate routes to that command, not independent settings or behavior.
- Narrow windows retain all supporting commands in a named overflow menu;
  labels are not clipped and the command row does not become a tall ribbon.
- Related settings remain together. No generic Advanced dumping ground is
  warranted by this audit. Existing expert disclosures remain under their
  model/policy/operation and are reachable by settings search.
- Search uses only registered UI labels, sections and explicit keywords.
  Exact/prefix/token matches precede conservative typo matches; current context
  breaks comparable ties. Results show the owner and unavailable-state reason.
  Search never reads library content, writes settings or starts work on typing.
  Unopened settings workspaces are materialized only after an explicit route.
  Every nonempty query offers those unopened workspaces as clearly labeled
  search routes, then carries the query into their exact settings results.
  Primary actions in an inactive workflow remain listed with their prerequisite
  explanation; discovery does not start work or change workflow scope.
- Scope-sensitive Save/Cancel, readiness, confirmation, progress/cancellation,
  result handoff and recovery controls remain beside their transaction.

## Change-to-check map

| Owned boundary | Changed behavior | Checks |
| --- | --- | --- |
| `core/command_search.py` | Bounded pure ranking | Exact, prefix, typo, Unicode, context, no-match, limits |
| `qt_app/command_bar.py`, icons | Shared row, overflow, palette and source dispatch | State/checked parity, disabled recheck, one dispatch, keyboard, no typing writes, overflow coverage |
| `qt_app/workspace_commands.py`, secondary registrations, main window, theme | Shared shell and single command homes | Seven-workspace inventory, primary retention, removed duplicates, lazy-page preservation, settings reveal, 1080p shell and themes |
| Settings navigation | Fuzzy reveal search reuses existing targets | Existing Setup/Automation exact-control, draft and no-job tests |
| Model workspace | Local provider-evidence grouping | Original controls/handlers retained and focused model UI checks |
| Shared Help header | One menu/F1 route, local dialog Help retained | Routing, reopen, section Help and visual structure |
| Tooltip filter (`BUG-231`) | Propagate unhandled layout events without redundant QObject conversion | Reproduced layout-wrapper input, existing tooltip behavior, Setup pending dialogs and full visual revalidation |
| Contracts/changelog/this ledger | Approved scope and evidence | Documentation audit, diff check |

The planner's coarse shell/core selection is reviewed against these boundaries.
Pure matcher/icon evidence remains valid when shell bindings change. Final
cross-application visual coverage is warranted by shared command chrome; release,
packaging, model execution and live user-data mutation are not part of this task.

## Audit and command ownership

| Surface | Primary/local controls retained | Supporting commands and disposition |
| --- | --- | --- |
| Dashboard | Goal cards, next action, setup/recovery notices | Shared library/support commands; no duplicate ribbon copies of cards |
| Ingest | Preparation, selection/filter/paging, Move and Undo | Add Images and evidence import share Import; scan and summary presentation also move from header to ribbon |
| Dataset | Gallery and inspector, scope, image preparation and completion | Training/Generate planner launchers, grouped plan/draft/caption/concept tools, maintenance/evidence import and summary presentation live in the ribbon |
| Review Center | Conflict/safe-review starters, queue filter/pager, decisions and saves | Reload Queue and Recheck Questions share Review with distinct semantics |
| Tag Encyclopedia | New Tag/Category, search/filter, record editor and staged decisions | History plus grouped discovery, relationships, maintenance, colors and saved views resolve original dynamic menus |
| Rules & Automation | Rule/table operations, related policy controls, Save/Restore | Settings, Templates and Knowledge Packs provide supporting launchers; search reveals exact existing settings |
| Setup | Canonical sections, table actions, model/machine controls, pending saves | Open Logs and existing feedback commands share Help; launcher-only support section retires |
| Universal image editor | Image/queue identity, local review, Save/Cancel/Undo and Save and Next | Retain transactional layout; no global ribbon in modal editor |
| Model workspace | Model scope, acquisition preview/confirmation, attach/evidence actions | Local ribbon sections replace top-level navigation and mixed supporting rows |
| Training/generation planners | Plan/selection/resource identity, preparation/submission, results and recovery | Keep plan-local expert settings and progression together; no new global controls or executable support |
| Resolution | Exact image scope, version creation, result ingest and Undo/Restore | Local ribbon selects resize, policy, automatic and saved-version panes; supporting choices/history use original handlers |
| Other recovery dialogs | Exact selection, confirmation, progress and recovery | Retain local transaction controls |

Qt's `&&` is an escaped literal ampersand, not legacy display text. Do not
rewrite it as a formatting defect. Existing `BUG-224` preparation/move,
`BUG-045` queue semantics and `BUG-002` inspector discoverability remain
applicable. Inspect Image retains its narrow-layout/accessibility purpose.

## Verification ledger

### Complex-window extension — 2026-09-15

The extension is implemented and the user authorized its local commit together
with the filter and resolution refinements below. Ongoing `UX-01` remains open;
distribution and personal workflow acceptance are not claimed.

| Owned boundary | Verification and result |
| --- | --- |
| Shared `CommandBar` / dialog controller / icons | Explicit group ordering and literal ampersands; reveal-only local search; disabled-source and original-parent gates; busy locking; narrow overflow; no duplicate dispatch |
| Models and Resolution dialogs | Existing model/provider and resize workflow tests plus section/content agreement, visible busy cancellation, preserved folder drafts, exact result scope and separate resize-preview/results text |
| Secondary registrations, Setup/Automation/Review handoffs | One command home, fresh dynamic Knowledge actions, retired launcher-only sections, settings search deduplication and pending-navigation guard |
| Rules, roadmap, guide and task instructions | Documentation audit passed for eight owned documents; instruction/routing checks and `git diff --check` passed |
| Public source and test routing | New shared-controller tests are allowlisted and included in the shell suite; the synthetic dialog runner has explicit impact routing |

The reviewed conservative planner selected 189 modules because these paths
touch broad shell, knowledge, automation and setup rules. The actual changes
affect presentation/dispatch, with no new storage, provider, resize or training
implementation. The focused inventory is **231 tests across ten modules**,
covered by passing targeted runs and retained unaffected results, not a single
231-test or whole-application run:
`test_dialog_commands`, `test_command_bar`, `test_command_icons`,
`test_secondary_workspace_commands`, `test_workspace_commands`,
`test_setup_polish`, `test_settings_navigation`, `test_roadmap_slice`,
`test_model_workspace_ui` and `test_resolution_dialog`.

The initial integrated command/Setup pass had 184 passing tests in 121.82s.
Later focused runs verified added dynamic-menu/deep-link tests, literal labels,
busy gates, final dialog search and separated result content. Final Models
checks passed 18 tests; Resolution passed four. Shared search/command checks
and instruction/settings checks were rerun only for their changed boundaries.
No test failure remains in the selected evidence.

Final visual evidence is **55 synthetic captures with zero detected layout
issues**, with representative images also inspected:

- `logs/qt_ui_visuals/dialog-ribbons-20260915-v4/report.json`: 13 dialog views,
  all four sections of each window, populated local model and saved-version
  states, local search, light/dark/color-blind examples and narrow widths.
- `logs/qt_ui_visuals/ribbon-extension-main-20260915/report.json`: 35 command
  group/search/overflow views, including all changed main-page groups.
- `logs/qt_ui_visuals/ribbon-extension-smoke-20260915/report.json`: seven
  supported-1080p main pages.

Each report retains its exact inventory, version, runner hash and source
fingerprint. Final dialog refinements supersede earlier dialog captures;
main-page layout evidence remains applicable because subsequent owned changes
were dialog-only or guarded reveal routing with focused tests. At the dialog
runner's 800/900 logical widths all current commands fit; it records that no
overflow was needed, while shared tests and the main runner exercise overflow.
These checks do not claim real provider requests, model execution, live-library
mutation, a fresh package, or personal workflow acceptance.

Concurrent SwarmUI work appeared in `core/paths.py`, `core/swarm_runtime.py`,
`qt_app/main_window.py`, `qt_app/swarm_runtime_widget.py`, its tests and
generation documentation, including unrelated hunks in `qt_app/pages.py` and
`docs/ROADMAP.md`. Preserve those changes; this ledger does not qualify them.
The user subsequently authorized including the extension in the local UI commit.
The optional walkthrough below remains available; no manual pass is claimed.

### Earlier shell checkpoint

- Training/Generate integration: bindings, scope tooltips, compact Dataset
  capture expectations and shared section separators changed. The planner's
  211-module projection is broader than this UI routing change. Select command,
  workspace and icon checks, existing training scope/cancellation checks,
  generation handoff checks, and populated Dataset plus command-bar captures.
  Reuse prior engine/model/privacy/recovery evidence; this adds no processing.
  Thirty-seven affected checks passed: 11 workspace, 10 command, 3 icon,
  6 training scope/cancellation and 7 generation-workflow cases. One initial
  test assertion was narrowed to the retired planner routes because the
  separate Prepare Images discovery route must remain available.
  Populated Dataset: 13 views, zero issues, exit 0 in
  `logs/qt_ui_visuals/20260915T170131212943Z-40284-f3712d0f/report.json`.
  Ribbon/themes/overflow: 33 captures, zero issues, exit 0 in
  `logs/qt_ui_visuals/20260915T170224674800Z-41312-64dd6a4b/report.json`.
  Training and selected-generation captures were visually inspected. These
  focused checks supersede the prior goal-panel layout assertions; no new
  whole-suite or full 190-view run is claimed. The user authorized this
  refinement's local milestone commit; packaging and release remain separate.

- Left-aligned ribbon title refinement: shared row ordering, bold title styling
  and a palette-aware divider replace the former right-hand context label.
  Overflow accounting includes the title and divider. The planner's 59-module
  shell selection is broader than this presentation change; use the 10 existing
  command tests (passed) and the focused command-surface visual gate. No command
  handler or workflow changes; prior functional evidence remains applicable.
  The visual gate passed 32 captures with zero layout issues and exit 0:
  `logs/qt_ui_visuals/20260915T164945165208Z-46296-e20778a9/report.json`.
  The Dashboard capture was also visually inspected for title/divider spacing.

- Resolution ribbon refinement: selected checks cover `resolution_filter`,
  command rendering/icons and workspace registrations (menu state/counts,
  active filter indicator, single command homes and original review scope).
  The planner's 65-module resolution/shell selection is broader than this
  presentation adjustment. Existing pixel, policy, privacy and recovery behavior
  is unchanged; prior evidence for those boundaries is reused. The focused
  command-bar visual gate adds both Resolution tabs and active-filter states
  with the Resolution and Home tabs selected. Concurrent folder-settings edits
  in other files are outside this change and remain intact.
  Thirty affected tests passed across the filter, command, icon and workspace
  modules. The first workspace assertion assumed an empty Dataset's gallery
  was visible; the corrected test respects its existing no-library visibility
  guard and verifies the indicator within the gallery. The final visual gate
  passed **32 captures, zero layout issues**, exit 0, in
  `logs/qt_ui_visuals/20260915T163859794085Z-57444-c5f01566/report.json`.
  These captures use synthetic empty workspaces; populated-gallery behavior
  retains the earlier matrix evidence and filter-path tests. An initial capture
  run failed because the new helper split an existing function; the runner was
  corrected before the passing run. No application fix was attributed to it.

- Repeated workspace-title refinement: all seven workspace titles are hidden;
  empty headers collapse while context, actions, accessible workspace names,
  Help identity and footer status remain available. Fresh separate processes
  passed 13 design-language, 8 workspace-command and 22 footer tests. The
  refreshed visual gate passed **26/26 captures, zero layout issues**, exit 0:
  `logs/qt_ui_visuals/20260915T161715706105Z-34044-12f27ed9/report.json`.
  Dashboard and Review Center captures were visually inspected. Prior full
  matrix evidence below applies to unaffected workflows.
  A combined run of those three test modules stopped with a native Windows
  access violation while constructing Review Center's search completer after
  the design-language tests. The isolated modules passed without a source
  correction; the combined-run failure remains unresolved and is not evidence
  of a passing combined suite or attributed to the separate `BUG-231` fix.

- Add Images review refinement: original file/folder handler and single Import
  home check passed; reveal-only primary discovery passed using Review's
  visible starter (empty Ingest correctly hides preparation). The refreshed
  command-surface gate passed 26/26 with zero issues in
  `logs/qt_ui_visuals/20260915T161117942383Z-55328-074e9d96/report.json`.
  Prior full-matrix evidence below remains valid for unaffected workflows.

- Initial search/settings slice: 13 tests passed, including exact Setup
  advanced-control reveal and Automation draft/no-job preservation.
- Icons: 3 focused rendering/disabled/fallback/label-association tests passed.
- Secondary registration and model grouping: 17 focused tests passed.
- Shell/navigation/footer/Dashboard/training integration batch: 89 passed
  (`test_design_language`, `test_navigation_icons`, `test_status_footer`,
  `test_dashboard`, `test_workspace_commands`, `test_training_candidate_plan_ui`).
  Later command changes are covered by the focused command/workspace batch.
- Final command/workspace batch: 15 passed, including parent-state revalidation,
  original menu dispatch, keyboard search, lazy settings query continuation,
  exact target reveal, and primary action discovery without starting work.
- Ingest move/context/layout module: 8 passed. Its previous wide-summary
  assertion raced the resize timer and contradicted the current responsive
  contract. The fixture now settles layout and checks both wide and narrow.
- Summary-toggle semantics: the existing checked-when-hidden source retains
  its visibility behavior. A user review refinement now names the next action:
  **Show Summary** when hidden and **Hide Summary** when visible. This improves
  gallery control clarity through the shared command component without changing
  selection, saved visibility preferences or workflow authority.
  Verification scope: command label refresh, overflow text/accessibility and
  both workspace toggles/search routes. The planner selects 58 shell modules;
  this text/state change uses the directly affected command and workspace
  checks and reuses previous layout evidence for unchanged geometry.
  All 12 affected checks passed: 11 in the initial focused run, and the overflow
  check on retry after constraining its fixture so the shorter label remains
  in overflow. Both workspaces retain visibility state after toggling twice;
  button labels, accessible names and command-search labels agree.
- Test inventory tooling: 18 passed (`tests/test_testing_tools.py`).
- Final guide-location wording: 2 Help/header checks passed. Active README,
  user guide and affected contracts now name Organize, Import and Prepare.
- `BUG-231`: 17 tooltip/Setup pending-dialog checks passed. The earlier full
  run stopped after 149 captures with a reproduced layout-wrapper conversion
  error; its report is retained as failed and is not full-matrix evidence.
- Current Dataset goal/ownership assertions: 4 focused tests passed.
- Final command-surface visual gate: **26/26 captures, zero layout issues** in
  `logs/qt_ui_visuals/20260915T154520331969Z-39904-5c45108f/report.json`.
  Source and runner fingerprints match at start/end. At 1024 px, the four
  shortened Dataset Organize commands all fit; the unit gate separately proves
  complete, disjoint overflow at 390 px. Representative final command and
  search captures were also visually inspected.
- Earlier Help-only seven-page capture is superseded by the ribbon visual gate.
- Full integrated visual matrix: **190/190 captures, zero layout issues**, no
  missing/unexpected views; process exit 0, 370.61 seconds. Evidence:
  `logs/qt_ui_visuals/ribbon-full-20260915-verified/report.json`.
  This final run includes Setup's previously failing pending-change dialogs.
- Documentation audit (11 active documents), bug-status audit and tracked/
  untracked whitespace checks passed. Focused tests plus the two visual gates
  provide the affected-boundary evidence; this is not a whole pytest-suite claim.
- The user authorized the local UI milestone commit after the refinements
  above. Stage only UI-owned paths/hunks, preserving concurrent folder-location
  work. Keep application version `0.99.0-alpha.1`: this is a source task commit,
  not a new versioned distributable. No package or publication is included.

The initial Help-only test run found a pre-existing overlong Unreleased
resolution note. The authorized application-wide concision pass shortened it
without dropping capabilities or qualification limits. Full visual assertions
also predated the existing selected-image Resize command and the Dataset goal
tabs. Their expectations are reconciled against current controls and handlers;
the selected-image scope and single command home requirements are retained.

## Best steps for testing

Use the development checkout's `Start_CollectiGen.bat`. This is a source review,
not an update to an already extracted alpha package.

1. **Models:** visit Local Models, Provider Evidence, Planning and Storage.
   Confirm Notes/Lineage remain local, the attachment target is clear, and
   switching sections preserves your selection and draft notes. Provider
   consent and download preview must remain explicit. No download is needed
   for this review.
2. **Resolution:** open Review Resolution from Ingest or Dataset with a small
   selection. Check Inspect Dimensions, Resize Images, Policy, Automatic Resizing and Saved
   Versions. Scope and draft targets should survive switching; preview and
   saved-result text stay separate. Preview/Create and recovery remain with
   their affected content. No new resize or recovery write is required merely
   to judge the layout.
3. **Discovery and remaining pages:** use Ctrl+K in both dialogs; opening a
   search result should reveal a command without running it. Find Templates
   and Knowledge Packs in Automation, grouped Knowledge/View tools, Review's
   Reload/Recheck choices, and Setup's logs/feedback under Help. Try your normal
   window width and report missing, duplicated or awkward controls together.

Automated synthetic checks cannot settle personal workflow fit, real display
scaling or unfamiliar-user discoverability. Ongoing `UX-01` remains open.
Earlier shell/planning commits had their own authorization. The user authorized
the complex-window extension and filter/resolution refinements as a local
milestone commit. No package or publication is included.

## Resolution workflow review

The user reported that the combined resolution window was hard to parse and
approved making its workflow easier to follow. Disposition: extend ongoing
`UX-01` at the existing `AI-02` presentation boundary. Reuse the shared dialog,
job coordinator and derivative service; preserve exact scope, preview authority,
original protection, opt-in permissions, Ingest review and recovery.

The 2026-09-16 user-approved refinement separates the windows by purpose.
**Review Image Dimensions** shows read-only results and one direct **Continue
to Resize…** footer action. **Resize Images** contains options, exact preview,
creation and Saved Versions. **Resolution Policy & Automatic Resizing**, opened
from Rules & Automation, contains only those reusable settings. Inspection has
no ribbon; the other windows register only their own commands and sections.
Each form carries its scope, effects and actions without duplicate summary rows
or Show Next Step buttons. Back to Dimensions and reopening retain the manual
resize draft; busy controls, Escape cancellation and Ingest forwarding preserve
the existing job, data and recovery boundaries. Explicit AI model choice and
loading verified manual history remain available in automation settings.
Manual resize now presents Lanczos, ESRGAN and unavailable generative resizing
as three explicit choices. Model selection and file selection have a single
visible home beside the AI model field, with Get Upscaler Models and
read-only Check Model & Runtime actions; they are no longer detached ribbon
commands. Get Upscaler Models also opens from Setup AI Models, the upscaler picker,
and Models' Local Models ribbon. One shared catalog presents task guidance,
source terms, download review, installed/runtime state and existing-file reuse;
it reuses the existing acquisition/registration services and explicit consent.

The consolidated manual review should check the shared gallery filter section,
then open Review Resolution with a small selection: inspect dimensions, move
to the resize window, inspect a preview, and return without losing draft
options. Judging this layout does not require a new resize or recovery write.
Focused synthetic checks and affected visual evidence are recorded with this
implementation handoff. `UX-01` and the prior `AI-02` user acceptance remain open.

### Filter and resolution verification — 2026-09-15

Owned boundary: `gallery_filters.py`, the Ingest/Dataset presentation and
filename-query projection, resolution ribbon binding, `resolution_dialog.py`,
focused tests and visual runners. Existing dirty work was preserved; the
concurrent Ingest-count commit `3107ad16` was not authored by this task.
No core image processing, policy persistence, recovery service or real user
image data changed. The user authorized a local commit, including the shared
ribbon prerequisites. No package or publication is included.

The conservative planner selected 214 modules across three broad suites.
Dependency review bounded execution to filter/search, stage/projection,
selection, command binding, resolution preview/execution/recovery/handoff,
affected visual states and the shared seven-page smoke gate.

| Evidence | Result and validity |
| --- | --- |
| Initial filter/command/preparation regression run | 136 passed, two failed due to the moved Review Resolution source being hidden before binding; corrected and covered by the subsequent 15-test command/filter pass |
| Integrated filter, command, projection, stage, search and resolution modules | 101 passed; unchanged projection/selection/backend evidence reused after final presentation adjustments |
| Final gallery and Ingest-progress modules | 24 passed after late-visibility and bounded active-chip fixes |
| Final resolution dialog/workflow modules | Six passed, exit 0; includes actual synthetic preview/create, undo/restore and Ingest handoff. Earlier quiet runs completed assertions but exited without a summary; adopting the repository's bounded Qt lifecycle fixture produced clean completion |
| [Gallery report](../.tmp/filter-visual-final/report.json) | 12 synthetic desktop/narrow captures, zero reported issues |
| [Resolution/dialog report](../.tmp/resolution-visual-scroll-final/report.json) | 15 synthetic captures, zero reported issues; expanded AI/manual/advanced controls fit the requested height, and Create remains reachable by scrolling |
| [Seven-page smoke report](../.tmp/filter-resolution-smoke/report.json) | Seven synthetic 1080p captures, zero reported issues |

Final visuals cover 34 views. This is focused regression evidence, not a full
application-suite, real-model execution or packaged-build qualification. The
remaining product-acceptance check is the consolidated user walkthrough above,
which does not block the explicitly authorized source commit. Later test-only
fixture cleanup does not invalidate unchanged application-layout captures.

Commit preflight: the six-document audit passed with no broken links or duplicate
paragraphs. The checkpoint planner recorded a blocked routing result in
`.tmp/test-checkpoints/23c00a115149/report.json`: the separately committed
`tests/test_swarm_runtime.py` is not assigned to a domain suite. This is a test
routing limitation outside the UI diff, not a failing UI test. The focused
evidence above and the prerequisite ribbon ledger remain the commit evidence;
no complete checkpoint-suite pass is claimed.
