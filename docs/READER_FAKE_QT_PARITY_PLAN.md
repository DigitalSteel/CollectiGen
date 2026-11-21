# Reader fake-Qt fixture parity — SUITE-06U2D

Planning deliverable, 2026-10-27. Implementation belongs to SUITE-06U2D1.

## Evidence and ownership

Use public source `533a43bf74a1201b052e93b2fbc09414fb7d97c9` in
`.tmp/suite06-floor-f-20261026-2305/public-base`, branch
`codex/reader-host-identity-20261026`. Preserve the divergent private runtime.
One primary owner; no competing active owner was observed. Codex update check
reports up to date, version 26.1021.31345/build 21828.

The retained U2B1 `final-results.xml` has 24 setup errors, all in
`suite_core/tests/test_encyclopedia_hosted_examples_candidate.py`. Its imported
`browser` fixture comes from `test_encyclopedia_media_examples_candidate.py`.
That fixture's fake QtWidgets omits QFrame, while the accepted browser imports
and constructs it. The separate retained probe reproduced the same ImportError
against unchanged da78b017; that reproduction is not a product pass. Fresh static
inspection confirms the same import mismatch at 533a43b. No application check
was rerun for this plan; the 24 cases remain blocked.

Existing evidence and exact pins are linked by
`patches/SUITE-06U2D-plan.json`, `patches/SUITE-06U2B1-result.json` and
`patches/SUITE-06U2B2-result.json`. B2's 48 real-Qt/synthetic source checks and
source UI receipt do not qualify these fake-hosted cases or a Windows binary.

## Reuse and exact gaps

Retain the existing Control, Signal, Model, Index and monkeypatch-based module
substitution. The fake tests exercise example delivery, library scope, cancellation
and stale-result rejection; real Qt and visual geometry belong to the existing
source UI tests. No new generic widget emulator or application abstraction is
needed. `ui_cards.card_style` only styles and sets size policy; importing its
whole module would pull additional real-Qt types into this pure-component fixture.

The following are static protocol gaps, beyond the observed first ImportError.
They are not claims of additional executed failures:

| Browser use | Minimal fixture response |
| --- | --- |
| QFrame and Qt.AlignLeft | Declare the existing Control-compatible frame and alignment constant. |
| sizePolicy(), Minimum, setVerticalPolicy | Supply a small policy value with explicit getter/setter behavior; retain existing two-argument setSizePolicy calls. |
| CommandBar.visible_limits | Give each fake command bar its own dictionary; preserve ordinary Home policy save/restore. |
| centralWidget(), layout(), parentWidget(), setParent() | Retain exact object relationships used by the constructor and feedback movement. |
| Layout add/remove/insert/indexOf | Track ordered widget membership and reparent to the layout's owning widget; do not invent geometry. Distinguish Layout from ordinary Control. |
| hide/show/setVisible/isHidden | Preserve explicit hidden state when the original widgets move. Do not substitute inherited visibility for explicit hidden state. |
| ui_cards.card_style | Substitute a fixture-local presentation-only callable through the same monkeypatch module boundary; never import native Qt to satisfy the fake. |

Keep existing signal emission, item/model behavior, example jobs and publication
logic intact. Do not broaden the fallback into an arbitrary callable/value for
every unknown attribute; explicit missing protocols should remain diagnosable.
New parent/layout/visibility operations must not manufacture business signals.
Module substitutions must restore through monkeypatch teardown, including when
real Qt modules were loaded before the fake tests. No global environment changes.

## SUITE-06U2D1 frozen implementation boundary

Own only public
`suite_core/tests/test_encyclopedia_media_examples_candidate.py`: its existing
Control/browser fixture and narrowly useful fixture-protocol assertions. The
hosted-example consumer is read-only unless a separate demonstrated test-only
need is recorded. Browser, catalog host, native services, models, jobs, providers,
example acceptance and existing business assertions remain unchanged.

Implement the smallest explicit protocol additions above. Add a bounded check
that the real browser constructor and immutable delivery can use the fake's
first-run/loaded parent, hidden-state and command-limit protocol, with independent
per-instance state. This is component-fixture evidence, not visual acceptance.
Do not skip, xfail, remove or relax existing scope/staleness/cancellation assertions
to clear setup. Do not fake successful business delivery or bypass native imports
by swallowing ImportError. If parity exposes a genuine application failure, retain
it and register a separately owned finding before any runtime patch.

## Checks and acceptance

Preview the actual test-only path with `tools/test_suites.py plan`. Use the project
interpreter from the public checkout and a process-scoped writable workspace
TEMP/TMP and pytest base directory. Keep test paths within that checkout so pytest
does not infer the private root, as the retained U2B1 mixed-root attempt did.

Run these two modules sequentially in one bounded pure-component invocation:

1. `suite_core/tests/test_encyclopedia_media_examples_candidate.py`
2. `suite_core/tests/test_encyclopedia_hosted_examples_candidate.py`

Both must collect and pass their current parameterized cases, including all 24
previously blocked hosted cases. Retain exact source/test hashes, XML and failed
attempts; report distinct cases, not sums of overlapping retries. Confirm fake
Qt controls remain fake and no QApplication, native window, catalog, thumbnail,
live library or Local Only data is created/read by this fixture. Inspect module
substitution and teardown, and preserve real business assertions.

Reuse B2 real-Qt UI evidence only when its production and UI-test pins still match.
A test-double-only change needs no new screenshot pass or binary build. If a real
Qt smoke is needed to resolve a demonstrated module-restoration uncertainty, run
the existing narrow first-database source case in a separate process; do not mix
fake Qt with live native widgets. Any application/layout change leaves this child
and triggers its owning scope and applicable visual checks.

After self-review and scoped diff checks, commit/push only the test fixture patch
to the verified public branch, check applicable CI, and reconcile this private
roadmap/evidence separately. No runtime deployment, version bump, release or
package qualification is implied. Retain baseline fixture bytes and the source
commit for scoped recovery before editing; never revert another owner's changes.

## Product fit and next action

Restoring the existing component harness makes Reader example regressions visible
again while preserving canonical UI, data, privacy and recovery ownership. This
plan changed documentation only; no tests, Qt inspection, download, build or public
push occurred. Next is D1's test-only implementation on the pinned public baseline.
Loaded-empty hierarchy remains U2C; historical native saved/recovery/schema7 and
Windows package gates remain open.


## D1 result — 2026-10-27

The frozen one-file implementation is pushed/read back as
`1e16e2437a908175b5ab2d74b957865105cd85ab`. Both frozen modules pass51 distinct
cases, including all24 previously blocked hosted cases. There are no skips or
xfails. AST comparison confirms all13 original test-function bodies and the
Signal/Model/Index/Provider helpers are unchanged. Explicit parent/layout/hidden
state and policy protocols preserve the source constructor's required shape;
the presentation-only style import remains fake. New checks exercise first/loaded
ownership and exact restoration of absent/preloaded module entries.

The first run passed48 existing cases but exposed an assumption in the added
protocol check: hostless immutable delivery precedes the host's next render sync.
The new check now explicitly invokes that component render boundary; application
code and original assertions were untouched. Later50/51-case passes overlap and
are not added. Failed evidence and exact pre-edit fixture bytes remain retained.

All B2 production/UI source pins still match, so its source evidence is reused.
This test-only patch ran no native widgets, runtime deployment, version change,
package build or new visual acceptance. GitHub reported no registered CI for the
commit. Result, pins and scoped patch are under patches/SUITE-06U2D1-* and
.tmp/suite06u2d1-20261027. The24 setup blockers are resolved at this source identity;
native binary/package qualification remains separate. Next is U2C planning.
