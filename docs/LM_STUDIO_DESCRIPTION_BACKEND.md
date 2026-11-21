# LM Studio image preparation and result adapter

2026-11-15. AI-05L planning outcome; AI-05L1 implements the bounded source adapter.
Base: public `12acc83b8eaf1c2cf53e962f146cdedf08b3d049`. No application, user image,
profile, model or live server is accessed by this planning work.

Product fit: feed attributable local descriptions into the existing reviewed AI
data contract, preserving original pixels, generator evidence and user decisions.

## Existing owners and reuse decision

- `core/training_source_io.py::read_stable_training_source` supplies bounded,
  nonredirected, identity-checked source bytes. Reuse it rather than a new reader.
- `core/image_derivatives.py::_decode` already limits supported formats/modes,
  single-frame input and 40-megapixel decode. Reuse that byte decoder. Its publishing
  route intentionally retains metadata and image families; do not call that writer
  or reuse its metadata-copying PNG options for an analysis payload.
- Existing Pillow `ImageOps.exif_transpose` and WD's white-alpha composition are
  established preparation conventions. No resizing, cropping, sharpening or new
  image-processing dependency is needed for this first adapter.
- J1 constructs/correlates native request bytes; K1 sends one admitted request.
  Both remain unchanged. The adapter consumes their typed result, not raw JSON.
- `InterrogationBackend.analyze`, optional `analyze_with_cancellation`,
  `InterrogationResult`, `validate_interrogation_result` and `result_to_evidence`
  are the existing consumer seam. The service already supports injected backends.
  The ordinary factory still selects Florence/JoyCaption; do not put an LM Studio
  key into that setting and silently fall through to JoyCaption.
- `AIInterrogationService._consume_analysis` owns evidence persistence and review
  routing. `AIEvidence` is distinct from accepted facts. The adapter must not save
  evidence, accept prose, merge tags or edit Image Knowledge itself.

Missing component: a read-only, identity-bound prepared image and description
backend that produces the existing result type. This is a new consumer of J1/K1,
not a new provider registry, job scheduler, settings document or writer.

## Frozen AI-05L1 connected source outcome

Owned new paths: `core/lmstudio_image_preparation.py`, `core/lmstudio_backend.py`,
`tests/test_lmstudio_image_preparation.py`, `tests/test_lmstudio_backend.py`, and
only affected public source inventory/notes. Keep J1/K1, factory/settings, Qt,
automatic analysis, existing services and evidence writers unchanged in L1.

The preparation helper accepts an explicitly supplied path and bounded cancellation
callback. Read at most the existing derivative source-byte ceiling through the
canonical stable reader, then decode through its existing format/pixel limits.
No auxiliary sidecar, TXT, XMP, catalog or prompt source is read. Embedded metadata
may be encountered while decoding original image bytes; only orientation is used,
and no original metadata is copied into the PNG or audit.
Agent execution uses only newly generated fixtures in an isolated test directory;
this contract does not authorize Local Only or real-library inspection.

Apply EXIF orientation to an in-memory display copy. Preserve its dimensions;
no automatic resize/crop. Composite transparency onto white using the existing
convention, then produce a fresh RGB PNG with empty metadata. Do not copy EXIF,
XMP, PNG text, original prompt, ICC or other metadata into that PNG. This follows
the current RGB analysis convention, not a color-managed fidelity guarantee.
Retain original source bytes unchanged; provenance records this representation
recipe and its limits. Reject output over J1's 8 MiB image ceiling with an
actionable stable code; do not silently downscale or change the caller's choice.

Return an immutable prepared descriptor: encoded bytes/MIME, source and payload
SHA-256, source/display dimensions, source format/mode, orientation/compositing
recipe and actual Pillow version. Hide bytes from repr. No filename/path, raw
metadata or image bytes belong in diagnostic strings or evidence metadata.
Close all owned buffers/images and check cancellation before/after bounded
read, decode and encode phases. No file or global Pillow setting is changed.

The backend implements ordinary and cancellable analyze methods. Its constructor
requires an injected dispatch callable; there is no default live transport,
endpoint, token field or provider activation. A future admitted consumer may bind
K1 only after the existing exact-server/JIT and credential decisions. A callback
or context DTO is not proof that those execution conditions are satisfied.

Use explicit bounded context: model key, expected loaded-instance ID, prompt,
requested temperature/output limit, optional known revision/quantization/server
version and supplied observed instance configuration. Unknown identity/configuration
stays unknown; no revision is inferred from names and no supplied observation is
presented as measured effective inference settings. Add no implicit known-fact
prompt grounding or server-side tool integration.

Flow: prepare source; compute the deterministic J1 request correlation; invoke
the injected callback once with the codec fields; validate typed result, model/
instance and request hash; reread the original through the canonical stable reader
and require the same SHA-256; return a `plain_language` InterrogationResult with
empty tags and the exact prompt. No retry after callback failure or cancellation.
Re-encoding for correlation is bounded CPU work, never a second POST. Release
the temporary request body after computing its hash.

Result settings carry semantic identity only: provider/protocol, model/server
identity declarations, requested generation parameters, observed configuration
and static preparation recipe/version. Keep per-request statistics, source/payload/
request hashes, dimensions and representation details in a compact validated
`raw_output` audit object, not arbitrary response JSON, reasoning or credentials.
This keeps the existing settings equality/cache identity meaningful. Define
`evidence_identity()` consistently with those result fields; image hashes remain
the existing service's separate identity guard.

Do not implement runtime binding, local load/unload, release, automatic acquisition
or timing-store ownership hooks. External resources stay externally owned. Failures
expose content-free codes; transport uncertainty/cleanup flags remain available.
Represent cancellation compatibly with the service's InterruptedError handling
while preserving its safe submission disposition; do not claim server generation
stopped. Callback or source mutation after dispatch must prevent result publication.

## One final L1 validation phase

After implementation/self-review, run only the two focused source test files.
Use synthetic generated PNG/JPEG/WebP and temporary files; no actual server.
Exercise orientation, transparency, supported grayscale, no metadata leakage,
source/output byte and pixel bounds, unsupported/animated input, stale/redirected
source, cancellation and resource close. Prove original/family bytes are unchanged
except explicitly adversarial test mutations, and that no derivative file is created.

An injected callback exercises exact prepared bytes/kwargs, wrong instance/request
hash, changed source, failure and late cancellation without a second dispatch.
Validate canonical InterrogationResult and conversion through original
`result_to_evidence` on a generated file. Assert unreviewed provenance, no tags,
no sidecar/TXT/evidence persistence, consistent evidence identity, unknown revision
and source change refusal. Do not claim service persistence or UI review from this
conversion-only evidence. Dependency failures remain explicit; do not install
managed packages or stub away the canonical result/evidence classes.

Reuse J1's 57 and K1's 53 passing cases by unchanged source identity. Run stock
selected-source inventory/privacy checks, owned diff review, narrow clean public
commit/push, exact anonymous readback and applicable CI. No version or binary for
this source-only child; future runtime delivery stays in Media Organizer.

## Remaining connected workflow and delivery

Actual persisted analysis/review, opt-in provider selection/save/reopen and visible
job/cancel/error/retry presentation remain a subsequent integration boundary.
In particular, the current service emits a generic Loading phase and its generic
cancel path may not present external submission uncertainty. Resolve those actual
consumer states before claiming a complete external-server workflow; do not change
them inside L1 or create another scheduler.

The [protocol](LM_STUDIO_DESCRIPTION_PROTOCOL.md) and
[transport](LM_STUDIO_DESCRIPTION_TRANSPORT.md) retain exact-server/version/JIT,
actual model/quality/resource, privacy and credential gates. No stored preference
or source DTO grants execution authority. The existing Organizer builder/signing/
updater route must deliver a qualified runtime consumer before product completion.
Shipped Organizer 0.6.0 remains discovery/preferences only. C3A, Root/Reader,
retained fixtures and unrelated ownership/recovery holds remain unchanged.


## AI-05L1 source result — November 15

Public `51b33f18` implements this source adapter. All40generated cases pass first
run:17preparation and23backend/conversion cases. Original result_to_evidence and
cache comparison are exercised;no persistence or UI claim. Seven canonical source
owners remain unchanged. Stock889-member inventory/privacy and six anonymous
GitHub blobs pass;no attached CI is not a CI pass. See the
[source result and qualification limits](patches/AI-05L1-description-backend-source.json).
Organizer0.6.0,actualserver/JIT/model,provider/review UI and signed delivery remain
unchanged/open. No real user image,library,profile or model was accessed.
