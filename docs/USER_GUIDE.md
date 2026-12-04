# CollectiGen v0.100.0-alpha.1 user guide

This guide describes CollectiGen v0.100.0-alpha.1, an unpublished private
checkpoint for the first CollectiGen Community alpha, and its portable Windows
distribution. It is pre-v1 evaluation software rather than a feature-complete
beta or stable release. Only a separately approved official release is a public
download; do not treat a local validation package or unofficial mirror as one.

CollectiGen is an offline-first Windows desktop workspace for bringing in image
files, preserving how they were made, reviewing tags and descriptions, organizing
libraries, and preparing reproducible training data. Optional AI analysis runs
locally after its components and models have been deliberately installed.

![CollectiGen Ingest page with synthetic image cards grouped by review state and controls for evidence, local AI, and safe automatic changes.](media/v0.96.0-alpha.1/ingest-workflow.png)

*Synthetic v0.96.0-alpha.1 fixture. Ingest keeps source evidence, optional local AI,
review state, and preparation scope together without changing the images.*

## Start safely

The approved public-alpha and planned v1 distribution is a portable Windows x64 ZIP, not an installer.
The current tested operating-system baseline is **Windows 11 Pro 25H2 x64,
build 26200.8875**. Windows 10, Windows on Arm, Windows Server, Wine, Linux, and
macOS are outside the current support and test baseline. Passing on an unlisted
system does not create a support promise.

1. For this unpublished private alpha, use the provided ZIP and matching
   `.sha256` file. A later official release also supplies a signed release
   manifest and signature from its official public location.
2. Check the ZIP hash before extracting it. See
   [Verify a release download](#verify-a-release-download).
3. Extract the complete ZIP to a stable folder the current user can write, such
   as a folder under Documents. Do not run from the compressed-folder view or
   place the application under `Program Files`.
4. Run `Start_CollectiGen.bat`.
5. If prompted for the Microsoft Visual C++ prerequisite, follow
   [the official-prerequisite instructions](../WINDOWS_PREREQUISITES.md), then
   rerun the launcher. CollectiGen does not silently download or install it.

CollectiGen itself runs as the current user. The separately obtained,
Microsoft-signed Visual C++ installer may request administrator approval because
it installs a system component. CollectiGen's public Windows package has no Authenticode publisher
signature, so Windows may show **Windows protected your PC**, **unrecognized
app**, or **Unknown publisher**. Some managed or Smart App Control configurations
may block it without a **Run anyway** choice. Never disable Windows security
globally merely to start CollectiGen.

## Verify a release download

Replace `VERSION` with the package version and run these commands from the
folder containing the ZIP and `.sha256` file.

```powershell
Get-FileHash -Algorithm SHA256 .\CollectiGen-VERSION-windows-x64.zip
Get-Content .\CollectiGen-VERSION-windows-x64.zip.sha256
```

The complete 64-character hash must match. A mismatch means stop: do not extract
or run the archive. The private alpha does not include a signed release manifest;
its hash check detects accidental changes but is not independent publisher
authentication. For a future official signed release, use
the verifier and trust store from a separately reviewed CollectiGen public-source
copy:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\Verify-ReleaseDownload.ps1 `
  -PortableArchive .\CollectiGen-VERSION-windows-x64.zip `
  -ManifestPath .\collectigen-release.json `
  -SignaturePath .\collectigen-release.json.sig
```

This RSA check proves agreement with the reviewed CollectiGen release key and
inventoried bytes. It is not Microsoft Authenticode, reputation, malware
certification, or a promise that Windows will suppress warnings. The complete
trust boundary is in [Windows distribution and trust](WINDOWS_DISTRIBUTION.md).

## First run by goal

### Finding workspace commands

In the current development UI, the compact ribbon groups supporting commands
by purpose. **Ctrl+K** finds commands and settings. Image/model searches and
selected-image controls stay beside their content.

In **Ingest** and **Dataset**, use **Search & Filters** above the gallery to
choose a preparation stage and combine search, detail and Resolution filters.
Ingest searches filenames; Dataset also searches indexed Tags and Descriptions.
Use an active filter's **×** to remove it, or **Clear All Filters** to clear
refinements within the current stage. Your image selection is preserved.
Training TXT filters appear only in Complete and reset when leaving that stage.
The matching count stays beside the gallery. **Review Resolution…** remains a
ribbon action for the selected images, or matching results when none are selected.

- **Models:** Start asks whether to add existing files, choose a model for a
  task, or manage storage. Add can inspect one file, review a selected folder,
  or read a configured SwarmUI installation. Browse and Storage keep detailed
  search, organization and recovery available without crowding first entry.
  Provider queries still require visible consent; choosing a section does not
  download or run a model.
- **Resolution:** start with Inspect Dimensions to check the current images.
  Open Resize Images to choose options, preview exact changes, then create
  versions. Policy holds preferred sizes, Automatic Resizing holds saved
  permissions, and Saved Versions holds results and recovery. Return verified
  results through Ingest. Saved-version recovery shows the affected scope.
- Within either dialog, **Find Commands…** searches that window only. Open
  reveals the section and command without executing it.
- **Rules & Automation:** Templates and Knowledge Packs contain supporting
  launchers. **Tag Encyclopedia:** Knowledge and View group discovery,
  relationships, maintenance, colors and saved views.
- **Review Center:** Reload Queue reloads saved results; Recheck Questions
  rebuilds questions from saved knowledge and rules. **Setup → Help** contains
  Open Logs alongside the shared feedback tools.

In **Generate**, start with a new image idea or resume a saved draft. The core
prompt comes first; optional prompt parts and expert settings can be opened
without changing the saved request. A Generation Setup is a reusable reviewed
choice, not a second automatic run. An inspected image in Ingest or Dataset
offers Image Actions for resizing, remixing, animating or creating a setup;
each opens a separate review and leaves the source unchanged until a later
explicit action. Model and generator readiness remain separate from saving a
draft.

### Guided setup

On a genuinely new profile, the resumable first-run checklist opens
automatically and configures existing Setup choices. Navigating
or saving the checklist does not download a model, run AI, move files, or scan
and rewrite a real library. The separate **Set Up Recommended AI…** confirmation
may download and install the exact reviewed components it previews.

Choose the Incoming Images, default library, Problems, Recycle Bin, and AI-model
directories first. The Recycle Bin must be a separate writable machine-local
folder; it is a recoverable holding area, not a backup. The behavior step
separates the default content range that may appear
unblurred from rating-specific **Always blur** overrides; either choice changes
presentation only. The optional recommended AI step detects graphics hardware,
selects two WD taggers for consensus, uses CPU or a VRAM-appropriate GPU batch,
and adds JoyCaption only on a supported NVIDIA profile. JoyCaption defaults to
256 output tokens and uses NF4 below 24 GiB VRAM or BF16 at 24 GiB and above.
The recommended quick benchmark runs after setup with disposable synthetic
images and stores only measurements and tuned WD execution settings.
Until Incoming Images is selected, Ingest stays empty and never interprets the
application folder as an image source.

New profiles use hash-based filenames and this initial folder policy: **Rating
→ Visual Style → Species** for ordinary images; **Rating → Visual Style →
Character Source → Character** when a known character is assigned; **Unsorted**
when required information is missing; and named containers before Character
Source and Species. The policy affects future move/reorganization previews only
and can be changed in Rules & Automation without moving existing files.

## Arrange the workspace

Use the standalone toggle above the left navigation to switch between expanded
labels and compact icons. Hover or keyboard focus exposes each section name;
the selected section and display preference are preserved.

In Ingest and Dataset, use the matching right-pane toggle to collapse or expand
the summary. Each page remembers its own
choice. Selecting another image refreshes the detail content but does not open
or close the pane, so card flow changes only when you deliberately change the
workspace. In a narrow window, **Inspect Image** and **Back to Images** switch
between the two full-width views without losing the selected image.
Ingest's **Check for Duplicates…** context submenu checks one image or the selected
set against included Dataset libraries without starting preparation. Exact matches
are the default; visual similarity is an optional review aid. Preparation also
creates missing duplicate fingerprints by default, reuses valid cached entries,
and refreshes changed images. You can turn this step off in Prepare Images; it
processes only the submitted incoming scope and does not scan other libraries.

Gallery context menus group move destinations under **Move This Image to…** or
**Move Selected Images to…**, with the selected count shown before choosing a destination.

- **Review an existing collection:** add its folder as a named library, choose
  its privacy/storage role, leave optional AI off, then open Dataset.
- **Prepare new images:** choose an Incoming Images folder, use **Add Images…**
  or place files there yourself, select the intended scope, and use **Prepare**
  to gather typed evidence and optionally run configured local AI. The result
  lists every image and offers **Review Remaining Images…** for the exact
  unresolved subset before you move complete image families to a named library.
  AI timing in the review dialog is the full-scope upper bound; with **Force all
  scans** off, exact fresh image/model/prompt/settings results inside the chosen
  age are skipped automatically.
  **Preview Impact…** checks the exact scope and current Description evidence
  without saving or running AI. Filter its paged results by outcome, then
  return to the same options. New generated results remain unknown. Start in
  full Prepare saves defaults before checking whether preparation can run;
  focused actions use temporary choices and Cancel saves nothing.
- **Check incoming duplicates before preparation:** choose **Check for
  Duplicates…** in Ingest's preparation configuration. Compare the exact
  selected or all incoming images against included Dataset libraries. Exact
  byte and decoded-pixel matches are included by default; optionally include
  visually similar candidates. Review progress, excluded inputs and cache
  reuse, then explicitly continue preparation unchanged or open duplicate
  review. A match never automatically removes an image from preparation.
- **Prepare training data:** confirm Image Knowledge in Dataset, select a
  training profile, preview its exact projection, then use **Export Training
  TXT**. Export does not delete richer confirmed knowledge.
- **Find duplicate or visually similar images:** open **Dataset → Find
  Duplicates…**, choose the current library, Ingest, folder, selection, or
  filtered scope, and set the explained similarity range. Review exact and
  visual evidence side by side, choose the reference explicitly, and use Mark
  Distinct, editing, organization, or the recoverable Recycle Bin flow; the app
  never silently deletes a match or merges conflicting Image Knowledge.
- **Return or recover an image family:** use a Dataset or Ingest card's context
  menu for an exact active-image or selected-batch **Move to Recycle Bin…**;
  Dataset also provides **Move to Ingest…**. Open **Dataset → Organize →
  Open Recycle Bin and Orphan Recovery…** to restore the recorded origin, route
  the family to Ingest or a named library, or review a report-only orphan
  companion audit. Permanent deletion exists only in this review and starts
  with Cancel as the safe default. Restores or routes that cross between Recycle
  and a non-local named-library role require a separate exact-boundary checkbox
  and verified copy/read-back before source removal.
- **Use local AI assistance:** first finish an ordinary offline library setup.
  Then open **Setup → AI Configuration → Components & Downloads**, review the
  exact model, source, terms, destination, hardware fit, download size, and disk
  use, and explicitly confirm only the capability you want.
- **Understand the AI Overview:** **Saved AI Behavior** describes what the saved
  configuration does now. **Optional Configuration Preset** is only a shortcut
  for previewing several setting changes; **Stage Preset Changes** updates the
  controls but does not save them. **Save AI Configuration** is the only write.
  **Installed AI Status** distinguishes models present on this computer from
  models enabled or selected on the adjacent Tags and Descriptions tabs.
- **Change installed AI components:** in **Components & Downloads**, choose
  **Manage AI Tags…** or **Manage AI Descriptions…**. The manager shows every
  supported model and the grouped shared runtime with its current state and one
  Install, Repair, or Uninstall action. **Show Technical Details…** reveals
  exact packages, revisions, and locations. Opening this list is safe while a
  scan runs; an uninstall waits for or asks you to safely cancel conflicting
  work before it measures and removes anything.
  The status summary above these actions separates protected **Application
  services** from **Optional local AI**. Each bordered status card aligns its
  name left and state right, with its controls in the aligned action rail beside
  it.
- **Inspect the whole installation:** expand **Technical Component Details**
  for a read-only diagnostic inventory. It intentionally has no install or
  removal controls and no estimated disk-use column. Choose **Check Again** to
  discard cached readiness and inspect the current state afresh.
- **Use configuration shortcuts:** the primary setup action in a capability row
  completes only the currently selected AI configuration. Component links on
  the Tags and Descriptions tabs open the same manager above, focused on the
  applicable model, rather than a separate download or removal interface.
- **Review the installed local AI models:** after at least one supported model
  and its reviewed runtime are Ready, save deterministic AI settings and choose
  **Setup → AI Configuration → Overview → Evaluate Installed AI…**. Missing or
  unready models are skipped and nothing is installed. The
  confirmation lists exactly which models will run. Select up to four local
  images you can judge confidently. The run and review save no image path or raw
  output; copy the aggregate summary only after rating every included result.

For a machine that cannot connect, prepare the wanted capability on a compatible
online machine first. Export one **Offline Model Pack** per wanted model and one
**Offline AI Component Pack** for the installed reviewed Python environment,
then import both from **Components & Downloads** on the offline machine. Packs
do not include each other, and imports make no network request.

The conservative and balanced review presets keep ambiguous imported or AI
evidence reviewable. Unknown tags, disagreements, conflicts, and every AI Plain
Language Description require review; automatic confirmation never writes TXT or
Metadata by itself.

## The everyday workflow

1. **Ingest:** preserve TXT, Metadata, and exact generator payloads as attributed
   evidence. Review what is safe to accept; use local AI only when wanted.
2. **Dataset:** search and filter named libraries, inspect Image Knowledge and
   optional output health, and open the universal editor for exact corrections.
3. **Review Center:** resolve grouped questions and conflicts without converting
   uncertain evidence into confirmed facts.
4. **Tag Encyclopedia:** maintain reusable System Knowledge and review
   deterministic safe fixes. **Rules & Automation** previews reusable rule
   effects without becoming a second task hub.
5. **Training preparation:** choose a versioned profile and preview the exact
   SDXL Tags and Plain Language Descriptions it will emit.
6. **Qualified local training:** for the supported official SDXL 1.0 recipe,
   review trainer setup and resources, prepare the exact run, then explicitly
   start, monitor, cancel, resume, verify, and register its output lineage.

Dataset's **Summary** groups the current state, confirmed Tags and Descriptions,
Characters and source availability. **Show All Tags** and **Show All Descriptions**
reveal every confirmed fact; **Source Details** holds exact library identities
and paths. **Edit Image Data…** opens the same editor used elsewhere.

Dataset searches filenames, Tags and Descriptions in the background using its
saved local index. Matching-result actions wait for the current search to finish.
If a search stops, fails or becomes outdated, press Enter in **Search** to retry.
Paging and preview protection preserve the complete matching image set.

For a training dataset, choose **Plan Training Dataset…** from the library or
selection actions. Choose **Selected Images** or **Matching Results**, each
showing its exact count. Matching Results includes every matching gallery page;
no per-image selection is required. The plan freezes those exact ordered image
identities. Describe what they should teach, then review the
candidate evidence, recommended split roles and exact captions. Search and
decision filters affect only this view; the frozen selection stays intact.
Pages contain at most 100 candidates, and selecting a row shows one protected
image preview. Findings jump directly to the affected image's page.

Use **Edit Override…** to change an image's inclusion or role with a reason.
The **Similar Images** tab separates cached byte matches, identical decoded
pixels and possible visual similarity. Its coverage count shows how many current
images have usable fingerprints; unchecked images and bounded results remain
explicit. Filter related pairs, inspect either candidate, or use
**Compare Similar Images…** to check the exact frozen scope in Duplicate Review.
Close comparison to refresh this plan from current sources. **Keep Both / Mark
Distinct** records a comparison decision; it does not choose training inclusion
or roles. Only byte-identical images are automatically grouped for splitting.
Saved drafts and packages retain the inspected comparison snapshot.

Select an image in Candidates, then open **Caption Review** to inspect its
intended package caption and recorded profile decisions. Each fact retains its
source/owner, exact output and reason; an omitted or combined fact stays in
Image Knowledge. Long captions and fact sets have page controls. **Show Image**
returns to the same protected preview. **Open Image Knowledge…** uses the
existing source editor for inspection or factual corrections; a projection
omission alone does not require editing the source. **Show Context** exposes
the full goal/profile identities and requested token budget. Character counts
are not model tokens, and goal-specific questions do not score training quality.

**Save Draft…** records the complete plan so **Resume Training Dataset Draft…**
can rebuild it from current sources. The next-action summary points to
outstanding evidence, source/permission decisions or training setup. It never
records a decision on your behalf. Review the base-model identity and advanced
settings, then **Continue to Package…** to inspect exact files, captions,
destination and recovery before creation. The package remains a complete manual
handoff for unsupported configurations. For the qualified official SDXL 1.0
base, rank-32 UNet LoRA, BF16 training, FP16 saved weights, and gradient-
checkpointing recipe, continue to **Prepare Local Training**. Use **Setup → AI
Configuration → Components & Downloads → Trainer Setup…** to review a managed
trainer or compatible existing installation and save tokenizer and output
locations. Preparation rechecks the package, software, resources, and local GPU.
**Start Local Training** requires a separate exact-run review. Monitor or cancel
the run, recover or explicitly resume supported checkpoints from **Training
History…**, verify the result, and review model-lineage registration. Other
models and recipes keep the manual package path.

For a read-only model-file check, choose **Training → Inspect Merge Inputs…**.
Add two to four safetensors files and choose **Inspect**. Review declared family,
base identity and structural issues; **Details** shows exact content identities,
precision and target summaries. Declarations do not prove compatibility or
quality. All production Merge operations remain unavailable: inspection does
not load models, create output, register resources or change the originals.
**Stop inspection** or **Close** requests a safe stop; wait for it to finish,
then deliberately retry or Close. Help/F1 explains the same scope and limits.

Select a candidate or finding and choose its matching **Edit Image Knowledge…**,
**Edit Descriptions…** or **Edit Characters…** action. The canonical editor opens
over this review. Saving here changes Image Knowledge only; image bytes,
embedded Metadata and Training TXT remain unchanged. Return refreshes the
changed candidate and dataset observations while retaining the same draft,
overrides and configuration. Shared knowledge changes reassess the same complete
selection. **Refresh Image** also checks an externally corrected candidate.
If refresh is cancelled or fails, **Refresh Evidence** retries the pending
images; draft saving and packaging wait for that refresh. Closing unfinished
work asks before discarding unsaved plan decisions. Saved image corrections
and the prior saved draft remain available.

Ingest groups visible cards from reusable catalog and managed-pass Image
Knowledge state; opening the page does not start a second full-folder readiness
scan. **Recheck Ingest Folder** and a global readiness filter deliberately run
the bounded complete read-only pass, labelled **Checking Image Knowledge
readiness** with progress. It does not run AI or rewrite images, TXT, Metadata,
or Image Knowledge. Content-rating checks are separate and remain limited to
visible protected previews.

![CollectiGen Dataset page showing three synthetic image cards and the selected image's training-profile projection decisions.](media/v0.96.0-alpha.1/dataset-training.png)

*Synthetic v0.96.0-alpha.1 fixture. Dataset shows each projection decision before
Training TXT is written.*

## Data ownership and storage

- Authoritative per-image **Image Knowledge** is stored in `.tags.json`
  sidecars. Confirmed SDXL Tags and Plain Language Descriptions remain separate
  typed collections.
- App-written `.txt` is an explicit, reproducible training projection, not the
  authority. A subsequently changed TXT returns as external evidence.
- Managed image Metadata is a portable, loss-aware backup of confirmed fields,
  not the primary record. Unmanaged EXIF/IPTC/XMP evidence is preserved.
- System Knowledge, settings, caches, job state, models, optional components,
  logs, and backups remain local under the configured CollectiGen data paths.
- Application updates replace inventoried application files, not user libraries,
  `data/user`, models, optional components, caches, backups, or journals.

**NTFS on Windows 11 x64 is the tested local filesystem baseline.** ReFS,
exFAT, FAT32, non-Windows filesystems, filesystem-compression/encryption
combinations, and case-sensitive Windows directories have not completed the
release matrix and are not promised. FAT32 is particularly unsuitable for large
models or archives because of its per-file size limit.

Named libraries may be **Local Only**, **Network / Shared**, **Cloud Drive /
Synced Folder**, or **Removable / Archive**. CollectiGen treats them as peers but
does not pretend their failure modes are identical:

- Local Only is a privacy boundary. Its contents never become an online query or
  remote-generator input without a separate exact export or move confirmation.
- Shared/network libraries use verified copy-then-remove rather than assuming an
  atomic rename. Concurrent or changed files are held for review instead of
  last-writer-wins replacement.
- Cloud placeholders remain catalog-visible but are not downloaded merely for a
  thumbnail, scan, AI run, edit, or move. Keep required files available offline
  before working on them.
- Disconnected, read-only, unavailable, or sync-conflict files remain explicit;
  usable peer libraries continue to work.
- CollectiGen is not a synchronization server, distributed lock manager, backup
  service, or conflict-free multi-user database.
- Each library has a **Share safety** limit. Before **Move to Library** writes a
  non-local destination, CollectiGen checks the exact image, current reviewed
  Image Knowledge, reviewed System Knowledge safety rules, and that limit.
  Missing review, unknown/over-limit ratings, or suspected AI/import findings
  stay held. A confirmed prohibited-content signal blocks that destination.
  These findings are separate from the General/Sensitive/Questionable/Explicit
  rating and do not claim that AI established a fact or that CollectiGen made a
  legal judgment.
- A red flag at the upper-left of a gallery image means **Safety review
  required**. Double-click the flag or image to use the normal image-data editor
  and confirm or reject the evidence. Until then, keep the complete image family
  in a Local Only library. If the flagged image is already in cloud or shared
  storage, **Move to Library** can relocate it to Local Only through the normal
  verified copy/read-back/remove preview; no scan silently deletes, reports,
  uploads, or quarantines it.
- In Dataset, select one or more images from a single named library and choose
  **Reorganize Selected Images…** from the image-card context menu.
  The preview reapplies the library's current folder organization and
  saved **Keep current filename** or **Rename using image hash** preference to
  every recognized image-family member. Already-current files remain in place;
  same-folder renames still use the verified journal and can be undone.

## Backups, recovery, updates, and removal

### Folder locations

Use **Setup → Libraries & Storage** for named image libraries, Incoming images,
Problems, Recycle Bin, analysis models, protected image backups, acquired model
folders and protected resize versions. Under **Acquired models**, choose a default
folder and use **Add Folder Override…** to add a model purpose, an optional exact
family name and a folder. Leave Family empty for all families. A matching purpose
and family takes precedence over a purpose-only row, then the default folder.
Use **Browse…** to choose a folder, **Remove Selected** to return that combination
to its fallback, and **Save Model Folders** to apply your changes. Managed tagging
and captioning packs continue to use **AI analysis models**.
**Training Resource Folders…** opens the verified trainer
setup flow for tokenizer and training-output folders.

Models, resizing and Rules & Automation show their saved locations and offer
**Setup Folders…**, which opens the same folder editor without losing the current
workflow. Save the group you changed. Changing a folder applies to future work;
it does not relocate earlier models, images, backups or resize versions. Keep
earlier version folders for recovery; selecting an earlier folder again makes
its saved versions available through **Load Saved Versions**.

Changing an automatic upscale/downscale destination turns that direction off.
Review and enable it again under **Automatic resizing**. Backup mode remains
in Rules & Automation. Choosing an individual model file or a one-off export
destination remains part of that operation.

Keep a verified backup of image files and their `.tags.json` sidecars. Also back
up any wanted user Knowledge, settings, model packs, export profiles, and
application-local state before replacing hardware or deliberately removing the
portable folder. A backup is not verified until its destination can be read back.

Writes that change user data use stale-file checks, backup-first or journaled
transactions, read-back verification, and bounded rollback where the operation
supports it. A cancelled batch retains completed safe work and reports what
remains. Do not manually delete recovery journals while an operation is pending.

The configured Recycle Bin is separate from image-version backups and ordinary
backups. It preserves complete recognized image families in an app-managed
holding location with an operation record and Undo/recovery state; it does not
protect against disk loss. Restore or route an item from the Recycle Bin review.
Permanent deletion revalidates and previews every current file immediately
before confirmation and is blocked when ownership, identity, path boundaries,
or recovery state is uncertain. The adjacent orphan audit is report-only until
you explicitly select verified orphan companions to move through that same
recovery path. See [Recycle Bin and orphan recovery](RECYCLE_AND_ORPHAN_RECOVERY.md).

If Image Knowledge changes while its editor is open, **Save Changes** preserves
your pending edits and compares them with the newest record. Non-overlapping
changes are combined automatically. Choose **Keep Current** or **Use My Change**
for every displayed overlap, or keep editing without writing. **Reload and
Discard My Changes** deliberately adopts the newest record. A separately
changed Training TXT is reported and left unchanged by this recovery.

In Tag Encyclopedia, **Review Removed Vocabulary…** normally shows only
complete removed Tag records that can be restored safely. **Legacy History**
contains older identity-only removal markers that prevent deleted built-in Tags
from returning or being recreated as duplicates; those markers are not complete
Tags and cannot be restored by themselves. This differs from ignoring future
evidence, which leaves the reusable Tag active. If a matching recovery Knowledge
Pack exists, use **Import Recovery Knowledge Pack…** to review it through Setup.
Otherwise restore an approved System Knowledge backup before trying again.

**Knowledge Actions > Restore Shipped Values…** starts with meaningful current
settings that differ from a concrete shipped value. **Reset Selected Settings**
changes only the selected rows; **Reset Entire Selected Records** also clears
every other preserved difference on those records and discloses that complete
field count before writing. Current-only preserved fields have no shipped value
to restore, so they remain inspectable only through the counted advanced audit
and cannot enable an ordinary reset action. Private maintainer checkouts
separately offer **Propose Local Changes as Future Defaults…**; public builds do
not include that release-curation workflow.

Signed online and offline updates stage and verify the candidate, apply it on
restart, migrate supported data versions in order, and restore the prior verified
application plus its data snapshot if startup or migration fails. Downgrades that
cannot safely read current data are refused. See
[Application update and migration](UPDATE_AND_MIGRATION.md).

The v0.100.0-alpha.1 candidate is local and unpublished. If a later public
alpha is separately approved, its signed manifest retains the existing `beta`
compatibility value for the broader prerelease update channel while user-facing
copy calls it **prerelease (currently alpha)**. The app does not embed or
request a GitHub token.
Fresh alpha profiles select the prerelease channel by default so later alpha
fixes remain discoverable. CollectiGen preserves an existing saved channel, and
changing an onboarding behavior preset does not silently change it.
Setup always offers **Check for Updates** and an optional **Check for updates on
startup** setting. The startup setting is off by default. Either path verifies
the signed manifest, displays the new version's signed release notes, and asks
before downloading or preparing an update.
Downloaded signed offline bundles use the same verification, staging, migration,
and rollback path.
If the bundled runtime is missing or damaged, the portable launcher offers the
verified, hash-locked repair path and stops safely if repair cannot complete. It
does not install CollectiGen dependencies into an unrelated system Python.
System-Python dependency setup remains available only when launching a source
checkout that has no portable-package manifest.

Deleting the portable folder is not a safe uninstall if it contains wanted
`data/user`, models, optional components, logs, backups, Training, Output, or
other user-owned files. Copy or export wanted state, verify the destination, and
only then remove the application folder. There is no Add/Remove Programs entry.

## Offline and network behavior

Browsing, editing, searching, review, automation, Metadata work, installed local
AI, and the offline Learning Library work without an internet connection.
CollectiGen has no telemetry, advertising, analytics, account requirement,
background image upload, or hosted image processing.

Network access occurs only for a visible action: checking or installing an
update, confirmed component/runtime repair, confirmed optional model setup, or
opening the public feedback form in a browser. The feedback workflow creates and
reviews files locally; it never submits or uploads them. Update downloads can be
cancelled safely and resumed from retained partial state. Exact behavior, test
matrix, and the hard Local Only boundary are documented in the
[offline-first release audit](OFFLINE_FIRST_AUDIT.md) and
[Privacy and network use](../PRIVACY.md).

## Optional AI expectations

Optional AI is not required for ordinary CollectiGen use and is not bundled in
the portable package.

- WD SDXL Tag analysis has reviewed CPU and NVIDIA CUDA profiles.
- JoyCaption and Florence-2 description analysis require a supported NVIDIA
  CUDA environment in the current reviewed profiles; unsupported hardware stops
  before acquisition.
- JoyCaption's current recommendation prefers NF4 below 24 GiB total dedicated
  VRAM when the reviewed NF4 component is ready, and full BF16 at 24 GiB or
  above. This is a fit recommendation, not a guarantee of speed or success.
- Model and runtime downloads can require multiple gigabytes. Setup displays the
  current exact download, installed disk use, staging-space requirement, model
  identity, license/source, and destination before confirmation; use those live
  values rather than an old documentation estimate.
- An Offline Model Pack contains one model's reviewed revision and weights. An
  Offline AI Component Pack contains the complete installed optional Python
  environment for the exact Python/Windows runtime and may also be several
  gigabytes. Keep the third-party terms shown by Setup with either transfer.
- Changing the model-storage setting does not move already installed models.
  Use the explicit export/import and management paths for deliberate movement or
  offline setup.

Benchmarks are local and configuration-specific. Their estimates become stale
when the model, runtime, hardware, or relevant settings change.

### AI model memory

In **Setup > AI Models & Runtime > Model Memory**, choose **On Demand** for
the smallest retained footprint, **Keep Warm** to reuse recently loaded local
models, or **Preload After Startup** to load enabled Ready models after
foreground startup work settles. **Free AI Memory** releases retained models;
training and controlled AI comparisons reclaim them when needed. These options
change local runtime residency only. They do not inspect or upload images, and
a cancelled or failed preload does not repeatedly retry by itself.

## Accessibility and content safety

The native Qt interface supports keyboard navigation, labelled controls,
accessible names and status text, light and dark themes, color-blind mode, and
Windows high-contrast behavior. Workflow meaning is never intentionally conveyed
by color alone. The supported layout target is 1920×1080; higher scaling and
smaller usable work areas may use internal scrolling or screen-bounded dialogs.

Protective preview rules can blur Questionable, Explicit, or not-yet-rated
images. Reveal is temporary and display-only; it does not change Image Knowledge,
ratings, exports, or safety settings. Public feedback must never include unblurred
Questionable or Explicit pixels.

![Dark-theme CollectiGen Dataset page with synthetic image cards and an Issues panel separating Image Knowledge, Training TXT, and Metadata health.](media/v0.96.0-alpha.1/dataset-dark.png)

*Synthetic v0.96.0-alpha.1 fixture. The dark theme retains labelled states so selection,
review, and health do not depend on color alone.*

## Help, support, and security

- Press **F1** or use the Help menu for the current page. **What's New in
  CollectiGen** shows a dated, bounded history of recent installed release notes.
- **About CollectiGen** reports the installed application, Knowledge, and data
  schema versions. Compare them when diagnosing an update or data issue.
- **Help → Feedback…** creates a local, privacy-reviewed report. Nothing is
  uploaded automatically. Search existing public issues before submitting.
- General support is best-effort. During public alpha it covers only the latest
  public prerelease; after a stable release exists it covers only the latest
  stable release unless its notes say otherwise. There is no response-time or
  resolution guarantee.
- Report vulnerabilities through GitHub's private vulnerability-reporting
  channel, never a public issue. See [Security policy](../SECURITY.md) and
  [Support](../SUPPORT.md).

![About CollectiGen dialog for version 0.100.0-alpha.1 in dark theme with the application logo, schema versions, license summary, and optional-model terms.](media/v0.100.0-alpha.1/about-dark.png)

## Troubleshooting

| Symptom | Safe next step |
| --- | --- |
| Visual C++ prerequisite is missing or old | Use the official online or verified offline process in [Windows prerequisite](../WINDOWS_PREREQUISITES.md), then rerun the launcher. |
| Windows blocks the unsigned launcher | Verify every release asset. Use the exact Windows option your policy allows; do not disable protection globally. A managed device may require its administrator or may not permit this build. |
| Application runtime is damaged | Accept only the built-in confirmed staged repair. A failed repair preserves the prior runtime. |
| A library is unavailable or read-only | Restore the drive/share or choose another included library. Do not copy cached rows back as authority. Refresh after availability returns. |
| Cloud files appear but cannot be edited | Mark the required image family available offline in the sync provider, then refresh. CollectiGen will not hydrate it implicitly. |
| A file changed outside CollectiGen | In the editor recovery, review each exact overlap and choose **Keep Current** or **Use My Change**. Non-overlapping changes are retained automatically; **Keep Editing** writes nothing. |
| Optional AI is unavailable | Open **Setup → AI Configuration → Components & Downloads** and use its exact repair or hardware guidance. Ordinary non-AI workflows remain available. |
| Training TXT is missing or stale | Select the intended training profile and preview **Export Training TXT**. This output state does not reduce Image Knowledge completeness. |
| An update fails to start | Relaunch and follow the verified rollback/recovery result. Do not manually mix files from two versions. |
| You need to report a problem | Use **Feedback…**, review every included field and attachment, then submit only the safe report through the documented support route. |

## Known limitations for this candidate

- v0.100.0-alpha.1 is pre-v1 evaluation software, not a feature-complete beta or stable release.
- The supported distribution is portable Windows 11 x64 only; there is no
  installer, publisher signature, Start-menu integration, file association,
  service, Add/Remove Programs entry, or managed-enterprise deployment promise.
- Windows security and organizational policy may block unsigned software even
  when hashes and the CollectiGen release signature are valid.
- Optional AI depends on reviewed local hardware, packages, model terms, and
  available storage. It is never guaranteed on every Windows 11 computer.
- Shared and cloud-synchronized folders are supported with conservative
  availability and conflict handling, but CollectiGen does not provide sync,
  locking, or backup as a service.
- Local trainer execution is qualified only for the official SDXL 1.0 base with
  the supported rank-32 UNet LoRA, BF16-training, FP16-output, and gradient-
  checkpointing recipe on the reviewed Windows NVIDIA CUDA runtime. Other
  models and recipes retain manual package export. Qualification verifies the
  execution, cancellation, resume, recovery, result, and registration path; it
  does not establish output quality, arbitrary-finetune compatibility, or a
  speed guarantee. Image generation requires a configured, ready supported
  local generator and exact compatible models; saving a draft or preview does
  not establish execution or output quality.
- Green **Image Knowledge complete** cards describe only the reviewed factual
  foundation; they do not prove that one selected projection, training goal, or
  complete dataset is ready. Use Dataset's exact profile preview and separate
  Training Export Health for current output decisions. **Needs fact review**
  retains the real completeness score and routes actionable evidence without
  treating raw ambiguous fragments as work.
- Resolution filters, inspected-image resizing, faithful enlargement and
  selected local AI-upscale reviews are available. These do not establish
  output quality, and a generative redraw may invent or change details.
  Exact dimensions remain visible in the image-data editor; pixel count alone
  never proves image quality.

The exact v0.100.0-alpha.1 changes are in [the installed release notes](releases/v0.100.0-alpha.1.md).
Public screenshots and their reproducible provenance are documented in
[Public media](PUBLIC_MEDIA.md).
