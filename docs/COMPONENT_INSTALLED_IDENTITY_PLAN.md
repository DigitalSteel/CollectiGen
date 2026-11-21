# Stage-aware installed identity and recovery plan

SUITE-06D2B3I, Plan complete 2026-10-26. This freezes a source contract, not
installation admission. Private baseline cd5806bf; metadata API baseline public
b8849acc22ef4ceb310e3505cf6cb464c78aa701. Inspection hashes are retained in
.tmp/suite06d2b3i-20261026-1647/PLAN_INPUTS.json. One coordinator; no worker needed.

## Reuse and exact gaps

| Existing owner | Evidence and unmet requirement |
| --- | --- |
| core/encyclopedia_update_check.py::EncyclopediaUpdateObservation | Version/owner/identity/pending only; its legacy version parser cannot identify signed schema2 maturity. Preserve notification-only authority. |
| suite_core/encyclopedia/bootstrap_entry.py::StandaloneEncyclopediaBootstrap.update_observation | Uses binding identity plus version/request/phase; derive freshness from the current signed snapshot and original owner, not a new observer registry. |
| core/encyclopedia_update_binding.py::_installed | Already verifies origin, active reference, journal, retained signed history (32-link bound), selected inventory and saved settings. Reuse this chain for installed stage; directories and display labels cannot authenticate it. |
| core/encyclopedia_installation.py::EncyclopediaInstallation | Existing review/execute/recovery and pending connection publication; destination and stale review currently bind only version. Reuse original ComponentStageAdmission; never another installer. |
| suite_core/discovery/component_staging.py | payload exact legacy reference keys/path; stage and validate_journal infer channel from a hyphen. Existing immutable destination refusal, atomic journal and rollback are the transaction owner. |
| core/encyclopedia_connection.py::ReaderConnectionStore | Saved schema1 carries directory/inventory/version; cannot distinguish signed same-number stages. Preserve stale settings guard and publication readback. |

The stock path for schema1 already works and remains unchanged. Existing
ComponentReleaseIdentity validates canonical numeric/maturity ordering; the
public verify_component_release authenticates original bytes with explicit
expected_maturity. Existing InstalledOfferContext consumes an observation token
but grants no ownership. The missing requirement is a single exact persisted
identity shared by these owners; pure helpers belong with component_staging,
not another acquisition, lease, installer, updater or generic registry.

## Frozen identity and persistence rules

1. Keep legacy references byte-compatible: component_id, version, directory,
   inventory_sha256, with Apps/<component>/<exact-legacy-version>. Absence of a
   new discriminator is legacy only; never infer schema2 or stable from it.
2. New references use schema_version=2, release_schema=2, component_id, version,
   maturity, directory, inventory_sha256 and release_sha256, with an exact key
   set. Reference schema and signed release schema remain distinct concepts.
   Require canonical numeric version, alpha/beta/stable, lowercase SHA256 values
   and existing typed component/platform validation. Reject bool-as-int,
   unknown/missing fields, aliases, traversal, case variants and mixed schemas.
3. Canonical new destination: Apps/<component>/schema2/<numeric>/<maturity>.
   Compute it from validated signed identity only. Alpha/Beta/Stable at one number
   coexist without mutation; existing destination always refuses replacement.
   Root, origin, payload-policy guards and Data separation stay authoritative.
4. release_sha256 is the digest of the verified original release manifest.
   inventory_sha256 must equal its signed artifact portable-manifest digest.
   The inventory stays schema1 with numeric software_version; it alone cannot
   prove stage. Journal signature plus exact reference bind stage, platform,
   inventory and release digest; never synthesize this evidence from filenames.
5. Journal schema3 is the existing journal schema2 shape/phase machine with
   target using the new reference; before may be absent, legacy or schema2.
   Retain original manifest/signature and prior_journal custody. New journal
   validation selects explicit signed channel/maturity rather than '-' inference.
   Legacy journal schemas1/2 retain their original interpretation. Recovery walks
   the same bounded independently signed prior history; no automatic migration.
6. Saved ReaderConnection schema2 carries directory, inventory_sha256, version,
   release_schema, maturity and release_sha256 plus schema_version=2. It must
   agree with the authenticated active reference; settings are a selection,
   never release trust. Preserve exact schema1 serialization for legacy callers.
   New snapshots and review equality bind all identity fields and settings digest.
7. Observation tokens hash canonical current active/journal/settings/release
   identities plus the original owner/generation context already validated by
   the host. Recompute for discovery, review and execution; never use only the
   initial binding hash. Missing owner, unknown/conflict, activated-but-unhealthy,
   pending transaction or publication holds. Metadata checks may retain the running
   reader; executable replacement still requires its existing drain/exclusion. Include
   trust and original-root validation through existing owners, not a new lease.

## Transition, refusal and recovery acceptance

Use the existing signed candidate policy for schema1-to-schema2 floors and
numeric/stage promotion; never translate legacy display history into release
identity. Schema2-to-schema1 and equal/downgraded identity hold. A code rollback
may restore an independently authenticated prior stage only via explicit original
recovery; it is not ordinary upgrade selection. Keep Data and inverse receipts
untouched and retain both immutable code directories and original signed journal.

Before any later activation, prove same-number alpha->beta->stable across review,
acquisition, staging, saved selection and restart; two roots/changed owner, stale
settings/reference/trust, tampered stage/digest, unknown schemas and occupied paths
must refuse without writes. Exercise failpoints before/after immutable publish,
activation and saved-connection publication, pending reopen/retry and explicit
rollback to both legacy and schema2 priors. No guessed stage on rollback, no
deleting prior code or Data restore. Genuine package archives and signed retained
rollback custody remain D2D criteria; fixture signatures establish source behavior.

## Linked children and bounded next action

**SUITE-06D2B3I1, Implement (next): pure identity/reference rules.** Depends on
this frozen plan and B3B1. Start from isolated public b8849acc. Own only pure
helpers in suite_core/discovery/component_staging.py and focused cases in
suite_core/tests/test_component_staging.py plus API/export/evidence declarations.
Reuse ComponentReleaseIdentity and the verified release DTO. Qualify deterministic
legacy/new identity validation, serialization, stage-separated relative destination,
signed digest/identity agreement and unchanged legacy bytes. Do not route existing
payload/stage/recovery entrypoints to new helpers yet; no file writes or real
network. Keep schema2 acquire unconditionally blocked. Run affected contained
staging and signature regressions on the exact stock export, inspect consumer
compatibility and retain source rollback before a narrow public source push.
If export membership lacks an existing dependency, record/re-admit it rather than
expanding to installation. No model-setting inspection; single-owner routing.

**SUITE-06D2B3I2, Plan (after I1): original-host integration.** Freeze the exact
change-to-check map for journal3, saved connection2, snapshot/notification context,
bootstrap/Manager delegates, original-root verifier and direct consumers, including
startup/Close, recovery and package-read boundaries. Assign implementation under
its own child after that map; I1 is not permission to wire those consumers.

**Activation remains blocked.** Neither child removes acquisition's transfer guard.
That needs a separately scoped connected qualification after host integration,
producer/feed/trust/profile admission, B2T dates, D2C native environment, D2D
actual rollback custody and refreshed final frozen pins. Root signed envelope,
native visible/saved/recovery and exact packages remain open. No environment
installation, download, app version or What's New entry applies to this Plan.

## Evaluation and resume

Read-only source inspection confirms existing owners and the version-only gap;
no application tests are claimed by planning. Deterministic documentation checks
and narrow diff review qualify this deliverable. No Qt screen or entry changed,
so visual/journey acceptance is not triggered. No live libraries or Local Only
were accessed. Product fit: preserve signed update identity through review and
recovery using existing transactions without widening execution or data authority.
Next resume: resolve I1 with roadmap_slice, inspect isolated source status and
existing staging helper/test seams, then implement only its frozen pure contract.

## I1 source handoff (2026-10-26)

I1 is qualified at public 61824314 with 383 exact-export checks, including 51
new pure-contract cases. [Implemented helpers](COMPONENT_INSTALLED_REFERENCES.md)
do not activate any runtime caller; schema2 transfer remains held. I2 is next.
Durable evidence is in [the owning record](COMPLETED_PACK_UNDO_PLAN.md).

## I2 integration handoff (2026-10-26)

[The integration brief](COMPONENT_HOST_IDENTITY_INTEGRATION_PLAN.md) freezes the
original staging, connection, snapshot/notification, publication/Manager settlement
and recovery consumers. I2 Plan complete; next I2A implements only the existing
staging engine's explicit new-mode transaction contract. B/C retain host/connected
boundaries. No schema2 transfer activation or runtime change follows from planning.
