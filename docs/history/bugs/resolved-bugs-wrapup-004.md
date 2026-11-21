# resolved-bugs-wrapup-004 documentation history

Archived 2026-08-28. Payloads below preserve their reviewed source bytes exactly; the live documents remain authoritative for current status and scope.

<a id="bug-130-history"></a>
<!-- collectigen-history:start bug:BUG-130 -->
### BUG-130 — Category Base audit omitted an approved merged-name alias

- **Reported:** 2026-08-24 during `KM-03` report-first alias and duplicate
  audit slice (3)
- **Area:** Developer default-Knowledge audit, effective alias authority, and
  Category Base candidate reporting
- **Severity:** Low; application lookup and saved authority were correct, but
  the developer report omitted one valid review candidate.
- **Observed:** `tools/audit_default_knowledge.py` built Category Base exact-
  alias matches from the reviewed pre-lifecycle alias source embedded in its
  effective Tag payload. That source deliberately excludes approved merge-
  donor lookup aliases, so **See-Through Clothing** did not report its exact
  `see-through clothes` candidate even though the live canonical relationship
  graph resolves that name unambiguously.
- **Expected:** Report against the same complete canonical Other Name authority
  used by application lookup. A merged donor name may supply exact candidate
  evidence, but it remains review-only and cannot silently create a Category
  Base, merge another identity, or modify Image Knowledge.
- **Resolution:** The report publishes canonical alias authority before all
  identity and Category Base analysis. It now accounts for 13,967 canonical
  names, 21,069 effective aliases, 35,036 unique normalized identities with no
  collision or missing live owner, and all 139 deliberate duplicate-review
  dispositions. The Category Base inventory consequently includes the omitted
  exact alias candidate and rises from 38 to 39 rows, with no writes.
- **Roadmap ID:** `KM-03`, retaining completed `KM-04` canonical authority
- **Verification:** Focused distribution and masked alias/canonical collision
  regressions pass; the complete effective-vocabulary and relationship-
  authority gates remain clean.
- **Status:** Resolved
- **Checkpoint:** Authorized local `KM-03` audit milestone.


<!-- collectigen-history:end bug:BUG-130 -->

<a id="bug-135-history"></a>
<!-- collectigen-history:start bug:BUG-135 -->
### BUG-135 — Default Knowledge audit crashes while printing Unicode evidence on Windows

- **Reported:** 2026-08-25 while validating the `KM-03` Modifier Role discovery
  handoff in a Windows terminal.
- **Area:** Report-only default Knowledge audit, Windows console output
- **Severity:** Medium; the complete audit runs without changing authority, but
  its ordinary detailed CLI report terminates before all evidence is printed.
- **Observed:** `tools/audit_default_knowledge.py --details 2` completed the
  13,967-Tag aggregate and began printing detail groups, then raised
  `UnicodeEncodeError` when a reviewed before/after string contained `→` and
  stdout used CP1252.
- **Expected:** The report prints its full Unicode evidence deterministically in
  a Windows terminal without changing Tags, relationships, or other authority.
- **Resolution:** The CLI configures stdout and stderr for UTF-8 before parsing
  or printing. The regression forces `PYTHONIOENCODING=cp1252`, requests a
  non-empty detail row, verifies the Unicode arrow round trip, and retains the
  report-only byte-preservation gate.
- **Status:** Resolved
- **Roadmap owner:** `KM-03`
- **Verification:** The focused subprocess regression passes with the forced
  CP1252 environment; the same shipped audit reports 57 exact legacy modifier
  matches and 25 review-required Modifier Role candidates without a console
  encoding failure.
- **Checkpoint:** Included in the next authorized `KM-03` local milestone
  commit.


<!-- collectigen-history:end bug:BUG-135 -->

<a id="bug-140-history"></a>
<!-- collectigen-history:start bug:BUG-140 -->
### BUG-140 — Threaded startup suppresses Guided Setup on a genuinely new profile

- **Reported:** 2026-08-27 during the first external-machine alpha launch.
- **Area:** Portable first launch, clean-profile detection, application-state
  construction, and Guided Setup.
- **Severity:** High; the main window opens, but a new user is dropped on the
  Dashboard without choosing required locations or first-run preferences.
- **Status:** Resolved
- **Observed:** `TagManagerWindow` evaluated `is_genuinely_new_profile()` only
  after migrations and the background `AppState` build. Those startup stages
  legitimately create migration, Tag, Category, and other application-owned
  files under `data/user`, so the later test no longer saw a clean profile and
  did not schedule Guided Setup.
- **Expected:** Capture the clean-profile decision before any startup stage can
  create profile files, pass that immutable decision into the main window, and
  automatically open the resumable checklist only for a genuinely new or
  already-in-progress profile. Completed, skipped, and upgraded profiles must
  not be mistaken for first run.
- **Resolution:** The startup shell now captures the decision before migration,
  default synchronization, or `AppState` construction and passes it explicitly
  to the main window. The existing durable onboarding status still owns resume,
  skip, completion, and upgrade behavior.
- **Roadmap owner:** Completed `ONB-01`, preserving the `PERF-03` threaded
  startup boundary.
- **Verification:** The startup subprocess creates an ordinary profile file
  during background state construction and still proves that the window
  receives the earlier `True` decision. All focused onboarding regressions
  pass.


<!-- collectigen-history:end bug:BUG-140 -->

