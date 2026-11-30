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

2026-11-27 (America/New_York; not published)

- Enter or keypad Enter opens the selected Encyclopedia entry's details.
- Escape returns to the table with its selection, query, category and scroll context preserved.
- No new writer, runtime installation, catalog authority or update route is introduced.

The browser-only change is landed at b3f35ae3fbe9f96e7f34ffddccc52e3050e038fb.
Retained matching browser-module synthetic Qt evidence is reused, not a new
package, authenticated launch, installed update or rollback qualification.
Packaging, independent review and final release approval remain separate gates.

## Historical notes retained below

# Media Organizer a.0.4.5 - Alpha (compatibility wire 0.4.5-alpha.1)

2026-10-13 (America/New_York; unpublished candidate)

## Improvements

- Guided Setup opens directly with Library locations, followed by optional AI setup, Preferences and defaults, and Review and finish.
- Existing profile choices are prefilled. Model-use history stays optional on the AI page, and Preferences keeps its actions visible while detailed controls scroll.

## Fixes

- Finish saves configuration without automatically opening a library, scanning media or starting source-evidence processing.
- Saved setup resumes at the appropriate category, including older Welcome checkpoints. Existing choices remain intact when setup is paused or skipped.

The a.0.4.4 local image workflow and portable prerequisite checker are retained. Active Suite Manager settings inheritance, Manager-managed launch, automatic/in-place updates, Video/audio, model analysis and training/generation are outside this candidate's supported scope. Optional AI setup can be configured later; its presence does not establish an installed or runnable capability. This is an unpublished candidate; use copied media and a separate profile.
