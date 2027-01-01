# CollectiGen

<img src="assets/brand/collectigen-mark.svg"
     alt="CollectiGen logo: a segmented blue collection loop releasing one diamond pixel"
     width="112">

**Collect. Identify. Organize. Generate.**

CollectiGen is a Windows desktop application for organizing, reviewing, and
exporting structured image-dataset tags. `.tags.json` sidecars are the
authoritative Image Knowledge record; app-written `.txt` files are explicit
exported training data, while managed image Metadata tag fields are a portable,
loss-aware backup of confirmed tags. External or subsequently changed TXT and
Metadata remain reviewable import evidence.

## Start here

The current application candidate is **v0.99.0-alpha.1**, an unpublished
private checkpoint on the first Community-alpha line. It remains pre-v1
evaluation software rather than a feature-complete beta or stable release.
Publication and announcement still require their own approval and release
gates; an unofficial mirror or locally built package is not an official
CollectiGen release.

- [User guide](docs/USER_GUIDE.md): safe portable startup, first run, everyday
  workflow, data ownership, offline/AI behavior, accessibility, recovery,
  troubleshooting, limitations, and download verification.
- [Offline-first release audit](docs/OFFLINE_FIRST_AUDIT.md): the shipped
  network boundary, separate model/component packs, and release verification
  matrix.
- [Supported local-AI baseline evaluation](docs/AI_BASELINE_EVALUATION.md): the
  privacy-safe quality, hallucination, content-safety, speed, and memory review
  that closes the remaining `AI-01` evidence gate.
- [Windows prerequisite](WINDOWS_PREREQUISITES.md): the official Microsoft
  Visual C++ x64 requirement and offline recovery.
- [Privacy](PRIVACY.md), [support](SUPPORT.md), and [security](SECURITY.md).
- [Current release notes](docs/releases/v0.99.0-alpha.1.md) and
  [versioned public screenshots](docs/PUBLIC_MEDIA.md).

![CollectiGen Dataset page showing three synthetic image cards and the selected image's training-profile projection decisions.](docs/media/v0.96.0-alpha.1/dataset-training.png)

*Synthetic v0.96.0-alpha.1 fixture. CollectiGen previews the exact training projection
before writing optional Training TXT.*

## Product vision

The Unreleased workspace adds **Resolution** filters to Ingest and Dataset and
**Rules & Automation → Resolution Policy & Automatic Resizing**. Preview exact
dimensions, create protected Lanczos or supported local ESRGAN Safetensors
versions, recover them, and return results through normal Ingest. See the
in-app guidance for supported formats, bounded AI-model qualification,
limitations, and the consolidated review checklist.

The Unreleased development workspace adds **Setup → Models…** for reviewed
folder indexing, provider evidence and staged acquisitions. **Dataset → Plan
Training Dataset → Models & Guidance…** carries dated model-specific captions
and reviewed machine-aware configurations into the same training plan. See
[model resources](docs/MODEL_RESOURCE_REGISTRY.md) for the current review
boundary. These additions are not in the previously packaged v0.99.0-alpha.1.

Guidance should also account for the user's machine and intended results:
recommend suitable configurations with clear speed, memory and quality
tradeoffs, while keeping the same advanced settings available for deliberate
customization. Existing setup detection and local-AI benchmarks are foundations
for this planned training/generation guidance.

The long-term direction includes awareness of widely used image and video
generation models, their processes, and training methods. The app should use
that knowledge and the user's reviewed Image Knowledge to guide suitable data,
settings, training, and generation through supported tool connections or
selectively incorporated capabilities. Broad model/video guidance remains
planned. The unpublished v0.99.0-alpha.1 candidate includes the first qualified
local SDXL LoRA workflow described below.

The interface goal is a fast, modern, clean, consistent workspace for tens of
thousands of images. Users should be able to automate supported routine work,
review only the exceptions they choose to handle, and make quick manual
corrections with details and advanced options readily available. The user
controls the degree of automation. See the [design contract](docs/UI_AND_DATA_DESIGN.md#speed-automation-choice-and-manual-review-at-scale)
for the current direction and remaining refinements; this is a design goal,
not a claim that every workflow already meets it.

The shared left navigation offers Expanded labels or a Compact Icons rail;
the mode applies to every section and returns after restart. Ingest and Dataset
also remember separate Summary visibility choices. Selecting an image refreshes
its details without changing pane visibility, keeping gallery width and card
flow stable until the user explicitly shows or hides Summary.

CollectiGen's intended workflow is to help users collect images, identify and describe them, organize them into a library searchable by Tags or Descriptions, and build Image Knowledge as robust as the available evidence and reviewed decisions allow. That knowledge should then help users select image sets, emit reproducible training data, set up training, and eventually generate new or remixed images. Users should be able to enter at any stage and carry their selection, knowledge, resources, and provenance into the next. This is the product direction; the capability descriptions below distinguish current workflows from planned training and generation integrations.

Generation planning is available from **File → Plan Image Generation**, Setup's
**Generation Connections and Plans**, Dataset's **Generate images** tab, Models,
and Image Data's **Metadata → Generation**. Choose reproduction, a reviewed
variation or a new goal; original generation evidence remains read-only. Review
the before/after changes and missing-resource or translation issues, deliberately
apply selected knowledge fragments, then save or export the neutral plan.
Planning works without a generator. The local SwarmUI adapter supports
one literal-prompt SD1/SDXL image through a managed
local backend, with an exact checkpoint binding and its embedded VAE. Multi-stage
graphs, LoRAs, other inputs and unsupported settings remain available in neutral
export. Submission is always explicit. Retained jobs expose recovery; verified
results return through normal Ingest. Choose the ingested result in the retained
job to record an outcome, which informs later guidance without confirming image
facts or automatically changing a future request. A small SDXL generation and
normal Ingest return passed local qualification; the consolidated user workflow
review remains open. This does not establish output quality or every model's fit.

Dataset's **Prepare for training → Concept Groups** maintains named image
collections such as a character or style. Create a name and optional description,
then use **Add Selected to Concept** for an exact Dataset selection. An image may
belong to several concepts; membership changes never move/delete images or change
confirmed facts. **Prepare Training Plan** starts the existing target, caption
and dataset review with a frozen concept snapshot. Growing the concept later
does not alter saved plans or runs. Missing, moved or replaced images need review;
CollectiGen does not silently substitute images. **Recover Saved Groups** checks
an interrupted membership save without replacing unrelated saved changes.

Operation is primarily offline. Users may choose to gather additional information from the internet where sources and supported adapters are available. Such enrichment should retain its source and freshness, remain useful from a local cache, and report unavailability without blocking ordinary local work. Online information is reviewable evidence; it does not silently replace confirmed image facts. Installed local capabilities remain usable without connectivity, and remote queries retain the boundaries described in [Privacy](PRIVACY.md).

Neutral Image Knowledge, System Knowledge, and versioned adapters connect the workflow across generators and model families. Preserve exact attributed generator payloads alongside normalized settings, SDXL Tags, Plain Language Descriptions, and reviewed decisions. Models are first-class managed resources with identities, compatibility, and lineage for fine-tuned, merged, converted, or other derived versions. Explain the user's goal, readiness, consequences, and next action in plain language, while revealing complexity progressively and keeping expert detail inspectable.

Image Knowledge aims to retain every separately meaningful valid confirmed tag
association for an image rather than storing a caption-pruned subset. Reviewed
tag relationships can suggest missing compatible facts; training profiles then
derive concise, goal- and target-model-specific TXT or export projections
without deleting those source facts. Different versioned profiles—for example,
SDXL or Anima strategies—may produce different reproducible captions from the
same robust record.

Dataset currently offers three conservative named export strategies: SDXL Tags
plus confirmed descriptions, SDXL Tags only, and confirmed descriptions only.
The exact first selected result is previewed before **Export Training TXT**;
the separate output includes a manifest with the complete profile snapshot,
stable version/fingerprint, relative TXT names, and content hashes. App-written
adjacent TXT records the same profile provenance. **Manage Profiles…** in that
preview can duplicate an immutable CollectiGen profile into a versioned user
profile, record its target and training objective, and choose the exact Image
Knowledge groups and reviewed projection behavior it includes. Profile saves are
stale-guarded, backup-first, read-back verified, and never alter Image Knowledge,
TXT, Metadata, or images. Rules & Automation remains the canonical editor for
reusable behavior, while Dataset owns the contextual training-caption preview
and export experience. Dataset's **Prepare for training → Review Caption Rules** owns
the bounded automatic-rule diagnostic and exact frozen scope; Rules &
Automation keeps rule authoring only. The profile-aware export dialog chooses
the versioned strategy, then defaults to verified same-stem adjacent TXT while
clearly offering a separate mirrored tree and manifest. Both choices use one
aggregate background plan that discloses create, replace, already-current,
held, excluded, empty, required space, and destination consequences. Rules &
Automation owns one shared **Back up originals before external writes** policy:
Always, Ask for each operation, or Off, plus a protected backup folder outside
every named image library. A protected plan verifies every replacement backup
before the first write and exposes stale-safe restore for its exact frozen
targets; Off states that the new write creates no recovery while leaving prior
protected operations available. This policy applies to content replacement,
such as rewriting TXT or managed
Metadata; ordinary library relocation does not duplicate the complete source
family into backup storage. Moves instead use verified transfer, rollback, the
operation journal, and Undo. Cross-zone TXT or backup destinations require a
separate exact-scope confirmation, and a policy
change after preview invalidates the plan. Unchanged output keeps its timestamp,
profile ordering is part of this canonical export, and Dataset no longer
retains a competing caption-order TXT worker.

Dataset's grouped Summary keeps confirmed Tags, Descriptions and Characters
beside their current state, with full source details and **Edit Image Data…**
readily available. Compact previews preserve every confirmed fact.

Choose **Plan Training Dataset…** from Dataset's library or selection actions,
then choose **Selected Images** or **Matching Results** with exact counts across
pages. The chosen ordered scope freezes before the read-only review and can
continue to a complete manual training-package handoff. The goal-led review keeps Image
Knowledge, profile readiness, dataset evidence, permission uncertainty, split
roles, and trainer-neutral settings distinct; every inclusion, exclusion, and
role override remains explained. After the stricter package gate passes,
**Continue to Package…** previews stable image/caption names, exact captions,
loss-aware technical transforms, exclusions, split indexes, manual adapter
configuration, destination, resource estimates, and source-neutral provenance.
CollectiGen stages those files beside the destination, verifies every byte and
decoded image before an atomic no-replace publication, and leaves the source
library unchanged. Completion can reverify the package, compare a deterministic
rebuild, or recover an interrupted commit-ready stage only after the same live
candidate plan is rechecked. The manual adapter does not claim named-trainer or
tokenizer compatibility and never installs or runs a trainer. The separately
reviewed local execution adapter supplies those checks for supported packages.

Training Setup's **Configure Training Handoff… → Choose Local Model…** can now
inspect an explicitly selected local `.safetensors` file, register its exact
SHA-256 identity and use it as the plan's base model. Registered copies share
one identity and remain searchable; use rechecks their bytes. File identity
does not prove the declared family or trainer compatibility. The
[model resource foundation](docs/MODEL_RESOURCE_REGISTRY.md) keeps locations
private and retains recoverable registry writes and adapter-facing output
lineage without loading models or starting training.

From a verified package result, **Review Trainer Settings…** carries the goal,
exact captions and split roles into a read-only SDXL LoRA proposal. Inspect
requested versus proposed settings, bounded expert recipe choices and honest
readiness gaps. Changing a recipe clears the previous preview until inputs are
reverified. The [trainer review contract](docs/TRAINING_ADAPTER_PREVIEW.md)
describes this step; it writes no trainer configuration and does not start training.

The v0.97 candidate offers **Prepare Local Training** for the exact
qualified official SDXL 1.0 base with rank-32 UNet LoRA, BF16 training, FP16 saved
weights and gradient checkpointing on the supported Windows CUDA runtime.
Use **Setup → AI Configuration → Components & Downloads → Trainer Setup…** to review a managed
trainer or compatible existing installation and save tokenizer/output locations.
Preparation rechecks the package, software, resources and local GPU; **Start**
requires a separate review of the exact run and destination. Monitor progress,
cancel, recover or explicitly resume supported checkpoints from **Training
History…**. Results are independently verified before model-lineage registration.
Offline runtime packs, repair and rollback are available through Trainer Setup;
normal internet remains available for deliberately chosen setup downloads.
Other models and configurations retain manual export. Qualification establishes
the tested execution path, not output quality; newer SDXL, Anima, Krea and video
coverage remains planned separately.

Format-v4 SDXL profiles also choose a reviewed Tag hierarchy policy: **Keep
Most Specific** emits the most detailed compatible value for each known owner,
**Include Broader Tags** retains reviewed ancestors when a vocabulary expects
them, and **As Confirmed** preserves compatible confirmed Tags for historical
or investigative use. Contrary branches are held for review instead of being
silently resolved, and unowned facts are not assigned to a character by guess.
The export manifest records the exact relationship fingerprint and per-fact
relationship path. Older format-v3 profile snapshots retain their prior output
and fingerprints.

Tag Encyclopedia's **Manage Relationships** workbench separates **Names &
Meaning**, **Reusable Details**, **Compatibility**, **Characters**, and
**Migration & History**. It is the batch/audit surface, while Tag Details and
focused typed-record editors own individual changes. Supported actions default
to selected Tags, make the complete filtered scope explicit, preview every
change, unchanged row, and hold, then use one recoverable writer and one-session
Undo. Names/meaning handles Broader Tag and Also Means; Reusable Details shows
and filters current effective policy before applying broad, narrow, branch,
exact-value, remove, or reset batches; Compatibility creates one scoped
symmetric family; Character and migration records remain direct handoffs or
read-only evidence where one shared batch meaning would be unsafe. Tables load
200 rows at a time while complete filtered scope counts remain exact. The full
legacy migration report remains separate from records with an implemented
review path and never guesses unsupported migration decisions. Reviewed shipped
Contrary Values now distinguish same-object size, length, and visual-style
decisions from whole-image censoring decisions; `two-tone` is correctly treated
as a narrower `multicolored` pattern instead of a contradiction. The first
bounded shipped-vocabulary audit now gives 78 Tags useful reviewed Meaning &
Usage notes, corrects 73 Categories, separates **Occupation / Role** from
Apparel > Uniform, and adds narrowly supported broader, Allowed Details, and
modifier relationships for suggestions and future training projections. Tag Details is
the ordinary Other Name writer:
it runs the same consequence-first preflight as startup **Use Existing Tag** and
Review Center, previews cached confirmed/TXT/Metadata/AI uses separately, and
writes layered
canonical ownership plus the `aliases` old-reader projection as one recoverable
transaction. A spelling already owned by another live Tag cannot be moved by an
ordinary alias edit; inspect the owner or use the recoverable **Merge Duplicate
Tags…** workflow. Removed-vocabulary names retain their stable identity and open
that recovery path. Removing an Other Name stays blocked while confirmed image
uses need the reviewed matching-image correction, and unavailable cached impact
fails closed without starting a scan. Duplicate identity merge, application
lookup, and confirmed Image Knowledge resolution share that authority; a
disabled canonical alias cannot be revived by stale inline data.
Active Tag and Category search, bounded pickers and palettes, galleries,
Review Center, Automation choices, matching-image correction, content-rating
refresh, duplicate merge, and Character Knowledge bridges now consume the same
effective canonical names rather than reading the old projection directly.
All 20,308 meaningful shipped declared aliases now have canonical default
authority after a collision/provenance audit; one self-alias is omitted as a
no-op. Archive, pack, historical-output, report-only migration, and inline old-
reader projections preserve their exact stored values. Tag Details
writes layered Broader Tag / Also Means records plus their `parent_id` /
`implies` old-reader projections through the same kind of recoverable boundary;
damaged typed authority blocks editing rather than reviving an inline writer.
Every explicit shipped parent and implication is now compiled into reviewed
canonical default authority as 85 Broader Tag and 61 grouped Also Means records;
the unchanged inline fields remain only old-reader and historical projections,
and a deterministic check rejects drift or unresolved identities.
Effective Base Tag and cycle resolution, Allowed Details inheritance, Tag
Encyclopedia search and relationship health, duplicate merge, and explicit Tag
removal now read that canonical semantic authority too. Canonical relationships
need not be present in the projection to take effect; disabled canonical history
suppresses stale inline values, and multiple active Broader Tags resolve to no
base until reviewed instead of silently inheriting a Category default. The
inline fields remain lifecycle and old-reader projections while archive, pack,
migration, and historical-output payloads preserve their exact stored values.
Tag Details shows Contrary Values symmetrically as a read-only effective view and opens the
selected Tag in the canonical relationship workspace. Inline conflict
compatibility records are disclosed there and can be migrated after choosing
their reviewed context; the typed record and old-reader projection save or
recover together. Other legacy relationship kinds remain explicitly pending.
The governing
authority, context, migration, and remaining consumer gates are documented in
the [typed relationship contract](docs/TAG_RELATIONSHIP_SYSTEM.md).
AI or imported evidence that uses a unique reviewed Other Name resolves to and
suggests the preferred canonical Tag while retaining the observed spelling as
attributed raw evidence. One alias cannot identify two live Tags; an ambiguous
claim is held for review rather than guessed or emitted twice. Other Name saves
change System Knowledge only; matching confirmed image spellings and external
TXT/Metadata remain unchanged until a separately previewed downstream job.

The intended experience is continuous: bring in new images; preserve and interpret how they were made; tag, describe, search, filter, and organize them; discover or import compatible models and resources; prepare reproducible training data; hand work to local trainers; register improved or newly derived models; create safe edited derivatives; generate new images through local adapters; and bring those results back into the same managed library with their lineage intact. Individual engines may remain specialized, but their setup, inputs, results, status, and recovery should feel like one coherent application workflow.

An offline **Learning Library** should be available throughout that lifecycle. It provides fast search, plain-language concepts, task-based guides, compatibility explanations, examples, troubleshooting, and contextual Help without requiring a browser or connection. Version-specific guidance retains its source, license, applicable tool/model versions, and update date so approachable explanations never come at the cost of accuracy.

The [user guide](docs/USER_GUIDE.md) is the public source of truth for current
supported behavior; future ideas are not release promises. New and revised
interfaces follow the canonical [UI and data design contract](docs/UI_AND_DATA_DESIGN.md),
which keeps relational-data behavior, shared components, scale, accessibility,
saving, and verification consistent across feature tasks.

Shared folders are a supported library topology, not merely an import source. Portable images and authoritative sidecars may live in a team workspace, while each computer keeps rebuildable indexes, caches, settings, and temporary job state locally. CollectiGen must detect concurrent changes before writing, preserve both sides for review instead of using last-writer-wins, and remain useful when a shared drive becomes slow, read-only, temporarily unavailable, or reconnects after offline work.

Setup's **Library & Storage > Locations** page stores image libraries as stable
named peer profiles. Each library is explicitly **Local Only**, **Network /
Shared**, **Cloud Drive / Synced Folder**, or **Removable / Archive**. A personal
collection and a synchronized folder shared with friends can remain configured
together, contribute to one filtered **All Libraries** catalog throughout the
app, use the same Dataset tools, and stay visibly distinct through their stable
source badges. The **Default** library supplies initial focus and compatibility
for older single-folder actions; changing it or the multi-library filter never
moves, mixes, downloads, or synchronizes files. Existing working-folder settings
are treated as Local Only when upgraded. Adding, editing, defaulting, filtering,
or removing a definition does not move or scan files. Cloud files kept
available offline work normally; the cloud type itself is not a restriction,
while online-only content remains catalog-visible without a passive bulk
download. Ingest and Dataset can move reviewed complete image
families to a named library through an exact verified-transfer preview. Their
shared saved naming choice either keeps the current filename or applies the
image's full SHA-256 stem to every recognized family member; exact duplicates
remain at the source for review and conflicting families cannot overwrite.
Same-volume rename is reserved for Local Only-to-Local Only movement. If either
endpoint is Network / Shared, Cloud Drive / Synced Folder, Removable / Archive,
or an unsupported fail-closed role, CollectiGen copies the complete family,
verifies destination bytes, and only then removes the source.
The same preview includes a destination-safety decision bound to the exact
image hash. Library moves do not require Mark Reviewed. Missing or over-policy
ratings show warnings with a **Move with Warnings** action. Suspected prohibited content
remains held from non-local destinations, while a confirmed prohibited-content rule
blocks that destination. A cloud/shared finding may move inward to a Local Only
library for human review. Gallery cards show an upper-left red safety flag for
confirmed or suspected rules; suspected AI/imported evidence remains explicitly
unconfirmed, never changes the four-level sensitivity rating, and can be
corrected through the normal image-data editor. CollectiGen does not silently
delete, report, upload, or make a legal determination about a file.
Setup also stores one separate machine-local **Recycle Bin** location. Dataset
and Ingest cards offer active-image or selected-batch **Move to Recycle Bin…**;
Dataset also offers **Move to Ingest…**. Each action previews the exact image,
`.tags.json`, TXT, and XMP family, refuses overlaps and collisions, and reuses
the same verified journal and Undo authority as library moves. **Library
Actions > Open Recycle Bin and Orphan Recovery…** restores exact origins,
returns items to Ingest or a named library, and is the only place that offers a
fresh exact-file permanent-delete confirmation. Permanent delete defaults to
Cancel and stays unavailable for uncertain identity, path, or recovery state.
Restores or routes involving a non-local named-library role use verified
copy/read-back/remove and require a separate exact Local Only boundary checkbox.
Its report-only orphan audit explains missing/moved images, shared stems,
unsupported formats, filename normalization, placeholders, and app-owned
recovery scope before selected verified companions may be moved to Recycle.
See [Recycle Bin and orphan recovery](docs/RECYCLE_AND_ORPHAN_RECOVERY.md).
Dataset's **Organize > Find Duplicates…** builds a
rebuildable machine-local fingerprint index across the current filters,
selection, included or named libraries, one Tag, Ingest, or a chosen folder.
It distinguishes byte-identical files, exact decoded pixels in different
containers or Metadata states, and explained visual candidates; similarity is
never called exact. Paged safety-aware sets provide linked zoom/pan comparison,
Image Knowledge and provenance evidence, a blank-by-default reference choice,
durable **Keep Both / Mark Distinct**, universal editing and organization, and
an explicit non-reference Recycle Bin preview. It never silently removes a
file, merges Image Knowledge, overwrites an original, or treats age or file
size as authority. Scope preparation and comparison stay in a cancellable
background task; changed-image fingerprinting uses up to four workers while
leaving one detected CPU available for the interface. See
[Duplicate finding and safe resolution](docs/DUPLICATE_FINDING_AND_RESOLUTION.md).
Ingest also offers **Add Images...** for selected files or a folder: it reports
duplicates, collisions, unsupported entries, space, storage roles, and preserved
subfolders before **Copy to Ingest** or **Move to Ingest**. Copy preserves the
original, Move removes it only after read-back verification, and both retain
journaled recovery and contextual Undo without confirming imported evidence.

Cloud-synchronized libraries are inspected without opening pixel or sidecar
content first. Online-only Windows Offline/Recall files stay visible through
saved catalog information but do not trigger an implicit download for a
thumbnail, content check, AI run, edit, migration, or transfer. Obvious local
sync-conflict copies hold the affected family for review instead of choosing a
winner. Read-only, disconnected, and saved-unverified entries carry exact
recovery guidance; available images in other included libraries remain usable.
After the sync provider restores local files or a conflict is resolved, Refresh
revalidates the library before writes or moves become available again.

## First run and remembered libraries

A genuinely new profile automatically opens a resumable guided checklist before CollectiGen
touches an image library. It configures the Incoming Images, default library,
Problems, Recycle Bin, and AI-model locations; starting behavior; application channel; and
the separate **Default unblurred range** and **Always blur** overrides shown in
Setup. Saving the checklist does not scan, move, rewrite, download, or organize
a real library.

Until Incoming Images is selected, Ingest remains an explicit zero-image state
and never scans the application directory. New profiles default to image-hash
filenames, Rating/Visual Style/Species organization for ordinary images, and
Rating/Visual Style/Character Source/Character for known characters, with
the optional `Unsorted` fallback off and only the Character Source and Species
containers enabled. When a value is missing, that level is skipped and sorting
continues with the next configured level or the nearest resolved parent. Saved
custom fallback names remain enabled; the former implicit `Unsorted` default
becomes opt-in.

Optional local AI has a separate consequence preview and confirmation. The
recommended setup detects the available NVIDIA GPU, selects two complementary
WD taggers for consensus, uses a safe CPU or GPU batch profile, and adds
JoyCaption only when its reviewed NVIDIA profile is supported. JoyCaption uses
256 output tokens and selects NF4 below 24 GiB VRAM or BF16 at 24 GiB and above.
After the confirmed downloads and installation, an optional quick benchmark
uses disposable synthetic images, saves only timing/tuning results, and lets the
user start with measured settings. Images are never uploaded. The same workflow
can also use reviewed Offline Model and Offline AI Component Packs; replacements
are staged so failed or interrupted setup preserves the prior installation.
Existing upgraded profiles are not treated as first run, and the checklist can
be reopened from Setup without resetting user data.

After a library has been checked once, its rebuildable machine-local Dataset
view opens immediately on later starts. Exact image, TXT, and Image Knowledge
fingerprints validate in the background; unchanged typed evidence and protective
display ratings are reused without reopening sidecars or rereading Metadata.
Only missing, changed, stale, or deliberately refreshed work is processed again.
Dataset search uses that local view to match filenames, folder paths, confirmed
SDXL Tags, and confirmed Plain Language Descriptions while keeping Tags and
Descriptions in separate typed fields. A pre-description cache remains useful
for saved filenames and Tags while a library is unavailable, then refreshes its
readable rows once before providing Description matches.
Dataset Browse also keeps cached Image Knowledge status separate from Training
TXT projection health. **Images with Problems** filters the current working
library, while the separate Problems storage location remains an explicit
**Organize > Problems Folder…** recovery route; neither filter
starts a second whole-library attention scan.
The same local view keeps a normalized SDXL Tag evidence index for Tag
Encyclopedia, Category Workspace, and Review Center example searches. It is
updated transactionally with saved Dataset rows and reused across restarts, so
the first selection does not reparse the whole saved library. An older cache is
upgraded only from its disposable local rows, and a missing or damaged index is
rebuildable. Saved evidence remains explicitly subject to the ordinary
background freshness check, especially while a shared library is unavailable.
When a remembered library contains older Image Knowledge records, every
backup/read-back-verified schema upgrade also commits a rebuildable local
completion checkpoint before progress advances. **Cancel Safely** stops format
checking or migration after the current image; reopening begins at the retained
count, excludes unchanged completed sidecars from another header scan, and
preserves successful upgrades when another record fails or is read-only.
If the automatic Ingest refresh finds an unreadable or malformed record, startup
continues without an acknowledgement-only modal. Persistent **Ingest Attention**
groups bounded examples and opens the existing Problems inspector; unchanged
failures do not repeat their announcement, and no malformed authority or raw
evidence is rewritten merely to report or dismiss the issue.

## Windows application runtime

Release copies of CollectiGen include a private Python runtime under
`data/runtime/python`. The Qt launcher always prefers this bundled runtime, so
end users do not need to install Python or modify `PATH`. Package and model setup
from inside CollectiGen also targets this private environment. Python, pip,
PySide6, Pillow, and ExifTool are present before the application is shipped;
the startup repair prompt is only a fallback for an incomplete or damaged copy.
Public packages do not include the Microsoft Visual C++ runtime DLL copies from
the upstream Python/PySide6 binaries. The launcher first verifies the official
system-wide x64 prerequisite described in `WINDOWS_PREREQUISITES.md`; it does not
download or silently install that prerequisite.
The launcher validates the manifest, versions, imports, and critical-file hashes
before use, then hands normal
Windows startup to `pythonw.exe` so no empty command prompt remains open beside
the application. Native startup errors and repair prompts remain visible. A
confirmed repair downloads into a separate staging folder, verifies it, and only
then replaces the private runtime; a failed repair preserves the previous copy.
The Qt bootstrap can also repair broken core packages and retry once in a clean process.
The application does not require Tkinter. The superseded legacy interface and
its preview-launcher alias have been removed after native parity verification.

### Approved portable prerelease distribution

The approved CollectiGen prerelease and v1 format is a portable Windows x64
ZIP, not an installer. v0.99.0-alpha.1 is the current private candidate on the
first Community-alpha line; only a separately approved GitHub prerelease is an
official public download.
Extract the complete ZIP to a stable folder that the current user can write, then
run `Start_CollectiGen.bat`. Do not run it from inside the compressed-folder view
or place it under `Program Files`. Ordinary startup and CollectiGen application
updates do not require administrator access; the separately obtained official
Microsoft Visual C++ prerequisite may require a Microsoft-signed UAC prompt.

CollectiGen's public Windows package has no Authenticode publisher signature. Windows may
show **Windows protected your PC**, **unrecognized app**, or **Unknown publisher**,
and managed devices may block unsigned software entirely. Before first use,
compare the ZIP's complete SHA-256 with the release `.sha256` and signed manifest.
The reviewed public-source verifier can additionally validate the detached RSA
release signature and every inventoried package file. See the complete
[Windows distribution and trust contract](docs/WINDOWS_DISTRIBUTION.md).

Portable installations support verified automatic updates and exact rollback
when public release discovery is reachable without embedding a shared credential.
Setup always provides a manual check and can opt in to checking release metadata
at startup. Both paths show the verified signed release notes and ask before any
update package is downloaded or prepared.
The public alpha is a GitHub prerelease. Its signed manifest uses the
existing `beta` compatibility value for the broader prerelease update channel;
public wording identifies it as **prerelease (currently alpha)**, not as the
feature-complete v1 beta. The app does not embed or collect a GitHub token.
Fresh alpha profiles select that prerelease channel so later alpha safety fixes
remain discoverable; an existing saved stable/prerelease choice is preserved.
Signed offline update bundles remain supported. The application folder may also contain user-owned Knowledge, models,
caches, logs, backups, and other mutable state that application updates preserve.
Do not treat deletion of the whole folder as a safe uninstall until wanted state
has been copied or exported and verified.

To assemble the runtime for a release, run:

```powershell
powershell -ExecutionPolicy Bypass -File tools/Build-PortableRuntime.ps1 -SystemVCRuntime
```

The builder reads `tools/runtime-pins.json`, downloads the pinned 64-bit Python
3.13.15 embeddable package and pip 26.2.1 wheel, verifies both SHA-256 checksums,
enables local packages, installs the exact hash-locked
`requirements-runtime.lock`, and validates PySide6 and
Pillow. The application uses the official PySide6 Essentials distribution because
it needs Core, GUI, and Widgets rather than the unused Addons bundle. The builder
also verifies the pinned ExifTool 13.59 archive against its published checksum and
records the application version, resolved package inventory, official sources,
source hashes, size, and critical-file hashes in the generated runtime manifest.
Generated runtimes are excluded from Git.

To stage and validate the clean portable application, then create its ZIP and
SHA-256 companion file, run:

```powershell
powershell -ExecutionPolicy Bypass -File tools/Build-PortablePackage.ps1
```

Generated extracted packages, ZIPs, and SHA-256 companions belong in `dist/`,
the builder's default output directory. That directory is intentionally ignored
by Git and is reserved for local distributable artifacts rather than source.

The package gate invokes its bundled interpreter with a system-only `PATH`, checks
ExifTool, and rejects models, user data, caches, development environments, and
other machine-owned state. Optional AI packages are installed only through the
unified Setup capability workflow, and multi-gigabyte model downloads begin only
after the user confirms the requested model.

Before publishing a release, run `tools/Check-CoreDependencyUpdates.ps1`. It
validates the built manifest and compares it with official Python, PyPI, and ExifTool
release sources and can fail release automation with `-FailWhenOutdated`.
Application versions follow [the repository versioning policy](docs/VERSIONING.md);
`version.py`, the changelog, and release/runtime manifests must agree.

### Application updates and older profiles

Portable installations expose stable and prerelease application updates in Setup.
CollectiGen verifies the release signature, signed SHA-256, and every packaged
file before it queues an update; the Windows launcher applies it after restart,
before the bundled runtime starts. Application files stay separate from user
data, caches, models, image libraries, journals, and Knowledge Packs. If the new
application cannot complete its sequential data migrations or construct the Qt
window, the next launch restores the prior verified application and its exact
pre-update data snapshot. A signed offline update ZIP uses the same path and does
not require GitHub access. Interrupted online downloads resume without changing
the installed copy. **Help → What's New in CollectiGen** keeps a dated, bounded
recent-release history available offline; **About CollectiGen** shows the
installed application, Knowledge, and data-schema versions.

Profiles from supported v0.4/v0.5-era installations upgrade automatically in
order with a transaction backup, JSON read-back, interruption recovery, and
downgrade refusal. The old standalone migration scripts have been removed and
must not be recovered from an older checkout or run against current data. See
[the application update and migration contract](docs/UPDATE_AND_MIGRATION.md).

## Run from source

1. Install Python 3.11 or newer (required by default video playback), or build the private runtime above.
2. Create the local development environment (including test tools):

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools/Setup-Development.ps1
   ```

   If Python is installed but not on `PATH`, pass its executable explicitly
   with `-PythonPath C:\path\to\python.exe`.

   This creates an ignored `.venv`; it is never bundled or committed. Packaged
   users instead run the private Python runtime described above.

3. Start CollectiGen with `Start_CollectiGen.bat`, or run:

   ```powershell
   .\.venv\Scripts\python.exe qt_main.py
   ```

   The completed Qt application is the only supported interface.

## Workflow reference

Use the sections below for implemented behavior and its supporting contracts:

- [Knowledge and metadata](#knowledge-and-metadata)
- [Reusable categories and tag relationships](#reusable-categories-and-tag-relationships)
- [Image review and discovery](#image-review-and-discovery)
- [Ingest, datasets, and local AI](#ingest-datasets-and-local-ai)
- [Background work and feedback](#background-work-and-feedback)

### Knowledge and metadata

User knowledge and settings live under `data/user/` and are intentionally not
tracked by Git. Built-in knowledge shipped with the application lives under
`data/defaults/`.

Reviewed shipped defaults synchronize into user-owned knowledge without replacing
local corrections. Release-maintainer candidate discovery, review, exclusions,
backups, and source ingestion are intentionally absent from the application and
public source. The public boundary and verification path are documented in
`docs/PUBLIC_SOURCE.md`.

The shipped baseline also includes a compact attributed community vocabulary,
canonical character/series records, and conservative aggregate character-tag
tendencies. Attribution and license copies are recorded in
`THIRD_PARTY_NOTICES.md` and `licenses/`; raw source exports are not distributed.
Generator-specific metadata is normalized without replacing its exact raw
payload. The neutral view uses typed resources, ordered generation stages and
durable inputs, while adapter results identify supported, translated,
approximated, untranslated, and unsupported settings before reuse.
`docs/GENERATION_ADAPTER_AUDIT.md` records current Forge/A1111, SD.Next,
SwarmUI, ComfyUI, and Civitai boundaries.
Image Knowledge completeness is scored separately from AI confidence,
automation confidence, and optional output health. Its explainable
authoritative-record and review-resolution components cover confirmed facts,
descriptions, internal present/absent integrity, and unresolved source or AI
evidence. Missing, stale, unavailable, or unwritable optional output does not
lower that score. Profile-specific Training Export Health reports whether the
exact TXT projection is current, reproducible, readable, and verified;
container-specific Metadata Backup Health reports whether the managed confirmed
tag backup is unavailable, missing, partial/stale, complete-unverified, or
complete-verified. See `docs/KNOWLEDGE_ARCHITECTURE.md` for the schema,
reader/writer audit, representative baselines, and recovery contract.
Clearing a false character identity can retain unnamed subject details without
creating an unfinished identity requirement. Resolved or deferred findings no
longer keep a hidden review warning. Selecting an image refreshes its source
findings and completeness together; new findings still require a decision.
Selected-profile readiness is another explicit check: it says whether one image
is eligible and produces a non-empty caption under one exact named profile,
not whether a TXT has already been written. Goal/dataset readiness remains
conditional on the training objective, target model, selected images, and their
balance, diversity, resolution/crop, and supported technical-quality cautions.
Typed AI coverage, actual/preferred resolution, and technical quality are
separately named inputs; completing AI or having more pixels does not prove
factual completeness, training usefulness, confidence, or image quality.
Dataset's bounded **Issues** tab keeps those authorities separate and links each
actionable finding to its established workflow: edit or review Image Knowledge,
preview Training TXT export, set up or preview Metadata backup, review exact Tag
conflicts, or open folder/source Problems. **Review All Issues…** starts with the
highest-consequence current finding and reassesses that image after each handoff.
Visual-style facts improve the record when relevant but are optional by
default; an unknown style relationship does not reduce completeness merely to
pressure users into inventing one.

In the private development checkout, saved Tag Encyclopedia and Category
Workspace changes are release candidates. Reviewed promotion covers the complete
reusable System Knowledge structure and prevents public export or private
packaging while a development-only difference remains, so distributed defaults
cannot silently lag behind the maintainer's saved edits.

### Reusable categories and tag relationships

System Knowledge categories supply inherited caption-order groups and numeric
baselines, while reviewed record fields handle exceptions. Later shipped
revisions flow through every field that remains unoverridden; **Knowledge
Actions > Restore Shipped Values…** starts with meaningful settings that have a
concrete shipped value. Search, difference types, exact technical disclosure,
and the verified selected-setting or entire-record recovery transaction remain
available. Current-only preserved fields stay inspectable through a counted
advanced audit but are not ordinary reset-to-blank choices. Private maintainer
checkouts separately offer **Propose Local Changes as Future Defaults…**; public
builds do not. Normal caption writes canonicalize
aliases and order Tags deterministically before appending Plain Language
Descriptions. User additions,
reviewed defaults and disabled-default decisions for every current System
Knowledge record, every canonical relationship kind, and complete
removed-vocabulary recovery batches can be shared through bounded,
exact-preview schema-v8 Knowledge Packs whose changed stores commit or recover
together. Export review computes the lowest safe content-rating boundary from
reviewed portable identities while keeping unknown content Explicit, and lists
every Knowledge rule's exact sources, target, scope, enabled state, and review
requirement. Import independently rechecks that boundary and blocks the whole
pack if the declaration understates its contents; local authority still wins.
Cross-install Tag, Category, Character Source, character, and outfit endpoints
remap only through exact stable or reviewed semantic identity; ambiguous or
conflicting authority holds the complete pack. The layered-default and restore
contract is documented in `docs/KNOWLEDGE_PACKS.md`.

Knowledge presents those stable parent relationships and caption order in one
staged Category Workspace. **Category Structure** provides an expandable,
searchable category-only semantic tree with direct/descendant counts, while the
inspector owns bounded draggable category-accented tag chips, dynamic color
inheritance, a live text-backed Own color swatch, and context-filtered examples
from the shared gallery. A tag search focuses its owning category without losing
the stable tag inspector. Protected system-role branches remain visually
distinct, but editable descendants stay nested beneath the real saved parent;
the Source column labels only locked rows as **Protected**.
**Caption Sequence** orders categories and tags by their neighbors without
confusing output
position with semantic parentage, and loads large tag sets in explicit 100-row
increments with exact shown/total counts. New children
inherit caption order and use a bounded lighter-by-depth parent color by default.
One explicit save uses backup/read-back recovery across changed System Knowledge
files and never rewrites Image Knowledge. Reusable tag concepts also show their
allowed modifier groups in explicit priority order: reviewed forms such as
`{color} bangs` and `{color} {material} shirt` can be recognized without
generating a parallel rule for every combination. An exact derived Tag edits
those families through one named single-value slot apiece, with **Not set**,
the current reviewed stable value, or a separately labelled exact-name
suggestion. Suggestions require explicit accept/reject review, ambiguous or
contradictory parses remain findings, unknown future values are preserved, and
a resolved composition such as `Color: blue + Base: fire → blue fire` stays
visibly separate from the Base Tag's reusable policy. Reviewed slot outcomes
are canonical per-Tag/per-family `modifier_value` relationships; **Not set** is
an explicit reviewed state. Tag Details resolves default-plus-user relationship
layers first and updates the old inline field only as an atomic compatibility
projection, while unresolved exceptional or future values remain preserved.
The four reviewed shipped Color/Pattern slots on `blue shirt`, `striped shirt`,
and `blue striped shirt` now use that canonical default layer; their unchanged
inline literals remain only old-reader projections.
If that relationship authority is unavailable, the values remain visible but
modifier editing is blocked. **Manage Relationships** routes individual
composition review directly to Tag Details so it cannot become a second writer.
**Rules & Automation > Reusable values** also provides a bounded
**Discover Reusable Tag Families…** report. It checks exact canonical names and
declared Other Names against stable Base Tags, Allowed Details, and reviewed
modifier values in the background, then pages every retained matching record
and holds ambiguous or conflicting authority. A ready row may continue to a
second background, cancellable expansion preview. That preview revalidates the
exact discovery state, enumerates the selected dimension's reviewed values,
and pages exact-existing, alias-equivalent, new/missing, excluded, ignored,
tombstoned, invalid, and conflicting results. **Approve Template…** performs a
fresh authority pass and, after confirmation, saves one disabled, versioned
template in the existing Rules & Automation repository with a backup and
read-back verification. Ready preview rows can be explicitly checked
for later creation planning; held rows cannot be selected, and the exact ordered
stable-ID selection is bounded by the template's 1,000-result per-run cap and
stored with the reviewed template. Approval still does not create or move Tags,
enable generation or fact expansion, or change System Knowledge, Image
Knowledge, TXT, Metadata, pixels, or locations. **Build Reusable Tags…** and
**Edit Template…** extend the same workflow with stable Tag chips, typed
reviewed selector slots, exact token order, required/repeated slots,
include/exclude scope, forbidden combinations, and complete bounded multi-slot
subset expansion. The current organization preview can review an exact proposed
Category Base, creates or reuses one deterministic multi-dimension child, and
applies selected missing/existing Tags through the same recoverable
Categories/Tags/relationships transaction. **Create and Add Projection Rule…**
publishes one owner-scoped parameterized maximal-compatible export rule only
after the target scope is materialized. Generation and association suggestions
have separate reviewed per-template flags and caps; generation uses linked
history/recovery/Undo, while suggestions retain exact relationship paths and
absent/rejection guards. Projection and suggestions never flatten or rewrite
confirmed Image Knowledge.
**Related Tags** does not expose detached modifier values as independent image
facts merely because they explain a compound Tag. It may expose an existing
base or intermediate Tag only through a reviewed materialized template path in
the same owner scope. Reusable
**Allowed Details** use the same authority boundary but remain distinct from
composition: reviewed
user/default `allowed_dimension` relationships resolve before disclosed inline
compatibility or exact foundation fallback, and composed Tags inherit their
Base Tag's effective policy. Tag Details and the on-demand reverse compatible-
Base workspace save that relationship layer plus the old-reader projection as
one recoverable transaction. **Manage Relationships > Reusable Details** shows
current effective policy and filters unreviewed, all-value, narrow, no-details,
and compatibility states without guessing whether a broad policy is
semantically wrong. Its batch preview writes only the deliberately selected
shared policy; one selected owner still opens directly on Tag Details'
Relationships tab for individual editing. Tag Details offers
**Reset Direct Policy…** for a direct personal or compatibility policy. Its
confirmation names both the current policy and the exact reviewed-default,
foundation, inherited, or unset result before the existing recoverable
transaction clears the direct relationship and old-reader projection. Allowed
value scope can begin with all or no collection
members, apply dynamic decisions to
searched descendant Category branches, and then apply exact Tag overrides.
Exact Tags win over Categories and the deepest selected Category wins among
nested branches, so one reusable collection supports broad and narrow policy
without turning each child Category into another collection. A stable Tag is recognized as
a reusable modifier value only through its reviewed category-family role;
matching a shipped legacy modifier name or alias is migration evidence, not
runtime Tag authority. **Manage Relationships → Review Migration** inventories
that evidence by stable Tag ID, Category, family, ambiguity, and source
fingerprint in a bounded report. **Find New Knowledge…** includes its current
review-required count and opens that existing report directly through **Review
Modifier Roles…**; it does not duplicate the candidates into Review Center. A
selected candidate can then retain a
reviewed modifier role, change its reusable-family Category reference, or stay
explicitly ordinary through one stale-guarded, recoverable `modifier_role`
relationship. The decision changes no Tag membership, Category record, Image
Knowledge, caption, Metadata, or image file; Tag Details resolves it before
Category inheritance, while damaged relationship authority fails lexical
candidates closed as ordinary. Deliberate
ordering edits are recorded as reviewed automatically; simply viewing a record
does not claim review.
Shipped default cleanup is reproducible and conservative: exact reviewed patterns
may add categories, concepts, and generic relations, while lexical-family guesses
remain review suggestions.

**Find New Knowledge…** keeps Broader Tag repair report-first. **Review Broader
Tags…** lists exact enabled-pattern findings with source and target Category
paths, confidence, before/after authority, and downstream effects. One selected
ready or held row may be queued for Review Center approval. A held Category move
or out-of-path target requires a second exact impact confirmation. Category and
canonical Broader Tag changes then share one stale-safe, backed-up transaction;
an out-of-path approval keeps the source Category unchanged. Pattern evidence
never creates a relationship, changes a Category, or confirms Image Knowledge
by itself.

**Find New Knowledge…** also reports exact Category Base candidates without
creating authority. **Review Category Bases…** lists every exact candidate and
labels behavior-preserving leaf candidates as ready while keeping new-target
and descendant-scope candidates visibly held for broader explicit review.
Every row opens the exact Category editor with the before/after evidence and
member impact visible. The handoff never preselects the proposed Base Tag;
held candidates default to **Direct members only** and expose **Direct and
descendant members** when applicable. **Apply Proposed Base Tag…** revalidates
the exact identity, membership, current authority, selected scope, and complete
branch result comparison, shows one final impact confirmation, and only then
saves through Category Workspace recovery and Undo/Redo. Changed candidates
fail closed without a write.
Category Details now records whether a reviewed Base applies to **Direct
members only** or to **Direct and descendant members**. New choices default to
direct members. The shipped relationships explicitly preserve their prior
effective behavior, and an older unscoped personal relationship remains
behavior-compatible while the editor labels its scope for review.

The **Tag Encyclopedia** uses **Categories and Tags** as its primary workspace
and Category Structure as its single management canvas. Because there is only
one encyclopedia workspace, the canvas appears directly without a redundant
one-item outer tab strip. On first open, its bounded relationship and editable-
session preparation runs through the shared background coordinator behind the
named loading page; Qt construction begins only after that core state is ready,
so navigation continues to paint instead of hiding several seconds of System
Knowledge work on the interface thread. Search matches
categories, complete paths, aliases,
and SDXL Tags, revealing a matching tag in its owning category instead of opening
a separate tag list. Direct-membership chips support Ctrl/Shift selection and
right-click or keyboard actions. **Edit Tag…** opens the established tag settings
editor in a focused popup; **Change Category…** previews the exact stable-ID
selection and saves one recoverable batch automatically. Individual tag and
category changes use the same visible saving/saved/error boundary, and Undo or
Redo persists the corresponding inverse or forward operation rather than
creating hidden staged work. **Arrange Caption Order…** opens the shared ordering
editor temporarily, saves the completed arrangement automatically, then returns
to the same category canvas when closed. **Merge Duplicate Tags…** requires an
explicit selection of two or more records and one canonical survivor, previews
affected aliases and relationships, and asks for every incompatible reviewed
field instead of guessing identity. It saves one recoverable System Knowledge
transaction across Tags, effective typed relationship endpoints, Categories,
and Character Knowledge. Shipped relationships gain a user override, valid
multi-member families deduplicate the merged endpoint, reciprocal constraint
projections remain synchronized, and self-collapsed or exactly duplicated
records become explicit disabled merge tombstones disclosed in the preview.
Only exact semantic duplicates retire automatically; overlap with different
reviewed details or conditions blocks for relationship review. The transaction
keeps donor stable IDs as redirects to the survivor and does not rewrite Image
Knowledge, TXT, Metadata, or raw evidence. Removing an unused tag previews its
affected canonical relationship IDs and disabled historical records, preserves
valid multi-member remainders, rebuilds reciprocal constraint projections, and
saves those records with Tags and Categories in the same recoverable System
Knowledge transaction. Reviewed Character Knowledge links block until handled
in Character Knowledge instead of becoming dangling references. If confirmed
images still use it, the explicit **Remove from All Images…** branch previews every affected
image and removes the reusable record only after the complete stale-checked,
journaled Image Knowledge batch succeeds; raw evidence, TXT, Metadata, source
images, locations, and Automation rules remain unchanged. Each local removal
also archives the complete original batch, full Tag payloads, related Tag,
Category, and canonical user-relationship state. **Review Removed Vocabulary…**
searches names, aliases, stable IDs, Categories, and reasons and restores the
same batch from the current verified shipped default or archived local record
only when identity, dependency, and related-state checks still pass. Exact Tag
entry, Category membership, pending Image Knowledge repair, and Automation
reconciliation use that same reviewed recovery handoff. Schema-v6 Knowledge
Packs can transfer the complete recovery batch while preserving unrelated local
fields and using the destination's current verified shipped Tag revision;
legacy ID-only decisions remain active behind a counted **Legacy History**
disclosure rather than appearing as ordinary restore candidates. A legacy-only
installation says that nothing can currently be restored, explains why removal
differs from ignoring future evidence, and offers a direct recovery Knowledge
Pack import without weakening the duplicate-prevention marker. Renaming a tag
similarly offers **Update All Images…** when matching confirmed facts exist,
using the shared canonical-spelling correction without silently starting work
or changing stable identity, scope, order, or provenance. If that optional
cleanup is deferred, Dashboard keeps a cached **Alias cleanup available** item
with **Review Downstream Updates...**. The notice stores only reusable identity
scope and aggregate counts, never image paths or evidence; opening Dashboard or
the handoff does not scan. An explicit matching-image audit updates or clears
the notice. Character Source, Character Identity,
and Character Outfit are protected category-derived tag roles. Their typed
relationships edit inside the conditional **Character Knowledge** tab in Tag
Details, and exact matching images appear below **Basics**. The former separate
Characters/series/outfits browser is no longer exposed as a second editor.
After a duplicate merge completes, **Review Matching Images…** opens the shared
**Update image Tags from Tag Encyclopedia** window with the survivor, donor
identities, and source names already scoped. Dataset has no permanent correction
tab or matching-image menu action. Dashboard offers the saved update only when
maintenance is pending; choosing that link starts its read-only check. A separate
**Review Last Tag Update…** recovery link remains when a prior correction is
available. Opening a contextual merge handoff starts no work; its background preview
rechecks authoritative Image Knowledge before offering exact canonical spelling
or stable-identity corrections. Checked corrections are stale-guarded,
journaled, recoverable, and read-back verified, and they never change raw
observations, TXT, Metadata, source images, or file locations. Rows explain this
as linking an existing confirmed Tag to its preferred System Knowledge Tag,
state whether the visible spelling changes, and keep stable IDs in secondary
detail. The totals distinguish checked candidates, exact corrections,
overlapping review notes, and separately held images; applying repeats that no
facts are added and points to **Restore Last Correction**.
**Needs organization**, **Sensitivity review**, and **Missing relationships**
are review views in this same canvas. Deterministic System Knowledge scans and
previewed safe fixes open **Tag Encyclopedia > Knowledge Actions > Review Safe
Fixes…**; opening that destination never starts a job. Checked fixes reject a
report if System Knowledge, discovery intake, or shipped review authority has
changed, then use one read-back-verified recovery transaction for the affected
stores without changing image-facing data. CollectiGen drains a running scan or
write safely before closing.
An accepted SDXL Tag meaning decision uses that same transaction to recompute
and deterministically rerank only related pending meaning questions from the
saved queue. It does not rescan the image library or approve another question.
Reviewed subject-count conflicts are already available from the canonical
default relationship layer, so this maintenance batch records subject semantics
but does not create directional conflict links. Their existing diagnostic rule
IDs now act as compatibility identities over that typed authority: image review,
batch review, AI confirmation, and Automation read the effective canonical
members, preserve accepted per-image exceptions, refresh after relationship
edits, and do not restore a stale flat rule when typed knowledge is unavailable.
Related-Tag suggestions and Image Knowledge tag batches use that same effective
constraint boundary for canonical owner scope and stable explanations. Legacy
one-sided pairs remain symmetric only as a disclosed compatibility view until
migrated; image-facing decisions no longer read the inline field directly.
All 14 shipped diagnostic conflict rules now keep their stable rule identities
over canonical relationships, including same-character animal-ear species and
image-scoped content ratings. `multiple characters` is shipped as reviewed
subject-count vocabulary so its `solo` constraint has stable endpoints.

Every shared SDXL Tag chip can also resolve four presentation-only channels:
the existing left category accent, a complete inner border, background, and
text. Tag Details provides one **Colors** tab for a stable tag override, its
owning category preference, and ordered exact-sensitivity rules; **Edit Category
Details…** opens that same category control. Each channel can inherit, and the
live ordinary/selected/focused/workflow/confidence preview keeps application
state in a separate outer indicator. Exact colors, effective-source text,
contrast warnings, safe automatic text, high-contrast substitution, Undo/Redo,
and affected counts keep the result readable and explainable. These choices
live in a separate recoverable user presentation profile and never change
System Knowledge, Image Knowledge, captions, Metadata, images, or raw evidence.

### Image review and discovery

CollectiGen records the typed segments and identity of every TXT projection it writes, so its own current output is not guessed back into types. Changed or external adjacent TXT is treated as a tag-oriented source: its exact text is retained, every non-prose fragment remains a typed but unconfirmed SDXL Tag even when the name is new, and clear Plain Language plus prompt/provenance ambiguity stays separate. Embedded tag and description fields, AI result kinds, aliases, ignores, ordering, character recognition, editing, reconciliation, and export use the same boundary. Quoted sentences, obvious prose fragments, broken quotation pieces, and generator Prompt, Parameters, Workflow, or settings fields remain raw or ambiguous provenance rather than becoming false tags. Exact raw Metadata is retained. Ingest Quick Review and the universal editor apply the same current-source test to cached TXT/Metadata findings: a successful read removes values no longer present and keeps only the still-current labels from mixed provenance, while an unreadable source preserves its cache for later review. Current refresh corrects earlier unconfirmed candidates without reclassifying confirmed Image Knowledge or suppressing separately valid broad and specific facts. Suspicious historical confirmed values are reported for explicit review without automatic migration or reclassification.

Review Center maintains applicable image questions automatically from saved
Image Knowledge and reviewed dependencies, preserves completed decisions, and
shows the current saved-queue state. **Recheck Questions…** explicitly repeats
the same restart-safe path without rereading TXT or Metadata. The retired
merge-rule cleanup scan no longer creates Image Knowledge questions. Automatic
training-rule effects now use Dataset's non-writing **Review Caption Rules**
workflow, while already-saved legacy questions stay reviewable. Related
examples remain beside exact tag decisions,
and compatible selected tag questions switch the decision pane into one
explicit shared editor with the count, exact names, bounded category/alias
search, and sole apply action together. Their related examples use the standard
responsive gallery, fairly cover every selected tag, label shared image
coverage, and provide bounded **Show More** results. Applying writes one exact
outcome per selected tag through backup/read-back recovery without creating a
generalized rule or changing image data. Large review and automation queues provide bounded
preview, paging, and filters. **Review Safe Suggestions…** uses only saved
high-confidence evidence, waits for the shared long-work slot, rejects stale
authority, and names the exact System Knowledge, Review-outcome, optional image
cleanup, unchanged-data, and recovery effects before a background apply. A
dismissed question leaves the active queue until it is manually returned; it is
not a reminder or an automatic **Decide Later** state. Tag Details keeps
reusable semantic relationships beside their exact SDXL Tag, while diagnostic
conflicts use Rules & Automation and deterministic System Knowledge maintenance
uses **Tag Encyclopedia > Knowledge Actions > Review Safe Fixes…**. Opening the
maintenance destination builds nothing until its explicit scan action; checked
fixes retain the existing backup and image-facing-data boundary. Recoverable
automation, SDXL Tag edits, and file moves share an
append-only operation journal. Automatic merge and ignore rules run without
per-image prompts; a global ignore removes the SDXL Tag from confirmed managed
data and suppresses future findings. Conflict rules are separate diagnostics that
preserve values and create explicit review decisions.
Guided Tag Review adds one topic-scoped rapid queue for missing Character
Identity, Species, Subject Count / Type, Clothing / Outfit, Action / Pose, Scene /
Location, or optional Visual Style knowledge. It keeps a broad confirmed absence
separate from one rejected proposal, requires an explicit image-level outfit
wearer without treating reusable character associations as restrictions, shows
Character Source for known identities, and reuses the shared gallery, universal
editor, operation journal, stale guards, and content-safety policy.
Layered reusable-value lists appear as one effective row per name; overlapping
shipped and private values are merged without rewriting the private store.

When a managed library introduces previously unseen SDXL Tag names, startup
intake offers directly editable **Remember Tag**, **Use Existing Tag**, **Always Ignore Tag**, and
**Decide Later** outcomes for each row. The best category guess is preselected and
can be changed through a bounded searchable category list; clicking Category
selects **Remember Tag**, while clicking **Use Existing Tag** selects the alias
decision and opens its exact searchable canonical target. The bulk decision bar
defaults to the selected Tags and shows their exact count; **All Visible Tags**
is an explicit, filter-aware alternative. If the needed Category is missing,
**New Category…** saves it through the verified Category Workspace without
closing the intake review, then assigns its stable ID to the selected rows;
**Save Decisions** remains the separate Tag-decision boundary. Saved additions,
aliases, and ignores are reload-verified;
remembered names keep one meaning question in Review Center, aliases immediately
share the canonical tag's recognition/rule/search/order behavior, while ignores use the
same reversible Rules & Automation authority and take effect on the next managed
scan. Character-shaped names use the same reviewed tag-rooted resolver as the
rest of the application: an exact typed alias or a short name unique inside one
exact Character Source can show a compatible canonical identity as
**Suggested: ...**, without changing the initial **Decide Later** outcome.
Composite names keep their exact spelling and remain Uncategorized relationship
review rather than being preclassified as outfits or silently treated as
another name for the base character. Ambiguous, conflicting, unlinked, or
punctuation-only cases receive no automatic target.

If a retired Tag remains on an image, **Image Knowledge** shows a notice and
**Review Retired Tags…**. Read the recorded reason and choose suitable
replacements, or **Remove from Image** if the old Tag is incorrect. These edits
support **Undo Tag Change** and take effect with **Save Changes**. Missing
replacement Tags use a separate creation confirmation. **Restore Globally…**
reverses the retirement for all images; it is separate from correcting this image.

Character Source, Character Identity, and Character Outfit category roles are
the automatic name types used throughout Tag Details, the character bridge, and
image grouping; compatible descendants inherit the nearest role. Their protected
stable anchors cannot be deleted, disabled, merged away, or reparented. The
protected **Alternate** child is deliberately ordinary descriptive vocabulary,
not another name role. A known or original character and an outfit are both
reusable collections of component Tags and descriptions behind an optional
reviewed representative Tag. The representative resolves from layered canonical
`entity_tag` authority; `knowledge_tag` is only its synchronized old-reader
projection, so disabled or conflicting canonical history cannot revive a stale
link. Creating a representative Tag in the appropriate
role category exposes the matching collection create/link editor, including a
character's potential outfits; these reusable relationships never assign facts
to an image by themselves. Character Source, Associated Character, and Version
Of also resolve from layered canonical relationship authority while their typed
fields remain synchronized old-reader projections. The focused editor writes a
changed relationship and its projection atomically, including a distinct
Version Of Character Identity Tag; unrelated edits preserve disabled,
conflicting, or otherwise unresolved canonical decisions. Reviewed Other
Appearance and Species / Trait relationships can offer owner-scoped suggestions
for explicit image review, but observed tendencies never become confirmed
traits or image facts.

### Ingest, datasets, and local AI

Ingest uses a gallery-first, state-grouped workflow for mixed incoming folders.
Opening Ingest classifies the visible page from reusable catalog and managed-pass
state; it does not reopen every Image Knowledge record, create Image Knowledge,
or silently start AI. **Recheck Ingest Folder** and a global readiness filter
explicitly run the bounded full read-only check with named progress. **Prepare
All Images** (or an explicit selection) owns source
import, authoritative `.tags.json` creation, enabled AI, and safe automatic
changes. That managed pass supplies grouped status from its already-loaded
records and current-rule results; later preparation or AI work refreshes only
the exact affected images, and gallery sorting uses validated in-memory state
instead of probing every companion file on the UI thread.
When enabled, it imports TXT and embedded Metadata as reviewable findings; once
JSON exists, normal scans trust those cached observations. Rules & Automation
owns the reusable automatic-intake policy; Dataset's **Import External
Evidence...** action freezes selected images, the current filter, a folder, one
named library, or all included libraries and previews separate TXT/Metadata
missing-or-changed or deliberate reread-all work. An unchanged remembered-library
restart therefore launches no ExifTool reads. An ordinary image-byte change
also keeps the prior exact raw Metadata evidence without paying for extraction;
use the deliberate refresh when another tool may have changed embedded fields.
Confirmed SDXL Tags and Plain Language
Descriptions are never replaced by imported Metadata. Five compatible WD v3
models can be enabled to generate AI Tags, while the explicitly selected JoyCaption
or Florence-2 adapter generates AI Descriptions. Florence-2 uses a
fixed detailed-caption task through native Transformers code; JoyCaption keeps
its custom instructions and BF16/NF4 controls. Every shipped JoyCaption preset
names a known character and franchise only when distinctive visual evidence
makes the match highly confident; otherwise it describes visible traits without
guessing identity from art style. Exact former defaults upgrade to this guidance,
while user-customized instructions remain unchanged. Rules & Automation separates
reusable automatic analysis after library checks from automatic confirmation;
Ingest and Dataset own explicitly scoped preparation. Every model's complete
structured SDXL Tag result remains durable evidence while the unresolved novel
union remains reviewable. When automatic application is
enabled, only existing System Knowledge tags meeting the selected preparation
confidence and conflict checks become confirmed in JSON. **Prepare Images** on
Ingest and Dataset exposes the minimum independent Tag votes and whether
matching TXT/Metadata may contribute one combined vote. A one-model choice
is explicitly warned. Each distinct
current tagger model counts once, and TXT/Metadata can add at most one vote only
when a current model also found the Tag. Safe Tag confirmation and exact
preferred-captioner Description fill/upgrade are separately enabled. Unknown,
ambiguous, and conflicting results remain review
findings; ignored or rejected findings stay suppressed; stale, unavailable, or
failed work confirms nothing. Exact raw model and generator payloads remain
separate.
Choose **Preview Impact…** in Ingest or Dataset's Prepare dialog to inspect the
exact scope, selected steps and current Description outcomes. Filter eligible,
review, already-current and unavailable images without changing that scope.
This optional background check saves nothing and runs no AI; generated results
remain unknown until the run. Close it to change options or start preparation.
Full Prepare saves defaults on Start before checking whether the run can
proceed; focused actions are temporary, and Cancel saves nothing.

The shared options are grouped as **Sources**, **AI Generation**, and
**Automatic Changes**. Hovering an option explains its detailed consequence;
only the compact one-model safety warning remains persistently visible. The
dialog labels AI timing as a full-scope upper bound, counts selected Tag and
Description passes, and reports observed prior coverage separately. With
**Force all scans** off, exact current image/model/revision/prompt/settings
results inside the selected age are skipped; coverage alone is not presented as
an exact remaining-work prediction. The
same saved preparation defaults are available in **Rules & Automation > Behavior & Policies**,
where **During Prepare** and **After Library Checks** stay visibly distinct and
model or threshold detail remains available on hover. Saving those defaults refreshes
already-open Ingest and Dataset controls. The same preparation run can
provisionally fill empty confirmed prose or replace an unchanged description
exactly attributable to one prior accepted captioner result; its Tag-confidence
controls never weaken that Description rule. Edited, mixed, rejected, stale,
and unattributable prose remains held for review. The batch changes JSON Image
Knowledge only, resumes a matching paused or interrupted transaction, and
offers **Undo Preparation** for the whole batch while no later Image Knowledge
edit has diverged from its journal.
Every Dataset, Ingest, editor, and gallery **Run AI...** entry now opens the same
screen-bounded AI-only dialog. It distinguishes one active image from an
explicit selection, offers AI Tags and AI Descriptions with the same freshness,
force-rerun, safe-consensus, estimate, progress, cancellation, and review
behavior, and records durable completed, partial, already-current, conflicted,
and failed explanations for each image. Large result sets load incrementally;
cancelling preserves completed passes and a later matching run reuses them.
Training merge/ignore rules do not prune AI findings or confirmed Image
Knowledge, and automatic confirmation never rewrites TXT or Metadata.
Per-image ignores prevent rejected suggestions
from returning with newer models or appearing as positive Tag Encyclopedia
examples; their exact raw observations remain inspectable. Optional automatic AI stores an exact
image/model/revision/kind/prompt/settings completion marker and skips matching
current work. Gallery context menus can run AI for one image or all selected
images through that shared **Run AI...** flow. Quick Import and the universal
editor share exact current-source, per-image decision, and incoming-evidence
rejection eligibility while retaining the rejected source observation.
Training projection minimization never prunes separately valid Image Knowledge
facts from either review surface.
**Move to Library** first chooses a named destination, then previews current
Image Knowledge readiness, that library's storage/privacy role, every routed
image-family path, missing routing criteria, collisions, required copy space,
the saved **Keep current filename** or **Rename using image hash** choice, and
any deliberate fallback before a file moves. By default, a missing organization
value contributes no folder and the route continues with the next configured
level or nearest resolved parent. An optional named fallback can instead be
enabled explicitly. Multiple confirmed values within one level form one
normalized, alphabetically ordered folder so tag order cannot change the route.
Hash naming previews the full
SHA-256 target for every family member, stops on duplicate or sidecar conflicts,
and records the original and resulting image names in operation provenance.
Crossing a Local Only
boundary requires a separate exact confirmation. It can keep pending images in
Ingest or hand them to the universal editor. TXT/Metadata synchronization stays
in the separate preparation and sync workflows rather than being folded into a
move. Same-volume
moves use no-replace rename; other transfers copy and hash/read-back verify the
complete family before removing the source, with durable recovery and verified
undo. No separate external-write backup decision is required for relocation;
the exact move preview is the single final confirmation. Ingest and Dataset expose inward **Import External Evidence...** through
one exact preview with selected, current-filter, folder, and whole-context
scopes, independent TXT/Metadata choices, missing/changed reuse, and deliberate
reread-all. Cancelled or interrupted exact jobs expose verified current
checkpoints and remaining source reads when the same preview is rebuilt;
changed selected sources, images, Image Knowledge, or automation rules invalidate
reuse. One shared completion report separates current reuse, rereads, unchanged
no-ops, recovered checkpoints, known and unknown Tags, ambiguous/conflicted
values, Descriptions, skipped work, and failures. It preserves attributed
reviewable observations and stays distinct
from Dataset's outward **Sync confirmed data…**. Dataset's selected-image
**Move to Library...** action reuses the
same named destination, exact family/route, privacy, collision, transfer, and
recovery preview without recombining projection writes into the move. Dataset's
active-image and selected-image **Reorganize…** actions reuse that preview
inside one current named library, reapplying both folder rules and the saved
Keep/Hash filename preference. Same-folder hash renames include the complete
recognized family and remain journaled and undoable. Long scans and batches report progress in the
background while unrelated manual review remains available. Each window has a
distinct bottom status area for progress, queued work and passive notifications,
with its buttons grouped on the right. Main scans and background jobs stay in
the main footer, including its expandable **Tasks** list; preparation in an open
Image Data editor uses that editor's footer. **Overall work** counts finished
tasks in the current busy period; each task counts once, regardless of its size
or duration, and finished includes completed, cancelled or failed work. New
tasks update the total, and a new busy period starts a fresh count. Up to two
concurrent active tasks have aligned progress bars; **Tasks** lists all running
and waiting work, with waiting reasons instead of misleading zero-progress bars.
**Show Details** reveals full notifications and supporting status messages.
Footer buttons use matching heights and visible filled surfaces. The shared
activity strip keeps the active task and honest progress visible across page
changes: known totals show a percentage and item count, while unknown startup
or download phases remain visibly empty and labelled instead of appearing
complete. Every operation shows one monotonic total-elapsed value; throttled
progress events do not reset it or imply that a worker was idle between events.
A current-phase ETA appears only after a bounded scope has enough stable rate
samples and is explicitly labelled as an estimate; otherwise the strip shows
**Estimating…** or that an ETA is unavailable. Cancelling or closing names the
current safe stop boundary while an indivisible call finishes. When bounded
work overlaps,
the strip shows the live task count and the most recently progressing owner;
completing, failing, or cancelling it
immediately restores the remaining owner's latest progress, and **Cancel
Safely** always targets the owner currently displayed.
Dataset opening and rating-protection changes stay in memory on the window thread;
complete-index reads, sidecar/content classification, Image Knowledge status,
and editor preview loading run in the background. Until a content rating is
known, protected previews fail safely by blurring the image and say that the
check is still running. **Apply Blur** keeps selected ratings in gallery paging
while obscuring their previews until an intentional reveal. Full-size, editor,
Automation, and other secondary previews independently start protected and
offer a local **Reveal Temporarily** action that resets on image change,
reopen, or feedback capture. A revealed gallery card offers **Hide Image
Again** in the same right-click menu position to restore blur immediately.
Confirmed `general`, `sensitive`,
`questionable`, or `explicit` rating tags are honored directly. Dataset, Ingest,
Problems, and Knowledge contextual examples then refresh from shared background
caches without blocking page navigation, and double-click/Enter opens the
universal editor after its record and preview are ready. Knowledge assesses only
the visible bounded examples and uses the same compact colored Image Knowledge
border without repeating routine sensitivity/status captions. Gallery context
changes hide and disable the retired loading or card generation immediately, so
stale examples cannot overlap the current result while deferred cleanup runs.
Returning from an accepted Dataset edit reassesses the visible image when
Knowledge is reopened, keeping its colored Image Knowledge border beneath the
blue active outline.
Staging a category color, description, name, or parent change preserves that
unchanged evidence result; inspector-only changes also keep the existing
relationship trees and direct-member chip widgets instead of rebuilding them.
Manual confirmed-tag paths first create, restore, or resolve one reusable System
Knowledge identity. The same reviewed restoration is used by the universal
editor, selected-image tagging, Dataset Focused review, Ingest quick-save,
Category membership, and Tag Details creation, then returns to the original
action without creating a duplicate stable identity. That verified identity
transaction saves independently before any image edit or batch preview. When
confirmed Character Identity, Character Source, or Character Outfit Tags are
present, the sibling **Characters** view groups their stable reusable links for
zero, one, or many identities. Reviewed missing Character Tags remain explicit
staged additions; several identities without exact owner context say
**Ownership not specified** instead of creating an assignment by guess.
By default, the editor can also stage an already-confirmed character's source
Tag through a unique reviewed source relationship whose rules allow automation.
The Characters tab identifies automatic additions and offers an image-specific
off switch. Removing or undoing a source addition keeps it excluded after Save.
Other suggested Tags show their exact names and roles before being added.
Descriptions have a separate automatic identity option: one confirmed known
character supplies a missing identity sentence, including its confirmed source,
while retaining the original wording. If the character is already named, only a
missing confirmed source is inserted after that name. Existing source wording
is preserved. Editing or undoing that sentence
turns the option off for the image; Save preserves the override and raw AI output.
Ambiguity, conflicts, missing relationships and negative decisions remain held.

For a false character recognition, **Clear Character Identity** clears known
character/source Tags, named associations and matching description wording in
one staged edit. It keeps appearance and outfit facts, replaces names with neutral
wording where safe, and reports any whole sentences removed to avoid fragments.
Review the opened Descriptions for other wording or ambiguous names. **Undo
Identity Clear** restores the combined change. Save remembers the image-specific
rejections and turns off automatic source/identity additions; raw evidence stays
available.

Reviewable Metadata remains evidence until its Tag is explicitly added. Verified
Metadata synchronization compares the managed XMP Subject and Description fields
while retaining other embedded keyword fields as external evidence. Bad findings
can be discarded reversibly for one image, and **Clear Confirmed Data…** stages
removal of every confirmed tag, description, and retained character ownership
context until **Save Changes**. Existing legacy character records remain exact
through unrelated saves but are no longer a parallel identity/source/outfit form.
Within the universal editor's tag workspace, confirmed tags remain visible
above secondary **Review Pending** and **Add Tags** tabs. Related Tag
suggestions appear compactly inside Review Pending; hovering a suggestion shows
its exact relationship path, source, and scope, while every addition retains
the same deliberate review, undo, and staged-save boundary.
High-cardinality Category, System Knowledge Tag, Character, Character Source,
Outfit, and style-source choices share a bounded searchable selector. Typing any
part of a full path, display name, or supported alias offers the canonical
choice and retains its stable identity; unsupported text cannot become saved
authority. Automation additionally accepts only validated reusable templates
such as `{color} striped`; templates describe rule combinations and are never
stored on an image. Short fixed choices such as state, rating, mode, and style
remain compact dropdowns.
If Image Knowledge changes after the editor opens, saving keeps every staged
edit and opens a recovery comparison instead of forcing the work to be repeated.
Non-overlapping current changes are retained automatically; each real overlap
offers exact **Keep Current** or **Use My Change** choices. **Keep Editing**
writes nothing, while reload/discard deliberately adopts current authority.
Applying recovery verifies a backup of the newest sidecar and never rewrites a
separately changed Training TXT, Metadata, or image bytes.
Setup is organized under four stable roots: **General**, **Library & Storage**,
**AI Configuration**, and **Maintenance**. Secondary tabs separate startup,
appearance and content protection, scanning and Metadata import, locations,
folder organization, AI overview, SDXL Tags, Plain Language Descriptions,
components and downloads, updates, Knowledge Packs, and support tools. Setup
saves ordinary preferences immediately, including common AI suggestion and
automatic-run checkboxes. AI Configuration separates saved behavior, optional
multi-setting presets, and installed component status. Choosing a review-first,
automatic-analysis, or maximum-safe-automation preset only previews its grouped
exact changes; **Stage Preset Changes** updates the existing controls, and
**Save AI Configuration** is the only write. Installed means files are present,
while enabled or selected means a model will be used. The adjacent Tags,
Descriptions, and Components & Downloads tabs remain the canonical destinations
instead of being duplicated as Overview buttons. Unavailable models are named
and never installed silently. Storage paths
apply when editing finishes
or Browse returns a folder; all persistent folder preferences—including AI
model storage—live together under **Library & Storage > Locations**. Changing
model storage does not move existing model files. Folder-routing dropdowns and
checkboxes apply immediately to future moves, while folder-name fields apply
when editing finishes. These changes never reorganize existing images.
Coordinated AI model selection and tuning retain
a visible unsaved state and **Save AI Configuration** action only while changes are
pending. Leaving names every changed setting with a bounded old → new
comparison and offers **Save and Leave**, **Discard Changes**, or **Return to
Setup**; closing uses **Save and Close**, **Discard Changes**, or **Cancel**.
Long instructions retain an expandable exact comparison. Save proceeds only
after validation and verified settings persistence, while discard restores the
last committed controls without affecting immediate-save preferences. Each AI
output tab keeps its enablement and automatic-run choices visible at 1080p.
Model consensus and advanced generation remain available through labelled
disclosure, while model selection, suggestion thresholds, description style,
benchmarking, and download handoffs stay beside the output they affect.
Folder organization may add explicitly configured category containers before
high-cardinality Character Source, Character, Outfit, and Species values; legacy
saved profiles retain their exact routing until deliberately changed.
Setup keeps component and model downloads inside **AI Configuration >
Components & Downloads**; each tagger
has a concise best-fit description, links to its official model card, and separates
published validation figures from speed benchmarked on the current computer.
Capability rows distinguish **Not set up**, **Partially ready**, and **Ready**,
present one primary next setup action, and expose separate **Manage AI Tags…**
and **Manage AI Descriptions…** actions. The summary groups protected
**Application services** separately from **Optional local AI**. Each bounded
status card aligns its name left and keeps its state plus applicable setup and
management controls together at the right edge. Completed setup history becomes
a compact **Recent setup results** summary with result-tense labels and no
irrelevant queue controls. Each manager lists every supported model
plus one verified shared runtime, states whether each is installed, and offers
the applicable individual Install, Repair, or Uninstall action. Raw
package identities, revisions, and paths stay under technical disclosure;
interdependent Python/CUDA packages are never presented as unsafe independent
removal choices.
The global **Technical Component Details** inventory is a read-only diagnostic
summary rather than a second component-management surface; it omits speculative
disk-use values, and **Check Again** performs a fresh readiness check. Contextual
component actions in Tags and Descriptions open the same capability manager and
focus the relevant model. The capability row's primary setup shortcut continues
to mean the currently selected AI configuration, not every supported component.
Before any AI Tag download review, it opens the same Fastest, Balanced, Highest
Published-F1 Pair, Most Capable, and Custom model/vote choices used by Guided
Setup, with exact installed/download status. Choosing a plan alone writes or
downloads nothing; the following confirmation saves and queues only that plan.
Missing-download and unbenchmarked statuses open the exact model-scoped setup or
benchmark path, and those background tasks remain visible in the global activity
strip. A missing model remains disabled and unchecked until its required local
files are downloaded; completing a download makes it selectable without silently
enabling it. Requesting a benchmark for a missing model asks whether to install
that exact model; declining starts nothing. WD speed benchmarks use up to eight
deliberately selected local images without retaining their names or paths, test
CPU/CUDA batches through 16 with repeated timing, and recommend one measured
setting for the complete enabled tagger pipeline. Results become visibly stale
when their model, thresholds, or local runtime identity changes. This is a speed
measurement, not an accuracy score, and it never changes tag thresholds or model
choices automatically. Before image selection, a confirmation explains that the
complete CPU/CUDA matrix may take several minutes or longer, that selected images
remain local and are not identified in saved results, and that cancellation keeps
earlier saved benchmarks. A separate visible Plain Language benchmark measures
the current selected caption model and saved generation settings with one cold image
and two warm passes over at most four local samples. It reports seconds per image
and generated-token throughput, names the model's verified CUDA device and
native precision, and exposes the beam count, maximum output length, model
memory mode, and warm timing range that materially affect the result. JoyCaption
benchmarks include its hashed custom prompt and BF16/NF4 mode; Florence-2
benchmarks include its fixed detailed-caption task and BF16 mode. CPU or
mixed-device placement is rejected by the benchmark rather than saved as an NVIDIA result;
ordinary analysis retains its recoverable CPU fallback. The benchmark
contributes current results to AI job estimates,
and becomes outdated when the model, prompt, generation settings, configured GPU,
or runtime identity changes. Its preflight warns that generation may take many
minutes or longer; saved results contain no image names, paths, pixels, or
captions. Both benchmarks measure speed only and do not score output accuracy or
change Image Knowledge. Advanced Generation labels beam search directly and
offers an explicit full-BF16 mode plus an optional 4-bit NF4 mode that can
reduce GPU memory use and may improve speed on memory-limited hardware. The
choice is never changed automatically; benchmark identity records the selected
and actual mode, and NF4 requires the reviewed local BitsAndBytes component and
an NVIDIA GPU. A separate temporary caption-quality comparison holds the saved
deterministic prompt and generation controls fixed while it runs up to four
deliberately selected local images once in each memory mode. It verifies actual
GPU placement and mode, presents randomized Caption A/B pairs beside the shared
protected preview, reveals each pair only on request, and saves no selected
path, generated caption, preference, score, or Image Knowledge. A neighboring
**Compare Length Limits…** action isolates the saved longer ceiling from
TagGUI's 100-token reference through one verified NF4 load while keeping every
other deterministic control fixed. It uses the same protected blinded review
and temporary no-write boundary. Controlled live review found the 100-token
variant repeatedly stopping mid-sentence, so 256 remains the default maximum.
**Evaluate Installed AI…** is the separate evidence review for supported models
currently Ready on this computer. It never requires the complete catalog or
installs a missing model. The included models run on the same sample of at most
four local images, require their reviewed runtime and actual CUDA placement, and
record per-result accuracy, material unsupported claims, and content-safety
handling beside practical speed and optional process-memory peaks. Paths,
pixels, prompts, and raw outputs remain only in the review window. Closing or
cancelling writes nothing; after every included result is rated, the user may
copy one aggregate JSON summary with no image identifier or raw output. The
summary identifies exactly which models ran and makes no claim about models that
were absent or unready. This evidence may retain the current installed set, open
a narrower follow-up, or justify evaluating one candidate adapter; catalog
breadth alone does not.
Setup does not require a separate setup window. Component details show readiness,
installed version or model identity,
location, and purpose immediately; exact disk use is calculated for deliberate
removal and export previews instead of delaying Setup. WD and Plain Language
capabilities expose a specific **Manage** action even when nothing is installed
or the capability needs repair. Viewing that inventory remains available during
a library scan. After an individual Uninstall choice, Setup measures exact model
folders or capability-exclusive runtime packages in the background, then shows
estimated reclaimed space, retained shared/core components, and the effect on
future automatic work. A selected model or the grouped shared runtime can be
removed independently; CollectiGen protects its application runtime, preserves
existing Image Knowledge and review evidence, disables unavailable automatic
work, and restores quarantined model files and settings if package removal
fails. Primary galleries
offer an in-place 12–96 image density control and use double-click/Enter for the
universal image-data editor; deliberate image-only viewing remains in the card
menu instead of reserving main-screen space for a preview.

Every component install or download still requires its own complete
confirmation. After confirmation, **Components & Downloads** may place
compatible work in a visible durable Setup queue instead of asking the user to
return and try again. The queue shows running, waiting, completed, failed, and
cancelled operations plus the current serialization reason. A waiting item can
be cancelled without touching the active one, and a failed item can be retried
independently. Before a queued operation starts, CollectiGen checks the exact
reviewed model and component profile, saved hardware/configuration choice,
destination, write access, staging space, and current installed state again.
Interrupted confirmed work resumes after restart through the same transactional
component recovery path; current completed work and duplicate requests are not
repeated.

### Background work and feedback

Application close also owns the shared coordinator lifecycle. Once the final
close is accepted, CollectiGen stops accepting new coordinated CPU, I/O, and
GPU work, cooperatively cancels queued and running ordinary jobs, and waits for
a short bounded drain. A confirmed Setup transaction is different: its durable
queue and transactional recovery state remain intact rather than being recorded
as a deliberate cancellation, allowing the next launch to revalidate and
resume it safely.

Ingest folder discovery and its all-image workflow-state classification use
coordinator-owned I/O jobs as well. Matching observers share one live progress
stream, a superseded classification stops cooperatively before its replacement
starts, and closing the application cancels and drains these passive scans with
the same lifecycle as other coordinated work.

The Qt interface is automation-first without hiding manual correction. Status
colors remain visible inside the blue selection outline; the stronger blue outline
marks the image open in the inspector. Click, Ctrl-click, and Shift-click manage
gallery selections without persistent card checkboxes, and every shared image
gallery retains the universal editor on its context menu. Empty and optional controls stay quiet until they are relevant;
longer guidance is available through Help > Help for Current Page. Problems and
other potentially large scans run in the background with visible progress, while
duplicate or competing long jobs are blocked and matching completed AI work is
skipped unless the user explicitly confirms a rerun.

**Help → Feedback…** and Setup maintenance use one local,
privacy-reviewed report workflow. A bug, difficult/confusing workflow, or
feature/improvement request plus user-written current/desired/example details
receives a stable report ID and content fingerprint beside bounded version,
workflow, compacted event, and job-state context. The writing prompts adapt to
the selected type, and reproduction/example steps are optional. Screenshots, selected-image
identity, allowlisted sanitized settings, and redacted logs start excluded;
checked attachments remain removable or editable in the exact privacy preview.
Long-lived modal editors, setup, review, and management workflows expose the
same **Feedback…** action while the main Help menu is disabled. They preserve
staged work and return focus, include only a sanitized workflow and active-tab
label by default, and target the active dialog for an optional exact-reviewed
screenshot.
The readable report is the primary review view, and saving creates one clearly
named verified shareable ZIP by default containing only the reviewed evidence.
New report folders and individual ZIPs keep the stable `CBR-*` ID first and add
a short filesystem-safe version of the summary for recognition; summaries are
limited to 120 characters. Individual ZIPs are capped at 20 MB so they remain
compatible with the public feedback route.
After saving, the app can copy the readable report and open CollectiGen's
unified GitHub feedback form with the report ID and summary in the issue title.
The user still chooses whether to paste the report, attach the reviewed ZIP,
and submit the public issue; CollectiGen uploads nothing automatically. GitHub
issues and their attachments are public, so private, Local Only, credential,
unredacted diagnostic, and security-vulnerability content must not be
submitted there. Never attach screenshots, images, or videos containing
unblurred Questionable or Explicit content to a public issue. A screenshot is
acceptable only after its exact privacy preview confirms every such image stays
fully blurred; never attach an original image. Use a text-only report when that
cannot be confirmed. Private development checkouts can save explicitly to an
ignored maintainer inbox.
The normal destination is a local ignored `feedback` folder beside the running
application, with a folder override in the final review.
**Export Collected Feedback…** creates one verified multi-report archive,
defaults to reports not previously exported, and records package history
separately without changing report evidence or claiming an upload occurred.
That bulk archive is for deliberate maintainer collection, not the normal
one-report-per-public-issue route.

## Development workflow

Repository tasks follow the shared-workspace and roadmap lifecycle rules in
`AGENTS.md`, including scope ownership, document updates, verification, and
explicit commit approval.

Third-party vocabulary sources and their license copies are documented in
`THIRD_PARTY_NOTICES.md` and `licenses/`.

## Licensing, privacy, and stewardship

Original CollectiGen application code is licensed under
**AGPL-3.0-or-later**. Original documentation and the original copyrightable
selection, organization, and additions in compiled System Knowledge are licensed
under **CC-BY-SA-4.0**. These licenses do not relicense user data, facts, copied
or incorporated third-party material, upstream datasets, models, or runtime
components. The complete scope map is in `LICENSES.md`; third-party terms remain
recorded in `THIRD_PARTY_NOTICES.md`, `licenses/`, and the machine-readable
`tools/public-components.json` contract.

Portable packages generate an exact `THIRD_PARTY_COMPONENTS.json` inventory from
the bundled interpreter. Optional models are not bundled: Setup discloses their
source and terms, downloads an exact reviewed revision only after confirmation,
and records that revision beside the installed files. An installed reviewed
model can be exported as a CollectiGen offline pack whose complete file
inventory is hash-verified before import; online downloads and offline imports
both stage and verify a replacement before changing the active model. The
complete reviewed optional Python profile can be moved independently through a
runtime-compatible component pack that retains exact distributions, profile
fingerprints, license files, and hashes. See `docs/OFFLINE_FIRST_AUDIT.md` for
the release matrix, `docs/PUBLIC_STEWARDSHIP_AUDIT.md` for the remaining public
gates, and `PRIVACY.md` for the complete offline/network boundary.

## Tests

Use the modular test planner for routine work. It can list the named domain
suites, plan a conservative affected-area command from explicit paths (or the
current tracked diff), and run one or more suites with the required repository
interpreter:

```powershell
.\.venv\Scripts\python.exe tools\test_suites.py list
.\.venv\Scripts\python.exe tools\test_suites.py plan qt_app/pages.py core/settings.py
.\.venv\Scripts\python.exe tools\test_suites.py run core-smoke setup-ai settings-startup
```

Use `tools\test_suites.py checkpoint` to run affected checks and retain reusable,
source-bound evidence. See [Test maintenance and knowledge review](docs/TEST_MAINTENANCE.md)
for new-file scope, opt-in Qt fixtures, incremental review of shipped knowledge,
and the distinction between focused evidence and release qualification.

`plan` prints the exact pytest modules, any affected visual scope, and whether
an impact rule requires the complete suite at the next approved checkpoint. It never
runs tests unless given `--run`, considers tracked changes only when paths are
omitted, and refuses focused execution when a changed executable path has no
impact rule. Run `tools\test_suites.py validate` after adding or renaming a test
module; every canonical `test_*.py` module must belong to at least one named
domain suite.

Ordinary local milestones use affected tests and warranted visual/contract
checks. A local commit alone does not require the full suite. A release,
approved runnable release checkpoint, explicit full-suite checkpoint, or an
applicable contract/impact rule retains the complete gate:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Documentation-only changes use applicable link, structure, and semantic checks
plus `git diff --check`. They require application tests only when executable
examples, packaging inputs, or behavior contracts make those tests relevant.

The repository test configuration keeps pytest's isolated numbered temporary
directories under `logs/pytest-temp` and its cache under
`data/user/pytest-cache`, rather than relying on the shared Windows temp folder
or a possibly stale root `.pytest_cache`. Numbered temporary directories and
process-specific application profiles avoid cross-environment permission and
profile collisions; the cache is shared and must not be treated as run evidence.
An explicit `--basetemp` remains available for specialized runs.

On Windows, a checkout deep enough to push pytest's numbered directories past
the legacy MAX_PATH limit uses a short dedicated root under
`%LOCALAPPDATA%\cgpytest` instead. Without it the acquisition suite's signed
`.part` paths reached 265 characters and failed with ENOENT even though the
product code was correct. `PYTEST_DEBUG_TEMPROOT` overrides either choice.

Routine visual regression uses a fast smoke pass across the seven main pages at
the supported 1080p target:

```powershell
.\.venv\Scripts\python.exe qt_visual_test.py
```

The broader dialog, secondary-tab, and UI-state matrix should be run for
navigation/layout changes and the final release gate:

```powershell
.\.venv\Scripts\python.exe qt_visual_test.py --full
```

Use `qt_visual_test.py --full --extended` only when a layout change or release
gate also needs explicit 1440p/scaled-4K and native-4K verification.

Profile large-library paths with disposable synthetic data (no working library
or user knowledge is read or changed):

```powershell
.\.venv\Scripts\python.exe tools\Profile-LargeLibrary.py
```

The final `QA-02` scale gate uses its exact named preset, which runs 10,000
images and review tasks plus 20,000 tags under ignored repository-local
temporary storage:

```powershell
.\.venv\Scripts\python.exe tools\Profile-LargeLibrary.py --qa-gate --json
```

The QA preset also writes a uniquely named provenance-bound JSON report under
`logs/scale_profiles`; the console prints its exact path.

The focused `AUT-06` evidence-import gate uses the same 10,000-image default
with an interrupted/resumed changed-only Metadata job, unchanged warm reuse,
and a deliberate reread-all no-op. It also writes a unique provenance-bound
report under `logs/scale_profiles`:

```powershell
.\.venv\Scripts\python.exe tools\Profile-LargeLibrary.py --external-evidence-only --json
```
