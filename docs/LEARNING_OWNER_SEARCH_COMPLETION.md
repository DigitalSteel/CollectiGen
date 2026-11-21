# LRN-01G12 — owner completion waits for legacy Help search

Frozen2026-10-29 after the G11 producer inventory. Reproduce owner completion
while the real LearningHelpSearchDialog has physically held synthetic work and
no marked Library descendant. The existing global helper/base currently inspect
only Library markers; the guide itself already has the required child-close
preflight. Preserve this settled per-guide behavior and original result semantics.

One outcome: mark the existing legacy Help search as an instructional task owner
and let close_learning_libraries plus LearningOwnerDialog's existing conditional
preflight include that marker. Reuse the search's existing Close cancellation,
poll/drain and lifetime gate. Refused owner completion remains visible, leaves
its draft/result intact and permits deliberate retry only after physical return.
Keep names/signatures compatible. No result replay, global event filter, new
task/service/scheduler, forced termination or persistence change.

Owned source: learning_help_search.py and dialog_lifetime.py only, focused tests
and matching maps/allowlist/contracts/evidence. Both begin clean at cb05bfa7.
Single coordinator. The change/check map and preimages are retained in
.tmp/lrn-full/owner-search-g12/scope.json. Use synthetic shared Help/Search with
explicit temporary Qt profiles, Event-held source topics and generic owners.
Test accept/reject/done/Close/Escape and supported Qt result dispatch, hidden/idle
search and no-child paths; preserve original result only on explicit retry.
Source-check the native Root's existing helper join without constructing it.
Review dark/light pending/draining/settled views and affected source regressions.

C3A stays blocked; retained fixtures/probes, Local Only, real libraries/profiles/
caches and native Root/Reader remain untouched. Direct explicit Qt-base done,
forced destruction, actual native shutdown/layout, fonts/human study, full context
coverage and clean export/package/deployment remain unqualified. Product fit:
closing an instructional owner preserves its draft and physical search lifetime
without changing image/Knowledge/runtime authority.

## Evaluated source result

The retained baseline reproduced owner Accept despite physically active legacy
Help search. Its existing task/Close controller is now marked and recognized by
the original global helper and minimal owner-result preflight. No worker, poll,
storage, article, guide body, context registry or result replay changed.

188 affected source checks pass in188.50s, plus2 named delayed progress/cancel/
failure/retry checks in4.05s. The19-case focused run in4.58s overlaps those188.
Normal and supported Qt result dispatch, repeated refusal, hidden and idle search,
original draft/result and explicit retry pass. Main-window behavior uses a generic
guarded QMainWindow and checks the native Root join by AST only.

Twelve dark/light pending/draining/retained-owner views were inspected without
geometry findings. They use actual shared Help/Search controls, synthetic topics,
Event-held physical work and stock scope/elapsed/indeterminate/closing feedback.
A retained failed parent capture included a separate guide window's controls;
the final route closes that guide visibly before auditing parent geometry.
Capture geometry is source evidence, not native shutdown or novice acceptance.

Both owned inputs began clean. Isolated candidates equal normalized tested source
and apply/reverse to exact cb05bfa7 preimages in scratch. The
[partial source receipt](patches/LRN-01G12-source-review.json) pins these inputs,
baseline, results, captures and inventory snapshots. Source-text recovery is not
a deployable rollback artifact; no package/deployment/push/CI was performed.

Next independent action: inspect GenerationPromptTemplatesDialog's actual goal,
existing guidance and owner/F1 route before deciding whether a new article or an
exact link to existing content is needed. G11's176 declarations remain triage
candidates rather than176 defects. Full LRN/G/H and all retained holds stay open.
