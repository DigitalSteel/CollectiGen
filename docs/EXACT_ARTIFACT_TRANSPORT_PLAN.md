# Exact schema2 artifact transport admission

SUITE-06D2B3I2C1B1T, Plan complete, 2026-10-26. Accepted public source remains
39cfa4f3f9ce50f0d05ba107045bbe51d94425ec. C1B1's unpublished implementation is
retained under .tmp/suite06c1b1-20261026-2145, with exact preimages, WIP.diff and
WIP_CHECKPOINT.json. It is incomplete and must not be pushed as accepted source.

## New evidence and scope correction

The [original acquisition plan](ORIGINAL_REQUEST_ACQUISITION_ADMISSION_PLAN.md)
correctly reuses the original request and installer, but did not admit an artifact
through the metadata-only transport. Source handoff fixtures reached that gate:
legacy waiting/continuation cases passed preliminarily; schema2 cases refused at
ReleaseTransportPolicy.admit_initial before the underlying archive opener.
This is an intentional hold, not a defect to bypass with an injected permissive
opener. Keep test_metadata_only_policy_never_admits_package_or_unqualified_redirect
unchanged. Targeted open/resolved backlog search found no separate matching bug;
the gap stays a prerequisite under the existing C1B1 owner.

The candidate's syntax/whitespace and reverse-source patch checks pass. Earlier
271-case and handoff diagnostics are retained, but do not qualify its final current
bytes. No application patch was committed/pushed, installed or deployed. The
transport file and public accepted branch remain unchanged. No production binary,
live library or Local Only data was inspected or downloaded.

## Frozen smallest stock-tool path

ReleaseTransportPolicy gets optional schema2_artifact_source=None, using the
existing exact ReleaseAssetSource DTO. Validate exact type, nonempty basename,
strict positive integer size, strict schema2 first-party release URL/tag/name
agreement and exclusion of the canonical metadata pair. Reject ambiguous artifact
plus metadata mode. No wildcard, arbitrary-host or general allow-schema2 flag.
api_digest is not publisher, signature or installation authority.

With an artifact source present, admit_initial accepts only that exact source.url,
before all normal API/listing/legacy/metadata branches. Every other initial URL
refuses, including another archive/stage/tag/name, metadata, legacy assets, API
and direct CDN URLs. Default and metadata-only policy behavior remains unchanged.

ComponentReleaseTransport.for_exact_artifact(source) creates a distinct policy
and transport through the existing constructor. Carry only the existing validated
asset_redirect_origins and max_redirects. Do not carry metadata mode, a previously
scoped source, old opener/redirect handler, credentials or global opener state.
Reuse the existing redirect handler and GET/timeout/credential restrictions.
Redirects remain bound to the pinned initial URL and explicitly qualified origins;
an empty origin list still refuses every distinct redirect destination. No new
CDN origin is inferred or enrolled by this Plan or factory.

This pins transport scope only. A supplied DTO can name an HTTP resource; it
cannot authenticate signed size/content, retain a lease or authorize installation.
The original C1B1 host still must bind source name/size/URL to freshly authenticated
metadata and its exact request, and retain all original owner/cache/hash checks.

## Implementation child and source acceptance

**SUITE-06D2B3I2C1B1T1 — Add one-asset scoped transport.** Implement, depends on
this Plan. Own only core/component_release_transport.py and
tests/test_component_acquisition.py, plus host API/export/evidence and affected
navigation references. Start from clean accepted public39, not the C1B1 WIP index.
Do not activate or wire the factory into acquisition/install/profile in T1.

Use contained request/openers and verify:

- Default and metadata-only archive/referrer refusal remains unchanged.
- Correct exact schema2 asset, strict name/size/type and schema/tag validation;
  malformed or mismatched stage/tag/name and ambiguous modes reject.
- Exact mode refuses every initial URL except its pinned archive, including API,
  metadata, legacy and direct-CDN requests. Qualified/unqualified redirects and
  hop bounds retain existing policy; GET, no credentials and bounded timeout hold.
- The factory creates distinct opener/policy objects and leaves the original
  policy/opener unchanged. Only explicitly qualified redirect origins/bound carry
  over. No request, download, trust read/enrollment or global/proxy mutation occurs
  merely by constructing the scoped transport.

Retain exact source/export fingerprints, focused transport/acquisition consumers,
reverse source recovery and actual CI results. Source tests do not qualify real
HTTP/CDN, artifact custody, compiled profiles or native/UI/package execution.

## Resume C1B1 after T1

Reconcile the accepted T1 source with the retained C1B1 preimages; apply its exact
WIP patch only to a fresh compatible isolated checkout. Never reset, stash or
publish the unresolved WIP wholesale. Add scoped transfer composition within
C1B1's existing acquisition owner, after fresh metadata/original-request checks.

The existing ApplicationUpdateService constructor only assigns root/version/opener
and path fields; it reads no trust or update state. Construct an ephemeral stock
instance with the same acquisition root and original current_version plus the new
exact-asset opener, and use only download_artifact with the explicit owned attempt
directory. Keep the original metadata downloader/opener unchanged. Cache hits
still need fresh metadata/request/file checks; a cached file is not transport or
installation authority. No root lock spans HTTP; do not acquire twice in installer.

Then finish C1B1's frozen refusal/cache/cancellation/staging/publication/recovery
matrix against its final exact source/export. Keep ordinary acquire(schema2)
held. Only passing, source-qualified patches may be pushed. C stays NOT ADMITTED:
actual qualified redirect origins, signed artifacts/rollback, root/profile/toolchain
and real native/visible/saved/recovery/package evidence remain existing D2/C gates.
Product fit: constrain one reviewed transfer without widening metadata or creating
another download/installation authority. No app version applies to this Plan.

## T1 exact-asset transport source complete (2026-10-26)

Public 787c4cb799756fd86ceedb11efb7e5f29ece3a83 adds only the frozen exclusive asset policy
and fresh transport factory. Exact stock source/name/size/schema2 URL validation
and exclusive initial URL checks leave normal metadata/default policies unchanged;
only existing qualified redirect origins/hop bound carry over. Existing GET,
credential stripping, timeout and redirect handlers remain. No global opener,
automatic CDN qualification, signed-content or installation authority is created.
208 focused source and exact-export cases pass (overlapping, not additive);
all 1,025 exported members and reverse source patch checked. CI has no configured
executions, not a CI pass. API/docs and affected navigation updated with zero new
map errors against 684 existing private target errors. No runnable version applies.
C1B1 WIP remains untouched/unpublished; its patch apply-check passes on T1. Resume
it in a fresh reconciled checkout and compose the exact scoped stock downloader
before final handoff/refusal/recovery qualification. Ordinary acquire(schema2),
production profiles and actual CDN/artifact/root/rollback/toolchain/native/UI/
package gates stay held. Receipt: docs/patches/SUITE-06D2B3I2C1B1T1-source-admission.json.
Product fit: one exact reviewed transfer scope reuses stock transport safely.

## C1B1 original-request handoff source complete (2026-10-26)

Public 4470cd19f8417214a68b382034ac091a47e03a25 implements the reconciled T1-scoped stock
downloader and single original installer handoff. Waiting begins once; already
applying continues without a second begin. Fresh exact metadata precedes both
transfer and cache hashing; original result/review and service-owned file are bound
to the bootstrap. Shared identity/custody/Close checks survive legitimate publication;
no-stage/baseline checks stay outside HTTP/stage and before mutation. Existing
Data compatibility, one-shot installer body, publication retry and recovery remain.
Cache root/marker/owner binding rejects substitutions before foreign access/cleanup.

500 cases pass on the final exact 1,025-member export; reverse source patch checked.
Earlier 497/28/4-case source results overlap and are not summed; superseded fixture
failures and transport/floor holds remain retained. Read-only Astra/high review's
reconstructed acquired-object gap was fixed and discriminated by exact input tests.
Focused checks cover changed requests/delegation/state/cache, cancellation, no lock
over HTTP, same-number maturity, saved retry and original recovery. Host crypto/
process/HTTP delivery injection and actual-native/UI/package limits stay explicit.
CI no configured executions is not a pass. Navigation has zero new errors against
existing 684 private target errors; 14 frozen runtime pins still need final admission.

Independent F owns the existing metadata-versus-stage numeric-floor discrepancy:
legacy 0.1.0-alpha.8 is displayed above numeric floor 0.1.0 but unchanged stage SemVer
refuses supported_component_floor. C1B1 retains that safe hold and unchanged
sentinels; valid positive handoffs use the broader signed fixture floor 0.0.0.
No stage rule is weakened here. F will reuse the canonical numeric/stage helper
and update that retained expectation only with accepted staging/host checks.
Receipt: docs/patches/SUITE-06D2B3I2C1B1-source-admission.json. Ordinary schema2
acquire and normal profiles stay held; actual production artifact/CDN/root/rollback/
toolchain and real visible/saved/native/package qualification remain C/D2 gates.
No runnable version/What's New applies to this explicit source-only composition.
Product fit: one request-bound transfer/installer preserves exact lineage, original
user decisions, cache authority and recovery instead of creating another installer.
