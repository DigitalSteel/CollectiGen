# FLOW-01B1F source-only native failure diagnosis

Evaluation complete 2026-10-28 against 51301807. Cause remains **unconfirmed**;
the concrete missing evidence is the faulting native module/offset and native
stack tied to the exact failing process/source. B1S remains held. No launch,
probe, test, process inspection, fixture access or application-source change was
performed during this diagnosis.

Product fit: preserve the existing library-refresh owner and genuine failure
evidence instead of weakening normal refresh or publishing an unverified typed
preparation route. The earlier exact scoped source recovery remains intact.

## What the retained trace discriminates

The corrected shell test is a single-case run. Its trace enters the ordinary
Refresh Libraries command from the Dataset surface, before the candidate's
typed-save/reopen continuation. Current matching source line 2812 contains both
`QThread(self)` and the start of DatasetRefreshWorker construction. The trace
does not include a DatasetRefreshWorker.__init__ frame. This narrows attention to
the native construction boundary; the shared source statement and missing native
stack prevent identifying the exact native operation or cause. Do not equate the
last Python line with a proven faulty module.

The source then retains the worker and QThread in DatasetScanRun, creates an
owner-bound delivery object, connects terminal/coverage/finished signals, and
keeps worker deletion behind thread.finished and owner retirement behind the
existing drain path. The Python fault stack is earlier than those later source
statements for this scan. It does not show worker.run, thread.start or typed
preparation callbacks executing. This is not evidence that every preexisting
thread/widget is healthy, that the parent is invalid, or that removing QObject
parenting would fix anything.

The worker constructor calls QObject initialization and prepares bounded scan
policy/state; its actual scan work is separate. The supported QtTestScope helper
owns registered widgets/timers and new top-level ownership roots, specifically
avoiding deletion of independent child popup lifetimes before native owners.
There is no evidence in this trace that this helper rule was violated. No timer,
global deferred-delete sweep, fake worker or source ordering change is justified.

## Comparison and limitations

The earlier extended run completed the existing shell route and failed only
when its continuation referenced the already deleted review after package export.
The test correction reopened through saved-draft controls. The second run crashed
earlier at Refresh Libraries. These are different outcomes; the fixture correction
is not a demonstrated cause or fix for the native failure. Prior successful shell
runs and 16 component passes do not close the native symptom.

BUG-294 is an open ordered synthetic Qt crash owner, but records Models browser
card clearing and its own unconfirmed cause. Other bounded search hits concern
Review Center/completers and different teardown states. No exact Refresh Libraries
duplicate or causal relationship was established. Retain FLOW-01B1F as the exact
symptom/evidence owner rather than silently closing or broadening another bug.

The fatal log records Windows access violation, Python frames and no completed
JUnit. It does not supply the native faulting image, module offset, exception
address/registers or stack. Its shell wrapper printed the log after Python exit,
so the wrapper's successful exit cannot establish a successful test process or
exact native exit code. The current main_window/worker hashes are pinned as
**current inspection identities**; those files were not independently pinned at
fault time. The candidate mutation script did not edit them, but that fact does
not retroactively supply a missing historical snapshot or identify corruption.

## Settlement and next scope

All four task-owned source preimages still match the previous scoped recovery
receipt. No speculative fix, source reapplication, automatic rerun, debugger
collector or additional runtime trial is admitted. A future native investigation
needs a separately qualified exact capture scope and fault evidence; this record
does not authorize one or reopen C3A. Keep B1/B1S and actual dependent UI acceptance
held. Do not repeatedly poll this settled missing-evidence boundary.

The [receipt](patches/FLOW-01B1F-diagnosis.json) pins inspected source/contracts,
the fatal log, candidate runner and recovery evidence, and separates observations
from missing proof. This evaluation meets its allowed exit of an exact missing
evidence finding; it does not resolve the crash. Next dependency-safe roadmap
step is FLOW-03's independent Merge foundation plan. FLOW-02 still needs the
necessary FLOW-01 package slice; C3A, 08C, 07B application and 10B remain held.
