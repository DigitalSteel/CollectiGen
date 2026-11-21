# LRN-01G19A — first library and app-wide filter reading

Frozen by the G19 Plan-only source review at3892ad0a,2026-10-29. Implement then
Evaluate; parent G19 under LRN-01G. One coordinator. Root remains a source-reference
join, never an actual host under this child. No profile/library data inspection.

## Outcome and reuse

Explain the actual LibraryScopeDialog's two existing states: Choose Your First
Image Library when no valid named profiles exist, and Filter Image Libraries
otherwise. All Libraries is the normal application-wide view. An explicit subset
changes what the app shows and considers; it is not a move, merge, upload or
image rewrite and is not an independent default-library definition.

Reuse LibraryProfileRegistry validation, the existing checkbox/list/counts,
summary, first-folder/Apply/Cancel actions, ContextHelpButton/focused F1, section
Help, canonical Library/reader/Find/Return and LearningOwnerDialog plus
close_learning_libraries. Existing named-definition and Move guides are related
reading, not an exact explanation of this filter. One short source-qualified
article/context can cover both first-library and populated branches of this same
decision. Preserve all31 existing articles and24 registered contexts.

## Exact control and result contract

All Libraries includes valid configured peer libraries and retains that broad
intent for future additions: its durable representation is an empty tuple, not
zero selected collections. With All cleared, choose a nonempty explicit subset;
Apply is disabled for an empty explicit selection. Counts are known counts
provided by the caller, not a fresh scan or proof of remote availability. The
shown default marker is not permission to move data or change the default here.

Choose Library Folder in the empty state, or Add Another Folder in the populated
state, returns the existing choose_folder handoff flag. The native caller later
opens a folder chooser, registers/saves a location and refreshes; the lightweight
dialog does none of those things itself. Explain Cancel and later cancellation
of that separate folder picker without claiming registration occurred.

Type labels/provider availability, privacy and exact move authority remain
separate. The article must not authorize Local Only reads, real folder selection,
provider/network access or transfers. No native folder picker is needed in tests.

## Ownership and implementation boundary

The only application owner is the LibraryScopeDialog class in tracked clean
qt_app/library_profile_dialog.py, plus exact Help body/context mapping and one
bundled record/count assertion. Preserve LibraryProfileDialog, LibraryOpenDialog
and LibraryDestinationDialog ASTs. Add tests/test_learning_library_scope_ui.py
and affected docs/map/journey/manifest evidence only. Do not edit or stage dirty
qt_app/main_window.py, qt_app/dataset_page.py or tests/test_library_move_ui.py.

Add one secondary Help-role button, keeping the first-folder primary action and
existing Apply/Cancel hierarchy. Use focused F1 and the existing section-body /
Library context path. Before either accept publishes scope_library_ids or
_choose_another_folder publishes choose_folder, preflight reading notes and
physical shared search. A base-class swap alone guards too late: current methods
assign result fields before super().accept(). Use the canonical public preflight,
then publish once. No queued result replay or custom worker/result protocol.
This is an integration requirement, not an existing note-loss bug reproduction.

## Checks frozen before coding

Use an explicitly constructed synthetic registry, temporary sibling root strings
and known-count values only. No existing profile load, directory scan, native
folder picker, real index/model/backend or actual Root/Reader host. Test the
actual lightweight dialog in dark/light at supported1080p with normal test font.
Use visible controls for first-folder versus Cancel, All/explicit subset, list
checks, Help button/F1, exact topic, Find/Return and Apply/folder-handoff result.
No private-handler calls count as a visible route.

Verify initial All state, known-count summary, default marker, explicit subset,
empty explicit selection disabling Apply and re-enabling via correction, and
All's empty-tuple result. Invalid configured profiles stay excluded. Reading must
preserve selection/summary and publish neither result. Registry serialization
and synthetic file sentinels stay unchanged. A temporary result-adapter roundtrip
is component evidence only, not proof of Root settings persistence or downstream
application-wide refresh. Do not construct synthetic image managers merely to
claim those held native criteria.

For both Apply and folder handoff, unsaved-note Cancel/failed Save retains note,
selection and unset/default result fields. Saving the note permits a later
explicit retry. Real shared legacy search must physically return before either
result; no obsolete Apply/folder selection is replayed. Cover ordinary
accept/reject/Escape/done/Close reading authority using established fixtures.
First-folder reading must not consume the user's next folder choice.

Run the project owned-path planner first; choose the new module, directly affected
clean core profile and existing shared Learning/lifetime regressions (including
G18A) from its actual dependency map. Retain a rationale if coarse shell mapping
would add held/native/unrelated work. Do not run or adopt the dirty legacy move
test module. Keep failures and discriminating corrections, inspect captured
empty/populated/no-selection/reading/drain states, use the New User Workflow Test
and partial find-local-workspace-help receipt. Record exact tested source,
editorial/capture identities, source-text recovery, docs/map/manifest checks,
self-review and a narrow local commit. No arbitrary repeated full-suite cycle.

## Acceptance and resume

Accept only the connected source dialog/reading/result boundary after its checks
and review. No claim that Apply saved real settings, refreshed actual native
pages or passed first-run user acceptance. FullLRN/G/H/context/font/accessibility/
novice, source/export/package and actual native criteria remain incomplete.
C3A stays blocked, retained fixtures and G16 source untouched; no probes or
Root/Reader trials. G19B's destination reuse decision is separate.

Product fit: make library inclusion understandable while preserving explicit
reading-note, scope-result, registration and later transfer authority. Resume
G19A implementation from this contract; do not create more planning children for
unchanged scope evidence.

## G19A evaluated source result

The actual lightweight Scope dialog now has secondary Help/F1, an exact section
body and source-qualified article, using the canonical shared reading path.
Cohort revision11 has32 articles/25 contexts; prior31 records are unchanged.
Only the Scope class changes: definition, legacy Open and Destination ASTs remain
unchanged. Registry/count/filter algorithms and native caller source are untouched.
Reading preflight precedes either Apply scope IDs or choose_folder publication.

23 focused cases pass. They use actual visible checkbox/list/Help/F1/Find/Return/
Apply/first-folder/Cancel controls with explicit synthetic registry/counts. Empty
explicit selection disables Apply until correction. All returns an empty tuple
and a later synthetic registry addition stays included. Invalid definitions stay
excluded. Reading preserves exact checks/count summary, registry serialization,
synthetic image/Knowledge sentinels and unset result channels. Result-adapter
roundtrip is not real Root/settings persistence. No folder picker is invoked.

Notes Cancel and failed Save refuse both result channels; saved notes allow a
later explicit retry. Ordinary reject/Escape/done/Close also retain reading.
Four search/theme/route cases wait for physical legacy search return and require
an explicit Apply or folder action afterward, without obsolete result replay.
The first run's six failures came from a center click on blank checkbox area;
visible keyboard activation passed a discriminating route and all23 final cases
without changing product code. Both failed and discriminator evidence remain.

All24 current dark/light captures are inspected with zero geometry findings.
The first-folder primary action stays clear; All/subset/count scope, zero-choice
correction, exact reading/Find/Return and pending/Closing search retain mature
components. Existing platform action ordering and secondary HelpRole are kept.
No new in-scope confusion observed. Independent novice, native font/accessibility,
real Root refresh/save and complete-context/package criteria remain incomplete.

The exact final affected regression count and result identities are pinned in
[the execution receipt](patches/LRN-01G19A-execution.json). Five tested inputs equal
source candidates, and forward/inverse source recovery is retained; it is not a
deployable rollback. Dirty Root/Dataset/move-test source is not adopted or run.
C3A/retained fixtures/G16 stay untouched. Next G19B is the separate destination
reuse review; do not reopen the completed Scope boundary or invent a new guide
before comparing actual inline storage/naming guidance with the Move article.

Final diff review also caught four unintended Unicode test-literal changes from
an encoding-default read while updating the count. Exact preimage literals are
restored;27 final Learning Library module cases pass.273 unchanged cases from the
300-pass run remain applicable,including23 focused editor cases. The receipt
retains both test snapshots/results and AST proof of the four-literal correction;
it does not claim a full final300 rerun. Product inputs and24 captures are unchanged.
