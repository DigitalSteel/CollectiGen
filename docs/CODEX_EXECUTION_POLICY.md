# Codex execution policy

Procedures that support [`AGENTS.md`](../AGENTS.md). Read only the section you need. `AGENTS.md` and [`ALPHA_RELEASE_BAR.md`](ALPHA_RELEASE_BAR.md) take precedence. The previous, much longer version of this policy is in Git history at commit `34f9a7c713fed07ce81d80f360e4077e9f7d0c9f`. It is not in force.

## Contents

- [Milestone plan, execute, validate](#milestone-plan-execute-validate)
- [Bounded context and output](#bounded-context-and-output)
- [Model, reasoning effort, and credit use](#model-reasoning-effort-and-credit-use)
- [Reasoning escalation](#reasoning-escalation)
- [Usage-aware continuity](#usage-aware-continuity)
- [Delegation details](#delegation-details)
- [Verification ladder](#verification-ladder)
- [Review milestones and manual feedback](#review-milestones-and-manual-feedback)
- [Commit and release wrap-up](#commit-and-release-wrap-up)

## Milestone plan, execute, validate

1. **Plan once.** Read the milestone's roadmap slice, the affected code and any blockers. Write a short plan on the task or card: goal, steps, owned paths, the checks that will show it works.
2. **Build it.** Implement, integrate and write tests. Running a focused test while developing is fine; do not stage repeated validation campaigns.
3. **Validate at the end.** Run the planned checks once. Fix failures caused by the change and rerun only what the fix affects.
4. **Route new findings.** An unrelated bug or idea goes to the roadmap or bug backlog with a one-line note; it does not join the current plan. Contain anything that risks user data right away.
5. **Close.** Report what works, what does not, and what was not verified. Then commit and hand off.

Change the plan when the evidence shows it is wrong. Say what changed and why, in one line.

## Bounded context and output

Decide what question a read must answer before running it. Search for exact files and symbols, read small excerpts and stop once the question is answered. Filter large tool output before printing it. Save long logs to a file and report the path and the relevant lines. Never print secrets or Local Only content, including in temporary files.

## Model, reasoning effort, and credit use

Pick the cheapest setup likely to finish reliably the first time.

| Work | Starting point |
| --- | --- |
| Mechanical edits, small docs, inventories | Efficient model, low effort |
| Routine implementation, focused fixes, evidence gathering | Efficient or capable generalist, medium effort |
| Milestone coordination, multi-file work with known contracts | Capable generalist, medium effort |
| Ambiguous defects, cross-workflow design, recovery or migration design | Advanced reasoning model, high effort |

Use what the creation tool actually exposes. Do not inspect or change the active task's settings, and do not claim a setting changed unless the tool confirmed it. On the owner's Kanban board, route by the `kanban-coding-routing` guidance in the coordinating profile where it exists.

## Reasoning escalation

When a specific question (a diagnosis, a design choice, a recovery approach) would clearly benefit from a stronger model, delegate that one question as a bounded, read-only investigation with the relevant files, what has been tried and the exact question. Evaluate the answer yourself; do not adopt it blindly. If the whole task is beyond the current model, stop at a safe point and ask the owner whether to switch.

## Usage-aware continuity

For long tasks keep one short checkpoint (current state, next step, where outputs are) in the task record or `.tmp/agent-checkpoints/<task-id>/checkpoint.md`. Update it before long operations and before pausing. If usage limits are close, finish or safely stop the current operation, update the checkpoint and tell the owner where things stand. Never kill a write or migration midway to save usage.

## Delegation details

One owner per milestone. Delegate only independent pieces worth the briefing cost; at most two active workers. Workers get disjoint writable paths and do not stage, commit or publish. The owner integrates, verifies and hands off.

### Coordination cadence

Give workers a compact brief: goal, owned paths, relevant evidence, constraints, and how to show it is done. Batch messages. Wait for results instead of polling. Reuse a worker whose context still applies.

On Kanban: a worker crash or timeout with no task error is an infrastructure fault, so retry it. A NO-GO verdict must name a fix, and the coordinator turns that into a fix card in the same pass.

### Bounded work items and post-evaluation

Each card or delegated item has one observable outcome. When it finishes, check the outcome against the card, not the worker's own claim of success.

## Verification ladder

Choose checks from what changed. `tools/test_suites.py plan [paths...]` previews the affected suites, and `tools/test_suites.py run <suite...>` runs them.

| Change | Checks |
| --- | --- |
| Docs, task administration, metadata | `tools/documentation_audit.py --file <doc>` and `git diff --check` |
| Agent rules or task template | the instruction-budget test in `tests/test_roadmap_slice.py` |
| Test-only or isolated code | the new and directly affected tests |
| Ordinary feature or fix | affected suites; affected 1080p screens for UI changes, via `collectigen-ui-review` |
| Shared core, startup, dependencies | the full suite (`tools/test_suites.py run full`) |
| Data writes, migrations, recovery, scale | focused fault, rollback or scale checks for the affected path |
| Packaging and releases | [`ALPHA_RELEASE_BAR.md`](ALPHA_RELEASE_BAR.md) |

A failure that also occurs on the base commit with the same test IDs is pre-existing. Record it, but don't block on it. Evidence stays valid while the code, fixtures and dependencies it covered are unchanged. Stop testing once the selected checks pass.

## Review milestones and manual feedback

Manual testing by the owner is optional and never blocks implementation. Finish the connected workflow and exercise it yourself with tests, synthetic fixtures and UI tools first. If something can only be checked by a person or on specific hardware, give the owner one short list of what to try, what to expect and what would be a regression. Collect a whole manual pass before fixing its findings in one batch.

## Commit and release wrap-up

- **Local commits:** standing authority for task-owned, reversible changes after the relevant checks pass and the diff has been self-reviewed. Prefer one commit per completed result. Stage only owned paths and check the staged diff. Never commit secrets or Local Only content.
- **Pushes and PRs:** push task branches to `DigitalSteel/CollectiGen-Dev` and open draft PRs. Never push the shared dirty checkout, force-push or rewrite history.
- **Public source:** publish from the clean public export only, after its privacy and allowlist check passes.
- **Packages and releases:** standing approval (November 20, 2026) covers building, tagging and publishing a prerelease that meets [`ALPHA_RELEASE_BAR.md`](ALPHA_RELEASE_BAR.md). Signing is done by the owner. After publishing, update the README download links and read them back.
- **Navigation:** when entry points or ownership change, update [collectigen-navigate](../.agents/skills/collectigen-navigate/SKILL.md) references and run `tools/codebase_map.py` in the same commit.
- **Versions:** follow `VERSIONING.md`. App versions do not imply schema or knowledge-version changes.
- **Handoff:** what changed, checks and results, anything unverified, repository state.

If the sandbox reports `Unable to create '.git/index.lock': Permission denied`, request escalation for the first scoped index-writing command; if it is denied, report it once rather than retrying.
