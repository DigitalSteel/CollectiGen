---
name: collectigen-verify
description: Verify a CollectiGen change or prepare a local checkpoint using task-owned scope, affected checks, and valid retained evidence. Use for verification and checkpoint requests, not general questions or automatic release qualification.
---

# CollectiGen verification

Use the current checkout's [verification ladder](../../../docs/CODEX_EXECUTION_POLICY.md#verification-ladder)
and [test maintenance contract](../../../docs/TEST_MAINTENANCE.md). They own
requirements; this skill assembles the workflow without duplicating their gates.
Resolve these links from this repository skill's installed location.

## Timing

Use the [milestone execution rule](../../../docs/CODEX_EXECUTION_POLICY.md#milestone-plan-execute-validate).
Prepare the check map during planning; run tests/checkpoint commands only once
the whole connected plan is implemented, integrated and source-reviewed. Do not
verify each helper, child commit or checkpoint. Write tests during implementation
without running them. Fix final criterion failures and rerun only invalidated
checks; independent discoveries belong in the canonical roadmap.

## Scope and preview

- Reuse the current task's ownership and evidence map. Otherwise inspect Git
  status and the relevant diff, then name owned source/test/document paths,
  direct consumers, exact checks, and any additional contract gate and trigger.
  A read-only audit needs an inspection scope, not a test run.
- Preserve unrelated changes, including other hunks in an owned file. File-level
  ownership cannot isolate mixed hunks; include their dependency effects in the
  evidence or report that limitation. Never reset or stash another owner's work.
- Use synthetic fixtures. Do not inspect live libraries, Local Only material,
  ignored user data, or private defaults. Name new files explicitly; do not scan
  untracked files to discover scope.
- Run project commands from the checkout using its `.venv\Scripts\python.exe`.
  Preview exact owned paths with `tools/test_suites.py plan ... --json`.
  Review the module list, unknown paths, visual scopes, and full-checkpoint flag.
  A coarse mapping is a reason for bounded dependency review, not an automatic
  full run or permission to waive a named gate.

## Execute and retain evidence

When the preview matches the justified scope, use:

```powershell
& '.\.venv\Scripts\python.exe' -B tools\test_suites.py checkpoint --owned-only PATH1 PATH2
```

Replace `PATH1 PATH2` with the actual owned paths. Default checkpoint mode also
includes tracked changes; use it only when that whole scope belongs to this task.
The owned mode records omitted tracked source changes and still fingerprints
dependencies. It does not certify omitted work or grant commit authority.

If the planner cannot express a justified narrow check, execute the exact focused
commands and retain a concise ledger explaining the selected coverage and any
remaining gate. Do not omit owned source files from a checkpoint merely to make
its plan smaller. Do not call partial evidence full-suite coverage.

Read the new report's status, check results, dependency mode/fallback reasons,
reused origins, omitted scope, and remaining gates. Reuse only matching evidence;
do not edit fingerprints or replace failure records. A broad fallback does not
require more tests: it only limits cache reuse. Investigate failures or stale
inputs; a same-input failure followed by a pass is not resolved by retrying.

Stop once the frozen final checks pass. Add UI, scale, recovery or artifact
checks only for a required frozen gate or a final failure/fix that invalidates
that boundary; independent concerns go to the roadmap. For changed Qt behavior,
use the companion `collectigen-ui-review` skill. Prepare one manual walkthrough
only if meaningful user-visible risk remains.

## Handoff

Apply the [navigation maintenance rule](../../../AGENTS.md#review-and-handoff)
to the owned change. Update affected map rows and validate paths/symbols when
navigation changed; keep them with the code in any authorized commit. No map
rewrite or validator run is needed for ordinary internal edits.

After the connected plan's final validation and documentation reconciliation,
commit its coherent authorized result. Internal implementation slices are not
new test/commit boundaries; report owned versus unrelated
work, evidence and pending acceptance. Passing checks do not authorize pushes,
tags, publication, task closure or release qualification.
