# LRN-01G44A2A - Ingest preflight exit readiness source correction

2026-10-30; source base37dffd70. Source implemented; Evaluate partial.
[Frozen admission](LEARNING_INGEST_PREFLIGHT_ADMISSION.md).
[Source/component review](patches/LRN-01G44A2A-source-review.json).

Product fit: keep duplicate results and independent notes owned while Ingest exit
waits. Reuse the registered preflight lifecycle, stock Qt signal and existing page
notifier; preserve accepted-write custody, user intent and recovery authority.

## Owned behavior and source composition

Only preflight-specific hunks in IngestPage.has_active_background_work and
request_background_shutdown change. A registered _closed=False preflight remains
busy even when its own task is absent. This means exit readiness, not active compute.
Shutdown remembers that ownership before guarded rejection and connects existing
finished once per exact dialog with Qt.QueuedConnection. A small per-dialog waiting
state relays delayed completion to the original page notifier. Immediate closure
uses its existing zero-delay recheck, avoiding a duplicate finished notification.
The original notifier rechecks all page work before emitting. Returning a child
result does not automatically finish its outer owner or replay any intent.

The stock queued finished(int) to no-argument notifier path is independently
verified with an actual QDialog. No new broker, worker, writer or timer service.
Parent completion, nested review/writers/tasks and MainWindow remain unchanged.
AST comparison excludes exactly the two admitted methods and proves all other
source unchanged. HEAD and working-preimage transforms have identical owned
deltas. Four unrelated preparation-queue lines remain working and are absent from
the commit candidate; the dirty whole Ingest/MainWindow composition is not adopted.

## Verification and honest limits

Final focused run:123 passes =11 new Ingest component cases+60 outer custody+
39 inner write custody+12 original preflight consumers+1 existing state-scan
shutdown control. New tests use actual original Ingest methods on a QWidget shell,
skipping its full constructor, and actual parent/review constructors with automatic
scope scan kickoff suppressed. Held mark/recycle adapters perform no file IO.
Separate consumer fixtures use temporary generated PNG/cache/decision files only.

Both preparation/gallery purposes preserve pending accepted observers/results;
repeated requests do not duplicate delayed notification. Known child result stays
busy until deliberate outer completion. Idle/read-only close drains, reading refusal
retains intent and owner, and replacement/other work blocks the deferred recheck.
All generated held managers release once and physically drain.

Initial fixture attempted to assign a frozen context field:1pass/4fail/6errors,
retained. Replace the dataclass context explicitly;11 focused cases then pass.
Final123case regression passes. Initial source-recovery comparison used raw bytes
across Git CRLF conversion; normalized before/after identities are the proper source
comparison. Disposable inverse/forward recovery now passes for both owned source
files. This does not establish installed/user-data/interrupted-process recovery.

Four Windows component cases,12 inspected captures at supported1920x1080 logical,
DPR2/SegoeUI10:dark/light pending/known mark and recycle. Review sheet plus full
waiting/result captures inspected. Existing scoped elapsed1s/unknown-total activity,
concise outer wait instruction and known result remain readable;no new controls or
layout. Compare stock history custody/shared activity placement. Blank zero-scope
parent and preview-unavailable pairs are explained synthetic fixture states, not
normal-entry or novice proof. Existing weak light borders stay with UI-06/shared
theme;no unrelated style edit. Existing G44A1 note captures remain unchanged source
evidence, not new normal-entry acceptance.

Planner maps the whole Ingest file to492modules/smoke; exact two-method dependency
review selects focused cases rather than broad unrelated checks. Journey remains
partial. Original modal entry, full Ingest/global shutdown, actual data, native,
package/startup/Close, installed recovery, accessibility and novice acceptance remain
open. No approved runnable checkpoint/version change or release claim.

## Selection and next action

G44A2A selected severity-first after completed admission;single primary. G44B is
independently ready for exact preflight guidance/check map. No new planning children
for C3A;it stays blocked and all fixtures/G16/G31/privacy holds stay untouched.
No actual reset,probe,Root/Reader trial,Local Only access,deployment/export/push/CI.
Clean composition/shared Pack/private completeness/native/package/recovery gates
remain. Source checkpoint can be committed while these criteria remain open.
Census193 and corpus59/rev38/52 contexts unchanged;full LRN/G/H remains active.
Supported app update checked once:26.1027.30824/build22943 current. Usage observed
24percent remaining in the applicable10080minute window;no setting change.
