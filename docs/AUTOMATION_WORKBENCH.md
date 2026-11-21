# Contextual automation and rules contract

**Roadmap owner:** `AUT-06`
**Status:** Complete after `KUX-02`, `IMGK-05`, `PERF-03`, `AUT-04`, and
`AUT-05`. The matching-image correction, cached Dashboard follow-ups, typed
System Knowledge consequence classification, reusable settings ownership,
contextual jobs, conflict authoring/review, and final scale audit are delivered.
Live review of the
proposed goal-first Automation overview rejected
that central task hub: it duplicated Dashboard and promoted Ingest/Dataset work
as shortcuts instead of keeping it with its visible scope and results.

This contract defines how CollectiGen shares automation services without
creating an Automation catch-all. It extends the shared
[UI and data design contract](UI_AND_DATA_DESIGN.md) and
[Knowledge architecture](KNOWLEDGE_ARCHITECTURE.md); the roadmap remains the
source of truth for priority, dependencies, and completion.

## Purpose and authority boundary

Supporting Reusable Tag launchers use the shared ribbon: **Templates** owns
discovery and the builder; **Knowledge Packs** owns import/export previews.
Selected-template editing, policy review, generation, progress and recovery
remain beside their workbench state. The ribbon replaces former launcher rows
and the launcher-only Knowledge Packs tab. Handoffs to `knowledge_packs` reveal
that ribbon group without opening a dialog or starting work. Follow
[Ribbon command placement and reuse](UI_AND_DATA_DESIGN.md#ribbon-command-placement-and-reuse)
when adding related commands.

**Rules & Automation** is the canonical configuration surface for reusable
operational rules, policies, thresholds, triggers, scopes, and defaults. It is
not a second Dashboard and does not become the ordinary launcher for every job
implemented by an automation service.

Visible work stays with the workspace that owns its inputs, selection, preview,
and result:

- **Dashboard** summarizes current work, failures, and the recommended next
  action. Its compact **Guided workflows** section may launch genuinely
  library-wide wizards whose scope is chosen inside the wizard, but it does not
  mirror every contextual job or configuration control.
- **Ingest** owns external-evidence intake, preparation, and post-intake AI
  choices for incoming images.
- **Dataset** owns library-wide image maintenance, training-caption preview and
  export, Metadata backup, and file organization.
- **Review Center** owns queued questions and contextual conflict decisions;
  Dashboard launches library-wide guided review, and diagnostic rules remain
  authored in Rules & Automation.
- **Rules & Automation** owns reusable rules and behavior configuration. It may
  explain affected workflows and show aggregate policy state, but it does not
  duplicate their galleries or action menus.
- **Recovery** remains with the workflow and journal identity that created the
  operation. Dashboard may summarize recoverable work without becoming a second
  recovery console.

Knowledge owns reusable System Knowledge and saves its bounded record edits
without touching images. The universal image-data editor owns deliberate
per-image correction. Shared core services, stable operation identities, and
the append-only journal remain reusable across all of these surfaces; contextual
placement must never create another parser, rule store, evidence cache, queue, or
write path.

### AUT-06 ownership and completion matrix

This matrix is an implementation audit for this contract, not a competing
backlog. `ROADMAP.md` remains the status authority.

| Capability | Reusable configuration owner | Contextual job owner / stable destination | Shared implementation | Current boundary |
| --- | --- | --- | --- | --- |
| Automatic evidence intake, library-check triggers/scopes, and post-intake AI | Rules & Automation | Ingest / Dataset | Shared intake, preparation, library-check, and AI-run services | Delivered; Setup retains direct handoffs and execution prerequisites only |
| Training TXT preview and export | Rules & Automation profiles and external-write policy | Dataset / `dataset.training_captions.preview` | `DatasetCaptionExportService` | Delivered |
| Complete managed Metadata backup | Rules & Automation external-write policy | Dataset | `MetadataBackupService` | Delivered |
| Confirmed-image identity normalization and downstream consequence classification | System Knowledge lifecycle policy | Dataset / `dataset.image_facts.update_matching` and `dataset.image_data.sync_order_projections` | Shared identity-correction, typed classification, and downstream-update services | Delivered for Tag/Category/relationship saves and every reviewed alias ingress |
| Exact Training TXT source correction | Rules & Automation external-write policy | Dataset / `dataset.source_correction.preview`, with one-shot contextual entry from Ingest | `SourceCorrectionService` plus the shared external-write decision and verified-write primitives | Source-only and protected paired Tag/Description preview, apply, recovery, restore, universal-editor handoffs, and current-Ingest bridge delivered |
| Metadata and description source correction | Rules & Automation external-write policy | Dataset / `dataset.source_correction.preview`, with one-shot contextual entry from Ingest | `SourceCorrectionService`, `ManagedMetadataCorrectionService`, and shared external-write primitives | Source-only and protected paired app-managed `XMP:Subject` Tag and `XMP:Description` Description meanings delivered |
| Paired source and Image Knowledge correction | Reusable policy remains unchanged | Dataset / `dataset.source_correction.preview`, opened from the universal editor | Protected source-correction transaction plus stale-safe Image Knowledge recovery | Exact Training TXT and managed-Metadata Tag/Description meanings delivered with combined failure, interruption, and restore recovery |
| Keep a valid fact but omit it from training | Rules & Automation projection policy | Dataset / `dataset.training_captions.preview` | Versioned training projection plus stale-safe Image Knowledge recovery | Exact-value Dataset and one-shot Ingest handoff delivered |
| Diagnostic conflict authoring and review | Rules & Automation | Review Center / `review.conflicts.guided_checks` | Canonical conflict rules, `ConflictReviewService`, and shared gallery/editor | Delivered, including bounded compatible multi-selection, atomic recovery, and the final 10,000-finding gate |
| File organization and protected outward moves | Rules & Automation organization, filename, and external-write policy | Dataset / Ingest | Verified transfer, shared decision validation, and operation journal | Delivered; contextual filename overrides are operation-local and never replace the reusable default |

Every row must retain one configuration authority, one contextual job owner,
one stable destination ID, and one shared core path. A new surface that cannot
name those four fields is redundant and must not be added.

The first `AUT-07` slice extends the existing **Reusable values** tab rather
than creating another Automation job surface. Stable route
`templates.discover` opens that configuration destination without starting a
scan. **Discover Reusable Tag Families…** then runs one bounded, cancellable,
read-only System Knowledge report and uses paged family and exact-match models.
A ready row can start a second bounded background job. It rebuilds worker-owned
authority, rejects a changed discovery fingerprint, and pages the complete
single-dimension reviewed-value expansion with canonical, alias, missing,
excluded, ignore, tombstone, invalid, and conflict outcomes. **Approve
Template…** requires a separate confirmation, repeats that complete preview,
rejects changed authority, and saves one disabled, versioned single-modifier
record through the existing layered Automation repository's verified backup and
read-back path. Reapproval is idempotent unless the reviewed plan changed, when
the version increments. The paged expansion marks only ready rows as selectable;
its bulk selector retains stable IDs across unloaded pages up to the stored
1,000-result per-run limit, and approval saves that explicit ordered scope and
its fingerprint. Held, stale, or over-limit selections fail before storage. It
restores the still-ready saved selection when an approved family is reopened
and separately discloses saved results that are no longer ready. Unknown nested
fields survive supported reapproval; a newer format remains visible, held,
read-only, and exact while other supported templates can still be saved. A
malformed record fails the collection closed and exposes its stable ID plus the
default/user storage recovery paths. It never duplicates Knowledge's
Tag/category editors, creates vocabulary, or enables generation/fact expansion.

A selected saved template now offers **Review Saved Template…** without making
the person rediscover the same family manually. It reruns the exact discovery
and expansion authority and reopens the saved selection only while both durable
fingerprints remain current. **Preview Organization Plan…** performs the same
revalidation, then reads at most 10,000 current Categories to resolve the one
reviewed Category Base and deterministic parent-plus-dimension child identity.
The paged report includes selected missing and existing Tags, proposed/reused
destination state, current placement, out-of-place moves, exact-name Base
proposals, collisions, protected decisions, and stale/ambiguous holds. Both
actions are cancellable read-only jobs. They create or move no Tag, Category,
relationship, rule, Image Knowledge, TXT, Metadata, pixel, or file.

The completed `AUT-07` workflow adds **Build Reusable Tags…** and **Edit
Template…** to that same tab. The builder accepts searchable stable Tag chips,
typed reviewed modifier selectors, punctuation separators, exact ordering,
required/repeated slots, value include/exclude scope, and forbidden exact
combinations—never an ambiguous literal template string. Its cancellable worker
previews the complete valid nonempty subset closure within the 20,000-result and
200,000-potential safety bounds; the paged selection remains configuration until
approval. Format-v2 edits clear stale policy/projection authority and version the
same repository record.

Organization now supports one deterministic parent-plus-dimension-set child,
all typed modifier links, and typed component/implication links for additional
literal anchors. A unique exact Category Base proposal has a separate review
step on the template before the same stale-guarded three-store transaction may
apply it. **Create and Add Projection Rule…** materializes the reviewed scope
and publishes one owner-scoped maximal-compatible rule. **Review Policies…**
then enables generation and association suggestions independently; **Run
Reviewed Generation…** uses the same bounded transaction, linked operation
history, restart recovery, and exact Undo. Training/export projection and
related-Tag suggestions preserve confirmed Image Knowledge and hold missing
targets, conflicting modifier values, protected decisions, and unknown or
different owners.

Rules & Automation is also the sole configuration authority for automation
behavior. Automatic evidence import, post-intake AI, automatic application,
consensus and confidence thresholds, merge/global-ignore/conflict rules,
triggers, scopes, projection policies, and organization policies are configured
there. Setup owns only prerequisites: library and support folders, installed
components/models, hardware capability, and privacy/network configuration. An
unavailable prerequisite appears beside the affected contextual action with a
direct Setup handoff; Setup must not retain a second behavioral policy.

The completed settings audit applies that boundary to existing fields rather
than creating a second settings model. Typed staged policies now own the startup
library-check trigger and default contextual subfolder scope, the maximum content
rating admitted by Dataset projections/exports, the default folder hierarchy,
and the reusable image-family filename choice. Each save is verified, restores
the prior in-memory values on failure, and explicitly states that no scan, AI
run, export, Metadata write, or file move was started. Setup's Startup,
Appearance & Safety, Scanning & Import, Folder Organization, and AI Overview
destinations link to the exact stable Automation policy. Its coordinated AI save
persists model/runtime/generation prerequisites only and cannot overwrite hidden
Automation-owned behavior. Guided Setup may still establish a reviewed first-run
starting policy, after which the canonical controls synchronize without
discarding staged edits.

The completed audit passes 147 Setup, responsiveness, and operation-queue checks
plus 132 affected Automation policy, organization, library-move/protection,
onboarding, and preparation checks. Thirteen targeted supported-1080p Setup,
Automation, and contextual evidence states report zero layout issues; the full
organization policy and compact Setup handoff states were inspected directly.

The editable merge and ignore inventory supports ordinary Ctrl/Shift extended
selection and always states the selected count and authority. **Edit** remains a
single-rule action. **Delete** applies only to the complete compatible
selection: user-authored and shipped Automation rules share one batch because
both are represented by the private Automation override store, while reusable
System Knowledge rules use their own batch. A selection spanning those two
authorities is held with an explanation; no compatible subset is applied.
Confirmation distinguishes permanent removal of **My rules** from disabling
built-in rules and repeats that Image Knowledge, Training TXT, Metadata, and
image files remain unchanged. Filtering narrows the active selection to visible
rows; the query itself remains after a completed deletion. Each accepted batch
uses one stale-guarded, backed-up, atomic, read-back-verified save with in-memory
and on-disk rollback on failure. The diagnostic image-conflict inventory remains
read only and never enters this selection or deletion scope.

The same protected persistence boundary now covers every ordinary private-layer
rule and reusable-value action, not only compatible multi-delete batches. Adding,
editing, deleting, or disabling a merge, wildcard, combine, or exact-ignore rule;
adding, editing, renaming, overriding, or deleting reusable values; and the
one-time legacy import each revalidate the exact loaded built-in and user
authority immediately before one verified write. An edit or rename composes its
old-record removal and replacement into that single action, so no completed
delete phase can survive a failed replacement. A stale rejection reloads the
newer readable authority for review and retry. Malformed, unavailable, non-object,
or future-schema storage remains byte-exact and held read-only with a repair and
reload explanation. Canceling an ordinary dialog before acceptance writes
nothing; once the indivisible local verified save begins, it either completes or
restores the exact prior bytes and coherent in-memory state. Unknown supported
fields continue to round-trip unchanged.

That authority now includes one shared **Back up originals before external
writes** policy with **Always (recommended)**, **Ask for each operation**, and
**Off**. Its approved backup folder is configured in
**Setup → Libraries & Storage**, outside every named image library. Automation
shows the saved folder and opens the same Setup editor through **Setup Folders…**;
it does not own a second folder preference.
Contextual workflows remain responsible for their exact target preview, write,
result, and restore UI. Dataset's separate Training TXT export and **Back Up
Tags to Metadata** workflows are the first consumers; other outward-write
workflows adopt this same policy as their AUT-06 lifecycle is consolidated
rather than creating page-local backup toggles. A protected
operation must create and read-back-verify every replacement backup before its
first target write. Off is deliberate and must repeat that the new operation
creates no automatic recovery at the exact plan boundary; it must not hide a
prior protected operation for the same frozen scope.

The Metadata consumer remains distinct from Training TXT. It freezes the visible
image order and reports only CollectiGen-managed `XMP:Subject` and
`XMP:Description` changes, current output, unsupported containers, missing
Image Knowledge, and held preview errors. Protected work copies and verifies
every affected source image and authority sidecar before the first Metadata
mutation. Off creates no durable restore but retains an operation-local rollback
until write and read-back verification finish. Dataset keeps a per-image result
report and exact-scope recovery; recovery preflights every written image and
sidecar and changes nothing when any target is newer. Neither this action nor
its restore creates or changes adjacent TXT.

## Contextual navigation

A contextual action opens from the page that already shows its scope. Merely
following a link never enables a rule, starts a scan, writes a projection, or
moves a file. The destination visibly retains selected image IDs, the current
Dataset query, folder/library identity, System Knowledge record IDs, diagnostic
rule identity, or projection impact identity as applicable. Changed or stale
scope is rejected rather than silently widened to the whole library.

Every cross-page entry uses a stable function ID and typed scope owned by its
destination. The handoff retains the originating workspace, query, expansion,
selection, active image, and scroll position. **Back to _origin_** returns to
that state when it is still valid. Links from contextual workflows to Rules &
Automation open the exact responsible rule or policy; links to Setup open only a
missing prerequisite.

The rejected goal-first candidate placed current/recommended work plus eight
large action cards on Automation. Live review found that this read as a shortcut
Dashboard, especially where **Import & refresh** merely opened Ingest and
**Project & organize** merely opened Dataset. That candidate is not the product
contract. The top-level workspace retains the narrower **Rules & Automation**
identity, Dashboard keeps current/recommended summaries, and each job remains or
has moved to its contextual owner. Automatic training-caption rule inspection
now lives in Dataset's **Build training captions** workflow; saved
`review_changes` and `training_captions.preview` routes redirect to the canonical
`dataset.training_captions.preview` destination without constructing Rules &
Automation or starting work. Rules & Automation no longer contains a caption
job tab; it retains reusable rule authoring and historical batch recovery only.
Matching-image maintenance has completed its relocation into Dataset, and
deterministic System Knowledge maintenance now lives in Tag Encyclopedia with
an in-page return trail.

## Preparation entry points

Ingest presents routine non-file-writing intake as one preparation action rather
than separate refresh and AI commands. With no explicit batch selection the
action is **Prepare All Images**; with one or more explicitly selected cards it
becomes **Prepare Selected Images (_N_)**. The active or keyboard-focused card
remains navigation context and does not silently narrow the batch. Dataset uses
the same job with its current incomplete-result or explicit-selection scope.
The Ingest result count, state filter, gallery-size control, and selection
controls form one attached gallery header immediately above the cards. Job
options, estimates, and movement controls live in a compact contextual action
area outside that gallery stack and never separate its controls from its
content.

The preparation options remain visible beside the action and default to:

- read adjacent TXT and supported embedded Metadata as attributed evidence;
- generate AI Tags with the configured local models;
- generate AI Descriptions with the configured local tools;
- confirm only safe agreed Tags permitted by the active Image Knowledge policy;
  and
- fill or upgrade Descriptions only under the exact preferred-captioner policy.

Those visible choices, scope, count, and estimate are the preview for this
non-file-writing job, so the ordinary path does not add stacked confirmation
dialogs. An editable, persisted **Skip AI scan if completed in the last:
[_N_] [Hours/Days]** control handles user-chosen age reuse. Exact changes to the
image, model/revision, prompt, or relevant settings invalidate reuse regardless
of age; an explicit force-all choice bypasses the age threshold. Results still
retain per-model timestamps and fingerprints so the completion report can
explain what was reused or rerun.

Present those controls in responsive **Sources**, **AI Generation**, and
**Automatic Changes** groups rather than one undifferentiated option block.
Keep labels and the selected values concise; put full evidence, reuse,
confidence, and preferred-captioner consequences on the relevant tooltips and
accessible descriptions. The visible run summary is one compact
scope/reuse/confidence line. A one-model Tag-confirmation policy remains a
visible warning because hiding that authority change behind hover would be
unsafe.

Reusable automatic AI behavior now lives only in **Rules & Automation >
Automation settings**. It stages optional review/analyze/maximum presets before
an explicit save and owns contextual AI defaults, post-library-check generation,
safe Tag confirmation, preparation confidence and vote policy, preferred-
Description preparation, and AI suggestion thresholds. Saving changes no image,
starts no job, and refreshes already-loaded Ingest and Dataset preparation
controls without a second settings write. A failed verified write restores the
prior active policy while retaining the pending controls for correction.

**Setup > AI Configuration** retains only installed model selection, component
and runtime readiness, hardware/device choices, and generation parameters. Its
Overview provides one **Open Automatic Behavior...** handoff to the stable
`automation.behavior.ai` route; its Tags and Descriptions tabs no longer mirror
the reusable policy. First-run onboarding may still bootstrap these saved fields
as part of an explicitly reviewed starting configuration, but ordinary policy
changes return to Rules & Automation.

Use the exact label **Run AI...** for the AI-only form of this action on every
surface. Dataset, Ingest, the universal image-data editor, shared galleries,
and their right-click or keyboard equivalents must invoke the same scoped
service and dialog. Context menus mirror the visible action; they must not
expose separate page-local AI Tag or AI Description implementations or
defaults. The shared job owns AI Tag and AI Description choices, freshness
reuse or force-rerun behavior,
safe-consensus application, progress, cancellation, evidence persistence, and
its completion summary.

The broader **Prepare...** action may also read existing evidence and may
include the same shared AI step. That distinction is intentional:
**Prepare...** is full image-data preparation, while **Run AI...** is the
consistent AI-only entry point. Behavioral configuration belongs to **Rules &
Automation > Automation settings** and is reflected automatically by every entry point; Setup owns only
model, component, device, privacy, and other execution prerequisites.

The first bounded `AUT-05` implementation introduced a shared selected-image
preferred-caption preview. The current checkpoint folds that exact policy into
one shared inline preparation surface and core runner for Ingest and Dataset.
Ingest switches between all available incoming images and its explicit card
selection; Dataset accepts an explicit selection or the current **Incomplete**
result. The visible TXT/Metadata, AI Tag, AI Description,
safe-Tag-confirmation, and Description-fill/upgrade choices feed the same run
without a second confirmation dialog. The persisted
Hours/Days freshness window is enforced against exact
image/model/revision/prompt/settings evidence identities, while force-all
bypasses only age reuse. Existing raw evidence, rejected decisions,
ambiguities, and conflicts remain reviewable; only the existing multi-source
tag policy and exact preferred-caption policy may provisionally confirm facts.
The old visible Ingest **Recheck Data**, separate AI suggestion, **Refresh TXT
and Metadata**, and temporary preferred-description entry points are removed;
the AI-only entry uses **Run AI...** inside the selection-only **Actions** menu.
Dataset uses the same menu pattern for Review Data, Run AI, tag addition,
confirmed-data synchronization, caption order, and Training TXT export instead
of a second hidden bulk-action button row. These menus are absent when there is
no explicit selection. The recovery/confidence slice adds shared Conservative,
Balanced, and visibly warned Permissive shortcuts plus a visible Custom state.
Users can directly set the minimum independent Tag votes and whether matching
typed TXT/Metadata contributes one corroborating vote. Safe Tag confirmation
and exact preferred-captioner Description fill/upgrade are independent choices.
No preset or custom value weakens type, identity, ignore/rejection, conflict,
stale-source, unavailable-file, or failed-write checks. Ambiguities and
conflicts remain reviewable and ignored/rejected evidence remains suppressed.
Every inward-evidence,
AI-evidence, safe-tag, and preferred-description JSON mutation is recorded
before its write under one unified operation. Matching paused or interrupted
work resumes that transaction, exact completed AI evidence is reused, and one
whole-batch undo restores only exact journal states while refusing later user
edits. The final shared-run candidate reuses one screen-bounded **Run AI...**
dialog from Dataset, Ingest, the universal image-data editor, and gallery
context menus. It distinguishes the active image from an explicit selection and
owns the common AI Tag, AI Description, freshness, force-rerun, safe-consensus,
estimate, progress, cancellation, persistence, and Review Findings handoff.
Page-local AI workers and completion summaries are removed. The shared core
reserves progress for consensus/application and final review discovery, keeps
completed per-image results through cancellation, and writes a content-
addressed journal snapshot containing completed, partial, already-current,
conflicted, and failed explanations. The result table renders 200 rows at a
time; deterministic 10,000-image persistence and UI-model gates verify the
large-selection boundary without constructing one widget per result.

Ingest's **Move to...** menu is the only incoming-image movement entry point. It offers the
configured **Library** route with its readiness and destination preview,
**Problems**, and **Choose Folder...** within the configured library. Every
choice uses the explicit card selection. **Undo Move** appears only in the
post-move status and that movement workflow's recovery state rather than as a
permanent unrelated action. None of these shortcuts may rewrite TXT
or Metadata; outward corrections and projections retain their separate
preview, backup, journal, and recovery boundary.

## Import and forced refresh

**Import External Evidence…** is the explicit exception to normal cached-source
reuse. It supports selected images, the current Dataset filter, a folder, one
named library, or every image in a deliberately confirmed library scope. Before
starting, show image count, source types, changed/missing-only versus re-read-all,
expected cache reuse, estimated work, current competing jobs, and the fact that
raw evidence will be retained rather than silently confirmed.

Large existing libraries require durable per-image or bounded-batch checkpoints,
safe cancellation, restart resume, and an exact job fingerprint covering image,
TXT, sidecar, Metadata, rule, and options. The default processes only missing or
changed sources. **Re-read every selected image** deliberately bypasses the
normal external-observation reuse boundary but still skips no-op writes because
reading evidence is not permission to rewrite authority.

The reusable missing/changed-source default now lives in **Rules & Automation >
Automation settings > External evidence intake**. It is staged and saved
independently from AI behavior. Enabling it offers the current included
libraries to the existing background refresh immediately when available; Rules
& Automation creates no second scan, queue, progress surface, or result. Setup
keeps only the subfolder scan default and an exact handoff to this policy.

The first contextual relocation moves the existing deliberate whole-included-
library reread from Setup Maintenance to **Dataset > Import > Import
External Evidence...**. It retains the existing confirmation, evidence-only
authority, shared library-refresh progress, and cancellation. This bounded entry
did not yet satisfy the complete scoped preview or resume boundary.

The next bounded Dataset candidate replaces that confirmation with an exact,
background-built preview. It can freeze selected Dataset images, the current
search and filters, a folder inside the included libraries, one named library,
or all included libraries. Adjacent TXT and embedded Metadata remain separate
source choices. Missing/changed-only is the default; deliberate re-read-all is
explicit and an exact no-op does not rewrite Image Knowledge. The preview shows
image count, expected reads, expected cached reuse, held rows, estimated source
work, current competing work, and the fact that observations remain attributed
and reviewable rather than confirmed. Preview inputs are locked while the
snapshot is built. Source/Image Knowledge changes or newly held storage refuse
the accepted plan instead of silently shrinking or broadening it.

Accepted ready paths reuse the existing Image Knowledge initializer, per-image
cache checkpoints, operation journal, global progress/cancellation strip, and
duplicate-job coordinator. The exact Dataset import does not run configured AI
or deep-analyze unrelated images.

The Ingest candidate exposes the same shared preview as one persistent Ingest
action. Its exact choices are the explicit card selection, current state and
content-visible filter, one folder within the configured Ingest inventory, or
all incoming images. No selection ever falls back to the whole inventory. Both
preview availability and accepted-plan freshness/storage rechecks run in the
existing Ingest background lane, then ready paths reuse the same Image
Knowledge initializer without AI or outward file writes. Completion refreshes
the ordinary gallery and inspector state. The unused legacy Ingest evidence
reader was removed rather than retained as a second parser or batch path.

The next bounded candidate makes that shared explicit job durably resumable.
The append-only journal stores one exact request identity for the ready image
paths, selected sources, reread mode, and active automation rules, plus a
content-addressed scope snapshot. Each completed image receives a source-aware
image/TXT/Image Knowledge checkpoint only after its authority and Dataset cache
work succeeds. A rebuilt preview offers **Resume External Evidence** only for
the newest matching interrupted or safely cancelled job, counts verified
checkpoints separately from remaining source reads, and revalidates every
checkpoint against current inputs. Changed Image Knowledge, selected source,
image Metadata, or rules cannot be trusted; an unselected TXT change does not
invalidate a Metadata-only job. Completed or failed jobs are terminal, and a
newer terminal job prevents an older cancelled job from resurfacing. Ingest and
federated Dataset both reuse the same service and initializer rather than a new
worker or queue.

The result-taxonomy candidate extends that same per-image checkpoint instead of
adding a second report scan. Every successful image records whether selected
sources were reread, how many source reads occurred, whether the exact reread
was an unchanged no-op, and the resulting known Tag, unknown Tag, ambiguous,
conflicted, Description, and incoming-rule-suppressed reviewable counts. A
resumed job adds its previously persisted results exactly once. Ingest and
Dataset render one shared bounded completion report that also distinguishes
current reuse, recovered checkpoints, held/suppressed skips, and failures and
repeats that confirmed facts and outward files stayed unchanged. A checkpoint
contract without exact outcomes is not reused as if its totals were known.

The result-taxonomy candidate passes all 234 affected evidence-authority,
Ingest, Dataset, storage, automation, preparation, federated-library, and
recovery tests plus all 47 version/source/roadmap contracts. Its directly
inspected seven-view dark supported-1080p ownership/import/result gate reports
zero layout issues.

The 10,000-image candidate exercises that exact plan, checkpoint, initializer,
and result model with synthetic Metadata rather than adding another reader or
job surface. It interrupts changed-only import at 5,000 durable results,
recovers those results exactly once, and completes the other 5,000. The warm
changed-only preview reuses all 10,000 rows with zero source reads and zero
sidecar writes; already-current rows remain in the frozen scope and result but
do not enter the initializer or journal as no-work checkpoints. The final warm
plan took 11.035 seconds and its execution took 0.089 seconds, correcting the
206.973-second no-work execution exposed by the first scale run. Deliberate
reread-all read all 10,000 Metadata records, classified 10,000 unknown Tags and
10,000 Descriptions, reported 10,000 exact unchanged rereads, and preserved
every sidecar timestamp. The unique provenance-bound passing report is
`logs/scale_profiles/aut06-evidence-20260823T000832959029Z-33516-540d58de.json`.
All 243 affected evidence-authority, Ingest, Dataset, automation, storage,
profiler, and recovery tests and all 47 version/source/roadmap contracts pass.

Known canonical tag names and aliases are resolved to stable System Knowledge
IDs and retained as typed SDXL Tag findings. This proves vocabulary identity,
not image truth. Unknown tag-shaped observations remain typed and attributable;
ambiguous/prose values remain separate. The canonical Rules view now provides
`IMGK-05`'s explicit intent migration for user Automation rules and stable-ID
System Knowledge merge relationships. Unclassified legacy records retain their
compatibility behavior until a person reviews unchanged confirmed Image
Knowledge plus before/after training-projection and incoming-evidence examples
and chooses **Build training captions**, **Reject incoming evidence**, or
**Review image corrections**. New rules record an explicit intent immediately.
Migration is stale-guarded, backup-verified, journaled, rollback-safe, and
reversible without opening or changing images, TXT, Metadata, or files. The
current containment continues to block legacy destructive apply/resume paths.
An exact evidence-rejection rule may reject matching incoming evidence, but it
cannot remove an already confirmed fact. Evidence rejection may suppress a
noisy finding; fact confirmation may add a valid association; caption
combination or suppression affects only the selected projection. All other
findings enter normal review.

Related active training-projection rules are analyzed as one set when a person
creates or edits a merge/combination rule. The shared rule service may remove a matching
prerequisite only when another enabled rule proves the exact reduction and the
reduced result remains among the new rule's inputs. For example, once
`thighhighs + {color} thighhighs -> {color} thighhighs` is active, a proposed
`thighhighs + striped thighhighs + {color} thighhighs ->
{color} striped thighhighs` is stored as
`striped thighhighs + {color} thighhighs ->
{color} striped thighhighs`. Duplicate rules are reused; identical inputs with
different results require review; unbound or unknown reusable values are
rejected. No fuzzy spelling, token overlap, or inferred tag meaning is enough
to combine rules.

The Rules view also exposes a checked, before/after repair list for safely
normalizable legacy overlaps in both user Automation rules and stable-ID System
Knowledge relationships. Applying that list changes only the selected rule
prerequisites after a stale check and verified backup, records exact
operation-journal snapshots, and supports exact latest-repair restore. It does
not open images or change Image Knowledge, TXT, Metadata, captions, or file
locations. More general maximal-compatible modifier-family composition and
dynamic vocabulary generation remain the reviewed `AUT-07` builder rather than
being guessed by this bounded repair.

Report exact reused, reread, known, unknown, ambiguous, conflicted, unchanged,
skipped, failed, and recovered counts.

## Image facts and training-caption projection

The first bounded `AUT-06` implementation slice made **Correct image facts**
and its persistent **Update Matching Images…** action native in the then-current
Automation workspace. The current follow-up keeps the same Dataset-owned
controller and service in a separate **Update image Tags from Tag Encyclopedia**
window, without a permanent Dataset tab or Library Actions entry. Dashboard
offers it only for saved pending maintenance or a prior correction with recovery
available. Recovery-only navigation starts no scan. An unscoped
compatibility launch audits the current working
library; a completed duplicate-tag merge opens the same function with the exact
survivor, donor IDs, and source spellings prefilled and a return trail to Tag
Encyclopedia. Opening the handoff never starts work. Candidate discovery uses
the rebuildable current-library index, then a background preview reopens each
authoritative Image Knowledge record and rejects stale, unavailable, read-only,
ambiguous, unknown, or scope-conflicting identity state.

Checked exact canonical-spelling, stable-ID redirect, missing-identity-link, and
same-identity duplicate corrections write Image Knowledge only. They retain the
existing owner/group, local order, reviewed decisions, provenance, separately
meaningful facts, and exact raw observations; TXT, Metadata, source images, and
file locations remain outside the transaction. Each apply uses the shared
long-work coordinator, cooperative cancellation, a durable pre-write recovery
checkpoint, append-only before/after snapshots, atomic replacement, semantic
and exact-text read-back verification, and stale-safe restore. Progress,
cancellation, and interrupted recovery now identify Dataset as the visible
owner. At that candidate, non-identity correction families remained open; the
source-correction candidates recorded below deliver them.

The current Dashboard follow-up stores only stable reusable scope and aggregate
counts in a rebuildable downstream cache. One typed, path-free classification
now covers direct Tag Details saves, Category Workspace saves, relationships,
accepted Other Names from Tag Details, startup **Use Existing Tag**, Review
Center alias decisions, and duplicate merges. A canonical rename or accepted
alias publishes an alias-cleanup job; a saved direct Tag/Category caption-order
edit, SDXL Tag Category move, or Category-structure change that actually
changes surviving Tags' inherited output order publishes separate Caption and
Metadata projection jobs with the exact affected stable Tag IDs. Blocking
identity ambiguity or orphaning remains in the originating review; presentation,
indexes, derived results, and Review questions refresh automatically. Changes
with no affected live Tags or no effective order change publish no redundant
job. No image path or evidence is cached.
Dashboard reads the combined state
without scanning and **Review Downstream Updates...** opens either the exact
saved alias scope or the selected projection job. Dataset re-resolves an order
scope against the current included-library index and refuses missing identities
or stale scope rather than broadening it. An explicit alias audit replaces any
saved-index estimate with checked-candidate, exact-correction, overlapping-note,
and separately held counts. Alias apply reduces known work and restore requires
a recheck. A fully verified Caption or Metadata result retires only its own
unchanged revision. **Review Organization...** reuses the Dataset folder audit
in an exact read-only saved scope and applies the same revision guard.
Cancellation, partial/unavailable results, failure, and a newer Knowledge change
retain the pending job. The originating save completion states which authorities
remain current, which rebuildable consumers refreshed automatically, and which
optional Dashboard jobs remain.

Relationship and reusable-policy changes use the automatic derived-result
refresh rather than creating a user job. Direct existing-Tag semantic,
Modifier Value composition, Allowed Details, compatibility-batch, and undo
saves publish complete stable Tag and canonical relationship scope, so the
coordinator rechecks only indexed dependent images. A newly created Tag and the
mixed **Manage Relationships** workspace keep the conservative full-library
fallback because their prior consumer scope cannot always be proved complete.
This fallback rebuilds local results only; it does not rewrite Image Knowledge,
TXT, Metadata, or image files.

Category Details applies the same exact automatic boundary to effective Base
Tag and reusable-value-family changes. The Category Workspace compares the
effective before/after dependency of every Tag in the edited branch, including
name-derived Base Tags, and publishes only the stable IDs whose policy changed.
Saved Undo and Redo retain that exact Tag and canonical relationship scope.
Presentation-only edits and dependency changes with no live member Tags publish
no derived refresh.

The same follow-up makes the review consequence-first. It leads with **Link
confirmed image Tags to System Knowledge**; rows and details name the existing
and preferred Tags and state whether visible spelling changes, while internal
stable IDs remain secondary. The apply confirmation repeats that no image fact
is added, identifies every unchanged source, and names **Restore Last
Correction**. Preview and completion actions use separate bounded rows at
supported 1080p.

The next bounded `BUG-029` lifecycle candidate gives Tag Details, startup
**Use Existing Tag**, and Review Center one shared **Review Other Names**
preflight. It resolves every proposed spelling against live preferred names,
canonical Other Names, ambiguous owners, and removed-vocabulary history, then
shows cached confirmed-image, TXT, Metadata, and AI counts separately without
opening image or source files. A live owner collision blocks ordinary saving
and routes the exact two-or-more stable-ID set to **Merge Duplicate Tags…**;
removed history opens its exact recovery view. There is no alias-reassignment
shortcut. Removing an Other Name is blocked when confirmed image uses remain or
the cached impact is unavailable, keeps the current alias intact, and opens the
existing **Update Matching Images…** function with the exact stable IDs and
source names. The core startup and Review Center writers repeat the identity and
tombstone check after UI review so stale state cannot bypass the boundary.

The 2026-08-09 cross-entry candidate passes 162 affected alias-authority,
Character vocabulary, Review Center, Knowledge workbench, startup, selector,
onboarding, documentation, and deterministic public-source tests. Targeted
1180×620 supported-1080p captures cover both a ready addition and a live
owner collision: the source-count columns and wrapped consequences remain
legible, saving is enabled only for the ready plan, and the collision exposes
the existing duplicate-merge route without observed clipping or horizontal
expansion. Live review remained the final `BUG-029` gate for that bounded
candidate; the later contextual candidates and final audit complete the
`AUT-06` reorganization.

The approved `v0.51.0` checkpoint passes all 772 automated tests and the
complete 136-view supported-1080p matrix with zero reported layout issues. The
exact correction preview was also inspected directly, and live user review
completed without another in-scope matching-image correction defect.

Image-level correction may use exact canonical aliases and duplicate stable IDs
because those represent one identity. It may add or propose separately
meaningful facts through reviewed implication and parent/base relationships.
A typed modifier relationship explains a compound but does not make its
detached value another image fact; a base-preserving compound requires its own
reviewed Tag relationship. False assertions and definite same-owner conflicts may be
corrected through their explicit reviewed authority. Broad, specific,
component, and combined tags with different stable identities remain together
when each is valid; caption redundancy is not a data defect.

Missing-association suggestions show the existing target stable ID, exact direct
or transitive relationship path, source fact, and owner/object scope. For
example, `large breasts` may suggest `breasts`; a reviewed decomposition of
`torn dark blue denim jeans` may suggest compatible existing base, parent,
state, material, and color compound Tags without suggesting detached modifier
values. Deduplicate aliases, cycles, and
equivalent paths; honor confirmed-absent and rejected decisions; cap depth and
result count; and never infer the decomposition from words alone. Review is the
default. A separately enabled deterministic fact-expansion policy may add only
the exact bounded suggestions it previews and journals.

The first bounded `IMGK-05` checkpoint exposed that policy through the interim
**Fact expansion** configuration in Rules & Automation while the contextual
`AUT-06` reorganization was still open. The stored policy has a stable
ID and version, is disabled by default, selects only reviewed relationship
families, and caps traversal at one to three steps. It does not run a library
job: it controls whether the universal image-data editor may offer **Add Safe
Related Tags** for exact eligible suggestions. The editor still previews the
target, support, relationship path, and destination and stages one undoable
Image Knowledge edit until the normal save. TXT, Metadata, captions, image
files, and file locations remain outside this policy.

Training-caption projection starts from the complete confirmed fact set. Preview
the source facts, emitted and omitted tags, matched policy, training goal/model/
caption strategy, owner/subject, affected image count, token consequence,
conflicts, and exact TXT or export result. Specificity, implication redundancy,
combination, ordering, and exclusion rules may select `blue striped panties`
without deleting valid `panties`, `striped panties`, or `blue panties` from
Image Knowledge. Default application follows the selected projection profile
and never treats frequency, string similarity, or shared category as proof of
identity or image truth.

The bounded contextual-ownership candidate moves the existing automatic-rule
effect diagnostic into Dataset without creating another engine or rule store.
**Training > Review Caption Rules…** freezes the current
filter, explicit selection, current writable-library scope, or exact saved path
set and opens idle. Unsupported or stale saved scope is refused instead of
falling back to a broader result. An explicit background preview pages and
filters automatic rule effects, retains protected image viewing and the
complete-before versus automatic-after explanation, reports per-image read
failures, and cancels or drains safely on shutdown. A reusable-rule, System
Knowledge, or Dataset refresh discards the snapshot so the diagnostic cannot
disagree silently with a later export. **Review Exact Training TXT Export…**
hands the same frozen paths to the existing profile-aware export dialog, which
recomputes current authority; it does not apply per-rule choices or change Image
Knowledge. Returning reveals the unchanged in-memory Dataset query, page, and
selection because the full-workflow tab never destroys the browser state.

The follow-on separate-folder candidate keeps the existing versioned profile
chooser, then builds an aggregate exact plan for the complete frozen scope in a
cancellable background pass. It lists bounded per-image create, replace,
already-current, rating-excluded, empty, collision, and failed results, with
complete counts, exact caption/target detail, manifest consequence, and required
versus available space. The destination must be separate from every selected
image library. Apply rechecks profile, Image Knowledge, target, manifest, and
space freshness; verifies every replacement backup before the first output
write; writes atomically with read-back; preserves no-op timestamps; journals
durable per-file results; and retains verified partial work after cancellation.
Recovery is stored beside the chosen destination, so choosing that folder again
can exactly restore completed, cancelled, failed, or interrupted work while
refusing newer output.

That candidate was narrower than the complete outward-write acceptance
boundary. At that checkpoint, the deliberate adjacent-versus-separate
destination choice, shared Automation backup preference and approved backup
destination, cross-zone policy detail, and cold/warm 10,000-image scale
evidence remained open; the later `AUT-06` candidates deliver those boundaries.
The automatic-rule diagnostic is still not the final TXT preview by itself.

Training export consumes the canonical
[typed Tag relationship system](TAG_RELATIONSHIP_SYSTEM.md) instead of requiring
one hand-authored pairwise merge for every broad/specific combination. It
resolves aliases, groups facts by owner and scene context, holds definite or
ambiguous contrary values, and applies the selected profile's **Keep Most
Specific**, **Include Broader Tags**, or **As Confirmed** hierarchy policy.
Every hierarchy-derived omission or combination retains its exact relationship
path and concise reason. Existing explicit projection rules remain overrides or
compatibility rules; they do not become a competing semantic graph.

Projection profiles are named and versioned. They identify the target model
family/type and applicable version (including examples such as SDXL and Anima),
training objective, vocabulary/adapter assumptions, caption and trigger
strategy, order, token constraints, and exclusions. The preview explains why
each applicable confirmed fact is emitted, combined, or omitted and can compare
profiles over the same image or selected dataset. The saved job records the
exact profile identity so the output can be reproduced later.

Possible duplicate System Knowledge records, fuzzy spellings, overlapping
meanings, and ambiguous base/specific relationships are not an operational rule.
The contextual workflow shows evidence and hands stable candidate IDs to the canonical
Knowledge/Review workflow owned by `KM-03` and `KM-04`. Accepted reusable
decisions can then invalidate and rerank only affected cleanup results.

Reviewed creation of new reusable tag combinations is the separate `AUT-07`
[Dynamic tag builder](DYNAMIC_TAG_BUILDER.md). It reuses Rules & Automation's wildcard
repository and job/recovery shell, but writes only through the canonical System
Knowledge authority and never treats a generated vocabulary record as evidence
about an image. An approved template may publish a parameterized combination
rule back to the training-caption destination: compatible component facts in
the same owner/object scope project to the existing canonical target with the
maximal typed modifier set. The component facts remain in Image Knowledge.
Conflicting modifiers, different or unknown owners, and a missing canonical
target remain held rather than losing or inventing facts.

## Guided conflict checks

The advanced rule-authoring portion is now native in **Rules & Automation**.
Its canonical editor loads every active typed conflict relationship, shows
stable ID and effective provenance, edits arbitrary symmetric member families,
and verified-saves the exact match scope and structured allowances through the
shared relationship transaction. Shipped rules remain distinguishable from
personal overrides, including preserved overridden authority and disabled
decisions. The runtime evaluator uses this same authority rather than a second
page-local definition set. Tag Details shows a compact effective scope and
**Allow when** summary and opens this editor; the generic relationship workspace
shows scoped conflicts read-only with the same handoff. Saving a rule is
diagnostic only and changes no image, caption, Metadata, training output, or
projection.

Diagnostic conflict rules now produce a current queue rather than an inert rule
list. Review Center's **Conflicts & Guided Checks…** opens without scanning,
retains an exact prefilled image/rule handoff, and explicitly builds a bounded,
cancellable queue from current Image Knowledge. Each item shows the exact
matched values, stable rule ID and provenance/version, structured allowance,
relevant subject/object ownership or ambiguity, and prior per-image exception
or deferred decision in the shared content-safe gallery. Dataset's batch and
single-image conflict entries now hand scope to this owner rather than applying
a page-local conflict writer.

Exact means fail-closed here: if a requested canonical rule is no longer active,
Review Center keeps an unavailable sentinel selected and requires an explicit
replacement instead of broadening to all rules. If any image in a prefilled
Dataset scope is no longer in the current Dataset, no partial scan starts.
Dataset retains only the handoff and no longer carries the unreachable legacy
conflict writer or conflict-mode Tag filters. Footer navigation synchronizes
the displayed row and selected action target.

Individual and compatible shared outcomes are delivered through one
stale-guarded service:
open the universal editor to correct Image Knowledge; accept a durable
per-image exception with a required reason; defer or reopen the exact rule on
that image; undo the last decision while its after-state remains current; or
open the exact canonical rule in Rules & Automation. Ctrl/Shift selection
collapses sibling findings to one image/rule decision and enables one shared
exception, defer, or reopen only when every selected image has the same
canonical relationship authority, accepted/active state, and writable Image
Knowledge. Correcting facts remains single-image because the universal editor
must show the exact current record. Each saved decision uses one append-only
operation, all-image stale preflight, exact before/after snapshots, per-image
read-back verification, written-record-only rollback, and exact multi-image
undo. Every recovery write first verifies that the operation's expected state
is still current; if another editor changes a sidecar during rollback or undo,
its newer record is preserved and any earlier undo restores are recovered. The
service writes only the Image Knowledge sidecar. It never changes Training TXT,
Metadata, pixels, file locations, or the diagnostic rule. Legacy exception IDs
remain reviewable and reopen safely.

One canonical conflict rule stores a symmetric stable-ID member family rather
than duplicated one-way links on each tag. Its match scope is explicit:
image-wide, same subject/character, or the same owned object/assignment. The
rule may also carry structured **Allow when** conditions with explicit
**Any**/**All** semantics, including reviewed exception tags such as `two-tone
hair` or `multicolored hair`, owner separation, and bounded subject-count
predicates. A subject count greater than one does not by itself prove that
incompatible traits have different owners; when ownership is unknown, it lowers
a same-owner match to an ambiguous review item instead of suppressing it.
Editing a conflict from any member tag opens this canonical rule, and every
member's Tag Details view immediately reflects the same effective rule. Exact
object owners remain separate from character owners, and a migrated legacy
exception ID continues to suppress the same rule after canonicalization.

Supported outcomes are: correct the selected image facts in the universal
editor or a previewed batch; accept a durable per-image exception with a reason;
defer; or open the one canonical rule to revise, disable, or replace it. The UI
must distinguish a conflict that already exists from one a proposed automation
change would introduce. No outcome generalizes a new rule from one decision
without the existing reviewed rule-creation path.

## Projection and organization

Dataset owns every visible job that writes adjacent TXT, embedded Metadata, or
managed image file locations. Ingest owns inward evidence import for incoming
images. Shared services may execute the work, and Rules & Automation may own
their reusable policies, but inward import and outward writes must never share
an ambiguous **Sync** action.

- **Export Training TXT** applies one exact named/versioned target-model and
  training-goal projection profile to robust Image Knowledge. The adjacent TXT
  is exported training data, and its projection identity records exactly how it
  was produced.
- **Back Up Tags to Metadata** writes the complete confirmed tag set supported
  by the image container as a portable, loss-aware backup. It does not
  reuse the concise TXT profile, create or modify adjacent TXT, or become Image
  Knowledge authority. Its result identifies the exact managed fields and keeps
  per-image verified, current, unsupported, skipped, failed, and recovered
  outcomes inspectable after completion.
- **Import External Evidence** reads external or subsequently changed TXT and
  Metadata inward as exact attributed evidence until reviewed.
- **Remove from Training TXT** and **Remove from Metadata** are explicit
  source-correction jobs opened from one selected evidence value. They show the
  exact adjacent file, embedded field, value, and current Image Knowledge state
  before writing. A source-only removal preserves any separately confirmed Image
  Knowledge fact; if the value is also false for the image, the preview pairs
  the external correction with a distinct deliberate Image Knowledge correction.
  TXT correction preserves unrelated text and formatting where an exact
  structure-aware edit is supported; otherwise it offers a transparent
  profile-based regeneration preview rather than guessing. Metadata correction
  edits only supported managed tag or description fields and never removes or
  normalizes exact raw generator payloads merely because a parsed tag is wrong.
  Neither action creates a global ignore rule or broadens beyond the frozen
  selected image/value/source scope.

The first bounded source-correction implementation provides the shared core for
one source-only **Remove from Training TXT** Tag operation. Its plan freezes the
exact adjacent path, normalized value, original bytes, Image Knowledge
fingerprint and confirmation consequence, external-write-policy fingerprint,
backup destination, and privacy requirement. It edits only an unambiguous
comma/newline-delimited tag-list TXT and retains the raw spelling and formatting
of every surviving field; mixed prose, ambiguity, symbolic-link targets, and
changed authority are held rather than guessed. Apply verifies protection
before the write, uses an atomic exact read-back, journals the before/after
fingerprints, and offers restore only while the output still matches the
completed correction.

The bounded visible continuation registers
`dataset.source_correction.preview` as the one Dataset-owned destination. Its
compact dialogs resolve the shared backup policy before preview, show the exact
image/TXT/Tag, before and after text, all three meanings, Image Knowledge and
projection consequences, privacy boundary, result, and immediate verified
restore. A stale or non-Dataset image, unsupported source/value/meaning, changed
policy, changed library privacy role, invalid backup destination, changed TXT,
or changed Image Knowledge stops without broadening scope. The universal Tag
Manager uses the same handler for confirmed and pending selections and exposes
**Remove from Training TXT…** only for one Tag present in current live TXT
evidence. Dataset editors require strict membership in the current Dataset.
For an Ingest editor, the image must remain in the current Ingest inventory;
Ingest grants one synchronous in-memory handoff that the shell consumes once,
and Dataset rechecks that exact contextual ownership after preview without
admitting the image to a library. Saved, expired, forged, moved, or rescanned
scope cannot reuse that authority. Unless protection configuration becomes the
next destination, the workflow returns to the same Ingest image and reopens a
freshly inspected Tag Manager so changed TXT evidence is not reused. The
handoff carries exact origin and return context, and staged Image Knowledge must
be saved first. This continuation still does not implement descriptions or
managed Metadata.

The source-correction preview presents three different intentions before any
write: **remove only from this Training TXT**, **the fact is false for this
image**, and **keep the fact but omit it from training**. If Image Knowledge
still confirms the value, the first warns that a future caption export may emit
the valid fact again; an app-owned TXT also becomes an intentionally out-of-date
projection. The second is now a protected paired transaction: it removes every
confirmed-present spelling of the same stable identity, records the reviewed
`confirmed_absent` decision, and removes the exact TXT value while retaining raw
evidence, unrelated facts and placement, descriptions, Metadata, and pixels.
The paired choice requires verified protection because two authority files
cannot otherwise retain crash-safe recovery. Both files are stale-checked,
backed up, journaled, semantically read back, and restored together on ordinary
failure; a later preview recovers an interrupted partial write only while both
targets still match the frozen before/after states. Immediate restore also
preflights both current results before changing either. The third meaning now
routes the exact image/Tag to `dataset.training_captions.preview`, where a
compact control saves or reverses only the per-image `export_excluded`
projection decision. The confirmed fact remains authoritative, existing TXT
and Metadata are untouched until a separate explicit export, and the sidecar
save reuses the established verified backup, stale guard, atomic replacement,
and semantic read-back path. A current Ingest handoff retains its one-shot
context until the projection view's explicit return and rechecks that ownership
before and after confirmation. UTF-8 BOM-prefixed TXT is parsed without treating
the BOM as part of the first Tag and retains the original BOM after correction.
The bounded continuation passes 53 direct checks and 298 broader affected
checks with one expected Windows symbolic-link skip, while the five-view
supported-1080p projection gate reports zero layout issues.

The paired transaction records its inverse direction before either restore
write, so preview-time recovery safely finishes valid mixed before/after states
and holds divergent authority. The paired continuation passes 141 direct
source-correction, Image Knowledge
recovery/decision, projection, export-profile, and UI checks with one expected
Windows symbolic-link capability skip, plus 64 neighboring external-write,
Training TXT export, Metadata backup, Automation ownership, and Ingest-freshness
checks. Its two-view supported-1080p preview/result gate reports zero layout
issues and all 47 repository contracts pass.

The next source-only continuation extends the same stable destination to one
exact Plain Language Description in either a structurally proven app-owned TXT
projection or a single whole-file prose TXT, plus one exact value in the
app-managed `XMP:Subject` or `XMP:Description` field. Training TXT and Metadata
remain independently selectable when the same pending value has combined
provenance. A Tag action returns to Tag Manager; a Description action returns to
Descriptions, including through the same one-shot current-Ingest bridge.
Mixed or multi-description external TXT, duplicate exact descriptions,
unsupported embedded fields, parsed Metadata aggregates, and non-managed raw
generator payloads remain held rather than guessed. Managed Metadata is changed
only on a same-format staged image after decoded-pixel, unrelated-field, target-
field, and Image Knowledge stale verification; protected application and
restore use exact image backups, the operation journal, interruption recovery,
and newer-image holds. Paired Image Knowledge correction for descriptions or
managed Metadata was not part of this source-only continuation. The affected
187-check gate passes with one expected Windows symbolic-link capability skip,
all 114 neighboring workflow checks pass, the seven-view supported-1080p gate
reports zero layout issues, and all 47 repository contracts pass.

The next bounded continuation completes those paired meanings without creating
another source writer or image-data decision model. A false Training TXT
Description removes every exact matching confirmed sentence and records the
same normalized sentence as **Not on This Image** while preserving the
attributed TXT, Metadata, and AI evidence. App-managed `XMP:Subject` and
`XMP:Description` use the same choice and result surfaces, but stage the
same-format source image and verify decoded pixels, the exact target field,
every unrelated Metadata field, and raw generator payloads before the external
write.

Both variants require the shared protected-write policy. The exact source and
Image Knowledge sidecar receive independent stale guards, verified backups,
append-only journal entries, semantic read-back, combined rollback, and one
recovery manifest. A later preview resolves an interrupted partial apply only
when both authorities still match a frozen before/after state; immediate restore
preflights both corrected targets and holds without changing either when the
source image, TXT, or Image Knowledge became newer. Source-only removal and the
separate Tag projection exclusion remain independent choices, and the existing
Dataset/current-Ingest ownership checks and return trail are unchanged.
Description preview performs the same interrupted-work preflight as Tag preview.
After the TXT or managed-Metadata source is replaced and read back, apply also
rechecks the exact paired sidecar result before recording completion; a late
Image Knowledge edit therefore rolls back the source and preserves the newer
sidecar for review.

Outward jobs preview confirmed source authority, selected targets and fields,
destinations, affected/unchanged/unsupported scope, collisions, projection or
container loss, backup space, and organization consequences.

Training TXT destination selection is deliberate and defaults to one same-stem
TXT beside each selected source image, including multi-folder selections. A
separate mirrored tree plus profile manifest remains the explicit alternative.
Both choices reuse `DatasetCaptionExportService`; there is no second adjacent
renderer, planner, queue, or recovery format. The aggregate plan freezes exact
targets, profile and policy fingerprints, create/replace/current/held outcomes,
space, backup location, and privacy roles. A Local Only boundary crossing by
either generated TXT or verified backup requires an additional exact-plan
confirmation. Apply refuses a changed profile, Image Knowledge record, target,
shared policy, or free-space result. Protected recovery is plan-scoped, rejects
paths outside the frozen adjacent target set, and holds the whole restore when
any output is newer. Profile ordering is applied in this export preview; the
old hidden **Update Caption Order** TXT worker is retired.

The shared **Move to Library...** preview offers **Keep current filename** and
**Rename using image hash** policies. Hash naming uses the exact image content
to derive a deterministic collision-resistant stem, preserves the extension,
and applies that stem consistently to the complete owned image family. The
operation retains the original name and location as provenance. An existing
identical hash becomes an explicit duplicate outcome; different authority or
sidecar content never gets overwritten merely because the image bytes match.
The preview shows final names, and the journal records the naming policy for
read-back verification, rollback, and undo.

**Automation settings** owns one shared **Back up originals before external
writes** policy for adjacent TXT, embedded Metadata, and image-file moves or
rewrites. It offers **Always (recommended)**, **Ask**, and **Off**, plus one
designated backup destination. Each preview resolves the effective policy and
reports exact source count, estimated bytes, available space, privacy-zone
compatibility, copy/read-back support, and whether journal-backed restore will be
available. When backup is required, every original and its manifest is copied
and verified before the first mutation; insufficient space, an unavailable or
incompatible destination, or failed verification stops the job without changing
targets. Local Only content, names, and manifests remain inside an explicitly
approved destination in the same Local Only zone, and routine reporting exposes
aggregate completion only. Choosing **Off** is explicit per policy/job and never
weakens stale-file checks, atomic/verified writes, or the operation journal.
Restore refuses a target changed since the job rather than overwriting newer
work.

Execution uses the existing reconciliation, move, and operation-journal
services with stale-file checks, atomic or verified copy/write behavior,
read-back, cancellation, restart recovery, whole-batch reporting, and undo where
the underlying operation supports it. A Knowledge edit may link to the exact
contextual action with an affected count, but never starts an outward job automatically.

The current organization consumer is the shared Ingest/Dataset **Move to
Library...** plan plus Dataset's single-image **Reorganize Image...** handoff.
The protection choice is resolved before the background destination read. The
exact plan then reports the selected family/file count, conservative backup
bytes, verified available space, backup location, copy/read-back behavior,
destination naming, and Local Only consequence. Apply rechecks every family and
destination, creates and verifies all protected originals before the first
optional projection or file move, and binds the protected scope and recovery
manifest to each existing move-journal transaction. Ingest projection changes
use operation-local rollback within that outer protected transaction rather
than creating a second durable backup. With protection Off, the existing
verified transfer, interruption recovery, and stale-safe Undo remain active.
Problems-folder movement is a recovery route owned by the separately planned
recycle/return workflow, not a second organization-policy consumer.

The completed `KUX-02` boundary first added one bounded **System Knowledge**
maintenance destination in the then-current workspace. `AUT-06` has now moved
that controller into **Tag Encyclopedia > Knowledge Actions > Review Safe
Fixes…** and removed the Automation tab. The canonical Knowledge-owned function
ID opens it with typed Tag Encyclopedia scope but does not run a scan; saved
`system_knowledge.*` Automation routes redirect at the shell. The check is
non-mutating, **Review Safe Fixes...** displays exact proposed records, and
**Apply Checked Fixes** rejects stale authorities before a verified two-store
backup/recovery transaction. Organization, sensitivity, and
missing-relationship decisions remain Tag Encyclopedia review views. This
relocation does not pre-implement the future library-wide import, projection,
history, settings, or job architecture described below.

## Scale, caching, and verification

Contextual workflows consume `PERF-03`'s shared coordinator and local
rebuildable indexes. Matching jobs deduplicate, visible interaction takes priority, and
completed fingerprints prevent unchanged work from being offered as new. Cache
damage or unavailable/shared storage remains explicit and never grants write
authority.

Verification includes at least:

- 10,000-image changed-only and deliberate re-read-all Metadata jobs, including
  interruption, restart, no-op reuse, and unavailable/read-only sources;
- exact/alias identity correction, bounded missing-association suggestions,
  maximal-fact preservation, goal-specific deterministic projection, fuzzy
  vocabulary handoff, multi-subject ownership, and newly introduced conflict
  holds;
- guided conflict correction, exception, defer, rule-edit handoff, stale result,
  and compatible/incompatible multi-selection;
- training-TXT-only, complete Metadata tag backup, deliberately combined outward
  jobs, exact TXT/Metadata source correction, paired versus source-only Image
  Knowledge correction, raw-generator-payload preservation, external-evidence
  import, file organization, collision, rollback, cancellation, and unchanged
  timestamp preservation;
- cross-page prefilled scopes, current/error/partial/recovery states, keyboard
  and assistive access, content safety, and supported 1080p layouts.

The 2026-08-24 completion audit confirms every ownership-matrix row has one
reusable authority, contextual owner, stable destination, and shared
implementation, and all five roadmap prerequisites are complete. The final
conflict queue gate exercises deterministic 10,000-image queue control flow,
retains the 5,000-decision bound, and cancels at the requested boundary. A
separate real 10,000-call selected-rule evaluator regression proves unrelated
rule families are skipped and completes in 0.09 seconds on the verification
host; progress delivery is bounded to roughly 200 updates. The disposable
AUT-04 derived-result cache is not an authoritative queue substitute because it
does not retain accepted conflicts or every match-identity field. Compatible
and incompatible keyboard multi-selection,
all-image stale preflight, append/read-back failure rollback, and stale
multi-image undo are deterministic tests. All 195 affected ownership, route,
conflict, Review Center, Automation, and Dataset checks pass; all 16 targeted
1080p states report zero layout issues, and the selected-row conflict state was
inspected directly. The corrective `BUG-128` gate additionally passes all 203
affected tests, 141 neighboring authority/evaluator tests, and 43 repository
contracts; the rerun 16-state visual gate reports zero issues.
