# LRN-01G6 — honor guide-child Close before Help results

Frozen 2026-10-29. ContextHelpDialog's existing closeEvent honors its Library and
legacy-search children, but inherited QDialog accept/reject/done can skip it.
Its actual Escape route uses reject. Reproduce the unsaved-note and physically
held legacy-search boundaries in source components before accepting the theory.

One bounded outcome: reuse the existing owned-child close preflight from both
closeEvent and done(result). Preserve the original result, guide text and child
note/work authority; refusal keeps the guide open until deliberate retry. The
G5 generic marked-child base alone does not cover an unmarked legacy search, so
retain this guide's existing exact owned-child checks. No new scheduler, global
event filter, result replay or changes to Library/search persistence/workers.

Owned source: ContextHelpDialog only in components.py, focused synthetic tests,
matching map/allowlist/roadmap/evidence. Single coordinator; preserve all foreign
components hunks. Exercise real shared-guide buttons and Escape plus normal and
explicit Qt results; notes, saved retry and pending physical legacy search return.
Keep current G2/G3/G5 safety and guide navigation regressions. Inspect changed
source warning/retained-state and legacy drain views in both themes. The planner's
broad native shell gate stays held; source checks cannot replace it.

No native Root/Reader or owning workflow, retained fixture/probe, normal profile,
shared cache, live library or Local Only data. Library paths are explicit synthetic
roots; legacy search uses synthetic source topics. Product fit: instructional
reading stays recoverable while original user decisions and result authority
remain intact. Full LRN/G/H, native/context/package acceptance remain incomplete.

## Source result

The real shared-guide Escape route reproduced an emitted Rejected result despite
its child Library note refusal. The existing child-close loop is now reused by
done(result) and closeEvent. Seven normal/explicit Qt result routes preserve
notes; actual Cancel/Save/retry and six held legacy-search cases retain physical
return and original guide results without automatic replay.

The focused 15-check run passes in 18.59 seconds with 20 inspected dark/light
captures and zero geometry findings. The frozen affected regression set passes
132 checks in 102.87 seconds, including current G2/G3/G4/G5, guide navigation,
legacy search activity/failure/retry and safe Feedback checks. Counts overlap.
See the [source receipt](patches/LRN-01G6-source-review.json). The failed baseline
and exact source snapshot remain retained. Original guide and synthetic saved
note are verified unchanged/exact; no native or global-shell gate is substituted.

Source patch application/inverse restores exact HEAD bytes in scratch while
preserving foreign components edits. This is source recovery only. Continue the
broader contextual coverage inventory using actual controls and shortcut evidence;
forced destruction, direct Qt-base done bypasses and normal Root/native/package
qualification remain open.
