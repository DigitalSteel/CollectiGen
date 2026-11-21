# FLOW-04B1R2B2QG standard Tag selection feedback

2026-10-28; base `183efa17`; source candidate only. Parent Q remains partial.
Product fit: make selection readable across existing Tag surfaces while preserving
image scope, exact facts, user appearance preferences and existing recovery owners.

## Reuse and bounded correction

QC-G1 already recorded a square in the selected Tag slot. The retained light
editor capture from QC confirms it. The current shared TagChip uses a Unicode
check glyph in a QLabel. The exact font/fallback cause is not established.
Qt already provides SP_DialogApplyButton, so QG uses that stock icon as a
device-scale-aware pixmap in the existing fixed 14-pixel slot and clears it on
deselection. No custom painter, font installation, replacement selector or new
selection store is needed. Label text, accessible Selected state, focus/selection
outlines, category accent and appearance resolver remain unchanged.

The frozen scope and planner preview are retained in
`.tmp/flow04-selection-icon-20261028/`. The planner maps the shared component to
shell-ui; bounded direct checks plus its named seven-page smoke gate were selected,
not the entire shell suite. The current smoke runner captures nine main views.
Only two legacy keyboard-test assertions change from glyph text to pixmap presence;
all unrelated dirty changes in that test are excluded from the index candidate.

## Checks and reviewer findings

- Focused appearance/core/selection/responsiveness: 25 passed, one separately run
  native accessibility case deselected. After improving only the new capture
  fixture, its two theme cases pass again in 0.89s; these are overlapping results.
- Existing keyboard selection, deselection, focus and removal test passes.
  The native accessibility subprocess initially failed at temporary-directory
  cleanup with sandbox WinError 5. Its task-owned TEMP/TMP rerun passes in 1.33s;
  the original failure log is retained, not relabelled as product success.
- Existing prepared-editor preference/stage/Undo and delayed/retry/Close controls:
  nine cases per theme pass (14.97s light, 16.87s dark). These remain source
  component evidence, not gallery entry or native/package acceptance.
- Shared-component smoke passes nine views in 67.327s with zero reported layout
  issues. All nine captures were inspected; 1920x1040 logical main views are stored
  at device scale as 3840x2080 images. Empty library, collection and model states
  retain their existing next actions and honest unavailable states.
- Reviewer heuristic inspected light/dark selected editor captures and focused
  selected, disabled and deselected chip captures. The checkmark is readable,
  label text remains readable and the original outline/spacing remains. The
  isolated chip fixture initially lacked the installed Segoe UI application-font
  setup and expanded to the scope's default viewport; those captures are retained.
  Final strips use the existing editor font-loading pattern and an explicit
  600x100 component viewport; they do not claim supported full-screen acceptance.

The mature comparison is the existing shared TagChip used by image-editor,
palette and relationship controls. No command moves. A component check exercises
a different marker font, enabled/disabled/re-enabled and focus-away states without
changing the selected Tag or accessible state. The actual prepared editor remains
the partial image-editor-detail-recent-preferences journey. F1 root action hierarchy
is still visibly unresolved (Set Context remains emphasized beside Review Details);
it stays with Q rather than being silently fixed here. No other new owned defect
was found in the inspected main-page views. Full keyboard/scaling, novice/advanced
entry, application-wide owner shutdown and packaged visible acceptance stay open.

## Recovery and publication boundary

The source-review receipt pins tested sources, artifacts and exact preimage/candidate
hashes. Scratch forward application reproduces candidate bytes and inverse restores
the exact preimage. Initial scratch attempts rejected Windows path separators and
then mismatched CRLF before mutation; a POSIX prefix and original CRLF patch pass.
No installed target or user data changed. The correction is an ordinary narrow
source commit; no new version, public export/push or CI result is claimed. Existing
mixed/private native dependency closure still blocks deployment/distribution.

Next: existing Q/F1 root action hierarchy, then ordered keyboard/scaling and
application-wide owner shutdown. Save custody remains S. Codex update check reports
up_to_date 26.1023.50603/build22391. No competing active owner was found. C3A,
retained fixtures, original-host startup, Root/Reader/probes, Local Only and shared
caches stayed untouched.
