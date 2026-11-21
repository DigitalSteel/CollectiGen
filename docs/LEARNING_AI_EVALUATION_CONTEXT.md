# LRN-01G20 — installed-AI result review reading

Plan-only review at18e5e66c,2026-10-29. The
[review receipt](patches/LRN-01G20-plan-review.json) pins source and selection.
Implementation belongs to G20A; no evaluator,model,hardware probe,preview,actual
profile/library or native host is constructed by this planning outcome.

## Proven gap and reuse

AIBaselineEvaluationDialog receives an already-collected in-memory session. It
shows protected image/output,timing/device/resource labels,per-result quality,
safety and unsupported-claim controls,per-image content ratings,Previous/Next/
Next Unrated,a Next decision choice and Copy Summary. It has no shared Help/F1.
Existing performance guidance concerns measurements/fit and Generate changes;
AI Tag Models and Description settings concern model configuration. They are
related reading,not an explanation of this rating/copy/temporary-lifetime flow.
One exact source-qualified review topic is justified;no model tutorial or new
benchmarking service is needed.

Reuse this actual tracked clean review dialog,ProtectedImageView,FeedbackEnabledDialog/LearningOwnerDialog,ContextHelpButton/focused F1,section Help,shared
Library/reader/Find/Return and public close_learning_libraries. Canonical
AI_EVALUATION_* labels and privacy_safe_ai_evaluation_summary remain the rating,
validation and reduction authority. Do not change evaluators,resource sampling,
model adapters,configuration or copy-summary schema.

Product fit: users can interpret a bounded model comparison and deliberately
retain aggregate evidence while raw outputs,confirmed knowledge,model execution
and actual configuration keep separate authority.

## Exact instructional contract

Explain that this window reviews existing results;reading does not start or
repeat inference. Compare visible usefulness for the appropriate role;Tags and
Plain Language Descriptions are different kinds. Output confidence/agreement is
not confirmed correctness. Quality,content-safety handling and material
unsupported claims are separate decisions. None observed is mutually exclusive
with specific claim categories. Image content rating can remain Unsure;it is not
a missing quality/safety/claim review and is not an image-fact write.

Copy Summary requires a completed quality,safety and valid unsupported-claim
assessment for every model/sample result. Previous/Next preserve current review;
Next Unrated finds remaining incomplete results. Next decision is recorded in
the aggregate summary only;it neither installs an adapter nor changes current
models or opens a configuration follow-up by itself. Copy does not approve AI
output into Image Knowledge or create training captions.

Explain first-sample versus subsequent-sample timing,resource peaks versus free
memory/fit and output quality. The summary's one-sample warm fallback reuses the
same observation;it does not prove warmed-up performance. Model IDs/revisions,
configuration fingerprints,measurement date/device fields and sample size limit
what the comparison supports. Missing measurements remain unknown;synthetic
source fixtures cannot qualify a real model/runtime/hardware configuration.

Summary excludes sample paths,pixels and raw outputs,but includes aggregate
ratings,timing/resource evidence and model identities/configuration. It is not
anonymous merely because paths are omitted. Review before deliberately pasting
or sharing;no automatic message/upload is authorized. No raw session data is
copied into Learning content,notes or indexes automatically.

Session paths,outputs and ratings are temporary. Successful Close clears this window's displayed data and owned references
without automatically copying a summary,including incomplete review. A refused
Close leaves the review open;do not say its raw session was already discarded.
Learning notes have separate save authority. Resolve them or wait for local-guide
search,then explicitly retry Close. Preserve screenshot/privacy hiding and
refocus restoration while the synthetic session remains open. This is not a secure-memory-erasure claim. Direct explicit
privacy discard remains unconditional;do not turn the purge method into a new
note-save gate.

## G20A frozen implementation boundary

Single coordinator. Owned application inputs after fresh clean-status check:
qt_app/ai_evaluation_dialog.py,qt_app/help_content.py,
qt_app/learning_help_search.py,resources/learning/bundled_topics.json,and only the
bundled-count assertion in tests/test_learning_library.py. Use explicit UTF-8
reads/writes;preserve every existing Unicode test literal. Add
tests/test_learning_ai_evaluation_ui.py plus affected docs/map/manifest/journey
evidence. Preserve the32 existing article records;one source-qualified article
would yield33/revision12/26 contexts only after implementation and acceptance.
Use the same ai-baseline-review key in section Help,context mapping and article
contexts so generic section fallback is valid from the first check.

Keep Copy Summary primary and Close/Feedback in their mature homes;add one
secondary HelpRole and focused F1. No new review settings or output mutations.
Guard done before discard_sensitive_state. Guard closeEvent before that same
clear,ignoring the event if shared reading refuses. Base-class guard alone is
too late because the current overrides clear state first. Reuse the existing
public preflight;no second lifecycle framework or queued Close replay. Preserve
idempotent successful cleanup and the owning Setup finally-discard source join.
This is an integration requirement,not an existing note-loss bug reproduction
in a window that does not yet expose Learning.

Do not edit/stage/instantiate dirty qt_app/pages.py. Setup.evaluate_ai_baseline
owns actual inference/selection/operation progress;its _ai_evaluation_complete
hands the session to the review and finally discards it. None of those live
execution paths is acceptance evidence for this child. Core summary algorithm,
privacy/gallery policy and Feedback behavior remain unchanged source references.

## Checks frozen before coding

Use only explicitly generated synthetic images under tmp_path,simple explicit
settings and fabricated model/result sessions. Reuse ProtectedImageView with a
scoped explicit policy/resolver fixture;never inherit a real library resolver
or inspect private profiles,caches or existing model results. No native Setup/
Root/Reader,model load,adapter inference,download,subprocess/GPU/resource probe or
provider call. Do not invoke AIBaselineEvaluator or PeakResourceSampler even as
an indirect test convenience;its default resource path can execute nvidia-smi.
Make forbidden execution/resource entry points fail if unexpectedly reached.

Use actual lightweight UI at supported1080p in both themes:rate quality/safety/
claims,exercise exclusivity and per-image content rating,move among results,
Next Unrated,Help button/F1/exact article/Find/Return and Copy Summary. Preserve
current index,sample review fields,raw synthetic output,paths/session and
completion count through reading. Test incomplete Copy disabled,remaining-rating
correction and exact decision/model/resource aggregate content. Intercept the
clipboard setText dependency into a local test capture;never read or overwrite
the user's clipboard. That proves Copy dispatch/payload,not native OS clipboard
or external sharing acceptance.

For done/Close/reject/Escape and a note's failed Save,reading refusal must precede
any sensitive-state clear. Keep all review fields/synthetic output live while
refused. Saved note permits later deliberate Close,which clears paths/session/
models/items/reviews/sample ratings and output. Real shared legacy search must
physically return before Close;no automatic discard/result is replayed. Test
privacy-capture hide/refocus restoration and unconditional explicit purge as
component cases,not a native Feedback/screenshot/forced-destruction claim.

Preview the owned-path check map first. Reuse safe existing summary/UI cases:
test_privacy_safe_summary_contains_only_aggregates,
test_privacy_safe_summary_requires_complete_valid_reviews and
test_evaluation_dialog_requires_review_then_copies_private_safe_summary in
tests/test_ai_evaluation.py. Do not run the whole module's evaluator/Setup cases
or a coarse full-shell fallback. Add affected shared Learning/lifetime consumers
and exact new context fallback;retain a justified selection ledger. Inspect
ready/incomplete/complete/reading/refusal/privacy states with the New User
Workflow Test. Record exact inputs/results/captures,editorial review,source-text
recovery,partial find-local-workspace-help receipt,docs/map/manifest checks,
self-review and a narrow local commit. No arbitrary repeated full-suite cycles.

## Acceptance and resume

Accept only connected synthetic result review/reading/aggregate-copy/lifetime
behavior. No real model quality/performance,hardware fit,inference,actual Setup,
OS clipboard,Feedback transmission,private data or native shutdown qualification.
FullLRN/G/H/context/font/accessibility/novice,clean source/private completeness/
export/package/deploy/CI gates remain incomplete. C3A stays blocked;retained
fixtures and G16 source untouched,no new probes or Root/Reader trials.
Resume G20A from this contract;do not add another planning child for unchanged
review evidence or reopen AI-01 model execution under an instructional change.

## G20A evaluated source result

The actual result-review dialog now has exact secondary Help/F1 and one
source-qualified topic. Cohort revision12 has33 articles/26 contexts;all32 prior
records are unchanged. The same ai-baseline-review key is used for local section,
explicit mapping and article context,including generic fallback. Rating,summary,
privacy-capture and explicit-discard method ASTs are unchanged. Only constructor
Help and preflight before done/closeEvent cleanup affect the existing dialog.
Core evaluator,resource sampling,gallery policy,Feedback and dirty Setup source
remain unchanged and are not adopted.

17 new focused cases plus the generic context case pass. Actual visible rating
popups,claim exclusivity,per-image unsure/general rating,Previous/Next Unrated,
Help/F1/article/Find/Return and complete Copy dispatch preserve review state.
Captured aggregate JSON contains expected fake model/decision/resource metadata
and excludes synthetic paths/raw captions/Tags. Clipboard setText is intercepted;
no user clipboard is read or overwritten. Image/Knowledge sentinels and explicit
settings remain unchanged. These are fabricated review results,not measurements.

Notes Cancel/failed Save and physical legacy search refuse normal Close before
any clear call;current paths/session/output/reviews remain intact. Saved notes
or physical completion permit a later explicit Close,which clears the existing
owned state. Incomplete Close copies nothing. Privacy capture masks raw output
and revokes a temporary reveal;refocus restores output but does not automatically
reveal the protected image. Explicit discard remains unconditional and idempotent.

The initial privacy fixture showed an allowed image remaining visible under
unblurred settings. The guide now states that capture is policy-dependent and
not an all-images-hidden guarantee. The strengthened explicit-blur/reveal tests
and20 final captures02 retain that boundary. No gallery policy is changed.
A separate broad-run failure was a stale destination test freezing the unrelated
whole corpus at32/25. Its single assertion now checks the meaningful no-new-
destination-context invariant,retaining existing-topic,article-absence and local
control checks. Central corpus count owns33. Failed339-pass/one-failure evidence,
original source snapshots and finding records are retained. This direct consumer
is the sixth owned input;no destination behavior changes.

All20 final dark/light captures are inspected with zero geometry findings and
no remaining in-scope confusion. Copy Summary stays primary and Help secondary;
ordinary review,complete copy,qualified reading,search drain and protected
hide/refocus states use mature controls. Actual safe core summary/UI cases are
selected individually;the evaluator/Setup test module is not run wholesale.
Final affected counts/source/results are pinned by the
[execution receipt](patches/LRN-01G20A-execution.json).

Source candidates equal the final verified inputs and exact forward/inverse
source-text recovery is retained;no deployment/user-data rollback is claimed.
No AIBaselineEvaluator,resource sampler,nvidia-smi,live adapter/backend,actual
profile/library,OS clipboard,native Setup/Root/Reader or probe runs. FullLRN/G/H/
context/font/accessibility/novice and clean source/private export/package/CI
remain incomplete. C3A/fixtures/G16 unchanged. Next triage the source role and
existing guidance of qt_app/joy_quality_dialog.py::JoyCaptionQualityDialog after
checking ownership;no captioner execution or new article is presumed.

Final affected run:340 passes,including17 new review cases and3 selected safe
existing summary/UI cases.18 final focused cases overlap;20 inspected captures.
No product changes followed these final tested/captured inputs.
