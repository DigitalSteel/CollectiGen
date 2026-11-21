# Help ownership and maintenance

This is the implementation and coordination ledger for the ongoing `UX-01`
Help boundary in [ROADMAP.md](ROADMAP.md), not a separate backlog.

Product fit: keep collection, review, training and generation screens focused
on the user's current decision, using the shared contextual Help viewer for
explanations while preserving scope, consent, evidence and recovery authority.

## Content ownership

The **Update app help sections** task owns `qt_app/help_content.py`, shared Help
presentation/routing and their focused checks. Section tasks own their screens
and the correctness of their behavior. Coordinate exact overlapping hunks before
editing a shared file; Help ownership does not transfer workflow implementation.

All nine workspace guides use explicit stable IDs with `workspace_help()`.
Ingest, Dataset and Tag Encyclopedia also reuse the existing image-badge legend.
Dialogs and complex subsections retain `ContextHelpButton` when they need their
own guide, particularly while a modal dialog disables the main menu. The normal
page route remains **Help → Help for Current Page** and **F1**.

The shared viewer offers direct Topic selection from rendered headings and
literal case-insensitive Find in this guide (Ctrl+F). Previous/Next wrap through
matches; Enter in the search field moves forward without activating another
dialog button. Empty/no-match search retains the reading position. Short guides
without multiple headings omit the redundant Topic control. Guidance remains
complete and read-only; closing or reusing Help does not save or change the
originating workspace.

| Topic ID | Page owner | Guide scope |
| --- | --- | --- |
| `dashboard` | `qt_app/pages.py` | Workflow orientation, saved status and recovery notices |
| `ingest` | `qt_app/ingest_page.py` | Intake, review, preparation and verified return paths |
| `dataset` | `qt_app/dataset_page.py` | Library selection, collections, captions and creation handoffs |
| `review` | `qt_app/review_page.py` | Question decisions, refresh, dismissal and history |
| `automation` | `qt_app/automation_page.py` | Reusable rules, analysis defaults and staged policy saves |
| `knowledge` | `qt_app/knowledge_page.py` | Reusable vocabulary, exact search and distinct save scopes |
| `setup` | `qt_app/pages.py` | Preferences, workflow defaults and optional local resources |
| `generate` | `qt_app/generation_page.py` | Image/video drafts, request review, results and recovery |
| `training` | `qt_app/training_page.py` | Prepare, Run, Evaluate and saved-work recovery |

## Main screen or Help

Keep the current goal, exact selected scope, readiness, next action, blocking
reason and immediate failure/recovery feedback on the screen. Keep consent,
destructive effects, privacy/network choices, quality tradeoffs relevant to the
current action, and whether changes are saved or staged at the point of decision.
Users must be able to act safely without opening Help.

Put tutorials, workflow overviews, terminology, examples, background rationale,
general limitations and technical explanations in Help. A short tooltip can
explain a control; it should not reproduce the whole guide. Prefer one short
orientation sentence on the page, adding text only when it changes the current
decision. Do not impose a word-count rule on necessary safety feedback.

## Change handoff

Before calling a changed workflow complete, its section owner sends this Help
task a compact delta containing:

- The affected topic ID and exact visible labels/entry points.
- What changed in the normal workflow, save/apply boundary, failures and recovery.
- Supported behavior and limitations, with source paths and verification evidence.
- Copy moved out of the main screen, plus any consequential warning kept there.

The Help owner checks the delta against source, updates the guide and reports
integration back to the section owner. New controls and renamed routes need
matching Help in the same coordinated milestone. If this task is unavailable,
the feature owner coordinates or makes the matching Help change in its own
verified milestone; no dependency on a sleeping task may justify stale Help.
Do not turn proposed work or unverified runtime capability into instructions.
Future tasks discover this contract through the UI design and navigation maps.

## Current coordination and verification

### 2026-09-29 shared navigation and current workflow deltas

The UI coordinator integrated matching guide updates while the Help task was
idle. Dataset names the Training ribbon's automatic-caption diagnostic,
Read Problems/Retry and separate final TXT review; full Prepare Images explains
its explicit checked default-save choice. Setup names New model folders, Fast
storage and independent Analysis model folder saving. Generate separates draft,
video, reusable-setup and SwarmUI import topics. A bounded Astra/high source
review confirmed ordered composition of up to eight supported presets already
exists; the old unavailable claim was corrected while translated SwarmUI export
remains unavailable. No working-screen consent/recovery instruction was moved
into Help.

The coordinator also added shared rendered-heading navigation and literal text
search without replacing any guide or save authority. A real-shell Dataset
selection/F1/Topic/Ctrl+F/Enter/no-match/Close route passes in both themes and
preserves exact selection and saved image bytes. Seven captures per theme are at
`.tmp/ui-review/20260929-help-navigation-{dark,light}-02/`; all-guide rendering
has 32 geometry-clean views at `.tmp/ui-review/20260929-help-all-topics-final/`.
Three component tests cover Markdown headings, code blocks, literal/wrapping
search, Enter and short-guide topic suppression. Existing all-workspace routing
and local F1/lifecycle checks also pass; the combined run has 19 passes and the
separate light journey passes. One unrelated changelog static check currently
fails by classifying the committed GPT-6 model name as a roadmap ID; this remains
recorded with the development test-maintenance/QA owner, not hidden or counted
as a passing full module. Human comprehension stays open.

On 2026-09-18 the coordinator integrated Generation's recovery-coverage delta
into the Setup guide while Dataset and Settings held the active worker slots.
The exact route is **Configuration Backups → Saved Backups → Review Recovery
Coverage**. It explains offline archived-byte review, uncovered installation
state, credential privacy and the separate **Prepare Recovery Files…** copy
action; it does not claim installed restoration. The workspace Help routing
check passes, and four focused Setup captures (including the end of the guide)
pass in `.tmp/ui-review/gen09-recovery-coverage-help-20260918-b/`.

On 2026-09-17 the Help task contacted Dashboard, Training, Ingest and Dataset UI
milestone, Settings, Review Center, Tag Encyclopedia, Rules and Automation, and
Generation milestone. The accepted boundary centralizes workspace guidance and
leaves each section's implementation with its owner. Dashboard's requested
removal of the long canvas workflow guide is preserved in shared Help.

Change-to-check map: guide imports and PageHeader arguments affect only Help
content; Training additionally gains its missing guide. Shared viewer behavior
and workflow execution remain unchanged. Verify all nine live synthetic page
Help routes, dialog reopening and local Help with `tests/test_design_language.py`;
inspect synthetic guide rendering in light/dark at 1080p. Run structural document
checks and navigation validation. Broader workflow or release gates apply only
if their behavior/artifact changes; unrelated dirty work does not expand scope.

Initial evidence: all nine synthetic workspace Help routes pass. The three
local-dialog F1/reopen checks pass without changing a search, media filter or
regional draft. The initial shortcut test sampled before Qt's button activation
timer; waiting for that timer corrected the test without a product retry.
The wider design-language/Models/regions run has 41 passes and three pre-existing
static-copy/matrix failures, assigned to Training and Generate for correction.

Guide rendering: 30 light/dark captures in `.tmp/help-review-20260917-v1` and six
local control captures in `.tmp/help-controls-20260917-v1` report zero layout
issues. Inspected representative light/dark guides, scroll ends and all three
local Help placements. Help remains available beside preserved decision controls.
The file-level planner selected 474 modules; `.tmp/help-plan-20260917.json`
retains that overbroad selection. Focused checks above follow the actual Help
hunks, not the unrelated feature changes sharing the files.

The shared content/contract dependency checkpoint precedes the page integration
commit so the Ingest owner can commit its new media dialog with the local Help
hook. Final integration and static-audit correction results follow below.
Checkpoint `5a69f33f` also contains the Training owner's verified Validation
wording correction and jointly reviewed Training/Generate matrix additions:
the owner staged those two paths during the reserved Help commit window.
Both owners inspected the exact result and retained it without history changes;
the index was empty afterward. Subsequent commit slots require an explicit
release acknowledgement, not an empty-index observation alone.
Human comprehension remains part of ongoing `UX-01`, not evidence supplied by
automated layout checks. No user data, runtime generation, release or publication
is part of this Help evidence.

## Integrated result

All nine pages now consume the shared guides. Models, Regional Prompts and Review
Media expose local Help and F1 without changing drafts, filters or actions.
Review Media's hook is included in its owner's `e8c1b087` commit. The final
Ingest/Dataset guidance includes **View → Review Media…**; Training explains
source-video grouping without claiming video training support.

Dashboard moved its long workflow panel into Help (`05f13c0a`); Settings and
Rules shortened the requested main-page introductions (`c168f632`, `4e26773e`).
The closest mature pattern is the existing shared Move Preview/local Help and
page-menu guide. The new dialog controls reuse that viewer, with a local F1
shortcut because modal dialogs disable the main menu. Scope, validation,
consent, draft state, Apply/Cancel and recovery remain on the working surface.

Final verification:

- 44 distinct focused design-language, Models and regional-editor checks pass
  across the retained runs. The initial three static audit failures were
  corrected by their feature owners. The final design run has 15 passes and
  one newly overlong Dashboard changelog bullet; the owner split that bullet
  and its exact check passes in `.tmp/help-changelog-final-20260917.xml`.
  `.tmp/help-design-final-20260917.xml` retains the earlier result honestly.
- Ten replacement captures for the final three affected guides in
  `.tmp/help-media-guides-20260917-v2` pass; the other guide/control evidence
  above remains applicable (46 captures total, zero reported geometry issues).
  The separate custom-painted Regions empty-state text clipped inside its
  sketch; the Generation owner accepted that finding for its paint/status
  follow-up. It does not hide Help, Apply or the current draft consequences.
- Four-document structural audit passes with no broken links or duplicate
  paragraphs; navigation validation passes with 475 unique targets. Roadmap
  context is retained in `.tmp/help-roadmap-20260917.txt`.

No new manual workflow gate is required for this content and routing slice.
The existing section walkthroughs remain the place to assess comprehension;
press F1 or use local Help when checking those completed workflows. `UX-01`
remains ongoing. Unrelated generation/video and navigation work retains its
own owners and evidence.

## Source-export follow-up

Generation's final source review found that the explicit public manifest omitted
the new shared Help module. Added `qt_app/help_content.py` and the synthetic
`tools/help_visual.py`; retained this private coordination/evidence ledger and
the private design-language matrix checks outside the public export. The media
owner separately adds its runtime/tool/test dependencies.

The focused public-source guard loads the shared guides in an isolated Python
process from an otherwise empty directory, checking all nine workspace topics
without a dependency on private maintainer files. This guard, the existing
creation-import check and the explicit/private allowlist check pass (three
tests; `.tmp/help-public-20260917.xml`). The planner preview is retained in
`.tmp/help-public-plan-20260917.json`: it selects 12 modules and a full-checkpoint
flag for the manifest path. This bounded runtime-inclusion correction has no
default-data or export-algorithm change; the exact manifest and isolated-module
checks cover its affected boundary. Full export, private-default inspection,
packaging, publication and unrelated release gates were not run or implied.

## Models lineage and Generation readiness follow-up — 2026-09-17

Product fit: explain the connected model-inspection and generation-review
journey through the existing shared Help/F1 viewer, preserving exact model
identity, pending notes, explicit settings application and recovery authority.
This is maintenance of `UX-01` guidance for existing `MOD-01` / `MOD-02` and
Generation behavior, not a Learning Library expansion.

Owned edits are limited to `qt_app/help_content.py` (`models` and `generate`)
and this ledger. Source reviewed: the lineage section in
[Model resource registry](MODEL_RESOURCE_REGISTRY.md),
[Generation output guidance](GENERATION_OUTPUT_GUIDANCE.md), and the exact
labels/guards in `qt_app/model_workspace_dialog.py` and
`qt_app/generation_dialog.py`. The Models baseline is `457e71e6`; concurrent
Generation evidence edits are outside this task's ownership.

Change-to-check map: these two guide strings affect rendered Help content only.
Use the existing isolated-source Help-content check, this document's structural
audit, and the existing `tools/help_visual.py --topic models --topic generate`
renderer after the coordinator grants the Qt slot. Reuse established routing,
F1, close/reopen and workflow evidence; no widget, link or execution path changed.
The planner preview `.tmp/help-lineage-plan-20260917.json` selects 98 Qt modules
and smoke, with no unknown paths or full-checkpoint flag. That file-level mapping
exceeds this prose-only change; the focused checks above cover its consumers.
Broader checks require a changed route/widget or a concrete failure.

Guidance now covers registered-only parent/child navigation and Back, read-only
raw fields and unresolved typed references, selected-model pending-note
copy/discard, stale/removed records and in-window-only draft retention.
Generation explains the 30-second observation lifetime, explicit recheck after
a known memory limit, and reviewed smaller-base/final-target application.
No unimplemented calibration or native companion is presented as available.
No live profile, library, Local Only content, runtime or model was accessed.
The coordinator owns shared documentation reconciliation and the index; this
task leaves its two files unstaged and requests no separate manual review.

Verification: the existing isolated-source Help check passes (one test;
`.tmp/help-lineage-content-20260917.xml`), the structural audit has zero broken
links or duplicate paragraphs, and the two-file whitespace check passes.
After the coordinator granted the exclusive Qt slot, six light/dark Models and
Generate views passed with zero reported issues in
`.tmp/help-lineage-memory-20260917-v1/report.json`. Actual guide text, wrapping,
scrolling and fixed Close placement were inspected. The slot was explicitly
released before handoff. These checks establish readable current guidance,
not live model/registry, memory-fit, native-companion or complete-workflow
acceptance. No new mirror test, route, widget or navigation-map change was needed.
The coordinator's final review explicitly scoped Lower Memory controls and the
30-second Readiness wording to image requests. The retained six captures precede
that small qualifier; no layout or route changed. The final isolated-content
receipt is `.tmp/help-lineage-content-final-image-20260917.xml`. Video retains its
separate resource handling and is not promised these image controls.

## Recorded package inspection and optional runtime identity — 2026-09-17

Product fit: extend existing Models Help through explicit recorded-package
inspection and return, reusing the canonical bounded verifier, frozen-data
viewer and Help/F1 presentation. Preserve exact identity, public-folder choice,
read-only scope, pending notes, cancellation and recovery authority.

Owned edits remain `qt_app/help_content.py` and this ledger. Source reviewed:
[recorded package inspection](MODEL_RESOURCE_REGISTRY.md#recorded-training-package-inspection-candidate--2026-09-17),
`qt_app/model_workspace_dialog.py`, `qt_app/training_package_dialog.py`, and
the optional companion contract in [Generation adapter audit](GENERATION_ADAPTER_AUDIT.md).
Companion source baseline is `569f6e2b`; the Models coordinator integrates the
finalized package implementation separately. Exact action labels were checked
against those dialogs and `qt_app/swarm_runtime_widget.py`.

The Models guide now distinguishes the supported recorded-package path from
other display-only typed references, explains Frozen Data/Frozen Settings and
Back to Models, and retains unsupported manual hashes, stale/protected holds,
safe cancellation/retry and the absence of thumbnails or restored plans.
The Generate guide briefly explains optional read-only Installation Review
identity support and stock fallback, separating compilation from installation
and live qualification. It gives no installation instructions or control/fit
claim.

Change-to-check map: two guide strings affect rendered content only. Run the
existing isolated-source Help check, structural audit of this ledger and the
existing two-topic light/dark renderer. Preserve routing/shortcut evidence;
there is no new link, widget, resolver or execution path. The planner preview
`.tmp/help-package-plan-20260917.json` selects 98 Qt modules and smoke, with no
unknown paths or full-checkpoint flag. Those file-level selections exceed the
prose-only boundary; broader checks need a concrete changed behavior or failure.
The coordinator released the exclusive Qt slot after its package-consumer tests.
No live/private/model/runtime inspection, nested delegation, stage/commit,
shared-doc edits or separate user review is authorized in this Help slice.

Verification completed: the isolated public-source Help test passed (1 test,
0.22s; `.tmp/help-package-content-20260917.xml`), the documentation audit found
no broken links or duplicate paragraphs, and scoped `git diff --check` passed.
The renderer passed all six Models/Generate light/dark views with zero issues
at `.tmp/help-package-guides-20260917-v1/report.json`; representative actual
captures were inspected for readable text, scrolling and reachable Close.
This is synthetic Help evidence, not live package/runtime qualification.
The Qt slot has been released; no separate manual review is requested.

Reviewed implementation SHA-256 snapshots:

| Source | SHA-256 |
| --- | --- |
| `qt_app/model_workspace_dialog.py` | `BB4EF86C38CD7EFED020FF9F0CD551A2167AE28B54A9CB8FE5CB364263620983` |
| `qt_app/training_package_dialog.py` | `3457A1A26615E1FF07443089E5212F6C1EE03F561F935B775F4470DAD70BFE82` |
| `core/swarm_companion_inventory.py` | `E84D4F8512B33318DFC9F6ED385AA4CB1A210CF4C2E7D022FFC88FE39EF1C1A0` |

Checkpoint: the two owned files are ready for coordinator review and integration,
with no staging or commit by this task. Help source is frozen pending a concrete
interface delta; final file hashes accompany the coordinator handoff. Full
connected-workflow acceptance belongs to the coordinator after all milestones.

## Known model folders follow-up — 2026-09-17

Product fit: the Models guide now follows recorded folders through explicit
preview, role/family review, registration and return using the shared workflow.
It explains optional connected reads, no opening-time scan, unsupported-path
recovery, stale-source reload and cancellation without adding an authority grant.
The coordinator compared the guide with the frozen Known Folders implementation.
The Models F1/state-preservation check passes (0.98 seconds, native exit 0), and
both light/dark guide captures pass and were inspected. Evidence:
`.tmp/models-folders-help.xml` and `.tmp/models-folders-help-01/report.json`.
These checks do not close the full Models workflow's acceptance boundary.

## Exact-copy model recovery follow-up — 2026-09-18

The Models guide now follows **Locate Exact Copy…** through explicit file choice,
identity preview, **Add Verified Location**, normal Verify/Use and retained
selection. It names stale-registry and interrupted-publication recovery and keeps
managed packs on their existing route. The coordinator compared the labels with
both callers and the shared dialog. The Models F1/state-preservation test passes
(1.01 seconds, native exit 0); two light/dark guide captures pass and were inspected.
Evidence: `.tmp/models-copy-help.xml` and `.tmp/models-copy-help-01/report.json`.
Full workflow acceptance remains separate from this guide verification.

## Guidance update recovery follow-up — 2026-09-18

The Models guide explains Sources & Updates and Recover / Reload Knowledge,
the held uncertain state, retained expert choices and fresh-plan requirement.
The coordinator checked the guide against the completed `BUG-291` source.
Models F1/state preservation passes alongside the exact corrected Generation
fixture (two cases, 1.16 seconds, native exit 0); the two light/dark guide
captures pass and were inspected. Evidence: `.tmp/bug-291-coordinator-ui.xml`
and `.tmp/bug-291-help-final/report.json`. This creates no separate manual gate.

## Detached companion package follow-up — 2026-09-18

Setup and Generate Help now describe Companion Package, explicit preview/create,
disconnected reopen, verification and read-only recovery. The guide retains the
developer-candidate requirement and separate installation/loading boundary.
The workspace Help routing check passes (21.00 seconds, native exit 0), and all
six affected guide captures pass; the coordinator inspected the new text.
Evidence: `.tmp/companion-package-help.xml` and
`.tmp/companion-package-help-final/report.json`. No partial user review is added.

## H1 storage configuration follow-up — 2026-09-18

The coordinator integrated the Settings delta into the Setup guide while the
Dataset and Settings tasks continued H1 core/browser implementation. The guide
names Libraries & Storage → History & Versions, Save History Locations and
independent Discard Changes; it explains explicit source/private storage,
retained stores and the configuration-only boundary. It also corrects the broad
failed-preference-save promise to preserve separately changed files for recovery.
Settings has 175 focused checks and nine inspected synthetic views. The two
coordinator Help-route/changelog checks pass in `.tmp/h1-settings-help.xml`;
four Setup guide views pass in `.tmp/h1-settings-help-visual-20260918/`, with
the affected end-of-guide content inspected in both themes.
No partial workflow walkthrough is requested.

## Selected guide details — 2026-10-29 source candidate

After selecting a search result, **Guide Details** exposes exact source,
revision, author, reviewer, license, as-of date and declared tool/version labels.
Missing metadata stays unrecorded; a content hash is identity, not review.
The compact summary uses the actual date when supplied. Search never verifies
freshness or compatibility. Long details are read-only and keyboard selectable;
Tab/Space opens the disclosure and Ctrl+End reaches its end. Changing the query
clears the old evidence; switching selection updates an open disclosure.

[LRN-01B evidence and limits](LEARNING_HELP_PROVENANCE.md) distinguish this
shared-dialog source evaluation from normal F1/root and packaged acceptance.

## Local Help search progress — 2026-10-29 source candidate

Search shows its actual guide scope, elapsed time and moving unknown-total
activity. You can change the query or choose Cancel Search. Stopping and Close
keep feedback visible until the existing worker drains; a newer query does not
rename the older search. Completion, cancellation and failure hide activity and
retain the query for an explicit retry. No percentage or completion estimate is
invented. [Evidence and limits](LEARNING_HELP_SEARCH_PROGRESS.md) distinguish
shared-dialog checks from normal-root and packaged qualification.

## Whole-LRN contextual integration candidate

G102A3/G103 authoring is consolidated in the root
[execution record](LEARNING_MILESTONE_EXECUTION_PLAN.json) and
[Library contract](LEARNING_LIBRARY_CONTRACT.md#root-milestone-integration--g102a3g103-candidate).
Cohort101 is an unpublished source candidate, not qualified functionality.
Grouped exact guides cover the frozen54class roles/55new context joins, with
original writer, decoder, job, storage and recovery owners unchanged. Registration
of a verified final Training output is distinct from optional checkpoint export.

The shared Qt-only choice snapshot and reading preflight live in
`qt_app/dialog_lifetime.py`; Help's default behavior is preserved, with explicit
modal reading only where applicable. Existing active-work Pause/Cancel/owned-stop
routes stay reachable. Reading from Save/Discard or operation consent declines
that prompt and never supplies another save, discard, reset or execution intent.

Source/editorial candidate identities are in
[the G103 identity](patches/LRN-01G103-reviewed-identity.json). The prior117topic
objects and their history remain separately pinned. Source identity, candidate
content review, synthetic component checks, visible normal entry, actual saved
operation, native/source ownership, package and independent novice review are
different evidence levels. One integrated final S5 follows completed source,
contract/map integration and owned-diff review; there are no per-helper testing
or commit campaigns. Current test/capture state is not started. Preserve existing
actual/source/private/release/recovery holds and all retained failed evidence.
