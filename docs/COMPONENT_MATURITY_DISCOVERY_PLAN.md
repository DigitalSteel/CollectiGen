# Authenticated component maturity discovery

SUITE-06D2B3 Plan, 2026-10-26; inspected source
`edf2e3b915180cf55215dd89e9cc7b457abf39f6`. No application code, feed,
profile, tag, installed state or publication is changed by this plan.

## Existing owners and discriminating evidence

Reuse `suite_core/discovery/github_component_releases.py` for bounded listing,
component/tag and asset locators; `core/component_acquisition.py` for transport,
exact offers, signature admission, cancellation and atomic offer publication;
`core/component_release_transport.py` for the existing HTTPS/redirect policy.
Reuse B1's signed schema/maturity results and identity/upgrade comparison. No new
feed service, transport, installer, trust store, registry or background retry loop.

Current discovery chooses one suffix-derived SemVer candidate before metadata
authentication. ReleaseLocator, ExactComponentOffer and ComponentOffer's installed
context lack schema/stage. Acquisition additionally calls schema1-only
verify_release_manifest/ensure_supported_upgrade, and exact-offer rechecks call
the same legacy selector again. Updating only the signed parser cannot fix this.
Existing transport uses release_asset_identity, which accepts only legacy /v tags.

The prior planned `<component>/releases/v2/<numeric>/<maturity>` grammar is unsafe
for existing all-component readers: discover_component_ids interprets any /v,
then passes `<component>/releases` to ComponentId and holds. A stock pure metadata
probe reproduces `component_tag_identity`. The corrected unshipped grammar is
`<component>/releases/schema2/<numeric>/<maturity>`; the same legacy parser ignores
it, preserving its old-format scope. This discriminating evidence justifies the
one planned-format correction. No published identity or historical bytes change.
Evidence: .tmp/suite06d2b3-plan-20261026-1523/PLAN_INPUTS.json.

Installed observation is also incomplete: EncyclopediaUpdateObservation carries
only version/owner/incarnation/pending, and EncyclopediaInstallation.review uses
`Apps/<component>/<software_version>` for its destination. Alpha/Beta at the same
numeric version would share that path. Stage-aware install/recovery identity must
therefore have its own child before activation; metadata success is insufficient.

## Frozen metadata and ordering boundary

Legacy calls remain legacy by default. Schema2 requires explicit opt-in and one
typed component scope. Do not infer installed stage from feed, display label,
source constants or a prerelease suffix. First install remains explicit None;
updates require an owner-provided full installed identity: schema, exact version,
maturity for schema2, and the original observation/incarnation binding. Missing
or stale identity holds. Schema1 observations keep exact legacy version semantics.

Schema2 tag segments are exact ASCII component, releases, schema2, canonical
numeric version and alpha/beta/stable. Unknown/extra/aliased segments hold for the
selected scope. Drafts are excluded; GitHub prerelease must match the declared
feed (alpha/beta -> beta, stable -> stable), but flags/tags confer no trust.
Locators retain explicit schema/maturity *hints* and positive repository/release/
asset IDs. Existing schema1 DTO construction keeps its defaults and behavior.

Schema2 asset URLs use only the existing repository's HTTPS download origin,
with the entire tag encoded as one canonical path segment and the basename as
one segment. Decode once, require exact reconstruction and expected tag/name,
and refuse query/fragment, extra segments, double encoding, encoded basename
separators, unsupported origins and redirects. Extend the existing URL owner
only behind explicit opt-in; default legacy URL checks stay strict. Exact selected
asset IDs, names, sizes and hashes bind metadata and artifact bytes. Existing
stage-specific release naming requirements still apply at publication admission.

Retain listing bounds: 1 MiB metadata, 100 total releases, 32 assets per release,
64 component IDs, 255-character basenames and 2048-character URLs. Preserve the
50+50+empty pagination completion proof, exact repository identity and duplicate
tag/asset/ID refusals. Use existing 128 KiB per signed manifest/signature bound.
No archive fetch occurs during metadata discovery. Check cancellation/cache
ownership before and after every fetch and between candidate verification steps.

For an opted-in component/feed, bounded locator collection must retain all stages
at the highest numeric candidate group; the old SemVer greater-than prefilter
must not discard same-number promotions. Numeric grouping from tags is only a
fetch worklist, not an authenticated offer. If the highest group cannot authenticate,
hold rather than silently falling back to an older group. This avoids verifying
every historical/retired-key release while preventing an unauthenticated stage
label from selecting the winner. All tied candidates in the selected group must
authenticate with the existing active public trust, exact expected component,
platform, wire schema/version/maturity/channel and inventory/artifact metadata.

Only authenticated schema2 identities are ordered by numeric tuple then
alpha < beta < stable. Schema1-to-schema1 retains SemVer. Cross-schema candidate
ordering at the same numeric base holds as ambiguous; never convert counters
through a display map. Schema1 installed -> schema2 target requires a strictly
higher numeric version under B1. Automatic schema2 installed -> schema1 target
is not admitted by this contract. Enforce numeric supported_from floors and feed
selection independently. Equal or downgraded identity is not an update; distinct
hashes for an equal exact identity cause refusal, not replacement or tie-breaking.

No partial offers commit. A new opted-in discovery epoch exposes no old offer as
its result if cancelled or held. Keep legacy behavior unchanged. Publish the
new epoch's cache only after all scoped candidate, signature, compatibility and
exact-offer checks succeed. Do not retry invalid metadata automatically.

Extend exact-offer expectations and revalidation with schema/maturity and the
full installed observation/epoch binding, retaining existing repository/release/
asset IDs, trust and raw metadata pins. Re-run the same authenticated selection;
require identical selected locator, manifest/signature bytes and verified result.
Clear/refuse stale publication when installed ownership, identity, trust, listing
or selected assets change. A caller-supplied maturity never overrides signed data.

## Narrow implementation children

SUITE-06D2B3A Implement: single owner, isolated accepted source; add the opt-in
bounded candidate/URL parsing seam in the existing discovery owner and extend
locator hints without changing default construction. Reuse the existing parser,
asset guards and typed component IDs. Add focused inert metadata fixtures for
legacy skip compatibility, corrected tags, same-number stage retention, URL
canonicalization, limits, duplicate IDs, wrong feed/draft/scope and incomplete
pagination. No signature selection, transport/service activation, downloads,
installation or filesystem state. End with exact export/origin and source recovery.

SUITE-06D2B3B then owns the separate authenticated acquisition/exact-offer seam,
following the contract above with cancellation/epoch/replay/conflicting-candidate
and stale-observation checks. Keep actual schema2 acquire held before artifact
fetch/cache writes until installation/recovery identity is admitted; a false
production_install_authorized flag alone is not an executable guard.

SUITE-06D2B3I Plan separately freezes stage-aware installed observations,
destination identity, saved references and recovery without directory collision or
overwriting existing code/data. Reuse the original installation/staging owner;
no schema2 stage is enabled until this and original-root integration are qualified.

Actual-date timezone B2T, isolated toolchain D2C, actual rollback custody D2D,
standalone root/main-app new-envelope handling and final finite-source pin refresh
remain separate holds. This plan grants no native, saved workflow or user acceptance.
Product fit: preserve clear offline update choices and exact signed recovery
identity through existing services, with no new mutation authority.

## B3A implementation handoff (2026-10-26)

B3A is source-qualified at public e762b31f with 166 exact-export checks.
[The implemented pure API](COMPONENT_MATURITY_LOCATORS.md) leaves stock transport
and legacy selection unchanged. B3B now plans authenticated service integration;
B3I retains installed-stage/reference/destination custody. No schema2 acquisition
or profile is activated. Full evidence and remaining gates stay in the owning
[Undo admission record](COMPLETED_PACK_UNDO_PLAN.md).

## B3B planning handoff (2026-10-26)

[The exact service brief](COMPONENT_AUTHENTICATED_OFFERS_PLAN.md) freezes concrete
API/field, writable-path and acceptance boundaries for B3B1 implementation.
Existing acquisition/transport and contained fixtures are reused; schema2 acquire
remains blocked pending B3I. No application or feed changed in this Plan milestone.
