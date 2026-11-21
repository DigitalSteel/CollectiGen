# Application versioning

This policy applies to CollectiGen application releases and approved runnable checkpoints. Schema, knowledge, adapter, cache, and dependency versions remain independent compatibility identifiers and must not be inferred from the application version.

## Application version

CollectiGen uses semantic versioning in `MAJOR.MINOR.PATCH` form with an optional
SemVer prerelease suffix. During the pre-1.0 period:

- increment **PATCH** for a compatible checkpoint containing fixes, documentation, tests, or internal improvements without a meaningful new user-facing capability;
- increment **MINOR** for a compatible checkpoint containing a new workflow, capability, or material change in user-visible behavior;
- reserve **MAJOR** for the first declared complete product generation or a
  later intentionally compatibility-breaking application release. The first v1
  checkpoint is the mostly stable, feature-complete `1.0.0-beta.1`, governed by
  the `QA-02` acceptance gate in `ROADMAP.md`. Known roadmap features are not
  deferred merely to reach that version. Later beta checkpoints increment the
  prerelease number; promotion to stable `1.0.0` requires separate approval
  after beta evidence and is not implied by passing the first beta gate.

The first public Community alpha uses an exact SemVer prerelease such as
`0.x.y-alpha.1` and is published as a GitHub prerelease. For update compatibility,
its signed manifest retains the existing `beta` channel value; documentation and
release surfaces call this the **prerelease (currently alpha)** channel. This does
not satisfy or rename the `QA-02` feature-complete beta gate.

`version.py` is the application-version source of truth. `APP_TITLE`, created-by provenance, release manifests, release-build runtime manifests, and the changelog must agree with it. Runtime readiness after installation is governed by the independently versioned dependency contract: an application-only patch does not invalidate an otherwise exact runtime merely because the runtime was built for an earlier application version. A task commit does not require a version increment merely because code changed; an approved checkpoint intended for users to run does.

## Release workflow

### Writing user-facing patch notes

The versioned files in `docs/releases/` supply **What's New in CollectiGen**,
the release bundle, and the GitHub Release body. Curate them for users; do not
copy the development log or turn every completed task into a release bullet.

- Include only new features, changes to available features, and bug fixes that
  users can observe in that version. Describe the action or problem in familiar
  product terms and explain the practical result.
- Use **New features**, **Improvements**, and **Bug fixes** when useful, omitting
  empty sections. Combine related changes instead of listing implementation steps.
- Omit test tools, fixtures, benchmark harnesses, audits, documentation bookkeeping,
  refactors without an observable effect, and experiments for unavailable features.
  Keep their evidence in the owning engineering records.
- Describe a background-processing change only through its user-visible benefit,
  such as faster searches or a corrected readiness indicator.
- Keep compatibility, recovery instructions, and known limitations only when they
  help users decide how to use or update the application. Never present internal
  qualification as an available feature.
- Review every bullet against the actual version changes before release. If a
  checkpoint has no user-visible changes, say so briefly rather than filling its
  notes with internal work. Preserve published signed artifacts unchanged.

Before requesting approval for a distributable checkpoint:

1. Decide whether the checkpoint is patch, minor, or major and explain the choice.
2. Move its notes from **Unreleased** to a dated
   `vMAJOR.MINOR.PATCH[-PRERELEASE]` changelog section, then restore an empty
   **Unreleased** section for later work. Create the matching
   `docs/releases/vMAJOR.MINOR.PATCH[-PRERELEASE].md` as the concise canonical
   user-facing notes; the release bundle and GitHub Release body must consume
   that same text, and a release check must refuse normalized-text divergence.
3. Update `VERSION` in `version.py`. Change schema or knowledge versions only when their own data contracts require it.
4. Ensure the portable runtime, schema-v2 portable package inventory, and signed release manifest include the same application version.
5. Build the release assets through the process in [Application update and migration](UPDATE_AND_MIGRATION.md): verify the portable package, create the stable/beta manifest from the canonical notes, sign its exact bytes with the offline release key, and build the manual/offline bundle. Apply the portable-only, Authenticode-deferred warning and first-install verification contract in [Windows distribution and trust](WINDOWS_DISTRIBUTION.md), including an independent `tools/Verify-ReleaseDownload.ps1` pass from reviewed public source. Do not generate, tag, upload, or publish those assets without the required approvals. `REL-02` must pass before any public source push, repository-visibility change, or release publication.
6. Run the version-consistency test, signed-manifest/hash tests, sequential upgrade/recovery matrix, relevant release checks, packaging smoke, and `git diff --check` before the distributable checkpoint's approval boundary. Eligible local source commits follow the execution policy's standing authority without a separate commit question.

Agents must call out a missing or stale application version during pre-commit and release wrap-up. Eligible local source commits use the [standing local-commit authority](CODEX_EXECUTION_POLICY.md#commit-and-release-wrap-up); they do not approve a distributable checkpoint or publication. Tags, distribution artifacts and releases retain their separately required approvals; never describe a release as published without evidence.

## Branch and channel policy

The repository workflow is defined with the stable/beta update contract in [Application update and migration](UPDATE_AND_MIGRATION.md): protected `main` is the stable-candidate line, protected `beta` is the beta-integration line, and short-lived `codex/ROADMAP-ID-description` branches hold development work. Promotion into either protected line requires review and the checks proportional to that change. Release trust still comes from the signed manifest, exact artifact hashes, canonical notes, and immutable published assets, not from the branch name. Creating the public repository, remote branches, protection rules, tags, or releases remains separately approved work.
