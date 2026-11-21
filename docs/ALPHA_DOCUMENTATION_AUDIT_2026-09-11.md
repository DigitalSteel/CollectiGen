# Alpha documentation delivery audit — 2026-09-11

The v0.98.0-alpha.1 tester delivery contains substantially more documentation than testers need. Several documents are maintainer contracts, and some mix current user guidance with old evidence, future plans, private workflow instructions, and links to files not delivered. The version-specific README is a useful starting point; the rest of the delivery needs the same audience boundary.

The user accepted a narrower, version-specific tester audience and requested a local documentation commit. This records the audit and agreed delivery direction; packaging implementation and release approval remain outstanding.

Product fit: make downloading, trying, and reporting on the exact alpha easier by reusing canonical release notes, existing Help, and feedback guidance, while preserving privacy, recovery information, and license notices.

## Verified scope

- Actual artifact: `dist/candidates/v0.98.0-alpha.1/e441dd22/CollectiGen-0.98.0-alpha.1-windows-x64.zip`.
- SHA-256 independently matches the supplied checksum: `4dee2a7506bea7d9f26dfc4941db3a8421cf86216bcd515f8dccfc2b3f04b21e`.
- Reviewed all 30 project Markdown documents in the ZIP, including the two nested READMEs, plus the separately delivered TESTING and BUILD-EVIDENCE documents. Reviewed package inclusion rules, relevant checks, and direct Help/release-history consumers.
- The 28 ZIP Markdown documents with corresponding candidate-sidecar copies have identical text. The brand and prerequisite READMEs were read directly from the ZIP without extracting or running its contents.
- License text and bundled dependency documentation are a separate retention category, not discretionary user-help clutter. This is not a legal review or a source/data privacy audit.
- No external links were visited or externally verified. Markdown target checks below concern existence within the actual ZIP, not anchor validity or online availability.
- The project Python launcher returned Access denied when invoking roadmap_slice. Relevant roadmap/policy text was read directly with PowerShell. No application suites or new package build were run for this read-only investigation.

## Findings

### 1. Maintainer contracts are explicitly selected for the tester package

`tools/Build-PortablePackage.ps1:43-90` copies contributor/funding documents and five named documentation files. Lines 115-119 separately include WINDOWS_DISTRIBUTION. Copying the entire assets directory also includes the brand-authoring README. These are deliberate selections, not an accidental recursive copy of the entire repository documentation directory.

The package does not contain ROADMAP.md itself, but contains numerous references and excerpts of its internal process vocabulary.

The clearest inappropriate documents are:

- `docs/UPDATE_AND_MIGRATION.md:22`: repository branching policy, development checkout paths, a dated user authorization, and restrictions on agent actions. Lines 43-47 describe key creation/signing and rotation procedures. Lines 79-111 inventory migration internals and future retirement boundaries. Line 117 contains old test counts, old artifact hashes, and operational signing-key custody details. Line 119 calls an older checkpoint internal and links to an absent maintainer document.
- `docs/WINDOWS_DISTRIBUTION.md:3-22`: roadmap ownership, publication authority, commercial signing decisions, and future evaluation policy. Lines 39-67 even contain the instruction that maintainers must write user-facing READMEs. Lines 142-273 contain release gates and historical host/testing evidence.
- `docs/OFFLINE_FIRST_AUDIT.md:3-6,66-90`: roadmap authority, implementation-level test matrix, future adapter requirements, and AI evaluation gates.
- `docs/PUBLIC_MEDIA.md:3,40-89`: documentation ownership and developer commands for recreating test captures, checking fingerprints, and updating source allowlists.
- `assets/brand/README.md:3-25`: roadmap owner, owner approval history, design exploration, and asset-build process.

These documents should stay in the appropriate maintainer/source documentation. Useful consequences for testers should be rewritten into short ordinary instructions, rather than shipping the contracts.

### 2. Some text is inconsistent with the actual downloaded candidate

- `docs/USER_GUIDE.md:27-29,47-71` directs the reader to obtain and verify signed release assets. The retained local candidate supplies a ZIP and checksum, not the release manifest/signature pair. README:47-48 and TESTING:34-36 correctly describe an unsigned, unpublished local alpha. A tester needs instructions for the files actually delivered, with public-release verification documented separately when applicable.
- `docs/OFFLINE_FIRST_AUDIT.md:26-27` says there is no background update check or startup fetch. USER_GUIDE:430-438 and UPDATE_AND_MIGRATION:7 document the off-by-default startup check. The absence of unsolicited checks should not be worded as absence of the supported opt-in behavior.
- `PRIVACY.md:60-69` describes local training integration as planned, whereas README:3 and USER_GUIDE:276-287 describe a supported local SDXL recipe. Current network behavior needs reconciliation with the actual supported setup flow; deleting the future-plan paragraph alone is insufficient if it omits a current network entry point.
- WINDOWS_DISTRIBUTION retains v0.15.x host evidence and UPDATE_AND_MIGRATION retains v0.11.0 evidence inside a v0.98 delivery. Historical evidence can be legitimate maintainer material, but it should not be a tester's guide to the current candidate.
- WINDOWS_PREREQUISITES:36 and its duplicate Prerequisites/README refer to the portable v1.0 boundary. The prerequisite instructions should identify the alpha consistently.

### 3. The general guide and support/privacy copy still expose development process

Most of USER_GUIDE contains useful current workflow guidance. It is 578 lines, however, and mixes those instructions with implementation descriptions and future work:

- Lines 3-7: private checkpoint and separate publication approval framing.
- Lines 414-417: private maintainer default-promotion workflow.
- Lines 425-428: publication approval and internal signed-channel compatibility value.
- Lines 571-575: future AI-02 implementation direction.

Keep concise availability and safety limitations, but remove internal approval/architecture explanations and plans from the tester guide. Explain the action, its result, and a useful recovery step.

SUPPORT:5 and FUNDING:5-13 describe future paid offerings and roadmap requirements. SUPPORT:47-50 adds internal triage/inbox process. PRIVACY:9 explains developer-assistant operating rules, and :71 names roadmap and audit-tool requirements. Preserve the user-facing privacy guarantees, optional network actions, support route, and explicit sharing choices; keep developer enforcement procedures separately.

RECYCLE_AND_ORPHAN_RECOVERY has useful safety content, but opens with roadmap/shared-contract IDs and includes journal internals, a deletion checkpoint identifier, and test/visual coverage. Fold short recovery instructions into the user guide; retain the technical contract in maintainer documentation.

### 4. Actual package links are broken

A relative Markdown file-target scan found 147 missing-target occurrences after excluding the valid licenses-directory link:

- 142 CHANGELOG archive links, starting at CHANGELOG:1303, reference four absent `docs/history/changelog/` files.
- THIRD_PARTY_NOTICES:31 links to absent `tools/trainer-sources/sd-scripts/LICENSE.md`.
- assets/brand/README:3 links to absent docs/ROADMAP.md.
- OFFLINE_FIRST_AUDIT:87 links to absent AI_BASELINE_EVALUATION.md.
- PUBLIC_MEDIA:89 links to absent BRAND_IDENTITY.md.
- UPDATE_AND_MIGRATION:119 links to absent PUBLIC_SOURCE.md.

There are also plain-text references to omitted documents, such as PRIVACY's SUPPORT_BUNDLES reference, which this Markdown-link count does not include. Fix the license-notice destination appropriately rather than treating notices as removable clutter. Do not fix the other broken links by bundling more maintainer documentation.

### 5. Current checks preserve the wrong inclusion boundary

- `tools/Test-PortablePackage.ps1:12-33` requires the internal contract/audit documents to exist.
- Its lines 34-49 check selected media references, not all delivered Markdown links.
- `tests/test_public_documentation.py:291-328` checks public-export inclusion and explicitly expects the package builder/verifier to mention these documents.
- `tests/test_distribution_readme.py:7-32` covers the generated README but not the rest of the package's editorial audience.

The fix needs a tester-document allowlist and actual-package link/content checks, with distinct public-source and tester-package expectations. A public-source document is not automatically appropriate to include as desktop user guidance.

### 6. Retain application-consumed history deliberately

`core/release_notes.py:50-103` loads up to 12 installed versioned notes and reads dates from CHANGELOG.md. The What's New action uses that service (`qt_app/main_window.py:1617-1628`). Removing CHANGELOG outright currently raises an unavailable-history error; its full prose is not needed by that service.

Use a compact generated package changelog containing the required date headings and appropriate version summaries, or supply an explicit release-date index before removing it. Keep bounded recent notes behind What's New without making the entire development history part of the tester reading path. Ordinary Help uses in-code page guidance, and About uses product/version text and brand assets; neither needs the maintainer contract Markdown files.

## Complete project-document disposition

Paths below are relative to the ZIP's top-level application directory unless marked sidecar.

| Document | Proposed tester delivery |
| --- | --- |
| README.md | Keep. Main entry point: exact version, available workflows, changes, limitations, startup, testing/help links. |
| CHANGELOG.md | Replace delivered copy with compact version/date history sufficient for What's New. Preserve full canonical source history. |
| CONTRIBUTING.md | Source/contributor documentation; omit from tester package. |
| FUNDING.md | Omit future commercial plans from tester package. |
| LICENSES.md | Keep license scope and repair any delivered references as needed. |
| PRIVACY.md | Keep concise current privacy/network behavior; separate development procedures and future plans. |
| SECURITY.md | Keep short vulnerability-reporting guidance appropriate to the delivery channel. |
| SUPPORT.md | Keep concise feedback/support instructions; remove planned paid terms and private inbox/triage process. |
| THIRD_PARTY_NOTICES.md | Keep; fix missing license target and separate acquisition/build evidence from notices where appropriate. |
| WINDOWS_PREREQUISITES.md | Keep practical setup/repair instructions; correct v1.0 wording. |
| assets/brand/README.md | Omit authoring/process document; retain actual assets and applicable attribution/license material. |
| Prerequisites/README.md | Short location-specific pointer/instructions; avoid a second full guide that can drift. |
| docs/USER_GUIDE.md | Keep a shorter current-version guide, focused on supported tasks, data/backups, recovery, offline use, and troubleshooting. |
| docs/OFFLINE_FIRST_AUDIT.md | Omit; summarize current network behavior in PRIVACY/user guide. |
| docs/PUBLIC_MEDIA.md | Omit authoring contract; retain only useful guide images and necessary attribution. |
| docs/RECYCLE_AND_ORPHAN_RECOVERY.md | Omit technical contract; retain user recovery steps in guide. |
| docs/UPDATE_AND_MIGRATION.md | Omit technical contract; retain candidate-appropriate update, backup and rollback instructions in guide. |
| docs/WINDOWS_DISTRIBUTION.md | Omit maintainer decision/evidence contract; retain relevant startup, Windows warning and removal guidance. |
| docs/releases/v0.88.0-alpha.1.md | Retain only as bounded What's New history; keep release prose user-facing. |
| docs/releases/v0.88.0-alpha.2.md | Same bounded history role. |
| docs/releases/v0.89.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.90.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.91.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.92.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.93.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.94.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.95.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.96.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.97.0-alpha.1.md | Same bounded history role. |
| docs/releases/v0.98.0-alpha.1.md | Keep current canonical notes and use them to generate the README. |
| TESTING.md (sidecar only) | Keep a short exact-version tester checklist; include with the actual tester handoff, not just maintainer evidence. |
| BUILD-EVIDENCE.md (sidecar only) | Keep separately for maintainers; omit from tester handoff. |
| evidence/ (sidecar only) | Keep separately for maintainers; no need in ordinary tester handoff. |

The project LICENSE, third-party license payload, component inventories, and required runtime assets remain outside this editorial reduction. Do not strip dependency license files or executable support tools simply because testers do not read them.

## Recommended smaller handoff

Lead with three practical documents: README, a short TESTING checklist, and an optional concise USER_GUIDE. Keep short privacy/support/security/prerequisite references and all applicable license notices. Current notes feed the README and What's New; recent history stays an optional in-app reference. Do not deliver the maintainer evidence folder, full development changelog, roadmap prose, future business plans, or contract/audit documents.

A tester should be able to answer: What can this version do? What changed? How do I start safely? What should I test? What is unavailable or risky? How do I recover or report a problem?

## Proposed implementation boundary and checks

Disposition: follow-up maintenance of DOC-01 within the active ALPHA-01 delivery work, not a new feature or a declaration that the alpha release gate is complete. Apply the user's narrower tester audience to the distribution contract, package selection, generation, and checks together. Preserve unrelated dirty work and all canonical history; this proposal does not archive or delete source documentation.

Recommended routing: Sol / high for the coupled documentation generation, package selection, and regression-check correction. This recommendation concerns future work, not the active task settings.

Checks for a later implementation:

1. Preview a change-scoped plan covering document sources/generation, package selector/verifier, release-history consumers, and public-source export expectations.
2. Verify the exact tester document allowlist and working relative links against a synthetic package, including a deliberate forbidden maintainer document and a broken-link case.
3. Verify current README/guide/testing version and capability alignment, local-candidate versus published-release asset instructions, and required license destinations.
4. Verify What's New dates/history still load from the reduced delivered content; retain existing Help/About behavior.
5. Inspect the generated tester documents and run the relevant documentation/package tests and diff checks. A fresh package subsequently needs its documented artifact/runtime/inventory gates; this investigation does not rerun unrelated application suites.

The original investigation changed no source, canonical documentation, package, or Git index. This retained maintainer audit and the linked distribution/roadmap requirements record its outcome. Packaging implementation remains open and the retained v0.98 candidate is unchanged. No manual application test is needed to confirm these documentation findings.
