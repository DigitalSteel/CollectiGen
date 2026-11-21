# doc-02-completion-007 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="doc-02-history"></a>
<!-- collectigen-history:start roadmap_task:DOC-02 -->
- [x] **DOC-02 — Compact live project documentation through indexed, verified archives.** Implement [the governed archival procedure](DOCUMENTATION_ARCHIVAL.md): audit and manifest tooling with stable-ID routing, stale guards, deterministic dry-run/apply, verified read-back, and rollback must pass synthetic fixtures before any content moves. Then migrate only bounded reviewed cohorts while compact live stubs retain current status, priority, dependencies, active acceptance criteria, and full-history links. Validate IDs, hashes, links, semantic retention, privacy, and exact recovery for every cohort. `DOC-02` did not block resolved `BUG-136`/`BUG-137` and does not block the planned Ingest test; begin its tooling-only slice after that manual workflow checkpoint has a stable diff. **Recommended reasoning effort: High**, because this changes the project's only planning source of truth and its history-routing tools.

  The 2026-08-28 tooling-only milestone establishes the empty versioned
  manifest, deterministic read-only inventory, exact-byte payload routing,
  explicit semantic-retention review, frozen source signatures, safe path and
  collision checks, transactional extract/manifest/live apply, verified
  read-back, and stale-safe exact rollback. Routine roadmap slices remain live-
  only while explicit `--full-history` follows a validated manifest payload;
  the bug-status gate validates resolved stubs, archive hashes, and reopened
  placement. Synthetic LF/CRLF and Unicode fixtures cover duplicate/missing
  IDs, missing targets, wrong hashes, invalid statuses, retained active
  criteria, deterministic reruns, stale sources, interrupted writes, and exact
  restoration. No live roadmap, bug, changelog, or contract record moved in
  this milestone.

  The 2026-08-28 first content pilot archives the exact 2,034-byte `BUG-100`
  resolved record in `docs/history/bugs/resolved-bugs-pilot-001.md`. The compact
  live stub retains the stable ID, disposition, explicit resolved status, and
  current-checkout archive route. Manifest hash/read-back, backlog status,
  link/topology, and semantic-retention checks pass. An actual rollback restored
  the frozen source and manifest hashes and removed the archive target; an
  identical reapply reproduced all planned output hashes. `DOC-02` remains
  unchecked; the next bounded milestone is another reviewed, status-complete,
  low-reference resolved-bug cohort. Legacy records without explicit status and
  higher-risk recovery or authority semantics remain excluded until separately
  reconciled.

  The next 2026-08-28 bounded cohort archives the exact 1,653-byte `BUG-131`
  record in `docs/history/bugs/resolved-bugs-low-reference-002.md`. Its live stub
  retains the complete bug-specific Expected and Resolution text, the `KM-03` /
  `LIB-01` named-library owner, resolved status, and current-checkout route; the
  live `KM-03` roadmap section independently retains the same current behavior.
  Apply, audit, read-back, exact rollback, and identical reapply match the frozen
  plan hashes. `BUG-116`, `BUG-119`, `BUG-120`, `BUG-121`, and other records with
  active release, recovery, authority, or unchecked-contract semantics remain
  excluded pending explicit retained-stub reconciliation. `DOC-02` remains
  unchecked for additional bounded bug cohorts and later roadmap, changelog,
  and contract compaction.

  A third 2026-08-28 cohort archives the exact `BUG-142`, `BUG-149`, and
  `BUG-150` records—5,887 payload bytes total—in
  `docs/history/bugs/resolved-bugs-ux-003.md`. All 41 Expected, Resolution,
  Roadmap owner, and Status lines remain verbatim in the live backlog, including
  the ongoing `UX-01` / `PERF-03`, supported-1080p, close-window recovery, and
  accessibility boundaries. Only dated context, observed pre-fix behavior, and
  completed verification evidence moved. The five-entry manifest, exact
  payload read-back, atomic three-record rollback, and deterministic reapply all
  match the frozen hashes. `DOC-02` remains unchecked for additional reviewed
  bug cohorts and subsequent document-class stages.

  The final 2026-08-28 wrap-up normalizes explicit resolved status across all
  152 backlog records; archives 8 reviewed bugs, 40 completed roadmap tasks,
  and 142 released changelog sections through 0.81; and keeps current or
  semantically coupled records live. Every content cohort passed deterministic
  planning, apply, exact rollback, and identical reapply. Strict status,
  manifest payload, current/full-history lookup, link/topology, privacy,
  semantic-retention, and documentation regression gates pass. The staged
  contract/README deduplication review found no superseded passage with a safe
  current replacement, so those authoritative documents remain live rather
  than being moved to satisfy a size target.


<!-- collectigen-history:end roadmap_task:DOC-02 -->

