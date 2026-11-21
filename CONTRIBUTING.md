# Contributing

Thank you for helping improve CollectiGen. Before opening a change, search existing issues and explain the user problem, authority or privacy consequences, and verification performed. Security vulnerabilities follow `SECURITY.md`, not a public issue.

## Task branches and pull requests

Start from the maintainer-approved SHA on a new branch. In a private development checkout, use the task packet and `docs/ROADMAP.md` for scope and completion criteria. Use `AGENTS.md` and the project skills present on the same branch. For a public task, use the contributor instructions present in the approved public checkout. Reuse your fork for public work and use the assigned task branch for shared private work. Open a draft PR against the specified base. Include the baseline SHA, changed files, checks and results, and unresolved acceptance criteria. Push revisions to the same PR branch. The maintainer handles merge and release decisions.

## Windows development checkout

Use Python 3.13 and a fresh local environment. For the private development tree with both requirements files present, run from the repository root:

```powershell
py -3.13 -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install --require-hashes -r requirements-runtime.lock
& '.\.venv\Scripts\python.exe' -m pip install -r requirements-dev.txt
& '.\.venv\Scripts\python.exe' -B tools/roadmap_slice.py --preface-only
```

For code changes, preview focused checks with `tools/test_suites.py plan` and the owned paths. Use synthetic profiles and fixtures. A component-source export may omit the development lock files, full test suite, or private procedures. Use the setup documented for that export and ask for a different baseline if the assigned workflow requires files it omits.

## Hermes session onboarding

Start Hermes from the repository root so the session workspace and the nearest `.git` ancestor resolve to the same checkout. In the desktop app, set the session workspace to the repository root.

```powershell
cd <CollectiGen-Dev checkout>
hermes
```

The first session in a reviewed checkout reports repo-local skills that are present but not loaded. After reviewing the checkout, trust it once from the repository root:

```powershell
hermes skills trust
```

Start a new Hermes session inside the trusted checkout, then confirm `collectigen-navigate`, `collectigen-ui-review`, and `collectigen-verify` appear in the session skill index tagged `[project]` before relying on them. Run `hermes skills untrust` to revoke trust.

## Contribution terms

By intentionally submitting a contribution for inclusion, you license it under the same applicable license as the material changed:

- original application code and scripts: `AGPL-3.0-or-later`;
- original documentation, diagrams, and copyrightable compiled-knowledge selection, organization, or additions: `CC-BY-SA-4.0`;
- third-party material: its existing upstream terms, with every required notice and source route preserved.

No contributor agreement grants CollectiGen or its maintainers a private relicensing right. You must have the right to submit the work and must identify copied, adapted, generated, or AI-assisted material whose provenance or license needs review. Do not submit material whose terms are unknown or incompatible.

## Privacy and repository boundaries

Never submit private images, Image Knowledge, prompts, Metadata, local paths, credentials, support bundles, model weights, generated caches, signing material, private release records, or Local Only content. Use small synthetic fixtures. Preserve exact raw evidence and user-reviewed knowledge when changing parsers, migrations, reconciliation, or export behavior.

New runtime dependencies, model sources, network behavior, schemas, public assets, and bundled data require an explicit roadmap contract plus license, provenance, privacy, recovery, and packaging review. Keep changes focused, add proportionate tests, update the roadmap and changelog when behavior or requirements change, and do not weaken offline operation or data authority for convenience.

See `LICENSES.md`, `THIRD_PARTY_NOTICES.md`, and `PRIVACY.md` for the complete boundaries.
