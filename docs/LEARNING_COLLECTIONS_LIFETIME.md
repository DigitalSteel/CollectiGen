# LRN-01G32A1 — Collections reading lifetime prerequisite

Parent: LRN-01G32A. Phase: Implement/Evaluate. Frozen before source edits,
2026-10-30, base 86126f16f22c8103e0859a03534217638d955db0.

Product fit: retain collection drafts and saved training snapshots while reading;
reuse the existing child-reading and background ownership APIs, preserving native
store cancellation and recovery. This prerequisite does not add the Help entry.

Owned source: ConceptGroupDialog only, plus generated component tests in
tests/test_learning_collections_lifetime.py. Dataset, store, catalog, Root and
shared Learning implementations are reference-only and stay unchanged. Single
coordinator. Existing FeedbackEnabledDialog/LearningOwnerDialog and stock
close_learning_libraries remain canonical; no new worker or shutdown controller.

Static caller evidence: Dataset checks has_active_background_work before idle
reuse or scope replacement, and asks active children to request_background_shutdown.
Thus the clean owner can report its visible marked Learning children through that
interface. Successful child completion must notify the existing drain signal.
No actual Dataset/native caller is executed or qualified by this observation.

Frozen checks: generated marked refusing/accepting QDialog children and fake
in-memory collection store/tasks. Refusal preserves logical owner identity and
draft/saved revision; direct accept/done, reject/Escape/Close and accepted training
handoff cannot bypass settlement. Cancellation of a retained collection read
remains available; a noncancellable saved update stays observed until delivery.
Its completion must not mark an owner closed while reading refuses. Parent-style
reuse/rebind checks must remain held while reading is visible, and queued child
completion must notify background_work_finished. Cancelled goal returns may be
retried; accepted handoff remains one explicit result, not a permanent goal latch.

Change-to-check map: modified owner completion/background methods -> focused
generated lifetime tests and relevant existing collection shutdown/handoff tests.
Preview exact paths with the stock planner. No real profiles, store files,
image identities, native jobs, Root/Reader trial, probe or retained fixtures.
No new visible route is introduced; full guide/visible journey review remains
under G32A, whose connected completion is still pending. Reconcile this receipt,
roadmap and evidence, review owned diff, source recovery and diff --check before
a narrow commit. Do not deploy/export/push through existing composition gates.

Exit: generated component checks establish this owner-API prerequisite; report
actual caller/native/package/visible guidance acceptance separately. G31 and G16
holds stay item-specific. C3A remains blocked without new planning or execution.

## Source result — 2026-10-30

The clean owner now reports marked visible/busy Learning children through its
existing background interface, and publishes queued finished/destruction signals
to the existing drain notification. Canonical asynchronous readers close without
QDialog.finished; the initial real-search failure proved destruction notification
was also required. No parent polling loop or dirty Dataset edit was introduced.
Completion settles reading before logical closure; collection read cancellation
and observed saved-update delivery remain available. Training preflight does not
hide/emit while reading refuses; cancelled goals can be deliberately retried.

[Pinned source receipt](LEARNING_COLLECTIONS_LIFETIME.json):45 final passes,
7 deliberately excluded actual Dataset/store/normal UI cases. Initial affected
run44 pass/1 fail retained, then corrected queued destruction delivery and passed.
Generated stand-ins plus actual temporary Learning notes and a delayed canonical
search are component evidence. Disposable source inverse/forward passed; no
actual data rollback, deployment, native or package qualification occurred.

G32A1 source prerequisite is complete. G32A remains Implement/Evaluate: next
connect exact Collections guidance and qualify the visible source route under
the frozen Plan. The API feasibility hold is resolved at component level, while
actual Dataset/native lifetime acceptance stays open. The prior G32 Plan is a
historical readiness snapshot, not a current claim that this prerequisite is idle.
47 topics/rev26/40 contexts and role accounting unchanged. No version bump for
this internal prerequisite; no runnable milestone or release is claimed.
