# FLOW-04B1R2B2QM occurrence recognition boundary

2026-10-28; source base `34a49458`. Source evaluation and finite planning deliverable.
Product fit: help the user understand which existing owner receives a detail while
preserving exact scopes, known facts, unknown metadata and recovery boundaries.

## Inspected authority and discriminating evidence

`core/confirmed_tag_identity.py::ImageTagOccurrence` carries owner kind/id/group,
label and values. `image_tag_occurrences` labels object choices by ordinal slot
(`Object 1`, `Object 2`) and includes that owner's confirmed Tags. Context choices
reuse their label. These are exact container references, not visual regions.

`core/annotation.py::ObjectAnnotation` exposes slot, identity fields, Tags and
unknown extra_fields. There is no canonical typed image-region mapping in the
inspected occurrence path. Unknown/future fields must not be interpreted as pixel
coordinates. `NativeRefinementSnapshot.occurrences` reconstructs the same detached
occurrence values. The active branch of RetiredImageTagDialog presents the combo
and choices without an image-region preview. Parent preview visibility does not
establish a mapping between an ordinal owner and pictured pixels.

The existing `ImageContextAssignmentDialog` uses known object identity labels when
available. This is a useful mature naming reference, but its naming does not supply
visual-region authority. Passing new identity or geometry fields through the
detached/native snapshot would enlarge this step; it is unnecessary for the
existing facts already present in occurrence.values.

QF proves explicit choice/gating; QH proves local command hierarchy. Their blank
synthetic previews cannot prove actual object recognition. This evaluation closes
that evidence classification only. Full F1 recognition remains open, including
two objects with identical facts and no distinguishing reviewed information.

## Frozen child QM1: expose existing occurrence facts

Phase Implement, ready; depends on the existing QF active modal and immutable
occurrence values, not C3A. Own only the active branch of
`qt_app/tag_identity_review.py`, a focused
`tests/test_active_detail_owner_context_ui.py`, its guarded mixed-source patch and
affected roadmap/journey/evidence. One owner; no new core transport or writer.

Reuse the native combo and stock read-only text/disclosure controls to show facts
already associated with the selected occurrence. Give bounded default content
and accessible full disclosure for long lists; retain exact values and counts.
Do not turn known facts into a guessed identity/location. With no selection show
the existing required-choice guidance. When owner facts are indistinguishable,
say they do not identify which object is pictured and direct an uncertain user to
Keep Original/Cancel. This is context for the decision, not automatic recognition.

Acceptance: visible zero/one/multiple-owner states, differing and identical facts,
long content and literal text; unchanged exact selected scope, no default among
multiple owners, original Add Specific gate, Keep/Cancel, Stage/Undo and source
evidence. Review the affected dark/light synthetic 1080p modal states against the
existing retired-identity decision pattern. Preserve unknown fields and any other
owner's draft. Do not interpret object slot numbers as left/right or pixel regions.

Preview exact owned paths with the existing verification planner; run new/direct
modal checks and existing scope/Stage/Undo/Save/reopen consumers. A global shell or
theme change triggers its separate smoke gate; neither is planned. Retain exact
source preimage/candidate/inverse evidence because the modal module is mixed.
No release/version/export/deployment claim from the source-only child; private
native dependency closure stays held. Any actual spatial-recognition requirement
needs separate canonical authority/evidence, not an invented bounding-box layer.

## Disposition and continuation

No application/test code changed or executed for this source-contract evaluation.
Deterministic document/journey checks and owned diff review are sufficient.
QM is complete as a planning/evaluation deliverable; implement under QM1 next,
without reopening C3A or repeating already-qualified scope/contrast work.
Full keyboard/scaling/global owner shutdown, Save custody and package acceptance
remain separate. SUITE-07B visible no-probe, SUITE-08C relay and SUITE-10B immutable
export/actor holds remain. No competing active CollectiGen owner found. Codex is
up_to_date 26.1023.51421/build22530. Retained fixtures, Root/Reader/probes,
Local Only and shared caches stayed untouched.
