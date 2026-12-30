# ASSIST-07 + ASSIST-09 handoff (t_57fd3f47)

## First observable result
`organizer.train.readiness_review` reads back for saved synthetic collection
`coll-v2`: five dimensions (subject, captions, coverage, variation,
split_leakage), representative identity-bound evidence, uncertainty and
suggested membership edits, `write_count: 0`, source bytes unchanged. The exact
saved version is bound by `version_id`, `plan_fingerprint`, collection identity
and source digests. Checkpoint met without naming a missing contract.

## Checkpoint comparison and the TRN-08 dependency
The qualified fresh-vs-resumed TRN-08 comparison exists only as the local
unsigned `0.2.0-alpha.6` candidate qualified by `t_1b78a4bc`
(sha256 `bc0477b3…`, port `f5f2246`). Its landing `t_ba76b631` is blocked
(t_68e30200: no protected Train ref, tester route or discovery audience). The
agent surface therefore reports the dependency and **abstains** when no
qualified comparison record is supplied; it does not fabricate samples. A
labelled synthetic comparison record is used only to exercise the comparison
logic in tests, and is marked `samples_are_real: false`.

## Actions (schema-1 typed tools, 31 → 40 Organizer actions)
- ASSIST-07: `organizer.train.readiness_versions`, `readiness_review`,
  `readiness_revise_route`, `readiness_reopen`.
- ASSIST-09: `organizer.train.compare_checkpoints`, `compare_review`,
  `compare_preview`, `compare_apply_approved`, `compare_reopen`.

## Verification (real execution, not inspection)
- `verify_assist0709.py`: 14/14 checks PASS. Report:
  `evidence/verify-ihblrws9/VERIFICATION.json`.
- Focused pytest: 31/31 PASS (`test_assist07_readiness_review.py`,
  `test_assist09_checkpoint_comparison.py`).
- Relevant/adjacent pytest: 144/144 PASS (ASSIST-04/05/06, GEN-07/13, new
  suites and `suite_core/tests/test_component_package_builder.py`).
- Interpreter: cPython 3.13.17, pytest 8.4.2, `%LOCALAPPDATA%/Temp/cg-venv-broken`.
- `--basetemp` set to a short path to avoid WinError 206 on deep tmp paths.

## Acceptance edges
- duplicate-heavy set: `byte_identical_split_groups` + `repeated_caption_projection`
  cautions, `state: revise`.
- imbalanced set: `caption_term_correlation.*` caution, `state: revise`.
- fit set: `state: ready`, no caution findings.
- exact identity: changed saved source -> `InvalidSource`; unknown/unselected
  version -> `UnknownVersion`.
- zero writes: readiness store and source digests unchanged across every review;
  `reopen` reads back empty `reviews`/`revisions`.
- revise route: explicit `organizer.collection.curate_restate` action; no write.
- abstention: absent comparison, provenance mismatch, held-out grid mismatch,
  settings mismatch, tie, absent samples all abstain with no winner.
- approval-gated write: one Generate draft, once-only reuse, changed checkpoint
  -> `CheckpointChanged`, changed result -> `ResultChanged`, store unchanged.
- forbidden effects, wrong approval, expired/cancelled session and changed scope
  all refuse before any write.

## Boundaries
Source-synthetic identities, captions, prompts, seeds and settings only. No
real library, pixels, model, adapter, vLLM or provider call. No sample,
checkpoint weight or generation receipt fabricated. No install, signing,
package build, key use, job start, public push or release publication. Branch is
local and stacked on `assist04/train-draft-preparation` at `d07ba41`; draft PR
only.

## Reuse
`assist05` scope/SCOPE_KEYS/session contract; ASSIST-04 approval-gated store
discipline (backup, atomic write, journal, read-back, idempotent reuse);
real `core.training_dataset_analysis.analyze_training_candidates` for the
readiness findings and `core.training_evaluation.comparison_identity` for the
shared held-out settings hash.
