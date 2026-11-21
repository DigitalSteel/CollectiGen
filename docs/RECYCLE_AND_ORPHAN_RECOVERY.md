# Recycle Bin and orphan-companion recovery

**Roadmap owner:** `ORG-01`
**Shared contracts:** `AUT-01`, `DATA-01`, `PERF-03`, `UX-01`

CollectiGen's Recycle Bin is a machine-local, app-managed recovery boundary. It
is not an image library, editing backup, Problems folder, Ingest folder, or
operating-system trash integration. Setup validates that its configured root is
available, writable, local, and not equal to or nested inside any of those
roles. Every operation checks the boundary again before changing a file.

## Recycle records and complete-family moves

**Move to Recycle Bin…** uses the existing verified-transfer engine and shared
operation journal. For an image it freezes the image plus the recognized
`.tags.json`, adjacent TXT, and XMP family, its original root and relative path,
source library identity, signatures, exact hashes, collision result, space
requirement, and same- versus cross-volume transfer mode. A same-volume move may
rename; other moves copy, read back exact bytes, and remove the source only
after verification. Stale previews, collisions, placeholders, read-only or
unavailable files, and incomplete families fail closed. Completed items in a
cancelled batch remain individually recoverable; an interrupted transfer uses
the shared startup journal recovery and exact History comparison. Transitional recycle,
restore, and routing records are reconciled against the recovered move history
and exact current paths at startup; mixed or contradictory authority remains
recovery-required rather than disappearing from review.

Each recycled family has one verified durable record with a previous-record
recovery copy. Active and recovery-required records are never pruned with
ordinary move history. The paged review table filters by filename, original
path, and recovery state without probing every displayed path. Tests exercise a
10,000-record inventory.

Dataset also offers **Move to Ingest…** through the shared mouse and keyboard
card menu and selected-image action menu. It transfers the complete family,
preserves the `.tags.json` Image Knowledge and source provenance, and requests
the Dataset refresh only for successfully moved images. Ingest and Dataset use
explicit active-image versus selected-batch labels and an exact aggregate
preview before submission.

## Review, return, and permanent deletion

The Recycle Bin review supports exact selected-row batches:

- **Restore Original Location** uses the recorded contextual move and refuses
  new or changed related files, collisions, or changed bytes.
- **Move to Ingest…** and **Move to Library…** create another verified
  no-overwrite family move from a fresh exact-file preview; the durable recycle
  record records its outside placement only after that move succeeds.
- **Permanently Delete…** is present only in Recycle Bin review. A fresh preview
  must prove that every current path remains inside the configured Recycle Bin,
  that the family exactly matches its recorded manifest, and that every hash is
  current. Recovery-required or otherwise uncertain rows disable all final
actions. The confirmation lists every exact file and hash, uses a destructive
button, and defaults and escapes to Cancel.

Native image records enter the shared **History & Versions** workspace with an
exact retained-record scope. Nothing is preselected or moved on entry. Comparison
freezes the current complete family, native identity, original and proposed
locations, and applicable privacy decision; applying uses that same preview.
Successful restores and routes record a new independently reversible operation.
Reloading allows the family to return to its exact retained Recycle slot and
later return to that recorded outside placement. Later saved data outside
Recycle travels with the complete current family; changes to retained files,
foreign replacements, newer placement operations or uncertain receipts hold.

Ordinary Recycle lifecycles and retained-copy lifecycles have distinct typed
receipts. Exact legacy active image records qualify only when their native
operation, manifest and identity agree. Unproven legacy, orphan and video
recovery remains on its existing explicit path; native errors never fall back
to it. Mixed native and legacy review selections must be reviewed separately.
The owning page refreshes only completed departure/arrival paths and waits for
native jobs to drain when closed. Purge remains a separate explicit decision,
with typed native identity retirement after the deletion commit boundary.

Recycle is a Local Only authority. Moving a family between it and a named
Network / Shared, Cloud Drive / Synced Folder, or Removable / Archive role
forces copy/read-back/remove even on one filesystem volume and requires a
separate checkbox confirming the exact paths and boundary crossing. Unsupported
future roles remain fail-closed under the named-library contract. The same rule
applies when restoring a recorded non-local origin.

Permanent deletion first renames reviewed files into an operation-specific
staging area inside the Recycle Bin. Cancellation or failure before the durable
`deletion_committed` checkpoint restores the staged files. After that checkpoint
startup recovery finishes deletion; it never rolls a committed deletion back
into a library. Changed, duplicated, external, or boundary-uncertain authority
requires attention and blocks additional deletion.

## Report-first orphan-companion audit

The audit scans only explicitly chosen or currently configured managed roots.
It is bounded, cancellable, symlink-conservative, and read-only. It reports only
adjacent `.tags.json`, TXT, and XMP companion candidates and distinguishes:

- an externally removed or moved image;
- multiple supported image formats with the same stem;
- a known unsupported image format with the same stem;
- a video with the same stem, whose image-style companions need explicit review;
- an incomplete directory inventory, which cannot establish that a companion is orphaned;
- case or Unicode-normalization differences;
- unavailable placeholder-backed content; and
- app-owned backup or recovery scope.

Only an available, writable companion with no supported or known unsupported
image or video match, after a complete directory inspection, is eligible for selection.
Exact `.mp4.video.json` companions stay outside image-orphan cleanup. Registered
video transfers retain the MP4 and temporal companion together, independently of
same-stem images and their TXT/XMP/image records. Moving selected verified orphans uses the
same Recycle Bin record, stale guard, journal, verified transfer, recovery, and
Restore path as image families. The audit itself never deletes, quarantines,
rewrites, confirms, or reclassifies Image Knowledge. Permanent deletion remains
possible only after the file has entered Recycle Bin review.

## Verification boundary

Synthetic automated coverage includes settings and overlap checks, complete
family recycle/restore/return, changed-file refusal, pre-commit purge rollback,
post-commit purge completion, corrupt-record recovery, report classifications,
scan bounds and cancellation, one-file orphan moves, and 10,000-record paging.
The focused 1080p visual gate covers the empty review, paged recovery-held
inventory, orphan report, and expanded exact-file permanent-delete preview. All
fixtures are generated under isolated test roots; no private image or Local Only
content is used.
