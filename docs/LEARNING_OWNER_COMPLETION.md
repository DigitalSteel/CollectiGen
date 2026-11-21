# LRN-01G2 — preserve child Learning state at dialog completion

Frozen 2026-10-29. Parent G/H and whole LRN-01 remain incomplete. Safety precedence
postpones focused F1 routing while this in-scope lifetime failure is corrected.

Source evidence: `FeedbackEnabledDialog` is the shared base of ImageDataEditor
and LibraryMovePreviewDialog. It inherited QDialog termination without the
Library Close gate used by the main-window source join. A synthetic instance of
this exact base emitted Accepted with a still-unsaved child Learning note;
`owner-close-baseline.xml` retains the failing regression. This is component
evidence, not an execution or data-loss claim about the held native owners.

Deliver one bounded outcome: before shared dialog completion hides/deletes its
Learning descendants or emits a result, ask the existing marked Library owners
to close. Respect note cancellation, pending physical work and failed saves.
Retain the parent and its ordinary result until completion is safe. After a
refused completion, the user can save/resolve Help and retry the original Finish
or Cancel; no image/model/move operation is automatically replayed.

Reuse `close_learning_libraries` and Qt's virtual `done(result)` boundary for
accept/reject/direct done and ordinary Close. Keep the dependency lazy: owners
with no marked Library must retain the original behavior without importing
Learning modules. Do not add a new pending-operation scheduler, event filter,
global handler or alternate persistence authority.

Owned edits: this shared completion gate, isolated source regression/lifecycle
tests, matching source/manifest/map/roadmap/evidence updates. Check accept,
reject, done, Close/Escape, both deletion policies, unrelated children, no-Library
dependency behavior, unsaved-note Cancel, save/read draining and failed-save
recovery. Inspect affected source Library/warning/progress states in both themes;
reuse unchanged storage/content/scale evidence. The named shared-shell and
native/package gates remain held, not substituted or passed.

Never instantiate Root, ImageDataEditor, LibraryMovePreviewDialog or native Reader
for this task. Tests use the shared base and explicit synthetic state; no normal
profile, live library, shared cache, retained fixture or Local Only material.
Single coordinator owns integration; preserve unrelated source/index work.

Product fit: instructional notes and in-flight saves remain accessible through
their real owner, while original image/workflow result authority is preserved.

## Source outcome — 2026-10-29

The shared base now gates Qt `done(result)` through the existing marked-Library
adapter. Without a marked descendant it delegates directly and imports no
Learning module. It does not auto-retry the parent's workflow operation.

The retained pre-fix case emitted Accepted despite an unsaved synthetic note.
The final frozen source run, `frozen-05.xml`, has **38 passing checks in
35.72 seconds**: five ending routes with both deletion policies and direct/
nested Help hierarchies, no-Library dependency/result behavior, actual Cancel/
Save/Retry, pending success/failure, cancelled reads, modal exec, structural
owner inheritance and three existing Feedback regressions. Earlier overlapping
runs remain historical evidence. Actual native owning actors were not run.

Twenty-four dark/light Library, warning, drain and recovery captures were
inspected, all with zero geometry findings. Held read/write captures show elapsed
time advancing beyond zero while completion waits for physical return. Twelve
final images match previously inspected pixels; twelve changed images were
inspected again. A first visual run found the old
My Note (unsaved) label violated the button capitalization contract. Its case
was corrected; that failed run and the pre-fix regression remain retained.

The [source review](patches/LRN-01G2-source-review.json) binds exact sources,
results, inspected captures and limitations. Shared-shell smoke, actual native
owner result handling, forced QObject destruction, unmarked legacy Help-worker
shutdown, Root/Reader, full contextual F1 and package/export gates remain open.
This is a safe source checkpoint; G/H and the full LRN milestone are incomplete.
