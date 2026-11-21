# Original-worker diagnostic composition — SUITE-08C3

Plan complete, November 14, 2026. SUITE-08C2 proved the disconnected owner-return
relay; QA-03F repaired its independent pytest-bootstrap assertion. The remaining
08C producer requirement is original-worker lifetime integration. This plan
freezes that component experiment without enabling application recording.

## Current owner and smallest reuse path

`AsyncLifecycleBridge.__init__` starts its existing worker only for an admitted
mode. Fixture mode already takes an explicit controller factory. `_worker`
constructs the exact LifecycleController, processes existing WorkTickets, publishes
results and retires in its original finally block. `accept_result` already emits
typed LifecycleAdmission only after canonical validation. Reuse these boundaries;
do not introduce another thread, executor, event bus, logger or command format.

`compose_lifecycle_diagnostics` supplies owner-only bind/during/failure/admission/
retirement. `AdmissionRelay` supplies bounded return of admitted values to that
owner. The stock fake runner/controller and original bridge remain lifecycle
authority. A diagnostic callback cannot authorize a request, retry, cancel,
grant, original Close, process adoption or physical cleanup.

The missing seam is an explicit fixture-only composition: constructing the
capture on the actual bridge worker, binding its original operation there,
draining already-admitted results there, and retiring there before worker exit.
The current worker never calls that composition. Merely moving the disconnected
fixture onto another test thread would repeat08C2 and is rejected.

## Frozen implementation — SUITE-08C4

Owned new paths are `suite_core/diagnostic_worker_candidate.py` and
`tests/test_diagnostic_worker_candidate.py`. The only inherited runtime edit is
a finite reviewed patch to `suite_core/manager/async_lifecycle_bridge.py`.
Do not commit its whole pre-existing untracked/dirty source. Preserve preimage,
source/dependency pins and a reversible patch. Controller, binder, relay, Help,
application factories, profile setup and public manifests stay read-only.

Add one optional fixture-diagnostic factory argument, default None. Reject it
outside explicit fixture mode, including metadata/Ollama/disposable/native modes,
before calling it or starting a worker. Default construction must keep the same
factory signature, imports, I/O and lifecycle behavior. This is a private
experiment seam, not a production activation setting or public capability.

The original worker invokes the optional factory with its actual bridge ID.
The result is an exact typed worker-capture candidate, constructed on that worker
with an explicitly supplied existing HostDiagnostics and receipt provider.
Reuse the existing binder and relay; no new diagnostic store is created by the
candidate. Recorder creation/release belongs to the generated fixture owner.

The receipt provider executes only on that worker. It must supply an explicitly
admitted original receipt for the exact ticket. It is the fixture's place to
declare a reviewed same-owned recovery attempt through HostDiagnostics; neither
the candidate nor the bridge invents retries from errors or successive polls.
Reject invalid/foreign receipt association and retain incomplete diagnostics.

Only this explicit fixture path may pass the candidate's original failure
observer to a fixture controller factory accepting an optional failure_observer
keyword. Existing zero-argument factories must remain untouched in default mode.
The canonical controller still catches and reports its authentic error. Never
reconstruct an exception from WorkerResult.error or a reason/exit string.

Wrap only original dispatch/poll work with the existing bind/during context.
Diagnostic setup/receipt/observer failures withhold diagnostic completion and
must leave original controller execution, result, cancellation and cleanup intact.
If diagnostic construction fails, record an incomplete fixture-capture status;
the independently usable original controller factory still runs without capture.

Publish only the existing validated LifecycleAdmission into the relay, preserving
the original external observer and its exception-isolation behavior. No raw
errors, receipts or host objects cross the relay. Drain on the original worker
before ordinary queue waiting and after an owned operation, without adding
diagnostic envelopes to the command queue or changing WorkTicket ordering.

Retire on the original worker before its existing owner-exited/final-ack path.
Do not wait for the UI, extend worker life or add a thread to keep diagnostics
alive. A terminal admission arriving after retirement is refused and remains
diagnostic-incomplete; worker/process termination cannot become recovery proof.
Do not silently change stop, quiescent, observer or pending-result semantics.

## One final component evaluation

Use generated roots and the original fixture runner/controller with the actual
AsyncLifecycleBridge worker enabled. Keep process/socket/WinDLL guards active;
no QApplication, original app, Root/Reader, retained fixture, real library, model
or trainer. Source fixtures may use bounded standard-library test-thread joins.

Acceptance is finite:

1. Default None does not invoke capture, import its implementation or add I/O;
   legacy factory and original startup/shutdown behavior remain unchanged.
2. Unsupported modes refuse before capture/worker activity.
3. Capture construction, authentic failure, receipt association, drain and
   retirement demonstrably run on the same actual original-worker identity.
4. A deliberate same-owned retry returns the exact accepted DTO and correlation
   to that owner; existing confirmed recovery is preserved without an inferred
   retry or additional lifecycle action.
5. Foreign/stale/duplicate/non-admitted returns, invalid receipts and queue loss
   never create successful diagnostic recovery; recording loss stays visible.
6. Factory/receipt/diagnostic callback errors leave the original action/outcome
   and normal stop/final acknowledgement intact.
7. Close while work/result is pending and admission after worker retirement stay
   unresolved diagnostically; no orphan thread, UI wait or physical cleanup claim.
8. Original controller/binder/relay/Help bytes remain unchanged. Exact finite
   bridge patch and directly affected bridge regressions pass; no whole-suite
   rerun or packaged/native claim. Retain all failed evidence.

Prepare one change-to-check map, implement the connected experiment, then run one
final focused campaign. Only failed or fix-invalidated criteria repeat. A negative
composition result is valid if it retains the concrete failing boundary.

## Delivery and next action

08C3 closes only this planning deliverable. 08C4 is a private component candidate:
no binary/version/module ID/public export. A passing fixture experiment does not
enable recording, connect Help or certify real worker/process recovery. Future
08C production work still needs explicit owner capture admission and the existing
immutable Preview/select/verified ZIP route, followed by actual host qualification
and signed Suite Manager delivery. It must not expose this fixture-only seam as
an end-user switch.

Single primary owner; preserve all unrelated dirty work. Next action is08C4
implementation/evaluation on the frozen three-path scope. C3A and existing
application/private-data restrictions remain intact; no user testing gate is added.
