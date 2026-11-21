# Native-modal focus evidence resolution — SUITE-06D2D2C3A1M

Document-only evaluation complete, 2026-10-27. The **contract-interpretation
blocker is resolved**: the installed Computer Use contract requires observed
correct focus before typing, but does not mandate equality between its optional
`focused_element` label and visual evidence. K imposed that additional agreement
criterion. L correctly stopped under K; its hold and all failed evidence remain
unchanged. **Actual text delivery and exact returned-path qualification are still
pending.** No probe, Root or Reader was launched for this resolution.

## Contract and evidence

Reviewed the installed Computer Use 26.1023.50603 `docs/guidance.md` and
`docs/api.md`, pinned by [the resolution receipt](patches/SUITE-06D2D2C3A1M-focus.json).
The typing guidance says: “For typing, observe focus first and stop. After
confirming focus is correct, type in a separate cell and refresh.” Its example
requires a non-null focus observation; it does not implement a label-equality
test. The API describes `focused_element` as a formatted line available when
possible, not a delivery acknowledgement or an accuracy guarantee. Guidance also
supports screenshot-based interaction for weak accessibility trees. It requires
fresh observation after state changes and rechecking focus before literal input.

These statements support judging fresh visible focus evidence; they do not
establish that screenshots always override accessibility or that the Search
report is stale. This is the coordinator's bounded interpretation, not a vendor
diagnosis or a newly discovered tool guarantee.

[J](STOCK_QT_FOLDER_ENTRY_RESULT.md) has no demonstrated typed value after a
pointer action and a reported Folder-index click that navigated Up. It provides
no qualified input route. [L](STOCK_QT_KEYBOARD_ENTRY_RESULT.md) instead shows a
specific keyboard transition: Alt+D makes the address bar editable, visibly
selects its current path and exposes the matching Address edit value. The same
snapshot reports Search focus. That contradiction prevents claiming which
control would receive text from the old snapshot; it does not negate the visible
keyboard transition or prove the app hung. No text was sent in L, so this
document cannot establish text delivery by inference.

## Prospective evidence rule

For a separately requested fresh **source-only empty-target** qualification,
replace K's mandatory label-agreement gate with this explicitly bounded rule:

1. Require one uniquely inventoried probe and its visibly open native modal.
   Use one supported address accelerator, then stop and inspect a fresh state.
2. Require a newly editable Address control with visible active selection/caret
   and the exact known initial-directory value. Inspect the accompanying focus
   report and preserve any conflict. A bare title, current path breadcrumb,
   unchanging highlight or dispatch success alone is insufficient. If visual
   focus itself is ambiguous, stop; do not type to discover the active app.
3. In the isolated empty fixture only, that observed keyboard transition may
   admit **one** literal synthetic target-path entry despite the conflicting
   label. This is a controlled input test, not an assertion that delivery works.
   No private/pending catalog path, command, credentials or external action may
   be used. Never transfer this exception directly to archived applications.
4. Refresh immediately after typing. Require the entire exact target value in
   the intended Address edit, with matching visible placement and no evidence
   of wrong-field entry, before Return. A clipped view, missing value, conflicting
   evidence or unknown outcome means Cancel/hold; no second paste or blind
   alternate route. Resolve the precise mismatch instead of opening another loop.
5. Return and Select remain gated by exact address proof, target-directory
   evidence, exact raw returned path and ordinary original-handle Close/exit.
   Preserve K's freshness, one-attempt, explicit profile, empty target, source
   pins and normal-retirement requirements. No retrospective pass for J or L.

This prospective rule relaxes only the coordinator-added label-agreement
requirement. It retains the supported contract's observed-focus prerequisite
and makes literal delivery an independently checked outcome. The residual risk
is that visual focus evidence is misleading; confinement to a disposable empty
probe and refusal to submit without exact-value readback bound that risk.

## Disposition and boundaries

K's frozen group 3 remains the historical L criterion. This document supersedes
it only for future source-only admission after a new execution request; it grants
no launch authority in this turn and changes no retained fixture or product code.
The next narrow action is one separately requested source qualification using
this rule, not another planning-only child with unchanged evidence. Runtime
success must precede any artifact/runtime applicability review and separately
admitted fresh Root/Reader trial. Pending refusal, schema 7, first-write,
packaged normal Close and rollback-pair qualification remain open.

Verification is documentary: compare exact installed contract passages and
hash-verified J/K/L receipts plus L's pinned action/text observation, review the
prospective rule against the frozen failure/recovery boundaries, audit changed
documentation, retrieve the roadmap slice and review only owned index hunks.
No application tests, UI interactions, process launches, fixture scans, shared
cache access or package checks are warranted by this document-only resolution.

Product fit: remove an overstrict evidence interpretation without turning
component observations into catalog-safety claims; reuse supported input and
preserve user authority, failed results and recovery boundaries.
