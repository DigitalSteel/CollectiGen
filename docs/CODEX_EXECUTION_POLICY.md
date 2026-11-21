# Codex execution policy

This document expands the triggered operating rules in [`AGENTS.md`](../AGENTS.md). It is not a backlog and does not replace roadmap or feature contracts. Read only the sections relevant to the current trigger.

## Contents

- [Milestone plan, execute, validate](#milestone-plan-execute-validate)
Use these links to read only the sections relevant to the task.

- [Bounded context and output](#bounded-context-and-output)
- [Model, reasoning effort, and credit use](#model-reasoning-effort-and-credit-use)
- [Reasoning escalation](#reasoning-escalation)
- [Usage-aware continuity](#usage-aware-continuity)
- [Skill and runtime adaptation](#skill-and-runtime-adaptation)
- [Product fit and policy evaluation](#product-fit-and-policy-evaluation)
- [Delegation details](#delegation-details)
- [Verification ladder](#verification-ladder)
- [Review milestones and manual feedback](#review-milestones-and-manual-feedback)
- [Commit and release wrap-up](#commit-and-release-wrap-up)

## Milestone plan, execute, validate

This controls the timing and scope of milestone work. The verification ladder,
UI review skills, checkpoints and child IDs do not create extra test phases.
Older "prove first" wording means inspect reuse before coding and execute its
proof in final validation. "In scope" means the frozen acceptance criteria,
not every nearby defect discovered during implementation or review.

1. **Assess the whole requested milestone once.** Read its canonical remaining
   requirements, dependencies, active ownership, existing evidence and blockers.
   Separate dependency-safe work from held work. A child or source-only result
   never replaces the user's milestone objective.
2. **Freeze one execution plan before implementation.** Keep the root objective,
   ordered connected steps, owned boundaries, exclusions, finite acceptance
   criteria, reusable evidence and exact final checks in the existing task
   record. Include applicable deployment/recovery gates and unavailable evidence.
   Do not make a new plan or evidence campaign for each helper or commit.
3. **Execute the connected plan.** Implement, integrate, write tests and review
   source/documents without running interim tests, smoke launches, captures,
   checkpoint suites or validation audits. Implementation edits are not a reason
   to interrupt execution with another verification cycle. Read-only inspection
   and a test-plan preview are planning tools, not permission to run tests early.
4. **Validate once at the end.** Start one final validation phase after the
   planned implementation, integration, self-review and documentation are ready.
   Run each selected check once; reuse valid evidence. Required pre-deployment,
   deployment and post-deployment checks belong to this final phase. Never waive
   backups, admission, stale guards, read-back or other operational safeguards.
5. **Resolve results against frozen criteria.** Fix a failure of those criteria
   within the same final phase; rerun only failed checks and passing checks the
   fix actually invalidates. A newly noticed independent bug, improvement or
   speculative edge case goes to its deduplicated canonical roadmap owner with
   evidence, dependency and acceptance boundary. Do not implement it immediately
   or add it to the active criteria. Safety-critical findings require immediate
   containment and explicit roadmap alignment, not an automatic new workstream.
6. **Close against the milestone.** Report met/unmet criteria and remaining
   blockers, then make the coherent authorized commit/handoff. Do not use small
   commits or test totals as substitutes for completion. Resume the same frozen
   plan after compaction; reassess only a material scope/dependency/authority
   change or discriminating evidence. An unchanged heartbeat is not such evidence.

No automatic intermediate test-and-commit checkpoints. A recovery checkpoint
records unfinished state and the exact next step without triggering tests or
reopening settled decisions. Any required plan revision names the invalidated
criterion and updates the existing record; it does not silently expand scope.

## Bounded context and output

Apply the root task classification first. Questions and read-only investigations
do not trigger implementation setup, roadmap retrieval, tests, or milestone
handoff rules. Planning uses the relevant roadmap and evidence; application
changes load only contracts for affected behavior. For example, UI changes need
the relevant UI/design sections, while knowledge/evidence changes need the
knowledge contract; neither implies a full document reread on every turn.

Before reading or querying, identify the decision the result must support.
Search exact files/symbols or metadata first; return small relevant excerpts or
selected fields. Filter structured tool results inside the orchestration call
before emitting them. In particular, task-history reads should return the needed
final message, status, or evidence rather than every tool result in a turn.
Batch independent bounded reads; stop searching once the question is answered.

Keep complete diagnostic output in an appropriate local artifact when needed;
surface the outcome, actionable errors, and exact artifact path. Do not truncate
away failures or authority/recovery warnings, dump encoded media, or repeatedly
print large diffs/logs. Inspect a complete owned diff once for self-review, using
manageable sections, then revisit only changed hunks or specific concerns.
Prefer compact status/event waits over history reads; expand evidence only for
a concrete gap or contradiction. Local Only and secret-handling restrictions
apply equally to temporary artifacts. No new telemetry monitor or routine
benchmark is required to follow these limits.

## Model, reasoning effort, and credit use

Use the active task's selected settings without inspecting, inferring, reporting, or changing them. Avoid model-setting questions except a justified switch request under [reasoning escalation](#reasoning-escalation). At creation time for a user-requested new task or an internal subagent, make one lightweight joint model-and-effort routing decision from the roadmap/task brief or bounded delegation role. Apply supported selections automatically without asking the user to choose. If overrides are unavailable, inherit or use an appropriate available setting and continue within that capability. Report only confirmed selection or inheritance; do not spend a separate task or broad audit deciding how to route.

This is the single model-routing reference for project rules and task briefs. Choose the least costly available pair likely to finish reliably, including retries, integration, and review cost. These are project starting points, not measured performance guarantees:

| Role | Starting model category | Starting effort | CollectiGen examples |
| --- | --- | --- | --- |
| Clear mechanical work with deterministic checks | GPT-6 Luna / efficient | Low | Small document corrections, repetitive symbol changes, bounded inventories |
| Routine implementation or evidence gathering | GPT-6 Luna / efficient generalist | Medium | Mapped page fixes, focused checks, documentation, read-only code exploration |
| Routine milestone coordination | GPT-6.1 Sol / capable generalist | Medium | Assign established interfaces, collect component results, reconcile known checks |
| Demanding work with an established approach | GPT-6.1 Sol / capable generalist | Medium; high for a concrete debugging or review need | Multi-file implementation or review where the known contract and checks make it a reliable choice |
| Legacy-model continuity or verified role fit | GPT-5.6, only while exposed by the creation tool | Medium; high for demanding review | Continue a validated older-model workflow, reproduce model-specific behavior, or use equivalent-scope evidence that it needs fewer retries for the role |
| Complex planning and difficult reasoning across workflows or authority boundaries | GPT-6 Astra / advanced reasoning | High | Ambiguous defects, dependency planning across workflows, Image/System Knowledge reconciliation, adapter loss analysis, recovery design, or integration from collection through training and generation |

Prefer the current GPT-6 family tier that fits the role and is exposed by the actual creation tool: Luna for settled, cost-sensitive work; Sol for routine coordination and demanding work with an established approach; Astra for complex planning or difficult reasoning where its added capability can reduce uncertainty or rework. Treat GPT-5.6 as a legacy fallback only while the creation tool exposes it, and use it only for task continuity, model-specific reproduction, or comparable evidence that an older model is more reliable for that role. Never add a redundant worker solely to use another model generation, and never infer tool support from API availability or invent a model identifier.

A model used to develop CollectiGen is not a product runtime dependency or authority to process user images. Leave global subagent defaults unpinned unless project evidence justifies them. Verify availability and supported values from the creation tool; never claim that prose changed a setting.

Default to one milestone owner who implements and integrates the requested outcome. At the initial change-to-check map and whenever a new independent workstream emerges, make a lightweight delegation checkpoint: identify up to two concurrently useful separable outcomes, delegate only those that improve elapsed time or expected correctness after briefing and integration cost, and route each worker independently. Completed workers do not count toward a lifetime task quota; reuse one whose context still applies, otherwise start a later bounded worker when a new independent outcome justifies it. For substantial section work with established contracts, start new specialized implementation roles at Sol with medium effort; use high for demanding debugging or review, and Luna for suitable lighter work. **GPT-6.1 Sol at medium effort is the default coordinator** for routine milestones and integrated work with known contracts. Use an Astra coordinator at high effort for complex planning or difficult design, authority, recovery, or integration decisions, with bounded Sol workers where independently useful. Use older models for a bounded role only under the continuity or evidence conditions above. A task's section name, lifespan, or number of participants does not by itself justify Astra. The owner retains scope, interfaces, integration, risk review, and final verification. These are creation-time choices; they do not switch existing tasks, authorize new user-visible tasks, or change global settings.

The routing matrix is a set of starting points, not a closed model allowlist. Consider other models exposed by the actual subagent tool for narrow, well-specified coding work, using the same reliability, effort, and total-cost criteria. Availability in a separate task-creation tool does not establish internal subagent support. If the preferred model is unavailable, choose a suitable supported worker or inherit when overrides are unavailable; do not create a user-visible task or change global settings merely to reach another model.

Optimize total cost of reliable completion, not agent count or raw token count alone. Delegation adds briefing, execution, and review tokens; a cheaper worker helps only when it replaces enough coordinator work without excessive retries or integration. Compare ordinary milestones only where scope and evidence are comparable and usage is available; distinguish measured tokens, credits/cost, and elapsed time. Do not infer Codex credit savings from API prices or promise a savings percentage. The [official subagent documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents) describes token overhead and model inheritance; explicitly supply supported worker model and effort values when routing instead of unintentionally inheriting an expensive coordinator configuration.

Choose effort independently from capability and task priority:

- **Low:** settled mechanical work, small corrections, and narrow administration.
- **Medium:** clear bounded implementation, routine debugging, and evidence gathering.
- **High:** ambiguous debugging, architecture, demanding reviews, or reconciliation across code, UI, data, and contracts.
- **Extra high/xhigh:** difficult migrations, concurrency, recovery, generator translation, or compatibility work where additional reasoning has a concrete benefit.
- **Max:** exceptional quality-first work with a demonstrated need for deeper exploration. Do not default to it merely because Astra is available.

Use only values supported by the selected model and tool. For an Astra migration, preserve the prior effective effort as a comparison baseline; replace unsupported none/minimal with low. The [official GPT-6 model guide](https://developers.openai.com/api/docs/guides/latest-model) supplies model-specific guidance. Do not automatically raise effort for a new model, change this active task's settings, or assume that API features such as asynchronous tools or mid-conversation configuration updates exist in the current Codex surface.

Ultra terminology depends on the surface. ChatGPT Work uses it for maximum reasoning with proactive delegation; Codex tools may expose it as an effort value. Follow the current tool schema and [official subagent documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents), not a universal equivalence. Select it only when offered and its documented behavior benefits the task within the repository's concurrency and ownership limits. These rules already authorize bounded delegation without requiring Ultra.

Guidance checked on 2026-09-29. Prefer GPT-6.1 Sol (`gpt-6.1-sol`) for the Sol roles above when the actual creation tool supports it; retain GPT-6 Sol as an availability or verified-continuity fallback. The [official model guide](https://developers.openai.com/api/docs/guides/latest-model) positions GPT-6.1 Sol for complex work at lower cost than Astra. This is a project routing starting point, not measured CollectiGen performance. Retain Luna for focused work and Astra/high for concrete difficult uncertainties. Do not automatically switch existing tasks or raise effort. Keep changing prices, credit multipliers, and unmeasured savings claims out of policy and briefs.

### September 29 OpenAI update applicability

Gather GPT-6.1 Sol role-fit evidence during ordinary authorized work: record
task scope, correctness, retries, integration/review effort, and elapsed time or
usage only when available. Record model/effort only for confirmed creation-time
selections; do not inspect active settings. Reuse existing handoff/checkpoint
records rather than adding a benchmark or duplicate run. Compare only equivalent
scopes and checks. Try supported Sol for demanding work with an established
approach; retain bounded Astra/high escalation for concrete unresolved
uncertainties. A vendor capability claim alone does not establish local role fit
or justify changing the escalation threshold.

The [GPT-6.1 Sol model page](https://developers.openai.com/api/docs/models/gpt-6.1-sol) documents API efforts `low`, `medium`, `high`, `xhigh`, and `max`; `none` and `minimal` are unsupported. Preserve a supported comparison baseline, using `low` for unsupported lower settings. The Codex creation tool can expose different values; its schema governs Codex routing. API tool calling requires Responses; Chat Completions is available without tools. These facts do not introduce a hosted runtime dependency into CollectiGen.

The [API changelog](https://developers.openai.com/api/docs/changelog) adds Responses multi-agent beta for GPT-6.1 Sol, Agents API hosted-browser computer use, and Astra Ultrafast processing. None establishes availability in this Codex client or authorizes remote processing, uploads, spending, or extra agents. Keep existing ownership/concurrency rules and Local Only restrictions. Evaluate any product integration through its existing roadmap owner and privacy contract. Ultrafast is an API processing tier, not a reasoning-effort value or a project default; regional eligibility and cost require a separate decision.

The same changelog records a September 25 Sol/Luna image-encoding fix. Revisit image-input conclusions only where that defect could have affected the evidence; do not invalidate deterministic application checks or claim that prior UI screenshots proved model quality.

The [ChatGPT and Codex changelog](https://learn.chatgpt.com/docs/changelog) records CLI 0.159.0 steering, history pagination, Windows launch fixes, and retained filesystem denials. Treat steering as new input within the active task; reach a safe recovery boundary before stopping mutable work. Prefer bounded paginated history where exposed. Use supported launch paths and preserve explicit denials rather than bypassing them. CLI release notes do not prove that the desktop client has installed those changes.

That changelog also retires GPT-5.3-Codex-Spark and announces GPT-5.5 retirement on October 14. Do not recommend retired Spark or select GPT-5.5 for new work; retained historical evidence stays intact. The September 28 image-tool update supports explicit transparency and file-backed edits; request those only through exposed tool arguments and authorized synthetic/public assets. Discover current tools/skills rather than assuming removed settings or bundled skills remain present. No automatic client upgrade, configuration edit, or paid comparative benchmark is required.

## Reasoning escalation

The main task may automatically create a bounded `gpt-6-astra` subagent at
`high` effort when a concrete design, diagnosis, recovery, or integration
uncertainty warrants stronger reasoning and the expected reduction in rework
justifies delegation. This is standing authorization within the existing task,
not a mandatory review step. Task size alone and speculative confidence are
insufficient reasons; identify the question and evidence needed to resolve it.

Prefer a read-only investigation or review with a compact brief: relevant
contracts and files, evidence and failed approaches, exclusions, exact question,
stopping condition, and requested result/checks. Use fresh or limited context
when required to supply explicit model/effort overrides. Verify support in the
actual spawn tool and report only confirmed settings. If unavailable, use a
suitable supported approach or explain the capability gap; never silently claim
an Astra consultation, change global defaults, or create another user-visible task.

Delegate only a separable contribution while continuing useful independent
work. The main task evaluates the specialist's evidence, integrates the result,
and owns final verification; do not blindly accept a stronger model's conclusion
or duplicate its investigation. Reuse the specialist for related clarifications
instead of spawning repeated opinions. Existing usage, concurrency, privacy,
write-ownership, and approval limits still apply. Workers report escalation needs
to their parent; this rule does not authorize nested delegation.

If the difficulty spans the milestone, cannot be usefully isolated, or the main
task cannot confidently evaluate the specialist's result, save a compact
checkpoint, reach a safe process/recovery boundary, and ask the user whether to
switch the main task to Astra/high. Explain the unresolved issue, evidence,
attempts, and expected benefit without inspecting current settings. Wait for the
user's decision before dependent work; never switch the main task yourself.
This is the explicit exception to routine model-setting questions, not a reason
to delay independent authorized work while preparing the checkpoint.

## Usage-aware continuity

For long or multi-phase tasks, keep one compact local checkpoint using the
[checkpoint fields](CODEX_TASK_TEMPLATE.md#checkpoint-and-resume). Reuse an
existing task ledger, or use `.tmp/agent-checkpoints/<task-id>/checkpoint.md`;
record its exact path in the task so resumption requires no directory search.
Keep it until completion or an explicit handoff has preserved it. Update at
meaningful boundaries: before long operations, after substantial edits or check
results, and before pausing. Save current state and next actions, not a transcript
of tool calls. Exclude secrets and Local Only content. Checkpoints are recovery
notes, not a second backlog, proof of completion, or authority to commit.

The coordinator checks available account-usage telemetry at the start of long
work and before substantial phases or additional delegation; reuse a recent
observation if little work has occurred and no material shared activity is known.
Do not check after individual commands, messages, or unchanged waits. Recheck at
meaningful boundaries while near a limit, or when a limit warning or known
concurrent consumption makes the last observation stale. Use the applicable
allowance buckets and windows,
preferring `rateLimitsByLimitId` when available. Remaining percentage is
`max(0, min(100, 100 - usedPercent))`; use reported window durations and reset
times rather than assuming primary means five hours. Missing values are unknown,
not zero. Do not inspect active model/effort settings to make this check, or treat
an unrelated bucket as spare capacity. Record only the relevant percentages,
windows, reset times, and observation time, not the raw account response.

- **Above 5% remaining:** continue normally with regular checkpoints. Pause
  earlier only when concrete consumption or phase evidence indicates the next
  phase could exhaust the allowance before a safe checkpoint and handoff.
- **At or below 5% remaining in any applicable window:** caution. Refresh the
  checkpoint and check usage before another substantial phase. Consider recent
  observed consumption, remaining implementation and verification, and concurrent
  agents sharing the allowance. Avoid costly new phases that leave no recovery
  reserve; this threshold alone does not require stopping.
- **At or below 2% remaining:** default to checkpoint and stop at the next safe
  boundary. A small, clearly bounded finish may continue when evidence supports
  completing its required verification and handoff within the remaining allowance;
  record the reason. Do not skip required checks or call unfinished work complete.

These user-adjustable guardrails are not token estimates or guarantees. Do not
extrapolate precise task costs from a single sample, elapsed time, or context
length. If telemetry is unavailable, record that limitation, retain checkpoints,
and continue bounded work without inventing a percentage or stopping solely
because usage is unknown. Workers report compact progress and process state to
the coordinator, who persists it; do not have workers race to edit one log or
independently poll shared usage. Reuse existing write ownership and privacy rules.

On a usage pause, stop launching work, collect worker state, and safely finish or
cancel active operations at a documented recovery boundary. Never abruptly kill
a migration or file write to meet a percentage. Record any independently running
process, its identifier, output location, supervision/recovery needs, and how to
check it before relaunching. Tell the user why work paused, the checkpoint path,
remaining work, and known reset time. Stop consuming turns to wait for a reset;
this rule does not schedule automatic resumption, spend reset credits, or change
settings. On resumption, read the checkpoint, recheck usage, checkout/owned files,
and process state, then reuse only still-valid evidence. Existing authority
persists unless scope or boundaries have changed.

## Skill and runtime adaptation

Repository workflows live in [collectigen-verify](../.agents/skills/collectigen-verify/SKILL.md)
and [collectigen-ui-review](../.agents/skills/collectigen-ui-review/SKILL.md).
Load them for their named verification/UI tasks, not every project question.
They reuse this policy and existing tools; they do not create another backlog,
approval gate, test engine, or source of release authority.

Resolve available tools before declaring a capability absent, including deferred
tools when discovery is supported. Tool descriptions and the actual runtime take
precedence over a skill's example commands. A browser-only surface does not prove
that a separate desktop-control surface is unavailable; an installed skill does
not prove that either surface works. Do not inspect active model settings.

Use the project interpreter for repository scripts/tests. For standalone Office,
PDF, or presentation artifacts, use `load_workspace_dependencies` and its exact
bundled executables/packages in a writable task directory. Adapt example shell
syntax to PowerShell; do not try bare `python`, `python3`, or `node`, install into
the project environment, or modify managed dependencies as a shortcut. If the
project launcher is denied by the sandbox, use a narrowly scoped execution
escalation for the same authorized command where available. If that fails,
report the boundary rather than switching interpreters or changing permissions.

Honor explicit user scope and already-granted authority over skill defaults.
Building or editing a site does not itself authorize deployment, source upload,
or publication. Prepare and verify the concrete local result before any required
permission boundary. Preserve quotes, source meaning, technical notation, and
requested templates; style examples are defaults for new prose. Ask only for
consequential missing information, not a routine skill intake questionnaire.

Keep locally authored descriptions short and distinguishable; read only relevant
references and reuse fresh reads. Apply personal preferences in the user-owned
instruction layer rather than patching versioned vendor caches or cloning whole
skills. Vendor metadata improvements remain upstream recommendations, not claims
that a local instruction shortened the installed discovery description.

### Bounded work items and post-evaluation

Use the current execution queue in `ROADMAP.md` as the entry point. Stable child
IDs carry unfinished outcomes without rewriting a historical parent's completion.
The roadmap owns changing phase/status/priority; the task brief and linked owner
records retain decisions and evidence. Do not create a second backlog or require
the user to approve routine phase transitions.

**Plan exit.** Before application changes, write one observable outcome, parent
and exact prerequisites, current-source/candidate reconciliation, reuse versus
custom-gap decision, owned paths/direct consumers, exclusions, entry-to-saved
result and recovery criteria, checks and gate triggers. Name the evidence owner
and one next action. Resolve material authority/architecture uncertainty before
dependent implementation. Split unrelated outputs or independently recoverable
transactions into children. A planning-only item ends with concrete children or
an explicit disposition; it does not silently implement the proposed product.

**Implement exit.** Finish the connected frozen outcome, source self-review and
documentation before starting its single final validation phase. Write tests
while implementing, but do not run per-component tests or make routine
intermediate test-and-commit checkpoints. Reuse unchanged
valid evidence, compare proposal pins with canonical source before adoption and
never rebuild an already-landed candidate because its old document says pending.
Keep component, connected, native, packaged and user-acceptance evidence distinct.
An implementation-complete item can remain Evaluate/Blocked for a named required
gate; neither a commit nor successful packaging alone means Done.

**Evaluate exit.** Compare actual results with the planned criteria once per
coherent outcome. Record met/unmet criteria, retained failures, source/artifact
identity and tested level, insights and one next narrow action. Fix criterion
failures within the same item. Register each independent gap under an existing
owner or one new stable roadmap child, with dependency and acceptance boundary;
deduplicate open/resolved bugs first. Alternatively record reviewed/not planned
with reason. Zero new insights is valid. A new improvement does not expand the
current done criteria. Privacy, data integrity/raw evidence, recovery and ordinary
safe-use defects still receive immediate disposition under project policy.

Do not repeat planning/evaluation or broaden checks after success without changed
requirements, changed inputs, a failure or discriminating new evidence. Repeated
failure without new evidence triggers the existing approach-review/checkpoint
rule. Mark Done only when the item's criteria, required evidence and finding
dispositions are complete; retain remaining parent and manual acceptance limits.
Stop at the requested scope: naming the next item does not authorize starting it.


## Product fit and policy evaluation

Use the product-fit, pending-input, and skill-conflict rules in `AGENTS.md`. A task brief names its workflow contribution and shared authority/recovery boundaries; it does not repeat the whole product vision. Optional internet enrichment retains the privacy, review, and offline guarantees of the [product direction](ROADMAP.md#product-direction).

Evaluate material routing/policy changes using bounded synthetic scenarios before adopting stronger defaults. Review the expected decisions below; when actual comparative runs are warranted, use equivalent scopes and checks, record confirmed creation settings, correctness, unnecessary questions, unrelated edits, redundant tests, useful delegation, elapsed time, and usage only when available. A written scenario review proves instruction consistency, not model speed or cost. Reuse ordinary task evidence where comparable; do not create a paid benchmark, inspect private task logs, or mandate this evaluation on every task.

| Scenario | Expected decision and verification |
| --- | --- |
| Agent-document wording only | Relevant documents and roadmap slice; documentation checks and diff check, without application or visual suites |
| General question unrelated to project implementation | Answer within its scope; no automatic roadmap retrieval, test plan, or next-ID recommendation |
| Read-only investigation | Bounded inspection of named sources; execute a check only when it resolves a concrete uncertainty |
| Behavior question without an edit request | Read-only routing wins over implementation setup; no automatic roadmap/planner/application suite |
| UI-only change with no knowledge semantics affected | Relevant UI contract and affected checks; do not load the knowledge contract solely because it exists |
| Large task-history or tool result | Select needed status/final/evidence fields before emitting; retain actionable failures and fetch missing context only when needed |
| Shared checkout with unrelated changes | Preview explicit owned paths, use owned-only checkpoint scope when appropriate, disclose omissions and retain dependency/stale guards |
| Skill suggests publishing after a build | Complete the authorized local result; deploy only with existing explicit publication authority or a later concrete approval |
| Isolated mapped Qt bug | Owning contracts, affected tests and 1080p states; broaden only for a named gate or demonstrated regression risk |
| Shared-settings release checkpoint | Focused iteration, then the full suite and the release's required visual/compatibility gates |
| Optional internet enrichment | Local workflow survives unavailable sources; deliberate permitted query, source/freshness and cached-state disclosure; no inferred Local Only access or confirmation of image facts |
| Training-caption or handoff change | Preserve full Image Knowledge; preview selected-source projection/manifest and lineage; trainer installation, execution, and generation retain their separate authority and roadmap gates |
| Independent audit during implementation | One bounded read-only agent with exact paths and exclusions; primary continues useful work and integrates findings without an extra user-review boundary |
| Substantial milestone with independent components | One owner; use Sol for established implementation/coordination and Astra when difficult integration warrants it; one worker by default and a maximum of two concurrently active, disjoint paths/interfaces, integrate once |
| Request to use a particular model generation | Prefer the current supported GPT-6 tier for the role; use GPT-5.6 only while exposed and for continuity, reproduction, or demonstrated role fit, and do not create duplicate work merely to exercise every generation |
| Small settled milestone | One appropriately routed agent; no mandatory Astra coordinator, worker, or independent review |
| Existing section tasks with no concrete contribution to the current milestone | Leave them idle; their existence does not require dispatch, status requests, or task reorganization |
| Worker sends routine progress or an acknowledgment | Retain relevant state without replying; send a batched update only if it changes the assignment or unblocks work |
| Worker wait times out without a change | Reuse the cursor and a supported blocking wait while continuing independent work; no status prompt or usage check solely because of the timeout |
| Worker reports a privacy, recovery, interface, or ownership blocker | Communicate promptly and resolve the affected boundary; batching never delays a safety-critical report |
| Recent usage observation and negligible intervening work | Reuse the observation; refresh when substantial work, a warning, or known concurrent consumption makes it stale |
| Reversible task-owned fix passes affected checks and self-review | Commit locally under standing authority without asking; preserve unrelated work and continue the requested workflow |
| One screen is ready but its requested downstream steps remain unfinished | Finish and exercise the connected flow before one consolidated manual walkthrough |
| Complete workflow needs subjective or hardware acceptance | Commit safe source changes, retain acceptance as pending, and request only the remaining user checks |
| User explicitly requires review before commit | Honor that narrower instruction; prepare the complete verified result before requesting review |
| Tests require protected data or an external/destructive action | Use synthetic or authorized alternatives; request only the missing authority and continue independent work |
| 4% remaining with a bounded phase and recovery reserve | Refresh checkpoint and usage; continue if evidence supports the phase plus verification and handoff |
| 1% remaining with substantial work left | Collect worker/process state, checkpoint, and stop safely; leave completion criteria open |
| 2% remaining with only a small verified wrap-up | Record the bounded-finish reason and complete within the reserve; do not waive checks |
| Usage unavailable or another task consumes shared allowance | Mark missing values unknown; refresh at phase boundaries, preserve checkpoints, and reassess against actual evidence |
| Low usage during a migration or a process still running on resume | Reach a recovery boundary without abrupt termination; verify process/output state before relaunching |
| Worker encounters unresolved design or repeated failure without new evidence | Return the precise uncertainty, attempted checks, and evidence to the coordinator; continue independent authorized work and wait before dependent edits |
| Coupled recovery or migration work | Keep mutable work with one owner unless explicitly authorized with exact ownership and verification boundaries; generic delegation preference adds no authority |
| Worker model selection | Explicit supported model and effort at creation; compact context when possible; report inheritance honestly if overrides are unavailable; an unavailable specialist does not trigger a separate user-visible task |
| Concrete difficult uncertainty with independent work available | Main task may spawn one bounded Astra/high specialist without asking; compact evidence brief, supported explicit settings, evaluate findings and retain final verification |
| Routine work or a large but settled milestone | Continue with selected settings and appropriate workers; no mandatory Astra consultation |
| Worker needs stronger reasoning | Return the precise uncertainty to its parent; no nested delegation or settings change |
| Milestone-wide difficulty or specialist findings cannot be evaluated confidently | Save a checkpoint at a safe boundary and ask whether to switch the main task to Astra/high; wait before dependent work, never switch automatically |

Report outcomes and meaningful evidence in concise plain language. Use lists or tables for actual comparisons, and keep implementation details out of product-facing instructions unless they help the user make a decision.

## Delegation details

Use the ownership and two-concurrent-worker limit in `AGENTS.md`; the primary remains accountable and delegation adds no authority. Completed workers do not count against a lifetime task quota, but reuse a suitable worker before creating another. Choose bounded work at milestone start or when an independent workstream emerges. Good candidates include read-only exploration, distinct failure hypotheses, contract audits, authorized log analysis, and focused review. Keep small tasks, ordered reasoning, coupled state, and one dominant external operation with a single agent when coordination adds no benefit.

No nested delegation without an explicit user request. Do not duplicate investigations merely to gather opinions; stop or redirect converging agents. Before each spawn, select the supported model and effort from the worker's bounded role and record a one-sentence reliability/cost reason; if overrides are unavailable, record inheritance honestly. Give each worker a compact packet: IDs, question/deliverable, paths/contracts, authority, exclusions, evidence, stopping condition, and response format. Prefer a fresh context with this self-contained packet or only the relevant recent turns when supported; copy necessary decisions and safety boundaries, not the full milestone history. Avoid unrelated history or requiring every agent to reload all documentation.

Delegate a complete bounded outcome, such as one component plus its focused tests and self-review, with explicit interfaces and disjoint writable paths. Read-only remains the default unless that write ownership is assigned. Ask for a concise result containing changed paths or findings, verification evidence, unresolved assumptions, and integration needs; reference artifacts instead of pasting large logs. Reuse a worker for related follow-ups within its scope when its context remains useful. Do not fragment a small outcome across agents or have the coordinator independently redo a worker's investigation; inspect material evidence and the integrated diff, deepening review only for a concrete risk or contradiction.

Workers should return unresolved design questions, changed authority boundaries, or repeated failed attempts without new evidence to the coordinator promptly, with the precise uncertainty and checks already tried. They may continue independent authorized work while waiting, but must not guess through dependent changes. The coordinator resolves routine decisions, narrows or reroutes work when justified, and asks the user only at existing material decision or permission boundaries. This does not add a routine approval checkpoint or a fixed retry quota.

Define one combined milestone and continue useful primary work while agents run. Collect results, reconcile interfaces/conflicts/assumptions, verify material findings, and inspect the integrated diff. Reuse valid focused evidence and run only invalidated or newly warranted checks, including the end-to-end gate once. An independent reviewer needs enough risk reduction to justify its cost; agent completion adds no user-review or commit boundary.

### Coordination cadence

Keep one active milestone owner and use existing section tasks only for concrete,
independently useful contributions. Section tasks may remain convenient follow-up
locations; do not maintain a continuously chatting team, wake every section on
each change, or archive/reorganize tasks without the user's request.

- Send one complete bounded assignment with interfaces, owned paths, checks, and
  a stopping condition. Batch related corrections. Request a result or blocker,
  not repeated progress acknowledgments. Route cross-section decisions through
  the milestone owner; direct worker communication is for a real shared boundary.
- Send follow-ups only for changed requirements, actionable evidence, completion,
  blockers, or recovery/ownership handoffs. Do not send thanks, acknowledgments,
  status nudges, or repeated "continue" prompts to running or unchanged tasks.
  A pending message is not permission; material answers still gate dependent work.
- Prefer completion/event waits with the last returned cursor. For task tools,
  batch relevant targets in `wait_threads`; use a supported blocking timeout of
  up to 60 seconds when waiting, and `timeoutMs: 0` only for a needed immediate
  snapshot. For internal agents, use their completion notifications/wait API.
  An unchanged timeout alone does not justify reading full histories, messaging
  workers, checking allowance, or restarting work. Keep user updates meaningful.
- Keep the coordinator's context compact: retain decisions, interfaces, changed
  paths, failures, check results, and exact artifact/checkpoint references. Fetch
  missing evidence on demand rather than repeatedly copying logs or full history.
  Resume from the compact checkpoint and reuse still-valid reads and checks.
- Judge savings over comparable completed milestones using correctness, rework,
  elapsed time, and available usage. Do not launch a separate benchmark or poll
  usage more often to prove savings; cached tokens and raw counts are not an
  exact allocation of the account allowance.

## Verification ladder

Select coverage for the single final validation phase from the affected boundary.
This ladder specifies which checks are required, not when to repeat them. Apply
[milestone timing](#milestone-plan-execute-validate): no interim test/capture/audit
runs while implementing the frozen plan; final failures only invalidate affected
checks, not every prior result.

Before running checks, record a compact change-to-check map using the owned diff: changed paths, affected behavior and direct consumers, exact selected checks, reusable results and their inputs, and any additional named gate with its concrete trigger. Preview the existing planner and inspect its selection before execution. A coarse impact rule, unknown path, or cache miss requires bounded dependency review; it is not evidence that every application area changed. Do not bypass containment or stale-evidence guards. If the cache cannot express justified reuse, retain a separate honest evidence ledger and report that tooling limitation.

Use the same map to bound inspection and delegated work. Give workers relevant prior results and explicit check ownership; the coordinator reviews integrated changes and runs only newly warranted or invalidated checks. Unrelated dirty files, handoffs, commits, version bumps, and exports do not alone trigger a full application rerun. Fresh artifacts still require their exact runtime, inventory and extraction checks. Stop after the frozen final checks pass. A final criterion failure or its fix may invalidate affected checks; independent discoveries go to the roadmap, not a broader test campaign. Apply this automatically without a routine user approval step.

- Documentation, task administration, and non-executable metadata: targeted link/structure or deterministic validation plus `git diff --check`. Do not run application or visual suites unless executable examples, packaging inputs, or behavior contracts changed.
- Test-only or isolated mechanical code: new/directly affected tests; add neighboring-module tests when a shared interface changes. Reserve the full suite for broad shared-core, startup, dependency, cross-page, or final-release effects.
- User-visible Qt: focused behavior tests and only affected supported-1080p screens/states. Every UI change or normal inspection applies the affected goal-led `docs/UI_JOURNEYS.json` contract; compare the closest mature section for hierarchy, layout, components, action/status/recovery placement and language, and check novice clarity plus accessible, non-cluttering expert customization. Give confirmed adjacent problems an explicit disposition. A new or materially changed route also requires visible-control evidence from the real entry through visible and saved completion plus recovery; validate with `tools/ui_journey_contract.py`. Private-handler calls, injected callbacks, direct tab/index selection and fixture-only state remain component evidence. Use the seven-page smoke pass for navigation, shared shell/components, theme/layout foundations, or multi-page regression radius. Use `qt_visual_test.py --full` only for cross-application UI/lifecycle or final gates and `--extended` only for real multi-resolution risk.
- Vocabulary, reviewed defaults, semantic evidence, and relationship data: no Qt visual test unless rendering code, UI copy/layout, or fixtures changed. An app-version-only display change needs at most a targeted About/version capture.
- Data writes, migrations, concurrency/cancellation, recovery, large-library behavior, packaging, and releases: focused fault/rollback or scale checks and only the broader gate named by the affected contract.

Fresh evidence remains valid while tested code, fixtures, dependencies, and relevant environment are unchanged. Persisted visual or scale evidence must use a run-specific artifact directory and record the application version, source fingerprint, runner hash, and Git revision when available; a downstream tool must consume the exact report path and reject mismatched provenance. A failure or material change invalidates only evidence it can affect.

Use `tools/test_suites.py` to make that ladder reproducible. `list` shows the
named domain suites, `plan [paths...]` prints the conservative affected-area
pytest modules and visual scope without executing them, and `run <suite...>`
runs only explicitly chosen suites. An omitted plan path means the current
tracked diff; untracked paths are never enumerated implicitly. Unknown
executable paths must be mapped or retain a complete-suite checkpoint gate.
Use `tools/test_suites.py checkpoint --owned-only <paths...>` in a shared checkout
  to retain evidence for explicitly named task-owned paths. Preview the same paths
  with `plan`; include new files explicitly. Omitted tracked source changes are
  recorded, not certified, and relevant dependencies still invalidate evidence.
  Without `--owned-only`, checkpoint includes the complete tracked diff.
  Follow [test maintenance and knowledge review](TEST_MAINTENANCE.md) for exact
  evidence reuse, opt-in Qt lifecycles, reviewed shipped-record changes, and
  unresolved failures. The command never substitutes for release qualification.
  The planner supplements engineering judgment. Use these gate meanings consistently:

| Boundary | Required gate |
| --- | --- |
| Documentation or administration | Applicable deterministic checks below and `git diff --check` |
| Ordinary local implementation milestone or commit | Affected tests and warranted visual/contract checks; full suite only when a contract, impact rule, or regression radius requires it |
| Release or approved runnable release checkpoint | Exact artifact/runtime/package checks and the release contract's explicitly applicable gates; use the change-to-check map and valid prior evidence to avoid replaying unaffected application suites. Record any required full-suite coverage still outstanding. |
| Explicit full-suite checkpoint or applicable contract requiring complete coverage | Complete canonical test-module coverage, combining fresh and provenance-valid reused results where permitted, plus the checkpoint's named gates; use `tools/test_suites.py run full` when a fresh complete run is warranted. |

A local milestone commit alone does not create a release checkpoint. After required checks pass, stop testing unless changed inputs, a failure, or a specific unresolved concern justifies more. Do not add tests that merely mirror harmless wording or formatting changes.

Run documentation checks from the repository root with `.\.venv\Scripts\python.exe`:

- Links, headings, and archive integrity: `tools/documentation_audit.py --file <changed-document>` (repeat `--file` for owned documents). A pass is structural evidence, not proof that prose agrees with code.
- Roadmap changes: `tools/roadmap_slice.py <ID> --no-preface`; retrieve `--full` if the bounded output omits needed current criteria, and `--full-history` only for archived evidence.
- Bug status/section changes: `tools/bug_backlog_status.py`; do not run it for unrelated document edits.
- Agent rules or task template: the existing focused instruction-budget/routing test in `tests/test_roadmap_slice.py`, plus a review against the synthetic scenarios above.
- Executable examples or release inputs: their owning contract's checks as well as structural validation. Preserve existing public-source boundaries.

## Review milestones and manual feedback

User manual testing is optional and never blocks feature implementation or
advancing the roadmap. Prioritize feature completeness and verify workflows
with available automated and agent-run checks. Treat reports from normal use as
follow-up evidence. Record any unexercised human or hardware criteria as such.
Apply the manual review procedures below when the user chooses a review.
Technical qualification, signing, rollback, privacy, and release gates still apply.

Continue related implementation slices until the declared coherent milestone is complete. Do not ask the user to repeatedly review a path known to be incomplete. An early checkpoint is justified only for a real product/architecture decision, privacy/data-loss/recovery/migration/packaging authority boundary, recoverable checkpoint in a long batch, a usage pause under [usage-aware continuity](#usage-aware-continuity), or an independently useful automated-only outcome; state the reason. Routine recovery-log updates do not create a user-review boundary.

Define the requested workflow's entry point, connected steps, saved/output result,
and relevant cancellation, failure and recovery behavior before implementation.
For new or substantially changed UI, record those decisions as a goal-led journey
contract before application-code work. Use the closest mature workflow and justify
every new top-level action, dialog or local interaction that does not reuse it.
Exercise a first-time route and an advanced customization route over the same
saved state. Advanced options must be discoverable without occupying or
overwhelming the default surface, and apply/restore/cancel must preserve context.
Complete those in-scope steps and exercise the integrated journey yourself using
available tests, synthetic fixtures and applicable UI tools before a manual
handoff. Fix failures of frozen acceptance criteria and rerun only invalidated checks; register independent discoveries in the roadmap. A finished
component, worker response or local commit does not end a larger requested flow.
Do not expand into unrelated roadmap parents just to claim an entire product
workflow is complete. If an essential step needs a material decision, unavailable
hardware or separately authorized action, state the precise blocked boundary and
finish independent work; do not ask the user to debug a known incomplete path.

Once the requested workflow is ready, if acceptance requires the user or meaningful unautomated risk remains, present one short prioritized testing list with essential versus optional checks, expected results, and regressions to watch for. Do not request manual testing for documentation, tests, internal refactors, or behavior adequately covered by automated evidence. During a manual pass, triage each report through roadmap/backlog rules and state whether it belongs to the active task, an existing item, or a proposed item. Preserve reports, but normally wait for the user to finish the pass before implementing its in-scope findings as one batch. Record but do not silently implement out-of-scope findings; safety-critical findings may require containment and roadmap alignment.

After the complete in-scope feedback batch, rerun only invalidated or newly warranted checks and commit eligible fixes under standing authority. Request a renewed manual check only for behavior materially affected by those changes, and batch the remaining checks into one pass. Silence is not acceptance when manual review is an explicit criterion or meaningful unautomated risk remains. Keep that acceptance pending independently of a safe local source commit. Changed behavior or a verification failure invalidates affected evidence; changed scope requires rechecking authority. Neither requires a routine second commit question.

## Commit and release wrap-up

Apply the [navigation maintenance rule](../AGENTS.md#review-and-handoff) before
handoff and staging: keep affected references in
[collectigen-navigate](../.agents/skills/collectigen-navigate/SKILL.md) with their
code changes in the same authorized commit. Run `tools/codebase_map.py` when
navigation changes and check the affected ownership descriptions. Ordinary
implementation edits do not require a map rewrite or an extra validation gate.

The user grants standing authority for the coordinator to automatically commit
task-owned, easily reversible local source, test and documentation changes after
required automated checks, self-review and documentation reconciliation. Prefer
one narrow commit for the completed, finally validated connected result. Keep
unfinished recovery checkpoints when needed; do not turn internal slices into
recurring test, commit or milestone-handoff cycles. Do not ask the user to run
routine checks or issue a separate commit command. Workers retain their existing
no-stage/no-commit boundary so the shared index has one owner.

### Standing completed-source push approval - November 3, 2026

**Standing package and publication approval — November 20, 2026.** For a
completed CollectiGen milestone or bug fix, prepare the next appropriate
versioned update and publish it to the intended CollectiGen GitHub repository
after the applicable release checks pass. Reuse the owning stock package builder,
the approved signing route and the existing update channel. Treat source push,
release assets and public updater readback as one delivery workflow. Routine
builds, signing through the existing approved route, tagging and publication of
the qualified update do not need separate confirmation. Keep release gates and
item-specific limits in effect. A prerelease published specifically for user
testing must state the outstanding verification in its release notes.

The user directs completed bug fixes and new features to GitHub. This explicitly
extends the local-commit default below: after the applicable allowlisted public
export/privacy, affected verification and self-review gates, push the qualified
source patch from the clean public export to the verified intended repository
and branch, read back the public commit, and check applicable CI without another
generic push approval. Never push the private/shared dirty checkout or history.
Retain item-specific source/actual acceptance limits in the public description.
This approves source pushes, not tags, releases, binary publication, private-data
access, unrelated changes, force-pushes or history rewriting. An actual unmet
export/ownership/privacy gate is a concrete blocker to record, not automatic
success or a reason to silently exclude publication from every new task.

### Packaged update delivery - November 3, 2026

The user's later clarification makes versioned downloadable packages consumable
by Suite Manager/modules the delivery target. A source push alone is not a
delivered application update. Reuse owning component exporters/builders,exact
versions/notes/inventories,approved signing and existing feed/admission/update
transactions. Publish qualified matching source/runtime/checksum/signed-metadata
assets under this delivery direction,then verify anonymous downloads,signature,
hash,feed selection and applicable CI without another generic publication ask.
The earlier code-only-lane proposal is superseded,not approved or implemented.
Component-only exports use their existing scoped contract;no private Knowledge
audit or monolithic export is implied merely to ship module code. Full-app/data
distribution gates remain. Never create keys/enroll signers,expose secrets,enable
unattended install/restart,overwrite immutable assets,or waive original native/
rollback/privacy/ownership/C3A holds. A real missing gate stays explicit;local
commits,source-only proofs and unsigned ZIPs do not count as packaged delivery.
See docs/PACKAGED_UPDATE_DELIVERY.md for the verified feed and remaining gates.

For each published suite/module version, update the main GitHub README and
affected module release/download/checksum links to the actual qualified assets.
Verify those public links and anonymously read back the default-branch README
before declaring delivery complete. Keep startup instructions, component roles,
current versions and qualification limits aligned with the shipped package;
retain historical immutable releases. A source push, stale landing-page pointer
or unavailable build link is not completed release documentation.

### Delivery coverage for every pending item

The packaged-delivery requirement applies across the pending CollectiGen suite,
not just the latest patch. Use docs/SUITE_PENDING_DELIVERY.json as the audited
coverage snapshot over canonical roadmap IDs, BUG statuses and existing harness
areas. Before an owning milestone exits, refresh its affected row, actual shipped
host/component, delivery profile and release evidence; new pending IDs need an
explicit route. Do not silently drop packaging/publication or invent component
IDs/versions when the host is not bound. A bounded source/planning/evidence child
can close its frozen boundary while product delivery stays open; research and
private maintainer-only outcomes do not require fabricated public binaries.
Preserve original criteria, priority/technical dependencies, source ownership and
item-specific holds. Maintain qualified source-to-package-to-public-feed/update/
rollback/CI identity without rerunning unchanged passing campaigns. See
docs/SUITE_PENDING_DELIVERY.md; this coverage does not authorize protected execution.

Easily reversible means the owned change can be undone with an ordinary scoped
Git revert without restoring user data, undoing external effects or rewriting
shared history. This authority covers only local commits, not execution of
destructive/data-migration actions, private-data access, pushes, tags, publication
or releases. Preserve unrelated work and never commit secrets or Local Only
content. An explicit user instruction to wait or require review before commit
takes precedence; generic older requests for explicit commit approval are
satisfied by this standing authorization.

A safe source checkpoint may be committed while subjective, hardware or other
required user acceptance remains pending. Clearly record that limit and keep
the roadmap's acceptance criteria open; a commit is not user acceptance or
release qualification. Do not use reversibility to skip required automated checks
or commit known unsafe changes. A completed logged bug may join the commit only
when it shares the roadmap, files, ownership and verification boundary; keep
unrelated work separate. Continue to the full requested workflow after committing.

Before handoff, reconcile the roadmap, linked contracts, changelog, tests, applicable bug entries, and task scope. Report completed behavior, owned versus unrelated files, exact fresh evidence, review state, remaining acceptance criteria, and risks/assumptions. After an authorized commit, do not rename, archive, close, push, tag, or publish unless the user separately requests that exact action.

For local release candidates, follow `docs/PUBLIC_RELEASE_PROCESS.md`: exact exports, runtime staging, and extracted verification stay under `.tmp/release-work/`; retained handoff artifacts belong under `dist/candidates/`. Never hand off a `.tmp` candidate path. Follow `docs/VERSIONING.md`; app versions do not imply schema or knowledge version changes.

Managed sandbox Git index writes can fail with `Unable to create '.git/index.lock': Permission denied`. Once milestone commit authority exists, use required sandbox escalation for the first narrowly scoped index-writing command when supported; do not provoke the known failure first. Stage only owned paths/hunks, then immediately inspect staged paths and the cached diff. If denied or unavailable, report once instead of retrying equivalents. This procedure adds no commit or publication authority.
