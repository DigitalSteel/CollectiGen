# Qt migration parity

This completed checklist records how older Tag Manager workflows were replaced during the move from Tkinter to PySide6. It remains an automated regression contract so a native capability cannot quietly disappear or be replaced by a legacy dependency.

The source of truth is `qt_app/migration_audit.py`. Run `python migration_audit.py` to verify that every native module exists and every retired entry point still has an explicit disposition.

## Status meanings

- **Native:** usable end-to-end in Qt.
- **Partial:** important Qt controls exist, but part of the workflow still needs migration.
- **Fallback:** historical audit state for a workflow once preserved in Tkinter; no current entry has this status.
- **Planned:** historical audit state for a required migration replacement; no current entry has this status.
- **Retired:** intentionally replaced by a clearer unified workflow.

## Current status

The shared compact command bar now presents supporting commands across all
seven workspaces. Primary workflow starts/finishes remain on the main canvas;
Help has one ribbon group and F1. Ctrl+K finds registered commands and reveals
existing settings without editing their values. Original handlers, selection,
confirmation and recovery remain authoritative. See the shared
[UI contract](UI_AND_DATA_DESIGN.md) for interaction requirements.

Models and Resolution reuse the same ribbon inside their own dialogs, with
local section navigation and reveal-only command search. Reusable Tags and
Knowledge supporting tools use named ribbon groups; Review retains distinct
reload/recheck commands. Setup support launchers share Help. Transactional
editors and planners retain local Save/preview/execute/recovery controls.

The interface migration is complete: the source audit has no planned, fallback, or partial workflows blocking Qt. Current product priorities, status, dependencies, and release gates are maintained only in `docs/ROADMAP.md`; this document remains the migration-parity contract and source audit.

Review Center question maintenance and decisions are now native. Saved Image Knowledge and reviewed-dependency changes refresh applicable questions automatically through the shared derived coordinator; the visible saved-queue state explains this boundary, and **Recheck Questions…** explicitly repeats it without rereading TXT or Metadata. Stable fingerprints reuse unchanged results, resolved/dismissed history stays closed, and proposed changes can be applied, rejected, or dismissed from the active queue without leaving Qt. Tag questions present related examples as an embedded shared gallery in the decision workspace, with content reveal and the universal viewer/editor paths, rather than making a detached **Show image** action the primary evidence route. Compatible pending exact-tag questions use the shared desktop multi-selection gestures and visibly replace the single-question pane with one shared editor containing the count, names, bounded category/alias search, and sole apply action. The standard responsive embedded gallery loads saved evidence in the background, fairly interleaves every selected tag, identifies per-card tag coverage, and retains content safety, keyboard/editor access, counts, and bounded **Show More** behavior. Applying uses one backup/read-back transaction but records a separate exact outcome for each selected name and infers no semantic pattern. Incompatible question types or incomplete required fields remain individual decisions. Queue-health filters, paging, and bulk disposition keep punctuation, caption fragments, duplicates, and invalid candidates from overwhelming meaningful decisions. The obsolete merge-rule cleanup scan is retired: automatic training-rule effects are inspected in Dataset and final profile-aware TXT remains in Dataset export, while Review Center retains only safe resolution of already-saved legacy suggestions.

Tag Encyclopedia, Category Workspace, and Review Center use one normalized Tag
evidence index in the rebuildable machine-local Dataset cache. The index
survives restart, migrates older saved rows without reopening library files,
tracks committed updates and removals transactionally, and remains usable as
explicitly unvalidated saved evidence while shared storage is disconnected.
Missing or damaged derived index state falls back to saved rows and is rebuilt;
it never becomes Image Knowledge authority.

Cold Tag Encyclopedia opening also preserves native-shell responsiveness. The
shell paints its named loading page immediately, prepares relationship services
and the editable Category Workspace session through the shared CPU coordinator,
then constructs the Qt-only widget tree on the interface thread from that
current prepared result. Failure remains visible and retryable; preparation does
not start a legacy window, page-local executor, whole-library scan, or second
System Knowledge authority.

Queue-wide safe suggestions reserve the shared activity slot before reading
Review authority, prepare a cancellable background preview only from saved
high-confidence evidence, reject stale registry/category state, and apply exact
System Knowledge, Review outcomes, and optional deterministic cleanup with
backup, read-back, and recovery. The confirmation distinguishes future
exact-name behavior from unchanged image data and lists every affected record.
The durable manual suppression path is named **Dismiss Question** and
**Dismissed Questions** because it does not return automatically; Guided Tag
Review retains its distinct per-image/topic **Defer** outcome.

Tag Encyclopedia now exposes **Find New Knowledge…** as the explicit local,
report-first entry point over the current already-indexed vocabulary and saved
authority. One non-mutating summary shows visible, potentially overlapping
counts for unknown names, saved Tag-meaning or related-family questions, Tags
needing organization, and Tags missing reusable relationship context. Each
available action routes to the existing durable vocabulary intake, canonical
Review Center view, or exact Tag Encyclopedia review filter. Report creation
waits for pending System Knowledge saves and does not reread TXT, Metadata, or
image bytes, contact a provider, start a job, change saved data, or create a
second editor.

Image questions can now use exact known character tags, explicit names in plain-language descriptions, and high-confidence bundles of learned character tendencies. Every inferred identity remains a reviewable assignment, and the source evidence is retained in the question.

Dashboard hosts the single library-wide Guided Tag Review launcher; Review
Center supplies the existing native dialog and refreshes its queue after saved
decisions. The dialog uses the shared content-safe gallery and universal editor, searches
stable System Knowledge within the selected topic, distinguishes topic absence
from exact candidate rejection, advances with keyboard-accessible actions, and
requires explicit image-level character and outfit-wearer decisions rather than creating a
specialist page or inferring originality. Reusable outfit associations identify
character-specific versus generic knowledge without restricting the explicit
wearer recorded on an image.

Knowledge character, series, outfit, and reference workflows are now native. The reference browser builds its searchable view from portable image records and can filter by identities, reusable outfits, visual-style relationships and sources, tags, descriptions, folders, and filenames. Setup parity is also native: dependency recovery, optional on-request model installation, advanced AI generation controls, startup behavior, accessibility, and tooltip preferences all remain in the unified Qt application. Knowledge Pack import now presents every canonical relationship and removed-vocabulary batch in one bounded 200-row decision model; one hold keeps whole-pack apply disabled.

The native shell owns one final lifecycle for coordinator-managed background
work. An accepted application close stops new coordinated CPU, I/O, and GPU
submissions, cooperatively cancels ordinary queued or running work, and performs
a bounded drain after page-owned AI workers have released their resources.
Durable, separately confirmed Setup operations retain transactional recovery
state across that close and are revalidated for safe resume at the next start;
they are not silently converted into user cancellations.

Ingest folder inventory and all-image workflow-state classification are direct
coordinator-owned I/O jobs rather than untracked page-local pool work. Their
matching observers share progress, superseded classification stops before its
replacement begins, and both jobs participate in the final application-close
cancellation and drain boundary.

Knowledge category navigation now renders the existing stable parent IDs as an
expandable searchable category-only tree with direct/descendant counts and
retained ancestor context. Tag matches focus their owning category while the
stable tag remains in the inspector; Caption Sequence loads large sibling sets
in explicit 100-row increments with exact shown/total counts. Category staging
uses record-scoped copy-on-write undo history rather than copying the complete
large workspace for a field edit. The optional validated category color
picker/code remains available for accessible tag accents. The tag Relationships tab exposes the selected concept's reviewed
wildcard modifiers in central priority order, while output ordering becomes
reviewed when its controls are deliberately changed instead of requiring a
second checkbox. **Broader Tag** and **Also Means** now resolve layered
canonical specificity/entailment records in Tag Details; one stale-guarded
transaction saves those records with the `parent_id` / `implies` old-reader
projection, verifies semantic read-back, rolls back both files exactly, and
recovers interrupted writes at startup. Disabled canonical sources suppress
stale projections, Review Center parent suggestions use the same authority, and
related-Tag traversal no longer interprets those inline fields directly. The
universal workspace lists canonical and compatibility semantic rows read-only
and hands their source Tag back to Tag Details so it cannot become a second
writer. Effective Base Tag and cycle resolution, Allowed Details inheritance,
Tag Encyclopedia search and missing-relationship health, duplicate merge, and
explicit Tag-removal impact now consume the same cached canonical authority.
Canonical links absent from the projection remain active; disabled canonical
history suppresses stale inline values, and ambiguous Broader Tags fail closed.
The shipped defaults now include canonical authority for every explicit Tag
parent and implication: 85 Broader Tag plus 61 grouped Also Means records cover
all 208 compatibility edges. The deterministic default compiler accepts only
stable IDs or unambiguous exact names/declared aliases, preserves the inline
fields unchanged, and fails on drift, collisions, unresolved identities, self
links, or invalid graphs.
Inline projection writes remain bounded to the canonical editor and explicit
lifecycle transactions, while archive, pack, migration, and historical-output
payloads retain their stored compatibility values. Exact-tag derivation uses named, priority-ordered single-value
slots with **Not set**, stable current values, explicit exact-name suggestion
accept/reject, preserved future values, and a separate live composition preview;
reviewed slot outcomes now save as canonical per-Tag/per-family
`modifier_value` relationships. The default-plus-user relationship layers win
over represented inline values; the inline field remains an atomic old-reader
projection and carrier for unresolved exceptional/future values. Stale or
damaged relationship authority blocks modifier edits instead of reviving that
writer. Modifier editors use the same effective composition and fail closed on
damaged authority rather than traversing `attributes`; Related Tags excludes
both canonical and inline modifier slots from standalone image-fact suggestions
under `BUG-115`.
The task-sectioned relationship
workbench routes individual composition review directly to Tag Details and
reserves its own controls for coherent many-Tag actions. Schema-v7 packs carry every
canonical relationship kind through exact default/add/override/disable
decisions, dependency-ordered cross-install endpoint remapping, stale-guarded
preview, one atomic recovery transaction, and clear-to-current-default
restoration. They also carry complete removed-vocabulary batches with
destination-specific current-default recovery, exact lifecycle-path checks,
whole-pack holds, and the same atomic rollback boundary; explicitly labelled
pre-archive tombstones remain non-restorable decisions. Broader
non-relationship record overrides and final compatibility retirement remain
governed by `KM-04`. **Restore Shipped Values…** now defaults to meaningful
local/default differences that have a concrete shipped value, with bounded
search/filter review, readable structured values, direct selected-setting and
entire-record reset actions, and a counted advanced audit for current-only
preserved fields. Those audit fields show **No shipped value** and cannot enable
an ordinary reset. Private checkouts separately add **Propose Local Changes as
Future Defaults…** to Knowledge Actions; public source and packages omit that
implementation and control. Reusable
Knowledge Pack export now has a bounded native review for every distinct
content-rating finding and exact portable Knowledge-rule consequence. A lower
General, Sensitive, or Questionable boundary is authored only from the current
stale-guarded review; unknown content stays Explicit. Import recomputes that
minimum from the archive and exact local dependencies, holds an understated
declaration, and shows rule sources, target, scope, enabled state, and review
requirement beside the existing Add/Override/Disable decision. Direct exports
without an accepted review remain conservatively Explicit.
**Allowed Details** now resolve layered canonical `allowed_dimension` records,
disclosed inline compatibility, exact foundation policy, and Base Tag
inheritance through one service. Tag Details and its on-demand reverse
compatible-Base workspace save canonical authority plus the old-reader
projection as one stale-guarded, recoverable two-file transaction. **Manage
Relationships > Reusable Details** displays current effective policy, filters
unreviewed/invalid/compatibility, broad, narrow, and no-collection states, and
previews coherent selected/all-filtered policy batches through that same writer.
Individual review hands the selected owner to Tag Details' Relationships tab
without becoming another one-record writer or inferring semantic fit. Tag Details offers **Reset Direct
Policy…** for direct canonical-user and compatibility authority; it previews the
exact reviewed-default, foundation, inherited, or unset result before reusing
the verified two-file transaction. Promotion and direct default/
restore/pack lifecycle are covered for every canonical relationship kind.
Allowed-value policies use the same
canonical record for whole-collection scope, dynamic descendant-Category
branches, and exact Tag overrides; composition, reverse inventory, inheritance,
pack import, read-back, and Undo share exact-Tag then deepest-branch precedence.
Five reviewed shipped explicit no-details projections and nine directly
reviewed family memberships now have canonical defaults. The nine memberships
remain visibly unreviewed at value scope and authorize no value until a person
chooses All, Only, or All-except. Three reverse-review family carryovers remain
compatibility-only. Clearing a user override also clears its compatibility
projection and reveals the applicable reviewed or unreviewed default. Four
reviewed shipped literal composition slots now use canonical default
`modifier_value` records as well: Color on `blue shirt`, Pattern on `striped
shirt`, and both on `blue striped shirt`. Exact field-level provenance is
required, the inline attributes remain old-reader projections, and exact
canonical literals no longer remain mislabeled as unresolved compatibility.
Category Structure preserves that same saved hierarchy in its presentation:
editable descendants remain beneath protected reusable parents, while only the
locked role rows are labelled **Protected**.
Non-relationship record types and semantic
repair of overbroad real policies remain open. The modifier-value perspective resolves only a reviewed stable
category-family role; an ordinary Tag whose canonical name or alias matches a
legacy modifier literal keeps the ordinary reusable-policy editor. The
universal migration review exposes those exact lexical candidates in a bounded,
searchable stable-ID report with current category authority. A separate
decision preview can retain the Tag's modifier role, change its reusable-family
reference, or keep it explicitly ordinary by saving one stale-guarded,
recoverable canonical relationship. It never moves the Tag or changes Tags,
Categories, Image Knowledge, captions, Metadata, or files; Tag Details resolves
that reviewed decision before Category inheritance and fails lexical candidates
closed as ordinary if relationship authority cannot be loaded.
Contrary Values are resolved symmetrically but are read-only
in Tag Details, with a focused handoff to the canonical relationship workspace.
Migrating an inline pair requires an explicit scope and updates typed authority
plus its old-reader projection under one recoverable transaction. The full
migration report and workspace share canonical representative matching, and
the report can open a **Needs migration** queue containing only compatibility
records with an implemented review path; report-only authorities remain
disclosed separately. Canonical, active-compatibility, and migration-required
filters keep that queue bounded, and a saved constraint disappears only after
the transaction succeeds. All ordinary legacy writer/consumer paths now use
canonical authority or an explicit read-only historical adapter; the current
`KM-04` parity boundary is complete. Duplicate Tag
merge now previews affected canonical relationship IDs and retirements, then
remaps default/user Tag endpoints and reciprocal constraint projections inside
the same recoverable System Knowledge transaction as Tags, Categories, and
Character Knowledge. Tag removal now previews the same canonical IDs and
historical retirements, updates default/user endpoints and reciprocal
projections inside the Category Workspace transaction, and blocks stable-ID,
exclusion, or reviewed Character Knowledge references instead of orphaning them.
Removed vocabulary is now searchable by name, alias, stable ID, Category, and
reason. Review discloses the complete original batch and restores it from the
current verified shipped default or archived full local record through the same
multi-file recovery boundary; exact entry, Category membership, pending Image
Knowledge repair, and Automation reconciliation hand off to that shared review.
Other record-type restore/default-sync/promotion/pack/import paths are covered.
Other Names now use one layered canonical identity service: Tag Details owns the
ordinary editor and cached evidence preview; Review Center exact decisions,
startup vocabulary intake, and duplicate merge stage canonical alias records;
application lookup and confirmed Image Knowledge resolution honor disabled,
moved, and ambiguous ownership. The universal relationship workspace lists
canonical/projected aliases read-only and hands the exact source back to Tag
Details. All 20,272 meaningful shipped declared aliases now have canonical
default authority after a collision/provenance audit; the inline fields remain
old-reader compatibility projections. Active presentation, search, bounded pickers, galleries, Review Center,
Automation choices, image correction, content-sensitivity refresh, duplicate
merge, relationship resolution, and Character Knowledge bridges now read one
cached canonical effective-name index. Disabled canonical history suppresses a
stale inline alias, and a canonical label missing from `tags.json` remains
searchable. Historical/archive, pack, projection-output, and report-only
migration payloads retain their exact stored compatibility values. The
same **Review Other Names** preflight now governs Tag Details, startup **Use
Existing Tag**, and Review Center: live ownership collisions route to duplicate
merge rather than alias reassignment, removed names route to stable-identity
recovery, and cached confirmed/TXT/Metadata/AI counts remain distinct. Removing
an alias with confirmed image uses or unavailable impact stays blocked and
hands the exact scope to matching-image review without changing the alias. The
matching-image cleanup, cached Dashboard notice, and shared ingress preflight
were tracked under `BUG-029` / `AUT-06` and are now delivered; they do not own
canonical alias storage. The `KM-04` alias projection retirement,
historical-output audit, and scale gates are complete.
All nine semantically valid shipped inline Contrary Values pairs now have
canonical layered defaults with explicit context: reusable size, length, and
visual-style pairs are same-object constraints, while censoring pairs are
image-wide. Their stable compatibility identities keep personal overrides
authoritative. The former `two-tone`/`multicolored` conflict was corrected to a
Broader Tag relationship because those pattern meanings are compatible.
The first bounded `KM-04` Meaning & Usage audit now publishes 78 reviewed Tag
summaries, 73 Category corrections, 18 Broader Tag decisions, six narrowly
value-scoped Allowed Details policies, and five exact modifier compositions.
Subject occupations and roles use a dedicated Category instead of sharing the
Apparel > Uniform hierarchy; personal fields and Image Knowledge remain outside
this default-only correction.
The Knowledge curator and Automation safe-fix batch no longer write
directional subject-count conflicts; those reviewed image-scoped families ship
through the canonical default relationship layer. Their stable diagnostic rule
IDs now resolve that typed authority across Dataset conflict review, Rules &
Automation, AI confirmation, and shared Automation consumers, including cache
refresh and fail-closed behavior after relationship edits. Remaining direct
pair behavior in related-Tag suggestions and Image Knowledge tag batches now
uses the effective canonical resolver; unrepresented inline pairs pass only
through its symmetric compatibility adapter. Projection storage, migration/
search/lifecycle adapters stay open. The final three conflict-rule families now
resolve canonical typed authority as well: `solo` versus `multiple characters`
and content ratings remain image-scoped, while animal-ear species remain
same-character scoped. All 14 stable rule IDs and saved exceptions are
preserved; flat rule members are compatibility descriptions only. Exact reviewed
bangs/lighting defaults and generic relations are shipped through the normal
upgrade-safe default layer; unresolved family similarity remains review-only.

The native SDXL Tags list now uses a reusable model-backed stable-ID table with
explicit 200-row continued fetch and exact counts. Extended selection exposes a
contextual count plus visible and menu-based **Change Category…** commands; the
bounded full-path preview stages one complete Category Workspace transaction
with its existing undo/save/recovery contract rather than applying repeated tag
autosaves. Multiple selection also makes the single-record inspector unavailable,
keeps its current row inside the highlight set, and names the exact frozen tags
in preview.

SDXL Tags and Categories now share one category-centered native Knowledge canvas
with one persistent search and creation menu. Matching tags appear as selectable
direct-membership chips in their owning category; chip actions open the existing
Tag Details editor in a focused popup or save one exact routine category batch.
Routine membership plus validated category name/color/description changes save
automatically with persisted Undo/Redo and retained source-tree context; semantic
reparenting, merge, deletion, creation, and whole-sequence ordering remain behind
the staged Category Workspace authority. Category right-click and Actions menus
share a previewed deletion command: nested direct members promote to the
semantic parent, top-level deletion requires a replacement, shipped defaults
retain tombstones, and Uncategorized is protected. That workspace exposes its state persistently;
Tag Details remains the low-risk autosave authority and cannot open while a
staged structural transaction is under review. Caption ordering uses the same staged
authority through a temporary arrangement tool rather than a permanent tab.

Rules & Automation is now native and is the sole operational rule editor.
Knowledge retains read-only reusable merge relationships and
diagnostic-conflict inspection with a direct handoff to this workspace. Qt
edits current Knowledge merge rules and preserved wildcard/combine templates,
deduplicates layered reusable values by logical name, reviews legacy rule
intent, repairs safely composable related projection rules, and keeps exact
restore for historical Automation batches. It no longer hosts or applies a
caption-projection image job.

Diagnostic conflicts now use that ownership literally. The native canonical
editor exposes all active symmetric stable-ID families, their effective
shipped/personal provenance, exact image-wide, same-subject/character, or
same-owned-object/assignment scope, and structured Any/All allowances for
reviewed exception Tags, confirmed owner separation, and bounded subject
counts. The runtime evaluator reads the same relationships and treats unknown
same-owner placement as ambiguous instead of using subject count as proof of
separation. Tag Details shows the effective scope/allowance summary and opens
the exact canonical rule; the generic relationship editor makes scoped
conflicts read-only and hands them to Rules & Automation. Rule saves reuse the
verified relationship transaction and never edit an image or projection.

Concrete conflict outcomes now use that ownership literally as well. Review
Center's **Conflicts & Guided Checks…** builds a bounded, cancellable queue from
current Image Knowledge only after an explicit action; prefilled Dataset
inspector and library-rule handoffs do not scan on navigation. Each current
finding presents its exact values, owner/scope evidence or ambiguity, stable
canonical rule ID, provenance/version, allowance summary, and saved exception
or defer state in the shared content-safe gallery. Correcting facts opens the
universal editor; reasoned per-image exception, defer/reopen, and immediate undo
use one stale-guarded, journaled, read-back-verified Image Knowledge service
with rollback. The exact canonical-rule action returns to Rules & Automation.
Dataset no longer owns the visible conflict decision writer, and no outcome
mutates Training TXT, Metadata, pixels, file locations, or diagnostic rules.
The unreachable Dataset writer implementation and its irrelevant conflict-mode
Tag filters are removed. Retired-rule handoffs and partially stale prefilled
image scopes fail closed rather than broadening or scanning a subset, and
footer navigation keeps the visible finding and action selection identical.
Ctrl/Shift multi-selection now enables one shared exception, defer, or reopen
only for the same canonical relationship authority, accepted/active state, and
writable Image Knowledge. The complete selection shares one reviewed reason
and one stale-preflighted, journaled, read-back-verified operation with guarded
written-record rollback and multi-image undo; factual correction remains
single-image. The real 10,000-call selected-rule evaluator skips unrelated rule families, queue progress
updates are bounded, and the 10,000-image bounded/cancellation plus final
ownership audit complete `AUT-06`.

Live review rejected the uncommitted goal-first Automation overview because its
large Ingest and Dataset handoff cards read as a duplicate shortcut Dashboard.
The top-level workspace retains **Rules & Automation** as the canonical editor
for reusable rules, policies, thresholds, triggers, scopes, and defaults.
Dashboard owns current/recommended summaries and one compact **Guided
workflows** section for library-wide wizards; its first entry opens Guided Tag
Review without starting a queue. Ingest, Dataset, and Review Center own
contextual jobs beside their visible selection and results, and recovery stays
with the workflow and journal identity that created it. Matching-image
maintenance now lives in Dataset's **Organize** and **Import** command groups;
automatic caption-rule inspection opens from **Training > Review Caption Rules…**
with a frozen non-running scope, protected paged preview,
safe cancellation, stale-snapshot invalidation, exact export handoff, and
legacy shell redirects. Its separate-folder follow-on now adds one aggregate
exact profile plan, destination collision/no-op and space disclosure,
background progress/cancellation, backup-first atomic writes, durable results,
interruption recovery, and stale-safe restore without changing adjacent source
TXT. The adjacent destination and shared external-write backup policy remain
open under `AUT-06`; the automatic-rule diagnostic alone is not presented as
final TXT. Deterministic System Knowledge maintenance now lives in Tag
Encyclopedia with an exact non-running compatibility handoff and in-page return
context.
Shared services and operation identities remain unchanged.

The Dataset-owned image Tag maintenance controller opens in a separate window
from Dashboard's conditional pending-update or recovery link. It has no permanent
Dataset tab or matching-image menu action and accepts the same typed, non-running
prefilled handoff from a completed duplicate-tag merge. Its bounded preview
uses the current index only for candidate discovery, reopens authoritative Image
Knowledge off the UI thread, pages exact eligible and held outcomes, and applies
only checked canonical-spelling or stable-identity corrections through stale
guards, cancellation, durable interrupted recovery, journal snapshots,
read-back verification, and exact restore. It preserves scoped owner/group
placement, order, decisions, provenance, separately meaningful facts, raw
evidence, TXT, Metadata, source images, and locations.

Canonical Tag renames now publish a rebuildable aggregate-only downstream
state. Dashboard presents that state as **Alias cleanup available** and opens
the exact saved Dataset scope through **Review Alias Cleanup...**, which
starts the read-only audit after that explicit click. Application, restore, and
confirming no-work audit transitions update the cached counts and visibility;
the cache contains no image paths or evidence. The shared correction view leads
with linking existing confirmed Tags, names existing and preferred values plus
visible-spelling effects, keeps stable IDs secondary, separates exact,
overlapping, and held counts, and uses two bounded action rows at supported
1080p. Apply states that no fact is added and identifies the exact restore path.

Startup vocabulary intake provides scalable mixed per-row decisions for **Remember Tag**, **Use Existing Tag**, **Always Ignore Tag**, and **Decide Later**. Decision and Category cells are directly editable, each row starts with the best category guess, and selected rows retain a bounded searchable bulk category chooser. The decision bar defaults to **Selected Tags** with an exact count; **All Visible Tags** is a separate, filter-aware scope rather than the implicit target. A missing destination uses **New Category…** to open the canonical Category Workspace creation transaction; only a verified saved stable ID returns to the unchanged filter, selection, and mixed row decisions, while **Save Decisions** remains the separate Tag boundary. Clear Metadata-only descriptions and sentence fragments remain attributed ambiguous evidence instead of entering this Tag workflow, while conservative phrase-shaped values stay reviewable. Exact typed character aliases and source-disambiguated short names may show one compatible canonical Character Identity as **Suggested: ...**, but the row still starts at **Decide Later**. Composite names retain their exact spelling, remain Uncategorized until role review, and never alias to the base automatically; ambiguity and source conflicts remain explicit. Remembered names reload-verify their System Knowledge record and single Review Center question; aliases reload-verify the canonical stable identity; ignores reload-verify the shared user automation rule and remain reversible in Rules & Automation; undecided names are not falsely marked reviewed.

Review Center exact and safe-batch meaning decisions recompute and
deterministically rerank only pending questions with the same saved dependency
family. The queue-only refresh shares the decision's recovery transaction,
leaves unrelated questions unchanged, and never starts an image-library scan or
approves a second meaning automatically.

The native Problems recovery path now uses the same content-safety filtering, asynchronous gallery cards, active/status distinction, and universal image-data editor as Ingest and Dataset. Folder scanning runs in the background, the dialog stays non-modal when opened from Dataset, and restore or organization actions remain available after an intentional image selection. Shared bordered empty-state panels, centralized F1/Help-menu access without duplicate page-header Help buttons, permanent sidebar navigation without a duplicate Go menu, collapsed dependency internals, inline routine success feedback, the focused Rules & Automation workspace, and Dashboard's compact guided-workflow entry are covered by the 1080p visual matrix.

The native Recycle Bin and Orphan Recovery review now owns the separate
machine-local recycle role, paged/filterable batch restore and routing, and the
only permanent-delete path. Dataset and Ingest share active-image/selected-batch
gallery actions backed by the existing verified transfer journal; Dataset also
returns complete families to Ingest without discarding Image Knowledge or
provenance. The destructive confirmation rechecks and lists every file and hash,
defaults to Cancel, and is disabled for uncertain or recovery-held records. Its
bounded orphan-companion audit classifies ambiguous stems, unsupported formats,
normalization differences, placeholders, and app-managed areas without writing;
only explicitly selected verified missing-image companions can enter Recycle.

Dataset now owns the native **Find Duplicate and Similar Images…** workflow.
Its incremental local index separates byte-identical, decoded-pixel-identical,
and visually similar evidence across current filters, selections, libraries,
Tags, Ingest, and folders. Results use the shared paged safety-aware gallery;
side-by-side previews link zoom and pan, while the evidence table keeps Image
Knowledge, Metadata/provenance, derivative, source, size, format, and date
context visible. The reference control begins blank and recommendations never
select it. **Keep Both / Mark Distinct** stores only a current content-bound
reviewed decision; edit and organization reuse their existing owners, and
selected non-reference families reach only the verified Recycle Bin preview.
Cancellation retains completed fingerprints, stale shared-drive cache is
browse-only, and no duplicate-specific delete, merge, or Image Knowledge writer
exists. Scope construction also runs off the Qt thread, and changed-image
fingerprinting uses up to four bounded workers while leaving one detected CPU
available for the interface. Phase progress covers scope preparation,
fingerprinting, and visual comparison; the default four-feature comparison is
bounded by the packed corroborated-band candidate index.

Ingest and Dataset now consume one cached Image Knowledge workflow state for
card borders, filters, inspector guidance, and move readiness. Editable gallery
cards open the universal editor by double-click or Enter and retain keyboard
context-menu access, so neither inspector carries a duplicate editor button.
Dataset labels Image Knowledge status separately from Training TXT projection
health, reuses the cached state for its Ready, Needs review, Incomplete, and
Images with Problems views, and keeps the separate Problems storage folder
under **Organize > Problems Folder…**. The former unbounded full-library attention ranking
route is retired rather than retained as a hidden callable scan.
That background state also carries the most recent durable SDXL Tag and Plain
Language AI scan times. Shared cards show one small bottom-right **AI** badge
when either date exists; the tooltip and accessible name distinguish the two
typed scan histories without adding another visible status row or reading a
sidecar while the card is built.
Ingest places **Move to Library** at the lower-right completion boundary and
chooses a named library before previewing ready/pending scope, its storage and
privacy role, exact family destinations, collision/space checks, transfer
method, the shared saved keep-name or full-image-hash naming policy, missing
route criteria, deliberate fallback use, optional confirmed
TXT/Metadata synchronization, and recovery. A Local Only boundary crossing
requires a separate checkbox before move actions enable. Submission calls the
one shared verified/journaled mover; no page-local file mover exists. Dataset separates Image
Knowledge state filters from TXT Projection maintenance and offers the same
reconciliation service through **Sync confirmed data…** for selected or current
images. Dataset's selected-image **Move to Library...** action reuses the same
named-destination chooser and exact source/route/transfer/privacy preview without
duplicating projection controls; preflight and application remain backgrounded,
cancellable, stale-guarded, recoverable, and undoable. Hash naming shows every
resulting family path, leaves exact duplicates at the source for review, blocks
different-content and sidecar-family conflicts, and records original/resulting
names in the journal. Preview/classification/application remain backgrounded and cancellable;
ordinary default browsing and filtering issue no whole-library UI-thread probes.
Named-library previews reserve same-volume rename for Local Only-to-Local Only
movement. Network, cloud, removable, and unsupported fail-closed endpoints
display and execute the shared verified copy/read-back/source-removal path even
when their mounted paths report one device identity.
The same native gallery and Dataset surfaces disclose provider-neutral cloud
availability without opening remote content. Online-only cards show a
non-preview state and cannot launch editing, AI, content classification, or
external viewing; conflict-held and read-only cards remain inspectable when
their current bytes are local but cannot enter a write-capable complete
selection. Setup distinguishes inclusion/default purpose from live file status,
and Dashboard reports storage-held counts without blocking unaffected peer
libraries. Cloud files kept available offline work normally, and Setup reports
how many checked files are ready locally instead of treating the cloud-library
type as a restriction. A saved disconnected view remains visibly unverified until Refresh
revalidates the exact local files.
Ingest's page-header **Add Images...** action accepts selected image files or a
folder and uses a background, paged exact preview for **Copy to Ingest** versus
**Move to Ingest**. It preserves folder subpaths, reports duplicate,
collision, unsupported, free-space, and storage-role consequences, and gates a
Local Only boundary separately. Both choices use the same verified family mover
and operation journal. Copy retains the original and its contextual Undo removes
only an unchanged imported copy whose original still verifies; Move removes its
source only after destination read-back. Successful targets re-enter ordinary
Ingest preparation without importing evidence as confirmed facts.
Default Dataset opening also skips the complete search index until a search or
filter needs it. Dataset search matches filenames, folder paths, confirmed SDXL
Tags, and confirmed Plain Language Descriptions from separately typed cached
fields; prose matches never enter the normalized Tag evidence index.
Content-rating classification, selected-image record reads, and
double-click editor previews are backgrounded. **Apply Blur** ratings remain in
gallery paging and receive the actual shared-card blur effect; protected unknown
previews fail safely as blurred and are labelled as checking rather than as an
empty result. Live secondary previews consume the completed, unavailable, or
cancelled result for their exact current path and leave the checking label
without requiring close/reopen; queue navigation rejects stale prior-image
results.
Ingest and Problems request the same shared classifier and refresh from its cache,
while confirmed rating tags apply even without a separate vocabulary record.
Image Knowledge readiness now consumes only the authoritative-record and
review-resolution completeness components. Ingest explains those deductions
without folding optional files into the score. Dataset presents the same Image
Knowledge completeness beside exact-profile **Training Export Health** and
container-specific **Metadata Backup Health**; its TXT projection filter uses
the separate Training Export state rather than completeness issue codes.
The 2026-09-07 completeness correction shares finding decisions across card and
score, accepts unnamed subject ownership, and refreshes selected Dataset status
and Issues from the same background source inspection used by review rows.
Changed-source guards preserve newer inspection results and output-health
fields; unavailable evidence stays reviewable. This changes computed state only.
Unavailable or stale optional output therefore remains actionable without
changing a gallery card's Image Knowledge status.
Dataset's **Export Training TXT** preview also owns the bounded user-profile
editor. Immutable CollectiGen profiles can be duplicated into a stable,
versioned user profile; its target, objective, trigger policy, included Image
Knowledge groups, ordering, alias, and training-rule choices update the same
deterministic named selected-image preview and aggregate selected-scope summary.
The export defaults to a verified same-stem adjacent TXT and offers a separate
mirrored output set plus manifest explicitly; an empty result always states the
applicable authority, profile, rating, policy, unsaved-state, or load reason.
The native destination step also consumes Rules & Automation's one shared
**Back up originals before external writes** policy: Always, Ask, or Off with an
approved folder outside every named library. Its aggregate plan repeats exact
TXT and backup destinations, gates a Local Only boundary crossing behind a
separate confirmation, and refuses a policy change after preview. Adjacent and
separate output use the same background planner/writer, stale checks, bounded
progress, cancellation, durable result, and plan-scoped protected restore;
Off creates no recovery for the new export without hiding an earlier protected
operation. Caption ordering remains profile
policy inside this canonical exporter rather than a duplicate Dataset worker.
Profile edits are backup-first and read-back-verified application configuration
only. They never write Image Knowledge, TXT, Metadata, images, or file
locations, and they do not create a second caption renderer or Automation
workspace.

The migration contract is complete and the primary Windows launcher now starts Qt through the bundled-runtime validation and recovery path. Normal startup hands off to the bundled windowless interpreter so no command prompt stays open, while native startup errors and repair prompts remain visible. The old preview-launcher alias and superseded Tkinter presentation files have been removed.

Remembered-library legacy Image Knowledge upgrades also remain fully native and
cooperatively cancellable. Each backup/read-back-verified record publishes an
exact target-schema completion checkpoint to the rebuildable local Dataset
index before progress advances. Restart reports the retained count first and
does not reopen unchanged completed sidecar headers; failed or read-only records
restore independently without forgetting successful work.

The shared Qt interaction contract now uses stable nested gallery borders so selection never replaces Image Knowledge status: selected cards use a blue outer outline and the active inspected card uses the stronger outline. Returning from an accepted Dataset editor save reassesses the changed image immediately, so its colored inner status does not disappear while the active outline remains. Knowledge contextual galleries use the same compact card presentation, assessing only visible bounded examples in the background and caching their colored Image Knowledge state without repeating routine sensitivity/status rows. Compact selection, grouping, and density actions live in an attached gallery toolbar; click/Ctrl-click/Shift-click and right-click provide desktop gestures without persistent card checkboxes. Every checkable item list uses the same visible-range Shift-click behavior, while filtered rows remain unchanged. Shared single-image previews use mouse-wheel zoom, click-drag panning while zoomed, and double-click fit. Stable thumbnail slots, a live size slider, centralized Help-menu/F1 page guidance, tabbed contextual inspectors, and progressive disclosure keep the 1080p layout calm. The visual gate exercises real mouse modifiers plus light, dark, color-blind, guided-review, and secondary-tab states.

Dataset treats its selected Summary, Quick Review, Training, or Issues tab as
workflow context across image changes. Newly loaded text and actionable issue
rows return to the beginning without changing that tab or stealing gallery
focus. Issues remain bounded and group their existing editor, conflict, verified
TXT export, Metadata setup/backup, and Problems handoffs by data authority;
**Review All Issues…** advances from the highest-consequence current item after
the same single-image reassessment rather than introducing another repair path.

Shared SDXL Tag chips also resolve presentation-only left accent, complete inner
border, background, and text channels from one revision-cached profile. Theme
and the existing System Knowledge category accent remain the fallback;
category preferences, ordered exact reviewed-sensitivity rules, and stable-ID
tag overrides compose independently without changing any knowledge authority.
Tag Details and Category Details reuse one Colors editor with a mixed-layer live
preview, exact colors, contrast guidance, automatic text, affected counts,
automatic verified saves, Undo/Redo, retry, stale-reference cleanup, and
deliberate import/export. Selection, focus, workflow, and confidence remain
separate outer indicators, with text/tooltips/accessibility retaining meaning in
light, dark, system high-contrast, and color-blind modes.

Plain Language review is sentence-level and wording-preserving. Each exact sentence is an independent add, decide-later, or ignore choice; confirmed or explicitly ignored sentences are suppressed by exact prose comparison, while merge, tag-global-ignore, and conflict automation remain strictly SDXL Tag behavior. A separate machine-local Plain Language exclusion list can suppress a complete sentence everywhere using only case, whitespace, quote-style, and final-punctuation normalization—never substring matching or prose rewriting. The editor preserves raw evidence, provides direct reversible **Ignore Selected on This Image** and **Decide Later** actions in **Descriptions**, and restores those decisions from **Ignored**. Accepting a finding stages it in the confirmed Description workspace immediately; **Save Changes** remains the one global persistence action and exposes pending state.

Typed-boundary review is native in the same universal editor. Exact external TXT and raw Metadata fields remain inspectable; adjacent TXT is tag-oriented, so every non-prose value remains a typed unconfirmed SDXL Tag even when System Knowledge has not seen its name. Clear prose, prompt/provenance chatter, generator Prompt/Parameters/Workflow/settings fields, nonstandard Metadata field contents, invalid AI/candidate kinds, and suspicious historical confirmed values stay separately labelled and never enter tag automation under the wrong type. Quoted sentences, obvious prose fragments, and broken quotation pieces in Metadata tag fields remain ambiguous observations. Ingest Quick Review and the universal editor share one current-source filter for cached TXT and Metadata Tags and Descriptions: a successful read removes changed or missing values and narrows mixed provenance to still-current sources, while an unreadable source preserves cached evidence for later review. Current refresh therefore reclassifies earlier unconfirmed candidates without another rebuild, and exact raw evidence remains available. The editable confirmed SDXL Tag and Plain Language panels remain the explicit correction path; the footer's **Clear Confirmed Data…** action stages removal of both collections and every retained character ownership context without deleting raw evidence, so no migration-only parser or page-local caption schema is reintroduced.

Tag Manager keeps confirmed tags continuously visible and separates its other
dense work into stable **Review Pending**, nonempty count-bearing **Related
Tags**, and **Add Tags** secondary tabs. Pending, related, and palette
chips retain the confirmed region as their shared drop destination; switching
secondary workspaces does not change the outer attention summary or staged
save/cancel authority. Incoming and suppression status remains visible above
the typed tabs, while routed batch Tag conflicts render inside **Review
Pending**. No hidden or visible Review Summary tree duplicates those controls.

The native universal editor also turns a stale-save refusal into a bounded
three-way recovery dialog. Disjoint current and staged edits combine
automatically; every overlap remains unresolved until the keyboard- and
screen-reader-labelled **Keep Current** or **Use My Change** choice is made.
Apply-all-local is explicitly limited to displayed conflicts. Keep Editing and
reload/discard remain distinct, and the verified sidecar-only transaction
reports but does not rewrite changed TXT, Metadata, or image bytes. The dialog
fits the supported 1080p boundary without hiding its choices or actions.

Tag Manager supports direct entry of an exact SDXL Tag by creating or resolving
one reusable stable System Knowledge identity before staging it as a confirmed
image fact. Unknown TXT, Metadata, AI, and other source values remain exact
unconfirmed evidence until reviewed; no confirmed image-only tag state remains.
The shared Ingest/Dataset selected-image picker follows that same boundary:
live canonical/alias matches are reused, genuinely new names create a verified
uncategorized identity, and removed names can restore the same reviewed stable
ID before the separate multi-image preview and Image Knowledge transaction.
Dataset Focused review, universal-editor additions and legacy repair, Ingest
quick-save, Category membership, and direct Tag Details creation reuse that
same reviewed recovery and resume the interrupted action after restoration;
under-evidenced recovery stays blocked and image changes retain their separate
save boundary. The Knowledge page also exposes **Review Removed Vocabulary…**
as a searchable, paged recovery view of complete restorable records. ID-only
legacy removal markers remain active behind a counted history disclosure, and
an exact blocked-ID handoff opens that history directly without offering an
unsafe Restore action. A matching recovery Knowledge Pack routes to Setup's
existing reviewed import. Automation retains the same exact-ID handoff when
reconciliation is blocked by a removed identity.
Universal-editor repair first offers **Review Retired Tags…** with offline
recorded reasons and reviewed replacement choices. Replacement/removal is one
staged, undoable image edit, preserving structured details and normal negative
decisions; explicit **Restore Globally…** retains the shared recovery transaction.
Missing alternatives use the shared explicit identity-creation picker, and
missing recovery data disables restoration without hiding image correction.
Confirmed Character Identity, Character Source, and Character Outfit Tags drive
one visible grouped Character view without an independent singleton assignment
form. Reviewed reusable links can offer missing stable Tags through the shared
staged transaction; multiple identities without exact context remain
**Ownership not specified**, and Metadata is not promoted merely because it
matches a known character. Existing legacy assignments remain lossless optional
ownership/role context and do not become a second character-fact authority.
The editor's approved automatic defaults stage a
confirmed character's exact reviewed source Tag and add a missing identity
sentence to descriptions. Separate per-image controls and durable source
removal/prose-edit overrides preserve manual choices through Save, Undo, Cancel,
AI refresh and recovery. Source automation requires an active reviewed canonical
relationship and applicable expansion policy; description enrichment preserves
original wording and raw AI responses, inserting a missing source after an
already-present character name with exact original-line restoration. Unsupported policy versions,
ambiguous identities, conflicts and explicit negative decisions remain held.
Identity-save blockers show their actual cause, affected values and the repair
action, with bounded status text and keyboard-accessible full details.

The three protected category semantic roles automatically type their direct Tags
and compatible descendants. The protected **Alternate** child explicitly stops
inheritance and remains descriptive vocabulary. Tag Details creates or links the
matching source, character collection, or outfit collection behind a
representative Tag. The visible representative resolves from layered canonical
`entity_tag` records; bridge review and collection creation save that authority
with the `knowledge_tag` old-reader projection under one recovery boundary.
Character and outfit collections expose component Tags and
potential-outfit relationships without making image assignments. The same
focused editor now owns projected Character Source, Associated Character, and
Version Of writes: it shows the broader identity as a reviewed Character Tag,
saves canonical authority with the typed projection under one recovery
boundary, and preserves unresolved decisions during unrelated autosaves. The
universal relationship workspace lists those records read-only and hands review
back to Tag Details or Character Tag Links; canonical-only Other Appearance and
Species / Trait records remain review suggestions rather than image facts.
Save-time reconciliation verifies
only the managed XMP Subject and Description fields, so preserved
IPTC/EXIF/other keyword evidence cannot falsely fail the write-back gate.

First-scan Image Knowledge materialization is also native and backgrounded. The shell and Ingest show bounded progress, safe cancellation, resumable partial completion, and explicit read-only/concurrent-change recovery; completed folder scans clear their own progress before managed initialization begins. Setup uses the consistent user-facing terms **Metadata**, **SDXL Tags**, and **Plain Language Descriptions** and hands reusable automatic evidence intake to Rules & Automation. Ingest and Dataset own deliberate **Import External Evidence...** through one shared exact preview. Both provide selected-image, current-filter, folder, and whole-context scope plus separate TXT/Metadata and missing/changed or deliberate reread-all choices; Dataset also exposes named-library scope. Cancelled or interrupted imports persist source-aware per-image checkpoints in the shared journal; rebuilding the same exact paths, sources, mode, and automation-rule scope shows verified completed work and the remaining source reads before **Resume External Evidence** is enabled. The shared completion dialog reports reused, reread, recovered, unchanged, known Tag, unknown Tag, ambiguous, conflicted, Description, skipped, and failed outcomes without widening a page header. Accepted Ingest scope uses its existing coordinated batch lane, while Dataset uses the global library operation strip; both reuse the managed initializer without unrelated AI or outward file writes. Enabling automatic TXT/Metadata import immediately refreshes the current library in that same background path and applies every eligible deterministic alias, merge, and global-ignore rule; diagnostic conflicts remain review-only. Shared image context menus can force the selected AI analysis for one image or all selected images without adding permanent card buttons. Quick Import and the universal editor use the same exact current-source, per-image decision, and incoming-evidence rejection boundaries while preserving raw evidence. A global incoming-evidence rejection suppresses its matching actionable finding without creating a redundant per-image dismissal, and the evidence becomes reviewable again if that rule stops applying. Broad and specific Tags that can both be true remain independent Image Knowledge; training-projection minimization cannot hide them during review. Wildcard rule variables retain identifier separators through matching and audit.

The same shared typed boundary now excludes per-image rejected and
confirmed-absent stable Tag identities from positive cached evidence through
canonical names and reviewed aliases. A verified universal-editor save
publishes the corrected disposable row before the open Tag Encyclopedia reruns
its active tag/category query; raw TXT, Metadata, and AI observations remain
unchanged and inspectable under the image's ignored decisions.

The first native `AUT-05` preparation slice adds the same selected-image
**Prepare Preferred Descriptions...** preview to Ingest and Dataset. It fills
empty prose or upgrades one unchanged, exactly attributable prior-captioner
result only after explicit submission; all ambiguous cases remain held. The
screen-bounded dialog preserves raw evidence, writes JSON Image Knowledge only,
and exposes safe cancellation, interrupted-operation recovery, and whole-batch
undo.

Automatic startup Ingest failures use persistent non-modal attention instead of
opening a raw error dump over the active workspace. Equivalent failures are
grouped with bounded examples and hidden counts, duplicate basenames receive
relative context, unchanged fingerprints suppress repeat announcements, and the
status action opens the canonical Ingest Problems inspector. Invalid Image
Knowledge and raw evidence remain untouched until deliberate repair or restore,
and a cancelled partial scan cannot falsely clear prior known attention. If no
reported image is currently reviewable, the page and status action retain that
report and show one accessible inline explanation for waiting
scan/classification work, paths absent from the current view,
content-safety-hidden previews, or task-only failures. This explanation starts
no duplicate work and changes no image data.

First-run setup remains native and does not restore the retired dataset wizard.
Before normal startup creates synchronized defaults, the shell distinguishes a
genuinely empty profile from an upgrade, then opens one resumable five-step
checklist backed by the existing `AppSettings` transaction. It validates
separate writable locations, offers adjustable local/offline-first behavior,
inventories components without acquiring them, summarizes consequences and the
first action, and saves each progress boundary with read-back verification.
Pausing or skipping starts no library scan; completing the flow may open the
confirmed remembered library or hand optional acquisition to the existing
Components confirmations. The same checklist reopens from Setup without
deleting Image Knowledge or resetting other user data. Components may be opened
directly from the checklist, can select a local ExifTool without a download, and
imports or exports exact reviewed model revisions through a safe-path,
size-and-hash-verified offline pack. Online downloads and offline imports share
one staged replacement transaction; failure preserves the previous model and a
restart restores an interrupted replacement before cleaning app-owned staging.
Components & Downloads separately imports or exports the complete active
reviewed optional-AI Python environment. Its pack verifies the exact profile
fingerprints, distribution files, retained licenses, Python version, Windows
runtime platform, paths, sizes, and SHA-256 inventory before an atomic swap;
models are intentionally not included. A failed component import preserves the
previous environment and makes no network request.

Remembered Dataset views also seed their saved protective display ratings as
soon as the local SQLite cache opens. Saved values remain fail-safe while exact
image/TXT/sidecar freshness validates, and fresh typed evidence is reused across
restart without reopening sidecars or launching Metadata extraction. Only
changed images are invalidated. **No dependable rating yet** remains a separate
presentation preference rather than entering Image Knowledge, exports, rating
ordering, or System Knowledge; changing blur preferences repaints retained
classifications instead of starting another library-wide rating check.

Setup and the shared shell use one persistence and activity contract. Simple
reversible presentation, startup-shell, and prerequisite preferences save
immediately. Storage paths save when editing or folder selection finishes. Four
stable Setup roots—**General**, **Library & Storage**, **AI
Configuration**, and **Maintenance**—lead to named secondary destinations for
Startup, Appearance & Safety, Scanning & Import, Locations, Folder Organization,
AI Overview, SDXL Tags, Plain Language Descriptions, Components & Downloads,
Application Updates, Knowledge Packs, and Metadata & Support. All persistent
folder preferences—including AI model storage—live under **Library & Storage >
Locations**; changing the configured model root does not move existing model
files. The Folder Organization destination now hands off to the canonical
Rules & Automation policy; the Startup, Scanning & Import, and Appearance &
Safety destinations do the same for library-check triggers/scope, inward
evidence intake, and Dataset export content. Setup cannot save those reusable
policies, and opening a handoff never starts a scan or outward write.
Coordinated AI model/tuning defaults retain a visible pending state, validate
through a **Save AI Configuration** action shown only while pending, and warn before
navigation or shutdown with exact bounded old → new values and an expandable
comparison for long text. Navigation offers **Save and Leave**, **Discard
Changes**, and **Return to Setup**; shutdown uses **Save and Close**, **Discard
Changes**, and **Cancel**. Save continues only after validation and verified
settings persistence, while discard restores the last committed controls
without reverting immediate-save preferences. **AI Configuration > Overview**
separates the Automatic Behavior handoff from installed component status; its
save persists model/runtime/generation prerequisites without writing hidden
Automation behavior.
Selecting its review-first, automatic-analysis, or maximum-safe-automation
preset is preview-only; grouped exact current → proposed values name unavailable
models, **Stage Preset Changes** updates the existing controls, and **Save AI
Configuration** is the sole write. The maximum proposal enables every available
installed tagger with strict-majority support and never installs anything
silently. Installed and enabled/selected are defined inline; the adjacent Tags,
Descriptions, and Components & Downloads tabs remain the canonical destinations
rather than being duplicated as Overview buttons. Every model's complete novel tag
result remains durable review evidence. Only known, non-conflicting SDXL Tags
meeting the configured independent-source threshold may be confirmed
automatically in JSON: each distinct model counts once, and matching pending TXT
or Metadata contributes at most one additional source in total. Unknown tags,
disagreements, conflicts, and every Plain Language Description remain review
findings; automatic confirmation never writes TXT or Metadata. **SDXL Tags**
and **Plain Language Descriptions** each keep their own on-demand and automatic
analysis choices visible while specialist model and generation controls use
labelled disclosure. **SDXL Tags** owns WD model choice, consensus, automatic
safe application, and minimum general/character/rating-tag suggestion
thresholds, while **Plain Language Descriptions** owns the selected
JoyCaption or Florence-2 caption model, explained token length, and its nested
advanced generation controls. JoyCaption exposes custom instructions and
BF16/NF4 quality checks; Florence-2 states its fixed detailed-caption task and
disables those Joy-only controls. Its memory-mode recommendation uses the
selected adapter's reviewed
total-dedicated-VRAM boundary, never transient free memory: for the current
JoyCaption adapter, new or genuinely unset NVIDIA profiles below 24 GiB prefer
NF4 when the reviewed component is ready, while 24 GiB or greater retains full
BF16. Existing explicit choices survive upgrades and ordinary startup. A person
may override the recommendation, but selecting full BF16 below that boundary
first gives a plain-language fit and performance warning; it quotes a measured
slowdown only when the current model and settings match that benchmark. Missing
NF4 support never installs silently, and unknown or non-NVIDIA hardware retains
the existing BF16/CPU recovery path. Setup's temporary caption-quality action
requires both reviewed modes, holds every other saved deterministic generation
control fixed, and compares randomized Caption A/B pairs through the shared
protected preview. It retains no selected path, generated caption, score,
preference, benchmark record, or Image Knowledge after review closes. The
neighboring length-limit comparison reuses that protected blinded review,
requires deterministic saved settings and the reviewed NF4 path, and holds all
controls fixed except the saved longer ceiling versus TagGUI's 100-token
reference. One verified NF4 load serves both passes, and the same temporary
no-write and safe-cancellation boundary applies.
The **AI Configuration > Overview > Evaluate Installed AI…** review uses only
supported models currently Ready on the computer. Missing or unready models do
not block it and do not trigger installation, download, repair, or navigation.
The confirmation
names the exact included set, which runs the same sample of at most four local
images, rejects unexpected CPU placement, and reviews useful accuracy, material
unsupported claims, content-safety handling, speed, and optional process-memory
peaks through the shared protected preview. Paths and raw outputs exist only in
that window. A completed review may copy one aggregate path-free summary scoped
to the included models; closing, cancellation, and failure write nothing and
discard the entire temporary session.
Each application/component, AI Tag, AI Description, or ExifTool network setup
still enters through its own reviewed confirmation. Compatible confirmed work
then uses one durable, deterministic **Components & Downloads** queue rather
than failing merely because another app task is active. The queue exposes
running/waiting/result states and the serialization reason, cancels a waiting
item independently, retries one failed item independently, and revalidates the
exact reviewed profile/model/configuration, hardware, destination, writable
staging space, and installed state immediately before execution. Incomplete
confirmed work survives restart; duplicates and still-current completed work do
not rerun.
Detection thresholds are not labelled as
review confidence, and a description preset summarizes every visible or hidden
setting it stages before the coordinated save. Expanding a disclosure keeps
controls adjacent, preserves logical order, focus, and scroll state, and does
not change runtime semantics.
The corrective maintenance scope is tracked once under ongoing `UX-01` as
`BUG-039`, with final release reconciliation under `QA-02`.
The remaining `BUG-033` high-cardinality selectors reuse one native Qt bounded
contains-search control across startup vocabulary, Automation, the universal
editor, Review Center style-source review, and Character Reference. Full paths,
canonical labels, and supported aliases filter to canonical stable identities;
unmatched text is rejected. Automation's established validated reusable-tag
template exception remains rule-only and never becomes per-image knowledge.
Fixed short enumerations retain native compact dropdown behavior.
Missing model/benchmark statuses route to the existing scoped recovery actions.
Components distinguishes not-set-up, partially-ready, and ready capabilities;
each incomplete row presents one primary next action, while the self-identifying
**Manage AI Tags…** and **Manage AI Descriptions…** actions are explicitly
secondary and remain visible in every state. Each opens a lightweight
capability-specific manager with one explicit Installed, Not installed, Needs
repair, or Unavailable row and applicable Install, Repair, or Uninstall action
per supported model and grouped shared runtime. The summary separates protected
**Application services** from **Optional local AI**. Bounded status cards align
names left and states right; setup and management controls use one consistent
external right-hand action rail, with color used only as reinforcement. Raw
packages, revisions, and paths are technical disclosure only. Viewing remains
available during a scan;
only a selected uninstall requests coordinated background size inventory.
The expanded global technical inventory is read-only, omits an unmeasured disk-
use column, and has no selected-row or double-click lifecycle action; **Check
Again** creates a fresh dependency service. Tags and Descriptions component
links route into the same canonical manager and focus their relevant model.
Primary capability-row setup remains explicitly scoped to the saved selection.
Direct action links use the same concise Title Case convention as buttons while
descriptive text and source identities retain their proper names.
Models with missing local files remain disabled and unchecked until download
completion refreshes them as available without silently enabling them.
Benchmarking a missing model uses the existing exact-model Yes/No setup
confirmation; declining leaves AI Configuration unchanged and starts no setup work.
Setup background work reserves the global activity slot and reports determinate
or honestly unknown progress. Selectable/numeric controls in scrollable forms
pass wheel gestures to the form instead of changing values; keyboard, dropdown,
and arrow-button editing remains available. Folder routing supports explicit sanitized
category containers while preserving every legacy saved profile without an
automatic path change.

## Migration rule

The image editor's **Clear Character Identity** action is native and stages one
undoable correction across known character/source Tags, named associations and
confirmed descriptions. It retains appearance/outfit facts, subject slots,
secondary-context facts and raw evidence. Safe neutral wording preserves prose;
unsafe matching sentences are removed whole and reported before Save. Generic
or ambiguous aliases remain for review. Save retains image-specific rejections
and disables source/identity autofill through the existing versioned policies.

Preserved migration documentation and tests remain behavioral references, not a second interface to improve or package. Do not reintroduce legacy-only features or bundle Tkinter with the finished Qt application. New work extends the native pages and shared core services.

## Unity rules for continuing work

The canonical current rules for interface and relational-data design live in [UI_AND_DATA_DESIGN.md](UI_AND_DATA_DESIGN.md). The migration-specific rules below remain required evidence and historical boundaries; where they overlap, apply the canonical contract without weakening these protections.

- Treat the Ingest page and universal image-data editor as the primary interaction and visual references for review-heavy workflows.
- Extend shared widgets in `qt_app/components.py` and `qt_app/gallery.py` instead of creating page-local copies.
- Put reusable behavior in `core/`; Qt pages coordinate services and present decisions rather than reimplementing storage, analysis, or file operations.
- Add capabilities to the existing Dataset, Review Center, Knowledge, and Setup surfaces instead of introducing parallel workspaces or replacement wizards.
- Reuse existing services such as image questions, training readiness, character references, automation rules, and AI evidence before adding new engines.
- Follow `docs/KNOWLEDGE_RELEASE_POLICY.md`: preserve all working knowledge, promote maintainer-approved reusable improvements into versioned defaults, and keep user-specific evidence private.
- Follow `docs/LEGACY_CLEANUP_AUDIT.md`: retain only narrow, tested data compatibility; never restore obsolete presentation code.
- Follow `docs/CONFIDENCE_VISUAL_LANGUAGE.md`: reuse the shared status colors, use a blue outer outline for selected cards and a stronger one for the active inspected item, preserve the nested status border, and keep color-independent counts, labels, tooltips, and keyboard-accessible actions.
- Reserve visible buttons for page-wide and bulk actions; use shared context menus for item-specific conveniences without making important workflows discoverable only by right-click.
- Lead with automation and recommended next actions. Keep manual editing one clear action away instead of making a dense editor the default surface.
- Use the shared gallery as the default presentation whenever the primary result is multiple images; use lists and tables when the primary objects are questions, tags, rules, or settings.
- Keep inline copy to current state, consequences, or the next action. Put tutorials and longer explanations in the existing Help paths so 1080p workspaces stay calm and task-focused.
- Group multiple images by actionable state where that reduces review effort, and always pair shared border colors with a label or tooltip so safety and status never rely on color alone.
- Use shared progressive disclosure for optional or specialist actions, avoid duplicate controls, and exercise both collapsed and expanded states in the visual matrix so simplification cannot hide a required feature.
- Keep the universal image-data editor visibly reachable during automated workflows and from every shared image gallery.
- Preserve exact per-image object assignments and their stable IDs losslessly,
  but do not expose an ordinary universal-editor **Objects** authoring tab until
  a concrete training or export consumer justifies that workflow. Do not add a
  parallel object editor, infer ownership from display text, or flatten retained
  object-owned facts into image-wide Tags.
- Run potentially long operations in the background with visible progress. Disable only the conflicting controls, prevent duplicate or overlapping submissions, retain recoverable progress where writes are involved, and use durable fingerprints/evidence to skip unchanged completed work unless the user explicitly confirms a rerun.
- Mirror bounded long operations in the main-window activity strip so the live
  task count, selected owner, determinate or indeterminate progress, tooltip,
  and cancellation remain coherent after navigation. When overlapping work
  finishes, fails, or is cancelled, restore the remaining owner's latest state
  immediately; **Cancel Safely** must always target the displayed owner. Keep
  deeper task-specific detail within the owning workflow. Present library scope,
  the concise task summary, fixed-width progress, and safe cancellation in one
  tightly spaced ordered region so transient notices or long phases cannot push
  those controls apart; retain exact elided detail in tooltip/accessibility text.
- Keep primary multi-image workspaces gallery-dominant: automation and scope controls belong above the gallery, selected-image context and immediate manual correction belong to its right, and completion belongs at the lower-right. Do not reserve a main-screen preview when the shared card already opens the large viewer on double-click. Use the shared remembered density control for primary galleries; small evidence/reference galleries may remain fixed and compact.
- Treat local model selection as a capability surface: show only tested adapters, keep model explanations and benchmark estimates on demand, recover missing packages/models from Setup, and preserve model-specific evidence, skips, ignores, content safety, and explicit merge authority across Ingest and Dataset.
