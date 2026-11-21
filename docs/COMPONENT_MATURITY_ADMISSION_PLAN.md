# Numeric version and maturity admission plan

SUITE-06D2B Plan, 2026-10-26. Source baseline:
`ba14cd09afc845f515cff9acbcdc97a27063f7c2`, continuing accepted D1
`eab39d7e63b9d01b4c4dfefcceb5d131ea4184a8`. This is a planning deliverable,
not an implemented wire format, release decision or build admission.

## Reuse and exact blockers

`core/component_release_identity.py::ComponentReleaseIdentity` already validates
canonical numeric version plus alpha/beta/stable, renders a./b. labels and
compares numeric tuples then stage rank. It is currently presentation-only;
its legacy display mapping must not become authority to rewrite signed history.
Reuse it and `release_contract.py::SemVer`, the existing raw-byte RSA verifier,
strict component envelope parser, package producer and acquisition service.
There is no need for another release registry, signer, installer or downloader.

In this exact cohort:

- `tools/build_component_package.py::build_package` derives wire channel from
  `version.prerelease`; numeric 0.4.0 therefore emits stable.
- `suite_core/discovery/component_release_signature.py::verify_component_release`
  accepts only schema 1's exact keys and binds beta to a prerelease suffix.
  Shared `release_contract.py::verify_release_manifest` accepts only schema 1.
- `suite_core/discovery/github_component_releases.py::discover_component_ids`
  and `discover_releases` bind GitHub prerelease to tag SemVer, compare versions
  before metadata acquisition and select at most one candidate. Numeric Alpha
  cannot be repaired by a display-only change or a later signature parser.
- `core/component_acquisition.py::ExactComponentOffer` binds suffix/channel and
  `<component>/v<version>` tags; its retained expected identities and rechecks
  currently carry no signed maturity. `core/encyclopedia_update_check.py` passes
  only installed version into discovery. Same-number promotion loses its stage.
- `core/application_update.py::ApplicationUpdateService._release_payload` also
  filters prerelease tags by suffix. That main-application path is a separate
  consumer; component support must not silently enable it.

Thus the proposed numeric 0.4.0, Alpha, display a.0.4.0 is still unadmitted.
Existing beta is a prerelease *feed*, distinct from Beta product maturity.
The D2 profile's shape/trust validation does not establish wire compatibility.

## Frozen compatibility boundary

Keep schema 1 behavior, signed bytes, suffix semantics, tags and historical
artifacts unchanged. Unknown schemas and extra keys remain refusals. Schema 2
is an explicit opt-in component envelope, with schema 1's fields plus signed
`maturity`, one of alpha/beta/stable. Its `version` is canonical numeric only;
alpha/beta map to wire channel beta, stable to stable. No unsigned maturity or
display-prefix parser fallback is permitted. The existing signature envelope,
algorithm, public trust, platform, component and exact artifact pins are unchanged;
authenticate original bytes, never rewritten schema-1 bytes.

For schema 2, `supported_from` is canonical numeric and defines a numeric floor
including every maturity of that number. It does not attest catalog/schema or
data compatibility; those independent admission/recovery contracts still apply.
Schema 1 retains its existing SemVer lower-bound semantics. No cross-component
ordering, legacy relabeling or automatic historical counter mapping is allowed.

Within schema 2 compare numeric tuple, then alpha < beta < stable. Equal numeric
and stage is not an upgrade; build IDs and differing hashes cannot supersede it.
Refuse conflicting bytes for the same exact delivered identity. Reject same-number
maturity downgrades. A higher numeric version may be selected only on the chosen
feed and after ordinary compatibility checks. Stable selection excludes Alpha
and Beta; prerelease selection follows the existing explicit beta-feed policy.
Legacy-to-schema-2 transition requires a strictly higher numeric version; a
same-base legacy suffix to schema-2 transition is held rather than guessing a
mapping or erasing a legacy counter.

The planned schema-2 GitHub tag grammar is
`<component>/releases/schema2/<numeric>/<maturity>`; retain exact release/asset IDs,
URLs, hashes and stage-specific asset names. It cannot collide with legacy
`<component>/v<semver>`. Tags/listing flags are locators only. Discovery must
authenticate candidates before authoritative stage ordering and must not discard
same-number candidates using the old SemVer prefilter. Bind schema and maturity
through offer expectation, acquisition recheck and installed observation. A
missing installed stage holds schema-2 comparison; notes or labels cannot infer it.
No old client is claimed compatible. Do not enable a new feed/profile before its
new-reader path and stale/old-reader refusal are qualified end to end.

## B1 acceptance boundary (implemented source only)

Single primary owner; isolated accepted source. Implement only dual-schema signed
component admission and the explicit identity/comparison seam in
`release_contract.py`, `core/component_release_identity.py`,
`suite_core/discovery/component_release_signature.py`, and their existing focused
tests. Reuse raw signature verification; default root/main-app schema admission
remains schema 1. Only the component verifier may explicitly opt into schema 2.
Schema-2 calls must supply expected maturity and bind it exactly. Preserve
schema/maturity in the verified component result without changing existing
schema-1 caller semantics. Old callers without those expectations must refuse
schema 2. This child grants no discovery, packaging or installation capability.

Acceptance: immutable schema-1 fixtures and strict root/main-app exclusions;
synthetic signed schema-2 alpha/beta/stable success through explicit component
expectations; numeric/stage and supported-floor matrices; mixed legacy transition
holds; signature/key/component/platform/artifact/channel/stage mismatch refusals;
unknown schemas/keys and noncanonical versions refused; exact imported origin,
source inventory, self-review and code-only recovery. Use existing disposable
fixture signatures only. No native launch, real signing or installation.

Later linked boundaries stay separate: producer/profile/notes version agreement;
versioned discovery/exact offers and installed-stage observation; then integrated
old/new feed update/refusal and recovery evidence. They depend on B1 and require
their own bounded child before edits. Standalone root metadata uses its separate
root envelope: admit its new-format counterpart explicitly in that integration
child rather than weakening the D2A historical root verifier. Main-application
updater migration is also separate. D2C toolchain and D2D actual rollback custody
remain independent; the cached wheel is not installed.

Planning validation used the pinned source owners and existing accepted identity
policy; it ran no application or native tests. Functional, packaged and actual
rollback qualification are all still open. Product fit: preserve ordinary update
clarity and immutable recovery identities by extending existing signed owners.

## B1 source result and next producer-input boundary (2026-10-26)

B1 is implemented at public 1797af66e94e329543794bb22d6e73ccabb1ebc6;
[the source contract](COMPONENT_MATURITY_ADMISSION.md) records the explicit API.
The signed schema2 adapter and pure ordering gate pass 240 exact-export checks,
including unchanged schema1/default-root/acquisition behavior. These counts are
one final exported run; the earlier 182-case source run is not added to it.
Existing callers and native profiles are not activated. No main-app, producer,
feed, exact-offer or installed-stage migration is implied.

Next is SUITE-06D2B2 Plan: choose the existing producer's explicit source/runtime/
module/notes maturity input and mismatch refusal boundary, preserving legacy
output. Its deliverable must be a concrete input schema, owner/consumer map,
pre-output check matrix and narrow implementation child. It must not renumber
releases, infer stage from a label or silently expand into feed/native integration.
The current B1 changes invalidate three old finite-source hashes; identity is
already in the frozen source membership, so no new dependency is missing.
Re-admit the final source pins before native build, not after every source edit.

## B2 planning handoff (2026-10-26)

The next producer boundary is frozen in [the producer identity plan](COMPONENT_PRODUCER_IDENTITY_PLAN.md).
It reuses existing source/module/history stage fields and defines exact notes,
baseline and pre-output checks. B2 is planning-complete; B2A owns implementation.
Source remains 1797af66, and existing build/runtime admission holds remain open.

## B3 discovery planning handoff (2026-10-26)

[The discovery contract](COMPONENT_MATURITY_DISCOVERY_PLAN.md) records the exact
candidate/authentication/offer bounds. A stock pure probe shows the originally
planned /releases/v2 marker makes legacy all-component parsing hold; /releases/schema2
is safely ignored. The unshipped grammar above is corrected on that evidence;
no public tag or artifact is rewritten. B3A is the next pure locator/URL child;
B3B and B3I retain authenticated service and stage-aware installation ownership.
