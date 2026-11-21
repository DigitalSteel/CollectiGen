# Contextual history and versions

## Status, ownership, and product fit

Accepted product direction on 2026-09-15; H1 interface frozen for implementation
on 2026-09-18. Explicit source/storage configuration now passes its focused
checks; browser and producer integration remain open. `HIST-01` in the
[roadmap](ROADMAP.md#contextual-history-and-selective-restore) owns shared
history, saved-data versioning, selective restore and replacement of blind
Undo. `EDIT-01` owns protected image-version storage and editing integration;
it consumes the same browser and restoration contract. The roadmap alone
owns priority, milestone sequencing, acceptance and completion.

Product fit: make collection, knowledge correction and image editing recoverable
through inspectable earlier states and exact restoration choices, reusing the
operation journal, canonical writers, shared galleries and recovery services
without weakening user authority, raw evidence, lineage or Local Only boundaries.

The Volume Shadow Copy analogy describes the experience of browsing previous
states and recovering selected content. This is application-managed versioning,
not Windows VSS integration, filesystem-wide snapshots, continuous recording of
external edits, or automatic whole-library backup. Local history is not a claim
of protection against loss of the disk containing both originals and versions.

## Replace blind Undo

History & Versions is the primary recovery route for saved changes. Delivering
another history window while leaving ambiguous saved-operation Undo controls
in place does not satisfy this feature. Inventory every menu, button, shortcut
and completion action that can reverse saved changes, with its writer and
recovery path. Migrate each to the shared contextual browser or an exact named
restore preview before declaring its workflow complete.

An optional shortcut must identify the operation, affected items and data, then
open the same preview; it cannot execute whichever transaction happens to be
latest. A scope change, restart or newly completed background operation must
never silently change the target. Preserve keyboard access and the ability to
recover while replacing controls. Native text Undo and clearly scoped unsaved
editor Undo/Redo remain editing conveniences; label pending versus saved state
and preserve Save/Cancel. Emergency crash recovery remains available even if
the history browser cannot load.

## Context and comparison

Use one shared History & Versions surface, opened through the owning workspace
ribbon, image context menu, or a link beside the affected result. Apply current
workspace, library, selection and data-category filters visibly; users may widen
them deliberately. Per-image history follows identity across supported moves,
not just its current pathname. Identical bytes in two libraries do not alone
prove they are the same image. Batch entries expand to their exact members.

Offer **Changes** (what happened and why) and **Versions** (the recorded state).
Show time, manual/automation/tool origin where recorded, operation, status,
scope and available restoration coverage. Dates are display/filter values;
stable version/transaction relationships determine ordering and identity.
Do not infer an actor, reason or missing historical state. Distinguish no changes,
not loaded, not recorded, expired, missing, corrupt, unavailable and unsupported.

The comparison shows historical, current and proposed values. Let users select
items and supported fields/facts, then **Restore Selected Data**; offer
**Restore Complete Version** only when its complete advertised scope is available.
Show exact additions/removals/replacements, counts, dependent changes, held items
and untouched categories. Selection across result pages stays explicit.

Example acceptance journey: a batch changes Tags and Descriptions on 100 images;
the user restores only historical Descriptions on seven selected images while
preserving all Tags, newer unrelated edits and the other 93 images.

Image versions show thumbnails, date, operation, dimensions, format and size,
with current-versus-selected side-by-side comparison and an optional overlay.
Provide **Restore This Version** and **Create Separate Image from This Version**.
Disclose pixels, Image Knowledge, TXT, embedded Metadata and companion-file
effects independently, including properties physically coupled to the raster.
Preview/restore/cancel and progress stay beside the selected version, following
the [shared command-placement rules](UI_AND_DATA_DESIGN.md#ribbon-command-placement-and-reuse).
Use the shared content-safety display policy, keyboard navigation and accessible
labels; thumbnails must not reveal content hidden in the originating workspace.

## Version records and capture

Extend the existing `core/operation_journal.py` foundation and link specialized
recovery manifests. History is historical evidence; current canonical stores
remain the authority. A rebuildable local query index must not become a second
Image Knowledge or System Knowledge database. Keep version payloads and indexes
outside portable per-image records, apart from concise stable references.

Capture at meaningful committed boundaries: saved edits, applied review or
automation decisions, completed batch members, and protected image changes.
Retain the verified pre-change state before mutation and the verified result
afterward; publish success only after the canonical write and history commit
are consistent. Track interrupted/failed work explicitly. Capture an initial
baseline when admitting an existing record, without inventing earlier versions.
No-op saves create no duplicate version; keystrokes are not durable versions.

Records require stable entity/version/operation IDs, parent/base references,
schema, exact affected scope, origin/reason when known, integrity fingerprints,
capture/completion status and references to immutable payloads. Preserve explicit
absence/deletion, unknown fields, exact raw evidence and applicable review state.
Keep a distinction between each item's consistent saved state and a batch that
partially completed; do not claim a global point-in-time library snapshot.

Reuse content-addressed snapshots for structured data; avoid duplicating image
bytes for Tag/Description changes. A delta implementation must retain and verify
all reconstruction dependencies. Image content and complete owned-family versions
use the `EDIT-01` protected backup location. Storage metadata links the two
without placing absolute machine-local backup paths in portable knowledge.

Existing journals and manifests are admitted only after schema, identity,
integrity and coverage checks. Missing or already-pruned historical payloads
remain visibly unavailable. Unknown future versions are held read-only. Legacy
exact-recovery handlers remain reachable until their replacement is qualified.

## Restoration and authority

Build an immutable preview from the selected historical version, current exact
state and selected restore scope. Revalidate all of them immediately before
writing. Refuse stale previews, missing/corrupt payloads, collisions or unsafe
destinations; never fall back to latest-operation Undo or last-writer-wins.

Restore only explicitly selected fields through their canonical domain writers.
Preserve later unrelated data. Show later changes to selected data as conflicts
requiring a deliberate current-versus-historical choice. Dependencies such as
Tag identity, subject/context ownership, character assignments, relationships,
confirmed absence and review decisions form valid restoration units; explain
required companions or hold the selection rather than creating dangling or
contradictory state. Global System Knowledge restoration remains a separate
explicit authority decision, never a hidden side effect of per-image restore.

Protect the current state first and append the restore as a new version linked
to its source; retain both prior branches. Never rewrite history or erase newer
versions to move a pointer backward. Restoring an older value records the user's
present restoration decision rather than attributing it to a past actor.

For pixels, offer the matching recorded image-family state and a separately
reviewed data selection. Explain that newer Tags/Descriptions or derived results
may no longer describe restored pixels. Preserve exact source evidence and
lineage; never silently transfer confirmed facts onto different content, promote
old unreviewed evidence, or regenerate TXT/Metadata without selected authority.
If pixel and companion changes cannot be separated safely, show the complete
required unit or hold it. Do not promise arbitrary combinations are restorable.

Restoring in place preserves the managed image identity and records a new content
version. Creating a separate image creates a new identity with source-version
lineage, collision checks and the normal unreviewed Ingest handoff. Neither
action changes frozen training packages, plans or previously produced artifacts.

Use backups, domain validation, atomic publication, semantic/byte read-back as
appropriate, rollback and restart recovery. Hold all coupled authorities for a
linked restore. Reuse qualified family-move/registry/projection recovery rather
than translating every operation into an arbitrary JSON patch. Batch preview
states transaction granularity; cancellation stops at safe boundaries and reports
completed, held and pending items with retry/restore choices, never false global
atomicity. Failed restoration must leave the current state intact or expose its
exact recoverable interrupted state.

## Storage, retention and privacy

Setup owns version-storage configuration; the shared manager shows availability,
per-image/per-version and total disk use, with shared-payload accounting explained.
Backup roots are separate from libraries, Ingest, Problems, recycle and caches.
Protect originals before replacement; unavailable, unsafe, full or read-only
backup storage blocks protected writes while browsing and previews remain usable.
Failure to record required saved-data history likewise cannot become silent
success; recover or refuse the participating write.

Expose retention and exact cleanup previews. Optional automatic retention starts
disabled; the journal's existing bounded retention is not silently inherited as
the policy for new user-visible versions. Protect current versions, pending
recovery payloads and every referenced reconstruction dependency. Deleting obsolete
versions requires explicit reviewed scope and recoverable cleanup; show which
restoration points will disappear before applying. Never delete the live image
as a version-cleanup side effect. Preserve audit explanations of expired history.

Local Only protection follows every version, thumbnail, index, manifest and log.
Protected payloads and revealing records stay within the designated Local Only
zone; a general backup directory is not permission to export them. Keep private
history local for shared libraries, retain per-machine rebuildable indexes and
do not introduce shared SQLite or a contended shared journal. Rich team audit
continues to belong to `COLLAB-01`. Development and validation use synthetic data.

## Coverage and verification contract

### H1 interface and writer coverage baseline — 2026-09-18

This baseline fixes the shared boundaries before implementation. The types below
describe the contract, not a claim that the runtime or UI is already available.
H1 covers saved Image Knowledge in Ingest and Dataset. Current per-image records
remain authoritative; the journal and snapshots preserve historical evidence.

| Interface | Required boundary |
| --- | --- |
| `HistoryScope` | Explicit zone, library and authorized locator/store. No implicit general user-data fallback. Reject unknown authority before reading payloads. |
| Configuration admission | Explicit per-machine source/storage binding, exact current privacy role/schema and protected-folder inputs. Pure resolution grants no file access; an admitted write checks current settings under the shared settings publication lock before taking history locks. |
| Entity registration | Immutable journaled UUID and locator binding outside Image Knowledge. Content hashes are evidence, never proof that copies or reused paths are one entity. Follow supported moves only through verified move receipts; hold ambiguous bindings. |
| `VersionRef` | Stable entity/version/operation IDs, parent and restored-from references, schema, exact coverage, payload digests, recorded provenance and completion/recovery status. Sequence determines ordering. |
| Paged query | Keyset metadata query over a disposable per-machine index. Index rebuilding is explicit, bounded and restartable; ordinary single-image queries do not parse the whole journal. |
| Snapshot admission | Check authority, identity, schema, digest syntax, containment and size before payload loading; validate content integrity before comparison or restoration. Unknown schemas remain read-only. |
| Capture | Prepare verified pre-state and intent before the canonical write, read back the result and commit its version. Preserve missing/null/deleted distinctions and exact unknown/raw evidence. Deduplicate semantic no-ops; first admission records an honest baseline. |
| `RestorePreview` | Immutable exact items, historical/current/proposed typed units, source versions, current/history tokens, dependencies, conflicts and excluded effects. Revalidate immediately before writing. |
| Restore result | Per-item canonical writes, safe cancellation boundaries and explicit completed/held/pending outcomes. Every successful restore adds a new version, protecting current state and retaining its restoration source. |

Participating normal saves and direct stale-recovery writes share the capture
boundary. Serialize their validation/write/commit interval within the actual
scope without holding locks through dialogs. Recheck nonparticipating changes;
do not claim stronger exclusion than the writer can enforce. Interrupted work
must reconcile an exact known before/after state or hold a divergent current
record for recovery. A canonical write followed by a failed history commit is
not silently reported as successful capture.

Canonical writers initially participate through an explicit H1 operation
context. This avoids silently enrolling unrelated callers; it does not excuse
missing contexts on any H1 consumer below. Legacy journal callers retain their
existing behavior. H1 storage opts out of automatic pruning; the existing
50-operation retention limit is not the new version-retention policy.

Descriptions are valid typed restoration units with their necessary recorded
decision/policy dependencies. Preserve unselected Tags, raw generator evidence,
unknown fields and later unrelated changes. Canonical tag normalization must not
change unselected facts during a Description-only restore: prove preservation or
hold the item. Context, character and linked authority dependencies are selected
as valid units or explicitly held. Never implicitly regenerate TXT or embedded
Metadata, or roll back an external exception/System Knowledge store.

| H1 writer or entry point | Capture and reversal obligation |
| --- | --- |
| `ImageRecord` normal/create saves | Capture participating complete saved annotations, including first admission; provide the shared boundary for editor/page/preparation callers. |
| `ImageRecordRecoveryService` direct apply/restart | Participate in the same history transaction despite bypassing normal save; preserve exact emergency recovery. |
| Dataset direct/review/batch edits | Supply explicit contexts; replace saved Undo Edit/Undo Last Batch with exact contextual history and restore preview. |
| Ingest reviewed/confirmed saves and shared image editor | Capture both normal and stale-recovery saves; preserve pending text/editor Undo and Save/Cancel. |
| Unified Preparation in both pages | Group per-image captures under the exact operation; replace saved Undo Preparation with the shared preview while retaining emergency recovery. |
| Legacy preparation records | Admit only proven identity/integrity/coverage. Full annotation snapshots recorded after mutation do not prove a protected pre-write capture; show limitations. |
| Legacy `TagEditService` records | Advertise only their proven Tag/rejected/absence/exclusion coverage, never Description or complete Image Knowledge versions. Missing/pruned/unsupported states remain explicit. |
| Image-local exception results | Capture the local result; disclose and hold linked external-store effects until their separate authority is implemented. |
| Startup initialization, automatic AI and explicit external-evidence import | Admit bounded exact source groups, capture current annotations, stop after interrupted writes and retain existing migration/emergency recovery boundaries. |
| Confirmed Tag identity correction | Capture the exact raw sidecar writer; replace Restore Last Correction with fixed-operation comparison, preserving unknown fields and generator evidence. |
| Guided conflict decisions reached from Dataset | Capture per-image decisions and replace the dialog's saved whole-record Undo; global rule changes retain their separate authority. |
| Schema migration and projection bookkeeping | Qualify native pending-write exclusion and capture before any participating record mutation; legacy backup/rollback must not bypass a native interrupted transaction. |

H2 retains Move/Add Undo redesign, global System Knowledge and automation
decision stores; H3 retains raster versions. H1 still requires verified identity
continuity for supported moves. Frozen training packages are never rewritten.
The implementation ledger must add capture, query, compare, selective restore,
restart and legacy evidence to every H1 row before the consolidated H1 review.
Core commits and individual entry-point completion create no user-test boundary.

### H1 source and storage authority refinement — 2026-09-18

The source library and private machine-local history may occupy different
drives or storage systems. A shared or synced source does not require a shared
journal, and Local Only derived storage need not be inside its source library.
Setup must explicitly designate the private storage zone and bind the exact
registered source, retaining its privacy role and schema as freshness inputs.
No common parent, drive-wide zone or general user-data fallback is inferred.

`HistoryScope.source_zone_root`, when supplied, must equal the exact library
root; `zone_root` separately bounds private history storage. Both authorities
participate in that binding's identity and remain nonoverlapping with raw
reparse checks. Omitting the new keyword preserves the existing scope/key
semantics. A changed source/storage binding retains the old store and requires
explicit review; configuration does not migrate or delete saved history.

`HistoryConfigurationService` construction and resolution are I/O-free.
Participating writers use its explicit `write_guard` to compare current
in-memory and bounded on-disk settings, then hold the cooperating settings
publication lock through the history transaction. The lock order is settings
authority before history scope/target; no lock spans user comparison dialogs.
Unknown/disabled/stale authority is held rather than becoming an omitted capture
context. Arbitrary external editors are not excluded by this advisory lock.

The producer bridge freezes exact selected paths and configuration descriptors
for a bounded operation, with one operation ID and explicit per-image contexts.
It performs no image/history I/O during declaration; actual context admission
and each canonical write recheck authority. Production writer integration and
the shared browser are still required before H1 is a complete workflow.

### H1 opt-in core checkpoint — 2026-09-18

The first core checkpoint implements explicit history contexts for canonical
`ImageRecord` normal/create saves and `ImageRecordRecoveryService` saves.
It captures complete raw Image Knowledge records or absence, while current
sidecars remain authoritative. Ordinary callers without a context keep their
existing behavior. Page integration and explicit Setup storage configuration
are still required; no default history folder or automatic enrollment is added.

`HistoryStore` retains immutable UUID bindings and content-addressed snapshots
through the existing operation journal, with opt-in pruning disabled. The
per-machine SQLite cache stores disposable query metadata and source-event
locations. Paged reads validate journal identity, digest, kind and sequence;
snapshot admission proves the selected entity's reference before loading bytes.
Raw/reparse path checks reject overlapping library/history roots. Participating
processes hold scope and target advisory locks across the save transaction;
nonparticipating writers remain subject to stale/read-back guards.

Capture verifies pre-state, records intent before writing, and commits the exact
result afterward. Completion matches every field of the immutable preparation,
rejects aborted captures and is idempotent without overwriting newer data.
Restart completes or aborts exact known outcomes and holds divergent current
state. A post-write history failure is explicitly interrupted; the established
stale-editor exception is preserved. Repeated no-op recovery leaves unchanged
manifests and no duplicate version.

Capture coverage and restore capability are distinct. This checkpoint supports
**Description restoration only**, including recognized dependent Description
decisions. Previews bind target/base/head versions and historical/current/
proposed values, distinguish ordinary restore differences from later overlap,
require explicit choices, and cap retained bytes at 64 MiB. Cancellation does
not authorize a truncated selection. Unselected Tags and unknown/raw facts
remain current; changed context, character, object, evidence/source attribution
or unsupported policy dependencies hold restoration.

Verification retains **145 distinct focused checks**: 89 final core checks in
58.80 seconds (`.tmp/h1-core-20260918/intent.xml`) plus 56 unchanged legacy
edit/preparation checks from `final.xml` in that directory. The nine final
source hashes match `intent-source-hashes-after.json`; the complete reuse map
and corrected failure causes are in `verification.md`. Evidence includes seven
of 100 Description restores, preserved Tags/other images/raw facts, overlap,
restart/restoring a restoration, spawned-process serialization, payload/cache
tampering, publication faults, no-op and interrupted recovery, and forged or
aborted capture intents. Coordinator routing/public-import checks add 45 passes
(`.tmp/h1-core-integration.xml`); navigation validates 543 targets without errors.

This does not complete H1. Typed Tag/linked-data and whole-record/absence
restoration, validated legacy admission, move-receipt identity continuity,
explicit per-machine storage, all writer contexts and the shared browser remain.
Existing saved Tag Edit/Batch/Preparation Undo controls must not be replaced
until their corresponding restoration coverage is implemented. No GUI, full
suite, 10,000-image/100,000-entry scale or user acceptance is claimed here.

### Cross-milestone evidence

Maintain an implementation coverage matrix mapping each saved-change consumer
and reversal entry point to capture, browse, compare, restore, restart and legacy
migration evidence. Include Image Knowledge, System Knowledge, review/automation
decisions, saved collection/configuration edits with existing reversal support,
file-family organization and raster changes. Read-only run/scan history is not
automatically a restorable data version; show its actual capabilities.

Use paged queries, background diff/thumbnail work, bounded payload loading and
cancellation for at least 10,000 managed images and 100,000 synthetic history
entries. Opening one image must not parse the entire journal or load every
snapshot; measure complete browse/compare/restore flows and record bounds.

Required implementation evidence includes selective and complete restores,
later disjoint/overlapping changes, dependency holds, unknown-field round trips,
raw-evidence preservation, moved/replaced/duplicate identities, restart and
legacy admission, corrupt/missing/expired payloads, no-op capture, concurrent
save/restore/cleanup, failure at each publication boundary, disk/permission/path
failures, cancellation and partial batches. Prove a restoration can itself be
restored without erasing history, and cleanup preserves live/shared dependencies.

UI evidence covers the contextual entry points, visible scope, comparison and
exact choices at supported 1080p, keyboard/accessibility and content-safety
states. The coverage matrix must demonstrate that blind saved-operation Undo
is replaced, not merely supplemented. Keep unsaved-editor regression coverage.
Each coherent roadmap milestone ends with its consolidated normal-app review;
automated checks alone do not establish that users can pick the intended version.

## H1 configuration checkpoint — 2026-09-18

Setup → Libraries & Storage now owns one History & Versions group, with explicit
source and private machine-local storage designation, independent per-source
staged fields, group Save/Discard, stale-authority refusal and protected disabled
or retired stores. Source metadata is not inspected during declaration. Known
synchronized roots and registered shared/synced sources cannot form the private
zone; unknown synchronization providers still depend on the explicit designation.
Configuration does not migrate or delete prior stores or imply producer coverage.

Settings publication and admitted history writes share a cooperating process/thread
lock, ordered Settings before History. A history configuration save patches only
that field in fresh disk settings, preserving unrelated concurrent preferences and
unknown fields. Ordinary saves carry forward the latest history field. On failed
publication, rollback requires the observed attempted bytes; a separately changed
file and prior snapshot are retained for recovery. This does not exclude arbitrary
external writers or atomically publish independent model/resize stores.

Verification: 175 focused checks across configuration, folders, UI/navigation,
settings startup recovery and onboarding pass in `.tmp/h1-settings-final.xml`.
Nine synthetic 1760×900 captures in `.tmp/h1-settings-visual-20260918-b/` cover
configuration, designation refusal, disabled/retired retention, changed source,
unsupported schema and search. Exact twelve-file hashes and the affected-boundary
ledger are `.tmp/h1-settings-source-hashes.json` and
`.tmp/h1-settings-verification.md`. The broad planner's 212 modules are not a
full-suite claim. No live profile, source content or private library was read.
H1 remains open for the complete capture/browser/compare/restore workflow.

## H1 typed core and admission checkpoint — 2026-09-18

The opt-in core now compares and restores Descriptions, individual Tags with
identity/placement and absence/exclusion closure, character/object/context units,
image-local decisions and review state, complete records and exact record absence.
Selections freeze a specific version or proven operation before/after pair;
per-unit historical/current choices recompute the same proposal used by Apply.
Changed linked authority is held. Unselected facts and current raw evidence stay
current; System Knowledge is consulted but not rewritten. Whole-record recovery
protects current bytes; absence uses no-clobber quarantine and a durable receipt
that must still verify before interrupted history completion.

Lookup does not enroll an image, create storage or scan a journal. Exact operation
queries use a disposable bounded index; missing or older indexes need explicit
background refresh. Native/imported timestamps and provenance remain distinct.
Operation selection refuses interleaved, pending, incomplete or over-64-version
boundaries. Choice comparison has explicit item/byte bounds and cancellation.

Legacy admission requires original entity/source identity and exact journal/blob
integrity before reading snapshots. Only known uninterrupted committed grammar is
eligible: error-free preparation, image Tag batches and partial Tag edits.
Cancelled, undone, failed, contradictory, future-schema or unproven records remain
unavailable. Identity-correction journals may roll back after journaling, so their
specialized recovery remains authoritative. Most older path-only journals lack
the necessary original identity proof; equal current bytes never supply it.

The frozen eight-file core passes **148 checks in 114.71 seconds**, including a
100-image Tags-and-Descriptions batch, seven Description-only restores preserving
later Tags, 93 unselected records byte-for-byte, restart and restore of restoration.
Fault checks cover quarantine races, interrupted manifest/history completion,
changed authorities, bounded queries, legacy ambiguity and chosen-unit validity.
Evidence and matching before/after hashes are in `.tmp/h1-typed-20260918/`.
The configured selected-operation bridge passes eight refreshed real synthetic
integration checks in `.tmp/h1-capture-bridge-final.xml`; metadata declaration
performs no source I/O and every admitted save rechecks configuration.

Coordinator checks add 46 routing, two public-import closure and two Help/changelog
cases, 555 valid navigation targets, four clean documentation audits and four
Setup Help captures with affected content inspected. These are focused checks,
not a full-suite, managed-move, scale, live-library or complete UI claim. Production
capture, contextual browser/launchers and saved-Undo replacement remain H1 work;
no partial user-review boundary is created by this local checkpoint.

## H1 shared browser and editor checkpoint — 2026-09-18

The shared browser freezes up to 1,000 exact selected images without discovery or
enrollment. Changes and Versions use cancellable 50-row metadata pages and show
unconfigured, unavailable, incomplete, corrupt and unsupported members explicitly.
Fixed-operation entry points never substitute the latest operation. Comparison
uses the typed core; every changed unit needs an explicit current/historical
choice and a reviewed proposal before restoration. Per-image results remain
complete, held or pending, and unselected data stays current. Index maintenance
checks current disk configuration before its scope lock. Interrupted history
offers the exact selected image's editor recovery route; browsing never repairs it.

The shared image editor retains its admitted capture context across AI refresh
and stale-record recovery. A failed history completion after a possible save
keeps the draft, reports the uncertain saved outcome and blocks another save until
the image is reopened for scoped recovery. Pending editor Undo remains available.
This improves selected-image recovery using the existing canonical writer,
recovery service, background jobs and shared dialog components; it preserves
explicit source/storage authority and per-image recovery boundaries.

The editor has eight focused synthetic checks, plus five retained affected editor
consumer checks. Final light/dark pending and interrupted states have four
inspected captures in `.tmp/h1-editor-context-visual-20260918-c/`; the final text
keeps the recovery action visible in the bounded footer. Browser evidence comprises
42 distinct focused core/UI checks, ten retained affected-state captures and two
final readable comparison captures in `.tmp/h1-browser-readable-20260918/`.
Exact serialized values remain optional advanced details; ordinary Descriptions
are readable text. Source hashes are retained in `.tmp/h1-browser-source-hashes.json`
and its verification ledger. The optional capture bridge passes 12 checks:
explicitly disabled/unconfigured sources retain their existing path, while stale
or mixed participating selections hold before source admission.
Workspace launchers, remaining producer capture, saved-Undo
replacement and verified move identity remain open. This checkpoint is not a
complete H1 workflow or a user-review request.

### H1 preparation producers — 2026-09-18

Unified Preparation, inward evidence application, single/batched AI analysis,
consensus and preferred Descriptions now accept one explicit capture operation.
Native participation bypasses the general legacy journals, automatic legacy
recovery and preferred-description rollback. Exact admitted contexts are checked
before mutable loading and at the canonical write; no lock spans inference.
Committed version references are retained under the original write locks, so
cancellation or changed settings do not require fresh source reads to report
results. Complete, partial, held, interrupted and unprocessed members remain
distinct; no-op work never claims an earlier same-group version as a new save.

The five producer files pass 49 focused synthetic checks in 30.05 seconds with
matching before/after source hashes, retained in `.tmp/h1-preparation-20260918/`.
This includes partial and cancelled work, settings revocation during inference,
pending writes introduced during inference, interrupted post-write history,
explicit restart recovery and unchanged legacy direct consumers. Fake backends
do not qualify real model execution. Page and standalone dialog wiring remains
part of the complete H1 workflow; these producer checks do not create a review gate.

### H1 selected Tag batches and workspace bridge — 2026-09-18

Selected Tag batches can use the same admitted native operation, with exact
committed version references and no general legacy snapshot or blind rollback.
Stale previews are checked under the admitted write lock. An interrupted history
completion retains current bytes and stops later images. The shared batch dialog
shows actual per-image outcomes and replaces saved Undo This Batch with Review
Batch Changes, passing its frozen image scope and exact operation to the shared
browser. Missing legacy proof is unavailable, never permission for blind restore.

The workspace launcher keeps the browser alive through cancellable background
work, reports only completed restored images to its refresh callback and drains
its jobs before page shutdown. Page controls and source entry points remain
integration work. Synthetic verification passes 24 native/legacy Tag core checks
and 13 shared dialog/launcher checks, with the four affected checks refreshed
after the final result-row and lifecycle changes. Four light/dark completed and
interrupted views in `.tmp/h1-workspace-tag-visual-20260918-final/` have no geometry
issues and the affected outcomes were inspected. This is focused evidence;
automatic initialization, specialist writers and move identity still need their
respective integration before H1 review.

### H1 workspace and specialist capture checkpoint — 2026-09-18

Ingest and Dataset now expose selected History & Versions through the shared
ribbon. Direct saves, review status, Dataset batch decisions and local exceptions,
both editor routes, preparation, shared AI and preferred Descriptions supply exact
capture contexts. Saved edit, batch and preparation actions open their original
operation even after selection changes. Unsaved editor Undo and Move Undo retain
their separate purposes. Completed restorations refresh only affected records and
cards; open history jobs drain before shutdown. Separate search exceptions are
disclosed and are not presented as part of image-local restoration.

Initialization and automatic AI accept bounded capture factories. Explicit
external imports keep their frozen selection and refuse mixed participation
before opening a legacy checkpoint. Native writes do not use general-journal
rollback; interrupted initialization stops subsequent automatic AI. Confirmed Tag
identity corrections preserve exact raw before/after bytes, unknown fields and
generator evidence, with pending recovery and exact-operation review replacing
blind saved restore. Busy batch dialogs stay alive until cancellation completes.
These changes reuse canonical writers, the shared browser, recovery services and
existing background jobs while preserving source/storage and per-image authority.

Dataset evidence includes 60 focused checks and eight synthetic light/dark views;
Ingest retains 29 focused consumers and 103 affected regressions, with the one
obsolete external-import fixture corrected and rechecked by the coordinator.
The correction core passes 20 distinct native/legacy cases. Coordinator checks
cover startup interruption, Tag-dialog cancellation, exact correction navigation
and current dashboard recovery behavior; 28 final correction/navigation cases
pass. Final identity captures are in `.tmp/ui-review/history-identity-20260918-b/`;
the Dataset ribbon label refresh is in `.tmp/ui-review/dataset-history-h1-20260918-d/`.
Earlier producer/browser/editor evidence remains valid at its recorded boundaries.

H1 is still incomplete. The connected-writer audit identified guided conflict
decisions, schema migration and Dataset projection bookkeeping for follow-up
qualification. Verified managed-move identity continuity is also in progress.
No full-suite, live-library/model execution, release or complete-workflow user
acceptance is claimed, and no partial manual review is requested.

### H1 conflict-decision checkpoint — 2026-09-18

Review Center's conflict workflow now captures accepted exceptions, deferrals
and reopened exceptions in each configured image's native history. Admission,
pending recovery and stale-state checks precede the mutable record load under
the history lock. Each completed image retains its exact version; cancellation
or interruption stops subsequent images without restoring a whole-record legacy
snapshot or changing the canonical global rule.

Review Saved Changes keeps the original attempted images and exact operation,
including after navigation or partial completion. Only completed images refresh
the library. Interrupted images expose Image Recovery, and closing the workflow
waits for background work to drain. Older changes without sufficient identity
proof remain unavailable. This reuses the shared History & Versions browser,
canonical ImageRecord writer and existing editor recovery route.

Evidence: 82 affected native/legacy conflict, Review Center and shared-browser
checks passed; the final 17 conflict UI checks passed again after lifecycle
self-review, with the remaining 65 retained. Twelve settled light/dark views
were inspected at `.tmp/ui-review/history-conflict-20260918c/report.json`.
Earlier loading-state captures are superseded. H1 remains open for Guided Tag
Review, Remove Everywhere image decisions, migration/projection qualification,
managed identity transitions and the final connected workflow check. No partial
manual review, full-suite, live-data or release claim is made.

### H1 legacy migration checkpoint — 2026-09-18

Library refresh now admits legacy schema upgrades through the configured native
history operation, including the remembered-library fast path. Each upgrade
protects exact legacy bytes in the explicitly configured private history store,
checks pending recovery and stale preview before loading mutable facts, and
verifies the current schema and exact saved version. An interrupted commit keeps
the written record and stops further refresh work for recovery. Cancellation
retains verified members; a rebuildable index checkpoint failure remains separate
from the saved record. Unconfigured sources keep the existing migration path.

Eight new synthetic migration/worker cases and eight existing migration cases
passed together against the frozen identity primitives in
`.tmp/h1-migration-final.xml` (16 checks, 6.02 seconds). The cached-refresh
fixtures explicitly enable that path. Coverage includes native fault/reconciliation,
pending, stale, cancellation, unknown fields and exact private backups.
This closes the migration writer row only; the complete H1 gate remains
open for remaining image writers, identity transitions and the connected review.

### H1 managed-move identity checkpoint — 2026-09-18

The existing MoveHistoryService and VerifiedTransferEngine now use a private
receipt to preserve an image UUID and its exact versions across verified moves,
including cross-store moves, restart and Move Undo. Copies receive a new UUID
without inherited versions. Destination history must be explicitly configured;
Problems/Recycle transit instead suspends the binding in its original private
store, with an exact retained return receipt. No history directory is created in
those transit folders. Reversible native pointers survive legacy journal pruning.

Admission freezes both settings descriptors, source instances, complete family
hashes, history head and destination occupancy. Durable created-file witnesses
precede publication and qualify rollback or deletion. Equal bytes never prove
identity: replacement, unknown staging, occupied rollback staging, missing
receipts or changed configuration hold and preserve the available files. Recovery
uses the same guards, and startup injects configured authority before recovering
moves. Cross-store history transfer re-envelopes verified snapshots for the
destination; it preserves version IDs, dates and provenance. Inventory is bounded
to 10,000 versions and 64 MiB; exceeding either limit holds the transfer.

Binding and instance events introduce sticky history event schema 2: after the
first transition, later ordinary events remain schema 2 so older readers hold
even through their cached fast path. New readers support schemas 1 and 2;
immutable snapshot envelopes remain schema 1. This is independent of the
application version and the separate video transfer adapter.

The worker retained 213 core checks, then passed 82 final move/legacy-transfer
checks after coordinator review tightened temporary-file and Copy Undo cleanup.
These runs cover 225 distinct cases, including eight injected late-occupancy or
replacement scenarios, existing-cache/rebuild compatibility and restart recovery.
The coordinator's synthetic AppState construction check also passed, verifying
that configured history authority is installed before the one startup recovery.
Evidence is in `.tmp/history-moves-core.xml` and
`.tmp/history-moves-cleanup.xml`. Metadata-only identity renewal and connected
workflow integration remain separate open H1 work; no live-data or full-suite
qualification is claimed.

### H1 Guided Tag Review and connected journey — 2026-09-18

Guided Tag Review now admits per-image Tag, Character, role, linked outfit/wearer,
absence, rejection and deferral decisions through configured history. Fact and
TXT-bookkeeping commits retain separate verified version receipts in one exact
operation. A TXT failure preserves saved facts and reports an incomplete
projection; interrupted history holds subsequent decisions for exact recovery.
The shared browser restores Image Knowledge only, leaving TXT bytes outside its
scope. Outfit validation runs under the admitted image lock.

Review Saved Changes keeps the original image and operation after topic or queue
navigation, remains visible after the queue empties, and replaces saved Undo.
Unsaved text editing keeps its own Undo. Workers drain on close, pending images
remain held with an editor recovery route, and complete images alone refresh.
This reuses the conflict workflow's browser and lifetime integration while
preserving separate per-image and global knowledge authority.

Seventy focused Guided Review, Review Center and conflict UI checks passed;
the five affected Guided UI cases passed again after final navigation gating,
with the other 65 retained. Fourteen settled light/dark views were inspected in
`.tmp/ui-review/history-guided-20260918b/report.json`.

The coordinator's connected synthetic journey also passed in 78.40 seconds
(`.tmp/h1-connected-final.xml`): production preferred-Description preparation
changes 100 images; Dataset's actual completion/history methods open the original
100-image operation despite a changed selection; the shared browser explicitly
restores Descriptions and linked decisions for seven images. The other 93 saved
records remain byte-identical. Later Tags, unknown fields, exact generator raw
evidence, generation job/source hashes and execution lineage remain intact.
Fresh disk settings, configuration, page boundary and browser then reverse those
seven restorations. The test uses synthetic evidence, mocked ancillary page
refresh controls and the real producer, writer, browser and restoration services.

The first connected scenario correctly held when raw AI evidence differed
between versions. The passing scenario freezes evidence before preparation and
explicitly reviews its linked decision unit; it does not weaken that dependency
guard or claim arbitrary evidence transplantation. Remaining Remove Everywhere,
metadata projection and other connected-writer qualification still gate complete
H1 review. These are internal checks, not a user testing request.

### H1 Remove Everywhere checkpoint — 2026-09-18

The typed Category retirement receipt observer uses the existing Category backup
directory, fixed native participant names, exact before/after and backup hashes,
and distinct `retirement_pending`, `retirement_complete` and
`retirement_restored` statuses. Startup and direct Category recovery preflight
unresolved typed attempts before any legacy restore/default synchronization.
All-written pending attempts need reconciliation, not replay; partial and newer
bytes are held. Terminal declarations are historical at startup: later ordinary
edits do not have to match old bytes, and skipping a terminal receipt is not
re-verification of its backups or completion. Damaged typed declarations cannot
be downgraded to legacy `pending`. Old binaries may skip the new statuses, so
downgrade with unresolved typed retirement is unsupported. No native typed
publisher, recovery resolver, current-session conflicting-write hold or visible
retry is enabled yet. Image observations remain in their own history zones.

The native owner can now prepare a clean detached retirement candidate and an
immutable plan, pinning all named reload sources, explicit absence, fixed
participant before/after hashes and predicted native bytes. Unrelated drafts,
stale/default-changed sources, foreign participants and invalid target sets are
held. The candidate retains the one removal's archive ID, time and provenance;
re-staging on retry would invalidate its reviewed payloads. Preparation is not a
typed save: the existing ordinary Save still uses its legacy receipt/rollback.
The coordinator must keep the actual Character authority when present, because
omitting it would omit the native Character-reference removal checks.

The native owner now also has a private typed publication command, separate from
ordinary legacy Save. It checks the exact prepared owner/plan, source pins,
staged bytes and introduced health issues under retained admission; exclusive
backups and a fast pending reference precede participant writes. The reference
contains only attempt/plan identity in the existing pair-admission namespace;
the Category backup receipt remains the sole transaction authority. Retained
bound evaluators and other admitted writers refuse it without historical scans
or a producer-thread bypass. Frozen qualified bytes avoid nested ordinary writes.

Automatic failure restoration requires the exact pending receipt/reference and
all participants/backups matching before/after, then restores only own after
bytes. Newer data, damaged evidence, incomplete restoration and uncertainty
after terminal publication stay held; completed retirement is never undone or
replayed. A failed return after reference removal reinstates the same hold when
absence can be verified. Orphan references before receipt publication also hold.
Power-loss durability and arbitrary non-cooperating external writes are not
qualified by these process-level fault checks.

This command returns fresh detached saved authority only and now retains the
fast reference after successful terminal publication, across worker return.
Shared application authority must be adopted and stale retained consumers
invalidated before a separate qualified handoff can release that hold. A changed
reference refuses; missing references are reinstated without undoing completed
bytes. Exact verified automatic restoration can still clear its own reference.
No replay/reconciliation UI is enabled, and
this private command does not qualify the existing single-capture image route.
Ordinary legacy Save/recovery remains unchanged.

A separate private application handoff now revalidates the exact completed
receipt, fast reference, saved sources and reviewed live before-state under
native exclusion on the GUI-owning thread and the exact exclusive operation.
Startup worker construction does not seal that thread: MainWindow seals it on
GUI adoption. Prepared native Tags, Categories and Patterns replace the state
of existing shared objects together, with correctly rebound services and a
monotonically advanced lookup revision. Only then is the exact reference
released and the obsolete sessions retired; events follow outside exclusion.
Unsaved native edits already present before preparation also refuse. Installation
failure preserves the completed disk save and restores old shared state only
after confirming or reinstating the hold. If recovery access fails after
installation starts, the complete prepared graph remains installed instead of
exposing mixed or stale authority. Refresh-listener failure is a completed-save
notification error, not permission to replay. No crash/reopen resolver, linked
image-child reconciliation or visible retry is enabled by this private seam.

Bound retained Automation evaluators now pin their exact Knowledge object,
native lookup revision and bindings, refusing obsolete use after admission.
Active acquisition keys the same authority identities/revision and reconstructs
the evaluator when they change, even with unchanged rule bytes. Unbound cache
reuse retains its prior precise semantic invalidation. This reuses the native
revision, not a persistent epoch store; adoption must advance the existing live
counter monotonically. It does not qualify cross-process stale readers or the
still-missing shared-state adoption/finalization route.

The 2026-09-30 continuation preparation layer seals selected membership within
each admitted history zone, with digest-pinned immutable intent and child
capture groups of at most 1,000 members. Opaque peer scope keys do not contain
cross-zone image locators. Changed configuration, malformed/future receipts and
publication conflicts are held without replacing saved intent. This is not yet
an enabled continuation: linked Category retirement, interrupted commit/outcome
reconciliation and visible retained review
remain required. The existing dialog still passes its complete selection to the
single-operation capture limit; preparation alone does not fix that route.

Native removal outcomes now retain a locked entity/record/head observation.
Already-absent members do not claim a committed removal version. The isolated
current-state verifier validates the retained entity without rebinding or
automatic recovery and holds changed/pending authority. These observations alone
grant no linked retirement authority; sequential verification is not a globally
frozen image snapshot.

The continuation store now persists these observations as immutable selected
child-attempt receipts, pinned to prepared parent/scope/membership. Partial,
cancelled and held members remain explicit; no-op evidence claims no new version.
Changed or unsupported receipts are preserved and held. Complete-child rechecks
release receipt/settings locks before calling the native per-image verifier and
never rebind a retained identity. Receipt publication failure does not roll back
image decisions or infer completion. These records still grant no linked Category
retirement authority; all-peer reconciliation, deliberate remaining-work review
and linked Category finalization remain prerequisites to UI exposure.

A private bounded child executor now reserves the exact child in its own zone
before history context admission (which can itself encounter projection
recovery), then retains admitted entities, before-record tokens, heads and
reviewed fingerprints before native image removal. It owns a detached review
snapshot: later caller edits cannot substitute targets or members. Its fixed
attempt retains native partial/cancelled outcomes. An existing reservation
prevents a second automatic apply, including after outcome publication failure.
Selected-child reopening observes actual native `save` versions and their exact
before/parent chain, never treating an operation-matching `baseline` or
`observed-current` as removal completion. Originally absent members claim no
commit; unchanged unprocessed members remain unfinished. Reconstruction does
not bind, recover, replay or undo image history; final record/head/identity
checks refuse mid-observation changes. Existing outcomes still freshly check
their completed member evidence. Reservation-only gaps, pending history,
ambiguous chains, later edits and damaged receipts hold rather than infer
success. This does not qualify all-peer/global retirement or a visible retry.

A private selected terminal retirement observation can now reopen a matching
schema-1 attempt from a freshly constructed native source recipe. It reconstructs
the original source pin by substituting exact participant before hashes,
including recorded absence and every repeated occurrence, while requiring all
unwritten sources and the ordered code-owned path recipe to match. It loads
detached authority with Character recovery disabled, checks the saved retired
identities and rechecks receipt, backup, reference and source evidence. Malformed
attempt IDs are rejected before path access. Changed source layouts (including
archive-dependent paths), pending/all-after saves and unrelated pending work
remain held. This observation releases no reference, writes no participant and
installs no shared authority; startup adoption and the visible recovery route
remain incomplete.

Remove Everywhere admits each participating image before mutable loading, including
already-absent candidates. It captures exact saved versions and stops on pending,
stale or interrupted authority. Native saves use no legacy operation journal or
whole-record rollback. Partial completion, cancellation and late closure keep the
reusable Tag available; only verified image outcomes refresh their consumers.

The removal review now separates what changes, affected-image counts and exact
per-image outcomes. Long paths, confirmed names and failure reasons remain
selectable in a bounded plaintext viewer; they no longer expand the primary
summary. Short relationship consequences stay inline and only actual impact is
shown; complete canonical IDs remain in the same named review rather than an
instruction to open nonexistent Details. Partial results distinguish saved image
corrections from the still-available reusable Tag. `BUG-307` corrects Review Image
Changes to select Tags in the current History workspace's active Image Knowledge
panel while retaining the exact operation. Multi-zone continuation and startup
retirement recovery remain separate incomplete work.

The retained dialog drains its workers and replaces saved Undo with Review Image
Changes for the original operation and an exact-image recovery route. Knowledge
injects the existing capture/browser services and defaults comparison to Tags.
Image restoration cannot recreate retired System Knowledge: the user resolves
that separate authority first. This improves explicit image fact removal while
preserving the existing global retirement transaction and recovery boundaries.

Twenty-three focused native/legacy removal and direct workbench lifecycle checks
passed in 10.14 seconds. They cover partial cancellation, native capture failure,
pending retry/restart, configuration and scope holds, selective Tag restoration
with later Descriptions, retired Tag authority, and refresh/shutdown behavior.
All twelve settled light/dark views passed and were inspected in
`.tmp/ui-review/history-tag-removal-20260918-b/report.json`; earlier captures are
superseded. Source correction, training exclusion, Metadata qualification and
pre-move projection still gate the consolidated H1 workflow review.

### H1 qualified Metadata and pre-move checkpoint — 2026-09-18

Managed Metadata projection now stages and proves a candidate before publishing
it. Decoded pixels, canonical Metadata, raw generator fields, nonmanaged image
information and unmanaged XMP properties must remain unchanged. Explicit private
receipts pin the source, staged and parked instances, saved history head and
sidecar. Publication uses no-clobber renames, keeps the original privately, and
renews only the exact operation's cached image context. Recovery visits only the
recognized receipt for that image; an equal-byte replacement grants no identity.
Foreign occupants, changed backup evidence or changed configuration remain held.

Both normal projection and exact protected-backup restoration reuse this adapter.
Limits are 256 MiB input, 32 million pixels / 128 MiB decoded pixels, supported
single-frame modes and a 16 MiB receipt. Unsupported codecs, multiframe media,
unsupported XMP structures and failed preservation proofs retain current data.
Unpublished scratch files remain available as recovery evidence. These limits
are qualification bounds, not an assertion that every format within them works.

Dataset Metadata backup freezes configured capture during preview and keeps
existing external-write/privacy decisions separate from private history. Native
failure never invokes the old whole-image/record rollback. Versioned native
backup manifests make older readers refuse unqualified restore. Restoration
checks the exact saved baseline, current head, image instance and current sidecar,
then publishes original image bytes through the adapter and uses the canonical
saved-record recovery writer for Image Knowledge. It records a distinct restore
operation and resumes exact interrupted publication/completion after reopening.
Newer or unsupported saved data is held. Partial completion preserves completed
images; Backup Off copy distinguishes the external backup choice from required
private recovery. TXT remains outside this Metadata-only transaction.

Dataset's generic projection callback now passes exact capture, and its history
launcher waits for active Metadata work. Ingest pre-move projection freezes
bounded capture groups, uses renewed contexts, and stops the batch on native
held/interrupted work. The existing fresh transfer preview follows successful
projection, so the subsequent managed move retains the UUID and saved versions.
Move/Add Undo redesign remains H2.

Verification: 74 focused adapter, workflow and legacy Metadata checks passed in
25.64 seconds (`.tmp/history-projection-final.xml`). Fifty connected native
Metadata backup, legacy backup/UI and Dataset checks passed in 16.97 seconds
(`.tmp/h1-metadata-backup-first.xml`), with two additional cancellation/configuration
cases passing in 3.36 seconds. Five pre-move cases passed in 4.49 seconds, including
real managed identity transfer and interrupted/pending projection holds
(`.tmp/h1-premove-first.xml`). Installed ExifTool also completed apply, exact
image-and-sidecar byte restore, and history reopen on generated PNG and JPEG
fixtures (`.tmp/h1-metadata-real-exiftool.json`); no user images were read.

After final private recovery path hardening, all thirteen native backup cases
passed again in 13.91 seconds (`.tmp/h1-metadata-backup-final.xml`); the other
39 affected checks remain valid.

Nine focused Metadata UI checks passed in 0.98 seconds, including real Dataset
capture-factory injection. All twelve final light/dark views were inspected in
`.tmp/ui-review/history-metadata-20260918-b/report.json`; the first harness attempt
was corrected to intercept Dataset's actual message adapter. No full-suite,
all-format, live-library or manual acceptance is claimed. The remaining H1
source-correction and training-exclusion paths must finish before user review.

### H1 finite coverage reconciliation — 2026-09-18

This table reconciles the frozen H1 writer list with the retained checkpoints.
Shared typed comparison, selective restoration, overlap and restoration-of-a-
restoration checks apply through the same browser service; each producer also
needs its own admission and exact-operation evidence. Entries below describe
implementation verification, not user acceptance or H2/H3 coverage.

| H1 boundary | Capture and contextual reversal evidence | Remaining gate |
| --- | --- | --- |
| Canonical normal/create and emergency record writers | Opt-in/typed core and browser/editor checkpoints cover pre-state, exact verified intent, raw/unknown fields, pending recovery, absence and scoped whole-record restoration. | Consolidated workflow acceptance. |
| Dataset/Ingest editor, review, batch and image-local exception saves | Workspace and producer checkpoints retain exact selected images/operation after navigation; saved reversal opens shared comparison. Unsaved text/editor Undo remains local. | Consolidated workflow acceptance. |
| Unified/preferred preparation, selected Tag batches and AI | Preparation/Tag and workspace checkpoints retain per-image receipts, partial completion and linked decisions. The connected 100-to-seven journey reopens and restores the restoration while preserving the other 93 records. | Consolidated workflow acceptance. |
| Legacy preparation and Tag Edit evidence | Typed core admission reports only proven identity, integrity and data-unit coverage; missing/unproven state is unavailable. | Consolidated workflow acceptance; no invented past versions. |
| Initialization, automatic AI and explicit external evidence | Bounded producer/workspace checkpoints admit exact configured groups and stop after interrupted saves. Existing external evidence authority remains distinct. | Consolidated workflow acceptance. |
| Confirmed Tag identity correction | Workspace/identity checkpoint captures the raw sidecar boundary and replaces saved correction Undo with the exact-operation browser; interrupted-result wording names that same action. | Consolidated workflow acceptance. |
| Conflict and Guided decisions | Their dedicated checkpoints cover native per-image decisions, partial projection failure, retained operation targets, exact recovery and dialog lifetime. Global rule authority stays separate. | Consolidated workflow acceptance. |
| Remove Everywhere image facts | Dedicated checkpoint captures native removal, stops partial/held work before reusable Tag retirement, and opens exact image comparison/recovery. | Consolidated workflow acceptance; global Tag inverse remains H2. |
| Schema migration | Migration checkpoint protects exact old raw records, captures supported upgrades and holds after native interruption. | Consolidated workflow acceptance; unsupported schema restoration remains held. |
| Projection bookkeeping, Metadata backup/restore and pre-move projection | Qualified Metadata checkpoint covers private identity receipts, original-byte restoration, canonical saved-record restore, partial/restart cases and subsequent managed movement. Generated PNG/JPEG fixtures also exercise installed ExifTool. | Consolidated workflow acceptance; other formats remain bounded qualification. |
| Paired Training TXT/source and managed Metadata correction | The source-correction checkpoint verifies exact private receipts, native capture/restore/restart, both managed fields and source-only identity renewal, with actual Dataset/Ingest consumer checks. | Consolidated workflow acceptance; installed ExifTool qualification is limited to generated PNG/JPEG fixtures. |
| Keep Fact, Omit from Training | Both Dataset constructors capture explicit history; exclusion-only restoration preserves Tags, later unrelated Descriptions and exact external-source bytes. | Consolidated workflow acceptance. |

The finite H1 implementation and automated workflow gate are complete; user
acceptance remains pending and is consolidated with the remaining workflow
milestones rather than requested for this internal checkpoint. Move/Add
Undo redesign, global System Knowledge/automation/configuration inverses remain
H2; visual image versions remain H3; broad scale/retention convergence remains H4.
The bounded audit found no additional exposed blind H1 saved Undo among these
mapped consumers. Legacy core Undo APIs alone do not imply a live UI action.

### H1 source correction and exclusion checkpoint — 2026-09-18

Training TXT and managed Metadata correction freeze configured history before
planning can invoke recovery. Apply revalidates the selected source instance,
saved-data head and participation; configuration changes cannot silently return
to an unrecorded writer. Source-only TXT preserves Image Knowledge. Managed
Metadata also renews the same witnessed image identity through the qualified
projection adapter, changing only its selected managed field.

Paired corrections use the canonical saved-record writer after exact source
publication. Private per-image receipts retain both authorities and the original
operation. Reopening the exact correction cancels untouched work, completes its
approved missing half or holds divergent state for recovery. Pending saved-data
events must match that receipt before reconciliation. Exact correction restore
protects current source bytes and restores the admitted before-version through
canonical recovery under a new operation; no legacy correction-level sidecar
rollback or general journal is used for native work. Selected external backups
and privacy confirmation remain separate. Backup Off may still retain private
configured-history recovery, which the preview now explains.

Keep Fact, Omit from Training supplies the same explicit history authority
through both Dataset entry points. Its typed exclusion-only restoration retains
confirmed Tags, a later unrelated Description and exact TXT/image bytes.
Dataset and contextual Ingest reuse their existing exact correction handoff;
held outcomes explain retained recovery, and source attempts refresh displayed
data even when a partial change needs recovery. No source or private library was
inspected for these checks.

The core checkpoint passes 101 focused cases in 31.18 seconds, covering 49 native
and 52 existing cases (`.tmp/history-source-correction-final.xml`). One additional
selective exclusion restoration passes in 1.72 seconds
(`.tmp/history-source-exclusion-restore.xml`). Four canonical inverse interruption
cases pass in 6.75 seconds (`.tmp/h1-source-canonical-inverse.xml`).

Installed ExifTool exposed a real preview defect: parsed generator records get
fresh IDs each read, which changed the preservation fingerprint despite identical
source bytes. Preservation now checks the retained exact generator payloads and
other source metadata, excluding those derived records. Two native/legacy
regressions pass, and all 37 affected Metadata cases pass again in 20.06 seconds
(`.tmp/h1-source-metadata-final.xml`); unchanged TXT/exclusion evidence remains
valid. This yields 108 distinct core/direct checks. Four generated PNG/JPEG
cases using installed ExifTool verify both managed fields, preservation of the
opposite field, paired fact changes, exact image/sidecar byte restoration and
history reopen (`.tmp/h1-source-real-exiftool.json`).

Thirty existing source-correction UI cases pass in 5.26 seconds after synthetic
page fixtures were given the settings now required for history admission
(`.tmp/h1-source-existing-ui-final.xml`). Thirteen additional UI cases pass
across the initial eight and five added checks; all twelve final light/dark views
were inspected (`.tmp/ui-review/history-source-20260918-b/report.json`). The
first harness's clipped fallback message was replaced by the actual shared
footer; it is not retained as successful evidence. No full-suite, all-format,
live-library, hardware or user acceptance is claimed. The connected 100-to-seven
restore/restart gate and unaffected earlier writer evidence remain valid.

Product fit: correcting source evidence and selected training decisions retains
the same saved Image Knowledge through shared projection, history and recovery
services, while keeping source-only, paired and global authority distinct.

### H2 finite domains and shared interface — 2026-09-18

H2 continues the approved parent after the finite H1 automated gate. Its tested
foundations are described below; the rows remain full-workflow implementation
obligations, not completed coverage. The owning tasks retain one integrated review boundary.

Implementation investigation tightened the dependency order within H2. Global
Knowledge restoration needs proven local Tag/Category incarnations before the
Allowed Details adapter can be enabled: a reused native ID is not proof of the
same deleted entity. The foundation therefore precedes shared writer admission,
startup recovery, defaults/import handling and explicit enrollment. Codec
preservation alone does not qualify those writers or authorize enrollment.
Default-backed Categories require identity coverage without materializing local
semantic overrides. These are prerequisites within the accepted H2 scope.

Recycle qualification covers its complete lifecycle: entry, restore, routing,
repeated inverse, interruption recovery and explicit purge retirement. Ordinary
and copied families retain separate typed authority. Legacy records qualify only
through exact native evidence; names, paths, timestamps and matching bytes do
not reconstruct unavailable history. These requirements remain part of the one
integrated workflow review, not separate user acceptance requests.

| Domain and live saved actions | Canonical owner and complete restoration unit | Remaining integration |
| --- | --- | --- |
| Add Copy/Add Move; Ingest/Dataset relocation and reorganization | `MoveHistoryService`, `HistoryMoveCoordinator`, verified complete file-family transfer | Bounded exact-operation provider, explicit batch/member IDs, original/current/proposed preview, same-identity placement proof and new independently reversible inverse. Replace global latest Undo Move in both pages. |
| Problems and Recycle return/routing | The same transfer owner plus the exact Recycle record and lifecycle receipt | Pin selected operation before confirmation; preserve linked lifecycle across interruption. Move a copy's exact unchanged imported family into configured Recycle for reversible removal, with original-source proof at initial admission. No legacy permanent copy deletion as native H2 restore. Later explicit purge expires that recovery. |
| Tag details, aliases, semantics, Allowed Details and modifier composition | Verified Tag/typed relationship services and stable Tag/relationship IDs | Preserve newer unrelated records and fields; restore explicit linked companions. Replace last saved compatibility-batch reversal. |
| Categories, membership/order/inheritance, retirement and identity merge | Category workspace and identity merge transactions; Tag, category, relationship and Character dependencies | Distinguish staged editor Undo from saved history. Keep tombstones/redirects and unknown fields; missing or overlapping dependent authority holds unless valid companions are explicitly included. No hidden image-record rewrite. |
| Global Review approvals and outcomes | Review batch/meaning/broader/Character source and collection decision services | Link the canonical decision and evidence/outcome, preserve independent later decisions and rerank through existing services. Reopening a question is not approval reversal. |
| Automation rules, ignores, reusable values, templates and migrations | Automation repository and typed Tag/category/relationship writers | Replace latest intent/projection repair/reusable-value/template reversals with selected exact operations. Origin/index/name alone cannot prove legacy identity; unproven rows remain unavailable. |
| Saved Training Collections | `ConceptGroupStore` and its guarded pending receipt | Restore stable group fields and exact membership/ignored/manual-versus-rule units. Member identity is library/path plus recorded image evidence, not an invented UUID or equal-hash match. Keep frozen training artifacts unchanged. |
| Saved preferences, library/organization and folder configuration | Current settings/folder/model-destination canonical validators | Advertise only explicitly qualified field groups, preserve unrelated settings, and revalidate current separation and domain authority. No ordinary whole-settings restore; enrollment, credentials, privacy/security/network consent and automatic-execution permission cannot be replayed as historical consent. |

The separate structured-domain store uses explicit private enrollment, off by
default, rather than pretending global JSON files are images. Setup can reuse an
explicitly designated private zone with a new nonoverlapping store; existing H1
stores, journals, backup folders and ten-entry settings recovery are not adopted
or pruned by this feature. Disabling or relocating a binding retains its old
store. Profile relocation requires fresh authority; configuration changes do not
silently migrate files. Configuration support is distinct from completed adapter
capture: the foundations checkpoint exposes the two initial domain declarations,
but does not yet connect their canonical writers or advertise completed history.

Each structured entity names its domain, canonical authority, stable native key
and proven incarnation. Versions retain parent, operation and transaction IDs,
explicit presence/absence, supported typed units/dependencies, verified payloads
and restoration source. Dates and names never substitute for identity. A linked
canonical transaction captures exact before/intended-after evidence before its
write and publishes versions after verified read-back. Its domain adapter owns
canonical locks, validation and recovery; the common store never applies generic
JSON patches. Pending recovery resolves only the exact receipt; divergent state
is held. Observed unrecorded changes remain explicit gaps, not invented history.

Lock order is settings/admission, history store, then canonical authority locks
in stable order. Reentrant use must not reacquire the nonreentrant settings lock.
Restore overlays selected historical valid units on current state, preserves
unrelated data, discloses later overlapping changes and records a new version.
The first structured adapters are Training Collections and Allowed Details;
broader shared Tag/category, Review, Automation and configuration writers follow
that qualified interface. Bounded incremental index replay may report indexing
pending; H4 retains the named scale/convergence gate.

The existing History & Versions comparison/restore surface remains the shared
home. An explicit domain selector changes scope and invalidates the prior preview;
owning-section entry points prefill their exact selected records or operations.
This extends the mature H1 selection, comparison, job-lifetime and recovery
patterns rather than adding an independent backup manager. User acceptance stays
consolidated until the relevant complete workflow is implemented and exercised.

### H2 foundation checkpoint — 2026-09-18

`OrganizationHistoryService` now queries bounded exact operations and previews
whole-family relocation using native UUID/placement receipts. Later data-only
edits remain with the image, while later placement, replacement, changed family,
privacy authority and collisions hold restoration. Each successful inverse is a
new independently reversible operation; verified rollback preserves exact retry.
Unclassified Ingest destinations require explicit confirmation and verified copy.
Copy removal remains unavailable until its linked Recycle lifecycle qualifies.
The page-level blind Undo controls and Problems/Recycle integration remain open.

`StructuredHistoryStore` records typed presence/absence, immutable payloads,
exact linked before/after intents, UTC dates and independently reversible lineage.
Canonical adapters own writes and identity proof. Verified read-back publishes
versions; interrupted or divergent state remains pending. The bounded replay
index is disposable and corruption holds all further operations until a verified
rebuild. Retained readable domains remain distinct from current write admission.

Setup's Global Data History group declares separate private storage and exact
Training Collections/Allowed Details scope, off by default. It reuses the mature
History locations form, local Save/Discard, shared settings writer and settings
search. Unlike image history it selects profile domains instead of source folders.
Current saved configuration is labeled separately from pending form edits;
stale, unsafe, unsupported or unavailable choices preserve drafts. Enrollment
patches preserve newer unrelated settings and retained stores cannot be reused by
image history, model or resize destinations. No canonical global data is inspected
by configuration. Collection/policy adapters and shared-browser integration are
the next work; no user acceptance is requested for this internal checkpoint.

Evidence: 125 distinct organization/direct checks retained (38 new, 87 existing),
30 structured-store checks in 3.38 s, 138 configuration/settings checks in 15.95 s,
and 31 Setup behavior checks in 2.89 s. Reports are
`.tmp/organization-history-final.xml`,
`.tmp/organization-history-rollback-final.xml`,
`.tmp/organization-history-legacy-final.xml`,
`.tmp/organization-history-core.xml`, `.tmp/structured-history-core-first.xml`,
`.tmp/h2-configuration-core-first.xml` and `.tmp/h2-configuration-ui-first.xml`.
The organization combined run's one invalid role-mutation fixture was replaced;
its unaffected 87 passing checks were retained and affected cases rerun.
Ten final synthetic light/dark Setup captures passed layout checks in
`.tmp/ui-review/h2-global-history-20260918-b/report.json`; all first-pass states
were inspected and the final saved-configuration label checked in both themes.
65 routing/map/public-boundary checks passed in 3.28 s. The planner's 247-module
coarse Setup mapping was narrowed to actual configuration/direct consumers;
no full-suite, completed H2, live data, release or manual acceptance is claimed.

Product fit: saved organization and global-data history reuse canonical transfer,
settings and recovery services while preserving exact identity, explicit private
scope and interruption recovery across the collect-to-training workflow.

### H2 Collections and retained-copy integration — 2026-09-18

The shared History workspace embeds the existing Image Knowledge comparison and
adds typed domain panels. Switching domains invalidates the comparison while
preserving exact selection; an active job prevents switching, and closing waits
for safe completion. Organization queries retain selected paths, native image
IDs, exact operations or batch IDs. A comparison contains whole current families,
recorded source images, proposed locations, hashes and current privacy decisions.
Restore consumes that exact comparison once and reports completed, held and
unstarted families independently. It never substitutes a global latest operation.

`OrganizationCopyHistoryProvider` links native placement, a durable Recycle record
and the exact operation before physical transfer. Initial removal proves the
unchanged original source and copied family; later inverses use only the retained
copied identity. The original source is not a continuing restore dependency.
Versioned linked receipts prevent old readers from treating this as an ordinary
move. Missing native pointers, foreign operations, changed families and unsupported
schemas hold. Restart reconciles linked completion or verified rollback. Explicit
purge retains its native binding witness, expires recovery only after the deletion
commit, and retires that copied identity without retiring a newer locator owner.
Ordinary routing of a linked copy is held pending its separate qualification.

`CollectionHistoryAdapter` wraps the native Collection writer and pending receipt.
Versions preserve native UUID/creation evidence, exact canonical bytes and typed
name, description, rules, aggregate membership and extension units. Selective
restoration overlays current state, preserving later unrelated members, fields,
groups and unknown member extensions. Historical absence is an explicit member
decision; whole-Collection deletion remains unsupported. Current rule previews
use the existing canonical transformation and disclose dependent membership
changes. Exact library/path/hash proof pins selected and companion image files
and their ancestors through the Windows write; same-path different-byte evidence
holds. Frozen training artifacts remain unchanged.

Training Collections opens this same workspace for its exact selected group.
Unsaved drafts prevent opening history, and restoration reloads the parent with
the exact saved result before ordinary editing resumes. Conflict replacement and
rule consequences require explicit review. Disabled capture retains read-only
comparison. Cached stores retain bounded replay progress across repeated requests;
the current settings/authority guard still runs on every operation.

In-scope review found that memory-only Off resolution could bypass disk-enabled
capture. The production factory now holds verified saved Off authority under the
same settings publication lock through native write/recovery. Disagreement,
missing/corrupt/recovered settings or redirected paths hold before the Collection
writer. Legacy callers without an application factory retain their original
native behavior; a supplied factory cannot silently return unguarded Off.

The first adapter boundary passed 80 focused checks. The saved Off fix passed
103 checks, including a separate process attempting enrollment during a save,
near-native 16 MiB Collection documents and interrupted native/history recovery.
The first connected browser/UI/configuration run passed 81 checks after correcting
an image-identity import; the final affected UI run passed 51 checks. Screenshot
review then found missing footer ownership; that correction has ten distinct
passing panel checks, including visible summary, full tooltip and expanded detail.
The initial visibility assertions were corrected to respect the shared footer's
intentional collapse and elision. All sixteen final light/dark domain captures
were inspected and passed geometry checks in
`.tmp/ui-review/h2-history-domains-20260918-b/report.json`. The main-page smoke
produced nine views with zero reported issues; Dataset, Ingest and Setup were
visually inspected. Copied-family recovery retains 227 distinct passing direct
checks across its recorded runs. Routing/map/public-source checks passed 92 tests
in 84.34 s (`.tmp/h2-domain-routing.xml`). The coarse 332-module planner result
was narrowed to changed boundaries and direct consumers, with no unknown paths.
No full-suite, user acceptance, live-library access or whole-H2 completion is
implied by these focused results.

At that checkpoint, H2 obligations included explicit current-state observation
after a capture gap, Add/Move completion controls, Problems/Recycle entry routing,
qualified linked-copy routing, and the other finite global adapters. The next
checkpoint below advances those connected entry points.
Current observations must disclose missing history and never fake a saved change.
Product fit: this extends the mature H1 comparison and job lifetime, native
Collection/rule services and verified transfer/Recycle recovery, preserving exact
selection, shared knowledge, privacy authority and the collection-to-training flow.

The next Allowed Details adapter has additional native prerequisites identified
by a bounded source audit. `AllowedDimensionPolicyService` owns a transaction
across Tags and relationships, but its current schema-1 startup recovery restores
whole before-documents without checking current before/after hashes. A linked
history receipt needs explicitly qualified recovery and shared writer admission;
changing only the receipt version would not protect against the existing reader.
Reusable Tag and relationship IDs are not incarnation evidence: Tag deletion and
recreation need canonical lifecycle identity before old policy can be restored.
The intended typed unit is one direct policy per proven Base Tag incarnation,
including inherit/reset, explicit-none, ordered families and exact value scopes.
Current dependencies and fallback consequences must be reviewed while unrelated
fields, relationships and unknown data are preserved. Shared two-document
evidence and native batch bounds also need qualification before an adapter can
claim safe arbitrary-batch support. This is recorded prerequisite work, not an
implemented adapter or a new manual-review request.

### H2 current-state observation and exact completion routing — 2026-09-18

Training Collections now support an explicit current saved-state comparison and
recording action. The adapter checks the exact canonical revision, saved
configuration, Collection incarnation and reviewed history head under existing
locks; it holds unresolved native/structured work. The stable operation ID
recognizes a verified append whose result was interrupted. Recording creates a
baseline or observed state, never reconstructs missing operations or rewrites
canonical Collection bytes. Unchanged state adds no version. The shared panel
pages decisions and long unknown values, requires explicit full-state review,
shows the new recorded version immediately and clears the previous selection.
The owning Collection editor can retain an unsaved draft through this separate
observation view; restoration still requires a clean editor.

Ingest Add/Move and Dataset completion controls retain exact successful native
operation IDs, a unique batch group and actual family paths. Partial completion
and recovery stop preserve that scope. The visible Dataset completion bar stays
available after the moved image leaves the gallery. Shared History advances
selected IDs to their successful inverse IDs for repeated comparison, preserves
held items and refreshes only completed departure/arrival paths. Problems pins
the selected operation before opening the same comparison and drains background
work on close. None of these controls falls back to global latest Undo.

Ordinary Recycle completions open an exact record filter without automatically
selecting items; Show All Recycle Items explicitly returns to ordinary browsing.
Generic organization inverse refuses configured Recycle endpoints so it cannot
leave a stale canonical RecycleRecord. Its full ordinary lifecycle provider is
the next connected implementation boundary. Retained imported copies already
restored outside Recycle can enter ordinary organization through their exact
completed copy lifecycle/native receipt; later saved data follows the proven
identity. Failed routes retain qualified rollback witnesses for restart/retry.

The independent `KnowledgeWriteAdmission` foundation binds the existing exact
Tags/Categories/relationships paths, reuses thread-reentrant cross-process
exclusion and refuses all unresolved work in a separate strictly validated
linked-receipt namespace. It performs no canonical writes, receipt publication,
replay or repair. Its path fingerprint is not entity incarnation. No existing
writer or startup recovery is enrolled by this foundation; Allowed Details and
other global adapters remain unavailable until those participants and lifecycle
identity are qualified.

Verification retained for this checkpoint: Collection observation core 72
checks passed; Ingest/native routing has 266 distinct passing cases across its
180-case core run, initial UI run and two corrected idle-fixture cases. Root
integration passed 100 cases, then 89 direct consumers with one outdated signal
fixture corrected. Three focused final cases passed, covering that fixture,
immutable deferred Recycle handoff and explicit rule-companion confirmation.
After visual review found a stale observation-result list, all ten Collection
UI cases passed with immediate version display and restored headings. The
unintegrated Knowledge admission foundation passed 49 cases, including real
synthetic process exclusion and symlink refusals. No full-suite, live-library,
user acceptance or completed H2 claim follows from these checks.

Synthetic visual reports are retained under `.tmp/ui-review/`: the final
`h2-followup-domains-20260918-final` has 24 Collection/organization/Recycle
views; `h2-followup-ingest-20260918` has eight, Dataset has four in
`h2-followup-dataset-20260918`, and Problems has four views plus two menus in
`h2-followup-problems-20260918`. All reports have zero geometry issues. The
changed observation/result, populated membership, exact Recycle, Problems entry,
Add/Move completion and comparison states were visually inspected across light
and dark themes. The shared navigation smoke in `h2-followup-shell-20260918`
has nine views with zero issues; Dataset and Ingest were visually inspected.
These captures establish synthetic layout evidence, not live-data acceptance.

Product fit: recover the user's exact completed organization or saved Collection
decision through the mature shared History workspace, verified transfer and
canonical writers, preserving unrelated selection, draft state, Image Knowledge,
private storage boundaries and recoverable family placement.

### H2 Knowledge incarnation storage foundation — 2026-09-18

`knowledge_lifecycle` defines a bounded typed local namespace and immutable
Tag/Category incarnation references, with active, retired and redirected states.
Explicit prepared tokens enroll only the current effective inventory; they do
not manufacture earlier history. Qualified transitions preserve retirement and
exact archive evidence, distinguish same-ID recreation, and retain the exact
merge survivor. Unknown supported extension fields survive round trips. Foreign
namespaces, invalid/duplicate tokens, missing proof and unsupported schemas hold.

The canonical storage codec now preserves already-loaded valid envelopes
separately from semantic extras. Ordinary legacy documents continue to serialize
as Tags 11 / Categories 6; only already-enrolled valid documents serialize as
Tags 12 / Categories 7. Readers never mint tokens or enroll. Default-only
Categories remain default-backed without local overrides. Effective identity
changes require explicit typed staging; unknown future schema, ambiguous JSON,
missing envelopes and conflicting native tombstones refuse saving before parent
directory, backup or pending-receipt publication. Raw loaded evidence is retained.

This is identity and codec preservation only. Shared admission across canonical
writers, plain-save stale/process protection, native recovery, defaults/import
integration and an explicit enrollment operation remain prerequisites before
producing enrolled live stores or enabling the Allowed Details history adapter.
Neither path binding nor a matching reusable ID alone proves incarnation.

The pure lifecycle module passed 55 checks in 2.21 seconds, including a synthetic
20,000-entity enrollment and 1,000 subsequent creations with round-trip validation.
The storage/decoder/direct workspace checks passed 76 cases in 1.96 seconds
(36 new storage, 35 decoder and five workspace-storage cases), with no skips.
Evidence: `.tmp/knowledge-lifecycle-first.xml` and
`.tmp/knowledge-lifecycle-storage-first.xml`. No live profile migration, full
suite, manual acceptance or completed H2 is claimed.

Product fit: establish exact reusable Knowledge identity for reviewed historical
decisions while reusing canonical Tag/Category storage, preserving unknown
evidence, default authority and existing legacy behavior.

### H2 ordinary Recycle lifecycle — 2026-09-18

Ordinary retained image families now have typed native lifecycle receipts with
immutable origin, exact retained slot and current placement identity. The shared
History comparison supports restore to origin, route to Ingest or a Library,
return to the retained slot, and repeated placement changes. The owning Recycle
window opens only the exact selected records and refreshes the exact completed
departure/arrival paths. Current outside facts and companions survive a return;
changed retained evidence, stale identities and destination collisions hold.

Preview and apply reuse the canonical organization writer and ordered store
guards. Comparisons do not imply selection: the user chooses exact records and
reviews the proposed locations before applying. Cancellation retains completed
items, recovery stops the remaining batch, and closing waits for admitted work
to drain. Typed purge preserves deletion-committed recovery and retires only the
proved native identity. Previously supported copied-family receipts and their
purge replay remain compatible with their existing schema.

Legacy active records enter native history only with an exact retained native
witness. Unsupported terminal, orphan and video records retain an explicit
unavailable state; they do not acquire inferred history. A mixed native/legacy
selection requires separate review, and native holds never fall through to the
legacy action. Existing legacy actions keep their existing authority.

Qualification: 250 distinct core cases passed (51 ordinary lifecycle cases and
199 direct copy, move, organization, Recycle and edit regressions). The ordinary
evidence combines `.tmp/ordinary-recycle-qualified.xml` with the affected purge
fix in `.tmp/ordinary-recycle-purge-final.xml`; the earlier failure is retained,
and aborted run progress is not counted. Regression evidence is
`.tmp/ordinary-recycle-regressions.xml`. Another 37 connected browser, comparison,
owning-window, Dataset and native integration checks passed in
`.tmp/h2-recycle-root-connected.xml`.

Synthetic 1080p evidence covers 16 native Recycle states across both themes in
`.tmp/ui-review/h2-recycle-native-20260918/report.json` and nine shared-shell
states in `.tmp/ui-review/h2-recycle-shell-20260918/report.json`, all with zero
geometry issues. Native entry, route comparison, completion and held-collision
states plus the Dataset shell were visually inspected. No full-suite, live-data,
manual acceptance, release or completed H2 is claimed.

Product fit: let users review and recover exact Recycle placement decisions in
the mature History workspace, reusing canonical transfers and preserving image
facts, retained-copy separation, cancellation and crash recovery.
