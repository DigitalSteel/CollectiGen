# Projection-repair interrupted recovery — D0B evaluation

Evaluated source `2e76f70b`, 2026-10-29. This closes the bounded Evaluate child,
not BUG-321 or the full Learning milestone. [Retained receipt](patches/LRN-01G24D0B-EVALUATION.json)
contains the exact executed script, primary source pins, original/generated
store bytes, journal witnesses and results. No production code or tests changed.

Product fit: make repair guidance honest about unfinished transactions and the
next safe action, while preserving user facts, corrections and recovery evidence.
Reuse canonical verified writers, journal snapshots and the existing page's
restore interaction. No actual rules,Knowledge,images,libraries,Local Only,
retained fixtures,native Root/Reader,process-kill,host/first-write/admission or
packaging trial occurred. C3A/G16 and dirty writer/startup ownership stay held.

## Evidence and exact limits

22 sequential source/component checks completed: nine persisted states for each
of repair and Undo;one new-Apply-while-pending case;two resume checks;one normal
backup/copy control. Each state used a fresh generated store/journal pair. The
states were all-before,partial-after,all-after without finish,diverged,missing,
unavailable,unexpected target,missing snapshot and modified snapshot. Source and
input identities were frozen before each recovery attempt. Successful canonical
apply/Undo records were reconstructed into unfinished states. This is not an
observed interruption,proof of exact native crash timing,or installed startup.

All18 pending operations remained applying. The existing intent-migration adapter
returned empty and left their journals/stores unchanged. Ordinary Restore found
no completed repair for pending repair cases. For pending Undo,partial/all-after
or unsafe states refused;all-before Undo ran another ordinary Undo,changed both
stores and left the earlier unfinished Undo applying. A fresh valid reviewed
Apply also completed while an older repair remained applying. Diverged,missing,
unavailable and unexpected-target fixtures preserved their current stores and
unrelated sentinel. Refusal alone does not establish a usable recovery route.

OperationJournal.resume changed bookkeeping only for both kinds. The normal
Apply control created per-store backups whose bytes matched both originals;
stock copy2 into separate generated recovery files reproduced those bytes.
Backups are not proven lost. Nor does a successful control prove both backups
exist at every earlier interruption point. No manual copy was used to pretend
the pending operation had been recovered through the ordinary application UI.

The generic image-history whitelist excludes repair kinds;metadata backup restore
requires an image/sidecar plan. These source-inspected services must not be
commandeered for rules. The intent adapter is a useful domain-specific reference,
but filters its own kind and does not cover repair Undo. Existing journal
load_verified_snapshot already provides bounded digest/canonical-JSON validation.
Use that stock primitive rather than another journal or snapshot format.

## D0C frozen connected correction

One coordinator owns BUG-321 correction in core/projection_rule_repair.py,
the existing Automation parent repair panel/Restore handler,and focused tests,
contracts,map/journey/evidence only. Do not modify dirty TagDatabase,conversion,
AppState,main_window,native admission or shared image-history owners. No new Help
article,layout rework,generic history framework or C3A planning child belongs here.

Add repair-domain pending inspection and a guarded interrupted-operation recovery
adapter covering both REPAIR_KIND and REPAIR_UNDO_KIND. Detect pending work before
ordinary repair review/apply/Undo;do not silently accept another transaction or
report an unfinished repair as completed/recoverable. Retain BUG-322's reviewed
proof and verified-save guards. Read-only status must expose a hold and next step.

Use the existing restore action as the explicit review/confirmation entry for
pending recovery,with wording that distinguishes it from completed Undo. A user
may Cancel with no changes. Do not automatically mutate on service/page startup.
Valid recovery returns each interrupted operation to its own recorded before
state and records an honest failed/rolled-back outcome;it never declares the
original repair successful. Interrupted Undo returns to pre-Undo repaired records,
retains the original completed repair's eligibility,and permits a later explicit
ordinary Undo only after the unfinished Undo is settled. Never blindly replay it.

Validate every pending operation and all required snapshots before the first
write:allowed exact store paths,unique targets,expected/count completeness,
kind/status and the original repair link for Undo,known schema and verified
bounded snapshot digests. Refuse unknown/missing/invalid evidence and incomplete
begin-only/change-prefix records rather than inventing a before state. Preserve
unknown fields. Read current files and accept only exact recorded before/after
semantic states;diverged,missing/unavailable,unexpected/aliased/reparse targets,
contradictory or overlapping pending operations stay held with evidence intact.
Do not infer an absent-file state from a missing target without a trusted witness.

Reuse existing canonical JSON/store codecs and atomic write helpers. Recheck
current authority immediately before writes;capture original raw bytes for
rollback. Do not rewrite already-before stores. Read back every changed store.
If a later recovery write fails,restore only acknowledged owned writes under a
stale guard;preserve newer external changes and keep unresolved recovery held.
Keep original snapshots and failed evidence. Semantic recovery must not be sold
as original-serialization recovery;the new raw-byte rollback has a separate proof.

Existing enrollment/admission holds remain authoritative. Do not bypass a bound
native authority or edit/reconfigure admission to make fixtures pass. Enrolled
native recovery is held unless its existing authority admits the exact operation;
no native/Root/Reader trial is authorized by this child. Generated detached
component acceptance does not establish host/concurrent/first-write qualification.

Acceptance includes both kinds' before/partial/after states,all18 D0B variants,
missing/incomplete/duplicate/corrupt evidence,linked-Undo semantics,new mutation
holds,untouched newer data,failure after the first acknowledged recovery write,
raw rollback/readback,idempotence and unknown-field/file-presence preservation.
Use fresh fixtures,not these retained evaluation fixtures. Exercise the existing
visible panel/action through confirmation,Cancel,saved/read-back result,failed
hold,eligible ordinary Undo and reopening in an isolated lightweight source page.
Review both themes at supported1080p and record novice,action,progress/recovery
findings;new synchronous slow work needs the applicable delayed-state evidence.
Retain real native/package/human limits and source recovery artifacts explicitly.

## D0B historical exit and next action

D0B is complete with reproduced recovery/admission gaps and a positive stock
backup control. BUG-321 remains open for D0C implementation. D1 repair-writing
guidance still waits on recovery qualification;BUG-322's source fix remains.
Full LRN,full UI journeys,native/package/human and private-completeness/export/
deployment/push/CI remain incomplete. Next: implement D0C's connected pending hold
and explicit recovery using existing services,then evaluate its frozen criteria.


## G24D0C connected recovery result — 2026-10-29

Source implementation complete for the frozen detached/unbound boundary. Pending
repair or Undo now blocks new review/apply/Undo and exposes Review Interrupted
Rule Recovery in the existing Automation panel. Explicit confirmation can be
declined without writes. Confirmed recovery verifies intact journal records,
complete unique exact store targets, bounded verified snapshots, supported
payloads, original completed-repair linkage for Undo and current before/after
state before writing. Reparse/alias, missing, invalid, diverged and overlapping
evidence stays held. Unknown fields and newer external corrections are preserved.
Enrolled/native authority remains explicitly held; no admission bypass was added.

The adapter reuses stock codecs/snapshot guards/atomic JSON writes. It does not
rewrite already-before stores, reads back each write, rechecks the whole observed
read-set and journal, and rolls back only acknowledged owned writes still matching
the expected bytes. A visible terminal-record acknowledgement failure preserves
the recovered data and holds the service for reload/review. A recovered interrupted
operation is marked failed/rolled back, never successful. Interrupted Undo returns
to pre-Undo repaired records and preserves a later explicit ordinary Undo.
Snapshots and failed evidence remain. Semantic recovery and raw in-process
rollback are distinct; this is not cross-process locking or crash consistency.

The page reuses its existing operation reservation, ProgressCallTask, worker pool,
shared progress/footer and Close waiting protocol. It shows an actual phase,
elapsed time and moving unknown-total activity; verified writes cannot be
cancelled after confirmation. Source tests exercise the actual page controls,
confirmation, No, saved/read-back completion, fresh review, ordinary Undo, failed
hold, More Status details, responsive input and direct page shutdown protocol.
The generated service is deliberately unbound and AppState reservation methods
are bound to a fixture state; no native AppState/Root/Reader was constructed.

Exact source checkpoint:92 passed,1 skipped in50.17s. The skipped real hardlink
fixture was denied by Windows; an injected samefile guard check passes but does
not qualify real hardlink behavior. Ten Windows Qt cases plus two More Status
disclosure cases pass; all26 light/dark captures were directly reviewed at a
1920x1080 logical screen,DPR2. Pending action, confirmation, delayed state,
completion and full failure reason are readable. Existing fresh-repair jargon
and empty table area remain conditional D1 guidance findings. No independent
novice, full keyboard/accessibility, slow physical storage, process interruption,
interprocess, native/package/host/first-write qualification is claimed.

A broader affected run retained189 passes,one failure and one deliberately
deselected prior contract-drift test. The failure is the existing dirty modifier
owner's Legacy composed Tag is unavailable guard against the old save_rule
expectation; no recovery frames caused it. The deselected guided-setup test
expects an immediate intake call removed in unrelated dirty main_window work.
Neither is silently waived as passed or fixed here. Full LRN-01H source
completeness still requires those owners' reconciliation. Earlier harness hangs,
wrong progress expectation and QPlainTextEdit disclosure lookup are retained;
their corrected exact-visible drivers and stock-reader checks now pass.

[Pinned source review](patches/LRN-01G24D0C-source-review.json) retains source,
result/capture identities and limits. The zero-context source patch and separate
raw preimage/candidate copies passed inverse/forward rehearsal in disposable
copies. No source deployment, export, push, CI or version bump: shared dirty
source/private-completeness gates remain. BUG-321's source correction is complete;
native interrupted recovery remains held. Full LRN and the broader UI journey
remain open. C3A/G16 and retained fixtures were untouched.

Codex update check returned available for installed26.1023.51421/build22530,
with no available version/build identity. No supported installer/restart tool
is exposed. All owned workers are settled. Finish this local checkpoint,then
hold new implementation until the user updates and restarts Codex. Exact resume:
recheck update/ownership and begin frozen LRN-01G24D1; do not repeat D0C fixtures
or start native/probe/Root/Reader work.
