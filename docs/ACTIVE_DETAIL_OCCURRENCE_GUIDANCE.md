# FLOW-04B1R2B2QF exact-occurrence field guidance

2026-10-28; source base `ce757a63`. Source candidate only, not full F1/Q acceptance.
Product fit: make the image-local target decision visible before adding a reviewed
detail, preserving exact scopes, original facts/evidence, Undo and separate Save.

## Existing controls and narrow change

The active detail branch of RetiredImageTagDialog already uses a native QComboBox
with exact immutable occurrence values. Multiple owners deliberately start at index
-1, but the resulting blank control did not explain the required decision. The
branch now adds a visible Occurrence to update label/buddy, a Choose an occurrence
placeholder, an accessible scope description and a short other-occurrences-stay-
unchanged note. The existing raw-source notice is explicitly PlainText, matching
the literal-Tag treatment already used by the retired branch.

No occurrence label/identity, default-selection rule, eligibility, plan, staging,
writer or recovery callback changed. The single-occurrence default remains index
0. Multiple occurrences still require an explicit choice; checking a detail alone
never enables Add Specific. Other retired/global-restoration UI/source work is untouched.

## Evidence and qualification boundary

- Dark and light focused editor runs each pass 18 cases (20.15s/20.05s). New
  visible-control cases cover required blank-choice guidance, Add-disabled gating,
  click-to-open plus keyboard End/Return selecting Object 2, exact second-owner
  staging with the original/source evidence preserved, Undo, Keep and Escape.
  A direct dialog-construction component verifies the original single-occurrence
  selection rule. Existing native Stage/Undo/Save/reopen and preference-owner
  delayed/retry/Close cases remain in the theme runs.
- Direct plan/controller consumers: 71 passed in 1.72s. These retain their original
  component/stub limits; they are not additional visible journeys or unique totals
  to sum with overlapping editor cases.
- Initial mnemonic focus assertion failed. One focused diagnostic allowing
  popup focus passed, but combined runs did not activate the mnemonic consistently. Those
  failures are retained. The final label introduces no Alt mnemonic; the supported
  click-to-open/keyboard selection route passes. Global mnemonic/focus acceptance
  remains open under Q, not treated as a solved platform cause or silently passed.
- Final dark/light initial and selected-occurrence captures were reviewed. The
  field cue and consequence note fit the existing modal, and Add Specific remains
  the primary action. The mature retired-identity picker/editor is the comparison;
  no new selector or secondary settings panel was added. Root action hierarchy,
  locating an object in a real preview, QC-G1 glyph rendering and full keyboard/
  scaling/owner-shutdown remain outside this narrow source result.

The existing image-editor-detail-recent-preferences journey remains partial and now
references these controls. Tests begin in a prepared synthetic editor, not gallery
or original-host startup. Earlier scale evidence is reused only for unchanged
request/refresh code, not re-labelled as new dialog-construction timing. No global
shell/style foundation changed, so the prior main-page smoke was not repeated.

## Source ownership, recovery and next action

The UI module contains substantial unrelated native work. Only the owned zero-
context patch is committed, with exact before/after hashes in the receipt. Apply
only against that full preimage, with --unidiff-zero; never apply by line number
alone. Scratch forward application reproduces exact tested bytes; inverse restores
the exact preimage and unrelated work. The actual shared module remains unstaged.
New tests and documentation are owned; no private foundation was committed wholesale.
Navigation validation retains 683 existing diagnostics; removing only the new owner
row yields the same 683, with zero added diagnostics. The partial journey structure
passes. Initial duplicate/out-of-order decision capture metadata was corrected to
the existing stage contract; those deterministic failure logs are retained.

No installed target, release version, public export/push or CI result is claimed.
Mixed native dependency closure still blocks deployment/distribution. Native
observation is not atomic staging/first-write safety; Save acceptance remains S.
Next: existing F1 root action hierarchy and QC-G1 glyph review, then complete ordered
keyboard/scaling and application-wide owner shutdown. Do not repeat these scope
cases without changed inputs or a remaining acceptance check that needs them.

App check: up_to_date 26.1023.50603/build22391. No competing active owner was found.
C3A, retained fixtures, failed original-host startup, Root/Reader/probes, Local Only
and shared caches stayed untouched.
