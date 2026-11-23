# Alpha release bar

This is the definition of done for shipping an alpha or beta prerelease of Suite Manager or any module on the existing beta channel. It replaces per-release qualification campaigns. If something here conflicts with `PUBLIC_RELEASE_PROCESS.md`, `PACKAGED_UPDATE_DELIVERY.md`, `SUITE_PENDING_DELIVERY.md` or `ASSISTANT_GUIDE_BUILD.md`, this file wins for prereleases. Stable (non-prerelease) and commercial releases still follow `PUBLIC_RELEASE_PROCESS.md`.

## Authority

The owner's standing approval of November 20, 2026 covers building, tagging and publishing a prerelease that meets this bar, without a separate confirmation. **The only owner action in a normal release is signing.** Ask for it once, on one card, when the unsigned candidate is ready: name the files to sign and the command to run.

## The bar

A release is ready to publish when all of these are true. Record each in the candidate's `BUILD-EVIDENCE.md`.

1. **Source.** The exact source commit is pushed to `CollectiGen-Dev`: `main`, or until the source lines are converged, the component branch listed in [`SOURCE_MAP.md`](SOURCE_MAP.md). CI passed where it covers that branch. The public export from the existing exporter passes its privacy/allowlist check. Never release from a commit that exists only in a scratch workspace.
2. **Version and notes.** The version follows `VERSIONING.md`. Release notes come from the changelog and include a **Known limitations** section.
3. **Build.** Built with the existing builder for that component (`tools/Build-ReleaseBundle.ps1`, `tools/Build-PortablePackage.ps1`, the component packager, or the recorded Manager pack command in [Manager packaging](#manager-packaging)). Record the command, the source commit and the SHA-256 of every artifact.
4. **Signed.** The owner signs through the existing route (`tools/Sign-ReleaseManifest.ps1`). Verify the signature before publishing.
5. **Smoke tested on a disposable install** (for example `C:/Program Files/CollectiGen-Suite`, after saving a reset copy):
   - **Module:** install fresh; update from the currently published version; launch, do one representative action with synthetic data, close, reopen and confirm saved work.
   - **Suite Manager:** as for a module, plus confirm it still lists and launches the installed modules, and that Repair or rollback returns to the currently published Manager.
6. **Published and read back.** Modules first, Manager last. Download the published assets anonymously and check them against the pinned trust store. `tools/Verify-ReleaseDownload.ps1` handles the legacy `portable-windows-x64` kind only; for `component-package` assets use the stock component release verifier until the release script covers both. Confirm Suite Manager offers the new version on the beta channel. Update the README download links.

## Module compatibility range

Generate and Train compile a Manager range (`minimum_manager_version`, `maximum_manager_version_exclusive`) into their production document, and Manager refuses a module outside it. A tight upper bound locks out the next Manager release and forces every component to be rebuilt together.

- Use `maximum_manager_version_exclusive: "1.0.0"`. Raise `minimum_manager_version` only when a module needs a newer Manager feature.
- `workspace_contract_version` is the compatibility guard. Bump it, together with Manager's support for it, only for a genuinely breaking change.
- A module bug fix should ship alone, without a Manager release.

## What does not block a release

- Missing receipts, hashes or evidence from earlier releases. Each release proves itself with the steps above; it does not need to reconstruct how older ones were made.
- Re-deriving builder, toolchain or packager versions that are already pinned in the repository or recorded below.
- Tests that fail identically on the base commit. List them in `BUILD-EVIDENCE.md`.
- Full-suite reruns for code the release did not change.
- Update paths from versions older than the currently published one. If an older path is known to need an intermediate step, say so in **Known limitations** (for example, "update Train to 0.2.0 first").
- Ambiguous wording in older documents. Make the reasonable choice and note it.

## When something fails

- A smoke check fails: fix it and rebuild, or hold back only that component and ship the rest if they do not depend on it.
- Signing is unavailable: leave the unsigned candidate in `dist/candidates/vVERSION/SOURCE/` and put a single signing request on the release card.
- A genuine product question comes up (what users should get): ask the owner once, with a recommended answer.

Do not open inventory, reconciliation or preflight cards to work around a failure.

## Candidate layout

- Scratch builds: `.tmp/release-work/vVERSION/SOURCE/`.
- Handoff: `dist/candidates/vVERSION/SOURCE/` (or `C:/CollectiGen-Release-Work/dist/candidates/` outside the checkout), holding the artifacts, `.sha256` sidecars, release notes and `BUILD-EVIDENCE.md`.

`BUILD-EVIDENCE.md` is one page: component and version, source commit, build command, artifact hashes, signature check, smoke results, read-back results, pre-existing test failures, known limitations.

## Manager packaging

Suite Manager updates are Velopack packages. Once a Manager release has been built with this bar, record the exact `vpk` version, the hash of its source package and the full pack command here, then reuse them. Change them only on purpose, as a reviewed change to this file.

- Velopack `vpk` 1.2.161, upstream `vpk.1.2.161.nupkg` SHA-256 `2b56ce117f803fc70c103cb423bd040e395e40370f6ff6e10818e9ff9c26a323`, run on .NET 8 (`tools/net8.0/any/vpk.dll` with its `vendor/` folder alongside). Channel metadata must be `beta-win-x64`.

Pack the unchanged guarded child (`dist/CollectiGenManager` inside the verified child checkpoint). Use a clean environment without inherited `VPK_*` overrides and an empty output directory outside the child. From Git Bash, with native paths set in `vpk`, `child`, and `output`, the verified `0.10.0-alpha.1` invocation is:

```bash
dotnet "$vpk" --skip-updates pack \
  --packId collectigen.suite-manager \
  --packAuthors collectigen.suite-manager \
  --packTitle collectigen.suite-manager \
  --packVersion 0.10.0-alpha.1 \
  --channel beta-win-x64 --runtime win-x64 \
  --packDir "$child" --mainExe CollectiGenManager.exe \
  --outputDir "$output" --delta None --noInst \
  --noDefaultExclude --exclude '(?!)'
```

For the next candidate substitute its exact version and verified paths. `vpk` 1.2.161 rejects `--noInst` and `--noPortable` together; `--noInst` keeps setup generation off. The incidental portable ZIP and feed files stay in scratch and are not release inputs. Keep the app check enabled. Retain only the full NUPKG and evidence, enforce the existing 96 MiB archive cap, and run the stock detached inventory producer against the exact NUPKG. Confirm that its payload is byte-for-byte the checkpoint child plus the generated execution stub, `Squirrel.exe` and `sq.version`. Leave signing to the existing owner-operated route.

## Signing safety

Never create keys, enroll signers, read key material or mount signing media. Never overwrite a published asset or delete a release. Never publish from the shared dirty checkout.
