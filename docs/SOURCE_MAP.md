# Source map

Where each component's source of record lives. **Every task pushes its branch to `DigitalSteel/CollectiGen-Dev` before it finishes.** Work that exists only in a Kanban scratch workspace is not done, and nothing may be released from it.

## Current state (until the MAIN-01 convergence lands)

The project grew as separate lines that forked from the same `core/` and `qt_app/` code. They are preserved here so nothing is lost while they are merged.

| Component | Branch in CollectiGen-Dev | Tip | Built from it |
| --- | --- | --- | --- |
| Media Organizer, Tag Encyclopedia, shared private tooling and docs | `main` | latest | Organizer and Encyclopedia work, agent rules |
| Suite Manager (with the TRN-01 Train receiver route) | `archive/trn01-manager-0.10.0` | `749048cb` | Manager 0.10.0-alpha.1 |
| Train | `archive/trn01-train-0.2.3` | `f69fed1f` | Train 0.2.3-alpha.1 |
| Generate | `archive/trn01-generate-0.1.3` | `261b88d1` | Generate 0.1.3-alpha.1 |
| Media Organizer public lane (retained guide source) | `archive/trn01-organizer-0.7.2` | `f6961821` | Organizer 0.7.2-alpha.1 |

The Manager branch carries the full suite history (560 commits) back to the public-source export `8fae47cb` of October 18, 2026. Train and Generate are their producers' sealed source trees plus one successor commit each.

`DigitalSteel/CollectiGen` (public) is a **publication target**, not a development line: release tags, assets and the public source export. Do not develop on its `codex/*` branches.

## Target (MAIN-01)

One `main` in `CollectiGen-Dev` from which every component builds:

1. Converge Manager, Train and Generate into one suite commit that still builds all three.
2. Merge that suite line into `main`. A three-way merge on the October 18 export already resolves most files automatically: 533 additions, 12 suite-newer files and 28 clean merges. The remaining 63 shared files, with 272 conflict hunks, mostly in training, generation and video, need reviewed resolution and tests.
3. Make the public export and every release come from `main`.

Until then, release each component from its branch above and record that commit in `BUILD-EVIDENCE.md`.
