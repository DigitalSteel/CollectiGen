# Windows distribution and trust contract

This document records the approved `DIST-01` decision for CollectiGen public
prereleases and v1.
`docs/ROADMAP.md` remains the status and priority authority. This contract does
not authorize publication, account creation, signing-service enrollment, or a
change to the application-update signing key.

## Approved portable-only decision

CollectiGen's public Windows distribution ships as one **portable Windows x64 ZIP**. It does not ship an
MSI, MSIX, EXE installer, per-user installer, or per-machine installer. The
portable application continues to use its existing signed application-update
transaction and exact rollback rather than introducing a second installer-owned
update authority.

CollectiGen's public Windows distribution does **not** use Azure Artifact Signing (formerly Trusted
Signing) or another paid recurring Authenticode service. This user-approved
boundary avoids a recurring signing charge. The decision may be reassessed only
through a later roadmap change and explicit approval. A no-cost service for
qualifying public open-source projects may be evaluated after the public source
and release process meet that service's eligibility and custody requirements,
but it is not a release dependency or promise.

The absence of CollectiGen Authenticode is not hidden:

- the ZIP and CollectiGen-authored launch scripts have no Windows publisher
  signature;
- Windows may identify the download or launcher as an **unrecognized app** or
  **Unknown publisher**, and Microsoft Defender SmartScreen may display
  **Windows protected your PC**;
- on a device whose policy blocks unsigned or unknown software, including some
  Smart App Control or enterprise configurations, **Run anyway** may be absent;
- a clean file hash or valid release-manifest signature proves integrity against
  the reviewed release key, not Microsoft publisher reputation or safety; and
- no documentation may promise that a clean package avoids Defender, SmartScreen,
  browser-download, antivirus, or enterprise-policy warnings.

## Distributed README

Every future distributed build, including a private test candidate, must have a
concise README that lets people understand what to expect when downloading
that specific version. This applies to the README inside the package and any
README accompanying the downloadable artifact. Lead with a version-specific
product overview in the plain, user-facing tone of release notes:

- The exact version, its alpha/release status, and what users can do in this build.
- Its main new features, improvements, and fixes, summarized from the canonical
  versioned release notes. Keep version-by-version history in the changelog.
- Known limitations, experimental or unavailable capabilities relevant to the
  advertised workflows, and requirements that affect whether the build fits
  the user's needs. Do not present roadmap plans as shipped features.
- After that overview, brief extraction/startup instructions, relevant upgrade
  or backup guidance, and working links to the user guide, full release notes,
  support, and privacy.

Do not copy the repository README wholesale. Build commands, architecture,
roadmap IDs, internal approval gates, agent coordination, test counts, profiling
logs, and implementation evidence belong in contributor or maintainer
documentation. Explain essential user consequences in plain language, including
unsigned-build status and meaningful testing limitations, without overstating
readiness. A test candidate may link to a separate concise testing guide.

Before handing off a new build, inspect the actual distributed README, verify
its version, capability claims, and change summary against the build and
canonical release notes, and check its startup instructions and links in the
delivered layout. This rule does not establish that existing packages comply.

## Tester documentation delivery

Limit alpha tester deliveries to what people need for the exact version they
download. Lead with the version-specific README, a short testing checklist, and
an optional concise user guide. Retain practical prerequisite, privacy, support,
security, backup/recovery, and license information. Describe available behavior,
meaningful limits, safe next actions, and how to report results.

Keep maintainer contracts, internal plans and approvals, developer processes,
build evidence, test logs, future commercial offers, and full development history
outside the tester handoff. This includes this distribution contract itself.
Public-source eligibility does not establish suitability for the tester package.
Keep required license/attribution payload and executable support resources;
preserve bounded in-app release history and its date metadata when reducing the
delivered changelog. Do not remove canonical source history to shorten a package.

Use an explicit tester-document allowlist and verify links against the actual
delivered layout. Match startup and verification instructions to the assets and
publication status actually supplied; an unpublished local candidate must not
require absent signed-release files. Keep build evidence separately for
maintainers rather than beside the tester's reading material.

The maintainer-only 2026-09-11 alpha documentation audit records the current
inclusion, wording, link, and application-consumer findings.
Implementation and package verification remain open under `ALPHA-01`; the
existing v0.98.0-alpha.1 artifact has not been changed by this decision.

## Why portable-only

The portable package already has the behavior an installer would otherwise need
to duplicate: a private Python/Qt runtime, explicit Microsoft Visual C++ system
prerequisite, immutable application inventory, signed online/offline updates,
restart-time replacement, data-migration snapshots, failed-startup recovery, and
exact rollback. Ordinary startup and application updates do not need elevation
when the folder is writable by the user.

Adding an installer would create a second owner for application files, upgrades,
repair, rollback, and removal. Per-machine installation would also introduce UAC
and standard-user write conflicts; per-user installation would add shortcuts,
registry state, uninstall records, and another recovery surface without adding a
current capability that requires Windows package identity. CollectiGen currently
needs no file association, shell extension, background service, protocol handler,
or system-wide component.

The tradeoff is deliberate: users extract a ZIP, choose a stable writable folder,
and start `Start_CollectiGen.bat` themselves. The public distribution does not promise Start-menu or
desktop shortcuts, Add/Remove Programs integration, automatic file associations,
managed enterprise deployment, or one-click uninstall.

## Privilege and data ownership

CollectiGen itself runs as the current user. Do not place the portable folder
under `Program Files` or another location that requires administrator writes.
The separately obtained official Microsoft Visual C++ x64 prerequisite may show
a Microsoft-signed UAC prompt because it installs system-wide; CollectiGen never
silently downloads or elevates that installer.

Application payload and mutable state are logically separate but may live under
the same portable folder. `data/user`, models, caches, the durable
`data/optional-components` Python profiles, update state, logs, backups,
Training, Output, and external image libraries are not application payload and
are never replaced by an application update. Core-runtime readiness follows the
checked-in dependency pins and lock, so an application-only patch can reuse an
exact runtime built for an earlier application version. A genuine core-runtime
repair replaces only `data/runtime`; it does not remove optional profiles or
models. Deleting the portable folder is therefore **not** a safe uninstall when
any wanted user state remains inside it. Before removal, users must export or
copy the wanted user-owned state and verify the destination. An eventual
installer must preserve that same rule and may never remove user data by
default.

## No-cost release verification

The first-install trust boundary has four visible layers:

1. Obtain release assets from the official public repository over HTTPS. Record
   the release tag and exact asset names. GitHub transport and immutable-release
   evidence are useful provenance but do not replace CollectiGen's own checks.
2. Run `Get-FileHash -Algorithm SHA256` on
   `CollectiGen-VERSION-windows-x64.zip` and compare the complete 64-character
   value with both the `.sha256` companion and the artifact hash in
   `collectigen-release.json`. A mismatch stops installation.
3. For the independent cryptographic check, use the reviewed public-source copy
   of `tools/Verify-ReleaseDownload.ps1` with the ZIP, release manifest, detached
   signature, and `data/defaults/release-trust.json`. It verifies the RSA-3072
   release signature, active key, artifact name, byte size, SHA-256, internal
   portable-manifest hash, and every inventoried payload file.
4. After extraction, normal startup validates the bundled runtime. Application
   updates repeat the signed manifest, artifact, portable manifest, and per-file
   verification before replacement and retain the existing rollback transaction.
   A damaged portable runtime uses only the verified hash-locked repair path;
   failed or declined repair stops without changing an unrelated system Python.

The offline RSA release signature is intentionally distinct from Authenticode.
It protects CollectiGen's online and offline update contract and remains verifiable
without Microsoft, a certificate subscription, or network access. Initial trust
in the public verification script and release public key must come from the
reviewed public-source boundary or another independently recorded copy; a verifier
downloaded from the same compromised location as a malicious archive cannot create
trust by itself.

## Release and clean-machine gate

The required `DIST-01` gate validates the exact unsigned release candidate on the
release host and documents that host's observed behavior without generalizing it
to every device. Before the first public-alpha announcement, the exact published
candidate must also be downloaded from its public origin with Mark of the Web
and exercised on a clean non-administrator Windows profile. Record all warnings,
blocks, recovery paths, screenshots, and exact text. A separate administrator
profile and Smart App Control-capable system remain broader `QA-02` beta evidence
when they are not available for the bounded alpha gate.

The required release-host matrix must cover:

- the current supported Windows 11 x64 release host under an ordinary
  non-elevated launch, with elevation used only for checks that require it;
- Defender and any available Explorer, SmartScreen, or Smart App Control state
  without changing security policy merely to manufacture a test condition;
- extraction, first start, any warning or block shown, and the documented recovery
  path without disabling security globally;
- a writable path containing spaces and Unicode, a read-only/unavailable path,
  and a path whose permissions prevent an in-place update;
- online and offline Visual C++ prerequisite recovery, including refusal of an
  unsigned, wrongly named, wrongly signed, old, or damaged Microsoft installer;
- no-network startup, manual offline update, interrupted update, damaged package,
  supported-version upgrade, failed-startup rollback, and deliberate rollback;
- preserving `data/user`, models, libraries, backups, and other mutable state when
  replacing or removing application files; and
- exact SHA-256, detached-signature, portable-manifest, internal-file, component,
  license, privacy, and public-source verification for the final ZIP.

Windows 10 is outside the ordinary public test baseline because its general
Home/Pro support ended before this decision. `DOC-01` must publish the exact tested
Windows editions/releases and any narrower limitation; passing on an older system
does not silently create a support promise.

## Current external references

- Microsoft code-signing options and current SmartScreen implications:
  <https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options>
- Microsoft Defender SmartScreen overview:
  <https://learn.microsoft.com/en-us/windows/security/operating-system-security/virus-and-threat-protection/microsoft-defender-smartscreen/>
- Windows 11 release information:
  <https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information>
- Microsoft Smart App Control overview and state values:
  <https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview>
  and <https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/appcontrol>
- Windows distribution-path comparison:
  <https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/choose-distribution-path>
- Application update and rollback contract: [UPDATE_AND_MIGRATION.md](UPDATE_AND_MIGRATION.md)
- Microsoft prerequisite boundary: [../WINDOWS_PREREQUISITES.md](../WINDOWS_PREREQUISITES.md)

These web references are time-sensitive and must be rechecked for the exact
`ALPHA-01` publication candidate and again during `QA-02`.

## Current implementation evidence

On 2026-07-20, the focused application-upgrade, portable-runtime, versioning,
and public-source selection passed 48 tests. The standalone verifier accepted a
synthetic correctly signed release and rejected both a forged detached signature
and a byte-modified portable ZIP. PowerShell parsing, public-source manifest
parsing, and `git diff --check` also passed.

A fresh hash-locked Python 3.13.14/PySide6 Essentials 6.11.1/Pillow 12.3.0/
ExifTool 13.59 runtime then produced a disposable v0.15.2 validation package.
The clean-package gate used the bundled interpreter with a system-only `PATH`,
passed the component/license audit, and inventoried 3,825 payload files totaling
about 303 MB. The locally generated ZIP, its SHA-256 companion, and the
browser-downloaded copy matched exactly. Disposable validation hashes belong in
the task evidence; the public release manifest remains the authority for a
published artifact's exact bytes.

The browser-download, Mark-of-the-Web, Explorer, SmartScreen, Defender, Smart App
Control, standard-user/administrator, Unicode-path, and removal/data-retention
evidence must be refreshed against an exact publication candidate. `DIST-01` is
complete as the portable-only, Authenticode-deferred product decision; the first
public-origin alpha evidence is owned by `ALPHA-01`, and the broader final beta
matrix remains owned by `QA-02`.

The next local matrix found and fixed `BUG-042`: ExifTool 13.59's Windows
bootstrap misread its own companion-file location when the portable folder
contained `Ω`. CollectiGen now creates a process-local ASCII junction to the
same verified bundled directory, leaving the real application and user data in
place. The rebuilt package passed the complete clean-machine gate after
extraction beneath `DIST-01 Matrix\Unicode Ω path`. An update attempt with a
real Windows ACL denying writes to an application file failed without changing
the current application or `data/user`; after the denial was removed, the same
verified pending update applied and retained the user settings.

The in-app browser also downloaded a localhost-served package with the exact
expected size and SHA-256, but Windows attached no `Zone.Identifier` stream.
That proves only local browser transport and archive integrity. It is explicitly
not Mark-of-the-Web, SmartScreen, Defender, or public-origin evidence. Those
observations remain optional hardening for a future downloadable candidate.

## Host-valid Windows trust evidence

On 2026-07-20, a clean working tree at v0.15.3 produced the exact unsigned
portable ZIP and an extracted 3,825-file package on Windows 11 Pro 25H2 build
26200.8875. This is a currently serviced General Availability Channel build,
not a Windows Insider build. The build passed its bundled-interpreter,
component/license, portable-inventory, and Unicode-path gates before security
scanning.

Microsoft Defender reported antivirus, real-time protection, behavior
monitoring, downloaded-file IOAV protection, network inspection, cloud
reporting, and PUA protection enabled with signature version 1.455.246.0 and
signature age zero days. Two on-demand custom scans then completed normally:

- the exact `CollectiGen-0.15.3-windows-x64.zip` scan completed in 32 seconds;
- the extracted package scan completed in 3 seconds; and
- no detection whose resources matched either package path was recorded.

This is bounded evidence for one Defender configuration at one time. It is not
a safety certification, allowlisting promise, reputation result, or replacement
for rescanning the final published bytes with then-current signatures.

Smart App Control could not be exercised on this host. Its
`VerifiedAndReputablePolicyState` was `0` (**Off**), and `CiTool.exe -lp`
reported both the enforcement and evaluation policies as not currently
enforced. Microsoft documents `0` as Off, `1` as Enforce, and `2` as
Evaluation. No registry, Code Integrity, Defender, SmartScreen, or account
setting was changed for this test.

The current host does not provide the optional separate clean-profile rows.
The package gate passed under an ordinary non-elevated process, and the
read-only security inventory/Defender scan used an approved elevated process,
but those are not distinct standard-user and administrator accounts. A future
public-origin candidate with Mark of the Web on separate clean profiles, including
a Smart App Control-capable system, is required where specified by `ALPHA-01`
before the first public-alpha announcement; the broader matrix remains `QA-02`
work before beta.
