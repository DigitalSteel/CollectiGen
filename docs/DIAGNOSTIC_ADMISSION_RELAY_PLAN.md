# Same-owner diagnostic admission relay — SUITE-08C1

Planning deliverable complete, November 14, 2026. This addresses the specific
worker/result ownership mismatch found by SUITE-08B. It does not activate
diagnostics, qualify producer integration, or reopen Reader/C3A trials.

## Reuse decision and demonstrated gap

The current `AsyncLifecycleBridge` already uses bounded standard-library queues,
an original worker, exact WorkTickets and validated LifecycleAdmission values.
`accept_result` emits an admission observer only after its actual association,
session, freshness and positive-observation checks. Its observer exceptions do
not change the canonical result. The worker waits on its existing command queue
with a bounded timeout and retires through its original finally block.

The existing `compose_lifecycle_diagnostics` binds a host and its receipts to the
constructing thread. Its `during`, authentic caught-error observer, admitted
outcome and retirement must all stay on that thread. SUITE-08B demonstrates that
calling one hook bundle directly on the worker and admission threads loses either
failure capture or outcome association. Removing that guard is rejected.

The smallest missing component is transport of an already-admitted, content-free
LifecycleAdmission back to the diagnostic owner. Reuse `queue.Queue(maxsize=32)`,
nonblocking publication and explicit owner-thread draining. No event bus, new
executor, logger, exporter, GUI dependency or production thread is needed.
The linked receipt pins the exact inspected sources; no installed data was read.

## Frozen disconnected experiment — SUITE-08C2

Implement only a pure adapter in
`suite_core/diagnostic_admission_relay.py` and focused tests in
`tests/test_diagnostic_admission_relay.py`. Existing bridge/controller/binder
files remain read-only. No application factory or production composition changes.

Create the relay on the same bounded synthetic worker that constructs the
existing binder. An explicit enabled construction returns a publication endpoint
and owner-drain/retire operations. Disabled construction provides no recording
callbacks or diagnostic I/O. Publication may run on the admission thread; it
accepts exact LifecycleAdmission values only and does not invoke a host/binder.
Owner drain forwards accepted values to the existing admission observer.

The existing binder remains the sole ticket/session/generation/operation
association and receipt authority. The relay cannot create an operation, infer
failure from an error string, reconstruct exceptions, retry lifecycle work or
turn a cancelled/stale/unmatched outcome into recovery. Raw exceptions and
opaque host/receipt objects never enter the cross-thread queue.

Publication must not wait for queue space. Full, closed or invalid publication
is refused and visible in bounded relay status. Saturation makes the capture
incomplete: the owning drain withholds further successful diagnostic completion
and retires pending associations unresolved through the original binder. Never
evict an older admission silently or advertise complete recording after loss.
Wrong-thread drain/retirement must not call the binder. Callback failures cannot
escape into original lifecycle admission or change its result.

Close remains explicit on the diagnostic owner. It discards/retire-records pending
diagnostic association without asserting physical cleanup or permitting Close of
original work. Post-close publication cannot reopen the relay. All synthetic
threads must join within bounded test deadlines; no fallback process termination.

## One final component evaluation

Reuse the original owner-placement fixtures, typed fake runner/controller,
generated diagnostic root and process/socket/WinDLL exclusion guards. Exercise:

1. Default-off behavior: no recorder work, callback or application dependency.
2. Two-thread original caught poll failure, exact admitted retry returned to the
   owner, and existing same-scope confirmed outcome; original action unchanged.
3. Wrong-thread drain/retire refused before any host callback.
4. Stale, duplicate, foreign session/generation and unmatched results preserve
   the existing binder refusals and never create successful recovery.
5. Queue saturation, bounded counters and sticky incomplete capture; no eviction
   or unbounded wait, and pending association retired unresolved.
6. Sender/receiver callback errors preserve original lifecycle return values.
7. Explicit close, pending result and post-close publication cannot repopulate
   state or claim process exit; all test threads settle normally.
8. Source/import and execution guards retain no Qt/provider/native/process/socket
   dependency; original controller, bridge and binder bytes remain unchanged.

Run the new component cases and directly affected existing owner/binding cases
once after implementation. Fix only failed frozen criteria. Record their exact
source identities, actual threads/callbacks and retained failures. A negative
result is a valid evaluation outcome with its concrete blocker.

## Production seam remains a separate boundary

Even a passing disconnected relay does not admit SUITE-08C producer activation.
Actual integration must bind an explicit default-off capture to the original
worker and route only the already-validated observer result back to that worker.
Its drain points must precede ordinary waiting and follow owned operations without
changing command ordering. Do not mix new envelope types into the existing
command queue or create a second worker merely to keep diagnostics alive.

There is a concrete shutdown race: the original worker can exit before the UI
admits its last result. Such an admission stays diagnostic-incomplete; do not
delay/extend original ownership or claim recovery from worker termination.
Production retirement must run on the original diagnostic owner before it exits.
These points require separate actual-worker evidence before activation. Existing
Help immutable Preview/member selection/verified ZIP export remains unchanged.

## Delivery and handoff

SUITE-08C1 is planning only. SUITE-08C2 is a private disconnected component
experiment; neither manufactures a binary, bumps a version or creates a module
ID. If its result supports future production integration, that integration ships
through the existing Suite Manager package after its own frozen criteria and
approved signed delivery. No public export of the private experiment is implied.

Single primary owner; no delegation or other-chat messaging. Shared dirty work,
retained fixtures, Local Only, original worker/recovery and sharing authority are
preserved. Next bounded action is SUITE-08C2, not another C3A plan or app probe.
