# Isolated stock Qt picker comparison — SUITE-06D2D2C3A1A

Evaluate complete, 2026-10-27. **Both probes cancelled and exited normally.**
Native accessibility-index targeting differed from the non-native Qt dialog;
correct screenshot-region coordinates cancelled the native dialog. This narrows
the helper/input boundary without diagnosing the historical Reader's hang or
justifying a production picker change.

## Scope and pinned runtime

Used the project interpreter, Python3.13.15, PySide6/Qt6.11.2, Windows platform
plugin. Separate processes and APPDATA/LOCALAPPDATA/USERPROFILE/TEMP/TMP under
the fresh synthetic probe root used the same literal empty folder. Each process
was supervised through its original creator handle. No CollectiGen modules,
archives or catalogs were loaded. The failed native fixture was not opened,
modified, reset, restarted or reused.

Probe scripts, runtime/environment, launch/exit records, events, screenshots and
helper errors are SHA256-pinned in [the result](patches/SUITE-06D2D2C3A1A-comparison.json).
Evidence is under .tmp/release-work/suite06d2d2c3a1a-picker-20261027-1.
The Computer Use window2 API and installed skill package26.1021.31345 were used.
The exposed module resolver returns only the @oai/sky alias; no physical helper
binary hash/version is claimed. App update check reports up to date/build21828.

## Actual interaction matrix

| Boundary | DontUseNativeDialog=True | Native option enabled |
| --- | --- | --- |
| Returned windows | Separate Qt dialog returned and selected directly. | Native dialog appeared inside the parent observation; list_windows returned only probe parent. Two repeated native-dialog accessibility subtrees were observed. |
| Exact folder text | Observed Directory edit27 accepted set_value and displayed exact synthetic path. | Observed Folder edit69 was labelled settable, but set_value returned Cannot set a value for an element that is not settable. No folder was selected. |
| Indexed Cancel | Observed Cancel30 returned result0. | Observed Cancel71 did not cancel; it navigated Up to the owned probe root. This action/outcome mismatch is retained, not counted as a successful Cancel. No further indexed native input was attempted. |
| Screenshot Cancel | Unneeded. | First point used an incorrect parent-relative offset and was rejected as outside949x535 bounds. After refreshing, screenshot-1 region-relative887,503 invoked Cancel and returned result0. This was a coordinate-frame correction, not a blind input retry. |
| Liveness | Qt heartbeat events recorded while dialog was open. | Qt heartbeat events also recorded while native dialog was open; this probe's Qt loop was not wholly stalled. Event recording was bounded, so no uninterrupted timing guarantee is claimed. |
| Finish/Close | Visible Finish probe, window_close/application_exit, creator exit0. | Visible Finish probe, window_close/application_exit, creator exit0. |

Both selections remained empty; the synthetic folder is still empty. No forced
stop, catalog-data mutation, download, install or production change occurred. Native field
typing remains unverified: successful coordinate Cancel does not prove all
native controls work through every helper route.

## Interpretation and review

The comparison shows that stock Qt input works here, while the native composite
observation can yield misleading indexed-action outcomes. Screenshot-region
targeting provided a successful native exit. Do not call a native dialog hung
solely because these indexed inputs fail, and do not replace production pickers
without a production-level requirement and affected checks.

The historical Reader used a parented static getExistingDirectory call. These
probes deliberately used parentless QFileDialog.open with the same stock widget
and only the native option changed. Parent/modality, static versus asynchronous
API, runtime and packaged context remain explicit differences. No historical
cause, schema7 refusal, first-write safety, usable pair or packaged UI acceptance
transfers from these results.

New User Workflow Test for this diagnostic: the ordinary controls explain an
empty synthetic folder, Open and Finish; post-cancel status names the result.
No import or production save is offered. The native action mismatch is a tool
targeting finding, not accepted UI usability. This is one diagnostic state/run
per option, not a theme/1080p/novice product study or a new product journey.

## Next narrow action

**C3A1B: Evaluate the parented static stock native picker with corrected
screenshot-region targeting**, still source-only and synthetic. Reuse this
runtime/supervision and empty-folder boundary; change only parent/API composition
to match the historical call more closely. Pin the parent/dialog observations,
actual region geometry, visible Cancel and ordinary exit. Do not rely on native
indexes now shown to mismatch. No failed-fixture reuse, catalog selection,
archived injection or production patch. If it cannot close, retain its original
owner and record the exact boundary; old forced-stop approvals do not transfer.

Product fit: isolate ordinary entry friction while preserving data, consent,
failure evidence and recovery guards. No public push or Windows build was needed.
