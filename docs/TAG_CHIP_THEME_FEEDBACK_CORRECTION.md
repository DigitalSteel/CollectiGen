# FLOW-04B1R2B2QC Tag chip theme feedback correction

2026-10-28; source base `e86def2f`. Source candidate only. Product fit: the reviewed
fact stays readable when selected, focused, disabled or re-enabled, reusing the
existing appearance resolver and preserving explicit user colors and image authority.

## Cause and smallest correction

Fresh synthetic chip reproduction confirms that self.palette().Base becomes black
following the chip's generated stylesheet. Both themes report #000000 across
initial/selected/disabled/re-enabled/focus/blur states; the application palette remains
#FFFFFF in light and #25272B in dark. Feeding the styled widget palette back into
resolution turns the light chip's background black while retaining dark text.

The existing TagChip._appearance_theme now derives its default channels from the
canonical QApplication palette. No stylesheet rule, appearance precedence, profile
serializer, selection/focus handler or data operation changed. Existing explicit Tag
background/text/auto-contrast overrides still take precedence. This is an internal
shared-component correction; no new route, theme system or navigation owner was added.

## Checks and evidence

- Focused appearance/core/UI/palette run: 23 cases passed; the native-accessibility
  subprocess case failed only while cleaning its sandbox TemporaryDirectory.
  Redirecting that case to a fresh task-owned workspace TEMP/TMP produced 1 pass
  in 1.17s. Original failure retained; no test/application code changed for it.
- New regression covers light/dark selection, focus/blur, disable/re-enable against
  canonical application colors. Existing tests retain explicit color overrides,
  automatic contrast, profile updates and palette behavior. Initial reproduction
  first lacked category_label; its corrected run then demonstrates the actual
  palette assertions failing in both themes. Both initial logs are retained.
- Original editor detail/persistence and native stage/Undo/Save/reopen: 14 cases
  per theme, light 20.08s and dark 18.88s. Selected/busy/re-enabled captures were
  inspected; readable text and the existing border/selection survive those states.
- Canonical default main-page smoke passed: nine captures across all workspaces,
  zero reported layout issues. Requested/actual logical size is 1920x1040; physical
  PNGs are 3840x2080 at device scale, not an assertion of another logical viewport.
  All nine captures were visually inspected. They preserve goal/action placement;
  empty library/model/collection states remain honest. No complete page journeys
  or hardware execution are inferred from the smoke captures.

The smoke and editor process windows overlapped briefly in separate contained
profiles; this is not performance evidence. Both drained before further checks;
no migrations, shared writer target or production fixture was involved. No broader
unchanged test cycle or runtime deployment followed. Planner output is retained as
a scope preview; this ledger reports only the focused checks and named smoke gate.

## Review, limits and next action

The affected goal-led surface remains the partial image-editor-detail-recent-
preferences journey and the mature image-editor-retired-tag-replacement pattern.
The contrast correction does not close the full novice/advanced, keyboard/scaling,
owner-shutdown or ordered theme acceptance under Q/F1. Action hierarchy, exact
occurrence guidance and the inherited generic Close tooltip remain open. Selected
captures also show a boxed selection-mark glyph; its rendering is a low-severity
F1 follow-up (QC-G1), not a confirmed font cause or a duplicate contrast defect.
No other obvious new chip regression was observed in the inspected main-page views.

Source preimages and exact runner/source/capture hashes are pinned in the receipt.
Rollback is a scoped source revert; no installed target or user data was modified.
The unchanged dirty native source closure still blocks public export/deployment/CI.
No runnable checkpoint or application-version/public release claim is made; Unreleased
records the source scope. C3A, retained fixtures, failed startup, Root/Reader/probes,
Local Only and shared caches stayed untouched. The synthetic source smoke does not
invoke the held original-host Refresh Libraries route. Codex is up_to_date
26.1023.50603/build22391, and no competing active owner was found.

Next: finish Q's remaining F1 hierarchy/occurrence/glyph and retained-Close wording
review, then complete ordered keyboard/scaling/owner-shutdown evidence. Save remains
S; native observation is not atomic staging or first-write safety.
