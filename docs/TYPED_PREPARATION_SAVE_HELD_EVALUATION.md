# FLOW-01B1S candidate held after native shell failure

Evaluated 2026-10-28 against 08923820. The candidate is **not deployed or
qualified**. Its owned source changes were restored exactly to their preimages;
candidate bytes, finite patch and failed evidence remain pinned for review.
No retained native fixtures, shared caches or user data were changed.

The bounded candidate added an explicit Save SDXL Preparation Draft action inside
the existing Training Setup tab, using the exact already saved collection version
and the canonical companion writer on the existing worker. Ordinary Save Draft
was preserved. A collection adapter refused plan/version/context mismatch and
did not silently recapture evidence. Runtime/resource qualification remained
explicitly incomplete. This design intent is not a shipped functionality claim.

Product fit: preserve one draft/version/package authority while connecting explicit
preparation intent. Recovery of the original source takes precedence over leaving
an unverified visible feature active.

## Actual outcomes

Sixteen component cases passed, including two new exact-version/stale adapter
cases and the existing companion set. The initial extended shell test failed
because its test continuation used a review widget already deleted after package
completion. That was a fixture-lifetime error, not evidence of an application
defect. Its XML and log remain retained.

The fixture was corrected to reopen through the visible saved-draft route. The
next isolated shell run instead terminated with a Windows native access violation
at qt_app/main_window.py::_start_next_library_refresh, while the test invoked
Refresh Libraries near the beginning of the existing route. The trace points to
QThread/DatasetRefreshWorker construction; it does not identify a faulty native
module or establish cause. The new typed action had not been reached. No final
JUnit receipt was produced. No successful shell/typed save/reopen, clean shutdown,
or usable final capture is claimed.

Do not infer that the earlier component pass or prior shell baseline disproves
this failure, or that the new candidate caused it. Existing native crash records
in BUG_BACKLOG involve other states, including Review Center widgets; no matching
Refresh Libraries finding was identified in the bounded search. No causal link
or duplicate resolution is asserted. FLOW-01B1F owns this exact new symptom.

## Guarded settlement and scope

Before recovery, all current owned source postimages were pinned and rechecked.
The exact preimages for collection_training_drafts.py, the review dialog and shell
test were retained before mutation; the two new owned component-test additions
were isolated against their unchanged HEAD prefix. All four paths were restored
and their preimage hashes read back. The finite
[candidate patch](patches/FLOW-01B1S-typed-save.patch) remains applicable to those
preimages. Unrelated dirty/shared work and earlier accepted changes are preserved.
No process was force-stopped, fixture reset or application relaunched after the
native failure. This is source recovery, not a claim that runtime crash recovery
or native qualification passed.

The [receipt](patches/FLOW-01B1S-held.json) pins initial results, fatal log, scope,
candidate and recovery evidence. No candidate captures were inspected or promoted
to accepted UI evidence; the previous parent review stays partial. No package,
version, public source push or release is produced from a failed candidate.

Next narrow action: FLOW-01B1F, a source/evidence-only diagnosis of this exact
Refresh Libraries failure, using the current supported UI/test lifecycle contract
and retained logs before any new launch. No new probe/Root/Reader trial is included.
Keep B1S and its UI dependents held. C3A, 08C, 07B application and 10B holds remain
separate; unrelated dependency-safe roadmap work is still eligible.
