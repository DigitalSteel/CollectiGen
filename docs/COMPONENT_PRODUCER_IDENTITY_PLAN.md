# Component producer identity inputs

SUITE-06D2B2 Plan, 2026-10-26. Accepted source:
`1797af66e94e329543794bb22d6e73ccabb1ebc6`. Planning only; no release number,
profile, package, signature, native environment or application code changes.
The existing numeric/maturity policy and B1 wire contract remain settled.

## Existing owners and concrete gaps

Reuse `tools/build_component_package.py::build_package`, its finite payload
inventory, fresh-output guard, readback and unsigned receipt. It already binds
runtime component/feature_version/platform and module module_id/software_version,
checks exact runtime file closure and preserves the original update-data contract.
It currently derives channel from the version suffix, accepts free-text notes,
and does not cross-check numeric_version, maturity or release dates.

The accepted Encyclopedia `version.py` already declares SOFTWARE_VERSION,
NUMERIC_VERSION, MATURITY, RELEASE_DATE and RELEASE_TIMEZONE. Its MODULE_MANIFEST
already has software_version, numeric_version, maturity, release_date and
release_timezone. RELEASE_HISTORY.json already has per-release software_version,
numeric_version, maturity, date, timezone and scope. Those are the source owners;
do not add another release registry or infer stage from DISPLAY_VERSION.
The current source is the old 0.2.2-alpha.1 unbuilt baseline, not the proposed
future numeric identity and not proof of the latest delivered Reader version.

The normal profile renderer accepts schema1 host_version/channel, not maturity.
It must remain unbound here: field-shape validation is not source/build admission.
Current freezer recipes do not establish the new runtime maturity declaration.
The producer must hold if a future staged input lacks that declaration; it must
not patch a frozen payload or treat B1 library checks as a build qualification.

Reuse B1 `ComponentReleaseIdentity`, `require_component_maturity_upgrade`, strict
component signature verification and the existing public trust. Existing release
metadata is baseline evidence only after exact identity and signature validation.
Root metadata remains a separate envelope; do not present Root 0.2.2 as a signed
component baseline or as a compatible rollback partner.

## Frozen opt-in input contract

Legacy calls without identity_inputs retain schema1 output and existing checks.
An explicit identity_inputs document selects schema2; a malformed or incomplete
document holds before output creation, with no fallback to legacy. Existing
software_version, runtime_manifest, module_manifest, supported_from, published_at,
artifact_name and release_notes arguments retain their owners. Channel for
schema2 derives from validated maturity, never from the numeric version suffix.

The bounded UTF-8 JSON input has exactly these fields:

- schema_version: integer 1; purpose: COMPONENT_SCHEMA2_PRODUCER_INPUTS.
- component_id, version, maturity: exact selected component and canonical numeric
  identity matching B1. They must agree with the existing producer arguments.
- source_version and source_module: each an object with exactly path and sha256, selecting that component's
  approved version.py and module manifest inside the explicitly supplied,
  hash-pinned source cohort. The staged module must equal source_module's bytes.
- source_inventory: an object with exactly path and sha256, selecting the stock
  public-source.json for that cohort. Source version/module/history/notes pins must occur
  in that inventory. No private checkout fallback or broad source enumeration.
- release_history and release_notes: each an object with exactly path and sha256,
  selecting explicit public-source inputs. Notes are canonical approved UTF-8
  Markdown; the existing release_notes argument must equal their decoded text
  exactly, including intentional newlines. Do not reconstruct notes from scope.
- baseline: an object with exactly manifest, signature and trust, each an explicit
  path/sha256 pair. These select the reviewed highest delivered component release,
  using the existing trust/strict parser and the expected component/platform.

Every path value is an absolute string naming an unredirected regular file; reject aliasing, path escape,
stale pins, oversized input and unknown/duplicate keys. Source paths must resolve
within the selected public cohort. Baseline metadata may be external authorized
public material, but never a key locator, signing key, catalog or Data path.
Use the existing bounded JSON/path/hash owners. Do not import or execute the
selected version.py: read only unique literal assignments with AST. Reject
duplicate, computed or missing required declarations. Do not evaluate expressions.

## Agreement and refusal rules

For schema2 require exact equality of selected version with source SOFTWARE_VERSION,
source NUMERIC_VERSION, module software_version/numeric_version and runtime
feature_version. Source MATURITY and module maturity must equal selected maturity.
The existing extensible schema1 RUNTIME_MANIFEST additionally requires an explicit
maturity field for this opt-in producer mode; its feature_version stays numeric.
This does not change the component inventory schema. Runtime/module/notes bytes
are part of the artifact inventory, whose digest is signed by the later release
envelope. Local input fields alone are never authenticated publication evidence.
Old consumers do not gain support by ignoring an extra runtime field.

Require exactly one matching history row for version plus maturity. Its numeric
version/date/timezone must match source and module fields; published_at must have
an explicit offset and resolve to that local date in the declared IANA timezone.
Use the stock timezone resolver; unavailable timezone data holds without an
installation or download fallback. Notes must be strict UTF-8 without a BOM. Their first nonempty line must equal
`# <display-version> - <YYYY-MM-DD>` using the structured a./b./stable display
and agreed date; no second level-one heading is allowed. Preserve decoded text
and newline bytes exactly, including CRLF; schema2 CLI reads bytes and decodes
without universal-newline conversion. Legacy CLI behavior remains unchanged.
No lexical tag sorting or prose-stage guess is allowed.
History scope remains engineering evidence and need not equal user-facing notes.

Validate the baseline's original signed bytes with schema1 or explicit B1 schema2
admission; require selected numeric/stage to be a genuine upgrade under B1 and
supported_from. Equal or downgraded identity holds even if hashes/build IDs differ.
Do not replace immutable assets. A selected signed baseline does not prove global
history completeness: the release owner must establish that it is the latest
delivered identity; absent or contradictory custody remains a release blocker.
The offline producer does not query GitHub or infer completeness from source history.

Preflight all identity, history, notes and baseline conditions before output.mkdir.
Recheck pinned inputs before emitting output; use the existing fresh-output marker
and retain failed evidence if an I/O failure occurs afterward. Do not overwrite
payload inputs. Extend the existing unsigned packaging receipt with schema2
identity and input hashes, preserving signed=false, native_health_verified=false
and production_install_authorized=false. Emit the exact B1 schema2 manifest with
signed maturity and the existing artifact/inventory pins; actual signing is separate.

## Next narrow child: SUITE-06D2B2A Implement

One owner, isolated accepted source. Extend existing producer orchestration and
CLI with the single optional identity_inputs path; put reusable bounded source
identity/notes agreement parsing in the existing core identity owner. Keep existing
helpers for JSON, path guards, hashes and signatures. Add the source contract to
the stock allowlist; do not introduce an installer, registry, metadata downloader
or general build orchestrator. Existing source version/history records remain
unchanged; use generated inert candidate inputs for tests, not an actual release.

Checks: byte-identical legacy fixture outputs; schema2 Alpha/Beta/Stable static
packages accepted by B1; every declaration mismatch; duplicate/computed source
constants; missing runtime maturity; source/history/notes hash drift; conflicting
or equal baseline; old schema baseline transition; unknown keys, aliases and unsafe
paths; supported floor and timezone date edges; notes mismatch; refusal leaves
output absent; input mutation/readback failures retain evidence. Reuse existing
package-builder and signature fixtures, inert archives and disposable signatures.
Review exact exported origin/inventory and code-only source recovery. No native
launch, real signing, profile binding, installation or actual rollback qualification.

Later explicit children own runtime/profile generation, versioned feed/exact offers/
installed-stage observations, standalone-root new-format admission, finite frozen
pin refresh and native integration. They must not be folded into B2A. D2C toolchain
and D2D actual archive/rollback custody remain open; cached Pillow is not installed.
Product fit: trustworthy offline release preparation through the existing producer,
preserving source authority, immutable evidence and code-only recovery.

## Implementation handoff (2026-10-26)

B2A is source-qualified at public edf2e3b9 with 309 exact-export checks and
byte-identical legacy fixture outputs. [Implemented API and limits](COMPONENT_PRODUCER_IDENTITY.md)
retain the absent IANA database as B2T's real-date blocker; UTC fixtures are not
America/New_York qualification. Next B3 plans authenticated discovery/offer binding.
The owning [Undo admission record](COMPLETED_PACK_UNDO_PLAN.md) retains source,
recovery and failed-test evidence. No actual release/profile/native activation.
