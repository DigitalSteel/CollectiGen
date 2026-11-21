# LRN-01G44A2 - Ingest preflight source admission

2026-10-30; source base dd780047. Plan/source admission complete.
[Static receipt](patches/LRN-01G44A2-source-admission.json).
[Parent custody correction](LEARNING_DUPLICATE_PREFLIGHT_CUSTODY_FIX.md).

Product fit: preserve accepted duplicate-review results through Ingest exit readiness.
Reuse the registered preflight lifetime, stock Qt completion signal and existing
page notifier; preserve user intent, reading refusal and scoped recovery authority.

## Evidence and admitted boundary

Static AST/hash/git inspection only; no application imports or runtime tests.
The whole Ingest file is dirty. Its has_active_background_work method matches HEAD.
Its request_background_shutdown method matches HEAD after removing exactly the
unrelated queue assignment and conditional cancel_all/requested=True statements
(four source lines). Preserve those working lines and exclude them from the candidate.
Do not adopt the whole file. Ten frozen input hashes and method AST identities are
retained in the receipt. The MainWindow Ingest close branch matches HEAD; the whole
dirty MainWindow file remains reference-only, with no global shutdown qualification.

The current busy check sees preflight._task, missing nested accepted work. Shutdown
calls guarded reject, but neither busy visibility nor its requested flag reflects
the retained outer owner. MainWindow requests Ingest shutdown only after that busy
check. The existing modal launcher clears registration, schedules deleteLater and
renders in finally; it has no dedicated finished-to-page notification. It was read,
not executed, and is not admitted for editing.

Stock reuse reviewed: history_workflow retains dialog owners across refusal;
video_ingest_dialog exposes page busy/shutdown lifecycle; Ingest's existing
_notify_background_work_finished rechecks all work before emitting. G44A1 leaves
_closed=False and registration intact on refusal and releases exact registration
before finished on safe completion. Qt queued finished delivery is the smallest
candidate relay; no new broker, worker or scheduler is justified.

## G44A2A frozen executable child

Ready Implement/Evaluate, parent G44A2. Own only preflight-specific hunks in
IngestPage.has_active_background_work and request_background_shutdown, plus new
tests/test_ingest_preflight_custody_ui.py and proportional evidence/docs. Before
coding, verify that test path is unowned and freeze the implementation check map.

Treat registered nonclosed preflight ownership as busy exit readiness, including
returned child results or refused reading; this is not a CPU/GPU activity claim.
Retain defensive own-task visibility. Record requested ownership before reject.
Connect existing finished once per exact dialog to the existing page notifier
using Qt.QueuedConnection, before rejection. First prove stock finished(int) to
no-argument notifier delivery with an actual synthetic QDialog. Repeated shutdown
must not add duplicate connections. Keep the existing zero-delay notifier and
unrelated queue, media, video, batch and history behavior. Do not auto-complete the
parent when a child returns; later deliberate outer completion remains required.

Use actual original methods on a lightweight synthetic QWidget owner, without the
full Ingest constructor. Use actual G44A1 preflight/review constructors with automatic
scan kickoff suppressed, generated no-IO held mark/recycle adapters and stock jobs.
No MainWindow/Root/Reader launch, actual resets, image operations or native trials.

Frozen checks cover both preparation/gallery purposes: pending mark/recycle retains
busy/requested/observer/result and emits no early finish; returned known result
stays busy until deliberate outer completion; queued notification follows child
and outer result/registration release, exactly once across repeated requests;
idle preflight drains; read-only cancellation preserves detach with physical manager
drain; reading refusal retains owner and intent without replay; unrelated work
blocks final notification; replacement registration survives. Preserve parent
completion methods, writers, task/coordinator and MainWindow source.

Build HEAD-based and working-preimage transforms independently; prove identical
owned deltas, preserve all four queue lines and every unrelated residual. Run
focused new cases and affected preflight/inner custody consumers as warranted;
reuse valid unchanged evidence. Use owned verification planning, source inverse/
forward recovery, and proportional documentation/map/journey checks. Normal modal
entry, global shutdown, installed recovery, native/package and novice acceptance
remain open; synthetic component checks cannot qualify them.

## Selection and limits

G44A2 selected as severity-first ready admission after G44A1. G44B guidance remains
independently ready. C3A stays blocked; fixtures, G16/G31 owner holds and Local Only
remain untouched. No probes, actual resets or Root/Reader trials. Single primary.
Supported app update check:26.1027.30824/build22943 up to date, once this review.
No application behavior, deployment, export, push or CI claim. Clean composition,
shared Pack/private completeness and native/package/recovery gates remain.
Census unchanged:193=9 infrastructure+42 joins+2 legacy+2 holds+1 reviewed-open+
137 initial. Corpus unchanged:59 topics/rev38/52 contexts. Full LRN/G/H stays open.
