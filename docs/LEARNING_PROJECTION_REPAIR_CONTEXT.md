# LRN-01G24D — Projection-repair reading and safe-use boundary

Plan-only source review at `9a88eeac`, 2026-10-29. The
[source record](LEARNING_PROJECTION_REPAIR_BOUNDARY_REVIEW.json) pins inputs.
No application import, constructor, test, repair, restore or recovery ran.
C3A/G16, retained fixtures and native Root/Reader/admission boundaries stay held.

Product fit: explain why a prerequisite is redundant before changing a training
rule, while preserving confirmed image facts, independent corrections and exact
recovery authority. Reuse the existing table, proof analyzer, verified writers,
journal and shared readers. Newly observed safe-use gaps take priority over
adding another guide to an unqualified mutation workflow.

## Existing workflow and instructional gap

The dialog lists stored and proposed prerequisites, target and storage authority.
Checking rows chooses apply scope; selecting a row shows its explanation. The
parent applies selected IDs after Accepted and separately confirms restore.
The dialog never writes rules. Apply errors are reported after it closes; a guide
must not promise that a failed parent save leaves the old review draft open.

The analyzer uses exact normalized rule/template composition, not fuzzy similarity
or image inspection. An existing A + B → B reduction can remove A only from a
proposed rule that already retains B and contains the required prerequisite set.
It leaves at least two distinct prerequisites. Undefined/unbound variables and
competing-result warnings prevent candidate admission. Eligible mutation targets
are explicit training-projection user merge/combine records and enabled System
Knowledge merge records; supporting proof comes from the current layered rule
set. Repair is not general duplicate deletion, intent classification, confirmation
of image facts or proof that the rule is appropriate for every actual image.

Existing authoring, legacy-list and intent-migration guides explain related
concepts but do not teach this selected proof/repair/restore sequence. One future
`automation-projection-repair` context and `learning:automation-projection-repair`
topic is justified after the safe-use findings below are resolved. No topic is
added in this Plan. Preserve all 40 existing article objects and unrelated roles.

## BUG-321: interrupted repair is outside ordinary Restore

The service journals before/after payloads, then saves user rules and System
Knowledge sequentially. Its exception handler restores captured original bytes
for earlier stores whose saves returned. Process termination between those saves
does not execute that handler. The operation remains applying rather than complete.
`undoable_operation` exposes only completed operations, and the inspected service
and startup call sites have no repair-specific interrupted-operation recovery or
hold. Generic image-history admission rejects this operation kind. This is a
source-evidenced recovery gap, not a reproduced native crash or a claim that all
backups are lost: verified per-store backups may remain available.

Keep BUG-321 independent from proof freshness. A later bounded evaluation must
inspect existing backup/restore routes and the intent-migration recovery adapter
before proposing any custom mechanism. It must distinguish all-before, partial
after, all-after-without-completion, diverged, unavailable and unexpected-path
states using fresh detached fixtures. Retain unfinished journal evidence and
refuse unsafe dependent mutations without overwriting unrelated newer data.
Do not claim automatic repair recovery or replace a pending operation with a
fresh repair merely because the ordinary completed Restore button is unavailable.

Normal completed Undo restores matching parsed JSON records with normalized
serialization. Immediate in-process rollback of an earlier acknowledged store
uses captured bytes. These are separate guarantees; neither implies qualified
native/concurrent recovery, startup admission, or general byte-exact Undo.

The same queued evaluation must include interruption during `undo_last`: it also
writes two stores sequentially under a separate repair-undo journal kind. Do not
assume an applying Undo can be retried through the completed-repair button or that
the intent-migration reference handles both operation kinds automatically.

## BUG-322: supporting proof needs a freshness boundary

`repository.combined()` combines loaded default/user layers. Repair recomputes
candidates from those layers and loaded System Knowledge, then calls per-store
`save_verified` directly. It does not call the repository's existing default-
freshness check. The current stale test changes the user file, not a default
supporting rule. A changed default proof can therefore remain in the in-memory
candidate calculation while the user-file guard sees unchanged user bytes.
Proof-only user/Knowledge authority may likewise escape a save guard when only
the other store is changed. Exact reviewed-candidate equality also needs evaluation
if memory is refreshed between preview and apply. These are source risks to
discriminate, not a claim that every variant has already been reproduced.

BUG-322 takes the next bounded step because it concerns an ordinary apply's
authority even without process interruption. It does not depend technically on
BUG-321, C3A or a native trial. Do not weaken existing guards, silently substitute
new proof under an old preview, or call a reviewed candidate fresh merely because
its ID still exists. Reuse existing repository/store freshness mechanisms and the
frozen candidate dataclass before designing another token/store/framework.

## D0 frozen executable evaluation

One coordinator owns a fresh bounded source/component evaluation for BUG-322.
Use only generated detached default/user/Knowledge/journal files and the existing
repair fixture/service/analyzer. No actual libraries, rules, Knowledge, images,
Local Only, models, Root/Reader, retained fixtures, hardware/host/first-write or
admission probes. Do not construct a native trial or reconfigure admission to
make a test pass. Dirty TagDatabase/conversion/AppState/main_window remain
reference-only dependencies; a real guard refusal is retained and routed.

Freeze the exact fixture and source identities before any execution. Start with
the smallest discriminating default-proof case: create a valid candidate using a
supporting default, change/remove that default after review, and observe whether
apply refuses before altering user/Knowledge/journal success state. Keep original
preview and current bytes so the result cannot be inferred from final hashes alone.
Then distinguish proof-only user and Knowledge changes and refreshed memory with
the same candidate ID if those routes are reachable in the unchanged service.
Run sequentially; no native process kill or retained-fixture reproduction.

D0 ends with explicit reproduced/not-reproduced findings, retained failed and
passing evidence, deduplicated owners and one frozen smallest implementation
contract if needed. Do not fix production code or redefine freshness criteria
inside the evaluation. A correction belongs under its appropriate child after
the input/read-set, expected refusal and tests are reviewable. BUG-321 retains its
separate queued recovery outcome; do not combine unrelated fixes for convenience.

## Conditional Help implementation after the safety gates

A later D1 may own only this dialog's precise guide, Help/F1/Library/Find/Return,
checked-ID proposal guards and affected tests/docs/map/journey metadata. Borrow
C1's non-writing proposal pattern, not another editor's known-saved callback.
All Accepted routes must validate a nonempty scope, preserve reading vetoes and
return one detached decision; parent/service keep repair and restore authority.
Teach before/after prerequisites, named supporting proof, selected versus checked
scope, separate notes, parent saved result and explicit error/current-review reopen.
Do not promise universal repair, blind retries, completed recovery for unfinished
journals or identical serialization after Undo.

Repair-writing acceptance depends on independently qualified BUG-321/BUG-322
outcomes. Non-writing reading work and unrelated authorized roadmap work are not
globally blocked. A future implementation needs actual lightweight visible entry
through generated canonical save/readback, selected/unselected and unrelated-field
preservation, conditional semantic restore and applicable fault/reopen evidence.
Inspect both themes at supported 1080p, keeping proof details readable; C1's found
blank-table/hidden-explanation issue is a relevant comparison rather than a reason
to assume this dialog has passed. Keep full journeys partial for excluded native,
package, slow storage, accessibility and independent novice criteria.

## Exit

D Plan ends with this contract, two distinct source findings and one ready D0
evaluation. No application tests or version change occur in planning. Corpus stays
40/revision19/33 contexts. Full LRN/G/H, remaining contexts/statuses/settings/terms,
native/human/package and shared source/private completeness/export/deploy/push/CI
remain incomplete. C3A/G16 and retained fixtures remain held. Next: D0 evaluates
BUG-322 in fresh detached fixtures; no new native or retained-fixture probe.


## D0 evaluation — BUG-322 reproduced, 2026-10-29

[Retained component receipt](patches/LRN-01G24D0-EVALUATION.json) records the
exact executed script, primary source pins, generated preview/current/after
payloads, fixture hashes and journal events at source `8781235c`. Six sequential
cases completed. Unchanged repair succeeded; changed target bytes were refused
and preserved. Four frozen safety criteria failed: removed supporting default,
proof-only user support and proof-only Knowledge support still produced completed
repairs, while refreshed default support changed the resulting prerequisites
under the same selected candidate ID. Persisted records confirm those results;
unknown fields survived. These are reproduced detached component failures, not
native crash, host/admission, packaged, concurrent or live-data qualification.
No production fix, Qt state or BUG-321 recovery scenario ran. Dirty reference
dependencies limit transfer to other source artifacts; primary pins stayed fixed.

### D0A frozen correction contract

Next `LRN-01G24D0A` owns only BUG-322 in the canonical repair service, its parent
handoff and focused tests/docs. Reuse existing loaded-byte/source-error guards,
verified saves, candidate dataclass, before/after journal and backup/rollback.
Keep dirty TagDatabase/conversion/AppState/main_window reference-only. The default
repository guard alone is insufficient: evidence proves proof-only user/Knowledge
and refreshed same-ID substitution too. Freeze a small repair-domain review
snapshot binding the reviewed candidates to their default/user/Knowledge paths,
file presence/bytes and loaded semantic proof. Apply must consume that reviewed
snapshot and selected scope, validate current disk and loaded proof before any
store mutation/success, and reject changed/unavailable/malformed authorities or
different proposals with a reopen/review instruction. IDs alone are insufficient.
Do not add a generic token/store/framework or bypass production admission guards.

Update every direct apply caller, including the Automation parent, so no writable
legacy IDs-only path silently skips review validation. Preserve the non-writing
dialog/parent boundary and existing per-store stale checks through actual save;
do not claim this preflight is atomic concurrent read-set locking. Tests must
turn all four reproduced failures into refusals with unchanged stores/no success,
retain both controls, cover missing/invalid authority and changed in-memory
proof, and preserve selection, unknown fields, semantic Undo and backup behavior.
Perform the applicable parent-entry component check and affected visible review
if that handoff changes; no new Help/article/layout or BUG-321 fix in this child.
BUG-321 recovery remains separate and still gates repair-writing acceptance.

D0 ends here with reproduced evidence and this executable correction boundary.
Full LRN remains incomplete. C3A/G16 and retained fixtures stay held; no new
Root/Reader, native first-write/host/admission probe or user-data access occurred.


## G24D0A proof-freshness correction — 2026-10-29

Repair now requires the original immutable review: candidates plus exact
default/user/Knowledge paths, loaded bytes and semantic payloads. Preflight uses
the repository default guard and all three stores, including proof-only stores,
and rejects changed disk, missing/invalid/unavailable input, loaded-memory drift,
unreviewed IDs and same-ID substituted proposals before mutation/success. The
parent retains that review across the dialog and reports review/apply refusal.
Verified saves, per-store guards, backups, rollback and semantic Undo remain.
IDs-only calls cannot write. This is source preflight, not atomic concurrent
read-set locking or interrupted-transaction recovery.

69 focused cases pass, including four D0 reproductions turned into refusals,
unchanged/stale-target controls, unknown fields, selected/unselected authority,
second-store failure rollback and semantic Undo. Eight generated Windows Qt
parent-component cases pass with ten directly reviewed light/dark 1080p-screen
captures. Actual dialog/error rendering is evidence; the lightweight parent
shell, injected faults and direct service tests are component evidence. Full
journey remains partial. The blank table area and unexplained projection terms
belong to conditional D1 guidance; unconditional restore language remains with
BUG-321. No independent novice, slow-storage, full keyboard/accessibility,
packaged, native Root/Reader or host/admission acceptance is claimed.

The coarse Qt planner selected252 modules, so bounded dependency review chose
the five relevant modules. Its broad combined run was stopped only after exact
task PID62336/no descendants were verified, retaining incomplete failed output.
A fresh ownership diagnostic isolated test_guided_setup_syncs_canonical_policy_views_and_new_intake:
it expects an immediate apply_source_automation_now call removed by pre-existing
dirty main_window.py.33 preceding ownership cases passed;the failed expectation
is out-of-scope source/test contract drift,not permission to re-enable intake.
The separate four-module focused run passed69. No unrelated source was changed.

[Source review](patches/LRN-01G24D0A-source-review.json) pins code,results and
captures;the full UI receipt remains incomplete rather than fabricating novice
or delayed-state acceptance. Exact inverse/forward recovery was rehearsed for
the three owned source files in a disposable copy. No application/version/release
checkpoint, export, deployment, push or CI claim: shared source/private-completeness
holds remain. Full LRN remains open. C3A/G16 and retained fixtures unchanged.
Next: D0B evaluates BUG-321 interrupted repair/undo recovery using fresh detached
journals and existing stock backup/restore services;no native kill/admission trial.


## G24D0B interrupted recovery evaluation — 2026-10-29

[Evaluation and D0C contract](LEARNING_PROJECTION_REPAIR_RECOVERY_EVALUATION.md)
complete22 generated component checks. All18 synthetic unfinished repair/Undo
states remain applying;the intent adapter ignores them. An ordinary Undo can run
again while its prior Undo stays pending,and a new reviewed repair can complete
alongside an older pending repair. Normal-save backups preserve both originals
byte-for-byte;stock copy2 into separate generated files succeeds. This is not
irrecoverable loss or an observed native/process interruption. Original/newer
state and unrelated sentinels are retained;no production code or Qt test changed.
BUG-321 remains open for D0C's connected pending hold and explicit recovery.
Full LRN/UI/native/package remains incomplete;C3A/G16/retained fixtures untouched.


## G24D0C connected recovery — 2026-10-29

The [recovery result and limits](LEARNING_PROJECTION_REPAIR_RECOVERY_EVALUATION.md#g24d0c-connected-recovery-result--2026-10-29)
record the completed detached/unbound correction:pending holds,explicit validated
before-state recovery,linked Undo,readback and guarded raw rollback.92 tests pass,
one real-hardlink check is skipped;12 Windows Qt source component cases and26
directly reviewed captures cover the existing panel,confirmation,Cancel,completion,
failure disclosure and delayed Close protocol. Native/enrolled recovery,full UI
journey,package/human and source-completeness gates remain held or incomplete.
BUG-321 is corrected only at this source boundary;no retained fixture was reused.
Fresh repair terminology/table guidance remains D1. Codex update is available;
checkpoint locally,then wait for user update/restart before frozen D1. Full LRN
remains open. C3A/G16,Local Only and native Root/Reader boundaries are unchanged.


## D1 frozen next child — focused repair reading and guarded proposal

LRN-01G24D1 depends on D0A and D0C's source boundaries,not native recovery
qualification or a C3A trial. Implement only additive repair-specific Help/F1,
offline Library/Find/Return and the existing non-writing checked-ID proposal
dialog. Reuse the C1 shared readers, contextual help, navigation return and
reading guards before Accepted/Cancel/Close. The Automation parent alone owns
the immutable reviewed proof and verified application. Do not add a writer,
recovery framework, provider or layout refactor.

Teach selected explanation versus checked apply scope, exact composition proof
and its limits, proof freshness/reopen, semantic completed Undo versus interrupted
recovery and native holds. Replace unconditional byte-exact restore implications
with the qualified current boundary. Keep notes under their separate explicit
save. Add only automation-projection-repair / learning:automation-projection-repair
if existing content cannot meet that context; preserve the40 existing articles,
revision19 and33 contexts until an additive content change justifies their count.
Make dense proof/empty-table findings understandable through focused guidance
before considering any separate layout outcome.

Freeze checks before edits: content/context inventory, focused reader/proposal
guards, actual Help/F1/Library/Find/Return controls, checked-scope handoff and
Cancel/reopen. Review new/changed visible states in both themes at1080p with
shared progress if any delay appears; native/package/independent human acceptance
stays explicit. Pin source/artifact/captures and confirm source rollback. Exclude
all actual libraries, Local Only, downloads, native admission/Root/Reader and
retained fixtures. One coordinator owns focused dialog/help/content/tests/docs;
unrelated dirty owners remain reference-only. This contract is frozen only:
implementation waits at the Codex update/restart boundary.


## G24D1 repair guidance result — 2026-10-29

The Codex restart was verified:26.1027.30824/build22943 reports up_to_date.
D1 now adds exact repair Help/F1 and offline Library/Find/Return using existing
ContextHelpButton,shared readers and C1 reading guards. Unsaved/failed notes and
a physically running search veto Accept/Cancel/Close before even empty-selection
validation; a refused action is not replayed. Accepted checked IDs are detached
and delivered once. The dialog remains non-writing; the parent keeps its original
immutable proof and verified save authority. Copy explains selected proof versus
checked scope,matching conditions,semantic Restore versus raw-byte rollback and
interrupted/native recovery holds. Parent status no longer promises unconditional
exact restoration. Reading notes retain their own explicit save.

One additive topic/context is justified by this exact repair/proof/recovery route:
41 articles,cohort revision20,34 contexts. All40 prior article objects are identical
to the preimage. Their article revisions,provenance,links and authority survive.
The new topic is source-reviewed only;installed compatibility is visibly unverified.

The initial reading run retained14 passes and two fixture-directory failures;
the setup was corrected. A six-module affected run then passed204 with one real
hardlink skip. Visual review questioned the new reader title;full-resolution inspection
showed it fits. The shorter editorial title is retained. The actual unconditional
parent restore wording was corrected within D1. Final affected rerun:
150 passed,1 skipped. Core recovery remains unchanged;the Windows-denied real
hardlink fixture is still explicitly unqualified. No blind same-input retry or
whole-suite pass is claimed. Planner mapping250 modules/unknown content asset
was bounded by the inspected direct readers,proposal,service and cohort consumers.

Six final Windows Qt source cases pass,with16 directly reviewed light/dark
captures at1920x1080 logical screen,DPR2. They cover proposal/check scope,focused
guide,Find/Return,failed note,delayed physical-search return and actual lightweight
Automation parent verified save. Real controls/record readback are exercised;
the parent uses an injected fresh unbound service,not native AppState/Root/Reader.
Captures use raw Qt grabs with no geometry traversal. Current title and text fit;
full proof remains available below ellipsized rows. The large table allocation
is reviewed/not changed:it supports many candidates and does not obscure the
primary action or proof. No independent novice,full keyboard/accessibility,
installed/package,slow physical storage,concurrent/native/crash acceptance.

[Pinned source review](patches/LRN-01G24D1-source-review.json) records sources,
results,captures,findings and exact recovery artifacts. Raw inverse/forward and
normalized patch rehearsal pass in disposable copies. This intermediate source
checkpoint has no app version bump,deployment,export,push or CI claim. The
existing missing shared Pack source/composition and private-completeness gates
remain;no forbidden live-state audit was invoked. Broader UI journey and full LRN
remain incomplete. G16 retains its explicit other-owner source hold;H retains
the complete acceptance matrix and actual allowed entry/package criteria.
C3A/G16 retained fixtures and no-probe/Root/Reader boundaries were not changed.
Next narrow action:refresh H's source-evidence coverage against these current
identities,leaving G16 ownership and native/package/human gaps explicit. Do not
adopt another owner's files or repeat settled C3A evidence.
