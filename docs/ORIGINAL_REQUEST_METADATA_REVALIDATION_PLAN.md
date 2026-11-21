# Original-request metadata revalidation plan

SUITE-06D2B3I2C1, Plan complete, 2026-10-26. Public source baseline
54bab2ae3f483fc44193dde85c08fafdcf43beb4; private documentation ce423830.
Source pins and a new launch-projection finding are retained in
docs/patches/SUITE-06D2B3I2C1-plan.json. No application code, test or runtime state
changes in this deliverable. One coordinator; no new worker needed.

## Reuse and exact gap

The [C admission audit](READER_CONNECTED_ADMISSION_EVALUATION.md) proved that a
confirmed request's pending observation blocks stock revalidation independently
of the schema2 artifact guard. Keep both normal protections.

ComponentAcquisition._select_metadata already fetches bounded exact metadata,
checks repository/asset/identity/trust and original signed bytes, and returns a
read-only selection. _revalidate_metadata adds current offer/epoch, live installed
context and failure invalidation. DeploymentOwner already owns the exact confirmed
request, original subject/lease/generation, normal Close/drain and applying phase.
Bootstrap owns the existing acquisition and any typed Manager delegation.

The missing piece is an explicit metadata-only review for that original request.
No new installer, observer registry, token authority or generic allow-pending flag
is justified. Do not change the global observer, copy the whole acquisition
pipeline or silently rewrite pending=False.

## Frozen API and authority map

| Owner/API | Contract |
| --- | --- |
| ComponentAcquisition.revalidate_exact_metadata(offer, *, check_current, should_cancel=None) | New metadata-only service method; requires explicit callable check_current. Reuse registered offer identity/epoch, trust/cache-owner/cancel checks and _select_metadata with the offer's original immutable installed context. Require one identical authenticated selection. No installed-state authority or permit is returned. |
| DeploymentOwner.check_standalone_metadata_request(subject, request) | New short serialized checker over original state only. Reuse _standalone_encyclopedia_owned and assert_standalone_custody; require exact registered typed request, original generation, record identity and applying phase, no component stage, no unretired Reader actor/attempt, and binding.current()==request.current. Do not begin an operation, poll/persist a new phase or manufacture drain evidence. |
| StandaloneEncyclopediaBootstrap.revalidate_confirmed_metadata(request, *, delegate=None) | New explicit wrapper; request must be self.request and the owner's original registered request, acquisition is self.acquisition. The callback invokes the owner checker, rechecks exact captured Manager delegation where applicable, and compares fresh full observation identity fields/token with the original offer context while retaining the live pending=True state. Invoke only the metadata method, never apply/acquire/install. |
| Existing normal APIs | discover/revalidate_offer/notifications retain live pending rejection. acquire keeps its unconditional schema2 guard. Existing confirm/begin/cancel/recovery/native settlement states remain unchanged. |

The metadata method proves fresh public metadata against an already registered
offer. A caller-supplied callback is not by itself a lease; only the original-host
wrapper supplies the existing owner checks. A fake callback can establish no
installation/ownership authority and cannot remove the artifact guard. Return
None on success, never a new offer, execution receipt, permit or serialized token.
The old offer retains production_install_authorized=False.

## Check ordering and failure behavior

1. Validate explicit metadata mode, callable, exact registered offer object and
   original discovery epoch/context/trust. Check current cache owner and cancellation.
2. Invoke check_current before requests. Recheck service epoch/offer/trust after
   the callback, since callbacks cannot be assumed to leave service state unchanged.
3. Reuse _select_metadata against the original offer context; compare original
   bytes, verified release, locator/IDs/assets, repository and exact expectation.
   No artifact request, acquired-cache lookup, attempt directory or disk cache write.
4. Recheck cancellation and invoke check_current again. Require the same current
   registered offer/epoch/trust/cache owner after callback and before success.
5. Any failure, including callback/cancellation or post-request owner drift, uses
   the existing canonical offer invalidation behavior. A tiny shared invalidation
   helper is allowed to deduplicate existing/new paths; no second cache authority.
   Failure returns no successful review and never retries automatically.

The owner checker may run only after the existing begin method has established
applying with acknowledged normal Close/drain. It validates the existing drained
state (no native actor/attempt or close-held Reader) and original attempt receipt
where normal_close_attempt is present. It cannot turn waiting_for_close, recovering,
already settled, partial publication or unknown custody into metadata permission.
Already-idle requests retain the existing positive nonrunning evidence. Fresh
signed current state includes settings/journal/release/selection and trust bindings.

Do not hold a new root mutex or maintenance scope across HTTP. Reuse short existing
owner/readiness checks before and after the serial worker's metadata operation;
Stop remains the existing cancellation event. Existing original-custody/delegation
readback is retained, not replaced with a bool. This feature creates no new owner
coordination phase and writes no request/settings/journal/payload/Data state.
Any later mutation independently re-admits original owners and stale guards.

## Independent source correction before this implementation

Static AST inspection found another version-only projection in
DeploymentOwner.launch_standalone_encyclopedia: the non-recovery expected mapping
always has schema_version=1 and only four legacy keys. A schema2 selection has
seven keys, so exact equality necessarily refuses it before launch. This is a
safe workflow hold, not a successful schema2 launch or an unsafe native attempt.
The earlier B2 source checks did not cover that target branch. Their bounded
350-case evidence is retained; B2/parent B require narrow rework before completion.

**SUITE-06D2B3I2B2R1 — Bind full original target in Reader launch (Implement).**
Own only core/manager_launch_owner.py and tests/test_standalone_encyclopedia_update.py
plus API/export/evidence. Reuse connection_from_release for the original confirmed
target; recovery keeps request.current.selected.mapping(). Check a missing/foreign
request, exact record identity and held phase before dereferencing its offer.
Retain original release digest, custody, original selected program/actor and all
launch/Close/health checks. Do not relax a guard to make launch pass.

Acceptance: legacy target/recovery remain compatible; exact schema2 target mapping
can reach the existing original launch admission; same-number wrong stage/digest/
directory and missing/foreign request refuse before actor creation; waiting-for-Close
and retained ownership still hold. Use existing contained original-owner fixtures,
label injected branch checks as component evidence, and retain no native claim.
Run affected legacy/host/selection checks on an exact clean export and preserve
reverse source recovery. This rework has priority over the metadata API child.

## Linked metadata implementation child

**SUITE-06D2B3I2C1A — Implement owner-checked metadata-only review (Implement).**
Depends on this plan and completed R1. Use R1's accepted public baseline. Own only
core/component_acquisition.py, core/manager_launch_owner.py,
suite_core/encyclopedia/bootstrap_entry.py, tests/test_component_acquisition.py and
tests/test_standalone_encyclopedia_update.py plus API/export/evidence. Single owner.
Do not wire the new method into apply/acquire/install or normal profiles in this
child; activation remains a separately admitted connected change under C/D2.

Prove exact success via original request checks, normal pending discover/revalidate/
notifications still held, wrong request/root/generation/delegate/phase or changed
signed current snapshot rejected before requests, cancellation/replay/offer epoch/
cache-owner/trust changes, raw metadata/asset/ID/new-highest drift, and post-request
owner change clearing the offer. Check zero artifact requests/cache writes and no
normal observer mutation. Guard tests must still show schema2 acquire refuses even
after successful metadata review, including a fake low-level callback. Reuse real
fixture signatures/fake HTTP and existing original-owner fixture routes; distinguish
their coverage from native/UI/package acceptance. No blanket full-suite rerun.

C remains NOT ADMITTED. D2 retains compiled root/child/enrollment/profile and outer
root-envelope admission; toolchain installation authority, genuine rollback custody,
dates, final source pins and actual visible/native/package journeys remain open.
No app version/What's New applies to this source-only planning result. Product fit:
keep original request/data/recovery authority while reusing stock metadata checks.
Next action is R1, then the frozen metadata-only implementation child.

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
