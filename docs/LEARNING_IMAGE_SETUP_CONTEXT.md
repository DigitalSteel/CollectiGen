# LRN-01G23B — image-derived setup reading and callback boundary

Plan-only review at `78d25d26`, 2026-10-29. The
[static record](LEARNING_IMAGE_SETUP_BOUNDARY_REVIEW.json) pins inspected source.
No application import, constructor, image, model, resource inventory, profile,
Image Knowledge, user store or native Root/Reader ran. Existing tests below are
source references, not new passing evidence. C3A and retained fixtures stay held.

Product fit: reuse chosen evidence without confusing an image fact, an uncertain
suggestion, an authored future prompt, a published setup or an applied request.
Reuse canonical source checks, recipe writer, jobs and reading controls; preserve
raw evidence, user corrections, explicit review and scoped recovery.

## Reuse and the remaining instructional gap

The creation map routes selected-image entry to `GenerationDialog` and
`ImageGenerationSetupDialog`. The latter already has Saved Text, Image Suggestions
and recorded-setting/model tasks, explicit inclusion, saved-text copy editing,
uncertain candidate Use/Discard, manual parts, review invalidation and exact
omissions. Do not redesign these task homes or add a second setup editor.

The parent Generate guide explains manual/Character/Outfit setups and later
application, with extensive Swarm import instructions. The G23A manual guide
explains source-free authoring and its direct writer. Neither teaches the image
route's three evidence authorities or its parent-owned callback. Reusing the
manual article as this dialog's primary context would be misleading. Freeze one
image-specific `generation-setup-from-image` section/context and corresponding
`learning:generation-setup-from-image` article under G23B1. Reuse related existing
generation, prompt-versus-caption, model-compatibility and recovery topics.
No content or cohort is changed by this plan: 35 articles/revision14/28 contexts.

Freeze the article body before application edits. It must explain:

1. Only supplied reviewed nonempty saved fragments are offered. Checking text or
   editing a copy into a named prompt purpose does not edit the original Tag or
   Description; replacing authored text needs the existing explicit choice.
2. Optional image suggestions are uncertain proposals. Their source/model label
   is attribution, not confirmed Image Knowledge or generating-model identity.
   Edit, deliberately Use or Discard each candidate. Reading never requests AI.
3. Recorded generator settings/resources remain recorded evidence. Multiple
   records require deliberate choice; omitted/unknown evidence stays visible in
   Exact Proposed Settings. Exact registered choices and separate LoRA strengths
   are authored selections, not installed compatibility or output-quality proof.
4. Review the current included text/parts/settings and omissions. An edit
   invalidates review. Saving excludes pixels, raw metadata and masks, does not
   write image facts, and does not apply or launch a generation request.
5. Only the owning Generate callback publishes. Component acceptance without a
   callback is a reviewed proposal, not proof of a saved file. On the normal
   route, Use Saved Setup and later request Apply/readiness retain separate acts.
6. Resolve notes/search and deliberately retry refused actions. Busy local-save
   activity is not AI progress. An uncertain acknowledgement may follow actual
   publication; retain operation identity and deliberately retry only after the
   cause is understood. A known saved outcome must remain distinguishable from
   finishing its dialog; closing cannot undo its saved artifact.

## Source authority and lifecycle findings

`ImageGenerationSetupDialog._save_reviewed` currently disables Save before
`save_requested`. `GenerationDialog.start_setup_from_image` installs the callback,
retains a stable operation ID for an unchanged recipe, checks selected source
identity before dispatch and inside the IO save, and uses `save_named_recipe`.
Absent a callback, `save_requested` simply accepts a proposal. Do not move the
writer into the child or treat proposal acceptance as persistence evidence.

The callback's success currently drops its returned path, enables the child and
calls `accept`. New reading can veto that completion after publication. G23B1
must retain an acknowledged saved identity and show a deliberate completion
action that cannot republish; reuse G23A's semantics without inheriting its
manual-only Help or duplicating its writer.

Image `reject`/`closeEvent` cancel and null preview/suggestion task references
before the inherited busy or reading veto. This is a source integration risk for
new Help, not a reproduced current note-loss bug. Preflight must occur before
these effects and before Save-button/recipe/callback/operation mutation. Preserve
draft, review, candidates, task identity and cancellation state when refused.
Do not weaken unconditional privacy revocation or worker stale-result guards.

The parent `_run` owns physical IO completion. `_deliver_io_completion` suppresses
most callbacks during shutdown; an empty `_pending` alone does not prove that an
image child received its terminal save outcome. Its workspace Close can hide
while work drains. G23B1 must test this actual operation's shutdown delivery and
visible recovery, not assume parent disablement or callback completion. Restrict
any proved correction to image-setup terminal acknowledgement; do not broaden
shared job/shutdown behavior or introduce a parallel coordinator. If safe source
fixtures cannot resolve this uncertainty, retain the failing evidence and leave
G23B1 incomplete with an exact follow-up; never mark a hung saved child passed.

## G23B1 frozen implementation and ownership

One coordinator owns the connected source flow. Before coding, recheck status,
recent commits and exact ownership of `qt_app/generation_image_setup_dialog.py`,
the image-save callback and narrowly necessary terminal delivery branch in
`qt_app/generation_dialog.py`, `qt_app/help_content.py`,
`qt_app/learning_help_search.py`, `resources/learning/bundled_topics.json` and only
the article-count assertion in `tests/test_learning_library.py`. Add exact
`tests/test_learning_image_setup_ui.py` plus affected docs, journey, map, manifest
and evidence. Do not adopt dirty Root/shared components or G16 source.

Reuse ContextHelpButton/HelpRole/focused F1, shared reading preflight, stock
elapsed/activity primitives and the existing callback/IO writer. One secondary
Help, no new workflow home. Preflight Save before disabling it or dispatching;
refusal makes no recipe operation or write. Preflight ordinary completion before
custom cancellation. Respect save-in-progress gates and physical worker return;
do not automatically replay refused Save or Close after reading settles.

Keep core recipes, saved-work writer, shared SetupSave/lifetime/job classes,
manual, Character/Outfit, Swarm, source preview decoding, content-safety policy,
AI suggestion engine and resource picker unchanged. This child does not qualify
actual suggestions, installed models, image acquisition or native entry. Changes
to independent behavior require their own stable owner rather than scope creep.

## Frozen checks and evidence gates

Preview the planner on all exact owned paths, then select bounded tests after
source review. Use the project interpreter, root conftest isolation, QtTestScope,
generated records/text, explicit temporary Learning and recipe stores, no registry,
and `suggestion_source=None`. Fail accidental decoder/provider/evaluator/resource
entry. Do not construct Root/Reader or read an actual image to test Help.

Exercise visible default and advanced controls in both themes within1080p:
saved-text check/copy editing, manual purpose choice, explicit recorded setting
selection, review and invalidation, Help/button/F1/exact article/Find/Return with
retained review. Fabricated uncertain candidates can prove Use/Discard only as
component preparation; they do not prove image analysis or native entry. Keep
existing exact resource-picker seams separate from real inventory qualification.

Test actual notes Cancel/failed Save and Event-held shared search before Save,
reject/Close/Escape/accept/done. Refusal retains all owned state and performs no
callback or cancellation; resolving reading never replays the action. Test delayed
callback busy/duplicate/Close guards, phase/scope/monotonic elapsed/stock activity,
physical return and stopped timers. Fake preview/suggestion task seams can verify
no premature reference clearing without running decoder or GPU work. Record the
limitations of those seams explicitly.

Prove the owning save join through a synthetic `GenerationDialog` fixture only
after inspecting its constructor and forbidding backend/model/resource/startup
calls. Existing `_dialog` in `tests/test_generation_dialog.py` is a reuse candidate,
not blanket permission to run that module. Test before-dispatch and inside-worker
stale source refusal, controlled storage failure, deliberate unchanged-operation
retry, lost acknowledgement after real temporary publication, one canonical JSON
reload and unchanged source/fragment sentinels. Inspect/test owner shutdown while
this save is held and acknowledgement when it returns. An extracted callback or
injected completion alone is component evidence, not the connected owner route.

Potential direct consumers to inspect before selecting:
`tests/test_generation_image_setup_ui.py`, the two existing image-save/stale-source
cases in `tests/test_generation_dialog.py`, bounded image recipe cases in
`tests/test_generation_recipes.py`, canonical operation retry in
`tests/test_generation_saved_work.py`, and shared Learning owner/reader consumers.
Do not run the full generation module, image-suggestion engine tests or native
journey runner automatically. No arbitrary full-suite cycle for this child.

Apply the New User Workflow Test and compare G23A's mature manual authoring and
existing image task tabs. Review actual source captures; identify partial setup,
Help, reader, refusal, busy, known-saved, stale and retry states. Keep
`generate-reusable-setup-from-image` and `find-local-workspace-help` partial until
their actual declared routes pass; source fixtures cannot satisfy native/package
or independent novice acceptance. Pin exact tested sources/artifacts/results,
retain failures, verify source-text forward/inverse recovery and self-review the
full owned diff before a narrow commit. Source recovery is not a deployable
rollback. Inspect the actual journey identity before editing its metadata.

G23B is complete only as this plan. G23B1 remains unexecuted. FullLRN/G/H,
remaining context census, fonts/accessibility/novice, private completeness,
source closure/export/package/version/What's New/deploy/push/CI remain open.
No version increment or application check is justified for this planning commit.
Next: G23B1's exact change-to-check map and frozen article, then its connected
implementation; no additional C3A probe, fixture use or Root/Reader trial.

## G23B1 source result - 2026-10-29

Exact image Help/F1 and one source-qualified topic connect chosen saved text,
uncertain proposals and recorded settings to Library/Find/Return without losing
review.36 articles/revision15/29 contexts;prior35 records unchanged. Reading
preflight precedes Save mutation and custom cancel effects. The existing owning
GenerationDialog callback publishes canonically;known saved path/Finish remains
separate from closing. Scoped local IO activity/elapsed and terminal delivery
during parent shutdown are covered,with task/generation/closed checks retained.

465 final affected passes;31 focused overlap.26 final dark/light captures reviewed.
An observed clipped no-image label was corrected in the owned dialog;failed
captures/driver attempts and pre-correction checks retained. Source-text recovery
passes;not deployable rollback. See [review](patches/LRN-01G23B1-review.md),
[source receipt](patches/LRN-01G23B1-source-review.json) and
[execution receipt](patches/LRN-01G23B1-execution.json).

Accept the frozen synthetic connected image setup reading/temp-save boundary
only. Actual image/native entry,AI/model/resource/hardware execution,fullLRN/G/H,
context/font/accessibility/novice,private completeness/source export/package/
version/What's New/deploy/push/CI remain incomplete. C3A/retained fixtures/G16
untouched. Next:G23C Plan-only Character/Outfit evidence/reading boundary.
