# Selected Manager catalog transaction acceptance

Roadmap owner: `SUITE-05`; planning child `SUITE-05A`; execution child `SUITE-05B`.
Frozen on 2026-10-25 after `SUITE-04` selected-entry closure. This is a planning
deliverable, not new native transaction evidence or a request for another review.

## Outcome and reuse decision

Qualify one generated catalog through the original non-demo Manager entry:
connect an explicitly selected generated source/catalog, review and apply one
approved synthetic Pack, reopen saved authority, reject a stale review, and
explicitly recover one selected interrupted receipt without overwriting a later
correction. Preserve the original process, worker and publication ownership.

Current source already supplies the needed service boundaries:

- `suite_core/manager/__main__.py::main` obtains its ordinary controller from the
  canonical Encyclopedia workspace/catalog host when no controller, workspace or
  disposable binding is supplied. Its alternate explicit-binding branch constructs
  `TagDatabaseController` directly. Qualify the ordinary workspace/catalog-host
  branch and record which branch actually ran; do not silently substitute the
  fallback or an injected controller.
- `suite_core/manager/tag_database_ui.py` exposes connection review/confirmation,
  saved reopening and content operations; its controller `_connect` calls
  `core/tag_catalog_connection.py` from the existing background executor.
- `core/tag_catalog_connection.py` composes canonical native initialization,
  source/settings pins, `NativeTagCatalogAdapter`, saved publication and
  `TagCatalogTransactions`. `core/catalog_admission.py` owns identity/history
  admission and pending-write holds; `core/knowledge_pack.py` owns native writes,
  backup receipts and selected recovery. Reuse them unchanged unless a specific
  failing acceptance criterion demonstrates a defect.
- `tests/test_tag_catalog_connection.py` already covers native generated
  connection, interrupted import, saved reopening and explicit recovery.
  `suite_core/tests/test_tag_database_window.py` exercises seven Qt scenarios,
  but its hash-bound wrapper injects a generated controller into `create_window`
  and excludes `suite_core.manager.__main__`. It is connected synthetic/component
  evidence. Do not rerun it and relabel it original-entry acceptance.
- `tools/acceptance/runner.py`, `binding.py` and
  `windows_accessibility.ps1` already supply retained-process semantic controls,
  saved assertions and no-replay receipts. Try their stock operation path first;
  do not create another application control server or remote-control loop.

Unmet requirement: one source-pinned original-entry observation with the real
controller construction and exact saved/reopened transaction authority. Any
additional probe code must fill only a demonstrated observation/admission gap;
fixture audit restrictions must remain intact. Existing producer processes may
create explicit synthetic output before a separately admitted original entry;
do not weaken their no-native-startup audit to reuse an injected fixture.

## Scope and frozen checks

Single owner in this chat, no new agent or parallel mutation. Initial ownership:
an exact generated plan/receipt under `.tmp`, this contract and roadmap evidence.
Application/service edits are conditional on a reproducible in-scope failure,
with a change-to-check map before editing. Pin the immediate source owners and
fixtures in the retained planning receipt before execution; changed pins require
bounded revalidation, not silently inherited evidence.

Use only new synthetic source, catalog, settings, publication and backup zones.
No live/default catalog discovery, Local Only reads, private source borrowing,
model execution, dependency installation or production profile writes. Retain
source hashes, package/receipt identities, preimages, exact paths and owner
retirement evidence. Public source export remains a separate clean allowlist
step if application bytes change; never push the dirty shared checkout.

Acceptance for `SUITE-05B` is one connected transaction boundary:

1. Original non-demo entry creates its own workspace/catalog host and retained
   controller/executor from explicit generated settings; record original
   process/module identities. The stock
   source/producer admission must pass before any native launch. Missing
   prerequisites hold this criterion with an exact reason.
2. Use visible controls from Databases to review the source, destination and
   creation decision; confirm that exact review. Preparation is read-only.
   Reopen the saved connection and independently decode its catalog incarnation,
   source pins, retained unknown settings and publication identity.
3. Review one synthetic Pack and apply the current token once. Compare native
   saved participants, receipt, release tracking and publication; reopen through
   the original entry. Preserve original user records and unknown fields.
4. Change one generated authority after preview; the stale Apply must refuse
   before writes and retain later corrections. An unknown submission or failed
   publication never triggers another Apply; use existing observation/reload.
5. One deterministic, fixture-contained interruption leaves an exact selected
   receipt and ordinary-admission hold. Pin its before/after state and original
   owner retirement. Reopen and recover only that receipt through the existing
   route. Verify forward recovery, later-correction protection, saved authority
   and publication. Do not simulate success by replacing the transaction service
   or infer physical cleanup from a returned Future.
6. Normal Close drains original workers/executor and retires the original
   process. Preserve failed evidence and recovery artifacts; no global kill,
   automatic retry, ordinary inverse or completed-Pack Undo.

Proportional checks: reuse hash-matching existing component results, otherwise
run only the affected connection/admission/native transaction tests. Execute the
one original-entry scenario and its defined failure branches once after admission;
diagnose failures before retries. No full-suite, model or packaging campaign is
triggered by planning. Package-specific acceptance is separate unless execution
selects a packaged target and pins that target explicitly.

Affected UI contract is `manager-tag-database-review` in `docs/UI_JOURNEYS.json`.
At actual UI inspection apply collectigen-ui-review, compare mature Manager
Databases hierarchy, and retain first-use/recovery findings and reviewed capture
identities. Technical or injected UI tests do not establish novice comprehension.
Untested keyboard/DPI and full journey states stay partial. Planning inspects no
screen and claims no visual review.

## Evaluation and stop boundary

This plan reuses existing writers, identity codecs, lifecycle and semantic tools;
no custom runtime/service is justified by current evidence. No new independent
bug was established. Identity enrollment for arbitrary existing catalogs,
completed-Pack Undo (`SUITE-06`), Organizer/Encyclopedia editing (`SUITE-07`),
diagnostic activation, public default clearance and acquisition retain their
separate owners. Discovering a prerequisite requires a concrete linked finding,
not automatically expanding this transaction into migration or refactoring.

`SUITE-05A` ends with this contract and source pin receipt. `SUITE-05B` owns
execution and evaluation against the six frozen criteria. Start with admitting
one generated source/settings/empty catalog through the stock original-entry
path; stop at a concrete admission blocker before any mutation if it fails.
Do not mark `SUITE-05` complete until the owning-host outcome passes. Product
fit: make optional vocabulary installation/recovery predictable using canonical
catalog services while preserving corrections, private data and explicit review.

Planning validation: document/link audit passes. The global navigation validator
is not clean because this shared checkout has pre-existing untracked/invalid map
targets. With only the two reviewed entry/host source paths and this new contract
explicitly admitted, before/after validation retains 628 identical errors and
introduces none. Detailed baseline/current logs and source pins are retained in
`.tmp/hourly-suite04b4-20261025-1213/catalog-plan`; this is scoped map evidence,
not global map acceptance or authority to absorb unrelated source work.

## SUITE-05B native execution — 2026-10-25

The original non-demo Manager source entry was called through its existing
`entry_probe` observer. No controller, workspace, disposable binding, writer,
AppState or QApplication was replaced. Ordinary main constructed the retained
EncyclopediaCatalogHost/controller/shared executor from explicit generated
settings. All 17 planning source pins remain unchanged. This is source-native
evidence on Manager's current source, not a compiled/public Manager release.

Stock synthetic Foundation input and the stock producer created one admitted
source packet. Read-only connection preflight left its recipient absent and
settings unchanged. Python audit hooks denied project data, external user reads,
external writes, network and subprocesses. Temp paths were explicitly isolated
after the first preparation guard correctly refused a default external temp
write. No protected data was read. The stock accessibility adapter refused the
project interpreter outside the generated fixture (`executable_outside_fixture`);
the probe used Qt events within the original process and its existing observer
hook rather than expanding the binding root or remotely controlling the desktop.

Visible Databases navigation, source/catalog/create review and exact confirmation
created the primary catalog. Preview and one visible Apply saved the approved
synthetic release. A separately launched original entry opened the saved
connection; every catalog file hash matched. Unknown settings survived. Separate
disposable stale/interruption branches use the same admitted source so the
successful installed target remains immutable evidence; no live catalog is used.

Stale preview rejection retained a later synthetic user correction and created
no import receipt. Another branch injected one failure after a real default
write and one failure of its rollback, restricted to the exact generated catalog.
The original service retained a pending receipt and blocked ordinary work.
After original retirement, selected recovery refused a later synthetic correction
with every catalog data hash and the receipt unchanged. Only after verifying
that no mutation occurred was that injected correction removed from its exact
retained preimage. A fresh original entry explicitly recovered the same receipt:
its status is `restored`; catalog identity and original user bytes are unchanged.
This is selected forward recovery, not completed-Pack Undo or production rollback.

Five accepted native executions have explicit original PIDs and zero final
host/controller/executor holds; their parent execution tools report process exit.
No worker or application was forcibly stopped. Observer failures remain failed:
an incorrect host property after Close, a checkbox hit outside its indicator,
a callback-local variable, and a second recovery action attempted before refresh.
The latter retained valid no-mutation guard evidence but is not a whole-run pass.
Fresh corrected observations, or the explicitly removed generated fault, justify
continuation; no uncertain Apply was retried. EVALUATION.json independently checks
saved/reopened hashes, no stale receipt, source packet immutability, selected
receipt status, identity and restored user bytes.

Inspected generated native captures use dark 1920x1060 logical at DPR2, clamped
by the available work area. They preserve mature Manager navigation, explicit
confirmation, saved/recovered status and disabled unavailable recovery actions.
The New User Workflow Test remains partial: generic stale status suggests
recovery even with no receipt (`SUITE-05C`, low severity), repeated observations
and a large empty details region crowd the long page (`UI-06`). Full expert,
keyboard/other scale and deliberately delayed feedback states remain untested.
Actual native JSON is not registered-test/JUnit provenance. The required
`manager-tag-database-review` source_component validator correctly reports
incomplete evidence in UI_GATE.json; it was not waived or called passed.

B's six native functional criteria are demonstrated, but B and SUITE-05 remain
in Evaluate until the applicable review/evidence boundary is resolved. B1 owns
one reusable original-entry recipe; C owns only stale next-action wording.
Neither authorizes a page redesign or replaying unchanged native tests. Broader
UI journey, compiled packaging, hardware/model and user acceptance remain open.

Product fit: qualify optional vocabulary installation and guarded recovery using
the existing catalog, admission, worker and publication services. No application
bytes changed, deployment, version bump, binary publication or GitHub push was
needed. All unrelated dirty work is preserved. Evidence:
`.tmp/hourly-suite05b-20261025-1243` (EVALUATION.json, pinned native receipts,
source pins, failed observer records, capture review and UI_GATE.json).

## SUITE-05C status patch — 2026-10-25

The controller's failed-operation guidance now follows its current observation.
Without an admitted pending receipt, refresh observations then request a fresh
review. With a current pending receipt, selected recovery remains available.
Uncaught worker failures first require refreshed observations rather than implying
that recovery evidence exists. Saved-write failures retain the original
do-not-apply-again warning. No transaction, admission, writer, executor or UI
layout was replaced. Product fit: give the next safe action without encouraging
recovery of a nonexistent import or replay of a saved write.

Eight direct consumer checks pass, including current/unknown/pending/no-receipt
combinations and original saved-outcome guards. The first added fixture omitted
the required selected host root; two cases correctly refused it. Its failed
JUnit remains retained, followed by the corrected fixture's eight passing cases.
The coarse planner maps the controller to 198 modules; that does not justify
replaying the full Manager suite for this settled status projection. Exact
focused coverage plus the two affected original-entry states is the check map.

The qualified public Manager 0.6.0 source has the exact controller preimage.
The isolated default-free export applies only this runtime delta, direct tests,
Manager patch identity/notes and source-checkpoint documentation. All other copied
public-source bytes match their retained inventory. Manager version, manifest,
history and What's New agree at `0.6.1-alpha.1`; the private checkout's older
unrelated Manager metadata is not overwritten. All 932 Python files compile,
the export's eight consumer tests pass, and all 1002 staged blobs match inventory.
Stock inventory/privacy checks pass. Inherited exact-source/upstream whitespace
warnings are retained; changed/added inputs have no whitespace findings.
Catalog resources/runtime binaries are omitted with explicit companion limits;
this is neither a runnable distribution nor a complete binary source companion.

Original non-demo main in the exact export constructed its own catalog host,
controller and executor. One stale branch retained the later correction and
displayed refresh/new-review guidance; one bounded write/rollback-failure branch
retained a real pending receipt and displayed selected recovery guidance. Each
normal Close drained original work and its test process retired. The generated
pending receipt is intentionally retained as test evidence, not active work or
an unresolved production owner. New tests produce actual JUnit. No forbidden
data read, network, model, dependency or production profile operation occurred.

Initial pytest-child runs inherited conftest's offscreen Qt platform; string and
transaction checks passed but captured glyphs were unreadable. They are not
visual acceptance. Fresh Windows-platform runs with admitted system Segoe UI and
dark theme produce readable native 1920x1060 logical DPR2 captures. This changed
only the harness context, not application font/theme code or security settings.
The inspected status lines fit, preserve original failure reasons and match
disabled/no-receipt versus enabled/pending-receipt controls. Existing Manager
hierarchy and version disclosure remain unchanged.

The required full `manager-tag-database-review` source-component receipt remains
partial: broader expert/keyboard/scale states are untested, and the validator's
JUnit classname-to-path reconstruction does not preserve the leading `.tmp`
segment of these actual temporary test paths. Native JUnit and captures are
pinned unchanged; no synthetic passing result is substituted. B1 owns one
canonical original-entry runner/test recipe and that exact provenance integration;
UI-06 retains broader journey/clutter work. C's status implementation is qualified
and published, but its formal full-journey acceptance and B remain open. Do not
repeat unchanged native scenarios or expand this fix into a page redesign.

Public [source commit 54b22d84c2f0fa50132836ba73c82473ec75b582](https://github.com/DigitalSteel/CollectiGen/commit/54b22d84c2f0fa50132836ba73c82473ec75b582)
is pushed/read back on `codex/manager-stale-review-guidance-20261025`.
Inventory SHA256:
`13cc6350f29aab2bed9204e820ef390f58f6b69cbea7d66ed9aa6f3968effed6`.
GitHub reports no statuses, check runs or Actions runs for this commit; this is
absent CI evidence. No default-branch change, tag, binary release or managed
runtime change occurred. Verified preimages and reverse-apply check retain
scoped source recovery. Root application/test baselines remain untracked/mixed;
only the applied delta is checkpointed in `docs/patches/SUITE-05C-stale-guidance.patch`
and its hash companion. Narrow root code changes are not a private-history push.

Evidence: `.tmp/hourly-suite05c-20261025-1313`, including qualification/JUnit,
Windows receipts/captures, offscreen disposition, staged-blob checks, UI findings,
UI_GATE/UI_CLI_GATE and EVALUATION. Next: B1's canonical guarded recipe/provenance
integration, without replacing stock services or weakening fixture audit.

## SUITE-05B1 canonical recipe and evidence integration — 2026-10-25

The concrete planning boundary selected one finite stale-review source route.
`tools/acceptance/manager_catalog_recipe.py` reuses the existing stdlib workspace
guard, public inventory checks, selected source profile isolation and original
Manager observer hook. It accepts only an exact pinned recipe, a default-free
Manager export, generated input receipt, interpreter identity and fresh disjoint
fixture. It refuses stale/extra inputs, metadata mismatches, protected/redirected
paths and occupied/overlapping targets before creating output. Check-only is the
default. No source controller, host, storage, writer, QApplication or executor is
replaced. The stock accessibility binding remains narrow and unchanged.

The parent owns one fresh isolated worker until normal exit; no historical PID
is adopted and no timeout kills original work. The worker binds a new synthetic
profile/temp/catalog and actual Windows Qt context, rejects external writes,
protected data, network, child processes and redirects, and verifies every
loaded application module originates in the selected export. It navigates through
visible controls, reviews/confirms the exact connection, previews the Pack,
injects one explicitly fixture-only later correction, attempts Apply once and
requires stale refusal, no receipt and preserved correction/settings/source.
Original host/controller/executor drain and original child retirement are
recorded separately from successful exit. Exit alone cannot pass the oracle.

The final canonical `tests/test_manager_catalog_recipe.py` native test passes
with actual JUnit and readable 1920x1060 logical DPR2 Windows dark captures.
Twenty-one admission/oracle cases pass; native execution skips without explicit
environment pins. Combined with the UI evidence tests, 54 checks pass plus that
one opt-in skip. Seventy-four routing checks and the full registry audit pass.
An earlier successful native prototype is retained but not substituted for the
final parent/oracle-hardened run. No application behavior/version changed.

Inspection also confirmed the existing review path bug: converting JUnit's dots
to slashes turns `.tmp/...` into `/tmp/...`. The narrow validator correction
compares the declared path's encoded JUnit identity. Regression checks accept
the literal-dot path and reject dropped dots, wrong prefixes and another
module's matching basename. Actual native JUnit and the C receipts were not
edited. Their test references now bind. This repairs evidence handling; it does
not invent novice acceptance or erase untested states. The canonical review and
retained-C recheck remain incomplete only for their explicitly broader untested
journey/partial-review boundaries. Those original failure records remain intact.

The suite registry lists the new source-entry gate and canonical acceptance
test under the existing tooling suite. The named command and input/authority
contract are in [the recipe guide](MANAGER_CATALOG_RECIPE.md). The full component
public snapshot omits the private full-workspace registry/UI tool; it supplies
their exact reversible integration delta with preimage hashes. This prevents
transplanting unrelated mixed-file baselines. Root metadata/code edits outside
the new owned files remain pinned as applied deltas.

The isolated export compiles 935 Python files and independently passes all 21
admission/oracle tests (native opt-in skipped). All 1008 staged blobs match its
inventory; stock inventory/privacy checks pass and all application bytes remain
identical to source Manager 0.6.1. Raw Git whitespace output retains inherited
source/upstream spacing plus two required blank-context markers in the valid
reverse-checked unified diff. These are reviewed diff data, not changed code
whitespace. No code/document formatting defect is suppressed.

Public [harness source 80ff366c49caf0795850c2ba4278f992121a93be](https://github.com/DigitalSteel/CollectiGen/commit/80ff366c49caf0795850c2ba4278f992121a93be)
is pushed/read back on `codex/manager-catalog-recipe-20261025`. Inventory SHA256:
`95735884a48296e70255ee6bd8ca7f4830f798e78ee5af83aac1dc046ffea33b`.
GitHub reports zero statuses/check/Actions runs, not CI success. No new binary,
tag, default-branch, dependency, model or production deployment occurs. Verified
preimages and the unchanged source cohort retain scoped recovery; fresh generated
targets never replace a user profile. Product fit: make one original catalog
failure route repeatable and accountable using existing services and private-data
boundaries. This is developer qualification, not a new app version or all-suite
acceptance. B1 is complete; B and C retain their separate broader review status.

Evidence: `.tmp/hourly-suite05b1-20261025-1343`, including final native receipt/
JUnit, focused/routing results, registry audit, pinned source/captures, public
qualification/staging and retained receipt recheck. Next: evaluate the remaining
affected Manager journey state against the original contract, keeping UI-06
expert/keyboard/scale work explicit instead of retrying unchanged transactions.

## SUITE-05C bounded completion and B preservation correction — 2026-10-25

Scope correction: C requires truthful settled failure guidance and focused
consumer/visible-state review. It does not require page redesign or completion
of every Manager journey state. The old full-journey receipts remain partial.
Rechecking one previously unwitnessed worker-refusal state found a real C defect:
without a connection, Refresh was disabled but the status recommended it. The
connection review/confirm/open exception path now names source, catalog folder
and creation choice, then Review connection. The stale/pending completion branch
and saved-write/no-reapply warning remain unchanged. No transaction semantics
or command placement changed; existing presentation is reused.

Eleven focused consumer checks pass. The exact isolated source 0.6.2 compiles
935 Python files and passes 32 consumer/admission checks with one native opt-in
skip. Its original non-demo Windows main independently shows the corrected held
status with enabled Review connection/disabled Refresh, no created catalog,
unchanged unknown settings and normal original owner drain/process retirement.
The readable native dark DPR2 frame was inspected. The initial 0.6.1 refusal
backend pass is retained as visually rejected guidance, not erased. The two
earlier 0.6.1 stale/pending frames and actual JUnit are reused at their true source
identity because the relevant completion branch and presentation are unchanged.
`UI_REVIEW.json` and the named `manager-tag-database-review` validator accept
only those three settled source-component states. This is a Codex heuristic
review, not a novice study or whole-journey/packaged acceptance. Existing large
details area and generic content/recovery helper wording remain UI-06 findings.

Public source [7928d22c4b07f989c2e113810de069d747f87d38](https://github.com/DigitalSteel/CollectiGen/commit/7928d22c4b07f989c2e113810de069d747f87d38)
is pushed/read back on `codex/manager-connection-guidance-20261025`. Inventory
SHA256: `fb551720b958c92f64763f5de9ce49c41c219cfc9efb93bd6da9ac491b17ed31`.
All 1008 staged source blobs match the allowlisted inventory; privacy checks and
version/manifest/history/notes parity pass. No CI statuses, check runs or Actions
runs exist for this commit; that is no CI evidence. This is a source checkpoint,
not a new binary, tag, default branch or production deployment. Exact application
and test deltas plus preimage hashes are retained in
`docs/patches/SUITE-05C-connection-guidance.patch` and its JSON. Reverse-apply
checks pass. Private checkout Manager metadata and unrelated work are preserved.

B's historical assertion that all six native criteria were witnessed is too
broad: its successful Apply started with zero user tags and no seeded native
unknown fields. The empty user-file byte comparison, unknown settings, and
later corrections preserved during refused operations remain valid facts; they
do not witness a nonempty personal record surviving a successful Apply. This
is an existing criterion 3 evidence gap, not a new product requirement. Retain
all raw evidence and close only C. B and the full journey remain incomplete.

## SUITE-05B2 frozen plan: one personal native preservation witness

Outcome: before one successful default-content Apply, prepare one synthetic
personal category/tag with stable identity, properties and future top/per-record
native fields. Require their exact protected file bytes and decoded values to
survive Apply and separate original saved reopening. Reuse CategoryRegistry.add/
save_user, TagDatabase.add_known_tag/save_verified, existing future-field fixtures
and the native atomic serializer. `tests/test_tag_catalog_connection.py`'s
`_reload_corrected` is the stock seed/reload precedent; inspect its exact current
fields rather than inventing a schema. Seed preparation alone is component
evidence, not visible editing acceptance.

Plan/Implement/Evaluate boundary: this section and the pinned B2 plan are the
planning deliverable. B2 owns the subsequent canonical recipe/test extension;
do not silently add application implementation to planning. Intended ownership:
`tools/acceptance/manager_catalog_recipe.py`, its direct test, this contract and
roadmap. One coordinator, no competing owner or parallel mutation. Before coding,
inspect the actual stock preparation/oracle path and name any unmet requirement.
No new application service/control server, native schema or broad harness rebuild.

Use source 0.6.2's pinned public inventory and an explicitly admitted synthetic
source packet/interpreter. Never weaken fresh-disjoint-target or privacy guards.
Prepare the nonempty personal store in the fixture, use visible original Reload
saved catalog before preview to refresh session/publication, then visible exact
review/Apply once. Verify expected default participants, one receipt, release
tracking and publication while personal files remain byte-identical; independently
decode stable IDs, note/properties and unknown fields. A separate original entry
must reopen those same bytes. Normal Close must drain original host/controller/
executor and retire the exact child. Pin before/after source, artifact and input
identities; retain actual JUnit, captures and no-write failures. Test the oracle
with deliberate lost/changed personal-field results so an empty fixture cannot
pass again. Missing native execution is incomplete, never automatic success.

Checks: focused canonical recipe/oracle tests, affected native serializer/connection
checks only if changed or needed to resolve the unknown-field witness, then one
original-entry successful route and saved reopening. Reuse unchanged stale and
interrupted-recovery results. Fix only a demonstrated owned failure. Independent
findings receive their existing owner or distinct roadmap child. No second
release, broad merge/Undo/migration campaign, model, DPI or UI redesign belongs
here. Keep all-suite harness coverage separate from actual per-workflow execution.
Recovery: known source preimages and finite generated fixture; never replace a
user catalog or assume GitHub can restore data. On unsafe failure retain the
receipt/bytes and stop dependent work before any scoped recovery.

Product fit: repeatable developer acceptance reduces remote-control friction
while protecting personal knowledge and existing publication/recovery authority.
Planning evidence: `.tmp/hourly-suite05-evaluate-20261025-1439/SUITE-05B2_PLAN.json`.
Next action: implement only B2's seed/oracle/native route against that admitted
source. No requirement for another broad planning or unchanged full-suite run.

## SUITE-05B2 implemented and evaluated — 2026-10-25

The canonical recipe now admits exactly `stale`, `preserve` and the separate
`reopen` phase. Existing source/input/interpreter, path/privacy and fresh-output
guards remain authoritative. The preservation worker uses stock native category/
tag serializers and atomic JSON fixture preparation, then visible original
Reload, Preview, confirmation and Apply once. Independent raw decode and exact
hashes require the personal category/tag IDs, category link, property note and
future top-level/per-record fields to survive. Empty stores and omitted/lost/
changed fields cannot pass. Exact approved Pack defaults, one complete receipt,
approved tracking/native Pack fingerprint and coherent publication are verified.

The first Apply passed. Its combined native test failed on separate reopening:
the fixture guard rejected stock native read admission's advisory-lock access.
Source inspection identified `history_lock`'s existing-parent mkdir no-op and
append-open of `data/user/.knowledge-write.lock`. The bounded exception permits
only that existing pinned one-byte lock and parent; it cannot create a lock,
truncate/remove/rename it or write native participants. Regression checks cover
those refusals. This is a harness correction, not an application change. Retain
the initial failed XML/results at `.tmp/hourly-suite05b2-20261025-1510`.

The final canonical pytest run passes both fresh original source processes.
The second recipe requires the first complete preservation oracle and exact
source/input pins, retired child, every saved catalog hash and saved settings
hash before creating its own disjoint fixture. It copies only pinned settings,
uses visible Open saved connection against the same catalog, rechecks the raw
personal record and every saved hash including the native lock, then drains
original host/controller/executor and retires. No controller injection, user
testing wait, live catalog, network, new dependency or desktop input was needed.

Final source identity: public [485cb5a887255289f18a696daade05c0a6d466a8](https://github.com/DigitalSteel/CollectiGen/commit/485cb5a887255289f18a696daade05c0a6d466a8),
branch `codex/manager-personal-preservation-recipe-20261025`, inventory SHA256
`28d2fc22066628a77a7c0baa66e7de1f958bc5525089e744ca8f447d96a5a112`.
All 1008 staged blobs match the allowlist; inventory/privacy/identity checks pass.
Application bytes/version remain Manager 0.6.2; only runner/test/guide and source
checkpoint provenance change. Focused: 35 pass/two opt-in skips; isolated export:
46 pass/two opt-in skips and 935 Python files compile. Final actual native JUnit:
one passing canonical test, two original processes. Counts overlap and must not
be totaled. GitHub reports zero statuses, check runs and Actions runs: no CI
evidence, not CI success. No binary, tag, default branch or production deployment.
The exact prior source 7928d22 and tracked runner/test preimages retain scoped
recovery; immutable failed/final synthetic catalogs remain separate.

B criterion 3's nonempty preservation witness is complete; all six original
native criteria now have bounded evidence. B and SUITE-05 remain open for their
separate full-journey review disposition, not another native transaction retry.
The full `manager-tag-database-review` receipt remains partial with actual JUnit
binding and inspected start/decision/saved/reopened dark DPR2 frames. No novice
study, advanced/keyboard/other-scale, deliberate slow-phase or package acceptance
is inferred. Existing large blank details, below-fold actions and generic
no-receipt recovery helper wording remain UI-06. The reopened selected catalog
with blank connection inputs is routed to SUITE-05D for one narrow context plan;
it must preserve unsaved drafts and current settings authority. Do not absorb
the other UI findings or refactor the transaction service into that child.

Product fit: repeatable preservation/reopen acceptance removes remote-control
friction while protecting personal knowledge, original publication and native
recovery authority. Evidence: `.tmp/hourly-suite05b2-20261025-1510-final`, especially
both `RESULT.json` files, `native.xml`, `UI_FINDINGS.md`/`UI_REVIEW.json`, isolated
qualification and exact public staging. Next: D's bounded saved-context Plan.

Navigation points to the same canonical admission/main and both native pytest
entries. Its existing mixed baseline is preserved with an exact reversible
navigation delta under `docs/patches/SUITE-05B2-navigation.patch` and JSON.
`codebase_map.py` resolves the additional tracked test target; all 649 pre-existing
errors are identical before/after. This is scoped ownership evidence, not a
global map pass or permission to absorb unrelated application files.

## SUITE-05D plan: connected context and connection draft — 2026-10-25

Planning is complete; implementation belongs to SUITE-05D1. Inspecting actual
source explains B2's blank connection inputs without hypothesizing a lost saved
connection. `window.py` intentionally stops the Manager pane timer when the
original EncyclopediaCatalogHost owns the controller. The host delivers through
its own pane or `controller.poll`; Manager's host-timeout callback only calls
`TagDatabasePane.render`. The current source/folder/creation synchronization and
auto-collapse live in `TagDatabasePane.poll`, conditional on it delivering the
connection result. That does not run for this presentation-only pane. Restoring
a second result consumer would conflict with the settled original-owner design.
The same synchronization also replaces editable fields after Open saved
connection in the standalone pane; it is not a draft-preserving display model.
This is a source-backed delivery-path explanation, not a new runtime experiment.

Decision: show accepted connected context read-only beside Selected catalog,
separate from the existing editable connection draft. Reuse `_label` and the
pure `database_presentation.py` projection boundary. Accepted `TagDatabaseChoice`
already supplies `pack` and `transactions.host.root`; derive the approved source
folder from `pack.parent` and the catalog folder from that native host. Do not
read disk/settings in render, add persistent state or a second catalog authority,
or require Manager to consume a controller completion. Existing installed-version
presentation stays canonical. Unknown/non-native supplied choices need honest
unavailable context rather than an invented connected identity or filesystem probe.

Keep the connection form explicitly a draft. Open saved connection changes the
accepted connection only: it must preserve typed source/catalog text, creation
choice and expansion state. Its old review/confirmation cannot authorize another
connection after that baseline change. Connect reviewed catalog can retain its
existing deliberate completion behavior because the user confirmed that exact
draft; do not treat merely opening a saved connection as approval to replace a
different draft. No new Use connected settings control is required for this slice.

Frozen D1 criteria:

1. No accepted choice: show a concise no-connected-catalog state and the existing
   source/catalog or Open saved connection route. The draft stays editable;
   blank fields never stand in for an unknown accepted authority.
2. Successful original-host saved open: read-only source/catalog identify the
   actual accepted choice and agree with its installed version, even when the
   pane only renders after the host already delivered. No duplicate poll,
   connection replay, source discovery or settings write is added by rendering.
3. An edited source/catalog/create draft and disclosure state survive saved open,
   collapse/reopen and repeated render unchanged. Old review confirmation is
   cleared. Showing connected context must never silently use a draft as authority.
4. Failed/stale saved open retains the last accepted context and draft, names
   the held operation via existing error presentation, and creates no connection
   or receipt. A later explicit successful open may replace accepted context.
5. Both presentation-only hosted delivery and existing standalone-pane delivery
   follow the same draft/context distinction. Successful confirmed Connect still
   clears its consumed review and preserves canonical settings/transaction guards.
6. Narrow pure projection and Qt component checks cover empty/accepted/unavailable,
   external delivery, draft retention and repeated-render idempotence. A read
   sentinel must catch render-time filesystem/settings access. Reuse B2's Pack,
   preservation/stale/recovery evidence rather than running those transactions.
7. Extend the current admitted native recipe only enough for original visible
   Open saved connection, edited draft return, selected-context capture and normal
   Close/drain. Require exact saved-settings/catalog hashes unchanged and both
   source identities. Inspect affected native 1080p context/held states and one
   bounded delayed-open state for truthful progress/context and preserved input;
   delay only a labelled fixture operation without injecting the controller or
   replaying a mutation. Retain actual JUnit and a scoped source review receipt.
   The full journey remains partial for unrelated UI-06 criteria.

Intended owned paths: `suite_core/manager/tag_database_ui.py`, existing
`suite_core/manager/database_presentation.py`, direct
`suite_core/tests/test_tag_database_ui.py` and its existing
`native_tag_database_ui_fixture.py` where suitable, the canonical recipe/test
only for the original-entry observer route, and this contract/roadmap. Inspect
the current test fixture before adding a route. Leave host/controller/writer/
settings services unchanged unless a reproduced in-scope failure proves a
required correction, then revise the owned change-to-check map explicitly.
Single coordinator; no independent worker is justified for this narrow owner.

The design contract's Design from the user's job and authority, Editing/saving/
recovery, States/accessibility/layout and readiness language apply. The mature
comparison is the existing Manager connection/selected-version presentation;
this adds supplied authority context, not another editor. Broader long-page
layout, below-fold controls, no-receipt helper wording, keyboard/DPI campaigns,
acquisition, Undo, migrations and runtime/package qualification are excluded.
Deduplication found no matching existing backlog item; a resolved saved-health
authority defect concerns stale probe writes and is not this presentation issue.

Recovery and publication: retain exact 485cb5a source preimages and qualified B2
artifacts. Render/context changes cannot repair or mutate user data. D1 must
qualify an isolated allowlisted source and its affected native route before any
clean source push; application-version parity follows the versioning contract.
Planning alone changes no application and triggers no runtime/UI tests or build.
Original screenshots/results stay immutable. Product fit: distinguish the catalog
being used from a potential connection draft while preserving selection, local
knowledge, saved authority and one original result owner.

Plan/source pins: `.tmp/hourly-suite05d-20261025-1540/PLAN.json`. This deliverable
closes D's planning criteria. Next: D1 Implement against these seven criteria;
do not repeat planning or silently absorb the surrounding UI-06 backlog.

The existing Qt component wrapper/fixture are workspace test inputs and are not
present in the last public source export. Their separate workspace pins are
retained with a null qualified-source pin; do not pretend they already qualified
that export. D1 must review/admit any required test inputs through the existing
finite source manifest, or keep component evidence explicitly workspace-only.

## SUITE-05D1 implementation and evaluation — 2026-10-25

Accepted native folders now project from the supplied choice into a selectable,
read-only plain-text label beside Selected catalog. The existing pure presenter
performs no filesystem/settings reads and gives honest empty/unavailable states.
The connection group is explicitly a draft. Saved open no longer replaces its
typed folders/create choice or disclosure in pane delivery; host-render-only
delivery uses the same accepted projection without a second result consumer.
Confirmed Connect retains its deliberate synchronization/consumed-review route.
Native controller, host, writer and settings services are unchanged.

Six new component checks pass. Early component failures came from incomplete
synthetic review/service doubles, corrected against actual consumed fields;
retain those XMLs without calling them application failures. The isolated export
passes 61 focused checks, three opt-in native skips and 936 Python compiles.
Counts overlap with root checks and must not be totaled. The new six-case test
module alone is admitted explicitly into the finite public manifest; unrelated
workspace Qt fixtures remain outside it. Version/manifest/history/notes align at
source Manager 0.6.3; private checkout's unrelated old version metadata stays put.

Final original non-demo main passes the canonical `context` route. It types a
separate synthetic draft, shows indeterminate activity during a labelled original
worker delay, opens the already qualified B2 saved catalog, returns through the
draft disclosure, then holds an open after removing only its fresh settings copy.
Accepted context and draft survive. The copy is restored exactly; every catalog
and saved-settings hash is unchanged. Original host/controller/executor drain,
normal Close and exact child retirement pass. No Pack was applied/replayed.
The context recipe pins the old source/result separately, refuses native-code
drift or source/output overlap, and permits only the established existing native
read-lock access. Its fixture delay calls the unchanged original worker.

Inspected dark native 1920x1060 logical DPR2 entry/opening/context/held frames
show accepted paths separately from the draft without clipping the new labels.
The named source-component evidence validator accepts only this context/draft
slice. It is a Codex heuristic review, not a novice study or full journey pass.
Long-page details, helper jargon, missing visible elapsed time, disabled busy
Cancel, keyboard/other themes/scales and package qualification remain UI-06.

The first native observer asserted that busy Cancel was enabled; the existing
original host disables Manager's whole pane. Its assertion failed and guarded
Close remained held after the delayed worker was released. Two normal Close
requests did not retire that exact process. Scoped recovery verified PID 7416,
interpreter path, start time and Manager title, and every original synthetic
catalog hash, then terminated only that owned read-only probe. Record this as
failed/forced recovery, never normal Close success. Source inspection suggests
a pre-admission None completion may not settle connection-open delivery; the
native hold's cause is not established. SUITE-05E owns discriminating diagnosis
and has priority before dependent UI/release work. The final successful normal
Close is a separate control, not proof that cancellation was repaired. No live
profile or unrelated process was involved. Recovery receipt and failed evidence
remain `.tmp/hourly-suite05d1-20261025-1610`; final evidence is its `-final` sibling.

Public source [91e53e20bc0c44c385095cb47f9cd28ccec9463b](https://github.com/DigitalSteel/CollectiGen/commit/91e53e20bc0c44c385095cb47f9cd28ccec9463b)
is pushed/read back on `codex/manager-connected-context-20261025`. Inventory:
`9c530a5670e9d803d3bd9d860c5c7adf80f16073612f8d1183faaa3b24e58678`.
All 1009 staged blobs match; privacy/inventory and changed-input whitespace pass.
GitHub reports zero status/check/Actions runs, not CI success. No new compiled
binary, tag, default branch or production deployment. Exact root application
preimages match D's pins, original line endings are retained, and reversible
applied deltas are in `docs/patches/SUITE-05D1-context.patch` and JSON. The public
snapshot applies only those changes to the earlier qualified cohort; unrelated
private pane/presenter differences are not transplanted. Prior source/artifacts
remain recovery evidence. Product fit: show the catalog being used without losing
a potential connection draft or changing canonical knowledge/recovery authority.

D1's seven finite context criteria are complete. B/full journey remains partial;
the next narrow item is E's one cancellation/Close diagnosis, not another context
re-plan or unchanged Apply acceptance run.

Affected navigation now names the existing presenter/pane and the exact new
component/original-entry tests. With only the three exact owned untracked paths
allowed, before/after map validation has identical pre-existing error rows.
The mixed map is retained as the reversible SUITE-05D1-navigation delta, not
staged wholesale or reported globally clean.

## SUITE-05E diagnosis and frozen child boundaries — 2026-10-25

Planning is complete; E1 owns the confirmed observer defect and E2 retains the
unproven native Close hold. The old hypothesis must not guide an application
patch: current `TagDatabaseController.poll` already handles None completion
before connection-kind branches. Two focused checks execute the real
ResourceExecutorOwner and original `_connect`, delayed before admission, then
cancel or begin_close. Both pass: original worker returns None, poll acknowledges
it without error or false result, Future/controller/executor holds settle, and
no settings file is created. The controller and observer bytes match the qualified
0.6.3 public source. This is bounded component evidence, not original-window
Close or proof that every host/job/Close-policy participant settles.

The minimal failing case is in the observer, independently of Qt or native data.
The diagnostic extracts the actual current `tick` function from the trusted
repository AST, supplies a failure_close state, expired deadline and still-busy
host, then calls it twice. The production observer branch adds two deadline
errors and captures twice although the failure was already retained. The expected
no-replay assertion fails. This is an intentional retained red test, not a clean
qualification run: diagnosis JUnit has two passing controls and one failing
regression. No application source changed, no native window/process launched,
no old profile was reopened, and no new process recovery was required.

Source also shows the first assertion handler releases the fixture barrier and
immediately requests Close even while the original worker may still be active.
That couples observer failure cleanup to application cancellation. It is not
proof of the old native hold's cause; isolate it in E1 before another native
diagnosis. Source inspection of host busy/Close and executor ownership did not
establish a leaked job or application-code defect. Do not replace settled
None handling or weaken the original Close guard speculatively.

### SUITE-05E1 frozen implementation: one retained observer failure

Own `tools/acceptance/manager_catalog_recipe.py`, its existing direct test and
affected recipe guide/evidence only. Reuse the existing timer/stage, original
resource owner and explicit receipt. No application controller/host/settings/
writer changes, extra poller, thread, service, retry manager or timeout kill.
The observable outcome is one failed assertion retained once, followed by
truthful guarded cleanup rather than repeated deadline errors or early cancel.

1. An initial assertion/deadline retains one error/trace and failure capture.
   Release only the labelled fixture barrier; do not call Close while original
   pending work/executor/host is still held merely to clean up the observer.
2. The retained failure-close state is handled before the ordinary route deadline.
   Repeated ticks with unchanged busy ownership add no errors, captures, writes
   or close attempts and never replay a connection or native mutation.
3. After independently observed original drain, request normal guarded Close
   once. On acceptance, retire and record actual owner/process outcomes. If it
   remains held, checkpoint one concrete hold and stop automatic close/retry
   activity while retaining the original process for supervised diagnosis.
4. A failed recipe always remains failed. Tests may explicitly qualify expected
   failure cleanup using exact expected error plus original drain/retirement;
   they must not convert a generic failed RESULT into accepted_result success.
   Preserve worker exit and normal versus forced cleanup as separate evidence.
5. Promote the minimal actual-tick regression to the canonical test module and
   cover initial failure, repeated held ticks, later drain, rejected Close and
   unchanged ordinary deadline/route behavior. No wall-clock or screenshot loop
   is needed for those decisions. Add a test-owned native expected-failure
   observer only if needed to prove original normal Close and process retirement;
   use existing admitted synthetic source/profile guards and unchanged catalog
   pins, without replaying Pack Apply. No full suite or model/package campaign.

E1 preimages are the current 91e53e2 source/observer and retained failed run.
Its publication must use the finite allowlisted source workflow with honest
tooling-only scope and unchanged application version. A known unresolved native
hold remains E2, not permission to force-exit ordinary paths. Update only the
affected navigation/guide references if entry or test ownership changes.

### SUITE-05E2 next diagnosis: original cancelled-open Close

E2 depends on E1's bounded observer. It owns one discriminating source-pinned
original-entry read-only cancellation before admission, not a guessed fix.
Before cancelling/closing, retain exact operation admission/cancellation, Future
completion, controller pending/closed/fault/uncertain state, original executor
teardown, host busy constituents and existing Close-policy facts. Observe those
same facts after worker release and each permitted Close boundary using the
existing observer/receipt; add no control server or replacement owner. Distinguish
application cancellation from observer-cleanup failure. Retain catalog/settings
hashes and exact normal/forced process outcomes. A component pass does not close
this incident. If it does not reproduce, preserve that result and compare the
specific changed premise instead of repeatedly retrying the desktop unchanged.
End E2 Plan with a demonstrated owner/failing case and frozen fix criteria, or
an evidenced non-reproduction and exact remaining blocker. Implement only under
its own child once a correction is justified. Full busy Cancel/elapsed feedback
and broader Manager layout remain UI-06; no data-write/recovery campaign.

Product fit: keep automated acceptance finite and truthful without weakening
the suite's original ownership, saved knowledge or recovery boundaries. One
coordinator suffices. Planning evidence/source pins and exact red/green cases:
`.tmp/hourly-suite05e-20261025-1640/PLAN.json`, `diagnosis.xml` and the diagnostic
test. Next: E1 Implement; do not reopen the disproven None-completion theory.

## SUITE-05E1 implemented and evaluated — 2026-10-25

The existing observer's retained failure-close state now precedes the ordinary
route deadline. The first failure releases only the labelled fixture barrier,
retains one error/trace/capture and waits for original pending/controller/host/
executor drain. Repeated held ticks add no work or receipt writes. One normal
guarded Close follows drain; rejection or exception is checkpointed once and
the observer stops automatic activity while keeping ownership for supervision.
No application controller/host/writer/settings code, new service, timer, thread
or timeout kill was added. The known original-window incident remains E2.

The actual callback is exercised against the frozen red case and deterministic
initial-failure, repeated-held, each-owner-held, later-drain, rejected-Close and
throwing-Close decisions. The original failing diagnostic now passes unchanged.
Canonical strict negative-oracle cases refuse missing/misclassified outcomes;
accepted_result still rejects the explicit negative scenario. Root focused:
58 pass/four opt-in skips. Isolated public source: 75 pass/four opt-in skips and
936 Python compiles. Counts overlap and must not be totaled. Native opt-in
absence is never evidence of runtime acceptance.

One source-pinned original non-demo main deliberately raises the labelled
observer failure while the existing original connection worker waits before
admission. Cleanup releases that fixture delay, lets the original read finish,
then normally closes its original host/controller/executor and process. Exactly
one error, failure capture and accepted Close are retained. Recipe `passed`
remains false and worker exit is 1; application exit is 0 and actual retirement
is separately proved. The canonical pytest passes because its explicit expected-
failure cleanup oracle is satisfied, not because a failed recipe was relabeled.
Every saved catalog, settings and input hash is unchanged. No forced exit,
normal cancellation, Pack Apply/replay, production profile or network was used.

The captured known synthetic dark failure frame was inspected for incidental
workflow problems. Busy disabled controls, generic progress wording and the
large details surface remain the existing UI-06 findings. No UI code changed;
D1's unchanged source UI evidence stays at its original identity. This tooling
checkpoint is not a new full-journey/novice/packaged acceptance or resolution of
the original pre-admission cancellation/Close hold. E2 is now dependency-ready
for one discriminating instrumented Plan, preserving the rejected None theory.

Public source [7e65b5abc13c69525956d882b69ccc9dc4a9a102](https://github.com/DigitalSteel/CollectiGen/commit/7e65b5abc13c69525956d882b69ccc9dc4a9a102)
is pushed/read back on `codex/manager-observer-cleanup-20261025`. Inventory SHA256:
`1d7685d3ee7c41802076d49a83a30dc0666403e004eaf922c741ae8f483958b8`.
All 1009 staged blobs match the allowlist; inventory/privacy, identity parity
and changed-input whitespace checks pass. All application bytes/version remain
Manager 0.6.3. No compiled build, tag, default branch or production deployment.
GitHub has zero status/check/Actions runs: no CI evidence. Exact tracked helper/
test/guide preimages and prior 91e53e2 source retain scoped recovery; no prior
failure or forced-recovery receipt was changed. The guide documents the finite
negative scenario and its source/profile/pinned-result authority explicitly.

Product fit: failed automated acceptance now retains one truthful outcome and
settles original work without replay or cancellation induced by cleanup. E1's
five frozen criteria are complete. Evidence/source identities:
`.tmp/hourly-suite05e1-20261025-1710/NEGATIVE_QUALIFICATION.json`, `native.xml`,
`native-failure/RESULT.json`, focused/export checks and original red-to-green
receipt. Next: E2 Plan with original host/job/Close facts; no speculative app fix.

Affected navigation names the explicit negative-test oracle and native opt-in
entry. Existing map error rows are identical before/after; the mixed reference
is retained as `docs/patches/SUITE-05E1-navigation.patch` and JSON, not staged
wholesale or called a global map pass.

## SUITE-05E2 diagnosis: admission phase and latched Close deadline — 2026-10-25

E2's diagnostic planning is complete. Two sequential source-pinned original-entry
read-only probes distinguish cancellation phase without changing application
code. They adapt only the current observer under `.tmp`, retaining stock recipe
admission, fresh `-I -B` child/profile/audit guards and the original main/host/
controller/executor. Both identify source 7e65b5a (application Manager 0.6.3),
use the same qualified synthetic saved catalog and retire normally with every
saved catalog/settings/input hash unchanged. Neither applies a Pack, force-exits
a process or patches production code. Observed facts are pinned in
`.tmp/hourly-suite05e2-20261025-1740/DIAGNOSTIC_EVALUATION.json`.

| Condition | Original operation and ownership | Close result |
| --- | --- | --- |
| Close before admission | admitted=false, then cancelled=true; Future/thread/controller/executor drain and host jobs empty | Initial busy Close refused correctly; process subsequently exits 0 and retires without another probe-issued request |
| Close after admission, read held past deadline | admitted=true and cancelled=true; deadline expires while worker is held; after read completion all owner holds clear | Close intent remains held by the existing expired deadline; visible Cancel pending close clears it, then one fresh Close is accepted with policy state closed/allow_close=true |

The second case is a discriminating changed premise, not a repeated unchanged
desktop attempt. The first did not reproduce the original retained process.
Source review identified that the old assertion handler released its fixture
barrier before requesting Close, allowing admission to race ahead. The second
probe delays the original saved-read function after the original operation's
enter boundary; it does not replace the controller or native read. Its six-second
hold crosses the existing five-second Close deadline, then releases the stock
read. Facts show no remaining Future/thread/host job or cleanup hold after drain;
the remaining refusal is specifically the expired Close intent. The visible
Cancel pending close control changes request identity and clears expiry before
the one fresh request succeeds. No unchanged retry or deadline bypass occurs.

This matches the existing pure close-policy contract and
`suite_core/tests/test_close_policy.py::ClosePolicyTests`' deadline-latching
test behavior: repeated Close does not extend the deadline; late completion
does not silently exit; cancellation allows a fresh reviewed intent. The exact
test class name is not an execution claim; E2 inspected the existing test source
and exercised its behavior through original native entry. No extra unit campaign
was needed. The original incident lacked an after-release admission/policy
snapshot, so its exact timing cannot be retrospectively established. Keep its
failed/forced receipt unchanged; do not call it a successful Close or a proven
application leak. Current controlled probes demonstrate the hold/recovery
mechanism and no retained-owner application defect. An application fix is
reviewed/not planned on this evidence; E1 already fixes cleanup's early-Close
coupling. Do not alter None handling, weaken the deadline or create a new owner.

Diagnostic generic `context` receipts deliberately remain passed=false/worker
exit 1 because they do not execute the canonical context acceptance route.
Application exit is 0, both original processes retired, errors/blocked events
are empty and the independent facts above are verified. This is diagnosis,
not a fabricated canonical/JUnit pass or full journey/package qualification.
The dark native deadline-held/after-drain frames were inspected. Existing
Cancel pending close and its deadline message are visible; the action was
exercised. Busy disabled controls, generic read/atomic-work language, long
details and broader novice/keyboard/scaling review remain UI-06.

### SUITE-05E3 frozen implementation: retain the proven Close regression

The remaining concrete gap is canonical repeatability of these two observed
Close routes. E3 promotes the minimal diagnostic behavior into the existing
finite recipe/test/guide; it is a test-harness correction, not an app fix.
Own `tools/acceptance/manager_catalog_recipe.py`,
`tests/test_manager_catalog_recipe.py`, `docs/MANAGER_CATALOG_RECIPE.md` and only
affected routing/evidence. Reuse current admission/profile/source/saved-result
guards, existing observer/timer, original operation and visible Close controls.
No controller/host/policy/writer/settings change, new server, force exit, Pack
Apply, model or binary campaign. Keep one coordinator and execute native cases
serially. The diagnostic observer is not permission to copy unrelated source.

1. Admit only explicit finite read-only Close cases over the pinned synthetic
   saved catalog. Record exact original operation, source and process identities.
   Observe operation admission rather than assuming delay timing guarantees it.
2. Before admission, one busy Close requests cancellation, then fixture release
   permits original acknowledgement/drain and normal retirement. Preserve all
   saved bytes and require no false saved result, native replay or owner leak.
3. After admission past the existing deadline, prove the held policy reason,
   then original read/owner drain while the same intent remains expired. Use the
   visible Cancel pending close once, then one fresh Close. Require a new request
   identity, expiry cleared and final policy closed/allow_close=true plus actual
   process retirement. Keep a final acknowledgement snapshot, using stock app
   signals if the event loop exits before another observer tick; do not infer it
   from exit alone. Do not lengthen or bypass the application's Close deadline.
4. Keep E1's bounded failure cleanup and negative recipe classification intact.
   Unexpected holds/errors checkpoint once for supervision; no automatic retry
   or termination. Fresh fixture barriers do not grant data-write authority.
5. Add narrow oracle/admission/state checks and actual canonical native results
   for these two routes with source/capture/fact pins. Reuse unchanged application
   and transaction evidence; no broad suite repetition. Qualify an isolated
   allowlisted tooling source and push only the clean source patch if satisfied.

Planning deliverable/source and probe pins:
`.tmp/hourly-suite05e2-20261025-1740/PLAN.json`. E2 ends here with a demonstrated
operational disposition and concrete E3 criteria. Product fit: give agents a
repeatable read-only Close/recovery check while retaining original ownership,
user review of renewed Close intent and saved knowledge. Next: E3 Implement;
do not reopen the disproven None theory or patch expected deadline behavior.

## SUITE-05E3 result: canonical read-only Close recovery — 2026-10-25

The five frozen E3 criteria are satisfied by the existing recipe, canonical
test and guide. Two fresh original-main children ran serially in the isolated
allowlisted source. Before admission, one busy Close cancels the original
operation and drains under the same request. After admission beyond the stock
five-second deadline, facts prove expiry while busy, then empty original owner
holds while the same intent remains expired. Visible Cancel pending close once
renews identity and clears expiry; one fresh Close succeeds. The stock
aboutToQuit signal records final policy closed/allow_close=true before teardown;
the parent separately proves actual retirement/exit 0. No exit-code inference,
deadline bypass, automatic retry, forced termination or Pack Apply is used.

Both saved catalog/settings/input hashes remain unchanged; unknown settings
survive. The strict result oracle rejects missing acknowledgement, admission,
request identity, ownership, action or retirement facts and malformed shapes.
E1 failure cleanup is retained. No application/controller/host/policy/writer/UI
bytes changed, and Manager remains 0.6.3-alpha.1. Product fit: agents can qualify
these finite recovery routes without remote desktop control while preserving
user Close intent, original owners and saved Image Knowledge.

Evidence root: `.tmp/hourly-suite05e3-20261025-1810`. `NATIVE_QUALIFICATION.json`
pins both original results and canonical JUnit; `native.xml` has two passes.
`QUALIFICATION.json` records 936 compiled Python files and 95 focused passes,
six explicit native opt-in skips. Root focused checks separately passed 78 with
six skips; these overlap export checks and must not be added together. Inventory
and privacy scans are clean. Source inventory SHA256:
`9afb6340098f70b558636f3d8242cde3f4f8c380b4e2749afd122bd5f0660572`.
Qualified source-only publication: [a5f7bdcf](https://github.com/DigitalSteel/CollectiGen/commit/a5f7bdcf5f2373a4e021e18e54fbe7f5e21cad6a),
branch `codex/manager-close-recovery-regression-20261025`. Remote read-back must
match that SHA. GitHub returns zero statuses, check runs and workflow runs; this
is absent CI evidence, not CI success. Prior immutable 7e65b5a export remains the
recovery baseline; application bytes are identical, so no live app rollback or
binary deployment was needed. The isolated tested source is the deployment.

Known synthetic deadline-held and cancelled-intent frames retain the visible
Cancel pending close route and accepted context. Existing busy disabled controls,
long details and broader novice/expert/delayed/scale states remain UI-06; this is
no whole-journey or packaged acceptance. Keep the old failed/forced incident and
E2's exact historical timing limit intact. No new application defect is inferred.

Next narrow action is the existing SUITE-05B Evaluate: consolidate retained six
native criteria, B2 preservation, D1 context and E1/E2/E3 into one acceptance
matrix, identifying the exact full-journey review owner or scoped disposition.
B2 is complete; the roadmap's obsolete B2 hold is corrected. Do not replay Apply,
reopen settled diagnosis or start dependency-blocked Undo. Parent remains open
until its named review boundary has an explicit disposition.

## SUITE-05B acceptance reconciliation and next boundary — 2026-10-25

This Evaluate pass is complete. B and SUITE-05 remain open for the named source
journey review, not for a missing native transaction witness. Read-only integrity
checks reverified 27 retained result/evaluation/JUnit/review pins, including all
five accepted B executions and its correction-protection guard. No native launch,
mutation, model run, screenshot inspection, application edit or new UI acceptance
occurred. Evidence ledger: `.tmp/hourly-suite05b-evaluate-20261025-1840/RECONCILIATION.json`.
Use the following matrix instead of starting another generic evaluation cycle.

| Frozen criterion | Retained witness | Current disposition |
| --- | --- | --- |
| 1. Original ordinary entry and admission | B EVALUATION source/producer pins and five original host/controller/executor processes | Witnessed on the recorded source cohort; no injected controller |
| 2. Visible connection review, exact confirmation and saved reopen | B journey2/reopen results and byte comparison | Witnessed; D1 separately qualifies accepted-context display without consuming a draft |
| 3. One approved Apply, native receipt/tracking/publication and personal preservation | B successful Apply plus B2 native-preserve/native-preserve-reopen and canonical JUnit | Witnessed including nonempty personal tag/category, properties and unknown fields; B's original empty-store result remains empty |
| 4. Stale Apply refuses without overwrite/replay | B stale2 and B1 canonical original-entry stale recipe | Witnessed; later correction retained and no new receipt |
| 5. Selected interrupted forward recovery and later-correction guard | B interrupted, recover guard and recover2 exact restored receipt | Witnessed on its source cohort; no completed-Pack inverse or Undo claim |
| 6. Original owner drain and normal process retirement | Five B accepted exits; B2 reopen; D1 normal Close; E3 two canonical read-only Close cases | Witnessed; E3 also separates final policy acknowledgement from actual retirement |

Source reuse is qualified, not silent identity transfer. Current ordinary main,
native connection/identity/Pack writer, transaction and native host pins match
the original B record. Its controller and pane hashes differ. Controller matches
the qualified C 0.6.2 export: the retained connection-guidance patch changes only
the exception next-action reason for connection operations. D1 owns pane accepted-
context/draft presentation. B2's later canonical native preservation/reopen and
E3's source-pinned Close cases cover their declared later cohorts. Historical
B captures, source identity and failed receipts are not relabelled as latest UI
or whole-journey proof. An unrelated future core/authority change invalidates
the affected row and requires its own check, not arbitrary replay of all rows.

The original B UI_GATE failed both evidence binding and review completeness.
B1 fixed exact JUnit identity binding. B2's retained gate now has exactly two
errors: untested states, and partial review not accepted. C separately accepted
its three settled status states; D1 accepted only connected-context projection;
E1/E2/E3 settle observer cleanup and the demonstrated Close timing boundary.
Those successes do not remove B2's broader gate errors. No full journey,
packaged-visible, hardware/live-data or novice-study acceptance is claimed.

| Remaining finding/state | Owner and next action | Stop boundary |
| --- | --- | --- |
| Oversized mostly blank details, below-fold confirmation/recovery and competing next actions | SUITE-05F under UI-06/B, frozen below | One layout/visibility slice; no native-service refactor |
| Generic no-receipt helper wording | Existing UI-06; triage in its next applicable state review | Preserve C's corrected failure guidance; do not broaden F into all wording |
| Missing elapsed time, disabled busy pane Cancel, deliberate slow-phase UX | Existing UI-06/manager-tag-database-review | E3 proves global Close recovery, not working pane Cancel or full progress acceptance |
| Remaining keyboard/focus, light theme and supported-scale journey states | UI-06/manager-tag-database-review | F covers its affected action route; unrelated states stay partial |
| Package, real catalogs, clean-machine and human study | Existing qualification owners | No transfer from source fixtures; not a reason to rerun unchanged B native cases |

### SUITE-05F frozen plan: reachable reviewed actions

- **Phase/owner:** Plan complete here; F is ready for one coordinator's Implement.
  Depends on completed D1 and E3. This is the selected next child, not a second
  application store, process owner or test orchestrator.
- **Objective:** In Manager Databases at supported 1080p, reach the current review
  decision and exact selected recovery action without scrolling past an oversized
  largely empty details region. Keep goal, accepted catalog, state and next action
  readable, and expert detail accessible without crowding the ordinary route.
- **Reuse:** Existing TagDatabasePane scroll body/footer, connection disclosure,
  section selector/details browser and semantic buttons. Source inspection shows
  the current details minimum height 180 and confirmation/recovery below it while
  status/Cancel/Reload already have a fixed footer. Reuse mature
  knowledge-pack-review-and-sharing hierarchy and UI_AND_DATA_DESIGN's Ribbon
  command placement and Consistency review sections; do not invent duplicate
  footer commands or hide essential warnings. Choose the smallest existing-layout
  correction after affected-state inspection, not a whole page redesign.
- **Owned implementation paths:** suite_core/manager/tag_database_ui.py, affected
  suite_core/tests/test_tag_database_window.py and existing native/visual fixtures;
  only necessary presentation helpers and exact journey/routing/version/docs.
  Reuse tools/acceptance/manager_catalog_recipe.py for source admission/retirement;
  add only the missing finite visible action/disclosure observations if needed.
  Controller, host, writer, identity, receipt schema and Close policy are excluded.
- **Frozen acceptance:** (1) real Databases entry and ordinary review/confirm/Apply
  hierarchy are reachable/readable at supported 1080p; (2) exact selected recovery
  scope/action stays accessible and unavailable actions explain why; (3) expert
  section detail opens and returns with selection, draft and approval guards intact;
  (4) keyboard traversal/focus and dark/light affected entry/decision/result/recovery
  frames are reviewed against the same saved authority; (5) existing affected
  component guards pass, with one admitted source-native visible route using a
  fresh synthetic fixture and exact-byte saved result/reopen plus normal Close.
  Existing B interruption/stale mechanisms are reusable when their pins match;
  don't inject a new fault or replay those native branches merely for layout.
- **Evidence/stop:** Use manager-tag-database-review, one pinned heuristic receipt
  and actual canonical JUnit/captures at source_component level. Record all
  confusions and untested affected states and run the required review validator.
  No full-journey pass while other affected gates remain incomplete. A future
  newly proven independent defect gets its own linked boundary before coding.
  If a layout-only path would require controller/authority changes, checkpoint
  that concrete constraint instead of turning F into a refactor. Keep source,
  actual packaged and human-study levels distinct.

Product fit: make the next vocabulary decision reachable using existing controls
while preserving exact catalog/approval/recovery authority and unsaved drafts.
Documentation-only checks and a narrow local checkpoint are sufficient here;
no build/deploy/public-source push or manual testing is useful for this evaluation.
Resume F's affected-state inspection once, then implement against these criteria.

## SUITE-05F action reachability result — 2026-10-25

F's bounded source action/disclosure criteria are accepted. Existing Preview,
confirmation/Apply and exact receipt/recovery widgets now occupy two named fixed
groups while connection settings and optional details scroll. One stock shared
disclosure holds existing section/browser detail; new review, connection review
or error opens it. No controller/host/native writer/identity/Close-policy change,
duplicate command, new operation or store was introduced. Saved approval and
draft authority remain unchanged. Product fit: keep the next reviewed vocabulary
decision and selected recovery reachable without changing what they authorize.

The shared pane and previous public pane are different baselines: public source
already includes inherited summaries and the shared disclosure helper. The source
guard refused an attempted equality assumption before publication; F reapplies
only the same owned substitutions to each baseline, retaining the public summaries
and unrelated shared bytes. Root's untracked pane is retained as a reversible
applied delta in docs/patches/SUITE-05F-layout.patch/JSON, not staged wholesale.
Version metadata is qualified in the isolated source as Manager 0.6.4-alpha.1;
the private shared checkout's older metadata is not overwritten.

Two original source processes pass one canonical preservation/separate-reopen
test, with ten actual dark/light Windows 1920x1060 logical DPR2 action captures.
All seven observed action/receipt controls are in view; Space disclosure, Tab to
the detail selector, draft/selection/approval preservation and original normal
Close/retirement pass. Personal tag/category, properties, unknown fields and exact
saved bytes survive Apply and separate reopening. Native selected recovery is
not replayed: existing unchanged authority/recovery evidence stays at its recorded
source identity; absent receipt is explicitly labelled/disabled in these frames.
The component guard covers reachable fixed actions and draft-safe disclosure.

The initial native observer failed its Tab assertion after toggling without
explicit refocus; its exact old focus was not retained. It performed no Apply,
retained one failure and drained/closed once;
native.xml and its failed result remain intact. The corrected observer focuses
the visible disclosure before Tab. native-focus.xml passes, including both
original processes. No application workaround or forced cleanup was needed.
The final publication app bytes are all identical to those selected by the
passing native run, and final runner/test bytes equal the actually executed root
driver/test. SOURCE_EQUIVALENCE.json records both inventories explicitly; do not
pretend the native children selected the later inventory. Final isolated export
compiles 936 Python files and passes 101 focused checks with six explicit native
opt-in skips; these overlap earlier checks and must not be summed. Privacy,
inventory, identity parity and changed-input whitespace checks pass.

Scoped heuristic UI_REVIEW.json and the required manager-tag-database-review
source_component CLI gate accept only F's fixed-action/disclosure slice. No
geometry-audit, novice study, full Manager journey, all keyboard/scales, slow-
phase, real-catalog or packaged-visible pass is inferred. Existing bottom helper
wording, path/draft density, absent elapsed work feedback and busy disabled pane
Cancel remain UI-06 findings. Whole journey automation remains partial.

Evidence root: .tmp/hourly-suite05f-20261025-1910, including original results,
native-focus.xml, UI_FINDINGS.md, UI_GATE.json, SOURCE_EQUIVALENCE.json and
QUALIFICATION_FINAL.json. Source-only GitHub commit
[b4c72683](https://github.com/DigitalSteel/CollectiGen/commit/b4c726839df60803935b29a148d4afb42a3f5095)
is pushed/read back on codex/manager-review-actions-20261025. Inventory SHA256:
dcfc19516305d63a7488adf2097086b8baef13310178314ab7cf24d6d55f310f.
All 1009 staged public blobs match their allowlist. GitHub returns no statuses,
check runs or Actions runs; no CI success is claimed. Previous a5f7bdcf source and
exact before/after patch hashes retain scoped recovery. No production profile,
default branch, binary, release or unrelated checkout was deployed/published.

Next is SUITE-05G Plan: inspect existing original host busy gating and saved-open
progress/cancel affordances, then freeze one minimal feedback correction with
explicit ownership, enabled-action truth and Close/recovery criteria. Reuse E3's
proven policy semantics; don't reopen its diagnosis or assume disabling the
whole pane is a cancellation defect. Plan ends with a concrete contract; any
implementation belongs to a bounded child. B remains open for its remaining
named journey states, without another generic acceptance re-evaluation.

## SUITE-05G plan result: saved-open feedback and available Cancel — 2026-10-25

G ends with this concrete plan; G1 owns implementation. Source/evidence pins:
.tmp/hourly-suite05g-20261025-1940/PLAN.json. The selected qualified source is
b4c72683 / Manager 0.6.4, inventory
dcfc19516305d63a7488adf2097086b8baef13310178314ab7cf24d6d55f310f.
Inspect that source cohort, not a wholesale copy of the shared checkout's older
window/pane or metadata. No screen, profile or library was opened in planning.

### Existing owners and discriminating finding

ManagerWindow.render_tag_content_summary first renders the pane, then disables
the entire pane whenever tag_content_host.busy, host closing or pending global
Close is true. The original EncyclopediaCatalogHost.busy includes its controller
close_held, retained executor and other Reader/editor/package/entry owners.
Thus a pending saved-open operation disables the pane's own Cancel even though
TagDatabasePane.render explicitly shows/enables that button while c.pending.
This is an outer presentation gate, not evidence that controller.cancel fails.

TagDatabaseController owns the exact _Operation/Future. _Operation.enter/cancel
already distinguish before-admission cancellation from admitted work that must
settle. Existing phases name connection admission/read, and cancellation retains
the original completion and authority. E3's two original-main receipts separately
prove normal before-admission Close and expired-intent/visible renewed Close
after admission, with unchanged saved bytes and final acknowledgement/retirement.
Do not reopen its old timing theory or change that deadline/recovery contract.

Manager's duplicate presentation pane has its timer stopped. The original host's
existing 40ms timeout invokes render_tag_content_summary; the original host alone
polls/delivers the controller. Pane render also caches a semantic key and returns
when unchanged, so a new elapsed label must update before that return. Reuse this
existing render cadence, not another QTimer, Future poller, job or host. The current
acquisition panel already uses a monotonic elapsed label with unknown-total bar;
reuse that presentation pattern without importing its install/cancel lifecycle.
The generic qt_app job binder owns a different coordinated job and offers no
authority to substitute a second job for this original operation.

### SUITE-05G1 frozen implementation brief

- **Objective/phase:** Implement one saved-open feedback boundary. From real
  Manager Databases > Open saved connection, show the existing operation phase,
  moving unknown-total activity and an elapsed label; make its existing Cancel
  usable while preserving native state, draft and physical owner retirement.
- **Owned paths:** suite_core/manager/window.py, tag_database_ui.py, their focused
  Manager tests and the existing finite acceptance recipe/test/guide. A minimal
  read-only operation-kind/identity projection in tag_database_controller.py is
  permitted only if needed to avoid stale last_operation or string-parsing phase
  labels. It must not alter submission, enter/cancel/poll or completion semantics.
  Keep exact root/public deltas, affected journey/navigation and qualified source
  identity/version/docs with implementation; don't stage mixed baselines wholesale.
- **Stock path and small gap:** keep original host rendering and controller
  cancellation; adjust only the outer pane gate for its exact pending saved-open
  operation. Existing per-control gates already disable connect/review/Apply/
  reload/selection mutations while pending. Read-only detail/feedback and the
  existing Cancel may remain usable. Other kinds, foreign/unrelated host work,
  unconfirmed/faulted ownership, host shutdown and pending global Close retain
  their prior outer hold. Do not globally enable busy Manager panes or hide
  ownership behind an independent overlay.
- **Clock semantics:** key one display clock to the exact current operation,
  reset it for a new operation and retire it only on actual original settlement.
  If the clock begins when this pane first observes the operation, label/record
  that fact; don't pretend it measures disk progress, worker admission or an ETA.
  Clock injection for deterministic checks is allowed. An unchanged semantic
  render key must not freeze elapsed updates. Use existing unknown-total activity,
  never invent a percentage or success at cancellation request time.

Frozen acceptance criteria:

1. A deliberately delayed original saved-open before admission paints a clear
   phase/scope and moving indeterminate bar; observed elapsed advances across
   unchanged-state ticks. Only the original host delivers results. No new timer,
   thread, worker or repeated open is introduced.
2. During that exact operation, visible Cancel is enabled and keyboard reachable;
   mutation/selection controls remain disabled. One visible Cancel records one
   cancellation on the original operation. After acknowledgement/drain there is
   no false saved result, byte change, leaked owner or automatic repeat.
3. After admission, Cancel truthfully means request-and-wait: retain the exact
   Future/worker, keep non-mutating feedback responsive, and don't mark finished
   until actual settlement. A fixture delay may control the original saved read,
   but must call the stock read unchanged. Saved settings/catalog/input hashes
   and unsaved connection draft stay unchanged.
4. Unknown/faulted/foreign work, a different operation kind, host closing and
   pending global Close retain their gate. Prove guards with focused original
   host/pane controls; do not infer that enabling this Cancel allows arbitrary
   busy editing. A sequential later operation resets its own displayed elapsed.
5. Retain dark/light supported-size start/wait/cancel-requested/settled or held
   states and keyboard evidence through real Databases controls, plus exact
   source/runner/JUnit/capture identities. Apply the required novice action,
   delayed-phase and scoped manager-tag-database-review source receipt checks.
   Compare the existing acquisition progress pattern and F's fixed action area.
   Unresolved affected confusion or untested states remain incomplete.
6. Final original normal Close/owner drain/retirement and exact saved bytes pass.
   Reuse E3 policy tests/receipts when unchanged; if window gating affects them,
   run only the affected existing Close cases with new exact source pins.
   No full-suite, native fault/Apply replay or binary campaign is triggered by
   this read-only path. Source publication uses the allowlisted isolated target.

No independent controller/native data defect is established. Existing broader
progress/Cancel behavior for Apply/recovery, other Manager operations, generic
no-receipt wording, path/draft density and whole-journey/package/human acceptance
stay UI-06 or their existing owners; G1 does not silently absorb them. Product fit:
make one local wait legible and deliberately cancellable while preserving original
authority, corrections and recovery. One coordinator is sufficient. G is Done
planning; G1 is the next dependency-safe Implement step. No app code, runtime
tests, deployment, publication or manual testing is needed for this deliverable.


### SUITE-05G1 implementation ownership refinement — 2026-10-25

The existing host busy predicate combines the catalog controller/executor with
all foreign owners. G1 therefore also owns a minimal read-only decomposition in
suite_core/encyclopedia/catalog_ui.py: retain the same overall busy result and
expose eligibility only for its exact own pending saved-open Future, with foreign
work, uncertain execution and shutdown still held. This is necessary for frozen
criterion 4; a window-only pending check would loosen unrelated-work guards.
No lifecycle, queue, writer or completion semantics change is authorized by it.

## SUITE-05G1 saved-open feedback result — 2026-10-25

G1's six bounded source criteria pass. Saved opening now keeps its existing Cancel
usable, shows unknown-total activity and operation-keyed monotonic elapsed, and
retains explicit request-and-wait feedback until the original physical executor
retires. Elapsed updates precede the unchanged render-key return; physical-tail
state is included in that key so the cleanup message clears on retirement. Only
the original host timer polls/delivers. Existing mutation controls remain held.
Readonly controller identity and host eligibility retain foreign/uncertain/closing
and global-Close guards. The overall busy predicate has the same meaning.

Initial native failures exposed idle Help aliasing the same executor; the final
guard discounts only the exact idle shared Help instance, retaining actual Help,
checker and unknown work. A later keyboard-focus assertion stopped before Cancel
and drained normally. The observer now activates its original Qt window using
stock Qt APIs before Space. Failed receipts remain failed. No forced recovery,
repeated Apply, worker substitution or native transaction fault replay occurred.
Pending messages use plain connection language; technical phases stay in tooltip.

Final isolated Manager 0.6.5-alpha.1 source compiles 936 Python files and passes
127 focused checks with eight explicit native opt-in skips. native-publish.xml
separately passes both original-main pre/post-admission Cancel routes. Twelve
actual dark/light Windows supported-size captures were inspected: moving unknown-
total activity, advancing elapsed, locked mutation controls, usable Cancel and
truthful settled results. Exact saved catalog/settings/input bytes, unknown settings,
draft inputs, final closed/allowed policy and actual process retirement pass.
Scoped reviewer-heuristic UI_REVIEW.json and the required source_component CLI
gate accept G1 only. No novice participant or OS-wide keyboard study is claimed.

The preceding qualified cohort also passed the two affected Close regressions.
CLOSE_REUSE.json pins byte-identical window/controller/host/executor/Close-policy
owners across that cohort and final publication. Later changes affect pane copy,
retirement render key and component assertions only; final native routes separately
prove current normal Close. Preserve each executed inventory; do not relabel runs.

Evidence: .tmp/hourly-suite05g1-20261025-2010, QUALIFICATION_PUBLISH.json,
native-publish-feedback-before/RESULT.json, native-publish-feedback-after/RESULT.json,
UI_FINDINGS.md, UI_GATE.json, CLOSE_REUSE.json, STAGING_PUBLISH.json and CI.json.
Public source inventory SHA256:
779c6bdca557179a7f8fd6d6654c80fec32d10d5804d20795e8dc759a351b25f.
All 1009 staged allowlisted blobs equal qualified disk bytes; privacy/inventory
checks pass. Inherited window CRCRCRLF warnings are explicitly retained: normalized
source differs only by the reviewed outer gate, without new spaces/tabs or global
normalization. No global whitespace pass is claimed for that inherited export.
Public commit [94c645bb](https://github.com/DigitalSteel/CollectiGen/commit/94c645bb3b0df25434276a394da23e68639db993)
is pushed/read back on codex/manager-saved-open-feedback-20261025. GitHub reports
no statuses, check runs or Actions runs; no CI success is inferred. No binary,
production profile, default branch or release changed. Retained b4c72683 source
and exact reversible application byte deltas preserve scoped recovery; the private
checkout's old metadata and unrelated baselines remain intact.

Product fit: make one local connection wait understandable and safely cancellable
using original authorities, preserving draft, saved content and recovery. Full B,
other operation kinds, package/live-data/hardware/human gates stay open. Generic
connected/no-receipt recovery guidance and late-result jargon belong to UI-06/H;
G1 does not absorb those independent completion-copy corrections.

## SUITE-05H completion-guidance plan result — 2026-10-25

H ends with this frozen brief; H1 owns implementation. In the final inspected
connected frames, the status recommends recovering a selected interrupted import
while the receipt selector says no approved receipt and recovery is disabled.
tag_database_controller.py poll's connection_open/connection_confirm result branch
unconditionally supplies that advice. Cancellation's appended admission phrase
also exposes internal lifecycle terminology. This deduplicates the existing UI-06
wording gap; it is not a newly inferred native or recovery-authority defect.

Reuse CatalogChoice recovery_receipts/observation_status and existing selected-
receipt/control guards; do not infer a recovery from a cancelled read. Keep the
existing pane, controller result and receipt selector. No new status store, job,
timer, helper service or architecture is justified. The current failed-connection
guidance and refused-Apply recovery tests already demonstrate conditional advice;
extend their pattern for successful connection outcomes.

### SUITE-05H1 frozen implementation brief

- Objective: connected-result guidance offers Preview when usable and recovery
  only when an eligible approved receipt exists; explain cancellation after work
  starts in plain language while honestly retaining the saved connection.
- Owners: only the successful connection-result message branch in
  suite_core/manager/tag_database_controller.py and focused delivery/context tests;
  pane text projection only if actual consumer evidence requires it. Preserve
  every submission, native writer, receipt-selection, Cancel and Close guard.
- Criteria: no-receipt success never tells the user to recover; eligible receipt
  success names the existing explicit selected recovery choice without selecting
  or running it; missing/held/unknown recovery observations never fabricate it.
  Pre-start cancellation still reports no change; post-start completion reports
  the saved connection retained without saying cancellation itself succeeded.
  Draft, saved-byte, unknown-field and physical retirement invariants stay intact.
- Checks: focused conditional-result matrix using existing transaction doubles;
  one original saved-open success/cancelled-after-start route with supported-size
  dark/light settled frames and exact source/receipt pins. Reuse unchanged Close
  receipts; do not replay Apply/fault branches or launch a binary campaign for copy.
  Require the scoped UI journey review and stock allowlisted source qualification
  before any source push. Source/package/human evidence remains distinct.
- Stop boundary: this is completion guidance only. Path/draft density, all other
  operation wording, full Manager journey and broader product surfaces retain
  their existing owners. Record discriminating new findings instead of expanding.

Planning required source/capture inspection only; no new runtime test or application
change was made for H. H is Done planning; H1 is the next narrow Implement item.

## SUITE-05H1 connected-result guidance result — 2026-10-25

H1's bounded source guidance criteria pass. Successful connection results reuse
the existing choice observation, receipt, Apply authorization and single-native-
receipt gates. Eligible recovery advice names the existing explicit selection and
Recover action; unavailable/unknown/held/unauthorized or ambiguous native recovery
instead asks for observations. Supplied/current observations offer existing
Preview. Nothing selects a receipt or performs recovery automatically. Closed or
faulted controllers offer no new action. Late Cancel plainly reports that the
connection check had already started and its saved connection is retained.
Submission, admission, worker, native writes, receipt selection, Cancel, rendering
and Close ownership are unchanged. Product fit: align the user's next local
decision with existing authority while preserving draft, data and recovery.

The existing delivery doubles now cover 40 connection-open/confirm, normal/late-
Cancel and observation/receipt/authorization/native-ambiguity combinations. The
first fixture run failed stock host-root/adapter binding validation; corrected
fixtures obey that contract. Its immutable export and failed logs remain. The
first native admission refused the changed delivery-test file before launch;
only that exact old/new test-file hash pair was added to the existing finite
bridge, alongside the exact reviewed controller pin. Unknown source/writer drift
still refuses. No startup guard was waived and no failed result was relabelled.

Final isolated Manager 0.6.6-alpha.1 compiles 936 Python files and passes 167
focused checks/eight explicit native opt-in skips. These include the matrix and
overlap earlier counts; do not sum them. One canonical original-main saved-open/
late-Cancel case passes, including exact saved catalog/settings/input bytes,
unknown settings, connection draft, final closed/allowed policy and physical
retirement. Six exact dark/light supported-size waiting/requested/settled captures
were inspected. The settled no-receipt screen offers Preview and retains the
saved connection without offering nonexistent recovery or internal admission
jargon. Existing Apply helper prose and path/draft density remain UI-06.

Scoped heuristic UI_REVIEW.json and the required manager-tag-database-review
source_component CLI gate accept H1 only. Eligible receipt variants have component
evidence, not new native recovery execution or screenshots. G1's pre-start and
Close witnesses retain their original identities. CLOSE_REUSE.json pins unchanged
window/pane/host/executor/Close-policy bytes and the exact result-copy-only
controller delta; current native evidence separately proves normal Close. No
deadline/native fault/Apply replay, geometry audit or novice study is inferred.
Full B/parent journey, all scales, packaged/live-data/hardware/human gates stay open.

Evidence: .tmp/hourly-suite05h1-20261025-2058, including CHANGE_MAP.json,
QUALIFICATION_QUALIFIED.json, export-qualified-tests.xml, native-qualified.xml,
native-qualified-feedback-after/RESULT.json, UI_FINDINGS.md, UI_GATE.json,
CLOSE_REUSE.json, STAGING.json and CI.json. Final source inventory SHA256:
382b20e3e74277deda59e129338af6bcbe247e0c322e6a0f7bed1f27a016a28c.
All 1009 allowlisted staged blobs equal qualified disk bytes; source privacy,
inventory, identity and changed-input whitespace checks pass. Inherited unrelated
export whitespace is retained, without claiming a global clean result. Public
source [36edeaf9](https://github.com/DigitalSteel/CollectiGen/commit/36edeaf9b33a3ec9d932f2d59585ee37e0843b40)
is pushed/read back on codex/manager-connected-guidance-20261025. GitHub reports
no statuses, checks or Actions runs. No binary/release/default branch/production
profile changed. Retain G1's exact runnable source and reversible controller/test
deltas for scoped recovery; never restore the shared private checkout wholesale.

Next: SUITE-05I Plan, the existing UI-06 connected-catalog versus connection-draft
hierarchy/path-density concern. Inspect existing context/disclosure controls and
these captures; finish with one evidence-backed minimal presentation brief or
disposition, not a page rewrite or new generic B acceptance loop. Preserve F's
fixed review/recovery actions, D1's separate saved context and the unsaved draft.
Do not expand into other operation wording, version acquisition or native work.

## SUITE-05I saved-context/draft hierarchy plan — 2026-10-25

I ends with this concrete brief; I1 implements. Baseline: public 36edeaf9 / Manager
0.6.6-alpha.1, inventory
382b20e3e74277deda59e129338af6bcbe247e0c322e6a0f7bed1f27a016a28c.
.tmp/hourly-suite05i-20261025-2128/PLAN.json pins source, tests, original saved-open
result and supported-size synthetic settled dark/light frames. No user profile or
Local Only material was inspected. No competing active owner or retained process
was found; Codex's one supported check reports current 26.1021.31345/build21828.

### Reuse and discriminating presentation finding

TagDatabasePane already has one editable connection_box and a checkable
connection_options button controlling visibility. Its initial checked state is
not controller.choices. The form is laid out before Selected catalog and D1's
connected_context. In the inspected settled frame the expanded draft occupies the
top of the viewport while its toggle is above the visible form; the accepted
catalog follows it. This is the previously recorded UI-06 hierarchy concern, not
proof of draft data loss, incorrect connected authority or broken persistence.
F's fixed review/recovery actions and operation footer are still reachable.

The same pane's mature Review details already uses ui_cards.disclosure_panel:
one stock arrow QToolButton, keyboard toggle, original target widget and layout
invalidation. Reuse that exact helper for the existing optional draft. Keep the
same named connection_options attribute and original fields/signals; no bespoke
drawer, new dialog, store, path-shortening authority or navigation layer is needed.
Move the accepted catalog selector/context before draft editing. Keep exact paths
available; this brief changes hierarchy, not all path/version summary density.
Do not silently hide or clear a draft after Open saved connection. Existing D1
tests require its text, creation choice and disclosure state to survive saved
open success/failure. Only the existing confirmed-connect delivery consumes that
review, updates its fields and collapses it. Preserve that distinction.

### SUITE-05I1 frozen implementation brief

- Objective: foreground the selected/connected catalog and make changing its
  connection an explicit optional draft task. Use the existing shared disclosure
  labelled Edit connection draft, located directly with its original form.
  Existing Open saved connection remains visible and separately named.
- Owners: suite_core/manager/tag_database_ui.py layout/projection only;
  suite_core/tests/test_tag_database_context.py and the existing finite Manager
  acceptance observer/test/guide only for the affected route evidence. No
  window/host/controller/transaction/Close-policy or shared-helper change.
  Retain exact distinct private/public baselines and qualified source identity.
- Default and authority criteria: selected catalog and accepted source/catalog
  context precede optional draft controls. Empty/unconnected first use retains
  the current open form and explicit source/catalog/creation review sequence.
  Existing connections retain the current collapsed default; no new auto-collapse
  on saved-open result, field edit, render, error or external delivery. Toggling
  merely changes visibility and never selects, connects, clears or approves.
- Draft and advanced criteria: source/catalog text, creation choice, selection,
  reviewed connection token/confirmation and pending content approval survive
  disclosure toggles. Preserve existing invalidation on actual edits or changed
  authority. Confirmed-connect retains its existing explicit consume/update/
  collapse behavior. Review/Connect errors keep correction reachable. Read-only
  hosts without settings keep connection editing unavailable as before.
- Action and layout criteria: F's fixed Preview/approval/Apply/recovery and G1's
  phase/elapsed/Cancel remain in their existing homes with identical guards.
  The shared disclosure has one keyboard-accessible command, arrow/checked truth
  and its field target directly beneath it. The saved context stays outside it.
  Inspect initial empty, connected collapsed, edited expanded, saved-open return
  and held/error states in applicable dark/light supported-size synthetic views;
  record scroll position so a scrolled capture is not labelled initial entry.
- Evidence/check boundary: preview only owned paths. Extend existing D1/F
  component tests for layout order, keyboard toggle and approval/draft guards.
  Follow the real Manager Databases entry through existing visible controls to
  saved-open completion, edit/toggle/return, unchanged saved bytes and normal
  Close/retirement using the existing finite harness. Component-injected error
  states stay labelled component evidence. Use the scoped journey/novice review
  with actual source/capture pins; full journey, all scales and human study stay
  separate. Reuse unchanged native Apply/recovery/Close witnesses at their own
  identities; no replay or binary campaign for this layout-only boundary.

Frozen stop: one hierarchy/disclosure adjustment only. No path elision/redesign,
other-operation wording, version acquisition, new service, widget recreation,
native writer or generic B acceptance loop. If the stock helper cannot preserve
the current signals/state, record the concrete mismatch before custom work.
Route new independent findings under existing owners rather than broadening I1.
Product fit: make the accepted local catalog obvious while preserving exact draft
intent, original authority and recovery. One coordinator suffices. Planning makes
no new UI acceptance or implementation claim and requires no application tests.

## SUITE-05I1 saved-context/draft hierarchy result — 2026-10-25

I1's bounded source criteria pass. Existing selected/connected catalog context is
before the original draft form; Edit connection draft reuses the stock shared
disclosure, arrow and keyboard behavior. Its original fields, handlers and
connection_options identity remain. Empty-first-use stays expanded, connected
defaults remain collapsed, saved-open does not consume the draft, and explicit
confirmed-connect retains its existing consume/update/collapse behavior. F fixed
content/recovery actions and G1 feedback/guards are unchanged. Read-only hosts
still hide editing. No controller/host/helper/native/lifecycle change occurred.
Visual review found the initial empty footer still recommended Preview without
a connected catalog. The pane-only first-use projection now names Open saved
connection or source/catalog entry and Review connection; unavailable editing is
labelled honestly. This fixes I1's first-use criterion without changing authority.

Final isolated Manager 0.6.7-alpha.1 compiles 936 Python files and passes 175
focused checks/eight explicit native opt-in skips. The initial new component
fixture omitted an executor, so stock guards disabled editing; the corrected
fixture supplies an idle stock executor. Failed results remain retained. One
final original-main saved-open/late-Cancel case passes visible keyboard draft
collapse/expand/return, unchanged draft/selection, saved catalog/settings/input
and unknown-field bytes, final closed/allowed policy and actual retirement.
Initial-empty and connected expanded/collapsed/returned dark/light native states
record scroll zero. Waiting frames are scrolled and are not called initial entry.
Component tests separately cover review tokens/content approval, held/error
correction reachability, read-only hiding and existing confirmed-connect delivery.

Fourteen final-source readable frames were inspected: eight native draft states,
two native waiting states and four supplied error/read-only Windows component
states. Offscreen glyph-box images are explicitly rejected for readability.
The attempted Windows pytest run still used offscreen because conftest forces
that platform. The same immutable qualified test function then passed all eight
supplied cases under stock QtTestScope in an isolated Windows process outside
pytest. Keep that assertion ledger/component capture level separate from native
catalog acceptance and don't sum overlapping tests. This inherited offscreen
limitation was already retained in earlier source qualification; no product-font
defect or global Qt policy rewrite is inferred. The pre-correction native cohort
and first failed component cohort retain their actual source identities.

Scoped heuristic UI_REVIEW.json and the required manager-tag-database-review
source_component CLI gate accept I1 only. Comparison: this pane's mature shared
Review details disclosure and F fixed actions. Exact paths remain visible;
expanded task-local forms/details can scroll. No geometry audit, all-keyboard/
all-scale pass or novice study is invented. Actual connection-error replay,
full B/parent journey, package/live-data/hardware/human gates remain open. Known
Apply helper admission jargon stays UI-06, next bounded Plan SUITE-05J.

Evidence: .tmp/hourly-suite05i1-20261025-2158, CHANGE_MAP.json,
QUALIFICATION_PUBLISH.json, export-publish-tests.xml, native-publish.xml,
native-publish-feedback/RESULT.json, standalone-components.json, UI_FINDINGS.md,
UI_GATE.json, CLOSE_REUSE.json, STAGING.json and CI.json. Final inventory SHA256:
acc9a768e29b942d013f59cfe5c84986a1dba9eebd0d40594053b4f109d45c6c.
All 1009 staged allowlisted blobs equal qualified disk bytes; privacy/inventory/
identity/changed-input whitespace checks pass, without claiming inherited export
whitespace globally clean. Public source
[91e9e0ba](https://github.com/DigitalSteel/CollectiGen/commit/91e9e0bac8355f83cf0382ee13e18bc6ab8b3ab7)
is pushed/read back on codex/manager-catalog-draft-hierarchy-20261025. GitHub
reports no statuses, check runs or Actions runs. No binary/release/default branch
or production profile changed. Retained 36edeaf9 source, exact private pane byte
delta and reversible map/journey deltas preserve scoped recovery. Separate
private/public inherited summaries and original line endings are preserved;
private old metadata and unrelated dirty work are not transplanted or published.
Affected map reference uses the exact owned untracked pane admission; existing
error rows are unchanged, not a global navigation pass. Product fit: put accepted
local catalog authority first while preserving optional draft intent and recovery.

Next SUITE-05J Plan freezes only the existing Apply helper's user-facing
cancellation explanation, including before-start versus request-and-wait and
retained saved/recovery outcome. Inspect existing canonical semantics and text;
do not reopen proven native cancellation, add a writer/job or sweep unrelated
messages. Plan ends with a minimal copy/projection brief or justified disposition.

## SUITE-05J Apply cancellation helper plan — 2026-10-25

J is complete planning; J1 implements one helper-copy change. Baseline is public
91e9e0ba / Manager 0.6.7-alpha.1. PLAN.json in
.tmp/hourly-suite05j-20261025-2228 pins the source inventory, pane/controller,
existing delivery/context checks and prior UI/retirement evidence. No competing
active owner or staged work was found; Codex's supported update check is current.

The existing authorized Apply gate label says cancellation after admission waits
for saved work and retains recovery. This is the recorded UI-06 jargon finding.
Original _Operation.enter/cancel locking prevents entry if cancellation wins;
otherwise the same worker continues through native result/observation delivery.
Existing saved Apply delivery checks retain its outcome during Close. No native
defect is established; cancellation is not undo or guaranteed successful Apply.

### SUITE-05J1 frozen implementation brief

- Owner: only the authorized Apply gate helper text in
  suite_core/manager/tag_database_ui.py::TagDatabasePane.render; reuse its wrapped
  QLabel. Preserve the unqualified-host branch, all controls/guards, reviewed
  token, draft, selected catalog and original controller/worker/receipt/Close.
- Proposed copy: Apply uses this exact review. Cancel can stop work before it
  starts. Otherwise, wait for the result; saved changes and available recovery
  information are kept. Punctuation/wrapping may change without changing meaning.
- Acceptance: plain language, possible pre-start cancellation and waiting after
  work starts; no promise of instant stop, undo, success or a receipt for every
  outcome. No related status/phase rewrite, new component/service or native change.
- Checks: preview owned paths; self-review copy against the pinned semantics.
  Reuse affected pane/context guards; do not add literal-mirroring tests. Inspect
  readable dark/light supported-size helper frames and fixed-action reachability
  using the existing finite source recipe and scoped novice review. An unchanged
  saved-open/Close route may give current smoke/saved-byte/retirement evidence;
  it does not establish native Apply cancellation. Retain native Apply/recovery
  witnesses at their original identities; no fault/recovery replay or full suite.
- Evidence/publication: existing stock Windows capture path; offscreen glyph-box
  images are not readability proof. Keep source/component/package levels distinct.
  Preserve separate private/public baselines and exact recovery delta; publish
  only qualified allowlisted source with normal readback/CI disposition.

Stop after this one helper's source acceptance. Route independent gaps to their
owners; full B/journey/package/live/hardware/human gates stay open. Product fit:
clarify one local cancellation decision while preserving saved/recovery authority.
One coordinator suffices. J makes no app change, launch, runtime test, deployment
or publication; planning needs documentation checks only. J1 is next Implement.

## SUITE-05J1 plain Apply helper result — 2026-10-25

J1's one-helper source scope is accepted. Only the authorized Apply gate text
changes: possible pre-start cancellation, otherwise waiting for the result with
saved changes and available recovery information kept. It promises no undo,
instant stop, successful Apply or recovery receipt for every result. The wrapped
label, unqualified-host branch, all other pane bytes and original review/control/
controller/host/worker/receipt/Close behavior are unchanged. Exact single-byte-
replacement deltas preserve distinct private/public baselines and line endings.
Product fit: make one local cancellation decision legible without changing saved
or recovery authority. No new literal-mirroring test or custom component exists.

Final isolated Manager 0.6.8-alpha.1 compiles 936 Python files and passes 175
focused checks/eight explicit native opt-in skips. One unchanged original-main
saved-open/late-Cancel/draft-roundtrip smoke passes exact catalog/settings/input/
unknown-field/draft preservation, final policy and physical retirement. This is
not execution of native Apply cancellation. Four actual supported-size Windows
dark/light initial-empty and connected helper frames were inspected: full text
is readable without clipping; fixed review/recovery/status remain reachable.
Scoped heuristic UI_REVIEW.json and the required source_component CLI gate accept
J1 only. Retained Apply/recovery/deadline evidence keeps its original identity;
no native write/fault/recovery replay, full suite, geometry audit, all-keyboard/
all-scale, novice study or packaged/live/hardware qualification is inferred.

Evidence: .tmp/hourly-suite05j1-20261025-2258, CHANGE_MAP.json,
QUALIFICATION_PUBLISH.json, native-publish-feedback/RESULT.json, native-publish.xml,
export-publish-tests.xml, UI_FINDINGS.md, UI_GATE.json, CLOSE_REUSE.json,
STAGING.json and CI.json. Final source inventory SHA256:
a7223e8f163d47ac42061a937c9cfca1306caf1519152f65234bc0cd1ade678d.
All 1009 staged allowlisted blobs match qualified disk bytes; inventory/privacy/
identity/changed-input whitespace checks pass, without a global inherited export
whitespace claim. Public source
[4f100499](https://github.com/DigitalSteel/CollectiGen/commit/4f100499d4f6d2201171b969bee1c1a33dee07a5)
is pushed/read back on codex/manager-apply-cancel-guidance-20261025. GitHub reports
no statuses, checks or Actions runs. No binary/release/default branch/production
profile changed. Retain 91e9e0ba source and exact helper delta for scoped recovery;
unrelated private data/baselines and old private metadata are preserved.

No new independent defect was found. Full B/parent review remains partial. The
existing B1/B2 review packets explicitly leave full keyboard/novice/expert/scales
open. Next SUITE-05K Plan bounds only one keyboard-only connection draft review
and return route from the real Manager entry. Freeze focus traversal, visible
review/result and draft/selection/approval/saved-state criteria; no Connect/Apply,
recovery/fault replay, broad scale matrix or generic B re-evaluation. This closes
no keyboard criterion yet; prior controlled Space/Tab observations stay scoped.

## SUITE-05K keyboard connection-review plan — 2026-10-25

K is complete planning; K1 owns the finite harness/qualification child. Baseline
is public 4f100499 / Manager 0.6.8-alpha.1, inventory
a7223e8f163d47ac42061a937c9cfca1306caf1519152f65234bc0cd1ade678d.
.tmp/hourly-suite05k-20261025-2328/PLAN.json pins actual source and prior smoke/
retirement evidence. One supported Codex update check reports current; no competing
active owner or staged work was found. No user profile/Local Only data is involved.

The existing observer uses QTest mouse navigation, setFocus and ensureWidgetVisible.
Its prior Space/Tab successes remain controlled observations, not a whole keyboard
route. Stock PageNavigationList supports arrow navigation and maps semantic page
indices separately from visual rows; don't assume a canonical index is a Down-key
count. The existing shared disclosure and two explicit pane Tab links are reusable.
prepare_connection is explicitly read-only and returns an immutable review/token;
catalog initialization/settings publication belong to separate Confirm code.
Actual field edits discard prior connection review and uncheck confirmation.
No product focus defect is established by this planning inspection.

### SUITE-05K1 frozen implementation brief

- Owners: existing finite tools/acceptance/manager_catalog_recipe.py,
  tests/test_manager_catalog_recipe.py and docs/MANAGER_CATALOG_RECIPE.md, plus
  affected evidence references. Reuse original public main/controller/host and
  stock Qt events. No new UI automation service, controller, worker or focus API.
- Route: after one recorded top-level window activation, use ordinary keyboard
  traversal to Databases and Open saved connection once. Wait for the original
  saved read to settle, then reach the existing draft/source/catalog/creation
  controls. Enter only pinned synthetic approved source and existing
  catalog paths, explicitly choose existing-catalog mode, and invoke Review
  connection once. Observe the original host's delivered visible review, then
  return/collapse through the same keyboard controls without Confirm/Connect.
  Initial activation is outside the claimed keyboard segment; cleanup normal
  Close may also be outside it and must be labelled separately. No full OS-wide
  keyboard or full-application-journey claim follows from this bounded segment.
- Input/focus rules: send Tab/Shift-Tab/arrows/Space/Return/text only to the actual
  observed focused control (or top-level for initial Tab). Record semantic control
  identity, focus transitions and visible state. Never use mouse events, setFocus,
  setCurrentRow/index, direct handler clicks, forced scrolling, injected completion
  or preselected review inside the claimed segment. Stock application reactions
  are allowed. Bound each traversal by one focus cycle or explicit finite step
  budget; stop on the first repeated/unreachable target, retaining evidence rather
  than resetting focus or retrying until it happens to pass.
- Authority/outcome: exactly one original read-only connection review, no Connect,
  Apply, selected recovery, new catalog or deliberate fault. Typed fields/creation
  intent and selected saved catalog survive visibility/return actions. Real edits
  still invalidate old tokens/confirmations; the new review starts unconfirmed.
  Don't mistake preserved draft intent for permission to retain stale approval.
  Pin both original saved-open and review operation/Future/results; compare catalog/settings/input/
  unknown-field bytes before/after; normal owner drain/policy/retirement required.
- Checks/evidence: extend the existing registered recipe with explicit input/source
  pins and an oracle rejecting mouse/focus-jump traces or missing/no-op review.
  Preview owned paths; test admission/oracle failures proportionally. Run this one
  source route and inspect dark/light entry, decision/review and return/failure
  captures with actual scroll/focus recorded. Require scoped novice/UI receipt
  and source identity/privacy checks; component hooks remain component evidence.
  No new native Apply/fault/recovery replay, broad scale matrix or full suite.
- Failure boundary: one concrete focus/semantic failure justifies a separate narrow
  application-fix child with exact ownership, not a broad shell refactor. Keep K1
  incomplete until its route passes; preserve failures and drain safely without
  forced exit, uncertain replay or duplicate operation. A missing admitted fixture
  is an explicit blocker. Preserve application bytes/version when only tooling
  changes; source publication remains allowlisted and qualified only to this route.

Product fit: make local connection review keyboard reachable without hidden jumps
or loss of draft/authority. One coordinator suffices. Full B/parent, novice study,
all scales, packaged/live/hardware criteria remain open. K performs no app/harness
change, launch, runtime test, deployment or publication; documentation checks only.

## SUITE-05K1 keyboard review result — 2026-10-26 UTC

Accepted one bounded keyboard connection-review/return segment. After labelled
one-time top-level activation, 44 actual-focus key/text events reach Databases,
Open saved connection, existing draft fields and one original read-only review,
then collapse/return. Both original operation/Future identities settle; approval
stays unchecked, selection and draft intent survive, exact catalog/settings/input
and unknown-field bytes remain unchanged, and normal Close retires the original
process. No observer mouse, widget focus/index/handler or forced-scroll shortcut;
traversal stops on one cycle or 64 steps per target. Cleanup Close is outside the
claimed keyboard segment. No Connect/Apply/recovery/fault/native write occurred.

The initial observer's final Close snapshot lacked its retained operation binding;
its failed receipt stays in .tmp/hourly-suite05k1-20261025-2358. Bind only the
already-retained review operation/Future, then qualify a fresh immutable export
and fresh run. Final checks: 178 passes/nine explicit native opt-in skips, 936
Python files compile, one native route pass; six inspected dark/light entry,
review and return frames and source_component UI gate pass. Expanded draft puts
detail text below the viewport; keyboard collapse exposes full source/catalog/
create-No/content/inventory/consequence text. Reviewed/not planned as a new defect
at this size because the tested return provides a legible route. Other sizes
remain unqualified. Full journey, other keyboard routes, scale matrix, novice
study and packaged/live/hardware evidence stay open under their existing owners.

Only recipe, tests and guide change. Application bytes and Manager 0.6.8-alpha.1
identity stay unchanged against J1; no application deployment/version bump.
Reuse stock Qt events and original services, preserving saved/recovery authority.
Evidence: .tmp/hourly-suite05k1-20261026-qualified, QUALIFICATION_PUBLISH.json,
native.xml, native-keyboard-qualified/RESULT.json, UI_REVIEW.json, UI_GATE.json,
APPLICATION_REUSE.json, STAGING.json, PUSH.json and CI.json. Qualified inventory:
ebbf2a15252732e4919fe5cc137d73e275f82adc6ec39595813884685fc9a511.
Public allowlisted source [25955c49](https://github.com/DigitalSteel/CollectiGen/commit/25955c4929cfe967362022b6b84ce7faeb8b6521)
is pushed/read back on codex/manager-keyboard-review-20261026; all 1009 staged
blobs match. No statuses/checks/Actions runs; no CI pass claim. Roll back only
three tooling paths to pinned J1 export 4f100499; preserve failed evidence, other
source, profiles and saved data. No release/binary/default branch was changed.

## SUITE-05L scale-witness plan — 2026-10-26 UTC

Plan complete: retain the existing UI-06 scale gap, not a new application defect.
K1 proves one supported-size route, not logical client size/DPR qualification.
Research/reuse: original recipe owns window.resize and theme captures, Qt owns
scaling/events/scrolling, and K1 already traverses controls without forced scroll.
Its captures record focus/scroll but omit explicit client size/DPR. This named
measurement and one smaller viewport witness justify a bounded harness extension;
no custom automation/geometry service or OS display-setting change is needed.

### SUITE-05L1 frozen implementation brief

- Depends on completed K1/L. Own only existing recipe, its tests/guide and affected
  evidence references. Single coordinator; preserve application bytes/version.
- Extend explicit pinned keyboard recipe admission for one 1280x720 logical
  client request using stock Qt sizing/scaling, with actual client geometry,
  screen available geometry, DPR and resulting pixel dimensions recorded. Reject
  unsupported/clamped geometry rather than labelling another size a pass. No
  global display settings or new dependencies; no full matrix.
- Reuse one saved-open/read-only-review/keyboard-return route and original owners.
  Require reachable controls, legible exact returned review/status and preserved
  intent, unchecked approval, saved bytes, policy and original retirement. Capture
  entry/review/return dark/light at that one geometry. No native write, Apply,
  fault, recovery replay or private focus/index/scroll shortcut.
- Add focused geometry-admission/oracle negatives and run proportional affected
  tests plus this one admitted native route. Inspect actual pixels and bind the
  registered execution/UI evidence. Never infer usability or package/full-scale
  qualification. A first concrete reachability/clipping failure remains failed,
  drains normally and routes to a separate bounded app-fix child; no blind retry.
- Plan-only L ends here. Next action L1 Implement; do not silently extend L into
  harness code or reopen generic B acceptance. Full B/parent stays partial.

## SUITE-05L1 measured viewport result — 2026-10-26 UTC

Implemented the finite optional keyboard client_size [1280,720] request and
per-capture actual client/screen/DPR/pixel measurements. Other scenarios/sizes,
non-integer requests, missing/clamped/inconsistent measurements are rejected.
184 focused tests/nine explicit native opt-in skips pass; 936 Python files
compile; one original Windows read-only keyboard route technically passes.
All six captures measure client 1280x720, DPR2, pixels 2560x1440, available screen
1920x1032. Original operation/Future delivery, draft/selection/unchecked approval,
exact saved catalog/settings/input/unknown fields, normal Close policy and actual
process retirement pass. No OS settings, app bytes/version, native writes,
Apply/recovery/fault routes or dependencies changed. Stock Qt remains the owner.

VISUAL ACCEPTANCE IS INCOMPLETE. All six dark/light frames were inspected.
Returned details remain below the short body viewport, with only part of the
Review details header visible; expanded review similarly shows only its section
header. Readable review-ready status does not prove exact review legibility.
The fixed action/recovery footer is readable but leaves limited body height.
Severity: medium workflow acceptance issue, no observed mutation/safety failure.
L1 remains Evaluate/incomplete. No public push, release or package qualification;
CI after push is inapplicable. Do not relabel the technically passed RESULT.json
or earlier larger-size K1 evidence as a complete small-viewport acceptance.

Evidence: .tmp/hourly-suite05l1-20261026-0028, CHANGE_MAP.json,
QUALIFICATION_PUBLISH.json, export-publish-tests.xml, native.xml,
native-viewport/RESULT.json, UI_FINDINGS.md, UI_REVIEW.json, UI_GATE.json and
EVALUATION.json. Candidate inventory SHA256:
bfa2d88e569372573e3749c112a316dd505c877d416b95dc45e3c73833c9f832.
UI gate intentionally retains four failed-state findings and incomplete-review
disposition. All non-tooling bytes match K1. Scoped tooling recovery is the three
files in pinned K1 export 25955c49; no app/data rollback is needed. Failed visual
evidence remains retained. Product fit: measure one local review workflow while
keeping source, draft, saved-data and recovery authorities unchanged.

## SUITE-05L2 detail-reading correction plan — 2026-10-26 UTC

Plan complete; source reuse prevents premature shell refactoring. The pane already
has a QScrollArea, stock Review details disclosure, sections selector and a
QTextBrowser named Tag transaction review details (minimum height 180). Explicit
Tab order links detail_options to sections. L1 ends its route focused on the
collapsed connection draft, not the review reader. Its captured clipping proves
failed acceptance of that route, not inability to reach the reader. Deduplicated
under UI-06/L1; no separate application bug is asserted from this evidence alone.
No stock-keyboard reading trial or app edit occurs in this planning deliverable.

### SUITE-05L2A frozen implementation brief

- Depends on completed L2 plan and the retained L1 witness, not completed L1.
  Own existing recipe/tests/guide and affected evidence references. Read-only pane
  inspection is allowed; application writes require a separately bounded child
  after a concrete stock-route failure. Single coordinator.
- At exactly admitted/measured 1280x720, extend the read-only keyboard route after
  draft collapse to reach existing detail_options/sections/details via actual
  focus and stock Tab/Space. Preserve the one-cycle/64-step target limit; no
  observer setFocus/index, handler, mouse or forced scrolling. Do not reopen or
  replay review. Existing application autoscroll is allowed.
- Demonstrate an explicit reading sequence for exact source/catalog/create-No,
  content/inventory and connection consequences. If text needs internal scrolling,
  permit only focused keyboard PageDown/PageUp with a finite recorded budget,
  first/last-position detection and at most two extra reading frames per theme.
  Preserve draft, selected saved catalog, same review token, unchecked approval,
  exact saved bytes, original drain/Close/retirement and measured geometry.
- Focused admission/oracle checks plus one fresh pinned original native route and
  actual dark/light pixel review must pass. Bind the current registered test,
  source/capture/JUnit receipt. Existing failed L1 UI receipt remains immutable;
  a new accepted witness may close only its named reading gap and then L1.
- First concrete unreachable/clipped reading target stays failed and drains
  normally. Then propose one bounded pane/focus/scroll app-fix child, using actual
  failure evidence. No broad footer/shell redesign, scale matrix, native mutation,
  recovery replay, new runner or repeated generic B acceptance.

Next L2A Implement is the narrow next action; full journey/other scales/novice/
packaged/live/hardware boundaries remain open. No user testing is required to
advance this synthetic read-only discriminator.

## SUITE-05L2A focused reader result — 2026-10-26 UTC

The finite stock-keyboard reading discriminator is implemented and executed once.
Explicit measured recipe read_details=true follows draft collapse through the
existing detail disclosure, Connection review selector and QTextBrowser using
actual focus. It never reopens review, injects focus/index/handler/mouse/scroll,
or changes application bytes/version. Start/end frames and text hashes bind the
same delivered review. Source/catalog/draft/selection/token/unchecked approval,
exact saved catalog/settings/input/unknown fields, normal Close policy and actual
process retirement pass. One optional focused PageDown is the finite limit;
none was sent here because the internal scrollbar already reported its end.

189 focused tests/nine explicit native opt-in skips and the original native route
technically pass. 936 Python files compile; public inventory/privacy/identity
checks pass. VISUAL ACCEPTANCE REMAINS INCOMPLETE. Six entry/review/return frames
are byte-identical to the previously inspected L1 frames; exact reuse pins are
retained. Four new dark/light reader frames were inspected. Real reader focus
exposes source/catalog/create-No and part of content version, but inventory and
connection consequences remain below the outer viewport in both themes.
All four frames measure reader viewport height190, visible height71, internal
scroll/min/max0 and outer scroll308. A full internal viewport/document is therefore
not a full visible reading area. Technical RESULT.passed must not be promoted
to visual acceptance. Existing UI-06/L1 clipping now has a concrete stock-reader
failure witness; deduplicate it under SUITE-05L3 rather than another generic bug.
Severity medium workflow failure; no observed mutation/safety regression.

L1 and L2A remain Evaluate/incomplete pending the L3 correction. No blind retry,
larger-size substitution, native mutation/recovery replay, release, package or
public push occurred; CI after push is inapplicable. No human test is needed to
advance the synthetic correction. Product fit: test the existing local reader
while preserving original data/recovery authority and avoiding a replacement UI
automation service. Only recipe/tests/guide change; scoped tooling recovery is
the pinned L1 source in .tmp/hourly-suite05l1-20261026-0028/export-publish.

Evidence: .tmp/hourly-suite05l2a-20261026-0059, CHANGE_MAP.json,
QUALIFICATION_PUBLISH.json, native.xml, native-reader/RESULT.json,
export-publish-tests.xml, APPLICATION_REUSE.json, REUSED_CAPTURES.json,
UI_FINDINGS.md, UI_REVIEW.json, UI_GATE.json and EVALUATION.json. Candidate
inventory SHA256: 3256ace129db6024df36500c6a98df2e0c3d38e071fdcf18586490ecbc26a61c.
Retain both failed visual receipts and the earlier published K1 scope unchanged.

### SUITE-05L3 frozen application-correction brief

Plan complete from concrete L2A evidence; next action is implementation, not
another observer-only discriminator or generic B evaluation.

- Outcome: at measured 1280x720, ordinary keyboard focus must give the existing
  review reader a genuinely visible viewport with stock internal scrolling.
  Exact source/catalog/create-No/content/inventory/consequences must be readable
  across the existing bounded start/end sequence. Preserve larger-size behavior,
  fixed action/recovery/status reachability, draft/selection/token/unchecked
  approval, saved bytes, original Close/drain/retirement and accessibility names.
- Owners: suite_core/manager/tag_database_ui.py and focused context tests; existing
  recipe/tests/guide may tighten evidence. Only required version/manifest/history/
  whats-new identity files and affected docs/references join the patch, following
  VERSIONING.md. No controller/host/executor/Close/native transaction logic edits.
- Reuse the existing QScrollArea, shared disclosure and QTextBrowser. Apply the
  smallest pane-local stock Qt focus-visibility/sizing correction supported by
  the measured visible rectangle; do not add a new reader, generic geometry
  framework or runner. The 71/190 witness rules out accepting internal max0 as
  proof of legibility. Avoid magic height or a larger minimum window masquerading
  as 1280x720 support. Keep fixed footer actions reachable; no shell redesign.
- Tighten focused-reader evidence/oracle to reject outer clipping (visible region
  shorter than the reader viewport) and add a negative case. Do not lower visual
  criteria, change saved input, widen keyboard/page budgets or force observer
  scrolling to make acceptance pass. Pixel inspection still checks text legibility.
- Before deployment use proportional pane/context, recipe/admission/oracle and
  delivery checks. Deploy the immutable allowlisted source only to the synthetic
  target, with exact pane/identity preimage recovery. Run the corrected measured
  reader once and the existing larger-size keyboard route as the affected
  regression boundary; inspect required dark/light states. No all-scale/full-suite
  cycle or native mutation/recovery/fault replay is triggered by this pane fix.
- If clean, finish source/UI/privacy/identity/checkpoint checks, narrow local
  commit and authorized public-source push/readback/CI inspection. Keep distinct
  private/public bytes and failed receipts; no production profile or binary release.
  Accepted new evidence may close L2A and L1's named gap; old incomplete receipts
  remain immutable. Full journey/novice study/other scales/package/live/hardware
  criteria retain their own owners. In-scope correction failures stay in L3,
  with diagnosis rather than new observer-only planning loops.

## SUITE-05L3 reader viewport correction accepted — October 25, 2026 (America/New_York)

The existing pane now bounds its text reader by the actual outer viewport and
reveals the full reader viewport on ordinary keyboard focus. It uses stock Qt
scrolling, the shared disclosure and the same QTextBrowser; a pane-owned Qt timer
coalesces geometry changes only. No controller, host, executor, original work
timer, native transaction or Close policy changed. The visible-region oracle now
rejects any focused reader viewport clipped by its outer container.

Final source Manager0.6.9-alpha.1 passes 191 focused checks/nine explicit native
opt-in skips, compiles936 Python files, and passes two sequential original-main
native routes. The small client remains exactly1280x720/DPR2 throughout: reader
viewport182/visible182 in both themes, with exact source/catalog/create-No/content/
inventory/consequences fully legible. The existing larger route measures actual
1920x1060/DPR2 and retains readable returned details. Sixteen pinned dark/light
frames cover entry/review/return and small reader start/end; fourteen distinct
frames were inspected, with two exact start/end duplicates sharing inspected
pixel identities. Scoped source_component review and required CLI gate accept
the correction and the named L1/L2A reading gap. Intermediate draft-focused frames
still require the explicit tested Tab continuation into the reader; old incomplete
receipts are not relabelled. Larger/default behavior and fixed action/recovery/
status reachability remain intact. Broader first-use hierarchy stays UI-06.

Both original processes preserve exact saved catalog/settings/input/unknown-field
bytes, draft/selection/token and unchecked approval, drain and retire normally.
No native mutation/fault/recovery replay, normal user profile, package, model,
hardware or all-scale qualification is inferred. Original mutation/recovery
witnesses retain their own source identities. L1, L2A and L3 are complete only
for this bounded source route; full B/parent and full journey remain partial.

The first source attempt grew the window during review and was rejected. Its
normal retirement/failed receipt remains in .tmp/suite05l3-20261026-0120.
The original component fixture also forced1080p; after-show resize and exact-size
assertions corrected that false coverage and exposed a one-pixel clip. Final
source removes the viewport-derived positive minimum and reveals viewport edges.
A read-only Astra/high consultation supplied a sizing hypothesis; primary
integration and fresh evidence establish the final result, not the consultation.
No guard, viewport request or page budget was weakened; no same-input retry.

Evidence: .tmp/suite05l3-20261026-0120-qualified, CHANGE_MAP.json, REUSE.json,
REPAIR_NOTE.md, DIAGNOSTIC_REVIEW.json, QUALIFICATION_PUBLISH.json,
export-publish-tests.xml, small.xml, larger.xml, native-small/RESULT.json,
native-larger/RESULT.json, UI_FINDINGS.md, UI_REVIEW.json, UI_GATE.json,
APPLICATION_REUSE.json, STAGING.json, PUSH.json and CI.json. Inventory SHA256:
3e96f52df3eacc3f99eab47627c4a59969d612b58d45dcc386b79bb9a3b89263.
All1009 staged allowlisted blobs match the qualified source. Inventory/privacy,
identity and changed-input whitespace gates pass. Public source
[76920536](https://github.com/DigitalSteel/CollectiGen/commit/76920536211a9aa4e79a402f386c2a8651e99b4a)
is pushed/read back on codex/manager-reader-viewport-20261025; GitHub reports no
statuses/checks/Actions runs, not a CI pass. No binary/release/default branch or
production profile changed. Appropriate patch version0.6.9 and source release notes/
manifest/history agree; older private metadata remains intentionally distinct.

Exact private/public pane preimage edits and public identity pins are retained in
docs/patches/SUITE-05L3-pane.json and SUITE-05L3-public-identity.json. Reverse unique
edits only after matching the after hash; verify the exact before hash. Prior
qualified0.6.8 source is retained. Recovery is scoped to pane/identity/tooling,
never a global saved-data restore. Product fit: make one local review decision
readable while retaining existing workflow, saved-state and recovery authority.

## SUITE-05M acceptance-index plan — October 25, 2026 (America/New_York)

Plan complete; no new native run or application change. The earlier B matrix
already pins six native criteria and27 evidence files. B2's retained remaining
label is exactly: Full novice/expert/keyboard/other scales/delayed Manager journey
remains UI-06. Do not repeat a generic B execution or manufacture a full matrix
from that broad label. Known bounded deltas now have named results:

| Boundary | Current disposition | Remaining owner |
| --- | --- | --- |
| Six native transaction/preservation criteria | Historical B/B2 witnesses; keep original source pins | B final review disposition |
| Fixed action/detail reachability and saved context | F/I1 source slices | Full journey UI-06 |
| Saved-open delay/Cancel and completion guidance | G1/H1/J1 scoped proofs | Other delayed routes UI-06 |
| Keyboard connection review/return | K1 plus current small reader/larger regression | Other keyboard routes UI-06 |
| Exact small reader geometry/legibility | L1/L2A closed by L3 current accepted witness | Other sizes/UI-06 |
| Full novice/expert journey, other scales and packaged/live/hardware | Not promoted by scoped results | UI-06 and original release owners |

### SUITE-05M1 frozen acceptance-index brief

- Documentation/evidence reconciliation only. Depends on completed L3; update
  the existing acceptance contract and canonical roadmap, not a second task board.
- Refresh only the remaining-review delta against the existing B matrix. Bind
  accepted F-through-L3 receipts, exact source identities, and current renderer vs
  unchanged native authority. Preserve all historical failures and held criteria.
- Replace vague remaining labels with exact declared criteria/owners and matching
  evidence level. Identify one genuinely missing named criterion or an explicit
  non-transferable boundary; do not invent new UI features or replay native writes.
- Finish with a concrete remaining acceptance index and one dependency-safe next
  action. B/parent completion requires all original criteria and review; no waiver
  based on accumulated test counts or an altered old receipt. Planning/review can
  end with an honest unresolved boundary rather than another generic test loop.
- Check document links/IDs/structure and source/evidence pins. Application/UI/full-
  suite checks trigger only for a new concrete mismatch, under its own bounded
  child. No new implementation or runtime test occurs as part of M's plan.

## SUITE-05M1 current acceptance index — October 25, 2026 (America/New_York)

Reconciliation complete; documentation/evidence only. The existing B matrix's
27 retained evidence hashes match. Seven scoped accepted receipts (F, G1, H1,
I1, J1, K1, L3) retain their original levels and source identities. All61 source
bindings resolve exactly: retained immutable files/exports, current matching
bytes, or a matching historical Git blob in the bounded lookup. Historical root
observer/test paths are not relabelled as current; a stored accepted UI gate is
not a fresh acceptance against today's mutable root paths. No unresolved binding
was found. Original failed receipts and six native criteria remain unchanged.

Current qualified Manager0.6.9 inventory remains
3e96f52df3eacc3f99eab47627c4a59969d612b58d45dcc386b79bb9a3b89263,
public commit76920536211a9aa4e79a402f386c2a8651e99b4a. The original six native
authority files (connection/admission/identity/Pack/transactions/native host) are
byte-identical to B. Four other original source files differ in the current
export: Manager main, controller, pane and Encyclopedia UI host. Six old test/
runner files are outside this component export; absence is not a matching-source
claim. Current L3 read-only entry/reading/Close evidence and preserved authority
do not promote historical Apply/recovery outcomes into a whole current journey.

| Declared criterion | Exact evidence and level | Disposition / remaining owner |
| --- | --- | --- |
| Original entry, reviewed connection, Apply, reopen, stale refusal, selected interrupted recovery | Existing B/B2 native original-entry and preservation records; all27 prior matrix evidence pins verified | Native criteria remain witnessed on their pinned cohorts; no replay or requalification claim |
| Pending Close, Cancel pending close, retained Future and fresh Close | E3 close_after_deadline events include visible_cancel_close_once; exact result pin/normal retirement verified | Historical native witness already exists; do not create a duplicate Cancel Close task merely from the broad B2 label |
| Review/action/detail reachability and saved context | F's preserved entry/decision/saved/reopen states and I1's empty/expanded/collapsed/error/read-only source states | Accepted scoped renderer cohorts; broader default/expert journey review remains UI-06 |
| Saved-open delay, operation Cancel and completion guidance | G1/H1 accepted waiting/cancel-requested/settled states, J1 helper scope | These exact delayed states are covered; other delayed routes are not inferred and no speculative delay matrix is added |
| Keyboard connection review/return and small reader | K1 plus L3's new1280x720 reader182/182 visible and existing larger-route regression | L1/L2A/L3 named gap closed; other keyboard routes/sizes retain UI-06 boundary |
| Advanced inspection of protected review fields | UI_JOURNEYS advanced_user.customization and overload_guard declare this; current L3 shows a connection review, while F's decision witness stays at its older renderer identity | SUITE-05N Plan checks exact reuse first, then bounds only any missing current protected-review presentation; it does not reopen F's saved-data result |
| Advanced selection of an exact supplied recovery receipt | UI_JOURNEYS advanced_user.customization; current L3 frames explicitly have no approved receipt supplied; native recovery proof remains B/E3 | Separate SUITE-05P Plan for any missing current selection/presentation review; no recovery execution or new authority is implied |
| Full journey acceptance | manager-tag-database-review remains partial; B2's broad untested-state label is preserved as historical | B/parent stays open. Combine only exact criteria/owners/levels; no automatic full novice study, every scale, package, live or hardware promotion |

The next two advanced-review boundaries are deliberately split before coding:
protected-edit review presentation (N) and exact-receipt selection presentation
(P) have different inputs and consequences. Both plans must inspect their
existing F/B/renderer witnesses first. If an exact criterion already has valid
matching evidence, close that plan by reuse instead of creating another patch.
If not, freeze one observable read-only review outcome, exact fixture admission,
owners, checks and a narrow implementation child. A missing admitted fixture is
a blocker, not permission to borrow a live/default catalog or replay uncertain
recovery. Protected edits, review/approval and receipt identity must not broaden.

No application/source artifact, version, test, native process, deployment,
publication or prior evidence record changed in M1. Only deterministic document/
pin checks apply. No new independent application defect was accepted. The existing
declared advanced-review gap gets stable N/P owners; delayed/Close/reader work is
not reopened. Product fit: keep progress traceable by reusing canonical services
and evidence rather than growing another generic B refactoring/test loop.

Evidence: .tmp/hourly-suite05m1-20261026-0200/RECONCILIATION.json retains each
historical hash, all61 resolved binding locations/revisions, current source
comparison and exact Close/Cancel witness. Current source/CI remain as recorded
by L3; no new GitHub source export or CI pass is claimed. Next narrow action:
SUITE-05N Plan, one protected-review presentation reuse/admission decision.


## SUITE-05N protected-review plan — October 25, 2026 (America/New_York)

Planning complete. F explicitly accepted fixed action reachability/detail
disclosure, not an assertion about selecting a nonzero protected-edit row and
reading its field semantics. Its source pins still match retained files. Static
comparison of the F/current review projection and section-selection functions
is retained in PLAN.json; matching helpers support reuse but do not supply the
missing visible-state assertion. F's saved-data proof remains unchanged. No new
application defect is inferred and no native/UI execution occurred in this plan.

The canonical test_user_edits_are_presented_and_default_only_holds fixture already
creates a typed accepted MERGE_UPDATE preview with stable ID fox, protected display
and aliases, and retained My Fox/Mine values. Reuse it rather than inventing a
catalog or parser. The qualified0.6.9 formatter is byte-identical to F's formatter and labels Tag,
Stable ID and Protected local fields retained, showing local/proposed result
values with friendly field labels. The dirty root formatter differs; it is not
this qualified source cohort and must not replace it in acceptance. Here proposed
result means preserved local edits, not an incoming overwrite. Existing native UI
fixtures execute transactions and deliberately block application imports; their
guards must remain intact and their offscreen/component level cannot become
original-main-entry evidence.

### SUITE-05N1 frozen brief: inspect one supplied protected review

- Outcome: a visible selection of Protected user edits exposes its nonzero count,
  stable ID, protected field names and readable retained values without losing
  draft, catalog selection, review identity or unchecked approval. Entry is the
  explicitly supplied-review Pane component precondition, not a native entry or
  saved mutation claim. Parent manager-tag-database-review stays partial.
- Reuse the typed fixture above, strict DatabaseActionsController acceptance,
  project_database_review, TagDatabaseChoice/TagCatalogTransactions and existing
  Qt fixture/capture helpers against the immutable qualified0.6.9 export (test-only
  overlay if needed). Pin the loaded module paths/hashes; do not test the dirty
  root formatter and transfer its result to the public artifact. Use an isolated
  generated fixture only. Prove valid
  exact types, accepted review identity and nonzero protected rows before capture;
  use no production default, Local Only data or admission/type-check bypass.
  Component setup may supply state explicitly; record that limitation. Writers
  must be fail-closed spies with zero calls, and no native enrollment is needed.
  If the typed component seam cannot represent this state, retain that concrete
  blocker instead of widening into native transaction setup.
- Owned implementation paths: existing suite_core/tests/test_tag_database_ui.py;
  a dedicated suite_core/tests/protected_review_ui_fixture.py only if existing
  helpers cannot supply the state; existing test_database_actions.py only for a
  genuinely missing semantic assertion. Update this contract/roadmap and affected
  navigation references if adding an entry. No production edit is planned. A
  demonstrated presentation failure may justify only its owning formatter/pane
  correction and affected checks; register independent findings separately.
- Exercise actual visible section selection and reading after fixture admission,
  then switch away/back and Close normally. Assert protected values/count against
  the typed review, not a copied UI string. Assert selection/draft/token/approval
  unchanged and zero writer calls. One empty protected-section contrast must
  distinguish None in this proposal from unaccepted/unknown review; reuse existing
  stale-review semantic checks rather than rerunning unrelated transaction cases.
- Retain focused component assertions and readable dark/light captures of this
  selected state at supported 1080p using the existing harness and native font
  environment. Apply the New User Workflow Test and closest mature detail-review
  comparison: meaning, hierarchy, readable field values, accessible advanced
  control, no accidental approval. Reuse L3 size/clipping proof unless this new
  content demonstrates an affected geometry failure. No arbitrary scale/theme
  journey matrix, font workaround in application code, or broad acceptance rerun.
- Gate: retain exact runner/source/artifact pins, results, reviewer findings and
  explicit untested states; run tools/ui_journey_contract.py --review-evidence
  RECEIPT --require-reviewed manager-tag-database-review --review-level
  source_component. This qualifies only supplied protected-review presentation.
  A failed assertion/readability result remains failed until an evidenced narrow
  correction; no retry without a changed input or discriminating evidence.
- Exclusions: Apply/confirmation, saved/native mutation, recovery receipt execution,
  new adapters, layout redesign, package/release and full journey promotion. Exact
  receipt selection remains independent SUITE-05P. No new app version/deployment
  or public-source push is justified by this documentation-only plan. If N1 needs
  an application patch, the usual guarded artifact/deployment/public export gates
  apply to that patch, not retroactively to this plan.

Evidence: .tmp/hourly-suite05n-20261026-0230/PLAN.json and CHANGE_MAP.json. Product
fit: make retained user facts understandable through the existing review surface
while preserving approval and data/recovery authority. Next narrow action is
SUITE-05N1, the supplied-state qualification above; do not repeat N planning.


## SUITE-05N1 supplied protected-review qualification — October 25, 2026 (America/New_York)

The bounded component check passes. The new standalone opt-in runner
suite_core/tests/protected_review_ui_fixture.py uses the same typed fox fixture
as test_database_actions, canonical Snapshot/Lookup/release/controller services
and the existing Pane. The two tiny fixture factories are retained in the runner
because this component export omits the original test module; the runner has no
private helper dependency. It requires an explicit source export and fresh output.
It asserts loaded source module paths/hashes and native Windows Qt fonts.

One focused pytest pass exercises dark/light populated protected review and the
canonical empty/unknown contrast; a second pass runs the copied public runner
against the public source copy. Counts are overlapping checks, not a suite-wide
coverage claim. Both final captures are pixel-identical to the two inspected
native-font images:1280x1000 logical (within1080p), DPR2. Accepted source_component
review gate binds exact runner/source/JUnit/capture evidence. Name, aliases, My
Fox/Mine retained values, stable ID fox and local/proposed-result meaning are
readable; whole reader bounds fit. Keyboard selection and away/back return retain
draft/catalog/review/unchecked approval. Host calls remain zero, the synthetic
catalog folder stays empty, Apply remains disabled and the component closes.

The existing connection-review disclosure/selector/stock-reader/fixed-actions
pattern is reused. Heuristic review found no new owned or independent application
defect. Shell density remains UI-06. Missing connected-folder evidence and changed
draft status are explicit supplied-state limitations, not ordinary-entry proof.
No slow phase is admitted; no native Apply/saved/recovery, original-main entry,
packaged/live/hardware, universal size coverage or novice study is claimed. The
full journey remains partial and original B/F/L3 cohorts stay unchanged.

Initial omitted-helper and inherited-offscreen failures remain in junit.xml and
junit2.xml; the self-contained runner and explicit Windows child environment
resolve these fixture issues. No application guard/type admission was weakened.
Earlier export preparation failures retained separately showed that the bundled
general manifest is broader than the exact shipped cohort and generated public
defaults must not be treated as source inputs. The final stock public_source
workflow uses EXPORT_MANIFEST.json: the verified prior inventory's actual source
inputs plus this runner, excluding stock-generated files which the tool recreates.
No private/dirty root source is exported. The shipped general manifest changes by
one allowlist entry only; no broad reformat or source-set reconciliation ships.

Public commit b9160234cd7d919975a6243a70ba0377a9dcdbc7 on codex/protected-review-harness-20261025 contains only the
runner, one component allowlist entry and regenerated inventory. The final
inventory SHA256 is1c5acca2e6c9ba60ee601d3a7a9f4ef8c3295516221533ab1314ba351cb49373;
1006 allowlisted source files. Stock privacy and exact-inventory validation pass.
Remote branch read-back matches; status/check-run/Actions APIs report zero items,
not a CI pass. No app/runtime version, binary, release or default branch changed:
this is verification-only source tooling. Prior qualified0.6.9 remains untouched.
Recovery is scoped to reverting the test/manifest/inventory commit; no saved data
restore is involved. No post-deployment application test is newly triggered by a
test-only addition; the exact exported runner smoke covers its published workflow.

Local evidence: .tmp/hourly-suite05n1-20261026-0300/ retains CHANGE_MAP.json,
PLANNER.json (coarse suite mapping; exact runner used), UI_REVIEW.json,
UI_EXECUTION.json, UI_FINDINGS.md, junit4.xml, public-smoke.xml and public export/
publication receipts. Product fit: reliably inspect retained user facts through
existing review controls without computer remote control or write authority.
Next narrow action: SUITE-05P Plan, reconcile exact supplied-receipt selection
presentation with B/E3 and current controls; no recovery replay.

Navigation validation: the full map retains656 baseline errors from existing
untracked/unavailable targets. A read-only comparison with the pre-task map
produces the identical error list; the new fixture definitions/entry add zero
errors. MAP_DELTA.json retains this scoped result. No unrelated targets were
allowed or changed just to make the global map green.


## SUITE-05P receipt-selection plan — October 25, 2026 (America/New_York)

Planning complete; no application edit, test, UI launch or recovery payload read.
The retained B recover2 result still matches M1's exact hash and records selected
recovery success. Its events list is empty; that result is not an explicit visible
multi-choice selection/retention witness. B1's accepted source review is the stale-
held state. E3's exact matching Close/Cancel result remains separate. These older
outcomes are preserved, not invalidated or replayed. N1's inspected states supplied
no receipt. The manifest's advanced exact-choice presentation criterion therefore
gets one bounded missing witness; no recovery-engine or data defect is inferred.

Qualified0.6.9 runtime controller/pane/transaction bytes match the newly published
N1 harness checkout. TagDatabaseChoice requires supplied absolute receipt Paths
inside the exact selected host backups, with no traversal. Rendering stores each
exact Path as item data and retains selected data across render; its label is the
import run's parent folder. Selection requires can_request and a nonempty tuple.
The controller accepts an explicit submit-capable host executor; a denying spy
can admit selection while proving zero submissions. apply_authorized=False keeps
Recover and Apply disabled. Synthetic supplied Path identities need no receipt
files/payloads or native adapter. This is component-level presentation admission,
not proof that those paths contain recoverable imports. Existing native receipt-
count/adapter/authority restrictions must remain unchanged.

### SUITE-05P1 frozen brief: retain the exact supplied receipt choice

- Extend suite_core/tests/protected_review_ui_fixture.py with one independently
  selectable receipt-selection scenario using its existing typed session, host,
  controller, Pane, fresh output and Windows/native-font capture path. Keep N1's
  default protected-review scenario intact. No second harness, generic executor,
  parser, native enrollment or application change is planned.
- Supply two immutable, distinct absolute synthetic Paths under host.root/backups
  with distinct run parent labels, such as run-A/recovery.json and run-B/recovery.json.
  The labels must map one-to-one to exact currentData Paths. Add a submit-capable
  denying executor spy; all host operations and submissions remain forbidden.
  No receipt JSON is created/read and no worker/Future is started. Preserve the
  strict typed choice/host boundary. A real admission mismatch is a retained
  blocker rather than permission to mock away native checks.
- After explicit supplied component setup, use the visible selector/keyboard to
  choose the second receipt, then exercise normal render and away/back navigation.
  Require its exact Path identity and matching run label to persist. Keep catalog,
  draft, review/session token and unchecked approval unchanged; assert zero
  submissions/host calls and disabled Apply/Recover. Close the component normally.
- Reuse the no-approved-receipt state as the contrast and assert its selector and
  Recover are disabled. Add direct strict-admission assertions for out-of-backups
  and traversal Paths without filesystem access; these are component checks, not
  recovery tests. Do not click Recover merely to show it is disabled, submit work,
  parse a receipt or replay B's saved/recovery scenarios.
- Use focused tests for the new scenario and the existing default scenario only
  if shared fixture code changes. Retain readable dark/light supported1080p
  selected-receipt captures, exact runner/source/JUnit pins and New User Workflow
  Test findings. Compare the existing selected-catalog/section selector and named
  recovery group for label meaning, placement and advanced/default separation.
  No slow phase is admitted; reuse unchanged N1/L3 geometry and older native
  authority results at their original levels rather than adding a scale matrix.
- Run tools/ui_journey_contract.py --review-evidence RECEIPT --require-reviewed
  manager-tag-database-review --review-level source_component. Qualify only the
  supplied exact-choice presentation and leave the manifest/full journey partial.
  A demonstrated owning presentation failure permits a narrow correction and
  affected checks; independent findings get existing owners or distinct gaps.
- Reconcile roadmap/contract and affected navigation only. If this extends the
  public test runner, use the already proven isolated exact-public-inventory
  export/publication path and exported-copy smoke. Do not expand the shipped
  general manifest into missing private root files or treat stock-generated
  public-default inventory as a source input. No app version/deployment is newly
  triggered by verification-only tooling; a real application patch triggers its
  ordinary guarded deployment/export gates.

Evidence: .tmp/hourly-suite05p-20261026-0330/PLAN.json and CHANGE_MAP.json retain
source/evidence hashes and the admission decision. No new independent defect or
human/hardware criterion is accepted by this plan. Product fit: make the chosen
recovery identity understandable and stable through canonical controls while
preserving recovery authority. Next narrow action: SUITE-05P1; do not repeat P
planning or start native recovery to manufacture a selection witness.


## SUITE-05P1 exact supplied receipt choice — October 26, 2026 (America/New_York)

The existing protected_review_ui_fixture.py now accepts --scenario receipts;
the protected scenario remains the default. No application code, native adapter,
guard, data format or recovery engine changed. It supplies two typed synthetic
Path identities under host.root/backups with distinct run-A/run-B labels. The
host and executor reject every operation; apply_authorized stays false. No
receipt payload or worker/Future is created, read or executed.

Two focused pytest cases pass across dark/light, including the shared protected
scenario. Four inspected native-font1280x1000 logical/DPR2 captures show selected
run-B and the empty contrast. Visible keyboard selection chooses the second
exact Path; component reprojection and detail navigation retain its identity and
label. A distinct explicit empty supplied state disables the selector/Recover.
The strict choice constructor rejects wrong-root and traversal Paths. Draft,
catalog, session/review identity and unchecked approval survive; zero executor/
host calls, no catalog files and normal component Close are asserted. This
component reprojection is not original-main entry evidence.

Heuristic New User Workflow review accepts the bounded selection/presentation:
the named recovery group keeps its selector beside disabled Recover, separate
from approval/Apply. Distinct run labels map to exact typed identities without
adding a payload dump or new panel. Existing selected-catalog/detail controls
provide the mature comparison. No new owned or independent application defect
was found; inherited shell density remains UI-06. Full journey remains partial;
no native recovery, saved result, package/live/hardware, slow phase or novice
study claim is made. Older native/Close/reader cohorts keep their original scope.

The source_component evidence gate accepts the four states and exact runner,
source, JUnit and capture pins. The isolated public copy passes both cases too;
its four receipt captures are byte-identical to the inspected captures. These
overlapping passes are not suite-wide coverage. Initial image lookup used the
unshortened pytest temp name; actual retained output uses selectio0. No application
or test failure occurred and no evidence was overwritten.

Public commit 448046a719daa1246c8d7954ebad00968faeb7dc extends codex/protected-review-harness-20261025. Only the
existing runner and public-source inventory change. The prior allowlist entry
already covers the runner; no manifest expansion is needed. The stock export
uses exact prior public source inputs and recreates generated metadata normally.
1006 allowlisted source files; inventory SHA256
b36d7325b7a84a4659bb22340c21bae7f1bf458511c594e136540e1c3a4baaaf.
Stock public-tree privacy/inventory checks pass; every application byte matches
N1's qualified0.6.9 cohort. Remote read-back matches. GitHub status/check-run/
Actions APIs return zero registered items, not a CI pass. No app version, binary,
release, default branch or saved data changes. Recovery is scoped to reverting
the runner/inventory patch; prior N1 export remains intact. Exported-copy smoke
qualifies this verification-only tooling; no new app deployment gate is implied.

Evidence: .tmp/hourly-suite05p1-20261026-0400/CHANGE_MAP.json, PLANNER.json (coarse
suite routing; exact two tests used), junit.xml, public-smoke.xml, UI_REVIEW.json,
UI_EXECUTION.json, UI_FINDINGS.md and public preparation/result receipts. Product
fit: keep exact supplied recovery identity understandable and stable through
canonical controls while proving selection grants no recovery authority.

Next narrow action is B's outstanding review disposition, using the existing M1
acceptance index plus accepted N1/P1 deltas. Do not add another generic B test
cycle or a new feature to close a review label. Preserve whole-journey partial
status until its actual declared scope has an evidence-backed disposition.

Navigation validation retains656 identical pre-task baseline errors; the new
receipt test definition/reference adds zero. MAP_DELTA.json records the scoped
comparison. No unrelated navigation target was changed or broadly admitted.


## SUITE-05B remaining-review disposition — October 26, 2026 (America/New_York)

This bounded disposition is complete. All27 original matrix evidence hashes
still match. Seven M1 accepted scoped receipts retain their exact receipt pins;
N1/P1 add two accepted supplied-component receipts with matching source, findings,
execution and inspected capture pins. N1's historical root runner pin resolves
to the unchanged N1 public artifact, not today's modified runner. No old receipt
or failed/partial gate is rewritten, rerun or promoted. The six native authority
files remain unchanged from B; four original main/controller/pane/UI-host files
retain M1's later qualified cohort. No application source changed in this review.

| Boundary | Disposition | Owner / reactivation |
| --- | --- | --- |
| Six frozen native criteria, B2 personal preservation and E3 Close/Cancel | Retained exact native cohort witnesses; no unmet native branch established | Original B/B2/E3 owners; rerun only for an affected authority change/failure |
| F through L3 bounded renderer/action/delay/guidance/keyboard/reader outcomes | Seven accepted scoped receipts, each at its original source level | Existing named owners; no universal keyboard/scale/delayed claim |
| Protected local field inspection | N1 supplied nonzero protected-row component accepted | Named advanced component gap closed; no original-main/saved promotion |
| Exact supplied receipt selection | P1 typed identity retention/empty/invalid choices and zero operation authority accepted | Named advanced component gap closed; no native recovery promotion |
| Whole original-host ordinary and advanced workflow review | B2 partial receipt and incomplete gate remain; no accepted replacement covers the claimed holistic sequence/cohort | UI-06 / manager-tag-database-review; B and SUITE-05 remain open |
| Packaged/live/hardware/novice study and undeclared universal sizes | Not established by source/component outcomes | Existing release/hardware/UI owners; not added to this finite native milestone |

The remaining whole-journey scope is the actual original-host Preview, explicit
Confirm/Apply, saved completion and interrupted-import recovery as one ordinary/
advanced review, with provenance adequate for its claimed source cohort and
declared limits. Scoped receipt accumulation is not that review. Known explicit
Close/Cancel, saved-open feedback, small reader and advanced field/receipt gaps
already have witnesses; do not recreate them from B2's broad historical label.
Other keyboard/scales/delayed classes retain UI-06's limits, not a newly invented
all-states test matrix. This is missing retained holistic evidence, not a request
to wait for user testing or an assumption that a new application bug exists.

B's generic Evaluate loop is stopped at this disposition. Re-enter only when
matching bounded holistic review evidence is available, or a concrete changed
authority/presentation criterion creates an affected failure. Do not keep
reconciling unchanged receipts, weaken the gate or create another planning child
merely to remove a partial label. The canonical journey notes now mention N1/P1
separately while retaining partial status and original visible-control tests;
supplied component tests are not added as original-entry automation proofs.

Next narrow work is existing SUITE-06 feasibility Plan under completed SUITE-03:
inspect the existing inverse helper and identify exact production identity/
admission prerequisites. Its own brief explicitly resolves feasibility before
implementation. No prerequisite is marked ready by queuing this study; missing
production authority blocks Implement. The synthetic disposable marker is not
ordinary enrollment, and this disposition authorizes no Undo or data mutation.
Keep SUITE-05's holistic UI hold and real production-identity prerequisites
distinct; neither is silently waived. No replacement writer or broad refactor.

Evidence: .tmp/hourly-suite05b-disposition-20261026-0430/DISPOSITION.json retains
the27 matching hashes, nine scoped dispositions, N1/P1 source bindings and current
authority comparison. Only deterministic document/manifest checks apply. No app
test, UI inspection, native operation, deployment, version, public export or push
occurred. Product fit: preserve evidence/approval/recovery authority and make the
next narrow action clear while avoiding another open-ended transaction loop.

The manager journey entry is absent from maintainer HEAD and present in the shared
dirty UI_JOURNEYS baseline. Its owned notes-only update is retained as exact
before/after-hashed unique edits in docs/patches/SUITE-05B-review-notes.json.
The whole baseline is not staged. Status, visible-control tests, original criteria
and older receipts are unchanged. Both the working manifest and this edit receipt
are deterministically checked; this is not adoption of unrelated manifest work.
