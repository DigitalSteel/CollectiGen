# Training experiments and evaluation

Status: implementation, native qualification and integrated review complete;
consolidated user acceptance remains open.
Scope: user-authorized TRN-08, TRN-09 and TRN-10 continuation, 2026-09-17.
The canonical [roadmap](ROADMAP.md) retains the acceptance criteria.

## Product fit and consistency

Dataset owns collections and image facts. Primary Training owns frozen plans,
experiments, measured runs and evaluation decisions. Shared Models owns exact
resources; Generate owns sample jobs, verified outputs and the unreviewed Ingest
handoff. Existing process, recovery, content-safety and privacy services remain
authoritative. A chart, note or favorite grants no execution or image-fact authority.

Closest mature workflows: Training History for bounded retained-run browsing,
candidate review for drafts and stale checks, and Generate for exact resources,
prompts, seeds and protected previews. New dialogs reuse cancellable background
jobs, explicit preparation/launch and locally scoped recovery. Anima has a
separate adapter because its model roles and executable recipe differ from SDXL;
it reuses package, Models and process authorities rather than a second catalog.

## Change-to-check map

| Owned boundary | Checks and direct consumers |
| --- | --- |
| Experiment core/dialog, run index and draft store | Exact two-run configuration/outcome comparison, CAS notes/favorites, frozen clone, immutable source, fresh destination, save/reopen; Training controller/page |
| Evaluation core/dialog | Bounded prompt/seed/base/LoRA-strength matrix; canonical GenerationPlan, scoped saved reviews, verified outputs, protected previews, CAS persistence, interrupted jobs, explicit cancellation and Ingest handoff |
| Checkpoint export core/dialog | Stopped exact anchored checkpoint, continuation prerequisite, finite FP32 LoRA layout, unchanged tensor payload, model-sized readback, receipt-first recovery, registry lineage |
| Metrics/trial core, execution and run dialog | Bounded exact-run observations, downsample extrema, missing history, warmup exclusion, step/time limits, stopped-tree receipts; no full-result registration from trial |
| Anima adapter/worker/dialog | Exact resource/runtime/code pins, frozen package translation, finite changed DiT-only output, process/input evidence, stopped tree, result registration/reopen and ordinary admission |
| Held-out evaluator/worker/dialog | Frozen Validation role, exact final/checkpoint LoRA, deterministic timesteps, finite per-image/aggregate MSE, report tampering, resource changes, cancellation/reopen and qualification hold |

The planner's broad training rule overselects unrelated modules. Retain exact
focused commands/results rather than claiming a full suite. Additional gates
require changed inputs, a concrete failure, shared-shell behavior or a named
contract; unrelated dirty paths do not expand coverage.

## Coordination and authority

Generation audit released main at `43d1b5bb`, after `9f7234e0` completed the
connected Training, Generation and video workflow. Its unaffected 1,151 focused
checks, 30 tooling checks, 194 full-app and 23 Generate/Setup captures remain
prior evidence. BUG-282 (long same-process Qt test abort) remains separate.

Feature checkout: `.tmp/training-experiments-worktree`, branch
`codex/training-experiments`, originally based on `43d1b5bb`, now integrated with
Generation commits `092e3bda` and `c8b58d75`. The coordinator integrates and
commits; workers neither launch GPUs nor stage/commit. Preserve the initial
task-owned main-checkout copy of this ledger before integration.

Final integration adds Generation's `dea459b0` first-run usability follow-up to
Training commit `bda1da02`. It protects saved drafts and app exit, restores exact
Remix sources, clarifies readiness and model discovery, and improves saved-work,
finishing and video setup. Native training source/qualification bytes are unchanged.

Approved resources: D:\Models, D:\kohya_ss, D:\OneTrainer, and the three named
model-only D:\Forge\webui\models folders. No private datasets or installed-runtime
changes. The exact official Anima Base v1.0 download was separately approved:
4,182,218,328 bytes, SHA-256
`bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e`.
The installed Qwen encoder and QwenImage VAE match the approved official hashes.

The original four synthetic native jobs have a 1,200-second limit each. The user
subsequently approved a fifth two-step Anima check, then explicitly authorized
using it to requalify the discovered epoch-rounding fix plus a sixth two-step
ordinary Anima check, each at most 1,200 seconds. Native GPU jobs run serially.

BUG-284: automatic review rejected premature persistent SDXL repinning. The user
approved the marked `.tmp/training-qualification-candidate`; its fresh baseline
and trial passed before product promotion. Historical contracts were not resealed.
The candidate retains original pins so retained native contracts remain verifiable.
Product profile promotion changes no numerical training code.

## Native evidence ledger

1. **SDXL baseline passed.** Four optimizer steps, finite losses, three recovery
   choices, verified output and isolated Models registration, stopped tree.
   Candidate `.tmp/sdxl-baseline-01/report.json`. Final loss
   `0.008465949445962906`; all nine final model/optimizer/scheduler/RNG state
   hashes exactly match both retained prior baselines. Comparison SHA-256
   `b6910d0d42087b661ec9e1ac5bb522436728ab25af9cde63c1be7e2733121bc6`.
2. **SDXL measured trial passed.** Four synthetic Training and two Validation
   images; stopped at step two with `step_limit`, no full-result registration.
   Candidate `.tmp/sdxl-trial-01/report.json`; receipt SHA-256
   `ffc886816664f237fdad2fe4d2a727e3eeb43ab5c2064bcb1802d05138a1d922`.
   One post-warmup interval measured 2.5834582 seconds/step. This is exact-run
   evidence, not general speed or training-memory qualification.
3. **Initial Anima trial passed.** Two synthetic 256px images, two optimizer
   steps, rank four, BF16, seed 42, accumulation four; finite changed DiT-only
   weights, exact readback and stopped/input proof. Retained under feature
   `.tmp/anima-qualification-01`; output SHA-256
   `5f49dfbb696a8395618296f79a654a80c0b17c4f94ef027690e34b5f30bb0fb5`.
   Ordinary-path review subsequently found aggregate epoch rounding; corrected
   adapter was freshly qualified in job five before ordinary admission.
4. **Held-out SDXL validation passed.** Candidate `.tmp/validation-native-03`,
   two exact Validation images at timesteps 250 and 750 against the exported
   step-one LoRA. Mean denoising MSE `0.005743612535297871`, elapsed 54.328
   seconds, peak CUDA allocation 8,091,812,352 bytes; no visual-quality claim.
   Report SHA-256 `587ce8b8b9ea58600bf43087e24cdd82544e0a65ee2c4515c3da0a010a080a2f`.
   Attempts 01 and 02 stopped during initialization: first the isolated Python
   dependency bootstrap, then third-party CUDA initialization before numerical
   policy. CPU-only diagnostics reproduced both; exact-environment bootstrap
   and earlier numerical-policy setup fixed them. Failed receipts and worker
   bytes remain retained. No failed attempt is counted as native measurement.
   Published profile SHA-256
   `926522886f121e93de36543be945503de21017cd623b8987e66226e593e96f9b`;
   native evidence SHA-256
   `8039b3df0fff263a9e6e9fef2d8628577648af1e1bfab54ef1ed0c53ba1757de`.
5. **Corrected Anima requalification passed.** Two-step synthetic trial;
   corrected adapter SHA-256
   `84fd159cbc1e9422990c5b5c98582cd0bfd17a8e015a36023ae509159a701d12`.
   All 840 output tensors passed finite changed DiT-only checks; output SHA-256
   `24224c7e4a364cb934f170d4e7b540157392577efba1c3e9eb8c86f5db4d74fc`.
   New portable qualification profile SHA-256
   `3d179e00268f066f9923841f7f5eeab9f8c8762cd0857567c448566d770ea158`;
   aggregate native evidence SHA-256
   `e3e3d0f6e873ef9df047fc56c04c649f93908ec2ef1a6aed053d0b2deeac2a75`.
   Prior proof and adapter bytes are preserved in the synthetic fixture.
6. **Ordinary Anima workflow passed.** New immutable two-step package completed,
   all 840 tensors verified, exact Models lineage registered and retained review
   reopened and reverified. Feature `.tmp/anima-ordinary-01/workflow-proof.json`;
   resource SHA-256
   `ecaedfccc68a60bb6dd9770fc1295bcf0cf27d0bfe5190e6144cb963c2268299`.

CPU-only checkpoint export also passed: stopped trial step one exported a
340,770,312-byte FP32 evaluation LoRA and registered exact package/base/step
lineage in the isolated registry. SHA-256
`259d989c35dcf6d1ce68604e9471a9468a8960665989a3f13c877a61ccbdb492`.
This exposed and fixed an incorrect continuation-prerequisite argument and a
receipt-sized readback limit applied to model bytes. Recovery reused the exact
receipt/model without overwriting or another GPU run; proof is candidate
`.tmp/sdxl-trial-01/export-proof.json`.

## Automated and visual evidence

Focused passing groups overlap; do not add these as unique test totals:

- 134 current SDXL profile, continuation, execution, trial and distribution checks.
- 70 evaluation/export/controller/family-routing/Training-page checks; subsequent
  export fixes passed 13 direct core/UI checks, controller reentry passed 26.
- 48 Anima core/UI, family routing and held-out core/UI checks before the later
  epoch correction; that change requires fresh regression checks.
- 63 planner, Training-page, package-reopen and generation-handoff checks.
- 19 Anima core/UI checks after per-epoch rounding, and 28 held-out core/UI
  checks including isolated-interpreter bootstrap and CUDA initialization order.
- 17 experiment/evaluation tests after final review found and fixed saved-plan
  scope leakage and missing outcome status in comparison. Generic recovery can
  inspect any supported saved evaluation; a scoped run refuses foreign plans.
- Earlier still-valid experiment/direct consumers 66, metrics/progress 23,
  trial/execution/UI 78 and connected experiment/evaluation/checkpoint UI 27.
- After Generation integration: 51 Training/controller/evaluation/family checks;
  two source-allowlist/import-closure checks after adding the new Generation
  modules. The planner selected 304 modules through broad shared-core/tooling
  mappings; direct consumers determined the focused scope, not unrelated paths.
- Final qualification and portable-asset group: 35 passing checks, retained in
  `.tmp/final-qualification-assets.xml`. The fresh 28-case guard report is
  `.tmp/validation-native-qualification-guards.xml`.
- Final trial checkpoint action correction: 28 RunDialog checks pass. Export is
  independently available for stopped verified trial checkpoints while Resume
  and full-result registration stay disabled. Two inspected light/dark states
  have zero findings at `.tmp/trial-checkpoint-export-ui-final-02/report.json`.
- Generation's latest task-owned evidence: 221 distinct affected tests and 45
  reviewed states. These supplement, rather than add unique counts to, prior
  audit evidence. Final shared-shell smoke passes nine pages, zero findings,
  at `.tmp/training-generation-final-smoke-01/report.json`.
- Final integration checks: 500 canonical test modules mapped across 18 suites;
  413 navigation targets with zero errors; three-document audit with no broken
  links or duplicate paragraphs; bug ledger has 267 resolved and 15 open entries,
  with BUG-284 resolved and the unrelated BUG-282 still open. Diff checks pass.

Affected synthetic light/dark 1080p reports: Training section 23 captures at
`.tmp/training-section-integrated-02/report.json`; evaluation/export/trial ten at
`.tmp/training-evaluation-visual-scope-a1/report.json`; Anima four at
`.tmp/anima-ui-visual-a5/report.json`; held-out four at
`.tmp/training-validation-visual-a2/report.json`. No geometry findings; reviewed
images are legible. Recheck captures invalidated by subsequent UI changes.
Fresh outcome comparison evidence is two light/dark views at
`.tmp/training-experiments-outcomes-final-01/report.json`. The earlier `a2`
report was inadvertently overwritten by a two-state worker capture; its former
six-state claim is superseded and is not used as retained evidence.

Held-out negative evidence is structural: actual synthetic model/tokenizer and
canonical-package tampering, empty split, nonfinite/corrupt report rejection,
and owned synthetic Windows CPU parent/child cancellation. It does not establish
native Torch interruption behavior. Native output quality remains unmeasured.
The first attempt to publish these structural flags was rejected by automatic
review. Publication succeeded only after retaining fresh named passing tests,
reviewing their assertions and requiring every exact outcome in the publisher.
Independent closure review found and fixed the trial checkpoint export action
above; no other material TRN-08/09/10 route gap remained in its bounded audit.

## Portable assets

The builder now copies the reviewed training inventory and checks public-source
membership, safe paths, exact bytes and readback. Package verification checks
every inventory row. The final inventory includes 143 reviewed assets: 13
previously omitted runtime helpers and four new Anima/validation proof files
were added; no weights are included. Synthetic valid/tampered/traversal package
checks and PowerShell parsing pass. No new portable build or release was made.
Application version remains `0.99.0-alpha.1`; these changes are Unreleased source
work, not a new versioned distributable or a claim that the old alpha includes them.

## Final combined integration

After `dea459b0`, 65 affected Training/controller/evaluation/family/handoff/page
checks passed. An additional source import-closure check found the new video
preferences module missing from the source-file list; the first insertion went
into the provenance list and was corrected. Both source allowlist/closure checks
then passed. Retain `.tmp/training-generation-final-integration.xml` (66 passes,
one source-closure failure) and `.tmp/training-generation-final-source.xml`
(two passes); no failed record was overwritten.

The final nine-page synthetic smoke passes with zero layout issues at
`.tmp/training-generation-final-smoke-02/report.json`; Training and Generate
captures were inspected. Generation's own final evidence is 247 affected tests
in 21 modules, overlapping 77/25-test follow-ups, and 54 reviewed synthetic
states, recorded in its implementation ledger. Native proof and unrelated
earlier checks remain valid only for unchanged inputs. This is focused evidence,
not a full-suite or release qualification claim.
Final merged tooling passes: 420 navigation targets, 502 test modules across
18 suites, and the two updated handoff documents have no broken links or
duplicate paragraphs. All three Training qualifications and 143 assets retain
their exact reviewed bytes after the merge.
Main-checkout verification caught a delivery-only Anima mismatch: the qualified
package source had CRLF bytes while the pre-existing Git blob remained LF.
The new `-text` attribute alone had not refreshed that existing index entry.
The exact already-qualified CRLF bytes are now committed; comparison ignoring
line endings shows no code change. Extending the regression to every qualified
source and all 143 assets found seven more unchanged CRLF source/helper files
whose old index entries needed the same refresh. The complete five-test delivery
and asset module now passes, retained in `.tmp/native-source-delivery-final-02.xml`.
The earlier one-failure/four-pass report remains retained. This checks future
checkout/export bytes, not only the current worktree. No profile was repinned
and no additional native execution was needed.

## Handoff boundary

Use the single updated [Best steps for testing](TRAINING_GENERATION_COMPLETION.md#best-steps-for-testing)
for both milestones and these extensions. User acceptance and subjective output
quality remain open. No push, release, private-data inspection or additional GPU
job is implied; a source commit does not qualify a newly built distributable.

## Approved Training usability follow-up — 2026-09-17

Status: implementation and combined Generation integration verified. Training
commit `023f9f1d` joins Generation guardrails `7fd33567`. The user approved the six
review findings: edit protection, Anima failure recovery, unified retained
history, readable/filterable experiment comparisons, reviewed missing-sample
queues and a Prepare → Run → Evaluate home. Dataset, Models, the canonical run
index and Generation's existing sequential queue remain the workflow owners.
Qualified native source and proof files are unchanged. No additional GPU job,
resource inspection or download is part of this pass. Generation's separate
guardrails task owns its active main-checkout changes; this work stays isolated.

Change-to-check map: experiment core/dialog → annotation save/discard/cancel,
filter paging and readable comparison tests; Anima dialog → exception/unknown
launch/recovery guards; run index, typed history and controller → exact saved
review registration, stale pointers, restart and family routing; evaluation
core/dialog → edit protection and exact missing-cell group handoff to existing
Generation review/queue; Training page → primary navigation and command homes.
Use focused synthetic tests and affected light/dark 1080p states, then one
combined shell smoke after integration. A native gate is triggered only by a
hash-bound runtime change, which is not planned. Existing native evidence is
retained; previously captured changed UI states will be refreshed.

Closest mature patterns: Generation draft save protection and saved-work
browsing, Dataset selection-scoped actions, and Training's existing retained
review/process owner. History remains navigation only; reopening rechecks exact
saved bytes and execution authority. Optional details retain technical evidence
while ordinary comparisons lead with differences and plain-language outcomes.

All six improvements are implemented. Names/notes/favorites and visual
observations use Save/Discard/Cancel guards, preserve failed saves and protect
application Exit as well as dialog close. A successful save requested by Exit
continues only that close intention. Anima failed-start recovery distinguishes
proven no-launch from uncertain ownership; no second Start bypass is available.
Anima and held-out reviews register exact typed pointers in the existing index;
stale bytes/plan identities fail closed, and an index error leaves the native
review intact with a visible retry. Older review files can be imported once.
Experiments use normal extended selection, bounded full-index metadata filters
and labeled comparison rows, with exact JSON retained under Advanced.
Evaluation explicitly freezes reviewed Generate settings, preserves cell
identity in deterministic batches of at most 32, and opens the canonical queue
for a separate readiness/safety review and Start. Reopening never recreates
pending/uncertain candidates. Training's Prepare/Run/Evaluate stages preserve
the selected collection and embedded review. Native qualification is unchanged.

The original planner preview selected 294 modules and `full_at_checkpoint`
through coarse Training/shell rules. The accepted boundary is these exact
changed workflows and direct consumers, not a release or full-suite gate.
Retained focused evidence (counts overlap): 65 parent evaluation/navigation/
shutdown checks in `.tmp/training-usability-parent-03.xml`; 91 typed history,
controller, validation and Generation queue checks in
`.tmp/training-retained-history-tests-final-01.xml`; 16 experiment core/UI
checks; 12 Anima recovery checks. Source import/allowlist checks pass (2) in
`.tmp/training-usability-source-01.xml`, and planner checks pass (30) in
`.tmp/training-usability-mapping-01.xml`. Navigation validates 430 targets;
503 test modules are mapped. Both handoff documents pass link/structure audit.

Inspected synthetic evidence: 16 evaluation views in
`.tmp/training-usability-evaluation-03/report.json`; 27 Training section and
retained-review views in `.tmp/training-usability-section-01/report.json`;
six Anima recovery views in `.tmp/training-anima-recovery-ui-final-04/report.json`;
six history/validation views in
`.tmp/training-retained-history-visual-final-01/report.json`; and two readable
experiment comparisons in `.tmp/training-experiments-visual-c5a773ec/report.json`.
Reports have zero geometry findings, and representative light/dark images were
inspected. The evaluation batch selector clipping and unavailable favorite glyph
found during review were corrected. Later close-guard changes do not alter these
layouts and have fresh behavior coverage. Qualified SDXL, Anima and held-out
profiles and all 143 reviewed assets retain their exact bytes. No new native job,
model access, download, package, release or output-quality claim accompanies this pass.

Final integration: only adjacent changelog and public-source list insertions
conflicted; both owners' entries were retained. All 105 affected combined
controller/evaluation/experiment/navigation/queue/shutdown checks pass in
`.tmp/training-generation-usability-integrated-01.xml`. The merged import and
allowlist checks pass in `.tmp/training-generation-usability-source-02.xml`.
The nine-page application smoke passes with zero issues in
`.tmp/training-generation-usability-smoke-01/report.json`; Training and Generate
captures were inspected. The five qualified-source/delivery checks pass in
`.tmp/training-usability-qualified-delivery-01.xml`. The merged navigation map
validates 435 targets and all 504 canonical test modules remain mapped across
18 suites. These are affected-workflow checks, not a full-suite or release claim.
Generation's separate resource-guardrail evidence remains in its implementation
ledger. The consolidated user acceptance walkthrough is the only remaining
handoff boundary for this source pass.

## Training preset and resource guardrails — 2026-09-17

Approved follow-up under MOD-02/TRN-04: make beginner presets agree with the
selected local adapter, preview lower-memory changes, explain actual workload,
and distinguish trial timing, observed memory and unproven fit. Product fit:
guide collection-to-training decisions through the existing configuration,
package, job and recovery authorities; never silently rewrite frozen packages
or infer output quality from hardware capacity.

Change-to-check map: a core worker owns training preset/configuration and shared
model-guidance helpers plus their focused tests; a separate worker owns bounded
trial resource observations, run/Anima presentation and direct tests. The
coordinator owns Training configuration preview/apply UI, shared guidance labels,
integration, documentation and final checks. Generation milestone owns its
generation source/UI/experiments and shared roadmap/changelog reconciliation
until its narrow commit. No native adapter/worker qualification bytes, installed
runtimes, model resources or user media are part of this pass.

Consistency review uses the existing saved-recommendation comparison and
Generation's explicit preview/apply pattern. Current settings and saved evidence
survive Cancel; changed inputs invalidate a displayed preview. The focused gate
is preset-to-package compatibility, exact workload accounting and unknown/stale
resource behavior, followed by affected synthetic 1080p states. Broader checks
are triggered only by a direct consumer failure or changed native/delivery
boundary. No live GPU qualification or output-quality claim follows from these
synthetic checks.

Implemented: the existing configuration editor previews a complete local
starting-point or lower-memory diff, applies only after explicit confirmation
and rejects stale previews. Cancel preserves the draft and outer Cancel leaves
the plan unchanged. External settings stay available under an explicit label.
Anima recommendation resolution/batch and catalog version spelling now agree
with the admitted route, and the UI preserves the native full uint32 seed range.
SDXL lower-memory review reduces batch only because its qualified preparation
requires the 1024px target. A no-change preview says so explicitly.

Workload excludes held-out roles and explains exposures, batch, accumulation and
epochs. Exact Anima step counts flush accumulation each epoch; SDXL step counts
remain unknown until verified bucket batching. The Anima starting-point preview
bounds epochs to its existing step ceiling. Broad family time, memory and output
storage guesses have been removed; known package-byte bounds remain.

SDXL short trials retain optional process-bound memory samples in a separate
bounded sidecar. The sampler stops with the controller, has per-query deadlines,
rechecks process ownership after sampling, and never changes process control.
Changed or missing telemetry degrades to Unknown while valid native receipts
remain usable. Sampled high-water can miss peaks or shared/offloaded memory;
Anima lacks this observation hook and remains Unknown. No native qualification
bytes or resource authority were changed.

Final evidence: **241 passed** across the twelve directly affected configuration,
guidance, package/routing/handoff, trial and Anima UI modules in
`.tmp/training-guardrails-final-01.xml`. The coarse UI planner selected 278 modules
through shared page/tool rules; direct-consumer coverage was selected instead.
Source-import/public-boundary/suite checks pass (**3**) in
`.tmp/training-presets-source-02.xml`; the initial check caught only the concurrent
Generation region imports, resolved by that owner. Navigation validates 443
targets with no errors. Qualified SDXL, Anima and held-out profiles and all 143
reviewed asset hashes remain valid.
The staged Git delivery check also passes in
`.tmp/training-guardrails-delivery-01.xml` (**1 passed**).

Final preset/workload visuals pass **18 views** in
`.tmp/training-presets-visual-03/report.json`. The memory worker retained 16
baseline trial views plus four memory/Anima guidance and two maximum-seed views
under `.tmp/training-experiments-worktree/.tmp/training-trial-memory-visual-a1`,
`training-memory-ui-a2` and `training-memory-ui-a3`; light/dark affected captures
were inspected. No new live GPU jobs, user data, full suite or release build were
used. Generation's resource work and its broader concurrent follow-ups retain
their own ledger and commit boundary. Other active UI tasks' work is preserved.

First-run count correction: initial Anima recommendations now use planned images
across all roles as a conservative upper bound. For example, 201 images request
nine epochs; 2,001 request one epoch with accumulation two. Up to 16,000 can fit
the existing step contract at accumulation eight, while larger known scopes stay
explicitly incompatible. This is a workload bound, not a convergence or memory
claim; exact training roles and native preflight still govern execution. Unknown
counts remain unknown, and saved expert configurations are not rewritten.
The explicit local preset uses the selected training-role count consistently.
Focused core checks pass (**84**, plus a **23-test** wording follow-up); updated
configuration/model-guidance UI checks pass (**55**) in
`.tmp/training-guardrails-count-ui-01.xml`. Earlier unchanged memory, package and
visual evidence remains applicable; the new guidance-label boundary is covered
by a synthetic 16,001-image case.

## Fixed-comparison Generate return — 2026-09-26

Training Evaluate now leads to the canonical editable Generate workspace with
one contextual Return to Training Comparison action. Evaluation steps aside
while Generate is active, and returning does not select settings, save a
comparison or start a job. The user explicitly adopts a validated exact
registered model request; the adopted plan is forked, so subsequent Generate
edits cannot silently change it. Ordinary Generate close leaves Evaluation
and its authored fields available with a reopen explanation. Before a saved
comparison is loaded, unavailable result previews and observation actions are
hidden. The synthetic real-shell Training entry-to-saved/reopened route and
74 focused Training/Generate checks passed; nine dark 1080p captures at
`.tmp/ui-review/20260926-training-template-return-04/` report no geometry
issues. Real generator execution, human novice/expert comprehension and
consolidated TRN-08 acceptance remain open.
