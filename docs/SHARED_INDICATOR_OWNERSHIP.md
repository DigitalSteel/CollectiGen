# BUG-325 shared-indicator source ownership reconciliation

Read-only assessment completed against source checkpoint0d87976a. BUG-325 remains
Open. The backlog assigns UI-06/shared Qt theme and explicitly says:
“reconcile existing other-owner theme work first.” The component-management
contract also records “BUG-325 unresolved shared-theme owner;not safe takeover.”
These are retained ownership boundaries, not evidence that an idle chat has
released source. No message was sent to another chat.

## Exact shared-source boundary

The working qt_app/theme.py differs from HEAD by one existing CSS rule for
QPushButton[activeFilter="true"]. It does not edit checkbox/radio indicators.
This explains the narrow overlap but does not transfer that rule's ownership.
No theme byte was edited, adopted, staged or committed in this assessment.
The receipt pins clean HEAD, dirty reference-only source and the exact delta.
HEAD has LF endings and the working file has CRLF; those bytes are preserved.
The working SHA exactly matches the earlier Archive reference snapshot, so no
new rendering experiment or owner release follows from this unchanged source.

The current shared stylesheet sets checkbox/radio indicator sizes but does not
explicitly qualify their checked/unchecked/focused/disabled rendering. Retained
Archive/remembered-exception/Setup captures establish their scoped contrast
findings, not a universal native cause. No new UI/native test was launched to
repeat those observations, and no proposed CSS is claimed to solve them yet.

## Concrete requested source-only handoff

Authorize this chat to investigate and fix BUG-325's shared checkbox/radio/list
indicator presentation against a clean HEAD-based candidate, preserving the
activeFilter rule and every unrelated working byte without adopting that rule.
Freeze checked/unchecked/focused/disabled and keyboard selection/saved-scope
criteria for affected generated report/exception controls; use existing Qt
style/palette facilities first, then one final bounded light/dark source phase.
Keep row wording and selected counts. Preserve unrelated themes and controls;
record actual source/capture identities and any incomplete native/DPI/AT/novice
acceptance. No broader theme redesign, source takeover, private/default/user
report or Local Only access, retained fixtures, native Root/Reader/model/probe,
reset/recovery, installation or publication is included.

## Broader queue and continuity

The receipt records candidate-specific blockers beyond C3A: contained BUG-295,
unproved native BUG-298, completed Tag source work, held FLOW-01B1S and the exact
LRN host/retirement/native/artifact gates. The selected bounded outcome here is
this source/ownership reconciliation. BUG-325's hold is not a global stop;
future reviews must select another dependency-safe authorized child while this
decision is pending, not poll this unchanged hold or rerun settled Tag tests.

Only this chat is active for the current roadmap. The app update check reports
current26.1027.30824/build22943. Index was empty at the source checkpoint.
No application code/test/capture/deployment/export/push/CI qualification occurred.
Product fit: improve visible selection confidence using shared stock Qt controls
while retaining exact report scope, source ownership and privacy boundaries.

## Authorized shared-indicator source fix

[BUG-325 source evaluation](SHARED_INDICATOR_CONTRAST.md) records the explicit
handoff, six first-run cases/five reviewed frames, exact generated Archive scope
and preserved dirty activeFilter/manifest hunks. The source fix uses Qt QSS and
embedded check/partial/dot glyphs; system native styling stays unchanged.
BUG-325 is Fixed — awaiting verification for remaining actual/native/DPI/AT and
independent novice contexts. No installed artifact/export/push/CI or C3A work.
