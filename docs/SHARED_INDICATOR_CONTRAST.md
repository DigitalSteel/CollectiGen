# BUG-325 — Shared indicator source fix

The user authorized bounded source-only indicator work after the exact ownership
reconciliation. The unrelated activeFilter rule remains unadopted and every
working theme CRLF byte outside the owned hunks is preserved. BUG-325 is fixed
at the generated source-component level; installed/native/DPI/AT and independent
novice verification remain open. Its backlog stays Fixed — awaiting verification.

## Implementation and stock-tool reuse

Reuse Qt's documented QSS indicator subcontrols and palette roles. Light, dark
and midnight now have explicit hollow borders, checked fill/check marks,
partial-state bars, radio dots, focus accent/dashed borders and disabled dashed
borders. Shape and mark distinguish state rather than color alone. System theme
retains native rendering, including its existing platform high-contrast path.
Checkbox/card dimensions, report labels/counts, keyboard behavior and scope
writers are unchanged. No new widget, controller, palette engine or runtime I/O.

Qt's examples require application image resources. There is no existing project
indicator asset set and the installed Qt common-style resource inventory is empty.
The smallest gap is six tiny SVG glyphs embedded by installed pyside6-rcc into
indicator_resources.py. The reproducible source generator is retained; application
imports only the generated Qt resource module, never the generator or a compiler.
The first build attempt used an unavailable sandbox temporary directory. It was
corrected to explicit project .tmp inputs before final validation, without any
dependency install/download or application test retry.

Reference: [Qt QSS examples](https://doc.qt.io/qt-6.8/stylesheet-examples.html#customizing-qcheckbox).
Three exact public-source allowlist rows include the resource module, generator
and test. Unrelated dirty manifest hunks are preserved. The untracked frozen
Manager build manifest is not adopted or refreshed; installed artifact/export/
runtime recovery qualification remains a separate release-owner gate.

## Single final phase and visual review

All six cases pass first run: light/dark/midnight generated state matrices,
native-system stylesheet preservation, and two generated Archive keyboard/saved
scope routes. Checked/unchecked/partial and enabled/disabled raster states are
distinct; focusing changes the rendered state and Space retains stock toggling.
All six embedded glyphs render. Original Archive keyboard selection includes
exactly two generated reports; original ZIP publication/readback verifies report
count and every archived file hash, preserving original report bytes. No upload,
clipboard read, external feedback host, user report or retained fixture is used.

Five current frames were inspected: three1050x850 state matrices and two1000x760
Archive views. Hollow/checked/partial/radio marks are distinguishable in each
theme, focused borders remain visible and disabled outlines differ. A bounded
pixel inspection confirms the light unchecked tree outline is dark, not absent.
Archive retains Included wording/counts and exact selected-row emphasis; the
closest mature workflow is that same original Archive. No layout/action change
or distinct new scoped product finding was observed. Full native MainWindow,
remembered-exception/Setup screens, system high-contrast rendering, DPI/AT and
independent novice review are not newly qualified by this component evidence.

## Custody and remaining work

Clean HEAD plus three theme hunks equals the tested source; inverse-hunk proof
restores the exact dirty CRLF theme preimage, retaining activeFilter. Three exact
manifest insertions have the same preimage proof. Rollback removes only these
hunks/new source files; do not restore either whole dirty file. This is a local
source checkpoint with no installed deployment, runtime rollback, package/export,
push, CI or release-version claim. Actual writer/package/recovery/source-admission
gates stay separate. C3A remains blocked and its fixtures untouched; no native
Root/Reader/model/GPU/probe/reset/recovery or protected-data activity occurred.

Next is the existing release/acceptance owner assessment for the exact clean
source composition and remaining native/DPI/AT contexts, without rerunning this
passing cohort. Source owner handoff is resolved for this indicator patch only.
Product fit: make selection scope readable while reusing standard Qt controls,
preserving report authority, unrelated work and recovery/privacy boundaries.

The required backlog-status audit remains blocked by the identical five
pre-existing noncanonical statuses at HEAD: BUG-317 and BUG-327 through BUG-330.
BUG-325 uses a canonical status and adds no audit error. Preserve those unrelated
owners; this checkpoint does not claim the global backlog gate passed.
