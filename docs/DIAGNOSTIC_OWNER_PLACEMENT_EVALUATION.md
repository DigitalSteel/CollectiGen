# Diagnostic owner placement — SUITE-08B

Evaluate complete with an exact composition blocker, 2026-10-27. **One direct
single-owner bundle cannot be assumed to cover both the controller worker and
foreign-thread result admission.** Two new finite stock-thread tests demonstrate
both failures without relaxing original ownership guards. No application,
QApplication, external process, native probe, real log or retained fixture ran.

## Actual component evidence

`tests/test_diagnostic_owner_placement.py` reuses the canonical controller,
bridge, binder, typed HostDiagnostics and existing FakeRunner/ticket/result
fixtures. It starts only bounded standard-library test threads. Subprocess,
socket and Windows DLL execution are forbidden; runtime metadata is synthetic.
The bridge remains disabled with no original bridge worker or live process.
These are real-thread hook-placement tests, not production worker qualification.

| Placement | Tested result |
| --- | --- |
| Bundle constructed on admission thread; original controller poll called on a different test thread | `during` refuses to arm; caught original RuntimeError remains uncaptured and recording completeness becomes false. Original controller still holds its unknown/occupied state. Later valid lifecycle exit is accepted, but no diagnostic recovery success is invented. |
| Bundle constructed with failure/receipt scope on a worker thread; original `accept_result` invoked on the other thread | Original failure is recorded and an explicit same-owned retry runs; terminal lifecycle admission succeeds, but diagnostic admission is unmatched. Its receipt remains pending, binding retained; owner-thread Close retires it unresolved. Neither late completion nor diagnostic Close claims physical cleanup. |

Both threads join before test completion. The first records no fabricated error
or recovery. The second retains one original typed RuntimeError and only a
pending retry outcome. The control/negative cases in the existing binding suite
also exercise same-ticket recovery, immutable selected export, stale/foreign/
duplicate/unmatched results, explicit cancellation, recording loss and retirement.

**26 cases passed, one baseline guard case deselected** in the final scoped run.
The two new cases are included. Results are pinned in
[the receipt](patches/SUITE-08B-evaluation.json); counts from earlier runs are
not added. No production source changed and no direct wiring was admitted.

## Independent baseline failure, not suppressed

The initial combined run passed 26 and failed the existing
`test_no_qt_or_provider_imports` assertion. Running that existing module alone
reproduced the same failure (24 pass, one fail), proving it was not introduced
by these placement tests. A targeted import-name audit found exactly `core`,
`core.connected_version_observation` and `core.connected_version_projection`;
no PySide6, torch or onnxruntime module was found.

Source inspection identifies the path: the existing bridge imports
`manager.ollama_inventory`, which now imports the adopted pure version DTO and
projection modules. Those source contracts supply host-observation normalization,
not discovery or I/O. The old blanket prohibition on every `core` module is
stale relative to this adoption; it must not be silently treated as passed.
Initial, standalone baseline and audit XML failures are retained. The qualified
subset excludes this exact case, leaving its guard repair under SUITE-08B1 / QA-03.

## Decision, next actions and limits

Reject direct single-bundle startup wiring. The missing requirement for 08C is
an explicitly owned way to return the exact admitted result to the same
sequential diagnostic owner that captured the original failure, with bounded
ticket/session/generation and original retirement. No such producer integration
is proven by the disabled-worker fixture. Do not delete thread checks, move raw
exception strings to GUI, fabricate failures from reason codes, create a generic
event bus, or infer complete recording from terminal process state.

08C remains held until that bounded composition is admitted. 08B has completed
its explicit negative-evaluation branch; neither SUITE-08 nor producer/export
acceptance is Done. C3A and 07B application-probe restrictions are unchanged.

Next independent task: **SUITE-08B1**, align the diagnostic import-boundary
guards with the adopted, exact pure DTO dependency. Keep GUI/provider/heavy-core
imports forbidden and retain process/network/DLL execution guards. Inspect the
three matching historical assertions before choosing the owned finite delta;
do not broaden to arbitrary core imports or touch runtime behavior. Existing
untracked source/test baselines are not authority to commit another owner's
files wholesale; retain an exact patch artifact if needed for scoped integration.

Product fit: preserve authentic owned failure/recovery evidence and honest
reviewed exports without changing lifecycle authority, privacy or cleanup.
This is a test/evaluation checkpoint, not a runnable build or public release.
Source/dependency pins qualify the current checkout, including pre-existing
untracked owners; this local checkpoint does not certify a clean public export.
