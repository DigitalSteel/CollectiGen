# Read-only Merge inspection: connected source workflow

TRN-12C, 2026-11-03; implementation follows the
[frozen workspace contract](TRAINER_MERGE_WORKSPACE_PLAN.md).

Training Overview now offers Inspect Merge Inputs. The original connector opens
or raises one retained child. Add/Remove selects two to four explicit files;
Inspect reads/hashes them through the canonical inspector and shared coordinator.
Family/base declarations, precision, bounded target details and structural
issues are separate from production qualification. All three operation choices
retain a visible execution hold. No writer, output destination, runtime, model
loading/acquisition, registry or settings persistence is reachable from this UI.

## Core reuse and source ownership

The existing preflight's operation/family/base/layout/rank/size comparison body
was extracted text-exact into `_compare_inputs`. Both old preflight and new
`inspect_merge_inputs` call that owner; no comparison policy or math was added.
The new pure review has no destination/capacity query and rechecks exact selected
content identities after initial inspection. It uses the same cancellation and
safe resource reader; unknown formats produce a generic UI failure rather than
echoing raw metadata. The 70-case Merge math/publication/recovery campaign is
retained; the moved body proof and direct read-only comparison tests bound reuse.

Owned app files: core/training_merge_files.py, new qt_app/training_merge_dialog.py,
and narrow entry/lifecycle additions in training_page.py/training_workspace.py.
Existing page entry source matched HEAD after normal line-ending comparison.
Unrelated workers, job progress, background coordinator, theme, MainWindow,
AppState and shared writer changes remain excluded. The isolated tested graph
uses committed dependency bytes plus the owned candidate, not the dirty checkout.

## Lifetime, reading and recovery

Use CoordinatedCallTask, an original execution scope and WindowJobProgress.
Phase/elapsed/cancellation feedback remains until original physical drain,
including terminal delivery before drain and unconfirmed start errors. Stop and
Close settle marked independent reading before setting cancellation or intent.
Busy Close requests safe cancellation but requires deliberate later Close;
no automatic completion/retry. Source/operation edits clear stale results only
when idle. Help/F1 is an ordinary retained ContextHelpButton guide; technical
identities and target summaries are disclosed instead of crowding the default.

Training page shutdown asks this child before its existing cleanup. A refusal
retains the child/global hold; a completed ordinary Close clears that exact
owner. Existing Training preparation, review and run shutdown logic stays intact.
No normal Root/Reader/global native shutdown qualification is inferred.

## Frozen final evidence

Final validation uses generated safetensors only: new read-only core cases;
paired light/dark original TrainingPage plus original connector source routes;
real Qt widget multi-file chooser, Inspect/result/details/F1/operation holds;
delayed original coordinated jobs with reading refusal, Stop/Close/physical
drain and deliberate retry; chooser cancellation/error/incompatibility; and three
affected existing Training page shutdown cases. No prior passing Merge campaign
is rerun. The unrelated catalog/controller factories are source-host adapters,
not a normal application shell. Slow/error component cases use a chooser seam;
the primary source-entry route uses real visible Qt chooser controls. This does
not qualify the Windows native picker or live/default/installed profiles.

Captured states get coordinator heuristic New User Workflow review at 1080p,
using Training package/Models inspection hierarchy and the shared UI contract.
No uncoached novice study, AT/DPI/native/package acceptance is claimed. The
journey stays partial for those boundaries, even when source checks pass.
Full source/result/capture identities, failures and review limitations are in
[the evidence receipt](patches/TRN-12C-evidence.json).

TRN-12C source implementation can advance independently of GPU qualification;
whole TRN-12 remains incomplete for real production operations, scale, quality,
native/package and novice acceptance. Deployment needs a separately admitted
target and verified rollback artifact. This private source-only scope performs
no install, deployment, public export/push or CI. No actual private/default/Local
Only data, Root/Reader, probe, C3A or retained fixture was read or changed.

Product fit: make an offline model-operation decision understandable through
existing Training/Models/job owners, preserving originals and explicit execution.

## Final results, visual findings and limits

Twenty new cases plus three affected Training regressions now pass: 14 core,
six paired-theme UI and three shutdown cases. Retain the 17 unaffected core/page
passes from the first functional run; six current UI passes qualify the final
dialog. No unchanged core/page/old 70-case Merge campaign was rerun.

Initial source collection failed because a namespace-only initializer omitted an
existing shared timing export; no functional cases ran. Restoring the exact
committed core module initializer resolved collection without constructing AppState,
Root or Reader. The first functional run exposed activation-assisted F1 fixture
focus and a refusing reader incorrectly created before admission. Correct only
those four failed cases. Visual review then found stale reading-refusal feedback
after legitimate retry; fixed through clear_learning_action_notice. Only the six
UI cases invalidated by that fix, settled-layout/font ordering and full-scroll
evidence ran again. All original failed/invalidated source, results and frames
are retained; no same-input retry is treated as a fix.

Twenty-eight final frames were inspected at supported light/dark 1080p bounds.
The initial Details/header clipping was a pre-layout/font-ordering capture,
resolved by installing the stock font before construction and allowing layout
delivery; no shared header/disclosure code changed. Final Details and Training
entry labels are readable. Top plus bottom Help captures cover all three headings
and complete guidance. The old reading notice is absent after Stop/retry.
One primary Inspect action, read-only consequences and persistent execution hold
remain clear; technical hashes/targets stay behind Details. Spacious input-list
layout is intentionally retained rather than adding unrelated controls.

This is coordinator heuristic review, not an uncoached novice/AT/DPI study.
F1 uses explicit source-window activation. The source host adapts only unrelated
catalog/controller factories; normal Root/Reader/default-profile composition,
Windows native picker, installed package, Learning Library/search and independent
novice acceptance remain untested. UI_JOURNEYS/review remain partial for these
boundaries. This is a qualified source milestone, not a deployed Merge feature.
Next exact acceptance is original-host composition/novice review when separately
admitted, not another unchanged source recampaign or enabling component execution.
