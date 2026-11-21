# Central folder locations — 2026-09-15

Owner: ongoing [UX-01](ROADMAP.md), using the completed UI-03 Setup foundation.
The [UI contract](UI_AND_DATA_DESIGN.md) owns the future-folder rule.

## Product and persistence boundary

Setup's Libraries & Storage section embeds `FolderLocationsWidget`. Models,
resolution and Automation open that same editor as a Setup dialog so the current
workflow remains open. Named libraries keep their existing editor in the section;
Training Resource Folders opens the verified Trainer Setup flow.

| Folder role | Existing persistence authority |
| --- | --- |
| Incoming images, Problems, Recycle Bin, analysis models, protected backups | AppSettings and existing storage/backup validation |
| Acquired models and role/family overrides | ModelWorkspace and revision-guarded model registry |
| Manual and automatic resize versions | Resolution settings and verified previous-file recovery |
| Named image libraries | Library profiles |
| Tokenizers and training output | Verified training Setup selection and resource identities |

There is no file move, model scan/download, schema migration, real-profile edit,
or change to backup mode. A changed automatic resize destination revokes only
that direction's permission. Existing versions retain their original recovery
roots. One-off imports, exports, inspections and installation plans retain their
explicit operation-specific choices.

## Verification ledger

The planner selected 116 modules because Setup and Automation have broad rules.
Review narrowed execution to persistent folder editing, direct consumers,
navigation, recovery and the affected views. Unrelated dirty paths did not expand
scope. All tests used repository-isolated synthetic profiles.

- 56 checks passed: new folder core/UI tests, model-workspace UI, resolution
  dialog, external-write policy and test-suite routing. They cover stale edits,
  backup-save rollback, reverse model/backup overlap, unknown resolution fields,
  exact role/family precedence, permission revocation, modal drafts, two-editor
  synchronization and unsaved-folder cancel/discard.
- 104 checks passed: settings navigation, Automation ownership, automatic
  resolution, model workspace and external-write transaction consumers.
- 34 explicitly selected Setup/storage checks passed from the mixed
  `test_setup_polish.py` module. The new exact folder-search test and explicit
  public-source allowlist test also passed (2 checks).
- A final refresh/protected-root/search rerun passed 27 affected checks; the
  final Setup responsiveness and folder UI run passed 18 checks. These overlap
  earlier evidence and are not added wholesale to its 196-check subtotal.
- Ten final synthetic views passed automated layout inspection. The capture
  runner loads Segoe UI explicitly; readable central-folder and Models captures
  were also visually inspected. The runner is `tools/folder_locations_visual.py`.
- Documentation structure/link audit passed for all six owned documents with
  zero broken links or duplicate paragraphs; `git diff --check` passed.
  This is not release, packaging or full-suite qualification.
- Commit preparation completed the checkpoint helper's knowledge/diff inventory
  (`knowledge_checks_passed`). Its automatic tracked-change selection includes
  unrelated UI work, so the focused test ledger above remains the verification
  authority; this inventory-only result is not a fresh complete test run.

An earlier broader run of the entire mixed Setup-polish module and its neighboring
modules aborted with a Windows access violation in `QtTestScope.__exit__` at
`tools/qt_test_support.py:119`. Its passing progress is not counted as completed
coverage, and causality was not established. A second broad selection was stopped
after discovering that pytest's `-k setup` matched the module name; the successful
34-case run used explicit test node IDs. Neither interrupted run is reported as
a complete suite.

## One user review

### Model-folder table follow-up

The same milestone now replaces raw override JSON with a purpose dropdown,
optional exact family, editable folder and Browse button per row. Add/Remove
only stage changes; Save Model Folders uses the existing registry writer and
fallback logic. Duplicate combinations and incomplete rows block saving; unknown
saved roles remain visible and cannot be silently remapped. The table is bounded
to the existing 100-override service limit. Models shows a readable summary.

Fresh verification: 52 folder/core/model-workspace/search checks passed, followed
by 28 table/model-UI/navigation checks (overlapping evidence, not an additive
count). Twelve affected visual views passed, including populated dark/light
table layouts, both visually inspected. Earlier recovery evidence remains valid;
the earlier broad Qt teardown failure remains unqualified as recorded above.

1. In Setup → Libraries & Storage, find backup/model/resize folders with search,
   add an Upscaler override and a family-specific LoRA override, then save.
   Reopen the section and confirm the chosen values. Remove one row and save to
   return that combination to its fallback.
2. Use Setup Folders from Models, resizing and Automation. Confirm that each opens
   the same editor and returns to the prior workflow with its draft intact.
3. Change one automatic resize destination. Confirm that only that direction is
   off until deliberately re-enabled, and that existing files remain in place.

The user explicitly authorized the local implementation commit on 2026-09-15
after reviewing the table follow-up. No live-test report was supplied, so the
manual qualification above remains open. This is a development milestone, not
a versioned release checkpoint; the application version is unchanged under the
versioning policy. Unrelated shared-checkout UI work remains with its owners.
No push, tag, package or release was performed.
