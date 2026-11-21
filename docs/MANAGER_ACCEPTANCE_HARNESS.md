# Unattended native acceptance harness

Owner: `SUITE-02H` under `SUITE-02` in [the roadmap](ROADMAP.md).
This developer tool drives an explicitly bound synthetic Windows application
through accessibility actions. It sends **no keyboard, mouse, clipboard, window
activation or coordinate input**. It does not install hooks, add an application
control server, bypass normal transaction admission, or change runtime packages.

## Reuse decision and boundaries

The existing `native_supervisor_r3.py` and original native scope objects retain
process/Job identity, EOF, workers and handle retirement. Existing Qt entry tests
cover source/component routes. Neither supplies unattended controls for the
already-compiled legacy Reader. Stock Windows UI Automation exposed only the
legacy window/title bar in the inspected environment; stock MSAA `IAccessible`
exposed its Qt control tree. The small PowerShell/.NET interop adapter fills
that specific gap using Windows' existing `oleacc.dll` and Accessibility assembly.
No dependency installation or shipping application change was needed.

Entry points:

- `tools/acceptance/runner.py`: finite plan validation, state waits, saved JSON and
  byte assertions, durable receipts and no-replay policy.
- `tools/acceptance/windows_accessibility.ps1`: exact process path/birth checks,
  process-local visible windows, exact name/role/window selection, default action,
  editable value and ordinary WM_CLOSE dispatch. It never terminates an app.
  Standard native dialogs use stock UI Automation for fixed dialog buttons/edit
  fields; while one is open the underlying Qt tree is not traversed. Shell trees,
  filenames, namespace content and native edit values are excluded. Native
  actions require an exact dialog title and fixture-contained selection path.
- `tools/acceptance/binding.py`: select exactly one currently live process from
  an original supervisor observation. Scope token, original root identity,
  freshness, membership and witnesses are rechecked before every observation or
  action; PID reuse alone cannot grant access.

This replaces interactive remote control for supported semantic workflows. It
still needs an accessible Windows session and suitable process-access permissions;
it is not a service-session or locked-desktop qualification. Run under the same
approved account/integrity boundary as the owned fixture. Permission failure is
a hold, not permission to change security settings or use another process.

## Running one stage

Use the project interpreter from the repository. First create a binding from the
**current** original supervisor, never a copied historical PID:

```powershell
.\.venv\Scripts\python.exe -m tools.acceptance.binding --status ABSOLUTE_STATUS_JSON --scope ORIGINAL_SCOPE --program-relative Apps/COMPONENT/VERSION/PROGRAM.exe --output NEW_BINDING_JSON
```

Use that JSON object as `binding` in a plan with these fields:

```json
{
  "schema_version": 1,
  "binding": {},
  "preserve": ["Data/qualification-sentinel.json"],
  "steps": [
    {"id":"ready", "operation":"wait", "selector":{"name":"Open Tag Database", "role":43}, "timeout":30},
    {"id":"before", "operation":"snapshot"},
    {"id":"unchanged", "operation":"assert_preserved"}
  ]
}
```

The empty binding above is a placeholder and is deliberately invalid. Insert
the full generated object. The explicit root must contain the hash-bound
`Data/qualification-sentinel.json` with `synthetic: true`, and the bound executable
must be inside that root. The marker is a synthetic-fixture check, not a security
authentication mechanism or permission to inspect arbitrary data.

```powershell
.\.venv\Scripts\python.exe -m tools.acceptance.runner --plan PLAN_JSON --output NEW_ABSOLUTE_EVIDENCE_DIRECTORY
```

Names and roles come from a retained `snapshot`, not guesses. Common MSAA roles
are button 43, editable text 42 and static text 41; top-level client/window roles
vary. Use the optional exact `window` title to distinguish a dialog. Multiple
matches hold. Each `invoke`, `set_value` or `close` must be followed by `wait`,
`assert_json` or `assert_preserved`; dispatch is not completion. `wait` can also
assert an exact `value`. `assert_json` checks an expected nested subset against
one explicit fixture-relative file; unrelated future fields remain permitted.
Add every protected participant explicitly to `preserve` before a transaction.

Plans contain at most 100 steps, each wait at most 60 seconds, and one stage at
most 15 minutes plus its final bounded helper call. Each helper has a 12-second
deadline. Break a multi-process handoff into finite stages: bind the current
Manager, run its reviewed action, let the original supervisor witness the Reader,
then generate a fresh binding for that exact Reader. After normal Close, bind
the newly admitted Manager from the same original scope. No name-based process
adoption or automatic inference retry occurs.

## Failure and evidence

Before dispatch the runner durably records an attempt. Helper timeout or failure
leaves a held receipt and never retries the action. A timeout cannot establish
whether an operation saved; reconcile the original application authority before
a separately reviewed continuation. Existing output directories are refused, so
a rerun cannot overwrite evidence or silently replay the plan. Only the helper
process is bounded by the subprocess deadline; the application's original owner
remains alive. Normal Close still runs the application's ordinary close guards.

Each receipt pins the plan, runner and adapter, records the process binding,
observed trees, per-step outcome and protected-file hashes. Saved-state and
external-control evidence are distinct from visual-layout, user comprehension,
exact packaged release and original Job/EOF retirement qualification. This tool
does not claim those latter gates. Keep the existing UI review and lifecycle
receipts; do not substitute accessibility text for pixels or physical drain.

## Verification — October 24, 2026

Modal accessibility actions may report an uncertain result after opening a
dialog. Keep that attempt held; use a separate observation-only stage to establish
the expected dialog before continuing, never repeat the opening action. Catalog
locks can prevent byte read-back during use. Retain that held check and verify
after ordinary Close and supervisor-confirmed Reader exit; never weaken locks.

Focused deterministic tests cover no replay after uncertain dispatch, ambiguous
selectors, finite waits, invalid scopes/paths, changed fixture markers, preserved
bytes, saved JSON, stale/foreign supervisor observations and live witness ambiguity.

The opt-in native test compiles the small checked-in C# fixture using the existing
Windows .NET compiler. It displays without activation, saves `alpha`, changes the
draft to `beta`, cancels back to `alpha`, rejects duplicate buttons, refuses a
wrong process birth identity, preserves the protected file and ordinarily exits 0:

```powershell
$env:COLLECTIGEN_ACCEPTANCE_NATIVE='1'
.\.venv\Scripts\python.exe -m pytest tests/test_acceptance_windows_native.py -q --basetemp NEW_DISPOSABLE_TEST_DIRECTORY
```

Use a new test directory each time; never point pytest's `--basetemp` at retained
evidence, a live fixture, or user data. Failed fixtures retain their binding for
reviewed normal Close; the test never force-kills them. The native fixture proves
the accessibility adapter, not CollectiGen transaction correctness. A separate
read-only proof identified the actual packaged legacy Qt Reader's complete tree
and `Open Tag Database` control without desktop input. `SUITE-02` still owns its
real update/rollback and original retirement matrix.

The later native-picker regression verifies exact-title enforcement, unsafe path
refusal, omission of shell namespace/edit values, modal outcome reconciliation
without replay and ordinary Cancel. Its 17 focused/native checks pass in 29.45
seconds. The actual legacy Reader then opened the exact synthetic catalog (two
matching Tags), closed normally and automatically returned to a distinct admitted
Manager. The original supervisor observes the Reader no longer in its Job; all
29 protected catalog files read back unchanged. This is one bounded Reader
stage, not the remaining repeat-update/rollback acceptance.

## Signed-update continuation — October 25, 2026

The retained original Manager completed one signed Reader 0.3.1 update without
input control. Its confirmation dispatch reported a COM error; observation showed
the original worker progressing, so confirmation was not repeated. Saved-state
acceptance must use `manager_reader_settings_path` from the tested source: in
this legacy-origin fixture the authority is `Data/Encyclopedia/settings.json`,
while `Data/Manager/settings.json` deliberately retains the historical selection.
The initial incorrect-sidecar assertion remains failed evidence; corrected
canonical read-back passes. All 29 catalog and 204 old Reader rollback files are
unchanged. Ordinary Manager Close fully retired the original scope with exit 0,
Job zero, EOF/drain and settled worker. Evidence is retained under
`.tmp/hourly-suite02-20261025-0148`. This stage does not establish Reader 0.3.1
health, named rollback, pixel layout or overall `SUITE-02` completion. Resume with
a fresh supervisor-owned final/upgrade scope, not the retired process identity.

### Updated Reader health stage

The next fresh original scope exercised Reader 0.3.1 through Launch, Prepare
Reader and Close Manager/open Reader, loaded the generated two-Tag catalog,
ordinarily closed the Reader and automatically returned to a distinct Manager.
The canonical transaction is `healthy`; all 29 catalog and 204 retained rollback
files are unchanged. Final normal Manager Close fully retired the original
scope, exit 0, Job zero and output EOF/drain with no worker remaining. Evidence:
`.tmp/hourly-suite02-20261025-0218`. The first 45-second return observation was
inconclusive; Manager birth followed the Close receipt by 63.61 seconds without
a repeated launch. `SUITE-02P` evaluates that interval from retained evidence;
no blank-screen, deadlock or performance cause is inferred. Named rollback and
packaged visual/rejection gates remain open. The next exact original-scope
request is retained in `RESUME.json`; retired process identities cannot be reused.

### Named rollback and restored Reader usability

The next connected synthetic workflow exercised the exact Restore Reader
0.2.2-alpha.1 label and separate confirmation, verified the restored saved
connection and retired the original Manager before fresh admission. The existing
recovery engine archives the rolled-back 0.3.1 transaction and reinstates its
prior healthy 0.2.2 journal; do not assert that the active journal must remain
`rolled_back`. The restored Reader opened the generated two-Tag catalog, closed
normally and automatically returned to a distinct Manager. Final Manager Close
retired both new scopes completely; all five retained scopes have exit 0 and
complete original evidence. All 29 catalog and 204 old Reader files remain exact,
as do unknown Manager fields. Evidence: `.tmp/hourly-suite02-20261025-0248`.
One transient release-tree COM observation hold is retained without entry/action
replay. The restored return interval is 12.78 seconds versus the retained 63.61
seconds for the updated Reader; `SUITE-02P` owns attribution. Rejection-matrix
reconciliation and affected packaged visual criteria remain open; no publication
or overall suite acceptance follows from these semantic/native results.

The [current acceptance ledger](MANAGER_ACCEPTANCE_STATUS.md) now reconciles the
frozen criteria, exact artifact names, retained refusal tests and remaining
packaged review. Its bounded original-custody timeline attribution completes the
`SUITE-02P` planning outcome; no speculative runtime fix or repeated native tamper
run is added. Semantic/native results still do not substitute for pixel geometry
or delayed-feedback review. Original evidence and its stated limits are retained.

### Isolated target-window capture — BUG-319 / SUITE-02H2

Do not use the stock `@oai/sky` screenshot path for target isolation: a foreground
overlay entered a supposedly original-bound capture. Its generated local image
and hash receipt were removed; aggregate failure information remains. Prior
unobscured stock captures remain bounded layout evidence, not occlusion proof.

Use the existing runner's finite capture step:

```json
{"id":"target-surface","operation":"capture","window":"CollectiGen Suite Manager"}
```

`tools/acceptance/window_capture.ps1` enumerates only visible windows in the exact
bound process, requires one exact title and refuses native shell/file dialogs.
It uses the selected window's own rendering surface, never a desktop/foreground
copy or fallback. Window identity, geometry and DPI are checked before/after;
minimized, unavailable, changed or oversized surfaces hold. The helper uses the
target window's DPI awareness context and restores its prior thread context.
Native PNG bytes are verified and pinned in the fresh output folder; encoded
pixels are omitted from JSON receipts. Capture is observation, not visual acceptance.

Geometry is explicitly in `window_dpi_context` raster coordinates with target DPI;
compare like contexts rather than treating all unaware and per-monitor-aware
windows as the same physical-screen space. The initial clipped Qt capture and
incorrect universal-physical-context fixture result remain failed evidence. The
corrected full Qt surface is 3866×2090 at DPI 192. No crop/scale or app change was
used. A separate synthetic occluder is fully excluded from the target PNG; the
native fixture also refuses its real foreign-process window, wrong birth and
native dialogs and closes normally. Final evidence: 24 unit checks plus one
native case, `native-qualified.xml` and `qt-target-dpi-qualified` under
`.tmp/hourly-suite02-20261025-0418`. All nine original native scopes are retired.
The provider itself is still withdrawn; its upstream behavior was not repaired.

This uses Microsoft's documented [PrintWindow target rendering](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow)
and [thread DPI context](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setthreaddpiawarenesscontext)
mechanisms. Their presence alone is not qualification: the synthetic occlusion
and exact Qt proof are retained separately. Other renderers, scales, locked/service
sessions and complete Reader-return journey acceptance are not inferred. Resume
that existing workflow with the new capture operation; do not add another engine.

### Actual packaged Reader return recipe — SUITE-02R

`tests/test_acceptance_windows_native.py::test_packaged_reader_return_geometry_and_feedback`
is an opt-in real package test, distinct from the disposable C# qualification.
Set `COLLECTIGEN_ACCEPTANCE_NATIVE=1` and
`COLLECTIGEN_ACCEPTANCE_RETURN_PROFILE` to an explicit generated JSON profile
under this repository's `.tmp`. Required fields are absolute `status_path`,
`manifest_path`, `output`, plus `scope`, `manifest_sha256` and `version`.
The original supervisor must already own that exact generated upgrade scope;
the test never starts/adopts an owner or installs a package. Output must be fresh.

It waits for visible controls after process birth, follows Launch/Prepare/open,
captures the Reader, closes normally, observes original custody feedback, and
checks returned Manager geometry/page, saved selection, protected catalog pins
and complete original retirement. Failed or uncertain actions are never replayed.
The optional `continue_from` accepts only the specifically validated read-only
Reader capture hold with matching original scope and pinned passed prior stages;
it is not a general retry mechanism. Other holds require explicit reconciliation.

The first qualified profile/actual JUnit is retained under
`.tmp/hourly-suite02-20261025-0456`; 1 passed in 85.19 s. Two earlier readiness
holds and their normal settlement are retained separately. Existing shared
`RootTaskProgress` supplied visible finishing feedback. Pytest proves the bounded
route, not full visual/novice/hardware acceptance; pinned heuristic review remains
partial for its named untested keyboard/scales and delayed-operation criteria.

### Retained-source delayed progress review — SUITE-02F

Run `tests/test_reader_progress_acceptance.py` directly with the project Python.
Set `COLLECTIGEN_READER_REVIEW_SOURCE` to the explicit retained source cohort and
`COLLECTIGEN_READER_REVIEW_OUTPUT` to a fresh `.tmp` child whose parent exists.
Its canonical entry binds the retained fixture after stock conftest profile
isolation; ordinary pytest without both variables skips, and wrong source
identity fails. Direct fixture preload before conftest is invalid. No managed
dependency changes are needed. JUnit is written beside the fresh capture folder.

This reuses the original Future/confirmation/fixture helpers and exact panel,
blocks synthetic work deliberately, verifies timer/elapsed/activity response,
and captures both themes. It is source-component evidence with unsigned inert
packages; never treat it as real packaged update/rollback or native worker timing.
Final example and pinned review: `.tmp/hourly-suite02-20261025-0606`.
