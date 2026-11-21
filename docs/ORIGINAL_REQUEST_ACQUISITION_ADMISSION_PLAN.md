# Original-request acquisition admission plan

SUITE-06D2B3I2C1B, Plan complete, 2026-10-26. Source baseline is public
39cfa4f3f9ce50f0d05ba107045bbe51d94425ec, clean isolated allowlisted source;
private baseline 9489c8256295df6ed2cd265008169daa9adf2966. Existing 427-case
final-export evidence remains source-only and is not rerun or summed here.
This document grants no new transfer, installation, profile or native permission.

## Reuse and discriminating gaps

[The host identity API](READER_HOST_IDENTITY.md) and
[metadata-only plan/result](ORIGINAL_REQUEST_METADATA_REVALIDATION_PLAN.md) retain
the original typed request, subject/lease/custody/generation, applying record,
full signed snapshot, pending observation, exact registered offer, trust and cache
owner. C1A supplies fresh metadata review; its None result is not a permit.

The stock artifact verifier already hashes exact declared artifact size/digest
without extraction. It is format-neutral; no new artifact verifier is needed.
Stock download_artifact owns bounded streaming, partial files and transport;
ComponentAcquisition owns registered offers, cache ownership, cache hit readback,
capacity and exact fresh-attempt cleanup. Keep these owners.

The remaining gaps are concrete:

1. acquire still refuses schema2 before all other work. Its later signature
   recheck omits expected_maturity, so removing only that guard is incorrect.
2. apply_confirmed always begins a waiting request. An explicit C1A review runs
   after begin; continuing the same applying request must not begin it twice or
   reset phase/pending state. No implicit retry or adoption of another request.
3. Bootstrap acquires before compatibility review, installation.review calls the
   normal pending-rejecting revalidator, and installation.install acquires again.
   A reviewed original request needs one acquired-object handoff through the
   existing installer, not a copied installer or second network pass.
4. The C1A metadata checker intentionally rejects an active component stage. It
   belongs before/after network work; original stage-local checks belong inside
   existing short transaction scopes. Do not weaken either check to fit both.

## Production identities and prerequisite evidence

| Boundary | Exact identity/proof required | Current disposition |
| --- | --- | --- |
| Public metadata | Real DigitalSteel/CollectiGen repository ID, release/tag and asset IDs/URLs, exact signed bytes and signature/trust pin; component collectigen.tag-encyclopedia; Windows x86_64; numeric version plus alpha/beta/stable maturity and channel; archive name/size/hash/inventory digest. | Fixture IDs, keys and signed fake feeds are test evidence only. No production target tuple/archive is admitted by this Plan. |
| Installed Reader | Original canonical root/Data/settings binding, stable bootstrap/trust pins, complete selected reference and current active/journal/settings/release digests; owner generation, pending request and any original typed Manager delegation. | C1A source supports exact checks. DTOs, observation tokens and arbitrary callbacks establish no lease. No live library/Local Only read is authorized. |
| Executing root/child | Exact separately signed outer-root envelope, admitted compiled profile and original root/child/enrollment bindings, original native custody and source/runtime inventory. | Existing D2 owns this boundary. Component metadata schema2 does not widen the separate root envelope; normal PROFILE remains None on this source baseline. |
| Recovery pair | Actual retained root and prior/target Reader archives, immutable file/inventory readback, retained original entry/custody and applicable code-only Data/schema7 inverse recovery receipts. | D2D remains owner. A source revert or old signed metadata is not a binary rollback pair. No downgrade experiment is admitted. |
| Toolchain | Exact isolated interpreter/runtime/wheel inputs, offline-install preimages/recovery and successful startup with admitted source pins. | D2C remains owner. Prior approval covers caching/hashing the pinned Pillow wheel only; installation and other downloads need separate authority. Installed state is not freshly asserted here. |
| Final acceptance | Exact frozen source/build/extracted inventory, visible review/maturity/mismatch controls, startup/Close, saved reopen, retry publication and recovery from real entry. | Existing C remains NOT ADMITTED. Source/component success cannot close native/UI/package acceptance. |

## Invariants for any later implementation

Normal discover, notifications, revalidate_offer and public acquire keep their
current pending/schema2 holds until the separately scoped original-host route is
admitted. Do not add allow_pending/allow_schema2 transfer booleans, normalize the
observer to pending=False, or return a transferable install token from C1A.

The original owner must positively prove physical Close/drain or a fresh idle
request; retained abnormal receipts cannot satisfy a required normal Close.
Original applying ownership remains across network work, without a root mutex or
maintenance scope held over HTTP. The same exact request and acquisition/offer,
current snapshot, delegate, trust, epoch and cache owner must be rechecked before
cache reuse/transfer and after it, before any installation mutation. Stop cancels
transport through the existing Event; it does not claim drain or rollback.

Cache hits require the same fresh metadata and owner checks as new downloads,
plus exact file hash/readback. A new attempt uses only existing bounded paths and
known-file cleanup. Changed cache ownership forbids cleanup of foreign contents.
Failure before publication may retire only through the existing exact unchanged
baseline check. Activated/pending publication keeps original recovery ownership;
there is no automatic rollback or rediscovery/retry after uncertain mutation.

Production execution remains blocked until all applicable evidence above exists.
Safe source-only preparation may precede that evidence, with its admission limits
and exact implementation child stated explicitly. No runnable version is claimed.

## Frozen original-host handoff

A bounded read-only Astra/high review confirmed the existing stage admission is
the canonical mutation boundary. Its dispatch lock spans that short scope. The
metadata checker must not run inside it or at successful publication exit, where
the baseline has legitimately changed. Installation-transaction pending and
notification/request pending are distinct facts; neither may be normalized away.

Use one explicit source-only bootstrap entry, apply_confirmed_metadata(request,
*, progress=None, delegate=None). It accepts only the exact retained request and
original service/installation/delegate. For waiting_for_close it invokes existing
begin once; for an already applying request it checks that same original request
without a second begin. Other phases refuse. This is an explicit continuation,
not a retry loop or adoption of a reconstructed request.

Factor shared applying-request identity/custody/required Close validation from
the C1A check. C1A keeps its no-stage, no-actor and unchanged-current wrapper.
The existing stage binding's check combines shared request identity with its
captured exact component scope. Keep unchanged-baseline validation in existing
preflight before mutation, not scope exit after publication. Scope exit still
checks original request, custody, stage and physical actor ownership.

The explicit host route reuses C1A fresh metadata before a service-private shared
artifact/cache kernel. Public acquire(schema2) remains held; no public callback
parameter becomes installation permission. The host supplies its original owner
checks to the private kernel before/after transfer or cache hashing; kernel checks
offer/epoch/trust/cache/cancel after callbacks. Signature revalidation binds
expected_maturity as well as the existing version/channel/platform/raw bytes.
The existing format-neutral artifact verifier, transport and cache cleanup remain
authoritative. Keep the original offer and verified service-owned path.

Factor local installation review from ordinary network revalidation; ordinary
review keeps its existing revalidation, while this explicit path uses already
revalidated original metadata. Reuse all local signed installation, saved settings,
pending-transaction, destination and stale-review policy. Retain the exact acquired
result in the original bootstrap and hand that same object, current registered
offer and one-shot original review to the existing installer. A constructible DTO,
arbitrary callback, path or copied review alone cannot enter that host route.

Factor the existing post-acquisition stage/publication body once. The original
acquired handoff consumes its review exactly once and rejoins that body after
Data compatibility and fresh original admission. Normal installation preserves
its one-shot failure semantics and legacy acquisition. The explicit path must
not call ordinary acquire or ordinary network review again. Never copy the stage,
journal, publication/retry or recovery engine. Private helper names may follow
local conventions; these admission, timing and one-shot contracts are frozen.

## Next narrow implementation child and acceptance

**SUITE-06D2B3I2C1B1 — Acquire and hand off one original confirmed request.**
Parent C1B; Implement; depends on completed R1/C1A/C1B. One outcome and one owner:
fresh original-request acquisition through the existing installer, in explicit
source-only composition. Own core/component_acquisition.py,
core/manager_launch_owner.py, core/encyclopedia_installation.py,
suite_core/encyclopedia/bootstrap_entry.py, tests/test_component_acquisition.py,
tests/test_standalone_encyclopedia_update.py and tests/test_encyclopedia_installation.py,
plus the host API/export/evidence. No Qt, profile/enrollment/root-envelope,
toolchain, live feed, actual production archive or Data-schema expansion.

Acceptance uses contained signed feeds and original-owner/process fixtures:

- Waiting and already-applying paths each begin at most once, acquire once and
  use one existing stage/publication engine; cache hits revalidate fresh metadata.
  No root/maintenance lock spans HTTP; no duplicate acquisition during installation.
- Wrong request/root/generation/delegate, stale/replayed offer/review/acquired
  result, changed snapshot/settings/selection/trust/epoch/cache, incomplete Close
  or retained actor refuse at the appropriate pre/post boundary. A fake metadata
  callback alone cannot enter the original host's install route.
- Cancellation and callback-time drift before/during/after transfer/cache hashing
  leave no installation mutation; known attempt cleanup never deletes a foreign
  cache. One-shot review failure cannot be silently retried. Compare retained
  transaction/settings/Data sentinels and stock recovery/abandonment receipts.
- Required same-number maturity identity survives review/stage/saved connection;
  legitimate successful publication does not fail a pre-install-baseline check
  on scope exit. Partial/published failure retains explicit retry/recovery, not
  automatic rollback or released original ownership.
- Ordinary schema2 acquire, pending discovery/revalidation/notifications and
  normal profiles remain held. Existing legacy install, target/recovery launch,
  publication retry and Data guards remain compatible. Exact allowlisted export,
  reverse source patch and affected checks qualify source behavior only.

Compare the affected-path planner with actual consumers, then use focused shared
acquisition/installation/standalone/notification/selection/Manager/Organizer/Data
checks as justified. New UI/native/package/scale/migration gates apply only if
their boundary changes; such expansion is outside B1. Do not total overlapping
427-case prior evidence with new results or infer native completion from fixtures.

## Post-evaluation and limits

The acquisition/continuation/handoff contract is frozen, and B1 is the next
dependency-safe source implementation. No application code, test execution,
environment, acquisition guard or production profile changed in this Plan.
Deterministic documentation checks, source pins and scoped diff review qualify
the planning deliverable. Source receipt: docs/patches/SUITE-06D2B3I2C1B-plan.json.

C remains NOT ADMITTED. Actual production execution needs the exact artifact,
root/profile/custody, toolchain and rollback evidence owned by D2 and final visible/
saved/recovery/package evaluation; B1 cannot close those gates. Product fit: one
fresh request-bound transfer and original installer preserve user authority, exact
lineage and recovery without a second execution or installation authority.

## C1B1 transport prerequisite correction (2026-10-26)

[Exact artifact transport Plan T](EXACT_ARTIFACT_TRANSPORT_PLAN.md) records new
discriminating handoff evidence: the stock metadata-only policy deliberately
refuses schema2 archives before its underlying opener. Keep the existing negative
test; the seven-file C1B1 implementation must not silently widen transport scope.
C1B1 remains incomplete/unpublished, with preimages, WIP.diff and diagnostics in
.tmp/suite06c1b1-20261026-2145. Preliminary legacy passes are not final candidate
acceptance. Syntax/whitespace/reverse patch checks qualify only safe source recovery.
T1 is the next narrow source-only prerequisite: one exact archive URL in a separate
opener, preserving original metadata policy and existing qualified redirects. A
bounded read-only Astra/high review confirmed exclusive initial-URL scope and stock
ephemeral downloader reuse. After T1, reconcile WIP and finish C1B1's entire matrix.
Receipt: docs/patches/SUITE-06D2B3I2C1B1T-plan.json. No artifact network download,
code deployment, acquisition guard relaxation or production profile occurred.
C stays NOT ADMITTED; actual CDN/artifact/rollback/root/toolchain/UI/native/package
qualification remains with existing owners. No runnable checkpoint/version applies.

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

## F numeric floor alignment source complete (2026-10-26)

Public ae0950ea0393fc71ef4498682f1f9422fa6289b1 replaces schema2 staging's duplicate
SemVer/floor decisions with require_component_maturity_upgrade. Numeric floors
include legacy prereleases of that number when the numeric target is higher;
below-floor, equal/downgrade and legacy same-base transitions refuse. Schema1
continues through its existing SemVer branch. Canonical failures remain wrapped
in StagingHold with their original helper cause. Signed metadata/current/prior
custody, staging/journal, code-only Data and original recovery are unchanged.

354 focused cases pass on source and final exact 1,025-member export; reverse
source patch checked. At-floor alpha/beta signed prior fixtures stage and restore
their exact journal and Data sentinel; refused cases leave state unchanged. The
original host's retained floor hold is now an accepted saved/Close/health source
case. Prior hold diagnostics stay retained; counts overlap and are not summed.
Receipt: docs/patches/SUITE-06D2B3I2C1B1F-source-admission.json. No configured CI
executions is not a pass. Internal reuse changes no entrypoint/owner/test location,
so no map rewrite applies. 14 finalized runtime pins still need admission before build.

Next D2C is Plan only for concrete isolated toolchain/offline inputs/recovery;
existing one-wheel approval is cache/hash only. No installation/download authority
is inferred. Actual root/profile/archive/CDN/rollback/toolchain, visible/saved/
native/package criteria remain C/D2 gates, not source successes. No runnable
version/What's New applies. Product fit: metadata and installation use one signed
support/order rule while preserving original decisions, lineage and recovery.
