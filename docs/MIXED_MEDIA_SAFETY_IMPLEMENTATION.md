# Mixed-media safety implementation

Product fit: make unexpected media visible in Ingest and Dataset, admit only
validated still images to image intake, and preserve exact media families and
source-video split isolation. Reuse the typed video player, verified transfer,
recycle recovery and frozen training plan services. No automatic relocation,
image-to-video flattening, knowledge confirmation or video-training capability.

Owners: UX-01 for visible library review, VID-02 for temporal family/split safety,
TRN-01 for existing frozen image candidate contracts. Coordinated with Generation
(no temporal interface changes) and Training (synthetic sibling-frame proof/fix).

## Change-to-check map

- `core/media_inventory.py`, `core/ingest_import.py`: bounded signature/header
  classification and full bounded still decode at admission; synthetic mixed
  types, incorrect extensions, animations, partial/unregistered clips and cancellation.
- Shared Qt media review and Ingest/Dataset launchers: Images/Videos/All/issues,
  paged rows, explicit library scope, compatible video handoff, cancellation and
  parent shutdown; focused Qt tests and inspected light/dark 1080p captures.
- `core/recycle_bin.py`: worker-owned conservative orphan decisions and exact
  media-family recycle/restore/interruption tests using shared transfer service.
- Training candidate/analysis owners: Training task reproduces distinct-hash
  sibling leakage and checks deterministic transitive grouping and frozen plans.

Additional gates: recovery tests for family decisions; shell smoke for navigation;
navigation map validation for new entry points. No live libraries or Local Only
data, native training/generation, downloads, packaging or release gates invoked.

## Verification and review

The closest mature workflow is the existing video receipt/lineage dialog. The
shared inventory reuses its protected player, background admission and safe
shutdown, while keeping still-image selections in the original page unchanged.
One **View → Review Media…** command replaces Ingest's older Videos catalog
launcher and is also available from Dataset. Generated video transfer review
continues through its exact receipt-driven transaction.

Inspection retains at most 10,000 media rows and visits at most 100,000 directory
entries, with 100 visible rows per page. A partial inspection is explicit and
**Choose Subfolder…** provides a narrower scope. Recovery folders and redirected
paths are excluded; online-only content is held without hydration. Image intake
decodes and verifies one still, bounded to 64 MiB encoded / 32 megapixels, both
at preview and before transfer. Inspection-limit results remain blocked with
an explanation. Classification is not a successful full-video decode or knowledge
review. AVIF/HEIF, animation, mismatches, unreadable/missing and unregistered clips
remain visible without automatic conversion, relocation or deletion.

The recovery worker reproduced ambiguous video-stem and incomplete-inventory
orphan cases. Those are now non-actionable. Synthetic complete-family transfers
keep same-stem image and video families independent; missing companions block
video movement, and interrupted copy/removal, rollback and recycle reconciliation
preserve byte-exact recovery.

Training reproduced 12 distinct-hash frames from one clip becoming 12 independent
split groups (`.tmp/training-video-split-reproduction.xml`). Canonical
`DerivedFrameReference` now must match the current frame hash and declared source.
Malformed/stale declared lineage blocks recommendation. The existing temporal
union helper joins source-video and exact-byte links transitively. Explicit user
overrides remain possible with a leakage warning; missing lineage never proves
independent evaluation quality. No source-video file is reread.

Candidate schema 6 freezes the canonical frame reference and validates saved
group components/evidence. Versions 1–5 stay readable without rewriting their
saved roles. Rebuilding can disclose changed lineage; packages accept validated
schema 6 through the existing snapshot/stale guards. Other derivative relationships
remain unchecked. No native training or video-training capability was added.

Focused evidence includes 146 Training candidate/draft/package/UI checks
(`.tmp/training-video-final-03.xml`), 64 recycle/transfer/recycle-UI checks, and
107 connected media/intake/shell/video-handoff checks (`.tmp/mixed-media-final.xml`).
The final admission-order hardening then passed 58 media/intake/planner checks:
invalid media never reaches full hashing or transfer planning.
These are affected-boundary results, not a full-suite claim. The planner's broad
267-module buckets and full-checkpoint marker were reviewed; this reversible
source milestone is not a release checkpoint. Recovery and schema compatibility
were exercised directly; no runtime adapter or migration execution changed.

An earlier combined Qt process aborted in Review page construction. The shell
suite passed separately (15), and the media-dialog-to-shell sequence passed (20).
The Add Images dialog test now uses the shared owned Qt lifecycle fixture;
the final combined 107-test process passed after this change. No native crash
root cause is claimed beyond the observed lifecycle isolation and passing sequence.

Nine synthetic 1080p shell captures reported zero layout issues at
`.tmp/mixed-media-20260917/smoke/report.json`. Training retains four inspected
light/dark normal/override views at `.tmp/training-video-visual-01/report.json`
(logical 1440×931 / 1440×900, within 1080p). Eight final media views pass with
stable source identity and no layout issues at
`.tmp/ui-review/mixed-media-20260917-final-02/report.json` (1500×900). Inspected
registered timing/lineage, unregistered/attention and empty views in both themes.
Owned documentation passes structural audit without broken links or duplicate
paragraphs. Navigation validation passes five references / 473 unique targets
after the concurrent shared Help dependency commit. Only the local dialog Help
hook is included here; the Help task retains its shared page/content ownership.

## Source-export follow-up

Source-export follow-up: Generation identified that the five new media runtime,
test and visual-tool files were absent from the exact public-source allowlist.
A focused regression reproduced all five omissions; their explicit entries are
now registered without widening private documentation/data export. This changes
source registration only, not release qualification or publication. Help owns
its separate module/tool entries; Generation retains its qualifier entries.
Verification: 13 media/public-source guard checks pass, along with the ledger
documentation audit and scoped diff check. No application behavior changed;
the existing UI, Training and recovery evidence remains applicable.

## Best steps for testing

1. In Ingest and Dataset, open **View → Review Media…**. Choose a library or
   subfolder, switch Images/Videos/Needs attention, and open a registered clip.
   Counts remain visible, unexpected files explain their next step, and closing
   returns to the original image selection. Cancel a larger inspection and retry.
2. Try adding a test folder containing a normal still, a video renamed `.png`,
   and an animated image. Only the valid still should be eligible; files remain
   untouched until an explicit ready-image transfer.
3. Extract several frames from one verified clip, build training data, and inspect
   **Dataset Evidence**. They should share a source-video group after save/reopen
   and packaging. A deliberate conflicting role override should show a warning.

Only normal-app usability/subjective acceptance remains a user boundary. No live
libraries, private content, downloads, model runs, publication or release was used.
