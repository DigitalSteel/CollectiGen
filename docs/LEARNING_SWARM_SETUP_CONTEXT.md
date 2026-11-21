# LRN-01G23D — Local Swarm setup reading and import boundary

Plan-only review at `2bddb54d`, 2026-10-29. The
[static record](LEARNING_SWARM_SETUP_BOUNDARY_REVIEW.json) pins source inputs.
No application imports, constructors, file chooser, user files, live API calls,
model access or application tests occurred. C3A and retained fixtures stay held.

Product fit: help users reuse chosen local preset text without confusing source
names or omitted syntax with executable model choices. Reuse the existing
Generate guide, shared reading/save helpers, bounded parser, source recheck and
canonical recipe writer; preserve independent edits, evidence and recovery.

## Instructional decision

Reuse `SECTION_HELP['generate']` and `learning:generation` through the existing
`generate` context. The Generate guide already names Saved Setups → Create from
SwarmUI Preset → Source Presets → Choose SwarmUI File, optional ordered blocks,
explicit conflict choices, omissions, exact model matching and retained import
details. The source dialog already explains selected local JSON and no live
account import. A separate article/context is not justified. Corpus remains
37 articles/revision16/30 contexts. Do not change or duplicate bundled articles.

Freeze the small missing guide paragraph before application edits: refreshing or
changing a file retains authored words but requires accepting current source and
reviewing again; unsupported/dynamic fields remain inert evidence; a source name
is not exact resource authority. Distinguish Save Note, saved setup publication,
later Apply, export and generation. Explain refused reading actions and deliberate
same-operation retry after an uncertain save. Keep local-file import separate
from `SwarmPresetImportDialog`, whose combined live-account API is excluded.

## Source findings and smallest reusable path

`SwarmSetupFileDialog` inherits the manual save flow but has not opted into
`learning_context`. G23C1 supplies the explicit opt-in; use `generate` and an
accurate local-file role title. Preserve exact manual defaults and unrelated
subclass exclusion. Shared Help/Library/Find/Return and note protection are the
existing mechanism, not a reason for another reader or tutorial framework.

`save_reviewed` currently computes its source marker and may clear
`_operation_recipe` before calling the base. Once reading is enabled, preflight
must happen before those effects. Refusal preserves marker, operation ID, recipe,
source review, composition order/conflict choices, exact matches and authored
text. Preserve deliberate marker changes after genuinely changed source; a
same-source uncertain publication must not create a second saved file.

`reject` currently sets `_closing` and requests cancellation before inherited
veto. Preflight must precede both effects. A busy save veto must not silently
cancel the source task or poison later source delivery. Assess all public exits
(reject, close, accept, done and Escape) against the existing shared lifetime
pattern; no new generic ownership protocol is authorized.

The separate `_source_task` is an IO `CoordinatedCallTask`. Both terminal handlers
currently return early while `_closing`; a cancellation request is not physical
return. Bind this exact source worker to the existing deferred-close/drain owner,
retaining its handle until return, suppressing stale UI effects and finishing
Close only after safe settlement. Do not restart a timed-out observation. Keep
note/search reading distinct from JSON-source reading. This is a source finding
and implementation prerequisite, not claimed reproduced runtime failure.

Canonical `_check_import_source` already rechecks the exact applied file;
`_publish_reviewed_recipe` writes selected/composed evidence through
`save_named_recipe`. Preserve those authorities. A confirmed save that stays
open must lock the whole task tabs and name, not just base `setup_scroll`.
Finish acknowledges the known saved path without another publication.

## G23D1 frozen executable child

One coordinator owns the narrow local-file dialog opt-in, pre-effect guards,
source-worker lifetime and full-control saved completion; the existing Generate
guide paragraph; a new `tests/test_learning_swarm_setup_ui.py`; affected journey,
manifest/map and evidence references only. Base/common helpers may change only
for a demonstrated unmet reusable requirement; no parser/writer redesign.

Use generated temporary JSON exports and recipe/Learning stores only. The
lightweight Swarm dialog may be constructed against those fixtures. Registered
resource matching uses synthetic exact-resource seams; actual resource picker,
model files, live profiles, selected user exports, account APIs, Root/Reader,
Organizer and retained fixtures stay outside execution authority. Reading Help
must not implicitly choose/read a source file or call an import service.

Freeze checks before coding:

- Real visible Source Presets → single choice or optional combination → explicit
  differing-setting choices → Reusable Setup → Review → canonical temporary save
  and reload, with ordered source evidence and inert omissions preserved.
- Help button/F1 → existing Generate guide → Library/Find/Return in both themes;
  source selection, edits, review and exact-match decisions survive reading.
- Dirty note/failed note save/search drain veto every exit and Save before any
  marker, cancellation or `_closing` mutation. No replay after refusal.
- Event-held real IO source read: Stop and Close request cancellation, keep
  ownership through physical return, prevent duplicate read/save and stale
  delivery; settle without a new task. Demonstrate launch-failure and normal
  return as separate states. Reuse stock scoped activity/elapsed feedback.
- Changed/missing/malformed export holds save; refresh and explicit reacceptance
  retain authored corrections. Preserve optional combination/conflict review and
  exact model correspondence. Synthetic resource checks are not real model proof.
- Real IO save scope/progress; known-saved all-tab lock and Finish once; failure
  before publication and uncertain acknowledgement retry retain one operation
  and one file. A genuinely changed source deliberately gets a new operation.

Reuse `test_swarm_setup_file_ui.py`, `test_swarm_setup_file_journey_ui.py` and
`test_swarm_setup_file_import.py`; select affected nodes after the verification
planner. Existing tests are source references, not fresh evidence. Reuse G23C1
base behavior only with matching pins. No arbitrary full-suite/scale cycles.

Use `generate-compose-imported-swarm-presets` and
`find-local-workspace-help`, comparing the mature manual/image/owner setup states.
The connection-only `generation-swarm-setup-return` is a different workflow. Capture first entry, single/composed decisions,
Help/Library return, source-read drain, save/known-saved and stale recovery at
supported1080p/dark/light. Review visible hierarchy, optional complexity, exact
source/omission status and next actions; technical checks alone cannot establish
novice comprehension. Retain failed receipts and exact source/artifact pins.

## Exit and remaining gates

G23D Plan ends with this reuse decision, one D1 scope and the pinned static
record. D1 has not run. No application version changes for this planning step.
D1 source recovery must be verified separately from deployable rollback.
FullLRN/G/H, native entry, fonts/accessibility/human comprehension, shared Pack
source closure/private completeness, package/export/deployment/push/CI remain
open. C3A, G16 and retained fixture holds remain unchanged. Next: implement D1
under this finite boundary, then evaluate its actual results without inflating
source evidence into whole-milestone acceptance.

## G23D1 source result — 2026-10-29

Local Swarm setup Help/F1 opens the existing Generate import subsection directly;
Library reuses `learning:generation`. No new article/context:corpus37/revision16/
30 contexts unchanged. Reading veto precedes source-marker/cancellation effects.
Source IO cancellation retains its observer and task until physical return;
visible scoped activity/elapsed and stopping feedback settle before Close.
Confirmed saves lock every task tab/name;Finish never republishes. Canonical
parser,source identity/recheck,ordered evidence and writer remain unchanged.

The planning record's SECTION_HELP label was imprecise:Generate actually lives
in WORKSPACE_HELP. An explicit optional base text argument reuses its exact
local import subsection;manual/owner defaults remain intact. Initial full-guide
landing and hidden source activity were found in captures and fixed before
final qualification. Prior failures/captures remain retained.

See [review](patches/LRN-01G23D1-review.md),
[source receipt](patches/LRN-01G23D1-source-review.json) and
[execution receipt](patches/LRN-01G23D1-execution.json).31 new focused cases and
9 existing local-file UI cases pass on final source;26 final dark/light captures
reviewed,zero geometry issues. All267 final affected checks pass;the exact results are pinned in the receipts.
Actual Saved Generation Setups entry reaches a temporary saved artifact and
Keep for Later;late-note/save interleaving remains defensive component evidence.
Source-only forward/inverse recovery is exact,not deployable rollback.

No live/private file,account,model,native Root/Reader or retained fixture access.
FullLRN/G/H,context coverage,font/accessibility/novice,shared Pack source/private
completeness,export/package/version/What's New/deploy/push/CI remain incomplete.
C3A/G16 held. Next:reconcile remaining LRN-01G/H criteria against current matrix,
selecting one dependency-safe unmet outcome without changing existing holds.
