# Public source boundary

CollectiGen's public source is created from an explicit file allowlist. It is not a
mirror of the private maintainer checkout and never carries that repository's Git
history. A public export contains the application, runtime default synchronization,
release and package verification, tests, licenses, attribution, and reviewed portable
defaults required by end users.

The export does not contain candidate discovery or release-promotion controls,
promotion/exclusion ledgers, maintainer backups, source-ingestion utilities, raw
teaching evidence, working libraries, user data, caches, credentials, machine-local
paths, internal task metadata, or private repository history. Reviewed defaults are
normalized into deterministic JSON and inventoried with SHA-256 values in
`data/defaults/public-defaults.json`.

`public-source.json` inventories the exported files. A consumer can hash every file
against that manifest, run `tools/Test-PublicSource.py`, execute the automated tests,
run the non-release `tools/Audit-PublicComponents.py` check, and build the portable
package from the export. A portable build generates `THIRD_PARTY_COMPONENTS.json`
from the exact bundled interpreter and verifies its license/notice evidence.
The public export also includes `.gitattributes`, which pins the hash-locked core
runtime lock, runtime source-pin contract, and repository license texts to LF
bytes. Fresh Windows checkouts therefore retain the exact reviewed SHA-256 values
instead of changing them through Git's platform line-ending conversion; the
component audit continues to compare the original bytes without normalization.
Release publication additionally requires the canonical `docs/releases/vVERSION.md`
text to match both the signed release manifest and the draft GitHub Release body.

Routine automated verification does not inspect the private maintainer's saved
System Knowledge. The reusable `build_public_source()` boundary requires its
caller to inject a completeness check; repository tests use a synthetic authority
for clean, changed, and interrupted states. The real public-source command and the
private portable-package preflight deliberately inject the maintainer audit outside
pytest, before creating an export directory. Both entry points refuse to start that
live audit from a pytest process, so the ordinary suite cannot bypass its isolated
user/cache profile. A real maintainer completeness result is release evidence, not
a deterministic unit-test fixture.

The sanitized export mechanism completed under `REL-02` is not publication authority.
`REL-03` subsequently approved and verified the project licenses, bundled/transitive
dependency notices and component inventory, public privacy/security/support/
contribution guidance, CollectiGen identity, and the owner dispositions for the
identity-screening and JoyCaption/Llama review limits. Those decisions are recorded in
`ROADMAP.md`, `PUBLIC_RELEASE_PROCESS.md`, and `PUBLIC_STEWARDSHIP_AUDIT.md`; they are
owner risk decisions, not legal opinions or claims to an unowned domain or handle.
`tools/Audit-PublicComponents.py --release` must pass for the exact candidate and fail
if any required implementation or owner decision becomes unresolved. Public packages
remove upstream Visual C++ runtime DLL copies and require the official system-wide x64
prerequisite instead. The first public repository and package additionally require the
separate `ALPHA-01` freshness, safety, repository-configuration, and public-origin gate.

If an export fails validation, discard that export directory, correct the private
source or allowlist, and create a new export. Never repair a failed export by copying
unlisted files from the maintainer checkout. If private material is discovered after
a public repository is created, stop publication, revoke any exposed credential,
remove the affected public repository or release from service, and regenerate a new
repository with fresh history from a corrected allowlist. Do not use a history rewrite
as the normal recovery path.
