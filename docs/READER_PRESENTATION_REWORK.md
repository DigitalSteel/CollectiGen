# Reader presentation rework

User feedback, 2026-10-27 America/New_York: the Reader/setup UI feels busy and
needs a cleaner modern hierarchy and clearer progress. This is a presentation
request, not authority to relax enrollment, compatibility, Close or recovery.

## SUITE-06U1: setup progress hierarchy

Implement one first-setup stage card using the existing workspace/card styles,
status, progress and elapsed-time controls. Show Find the Reader, Review and
install, then Open and finish setup. These are workflow stages, not a percentage
of time or proof that native health passed. Keep one primary next action and
ordinary Close visible; keep release notes and diagnostics disclosed. Preserve
confirmation, cancellation, stale observations, original worker and recovery.

Owned implementation: EnrollmentPanel inside root_recovery_ui.py only; direct
consumer is original first-setup dialog. Shared acquisition and browser files
have unrelated work and remain outside this patch. Reuse accepted current source
and closest acquisition/card/pending-task surfaces. Single owner; no delegation.
Check stage transitions, status/progress retention, visible controls, dark/light
small and 1080p layouts, plus existing first-setup/control tests. Actual binaries
and native C2 health are separate gates; this patch does not replace their files.

## SUITE-06U2: Reader workspace hierarchy

Separate next child: review the empty Reader route, reduce competing command and
guidance rows, and provide a clear create/open choice with optional content kept
secondary. Preserve the shared command home, existing database authority, saved
state and advanced command access. Compare current source before coding: the
observed native screen was historical Reader 0.3.1, not current source. Exact
owned paths and baseline must be reconciled before implementation because the
shared checkout's browser and acquisition modules differ from accepted public
source. No broad Ribbon or shell rewrite is implied.

## Native evaluation remains separate

C2 reached genuine original Root enrollment, signed Reader installation and
hosted empty Reader startup. Reader owner records normal_close/drained. Initial observations did not yet show
Root settlement, but the original creator handle later observed exit 0 and the
closed receipt records drained custody and no children; transaction is healthy.
Retain all evidence and the fixture; no forced termination, duplicate owner or
recovery replay ran. Saved reopen/recovery/schema-7/pair gates remain open.

## SUITE-06U1B: public recovery presentation baseline

Separate bounded child discovered by clean-public verification: preserve exact
installation diagnostics in the standalone Details pane, and update the legacy
pending-recovery presentation fixture to declare the explicit recovery offer and
open the existing Recovery disclosure. Pending state alone must never grant Undo.
Own only the standalone panel result presentation and the exact public test;
leave the private shared acquisition module and its unrelated work unchanged.
Require the five reproduced failures to pass plus the focused original setup
checks. No installer, signed state, transport or recovery authority change.

## Result and next action

U1/U1B source component is complete: the stock card groups current stage, status,
activity, elapsed and version. Initial Open is hidden; pending/stale is not
complete. Exact diagnostics remain in Details. Width-aware wrapping and compact
button sizing fix the first reviewed clipping/label defects. 44 private / 38 public
focused checks pass, including delayed checking/review/install, cancellation,
fresh retry, saved connection and recovery-offer negative/positive states.
Source heuristic review is accepted; whole journey remains partial. No novice
study or rebuilt/native UI acceptance. Component version remains explicitly
unbuilt_changes_after_0.2.2-alpha.1; no runnable release/checkpoint is published.

Public commits 1683cd6 and bbf1d89 were pushed to the verified intended branch and
read back. GitHub reports no commit statuses, check runs or Actions runs at this
revision; this is local verification, not a CI pass. The private shared source
and unrelated dirty work were never pushed. Failed baseline, callback leak and
clipping evidence are retained. Receipt: patches/SUITE-06U1-source-review.json;
validation root: .tmp/suite06-floor-f-20261026-2305/public-base. The initial
whole-manifest/export-root invocation failed on unrelated absent historical
captures; a scoped copy of the unchanged journey validates source evidence, and
the canonical complete manifest is validated separately at the private root.

Next U2 Plan retrieves the current browser and catalog command owner slices,
compares exact public/private preimages, and freezes a first-run create/open
choice plus optional-content route. Do not copy the historical native layout
or overwrite the private browser/acquisition differences. Implementation belongs
to an explicitly bounded child after that ownership and state map are settled.

## SUITE-06U2 planning deliverable — 2026-10-27

Plan complete; no application code or runtime state changed. Read-only chat
inventory showed this roadmap chat as the only active CollectiGen owner in the
returned relevant set. No other chat was messaged, and no pending owner was taken
over. Exact source comparison is retained in patches/SUITE-06U2-plan.json.

### Reconciled baseline and reuse decision

Use accepted public bbf1d892ae637c5ba31f1959414285446553859a for the implementation.
The private browser/catalog files are older/different: they lack the public
create_database, _sync_start_choices and _poll_creation methods. These are not
new capability gaps to implement again. Preserve those unrelated private files;
do not overwrite them or copy the public files back wholesale. Return a narrow
public commit-range patch and engineering evidence to this private checkout.

Actual owners inspected:

- browser.py::EncyclopediaWindow.__init__, _sync_start_choices, _set_commands,
  create_database, choose_database and open_publication own presentation and
  existing dispatch. The public startup already hides irrelevant browse widgets.
- catalog_ui.py::EncyclopediaCatalogHost.create_database and _poll_creation own
  confirmed empty-folder creation, original worker, cancellation, activity,
  elapsed time and saved delivery. choose_database/open_database own existing
  selection. These are reuse dependencies, not writable U2A scope.
- CommandBar.visible_limits already supports a per-group visible command limit
  and preserves all overflow commands through command.invoke. CommandSearchDialog
  retains the same registered commands. This shared file is byte-identical in
  public/private. No custom command router, shell, widget framework or job owner
  is justified. Reuse ui_cards.card_style for visual grouping and the existing
  status/activity controls. The unmet requirement is empty-state hierarchy, not
  database creation, command availability or a new progress service.

### SUITE-06U2A frozen implementation boundary

Outcome: an uncluttered first-run Reader with two understandable entry choices
and optional starter content clearly secondary. Own only public browser.py and
focused presentation/creation-route tests. Preserve the same host, command keys,
callbacks, publication/selection, worker, saved settings and Close/recovery.

Goal-led contract: add a focused standalone-encyclopedia-first-database entry
under U2A; no existing journey owns initial database creation/open as its goal.
Link its loaded handoff to standalone-encyclopedia-selected-editing. Keep app
installation under standalone-encyclopedia-first-setup. Update only the owned
manifest entry/patch; never stage the unrelated dirty manifest wholesale.

1. Keep one Home command home. In the no-publication state, show Create a database
   and Open Tag Database as the two ordinary commands using the stock per-group
   limit. Keep all remaining commands accessible through More/Find Commands;
   do not delete commands or introduce independent duplicate create/open actions.
2. Replace repetitive empty instructions with one stock goal/status card and
   concise explanation. Keep optional starter review visibly secondary, using
   the existing review_defaults callback; never automatically acquire or import.
3. Hide browse-only controls while no publication is selected. On native/export
   delivery restore the existing loaded layout and prior command-limit policy.
   Do not change loaded Tag detail/search/editor/example behavior in this child.
4. Preserve existing creation activity/elapsed, cancellation and original Close.
   The first-run card must not cover long-operation feedback or leave stale
   enabled entry actions. Keep failure and cancellation scoped to the original
   operation, with a visible next action and retained previous accepted view.
5. Exercise real visible create/open routes with synthetic folders only: cancel
   leaves no selection/write; confirmed creation has saved readback; opening an
   existing synthetic database and an export restores browse controls; refusal
   preserves previous state; advanced commands remain discoverable. Review
   initial/decision/busy/result/retry at 1280x720 and 1920x1080, both themes, with
   wrap/action bounds, keyboard access, delayed progress and a pinned source-level
   New User Workflow Test. Full native/package/novice acceptance stays separate.

Selected existing checks for implementation (not run for this plan):
tests/test_encyclopedia_catalog_creation_ui.py,
suite_core/tests/test_encyclopedia_catalog_transitions.py,
suite_core/tests/test_encyclopedia_catalog_ui.py and affected command-bar tests.
Use the verification planner on actual owned paths first; no generic full suite,
native historical reinstall or catalog migration is justified by a layout patch.

### SUITE-06U2B bounded progress follow-up

After U2A, evaluate the existing native/export open and saved-return progress
through original controls and delayed synthetic reads. Creation progress is
already implemented; do not rebuild it. Record a measured silent wait, blocked
feedback or inconsistent cancellation before proposing another implementation.
Keep any data-controller/recovery fix separate from the first-run layout child.
This queued Evaluate boundary does not grant a new worker, receipt or retry model.

### Product fit and readiness

The plan makes the Reader's first database decision clearer while retaining the
canonical database/command/progress owners and explicit optional-content consent.
Planning used bounded source/AST inspection and existing evidence only; no Qt
screen inspection, application checks, live catalog, Local Only access, download,
deployment, source modification or public push ran. Source hashes still match
the before-read comparison. Next action is U2A on the clean public baseline;
U2B and native C2 saved-reopen/recovery/schema7 qualification remain separate.


## SUITE-06U2A source result — 2026-10-27

Implemented on accepted public bbf1d89 and pushed as
`da78b017165fce2d2bf7f34f7a1ebaff83264446` to the verified DigitalSteel/CollectiGen
`codex/reader-host-identity-20261026` branch; remote readback matches. Only public
browser.py and its focused creation-route test changed. The private divergent
browser/catalog and shared command bar remain untouched. The exact commit-range
patch is retained in docs/patches/SUITE-06U2A-first-run.patch.

First-run Home now presents two ordinary create/open choices, with existing
advanced commands in More/Find. One stock card groups the goal and original
status/activity/elapsed/Cancel. Native/export delivery restores the original
loaded layout and previous Home policy. No new operation, database writer,
command owner or automatic starter acquisition/import was introduced.

Thirty-nine distinct focused cases passed across creation UI, catalog transitions,
catalog UI and Help commands. Original visible controls exercised confirmation,
cancel, creation/readback, saved reopen in a fresh source window, export opening,
keyboard/overflow, malformed-export refusal preserving selected details and
normal Close/drain. Light/dark 1280x720 and 1920x1080 synthetic source captures
were inspected for hierarchy, wrapping, progress and recovery. The source-component
New User Workflow Test receipt is accepted by ui_journey_contract.py. This is a
reviewer heuristic, not a novice study or rebuilt native/package qualification.

Retained focused-results.xml includes nine sandbox default-TEMP setup errors.
Rerunning the affected catalog module with process-scoped TEMP/TMP and pytest
base directory inside the owned evidence folder passed all thirteen cases;
CHECKS.json deduplicates overlapping cases to39 passes, zero unresolved. Baseline
source recovery files were retained and hash-verified against bbf1d89; no installed
target or user data was modified. GitHub returned zero statuses, check runs and
workflow runs for da78b017; no CI success is inferred. Detailed pins and limits
are in docs/patches/SUITE-06U2A-result.json and .tmp/suite06u2a-20261027.

Product fit: the first database decision is clearer while canonical commands,
workers, optional-content consent, saved authority and recovery remain intact.
Incidental minor loaded-empty density is separately recorded as SUITE-06U2C Plan;
the retained selected/ready state is understandable and outside A's rework scope.
Next is SUITE-06U2B Evaluate: measure original native/export open and saved-return
feedback under delayed synthetic reads before proposing implementation. Creation
progress must be reused. Historical C2 native saved-reopen/recovery/schema7 and
usable rollback-pair qualification remain separate. No binary release is implied.


## SUITE-06U2B evaluation — 2026-10-27

Single-owner source evaluation on unchanged public da78b017, using the original
Home/More and Refresh commands with synthetic chosen paths. Existing executor,
native open service, creation feedback and U2A source evidence were reused.
No production source changed. Eight observation cases (light/dark, first/saved,
native/export) completed; this proves harness execution, not product acceptance.

Native opening names its phase and exposes Cancel; Qt keeps processing events.
At1.1s it still has no activity or elapsed display. Visible Cancel preserves the
accepted publication and all original executors drain through ordinary Close.
Export read remains synchronous in browser.open_snapshot: injected1.2s waits
block GUI heartbeat, retain the old ready/no-database status and offer no active
feedback/cancellation. Exact dispatch/gap timings and captures are retained in
docs/patches/SUITE-06U2B-evaluation.json. These are controlled-delay findings,
not real-library speed measurements. Initial captures had missing-font glyphs;
they remain retained and a readable Segoe UI rerun supplies text review evidence.

The New User Workflow Test fails continuing progress for these waits: export
status misrepresents current work; native phase/Cancel are clear but continuing
liveness is absent. Compare original creation's phase/activity/elapsed/Cancel.
Existing loaded-empty density remains U2C; no broader layout acceptance is claimed.
The first-database journey remains partial; no acceptance receipt is invented.

Next narrow child SUITE-06U2B1 implements responsive export reads through the
existing host executor and original export delivery, with busy/stale/cancel/Close
guards, previous-selection retention and scoped read-only checks. B2 separately
adds native-open activity/elapsed. Do not rebuild the existing creation worker,
introduce another lifecycle or expand into data/recovery authority. U2C can plan
loaded-empty density after this evaluation disposition, with responsiveness first.

Product fit: expose the current read and safe next action while retaining original
catalog validation, saved identity and recovery. This run made no application
patch, deployment, download, binary build or public push; no native/novice or
larger-viewport acceptance is inferred. Historical native qualification stays open.


## SUITE-06U2B1 source result — 2026-10-27

Public source da78b017 advanced to pushed/read-back
`0e0c5735c76013ede5dfacb95a23bfc4051cb47e` on the verified DigitalSteel/CollectiGen
codex/reader-host-identity-20261026 branch. Five owned files changed: browser.py,
catalog_ui.py, source-only WHATS_NEW, creation-route tests and transition tests.
No private runtime source, Local Only data, managed dependency or installed target
changed. Exact scoped recovery preimages and the baseline commit are retained.

Hosted export opening/Refresh now runs on the existing ResourceExecutorOwner.
Original Qt delivery validates the immutable publication; accepted-source identity
and read generation reject stale or cancelled results. The host stays busy through
delivery, preventing a second read after the worker finishes but before Qt accepts
it. Original phase/activity/elapsed/Cancel and Close/Cancel Close remain visible;
cancel discards delivery after the indivisible read finishes. Hostless component
open_snapshot stays synchronous. Export and settings bytes are unchanged.

Sixty-five distinct affected cases pass across creation, catalog transitions/UI,
Help and adapter delivery. Twenty-one export UI/stale cases passed again with
explicit visible retries after cancel/refusal, both themes and720p/1080p work areas.
Source-component receipt accepted after actual captured-state review. Selection,
read refusal, duplicate/stale delivery and ordinary physical Close drain were
verified. This is reviewer heuristic evidence, not a novice study, real-library
scale result or rebuilt Windows/package acceptance; the whole journey stays partial.

The broader run also retained24 fake-hosted-example setup errors: the old fixture
omits QFrame, already imported by U2A. An isolated probe reproduced the same exact
ImportError against unchanged da78b017. Those24 cases remain blocked under U2D,
not passed or waived. One attempted retry mixed an external probe path with public
tests and inferred the private root, causing collection failure; the corrected
all-public-root invocation passes22 (21 current cases plus1 baseline reproduction).
All failed evidence is retained; no product assertion regression remains.

GitHub returned zero statuses, check runs and workflow runs; no CI pass is inferred.
The software version remains the frozen0.2.2 baseline with unbuilt source changes.
No binary deployment or release was performed. Source/result/recovery/test pins
and exact patch are under docs/patches/SUITE-06U2B1-* and
.tmp/suite06u2b1-20261027. Product fit: responsive browsing keeps original read-only
validation, accepted selection and safe recovery ownership. Next narrow step is
U2B2 native-open activity/elapsed, reusing this lifecycle and the existing controls.
U2C loaded density and U2D fake-Qt parity remain separate scopes.


## SUITE-06U2B2 source result — 2026-10-27

Public0e0c573 advanced to pushed/read-back
`533a43bf74a1201b052e93b2fbc09414fb7d97c9` on the verified DigitalSteel/CollectiGen
codex/reader-host-identity-20261026 branch. Only catalog_ui.py, existing creation
UI tests and unbuilt-source WHATS_NEW changed. Private divergent sources and all
installed targets remain untouched; no download, dependency or binary build ran.

Native opening now calls the same feedback helper as export reading. Phase and
safe-stop boundary are set before submission; original moving activity, monotonic
elapsed and Cancel stay visible until original read ownership settles. The helper
retires on completion/cancel/refusal/stale delivery/Close, while existing worker,
accepted-source identity, read generations and Close/Cancel Close remain intact.
No new data-controller, writer, transaction or recovery authority was introduced.

All48 distinct selected cases pass:20 delayed native and20 export UI combinations,
5 transition checks,1 original Close drain and2 visible creation-to-open/saved
reopen handoffs. Both themes at720p/1080p work areas were checked. Native tests
use real synthetic catalogs and original visible controls; catalog/settings bytes
remain unchanged. Cancellation/refusal retain the accepted identity; visible
Refresh retry succeeds and ordinary Close drains the physical owner. Source UI
receipt is accepted after actual capture inspection. No novice-study, real-library
scale or rebuilt native/package acceptance is claimed; whole journey stays partial.

Exact pre-edit recovery bytes match retained pins; baseline source commit and
scoped patch are retained. All new selected checks pass; the24 prior fake-Qt setup
errors remain under U2D and were neither rerun nor counted as passes. GitHub reports
zero statuses/check runs/workflow runs, which is not a CI pass. Existing frozen
version0.2.2 remains explicitly unbuilt development. Detailed source/test/recovery
identities are in docs/patches/SUITE-06U2B2-* and .tmp/suite06u2b2-20261027.

Product fit: clear read liveness preserves saved catalog authority and ordinary
safe cancellation/Close. Next is SUITE-06U2D Plan to restore the existing fake-Qt
fixture's qualification before more presentation work; freeze minimal parity and
acceptance in that planning deliverable, with implementation separately scoped.
U2C loaded hierarchy and historical native saved/recovery/schema7 qualification
remain open. No Windows package deployment or release was performed.


## SUITE-06U2D planning deliverable — 2026-10-27

The [fixture parity plan](READER_FAKE_QT_PARITY_PLAN.md) freezes D1's test-only
ownership on public533a43b. Existing fake controls/module substitution are reused;
explicit constructor/delivery protocols replace neither Qt geometry nor business
acceptance. Retained24 hosted setup errors remain blocked. D1 must run the fake
media/hosted modules without weakening assertions, skipping cases or importing
native Qt; a revealed application failure gets separate ownership. Exact static
source and retained-evidence pins are in patches/SUITE-06U2D-plan.json. This was
documentation-only planning; no tests, Qt inspection, runtime edits or public push
ran. Next is D1 implementation. U2C and all binary/native gates remain separate.


## SUITE-06U2D1 test-component result — 2026-10-27

The [fixture parity result](READER_FAKE_QT_PARITY_PLAN.md#d1-result--2026-10-27)
is pushed as1e16e24. Both pure-component modules pass51 distinct cases; all24
prior hosted setup blockers are resolved. Existing business test bodies and
production/UI pins are unchanged. The repair is confined to one existing fake
fixture file; no generic emulator, runtime workaround or assertion relaxation.
Baseline fixture recovery and failed attempts remain retained, with exact pins
in patches/SUITE-06U2D1-result.json. No new visual/native or binary acceptance
is inferred. Next is U2C Plan for the previously recorded loaded-empty density.


## SUITE-06U2C planning deliverable — 2026-10-27

The [loaded-empty presentation plan](READER_LOADED_EMPTY_PRESENTATION_PLAN.md)
freezes C1 on public1e16e24. Retained B2 empty-ready and mature U1 setup captures
confirm the existing minor hierarchy/clutter finding; no new acceptance is
claimed. C1 reuses the stock card and original review/progress/recovery controls,
with three supporting Home commands when empty and exact populated restoration.
It preserves optional consent and reflects original restricted availability;
backend/acquisition/admission changes remain outside scope. Source/capture pins
and the New User Workflow Test finding are in patches/SUITE-06U2C-plan.json.
No application checks, implementation, downloads or public push ran for this
plan. Next is C1 implementation; native binary/package gates remain separate.


## SUITE-06U2C1 source result — 2026-10-27

Public1e16e24 advanced to pushed/read-back
`cf995b40c45a7d397f8425d96b712b4bc6ab49bb` on the verified Reader source branch.
Only browser.py, focused existing UI tests and unbuilt-source WHATS_NEW changed.
One existing card groups the accepted empty view, compact review and original
status/activity/elapsed/Cancel/Cancel Close. Home keeps2 no-selection/3 empty
choices; exact populated layout and custom prior policy restore. Original host
restriction is reflected in review availability, without changing its guard.

The original content workspace opens via keyboard and returns via Escape with
catalog/settings bytes unchanged and no automatic acquisition/import. It still
shows a separate connection draft and dense Apply/recovery controls. C1 explains
that catalog-choice handoff; its broader clarity is a separately pinned C2 Plan
finding, not newly accepted here. Restricted-state projection is component proof,
not production read admission. All native/package/whole-goal gates remain separate.

Final source passed56 component/transition and8 targeted source UI cases. An
earlier51-case pass covered broad create/reopen, native/export delayed recovery,
selection/Close and transitions before final explanatory wording/wrap assertions;
those counts overlap and are not added. Final card captures in both themes and
720p/1080p work areas were inspected; source-component receipt is accepted.
Initial4 failed C1 cases used an invalid generic zero-tag export with alias owners.
The test now exports the valid real empty catalog publication; validation was
preserved. Failed evidence remains retained. Recovery preimages match baseline
pins; no installed target or private runtime was modified.

GitHub reported zero statuses/check runs/workflow runs; no CI pass is inferred.
No Windows package, runtime version bump or release occurred. Source/test/capture
and recovery pins plus exact scoped patch are in docs/patches/SUITE-06U2C1-* and
.tmp/suite06u2c1-20261027. Product fit: clear empty-state choices and live recovery
retain original data/consent ownership. Next is C2's bounded workspace clarity
plan; no silent expansion into its shared controller is authorized by this patch.


## SUITE-06U2C2 planning deliverable — 2026-10-27

The [content workspace plan](READER_CONTENT_WORKSPACE_CLARITY_PLAN.md) pins the
shared pane, Reader composition and separate controller connection on cf995b4.
It reuses settled05I1 context/disclosure, fixed actions and L3 fit/reveal. C2A
only adds Reader framing/no-connection presentation with unchanged default Manager
and entry-recovery behavior. No Reader-path-to-import authority transfer, new
controller or consent shortcut is authorized. Initial default geometry needs
fresh bounded proof; the C1 review capture was resized by its harness. Source,
capture, ownership and acceptance are pinned in patches/SUITE-06U2C2-plan.json.
This was planning with static source/retained capture inspection only; no new
application check, implementation, acquisition or public push ran. Next is C2A;
whole review/native/package qualification remains partial.


## SUITE-06U2C2A source result — 2026-10-27

Public source advanced through A1 `9f96e48c5de96233a22a2e7b9628bf64e2ca94cd` and C2A `34d5308cac5d50010338d5a4e0e0f90377076caa` on the verified
Reader branch. Reader entry names its separate content-review catalog, retains
saved-open and original draft choices, and hides only safely dormant Apply and
empty recovery groups. Fault/live controls restore; stock screen bounds and
original scroll/status/Close ownership remain. Manager/recovery defaults retain
their presentation. Product fit: clear local choices reuse existing components
without granting acquisition, connection or import authority.

Final98 shared/entry/synthetic-import checks,2 original Close/drain and6 aligned
host routes pass. Five exact A1 snapshot checks distinguish retained saved-open
drafts from confirmed-connect consumption; these overlap the shared suite and
are not summed. Initial1 retention failure was reproduced on unchanged source.
Five host failures exposed obsolete draft assertions/default offscreen geometry;
A2 aligns fixtures and adds sentinel retention plus accepted-context checks,
preserving original visible reload, protected bytes and status assertions.
Broad host run was interrupted without a result; it is not a passing suite.

Inspected light/dark720p/1080p initial/draft/refusal/return captures and scoped
source receipt are retained. No live acquisition, private data, installed target,
native Windows placement, rebuilt package or novice acceptance is claimed.
Navigation validation retains684 existing private/untracked-target errors with
zero added errors. GitHub exposed no CI checks/runs. Exact source/test/recovery
pins and failed evidence are in docs/patches/SUITE-06U2C2A-* and the run directory.
Next C2B is a bounded Evaluate of existing connected-workflow/native-package
evidence, before proposing any proven missing implementation. Full journey stays
partial; this entry patch does not qualify all connected phases.
