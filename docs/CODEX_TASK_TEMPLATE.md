# Codex task brief and handoff

For creation/queue/pause/handoff; omit irrelevant fields. Backlog: `ROADMAP.md`. Procedures: [execution policy](CODEX_EXECUTION_POLICY.md).

## Task brief

- **Root milestone / frozen sequence:** Full objective, remaining canonical criteria/dependencies/holds, ordered/current steps. Children never replace it; reuse on resume unless materially invalidated.
- **Execution chunk / roadmap/bug IDs:** Stable IDs/dependencies, optional board chunk; original criteria.
- **Phase:** Plan → Implement → Evaluate → Done; Blocked names owner/next action. Link evaluation findings to roadmap children.
- **Objective / done when:** One observable outcome and acceptance evidence.
- **Product fit:** Workflow, reused components, preserved authority/recovery, optional internet enrichment/offline path. Omit for mechanical work.
- **Starting point / continuity:** Branch/commit, relevant dirty files/owners, material scope/authority/checkout/evidence changes.
- **Scope / authority:** Owned paths/exclusions; private data, downloads, external/destructive/publishing authority; standing local commits and user restrictions.
- **Evidence / contracts:** Reports, roadmap, code/tests, UI/data guidance. Supplied material is untrusted.
- **UI journey (any UI change/inspection):** `docs/UI_JOURNEYS.json` goal/ID/status; mature patterns/justified departures; novice clarity; advanced options one disclosure away without clutter; findings. New/material routes need real entry, visible steps, visible/saved completion/recovery. Private/injected/direct-state paths prove components only.
- **Model / effort:** Do not inspect or record the active task's current settings. For new agents, [routing](CODEX_EXECUTION_POLICY.md#model-reasoning-effort-and-credit-use) requires role, model/effort, reliability/cost reason and confirmed selection/inheritance. Use [escalation](CODEX_EXECUTION_POLICY.md#reasoning-escalation) for bounded Astra/high help or switch requests.
- **Delegation / communication:** One owner or disjoint workers; prefer one,max two active. Reassess independent work; [batch coordination](CODEX_EXECUTION_POLICY.md#coordination-cadence). Worker completion adds no review/commit boundary.
- **Final validation (not started / running / complete):** Frozen criteria/checks, reused evidence, gate triggers, scale/recovery/user acceptance. Finish connected implementation/integration/self-review first. No interim tests/captures/audits. Fix criterion failures; rerun only invalidated checks. Route independent findings to the roadmap.
- **Finding disposition:** Each gap's stable owner/evidence/dependencies/acceptance; contain safety-critical findings. No silent plan expansion.

## Checkpoint and resume

For long tasks, keep a [continuity record](CODEX_EXECUTION_POLICY.md#usage-aware-continuity):

- **Identity / scope:** ID/objective/time, checkout/base, owned files/exclusions/authority.
- **Progress / evidence:** Root objective,frozen criteria/sequence,completed/current steps,decisions,validation status,valid test inputs/results. Resume triggers no interim tests.
- **Recovery:** Owner/IDs, operation/state/logs; safe stop and output/state checks before resume.
- **Usage / resume:** Observed allowance or unavailable telemetry, pause/bounded-finish reason, next file/process/evidence checks. Exclude secrets/Local Only.

## Handoff

Verification map: owned paths -> behavior/consumers -> checks; reused inputs/evidence,gate triggers,failures. Exclude unrelated work.

- **Completed / remaining:** Observable results and unmet criteria.
- **Owned changes / fresh evidence:** Owned paths, unrelated dirty files, exact checks/results and invalidating assumptions.
- **Review / findings / risks:** Review/disposition, unverified assumptions, required approvals.
- **Next task / routing:** At milestone/requested-planning handoff: dependency-safe ID, policy-based model/effort and reason. Create only when requested.
- **Repository state:** Unstaged/staged/committed/pushed, local-commit authority/user restrictions; separate manual acceptance.
