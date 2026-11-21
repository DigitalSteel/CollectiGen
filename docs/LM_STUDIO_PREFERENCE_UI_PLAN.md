# AI-05F inert connection preferences in Organizer Setup

2026-11-05. Planning deliverable only. Build AI-05F1 from clean public
`a0c2272aecc369d7108ab345778f2cf7371fb85d`, including the E1/BUG-336
composition fix and DATA-01S2 late-write guard. Private managed settings and
Learning/shared UI changes are not this child's source or authority.

Product fit: let users remember an explicit local-server/model preference through
the existing Setup/settings/recovery owners while retaining current analysis
choices, confirmed facts and externally owned server resources.

## Observable source outcome and ownership

AI-05F1 delivers one source UI workflow: original Setup > AI Tools & Models >
LM Studio Connection > edit > Save Connection > Close > unrelated ordinary
preference save > reopen > Forget Connection > reopen. No connection test,
discovery, authentication, inference, download or resource action is provided.
The source outcome can complete while actual main-window/native/package
acceptance remains open. Do not advertise working LM Studio analysis.

Own new `qt_app/lmstudio_connection_dialog.py`, affected `qt_app/pages.py`
bindings/navigation, focused new public UI tests, affected UI_JOURNEYS contract
and public inventory/append-only source notes. Update a navigation reference
only where that public source actually ships one; do not adopt dirty private
maps or rewrite the private consumer map to claim adoption. Primary owner only.

Pin the actual Setup source from a0c2272a, not root's divergent pages.py. Its
constructor already has injected settings/state/dependency factories. Its
description task navigation explicitly says Style and Model/Device share Save
AI Configuration. Preserve that contract. Its ordinary preference save uses
AppSettings.save; E1 now protects the separate connection extension from that
long-lived object's stale `_extra`. No AppSettings/service change is needed.

Add a named `LM Studio Connection` subsection to the existing AI Tools & Models
task navigation, holding one short status/action card and `Edit Connection…`.
Use the existing subsection/navigation and SettingsNavigator target patterns.
Do not append another form below description controls or add a top-level page.
The existing local description combo and backend factory remain unchanged.

The card says: “Remember a local LM Studio endpoint and preferred model key.
Analysis through LM Studio is not available yet. This does not change your
current AI models.” It exposes the task without making it a recommended startup
step or an AI readiness check. No automatic file/server check on Setup creation.

## Explicit destination and existing services

The dialog takes an explicit `LmStudioConnectionSettings` service, never global
AppState/default-profile discovery. Setup gets a keyword-only connection-settings
path binding defaulting to the existing canonical `core.settings.DEFAULT_SETTINGS_PATH`
alias of core.paths.SETTINGS_PATH, with explicit synthetic injection in tests.
Resolve/construct the inert service only when Edit Connection is chosen; no
normal-profile read during Codex verification. MainWindow's existing SetupPage
call can use that same canonical default without a new profile locator or a
main-window edit. No actual user path is a test fixture.

Use `FeedbackEnabledDialog`, stock line edits, labels, `compact_button`, bounded
window sizing and fixed bottom action/status rows. A small dedicated dialog is
justified by a separate save authority and pending/settlement boundary; no new
settings store, scheduler, transaction, updater or provider framework.

## Frozen visible state contract

| State | Visible decision and actions |
| --- | --- |
| Opening/reading | “Reading saved connection preferences…”; controls and Close held until the bounded read settles. No endpoint request. |
| No saved preference | Empty endpoint; no prefilled discovered/default server. Optional preferred key empty. Save disabled until an edited valid draft; Forget disabled. Explain that a key is a preference, not a loaded model. |
| Saved | Editable endpoint and optional key, “Connection preferences saved. Server and model have not been checked.” Save disabled until dirty; Forget available; Close available. |
| Invalid draft | Static field-level endpoint/key guidance; retain draft. No network validation. Save disabled; Close offers discard/return when dirty. |
| Dirty | “Unsaved connection preferences”; Save Connection is primary, Forget Connection secondary and explicit, Close separate. Existing Setup AI draft remains staged and unchanged. |
| Saving/forgetting | Static “Saving connection preferences…” or “Forgetting connection preferences…” and activity indicator; edit/reload/save/forget/Close held until physical task settlement. No cancellation that could discard a committed result. |
| Stale/recovery refusal | “Preferences changed or need recovery. Reload and review before saving.” Preserve draft, disable Save/Forget; explicit Reload offers discard/return before replacing dirty fields. No retry, merge, reset or recovery replacement. |
| Unsupported/malformed settings | Fixed explanation, Reload and Close only. Never show arbitrary JSON, raw exception, path, endpoint/key diagnostics or unknown fields; no clearing schema as a workaround. |
| Ordinary read/write failure | Fixed safe failure text; retain draft, require explicit reload/review. No automatic retry or success. |

Save returns the service's exact accepted snapshot and updates the visible saved
values after settlement; it does not perform an extra fallible post-save read.
Forget removes only the preference. After accepted Forget, clear both fields and
show “Connection preferences forgotten. The server and models were not changed.”
Never infer that forgetting revokes an external credential or stops a process.

Dirty Close offers Discard Changes and Keep Editing; Keep Editing is default.
No implicit Save on Close, Escape, window close, dialog result or parent return.
Cancel/discard preserves saved settings and the parent Setup AI draft. Failed or
stale Save never resolves pending Close or reports completion.

## Existing worker and settlement reuse

Use `qt_app/workers.py::AsyncCallTask` through `start_qt_delivery_task` and the
existing pool for Observe/Save/Forget. This class's complete/failed signal can
precede its `_finished` event. Retain the task strongly, store the signal outcome,
and use a dialog-owned Qt timer to finalize only after `is_finished()` is true.
No extra worker-wait event loop, processEvents, wait-on-UI-thread, new executor or worker
cancellation for a submitted write. Treat unexpected failure as a static safe
error, never show AsyncCallTask.error or str(exception). Service wrappers return
only typed safe outcomes; snapshot/raw bytes are not logged or attached.

The modal owner cannot close while a submitted settings operation is unsettled.
Retain ownership through result delivery and physical completion; prevent repeat
submission. Do not connect worker cancel to Close or suppress a successful Save
result. On final settled Close, stop the owned timer and release the task.
These rules reuse stock execution and the canonical transaction rather than
inventing another updater, queue or settings write protocol.

## Frozen final validation and evidence levels

Use only isolated synthetic settings/cache/history roots with the exact clean
public source before importing core/Qt. The current public export lacks
tests/test_setup_polish.py even though the private navigation map names it.
Do not copy that dirty/private test or claim it ran. Add focused public tests and
use available public Qt support after checking its exact exported entry points.

Check once after implementation: original Setup visible-control entry into the
dialog; empty/saved/dirty/invalid/stale/malformed/read-error states; Save, unrelated
ordinary save, reopen, Forget and reopen against actual synthetic files; Close/
Escape/discard/Keep Editing; retained parent local-model/AI drafts; artificially
delayed read/write with responsive visible busy state and Close/repeat-submit
refusal until the real stock task is finished. Include write refusal and original
readback restoration through this UI caller. Test no network/provider/secret
lookup and no change to current AI selection or unrelated JSON.

Add planned journey `setup-lmstudio-preferences`; compare mature
`setup-configure-ai-descriptions`, `setup-select-ai-tag-models` and
`rules-ai-preset-setup-return`. Review primary hierarchy, independent Save scope,
keyboard/focus, feedback, long values, full scroll extent and recovery placement
in light/dark synthetic 1080p captures. Keep advanced key entry optional and
clearly declared, with no loaded/model identity claim. Apply New User Workflow
Test and retain findings, exact source/artifacts and review receipt; run the
affected journey review validator. Technical tests alone do not prove clarity.

A standalone/injected dialog is component evidence. An original SetupPage route
in an isolated synthetic host is source UI evidence, not a native main-window
startup/Close or packaged acceptance trial. C3A/Root/Reader/probe restrictions
remain unchanged; no new native probe is authorized by this plan. Any actual
entry states blocked by those limits remain explicitly untested in the journey.

Final source review covers narrow allowlisted export/inventory, unchanged service/
writer/backend dependencies, public commit/push/readback and applicable CI. Reuse
D1/E1 and writer evidence without repeating passing campaigns. Failures of this
contract stay in F1; independent findings go to their stable owners.

## Delivery and next action

AI-05F is private planning/evidence only. AI-05F1 is source implementation/evaluation
of the inert preference UI, routed to the existing `collectigen.media-organizer`
host. Actual private consumer adoption/native main-window, qualified UI/saved
state/recovery/package/signed metadata/feed/assets/README/CI remain open. No
standalone LM Studio module, source-only runtime version, binary or release.

Actual refresh/socket/auth and JIT/eviction-aware exact-model inference require
the previously frozen C/A gates. Do not expose a disabled Check/Run button or
token field suggesting admitted capabilities. Keep current supported local AI
available. No external server, credential, model or user image is accessed here.

Next action: implement F1 from publica0c2272a within the frozen modal/Setup source
boundary; perform its available synthetic checks/review and retain actual native
and packaged criteria separately.
