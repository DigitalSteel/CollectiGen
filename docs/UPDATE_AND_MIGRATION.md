# Application update and migration contract

This document defines the release-critical `PKG-02`, `MIG-01`, and `DATA-01` slice. `docs/ROADMAP.md` remains the only backlog and status authority.

## Distribution decision

GitHub Releases is the versioned distribution index for portable Windows builds. A normal published release is the **stable** channel; a GitHub prerelease uses the manifest's existing **beta** compatibility value as the broader prerelease channel. User-facing copy calls that channel **prerelease** and identifies its current maturity explicitly, such as **alpha**, rather than implying that every prerelease is a feature-complete beta. A fresh prerelease build defaults new profiles to that channel so subsequent prerelease safety fixes remain discoverable, while saved channel choices survive upgrades and onboarding-preset changes. CollectiGen reads the public release API only for a manual **Check for Updates** action or when the user has explicitly enabled **Check for updates on startup**, which is off by default. Local startup without that opt-in, libraries, editing, search, review, automation, recovery, export, and installed-model AI never require this connection.

`DIST-01` fixes the public prerelease and v1 format as one portable Windows x64 ZIP with no installer.
Portable installations retain this automatic update and rollback transaction;
"portable" does not mean manual-update-only. CollectiGen Authenticode is deferred
because the user rejected a paid recurring Microsoft signing service. The exact
unsigned-warning, first-install verification, privilege, data-retention, and
clean-machine contracts are recorded in [Windows distribution and trust](WINDOWS_DISTRIBUTION.md).
The detached RSA application-release signature defined below remains mandatory
and is not presented as a Windows publisher signature.
The portable launcher never repairs application dependencies through an
arbitrary system Python. It offers only the reviewed hash-locked runtime repair
and stops safely if that repair cannot complete; source checkouts without a
portable-package manifest retain the confirmed system-Python bootstrap path.

Repository branches support that channel contract without becoming a second trust boundary. Protected `main` contains stable release candidates and receives only reviewed promotions. Protected `beta` contains beta integration candidates and is the only branch used to prepare GitHub prereleases. Day-to-day work uses short-lived `codex/ROADMAP-ID-description` branches, which merge into `beta` after focused checks; a tested beta is promoted to `main` through a separate reviewed change. Direct pushes to protected branches are disabled once the public repository is created. Signed manifests, exact hashes, immutable release assets, and canonical notes remain authoritative—a branch name alone never makes a build trusted. On 2026-09-01 the user separately approved renaming the local development checkout from `D:\TagManager` to `D:\CollectiGen-Dev`, confirmed `https://github.com/DigitalSteel7/CollectiGen` as the canonical public repository, and authorized replacing this checkout's legacy repository URL. Those local filesystem and remote-configuration changes grant no branch creation, commit, push, tag, release, publication, visibility-change, or announcement authority.

The decision uses three GitHub capabilities without making any of them the sole trust boundary:

- the Releases API supplies versioned release notes, immutable asset names, sizes, download locations, and the service-reported SHA-256 digest;
- immutable releases, when enabled for the repository, prevent a published tag or asset from being changed in place and permit independent `gh release verify` / `gh release verify-asset` checks;
- GitHub artifact attestations may provide additional build provenance for published packages.

CollectiGen still verifies its own detached release signature and signed SHA-256 values. This is necessary for offline/manual packages and for ordinary users who do not have GitHub CLI or online attestation data. Official references: [release API](https://docs.github.com/en/rest/releases/releases), [release integrity and immutable releases](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity), and [artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations).

Each version has one canonical UTF-8 user-facing notes file at `docs/releases/vMAJOR.MINOR.PATCH[-PRERELEASE].md`. `Build-ReleaseBundle.ps1 -ReleaseNotesFile` embeds that text in the signed manifest, and the same text—without a separately edited summary—is the GitHub Release body. The portable package must include the current version's file, and **Help → What's New in CollectiGen vVERSION** renders it locally without a network request; **About CollectiGen** separately identifies the installed application, Knowledge, and data-schema versions. Generated GitHub notes may help draft the canonical file, but they are not a second authority. Before publication, a release check must compare normalized-LF text from the canonical file, signed manifest, and draft GitHub Release body and refuse any divergence. The dated changelog remains the detailed historical record and must agree with the canonical notes, but need not repeat their wording. Neither surface may contain private maintainer instructions, machine-local paths, raw teaching evidence, or other operator-only state.

## Release assets and trust

Every release contains these assets:

| Asset | Contract |
| --- | --- |
| `collectigen-release.json` | UTF-8 schema-v1 manifest containing the product ID, application SemVer, stable/beta channel, publication time, supported upgrade floor, release notes, and one named Windows artifact with exact byte size, ZIP SHA-256, and internal portable-manifest SHA-256. |
| `collectigen-release.json.sig` | Detached RSA-3072 PKCS#1 v1.5 / SHA-256 signature envelope over the exact manifest bytes. It names an active key in `data/defaults/release-trust.json` and repeats the manifest SHA-256. |
| `CollectiGen-VERSION-windows-x64.zip` | Portable application/runtime payload. Its schema-v2 `portable-package.json` inventories every payload file by relative path, byte size, and SHA-256. Mutable or development paths are forbidden. |
| `CollectiGen-VERSION-offline-update.zip` | Manual/offline transport containing exactly the signed manifest, signature, and portable artifact. It goes through the same verification and restart path as an online download. |

`release_contract.py` is dependency-free so both the current app and bundled recovery runtime can verify this contract. `tools/New-ReleaseSigningKey.ps1` creates the public/private key pair and refuses to place the private file anywhere inside the repository; that file must remain offline and outside version control. Only the public key is checked into the trust store. `tools/Build-ReleaseBundle.ps1` builds and verifies the manifest/offline bundle in a temporary workspace, refuses existing output names, and delegates exact-byte signing to `tools/Sign-ReleaseManifest.ps1`.

Key rotation is additive: ship a new public key in a release signed by an already trusted key, then use the new key for a later release. A compromised or retired key remains in the trust store with a non-active status so old manifests cannot silently reactivate it. The first production key must be provisioned and its private half independently backed up before the first signed update is approved.

## Online and offline flow

1. Setup records the selected stable or prerelease channel. **Check for Updates** runs manually, or at startup only after the user enables that setting, and fetches only GitHub release metadata plus the small manifest/signature assets.
2. CollectiGen verifies the detached signature, product, channel, SemVer, supported-from floor, release tag, asset name, size, GitHub-reported digest when present, and signed hashes before displaying the signed release notes and asking whether to download and prepare the update.
3. A confirmed download is written to `data/update-state/downloads/*.part`. A later request resumes with an HTTP byte range. A server that does not honor the range causes a safe restart from byte zero. The installed app is unchanged.
4. The finished ZIP is checked against signed size/SHA-256, safely extracted in a temporary directory, checked for traversal, case-collisions, symbolic links, count/size bombs, and verified against every internal inventory entry. A damaged download is quarantined as `.rejected` and is never queued.
5. A verified artifact, exact manifest, and signature are copied under `data/update-state/pending/VERSION`; an atomic `pending-update.json` is the restart request. An offline bundle joins the flow at step 2.
6. `Start_CollectiGen.bat` invokes the dependency-free Windows update helper before starting the bundled Python. The helper repeats signature, artifact, internal-manifest, and per-file verification. No running runtime is replaced.
7. The helper snapshots the current application payload and the mutable profile files that a migration may touch. It replaces files listed by the new portable manifest and removes files retired from the prior verified inventory; `data/user`, caches, models, libraries, operation journals, Knowledge Packs, logs, backups, Training, and Output are never application payload.

The updater also accepts the former signed-manifest filenames when importing an
older offline bundle or checking a release produced before the CollectiGen
identity was adopted. New release assets use only the CollectiGen filenames.

Runtime readiness is based on the checked-in Python, architecture, core-package, ExifTool, source-pin, and runtime-lock contract—not equality between the application version and the version that originally built the runtime. Legacy schema-1 runtime manifests remain reusable when their semantic dependency inventory exactly matches the current contract; new runtime builds record schema-2 source-pin and core-lock fingerprints. Optional AI Python profiles live under `data/optional-components`, outside both portable payload and the replaceable core runtime. A confirmed setup transaction first reuses exact installed distributions, acquires only missing locked wheels, verifies the complete profile union, writes its license inventory, and atomically swaps that durable environment. Update apply and rollback therefore leave the optional environment and all configured model/storage locations untouched.

Repository verification has the same authority boundary. Root pytest
configuration must redirect user data and caches to a per-process synthetic
profile before any test module imports `core.paths`; constructing default
settings, shared application state, or full windows must never resolve the live
development profile. Ordinary settings replacement first archives and verifies
the previous bytes in the Local Only profile, retains a bounded recovery
history, atomically replaces the active file, reads it back, and preserves
unknown future fields. These recovery copies are mutable user state and are
never portable application payload.
8. The new application records its process identity, runs automatic sequential migrations, constructs the Qt window, and only then marks the update healthy. A concurrent launcher does not roll back an application process that is still starting. If apply, migration, import, or window construction fails, the health marker remains pending. The next launch restores the prior application and its exact pre-update data snapshot before starting it.
9. Setup may request a deliberate rollback of the last healthy update. Because exact data compatibility matters, this restores the matching pre-update data snapshot and explicitly warns that post-update changes will not be retained. Copying an older package over newer data bypasses this transaction and is refused.

The update state is local/rebuildable control data, not Image Knowledge or System Knowledge authority. A network outage, cancelled app session, interrupted download, invalid package, or failed update never blocks the currently installed application.

## Sequential application migration

`core/application_migrations.py` is the single startup owner. Its independent migration ledger is `data/user/application-migrations.json`; it does not reuse the application, Image Knowledge, System Knowledge, or knowledge-release version numbers.

| Ordered step | Last supported input | Result and verification | Retirement boundary |
| --- | --- | --- | --- |
| `legacy-knowledge-v040` | Pre-v0.4 root `data/tags.json` records with pending status and old `neckwear` / `subject_count` category IDs | Moves unreviewed vocabulary to discovery evidence, remaps category references, preserves known records and local meaningful fields, removes only duplicate old category IDs, then JSON read-back. | Reader remains through the v1.x upgrade floor; the standalone script is removed before v1.0. |
| `consolidate-user-data-v050` | v0.4/v0.5 root knowledge/settings plus any preserved `data/user` copy | Sequentially merges stable IDs into `data/user`, preserves meaningful local-only fields, adds missing foundation knowledge without replacing populated values, normalizes old settings keys, then JSON read-back. Existing `.consolidated_v1` profiles are recorded as already complete so stale root snapshots are not re-merged. | Retire in the next major version whose published supported-from floor is later than v0.5. |
| `legacy-automation-v1` | Root `saved_rules.json` from v0.5–v0.9 | Semantically deduplicates defaults and user rules, renames `{holding}` to `{held_item}`, excludes unsafe color values, imports additions as review-gated `legacy_upgrade` records, verifies the user store, and records a one-time marker. | Retire in the next major version whose published supported-from floor is v1.0 or later. |

All applicable steps run in that exact order even when several application versions were skipped. Before the first write, every existing and absent target is recorded in `backups/application-migrations/TIMESTAMP_ID/recovery.json`. Writes are atomic where the format permits; all resulting JSON is read back. A step failure restores every entry and marks the transaction `rolled_back`. A process interruption leaves the manifest `prepared`; the next startup restores it before evaluating any new step. The ledger records the highest application version that successfully opened the profile. A lower application version refuses the profile unless the verified update rollback has first restored its matching snapshot.

`migrate_v040.py` and `migrate_v050.py` have been retired. Their necessary transformations now live only in the automatic ordered service and sanitized fixtures under `tests/fixtures/legacy/`.

## Retained compatibility-reader inventory

These are intentional data boundaries, not parallel UI or maintenance workflows:

| Reader | Last supported input | Backup/read-back/rollback behavior | Retirement boundary |
| --- | --- | --- | --- |
| `ImageAnnotation.from_dict` plus `ImageSchemaMigrationService` | Image Knowledge `.tags.json` v1/v2; future higher schemas are read forward-compatibly and never downgraded | Background library migration makes exact sidecar backups, stale-checks, writes atomically, semantically reads back, and restores a failed file. | Keep through v1.x because image-adjacent authority is portable; reconsider only at a major-version floor with an explicit export path. |
| `ImageRecord` TXT initialization | An image with no JSON authority and an adjacent mixed/tag-only TXT caption | Managed first scan creates current JSON atomically; TXT remains attributed evidence and is never overwritten merely by migration. Direct `ImageRecord` callers may still create the same in-memory legacy view. | Keep through v1.x for unmanaged/external intake; it must never override existing JSON. |
| `DatasetManager.load()` TXT-only facade | External callers opening a pre-authority folder without managed Qt inventory | Read-only in-memory view: no promotion, backup, or projection write. Qt inventory does not enable it. | Remove at the v1.x boundary after supported external callers use first-scan materialization explicitly. |
| `AIEvidence.from_dict` / `generated_completion_text` | Stored early plain-language model output that echoed a prompt or used an older chat-template boundary | Read-only normalization isolates the assistant completion while the exact raw model output remains untouched in Image Knowledge. | Keep through v1.x evidence portability; remove only after a major-version converter proves no supported stored evidence needs it. |
| Application migration root-file readers | Root `tags`, tasks, characters, series, discovery, settings, and `saved_rules.json` described above | One transaction across all targets with exact snapshot, read-back, interruption recovery, and downgrade guard. | Per-step boundaries in the preceding table. |
| `AppSettings.load` aliases | `inbox_directory`, dataset-as-working fallback, the old JoyCaption prompt, and the old 180px gallery default | Read-only normalization; the next ordinary settings save writes current keys atomically and retains unrelated future settings through the migration merge. | Remove aliases when the application supported-from floor is v1.0 or later. |
| `CharacterDatabase` aliases | Character `default_tags` when `sdxl_tags` is absent and inferred early identity type | In-memory translation; a user save writes current schema files. Application migration backup covers release-time rewrites. | Keep through v1.x Knowledge Pack compatibility. |
| `ConflictRuleEngine` list entries | Early list-only shipped conflict rules | Read-only translation into named `legacy_INDEX` rules; defaults are versioned application data, not user authority. | Remove once no supported default/Knowledge Pack schema can contain list entries. |
| `Knowledge Pack` legacy layout | Earlier packs with records under root `data/*.json` rather than `data/user/*.json` | Bounded safe extraction, validation before backup, merge without replacing local conflicts, and an exact pre-import backup. | Keep through v1.x; a future major floor must provide a converter before removal. |
| `AutomationCheckpointStore` | Pre-journal automation checkpoint JSON | One-time import into the append-only operation journal; original checkpoint remains a recovery artifact. | Remove after the v1.x retention window when all supported profiles have journal state. |
| `LegacyRuleStore` / `LegacyAutomationEngine` names | Third-party import names only; no distinct file format or behavior | Aliases to current classes and perform no migration/write. | Deprecate in v1.0 and remove in the next major release. |

Malformed, future-incompatible, read-only, or unavailable inputs are never partially accepted. Exact raw generator metadata, Image Knowledge decisions, System Knowledge overrides, operation journals, and external library paths are outside application replacement and remain governed by their own authority contracts.

## Release verification matrix

The focused automated matrix covers valid and tampered signatures, manifest and internal hashes, mutable/unlisted payload rejection, stable and beta release selection, unavailable network with no writes, byte-range download resume, offline/manual bundles, damaged artifact refusal, v0.4→v0.5→current skipped-version migration, meaningful local-field preservation, idempotence, interrupted migration recovery, step-failure rollback, downgrade refusal, restart-time application replacement, and automatic unhealthy-update rollback. Packaging smoke additionally validates the finished payload using only the bundled interpreter with system `PATH` removed.

Candidate evidence on 2026-07-18 is 216 passing private automated tests; the focused update, portable-package, versioning, and public-source matrix; 88 tests in a fresh privacy-clean public export; standalone core checks; 47 native migration-audit features with no partial/fallback/planned feature; and a 50-view full 1080p Qt pass with no reported layout issue. The canonical v0.11.0 notes were also inspected in their rendered offline dialog. The restart helper remains unchanged after its interrupted apply, concurrent launch, failed startup, manual rollback, retired-file removal, and exact application/profile rollback exercises. The public export contains 176 allowlisted files plus two generated audit manifests, accepts only the explicitly approved uncommitted public trust store, and retains committed versions of every other reviewed default. Its clean runtime uses Python 3.13.14, pip 26.1.2, PySide6 Essentials 6.11.1, Pillow 12.3.0, and ExifTool 13.59; the no-archive stage and final portable ZIP both pass the bundled-interpreter clean-machine gate. Production key `tag-manager-release-2026` is active in the public trust store; its private half is held in a dismounted BitLocker vault with automatic unlock disabled, a hash-matched private-domain backup and safely ejected offline removable backup, a separately held recovery code, and a verified private custody record. No raw key or encrypted vault was copied to a public-source or cloud location. The local production signature verifies independently, the canonical notes match the signed manifest and draft release body, and the offline bundle contains exactly the three signed assets. The 112,820,167-byte portable ZIP has SHA-256 `9ff13cb47aceb1c70304067ebd59e8c80346dd537fa3f15f9196e9ca82e1df0a`, the signed manifest has SHA-256 `5c10582a0f85887d2a24f47505f6ead3ddaddad494c3b2e232acf3f14664dbb5`, and the offline bundle has SHA-256 `2bb906e9404cbf7bca389536ffb58af23d106dcd6b5dc7d515b2f26e3e4f50e6`. Manual user review passed on 2026-07-18, completing the local `PKG-02`/`MIG-01` checkpoint. No file is staged or committed, and no GitHub upload, tag, publication, public repository, push, or visibility change was created.

This candidate is an internal implementation checkpoint. The `REL-02` implementation supplies private maintainer-tool separation, an exact allowlisted fresh-history export, deterministic reviewed-default inventory, canonical-notes/GitHub-body comparison, privacy scans, and clean-export build/package gates described in [Public source boundary](PUBLIC_SOURCE.md). User review and an explicitly approved checkpoint remain required before any public repository push, visibility change, or published release.
