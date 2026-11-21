# FLOW-04B1R2B2QPR post-detail preference custody

2026-10-28; source base `c6fd9e7a`. Source candidate only, not full Q or packaged
acceptance. Product fit: staging a reviewed image detail no longer waits on recent-
Tag settings IO, while image Save/Undo, native recovery and user choices stay separate.

## Existing owners and narrow change

Reused native AppSettings._settings_writer/_save_locked, current-file patch payload,
managed-settings protection, original history/read-back/rollback, existing IO
CoordinatedCallTask/execution scopes, WindowJobProgress, footer status bindings and
original image detail stage/Undo. The native writer has bounded patch seams for
other groups but no recents/favorites-only operation; this adapter bridges that gap
without changing core/settings.py or adding another writer/scheduler.

TagPreferenceIntent freezes only expected and intended recents/favorites, with the
original canonical limits. No shared mutable AppSettings crosses to a worker.
Under the native writer lock, the adapter reads the current bounded saved profile,
compares those two groups, preserves all unrelated/unknown/managed fields, and uses
the native patch/history/read-back. Equal already-published intent is idempotent,
without another write/history entry. Same-field concurrent decisions require
reopen/review. Missing saved settings is a visible hold, not authority to materialize
defaults or publish another unsaved settings draft. Startup recovery remains held.

Only the post-detail-stage persistence call changes. Other editor preference routes
retain their existing owner/behavior and are not qualified as asynchronous here.
Image stage and refresh happen first; a separate preference owner retains busy
widgets, progress, the worker and Close until physical drain. It never presents an
unsafe stop for an admitted native publication. Global cancellation can discard a
manager result, so an operation-local terminal box retains the known writer result;
late cancelled callbacks are bound to their own box and cannot poison a later job.
Both Close button and window Close wait, then return to the original image-discard
confirmation. No catalog admission/first-write claim follows from this work.

Native failure exposes explicit Retry Recent Tags only when exact original file
bytes are confirmed unchanged. Unknown/changed targets are held; there is no automatic
retry. The image draft remains available to Undo/Save. Success changes shared in-memory
preference fields only if that same object and expected fields still match. Newer
local choices survive and get a review warning. Messages distinguish pending images
from an already-undone draft; preference success never claims image Save.

## Evidence and gates

Native tests cover field-only preservation including unknown fields, concurrent
unrelated values and suite-managed theme origins; exact history preimage; idempotent
repeat; same-field stale refusal; real native failed-read-back rollback and explicit
retry; changed-target nonretry; missing profile and immutable canonical bounds.
Existing managed-settings protection tests also pass. Qt tests exercise real visible
review/choice/Undo/retry controls in a prepared source editor with fresh synthetic
settings, worker delays exceeding one second, responsive timers/progress, physical
scope drain, explicit retry, both Close routes, global cancel, newer local choices,
startup settings recovery and retry after Undo. Original stage/Undo/Save/reopen and
read/stale/conflict decision regressions remain in the focused theme runs.

Final checks: native writer/managed protection 18 passed in 1.35s; dark 25 passed in 25.71s; light 25 passed in 26.16s. Unknown publication outcomes get a review hold without retry or a false not-saved claim.
Source/capture hashes are pinned in
`docs/patches/FLOW-04B1R2B2QPR-source-review.json`. The planner maps these new internal
files coarsely to 311 tests/core-smoke/knowledge-tags/shell-ui and smoke/full-checkpoint.
Direct-consumer review bounds the checks above: no global settings owner, shared shell,
scheduler, migration or component foundation changed. This ledger is partial evidence,
not a full-suite/cache or release checkpoint. QP/QR sparse 20k request/refresh evidence
is reused only for those unchanged functions, not re-labelled preference acceptance.

Final dark/light 1920x1080 busy, failure, retry and changed-local-result states were
reviewed. Shared footer action/status placement matches the mature image identity-
repair workflow. Progress/elapsed and Close After Recent Tags are visible; conflicting
controls are disabled, and conditional retry stays secondary. The existing black
selected-chip contrast and F1 action/occurrence guidance remain under Q; no unrelated
layout edit or duplicate finding. Source inspection also notes that the shared
progress binding supplies a generic stop tooltip to its external Close control;
precise retained-Close tooltip wording stays with Q/F1 (low-severity copy review),
not a claim of aborting the native write. The new goal-led journey
`image-editor-detail-recent-preferences` stays partial. Tests start from a prepared
editor; Close tests inject discard confirmation to isolate custody. Gallery entry,
full novice/advanced journey, keyboard/scaling and owner shutdown are not accepted.

Navigation validation retains 683 existing shared-map diagnostics; removing only
our added row yields the same 683, with zero added path/symbol diagnostics. Journey
structure passes with partial status. Initial capture stage labels failed the schema
and were corrected to its existing decision/recovery vocabulary; that log is retained.
Earlier intermediate pass logs/captures are retained but do not qualify final source;
only the named final logs and explicitly selected final captures below do.

## Recovery, publication and next boundary

The native writer preserves its exact prior settings history and rollback; tests
verify restored bytes and no overwrite of changed third-party targets. Source rollback
is a scoped Git revert of these owned files/hunks; exact tracked preimages are retained
in this task's run directory. No installed target was modified. Unrelated native
foundation and dirty settings source remain excluded from the commit. Public export,
deployment and CI remain blocked by the previously unqualified native dependency
closure; no private checkout was pushed. This is not an approved runnable checkpoint,
so application version/public What's New remain unchanged; Unreleased records scope.

Q remains partial for existing F1 clarity/contrast, complete ordered keyboard/theme/
scaling and owner-shutdown criteria. Save remains S; observation is not atomic staging
freshness. Next evaluate those remaining Q states and route only demonstrated owned
corrections; do not rerun unchanged scale or reopen C3A. App check was up_to_date
26.1023.50603/build22391; no competing active owner was found. C3A, retained fixtures,
failed startup, Root/Reader/probes, Local Only and shared caches stayed untouched.
