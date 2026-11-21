# Models lifetime and selection authority

G66 bounded Plan complete. [Frozen next child A1](LEARNING_MODEL_SELECTION_BOUNDARY_PLAN.json). Date: 2026-10-31.
No application code, UI, tests or model operations changed in this planning item.
Full LRN/G/H remain incomplete; implementation belongs to the linked children.

The next candidate was ModelResourceDialog. Source inspection revealed that its
production role is the base of ModelWorkspaceDialog. No direct first-party base
construction was found; tests instantiate it as a component. The canonical
workspace calls the base constructor and relies on layout positions 0/1/2. It
already provides the Models ribbon/Help. Adding a base Help row before those
widgets would break the real workspace and duplicate guidance. The base is a
candidate inherited-infrastructure disposition, not a new user entry; coverage
counts stay unchanged pending component/reading reconciliation.

One bounded read-only Astra/high consultation was accepted by the spawn tool;
it inspected source only and performed no edits, tests, runtime or nested work.
The primary independently checked inheritance, layout positions, shared methods,
registration callbacks and selector consumers. Main evidence:

- `qt_app/model_resource_dialog.py:: ModelResourceDialog._run` and `_finish`
  are inherited by the workspace. Closing discards terminal callbacks; cancelled
  delivery substitutes generic stopped text even after a successful return.
- `qt_app/model_workspace_dialog.py:: ModelWorkspaceDialog._apply_index`
  passes its saved registration receipt to a callback that changes review/group
  state, then `_registered`. `_registered` sets registration_applied and reloads.
- `_companion_registered` similarly mixes registration acknowledgment, companion
  choice metadata and refresh. Therefore terminal callbacks cannot all be
  blindly invoked during shutdown.
- `qt_app/model_selector_dialog.py:: ModelSelectorDialog._manage_models` checks
  Accepted plus selected_for_selector_id for choice; rejected registration can
  independently cause refresh via registration_applied. Registration completion
  is not acceptance of a model, import, training or companion choice.
- Workspace selector/import/training returns publish fields before accept.
  The base `_used` does the same. Final LearningOwnerDialog.done cannot protect
  those earlier fields. Reading/child-close ordering is a separate A2 boundary.
- ModelSelectorDialog has its own `_run`/`_finish`/preferences/managed-pack
  methods. It needs its own frozen scope and does not inherit the base fix.

A1 is executable next: retain task-owned successful return evidence and opt in
only reviewed-folder registration plus the single-file registration branch.
Use a validated data-only acknowledgement hook; record exact outcomes once,
without invoking UI reloads or publishing choice fields while closing. Cancel
stays Rejected. No return/failed/never-invoked calls must not invent success;
stale/duplicate terminal delivery cannot overwrite current state. Capture alone
does not qualify canonical mutation or prove rollback. Existing registry and
worker implementations remain authoritative and unchanged.

The workspace file contains 103 added / 3 removed unrelated lines. Its working hash
matches the retained H11 pin, and targeted _apply_index/_use/_registered/
_companion_registered methods match HEAD. A1 must preserve those dirty hunks,
use HEAD-based candidates and retain exact tested working/source identities.
Do not publish or qualify the private composition, or take over a newly active
or conflicting owner. The base and selector files are clean. Source dirty state
alone is neither ownership closure nor a global blocker; this plan grants only
the bounded nonoverlapping method scope.

A2 freezes reading/Close and return publication after A1; no new Help entry is
introduced now. B independently freezes the canonical selector contexts and
operation/return semantics. A1-first is severity scheduling, not a fabricated
technical dependency blocking B. Existing G16/G31/C3A holds and retained fixtures
remain unchanged. This is new inheritance/authority evidence, not another poll
of those settled blockers.

Product fit: preserve completed registration evidence while keeping operation,
selection, reading and execution authority distinct through canonical services.
No actual source/registry/model/receipt/provider/registration/native operation,
Local Only inspection, real profiles/preferences, Root/Reader/probe/reset or
retained-fixture access. No deployment/export/push/CI or version/release claim.
No pytest/planner/UI cycle is warranted for this document-only Plan; its checks
are source pin/AST assertions, exact owned-delta checks and documentation audit.
Navigation references will accompany the implementation that changes ownership.
Next: implement G66A1 after fresh target/index status, without waiting for manual
testing or silently adopting unrelated workspace work.

### G66A1 source implementation

Date: 2026-10-31.

Completed source repair: the shared Models task retains an opted-in successful
callable return before the coordinator may replace its payload with cancellation.
Current-task completion projects a data-only acknowledgement once, then preserves
the existing foreground callback or closes Rejected without UI followups.
Only reviewed-folder and single-file registration opt in. Stored resolution and
import capture retain their prior policy. Raw returned outcomes and projection
errors remain inspectable without an automatic mutation retry or rollback claim.

26 distinct focused synthetic cases pass: complete/cancelled/failed terminal
delivery after returned single/folder registration; duplicate/stale delivery;
never-invoked/raised/recovery outcomes; normal callbacks; projection failures;
registration-only call-site routing; the real coordinator's cancelled Qt signal;
and rejected-but-registered parent refresh without adopting a choice. No submitted
registry/model callable runs. Initial test-fixture construction error is retained
in `.tmp/lrn-full/g66a1/focused.xml`; the corrected fixture and later independent
checks are recorded separately, not counted as multiple passing matrices.

Changed source: base `_run`/`_finish`; workspace `_apply_index`/`_use` plus
`_acknowledge_registration`. Constructors/layout and all other methods retain
their prior AST; unrelated workspace provider/repository edits remain excluded
from the HEAD-based commit. Core registry/workspace services, shared workers,
selector consumers, shipped guides, Help and reading/lifetime guards are unchanged.
The new tests use isolated memory values and component dialogs, not a real-entry
journey. Models register-existing/folder journeys remain partial for this scope;
no new visual hierarchy or layout is claimed. The existing stopping text and
Rejected result remain in use; no incidental UI finding was observed in these
limited component states. No novice, full entry, package, actual mutation or
data recovery acceptance is inferred. Source-copy recovery verifies exact bytes
only. Existing composition/deployment/export/push/native and G16/G31/C3A holds
remain; no retained fixtures, Local Only, reset, probe or Root/Reader trial.

Product fit: retain completed registration evidence while keeping a model choice
under its existing Accepted authority, using the canonical Models/selector flow.
G66A1 stays Evaluate partial. Next: freeze G66A2 reading/Close and explicit returns
against these settled custody semantics; do not repeat unchanged worker matrices.

### G66A2A Close ordering

Date: 2026-10-31. [Frozen Close/return policy](LEARNING_MODELS_CLOSE_RETURN_PLAN.json).
G66A2 planning is complete; A2A source implementation is complete with Evaluate
partial. A2B return publication remains executable next, not implicitly fixed.

The base and workspace now settle shared Learning before rejected Close changes
flags, cancels a job, prompts for model notes, closes other children or tears down
artwork. Refusal keeps those authorities untouched. Direct done(Rejected) follows
the cooperative reject path; terminal task drain calls the existing shared final
done guard without recursive reject routing. Busy/closing owners cannot accept;
closing owners cannot submit another shared worker. Successful registration
acknowledgement still precedes final rejected completion through G66A1.

48 final focused cases pass: 22 new base/workspace Close cases and 26 existing
registration-custody integration cases. Tests exercise actual Qt accept/reject/
done/close routing, a marked reader refusing close, memory task cancellation and
once-only terminal drain, note/child teardown spies, busy acceptance and attempts
to start work while closing. No registry/model callable, real preferences or
native suite entry executes. A refused reader is tested as a component, not
novice comprehension or a real Models entry journey. The existing reader is
raised on refusal and the prior stopping message remains; hierarchy/layout are
unchanged. No incidental problem was observed within these limited states.

The supported updater reported up_to_date 26.1027.30824/build22943/prod once.
Constructors and unrelated methods, including the registration projection helper
and producer methods, remain AST exact. Core services, workers, selector, shipped
guides/Help and reading helper are byte exact. Unrelated workspace edits remain
excluded from HEAD-based candidates. Scoped source-copy recovery proves bytes
only. Existing map diagnostics remain recorded separately from task-owned checks.

Models register-existing/folder journeys remain partial for this change: real
entry, visual/novice/font/accessibility, actual registration, private composition,
native/package and data recovery evidence is not established. No deployment,
export, push, CI, fixture access, Local Only inspection, reset, probe or Root/Reader
trial. C3A/G16/G31 and existing composition/release holds remain unchanged.

Product fit: reading and notes keep authority before Models Close while canonical
task cancellation and saved registration facts remain intact. Next A2B must hold
return fields through asynchronous child closure and final refusal. It must not
re-register files, auto-accept delayed results or transfer this proof to G66B.

### G66A2B return publication

Date: 2026-10-31. Source implementation complete; Evaluate partial. The frozen
A2B outcome is implemented without adding Help, changing layout or running a
registry/model/provider operation. Next: independent G66B selector reading scope.

Reviewed choices remain private for base model, originating selector, import,
training, companion and generation returns. Final acceptance rechecks reading,
busy/closing state and the exact reviewed context before publishing the existing
public fields immediately before Qt Accepted/finished consumers run. That local
final point calls QDialog.done only after every veto-capable guard has passed;
there is no later shared guard that can refuse after publication. Direct
done(Accepted) follows the workspace's note/child guards. No new global service,
worker API, store, picker, generic orchestrator or context-wide epoch is added.

Child-close callbacks never accept automatically. Refused/deferred or still-open
children hold the choice and ask for an explicit action again. A discard grant
is reset after each acceptance attempt so it cannot cover later note edits.
Current identity, selection, draft, source inspection, registry and guidance
catalog checks hold stale returns. Verified base and import choices and prepared/
accepted guidance can be retried privately without registering again or automatic
replay. An explicit Plan action discards stale private guidance and prepares a
fresh review rather than looping on the same held result. Ordinary Models
planning uses its private configuration; public training-return fields stay empty.
Companion readiness uses a private choice, not a prematurely published field.
Existing candidate invalidations now clear that private readiness only.

Setup's existing retained generation flow reopens the same dialog after a held
handoff. A new visible session clears old public returns and the delivered marker,
while preserving the reviewed handoff and registration facts. A terminal result
is delivered only once within that session; late old callbacks do not accept a
new choice. G66A1's raw operation outcome, registration flag and acknowledged
identities are unchanged by rejected or refused returns.

83 final focused cases pass: 35 new return cases and the 48 existing Close/custody
cases. Cases cover normal synchronous consumer reads for all six modes, final
reading refusal, direct done bypass prevention, delayed/synchronous/duplicate
child callbacks, still-visible children, stale source/context/draft/registry/
catalog/companion bindings, discard-grant reset, no second registration/worker on
retained retries, ordinary planning, explicit stale-guidance refresh, Cancel
preserving acknowledged effects generation review reopening and raw-result retention when eligibility reads fail. The final XML is `focused-final-02.xml`; exact source identities are retained
under `.tmp/lrn-full/g66a2b/` and in the [source receipt](patches/LRN-01G66A2B-source-evidence.json).
Initial fixture-only construction/teardown failures remain in focused-01/02;
focused-03/04 and the earlier focused-final are intermediate coverage, not extra distinct passing matrices.

One previously selected Astra/high reviewer supplied bounded read-only source
advice. The primary verified the actual Accepted-only companion consumer and
Setup retained-dialog path, then implemented and tested the code. No worker edits,
runtime work, private-data inspection, nested delegation or chat messages occurred.
The old custody test fixture gained the new pure context helper; its assertions
and memory-only restrictions remain intact. Constructors, other methods and
module structure remain exact outside the named changes. The HEAD-based patch
excludes unrelated workspace provider/repository and map/document edits. `_update_actions` has an existing unrelated provider
fragment: only its companion-readiness expression belongs to this patch; exact
inverse checks preserve each composition rather than adopting that fragment. Core,
shared workers/reading/lifetime, external consumers and shipped guide bytes are
unchanged. Source-copy recovery is only an inverse/forward byte check, not data
recovery or deployment qualification.

New User Workflow Test: component states show the existing reader/refusal surface
and actionable held/retry status, keep return fields empty through refusal and
keep registration fact separate. No layout or hierarchy is changed; real Models
entry, visible-control journey, captures, first-time comprehension, advanced
customization, accessibility/fonts and native/package/private qualification remain
unverified. Existing broader workflow evidence is not promoted by these tests.
No incidental additional UI defect was observed within the synthetic states.
Other workspace mutation/loading intents and independent selector worker policy
are not silently qualified. Full LRN remains incomplete. C3A/G16/G31 and existing
composition/release/native holds remain; no fixtures, Local Only, reset, probe,
Root/Reader trial, actual model/registry mutation, deployment/export/push or CI.

Product fit: canonical Models and its consumers retain completed evidence while
the user's explicit accepted choice remains the authority for workflow handoff.

### G66B1 selector write custody

Date: 2026-10-31. G66B planning complete; B1 source implementation complete with
Evaluate partial. [Frozen B1/B2 policy](LEARNING_MODEL_SELECTOR_PLAN.json) and
[source receipt](patches/LRN-01G66B1-source-evidence.json). Next: G66B2.

This selector is independent of the workspace's base worker. Its three write
streams are friendly-name/Favorite preferences, managed-pack registration and
verify_and_record selection history. The existing registry contract explicitly
defines that history as verified selections, not completed execution. No change
to that settled meaning, model execution or usage-observation qualification.

Each opted-in successful callable return is retained before a cancelled terminal
signal can erase its payload. Current-task completion stores kind, exact captured
context, raw result and acknowledged/error disposition once. Data-only projection
precedes Close rejection. While closing it does not reload, filter, clear a pack
preview, open a child, publish selected identity/role/family/path/component fields
or accept a model/import choice. Foreground callbacks keep their existing UI role.
Projection failure preserves the raw return/error and holds followup/retry.

Saved preference acknowledgement retires only the captured submitted draft if
it still matches. The old foreground callback no longer unconditionally pops a
newer edit. Other resources' drafts survive. Managed identity must match the
captured inspected identity; verified-use data must match the exact typed return
and declaration. _UnavailableChoice is retained control data with acknowledged
false, not a successful usage write. No return or a failed/uninvoked callable
cannot invent success. Late/duplicate signals cannot replace a newer outcome.

38 distinct focused cases pass: 35 initial cases plus three additional controls.
The product source is identical across both runs. The first test source is pinned
as tested-35.py; the final module differs only by the three appended test function
definitions, with imports, fixtures and previous assertions AST exact. The old
worker matrices were not repeated. Tests cover three streams × three terminal
signals × normal/closing delivery, exact/new/other-resource draft preservation,
malformed and unavailable returns, stale/duplicate delivery, route opt-in and the
real coordinator's cancelled Qt signal with a memory result. Submitted canonical
service callables never execute; this does not prove actual saved state or native
safe use. No fixture-only failures occurred in these runs.

One source file changed: _run/_finish, one data-only projector, the three opt-in
call sites and the preference refresh's draft-retirement move. Constructor,
layout, all other methods, core services, workers, Learning helpers, guides and
existing Models workspace code remain unchanged. The source was clean before
this work. Exact HEAD-based candidates preserve unrelated map, roadmap and domain
contract edits; source-copy recovery checks bytes only. No new Help or source
coverage count is promoted. New User Workflow Test observation is limited to
synthetic component status/Close states: no new hierarchy or visual route; the
projection-error status gives Reload before retrying. Real entry, visible-control
journey, screenshots, first-time/advanced comprehension, fonts/accessibility,
actual registry/preferences/model/component work, private composition, native,
package and data recovery acceptance remain unverified. No incidental additional
UI defect was observed within these limited states.

B2 must preflight reading before UI effects, Close and return fields; it must
not gate completed-effect custody on reading. Its stock contextual guide covers
all selector modes, pending preference conflicts and managed/exact-copy recovery.
Because verify_and_record already writes history, a held choice must use stock
read-only resolution on explicit retry rather than count the same intent twice.
Startup admission/Close ordering and delayed return ownership remain B2 criteria,
not automatic successes under B1. B1's source interface prerequisite is met while
its actual/native qualification remains partial. No new agent consultation,
registry/model/provider/component operation, profiles/preferences, Local Only,
fixture access, reset, probe, Root/Reader trial, deployment/export/push or CI.
C3A/G16/G31 and existing composition/release/native holds remain unchanged.

Product fit: preserve completed selector effects and user edits while keeping
explicit accepted selection separate, using canonical jobs and registry services.
Full LRN remains active and incomplete. Supported update check once reported
up_to_date 26.1027.30824/build22943/prod; no update/restart work was needed.


### G66B2 selector reading and return

2026-10-31: guidance and reading/return source guards implemented; Evaluate
partial. [Source evidence](patches/LRN-01G66B2-source-evidence.json) and
[partial UI review](patches/LRN-01G66B2-source-review.json). Product fit: choose
an exact model, read contextual guidance and return deliberately without losing
another model's edits or replaying a completed write. Reuse stock Help/Library,
coordinated tasks, registry resolution/current checks and the resource browser;
preserve separate preferences, registry effects, caller execution and recovery.

All four selector modes use the same guide. Save/discard/new jobs, child openings,
Close and result publication settle reading first. Data-only B1 completed-effect
acknowledgement still runs before that preflight. Passive cached row/editor
reconciliation remains unconditional: refusing halfway through a Qt selection
signal could bind the previous model's editors to the new row. Refused filter
reload instead clears selection, retains per-identity drafts and requires Reload.
Save checks the current editor owner/baseline. Child closures never autoaccept.
Metadata returned from child reviews can wait for explicit Reload.

Normal verify_and_record retains its one hash and history write. Its additive
transient result carries the existing inspection and post-save registry revision;
the original five positional fields and equality meaning remain compatible.
Post-save revision-read failure retains the completed history fact but does not
authorize a choice. Explicit retry of a held selection uses the same exact path
through read-only canonical resolution, protection/declaration/managed-source and
current-file checks. No second history increment or fallback location. Public
choice fields publish immediately before final Accepted, after all veto-capable
reading/preference/artwork/exact-copy/companion and current-context guards.
Import collection remains a metadata-only proposal with no history/preferences
write. Accepted and Rejected sessions can reopen without stale public choices.

107 focused passes: 13 memory-only core cases, 51 selector source-widget cases,
38 retained B1 cases and five corpus/guide checks. Afterward only two startup
status strings, one matching test assertion and the new guide's failure paragraph
changed; three targeted language/guide checks pass. Current guide capture route
adds only captures/scroll/reader-close sequencing and passes eight Windows cases.
Thirty captures reviewed in both themes include all four modes, full article
scroll and source disclosure. The initial visual run failed because the stock
geometry walker included separate child windows; capture each owner before or
after its child, without weakening geometry assertions. Failed reports retained.
These are explicit synthetic widgets and isolated Learning storage, not real
application entry, model files, registry/preferences writes, provider execution,
native Root/Reader or packaged acceptance. Counts are coverage, not 118 distinct
cases; overlapping language/visual cases are not added to the 107-case total.

New User Workflow Test: source reviewer heuristic only. Task mode keeps Use Model
primary and options disclosed; import's primary says Use File Choice in Import.
Reading has named task sections, Find, fixed Return/Close and disclosed source.
Compared with the mature shared Models/import/Library patterns, ordinary/recipe
selector footers remain dense and truncate summary text; the same scope/choice
is also visible above. Broader density/comprehension remains open, not silently
accepted. Delayed verification's phase/elapsed/activity/Stop capture and actual
entry-to-saved completion are not proven by current static screenshots. Finish
that affected source feedback review next using the stock progress binding and
a reading-guarded owner cancellation route; do not add another orchestrator.

G66B2S records an independent startup-recovery gap: stock coordinator enrollment
precedes thread.start(), so a general exception without a job ID is uncertain
admission. Only its exact pre-enrollment shutdown/capacity errors clear task state.
Other errors retain attention, disallow retry/Close and tell the user to report
through Feedback. Fake failure tests do not establish actual owner drain. Search
of roadmap/backlog found no existing equivalent; shared coordinator changes need
owner reconciliation and exact rollback/observer semantics first. This remains
unqualified, not a passed startup criterion or global scheduling stop.

No reset, actual model/store/provider operation, fixture/probe/Root/Reader trial,
deployment/export/push/CI occurred. C3A/G16/G31, privacy, private composition and
release holds persist. Source-copy inverse/forward recovery is not data recovery.
Full LRN and this journey remain open; no user manual testing substitutes for the
remaining automated source work.


### G66B2 delayed-work feedback and Stop

Source subset advanced after 6c9ff272. [Progress evidence](patches/LRN-01G66B2-progress-evidence.json)
and [partial review](patches/LRN-01G66B2-progress-review.json). Reused the stock
WindowJobProgress binding with an owner-wired cancellation action; no shared
progress/coordinator/core/guide code changed. Phase, monotonic elapsed, unknown
activity and measured MiB are shown together. Stock empty unknown progress is
intentional; no fake percentage. Stop Work settles reading and requests safe
cancellation while keeping the window/observer. The separate close action says
Stop and Close while busy and disables during closing/unknown admission.

Completed preference, registration and selection-history effects remain retained.
Stop completion now explicitly names any returned effect and offers the correct
review/retry; More Status exposes full details. A held selection retry remains
read-only and cannot record history twice. Timers/activity clear on terminal or
presentation failure; hiding presentation does not prove unknown admission drained.
G66B2S remains unresolved. The shared binder and canonical core services are
untouched; public-source HEAD already supports the used external cancel API.

101 unique affected component cases pass: 93 final ordinary/Stop/failure cases,
six delayed cases and two independent preference/registration status cases.
The final Stop status branch was then rechecked in two current Windows cases;
all other source AST remains exact against the retained final99 source.12distinct
Windows cases and18reviewed captures cover metadata load, verification, held
retry, stopping, failure and the retained-effect disclosure in both themes.
Measured values are explicit memory-job counters; no real model timing or writes.
Original core13, guide5, ready/article30captures and unrelated Models matrices
were not replayed; guide/corpus/core bytes remain pinned and unchanged.

New User Workflow Test found and fixed the ambiguous Cancel/Stop distinction and
generic stopped message. Compared with mature stock Models/Library feedback,
the one operation row and disclosed details are consistent; broader ordinary
footer density, novice/accessibility and actual entry remain unqualified.
Rejected evidence is retained: initial tests assumed Qt busy-range/eliding-label
semantics rather than stock empty/activity/full-tooltip behavior; two font-name
captures rendered squares until the existing installed-font registration fixture
was reused. No production font/shared-component workaround was added. A More
Status test initially inspected the notification area instead of bound context;
the correct visible disclosure route passes. No same-input failure was retried
without identifying and changing its concrete cause.

Source-copy recovery only. Other operation-specific delayed captures, actual
model/preferences/registry/native/package/private/novice/recovery acceptance
remain incomplete. No release/version claim, deploy/export/push/CI, Local Only,
reset, fixture/probe/Root/Reader trial; C3A/G16/G31 holds remain unchanged.
Next: G66B2S shared-owner/admission reconciliation at the source/memory boundary;
do not infer no work from a missing ID or take over another owner's operation.


### G66B2S admission custody and definite nonlaunch

Source/memory implementation advanced; Evaluate partial.
[Receipt](patches/LRN-01G66B2S-source-evidence.json). Product fit: preserve exact
model-operation ownership when startup fails, permit deliberate retry only after
definite nonlaunch, and retain effects/observers instead of inventing success.

Stock Event/Thread construction is inside one pre-start exception boundary.
Definite failure uses existing coordinator finalization, releases slot/key and
detaches one-shot listeners. _pump_locked returns a local notification batch;
all six caller paths publish it after their outermost scheduler condition lock.
No callback runs eagerly under that lock, new notification thread, outbox or
alternate scheduler. Reentrant/raising completion observers cannot hide another
constructor-failure notification. New-failure diagnostic notification is isolated;
existing normal on_change behavior is a distinct G66B2T safety issue.

An arbitrary start() Exception cannot prove that the original thread will never
enter. Preserve its job, original thread object, slot, key and completion observer;
return its exact admission handle. JobProgress.admission_unconfirmed combines the
retained start error with an Event set only inside that original _run_admitted
entry. Public is_alive, ident and a timeout are never negative proof. Release
refuses uncertain ownership; shutdown skips an unconfirmed join and reports false,
including recoverable-job uncertainty. Once the original worker enters and later
finishes, existing terminal delivery and physical-thread rules apply. Entry is
not itself completion or drain. A never-entering launch remains an explicit hold,
not an automatic retry, fabricated failure/result, or passed recovery criterion.

CoordinatedCallTask records exact job identity before a synchronous constructor-
failure signal, and retains observer/identity before reporting uncertain launch.
Older manager DTOs without the additive observation remain compatible. Real Qt
selector Use controls over memory services demonstrate immediate-failure retry
and late-original completion without a second submission or duplicate history.
Its guide, layout, final Accepted field guards and Close policy are unchanged.
New User Workflow Test is limited to component status/action gates: constructor
failure offers the existing explicit Use action; uncertainty refuses Close/retry
and names Feedback. Actual visual/novice/native/package acceptance remains open.

Final exact-source evidence:36working cases (28new admission,5retained original-
scope,2core coordinator and1selector custody) plus22overlapping HEAD-candidate
cases. Six new scope-interface cases are explicitly excluded from clean HEAD;
that unrelated API is not adopted. Candidate tests change only module-loading
imports/sys.path; assertions and bodies remain exact. No unchanged guide/corpus,
model-selection service, old Models matrices or arbitrary full suite replay.
Failed incremental evidence is retained and excluded from counts; final36/22
runs pin the final product/test sources. Shared dirty source is preserved through
independent exact HEAD/working transforms, not whole-file staging.

Existing diagnostic on_change can raise before the worker try or between terminal
state and cleanup, stranding ownership. Source review confirms it; no real model
failure was induced. Backlog/roadmap search found no equivalent owner. G66B2T is
the next frozen safety fix with memory-only original-result/cleanup criteria.
Other operation-specific delayed states and broader LRN acceptance stay open.
No actual model/store/provider/reset, Local Only inspection, fixture/probe or
Root/Reader trial, deployment/export/push/CI. All C3A/G16/G31/release holds remain.
Source-copy recovery is not native/data recovery or private composition approval.


### G66B2T diagnostic callback safety

Bounded source/memory safety fix complete.
[Receipt](patches/LRN-01G66B2T-source-evidence.json). Product fit: a failed
status receiver must not interrupt the model operation, hide its returned facts,
or strand the original observer/resource owner. The canonical _changed entry
now isolates Exception failures from on_change; no separate notification service,
dispatcher, retry or worker is introduced. All other coordinator and Qt delivery
methods remain AST exact, including G66B2S admission and drain guards.

Two runtime-only fields are appended after the existing JobProgress fields:
notification_error keeps the latest diagnostic text, notification_failures its
count. They are excluded from equality/repr and do not replace the worker's
error/result/state. Updates use the existing coordinator condition after the
callback has failed; callbacks are not moved under it. A failing exception
formatter falls back to the exception class name. No traceback frames, new log,
persistent schema, default diagnostic-export fields or new sharing authority.
This rolling notification diagnostic is not a complete operation audit log.
Process-control BaseException handling is unchanged.

23 distinct working cases pass:14initial callback cases with product source
unchanged, one corrected identity fixture plus constructor-failure case, and
seven original-owner/core regressions. Initial equality test mistakenly compared
two separate DTOs whose existing Events/timestamps already differ; shallow-copy
the original instead. No production equality change. All other original tests
and assertions remain AST exact; the failed report is retained.15overlapping
clean HEAD-candidate cases pass; the one new original-scope case requires unrelated
uncommitted scope API and is explicitly excluded from that candidate claim.
No repeated admission, Models, guide/corpus or arbitrary full-suite cycle.

Coverage includes notification faults before worker invocation, progress and
after a returned effect; real worker failures/cancellation; external acquire/
update/pause/resume/release; queued cancel/unobserve/shutdown; raising/reentrant
observers and subsequent queued work; original physical thread ownership; broken
exception formatting; and definite nonlaunch with another diagnostic failure.
A source selector's visible Use control over explicit memory services returns
its original verified choice/history exactly once despite the status fault.
New User Workflow Test is limited to that accepted-choice/action component state;
no new layout or error copy, screenshot, novice study or real-entry acceptance is
claimed. Core notification diagnostics remain separate from task outcome.

Exact HEAD/preimage delta isolation preserves dirty original-owner/native source.
One source-file inverse/forward copy is recovery evidence for source bytes only.
T's frozen source/memory criteria are complete; full LRN/G66B2, remaining delayed
preference/pack/import states, permanently unconfirmed G66B2S launch and all real
model/private/native/package/novice/data-recovery acceptance stay open. No reset,
fixture/probe/Root/Reader, Local Only, actual store/provider operation, deployment,
export/push/CI or runnable version claim. C3A/G16/G31 holds remain unchanged.
Next: remaining dependency-safe G66B2 operation-specific delayed states as one
connected source review, reusing this canonical notification guard.


## G66B2 operation-specific delayed states

The four remaining source operations are reviewed together: display-preference
save, installed-pack preview, managed identity registration and recorded import
proposal. Reuse stock WindowJobProgress, Help/Library, selector and memory-task
fixtures; no new service, scheduler, storage or model execution path.

Reproduced held-return guidance incorrectly named Use Model for preview/import,
and Reload retained a registration preview from an obsolete catalog revision.
Operation-specific guidance now names the correct continuation. Reload expires
only revision-stale previews, preserving current proof. A completed save during
Stop also left an unsaved-edit notice: after reading permits UI refresh, retired
draft notices clear, and saved-effect display-dependent actions stay held until
Reload. Raw data-only acknowledgements and final Accepted publication are
unchanged. Reading refusal still preserves the current UI and explicitly says
to Reload before relying on displayed values; no auto retry or auto acceptance.

Evidence: [source receipt](patches/LRN-01G66B2-operation-delays-evidence.json) and
[source-component review](patches/LRN-01G66B2-operation-delays-review.json).
Original33cases passed; the final presentation fix reran only8affected cases and
7nearby regression cases (one overlap), giving39distinct passing cases. The52
reviewed dark/light captures retain38unchanged originals plus14current replacements.
Exact AST/source reuse is pinned: only two presentation/action methods changed
after the33-case run. The existing actor retains its checkpoint role by default.
No unchanged guide, scheduler or core matrices were rerun. Initial8failures and
superseded captures remain retained under `.tmp/lrn-full/g66b2d`.

Unknown-total work shows real elapsed/activity and responsive Help; managed work
also shows synthetic16/64MiB totals. Visible controls exercise reading veto,
failure/explicit retry, Stop/retained effect and completion. Memory save,
registration and recorded-use counts remain separate; import Accepted fields
are asserted at signal delivery, not claimed as visible parent completion.
Source font registration and1080p client layout are covered; native frame/DPR,
full keyboard/scales, uncoached comprehension and dense footer remain incomplete.
The existing singular-file grammar is low severity, reviewed/not planned here.

This is a local source checkpoint, not a runnable package. Real app entry,
actual saved stores/model files, original-worker cancellation/drain, native/
package/private composition and recovery remain unqualified. G66B2S indefinite
never-entry, G16/G31 and C3A holds remain unchanged. No retained fixtures, probes,
Root/Reader trials, resets, Local Only, deployment/export/push/CI were touched.
Next: establish real-entry composition and ownership eligibility before stronger
qualification; use independent dependency-safe LRN work if that gate stays held.
