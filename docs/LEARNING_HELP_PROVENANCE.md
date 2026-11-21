# LRN-01B — Selected Help guide provenance

Parent: [LRN-01](ROADMAP.md); follows [LRN-01A](LEARNING_INDEX_EVALUATION.md).
Frozen 2026-10-29 UTC. Phase: Implement → Evaluate; source candidate only.

## Boundary and reuse decision

Existing `LearningTopic` owns exact evidence; `help_guide_topics` deliberately
uses `date.min` and unrecorded author/reviewer/license sentinels for bundled
guides. Search uses stock SQLite FTS5. The shared Help footer and original
`ContextHelpDialog` reader already connect search and reading. Preserve these
owners and their immutable text, cancellation, stale-result and Close behavior.

Observed gap: selected results hard-code an unrecorded date even for a supplied
dated topic; individual author, reviewer, license, revision and applicability
are absent from the visible result view. A source tooltip alone cannot expose
those fields to a keyboard reader. This is a presentation gap under LRN-01,
not evidence that any existing guide was reviewed or compatible.

Use the stock `DisclosureButton` and read-only `QPlainTextEdit` to disclose exact
selected-topic metadata. Keep the default summary concise and literal. Display
the unknown-date sentinel as unrecorded, real dates as ISO dates, and state that
search does not verify freshness or applicability. Details remain optional and
keyboard reachable; changing query/scope or selection must never retain a stale
guide's evidence. Original guide text and the originating Help stay unchanged.

## Frozen acceptance and checks

- Real shared Help footer → Search → visible result selection → Guide Details
  → original guide → return, with unchanged original guide text.
- Bundled unknown metadata and synthetic exact dated/applicable metadata remain
  distinguishable; preserve long Unicode/literal strings without rich text.
- Clearing/changing query removes old metadata and disables disclosure until a
  new selection. Switching selection updates an expanded disclosure.
- Focused search/recovery/cancellation/Close tests pass. Capture and inspect the
  affected compact/expanded/changed-selection states in dark and light at a
  synthetic 1080p-safe component size; record actual platform and scale.
- Review against `docs/UI_AND_DATA_DESIGN.md` sections Design from the user's
  job and authority, States/accessibility/layout, Shared component rule and
  Consistency review. Existing `find-local-workspace-help` stays partial:
  root/F1/workspace preservation, package execution and human comprehension
  are not established by a shared-dialog component route.

Owned: this document, isolated roadmap/journey/map references, one new focused
test and an exact guarded patch for the existing untracked search-dialog source.
Do not adopt the whole existing untracked implementation or tests. No Root,
Reader, new probe, retained-fixture, live-library, shared-cache or Local Only
inspection. No content-pack import, model research, note/history store, source
writer, download, deployment or public-source export.

Product fit: make the evidence behind offline instructions inspectable without
crowding search or changing Image/System Knowledge or content authority. One
owner in this chat performs the connected correction and proportional checks.

## Evidence and evaluation

The frozen source-candidate outcome passed. Final source: exact identities in
[the guarded source receipt](patches/LRN-01B-source-review.json); owned source
changes are retained as [an exact patch](patches/LRN-01B-help-provenance.patch).
Neither the whole existing untracked search implementation nor its unrelated
core/test dependencies are adopted into this commit. Scratch forward and inverse
application both restore exact expected bytes. No normal installation changed.

Final project-interpreter checks:

- `pytest -q tests/test_learning_help_provenance_ui.py tests/test_learning_help_search_ui.py tests/test_learning_help_catalog.py`:
  **18 passed in 15.60 s**, `reviewed-1x.xml`.
- The new provenance test at `QT_SCALE_FACTOR=1.5`: **2 passed in 5.71 s**,
  `reviewed-150.xml`. These overlap the new cases above; do not sum as distinct
  scenarios. Actual Qt platform: offscreen; ratios 1.0 and 1.5. No root created.
- 24 final ordered captures in `reviewed-1x/` and `reviewed-150/`, both themes,
  all at 880×650 logical pixels: zero geometry diagnostics. All final sheets
  inspected; unknown-details and long-details end also inspected full size.
- Navigation map baseline had 683 diagnostic lines (620 unique after line-number
  normalization). With exact owned/untracked allowances, no new semantic
  diagnostics; baseline debt is not a passing whole-map result.

All evidence is retained under `.tmp/lrn01b-help-provenance/`, including logs,
JUnit results, reports, guarded preimage, recovery copy and review receipt.
Planner source mapping proposed 207 shell tests and smoke because this file is
coarsely mapped. The actual change is dialog-local; selected checks cover its
shared entry, original reader, selection, stale delivery, unavailable retry,
cancel and Close. Shared shell/theme/navigation code is unchanged, so neither
normal-root trials nor a whole-shell smoke was run. No software version bump,
build, deployment, export/push or public CI is claimed for this guarded source
candidate. Private/mixed source closure still blocks that promotion.

## New User Workflow Test and findings

Review method: coordinator heuristic inspection, not an independent reviewer or
novice participant study. Closest mature workflow: the original ContextHelpDialog
with title, local Find, topic navigation and a fixed Close footer. The search
keeps query/filter/status beside its results; its separate optional plain-text
metadata disclosure preserves literal evidence without a second content editor.

- Empty and cleared: purpose is searching local read-only guides; Search is
  beside the query, Open Guide and Guide Details are disabled until selection.
  Neutral source text asks for selection rather than asserting missing metadata
  for all possible guides. Clearing removes stale identity and closes details.
- Compact result: excerpt, selected title and actual/unknown date explain scope;
  status names Open Guide as the next action. Guide Details is secondary beside
  the metadata summary, not another search or Save authority.
- Expanded unknown: labels identify exact missing evidence; no year 0001 or
  invented review appears. The original-guide action stays visible.
- Expanded exact and end: source/title/author/license retain literal `<...>` and
  Unicode ß, declared versions remain qualified, scrollbar and Ctrl+End expose
  all text. Keyboard focus, footer actions, spacing and contrast remain clear
  in both tested scales/themes. Visual-clutter finding: bounded optional details
  reduce result height while open but leave results, excerpt and actions usable;
  default stays compact. No unexplained new decision or saving step was found.
- Changing selection updates an open disclosure; opening/closing the original
  guide and clearing the query preserve original text. This route starts at
  the shared Help footer, not an injected completion callback or root shortcut.

Initial long-field runs failed Ctrl+End despite focused read-only text. Enabling
`TextSelectableByKeyboard` fixed the owned field; both failed logs/XML and the
first corrected result remain retained. Do not describe this as a flaky retry.
Earlier captures showed missing CJK glyphs with the synthetic Segoe UI font;
final layout uses supported Unicode ß. CJK/other-script rendering remains
unqualified under LRN-01 rather than falsely passed.

Inherited slow-search gap: `_settle_task` sets static Searching text but provides
no elapsed time or moving activity while its worker is delayed. Existing focused
checks verify cancellation, stale delivery and retry, not visual slow-phase
clarity. Route the separate gap to **LRN-01C**; it does not change provenance
formatting or qualify the broader journey. No new worker implementation here.

The `find-local-workspace-help` receipt intentionally stays partial for the full
journey: normal root/F1/workspace preservation and packaged states are untested
under current boundaries. Its required review command records incomplete status
rather than treating component success as that full acceptance. The metadata
states above pass their frozen source-component review; LRN-01 stays open.

## Post-evaluation and next action

LRN-01B completes the bounded guarded source-candidate milestone: all frozen
metadata, original-text, stale-state, keyboard and component-layout criteria
passed. No manual test is useful before source/export and allowed normal-entry
qualification become available. Next dependency-safe implementation: LRN-01C,
reuse the canonical activity/elapsed presentation for delayed local Help search;
retain current search/cancel/stale/Close ownership. C3A and its fixtures remain
untouched, and no new probe or Root/Reader trial was performed.
