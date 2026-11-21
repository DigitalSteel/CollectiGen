# Full offline Learning Library — LRN-01D contract

Canonical parent: [LRN-01](ROADMAP.md). Frozen 2026-10-29 UTC.
D is a finite planning deliverable, completed by this contract. E owns content,
F owns library/pack/user-state services, G owns connected presentation/context,
and H owns final qualification. Source checkpoints never close the parent.

## Existing authority and gaps

Reuse `LearningTopic`/`LearningTopicIndex` and stock SQLite FTS5; original Help
guides remain unchanged with explicitly unrecorded provenance. Reuse the shared
Help footer/reader and search task lifetime, stock disclosure/activity, archive
resource/path checks, and SQLite transactions rather than new orchestration.
LRN-01A/B/C already qualify bounded source index, metadata and delayed search.
Still absent: reviewed content, full library navigation/filtering/cross-links,
bookmarks/history/notes, safe Learning Packs and complete contextual acceptance.

## D cohort and E implementation

18 `learning:<slug>` topics: foundations, terminology, image-workflow,
model-workflow, metadata, sdxl-tags, plain-language-descriptions,
prompts-vs-captions, datasets, training, model-compatibility, editing, generation,
safety, performance, common-errors, recovery and support-levels. Cover all six
existing instructional kinds and every parent subject. Each article supplies
useful steps/example/decision, explicit supported/source-only boundaries, local
source sections, related topic IDs and observed Help contexts. No new model or
upstream compatibility research or invented numerical settings are required.

G extension, 2026-10-29: cohort revision 2 adds `learning:library`, a nineteenth
article explaining the connected Library's own controls, note authority, pack
review, progress and recovery. F1 and Using This Library reach the same versioned
body; `docs/LEARNING_LIBRARY.md` mirrors it exactly for offline file reading.
The initial 18 article identities/revisions remain unchanged.

G1 source extension, 2026-10-29: cohort revision 3 adds five exact inline-context
articles (related Tags, image-data editing, library moves, AI Description settings
and AI Tag models), for 24 total. [Its frozen contract](LEARNING_CONTEXT_EXTENSION.md)
owns source joins and component evidence; original 19 records stay unchanged.

G7 source extension, 2026-10-29: cohort revision 4 adds one Problems recovery
article and explicit Help/F1 entry, for 25 articles/18 contexts. The
[Problems contract](LEARNING_PROBLEMS_CONTEXT.md) preserves all 24 prior records
and distinguishes reading from image/edit/history/generation/move authority.


G9 source extension, 2026-10-29: cohort revision 5 adds exact Fast Storage
settings/terms guidance, for 26 articles/19 contexts. The
[storage boundary](LEARNING_STORAGE_CONTEXT.md) preserves all prior25 records,
ordinary/advanced drafts and the separation between policy Save and execution.

G10 source extension,2026-10-29: cohort revision6 adds one Components decision
guide for setup tasks and distinct model/AI/Learning pack authorities. Its
[context contract](LEARNING_COMPONENTS_CONTEXT.md) preserves all prior26 records,
for27 articles/20 contexts, with no actual service/acquisition/transfer claim.

G13 source extension,2026-10-29: cohort revision7 adds one Prompt Presets and
Wildcards walkthrough, for28 articles/21 contexts, preserving all prior27 records.
The [preset boundary](LEARNING_PRESET_CONTEXT.md) connects exact reading to reviewed
draft completion while retaining collection, job, model and parent-close authority.

G14 source extension,2026-10-29: revision8 adds exact preferred-description
attribution/Apply/history guidance, for29 articles/22 contexts. Prior28 records
remain unchanged. [Its boundary](LEARNING_PREFERRED_CONTEXT.md) records G14A
resolving pending elapsed/activity feedback, with native/package limits intact.

G17 source extension,2026-10-29: revision9 adds exact global description-ignore
restoration guidance, for30 articles/23 contexts, preserving prior29 records.
[Its boundary](LEARNING_DESCRIPTION_IGNORES_CONTEXT.md) retains incoming-policy
versus image-fact authority, hidden checks, explicit retry and reading ownership.
G16 remains held on untracked source ownership; native/package limits stay open.

Envelope: `schema_version=1`, `cohort_id`, `revision`, `as_of`, `license`,
`topics`. Topic fields reuse exact LearningTopic fields (ISO as-of date;
applicability arrays of exact tool/version pairs), plus `links`, `contexts`,
`review_state`: reviewed-source, review-needed, deprecated or unsupported.
Version-sensitive statements use the dated CollectiGen source snapshot, not
claimed installed/package/runtime support. Legacy Help cannot inherit these
new articles' authorship or review.

New prose is independently authored by Codex; reviewer initially Pending
editorial review and review_state review-needed. An actual separate primary
editorial pass must check usefulness, source claims, conflicts, coverage and
cross-links before updating reviewer/state. Record AI authorship and heuristic
review honestly. Per LICENSES.md, original instructional prose uses
CC-BY-SA-4.0; application code remains AGPL-3.0-or-later. Source-specific rights
and model licenses do not transfer. Unknown metadata stays unknown.

## F service and pack contract

One canonical library service loads versioned cohorts, validates bounded
immutable topics through the existing index, and keeps raw accepted envelopes
for forward-compatible export. Trusted shipped topics cannot be overwritten
by imports. Imported review claims remain declared/unverified, never trusted
merely because a checksum matches. Multiple topic revisions/conflicting
applicability and older dates remain visibly qualified without merging prose.

Learning Pack ZIP: only manifest.json and topics.json. Strict schema/version,
UTF-8 JSON with duplicate-key and depth refusal, exact topics payload SHA-256,
bounded member/count/uncompressed sizes, safe portable regular member names,
no traversal, aliases, links, encryption or extraction. Reuse stock container
checks. Integrity is not publisher authenticity. Read-only preview precedes
explicit import; stale library state rejects confirmation. Same cohort/revision
with different bytes refuses; exact duplicate is a no-op. Update keeps earlier
revisions and supports scoped rollback without undoing later notes/bookmarks.
File export/import is the offline transfer path; network acquisition must use
existing acquisition tools and independently reviewed provenance, never execute
downloaded content or require a cloud service.

User-state SQLite transactions own bookmarks, bounded reading history and user
notes separately from topic content. Pack import/export never replaces or
exports private notes. User-state reads/writes run only at explicit configured
paths; tests use synthetic temporary roots. Recovery changes only the selected
cohort activation, preserving notes, bookmarks and history. Indexes remain
disposable and reconstructible from immutable accepted content.

## G connected workspace and contextual authority

One Learning Library reachable from existing shared Help. Reuse search and
reader components; bounded subject/kind filters, context landing, cross-links,
back/history/bookmarks, full provenance and explicit stale/unsupported/imported
states. Contextual entry must identify the relevant topic from real observed
Help IDs, retain the originating guide/workspace and offer correction if no
exact mapping exists. Do not claim every warning/advanced control is mapped
without an audited inventory and visible route evidence.

Default reading is read-only; notes/save/bookmark and optional file import/export
have distinct consequences and clear next actions. Preserve drafts on failed
state writes or cancelled import. Review payload/provenance/consequences before
changing installed content. No source image, Image/System Knowledge, automation
or runtime authority is granted by reading guidance or applying a pack.

## H parent completion matrix

H must prove every LRN-01 criterion: all named content subjects/kinds; versioned
attribution/applicability and conflict/stale display; offline startup/search/
navigation; cross-links/filtering; persistent bookmarks/history/notes; exact
contextual F1/Help coverage; no-network behavior; accessible keyboard reading;
40,000-topic core and bounded UI behavior; damaged-index rebuild; hostile,
tampered, duplicate, stale and interrupted pack imports; export/readback and
scoped recovery preserving notes/trusted content; source/actual visible/package
and required review gates. Deterministic/component evidence is not packaged or
human acceptance. Optional semantic answers are not implemented or required.

C3A stays blocked; retained fixtures, Local Only, shared caches and normal
Root/Reader/probe boundaries remain untouched. Complete independent source,
content, storage and shared-dialog checks first. Full root/package criteria
stay unqualified until their actual admission/export boundaries are ready.

Product fit: users can find and preserve offline instructional guidance and
understand its evidence, while content, notes and image/runtime authority stay
separate and pack updates remain scoped and recoverable.

G18A source extension: exact named-library definition Help/F1 explains identity,
type/share-safety and separate Setup persistence. Reading guards precede candidate
publication, retaining drafts/identity/unknown fields. Revision10 has31 articles/
24 contexts; prior30 unchanged. See [profile contract](LEARNING_LIBRARY_PROFILE_CONTEXT.md).
Native Setup/settings/provider/transfer and fullLRN/package acceptance stay open.

G19A source extension: exact first-library/app-wide filter Help/F1 separates All
and explicit subset,known counts and folder handoff. Reading guards precede both
result channels; no Root/settings save or folder picker is qualified. Revision11
has32 articles/25 contexts,prior31 unchanged. See [scope contract](LEARNING_LIBRARY_SCOPE_CONTEXT.md).
FullLRN/context/native/font/novice/export/package gates remain incomplete.

G19B1 source extension:local destination Help/F1 reuses the existing library-move
section/topic/context. Destination/naming result waits for notes/search. Existing
32 records/revision11,25 context IDs and dynamic preview Help are unchanged.
See [destination contract](LEARNING_LIBRARY_DESTINATION_CONTEXT.md). Actual
Dataset planning,preview/privacy/transfer and full native/package gates stay open.

G20A source extension:exact installed-AI result-review Help/F1,33 articles/
revision12/26 contexts with prior32 retained. Normal cleanup preflights notes and
physical search before clearing;explicit privacy discard remains unconditional.
Clipboard is intercepted and results fabricated. Privacy capture follows image
protection settings,not an all-images-hidden promise. See
[review contract](LEARNING_AI_EVALUATION_CONTEXT.md);actual models/resources/
native clipboard,full context/novice/package acceptance remain unqualified.


G21B source extension:exact caption-comparison Help/F1 and one topic,34 articles/
revision13/27 contexts,with prior33 preserved. Both memory-mode and token-limit
reading retain sample/order/reveal and honor notes/search before G21A cleanup.
No rating,Copy,preference-save or actual captioner capability added. See
[caption contract](LEARNING_CAPTION_COMPARISON_CONTEXT.md);full contextual/native/
novice/export/package acceptance stays incomplete.

## G23A source result - 2026-10-29

Exact manual-only Help/F1 and one source-qualified authoring topic are connected
through Library/Find/Return with draft/review preserved.35 articles/revision14/
28 contexts;prior34 records unchanged. Notes/search preflight refuses before
operation mutation or writes. Local save reuses the canonical writer and IO task
with scoped activity/elapsed;known publication stays visible if reading delays
completion,and Finish Saved Setup never republishes. Uncertain acknowledgement
retains canonical same-operation deliberate retry. No shared/core/sibling changes.

412 affected checks pass;23 focused checks overlap.22 final dark/light captures
inspected;zero new in-scope visual findings. Initial two test-driver lifetime
failures retained and corrected without product changes. Exact source recovery
passes;this does not establish deployable rollback. See
[review](patches/LRN-01G23A-review.md),
[source receipt](patches/LRN-01G23A-source-review.json) and
[execution receipt](patches/LRN-01G23A-execution.json).

G23A accepts the frozen synthetic manual flow only. Actual native entry,real
resource picker,Image/Character/Swarm hosts,full LRN/G/H,fonts/accessibility/novice,
private completeness/export/package/version/What's New/deploy/push/CI remain open.
No native Root/Reader,probe,model,private/live data or retained fixture use. C3A
and G16 stay held. Next:G23B Plan-only image-source reading/callback boundary;
B/C/D remain separate planning children.

## G23B1 source result - 2026-10-29

Exact image Help/F1 and one source-qualified topic connect chosen saved text,
uncertain proposals and recorded settings to Library/Find/Return without losing
review.36 articles/revision15/29 contexts;prior35 records unchanged. Reading
preflight precedes Save mutation and custom cancel effects. The existing owning
GenerationDialog callback publishes canonically;known saved path/Finish remains
separate from closing. Scoped local IO activity/elapsed and terminal delivery
during parent shutdown are covered,with task/generation/closed checks retained.

465 final affected passes;31 focused overlap.26 final dark/light captures reviewed.
An observed clipped no-image label was corrected in the owned dialog;failed
captures/driver attempts and pre-correction checks retained. Source-text recovery
passes;not deployable rollback. See [review](patches/LRN-01G23B1-review.md),
[source receipt](patches/LRN-01G23B1-source-review.json) and
[execution receipt](patches/LRN-01G23B1-execution.json).

Accept the frozen synthetic connected image setup reading/temp-save boundary
only. Actual image/native entry,AI/model/resource/hardware execution,fullLRN/G/H,
context/font/accessibility/novice,private completeness/source export/package/
version/What's New/deploy/push/CI remain incomplete. C3A/retained fixtures/G16
untouched. Next:G23C Plan-only Character/Outfit evidence/reading boundary.

## G23C1 source result - 2026-10-29

Explicit Character/Outfit Help/F1 reuses canonical manual reading/save helpers
with a distinct role context;manual default/other-subclass exclusion remains.
37 articles/revision16/30 contexts;prior36 objects preserved. Reading preflight
precedes custom search/session effects. Confirmed save locks name/all authored
tabs and Finish completes without republishing. Source/copy/refresh/review and
failure methods,core writer and source services remain unchanged.

208 final affected passes;50 focused overlap.36 final dark/light captures covered
by direct inspection or exact prior-inspection hash reuse. Generated temporary
Knowledge/source checks prove owner/source freshness,retained corrections,unused
scan separation,canonical save/readback/retry and physical local IO. Driver
failures retained and corrected;no remaining in-scope visual confusion. See
[review](patches/LRN-01G23C1-review.md),
[source receipt](patches/LRN-01G23C1-source-review.json) and
[execution receipt](patches/LRN-01G23C1-execution.json).

Source recovery is exact,not deployable rollback. Actual libraries/Knowledge/
images/models,native Root/Reader and retained fixtures unaccessed. FullLRN/G/H,
context/font/accessibility/novice,private completeness/source closure/export/
package/version/What's New/deploy/push/CI remain incomplete. C3A/G16 held.
Next:G23D Plan-only Swarm guidance reuse and reading/import boundary.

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

## G24A rule-authoring source result — 2026-10-29

Exact Automatic Rule Help/F1 → Library/Find/Return retains rule type,matching
entries,result/templates and independent missing-Tag state. One reviewed-source
article gives38/revision17/31 contexts;all prior37 records unchanged. Reading
preflight precedes validation/callback effects. Callback False keeps correction;
confirmed publication locks authored controls and Finish/Close returns Accepted
without a second callback or result delivery. Proposal-only behavior remains.
Canonical synchronous parent callbacks,validation,missing-Tag and sibling
classes are AST-identical;no writer,worker or native conversion was added.

130 affected checks pass;26 focused overlap. Two overlapping actual-page cases
rerun after adding only a final completion capture;all app inputs and all other
test ASTs match. The lightweight Rules page opens its real Tag picker,adds a
screening rule through its canonical verified callback,and reopens the temporary
saved inventory.26 final dark/light captures reviewed or exact-hash reused,
zero geometry issues. Missing-Tag independent save is component/source evidence;
its native Root route remains unexecuted. Late-note/busy callback interleavings
are defensive component cases. Callback responsiveness under slow storage is
not newly qualified. See [review](patches/LRN-01G24A-review.md),
[source receipt](patches/LRN-01G24A-source-review.json) and
[execution receipt](patches/LRN-01G24A-execution.json).

Exact six-path source forward/inverse recovery is verified,not deployable
rollback. No actual user rules,Knowledge/images,model,Root/Reader or retained
fixtures were accessed. FullLRN/G/H,remaining contexts/statuses/terms,native/font/
accessibility/novice,shared Pack source/private completeness,export/package/
version/What's New/deploy/push/CI stay incomplete. C3A/G16 held. Next:G24B Plan
only for legacy reusable-value instructions and callback/save boundary;reuse
existing guidance before deciding any article. Migration/repair remain separate.

## G24B1 legacy-list source result — 2026-10-29

Legacy-list Help/F1 → Library/Find/Return preserves list name,values and captured
consumer scope. One exact reviewed-source guide gives39 articles/revision18/32
contexts;all prior38 article objects remain unchanged. Reading settles before
parsing/callback/failure bookkeeping. Normal callback return,including None or
False,means success. Busy reentry cannot publish or finish;known-saved fields
lock and Finish/Close returns Accepted once without another callback. Unsaved
direct acceptance uses the same guarded writer path. Failed writes preserve the
exact error and editable draft,with explicit Cancel/reopen/discard guidance.
Canonical page callbacks,verified writer,origin/value/saved-byte guards and
other Automation classes remain unchanged. No automatic rebase or retry scheme.

35 distinct focused cases pass,including real lightweight page entry,collision
correction,verified temporary save/readback and reopen. Default rename,stale/
missing-original and bounded lost-ack readback use canonical temporary stores.
34 final-route passes plus affected reading/recovery reruns retain AST reuse
proof.75 regression cases pass;two pre-existing corpus-wide assertions remain
open under independent G24B2,not silently waived or reported green.28 dark/light
captures reviewed directly or by exact inspected-image hash;zero final geometry
issues. Failed child-window geometry/note-prompt cleanup and unreadable harness
font captures remain retained;only their affected capture routes were corrected.
Source/editorial and visual heuristic evidence is not an independent novice
study. Slow synchronous storage,native fonts/accessibility and packages remain
unqualified. See [review](patches/LRN-01G24B1-review.md) and
[source receipt](patches/LRN-01G24B1-source-review.json).

Six-path source forward/inverse recovery is verified,not deployable rollback.
No actual user rules,Knowledge/images,models,Root/Reader or retained fixtures
were accessed. FullLRN/G/H,remaining contexts and Automation migration/repair,
shared Pack source/private completeness,export/package/version/deployment/push/
CI remain incomplete. C3A/G16 held. Next:G24B2's bounded corpus-check correction.

## G24B2 corpus-check maintenance — 2026-10-29

[Frozen test contract](patches/LRN-01G24B2-plan.md) and
[result](patches/LRN-01G24B2-result.json) resolve the two baseline failures
reported by B1. Existing guides retain their exact prose,source metadata and
reviewed authority. The test recognizes only the two reviewed alternative
source-boundary headings,requires the exact snapshot date and one explicit
native/package unqualification sentence within that boundary,and checks the
reviewed topic-specific authority statement. Foundation topics keep their
original authority statement. These are finite editorial regression checks,
not automated semantic proof of arbitrary claims. Missing/moved limits,false
qualification and lost authority fail negative tests.

Qualified source definitions resolve by direct standard AST ownership,including
async/nested methods. Missing or wrong-owner methods,imports,comments,strings
and call expressions do not satisfy a source citation. Existing path confinement,
Markdown anchors,Help-map checks and authorship/license/review-state rules stay.
76 scoped corpus/catalog/library checks pass,including32 new negative/ownership
cases. All39 articles/revision18/32 contexts and all six B1 source/test pins are
unchanged. B1's historical receipt retains its original static-test dependency
pin;B2 changes that test contract only,not the captured application/reader code.
This result joins the qualified corpus checks to B1's fixed source checkpoint
without rewriting its historical evidence. No UI/native/model/data execution
was needed. FullLRN/G/H,native/font/human/package and shared source/private
completeness/export/deploy/push/CI remain incomplete;C3A/G16/fixtures held.
Next:G24C Plan only for the separately owned rule-intent migration reading role.

## G24C1 migration-reading source result — 2026-10-29

Exact rule-intent Help/F1 → Library/Find/Return preserves checked rules,meanings,
selected example and source stores. One reviewed-source topic gives40 articles/
revision19/33 contexts;all prior39 article objects are unchanged. Marked reading
settles before selection validation or result handoff. Every Accepted route
requires a nonempty proposal;the completed checked-meaning snapshot is detached
and delivered once. The dialog neither applies nor restores rules. Existing parent
methods,service,journal,writers and sibling classes are unchanged by this patch.

20 final UI cases and81 scoped corpus/catalog/library/pure migration cases pass.
The actual lightweight page accepts a checked subset,applies through the canonical
temporary two-store service,reads back the stored meanings,confirms semantic
restore and reopens current candidates. Stale and later-store failure leave current
data intact,show the owning footer error and reopen fresh review rather than the
closed draft. Immediate later-store rollback checks captured bytes;normal restore
checks JSON records,not byte-exact Undo. No admission/first-write qualification.

30 final dark/light supported1080p captures are directly inspected with zero
geometry findings. A found layout issue was fixed inside the owned dialog:the
example now gets more space so the chosen meaning's explanation stays visible.
Failed assertions against native information/page-header fields were corrected to
observe the actual FooterMessageBox/footer boundary;failed logs remain. Delayed
guide search shows scope,elapsed and indeterminate activity and waits for physical
return before explicit retry. Source/editorial and visual heuristic review is not
an independent novice study. See [review](patches/LRN-01G24C1-review.md),
[migration receipt](patches/LRN-01G24C1-source-review.json) and
[Help receipt](patches/LRN-01G24C1-help-source-review.json).

Exact six-path source forward/inverse recovery is verified;not deployable rollback.
No actual user rules,Knowledge/images,Root/Reader,models,retained fixtures or dirty
writer edits. Global journeys/fullLRN/G/H,native/fonts/accessibility/novice,slow
synchronous storage,shared source/private completeness,export/package/deploy/push/
CI remain incomplete. C3A/G16 held. Next:G24D Plan only for projection-repair reading.


G24D1 source extension:revision20 adds exact related-rule repair guidance,for41
articles/34 contexts,with all40 previous objects preserved. Shared readers guard
one non-writing checked-ID proposal;the original parent owns verified saves.
[H1's current-source acceptance matrix](LEARNING_CURRENT_ACCEPTANCE_AUDIT.md)
keeps full LRN/G/H and G16 ownership/native/package/human criteria incomplete.


G25A source extension:revision21 adds exact reviewed-local-feedback guidance,
for42 articles/35 contexts;all41 previous article objects remain identical.
Report/privacy reading preserves one known canonical Save,including optional
ZIP/tracking failure,and refuses stale Copy after current validation failure.
See [source result](LEARNING_FEEDBACK_CONTEXT.md) and pinned G25A receipt.
Archive and full H/native/package/human/source-export acceptance stay incomplete.


### G25B1 source delta — 2026-10-30

Archive exact reading,visible deferred work,selected-scope review and canonical
ZIP/readback/reopen now preserve one known outcome through tracking failure.
153 affected passes/2 host alias skips;16 Windows Qt source cases/30 reviewed
dark/light captures.43 articles/revision22/36 contexts;all42 previous objects
identical. See [result](LEARNING_FEEDBACK_CONTEXT.md#g25b1-archive-source-result--2026-10-30)
and [pinned partial source review](patches/LRN-01G25B1-source-review.json).
BUG-325 indicator contrast remains with UI-06/reference-only dirty theme;Archive
has explicit Included/Excluded scope. Full LRN/G/H/native/package/human/source-
export gates remain open;no C3A/G16/retained-fixture or Root/Reader activity.


### G26A source delta — 2026-10-30

Component-manager reading and single action handoff are source-qualified through
fabricated services:179 affected passes/2 host alias skips;10 Windows source
cases/26 inspected captures.44 topics/revision23/37 contexts;all43 prior objects
unchanged. BUG-326 duplicate Repair overlap is fixed;BUG-325 stays with its owner.
See [result](LEARNING_COMPONENT_MANAGEMENT_PLAN.md#g26a-component-management-source-result--2026-10-30)
and [partial source review](patches/LRN-01G26A-source-review.json).193 roles now
partition9 infrastructure,27 source joins,one legacy,one G16 hold and155 initial
reviews. Full LRN/G/H/native/package/human/export remain open;no real check,
install/remove,service constructor,retained fixture,C3A or Root/Reader activity.


### G27A source delta — 2026-10-30

Category Base discovery has exact reading and guarded once-only stable-ID
handoff;the existing editor remains the writer.45 topics/revision24/38 contexts,
all44 prior article objects unchanged. Final72 changed-scope passes,earlier162
regression passes(overlapping),10 Windows cases/36 inspected captures;empty
report recovery wording corrected. [Result](LEARNING_CATEGORY_BASE_DISCOVERY_PLAN.md#g27a-category-base-discovery-source-result--2026-10-30)
and [partial review](patches/LRN-01G27A-source-review.json).193 roles:9 infrastructure,
28 joins,one legacy,one G16 hold,zero reviewed-open discovery and154 initial
reviews. Actual editor/native/package/human/export remain open;C3A/fixtures held.


### G29A source delta — 2026-10-30

Character Tag links now have exact guidance and reading guards before reviewed
effects;global-ready batch and two independent saves are explicit.46 topics/
revision25/39 contexts,all45 old topic objects unchanged.200 affected passes;
final37 bridge cases after local footer refresh correction overlap that run.
18 Windows source cases/42 inspected captures;actual native/package/human/export
remains incomplete. [Result](LEARNING_CHARACTER_TAG_LINKS_PLAN.md#g29a-character-tag-link-source-result--2026-10-30)
and [partial review](patches/LRN-01G29A-source-review.json).193 roles:9 infrastructure,
29 joins,2 legacy,one G16 hold,zero reviewed-open bridge,152 initial reviews.
C3A and retained fixtures stay held;no probes or Root/Reader trials.


### G30A source delta — 2026-10-30

Command discovery has exact guidance and guarded accepted closure before one
existing deferred invoke,retaining action/reveal and fresh availability gates.
47 topics/revision26/40 contexts;all46 old topic objects unchanged.240 affected
passes include23 new palette cases;12 Windows cases/30 inspected captures.
[Result](LEARNING_COMMAND_SEARCH_PLAN.md#g30a-command-discovery-source-result--2026-10-30)
and [partial review](patches/LRN-01G30A-source-review.json).193 roles:9 infrastructure,
30 joins,2 legacy,one G16 hold,zero reviewed-open palette,151 initial reviews.
Native/package/human/export and full LRN/G/H remain open;C3A/fixtures untouched.

### H6 current review-guide editorial boundary - 2026-10-30

The four exact current bodies and source/editorial metadata in
[the reviewed manifest](LEARNING_REVIEW_GUIDES_EDITORIAL.json) supersede their
historical Plan body copies only. Source/editorial review is shown by the stock
Library/reader notice and Source and Review metadata plus a short source-only
footer. Keep author,reviewer,license,date,applicability and installed-compatibility
limits explicit;do not require internal test/native qualification prose throughout
the instructional body. Exact body/provenance/source pins and negative drift checks
guard these four IDs;other70legacy body checks remain. No independent novice,
installed/native/package,source authority or recovery qualification is transferred.
Historical Plans/receipts stay immutable. [Outcome](LEARNING_REVIEW_GUIDES_EDITORIAL.md).

Recorded editorial source hashes identify the reviewed historical inputs;tests
validate their shape. Freshness is checked by an affected evidence review,not by
forcing unrelated future source edits to match historical bytes in content tests.

### H8 finite source-boundary review - 2026-10-30

[Ten existing forms](LEARNING_BOUNDARY_VARIANTS.json) have reviewed headings,
dated qualification paragraphs and authority statements. H8A's test-only finite
branch preserves their full paragraph in the exact section, source date,
native/package limits and metadata. Seven negative mutations per form must fail.
No arbitrary-claim semantic acceptance or current-source hash coupling is added.
All other legacy/H6 rules remain. Twelve genuine explicit-boundary gaps stay
under H8B; the global cohort check is still incomplete until those repairs pass.
See [classification and evidence](LEARNING_BOUNDARY_VARIANTS.md). Article review
state, native/package/novice qualification and source authority do not change.

### H8B explicit boundary repair - 2026-10-30

The twelve frozen gaps now have dated source-only limits and their exact
reading-authority statements without changing existing task text or metadata.
The legacy finite boundary helper and negative controls apply without a waiver;
the global cohort boundary check passes. [Evidence](LEARNING_BOUNDARY_REPAIRS.md).
H8A records remain the historical ten-form review, not an assertion that its
previous twelve-gap inventory is still current. Article revisions and cohort56
identify the repairs; 62 other articles and all identities/context links stay.
This source-content outcome does not complete original-entry, editorial/novice,
font/layout, native/package/private or actual operation/data recovery acceptance.

### Model Usage reading authority - 2026-10-30

The model-usage source entry uses shared Help and LearningOwnerDialog. Settle
reading before a new reviewed preference,manual refresh/measurement,handoff or
completion flag;refusal never replays. Accepted outcome retention and its
follow-up reload remain separate. Independent notes never save model policies,
tracking or history. [Scoped source evidence](LEARNING_MODEL_USAGE_GUIDANCE.md)
does not qualify actual preferences,Models parent,native/package/private recovery
or full novice/editorial/layout acceptance. Existing74article objects preserved.

### Companion-resource reading authority - 2026-10-31

Required Model Resources settles stock reading before manual refresh,resource
selector/recheck/acquisition/preparation intent,publishing Import/recommendation
choices and completion flags/continuations. Already accepted selector/provider
callbacks retain their existing refresh path;ordinary drafts and Cancel Safely
stay independent. Late eligibility held by reading needs explicit retry,without
automatic handoff. [G64A evidence](LEARNING_COMPANION_RESOURCES.md) is synthetic
ordering/reading evidence,not file verification,issued preparation capability,
actual parents/controllers,native/package/private or data recovery qualification.

### Topic reader initial geometry - 2026-10-31

LearningTopicReader uses stock available screen geometry for an initial size up
to1000x840,with frame margins and no forced minimum. Extra provenance/related
controls retain space without squeezing representative article bodies below the
frozen1080p criterion. Caller resize,content,notes,Find and authority are unchanged.
[H9A evidence](LEARNING_READER_VIEWPORT.md) is synthetic source-widget evidence,
not all-content reflow,font/novice,actual entry/native/package or data recovery.

### Model-import choice authority - 2026-10-31

Saved import review and advanced Browse settle reading before their result
fields;exact split checks remain a draft until guarded completion. Rows,checks
and paging are independent. Refused actions need deliberate retry,never replay.
The unchanged main import review owns receipt validation,approval and execution.
[G65A evidence](LEARNING_MODEL_IMPORT_CHOICES.md) is supplied-metadata component
reading only,not an actual parent/receipt/model/native/package/novice qualification.

### Qualification/reference test boundaries - 2026-10-31

Exact reviewed variants may place their dated source scope in the heading or
paragraph;the declared location and complete native/package/authority boundary
must remain intact and metadata-identical. Source references resolve every
explicit grouped owner;direct module/class constant declarations are source
ownership evidence only,never runtime value or execution qualification.
[H10A](LEARNING_METADATA_CONTRACT.md) preserves guide bodies and prior forms;
the current affected module has206unique passes with initial failures retained.
Full LRN editorial/novice/native/package and recovery acceptance remain separate.

### Main import intent and acknowledged-result authority - 2026-10-31

New source/child/review/apply/remaining/saved and late execution/handoff intent
settles reading first. Acknowledged approvals/results remain delivered;reading
holds only the next execution,requiring explicit Resume. Stale saved-file proof
must not touch current notes/status. Cancel Safely stays independent;direct done
and parent Close use owned task/child drain and once-only continuation. Draft
selection clear does not publish an obsolete row index. [G65B1 evidence](LEARNING_MODEL_IMPORT_REVIEW.md) is metadata/memory/source-component only;
actual model/receipt/import/native/recovery and novice/layout acceptance stay open.

### Expanded contextual-review geometry - 2026-10-31

The main import choice and step tables retain at least3ordinary rows in tested
supported1080pdisclosure states;expert options/details must not hide the footer.
Position correction uses the complete Qt Windowframe when Widget geometry lags,
with receiver-owned deferred callbacks that respect closed owners. No guide,
reading,approval,operation or saved geometry authority changes. [H11A evidence](LEARNING_IMPORT_VIEWPORT.md) is source geometry only;actual entry,fonts/novice,
native/package/private and data recovery acceptance remain separate.

### Models operation and choice separation - 2026-10-31

A completed registry operation is distinct from accepting a model/import/
training/companion choice. Close/Cancel stays Rejected while named data-only
registration acknowledgement may be retained. Shared worker completion callbacks
that reload/open/publish are not safe generic shutdown acknowledgements. Existing
Models Help and base layout coupling remain intact. [G66 Plan](LEARNING_MODEL_SELECTION_BOUNDARIES.md) freezes the next custody child; no new
runtime qualification or source coverage count is claimed by static planning.

G66A1 implements this separation for two Models registration streams only.
Successful task returns are retained before terminal cancellation and acknowledged
once using captured identities; rejected Close publishes no choice. Projection
failures preserve the raw outcome/error and hold UI followup. This is source
component evidence, not actual registry or native qualification; G66A2 reading
and pre-intent Close/result guards remain pending.

Models Close must settle reading before cancellation, closing flags, model-note
prompts or child teardown. Rejected done uses cooperative drain; a busy/closing
owner cannot accept or start new work. A2A source checks establish that ordering
only. A2B must separately guard result fields and stale asynchronous returns
through all acceptance guards; operation acknowledgement remains independent.

G66A2B keeps base/selector/import/training/companion/generation return candidates
private until final accepted delivery after reading, task, note and child guards.
There must be no subsequent veto-capable guard after field publication. Child
retirement asks for an explicit action again, never automatic stale acceptance;
discard permission is per attempt. Source/context/registry/catalog validation and
retained retries preserve operation facts without re-registering. Reopened retained
generation reviews clear public returns while preserving private review. Source
component checks do not qualify broader workspace operations or native execution.

Selector write effects and Accepted choice are separate. Preferences, managed
identity registration and verified-selection history retain task-owned returned
data before terminal cancellation. Only the exact submitted preference draft can
retire; raw projection failures remain explicit and never replay a mutation.
Unavailable control data is not a completed write. Reading/Close/result-field
and guide qualification belongs to G66B2; B1 component proof is not native use.

### G66B2 — Selector reading contract

Canonical selector guide/Help and reading/return guards are source-implemented.
80 topics, revision 62 and 73 contexts; original topic/context values preserved.
[Detailed evidence and limits](LEARNING_MODEL_SELECTION_BOUNDARIES.md#g66b2-selector-reading-and-return).
107 retained focused passes; eight Windows cases/30 reviewed source captures.
Real entry, slow feedback, uncertain admission G66B2S, actual saved/model/native/
package/novice and recovery gates remain open. Full LRN is not complete.

## G67A selected-file review boundary

One exact model-file-review context uses stock Help/Library/F1 and owner/page
reading guards.81topics/revision63/74contexts;all80prior topic objects and73prior
bindings exact.46child cases plus206metadata cases pass;8Windows source routes
and40reviewed captures. [Evidence and limits](LEARNING_MODEL_FILE_REVIEW.md).
Actual parent/saved operation,native/package/novice and recovery remain incomplete;
no coverage promotion or retained-fixture/Root/Reader/probe authority.

## Root milestone integration — G102A3/G103 candidate

The whole-milestone execution record is
[LEARNING_MILESTONE_EXECUTION_PLAN.json](LEARNING_MILESTONE_EXECUTION_PLAN.json).
It preserves the root criteria and original holds; child source authoring is not
root completion. G102A3's 117-topic/110-binding identity remains a retained
historical transition. The unpublished G103 cohort101 candidate has158topics,
165exact context bindings and41additive goal guides; all117prior topic objects
are covered by the authored historical-preservation contract. Counts and hashes
identify a candidate, not validation or editorial/novice acceptance.

| Frozen group | Class roles | Context joins | New goal articles |
| --- | ---: | ---: | ---: |
| A relationship migration/role | 2 | 2 | 2 |
| B AI/preparation/Add recovery | 3 | 3 | 3 |
| C reusable vocabulary/Knowledge | 16 | 17 | 15 |
| D setup/update | 2 | 2 | 2 |
| E resolution/upscalers | 2 | 2 | 2 |
| F Swarm transfer/recovery | 6 | 6 | 6 |
| G Training | 17 | 17 | 7 |
| H video | 6 | 6 | 4 |
| Total | 54 | 55 | 41 |

Guide grouping follows the user's decision and effect authority. Direct final
training-result registration has its own exact guide: its actual caller passes
the verified run output directly, without a checkpoint export. The prior
checkpoint-export article and its distinct workflow stay unchanged.

Stock Help/F1 and Library/notes custody remain canonical. The lightweight
fresh-action preflight checks the original source and side-effect-free native
choices before new intent; nested pickers/consent retain the original context.
It does not validate a draft, read a source file, execute a transaction or make a
held request stale. Refusal queues no replay. Pending known verification returns
retain the original result rather than running it again. Existing Stop/Cancel,
worker/decoder/process ownership and saved-result recovery stay with their
original services; these source changes do not qualify their actual operation.

The single final validation phase has recorded1022passing latest applicable
source/component cases and all planned retained source visual reviews. Exact
JUnit origins and input identities are retained; overlapping run totals are not
summed. Final review corrected bounded guide wording, with only affected checks
rerun. Identical article bodies reuse unchanged full-extent evidence; each owner
retains its own route/choice/return boundary. The
[final reconciliation](LEARNING_MILESTONE_FINAL_RECONCILIATION.md) covers all
twelve frozen criteria and retains every current unchecked owner's requirements.

Normal entry, actual writes/reads/processes, source composition/export/privacy,
native retirement, package, accessibility and independent novice criteria remain
incomplete. No primary-author review is independent acceptance. G104-G107 and
BUG-325 retain their independent canonical scope; they were not silently added
to the frozen implementation. C3A and its retained fixtures/probe/Root/Reader
boundary remain unchanged.

Product fit: exact guidance helps users finish collection, Knowledge, setup,
training and video decisions through the existing workflows while preserving
independent notes, user consent, complete Knowledge and original recovery.

## F14 Tag Details guide synchronization

The existing learning:tag-details topic revision3 and bundled cohort104 retain
the same topic/context and total topic count. Its body exactly matches
qt_app.help_content.TAG_DETAILS_HELP, including the qualified independent
appearance/policy save and known/uncertain outcome guidance. Other topics are
unchanged. [Source evaluation](LEARNING_TAG_GUIDANCE.md) retains four first-run
checks and16reviewed frames; native/installed and independent comprehension
remain separate. These content revisions do not assign an application release.
