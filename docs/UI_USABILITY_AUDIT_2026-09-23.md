# Cross-section UI usability audit — 2026-09-23

## Visible Tag removal entry and truthful cross-phase feedback — 2026-10-02

Resumed `UI-06` / `DATA-01` from `17364b7c`. The current shared checkout has
substantial unrelated preparation and UI changes; those remain outside this
owned slice. Category Workspace now leads its warning with the affected-image
scope and separates confirmed uses from older records to check. The next action
is **Review Affected Images**, not a premature removal command. Complete paths,
confirmed names and reasons remain in the existing image review. Its Actions
tooltip no longer incorrectly promises that image data cannot change.

The real entry test exposed a second scope error: successful image correction
was followed by generic Category feedback saying image data was not rewritten.
That route now reports saved image corrections separately and explains that
Category Undo/Redo affect reusable Tags only, not image facts. If the subsequent
reusable-Tag save reports an error, feedback retains those saved image
corrections and distinguishes reloaded retained/absent Tags from an unverified
outcome. Save, rollback,
history and cancellation authority are unchanged.

Owned change-to-check map: `qt_app/category_workspace.py`, the existing history
removal mock selector, and new
`tests/test_history_tag_removal_entry_journey_ui.py`; direct consumers are
Category automatic-save feedback and the native image review. The planner
selects 185 coarse shell modules, no unknown paths and smoke visuals. The
bounded gate uses Category, native removal-dialog/history and the new entry
module instead: no shell navigation/shared styling/public save authority was
changed. Theme captures use the same test's optional capture output, with real
visible controls, native saved readback and isolated synthetic history. No user
profile, Local Only data or live images were inspected.

The new route searches a category, clicks its tree row and Tag chip, clicks
Actions and the removal menu item, reviews the warning and affected images,
then cancels or confirms. It verifies unchanged files after cancellation,
native saved facts/history and reusable-Tag removal after success, and saved
image facts plus retained reusable Tags after a pre-write refusal, absent Tags
after a lost post-save acknowledgement, and an unverified outcome after a
reload refusal. Astra found the initial false assertion of rollback after any
save error; the outcome wording and two additional fault cases correct it.
The first attempts failed because the new timer driver was not connected;
that fixture was corrected rather than replacing visible actions with private
handler calls. Earlier 140/141-test passes and capture runs 01/02 predate the
post-save and reload-refusal corrections. Final evidence follows below.
Final gate: **143 tests in 45.81 seconds**. The capture run at
`.tmp/ui-review/20261002-removal-entry-03` passed five routes per theme and
retained **40 views with zero geometry issues**. Representative warning/review
and saved-result layouts were inspected in run 02; final post-save-error and
reload-refusal captures were inspected in both themes in run 03. Identity:
application `0.100.0-alpha.1`, base HEAD `c5fbf805`, source fingerprint
`ee47e1962ac3f3842714a46cf7845e0b11f3259449264530d35a34b06aabe25b`,
test/capture runner
`8b3d5884f28d21f5052a2672b48aeb9dbd57bafa60b8f645f5312bcf14149b2d`.
Documentation and journey structure checks pass. The global navigation-map
validator reports 20 untracked-reference errors in another owner's changed
`library.md`; none are in this slice's Knowledge reference. Those unrelated
files were not allowlisted or staged, and a whole-map pass is not claimed.
This starts at the real Category Workspace surface, not main-window navigation.
Synthetic images deliberately have unavailable pixel previews. These are
workflow/geometry checks, not live-library or subjective acceptance.

Product fit: explicit corrections serve image identification and reusable
training-data vocabulary, not caption shortening. The warning follows the
review-first scope pattern; full details reuse the selected-item viewer.
No new store, automatic removal or broader Undo authority is introduced.
The existing Category footer still has technical expanded status and redundant
empty-gallery wording; those remain under `UI-06` / `HIST-01`, not silently
treated as acceptable or fixed outside this slice.

Astra/high read-only planning confirmed that the remaining connected
continuation needs exact peer-reference accounting, new reviewed remainder
attempts linked to original membership, the original pinned retirement plan,
and separate native publication/adoption. Reserved children must never be
replayed. Restart terminal observation does not adopt authority or clear a
hold. The existing single-zone entry passes neither the large-batch/multi-zone
nor startup/remainder requirements. The broader goal and this journey remain
incomplete; continue with that coordinator rather than declaring the current
small-batch success the end state.

## Remove Everywhere review clarity and saved-history repair — 2026-09-30

`UI-06` / `DATA-01`: the existing review now separates **What changes**, planned
reusable-Tag consequences, affected-image counts and per-image outcomes. The
ordinary summary states the next step instead of joining every count and safety
condition into a paragraph. Long paths, names and failure reasons stay complete
and selectable in the bounded plaintext selected-item viewer. Short relationship
consequences stay inline; the Category caller omits no-impact repetition and
supplies complete canonical IDs without promising a nonexistent Details action.
Partial results say that completed image corrections stay saved and that the
reusable Tag remains available. No new replay or whole-batch undo is enabled.

The current History workspace changed ownership of its controls. The first
visual attempt exposed `BUG-307`: Review Image Changes accessed obsolete
`dialog.units` and raised AttributeError. The handoff now selects Tags in the
active Image Knowledge panel while preserving exact images, fixed operation and
callbacks. The old mock shape and visual runner are updated. A new visible-
control dialog test clicks Remove, cancels after one actual native save, verifies
saved versus unchanged image facts and the retained reusable Tag, then clicks
Review Image Changes, compares exact Tag data and closes the real workspace.
Its first two failures were fixture mistakes (canonical name versus a valid
alias, then a misplaced QPoint import); neither weakened native identity checks.

Owned map: the removal dialog, its Category caller, the exact KnowledgePage
history handoff, affected history tests and the existing isolated visual runner.
Initial planner selected 291 modules through broad shared UI/history/tooling
mappings; the final scope including both caller paths selected 373, with no
unknown paths and smoke visual scope. Bounded checks instead cover native
removal, dialog cancellation/details, Category effects and History domain
lifetime; the dedicated runner covers the actual changed dialog and handoff.
No shell navigation or public History API changes require a repeated full smoke.
Astra/high read-only review found no additional concrete regression and confirmed
the current active-panel ownership; it did not run tests or inspect captures.

Final affected checks passed **146 tests in 49.55 seconds** across
`test_history_tag_removal`, `test_image_tag_removal`, `test_category_workspace`
and `test_history_workspace`. Earlier 30/33/141 passes and visual runs are
intermediate evidence only. The final isolated visual report at
`.tmp/ui-review/20260930-tag-removal-readability-04/report.json` passed **12
dark/light views with zero geometry issues**; all were inspected for hierarchy,
wrapping, fixed actions and full-detail access. Identity: application
`0.100.0-alpha.1`, base HEAD `428ae907`, source fingerprint
`247f7e5d0e851c9b9957d2a2377ecd6b31ccd2427bfafd20bcc1ac0b2a10ec46`, runner
`abcddd50a1f4dfe2ac9e81a95d55f8bf6a561a96581a2fed9a506792aa9359b1`.
This runner uses prepared/injected stopped outcomes and supplies component
evidence, not the full Tag Encyclopedia journey. The new journey is **partial**.

Product fit: reviewed corrections improve image identification and training-data
vocabulary without touching captions, raw evidence, image files or Automation.
The selected-item pattern follows Knowledge Pack and Training review rather
than introducing extra disclosures for one-line details. No live user data was
read; no release or live-library qualification is claimed. The full entry route,
all-peer completion, fresh remainder decisions, linked retirement finalization,
archive-dependent restart reconciliation and novice/expert acceptance remain
open; these presentation improvements do not substitute for that integration.

### Requested restart pause and resume

The user requested a safe pause for a Codex update/restart on 2026-09-30. The
current checkpoint contains only task-owned source, tests and documentation;
no application data migration, pending native save or running build is retained.
After restarting, inspect Git status and this checkpoint, then resume the
`remove-confirmed-tag-everywhere` journey: integrate explicit all-peer child
outcomes with the separate retirement authority, retain deliberate remainder
review, and exercise the real Tag Encyclopedia entry and saved/recovery result.
Reuse matching retained evidence; do not repeat image saves or clear private
recovery holds merely because a terminal observation qualified. The broader UI
goal is paused at the user's request, not completed. Existing `BUG-295`,
`BUG-294` and `BUG-298` limitations remain open. No manual testing is requested
for the known-incomplete continuation. No new work starts before the user resumes.

## Selected terminal retirement restart observation — 2026-09-30

`UI-06` / `DATA-01`, recovery prerequisite under open `BUG-295`: the private
selected-attempt observer can qualify a matching schema-1 completed save without
replaying it. The native owner's current source recipe supplies exact paths,
order and duplicates; only exact participant paths receive recorded before
hashes, including absence. Equality with the original receipt source pin proves
that recipe and every unwritten source still match. No receipt-supplied source
paths or basename substitutions are accepted.

Detached saved authority is loaded with Character recovery disabled and checked
against the retired identities and full current source closure. Evidence is
rechecked after loading. Malformed attempt IDs fail before path access; changed
references, backups, participants, unwritten sources, optional owners or layouts,
and other pending work stay held. A missing Character directory is refused
rather than created by the otherwise recovery-disabled loader. The helper
releases no reference and changes no participant, receipt or shared authority.
Its return is an observation, not a future adoption/write grant or worker lease.

Owned map: `core/category_retirement.py` shares one source-pin codec with new
`core/category_retirement_resume.py`; synthetic tests cover the original native
publisher, terminal adoption and the new observer. Planner selected four modules,
no unknown/visual paths and a coarse full flag. Direct native retirement tests
were selected because the mapped generic smoke modules do not cover these exact
receipt/source/restart boundaries. No Qt behavior is changed; retained unchanged
shell evidence is not rerun. Astra/high read-only review confirmed the bounded
source proof and prompted early ID validation plus a genuinely rebuilt restart
recipe with optional Character authority rather than just a live worker result.

Initial new-module checks passed 19 cases and failed one fixture referring to
a nonexistent Character recovery method. The fixture now patches the real
recovery entry. An intermediate three-module gate passed **130 tests in 94.67
seconds** before final review corrections. The strengthened restart module then
passed **21 tests in 30.43 seconds** before adding four malformed-ID regressions.
The final three-module gate passed **135 tests in 96.25 seconds** across restart
observation, native publication/classification and completed shared handoff.
Documentation checks passed. The ownership-map check initially rejected the two
new untracked paths; explicit reviewed-path allowlisting resolves that staging
condition without broad discovery. No live user data, physical power-loss
qualification or user-visible recovery acceptance is claimed.

Product fit: keep image-identification corrections and reusable training-data
vocabulary consistent after interruption, reuse native authority/recovery owners,
and preserve all saved image decisions and recovery evidence. Remaining work is
all-peer accounting, deliberate remainder review, linked retirement finalization,
archive-dependent source-layout reconciliation and visible recovery/adoption.
This private support does not complete the novice/expert Remove Everywhere route.

## Private bounded image-removal child execution — 2026-09-30

`UI-06` / `DATA-01` continuation under open `BUG-295`: a selected zone-local
child now has a private native executor. An immutable execution reservation is
published before history admission, then a separate admitted receipt records
each entity, reviewed fingerprint and native before-record/head observation.
The executor copies the reviewed preview so later UI edits cannot change its
targets or members. Native apply retains partial, cancelled and interrupted
outcomes under a fixed attempt; a reserved child cannot automatically execute
again. No whole-batch restoration or legacy journal is used.

Named-child reopening does not choose a latest attempt or bind/recover images.
A lost outcome is reconstructed only from actual native removal saves with the
qualified before/parent chain and stable current payload/head/identity. A
same-child baseline or observed-current boundary is not a removal save.
Originally absent members have no invented committed version; unchanged members
still needing removal remain unfinished for fresh review. Existing outcomes
recheck completed observations. Reservation-only interruption, pending history,
later changes and malformed evidence hold without replay. Receipts stay in the
owning history zone; peer references contain no cross-zone image locators.

Owned map: new `core/tag_removal_execution.py` and its synthetic tests, consuming
unchanged sealed continuation, native image writer and history capture services.
Planner selected 100 modules, no unknown/visual paths and a coarse full flag.
Selected checks cover execution, continuation receipts, native removal, capture
admission and existing image-removal behavior. No Qt change or new user route is
enabled, so the prior shared-shell smoke is not repeated. Astra/high read-only
review identified the mutable-preview write-authority gap and final observation
stability check; both are corrected with fault regressions.

Initial direct checks had 11 passes and two fixture failures: one used a
nonexistent annotation setter, and another attempted a pending transaction with
a semantic whitespace no-op. Fixtures now use the real structured fields and a
meaningful JSON change; existing semantic no-op behavior was not weakened. An
intermediate 102-pass gate predates the two review corrections and is retained
only as intermediate evidence. After the two production corrections, the
five-module affected gate passed **104 tests in 92.09 seconds** across execution,
continuation, native history removal, capture and ordinary image removal.
Three additional existing-head/observed-current/1,001-member regressions were
then added. Their initial run had 18 passes and two fixture failures because
capture context belongs to the ImageRecord constructor, not `save_sidecar`.
Correcting that fixture left production sources unchanged. The final execution
module passed **20 tests in 59.49 seconds**, retaining unchanged neighboring
coverage from the affected gate. This is bounded native/receipt evidence, not
full-suite or visible-route acceptance. Documentation and ownership-map checks
passed; no live user data or physical power-loss durability was inspected.

Product fit: keep explicit image identification corrections recoverable for
training-data preparation, reuse the canonical image/history writers, and
preserve raw evidence, source images and TXT/Metadata. Remaining integration is
all-peer accounting, fresh remainder decisions, exact global retirement linkage,
crash reopening and a real visible review/continue/recovery path. Private child
checks do not complete the requested novice/expert UI workflow.

## Private shared-authority retirement handoff — 2026-09-30

Continuation of `UI-06` / `DATA-01` under open `BUG-295`: private application
handoff now revalidates the exact terminal receipt/reference and complete source
bundle before installing prepared native authority into the existing shared
Tags, Categories and Patterns. Services retain the shared Tags object; the
lookup revision advances monotonically, making retained bound evaluators stale.
Only the exact owning-thread/exclusive operation may release its own reference.
Events follow installation and native exclusion; listener failure reports a
completed save needing view refresh, never disk retry. Characters and unrelated
review/editor drafts are not reloaded. Native unknown fields remain intact.

Astra/high bounded review found two real integration gaps: startup constructs
AppState on a worker, and pre-existing unsaved native edits could otherwise be
mistaken for saved baseline. MainWindow now seals ownership on GUI adoption;
retirement preparation compares the live native authority with the equivalently
configured saved baseline and pins live state across preparation. A further
double-fault review corrected partial installation followed by unreadable
recovery access: finish the prepared graph only after installation has started,
never overwrite a competing pre-installation draft. Completed disk bytes are
not undone by any handoff failure.

Owned map: new private `category_retirement_handoff.py`, Category preparation/
publication, AppState operation ownership, background exclusive-operation proof,
MainWindow startup binding and two direct test modules. Planner selected 260
modules, no unknown paths, smoke visual scope and a coarse full-checkpoint flag.
Selected checks cover native protocol, ordinary Category consumers, admission,
background operations, persistent reload and shared shell commands. This is not
a full suite, live-data qualification or visible Remove Everywhere journey.

The initial eight-module run had 344 passes and one deterministic command-test
failure; isolated shell checks reproduced it (16 passes, one failure). The test
attempted to toggle Ingest summary with no image scope, contrary to the existing
first-use disabled gate. It now verifies that empty gate and supplies a synthetic
image scope before testing command labels/dispatch; production behavior was not
weakened. Final unchanged-source checks passed **347 tests in 192.09 seconds**
across `test_category_retirement_handoff`, `test_category_retirement`,
`test_tag_order_workspace`, `test_category_workspace`,
`test_automation_rule_conversion`, `test_background_jobs`,
`test_persistent_reload_scope` and `test_workspace_commands`.

The default main-page smoke at
`.tmp/ui-review/20260930-retirement-handoff-smoke-01/report.json` passed its
current nine-page inventory in 44.73 seconds with zero geometry issues. All
nine dark-theme supported-1080p captures were inspected. The report retains
application version `0.100.0-alpha.1`, source fingerprint, runner hash and base
Git identity. This is shared-startup/component evidence, not a Remove Everywhere
journey. Relevant existing journeys remain `customize-tag-and-review-rules` and
`tag-details-relationship-tasks`; no material visible route was added here.
Ingest/Dataset first-use states remain concise with one next action; Setup and
Rules keep distinct named task navigation rather than a mixed long scroller.
The Generate entry still has a long introductory sentence chain across the
screen. Retain this readability item under the existing `UI-06` Generate entry
owner for the next affected presentation pass; this private safety change does
not silently broaden into generation layout. No clipping or new shell drift
was observed. Light theme, populated correction/retry states and human
comprehension are not newly qualified by this smoke pass.

Documentation and ownership-map validation passed; no user data, live model
execution or physical power-loss durability was inspected or inferred.

Product fit: preserve reviewed identification and training vocabulary while
preparing the connected correction workflow; reuse native authorities, shell
operation gates and exact recovery evidence. Outstanding work remains bounded
image children, durable parent/terminal reconciliation, crash reopening and a
visible deliberate retry. No new user route or manual acceptance is claimed.

## Retained bound evaluator invalidation — 2026-09-30

`UI-06` / `DATA-01` under `BUG-295`: bound evaluators now capture the exact
Knowledge object, native lookup revision, Knowledge binding and engine binding.
After the pending check, an obsolete retained evaluator refuses and asks for a
fresh acquisition; removing its binding cannot bypass the captured guard.
The active cache includes object/binding identity and the bound native revision,
and rejects a cached instance whose public authority references were replaced.
Fresh acquisition reconstructs its rule/conflict view even with unchanged rule
file bytes. The existing native revision is reused; no persistent epoch store or
new vocabulary authority is added. Unbound evaluators retain their precise
semantic-signature invalidation rather than rebuilding on every unrelated Tag.

The initial four-module gate found one overbroad unbound-cache regression
(108 passes, one failure). Native revision invalidation was narrowed to bound
evaluators without weakening that regression. A subsequent 236-pass run was
superseded because the final cache-instance guard/test changed during execution;
only the final unchanged-source run is acceptance evidence.

Owned map: `automation_rules.py` retained guards, `automation_repository.py`
active acquisition, and eight direct invalidation/cache cases in
`test_automation_rule_conversion.py`. Planner reports 19 modules, no unknown or
visual scopes and a coarse full-checkpoint flag. Final unchanged-source coverage
passed 236 tests in 55.10 seconds across Rule conversion, Automation repository,
matching, conflict projection, Automation behavior and native Category retirement.
This is affected protocol/consumer coverage, not a full-suite or UI journey gate.

Remaining handoff requirement: prepared shared adoption must advance the existing
live native revision monotonically rather than copying a detached counter, and
retain the owning-operation/background-work gate before reference finalization.
This is in-process retained-evaluator protection, not cross-process stale-reader
invalidation or completed retirement recovery. Shared adoption, terminal/orphan
reconciliation, child outcomes and real visible retry remain open. No new Qt
route or manual acceptance is claimed. Product fit preserves reviewed image
identification and training-caption reasoning after vocabulary updates.

## Retained native retirement handoff hold — 2026-09-30

Continuation of `UI-06` / `DATA-01` under `BUG-295`, superseding the
reference-clear boundary recorded at `6919ac64` below. Successful private
publication now leaves its exact fast reference in place after detached saved
read-back and terminal receipt verification. The worker returns its detached
authority/result without admitting ordinary writers or retained evaluators.
Changed references hold without rolling back completed bytes; a missing
reference is reinstated exactly before reporting uncertainty. Repeating the
same publication remains refused. Exact automatic restoration of a failed
pending attempt still clears its own reference after verified before-state.

Owned map: the same three core owners and retirement/admission tests; no Qt
change. Planner still reports 114 modules, no unknown or visual scopes and a
coarse full-checkpoint flag. The direct protocol/admission gate passed 147
tests in 28.18 seconds. Previous neighboring ordinary-save checks remain valid:
their publication code is unchanged. No full-suite, live-data, power-loss or
visible-route qualification is inferred.

Astra's bounded integration review established the next seam: reacquire native
exclusion on the application-owning thread, revalidate the exact terminal
receipt/reference and saved/source bundle, adopt prepared authority into shared
objects, invalidate retained evaluators and retire the obsolete session, then
clear the reference and publish events. Existing sequential
`AppState.refresh_persistent_data` is not an atomic adoption callback. Direct
readers also need the owning-operation/background-work gate; an in-process
generation cannot claim cross-process stale-consumer invalidation. No finalizer
or UI route is enabled yet. Child outcome reconciliation and visible reopen/
retry remain required. Product fit remains preservation of reviewed image
identification and training vocabulary, not caption-driven fact deletion.

## Private typed native retirement publication — 2026-09-30

`UI-06` / `DATA-01`, retirement prerequisite under `BUG-295`: the prepared native
owner now publishes its exact frozen plan through a separate private command,
not the legacy Save wrapper. It rejects changed sources/staged data and new
health issues before work, retains admission through backup, writes, exact
classification, detached authority reload, terminal receipt and reference clear,
and checks unwritten named sources during publication. Three/four-file native
bytes, explicit absence and unknown fields remain native-serializer qualified.

The existing pair-admission pending namespace holds a Category-owned reference
containing only attempt and plan identity. The Category backup receipt remains
the sole transaction authority. Retained bound engines, nested ordinary writers
and a separate Python process refuse the reference without historical scans or
a thread exemption. A missing receipt after reference publication is an orphan
hold. Distinct Category error routing avoids mislabeling it as a rule conversion.

Failure restoration first checks exact pending receipt/reference, every backup
and every participant. It restores only exact own after bytes; divergent/newer
data, damaged backups or failed restoration retain evidence and the hold.
Failure before terminal publication can restore the attempt. Failure after
terminal bytes are published, or during reference clear, never rolls completion
back or replays it. An absent reference after failed clear is reinstated exactly;
a foreign replacement is preserved. Existing attempt IDs are never reused.

Product fit: preserve completed image-identification corrections and reviewed
training vocabulary through honest partial completion, using native Category
ownership and existing exclusion. No second vocabulary authority or whole-image
rollback is introduced.

Owned map: private publisher/native owner, fast pending-reference refusal and
synthetic protocol/fault consumers. Planner reports 114 modules, no unknown or
visual scopes and a coarse full-checkpoint flag. The affected four-module run
had 275 passes and one restoration-fault fixture failure: Categories was absent
initially, so its restoration used deletion rather than the replacement hook.
The fixture now fails a real Tag restoration after a later write error. Corrected
protocol/admission checks plus foreign-plan/reference regressions passed 147
cases in 27.70 seconds. Unchanged Category/Tag Order neighboring passes are
retained; no full-suite or fresh UI acceptance is inferred. Astra reviewed the
bootstrap, all-before-any, terminal uncertainty and reference-clear transitions.

Important remaining boundary: saved authority returned here is detached; the
fast hold clears before any caller adopts it into shared app state. This is
acceptable only while the command stays private/unexposed. Before UI connection,
adopt the qualified snapshot and invalidate stale retained consumers before
releasing the hold, with exact recovery for orphan and terminal-held references.
Then link child commit/outcome reconciliation and deliberate visible reopen/
retry. Ordinary legacy Save remains unchanged; no new UI route, production
conversion or parent acceptance is enabled. Tests use synthetic profiles only;
power-loss durability and arbitrary non-cooperating external writes remain
unqualified.

## Clean detached native retirement plans — 2026-09-30

`UI-06` / `DATA-01`, retirement prerequisite under `BUG-295`: the native Category
owner now prepares only a clean, exact selected Tag retirement on a detached
candidate. It retains the generated archive ID, timestamps and provenance;
the immutable plan pins bounded named source identities/absence and fixed
participant before/after hashes plus actual native-writer bytes. Unrelated
drafts, stale/default-changed authority, foreign participants and invalid or
over-limit target sets refuse without saving. Native UUID and generated IDs
stay opaque. The original workspace remains unchanged.

Product fit: prepare honest reviewed corrections to reusable identification and
training vocabulary without discarding confirmed per-image facts or merging
unrelated edits. Reuse native removal and serializers, not a second Tag writer.
Source paths reuse the existing full reload closure, retaining supplied Character
records/relationships and Foundation/default inputs. The coordinator must keep
its actual Character authority; omitting it would omit reference checks.

Owned map: native preparation, immutable plan/source observation and direct
protocol/native-byte tests. Planner reports 98 modules, no unknown or visual
scopes and a coarse full-checkpoint flag. The five-module source-refactor/native
save/rebase/template gate passed 221 cases in 45.56 seconds. Final target/source
bounds and detached-declaration regressions then passed 73 direct/rebase cases
in 8.08 seconds; the unchanged legacy save/template paths were not rerun for
those input-only bounds. Predicted bytes equal actual native Save bytes for
Patterns, changed relationships, non-ASCII and unknown fields. These are
synthetic component checks, not a visible linked-retirement workflow.

Next connected work: a private native Category-owned typed publisher under
existing exclusion, exact all-before-any rollback checks and terminal read-back.
Astra confirmed that retained evaluators need a fast fail-closed pending
reference, not repeated historical scans or directory-mtime caching. Reuse the
existing pair-admission pending namespace only as a reference to the sole
Category receipt; publish/read back before any participant write and clear only
after verified terminal state and authority reload. Avoid a producer-thread
bypass and nested ordinary Tag save after installing the hold. Missing/damaged
references/receipts and terminal/removal uncertainty remain held. Then connect
child commit/outcome reconciliation and visible deliberate retry/reopen.
No typed publisher or new UI route is enabled; ordinary Category Save still
uses its legacy receipt/rollback. Conversion Save and parent acceptance stay open.

## Typed Category receipt observation and early recovery hold — 2026-09-30

`UI-06` / `DATA-01`, retirement prerequisite under `BUG-295`: a read-only
classifier checks the exact selected attempt, plan digest, authority binding,
fixed Categories/Tags/optional Patterns/relationships, explicit file absence and
verified backups. It distinguishes unchanged, all-written/nonterminal,
complete, restored, partial and diverged bytes. Evidence is bounded and reread;
changed receipts, backups or participants hold without replay or restoration.
Stable Tag IDs are opaque, including native UUID and generated template IDs.

App startup now preflights typed receipts before Pack/default/other recovery
writes. Direct Category recovery preflights all typed attempts before touching
any legacy receipt. Unsupported/damaged typed fields cannot fall into legacy
`pending` processing. Valid terminal declarations are historical at startup,
so later legitimate edits or historical backup loss do not cause perpetual
holds; that skip is not fresh completion verification. Legacy recovery remains
its existing contract. Distinct typed statuses prevent old recovery's blind
`pending` restore, but older binaries may skip a partial typed attempt:
downgrade with unresolved retirement is unsupported.

Product fit: preserve completed image-identification corrections and reusable
training vocabulary while preparing honest retained retry, using the existing
native Category owner and backup directory. This observer does not create a
second writer, infer image facts or authorize global retirement.

Owned map: receipt observer, startup preflight and direct Category recovery,
their synthetic protocol/order/native-byte-parity tests, and affected navigation
and contracts. Planner reports 98 modules, no unknown paths or visual scopes,
and a coarse full-checkpoint flag. The bounded read-only preflight changes no
normal save or UI layout; focused receipt/startup/pair admission and native
Category/Tag Order checks are selected. The final four-module gate passed 245
cases in 45.01 seconds, including actual native Save bytes with Patterns and
early startup admission. An intermediate run had one native-ID failure and
241 passes; after the corrections, 114 protocol/pair checks passed before the
final gate. Navigation validation passed 1,029 unique targets; four-document
structural audit passed. No broader startup/UI or full-suite gate is claimed.
Initial native-byte parity exposed an invalid UUID-only Tag-ID assumption.
Astra also found a damaged-kind/status legacy-routing gap; both are corrected
with direct regressions rather than suppressing the failures.

Next: current-source-pinned retirement plan and native typed producer with
all-before-any rollback preflight, terminal-write uncertainty and current-session
conflicting-write holds. Then link zone-owned child outcomes, commit/outcome
crash reconciliation and visible deliberate retry/reopen. No producer, resolver
or new UI route is enabled. Conversion Save and parent acceptance remain open;
these are synthetic component checks, not a novice/expert UI walkthrough.

## Native Category transaction payload preview — 2026-09-30

`UI-06` / `DATA-01`, linked retirement prerequisite under `BUG-295`: the existing
Category payload preview now has an explicit native mode including Patterns.
`PatternRegistry.user_payload` is the serializer used by both this preview and
the existing native writer; nested unknown fields remain detached and preserved.
Native mode represents relationship-file deletion with `None`, rather than a
payload that the actual writer would not save. The default narrower preview
still rejects sessions with Patterns and keeps its existing template contract.

Product fit: review exact reusable identification/training-vocabulary changes
before linking them to completed image corrections. Reuse the current Category,
Tag, Pattern and relationship owners, not a second retirement store or writer.
Preview does not publish retirement, admit a current source, classify interrupted
completion or enable a new UI command.

Owned map: Pattern storage serializer, Category transaction preview and their
direct Category tests. Planner reports 97 modules, no unknown paths or visual
scopes and a generic full-checkpoint flag. Isolated serialization/explicit preview
mode justifies the selected new preview, native retirement, three-/four-file
rollback, Tag Order, template-apply and core Pattern/Knowledge Pack checks. These
passed 54 distinct cases (seven in 1.37 seconds and 47 in 5.78 seconds). An initial
test called a nonexistent RelationshipStore.save; it now uses the existing
synthetic relationship fixture. A combined `-k` command also filtered neighboring
checks out; those checks were then explicitly run without the filter. No broader
or fresh UI acceptance is inferred.

Next: pin the full current source and fixed participant before/after identities
from this native preview, extend the existing Category receipt and add a typed
read-only classifier. Qualify interrupted all-writes-finished, partial/restored,
missing/malformed backup and newer-state cases, including startup recognition,
before linking worker-owned retirement to visible reopen/retry. Conversion Save,
the current single-capture removal route and parent UI acceptance remain open.
No live/private data inspected, no schema migration or recovery behavior changed.

## Remove Everywhere durable child outcomes — 2026-09-30

`UI-06` / `DATA-01`: the zone-owned continuation store now retains exact native
child outcomes under immutable, uniquely identified attempt receipts. Each
receipt is pinned to its prepared parent, scope, child and complete ordered
membership, including held, cancelled and unprocessed members. Successful
members require the typed entity/record/head evidence; already-absent members
cannot claim a newly committed version. Unknown schemas, unsupported fields,
contradictory recovery flags, changed membership and changed digest are held.

Reopening one explicitly selected receipt does not choose the latest attempt or
claim overall completion. A separate complete-child recheck uses the existing
image verifier after releasing the receipt/settings lock, never rebinding an
identity. Changed images or partial outcomes hold continuation. Sequential
checks do not freeze all images or authorize reusable Tag retirement. Failed
receipt publication preserves both completed image decisions and prepared intent;
damaged published evidence remains retained for review, not silently replaced.

Product fit: keep deliberate image-identification corrections recoverable for
training preparation without undoing confirmed facts or applying caption rules
as removal authority. Reuse private native history and per-image verification.
No UI layout/command or production retry route is enabled by this internal work.

Owned map: continuation store and direct tests; native removal and configured
history are direct authorities. The 97-module planner selection has no unknown
paths or visual scopes; selected preparation, native removal, history and
configuration checks are justified instead of unrelated application suites.
The focused run passed 116 cases in 59.52 seconds. After making only the fault
test's publisher selection portable, its two affected cases passed in 3.67
seconds. Evidence covers saved reopen, exact membership, no-op observations,
partial cancellation, immutable attempts, altered/future/missing records,
configuration holds, no-rebind recheck, later confirmed edits, and staging or
post-publication failures. No live/private data inspected; component evidence
does not complete the real-entry novice/expert UI journey.

Next connected boundary, confirmed by Astra and source inspection: existing
Category recovery receipts retain only status/time and target/backup/existence.
They cannot classify all participant writes completed before terminal-status
failure. `recover_interrupted` automatically restores pending receipts and is
not an inspection API. Extend that existing transaction owner with a native
retirement-plan API including Patterns, fixed before/after and verified-backup
identities, a fresh attempt ID and typed read-only completion classifier. Startup
must recognize the new format before linked retirement is exposed. Preserve the
legacy recovery contract; do not blindly replay retirement or carry a thread-owned
lease across the dialog/worker handoff. Then connect bounded child execution,
retained review, deliberate retry and leave-pending choices. `UI-06`, `DATA-01`,
`BUG-295`, conversion Save and consolidated workflow acceptance remain open.

## Remove Everywhere verified image observations — 2026-09-30

`UI-06` / `DATA-01`: native removal results now carry immutable per-image
observations captured before the existing history/configuration/image lock is
released: retained entity identity, child operation, exact current record token,
observed head and any newly committed version. Changed records must match their
verified history payload and have no remaining selected stable Tag facts.
Already-absent records retain an observation without claiming a new version,
including when no history head exists. Verification failure preserves completed
image decisions and reports review/recovery rather than false completion.

`ImageTagRemovalService.verify_evidence` can freshly recheck one observation
after restart without binding a new identity or invoking automatic recovery.
It refuses changed source/configuration, pending history, changed record/head,
foreign entity and remaining target facts. This check is not a globally frozen
image snapshot, a persisted outcome receipt or permission for Tag retirement.
The connected dialog and Category retirement handoff remain unfinished.

Product fit: keep deliberate image identification corrections separate from
caption shortening and reusable vocabulary retirement; preserve native selective
history and later confirmed data. Reuse existing completion/recovery presentation
without adding another UI mode, layout or command. Existing removal component
tests remain component evidence, not a fresh real-entry novice/expert journey.

Owned map: `core/image_tag_removal.py`, `tests/test_history_tag_removal.py` and
direct legacy-removal checks. The planner reports 266 modules, no unknown paths
or visual scopes and a generic full-checkpoint flag; the new typed observation
and isolated verifier do not justify unrelated application checks. Final native,
legacy and removal-component checks passed 30 cases in 15.43 seconds. New tests
cover locked completion evidence, no-head no-op, payload/read divergence, fresh
store verification without rebinding, stable-identity absence and exact held
authority. The first no-head fixture removed only the display spelling; it was
corrected to remove the alias as well, matching stable-identity semantics.

Next: persist exact member outcomes in each prepared zone shard, reconcile any
commit/receipt interruption, then connect bounded execution and separately
guarded, reviewed Category retirement with reopen/retry/leave-pending controls.
Do not infer completion from prepared membership or in-memory observations.
No live/private data, global vocabulary or caption authority changed by these
checks. Consolidated UI and conversion acceptance remain open.

## Remove Everywhere zone-owned preparation — 2026-09-30

`UI-06` / `DATA-01`, with the native retirement participant boundary under
`BUG-295`: source inspection confirmed that the current dialog sends its whole
affected image scope to a history capture limited to 1,000 members. Raising the
capture limit would not solve interrupted retirement or retained scope review.
The connected continuation remains unfinished; the current UI is unchanged.

`core/tag_removal_continuation.py::RemovalContinuationStore` now prepares an
immutable, digest-pinned local membership shard under the admitted history
zone's `tag-removal-operations/<parent-id>/intent.json`. It records opaque peer
scope keys, exact target IDs and retirement expectation, and unique child IDs
with at most 1,000 members each. Relative image locators stay in their own zone;
no global image-path index or snapshots are copied. Preparation does not read
image pixels or grant image-write or Tag-retirement authority.

Product fit: preserve explicit image-identification decisions and reusable
training vocabulary through partial completion and deliberate recovery, using
the existing private history configuration and native per-image capture. This
is an internal preparation checkpoint, not a new user-facing capability.

Owned source/test map is the new store and its direct synthetic tests; history
workflow/configuration are direct authorities. The planner's broad 97-module
selection and generic full-checkpoint flag are narrowed by that dependency
review, not represented as full-suite coverage. Final preparation and adjacent
history checks passed 67 cases in 11.94 seconds. Coverage includes 1,001-member
partitioning, fresh-store reopen, exact configuration holds (memory and disk),
malformed/future/missing/oversized receipts, immutable publication, staging
read-back failure and a competing publisher. Navigation validation passed.
The initial disabled-binding test used ordinary Settings Save, which preserves
history bindings; it was corrected to use the guarded history-settings update.

Next: capture and persist exact child outcome evidence under native image
locks, including already-absent members without inventing a committed version.
Then implement restart reconciliation, fresh review and separately guarded
Category retirement attempts, followed by retained visible continuation and
real-entry novice/expert completion/recovery evidence. A prepared receipt alone
must never report overall completion. No live/private data inspected; conversion
Save, ordered Qt lifetime findings and consolidated UI acceptance remain open.

## Character–Tag bridge and background setup protection — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Character–Tag automatic setup, safe links,
reviewed links and direct bridge recovery now retain the native pair guard
through the complete operation, including validation, delegated creation,
rollback/read-back, terminal receipt, reload and return. The immutable background
request carries the native binding into its detached TagDatabase; admission
precedes loading and designation checks. Changed bindings or foreign record/
Relationship destinations are refused before work. Invalid constructor inputs
remain editor-validation errors; later changes use typed recovery refusal.

Product fit: connect reviewed identification vocabulary to Character/Source
records for image identification and training preparation without inventing
source or appearance facts. Reuse the current Tag Details Character Knowledge
task, reviewed links, fixed editor status and background completion. Named
expert choices stay separate from the ordinary Tag edit; no new layout or command
home. Closest mature pattern is the guarded Tag Details relationship save.
Affected existing journey owners are `tag-details-relationship-tasks` and the
linked-record prerequisite of `generate-setup-from-character-outfit`; both remain
partial. Current checks are component evidence, not fresh shell-entry acceptance.

Owned map: `core/character_tag_bridge.py`, KnowledgePage's setup-request binding,
and their two direct test modules. Planner reports 268 modules, no unknown paths,
a broad smoke hint and generic full-checkpoint flag. Internal admission/request
propagation does not alter the shell, layout or shared component; selected bridge,
delegated record-edit and native setup checks are justified rather than a broad
shell rerun. Final bridge/record-edit checks passed 93 in 38.29 seconds; focused
native setup checks passed eight in 7.76 seconds. Tests cover all public holds,
wrong-root refusal before detached work, pair-before-Character-lock order,
created and linked records, protected return, exception release and exact failed
link rollback. The bound native background component retains editor usability
and visible retry after a hold, then completes after separately simulated
recovery. Test-only removal of an opaque fixture receipt is not recovery authority.

Astra's bounded lock review found no current reverse-order caller. Keep pair
admission outermost: general CharacterDatabase loading already takes the
Character lock before its separate recovery helper, so future enrollment there
must coordinate that outer boundary rather than acquire pair admission inside
the helper. Standalone Character record/database writers and their recovery are
not enrolled by this bridge patch. Legacy bridge receipt integrity and the
cross-phase Remove Everywhere/global-retirement operation remain unqualified;
continue the fixed participant matrix before production conversion receipts or
Save enablement. Existing visual layout evidence is unchanged, not reclassified
as fresh source-matched proof. Ordered Qt lifetime, live scale and human novice/
expert comprehension stay open. No private/live data inspected.

### Next connected recovery outcome: Remove Everywhere

Bounded Astra/source inspection identifies an ordinary workflow gap independent
of disabled conversion: ImageTagRemovalDialog closes after image work succeeds,
then Category Workspace separately stages and asynchronously saves reusable Tag
retirement. The caller does not link retirement completion/failure to the image
operation. A failed or interrupted retirement leaves legitimate completed image
decisions and an available Tag, but separate recovery records without a durable
parent continuation. `result.complete` does not prove image versions are still
unchanged when retirement later runs.

Implement one coordinated continuation using existing zone-owned history and
Category transaction authority, not another image store or whole-batch rollback:

1. Link exact image-history operation/scope and proposed retirement, preserving
   privacy-zone ownership without copying image snapshots elsewhere.
2. Distinguish image work partial, images complete / retirement pending,
   retirement held and verified overall completion. Link the final Category
   receipt rather than inferring success from the image dialog's acceptance.
3. Retain or reopen review with deliberate Retry retirement, image-history
   review and leave-pending choices. Recheck image versions, scope and current
   Tag/relationship authority before continuation; changed evidence needs review.
4. Guard each worker-owned publication phase separately. Never carry a
   thread-owned admission through modal return or a worker/UI handoff.
5. Preserve completed per-image decisions, cancellation and native history
   recovery. Do not silently undo confirmed image facts or use legacy whole-record
   restoration; caption rules cannot grant image-removal authority.

Owned implementation/check map: `core/image_tag_removal.py`,
`qt_app/image_tag_removal_dialog.py`, Category Workspace's removal/save callback,
and the existing native history/Category transaction owners. Extend
`tests/test_history_tag_removal.py`, `tests/test_image_tag_removal.py` and the
removal components in `tests/test_knowledge_workbench.py`. Add a real-entry
image-success / retirement-failure / reopen / deliberate-retry route, changed
image refusal, cancellation and restart evidence before claiming completion.
This is a source-backed plan, not an implemented continuation or fresh UI pass.
Retain `UI-06` / `DATA-01` and the conversion participant boundary under `BUG-295`.

## Future Defaults promotion retains recovery protection — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Astra's remaining-writer matrix identified
`KnowledgePromotionService.apply` as an enabled native Tags writer with no
enclosing pair admission. Apply now derives the guard from its actual
`app_root/data/user`, before validation/payload construction, and retains it
through backups, selected writes, read-back, rollback, recovery status, final
promotion-manifest publication and return. An unrelated profile's pending
recovery neither authorizes nor blocks the selected profile.

Product fit: preserve reviewed image-identification vocabulary and training-data
defaults without mixing image facts with release proposals. Reuse the existing
private Future Defaults review and error presentation; selection, authority,
expert-only access and deliberate confirmation remain unchanged. No new UI route
or layout is introduced, and no production conversion is enabled.

Owned map: `core/knowledge_promotion.py` and its direct test module; the existing
Future Defaults dialog is the direct consumer. Planner reports 96 modules, no
unknown paths or visual scopes and a generic full-checkpoint flag. Final direct
checks passed 31 cases in 17.49 seconds. They cover refusal before validation/
backups, actual-root binding, successful final manifest under admission, exact
participant-failure rollback, manifest-exception release and protected return.
The native dialog component test toggles the visible proposal checkbox and
clicks Apply; a recovery hold keeps the checked draft open with an error, no
false success and unchanged defaults. Confirmation is supplied by the fixture:
this is component evidence, not a real shell-entry journey. Its first run had
an incorrect unchecked-initial-state assumption; the corrected test explicitly
excludes and re-includes the default-checked proposal through visible controls.

Manifest failure remains unconfirmed completion, not a new promise of rollback
after participant success. No public promotion restart-recovery method was
invented or qualified. Layout evidence is unchanged; no new screenshots or
human/live acceptance are claimed. Continue the critical-path matrix with the
Character–Tag bridge/setup as one coordinated pair-before-character-lock
operation, then Remove Everywhere's cross-phase image/global-retirement recovery.
The latter cannot be solved by holding a thread-owned lease across a modal/
worker handoff. Caption publication and validated production receipts remain
open after those boundaries. `BUG-298`'s ordered Qt failure remains separate.

## Remaining relationship save protection and ordered UI limit — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: the remaining Other Names, Base & Composition,
and Constraints family now retains native rule-pair admission across the public
operation: validation, backup, writes, rollback, receipt, detached read-back,
workspace/index adoption and return. Direct recovery admits the exact root
before enumerating receipts. Contrary-set batch apply/Undo retains admission
through facade reload and return. All five relationship families now refuse a
Relationship destination outside their bound Knowledge profile before work.
Constraints validates both captured and supplied compatibility authorities;
same-profile unbound snapshots cannot downgrade a bound workspace.

Product fit: reliable vocabulary identification, appearance composition and
conflict review support image preparation and training captions. Reuse the
existing Tag Details tasks, Workbench preview/Undo, canonical stores and shared
recovery guard; no new general-purpose automation or image-fact authority.
Controls and layout are unchanged; novice Meaning & Usage remains the default,
and named expert relationship tasks remain discoverable without crowding it.

Owned map: six relationship services/facades and their direct tests, detached
Tag Details save tests, and the two existing visible-control journey fixtures.
Planner reports 96 modules, no unknown paths or visual scopes, and a generic
full-checkpoint flag; selected family, rollback/recovery and direct native
consumer checks are justified, not full-suite or release coverage. Final core
checks passed 161 cases in 45.27 seconds, native relationship components passed
29 in 38.71 seconds, and focused Base & Composition/Allowed Details editor
checks passed five in 6.03 seconds. Two initial positive fixture failures exposed
a Tags/Relationships profile mismatch; fixtures were corrected to the native
same-root contract rather than weakening the destination guard. Bounded Astra
source review found no missed operation boundary in the owned changes.

Connected evidence retains the ordered dark failure: Tag meaning passed, then
Review's expert Other Name correction aborted with a native access violation
while waiting for post-dialog workspace refresh. The equivalent light ordered
run passed two cases in 31.82 seconds. Removing only the preceding journey,
the dark Review route passed alone in 16.26 seconds. This narrows ordered state
as a diagnostic variable but does not resolve `BUG-298` or prove a production
cause. Geometry traversal of parented modal widgets remains an unproven
hypothesis; no speculative production lifetime patch was made.

Reports are retained under
`.tmp/ui-review/20260930-relationship-family-tag-{dark,light}-05/`,
`.tmp/ui-review/20260930-relationship-family-review-{dark,light}-05/`, and
`.tmp/ui-review/20260930-relationship-family-review-dark-isolated-06/`.
Tag reports contain fourteen geometry-clean captures each. The dark Review
report is partial despite three geometry-clean captures; captures do not imply
completion. Ordinary dark Tag Details and light saved correction were inspected
for hierarchy, readable status and expert access. Existing Category Workspace
empty-pane duplication remains a recorded adjacent finding. Journey acceptance,
native lifetime, live/large-vocabulary and human comprehension remain open.

Critical-path step 1 below is now implemented for these bounded family owners,
not exhaustive writer enrollment. Continue at step 2's Character–Tag/promotion/
retirement matrix, then caption publication and validated production recovery.
Conversion Save remains held; no private/live data, release or migration claim.

## Compact Tag Details examples and connected recovery — 2026-09-30

`UI-06`: fresh supported-1080p Tag Details inspection found the empty Examples
status repeated in the heading row and inside a large blank viewport. The
disabled Dataset button and minimum gallery height crowded the ordinary Meaning
& Usage edit. Tag Details now opts into the shared EmbeddedGallery's compact
non-result presentation: one heading and one wrapped status for loading,
unavailable, failed and empty results. No blank viewport or unusable Dataset
action appears; populated examples restore the same cards, paging and Dataset
action. Other shared-gallery callers retain their existing layout. The compact
option is justified for inline evidence within an editing form, unlike a fixed
workspace evidence pane. Category Workspace's separate empty-pane duplication
remains an adjacent `UI-06` finding, not silently changed here.

Product fit: keep image-identification vocabulary and training-caption meaning
editing focused, with useful evidence nearby rather than redundant empty space.
Reuse shared gallery/content-safety/status/selection behavior and Tag Details'
fixed Save/discard/footer. Advanced relationship tasks remain separately named;
no image facts, saved authority, command home or private data changes.

Owned map: `qt_app/gallery.py`, Tag Details' exact gallery construction,
`tests/test_knowledge_gallery_status.py`, and the real-entry Tag meaning journey.
Planner has no unknown paths; its 254-module Qt selection and smoke hint do not
claim full-suite coverage. Only the opt-in editor presentation changes, not shell
navigation or other gallery consumers. Final gallery/performance plus connected
dark route passed 19 cases in 24.35 seconds. A hidden-to-populated resize assertion
initially found stale columns (4 instead of 6); compact galleries now reflow on
viewport resize, and the final test covers both hidden resize and populated
narrowing. Earlier captures are retained but superseded for the final layout.

The journey now uses a native-bound synthetic Knowledge object and expects honest
unconfirmed-save guidance rather than the former unconditional not-saved claim.
It follows real Tag Encyclopedia search, mouse/keyboard task navigation, policy
failure/retry, separate policy Save, Tag Save/discard and reopened saved values.
Fresh final reports include both editor and gallery fingerprints:
`.tmp/ui-review/20260930-tag-meaning-compact-dark-04/report.json` and
`.tmp/ui-review/20260930-tag-meaning-compact-light-04/report.json`.
Final individual routes passed in 19.02 seconds (dark) and 18.93 seconds (light),
with fourteen geometry-clean captures each. Ordinary edit, failure and saved
reopen captures were visually inspected in both themes; geometry alone is not
comprehension acceptance. The journey remains
partial for live/large-vocabulary, smaller-window, native lifetime and human
acceptance. No release qualification or production conversion enablement.

### Cohesive remaining conversion critical path

The bounded Astra review confirms that another isolated writer wrapper will not
finish BUG-295. Continue with these explicit boundaries while keeping Save held:

1. Enroll the remaining alias, modifier-composition and constraint relationship
   family together (`tag_alias_relationships.py`, `modifier_composition.py`,
   `relationship_workspace.py`, constraint batch apply/Undo/reload), including
   detached bindings, direct recovery and returned authority. This is the next
   cohesive implementation outcome, with one ownership/check matrix.
2. Verify remaining Character–Tag bridge/setup, Knowledge promotion and Remove
   Everywhere/global retirement operation boundaries. This inventory is not
   proof of exhaustive enrollment; establish the fixed participant matrix.
3. Protect exact rule-derived caption/package publication, cancellation and
   recovery, beginning at `DatasetCaptionExportService.apply`. Evaluator-entry
   admission alone is insufficient. Preserve AutomationEngine's existing refusal
   to make merge/ignore writes into confirmed Image Knowledge.
4. Implement validated production pending receipts, exact before/after identity,
   verified terminal completion and pre-startup explicit finish/restore recovery,
   with divergence refusal and coordination with other pending transactions.
5. Qualify exact conversion semantics and connect the retained editor through
   scope/effect preview, deliberate Save, failure/recovery and saved reopen.
   Current detached planning covers only User literal merge to Knowledge with
   existing Tags; reverse, built-in and template paths are not qualified.
6. Prove competing-writer, stale, fault, interruption and exact rollback boundaries
   plus the real Rules-entry conversion-to-caption-preview/export journey before
   declaring that workflow usable. Synthetic transaction passes are insufficient.

## Broader Tag and Also Means retain recovery protection — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Astra identified an enabled Relationship
Workbench save/Undo path that wrote canonical Tag semantics without the native
rule-pair guard. The semantic service now derives and validates its exact input
Knowledge binding, holds it through validation, writes/rollback, terminal
receipt, index/workspace adoption and return, and preserves it on both detached
reloads. Direct interrupted recovery admits the actual root before enumeration.
The three semantic batch branches retain the guard through facade reload and
return. Contrary-set and other direct writers are unchanged by this slice.

Product fit: protect reviewed image-identification vocabulary and hierarchy /
meaning expansion used by training-caption projections, without changing image
facts or introducing general text automation. Reuse the existing Meaning Links
task, Workbench preview/Undo, canonical stores and shared exclusion. Closest
mature pattern is the protected Allowed Details transaction; controls, layout,
expert access and honest unconfirmed-completion feedback are unchanged.

Owned map: `core/tag_semantic_relationships.py`, the three semantic branches of
`core/relationship_batch.py`, and their existing test modules. Planner reports
96 modules, no unknown paths or visual scopes, and a generic full-checkpoint
flag. Bounded direct consumers warrant selected transaction and native-editor
checks, not a full-suite or release claim. Semantic/batch/Workbench checks passed
46 cases in 18.87 seconds; focused native semantic search/review callers passed
three cases in 3.77 seconds; detached Tag Details save checks passed 22 cases in
1.13 seconds. Tests cover pending refusal before apply/recovery/batch Undo,
changed binding/path rejection, exception release, exact failed-save rollback,
returned workspace binding and facade reload under exclusion. Astra's scoped
source review found no missed boundary in this change.

These are transaction/component checks, not new visible-control journey evidence
or subjective comprehension proof. Existing Tag Details relationship journey
remains partial; no new capture is claimed for this unchanged layout. Legacy
semantic receipt integrity, external-divergence and terminal-publication recovery,
other writer enrollment and result leases remain prerequisites before conversion
Save can be enabled. Keep BUG-295 and the wider UI goal open. No private/live data
inspected.

## Allowed Details transactions retain native exclusion and honest failure — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Allowed Details apply/restore now derive the
exact native pair binding from Knowledge and retain it through authority checks,
temporary live changes, writes/read-back, rollback, terminal receipt, workspace
adoption and returned policy/Undo state. Detached read-back Tags retain the
binding. A changed binding or participant path refuses before work. Direct
interrupted recovery admits the actual root before inspecting receipts. The
reusable-policy Relationship Batch branches also retain exclusion through
shared-authority reload and return; unrelated relationship branches are not
silently enrolled by this slice.

Product fit: protect reviewed identification vocabulary and training-caption
policy without creating confirmed image facts or general text automation.
Closest mature pattern is Category Workspace's exact admission and independent
Tag Details policy Save: separate Tag name/notes draft remains pending. Existing
controls and canonical Knowledge/relationship stores are reused. A pre-write
pending refusal changes no authority or recovery backup; individual policy
failure reloads current saved policy without loading over unrelated draft fields.

Astra's bounded source review found an unconditional Workbench failure guarantee
(`Nothing from this batch was kept`) despite terminal receipt errors potentially
occurring after writes. Workbench and individual policy feedback now say
completion/save was not confirmed, preserve recovery evidence, and direct users
to review saved policy/state before retrying. Fixed Tag footer avoids repeating
the detailed exception; the policy-local status retains it. This is truthful
failure presentation, not a claim that terminal-write repair is fully qualified.
The shared asynchronous apply/Undo failure callback uses the same honest
completion wording, re-enables the editor, and retains prior Undo and Tag drafts.

Owned map: `core/allowed_dimension_policy.py`, reusable branches in
`core/relationship_batch.py`, owning Knowledge/Workbench feedback, focused policy,
batch, draft/Undo and workspace tests. Planner reports no unknown paths, generic
core/Qt full-checkpoint and smoke flags; selected affected checks do not claim a
full checkpoint or release. Final policy/batch/owning workspace/audit run passed
61 cases in 53.01 seconds. After correcting the shared asynchronous callback,
focused separate-draft/failure/Undo tests passed five cases in 5.13 seconds.
Failure evidence remains retained: a new test incorrectly
assumed semantic Undo restored original JSON formatting (corrected to verify
policy and unknown-field equivalence); exact failed-save byte rollback stays
tested for both bound and unbound services. A notification test patched the
native QMessageBox instead of the application's footer wrapper (corrected), and
an older handoff expectation omitted the already implemented Meaning Links task
(updated after inspecting its owner). No production defect was hidden by retries.

Pending refusal precedes apply/restore/recovery and batch Undo; tests retain exact
bytes, prohibit backups/work before admission, verify detached/returned binding,
hold index refresh and batch reload under exclusion, release it after return,
and preserve the separate pending Tag draft. These are component/state and
transaction checks, not a new fully visible-control organization journey or
subjective comprehension proof. Layout/command homes are unchanged; no new
capture is offered as broad UI acceptance. Legacy Allowed Details receipt
integrity, external divergence, terminal publication recovery, remaining writer
enrollment and result leases still need their own qualification before production
conversion is enabled. Keep BUG-295 and the parent UI goal open. No private/live
data inspected.

## Reusable Tag operations keep exact recovery exclusion — 2026-09-30

`BUG-295` / `UI-06` / `AUT-07` / `DATA-01`: an enabled direct writer still
reloaded an unbound TagDatabase during reviewed Create/organize; its Undo and
recovery also wrote outside the rule-pair exclusion. The service now accepts an
exact optional native binding, rejects wrong participants, and keeps admission
from initial reads through multi-file save/rollback, read-back and terminal
history. Detached Knowledge retains the binding. Native Rules and startup pass
it. The generation facade also retains it around run, Undo and recovery through
parent history publication; holding only the child transaction was insufficient.
Wrong supplied bindings refuse before reads or parent history. Pending evidence
refuses before either child or parent authority/history work.

Product fit: protect reviewed reusable image-identification vocabulary and
training-caption rules, not general text automation. The closest mature pattern
is Category Workspace exact save/rollback admission; the same exclusion and
canonical operation history are reused, with no second writer or UI mode.
The existing builder's novice/expert route and ordinary controls are unchanged.
This is a persistence prerequisite, not completion of conversion Save or of
the builder's complete generation journey.

Change-to-check map: organization/policy services, native AppState/Rules
constructor bindings, focused organization/policy tests and native visible Rules
test. Planner has no unknown paths; generic core/AppState/Qt rules select 269
modules, smoke and full-checkpoint flags. Bound direct consumers warrant focused
transaction, nested Category Workspace, rule-exclusion, initialization and
native-entry checks for this local slice; no full checkpoint/release claim.
The first combined focused run passed 124 cases in 12.17 seconds; bound interrupted
restore, partially failed recovery, restartable Undo and startup image-authority
initialization passed 103 cases in 39.39 seconds. Final organization/policy/native
Rules checks after the supplied-binding preflight passed 33 cases in 5.43 seconds.
Tests assert pending refusal before work, exact byte rollback/Undo, bound detached
save, child and parent terminal history under admission, release after failures,
and nested recovery. The real visible Rules route confirms native service/facade
binding and still completes Cancel/collision/stale retry/save/reopen.

No layout, text or command home changed; no new visual capture is presented as
the complete organization route. Full real-entry organization/error/recovery
journey, human comprehension, other direct writers (Allowed Details is a concrete
remaining owner), result-publication leases and production rule-conversion
recovery remain open. Keep cross-store Save held. No private/live data inspected.

## Held startup recovery now explains the safe next step — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01` / `UX-01`: a typed Knowledge Pack recovery
hold crosses the startup worker as an immutable diagnostic-only value, not an
exception object or prose classification. The standalone assistance dialog
explains that the workspace has not opened, asks users to preserve evidence,
and offers Copy Diagnostic Summary and Close CollectiGen. Copy is explicit;
no upload, restore, delete or automatic retry is offered. Native fallback keeps
the same preservation guidance if Qt cannot display. Closing the startup window
cannot terminate the event loop before the assistance modal receives input.

Product fit: protect reusable identification and training-caption Knowledge
without creating another persistence authority. Core verified recovery stays
fail-closed, including admission holds; its restoration algorithm is unchanged.
Closest mature pattern is the Pack selected-decision review: short explanation,
bounded selectable plaintext, fixed actions. Standalone presentation is necessary
because the main workspace must not open past this hold. Do not promise every
System Knowledge participant stayed unchanged after a partial recovery.

Owned change-to-check map: `core/knowledge_pack.py`, `qt_main.py`,
`qt_app/startup_recovery.py`, recovery/UI tests and affected docs/map. Direct
consumers are native startup and public Pack recovery. Planner reports 268
modules, no unknown paths, coarse smoke and full-checkpoint flags. This local
failure-only slice uses focused recovery/runtime/lifecycle checks; it is not
a full checkpoint, release qualification, shared-shell redesign or successful
startup regression certification. The normal success route is unchanged.
Fresh Pack/startup/runtime checks passed 153 cases in 40.14 seconds. After the
last-window lifecycle change, final UI checks passed four cases per theme in
2.84/2.91 seconds, including a real worker/controller subprocess, visible Copy
and Close, and exit code 1. Actual unsafe legacy receipt detection with no later
recovery is separately tested through AppState; UI injection is not substituted
for that boundary. Explicit copy/close tests preserve synthetic receipt/backups.

Dark/light long-plaintext component captures at intended size on a 1080p canvas
are retained at `.tmp/ui-review/20260930-startup-recovery-{dark,light}-02`.
They have no geometry findings and were visually inspected. Initial `-01`
captures had unavailable-font glyphs and harness full-screen stretching; they
are superseded and are not readability evidence. Component stress text is
intentionally longer than ordinary diagnostic prose. Astra/high bounded review
found no blocker. Journey remains partial: no fully integrated interrupted
import-to-launch capture, human comprehension acceptance or user-assisted
resolution of unsafe evidence is claimed. No live/private data was inspected.

## Current Rules entry revalidated after navigation changes — 2026-09-30

`UI-06` / `AUT-03`: the older legacy-list test clicked a hidden outer tab,
which did not prove current discoverability. It now clicks the visible
Reusable Tags section and asserts that the Legacy Compatibility tab is visible
and enabled. The same route cancels without writes, refuses an occupied name,
shows optional current scope, retains a stale-save draft, deliberately retries,
saves and reopens exact values. No production behavior or user data changed.

Change-to-check map: own `tests/test_rules_reusable_values_journey_ui.py` and
this audit/journey manifest only; direct consumer is the existing Rules
SettingsNavigator. Planner selects exactly that test, no unknown paths,
visual scopes or full-checkpoint flag. Fresh dark/light runs passed one test
each in 3.50/3.42 seconds, retaining seven ordered 1080p captures per theme at
`.tmp/ui-review/20260930-rules-visible-entry-{dark,light}-01` with no geometry
findings. Inspected entry and collision captures show clear task navigation,
field-local error and fixed Save/Cancel. The Review Center retained-draft pattern
remains the consistency reference; expert scope stays optional. Product fit:
verify safe correction of legacy identification rules without claiming Tags,
confirmed image facts or consumer rules were converted. Human comprehension
and large consumer lists remain open; the journey stays partial.

Next bounded `BUG-295` / `UI-06` recovery task, reviewed by Astra/high:
startup holds need a dedicated explanation, bounded selectable diagnostic,
explicit Copy Diagnostic Summary and Close CollectiGen. Transport a typed
failure, not prose classification. Preserve backups/receipts; do not offer
unverified restore/delete, promise restart resolves the hold, or claim all
System Knowledge is unchanged after partial recovery. Generic failures retain
their fallback. This is a planned assistance surface, not implemented recovery.

## Knowledge Pack review: scope, attention and full decisions — 2026-09-30

`UI-06` / `DATA-01` / `UX-01`: replaced dense unconditional rollback prose with
concise purpose, whole-pack scope, content boundary and truthful protection
language. Import's paged Needs attention view reaches a held record beyond the
first 200 decisions without changing the immutable core plan. Global blockers
have a bounded plain-text panel and remain visible in an empty attention filter.
The selected-decision viewer leads with the full reason/consequence; technical
IDs stay available there without crowding the table. Import Pack / Export Pack
name completion naturally. An unconfirmed import retains diagnostics and warns
against removing recovery evidence, rather than promising no changes.
Completion summaries now show the exported filename or imported count and
restart-to-reload instruction directly; More Status retains exact details.

Product fit: share reusable image-identification and training-caption Knowledge,
not images, per-image facts or general-purpose text automation. Compare Training's
selected finding: bounded selectable detail beside fixed actions, compact table,
same authority. Pack review is read-only and has no inline archive-edit owner;
this is a deliberate departure, not a second editor or subset-import feature.
Existing shared commands and core transaction/recovery remain authoritative.

The real-shell synthetic route exposed the hidden legacy Pack tab: commands now
belong to the visible Rules Knowledge Packs ribbon. The new test uses that group,
real commands and visible non-native Qt file chooser text/accept controls, then
exact reviews, Cancel with unchanged bytes and Import with saved Tag readback.
Dark/light final route+held/global-blocker runs passed three checks each in 5.28/5.21
seconds. Six ordered shell captures per theme plus one held-decision component
capture are retained under `.tmp/ui-review/20260930-pack-review-{dark,light}-04`.
Component geometry has no findings; modal geometry traversal stays separate
from the continuing visible route. Full reasons render as literal plain text.
The focused Pack relationship/record/visible-route run passed 113 cases in
44.78 seconds; final action/dialog checks after footer wording passed seven
cases in 9.16 seconds. Journey and navigation validators pass. Planner has no
unknown paths, no full-checkpoint flag, and a coarse smoke visual scope; selected
dialog/Rules captures cover this local change without rerunning unrelated pages.
No shell, theme foundation or shared widget primitive changed.

Adjacent evidence finding routed to `UI-06`'s
`rules-edit-legacy-reusable-values`: its retained test still clicks the hidden
outer Rules tab. Revalidate that older entry against the visible SettingsNavigator
before relying on its historic captures. This Pack slice does not claim that
separate legacy-value journey is currently proven.

Remaining: held-item correction, safe startup recovery assistance (`BUG-295`),
native Windows chooser, large real packs, human comprehension and broader UI
acceptance. The journey remains partial. No live/private profile was inspected,
and ordinary core transaction evidence is not substituted for those boundaries.

## Knowledge Pack recovery respects verified and newer states — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: schema-2 receipts bind exact before/after bytes
and verified backups. Preflight every pending receipt before any restore; hold
legacy/future/unsafe/duplicate/overlapping evidence and divergent current files.
Retain checked batch identities rather than silently adopting a replaced later
receipt. Skip exact before, restore/delete exact after, verify before state,
and finalize durably. Partial restores are restartable; new imports refuse
pending/unsafe recovery. Durable complete receipts prevent rollback of committed
imports; post-publication receipt errors do not falsely report failed completion.
Atomic writes reuse exclusive unique sibling stages, avoiding unrelated fixed
temporary files. No user data or live/private profile inspected.

Product fit: protect reusable image-identification and training-caption Knowledge
through failed imports without creating another authority or discarding newer
corrections. Existing shared import and startup owners remain unchanged; no Qt
layout, controls or archive schema changed. This is recovery integrity evidence,
not visible-control journey acceptance. Astra/high found and the primary fixed
a later-receipt replacement hole in initial batch preflight; deterministic
overlap/status-replacement tests now prove the refusal.

Focused fault evidence covers invalid final participants with zero earlier
writes, multiple receipts, interrupted second write/finalization/restart,
mid-restore target changes, completion receipt failure before and after durable
publication, corrupt read-back holds, original absence and fixed-temp preservation.
Planner has no unknown or visual scopes and generic-core full-checkpoint true;
retain the broader checkpoint gate for milestone/release qualification. This
scoped local slice does not close `BUG-295` or the overall UI goal.
Final focused pack relationship/record/conversion run: 179 passed in 49.97
seconds. A subsequent synthetic native-startup check confirms legacy pack
recovery holds before later recovery/default sync; this is startup component
evidence, not a real UI recovery journey. Documentation audit and diff checks
passed. Ordinary internal helpers need no navigation-map rewrite.

Remaining: visible recovery guidance and full shared Pack entry/review/completion
journeys, exact rule conversion and other consumer leases, broader UI acceptance.
External uncooperative writers still have a final check/replace race; no CAS or
power-loss durability claim is made. Unverified legacy recovery is deliberately
held, not automatically migrated from whichever backup is currently present.

## Knowledge Pack export preserves the selected output — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: replace direct ZIP truncation with same-parent
staging, writable-handle sync, exact archive-member/payload and CRC verification,
fresh source authority, parent identity and streaming destination identity/hash
checks. New-file publication is exclusive even when another file appears after
the last check. Explicit existing-file replacement is atomic, not an external
writer compare-and-swap. Reject managed Knowledge/recovery folders, source
hardlinks and redirected/nonregular output; owned staging cleanup cannot turn
completed publication into a failed export or restore/delete the published ZIP.

Product fit: protect portable image-identification and training-caption knowledge
when sharing a reviewed pack. Reuse the shared export/review and admission owners;
no new controls, layout, archive schema or sharing authority. Synthetic fault
checks cover construction, verification, fresh-source and publication failures,
destination changes and last-moment absent-file races, successful overwrite/new
publication, exact ZIP contents and source collisions. The initial run exposed a
Windows read-only-handle fsync error; corrected to writable staging before rerun.
No live data, publication or visible-control journey claimed. Generic-core
planner scope still requires a full checkpoint for a broader milestone; this is
focused local progress, not release qualification or completion of `BUG-295`.
Final focused relationship/record/conversion run: 157 passed in 45.06 seconds;
documentation audit and diff whitespace checks passed. Lexical destination
normalization received a subsequent focused export regression check: 33 passed
in 2.66 seconds (46 unrelated cases deselected).

Remaining: exact-state interrupted-import recovery integrity, production rule
conversion, wider visible-control UI journeys and subjective/live acceptance.
Do not transfer this ZIP publication evidence to those distinct boundaries.

## Knowledge Pack export snapshot/publication lease — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: export review and publication now acquire the
actual `app_root/data/user` source pair exclusion before snapshot capture.
Publication retains it through fresh review validation and ZIP writing; pending
conversion refuses before creating or truncating the selected output. Native
source nesting works, unrelated profile pending state is not substituted, and
ZIP read-back retains the reviewed content boundary and named records.

Product fit: share reusable reviewed image-identification and training-caption
knowledge without publishing from an unresolved conversion. Existing exact
review, explicit output selection, portable schema and UI feedback remain the
owners. No controls/layout or sharing authority changed. Component action tests
prove refusal at both review and publication produces no Export complete message
and preserves the selected ZIP; accepted reviews and file choices are mocked,
so this is not visible-control journey or live-profile evidence.

The pack relationship/record and conversion run passed 135 cases in 46.17
seconds. Two subsequent shared-action refusal cases passed in 1.15 seconds.
Coverage includes pending/no-output/existing-output, exclusion during snapshot
and ZIP writes, exact source nesting, stale snapshots, schema/content boundaries
and unchanged import/recovery checks. Planner scope remains 95 mapped modules,
no unknown/visual scopes and generic-core full-checkpoint true. This scoped
local slice does not claim full checkpoint, release or broader UI acceptance.
No Qt/shared lock primitive/archive format changed; no screenshot replay or
navigation-map rewrite is needed for internal public-entry wrappers.

Astra/high separately inspected recovery integrity. Next: schema-2 receipts
with exact before/after states and verified backups; preflight every participant
before any write; refuse divergence, unsafe/duplicate targets, overlapping or
legacy unverified pending receipts. Restore only exact after states, skip exact
before states, and read back before finalizing. Durable receipt status—not an
in-memory status changed before publication—must decide whether an import was
committed. Keep partial restores restartable and do not invent trusted hashes
from old backup bytes. Existing corrupt-readback tests must become held-state
proof; exact-state verifier failures retain rollback proof. External races,
receipt-finalization failures and actionable recovery need their own evidence.

Export currently writes directly to the chosen ZIP; a later I/O failure can
damage that output even though source Knowledge is unchanged. Atomic staged
publication remains distinct unfinished work. No production conversion is
enabled; wider real UI routes, human/live/large-library acceptance and native
lifetime findings remain open.

## Knowledge Pack import/recovery retains rule-pair exclusion — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Astra/high confirmed that the ordinary Rules /
Setup shared import action invokes a direct multi-store writer, bypassing native
Knowledge saves. Direct interrupted-import recovery had the same omission,
despite startup's outer admission. Both public commands now bind their actual
`app_root/data/user` destination and retain exclusion through staging/enumeration,
backup, writes, read-back, rollback and finalization. An unrelated active/test
profile cannot substitute its binding. Preview, exact schema decisions, stale
guards, confirmation and existing recovery semantics are unchanged.

Product fit: import reusable reviewed image-identification and training-caption
knowledge without weakening the existing stores or adding another rule model.
No UI controls or layout changed. The shared action's refusal test uses a
synthetic destination and mocked accepted review; it is component feedback
evidence, not a new visible-control journey or live-profile acceptance.

The final pack relationship/record and conversion checks passed 131 cases in
47.16 seconds; the subsequently added shared-action refusal check passed in
1.30 seconds. Pending evidence refuses import and direct recovery before
participant work or backups. Correct-root nesting succeeds despite unrelated
profile pending evidence. Partial-write and read-back failures restore existing
files and remove formerly absent outputs with exclusion held; direct startup
recovery also retains the exclusion. The first new refusal comparison wrongly
counted the native coordination lock as a Knowledge participant; correcting
that fixture distinction, not weakening the guard, resolved the failure.

Owned paths are `core/knowledge_pack.py` and its existing relationship tests,
plus this ledger, the pack contract and BUG-295. The planner maps 95 modules,
no visual scopes/unknown paths, and full-checkpoint true via the generic core
fallback. This is scoped local evidence, not full-checkpoint/release coverage.
No Qt, archive format, shared lock primitive or startup dispatch changed, so
unchanged screenshots are not rerun. Existing unsafe-target and stale-source
checks remain included; no map rewrite is needed for internal wrapper helpers.

Remaining: export review/publication currently reads the same stores and writes
a ZIP without pair admission. Pack restoration does not yet prove external
divergence/integrity protection; review that recovery before reusing it for rule
conversion. Production receipts, remaining writers, result-publication leases
and pre-startup conversion recovery still keep cross-store Save held. Wider
UI journeys, human/live/large-library acceptance and native lifetime remain open.

## Review saves retain native rule-recovery protection — 2026-09-30

`BUG-295` / `UI-06` / `DATA-01`: Astra/high found that detached Review saves
constructed unbound Knowledge. Accepting a safe result could replace the native
object's binding with None. All four Review entries now pass the existing exact
binding; the service checks its Knowledge path and retains it in returned
authority. All three writer commands acquire pair exclusion before the Review
queue transaction and retain it through backup, writes, verification, rollback
and finalization. No filename-based authority inference or conversion enablement.

Product fit: trustworthy reviewed Tag meaning and training-caption policy, using
the existing Review transactions, exact source snapshots, footer recovery and
canonical Knowledge binding. Novice Save/retry and expert Other Name remain the
same controls; no extra disclosure or dense setup form. The mature comparison
remains Tag Details' guarded save, retained draft and local recovery feedback.

Pending evidence refuses all three commands before participant work or backup.
A wrong-path binding refuses construction. Forced exact-decision read-back
failure restores all captured participant states while exclusion is held; a
successful result and UI adoption retain the binding, and a later pending
receipt still refuses ordinary Knowledge save. The focused multi-selection,
Review polish and conversion run passed 130 cases in 48.08 seconds. Its first
run had two old fake-page failures (missing retained-choice method and library
chooser signal); updating those fixtures, not production recovery, resolved them.

Final real-shell novice failure/retained-choice/retry/history and expert Other
Name preflight/Cancel/Save/correction/reopen routes passed in dark (37.48 seconds)
and light (37.63). Both assert the page and AppState keep the native binding.
Each report has ten geometry-clean shell captures, with source/runner identity:
`.tmp/ui-review/20260930-review-save-admission-dark-02/report.json` and
`.tmp/ui-review/20260930-review-save-admission-light-02/report.json`.
Earlier -01 captures precede the final expert fixture and are not final-input
evidence. Inspection confirms Appearance retained beside Save and readable
recovery feedback; exact failure details remain in the existing footer viewer.

Owned core service, Review construction sites and four focused test boundaries
define this local slice. The planner maps 179 modules, smoke and full-checkpoint
true via its generic core fallback; no unknown paths. This is bounded local
progress, not a full checkpoint or release. No shared lock primitive, shell,
startup or layout changed. Final broad coverage remains unclaimed. Remaining
writers, operation-level result publication, production conversion receipts /
recovery and pre-startup recovery keep cross-store Save held. Human/live/large
workflow acceptance and ordered native lifetime findings remain open.

## Read the selected Training finding before correcting it — 2026-09-30

`BUG-306` / `UI-06` / `TRN-01`: the full selected finding and severity now appear
beside the existing contextual correction action. The selectable plain-text
summary fits a short title and grows only for wrapping, capped at 88 pixels;
exceptionally long text remains scrollable inside that bounded summary. It
clears on candidate/layer/no-match selection and page/plan replacement. The
table retains exact evidence/caption and expert controls; typed fix dispatch,
operation status, source authority and recovery remain unchanged.

Product fit: understand why a selected training image needs identification or
description correction before using the canonical editor. Astra/high proposed
the smallest summary/action remedy and checked selection hazards. The verified
closest mature implementation is Conflict Review's selected-summary pattern;
Knowledge Health was an initial design analogy, not a newly established owner.

Final focused checks passed 18 cases in 28.02 seconds: candidate review,
destination/correction routes, correction components and selected bounded-page /
protected-preview cases. The coarse planner maps this existing dialog to 341
modules, with no unknown paths and no full-checkpoint requirement. Only summary
presentation/selection changed; no writer, migration, shared shell, operation
gate or package-runtime change justifies replaying all mapped modules.

Final real-shell correction/package routes passed in dark (19.34 seconds) and
light (18.83), each with 14 geometry-clean captures and retained identities:
`.tmp/ui-review/20260930-training-finding-readable-dark-03/report.json` and
`.tmp/ui-review/20260930-training-finding-readable-light-03/report.json`.
Inspected selected-finding captures show the full short reason directly beside
Edit Descriptions, fixed footer actions and no new page scroll. Short text was
initially given an unnecessarily tall box; final layout is content-sized.

An earlier capture attempt timed out before the draft review opened and produced
no screenshots; the synthetic driver now waits for shared Dataset admission
before opening the saved draft. This is a test precondition, not an application
gate/lifetime fix or proof of the timeout's exact cause. Earlier captures are
retained but do not certify final inputs. Human comprehension, large/live
libraries, trainer execution, other UI routes and `BUG-298` remain open.

## Training finding correction through the exact package — 2026-09-30

`UI-06` / `TRN-01`: Astra/high identified a connected-evidence gap rather than
a new application defect: earlier correction tests used a mocked editor or
Dataset collaborator. The real Training entry now has a synthetic visible-control
route from a missing-description finding through the canonical Image Knowledge
editor, Cancel, Save Changes, held reassessment, explicit Refresh Image retry,
and the exact reviewed training package. No production behavior changed.

The same selected image, frozen scope, unsaved configuration and candidate
override survive correction and recovery. The saved description is read back;
the refreshed caption reaches package TXT and the manifest contains the exact
updated plan. Source pixels, source TXT, the unselected image and its sidecar,
and the previously saved draft remain unchanged. Product fit: identify and
describe selected training images using the existing editor, candidate session,
frozen plan and package writer, without another caption or knowledge authority.

The focused destination-return, candidate-review and correction modules passed
16 tests in 21.74 seconds. Final dark and light visible-control runs passed in
15.30 and 14.73 seconds, respectively, with 14 geometry-clean captures each:
`.tmp/ui-review/20260930-training-candidate-correction-dark-07/report.json` and
`.tmp/ui-review/20260930-training-candidate-correction-light-07/report.json`.
Reports retain source/runner/version identity; the shell is 1920x1080 and the
destination chooser is captured at its actual size. Synthetic retry observations
of 0.21/0.20 seconds are not large-library performance guarantees.

Earlier attempts exposed fixture/driver errors: missing reusable Tag authority,
a font-dependent overflow assertion, and a wait that masked a fresh refusal
while Dataset work was active. After that operation settled, an explicit retry
completed; the application gate was not weakened. Earlier failed captures are
not acceptance evidence. No queue, native lifetime or `BUG-298` fix is claimed.
The planner selects the existing owned test module; the two adjacent modules
cover correction and session consumers. No shared shell, migration, runtime
packaging or release inputs changed, so no full-suite/release claim is made.

Visual inspection found a separate readability problem: narrow nested finding
rows elide the useful title before the user chooses a correction. `BUG-306`
records a compact selected-finding summary/action remedy, comparing Knowledge
Health's readable selected consequence/action pattern. Expert exact evidence
must remain accessible without becoming another default wall of text. Human
comprehension, large/live-library behavior, trainer execution and remaining UI
routes stay open; the overall journey remains partial.

## Review save retry preserves the pending answer — 2026-09-30

`UI-06` / ongoing `UX-01`, `BUG-305`: inspecting the fresh light-theme novice
route exposed Appearance resetting to Uncategorized after verified save rollback.
The old test manually reselected the category, hiding the unnecessary repeat work
and possible wrong retry. The editor now retains the submitted choice only for
the same pending question(s) and unchanged freshly loaded references. Changed or
missing categories/known Tags require explicit reselection; failed reload never
restores stale controls. Retry repeats the current request and Other Name review.

Product fit: preserve deliberate image-identification vocabulary decisions used
by training captions. Reuse the canonical Review editor, footer recovery feedback
and guarded transaction; no new knowledge owner, image fact, automatic decision,
transaction approval or recovery claim. The closest mature pattern is Tag Details
draft retention after an independent save failure; no new controls or disclosure
are needed. Default recovery keeps the category beside Save Decision; expert
Other Name choice retains its exact target and separate fresh preflight.

The focused Review state, multi-selection/transaction and connected route run
passed 49 tests in 42.46 seconds before the final additional stale-reference
cases; the final same three modules passed 51 tests in 56.54 seconds, including
changed and missing categories/known Tags. Fresh real-shell novice and expert
routes passed in dark (30.77 seconds)
and light (26.96 seconds), with ten geometry-clean shell captures per theme:
`.tmp/ui-review/20260930-review-retry-retained-dark-01/report.json` and
`.tmp/ui-review/20260930-review-retry-retained-light-01/report.json`. Each report
records source hashes, theme, size and ordered stages. Failure screenshots show
Appearance retained beside recovery; completed-history and saved Tag correction
are read back and reopened through visible controls. These runs include modal
geometry traversal and did not abort; they do not explain or close the earlier
ordered native lifetime finding (`BUG-298`). Large-queue interaction, live-library
and human-comprehension acceptance remain open; the journey stays partial.

The planner maps this isolated editor/state change coarsely to 175 modules;
unknown paths are empty and full-checkpoint is false. Bounded checks cover its
direct state consumers, real entry/save/retry/history and exact shared rollback.
No storage/migration, shared shell/theme or packaging implementation changed;
no full-suite or release qualification is claimed. Early new-test failures were
fixture/API errors (wrong transaction test path, stale task objects, default-only
category edits and patching native QMessageBox instead of the footer facade),
not dismissed production failures. The ownership map is unchanged.

## Readable Fast-copy preparation completion — 2026-09-30

MOD-01 / UI-06: recovery-history identification was already corrected, but the
actual preparation result still led with resource hashes and raw operation/pin
IDs. Astra/high confirmed this current, separate finding. Completion now names
the selected Archive model (or saved display name plus original filename), shows
Model Type / Family and copy result, and leads with copy count, retained Archive,
manual-pin consequence and unchanged adapter qualification. Exact IDs, receipts,
paths and service messages remain under Show Exact Preparation Details.

The closest mature pattern is Fast cleanup completion: readable models and
consequences first, exact receipts optional. Visual review also found a disabled
Prepare button competing with the completed result; it is now hidden after its
preview is consumed, while unfinished work retains Review Last Operation
Recovery. The fixed footer points back to Models and retains separate execution
readiness. Reload/new review clears the old detail authority and disclosure.

Product fit: help users identify the models prepared for image analysis,
training-data work or generation without inventing another catalog, copier,
lease owner or compatibility claim. The returned registry snapshot and recorded
entry identify presentation; exact IDs still own recovery/pins. No storage
service, transaction, cleanup approval or model-execution authority changed.

Focused cache/UI plus immediate Anima Training consumer checks pass (39 tests,
57.23 seconds). Final duplicate-name/fallback/pin-cleanup checks pass (two tests,
5.65 seconds); explicit unfinished-result/recovery action checks pass (one test,
2.76 seconds). Duplicate display names remain visibly distinct by filename and
keep separate row identities; missing records fall back to the recorded Archive
filename without writing the registry. These injected cases are component proof.
An early assertion exposed the shared label helper including hash-named Fast
locations; the result now projects only the selected recorded Archive location.

The real Setup > Models route cancels and reopens interrupted work, deliberately
recovers it, reads back exact copies and operation state, inspects/collapses
exact completion receipts, and returns to the unchanged model selection and
unsaved notes. Two same-named synthetic models exercise visible disambiguation.
Final dark evidence: 23.63 seconds, eight geometry-clean captures at
`.tmp/ui-review/20260930-models-prepared-names-dark-03/report.json`.
The earlier -01 captures exposed the consumed action; -02 checked that fix
before adding duplicate saved names. They are retained, not overwritten.
The corresponding final light run passes in 24.92 seconds with eight
geometry-clean captures at
`.tmp/ui-review/20260930-models-prepared-names-light-03/report.json`.
Default completion, exact details and return captures are inspected separately
from geometry checks. The coarse shared-dialog planner selects 214 modules,
unknown paths none, full-checkpoint false; selected checks target this dialog's
actual consumers and existing recovery boundary, not a full-application gate.
Live model use, large inventories and human novice/expert acceptance remain open.
No user Local Only files were inspected; the wider UI goal remains active.

## Explicit image-save Metadata decisions — 2026-09-30

UI-06 follow-through from the caption correction route: Yes/No concealed whether
declining stopped the pending image save or skipped only an optional projection.
Astra/high confirmed the two caller authorities. The shared confirmation now
names Continue Save / Return to Editor for the editor, and Update Metadata /
Skip Metadata for Ingest's already-saved Image Knowledge/TXT. Short consequence
text replaces the generic introduction; exact counts, detailed values, approval
enums, backups and apply verification are unchanged. No new write mode is added.

Product fit: make identifying/describing an image and preparing its training
caption understandable without adding another editor or persistence authority.
Returning preserves the unsaved correction; separate reusable identity changes
and already-completed writes are not falsely described as rolled back.
The closest mature pattern is the shared recovery review: named consequence,
retained draft and one affirmative next action, with exact values in Details.

Focused confirmation/editor checks: 47 passed. Four real-Qt confirmation cases
prove both caller contexts and approval/decline apply behavior. Readable component
captures in both themes are retained under
`.tmp/ui-review/20260930-metadata-confirmation-dark-02/` and `light-02/` (same
prefix). First captures passed geometry but had missing font glyphs; inspection
rejected them, and the established synthetic Windows font setup corrected them.
No production font changes were needed.

The connected Dataset / Training-ribbon route explicitly returns from Metadata
review, checks the pending description plus unchanged saved image/facts, retries
Continue Save and completes exact two-image training TXT export. Dark and light
runs pass in 39.24 and 39.65 seconds, with eleven geometry-clean captures each:
`.tmp/ui-review/20260930-metadata-caption-dark-01/report.json` and
`.tmp/ui-review/20260930-metadata-caption-light-01/report.json`.
Decision, retained editor and readable context-specific component captures were
visually inspected. The coarse shared-editor planner selects 175 modules with
no unknown paths and no full-checkpoint requirement; this text/context change
does not alter the shell, persistence service or transaction guards. The narrow
checks cover the actual shared decision and directly affected editor routes,
not full-application qualification. The Dataset context and description journeys
pass (two tests, 46.28 seconds). The first-library full route is opt-in because
of its separately recorded native lifetime risk: an initial run failed on the
obsolete generic-text assertion; after replacing that assertion with the new
save consequence it passes in 46.34 seconds. This does not resolve that earlier
native lifetime finding. Journey/map and targeted documentation validation pass.
Broad UI-06 and human/live acceptance stay
open; no user Local Only data was inspected.

## Caption diagnosis to saved correction and training TXT — 2026-09-30

The former connected Caption Rule Review route cancelled its editor and export;
separate save/export tests did not prove their combined return and stale-result
boundary. Astra/high identified this gap and reviewed the modal test driver.
The new real Dataset/Training-ribbon route selects two of three synthetic images,
diagnoses a partial read failure with the canonical shared rule evaluator, cancels
inspection, clears optional filters and deliberately retries. It then saves one
description correction through the canonical image editor, explicitly approves
its Metadata review, waits for Dataset reconciliation to invalidate old results,
recomputes the same scope and cancels/reopens exact profile-aware TXT export.

Only deliberate export writes the two selected TXT files and manifest. Readback
contains the canonical merge result and saved description; source pixels,
unselected image/sidecar and two-image selection remain unchanged. The changed
image's file bytes may change through the separately approved embedded Metadata
update; this is not an Image-Knowledge-only/no-Metadata-write claim. The default
SDXL profile's final caption, not the diagnostic rule-effect string, owns export.
The fixed footer visibly reports Training TXT export / Created 2.

Product fit: connect identifying/describing an image to actual training-data
output without inventing another caption, rule, image writer or export authority.
No production code, runtime support or privacy authority changed. Synthetic
fixtures are isolated before imports; no real Local Only files were inspected.

Diagnostic history: a synchronous Save click in a repeating Qt timer parked
that callback inside Metadata review. A timed stack dump confirmed this harness
deadlock, not a production freeze. Save now runs via a queued single shot.
Declining Metadata review cancels the entire save, so the successful route
explicitly approves it and verifies pixels rather than unchanged image bytes.
Dialog closure precedes queued Dataset reconciliation; the test waits for actual
invalidation. The separate-folder fixture also supplies its required verified
backup location instead of bypassing File Protection. One whole-module capture
invocation reused an output directory; its read-only leg passed, while the second
leg was refused before startup. Fresh single-route output directories are used.

The saved-correction route passes in 38.50 seconds before its final decision
captures, and in 37.94 seconds with nine geometry-clean dark captures at
`.tmp/ui-review/20260930-caption-correction-export-dark-02/report.json`.
The unchanged cancel-only leg passes in the two-test invocation (27.98 seconds
including its refused second output claim). The light saved-correction route
passes in 38.28 seconds with nine geometry-clean captures at
`.tmp/ui-review/20260930-caption-correction-export-light-01/report.json`.
Both connected variants pass together without captures in 46.63 seconds; the
journey manifest and affected-document audit pass, with no broken links or
duplicate paragraphs. The coordinator inspected the exact TXT review and visible
Created 2 result, in addition to the geometry reports.
The exact owned planner selects this journey module only, with no unknown paths
or full-checkpoint gate. These checks do not qualify large-library speed, all
Metadata formats, trainer execution or human novice/expert comprehension.

Historical UI-06 finding, addressed by the explicit save-decision entry above:
the Metadata confirmation's Yes/No and “Preview Metadata
update” framing do not explicitly name that No cancels the whole pending image
save. Review this shared dialog's consequence and button language; preserve the
existing explicit approval and recovery boundaries. Do not add a hidden
Image-Knowledge-only save path as a wording fix.

## Training review navigation and density — 2026-09-30

The earlier destination-cancel captures exposed a whole-review scroller that
hid the goal and task tabs when users reached Continue. The retained review now
uses a bounded host for the same canonical dialog. Training Setup alone scrolls
its substantial settings/evidence body; Configure Handoff remains outside it.
Candidate search, paging and corrections, task tabs, goal, status and completion
actions stay reachable without page scrolling. Task objects and canonical review
ownership are unchanged; switching tasks retains candidate selection and setup
scroll position. No minimum-size hints are globally suppressed.

Astra/high's bounded read-only layout analysis also identified duplicate header
context. The default now names the goal, target family/version, source, frozen
and inspected scope, current next step and a concise changed-draft notice. The
existing Manifest Preview retains full workflow context, exact base-model ID,
evidence-layer explanation and detailed draft differences. Failed Save stays
visible. Ready reviews have one package action, Continue to Package, with the
same explicit Save Draft in the fixed footer. A short consequence distinguishes
preview, package creation and starting training. This follows the mature package
review's task-body/fixed-action hierarchy without changing write authority.

Product fit: keep image-identification choices and training-data preparation
understandable and recoverable, reusing the same review, shared protected preview,
configuration editor and package service. No model run, caption pruning, draft
autosave or additional publication authority is introduced.

Evidence: 112 adjacent candidate/package/pane/navigation/caption tests pass in
13.49 seconds. The connected collection-to-saved-draft/expert-customization route
and late-preview-cancel/build/reopen/recovery route pass two tests in 47.63 seconds.
The visible-control destination route additionally scrolls Setup to its end,
switches tasks and verifies exact selection/scroll position, fixed controls,
unsaved customization, cancelled/refused submission and exact package readback.
The route also opens More Evidence and Manifest Preview through visible controls,
checks exact provenance and saved-draft differences, then returns to the same
setup position. Its final dark and light routes pass in 32.19 and 31.81 seconds,
respectively, with nine geometry-clean captures each at
`.tmp/ui-review/20260930-training-bounded-dark-final/report.json` and
`.tmp/ui-review/20260930-training-bounded-light-final/report.json`.
The focused synthetic Training harness reports 33 geometry-clean states at
`.tmp/ui-review/20260930-training-bounded-components-01/report.json`, including
standalone 1080x900 and retained 1920x1080 review/task-end states. Captures were
inspected, not treated as proof of human comprehension or real trainer execution.
Planner mapping is coarse (358 modules, no unknown paths, no full-checkpoint
flag); bounded direct consumers were tested, not the entire mapped suite.

Remaining UI-06 acceptance: human novice/expert comprehension, large-selection
usability and live-library behavior. Further terminology and density polish in
permission/setup evidence remains open; this is not completion of the wider UI
goal or qualification of every Training task.

## Training destination-cancel continuity — 2026-09-30

The connected synthetic Training route reproduced a novice dead end: Continue
to Package closed the candidate review before destination selection, so Cancel
left no visible return to its unsaved choices. Candidate review now requests the
destination without finishing. Cancel keeps the exact dialog, review session,
candidate overrides and handoff configuration. Only accepted preview submission
retires it; selected-saved-draft retry registration follows that retirement.
Service/policy/task construction and queue refusal release reserved ownership,
keep the same review and name the actual failure for deliberate retry. Shutdown
and busy admission start nothing. No draft is automatically saved or rebuilt.

Product fit: preserve image-identification decisions and exact training-data
preparation through the existing review, package service and coordinator; no new
model, caption, selection or publication authority. Astra/high provided bounded
read-only lifetime analysis and reviewed the implemented dispatch contract.

The real-entry test loads its synthetic library through Dataset, resumes a
saved Training draft, applies an unsaved extra epoch and an explicit candidate
override, cancels destination selection, then handles constructor and queue
refusal before deliberately publishing that exact customized package. It reads
back the package manifest and unchanged saved draft, image and cancellation-time
sidecar. Existing Dataset loading reconciles the synthetic sidecar before this
baseline; this is not a claim that initial scanning writes nothing. No real
Local Only library or trainer is inspected or executed.

Initial failures are retained honestly: the first fixture omitted Dataset's
library load; the corrected route then failed because `_review` became None,
proving the production defect. Later assertions were corrected to the canonical
`created` result and a post-scan sidecar baseline. Two component doubles needed
the new request-before-finish signal, not a production compatibility fallback.
Retained/modal dispatch components now cover one launch and deliberate Close.
The connected new route plus existing late-preview cancellation, retry, build,
saved reopening and exact package recovery pass two tests in 44.58 seconds.

Visual inspection caught another real limitation: an idle shared-footer binding
kept the new notice only in hidden details. An explicit binding refresh alone
did not make the label visible. The candidate dialog now also publishes handoff
feedback to its owning Training pane's existing fixed status. Final captures
and assertions check visible cancellation and actual queue-refusal text, not
merely QLabel contents. The final dark route passes in 30.25 seconds with seven
geometry-clean captures at
`.tmp/ui-review/20260930-training-destination-dark-03/report.json`.
The light route passes in 30.01 seconds with seven geometry-clean captures at
`.tmp/ui-review/20260930-training-destination-light-03/report.json`.
The final adjacent candidate, package, Training-pane, navigation and package-core
checks pass 154 tests in 27.89 seconds. These are synthetic workflow and component
results, not live-library or trainer qualification.

Owned change-to-check map: candidate request/presentation, Dataset chooser and
preview admission, exact new journey and adjacent package/navigation tests.
The planner's 388 modules and candidate visual scope are coarse; no shared shell,
new command home, schema, package writer or release boundary changed. Focused
verification and fresh themes qualify this handoff only, not the full suite.
Human comprehension, live files and real training remain open under UI-06/TRN-04.

Next confirmed UI-06 presentation finding: the retained review's outer scroller
must be moved to reach Continue, which hides the goal, task tabs and selected
candidate row. Its fixed status is now useful, but the review's hierarchy still
needs a bounded layout correction: fixed goal/navigation/owning actions with
scrolling confined to the selected substantial task body. Do not disguise this
with an auto-scrolled capture or remove expert configuration.

## Models recovery identification — 2026-09-30

Product fit: make retained model work identifiable while preparing resources for
image identification and training-data preparation. Reuse the existing Storage
command, Recovery tab, coordinator and exact receipt authority; no model bytes,
live libraries or private defaults are inspected.

The read-only projection verifies immutable baselines in explicit pages of at
most 25 operations, checks registry freshness, and names the complete recorded
set including unpublished members. Missing/corrupt receipts remain unavailable
per record. Interrupted work comes first; older history uses visible paging.
Names, a distinguishing reference and state precede secondary metadata. Long
visible names are bounded; full names remain in the tooltip and exact paths in
the substantial existing disclosure. Labels never replace fresh preview/Resume.
The exact-owner entry reads only its requested receipt. Generic result recovery
locates its owning page rather than asking for an ineffective repeated reload.

Correction to the earlier adjacent finding: core preparation already refuses
another unfinished preparation. Two independent ordinary holds are not an
admitted fixture; that failed attempt was corrected, not the guard weakened.
The connected route uses a genuine completed operation plus a genuine whole-set
interruption, cancels/reopens, inspects exact paths, resumes only the held owner,
and verifies unchanged completed-copy bytes plus retained Models notes/selection.
Synthetic 27-row history separately tests bounded background paging and missing
receipts; those cloned metadata rows are not genuine recovery evidence.

An initial deferred timer exposed transient idle between registry and name
reads; synchronous task chaining fixed the component failures. Natural dialog
width requires the existing More Commands route, now exercised rather than
clicking a hidden command. A later route body passed but teardown blocked in
Setup's pending-draft dialog; the fixture now closes through visible Discard.
Failed drivers were stopped only at known read-only/review or teardown boundaries.
No passing result is claimed for those incomplete runs.

Change-to-check map: core read-only projection, its one Qt consumer, Models
component tests and connected Setup-entry recovery. The focused core/UI/journey
set passes 72 tests in 111.30 seconds before the final bounded label polish.
The planner's 215 modules are coarse; no shared-shell command, schema, migration,
copy writer or release boundary changed. Focused final UI and theme evidence is
recorded below; no full-suite or release qualification is implied. Astra/high's
bounded read-only review informed receipt authority, paging and fixture guards.
Human comprehension, live models and large-inventory latency remain open.

Final dark route plus adjacent UI checks pass 32 tests in 58.34 seconds. The
final light route passes in the subsequent two-test run; its new off-page
component assertion initially assumed registry insertion order, which is not
preserved by canonical serialization. Corrected to navigate away from the
actual owning page, that component passes in 3.03 seconds. This is a fixture
correction, not a production-order guarantee. Seven captures per theme report
zero geometry issues at
`.tmp/ui-review/20260930-model-recovery-names-dark-02/report.json` and
`.tmp/ui-review/20260930-model-recovery-names-light-02/report.json`.
Decision, exact review and completion were inspected against existing recovery
patterns. Fixed actions remain reachable, paging is absent for short history,
and substantial exact paths stay optional. Historical MOD-01 / UI-06 finding,
addressed by Readable Fast-copy preparation completion above:
preparation completion still leads with SHA-256 identities and raw operation/pin
IDs rather than friendly model names. Improve the completion summary/table in a
separate bounded presentation slice; preserve the exact IDs for expert review.
UI journey and navigation-map validators pass; broader acceptance stays partial.

Next bounded UI-06 / TRN-04 continuity investigation (Astra/high, read-only):
Training's candidate review closes after Prepare Package; cancelling the next
destination picker reports cancellation but appears to offer no visible return
to the exact unsaved customized review. Owners: `TrainingPage.retain_review`,
`DatasetPage._choose_training_package_destination`, and
`tests/test_training_collection_return_ui.py`. First reproduce the ordinary
visible cancellation boundary, then retain/restore the same choices without
auto-saving, rebuilding or starting preview. Existing saved-draft recovery after
preview does not establish this earlier cancellation route. No Training source
was changed in the Models slice.

## Training package search admission recovery — 2026-09-30

Astra/high identified a real novice dead end: the package finder disabled its
location and exact-receipt choices before launching search, but synchronous
background admission failure cleared the task before finder failure handlers
were connected. The visible Training-entry test reproduced both choices remaining
disabled. Training now reports whether launch succeeded; refusal restores those
controls with the actual error and a deliberate retry instruction. Existing
asynchronous error and cancelled-search handlers remain authoritative.
Product fit: recover training-data preparation without automatic package cleanup,
publication or training, using the existing finder, coordinator and package service.

The connected route retries the same synthetic location, reads its exact receipt,
cancels review once, then performs the existing explicit owned-staging removal
and returns to saved drafts. Original images remain byte-equal. The 44 adjacent
Training page/reopen checks pass in 34.12 seconds. Two additional focused cases
pass in 1.30 seconds: asynchronous search failure followed by deliberate retry,
and close during lookup with no late finder reopening. Shared-shell startup,
large inventory, live files and human comprehension remain unqualified.
The planner's 172 UI modules and smoke suggestion are coarse: this internal
launch-result change affects Training only, with no shared command or layout edit.
Fresh connected dark and light capture runs pass in 24.67 and 24.06 seconds.
Reports retain runner/source/version identity under
`.tmp/ui-review/20260930-training-search-refusal-dark-01/report.json` and
`.tmp/ui-review/20260930-training-search-refusal-light-01/report.json`.
Failure, exact-receipt choice, cleanup completion and saved-draft return were
inspected against the existing Training recovery hierarchy: fixed actions,
optional substantial receipt detail and no unrelated trainer controls. No new
layout departure was found. Self-review removed an identical shadowed test
definition; the two focused cases pass again in 1.40 seconds. This is synthetic
launch-refusal coverage, not live queue saturation or release qualification.

Earlier adjacent Models disposition (corrected by the recovery-identification
entry above) under MOD-01 / UI-06: unpublished preparation
records have no entry filenames, so Recovery labels use “Exact files shown
after review” plus a minute-level timestamp. Two such operations from one
minute can be indistinguishable before individual review. Existing multi-held
selection tests duplicate metadata rather than recover two genuine interrupted
preparations. Follow up with two real synthetic holds and readable operation
identification; preserve exact IDs and qualified per-operation review, never
infer safe recovery from a display label. No Models source was changed here.

## Saved Add recovery and untouched remainder — 2026-09-30

The connected `saved-add-images-remainder` route demonstrated an actual
presentation defect: after exact child recovery, the saved parent correctly
recorded two completed families, one untouched and none held, but Ingest still
showed the old one-completed/one-untouched/one-held state. The recovery callback
now refreshes the canonical saved parent before updating visible actions.
Product fit: make adding images for identification and training-data preparation
recoverable without a second transfer authority, replay or automatic continuation.

The synthetic real-shell route uses existing visible Ingest controls to check a
blocked family, restore its exact test-owned source bytes, check again, cancel
recovery once, then deliberately recover it. It closes and reopens saved review,
opens optional exact-file detail, cancels the remaining preview once, then
approves only the untouched third PNG/TXT family. All three distinct completed
child receipts and byte-equal source/destination families are verified. A final
settled state requires no open dialog and restores ordinary Add Images.

The first route failed at the stale UI counts, proving the one-line source fix.
Later incomplete runs were fixture/harness failures, not passing evidence:
a hand-built plan omitted canonical destination authority; identical fixture
pixels triggered legitimate duplicate detection; a profile with no Dataset
library opened its existing library chooser after completion. The fixture now
uses the canonical planner, distinct image bytes and the neighboring journey's
configured synthetic library. The event loop uses its established short Python
yield, and completion waits until the callback and modal stack return. No
production recovery, scope or admission guard was weakened. Astra/high reviewed
the concrete stalled-return stack and confirmed the missing library prerequisite.

Fresh non-capture evidence passes in 25.36 seconds. Dark and light routes pass in
26.43 and 26.12 seconds, with six geometry-clean captures each at
`.tmp/ui-review/20260930-saved-add-recovery-dark-04/report.json` and
`.tmp/ui-review/20260930-saved-add-recovery-light-01/report.json`.
Inspected parent, saved-review, exact-preview and completion states preserve the
fresh Add preview's hierarchy and fixed actions. The ordinary next step is
visible; substantial exact paths remain optional rather than hiding redundant
text. The final one-family result describes the latest continuation, not all
historical imports. No new layout departure was found.

Change-to-check map: `qt_app/ingest_page.py` recovery refresh, existing saved-batch
journey test, and UI contract/documents. The adjacent visible restart recovery,
saved-intent, execution and organization-history checks pass: 32 tests in
23.04 seconds. The coarse planner's 405 modules are not a full-suite claim;
shared shell, transfer logic, schema and ownership were not changed. No map
rewrite or release gate is triggered. UI-06 / UX-01 remain open: arbitrary held
evidence, significant-volume responsiveness, launcher/package restart, live
files and human comprehension are not qualified by these synthetic checks.

## Bounded unresolved-finding evaluator reuse — 2026-09-29

The two loaded-evidence counters now share one admitted evaluator per
`unresolved_findings` operation. The exclusion ends before TXT/Metadata health,
progress, persistence or another image. Per-kind totals are staged and published
only after final canonical rule-input, pending-recovery, exact binding and
established Knowledge-revision checks. Standalone helper calls keep their
ordinary admission. Product fit: reduce duplicate work while identifying images
for training-data preparation, without changing evidence, caption semantics,
output scope, writer authority or recovery.

The first implementation was rejected: extra eager identity-index validation
timed out after 143.96 seconds with 191/201 statuses assessed. It introduced
four full-vocabulary signature passes per image and held exclusion during that
work. Those scans were removed, not excused by increasing the timeout. The cheap
revision check detects ordinary lookup rebuilds, not arbitrary in-place identity
mutations; existing image-family/semantic invalidation remains authoritative.
This is not whole-image atomicity or BUG-295 conversion enablement.

The corrected actual 201-image route passes in 158.16 seconds, preserving all
source bytes and verifying 201 TXT outputs plus the manifest and visible saved
completion. Source-scan acquisition count falls from 1,429 to 1,027; its measured
wait falls from 66.997 to 62.953 seconds. Acquisition totals fall from 23.269 to
18.135 seconds. Exact-review wait is 14.512 seconds and export 36.332 seconds.
The whole test was slightly slower than the 155.50-second baseline: one sample
supports reduced duplicate admissions, not an overall speedup or latency gate.
Timing categories can overlap and are not exclusive phases. Fresh report:
`.tmp/ui-review/20260929-training-readiness-reuse-02/report.json`.
Eleven captures have no reported geometry issues; exact-plan and saved-result
captures were inspected against the unchanged Training TXT workflow. No new
layout drift was found. Previous unchanged light-layout evidence remains
component evidence, not a fresh performance measurement.

Owned paths are `core/automation_repository.py`,
`core/image_knowledge_completeness.py` and
`tests/test_automation_rule_conversion.py`. The change-to-check map covers
evaluator admission/cache, completeness, typed decisions, workflow proofs,
sensitivity reuse and output-health separation: 287 focused checks pass, followed
by 70 final conversion checks after the binding guard (overlapping counts).
The real Dataset entry/review/export route also passes. The planner selects
232 modules, no unknown paths or visual scopes, and a coarse full-checkpoint
flag. Bounded dependency review retains the focused evidence rather than claiming
a full suite; no release, migration, publication or final application-performance
gate is qualified. Internal helper ownership is unchanged, so no navigation-map
rewrite is needed. UI-06 and its journey acceptance remain open.

Next bounded UI slice: `saved-add-images-remainder` under UI-06 / UX-01.
Saved-parent continuation after supported child recovery lacks connected
evidence; no missing recovery action is confirmed. Actual entry gates already
offer Review Interrupted Add or Review Add Recovery and suppress the standalone
held Saved Add dialog. Review Saved Add rereads the parent before continuation.
Exercise those existing visible controls through verified child completion,
saved-parent counts and separate approval to continue untouched families. Fix
only any presentation/refresh defect that route demonstrates. Missing, ambiguous
or unverified child evidence stays held; never replay completed families or
automatically continue the remainder.

## Measured readiness admission cost — 2026-09-29

The unchanged 201-image Dataset workflow now supports opt-in aggregate timing
around actual pair-admission acquisition and admitted evaluator work. Every
original guard and evaluator still runs; no live data, replacement engine or
unlocked cache shortcut is used. The instrumented route passes in 155.50 seconds
with eleven geometry-clean captures at
`.tmp/ui-review/20260929-training-readiness-profile-01/report.json`.

The source-scan wait is 66.997 seconds. During that stage, 1,429 acquisition
calls accumulate 23.269 seconds (maximum 1.336), and 1,429 admitted-engine
bodies accumulate 2.394 seconds. The exact-review stage records 405 acquisitions
at 3.108 seconds versus 0.455 seconds in engine bodies; verified export records
402 at 2.657 versus 0.515 seconds. Its wait is 35.979 seconds. These stage names
are the test's current waits, not exclusive full phases; concurrent/nested
timings may overlap. Do not sum them or promise a 23-second speedup. Evaluator
cache hit/miss counts and other work were not measured. Metadata is explicitly
unavailable, as in the retained original route.

This changes the next action: admission overhead is material enough to justify
investigating one-image CPU-only evaluator reuse, ahead of the isolated
1.379-second alias-index candidate. Bounded Astra review identifies a required
prerequisite: readiness currently mixes rule-dependent work with output-health
and possible Metadata reads. Separate those observations before acquiring an
operation-local evaluation lease; release before persistence, progress, yielding
or another image. Preserve exact bound authority, pending recovery refusal,
rule/default/conflict/relationship and Knowledge signatures, changed-input
rejection, retained evaluator checks and all writer/publication leases.
BUG-295 conversion remains held; this is not authority to enable it.

Owned diagnostic: `tests/test_training_txt_export_journey_ui.py`, enabled by
`COLLECTIGEN_TRAINING_TXT_PROFILE_ADMISSION=1` with a new capture directory.
The test-only planner selects that one module, no unknown paths, visual scopes
or full checkpoint. Current application source and existing journey behavior
are unchanged; the new measurements are not an implemented responsiveness fix.
Next implementation evidence must include projection/proof equivalence,
changed rules/Knowledge/defaults, exact roots, pending work between images,
cancellation/exception release and a competing writer. Record whole-flow and
acquisition timings after the change without treating synthetic scale as live
acceptance.

## Interrupted Training package cleanup and saved-work return — 2026-09-29

The generic recovery action is now phase-specific: Remove Incomplete Staging,
Finish Package Publication, or Finalize Package Receipt. Cleanup review names
only this operation's incomplete staging and keeps unchanged source images,
Image Knowledge and the no-publication consequence visible. After verified
cleanup, Return to Saved Drafts opens the canonical browser with no selected
draft, new review or automatic build. Cleanup receipt details contain no
unrelated trainer-configuration instructions. An unreviewed/error phase offers
read-only Review Recovery Again instead of a differently scoped write.

The canonical service optionally binds execution to the reviewed phase before
any mutation. The rebuilt-plan publication route also pins staged_complete;
phase drift requires a fresh review, not cleanup or publication under an old
button label. Existing parent/destination, ownership-marker, redirect, source,
manifest and unrelated-change guards are retained. No schema or native trainer
changed. Product fit: recover interrupted training-data packaging and deliberately
return to the saved preparation plan without changing image facts or outputs.

Owned core/UI paths: TrainingPackageService's recovery entry, package result
and plan dialogs, Dataset dispatch, and Training's existing draft browser.
Focused package/reopen/navigation checks pass (120), followed by 36 final
package/reopen/collection-return checks after phase-pinning publication dispatch.
These overlap, not additive coverage. The planner selects 390 modules and a
full-checkpoint flag through coarse shared-core/Dataset mappings; this added
keyword-only recovery guard and local presentation/navigation do not change
startup, schemas, the writer or other shared-core services. Evidence qualifies
the affected recovery boundary, not a full-suite or release checkpoint.

The connected synthetic Training-entry route selects an exact owned staging
receipt, cancels with byte-identical export files, reopens, explicitly cleans
up, verifies the rolled-back receipt and absent unpublished destination, then
returns to saved drafts with unchanged source image/sidecar bytes. Final dark
and light reports each contain ten zero-geometry-issue captures at
`.tmp/ui-review/20260929-training-cleanup-dark-final/` and
`.tmp/ui-review/20260929-training-cleanup-light-final/`. Decision, result and
returned browser states were inspected. Initial captures exposed a button-box
insertion showing Return to Saved Drafts before cleanup; visibility is now set
after insertion and the focused assertion protects the corrected state.
Live interruptions/filesystems, multiple held operations and human novice/
expert comprehension remain open under UI-06/TRN-04. This is the in-scope
disposition of the recovery finding recorded below, not completion of all UI.

## Preparation summary readability continuation — 2026-09-29

The dense shared introduction now separates Scope from Changes, explicitly
keeping source images, TXT and Metadata unchanged. Ingest's estimate, full-scope
AI pass counts, observed coverage and reuse policy each have a separate line.
Coverage is not proof of freshness; Force disables reuse and model revisions
remain part of the exact-match policy. Plain-text rendering protects literal
scope descriptions. No additional disclosure, control, default or writer was
introduced. Product fit: understand the selected image-identification work
before preparing training data using the same canonical preparation service.

Owned paths are `qt_app/preparation_controls.py`, Ingest's existing detail
provider and its unified-preparation assertions. The closest mature pattern is
the labeled Training TXT review, with named Preparation Steps and Duplicates
unchanged. The planner's 387-module mapping is coarse; focused unified and
impact checks pass (67), with no change to scanning, history or writes. The
existing visible Ingest Setup-return and saved-result route passes in both
themes; ten captures per theme at
`.tmp/ui-review/20260929-preparation-summary-dark-01/` and
`.tmp/ui-review/20260929-preparation-summary-light-01/` report no geometry issues.
Both default summaries were visually inspected. Native model use, large-library
responsiveness and human comprehension remain open; the journey remains partial.

**Recovery finding disposition — implemented above:** interrupted Training package recovery
formerly said Recover Interrupted Package even when it removed receipt-owned
incomplete staging rather than resuming publication. Show the reviewed phase's
actual consequence and unchanged source scope, reject a changed consequence
before execution, and offer an explicit return to saved work after rollback.
Reuse the existing package recovery and Training workspace; do not automatically
rebuild, guess a draft, or weaken staging ownership/stale checks. Exercise
visible recovery selection, cancellation, reopened explicit cleanup, exact
receipt/source readback and saved-work return in both themes.

## Entire Training TXT export review — 2026-09-29

The old exact export review rendered only its first 200 images, while exporting
the entire frozen scope. The review now has bounded pages, all-plan search and
result filters, an exact selected target, and shared readable caption parts.
Table previews are bounded; destination, profile, files, space and protection
use labeled rows. Zero-count categories no longer compete with useful results.
Filtering changes inspection only, never the export selection. Replacement
without protection is labeled honestly rather than promising a verified backup.

The connected route also found a real completion gap: exporting from Caption
Review saved the files but sent its result to the hidden Dataset header. Export,
restore, cancellation and failure now publish at the visible retained review;
the footer keeps a concise export result rather than a blank or stale notice.
This is UI-06 continuation using AUT-06's existing export authority, not a new
caption or evidence writer. Product fit: inspect exact training captions and
destinations before deliberate export; preserve Image Knowledge, source images,
Metadata, source-adjacent TXT, privacy confirmation and guarded recovery.

Owned paths: the Training TXT dialog, Dataset export status handlers and the
caption-review status publisher, with their focused tests and journey contract.
The planner's 387-module union is coarse because Dataset is a large owner; this
local presentation/status change does not alter history, scanning or writes.
Focused export/profile/projection checks pass (99). Final connected dark/light
routes pass, with ten zero-geometry-issue captures each in
`.tmp/ui-review/20260929-training-txt-review-dark-04/`
and `.tmp/ui-review/20260929-training-txt-review-light-02/`.
The route follows visible selection, Training ribbon, Caption Review, profile,
destination, paging/search, cancel, reopen, export and exact file readback.

The initial small connected fixture used two real synthetic images and a
one-row presentation limit. The follow-up restores 201 real synthetic images
and the production 200-row limit, including the visible Select All confirmation,
late-result inspection, cancelled preview, reopened preview and exact 201-file
readback. Both routes pass in
`.tmp/ui-review/20260929-training-txt-review-large-dark-01/` and
`.tmp/ui-review/20260929-training-txt-review-large-light-01/` (11 captures each,
zero geometry issues). The separate 401-result component check also retains
long Unicode caption parts. Metadata support is explicitly unavailable; actual
ExifTool integration, tens-of-thousands scale and human comprehension remain
unqualified. No live library or Local Only material was read.

### Recorded adjacent performance investigation — UI-06, not fixed

The original 201-image connected fixture timed out during normal readiness
classification. A worker trace first showed ExifTool queue waiting; with Metadata
explicitly unavailable, another trace showed repeated active-rule admission.
Source inspection confirms at least three admission acquisitions per readiness
assessment, including engine cache hits. The later six-minute low-CPU run is
not evidence of a selection freeze: the test omitted the required Check All
Results confirmation. The corrected 201-image route answers the actual Yes
button and passes. Its retained dark timings show 64.574 seconds waiting for
initial scan/classification, 0.334 seconds for Select All including confirmation,
and 33.965 seconds waiting for verified export. Light reports 67.833, 0.292 and
34.511 seconds respectively. These are the synthetic runs' wait measurements,
not complete phase benchmarks or general speed promises. The production UI was
not changed to dismiss the confirmation or weaken any busy/authority guard.

A separate export-worker sample was building the full Character/Series/Outfit
alias map in `TagOrderingService.__init__`; `ExportProfile` creates that service
for each caption. This is an optimization candidate, not proof of its timing
contribution. Next: measure that repeated construction separately from readiness,
rule admission and guarded writes, then consider operation-local reuse with
explicit identity-change/stale guards. Any admission optimization must preserve
pending-conversion refusal, exact authority binding, changed-rule detection and
guarded cache misses. Do not bypass writer/recovery exclusion. Large-library
responsiveness remains open under UI-06; do not invent a production selection
defect or treat the earlier small-route evidence as scale qualification.

Bounded Astra planning identified an operation-local alias-index reuse option:
compare ordered raw names/aliases before each use, rebuild on any change, and
keep distinct preview/apply helpers. There is no complete identity revision
token; object identity, dictionary counts or mtimes are insufficient. Preserve
iteration-order collision precedence and both apply-time caption rerenders.
Measure construction count/time before implementation, and test in-place alias
edits, renamed/replaced/deleted identities and mutations between writes. This
proposal is not implemented or qualified by the current journey evidence.

The follow-up isolated synthetic measurement used 5,000 in-memory identities,
two aliases each and 201 iterations: fresh index construction took 1.379
seconds; repeated ordered raw-signature checks took 0.132 seconds. The fixture
and command are retained at `.tmp/perf/measure_training_alias_index.py` and use
isolated application paths, no live data. This measures a plausible mechanism,
not its contribution to the 34-second export wait or an implemented speedup.
Defer the optimization behind critical workflow and recovery gaps; do not expand
this observation into an unsafe cache change or a general performance claim.
The higher-priority connected workflow to assess next is BUG-295's held
cross-authority rule-type change, using its existing durable pair foundation.
The bounded Astra review confirms that full relevant writer enrollment,
publication leases and pre-startup recovery remain enablement blockers. Keep
conversion Save held; its safe containment is not completion. Training package
recovery's phase-specific presentation/return gap is the next smaller admitted
connected UI slice, not a substitute for those durable conversion requirements.

## Prepare Images novice choices and expert tuning — 2026-09-29

The shared review now calls analysis of existing images AI Analysis, avoiding
confusion with image generation. Source intake, AI Tags/Descriptions and both
automatic Knowledge changes remain visible. One Customize AI Reuse and
Confirmation disclosure contains reuse age, Force, minimum votes and the
TXT/Metadata vote choice. A live effective summary and the existing single-model
confirmation warning stay visible when collapsed. Collapse changes no options.
This reuses the existing preparation editor and the mature Run AI pattern;
Duplicates retains its named destination and Save Defaults/Start stay fixed.
Product fit: fewer competing choices when identifying images for training,
with the same evidence, confirmation, source-file and recovery boundaries.

Owned code: `qt_app/preparation_controls.py`; direct Ingest/Dataset/image-editor
consumers retain the same option API. Selected checks: unified preparation and
impact (67 passed), then all nine connected dark Setup-return routes (9 passed),
and four light saved-result/cancel/source-check routes (4 passed). The first
connected run failed because it still expected Offline Transfer inline after
Show Other Setup Options; the test now follows its actual named tab and returns
to Install or Repair. No application workaround or blind retry was used.

Fresh captures: `.tmp/ui-review/20260929-preparation-tuning-dark-01/` (97) and
`.tmp/ui-review/20260929-preparation-tuning-light-01/` (40), all zero geometry
issues. Default, expanded and returned collapsed views were visually inspected
in both themes. Real visible controls exercise keyboard expansion, Force,
collapse, Duplicates return, guarded Setup return, cancellation and saved results.
The existing `prepare-images-model-setup-return` journey remains partial: actual
models, repair, live-library responsiveness and human comprehension are open.
The scope/coverage introduction is addressed by the readability continuation
above; no unrelated controls were changed. The planner's 338-module coarse Qt selection
is not full-suite evidence. No service, schema, model download or release changed.

## Shipped-default restore safety — 2026-09-29

The existing Tag Encyclopedia review now refuses pending rule recovery before
refresh, restore backups or writes. One exclusion remains held through restore,
read-back, rollback and recovery-receipt completion, including direct interrupted
restore recovery. This protects reusable image-identification Knowledge and
training-caption rules using the existing reviewed default layer, not a new
authority or general automation feature. Cross-store Rule Save stays held.

Owned scope: `core/default_overrides.py`, its Knowledge page refusal branch and
`tests/test_default_overrides.py`. The existing `customize-tag-and-review-rules`
journey remains partial; this internal admission change adds no route or layout.
The refusal follows the shared recovery pattern: outcome first, unchanged scope,
then next action. Existing review controls and advanced record reset are unchanged.
The injected-dialog refusal test is component evidence only, not a connected UI
journey or visual acceptance. Fresh focused recovery/conversion checks: 79 passed,
including reuse under canonical startup's existing admission.
The conservative planner selected 252 modules because of the shared Knowledge
page; focused coverage qualifies only restore/admission, not the full application.
Remaining: production conversion admission/recovery and novice/expert acceptance.

## Reviewed setup export — 2026-09-29

Saved Setups now offers a compact format/content review instead of an immediate
file write. Prompt sharing is unchecked by default; included fields use a
readable table, with exported JSON one substantial expert disclosure away.
Empty negative text explicitly says it clears the negative prompt. The closest
mature pattern is reviewed setup application: one selected item, visible effects,
fixed Cancel/next action, no implicit generation or request mutation.

The first SwarmUI export supports only the pinned literal text/basic-setting
intersection. Unsupported model, Remix and finishing setups stay native-only;
the UI blocks translated export and names that recovery instead of losing fields.
Core guards cover stale selected setups, bounded stable reads, cancellation,
existing-file preservation and uncertain post-publication read-back.

Fresh evidence includes 130 focused core/component/importer/Help tests and four
passing connected preset variants, plus passing
real Generate-entry export/cancel/retry/readback/application journeys in both
themes. Thirteen supported-1080p captures per theme are retained at
`.tmp/ui-review/20260929-setup-export-dark-final-01/report.json` and
`.tmp/ui-review/20260929-setup-export-light-final-01/report.json`, with no geometry
findings; native default, translated review and exact details were inspected.
The later bounded-read hardening is covered by the final focused regression;
it does not alter these unchanged layouts. The planner selected 242 modules
through coarse shared-core/shell ownership; focused checks cover the additive
projection/export path and direct browser/import consumers, not full-app or
release qualification. Navigation and journey-contract validation pass.

Verification corrections: the first capture run reached completion but its old
nine-image expectation rejected the four new export captures; the count now
matches the thirteen captured states. A fault-injection fixture initially replaced
both source reads and destination read-back after bounded reads were added; it
now corrupts only the destination under test. Both corrected checks pass. The
pre-existing changelog static check that mistakes the GPT-6 model name for an
internal tracking ID remains with the test-maintenance owner, outside this slice.

GEN-12 stays partial: resource-preserving export, receiver-runtime execution,
live account/revision import, successful supported-subset reimport into a second
saved setup, and human novice/expert comprehension remain open. No Local Only
content or live user presets were inspected. The read-only Astra planning review
confirmed the pinned file dialect and exact resource-binding gap.

## Evidence and limits

This continues the [Models audit](UI_USABILITY_AUDIT_2026-09-19.md) under the
goal-led contract in [UI_JOURNEYS.json](UI_JOURNEYS.json). A new isolated,
synthetic nine-section shell capture at HEAD `b721bec1` is retained in
`.tmp/ui-review/20260923-shell-audit/report.json`. All nine 1920 × 1040
states rendered with zero reported geometry issues and were visually inspected.

The four Models management captures in `.tmp/ui-usability-models-20260919/`
remain useful for the specific Models surface: no application source changed
after that correction. The older detailed generation and training captures in
`.tmp/generate-section/visual-final-08/` and
`.tmp/training-generation-final-shell-04/` are context only because those
surfaces subsequently changed. The current shell capture does not open every
secondary editor, populated state, error, or advanced disclosure.

## Dataset caption-rule review — 2026-09-29

The automatic-rule diagnostic now separates Rule Effects from Read Problems,
shows checked-scope/results above both, and offers exact-image correction and
full original-scope retry. Optional confidence/family/search filters are one
disclosure away with visible clearing. Short copy distinguishes the diagnostic
from the existing final profile-aware TXT review. Preview excludes review-only
rules; a retained legacy effect hidden by the default confidence filter is
described as filtered, not falsely described as absent.

Product fit: this improves review of identified image facts for training-data
preparation, reusing Dataset selection, the canonical image editor and export.
No rule-preview action writes Image Knowledge, images or TXT, and cancellation
of correction/export preserves saved authority. It does not admit cross-store
rule conversion Save or turn this screen into a final-caption generator.

Fresh evidence: 82 tests passed across caption projection, the new visible-control
journey, automation matching/conflict and source-correction UI; the light-theme
journey separately passed. Six dark and six light 1920 x 1080 captures in
`.tmp/ui-review/20260929-caption-rule-dark-02/report.json` and
`.tmp/ui-review/20260929-caption-rule-light-01/report.json` report no geometry
issues. Start, partial result, problem, filters, recovered result and Dataset
return were inspected across the two themes. The journey follows the actual
Dataset Training ribbon, not the old removed goal tab, and checks exact selection,
same-scope retry, editor/export cancellation and post-scan bytes unchanged.

Verification routing: the planner selected 186 modules and full-at-checkpoint
through coarse shared-core/shell mapping. This is an additive keyword argument
with unchanged default evaluator behavior and one opt-in Qt caller; the selected
82 focused checks cover the changed consumer and neighboring evaluator/correction
contracts. This is not full-suite or release qualification. Astra/high read-only
review identified the legacy filtered-effect wording issue, now regression-tested.

Follow-up: the adjacent footer finding below is now fixed locally. Visible
caption-preview completion publishes its current recovery/completion notice
through the existing footer, without changing global notification precedence.
The renewed connected route asserts both partial and complete footer messages;
65 caption/route/footer/notification tests passed. Fresh six-state dark and light
reports are retained at `.tmp/ui-review/20260929-caption-rule-dark-03/report.json`
and `.tmp/ui-review/20260929-caption-rule-light-02/report.json`; these supersede
the earlier reports for the changed completion-notice behavior.

Remaining boundaries: human novice/expert comprehension, live-library acceptance,
successful correction writes and successful TXT export retain their existing
separate journeys. The observed stale scan notice was addressed within UI-06 by
the local follow-up above, not by changing shared-footer behavior. The local
result summary and named recovery remain visible.

## Shared Help findability — 2026-09-29

Current local Help had one long scroll with no direct topic or text navigation.
The shared read-only viewer now exposes rendered headings through Topic and
literal case-insensitive in-guide search with Ctrl+F, Previous/Next, match counts
and no-match recovery. Short headingless guides omit the redundant topic picker.
The actual keyboard route exposed Qt's default Previous button undoing an Enter
search; search buttons and Close no longer become implicit dialog defaults.

Dataset Help now documents exact caption-rule diagnosis, its separate final TXT
review, read recovery, optional filters and the explicit full-preparation default
checkbox. Setup names the three Model Locations tasks and distinct save scopes.
Generate's long introductory tasks have separate headings, and the stale claim
that multi-preset composition was unavailable is corrected against source: up to
eight supported preset contributions can be explicitly composed, with conflicts
reviewed. Native CollectiGen export remains separate; translated SwarmUI export
was still unavailable at that checkpoint. That missing intended capability belongs to GEN-12,
not silently claimed complete by this Help change.

Product fit: find explanations for identifying images and preparing training
data without changing selection, evidence, drafts, consent or execution authority.
The compact picker reuses Setup's named-task pattern without a second Help
sidebar or a second content store. No essential blocking/safety instructions
were removed from the working screen.

Fresh verification: the real Dataset/F1/topic/search/Enter/no-match/Close route
passes in both themes. Seven captures per theme are geometry-clean in
`.tmp/ui-review/20260929-help-navigation-dark-02/report.json` and
`.tmp/ui-review/20260929-help-navigation-light-02/report.json`; inspected topic,
search, default and return states retain the synthetic selection and post-scan
bytes. Thirty-two light/dark guide captures in
`.tmp/ui-review/20260929-help-all-topics-final/report.json` pass. The prior
nine-page shell smoke in `.tmp/ui-review/20260929-help-shell-smoke-01/` reports
zero issues; its main-page layouts are unaffected by the final Help-only default
button fix. Navigation-map and journey validators pass.

The combined component/route/design-language run had 19 passes and one existing
static changelog failure: `test_unreleased_patch_notes_use_plain_product_language`
matches the unrelated committed GPT-6 model name as a roadmap ID. This is routed
to the development test-maintenance/QA owner; no false green or broad-suite claim
is made. Shared helper changes are isolated to ContextHelpDialog; the coarse
planner's 172-module shell/core selection is covered here by affected Help tests,
all-guide captures and the relevant shell smoke, not a full application suite.
Human novice/expert comprehension and other live-workspace draft acceptance
remain open under UI-06/UX-01.

## Generation Setup from a selected image — 2026-09-25

The selected-image side route now has visible Ingest and Dataset actions. A
synthetic real-shell Dataset journey follows image selection, explicit recorded
model/LoRA and saved-text choices, named setup save/readback, then deliberate
apply to a separate new Generate draft. Eight ordered captures in
`.tmp/ui-review/20260925-image-setup-journey-03/` report zero geometry issues;
the start, reviewed choices, exact disclosure and applied draft were inspected.
Exact hashes and LoRA weights remain optional detail. The saved source image is
unchanged and no generator check or submission is implied. Manual Save This
Setup now also offers a single disclosure for selectively retaining model,
sampling and finishing parts. This is a bounded `GEN-08` / `GEN-11` / `UI-06`
improvement, not completion of image analysis or the full generation journey.
Still open: first-time human comprehension, light theme, absent/stale model
recovery through Models, and optional reviewed visual analysis to propose
character, pose, scene or style facts rather than merely reuse saved evidence.

**2026-09-26 preservation-first hierarchy correction:** inspection of the fresh
source-preview capture found that recorded generator controls preceded saved
appearance text and that the sole selected record prechecked size/sampling.
The composer now leads with the protected image, saved text and optional prompt
parts, then offers explicitly unchecked recorded settings below them. Review
Proposed Setup stays visible in the fixed footer while Save remains disabled
until a deliberate review. The connected synthetic Dataset-to-setup-to-draft
route has eight dark supported-1080p captures in
`.tmp/ui-review/20260926-image-setup-choice-order-02/` with zero geometry
issues; start, choice and exact-result states were inspected. The 17 focused
composer and eight connected journey variants pass. This addresses the
observed hierarchy/dead-end risk, not live-image relevance, light-theme layout
or human comprehension.

The user's preset extension is recorded as two routes in `UI_JOURNEYS.json`:
manual composition and image-assisted composition over the same canonical
Generation Setup. Save This Setup begins from an edited request; Generate now
also has a source-free manual route. The selected-image route uses a simple
component choice plus a disclosed
individual exact-LoRA list and flat saved text. A connected synthetic Dataset
route excludes one outfit LoRA while keeping an eye-detail LoRA and its model/
text-encoder weights through setup save and application to a separate draft.
Eight ordered dark captures in
`.tmp/ui-review/20260925-image-setup-selective-lora-final-04/` report no
geometry issues; the compact default, disclosed decision and applied-draft
screens were inspected. Twenty focused recipe/dialog tests and the
visible-control journey pass. An unusable recorded LoRA strength is labeled
and cannot be saved; excluding that LoRA permits a valid setup without
changing source evidence. Remaining image-derived implementation must allow other individual
recorded-component choices and editable character, scene, pose/action, style
and other prompt parts. An explicit local Suggest from Image action must be
proposal-only, cancellable, reviewable and non-blocking when unavailable. A
model/LoRA cannot be inferred
from appearance. Existing flat setups retain their compatible read path while
manual structured parts use a separate version. No AI suggestion becomes confirmed Image Knowledge merely
by inclusion in a generation setup.

**2026-09-26 proposal-only continuation:** the selected-image editor now has
one optional disclosure for authored character/scene/pose/style parts and an
explicit **Suggest Text from Image…** action. A separate local Plain Language
backend call returns only an in-memory, unclassified, source-attributed caption;
it never enters Image Knowledge, guesses the generating model, or selects its
own text for the setup. The user can edit or split that text into checked
purpose fields. A version-3 setup stores only those deliberate prompt parts and
supported exact resources; the older flat route still saves and reopens. The
synthetic Dataset-to-setup-to-separate-draft route passes with an edited pose
part, selected LoRA weights, source-sidecar byte equality and no generator
probe; focused source/cancellation/backend checks pass. Captures in
`.tmp/ui-review/20260926-image-suggestion-route-final-03/` show the advanced editor
after its choices moved into a scrollable pane. The earlier first capture grew
to 1118 pixels high despite a zero-issue geometry report, so it is superseded;
the corrected nine-state capture stays at or below 1080 pixels. The inspected
expanded state keeps a wrapping caption field, editable purpose fields and the
review outcome in one scrollable pane. A real installed captioner, richer
grounded per-purpose proposals, Ingest entry, stale/missing model recovery,
light theme and human comprehension remain unproven. The next image-preset
slice should present separately editable, opt-in character, scene, pose/action
and style proposals only where a local backend actually supports them, disclose
its model/source in the review, and leave generic captions unclassified. Keep
recorded exact models/LoRAs and their strengths available on demand in the same
setup editor; neither pixels nor a generating-model guess enter a source-free
setup. A preset can reuse selected instructions and settings, not guarantee
visual identity or exact pose. Source-bound reference/control routes remain
separate and require their own supported capability checks.

**2026-09-26 purpose-proposal continuation:** JoyCaption now accepts a
request-scoped instruction for one chosen character, scene, pose/action or
style goal, or a deliberate four-question sequence; saved AI Setup prompts do
not change. Florence keeps its fixed detailed-caption task and returns one
unclassified candidate. Every answer remains outside the saved setup until
the user edits, reassigns and explicitly uses it; Discard leaves authored
parts intact, and replacing existing text asks first. A connected synthetic
Dataset route uses one edited character candidate, discards another, leaves
the remaining answers unused, then saves and applies the canonical setup to
a separate new draft without source-sidecar changes or generator probing.
The dark 1080p captures in `.tmp/ui-review/20260926-image-purpose-04/`
report no geometry issues. Visual review moved the five manual fields behind
their own one-click disclosure, so the novice Suggest route leads with the
candidate decision rather than a wall of empty fields. A real installed
model's relevance, Florence live fallback, light theme, human comprehension,
and wider GEN-08 completion remain unverified.

**2026-09-26 suggestion-source review:** the image setup now names the local,
uncertain proposal source beside its unchecked text. **Show Analysis Model**
reveals the exact producing model without presenting it as the image's
generating model; opening it scrolls the disclosure and Review action into
view. The connected synthetic Dataset-to-setup-to-separate-draft route passes
with ten dark 1080p captures at
`.tmp/ui-review/20260926-image-suggestion-source-final-04/`, zero geometry
issues, and inspected default/expert states. No new purpose classification,
local-model execution, real-image quality, Ingest entry or human acceptance is
claimed.

## Character and Outfit setup review — 2026-09-26

**2026-09-26 Character/Outfit prompt-part review:** the recurring-detail table
now shows the destination prompt part. Image-wide tags and description excerpts
start in Other prompt text, with an explicit highlighted-row choice to place
selected text in Character traits, Outfit details, or another part. The evidence
label still says owner attribution is unestablished; choosing a prompt part does
not confirm a source fact. The primary Use action remains visible when Evidence
is expanded. The changed dark 980x820 evidence-open capture at
`.tmp/ui-review/20260926-character-prompt-part-02/` was inspected with no
geometry issue, and synthetic real-entry Character and Outfit routes now cover
both direct owner assignments and image-wide tag placement through saved setup
and separate draft application; their changed captures are at
`.tmp/ui-review/20260926-character-prompt-part-journey-01/`, with no reported
geometry issue. Human novice/expert comprehension, live-library
performance, light theme and durable saved per-trait provenance remain open.

## Image suggestion recovery — 2026-09-26

**2026-09-26 unavailable-suggestion recovery:** a failed optional local
description attempt now leaves the name, recorded-resource choices, saved text
and authored prompt parts intact. A visible **Review Local Description Setup**
action opens existing AI Description settings; contextual Return restores the
same editor, checks that the image selection is still current, and asks for a
deliberate Suggest retry. Setup's ordinary pending-change decision remains in
force. The connected synthetic Dataset route continues through failed
suggestion, Setup, return, successful retry, named setup save and separate
draft apply without changing the source sidecar or probing a generator.
Thirteen dark captures at
`.tmp/ui-review/20260926-image-suggestion-recovery-01/` report zero geometry
issues; the failed editor and Setup return states were visually inspected.
Real installed captioner readiness, changed-source return, Setup
Save/Discard/Cancel choices, light theme and first-time comprehension remain
open.

## Image-derived LoRA strength customization — 2026-09-26

The selected-image setup's collapsed Recorded LoRAs control now contains
separate opt-in image/text strength changes for each exact recorded LoRA. The
ordinary path still chooses only whether to keep recorded components; opening
the expert list alone cannot round or replace their values. An advanced user
can omit one LoRA, change one field of another, see the recorded-to-authored
comparison beside Review, and restore all recorded strengths without changing
the source evidence. Missing strength fields remain absent until chosen;
invalid included strengths require explicit correction or omission.

The connected synthetic Dataset-to-save-to-separate-draft route exercises a
visible 0.7 to 0.85 image-strength change while preserving text strength 0.4,
the excluded outfit LoRA, the source sidecar, and the deliberate apply step.
Eight dark 1080p captures at
`.tmp/ui-review/20260926-image-lora-strength-final-04/` report zero geometry issues;
the advanced review state was inspected. Source-fidelity, invalid/missing
strength, reset and record-switch checks pass. A real installed model, other
recorded component choices, light theme and human comprehension remain open.

## Direct manual Generation Setup — 2026-09-26

Generate now exposes Create Generation Setup beside Start New Image. The direct
route does not create an image request, select a source image, probe a generator
or require a registered model. A novice can name a prompt-only setup, enter
optional character, scene, pose/action, style or other text, review the rendered
prompt, save it, and deliberately apply it to a separate new request. A single
Customize Models and Settings disclosure provides exact registered checkpoint,
LoRA and VAE choices, individual LoRA strengths and selected size/sampling/
negative settings; unchecked parts do not enter the setup. Applying a LoRA-only
setup retains the destination's checkpoint and VAE, with fresh readiness still
required. Version-3 structured text is additive; old version-2 flat prompts
reopen without parsing or rewriting.

The visible-control synthetic Generate-to-saved-setup-to-new-draft route passes
and five ordered dark 1080p captures at
`.tmp/ui-review/20260926-manual-setup-route-02/` have zero geometry issues.
Focused advanced selection, failed-save retry, cancel, legacy-file and
component-merge checks pass; advanced dark capture at
`.tmp/ui-review/20260926-manual-setup-advanced-02/` is geometry-clean. This is
not a model execution or human comprehension check. Real picker-to-apply with
multiple installed model families, light theme, long labels, image-derived
structured editing, optional local visual proposals and manual finishing
settings remain open under `GEN-08` / `GEN-11` / `UI-06`.

**Preset workflow continuation:** the requested side path is represented by the
existing manual and image-derived Generation Setups, not a second preset store.
The novice route should stay Name -> choose character/scene/pose/style or saved
image text -> review selected parts -> save, then apply to a separate draft with
a fresh readiness check. Image analysis remains an explicit local, uncertain
suggestion; model and LoRA identities come only from exact recorded evidence or
deliberate registry selection, never pixels.

**Partial-merge apply review:** a structured setup deliberately merges only its
chosen components. The before/after review now names an existing destination
LoRA retained because the setup omitted it, places the Remove-in-Request
correction above the change list, and hides an inapplicable prompt checkbox.
The synthetic focused test changes a checkpoint while retaining that LoRA;
the dark 1220 × 850 capture at
`.tmp/ui-review/20260926-setup-apply-retained-03/` has no geometry issue.
The advanced exact identities remain disclosed, and merge semantics do not
change. Connected manual and image-derived journeys with an already populated
destination request, plus human novice comprehension, are still open.

The next advanced gap is in the image-derived composer: it can include recorded
resources as a group and selectively keep/adjust recorded LoRAs, but cannot
independently omit a recorded checkpoint, VAE or other supported companion, or
choose an exact registered replacement when the image has no usable model
record. Reuse the manual composer's canonical resource picker and reviewed
per-component semantics inside the same image-derived draft. Omission must
clear related model/hash fields, preserve untouched recorded LoRA precision,
and leave unrelated resources in the destination request intact. Verify
visible-control save/reopen/apply and missing-resource recovery with a
prompt-only novice case and a selective-resource expert case. A setup suggests
reusable traits and settings; it cannot promise identical character, pose,
style or composition in new outputs. This is `UI-06` / `GEN-08` continuation,
not `EDIT-02` execution or new model authority.

**2026-09-26 exact-resource continuation:** the identified checkpoint/VAE
omission and registered-replacement gap is now connected through the existing
image-derived editor. One optional disclosure lists exact recorded components
and offers the same registered model/LoRA/VAE picker used by the manual composer;
the novice saved-text route remains collapsed. Choosing a new checkpoint
unchecks the recorded one. An explicit changed selection saves version-3
selected-component merge semantics, so an omitted source checkpoint, model hash
or VAE cannot leak into the setup and a LoRA-only setup retains the destination
checkpoint. Legacy image setups and untouched recorded choices keep their
previous read path. A six-variant real-shell synthetic journey passes through
Dataset selection, visible exact picker, named save, saved-setup reopen, reviewed
apply and separately saved draft. The expert variant's ten ordered dark 1080p
captures at `.tmp/ui-review/20260926-image-resource-02/` have zero geometry
issues; source sidecar bytes are unchanged and no generator is probed. Focused
recipe and composer tests pass. This does not qualify real model execution,
compatibility across families, Ingest entry, unavailable registered-resource
recovery on this new route, light theme, suggestion relevance or human
comprehension. Image-derived per-setting editing and finishing choices still
need a separate design decision; the manual setup composer offers selected
size/sampling settings already.

**2026-09-26 reviewed-text part continuation:** the selected-image editor now
lets a user highlight one reviewed saved Tag or Description, edit a copy down
to the desired detail, and label it character, scene, pose/action, style or
unclassified. The source text is unchanged; using the copy turns off its
whole-string choice to prevent accidental duplicate prompt text. Cancel or a
declined replacement leaves the authored part and source selection intact.
The synthetic Dataset route checks visible selection/edit/review, one retained
exact LoRA, canonical save and separate-draft apply/readback without changing
the source sidecar or probing a generator. Ten ordered dark captures at
`.tmp/ui-review/20260926-saved-text-part-02/` report zero geometry issues.
This is selected instruction reuse, not automatic semantic extraction or a
promise of identity/pose fidelity. Installed-model behavior,
light theme and first-time comprehension remain open.

**2026-09-26 Ingest-origin preset continuation:** the same reusable setup now
has a connected synthetic route from Ingest's actual ribbon Scan Again and the
populated preparation-stage tab through inspected-image **Create Generation
Setup from Image**, edited saved text, exact retained LoRA, named save, saved
setup review, and a separate saved Generate draft. The source sidecar remains
byte-identical and no generator is probed. The pass exposed stale Generate
copy saying “Choose a main model” after the setup had already supplied an
exact checkpoint. Applying any setup now clears old trigger chips and says a
main model is recorded, while requiring a separate registered-requirements and
generator-readiness check; a prompt-only setup still asks for a main model.
Ten dark 1080p captures at `.tmp/ui-review/20260926-ingest-preset-route-03/`
have zero geometry findings; the Ingest entry and applied draft were visually
inspected against the Dataset/Generate patterns. Real installed-model use,
changed-image recovery from Ingest, light theme and human comprehension remain
unverified; keep the journey partial.

**2026-09-26 image-setup disclosure continuation:** The Ingest-origin editor
now starts without an empty exact-settings control. **Show Exact Proposed
Settings** appears only after **Review Proposed Setup** has built a proposal;
changing a choice hides stale detail until the next review. The optional
analysis entry says **Suggest Prompt Parts…** and its accessibility description
clarifies that opening it does not start analysis. The full eight-variant
synthetic journey and 16 focused dialog checks pass. Ten ordered dark 1080p
captures at `.tmp/ui-review/20260926-image-setup-disclosure-01/` report no
geometry issues; start, reviewed choice and exact-detail states were inspected.
This reduces default density without removing expert evidence or changing
analysis, save or generation authority. First-time comprehension, light theme
and real installed-model behavior remain open.

**Image-context continuation:** the earlier `02_setup_start.png` capture showed
recorded settings, saved text and suggestion controls without the selected
image, which was covered by the modal. A protected, labeled, bounded source
preview now stays in the composer while the user chooses what to reuse. It
loads in background work, uses the shared content-safety view, refuses stale
source identity and never enters the saved setup. A focused synthetic test
proves the blur remains in place, and the connected image-to-setup-to-new-draft
route passes with eight dark supported-1080p captures and zero geometry issues
in `.tmp/ui-review/20260926-preset-source-preview-01/`. The source is now
visible but recorded settings still precede the optional preservation goals;
the next usability slice should lead with what to retain and whether to ask
for uncertain suggestions while leaving exact model/LoRA and sampling controls
one disclosure away. Real-image relevance, light theme, keyboard and human
comprehension remain open.

**2026-09-26 Rules AI-prerequisite return:** An image-analysis preset could name
missing Tag/Description models but could not take a new user to the matching
Setup controls or back to the pending policy. A contextual **Choose AI Models…**
action now appears only while readiness is missing. It opens the responsible
Setup analysis tab with **Return to AI Defaults**; the normal Setup leave guard
keeps both contexts on Cancel. Returning recomputes readiness and the preset
comparison without staging, saving or running the Rules policy. A real-shell
synthetic route deliberately stages and saves after returning, with file
readback; four dark 1080p captures at
`.tmp/ui-review/20260926-rules-ai-setup-05/` are geometry-clean and visually
inspected against other Setup returns. Product fit: one Rules policy owner and
one Setup model owner, preserving drafts and explicit save authority. Actual
model acquisition/execution, light theme and first-time comprehension remain
open; the new journey stays partial.

The same no-capture shell test then edits and saves an expert Tag threshold
through visible controls. Combining four geometry captures with that later
edit made the Qt process stall after pytest printed its pass; geometry capture
and the continuing edit now run separately and both exit successfully. The
inspection-sensitive lifetime boundary is not claimed fixed or a production
crash.

Verification follow-up: the full `tests/test_automation_behavior.py` module
initially reported seven failures because its Dataset/Ingest fixtures lacked
federated configured roots or a chosen incoming folder. The test-only fixtures
now supply synthetic rooted/populated states without weakening either page's
real empty-state guards. The module plus two existing Dataset no-library/empty
entry checks pass together (`45 passed`). This repairs verification coverage,
not a claimed production UI defect or live-library result.

**Next image-suggestion boundary:** the existing AI interrogation batch path
calls `_consume_analysis` after inference, including when `auto_merge=False`,
so that switch does not make it proposal-only. An optional Suggest from Image
must use a separately scoped, read-only local backend call and in-memory
proposals with explicit start/cancel/review. It must recheck the selected source
and keep late or failed results from changing the setup. JoyCaption can accept
a custom prompt, but the current Florence-2 backend uses a fixed detailed-
caption task; neither free-form answer should be silently classified into
character, scene, pose or style. Unclassified text can remain editable as an
unassigned proposal. No model/LoRA identity may be inferred from pixels, and
manual/recorded setup creation must remain usable when local analysis is absent.

The same 2026-09-25 pass removed redundant empty-workspace chrome: Dataset's
no-library state now has only the shared panel heading, explanation and Choose
Libraries action; Training hides its zero-page pager, unused scope line and
disabled Prepare action when no saved work exists. The novice next action is
unchanged and existing package/recovery access remains separate. Forty focused
Dataset/Training tests pass; fresh nine-section dark supported-1080p captures
at `.tmp/ui-review/20260925-preset-empty-state-final-02/` report zero geometry
issues, and the two affected screenshots were inspected. The connected
Training-to-Dataset route passed in a combined run, but its following
first-library test aborted natively; isolated rerun aborted in
`MainWindow._scan_thread_finished`. Neither abort proves the Dataset route,
and fresh connected first-library completion/recovery evidence remains open.

**2026-09-26 scan-lifetime continuation:** the empty-Dataset first-library
entry still aborted natively both alone and after adjacent Qt modules. Source
review found that library-worker and `QThread.finished` callbacks were connected
to undecorated window methods without an explicit receiver-thread delivery, and
the owner released its worker/thread wrappers before Qt's documented thread
cleanup barrier. The window could also close after `isRunning()` became false
but before its queued completion callback ran; synthetic teardown could delete
a window whose close was deferred. The correction queues decorated owner slots
onto the UI thread, waits non-blockingly for thread cleanup before retiring the
owner, retains a closing window until the callback settles, and makes synthetic
teardown wait for accepted close rather than force-delete active work. Focused
regressions pass; the formerly crashing empty entry passes alone and after the
Qt support/Setup module sequence, and a Training-to-Dataset entry followed by
it passes in one process. The opt-in Dashboard-to-import/move-to-saved-Dataset
route passes with eight fresh dark 1080p captures at
`.tmp/ui-review/20260926-first-library-lifetime-01/`, all geometry-clean.
The nine-page shell smoke at `.tmp/ui-review/20260926-scan-lifetime-smoke-01/`
also reports zero geometry issues. This is strong bounded evidence for the
lifetime fix, not native-stack proof of the historical heap failure or live
library/shutdown acceptance; keep the journey partial.

**2026-09-26 first-library clarity continuation:** the retained Add Images
reason, exact Retry, and optional Ingest-folder correction now share one inline
recovery panel below the normal Add Images command. It appears only for a
retained request; admitting a fresh preview clears it. This avoids relying on
the collapsed shared footer to explain the action and keeps ordinary scan and
import controls unchanged. Ingest and Dataset now say **Batch selection:
none/N**, distinguishing marked batch scope from the image open for inspection;
the Dataset handoff does not silently mark that image. Focused tests and the
connected synthetic Dashboard-to-Dataset route pass. Eight fresh dark 1920 ×
1080 states at `.tmp/ui-review/20260926-first-library-inline-final-01/` report
no geometry issues; the blocked retry and Dataset result were inspected.
Missing-folder and busy retry routes pass through visible controls. This is
bounded workflow evidence, not human comprehension, live-library or light-theme
acceptance; keep `UI-06` open.

The Generate main-model picker now gives a specific next action when a selected
registered file no longer verifies. A typed unavailable-location result leaves
the pending declaration and current request unchanged and shows Locate Exact
Copy beside short guidance; technical failure detail remains in the status
footer. The same guarded repair opens at an available recorded folder, and a
cancel returns to the pending choice. A real-shell synthetic route cancels once,
chooses and approves an exact matching file, then deliberately uses the model
again and reads back its saved registry location and request identity. Seven
ordered dark 1080p-safe captures in
`.tmp/ui-review/20260925-model-missing-return-02/` report zero geometry issues.
This does not qualify a live model, adapter readiness, light-theme behavior or
first-time human comprehension. Other registry/protected/managed failures do
not enter exact-file repair.

These are layout/component observations, **not** proof that a new or experienced
user can finish a real task. The capture harness selects pages directly.
Neither a live library, Local Only material, actual model execution, nor a
user-comprehension test was inspected. No conclusion below treats a blank
synthetic gallery as a production data failure.

After the Dataset correction, `tests/test_dataset_search_projection.py`
passed (`43 passed`) and the isolated final nine-page capture in
`.tmp/ui-review/20260923-dataset-empty-final2/report.json` reported zero
geometry issues. Its Dataset image was inspected: the search retry and
pending-results copy are gone when no library is open, and the gallery points
to the visible Dashboard action. This verifies that synthetic first-use state,
not loaded-library behavior or a complete user journey.

A fresh focused Models registration capture at commit `baafb180` is retained
in `.tmp/ui-review/20260923-model-registration/report.json` (seven states,
zero reported geometry issues). It confirms the empty registry, unassigned and
mixed-assignment file review, progress, result, and held-container layouts.
The harness still opens the dialog and changes several states through private
helpers/direct tab selection, so these states remain component evidence only.

## Ranked work to do

Models interrupted Fast-copy recovery is a bounded P1 correction under `MOD-01` / `UI-06`: Storage now names retained operations and opens Recovery directly. The default review separates completed/remaining/protected work from optional exact receipts and paths; resumption remains explicit. A real Setup-entry synthetic route cancels, reopens, reviews, resumes, reads back the saved receipt and Fast copy, then returns with selection and pending notes intact. Seven dark 1920 × 1080 captures in `.tmp/ui-review/20260924-model-cache-recovery-04/` report no geometry issues. Multiple held operations, cleanup interruption, light theme, and human comprehension remain open.

| Priority | Surface and observed problem | Action and completion evidence | Owner / disposition |
| --- | --- | --- | --- |
| P1 | **Models:** the populated Local Models view formerly started with ribbon commands, view/order/folder controls, cards and detail tabs before asking the user's goal. The approved Start section now offers **add existing**, **choose for a task**, **manage storage**, and direct Browse; an Add choice reveals file/folder/SwarmUI paths. Task-specific entries bypass Start. The populated Browse follow-up now puts view/order/folder controls behind one disclosure and shows a direct clear action whenever a collapsed folder filter is active. | The real Setup Start > Add cancel > Browse > customize > folder > clear route passes synthetically in both themes with ten geometry-clean supported-1080p captures. Verify human novice/expert comprehension, live-library responsiveness and remaining busy/error/folder/SwarmUI recovery before claiming the overall redesign complete. Keep the browser and registry as the same authority. | `MOD-01` / `UI-06`; **bounded populated Start and Browse hierarchy implemented, acceptance still open**. Retain the detailed findings in the earlier audit. |
| P2 | **Models Browse:** the unselected pane showed empty Notes fields and repeated collection counts above the cards. | The populated Browse view now asks the user to select a model, shows one count/page-range row, and retains the folder-limit warning. A selected model restores Notes and origins. The Setup-entry advanced folder/recovery route passes in both themes with twelve geometry-clean captures at `.tmp/ui-review/20260928-models-detail-dark-02/` and `.tmp/ui-review/20260928-models-detail-light-02/`. Human comprehension and live-library responsiveness remain open. | `MOD-01` / `UI-06`; **bounded presentation correction implemented synthetically**. |
| P1 | **Models, empty and bulk review:** the fresh empty registry previously had a large blank browser; its in-body file/folder/SwarmUI entry is now clearer. A paged exact-scope confirmation now shows every checked file's type/family, filter/page counts, held exclusions and effect before registration or collection. Detection and folder-tuning controls now sit behind a named disclosure; checked choices, declarations, recovery and final action remain visible. | Verify the disclosed expert route with real-entry captures and stale-file recovery. Continue the larger goal-led Models layout review without hiding required corrective actions. | `MOD-01`; **exact-scope review and first progressive disclosure implemented; broader layout remains**. |
| P1 | **Real workflow evidence:** single-file, manual-folder and SwarmUI Setup-entry Models journeys prove visible selection, exact-file confirmation, registration and saved readback with synthetic files. The disclosed Video/Wan route exercises source-change refusal, rereview and verified relocation. Continue Saved Import lists bounded receipt summaries instead of requiring a hash-named `plan.json`; per-step recorded states distinguish completion from work not yet run. A third Setup route visibly Stops after registration, closes, reopens through Models Start and the picker, inspects unchanged remaining consequences, and Resumes the move without repeating registration. A fourth route visibly cancels, then completes an exact mixed SDXL/Wan choice split, assigns separate media and verifies both saved destinations. Five novice, nine completed advanced, ten interrupted advanced, ten mixed-choice and five folder-held 1080p-safe captures report no geometry issues. The folder-held route uses the visible hold reason, excludes a changed file, registers the unchanged subset and returns to the retained remainder. Preference repair remains separately proven through Folder Locations. | Complete novice/expert comprehension before acceptance. Keep selector-return and combined-import selected-file change recovery separate. | `MOD-01` / `UI-06`; **novice and advanced routes implemented synthetically; human acceptance open**, no live model use. |
| P1 | **Unconnected SwarmUI import:** the import's empty state told new users to find Setup through a prose path, but offered no way back to the retained import after enrollment. | A visible Connect or Review SwarmUI Setup action now opens the canonical connection controls and shows Return to Model Import there. Return restores the same unsaved import and choices, invalidates stale source/review, and requires a deliberate Read Source / Folders. A real-Setup synthetic route begins with a failed read, makes a simulated source available while in Setup, returns, chooses the recorded folder through visible controls, approves registration and reads back the saved result. Eight ordered dark 1080p-safe captures in `.tmp/ui-review/20260925-models-setup-return-01/in_place_from_unenrolled/` show no geometry issues. | The connection itself was simulated, not performed with a live SwarmUI installation; test actual enrollment/connection, light theme, keyboard/long-label states and novice/expert comprehension before acceptance. Keep optional Setup preference changes explicit when returning. | `MOD-01` / `UI-06`; **dead-end corrected synthetically, acceptance open**. |
| P1 | **Manual-folder organization handoff:** direct folder registration previously ended at the saved model browser while optional organization lived in Storage, leaving new users without a next step or a clear preference setup path. The Setup route also exposed a picker-return button when no picker existed. | Local Models offers one contextual next action for the last exact registered batch: set missing Folder Locations for those families, then open the existing separate exact-source/type/family/media/destination move review; an unrelated family destination does not count as ready. No move occurs on registration or preview. A connected synthetic Setup route registers mixed LoRA/SDXL and VAE/Anima choices, leaves a third file unselected, saves preferences, previews and cancels, then reopens and explicitly moves two checked files. It reads back two completed receipts, exact destination bytes/registry locations, the return result and a fresh Setup reopen. Partial moves retain the organization prompt instead of claiming all complete. Nine original dark and nine later light supported-1080p captures have no geometry issues. After a fully completed move, the terminal review hides inapplicable move controls and names Done — Back to Models; 16 focused UI tests pass. The prior post-marker capture-process linger was test teardown waiting on a pending Setup confirmation; explicit synthetic-draft discard now gives a clean focused pytest exit. Live-folder use and human comprehension remain open. Picker-return is hidden on direct Setup entry. | `MOD-01` / `UI-06`; **connected synthetic completion verified; workflow acceptance partial**. |
| P1 | **Fast storage cleanup:** the management entry opened a raw receipt table without a goal-led safe recommendation, and cleanup results reused preparation language that obscured reclaimed space and retained originals. | Cleanup now asks how much Fast space to free, recommends only known least-used, independently verified receipt-owned copies, and shows protected counts before one explicit Delete action. Individual choices, exclusion reasons, paths and policy/pin context remain disclosed. Synthetic Setup routes cover advanced inspection and restoration, normal saved removal, one-of-two interruption, exact recorded recovery, unchanged protected copies and Archive originals, and return/reopen. Nine ordinary and eleven interrupted dark captures have no cache-dialog geometry issues. Unknown/disabled/compacted usage yields no recommendation; no policy is auto-enabled. Light theme, larger inventory, live-model and human comprehension remain open. | `MOD-01` / `UI-06`; **connected synthetic cleanup/recovery verified; journey partial**. |
| P2 | **Models Local Models width drift:** a fresh reopened populated browser grew to 2045 px during the Fast-cleanup route despite the 1920-px capture request; its ribbon exposed too many same-level commands before overflow. A zero-issue geometry report did not catch the oversized top-level window. | The shared command row no longer sets parent width from all commands; Models shows three primary Local actions, keeps Fast management visible in Storage, and places supporting actions in More Commands and Find Commands. Both connected dark routes now fit the fresh reopened browse in 1920x1080 with no reported geometry issues, and a visible click opens and dispatches an overflow command. Selected model/notes remain in the same layout. Light theme, long labels and broader inventory remain open. | `UI-06` / Models command layout; **dark 1080p width/density corrected, broader acceptance open**. |
| P1 | **Models import organization:** combined import formerly treated every organized/Fast resource as Images, lacked early destination readiness, and opened with empty review tables plus a competing download action. Editing media on the first of two choices also silently selected the last choice; a reproducible UI test confirmed it. | Explicit Images/Video choice, matching saved destination readiness, compact start, disclosed extras and retained row selection are implemented. After plan review the optional controls collapse to give exact source/destination consequences space; real Setup routes verify stale-source refusal, fresh review, saved move and interrupted recovery. A visible split action now turns one mixed image/video review into exact disjoint choices without rescan, with each media/destination chosen separately; cancellation leaves the original intact. Continue human comprehension and broader variants. | `MOD-01` / `UI-06`; **primary safety and layout correction implemented; full acceptance open**. |
| P1 | **Generate model-picker return:** the picker could open Models and register a file, but returning did not highlight the exact added model. The real shell path then raised on an instance-level accepted-result enum before applying even a verified choice. | A contextual return action now carries only the exact registry identity back, highlights one eligible declaration, requires explicit Use and re-verifies bytes. Multiple declarations and wrong roles are not guessed. Generate's result comparison is corrected. The connected Generate route reads back the saved registry and selected request; six ordered dark 1080p captures have zero geometry issues. Complete human comprehension and the remaining broader Models journeys. | `MOD-01` / `GEN-08` / `UI-06`; **connected synthetic correction verified; acceptance open**. |
| P1 | **Generate required-resource review previously had no return to its originating recommendation:** Recommended Setup opened Required Model Resources without a reviewed-choice callback; the child offered only “Back to Models.” | A contextual **Use Choices in Recommendation** action now returns only explicitly chosen registered identities after current registry/profile checks; ordinary Back discards them, and known failed-file evidence disables return. “Not chosen” distinguishes an unselected location from an unavailable file. A real Generate-entry Anima route carries the exact selected main location into review, chooses text encoder and VAE, refuses return after a changed VAE fails visible Recheck, then accepts restored exact bytes after a second Recheck. Both bindings return pending; unsupported generation remains blocked and Cancel preserves the original prompt/main model. Nine dark 1080p-safe captures in .tmp/ui-review/20260925-generate-companion-recheck-02/anima/ report no geometry issues. A separate SDXL route applies an applicable recommendation and reads back its saved request. Dark 1080p captures are geometry-clean. **Still needed:** one applicable companion-set apply/save route, other recipe restoration and human comprehension. | `MOD-01` / `GEN-05` / `UI-06`; **dead-end correction connected synthetically; overall journey partial**. |
| P2 | **Generate selected-model readability:** after the verified return, Request and its workflow summary said only “Registered Checkpoint,” even though the picker showed `first-checkpoint.safetensors`. With multiple saved candidates, a newcomer could not confirm the chosen file from the ordinary Request view. | Request, workflow summary and Review now show a sanitized custom display name or file basename, saved with the draft and keyed to exact resource ID/role/family. The generator's executable model name, resource identity and preflight are unchanged; a path-like display name is rejected. The real Generate → Models → Use route and saved-draft round trip pass with a fresh dark 1080p-safe capture. Verify multiple-candidate and long-label human comprehension, plus light theme, at acceptance. | `GEN-08` / `UI-06`; **bounded synthetic correction verified; human acceptance open**. |
| P2 | **Saved Generate draft list could misstate model state:** `core/generation_saved_work.py` built a draft summary from `request.model` alone. An exact checkpoint deliberately leaves that executable name empty, so the browser said “Model not chosen” while Request and Review showed its saved checkpoint. | The browser now reads the saved exact checkpoint identity and path-free label, with truthful “Checkpoint selected” or “Model reference needs review” fallbacks. Browsing remains bounded and independent of registry/file reads. A real Generate route applies SDXL guidance, saves a named file, deliberately edits the prompt for a separate managed autosave, closes, selects its exact checkpoint in **Resume Image Draft**, and reads back the model and changed prompt. Dark 1080p browser and reopened-Request captures are geometry-clean. **Still needed:** human comprehension and changed-file recovery. | `GEN-08` / `UI-06`; **connected synthetic correction verified; broader journey open**. |
| P2 | **Recommended Setup could lose readable model labels or a distinct role:** `GenerationDialog.apply_model_guidance` formerly rebuilt chosen resources with generic execution-safe names and removed any prior resource with the same ID, even if its role differed. | Guidance now retains path-free labels keyed by exact ID/role/family and replaces only the intended role. A focused dual-role synthetic case proves checkpoint and LoRA with one identity remain distinct and readable after save/reopen; the real SDXL route retains the main label after applying guidance. Keep unusual family/role combinations and missing-companion recovery in the broader journey. | `MOD-01` / `GEN-05` / `UI-06`; **bounded correction verified; broader journey open**. |
| P2 | **Recommended Setup default was dense:** the real Generate-entry capture showed a raw hash, companion inventory, manual slot/identity controls and five technical tabs before a recommendation. The initial footer also incorrectly said “Use for External Training.” | The locked Generate entry now starts with the goal, readable selected model, target, priority and **Review Recommendation**; raw identity, companion controls and technical tabs open through one **Customize Model Set and Details** control over the same pending draft. Required Resources stays directly visible only when the selected profile has requirements. The footer names the Generate action before preview, and knowledge-update recovery opens its hidden Sources tab. SDXL apply/save and Anima companion-return/cancel routes exercise collapsed and expanded views; dark 1080p captures are geometry-clean. **Still needed:** human comprehension, light/long-label review, and a complete applicable companion-set generation route. | `UI-06` / `MOD-02` / `GEN-08`; **bounded Generate layout corrected; broader journey open**. |
| P1 | **Generate saved-work returns:** saved-draft reopen, reusable setup save/apply, saved alternatives reopen, and Models' ambiguous model-to-Generate handoff compared accepted results through Qt dialog instances. Current PySide6 does not expose that enum on instances, so a confirmed user choice could raise before continuation. | `QDialog.Accepted` gates and focused accepted/cancelled checks are in place. A real-entry synthetic Start New → Save Draft As → Close → Start New → Open Draft route uses visible file dialogs and confirms saved-prompt readback. The connected reusable-setup route saves an exact registered checkpoint, cancels once, then applies with optional prompts and saved readback; a compact review discloses exact identities on demand. Alternatives now reopen the saved group, visibly create a separate draft from a selected candidate, and save/reopen that draft without changing the group or original request or inheriting readiness. Dark 1080p-safe captures have no geometry issues. Continue actual candidate execution/results and stale-file recovery; do not conflate managed Resume with chosen-file Open Draft. | `GEN-08` / `UI-06`; **draft, reusable-setup and alternatives-to-draft returns connected synthetically; execution, stale-file recovery and acceptance open**. |
| P1 | **Combined import selected-file recovery:** a selected model file can change after collection or after a saved approval. The former had no direct exact-choice correction; the latter must not discard completed receipts. | The unapproved plan now has Review Selected Files: explicit recheck, held reason, unchanged-subset selection, retained unrelated choices, stale-review invalidation and fresh combined approval. A real Setup-entry synthetic unsaved route has eight 1080p-safe captures; a component test preserves a second choice. Saved direct registrations plus exact leaf organization moves now prove the completed prefix before offering Review Selected Saved Files, allow only a nonempty unchanged subset of a wholly unstarted step, remove precisely excluded files' moves, retain other IDs/destinations, require a separately approved revision, and resume without repeating the prefix in focused Qt/core tests. A second real Setup-entry route opens the saved hold, rechecks/excludes one changed Video/Wan file, approves the reduced plan and reads back the surviving move; ten dark 1080p-safe captures show no geometry issues. **Still needed:** broader dependency-aware correction with qualified/cleanup Fast work, acquisition, companion checks or started/dependent folder sharing; human comprehension. Refuse unsafe edits until consequences and receipts can be rebuilt. | `MOD-01` / `UI-06`; **bounded direct-move correction connected synthetically; broader dependency recovery and acceptance open**. |
| P2 | **Models import exact-details density:** the saved-hold and revised-plan 1080p captures devoted most of the dialog to hashes, paths and receipts even while the next action sat below them. | A short selected-step consequence summary now stays visible; the shared **Show Exact Files and Consequences** disclosure retains complete selectable paths, identities, destinations and receipts. The normal window is shorter, saved plan reopen collapses detail, step changes retain expert expansion, and proposed Fast cleanup automatically opens exact victims. The expert Setup route explicitly opens details before inspecting destinations. Five novice and eleven saved-recovery dark 1080p-safe captures report no geometry issues; keyboard opening is tested. **Still needed:** human comprehension, light theme and long-label assessment. | `MOD-01` / `UI-06`; **novice/expert density correction connected synthetically; acceptance open**. |
| P1 | **First-library completion:** the uninstrumented synthetic Dashboard → Add Images → review → move → Dataset route previously aborted natively while the active window received library completion. Its `QTest.qWait()`-only loop could starve Python workers, and teardown could delete Dataset widgets before a derived-status callback finished. A minimal Python yield and exact Dataset-idle wait let the full route pass alone and alongside its retry/cancel sibling without tracing. Six dark-theme 1080p-safe captures show start, blocked retry, import/move decisions, expert destination detail and saved Dataset result. Move review now describes skipped organization details and Local Only readiness without calling the local result “Ready to share.” An admitted Add Images preview failure formerly discarded the selected paths; the new real-entry route retains them, exposes visible Retry, completes a fresh exact-path preview and cancels without writes. Four additional 1080p-safe captures have no geometry issues. A missing destination now retains the selection and leads through visible folder correction to a fresh preview. A late cancelled/closing Add Images or Move preview no longer opens approval or error prompts; Move places its fresh retry by the action. An opt-in real-shell route cancels a valid in-flight Move preview, retains the exact image, retries and reaches Dataset; seven dark 1080p captures have no geometry issues. A separate held-preview real-shell close waits for draining, shows no review and leaves synthetic files unchanged; four dark 1080p captures have no geometry issues. This strongly implicates fixture timing for the earlier native abort, but no native C stack proves its sole cause. | Keep the full route opt-in while measuring repeatability; do not claim a production lifecycle fix from test-pump changes. The held-preview close branch is connected, while broader shutdown timing remains open. Complete interrupted **transfer application** recovery, broader expert correction and human comprehension; compare light theme at the eventual acceptance gate. | `UI-06` first-library journey; **late preview cancellation, fresh retry and bounded deferred close connected synthetically; full acceptance open**. |
| P2 | **Exact import/move paths:** first-library 1080p captures showed long source and destination paths truncated in the Add Images and Move tables, with no visible cue to inspect complete file-family mappings. The Move header names the library root, which need not be the planned file path. | A shared **Show Exact Paths** disclosure now reads the selected plan row's complete source/destination family, including sidecars and renamed files. It is collapsed by default, selectable, keyboard-operable and tracks page/row/action changes. Focused tests and the connected synthetic first-library route inspect the paths before Apply; fresh dark-theme captures show no geometry issues. Keep human comprehension and light-theme review for acceptance. | `UI-06` / Ingest Move preview; **bounded correction verified synthetically**, no authority change. |
| P2 | **Dataset, no library:** the earlier synthetic state showed contradictory search retry and pending-gallery copy while no library was open, and referred to a footer action that did not exist. Current `DatasetPage` gives missing library authority precedence: one **No image libraries loaded** panel offers **Choose Libraries…** while search activity, gallery and inspector are hidden. The focused no-library-to-empty-library test passes, and the fresh dark synthetic shell capture at `.tmp/ui-review/20260928-tag-first-entry-dark-02/1080p_dataset.png` shows the single visible next action without the old contradiction. | Keep no-library, checking, unavailable, empty-library and filtered-empty states distinct as Dataset evolves. The existing connected first-library journey covers the chooser through saved image review; human comprehension, light theme and live-library behavior remain open. | `UI-06` / Dataset; **earlier contradiction corrected in current source, synthetic state verified; acceptance open**. |
| P2 | **Dataset, loaded-library search recovery:** a failed, stopped or changed-scope search previously offered only “Press Enter in Search,” while old gallery cards could still read as current matches. The same Search and Filters area now shows a contextual **Retry Search** with a plain-language previous-results warning; the gallery labels held results as previous rather than matching. Retry preserves the current query, stage, detail filters, library scope and selection, while successful results remove the warning. It is suppressed during active search/status work, no-library, checking and unavailable-library states; **Refresh Libraries** remains a different action. | The real-shell synthetic selected-image route fails a search once, clicks Retry Search, verifies the same image/query/stage, then completes an unmatched-search recovery and saved description readback. Ten dark and ten light supported-1080p captures at `.tmp/ui-review/20260928-dataset-retry-dark-05/` and `.tmp/ui-review/20260928-dataset-retry-light-03/` report no geometry issues. Keep broader cancellation/stale-scope and large-library responsiveness, keyboard comprehension and live-library acceptance open; an earlier capture-only stall was an overbroad test wait for unrelated inspector work, corrected to wait on the search task. | `UI-06` / Dataset; **visible retry and honest held results connected synthetically, broader acceptance open**. |
| P2 | **Ingest, configured but empty:** the status claimed first import runs automatically when images appear, while the central instruction required “Scan Again”; **Add Images…** was hidden on the Import tab while Home showed only the retry action. Source verification found one first-visit/folder-change scan, not a watcher for later arrivals. | Home now leads with the existing **Add Images…** menu, then **Scan Again** for files placed externally; the empty count and guidance no longer conflict. No-folder guidance stays distinct. After a successful empty scan, zero-result filters and the unselected summary are suppressed; they return with images or an attention state. Verify the connected add/review/save/recovery journey before acceptance. | Ingest; **empty-state presentation corrected; journey open**. |
| P2 | **Rules & Automation default:** the approved goal chooser scopes captions, incoming screening and conflict inventories; behavior opens existing settings, and Browse All Rules keeps the expert inventory one click away. Hidden selections cannot be edited/deleted. Guided screening retains its exact editor draft and visible footer error after a failed verified save and refuses a changed rule. A separate `BUG-295` review found destructive delete-before-add ordering in non-screening rule-type edits. | The page-level test and real-shell synthetic continuation now cancel an edit, refuse a stale save with retained draft, reopen the current record and save deliberately. Non-screening same-authority modern edits now use a verified in-place write; cross-authority conversions and missing companion Tags are held before any write with the draft open. Changing an existing rule's type shows the limitation inline before Save. Fourteen dark-theme captures, including the advanced notice and hold, report no geometry issues. A durable two-store conversion remains required. Verify light-theme, migration/recovery, and novice/expert comprehension; do not describe image-batch Undo as rule-edit undo. | `UI-06` / `BUG-295`; **guided screening connected, dangerous conversion contained, full support and acceptance open**. |
| P1 | **Rules legacy-list rename:** editing list A to the name of list B previously bypassed the Add-only duplicate check and the verified writer replaced B while removing A. Two sequential input dialogs also discarded both proposed fields when a save failed. This affects old wildcard matching, not Tag identity. | The repository now refuses occupied names across built-in, user and override layers, including case-equivalent names and empty overrides, before mutation. A retained name/value editor presents collision and stale-file failures beside Save, keeps the draft, discloses exact current rule scope on request, and reselects a verified saved result. A changed original source refuses retry. A real-shell synthetic route cancels, collides, retries after an unrelated concurrent save and reopens exact saved data; seven dark 1080p captures in `.tmp/ui-review/20260925-rules-value-edit-03/` report no geometry issue. Do not imply consumer rules were renamed or legacy strings migrated to Tags. | `UI-06` / `AUT-03` legacy compatibility; **bounded overwrite prevention and retry connected synthetically; light theme and comprehension open**. |
| P2 | **All sections:** the journey manifest now includes Models, first-library review, Generate, Training, Review Center and a direct Rules goal, but most connected cross-section paths remain unproven. Default screenshots are easy to mistake for workflow proof. | Continue real-entry contracts for Dataset, Tag Encyclopedia and Setup. Review Center now has a synthetic single-question save/failure/retry/history path; its advanced alias/shared choices and human acceptance remain open. Show novice and expert routes over the same authority. Use the nine-page shell as a layout baseline, not passing journey evidence. | UI review process; **contract expanded, connected runners and acceptance open**. |
| P2 | **Tag Encyclopedia first entry:** the fast UI-test shell formerly opened on arbitrary Apparel with 60 direct Tags and an empty examples panel; ordinary deferred construction already avoided that selection but showed a sparse **Choose a category** inspector. The two paths now agree on an unselected, goal-led inspector: **Find a Tag** focuses the existing search, **Browse Categories** focuses the existing tree, and category-specific chips, actions and examples stay hidden until selection. No second search, taxonomy or save path was added. The fresh nine-page dark shell at `.tmp/ui-review/20260928-tag-first-entry-dark-02/` has zero reported geometry issues; standalone prepared dark/light 1920 × 1040 captures at `.tmp/ui-review/20260928-tag-prepared-themes-02/` were visually inspected. Six focused first-entry/search/history checks and both connected Tag/category journeys pass. | Preserve selected search/category context on return; inspect an ordinary deferred *main-shell* capture when its focused runner exists. The general visual runner cannot simply switch to deferred preparation because it expects Review Center to be constructed immediately. Obtain novice/expert comprehension and broader keyboard/large-library review before acceptance; the synthetic captures are not proof of live-library clarity. | `UX-01` / `UI-06`; **bounded novice entry implemented synthetically, human acceptance open**. |
| P2 | **Generate first request:** the explicit **Start New Image** path previously opened old-job history instead of keeping the new request in focus. The Request also placed a large optional Tag/preset/regions helper panel above Intent, Goal and prompts. New requests also displayed the hard-coded default local endpoint even after Setup had saved a different one; the read-only field made a Setup detour necessary. | Explicit new requests stay on Request; optional helpers sit below the core fields behind one disclosure. The enrolled loopback endpoint now seeds a new request without a probe or launch, and invalid saved metadata gives a Setup blocker before Check Generator. Exact endpoint detail remains disclosed. A synthetic real-shell route saves the prompt, deliberately opens Results history, and returns to the same draft; a synthetic nondefault endpoint is visible on Readiness. The 29-state 1080p runner reports no geometry issues. Complete model recommendation/readiness, advanced exact-setting, changed-resource recovery and comprehension evidence before accepting the full journey. | `GEN-08` / `UI-06`; **bounded entry and connection correction implemented**, no execution qualification implied. |

**2026-09-25 Ingest correction and optional review:** The completed-image
Summary now keeps exact-image **Edit Image Data…** visible, while ordinary
library movement leaves human-review status unset. The obsolete whole-image
**Mark Reviewed** control is no longer offered in ordinary Ingest or Dataset
readiness; existing saved status remains provenance. Any future external-sharing
attestation must be decided in that explicit workflow. The connected Dashboard →
Ingest → Dataset route and focused three-state inspector capture are dark-theme
geometry-clean. The adjacent single-image import shortcut was redundant once
the same image had an exact inspector edit action: **Review Added Images (1)…**
now yields to that action while the inspector is open. It returns if the
inspector closes or another image is selected; multi-image import review stays
available as its distinct exact-batch route. A refreshed connected route and
eight dark 1080p captures verify the one-image state and that moving it clears
the now-stale latest-import shortcut. Do not remove the saved review-status
authority or weaken external-sharing checks without a separate policy decision.

**2026-09-25 whole-image review action retirement:** The same first-library
route now reaches exact-image correction and Dataset without a review-status
control. Eight fresh dark captures under
`.tmp/ui-review/20260925-no-whole-review-01/` report no geometry issues;
Ingest's selected-image Summary shows one correction action and Move to…, and
Dataset retains the selected image with its facts. Review Center's two
remaining **Mark Reviewed** labels referred only to completing an exact queue
question, not to whole-image status. They now read
**Complete Question**, with explicit scope in the selected-question guidance and
accessible descriptions. The legacy projection preview still changes no image,
caption, or rule authority when completed; its separate rejection remains a
different recorded decision. Legacy completion/rejection now keeps the
question visible and explains that completion is unconfirmed after a failed
status write, or reloads if the question changed. The focused synthetic
decision-panel captures in
`.tmp/ui-review/20260925-review-label-components-03/` show readable dark-theme
labels and consequences. A follow-up real-shell route selects both question
types through the visible queue, completes them, reads back both outcomes, and
verifies the exact image sidecar unchanged. Three dark 1,920 x 1,080 captures
under `.tmp/ui-review/20260925-review-question-shell-05/` pass window geometry
inspection with no clipped decision actions. The completed legacy history had
also exposed raw `projection_only_reviewed` and `sdxl_tags` keys; it now names
the queue-only outcome, unchanged authorities, readable before/after preview,
and exact rule identity. Focused tests cover accepted, rejected, and
no-longer-applicable history language. The isolated page fixture grows
to 2,102 pixels because it honors accumulated editor size hints; the main
shell intentionally ignores that page minimum, and the populated integrated
states fit at 1,920. **Recheck Questions…** was not missing: the command has
one visible home on the Review ribbon, and its page source is intentionally
hidden. The earlier attempted full matrix stopped during unrelated Knowledge
states; it is not a full visual gate. A 2026-09-27 evidence-tooling follow-up
made the nine-workspace inventory literal and fail-closed (194 full views; 43
Training views), and corrected stale Category Details, Knowledge group-title,
and Rules goal assumptions in the synthetic full runner. The current Dataset
Generate handoff uses **Use Image Settings…** for selected-image settings and
**Open Generate** for the canonical resumable workspace; the retired two-new-
starts assertion was corrected without changing the product UI. A fresh full
synthetic matrix at `.tmp/ui-review/20260928-full-inventory-validator-05/`
now exits cleanly with 194 expected views, zero reported geometry issues, no
missing or unexpected views, and no exact-inventory validator errors. The
separate nine-page smoke at `.tmp/ui-review/20260927-inventory-smoke-01/`
also passes; 23 earlier focused checks and three Dataset handoff checks pass.
Prior `20260927-full-inventory-validator-01/` through `-03/` and
`20260928-full-inventory-validator-04/` are partial historical evidence, not
separate full passes. This gate is synthetic layout coverage, not human
comprehension or live-library acceptance. The next connected route covers
uncertain post-append and failed pre-append queue writes, visible footer details,
Reload Queue, deliberate retry, expert Reject Suggestion, Disable Rule cancel
and confirm, and saved Completed history. It keeps the image sidecar unchanged,
reads back the disabled rule, removes transient queue diagnostics from the
decision, and suppresses a misleading Reopen after disabling the rule. Ten
ordered dark and light 1,920 x 1,080 captures in
`.tmp/ui-review/20260925-review-question-shell-15-dark/` and
`.tmp/ui-review/20260925-review-question-shell-14-light/` pass geometry
inspection; final captures wait for visible background work to settle. Broad
queue-scale interaction and human comprehension remain open under the
question-completion journey.

The retired Ingest and Dataset whole-image writers had no production callers;
their private handlers and busy guards are removed. Previously saved review
status and exact image-history restoration remain supported as provenance.
The latent non-move sharing preflight remains for compatibility, but its
outdated review-preference wording and attestation path need an explicit
sharing-workflow decision before exposure. This cleanup does not relax that
separate safety policy. Light-theme and human comprehension checks remain open.

**Ingest selection-state correction:** The focused 1080p Summary had said
“Choose Move to…” for an inspected but unselected complete image, even though
the action was disabled. It now asks for that card to be selected first, names
the different-selection case, and immediately changes to the move instruction
when that image is selected. The connected selected-image route passes with
eight dark captures in `.tmp/ui-review/20260925-move-selection-01/`; three
fresh inspector captures under
`.tmp/ui-review/20260925-move-selection-inspector-01/` show the unselected
state without geometry issues. A component test covers all three selection
messages. Light-theme and human comprehension remain open.

**Review Center expert return remains open (`UI-06`):** A synthetic
Completed-history **Edit Saved Tag** route now cancels an unsaved draft, saves
a meaning correction for the exact Other Name target, and reloads canonical
alias authority without changing the historical decision. After the verified
workspace refresh, the same visible route now closes and reopens that exact
Tag with its corrected meaning, canonical Other Name and historical Review
decision intact. The captured route passes three standalone runs and the
four-test connected module; the settled reopened dialog in
`.tmp/ui-review/20260925-review-reentry-settled-01/` has no horizontal
overflow on visual inspection of its image.
The saved-dialog footer now leads with a short successful-save summary; its
existing Show Details control keeps the complete downstream status, without
adding another decision or changing save authority. A connected Other Name
save and expanded-details capture in
`.tmp/ui-review/20260925-review-footer-summary-03/` pass geometry inspection;
the 29 affected Qt tests and nine-view shared-footer smoke also pass. Human
comprehension of the detail affordance remains open.
**Inspection-sensitive native failure remains open:** the earlier crash at
`BoundedSearchableComboBox.clear()` is reproduced when the test runs
`qt_visual_test.inspect(dialog)` on the still-open first Tag dialog before
continuing to re-entry. Identical screenshots without that geometry traversal
allow Discard → Save → Close → Reopen and saved readback to pass. Removing combo
enumeration from the traversal did not fix it; a headers-only traversal shifted
the fault to identity-tree refresh. Alias-chip render suppression, completer
recreation and footer detachment also did not fix it. Do not call this a proven
ordinary-user crash or a production lifecycle fix: wrapper/inspection and
accessibility-adjacent lifetime risk remain unqualified. Keep geometry review
in a separate capture process from this continuing modal route, and retain
human comprehension, light-theme, larger-queue and live-use checks as open.

**2026-09-25 Review-to-Tag correction:** The completed single-question Review
route now opens its exact saved Tag, deliberately saves a meaning correction,
returns to the same historical question and reopens the saved value. An
immediate reentry during the Knowledge workspace refresh exposed a native Qt
abort in the synthetic route; external Tag editing now shows a wait-and-retry
message during that refresh, and the connected route waits for its completion.
Four focused tests pass, with fresh dark route/dialog captures under
`.tmp/ui-review/20260925-review-tag-save-geometry-dark-01/` and an inspected
light-theme saved-Tag route under
`.tmp/ui-review/20260925-review-tag-save-geometry-light-01/`; captured window
and dialog states report no geometry issues.
Advanced Other Name/shared choices still need correction/readback depth, as
do large-queue behavior and human comprehension.

**2026-09-24 Generate expert restoration:** A real Generate-entry SDXL route
sets expert sampling values in the canonical Request, opens Recommended Setup,
compares current/recommended/pending settings, cancels once without changing
the draft, then reopens, deliberately restores the recommendation, applies,
saves and reopens the exact request. Unspecified recipe fields remain current;
the admitted step recommendation replaces the custom value only after Use.
Eleven refreshed dark captures in `.tmp/ui-review/20260924-sdxl-density-final/`
report no geometry issues. When the catalog records no companion requirements,
the expanded view now shows a concise, qualified status instead of an empty
table and disabled chooser. Opening Generation Preview brings the comparison
and Restore action into the same visible view without an extra user scroll.
Other recipe restoration, live runtime readiness, light-theme and human
comprehension remain open.

**2026-09-24 Models saved-import continuation:** A changed selected file in a saved,
wholly unstarted registration can now be excluded from a plain planned Fast
preparation set along with its exact unstarted organization move. The unchanged
files keep their original reviewed destinations and Fast membership; the user
must inspect the reduced remaining plan and explicitly approve its new revision
before Resume. The revision summary distinguishes a planned Fast copy omitted
from removal of an existing copy. A synthetic visible Setup → SwarmUI folder →
saved hold → reopen → selected-file recheck → reduced review → approval →
registration/move/Fast readback route passes and has eleven dark captures with
no reported geometry issues. This is a narrow extension of the P1 row above,
not completion of it: companion-qualified Fast plans, approved cleanup,
acquisition and folder-sharing dependencies remain held for separate exact
correction. The revised-plan capture also shows a large unused step-list area;
consider a bounded-height review layout only after checking long plans, labels
and keyboard scrolling. An independently interrupted Fast owner still needs its
exact native recovery before combined Resume can complete. The saved import now
offers **Review Interrupted Fast Operation**, bound to its recorded owner and
revision; native Recovery permits cancellation, exact review and deliberate
completion, then returns to the still-open import for a separate Resume. A
synthetic Setup-entry route exercises cancellation/reopen, exact owner recovery
and final saved readback in sixteen dark captures without geometry warnings.
This does not bypass or repeat the owner. Human novice/expert comprehension,
larger/competing operation lists and live-model acceptance remain open.

The saved-file correction now covers one additional optional suffix: if
SwarmUI folder sharing has not started and is the terminal step, the user may
explicitly leave those settings unchanged before rechecking/excluding a
changed file. The revised review names that omitted sharing step alongside
the reduced move/Fast plan; a separate approval and Resume remain necessary.
The synthetic Setup-entry route confirms no SwarmUI settings write and saved
readback in twelve dark captures without geometry warnings. Started/bound
sharing, qualified Fast work, cleanup, acquisitions and companion checks remain
held for separate dependency-aware correction. Human comprehension is open.
The natural 650-pixel saved-review capture still gives a three-step plan more
vertical table space than it needs. Keep a bounded-height layout/scrolling
follow-up separate from this authority correction, with long-plan and keyboard
selection evidence before changing splitter behavior.

The missing-**destination** Add Images route now keeps the exact selected
files and source choice even if the configured Ingest folder disappears during
preview. A visible correction action opens the shared storage editor, while
inline guidance keeps the next action readable on the page. Saving a replacement
location does not copy anything: the user must reopen a fresh exact preview.
The real Dashboard-entry synthetic route cancels that preview with originals
unchanged; five dark 1080p-safe captures in
`.tmp/ui-review/20260924-first-library-folder-repair-c/` report no geometry
issues. This closes missing-folder correction, not interrupted transfer
recovery or human comprehension.

The first-library interrupted-**transfer** presentation now has a separate
synthetic real-entry check: a journal-backed held first copy leaves no completed
family, yet the Ingest completion row offers **Review Interrupted Add…**. The
read-only view verifies the exact receipt snapshot and discloses recorded paths,
hashes, and batch identity; Add Images is paused and the empty state points to
that recovery action rather than inviting another import. The five dark-theme
shell/dialog captures in `.tmp/ui-review/20260924-first-library-held-add-07/` report
no geometry issues. This does **not** run recovery in-session or prove restart
recovery on a real interrupted copy. The later synthetic restart readback below
extends that evidence; live interruption, light-theme comprehension and human
acceptance remain open.

Restart outcome readback now closes the earlier "reopen and check" presentation
gap for recorded Add families. Startup's actual recovery decision is captured as
completed, rolled back, or still held; no terminal journal status alone is
treated as proof of rollback. A missing exact receipt stays held. Ingest shows
one summary/review action, keeps exact paths and hashes behind disclosure, and
pauses Add plus preparation for a held family. The synthetic prior-process
journal → new application state → visible Ingest review → Scan Again route reads
back the completed image and absence of rolled-back/held destinations. Four
dark-theme 1080p-safe captures in
`.tmp/ui-review/20260924-first-library-restart-add-04/` report no geometry
issues. A later synthetic visible-control continuation now checks and
deliberately reconciles one selected held family with saved readback, leaving
other families and unattempted images untouched. Durable batch continuation,
light-theme and human comprehension remain open; this is not live
interrupted-transfer proof.

**2026-09-28 first-library light-theme continuation:** The opt-in synthetic
Dashboard/Setup -> Add Images -> exact copy preview -> Ingest image correction
-> destination and move review -> Dataset saved-image readback passes on the
current checkout. A capture-only theme switch in the existing runner produced
eight ordered light 1920-by-1080 workspace and supported-size dialog states at
`.tmp/ui-review/20260928-first-library-light-01/`; all report zero geometry
issues. The default, blocked retry, scoped image, expert destination, exact
family mapping and saved result states were visually inspected. This adds
light-theme evidence to the previously connected dark route, not live-file or
human comprehension acceptance. The opt-in native-lifetime boundary, durable
remaining-batch continuation and representative larger-library behavior remain
open.

## Image-origin improvement and regeneration gap

The low-resolution-favorite path is partially connected under `UI-06` / `AI-02` / `GEN-08`: Resize compares faithful Lanczos, local ESRGAN AI upscale, and a generative redraw. Its generative choice opens a separate exact-source-bound Generate upscale draft for one image; irrelevant Resize-only fields disappear, no Resize job starts, and closing Generate returns to the same choices. Typed advanced strength now commits as a whole rather than refreshing the field mid-entry. A synthetic Dataset inspector Image Actions route reads back the saved draft and unchanged source/sidecar across the handoff; six ordered dark 1080p captures plus a natural-size open-menu capture in `.tmp/ui-review/20260926-image-enlarge-inspector-02/` report no geometry issues. The menu's Resize action uses only the inspected image, not unrelated checked cards, and retains the existing busy guard. At that checkpoint, Ingest entry, live model execution, output quality, error variants, light theme and human comprehension were unqualified. The old competing generic Intent observation is superseded: the source-bound upscale draft hides that selector and the connected test asserts it.

**2026-09-29 shared upscaler catalog correction:** Get Upscaler Models no longer says generative resizing is unavailable. It now names its ESRGAN-only scope and points to the separate one-image Resize-to-Generate route, including redraw risk and separate readiness review. This same catalog is used by Resize, Setup and Models; installing ESRGAN does not admit a generative model. The focused catalog/entry and Dataset enlargement tests pass (19 total); synthetic dark/light 820 × 630 modal captures on a supported 1080p desktop in `.tmp/ui-review/20260929-upscaler-catalog-{dark,light}-03/` report no geometry issues and were inspected for readable text and action placement. An initial capture had missing fonts and was discarded as visual evidence. A single connected catalog-to-generative journey, live execution and first-time comprehension remain open.

Source-bound Generate intent correction — 2026-09-28: the Request tab now leads with the exact selected image task, unchanged-original consequence and generative-redraw warning. Its generic planning Intent row is not presented as a second task choice for image-guided requests; the canonical task still retains its existing variation intent and expert source strength, model and output controls. Source-free requests retain Intent, but cannot select reproduction without a recorded generation source. The connected Dataset Image Actions > Resize > generative handoff again saves and reopens the exact-source draft, returns to retained Resize choices, and leaves source bytes/sidecar unchanged. Three initial focused checks and 85 neighboring Generate/journey checks pass; six dark and six light supported-1080p captures at `.tmp/ui-review/20260928-source-task-04/` and `.tmp/ui-review/20260928-source-task-light-01/` have no geometry findings, and their default and expert-strength states were inspected. This resolves the duplicated-intent presentation finding, not live model execution, output quality or human comprehension.

The same selected-image route now exercises faithful Resize → verified Saved Version → explicit copy-only Ingest review. The previously lazy Ingest page no longer strands Add Results Through Ingest; cancelling review retains a visible retry without a copy, and successful import keeps derivative lineage and an unreviewed status. Ingest's new contextual Review Added Images action stays visible even when the user's existing filter lands on an empty stage; exact saved paths and recovery are in Saved Versions rather than dominating the novice Resize step. A close during a held post-import state scan defers teardown until that scan settles. The connected synthetic route and nine ordered dark 1080p captures in `.tmp/ui-review/20260926-faithful-resize-ingest-05/` show zero geometry findings; they do not prove human comprehension, light-theme quality, live data or AI-upscale results.

The protected-result continuation now pins the exact Saved Versions receipt and transferable member hashes through cancelled Ingest review, fresh retry and Apply. A changed member produces a compact recovery explanation instead of silently importing new bytes; historical reviewed-sidecar versions remain recoverable but are refused as new unreviewed results. Focused legacy/receipt tests and connected changed-retry captures under `.tmp/ui-review/20260926-faithful-changed-02/` keep `AI-02` partial: live import, real output quality, light theme and human comprehension remain open.

The earlier broader image-origin intent-choice gap has a bounded guided entry
now: Dataset and Ingest offer faithful enlargement, ESRGAN detail enlargement,
close variation, and substantial change, with direct tool shortcuts still
available. The guided entry does not claim general restoration, localized
mask-guided edits, output quality, or an executable model when one is missing.
`EDIT-02` still needs those qualified methods and representative output/recovery
review before that broader image-change workflow can be accepted.

Test-maintenance follow-up: the two affected Dataset action tests and connected resize journey pass, but a broader run of `tests/test_automation_behavior.py` plus that journey reported 35 passed and seven older automation-behavior failures. One external-evidence test supplies a single `DatasetManager` where the current Dataset view expects a scoped-library manager; six responsive/summary tests set a path or cards without the populated-library state required to show the pane. Representative failures reproduce in isolation, and the current Dataset source diff touches only the new Image Actions menu, not those layout/manager branches. Rebuild these fixtures around a valid synthetic populated library and recheck the complete module before treating its responsive coverage as current; this is not evidence that the new Resize route failed, nor proof that the live layouts are correct.

## Cross-section comparison

| Section | Current first-use orientation | Remaining review |
| --- | --- | --- |
| Dashboard / Setup | Dashboard visibly leads with Choose Libraries, then setup; Setup puts Guided Setup above separate workflow defaults. A selected Guided Setup library now shows concise availability and Check Again beside its existing Add/Edit controls. A synthetic visible-control route opens from Dashboard Review Setup, creates the missing folder externally, rechecks, saves and reopens the same library and machine-folder choice, then finishes without scanning. Seven ordered dark captures have no geometry issues. An invalid changed machine location previously let Save and Continue Later omit the draft library silently; pause/skip now stay open with a warning until corrected. Finishing Guided Setup no longer stages an unrelated AI memory change. Entering AI Tools with the ready lower-VRAM component deliberately stages the NF4 recommendation with visible Save/Discard choices; discarding retains saved BF16. | Check genuinely unavailable/read-only network and removable folders, expert Edit/cancel/reopen, light theme, large text/table behavior and human novice/expert comprehension. |
| Generate | Landing offers Start New Image or Resume Draft; new requests now stay on Request, with goal/prompt first and optional prompt helpers disclosed below them. | Extend the proven saved-draft/history return path through model choice, blocker, advanced override and unavailable-resource recovery. The focused new capture is a dialog layout baseline, not full journey acceptance. |
| Training | Prepare → Run → Evaluate is legible; empty collections send users to Dataset image selection instead of a blocked plan. The goal dialog discloses exact model/caption/output choices; plan review keeps Save Draft and retry status near its next step and reduces seven default evidence tabs to four, with extra evidence one action away. A connected synthetic real-shell route creates a collection, adds an exact selected image, reviews a goal and plan, retries failed draft save, reopens the frozen plan, and cancels/applies/restores expert settings. A second connected route changes canonical collection membership after selection: preparation refuses the stale row, names Refresh, retains that exact collection on refresh, then saves and reopens a newly frozen two-image plan. Six additional dark 1080p captures report no geometry issues. | Check interrupted preparation recovery, package/run/result, large-library behavior, light-theme journey and human novice/expert comprehension. Synthetic proof does not qualify a native trainer or live library. Do not duplicate existing `BUG-239` or training roadmap ownership. |
| Dataset | No-library guidance now presents one Choose Libraries action without competing search/gallery states. A populated synthetic gallery has a real-shell route through description draft cancellation, metadata-save confirmation, same-image return and saved readback. An expert continuation selects exact confirmed facts, reviews and cancels a context move, chooses a confirmed Main Scene owner, stages, undoes, reapplies, saves and reopens the same image. Set Context names the selection and pre-save Undo boundary. For one inspected image, Prepare Selected is secondary while Edit Image Data remains primary; multiple selected images retain bulk emphasis. The empty-stage route starts in Complete with only a partial image, offers one populated-stage action, and preserves the stage through search clearing. It now also fails one loaded-library search, offers a visible Retry Search with old results labeled honestly, and returns to the same selected image before saved description readback. Ten dark and ten light supported-1080p captures under `.tmp/ui-review/20260928-dataset-retry-dark-05/` and `.tmp/ui-review/20260928-dataset-retry-light-03/` have no geometry issues. | Check large-library search/status recovery, broader keyboard use, human comprehension and live-library behavior; confirm bulk-versus-individual hierarchy with a new user. The separate expert-context route has only dark synthetic captures, and one earlier expert capture aborted natively during library refresh, so the passing search retry does not prove overall lifecycle stability. |
| Ingest | Configured-empty Home shows Add Images before Scan Again, with inactive filters/summary suppressed; guidance distinguishes import from explicit rescanning after external changes. An exact completed library move now exposes Open in Dataset beside Move History, without promoting a held or out-of-scope result. | Verify the full Add → review → move → Dataset saved-result route, expert correction, generated-output lineage, missing-folder/interruption recovery and a populated Review Center return in one connected journey. |
| Review Center | Empty queue explains that zero questions does not establish training readiness and points generated images to Ingest. A single Save Decision failure now names the single decision, avoids promising rollback and leaves recovery guidance visible. A synthetic real-shell populated question reaches guarded read-back failure, restored authority, deliberate retry and Completed history; pending-only quality filtering no longer hides the saved row. Successful retry clears its old error notice, and Reopen says it does not undo saved changes. The queue's saved confidence and the panel's current local suggestion are now explicitly distinct; selecting a question does not rewrite its recorded estimate. An advanced real-shell Other Name route checks exact preflight impact, cancels and later saves. A second expert route selects two exact questions, previews separate effects, cancels, then deliberately saves both. Nine readable dark-theme captures and the nine-page shell smoke report no apparent geometry issue. | Check broader expert correction and large-queue interaction without crowding the single-question default, plus light-theme states and human comprehension. |
| Tag Encyclopedia | Search/category browsing and exact-search Enter reach Tag Details. A visible Discard Tag Draft action restores only unsaved Tag fields without closing or undoing separately saved Character Knowledge or Category Workspace changes; the modal footer distinguishes explicit Save Tag from automatic page saves. A connected synthetic first-meaning route visits advanced Relationships, edits, discards, saves, discards a second draft back to the saved value, and reopens the same record. The saved Tag selection now survives the background workspace refresh. Ten ordered dark 1920 × 1080 captures in `.tmp/ui-review/20260924-tag-meaning-04/` report no geometry issues. | Keep the recorded conflict-rule handoff; continue category work, other relationship types, saved-value correction, light theme, larger-library refresh and human novice/expert comprehension. Do not describe draft discard as saved undo. |
| Rules & Automation | Goal-led entry and scoped conflict inventory are now visible. A Tag handoff filters to its relevant rule rather than showing the whole built-in table; clear search remains available to browse. No-match clears a previously selected rule and keeps New Conflict Rule usable. The conflict list and commands are grouped at the top instead of separated by vertical whitespace. | Continue all four goals, effect preview, undo and background actions; resolve `BUG-295` cross-authority conversion before offering it as a save. |

**2026-09-28 Rules storage-change guidance:** Browse All Rules now identifies
an unsupported authority move from the draft's type, match sources and result,
not only from the type dropdown. Its inline notice disables Save until the
user returns to the original authority, while preserving the original rule and
pending edits. Focused editor tests cover both directions and same-authority
correction; dark and light 820x620 captures under
`.tmp/ui-review/20260928-rule-storage-*-02/` show no geometry issues.
`BUG-295` remains open for durable conversion, connected recovery and human
comprehension.
| Models | The nine-page shell default capture did not exercise management. Real Setup-entry synthetic routes now cover single-file chooser cancellation, explicit type/family registration and selected registry readback; folder review also covers mixed declarations, held-file recheck, exact subset confirmation and saved result. A changed single file is now refused without a registry write, with its name and failure readable and a contextual Recheck This File action that retains its path, then requires fresh inspection and explicit registration. Five ordered dark 1080p-safe captures in `.tmp/ui-review/20260925-single-file-recheck-03/` have no reported geometry issues. Detection and folder assignment sit behind a named disclosure, not in the default file list. | Retain partial journey status until light-theme and human comprehension are complete. Check remaining novice/expert import and SwarmUI handoffs from visible entry to saved completion rather than treating disconnected captures as acceptance. |

**2026-09-26 Models single-file density continuation:** The pending-file
declaration previously appeared amid the whole registered-model browser,
empty search/paging and unrelated detail tabs. Its focused review now keeps
the file name, family/type choices and Register Model together; exact identity
and collection browsing are explicit optional actions. The pending review
survives browser/return and a changed-file hold/recheck, then successful
registration restores the selected collection result. The real Setup-entry
synthetic journey and focused UI check pass; ordered dark captures are in
`.tmp/ui-review/20260926-model-single-focus-04/`. This resolves the bounded
single-file density defect, not the wider Models or human-acceptance work.

Rules goal-switch follow-up: caption-merge suggestions previously stayed visible
after switching to Screen Incoming Tags. Review Suggestion could then open a
screening-rule draft seeded with two caption Tags; the immediate save was
rejected, but removing one Tag could turn it into a different valid rule. The
suggestion view and action are now scoped to Build Training Captions or Browse
All Rules, including results delivered after a goal switch. Returning to the
caption goal restores pending suggestions unless the user explicitly hid them.
Sixteen synthetic dark shell captures in
`.tmp/ui-review/20260925-rules-goal-suggestions-03/` report zero geometry
issues; the two new goal-switch states show the screening inventory and
contextual status instead of the caption candidate. Focused tests cover both
switch timings and a guarded action. Real worker timing, light theme, large
inventories and human comprehension remain open.

Training interruption follow-up: the real-shell changed-collection route cancels an in-flight selected-item check and, after refreshing membership, a fully computed Dataset candidate plan before its completion is delivered. In both cases the exact collection and Prepare Training action remain available, no review or draft opens, and the route deliberately retries to a saved/reopened two-image plan. Cancellation during collection hashing is also routed away from a misleading failure warning. Eight ordered dark 1080p captures in `.tmp/ui-review/20260925-training-stale-04/` report zero geometry issues. Package preparation, run/result recovery, other interruption timing, light theme and human comprehension remain open.

Training package follow-up: a connected synthetic saved-draft route resumes the exact plan, cancels a fully computed package preview before delivery, then deliberately reopens the draft, chooses a destination, reviews and builds a verified package, and reopens that same saved result. No stale review or destination folder appears after cancellation; late cancellation of read-only verify/recovery preview/compare is also discarded while publication receipts remain visible. Six ordered dark 1080p captures in `.tmp/ui-review/20260925-training-package-result-01/` report zero geometry issues. The result now leads with verified outcome, destination, next action and the no-trainer-ran boundary; exact fingerprints, ordinary receipt and trainer checks open through one named disclosure. Recovery-required warning, receipt and action remain visible by default. Retry currently requires reopening the saved draft and rechoosing the destination; investigate a guarded contextual retry that always rechecks source and destination rather than replaying stale preview authority. Trainer execution, live libraries, light theme and human comprehension remain open.

The package cancellation status now names the existing Resume Draft or Prepare Training control for the selected item and explains that retry rechecks source and destination. It deliberately does not offer a second shortcut that could replay the cancelled plan. The six refreshed dark captures in `.tmp/ui-review/20260925-training-package-retry-01/` report no geometry issues; human comprehension of the bottom status placement remains open.

Generate saved-setup recovery follow-up: from Start New Image, a connected synthetic route saved a checkpoint setup, moved its registered file out of place, and reopened the setup with an unavailable-model explanation and contextual Locate Exact Copy. The user cancelled that picker once without changing the request, rejected a wrong copy, explicitly attached a matching copy, returned to the same review with the prompt checkbox retained, and saw a fresh identity recheck. Cancelling after attachment left the request unchanged while the separately approved Models location remained; reopening the setup, applying it, closing, and visibly resuming the saved draft preserved the exact prompt, settings and model identity. Seventeen ordered dark 1220 × 850 captures in `.tmp/ui-review/20260925-generate-setup-copy-03/recovery/` report no geometry issues. Runtime readiness, alternate/companion resources, light theme, broader keyboard and human comprehension remain open.

**2026-09-28 saved-setup review cancellation:** The Generate landing previously
opened an empty image request before showing its selected setup review, then
left that request behind after Cancel. The temporary request now closes on
cancel or a post-selection read failure, while the selected setup remains
unchanged and Generate's normal actions return. A current advanced in-request
route still keeps its edited plan after Cancel. The late-file failure's
default status uses a short correction instead of raw JSON parser text.
Ten landing branches and the advanced branch pass; fifty-one dark/light
landing captures under `.tmp/ui-review/20260928-saved-setup-entry-03/`
report no geometry findings. Long saved lists, live resources and human
comprehension remain open.

**Multi-component recovery checkpoint — `GEN-08` / `MOD-01` / `UI-06`:**
The existing guarded Models exact-copy flow now serves a missing checkpoint
or LoRA within a multi-component setup review. It retains the prompt choice
and pending request and freshly rechecks all saved resources after an approved
location. Cancel or wrong bytes change neither request nor registry; a
separately approved Models update does not imply generator readiness. Verify
multiple missing members and stale registry through visible controls next.

The checkpoint-plus-LoRA route now offers contextual exact-copy recovery for
its unavailable LoRA. Wrong bytes are refused; an approved exact copy returns
to the same prompt choice, and the whole setup is rechecked. Cancelling review
retains only the separately approved Models location; reopening, applying and
resuming the draft reads back the intended setup. Sixteen dark 1220-by-850
captures in `.tmp/ui-review/20260926-multi-setup-recovery-01/multi_resource/`
report no geometry issues. A focused component check exercises explicit choice
among two missing components; its dark 1220-by-850 capture at
`.tmp/ui-review/20260926-multi-setup-choice-02/choose_missing_component.png`
has no geometry issues. Installed-model use and human comprehension remain
open; the two-missing/stale continuation is recorded below.

**2026-09-26 two-missing-component continuation:** a registry change during
exact-copy approval still refuses the stale write; the child now names its
actual Back to Setup Review → Locate Exact Copy recovery path. A connected
synthetic Generate route starts with both a checkpoint and LoRA unavailable,
chooses the LoRA, induces and inspects that stale refusal, returns to a fresh
review, repairs each exact location separately, then cancels without changing
the request and deliberately reopens/applies/resumes its saved draft. The
unrelated registry edit survives, no generator is probed, and 19 ordered dark
1220-by-850 captures at `.tmp/ui-review/20260926-two-missing-07/two_missing_stale/`
report no geometry issues; the collapsed choice and stale instruction were
visually inspected. Real-model readiness, light theme and human comprehension
remain open. A later capture rerun stalled at the opt-in saved-browser return;
the final unrelated-registry readback assertion passed in an isolated
no-capture rerun. Capture-harness repeatability remains open.

The separate `qt_visual_test.py --ai-tabs` check initially stopped before capture because its expected AI Tags panel title was stale. After aligning the assertion and adding compact/expanded coverage, six dark captures in `.tmp/ui-review/20260925-ai-tags-progressive-final-02/` have zero reported layout issues. Analyze Tags now leads with installed/ready status, selected model names and a visible choice/recovery action; five detailed cards, benchmark links and runtime tuning open on demand. Ready-but-unselected models expose the choice controls immediately; zero-ready models retain component setup. Pending selection wording updates live. Real save/reopen comprehension, light theme and keyboard use by a person remain open.

A later connected real-shell Analyze Tags route chooses a second installed synthetic model, saves and reopens its exact selection, then makes an expert runtime edit, returns through another tab and deliberately discards that edit without changing the saved configuration. The shell capture exposed horizontal overflow in the disclosed two-column model cards that the narrower tab captures and zero-issue geometry report missed. Wrapping readiness/benchmark/source links removes the side-scrolling and clipped second card at 1220 × 850. Seven ordered dark captures in `.tmp/ui-review/20260925-ai-tag-connected-03/` and six focused AI-tab captures in `.tmp/ui-review/20260925-ai-tabs-wrap-01/` report no geometry issues. Human comprehension, light theme and broader keyboard acceptance remain open; no component was downloaded or model executed.

Setup-save recovery follow-up: both manual and selected-image Generation Setup
editors now wait for confirmed local publication before closing. A synthetic
pre-publication failure leaves the name, selected text and reviewed choices in
place with a visible retry; retry saves one canonical setup. The stable
operation ID also recognizes an exact already-published setup instead of
creating a duplicate when completion delivery is uncertain. The connected
Dataset-to-setup-to-new-draft route still passes, and two dark failure/retry
captures in `.tmp/ui-review/20260925-setup-save-retry-final-02/` have no
reported geometry issues and were visually inspected. The manual capture is
spacious at the forced 1000-by-650 size; ordinary dialog sizing and novice
comprehension still need human review. Direct manual composition, selective
prompt parts and optional proposal-only image analysis remain planned.

## Sequence and review boundary

1. Keep the narrow Dataset correction and its focused regression/1080p evidence.
2. Add the planned cross-section journey contracts; they establish the obligation,
   not a passing workflow. Build the visible-control Models registration journey
   first, then first-library review, generation, training and rule customization.
3. Review the [Models and Rules goal-entry prototype](UI_06_GOAL_LAYOUT_PROTOTYPE.md),
   then produce disposable novice/expert 1080p states using the same underlying
   records. Count navigation, decisions, re-entry, recovery and
   time to a reviewable result, not just geometry. Review against Dashboard,
   Generate and Training before changing production layouts.
4. Hold one consolidated user workflow-direction review for `UI-06` and related
   feature boundaries. Production redesign is not complete or authorized merely
   by this audit; the applicable C6–C10/C8a review and manual comprehension
   gates remain open.

The safe stopping point is a documented, testable backlog plus the independent
Dataset correction. The next continuation can start at the Models
visible-control journey without re-capturing unchanged default pages.

**2026-09-23 implementation continuation:** Models empty-registry entry,
SwarmUI folder-choice reuse, explicit import media and folder-prerequisite
guidance, and optional-settings disclosure are implemented under
[the implementation ledger](UI_WORKFLOW_IMPLEMENTATION.md).
The real Setup-entry single-file registration journey is partial; manual-folder
and SwarmUI visible journeys, bulk-scope confirmation, cross-section workflow
testing and consolidated direction review remain open. No actual SwarmUI
installation or user model files were read.

### Shared Run AI mixed-result continuation — 2026-09-26

The shared Ingest/Dataset result showed failed rows but hid Run AI after any
completed result, leaving users to reconstruct scope and settings for a retry.
The correction adds a failed-only review for exact complete results, keeps the
original outcome table/history, copies the submitted choices, and requires a
new deliberate Run AI action with current admission. Partial/conflicted work,
cancelled results, and interrupted history are excluded. The start/retry
dialog also now keeps controls grouped at the top rather than spreading them
vertically across empty space; after retry the table is explicitly labeled as
the original run. Focused synthetic dialog checks and six dark 980x700
captures at `.tmp/ui-review/20260926-run-ai-retry-component-05/` pass geometry.
The remaining P1 boundary is a real Ingest/Dataset entry with saved evidence,
separate history and Review Findings handoff, followed by novice/expert
comprehension and light-theme review. `UI-06` stays open.

The 2026-09-27 connected route found a related discovery problem: selected
images prominently offered Prepare, while the AI-only entry was chiefly in a
card context menu. Ingest and Dataset now reveal a contextual **Run AI… (N
Selected Images)** action without adding a permanent default button. Both visible
routes reach saved evidence, separate retry history and the findings editor in
synthetic tests; 19 dark 1080p/dialog captures have no geometry issues. A
concurrent Dataset refresh holds retry with explicit retained-scope guidance
instead of only a transient status footer. Human comprehension, light theme
and representative live-source responsiveness remain open.

### Character/Outfit suggestion source inspection — 2026-09-27

The suggestion review showed source filenames and excerpts but no way to see
which image supported a highlighted appearance or outfit detail. The new
optional Evidence and Customize route selects a captured library copy and
opens it in the shared protected viewer. An initial capture found the View
Source Image control below the visible dialog viewport; moving it before the
text excerpt made the whole action visible at 980 × 820. A changed sidecar
refuses preview with an in-view Find Suggested Details recovery. Character and
Outfit real-entry save/apply routes and 26 dark captures pass; image-wide text
is still labeled as context rather than an owner fact. Human comprehension and
representative live-library behavior remain open under `GEN-13` / `UI-06`.

The 2026-09-28 compact-idea follow-up addresses a separate dead end. The
Recurring image ideas list asked a user to judge potentially image-wide text
without showing the exact examples behind its filtered count. Highlighting an
idea now offers optional source review beside that decision; original
description wording and protected examples come from the same filtered
supporters, not the broader individual-detail samples. The first visual pass
placed View Source Image below the viewport; deferring the scroll until the
panel is laid out keeps that action visible. A changed copy refuses preview
and points to refresh without changing checked ideas or authored text. The
Character and Outfit connected routes pass in dark and light with 44
geometry-clean 1080p captures at
`.tmp/ui-review/20260928-character-context-source-dark-04/` and
`.tmp/ui-review/20260928-character-context-source-light-04/`. Live-library
responsiveness and human comprehension still require acceptance.

The 2026-09-27 Outfit follow-up addressed a different gap: users could select
individual recurring clothing details but had to assemble a repeatedly observed
combination by hand. An optional **Recurring clothing groups** choice now offers
only exact same-owner sets supported by at least two distinct images, then an
explicit **Use This Clothing Group** copies editable members into Outfit details.
The individual-detail route, source coverage, look focus and advanced editor
remain in the same workspace; no canonical Outfit or source fact is created.
The connected synthetic Outfit route from Tag Encyclopedia through reviewed
save and new Generate draft passes with eight geometry-clean dark captures at
`.tmp/ui-review/20260927-recurring-clothing-group-02/`; the group and edited
states were inspected. The matching light-theme route also has eight
geometry-clean captures at `.tmp/ui-review/20260927-recurring-clothing-group-light-02/`,
and its group state is legible. Exact-set matching can miss partially tagged
looks; live-library behavior and novice/expert comprehension still need their
separate evidence.

### Training interrupted-package discovery — 2026-09-27

The Prepare-stage recovery action asked for a hidden operation-ID receipt file
that a new user would not know to find. It now starts from an explicitly chosen
output parent, names validated interrupted packages and their saved states,
then opens the canonical exact read-only review; Browse Exact Receipt and the
full path are optional expert controls. A fresh-session commit-ready review
also exposed a Recover action that could not publish without the saved plan.
The action now holds with a saved-draft/same-destination re-preview step, and
unavailable trainer/verification actions no longer compete for space. The
connected synthetic route and focused checks pass; actual plan rebuild,
publication or rollback, light theme, live storage and human comprehension
remain open under `UI-06` / `UX-01`.

### Video Generate action density — 2026-09-27

The new direct saved-video-draft journey exposed a separate `UX-01` / `UI-06`
finding in fresh supported-1080p captures at
`.tmp/ui-review/20260927-video-draft-entry-02/`: an ordinary editable video
request shows a fixed twelve-button, three-row command grid. Only Preview
Setup and Close Workspace are initially actionable; disabled launch, result,
recovery and cancellation actions still compete with the prompt and readiness
status. Zero geometry issues do not make this novice-friendly. Keep one current
next-step action and Close visible by default, automatically surface applicable
cancel/Stop/recovery/result actions, and place the remaining **same button
instances** behind one explicit More Video Actions disclosure. Do not change
existing enablement or runtime ownership gates; Submit must remain visible
but disabled while review acknowledgment is required, and uncertain Stop or
held recovery must never be hidden. Verify default, prepared/unacknowledged,
active, uncertain, verified-result and expert-expanded states with focused
synthetic and 1080p evidence. This is a confirmed presentation finding, not
completed by the draft-entry change.

The 2026-09-27 presentation correction now keeps the current stage and
applicable safety/recovery/result actions visible, with all original command
instances one **More Video Actions** disclosure away. Synthetic dark stage
and hold captures at `.tmp/ui-review/20260927-video-actions-02/` have zero
reported geometry issues. The standalone 980×820 captures nevertheless expose
a separate horizontal scrollbar in the video form at its natural width; the
request and setup fields should fit the supported dialog without sideways
navigation. This was open `UX-01` responsive-layout work at that checkpoint,
not proof of command-density failure or a completed all-size review; the later
form correction below supersedes this measured scrollbar finding. Human comprehension,
light theme and real runtime transitions remain open.

The refreshed 1920×1080 Generate capture at
`.tmp/ui-review/20260927-video-draft-entry-03/05_reopened_edited_video_draft.png`
also shows width, height, frame count, frame rate and seed in the default
request form immediately after the prompt. These are valuable exact controls
but may be more decisions than a novice needs before Preview Setup. Evaluate
one plain-language desired-result summary with those values reachable in a
named customization disclosure, while keeping an edited value summarized and
unchanged across collapse/reopen. Do not move runtime or temporal authority
into another page. The subsequent form correction below implements this
hierarchy candidate; human comprehension remains unverified.

The 2026-09-27 bounded Video form correction moves optional native controls and
final-output tuning behind separate named disclosures while retaining live
summaries, exact typed values and unchanged execution gates. Full Source still,
Source review and Loaded draft rows now disappear when inapplicable. Long
registered-model identities use exact copyable read-only fields instead of
forcing a minimum width: the focused 980x820 test reports zero horizontal
scroll extent both collapsed and expanded. Three dark synthetic captures at
`.tmp/ui-review/20260927-video-request-disclosure-07/request_layout/` report no
geometry issues and were visually inspected. This resolves the measured
sideways-scroll/default-density finding for this dialog, not the remaining
full Video journey, novice/expert human comprehension, light theme or live
runtime qualification. The default runtime-setup form remains substantial and
deserves separate hierarchy review before claiming the workspace is simple.
The refreshed Generate-entry save/reopen route at
`.tmp/ui-review/20260927-video-draft-entry-05/` shows the summarized timing
on a returned typed draft and still holds unsupported fields for inspection.

The next 2026-09-27 Video local-setup hierarchy slice replaces the default
four-path/role/port/disk/save/pack/storage form with an unverified path/model
progress summary and **Configure Local Video**. The top setup shortcut opens
that same form and focuses the first missing path; exact paths and pack work
remain under **Inspect Runtime Details**. Optional storage tools are disclosed,
but a retained preparation visibly opens recovery and protected Fast storage
reveals preparation after exact Preview Setup. The connected synthetic Generate
route saves local preferences, collapses the form, and reopens a typed draft
with the same paths, still unverified, at
`.tmp/ui-review/20260927-video-draft-entry-07/`. Standalone default, expert,
action and recovery states at
`.tmp/ui-review/20260927-video-runtime-hierarchy-02/` are geometry-clean at
980x820 and were inspected. The bounded light-theme resource-guidance capture
at `.tmp/ui-review/20260927-video-runtime-light-01/` is legible and geometry-clean;
it is not a connected light-theme journey. This does not qualify a live ComfyUI runtime, the
unmeasured peak VRAM or human first-time comprehension; `VID-03`
and the end-to-end Video journey remain partial.

The next Video model-choice review found that selected models, prepared
recovery and saved-draft reopen showed only long hashes, unlike Image
Generate's readable selected-model presentation. Registered model choices
also appeared below runtime setup, outside the ordinary first view. The
ordinary Video form now puts those choices first and shows path-free Models
names; exact copyable identities remain behind Inspect Exact Model IDs.
The connected synthetic Generate-entry route cancels a picker, chooses three
models, saves and reopens exact IDs with the prompt intact. Dark/light captures
at `.tmp/ui-review/20260927-video-model-choice-04/` are geometry-clean;
human comprehension, changed-file refusal in this route and live ComfyUI
remain unverified under `UI-06` / `VID-03`.

### Video pinned model-choice correction — 2026-09-28

The Video request names the first qualified Wan2.2 TI2V-5B recipe, but its
shared picker previously accepted any verified resource with the matching role.
An SDXL VAE or another Wan VAE could be saved in the draft, only to fail the
protected runtime's exact resource check later. `VID-03` / `UI-06` now restrict
the Video picker to each slot's exact qualified identity, permitted role and
Wan2.2 declaration. No matching registered resource shows a direct Models
registration/declaration and Reload route; unrelated models remain inspectable
through Models, not selectable for this recipe. Old drafts remain readable and
show the inapplicable selected name, with Preview Setup refusing it before
runtime setup. Synthetic mixed-inventory and changed-draft checks plus the
real Generate-entry cancel/choose/save/reopen journey pass. Dark/light
supported-1080p states are geometry-clean at
`.tmp/ui-review/20260928-video-recipe-choice-dark-06/`,
`.tmp/ui-review/20260928-video-recipe-choice-light-06/` and
`.tmp/ui-review/20260928-video-recipe-empty-08/`. Exact Checkpoint and UNet
transformer declarations are both accessible without altering machine-wide
setup preferences; the redundant registry-role form control is suppressed.
This corrects a late novice
dead end without broadening the recipe. The same reopened-draft capture exposed
T2V guidance that incorrectly demanded an image source; restored T2V and I2V
drafts now name their distinct next steps. Live model acquisition and native
runtime qualification remain open.

The subsequent changed-file route now reaches Preview Setup with a saved exact
Wan triple, changes one synthetic VAE, and confirms that no runtime starts.
Its first message exposed only a hash mismatch. The status now names the VAE
row and the deliberate re-selection/Preview path while retaining the prompt
and other two models. Restoring exact bytes and reselecting VAE verifies the
same triple; ten ordered dark and ten light captures under
`.tmp/ui-review/20260928-video-model-recovery-02/` show no geometry issues.
Live ComfyUI, actual model acquisition, output quality and human comprehension
remain open under `VID-03`/`UI-06`.

### Run AI missing-model return — 2026-09-27

The shared selected-image Run AI dialog checked initial image scope and
preflighted a saved-history operation before opening missing-model setup. If
setup completed, it could proceed directly to a run without checking scope
again; failed-only retry already performed a second admission. The initial
route now returns to retained choices with a visible no-run-started message,
discarding the provisional history admission. A separate Run checks current
scope, history storage and capability before job admission. Unit checks cover
cancelled setup, changed scope and callback order. Earlier selected-image
Ingest/Dataset routes used a synthetic setup-return signal; that boundary is
superseded by the connected dialog routes below.
The actual Setup-required question and nested Setup dialog now pass through
visible controls for both Ingest and Dataset, with synthetic component readiness
and a separate explicit Run. Twenty-five dark supported-1080p captures at
`.tmp/ui-review/20260927-run-ai-real-setup-01/` report no geometry issues.
Cancellation remains unit evidence rather than a connected visual route;
model installation and human comprehension remain open under `UI-06`.
A follow-up focused standalone Setup view now leads with the requested AI Tag
action and status, with other
capabilities and Offline Transfer behind one visible disclosure. At that
checkpoint, the embedded Setup page remained unchanged. Ingest and Dataset
journeys exercise focused,
expanded and return states in both themes, with synthetic readiness and no
download; 27 captures per theme report no geometry issues at
`.tmp/ui-review/20260927-run-ai-focused-setup-dark-04/` and
`.tmp/ui-review/20260927-run-ai-focused-setup-light-04/`. The focused and
expanded captures were inspected; human comprehension and live setup remain
open.
The Ingest and Dataset selected-image journeys now also remove one synthetic
source while Setup is open. Both return to the retained review with no run,
history capture or AI evidence, and a visible close/refresh/reselect route.
Ingest no longer calls an initial attempt a failed-image retry; Dataset rechecks
current file presence before trusting its cached availability. The four normal
and changed-scope branches pass in both themes with 41 dark and 40 light
geometry-clean captures at
`.tmp/ui-review/20260927-run-ai-scope-recovery-dark-02/` and
`.tmp/ui-review/20260927-run-ai-scope-recovery-light-02/`.
The recovery states were inspected directly. Actual model acquisition,
live-library timing and human understanding remain unverified.
The connected Setup-cancel route now passes for Ingest and Dataset too: closing
focused Setup without installing models returns to the same selected-image
review, explicitly says no run started and how to reopen Setup, and leaves
expert Force editable before the user closes the review. The six normal,
changed-scope and cancelled routes pass in both themes with 43 dark and 44
light geometry-clean captures at
`.tmp/ui-review/20260927-run-ai-setup-cancel-dark-01/` and
`.tmp/ui-review/20260927-run-ai-setup-cancel-light-01/`. The cancelled-review
states were inspected; live setup and human comprehension remain open.

### Dataset image-origin action discovery — 2026-09-27

The current Dataset inspector already exposed Resize and Create Generation
Setup through Image Actions, but Remix and Animate required a gallery-card
right-click. Both actions now appear beside the other image-origin choices in
the existing disclosed menu. They reuse the exact inspected-image dispatch and
busy guard; another checked card cannot become the source. Connected synthetic
Dataset routes open separate source-bound Generate and Video drafts without
probing or launching a generator. Remix closes to a saved draft with the exact
source digest; Animate previews the exact still and shows that an exact video
model is required before its draft can be saved. Five dark supported-size
captures at `.tmp/ui-review/20260927-dataset-image-actions-01/` report no
geometry issues; the menu, Remix request and Video missing-model state were
inspected directly. A fresh nine-section shell smoke at
`.tmp/ui-review/20260927-dataset-image-actions-smoke-01/` passes with zero
geometry issues, and its changed Generate landing text was inspected. The
partial full cross-section capture at
`.tmp/ui-review/20260928-full-ui-current-01/` stopped after 50 recorded states
and is not a passing full-matrix gate.

The new Remix entry exposed a `GEN-08` / `UI-06` novice blocker: source images
without a recorded seed opened with empty **Specific Seed**, so seed validation
appeared before the user chose a model or wrote a goal. A fresh no-seed draft
now gets one concrete saved **Random Seed** while a supported recorded seed
remains **Same Seed**. Dark and light real-entry Remix captures at
`.tmp/ui-review/20260928-remix-seed-default-01/` and
`.tmp/ui-review/20260928-remix-seed-light-01/` show the main-model choice as
the next blocker, with no geometry issues; source and seed read back from the
saved draft. A related visible **Show Next Step** failure also focused an exact
final-size field while its Customize disclosure was closed; it now opens that
disclosure, waits for the resulting layout and scrolls the focused field into
view. The changed dark/light captures at
`.tmp/ui-review/20260928-output-next-step-dark-05/` and
`.tmp/ui-review/20260928-output-next-step-light-03/` were inspected and are
geometry-clean. Fifty-nine focused draft/Remix/planning checks and 16
dark/light output-size visual states pass. Human understanding
and live model qualification remain unverified.
The broader `EDIT-02` four-intent choice, equivalent visible Ingest entry,
Video model setup, live source behavior and human comprehension
remain open.

Character/Outfit preset audit reconciliation — 2026-09-27: the `GEN-13` route
now offers a bounded, checkable starter from appearance or clothing details
observed together on the same unambiguous owner in at least two eligible
images. Conflicting reviewed looks require an explicit focus before a starter
appears; individual details and optional image-wide context remain separate.
Use copies chosen text into the same editable, reviewed Generation Setup and
does not establish new Character or Outfit facts. Connected synthetic
Character/Outfit save-and-reuse and multi-look routes are recorded under
`GEN-13` in `ROADMAP.md`; human novice/expert comprehension and real-library
responsiveness remain open. Semantic paraphrase grouping, unnamed canonical
Outfit discovery and durable per-trait provenance are separate gaps, not
missing pieces of the implemented starter.

## Generate reviewed image fragments — 2026-09-28

The selected-image Remix supplier retained reviewed Tag and Description text,
but Advanced previously labeled their checkboxes only with synthetic IDs such
as `image-0-0`. Generate now shows readable text and kind, keeps full text in
the accessible tooltip, makes Apply conditional on new reviewed content, and
leaves the prompt/preparation unchanged for a no-op. A source-free request
keeps full JSON available while hiding the blank fragment tree and unrelated
actions. The connected Ingest Remix route selects a visible Tag, applies it,
and reads back the exact source, fragment ID and prompt from a saved draft;
four populated and eight empty 1080p captures per theme report no geometry
issues. This is synthetic authority and layout evidence, not human comprehension
or live model execution.

**Outfit browse defect addressed under `GEN-06` / `UI-06` — 2026-09-28:**
Advanced now projects three explicit association-based groups: selected
Character, other Characters, and generic. The selector is browsing, not a
wearer or compatibility restriction; changing it no longer rewrites a plan or
invalidates prepared/pending Advanced state. Checked choices stay selected
when hidden, with a count beside Apply. Existing plan fragments retain exact
authored text/provenance rather than being overwritten by catalog rows, and
new Outfit rows use their prompt text before their display name. A synthetic
real Generate-entry route browses all groups, checks a row, applies it and
reads the saved plan; focused plan/dialog tests cover view-only and hidden
selection. Five dark and five light supported-1080p captures are geometry-clean
at `.tmp/ui-review/20260928-outfit-browser-dark-01/` and
`.tmp/ui-review/20260928-outfit-browser-light-01/`. Human comprehension and
live-library behavior remain unverified. The distinct `GEN-13` recurring
Character/Outfit preset route remains partial as documented above.

## Generate invalid Request value recovery — 2026-09-28

An invalid newer CFG value in Request previously left the older valid plan in
place, yet Check Reviewed Request could prepare that older plan and Save This
Setup could copy it. The visible field and executable request therefore
disagreed. Generate now holds preparation, submission, setup save, draft
Save/Export and Setup handoff while an ordinary Request value is unapplied;
the prior valid plan and incomplete text both remain recoverable. Show Next
Step names CFG, opens Expert Settings and scrolls the exact field into view.
Pending Advanced JSON keeps its separate explicit apply/discard behavior.
A component regression proves the preparation and submission guards even if
an older prepared result is present. A real Generate Start New Image route
enters an incomplete CFG, uses Show Next Step, corrects it and reads the
corrected saved draft. Four dark and four light captures at
`.tmp/ui-review/20260928-generate-invalid-input-dark-04/` and
`.tmp/ui-review/20260928-generate-invalid-input-light-04/` are geometry-clean
at an actual 1693-by-850 within supported 1080p. No generator was contacted;
human understanding and live execution remain open under `GEN-08` / `UI-06`.

## Private-alpha critical-path triage — 2026-09-28

The highest-risk open Rules issue, `BUG-295`, remains deliberately contained:
cross-store rule-type conversions show an early unavailable notice and cannot
Save before a durable two-store transaction exists. Do not enable that path for
an alpha merely to make the advanced editor appear complete. Same-store edits
retain their separate verified save path. `BUG-294` and `BUG-298` record
intermittent native failures in ordered synthetic Qt runs; neither currently
proves an ordinary packaged-navigation crash. Run their retained ordered checks
against a candidate, preserve any recurrence with a native module/offset or a
shortest order, and do not claim these findings resolved from isolated passes.
On this checkout the retained BUG-294 order passed 117 cases and BUG-298 order
passed 46 cases in separate fresh processes. These single passes narrow alpha
risk but do not resolve either intermittent finding.

The saved Add Images restart gap was more actionable. A new visible-control
synthetic branch pauses after one of two files, closes and rebuilds the app
window, enters Ingest, cancels and reopens Review Saved Add, previews only the
second file, and completes without repeating the first receipt. Another branch
discards only the unstarted second file and leaves ordinary Add available. The
test shell suppresses normal first-visit scanning, so the route uses visible
**Scan Again** before checking the reopened gallery; production navigation
normally activates that scan. The first and both completed images are now
asserted visible, not inferred from destination bytes alone. Seven dark
continuation and six light discard captures in
`.tmp/ui-review/20260928-saved-add-restart-dark-03/` and
`.tmp/ui-review/20260928-saved-add-discard-light-02/` are geometry-clean and
visually inspected. The focused UI/core Add batch passed 21 cases at that
checkpoint. A further two-process synthetic-shell continuation closes process
one after the first family, loads settings and the saved parent afresh in
process two, then visibly cancels/reopens review and completes only the second
image plus TXT companion. It checks the retained parent and first receipt, two
distinct final child receipts, source/destination bytes, and the cleared saved
action. This qualifies a separate Python-process boundary, not the full
launcher or packaged executable. Changed-source and held-attempt UI recovery,
larger-batch responsiveness, live files and human comprehension remain open.
This is stronger journey evidence, not full `UI-06` acceptance. A later
changed-source route now refuses a modified unstarted TXT companion, retains
the first completed image/receipt, exposes restore-or-discard-all guidance in
the result row and footer, and exercises cancel then deliberate discard.
Eight dark and eight light supported-1080p captures under
`.tmp/ui-review/20260928-saved-add-changed-dark-02/` and
`.tmp/ui-review/20260928-saved-add-changed-light-01/` have no reported geometry
issues; the refusal states were inspected. A further visible-control route now
uses the actual Add Images menu and file chooser after discard, previews the
changed second file, cancels once, reopens, deliberately copies it, and reads
back a new parent and receipt without replaying the first. Thirteen dark and
thirteen light supported-1080p captures at
`.tmp/ui-review/20260928-saved-add-fresh-dark-final/` and
`.tmp/ui-review/20260928-saved-add-fresh-light-final/` report no geometry issues;
the refusal and fresh-preview states were inspected. The result row now
separates safe completed work from the two next-step choices. Held-attempt
recovery, larger-batch responsiveness, live files and human comprehension
remain open.

This ordinary inspection exposed a separate `UI-06` footer-density finding:
the global footer repeated the saved Add error and recovery guidance in one
clipped line. The shared footer now shows the supplied first line or an
authored short outcome while retaining the full message in More Status,
tooltip, accessibility announcement and status-bar state. A short fully
visible notice no longer offers a redundant More Status button; narrowing the
window restores it if the text becomes elided. Saved Add points to Review
Saved Add and its complete recovery detail uses separate lines. The connected
route opens and closes More Status without changing the retained selection.
Fourteen dark and fourteen light supported-1080p captures at
`.tmp/ui-review/20260928-footer-final-dark/` and
`.tmp/ui-review/20260928-footer-final-light/` report no geometry issues; the
collapsed and expanded states were inspected. Forty-two focused shared-footer
tests pass. A synthetic shell smoke is retained at
`.tmp/ui-review/20260928-footer-smoke-final/`; it does not establish human
comprehension or live-file behavior.

The fresh Add Images preview had a separate scan-cost defect: its long exact
destination root was styled as a headline, while readiness, skipped duplicates,
attention and disk capacity shared one wrapping headline. It now follows the
existing Move-to-Library destination-card hierarchy: the named destination and
visible role/root sit together; Copy/Move readiness is one short line; required
and available space are a quieter separate line. Nonzero skipped/attention
counts remain prominent, and the selected family's complete paths remain one
disclosure away. Forty focused import tests and the real-entry saved-Add
discard/reselect route passed synthetically in dark and light themes; captures
are retained at `.tmp/ui-review/20260928-add-preview-summary-dark/` and
`.tmp/ui-review/20260928-add-preview-summary-light/`. The route retains exact
receipts and cancellation, but not live-file or human-comprehension proof.

## Alpha feedback: Model Locations, preparation and connection density — 2026-09-28

**`UI-06` Libraries & Storage continuation:** ordinary image libraries, image
folders, two separate history authorities and protected resize destinations
were still stacked in a single long Setup scroller after Model Locations was
separated. The page now has five named task destinations; each existing folder
group keeps its own draft, Save, Discard and status outside its local detailed
scroll. Setup search selects the exact task before revealing its target.
Related policy links sit beside their owning task rather than forming another
launcher-only section. The old Training Resource Folders shortcut duplicated
Trainer Setup's action, so only Trainer Setup remains in the trainer task.
A synthetic real-shell route navigates the tasks,
saves an incoming-folder preference to a test-owned settings file, reads it
back, refuses an overlapping Recycle Bin path without losing its draft, and
independently discards a pending resize destination. Six dark and six light
supported-1080p captures at
`.tmp/ui-review/20260928-setup-storage-dark-final4/` and
`.tmp/ui-review/20260928-setup-storage-light-final4/` report no geometry issues;
the inspected folder and saved-result states show the task list and local
Save/status without a page-length scroll. History Save/failure recovery,
packaged behavior, smaller windows and human comprehension remain open.
The separate modal Folder Locations editor subsequently adopted seven named
tasks instead of stacking image, history, model, Fast, analysis and resize
settings in one scroller. A contextual synthetic route switches visible tasks,
retains an incoming-folder draft, opens advanced model destinations, saves and
reads back only that folder preference, and leaves without another Save prompt.
The model-import handoff opens directly on New model folders; the first incoming
folder retains its focused single-task dialog. Six dark and six light modal
captures at `.tmp/ui-review/20260928-folder-modal-dark-02/` and
`.tmp/ui-review/20260928-folder-modal-light-02/` fit a supported 1080p desktop
without geometry findings. Fast-policy failed Save selects Fast storage and
retains the correction. Model folders and Fast storage still save atomically;
other group authorities remain independent. History write/recovery,
smaller-window layout, packaged behavior and human comprehension remain open.
Product fit: the clearer image-collection setup reuses Setup navigation and
existing folder editors while preserving independent saves, protected history,
and explicit recovery.
The affected Setup-folder subset passed, as did the existing first-library and
Model Locations journeys. A broader `test_setup_polish.py` run stopped after
98 passes on the separate Dataset stand-in
`test_dataset_selection_queues_record_read_instead_of_blocking`, which lacks
`_update_preparation_emphasis`; it does not test this storage layout.

The alpha's Model Locations page presented a 0 GiB cache cap as though it were
a usable default, left only 0.25 GiB free, and buried exact LoRA/VAE/encoder
placement and Save feedback below a large advanced table. A synthetic
Setup-entry journey now seeds 100 GiB and 20 GiB when tiering is first selected,
shows a role/family destination preview, and puts optional destination editing
behind a meaningful disclosure. Advanced storage offers an explicit no-fixed-cap
mode without bypassing the free-space reserve. A failed save names its error
instead of endlessly asking about unsaved folder changes. Four dark and four
light 1080p captures at `.tmp/ui-review/20260928-model-locations-dark-08/`
and `.tmp/ui-review/20260928-model-locations-light-02/` were inspected with no
reported geometry issues. Package/manual comprehension and actual SSD behavior
remain unverified.

**`UI-06` Model Locations sectioning continuation:** the page-length mixed
scroll now has three named working areas for new model folders, Fast storage,
and the independent analysis-model folder. Browse/Index Models stays in the
heading; model folders and Fast storage retain one shared draft and fixed
Save/Discard/status, while analysis retains its own Save. The folder and Fast
advanced tables scroll within their task instead of displacing its Save.
Visible Setup-entry navigation, seeded tier settings, destination examples,
advanced no-fixed-cap, saved readback, zero-cap correction, search-to-advanced,
and two independent unsaved drafts passed synthetically. Seven dark and seven
light supported-1080p captures at
`.tmp/ui-review/20260929-model-locations-sections-dark-final/` and
`.tmp/ui-review/20260929-model-locations-sections-light-final/` reported no
geometry issues and were inspected. Focused folder-editor, Setup search,
storage-policy and adjacent model-import consumer tests passed; the six-view
AI Setup tab regression reported no layout issue. No real SSD operation or
live library was inspected. An additional broad `test_setup_polish.py` run is
still red on independently reproduced
`test_dataset_edit_refresh_keeps_status_inside_active_selection`: its
`SimpleNamespace` stand-in lacks `_remember_history_target` now called by
`DatasetPage._run_data_editor_dialog`. This is a separate Dataset test-harness
repair, not evidence that the new Model Locations route failed.
Human comprehension, smaller-window layout, packaged-app behavior and actual
SSD capacity remain unverified, so broader `UI-06` acceptance stays open.

Dashboard's SwarmUI details toggle repeated its headline and timestamp while
hiding only a few distinct facts. The toggle is removed; version, update,
active-job and resource facts display inline only when available. Disclosures
remain appropriate for genuinely substantial controls, such as storage
placement policy. Other tiny/redundant disclosures should be logged under
`UI-06` during ordinary inspection rather than removed indiscriminately. A
synthetic ready-connection capture at `.tmp/ui-review/20260928-dashboard-ready-01/`
and the nine-page shell smoke at
`.tmp/ui-review/20260928-dashboard-inline-smoke-01/` were inspected; the smoke
reports zero geometry issues.

Full Prepare Images did save defaults on Start, but its footer was easy to
miss. A checked Save Defaults option now sits beside Start; clearing it is a
one-run choice. Cancel, Preview Impact and cancelled duplicate checks still
save nothing. The dialog's dark 960-by-900 capture at
`.tmp/ui-review/20260928-preparation-defaults-01/` was inspected; the connected
preparation/impact/preflight/Setup-return tests passed 85 cases. Human
comprehension remains open.

The duplicate preflight used a 23-point heading, three dense prose blocks,
one long result/statistics paragraph and a large stretched result area. It
now separates scope, match mode, result, fingerprint counts and Dataset
coverage, uses a compact heading/card, and calls its final action **Start
Preparation**. The actual action still rechecks the exact selected scope.
A synthetic dark capture at `.tmp/ui-review/20260928-duplicate-check-03/`
was visually inspected; the 12-test duplicate UI module passed. Compare this
with the shared Prepare dialog's fixed footer and explicit Next action. The
broader `qt_visual_test.py --duplicate-preflight` run produced five captures
then exited before finalizing its report, without a Python traceback; its
status remains running and is not counted as a visual pass. The focused
synthetic dialog capture and checks remain valid but do not explain that
native process exit.

The user's development build also showed a raw ONNX Runtime DLL import failure
only in an easily missed footer. Source now avoids importing ONNX just to match
existing AI Tag evidence, identifies native loader failures as systemic, shows
repair/restart guidance in Ingest/Dataset preparation, and offers Repair for an
installed shared AI Tag runtime in Setup. The host's official x64 Visual C++
prerequisite check passed, but that does not identify which native dependency
failed in the user's running development build or prove the optional profile runs.
After the report, this checkout's `data/runtime/python/python.exe` 3.13.15
successfully imported ONNX Runtime 1.26.0 from its optional site and listed
CPU/CUDA/TensorRT providers; the project `.venv` is Python 3.14.5 and has no
ONNX installation. The running build's exact executable/site remains unknown,
so neither observation reproduces or disproves its earlier failure. Manage AI
Tags now offers a read-only native import check in the current interpreter,
distinguishes an installed wheel from a loadable runtime and keeps Repair beside
failure. This is not a model inference or GPU-session check. Human recovery
and exact running-build qualification remain open; no private
images, Image Knowledge or Local Only files were inspected. The AI component
visual scope captured ten views and reported zero geometry issues at
`.tmp/ui-review/20260928-ai-runtime-repair-02/`; the installed-runtime Repair
action was visually inspected.

**Prepare Images named choices — `UI-06` / `UX-01`:** The shared dialog still
stacked optional Duplicate Finding below preparation controls in one scroll.
It now has visible Preparation Steps and Duplicates destinations. Fingerprint
creation remains available to Ingest, Dataset and the image editor; only Ingest
offers cross-library comparison. Switching retains both sets of one-run
choices, while their duplicate summary, checked Save Defaults choice, Preview
Impact and Start remain fixed. Starting a comparison still invokes its separate
review before any default save or image work. Twelve duplicate-dialog tests,
all nine connected setup-return routes, twelve impact tests and all 55 unified
preparation tests pass. The six-state dark duplicate-preflight visual run at
`.tmp/ui-review/20260929-preparation-sections-dark-final2/` and two light
connected Ingest routes at
`.tmp/ui-review/20260929-preparation-sections-light-final2/` report no geometry
issues. An earlier combined UI run appeared stalled after 17 results; a fresh
33-test combined run and a separate nine-route run completed without failure.
Seven broader-preparation failures were stale synthetic page stubs missing
current setup-return methods; the fixtures now model those methods and assert
their call boundaries. This restores the 55-test module but does not qualify
live image/model execution, packaged behavior or human comprehension.

The SwarmUI setup importer also exposed a long-scroll navigation issue:
source selection, exact resource matching and authored reusable content were
sequential but not all named. The one-preset route now labels those three
working areas, keeps exact matching optional, and leaves the main reusable
fields in the familiar shared composer. A selected source main model or VAE
can be matched through the canonical exact-resource picker; original names
remain inert and LoRA lists/weights remain visible only in import details.
The synthetic real-entry route reaches reviewed save and a separate draft in
dark and light at `.tmp/ui-review/20260928-swarm-exact-resource-dark-final/` and
`.tmp/ui-review/20260928-swarm-exact-resource-light-final/`, with zero reported
geometry issues. Human comprehension, keyboard wayfinding in a long dialog,
and multi-block resource matching remained open at that checkpoint under
`GEN-12` / `UI-06`.

**`GEN-12` combined-resource follow-up:** a combined SwarmUI setup previously
hid that matching step entirely, leaving checkpoint/VAE source associations
only as inert omission text. It now shows the same compact matching task after
combination. Differing names require an explicit contributing preset before
the shared exact-resource picker; equal names still identify separate source
presets, not a verified model. The user can leave either role unmatched, change
the source without carrying an old match, or reaccept an unchanged combination
without losing authored text and exact selections. Dark/light synthetic
Generate-entry routes at `.tmp/ui-review/20260928-swarm-composed-exact-dark-final/`
and `.tmp/ui-review/20260928-swarm-composed-exact-light-final/` save, reopen local
source details and apply to a separate draft with zero reported geometry
issues. The VAE picker requires visible compatibility-unknown inspection;
neither exact registry selection nor these captures proves runtime adapter
compatibility. LoRA lists/weights, task-specific settings, live SwarmUI
interchange and human comprehension remain open. Product fit: this reuses the
one canonical setup composer and model picker while retaining source evidence,
original files, exact save review and separate application authority.

**Cross-section follow-up:** When a screen contains unrelated tasks below a
long scroll, keep one short task index or named destination per task and local
Save/status/recovery within it, as now used by Setup folders and Model
Locations. Review each affected `UI_JOURNEYS.json` route for first-time
wayfinding and expert reachability. Do not add a show/hide button merely to
conceal one or two redundant lines; remove or condense those lines instead.

**SwarmUI importer section follow-up (2026-09-29):** The local-file importer
now has Source Presets, Model Matches, and Reusable Setup tabs instead of one
mixed scroll. Source selection or a reviewed combination opens the canonical
editable setup; optional exact matching retains its own destination, and a
failed or stale source read returns to source recovery without discarding
authored text. The existing Review/Save footer remains the one publication
boundary. Focused synthetic component and connected Generate-entry routes
exercise one-preset and composed paths, exact matching, save, reopened source
evidence, and separate draft application. Human comprehension and the
remaining `GEN-12` import/export scope are still open.

**Setup section-navigation paint correction:** A fresh synthetic main-window
capture exposed leftover folder-editor introduction and status text behind
Setup's section list. Setup reparents the editor's actual folder groups into
named task panes, but its unused container remained visible. That container is
now hidden while the reparented groups stay visible. The connected Libraries &
Storage route still switches tasks, rejects an overlapping Recycle Bin folder,
saves and reads back the intended group, and discards an independent resize
draft. Six dark and six light 1080p captures in
`.tmp/ui-review/20260928-setup-storage-ghost-dark/` and
`.tmp/ui-review/20260928-setup-storage-ghost-light/` show a clear left edge and
report zero geometry issues. A separate 30-view synthetic Setup/Rules discovery
pass at `.tmp/ui-review/20260928-settings-discovery-scroll-audit/` also reported
zero geometry issues; visible Setup folder and model-location tasks and Rules
sections keep unrelated work out of one continuous scroller. These captures
do not establish smaller-window or human wayfinding acceptance.

**Character/Outfit setup task navigation — 2026-09-29:** The previous single
scroller placed Saved Details, image-suggestion search and prompt/model editing
in sequence, making later tasks hard to discover. The composer now exposes
Saved Details, Image Suggestions and Edit Setup as named tasks with independent
scroll positions; setup name and Review stay in view. Copying chosen details
opens Edit Setup without saving or changing source knowledge. Focused UI and
separate Tag/Generate-entry journeys pass (35 + 15 + 10 checks). Synthetic
dark/light 980×820 captures at `.tmp/ui-review/20260929-character-tasks/`
show no geometry issues, but do not establish human novice/expert wayfinding or
real-library performance. `GEN-13` remains partial.

**Rules missing-Tag recovery — 2026-09-29:** A legacy/template merge rule with
a missing literal now offers Create Selected Tag in the retained Rule editor.
Canonical Tag Details saves independently and returns to the unchanged draft;
the rule still needs a separate Save. The connected synthetic main-window
route verifies original rule bytes before Tag save, Tag save without Rule write,
and a later visible Rule edit and saved readback. Companion routes cancel Tag,
cancel Rule after Tag save, and rename the created Tag without silently
substituting it. One-at-a-time picker and conversion-hold checks pass. Five
dark and five light 1080p captures at
`.tmp/ui-review/20260929-rules-tag-recovery-dark-03/` and
`.tmp/ui-review/20260929-rules-tag-recovery-light-02/` report no geometry
issues. `BUG-295` cross-store rule conversion remains blocked. Native
cancelled-preparation, external concurrent rule mutation during this handoff,
and human comprehension remain unqualified; the wider Rules journey stays
partial.

**`UI-06` Generate image-request footer:** the first-time blank request still
showed disabled Submit alongside Save, Open, Export, Show Next Step and Close.
It now defaults to the current next step and Close, keeps named Save directly
visible once the draft has work or autosave failed, and discloses explicit-file
Open Draft and Export through one More Draft Actions control. The same existing
buttons, busy gates, acknowledgment and submission authority remain intact;
Submit surfaces at review/prepared state, including its disabled acknowledgment
state. The synthetic main-window Generate entry opens the optional actions,
saves a named draft, starts a new request, reopens that exact file and reads
back its prompt and output choice. Nine dark and nine light supported-1080p
captures at `.tmp/ui-review/20260928-generate-footer-dark-01/` and
`.tmp/ui-review/20260928-generate-footer-light-01/` report zero geometry
issues; the blank, expanded and reopened states were visually inspected.
No generator ran. Human comprehension, runtime transitions and smaller-window
layout remain open. Product fit: this reuses Video's stage-aware action pattern
and the existing canonical request controls without changing the saved draft,
review or recovery authority.

**Generate alternatives candidate return:** the existing real-entry route
exposed a genuine handoff error: the selected candidate's source preparation
returned six values while the new image workspace required seven. It now
supplies the empty saved-records field for this source-free separate draft.
The route visibly returns from blocked readiness to its exact group, reopens
that group, chooses a candidate, saves and reopens a distinct draft, and reads
back its seed and prompt while the parent request/group stay unchanged. Nine
dark and nine light supported-1080p captures at
`.tmp/ui-review/20260928-generate-alternatives-return-dark-01/` and
`.tmp/ui-review/20260928-generate-alternatives-return-light-01/` report zero
geometry issues; selected and reopened draft states were inspected. No
generator, source image or live library was used. Candidate execution, stale
file recovery and human comprehension remain open.

The subsequent native-check UI captured 11 supported-1080p component states,
including the installed and simulated DLL-failure manager, with zero geometry
issues at `.tmp/ui-review/20260928-dev-runtime-check-04/`. The failure state
was visually inspected; its Check Again and Repair controls remain in view.

The next bounded novice dead-end correction connects native preparation failure
to that focused Setup capability. Ingest and Dataset retain exact accepted
images and one-run choices only for the current attempt, show partial results
first, then offer **Open AI Tag Setup** with low-level DLL text under Details.
Setup displays the observed failure rather than saying native load was never
checked. Its manager offers Check Runtime and reviewed Repair; readable rows
keep only Repair emphasized. **Return to Preparation** checks source
availability and reopens the canonical review with a separate Start. The dialog
states that a necessary application restart loses this in-session return; it
never promises silent retry or restoration of a transient draft after restart.
The two connected synthetic runtime-failure routes pass in both themes with
22 geometry-clean supported-1080p captures per theme at
`.tmp/ui-review/20260928-preparation-runtime-dark-07/` and
`.tmp/ui-review/20260928-preparation-runtime-light-05/`. The result and
manager states were visually inspected. Actual native repair,
the user's running development executable, live model inference, and human
comprehension remain unqualified. This narrows `UI-06` / `AUT-05`; it does not
close the broader preparation or cross-section UI acceptance.

**Training Setup density continuation:** A fresh synthetic retained-review
capture found a five-column handoff table whose rationale and correction text
was mostly elided, followed by one conjoined estimate/uncertainty paragraph.
The same advanced tab now compares setting, current request and state in three
columns; selecting a row reveals its complete reason and next check without
another disclosure. Workload, package/storage reserve, unmeasured time/GPU/
workspace needs and exact estimate assumptions have separate named rows. The
package gate headline is distinct from setting-only issue counts and manual
adapter context, so zero blocking *setting* issues do not imply that source and
permission review is complete. The ordinary collection/plan entry and saved
authority are unchanged. The section capture initially stopped because its
synthetic review omitted a draft store while asserting that Save Draft was
visible; the runner now supplies its already-created synthetic draft store.
The corrected baseline and revised 29-view dark/light captures have no reported
geometry issues, and the Setup states were visually inspected at
`.tmp/ui-review/20260928-training-setup-final-03/`. Fifty focused candidate-plan
and 26 embedded Training-page/collection-return UI tests pass. The connected
collection-to-saved-draft route now clicks a visible setting row in Training
Setup and reads its complete reason and next check. These are synthetic UI
and layout results, not a native trainer run, human comprehension or
large-library acceptance.

**Training Run and Evaluate orientation continuation:** The previously flat
Run tab mixed run reopening, experiment comparison, and older-review import;
its wide comparison action and large gap obscured the relationship among
tasks. Run now names each task. Evaluate separates visual comparison from
held-out validation, with a content-sized primary action. Prepare-only
catalog guidance no longer appears in their footer; active checks remain
visible across tabs. The empty
Experiments dialog now has a direct **Go to Prepare Training** action; a
filtered-empty list instead offers **Clear Filters**. The connected synthetic
Training > Run > Experiments > Prepare route closes the dialog and returns to
the canonical Prepare tab without creating a run. Thirty-one dark/light
supported-1080p captures at `.tmp/ui-review/20260928-training-run-sections-final-04/`
report no geometry issues; Run and empty Experiments states were visually
inspected. The shared Training page, experiment index, retained-review guards,
and training authority are reused. Live training/comparison, large-index
responsiveness and human novice/expert comprehension remain open under
`UI-06`; this sectioning does not finish the wider UI review.

**Local-generation Setup task hierarchy — `GEN-08` / `UI-06`:** SwarmUI Setup
previously stacked installation, lifecycle, model paths/import, backups and
updates in one action wall. It now presents four named tasks—Connect or
install, Run and status, Models and import, Maintenance—with one pane visible
at a time. The connection summary and contextual Return stay above those
tasks. Setup search and Dashboard handoffs select their relevant task; the
Generate handoff retains the exact saved request. Shorter introductions leave
ownership details beside Connect. This reuses the existing runtime manager,
Setup task-list pattern and original action/review dialogs; task switching
does not install, launch, delete, import or submit anything. A synthetic
real-shell Generate > Readiness > Save Plan and Open Setup > switch tasks >
Return route passes in dark and light at
`.tmp/ui-review/20260928-generation-swarm-journey-dark-02/` and
`.tmp/ui-review/20260928-generation-swarm-journey-light-02/`, four ordered
captures per theme with no geometry issue. Separate ready/unconfigured and
Setup-search visual runs cover 38 and 33 states, respectively. Actual runtime
installation/use, model-import completion, smaller-window behavior and human
novice/expert comprehension remain open; this is not acceptance of the whole
Generate or Setup workflow.

**Generate Results & Queue authority and hierarchy — `GEN-08` / `UI-06`:**
Selecting retained job B previously left job A's enabled verified-result
actions and protected preview on screen; recovering B did not clear A's pixels.
This was distinct from resolved `BUG-251`'s exact output-byte recheck. The
selector now precedes the preview, names the selected versus opened job, and
holds Preview, Finish, Ingest, reuse and outcome actions until the selected job
has an opened receipt. Selection and receipt replacement clear old pixels;
optional unsaved outcome fields stay with their original job rather than being
applied to another. Inactive cancellation and duplicate idle status text no
longer occupy the default results surface. This reuses the Generation receipt,
protected preview, history recovery, and Ingest byte-check authorities; choosing
a row still does not submit, recover, or alter a request automatically. A
synthetic real Generate-entry route opens and previews A, selects B by keyboard,
sees A's actions held, fails B recovery once, then explicitly retries and
previews only B with the request unchanged. Five ordered dark and five light
supported-1080p captures at
`.tmp/ui-review/20260929-generation-results-selection-dark-final-05/` and
`.tmp/ui-review/20260929-generation-results-selection-light-final-05/`
report no geometry issues. Focused regressions cover outcome draft separation
and reordered history refresh. Real generator output, an admitted Ingest
transfer, large-history interaction and human novice/expert comprehension
remain open; the broader `UI-06` journey remains partial.

**Generate Video named tasks — `VID-03` / `UI-06`:** The Video request,
final-output choices, registered components and separately saved local runtime
settings previously occupied one long mixed scroller. Three named destinations
now keep Request and Output, Model Components and Local Video Setup directly
reachable; each retains its existing controls and expert disclosures. One short
scope note distinguishes Save Draft (request plus models) from Save Local Setup
(paths and limits). Set Up Local Video selects its task before focusing the
first missing path or retained recovery control; a changed exact model points
back to Models, and invalid seed correction returns to Request. The fixed
stage-action/status footer, native request, registry and owned-runtime guards
are unchanged. Connected synthetic Generate-entry routes in dark and light
save/read back both authorities, cancel and retry model choice, refuse a changed
VAE, reselect its exact copy and preview setup. Captures at
`.tmp/ui-review/20260929-video-sections-draft-dark-01/`,
`.tmp/ui-review/20260929-video-sections-draft-light-01/` and
`.tmp/ui-review/20260929-video-sections-final-02/` report no geometry issues;
the request, model and setup states were visually inspected. Live ComfyUI,
large/long-label inventories, smaller-window behavior, output quality and
human novice/expert comprehension remain open.

**Generate Alternatives named tasks — `GEN-08` / `UI-06`:** The previous
creation form remained visible above reopened saved candidates and could imply
that its unsaved axis, values and draft-first choice described the saved group.
Create New Group and Review Saved Group now have distinct destinations; opening
a saved group displays its own summary without rewriting the separate builder.
A failed new-group save retains the previously opened group and shows the error.
The connected Generate-entry route changes an unsaved draft, reopens and checks
the original group, then saves and reopens a candidate-derived draft. Twenty-two
focused tests pass, and ten dark plus ten light supported-1080p captures at
`.tmp/ui-review/20260929-alternatives-sections-dark-compact/` and
`.tmp/ui-review/20260929-alternatives-sections-light-compact/` report no
geometry issues. Actual candidate execution, other comparison axes, stale-file
recovery and human comprehension remain open.

**Trainer Setup retained-generation recovery — `UI-06` / `TRN-04`:** The
Advanced Recovery section listed only the first 100 of up to 1,000 retained
trainer generations, so older setups could not be selected for rollback or
export. Bounded Previous/Next Generations controls now reach every supplied
generation without expanding more than 100 choices at once. Labels show the
full ID rather than a potentially identical prefix; the range and total stay
visible. Browsing makes no trainer change; exact rollback/export still require
their existing review and confirmation. A synthetic real Setup-entry route
opens Trainer Setup, reaches generation 205 through visible controls, reviews
rollback without applying it, and checks the full selected ID. Dark and light
1920 × 1080 shell / 940 × 760 dialog captures at
`.tmp/ui-review/20260929-trainer-generation-pages-dark-03/` and
`.tmp/ui-review/20260929-trainer-generation-pages-light-01/` report no geometry
issues. Live retained generations, selection across a concurrent storage
change, keyboard/screen-reader comprehension and human acceptance remain open.

**Components & Downloads named tasks — `UI-06`:** Ordinary Setup previously
stacked component setup, offline transfer and a technical inventory in one
scroller. Install or Repair, Offline Transfer and Technical Inventory now have
direct named destinations under the existing Components section. Offline
Transfer groups model packs, AI component packs and the local metadata tool;
the shared confirmed-setup queue and status remain outside those destinations.
Setup search selects the relevant destination before focusing its action.
Contextual AI setup still begins with only its relevant capability, and Show
Other Setup Options reveals the same named tasks without losing Return to
Preparation. A synthetic Setup-entry route cancels one model-pack import,
rejects a damaged pack without installing it, then deliberately retries a
verified pack and reads back exact model bytes; no network request occurs.
Dark/light supported-1080p Setup captures at
`.tmp/ui-review/20260929-component-tasks-dark-03/` and
`.tmp/ui-review/20260929-component-tasks-light-02/` report no geometry issues.
Actual offline hardware transfer, larger packs, live component installs and
human novice/expert comprehension remain open under `UI-06`.

**Describe Images named tasks - `UI-06`:** Setup previously stacked caption
model/device choices above description presets, instructions, length and
advanced generation controls in one scroller. Describe Images now opens on
Description Style, with a directly named Model & Device destination. Each
task has its own scroll position; Advanced Generation remains a disclosure
within Style, and both tasks retain the one Save AI Configuration and pending
status. Setup search selects the owning task before revealing GPU or a text
generation control. The contextual image-description setup return selects
Model & Device directly. A synthetic real Setup-entry route applies a preset,
switches tasks, saves/reopens its style, stages a GPU edit, opens Advanced
Generation and discards through the visible pending-Setup decision. Four dark
and four light 1920 x 1080 captures at
`.tmp/ui-review/20260929-description-tasks-dark/` and
`.tmp/ui-review/20260929-description-tasks-light/` report no geometry issues;
the first-time and expert states were visually inspected. Actual caption
execution, smaller-window behavior, larger labels and human comprehension
remain open; this does not complete the broader UI review.
The affected Setup description/search subset passed ten checks, and the
existing image-to-Setup return passed all eight parameterized routes. The
broader `test_setup_polish.py` run stopped at an unrelated Dataset test stub
missing `_remember_history_target`; it is not counted as a Setup regression
pass or silently repaired in this sectioning change.

**Review Center scope recovery - `UI-06`:** A saved question outside the
included libraries previously left a large empty state that sent the user to
Dashboard to find the global library selector. Review now offers Choose
Libraries in that state, opens the canonical scope chooser, and stays on the
same page. A connected synthetic shell route checks cancel leaves the saved
scope unchanged, then selects the question's library, sees the pending queue,
completes the exact question, and reads back Completed history. The route uses
the visible All Queue Quality control because its deliberately older synthetic
question is not a Meaningful Decision. Dark/light 1920 x 1080 captures at
`.tmp/ui-review/20260929-review-scope-dark/` and
`.tmp/ui-review/20260929-review-scope-light/` passed geometry inspection; the
scope-empty and revealed states were visually inspected. No question or image
changes when the chooser opens or is cancelled. Actual live-library scan
timing, larger queues, and human novice comprehension remain open under
`UI-06`; this is not overall UI acceptance.

**Rules Export Content / File Protection sectioning - `UI-06`:** The former
Exports & Protection scroller stacked two different decisions: a staged Dataset
export-rating boundary with its own Save, and an immediately saved policy for
backing up originals before later external writes. They now have separate,
directly named Rules destinations. File Protection states its immediate-save
behavior beside the control; the export draft survives task changes. Settings
search and contextual handoffs select the appropriate task. A connected
synthetic Rules-entry route stages export rating, changes backup mode, refuses
one export Save, deliberately retries it, and reads both persisted settings
back. Five ordered dark and five light supported-1080p captures at
`.tmp/ui-review/20260929-rules-export-protection-dark-03/` and
`.tmp/ui-review/20260929-rules-export-protection-light-03/` report no geometry
issues; the staged, protection, failed-save and corrected completion views were
visually inspected. Successful retry clears its own stale failure footer.
This reuses the existing settings authorities and Setup folder correction;
opening either task starts no export or file write. Actual Dataset export,
protected external-write execution, smaller-window comprehension, and human
novice/expert acceptance remain open. Resolved `BUG-156` retains its historical
broader policy-ownership result; this is an additional `UI-06` hierarchy fix.

**Video exact-job recovery after a draft edit - `VID-03` / `UI-06`:** The
Video workspace previously discarded its prepared adapter when a user edited
the draft after a submitted job ended. It still promoted **Recover Job**, but
that button could only refuse recovery; the workspace has no job chooser.
The submitted job now retains its own adapter context. Draft edits still
invalidate new submission, while exact-job recovery and shutdown reconciliation
use the submitted context. A failed recovery leaves the same job available for
deliberate retry; an edited draft labels recovery as belonging to the earlier
request, and verified recovery puts result actions ahead of recovery.
The synthetic Generate > Video route submits, receives an uncertain outcome,
edits the prompt, expands/collapses expert actions, recovers the original job,
saves the edited draft and reads it back. Eighty-four affected Video UI,
shutdown, execution and journey tests pass. Four dark and four light
1920 x 1080 captures at
`.tmp/ui-review/20260929-video-job-recovery-02/` report no geometry issues;
the edited/uncertain and verified-result screens were visually inspected.
This is not native Comfy execution or proof of human comprehension, and the
broader Video journey remains partial.

**Guided Setup Locations task navigation - `UI-06`:** The first-run Locations
step previously placed named-library administration above incoming, Problems,
Recycle Bin and AI model folders in one mixed scroller, then put the combined
validation report at the bottom. It now offers three named destinations under
the same Next / Save and Continue Later checkpoint. A one-line readiness
summary stays visible; Check Locations reveals grouped details on demand.
Changing a folder marks those details stale. An invalid Next or pause keeps
the staged values, selects the task and field needing correction, and shows
the exact issue; switching tasks saves nothing. The synthetic Dashboard-entry
journey visibly fixes an unavailable library, refuses an overlapping incoming
path, corrects it, inspects the optional AI folder, pauses, reopens saved
values and finishes without scanning or creating folders. Dark/light 980 ×
720 dialog captures under `.tmp/ui-review/20260929-guided-location-tasks-05/`
on a supported 1080p desktop report no geometry issues; the library,
incoming-error, AI-folder and saved-return states were visually inspected.
Actual storage behavior, small-window layout and human novice/expert
comprehension remain open under `UI-06`.

**Tag Details relationship tasks and mixed-save recovery - `UI-06`:** The
Relationships tab stacked names, derivation, reusable policies, semantic links
and an advanced workbench handoff in one scroller. It now names four tasks
before their content: Other Names, Base & Composition, Allowed Details and
Meaning Links. The short two-line reusable-policy Details disclosure was
removed; applicable value-scope summaries use plain language instead of a
bracketed technical pattern.
Allowed Details is a separate immediate relationship save, while ordinary Tag
fields use Save Tag. The former policy-failure handler reloaded the whole Tag
record, silently clearing a pending Tag draft. It now refreshes only the
policy control and shows local failure/retry guidance without rebasing or
discarding other fields. A successful policy write also states when Save Tag
remains due. The connected synthetic exact-search route visits named tasks,
refuses one policy save, retries, saves and reopens the Tag note, and exercises
draft discard. Final dark/light supported-1080p captures at
`.tmp/ui-review/20260929-tag-relationship-tasks-dark-10/` and
`.tmp/ui-review/20260929-tag-relationship-tasks-light-10/` are recorded in
`UI_JOURNEYS.json`. Live System Knowledge, smaller-window and large-vocabulary
behavior, the existing modal-lifetime geometry boundary and human novice/expert
comprehension remain open; this does not complete `UI-06`.

**Local Training missing-setup return - `UI-06` / `TRN-04`:** The preparation
dialog formerly claimed a saved trainer was available whenever a resolver
existed, then told a new user to choose resources in Setup with no action to
reach it. It now checks honestly, links to canonical Trainer Setup, and provides
Return to Training Preparation without closing the pending run or loading
settings automatically. Incomplete requests cannot start preparation; exact
manual software locations remain in Advanced. A synthetic controller route
covers the missing selection, Setup opening and explicit return with pending
fields unchanged and no training or installation. Four dark and four light
supported-1080p component captures under
`.tmp/ui-review/20260929-trainer-return-dark-05/` and
`.tmp/ui-review/20260929-trainer-return-light-04/` report no geometry issues.
The complete real-shell Training entry, saved trainer/resource readback,
preparation review, native qualification and human comprehension remain open.

**Generate Advanced task navigation - `UI-06` / `GEN-08`:** The former shared
scroller mixed reviewed image/Outfit fragments and the full request JSON editor,
then followed both with different Apply decisions. These are separate pending
edits over one saved generation draft, not independent durable Saves. Advanced
now offers **Reusable Prompt Text** and **Full Request JSON** as named tasks,
each with its own explanation, feedback and nearby actions. A source-free
request with no fragments starts on JSON, while available Outfit details lead
with reusable text. The connected synthetic Generate entry stages pending JSON,
applies checked Outfit text, cancels stale JSON replacement, discards only the
JSON and reopens the saved exact prompt and provenance. Dark/light supported-
1080p captures are at `.tmp/ui-review/20260929-generate-advanced-tasks-dark-01/`
and `.tmp/ui-review/20260929-generate-advanced-tasks-light-01/`; both report
no geometry issues. This is a wayfinding correction, not model execution,
adapter-compatibility or human-comprehension qualification.

**Model Usage task separation - `MOD-01` / `UI-06`:** The Models Storage
dialog formerly mixed successful-use tracking/reset and selected-model
retention in one surface: reviewing retention placed its confirmation beside
the unrelated tracking controls. It now has **Placement and Retention** and
**Successful-use History** tasks. Confirmation stays with the active task;
switching preserves a pending review and signals where it waits. Exact paths
and reasons now open from Show Selected Model Details instead of filling the
default placement view. A save
refreshes the registry while retaining the other task's unsaved choice and
selected model. A connected synthetic Models Storage ribbon/overflow route
reviews companion retention, stages tracking, saves each separately, then
reopens both saved values. Focused tests cover token-stale refusal and parent
close. The 20 dark/light views in
`.tmp/ui-review/20260929-model-usage-tasks-08/` report no geometry issues;
placement and history reviews were inspected. The same visual pass exposed
and corrected the shared Advanced Storage Options label's casing. Ordered
real-entry captures, larger inventories, live use, connected stale recovery
and human comprehension remain open.

**Trainer Setup Advanced tasks — 2026-09-29:** The Advanced pane previously
placed existing installations, manual export, offline import/export, recovery,
and long software/license evidence in one mixed area. It now offers four named
tasks: Existing Software, Offline Transfer, Recovery, and Software Details.
The same paged exact-generation picker stays beside Export or Rollback in its
own task; switching tasks retains selection and a pending Guided review.
Failure offers Open Recovery, while Software and License Details opens the
evidence task directly. The export review now names the exact generation and
pack filename up front while keeping the full destination in one-click exact
details rather than a long JSON/path paragraph. The synthetic Setup-entry
route pages to generation 205, reviews rollback without applying, then opens
Offline Transfer and separately reviews export with that selection intact.
Focused tests and seven ordered captures each in
`.tmp/ui-review/20260929-trainer-advanced-tasks-dark-04/` and
`.tmp/ui-review/20260929-trainer-advanced-tasks-light-04/` pass with no
reported geometry issues. The task split reuses Setup's named-task navigation
and the existing guarded plan/queue, without changing trainer files. Native
repair/export, live retained installations, smaller-window behavior and human
novice/expert comprehension remain unverified.

**Anima local trainer return and density — 2026-09-29:** Anima's named Local
Setup task had a dead end when the saved trainer was missing: the message
pointed to Setup without an action, while four software/destination paths were
all shown to a new user. It now offers Open Trainer Setup and an explicit
return to the same pending review. Run destination/name remain visible;
manual source, environment, and Python folders are one disclosure away. A
missing selection is explained beside the setup choice, not only in the
truncated status footer. The synthetic controller route preserves the pending
name/output, does not prepare or launch training, and keeps Check Readiness
disabled until valid input locations and run name exist. Dark/light 940 × 760 captures in
`.tmp/ui-review/20260929-anima-readiness-dark-01/` and
`.tmp/ui-review/20260929-anima-readiness-light-01/` report no geometry issues;
the missing-state captures were visually inspected. Trainer-selection save
and readback, real-shell package entry, native execution, and human
novice/expert comprehension remain open.

**Models folder-scan recovery — 2026-09-29:** A failed or stopped folder scan
left Add Model Files claiming to be scanning, with an empty assignment grid
and unrelated single-file advice in the footer. The chosen root is now retained
only for an explicit Retry Folder Review. The local error shows the exact
reason and a separate Choose Another Folder action; normal assignment controls
return only after a successful fresh review. A Setup-entry synthetic route
fails once, retries, declares mixed types/families, approves registration and
reads back the exact saved records without source changes. A focused
in-flight cancellation/retry test confirms that stopping the scan registers
nothing. Dark/light supported-size captures in
`.tmp/ui-review/20260929-model-folder-retry-dark-04/` and
`.tmp/ui-review/20260929-model-folder-retry-light-03/` are geometry-clean;
the failed states were visually inspected. Live folders, long errors, multiple
simultaneous review entries and human novice/expert comprehension remain open.
Five focused recovery/registration variants pass. A broader ordered Models UI
module stalled at its storage-usage case after 11 progress dots; that case
passed alone, so the ordered-run cause is unproven and is not counted as a
broader module pass.

**Generate verified-result Incoming Images recovery — 2026-09-29:** The
existing Send Verified Results handoff returned to Generate after a missing
Ingest folder, hiding the Ingest page's already-created folder-repair action.
Results & Queue now keeps the exact result and offers Choose Ingest Folder
beside the failed send. The canonical contextual folder editor shows only
Incoming images, not unrelated storage fields; Save changes no image and a
fresh Send is still required to recheck the receipt. Focused synthetic tests
cover refusal, visible repair, no automatic import and two exact-result checks.
A real-shell synthetic Generate entry now opens an actual retained verified
job, refuses the missing folder, uses the focused modal's visible Save, and
deliberately Sends again to the real Ingest copy review. The completed copy
preserves original image and sidecar bytes, retained job recovery, raw
generation records, source lineage and `needs_review`; prompt text does not
become confirmed tags or description. The Ingest completion offers Review
Added Images even when the current filter hides the new card. Six dark and
six light supported-1080p captures at
`.tmp/ui-review/20260929-generate-ingest-folder-dark-09/` and
`.tmp/ui-review/20260929-generate-ingest-folder-light-09/` report no geometry
issues; the review and completion views were visually inspected. Actual
generator execution, live storage, larger labels and human comprehension
remain open.

**Generated-result card status follow-up — 2026-09-29:** The connected
Generate-to-Ingest capture exposed an intact generated image carrying a red
**Problem** badge merely because it had no confirmed Tags. The shared
Ingest/Dataset classifier now calls this an orange missing-content preparation
gap, keeping the high-severity completeness finding, score, and readiness block
separate from the card's integrity meaning. Pending source/AI findings still
take review priority; genuine Tag contradictions remain red. Safe simple old
red cache rows are adapted without rereading authority, while ambiguous rows
get fresh assessment. The synthetic route now shows the imported item in its
populated stage with no false Problem badge; final dark/light supported-1080p
captures are under `.tmp/ui-review/20260929-generate-ingest-status-dark-final/`
and `.tmp/ui-review/20260929-generate-ingest-status-light-final/`. The 231-test
shared-state, cache, card, filter and connected-route run passed; live-library
scale and human comprehension remain open.

**Reusable-Tag builder task separation — 2026-09-29:** Rules & Automation's
Build Reusable Tags dialog still placed pattern assembly, selected-selector
values, optional exclusions/run limits and validation in one outer scroller.
The builder now has Build Tag Pattern and Limits and Exclusions destinations;
pattern/selected-value correction stays together and the validation plus
Preview action remain fixed. Its introduction says this reviewed vocabulary
supports image identification and training-caption preparation but does not
tag images. The same in-memory draft survives task switching and reaches the
existing explicit expansion review. Focused builder and downstream UI tests
pass; dark/light natural-size dialog captures under
`.tmp/ui-review/20260929-tag-template-tasks-dark-final-04/` and
`.tmp/ui-review/20260929-tag-template-tasks-light-final-04/` were inspected and
report no geometry issues. A connected synthetic Rules → Templates route now
uses visible controls to cancel one review without a write, then approves a
disabled template and reopens its exact pattern, selected result and run limit.
It exposed a tuple/list semantic read-back mismatch that had safely rolled
back every structured approval; `BUG-303` records the correction. The expansion
preview now leads with its image-identification/training-caption purpose, and
the saved list sits immediately below concise guidance instead of below a
large empty region. Technical matching details remain accessible. Twelve dark
and twelve light 1080p captures under
`.tmp/ui-review/20260929-tag-template-connected-dark-final2/` and
`.tmp/ui-review/20260929-tag-template-connected-light-final2/` were produced;
representative decision and saved-result states were visually inspected. This
journey remains partial for large-value sets and human novice/
expert comprehension. Approval still creates no Tags, image facts, or training
outputs.

**Saved trainer return continuity — 2026-09-29:** A connected SDXL controller
route exposed that explicitly loading a newly available saved trainer replaced
the pending run name and output folder with Setup defaults. Anima used the same
replacement behavior. Both now fill trainer prerequisites while retaining any
already-entered run name and output folder; blank fields still receive saved
defaults. The SDXL route visibly returns from Setup, loads the trainer, inspects
Advanced software locations, prepares the unchanged run, and makes Review
Training Run the single primary next action. Forty-nine focused SDXL/Anima/
navigation tests pass. Six dark and six light synthetic 940 × 760 captures in
`.tmp/ui-review/20260929-trainer-return-preserve-{dark,light}-03/` were inspected
for action placement and pending-field readability. The loaded Anima state in
`.tmp/ui-review/20260929-anima-preserve-{dark,light}-03/` was also inspected;
its readiness next step and status fit in both themes. The new selection becoming
available is simulated in this earlier controller route; the connected Setup
save continuation below covers selected-resource read-back. Real-shell package
entry, native preparation and human comprehension remain open.

**Verified Trainer Setup save returns to the run — 2026-09-29:** Choosing a
trainer led to a separate resource-save dialog, but its completion previously
closed without a visible return or reload step for the pending training run.
The verified save now returns to the same SDXL or Anima preparation with its
entered run choices intact, and names **Use Saved Training Setup** without
implicitly loading or starting anything. Cancelling returns without a saved
claim. The SDXL synthetic route uses visible chooser, plan, confirmation,
resource-save, reload and preparation controls; its software-health queue
result is simulated, but the selected trainer/resources are saved and read
back through the canonical service. The route cancels one resource choice,
returns without a saved claim, and retries before saving. Eight ordered dark
and eight light captures at `.tmp/ui-review/20260929-trainer-saved-route-dark-09/`
and `.tmp/ui-review/20260929-trainer-saved-route-light-05/` report no geometry
issues. The resource dialog was inspected at its natural 780 × 350 size, and
the returned footer no longer shows stale opening text. Anima's distinct saved,
cancelled and loaded states were inspected in both themes at
`.tmp/ui-review/20260929-anima-preserve-{dark,light}-06/`; its recovery copy
names the unchanged run without repeating the Setup instruction in the review
summary. Real-shell package entry, native health/training, and human
comprehension remain open.

**Training package image/caption pairing — 2026-09-29:** The later SDXL
trainer review named image effects and exact captions but provided no way to
see the image being reviewed. Its Images & Captions task now pairs the selected
verified package artifact with a protected, read-only image preview. Exact
caption comes first; image effects and hashes remain inspectable beneath it.
The preview checks the chosen image and caption bytes against their recorded
SHA-256 values before displaying them, refuses changed or missing artifacts,
and clears with selection/filter/recipe changes. Corrections to Image
Knowledge or caption choices require training-data review and rebuilding the
frozen package; this review writes neither.
The shared one-image gallery matches the earlier Training candidate review
instead of introducing another image viewer. The connected synthetic Training
route selects two packaged images through visible controls and checks each
caption/image pairing. Final dark and light 1080p captures are in
`.tmp/ui-review/20260929-training-package-image-{dark,light}-final3/`;
representative states were visually inspected without clipping of the image,
caption, effect columns, or next action. Native training, live-library content,
and human novice/expert comprehension remain unverified.
