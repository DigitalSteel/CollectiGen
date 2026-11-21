# Rules and Automation workflow alignment

2026-09-17; bounded `UX-01` maintenance and `BUG-286` correction.
Priority and parent completion remain in [ROADMAP.md](ROADMAP.md).

Product fit: make reusable image-analysis and preparation choices understandable
alongside the new Training and Generate workspaces, using the existing policy
editor, settings navigator, staged saves and recovery boundaries.

## Coordination and ownership

The Generation, Training, Ingest/Dataset and Settings tasks confirmed their
current contracts; Tag Encyclopedia was also informed. No shared rule schema,
runtime dispatcher or settings ownership changes were needed.

- Rules owns matching, caption projection, evidence screening and diagnostic
  conflicts. Existing reviewed templates and legacy compatibility remain usable.
- AI Analysis Defaults governs analysis of existing images in Ingest/Dataset.
  Presets stage reusable policy; they never run work when previewed or saved.
- Dataset owns selected-image caption review; Setup owns installed resources.
  Stable `automation.prepare` and `automation.behavior.ai` handoffs are retained.
- Training owns reviewed packages/runs; Generate owns image/video plans/results.
  Policy presets cannot launch these jobs or amend frozen training packages.
  Generated outputs return to Ingest unreviewed with exact lineage.
- Existing resolution policy stays in its canonical dialog and ribbon command.
  The source button now uses the same concise label. No duplicate editor added.

## Change-to-check map

Owned implementation: `qt_app/automation_page.py`; direct regression additions:
`tests/test_automation_behavior.py`. Only `capture_automation_policy_layout` and
its expected capture inventory belong to this task in `qt_visual_test.py`.
Settings owns other visual-runner hunks. This document and the `BUG-286` entry
are task-owned; Generation serially integrates the Roadmap/Unreleased note.

The preset comparison shows the current draft and proposed values with readable
labels. Stage clears the consumed preview; manual edits invalidate it. Discard
restores saved AI/Prepare defaults across its four panes without touching drafts
in other policy sections. Save failure retains controls and restores active
settings, and a later retry remains available. Delayed model readiness preserves
both dirty controls and an uncommitted preset preview instead of refreshing them
from saved settings.

Closest mature pattern: Setup's staged policy editors and Training's reviewed
preset changes. Reused `SettingsNavigator`, existing policy records, guarded
scroll controls and the fixed save row. The bounded read-only comparison table
is local because it describes one proposed policy transaction. No new primary
page, launcher-only section, runtime or permission store was introduced.

Planner preview selected 107 modules through coarse Automation/shell mappings.
The affected boundary is page-local; selected checks are behavior, ownership,
deferred conflict preparation, settings navigation and secondary commands.
No shared shell/navigation implementation or core policy semantics changed;
therefore no full-suite, native model execution, scale or release gate is
triggered. Those gates would be reconsidered for changes to those boundaries.

## Evidence and review

- Focused suite: 117 passed across `test_automation_behavior`,
  `test_automation_ownership`, `test_automation_conflict_projection`,
  `test_settings_navigation` and `test_secondary_workspace_commands`.
  One subsequent preview-only readiness-failure regression passed separately:
  118 total. Coverage includes save/reopen, rollback/retry, preview/stage,
  scoped discard, manual-edit invalidation and deferred readiness delivery.
- Final visual evidence: `.tmp/ui-review/rules-automation-20260917-verified/report.json`;
  13 captures passed with zero layout issues. Light/dark comparison tables,
  staged, unavailable, discarded and Prepare views were inspected directly;
  scrolling editors and fixed Save/Discard remain legible at supported 1080p.
  Application `0.99.0-alpha.1`, capture HEAD `ab3e3d79`, runner SHA-256
  `dcf67de2d59f963568c3abbfbada4cd11cc8e8614e842b9d7ee5bfa583910361`,
  source fingerprint
  `c8a1d87d96331ff30d6ae0f80dbc56a8f0fda758de94521bf908f53f19d1659a`.
- The first two visual attempts had zero geometry issues but failed inventory
  checks: the old preview name and then a hard-coded nine-view count. Both were
  replaced with the complete 13-name inventory and exact name/count checks;
  those attempts are not counted as passing evidence.
- Extra visual-tooling regression: 21 passed, three failed in
  `test_workflow_evidence` because the full-run inventory parser cannot resolve
  the existing `workspace_names` symbol. Reproduced independently on the
  committed HEAD runner, outside this task's changed functions; reported to the
  Generation coordinator for existing tooling ownership. This does not affect
  the passing focused report and is not represented as full-suite coverage.
- Documentation audit and bug-status validation passed; self-review and a
  bounded independent review found no remaining introduced correctness issue.
- Synthetic profiles only; no live library, Local Only data, downloaded model,
  GPU job or frozen training package was inspected or changed.

Manual acceptance is limited to subjective clarity: choose an analysis preset,
inspect the old/new values, stage it, switch among AI/Prepare panes, then discard
or save deliberately. Training and generation retain their separate reviewed
launches. `UX-01` remains open; this source change is not release qualification.

## Contextual Help follow-up

The Help owner requested a shorter main-page introduction after moving the
workflow background to shared Help. The introduction now names existing-image
analysis and states that these defaults do not start Training or Generate jobs.
Save scope and all staged, failure and recovery feedback remain visible.
Only that text hunk and this record belong to the follow-up; shared Help imports,
topic content and PageHeader routing remain with the Help task.

Verification: the unchanged behavior suite above remains applicable. The
13-state focused visual run at
`.tmp/ui-review/rules-help-concision-20260917/report.json` passed with zero
layout issues; direct light-theme preview inspection accepted the shorter copy.
Capture HEAD `05f13c0a`; runner SHA-256
`dcf67de2d59f963568c3abbfbada4cd11cc8e8614e842b9d7ee5bfa583910361`.
No new user acceptance step or roadmap scope is introduced.
