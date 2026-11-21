# Model Usage reading and acknowledged completion

LRN-01G62 Plan complete; G62A1 bounded source fix complete, 2026-10-30.
[Frozen plan](LEARNING_MODEL_USAGE_PLAN.json) and
[partial source review](patches/LRN-01G62A1-source-review.json).
G62A contextual reading is ready after this prerequisite; it is not implemented.
Full LRN/G/H and actual original-entry acceptance remain open.

The clean ModelUsageDialog owner was selected from the retained contextual-entry
inventory. Other model dialogs were not assigned or claimed reviewed. Canonical
usage, registry, policy, placement, worker and progress services were reused.
The dirty Models parent and shared coordinator/worker/progress files were pinned
as dependencies and left unchanged. Single coordinator; no duplicated owner.

The synthetic baseline passed three constructor/read-drain cases and reproduced
one defect: Close cancelled a confirmed job and lost its successful callable
result. The original failing admission.xml/log are retained. The JSON observation
was overwritten by the post-fix reproducer and is not baseline failure evidence.

Four owner methods now distinguish writes from reads, capture the successful
callable return before late coordinator cancellation classification, retain
changed and the exact save notice before closing, and keep parent continuation
once-only. Confirmed writes expose the existing Close as a wait action through
stock progress, with an explicit does-not-undo tooltip. Reads retain cancellation.
Errors and queued cancellation before the writer starts never report success.
No retry/replay or new coordinator, service, parent or policy implementation.

13 unique post-change checks pass: four original admission cases, eight success/
failure variants across button/window/parent/global cancellation, and one real
stock-queue cancellation before writer admission. Final eight variants use a
real inherit-to-keep_fast intent. Interim repeated runs and warnings are retained
but not added to the unique count. Old whole-dialog/reset suites were not run.
The additional queue test changes no captured runtime/test source; existing UI
evidence is reused without another capture cycle.

Four final Windows cases/eight captures cover confirmed writing and Close wait
in both themes, with successful and failed injected memory writers. The stock
phase appears before waiting; a controlled 1100ms delay proves Elapsed1s, moving
unknown-total activity and responsive Close. Exact result/error and once-only
continuation are asserted before owner disposal. Earlier no-op captures remain
historical; current evidence is visual02/RESULT.json and visual-review.json.
Two-file inverse/forward recovery passed in a disposable source copy only.

All checks use isolated synthetic registry descriptors and an injected Python-
memory writer, forbidding actual registry/policy/tracking/reset/model/measurement
operations after fixture setup. Successful return retains the existing callback
contract; it is not proof of persisted readback, transactional recovery or actual
Models parent refresh. Source composition uses pinned dirty shared dependencies;
the narrow patch does not publish or independently qualify them.

Existing light busy-checkbox contrast, neutral action hierarchy and acceptance
of an unchanged retention review remain G62A/UI-06 clarity findings. No independent
novice, full keyboard/font/layout, real parent, native/package/private or actual
data/global recovery acceptance is claimed. Corpus 74/rev56/67 contexts unchanged;
no Help/context/guide added yet. Original 193-role accounting now records one
reviewed-open owner: 9 infrastructure, 70 joins, 2 legacy, 2 held, 1 reviewed-open,
109 unreviewed. C3A and G16/G31 holds, retained fixtures, Local Only and unrelated
work remain untouched. No reset, probe, Root/Reader, deployment/export/push/CI.
Application version unchanged under existing release/composition holds.

Product fit: retain confirmed model-preference outcomes through existing progress
and owner lifetime components while preserving user intent and recovery limits.
Next: G62A adds the one frozen guide/context and pre-intent/completion reading
guards; reuse this exact A1 evidence unless its relevant inputs change.
