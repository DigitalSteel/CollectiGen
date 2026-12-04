# Duplicate finding and safe resolution

This is the implementation and authority contract for roadmap items `DUP-01` and `DUP-02`.
The canonical status and priority remain in [ROADMAP.md](ROADMAP.md). Shared
interaction, data, performance, offline, and recovery requirements remain in
[UI_AND_DATA_DESIGN.md](UI_AND_DATA_DESIGN.md),
[KNOWLEDGE_ARCHITECTURE.md](KNOWLEDGE_ARCHITECTURE.md),
[ARCHITECTURE.md](ARCHITECTURE.md), and
[RECYCLE_AND_ORPHAN_RECOVERY.md](RECYCLE_AND_ORPHAN_RECOVERY.md).

## Product boundary

**Dataset > Organize > Find Duplicates…** owns the
cross-library workflow. The selected-image menu also opens it with the current
selection as its initial scope. A search can use:

- the current Dataset search and filters;
- the selected Dataset images;
- all included named libraries or one named library;
- one reviewed Tag across included libraries;
- Ingest; or
- one explicitly chosen folder.

The lower and upper similarity bounds are inclusive and remain visible. The
supported range is 70–100 percent; 95–100 percent is the default review range.
Exact matches are always included even when the visual upper bound is below
100, because exactness is established independently from the perceptual score.
The conservative 95 percent default reduces unrelated visual candidates and
comparison work; users can lower it deliberately when seeking broader variants.

The result is evidence, never authority to remove or rewrite an image. It may
help the user choose a reference, open the universal editor, enter the existing
Dataset organization workflow, keep both images, record a reviewed-distinct
pair, or move explicitly selected non-reference families through the existing
Recycle Bin preview. Permanent deletion exists only in Recycle Bin review.

## Three distinct relation classes

The UI never describes a perceptual candidate as an exact duplicate.

| Class | Test | Meaning |
| --- | --- | --- |
| Byte-identical | SHA-256 of the complete file bytes is equal | The containers and all stored data are identical. |
| Decoded pixels identical | Width, height, and orientation-normalized RGBA pixel SHA-256 are equal | The visible raster is exact after EXIF orientation, while the container, encoding, or Metadata may differ. |
| Visually similar candidate | Best 256-bit perceptual comparison falls inside the requested inclusive range | The images need review; resize, recompression, rotation, center crop, watermark, color, or generated variation may be involved. |

Perceptual fingerprints are 16×16 difference hashes over the full frame and
center 90, 75, and 60 percent crops. Each feature is canonicalized across 0,
90, 180, and 270 degree rotations. Algorithm v2 performs one high-quality resize
per crop and rotates only the resulting 17×17 grayscale grid. A deterministic
multi-band locality index routes visual candidates when two bands corroborate;
packed 32-bit adjacency arrays keep that index bounded without millions of
Python container objects. This is a deterministic candidate heuristic, not an
exhaustive proof that every possible visual perturbation will be returned. Every
routed candidate still receives the complete 256-bit comparison across all
stored features, and the displayed evidence names the best compared regions and
exact number of differing bits. Byte and decoded-pixel exactness remain
independent exhaustive hash groupings. Candidate relations are capped at
100,000 and a truncated search is labelled rather than silently presented as
complete.

Animated images, video formats, damaged decodes, and unsupported entries are
excluded with a per-file reason. An exact file hash does not override an
unsupported or unsafe decode.

## Rebuildable local index

`core/duplicate_finder.py` owns a per-machine SQLite cache at
`CACHE_DIR/duplicate_fingerprints.sqlite3`. It is not Image Knowledge and is
never written beside an image library. Stable source identity plus relative
path identifies each row. The cache stores:

- size, modified/created nanoseconds, and three bounded content samples;
- complete byte SHA-256 and decoded-pixel SHA-256;
- perceptual features, dimensions, format, and source labels; and
- explicit decode/exclusion state and algorithm version.

An unchanged signature reuses its row. A new or changed file recomputes its
fingerprints, while a removed file retires only its cache row. Current rows are
loaded in bounded bulk queries instead of one SQLite round trip per image, and
new fingerprints commit in batches of at most 128. Cooperative cancellation
commits the completed partial batch before returning, so the next run resumes;
an abrupt process stop can require recomputing at most the current uncommitted
batch. The cache remains rebuildable and never changes authority. A schema or
algorithm change invalidates rebuildable data. A damaged SQLite database is
recreated without touching images, sidecars, TXT, Metadata, or reviewed
decisions.

Scope enumeration, folder walking, identity construction, fingerprinting, and
visual grouping all run inside the coordinated background task rather than on
the Qt thread. Scope preparation reuses one captured library-registry snapshot.
Changed-image fingerprinting uses a bounded executor: no more than four workers
and, when CPU count is known, at least one detected CPU is left available for
the interface. Pillow decoding, resizing, hashing, and file reads can therefore
overlap across cores; SQLite reads, writes, and commits remain serialized on the
owning scan worker. The progress surface identifies scope preparation,
fingerprinting with its worker count, and visual comparison, and cancellation
is checked throughout all three phases, including each MiB of a large full-byte
hash. Exact/visual relations are assembled into result groups in one pass, so a
large number of exact families does not rescan every relation for every group.

An unavailable shared-drive image may retain its last saved fingerprint for
clearly labelled browsing. It is marked stale, cannot support a new reviewed
decision or Recycle action, and must be revalidated after the source returns.
Other readable libraries continue. The whole workflow is local and has no
network dependency.

## Reviewed-distinct decisions

**Keep Both / Mark Distinct** stores a durable reviewed decision in
`duplicate-decisions.json`. Unlike fingerprints, this is user authority and is
not discarded during an index rebuild. The pair key binds both stable source
identities and both current byte/pixel digests, so changing either file makes
the old decision inapplicable rather than hiding a new result.

The write uses atomic replacement, fsync, a previous-file backup, semantic
read-back, and unknown-field preservation. **Distinct History…** lists every
durable decision and lets the user remove one selected mark after reviewing its
pair. A reviewed pair remains visibly labelled when both images still belong to
a larger transitive set; the decision suppresses only that exact current pair
and cannot conceal other valid relations.

Confirmation opens before storage validation. After acceptance, the shared
background coordinator checks both current-content signatures concurrently,
then performs the atomic decision transaction and complete result regroup away
from the Qt thread with visible phase status. A changed or unavailable file
still fails before a new decision is written. Removing a reviewed mark from
history persists atomically and regroups through the same non-blocking boundary.
In-process decision readers and writers are coordinated through serialized
writes and an immutable published-key snapshot, so multiple open review surfaces
cannot race the authority file or wait on its fsync for a membership lookup.
Full-resolution comparison previews use generation-guarded background decodes,
so refreshing or advancing result sets never reads those source images on the
interface thread; content-safety protection is applied when each current preview
arrives.

## Comparison, recommendation, and safe actions

Each result Set is exactly one relationship between two images. A compact Set
list shows the two protected thumbnails; selecting it opens those same images
once in the side-by-side review. Exactness or visual similarity appears above
the pair. Linked zoom and pan plus explicit fit/zoom controls remain in the
comparison. **Show Details** opens aligned per-image lists for dimensions,
format and byte size, modified date, source and location, Image Knowledge
completeness, Metadata/provenance, and derivative summary.

Protective content settings apply to cards and side-by-side previews. A single
pair-level **Reveal Temporarily** action reveals both protected comparison
previews, can restore both protections, and resets both before feedback capture
or when the compared images change. Per-image protection status and accessible
descriptions remain visible because the two images can have different ratings.

Both images start on **Keep**. The user may change one image to **Recycle**;
the outer review borders then show the choice in green and red independently of
the nested Image Knowledge status border and T/D coverage badge. A suggestion
may explain which kept candidate has stronger authoritative Image Knowledge or
decoded resolution, but it never changes either choice, treats age or file size
as authority, merges conflicting facts, or overwrites an original.

Recycle requires all of the following:

1. exactly one image in the current pair is explicitly set to **Recycle**;
2. the other image remains explicitly set to **Keep**;
3. current fingerprints still match; and
4. the existing `ORG-01` preview confirms every complete family member,
   collision, storage boundary, journal, recovery, and Undo consequence.

No duplicate-specific file mover or delete path exists.

## Ingest preparation preflight

**Check for Duplicates…** in the shared Ingest preparation configuration
compares the frozen selected or all-Ingest preparation scope against explicitly
included Dataset libraries, independently of the current Dataset search.
Byte-identical and decoded-pixel-identical relations are the default; visual
candidates require a separate opt-in and the displayed inclusive range.
Only incoming-versus-Dataset relations belong to this comparison. Shared
fingerprint caching, bounded comparison and reviewed-distinct decisions retain
the same ownership and stale-input rules as ordinary duplicate review.

Scope preparation, scanning and comparison run in the shared background
coordinator. Progress, cancellation, resumed fingerprint reuse, excluded or
unavailable inputs and truncated coverage remain visible. No match authorizes
skipping preparation, changing Image Knowledge or moving an image family.
Start Preparation is an explicit action after the check confirms the exact
scope; cancelling the preflight or its preparation configuration does not start
preparation or save defaults. The preflight presents scope, comparison mode,
result, fingerprint work, Dataset coverage and incomplete evidence as separate
facts instead of one long result paragraph. Full Prepare's checked Save Defaults
choice is independent of duplicate comparison, which remains run-only.
The prepared comparison can open the canonical duplicate workspace without
substituting a changed Dataset filter or selection. Review retains explicit
per-image Keep/Recycle choices, protection, content freshness and existing
recovery rules.

## Training review reuse

Training plans may reuse a bounded snapshot of already-cached fingerprints only
when an explicitly mapped source identity, current algorithm and full byte hash
match the freshly inspected candidate. Missing, changed, damaged and unsupported
cache rows remain unavailable evidence; an empty result does not prove visual
independence. Planning must not initialize, repair or write the cache.

Persist only source-neutral candidate identities, hashes, exact relation class,
comparison range, coverage, bounds and current-content reviewed-distinct labels.
Pixel equality and perceptual similarity remain separate review cautions. The
existing byte-based split rule remains unchanged; Keep Both is not a training
inclusion or split decision. A deliberate comparison handoff freezes the exact
training scope in the canonical protected Duplicate Review, then revalidates
the returning plan without substituting the current Dataset search or selection.

## Research evidence

The implemented boundary adapts documented digiKam behavior without importing
digiKam authority assumptions:

- [Similarity View](https://docs.digikam.org/en/left_sidebar/similarity_view.html)
  documents fingerprint-backed similarity search, album/tag scope restriction,
  grouped reference selection, and selectable reference preferences.
- [Rebuild Fingerprints](https://docs.digikam.org/en/maintenance_tools/maintenance_fingerprints.html)
  documents background fingerprint maintenance and incremental handling of
  missing signatures.
- [Database introduction](https://docs.digikam.org/en/getting_started/database_intro.html)
  documents the separate similarity database role.
- [Miscellaneous settings](https://docs.digikam.org/en/setup_application/miscs_settings.html)
  documents percentage similarity ranges and configurable lower thresholds.

CollectiGen deliberately retains stronger `DATA-01`, `OFF-01`, `PERF-03`,
Image Knowledge, derivative, stale-input, and `ORG-01` recovery boundaries.

## Verification record

The automated matrix covers byte copies, Metadata-only pixel matches, alternate
lossless encodes, resize, rotation, crop, watermark, color variation, unrelated
false positives, near-identical generated variants, inclusive thresholds,
animation/video and damaged-image exclusions, inaccessible/read-only files,
cancellation, same-size/same-time changes, stale
shared-drive fingerprints, corrupted cache recovery, durable reviewed-distinct
recovery, explicit per-image Keep/Recycle choices, linked comparison, content
safety, two-image projection of larger connected groups, and a real Recycle Bin
family move that excludes the kept image.

`tools/Profile-DuplicateFinder.py` supplies repeatable evidence-stamped runtime
and allocation gates at the then-visible 88–100 percent range. The final
untraced 2026-08-29 10,000-file run passed with 10,000/10,000 files indexed in
39.463 seconds, 10,000/10,000 unchanged rows reused in 18.320 seconds, and one
changed plus 9,999 reused rows in 19.086 seconds. Its report is under
`logs/duplicate-final-current-10k-ordinary-20260829/`.

The exact-source allocation-traced companion passed in 163.492, 104.032, and
102.050 seconds respectively and reached 62.614 MiB peak traced Python memory.
Those traced durations are instrumentation evidence, not representative app
timings. Exact evidence was found, all records were returned, no scan issue
occurred, and the relation cap was not reached. Its report is under
`logs/duplicate-final-current-10k-traced-20260829/`.
Both reports bind application version, Git commit, relevant source fingerprint,
and profiler hash.

An equivalent untraced 2,000-image comparison isolates worker impact: one
fingerprint worker took 14.882 seconds for the cold index and four took 4.583
seconds, a 69 percent reduction. Unchanged reuse remained 1.474 versus 1.387
seconds because it validates signatures rather than decoding every image. The
final 20-test focused core/UI suite also proves off-Qt scope construction,
bounded two-to-four-thread fingerprint execution, cancellation retention, and
four-feature 10,000-record default grouping below a 12-second contract (7.76
seconds in the final run). The final affected storage, worker, preparation,
public-source, and public-documentation batch passes 177 tests. Two focused
supported-1080p duplicate-review captures report zero layout issues.

### C4 alpha usability additions

Ingest preparation creates missing duplicate fingerprints by default, with a
remembered opt-out. This bounded incoming-only cache step uses the same identities,
algorithm freshness and cancellation retention as duplicate finding; it never
compares libraries or changes Image Knowledge. It runs off Qt before preparation
writes, reports indexed/reused/held counts, and prevents preparation from starting
if cancelled. A fingerprint-only run need not create a knowledge transaction.

The Ingest gallery also exposes a Check for Duplicates submenu for the current
image or explicit selected set. Its standalone options default to exact matching;
visual similarity remains opt-in. It reuses the same included-library scope,
comparison summary and canonical review but offers Close instead of continuation
to preparation. Gallery rendering never starts a duplicate scan.

C4's final affected checkpoint passes 31 duplicate core/fingerprint tests and
69 integrated duplicate/preparation UI tests. The latter includes selected/all
scope, explicit included libraries, cancellation/resume, job joining, stale
inventories, zero coverage, review authority and standalone gallery routing.
Five synthetic supported-1080p preflight states have zero layout issues. On
2026-09-11, the user reported that the consolidated packaged Ingest journey
looked good in testing, completing C4's product-review boundary. The older
DUP-01 scale evidence above is historical and is not relabelled as a fresh C4
scale run.

The unsigned `0.98.0-alpha.1` package was built from source checkpoint
`e441dd229670c56bd8e952dd78ef1c9281e3ba95`. Its retained handoff is
`dist/candidates/v0.98.0-alpha.1/e441dd22/`, including TESTING and BUILD-EVIDENCE.
Exact public-source privacy/inventory, compiled defaults, pinned runtime and
independent extracted-package checks pass. A synthetic-profile offscreen window
check passes on the same host from a path containing spaces and Unicode. The
separately accepted packaged user journey closes C4; this evidence does not
establish clean-Windows or full-suite release qualification.

### Cached Ingest candidate badges

`DUP-03` projects only a completed, current duplicate report into a bounded
session cache keyed by normalized image path. Ingest cards perform one
constant-time lookup against that projection. Card construction, navigation and
thumbnail rendering never fingerprint, compare, enumerate libraries or start a
background job.

An amber overlapping-squares symbol identifies at least one byte-identical or
decoded-pixel-identical candidate. A blue eye identifies visual candidates
only; exact evidence wins when both classes exist. The tooltip states the
candidate and relation counts, checked scope, safety-bound caution when
applicable, and that the result grants no removal authority. The projection
excludes stale report identities, replaces
checked no-match results, refreshes after reviewed-distinct changes and is
retired for the prior Ingest inventory whenever Scan Again begins. It is
intentionally session-only: persistent fingerprints do not become a displayed
match until a current comparison completes.

The 2026-09-12 implementation checkpoint passes 118 focused duplicate, Ingest,
shared-card, overlay, accessibility, performance, training-handoff and
gallery-projection tests. Dark-theme offscreen captures cover exact and visual
Ingest states beside the existing T/D badge and the two-image review with its
choices and expanded details inside the supported 1080p workspace. The five-view
preparation-impact visual gate also passes with zero reported issues.

On 2026-09-13, the user confirmed that the revised two-image duplicate review
and Ingest duplicate badges both worked correctly in the normal app, satisfying
the final `DUP-03` acceptance boundary. Current synthetic checks pass 35 duplicate
core/preflight tests, 11 duplicate-review UI tests and 12 preflight UI tests.
The badge and pair-review implementation remains unchanged from `7672b0ab`,
so its focused visual evidence is retained. This closure changes documentation
only; the earlier C4 package does not contain this later implementation, and
no new package or release qualification is claimed.

### Pair review and remembered results

The review workspace presents every discovered relation as one two-image Set.
Connected discovery groups may contain more than two images internally, but the
user never makes an ambiguous group-wide decision. The Set list uses a compact
side-by-side thumbnail preview, while the selected Set shows each image once in
the linked zoom/pan comparison. Exactness or visual similarity is stated above
that pair instead of occupying separate table columns.

Each displayed image starts on **Keep**. Selecting **Recycle** changes its outer
review border to red while retained images stay green; the inner T/D badge keeps
saved Tag and Description coverage visible. With both images on Keep, the one
primary action is **Mark Distinct**. With one image on Recycle, it becomes
**Review Recycle Plan…** and retains the existing journal, preview and recovery
boundary. Edit, organize, open and copy-path commands live on the image context
menu. Expanded evidence is a matched pair of readable detail lists below the
corresponding images rather than a horizontally scrolling evidence table.

Reviewed-distinct decisions are available through **Distinct History…**, which
lists every durable pair and allows a selected mark to be removed without
changing either image or Image Knowledge. The latest completed report is also
kept in a bounded app-session cache. Reopening the same exact scope restores its
results and chosen similarity range; the status identifies them as session
results and asks for a refresh after external file changes. No full report is
persisted across application restarts, and fingerprint persistence alone never
creates a displayed match.
