# Guided tag review contract

**Roadmap owner:** `REV-03`

**Related contracts:** [`UI_AND_DATA_DESIGN.md`](UI_AND_DATA_DESIGN.md),
[`KNOWLEDGE_ARCHITECTURE.md`](KNOWLEDGE_ARCHITECTURE.md), and
[`CHARACTER_ORIGIN_RELATIONSHIPS.md`](CHARACTER_ORIGIN_RELATIONSHIPS.md)

This contract defines the reusable Review Center workflow for filling one missing
Image Knowledge topic across a bounded image queue. It does not create a second
tag editor, character database, review authority, or priority list.

## User decision and authority

The user chooses one topic and one image-level outcome at a time. The initial
topics are Character Identity, Species, Subject Count / Type, Clothing / Outfit,
Action / Pose, and Scene / Location. Visual Style is an optional queue and never
reduces Image Knowledge completeness merely because it is unknown.

Each queue item distinguishes these outcomes:

- Add one existing stable System Knowledge SDXL Tag or assign one reviewed
  character/outfit record.
- Confirm that no value in the selected topic applies to this image.
- Reject one exact proposed finding for this image.
- Defer the topic for this image.
- Open the universal image-data editor without inventing a decision.

A topic-level absence and an exact candidate rejection are deliberately different
assertions. **No Applicable Value** records a reviewed topic absence under the
image's guided-review provenance. **Reject Proposed** records only the chosen
candidate in the existing per-image rejection path and retains its raw evidence.
Neither action creates a reusable rule. An ignored or rejected candidate can
never become a broad absence assertion, and a broad absence never silently
marks each candidate ignored.

## Topic scope and character ownership

Tag choices are stable System Knowledge IDs whose effective category path falls
inside the selected topic. Search is alias-aware, discloses exact matching and
shown counts, and renders at most 100 result rows. Topic roots include descendant
categories, so Clothing includes its reviewed subcategories and Scene / Location
includes both scene and location knowledge.

Character review reuses the indexed `AUT-02` identity evidence and the existing
Character database. Results show **Character Source**, retain compatible
`series_id` identity internally, and do not infer originality from pixels. The
explicit non-known choices are **Original / generated character**, **Generic
unnamed character**, and **Unidentified character**. Known characters may be
added beside existing assignments rather than replacing them. Reusable outfit
selection requires an explicit wearer slot or a deliberate new generic/known
character assignment. An outfit's associated character IDs describe its
native/default relationship, not who is allowed to wear it: Guided Review may
assign a character-associated outfit to another image character, while an outfit
with no associated characters is labelled **Generic outfit**. The saved
image-level wearer remains separate from that reusable association; an unclear
multi-subject wearer is refused and handed to the universal editor.

This workflow does not resolve the broader default/alias/outfit audit in
`BUG-022`, `KM-03`, or `KM-04`. It consumes the reviewed identities and aliases
available now and leaves uncertain identity creation to that existing review
boundary.

## Queue, saving, and recovery

The queue reads authoritative `.tags.json` sidecars in a background I/O job with
determinate progress, safe cancellation, and the shared app-wide work gate.
Whole-library and current-image scopes are explicit. Deferred items stay out of
the normal queue and can be deliberately included later. The interface advances
after each saved decision, supports previous/next navigation and 500-decision
page disclosure, and provides keyboard actions for apply, absence, rejection,
defer, editor handoff, navigation, and saved-history review.

Each write verifies that the image and exact sidecar content still match the
queue fingerprint. Recovery depends on the operation path; a failed projection
must not be presented as proof that the image decision was rolled back.

### Current history-backed Review Center path

The interface reserves an exact image-history operation before saving a decision.
The service saves authoritative Image Knowledge, verifies its saved version and
sidecar read-back, then regenerates Training TXT. Once the image fact commit has
occurred, it attempts to finish that image's projection even if cancellation arrives.
Cancellation is not an automatic reversal of a saved decision.

If TXT projection fails after a verified fact save, the saved image decision and
its version IDs are retained. Training TXT is **not verified**. Open that exact
image in the universal editor before continuing. An interrupted fact save or
pending history recovery requires review of that exact image's saved history and
recovery; do not assume either success or automatic rollback.

**Review Saved Changes** opens history for the exact image and operation. It does
not immediately undo the decision. Compare the recorded Image Knowledge and use
the existing history restore/recovery workflow deliberately. Image history
restores Image Knowledge, not previous TXT bytes; do not promise TXT restoration
or a verified projection merely because history was restored. If there is no
proven saved-history route, the interface refuses restoration from an in-memory
snapshot.

### Legacy synchronous service path

Calls without a history operation retain the older shared-journal behavior:
sidecar save, TXT regeneration, read-back and before/after snapshots. A failure
inside the save/projection/journal sequence attempts to restore the previous
Image Knowledge snapshot and regenerate its TXT projection. Recovery itself can
fail and must be reported; this is not a guarantee of restoring exact prior TXT
bytes. The legacy service undo checks that the current state still matches the
journaled after-state before restoring its snapshot. This legacy route is not the
current interface's **Review Saved Changes** action.

The shared gallery supplies image rendering, content-safety behavior, viewer,
context menu, and universal-editor access. The queue holds lightweight entries,
materializes one image card, and bounds the selector rather than creating one Qt
widget per image or System Knowledge record.

## Verification boundary

Focused verification covers topic/category scoping, exact candidate rejection
versus topic absence, stable-ID tag application, stale guards, legacy journaled
undo and current history-backed retained-fact/projection-failure results,
defer/reopen, Character Source display, explicit identity roles, multiple
character assignments, outfit ownership, shared-gallery reuse, and the complete
decision language. Scale verification uses synthetic records only and must report
scan time, queued/error counts, image widgets materialized, and selector rows.
Relevant Review Center, dialog, character-editor, light/dark/high-contrast, and
supported 1080p states remain required before `REV-03` can be checked complete.
