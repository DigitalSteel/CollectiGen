# Trainer Merge first workspace: frozen inspection contract

TRN-12B planning deliverable, 2026-11-03. Implementation belongs to TRN-12C.
This document enables no Merge, model loading, acquisition or Training launch.

## Dependency and source decision

TRN-12A completed the required independent component review and metadata-path
containment. The source baseline is commit `d392c3c4`. All Anima/Krea production
operation cells in `training_merge.capability` still return unqualified. A user
must not gain a component execution path merely because the new window exists.
Inspection and an honest qualification explanation do not require GPU training,
normal FLOW-01 continuity, C3A, installed model resources or Root/Reader trials.

Current clean owners: `qt_app/training_page.py::TrainingPage` holds Training's
overview actions and Prepare/Run/Evaluate stages. `qt_app/training_workspace.py`
connects section signals to the shell/Models/Setup owners. `CoordinatedCallTask`
already provides cancellable managed background calls. Reuse those entry/job
owners, the shared PageHeader/EmptyStatePanel/status/details language, ordinary
Qt file selection and `inspect_merge_file`; do not add another registry, worker,
model parser, output writer, persistent settings store or custom orchestrator.

The header inspection hashes selected files with cancellation; it is not merely
a cheap filename lookup. Show progress. Core family/base values are declarations,
never architecture/license/quality proof. Current metadata containing machine-local
paths is held by the canonical predicate without raw values entering issue text.

## One connected UI scope

Training Overview gets the secondary action **Inspect Merge Inputs…**, beside
the existing Models/Trainer Setup actions. It opens one retained child window;
repeated activation raises the same window and preserves its source list/results.
It must not displace Prepare Training, Run History or the three primary stages.
The closest mature hierarchy is the Training package review/Models inspection:
goal and selected scope first, one main action, persistent readable status,
technical details disclosed. This is a utility, not a fourth training stage.

Window title: **Inspect Merge Inputs**. Intro: **Check model files before planning
a merge. This inspection does not create or change a model.** The operation
selector has **Combine LoRAs**, **Blend checkpoints**, **Bake LoRAs into a checkpoint**.
The latter two stay selectable for truthful capability explanation, not execution.
Provide Add Files and Remove Selected; require two to four explicit safetensors
inputs before Inspect. Cancelled file selection changes nothing. Do not scan
model folders, default/profile data, libraries or connected tools automatically.

**Inspect** is the primary action when a valid count is selected. During inspection,
show the current file/count and bounded cancellation feedback; disable selection
and operation edits so results cannot silently change scope. **Stop inspection**
requests cancellation and retains the owner until physical drain. Closing while
busy follows the existing manager/child lifetime protocol; never orphan work or
auto-restart after a refusal. A deliberate later Inspect is required to retry.

Results show selected filename, declared family, declared exact base hash,
input precision/targets and per-file issues. Hide long tensor/header data in
Details; do not dump raw metadata or machine-local path values into status.
The operation summary separates **Input inspection complete** from
**Merge execution unavailable — this family/operation has not been qualified**.
Never display Ready to Merge, enable a merge button, collect an output destination,
write receipts/model files, register an artifact, call execute_component_merge,
or treat missing execution support as a user data error. All production holds
stay visible even if structural input checks pass.

If inputs differ in family, declared base hash or target layout, explain the exact
incompatibility; do not silently drop targets or offer architecture conversion.
No duplicate math/compatibility algorithm: reuse core inspection facts and
canonical preflight comparison logic through a pure inspection seam if required.
That seam must not fabricate a destination or run the output/disk writer path.
Name any unmet core requirement before adding it and keep it inside TRN-12C.

Source choices/results are in-memory for this window only; no implicit saved plan
or MRU path store. A changed list/operation clears stale results and requires a
new Inspect. Cancelled, failed and source-changed reads preserve selected files,
show a truthful no-output state and offer manual Inspect again. Successful
inspection also keeps the originals untouched. Models remains the existing
catalog route; unknown installed resources never cause downloads or auto-load.

## Ownership and implementation boundary

TRN-12C owns one new `qt_app/training_merge_dialog.py`, focused new component/UI
tests, one action/signal in TrainingPage and one retained-window connection in
training_workspace. At execution recheck those two entry files for intervening
work; a new foreign hunk gets an exact reviewable handoff, not takeover by age.
Core service edits, if genuinely needed for read-only comparison, are bounded to
the existing Merge owner and receive separate explicit criteria before coding.
Do not edit main_window, AppState, package/configuration shared writers, Training
controller, Setup, installed distributions or the new publication workflow.

Add an affected UI_JOURNEYS contract for the normal Training Overview entry.
Source-component dialog tests alone cannot close normal-host/package/novice
acceptance. Under current authority exercise generated source-host entry only;
leave forbidden Root/Reader/native trials explicit, with no fabricated pass.
All visible states receive the collectigen-ui-review New User Workflow Test;
use light/dark 1080p framing, readable current action/progress/refusal, keyboard
access and accessible names. Reuse existing Help/F1/reading lifetime patterns;
guide links must not dismiss the window or trigger inspection automatically.

## Frozen final validation and acceptance

Freeze TRN-12C's connected change-to-check map once implementation ownership is
confirmed. Build all connected behavior and tests before one final phase:

1. Training Overview entry opens/raises one child; repeat open preserves state;
   normal preparation/run actions still reach their existing owners.
2. Generated two-to-four input files traverse visible Add/Inspect/results; chooser
   cancellation and invalid counts are explained without reads or output writes.
3. Three operation choices retain their own qualification hold. Matching shape or
   metadata never enables execution, registration, download or a destination picker.
4. Unknown family, cross-family/base, unsupported precision/layout, path-bearing
   metadata and malformed files give actionable generic holds without metadata leaks.
5. Slow inspection is off the GUI thread. Stop, Close and deliberate retry retain
   physical ownership/drain and never replay. Changing source bytes is refused.
6. Original files, profile/default data and registry are unchanged; no new output
   bundle appears. Details and Help/F1 preserve state and reading authority.
7. Source-entry light/dark visible-control evidence, narrow affected tests, reviewed
   journey receipt, documentation/map/diff checks pass. Native/package/independent
   novice acceptance remains explicitly separate where it cannot be performed.

Reuse retained Merge math, read-back, recovery and TRN-12A evidence; do not rerun
the unchanged 70-case campaign merely to display existing facts. Add only checks
invalidated by the actual connected implementation. No packaging/deployment gate
is triggered by this planning deliverable. Future deployment needs its own exact
admitted target/rollback/source identity; no release/push follows from this plan.

TRN-12B is complete when this finite contract, dependency/ownership decision and
TRN-12C acceptance are in the canonical roadmap with passing document checks.
TRN-12C is then ready for source implementation; it does not wait for model
execution qualification to explain that qualification is unavailable.
TRN-12 remains open for actual compatible production operations and broader UI,
native/package, precision/scale, lineage, recovery and quality criteria.

Product fit: make an offline model-operation decision understandable through the
existing Training/Models owners while preserving originals and execution authority.
No private/default/Local Only data, models, C3A/retained fixtures, Root/Reader,
native probe, application test, deployment, publication or CI was used by this plan.
