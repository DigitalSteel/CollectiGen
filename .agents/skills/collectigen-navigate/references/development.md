# Development tools

Organizer runtime-policy error guidance: `suite_core/media_organizer/runtime_startup.py::RuntimeSelection.validate`
wraps contract read/data failures with explicit selected-profile/root guidance.
Its existing repair methods report tool availability and refuse absent tools
before spawning; repair stays explicit. Focused checks:
`tests/test_organizer_runtime_guidance.py` and `tests/test_organizer_startup_profile.py`.


Organizer runtime tool authority: `suite_core/media_organizer/runtime_startup.py::RuntimeSelection.dependency_factory`
binds the selected ExifTool to `core/dependencies.py::DependencyService` without
changing saved settings. `qt_app/onboarding_dialog.py::OnboardingDialog.dependency_service`
and the existing Setup queue preserve that factory during initial/refresh setup.
Checks: `tests/test_organizer_runtime_exiftool.py`, `tests/test_setup_dependency_factory.py`.


Organizer extracted-entry probe: `tools/acceptance/organizer_package_probe.py::main`
uses only the selected isolated bundled interpreter, generated profile and real
module entry. It refuses external execution except exact read-only GPU/bundled
ExifTool version detection, retains target-widget captures and fails on blocked
events, uncaught callbacks or incomplete cleanup. Result-oracle regression checks:
`tests/test_organizer_package_probe.py`. See `docs/ORGANIZER_CORE_IMPORT_ACCEPTANCE.md`;
startup failure is evidence, never package qualification.

`tools/acceptance/organizer_package_probe.py::admit_reopen` requires a pinned passed receipt and unchanged generated
settings; `tools/acceptance/organizer_package_probe.py::workspace_path` applies stdlib-only reparse/escape rejection before
profile binding. Reopen checks loaded/saved authority and ordinary Close without
repeating onboarding. Same focused probe tests cover stale and unqualified input.

`tools/acceptance/organizer_package_probe.py::fresh_branch_observed` requires
visible Skip plus saved skipped status before fresh-mode Close/acceptance.
Receipts distinguish skipped setup and permitted process attempts from component readiness.


Organizer actual source acceptance: `tests/test_organizer_source_startup_acceptance.py::test_actual_organizer_source_startup_close` reuses stock profile/schema and observed Qt timers with the real source loader/AppState. Activate alone with an explicit fresh output/basetemp; see `docs/ORGANIZER_CORE_IMPORT_ACCEPTANCE.md`. Source-only proof never substitutes for SUITE-04B package closure.


Organizer import acceptance: docs/ORGANIZER_CORE_IMPORT_ACCEPTANCE.md freezes
SUITE-04A actual source startup/Close/error and SUITE-04B matching package
closure, reusing existing profile, Qt and interpreter-assembly owners.
Priority/completion stays in docs/ROADMAP.md; preparation is not execution.


Retained-source Reader progress review: `tests/test_reader_progress_acceptance.py::test_delayed_reader_progress_and_recovery`
reuses existing R17 panel/fixture and stock Qt capture with explicit source/output
environment variables. Its direct entry binds fixtures after profile isolation;
delayed cancellation/recovery evidence remains source-only. See
`docs/MANAGER_ACCEPTANCE_HARNESS.md` for activation and qualification limits.


Actual packaged return recipe: `tests/test_acceptance_windows_native.py::test_packaged_reader_return_geometry_and_feedback`
requires an explicit sealed synthetic original-scope profile; it reuses the same
runner/binder/capture for visible Reader Close/return, saved state and retirement.
Its actual JUnit is distinct from the disposable native fixture. See
`docs/MANAGER_ACCEPTANCE_HARNESS.md` for profile and no-replay limits.


Target-only PNG capture: [the Win32 surface helper](../../../../tools/acceptance/window_capture.ps1)
uses an exact original-owned window, target DPI context and no desktop-copy fallback;
`tools/acceptance/runner.py::run` retains bounded PNG/pin evidence. Native tests in
`tests/test_acceptance_windows_native.py` exclude a separate synthetic occluder and
refuse native shell dialogs. `BUG-319` records the withdrawn stock capture path;
see `docs/MANAGER_ACCEPTANCE_HARNESS.md` for limits and original binding.


Suite-wide harness coverage: `tools/suite_harness.py::audit` validates accountable
areas against canonical suites, goal-led journeys and component manifests;
`tools/suite_harness.py::plan` selects the stock source runner. The
[catalog](../../../../tools/suite-harness.json) holds references and limits,
not pass/priority authority. `tools/test_suites.py::suite_modules_from_inventory`
reuses one canonical discovery for domain validation. Checks:
`tests/test_suite_harness.py`, `tests/test_test_suites.py` and
`tests/test_test_checkpoint.py`; contract: `docs/SUITE_TEST_HARNESS.md`.
Timeout cleanup refusal stays a failed hold under `tools/test_checkpoint.py::execute`.

Unattended native acceptance stages: `tools/acceptance/runner.py::run` owns
finite semantic journeys and durable no-replay evidence; `tools/acceptance/binding.py::from_supervisor`
revalidates the original scope/process witness. The [Windows adapter](../../../../tools/acceptance/windows_accessibility.ps1)
uses stock Windows MSAA without desktop input; it does not own app lifecycle.
Checks: `tests/test_acceptance_runner.py`, opt-in `tests/test_acceptance_windows_native.py`;
contract: `docs/MANAGER_ACCEPTANCE_HARNESS.md`. Native fixture checks do not qualify
application transactions, pixel layout or original Job/EOF retirement.


| Concern | Entry points and ownership | Direct checks to inspect |
| --- | --- | --- |
| Priority, scope and defect owner | `docs/ROADMAP.md`; `tools/roadmap_slice.py`; `docs/BUG_BACKLOG.md`; `tools/bug_backlog_status.py` | `tests/test_roadmap_slice.py`; `tests/test_bug_backlog_status.py` |
| Verification scope and retained evidence | `tools/test_suites.py`; `tools/test_checkpoint.py`; `docs/TEST_MAINTENANCE.md`; `docs/CODEX_EXECUTION_POLICY.md` | `tests/test_test_suites.py`; `tests/test_test_checkpoint.py` |
| Selected-package receipt and detached Suite inventory verification | `tools/test_suites.py::plan_for_paths` | `tests/test_manager_selected_package_launch.py` (`suite-component-lifecycle`); `tests/test_suite_inventory_view.py` (`suite-inventory`) |
| Goal-led UI journey contracts | `docs/UI_AND_DATA_DESIGN.md`; `tools/ui_journey_contract.py` | `tests/test_ui_journey_contract.py`; the exact journey's declared visible-control tests and visual runner |
| Documentation and archives | `tools/documentation_audit.py`; `tools/documentation_archival.py`; `docs/DOCUMENTATION_ARCHIVAL.md` | `tests/test_documentation_archival.py` |
| Navigation map upkeep | `tools/codebase_map.py`; `AGENTS.md` | `tests/test_codebase_map.py` |
| Distribution and releases | `docs/WINDOWS_DISTRIBUTION.md`; `docs/PUBLIC_RELEASE_PROCESS.md`; `docs/VERSIONING.md`; `CHANGELOG.md` | Follow the exact artifact's release contract; a navigation map is not release evidence |

Use stable roadmap IDs with the existing slicer rather than reading the whole
roadmap. Preview checks against owned paths with the test planner; the tests
listed in these maps are starting points, not a complete affected-test plan.
Source-map validation checks existence/definitions, documentation audit checks
links/structure, and neither proves runtime correctness or coverage.

Repository skills live under the repository's .agents/skills directory. Use the
verification skill for execution/checkpoint procedures and the UI review skill
only for affected Qt states. Existing source and canonical contracts take
precedence over a stale map. No map maintenance step authorizes a commit,
publication, or access to private data.

Standalone root pending work: `suite_core/encyclopedia/pending_task_ui.py::RootTaskProgress` presents worker-published phases, elapsed time and guarded Close. `suite_core/encyclopedia/__main__.py::_await_original_startup` retains one startup Future and its actual serial executor; `_run_original_root` retains that worker through settlement. The stock enrollment dialog retires its UI worker before a fresh startup worker continues with the same native backend. Shared activity/layout components are reused; no process, retry or cancellation authority is added. Checks: `suite_core/tests/test_encyclopedia_pending_task_ui.py`, `suite_core/tests/test_encyclopedia_startup_progress_ui.py`, root dispatch, enrollment and root recovery UI tests. Source evidence does not qualify frozen inclusion or packaged progress.


## Legacy Reader compatibility source cohort

Legacy Reader 0.2.2 / 0.3.1 serial handoff and recovery: [source cohort and ownership](../../../../docs/MANAGER_LEGACY_READER_COMPATIBILITY.md). Implementation and focused tests live in the isolated public-only Manager source branch named there; the private checkout is not the release source. Full packaged update/rollback qualification remains separate.


Selected original-entry catalog transaction qualification: ordinary
`suite_core/manager/__main__.py::main` obtains the retained controller from
`suite_core/encyclopedia/catalog_ui.py::EncyclopediaCatalogHost`; injected-window
fixtures remain component evidence. Scope, stock harness reuse and frozen
acceptance: [SUITE-05 contract](../../../../docs/CATALOG_TRANSACTION_ACCEPTANCE.md).


Canonical Manager source-entry stale recipe:
`tools/acceptance/manager_catalog_recipe.py::admit` performs read-only pinned
admission; `tools/acceptance/manager_catalog_recipe.py::main` owns a fresh isolated
original-entry worker. Checks and explicit native opt-in:
`tests/test_manager_catalog_recipe.py::test_original_manager_stale_recipe`.
Inputs, authority and evidence limits: [recipe guide](../../../../docs/MANAGER_CATALOG_RECIPE.md).
Exact JUnit path binding remains with `tools/ui_journey_contract.py::audit_review`;
the recipe never substitutes for full UI, compiled or model acceptance.


Supplied protected-review component qualification:
`suite_core/tests/protected_review_ui_fixture.py::qualify` requires an explicit
qualified source export and isolated generated output; the opt-in
`suite_core/tests/protected_review_ui_fixture.py::test_supplied_protected_review`
checks dark/light native-font section selection, retained local fields/state,
zero host calls and Close. It never establishes original-entry or native write
acceptance. Canonical scope/evidence: `docs/CATALOG_TRANSACTION_ACCEPTANCE.md`.


Exact supplied receipt selection uses the same runner's optional receipts
scenario, checked by
`suite_core/tests/protected_review_ui_fixture.py::test_supplied_receipt_selection`.
It checks typed identity retention and invalid/empty choices with recovery and
every host/executor operation disabled; it does not parse or recover a receipt.

Standalone root integrity source: `tools/verify_encyclopedia_root_release.py::verify_root_release`
reuses signed root metadata, bounded frozen staging and exact readback; no executable
launch or install. Checks: `tests/test_encyclopedia_root_release_verification.py`.
Contract: [root verifier](../../../../docs/ROOT_RELEASE_VERIFIER.md).
Numeric/maturity wire transition: [frozen plan](../../../../docs/COMPONENT_MATURITY_ADMISSION_PLAN.md)
routes the separate signed component-admission child; presentation labels alone
grant no feed, profile or installation capability.

Public-only signed maturity cohort: `suite_core/discovery/component_release_signature.py::verify_component_release`
and `core/component_release_identity.py::ComponentReleaseIdentity` retain their
existing owners. B1's isolated public source adds explicit schema2 expectations
and a pure ordering gate; private source is not the enrolled release cohort.
Contract/API: [signed component maturity](../../../../docs/COMPONENT_MATURITY_ADMISSION.md).
Checks: `suite_core/tests/test_component_release_signature.py` and
`tests/test_component_release_identity.py` from that exact public export.

Public-only schema2 producer cohort: `tools/build_component_package.py::build_package`
reuses the existing producer and core identity owner for opt-in pinned source/
notes/baseline agreement. The isolated public cohort, not private source, owns
the added API. [Contract and timezone hold](../../../../docs/COMPONENT_PRODUCER_IDENTITY.md).
Checks: `suite_core/tests/test_component_package_builder.py`; legacy static output
comparison and exported-source evidence do not qualify native deployment.

Public-only maturity locators: `suite_core/discovery/github_component_releases.py::release_asset_identity`
keeps default legacy behavior; the isolated cohort adds explicit pure schema2
candidate/URL parsing without authenticating a winner or enabling transport.
Contract: [locator API](../../../../docs/COMPONENT_MATURITY_LOCATORS.md).
Checks: `suite_core/tests/test_github_component_releases.py`, enrolled from its
reviewed private preimage; new assertions execute only in the exact public cohort.

Public-only authenticated maturity metadata: `core/component_acquisition.py::ComponentAcquisition`
and `core/component_release_transport.py::ReleaseTransportPolicy` retain their
original owners. Explicit new-mode context/epochs and metadata-only URLs are
qualified only in the isolated public cohort; schema2 acquire remains blocked.
Contract: [API and transfer hold](../../../../docs/COMPONENT_AUTHENTICATED_OFFERS.md).
Checks: `tests/test_component_acquisition.py` uses the existing contained stock
transport/response seam; real observation and installation remain separate.

Public-only pure installed-reference construction/validation remains under
`suite_core/discovery/component_staging.py`; I1 introduced the pure contract.
Explicit backend integration is described below. [Reference API and limits](../../../../docs/COMPONENT_INSTALLED_REFERENCES.md)
describes the reference contract. Contained cases remain in
`suite_core/tests/test_component_staging.py`. Original-host wiring is separate.

Public-only explicit stage-aware transactions/recovery reuse the same
`suite_core/discovery/component_staging.py` and contained
`suite_core/tests/test_component_staging.py`. [Stage identity/recovery API](../../../../docs/COMPONENT_STAGE_IDENTITY_RECOVERY.md)
requires explicit format and original ownership; no host/acquisition activation.
Legacy defaults and independently signed prior recovery retain their existing owners.

Public-only saved Reader selection identity uses existing
`core/encyclopedia_connection.py::ReaderConnectionStore` and
`tests/test_encyclopedia_connection.py`. [Selection identity API](../../../../docs/READER_SELECTION_IDENTITY.md)
retains legacy defaults and original settings recovery; schema2 helper context is
bound through the explicit host context below. Inventory consistency is not publisher trust.

Public-only explicit original-host Reader identity remains with
`core/encyclopedia_connection.py`, `core/encyclopedia_installation.py`,
`core/encyclopedia_update_binding.py`, `core/encyclopedia_update_check.py`,
`suite_core/encyclopedia/bootstrap_entry.py`, `core/manager_launch_owner.py` and
the existing strict context in `suite_core/manager/bootstrap_entry.py`.
[Host identity API/limits](../../../../docs/READER_HOST_IDENTITY.md) separates
selected helper identity from signed installed origin. Named Data guards remain
in `tests/test_encyclopedia_update_data_contract.py`; original source fixture owners
remain authoritative. Native/visible/package admission is a separate C boundary.

Original-request metadata-only review reuses the same public-only original-host
owners and [host API contract](../../../../docs/READER_HOST_IDENTITY.md): acquisition
selects exact metadata, DeploymentOwner checks the applying request/custody and
bootstrap brackets metadata with full observation/delegation checks. It grants no
artifact, installation or profile authority. Service/host refusal tests remain
in public-only tests/test_component_acquisition.py and tests/test_standalone_encyclopedia_update.py.

Public-only exact artifact URL scope stays in core/component_release_transport.py
(ReleaseTransportPolicy and ComponentReleaseTransport.for_exact_artifact), with
the existing acquisition test owner. [Host API contract](../../../../docs/READER_HOST_IDENTITY.md)
keeps default/metadata policies separate from the exclusive asset opener. URL
scope is not signed-content or installation authority; C1B1 integration remains
unfinished and actual native/CDN/profile qualification stays separate.

Public-only original-request acquisition now enters through
StandaloneEncyclopediaBootstrap.apply_confirmed_metadata and reuses the existing
acquisition, original owner and EncyclopediaInstallation one-shot body. The
[host API contract](../../../../docs/READER_HOST_IDENTITY.md) binds the exact
result/offer/review and separates no-stage metadata checks from stage-local
custody and pre-mutation baseline checks. Existing acquisition/standalone/
installation tests own refusals, cache, publication retry and recovery; normal
profiles and actual native/UI/package qualification remain separate.

Diagnostic owner-placement evaluation: `tests/test_diagnostic_owner_placement.py` reuses the canonical lifecycle, bridge, binder and fixture runner to verify real-thread direct-placement refusal and unchanged lifecycle admission. It is component negative evidence, not active producer wiring, application startup or native acceptance.

Diagnostic import boundary: `tests/test_diagnostic_import_policy.py` admits only
exact adopted pure version DTO modules and rejects unreviewed core, Qt and
provider names. Three historical diagnostic guard assertions reuse this helper;
their finite deltas are retained separately to preserve untracked ownership.

Manager read-only Krea 2 package review: `suite_core/manager/__main__.py::main` binds the admitted Manager profile registry and `suite_core/manager/window.py::create_window` owns the Applications entry and Close. `suite_core/manager/krea_training_review.py::KreaTrainingReviewDialog` reuses the canonical verifier, Krea report service and original Manager worker settlement. Signed package and rollback admission remain separate.

Disconnected diagnostic owner return: `suite_core/diagnostic_admission_relay.py::AdmissionRelay` and `suite_core/diagnostic_admission_relay.py::RelayStatus` reuse a bounded stock Queue and the existing binder authority; `tests/test_diagnostic_admission_relay.py` covers two-thread original admission, saturation, refused/wrong-thread/late results and explicit diagnostic retirement. This private component is not production worker wiring, physical cleanup or reviewed-export qualification. See [component result](../../../../docs/patches/SUITE-08C2-RELAY-RESULT.json); inherited pytest-bootstrap guard reconciliation belongs to QA-03F.

Diagnostic pytest bootstrap attribution: `tests/test_diagnostic_import_policy.py::assert_pytest_diagnostic_import_boundary` separates only proved canonical test-profile bootstrap from the existing strict product namespace policy. `tests/test_diagnostic_import_bootstrap.py` covers missing/foreign/mismatched provenance and retained product exclusions. Profile isolation/runtime behavior is unchanged; see [QA-03F result](../../../../docs/patches/QA-03F-DIAGNOSTIC-BOOTSTRAP-RESULT.json) for the finite inherited-caller patch and namespace-attribution limits.

Original fixture-worker diagnostic composition: `suite_core/diagnostic_worker_candidate.py::WorkerDiagnosticCapture` and `suite_core/diagnostic_worker_candidate.py::WorkerCaptureStatus` reuse the original binder/relay; `tests/test_diagnostic_worker_candidate.py` exercises the actual original bridge worker with a fake runner, explicit receipts and pending-result retirement. This is a private fixture-only finite source candidate, not production capture or physical recovery; see [08C4 result](../../../../docs/patches/SUITE-08C4-WORKER-RESULT.json) for the inherited bridge patch and remaining reviewed-export/host boundaries.

Diagnostic worker-to-reviewed-export join: `tests/test_diagnostic_worker_export.py` reuses actual fixture capture, original Help service/flow/stock executor and verified ZIP writer. It checks selected immutable bytes/hashes, later-record isolation, cancel/no-clobber/foreign-review refusal and actual task retirement without changing runtime services. See [08C5 result](../../../../docs/patches/SUITE-08C5-REVIEWED-EXPORT-RESULT.json); ordinary-host opt-in capture/receipts and visible/actual-host delivery remain08C.
