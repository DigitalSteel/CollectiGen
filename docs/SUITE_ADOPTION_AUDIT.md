# Suite candidate adoption audit

October 25, 2026; `SUITE-03` planning result. Priority and completion remain in
[ROADMAP.md](ROADMAP.md). This supersedes historical **adoption labels only**;
it preserves candidate safety limits, failed evidence and acceptance criteria.

The audit inspected 32 immediate owners and their consumers at maintainer commit
`6aef9fbde428d5ecdbf1feedab19aa2eac2e8f5f`, including existing working changes.
Twenty-nine selected files are untracked and three modified relative to that
maintainer HEAD. Twenty-four exactly match the separately tested/published R17
source cohort. Thus source adoption is distinguishable from a clean maintainer
checkpoint, host activation, packaged qualification and user acceptance. No
existing source was staged, changed, imported or executed by this audit.

Product fit: reuse the catalog, transaction, lifecycle, acquisition and resource
owners already present; select missing integration proof without rebuilding
landed services or granting new data, execution or recovery authority.

## Dispositions and remaining boundaries

| Accumulated proposal | Current source evidence | Disposition | Remaining owner and bounded outcome |
| --- | --- | --- | --- |
| Pure catalog identity | `core/catalog_identity_codec.py` owns encoding/decoding and incarnation binding; `suite_core/catalog_identity_candidate.py` now imports that codec and adds session binding. Both match R17. | **Source-adopted and evolved.** The candidate-only placement description is superseded. | `SUITE-05`: prove one required native host transaction with exact saved/reopened authority. Codec availability does not enroll an ordinary catalog. |
| Identity transactions | `suite_core/catalog_identity_transactions_candidate.py` remains synthetic; `core/catalog_admission.py::selected_identity_admission` provides a selected recovery gate and still references that transaction type. | **Partially adopted.** Selected admission exists; the transaction candidate is not universal production enrollment. | `SUITE-05`/`SUITE-06`: resolve only the chosen catalog/receipt's enrollment and forward-recovery prerequisites; no automatic migration or registry. |
| Catalog admission/native integration/connected candidate | `core/catalog_admission.py`, public Pack entrypoints in `core/knowledge_pack.py`, `core/effective_tag_snapshot_reader.py`, `core/shared_tag_snapshot.py`, and `suite_core/encyclopedia/native_writer.py` already use shared admission/publication. `recover_selected_knowledge_pack_import` exists. These owners match R17; the old patch no longer applies forward or backward. | **Source-adopted and evolved; old patch superseded.** Synthetic connected evidence remains bounded evidence. | `SUITE-05`: select an actual owning host entry and qualify stale rejection, saved recovery and publication hold there. Do not create another admission/writer or reapply the patch. |
| Completed-Pack Undo | `core/knowledge_pack.py` exposes `select_enrolled_completed_pack`, `undo_enrolled_completed_pack` and `recover_enrolled_pack`; the `SyntheticPackUndoSandbox` still requires its disposable marker. `qt_app/knowledge_pack_actions.py` presents ordinary export/import, not a reviewed completed-import inverse. | **Partially adopted.** Native helper adaptation exists; a normal completed-Pack Undo workflow is not established by it. | `SUITE-06` feasibility plan complete: [exact blockers and SUITE-06A brief](COMPLETED_PACK_UNDO_PLAN.md). SUITE-06A now qualifies marker-free read-only completed schema-5 receipt review; it grants no inverse capability. SUITE-06B1 now qualifies one schema-7 native inverse/restart over generated enrolled user imports; no UI/live-host availability. SUITE-06C1 now qualifies the selected-host generated backend and saved pending-inverse reopen/recovery. C3 source-component review/restore/reopen/recovery now qualifies at `fbae61e0f56ac56d5cfaa0b33ef2ab98f088dd59` with exact exported route and visual evidence; C3R1 corrects saved-open context; C3R2 retains saved completion during publication-retry Reload. SUITE-06D selects the existing normal portable root/Reader route; D1 now verifies its reconciled 421-row inert stage and 37 distinct guard cases; the actual native toolchain remains held. D2 planning now pins existing trust, current signed metadata, a partially matching retained native environment and a hash-verified cached Pillow wheel; build admission stays held on remaining producer/feed integration and D2C/D. D2A now enrolls the existing root verifier at public ba14cd09 with 44 focused static cases and exact export custody; no actual rollback pair follows. D2B compatibility planning is complete; B1 now qualifies explicit signed dual-schema component maturity at public 1797af66 with 240 exact-export cases. B2 producer-input planning now reuses existing source/module/history maturity and freezes notes/baseline checks; B2A now qualifies pinned schema2 static preparation at public edf2e3b9 with 309 export cases and exact legacy bytes; B2T holds actual named-zone dates and B3 now freezes feed/offer binding and corrects the unshipped schema2 tag marker to avoid a reproduced legacy-parser hold; B3A now qualifies pure opt-in locators at public e762b31f with 166 exact-export cases and unchanged stock transport; B3B now freezes exact authenticated-offer/transport/epoch integration; B3B1 now qualifies the explicit contained metadata route at public b8849acc with 334 export checks and an unconditional schema2 acquire hold; B3I freezes installed identity/recovery; I1 qualifies pure references at public 61824314 with 383 export checks; I2 freezes original-host integration; A qualifies explicit staging/recovery at public e26b0996 with 524 checks; B1 qualifies saved Reader identity at public 449bb106 with 280 checks and a held schema2 helper route; B2 qualifies explicit original-host state/publication at public 54bab2ae with 350 checks; next C audits connected admission; feed/profile/producer activation remains held, and fourteen frozen runtime pins require re-admission before build. Checked-in PROFILE=None remains inert; generated normal-profile support already exists. Compiled/package/live, U1 and Foundation Undo remain held; legacy enrollment is excluded, and later corrections cause refusal. |
| Diagnostics handoff, hook, bridge and Help | `lifecycle_controller.py` has an optional `failure_observer`; `async_lifecycle_bridge.py` has optional `admission_observer`. `compose_lifecycle_diagnostics(..., enabled=False)` exists, but is not called by a production consumer in the inspected source. Help review/export is present through `diagnostic_help_candidate.py` and the Manager window. Hook/bridge source evolved beyond their original postimage pins. | **Source-adopted in parts; producer composition remains inactive.** Help's historical source-only label is supplemented by SUITE-02's bounded reused native evidence, not a new lifecycle capture claim. | `SUITE-08`: connect one explicit original failure/admission observation through the existing typed composition to visible reviewed export. No new recorder, automatic upload or changed lifecycle outcome. |
| Component acquisition and Setup Modules | `core/component_acquisition.py` is imported by `encyclopedia_acquisition_binding.py`. The checked-in compiled Reader profile remains `None`; builds inject separately admitted profiles. `core/module_management.py`/`qt_app/modules_page.py` remain read-only inspection. Exact admitted R17 Reader update/rollback is now covered by `SUITE-02`. | **Source-adopted; historical unapplied label superseded.** Setup inspection is a separate view. | `SUITE-09`: reuse matching Reader receipts first. Select only an uncovered admitted lifecycle criterion. If none remains in the selected scope, close that plan by reuse; do not invent another installer/component to keep it active. |
| Shared backend routing | `metadata_binding.py`, `metadata_setup.py`, `core/manager_ollama_runtime.py` and `core/manager_ollama_service.py` consume `suite_core/shared_backend_routing_candidate.py`. These consumers match R17. | **Source-adopted for metadata/runtime consumers despite the candidate filename.** This does not establish every consumer or inference permission. | `SUITE-11`: evaluate only a remaining consumer integration; reuse the existing resolver/client and exact connection authority. `SUITE-10` retains owned-runtime/model execution qualification. |
| Linux CPU/RAM extension | `suite_core/local_resources.py::sample_local_resources` still defaults to `windows_metrics`; that reader refuses non-Windows. The Linux proposal's forward context check passes and its reverse check fails. | **Still candidate, unapplied.** Fixture parsing does not establish Linux runtime support. | `SUITE-11`: keep Linux as a separate platform disposition from shared routing. Require an actual target host and scoped runtime evidence before claiming support; Windows observation cannot substitute. |
| Lazy core facade | `core/__init__.py` contains lazy export resolution and exactly matches the qualified R17 export. Its broader contract still distinguishes owner resolution from full application readiness. | **Source-adopted.** Manager evidence supports its exact cohort, not every application host. | `SUITE-04`: reuse Manager proof; select one other required host's startup/ordinary Close/dependency-error and freezer closure. Do not reimplement lazy exports or repeat Manager acceptance. |
| Organizer/Encyclopedia extraction | Both source entrypoints exist. Standalone Encyclopedia entry exactly matches R17; current Organizer entry and current Manager entry differ. Source-landing documents describe newer hosted/optional-content work with explicit remaining package/native criteria. | **Source-adopted, partially qualified; current source drift retained.** Extraction is not the remaining task. | `SUITE-07`: select one current Organizer-to-Encyclopedia visible edit/save/reopen/Close route. Reuse existing identity/admission APIs; make `SUITE-04`/`SUITE-05` prerequisites only when that route demonstrates a missing requirement. |

## Evidence and interpretation

`.tmp/hourly-suite03-20261025-0706/SOURCE_DISPOSITION_PROOF.json` records exact
working/HEAD/R17 hashes and top-level symbols. Four proposals were checked with
read-only `git apply --check`, both forward and reverse; no patch was applied.
Native integration and diagnostics context failures show drift, not rejection of
the already-present feature. Their current declarations and direct consumers
establish the narrower source dispositions above. Linux's clean forward check
establishes applicability only, not approval, execution or runtime qualification.

Historical postimage pins and source-landing reports were compared with current
owners as evidence, not used as executable instructions. The diagnostic original
postimage names are preserved in their contracts; evolved files are not falsely
reported as byte-identical to them. Current source pins govern future work.

No application tests were rerun: the outcome is a static adoption audit, not new
functionality or refreshed qualification. No catalog, Local Only material,
endpoint, model, native app or existing recovery process was accessed. Existing
dirty/untracked work and the public Manager source branch remain unchanged.

## Next narrow item

`SUITE-04`, Plan: choose one required Organizer host startup/Close/error boundary
and its affected freezer closure, using existing host/import tools. The matching
R17 facade and completed Manager route are reusable context, not a reason for
another Manager run. Freeze one concrete host/evidence contract before any code
change. Keep catalog enrollment, Undo, diagnostics activation, acquisition,
metadata consumers and Linux platform work with their separate roadmap owners.
