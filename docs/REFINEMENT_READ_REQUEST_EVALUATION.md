# FLOW-04B1R1 detached read component

2026-10-28; base `6334f95f`. This completes the bounded core request component,
not FLOW-04B1R's editor integration or visible acceptance. R was split before
coding into R1 (detached read/admission) and R2 (Qt task delivery/feedback).

Product fit: freeze an exact native fact review without filesystem waits on the
preparation caller, preserving original facts, raw/unknown evidence, occurrences,
native participants and recovery authority. Reuse NativeRefinementSnapshot,
FrozenPayload, native participant fingerprints and RulePairAdmission; introduce
no writer, scheduler, pool or catalog format.

## Implemented and verified

`core/refinement_observation_request.py` prepares an immutable request from loaded
original native types. It copies values, expected participant digests, default
identity-pair binding and exact native admission root. No native store is created,
file opened or lock acquired in preparation. The calling worker reconstructs its
own original admission, validates explicit participants and shipped authority,
then returns the existing native snapshot type. No live catalog, ImageRecord,
Qt widget or closure over mutable state is retained by the request. It cannot be
constructed through an ordinary arbitrary payload constructor.

Cancellation is checked before admission, after acquisition, between reads and
before delivery; it returns no partial snapshot. Checkpoints must be nonblocking
cancellation predicates, not pausing waits while holding native exclusion.
Cancellation cannot interrupt a single filesystem call or lock acquisition;
future Qt Close must visibly retain custody until physical drain. This is not
hard real-time cancellation or automatic image-write admission.

Final focused run: **27 passed in 1.88 seconds** (15 new cases, 12 existing native
snapshot cases). New coverage compares full worker/original snapshot and planner
results across positive, missing-link, missing-compound and ambiguous cases;
forbids Path read/exists/stat and original admission/verification calls during
preparation; verifies draft/catalog/unknown-field detachment, all four changed
participants, default identity tracking parity/drift, wrong native types, binding
replacement and cancellation. A real worker thread acquires/releases canonical
native admission; a pending synthetic hold refuses work. Cancel after admission
releases the lock and permits a fresh observation.

The first run exposed a tuple-versus-canonical-JSON mismatch (13 failed/13 passed).
The original snapshot explicitly converts occurrence tuples to JSON arrays; the
new request now reuses that representation. Initial failing source/log/XML and
the subsequent runs are retained in `.tmp/flow04b1r1-20261028`; the final source,
runner, checks and results are pinned by the evaluation receipt. No same-input
failure was treated as fixed by an unchanged retry.

The planner's broad core-smoke/full-checkpoint suggestion is a coarse new-file
mapping. This additive, unconnected component changes no running consumer, so the
new tests and exact original snapshot parity module are proportional; broad
application and Qt runs were not justified. Preparation purity is tested on the
generated small native fixture; large-catalog CPU extraction latency is unmeasured.
Owned navigation symbols/targets validate. The full map validator remains blocked
by 686 existing findings in the shared map, principally untracked dependencies;
none reference the new component, its tests or this document. Retain its output
rather than treating global navigation as passed or staging other owners' files.

## Integration and publication limits

No application call site uses the new component yet. Existing synchronous editor
behavior is unchanged. The preexisting untracked native adapter/tests remain
read-only dependencies and are not absorbed into this commit. A standalone public
export would therefore be incomplete without the existing native foundation's
separately verified allowlisted source closure. No public push, deployment,
application version bump or runnable checkpoint claim is made for this isolated
component. Preserve the source patch as local work pending connected integration;
do not publish a dependency-incomplete patch or export the shared dirty checkout.

Next: FLOW-04B1R2 integrates the request through the stock coordinated IO task and
window progress, consumes immutable results with generation guards, repeats
observation before staging, and retains Cancel/Close drain custody. Refactor the
original synchronous adapter to reuse the same frozen serialization when taking
ownership of that dependency; keep parity tests to prevent the two paths drifting.
Late request results never prove that a subsequently edited live draft/catalog
is still current. Compare a newly detached current binding before delivery and
before staging. Prove filesystem waits stay off the UI thread and measure bounded
CPU preparation at supported catalog scale before claiming responsiveness.

R2 still owns F1's visible scope/action clarity and both-theme ordered delayed,
failure/retry, cancellation and normal Close review/receipt. Save custody remains
FLOW-04B1S. No UI was launched here; no novice or packaged acceptance is inferred.
C3A, retained fixtures, failed startup route, Root/Reader/probes, user libraries,
Local Only and shared caches stayed untouched. Codex check was up_to_date
26.1023.50603/build22391; no competing active milestone owner was found.
