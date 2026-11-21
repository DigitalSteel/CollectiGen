# One lifecycle failure to reviewed export — SUITE-08A

Plan complete, 2026-10-27. SUITE-08 is independent of C3A and the held SUITE-07B
application-probe gates. The next outcome uses the existing lifecycle producer,
typed diagnostic recorder and Help review/export; no new runner or upload path.
No application, worker, probe, Root/Reader, retained fixture or external service
was started or inspected for this plan.

## Current-source reconciliation

| Existing owner | Reuse and current limit |
| --- | --- |
| `suite_core/manager/lifecycle_controller.py::LifecycleController` | Optional `failure_observer` reports caught original errors. Lifecycle actions, cleanup and admission remain original authority; do not patch the old hook candidate again. |
| `suite_core/manager/async_lifecycle_bridge.py::AsyncLifecycleBridge` | Optional `admission_observer` follows existing admitted result/facade updates. Its `_worker` owns controller execution, while result admission occurs outside that worker. Stock queues and WorkTicket/session/generation remain the association authority. |
| `suite_core/diagnostic_lifecycle_binding.py::compose_lifecycle_diagnostics` | Explicit default-off sequential hooks; exact tickets/receipts, `during`, retirement and bounded counters already exist. `live()` requires the constructing thread. No scheduling or cross-thread guarantee. |
| `suite_core/diagnostic_host_candidate.py::HostDiagnostics` | Existing typed operation/failure/recovery receipts. Opaque ownership stays bounded in memory; errors must not be reconstructed from reason strings or exit codes. |
| `suite_core/manager/diagnostic_help_provider.py::ManagerDiagnosticsService` | Existing Help Preview worker reads an explicit root with recording false; Export uses the issued immutable preview and selected members. It does not capture lifecycle errors. |
| `suite_core/manager/__main__.py::create_default_diagnostics_provider` and `window.create_window` | Ordinary Help composition is present and inert until explicit user actions. Normal entry does not call the lifecycle diagnostic binder. No production producer-to-recorder activation is established. |

Inspected `tests/test_diagnostic_lifecycle_binding.py`: its connected fixture
uses original hooks/controller but explicitly asserts the bridge is disabled and
has no worker thread. It inserts test-only pending ticket association and drives
signals sequentially. That is useful component proof, not qualification of the
actual split worker/result-admission threading boundary. Historical landing
documents are retained as context; current source pins govern this plan.

**New discriminating gap:** simply installing one hook bundle in normal Manager
startup cannot be assumed correct: its owner-thread guard and the actual bridge
worker/result boundaries differ. Do not remove the thread guard or infer that
recording is complete from a source test's passing serial callback sequence.

## Frozen outcome, authority and scope

One explicitly opted-in, owned lifecycle **poll failure**, followed by a same
owned observation retry, must preserve the caught original typed failure and
confirmed recovery. Existing Help Preview must show the bounded content-free
record; explicit member selection and a new destination export the exact reviewed
bytes. Decline/cancel exports nothing. No automatic upload or implicit retry.

Runtime recording remains default-off, with no startup diagnostics I/O. The
future integration must require an explicit existing-owner capture admission,
bounded to one scope and root. Help review alone does not authorize recording,
and arbitrary incoming descriptors cannot create session/correlation authority.
No private logs, user image data, prompts, model activity, catalog transaction,
download or retained C3A fixture is part of the failure sample.

Single coordinator; source inspection only in 08A. New planning document, receipt
and SUITE-08 roadmap hunks are the owned writes. Existing dirty source/helper
files remain untouched. Current other roadmap chat is not actively implementing;
no messages were sent. SUITE-03 is complete; unavailable native UI is not a
dependency of this planning or the next pure composition decision.

## Bounded children and checks

**SUITE-08B — Evaluate exact worker/result diagnostic ownership (component).**
Before normal-entry wiring, use current bridge/controller/binder/host test
fixtures to decide one valid placement of failure capture, ticket association
and admitted recovery across the actual owner-thread boundary. Reuse stock
Thread/queue test seams if necessary; no QApplication, process launch, probe,
live-log read or production activation. Preserve authentic caught errors.

Done when one finite report records: same-ticket/current-generation failure and
admitted completion; wrong-thread, stale, duplicate, unmatched and cancellation
branches; binding retirement/incomplete-recording status; unchanged lifecycle
action, outcome and cleanup. Choose an evidenced supported composition or an
exact blocker. Do not implement a generic event bus, replacement executor or
remove ownership guards to pass. Review existing pure tests before adding cases.

**SUITE-08C — Connect the admitted producer to existing reviewed Help export.**
Depends on 08B's placement decision, not C3A. Only after that decision, freeze
exact owned source paths and implement the smallest missing explicit composition
seam. Preserve the original controller/bridge and default-off startup. Add no
new logger/exporter or global enablement. An independent UI/workflow gap must
receive its own acceptance boundary before coding.

Required coverage: disabled/default construction causes no capture/read/write;
one explicit owned failure and confirmed same-scope recovery; stale/foreign/
unconfirmed outcome never becomes success; observer errors cannot change original
action/outcome; Close retires both original work and diagnostic ownership;
Preview/selection use safe immutable fields; later records do not mutate a frozen
preview; exact-member/hash ZIP readback and no-clobber destination refusal;
cancel/refusal writes nothing and no upload occurs. Use existing `write_verified_zip`.

Focused owners: `tests/test_diagnostic_patched_lifecycle.py`,
`test_diagnostic_bridge_signal.py`, `test_diagnostic_lifecycle_binding.py`,
`test_diagnostic_lifecycle_handoff.py`, `test_diagnostic_review_candidate.py` and
`test_diagnostic_manager_help_candidate.py`. Preview exact paths before coding;
reuse valid unchanged evidence instead of replaying every suite. Visible Help
review, delayed progress, error/cancel/export return, light/dark 1080p and ordinary
Close require the existing UI journey/review gate when that execution is allowed.
Component export success does not close native or packaged acceptance.

## Plan evaluation and next action

08A exits with current source pins, one producer-to-export outcome, a demonstrated
thread-ownership applicability gap, two dependent bounded children and exact
failure/privacy/export criteria. No app tests are warranted for this planning
change. Documentation audit, source identity/syntax, roadmap/dependency review
and owned diff checks are the proportional verification. SUITE-08 remains open.

Next independent step: 08B's finite component ownership evaluation. C3A and
SUITE-07B's held application probes remain blocked without freezing this work.
Product fit: useful support evidence from actual owned lifecycle outcomes,
through existing content-free review/export, preserving user sharing decisions,
original work authority, privacy and recovery.
