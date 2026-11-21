# LRN-01G29 — Character Tag-link reading before reviewed effects

Plan-only result at 767109d8c375b86a22ae1acd5cd844735ca20a9c,2026-10-30 UTC. Parent LRN-01G;next clean active role
after [G28's retained reference disposition](LEARNING_CHARACTER_REFERENCE_TRIAGE.md).
No application content or test execution. [Static pins](LEARNING_CHARACTER_TAG_LINKS_PLAN.json).

Product fit: understand a typed Character Source,Character or Outfit record's
stable reusable-Tag link before the existing reviewed save. Reuse the canonical
bridge,role-compatible picker,incremental report and shared Learning readers;
keep System Knowledge,typed Character Knowledge and image facts distinct.

## Current caller,report and authority

KnowledgePage.show_character_tag_links constructs the report-wide dialog and
reloads Character state only when its applied flag is true. _link_tag_identity
opens an exact-Tag dialog after flushing pending Tag edits and checking staging.
CharacterRecordEditor._review_source_tag_links also opens the dialog. These
caller/editor files are dirty and remain reference-only. No Root/page/editor
constructor was invoked. The dialog and canonical bridge/test file are clean.

The dialog obtains bridge.report(),then filters an IncrementalResultModel with
page size200 by query,status or typed kind. Ready,linked,missing,ambiguous and
conflicting are distinct statuses. An exact-Tag entry checks its Category's
semantic role and offers Matching records or All compatible records;it hides
the report-wide Save Verified Links action. Preserve that branch and role check.

A selected ready row calls reviewed_link_plan and asks a confirmation before
apply_reviewed_link. Ambiguous/conflicting candidates enter the role-compatible
TagReferencePickerDialog. Missing rows may offer creation only when the bridge
finds one creation Category;Choose Differently Named Existing Tag offers no
creation. A created reusable Tag and the later Character Knowledge link are
two independent saves. The picker result may prove a Tag already saved even if
link preview,confirmation or application later refuses. That known Tag must not
be rolled back,hidden or described as unsaved by Learning settlement.

reviewed_link_plan includes competing unlinked typed records whose exclusion
choices may be saved by apply_reviewed_link. Those records remain intact and
need another compatible Tag. Exact names/aliases/roles are reviewed evidence,
not permission to confirm a Character or Outfit on an image. apply_safe_links
recomputes all ready report rows under canonical admission. UI query/filter and
Load More change the displayed rows,NOT this report-wide batch scope. Its
confirmation uses report.ready_count. Make that scope visible before the action;
do not implement selected/filter-only bulk semantics as a guidance fix.

The bridge's apply_safe_links and apply_reviewed_link enter _admission and own
the existing backup/stale/persistence/recovery boundary. Neither these methods
nor real catalogs/profiles/admission actors are executed or replaced here.
A successful dialog save sets applied=True,refreshes the report and remains
open for further explicit reviews. This is a multi-save workflow:do not copy
G27A's once-per-dialog handoff rule onto it. Close is separate from prior saves.

## Existing guidance and proven gap

The Knowledge guide explains browsing,Tag Save and separate image authority;
SDXL/foundations and recovery topics can be linked. Owner-generation setup
explains prompt proposals,not bridge collisions or persistent link exclusions.
None explains this exact dialog's global ready-batch scope,exact-Tag branch,
role-compatible picker,two independent saves or retained created-Tag outcome.
One focused decision guide/context is justified;preserve all45 existing article
objects. No duplicate Character editor or reference-search guide is implied.

No exact ContextHelpButton is currently present. Inherited LearningOwnerDialog
guards completion only;review_selected_link,choose_existing_for_selected,
_choose_tag_for_row,_save_reviewed_link and apply_verified_links can reach
pickers,confirmations or canonical effects without a reading preflight. Feedback
lookup also needs the established preflight. These are the specific LRN gaps.
No speculative core writer defect or native qualification is inferred.

## G29A frozen executable child

**Dependencies/phase:**Implement/Evaluate after this Plan checkpoint. Depends on
current shared Help/Library/Find/Return and lifetime guards,clean dialog source,
canonical bridge DTOs and role/picker contract. C3A/G16/native/package holds do
not block generated source reading checks;they still block their true dependents.

**Owned paths:**qt_app/character_tag_bridge_dialog.py,qt_app/help_content.py,
qt_app/learning_help_search.py,resources/learning/bundled_topics.json,new
 tests/test_learning_character_tag_links_ui.py;exact corpus-count assertions in
affected Learning tests. Reconcile only directly affected clean bridge UI tests
when changed visible controls/guards invalidate them;name exact nodes and retain
their prior intent. Owning contract/evidence,roadmap,journey/map/catalog/changelog
updates stay with the code. Dirty callers/components/workers and canonical core
writer remain pinned references. Do not adopt their outstanding work.

**Behavior/authority:**exact local Help/F1 and versioned offline Library/Find/
Return. Preserve query,filter,loaded rows,stable selection,details,tag-specific
scope and applied status. Settle reading before picker creation/entry,link
preview/confirmation/effect,batch confirmation/effect,Feedback and completion.
Revalidate after a modal confirmation before effects;refusal never queues or
replays a write. Make the report-wide all-ready scope explicit in action and
confirmation language while preserving canonical membership and exact-Tag
visibility. Preserve independently created Tags and existing failure/retry
semantics. After a known save,reading may delay Close but cannot undo it or
manufacture a second save. Continued explicit reviews remain legitimate.

**Research/reuse first:**use stock ContextHelpButton/readers/close_learning_libraries
and the existing bridge/picker/confirmation owners. No new matching,link plan,
transaction,index,queue,storage,session protocol,automatic repair or image action.
Do not move canonical bridge/database work to a thread merely because other
screens use AsyncCallTask:its admission and object/thread-affinity contract
would first need separate evidence. The present link/report saves are synchronous;
this child must not claim delayed native-writer responsiveness or safe forced
interruption. Full H retains that missing evidence. Exercise the existing
asynchronous guide-search phase deliberately delayed;no invented progress bar
for an immediate generated fake save or synchronous selection.

**Change-to-check map/routing:**single coordinator. Generated immutable bridge
DTOs and fabricated bridge/Tag/Character/picker/message-box/clipboard services;
never actual Character/Tag databases,bridge admission,canonical writes,live
catalogs,images or normal page constructors. Forbid accidental real constructors
in fixtures. Verify overview and exact-Tag modes;ready/missing/ambiguous/conflicting/
linked/unavailable-role/empty states;global batch under narrowed visible filters;
selection/Load More/Find/Return continuity;preflight before every side effect;
failed note save and physical guide-search drain;cancel/decline/fake failure/
retry;already-created Tag plus refused/failed link;known fake save with reading
open;multiple deliberate saves and Close without duplicate effect. Preserve
canonical service identities and count only the fabricated effects exercised.

Preview planner on all owned paths;select new UI,canonical corpus/context/parser
and directly affected count/control consumers. Reuse unchanged core evidence
only with matching inputs and explicit limits. No arbitrary whole shell suite or
native graph/recovery run. Source strings,component clicks and fake saves do not
prove normal Knowledge entry or persistence. Read-only static tests may assert
that canonical core/caller methods remain untouched;do not execute them as a
substitute for native admission.

**Visible review/evidence:**apply collectigen-ui-review/New User Workflow Test
against the stock link table/detail/footer and mature shared Learning flow.
Generated Windows dark/light1080p cases include overview/exact-Tag/filter/batch,
status explanations,guide/Find/Return,known created-Tag outcome,empty/recovery and
delayed guide search. Inspect full scroll extent and primary/secondary hierarchy;
record incidental confusion,clutter/elision and disposition. Keep actual writer
latency,fonts/scales/accessibility,independent novice,Root/Reader/package/global
Close unqualified. No screenshots or paths from user data/Local Only/retained
fixtures. Fixture-only routes remain partial journey evidence.

**Done/exit:**all named bounded source routes/checks and inspected captures pass;
no effect before reading settlement;correct report-wide count/scope under a
filter;independent Tag outcome retained;multi-save semantics preserved;all45 old
topics identical;source/artifact/runner/JUnit/capture identities retained with
failed evidence and disposable inverse/forward patch recovery. Review full
owned diff,owned docs/journey/map checks against existing error baselines,then
make a narrow local source commit. No runnable version/release/deployment/export/
push/CI while clean source/Pack/private-completeness/native gates remain held.
Full LRN/G/H stays incomplete,including actual native save responsiveness.

## Plan evaluation and next action

G29 is done with this concrete static/reuse analysis and executable G29A. The
retained193 roles now split9 infrastructure,28 source joins,two legacy,one G16
hold,one reviewed-open bridge and152 first-review candidates. Those152 are not
152 missing articles. Historical inventory/receipts remain historical.
Next implement G29A;do not repeat this Plan or reopen unchanged C3A evidence.
No new probes,Root/Reader trials,retained-fixture use,external messages or agents.


## G29A Character Tag-link source result — 2026-10-30

Exact Help/F1,Library,Find and Return now explain typed stable links,role-compatible
Tags,ready/linked/missing/ambiguous/conflicting records,exact-Tag entry,competing
exclusions and two independent saves. Save All Ready Links… names the whole
report scope;display filters and Load More never narrow it. Existing immutable
DTOs,incremental model,picker,canonical bridge and shared readers/footer are reused.
Product fit:understand Character Knowledge without confusing reusable Tags or
image facts;preserve existing admission,backups and deliberate review authority.

Reading settles before picker,preview,confirmation,effect,Feedback lookup and
completion,and is rechecked after confirmation. Refusal never queues a write.
Known independently created Tags remain saved when later link reading/preview/
confirmation/application refuses. A known link save remains applied while reading
delays Close;further explicit saves remain legitimate. No once-per-dialog write
restriction was introduced. Query,filter,stable selection/details and applied
state survive reading. Empty and zero-match displays now explain return/broaden
and retain the warning that filters do not narrow the batch.

46 topics/revision25/39 contexts;all45 previous topic objects are identical.
200 affected tests passed. After visual review found stale footer feedback on a
successful retry,the stock refresh_status_footer path was applied locally;
final37 bridge UI cases passed,including four refusal-to-success footer cases.
The other163 corpus/context/count-consumer cases retain their earlier200-run
evidence:their inputs did not change. Runs overlap and are not summed.

18 final Windows Qt cases retain42 directly inspected captures,1920x1080 logical,
DPR2,Segoe UI10,dark/light:overview/exact-Tag,selected/global batch,empty/no-match,
conflicting/unavailable creation,independent Tag retained then linked,exact Help/
Find/Return and delayed guide search. Real Qt batch confirmation was captured and
automatically declined. Generated report/bridge/picker/effects only;real database
constructors are forbidden. Search shows phase/scope/Elapsed1s/unknown-total
activity and cancellation/physical return without a queued link. Native saves
remain synchronous;no worker-affinity,latency or persistence claim is inferred.

New User Workflow Test compared the stock link table/detail/actions/footer with
G27A shared reading. The global batch is explicit and separate from selected-row
review;the exact-Tag route hides it. Role-unavailable creation offers an existing
Tag alternative. Help defines Character Source as series/world;two-save recovery
does not imply rollback of the first save. Final views have reachable actions
and no observed overlap. Long footer messages use existing More Status/details;
resizeable columns and complete keyboard/font/accessibility/novice-study coverage
remain unqualified. This is coordinator visual/editorial heuristic evidence.

Retained incomplete/failed evidence:reading-1 was stopped only after exact owned
PID/interpreter/command revalidation;source indicated an unstubbed Qt unsaved-note
warning,not a proven traced root cause. Qt warning Cancel stub added. reading-2
35 passes predates empty-state additions;affected-final-1 has200 passes. visual01
exposed stale footer text after successful retry;source/runner preimages retained.
reading-3 had4 failures because the assertion did not wait for the stock queued
footer refresh;reading-4 waits for actual published text and passes37. visual02
supersedes visual01. No failed run is acceptance evidence.

[Partial source review](patches/LRN-01G29A-source-review.json) binds tested source,
runner,JUnit,captures and disposable raw/patch inverse-forward recovery. The
original Plan and JSON stay historical. Actual KnowledgePage/editor entry,
native bridge admission/save/backup/stale/persistence,global startup/Close,
Root/Reader,package,independent human/font/accessibility and export remain open.
Dirty callers/shared components/theme remain pinned references,never adopted.
No actual catalogs,images,Local Only,retained fixtures,C3A probes or Root/Reader
trials. No version bump,deployment/export/push/CI;shared Pack,private-completeness
and clean source-composition/native gates still block those outcomes.

193 roles:9 infrastructure,29 source joins,2 retained legacy,one G16 hold,
zero reviewed-open bridge and152 initial-review candidates. Full LRN/G/H remains
incomplete. Next:review the first clean remaining frozen role against existing
guidance;do not reopen unchanged C3A planning or interfere with owner holds.
