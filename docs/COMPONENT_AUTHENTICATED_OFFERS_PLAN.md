# Authenticated maturity offer integration

SUITE-06D2B3B Plan, 2026-10-26. Inspected public source:
`e762b31fa3ddd89ecf95e6efd197b93765ae5091`. The parent
[discovery contract](COMPONENT_MATURITY_DISCOVERY_PLAN.md) owns candidate bounds,
new-tag grammar, mixed-schema ordering and failure policy. This document freezes
the concrete service integration, not another discovery design. No code, profile,
feed, installation or runtime is changed by this Plan milestone.

## Stock route and exact gaps

`core/component_acquisition.py::ComponentAcquisition` already owns bounded
listing, pinned trust, local offer publication, exact-offer revalidation and its
explicit cache owner. It uses `ApplicationUpdateService.fetch_metadata` as a
bounded transport primitive; that method deliberately delegates origin policy.
The callable `core/component_release_transport.py::ComponentReleaseTransport`
and `ReleaseTransportPolicy` own first-party URLs and reviewed redirect origins.
Reuse these; do not change the main application updater or create another service.

B3A's pure parser does not activate that route. The stock opener still rejects
schema2 URLs. ExactOfferAsset also calls the legacy-only URL parser, so extending
only ExactComponentOffer would still fail. Existing ComponentOffer carries an
installed version string but no stage/observation epoch. Revalidation returns
early without an explicit expected offer. All four seams must be bound together
for authenticated metadata, while keeping actual schema2 acquire disabled.

## Frozen API and ownership boundary

Extend the existing acquisition constructor with default-off `schema2_metadata`,
optional `observe_installed` and `expected_repository_id`. Validate exact boolean,
callable and positive integer types before creating a cache-owner marker. Opt-in
requires all three. If an ExactComponentOffer supplies repository identity, it
must agree with expected_repository_id. Default legacy construction and behavior
remain unchanged. New configuration supplied with the flag off, or a schema2
exact expectation supplied to legacy mode, holds before marker creation rather
than silently ignoring expectations. Repository ID uses the existing positive
integer bound below 2**63. Opted-in discovery requires one explicit typed component_id;
it must not silently broaden into all-component discovery.

Add a frozen `InstalledOfferContext` in the existing acquisition module. It is
an adapter value, not a second installation identity/lease owner. Fields are:
component_id, version, schema_version, maturity, observation_id, pending=False.
The component is typed; observation_id is a nonempty string of at most 1024
UTF-8 bytes without NUL, carrying an opaque token from
the original host's observation/incarnation. The token is not inferred or persisted
by acquisition. For first install version/schema_version/maturity are explicitly
None; for schema1 use exact legacy version, schema=1, maturity=None; for schema2
use canonical numeric version, schema=2 and explicit maturity. pending is an exact
bool and pending=True holds before network work. Missing/inconsistent context
never becomes an invented old version or guessed stage.

observe_installed returns that typed context. Original host ownership/validity
must be established by its future B3I adapter; a token string alone is not proof.
Require context.component_id to match the requested component and the existing
installed_versions entry to equal context.version. Capture context at campaign
start and reobserve before publishing or returning revalidation. Changed,
pending, missing or malformed observations hold. No root-maintenance exclusion
is kept across metadata I/O, and acquisition creates no new lease.

Append defaulted schema_version=1/maturity=None fields to ExactComponentOffer and
schema_version=1 to ExactOfferAsset. Schema2 asset pins must name canonical schema2
URLs, and all three assets must agree with the exact offer schema/tag. Keep every
existing repository/release/asset ID, trust, length/hash, raw metadata and platform
pin. `from_reviewed_offer` carries signed schema/maturity; it never enrolls from
an unsigned locator. Process-local epochs do not become durable package identity.

Append installed_context=None/discovery_epoch=None to ComponentOffer, retaining
old positional construction. Opted-in results bind both, but stage and schema
come from the verified signature result, not copied from unsigned listing hints.
No offer/result gains production_install_authorized.

## Metadata-only transport and executable acquisition hold

Add default-empty `schema2_metadata_assets` to ReleaseTransportPolicy. The only
admitted opt-in pair is the existing canonical collectigen-release.json and
collectigen-release.json.sig. They must match the acquisition metadata names;
default legacy policy is unchanged. Schema2 URL admission uses B3A's canonical
parser and accepts only that pair, never a wildcard, zip or arbitrary basename.
Retain the existing certificate, timeout, redirect-origin and hop bounds. The
opener remains the existing callable stock adapter, with no registry/fetch service.
Inert tests may inject its existing contained response seam; no real network runs.

ComponentAcquisition.acquire must reject verified schema2 offers before any
metadata refresh, acquired-cache lookup, attempt directory, artifact request or
cache write. This guard is unconditional in this child, including a previously
cached or fabricated AcquiredComponent path. The metadata flag cannot override
it. Also prove stock transport policy rejects the schema2 package URL while
admitting only the two explicit metadata URLs. Do not modify generic main-app
download methods or claim a global restriction outside the component owner.
B3I/original-root qualification owns any later removal of this hold.

## One atomic discovery/revalidation implementation

Inside the current class, factor a shared private metadata-selection routine;
do not call public discover from revalidate_offer, because discovery owns epoch
publication. Reuse B3A's bounded worklist and B1's original-byte signature/upgrade
gates under the parent contract. Always pin the actual repository response to
expected_repository_id and existing full repository name in opted-in mode.
No unsigned notes, listing flags or locator hints become verified offer evidence.

An opted-in discover begins a new serial service epoch and clears its published
offer view. Build verified candidates locally; publish only after the whole
scoped selection, exact expectations, cancellation and unchanged observation
checks succeed. Cancellation/failure publishes no partial or prior-epoch offer.
Legacy mode keeps its existing behavior. Epoch state remains in memory under the
existing single worker owner; this does not add a thread-safety guarantee.

For opted-in revalidation, always rerun the shared authenticated selection even
when expected_offer is None. Require the same selected locator, signed raw bytes,
verified result, installed context, trust and live offer object/epoch. Listing
order or unrelated lower releases alone do not change the winner; a new highest
candidate, conflicting identity or changed selected asset does. Check cancellation
and cache ownership through the existing _check before/after fetches and between
candidate verification. Never retry an invalid signature or incomplete listing.

## Next child SUITE-06D2B3B1: writable paths and acceptance

Implement one connected read-only metadata outcome in isolated e762b31f:

- core/component_acquisition.py: typed context, defaulted exact/offer fields,
  explicit opt-in, shared verified selection, atomic epochs, fresh revalidation
  and pre-artifact schema2 guard.
- core/component_release_transport.py: the exact two-name metadata URL opt-in
  using the existing policy/opener, without enabling package transfer.
- tests/test_component_acquisition.py: extend its existing FakeFeed/Response and
  no_executors guard with deterministic schema2 metadata and observation changes.
  Do not introduce an uncontained network fixture or real key.
- Policy and redirect assertions use that same contained acquisition-test owner.
  No separate private transport-test baseline is copied into the cohort.
- Owning public API contract, exact allowlist/inventory and affected navigation
  references; no application_update, installer, profile or native entry edits.

Acceptance matrix: all legacy acquisition/URL/exact-offer fixtures unchanged;
authenticated Alpha/Beta/Stable and same-number promotions; schema1->schema2
numeric transition; same-base mixed/schema regression/equal identity holds;
signature/key/channel/platform/stage/hash/asset/repository mismatches; incomplete
and reordered listings, bounds and highest-group failure without fallback;
first-install/pending/stale observation and epoch replay; cancellation at each
fetch/publication boundary; revalidation with and without exact expectations;
no partial/prior offer after failure; and zero artifact calls/cache attempts on
schema2 acquire. Verify exact executing export origins, inventory and code-only
reverse recovery, with existing disposable fixture signatures only.

B3I, actual-date B2T, D2C toolchain, D2D rollback, profile/root integration and
final finite-source pin refresh remain open. No native/visual acceptance follows
from metadata success. Product fit: advance signed update review through existing
owners while preserving fresh installed context and executable recovery limits.

## B3B1 source handoff (2026-10-26)

B3B1 is source-qualified at public b8849acc with 334 exact-export checks.
[The implemented API](COMPONENT_AUTHENTICATED_OFFERS.md) retains the unconditional
schema2 transfer hold and default legacy behavior. B3I is the next original-host
installed identity/recovery plan; no app/profile/native or live network activation.
Full source/recovery evidence remains in [the owning record](COMPLETED_PACK_UNDO_PLAN.md).
