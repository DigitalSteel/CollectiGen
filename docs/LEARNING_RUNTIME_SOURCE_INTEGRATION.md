# LRN runtime source integration

The user explicitly authorized the three-file runtime dependency after the
producer-only reconciliation exposed its missing admission contract. This is
source integration with synthetic verification, not GPU or model qualification.

Product fit: preserve the existing AI memory-hold, retry and Learning reading
workflow, while ensuring a preparation task cannot authorize a later caller's
memory-pressure override. User scope, quality settings, active leases, external
applications and recovery authority keep their existing boundaries.

## Implemented source contract

- The runtime manager refuses unknown or insufficient dedicated memory before
  ordinary admission, remeasures after reclaiming only idle owned resources,
  and also checks cached inference headroom. A reviewed task override permits
  uncertain headroom without bypassing per-runtime lease serialization.
- Cold and cached admission failures use normal owned-resource cleanup. Memory
  holds remain systemic backend failures and do not trigger WD's generic CPU
  fallback. WD and Joy acquisitions receive the task's exact override choice.
- `PreparationOptions.allow_memory_pressure` defaults to false. The public
  preparation call uses stock `contextlib.ExitStack` to register revocation
  before setting each distinct selected backend's task choice. Return,
  cancellation, task failure and partial setup failure all revoke that choice.
  Every registered cleanup is attempted even if another cleanup raises.
- Requested beams, decode length and image scope are preserved. Estimates and
  reserves remain uncertain policy inputs; these checks do not calibrate them
  against physical hardware.

The isolated preparation source retains HEAD's existing run body as the private
`_run_task` implementation. The shared dirty checkout receives only the same
public-call wrapper; its unrelated continuation/evidence body is preserved.
The AI adapter candidate contains eleven narrow HEAD-based hunks, eighteen net
added lines. Timing, cost learning, ETA, continuation architecture and unrelated
source changes are excluded from the integrated candidate.

## Final verification

One focused final phase passed **72 cases**: ordinary fake-resource residency
and lease behavior, injected-memory admission and cleanup, exact-task override
revocation and reuse, backend error propagation, the affected AI reading and
return components, and five direct preparation regressions. The three AI cases
previously blocked by the absent task option now pass.

The test-only guard rejects native model-runtime imports and external process
execution. Resources, model metadata and measurements are synthetic. No GPU
command, inference, private/default content, retained fixture, reset or native
Root/Reader operation was executed. Earlier Learning evidence remains pinned to
its original source; only directly invalidated preparation/AI checks reran.
The exact source, guard and JUnit identities are retained in
`patches/LRN-runtime-source-integration.json`.

## Remaining acceptance

This resolves the named runtime source prerequisite and its task-only override
lifetime; it does not close LRN. Actual caller/entry, native behavior, physical
memory calibration, privacy/default completeness, export, deployment and
rollback, packaged execution, fonts/accessibility and required novice/human
acceptance retain their recorded criteria. C3A remains blocked and retained
fixtures remain untouched. A passing component phase is not evidence for those
gates, and an earlier passing artifact is not a verified rollback artifact.
