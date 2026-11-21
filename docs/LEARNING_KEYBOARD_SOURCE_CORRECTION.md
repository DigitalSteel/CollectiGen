# LRN-01H2A - Stock keyboard reading correction

2026-10-30; source base eafdfc02. Source implementation and bounded verification
complete; full H remains incomplete. [Review](patches/LRN-01H2A-source-review.json).

Product fit: return to the start after Find and select instructional text with
the keyboard. Reuse Qt flags and existing Help/Library readers, keeping content
read-only and notes, options, links/resources and recovery authority separate.

Both exact owner ASTs matched HEAD before edits. Add TextSelectableByKeyboard
to existing flags in ContextHelpDialog and SafeTopicBrowser; no TextEditable,
custom event handler, command, layout, new service or owner change. All other
application source lines are unchanged relative to frozen preimages. Shared components'
unrelated working residuals remain preserved. No map ownership change is needed.

117 focused tests pass across keyboard, Context Help, Library, focused Help,
gallery-options and preflight reading modules. The first combined invocation
terminated with exit1 and no output/result;it was not counted as execution.
The isolated first keyboard run found that offscreen fonts let the whole article
fit without scrolling. The test now deliberately bounds its viewport to120px;
it verifies the intended scrolled starting condition instead of weakening it.
The combined regression also exposed two strict scrollbar-zero assertions in
the gallery helper; keyboard selection retains Qt document margin four. The
helper now requires cursor zero, visible first heading and a bounded document
margin before overlapping page captures. No content-coverage criterion is waived.
A further paging assertion exposed cursor PageDown stopping at the final text
line before scrollbar maximum. Full-scroll coverage now uses the stock scrollbar
PageDown key for overlapping viewport steps through the exact maximum; direct
reader keyboard behavior remains independently tested. Earlier failures are
retained. Unchanged-module passes from focused-04 combine with the final keyboard
and gallery rerun in focused-05;117 unique cases,not a fresh117case execution.
Four Windows cases and all12 captures were
individually inspected in dark/light: cursor zero/visible first heading, selection,
end-of-document and upward paging. Text remains read-only; link/resource guards
and focused note/return/completion regressions pass. The stock four-pixel margin
is legitimate and does not conceal the first heading.

Disposable source inverse/forward recovery passed for both source files and the
new and adjusted tests, including new-file absence on inverse. The exact
integration patch is
retained. This proves source recovery only, not application deployment recovery.

New User Workflow review compares the existing Help and Library surfaces: no
controls, spacing or hierarchy changed. Purpose/Find/Topic/Close remain visible;
Library title/provenance density and empty related selector remain an existing
full-H workflow finding. Full application entry, packaged runtime, global/native
shutdown, independent novice and broader accessibility acceptance stay open.
Review validation must remain incomplete at those boundaries; technical tests do
not waive them. Corpus61/rev40/54contexts and193class partition are unchanged.

No runtime deployment/export/push/CI: missing shared Pack/source-composition,
private completeness and native/package/recovery gates remain. No actual resets,
images, C3A probes, retained fixtures, Local Only, Root or native Suite Reader
operations. G16/G31 holds preserved. No version bump or runnable release claimed;
this is a narrow source checkpoint toward the unfinished LRN milestone.

Next: reconcile remaining H criteria and select the next dependency-safe LRN/G
context owner from the canonical queue; retain full-LRN completion as unproven.

The visual runner only inventories the gallery test file;it never imports it.
Its retained result preserves the earlier test hash. Combined review binds the
final test source to focused-05;application/runner/corpus pins are unchanged.
Journey audit reports only the six expected partial/untested acceptance errors;
no pin,execution binding or test-reference error. No acceptance gate is waived.

Integration patch uses zero context (git apply --unidiff-zero) to avoid blank
context whitespace in the retained patch;inverse/forward reverified exactly.
