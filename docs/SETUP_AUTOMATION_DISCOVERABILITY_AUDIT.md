# Setup and Rules & Automation discoverability audit

Implementation authorized by the user on 2026-09-12 after reviewing this audit.
The original findings retain their audit-time evidence. The implementation
record below identifies the accepted dispositions and current verification.

Audited 2026-09-12 against source commit `901ea4c8` (`0.98.0-alpha.1` plus
Unreleased changes). The following assessment describes the original audit,
before the subsequently authorized implementation. Priority and
implementation ownership remain in [the roadmap](ROADMAP.md), under `UX-01`
and completed `AUT-06` maintenance. The reproduced save regression belongs to
existing [BUG-220](BUG_BACKLOG.md#bug-220--crowded-policy-editors-hide-save-and-preparation-defaults-differ-by-entry-point).

Product fit: make local setup and reusable image-preparation policies easier to
find through the existing settings, component managers and policy services,
preserving user decisions, evidence authority, staged drafts and recovery.

## Original audit assessment

The distinction between machine setup and reusable behavior is useful. The
current presentation makes users traverse too many category layers and leaves
old locations behind as nearly empty redirect pages. Most inspected options
exist; the larger gaps are discoverability, task grouping and a few missing
entry points. A functional AI-save regression takes precedence over polish.

## Current navigation inventory

| Area | Current contents |
| --- | --- |
| Setup / General | Startup, Appearance & Safety, Scanning & Import |
| Setup / Library & Storage | Locations, Folder Organization |
| Setup / AI Configuration | Overview, Tags, Descriptions, Components & Downloads |
| Setup / Maintenance | Application Updates, Knowledge Packs, Metadata & Support |
| Rules & Automation / Rules | Merge/ignore rules and diagnostic conflict rules, with separate searches and focused editors |
| Rules & Automation / Reusable Values & Tags | Legacy wildcard compatibility, reviewed reusable Tag templates, discovery/build actions |
| Rules & Automation / Behavior & Policies | AI & Prepare, Libraries & Evidence, Exports & Protection, Organization, Related Tags |
| AI & Prepare detail tabs | AI Defaults, After Library Checks, Prepare, Tag Thresholds |
| Organization detail tabs | Folder routes/filenames and category containers |

Source: `qt_app/pages.py:1429-1478`,
`qt_app/automation_page.py:553-635,2193-2418`. Each table row describes visible
navigation, not a separate settings store.

## Findings and recommended dispositions

### 1. High: Setup AI save and policy synchronization raise an exception

`AUTOMATION_BEHAVIOR_SETTING_KEYS` now includes
`ingest_create_duplicate_fingerprints`, `prepare_ai_skip_value` and
`prepare_ai_skip_unit` (`core/automation_behavior.py:8-26`). Setup's
`_ai_control_values()` omits those fields (`qt_app/pages.py:1987-2029`), but
`sync_automation_behavior()` indexes every policy key in that snapshot
(`qt_app/pages.py:3447-3452`). Two existing tests reproduce
`KeyError: 'ingest_create_duplicate_fingerprints'`.

`save_ai()` calls `settings.save()` before the failing synchronization
(`qt_app/pages.py:4698,4717`), so the exception must not be described as proof
that nothing was saved. Dirty-state clearing and normal completion occur
afterward. The tests use a mock save; actual user-file persistence was not
exercised. Correct snapshot ownership and verify saved-policy retention and
completion before restructuring the UI. Disposition: implementation follow-up
under BUG-220, with its prior passing evidence retained only for tested paths.

### 2. Medium: Whole Setup subtabs contain only redirects

General / Scanning & Import contains a scanning-policy note and two navigation
buttons; Library & Storage / Folder Organization contains one policy handoff
(`qt_app/pages.py:590-627,1331-1349,1429-1439`). These destinations imply that
settings can be changed there, but require another page transition.

Remove those empty intermediate pages in a future layout pass. Retain a small
contextual link beside the relevant library/storage summary where it helps a
real task. Keep the actual reusable editors in Rules & Automation.

### 3. Medium: Duplicate labels and broad destinations weaken handoffs

Startup and Scanning & Import both show **Open Library Check Policy…**, both
emit `automation.library_checks`, and both focus the startup checkbox at the
destination (`qt_app/pages.py:576-617`;
`qt_app/automation_page.py:2477-2481`). Someone looking for subfolder scope
lands at a startup setting instead.

Setup's **Open Automatic Behavior…** opens the AI policy family and focuses
the optional preset rather than a specific setting
(`qt_app/automation_page.py:2472-2476`). There are no distinct stable routes
for the new Prepare, After Library Checks or Tag Thresholds detail tabs in
`open_function()` (`qt_app/automation_page.py:2424-2457`). Add exact routes
where contextual handoffs require them, preserving drafts and return context.
Use one purpose-specific link per actual need instead of repeated generic
buttons. A model-management shortcut is useful when it opens the existing
manager for that model; do not remove every cross-link indiscriminately.

### 4. Medium: Components mixes unrelated destinations under AI Configuration

Components & Downloads includes core application services, Metadata support,
AI models, offline model/component packs, local ExifTool selection, trainer
setup and training history (`qt_app/pages.py:1351-1366,1451`;
`qt_app/dependency_dialog.py:262-276,371-421`). Core Metadata repair and local
ExifTool selection are particularly difficult to predict under AI.

Give Components & Downloads its own Setup category, with Application &
Metadata, AI Models, Trainer Software, and Offline Transfer groups. Keep
model-specific Manage actions beside model choices as direct manager entries.
Place training history primarily with Dataset's training workflow; Setup
should emphasize installed trainer readiness and repair. Reuse the existing
installation queue and managers rather than inventing a second installer.

### 5. Medium: Global description ignores lack a reusable-policy entry point

The saved `ignored_plain_language_sentences` policy can be created and restored
from the Image Data editor, including **Global Description Ignores…** and its
description Ignore menu (`qt_app/image_data_editor.py:1532-1533,1807,6318-6378`).
It is not surfaced in Setup or Rules & Automation. Users must open an image to
manage a policy that applies across images.

Expose a shared **Ignored Descriptions** editor in the reusable description or
evidence policies, retaining the image-context shortcut. Preserve existing
normalization, restore behavior and raw evidence. This is a missing entry point
to existing functionality, not a request for a new ignore engine.

### 6. Medium: Three layers of tabs obscure a small set of policy decisions

The path to fingerprint/reuse defaults is Rules & Automation > Behavior &
Policies > AI & Prepare > Prepare. The AI Defaults tab contains two checkboxes
beneath several layers of navigation, preset controls and explanatory text.
The new fixed Save row is an improvement; adding tabs solved long-scroll
problems while increasing navigation depth.

Use one visible section list with grouped destinations, plus at most one local
detail level. Give users task labels such as Prepare Images, After Library
Checks and Tag Suggestions. Keep a shared saved/pending summary and the current
section's Save scope explicit. Add a settings search that returns the exact
destination and matching control; current searches filter rules/records, not
settings across these sections. This search is a proposed capability.

### 7. Medium: Hardware choices are buried among expert text-generation knobs

Description memory mode and GPU number are in **Advanced Generation Controls**
alongside temperature, beams, Top-K and repetition penalties
(`qt_app/pages.py:1248-1324`). Memory mode directly affects whether a model fits
the machine and should be discoverable near the selected model and readiness.
Keep advanced sampling controls behind disclosure; move memory/device choices
and their existing hardware recommendation into a Runtime group.

Benchmark, BF16/NF4 comparison, length comparison, and installed-AI evaluation
are distinct operations, not duplicate implementations
(`qt_app/pages.py:1069-1098,1211-1240`). Group them under **Performance &
Quality** so they do not compete with normal setup actions.

### 8. Low: Some labels no longer match their contents

**Metadata & Support** contains Open Logs, Feedback and Export Collected
Feedback, with no Metadata controls (`qt_app/pages.py:1405-1411,1460-1464`).
Rename it **Support & Diagnostics**. **Show contextual help tooltips** is under
Startup behavior; move it beside appearance/accessibility preferences.
**Model Choices, Consensus, and Runtime** retains “Consensus” after the visible
consensus editor moved to Automation (`qt_app/pages.py:888-974,1186-1195`);
rename it to match its remaining model/runtime controls.

Knowledge Packs transfer Tags and reusable knowledge, not application
maintenance (`qt_app/pages.py:1397-1403`). Prefer an entry near knowledge/template
management, retaining one canonical pack service and clearly distinguishing
knowledge packs from model/component packs.

### 9. Medium: Prepare evidence reading has no canonical policy control

`prepare_read_external_evidence` is shown by the shared Prepare form and saved
as a next-run default (`qt_app/preparation_controls.py:408-418,827-857`), but
has no control in Rules & Automation. Its scope is **During Prepare**, distinct
from **Import changed TXT and Metadata during library checks**. Expose it in
Prepare defaults using the same setting and shared form. Preserve the current
contextual choice and its save boundary; do not merge the two triggers or
claim that the capability itself is absent.

## Proposed organization

Keep Setup and Rules & Automation as separate top-level workspaces. Replace
redirect-only subtabs and repeated nested tabs with one discoverable section
list in each. These are proposed labels and placements for product review.

| Setup | Rules & Automation |
| --- | --- |
| Getting Started: resumable checklist and readiness | Rules: merge/ignore and diagnostic conflicts |
| Libraries & Storage: named libraries and storage roles | Reusable Tags: reviewed templates; separate legacy compatibility |
| Appearance & Accessibility: theme, help, gallery and preview protection | Prepare Images: evidence defaults, fingerprints, AI reuse, safe confirmation |
| AI Models & Runtime: model selection, devices, memory, description generation | After Library Checks: triggers, intake, automatic generation and confirmation |
| Components & Downloads: application/Metadata, AI and trainer software, offline transfer | AI Suggestions: contextual defaults, Tag thresholds and global description ignores |
| Updates & Startup: application updates, reopening libraries, core-component checks | Organization: folder routes, filenames, category containers |
| Support & Diagnostics: logs and feedback | Related Tags: expansion relationships and depth |
| Performance & Quality as a secondary AI section | Exports & Protection: content policy, backups and destination |

Configuration remains separate from running a job. Ingest, Dataset and the
Image Data editor continue to own selected scope, previews, execution, results
and recovery. Presentation changes must preserve the existing immediate and
staged save contracts, not add a page-wide Save that accidentally writes
unrelated drafts. Consolidate transaction/save authority only after an explicit
design decision and corresponding contract update.

## Options checked and limitations

- Fingerprint creation, reuse age including 30-day Months, preparation votes,
  after-check generation, Tag thresholds, external-write backup policy, and
  Related Tag depth are exposed. Do not report them as missing; BUG-220 already
  added the fingerprint/reuse controls.
- Thumbnail sizing exists in shared contextual gallery controls. Its absence
  as a standalone Setup slider is not proof of missing functionality.
- Local ExifTool selection, offline model transfer and offline component
  transfer exist under Components & Downloads; their placement needs work.
- Advanced description controls are present, with model-specific applicability;
  disabled controls should not be treated as missing supported capabilities.
- Suggested additions are a cross-section settings search and direct global
  description-ignore management and Prepare evidence-default entries. Do not
  expose internal geometry, benchmark records, recovery bookkeeping or legacy
  state as user settings.
- Scheduled automation, warm model residency and broader execution features
  are not implied by this layout audit. They require their own roadmap scope
  and runtime/authority contracts rather than placeholder toggles.

## Evidence and verification boundary

Read-only source and contract review covered both pages, settings definitions,
component managers, direct navigation and the global description-ignore editor.
Existing BUG-156/BUG-220 and Unreleased changes were reconciled before reporting
redundancy. No user library, user settings file, Local Only material, model
payload or real AI output was inspected.

The test planner for the two application files selects 84 modules because they
span shared shell/Setup/policy behavior. No application file changed in this
audit, so that full implementation plan was not executed. Focused evidence:

- Five existing Setup tests: **3 passed, 2 failed**. Both failures reproduce the same
  snapshot/save regression described above; navigation and manager checks pass.
  Selection: `test_setup_polish.py -k 'setup_uses_named_root_sections or
  setup_hands_reusable_ai_behavior or model_configuration_buttons_name or
  setup_model_save_preserves_behavior or
  setup_explains_advanced_generation'`.
- `tests/test_automation_behavior.py` plus
  `test_automation_ownership.py::test_rules_and_automation_opens_as_focused_configuration_workspace`:
  **31 passed**.
- Existing isolated synthetic runner: `qt_visual_test.py --ai-tabs` captured
  **3 views**, and `--automation-policy-layout` captured **9 views**, each with
  zero reported layout issues. Artifacts are under
  `.tmp/setup-automation-audit-20260912/setup-ai` and
  `.tmp/setup-automation-audit-20260912/policies`, with source/runner provenance.
  Direct inspection of the AI Defaults and advanced Descriptions captures
  confirms the navigation depth and mixed hardware/generation grouping.
  Geometry checks do not establish task discoverability or functional saving.

This is not a full application, installation, accessibility or user-profile
acceptance run. The proposed navigation needs one consolidated task-based
review after implementation, covering finding Prepare defaults, changing an AI
model and its trigger, configuring Metadata support, restoring a global ignore,
and returning with unsaved drafts intact. No manual check is needed to validate
the documentation-only audit itself.

Documentation structure/link checks, bug-status validation and diff whitespace
checks passed after the audit metadata was reconciled. Only this audit, the
BUG-220 follow-up and the UX-01 roadmap reference changed; no commit was made.

The next dependency-safe implementation is BUG-220's Setup synchronization
correction under UX-01/AUT-06 maintenance. The failure and existing test targets
are established; repository routing suggests Terra at medium effort for this
bounded fix. Broader layout work remains a separate proposed UX-01 milestone,
with the safe-save correction as its first gate. This recommendation does not
start or authorize that implementation.


## Authorized implementation record — 2026-09-12

The user accepted coordinated completion of this audit. The local source now
implements the complete discoverability milestone under `UX-01`, preserving
existing settings, shared services and execution/recovery authority. The
original findings and pre-change failures above remain historical evidence.

| Original finding | Implemented disposition |
| --- | --- |
| Setup synchronization regression | Shared automation snapshots read their complete settings-owned key list; saving model/runtime edits preserves Automation policy, including fingerprints, reuse and Prepare evidence. |
| Redirect-only Setup pages | Eight searchable sections replace the old root/subsection maze. Libraries & Storage holds a compact related-policy action row. |
| Repeated or imprecise handoffs | Duplicate startup handoff removed; distinct scan-scope, evidence, organization, Prepare, threshold and container destinations reveal the intended controls. |
| Components buried under AI | Components & Downloads directly contains Application & Metadata, AI Models, Offline Transfer and Trainer Software. |
| Hidden global description ignores | AI Defaults offers a shared searchable review/restore dialog also used by Image Data. It supports explicit checks, filtered-selection counts, empty state and save rollback. |
| Policy nesting and absent search | Both pages use the same section/search widget. Automation policies appear directly in the left list; only related editors retain one local tab level. Search opens matching tabs/disclosures without saving drafts or starting work. |
| Hardware and benchmark grouping | Description GPU/memory settings sit beside model selection. Performance & Quality collects existing speed, quality and evaluation tools. |
| Misleading labels and Knowledge Pack location | Tooltip preference moves to Appearance & Accessibility, support labels describe their contents, and Reusable Tags presents reviewed templates first with Legacy Compatibility and Knowledge Packs as local tabs. |
| Prepare evidence default missing centrally | Prepare Images exposes the existing adjacent TXT/Metadata choice separately from library-check evidence intake. It uses the existing shared staged AI/Prepare save, and workflow presets retain that independent choice. |

The global-ignore manager changes incoming-description policy only; it does not
edit confirmed Image Knowledge or raw evidence. The extracted Knowledge Pack
actions retain the existing plan, confirmation, import/export and recovery
bodies (verified by AST comparison). Setup compatibility methods remain thin
wrappers and recovery opens the canonical Automation entry.

Search metadata contains authored control names and keywords, not saved setting
values. There is no new scheduler, resident-model engine, network policy, or
placeholder unsupported setting. Opening a destination never installs or runs
anything. Existing immediate-save preferences and explicitly staged editors
retain their individual authority; the AI/Prepare footer names its shared save
scope rather than implying separate saves for each new navigation destination.

### Current verification

- Setup's nine focused checks passed, including a real temporary-settings
  round-trip preserving every Automation policy key. Ten final affected tests
  passed after the old route/tab assertions and last search targets were
  corrected; they cover save failure, leaving/returning with drafts, benchmark
  handoff and exact component controls. Two embedded-inventory responsiveness
  tests passed. The attempted broad two-file run included unrelated image/editor
  tests and encountered a Qt teardown access violation before its summary; it
  is not a passing full-suite result. Narrowed affected completion did not
  reproduce the crash, and no additional unrelated suite was run.
- Shared navigation and Automation behavior: 35 tests passed; the three tests
  affected by final keyword/preset additions passed again after those additions.
  Four exact-search tests passed after visual review tightened matching to avoid
  unrelated controls inheriting every section keyword.
- Automation ownership and shared navigation: 45 tests passed. The subsequent
  canonical Knowledge Pack recovery test, navigation and test-planner tests
  passed together (28 tests); these runs overlap and are not additive counts.
- Shared description exclusion service/dialog: six tests passed, including
  normalization, concurrent unrelated additions, rollback and hidden checked
  rows during filtering. An independent source integration review found no
  actionable defect in the navigation/policy/dialog/Knowledge Pack boundary.
- Isolated visual scope captured 26 settings discovery states with zero reported
  layout issues, repeated successfully in `discovery-final` after the final
  search matching/spacing and component-label corrections. Seven main-page smoke views and three AI runtime/advanced
  settings views also passed. The existing ownership scope passed all 20 views
  after adapting old navigation/save assertions and correcting its stale
  external-evidence label assertion to the unchanged current dialog wording.
  No application evidence-import behavior changed. Direct inspection checked the component hierarchy,
  policy footer, model/runtime grouping and filtered ignored-description state.
  Artifacts are under `.tmp/setup-automation-completion-20260912/`.
- The user separately approved the exact seven-file public-source allowlist
  addition after automatic approval review required that permission. Read-back
  confirmed only the proposed additions, and the explicit allowlist test passed.
  No source export, package, commit or publication was performed.

### Consolidated normal-app review boundary

Technical checks establish routing, save/rollback and synthetic layout behavior;
they do not establish whether the organization feels natural in normal use.
Review this as one milestone:

1. Find a model/runtime setting in Setup, stage a change, visit Components and
   return. Verify the pending edit remains, then save the intended configuration.
2. Find Prepare evidence, fingerprints and reuse by search in Rules & Automation;
   check that the intended control is revealed and the AI/Prepare Save scope is
   clear. Visit another section and return before saving.
3. Find Metadata/ExifTool and trainer setup directly from Components & Downloads;
   verify the moved Performance & Quality tools and appearance/tooltips location.
4. Open global ignored descriptions from AI Defaults, filter and explicitly
   restore an intended entry. Review Knowledge Packs under Reusable Tags.

`UX-01` remains an ongoing owner and normal-app review remains open. These source
changes do not rebuild an alpha or authorize a commit/release. The next gate for
this milestone is this consolidated user review, followed only by corrections
supported by that feedback.


### Local commit authorization

The user explicitly authorized the local source commit after the implementation
handoff. Normal-app review remains open; this authorization does not declare it
passed or create a release/package gate. Application version remains
`0.98.0-alpha.1`, with this source milestone recorded under Unreleased.

Commit verification reuses the affected test and visual evidence above.
The checkpoint planner's always-included tracked diff also contains concurrent
character-workflow edits, and its conservative module scope would repeat
unrelated checks. Under TEST_MAINTENANCE's scope and evidence-reuse rules, that
broad checkpoint is not represented as passed or rerun for this commit. Owned
Markdown validation, staged whitespace, exact staged path/hunk review and
snapshot checks provide the fresh commit checks. The character-workflow edits
remain outside this commit, including the other hunks in main_window.py.

## Training and generation settings alignment — 2026-09-17

The user authorized this continuation and coordination with the active Training,
Generation and Ingest/Dataset tasks. Rules & Automation subsequently confirmed
its existing preparation/AI-policy routes remain stable. This dated section is
the current continuation; the earlier audit and authorization records above
retain their historical scope. `UI-06` and `UX-01` remain the roadmap owners.

Product fit: make workflow defaults discoverable in Setup through the existing
policy, runtime and plan editors, preserving exact saved plans, user decisions,
verified persistence and recovery. No new settings store or global training/
generation parameter authority is introduced.

### Ownership and consistency review

- Getting Started now explains immediate preferences versus explicitly saved AI
  configuration/policies and provides searchable links to their existing editors.
  The mature reference is Setup's existing related-policy navigation and shared
  SettingsNavigator: opening a destination does not save or execute work.
- Training confirmed its presets apply to reviewed plan drafts; Generation
  confirmed its output presets and reusable setups stay with exact generation
  plans. Global Setup does not rewrite these records or frozen packages.
- Generate & Remix distinguishes SwarmUI image setup from local ComfyUI video
  setup. Open Video Setup opens the canonical retained video draft at Local Setup;
  its existing preferences service owns save/reload and stale protection.
- Trainer text now assigns plans, runs and recovery to Training and collection/
  caption membership to Dataset. Model Memory explains its analysis-only scope;
  analysis status is hidden on generation, upscale and model-location tabs.
- BUG-285 covers verified save-before-publish, rollback, retry, and preservation
  of staged AI edits. Theme, accessibility, tooltips and content presentation use
  the single Setup preference write; the shell applies successful changes.

### Change-to-check map and evidence

| Owned boundary | Direct consumers and selected evidence |
| --- | --- |
| SetupPage in `qt_app/pages.py` | Existing controls, settings navigation, Automation route signals, canonical video draft callback; Setup regressions and settings-discovery captures |
| Four display handlers in `qt_app/main_window.py` | Theme, color-blind mode, tooltip and content-visibility signals; save ordering, failure and single-write tests, main-page smoke |
| `tests/test_setup_polish.py`, `tests/test_onboarding.py` | Synthetic persistence failures, pending drafts, routing, search, real temporary-file reopen and shell effects |
| `qt_visual_test.py` Settings discovery function only | Generation/memory/location/trainer views and light/defaults added to the existing isolated harness |
| This ledger, BUG-285 and shell navigation map | Documentation links/status, map symbols and scoped whitespace validation |

The exact-path planner selected 128 modules initially and 129 after adding the
shell handlers. That coarse shared-file mapping has no unknown paths or
full-checkpoint flag. It includes many unaffected workspaces; bounded direct
checks are retained instead of claiming a full planner checkpoint. Concurrent
Training, Generation, Ingest/Dataset, Automation, Encyclopedia and Dashboard
changes remain outside this task's verification and commit ownership.

- The initial Setup module run passed all **165 tests** in 102.84 seconds. Its
  `-k` matched the module name and thus ran the entire file; it is recorded as
  module coverage, not the intended narrower selector.
- Final navigation/status and direct settings/video setup checks passed **29
  tests** in 8.59 seconds. Final appearance ordering, failure/retry, saved-file
  reopen and staged-edit checks passed **8 tests** in 5.30 seconds. These runs
  overlap earlier tests and are not summed as unique coverage.
- Settings visual report: `.tmp/ui-review/settings-final-20260917/report.json`,
  **30 synthetic views, zero reported layout issues**. Direct review checks the
  defaults guide in dark/light, generation, memory and trainer setup. The report
  retains source/runtime/runner provenance. Appearance-save-only changes after
  those captures do not alter these layouts.
- Test logs: `.tmp/settings-tests.log`, `.tmp/settings-integration-tests.log`,
  `.tmp/settings-preferences-final.log`; planner: `.tmp/settings-final-plan.json`.
- Final shared-shell smoke report:
  `.tmp/ui-review/settings-shell-20260917/report.json`, **nine pages, zero layout
  issues**, including the real Setup shell after the preference signal changes.
- Final content-visibility integration found one old shell test expecting the
  now-removed duplicate save: **48 passed, one failed assertion**. The test now
  asserts that the shell only repaints; its focused rerun passed. New connected
  Setup/shell tests prove exactly one successful save precedes refresh. Failure
  and correction logs are `.tmp/settings-content-final.log` and
  `.tmp/settings-content-correction.log`. Removing the content callback's extra
  save does not change the previously captured shell layout.
- Documentation, BUG-285 status, navigation-map and scoped whitespace checks
  passed. Shared roadmap/changelog additions were coordinated with Generation
  and staged independently from other tasks' paragraphs.

### Consolidated normal-app review

1. In Setup / Getting Started, use Workflow defaults and search to find the
   preparation policy, description settings, image/video setup and trainer setup.
   Confirm each location and save scope make sense.
2. Stage an AI configuration change, browse other Setup sections and return.
   Confirm the pending change remains, then deliberately save or discard it.
3. Change an appearance preference and reopen the app. Open Video Setup and
   confirm it reaches the existing Local Setup controls without starting work.

Technical checks use synthetic profiles. Subjective comprehension and live
runtime/output quality remain user acceptance; no live library, private profile,
model execution, download or release is part of this Settings pass. The task
uses standing authority for a narrow reversible local source commit.

### Shared Help concision follow-up

The Help owner subsequently added the detailed defaults, per-plan preset and
runtime guidance to shared contextual Setup Help. The Workflow defaults note
now retains only the immediate-versus-explicit-save distinction; row-specific
navigation descriptions remain. This wording-only follow-up does not change
settings, routing or execution. The existing route/pending-edit regression passed
(one test); `.tmp/ui-review/settings-help-20260917/report.json` records 30
synthetic views with no layout findings. Direct inspection confirms the concise
Getting Started note. The broad shared-file planner is unchanged in scope
(130 modules, no unknown paths or full-checkpoint flag); unrelated Help and
other task hunks are excluded from the local commit.
