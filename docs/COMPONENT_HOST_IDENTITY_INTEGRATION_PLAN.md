# Original-host installed identity integration

SUITE-06D2B3I2: Plan complete, 2026-10-26. This is the integration brief for
[the frozen installed identity contract](COMPONENT_INSTALLED_IDENTITY_PLAN.md).
I1's pure helpers are accepted at public 618243148842f38943882de2c162b4ff942091e0;
private documentation base cab097f1. Inspection hashes and owner/update state:
.tmp/suite06d2b3i2-20261026-1747/PLAN_INPUTS.json. One owner, no delegation needed.
No application code or tests change in this Plan.

## Existing owners and direct-consumer map

| Owner | Required integration | Checks and boundary |
| --- | --- | --- |
| suite_core/discovery/component_staging.py | Reuse I1 helpers in explicit opted-in schema2 transaction inputs, payload/active references, journal3 validation, independently signed prior history and recovery. Preserve schema1 defaults, exact paths, locking and original admission. | suite_core/tests/test_component_staging.py and test_component_payload_policy.py; original-admission tests below; disposable files only. |
| core/encyclopedia_connection.py | Append optional release identity to ReaderConnection; strict saved schema2 selection, exact legacy mapping, inventory review retaining expected signed identity. Inventory cannot establish stage. | tests/test_encyclopedia_connection.py; unknown fields/type/schema and changed settings refusal, save/readback/reopen. |
| core/encyclopedia_installation.py | _observe, discover/review/execute, _publish_connection and recover bind complete identity, canonical destination and snapshot equality. Reuse pending publication intent and exact prior settings. | tests/test_encyclopedia_installation.py; stale review and publication retry without repeating code transaction. |
| core/encyclopedia_update_binding.py | _installed follows original bounded signed history; snapshots and confirmed request identities include current schema/stage. Compatibility/Data read obligations remain independent. | tests/test_standalone_encyclopedia_update.py and test_encyclopedia_update_data_contract.py; prior signed origin, stale hashes and code-only recovery. |
| core/encyclopedia_update_check.py | Adapt authenticated current snapshot to InstalledOfferContext; notification observation equality and update selection compare full identity. | tests/test_encyclopedia_update_check.py; same-number promotions, changed/pending/unknown/conflicting owner, cancellation. Notification grants no install authority. |
| suite_core/encyclopedia/bootstrap_entry.py | update_observation, _verify_publication_request and recovery selection reuse exact current reference/connection conversion. Remove version-only path reconstruction in the opted-in path. | tests/test_standalone_encyclopedia_update.py; original request/owner, save-only retry and independently signed prior recovery. |
| core/manager_launch_owner.py | _enrollment_close_state and settle_standalone_encyclopedia_update use full selected identity and existing original custody/drain/native-health checks. | tests/test_manager_component_stage_scope.py, test_encyclopedia_root_custody.py and standalone update cases; wrong root/epoch/native actor cannot settle. |
| suite_core/manager/bootstrap_entry.py | Existing NormalOwnerRoute and delegate remain the route, with no parallel stage authority or new protocol unless an exact consumer mismatch is demonstrated. | Relevant original Manager stage/delegate regressions; do not add a second installer or broad Manager refactor. |
| tools/verify_encyclopedia_root_release.py | Existing signed outer-root schema1 envelope and inventory checks remain independent from the inner Reader reference. No assumption that new inner identity qualifies an outer schema2 release. | tests/test_encyclopedia_root_release_verification.py; root envelope integration/actual archives remain blocked until separately admitted. |
| core/organizer_installation.py | Shared staging consumer retains legacy defaults and its own payload policy. No enrollment in new Reader host mode. | Existing Organizer installation and payload-policy regressions on affected staging inputs; no backend/resource scan or launch. |
| core/swarm_companion_installation.py | Scope correction: separate backup/publication service, no component_staging import. | Not an affected caller; no Swarm checks or changes are claimed. |

The inspected stock functionality already provides origin authentication, lease/
root exclusion, signed history, atomic staging, immutable publish, saved connection
intent, native health and rollback. I1 supplies the missing canonical identity.
No additional framework, observer registry, installer or generic migration is
justified. New adapters only bridge those exact existing owners.

## Shared transaction contract and next implementation

**SUITE-06D2B3I2A — Integrate explicit stage-aware staging/recovery (Implement).**
Depends on I1/I2. Start from isolated public 61824314; own only
suite_core/discovery/component_staging.py, suite_core/tests/test_component_staging.py
and API/export/evidence. A single owner previews affected checks before coding.

Expose explicit release schema/maturity expectations on the existing transaction
entrypoints, defaulting exactly to legacy. Partial/mixed or noncanonical inputs
hold before writes. Independently verify manifest/signature/trust with exact
component, schema, version, channel, maturity and platform before constructing a
new reference. Never accept I1's DTO alone as installation authority. Use the
original ComponentStageAdmission and its fresh preflight/exclusion checks.

Journal3 retains existing schema2 fields and prior-journal custody, with a new
target reference. Legacy journals1/2 stay exact. Before can be absent, legacy or
new; it must have independent signed provenance. Use the same bounded history,
not a target signature to authenticate the previous release. New-schema payload
reads must be paired with an authenticated matching reference; structural fields
and a valid inventory alone cannot admit stage. Do not silently enable new reads
for old callers with missing expectations. Finalize the smallest compatible
argument threading within this owner, retaining current old entry behavior.

Select upgrade rules through the existing signed schema2 ordering/floor policy;
never legacy SemVer alone for same-number maturity promotion. Reuse
ComponentReleaseIdentity.compare and the signed numeric supported_from floor;
do not import acquisition into staging (acquisition already depends on staging).
Retain explicit legacy transition checks from the accepted selection contract.
Distinct immutable
Apps/component/schema2/numeric/maturity targets must be absent before publication.
Retain existing no-overwrite/refusal, root/path/payload guards and exact readback.
No new package extractor or generic Data transaction. Recovery restores exact
prior reference and signed journal bytes; promotion is separate from explicitly
approved code rollback. Preserve prior code and all Data.

Acceptance: prove legacy update/recovery remains unchanged, schema1->schema2,
alpha->beta->stable, later numeric release, equal/downgrade/schema regression
holds, occupied destination refusal, wrong signature/stage/digest/platform/owner,
stale active token and cancellation. Exercise staging-created/member-extracted,
before/after immutable publish, activation-pending/activated, health/rollback and
repeated recovery readback. Test recovery with signed legacy and schema2 priors,
missing/tampered history and bounded chain. All failures retain evidence and leave
Data intact; use synthetic archives and existing disposable fixture keys.
No acquisition/host/profile changes, real network/key, launch or transfer-guard
removal. Source/export/regression success is this child's completion boundary.

## Host binding child

**SUITE-06D2B3I2B — Bind original-host saved identity and freshness (Implement).**
Depends on A. Own the six required host/connection/notification/Manager-owner files in
the map plus their direct named tests; Manager bootstrap edits only for a proved
argument/route mismatch, with separately recorded exact scope. Use completed A
as the baseline, not mixed private sources. Reuse I1 conversion and the original
stage/recovery route, retaining schema1 positional/default compatibility.

Connection2 contains exact schema/release-schema/version/maturity/directory and
signed release/inventory digests as frozen by B3I. review_directory may preserve
an authenticated expected stage but never manufacture one from an inventory or
directory. Current snapshot tokens include current reference, journal, settings,
release/trust and original owner/generation. Initial binding identity alone is
insufficient. Saved selection and original independently signed prior remain
exact after reopen; changed pending/unknown/conflicting states hold.

Keep notification checks available with a running Reader where existing policy
permits; replacement still requires original normal Close/drain/maintenance
exclusion. Publication retry is save-only, bound to full original target or
independently signed prior, request identity and journal. Manager settlement must
compare full selection, not just software_version. No inferred stable stage,
hidden automatic selection or replay of an uncertain mutation. Schema2 acquisition
stays held; source tests may exercise existing contained acquired-fixture seams
but cannot claim the real acquisition-to-host path ran.

## Connected evaluation and activation boundary

**SUITE-06D2B3I2C — Evaluate connected original-host identity/recovery (Evaluate).**
Depends on A/B. Reuse matching checks, then qualify real entry through visible
review/confirmation, normal Close, original transaction, saved completion/reopen,
publication retry and explicitly confirmed recovery on synthetic libraries. Apply
the affected UI journey and New User Workflow Test, with exact source/artifact
pins and reviewed captures, small and 1080p states where affected. Exercise
same-number promotion and prior-stage recovery, original actor drain/custody,
startup/failure and held Close without substituting injected handlers for entry
evidence. Source checks, native evidence, package evidence and human/hardware
criteria remain separately recorded. Do not schedule a blind full-suite cycle.

This plan does not remove the transfer guard or authorize a bypass in production.
If the connected path needs it, record the exact admission blocker and create a
bounded implementation child only after its prerequisites are evidenced. Actual
producer/feed/trust/profile/root-envelope, B2T dates, D2C toolchain, D2D rollback
archives/custody and final seven frozen source pins remain open. Root schema1
metadata and an old published release are not proof of a compatible rollback.
Use the stock public-source workflow for clean code patches and preserve failed
evidence. Packages require guarded recovery with actual retained archives and
applicable smoke/startup/Close/saved-state/UI/readback checks before publication.

## Evaluation and handoff

The source trace covers original observation, staging/reference, saved selection,
publication retry, Manager settlement, retained recovery and root-verifier owners.
It confirms the need for argument/identity propagation without reopening B3I's
settled formats. Planning checks are documentation validation and scoped diff
review only; no runtime or visual acceptance is claimed. No version/What's New
change applies to this document-only result. Product fit: preserve signed identity
through updates and recovery using original authorities, with no broader Data or
execution authority. Next: I2A's bounded staging/recovery implementation.

## I2A handoff (2026-10-26)

Explicit backend integration is qualified at public e26b0996 (runtime d621d7e6),
with 524 contained cases and unchanged-runtime-pin reuse after API-doc reconciliation.
[The implemented API](COMPONENT_STAGE_IDENTITY_RECOVERY.md) retains original admission
and legacy defaults. Next B owns host connection/current observation and publication
settlement; schema2 acquire remains held. Root/native/rollback qualification is open.

## B ownership split and exact helper mismatch (2026-10-26)

B remains incomplete. B1 owns saved Reader selection persistence in
core/encyclopedia_connection.py and its direct tests, then B2 completes the
dependent original-host/current observation/publication/Manager scope. B1 accepts
the explicit expected identity but does not infer signed stage from inventory or
enable the new helper route. Unknown legacy selection fields hold promotion rather
than being pruned. Original settings backup/readback/stale guards remain reused.

Source inspection found the conditional Manager bootstrap mismatch anticipated
above: its normal helper constructor requires exactly directory/inventory/version/
program/settings_path and string values. Full schema2 context cannot silently pass
that legacy shape. B1 therefore holds schema2 RootReaderSelection.context. B2 must
bind a strictly validated full context from the original selection and extend
only that existing bootstrap check; no new protocol/installer or relaxed custody.
The exact inspected baseline is public e26b0996. This dependency split keeps one
reviewable persistence outcome separate from its original-host integration.

## B1 saved selection handoff (2026-10-26)

B1 is qualified at public 449bb106 with 280 export cases, including 36 new selection
checks. [Saved identity API](READER_SELECTION_IDENTITY.md) does not authenticate
publisher stage from inventory. The original helper context explicitly holds
schema2, so no identity is silently dropped into the legacy five-field route.
Next B2 completes the dependent original-host integration; parent B remains open.
Eight frozen runtime pins now differ from D1, adding encyclopedia_connection.
Final build/native/visual/actual rollback and acquisition gates remain separate.

## B2 original-host source handoff (2026-10-26)

Public 54bab2ae qualifies explicit original-host format support with 350 export
cases. Parent B is complete for backend source only. [Implemented API](READER_HOST_IDENTITY.md)
retains independently signed history/current saved equality and full publication/
Manager settlement. Exact helper shapes preserve selected identity without granting
publisher trust; original native custody and Data compatibility remain separate.
A bounded read-only Astra/high review confirmed this authority distinction; it
added no capability flag/registry or blanket signature requirement to manual legacy
selection. schema2_identity selects a supported format and never asserts ownership.

C is next, starting with exact admission evidence rather than a native retry:
acquisition remains held, confirmed requests make observations pending, normal
profiles/flat-root enrollment and root envelope are unchanged, and toolchain/
genuine rollback custody remain open. Later request revalidation must bind that
exact original request without a generic pending bypass. Fourteen runtime pins
now differ from D1; finalize/reverify before building. New mismatch status/helper
constructor/publication tests are component evidence; actual UI/native/package
and same-number visible maturity labels remain unqualified until C.

## C admission evaluation (2026-10-26)

[The admission result](READER_CONNECTED_ADMISSION_EVALUATION.md) is NOT ADMITTED;
C remains incomplete. Source members are exact, but the contained probe proves
two separate holds: schema2 acquisition and pending original-request revalidation.
No extra requests/cache entries occurred and stale offers cleared. C1 now plans
the owner-bound read-only revalidation contract; no generic pending bypass or
transfer activation. Existing D2 owns compiled root/child/enrollment/profile and
root envelope; actual toolchain, archives/custody, UI/native/package gates remain.

## C1 launch-projection correction (2026-10-26)

B2/B source completion is reopened by the [C1 static counterexample and plan](ORIGINAL_REQUEST_METADATA_REVALIDATION_PLAN.md):
launch_standalone_encyclopedia still builds a four-key schema1 expected target,
which cannot equal a seven-key schema2 selection. R1 owns only that original-owner
projection and refusal/legacy regressions. The existing source evidence is not
discarded or relabeled as native proof. C1 metadata-only planning is complete;
its implementation follows R1 and leaves acquisition/profile activation held.

## B2R1 source rework complete (2026-10-26)

Public 58cdcd6f32d184ac644d2346dce28eb37fa97dce replaces only the original launch target's
legacy projection with connection_from_release and preserves the complete current
selection for recovery. Typed registered request/record/phase checks precede offer
access; full selection/release equality precedes attempt persistence. Existing
custody, Close/drain, health and acquisition holds remain. 196 focused tests pass
on source and exact 1,025-file export (overlapping evidence, not additive).
Retained first-run failures were fixture owner-marker misuse, corrected by using
the canonical persisted record and asserting exact refusal reasons. Injected
schema2 cases stop before native launch; no production activation is claimed.
The reverse patch and parent verify source recovery without touching Data.
C1A follows the frozen metadata-only plan; C stays NOT ADMITTED. No runnable
checkpoint/version/What's New or managed-environment change applies.

## C1A metadata-only source result (2026-10-26)

Public 39cfa4f3f9ce50f0d05ba107045bbe51d94425ec implements the three frozen methods in
the existing acquisition, original DeploymentOwner and standalone bootstrap owners.
The shared selector leaves live observation checks with its ordinary callers;
their normal pending refusals remain. The explicit route binds the original offer,
context, owner/request/generation/custody, applying phase, signed snapshot and typed
Manager delegation before/after HTTP. Cache/trust/offer/epoch/cancel checks repeat
after callbacks. Failures invalidate offers. Success returns None, never a permit.
Original required normal Close receipts stay exact; a fresh already-idle request
does not adopt an earlier abnormal exit. No artifact/cache attempt, observer rewrite,
apply/acquire/profile wiring, native launch or Data/settings/journal mutation added.

427 focused cases pass on the final exact 1,025-file export; reverse source patch
checked. Existing/new signed feed and original-host fixtures retain their declared
crypto/process injection limits. Earlier fixture-only failures and superseded source
checks are retained in docs/patches/SUITE-06D2B3I2C1A-source-admission.json; counts
overlap and are not summed. CI has no configured executions, not a CI pass.
Navigation update adds no new errors to the private map's existing missing public
source references. Frozen build pins require final reconciliation, not speculative
native retry. No runnable checkpoint/version/What's New applies to this opt-in API.

C stays NOT ADMITTED: schema2 acquire still refuses even after metadata success.
Next C1B is Plan only for exact original-request continuation/transfer admission:
the request is already applying after begin, so ordinary apply must not begin it
again or reset pending state. Reuse stock owners and preserve original exclusion,
stale guards/cancellation/recovery. Existing D2 owns compiled root/child/profile,
toolchain and actual artifact/rollback gates; native/UI/package acceptance is open.
Product fit: fresh public metadata review preserves original authority and recovery
without turning a notification or callback into installation permission.

## C1B acquisition admission plan complete (2026-10-26)

[Frozen original-request acquisition/handoff plan](ORIGINAL_REQUEST_ACQUISITION_ADMISSION_PLAN.md)
reuses public 39cfa4f3 source, stock artifact/cache transport and original installer.
The exact applying request must not begin twice or acquire twice; metadata checks
remain outside the existing locked component stage. Shared identity/custody/Close
checks survive publication, while unchanged baseline belongs in preflight before
mutation, never successful scope exit. A bounded read-only Astra/high review
confirmed this source-backed split; no new lease, installer or generic pending flag.
Next C1B1 owns the seven-file explicit source-only acquisition/one-shot handoff
outcome. Ordinary schema2 acquire and pending callers remain held; actual signed
target/root/archive/rollback/toolchain/profile and native/UI/package gates remain
with D2/C. Plan receipt: docs/patches/SUITE-06D2B3I2C1B-plan.json. No application
code/tests, environment, Data or production execution changed; C is NOT ADMITTED.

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
