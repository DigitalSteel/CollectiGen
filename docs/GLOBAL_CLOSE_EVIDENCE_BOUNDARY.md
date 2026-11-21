# FLOW-04B1R2B2QO global Close evidence boundary

2026-10-29 UTC; source base `452c6be5`; source/component evaluation only.
Product fit: preserve physical operation and recovery ownership during shutdown
without promoting mock coverage into native execution or stalling independent work.

## Existing owner path and reused checks

`TagManagerWindow.closeEvent` first resolves existing Training/generation drafts
and Knowledge/Setup choices, then asks active page-owned work to drain and ignores
Close while those owners remain active. Its final gate invokes
`state.shutdown_background_jobs(wait=True, timeout=2.0)`. A false result keeps the
window open with a Close-needs-attention warning; success reaches the base close.

`AppState.shutdown_background_jobs` stops the derived coordinator, asks jobs to
shut down, gates runtime waiting on job drain, and calls metadata reader shutdown
only for a waiting close after jobs drain. The reader path is forced owned-reader
shutdown; this source description is not execution or first-write safety evidence.

The existing four-case
`tests/test_setup_polish.py::test_app_state_shutdown_routes_to_shared_background_coordinator`
is the smallest stock check for that aggregation boundary. All four cases pass
in 1.05s. They use Mock jobs/runtimes and patch metadata shutdown: wait/timeout
forwarding, runtime wait gating, reader invocation gating and false propagation
are verified. No AppState constructor, root window, reader process or production
profile is created by these selected test bodies. No new aggregator or harness
was needed. The planner maps the large test module to shell-ui; only the exact
four cases resolve this bounded uncertainty, not the conservative whole module.

Existing reader-lifecycle tests cover their own injected process fixtures.
The existing root-final-close test constructs a synthetic root but replaces
shutdown_background_jobs with a successful Mock. It was inspected, not run here.
QD's three read/preference coordinator cases were not repeated. Neither the
patched root test nor the four aggregation cases establish real child-editor,
page/job/reader lifetime, Qt result delivery or application-wide owner acceptance.

## Hold and independent continuation

Q's global owner shutdown remains unqualified. Full original root/reader execution
would cross the user's explicit no-additional-probe/Root/Reader-trial boundary;
this evaluation does not lift it or create another trial/planning child for C3A.
Component evidence cannot replace the missing real owner-lifetime result. QN's
unassisted/native focus restoration and actual visual recognition also stay open.
No new source defect is established by the bounded inspection/checks.

The broader queue was rechecked: FLOW-01B1S remains held on its retained native
shell failure; FLOW-02 needs the exact FLOW-01 dataset/config boundary; SUITE-07B
has completed component coverage but visible no-probe qualification is held;
SUITE-08C needs its same-owner relay; SUITE-10B needs immutable source/actor
admission; SUITE-11's planning disposition is already complete. PLAN-01 remains
authorized on-demand decomposition and has no technical dependency on closing
these native criteria. Its scheduling preference must not become a global stop.

Next: PLAN-01 chooses exactly one dependency-safe unfinished parent from the
canonical coverage table, reconciles current full criteria and owned evidence,
then freezes only its next connected executable child. Do not reopen every parent,
run the final QA-02 gate early, or repeat Q's settled mock checks. Unknown source
ownership or true prerequisites are retained explicitly in that selection.

No application code, installation, version, deployment/export/public push or CI
qualification changed. QO is complete only as this source/component boundary
deliverable. Q stays partial. No visual review is claimed from source inspection.
C3A, retained fixtures, Root/Reader/probes, Local Only and shared caches stayed
untouched. Codex is up_to_date 26.1023.51421/build22530; no competing active
CollectiGen owner was found.
