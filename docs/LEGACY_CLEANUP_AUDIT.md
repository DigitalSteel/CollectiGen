# Legacy cleanup record

The unified Qt application now has a native page for every workflow in the migration contract. No Qt control launches the Tkinter application, and the old interface is no longer a runtime dependency of `qt_app` or `core`.

The July 2026 pre-commit audit also removed obsolete Dataset tag/description controls that were still constructed and immediately hidden; the universal image-data editor remains the only complete editing surface. Active automation services now use `AutomationEngine` and `AutomationRuleStore`. The old `LegacyAutomationEngine` and `LegacyRuleStore` names remain import aliases only, so external scripts do not break without warning.

## Removed presentation code

After the primary launcher passed its release smoke test, these Tkinter-only files were removed together:

- `main.py`, `ingest_workspace.py`, `cleanup_workspace.py`, `review_queue.py`
- `knowledge_editor.py`, `knowledge_encyclopedia.py`, `knowledge_health.py`, `knowledge_pack_tool.py`
- `character_reference.py`, `build_merge_rule.py`, `automation_workspace.py`, `review_merges.py`
- `dependency_manager.py`, `ai_settings.py`, `general_settings.py`, `storage_settings.py`, `guided_wizard.py`, `scan_image_questions.py`
- `gui_category_picker.py`, `gui_help.py`, `gui_style.py`, `gui_widgets.py`, `gui_window_state.py`
- `ui_visual_test.py` and the obsolete Qt Preview launcher alias

The standalone `import_sidecars.py` workflow was retired and removed with that batch. `scan_image_questions.py` was superseded by automatic saved-authority question refresh plus Review Center's explicit **Recheck Questions…** recovery action. `scan_review_tasks.py` is retired because training-projection rules no longer create Image Knowledge cleanup questions; `review_merges.py` remains only as the native resolver for already-saved legacy suggestions.

## Reusable rule knowledge preserved

The intent of `saved_rules.json` has now been migrated through a reviewed layered repository rather than copied wholesale:

- safe generic rules live in versioned `data/defaults/automation_rules.json`;
- explicit and adult rules remain usable and carry descriptive content ratings;
- ambiguous image-wide combinations have lower confidence and require review;
- questionable general values such as `dark` and `blonde` were not promoted as clothing colors;
- placeholder naming was normalized and semantically equivalent legacy rules are deduplicated;
- local additions live under `data/user/automation_rules.json` and existing root files receive a one-time upgrade import.

`legacy_main.py`, `processor.py`, `rules.py`, `index.py`, `tags.py`, `config.py`, and `utils.py` were removed after their legacy-bound tests were replaced. A local ignored root `saved_rules.json` may remain on upgraded installations solely as input to the one-time compatibility importer; it is not runtime application code.

## Retain

- `core/` services and structured data models
- `qt_app/`, `qt_main.py`, `migration_audit.py`, `qt_visual_test.py`, and `test_core.py`
- `data/defaults/` and reviewed reusable knowledge
- portable-runtime build/update tools and dependency recovery

## Compatibility still awaiting a retirement gate

The historical `migrate_v040.py` and `migrate_v050.py` scripts were removed after their transformations were folded into the sequential startup migration ledger and proven with sanitized fixtures. Current users must never run a maintenance script over a consolidated profile. The complete last-supported input, backup/read-back/rollback behavior, and retirement boundary for every retained reader is recorded in [Application update and migration](UPDATE_AND_MIGRATION.md).

Narrow compatibility remains intentional for older `.tags.json` schemas, root-level user stores, old Knowledge Pack layouts, and one-time `saved_rules.json` intake. `DatasetManager.load()` also retains one explicit, tested TXT-only reader for callers that open a pre-authority library without using the managed Qt inventory. Its last supported input is an image with no JSON sidecar and an adjacent legacy TXT caption; the synthetic compatibility fixture verifies an in-memory read with no write, promotion, backup, or projection rewrite. Managed Qt inventory never enables this fallback: it materializes JSON first and then analyzes JSON only. The precise v1.x retirement boundary is in the linked inventory. These readers may translate old data into current models, but no current UI or core workflow writes an old schema or launches an old interface.

## Pre-beta re-audit required

Before `QA-02`, repeat this audit against the current repository, clean public
source export, and portable package rather than treating the July 2026 result as
permanent evidence. Inventory compatibility aliases, old-schema readers,
one-time importers, retired launcher and script names, hidden or unreachable
controls, duplicate workflow routes, superseded maintenance tools, obsolete
fixtures, and code or tests that still depend on a retired behavior. Classify
each candidate as **retain with a tested last-supported input**, **migrate then
remove**, **remove now**, or **reviewed but not planned**, and record the owning
roadmap or bug ID.

Do not equate an old name with dead code. Preserve supported upgrades, user
history, raw evidence, recovery records, external compatibility identities, and
sanitized regression fixtures until their documented retirement gate passes.
Conversely, no current UI, ordinary core path, public package, or documentation
may expose a retired workflow merely because a compatibility reader still
exists. Validate the final disposition through the removed-source guards,
migration-parity audit, public-source inventory, clean portable-package gate,
and the code-informed workflow/layout review required by `QA-02`.

### 2026-08-25 bounded universal-editor re-audit

The final `BUG-032` audit classifies the retired universal-editor presentation
as **remove now**, completed: Review Summary, Objects authoring, their hidden
widget trees/controllers, and the `confirmed_tag_chips` presentation alias are
absent from current application code. Static regressions reject those names,
and the 178-view supported-1080p matrix exposes no retired page or action.

Exact existing object assignments, stable owner IDs, recovery fields, and
owner-scoped relationship/conflict behavior are **retain with tested last-
supported input**. They remain model compatibility required for lossless
sidecar round-trip and existing export profiles; there is no current object-
authoring UI. A new presentation would require a separate reviewed consumer and
roadmap contract rather than reviving the retired page.

Setup's `_retired_ai_behavior_widgets` are **reviewed but not planned** for this
milestone. They remain hidden and are covered as non-visible because legacy
staged leave/discard snapshots still read their state; Rules & Automation is
the sole visible behavior-policy owner. Replacing those QWidget-backed
compatibility snapshots with a plain state adapter would reduce hidden widget
construction and test coupling, but requires a bounded Setup save/discard
refactor and measurement rather than deletion during an editor audit. The full
repository, clean export, and portable-package legacy gate required by
`QA-02` remains outstanding.

## Test cleanup completed

Tests now assert shared core services, the seven native navigation pages, structured batch preparation, the primary Qt launcher, removed-source guards, modern automation names with compatibility aliases, and safe Knowledge Pack extraction. No test or application module imports Tkinter or a removed legacy source.
