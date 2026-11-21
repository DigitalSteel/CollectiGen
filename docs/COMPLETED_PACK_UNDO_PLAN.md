# Completed-Pack Undo feasibility and implementation boundary

SUITE-06 planning result, October 26, 2026 (America/New_York).
Priority and status remain in [the roadmap](ROADMAP.md). This is a source-based
feasibility result, not production enrollment, execution or UI acceptance.

## Reuse decision

The inverse mechanics already exist. `core/knowledge_pack.py` owns
`select_enrolled_completed_pack`, `undo_enrolled_completed_pack` and
`recover_enrolled_pack`; participant preparation/restoration, exact backups,
atomic receipt publication and read-back belong to the same native engine.
The current completed-import entry requires an exact
`SyntheticPackUndoSandbox` and its checked disposable marker. Do not replace
the engine, delete this guard, manufacture a marker in an ordinary catalog, or
treat the helper's name as proof of production support.

`core/catalog_identity_codec.py` already binds catalog UUID, incarnation UUID,
schema version and the exact identity metadata SHA256, including extensions.
`core/catalog_admission.py` supplies shared exclusion, receipt-history epochs,
pending-operation holds and selected receipt seals. Ordinary native pending-import
recovery already has the marker-free `selected_native_pack_recovery` /
`recover_selected_knowledge_pack_import` route. It explicitly authorizes no
completed-import inverse and must not be repurposed as an Undo bypass.

`core/tag_catalog_connection.py` already creates a real identity in a staged,
explicitly confirmed new/empty catalog and verifies it before publication.
Reopening requires an enrolled catalog. General migration/enrollment of an
existing unheaded legacy catalog is not supplied by that path. First support
can therefore target an already enrolled catalog; it need not invent universal
enrollment or block on SUITE-05's unrelated holistic UI review.

## Exact blockers and dispositions

| ID | Current boundary and evidence | Disposition |
| --- | --- | --- |
| SUITE-06-I1 | `_catalog_stamp` rejects unheaded legacy catalogs; the pure codec's enrollment preparation does not persist or qualify a migration | First target is already enrolled only. Legacy migration stays held; no automatic header issuance or reset |
| SUITE-06-I2 | `SelectedCompletedImport` binds sandbox incarnation and marker hash; `_selected_pack_source` requires that exact sandbox | Missing production read-only completed-receipt selection. SUITE-06A addresses this without granting inverse authority |
| SUITE-06-A1 | `selected_pack_admission` rejects any noncanonical sandbox; selected checkpoints repeatedly revalidate the marker-bound selection | Production completed-inverse admission remains held. Preserve shared exclusion, exact header/receipt epoch and stale guards; do not relax the synthetic gate |
| SUITE-06-R1 | Schema-6 inverse receipts use `synthetic_pack_undo`, carry the marker-bound selection and resume through sandbox admission; the marker-free recovery API handles schema-5 pending/restored imports only | Durable production inverse intent and restart/recovery authority need a separate bounded implementation/qualification after A. Do not relabel synthetic receipts or route them through pending-import recovery |
| SUITE-06-F1 | `undo_enrolled_completed_pack` explicitly refuses `foundation_transition` before inverse publication; tests retain this refusal | Exclude completed Foundation/default replacement Undo. Its lifecycle/default/tracking inverse is not qualified by an ordinary user-Pack result |
| SUITE-06-U1 | `qt_app/knowledge_pack_actions.py` exposes ordinary export/import, not a completed-import review/confirmation workflow | UI entry, preview, explicit confirmation, stale revalidation, saved/reopened result and recovery remain future gates; no button activation in A |
| SUITE-06-C1 | Current inverse refuses if participant bytes no longer equal the imported after state, including an already-restored participant | Settled safety behavior: preserve later corrections by refusal. No semantic merge, selective rollback, automatic retry or global restore |

These are boundaries under SUITE-06, not new defect claims or parallel task boards.
An existing enrolled header alone is insufficient: the selected physical receipt
must be complete, exact schema 5, identity-bound `pack_import`, non-Foundation,
unchanged, and tied to the same durable default baseline. Backup and participant
validation remains native. A receipt's directory/name or a copied catalog UUID
alone never grants authority. Original receipt/backup evidence remains retained.

## SUITE-06A frozen brief: read-only completed-import admission

Implement one native read-only review API in `core/knowledge_pack.py`, with an
immutable result describing the selected enrolled user-Pack import and its holds.
It must not contain an Apply/Undo execution capability. Result means eligible
for subsequent review only, never that production Undo is enabled.

Inputs are one explicit canonical catalog root, one selected managed receipt and
the expected full catalog identity binding from its host. Do not discover a live
catalog, enumerate arbitrary libraries or enroll/migrate a recipient. Tests use
generated production-shaped headers/receipts without a disposable sandbox marker;
fixture construction is not ordinary-host enrollment acceptance.

Reuse normal `catalog_admission` and `RulePairAdmission`, strict identity codec,
`_read_pack_receipt`, `_require_default_baseline` and `_prepare_pack_restore`.
Inspection of `_prepare_pack_restore` confirms it already validates identity-bound
schema-5 participants under ordinary enrolled admission; it does not require the
selected synthetic inverse exemption. Extract only a genuinely shared read-only
validation fragment if needed; do not duplicate receipt parsing/restoration or
generalize the selected mutation admission to make this review pass.

Reject or explicitly hold missing/malformed/wrong identity, replaced incarnation,
changed identity extensions, wrong/out-of-zone/traversal/reparse receipt paths,
wrong schema/kind/status, a changed selected receipt or receipt history, another
pending operation, changed/missing defaults, corrupt/missing backups, and current
participants differing from the original imported after bytes. Hold Foundation
imports before any inverse preparation/publication. Preserve native size/path
limits and its exact participant allowlist. Failure must not create an identity,
backup, receipt, publication or change catalog participants.

Retain the exact identity binding, physical receipt hash, receipt-history epoch,
default evidence and relevant participant observations in the immutable review.
Revalidate identity/history/receipt at the end of the same guarded read, rejecting
concurrent drift. The review is not a durable approval token: any later inverse
must revalidate under its own separately qualified native mutation admission.

Owned code is `core/knowledge_pack.py`; `core/catalog_admission.py` only if a
demonstrated read-only guard gap needs a minimal shared correction. Focused checks
belong in `tests/test_knowledge_pack_records.py`, with a dedicated focused test
module only if it avoids loading unrelated Foundation fixtures. Add only affected
navigation/contract references. Do not change sandbox entry/marker semantics,
schema-6 writers, UI, startup, catalog issuance or background orchestration.

Acceptance is deterministic: a generated already-enrolled, non-Foundation
complete schema-5 user-Pack import yields a correctly pinned read-only result;
the refusal cases above preserve exact participant/header/receipt/backup bytes.
Use canonical exclusion bookkeeping as needed; no claim of zero filesystem calls
or absence of lock bookkeeping. Pin source/fixture identities and retained failure
evidence. Run only new/direct semantic tests and affected existing Undo,
Foundation-refusal and pending-recovery regressions; no arbitrary full suite,
visual test, native-main run or packaging gate is triggered by this core-only step.

## Later gates and stop boundary

After A, evaluate its result before planning one production inverse admission and
durable restart/recovery slice. That slice must reuse the native inverse/restore
mechanics, retain original receipts, publish durable intent before participant
changes, refuse later corrections and verify read-back. Its production receipt
authority must be explicitly defined and qualified; schema-6 synthetic intent is
not silently adopted. Ordinary UI wiring comes after those gates. Foundation
Undo, legacy migration, redo and global rollback remain outside the first flow.

SUITE-06 remains open. A is dependency-safe because it grants no inverse or
enrollment authority; production execution remains blocked by A1/R1/U1, with
I1/F1 excluded from the first target. No actual live catalog, Local Only data,
Undo, recovery, application test or UI was inspected/executed in this plan.
Evidence pins: `.tmp/suite06-feasibility-20261026/PLAN.json`.

Product fit: make a future explicitly reviewed inverse predictable while reusing
canonical storage, identity, admission and recovery and preserving every later
correction and original receipt. Next action is SUITE-06A, not another feasibility
loop or a marker-removal patch.

Planning checks: source definitions/hashes and deterministic documentation checks
pass. Navigation adds zero errors; the shared checkout retains656 identical
baseline errors, recorded in MAP_DELTA.json. Those unrelated targets remain
outside this task. No application test or execution qualification is implied.


## SUITE-06A implemented and evaluated — October 26, 2026

`core.knowledge_pack.review_completed_knowledge_pack_import` now returns the frozen
CompletedPackImportReview for one exact complete identity-bound schema-5 receipt
in an already-enrolled catalog. Its inputs include the host's full identity
binding. The result pins catalog root, receipt-relative identity and SHA256,
receipt-history epoch, default evidence and native participant observations.
There is no Apply, Undo, enrollment or recovery capability in this result.

The API reuses normal catalog/rule-pair admission, strict raw-header identity,
managed receipt parsing, durable default baseline and canonical restore
preparation. It refuses Foundation imports before preparation, pending/restored/
wrong-schema/kind/identity receipts, legacy/malformed headers, traversal/outside/
redirected paths, changed defaults, invalid backups and changed or already-before
participant bytes. It rereads receipt/defaults/participants and checkpoints
identity/history before returning. A later writer must independently revalidate;
this result is not a durable approval token. Synthetic gates and restore writers
are unchanged. Later corrections remain preserved by refusal.

Final isolated public-source qualification passes30 focused cases. The root run
first passed26 cases, then four newly added cases; these are overlapping with
the final30 and are not an extra coverage total. An additional22 existing local
regressions cover enrolled import, Foundation refusal/ordinary inverse, selected
pending recovery drift and twelve synthetic Undo scenarios. Test fixtures generate
native user-Pack imports/headers without creating a disposable sandbox marker
for the new API. Reparse refusal is exercised with the canonical Windows flag
injected at stat, not a claim of testing physical filesystem junction creation.
All refusal/race cases preserve the exact current fixture authority. Lock
bookkeeping is allowed; no inverse receipt, header or participant is published.

The initial26 fixture errors used an unwritable host temp directory before API
execution. The fixture now confines temporary extraction to its generated scope;
the failed JUnit is retained. Public diff checking initially treated preserved
CRLF engine lines as whitespace, and an attempted push had no source ref after
that failed precondition; neither published anything. The final check retains
blank-at-eol/blank-at-eof/space-before-tab and explicitly permits existing CRLF,
without normalizing the engine or changing global Git settings. No semantic test
failure or guard weakening was hidden by retry.

Public commit cd00ea0cdab303d0ee9b27b649439f5809d62b70 on codex/completed-pack-review-20261026 changes only the
core API addition, new focused tests, one allowlist entry and regenerated inventory.
Stock public export/privacy/inventory pass:1007 source inputs, inventory SHA256
c1308f8db77206cd4677538fd30991e4d2146e641e1416c29d36ea7fdc3d00e7.
Exported-copy tests assert the loaded native module belongs to that copy. Remote
read-back matches; GitHub has no registered status/check-run/Actions items, which
is not a CI pass. This is an unexposed engineering API source checkpoint, not a
new approved runnable application/release. Application version/binaries/profiles
are unchanged; no UI/main-entry/packaged/live/hardware qualification is claimed.

The private core file contains unrelated baseline helpers absent from maintainer
HEAD. Its preimage matches qualified public448046a; only the exact unique API
addition is retained in docs/patches/SUITE-06A-core.json for local checkpoint and
recovery. Do not stage the whole baseline. Reversal requires matching after hash,
one unique edit and verified before hash. Prior448046a source remains intact;
recovery is code-scoped and requires no catalog data restore.

Evidence: .tmp/suite06a-20261026-0501 retains CHANGE_MAP, planner, root/new-case/
regression/public-smoke JUnit and logs, source/export identities and publication
receipts. Core-only checks apply; no UI/launch/Close test is newly triggered by
an uncalled read-only API. Product fit is safe receipt identification through
existing storage/identity/recovery owners without granting Undo authority.

I2's read-only selection gap is closed; A1/R1/U1 execution/recovery/UI gates remain.
Next is SUITE-06B Plan: freeze one production inverse admission/durable restart
contract and its narrow implementation child. Do not remove sandbox checks,
adopt synthetic schema6 intent silently, enable UI, or execute an inverse merely
because the read-only review succeeded.

Navigation result: zero new errors against656 identical shared-checkout baseline
errors; only the new owned test path was admitted. MAP_DELTA.json and the full
validator output retain this limitation. Document audit and exact mixed-source
patch read-back pass; no unrelated baseline source was staged.


## SUITE-06B frozen production inverse/restart contract — October 26, 2026

Planning complete; no writer or native operation was executed. A's exported
read-only API and current identity/admission sources match the retained cd00ea0
cohort. Existing native restore already prevalidates the full participant set,
allows only declared before/after bytes, checkpoints before each write, read-backs
each result and finalizes durable status. Shared admission already owns exclusion,
pending holds, receipt seals and history. Reuse these mechanisms; missing authority
is not a reason to build another restore engine or remove the sandbox guard.

### Authority decision and durable envelope

The first target remains one already-enrolled, unchanged, non-Foundation user-Pack
import with a complete physical schema-5 receipt. Mutation accepts the exact A
review after an explicit caller decision. Recompute and compare that full review
under canonical exclusion before publishing intent; a fabricated/stale DTO is not
authority. Legacy enrollment, defaults/Foundation transitions and ordinary UI
remain excluded. This is a backend qualification target over generated catalogs,
not a claim of live-host or user-facing Undo availability.

Reserve **physical inverse receipt schema 7**, distinct from synthetic schema 3/6.
This does not change archive Pack schema 7 or any existing receipt interpretation.
Use operation_kind and identity_bound_operation exactly completed_pack_undo,
one managed operation ID matching its directory, and native pending/restored
statuses. Retain the original complete schema-5 import byte-for-byte. The inverse
must contain the exact original participant file intent and default evidence,
the full catalog binding (schema/catalog UUID/incarnation/raw metadata SHA256),
and undo_of binding to the original managed relative receipt and exact raw hash.
Store the pre-inverse receipt-history epoch durably. Recovery compares that epoch
with current history excluding only its own exact inverse, never every pending
operation or an arbitrary caller exclusion. Unknown/missing envelope fields that
are required for authority hold; do not infer them from directory names.

Initial inverse creation must prepare/verify original backups, preserve after-byte
stale checks, copy only canonical verified backup payloads into its own zone and
publish/read-back durable pending intent before touching participants. Reserve
one exact inverse path; any uncertain publication/result must expose that path
in its outcome or failure evidence. Do not silently allocate another operation
or automatically retry after an uncertain mutation. An orphan preparation folder
is retained as failed evidence, not permission to restore or delete user data.

### Selected admission and restart

Add an explicit marker-free completed-inverse admission under the existing
CatalogAdmissionState/RulePairAdmission owner. It must check the exact canonical
native engine, selected root/header/binding, managed receipt, source seal,
history/default baselines and single owned operation. Refuse nesting, a different
pending operation, a different receipt, and ordinary mutation while pending.
Register its one selected native restore invocation with the existing admission
dispatcher explicitly; do not replace strict synthetic type checks with a generic
duck-typed bypass. Share read-only validators or selected restore mechanics only
where genuinely common; keep synthetic constructors/marker/schema6 behavior.

Restart takes one exact durable schema-7 inverse and the expected current catalog
identity. Revalidate its original complete schema-5 source by exact receipt hash,
full identity/default baseline and equal participant intent. **Do not call A's
after-only review to authorize restart:** some participants may already be at
before bytes after interruption. Reuse native restore preparation to accept only
the declared per-participant before/after mixture. A third state, altered backup,
source/inverse seal, defaults, header or other history holds before further writes.
Revalidate throughout restoration. Lost or changed evidence is a blocker, not a
reason to regenerate a receipt, reinterpret synthetic intent or broaden scope.

Only after all participants read back at before state may the inverse become
restored. A final-status publication failure remains unknown/pending until this
same selected receipt is read back and reconciled. Explicit repeated recovery
is idempotent only after validating an already-restored receipt and exact before
state; it performs no second inverse. Reusing the old initial A review for another
Undo must fail without a new receipt. A source already named by a pending or
restored schema-7 inverse cannot allocate another inverse, even if later bytes
happen to equal the old after state; reconcile only that existing exact inverse.
A genuinely new import has its own receipt identity. No redo or semantic merge
is introduced. Existing pending-import recovery and synthetic inverse APIs must reject schema7
rather than gaining production inverse authority implicitly.

### SUITE-06B1 frozen implementation and checks

Implement this one connected native inverse/restart outcome in
core/knowledge_pack.py and core/catalog_admission.py. Keep A's read-only API
non-authorizing. Do not modify catalog issuance, synthetic marker semantics,
Qt/Manager startup, global discovery or background orchestration. No production
catalog or Local Only material may be used for qualification. Public core entry
calls are explicit operations, never automatically invoked by existing startup
or import routes; ordinary user confirmation/UI remains a separate U1 gate.

Extend tests/test_completed_pack_review.py or one dedicated native inverse module
if necessary to keep fixtures manageable. Reuse generated real headers/native
user-Pack receipts, A's review and the existing audited subprocess pattern for
one restart in a fresh process. Do not simulate saved success by replacing the
restore engine, bypassing admission or borrowing a disposable sandbox marker.
Freeze these acceptance outcomes before coding:

1. Exact successful inverse restores all declared participants, including prior
   absence, retains original receipt/backups/unknown fields and produces one
   identity-bound schema-7 restored receipt. No unrelated participant changes.
2. Stale A review, later corrections/already-before state, wrong identity/header
   extensions, changed source/history/defaults, invalid paths/backup/participant
   intent and Foundation/legacy/schema6 selections refuse before inverse mutation.
3. Faults before pending publication, after durable pending, between native writes
   and during final status publication retain exact evidence/outcome identity.
   No implicit retry, second operation or unverified success is allowed.
4. A fresh process resumes the same pending inverse from its durable envelope,
   accepts only safe before/after mixtures, preserves later third-state edits,
   blocks ordinary admission while pending and verifies exact final state.
5. Tampered or foreign source/inverse/backup/root/history, another pending
   operation, changed/missing receipt, repeated inverse allocation for the same
   source and nested/duplicate restore calls hold. Valid already-restored recovery is verified no-op; synthetic schema3/6 and
   schema5 forward recovery regressions remain unchanged and schema7 is refused
   by those old routes.

Run only these affected native/fault/restart checks plus A and directly affected
existing admission/synthetic/Foundation/pending-recovery regressions. Retain
failed evidence and source/fixture identities. Qualify source export and the
exact exported backend workflow under the standing guarded publication procedure
if clean; no app release or UI acceptance follows automatically. Mixed private
baseline owners require exact deltas, not wholesale source staging.

B1 stops at this backend result or an evidenced in-scope blocker. Do not turn a
failure into a new writer, every-catalog migration or UI refactor. Reconcile its
actual outcome before any next step. U1 UI/confirmation, I1 legacy migration and
F1 Foundation Undo stay held. SUITE-06 remains open. Evidence and source pins:
.tmp/suite06b-plan-20261026-0531/PLAN.json. Next action is B1, not repeated B
planning and not a schema6/sandbox guard-removal patch.


## SUITE-06B1 backend result — October 26, 2026

`undo_completed_knowledge_pack_import(root, review)` and
`recover_completed_knowledge_pack_inverse(root, receipt, catalog_identity_binding=...)`
now implement the frozen backend. A distinct _CompletedPackInverseAdmission
inherits only the existing typed selected-restore family, initializes through
CatalogAdmissionState, and overrides production envelope/checkpoint/preparation
validation. Synthetic constructors/markers/schema3/6 retain their strict guards.
No duck-typed permission or alternate restoration engine was introduced.

Schema7 completed_pack_undo binds the exact original complete schema5 receipt,
full header, prior history epoch, original file intent/default evidence and one
managed inverse ID. Creation revalidates the whole A review under exclusion,
copies verified native backups, publishes/read-backs pending intent, then calls
native restore. Restart validates durable source/envelope/history/backups and
accepts only native before/after mixtures, never A's after-only precondition.
Selected invocation is single-use; pending holds ordinary operations. Restored
recovery verifies exact before state and returns a no-op without rewriting it.

CompletedPackInverseFailure carries the one reserved receipt Path after any
uncertain preparation/publication/restore/finalization outcome, including context
exit validation. It does not retry or allocate another operation. The shared
native restore now checkpoints before final status and unconditionally verifies
the exact finalized receipt. Fault injection demonstrates that silent status
nonpublication remains pending/unknown and that an acknowledged exact saved
finalization can reconcile success. Data participants and receipts read back.

The bounded gpt-6-astra/high read-only consult identified nonrecursive checkpoint
reuse and a duplicate-source alias bug in the first implementation. The final
code requires canonical source-relative references, validates prior schema7
envelopes and detects prior inverse identity by managed path or exact source
hash, not whole-dictionary equality. Altered separator/extra-field/copied-path/
schema references cannot silently authorize a second inverse. The operator may
select the same existing receipt for recovery; no redo or semantic merge exists.
This was corrected in scope before publication. ADMISSION_REVIEW.md retains the
consult, primary evaluation and exact tested boundaries; the worker made no edits
or native calls.

The final isolated export passes34 focused native cases covering exact result,
original receipts/backups/unknown fields, ordinary/old-route holds, stale source/
header/default/history, six publication/preparation fault phases, eleven restart
tamper/refusal cases, five duplicate-source variants, nested/foreign-engine
rejection and audited fresh-process recovery/no-op/later-third-state refusal.
An additional52 existing A/import/synthetic Undo/Foundation/pending-recovery
regressions pass. The last duplicate hardening changed only the new schema7
path; old-route/finalization functions used by those regressions are unchanged.
Counts from earlier development runs are not added to final coverage.

The first interruption fixture failed its mixture assertion because all changed
participants were already restored; it now seeds two existing changed files and
asserts a real before/after mixture. The expanded root run's cold probe initially
rejected Python's configured code ZIP before native entry. The audit now permits
only those exact code archives, preserving nonfixture data/write/network/host
denials. The later-edit test also requires a structured native refusal and exact
message; arbitrary child startup failure no longer counts as a safety pass. Both
corrected cold tests and the final exported cases pass; all failures remain.

Public commit 82c48b62db5eba967323fbae51d49610c20c5e2a on codex/completed-pack-inverse-20261026 contains only the
two owned native deltas, focused tests, one component allowlist entry and exact
inventory. Stock privacy/export checks pass for1008 source inputs; inventory
SHA25658a0edb2c12d04c9a020bbf98d7e070f64c00c6b1403074d412c3aa26dff60b0.
Exported tests assert their loaded native modules belong to that source copy.
Remote read-back matches; no GitHub status/check-run/Actions is registered, not a
CI pass. Runtime is project Python3.13.15 on Windows AMD64. Existing CRLF engine
bytes are preserved with per-command cr-at-eol whitespace recognition; substantive
whitespace checks remain. No global Git settings or source normalization changed.

This is generated backend engineering qualification, not a newly approved runnable
application/release. No UI route, application version, binary, production profile,
live catalog, legacy enrollment, Foundation inverse or human/hardware acceptance
changed. Core-only mutation/fault/restart checks apply; there is no new Qt/startup/
Close/package target. Prior cd00ea0 source and exact engine preimages are retained.
Private baseline code remains mixed/untracked: only positional hash-guarded owned
forward/reverse deltas are retained in docs/patches/SUITE-06B1-native.json, not
wholesale private files. Recovery is source-scoped; never restore user catalog
data merely to revert a code patch. Failed generated receipts remain evidence.

Evidence: .tmp/suite06b1-20261026-0601 contains change/check map, planner, all JUnit/
logs, read-only consult, exact source/export/publication identities and recovery
patch validation. No independent application gap was silently fixed or deferred;
the demonstrated in-scope guards are closed. Product fit: one explicit recoverable
inverse through canonical authority while preserving later corrections and raw
receipt evidence. SUITE-06 remains open for U1. Next SUITE-06C Plan must choose one
real owning host/review/confirmation route, or retain its exact enrollment/admission
blocker before UI. Do not treat the backend result as live-host availability.

Navigation validation adds zero errors against656 identical shared-checkout
baseline errors; only the new owned inverse test path was explicitly admitted.
MAP_DELTA.json and the full validator log retain that limitation. Documentation
and both exact native forward/reverse patch read-backs pass; no unrelated baseline
code is staged or treated as adopted by this checkpoint.


## SUITE-06C owning-host feasibility — October 26, 2026

Planning only. A/B1 backend qualification is reused from public source
82c48b62db5eba967323fbae51d49610c20c5e2a and the B1 handoff; no application,
UI, catalog, inverse, recovery, package or new test ran for C. Codex update check
reported up_to_date (26.1021.31345/build 21828). This chat is the only active
CollectiGen owner; the other repository chat is notLoaded. No process or other
owner's index/files was taken over. All inspection was authorized source/docs.

### Reuse and route decision

Choose the retained standalone Encyclopedia catalog-management host and its
TagDatabaseController/NativeTagCatalogAdapter binding, not the read-only Reader
or a global application profile. EncyclopediaCatalogHost already owns a shared
ResourceExecutorOwner, baseline invalidation and Close holds; TagDatabasePane
is its existing catalog-management surface. TagConnectionResult/_choice retains
an explicitly selected enrolled root, native adapter, full identity binding and
selected session. NativeTagCatalogAdapter._state rechecks the entire binding,
not just publication_catalog_id. Reuse these objects and the exact native engine.
No new writer, transaction coordinator, executor, profile discovery or enrollment.

The alternatives do not meet this scope. qt_app/knowledge_pack_actions.py's
ordinary import/export actions use Path(__file__).resolve().parents[1], not an
explicit selected-catalog binding, and provide no completed receipt review.
Do not redirect those actions silently. NativeTagCatalogAdapter.recover routes
enrolled receipts to recover_selected_knowledge_pack_import (schema-5 import),
not the distinct B1 inverse recovery. The existing Tag pane is an approved
default-import workflow; adding user-Pack history must not grant Foundation Undo
or weaken approved-release validation. AcceptedCatalogSource.read_only explicitly
rejects writable adapter delivery; a reader binding is not mutation authority.

HistoryWorkspaceDialog already accepts typed domain factories and shared
busy/restoration signals. UI_AND_DATA_DESIGN requires contextual History &
Versions or an exact named restore preview for saved changes. A later user-Pack
history domain must project native receipts, not copy backups into HistoryStore,
invent a parallel ledger, or expose a blind saved Undo command. No UI activated.

### Exact owning-host admission blockers

C-H1: TagDatabaseController.request recognizes preview/apply/recover/reload/observe
only. It has no typed completed user-import review/confirmation/result route.
A/B1 APIs exist, but no existing controller operation consumes their exact DTO.

C-H2: _observe selects pending receipts and only admits schemas 2/5 with an
approved default release, pack ID and target allowlist. A pending schema-7
completed_pack_undo fails this classification before native recovery can be
selected. core/tag_catalog_connection.py::_choice calls _observe on reopen, so
reopening alone cannot expose the B1 inverse. Keep this conservative refusal until
its exact family has an independent typed observation/recovery branch; do not
append 7 to the old schema tuple or forge default-release approval.

C-H3: NativeTagCatalogAdapter.recover dispatches to pending import recovery, so
it cannot recover a B1 receipt by relabeling it. Add a distinct explicit delegate
using the pinned identity and recover_completed_knowledge_pack_inverse. A failed
or unknown inverse must retain its exact receipt path, keep ordinary work held,
and remain explicitly recoverable after saved settings reopen. _choice must
preserve the last publication while pending, not capture unverified native data.

C-H4: saved native success is not refreshed Reader/publication success.
TagCatalogTransactions.reload already captures/validates/publishes and rebinds
its selected session; reuse that after verified restoration. Publication failure
must report saved inverse plus pending refresh separately, retain recovery
identity and never retry the inverse. Close/cancel/baseline changes must retain
the same executor and operation ownership. No read-only binding may be upgraded.

These are missing host integrations, not failures of B1 or defects to bypass.
They are deduplicated under SUITE-06C1; U1 remains open. Legacy enrollment (I1),
Foundation inverse (F1), redo, partial merge and arbitrary later corrections are
excluded. Existing schema-2/5 recovery, synthetic 3/6 and Foundation import remain
separate and must retain their current evidence and refusal semantics.

### Frozen next implementation brief: SUITE-06C1

Single primary owner. Implement the smallest selected-host backend bridge first;
no Qt/control activation, application-profile inspection or live catalogs.
Owned runtime paths are suite_core/knowledge/native_tag_catalog_host.py and
suite_core/manager/tag_database_controller.py; core/tag_catalog_connection.py
only for the demonstrated pending-inverse reopen admission. Extend existing
choice/completion DTOs where needed; no generic operation registry. Native A/B1
APIs remain unchanged unless a reproduced owned contract failure requires it.
Focused new tests belong in tests/test_completed_pack_host.py; update only
related navigation/contracts/export declarations if source shipping needs them.
Preserve existing dirty hunks; record exact owned deltas when whole-file staging
would capture another owner's work.

The bridge binds one explicitly selected managed receipt to the exact enrolled
adapter/root/incarnation and selected-session generation. Read-only review uses
A; explicit confirmation consumes that same fresh review once through B1.
Controller scope/baseline changes, concurrent jobs and stale selections invalidate
it. The stock retained executor owns all disk/native work; no GUI-thread reads,
private-handler-only end-to-end claim, hidden source selection or automatic retry.
Managed receipt discovery must be bounded, native-validated and restricted to the
selected synthetic catalog in checks; malformed/unknown/foreign families hold.

Acceptance for C1:
1. Generated enrolled non-Foundation completed schema-5 user import can be
   selected/reviewed without participant writes; declined or stale confirmation
   allocates no inverse. Wrong root/header/session and read-only/export sources
   refuse. Exact confirmation yields one saved schema-7 inverse and intact source
   receipt/backups/unknown fields through the existing worker owner.
2. Pending schema-7 is identified as its own recoverable family, never approved
   default import. All other writes stay held. Reopen the saved generated
   connection and select the same exact receipt for B1 recovery; verified restored
   state is a no-op. Later edits/tampered receipt/backups/history still refuse.
3. Cancel before admission changes nothing; after admission show waiting and retain
   the exact result/receipt. Submission, worker, completion-delivery, Close and
   publication failures keep honest saved/unknown/held state without a new inverse.
4. Reload republishes only after verified saved restoration and binds the same
   catalog/session; publication failure does not downgrade native saved success.
   Reader authority and pending-publication holds remain distinct.
5. Direct host/reopen/fault cases and affected existing Tag connection/controller,
   selected recovery and Foundation refusal checks pass. Reuse unchanged B1
   evidence; rerun B1 cases only for changed native dependencies or new failure.
   Pin source/export/artifact identities. No blanket full suite or runnable release
   is implied; run applicable stock export/privacy checks for a public source patch.

C1 ends with backend host evidence and a reviewed delta, not U1 completion.
Only then freeze the single connected UI child in this document: existing Tag
management entry -> History & Versions domain/exact restore preview -> explicit
confirmation -> worker feedback -> saved result -> Close/reopen/selected recovery.
That child must specify actual visible and saved 1080p/small/larger states,
new-user comprehension, cancellation/failure and retained journey receipts under
the UI review skill. Do not silently expand C1 into that UI implementation.

Product fit: make selected-catalog recovery reachable through its existing owner
while preserving user choices, later corrections, raw receipts and scoped recovery.
C's deliverable is this frozen bridge brief plus exact host admission blockers.
SUITE-06 remains open. No new application qualification or user test is claimed.


## SUITE-06C1 selected-host backend result — October 26, 2026

Published source f47e95a47a8895a4fd4b779c1be5b010632c3e4b on codex/completed-pack-host-20261026 qualifies
one generated enrolled catalog through the existing native adapter, selected
session and retained ResourceExecutorOwner. Separate immutable host review and
result DTOs carry exact confirmation/session and saved/unknown receipt outcomes.
C-H1 through C-H4 close only within this generated backend boundary; U1 remains
open. No ordinary Qt control invokes request_completed yet. The Reader read binding,
approved default import and original schema-2/5 recover route remain separate.

Pending schema-7 inverse observation uses the native B1 selected context and exact
receipt stamp in its own fields, never the old default-import recovery list.
The existing saved connection _choice delegates to this observation and retains
its last publication while pending; core/tag_catalog_connection.py needed no
change. Explicit recovery resumes only that observed receipt through B1. Verified
restored state may be explicitly rechecked without a second inverse. Reload uses
the original TagCatalogTransactions publication/readback/session refresh.

Worker admission rechecks the captured session under the native guard. Busy
retained work refuses before submission. Confirmation invalidates on selection,
cancel or baseline change and is consumed once. Post-admission cancellation/Close
retains the result. Unknown Future/missing/malformed completion keeps Close and
new work held rather than claiming cancellation. Native saved success, failed
publication and failed host observation have separate results and messages;
publication/observation failure never retries or allocates another inverse.
The bounded read-only Astra/high consult identified the session/guard-wait and
unknown-delivery gaps; primary fixed and tested them. No worker edited or ran data.

Final exact export: 22 generated native host cases and two epoch cases pass.
Cases include read-only review, decline/stale/foreign/Foundation refusal,
unknown-field/raw source preservation, publication and observation faults,
pending saved reconnect/recovery, later edits/tampering, explicit no-op,
shared-worker contention, cancellation/Close and unknown delivery. Tests assert
native/controller modules load from the exported checkout. Existing 28 generated
connection and 55 controller delivery/epoch/entry-lifetime cases pass; the two
epoch cases overlap export coverage and are not added again. No full suite,
Qt journey, binary/startup/package, human/hardware or live-library acceptance is
claimed. A/B1 native sources are unchanged; their pinned qualification is reused.

C1T is an independent proven harness gap: the inert epoch choice omitted an
already-required observation_status field. The unchanged public parent reproduces
the same failure. Repair supplies existing supplied-status/recovery fields only;
no runtime admission was weakened. Initial temp setup failure, short-wait failure,
stopped unqualified buffered run, diagnostic stack, baseline/setup failures and
all final receipts are retained. The diagnostic showed active receipt verification
and passed its isolated saved/reopen case; no deadlock or timing-only pass is
inferred. A stopped run without a final receipt is not passing evidence.

Stock allowlisted privacy/export/inventory pass for 1010 inputs; exact inventory
and source identities are in PUBLIC_PREPARATION.json/PUBLIC_RESULT.json. Native
adapter CRLF and controller LF are preserved. No app version, default branch,
binary or production profile changed: this is engineering backend source, not an
approved runnable checkpoint. No registered CI is not a CI pass. Prior public
82c48b6 and exact preimages remain recovery artifacts. The shared private source
and test baseline are untracked; only exact hash-guarded forward/reverse deltas
are checkpointed in docs/patches/SUITE-06C1-host.json. Recovery reverses code only,
never user catalog data. Unrelated dirty work remains outside the index.

Product fit: reach exact saved inverse recovery through its selected catalog
owner while retaining later corrections, raw receipts and explicit user decisions.
SUITE-06/U1 remain open. Next C2 is planning only: choose one existing contextual
History surface and retained feedback binding, then freeze the connected UI child
and actual visible/saved/recovery criteria before coding UI. No legacy enrollment,
Foundation inverse, redo, new backup/history store or restore engine is implied.
Evidence directory: .tmp/suite06c1-20261026-0723.

Navigation validation adds zero errors against 656 identical shared-checkout
baseline errors; global navigation remains held. Only the new owned host-test
path was explicitly admitted. MAP_DELTA.json/MAP_GLOBAL.txt retain the limit.
Deterministic documentation checks and exact source/test recovery readbacks pass.


## SUITE-06C2 connected UI plan — October 26, 2026

Planning only. Reuse C1's public f47e95a47a8895a4fd4b779c1be5b010632c3e4b
host qualification and saved native/publication boundaries. Source inspection
found no other active repository owner; index empty, 198 tracked dirty baseline
paths preserved. Codex check: up_to_date26.1021.31345/build21828. No application,
UI, native/catalog operation, test, package or live/Local Only data ran for C2.

### Selected route and reuse evidence

Choose the UI design contract's explicit **exact named restore preview** route,
not a second History store or a generic domain migration. Add one Home command,
**Review completed user import…**, in the original Encyclopedia browser. It opens
an exact contextual **Restore state before selected user import** preview owned
by EncyclopediaCatalogHost/TagDatabaseController. This is a reviewed saved-state
restore, never a blind Undo button. The selected unit is one entire native import;
record/file checkboxes, partial merges and redo are not supported.

The ordinary host remains the retained writable catalog-management connection.
Show the explicit selected root/catalog identity in context; do not infer it from
the displayed Reader, fixed application root, newest receipt or latest scan.
Without a writable connection, offer the existing explicit Open saved catalog
connection action and its visible read/hold result; recovery must remain reachable
from an empty Reader when ordinary Open Tag Database refuses pending admission.
A read-only/candidate/export/memory Reader grants no write authority and must not
be upgraded by this command. Preserve _write_actions_allowed, apply_authorized,
exact adapter/session and full native identity checks. No enrollment/migration.

Inspected stock alternatives:
- HistoryWorkspaceDialog accepts provider factories, but HistoryDomainPanel.launch
  creates a CoordinatedCallTask lifetime. C1 already owns one retained Future and
  executor. Introducing that second task/restore lifetime adds no selected outcome.
  Defer a general History domain; reuse its contextual review language and design.
- TagDatabasePane already presents connection/review/progress/recovery and its poll
  is delivered once by the host. Reuse its controller and shared footer/components.
- KnowledgePackImportDialog uses FeedbackEnabledDialog, bounded_window_size,
  IncrementalResultModel and selected plain-text details. It is the closest mature
  comparison/layout reference; adapt those patterns rather than nesting every
  existing connection/default-import control inside the restore preview.
- Existing native A/B1 and C1 APIs retain review, confirmation, durable inverse,
  selected recovery, exact refusal and publication. None needs a new restore engine.

### Concrete presentation/binding gaps assigned to C3

C2-P1: show_defaults invokes optional_content_factory as deliberate download
setup opt-in and titles its dialog Review optional Tag content. Calling it for
personal history would conflate goals. The new command must bypass this opt-in;
no discovery, cache creation, source download or Foundation selection on History
entry. Reuse only the relevant existing connection/host composition. Do not
change the established optional-default command's decisions or accepted layout.

C2-P2: CompletedPackImportReview.participants contains relative paths and before/
after/current fingerprints, not readable prior/current values. Hashes alone do
not establish informed restoration. Add the smallest read-only presentation
composition beside the native owner: under existing exclusion, require an equal
fresh A review; reuse native _prepare_pack_restore backup bytes, guarded current
reads, exact size/path/participant limits and final revalidation. Return immutable
presentation data for only the selected transaction, with actual prior/current/
proposed values and create/remove effects. Preserve unknown fields. This DTO is
not authority; confirmation still consumes the unchanged native review via C1.
Project the existing native managed receipt namespace into a small in-memory
chooser on that same worker. Show available catalog areas and receipt identity,
with date/name only when actually recorded; do not fabricate import metadata.
List rows are Review required, not restoration authority. Keep raw path selection
an advanced diagnostic route, never the novice's required first decision. No row
is selected implicitly, and a changed row/root invalidates its cached comparison.
This is a native receipt projection, not a new History index or backup store.

Reuse stock JSON/plain-text comparison and incremental/selected-detail widgets.
Read/diff work stays on the same retained worker, one selected participant at a
time; no GUI-thread file reads or eagerly constructed backup gallery. Display
only native-validated payloads. Unsupported decoding, incomplete/oversize evidence
or inability to produce a complete bounded comparison holds Restore with a clear
reason; do not substitute a hash-only or silently truncated review. First source
qualification uses small generated imports; no arbitrary library-scale or large
backup rendering claim is transferred from that fixture. If stock limits prove
insufficient, record the concrete comparison bound before custom pagination work.

C2-P3: TagDatabasePane's elapsed feedback currently singles out connection_open.
Extend the existing retained feedback identity to review/restore/recovery and
physical worker settlement; show immediate phase, elapsed/wait reason, cancel and
kept outcome. Do not add a polling executor or a second delivery timer. The host
continues to call pane.poll/controller.poll once; the preview observes that same
completion, never consumes its Future independently. Scope/receipt changes clear
comparison and confirmation, and cannot replace work while Close is held.

C2-P4: original reader-result delivery recognizes the older operation kinds.
Add typed CompletedPackHostResult handling through the original publication/
open_publication route. Native saved success, publication failure, observation
failure and unknown outcome remain distinct. No dirty native capture to invent
a saved reader result, no implicit inverse retry and no publication-derived write
authority. Existing explicit Reload saved catalog retries only publication.

### Frozen connected implementation child: SUITE-06C3

Single primary owner; no parallel writer or unrelated section work. Owned runtime
paths: suite_core/encyclopedia/browser.py (one command),
suite_core/encyclopedia/catalog_ui.py (original host/Close/delivery),
suite_core/manager/tag_database_ui.py (shared connection/feedback seam only),
core/knowledge_pack.py (read-only comparison composition, not inverse changes),
suite_core/manager/tag_database_controller.py (typed worker comparison delivery),
and one small qt_app/completed_pack_restore_dialog.py presentation module.
Do not refactor HistoryStore/HistoryDomainPanel, native admission, Foundation
import, the transaction engine or generic jobs. Keep C1 APIs/guards authoritative.
Update only affected navigation/export declarations, owning contract, UI journey
and appropriate version/changelog boundary. A runnable checkpoint follows the
current component/application version and distribution rules; source-visible
qualification does not authenticate a changed compiled root or release artifact.

Visible sequence:
1. From real Home command, open the contextual preview. If needed, explicitly
   open the saved writable connection. Show catalog scope and a single next action
   **Choose completed import…**. Present the read-only native receipt chooser
   for this catalog; select a row deliberately, then review its actual changes.
   Keep filesystem IDs/paths in details. The exact managed path is validated, not
   an implicit latest-import selection or a novice-only raw-file browser.
2. Request the native review/comparison on the retained worker. Show progress
   promptly. Empty/unavailable, wrong root, legacy, Foundation, changed receipt,
   later edits or incomplete comparison show a specific hold with Restore disabled.
3. Show changed catalog areas and actual prior/current/proposed values; explain
   that the entire listed transaction is one indivisible restore and later edits
   prevent it. Keep raw paths/hashes/stable IDs one disclosure away. No partial
   controls or default-import action beside the primary restore decision.
4. Explicit unchecked confirmation names this exact import and selected catalog;
   Cancel is the safe default. **Restore reviewed import** consumes this same
   C1 review once. Changing scope, receipt or comparison invalidates confirmation.
5. Preserve visible pending phase/cancel/Close holds through actual worker drain.
   Before-admission cancel changes nothing; after-admission cancel retains the
   saved/unknown result. Never report a cancelled/no-write result for lost delivery.
6. Show exact native saved result and verified reader refresh separately. Offer
   **Reload saved catalog** only for publication retry. Keep the original and
   inverse receipts/backups intact; no replay of a completed inverse.
7. On interruption, expose the distinct exact pending inverse selection, not the
   approved default-import recovery list. Close/reopen the generated saved
   connection through visible controls, then explicitly **Recover selected inverse**.
   Later changes or tampering hold; a verified restored receipt recheck is a no-op.

### Frozen acceptance and evidence boundary

Declare journey ID **standalone-completed-user-pack-restore** in UI_JOURNEYS.json
as planned/partial until real visible-control evidence passes. Tests belong in
suite_core/tests/test_completed_pack_restore_ui.py, with a fixture helper only
if it follows existing native Tag UI harness routing. Reuse C1 generated native
connection/import fixtures; setup may prepare a completed receipt but must not
inject successful GUI completion, directly select private handlers or bypass the
actual Home command, comparison, checkbox and Restore/Recover buttons.

Qualify one complete source-visible new-user route and advanced details route.
Retain focused captures and reviewer findings for empty scope/connection hold,
review loading, complete comparison/unchecked confirmation, active mutation,
saved and reader-refreshed result, publication/observation error, pending inverse
and refusal/recovery. Use the existing synthetic Qt harness at 1000x540 and
1600x930 client states with 1920x1080 available-screen evidence; validate actual
visible content/controls and full scroll extent. Reuse prior fixed reader-fitting
behavior; small size must not clip comparison or hide primary/cancel/recovery.
One clear next action, understandable scope/consequences, plain-text untrusted
content, stable keyboard/accessibility order and accessible expert detail are
New User Workflow Test criteria at every affected state. Compare with the mature
Knowledge Pack review; justify departures by the indivisible transaction scope.

Required native/saved assertions accompany visible success: exact before bytes,
unknown fields/raw source receipts retained, one schema-7 result, publication
binding and reopened exact recovery. Exercise delayed admission/worker drain,
shared-worker contention, cancellation, stale identity/session/receipt/later
correction, publication and observation failure and unknown delivery. Prove the
Home entry never invokes optional acquisition. Preserve original default import,
read-only Reader refusal and one delivery/Close owner. Run directly affected C1/
comparison/UI/host regressions; no arbitrary full suite or unrelated desktop work.

Retain pinned source/artifact identities, test execution, actual captures and
explicit reviewer findings. Run tools/ui_journey_contract.py --review-evidence
RECEIPT --require-reviewed standalone-completed-user-pack-restore --review-level
source_component. Use packaged_visible only after actual exact packaged entry,
startup/normal Close, saved/reopened and recovery evidence; never transfer source
widget acceptance to compiled identity/custody. Human/hardware/live criteria stay
explicitly unverified if unavailable. Consolidate any genuinely necessary user
acceptance after completing the connected available workflow; do not wait for it
before independent safe work or mark it passed by inference.

C2 ends with this frozen connected child and the P1-P4 gaps, not UI code or a
new test pass. Product fit: make a selected catalog restore understandable and
recoverable through its current owner while preserving raw evidence and every
later correction. SUITE-06/U1 remain open. Next action is SUITE-06C3 Implement.


## C3 connected source result — 2026-10-26

The frozen source-component child is complete. Home uses the original retained
host and explicit saved connection/receipt choice. Complete plain-text comparison
reuses native review and restore preparation; unknown keys survive, later edits
refuse, absent catalogs are never created and comparisons exceeding 4 MiB hold
without truncation. Explicit unchecked confirmation consumes the same review once.
Original inverse/recovery writers, admission and one execution/delivery owner are
preserved. Actual Reader acknowledgement is separate from native saved success;
explicit Reload cannot replay the inverse. Scope replacement and read-only
retirement invalidate preview authority. Existing reviews/editing/creation coexist
without losing decisions. Product fit: one understandable recoverable restoration
using current owners while retaining exact evidence, corrections and recovery.

Public branch codex/completed-pack-preview-20261026, commit `fbae61e0f56ac56d5cfaa0b33ef2ab98f088dd59`:
stock allowlisted 1,012-input source export. The public parent contains an original
creation flow absent in private baseline; C3 deltas preserve it and its existing
visible create/save test passes. R1 separately fixes saved-open context rendering,
reproduced on the unchanged public parent before correction.

Qualification: 27 exported restore/native/component cases, four existing
small/larger light/dark saved-open footer checks and one existing creation route.
76 affected private regressions passed; the additional pre-existing footer failure
is retained and corrected under R1. Do not total repeated development runs.
Actual rendered offscreen light/dark clients at 1000x540, 1600x930 and 1920x1080
were inspected. Source-component heuristic review and its stock evidence gate
pass; this is not a novice study, physical-monitor or packaged acceptance.
Recovery, refusal, native saved bytes, normal saved reopen/Close, original worker
delay/cancel, unknown completion and Reader delivery failure/reload are explicit.
No Local Only, live catalog, compiled entry or hardware criterion was exercised.

Retained evidence: `.tmp/suite06c3-20261026-0923/PUBLIC_RESULT.json`, final export inventory,
JUnit logs/captures, admission and UI review, exact private forward/reverse delta
`docs/patches/SUITE-06C3-preview.json`. Prior f47 public source remains available
for code-only scoped recovery; never restore catalog bytes as code rollback.
Failed font, small-layout, integration and parent-footer evidence is retained.
Frozen 0.2.2-alpha.1 Reader/0.5.0-alpha.1 Manager release metadata is unchanged;
this source build is not a release and must not inherit frozen artifact claims.

Next narrow step is SUITE-06D Plan: choose one original writable entry/artifact,
pin independent profile/build/rollback custody and freeze its qualification child.
Both current source/public standalone bootstrap entries still declare PROFILE=None.
That is the exact compiled admission blocker; no activation, broad build or live
restore follows by inference. Parent SUITE-06 and U1 remain open.


C3R2 closes the visible saved-publication-retry gap found during final review.
The original pending operation identifies Reload before its last_operation result
is delivered. Retain native saved completion only within the same controller,
root and full identity; changing scope still invalidates it. Native publication/
observation hold routes, Reader retries and scope retirement pass affected checks.
The first failed completion assertion is retained. No inverse/recovery writer or
package/profile authority changed. The journey JSON serialization error was
repaired from the retained working and HEAD baselines; both complete JSON objects
parse, unrelated journey entries are preserved and the source review gate passes.


## D: intended original entry and artifact admission — 2026-10-26

This planning deliverable closes SUITE-06D only. Product fit: carry the already
qualified exact restore decision into the existing owning standalone entry,
preserving native catalog authority, original worker/control custody and scoped
code recovery. No new launcher, installer, transaction engine or profile system.
One primary owner; no parallel writer. Application checks are not triggered by
this planning-only source/admission inspection.

### Selected route and identity

Select the normal portable **TagEncyclopedia.exe** root, with its installed signed
**Apps/collectigen.tag-encyclopedia/** Reader, on Windows x64. The stock generated
root entry uses `render_normal_entry('root')` -> reviewed `make_profile('root')`
-> existing `run`; original inherited child admission uses
`entry_binding.render_compiled_child` -> `EncyclopediaChildControl` -> `main` /
`create_window` -> the original EncyclopediaCatalogHost and C3 Home command.
The root selects/owns the Reader; directly executing a source window, a helper
with different argv, or a fixture entry does not qualify this original route.
The selected catalog is an explicitly created/enrolled synthetic user catalog,
opened through its saved connection; no Local Only/live catalog is in scope.

Normal layout is executable-relative Data, with Data/Encyclopedia/settings.json.
The profile requires schema 1, ENCYCLOPEDIA_NORMAL_PORTABLE_PROFILE, layout
portable-executable-relative-v1, exact public trust bytes/SHA256 with an active
key, explicit stable/beta wire channel and matching host version, fixed transport
github-release-assets-https and redirect origin release-assets.githubusercontent.com.
The root observes its actual executable digest; the Reader inherits the existing
signed entry/control authority. Root and component Reader manifests/signatures
are separate authorities: the Reader package cannot substitute for root custody.
Source bootstrap PROFILE=None stays unchanged; the admitted stager generates a
bound normal profile. No private key, new trust root or authority inference.

### Pinned source and discriminating blockers

Accepted source: `fbae61e0f56ac56d5cfaa0b33ef2ab98f088dd59`, inventory SHA256
`4db8d2bd3d4d0e0e7d99214e9f6acae3073c0debbcc37ba81f15a6e744ee8ac7`. Public tracked source is clean. Module identity:
collectigen.tag-encyclopedia, last frozen software 0.2.2-alpha.1, interface 2;
version.py explicitly says unbuilt changes after that baseline. This is not a
new software release or evidence that an older runnable artifact contains C3.

Finite static comparison of the accepted 420-row frozen subset found **10 stale
rows**, zero rows absent from its public inventory. The new C3 dialog is publicly
allowlisted but absent from both MODULE_MANIFEST.runtime_files and the frozen
subset. Existing C3 core/controller/UI owners are declared but their frozen pins
are stale. INPUT_ADMISSION.json retains the exact path/pin set, not a claim that
each drift is a new functional defect. D1 must reconcile actual owners/evidence;
it must not refresh from the shared private checkout wholesale.

The private profile renderer differs from the accepted one by an ordinary Reader
empty-argv fallback; it is not needed for this original inherited-child route.
The private frozen subset also differs. Preserve both owners' work. Run stock
validators from the admitted export; loaded validator origin/bytes must match
the public inventory and seven build-input/toolchain pins before stage creation.
The existing root-release verifier is private-only, absent from this accepted
export. That is a separate D2 source/export custody requirement, not permission
to copy or execute it as though already admitted.

Exact normal profile/public trust, interpreter/wheel/toolchain input, next software
identity and resulting artifact pair have **not been selected/admitted** by D.
The toolchain requires actual Windows x64 CPython 3.13/3.14, matching ABI and
interpreter bytes/hash/version, exact PyInstaller/PySide6-Essentials/shiboken6
versions and build-input hashes. A schema-valid declaration alone is no machine
qualification. Do not transfer a dated Manager/Reader readiness audit or old local
candidate identity to this new source. The existing release-identity owner must
reconcile meaningful version/maturity and wire-channel rules before a release;
D1 keeps engineering source admission distinct from delivered software numbering.

### Frozen next implementation: D1 source admission only

Owned boundaries: the accepted module runtime declaration and finite frozen-source
subset; existing qualification-stage tests/explicit export declarations only as
needed. Reuse prepare_encyclopedia_qualification_stage, its existing inert entry
rendering, recipe_support and stock Windows graph guards. Add the dialog's actual
import closure; the existing shared components/disclosure/controller owners stay
canonical. Retain mismatch refusals and inspect the 10 stale-row owners. Do not
adopt the private renderer change or use a blanket copy of dirty source.

Build a fresh allowlisted source export, record exact module/subset/toolchain/
executing-validator identities, then prepare an **unbound qualification stage**
with --compiled-sources-only and no fixture/normal profile. Use stock verify-stage
for complete membership and bytes. Its generated entries must still hold;
acceptance of this stage grants no original entry, freeze or execution authority.
Use focused tests in tests/test_encyclopedia_qualification_build.py and existing
negative membership/pin/origin guards; broaden only for a discriminating failure.
Do not repeat the completed C3 source UI campaign. An unrelated functional gap
gets a stable dependent owner instead of expanding this admission child.

D2 then plans the exact normal-profile/artifact contract. A later build must use
the original root and Reader specs, stock compiled-source PYZ/CArchive and local
import-closure checks, distinct root/Reader signed envelopes and stock package/
root-release readback. Bind native visible/saved/reopen/normal Close/recovery to
that exact artifact pair and isolated synthetic target, not source pixels.
Verify an independently retained rollback pair before deployment. C3's verified
f47 **source** inventory remains code-only recovery evidence; it is not an installed
package rollback artifact. Missing signatures/profile inputs or native/hardware
evidence remain holds. No signing, network acquisition, launch, installation,
release or data access occurred in D.

Evidence: `.tmp/suite06d-plan-20261026-1144/INPUT_ADMISSION.json`; stock source
owners are pinned there. The profile/stager normal-route capability and current
declaration mismatch establish D1's smallest stock path. Parent SUITE-06/U1 stays
open. Next action: SUITE-06D1 Implement, single primary owner.


## D1 source-admission result — 2026-10-26

Completed the frozen source-stage scope, public commit `eab39d7e63b9d01b4c4dfefcceb5d131ea4184a8` on
codex/completed-pack-source-admission-20261026. Stock allowlisted export retains
1,012 source inputs; inventory SHA256 eddd9e6e262748ed0e8c767918eaa8e7e477bf5c51d8f0f9973901fa15b6d7bf.
Only MODULE_MANIFEST.json, the finite frozen source manifest and generated public
inventory changed publicly. Product fit: prepare the qualified restore workflow
for its existing component packaging owner without new application code, profile,
catalog authority or recovery machinery. Software/content identities are unchanged.

Reconciled the ten original stale rows to their accepted Git owner commits
(C3/B1/C1 and SUITE-05L3), plus the new module metadata hash. Added the completed
restore dialog row. Original stager refusal and the next six-row membership
refusal are retained. The finite subset already contained six undeclared Python
dependencies: core encyclopedia_legacy_handoff/encyclopedia_legacy_host and Manager
compiled_legacy_reader_config, legacy_reader_handoff_ui, legacy_reader_supervisor,
ui_preferences. Existing retained consumers import them, and stock recipe_support
makes every staged Python row a hidden import. A bounded read-only Astra/high
consult confirmed that deleting them would create import gaps. Their existing
bytes were preserved and only runtime declarations added. This is no new legacy
support/activation: notably the accepted Manager legacy config is not a None
profile, and it was not imported or executed. Encyclopedia's generated entries
remain unbound; private renderer/subset changes were not adopted.

The existing stock stager prepared a fresh **SOURCE_STAGE_ONLY_NOT_FROZEN**,
compiled-sources-only 421-row stage. verify-stage checked exact rows, generated
rows, build inputs, complete membership and bytes; final stage SHA256
b3ba77b4b2e25f81d2e179ec7b4058c774e9cf7ebc4910477fb8f4e88dac1213. The two generated single-Raise stubs were exercised only
in-process and refused with encyclopedia_qualification_profile_not_admitted, before
application imports. Source-tamper and extra-member copies refused; the original
stage still verifies. This is no executable/root/Reader launch or native custody.
Focused stage/toolchain tests: 21 passed; recipe tests: 17 passed; **37 distinct**
cases after overlap removal. No source UI campaign or broad suite was repeated.

Actual project Python 3.13.15 and its designated base runtime lack PyInstaller.
The stage carries an exact declaration derived from the already accepted public
tools/manager_build/tool-inputs.json (Python 3.14.7, pinned interpreter bytes and
distribution versions), adapted to the existing Encyclopedia schema and seven
accepted build-input hashes. It is explicitly a declared build input, not observed
machine qualification. The actual-toolchain guard refuses this source environment
on interpreter digest; missing PyInstaller is separately observed. No dependency
was installed, no alternate unadmitted interpreter was used, and freezing remains
blocked for D2. Source preparation and its stock byte verification do not require
or establish an actual PyInstaller Analysis/PYZ/CArchive result.

Preimages match the retained fbae61e inventory for both owned input files; the
exact forward/reverse public-source delta is retained in
docs/patches/SUITE-06D1-source-admission.json. This is code-input recovery only,
not an independently qualified installed rollback pair. Failed environment,
membership and harness probes remain under .tmp/suite06d1-20261026-1214/.
No normal profile/trust activation, signing, freeze, application/native launch,
package, deployment, catalog or Local Only access occurred. Current GitHub head
has no status/check/Actions entries; no CI execution is claimed. D2 Plan now owns
exact normal profile/trust, observed native toolchain and software identity, the
root verifier's separate source/export custody and the artifact/rollback pair.
SUITE-06/U1 original packaged visible/saved/reopen/Close/recovery remains open.


## D2 settled plan and admission holds — 2026-10-26

D2 remains open: its planning result is concrete, but original build admission
is not complete. Product fit remains the D-selected normal standalone root ->
inherited Reader -> original C3 host, with native catalog/worker authority and
code-only recovery preserved. Current accepted source is eab39d7e63b9d01b4c4dfefcceb5d131ea4184a8.
No new launcher, profile system, release engine, application code or native entry.

### Exact planning inputs and scope correction

Public trust is the existing accepted suite_core/manager/public_release_trust.json,
SHA256 ef58994610d2684cbfbb97ddb29b171d27e4d76aa51339a11a0964367a97b826;
key tag-manager-release-2026 is active. Only public trust bytes were used. Current
GitHub release metadata was read once (nine releases, no next page). The signed
Reader 0.3.1-alpha.1 component metadata and Root 0.2.2-alpha.1 root metadata both
verify using the admitted existing stock signature owners. Exact release/asset
IDs, raw metadata hashes, archive sizes/digests and separate envelope identities
are retained in SIGNED_METADATA.json. No root/Reader binary or verifier-source archive was downloaded or
extracted. Neither candidate archive is at its explicitly checked canonical
local path; this is not a claim that no other retained copy exists.

The latest published Reader is0.3.1-alpha.1. The proposed next meaningful restore
capability identity is numeric 0.4.0, maturity Alpha, display a.0.4.0; it is above
the observed public baseline, not a changed version, tag, package or release.
Source still declares its old unbuilt0.2.2-alpha.1 baseline. The candidate normal
profile fixes the existing executable-relative layout, GitHub release transport,
release-assets.githubusercontent.com redirect origin, same public trust, intended
0.4.0 host version and prerelease-feed beta channel. Its field/public-trust shape
validates, but it is NOT admitted: source module identity differs, and producer
build_component_package.py:405 derives stable for a numeric version while current
component_release_signature.py:158 binds beta to a prerelease suffix. Preserve
the already accepted numeric-plus-explicit-maturity policy; D2B must version the
necessary compatibility contract before a bound staging/build attempt. The
wrapper PROFILE_CANDIDATE_NOT_ADMITTED.json is deliberately not a stage input.

A retained native BUILD_COMMAND identified a separate existing isolated build
environment. Its unredirected python.exe has exact SHA256
9b7bffc26240463c965a2a2a5fada1d8e741c21c25cd2e977728c339b82d9977,
Python 3.14.7, Windows AMD64; nine installed wheel versions exactly match D1's
declared canonical toolchain. This refines the earlier project/base-only absence
observation. The actual stock toolchain guard now reaches this environment and
holds specifically on absent Pillow 12.3.0. No installed distribution was changed.
The native environment also lacks pip; no bootstrap/install was attempted.

The human explicitly approved downloading only the exact Pillow wheel into the
task cache. Stock PowerShell fetched it after pip's unavailable-module refusal;
SHA256, size, wheel tag, archive paths, metadata/license and core-extension PE
machine were checked before renaming the partial file. Cached artifact:
pillow-12.3.0-cp314-cp314-win_amd64.whl, 7,237,707 bytes, SHA256
fdafc9cce40277e0f7a0feabce0ee50dd2fa1800f3b38015e51296b5e814048d,
MIT-CMU license expression. No wheel code executed, no filesystem extraction/install, and
neither retained native nor project environment changed. WHEEL_CACHE_RECEIPT.json
and DOWNLOAD_AUTHORITY.json retain exact authority and outcome. Cached is not
installed: native toolchain admission still holds. D2C must prepare a reviewable
fresh isolated environment/stock offline-install/recovery plan, obtain separate
installation authority, then verify actual interpreter/wheels/origins. Do not
drop the declared dependency or reuse the cache approval for other downloads.

### Artifact custody and frozen next child

Root and Reader envelopes remain separate. Individually verified metadata is not
binary readback, original-entry custody or a rollback pair. The current release
handoff's fresh Reader 0.3.1-only Manager qualification is preserved; failed old
0.2.2 Manager startup and excluded legacy update/rollback remain excluded. D's
future standalone-root route has no newly verified rollback pair here. D2D must
bind actual archives/images/inventories and the existing code-only data contract,
then prove schema7 pending/restored inverse read/recovery safety or a hold before
writes. Never restore Data/catalog bytes as code rollback. The future synthetic
target in ADMISSION_PLAN.json was named but not created. No build child is ready.

D2A is the independent implementation-ready child. Use an isolated eab39d7
checkout and the existing tools/verify_encyclopedia_root_release.py plus its
focused tests. The dedicated verifier-source asset already listed on public 0.2.2
is provenance evidence, not proof the current private helper is byte-identical.
Compare recorded helper/test preimages, reconcile owning contract/notices, admit
only exact reviewed source/test/tool declarations through stock public export,
and run the existing static signature/identity/PE/archive/path/data/readback
guards. Preserve stricter main-app/Reader admission and failed extraction evidence.
Use synthetic inert archives; no native execution, real signing, profile binding,
installation or claimed actual artifact/rollback qualification. Private owners'
bytes remain unchanged. No new verifier, installer or private checkout export.

Readiness is therefore split into D2A source cohort, D2B release-format contract,
D2C actual isolated toolchain, and D2D standalone rollback custody. Do not repeat
D2 planning or completed C3 UI/D1 stage campaigns without changed evidence.
ADMISSION_PLAN.json pins source, candidate, metadata, actual environment and
remaining holds. Planning used bounded metadata/API checks, not application tests.
No app/native entry, freezer, signing, package, environment install, catalog or
Local Only access occurred. Parent SUITE-06/U1 packaged visible/saved/reopen/Close/
recovery gates remain open. Next: SUITE-06D2A Implement, single primary owner.

## SUITE-06D2A source custody and D2B compatibility plan (2026-10-26)

D2A is complete at public ba14cd09afc845f515cff9acbcdc97a27063f7c2 on
codex/root-verifier-admission-20261026. The unchanged existing helper SHA256 is
722ed34e6bc7dbeba778c321754ef16b9b3dd6810555c7c77abba863b7e3ab47;
test SHA256 is 44bffe5c886c743310f1890e8e48007d998eef21b97f252b5b03e328fbebe6d1.
Both matched D2 preimages; no private helper/test bytes changed. Existing LICENSE
covers this cohort; no dependency/notice was added. This is source enrollment,
not a new verifier or evidence of byte equality with the prior public source asset.

Stock export has 1015 inputs, 1018 inventory members; inventory SHA256
1e8042f1ebc2ecc96139c75d4df191df26def79c5a1eb51597e0f78296046f56.
All members' sizes/hashes and executing exported origin were verified. The exact
helper/test code passed 44 focused synthetic static checks, including original
ZIP spelling, mutable data, signed identity, PE layout, readback/failure evidence
and unchanged main-app/Reader exclusions. CLI help passed. Tests ran from the
first export; final export changed only allowlist ordering/inventory and retained
the exact tested helper/test bytes. No repeated application campaign was needed.

Recovery is a scoped source revert to accepted eab39d7 plus the retained stock
allowlist preimage. It restores no catalog/Data bytes. Remote SHA was read back;
GitHub reports zero status/check/action runs (no CI execution). Durable receipt:
docs/patches/SUITE-06D2A-source-admission.json. Task evidence:
.tmp/suite06d2a-20261026-1323/VERIFICATION.json, root-verifier-tests.xml,
SOURCE_ADMISSION.json, PUBLIC.diff and CI.json. Public contract:
[root integrity verifier](ROOT_RELEASE_VERIFIER.md).

D2B planning now ends in [the frozen compatibility contract](COMPONENT_MATURITY_ADMISSION_PLAN.md).
Source inspection exposed discovery's suffix-derived prefilter and exact-offer
tag/identity binding as additional blockers beyond the producer/signature parser.
The next narrow implementation is SUITE-06D2B1's opt-in signed component
schema2/maturity admission with default root/main-app exclusions preserved.
Producer/feed/installed-stage integration remain separate dependent boundaries.
No profile/software identity, historical artifact, runtime environment or data
changed. No user-facing runnable checkpoint was delivered; application version
and What's New remain unchanged under VERSIONING's tooling-only boundary.
Actual native build, packaged Undo/U1, rollback pair, toolchain installation and
recovery remain open. Approved Pillow cache authority has not become installation
authority. Product fit: reuse existing offline integrity and signed identity
owners while preserving immutable evidence and code-only recovery.

Documentation audit passed. Affected navigation targets were reviewed against
the source; map validation retained 657 existing unrelated errors, with zero new
errors. This is affected-map evidence, not a whole-map pass.

## SUITE-06D2B1 signed maturity source qualification (2026-10-26)

Public 1797af66e94e329543794bb22d6e73ccabb1ebc6 on
codex/component-maturity-admission-20261026 reuses the strict component adapter,
shared exact-byte signature verifier and existing component identity type. Explicit
schema2 expectations bind signed numeric version/maturity/channel; verified
results preserve schema and maturity. Old callers and default root/main-app
schema1 verification remain unchanged. The pure ordering gate admits numeric
increase or same-number stage promotion only within its explicit schema boundary;
equal/downgrade and same-base legacy transitions hold. No legacy display mapping
is update authority. See [source contract](COMPONENT_MATURITY_ADMISSION.md).

The exact exported cohort passes 240 focused identity/signature/root/acquisition
checks, including original-byte tampering and both schemas' no-network/no-write
verification. Tests use inert archives and existing disposable fixture signatures.
182 cases passed before the final pure-check parametrization/export; do not add
that overlapping run to the final 240. Full stock inventory has 1016 source inputs,
SHA256 55da87086598e44559930eec9203041b27227ec2996bebd7a02ba838706c386f.
Imported library origins and hashes are pinned to public-export; exact parent
source preimages and a reverse source-patch check establish code-only recovery.
Synthetic pytest logs stay untracked and excluded from the source export.
Push SHA readback matches; zero GitHub statuses/checks/actions means no CI run.
Durable receipt: docs/patches/SUITE-06D2B1-source-admission.json. Task evidence:
.tmp/suite06d2b1-20261026-1353/VERIFICATION.json, exported-focused.xml,
SOURCE_ADMISSION.json, PUBLIC.diff and CI.json. Private source owners are untouched.

The three changed runtime sources (release_contract, component_release_identity,
component_release_signature) now differ from D1's pinned frozen subset. All
three already belong to that subset. Keep D1's proof attached to D1, and refresh/
reverify the finalized finite-source stage before any native build. This child
does not mutate the frozen manifest, activate feeds/profiles/producer/exact offers,
or qualify native app behavior, actual rollback, release signing or installation.
No application-version increment or user-facing notes are appropriate for this
library-only source checkpoint. Cached Pillow installation remains unauthorized.

Next: SUITE-06D2B2 Plan, exact producer/source/runtime/module/notes maturity input
agreement and pre-output refusal matrix, then a distinct implementation child.
Preserve numeric/maturity policy and historical releases. D2C/D, packaged Undo/U1,
original root/new-format admission and the main-app updater remain held.
Product fit: preserve offline update clarity and signed recovery identity through
existing owners; no additional installer or signature authority is introduced.

## B2 producer-input planning result (2026-10-26)

B2 planning is complete in [the exact producer input contract](COMPONENT_PRODUCER_IDENTITY_PLAN.md).
Existing version.py, module and history already own numeric version, maturity and
date, so those fields are reused rather than introducing another registry.
The existing producer binds software versions and inventory but not source
maturity, canonical notes/date or the authenticated delivered baseline. Its
explicit opt-in schema2 input document closes precisely that gap; it does not
infer maturity from a numeric version, display label or listing. Notes syntax and
newline handling, stage agreement, source byte pins, timezone dates, baseline
upgrade refusal and pre-output checks are frozen; legacy schema1 stays unchanged.

SUITE-06D2B2A is the separate next implementation child. Current source remains
1797af66; no producer/source/profile/version mutation, build, signature, install,
native application or catalog access occurred. Existing runtime/profile generation
does not establish the future staged maturity field; producer admission must hold
if it is absent. Later feed/root/installed-stage integration, frozen pin refresh,
D2C toolchain and D2D actual rollback custody remain independent holds. Source
inspection pins: .tmp/suite06d2b2-plan-20261026-1423/PLAN_INPUTS.json.
Only deterministic documentation checks apply to this Plan deliverable.

## B2A source implementation and retained limits (2026-10-26)

The frozen input boundary is implemented at public
edf2e3b915180cf55215dd89e9cc7b457abf39f6 on
codex/component-producer-identity-20261026. See [the implemented API](COMPONENT_PRODUCER_IDENTITY.md).
The exact export passes 309 focused producer, identity, signature, root and
acquisition cases. Legacy output bytes match accepted 1797af66 across the inert
archive, manifest, inventory and receipt. Schema2 uses pinned finite inputs,
AST-only literal declarations, explicit runtime stage and canonical unchanged
notes; bad inputs leave output absent. Post-archive input drift leaves incomplete
evidence. Receipt hashes use logical roles, not private local source paths.

Source inventory has 1017 inputs, SHA256
5ddc958c643114fda22d44209ce7fbd42c349f0bcf9390377e6bb6fea2c66a77;
executing origins and full member pins are verified. Parent source/preimages and
reverse-patch validation retain code-only recovery. Remote SHA matches. No CI
status/check/action entries exist, so CI did not execute. Durable receipt:
docs/patches/SUITE-06D2B2A-source-admission.json. Task evidence:
.tmp/suite06d2b2a-20261026-1453/VERIFICATION.json, exported-focused.xml,
LEGACY_BYTE_COMPARISON.json, PUBLIC.diff and CI.json. Earlier overlapping test
runs are not added to 309. Retained first.xml records a corrected missing test
import; corrected.xml records the real absent IANA database. Later UTC/source
and final exported runs qualify only their stated inputs.

UTC uses Python's built-in UTC, with no fallback for unavailable named IANA zones.
Actual America/New_York date preparation remains held in the tested project
runtime; B2T owns exact runtime/timezone-source planning before any real dated
release. No timezone or other dependency was installed/downloaded. Pillow stays
cached only. B3 now owns the separate discovery/exact-offer/installed-stage plan.
Profile/runtime generation, root new-format admission, finalized finite-stage
refresh, native build, D2D rollback and U1 remain open. Three original runtime
pins are still stale relative to D1; no new frozen-source dependency is missing.
No actual application, package release, source version, feed, profile, catalog
or managed environment changed. This internal tooling checkpoint adds no runnable
application version or user-facing What's New entry. Private sources are preserved.
Product fit: reuse offline preparation and signed identity owners while keeping
source authority, failure evidence and user data recovery separate.

## B3 discovery/offer plan and format correction (2026-10-26)

B3 is planning-complete in [the frozen discovery contract](COMPONENT_MATURITY_DISCOVERY_PLAN.md).
Existing locator selection precedes crypto, exact offers omit schema/stage, and
transport URL admission remains legacy-only. The plan extends those same owners
behind explicit opt-in, with bounded numeric candidate grouping, authentication
before maturity ranking, exact full-identity rechecks and atomic cancellation.

A pure stock metadata probe at accepted edf2e3b9 reproduces component_tag_identity
for the originally planned /releases/v2 tag, because the old all-component parser
splits on any /v. The future /releases/schema2 marker is ignored by that reader.
This is a discriminating planned-format correction; no published asset/tag or
application code changes. Source pins/probe output:
.tmp/suite06d2b3-plan-20261026-1523/PLAN_INPUTS.json. The bug backlog has no matching
schema2/maturity issue; ownership stays with this unshipped B3 plan, not a duplicate bug.

Inspection also finds same-number stage destinations would collide under the
current Apps/component/software_version layout, and installed observations lack
stage. B3I freezes that original-owner boundary before any schema2 activation;
B3B must hold actual acquire before artifact fetch/cache writes until it is ready.
Next B3A implements only pure candidate/URL locators. B2T timezone, D2C toolchain,
D2D actual rollback, native U1 and final finite-source gates remain open.
No app, native, build, profile, catalog or signing operation occurred; no application
tests or version increment apply to this Plan milestone. Product fit: extend
existing signed update/recovery authority without unsafe same-number replacement.

## B3A pure locator source qualification (2026-10-26)

Public e762b31fa3ddd89ecf95e6efd197b93765ae5091 on
codex/maturity-locators-20261026 admits explicit pure schema2 candidate/URL
parsing in the original discovery owner. The same asset guards serve legacy
selection; default URL behavior and DTO construction remain compatible. New
schema/maturity fields are untrusted hints. Candidate tuples retain listing
order and same-number stages, with no installed filter, crypto winner or offer.
Stock transport still rejects schema2 URLs even after opt-in parsing succeeds.

The exact export passes 166 pure locator and existing contained real-stock fake
transport/acquisition cases. Included are canonical encoded URLs, wrong fields,
aliases, size/count/type/ID/duplicate bounds, draft/feed/scope and incomplete
listing refusal. The reviewed pre-existing private pure test module, previously
absent from the public cohort, is now enrolled. Its private SHA256 remains
7bde1c4369f88eb11105c3f5d08145790e7bb4c18a9e9a89ea505d497826dd42.
The earlier 165-case source run overlaps the final 166 and is not added to it.

Stock export has 1019 inputs, inventory SHA256
773c33100932a66e75be1195f72ad0145f96760c1897b8eace80eba238718c39.
All sizes/hashes and executing exported origin are verified. Parent source and
owner/allowlist/test preimages plus a reverse-patch check retain code-only recovery.
Public push SHA matches; no GitHub status/check/action runs are configured.
Durable receipt: docs/patches/SUITE-06D2B3A-source-admission.json. Task evidence:
.tmp/suite06d2b3a-20261026-1535/VERIFICATION.json, exported-focused.xml,
SOURCE_ADMISSION.json, PUBLIC.diff and CI.json. [API contract](COMPONENT_MATURITY_LOCATORS.md).

Four runtime sources now differ from the original D1 pins: release_contract,
component_release_identity, component_release_signature and github_component_releases.
Finalize/re-admit that existing source set before native build; no new frozen
dependency was required. B3B is the next narrow service/exact-offer planning step;
B3I must qualify stage-aware installation destinations/references before actual
schema2 acquire. B2T actual IANA-date, D2C toolchain, D2D rollback and native/U1
gates remain open. No app/profile/feed/transport or signing/install activation,
private source overwrite, Local Only access or runnable app version change.
Product fit: make bounded update candidates explicit while retaining existing
signature, ownership and code-only recovery authority.

## B3B authenticated-offer implementation boundary (2026-10-26)

B3B planning is complete in [the exact integration brief](COMPONENT_AUTHENTICATED_OFFERS_PLAN.md).
The existing acquisition service, callable release transport and generic bounded
metadata primitive already supply the route. Actual source inspection identifies
ExactOfferAsset's legacy URL call, absent installed/epoch context and the optional
exact-expectation early return in revalidation as additional concrete seams.
The brief freezes their coordinated change in three existing code/test paths,
using the current FakeFeed/Response/no_executors fixture. No new service or
private test baseline is needed, and core/application_update.py stays read-only.

New metadata mode is explicit/default-off; malformed partial configuration holds
before marker creation. InstalledOfferContext is a format adapter supplied by the
original observer, not a lease/authentication owner. A canonical two-name policy
allows only metadata URLs; schema2 acquire is unconditionally blocked before
metadata refresh, artifact lookup/request or attempt/cache writes. Epochs are
in-memory and serial; no persistent ownership system or thread-safety promise.
Selection and exact revalidation must use one private shared verified routine;
revalidation cannot call public discover or skip fresh proof without expectations.

Next is B3B1 Implement under that brief. Source remains e762b31f; B3I still owns
real stage-aware references/destinations and original-root integration. Actual
timezone B2T, D2C toolchain, D2D rollback and final frozen-source/native/U1 gates
remain held. Planning read only explicit public source; no app, profile, network,
cache, package, signature or installation operation occurred. No app tests or
version increment are appropriate. Source pins:
.tmp/suite06d2b3b-plan-20261026-1605/PLAN_INPUTS.json. Product fit: extend existing
signed review while preserving fresh installed context and executable recovery limits.

## B3B1 contained authenticated-metadata qualification (2026-10-26)

Public b8849acc22ef4ceb310e3505cf6cb464c78aa701 on
codex/authenticated-maturity-offers-20261026 reuses the original acquisition and
callable HTTPS policy. Explicit default-off metadata mode binds actual repository,
original signed bytes, schema/stage/platform/assets, typed original-observer
context and serial in-memory epochs. Exact asset/offer defaults and legacy calls
remain compatible. Revalidation in opted-in mode always obtains fresh selection,
including without explicit expectations; changed/cancelled successful-offer
revalidation clears its view. Old replayed objects are refused.

The schema2 acquire guard executes before metadata refresh, artifact lookup or
cache/request activity, including a purported cached artifact. Stock policy
allows only the explicitly selected canonical metadata pair, not package URLs
or wildcard names. A context token is only an adapter value, not authenticated
original ownership; the real host adapter remains B3I's separate admission.
See [implemented API](COMPONENT_AUTHENTICATED_OFFERS.md).

The exact export passes 334 acquisition, locator and signature cases. Existing
no_executors/FakeFeed/Response containment blocks real network/process/installer
effects. Covered are all stages and same-number promotion, legacy transition,
floor/mixed-schema/equal/downgrade holds, cryptographic and asset/repository
mismatches, highest-group failure without fallback, complete pagination/order,
cancel boundaries, stale/pending/changed observation, epoch replay, fresh raw
metadata/asset changes, exact rechecks and final publication cache-owner change.
Legacy 166, intermediate 104 and source 333 runs overlap and are not added to 334.

Stock export has 1020 inputs, inventory SHA256
9cad159aecad99352d3f5b65ebadd435dc03a120ec8997c1833ca273d124b178;
executing origins and every member pin are verified. Parent/preimages and reverse
source-patch validation retain code-only recovery. Public SHA readback matches;
zero CI entries is no CI execution. Durable receipt:
docs/patches/SUITE-06D2B3B1-source-admission.json. Task evidence:
.tmp/suite06d2b3b1-20261026-1617/VERIFICATION.json, exported-focused.xml,
SOURCE_ADMISSION.json, PUBLIC.diff and CI.json. Private source owners are untouched.

Six runtime sources now differ from D1: release_contract, component_release_identity,
component_release_signature, github_component_releases, component_acquisition and
component_release_transport. Finalize and refresh/reverify their existing frozen
pins before build; no new finite-source dependency is missing. Next B3I plans
the original stage-aware installed observations, distinct destination and saved
reference/reopen/recovery boundary. B2T actual timezone, D2C toolchain, D2D actual
rollback, original-root/native/U1 remain open. No app/profile/installer, real
network/signing/key, user catalog or Local Only access occurred. No runnable app
version or user-facing What's New is implied by this source-only metadata patch.
Product fit: fresh signed update review with executable transfer and recovery limits.

## B3I installed identity and recovery planning (2026-10-26)

[Frozen identity contract](COMPONENT_INSTALLED_IDENTITY_PLAN.md) resolves the
version-only observation/path boundary through existing signed journal, staging,
connection publication and recovery owners. Plan complete; no wire/runtime change.
I1 next qualifies pure references/destinations on public b8849acc; I2 then plans
original-host integration. The unconditional schema2 transfer hold remains.
Exact source hashes and owner/update state: .tmp/suite06d2b3i-20261026-1647/PLAN_INPUTS.json.
Native/toolchain/date/actual rollback and final frozen pins remain separate gates.

## I1 pure installed-reference qualification (2026-10-26)

Public 618243148842f38943882de2c162b4ff942091e0 on
codex/installed-reference-rules-20261026 adds two pure helpers under component_staging.
They reuse exact verified DTOs, ComponentReleaseIdentity and relative-path rules;
full reference types/keys, signed release/inventory digests and stage-distinct
paths agree. Legacy bytes stay exact. DTO construction is not signature provenance
or original ownership. Existing runtime functions from guard onward are byte-unchanged.
No payload/journal/connection/install caller is wired to new helpers; no Data change.

All 383 exact-export staging/signature/payload/acquisition checks pass, including
51 new contract cases and legacy staging refusal of schema2 references. Earlier
runs overlap: first fixture guards interfered with pytest reporting; corrected
source run had 382 passes plus one sandbox-denied hardlink test; a premature test
against an unfinished export caused privacy rejection of pytest logs. Those
failed attempts are retained, not treated as export qualification. The final stock
export completed before testing and passed its privacy scan; the focused check ran
with disposable hardlink permission. No genuine network/native execution occurred.

Stock export: 1021 inputs, inventory SHA256
6b4a2ea5b9383c3b7ec927c571ba6053e07997a4fda1b6351edd39e7de03fae9.
Every member hash, exact executing origin, parent/preimages, reverse source patch
and pushed SHA verified. Zero GitHub check/status/action entries is no CI run.
Receipt: docs/patches/SUITE-06D2B3I1-source-admission.json. Evidence:
.tmp/suite06d2b3i1-20261026-1717/VERIFICATION.json and exported-focused-final.xml.
[API](COMPONENT_INSTALLED_REFERENCES.md) remains source-only. Seven runtime pins
now differ from D1, adding component_staging to the six previously recorded;
refresh/reverify finalized source before building. Next I2 freezes original-host
integration and its implementation child. Schema2 acquire stays held; B2T, D2C/D,
original-root, native/U1 and genuine rollback custody remain open. No runnable app
version or What's New change applies. Product fit: signed update identity survives
review without widening current execution, ownership or recovery authority.

## I2 original-host integration planning (2026-10-26)

[Owner/change/check map](COMPONENT_HOST_IDENTITY_INTEGRATION_PLAN.md) freezes
staging/journal3, connection2, current authenticated observation, original
bootstrap/Manager ownership, publication retry/settlement and root-verifier
boundaries. Additional mapped version-only consumers are bootstrap publication
path reconstruction and Manager settlement, assigned to B rather than ignored.
No duplicate installer or new authority is needed. I2 Plan complete; next I2A
implements explicit staging/recovery under the original owner, then B host binding
and C connected evaluation. Existing transfer/root-envelope/actual rollback/date/
toolchain/native gates remain held. Source pins:
.tmp/suite06d2b3i2-20261026-1747/PLAN_INPUTS.json. No application tests, runtime
or Data mutation apply to this documentation-only deliverable.

## I2A explicit stage-aware backend qualification (2026-10-26)

Runtime d621d7e669b6fa54bdc5f7e9b7c08368c00e5e0f and final API-documentation
e26b099695c5bd24ecdd1bafd8db3b2255df2238 are pushed on
codex/stage-aware-recovery-20261026. The original staging engine accepts explicit
release_schema=2/maturity and allow_schema2 recovery, authenticates metadata before
enrollment and transaction, binds complete references/platform, and uses journal3
with bounded independently signed prior history. It retains original admission,
locking, immutable publish and recovery readback; no new installer or lease.
Legacy defaults retain exact shapes and verified retained-code reuse after rollback;
new-mode destinations require absence. No host, connection, notification or actual
acquisition path is enabled. DTO/format flags never substitute for ownership/trust.

524 contained export cases pass across staging/payload/signature/acquisition,
Encyclopedia installation/standalone update, Manager production stage and Organizer.
Coverage includes original typed admission/owner loss, same-number alpha/beta/stable,
signed legacy transition and prior-stage recovery, numeric promotion/floors,
occupied targets, tamper/stale/schema regression, cancellation across publish,
saved journal/readback, retained Data and bounded/missing/foreign prior history.
The earlier 111-case run overlaps and is not added. No native health is established.
The final doc-only followup corrected I1's old unwired-helper description: its
runtime/test members are identical to the tested export; evidence reuse is pinned
in .tmp/suite06d2b3i2a-20261026-1817/DOC_FOLLOWUP.json. Final stock source count
1022, inventory SHA256 0ba5f60edeafa1f02931cebb895d29b5215bb9fefe5776e1587c4e81bdecec4b;
tested inventory dbf026acd4375dfd7b0f7aa52550d80d9940ad09508691646d0418974c85104d.
Every member pin, exact executing origin, preimages/reverse source patch and
remote SHA verified. Zero GitHub CI entries means no execution. Receipt:
docs/patches/SUITE-06D2B3I2A-source-admission.json; [API](COMPONENT_STAGE_IDENTITY_RECOVERY.md).

Scope correction: Swarm companion installation does not consume component staging;
it uses its own backup/publication service, so no Swarm check is claimed. The
unexported manager_component_stage_scope test remains a B/native gate; this slice
uses the existing Manager production/standalone regressions and new original-scope
fixture checks, not a claim of actual native custody qualification. Seven runtime
frozen pins still need finalized-source refresh before building. Next B implements
the frozen original-host saved identity/current observation/publication settlement
scope. Schema2 acquire stays held; root-envelope, actual rollback archives/custody,
B2T, D2C/D, native/U1 and connected UI acceptance stay open. Private source owners
were not changed. No runnable app version/What's New applies. Product fit: preserve
signed update identity through existing recovery without widening live authority.

## B1 saved Reader selection qualification (2026-10-26)

Public 449bb10611bdc1633dc5dc1733f1d7c4fd4b91e4 on
codex/reader-selection-identity-20261026 qualifies the existing ReaderConnection/
ReaderConnectionStore persistence boundary before dependent B2 original-host work.
Appended release_schema/maturity/release digest retain old positional defaults.
New saved schema2 has exact keys/types, canonical numeric identity, lower SHA256
digests and bounded local paths; unknown/malformed fields refuse without writes.
The existing settings writer/stale guard supplies backups, publication and readback.
Legacy unknown selection fields remain compatible and block format promotion
rather than being pruned. Explicit selection rollback retires only known stage
identity fields; it is not an installed-code rollback or Data migration.

Inventory review retains an explicit expected identity while rechecking payload/
version/platform; it cannot authenticate stage or infer one without expectation.
The original RootReaderSelection.context refuses schema2 until B2 extends the
existing Manager helper's exact five-field/string context and original-selection
validation. No helper/native/host/current-observation/publication/Manager settlement
or acquisition path is enabled. Parent B remains incomplete, with B1/B2 dependency
boundaries recorded in the integration brief. This avoids claiming a complete host
workflow from persistence component checks.

All 280 exact-export cases pass across connection, installation, standalone update,
Manager production stage, Organizer installation and acquisition, including 36 new
selection cases for save/readback/reopen, stale/version/inventory drift, stage
equality, exact fields, malformed/false-like previous selections, unknown correction
retention, selection rollback and the helper hold. The earlier 103-case run overlaps
and is not added. Stock source 1023 inputs, inventory SHA256
e333718c3666cc6d76b3b7bd9a798fabf299082f2ba19ba85b34fc2c9857eb31;
every member, exact executing origin, parent/preimages, reverse source patch and
remote SHA verified. Zero GitHub CI entries means no execution. Receipt:
docs/patches/SUITE-06D2B3I2B1-source-admission.json. Evidence:
.tmp/suite06d2b3i2b1-20261026-1847/VERIFICATION.json and exported-focused.xml.
[API](READER_SELECTION_IDENTITY.md); related source API pages reconciled before export.
Eight runtime pins now differ from D1; finalize/reverify before native build.
Next B2 binds signed original-host state and publication/settlement identity. C's
connected UI/native/package and actual rollback/root-envelope/toolchain/date gates
remain open. No live settings/catalog/Local Only access occurred; private source
owners remain untouched. No runnable app version/What's New applies. Product fit:
preserve explicit release identity through existing settings without widening trust,
original execution authority or recovery scope.

## B2 original-host identity source qualification (2026-10-26)

Public 54bab2ae3f483fc44193dde85c08fafdcf43beb4 on
codex/reader-host-identity-20261026 completes B's explicit backend source scope.
Existing installation/binding owners gain default-off schema2_identity format
support, authenticate full active references against original signed history,
retain exact saved equality and current snapshot tokens, and bind publication/
recovery and Manager settlement to complete selected identity. Current tokens
include active/journal/settings/release/trust/selection and owner/delegation state.
The original metadata observer is explicit; no token or format flag creates a lease.
Exact legacy/new Manager helper contexts retain selected identity separately from
publisher provenance, with original typed selection/root/native checks intact.

350 export cases pass across connection, installation, notifications, standalone
original-owner fixtures, Manager production stage, Organizer, acquisition and the
reviewed named Data-contract module. The latter was absent from the old cohort;
its inspected synthetic-only source was enrolled by exact hash, reusing admitted
fixture dependencies. Current Data read obligations/code-only recovery remain.
Same-number metadata promotion, stale/current observation, saved-stage/digest
mismatch, readback/reopen, prior recovery and update/recovery publication identities
are covered. Constructor/private publication injections are component evidence;
host crypto/process actors are injected where declared. Existing metadata signature
and engine evidence is not relabeled as genuine native execution. The first run
had the superseded B1 helper-hold expectation; the next exposed a genuine opted-in
status gap (mismatched saved stage could say setup complete). That owned B2 gap is
fixed as a held status, deduplicated by targeted backlog search; no independent
bug scope was added. Earlier 163/178/180-case runs overlap final350, never summed.

A bounded gpt-6-astra/high read-only source consultation confirmed that extending
selected helper identity does not create signed installed authority; independent
binding.current authentication and full settlement comparison remain mandatory.
Reviewed source and evaluation are retained in
.tmp/suite06d2b3i2b2-20261026-1917/AUTHORITY_REVIEW.json and VERIFICATION.json.
Stock 1025 inputs; final inventory SHA256
85660530c7399f615375ffc737fff605016e225e72466dd89516ad0444d41e3c;
tested inventory 6dbb0ca36b7a53d27c1b3a137978a33a10c96ea81d4ac436bbda48f42bdd7f1f.
Final API sentence reconciliation changed no runtime/test members, with exact-pin
reuse recorded in DOC_FOLLOWUP.json. Every member, seven executing origins,
preimages/reverse source patch and remote SHA verified. Zero GitHub CI entries
means no execution. Receipt: docs/patches/SUITE-06D2B3I2B2-source-admission.json;
[API/limits](READER_HOST_IDENTITY.md). Private source owners remain unchanged.

C's next action is an exact admission audit, not an unqualified native retry.
The unconditional acquisition guard stays. Confirmed original requests also
produce pending observations; later revalidation admission must bind that original
request without a generic bypass. Normal compiled profiles, flat-root enrollment,
root envelope, B2T dates, D2C toolchain and D2D actual rollback archives/custody
remain open. Fourteen runtime pins now differ from D1 and need finalized-source
refresh before build. Connected UI maturity labels, small/1080p review, startup/
Close, saved completion/recovery and exact native/package criteria are not passed
by source tests. No live settings/catalog/Local Only access occurred; no runnable
app version/What's New applies. Product fit: carry full signed identity through
existing owners without widening ordinary manual selection or execution authority.

C review disposition (minor clarity): the new held-status wording refers to the
original owner; confirm a concrete host/connection action and visible maturity
labels in the actual journey. Backend status is held, not novice/UI acceptance.

## C connected-admission audit (2026-10-26)

[Frozen criteria/result](READER_CONNECTED_ADMISSION_EVALUATION.md): NOT ADMITTED;
C remains incomplete, with no native/GUI/package attempt. Public 54bab2ae, source
inventory 85660530c7399f615375ffc737fff605016e225e72466dd89516ad0444d41e3c
and every one of 1025 members match. Existing 350-case B2 evidence is retained
under exact pins. Fourteen runtime members still differ from D1's frozen subset.
The contained MaturityFeed probe uses actual disposable fixture signatures, fake
HTTP and socket/process guards. Acquisition holds on schema2_installation_not_admitted;
fresh revalidation separately holds on installed_context_held_or_changed after a
pending observation. Both add zero requests/cache entries; stale offer state clears.
It is not original native request execution. C1 is the next source-only Plan to
freeze exact original-request authority and read-only revalidation checks, while
discovery/notifications stay held and the unconditional transfer guard remains.

Compiled PROFILE=None and entry_binding root/child binding calls retain legacy
defaults; no source backend flag is a normal-profile admission. The root verifier
retains its separate outer envelope. Existing D2 owns those entry/profile/envelope
gaps. D2C/D2D keep actual environment and rollback-pair responsibility. Only the
known approved Pillow cache was rehashed: 7,237,707 bytes, SHA256
fdafc9cce40277e0f7a0feabce0ee50dd2fa1800f3b38015e51296b5e814048d.
No installation, extra download or native-environment re-inspection occurred;
older installed-state/archive-absence observations are not asserted fresh.
Durable receipt: docs/patches/SUITE-06D2B3I2C-admission.json. Probe/cache evidence:
.tmp/suite06d2b3i2c-20261026-1950/ADMISSION.json and CACHE_READBACK.json.
No runtime source or Data changed; no app version/What's New applies. Product fit:
retain original authority and recovery while turning a blocked connected attempt
into a narrow evidenced next action, not a repeated unsafe native retry.

## C1 metadata plan and launch-projection scope correction (2026-10-26)

[Frozen API/authority/acceptance](ORIGINAL_REQUEST_METADATA_REVALIDATION_PLAN.md)
completes C1 as Plan only, using public 54bab2ae and existing exact metadata kernel,
ConfirmedEncyclopediaUpdate, original lease/custody/generation and applying-state
checks. Normal pending discovery/revalidation stays held; no flag normalizes it.
The future metadata-only method returns no permit, never fetches artifacts or
changes request/installation/Data state, and is not wired into apply/acquire/profile.
Short original-owner checks bracket HTTP; no new root mutex spans network work.

Necessary bounded inspection found a distinct remaining launch projection in
DeploymentOwner.launch_standalone_encyclopedia. Static AST proves its non-recovery
expected mapping is always schema1 with four keys, while schema2 selections have
seven. Thus it safely refuses the target before launch even when the other gates
are later admitted. This is static source evidence, not an attempted native run.
Targeted open/resolved backlog search found no matching Reader owner; narrow
SUITE-06D2B3I2B2R1 keeps the fix under the existing source owner rather than adding
an unrelated bug scope. B2/B completion is reopened; their earlier bounded 350-case
evidence remains valid but did not cover this target branch. Preserve it unchanged.
R1 reuses connection_from_release after exact request/phase checks, keeps full
recovery selection and all existing release/native custody/Close/health guards.
It has priority; metadata-only C1A follows on the accepted R1 source baseline.

Exact source pins/counterexample: docs/patches/SUITE-06D2B3I2C1-plan.json and
.tmp/suite06d2b3i2c1-20261026-2020/PLAN_INPUTS.json. No runtime/code/test/environment
change occurred; documentation checks and scoped review qualify this deliverable.
C remains NOT ADMITTED. Existing D2/toolchain/date/actual rollback and final-source/
visible/native/package gates remain open; no app version/What's New applies.
Product fit: retain original authority while correcting an evidenced incomplete
launch boundary before layering a new read-only metadata route.

## B2R1 source rework complete (2026-10-26)

Public 58cdcd6f32d184ac644d2346dce28eb37fa97dce replaces only the original launch target's
legacy projection with connection_from_release and preserves the complete current
selection for recovery. Typed registered request/record/phase checks precede offer
access; full selection/release equality precedes attempt persistence. Existing
custody, Close/drain, health and acquisition holds remain. 196 focused tests pass
on source and exact 1,025-file export (overlapping evidence, not additive).
Retained first-run failures were fixture owner-marker misuse, corrected by using
the canonical persisted record and asserting exact refusal reasons. Injected
schema2 cases stop before native launch; no production activation is claimed.
The reverse patch and parent verify source recovery without touching Data.
C1A follows the frozen metadata-only plan; C stays NOT ADMITTED. No runnable
checkpoint/version/What's New or managed-environment change applies.

## C1A metadata-only source result (2026-10-26)

Public 39cfa4f3f9ce50f0d05ba107045bbe51d94425ec implements the three frozen methods in
the existing acquisition, original DeploymentOwner and standalone bootstrap owners.
The shared selector leaves live observation checks with its ordinary callers;
their normal pending refusals remain. The explicit route binds the original offer,
context, owner/request/generation/custody, applying phase, signed snapshot and typed
Manager delegation before/after HTTP. Cache/trust/offer/epoch/cancel checks repeat
after callbacks. Failures invalidate offers. Success returns None, never a permit.
Original required normal Close receipts stay exact; a fresh already-idle request
does not adopt an earlier abnormal exit. No artifact/cache attempt, observer rewrite,
apply/acquire/profile wiring, native launch or Data/settings/journal mutation added.

427 focused cases pass on the final exact 1,025-file export; reverse source patch
checked. Existing/new signed feed and original-host fixtures retain their declared
crypto/process injection limits. Earlier fixture-only failures and superseded source
checks are retained in docs/patches/SUITE-06D2B3I2C1A-source-admission.json; counts
overlap and are not summed. CI has no configured executions, not a CI pass.
Navigation update adds no new errors to the private map's existing missing public
source references. Frozen build pins require final reconciliation, not speculative
native retry. No runnable checkpoint/version/What's New applies to this opt-in API.

C stays NOT ADMITTED: schema2 acquire still refuses even after metadata success.
Next C1B is Plan only for exact original-request continuation/transfer admission:
the request is already applying after begin, so ordinary apply must not begin it
again or reset pending state. Reuse stock owners and preserve original exclusion,
stale guards/cancellation/recovery. Existing D2 owns compiled root/child/profile,
toolchain and actual artifact/rollback gates; native/UI/package acceptance is open.
Product fit: fresh public metadata review preserves original authority and recovery
without turning a notification or callback into installation permission.

## C1B acquisition admission plan complete (2026-10-26)

[Frozen original-request acquisition/handoff plan](ORIGINAL_REQUEST_ACQUISITION_ADMISSION_PLAN.md)
reuses public 39cfa4f3 source, stock artifact/cache transport and original installer.
The exact applying request must not begin twice or acquire twice; metadata checks
remain outside the existing locked component stage. Shared identity/custody/Close
checks survive publication, while unchanged baseline belongs in preflight before
mutation, never successful scope exit. A bounded read-only Astra/high review
confirmed this source-backed split; no new lease, installer or generic pending flag.
Next C1B1 owns the seven-file explicit source-only acquisition/one-shot handoff
outcome. Ordinary schema2 acquire and pending callers remain held; actual signed
target/root/archive/rollback/toolchain/profile and native/UI/package gates remain
with D2/C. Plan receipt: docs/patches/SUITE-06D2B3I2C1B-plan.json. No application
code/tests, environment, Data or production execution changed; C is NOT ADMITTED.

## C1B1 transport prerequisite correction (2026-10-26)

[Exact artifact transport Plan T](EXACT_ARTIFACT_TRANSPORT_PLAN.md) records new
discriminating handoff evidence: the stock metadata-only policy deliberately
refuses schema2 archives before its underlying opener. Keep the existing negative
test; the seven-file C1B1 implementation must not silently widen transport scope.
C1B1 remains incomplete/unpublished, with preimages, WIP.diff and diagnostics in
.tmp/suite06c1b1-20261026-2145. Preliminary legacy passes are not final candidate
acceptance. Syntax/whitespace/reverse patch checks qualify only safe source recovery.
T1 is the next narrow source-only prerequisite: one exact archive URL in a separate
opener, preserving original metadata policy and existing qualified redirects. A
bounded read-only Astra/high review confirmed exclusive initial-URL scope and stock
ephemeral downloader reuse. After T1, reconcile WIP and finish C1B1's entire matrix.
Receipt: docs/patches/SUITE-06D2B3I2C1B1T-plan.json. No artifact network download,
code deployment, acquisition guard relaxation or production profile occurred.
C stays NOT ADMITTED; actual CDN/artifact/rollback/root/toolchain/UI/native/package
qualification remains with existing owners. No runnable checkpoint/version applies.

## T1 exact-asset transport source complete (2026-10-26)

Public 787c4cb799756fd86ceedb11efb7e5f29ece3a83 adds only the frozen exclusive asset policy
and fresh transport factory. Exact stock source/name/size/schema2 URL validation
and exclusive initial URL checks leave normal metadata/default policies unchanged;
only existing qualified redirect origins/hop bound carry over. Existing GET,
credential stripping, timeout and redirect handlers remain. No global opener,
automatic CDN qualification, signed-content or installation authority is created.
208 focused source and exact-export cases pass (overlapping, not additive);
all 1,025 exported members and reverse source patch checked. CI has no configured
executions, not a CI pass. API/docs and affected navigation updated with zero new
map errors against 684 existing private target errors. No runnable version applies.
C1B1 WIP remains untouched/unpublished; its patch apply-check passes on T1. Resume
it in a fresh reconciled checkout and compose the exact scoped stock downloader
before final handoff/refusal/recovery qualification. Ordinary acquire(schema2),
production profiles and actual CDN/artifact/root/rollback/toolchain/native/UI/
package gates stay held. Receipt: docs/patches/SUITE-06D2B3I2C1B1T1-source-admission.json.
Product fit: one exact reviewed transfer scope reuses stock transport safely.

## C1B1 original-request handoff source complete (2026-10-26)

Public 4470cd19f8417214a68b382034ac091a47e03a25 implements the reconciled T1-scoped stock
downloader and single original installer handoff. Waiting begins once; already
applying continues without a second begin. Fresh exact metadata precedes both
transfer and cache hashing; original result/review and service-owned file are bound
to the bootstrap. Shared identity/custody/Close checks survive legitimate publication;
no-stage/baseline checks stay outside HTTP/stage and before mutation. Existing
Data compatibility, one-shot installer body, publication retry and recovery remain.
Cache root/marker/owner binding rejects substitutions before foreign access/cleanup.

500 cases pass on the final exact 1,025-member export; reverse source patch checked.
Earlier 497/28/4-case source results overlap and are not summed; superseded fixture
failures and transport/floor holds remain retained. Read-only Astra/high review's
reconstructed acquired-object gap was fixed and discriminated by exact input tests.
Focused checks cover changed requests/delegation/state/cache, cancellation, no lock
over HTTP, same-number maturity, saved retry and original recovery. Host crypto/
process/HTTP delivery injection and actual-native/UI/package limits stay explicit.
CI no configured executions is not a pass. Navigation has zero new errors against
existing 684 private target errors; 14 frozen runtime pins still need final admission.

Independent F owns the existing metadata-versus-stage numeric-floor discrepancy:
legacy 0.1.0-alpha.8 is displayed above numeric floor 0.1.0 but unchanged stage SemVer
refuses supported_component_floor. C1B1 retains that safe hold and unchanged
sentinels; valid positive handoffs use the broader signed fixture floor 0.0.0.
No stage rule is weakened here. F will reuse the canonical numeric/stage helper
and update that retained expectation only with accepted staging/host checks.
Receipt: docs/patches/SUITE-06D2B3I2C1B1-source-admission.json. Ordinary schema2
acquire and normal profiles stay held; actual production artifact/CDN/root/rollback/
toolchain and real visible/saved/native/package qualification remain C/D2 gates.
No runnable version/What's New applies to this explicit source-only composition.
Product fit: one request-bound transfer/installer preserves exact lineage, original
user decisions, cache authority and recovery instead of creating another installer.

## F numeric floor alignment source complete (2026-10-26)

Public ae0950ea0393fc71ef4498682f1f9422fa6289b1 replaces schema2 staging's duplicate
SemVer/floor decisions with require_component_maturity_upgrade. Numeric floors
include legacy prereleases of that number when the numeric target is higher;
below-floor, equal/downgrade and legacy same-base transitions refuse. Schema1
continues through its existing SemVer branch. Canonical failures remain wrapped
in StagingHold with their original helper cause. Signed metadata/current/prior
custody, staging/journal, code-only Data and original recovery are unchanged.

354 focused cases pass on source and final exact 1,025-member export; reverse
source patch checked. At-floor alpha/beta signed prior fixtures stage and restore
their exact journal and Data sentinel; refused cases leave state unchanged. The
original host's retained floor hold is now an accepted saved/Close/health source
case. Prior hold diagnostics stay retained; counts overlap and are not summed.
Receipt: docs/patches/SUITE-06D2B3I2C1B1F-source-admission.json. No configured CI
executions is not a pass. Internal reuse changes no entrypoint/owner/test location,
so no map rewrite applies. 14 finalized runtime pins still need admission before build.

Next D2C is Plan only for concrete isolated toolchain/offline inputs/recovery;
existing one-wheel approval is cache/hash only. No installation/download authority
is inferred. Actual root/profile/archive/CDN/rollback/toolchain, visible/saved/
native/package criteria remain C/D2 gates, not source successes. No runnable
version/What's New applies. Product fit: metadata and installation use one signed
support/order rule while preserving original decisions, lineage and recovery.
