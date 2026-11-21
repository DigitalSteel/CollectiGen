# SUITE-08B1 diagnostic import guard alignment

Completed 2026-10-27 against base e32b1f77. This test-only correction preserves
diagnostic isolation while recognizing the already adopted pure version DTOs.
It reuses existing lifecycle/bridge tests and preserves execution, data and
recovery authority. No product behavior or visible UI changed.

The exact allowed core names are `core`, `core.connected_version_observation`
and `core.connected_version_projection`. All other core-prefixed names and
PySide6, torch and onnxruntime prefixes remain denied. The helper examines names
without importing them. Eleven rejection cases cover heavy modules, nested
names and deceptively similar names; one positive case admits the exact set.
Existing subprocess, socket, DLL and worker-start exclusions remain unchanged.

The initial three-module run retained 45 passes, three obsolete blanket-core
assertion failures and 24 bridge candidate setup errors. After the three finite
assertion changes and new policy checks, the five-module run retained 62 passes,
zero assertion failures and the same 24 setup errors. A precisely deselected
qualified subset passed 62 tests, including both real-thread owner-placement
cases. The full run is **not passing**: its errors require a separate source-pin
admission review. There was no retry of unchanged failed expectations.

The bridge candidate expects SHA-256
`bb13562c968d475aec24610f3eab3cefd5986b7f7bb95948202a078c2cafdfa4`;
the current bridge is
`1fae0bd8419cf8fa6735b7546dfb361cf3e89b085081e753f009b8be6b5246c4`.
SUITE-08B2 owns comparison of those sources and adoption evidence before any
pin replacement. This item does not qualify those 24 tests or producer wiring.

The three historical test files were already untracked. Their exact preimages,
postimages and tiny deltas are pinned in the result receipt and
[patch artifact](patches/SUITE-08B1-import-guards.patch). Whole historical files
are deliberately excluded from the commit. This is current-checkout component
evidence plus a finite integration patch, not a standalone public test release.
No public push or deployment occurred.

Evidence lives in `.tmp/suite08b1-import-guards-20261027`: baseline.xml,
after.xml, qualified.xml, scoped planner output and navigation comparison.
Failed evidence is retained. The result receipt pins tested source/dependencies.
No QApplication, application/probe, network/DLL execution or retained-fixture
operation occurred. C3A and its native fixtures remain held; 08C needs a separately
admitted same-owner result relay. Next independent action: SUITE-08B2 source-pin
comparison, then SUITE-09 acquisition evidence planning when dependency-safe.
