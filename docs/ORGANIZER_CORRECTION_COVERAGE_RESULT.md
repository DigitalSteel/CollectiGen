# Organizer correction save/reload coverage — SUITE-07B1

This component checkpoint implements SUITE-07B's allowed non-UI coverage.
It does **not** complete SUITE-07B's original-entry, visible save, process-reopen
or normal application-Close acceptance. Those remain unexecuted under the user's
no-probe/no-Root/Reader boundary. C3A remains blocked and retained fixtures were
not accessed or changed.

## Implemented boundary

`tests/test_organizer_correction_save_reopen.py` reuses the handoff receiver's
existing fake host/admission fixture and the original scoped dispatch methods,
then connects the accepted scope to the real `ImageIdentityCorrectionService`,
`ImageRecord`, `TagDatabase` and `OperationJournal` file I/O. Two newly generated
synthetic image files and sidecars are used per test. No production source or
pre-existing test file was edited. The receiver is constructed after its intended
Knowledge authority is in place; production authority/replay guards are preserved.

Six cases cover:

- Exact received stable-ID/alias scope, read-only preview, deliberate selected
  correction save and reload through fresh Knowledge/service/journal/ImageRecord
  instances; stable identity, source metadata and unknown fields preserved.
- Declined review creates no journal/checkpoint and changes no image sidecar.
- A queued request with a changed catalog revision holds before opening review
  or creating correction history.
- A later reviewed sidecar correction wins over stale Apply, byte for byte.
- Cancellation before the first save leaves both images unchanged.
- A synthetic interruption after sidecar write but before journal append is
  reconciled by a fresh service; saved canonical identity is verified and the
  original journal Undo restores the exact preimage.

Every case retains catalog bytes, both source images, adjacent external captions
and the unrelated image sidecar. The save case also proves duplicate request
replay is held. New-test subprocess creation is explicitly forbidden. These
tests use no QApplication, real window, process restart, model, library scan,
download, C3A input mechanism or catalog adoption. The synthetic admission seam
does not establish original native enrollment or full saved authority.

## Verification and failures retained

The owned-path planner selects the one new module and no visual scope. The final
allowed run passed **122 cases, six deselected**, including all six new cases.
Related checks reuse the correction-service, receiver and admission modules,
excluding the admission module's six existing offscreen Qt launcher cases.
Exact JUnit/source pins and counts are retained in
[the receipt](patches/SUITE-07B1-coverage.json); no full-suite claim is made.

Initial six failures exposed a new-fixture mistake: replacing Knowledge after
constructing the receiver correctly triggered `knowledge_authority_changed`.
The fixture now constructs its original receiver after binding the intended
Knowledge. The next run passed five cases and exposed an assertion mistake:
replay raises `duplicate_handoff_request` rather than returning false. The test
now asserts the documented hold. Both failed XML reports are retained; neither
failure justified changing or weakening production behavior.

The initially broader regression selection passed 128 cases but included those
six existing in-process offscreen Qt cases. That report and its six JUnit
record_property warnings remain retained, separately labelled; it is not added
to the 122-case count or treated as an original-entry/probe acceptance run.
No separate probe or Root/Reader process was launched. The narrowed final run
excluded those cases to make the permitted non-UI evidence explicit.

Navigation's existing correction-owner row links the new component checks.
Map validation retains the pre-existing 684 checkout errors separately. The new
test reference resolves, and exact before/after diagnostics show zero new errors.
Application versioning is unchanged: this is test coverage, not an approved
runnable application checkpoint or a distributed build. No public export/push,
deployment, installed target or package changed.

## Post-evaluation and remaining criteria

The new coverage joins the receiver scope to real persisted correction/reload
and recovery, closing a component seam that previously stopped at review.
Fresh objects prove storage reload only. Private/fake controls do not establish
visible user approval, original-process restart, full native admission, window
retirement or novice comprehension. No UI journey receipt is promoted by these
tests. The six frozen SUITE-07A groups still govern SUITE-07B acceptance.
Evidence binds the recorded current checkout, including pre-existing untracked
dependencies. This narrow local test commit does not certify a clean export;
those dependencies remain pinned and outside this commit's ownership.

Next: retain this component checkpoint, then complete the original-entry/visible
Apply/fresh-process reopen/normal-Close and theme/1080p gates only when their
execution is admitted. The current no-probe boundary remains authoritative.
Independent roadmap items may proceed while that boundary is held; neither
SUITE-07B nor C3A is a global queue stop.

Product fit: make reviewed vocabulary guidance persist safely in image Knowledge
through existing admission/correction/journal owners, preserving raw evidence,
unrelated files, user corrections and exact recovery.
