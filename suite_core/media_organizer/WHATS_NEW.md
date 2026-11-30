# Media Organizer 0.7.0-alpha.20 (local unsigned candidate)

2026-11-30 (America/New_York)

- **Browse in videos mode can now be filtered by the generation source the
  clip's own temporal companion recorded: All sources, Text-to-video,
  Image-to-video and Unknown source.** The choice flows through the existing
  clip filter, so the result count, paging and the removable `Video source`
  chip follow it, and **Clear All Filters** resets it.
- The source filter composes with clip filename search and never touches
  stills; the control hides and resets to **All sources** when Media type is
  Images only, so a hidden filter cannot narrow the next clip listing. A
  recorded trim keeps its origin: `Image-to-video (trimmed)` still matches
  **Image-to-video**.
- This candidate carries the alpha.19 clip lineage cue, the alpha.18 honest
  Save failure and clean recovery exit, the alpha.17 shared-image
  external-change notice, the alpha.16 opt-in decision attribution, and the
  alpha.15/alpha.14/alpha.13 shared library identity, training-restore
  explanation and caption projection.
# Media Organizer 0.7.0-alpha.19 (local unsigned candidate)

2026-11-30 (America/New_York)

- **Browse clip cards now show the lineage the clip's own temporal companion
  recorded: Text-to-video, Image-to-video, and a recorded trim as
  Image-to-video (trimmed) or Text-to-video (trimmed).** The cue sits between
  the audio and review facts, e.g. `0:03 · Audio unknown · Image-to-video · Needs
  review`. Only an explicit recorded source in the companion produces a claim;
  a missing, empty, partial or unfamiliar source record, and derivative evidence
  without its retained frame mapping, stay Lineage unknown.
- Nothing about the clip is opened, altered or written: no clip bytes are
  decoded, no filename or path is consulted, and no identifier is shown.
- This candidate carries the alpha.18 honest Save failure and clean recovery
  exit, the alpha.17 shared-image external-change notice, the alpha.16 opt-in
  decision attribution, and the alpha.15/alpha.14/alpha.13 shared library
  identity, training-restore explanation and caption projection.
# Media Organizer 0.7.0-alpha.18 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A Save on a dropped or denied shared library now fails honestly.** If the
  library disappears or denies a write between your edit and Save Changes, the
  editor keeps every staged change and reports the library's own availability
  wording, so you can restore access and try again. Nothing is written and the
  editor no longer throws an unhandled error or silently does nothing.
- **Recovery from another writer's change no longer loops on an unresolvable
  Tag.** When the other writer added a Tag this copy cannot reuse as a System
  Knowledge identity, the review names that Tag, explains that Apply would
  refuse, and disables Apply Changes and Use My Changes for All. Keep Editing is
  the default, so you can return to your staged change and exit cleanly.
- The refusal itself is unchanged: no identity is created, imported or bound, no
  remote change is discarded, and a knowledge change that lands after the review
  opened gets the same clear message instead of a repeated dialog.
- This candidate carries the alpha.17 shared-image external-change notice, the
  alpha.16 opt-in decision attribution, and the alpha.15/alpha.14/alpha.13 shared
  library identity, training-restore explanation and caption projection.
# Media Organizer 0.7.0-alpha.17 (local unsigned candidate)

2026-11-30 (America/New_York)

- **Coming back to a shared image now tells you when another profile changed it.**
  In a declared Network / Shared or Cloud / Synced library, the Image Data editor
  compares the record's already-loaded Image Knowledge fingerprint with one local
  read of its own sidecar when the window becomes active again. If they differ,
  an inline notice says another profile saved different Image Knowledge and names
  what happened to your draft.
- Your unsaved edits stay in the editor. Nothing is written, merged or reloaded
  behind your back, and Save Changes still goes through the existing stale-write
  guard, which asks you to review the newer data first.
- An unreachable share is reported as unavailable rather than as a change. Local
  Only libraries and the anonymous default never see the notice, and no folder
  scan, polling loop or shared cache is added.
- This candidate carries the opt-in decision attribution from alpha.16 and the
  portable shared-library identity, training-restore explanation and caption
  projection from alpha.15/alpha.14/alpha.13.
# Media Organizer 0.7.0-alpha.16 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A shared Image Data save can carry the name of the person who made the
  decision.** When the active library is a declared Network / Shared or
  Cloud / Synced library, the Image Data editor shows an optional display-name
  control. A name typed and saved there is stored with that decision in the
  image's portable `.tags.json`, so a colleague opening the same record sees
  who last saved it. The field is a self-declared alias, not authenticated
  identity, and it defaults to anonymous.
- Anonymous stays the default. With no name, the attribution extension is
  omitted entirely, existing schema-6 sidecars roundtrip unchanged, and Local
  Only or unconfigured libraries never show the control or acquire the
  preference. Clearing the local name stops attributing later saves without
  rewriting shared history.
- A record written by an attributed save is shown on reopen as the last
  editor-save name, marked unverified. Older records keep their application
  `created_by` value untouched.
- This candidate carries the portable shared-library identity from alpha.15 and
  the retained training-restore explanation and caption projection from
  alpha.13/alpha.14.
# Media Organizer 0.7.0-alpha.15 (local unsigned candidate)

2026-11-30 (America/New_York)

- **One library folder can be recognized as the same shared library on
  another computer.** Setup offers an explicit **Recognize this as the same
  shared library on other computers** opt-in for non-local library types.
  Saving reads or creates a small `.collectigen-workspace.json` in the folder
  (format version and a random workspace ID only) and keeps that ID as the
  profile's stable library ID, so a second computer opening the same folder at
  a different mount path resolves the same catalog key.
- The opt-in is off by default. Browsing and validation never write, **Local
  Only** and path-derived identities are unchanged, and malformed,
  unsupported, unavailable or read-only uninitialized folders fail closed with
  a message and untouched bytes.
- This candidate also carries the retained training-restore explanation and
  the reviewed caption projection from alpha.13/alpha.14.
# Media Organizer 0.7.0-alpha.14 (local unsigned candidate)

2026-11-30 (America/New_York)

- **Training handoff explains a settings change made during the saved-recommendation preview.**
  If you edit a setting while the restore preview is open and accept it, the plan keeps
  your edit and the hint under the restore button says to preview the restore again.
  Restore is never applied over the newer draft.
- The changed-draft check now runs before the preview dialog is dismissed. This is the
  retained fix's ordering; the visible explanation and the preserved edit were already
  present in alpha.13. This candidate is a structural port plus verification.
- Alpha.13's format-8 crossover caption preview and format-7 boundary are retained
  unchanged.

# Media Organizer 0.7.0-alpha.13 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A crossover image can preview the depicted work for each reviewed subject.**
  A new format-8 profile, **SDXL tags and descriptions (confirmed subject
  works)**, adds each subject's own reviewed work Tag in that subject's owner
  scope. An explicit Unknown work and an unreviewed subject add nothing, and
  origin, franchise, folder routing and work relationships are never read.
- The setting is off by default and only active at format 8, so duplicating a
  saved format-6 or format-7 profile renders exactly as before. The manager
  offers **Confirmed work for each reviewed subject** on a format-8 profile.
- This candidate also carries the reviewed format-7 boundary that the public
  alpha line had not yet shipped: **SDXL tags and descriptions (confirmed
  image sources)** uses confirmed image source Tags without adding a legacy
  character's primary source.
# Media Organizer 0.7.0-alpha.12 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A crossover image can now record a different depicted work for each confirmed subject.**
  In Image Data, **Review Subject Work…** lists every confirmed Character subject with
  their own choice: Not reviewed, Unknown work, or one of the image's confirmed
  Character Source Tags. Each subject keeps its own decision, and two heroes from
  different works can be recorded separately on one image.
- Nothing is inferred from character origin, franchise membership, Part Of/Sequel
  To/Adaptation Of relationships or folder routing. An explicit Unknown work is
  distinct from a subject that has not been reviewed at all.
- Cancel writes nothing. Stage Subject Work only enables on a real change, the edit
  uses the existing ownership Undo entry, and Save/reopen keeps the stable subject
  and Tag IDs.
# Media Organizer 0.7.0-alpha.11 (local unsigned candidate)

2026-11-30 (America/New_York)

- **Review Ownership now explains how confirmed appearance evidence relates to a Character Outfit owner.**
  When a confirmed Character Outfit fact is selected in Image Data, each checked
  owner shows whether a reviewed outfit-to-character link supports it, whether
  existing appearance evidence links the outfit to a different character,
  whether the recorded Character Source does not match the outfit's source, or
  whether no reviewed owner link exists.
- The explanation is advisory only. A conflicting or unconfirmed choice stays an
  explicit user override, nothing is inferred from a franchise or another
  relationship, and nothing is written until Stage Ownership and Save Changes.
- Cancel writes nothing. Reopening the review keeps the same staged owner
  selection and rebuilds the same compatibility explanation from reviewed links.

Everything from 0.7.0-alpha.10 is retained: the reviewed Adaptation Of, Sequel To
and Part Of source relationships, lossless separate PNG copy, contextual
protected-version comparison, stale Knowledge save protection, protected image
versions with browse, compare and verify, manual flip/square-crop/quarter-turn
and centered 4:3 crop derivatives, and the video clip listing with recorded-audio
status.

- Package, native-startup and installed-update qualification remain pending. No
  signing, publication or installation is authorized by this source checkpoint.
# Media Organizer 0.7.0-alpha.10 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A work Character Source can now record that it is the adaptation of one other work.**
  In the focused Character Source editor, a source classified as a work shows an
  **Adaptation Of** group beside the existing Part Of and Sequel To groups. It
  offers only other existing work sources, previews the direction without
  implying anything ("this work is the adaptation, the selected work is the
  source it adapts"), and Save stays disabled until an explicit direction
  confirmation is checked.
- Cancel resets the choice and confirmation without writing anything. The
  reviewed link is saved through the canonical relationship store, appears as a
  read-only saved line when the editor reopens, and changes no image facts, cast,
  captions or Tags.
- A pairing that would close a loop in the reviewed adaptations is previewed as
  refused and cannot be saved. A work with no other classified work explains the
  missing prerequisite instead of guessing a target.

Everything from 0.7.0-alpha.9 is retained: the reviewed Sequel To direction and
the reviewed Part Of membership link, lossless separate PNG copy, contextual
protected-version comparison, stale Knowledge save protection, protected image
versions with browse, compare and verify, manual flip/square-crop/quarter-turn
and centered 4:3 crop derivatives, and the video clip listing with recorded-audio
status.

- Package, native-startup and installed-update qualification remain pending. No
  signing, publication or installation is authorized by this source checkpoint.
# Media Organizer 0.7.0-alpha.9 (local unsigned candidate)

2026-11-30 (America/New_York)

- **A work Character Source can now record that it is the sequel to one other work.**
  In the focused Character Source editor, a source classified as a work shows a
  **Sequel To** group beside the existing Part Of group. It offers only other
  existing work sources, previews the direction ("this work follows that earlier
  work"), and Save stays disabled until an explicit direction confirmation is
  checked.
- Cancel resets the choice and confirmation without writing anything. The
  reviewed link is saved through the canonical relationship store, appears as a
  read-only saved line when the editor reopens, and changes no image facts or Tags.
- A pairing that would close a loop in the reviewed sequence is previewed as
  refused and cannot be saved. A work with no other classified work explains the
  missing prerequisite instead of guessing a target.

Everything from 0.7.0-alpha.8 is retained: the reviewed Part Of membership link,
lossless separate PNG copy, contextual protected-version comparison, stale
Knowledge save protection, protected image versions with browse, compare and
verify, manual flip/square-crop/quarter-turn and centered 4:3 crop derivatives,
and the video clip listing with recorded-audio status.

- Package, native-startup and installed-update qualification remain pending. No
  signing, publication or installation is authorized by this source checkpoint.
# Media Organizer 0.7.0-alpha.8 (local unsigned candidate)

2026-11-29 (America/New_York)

- **A Character Source can now record that one work is part of an existing franchise or world.**
  In the focused Character Source editor, a source classified as a work shows a
  **Part Of** group. It offers only existing franchise and world sources, and Save
  stays disabled until an explicit membership confirmation is checked.
- The reviewed link is saved through the canonical relationship store, appears as a
  read-only saved line when the editor reopens, and changes no image facts or Tags.
- A source with no classified franchise or world explains the missing prerequisite
  instead of guessing a target. Unclassified sources are never accepted as a target.

Everything from 0.7.0-alpha.7 is retained: lossless separate PNG copy, contextual
protected-version comparison, stale Knowledge save protection, protected image versions
with browse, compare and verify, manual flip/square-crop/quarter-turn and centered 4:3
crop derivatives, and the video clip listing with recorded-audio status.

- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.
# Media Organizer 0.7.0-alpha.7 (local unsigned candidate)

2026-11-28 (America/New_York)

- **Manual resize can now make a lossless PNG copy of a supported JPEG or WebP image.**
  "Convert to PNG Copy" previews the source format, the unchanged pixel dimensions and
  the lossless re-encode before anything is written.
- Creating the copy publishes one separate, verified PNG version named
  converted-<fingerprint>.png beside the original; the original family and stored
  originals stay byte-identical, and ICC/EXIF metadata is carried through unchanged.
- An already-PNG source, an animated or multi-frame source, and a palette or CMYK source
  are refused with the reason instead of producing an ambiguous or lossy result.

Everything from 0.7.0-alpha.6 is retained: contextual protected-version comparison, stale
Knowledge save protection, protected image versions with browse, compare and verify, manual
flip/square-crop/quarter-turn and centered 4:3 crop derivatives, and the video clip listing
with recorded-audio status.

- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.

# Media Organizer 0.7.0-alpha.6 (local unsigned candidate)

2026-11-28 (America/New_York)

- **Protected image versions can now be compared at the point of inspection.**
  Dataset -> right-click one image -> Inspect Back Up Image now shows the selected
  retained version's own pixels beside the current image, with the version's recorded
  time and retained folder named above it, and one shared verdict line.
- Switching the version chooser re-renders only the retained side, and reopening the
  dialog from the saved root shows the same version identity again.
- If a selected retained version is missing or unverifiable, the retained panel says
  Preview unavailable and the current image is explicitly not substituted for it.

Everything from 0.7.0-alpha.5 is retained: stale Knowledge save protection, protected
image versions with browse, compare and verify, manual flip/square-crop/quarter-turn
and centered 4:3 crop derivatives, and the video clip listing with recorded-audio
status.

- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.

# Media Organizer 0.7.0-alpha.5 (local unsigned candidate)

2026-11-28 (America/New_York)

- **Manual resize now offers a centered landscape 4:3 crop.** "4:3 Crop (Center)"
  previews the exact largest 4:3 box anchored at the image centre, with the retained
  size and the margins on each side, before anything is written.
- Creating the crop publishes one separate, verified image version whose pixels match
  that box exactly; the original family and stored originals stay byte-identical.
- A source that is already 4:3, or too small for the box, is refused with the reason
  instead of producing an empty or duplicated version.

Everything from 0.7.0-alpha.4 is retained: stale Knowledge save protection, protected
image versions with browse, compare and verify, manual flip/square-crop/quarter-turn
derivatives, and the video clip listing with recorded-audio status.

- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.

# Media Organizer 0.7.0-alpha.4 (local unsigned candidate)

2026-11-28 (America/New_York)

- **Knowledge saves now refuse a stale edit instead of overwriting a newer one.** A Tag,
  Category or Tag-order save first checks the canonical Knowledge bytes it was opened
  against; if another window saved first, the stale save stops with a clear reload
  message and leaves the newer record bytes untouched.
- Plain Tag and Category saves and the verified Tag writer lock now share one writer
  exclusion, so two cooperating editors serialize instead of racing.
- After a reload the refused edit saves normally and both records survive.

Everything from 0.7.0-alpha.3 is retained: protected image versions with browse,
compare and verify, manual flip/square-crop/quarter-turn derivatives, and the video
clip listing with recorded-audio status.

- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.

# Media Organizer 0.7.0-alpha.3 (local unsigned candidate)

2026-11-28 (America/New_York)

- Manual resize now also offers **Flip Vertical**, **Flip Horizontal**, **Square Crop (Center)**,
  **Rotate 90° Clockwise** and **Rotate 90° Counterclockwise**. Each one writes a single
  protected derivative and leaves the original family untouched.
- **Protected Backups** browses, compares, verifies and restores the retained backup versions
  of one image, and can hand a verified retained version back through Ingest.
- Browse lists video clips by filename alongside images, with a Media type filter, partial
  listing recovery and recorded-audio status on clip cards.
- Package, native-startup and installed-update qualification remain pending. No signing,
  publication or installation is authorized by this source checkpoint.

# Media Organizer 0.7.0-alpha.2 (local unsigned candidate)

2026-11-27 (America/New_York)

- Enter or keypad Enter opens Encyclopedia details; Escape returns to the same table context.
- Browser-only synthetic evidence is reused. New package, authenticated startup and installed update qualification remain pending.
- No signing, publication or installation is authorized by this source checkpoint.

# Media Organizer a.0.7.0 — Alpha

2026-11-16 (America/New_York)

Organize and review your images locally. This alpha preserves long generation
seeds exactly and adds explicit authentication for local model-list inspection.

## Improvements

- Import generation seeds without rounding them. Raw metadata, unknown fields
  and fractional settings remain intact. Previously rounded records are not
  rewritten automatically.
- In **LM Studio Connection**, open **Authentication** to enter a token for one
  **Refresh Models** request. It is masked, cleared on submission and excluded
  from saved connection preferences. Enter it again for another refresh.
- Review the reported models before separately choosing **Save Connection**.
  Refresh shows progress; Cancel and Close wait for the active request to settle.
  Changing the server address requires another explicit review and refresh.

## Limits and upgrade guidance

LM Studio support covers connection preferences and read-only model-list review
on this computer, using an explicit local HTTP address and port. Reported model
capabilities do not establish inference readiness. LM Studio image analysis,
model loading and training are unavailable through this connection.

This is alpha software. Generated images and local fixture responses cover the
bounded workflow checks; actual authenticated LM Studio installations, inference
and output quality remain unqualified. No AI models are bundled.
Metadata writing and optional-tool readiness remain outside this release's
generated-data qualification.

Keep a verified prior package and separate backups of your profile and images.
Close the application before updating. Restoring software does not undo image
edits. Review the supplied release notes and checksums when installing an update.


# Media Organizer a.0.6.0 — 2026-11-15

- Setup can refresh a local LM Studio model list and remember a selected model key,with separate Save and Cancel/Close. Current AI models and image knowledge stay unchanged.
- Connection preferences survive ordinary settings saves;newer settings detected during publication remain preserved.
- LM Studio image analysis,credential entry and model loading are not included.

# Media Organizer a.0.5.8 — 2026-11-14

- Related Rule Repairs can review and repair saved user rules when the optional legacy built-in rules file is absent from the installed package. The preview still shows the exact proposed changes before confirmation.
- An absent optional layer remains part of the reviewed source identity. A file appearing, disappearing or changing after review still requires a fresh review; missing user rules or supporting Knowledge remain refused.
- Restore Last Rule Repair retains the existing guarded transaction and original rule records. This correction does not change image files, Image Knowledge, recovery ownership or native/enrolled permissions.

# Media Organizer a.0.5.7 — 2026-11-14

- After saving an image moves it out of the active Dataset preparation filter, the inspector closes with the cleared selection. It no longer displays an Edit Image Data action without a selected image.
- Choose the saved image in its new preparation stage to reopen the existing editor and continue correcting it. Images that remain in the active view retain their inspector and selection.
- Existing image metadata, sidecars, history, libraries and recovery remain owned by their existing services. This update starts no scan, generation or training.

# Media Organizer a.0.5.6

- Export reusable Tag names and aliases plus Character and Outfit prompt choices through Knowledge > Prompt Catalog, then Prompt Choices > Export Prompt Catalog for Generate.
- Review exactly what will be shared, save a new local image draft, then choose Use Organizer Prompt Catalog in the matching Suite Manager update. Existing files are preserved; an active export settles before Close.
- Image files, library paths, model paths and unreviewed Outfit text are excluded from the catalog.

This update adds a local prompt-catalog handoff. It does not execute generation or training. Existing Organizer installation, data and recovery boundaries remain unchanged.

# Media Organizer a.0.5.5

- Rules & Automation can recover an interrupted related-rule repair or restore through **Review Interrupted Rule Recovery**. It restores only the recorded rule state and keeps Image Knowledge unchanged.
- A rule repair now stops if its supporting rules or Knowledge changed after review. Reload and review the current rules before trying again.

# Media Organizer a.0.5.4

- Native Copy and recovery can return to a previously used path without mistaking a creation-time metadata change for a different file. The existing transfer still checks exact file identity, complete family bytes and no-overwrite publication.
- Replaced files, unrecorded changes and ambiguous interrupted publication remain held for recovery. Original Manager results are preserved.

# Media Organizer a.0.5.3

- Copied Manager results retain Undo after their first automatic saved-data initialization. Recovery uses the exact recorded file instances and moves the complete copied family to Recycle; originals stay unchanged.
- Unrecorded edits, replaced files, interrupted or older unwitnessed saves still require review. Existing copy, history and recovery records are preserved.

# Media Organizer a.0.5.2

- A reviewed Manager result stays available for Retry Add Images Preview when another file task prevents Copy from starting. Retry rechecks the same source and asks for confirmation again.
- Verified Manager result previews allow only Copy to Ingest, preserving the generated originals.
- Copy review explains that Undo requires configured Ingest History and Recycle and unchanged source and copied files.
- Copy-only recovery names Move Copies to Recycle, preserves originals, and explains the reviewed destination/privacy boundary.

# Media Organizer a.0.5.1

- A generated image or sidecar changed after copy preview now explains why
  the copy stopped and how to review the current Manager result again.
- Existing copy-only checks, source preservation and recovery are unchanged.

# Media Organizer a.0.5.0

- Dataset status stays owned by its page during first startup, so background
  status feedback cannot leave a separate window alive after Close.
- Training packages retain the saved caption-assessment context. Current plans
  and legacy plans remain readable without dropping their source identity.
- Animate This Image opens an offline Video draft with the selected still. Save the draft, then load it in Suite Manager to continue; runtime setup and generation stay in Manager.

- Training plans retain reviewed relationship constraints when the optional legacy conflicts file is absent; rebuild older saved plans to refresh their caption context.

- Saved Training drafts retain the context reference needed for caption comparison in Manager; older drafts remain readable.

- Saved Dataset Drafts can export a selected plan for Suite Manager → Applications → Review a Dataset Draft, retaining its exact settings and original sources without building a training package.

- Saved Dataset Drafts keeps its Organizer label when Dataset finishes loading in the background.

- Dataset Plans now includes Plan Training Dataset for current selected or matching images; resume saved plans through Saved Dataset Drafts.

- Closing Dataset while its initial conflict checks are queued no longer starts background work after shutdown.

- Training Dataset Models & Guidance includes its offline model catalog again, so reviewed model-specific planning profiles can return to the selected image scope.

- Media review explains Refresh after a busy scan, shows ready feedback after playback closes, and stops cleanly when closed while opening.

- Existing Video playback and verification setup is available for the qualified Windows runtime. Optional dependency cache refresh is serialized so concurrent startup checks cannot interrupt Dataset/Ingest preparation.

- Video runtime checking avoids repeated ancestor walks while retaining fresh file-integrity checks. Exact packaged playback qualification remains part of candidate delivery.

- Review Manager Result now accepts original and trimmed video receipts.
  Review and copy through Video Ingest while retaining the original and lineage.
- Reviewed Character and Outfit generation setups can be exported for Manager after explicit eligible-library selection. Prompt sharing is opt-in; cancellation and changed-source refusal retain the saved setup. Manager imports and reviews the setup in a separate image draft.

- Dataset image actions keep Remix and image-request editing in an offline planner. Save or export the request, then import it with Suite Manager Plan an Image. Generator access stays in Manager. Animate This Image saves an offline video draft for Manager Plan a Video.

2026-11-11 (America/New_York)

## Generation results

- In Ingest > Add Images > Review Manager Result, choose the verified receipt
  copied from Suite Manager. Review and confirm a copy through the normal Ingest
  preview. Source images, metadata and receipt remain in Manager; imported images
  keep generation lineage and remain unreviewed.

## Training draft handoff

Import a Training experiment draft from Suite Manager in Dataset > Dataset Plans >
Import Training Draft. Organizer creates a separate editable Dataset draft, checks
its current images and Image Knowledge, and opens the existing candidate editor.
Save your changes with Save Draft; reopen them through Saved Dataset Drafts.
Collection drafts let you choose and review the current Collection first.

The original Manager experiment, transfer file and images remain unchanged.
Import waits for an existing Dataset check to finish; background status checks
resume after the handoff. Generation and training execution belong to Suite
Manager. This update adds Dataset planning and exchange, not a training runtime.

The bundled Python, Qt, Pillow and ExifTool runtime is unchanged from a.0.4.23.
Earlier Organizer fixes remain included. Package and installed-workflow evidence
are recorded separately; this source selection alone is not a published release.

# Media Organizer a.0.4.23

2026-11-04 (America/New_York)

## Bug fixes

Feedback Archive creates its local ZIP and records optional export history through
existing background tasks. Reviewed scope stays fixed while phase, elapsed time
and unknown-total activity remain visible. Close waits for accepted work to settle.
A verified ZIP is retained before history starts and is never recreated in the
same review. Optional history failures remain separate warnings on that result.

A task-start error does not prove a write never began. The review denies effects
that have not entered, or retains an entered task until its outcome settles.
Unconfirmed creation asks you to review the destination and start a new review;
it does not automatically retry or claim that no file exists. Report originals,
canonical writers, the earlier read-only loading path and parent completion stay
unchanged. No upload, private Learning integration, unattended install or restart.

Qualification covers generated physical ZIP/history and finite ownership/fault
cases, focused source-component UI states, signed source/inventory, isolated idle
saved-state startup/Close and authenticated update/rollback. Actual/private reports,
ordinary full parent/native/DPI/AT/novice, scale and private reading remain open.

# Media Organizer a.0.4.22

2026-11-04 (America/New_York)

## Bug fixes

Feedback Archive opens its review controls before loading saved-report metadata.
Loading runs through the existing read-only task service while the interface
continues responding. Unknown-total activity and elapsed time remain visible;
report selection and archive creation wait for a current successful result.
If loading fails, restore access and choose Retry Loading Reports. Your chosen
archive destination is retained. Closing ignores the read result; an already
running read may finish in the background without changing reports.

The metadata parser, worker engine, report bytes, archive/history writes,
theme and parent completion are unchanged. The earlier known-archive result
guard remains included. This does not make archive creation/history writes
asynchronous or add private Learning integration. No automatic retry, upload,
unattended installation or restart is enabled.

Qualification uses generated metadata and stock Qt task/lifetime cases, focused
loading/result/failure/retry states, signed inventory, isolated idle saved-state
startup/Close and update/rollback. Actual/private reports, full ordinary parent,
native/DPI/AT/novice, scale and remaining Archive write/reading acceptance stay open.

# Media Organizer a.0.4.21

2026-11-04 (America/New_York)

## Bug fixes

A verified Feedback Archive now reaches the existing completion message even
when optional per-report export-history recording raises an unexpected ordinary
exception. The verified ZIP path is retained, history warnings identify affected
reports, and remaining selected reports can record history. The ZIP is not
created again. Existing success and expected-error behavior remain unchanged.

This patch changes only that optional-history exception guard. Archive creation,
writers, report formats, theme, layout, parent completion and sharing actions
are unchanged. System-level BaseException signals are not swallowed. Earlier
fixes remain included. No automatic upload, install or restart is enabled.

Qualification covers generated paired old/new archive and history faults,
immutable report/ZIP preservation, original Qt controls and completion-warning
carrier at component level, signed inventory, isolated idle saved-state startup/
Close and update/rollback. Actual/private reports, ordinary full parent entry,
clipboard/folder actions, native/DPI/AT/novice and private Learning acceptance
remain open. This does not deliver responsive discovery/export or Learning.

# Media Organizer a.0.4.20

2026-11-04 (America/New_York)

## Bug fixes

Report Review now says a report was prepared locally, rather than claiming it
was already saved. The readable report and Privacy Manifest use wording that
is true before and after Save. Copy and Save retain the exact reviewed text.

Existing saved reports are not rewritten or migrated. Their stored report and
privacy hashes remain authoritative. New reports hash the new reviewed wording
through the existing algorithms. The schema, loader, writer, archive service,
UI layout and sharing authority are unchanged. Earlier fixes remain included.

Qualification covers generated old/new report compatibility, hashes, tamper
refusal, duplicate tracking and archive readback; generated Qt review states
and inert clipboard effects; isolated idle startup/save/reopen/Close and signed
update/rollback. Actual/private reports, real clipboard, full parent/native/
DPI/AT and independent novice acceptance remain open. No automatic upload,
unattended install or restart is enabled.

# Media Organizer a.0.4.19

2026-11-04 (America/New_York)

## Bug fixes

Collected Feedback ZIP export now refuses destinations inside any selected
report folder and refuses existing output files before loading or writing.
Choose a new ZIP name outside the selected folders and retry. Normal new
archives preserve original reports and retain verified archive readback.

This patch ports the completed destination preflight only. The shared ZIP
writer, report format, UI and providers are unchanged. It adds no upload,
migration or unattended installation/restart. Earlier fixes remain included.

Generated report preservation and ordinary new ZIP output are qualified.
Native aliases, path races and atomic concurrent no-clobber are not qualified;
do not infer those guarantees from this preflight. Actual/private reports,
full UI/novice workflows and private Learning integration remain unqualified.
Signed inventory, isolated idle saved-state startup/Close and scoped update/
rollback qualification are recorded separately from those open boundaries.

# Media Organizer a.0.4.18

2026-11-04 (America/New_York)

## Bug fixes

Copy Report and Save Reviewed Report now stop if the current privacy review
fails validation. A previous valid preview is kept for review but is never
silently copied or saved as the current report. Correct the review and retry;
valid copying, saving and the existing draft/validation feedback are preserved.

This compatible patch changes only the two original action readiness checks.
It adds no report provider, writer, upload, Archive change or data migration.
Earlier fixes remain included. No unattended install or restart is enabled.

Qualification separates generated Qt review/validation/retry with fake clipboard
and writer effects, reviewed light/dark component frames, isolated idle-host
startup/save/reopen/Close and signed update/rollback from actual report/private
data, clipboard/files/inbox/provider behavior, ordinary parent/native/AT/DPI and
independent novice acceptance. Those broader criteria remain open.

# Media Organizer a.0.4.17

2026-11-04 (America/New_York)

## Bug fixes

Keep relationship review results bound to the Knowledge source that opened the
review. If that source is replaced while a dialog or completion callback runs,
stop stale refresh and navigation instead of sending the old result to another
owner. Stable-source review, saved outcomes and original navigation are preserved.

This compatible patch changes only the original relationship caller's identity
checks, including its existing secondary Character review. It adds no writer,
service, dialog, data migration, native/runtime change or automatic retry.
Earlier fixes remain included. No unattended installation or restart is enabled.

Qualification separates generated callback/Qt-return component checks and
isolated idle-host startup/save/reopen/Close plus signed update/rollback from
actual relationship Apply/Undo/transactions/recovery, ordinary Knowledge caller
assembly, parent/native retirement, full Learning, live Manager, DPI/AT and
independent novice acceptance. Those broader criteria remain open.

# Media Organizer a.0.4.16

2026-11-04 (America/New_York)

Remove-everywhere Tag review now retains its original preview/apply return and
History identity until the shared coordinator confirms scoped Python work has
drained. Cancellation keeps saved facts while refusing a new global removal
decision. Missing or undisplayed returns remain held without automatic retries.
Result delivery and the background-finished notification retain their ordering;
the original Category caller supplies its existing manager.

This compatible patch reuses the shipped lifetime helper and task API. The
original Category accepted-and-completed gate, parent tracking/finally logic,
global Tag service, image/history writers, native/runtime and schemas are
unchanged. Busy work names its phase; held Close is unavailable. Earlier fixes
remain included.

VALIDATION.json distinguishes generated in-memory task/callback component checks,
light/dark fixture review and isolated idle-host/update/recovery from actual
global Tag/image/history operations, parent/native retirement, complete Learning,
live Manager, DPI/AT and independent novice acceptance. Those remain open.
No unattended install/restart or broader native/Root/Reader qualification is added.

# Media Organizer a.0.4.15

2026-11-04 (America/New_York)

Selected-image Tag review now keeps its original preview/apply return and History
operation identity until the shared coordinator confirms that the scoped Python
work has drained. Cancel and direct dialog completion retain that ownership;
missing, interrupted or undisplayed results stay held for review rather than
automatically retrying. Both Dataset and Ingest supply their existing coordinator.

This compatible patch reuses the stock lifetime helper and existing shared task
API. Service preview/apply algorithms, image/history writers, native/runtime
libraries and data schemas are unchanged. Earlier fixes remain included.

VALIDATION.json distinguishes generated in-memory task/callback component checks,
light/dark fixture review and isolated idle-host lifecycle/update/recovery from
actual user-image/history mutations, live Manager, native/Root/Reader, complete
Learning integration, DPI/AT and independent novice acceptance. Those remain open.
This release does not enable unattended installs/restarts or claim those states.

# Media Organizer a.0.4.14

2026-11-03 (America/New_York)

Category Details now checks its original save-readiness callback for every result
route,including accept/done,Close and Escape. A pending or refused save keeps the
dialog open. Reentrant completion cannot bypass readiness or deliver twice;
changed owners/callbacks and callback errors retain a deliberate retry boundary.
The Qt Close event is refused before readiness runs,so an exception cannot leave
closure admitted.

This compatible patch changes only the small dialog completion class. The actual
editor,autosave,flush,discard,store and recovery authorities are unchanged. All
earlier fixes remain included. The public host has no Learning reader integration;
that separate source work is not shipped. VALIDATION.json distinguishes generated
callback-only component evidence and isolated idle host lifecycle/update recovery
from actual Category editor flush/save/discard,private data,original modal/native,
DPI/AT,clean-machine/independent novice and live Manager acceptance. Those remain
open. No data schema,native library or unattended-update change.

# Media Organizer a.0.4.13

2026-11-03 (America/New_York)

Duplicate preflight now waits when its nested Duplicate Review refuses completion.
Close, Escape and result actions retain the outer owner, freshness timer and exact
accepted review result until a deliberate later safe completion. Ingest remains
busy while that owner is open and rechecks exit readiness once it finishes.
Ordinary read-only cancellation still detaches, and replacement owners survive.

This compatible patch reuses the existing dialog, jobs, writers and completion
notifier. All earlier fixes remain included. No image-fact, schema, native library
or unattended-update change. The public host has no Learning reader integration;
that separate source work is not shipped or qualified here. VALIDATION.json keeps
generated component/method checks and isolated idle host/recovery separate from
actual full Ingest/global active shutdown, images/stores/journals, native, DPI/AT,
clean-machine/independent novice and live Manager acceptance. Those gates remain open.

# Media Organizer a.0.4.12

2026-11-03 (America/New_York)

When Duplicate Review needs a fresh result after a refresh error, its recovery
instruction now names the button actually shown: Find Duplicates in normal mode
or Refresh Frozen Scope in frozen review. Known outcomes and the resolve hold
remain intact until the existing successful fresh-render path completes.

This compatible clarity fix changes one status string. All earlier safety fixes
remain included. No writer, task, data schema, native library or update policy
changes. VALIDATION.json separates generated component evidence and isolated idle
host lifecycle/recovery from physical image/store operations, actual parent/Ingest,
native, clean-machine/accessibility/independent novice and live Manager acceptance.
Those broader criteria remain open.

# Media Organizer a.0.4.11

2026-11-03 (America/New_York)

Duplicate Review retains accepted Mark Distinct and recycle results while Close,
Escape and cancellation controls wait. Ordinary read-only searches still detach
deliberately. Each accepted recycle batch keeps exact known moved, unconfirmed
and unattempted families after cancellation, failure or changed scope. Known
paths are notified once; refresh errors retain the review hold until a successful
fresh render. A cancelled acknowledgement never claims rollback or no change.

This compatible alpha patch reuses existing writers, verification/recovery,
task coordination and progress controls. It adds no image-fact, data-schema,
native-runtime or unattended-install change. Earlier patches remain included.
VALIDATION.json distinguishes generated dialog/task/accounting evidence and idle
startup/save/reopen/Close from real images, physical recycle/journals, original
parent/Ingest/native interruption, clean-machine/accessibility/novice and live
Manager acceptance. Those broader criteria remain open.

# Media Organizer a.0.4.10

2026-11-03 (America/New_York)

Reviewed Distinct History keeps accepted mark-removal work observed while Close,
Escape or dialog completion waits. The exact returned result stays visible;
failure or cancellation does not claim that nothing changed. Remaining selection,
reason and Remove Mark action stay synchronized after a removal. The original
default-Cancel confirmation and existing store/task authorities remain.

The shared progress row can describe an owner-wired waiting Close accurately,
then restores that control's original hint. Existing callers retain their default
behavior. No image writer, decision-store format, task coordinator, data schema
or native runtime changes. Earlier 0.4.9/0.4.8/0.4.7 fixes remain included.

VALIDATION.json separates generated dialog/task evidence and isolated idle
startup/save/reopen/Close from actual user histories/images, parent cache/regroup,
native active jobs, clean-machine/accessibility/novice and live Manager acceptance.
No unattended install/restart or new training/generation operation is enabled.

# Media Organizer a.0.4.9

2026-11-03 (America/New_York)

Tag Details keeps late example-search errors attached to the original Tag and
generation. An error for a changed or removed Tag no longer clears the current
gallery task or replaces its feedback. Both existing task transports use the
same guard. Provenance summaries display source strings literally, including
markup and entities, matching the read-only source presentation contract.

This compatible alpha patch retains a.0.4.8's Close-custody and a.0.4.7's
selection-contrast improvements. Runtime libraries, data interfaces and save
authority are unchanged. It adds no model/video/training operation or unattended
installation. VALIDATION.json distinguishes generated callback/widget proof and
isolated startup/reopen from real library/index/transaction, native editor/reader,
clean-machine/non-elevated/DPI/AT and independent novice acceptance.

# Media Organizer a.0.4.8

2026-11-03 (America/New_York)

Fixes final Close ordering: when background shutdown is incomplete, the window
stays open and retains its pending callbacks, tasks and queued actions. A
deliberate later Close cleans up once after shutdown succeeds. Existing page
vetoes and image/data authority remain unchanged; Close is not replayed for you.

This compatible alpha patch retains a.0.4.7's indicator contrast improvement,
image workflow, runtime and data interfaces. It adds no model execution, video,
Training/Generation or unattended installation. Qualification details are in
VALIDATION.json. Active native editor/reader jobs, non-elevated/clean-machine,
assistive-technology and independent novice acceptance are not claimed.

# Media Organizer a.0.4.7

2026-11-03 (America/New_York)

Fixes hard-to-distinguish checkbox, radio and list selection states in Light,
Dark and Midnight Blue themes. Checked, partial, focused and disabled states
use explicit marks and outlines. Follow Windows keeps its native appearance.

This compatible patch retains the a.0.4.6 image organization workflow, native
runtime and data interfaces. It adds no model execution, video/audio support,
Training/Generation workflow or automatic resource installation.

Qualification and update/recovery results are supplied in the release validation
receipt. Clean-machine, assistive-technology and independent novice acceptance
are not claimed. Application-update signatures establish package integrity;
Windows Authenticode/SmartScreen publisher trust is not claimed.

# Media Organizer a.0.4.6 - Unreleased development (compatibility wire 0.4.6-alpha.1)

2026-10-14 (America/New_York)

## Bug fixes

Tag Encyclopedia cannot open once Organizer's background work is shutting down.

This development checkpoint has not been packaged or released. Native and packaged acceptance remain pending. Video/audio, model execution and Generation/Training are not added to the supported release scope.

# Media Organizer a.0.4.5 - Published alpha (compatibility wire 0.4.5-alpha.1)

Published 2026-10-14; source checkpoint 2026-10-13 (America/New_York).

## Improvements

- Guided Setup follows Library locations, optional AI setup, Preferences and defaults, then Review and finish.
- Existing choices are prefilled, and Finish saves configuration without starting a media scan or source-evidence processing.

This entry describes the distinct published a.0.4.5 source and package, not later development changes. Optional AI choices do not establish installed or runnable model support. Manager-managed launch and updates, Video/audio and Generation/Training remain outside that release's supported scope.

# Media Organizer a.0.4.4 - Alpha source checkpoint (compatibility wire 0.4.4-alpha.1)

2026-10-13 (America/New_York)

## Improvements

- The portable image launcher keeps startup errors visible without automatic repair or a system-Python fallback.
- Version-specific guidance explains the manual image workflow, prerequisites, backups and alpha limits.

# Media Organizer a.0.4.3 - Alpha (compatibility wire 0.4.3-alpha.1)

2026-10-13 (America/New_York)

## Bug fixes

Opening Ingest no longer remains waiting when Dataset initialization has already
finished. Cancelling initialization, changing pages, and closing Organizer retain
their existing safeguards.

# Media Organizer a.0.4.2 - Alpha (compatibility wire 0.4.2-alpha.1)

2026-10-13 (America/New_York)

## Bug fixes

- Saving your first Image Knowledge record no longer fails during optional
  Metadata review. JSON/TXT are saved while image Metadata stays unchanged;
  you can review Metadata later.
- Closing Organizer no longer restarts queued content-safety work or fails
  because that work is already shutting down.
- Duplicate Tag names open collision review instead of failing. Cancelling
  the review keeps your saved Tags unchanged.
- Compound Tag recommendations no longer fail when saved relation details
  are reloaded, and they retain known qualifiers.

# Media Organizer a.0.4.1 - Alpha (compatibility wire 0.4.1-alpha.1)

2026-10-13 (America/New_York)

## Bug fixes

Help now shows Media Organizer's own About information and What's New.

Setup no longer offers Generation or Training controls that are unavailable in
Media Organizer. AI tagging, descriptions, memory settings, and Dataset
preparation remain available.

# Media Organizer a.0.4.0 - Alpha source candidate (compatibility wire 0.4.0-alpha.1)

2026-10-12 (America/New_York)

## New features

From Library or Dataset, choose **Knowledge > Tag Encyclopedia**, then select an
approved published snapshot. Choose a Tag and **Find Examples** to review matching
images from your currently included libraries. Select an example and choose
**Open in Dataset**; your images remain local and are not added to the catalog.

The existing catalog reader and native Tag identity checks are retained. A snapshot
that does not match the connected native knowledge cannot supply usable examples.
No library is scanned or connected just by starting Organizer.

## Bug fixes

Closing waits for original example-query workers and local thumbnail workers to
finish. Choosing another Tag while closing cannot start fresh example work. If
another workspace refuses Close, the connection remains available for an explicit
retry. Local corrections, Tag ordering and public catalog data stay unchanged.

## Candidate limits

Normal native entry, visible Dataset return, close/reopen and clean-package
acceptance are pending. No new package has been produced or published. Existing
archives retain their original identities. Generation and Training execution
remain unavailable; no model, snapshot or personal image is bundled by this change.

# Media Organizer a.0.3.1 - Alpha

2026-10-11 (America/New_York)

## Bug fixes

The public portable application excludes maintainer-only future-default teaching
and the private development inbox. Your local Knowledge editing, shipped-value
restoration and reviewed prompt authoring remain available. Startup recovery
assistance still lets you copy its diagnostic and close without changing recovery
records or backups.

## Available workflow and limits

Use Library, Dataset, Ingest and Setup in a separate local Organizer profile.
From an inspected Dataset image, choose **Image Actions > Suggest Prompt from
Image**, review saved text, choose writing guidance, then copy prompts or export
a new text file. Guides work without an installed checkpoint; no model is bundled.

Generation and Training execution remain unavailable. Drafts last only for the
open dialog session, and writing advice does not prove model support or output
quality. This unsigned, unpublished candidate has not yet passed ordinary desktop
interaction or clean-machine acceptance.

# Media Organizer a.0.3.0 - Alpha

2026-10-11 (America/New_York)

## New features

From an inspected Dataset image, choose **Image Actions > Suggest Prompt from Image** to create an editable prompt. Review saved image text or deliberately request local suggestions, choose model writing guidance, then copy positive or negative text or export a new plain-text file.

Writing guides work without an installed checkpoint. Switching guides preserves your edits without analysing the image again. Saved generation records stay read-only, and model or adapter uncertainties remain visible. Writing advice does not establish execution support or image quality.

## Bug fixes

Return and Enter while choosing a writing guide no longer start image analysis unexpectedly.

Prompt edits and pending text reviews remain available when you cancel closing. Drafts exist only while the dialog is open; copy or export what you need before discarding the session. Plain-text export transfers prompts, not their complete analysis history. Generation and Training execution remain unavailable.
