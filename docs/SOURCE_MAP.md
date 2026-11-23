# Source map

`main` in `DigitalSteel/CollectiGen-Dev` is the source for every component: Media Organizer, Tag Encyclopedia, Suite Manager, Train, Generate, and shared tooling. Develop against `main` and push task branches to the private Dev repository. Work left only in a local scratch workspace is not a release input.

Build each release from a reviewed `main` commit and record the exact commit, component version, and build inputs in `BUILD-EVIDENCE.md`. Component versions and packaging boundaries remain independent. Use the applicable frozen-source manifest for Manager, Train, and Generate. The general public export and the component source export have separate allowlists.

`DigitalSteel/CollectiGen` (public) is a publication target, not a development branch. Publish only through the reviewed allowlisted export; do not publish private Git history or develop on its `codex/*` branches.

## Retained release history

These refs are historical build evidence, not development or new release lines:

| Component | Archived ref in CollectiGen-Dev | Commit | Release |
| --- | --- | --- | --- |
| Suite Manager | `archive/trn01-manager-0.10.0` | `749048cb` | 0.10.0-alpha.1 |
| Train | `archive/trn01-train-0.2.3` | `f69fed1f` | 0.2.3-alpha.1 |
| Generate | `archive/trn01-generate-0.1.3` | `261b88d1` | 0.1.3-alpha.1 |
| Media Organizer | `archive/trn01-organizer-0.7.2` | `f6961821` | 0.7.2-alpha.1 |

The convergence takes `suite/main` as a second parent, retaining Manager history back to the October 18, 2026 public-source export `8fae47cb`. Do not squash or rebase the convergence merge.
