# LRN-01G18 — named-library definition context plan

Frozen 2026-10-29 at source commit `5a397d18`. Plan-only deliverable under
LRN-01G; application implementation belongs to LRN-01G18A. No application code,
native owner, profiles or library contents are executed or inspected by this plan.

## Proven gap and smallest reusable path

`qt_app/library_profile_dialog.py::LibraryProfileDialog` is tracked and clean.
It exposes Name, Folder, Type and Share safety, role-dependent defaults, tooltips,
validation and Save/Cancel. It has no contextual Help/F1. Existing
`learning:library-move` explains an exact transfer preview, not named-definition
editing. `learning:fast-storage` concerns model copies/cache placement, not image
library identity or share limits. Reuse both as related reading where appropriate;
neither supplies this editor's missing explanation. A class census alone is not
proof of a missing article; these actual controls and save consequences are.

Reuse the canonical `LibraryProfile`, `LibraryProfileRegistry.validate`,
`LIBRARY_ROLE_DETAILS` and `SHARE_SAFETY_POLICY_LABELS`, shared ContextHelpButton,
focused F1, section Help, Library/article/Find/Return and minimal
LearningOwnerDialog. No alternate profile registry, storage layer, worker,
privacy engine, role defaults or share-safety algorithm is needed.

Product fit: help users define an image collection deliberately while preserving
separate privacy, transfer, file-operation and reading-note authority.

## Exact consequence and wording contract

Save validates and returns a candidate definition. `SetupPage.add_library` or
`edit_library` then adds/replaces the registry record and calls
`_persist_library_registry`. The editor does not itself save AppSettings. Explain
the ordinary Setup save handoff without claiming that this source component proves
real profile persistence. Saving a definition does not scan, move, copy, upload or
rewrite image families. Changing a root is a definition change, not a migration.
Cancel publishes no new candidate. Opening another library, choosing a move
destination and confirming a transfer remain separate workflows.

Explain all four source-declared types: Local Only, Network / Shared, Cloud Drive /
Synced Folder and Removable / Archive. Type classifies storage; it does not set up
SMB credentials, cloud synchronization or downloads. State the current role
consequences accurately, and qualify them as source guidance rather than native
execution proof. Reading about Local Only never authorizes Codex to inspect it.

Explain Share safety using current visible labels, particularly that the retired
serialized `reviewed_only` identity now displays **No ordinary rating limit**.
Do not teach that value as a Mark Reviewed prerequisite. Ordinary confirmed-rating
warnings, prohibited-content blocks and suspected signals requiring review remain
distinct. No ordinary rating limit does not remove protected-content safeguards,
privacy authority or the need for an exact Move to Library preview.

Explain absolute root, short unique name, unsupported saved type, duplicate root
and overlapping-root validation. Correct the displayed definition and explicitly
retry Save. Preserve stable identity, unknown extra fields and the retired
reviewed preference on edit. Do not invent support for unknown type values or
probe filesystem/provider readiness during reading.

## Next executable child: LRN-01G18A

Single coordinator. Initially owned application inputs: only
`qt_app/library_profile_dialog.py`, `qt_app/help_content.py`,
`qt_app/learning_help_search.py`, `resources/learning/bundled_topics.json` and the
bundled-count assertion in `tests/test_learning_library.py`, after rechecking clean
ownership. Add `tests/test_learning_library_profile_ui.py` plus the directly
affected docs/map/manifest/journey evidence. The other three dialog classes in the
same profile module (Open, Scope and Destination) are excluded; preserve their
behavior and do not infer that this one article qualifies them.

Add one secondary Help-role control to the existing Save/Cancel button box and
one exact context/article. Preserve all existing30 article records and23 context
routes. Keep AI author, source/editorial reviewer, date, version and source-only
qualification explicit. Exact Help and bundled article bodies must match.

Lifecycle requirement: preflight marked reading notes and real legacy search
before assigning `self.profile` or accepting the owner result. Merely swapping
the base class is insufficient: current `accept` assigns the candidate before
`super().accept()`. Reuse canonical `close_learning_libraries` before that result
publication; no custom second close protocol or automatic Save/Close replay.
Treat this as an integration requirement, not a reproduced existing note-loss
bug in an editor that does not yet expose Learning.

## Frozen checks and evidence limits

Use only explicitly constructed synthetic profiles/registry and temporary paths;
no real profile load, folder browse, file scan, Local Only content, model/backend,
network/cloud/provider access or retained fixture. Keep folder-picker activation
out of the tested route; type a synthetic absolute root into the visible field.
Do not instantiate SetupPage, normal Root/Reader or a native Organizer host.

From the actual lightweight editor in dark/light, use visible Name/Folder/Type/
Share safety controls, Help button and focused F1; select exact article, Find,
Return and explicitly Save or Cancel. Preserve all drafts across reading. Verify
new-role default versus explicitly chosen share policy, edit stable ID/unknown
fields/retired preference, invalid/overlapping and unsupported cases with visible
correction/retry, and original registry serialization unchanged before the owner
consumes the accepted result. Test adapter readback must stay distinct from real
Setup/AppSettings persistence or recovery qualification.

Unsaved-note Cancel and failed note Save must retain note and editor fields,
keep `profile` unset and refuse Save/Cancel/result. Successful note Save permits a
later explicit result retry. Real shared legacy search must physically return
before completion; no queued profile result is replayed. Exercise ordinary
accept/reject/Escape/done paths and retained candidate state deliberately.

Run the focused new module, relevant existing `tests/test_library_profiles.py`
checks and affected shared Help/Library/search/lifetime regressions. Preview the
owned-path verification plan before executing; retain any justified narrower
selection rather than a full-suite fallback. Review current 1080p states with the
New User Workflow Test, primary Save versus secondary Help, warning/retry and
saved-result semantics. Use the partial `find-local-workspace-help` receipt,
editorial proof, exact tested inputs, source recovery, docs/map/manifest checks
and narrow local commit. New code or failures may require a focused additional
check; planning alone requires no application test.

## Selection and release boundaries

G16 remains held on four untracked native-feature inputs; no owner takeover.
G17 source result is committed. The clean standalone profile editor/core offer
an independent next context; dirty `qt_app/pages.py` is source-reference only and
must not be edited, staged or instantiated. C3A stays blocked, all retained
fixtures untouched, with no probes or Root/Reader trials. Clean Pack/export,
private completeness, full-context/native/font/accessibility/novice/package and
real settings-store acceptance remain incomplete. This plan changes none of
those authorities and is not release or deployment evidence.

Resume: implement G18A after fresh ownership/check-map verification. Do not create
more planning children for this unchanged frozen boundary.

## G18A evaluated source result

The actual lightweight editor now has one secondary Help-role action and focused
F1, an exact section body and a source-qualified article. Cohort revision10 has31
articles and24 contexts; all previous30 records remain unchanged. The shared
reading preflight occurs before candidate assignment and ordinary completion;
notes and physical legacy search cannot silently publish or replay a definition.
All three sibling dialog class ASTs are unchanged. Registry/storage algorithms,
role defaults and share-safety values are unchanged.

Seventeen focused cases exercise visible popup selection, new-type defaults,
explicit share choice across type changes, Help/F1/article/Find/Return, exact
candidate return, synthetic adapter roundtrip, unsupported/invalid/overlapping
correction, stable identity/unknown fields/retired preference, note refusal and
failed-save retry, and physical search return before deliberate Save. The popup
must receive its own key events; failed test-driver attempts and the successful
single-case discriminator are retained. These were test-driver corrections,
not evidence of a product Save defect. No application change followed the passing
capture run. The final affected regression count is recorded in the execution
receipt rather than inferred from the focused count.

All18 current dark/light captures are inspected, with zero geometry findings.
The standard platform Save/Cancel button-box order is preserved; secondary Help
uses its HelpRole. Invalid-definition details remain available until deliberate
correction and retry. A successful return hides the editor; the test records the
exact returned definition and a temporary adapter readback, not a fabricated
native Setup success screen or proof of AppSettings persistence. Shared source
reading has a qualified title/date and Find/Return. No new in-scope confusion was
observed; native/font/accessibility and independent novice review remain open.

Exact source candidates equal tested inputs; forward/inverse source patch and
preimages are retained. They are source-text recovery, not a deployable rollback.
Dirty Setup source is reference only and is not adopted. Real profile/storage,
provider, transfer, native Root/Reader, fullLRN/G/H and clean export/package/CI
acceptance remain incomplete. C3A/retained fixtures and G16 source stay untouched.
Next continue the finite context triage; do not count one definition editor as
coverage of Open/Scope/Destination or every remaining census row.
