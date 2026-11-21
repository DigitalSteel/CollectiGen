# Private maintainer to public source procedure

This private operating procedure implements `REL-02`, `REL-03`, `ALPHA-01`, the
public-release slice of `DATA-01`, and the public-source boundary of `PKG-02`. It is
not exported.

1. Begin from an approved private checkpoint. Confirm the shared checkout and protect
   unrelated changes. Candidate discovery, review, exclusions, backups, source inputs,
   and operator records stay in the private checkout. The private-only
   `tools/Review-KnowledgePromotion.py` launcher opens the review/apply dialog; it is
   never allowlisted or packaged.
2. Generate reviewed portable defaults in clean private staging. Validate identifiers,
   relationships, provenance, attribution, licenses, and deterministic output. Review
   the exact source-to-public default diff and record its SHA-256 approval digest.
   The private completeness check must report that working System Knowledge matches
   reviewed defaults: every saved Tag, Category, lifecycle, relationship, appearance,
   automation, character/source, and outfit difference is promoted or has an exact
   hash-only reviewed exclusion. Public export and private packaging stop before
   producing an artifact when this check fails. Materialize the effective layered
   Tag vocabulary exactly as a fresh profile will consume it: exact canonical
   duplicates must carry the later reviewed semantics under one stable ID, alias
   ownership must be unique, and category, relationship, appearance, lifecycle,
   and collection references must resolve to live canonical IDs.
3. Run `tools/Build-PublicSource.py --show-defaults-digest` for the intended source
   ref. After reviewing that report, rerun with a new empty output directory and
   `--approve-defaults-digest DIGEST`. During development, `--working-tree` may be
   combined with `--reviewed-defaults-ref HEAD` so protected unreviewed default edits
   cannot enter test exports. When an explicitly approved production public key is
   not committed yet, add only
   `--working-tree-reviewed-default data/defaults/release-trust.json`; the export
   records that exception and rejects any path outside the reviewed-default allowlist.
4. Treat the export as disposable and one-way. Inspect its complete tree and manifests,
   run the privacy scan, test suite, migration/knowledge-health checks, portable build,
   and clean-machine package test from inside the export. Review automation definitions
   and logs before publication. Do not copy `.git`, ignored state, or a missing file from
   the private checkout to make a failing export pass.
   For the compiled-relationship knowledge-health check, compare the expected
   compiler payload through `tools.public_source.sanitize_public_default` with
   the exported `data/defaults/relationships.json`. The maintainer compiler's
   raw `--check` equality can differ solely because public export removes
   `reviewed_at`; require exact equality after the same sanitizer, record that
   distinction, and never apply the compiler to restore private fields in an export.
5. Use the canonical public repository at
   `https://github.com/DigitalSteel7/CollectiGen` only from inside the verified export
   and only after explicit approval for the applicable commit or push. The local
   development checkout may retain that canonical origin for fetch/reference, but
   its remote configuration never authorizes pushing unsanitized or unreviewed state.
6. Create `docs/releases/vVERSION.md` as the canonical release body. Build the signed
   manifest from that file and use the same file as the draft GitHub Release body. Run
   `tools/Test-ReleaseNotes.py` against all three before publication.
7. Apply the portable-only `DIST-01` contract in `docs/WINDOWS_DISTRIBUTION.md`.
   Publish the ZIP, `.sha256`, detached release manifest, and signature together;
   verify them from the reviewed public-source copy of
   `tools/Verify-ReleaseDownload.ps1`. Record the exact unsigned Explorer,
   SmartScreen, Defender, and Smart App Control behavior available on the release
   host. Separate clean-profile, public-origin Mark-of-the-Web, and Smart App
   Control testing is recommended post-candidate hardening, not a publication
   blocker. Do not label the RSA release signature as Authenticode or claim a
   CollectiGen Windows publisher identity.
8. Publication, visibility changes, tags, uploads, signing-key creation, staging,
   commits, external accounts, storefront configuration, prices, financial terms,
   and sales remain separately approved actions.

## Local candidate workspace layout

Use the exact SemVer value, including its prerelease suffix, as `vVERSION` and the
first eight hexadecimal characters of the approved private source commit as
`SOURCE`. Keep one local candidate in this layout:

- `.tmp/release-work/vVERSION/SOURCE/source/` contains the fresh exact committed-tree
  public export. Its generated runtime, package staging folder, and builder-local
  `dist/` remain disposable evidence inside this source workspace.
- `.tmp/release-work/vVERSION/SOURCE/verify/` contains a separately extracted copy of
  the finished ZIP used for independent archive and bundled-runtime verification.
- `dist/candidates/vVERSION/SOURCE/` is the retained human-facing candidate location.
  For an unsigned local candidate, retain the verified ZIP and its `.sha256`
  sidecar with a version-specific product `README.md`, a concise `TESTING.md`,
  and the public guide/release-note/support/privacy files needed by their relative
  links. Follow the distributed-README contract: capabilities, changes and
  limitations first, startup and help afterward. Put source commit, artifact hash,
  export/test/runtime/inventory and independent extraction evidence in a separate
  `BUILD-EVIDENCE.md`; keep development internals out of the product README.
  Generate the packaged README from canonical versioned release notes before
  creating its payload inventory; never copy the repository README wholesale.

Treat every `.tmp` path as scratch evidence, never as the candidate handoff location.
Do not overwrite or reuse an existing candidate directory; a different source commit
gets a different `SOURCE` directory even when the application version is unchanged.
Preserve the exact build and verification workspaces until the candidate is either
superseded or published, then remove them only through a separately reviewed cleanup.
Adding `collectigen-release.json`, its signature, a tag, an upload, or any public
location still requires its own explicit approval.

## Public stewardship and identity gate

`REL-02` proves that a privacy-clean, reproducible public source can be produced;
it does not by itself grant a project license, approve a public identity, or authorize
publication. Before step 5 above or any public package, release, or funding link,
complete and review the separate `REL-03` gate:

1. Audit license compatibility and distribution obligations for original application
   code, documentation, compiled knowledge, upstream datasets, the bundled runtime and
   all transitive components, optional AI packages, and downloaded model assets. Keep
   third-party works under their actual licenses and record every required notice,
   corresponding-source/source-offer, replacement/relinking, and redistribution path.
2. Retain the user-approved AGPL-3.0-or-later license for original application
   code and CC-BY-SA-4.0 treatment for original documentation and copyrightable
   compiled-knowledge selection/arrangement/additions. Keep the exact scope map in
   `LICENSES.md`; never relicense user data, facts, or third-party material.
3. Add the approved top-level license and complete dependency-license/component
   inventories to both the public-source allowlist and portable package. Require public
   export and package tests to fail when a required license, notice, source route, or
   inventory entry is absent or stale.
4. Add public privacy/network-use, security-reporting, support, contribution,
   governance/maintainer, issue-template, and funding guidance. Contributions use the
   same applicable public license and must not silently grant proprietary relicensing.
   Funding remains optional and non-nagging, cannot require telemetry or access to
   private user data, and must not be described as charitable or tax-deductible
   without applicable qualification. Before publishing a funding link or paid
   offering, approve and document the community-edition guarantee, any paid feature
   or service boundary, recurring value, support expectations, open-format migration,
   and whether the product is accurately described as open source or open core.
5. **CollectiGen** with **“Collect. Identify. Organize. Generate.”** is the approved
   working identity after Frameweave was rejected. The 2026-07-20 automated exact-name
   screen found no internet product/company, indexed GitHub repository, PyPI/npm
   package, handle-string, or automated trademark result; a corrected RDAP check
   found that `collectigen.com` is registered and not project-owned. The owner
   accepted the residual risk and approved the identity for public use without
   requiring outside legal clearance or ownership of a particular domain or
   handle. Do not describe the screening as a legal opinion or claim unowned names.
6. The compatibility-preserving rename uses CollectiGen for application titles, new
   package/update filenames, release notes, documentation, diagnostics, and export
   presentation. The user separately approved the canonical CollectiGen GitHub origin
   and `D:\CollectiGen-Dev` local checkout on 2026-09-01; do not change either again
   without separate approval. Preserve `TAG_MANAGER_*`, `tag-manager-*`, the release
   signing identity, schema/sidecar IDs, Image Knowledge, libraries, models, upgrade
   history, and the functional **Tag Manager** editor label. The legacy launcher remains
   a wrapper for existing shortcuts. Any later compatibility-ID migration requires a
   separate preview, rollback plan, and approval.
7. Public packages do not convey the Visual C++ runtime DLL copies present in the
   upstream Python/PySide6 binaries. They verify Microsoft's system-wide x64
   prerequisite before Python starts, include the offline instructions, and accept
   only an explicit user-supplied Microsoft-signed installer. A package containing
   those DLL copies or Microsoft's installer fails the component audit.

`REL-03` completion requires the exact intended public export and portable package to
pass the license/component inventory, privacy, build, test, migration, and upgrade
checks. The implemented CollectiGen rename was separately approved; this gate does not
authorize account creation, another rename, another repository/remote change, staging,
committing, signing, uploading, publishing, or changing repository visibility. Those
remain separate user approvals.

## First public alpha gate

`ALPHA-01` is the minimum publication gate for the first public Community source and
portable prerelease. It is intentionally narrower than the feature-complete `QA-02`
beta gate and creates no paid offer. Before requesting any external publication
approval:

1. Freeze a clean approved checkpoint. Refresh or explicitly re-review the current
   `PKG-01` dependency pins, official-version evidence, Qt attribution, component
   inventory, and optional-AI compatibility matrix. Reconcile README, support,
   public-source, Windows distribution, version/update, and release-note wording so
   none describes a private alpha or an unresolved completed gate.
2. Assign an exact SemVer alpha version and create its canonical
   `docs/releases/vVERSION.md`. Publish it as a GitHub prerelease. The manifest's
   existing `beta` value is the compatibility identifier for the broader prerelease
   update channel; user-facing copy calls the channel **prerelease (currently
   alpha)** and does not imply feature-complete beta status.
3. Start with an empty export destination and run the live maintainer-completeness
   preflight plus the exact `REL-02` digest approval. Inspect the complete source
   tree, inventory, and privacy report. Reject private history, credentials,
   machine-local paths, Local Only data, working libraries, raw evidence, operator
   records, optional model/component payloads, ignored state, or any manual repair of
   a failed export.
4. From that exact export, run the public tests, relevant migration/rollback and
   blocked-network recovery checks, release component/license audit, deterministic
   portable inventory, bundled-interpreter clean-package gate, relevant 1080p and
   accessibility states, and strict bug-backlog audit. Every finding is triaged; no
   unresolved Critical or High privacy, data/raw-evidence, recovery, security, or
   safe-ordinary-use defect may ship.
5. Prepare one draft release containing the portable Windows x64 ZIP, its `.sha256`,
   `collectigen-release.json`, and `collectigen-release.json.sig`. Require exact
   application-version, changelog, canonical-notes, tag/title/body, runtime/package
   inventory, and signed-manifest agreement. Attach and independently verify every
   asset before publishing; enable immutable releases when available.
6. Before announcement, configure protected `main` and `beta`, practical required PR
   and status checks, private vulnerability reporting, dependency/security alerts,
   issue templates, public license rendering, and accurate repository metadata.
   Publish and inspect source before assets so users can independently obtain the
   verifier, public key, corresponding source, notices, and build instructions.
7. Re-download from the real public origin into a clean ordinary non-administrator
   Windows 11 x64 profile. Verify hashes, signature, inventory, extraction, startup,
   Visual C++ prerequisite recovery, offline operation, and prerelease update
   discovery. Record actual Mark-of-the-Web, Explorer, Defender, SmartScreen, and
   Unknown Publisher behavior without generalizing it to every device.
8. State alpha status, Windows 11 x64 portable-only scope, unsigned/no-installer
   warnings, local telemetry-free behavior, separately licensed optional models,
   backup/test-copy guidance, known limitations and experimental workflows,
   support/security routes, and the absence of a paid offer on the release page.

Passing this local gate still does not authorize repository creation, a remote or
visibility change, branch creation, a commit, tag, signing operation, upload, release,
or announcement. Obtain separate explicit approval for each applicable external or
publishing action.

## Commercial publication gate

Public GitHub source or a Community release does not itself create a paid offering.
Before publishing any funding link, price, Official or Studio offer, or paid release,
complete the planning and operational boundary in `BUS-01`:

1. Publish the Community guarantee and the exact Official build, update-period, and
   support promise. Keep essential privacy, authority, export, migration, recovery,
   and security behavior available to Community users without an image-count limit.
2. Keep checkout outside CollectiGen through a reviewed merchant of record. Record
   seller and provider roles, customer-data handling, tax and consumer disclosures,
   price/renewal behavior, refunds/cancellations, support exclusions, and what happens
   when an update or support period ends. The installed version must continue working.
3. Provide the AGPL Corresponding Source route, third-party notices, official-build
   wording, and software-versus-service terms without restricting lawful copying or
   misrepresenting upstream or user-owned material.
4. Reconcile `FUNDING.md`, `SUPPORT.md`, `PRIVACY.md`, `README.md`, this procedure,
   the update/distribution contracts, website terms, and repository-host funding
   configuration. The application may expose only a quiet explicit outbound Help
   action; it may not embed checkout, activation, automatic entitlement contact,
   telemetry, expiry, or a network dependency for ordinary work.
5. Do not market a Studio/team workflow before `COLLAB-01` implements and verifies it.
   Treat any Steam release as a separate DRM-free secondary-distribution review with
   explicit demand, legal, packaging, updater, uninstall/data-retention, offline,
   content-disclosure, and support-parity evidence. `BUS-01` authorizes no Steam app,
   fee, SDK/API integration, DRM, upload, or publication.
6. Require the approved `QA-02` checkpoint before presenting a supported commercial
   release. Obtain separate approval for the exact accounts, provider agreements,
   price, terms, external links, publication, and financial commitments.

## Production signing-key custody

Provision the first production key only after the user approves the exact key ID,
the outside-repository primary private-key path, and a second outside-repository
offline backup path. Prefer separate encrypted removable media that are not normally
mounted, cloud-synchronized, or used as build output. A BitLocker-protected virtual
disk is acceptable when automatic unlock is disabled, it is dismounted except during
local signing, its recovery code is held separately, and its closed container has a
hash-verified offline removable backup. Run
`tools/New-ReleaseSigningKey.ps1` on the trusted release machine with the network
disconnected when practical; otherwise keep the protected vault mounted only for the
local key operation and never copy the raw key. The command writes the private key
only to the approved primary path and adds only its public half to
`data/defaults/release-trust.json`.

Before any production signing:

1. Hash the exact private-key file with SHA-256 without printing its contents. Copy
   the file byte-for-byte to the approved backup medium, read it back, and require
   the backup hash to match the primary hash. Record the key ID, public-key record
   hash, private-file hash, media custody, and verification date in a private
   operator record outside Git; a hash is verification evidence, not a substitute
   for either key copy.
2. Disconnect and separately store both media. Never place the private key or its
   backup in this repository, public export, package staging, ordinary backup set,
   diagnostics, shell transcript, support bundle, password field, or release asset.
   Supply only its path to the signing tool while the approved medium is mounted.
3. Recheck the private-file hash and matching active public `key_id` immediately
   before signing. Afterward, remove the medium and scan the release workspace to
   confirm that no private-key copy was created there. Production signature or
   release-asset generation remains a separate approval even after custody is ready.

If either copy is lost but the other remains controlled, create and verify a new
offline backup before the next signing. If compromise is suspected, stop signing and
publication immediately. Rotate additively through a release signed by a still-trusted
key, mark the compromised key non-active in the shipped trust store, and require a
fresh clean-install recovery plan if no trusted signing key remains. Never delete an
old public key merely to hide the incident or make historical manifests unverifiable.

Recovery is fail-closed. A failed or mismatched export is discarded and regenerated.
An interrupted public repository initialization is removed before retrying so partial
history cannot be mistaken for reviewed output. If private material escapes, stop the
release, revoke exposed credentials, preserve private incident evidence, remove the
public surface where possible, and create a corrected export with entirely fresh
history. Application rollback remains the signed update transaction documented in
`UPDATE_AND_MIGRATION.md`; public-source rollback never replaces user-owned data.
