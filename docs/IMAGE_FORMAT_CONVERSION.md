# Preferred image formats and conversion

## Status, ownership, and product fit

Planned contract accepted on 2026-09-15; no implementation or release claim.
`EDIT-01` / C11 in [ROADMAP.md](ROADMAP.md) owns scope, dependencies, priority,
and completion. This contract adds detail without a separate backlog. The
[resolution workflow](UI_AND_DATA_DESIGN.md#resolution-suitability-and-pixel-resizing) provides a narrower PNG resize
path; it does not satisfy preferred-format selection or Prepare integration.

Product fit: let users collect mixed-format images and prepare useful versions
through the shared galleries, Prepare runner, derivative store, Metadata and
Image Knowledge services, and job coordinator, preserving original evidence,
user decisions, normal library continuity, and recoverable image families.

Reuse `AI-02`'s applicable stable derivative boundary, `AUT-05` preparation,
`AUT-06` policy ownership, `PERF-03` jobs, `DATA-01` transactions, `OFF-01`
privacy, and `IMGK-05` knowledge authority. Establish one shared conversion
adapter contract; do not create page-local converters or a second fact store.
The dependency is the qualified shared derivative/recovery boundary, not all
future AI resizing adapters. C11 retains its recorded C9/C10 sequencing.

## Preference and user choices

- **Rules & Automation → Image Format** owns the reusable preferred format,
  encoding settings, trigger permissions, and destination/recovery policy.
  Setup owns installed codec readiness and machine-local storage prerequisites.
  Existing and new profiles default to **Keep original format** with automatic
  conversion off. Changing a preference never queues a retroactive library job.
- A job can inherit the preference, keep source formats, or explicitly choose
  another qualified format. Precedence is an explicit per-job choice over the
  saved preference; compatibility and preservation guards always apply. Show
  the effective choice and its origin. Job overrides do not silently save defaults.
- Expose **Convert Image… / Convert Selected Images…** through the shared image
  context actions in Ingest and Dataset. Allow conversion without resizing,
  running AI, or changing Tags. Include already-prepared images through explicit
  selection; knowledge completeness must not hide this action.
- Offer manual-only operation, read-only suggestions, **During Prepare Images**,
  and separately enabled **Automatically after library checks**. The last two
  triggers have independent permissions and exact scope; selecting a target or
  a permissive AI confidence preset grants neither permission. Manual one-off
  conversion remains available regardless of the saved trigger settings.
- Suggestions show a combinable format filter and counted **Matches preference**,
  **Different format**, **Needs review**, or **Format unavailable** results using
  actual decoded format, not the extension alone. These are policy findings,
  separate from resolution, quality, Problems, Image Knowledge completeness,
  and training readiness. Disabled/unavailable codecs retain read-only guidance.

## Format chooser and guidance

Show **Keep original format**, a concise format list, and expandable pros/cons.
The initial conversion milestone must qualify still-image PNG, JPEG, and WebP
for explicitly documented input/output modes. Evaluate TIFF and AVIF in the
same catalog; record qualified support or a concrete unavailable reason before
enabling them. Listing a format is not a promise of executable support.

| Format / choice | Benefit to explain | Tradeoff or limit to explain |
| --- | --- | --- |
| Keep original | Avoids conversion and additional copies | May not match a later tool's accepted inputs |
| PNG | Lossless raster storage; transparency; text chunks | Photographic outputs can be larger; container support does not guarantee every consumer reads embedded fields |
| JPEG (.jpg/.jpeg) | Common photographic interchange; adjustable lossy size/quality | Usual JPEG output loses information and has no alpha; repeated encoding can add damage |
| WebP | Lossless or lossy choices, alpha, EXIF/XMP/ICC container support | Downstream tools must support the chosen variant; lossless mode alone does not prove all source properties survive |
| TIFF | Flexible high-precision and metadata-oriented interchange | Compression, color, and multi-page variants need explicit qualification; size and consumer support vary |
| AVIF | Modern compression with high-bit-depth and alpha capabilities | Codec settings, encoding cost, color handling, and intended-tool compatibility require measurement |

JPEG → PNG prevents another lossy JPEG encode; it does not restore detail lost
before conversion or guarantee a smaller file. Do not present a universal best
format or treat an extension change as image-quality improvement. Preview actual
results or label size/time estimates as estimates; no fixed savings promise.

Each catalog entry records format/variant, qualified decoder and encoder versions,
read/write availability, lossless/lossy mode, quality/compression controls,
alpha, bit depth, color/profile handling, dimension/frame limits, Metadata
families and raw-payload handling, and dated evidence for supported downstream
trainers/editors. Present simple guidance first and expert settings on demand.
Separate format-specification capability, installed codec support, and qualified
CollectiGen behavior. Reuse Setup/resource detection and model-aware guidance;
never infer trainer acceptance from browser support. Unknown compatibility is
visible and cannot silently override the preference. Resource acquisition follows
the user's setup policy; no hidden codec download during a job.

Animated/multi-frame, palette, high-precision/HDR, CMYK, camera RAW, layered or
vector inputs and other unqualified variants are inspection-only until separately
qualified. HEIF/HEIC, JPEG XL, GIF and BMP are catalog-awareness candidates, not
additional required encoders for this milestone. Unsupported cases get a specific
reason, not silent first-frame extraction, flattening, quantization, or fallback.

Guidance baseline checked 2026-09-15: the
[Mozilla format guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Image_types)
describes common format tradeoffs; the [PNG specification](https://www.w3.org/TR/png-3/),
[WebP container specification](https://developers.google.com/speed/webp/docs/riff_container),
and [AVIF specification](https://aomediacodec.github.io/av1-avif/) define container
capabilities. [ExifTool's tag documentation](https://exiftool.org/TagNames/)
and [XMP documentation](https://www.exiftool.org/TagNames/XMP.html) distinguish
readable/writable fields. These sources inform the catalog, not runtime qualification.

## Preservation and preview contract

Outcome-based guidance is defined in [recommendations by outcome](#recommendations-by-outcome)
and must use these preservation limits when ranking options.

- Preserve the exact original and its owned companions by default. Conversion
  creates a new identified derivative linked to its parent, recipe, codec/version,
  settings, timestamps, and verification receipt. No source replacement, deletion,
  or recycling is implied by conversion, preference, or an automation trigger.
  Any later replacement uses the existing EDIT-01 protected backup/restore gate.
- Freeze and preserve complete authoritative `.tags.json`, unknown schema fields,
  confirmed-present/absent Tags, Descriptions, relationships, ratings, evidence,
  rejected/pending decisions, export settings, and exact owned TXT/sidecar content.
  Do not rebuild Image Knowledge from the smaller embedded tag backup or training
  caption. Do not attach companions by ambiguous basename matches.
- Inventory source Metadata by family/key and duplicate occurrence, including
  EXIF/IPTC/XMP, ICC, dates, comments, generator parameters/prompts/workflows, and
  unknown textual/binary fields. Keep their exact original evidence recoverable.
  Map supported fields without silent truncation, deduplication, or normalization.
  Retain unsupported or unsafe-to-copy payloads in the protected original and
  linked lossless companion evidence. Recoverable does not mean embedded.
- Show a preservation report with **Embedded and verified**, **Preserved in linked
  records/original**, **Updated for this derivative**, and **Cannot preserve**.
  Full preservation may be claimed only for the verified complete family. If the
  requested preservation cannot be met, hold the item; there is no silent-loss
  success mode. A portable handoff reports which companions/original must travel
  with the output; copying the raster alone must not claim to carry everything.
- Keep source generator dimensions, format, raw evidence and provenance immutable;
  derive current file identity/dimensions/format separately. Apply orientation
  coherently to pixels and display Metadata so it is not applied twice. Never
  relabel source-specific evidence or signatures as newly valid for the derivative.
  Exact original file timestamps are recorded separately from new-file timestamps.
- Preview alpha/color/profile/bit-depth consequences independently of Metadata
  retention. Require explicit per-job choices for supported lossy encoding or
  flattening/color changes, including a chosen alpha-compositing background.
  Automation may use only a saved, qualified exact policy for such consequences;
  any unanticipated consequence remains review. Original retention alone does
  not make altered pixels lossless or a stale observation current.
- Preserve valid confirmed knowledge for format-only changes. Qualify propagation
  against actual pixel/color changes; retain incompatible observations as linked
  source evidence, mark affected derived results stale, and route uncertain
  content-impact decisions to review. No fact becomes confirmed through conversion.

Preview exact source/target formats and dimensions, encoding mode/settings,
affected count, representative comparisons, preservation outcomes, destination,
collisions, additional disk/backup space, recovery and estimated time. Keep the
format-only path dimension-preserving apart from explicit orientation handling.
Use bounded, cancellable background work and the supported 1080p shared surfaces.

## Recommendations by outcome

Offer **Recommend for my goal…** beside the format chooser. Ask for the intended
outcome and, when material, the destination tool/model or recipient requirements;
reuse known job context rather than making users repeat it. Show a recommended
format/variant and settings, a short **Why this fits**, relevant disadvantages,
and one useful alternative. Also explain **Keep original** when conversion has
no benefit. A recommendation is advisory, distinct from a saved preference and
from permission to convert. Offer **Use for this job** and a separate explicit
**Save as my preference** action; neither implicitly enables automatic triggers.

The following are proposed product defaults to qualify against the actual input
and destination, not universal rankings or claims of current executable support:

| Outcome | Recommendation logic | Required qualification / explanation |
| --- | --- | --- |
| Preserve originals and all information | Keep original plus the complete Image Knowledge/companion family; offer a lossless working derivative only when useful | No single converted format replaces exact source evidence; explain recoverable versus embedded preservation |
| Continue editing without added compression loss | Prefer a compatible lossless PNG working copy for qualified modes; consider qualified lossless TIFF when the editor requires precision or features PNG cannot carry | Preserve alpha, bit depth and color; changing an already-lossy source cannot recover detail |
| Prepare for a particular training model/tool | Use that exact supported trainer/loader recipe; keep compatible originals when its contract permits, otherwise suggest its qualified output format | Reuse MOD-02 and training-preflight evidence; do not universally force PNG/JPEG or equate format compliance with dataset quality |
| Share with a known app, website or recipient | Start from that destination's accepted formats, alpha, dimension and file-size limits; propose qualified JPEG for opaque photographic interchange or PNG where lossless/alpha needs warrant | Prefer measured compatibility over general popularity; compare qualified WebP/AVIF only when the destination accepts the chosen variant |
| Reduce storage or transfer size | Compare qualified lossless output first; offer explicitly lossy JPEG/WebP/AVIF alternatives only when the user accepts the quality tradeoff | Show measured sample bytes and visual comparison or honest estimates; account for retained originals, backups and sidecars in net disk use |
| Preserve transparency | Rank only qualified alpha-preserving variants such as PNG or WebP; retain the original when conversion adds no benefit | Exclude JPEG unless the user explicitly switches to a flattening outcome and chooses the background |

Apply hard constraints before ranking: destination codec support, transparency,
precision/color, animation/frame needs, source Metadata preservation, loss budget,
space and installed readiness. Preserve expert overrides within those constraints.
When constraints conflict, show **No compatible recommendation** with the exact
reason and a keep-original/review route; never silently downgrade or convert.
If the goal, destination or compatibility is unknown, give conditional alternatives
and state the missing fact instead of inventing one best format.

Recommendations work offline from dated/versioned local catalog and adapter
evidence. Reuse Setup capabilities for encoding-cost guidance and report what is
measured versus estimated. Optional sample comparisons operate only on the
explicitly scoped inputs, preserve originals, are bounded/cancellable, and do not
silently enqueue conversion. Record goal, constraints, recipe/catalog version,
codec versions and reasoning in the job preview/receipt. A changed goal, codec,
destination or policy invalidates a stale recommendation before execution.

Format suitability is not image quality, Image Knowledge completeness, or a
promise of training/generation quality. A storage-saving derivative may consume
more total disk while originals are retained; any source cleanup remains a
separate explicitly reviewed lifecycle action. Automated conversion uses the
user's saved deterministic recipe and limits, never an unreviewed dynamically
changing recommendation or internet response.

## Prepare, automation, and library continuity

Prepare uses one frozen scope and recipe: read original evidence, complete chosen
knowledge preparation under its existing authority, then convert using the latest
verified Image Knowledge snapshot. Freeze source pixels and companion identities
again before publication; a competing edit invalidates the conversion preview.
If resize and conversion are both requested, plan their order together and encode
the final format once where supported, retaining intermediate operation provenance.
Unsupported combinations stay reviewable; conversion cannot silently enable resize
or make a second lossy pass. Later generation/export-specific formats remain scoped
to those jobs and never silently change the collection preference or master image.

Report preparation and conversion outcomes separately. Conversion failure leaves
successful knowledge preparation intact and keeps conversion retryable; completed
conversion does not mean reviewed knowledge or training readiness. Show the exact
source/result that subsequent actions use. A derivative returns through normal
verified inventory/search/gallery and selected-job handoff while existing source
memberships, saved selections, concept groups, and training/generation plans keep
their source identities unless a separate explicit replacement is reviewed.
Protected backup storage never becomes an active library. Automatic registration
or transfer of results needs a saved destination policy and the normal transfer
guards; otherwise results await the contextual Ingest handoff.

Same-format matches are no-ops, including .jpg/.jpeg aliases; re-encoding requires
an explicit action. Fingerprints include source and complete family identity,
target variant, codec/revision, settings, combined operations and policy version.
Reuse only verified matching results; changed knowledge requires reconciliation
of linked records without needless pixel re-encoding. Never recursively convert
generated derivatives or bounce between conflicting format/resize policies.
Changing defaults does not retarget a running job. Undo/restart and event replay
must not silently resubmit undone work or duplicate a completed result.

Publish each image family atomically through existing journal/staging/read-back
and collision guards. Validate write ownership, privacy zone, space, stale state,
and destination safety before writes and publication. Preserve durable completed
items on cancellation; expose retry/rollback for unfinished items. Undo affects
only this job's unchanged outputs/records and never overwrites later user edits.
Local Only execution retains its existing application privacy boundary; developer
verification uses synthetic fixtures and grants no access to Local Only content.

## Required evidence and consolidated review

Deliver manual selected-image/batch conversion and recovery before Prepare
integration, then enable suggestions and separately opted-in automatic triggers
only after the applicable manual and interruption gates pass. This is one coherent
C11 review milestone, not a claim that intermediate slices complete EDIT-01.

The completion evidence must cover:

- Qualified input/output pairs and variants, including JPEG → PNG without resize,
  PNG → JPEG with an explicit alpha decision, lossless/lossy WebP, same-format
  no-op, mismatched extension, unsupported variants, and missing/damaged codecs.
- Independent decoded-pixel comparisons for claimed lossless transformations;
  orientation, alpha, ICC, bit depth and frame-count checks. Lossy checks use
  recorded settings and the applicable declared quality bounds, not byte equality.
- Exact Unicode and duplicate/unknown Metadata payload recovery, conflicting
  fields, absent/malformed/ambiguous companions, complete Image Knowledge/TXT
  preservation, and correct source/result identity with no promoted evidence.
- Read-back with the writer and an independent reader where supported, reopened
  CollectiGen knowledge, standalone-output versus complete-family portability,
  and actual downstream-tool acceptance for every advertised compatibility claim.
- Collision/shared-name and cross-volume cases, full/read-only/unavailable storage,
  stale pixels/knowledge/destination/policy, cancellation at write boundaries,
  crash/restart, partial failures, restore/Undo, and preservation of later edits.
- Prepare choices, already-complete selection, independent automation defaults,
  exact scoped exceptions, combined resize/conversion, codec/settings changes,
  event replay, preference changes, unchanged reruns and no derivative loops.
- Outcome recommendations across opaque/alpha, precision/color, already-compatible
  inputs, trainer-specific acceptance, recipient limits, lossless/lossy consent,
  total disk accounting, offline/stale/missing evidence and conflicting constraints;
  manual overrides, use-once/save-default separation, and no implicit automation.
- Synthetic 10,000-image incremental inspection/no-op planning, bounded conversion
  memory/concurrency, responsive progress/cancellation, keyboard/accessibility,
  representative supported-1080p previews/results, and normal inventory handoff.

One consolidated user review covers choosing a goal and comparing explained
recommendations, choosing a format from its explanations,
manual mixed-batch conversion, Prepare integration, opted-in automation with held
exceptions, Tags/Metadata visibility, and Undo/restore. Record unsupported formats
and downstream limits plainly; EDIT-01 stays incomplete until its full acceptance
criteria and required review pass.
